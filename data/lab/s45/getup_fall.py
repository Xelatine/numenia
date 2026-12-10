#!/usr/bin/env python3
"""P7 start states: use real falls, not a hand-placed prone pose."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.life import LifeController  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"


def fall(seed: int) -> dict:
    branch = MotorVisionBranch.load(BRANCH)
    world = HumanoidWorld("flat", seed=seed, max_seconds=30.0, task="walk", vision=False)
    life = LifeController(seed=44000)
    obs = world.observe()
    while True:
        action = life.apply(world, branch.act(obs, mode="walk"), mode="walk", life_scale=0.7)
        obs, _, done, info = world.step(action)
        if done:
            break
    fall_height = float(world.data.body("pelvis").xpos[2])
    world.settle(1.2)
    quat = np.asarray(world.data.qpos[world.root_qpos + 3:world.root_qpos + 7])
    w, x, y, z = (float(v) for v in quat)
    up = 1.0 - 2.0 * (x * x + y * y)
    pose = [round(float(world.data.qpos[adr]), 3) for adr in world.qpos_adr]
    result = {
        "seed": seed,
        "fall_at_s": round(float(world.time), 2),
        "fell": bool(world.fallen),
        "fall_height": round(fall_height, 3),
        "settled_root": [round(float(v), 3) for v in world.data.qpos[world.root_qpos:world.root_qpos + 3]],
        "settled_up": round(up, 3),
        "settled_quat": [round(float(v), 3) for v in quat],
        "settled_height": round(float(world.data.body("pelvis").xpos[2]), 3),
        "joints": pose,
    }
    world.close()
    return result


if __name__ == "__main__":
    rows = [fall(seed) for seed in (44019, 44005, 44008, 43030, 43031, 43040)]
    print(json.dumps(rows, indent=1))
