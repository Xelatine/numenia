#!/usr/bin/env python3
"""S31 -- LES JUGES, POSES AVANT LE PREMIER MOT PRONONCE ET LA PREMIERE MESURE.

Rien de S31 n'est mesure avant que ce fichier n'existe. Il publie les cinq
juges, leurs seuils et leur methode, puis ouvre a la barriere les deux phases de
S31 avec un cout de ZERO appel -- parce que la voix et le corps sont des
organes locaux : un appel dans cette chaine serait un defaut, pas une depense.

    V1  latence vocale     premier son < 600 ms apres le premier caractere,
                           20 questions, mesure a l'arrivee reelle du 1er
                           segment sur le canal (HTTP/SSE), pas en processus
    V1  file audio         aucun silence > 500 ms entre deux segments
    V2  corps              la bouche suit le RMS du son joue (~60 Hz) ; le
                           clignement est aleatoire 2-6 s ; le balancement est
                           doux ; la bouche s'arrete au dernier mot
    V3  origine            les yeux et le liseré portent l'origine qui parle,
                           et le badge texte reste (les deux preuves)
    V4  recul              son coupe ET re-synthese : jamais de son sous un
                           texte efface
    V5  cout               0 appel sur toute la chaine voix + corps
    V5  blanc              aucun silence > 1 000 ms au milieu d'une reponse
    V5  planchers S30      identite 1 418/1 418, B3 sans relais >= 0,95

    python scripts/lab/s31_juges.py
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

S31 = ROOT / "data" / "lab" / "s31"
S31.mkdir(parents=True, exist_ok=True)
JUGES = S31 / "juges.json"

PHASES = (
    ("s31_voix", 0,
     "S31 V1 : la voix est un ORGANE LOCAL (Piper fr_FR-siwis-medium, onnxruntime "
     "CPU). Toute la chaine est locale : 0 appel publie, 0 appel possible. Un appel "
     "dans cette phase serait un defaut de conception, pas une depense."),
    ("s31_corps", 0,
     "S31 V2/V3 : le corps (couches SVG, bouche RMS, clignement, balancement, "
     "origine en couleur) vit dans le front du canal. 0 appel publie."),
)

PLANCHERS = ("identite 1418/1418 triplets, B3 sans relais >= 0,95 (mesure S30 "
             "conservee telle quelle : S31 ne touche ni l'archive, ni les regles, "
             "ni les poids)")


def juges() -> dict:
    out = {
        "schema": "numenia.s31.juges/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("les juges de S31, ecrits avant le premier son ; un juge qui "
                   "echoue est publie en echec, jamais retire ni reecrit"),
        "V1": {
            "latence_voix": {
                "seuil_ms": 600, "n": 20,
                "methode": ("sur 20 questions locales, mesurer l'ecart entre "
                            "l'arrivee du 1er caractere (evenement `local`) et "
                            "l'arrivee du 1er segment audio (evenement `voix`) sur "
                            "le meme flux SSE, plus la reelle mise en file du "
                            "navigateur"),
                "echec": "un seul depassement est publie comme echec",
            },
            "file_audio": {
                "silence_max_ms": 500,
                "methode": ("somme des durees des segments recus contre l'heure "
                            "d'arrivee de chacun : un segment doit arriver avant "
                            "la fin de celui qui le precede"),
            },
            "segmentation": ("le premier segment est court (<= 46 car.) : c'est lui "
                             "qui fixe la latence ; les suivants longent le debit"),
        },
        "V2": {
            "bouche": {"frequence_hz": 60,
                       "source": "RMS de l'AnalyserNode sur le gain de sortie (le son joue)",
                       "arret": "bouche = 0 des la fin de la derniere source ; ⛔ jamais de bouche qui mache"},
            "clignement": {"min_s": 2, "max_s": 6, "duree_ms": 95},
            "balancement": {"amplitude_deg": 1.1, "periode_s": 6.5, "nature": "doux"},
            "corps": ("couches SVG (lueur, corps, visage, cheveux, yeux, paupieres, "
                      "bouche, liseré) : pas de .model3.json libre trouve sur la "
                      "machine, le premier pas livre est un corps en couches "
                      "animables, pas une image plate"),
        },
        "V3": {
            "regle": "couleur des yeux + liseré = origine qui parle (REGLE/TRIPLET/TETE/RELAIS)",
            "preuves": "la couleur ET le badge texte, jamais l'un sans l'autre",
        },
        "V4": {
            "regle": ("si le flux recule (S29), le son du segment recule est coupe "
                      "(generation incrementee) et le texte est re-synthetise : "
                      "aucun son ne survit a son texte"),
            "mesure": "recul provoque sur une phrase en cours de lecture : joues = 0, bouche = 0",
        },
        "V5": {
            "cout": {"appels_attendus": 0, "phase": "s31_voix"},
            "blanc": {"silence_max_ms": 1000},
            "planchers_s30": {"identite": "1418/1418", "b3_ratio_min": 0.95,
                              "mesure": PLANCHERS},
            "synchro": {"n": 10, "decalage_max_ms": 100,
                        "methode": ("trace ~60 Hz de [rms, bouche] pendant 10 phrases ; "
                                    "decalage = argmax de la correlation croisee ; "
                                    "0 frame = 0 ms, 1 frame = ~17 ms")},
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
    print("[juges] V1 latence < %d ms sur %d questions | file < %d ms"
          % (j["V1"]["latence_voix"]["seuil_ms"], j["V1"]["latence_voix"]["n"],
             j["V1"]["file_audio"]["silence_max_ms"]))
    print("[juges] V5 cout = %d appel | blanc < %d ms | planchers S30 conserves"
          % (j["V5"]["cout"]["appels_attendus"], j["V5"]["blanc"]["silence_max_ms"]))
    barrierer()


if __name__ == "__main__":
    main()
