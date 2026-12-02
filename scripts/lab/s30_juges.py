#!/usr/bin/env python3
"""S30 -- LES JUGES, POSES AVANT LE PREMIER APPEL, ET LA BARRIERE.

Rien n'est mesure avant que ce fichier n'existe. Il publie :

    H1  identite   1 418 / 1 418 triplets rendus bit a bit apres correction
        blancs     aucun intervalle > 1 000 ms entre deux evenements du canal
        reculs     aucun caractere devine ecrit avant confirmation (frontiere de mot)
    H2  B3 sans relais : ratio >= 0,95 au PROF sur E1-E4, zero relais vivant
    H3  50 enchainements jamais vus, >= 90 % (loi 21 : sinon la regle est rejetee)
    H4  1 000 soustractions jamais vues, >= 90 %, courbe publiee
    H5  trois questions du commanditaire, 0 appel attendu

et ouvre les deux phases a la barriere AVANT toute depense :
    s30_plafond  4 appels  (1 mesure du plafond releve + 3 de marge)
    s30_chaine  14 appels  (10 lots de 10 enchainements + 4 de marge)  <- la plus grosse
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

S30 = ROOT / "data" / "lab" / "s30"
S30.mkdir(parents=True, exist_ok=True)
JUGES = S30 / "juges.json"
S28 = ROOT / "data" / "lab" / "s28"

PHASES = (
    ("s30_plafond", 4,
     "S30 H1 : le plafond du maitre passe de 160 a 512 tokens ; 1 appel de mesure "
     "(longueur reelle, tokens generes, secondes) et 3 de marge."),
    ("s30_chaine_bis", 12,
     "S30 H3, défaut d'instrument publié : le premier protocole (10 questions x 3 "
     "pays x 5 champs) dépassait num_ctx=1024 et le parseur exigeait l'égalité "
     "stricte -- 4 appels, 0 réponse lue. Le protocole corrigé porte 3 champs, "
     "2 pays et lit la valeur présente ; 10 appels + 2 de marge."),
    ("s30_chaine_ter", 12,
     "S30 H3, deuxième défaut d'instrument publié : même corrigé, le lot de 10 "
     "questions portait sa table répétée (30 lignes de noms inventés) et dépassait "
     "encore num_ctx=1024 -- le maître lisait la mauvaise ligne (3/10). Le "
     "protocole passe à UN monde partagé de 15 pays et 10 questions ; 10 appels + "
     "2 de marge."),
    ("s30_e3", 2,
     "S30 H2 : les 3 taches de code du relais refusees par la consigne de francais "
     "sont reposees sous une consigne de code, 3 functions par appel ; 1 appel et 1 de marge. "
     "Le monde n'archive que ce qui passe l'execution."),
    ("s30_chaine", 14,
     "S30 H3 : le PROF resout 100 enchainements, 10 par appel, chaque lot portant "
     "son petit monde de 3 pays ; 10 appels et 4 de marge. C'est la plus grosse "
     "depense de S30 et elle est publiee avant."),
)


def avant() -> dict:
    ex = json.loads((S28 / "examen.json").read_text(encoding="utf-8"))
    return {l["epreuve"]: {"taux": l["taux"], "prof_taux": l["prof_taux"],
                           "ratio": l["ratio"]} for l in ex["lignes"]}


def juges() -> dict:
    out = {
        "schema": "numenia.s30.juges/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("les juges de S30, ecrits avant le premier appel ; un juge qui "
                   "echoue est publie en echec, jamais retire ni reecrit"),
        "H1": {
            "identite": {"attendu": 1418, "seuil": "1418/1418",
                         "methode": ("rendre chaque triplet S27 par la copie exacte et "
                                     "comparer le texte au texte archive, APRES le balayage "
                                     "du monde ; un ecart est un echec nomme")},
            "blancs": {"seuil_ms": 1000,
                       "methode": ("plus grand intervalle entre deux evenements du canal "
                                   "(reponse locale et flux), mesure sur la sonde HTTP")},
            "reculs": {"regle": ("aucun caractere devine n'est ecrit avant confirmation : "
                                 "la devinette ne s'ecrit qu'a une frontiere de mot confirmee"),
                       "mesure": "reculs visibles avant / apres sur la meme phrase"},
        },
        "H2": {
            "juge": "B3 sans relais",
            "seuil_ratio": 0.95,
            "epreuves": ["E1", "E2", "E3", "E4"],
            "relais_vivant": 0,
            "etat_avant": avant(),
            "objectif": ("fidelite sans maitre >= 0,95 sur E1-E4 (elle etait 0,81-0,90) ; "
                         "E5 reste publiee a part, elle n'est pas dans le seuil"),
        },
        "H3": {
            "juge": "generalisation de la chaine",
            "n": 50,
            "seuil": 0.90,
            "loi": ("loi 21 : une regle qui ne passe pas 90 % du jamais-vu est rejetee, "
                    "pas publiee comme capacite"),
            "etancheite": ("les 50 chaines de test ne sont ni dans les 100 apprises ni "
                           "dans l'archive ; elles portent sur des pays et des compositions "
                           "differents"),
        },
        "H4": {
            "juge": "tete 2, la soustraction dans les poids",
            "n": 1000,
            "seuil": 0.90,
            "critere": ("10 000 soustractions d'entrainement (etiquettes du monde, 0 appel), "
                        "1 000 jamais vues ; >= 90 % = savoir dans les poids, sinon echec "
                        "publie avec la courbe"),
        },
        "H5": {
            "juge": "le test du commanditaire",
            "trois": ["une chaine nouvelle", "une soustraction jamais vue",
                      "une ancienne question du relais devenue locale"],
            "appels_attendus": 0,
            "etiquettes": "REGLE / TETE / TRIPLET, jamais confondues",
        },
    }
    write_json(JUGES, out)
    return out


def barrierer() -> None:
    etat = json.loads((ROOT / "data" / "lab" / "s25" / "barriere.json").read_text(encoding="utf-8"))
    for phase, appels, pourquoi in PHASES:
        if phase in etat["budget"]:
            print("[barriere] %s deja publiee : %d/%d"
                  % (phase, etat["budget"][phase]["consomme"], etat["budget"][phase]["appels"]))
            continue
        etat = ajouter(phase, appels, pourquoi)


def main() -> None:
    j = juges()
    print("[juges] ecrit %s" % JUGES.relative_to(ROOT))
    print("[juges] H2 seuil %.2f sur E1-E4 | H3 %d/%.0f %% | H4 %d/%.0f %%"
          % (j["H2"]["seuil_ratio"], j["H3"]["n"], 100 * j["H3"]["seuil"],
             j["H4"]["n"], 100 * j["H4"]["seuil"]))
    barrierer()


if __name__ == "__main__":
    main()
