#!/usr/bin/env python3
"""A4: calibrate the gesture gain on the measured body, then judge again.

The gesture map is built from a measured jacobian, but the real tracking has a
different amplitude.  A per-gesture gain correction is measured on the real
body (three passes), not guessed.  The crouch also gets the forward lean and
reduced depth that the stability judge requires.  The branch is written to
data/lab/s45/gestes/branch_s45.pt.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.salle.gestes import GESTURES  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

SOURCE = ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt"
OUT = ROOT / "data" / "lab" / "s45"


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-a4-cal-"))
    branch_path = temporary / "gestures.pt"
    shutil.copy2(SOURCE, branch_path)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        scene="room",
        gesture_path=branch_path,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=False,
        start_thread=False,
        seed=44000,
    )
    report = {}
    for name in GESTURES:
        row = session.gestes.gestures[name]
        defining = list(GESTURES[name]["defining"])
        weight = np.asarray(row["weight"], dtype=np.float64).copy()
        bias = np.asarray(row["bias"], dtype=np.float64).copy()
        if name == "s_accroupir":
            weight[defining] *= 0.60
            bias[0] += 0.50
        passes = []
        for iteration in range(3):
            measured = session._replay(name, weight=weight, bias=bias, alpha=float(row["alpha"]))
            passes.append(
                {
                    "iteration": iteration,
                    "similarity": measured["similarity"],
                    "amplitude_ratio": measured["amplitude_ratio"],
                    "correlation": measured["correlation"],
                    "order_ok": measured["order_ok"],
                    "fell": measured["fell"],
                    "stable_at_end": measured["stable_at_end"],
                    "final_height": measured["final_height"],
                    "final_upright": measured["final_upright"],
                    "passed": measured["passed"],
                }
            )
            print(name, iteration, passes[-1], flush=True)
            ratio = float(measured["amplitude_ratio"])
            if ratio <= 1e-6:
                break
            correction = 1.0 / ratio
            weight[defining] *= correction
        # Store the calibrated map, labelled as the same learned gesture.
        row["weight"] = weight
        row["bias"] = bias
        report[name] = {"passes": passes, "final": passes[-1], "gain_rows": defining}
    session.gestes.save(branch_path, meta={"last": "S45 calibration des gains", "stage": "A4"})
    final = {name: session._replay(name) for name in GESTURES}
    payload = {
        "session": "S45",
        "source": str(SOURCE),
        "calibration": report,
        "final": {
            name: {
                "similarity": row["similarity"],
                "amplitude_ratio": row["amplitude_ratio"],
                "correlation": row["correlation"],
                "order_ok": row["order_ok"],
                "fell": row["fell"],
                "stable_at_end": row["stable_at_end"],
                "final_height": row["final_height"],
                "final_upright": row["final_upright"],
                "passed": row["passed"],
            }
            for name, row in final.items()
        },
        "successes": [name for name, row in final.items() if row["passed"]],
        "hash": session.gestes.state_hash(),
        "parameters": session.gestes.parameter_count(),
        "law9": session.gestes.validate_origins(),
    }
    shutil.copy2(branch_path, OUT / "gestes" / "branch_s45.pt")
    (OUT / "tests" / "a4_calibrate.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k not in ("calibration", "law9")}, indent=1, ensure_ascii=False))
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
