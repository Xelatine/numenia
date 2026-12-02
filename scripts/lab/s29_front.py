#!/usr/bin/env python3
"""S29 phase F1/F5 -- LA LATENCE QUE LE COMMANDITAIRE A RESSENTIE.

Le chemin du systeme met 0,2 a 6 ms : personne ne peut le sentir. Ce qui se sent,
c'est la FILE : un champ qui envoie a chaque lettre envoie 391 requetes pour une
phrase de 391 caracteres, et le serveur repond une requete a la fois (verrou
mesure). L'attente vaut donc « nombre de requetes x temps d'une reponse », et
elle grandit avec la longueur de la phrase.

Deux ingredients sont mesures, pas supposes :

    * le nombre de requetes par phrase, compte dans le navigateur (serveur
      compteur local, aucun appel au professeur) ;
    * le temps d'une reponse, mesure en F1 sur le relais vivant.

    python scripts/lab/s29_front.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

LAB = ROOT / "data" / "lab"
S29 = LAB / "s29"

# Mesures faites dans le navigateur local le 2026-12-02, sur le serveur compteur
# (--compteur : aucune connexion au professeur). La phrase est la meme des deux
# cotes : 62 mots, 391 caracteres, tapee a 15 ms par caractere.
NAVIGATEUR = {
    "quand": "2026-12-02",
    "phrase": {"mots": 62, "caracteres": 391, "frappe_ms_par_caractere": 15},
    "avant": {"page": "/?naif=1", "requetes": 391, "cartes": 391,
              "requetes_pendant_la_frappe": 391, "appels": 0},
    "apres": {"page": "/", "requetes": 1, "cartes": 1,
              "requetes_pendant_la_frappe": 0, "requetes_apres_800_ms": 1,
              "phrase_affichee_caracteres": 391, "appels": 0},
}


def _charger(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def courbe(latence: dict, mode: str) -> list[dict]:
    """mode « naif » : une requete par caractere ; « corrige » : une requete."""
    relais = {m["longueur"]: m["mediane_ms"] for m in latence["mesures"]["relais"]}
    lignes = []
    for p in latence["phrases"]["relais"]:
        n = p["longueur"]
        car = len(p["texte"])
        par_requete = relais[n] / 1000.0
        requetes = car if mode == "naif" else 1
        lignes.append({"longueur": n, "caracteres": car, "requetes": requetes,
                       "temps_par_requete_s": round(par_requete, 3),
                       "attente_percue_s": round(requetes * par_requete, 1)})
    return lignes


def construire() -> dict:
    sorties = {}
    for nom, fichier in (("avant", "avant-s29_latence.json"),
                         ("apres", "apres-s29_latence_apres_bis.json")):
        lat = _charger(S29 / fichier)
        naif = courbe(lat, "naif")
        corrige = courbe(lat, "corrige")
        r_naif = naif[-1]["attente_percue_s"] / naif[0]["attente_percue_s"]
        r_corr = corrige[-1]["attente_percue_s"] / corrige[0]["attente_percue_s"]
        out = {
            "schema": "numenia.s29.front/1",
            "nature": ("latence percue par le commanditaire : nombre de requetes x "
                       "temps d'une reponse (le serveur repond une requete a la fois)"),
            "source_latence": fichier,
            "navigateur": NAVIGATEUR,
            "modele": ("file d'attente serie : chaque requete paye le temps mesure du "
                       "relais a cette longueur ; les fragments non couverts par la "
                       "table partent au maitre, c'est le cas mesure"),
            "naif": naif, "corrige": corrige,
            "ratio_100_sur_5": {"naif": round(r_naif, 1), "corrige": round(r_corr, 2)},
            "juge_constant_20": {"naif": bool(0.8 <= r_naif <= 1.2),
                                 "corrige": bool(0.8 <= r_corr <= 1.2)},
        }
        (S29 / ("front-%s.json" % nom)).write_text(
            json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        sorties[nom] = out
        print("[F1] front %-5s : naif %s s -> %s s (x%.0f) | corrige %s s -> %s s (x%.2f)"
              % (nom,
                 format(naif[0]["attente_percue_s"], ".1f"), format(naif[-1]["attente_percue_s"], ".0f"),
                 r_naif, format(corrige[0]["attente_percue_s"], ".1f"),
                 format(corrige[-1]["attente_percue_s"], ".1f"), r_corr))
    return sorties


if __name__ == "__main__":
    construire()
