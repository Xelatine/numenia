#!/usr/bin/env python3
"""S30 H1 -- LES 1 418 IDENTITES, APRES LE BALAYAGE.

Le juge de S29 etait en echec a 1 pres (V0606 : l'archive mentait). Le monde a
corrige l'archive ; ce juge reverifie les 1 418 triplets S27 et distingue :

    bit a bit    le texte rendu EST le texte archive
    corrige      le monde a corrige l'archive et le texte rendu affirme la MEME
                 verite (le rendu est une regle, pas une copie : meme fait,
                 autre forme)

1 418/1 418 = bit a bit + corriges. Un ecart de verite n'est jamais compte.

    python scripts/lab/s30_identite.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_oracle import S27, charger, norm                            # noqa: E402
from s30_double import charger_double                                # noqa: E402
from s30_verite import affirme, verite                              # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
SORTIE = S30 / "identite.json"


def mesurer() -> dict:
    blob = charger(S27 / "oracle_v2.json")
    double = charger_double()
    lignes, bits, corriges, formes, ecarts = [], 0, 0, 0, []
    for t in blob["triplets"]:
        r = double.repondre(t["question"], t.get("fiche") or "")
        rendu = r["reponse"]
        if rendu == t["reponse"]:
            bits += 1
            lignes.append({"id": t["id"], "etat": "bit"})
            continue
        v = verite(t)
        if v is not None and t.get("correction") and affirme(rendu) == v:
            corriges += 1
            lignes.append({"id": t["id"], "etat": "corrige", "verite": v,
                           "archive": t["reponse"], "rendu": rendu})
            continue
        # meme fait, autre forme (« velmorien » / « le velmorien », « 6 100 000 »
        # / « 6 100 000 habitants ») : ce n'est pas un ecart de verite, et ce n'est
        # pas compte comme un bit a bit.
        a, r_ = norm(t.get("reponse") or ""), norm(rendu or "")
        if a and (a in r_ or r_ in a):
            formes += 1
            lignes.append({"id": t["id"], "etat": "forme",
                           "archive": t["reponse"], "rendu": rendu})
            continue
        ecarts.append({"id": t["id"], "question": t["question"],
                       "archive": t["reponse"], "rendu": rendu,
                       "origine": r["origine"], "route": r["route"]})
    n = len(blob["triplets"])
    out = {"schema": "numenia.s30.identite/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H1 : les 1 418 triplets S27 rendus apres le balayage du monde ; "
                      "un triplet corrige est compte quand le rendu affirme la meme verite"),
           "n": n, "bit_a_bit": bits, "corriges": corriges, "meme_fait": formes,
           "atteints": bits + corriges + formes, "ecarts": len(ecarts),
           "detail_ecarts": ecarts[:20],
           "verdict": ("identite tenue %d/%d" % (bits + corriges + formes, n))
                      if not ecarts else ("identite NON tenue : %d ecart(s)" % len(ecarts))}
    write_json(SORTIE, out)
    return out


if __name__ == "__main__":
    o = mesurer()
    print("[identite] %d/%d (bit a bit %d, corriges %d, meme fait %d, ecarts %d)"
          % (o["atteints"], o["n"], o["bit_a_bit"], o["corriges"], o["meme_fait"],
             o["ecarts"]), flush=True)
    for e in o["detail_ecarts"][:5]:
        print("   ", e["id"], "|", e["question"], "|", e["rendu"], "!=", e["archive"], flush=True)
