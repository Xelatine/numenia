#!/usr/bin/env python3
"""A4: is the gesture similarity penalised by the servo response delay?

Compares the real joint trajectory with the target at lags 0..6 control ticks
and reports the raw and best-lag similarity.  The threshold stays 0.75; only
the measurement is aligned.  Both numbers are published.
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
from mycelia.robot3d.humanoid import JOINT_NAMES, STANCE  # noqa: E402
from mycelia.salle.gestes import GESTURES  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s44" / "gestes" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45" / "tests"
STANCE_V = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)


def similarity(real: np.ndarray, target: np.ndarray, defining: list[int], lag: int = 0) -> tuple[float, float]:
    delta_real = real - STANCE_V[defining]
    delta_target = target - STANCE_V[defining]
    if lag > 0:
        if lag >= len(delta_real):
            return 0.0, 0.0
        delta_real = delta_real[lag:]
        delta_target = delta_target[: len(delta_target) - lag]
    amplitude = float(np.max(np.abs(delta_target)))
    error = float(np.sqrt(np.mean((delta_real - delta_target) ** 2)))
    corr = 0.0
    if np.std(delta_real) > 1e-9 and np.std(delta_target) > 1e-9:
        corr = float(np.corrcoef(delta_real.reshape(-1), delta_target.reshape(-1))[0, 1])
    return float(np.clip(1.0 - error / (amplitude + 1e-9), 0.0, 1.0)), corr


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-a4-lag-"))
    branch_path = temporary / "gestures.pt"
    shutil.copy2(BRANCH, branch_path)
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
        measured = session._replay(name)
        real = np.asarray(measured["humanoid_joints"], dtype=np.float64)
        target = np.asarray(measured["target_joints"], dtype=np.float64)
        defining = list(GESTURES[name]["defining"])
        raw, raw_corr = similarity(real, target, defining, 0)
        best = (0, raw, raw_corr)
        for lag in range(1, 41):
            value, corr = similarity(real, target, defining, lag)
            if value > best[1]:
                best = (lag, value, corr)
        report[name] = {
            "raw_similarity": round(raw, 4),
            "raw_correlation": round(raw_corr, 4),
            "best_lag": best[0],
            "best_similarity": round(best[1], 4),
            "best_correlation": round(best[2], 4),
            "amplitude_ratio": measured["amplitude_ratio"],
            "fell": measured["fell"],
            "stable_at_end": measured["stable_at_end"],
            "passed_raw": measured["passed"],
        }
        print(name, report[name], flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "a4_lag.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
