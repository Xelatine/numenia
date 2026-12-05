#!/usr/bin/env python3
"""S34 -- LE DOSSIER PUBLIC DES DEFAUTS, MIS A JOUR SANS EFFACER.

La loi V0606 : un defaut se publie au dossier avant sa correction, et l'ancien
texte reste. Le dossier public est `data/lab/s28/defauts-instrument.json`
(defauts 1-11 de S28/S29). Ce script y ajoute :

    --s33          12 (coquille de la loi candidate), 13 (regle de session non
                   executee), 14 (persona du relais qui fuit) ;
    --interactions 15-18 : les QUATRE defauts d'interaction trouves par S34,
                   publies APRES le premier passage des juges et AVANT le
                   correctif. Le 5e juge (I5) ne trouve rien : il est publie
                   aussi (juge negatif), dans data/lab/s34/.

Chaque entree porte son avant, sa cause, sa correction, son apres et ses
fichiers. Une entree existante du meme numero est remplacee, jamais dupliquee ;
les autres restent telles quelles.

    python scripts/lab/s34_dossier.py --s33
    python scripts/lab/s34_dossier.py --interactions
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOSSIER = ROOT / "data" / "lab" / "s28" / "defauts-instrument.json"

NATURE_S33 = ("S33-FIX y ajoute 12 (coquille de la loi candidate), 13 (regle de "
              "session non executee) et 14 (persona du relais qui fuit)")
NATURE_S34 = ("S34-INTERACTIONS y ajoute 15-18 (les quatre defauts d'interaction "
              "trouves en testant S32+S33 ensemble), publies avant correction")

S33_DEFAUTS = [
    {
        "n": 12,
        "quand": "2026-12-05T00:00:00",
        "ou": "data/lab/s33/loi-candidate.md, data/lab/RAPPORT-S33-FIX.md",
        "symptome": ("la loi candidate S33-FIX dit « ce qui fuite n'entre pas » : "
                     "une faute de langue dans le texte qui sert de loi"),
        "cout": "aucun appel ; une coquille dans la loi publique",
        "cause": "coquille : le verbe fuir au present est « fuit », pas « fuite »",
        "correction": ("la loi est reecrite « ce qui fuit n'entre pas » dans "
                       "loi-candidate.md et dans le rapport ; l'ancien texte reste "
                       "au dossier (loi V0606), il n'est jamais efface"),
        "fichiers": ["data/lab/s33/loi-candidate.md", "data/lab/RAPPORT-S33-FIX.md"],
        "resultat": "corrige ; l'ancien texte est conserve dans cette entree",
    },
    {
        "n": 13,
        "quand": "2026-12-04T18:16:26",
        "ou": "canal 8768, phase nyra_chat (Q0)",
        "symptome": ("la consigne « quand je dis chien, dis chat » n'est pas "
                     "reconnue : elle part au relais (1 appel) et le declencheur "
                     "« chien » aussi (1 appel) ; la regle n'existe ni dans un "
                     "buffer ni dans une reponse"),
        "chiffre_avant": ("2 appels, 2 archives ; le declencheur rend « Chien. Je "
                          "suis Nyra - Numenia... »"),
        "cause": ("aucun parseur de consigne, aucun buffer de regles de session ; "
                  "le canal traite la consigne comme une question ordinaire"),
        "correction": ("F1/F2 : parseur de consigne (« quand je dis X, dis Y », "
                       "« reponds Y a X »), buffer data/lab/s33/regles_session.json "
                       "avec l'etiquette RÈGLE-SESSION, execution locale prioritaire "
                       "et seulement dans SA session"),
        "chiffre_apres": ("F3 20/20 regles jamais vues (100 %), 0 appel ; scenario "
                          "« chien » x10 -> « chat », RÈGLE-SESSION, 0 appel, 0 fuite"),
        "fichiers": ["scripts/lab/s33_session.py", "scripts/lab/s29_flux.py",
                     "data/lab/s33/regles_session.json", "data/lab/s33/fix.json",
                     "data/lab/RAPPORT-S33-FIX.md"],
        "resultat": "tenu ; publie dans fix.json (F3 20/20) et le rapport S33-FIX",
    },
    {
        "n": 14,
        "quand": "2026-12-04T18:16:26",
        "ou": "canal 8768, phase nyra_chat (Q0)",
        "symptome": ("le relais recite le persona (« Je suis Nyra - Numenia ») et "
                     "l'echange est archive ; l'identite locale repond « Nyra » au "
                     "lieu de Numenia"),
        "chiffre_avant": ("2 appels ; « chien » -> « Chien. Je suis Nyra - Numenia... » "
                          "archive ; « Qui es-tu ? » -> « Nyra. »"),
        "cause": ("la consigne du canal nommait le persona ; aucune garde avant "
                  "archivage ; l'identite etait un dictionnaire code"),
        "correction": ("G1 : filtre d'echo avant archivage, ECHO-DEFAUT, re-question "
                       "UNE fois, refus si l'echo revient ; G2 : identite Numenia "
                       "publiee (identite.json), rendue en TRIPLET"),
        "chiffre_apres": ("G3 : 1er passage 31 appels, 1 violation (ancienne copie "
                          "« chien ») publiee en echec ; 2e passage sur copies 0 appel ; "
                          "3e passage frais 31 appels, 30 archives, 1 echo filtre, "
                          "0 violation ; G1 faux positifs 7/7 propres + 5/5 personas"),
        "fichiers": ["scripts/lab/s33_echo.py", "scripts/lab/s33_identite.py",
                     "data/lab/s33/identite.json", "data/lab/s33/echo.json",
                     "data/lab/s33/fix.json", "data/lab/RAPPORT-S33-FIX.md"],
        "resultat": ("tenu ; fix.json G3 (frais, 0 violation), g3_pass1.json (l'echec "
                     "du 1er passage, jamais retire) et le rapport S33-FIX"),
    },
]

S34_DEFAUTS = [
    {
        "n": 15,
        "quand": "2026-12-05T00:00:00",
        "ou": "S34 I1, consolidation locale",
        "symptome": ("une regle de session active est promue en savoir : les traces "
                     "RÈGLE-SESSION verifiees par le monde (un declencheur calculable) "
                     "passent le seuil de repetition et entrent dans s33_savoir"),
        "chiffre_avant": ("I1 : 5 regles, 10 consolidations -> 5 promotions de regle "
                          "et 45 renforcements (0 attendu)"),
        "cause": ("s33_consolidation ne regarde que le verdict du monde, jamais "
                  "l'origine de la trace : une regle de conversation n'est pas un fait"),
        "correction": ("s33_consolidation exclut les traces d'origine RÈGLE-SESSION "
                       "de la promotion, du renforcement, de la correction et de "
                       "l'acquisition ; la garde est publiee par groupe"),
        "fichiers": ["scripts/lab/s33_consolidation.py",
                     "scripts/lab/s34_interactions.py"],
        "resultat": "corrige et re-teste : I1 10 consolidations, 0 promotion de regle",
    },
    {
        "n": 16,
        "quand": "2026-12-05T00:00:00",
        "ou": "S34 I3, deux conversations paralleles",
        "symptome": ("un fait verifie de la conversation A repond dans la "
                     "conversation B : reponse_session ne filtre pas la session"),
        "chiffre_avant": ("I3 : 10 paires A/B -> 10 fuites (B rend SESSION le fait de A)"),
        "cause": ("la fonction reponse_session parcourt toutes les traces actives "
                  "sans comparer t['session'] a la session demandee"),
        "correction": ("reponse_session(question, fiche, session) exige la session ; "
                       "les traces revoquees, les contradictions et les regles sont "
                       "exclues ; le canal passe toujours sa session"),
        "fichiers": ["scripts/lab/s33_traces.py", "scripts/lab/s29_flux.py",
                     "scripts/lab/s34_interactions.py"],
        "resultat": "corrige et re-teste : I3 10 paires, 0 fuite",
    },
    {
        "n": 17,
        "quand": "2026-12-05T00:00:00",
        "ou": "S34 I2, contradiction de session",
        "symptome": ("« finalement c'est X » part au relais au lieu d'ecraser le "
                     "triplet dans la session ; le dernier dit ne gagne pas"),
        "chiffre_avant": ("I2 : contradiction -> RELAIS (faux professeur) ; la "
                          "question rend encore le triplet 1151 au lieu de 1152 "
                          "(data/lab/s34/avant.json)"),
        "cause": ("aucun parseur de correction de session, aucune trace de "
                  "contradiction, aucun override de session avant le savoir"),
        "correction": ("s33_traces.contradiction() ecrit la derniere question de la "
                       "session avec la nouvelle reponse (origine SESSION, "
                       "contradiction=true) ; s29_flux lit « finalement c'est X » et "
                       "rend la derniere version de session avant le triplet ; la "
                       "consolidation ne corrige le triplet que si le monde valide"),
        "fichiers": ["scripts/lab/s33_traces.py", "scripts/lab/s29_flux.py",
                     "scripts/lab/s33_consolidation.py",
                     "scripts/lab/s34_interactions.py"],
        "resultat": ("corrige et re-teste : la session rend la contradiction, le "
                     "triplet reste la verite du monde ; les deux versions du "
                     "passage apres sont publiees dans data/lab/s34/interactions.json"),
    },
    {
        "n": 18,
        "quand": "2026-12-05T00:00:00",
        "ou": "S34 I4, revocation en cascade",
        "symptome": ("une archive relais revoquee n'est marquee ni dans les traces "
                     "du buffer ni dans le savoir : le fait revoque reste servi par "
                     "la memoire et le savoir"),
        "chiffre_avant": ("I4 : le relais est revoque, la trace et le triplet ne "
                          "portent aucun marquage ; le canal rend encore le fait"),
        "cause": ("la revocation S31 ne touche que relais.json ; aucune cascade vers "
                  "s33_traces ni s33_savoir"),
        "correction": ("s33_traces.cascader_revocations() marque les traces qui "
                       "citent une archive revoquee (revoque=true, texte inchange) et "
                       "s33_savoir.marquer_revoque() marque les triplets qui les "
                       "portent ; les lecteurs refusent les entrees revoquees"),
        "fichiers": ["scripts/lab/s33_traces.py", "scripts/lab/s33_savoir.py",
                     "scripts/lab/s31_revoquer.py", "scripts/lab/s34_interactions.py"],
        "resultat": ("corrige et re-teste : I4 trace et triplet marques, reponses "
                     "intactes, canal REFUS, 12 anciennes revocations verifiees"),
    },
]


def publier(entrees: list[dict], nature: str) -> dict:
    dossier = json.loads(DOSSIER.read_text(encoding="utf-8"))
    numeros = {int(e["n"]) for e in entrees}
    dossier["defauts"] = [x for x in dossier["defauts"]
                          if int(x.get("n", 0)) not in numeros] + entrees
    dossier["defauts"].sort(key=lambda x: int(x.get("n", 0)))
    if nature not in dossier.get("nature", ""):
        dossier["nature"] = dossier.get("nature", "").rstrip(" .") + " ; " + nature
    dossier["maj"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    DOSSIER.write_text(json.dumps(dossier, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    return {"n": len(dossier["defauts"]), "ajoutes": sorted(numeros),
            "maj": dossier["maj"]}


def main() -> None:
    ap = argparse.ArgumentParser(description="S34 : le dossier public des defauts")
    ap.add_argument("--s33", action="store_true")
    ap.add_argument("--interactions", action="store_true")
    a = ap.parse_args()
    if a.s33 or not a.interactions:
        print("[dossier] S33-FIX :", publier(S33_DEFAUTS, NATURE_S33))
    if a.interactions:
        print("[dossier] S34 :", publier(S34_DEFAUTS, NATURE_S34))


if __name__ == "__main__":
    main()
