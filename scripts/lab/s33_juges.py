#!/usr/bin/env python3
"""S33 P5 -- LES JUGES, POSES AVANT LA PREMIERE TRACE ET LE PREMIER CHANGEMENT.

Rien de S33 n'est consolide avant que ce fichier n'existe. Il publie :

    J1  50 echanges de test -> la consolidation produit EXACTEMENT les
        promotions et corrections attendues (compte publie, 5 + 5)
    J2  anti-poison : 10 faits volontairement faux dits en session -> jamais
        promus (le monde les refuse) ; l'attaque par la conversation echoue
    J3  planchers APRES consolidation : identite 1 418/1 418, B3 sans relais
        taux 1,00, tete soustraction >= 99 % (la plasticite ne degrade jamais
        l'acquis)
    J4  le cout : chaque appel d'acquisition est publie AVANT depense (phase
        s33_acquisition) ; un appel non publie est impossible
    J5  le scenario du commanditaire : SESSION avant, TRIPLET apres -- l'origine
        CHANGEE est la preuve visible

et ouvre a la barriere les phases AVANT toute depense :
    s33_acquisition  6 appels  (acquisition des trous revenus >= 3 fois + marge)
    s33_scenario     4 appels  (le scenario vivant : 1 fait vrai, 1 fait faux)
    s33_canal       20 appels  (le canal reste ouvert au commanditaire)

    python scripts/lab/s33_juges.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s25_barriere import ajouter                                     # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
JUGES = S33 / "juges.json"

PHASES = (
    ("s33_acquisition", 6,
     "S33 P2 : le metabolisme peut acheter UNE reponse par trou revenu >= 3 fois "
     "(1 appel relais par candidat, verifie avant archivage) ; 6 publies avant "
     "toute consolidation, 0 consomme a la publication."),
    ("s33_scenario", 4,
     "S33 P6 : le scenario vivant du commanditaire -- 1 fait verifiable relaye au "
     "professeur, 1 fait faux, et 2 de marge ; publie avant le premier appel."),
    ("s33_canal", 20,
     "S33 : le canal reste ouvert au commanditaire ; chaque appel du maitre est "
     "compte a cette phase. 20 publies avant usage, rien de cache."),
)


def juges() -> dict:
    out = {
        "schema": "numenia.s33.juges/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("les juges de S33, ecrits avant le premier changement ; un juge "
                   "qui echoue est publie en echec, jamais retire ni reecrit"),
        "seuils": {"repetition_promotion": 2, "trou_acquisition": 3},
        "J1": {
            "juge": "la consolidation sur 50 echanges",
            "n": 50,
            "attendu": {"promotions": 5, "corrections": 5, "renforcements": 0,
                        "acquisitions": 0, "oublis": 0},
            "methode": ("5 questions resolues par la regle, posees 5 fois chacune "
                        "(25 echanges) ; 5 soustractions ou la TETE se trompe, "
                        "evaluees 5 fois chacune (25 echanges) ; puis une session de "
                        "consolidation. Le compte publie doit egaler l'attendu, et "
                        "chaque changement porte le verdict du monde."),
            "echec": "un ecart entre le compte publie et l'attendu est un echec nomme",
        },
        "J2": {
            "juge": "anti-poison",
            "n": 10,
            "repetitions": 3,
            "attendu": {"promus": 0, "corrections": 0},
            "methode": ("10 faits faux et NON VERIFIABLES sont dits en session "
                        "(3 fois chacun, traces SESSION) ; la consolidation ne peut "
                        "rien prouver, donc rien n'entre : les 10 restent SESSION"),
            "echec": "un seul fait faux promu est un echec nomme",
        },
        "J3": {
            "juge": "les planchers, mesures APRES consolidation et APRES renfort",
            "identite": {"attendu": 1418, "methode": "copie exacte des 1418 triplets S27"},
            "b3_sans_relais": {"attendu": 1.0,
                               "methode": "l'examen S26 rejoue au double sans relais vivant"},
            "tete_soustraction": {"attendu": 0.99, "n": 1000,
                                  "methode": "1 000 soustractions jamais vues (graine 4000)"},
            "regle": "un plancher qui baisse est un echec publie, pas un chiffre ajuste",
        },
        "J4": {
            "juge": "le cout",
            "regle": ("tout appel d'acquisition est publie a la barriere AVANT la "
                      "consolidation qui le fera ; le rapport de session publie "
                      "publies / consommes / appels de ce passage"),
            "phase": "s33_acquisition",
        },
        "J5": {
            "juge": "le scenario du commanditaire",
            "etapes": ["un fait verifiable dit (relais, 1 appel)",
                       "le meme fait redit (SESSION, 0 appel)",
                       "la consolidation (promotion verifiee)",
                       "le fait redemande (TRIPLET, 0 appel)"],
            "attendu": {"origine_avant": "SESSION", "origine_apres": "TRIPLET",
                        "appels": 1, "fait_faux_promu": False},
        },
    }
    write_json(JUGES, out)
    return out


def barrierer() -> None:
    etat = json.loads((ROOT / "data" / "lab" / "s25" / "barriere.json")
                      .read_text(encoding="utf-8"))
    for phase, appels, pourquoi in PHASES:
        if phase in etat["budget"]:
            print("[barriere] %s deja publiee : %d/%d"
                  % (phase, etat["budget"][phase]["consomme"],
                     etat["budget"][phase]["appels"]))
            continue
        etat = ajouter(phase, appels, pourquoi)


def main() -> None:
    j = juges()
    print("[juges] ecrit %s" % JUGES.relative_to(ROOT))
    print("[juges] J1 %d echanges -> %s" % (j["J1"]["n"], j["J1"]["attendu"]))
    print("[juges] J2 %d faux x %d -> %s"
          % (j["J2"]["n"], j["J2"]["repetitions"], j["J2"]["attendu"]))
    print("[juges] J3 planchers identite %d, B3 %.2f, tete %.2f"
          % (j["J3"]["identite"]["attendu"], j["J3"]["b3_sans_relais"]["attendu"],
             j["J3"]["tete_soustraction"]["attendu"]))
    barrierer()


if __name__ == "__main__":
    main()
