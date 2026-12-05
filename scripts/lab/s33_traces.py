#!/usr/bin/env python3
"""S33 P1 -- LES TRACES : la matiere premiere de la plasticite.

Chaque echange du canal ecrit une ligne dans le buffer `data/lab/s33/traces.json`
avec trois choses que rien d'autre ne peut reconstituer plus tard :

    l'origine    REGLE / TRIPLET / TETE / RELAIS / SESSION / REFUS -- qui a parle
    le verdict   verifie juste / verifie faux / non verifie -- ce que le MONDE dit
    la session   d'ou vient l'echange, pour qu'on puisse oublier ce qui ne revient pas

Le verdict n'est pas une opinion du canal : il est recalcule par le monde
(`s30_verite.affirme`, `s28_triplets.resoudre_par_regle`) a partir de la seule
question. Une question dont le monde ne peut rien prouver ne recoit jamais un
verdict de verification : elle reste `non_verifie`, et c'est cette etiquette qui
l'empechera d'entrer dans le savoir.

Les lectures du buffer, et elles seules :

    reponse_session       la reponse verifiee deja dite dans CETTE conversation
                          (origine SESSION, 0 appel) -- jamais une autre session
    derniere_session      la derniere version d'une question dans une session,
                          y compris une contradiction (S34 I2)
    derniere_question     la derniere question d'une conversation, pour savoir
                          quelle question « finalement c'est X » reecrit
    contradiction         le dernier dit d'une conversation : une trace SESSION
                          marquee contradiction, jamais une promotion
    par_question          les echanges groupes par question normalisee -- la
                          matiere que le metabolisme (s33_consolidation) va
                          travailler
    cascader_revocations  une archive relais revoquee marque les traces qui la
                          citent et le savoir qui les porte (S34 I4) ; les
                          textes ne sont jamais reecrits

    python scripts/lab/s33_traces.py            # etat du buffer
    python scripts/lab/s33_traces.py --vider    # efface le buffer (archive gardee)
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_oracle import norm                                          # noqa: E402
from s28_triplets import resoudre_par_regle, type_de                 # noqa: E402
from s30_verite import affirme                                       # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
TRACES = S33 / "traces.json"
_VERROU = threading.Lock()
SESSION_COURANTE = "s33-" + time.strftime("%Y%m%d-%H%M%S")

# Le monde recalcule une operation ECRITE, meme quand la surface n'est pas une
# des tournures de la regle : « 4321 + 8765 » est verifiable, « la capitale de
# la France » ne l'est pas. C'est exactement la frontiere de P4.
RE_PLUS = re.compile(r"(\d+)\s*\+\s*(\d+)")
RE_MOINS = re.compile(r"(\d+)\s*-\s*(\d+)")
RE_FOIS = re.compile(r"(\d+)\s*[×*]\s*(\d+)")


def verite(question: str) -> tuple[int | None, str | None]:
    """Le resultat du MONDE pour cette question, ou (None, None).

    D'abord la regle du monde (elle connait le sens des tournures : « soustraire
    3 a 100 » vaut 97), puis l'operation ecrite. Aucune autre source : ni le
    relais, ni la tete, ni la memoire.
    """
    r = resoudre_par_regle(question or "")
    if r:
        return int(r[1]), "regle-" + r[0]
    q = question or ""
    m = RE_FOIS.search(q)
    if m:
        return int(m.group(1)) * int(m.group(2)), "monde-multiplication"
    m = RE_PLUS.search(q)
    if m:
        return int(m.group(1)) + int(m.group(2)), "monde-addition"
    m = RE_MOINS.search(q)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if a >= b:
            return a - b, "monde-soustraction"
    return None, None


def verdict_de(question: str, reponse: str) -> dict:
    """Ce que le monde dit de cette reponse : juste, fausse, ou non verifiable."""
    v, preuve = verite(question)
    if v is None:
        return {"verdict": "non_verifie", "verite": None, "affirme": None,
                "preuve": None, "motif": "aucune preuve du monde"}
    if not (reponse or "").strip():
        return {"verdict": "non_verifie", "verite": v, "affirme": None,
                "preuve": preuve, "motif": "refus : aucun nombre pose"}
    a = affirme(reponse)
    if a is None:
        return {"verdict": "non_verifie", "verite": v, "affirme": None,
                "preuve": preuve, "motif": "refus : aucun nombre pose"}
    return {"verdict": "verifie_juste" if a == v else "verifie_faux",
            "verite": v, "affirme": a, "preuve": preuve,
            "motif": None if a == v else "resultat faux"}


def _blob() -> dict:
    if TRACES.exists():
        return json.loads(TRACES.read_text(encoding="utf-8"))
    return {"schema": "numenia.s33.traces/1",
            "nature": ("P1 : chaque echange du canal, avec son origine, son verdict "
                       "du monde et sa session ; la trace est la matiere premiere de "
                       "la consolidation, elle n'est jamais une preuve a elle seule"),
            "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "seuils": {"repetition_promotion": 2, "trou_acquisition": 3},
            "traces": [], "compte": {}}


def _compter(blob: dict) -> dict:
    traces = blob["traces"]
    actives = [t for t in traces
               if not t.get("efface") and not t.get("revoque")
               and not t.get("test")]
    par_verdict: dict[str, int] = {}
    par_origine: dict[str, int] = {}
    for t in actives:
        par_verdict[t.get("verdict") or "?"] = par_verdict.get(t.get("verdict") or "?", 0) + 1
        par_origine[t.get("origine") or "?"] = par_origine.get(t.get("origine") or "?", 0) + 1
    blob["compte"] = {"total": len(traces), "actives": len(actives),
                      "effacees": sum(1 for t in traces if t.get("efface")),
                      "revoquees": sum(1 for t in traces if t.get("revoque")),
                      "testees": sum(1 for t in traces if t.get("test")),
                      "par_verdict": par_verdict, "par_origine": par_origine,
                      "sessions": sorted({t.get("session") or "?" for t in actives})}
    return blob["compte"]


def charger() -> dict:
    blob = _blob()
    if not blob.get("compte"):
        _compter(blob)
    return blob


def actives(blob: dict | None = None, inclure_revoque: bool = False,
            inclure_test: bool = False) -> list[dict]:
    """Les traces qui parlent encore : ni effacees, ni revoquees, ni de test."""
    blob = blob or charger()
    return [t for t in blob["traces"]
            if not t.get("efface")
            and (inclure_revoque or not t.get("revoque"))
            and (inclure_test or not t.get("test"))]


def enregistrer(question: str, reponse: str, origine: str, route: str,
                fiche: str = "", appel: bool = False, ms: float = 0.0,
                session: str | None = None, canal: str = "s29_flux",
                verdict: dict | None = None,
                contradiction: bool = False) -> dict:
    """Ecrit un echange. Le verdict est calcule ici, jamais fourni par l'appelant."""
    with _VERROU:
        blob = charger()
        v = verdict or verdict_de(question, reponse)
        tid = "T%05d" % (len(blob["traces"]) + 1)
        t = {"id": tid, "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "session": session or SESSION_COURANTE, "canal": canal,
             "question": question or "", "fiche": fiche or "",
             "reponse": reponse or "", "origine": origine, "route": route,
             "appel": bool(appel), "ms": round(float(ms), 3),
             "verdict": v["verdict"], "verite": v["verite"],
             "affirme": v["affirme"], "preuve": v["preuve"], "motif": v["motif"]}
        if contradiction:
            t["contradiction"] = True
        blob["traces"].append(t)
        _compter(blob)
        blob["maj"] = t["quand"]
        write_json(TRACES, blob)
        return t


