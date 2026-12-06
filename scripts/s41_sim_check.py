#!/usr/bin/env python3
"""S41 — sanity checks for the local physics body, before any learning.

Measures free fall against 9.81 m/s², checks that a passive body falls under
gravity, that the feet touch the ground, that torque moves a joint, that the
ray vision sees the ground at the expected distance, and that two identical
seeds give the identical trajectory.  Prints every measurement; nothing is
aggregated away.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pymunk  # noqa: E402

from mycelia.robot.body import BipedBody  # noqa: E402


def free_fall() -> dict:
    space = pymunk.Space()
    space.gravity = (0.0, -9.81)
    body = pymunk.Body(1.0, 1.0)
    body.position = (0.0, 5.0)
    shape = pymunk.Circle(body, 0.05)
    space.add(body, shape)
    dt = 1.0 / 240.0
    for _ in range(240):
        space.step(dt)
    t = 240 * dt
    drop = 5.0 - float(body.position.y)
    measured = 2.0 * drop / (t * t)
    return {
        "seconds": t,
        "drop_m": round(drop, 4),
        "measured_g": round(measured, 4),
        "expected_g": 9.81,
        "error_rel": round(abs(measured - 9.81) / 9.81, 5),
    }


def main() -> dict:
    report: dict = {}
    report["free_fall"] = free_fall()

    # The locked servos hold the standing pose, and the sensors stay finite.
    standing_rest = BipedBody("flat", seed=1)
    heights = []
    for _ in range(180):
        obs, _reward, done, info = standing_rest.step(np.zeros(6))
        heights.append(round(info["height"], 4))
        if done:
            break
    report["rest_stands"] = {
        "start_height": round(heights[0], 4),
        "end_height": round(heights[-1], 4),
        "fell": standing_rest.fallen,
        "steps": standing_rest.steps,
        "finite_sensors": bool(np.isfinite(obs).all()),
        "contacts": list(standing_rest.contacts),
        "sensor_min": round(float(np.min(obs)), 4),
        "sensor_max": round(float(np.max(obs)), 4),
    }

    # Motors off, dropped from 1 m: gravity must make the robot fall and land.
    dropped = BipedBody("flat", seed=8, motors_enabled=False, spawn_height=1.0, max_seconds=3.0)
    drop_heights = []
    for _ in range(180):
        _obs, _reward, done, info = dropped.step(np.zeros(6))
        drop_heights.append(round(info["height"], 4))
        if done:
            break
    report["gravity_drop"] = {
        "spawn_height_m": 1.0,
        "motors_enabled": dropped.motors_enabled,
        "start_height": drop_heights[0],
        "min_height": min(drop_heights),
        "end_height": drop_heights[-1],
        "fell": dropped.fallen,
        "seconds": round(dropped.time, 3),
        "landed": bool(any(dropped.contacts)),
    }

    # Feet on the ground at rest, and the ray fan sees the floor.
    standing = BipedBody("flat", seed=2)
    for _ in range(30):
        obs, _r, done, info = standing.step(np.zeros(6))
        if done:
            break
    report["ground_and_rays"] = {
        "contacts": list(standing.contacts),
        "height": round(info["height"], 4),
        "rays": standing._ray_state,
        "fell_during_2s": standing.fallen,
    }

    # A torque must actually move the joint it is wired to.
    torqued = BipedBody("flat", seed=3)
    before = torqued.joint_angles.copy()
    action = np.zeros(6)
    action[0] = 1.0  # left hip forward
    for _ in range(10):
        _obs, _r, done, _info = torqued.step(action)
        if done:
            break
    after = torqued.joint_angles.copy()
    report["actuator"] = {
        "hip_left_before": round(float(before[0]), 4),
        "hip_left_after": round(float(after[0]), 4),
        "delta": round(float(after[0] - before[0]), 4),
        "moved": bool(abs(after[0] - before[0]) > 0.05),
    }

    # Determinism: same seed, same actions, same final matter.
    def run(seed: int) -> str:
        body = BipedBody("flat", seed=seed)
        rng = np.random.default_rng(7)
        for _ in range(120):
            obs, _r, done, _i = body.step(rng.uniform(-0.3, 0.3, size=6))
            if done:
                break
        return body.trace_hash()

    report["determinism"] = {
        "hash_a": run(11),
        "hash_b": run(11),
        "hash_c": run(12),
        "same_seed_identical": run(11) == run(11),
        "different_seed_differs": run(11) != run(12),
    }

    # Rough speed measurement: how many control steps per second.
    start = time.perf_counter()
    episodes = 0
    steps = 0
    for index in range(10):
        body = BipedBody("flat", seed=100 + index)
        for _ in range(120):
            _obs, _r, done, _info = body.step(np.zeros(6))
            steps += 1
            if done:
                break
        episodes += 1
    elapsed = time.perf_counter() - start
    report["speed"] = {
        "episodes": episodes,
        "control_steps": steps,
        "wall_seconds": round(elapsed, 4),
        "steps_per_second": round(steps / elapsed, 1),
    }

    body = BipedBody("slope", seed=5)
    for _ in range(60):
        _obs, _r, done, _info = body.step(np.zeros(6))
        if done:
            break
    report["slope"] = {
        "angle_rad": round(body.slope_angle, 4),
        "angle_deg": round(math.degrees(body.slope_angle), 3),
        "fell": body.fallen,
        "distance": round(body.distance, 4),
    }

    body = BipedBody("moving", seed=6)
    positions = []
    for _ in range(120):
        _obs, _r, done, _info = body.step(np.zeros(6))
        positions.append(round(float(body.ball_body.position.x), 4))
        if done:
            break
    report["moving"] = {"ball_first": positions[0], "ball_last": positions[-1], "moved": positions[0] - positions[-1] > 1.0}

    print(json.dumps(report, indent=2, ensure_ascii=False))
    out = ROOT / "data" / "lab" / "s41" / "sim_check.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
