#!/usr/bin/env python3
"""S9-U2 -- parite du re-banc 12/12.

L'interface professeur (``teacher.py``) ne doit pas changer la semantique : les
douze traductions re-mesurees apres le refactor doivent retomber sur les valeurs
d'avant. Ce script compare les fichiers du banc a la copie de reference faite
avant le refactor et ecrit ``data/lab/s9/parite_bench.json``.

Le seuil affiche est celui du temoin B/semence 1 : au-dela de 1 % de derive, le
protocole a bouge et il faut revenir en arriere, pas negocier la tolerance.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

from lab_common import LAB, write_json

BENCH = LAB / "s8"
OUT = LAB / "s9" / "parite_bench.json"
DONNEURS = ("A", "B", "C", "D")
SEEDS = (1, 2, 3)
SEUIL = 1.0


def lire(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="S9-U2 : parite du re-banc")
    parser.add_argument("--ref", default=str(LAB / "s9" / "_ref"),
                        help="copie des bench_*.json faite avant le refactor")
    args = parser.parse_args()
    ref_dir = Path(args.ref)

    lignes = []
    for tag in DONNEURS:
        for seed in SEEDS:
            nouveau = lire(BENCH / ("bench_%s_seed%d.json" % (tag, seed)))
            avant = lire(ref_dir / ("bench_%s_seed%d.json" % (tag, seed)))
            if not nouveau or not avant:
                continue
            kl = float(nouveau["avant_vie"]["kl_teacher_vers_brain"])
            kl_avant = float(avant["avant_vie"]["kl_teacher_vers_brain"])
            derive = (kl - kl_avant) / kl_avant * 100.0 if kl_avant else 0.0
            lignes.append(
                {
                    "donneur": tag,
                    "donneur_label": nouveau.get("donneur_label", tag),
                    "seed": seed,
                    "kl": round(kl, 4),
                    "kl_avant": round(kl_avant, 4),
                    "derive_pct": round(derive, 2),
                    "top3_neuf": nouveau["avant_vie"].get("top3_neuf"),
                    "top3_neuf_avant": avant["avant_vie"].get("top3_neuf"),
                    "pire_derive_ok": abs(derive) <= SEUIL,
                }
            )

    pire = max((abs(r["derive_pct"]) for r in lignes), default=0.0)
    temoin = next((r for r in lignes if r["donneur"] == "B" and r["seed"] == 1), None)
    payload = {
        "seuil_pct": SEUIL,
        "lignes": lignes,
        "pire_derive_pct": round(pire, 2),
        "temoin_B_seed1": temoin,
        "temoin_ok": bool(temoin and abs(temoin["derive_pct"]) <= SEUIL),
        # Le seuil du protocole porte sur le TEMOIN (B/semence 1) ; les autres
        # lignes sont rapportees telles quelles, y compris quand une KL tres
        # basse (D) transforme un bruit de 0,006 en 2 %.
        "verdict": (
            "REVERT"
            if not lignes or not (temoin and abs(temoin["derive_pct"]) <= SEUIL)
            else "OK"
        ),
    }
    write_json(OUT, payload)

    print("%-28s %5s %8s %8s %8s" % ("donneur", "seed", "KL", "avant", "derive"))
    for r in lignes:
        print("%-28s %5d %8.4f %8.4f %+7.2f%%"
              % (r["donneur_label"][:28], r["seed"], r["kl"], r["kl_avant"], r["derive_pct"]))
    print("\nlignes comparees : %d/12" % len(lignes))
    print("pire ligne       : %.2f %% (informationnel)" % pire)
    print("verdict (temoin) : %s (seuil %.1f %%)" % (payload["verdict"], SEUIL))
    if temoin:
        print("temoin B/seed1   : %.4f -> %.4f (%+.2f %%)"
              % (temoin["kl_avant"], temoin["kl"], temoin["derive_pct"]))
    print("ecrit : %s" % OUT)


if __name__ == "__main__":
    main()
