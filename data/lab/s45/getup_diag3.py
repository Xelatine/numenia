#!/usr/bin/env python3
"""Can the arms push the prone chest up?  A small diagnostic, no learning."""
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


def test(shoulder: float, elbow_bent: float, elbow_push: float, roll: float) -> None:
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    root = int(model.jnt_qposadr[model.joint("root").id])
    qadr = [int(model.jnt_qposadr[model.joint(name).id]) for name in JOINT_NAMES]
    data.qpos[root:root + 3] = (0.0, 0.0, 0.12)
    # Face down: rotate +90 deg about Y.  The front (+X) points to the floor.
    data.qpos[root + 3:root + 7] = (math.cos(math.pi / 4), 0.0, math.sin(math.pi / 4), 0.0)
    for i, adr in enumerate(qadr):
        data.qpos[adr] = STANCE[JOINT_NAMES[i]]
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + name).id) for name in JOINT_NAMES]
    base = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    for phase, target in (
        ("bent", {**{f"shoulder_pitch_{s}": shoulder for s in "lr"},
                  **{f"elbow_pitch_{s}": elbow_bent for s in "lr"},
                  **{f"shoulder_roll_{s}": roll * (1 if s == "r" else -1) for s in "lr"}}),
        ("push", {**{f"shoulder_pitch_{s}": shoulder for s in "lr"},
                  **{f"elbow_pitch_{s}": elbow_push for s in "lr"},
                  **{f"shoulder_roll_{s}": roll * (1 if s == "r" else -1) for s in "lr"}}),
    ):
        vector = base.copy()
        for name, value in target.items():
            vector[IDX[name]] = value
        for _ in range(60):
            for i, actuator in enumerate(act):
                low, high = model.jnt_range[model.joint(JOINT_NAMES[i]).id]
                data.ctrl[actuator] = float(np.clip(vector[i], low, high))
            for _ in range(10):
                mujoco.mj_step(model, data)
        quat = data.qpos[root + 3:root + 7]
        w, x, y, z = (float(v) for v in quat)
        up = 1.0 - 2.0 * (x * x + y * y)
        pos = data.qpos[root:root + 3]
        print(f"sh={shoulder:+.2f} bent={elbow_bent:+.2f} push={elbow_push:+.2f} roll={roll:+.2f} "
              f"{phase}: z={pos[2]:.3f} x={pos[0]:+.2f} up={up:+.2f} "
              f"elbow={data.qpos[qadr[IDX['elbow_pitch_l']]]:+.2f}")


if __name__ == "__main__":
    for shoulder in (-0.8, -1.2, -1.6):
        for bent in (-2.2, -1.6):
            test(shoulder, bent, -0.2, 0.25)
