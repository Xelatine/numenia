#!/usr/bin/env python3
"""S60 — erreurs publiées (errata) sans modifier aucun jeu scellé.

Deux constats d'audit sont publiés ici, avec les preuves brutes laissées
telles quelles et les jeux scellés inchangés (hash vérifié) :

1. Grille texte T03 : la grille scellée n'acceptait que « 68 » en chiffres,
   alors que T04 accepte « soixante-dix » en lettres.  L'organe
   s51/gemma-4-e4b-heretic a répondu « Soixante-huit. » (finish=stop, non
   tronqué) et a été noté faux à tort.  L'erratum accepte « soixante[- ]huit »
   pour T03 uniquement et corrige son score (0,875 -> 1,000).  Aucun autre
   cas n'est trouvé dans les 12 preuves texte.
   Le même fichier publie la transparence des troncatures : par organe,
   sorties tronquées, justes tronquées, justes sur sorties complètes.

2. Profondeur : la définition scellée littérale sur le .npy métrique brut
   donne un AbsRel absurde (3,152, corrélation négative) ; la carte DAv2
   est une carte de proximité et le juge S48 compare à la profondeur
   inverse 1/max(gt, 0,2).  Les deux valeurs sont mesurées ici et publiées ;
   la valeur retenue reste la convention S48 (0,3136).

Écrit data/lab/s60/erratum.json.  Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s60_erratum.py
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import s60_egalite as E  # noqa: E402

LAB = ROOT / "data" / "lab" / "s60"
PREUVES = LAB / "preuves"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def analyser_texte() -> dict:
    jeu = E.load_json(LAB / "texte.json")
    seal = E.load_json(LAB / "scellement.json", {})
    sha_jeu = E.sha256_file(LAB / "texte.json")
    sha_scelle = ((seal.get("fichiers_scelles") or {}).get("texte.json") or {}).get("sha256")
    if sha_jeu != sha_scelle:
        raise SystemExit("erratum refuse : texte.json ne correspond plus au sceau")
    questions = jeu["questions"]
    n = len(questions)
    t03_extra = re.compile(r"\bsoixante[- ]huit\b")
    organes = {}
    corrections = []
    notes = {}
    for pf in sorted(PREUVES.glob("texte__*.json")):
        p = E.load_json(pf, {})
        if not p.get("ok"):
            continue
        mid = p["modele_id"]
        brut_j = 0
        corr = 0
        tr = 0
        j_tr = 0
        j_nt = 0
        for q in questions:
            qid = q["id"]
            not_ = p["notations"].get(qid, {})
            sortie = p["sorties"].get(qid, {})
            texte = sortie.get("texte", "")
            tronque = bool(sortie.get("tronque"))
            juste = bool(not_.get("juste"))
            norm = not_.get("reponse_normalisee") or E.normaliser_reponse(texte)
            if tronque:
                tr += 1
            if juste:
                brut_j += 1
                if tronque:
                    j_tr += 1
                else:
                    j_nt += 1
            elif qid == "T03" and t03_extra.search(norm):
                corr += 1
                corrections.append({
                    "organe": mid,
                    "role": p.get("role"),
                    "question_id": "T03",
                    "reponse": texte.strip()[:120],
                    "finish_reason": sortie.get("finish_reason"),
                    "tronque": tronque,
                    "motif": "forme textuelle « soixante-huit » equivalente a 68, comme T04 accepte « soixante-dix » ; reponse non tronquee",
                })
        score_brut = round(brut_j / n, 4)
        score_corrige = round((brut_j + corr) / n, 4)
        organes[mid] = {
            "role": p.get("role"),
            "n": n,
            "score_brut": score_brut,
            "score": score_corrige,
            "corrections": corr,
            "sorties_tronquees": tr,
            "justes_tronquees": j_tr,
            "justes_non_tronquees": j_nt,
            "justes_finales_non_tronquees": j_nt + corr,
            "taux_non_tronque": round((j_nt + corr) / n, 4),
        }
        if mid == "s50/qwen3-8b":
            notes[mid] = (
                "T08 : sortie tronquee (128 jetons), raisonnement en anglais concluant « eight » ; "
                "la grille scellee attend 8 ou huit et le raisonnement n'est pas une reponse finale : "
                "T08 reste faux (pas de correction)."
            )
    return {
        "regle": "T03 accepte desormais la forme textuelle « soixante[- ]huit » (comme T04 accepte « soixante[- ]dix ») ; la grille scellee texte.json reste inchangee ; les preuves brutes restent publiees telles quelles",
        "grille_scellee_inchangee": True,
        "texte_sha256": sha_jeu,
        "n_questions": n,
        "corrections": corrections,
        "organes": organes,
        "notes": notes,
    }


def analyser_profondeur() -> dict:
    import numpy as np

    jeu = E.load_json(LAB / "profondeur.json")
    resp = E.call_worker(
        E.spec_pour(E.ORGANE_PROFONDEUR),
        {s["id"]: {"image": s["image"]} for s in jeu["scenes"]},
        timeout=1200,
    )
    if not resp.get("ok"):
        raise SystemExit(f"erratum profondeur : worker en echec : {resp.get('erreur')}")
    litteraux = []
    nearness = []
    corrs_lit = []
    corrs_near = []
    scenes = {}
    for s in jeu["scenes"]:
        sortie = (resp.get("sorties") or {}).get(s["id"], {})
        grille = sortie.get("grille")
        gt_full = np.load(ROOT / s["profondeur_gt"]).astype(np.float32)
        gt = np.asarray(gt_full, dtype=np.float32)
        if gt.shape != (45, 60):
            gt = gt.reshape(45, gt.shape[0] // 45, 60, gt.shape[1] // 60).mean(axis=(1, 3))
        pred = np.asarray(grille, dtype=np.float32) if grille else None
        if pred is None or pred.shape != (45, 60):
            continue
        valide = np.isfinite(gt) & np.isfinite(pred) & (gt > 0) & (pred > 0)
        g = gt[valide]
        pr = pred[valide]
        echelle = float(np.median(g / pr))
        absrel = float(np.mean(np.abs(echelle * pr - g) / g))
        corr = float(np.corrcoef(g, pr)[0, 1])
        calcul_near = E._absrel_nearness(grille, gt_full)
        if calcul_near is None:
            continue
        abs_near, ech_near, corr_near, _ = calcul_near
        litteraux.append(absrel)
        nearness.append(abs_near)
        corrs_lit.append(corr)
        corrs_near.append(corr_near)
        scenes[s["id"]] = {
            "absrel_litteral": round(absrel, 4),
            "correlation_litterale": round(corr, 4),
            "echelle_litterale": round(echelle, 4),
            "absrel_convention_s48": round(abs_near, 4),
            "echelle_convention_s48": round(ech_near, 4),
            "correlation_convention_s48": round(corr_near, 4),
        }
    if not litteraux:
        raise SystemExit("erratum profondeur : aucune scene calculable")
    return {
        "organe": E.ORGANE_PROFONDEUR,
        "n_scenes": len(litteraux),
        "absrel_litteral_gt_brut": round(sum(litteraux) / len(litteraux), 4),
        "correlation_litterale_moyenne": round(sum(corrs_lit) / len(corrs_lit), 4),
        "absrel_convention_s48": round(sum(nearness) / len(nearness), 4),
        "correlation_convention_s48_moyenne": round(sum(corrs_near) / len(corrs_near), 4),
        "explication": (
            "le .npy scelle est la profondeur metrique GT ; la carte DAv2 est une carte de proximite "
            "(proche = grand) ; le calcul litteral sur le GT brut donne un AbsRel absurde et une correlation "
            "negative (carte inversee) ; le juge S48 compare a la profondeur inverse 1/max(gt,0,2) avec "
            "alignement d'echelle median (grille 45x60) : valeur retenue = convention S48"
        ),
        "scenes": scenes,
        "duree_s": resp.get("duree_s"),
    }


def main() -> int:
    texte = analyser_texte()
    profondeur = analyser_profondeur()
    payload = {
        "schema": "numenia.s60.erratum/1",
        "session": "S60",
        "date": now_iso(),
        "principe": "aucun jeu scelle modifie, aucune preuve brute modifiee ; corrections et transparence publiees et justifiees",
        "texte": texte,
        "profondeur": profondeur,
    }
    E.write_json(LAB / "erratum.json", payload)
    print(
        "erratum S60 :",
        f"T03 corrections={len(texte['corrections'])}",
        f"| profondeur litteral={profondeur['absrel_litteral_gt_brut']} convention_s48={profondeur['absrel_convention_s48']}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
