#!/usr/bin/env python3
"""P7 prototype: can a staged controller stand the S44 body up from lying?

Direct position targets (radians) on the twenty servos, 500 Hz physics, no
learning yet.  The point is to find a sequence that works before spending an
optimisation budget.  Published as a diagnostic only.

    PYTHONPATH=/g/mycelia .venv/Scripts/python.exe data/lab/s45/getup_proto.py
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

from mycelia.robot3d.humanoid import ACTION_SCALE, JOINT_NAMES, STANCE, build_xml  # noqa: E402

IDX = {name: i for i, name in enumerate(JOINT_NAMES)}


def pose(**values: float) -> np.ndarray:
    out = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    for name, value in values.items():
        out[IDX[name]] = float(value)
    return out


STAGES = [
    # seconds, target pose (absolute radians)
    (0.8, pose(hip_pitch_l=-1.20, hip_pitch_r=-1.20, knee_pitch_l=1.50, knee_pitch_r=1.50,
               ankle_pitch_l=-0.40, ankle_pitch_r=-0.40, waist_pitch=0.55,
               shoulder_pitch_l=-0.90, shoulder_pitch_r=-0.90,
               elbow_pitch_l=-1.20, elbow_pitch_r=-1.20)),
    (1.0, pose(hip_pitch_l=-1.55, hip_pitch_r=-1.55, knee_pitch_l=1.70, knee_pitch_r=1.70,
               ankle_pitch_l=-0.20, ankle_pitch_r=-0.20, waist_pitch=1.20,
               shoulder_pitch_l=-1.60, shoulder_pitch_r=-1.60,
               elbow_pitch_l=-0.80, elbow_pitch_r=-0.80)),
    (1.2, pose(hip_pitch_l=-1.35, hip_pitch_r=-1.35, knee_pitch_l=1.55, knee_pitch_r=1.55,
               ankle_pitch_l=-0.55, ankle_pitch_r=-0.55, waist_pitch=0.90,
               shoulder_pitch_l=-1.30, shoulder_pitch_r=-1.30,
               elbow_pitch_l=-0.45, elbow_pitch_r=-0.45)),
    (1.4, pose(hip_pitch_l=-0.55, hip_pitch_r=-0.55, knee_pitch_l=0.75, knee_pitch_r=0.75,
               ankle_pitch_l=-0.25, ankle_pitch_r=-0.25, waist_pitch=0.25,
               shoulder_pitch_l=-0.50, shoulder_pitch_r=-0.50,
               elbow_pitch_l=-0.20, elbow_pitch_r=-0.20)),
    (1.5, pose(shoulder_pitch_l=0.0, shoulder_pitch_r=0.0)),
]


def run(seed: int, *, on_side: bool = False, verbose: bool = False) -> dict:
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    root = int(model.jnt_qposadr[model.joint("root").id])
    qadr = [int(model.jnt_qposadr[model.joint(name).id]) for name in JOINT_NAMES]
    data.qpos[root:root + 3] = (0.0, 0.0, 0.24)
    # Lying on the back: body +Z points up; rotate about Y by -90 deg so the
    # face (+X) looks at the sky and the head is toward +X.
    if on_side:
        data.qpos[root + 3:root + 7] = (math.cos(math.pi / 4), 0, 0, math.sin(math.pi / 4))
    else:
        data.qpos[root + 3:root + 7] = (math.cos(-math.pi / 4), 0, math.sin(-math.pi / 4), 0)
    for i, adr in enumerate(qadr):
        data.qpos[adr] = STANCE[JOINT_NAMES[i]]
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + name).id) for name in JOINT_NAMES]

    current = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    target = current.copy()
    phase_start = 0.0
    stage_index = 0
    stage_start = 0.0
    dt = 1.0 / 50.0
    samples = []
    for step in range(50 * 9):
        t = step * dt
        if stage_index < len(STAGES) and t - stage_start >= STAGES[stage_index][0]:
            stage_start = t
            target = STAGES[stage_index][1]
            stage_index += 1
        share = min(1.0, (t - stage_start) / 0.25)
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
        if verbose and step % 25 == 0:
            print(f"  t={t:4.2f} z={pos[2]:.3f} x={pos[0]:.3f} up={up:+.2f}")
        samples.append((round(t, 3), round(float(pos[0]), 4), round(float(pos[2]), 4), round(up, 4)))
    pos = data.qpos[root:root + 3]
    quat = data.qpos[root + 3:root + 7]
    w, x, y, z = (float(v) for v in quat)
    up = 1.0 - 2.0 * (x * x + y * y)
    return {
        "seed": seed,
        "on_side": on_side,
        "final_x": round(float(pos[0]), 4),
        "final_z": round(float(pos[2]), 4),
        "final_up": round(up, 4),
        "max_z_after_4s": round(max(row[2] for row in samples if row[0] >= 4.0), 4),
        "samples": samples,
    }


if __name__ == "__main__":
    rows = []
    for side in (False, True):
        print("start", "side" if side else "back")
        rows.append(run(0, on_side=side, verbose=True))
    print(json.dumps(rows, indent=1))
