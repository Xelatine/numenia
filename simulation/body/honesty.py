"""C5 — the honesty test: ten known poses, render versus simulation.

The simulation writes the ten poses.  A Node process uses the SAME three.js
version as the page, builds the .glb node tree, applies the tracking stream
through the same parent-relative transform, and measures the gap on every
segment.  A pose where the simulated body is down is a pose where the rendered
pelvis is down: the screen cannot stand a fallen body up.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

from .spec import body_spec
from .style import style_paths, write_style
from .world import BodyWorld

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
TEST_DIR = LAB / "tests"
NODE_CHECK = TEST_DIR / "render_check.mjs"


def _qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ])


def _qaxis_angle(axis: tuple[float, float, float], degrees: float):
    angle = math.radians(degrees) / 2.0
    norm = math.sqrt(sum(v * v for v in axis)) or 1.0
    s = math.sin(angle) / norm
    return (math.cos(angle), axis[0] * s, axis[1] * s, axis[2] * s)


POSES = [
    {"name": "01_stance", "root_z": 0.82, "root_q": (1, 0, 0, 0), "joints": {}},
    {"name": "02_lean", "root_z": 0.80, "root_q": (1, 0, 0, 0), "joints": {"waist_pitch": 0.60, "neck_pitch": -0.20}},
    {"name": "03_crouch", "root_z": 0.70, "root_q": (1, 0, 0, 0),
     "joints": {"hip_pitch_l": -0.75, "hip_pitch_r": -0.75, "knee_pitch_l": 1.15, "knee_pitch_r": 1.15,
                "ankle_pitch_l": -0.35, "ankle_pitch_r": -0.35}},
    {"name": "04_arm_left", "root_z": 0.82, "root_q": (1, 0, 0, 0),
     "joints": {"shoulder_roll_l": -1.20, "elbow_pitch_l": 0.45}},
    {"name": "05_arm_right", "root_z": 0.82, "root_q": (1, 0, 0, 0),
     "joints": {"shoulder_roll_r": 1.20, "elbow_pitch_r": 0.45}},
    {"name": "06_waist_twist", "root_z": 0.82, "root_q": (1, 0, 0, 0),
     "joints": {"waist_yaw": 0.55, "neck_yaw": -0.55}},
    {"name": "07_head_turn", "root_z": 0.82, "root_q": (1, 0, 0, 0),
     "joints": {"neck_yaw": 0.80, "neck_pitch": 0.30}},
    {"name": "08_step", "root_z": 0.79, "root_q": (1, 0, 0, 0),
     "joints": {"hip_pitch_l": -0.70, "knee_pitch_l": 0.90, "ankle_pitch_l": -0.25,
                "hip_pitch_r": 0.25, "knee_pitch_r": 0.20}},
    {"name": "09_tilt", "root_z": 0.78, "root_q": _qaxis_angle((1, 0, 0), 22.0), "joints": {}},
    {"name": "10_fall", "root_z": 0.24, "root_q": _qaxis_angle((0, 1, 0), 82.0),
     "joints": {"hip_pitch_l": -0.30, "knee_pitch_l": 0.60, "hip_pitch_r": 0.40, "knee_pitch_r": 0.30,
                "shoulder_pitch_l": 0.60, "shoulder_pitch_r": -0.30}},
]


def build_poses() -> dict[str, Any]:
    spec = body_spec("bipede")
    world = BodyWorld(spec, scene="flat", seed=46060, max_seconds=1.0, vision=False, table=None)
    poses = []
    for item in POSES:
        mujoco.mj_resetData(world.model, world.data)
        world.data.qpos[world.root_qpos : world.root_qpos + 3] = (0.0, 0.0, item["root_z"])
        world.data.qpos[world.root_qpos + 3 : world.root_qpos + 7] = item["root_q"]
        for index, joint in enumerate(spec.joints):
            value = item["joints"].get(joint.mujoco, joint.home)
            world.data.qpos[int(world.qpos_adr[index])] = value
        mujoco.mj_forward(world.model, world.data)
        rows = world.segment_rows()
        height = float(world.data.body(world.root_body_id).xpos[2])
        upright = float(np.asarray(world.data.body(world.root_body_id).xmat).reshape(3, 3)[2, 2])
        poses.append({
            "name": item["name"],
            "root": {"z": round(item["root_z"], 5), "quat": [round(float(v), 6) for v in item["root_q"]]},
            "joints": item["joints"],
            "segments": {row["name"]: {"p": row["pos"], "q": row["quat"]} for row in rows},
            "height_m": round(height, 5),
            "upright": round(upright, 5),
            "fallen": bool(height < 0.45 or upright < 0.50),
        })
    world.close()
    payload = {
        "schema": "numenia.s46.poses/1",
        "body": spec.key,
        "segments": spec.part_names,
        "poses": poses,
        "glb": str(style_paths(spec.key, "ambre")["body"].relative_to(ROOT)),
        "mapping": str(style_paths(spec.key, "ambre")["mapping"].relative_to(ROOT)),
    }
    (TEST_DIR / "poses.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def run_render_check() -> dict[str, Any]:
    write_style(body_spec("bipede"), "ambre")
    payload = build_poses()
    output = TEST_DIR / "render_check.json"
    command = [
        "node", str(NODE_CHECK),
        str(ROOT / payload["glb"]),
        str(TEST_DIR / "poses.json"),
        str(output),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if completed.returncode != 0:
        return {"ok": False, "error": completed.stderr[-2000:], "command": command}
    result = json.loads(output.read_text(encoding="utf-8"))
    result["node_version"] = completed.stdout.strip().splitlines()[-1] if completed.stdout.strip() else ""
    return result


def measure() -> dict[str, Any]:
    result = run_render_check()
    judges = json.loads((LAB / "juges.json").read_text(encoding="utf-8"))["fidelity"]
    result["judge"] = judges
    (TEST_DIR / "fidelity.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


if __name__ == "__main__":
    report = measure()
    print(json.dumps({key: report.get(key) for key in ("ok", "max_position_m", "max_angle_deg", "fall_ok", "error")}, ensure_ascii=False))
