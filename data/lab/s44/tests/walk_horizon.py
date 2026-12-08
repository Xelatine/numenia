#!/usr/bin/env python3
"""S44 — horizon réel de la démo /robot, hors page.

Rejoue la boucle de `Robot3DDemo` (même corps, même branche, même vie 0.7,
même mode walk) sur les graines que la démo utilise réellement
(`seed_base + episode`), à l'horizon demandé.

    PYTHONPATH=/g/mycelia .venv/Scripts/python.exe \
        data/lab/s44/tests/walk_horizon.py --write

Les chutes sont publiées telles quelles : si une graine tombe, la ligne le dit.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.life import LifeController  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

LAB = ROOT / "data" / "lab" / "s44"
MOTOR = LAB / "motor" / "branch_s44.pt"
RESULTS = LAB / "tests" / "walk_horizon.json"
DEMO_SEEDS = [44001 + index for index in range(10)]


def run(seed: int, seconds: float, branch: MotorVisionBranch, life: LifeController) -> dict:
    world = HumanoidWorld(
        "open",
        seed=seed,
        max_seconds=seconds,
        task="walk",
        vision=False,
        vision_every=5,
        ball_collides=False,
    )
    fall_time = None
    while True:
        observation = world.observe()
        action = branch.act(observation, mode="walk", frame_pair=None, use_vision=False)
        action = life.apply(world, action, mode="walk", life_scale=0.7)
        _, _, done, _info = world.step(action)
        if world.fallen and fall_time is None:
            fall_time = round(float(world.time), 3)
        if done:
            break
    return {
        "seed": seed,
        "seconds": round(float(world.time), 3),
        "distance_m": round(float(world.distance), 4),
        "fallen": bool(world.fallen),
        "fall_time_s": fall_time,
        "height_m": round(float(world.data.body("pelvis").xpos[2]), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Horizon de la démo /robot (mêmes graines)")
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--seeds", default=",".join(str(seed) for seed in DEMO_SEEDS))
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--output", default=str(RESULTS))
    args = parser.parse_args()
    seeds = [int(part) for part in args.seeds.split(",") if part.strip()]
    branch = MotorVisionBranch.load(MOTOR)
    life = LifeController()
    rows = []
    for seed in seeds:
        started = time.perf_counter()
        row = run(seed, args.seconds, branch, life)
        row["wall_s"] = round(time.perf_counter() - started, 3)
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    summary = {
        "horizon_s": args.seconds,
        "seeds": seeds,
        "runs": len(rows),
        "falls": sum(1 for row in rows if row["fallen"]),
        "distance_min_m": min(row["distance_m"] for row in rows),
        "distance_max_m": max(row["distance_m"] for row in rows),
        "rows": rows,
    }
    print(
        json.dumps(
            {key: summary[key] for key in ("horizon_s", "runs", "falls", "distance_min_m", "distance_max_m")},
            ensure_ascii=False,
        ),
        flush=True,
    )
    if args.write:
        output = Path(args.output)
        output.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"écrit {output}", flush=True)


if __name__ == "__main__":
    main()
