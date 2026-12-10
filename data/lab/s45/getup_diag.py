#!/usr/bin/env python3
"""Small diagnostic: do the servos move while the body lies on the floor?"""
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


def main() -> None:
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
    print("mass", model.body_mass[1:].sum(), "nq", model.nq, "nu", model.nu)
    for phase, targets in (
        ("rest", {name: STANCE[name] for name in JOINT_NAMES}),
        ("hip", {"hip_pitch_l": -1.40, "hip_pitch_r": -1.40}),
        ("knee", {"hip_pitch_l": -1.40, "hip_pitch_r": -1.40, "knee_pitch_l": 1.50, "knee_pitch_r": 1.50}),
        ("waist", {"hip_pitch_l": -1.40, "hip_pitch_r": -1.40, "knee_pitch_l": 1.50, "knee_pitch_r": 1.50, "waist_pitch": 1.20}),
    ):
        vector = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
        for name, value in targets.items():
            vector[IDX[name]] = value
        for _ in range(50):
            for i, actuator in enumerate(act):
                data.ctrl[actuator] = vector[i]
            for _ in range(10):
                mujoco.mj_step(model, data)
        quat = data.qpos[root + 3:root + 7]
        w, x, y, z = (float(v) for v in quat)
        up = 1.0 - 2.0 * (x * x + y * y)
        print(
            phase,
            "t", round(float(data.time), 2),
            "root", [round(float(v), 3) for v in data.qpos[root:root + 3]],
            "up", round(up, 3),
            "hip_l", round(float(data.qpos[qadr[IDX['hip_pitch_l']]]), 3),
            "knee_l", round(float(data.qpos[qadr[IDX['knee_pitch_l']]]), 3),
            "waist", round(float(data.qpos[qadr[IDX['waist_pitch']]]), 3),
            "contacts", int(data.ncon),
        )
        print("  ctrl hip", round(float(data.ctrl[act[IDX['hip_pitch_l']]]), 3),
              "force hip", round(float(data.actuator_force[act[IDX['hip_pitch_l']]]), 1),
              "force waist", round(float(data.actuator_force[act[IDX['waist_pitch']]]), 1))


if __name__ == "__main__":
    main()
