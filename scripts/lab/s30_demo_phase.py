#!/usr/bin/env python3
"""S30-DEMO -- la phase de demonstration, publiee AVANT le premier appel.

Le budget publie de S29-FLUX est epuise : 14/14, et pas par la mesure -- trois
envois involontaires (« s », « sa », « sal ») ont consomme la marge pendant la
demonstration. Le canal avec professeur ne peut donc pas redemarrer sans une
phase nouvelle, publiee ici avec son cout, avant tout appel.

    python scripts/lab/s30_demo_phase.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts" / "lab")]

from s25_barriere import ajouter, charger                     # noqa: E402

PHASE = "s30_demo"
APPELS = 12
POURQUOI = ("S30 : la demonstration du canal avec le maitre -- questions libres "
            "tapees dans le front, reponses archivees comme relais. 12 appels, "
            "aucune mesure : le prix est la demonstration elle-meme.")


def main() -> None:
    etat = charger()
    if PHASE not in etat["budget"]:
        etat = ajouter(PHASE, APPELS, POURQUOI)
    b = etat["budget"][PHASE]
    print("[s30] phase %s : %d appels publies, %d consommes, autorisee : %s"
          % (PHASE, b["appels"], b["consomme"], etat["autorisations"].get(PHASE)))
    print("[s30] definition : %s" % b["definition"])


if __name__ == "__main__":
    main()
