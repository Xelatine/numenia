#!/usr/bin/env python3
"""S28 phase 0 -- LA BARRIERE DES TROIS VOIES, ET LES JUGES POSES AVANT.

La mission S28 demande de traduire « toute l'intelligence du modele » sur
Numenia par trois voies ordonnees. Une voie sans juge est une intention ; on
pose donc d'abord les JUGES, puis le VOLUME, puis on ouvre les phases :

    A  compilation   le juge est la GENERALISATION sur 50 problemes jamais vus
                     par type (>= 90 % = capacite traduite, sinon table deguisee)
    B  triplets      le juge est l'examen S26 repasse : ratio >= 90 % du PROF par
                     epreuve ET zero relais-maitre sur les types couverts
    C  consolidation le juge est 1 000 additions JAMAIS VUES (>= 90 %)

Aucun de ces trois juges ne peut etre deplace apres coup : `juges.json` est
ecrit ici, avant le premier appel, et chaque mesure le relit.

La barriere S25 reste la seule porte vers le professeur. Ce fichier ne fait
qu'ajouter des phases (`s25_barriere.ajouter`) apres avoir publie leur cout.
La plus grosse depense du projet est la phase B (388 appels pour ~16 400
triplets) : c'est elle qui est chiffree nommement.

    python scripts/lab/s28_barriere.py publier
    python scripts/lab/s28_barriere.py etat
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                   # noqa: E402
from s25_barriere import ajouter, charger as charger_barriere        # noqa: E402

LAB = ROOT / "data" / "lab"
S28 = LAB / "s28"
S28.mkdir(parents=True, exist_ok=True)
JUGES = S28 / "juges.json"
VOLUME = S28 / "volume.json"

# -- les trois juges, ecrits AVANT tout appel ------------------------------
TYPES_A = (
    ("addition", "addition posee", True),
    ("soustraction", "soustraction posee", True),
    ("multiplication", "multiplication posee", True),
    ("comparaison_tri", "comparaison et tri", True),
    ("suites", "suites simples", True),
    ("code", "verification de code ligne par ligne", True),
    ("texte", "recherche structuree dans un texte", True),
    ("reformulation", "reformulation libre", False),
)

JUGES_BLOB = {
    "schema": "numenia.s28.juges/1",
    "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "nature": ("les trois juges de S28, ecrits avant le premier appel ; une regle "
               "qui ne les passe pas est publiee comme echec, jamais retiree"),
    "A3": {
        "voie": "A -- compilation",
        "question": "la regle generalise-t-elle ou recopie-t-elle ?",
        "protocole": ("50 problemes par type generes par le monde avec une graine "
                      "distincte de celle des 100 problemes d'extraction, et disjoints "
                      "de tout triplet archive ; la regle seule repond, sans professeur"),
        "seuil": 0.90,
        "verdict": ">= 90 % sur le jamais-vu = capacite traduite ; < 90 % = table deguisee, regle rejetee",
        "etancheite": ("aucune question de test ne doit apparaitre dans les 100 problemes "
                       "d'extraction ni dans un triplet (comparaison texte normalise)"),
    },
    "B2": {
        "voie": "B -- triplets",
        "question": "la table inversee retrouve-t-elle le TYPE, pas la question exacte ?",
        "protocole": ("20 % des triplets de procedure sont mis de cote AVANT l'index "
                      "(split par sha256) ; on leur pose la question et on exige que "
                      "l'index rende un triplet du meme type, puis que la regle du type "
                      "redonne le resultat du professeur"),
        "seuil_type": 0.95,
        "seuil_resultat": 0.90,
    },
    "B3": {
        "voie": "B -- triplets",
        "question": "le double monte-t-il sans telephone au maitre ?",
        "protocole": ("l'examen S26 est repasse au double-v3 ; chaque epreuve publie son "
                      "ratio au PROF et sa DECOMPOSITION : regle / triplet / copie-relais "
                      "/ relais-maitre / refus"),
        "seuil_ratio": 0.90,
        "exigence": "zero relais-maitre sur les types couverts par une regle ou un triplet",
        "etancheite": ("un item de test ne doit avoir ni la meme cle (question, fiche) "
                       "ni la meme question qu'un triplet de l'index S28"),
    },
    "C2": {
        "voie": "C -- consolidation",
        "question": "un comportement peut-il vivre dans les poids ?",
        "protocole": ("la tete est entrainee sur 10 000 additions dont les resultats sont "
                      "ceux du PROF (distillation de comportement, repetition avec erreur "
                      "corrigee) ; elle est testee sur 1 000 additions jamais vues"),
        "seuil": 0.90,
        "verdict": ">= 90 % sur le jamais-vu = premier savoir dans les poids ; echec publie avec la courbe",
        "etancheite": "les 1 000 additions de test sont disjointes des 10 000 d'entrainement",
    },
    "origines": ("chaque reponse porte son origine : REGLE compilee, TRIPLET copie, "
                 "TETE apprise, RELAIS maitre -- jamais confondues (loi 9 etendue)"),
}

PHASES = (
    ("s28_methodes", 8, "A2 : 8 appels, un par type -- le professeur enonce sa methode, sans resoudre"),
    ("s28_a2", 45, ("A2 : 7 types x 100 problemes (5 appels de 20) + 100 reformulations "
                    "(10 appels de 10) = 800 problemes resolus par le professeur")),
    ("s28_b_add", 200, "B1 : 10 000 additions, 50 par appel (entrainement de la tete en C)"),
    ("s28_b_sous", 20, "B1 : 1 000 soustractions, 50 par appel"),
    ("s28_b_mult", 20, "B1 : 1 000 multiplications, 50 par appel"),
    ("s28_b_comp", 20, "B1 : 800 comparaisons/tris, 40 par appel"),
    ("s28_b_suites", 16, "B1 : 800 suites, 50 par appel"),
    ("s28_b_code", 16, "B1 : 400 verifications de code, 25 par appel"),
    ("s28_b_texte", 34, "B1 : 800 recherches dans un texte, 24 par appel (8 passages x 3)"),
    ("s28_b_raison", 80, "B1 : 1 600 triplets de raisonnement, 20 par appel"),
    ("s28_relais", 120, "B3 : filet du juge -- items d'examen non couverts par regle ni archive"),
    ("s28_chat", 20, "C3 : questions libres du chat, relayees puis archivees"),
)
TRIPLETS_B = {
    "addition": 10000, "soustraction": 1000, "multiplication": 1000,
    "comparaison_tri": 800, "suites": 800, "code": 400, "texte": 800,
    "raisonnement": 1600,
}


def publier() -> dict:
    write_json(JUGES, JUGES_BLOB)
    total = sum(p[1] for p in PHASES)
    vol = {
        "schema": "numenia.s28.volume/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("S28 : trois voies, trois juges poses avant, une barriere sur la plus "
                   "grosse depense (B). Le total publie ne se reecrit pas."),
        "objectif": {"A": "7 types compiles, prouves sur 50 jamais vus chacun",
                     "B": "~10 000 triplets de procedure et de raisonnement",
                     "C": "un comportement dans les poids : addition sur 1 000 jamais vues"},
        "phases": [{"phase": p, "appels": n, "definition": d} for p, n, d in PHASES],
        "total_appels": total,
        "triplets_vises": TRIPLETS_B,
        "triplets_total": sum(TRIPLETS_B.values()),
        "gratuit": ("les problemes sont generes par le monde (0 appel) ; seules les "
                    "reponses du professeur coutent"),
        "juges": "data/lab/s28/juges.json (ecrit AVANT ce fichier)",
        "regle": "aucun appel avant que ce fichier existe et que la phase soit ouverte",
    }
    write_json(VOLUME, vol)
    print("[S28] juges ecrits : data/lab/s28/juges.json")
    print("[S28] volume publie : %d appels, %d triplets vises" % (total, vol["triplets_total"]))
    for p, n, d in PHASES:
        print("  %-16s %4d  %s" % (p, n, d))
    etat = charger_barriere()
    for p, n, d in PHASES:
        if p not in etat["budget"]:
            ajouter(p, n, "S28 %s" % d)
    print("[S28] phases ouvertes a la barriere S25 ; 0 appel consomme")
    return vol


def etat() -> None:
    b = charger_barriere()
    print("[S28] barriere : %d appels consommes au total" % b["consommation"]["appels"])
    for p, n, _d in PHASES:
        x = b["budget"].get(p, {})
        print("  %-16s %4d publies, %4d consommes, ouverte=%s"
              % (p, x.get("appels", 0), x.get("consomme", 0),
                 bool(b["autorisations"].get(p))))
    if JUGES.exists():
        print("[S28] juges : ecrits le %s" % json.loads(
            JUGES.read_text(encoding="utf-8"))["publiee"])


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "etat"
    if cmd == "publier":
        publier()
    else:
        etat()


if __name__ == "__main__":
    main()
