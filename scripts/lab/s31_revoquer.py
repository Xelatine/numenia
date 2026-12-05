#!/usr/bin/env python3
"""S31 -- REVOQUER UNE ARCHIVE RELAIS SANS L'EFFACER.

Le canal a archive, pendant l'essai du 2 decembre, trois reponses d'identite
inventees sous la consigne perimee « tu es un professeur de francais ».
L'archive reste (le dossier ne s'efface pas) ; l'entree recoit `revoque` et
`revocation`, et `charger_relais` cesse de la servir.

    python scripts/lab/s31_revoquer.py --voir
    python scripts/lab/s31_revoquer.py
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                        # noqa: E402
from s27_double import RELAIS, charger                   # noqa: E402

# Ce qui trahit l'identite inventee : le maitre s'y donne un nom qu'il n'a pas.
MARQUES = ("professeur", "monsieur fran", "pas de nom propre", "nom propre")
RAISON = ("identite inventee sous la consigne perimee « tu es un professeur de "
          "francais » : le canal repond desormais sous SYSTEME_CANAL (Numenia) ; "
          "rejouer cette reponse serait parler sur un texte revoque")
RAISON_RENOMMAGE = ("nom dicte par une phrase (« tu t'appelles X ») : le relais a "
                    "accepte un renommage et l'a archive ; l'identite est desormais "
                    "une REGLE locale (Numenia), pas une reponse du maitre")


def suspects(blob: dict) -> list[dict]:
    out = []
    for r in blob["reponses"]:
        a = (r.get("reponse") or "").lower()
        if any(m in a for m in MARQUES):
            out.append(r)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="S31 : revoquer des archives relais")
    ap.add_argument("--voir", action="store_true", help="montrer, ne rien ecrire")
    ap.add_argument("--question", action="append", default=[],
                    help="revoquer aussi cette question exacte (repetable)")
    a = ap.parse_args()
    blob = charger(RELAIS)
    cibles = suspects(blob)
    for q in a.question:
        nq = " ".join((q or "").lower().split())
        for r in blob["reponses"]:
            if " ".join((r.get("question") or "").lower().split()) == nq and r not in cibles:
                cibles.append(r)
    for r in cibles:
        print("%-34r -> %r%s" % (r["question"], (r["reponse"] or "")[:90],
                                 "  [deja revoquee]" if r.get("revoque") else ""))
    print("[revoquer] %d entree(s) marquee(s) sur %d" % (len(cibles), len(blob["reponses"])))
    if a.voir or not cibles:
        return
    n = 0
    for r in cibles:
        if r.get("revoque"):
            continue
        r["revoque"] = True
        r["revocation"] = {"le": time.strftime("%Y-%m-%dT%H:%M:%S"),
                           "raison": RAISON if r in suspects(blob) else RAISON_RENOMMAGE}
        n += 1
    blob["revoquees"] = sum(1 for r in blob["reponses"] if r.get("revoque"))
    write_json(RELAIS, blob)
    print("[revoquer] %d entree(s) revoquee(s), archive intacte (%d entrees)"
          % (n, len(blob["reponses"])))
    # S34 I4 : la revocation cascade vers les traces du buffer et le savoir
    # consolide. Un revoque ne se sert plus, mais son texte reste au dossier.
    try:
        from s33_traces import cascader_revocations
        c = cascader_revocations("revocation S31")
        print("[revoquer] cascade : %d trace(s), %d savoir marque(s)"
              % (c["traces"], c["savoir"]))
    except Exception as exc:                                # noqa: BLE001
        print("[revoquer] cascade impossible : %s" % exc)


if __name__ == "__main__":
    main()
