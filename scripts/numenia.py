#!/usr/bin/env python3
"""S64 — CLI Numenia : `numenia talk [--brut]`.

  * `numenia talk` : Numenia repond, surface ecrite rendue par la table de
    convenance (filtre de rendu ecrit, apres fusion, avant affichage).
  * `numenia talk --brut` : mode brut OPERATEUR — le filtre de rendu ecrit est
    desactive pour cette sortie (la pensee n'a jamais ete filtree).
  * `numenia talk --canal voix` : aucun filtre (la voix parle comme elle pense).
  * `--citation` : citation exacte, le mot est restitue entier entre guillemets.
  * R1 S66 : chaque tour (question + réponse originale) est écrit dans
    data/lab/s64/memoire.jsonl AVANT le rendu ; le filtre ne touche jamais la mémoire.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia.py talk --brut
    .venv/Scripts/python.exe scripts/numenia.py talk --question "Raconte-moi ta naissance"
    .venv/Scripts/python.exe scripts/numenia.py talk --surface "putain de sortie"
    .venv/Scripts/python.exe scripts/numenia.py talk --brut --surface "putain"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _reponse(question: str, etat: str) -> str:
    try:
        import s64_voix as V

        return V.generer_reponse(question, etat=etat)
    except Exception:
        import s64_identite as I

        return I.repondre("nom", profil=I.profil_par_etat(etat))


def talk(args) -> int:
    import s64_memoire as MEM
    import s64_rendu as R

    # R1 S66 : la mémoire stocke l'ORIGINAL avant tout rendu ; le filtre n'est
    # appliqué qu'ensuite, à la toute dernière couche (affichage).
    if args.surface is not None:
        surface = args.surface
        MEM.enregistrer_tour(None, surface, source="cli_surface", kind="surface")
    else:
        question = args.question or "Qui es-tu ?"
        surface = _reponse(question, args.etat or "calme")
        MEM.enregistrer_tour(question, surface, source="cli", kind="tour")
    canal = args.canal or "ecrit"
    sortie = R.rendre_pour_affichage(surface, canal=canal, brut=bool(args.brut), citation=bool(args.citation))
    if args.brut and args.surface is None and canal == "ecrit":
        print("MODE BRUT OPERATEUR — filtre de rendu ecrit desactive pour cette sortie.")
    print(sortie)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="numenia", description="Numenia S64 — parler avec elle (100 % hors ligne).")
    sub = ap.add_subparsers(dest="commande")
    t = sub.add_parser("talk", help="parler a Numenia (rendu ecrit par defaut, --brut pour l'operateur)")
    t.add_argument("--brut", action="store_true", help="desactive le filtre de rendu ecrit pour l'operateur seul")
    t.add_argument("--question", default=None)
    t.add_argument("--etat", default="calme")
    t.add_argument("--canal", choices=["ecrit", "voix"], default="ecrit")
    t.add_argument("--citation", action="store_true", help="citation exacte entre guillemets")
    t.add_argument("--surface", default=None, help="texte de surface a rendre (test du filtre)")
    args = ap.parse_args(argv)
    if args.commande == "talk":
        return talk(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
