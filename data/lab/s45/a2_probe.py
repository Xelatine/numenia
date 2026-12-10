#!/usr/bin/env python3
"""A2/A3: measure P5 and the 8-degree slope before touching the body.

The probe also records the deepest hip/knee flexion and every self-contact
between the torso (abdomen, torso, chest) and a thigh or shin, so "the torso
blocks" is tested, not assumed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.train import evaluate  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45" / "tests"
TORSO = {"abdomen_geom", "torso_geom", "chest_geom"}
LEG = {"thigh_l_geom", "thigh_r_geom", "shin_l_geom", "shin_r_geom"}


def rollout_probe(seed: int, *, scene: str, mode: str, seconds: float = 30.0) -> dict:
    branch = MotorVisionBranch.load(BRANCH)
    world = HumanoidWorld(scene, seed=seed, max_seconds=seconds, task="walk")
    self_contacts: dict[str, int] = {}
    hip_min = 0.0
    knee_max = 0.0
    torso_pitch_max = 0.0
    frames = 0
    info = {"distance": 0.0, "height": 0.0}
    while True:
        action = branch.act(world.observe(), mode=mode)
        _, _, done, info = world.step(action)
        frames += 1
        hip_min = min(hip_min, float(world.joints()[12]), float(world.joints()[17]))
        knee_max = max(knee_max, float(world.joints()[13]), float(world.joints()[18]))
        torso_pitch_max = max(torso_pitch_max, abs(float(world.joints()[0])))
        for index in range(int(world.data.ncon)):
            contact = world.data.contact[index]
            names = {
                world.model.geom(int(contact.geom1)).name,
                world.model.geom(int(contact.geom2)).name,
            }
            if names & TORSO and names & LEG:
                key = " x ".join(sorted(names))
                self_contacts[key] = self_contacts.get(key, 0) + 1
        if done:
            break
    result = {
        "seed": seed,
        "scene": scene,
        "mode": mode,
        "distance": round(float(info.get("distance", 0.0)), 4),
        "height": round(float(info.get("height", 0.0)), 4),
        "fell": bool(world.fallen),
        "seconds": round(float(world.time), 2),
        "hip_min_rad": round(hip_min, 4),
        "knee_max_rad": round(knee_max, 4),
        "waist_pitch_max_rad": round(torso_pitch_max, 4),
        "torso_leg_contacts": self_contacts,
        "frames": frames,
    }
    world.close()
    return result


def main() -> None:
    branch = MotorVisionBranch.load(BRANCH)
    p5 = evaluate(branch, "step", list(range(43040, 43046)), mode="step", task="walk", seconds=30.0, threshold=1.9)
    slope_ref = evaluate(branch, "slope", list(range(41504, 41508)), mode="walk", task="walk", seconds=30.0, threshold=1.0)
    slope_fresh = evaluate(branch, "slope", list(range(43104, 43108)), mode="walk", task="walk", seconds=30.0, threshold=1.0)
    probes = [rollout_probe(43040, scene="step", mode="step"), rollout_probe(43104, scene="slope", mode="walk")]
    payload = {
        "session": "S45",
        "branch": str(BRANCH),
        "p5": {key: p5[key] for key in ("passed", "total", "mean_distance", "mean_seconds", "falls", "episodes")},
        "slope": {
            "reference": {key: slope_ref[key] for key in ("passed", "total", "mean_distance", "falls")},
            "fresh": {key: slope_fresh[key] for key in ("passed", "total", "mean_distance", "falls")},
        },
        "probes": probes,
        "diagnosis": "torso-leg contact count measured; 0 means the torso does not touch a thigh or shin",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "a2_a3_before.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
