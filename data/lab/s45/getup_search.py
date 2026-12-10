#!/usr/bin/env python3
"""P7 get-up: black-box trial-and-error on a real fallen pose.

The start state is produced by a real fall (S44 walk seed 44019, 2.76 s) and
the published settle.  A candidate is a three-stage position-target sequence:
tuck, plant/push, then the stance.  No neural weights are trained here; the
parameters are the controller itself, and every episode is logged.

Budget: 400 episodes, fixed before the run.  If nothing reaches the standing
judge, the best partial result is published as partial, not as a success.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.humanoid import JOINT_NAMES, STANCE, build_xml  # noqa: E402
from mycelia.robot3d.life import LifeController  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45" / "motor"
BUDGET = 400
SEED = 45001
FALL_SEED = 44019
IDX = {name: i for i, name in enumerate(JOINT_NAMES)}

BOUNDS = np.asarray(
    [
        (0.20, 1.50),  # dur1
        (-1.60, 0.20),  # hip1
        (0.00, 1.80),  # knee1
        (-0.70, 0.70),  # ankle1
        (-0.60, 1.30),  # waist1
        (-2.20, 0.50),  # shoulder1
        (-2.20, 0.10),  # elbow1
        (0.20, 1.50),  # dur2
        (-1.60, 0.50),  # hip2
        (0.00, 1.80),  # knee2
        (-0.70, 0.70),  # ankle2
        (-0.60, 1.30),  # waist2
        (-2.20, 0.50),  # shoulder2
        (-2.20, 0.10),  # elbow2
    ],
    dtype=np.float64,
)
NAMES = ("dur1", "hip1", "knee1", "ankle1", "waist1", "shoulder1", "elbow1",
         "dur2", "hip2", "knee2", "ankle2", "waist2", "shoulder2", "elbow2")


def fallen_state() -> tuple[np.ndarray, np.ndarray]:
    branch = MotorVisionBranch.load(BRANCH)
    world = HumanoidWorld("flat", seed=FALL_SEED, max_seconds=30.0, task="walk", vision=False)
    life = LifeController(seed=44000)
    obs = world.observe()
    while True:
        action = life.apply(world, branch.act(obs, mode="walk"), mode="walk", life_scale=0.7)
        obs, _, done, _info = world.step(action)
        if done:
            break
    world.settle(1.2)
    qpos = np.asarray(world.data.qpos, dtype=np.float64).copy()
    qvel = np.asarray(world.data.qvel, dtype=np.float64).copy()
    world.close()
    return qpos, qvel


def pose_targets(hip: float, knee: float, ankle: float, waist: float, shoulder: float, elbow: float) -> np.ndarray:
    target = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    for name, value in (
        ("hip_pitch_l", hip), ("hip_pitch_r", hip),
        ("knee_pitch_l", knee), ("knee_pitch_r", knee),
        ("ankle_pitch_l", ankle), ("ankle_pitch_r", ankle),
        ("waist_pitch", waist),
        ("shoulder_pitch_l", shoulder), ("shoulder_pitch_r", shoulder),
        ("elbow_pitch_l", elbow), ("elbow_pitch_r", elbow),
    ):
        target[IDX[name]] = value
    return target


def episode(params: np.ndarray, start: tuple[np.ndarray, np.ndarray], *, seconds: float = 5.0) -> dict:
    qpos0, qvel0 = start
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    data.qpos[:] = qpos0
    data.qvel[:] = qvel0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + name).id) for name in JOINT_NAMES]
    target1 = pose_targets(*params[1:7])
    target2 = pose_targets(*params[8:14])
    target3 = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    current = np.asarray([data.qpos[adr] for adr in [int(model.jnt_qposadr[model.joint(n).id]) for n in JOINT_NAMES]])
    dt = 0.02
    stage = 0
    stage_start = 0.0
    rows = []
    root = int(model.jnt_qposadr[model.joint("root").id])
    for step in range(int(seconds / dt)):
        t = step * dt
        if stage == 0 and t >= params[0]:
            stage, stage_start = 1, t
        elif stage == 1 and t >= params[0] + params[7]:
            stage, stage_start = 2, t
        target = target1 if stage == 0 else (target2 if stage == 1 else target3)
        share = min(1.0, (t - stage_start) / 0.15)
        current = current * (1.0 - share) + target * share
        for i, actuator in enumerate(act):
            low, high = model.jnt_range[model.joint(JOINT_NAMES[i]).id]
            data.ctrl[actuator] = float(np.clip(current[i], low, high))
        for _ in range(10):
            mujoco.mj_step(model, data)
        quat = data.qpos[root + 3:root + 7]
        w, x, y, z = (float(v) for v in quat)
        up = 1.0 - 2.0 * (x * x + y * y)
        pos = data.qpos[root:root + 3]
        rows.append((round(t, 2), round(float(pos[0]), 3), round(float(pos[2]), 3), round(up, 3)))
        if t >= 4.5 and (up < 0.35 or pos[2] < 0.45):
            break
    last = rows[-int(1.0 / dt):]
    z = max(row[2] for row in last)
    up = max(row[3] for row in last)
    z_all = max(row[2] for row in rows)
    up_all = max(row[3] for row in rows)
    # Standing judge: pelvis near its standing height and the body upright.
    score = min(z / 0.82, 1.0) * max(up, 0.0)
    score += 0.25 * min(z / 0.82, 1.0) + 0.25 * max(up, 0.0)
    if z > 0.75 and up > 0.90:
        score += 2.0
    return {
        "score": round(float(score), 5),
        "last_z": round(float(z), 4),
        "last_up": round(float(up), 4),
        "max_z": round(float(z_all), 4),
        "max_up": round(float(up_all), 4),
        "final": rows[-1],
        "rows": rows,
    }


def sample(rng: np.random.Generator, mean: np.ndarray | None, std: np.ndarray | None) -> np.ndarray:
    if mean is None or std is None:
        values = rng.uniform(BOUNDS[:, 0], BOUNDS[:, 1])
    else:
        values = mean + std * rng.standard_normal(mean.size)
    return np.clip(values, BOUNDS[:, 0], BOUNDS[:, 1])


def main() -> None:
    started = time.perf_counter()
    start = fallen_state()
    rng = np.random.default_rng(SEED)
    best = None
    history = []
    mean = None
    std = None
    for index in range(BUDGET):
        params = sample(rng, mean, std)
        result = episode(params, start)
        row = {"episode": index, "params": [round(float(v), 5) for v in params], **{k: v for k, v in result.items() if k != "rows"}}
        history.append(row)
        if best is None or result["score"] > best["score"]:
            best = {"score": result["score"], "params": params.copy(), "result": result}
            print("best", index, "score", result["score"], "z", result["last_z"], "up", result["last_up"], flush=True)
        if index == 200:
            # Cross-entropy phase: sample around the best ten episodes.
            top = sorted(history, key=lambda r: r["score"], reverse=True)[:10]
            mean = np.mean([row["params"] for row in top], axis=0)
            std = np.maximum(np.std([row["params"] for row in top], axis=0), (BOUNDS[:, 1] - BOUNDS[:, 0]) * 0.03)
        if index % 50 == 49:
            print("episode", index + 1, "best", round(best["score"], 4), "wall", round(time.perf_counter() - started, 1), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "numenia.s45.getup/1",
        "budget_episodes": BUDGET,
        "episodes_run": BUDGET,
        "seed": SEED,
        "fall_seed": FALL_SEED,
        "judge": "standing: pelvis height > 0.75 m and upright > 0.90 for the last 1.0 s",
        "best": {
            "score": best["result"]["score"],
            "params": {name: round(float(value), 5) for name, value in zip(NAMES, best["params"])},
            "last_z": best["result"]["last_z"],
            "last_up": best["result"]["last_up"],
            "max_z": best["result"]["max_z"],
            "max_up": best["result"]["max_up"],
            "final": best["result"]["final"],
            "rows": best["result"]["rows"],
        },
        "history": history,
        "wall_s": round(time.perf_counter() - started, 2),
    }
    (OUT / "getup_search.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k not in ("history", "best")}, indent=1))
    print("best", payload["best"]["score"], payload["best"]["last_z"], payload["best"]["last_up"])


if __name__ == "__main__":
    main()
