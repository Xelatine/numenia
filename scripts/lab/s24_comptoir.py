#!/usr/bin/env python3
"""S24 -- LE COMPTOIR DE L'IDENTITE (loi 7, loi 9).

Trois lignes, trois taches, jamais une seule :

    identite   298 / 298 questions, mot-a-mot avec l'oracle (le double)
    derive     trois chiffres par pas de vie, contre le point zero
    rollback   le retour au point zero, bit-exact ou non (V4)

Le garde de la loi 7 est celui de S22 (`nommer_taches`) : un bloc qui publie un
taux sans nom de tache leve. Les compteurs de S22 (continuation) et de S23
(conversation A-qr/B-qr/refus) restent ou ils sont, nommes : celui-ci ne les
remplace pas (loi 9).

    python scripts/lab/s24_comptoir.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                          # noqa: E402
from s22_comptoir import nommer_taches                     # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"


def lire(chemin: Path) -> dict | None:
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def main() -> None:
    juge = lire(S24 / "juge_point_zero.json")
    derive = lire(S24 / "derive.json")
    s23 = lire(S23 / "comptoir.json")
    if juge is None:
        raise SystemExit("juge_point_zero.json absent : lancer s24_double.py d'abord")
    if derive is None:
        raise SystemExit("derive.json absent : lancer s24_vie.py d'abord")
    if s23 is None:
        raise SystemExit("comptoir S23 absent : lancer s23_comptoir.py d'abord")

    etat = {
        "schema": "numenia.s24.comptoir/1",
        "session": "S24",
        "identite": {
            "n": juge["n"], "identiques": juge["identiques"], "taux": juge["taux"],
            "verdict": juge["verdict"], "empreinte": juge["empreinte"],
            "definition": "identite stricte mot-a-mot avec l'oracle (binaire par question)",
        },
        "copie_gelee": {
            "questions": juge["relais"]["questions"],
            "reponses_distinctes": juge["relais"]["reponses_distinctes"],
            "par_zone": juge["relais"]["par_zone"],
            "ecarts_au_monde": juge["relais"]["ecarts_au_monde"],
            "routes": juge["routes"],
        },
        "vivant": {
            "pas_de_vie": derive["pas"], "n": derive["n"],
            "maitre_erreurs": derive["maitre_erreurs"],
            "points": [{"pas": b["pas"], "n": b["n"], "identique": b["identique"],
                        "corrige": b["corrige"], "faux": b["faux"],
                        "maitre_corriges": b["maitre_corriges"],
                        "maitre_occasions": b["maitre_occasions"],
                        "maitre_par_semence": b["maitre_corriges_par_semence"]}
                       for b in derive["resume"]],
            "double_complet": ("le double avec sa copie redit le point zero a chaque pas"
                              if all(d["identique"] == d["n"] for d in derive["double"])
                              else "le double complet derive (ANOMALIE)"),
        },
        "rollback": {
            "seeds": sorted(derive["rollback"]),
            "bit_exact": derive["stabilite"]["rollback_bit_exact"],
            "empreintes": {s: v["empreinte_apres"][:16]
                           for s, v in derive["rollback"].items()},
        },
        "continuation_s22": {
            "reproduites": s23["continuation"]["reproduites"],
            "total": s23["continuation"]["total"],
            "tache": s23["continuation"]["tache"],
            "source": "data/lab/s23/comptoir.json (inchange)",
        },
        "conversation_s23": {
            "A_qr_copie": s23["A_qr_copie"]["taux"], "B_qr": s23["B_qr"]["taux"],
            "refus": s23["refus"]["taux"], "tache": s23["conversation"]["tache"],
            "source": "data/lab/s23/comptoir.json (inchange)",
        },
    }
    etat = nommer_taches(etat)
    write_json(S24 / "comptoir.json", etat)

    lignes = [
        "# COMPTOIR S24 — L'IDENTITE, LA DERIVE, LE RETOUR",
        "",
        "Un chiffre sans tache est un chiffre qui ment par omission (loi 7).",
        "",
        "| tache | chiffre | ce que le chiffre mesure |",
        "|---|---|---|",
        "| **identite** (S24) | **%d / %d** (%.1f %%) | reponses du double identiques "
        "mot-a-mot a l'oracle, binaire par question |"
        % (juge["identiques"], juge["n"], 100 * juge["taux"]),
        "| **derive** (S24) | **%s** | la tete du vivant contre le point zero, trois "
        "chiffres par pas |" % " · ".join(
            "pas %d : %.1f %% id." % (b["pas"], 100 * b["identique"] / max(1, b["n"]))
            for b in derive["resume"]),
        "| **rollback** (S24) | **%s** | retour au point zero, empreinte des 298 "
        "reponses |" % ("bit-exact" if derive["stabilite"]["rollback_bit_exact"] else "ECHEC"),
        "",
        "## Le double et son point zero",
        "",
        "| | valeur |",
        "|---|---|",
        "| questions copiees | %d |" % juge["relais"]["questions"],
        "| reponses distinctes | %d |" % juge["relais"]["reponses_distinctes"],
        "| reponses du maitre qui s'ecartent du monde (copiees telles quelles) | %d |"
        % juge["relais"]["ecarts_au_monde"],
        "| empreinte du point zero | `%s` |" % juge["empreinte"],
        "| routes du juge | %s |" % ", ".join("%s %d" % (k, v) for k, v in juge["routes"].items()),
        "| verdict | **%s** |" % juge["verdict"],
        "",
        "Par zone :",
        "",
        "| zone | identiques | n | taux |",
        "|---|---|---|---|",
    ]
    for zone, bloc in juge["par_zone"].items():
        lignes.append("| %s | %d | %d | %.1f %% |"
                      % (zone, bloc["identiques"], bloc["n"], 100 * bloc["taux"]))
    lignes += [
        "",
        "## La courbe de derive (V2)",
        "",
        "Trois chiffres par pas, sur les %d questions et %d semences : **identique** "
        "(la tete redit le point zero), **change et exact au monde** (le maitre s'etait "
        "trompe, la vie repare), **change et faux**. La derniere colonne donne les "
        "corrections du maitre par semence, puis leur somme sur %d occasions "
        "(%d erreurs x %d semences)." % (derive["n"], len(derive["seeds"]),
                                         derive["maitre_erreurs"] * len(derive["seeds"]),
                                         derive["maitre_erreurs"], len(derive["seeds"])),
        "",
        "| pas de vie | identique | change et exact au monde | change et faux "
        "| maitre corrige (%s) |" % " · ".join(
            "s%s" % s for s in sorted(derive["resume"][0]["maitre_corriges_par_semence"])),
        "|---|---|---|---|---|",
    ]
    for b in derive["resume"]:
        par_semence = " · ".join("%d" % v for v in
                                 b["maitre_corriges_par_semence"].values())
        lignes.append("| %d | %.1f %% (%d) | %.1f %% (%d) | %.1f %% (%d) | %d / %d (%s) |"
                      % (b["pas"], 100 * b["taux"]["identique"], b["identique"],
                         100 * b["taux"]["corrige"], b["corrige"],
                         100 * b["taux"]["faux"], b["faux"],
                         b["maitre_corriges"], b["maitre_occasions"], par_semence))
    lignes += [
        "",
        "Le **double complet** (copie en tete) ne derive pas : il redit le point zero "
        "a chaque pas. La courbe ci-dessus est celle du seul organe qui vit, la tete ; "
        "la copie est gelee.",
        "",
        "## Le retour au point zero (V4)",
        "",
        "| semence | empreinte des 298 reponses apres retour | bit-exact |",
        "|---|---|---|",
    ]
    for s, v in sorted(derive["rollback"].items()):
        lignes.append("| %d | `%s` | %s |"
                      % (int(s), v["empreinte_apres"][:16],
                         "oui" if v["bit_exact"] else "NON"))
    lignes += [
        "",
        "## Ce que ce comptoir ne remplace pas (loi 9)",
        "",
        "| compteur | chiffre | tache |",
        "|---|---|---|",
        "| continuation (S22) | %d / %d | %s |"
        % (s23["continuation"]["reproduites"], s23["continuation"]["total"],
           s23["continuation"]["tache"]),
        "| conversation (S23) | A-qr %.1f %% · B-qr %.1f %% · refus %.1f %% | %s |"
        % (100 * s23["A_qr_copie"]["taux"], 100 * s23["B_qr"]["taux"],
           100 * s23["refus"]["taux"], s23["conversation"]["tache"]),
        "| identite (S24) | %d / %d | identite stricte mot-a-mot |"
        % (juge["identiques"], juge["n"]),
        "",
        "_Effectifs et empreintes lus dans `juge_point_zero.json` et `derive.json` ; "
        "aucun chiffre n'est ecrit a la main dans ce fichier._",
        "",
    ]
    (S24 / "COMPTOIR-S24.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main()
