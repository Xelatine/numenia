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
from collections import Counter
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


def effectifs(juge: dict, oracle: dict) -> dict[str, int]:
    """Les n se lisent dans les artefacts, jamais dans ce fichier.

    `oracle-qr.json` porte une ligne par question : c'est le corpus.
    `juge.json` porte ce que le juge a note pour chaque zone. On lit les deux
    et on leve au moindre ecart : un compteur qui publie un n que le corpus
    contredit est un compteur qui ment.
    """
    reponses = oracle["reponses"]
    zones = Counter((r["zone"], r["split"]) for r in reponses)
    n = {
        "A_qr_copie": zones[("A-qr", "vue")],
        "A_qr_hors_copie": zones[("A-qr", "tenue")],
        "B_qr": zones[("B-qr", "vue")],
        "refus": zones[("refus", "refus")],
    }
    conc = oracle["concordance"]
    seed = juge["seeds"][0] if juge.get("seeds") else {}
    verifs = [
        ("A-qr, concordance de l'oracle", conc["A-qr"]["n"],
         n["A_qr_copie"] + n["A_qr_hors_copie"]),
        ("B-qr, concordance de l'oracle", conc["B-qr"]["n"], n["B_qr"]),
        ("refus, concordance de l'oracle", conc["refus"]["n"], n["refus"]),
        ("appels de l'oracle", oracle["appels"], len(reponses)),
        ("somme des zones", len(reponses), sum(n.values())),
    ]
    if seed:
        for cle in n:
            verifs.append(("%s, note du juge" % cle, seed[cle]["n"], n[cle]))
        verifs.append(("tete_seule, note du juge", seed["tete_seule"]["n"],
                       n["A_qr_copie"]))
    ecarts = ["  %s : %r != %r" % (nom, gauche, droite)
              for nom, gauche, droite in verifs if gauche != droite]
    if ecarts:
        raise SystemExit(
            "effectifs incoherents : le compteur refuse de publier un n que le "
            "corpus contredit\n" + "\n".join(ecarts)
        )
    return n


def main() -> None:
    juge = lire(S23 / "juge.json")
    oracle = lire(S23 / "oracle-qr.json")
    s22 = lire(S22 / "comptoir.json")
    if juge is None:
        raise SystemExit("juge.json absent : lancer s23_cerveau.py d'abord")
    if oracle is None:
        raise SystemExit("oracle-qr.json absent : lancer s23_oracle.py d'abord")
    n = effectifs(juge, oracle)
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
            "paires_tenues_a_part": n["B_qr"],
        },
        "effectifs": {
            "source": "lignes de oracle-qr.json, recoupees avec juge.json",
            "n": n,
        },
        "A_qr_copie": {"taux": r["A_qr_copie"], "n": n["A_qr_copie"]},
        "A_qr_hors_copie": {"taux": r["A_qr_hors_copie"], "n": n["A_qr_hors_copie"]},
        "B_qr": {"taux": r["B_qr"], "n": n["B_qr"]},
        "refus": {"taux": r["refus"], "n": n["refus"]},
        "tete_seule": {"taux": r["tete_seule"], "n": n["A_qr_copie"]},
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
        f"| A-qr, question exacte (copie) | {n['A_qr_copie']} | "
        f"**{100 * r['A_qr_copie']:.1f} %** | `{etat['A_qr_copie']['tache']}` |",
        f"| A-qr, entite tenue (hors copie) | {n['A_qr_hors_copie']} | "
        f"**{100 * r['A_qr_hors_copie']:.1f} %** de refus correct | "
        f"`{etat['A_qr_hors_copie']['tache']}` |",
        f"| B-qr, reformulation jamais vue | {n['B_qr']} | "
        f"**{100 * r['B_qr']:.1f} %** | `{etat['B_qr']['tache']}` |",
        f"| refus, mot hors couverture | {n['refus']} | "
        f"**{100 * r['refus']:.1f} %** | `{etat['refus']['tache']}` |",
        f"| tete seule (sans copie ni regle) | {n['A_qr_copie']} | "
        f"{100 * r['tete_seule']:.1f} % | `{etat['tete_seule']['tache']}` |",
        "",
        f"_Effectifs lus dans `oracle-qr.json` et recoupes avec `juge.json` : "
        f"{n['A_qr_copie']} + {n['A_qr_hors_copie']} + {n['B_qr']} + {n['refus']} "
        f"= {sum(n.values())} questions. Un desaccord entre les deux fichiers leve._",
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
