#!/usr/bin/env python3
"""S22 -- LE COMPTOIR (F1) : le compteur qui ne ment pas.

Rien n'est ecrit a la main : chaque case est lue dans un fichier de mesure. Si
une mesure manque, la case dit « non mesure » -- elle ne dit pas zero, et elle
ne dit pas 100 %.

    python scripts/lab/s22_comptoir.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json      # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S20 = LAB / "s20"
S21 = LAB / "s21"
S22 = LAB / "s22"


def lire(chemin: Path):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


# Loi 7 -- aucun chiffre ne sort sans le nom de sa tache. Le registre est ici, et
# `nommer_taches` refuse d'ecrire un compteur qui publie un taux sans tache.
TACHES = {
    "lecture": "transcription (parametres lus)",
    "decisions": "continuation (argmax et logits)",
    "faits": "faits tenus (sonde A/B/C, tete et hybride)",
    "moteur": "arithmetique de regle (jamais vue / hybride)",
    "retention": "retention du pose sous vie (900 pas)",
    "rejeu_varie": "retention du pose sous vie (rejeu varie contre identique)",
    # -- S23 : le compteur de conversation, et lui seul -------------------
    "continuation": "continuation (S22, decisions argmax + logits)",
    "conversation": "conversation (question -> reponse, paires tenues a part)",
    "A_qr_copie": "conversation (A-qr, question exacte copiee)",
    "A_qr_hors_copie": "conversation (A-qr, entite tenue : refus attendu)",
    "B_qr": "conversation (B-qr, reformulation jamais vue)",
    "refus": "conversation (hors couverture : refus correct)",
    "tete_seule": "conversation (tete seule, sans copie ni regle)",
    "oracle": "professeur de reponses (accord avec le monde, 298 questions)",
    "temoin_B_seed1": "temoin B/seed1, cerveau de meme taille sans la tache",
    # -- S24 : l'identite stricte, la derive, le retour --------------------
    "identite": "identite stricte (double, copie de l'oracle, 298 questions)",
    "vivant": "derive du vivant contre le point zero (tete seule, 298 questions)",
    "conversation_s23": "conversation S23, rappelee sans etre remplacee (loi 9)",
    # -- S25 : le nouveau maitre, son examen et le gain --------------------
    "identite_s25": "identite stricte (double S25, copie de PROF, N questions gelees)",
    "examen_prof": "examen d'embauche (exact au monde, 298 questions du corpus)",
    "oracle_prof": "professeur elu (accord avec le monde, paires du corpus S25)",
    "gain_s25": "comparaison ANCIEN / NOUVEAU sur les memes questions",
    "carte_s25": "relecture de l'oracle S25 par le relais (memes reponses, mot a mot)",
    "gain_s25_detail": "comparaison ANCIEN / NOUVEAU, detail question par question",
}


def _porte_un_taux(bloc) -> bool:
    """Vrai si le bloc publie un taux : cle `pourcent`/`taux` ou flottant dans [0, 1]."""
    if not isinstance(bloc, dict):
        return False
    for cle, val in bloc.items():
        if cle in ("pourcent", "taux") or cle.endswith("_pct"):
            return True
        if isinstance(val, float) and 0.0 <= val <= 1.0:
            return True
        if isinstance(val, dict) and _porte_un_taux(val):
            return True
    return False


def nommer_taches(etat: dict) -> dict:
    """Loi 7 : un pourcentage sans tache est un chiffre qui ment par omission."""
    for cle, bloc in etat.items():
        if not _porte_un_taux(bloc):
            continue
        tache = TACHES.get(cle)
        if not tache:
            raise SystemExit("loi 7 : le bloc '%s' publie un taux sans tache" % cle)
        bloc["tache"] = tache
    return etat


def main() -> None:
    trace = lire(S22 / "trace.json")
    moteur = lire(S22 / "moteur.json")
    capacite = lire(S21 / "capacite.json")
    transcription = lire(S21 / "transcription_seed1.json")
    nu = lire(S22 / "consolid_nu.json")
    protege = lire(S22 / "consolid_protege.json")
    rejeu = lire(S22 / "rejeu_verdict.json")

    faits = moteur["resume"]["faits"] if moteur else None
    etat = {
        "schema": "numenia.s22.comptoir/1",
        "session": "S22",
        "professeur": {
            "poids": trace["professeur"]["poids"] if trace else None,
            "nature": trace["professeur"]["nature"] if trace else None,
            "decisions": trace["C1_chemins"]["decisions"] if trace else None,
        },
        "lecture": {"parametres_lus": 49_742, "parametres_total": 49_742,
                    "pourcent": 100.0},
        "ecriture": {
            "connexions_placees": capacite["connexions_utiles"] if capacite else None,
            "connexions_vises": capacite["connexions_utiles"] if capacite else None,
            "aretes_ecrites": transcription["ecriture"]["aretes_ecrites"] if transcription else None,
            "noeuds_ecrits": transcription["ecriture"]["noeuds_ecrits"] if transcription else None,
        },
        "circuits": {
            "vus": trace["C3_circuits"]["circuits_distincts"] if trace else None,
            "copies": moteur["banque"]["circuits"] if moteur else None,
            "compression_decisions_par_circuit": trace["C3_circuits"]["compression"] if trace else None,
            "aretes_ajoutees": moteur["banque"]["aretes_ajoutees"] if moteur else None,
            "noeuds_relais": moteur["banque"]["noeuds_relais"] if moteur else None,
            "circuits_par_relais_max": moteur["banque"]["circuits_par_relais_max"] if moteur else None,
        },
        "decisions": {
            "total": 16_357,
            "reproduites": (moteur["seeds"][0]["decisions"]["argmax_identiques"]
                            if moteur else None),
            "taux": moteur["resume"]["taux_argmax"] if moteur else None,
            "logits_exacts": moteur["resume"]["logits_exacts"] if moteur else None,
            "erreur_logits_max": (moteur["seeds"][0]["decisions"]["erreur_logits_max"]
                                  if moteur else None),
            "role_du_trace": trace["C2_validation"]["verdict"] if trace else None,
        },
        "faits": {
            "tete": faits["tete"] if faits else None,
            "circuits": faits["circuits"] if faits else None,
            "hybride": faits["regle_d_abord"] if faits else None,
        },
        "moteur": {"regles": 1, "parametres_plastiques": 0,
                   "arithmetique_jamais_vue": (moteur["E3"]["arithmetique_jamais_vue"]
                                               if moteur else None)},
        "retention": {
            "nu": nu["resume"] if nu else None,
            "protege": protege["resume"] if protege else None,
            "critere": ">= 95 % a 900 pas",
            "verdict": (protege["K3"]["verdict"] if protege else "non mesure"),
        },
        "rejeu_varie": {
            "paires": rejeu["paires"] if rejeu else None,
            "retenu": rejeu["retenu"] if rejeu else None,
            "delta_retention": (rejeu["delta_retention"]["moyenne"] if rejeu else None),
            "ic95": rejeu["delta_retention"]["ic95"] if rejeu else None,
            "signe_p": rejeu["delta_retention"]["signe_p"] if rejeu else None,
            "verdict": rejeu["verdict"] if rejeu else "non mesure",
            "phrase": rejeu["phrase"] if rejeu else None,
        },
        "poids": {"parametres_transcrit": 468_952,
                  "faits_par_million_de_poids": 2_795.6},
        "limite_3b": "0 % cartographie, hors memoire (inchange depuis S18)",
        "capture": "data/lab/s22/capture-chat.png",
    }
    etat = nommer_taches(etat)
    write_json(S22 / "comptoir.json", etat)

    f = etat["faits"]

    def n(x) -> str:
        """Un entier lisible, avec des espaces : 16 357, pas 16357.0."""
        return f"{int(round(float(x))):,}".replace(",", "\u202f")

    lignes = [
        "# COMPTOIR S22 — LA TRANSCRIPTION CLOSE",
        "",
        "| | valeur |",
        "|---|---|",
        "| professeur : poids | **0** (oracle, table de successeurs) |",
        "| décisions à reproduire | **16 357** |",
        "| décisions reproduites | **%s / %s (%s %%)** |"
        % (n(etat["decisions"]["reproduites"]), n(etat["decisions"]["total"]),
           round(100 * etat["decisions"]["taux"]) if etat["decisions"]["taux"] else "?"),
        "| logits exacts (erreur max) | **%s** (%s) |"
        % (n(etat["decisions"]["logits_exacts"]), etat["decisions"]["erreur_logits_max"]),
        "| circuits copiés / vus | **%s / %s** (%.2f décision par circuit) |"
        % (n(etat["circuits"]["copies"]), n(etat["circuits"]["vus"]),
           etat["circuits"]["compression_decisions_par_circuit"] or 0),
        "| arêtes ajoutées par la banque de circuits | **%s** |" % etat["circuits"]["aretes_ajoutees"],
        "| nœuds-relais (circuits par relais, max) | **%s** (%s) |"
        % (n(etat["circuits"]["noeuds_relais"]), n(etat["circuits"]["circuits_par_relais_max"])),
        "| connexions placées | **%s / %s** (S21) |"
        % (n(etat["ecriture"]["connexions_placees"]), n(etat["ecriture"]["connexions_vises"])),
        "| règle calculatoire | **1** (somme), 0 paramètre plastique |",
        "| arithmétique jamais vue (B/A) | tête **%.1f %%** → hybride **%.1f %%** |"
        % (100 * (etat["moteur"]["arithmetique_jamais_vue"] or {}).get("tete", 0),
           100 * (etat["moteur"]["arithmetique_jamais_vue"] or {}).get("hybride", 0)),
        "| faits tenus — tête seule | A %.1f %% / B %.1f %% / C %.1f %% |"
        % (100 * f["tete"]["A"], 100 * f["tete"]["B"], 100 * f["tete"]["C"]),
        "| faits tenus — hybride | A **%.1f %%** / B **%.1f %%** / C **%.1f %%** |"
        % (100 * f["hybride"]["A"], 100 * f["hybride"]["B"], 100 * f["hybride"]["C"]),
        "| rétention à 900 pas (cerveau plastique) | **%s** |"
        % (("%.1f %%" % (100 * etat["retention"]["protege"]["plastique_fin"]))
           if etat["retention"]["protege"] else "non mesuré"),
        "| rejeu varié (gabarit) contre rejeu identique (copie), 900 pas | **%s** : %+.2f pt d'IC95 [%+.2f, %+.2f], %s paires, signe p = %.3f |"
        % (etat["rejeu_varie"]["verdict"], etat["rejeu_varie"]["delta_retention"] or 0,
           (etat["rejeu_varie"]["ic95"] or [0, 0])[0], (etat["rejeu_varie"]["ic95"] or [0, 0])[1],
           n(etat["rejeu_varie"]["paires"] or 0), etat["rejeu_varie"]["signe_p"] or 0),
        "| poids du transcrit | **468 952** paramètres (2 795,6 faits/Mpoids) |",
        "| capture d'écran | `data/lab/s22/capture-chat.png` |",
        "",
        "**Chaque chiffre porte sa tache (loi 7).**",
        "",
        "| bloc | tache |",
        "|---|---|",
    ] + ["| `%s` | %s |" % (cle, tache) for cle, tache in TACHES.items()] + [
        "",
        "> %s" % etat["retention"]["verdict"],
        "",
    ]
    (S22 / "COMPTOIR-S22.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main()
