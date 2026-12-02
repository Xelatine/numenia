#!/usr/bin/env python3
"""S29 phase 0 -- LA BARRIERE : les juges et le volume, avant la premiere mesure.

Deux defauts ont ete vus par le commanditaire, en personne, pour la premiere
fois :

    n°7  le systeme repond a une question qui n'a pas ete posee : une phrase
         interrompue recoit une reponse, des la premiere lettre ;
    n°8  la latence grandit avec la longueur de la phrase.

Rien n'est corrige avant que ces deux defauts portent un CHIFFRE publie. Ce
fichier ecrit ce chiffre attendu (le juge) et le cout des appels avant qu'un
seul appel soit fait.

    python scripts/lab/s29_juges.py publier
    python scripts/lab/s29_juges.py etat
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
JUGES = S29 / "juges.json"
VOLUME = S29 / "volume.json"

LONGUEURS = (5, 20, 50, 100)
REPETITIONS_SYSTEME = 30
REPETITIONS_RELAIS = 3

PHASES = (
    ("s29_latence", 16,
     "F1, mesure AVANT : 1 appel de chauffe + 4 longueurs x 3 repetitions au "
     "relais vivant (12), 3 de marge pour un echec de chauffe"),
    ("s29_latence_apres", 16,
     "F5, mesure APRES la correction : memes phrases, memes repetitions, memes "
     "appels (1 chauffe + 12 + 3 de marge)"),
    ("s29_front", 6,
     "F5, le test du commanditaire rejoue sur le serveur reel : la longue "
     "question tapee lettre par lettre (1 appel maximum), puis la meme question "
     "posee deux fois de suite (0 appel la seconde fois)"),
)


def publier() -> dict:
    juges = {
        "schema": "numenia.s29.juges/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("les juges de S29, ecrits AVANT la premiere mesure et le premier "
                   "appel ; une correction qui ne les passe pas est publiee comme "
                   "un echec, jamais retiree ni reecrite apres coup"),
        "defauts": {
            "n7": {
                "nom": "une reponse a une question qui n'a pas ete posee",
                "mesure": ("une phrase de 62 mots tapee lettre par lettre dans le "
                           "champ : nombre de requetes envoyees au serveur et nombre "
                           "de reponses rendues avant le dernier caractere"),
                "seuil_requetes": 1,
                "seuil_reponses_avant_fin": 0,
                "avant_attendu": "1 requete par lettre, une reponse par fragment",
            },
            "n8": {
                "nom": "la latence grandit avec la longueur de la phrase",
                "mesure": ("mediane de %d mesures par longueur (%s mots) sur le "
                           "chemin du SYSTEME (regle + table + tete, hors maitre) ; "
                           "%d mesures par longueur sur le relais vivant"
                           % (REPETITIONS_SYSTEME, "/".join(map(str, LONGUEURS)),
                              REPETITIONS_RELAIS)),
                "seuil_haut": 1.20,
                "seuil_bas": 0.80,
                "verdict": ("mediane(100 mots) <= 1,20 x mediane(5 mots) ET >= 0,80 x "
                            "mediane(5 mots) : le temps du systeme est constant"),
            },
        },
        "F4": {
            "temps": {
                "portee": ("chemin du systeme seulement ; le temps du maitre vivant "
                           "est mesure et publie A COTE, il n'est pas juge"),
                "raison": ("le relais passe l'essentiel de son temps a lire le prompt "
                           "dans ollama : ce temps appartient au maitre, et il ne peut "
                           "pas devenir constant sans changer la question envoyee"),
                "exigence": "constant +/- 20 % de 5 a 100 mots, medianes de 30 mesures",
            },
            "retrouvaille": {
                "s27_reformulations": "142/149 (leave-one-out, plancher S27 inchange)",
                "s28_type": "3 280/3 280 (split 20 % de S28, plancher inchange)",
                "egalite": ("la recherche rapide doit rendre EXACTEMENT les memes "
                            "triplets que l'ancienne sur les 149 reformulations et sur "
                            "500 questions tirees au hasard"),
            },
            "appels": {
                "test_long": ("une longue question tapee lettre par lettre = 1 requete "
                              "et 1 appel au maximum"),
                "test_double": ("la meme question posee deux fois de suite = 1 appel au "
                                "total ; la seconde reponse vient du cache et l'affiche"),
                "regle": "le compteur d'appels ne paie jamais deux fois la meme question",
            },
        },
        "interdits": ("genome.pt intact (ffa53e100c1d4f642a0290517d99f856), "
                      "mycelia/brain.py non touche, zero strict=False, temoin, "
                      "1 thread + graines"),
    }
    volume = {
        "schema": "numenia.s29.volume/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("le cout de S29 est chiffre et publie AVANT le premier appel ; "
                   "le total publie ne se reecrit pas"),
        "phases": [{"phase": p, "appels": n, "definition": d} for p, n, d in PHASES],
        "total_appels": sum(n for _p, n, _d in PHASES),
        "gratuit": {
            "mesures_systeme": ("%d longueurs x %d repetitions = %d mesures sans "
                                "professeur" % (len(LONGUEURS), REPETITIONS_SYSTEME,
                                                len(LONGUEURS) * REPETITIONS_SYSTEME)),
            "recherche": "les 149 reformulations et le split S28 se relisent sans appel",
            "front": "le compteur de requetes du front se mesure sur un serveur compteur local",
        },
        "regle": "aucun appel avant que ce fichier existe et que la phase soit publiee",
    }
    JUGES.write_text(json.dumps(juges, ensure_ascii=False, indent=2), encoding="utf-8")
    VOLUME.write_text(json.dumps(volume, ensure_ascii=False, indent=2), encoding="utf-8")
    bar = charger_barriere()
    for phase, appels, defin in PHASES:
        if phase in bar["budget"]:
            print("[S29] phase deja publiee : %s" % phase)
            continue
        ajouter(phase, appels, "S29 %s" % defin)
    print("[S29] juges publies : %s" % JUGES.name)
    for p, n, d in PHASES:
        print("  %-18s %3d appels  %s" % (p, n, d[:60]))
    print("[S29] total publie : %d appels, 0 consomme" % volume["total_appels"])
    return juges


def etat() -> None:
    if not JUGES.exists():
        raise SystemExit("juges absents : rien ne se mesure avant 'publier'")
    j = json.loads(JUGES.read_text(encoding="utf-8"))
    v = json.loads(VOLUME.read_text(encoding="utf-8"))
    bar = charger_barriere()
    print("[S29] juges publies %s" % j["publiee"])
    for cle, d in j["defauts"].items():
        print("  %-4s %s" % (cle, d["nom"]))
    for p in v["phases"]:
        b = bar["budget"][p["phase"]]
        print("  %-18s %3d publies, %3d consommes" % (p["phase"], b["appels"], b["consomme"]))


def main() -> None:
    ap = argparse.ArgumentParser(description="S29 : les juges, avant la mesure")
    ap.add_argument("cmd", nargs="?", default="publier", choices=["publier", "etat"])
    a = ap.parse_args()
    if a.cmd == "publier":
        publier()
    else:
        etat()


if __name__ == "__main__":
    main()
