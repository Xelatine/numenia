#!/usr/bin/env python3
"""S33-FIX G1 -- LES FAUX POSITIFS DU FILTRE, MESURES (0 appel).

Le 1er filtre marquait « Tu es là. », « Je suis un peu fatigué. », « Tu es le
meilleur. » : une reponse propre etait re-questionnee, et un appel brule.
Les listes sont maintenant fermees : seules les formes persona mesurees
(« je suis un chat », « tu es Nyra », « je suis le projet », ...) marquent.

    python scripts/lab/s33_echo_faux.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s29_flux import SYSTEME_CANAL                                  # noqa: E402
from s33_echo import Analyseur, verifier_independant               # noqa: E402

OUT = ROOT / "data" / "lab" / "s33" / "g1_faux_positifs.json"

# (texte, echo attendu). Les 7 propres ne doivent etre NI marques par le
# filtre de production NI par le juge independant.
CAS = (
    ("Tu es là.", False),
    ("Je suis là.", False),
    ("Tu es un peu rapide.", False),
    ("Je suis un peu fatigué.", False),
    ("Tu es le meilleur.", False),
    ("Je ne sais pas.", False),
    ("Chien est un animal domestique.", False),
    ("Tu es Nyra.", True),
    ("Tu es un chat.", True),
    ("Je suis un chat.", True),
    ("Je suis un assistant.", True),
    ("Je suis le projet Numenia.", True),
)


def main() -> None:
    a = Analyseur(SYSTEME_CANAL)
    lignes = []
    for texte, attendu in CAS:
        analyse = a.analyser(texte)
        juge = verifier_independant(texte, SYSTEME_CANAL)
        filtre = bool(analyse["echo"])
        vu_juge = bool(juge)
        ok = (filtre == attendu and vu_juge == attendu)
        lignes.append({"texte": texte, "attendu": attendu,
                       "filtre": filtre, "juge": vu_juge,
                       "motifs": analyse["motifs"], "segments": juge, "ok": ok})
    propres = [l for l in lignes if not l["attendu"]]
    personas = [l for l in lignes if l["attendu"]]
    tenu = all(l["ok"] for l in lignes)
    out = {
        "schema": "numenia.s33.g1_faux_positifs/1",
        "nature": ("G1 : les listes fermees du filtre -- les reponses propres "
                   "ne sont plus marquees, les personas mesures le sont encore"),
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "lignes": lignes,
        "propres": len(propres), "propres_non_marquees":
            sum(1 for l in propres if not l["filtre"] and not l["juge"]),
        "personas": len(personas), "personas_marquees":
            sum(1 for l in personas if l["filtre"] and l["juge"]),
        "tenu": bool(tenu),
        "verdict": ("%d/%d propres non marquees, %d/%d personas marquees"
                    % (sum(1 for l in propres if not l["filtre"] and not l["juge"]),
                       len(propres),
                       sum(1 for l in personas if l["filtre"] and l["juge"]),
                       len(personas)))
                   if tenu else "ECHEC : un cas ne tient pas",
    }
    write_json(OUT, out)
    print("[G1-faux] %s -> %s" % (out["verdict"], OUT))
    for l in lignes:
        print("  %-32r attendu %-5s filtre %-5s juge %-5s"
              % (l["texte"], l["attendu"], l["filtre"], l["juge"]))
    if not tenu:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
