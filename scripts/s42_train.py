#!/usr/bin/env python3
"""Train the S42 motor-vision branch, one stage at a time.

    PYTHONPATH=/g/mycelia .venv/Scripts/python.exe scripts/s42_train.py --stage stand

Each stage is a real optimisation with a fixed episode and wall budget.  The
walk is a scripted CPG plus a learned linear residual; the verdict says exactly
that.  No official judge seed is used here.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import CPG_PRESETS, MotorVisionBranch  # noqa: E402
from mycelia.robot3d.train import ARSConfig, train_ars  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

MOTOR = ROOT / "data" / "lab" / "s42" / "motor"
BRANCH = MOTOR / "branch_s42.pt"

STAGES = {
    "stand": dict(
        mode="stand", task="stand", scene="flat", seconds=10.0, threshold=0.0,
        episodes=600, wall=180.0, seeds=list(range(41000, 41040)),
        validation=list(range(41500, 41510)), directions=8, top=4, noise=0.04, step=0.02,
        label="se tenir debout en 3D, tête ARS (CPG nulle), sessions S42-P1",
    ),
    "walk": dict(
        mode="walk", task="walk", scene="flat", seconds=10.0, threshold=1.0,
        episodes=800, wall=360.0, seeds=list(range(41100, 41140)),
        validation=list(range(41510, 41516)), directions=8, top=4, noise=0.02, step=0.015,
        validation_every=4,
        label="marcher en 3D, CPG scriptée + tête ARS, sessions S42-P3/P4",
    ),
    "step": dict(
        mode="step", task="walk", scene="step", seconds=20.0, threshold=1.9,
        episodes=500, wall=420.0, seeds=list(range(41200, 41230)),
        validation=list(range(41520, 41526)), directions=8, top=4, noise=0.02, step=0.015,
        validation_every=4,
        label="franchir un degré de 7 cm en 3D, CPG + tête ARS, sessions S42-P5",
    ),
    "push": dict(
        mode="push", task="push", scene="box", seconds=20.0, threshold=0.15,
        episodes=400, wall=360.0, seeds=list(range(41300, 41320)),
        validation=list(range(41530, 41536)), directions=8, top=4, noise=0.02, step=0.015,
        validation_every=4,
        label="pousser une caisse de 2 kg en 3D, CPG + tête ARS, sessions S42-P6",
    ),
}


def train_stage(branch: MotorVisionBranch, stage: str) -> dict:
    spec = STAGES[stage]
    if stage in CPG_PRESETS:
        branch.cpg[stage] = CPG_PRESETS[stage]
    branch.mode = spec["mode"]
    config = ARSConfig(
        directions=spec["directions"], top=spec["top"], step_size=spec["step"],
        noise=spec["noise"], max_episodes=spec["episodes"], max_seconds=spec["wall"],
        seed=4200 + list(STAGES).index(stage) * 17, mode=spec["mode"], task=spec["task"],
        scene=spec["scene"], episode_seconds=spec["seconds"], threshold=spec["threshold"],
        validation_seeds=spec["validation"], validation_every=spec.get("validation_every", 1),
    )
    journal = MOTOR / f"episodes_{stage}.jsonl"
    if journal.exists():
        journal.unlink()

    def make_world(seed: int) -> HumanoidWorld:
        return HumanoidWorld(spec["scene"], seed=seed, max_seconds=spec["seconds"], task=spec["task"])

    print(f"[{stage}] {spec['episodes']} épisodes, {spec['seconds']} s/épisode, scène {spec['scene']}", flush=True)
    result = train_ars(branch, make_world, seeds=spec["seeds"], config=config, journal=journal)
    result["stage"] = stage
    result["label"] = spec["label"]
    result["branch_state_hash"] = branch.state_hash()
    code = branch.mark_skill(
        stage,
        spec["label"],
        f"S42-{stage}-{result['episodes']}",
        names=[f"heads.{spec['mode']}.fc.weight", f"heads.{spec['mode']}.fc.bias"],
        extra={"episodes": result["episodes"], "episode_seconds": spec["seconds"], "scene": spec["scene"]},
    )
    result["law9_code"] = code
    result["parameter_count"] = branch.parameter_count()
    artifact = branch.save(BRANCH, meta={"stage": stage, "law9": branch.validate_origins()["ok"]})
    result["artifact_sha256"] = artifact
    (MOTOR / f"train_{stage}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("stage", "episodes", "iterations", "selected_iteration", "selected_score", "wall_seconds", "parameter_count", "law9_code", "artifact_sha256")}, ensure_ascii=False), flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=list(STAGES) + ["all"], required=True)
    args = parser.parse_args()
    MOTOR.mkdir(parents=True, exist_ok=True)
    if BRANCH.exists():
        branch = MotorVisionBranch.load(BRANCH)
        print("branche chargée", branch.parameter_count(), "paramètres", branch.state_hash()[:16], flush=True)
    else:
        branch = MotorVisionBranch()
        print("branche neuve", branch.parameter_count(), "paramètres", flush=True)
    stages = list(STAGES) if args.stage == "all" else [args.stage]
    for stage in stages:
        train_stage(branch, stage)
        if not BRANCH.exists():
            raise RuntimeError("artefact absent après entraînement")
    print("loi 9", json.dumps(branch.validate_origins(), ensure_ascii=False)[:600], flush=True)


if __name__ == "__main__":
    main()