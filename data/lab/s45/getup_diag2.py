#!/usr/bin/env python3
"""Which pairs collide when the lying body tucks its legs and sits up?"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.humanoid import JOINT_NAMES, STANCE, build_xml  # noqa: E402

IDX = {name: i for i, name in enumerate(JOINT_NAMES)}


def geom_name(model, gid: int) -> str:
    name = model.geom(gid).name
    return name or f"geom{gid}"


def contacts(model, data) -> list[str]:
    rows = []
    for index in range(int(data.ncon)):
        contact = data.contact[index]
        a, b = int(contact.geom1), int(contact.geom2)
        rows.append(f"{geom_name(model, a)} x {geom_name(model, b)}")
    return rows


def run(targets: dict, seconds: float = 2.0) -> None:
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    root = int(model.jnt_qposadr[model.joint("root").id])
    qadr = [int(model.jnt_qposadr[model.joint(name).id]) for name in JOINT_NAMES]
    data.qpos[root:root + 3] = (0.0, 0.0, 0.14)
    data.qpos[root + 3:root + 7] = (math.cos(-math.pi / 4), 0.0, math.sin(-math.pi / 4), 0.0)
    for i, adr in enumerate(qadr):
        data.qpos[adr] = STANCE[JOINT_NAMES[i]]
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + name).id) for name in JOINT_NAMES]
    vector = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    for name, value in targets.items():
        vector[IDX[name]] = value
    for _ in range(int(seconds * 50)):
        for i, actuator in enumerate(act):
            low, high = model.jnt_range[model.joint(JOINT_NAMES[i]).id]
            data.ctrl[actuator] = float(np.clip(vector[i], low, high))
        for _ in range(10):
            mujoco.mj_step(model, data)
    quat = data.qpos[root + 3:root + 7]
    w, x, y, z = (float(v) for v in quat)
    up = 1.0 - 2.0 * (x * x + y * y)
    print("targets", targets, "root", [round(float(v), 3) for v in data.qpos[root:root + 3]], "up", round(up, 3))
    for row in contacts(model, data):
        if "floor" not in row:
            print("  self:", row)
    print("  all:", len(contacts(model, data)), "contacts")


if __name__ == "__main__":
    run({"waist_pitch": 1.20})
    run({"hip_pitch_l": -1.40, "hip_pitch_r": -1.40})
    run({"hip_pitch_l": -1.40, "hip_pitch_r": -1.40, "knee_pitch_l": 1.50, "knee_pitch_r": 1.50})
    run({"hip_pitch_l": -1.40, "hip_pitch_r": -1.40, "knee_pitch_l": 1.50, "knee_pitch_r": 1.50, "waist_pitch": 1.20})