def par_question(items: list[dict] | None = None) -> dict[tuple[str, str], list[dict]]:
    out: dict[tuple[str, str], list[dict]] = {}
    for t in (items if items is not None else actives()):
        out.setdefault((norm(t["question"]), norm(t.get("fiche") or "")), []).append(t)
    return out


def reponse_session(question: str, fiche: str = "", session: str | None = None,
                    inclure_contradiction: bool = False) -> dict | None:
    """La derniere reponse VERIFIEE deja dite dans CETTE conversation.

    Une trace non verifiee ne se rejoue pas : la memoire de session ne repond que
    de ce que le monde a confirme. Sans session, il n'y a pas de conversation :
    la fonction refuse de repondre (c'est la garde d'etancheite de S34 I3).
    Les regles de session et les contradictions ne sont jamais rejouees comme
    des faits.
    """
    if not session:
        return None
    q = norm(question)
    f = norm(fiche or "")
    for t in reversed(actives()):
        if t.get("session") != session:
            continue
        if t.get("verdict") != "verifie_juste" or not (t.get("reponse") or "").strip():
            continue
        if t.get("origine") == "RÈGLE-SESSION":
            continue
        if t.get("contradiction") and not inclure_contradiction:
            continue
        if norm(t["question"]) == q and norm(t.get("fiche") or "") == f:
            return t
    return None


