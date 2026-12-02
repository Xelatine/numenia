#!/usr/bin/env python3
"""S30 H1 -- LE PLAFOND DU MAITRE RELEVE (160 -> 512), BUDGETE AVANT.

Le chat coupait le maitre a 160 tokens : la capture 3 s'arretait au milieu d'une
phrase. Le plafond passe a 512 ; le prix est publie a la barriere
(`s30_plafond`, 4 appels) : 512 tokens a ~5,5 tok/s = ~93 s au pire par appel.

Un seul appel mesure ce que le plafond change : tokens reellement generes,
secondes, et si le texte se termine (ponctuation finale).

    python scripts/lab/s30_plafond.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s25_barriere import Prof                                       # noqa: E402
from s27_oracle import SYSTEME_LIBRE                                # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
SORTIE = S30 / "plafond.json"
QUESTION = ("Explique en huit phrases numerotees comment une graine devient un arbre, "
            "en nommant chaque etape. Termine par une phrase complete.")


def main() -> None:
    prof = Prof("C1", phase="s30_plafond")
    t0 = time.perf_counter()
    r = prof.generer(SYSTEME_LIBRE, "Question : %s\nRéponse :" % QUESTION, 512)
    secondes = round(time.perf_counter() - t0, 1)
    texte = r["texte"]
    out = {"schema": "numenia.s30.plafond/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H1 : le plafond du maitre relevé de 160 a 512 tokens, mesuré "
                      "sur un seul appel publie a la barriere"),
           "avant": {"max_tokens": 160,
                     "defaut_observe": "capture S29 coupee au milieu d'une phrase"},
           "apres": {"max_tokens": 512},
           "mesure": {"tokens_generes": r.get("tokens_generes"),
                      "secondes": secondes,
                      "tokens_par_seconde": (round(r.get("tokens_generes", 0) / secondes, 2)
                                             if secondes else None),
                      "caracteres": len(texte),
                      "termine_par_ponctuation": texte.rstrip().endswith((".", "!", "?")),
                      "plafond_atteint": (r.get("tokens_generes") or 0) >= 512},
           "reponse": texte}
    write_json(SORTIE, out)
    print("[plafond] %s tokens en %s s (%.2f tok/s), fini=%s"
          % (out["mesure"]["tokens_generes"], secondes,
             out["mesure"]["tokens_par_seconde"] or 0,
             out["mesure"]["termine_par_ponctuation"]), flush=True)


if __name__ == "__main__":
    main()
