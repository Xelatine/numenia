#!/usr/bin/env python3
"""Apply the measured law-9 relabel to an already trained S40 level.

The first L1 run was launched before the relabel helper existed. This script
recomputes, from the identity checkpoint and the general checkpoint, which
parameters stayed within 10 % (relative L2) of their identity value and which
were rewritten. It does not change a single weight; it only rewrites the origin
buffers, then saves the general and production checkpoints and updates the
level summary. Re-runnable and auditable.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.model import load_checkpoint, save_checkpoint  # noqa: E402
from mycelia.core.train import relabel_after_general  # noqa: E402

CORE = ROOT / "data" / "lab" / "s40" / "core"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", type=int, required=True)
    parser.add_argument("--threshold", type=float, default=0.10)
    args = parser.parse_args()
    out = CORE / f"level{args.level}"
    checkpoints = out / "checkpoints"
    summary_path = out / "level_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    identity_ckpt = checkpoints / "identity_best.pt"
    if not identity_ckpt.exists():
        identity_ckpt = checkpoints / "identity.pt"
    general_ckpt = checkpoints / "general.pt"
    production_ckpt = checkpoints / "production.pt"
    model = load_checkpoint(production_ckpt)
    identity_state = load_checkpoint(identity_ckpt).state_dict()
    relabel = relabel_after_general(model, identity_state, threshold=args.threshold)
    general_meta = json.loads((general_ckpt.with_suffix(".pt.meta.json")).read_text(encoding="utf-8"))
    production_meta = json.loads((production_ckpt.with_suffix(".pt.meta.json")).read_text(encoding="utf-8"))
    general_meta["origin_relabel"] = relabel
    production_meta["origin_relabel"] = relabel
    save_checkpoint(model, general_ckpt, general_meta)
    save_checkpoint(model, production_ckpt, production_meta)
    checked = model.origin.validate()
    summary["origin_relabel"] = relabel
    summary["general_law9"] = {
        "validate": checked,
        "origin_buffers": len([key for key in model.state_dict() if "_origin_" in key]),
        "parameters": len(model.origin.parameter_names()),
        "by_label": model.origin.summary()["by_label"],
        "ok": bool(checked["ok"]),
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (CORE / f"level{args.level}_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    stage_path = out / "general_stage.json"
    if stage_path.exists():
        stage = json.loads(stage_path.read_text(encoding="utf-8"))
        stage["origin_relabel"] = relabel
        stage["law9"] = summary["general_law9"]
        stage_path.write_text(json.dumps(stage, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "level": args.level,
                "threshold": args.threshold,
                "identity_parameters": relabel["identity_parameters"],
                "general_parameters": relabel["general_parameters"],
                "weights_identity": model.origin.summary()["by_label"].get(
                    "naissance : entraînement d'identité", 0
                ),
                "weights_general": model.origin.summary()["by_label"].get(
                    "naissance : entraînement général", 0
                ),
                "law9_ok": summary["general_law9"]["ok"],
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
