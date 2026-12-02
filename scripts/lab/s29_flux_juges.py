#!/usr/bin/env python3
"""S29-FLUX phase 0 -- LES JUGES POSES AVANT LE PREMIER APPEL.

Le commanditaire precise la demande, et elle change la nature du defaut :

    la reponse ne doit pas ARRIVER a la fin de la question ; elle doit
    COMMENCER des le premier mot, et sortir caractere par caractere.

Deux defauts mesures en S29 restent la cause :

    n°9   la reponse attend d'etre finie pour etre dite : le premier caractere
          arrive avec le dernier (temps total ~3 s sur le relais) ;
    n°10  le canal est muet pendant que le maitre travaille : un blanc de
          plusieurs secondes, sans meme dire qu'il reflechit.

Ce fichier ecrit les juges AVANT la premiere mesure et AVANT le premier appel,
et ouvre la phase `s29_flux` a la barriere. Une correction qui ne les passe pas
est publiee en echec ; elle n'est ni retiree ni reecrite apres coup.

    python scripts/lab/s29_flux_juges.py publier
    python scripts/lab/s29_flux_juges.py etat
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import ajouter, charger as charger_barriere        # noqa: E402

LAB = ROOT / "data" / "lab"
S29 = LAB / "s29"
S29.mkdir(parents=True, exist_ok=True)
JUGES = S29 / "juges-flux.json"

PHASE = "s29_flux"
APPELS = 14

JUGES_BLOC = {
    "schema": "numenia.s29.flux.juges/1",
    "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "nature": ("les juges de S29-FLUX, ecrits avant la premiere mesure et le premier "
               "appel ; le chiffre attendu ne bouge plus apres la mesure"),
    "defauts": {
        "n9": {
            "nom": "la reponse attend d'etre finie pour etre dite",
            "mesure": ("temps du PREMIER caractere affiche, sur le meme chemin que "
                       "le temps total : local (regle/table) et relais vivant"),
            "avant_attendu": ("local : le premier caractere arrive avec la reponse "
                              "entiere ; relais : il arrive apres la fin de la "
                              "generation (2,9-3,2 s mesures en S29)"),
        },
        "n10": {
            "nom": "le canal est muet pendant que le maitre travaille",
            "mesure": ("plus grand intervalle entre deux evenements du canal "
                       "(caractere, ou ligne d'etat) pendant un flux"),
            "seuil_ms": 1000,
            "avant_attendu": "un seul evenement, a la fin : un blanc de ~3 s",
        },
    },
    "F4": {
        "premier_caractere": {
            "local_ms_max": 100,
            "relais_ms_max": 500,
            "relais_definition": ("500 ms + le temps du premier token du maitre : "
                                  "le robinet ne peut pas sortir un token que le "
                                  "maitre n'a pas encore produit ; les deux "
                                  "chiffres sont mesures et publies separement"),
        },
        "blanc_silencieux": {
            "seuil_ms": 1000,
            "canal": ("tout intervalle > 1 s entre deux evenements est un defaut ; "
                      "le canal affiche l'etat : ecoute / recherche / le maitre "
                      "reflechit (avec le temps ecoule) / ecrit"),
            "etat_toutes_les_ms": 250,
        },
        "cout": {
            "appels_par_question": 1,
            "recule": ("une reponse reculee (candidate abandonnee pendant la frappe) "
                       "n'est ni comptee ni archivee : elle n'a jamais appele le maitre"),
            "archive": "le scribe archive a la fin du flux, il ne retarde pas le premier caractere",
        },
        "planchers": {
            "s27_reformulations": "142/149 (leave-one-out, inchange)",
            "s28_type": "3 280/3 280 (split S28, inchange)",
        },
        "identite": {
            "test": ("les 1 418 triplets de l'oracle, passes dans le chemin de flux "
                     "en mode local : le texte rendu doit etre BIT-EXACTEMENT la "
                     "reponse du triplet -- streamer ne reecrit rien"),
            "attendu": "1 418/1 418",
        },
        "temoin": {
            "forme": "?temoin=1 : la meme question, sans flux (reponse d'un bloc)",
            "role": "le premier caractere du temoin arrive au temps total ; c'est le defaut n°9",
        },
    },
    "interdits": ("genome.pt intact (ffa53e100c1d4f642a0290517d99f856), "
                  "mycelia/brain.py non touche, zero strict=False, temoin, "
                  "1 thread + graines (temperature 0, seed 42, num_thread 1)"),
}


def publier() -> dict:
    JUGES.write_text(json.dumps(JUGES_BLOC, ensure_ascii=False, indent=2), encoding="utf-8")
    bar = charger_barriere()
    if PHASE in bar["budget"]:
        print("[S29-FLUX] phase deja publiee : %s" % PHASE)
    else:
        ajouter(PHASE, APPELS,
                "S29-FLUX : 1 chauffe + 3 mesures de premier token en flux "
                "+ 1 question tapee puis envoyee (demo archivee) + 2 essais de "
                "demonstration + marge pour un echec de flux")
    b = charger_barriere()["budget"][PHASE]
    print("[S29-FLUX] juges publies : %s" % JUGES.name)
    print("[S29-FLUX] phase %s : %d appels publies, %d consommes"
          % (PHASE, b["appels"], b["consomme"]))
    return JUGES_BLOC


def etat() -> None:
    if not JUGES.exists():
        raise SystemExit("juges absents : rien ne se mesure avant 'publier'")
    j = json.loads(JUGES.read_text(encoding="utf-8"))
    b = charger_barriere()["budget"][PHASE]
    print("[S29-FLUX] juges publies %s" % j["publiee"])
    for cle, d in j["defauts"].items():
        print("  %-4s %s" % (cle, d["nom"]))
    print("  phase %s : %d publies, %d consommes" % (PHASE, b["appels"], b["consomme"]))


def main() -> None:
    ap = argparse.ArgumentParser(description="S29-FLUX : les juges, avant la mesure")
    ap.add_argument("cmd", nargs="?", default="publier", choices=["publier", "etat"])
    a = ap.parse_args()
    publier() if a.cmd == "publier" else etat()


if __name__ == "__main__":
    main()
