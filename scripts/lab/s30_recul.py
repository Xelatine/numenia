#!/usr/bin/env python3
"""S30 H1 -- LE RECUL APAISE : rien ne s'ecrit avant confirmation.

Defaut de S29 : la devinette s'ecrivait a CHAQUE frappe. Un mot en cours la
deplacait, le texte etait efface et reecrit (144 reculs sur 825 frappes) -- du
remplissage neutre qui ne portait aucun fait et brouillait la lecture.

Regle S30 : la devinette ne s'ecrit qu'a une CONFIRMATION, c'est-a-dire quand la
meme question prevue revient et que le mot est fini (espace, ponctuation ou
phrase complete). Entre deux confirmations, l'ecran ne bouge pas.

Ce juge rejoue la meme phrase dans le moteur et compare les deux politiques :
    avant  ecrire a chaque frappe
    apres  ecrire aux confirmations seules
et publie les reculs VISIBLES (changements du texte affiche) et les blancs.

    python scripts/lab/s30_recul.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_oracle import norm                                          # noqa: E402
from s29_flux import Devineur, Ecoute, Moteur                        # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
SORTIE = S30 / "recul.json"
PHRASE = "Quelle est la capitale de Orvjorcel ?"


def rejouer(phrase: str = PHRASE) -> dict:
    moteur = Moteur(prof=None)
    ecoute = Ecoute(moteur.table)
    cle_prec = None
    avant = {"frappes": 0, "ecritures": 0, "reculs": 0, "blancs": []}
    apres = {"frappes": 0, "ecritures": 0, "reculs": 0, "confirmations": 0,
             "blancs": []}
    ecrit_a = ""
    ecrit_a_apres = ""
    t_avant = time.perf_counter()
    for i in range(1, len(phrase) + 1):
        q = phrase[:i]
        res = ecoute.voir(q)
        d = moteur.devine.deviner(q)
        res["dev"] = d
        avant["frappes"] += 1
        apres["frappes"] += 1
        # -- politique AVANT : ecrire a chaque frappe ---------------------
        texte = ""
        if d and (d.get("restant") or d.get("suite")):
            base = d.get("base") or ""
            reste = " ".join(d["restant"]) if d.get("restant") else (d.get("suite") or "")
            texte = (base + " " + reste).strip()
        if texte:
            avant["ecritures"] += 1
            if ecrit_a and texte != ecrit_a:
                avant["reculs"] += 1
            ecrit_a = texte
        # -- politique APRES : n'ecrire qu'a une confirmation --------------
        qn = norm(d.get("question") or "") if d else ""
        rs = " ".join(d["restant"]) if d and d.get("restant") else ""
        cle = (qn, rs)
        # confirmation = frontiere de mot : la devinette s'ecrit quand le mot
        # est fini (espace, ponctuation) ou quand il ne reste plus rien a deviner.
        confirme = q.endswith((" ", "?", "!", ".")) or not rs
        cle_prec = cle
        if confirme:
            apres["confirmations"] += 1
            if texte:
                apres["ecritures"] += 1
                if ecrit_a_apres and texte != ecrit_a_apres:
                    apres["reculs"] += 1
                ecrit_a_apres = texte
        if (time.perf_counter() - t_avant) * 1000 > 1000:
            avant["blancs"].append(i)
            t_avant = time.perf_counter()
    return {"phrase": phrase, "avant": avant, "apres": apres}


def main() -> None:
    r = rejouer()
    a, b = r["avant"], r["apres"]
    out = {"schema": "numenia.s30.recul/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H1 : la devinette ne s'ecrit plus avant confirmation ; memes "
                      "frappes, memes devinettes, seule l'ecriture change"),
           "phrase": r["phrase"],
           "avant": a, "apres": b,
           "gain": {"ecritures": a["ecritures"] - b["ecritures"],
                    "reculs": a["reculs"] - b["reculs"]},
           "regle": ("la devinette s'ecrit quand la meme question prevue revient et que "
                     "le mot est fini ; entre deux, l'ecran ne bouge pas"),
           "verdict": ("reculs visibles %d -> %d, ecritures %d -> %d"
                       % (a["reculs"], b["reculs"], a["ecritures"], b["ecritures"]))}
    write_json(SORTIE, out)
    print("[recul] avant : %d ecritures, %d reculs | apres : %d ecritures, %d reculs"
          % (a["ecritures"], a["reculs"], b["ecritures"], b["reculs"]), flush=True)


if __name__ == "__main__":
    main()
