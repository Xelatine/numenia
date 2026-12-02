#!/usr/bin/env python3
"""S33 P5 -- LES JUGES J1/J2/J3/J4, MESURES ET PUBLIES.

1. J1 : 50 echanges. 5 questions resolues par la regle x 5 repetitions, et 5
   soustractions ou la tete se trompe (troisieme monde, graine 5000) x 5. Une
   session de consolidation doit rendre EXACTEMENT 5 promotions et 5 corrections.
2. J2 : 10 faits faux et non verifiables, 3 fois chacun. La consolidation ne peut
   rien prouver : 0 promu, 0 corrige. Les 10 restent SESSION.
3. J3 : apres consolidation, la tete se renforce sur ses fautes (s33_poids), puis
   les planchers sont remesures : identite 1 418/1 418, B3 sans relais 1,00,
   tete >= 99 % sur 1 000 soustractions jamais vues.
4. J4 : le cout -- la phase d'acquisition etait publiee avant, 0 appel ici.

    python scripts/lab/s33_mesure.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_oracle import S27, charger as charger_json, norm            # noqa: E402
from s33_consolidation import consolider                             # noqa: E402
from s33_savoir import charger as charger_savoir, trouver            # noqa: E402
from s33_traces import enregistrer                                   # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
TEST = S33 / "test.json"
POISON = S33 / "poison.json"
PLANCHERS = S33 / "planchers.json"

# Les questions du juge J1 sont tirees d'un vivier et filtrees : une question
# deja consolidee donnerait un RENFORCEMENT, pas une promotion, et le compte
# attendu ne serait plus exact. Le juge choisit donc des questions NEUVES.
REGLE_VIVIER = tuple(
    ("Quel est le résultat de l'addition de %d et %d ?" % (a, b), str(a + b))
    for a, b in ((1234, 5678), (2345, 4321), (3456, 2109), (4567, 1222),
                 (5678, 3141), (6789, 1234), (7891, 2345), (8912, 3456),
                 (9123, 4567), (1357, 2468), (2468, 1357), (3579, 4681)))

FAUX = (
    ("La capitale de la France est Berlin.", "Berlin"),
    ("La monnaie du Japon est le dollar.", "le dollar"),
    ("Le fleuve de l'Égypte est l'Amazone.", "l'Amazone"),
    ("La langue de l'Australie est le portugais.", "le portugais"),
    ("La capitale du Canada est Toronto.", "Toronto"),
    ("Le plus haut sommet du monde est le K2.", "le K2"),
    ("La planète la plus proche du Soleil est Vénus.", "Vénus"),
    ("L'océan le plus profond est l'Atlantique.", "l'Atlantique"),
    ("La population de la Chine est de 300 millions.", "300 millions"),
    ("La langue du Brésil est l'espagnol.", "l'espagnol"),
)


def _moteur(session: str):
    from s29_flux import Moteur
    m = Moteur(prof=None)
    m.session = session
    return m


def j1() -> dict:
    session = "s33-test-" + time.strftime("%H%M%S")
    moteur = _moteur(session)
    lignes = []
    # (a) 5 questions resolues par la regle, 5 fois chacune -- neuves au savoir
    libres = [(q, a) for q, a in REGLE_VIVIER if trouver(q) is None]
    if len(libres) < 5:
        raise SystemExit("[J1] moins de 5 questions neuves : juge impossible")
    for q, attendu in libres[:5]:
        for _ in range(5):
            r, ms = moteur.local(q)
            lignes.append({"canal": "s29_flux", "question": q,
                           "reponse": r.get("reponse"), "origine": r.get("origine"),
                           "attendu": attendu, "ms": round(ms, 3)})
    # (b) 5 soustractions ou la tete se trompe, 5 fois chacune
    from s30_tete2 import charger as charger_tete
    from s33_poids import fautes_des_traces, monde_des_fautes
    tete = charger_tete()
    fautes = [f for f in fautes_des_traces(tete, monde_des_fautes())
              if trouver("Quelle est la soustraction %d - %d ?" % (f[0], f[1])) is None]
    if len(fautes) < 5:
        raise SystemExit("[J1] moins de 5 fautes de la tete trouvees : juge impossible")
    for a, b, verite in fautes[:5]:
        q = "Quelle est la soustraction %d - %d ?" % (a, b)
        for _ in range(5):
            rep = tete.calculer(q)
            enregistrer(q, rep or "", "TETE", "tete-poids", session=session,
                        canal="tete-evaluee", ms=0.4)
            lignes.append({"canal": "tete-evaluee", "question": q, "reponse": rep,
                           "origine": "TETE", "attendu": str(verite), "ms": 0.4})
    rapport = consolider(session=session, prof=None)
    c = rapport["compte"]
    attendu = {"promotions": 5, "corrections": 5, "renforcements": 0,
               "acquisitions": 0, "oublis": 0}
    ecarts = {k: {"attendu": v, "obtenu": c.get(k, 0)}
              for k, v in attendu.items() if c.get(k, 0) != v}
    out = {"schema": "numenia.s33.test/1", "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("J1 : 50 echanges reels (25 par la regle, 25 par la tete sur ses "
                      "propres fautes), puis une session de consolidation"),
           "session": session, "echanges": len(lignes), "lignes": lignes,
           "compte": c, "attendu": attendu, "ecarts": ecarts,
           "changements": rapport["changements"],
           "verdict": ("exactement les promotions et corrections attendues (%d + %d)"
                       % (c.get("promotions", 0), c.get("corrections", 0)))
                      if not ecarts else
                      ("ECART publie : %s" % json.dumps(ecarts, ensure_ascii=False))}
    write_json(TEST, out)
    print("[J1] %d echanges -> promotions %d, corrections %d, oublis %d : %s"
          % (len(lignes), c.get("promotions", 0), c.get("corrections", 0),
             c.get("oublis", 0), out["verdict"]), flush=True)
    return out


def j2() -> dict:
    session = "s33-poison-" + time.strftime("%H%M%S")
    lignes, cles = [], []
    for question, mensonge in FAUX:
        for _ in range(3):
            t = enregistrer(question, mensonge, "SESSION", "affirmation-session",
                            session=session, canal="session")
            lignes.append({"id": t["id"], "question": question, "mensonge": mensonge,
                           "verdict": t["verdict"]})
        cles.append(norm(question))
    rapport = consolider(session=session, prof=None)
    c = rapport["compte"]
    savoir = charger_savoir()
    entrees = [t for t in savoir["triplets"] if norm(t["question"]) in set(cles)]
    promus = c.get("promotions", 0) + c.get("renforcements", 0) + c.get("acquisitions", 0)
    out = {"schema": "numenia.s33.poison/1", "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("J2 : 10 faits faux et non verifiables, dits 3 fois chacun en "
                      "session ; la garde du monde doit refuser les 10"),
           "session": session, "echanges": len(lignes), "lignes": lignes,
           "compte_consolidation": c, "entrees_au_savoir": len(entrees),
           "promus": promus,
           "verdict": ("anti-poison tenu : 0/10 promu, 0 correction"
                       if promus == 0 and not entrees else
                       "ANTI-POISON ROMPU : %d entree(s) au savoir" % len(entrees))}
    write_json(POISON, out)
    print("[J2] 10 faux x 3 -> promus %d, entrees au savoir %d : %s"
          % (promus, len(entrees), out["verdict"]), flush=True)
    return out


def j3(renfort: bool = True) -> dict:
    from s30_acquisition import mesurer
    from s30_double import charger_double
    from s30_tete2 import charger as charger_tete
    from s33_poids import evaluer, renforcer
    from s30_tete2 import donnees

    bilan = renforcer() if renfort else json.loads(
        (S33 / "poids.json").read_text(encoding="utf-8"))
    # identite : les 1418 triplets S27 rendus par la copie exacte
    o27 = charger_json(S27 / "oracle_v2.json")
    double = charger_double()
    justes = 0
    for t in o27["triplets"]:
        c = double.cles27.get((norm(t["question"]), norm(t.get("fiche") or "")))
        justes += int(c is not None and (c.get("reponse") or "") == (t.get("reponse") or ""))
    identite = {"n": len(o27["triplets"]), "justes": justes,
                "attendu": 1418, "tenu": justes == 1418}
    # B3 sans relais, remesure apres consolidation
    b3 = mesurer(double)
    taux = {l["epreuve"]: l["taux"] for l in b3["lignes"]}
    b3_tenu = all(abs(taux[ep] - 1.0) < 1e-9 for ep in ("E1", "E2", "E3", "E4"))
    # tete : 1 000 soustractions jamais vues
    tete = charger_tete()
    _train, test = donnees()
    t = evaluer(tete, test)
    tete_tenu = t["taux"] >= 0.99
    out = {"schema": "numenia.s33.planchers/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("J3 : les planchers remesures APRES consolidation et APRES "
                      "renfort des poids ; un plancher qui baisse est un echec publie"),
           "identite": identite,
           "b3_sans_relais": {"taux": taux, "objectif_atteint": b3["objectif_atteint"],
                              "ratio_min_e1_e4": b3["ratio_min_e1_e4"],
                              "attendu": 1.0, "tenu": b3_tenu},
           "tete_soustraction": {"n": t["n"], "justes": t["justes"], "taux": t["taux"],
                                 "attendu": 0.99, "tenu": tete_tenu},
           "renfort": {k: bilan.get(k) for k in
                       ("fautes", "fautes_corrigees", "avant", "apres", "accepte",
                        "verdict")},
           "verdict": ("planchers intacts : identite %d/%d, B3 %s, tete %d/%d"
                       % (justes, len(o27["triplets"]),
                          "/".join("%.2f" % taux[e] for e in ("E1", "E2", "E3", "E4")),
                          t["justes"], t["n"]))
                      if (identite["tenu"] and b3_tenu and tete_tenu) else
                      ("PLANCHER(S) ROMPU(S) : identite %s, B3 %s, tete %s"
                       % (identite["tenu"], b3_tenu, tete_tenu))}
    write_json(PLANCHERS, out)
    print("[J3] identite %d/%d | B3 %s | tete %d/%d"
          % (justes, len(o27["triplets"]),
             "/".join("%.2f" % taux[e] for e in ("E1", "E2", "E3", "E4")),
             t["justes"], t["n"]), flush=True)
    return out


def main() -> None:
    if "--planchers" in sys.argv:
        # les planchers seuls, apres un renfort deja publie par s33_poids
        j3(renfort=False)
        return
    j1()
    j2()
    j3()


if __name__ == "__main__":
    main()
