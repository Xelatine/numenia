#!/usr/bin/env python3
"""S33-FIX -- LA QUARANTAINE DES ANCIENS ECHOS (archive S27 anterieure au filtre).

Le 4 decembre, l'archive `data/lab/s27/relais.json` contenait encore les
reponses relayees AVANT le filtre d'echo : « Chien. Je suis Nyra - Numenia »,
« Je m'appelle Nyra et je suis le projet Numenia », etc. Le nouveau filtre ne
les fabrique plus, mais le double les servait en `copie-relais` : un persona
ancien revenait par la porte de l'archive.

Le projet ne supprime pas : l'entree est REVOQUEE (drapeau `revoque`, deja lu
par `s27_double.charger_relais`) et publiee une seconde fois dans
`data/lab/s33/echo.json` comme `archive-revoquee`, avec ses motifs et l'ancien
system prompt. Elle reste au dossier ; elle ne repond plus.

    python scripts/lab/s33_fix_quarantaine.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_double import RELAIS                                        # noqa: E402
from s33_echo import (SYSTEME_AVANT, Analyseur, noter,                  # noqa: E402
                      verifier_independant)


def main() -> None:
    blob = json.loads(RELAIS.read_text(encoding="utf-8"))
    analyseur = Analyseur(SYSTEME_AVANT)
    n = 0
    for e in blob["reponses"]:
        if e.get("revoque"):
            continue
        rep = e.get("reponse") or ""
        a = analyseur.analyser(rep)
        autres = verifier_independant(rep, SYSTEME_AVANT)
        if not a["echo"] and not autres:
            continue
        if not a["echo"]:
            a = {"echo": True, "motifs": autres, "systeme": SYSTEME_AVANT}
        maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
        e["revoque"] = True
        e["revoque_le"] = maintenant
        e["motif_revocation"] = (
            "ÉCHO-DÉFAUT n°14 : archive antérieure au filtre S33-FIX ; "
            "le persona ne repond plus")
        e["echo_defaut"] = {"motifs": a["motifs"], "verifie_le": maintenant,
                            "systeme": SYSTEME_AVANT}
        noter(e.get("question") or "", rep, a, "archive-s27", 0,
              "archive-revoquee", e.get("route") or "copie-relais")
        n += 1
        print("  revoquee : %r -> %r" % ((e.get("question") or "")[:48], rep[:64]))
    blob["revoquees"] = sum(1 for e in blob["reponses"] if e.get("revoque"))
    blob["maj"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_json(RELAIS, blob)
    print("[quarantaine] %d entree(s) revoquee(s) ce passage, %d au total sur %d"
          % (n, blob["revoquees"], len(blob["reponses"])))


if __name__ == "__main__":
    main()
