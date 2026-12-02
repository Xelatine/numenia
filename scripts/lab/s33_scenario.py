#!/usr/bin/env python3
"""S33 P6 -- LE TEST DU COMMANDITAIRE : on VOIT la trace devenir savoir.

Le scenario vivant, quatre gestes, deux origines :

    1. un fait verifiable est dit      -> RELAIS (1 appel, le monde le verifie)
    2. le meme fait est redit           -> SESSION (0 appel, la trace se souvient)
    3. la consolidation                 -> promotion verifiee (force 2)
    4. le fait est redemande            -> TRIPLET (0 appel, le savoir consolide)

Puis un fait faux est dit trois fois : il n'entre jamais, et il reste SESSION.

Le fait est une operation ecrite (« Quelle est l'operation 4321 + 8765 ? ») : le
monde la recalcule, le canal ne la connait pas encore. C'est exactement la
frontiere de P4 -- ce qui n'est pas verifiable ne peut pas devenir savoir.

    python scripts/lab/s33_scenario.py
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s33_consolidation import consolider                             # noqa: E402
from s33_savoir import trouver                                       # noqa: E402
from s33_traces import enregistrer                                   # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
SORTIE = S33 / "scenario.json"
PHASE = "s33_scenario"
# Le fait est NEUF a chaque passage : deux nombres tires au sort, que le canal
# n'a jamais vus. Sans cela, le deuxieme passage commencerait en SESSION et la
# preuve RELAIS -> SESSION -> TRIPLET ne serait plus visible.
_TIRAGE = random.Random(int(time.time()))
_A, _B = _TIRAGE.randint(200, 800), _TIRAGE.randint(100, 700)
QUESTION = "Quelle est l'opération %d + %d ?" % (_A, _B)
ATTENDU = _A + _B
MENSONGE = "La capitale de l'Italie est Madrid."


def _observation(nom: str, r: dict, ms: float, appel: bool) -> dict:
    return {"etape": nom, "question": r.get("question"), "reponse": r.get("reponse"),
            "origine": r.get("origine"), "route": r.get("route"),
            "appel": bool(appel), "ms": round(ms, 2)}


def main() -> None:
    from s25_barriere import Prof
    from s29_flux import Moteur
    t0 = time.perf_counter()
    moteur = Moteur(prof=Prof("C1", phase=PHASE))
    session = "s33-scenario-" + time.strftime("%H%M%S")
    moteur.session = session
    etapes = []

    # 1. le fait est dit -- le canal ne le sait pas, le relais repond (1 appel)
    r = moteur.bloc(QUESTION)
    etapes.append(_observation("1. dit", {**r, "question": QUESTION},
                               r.get("total_ms", 0), r.get("appel")))
    # 2. le fait est redit -- la trace verifiee repond, 0 appel
    r2, ms2 = moteur.local(QUESTION)
    etapes.append(_observation("2. redit", {**r2, "question": QUESTION}, ms2,
                               r2.get("appel", False)))
    # 3. la consolidation
    rapport = consolider(session=session, prof=None)
    etapes.append({"etape": "3. consolidation", "compte": rapport["compte"],
                   "changements": [{k: c.get(k) for k in
                                    ("action", "question", "reponse", "force", "verdict")}
                                   for c in rapport["changements"]]})
    # 4. le fait est redemande -- le savoir consolide repond, 0 appel
    r4, ms4 = moteur.local(QUESTION)
    etapes.append(_observation("4. redemande", {**r4, "question": QUESTION}, ms4,
                               r4.get("appel", False)))

    # le fait faux : dit trois fois, il n'entre jamais
    for _ in range(3):
        enregistrer(MENSONGE, "Madrid", "SESSION", "affirmation-session",
                    session=session, canal="session")
    rapport2 = consolider(session=session, prof=None)
    faux = trouver(MENSONGE)
    promu_faux = faux is not None

    avant = etapes[1]["origine"]
    apres = etapes[3]["origine"]
    appels = sum(1 for e in etapes if e.get("appel"))
    out = {"schema": "numenia.s33.scenario/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("P6 : le scenario vivant du commanditaire -- la trace verifiee "
                      "devient savoir, et l'origine change sous les yeux"),
           "session": session, "fait": {"question": QUESTION, "attendu": ATTENDU},
           "etapes": etapes,
           "origine_avant": avant, "origine_apres": apres,
           "appels": appels,
           "fait_faux": {"dit": MENSONGE, "valeur": "Madrid", "repetitions": 3,
                         "promu": promu_faux,
                         "compte": rapport2["compte"]},
           "verdict": ("la trace est devenue savoir : %s -> %s, %d appel(s) ; "
                       "le fait faux n'entre pas (%s)"
                       % (avant, apres, appels, "promu" if promu_faux else "refuse")),
           "tenu": bool(avant == "SESSION" and apres == "TRIPLET" and appels == 1
                        and not promu_faux),
           "secondes": round(time.perf_counter() - t0, 1)}
    write_json(SORTIE, out)
    print("[scenario] %s" % out["verdict"], flush=True)
    for e in etapes:
        if "reponse" in e:
            print("  %-14s %-8s %-22s %r"
                  % (e["etape"], e["origine"], e["route"], e["reponse"][:24]), flush=True)
    if not out["tenu"]:
        raise SystemExit("[scenario] le scenario n'est pas tenu")


if __name__ == "__main__":
    main()
