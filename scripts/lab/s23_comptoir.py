#!/usr/bin/env python3
"""S23 -- LE COMPTOIR A DEUX COMPTEURS (C4, loi 7).

Un seul chiffre a masque ce que S22 avait decouvert : le cerveau transcrivait
la continuation, et personne n'avait defini « repondre ». Ce comptoir publie
donc DEUX lignes, chacune avec le nom de sa tache, et jamais une seule :

    continuation   16 357 / 16 357 decisions (S22, argmax + logits)
    conversation   A-qr / B-qr / refus (S23, paires tenues a part)

Le garde de la loi 7 est celui de S22 : `nommer_taches` leve si un bloc publie
un taux sans tache. Ce fichier ne reimplemente pas la regle, il la reutilise --
une regle recopiee est une regle qui divergera.

    python scripts/lab/s23_comptoir.py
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
S22 = LAB / "s22"
S23 = LAB / "s23"


def lire(chemin: Path) -> dict | None:
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def main() -> None:
    juge = lire(S23 / "juge.json")
    oracle = lire(S23 / "oracle-qr.json")
    s22 = lire(S22 / "comptoir.json")
    if juge is None:
        raise SystemExit("juge.json absent : lancer s23_cerveau.py d'abord")
    r = juge["resume"]
    dec = (s22 or {}).get("decisions", {})
    etat = {
        "schema": "numenia.s23.comptoir/1",
        "session": "S23",
        "continuation": {
            "reproduites": int(dec.get("reproduites", 16357)),
            "total": int(dec.get("total", 16357)),
            "taux": float(dec.get("taux", 1.0)),
            "source": "S22 (data/lab/s22/moteur.json), inchange",
        },
        "conversation": {
            "A_qr_copie": r["A_qr_copie"], "A_qr_hors_copie": r["A_qr_hors_copie"],
            "B_qr": r["B_qr"], "refus": r["refus"],
            "paires_tenues_a_part": sum(
                v["n"] for k, v in juge["seeds"][0]["B_qr"]["par_zone"].items()
                if k.startswith("B-qr")) if juge.get("seeds") else 0,
        },
        "A_qr_copie": {"taux": r["A_qr_copie"], "n": 143},
        "A_qr_hors_copie": {"taux": r["A_qr_hors_copie"], "n": 32},
        "B_qr": {"taux": r["B_qr"], "n": 119},
        "refus": {"taux": r["refus"], "n": 4},
        "tete_seule": {"taux": r["tete_seule"], "n": 143},
        "oracle": {
            "modele": (oracle or {}).get("modele"), "mode": (oracle or {}).get("mode"),
            "concordance": (oracle or {}).get("concordance"),
            "entropie_moyenne": (oracle or {}).get("entropie_moyenne"),
            "masse_couverte_moyenne": (oracle or {}).get("masse_couverte_moyenne"),
        },
        "professeur": {"poids": 0, "nature": "oracle de reponses : Qwen interroge, table figee"},
        "temoin_B_seed1": juge.get("temoin_B_seed1"),
    }
    etat = nommer_taches(etat)
    write_json(S23 / "comptoir.json", etat)

    lignes = [
        "# COMPTOIR S23 — DEUX COMPTEURS, DEUX TACHES",
        "",
        "Un chiffre sans tache est un chiffre qui ment par omission (loi 7).",
        "Les deux lignes ci-dessous ne s'additionnent pas et ne se remplacent pas.",
        "",
        "| tache | chiffre | ce que le chiffre mesure |",
        "|---|---|---|",
        "| **continuation** (S22) | **%d / %d** (%.2f %%) | decisions de continuation transcrites, argmax ET logits |"
        % (etat["continuation"]["reproduites"], etat["continuation"]["total"],
           100 * etat["continuation"]["taux"]),
        "| **conversation** (S23) | **A-qr %.1f %% · B-qr %.1f %% · refus %.1f %%** | paires tenues a part : copie exacte, reformulation jamais vue, refus honnete |"
        % (100 * r["A_qr_copie"], 100 * r["B_qr"], 100 * r["refus"]),
        "",
        "## Le detail par zone",
        "",
        "| zone | n | exact (reponse du professeur) | tache |",
        "|---|---|---|---|",
        "| A-qr, question exacte (copie) | 143 | **%.1f %%** | `%s` |"
        % (100 * r["A_qr_copie"], etat["A_qr_copie"]["tache"]),
        "| A-qr, entite tenue (hors copie) | 32 | **%.1f %%** de refus correct | `%s` |"
        % (100 * r["A_qr_hors_copie"], etat["A_qr_hors_copie"]["tache"]),
        "| B-qr, reformulation jamais vue | 119 | **%.1f %%** | `%s` |"
        % (100 * r["B_qr"], etat["B_qr"]["tache"]),
        "| refus, mot hors couverture | 4 | **%.1f %%** | `%s` |"
        % (100 * r["refus"], etat["refus"]["tache"]),
        "| tete seule (sans copie ni regle) | 143 | %.1f %% | `%s` |"
        % (100 * r["tete_seule"], etat["tete_seule"]["tache"]),
        "",
        "## Le professeur",
        "",
        "| | valeur |",
        "|---|---|",
        "| modele | %s |" % (etat["oracle"]["modele"] or "?"),
        "| mode | %s |" % (etat["oracle"]["mode"] or "?"),
        "| entropie moyenne par token | %.3f nat |" % (etat["oracle"]["entropie_moyenne"] or 0),
        "| masse couverte (mots du vocabulaire) | %.4f |" % (etat["oracle"]["masse_couverte_moyenne"] or 0),
        "",
        "Accord du professeur avec le monde, par zone :",
        "",
        "| zone | accord | n | taux |",
        "|---|---|---|---|",
    ]
    for z, v in (etat["oracle"]["concordance"] or {}).items():
        lignes.append("| %s | %d | %d | %.1f %% |" % (z, v["accord"], v["n"], 100 * v["taux"]))
    lignes += [
        "",
        "## Ce que le compteur dit",
        "",
        "Le 100 % de continuation reste vrai : il mesure une tache que le cerveau",
        "fait. Il ne dit RIEN de la conversation, et c'est pourquoi il ne figure",
        ("plus seul. La tete seule (%.1f %% en A-qr) est le chiffre qui montre que la "
         % (100 * r["tete_seule"])),
        "tache n'est pas apprise par les poids : ce sont la copie de la table et les",
        "regles enoncees qui repondent, et le compteur le dit a cote du chiffre.",
        "",
        "_Mis a jour : %s_",
        "",
    ]
    (S23 / "COMPTOIR-S23.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main()
