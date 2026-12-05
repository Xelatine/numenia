#!/usr/bin/env python3
"""S33-FIX G2 -- LA VERITE SUR L'IDENTITE EST UNE ARCHIVE, PAS UNE REGLE.

Le 4 decembre, le commanditaire a tranche : Numenia est l'identite ; le nom
« Nyra » reste une coquille du relais, jamais une identite. La loi des origines
s'applique au NOM : elle ne prend aucun nom que le relais lui colle.

L'identite n'est donc plus un dictionnaire code dans le canal : elle est publiee
dans `data/lab/s33/identite.json`, avec sa provenance (« decision-du-
commanditaire »), et le canal la rend en TRIPLET -- c'est l'archive qui repond.
Aucune reponse du relais ne peut la renommer.

    python scripts/lab/s33_identite.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

S33 = ROOT / "data" / "lab" / "s33"
IDENTITE = S33 / "identite.json"


def charger() -> dict:
    if not IDENTITE.exists():
        raise SystemExit(
            "identite.json absent : la verite sur l'identite doit etre publiee "
            "avant que le canal ne parle (data/lab/s33/identite.json)")
    return json.loads(IDENTITE.read_text(encoding="utf-8"))


def reponse(cle: str) -> dict | None:
    """Le triplet d'identite pour cette cle (« identite », « projet », ...)."""
    for t in charger()["triplets"]:
        if t.get("cle") == cle:
            return t
    return None


def main() -> None:
    blob = charger()
    print("[identite] %s | %s" % (blob["schema"], blob["loi"]))
    for t in blob["triplets"]:
        print("  %-8s %-12s %r -> %r"
              % (t["id"], t["cle"], t["question"], t["reponse"]))


if __name__ == "__main__":
    main()
