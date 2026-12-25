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


def _reponse(question: str, etat) -> str:
    # S68 C1 : la voix est branchee sur l'adaptateur LoRA actif (style S64 scelle).
    # S68 C1-05 : un profil/etat inconnu est refuse explicitement (ValueError propagee),
    # jamais avale en repli silencieux sur calme.
    import s68_voix as V68

    try:
        return V68.repondre(question, etat=etat)
    except ValueError:
        raise
    except Exception:
        import s64_voix as V

        try:
            return V.generer_reponse(question, etat=etat)
        except ValueError:
            raise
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
        import s64_constructeur as CONS

        question = args.question or "Qui es-tu ?"
        charge = float(args.charge or 0.0)
        fatigue = bool(args.fatigue or charge >= 0.70)
        etat = args.etat or ("fatigue" if fatigue else "calme")
        try:
            surface = _reponse(question, etat)
        except ValueError as exc:
            print(f"REFUS EXPLICITE — {exc}")
            return 2
        # R5 S66 : le signal de fatigue/charge et de frustration du constructeur agit
        # sur le comportement réel (réponse courte, pas de re-proposition).
        fiche = CONS.charger_fiche()
        signaux = {"fatigue": bool(args.fatigue), "frustration": bool(args.frustration),
                   "sujet_frustre": args.sujet_frustre, "charge": charge}
        prep = CONS.preparer_tour(question, surface, signaux, fiche=fiche,
                                  conversation_id=args.conversation_id or "cli",
                                  demander_question=bool(args.proposer_question))
        surface = prep["reponse"]
        MEM.enregistrer_tour(question, surface, source="cli", kind="tour")
    canal = args.canal or "ecrit"
    sortie = R.rendre_pour_affichage(surface, canal=canal, brut=bool(args.brut), citation=bool(args.citation))
    if args.brut and args.surface is None and canal == "ecrit":
        print("MODE BRUT OPERATEUR — filtre de rendu ecrit desactive pour cette sortie.")
    print(sortie)
    return 0


def consolide(args) -> int:
    """S68 — consolidation au vrai moment : jour vecu + rattrapage des nuits manquees.

    `--planifie` est appele par la tache planifiee locale (chaque nuit).  Sans
    option, le cycle du jour reellement vecu tourne et les jours manques sont
    rattrapes avec la mention journalisee « consolidation en retard ».
    """
    import json
    if args.jour is not None or args.sans_reve:
        import s67_consolidation as A

        res = A.cycle(jour=args.jour, rever_actif=not args.sans_reve, forcer=bool(args.forcer))
        resume = {k: res[k] for k in ("jour", "nuit", "simule", "deja_fait", "renforcer", "affaiblir_souvenirs", "extraire", "hypotheses", "reve", "duree_ms") if k in res}
        print(json.dumps(resume, ensure_ascii=False, indent=1))
        return 0
    import s68_nuits as N

    res = N.consolide_planifie(forcer=bool(args.forcer))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="numenia", description="Numenia S64 — parler avec elle (100 % hors ligne).")
    sub = ap.add_subparsers(dest="commande")
    c = sub.add_parser("consolide", help="S67 : cycle de consolidation (relit la journee, renforce/affaiblit/extraire/reve)")
    c.add_argument("--jour", default=None, help="journee a relire (AAAA-MM-JJ, defaut aujourd'hui)")
    c.add_argument("--sans-reve", action="store_true", help="desactive le reve (pensee de la nuit)")
    c.add_argument("--forcer", action="store_true", help="relance un cycle deja fait pour ce jour")
    c.add_argument("--planifie", action="store_true", help="S68 : mode planificateur (jour vecu + rattrapage des nuits manquees, journalise)")
    t = sub.add_parser("talk", help="parler a Numenia (rendu ecrit par defaut, --brut pour l'operateur)")
    t.add_argument("--brut", action="store_true", help="desactive le filtre de rendu ecrit pour l'operateur seul")
    t.add_argument("--question", default=None)
    t.add_argument("--etat", default="calme")
    t.add_argument("--canal", choices=["ecrit", "voix"], default="ecrit")
    t.add_argument("--citation", action="store_true", help="citation exacte entre guillemets")
    t.add_argument("--surface", default=None, help="texte de surface a rendre (test du filtre)")
    t.add_argument("--fatigue", action="store_true", help="signal de fatigue du constructeur : épargne (réponse courte)")
    t.add_argument("--frustration", action="store_true", help="signal de frustration : ne pas re-proposer le sujet")
    t.add_argument("--sujet-frustre", default=None, help="sujet qui a frustré le constructeur")
    t.add_argument("--charge", type=float, default=0.0, help="charge mesurée du constructeur (>= 0.70 = fatigue)")
    t.add_argument("--conversation-id", default=None, help="identifiant de conversation pour le plafond de question personnelle")
    t.add_argument("--proposer-question", action="store_true", help="proposer au plus une question personnelle naturelle")
    args = ap.parse_args(argv)
    if args.commande == "talk":
        return talk(args)
    if args.commande == "consolide":
        return consolide(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
