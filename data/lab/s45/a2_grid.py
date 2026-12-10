#!/usr/bin/env python3
"""A2/A3: does the step fail because of the body, or because of the preset?

The probe showed no torso-leg contact and a 2.2 s fall before the step.  This
grid changes only the published CPG preset (hip, knee, ankle, lean, hz), never
the body, and measures the same judges: P5 1.9 m and the 8-degree slope 1.0 m.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.train import evaluate  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45" / "tests"

PRESETS = {
    "s44_base": (0.62, 0.88, 0.34, 0.24, 1.2),
    "lean35": (0.70, 1.05, 0.40, 0.35, 1.2),
    "lean50": (0.80, 1.20, 0.45, 0.50, 1.2),
    "lift_lean35": (0.90, 1.35, 0.50, 0.35, 1.2),
    "lift_lean50": (1.00, 1.50, 0.55, 0.50, 1.3),
    "walk_strong": (0.80, 1.10, 0.45, 0.40, 1.2),
}


def main() -> None:
    branch = MotorVisionBranch.load(BRANCH)
    print("loaded cpg", branch.cpg, flush=True)
    rows = {}
    for name, preset in PRESETS.items():
        branch.cpg = {mode: preset for mode in ("stand", "walk", "step", "push")}
        step = evaluate(branch, "step", list(range(43040, 43046)), mode="step", task="walk", seconds=30.0, threshold=1.9)
        slope = evaluate(branch, "slope", list(range(43104, 43108)), mode="walk", task="walk", seconds=30.0, threshold=1.0)
        rows[name] = {
            "preset": preset,
            "step": {key: step[key] for key in ("passed", "total", "mean_distance", "falls", "mean_seconds")},
            "slope": {key: slope[key] for key in ("passed", "total", "mean_distance", "falls", "mean_seconds")},
        }
        print(name, "step", step["passed"], "/6", round(step["mean_distance"], 2), "falls", step["falls"], "| slope", slope["passed"], "/4", round(slope["mean_distance"], 2), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "a2_a3_grid.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