def derniere_question(session: str) -> dict | None:
    """La derniere trace qui porte une question, dans cette conversation."""
    for t in reversed(actives()):
        if t.get("origine") == "RÈGLE-SESSION" or t.get("contradiction"):
            continue
        if t.get("session") == session and (t.get("question") or "").strip():
            return t
    return None


def derniere_session(question: str, fiche: str = "",
                     session: str | None = None) -> dict | None:
    """La derniere version d'une question dans une session, quel que soit son verdict.

    C'est ce que lit le canal pour que le dernier dit gagne DANS la session :
    une contradiction (marquee) ou une reponse de session non verifiee ecrase
    la version consolidee, sans toucher au triplet.
    """
    q = norm(question)
    f = norm(fiche or "")
    for t in reversed(actives()):
        if session is not None and t.get("session") != session:
            continue
        if norm(t["question"]) == q and norm(t.get("fiche") or "") == f:
            return t
    return None


def contradiction(question: str, reponse: str, session: str, fiche: str = "") -> dict:
    """Le dernier dit d'une conversation : une trace SESSION, marquee contradiction."""
    return enregistrer(question, reponse, "SESSION", "contradiction-session",
                       fiche=fiche, session=session, canal="s29_flux",
                       contradiction=True)


def cascader_revocations(motif: str = "archive relais revoquee") -> dict:
    """Marque les traces qui citent une archive revoquee, puis le savoir qui les porte.

    Les textes ne sont JAMAIS reecrits : la trace garde sa question, sa reponse,
    son verdict ; elle recoit `revoque`, `revoque_le` et `revocation`. Le savoir
    recoit le meme marquage par `s33_savoir.marquer_revoque`, et ses lecteurs
    (le double, `trouver`) refusent une entree revoquee.
    """
    from s27_double import RELAIS, charger as charger_relais
    if not RELAIS.exists():
        return {"relais_revoques": 0, "traces": 0, "savoir": 0}
    relais = charger_relais(RELAIS)
    revoques = {(norm(r["question"]), norm(r.get("fiche") or ""),
                 norm(r.get("reponse") or ""))
                for r in relais["reponses"] if r.get("revoque")}
    ids: list[str] = []
    with _VERROU:
        blob = charger()
        for t in blob["traces"]:
            if t.get("efface") or t.get("revoque"):
                continue
            k = (norm(t["question"]), norm(t.get("fiche") or ""),
                 norm(t.get("reponse") or ""))
            if k in revoques:
                t["revoque"] = True
                t["revoque_le"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                t["revocation"] = {"le": t["revoque_le"], "motif": motif,
                                   "source": "relais"}
                ids.append(t["id"])
        if ids:
            _compter(blob)
            write_json(TRACES, blob)
    n_savoir = 0
    if ids:
        from s33_savoir import marquer_revoque
        n_savoir = marquer_revoque(ids, motif)
    return {"relais_revoques": len(revoques), "traces": len(ids),
            "savoir": n_savoir}


def effacer(ids: list[str], motif: str) -> int:
    """Oubli : la trace reste au dossier, marquee effacee. On ne supprime pas."""
    if not ids:
        return 0
    with _VERROU:
        blob = charger()
        cible = set(ids)
        n = 0
        for t in blob["traces"]:
            if t["id"] in cible and not t.get("efface"):
                t["efface"] = True
                t["efface_le"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                t["motif_effacement"] = motif
                n += 1
        _compter(blob)
        write_json(TRACES, blob)
        return n


def etat() -> None:
    blob = charger()
    c = blob["compte"]
    print("[traces] %d echanges, %d actives, %d effacees, %d revoquees, %d de test"
          % (c["total"], c["actives"], c.get("effacees", 0), c.get("revoquees", 0),
             c.get("testees", 0)))
    print("         verdicts %s" % c["par_verdict"])
    print("         origines %s" % c["par_origine"])
    print("         sessions %s" % c["sessions"][-4:])


def main() -> None:
    if "--vider" in sys.argv:
        blob = charger()
        maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
        blob.setdefault("archives", []).append(
            {"quand": maintenant, "traces": len(blob["traces"]),
             "compte": blob["compte"]})
        blob["traces"] = []
        _compter(blob)
        write_json(TRACES, blob)
        print("[traces] buffer vide ; le compte precedent reste au dossier")
        return
    etat()


if __name__ == "__main__":
    main()
