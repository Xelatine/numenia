#!/usr/bin/env python3
"""P7 prototype 4: fine timing around the measured hip lift."""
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


# Absolute targets, each held for a duration.  A fast 0.08 s ramp keeps the
# dynamic lift instead of letting the body settle back on the floor.
SEQUENCE = [
    (1.2, pose()),
    (1.0, pose(**sym("hip_pitch", -1.40), **sym("knee_pitch", 0.20), waist_pitch=-0.15)),
    (0.35, pose(**sym("hip_pitch", -0.95), **sym("knee_pitch", 1.35), **sym("ankle_pitch", -0.55),
                waist_pitch=0.35, **arms(-0.90, -0.30))),
    (0.45, pose(**sym("hip_pitch", -0.45), **sym("knee_pitch", 0.90), **sym("ankle_pitch", -0.35),
                waist_pitch=0.25, **arms(-0.50, -0.15))),
    (1.5, pose(**arms(-0.10, -0.10))),
]


def run(verbose: bool = True) -> dict:
    model = mujoco.MjModel.from_xml_string(build_xml("flat"))
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)
    root = int(model.jnt_qposadr[model.joint("root").id])
    qadr = [int(model.jnt_qposadr[model.joint(name).id]) for name in JOINT_NAMES]
    data.qpos[root:root + 3] = (0.0, 0.0, 0.105)
    data.qpos[root + 3:root + 7] = (math.cos(-math.pi / 4), 0.0, math.sin(-math.pi / 4), 0.0)
    for i, adr in enumerate(qadr):
        data.qpos[adr] = STANCE[JOINT_NAMES[i]]
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    act = [int(model.actuator("act_" + name).id) for name in JOINT_NAMES]
    current = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
    target = current.copy()
    stage_index = 0
    stage_start = 0.0
    dt = 0.02
    rows = []
    for step in range(50 * 7):
        t = step * dt
        if stage_index < len(SEQUENCE) and t - stage_start >= SEQUENCE[stage_index][0]:
            stage_start = t
            target = SEQUENCE[stage_index][1]
            stage_index += 1
        share = min(1.0, (t - stage_start) / 0.08)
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
        row = {"t": round(t, 2), "x": round(float(pos[0]), 3), "z": round(float(pos[2]), 3), "up": round(up, 3)}
        rows.append(row)
        if verbose and step % 5 == 0:
            print(f"t={t:4.2f} x={pos[0]:+.2f} z={pos[2]:.3f} up={up:+.2f} "
                  f"hip={data.qpos[qadr[IDX['hip_pitch_l']]]:+.2f} knee={data.qpos[qadr[IDX['knee_pitch_l']]]:+.2f} "
                  f"waist={data.qpos[qadr[IDX['waist_pitch']]]:+.2f}")
    standing = [row for row in rows if row["t"] >= 5.5]
    result = {
        "final": rows[-1],
        "max_z": max(row["z"] for row in rows),
        "max_up": max(row["up"] for row in rows),
        "last_z": max(row["z"] for row in standing),
        "last_up": max(row["up"] for row in standing),
        "rows": rows,
    }
    Path("/tmp/getup4.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps({key: value for key, value in run().items() if key != "rows"}, indent=1))
