#!/usr/bin/env python3
"""P7 prototype 2: test candidate get-up sequences from lying poses.

No learning here: each candidate is a staged position-target sequence.  The
script records root height, uprightness and the highest point reached, so a
candidate that only rolls is not mistaken for a get-up.
"""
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


# Stage durations are relative; each target is absolute radians.
CANDIDATES = {
    "supine_kip": {
        "quat": (math.cos(-math.pi / 4), 0.0, math.sin(-math.pi / 4), 0.0),
        "stages": [
            (0.7, pose(waist_pitch=0.55, **sym("hip_pitch", -1.55), **sym("knee_pitch", 1.75),
                       **sym("ankle_pitch", -0.30), **arms(-1.90, -0.40))),
            (0.5, pose(waist_pitch=0.95, **sym("hip_pitch", -0.85), **sym("knee_pitch", 0.40),
                       **sym("ankle_pitch", 0.25), **arms(0.20, -0.10))),
            (0.8, pose(waist_pitch=0.55, **sym("hip_pitch", -0.75), **sym("knee_pitch", 1.20),
                       **sym("ankle_pitch", -0.45), **arms(-0.80, -0.30))),
            (1.2, pose(**arms(-0.30, -0.15))),
        ],
    },
    "prone_push": {
        "quat": (math.cos(math.pi / 4), 0.0, math.sin(math.pi / 4), 0.0),
        "stages": [
            (0.5, pose(waist_pitch=0.30, **sym("hip_pitch", -0.20), **sym("knee_pitch", 0.30),
                       **sym("ankle_pitch", 0.20), **arms(-1.30, -1.90, 0.25))),
            (0.9, pose(waist_pitch=0.25, **sym("hip_pitch", -0.60), **sym("knee_pitch", 1.40),
                       **sym("ankle_pitch", -0.20), **arms(-1.10, -0.45, 0.20))),
            (0.8, pose(waist_pitch=0.55, **sym("hip_pitch", -1.25), **sym("knee_pitch", 1.65),
                       **sym("ankle_pitch", -0.55), **arms(-1.40, -0.30, 0.10))),
            (1.3, pose(**arms(-0.35, -0.18))),
        ],
    },
    "side_roll": {
        "quat": (math.cos(math.pi / 4), math.sin(math.pi / 4), 0.0, 0.0),
        "stages": [
            (0.5, pose(waist_pitch=0.20, **sym("hip_pitch", -0.90), **sym("knee_pitch", 1.30),
                       **sym("ankle_pitch", -0.20), **arms(-0.80, -1.20, 0.30))),
            (0.8, pose(waist_pitch=0.35, **sym("hip_pitch", -1.30), **sym("knee_pitch", 1.65),
                       **sym("ankle_pitch", -0.45), **arms(-1.40, -0.40, 0.20))),
            (0.9, pose(waist_pitch=0.55, **sym("hip_pitch", -1.10), **sym("knee_pitch", 1.45),
                       **sym("ankle_pitch", -0.55), **arms(-1.10, -0.30, 0.10))),
            (1.3, pose(**arms(-0.30, -0.15))),
        ],
    },
}


def run(name: str, *, seconds: float = 9.0, verbose: bool = False, seed: int = 0) -> dict:
    spec = CANDIDATES[name]
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    root = int(model.jnt_qposadr[model.joint("root").id])
    qadr = [int(model.jnt_qposadr[model.joint(joint).id]) for joint in JOINT_NAMES]
    data.qpos[root:root + 3] = (0.0, 0.0, 0.14)
    data.qpos[root + 3:root + 7] = spec["quat"]
    for i, adr in enumerate(qadr):
        data.qpos[adr] = STANCE[JOINT_NAMES[i]]
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + joint).id) for joint in JOINT_NAMES]
    stages = spec["stages"]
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
    final = rows[-1]
    standing = [row for row in rows if row["t"] >= seconds - 1.0]
    return {
        "name": name,
        "final": final,
        "max_z": max(row["z"] for row in rows),
        "max_up": max(row["up"] for row in rows),
        "last_z": max(row["z"] for row in standing),
        "last_up": max(row["up"] for row in standing),
        "rows": rows,
    }


if __name__ == "__main__":
    results = []
    for name in CANDIDATES:
        print(name)
        results.append(run(name, verbose=True))
    print(json.dumps([{key: value for key, value in row.items() if key != "rows"} for row in results], indent=1))
    Path("/tmp/getup2.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
