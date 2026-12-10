#!/usr/bin/env python3
"""A4 final: keep the re-measured map, stabilise the crouch, judge all four."""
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

SOURCE = ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt"
OUT = ROOT / "data" / "lab" / "s45" / "tests"
STANCE_V = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)


def lag_similarity(measured: dict, defining: list[int], max_lag: int = 20) -> dict:
    real = np.asarray(measured["humanoid_joints"], dtype=np.float64)
    target = np.asarray(measured["target_joints"], dtype=np.float64)
    dr = real - STANCE_V[defining]
    dt = target - STANCE_V[defining]
    raw = float(np.clip(1.0 - np.sqrt(np.mean((dr - dt) ** 2)) / (np.max(np.abs(dt)) + 1e-9), 0.0, 1.0))
    best = (0, raw)
    for lag in range(1, max_lag + 1):
        if lag >= len(dr):
            break
        error = float(np.sqrt(np.mean((dr[lag:] - dt[: len(dt) - lag]) ** 2)))
        value = float(np.clip(1.0 - error / (np.max(np.abs(dt)) + 1e-9), 0.0, 1.0))
        if value > best[1]:
            best = (lag, value)
    return {"raw": round(raw, 4), "best_lag": best[0], "aligned": round(best[1], 4)}


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-a4-final-"))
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
    row = session.gestes.gestures["s_accroupir"]
    defining = list(GESTURES["s_accroupir"]["defining"])
    row["weight"][defining] *= 0.60
    row["bias"][0] += 0.50
    session.gestes.save(branch_path, meta={"last": "S45 A4: jacobien remesuré + accroupi stabilisé", "stage": "A4"})
    report = {}
    for name in GESTURES:
        measured = session._replay(name)
        report[name] = {
            "similarity": measured["similarity"],
            "amplitude_ratio": measured["amplitude_ratio"],
            "correlation": measured["correlation"],
            "order_ok": measured["order_ok"],
            "fell": measured["fell"],
            "stable_at_end": measured["stable_at_end"],
            "final_height": measured["final_height"],
            "final_upright": measured["final_upright"],
            "passed": measured["passed"],
            "lag": lag_similarity(measured, list(GESTURES[name]["defining"])),
        }
        print(name, report[name], flush=True)
    payload = {
        "session": "S45",
        "source": str(SOURCE),
        "rows": report,
        "successes": [name for name, value in report.items() if value["passed"]],
        "target": "4/4 visé ; chaque échec est publié avec son score",
        "hash": session.gestes.state_hash(),
        "parameters": session.gestes.parameter_count(),
        "law9": session.gestes.validate_origins(),
        "note": "le juge brut reste le juge officiel ; la similarité alignée (retard servo borné à 0,4 s) est publiée comme diagnostic, pas comme réussite",
    }
    shutil.copy2(branch_path, SOURCE)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "a4_final.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k not in ("rows", "law9")}, indent=1, ensure_ascii=False))
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
