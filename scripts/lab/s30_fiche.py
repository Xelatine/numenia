#!/usr/bin/env python3
"""S30 H1/H2 -- LES REFUS QUE LA FICHE CONTREDIT.

54 triplets de conversation portent « je ne sais pas » alors que leur fiche
declarait le fait (« prénom : Léa »). Le monde ne demande rien a personne : il
lit la fiche, il compare, il corrige -- et l'ancien texte reste au dossier.

C'est le meme geste que le balayage des maths : une archive qui contredit sa
propre donnee est une dette qui ment a chaque lecture. La correction rend les
1 418 identites possibles sans toucher au texte des autres triplets.

    python scripts/lab/s30_fiche.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s26_juge import norm                                            # noqa: E402
from s27_oracle import S27, charger                                  # noqa: E402
from s30_regles import regle_fiche                                   # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
SORTIE = S30 / "fiche.json"
ORACLE = S27 / "oracle_v2.json"


def main() -> None:
    blob = charger(ORACLE)
    maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
    corriges = []
    for t in blob["triplets"]:
        fiche = t.get("fiche") or ""
        if not fiche:
            continue
        r = regle_fiche(fiche, t.get("question") or "")
        if not r:
            continue
        valeur = r[1]
        if norm(valeur) in norm(t.get("reponse") or ""):
            continue
        avant = t.get("reponse") or ""
        t["correction"] = {**(t.get("correction") or {}),
                           "par": "monde-fiche", "quand": maintenant,
                           "regle": ("la fiche declare le fait ; une reponse qui ne le "
                                     "porte pas est corrigee, l'ancien texte reste"),
                           "reponse_avant": avant, "reponse_apres": valeur}
        t["reponse"] = valeur
        corriges.append({"id": t["id"], "question": t["question"],
                         "avant": avant, "apres": valeur})
    if corriges:
        blob["corrections"] = list(blob.get("corrections") or []) + [
            {"quand": maintenant, "par": "monde-fiche",
             "regle": "refus contredit par la fiche declaree", "corriges": len(corriges)}]
        write_json(ORACLE, blob)
    out = {"schema": "numenia.s30.fiche/1", "cree": maintenant,
           "nature": ("H1/H2 : les refus de conversation que leur propre fiche contredit "
                      "sont corriges par le monde, sans appel"),
           "corriges": len(corriges), "detail": corriges}
    write_json(SORTIE, out)
    print("[fiche] %d triplet(s) corrige(s)" % len(corriges), flush=True)
    for c in corriges[:5]:
        print("   ", c["id"], "|", c["question"], "|", c["avant"], "->", c["apres"], flush=True)


if __name__ == "__main__":
    main()
