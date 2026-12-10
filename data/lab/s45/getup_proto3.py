#!/usr/bin/env python3
"""P7 prototype 3: use the measured hip lift, then plant the feet and rise."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.humanoid import JOINT_NAMES, STANCE, build_xml  # noqa: E402

IDX = {name: i for i, name in enumerate(JOINT_NAMES)}


def pose(**values: float) -> np.ndarray:
    out = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    for name, value in values.items():
        out[IDX[name]] = float(value)
    return out


def sym(prefix: str, value: float) -> dict:
    return {f"{prefix}_l": value, f"{prefix}_r": value}


def arms(shoulder: float, elbow: float, roll: float = 0.0) -> dict:
    out = {}
    out.update(sym("shoulder_pitch", shoulder))
    out.update(sym("elbow_pitch", elbow))
    out.update(sym("shoulder_roll", roll))
    return out


SEQUENCES = {
    "hip_then_knee": [
        (1.2, pose(**sym("hip_pitch", -1.40), **arms(0.10, -0.10))),
        (0.9, pose(**sym("hip_pitch", -1.25), **sym("knee_pitch", 1.45), **sym("ankle_pitch", -0.55),
                   waist_pitch=0.45, **arms(-0.70, -0.20))),
        (1.0, pose(**sym("hip_pitch", -0.55), **sym("knee_pitch", 0.80), **sym("ankle_pitch", -0.30),
                   waist_pitch=0.20, **arms(-0.25, -0.10))),
        (1.3, pose(**arms(-0.10, -0.10))),
    ],
    "hip_extend": [
        (1.0, pose(**sym("hip_pitch", -1.45), **sym("knee_pitch", 0.20), **arms(0.20, -0.10))),
        (0.8, pose(**sym("hip_pitch", -0.95), **sym("knee_pitch", 1.30), **sym("ankle_pitch", -0.50),
                   waist_pitch=0.35, **arms(-0.60, -0.15))),
        (1.0, pose(**sym("hip_pitch", -0.45), **sym("knee_pitch", 1.00), **sym("ankle_pitch", -0.45),
                   waist_pitch=0.25, **arms(-0.30, -0.10))),
        (1.3, pose(**arms(-0.10, -0.10))),
    ],
    "waist_roll_prone": [
        (1.2, pose(waist_pitch=1.20, **sym("hip_pitch", -0.20), **arms(-0.40, -0.30))),
        (0.8, pose(waist_pitch=0.40, **sym("hip_pitch", -0.90), **sym("knee_pitch", 1.40),
                   **sym("ankle_pitch", -0.35), **arms(-1.30, -1.60, 0.25))),
        (0.8, pose(waist_pitch=0.40, **sym("hip_pitch", -1.20), **sym("knee_pitch", 1.60),
                   **sym("ankle_pitch", -0.50), **arms(-1.30, -0.45, 0.20))),
        (1.1, pose(**sym("hip_pitch", -0.55), **sym("knee_pitch", 0.90), **sym("ankle_pitch", -0.35),
                   waist_pitch=0.25, **arms(-0.35, -0.15))),
        (1.3, pose(**arms(-0.10, -0.10))),
    ],
}


def run(name: str, *, seconds: float = 9.0, verbose: bool = False) -> dict:
    stages = SEQUENCES[name]
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    root = int(model.jnt_qposadr[model.joint("root").id])
    qadr = [int(model.jnt_qposadr[model.joint(joint).id]) for joint in JOINT_NAMES]
    data.qpos[root:root + 3] = (0.0, 0.0, 0.14)
    data.qpos[root + 3:root + 7] = (math.cos(-math.pi / 4), 0.0, math.sin(-math.pi / 4), 0.0)
    for i, adr in enumerate(qadr):
        data.qpos[adr] = STANCE[JOINT_NAMES[i]]
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + joint).id) for joint in JOINT_NAMES]
    current = np.asarray([STANCE[joint] for joint in JOINT_NAMES], dtype=np.float64)
    target = current.copy()
    stage_index = 0
    stage_start = 0.0
    dt = 1.0 / 50.0
    rows = []
    for step in range(int(seconds * 50)):
        t = step * dt
        if stage_index < len(stages) and t - stage_start >= stages[stage_index][0]:
            stage_start = t
            target = stages[stage_index][1]
            stage_index += 1
        share = min(1.0, (t - stage_start) / 0.22)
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
        rows.append({"t": round(t, 2), "x": round(float(pos[0]), 3), "z": round(float(pos[2]), 3), "up": round(up, 3)})
        if verbose and step % 25 == 0:
            print(f"  {name} t={t:4.2f} x={pos[0]:+.2f} z={pos[2]:.3f} up={up:+.2f}")
    standing = [row for row in rows if row["t"] >= seconds - 1.5]
    return {
        "name": name,
        "final": rows[-1],
        "max_z": max(row["z"] for row in rows),
        "max_up": max(row["up"] for row in rows),
        "last_z": max(row["z"] for row in standing),
        "last_up": max(row["up"] for row in standing),
    }


if __name__ == "__main__":
    rows = []
    for name in SEQUENCES:
        print(name)
        rows.append(run(name, verbose=True))
    print(json.dumps(rows, indent=1))
