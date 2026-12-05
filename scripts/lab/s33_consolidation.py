#!/usr/bin/env python3
"""S33 P2 -- LA CONSOLIDATION : le metabolisme, lance apres chaque session.

Le buffer n'est pas un savoir : c'est ce qui vient d'arriver. La consolidation le
travaille, groupe par groupe (meme question, meme fiche), avec quatre decisions
publiees et aucune cinquieme :

    repetee + verifiee        -> PROMOTION (nouvelle entree) ou RENFORCEMENT
                                 (compteur de force augmente)
    contredite par le monde   -> CORRECTION : la source est reecrite avec la
                                 verite recalculee, l'ancien texte reste au
                                 dossier (loi V0606)
    trou revenu >= 3 fois     -> CANDIDAT ACQUISITION : 1 appel relais budgote,
                                 verifie avant archivage ; non verifiable = rien
    jamais revenu             -> OUBLI : la trace est marquee effacee (jamais
                                 supprimee), et le compte est publie

La garde du monde (P4) passe avant chaque ecriture : `s33_savoir` appelle
`s33_traces.verdict_de`, et une reponse non verifiable est refusee meme si elle
revient cent fois. Le refus est publie dans `gardes`.

Aucun appel n'est fait sans une phase publiee a la barriere : la phase
`s33_acquisition` est chiffree par `s33_juges.py` AVANT toute consolidation, et
chaque appel d'acquisition est compte dans le rapport.

    python scripts/lab/s33_consolidation.py --session <id>
    python scripts/lab/s33_consolidation.py --derniere
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_oracle import norm                                          # noqa: E402
from s33_savoir import promouvoir, corriger                          # noqa: E402
from s33_traces import (actives, charger as charger_traces, effacer,  # noqa: E402
                        par_question, verdict_de)
from s33_session import ETIQUETTE as ETIQUETTE_SESSION                # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
RAPPORT = S33 / "consolidation.json"
BARRIERE = ROOT / "data" / "lab" / "s25" / "barriere.json"
PHASE = "s33_acquisition"
SEUIL_REPETITION = 2
SEUIL_TROU = 3
CONSIGNE_ACQUISITION = (
    "Tu es Nyra ; Numenia est le nom du projet ; ton createur est Alex. Reponds "
    "uniquement avec le resultat demande, sans phrase et sans explication. Si tu "
    "ne sais pas, reponds exactement : je ne sais pas."
)


def _budget() -> dict:
    if not BARRIERE.exists():
        return {"appels": 0, "consomme": 0, "publiee": False}
    etat = json.loads(BARRIERE.read_text(encoding="utf-8"))
    b = (etat.get("budget") or {}).get(PHASE)
    if not b:
        return {"appels": 0, "consomme": 0, "publiee": False}
    return {"appels": b["appels"], "consomme": b["consomme"], "publiee": True}


def _runs() -> dict:
    if RAPPORT.exists():
        return json.loads(RAPPORT.read_text(encoding="utf-8"))
    return {"schema": "numenia.s33.consolidation/1",
            "nature": ("P2/P4 : chaque passage du metabolisme, ses decisions et les "
                       "gardes du monde qui les ont validees ou refusees"),
            "seuils": {"repetition_promotion": SEUIL_REPETITION,
                       "trou_acquisition": SEUIL_TROU},
            "runs": []}


def consolider(session: str | None = None, prof=None,
               maintenant: str | None = None) -> dict:
    """Travaille une session (ou la derniere) et publie le rapport de session."""
    maintenant = maintenant or time.strftime("%Y-%m-%dT%H:%M:%S")
    blob = charger_traces()
    toutes = actives(blob)
    if not toutes:
        rapport = {"schema": "numenia.s33.session/1", "quand": maintenant,
                   "session": session, "traces": 0, "compte": {},
                   "changements": [], "gardes": [],
                   "appels": _budget(), "verdict": "aucune trace a consolider"}
        r = _runs()
        r["runs"].append(rapport)
        write_json(RAPPORT, r)
        return rapport
    sessions = [t.get("session") or "?" for t in toutes]
    courant = session or sessions[-1]
    a_travailler = [t for t in toutes if (t.get("session") or "?") == courant]
    groupes = par_question(a_travailler)
    # l'oubli se juge sur TOUTES les traces actives, pas seulement la session :
    # une question posee une seule fois dans une session ancienne n'est revenue
    # dans aucune autre, donc elle ne revient pas.
    toutes_groupes = par_question(toutes)
    appels_avant = _budget()["consomme"]
    changements: list[dict] = []
    gardes: list[dict] = []
    oublis: list[dict] = []

    for k in sorted(groupes):
        items = groupes[k]
        q, f = items[0]["question"], items[0].get("fiche") or ""
        # S34 I1 : une regle de conversation n'est pas un fait. Ses traces
        # (origine RÈGLE-SESSION) ne sont ni promues, ni renforcees, ni
        # corrigees, ni acquises : elles restent des regles de session, et la
        # garde est publiee. Un declencheur verifie par le monde (une somme
        # calculable) ne doit pas la faire entrer dans le savoir.
        regles = [t for t in items if t.get("origine") == ETIQUETTE_SESSION]
        if regles:
            gardes.append({"question": q, "traces": [t["id"] for t in regles],
                           "motif": "regle de session : jamais un fait"})
        faits = [t for t in items if t.get("origine") != ETIQUETTE_SESSION]
        if not faits:
            continue
        ids = [t["id"] for t in faits]
        justes = [t for t in faits if t.get("verdict") == "verifie_juste"]
        faux = [t for t in faits if t.get("verdict") == "verifie_faux"]
        trous = [t for t in faits
                 if t.get("origine") == "REFUS" or not (t.get("reponse") or "").strip()]

        if faux:
            derniere = faux[-1]
            verite = derniere.get("verite")
            if verite is None:
                gardes.append({"question": q, "traces": [t["id"] for t in faux],
                               "motif": "verifie faux sans verite publiee"})
                continue
            t, info = corriger(q, f, int(verite), derniere.get("reponse") or "",
                               [x["id"] for x in faux], derniere.get("preuve"), maintenant)
            if t is None:
                gardes.append({"question": q, "traces": [x["id"] for x in faux],
                               "motif": "le monde refuse la correction", "gate": info["gate"]})
            else:
                changements.append({
                    "action": "correction", "question": q, "reponse": t["reponse"],
                    "reponse_avant": derniere.get("reponse"), "traces": [x["id"] for x in faux],
                    "verdict": info["gate"]["verdict"], "preuve": info["gate"]["preuve"]})
            continue

        if len(justes) >= SEUIL_REPETITION:
            reponses = {norm(x["reponse"]) for x in justes}
            if len(reponses) > 1:
                gardes.append({"question": q, "traces": [x["id"] for x in justes],
                               "motif": "repetee mais contredite par elle-meme"})
                continue
            derniere = justes[-1]
            t, info = promouvoir(q, f, derniere["reponse"], len(justes),
                                 [x["id"] for x in justes], maintenant)
            if t is None:
                gardes.append({"question": q, "traces": [x["id"] for x in justes],
                               "motif": "trace non verifiable : reste SESSION",
                               "gate": info["gate"]})
            else:
                changements.append({
                    "action": info["action"], "question": q, "reponse": t["reponse"],
                    "force": t["force"], "traces": [x["id"] for x in justes],
                    "verdict": info["gate"]["verdict"], "preuve": info["gate"]["preuve"]})
            continue

        if len(trous) >= SEUIL_TROU:
            ids_trous = [x["id"] for x in trous]
            if prof is None:
                changements.append({
                    "action": "acquisition-bloquee", "question": q, "traces": ids_trous,
                    "motif": "aucun professeur dans ce mode : 0 appel, le trou reste un trou"})
                continue
            texte = "".join(ev.get("texte") or "" for ev in
                            prof.flux(CONSIGNE_ACQUISITION,
                                      "Question : %s\nReponse :" % q, 128)
                            if ev.get("type") == "token")
            texte = texte.strip()
            v = verdict_de(q, texte)
            if v["verdict"] == "verifie_juste":
                t, info = promouvoir(q, f, texte, len(trous), ids_trous, maintenant)
                changements.append({
                    "action": "acquisition", "question": q, "reponse": t["reponse"] if t else texte,
                    "force": t["force"] if t else 1, "traces": ids_trous, "appel": True,
                    "verdict": v["verdict"], "preuve": v["preuve"]})
            else:
                changements.append({
                    "action": "acquisition-refusee-par-le-monde", "question": q,
                    "reponse": texte[:160], "traces": ids_trous, "appel": True,
                    "verdict": v["verdict"], "motif": v["motif"]})
            continue

        # jamais revenu : une seule trace, dans une session qui n'est pas celle-ci
        if len(toutes_groupes[k]) == 1 and faits[0].get("session") != courant:
            oublis.append({"question": q, "traces": [faits[0]["id"]],
                           "session": faits[0].get("session")})

    n_oublis = 0
    for o in oublis:
        n_oublis += effacer(o["traces"], "jamais revenu dans une session ulterieure")

    compte = {"promotions": sum(1 for c in changements if c["action"] == "promotion"),
              "renforcements": sum(1 for c in changements if c["action"] == "renforcement"),
              "corrections": sum(1 for c in changements if c["action"] == "correction"),
              "acquisitions": sum(1 for c in changements if c["action"] == "acquisition"),
              "acquisitions_bloquees": sum(1 for c in changements
                                           if c["action"] == "acquisition-bloquee"),
              "acquisitions_refusees": sum(1 for c in changements
                                           if c["action"] == "acquisition-refusee-par-le-monde"),
              "gardes": len(gardes), "oublis": n_oublis,
              "traces_travaillees": len(a_travailler), "groupes": len(groupes)}
    apres = _budget()
    rapport = {"schema": "numenia.s33.session/1", "quand": maintenant,
               "session": courant,
               "nature": ("P2/P4 : un passage du metabolisme -- chaque changement porte "
                          "sa question, ses traces, le verdict du monde et sa preuve"),
               "seuils": {"repetition_promotion": SEUIL_REPETITION,
                          "trou_acquisition": SEUIL_TROU},
               "compte": compte, "changements": changements, "gardes": gardes,
               "oublis": oublis,
               "appels": {"phase": PHASE, "publies": apres["appels"],
                          "consommes_avant": appels_avant,
                          "consommes_apres": apres["consomme"],
                          "appels_de_ce_passage": max(0, apres["consomme"] - appels_avant),
                          "publiee": apres["publiee"]},
               "verdict": ("%d changement(s) verifie(s) par le monde, %d garde(s), "
                           "%d oubli(s)" % (len(changements), len(gardes), n_oublis))}
    r = _runs()
    r["runs"].append(rapport)
    write_json(RAPPORT, r)
    return rapport


def main() -> None:
    ap = argparse.ArgumentParser(description="S33 : le metabolisme d'une session")
    ap.add_argument("--session", default=None)
    ap.add_argument("--derniere", action="store_true")
    ap.add_argument("--avec-relais", action="store_true",
                    help="autorise l'acquisition (1 appel par trou revenu >= 3 fois)")
    a = ap.parse_args()
    prof = None
    if a.avec_relais:
        from s25_barriere import Prof
        prof = Prof("C1", phase=PHASE)
    rapport = consolider(a.session, prof)
    c = rapport["compte"]
    print("[consolidation] session %s : %d traces, %d groupes"
          % (rapport["session"], c.get("traces_travaillees", 0), c.get("groupes", 0)))
    print("  promotions %d | renforcements %d | corrections %d | acquisitions %d | "
          "gardes %d | oublis %d"
          % (c.get("promotions", 0), c.get("renforcements", 0), c.get("corrections", 0),
             c.get("acquisitions", 0), c.get("gardes", 0), c.get("oublis", 0)))
    print("  appels %d (phase %s, %d/%d publies)"
          % (rapport["appels"]["appels_de_ce_passage"], PHASE,
             rapport["appels"]["consommes_apres"], rapport["appels"]["publies"]))
    for ch in rapport["changements"]:
        print("  %-14s %-52s -> %s"
              % (ch["action"], (ch.get("question") or "")[:52],
                 (ch.get("reponse") or "")[:22]))


if __name__ == "__main__":
    main()
