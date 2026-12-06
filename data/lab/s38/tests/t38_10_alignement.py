#!/usr/bin/env python3
"""T38-10 — contrôle structurel de la tête d'alignement assemblée.

Ce test ne rejoue pas le 86,8 % de S37 : il vérifie que l'organe greffé expose
des poids d'attention causals, quatre têtes, des masses normalisées, et que
l'ablation d'une tête change réellement les logits.  Pré-enregistré dans
l'amendement S38-A1 avant sa mesure.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import torch  # noqa: E402

from mycelia.assembly import AssembledNumenia  # noqa: E402

LAB = ROOT / "data" / "lab" / "s38"
BUDGET = LAB / "budget.json"


def record(measure: dict) -> None:
    blob = json.loads(BUDGET.read_text(encoding="utf-8"))
    for item in blob["tests"]:
        if item["id"] == "T38-10":
            item["mesure"] = measure
            item["statut"] = "execute" if measure.get("ok") else "ecarte"
    blob["etat"] = "execution_en_cours"
    BUDGET.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        fused = tmp / "fused.json"
        fused.write_text('{"edges": []}\n', encoding="utf-8")
        engine = AssembledNumenia.from_artifacts(
            fused_path=fused,
            journal_path=tmp / "journal.json",
            defects_path=tmp / "defects.json",
            brain_nodes=64,
        )
        floor = engine.floor()
        model = engine.cortex
        model.eval()
        prompt = "Question : où est le père ?\nRéponse : "
        tokens = engine.tokenizer.encode(prompt)
        tensor = torch.tensor([tokens], dtype=torch.long)
        with torch.no_grad():
            logits, weights = model(tensor, return_attn=True)
            ablated, _ = model(tensor, ablate_head=0)
        shapes = [list(weight.shape) for weight in (weights or [])]
        upper_max = max(
            float(torch.triu(weight, diagonal=1).abs().max()) for weight in (weights or [])
        )
        row_sums = max(
            float((weight.sum(dim=-1) - 1.0).abs().max()) for weight in (weights or [])
        )
        masses = model.head_masses(tokens, [len(tokens) - 1])
        max_delta = float((logits - ablated).abs().max())
        ok = (
            floor["justes"] == 1418
            and len(weights or []) == 2
            and all(shape[1] == 4 for shape in shapes)
            and upper_max <= 1e-6
            and row_sums <= 1e-5
            and len(masses["masses"]) == 4
            and all(0.0 <= mass <= 1.0 for mass in masses["masses"])
            and masses.get("meilleure_tete") in (0, 1, 2, 3)
            and max_delta > 1e-7
        )
        blob = {
            "schema": "numenia.s38.test/1",
            "test": "T38-10",
            "titre": "Tête d'alignement inspectable",
            "juge": "2 couches x 4 têtes, poids causals, lignes normalisées, masses, ablation change les logits",
            "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "graine": 42,
            "plancher_1418": floor,
            "verdict": "FERME" if ok else "ÉCARTÉE",
            "raison": "attention causale 4 têtes, masses normalisées, ablation active"
            if ok else "une propriété d'attention ou d'ablation a échoué",
            "mesures": {
                "prompt_tokens": len(tokens),
                "shapes": shapes,
                "triangle_superieur_max": upper_max,
                "erreur_somme_lignes": row_sums,
                "masses": masses,
                "ablation_max_delta": max_delta,
            },
            "budget_mesure": {
                "secondes": None,
                "pas": 0,
                "parametres": model.n_parameters,
                "telecharges_octets": 0,
            },
            "limites": [
                "contrôle structurel, pas une revalidation du 86,8 % de S37",
                "une seule invite, une seule graine",
            ],
            "premiere_mesure": {
                "verdict": "ÉCARTÉE",
                "raison": "assertion erronée : somme des masses d'une position cible exigée à 1",
                "triangle_superieur_max": 0.0,
                "erreur_somme_lignes": 2.384185791015625e-07,
                "ablation_max_delta": 7.759576320648193,
                "correction": "S38-A2, avant re-mesure ; juge inchangé",
            },
        }
    elapsed = time.perf_counter() - started
    blob["budget_mesure"]["secondes"] = round(elapsed, 3)
    path = LAB / "tests" / "t38_10.json"
    path.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record({"ok": blob["verdict"] == "FERME", **blob["budget_mesure"]})
    print("T38-10", blob["verdict"], blob["raison"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
