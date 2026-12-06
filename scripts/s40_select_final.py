#!/usr/bin/env python3
"""Select the final S40 level on development floors, then expose it as production.

The official sealed holdout is deliberately NOT read here. Selection uses the
development holdout (already used for identity checkpoint selection) and
validation perplexity; ties go to the lower perplexity, then to the smaller
model. The chosen level's production checkpoint and metrics are copied to the
S40 root so the server and the test suite read one body.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "data" / "lab" / "s40" / "core"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-reference", type=int, default=8)
    parser.add_argument("--min-dev", type=int, default=7)
    args = parser.parse_args()
    candidates = []
    for level in (1, 2, 3):
        summary_path = CORE / f"level{level}" / "level_summary.json"
        if not summary_path.exists():
            continue
        summary = load(summary_path)
        general = summary.get("general") or {}
        identity = summary.get("identity") or {}
        reference = str(general.get("reference") or identity.get("reference") or "0/8")
        dev = str(general.get("dev") or identity.get("dev") or "0/8")
        ppl = general.get("validation_ppl")
        try:
            reference_passed = int(reference.split("/")[0])
            dev_passed = int(dev.split("/")[0])
        except ValueError:
            continue
        candidates.append(
            {
                "level": level,
                "parameters": summary.get("parameters"),
                "reference": reference,
                "dev": dev,
                "reference_passed": reference_passed,
                "dev_passed": dev_passed,
                "validation_ppl": ppl,
                "summary": summary,
                "path": summary_path,
            }
        )
    if not candidates:
        raise SystemExit("aucun palier entraîné")
    eligible = [
        item
        for item in candidates
        if item["reference_passed"] >= args.min_reference and item["dev_passed"] >= args.min_dev
    ]
    if not eligible:
        eligible = candidates
    eligible.sort(
        key=lambda item: (
            -item["dev_passed"],
            item["validation_ppl"] if item["validation_ppl"] is not None else 1e9,
            item["parameters"] or 0,
        )
    )
    chosen = eligible[0]
    out = CORE / f"level{chosen['level']}"
    production = out / "checkpoints" / "production.pt"
    if not production.exists():
        raise SystemExit(f"production absente : {production}")
    (CORE / "checkpoints").mkdir(parents=True, exist_ok=True)
    shutil.copy2(production, CORE / "checkpoints" / "production.pt")
    for name in ("production.pt.meta.json",):
        source = production.with_suffix(".pt.meta.json")
        if source.exists():
            shutil.copy2(source, CORE / "checkpoints" / name)
    for name in (
        "identity_eval_general.json",
        "dev_eval_general.json",
        "coherence_general.json",
        "general_stage.json",
    ):
        source = out / name
        if source.exists():
            shutil.copy2(source, CORE / name)
    shutil.copy2(chosen["path"], CORE / "level_final_summary.json")
    selection = {
        "schema": "numenia.s40.final-selection/1",
        "selected_at": datetime.now(timezone.utc).isoformat(),
        "selected_level": chosen["level"],
        "parameters": chosen["parameters"],
        "reference": chosen["reference"],
        "dev": chosen["dev"],
        "validation_ppl": chosen["validation_ppl"],
        "rule": "max dev generalization, then min validation perplexity, then smaller model; reference 8/8 required when available",
        "candidates": [
            {
                "level": item["level"],
                "parameters": item["parameters"],
                "reference": item["reference"],
                "dev": item["dev"],
                "validation_ppl": item["validation_ppl"],
            }
            for item in candidates
        ],
        "official_holdout_read": False,
        "production": str((CORE / "checkpoints" / "production.pt").relative_to(ROOT)),
    }
    (CORE / "final_selection.json").write_text(
        json.dumps(selection, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(selection, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
