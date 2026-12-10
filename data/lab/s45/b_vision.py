#!/usr/bin/env python3
"""B1/B2 baseline: classifier bias, live cost, and the published judge.

Measures the learned 3-class argmax against the S43 occupancy/motion judge on
three live cases: open-world walk (no visitor), room with a static avatar,
room with a moving avatar.  Also times the 48x48 head render and the state
payload, so the cost claim is measured, not guessed.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.demo import measured_action  # noqa: E402
from mycelia.robot3d.life import LifeController  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld, motion, occupancy  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45" / "tests"
MOTION_THRESHOLD = 2.5
PRESENCE_OCCUPANCY = 0.010


def judge(frame: np.ndarray, previous: np.ndarray | None) -> dict:
    area = occupancy(frame)
    move = motion(previous, frame)
    if area < PRESENCE_OCCUPANCY:
        label = "vide"
    elif move >= MOTION_THRESHOLD:
        label = "mouvement"
    else:
        label = "present"
    return {"class": label, "occupancy": round(float(area), 4), "motion": round(float(move), 3)}


def classify(branch, previous, frame) -> list[float]:
    pair = np.stack([previous, frame]) if previous is not None else np.stack([frame, frame])
    return [round(float(v), 4) for v in branch.classify(pair)]


def open_walk(branch, frames: int = 20) -> dict:
    world = HumanoidWorld("open", seed=44001, max_seconds=30.0, task="walk", vision=True, vision_every=5)
    life = LifeController(seed=44000)
    previous = None
    rows = []
    for index in range(frames * 5):
        action = measured_action(branch, world, life, mode="walk")
        _, _, done, _ = world.step(action)
        if world.last_frame is not None and index % 5 == 0:
            frame = world.last_frame
            rows.append({"judge": judge(frame, previous), "probs": classify(branch, previous, frame)})
            previous = frame
        if done:
            break
    world.close()
    return {
        "case": "open_walk",
        "rows": rows,
        "learned_mobile": sum(1 for row in rows if int(np.argmax(row["probs"])) == 2),
        "judge_mobile": sum(1 for row in rows if row["judge"]["class"] == "mouvement"),
        "total": len(rows),
    }


def room_avatar(branch, *, moving: bool, frames: int = 12) -> dict:
    world = HumanoidWorld("room", seed=44000, max_seconds=30.0, task="stand", vision=True, vision_every=2)
    world.set_avatar(1.95, 0.30, yaw=math.pi)
    world.last_frame = world.render_vision()
    previous = None
    rows = []
    for index in range(frames * 2):
        if moving:
            world.set_avatar(1.95, 0.30 - 0.05 * index, yaw=math.pi)
        _, _, done, _ = world.step(np.zeros(20))
        if index % 2 == 0:
            frame = world.render_vision()
            rows.append({"judge": judge(frame, previous), "probs": classify(branch, previous, frame)})
            previous = frame
        if done:
            break
    world.close()
    return {
        "case": "room_moving" if moving else "room_static",
        "rows": rows,
        "learned_mobile": sum(1 for row in rows if int(np.argmax(row["probs"])) == 2),
        "judge_mobile": sum(1 for row in rows if row["judge"]["class"] == "mouvement"),
        "total": len(rows),
    }


def cost() -> dict:
    world = HumanoidWorld("room", seed=44000, max_seconds=10.0, task="stand", vision=True)
    world.set_avatar(1.95, 0.30, yaw=math.pi)
    world.render_vision()
    started = time.perf_counter()
    count = 50
    for _ in range(count):
        frame = world.render_vision()
    elapsed = time.perf_counter() - started
    state = world.render_geometry()
    payload = json.dumps(state.get("vision", []))
    world.close()
    return {
        "render_ms": round(elapsed * 1000.0 / count, 3),
        "render_hz_max": round(count / elapsed, 1),
        "vision_values": len(state.get("vision", [])),
        "vision_json_bytes": len(payload),
        "pixels": int(np.asarray(frame).size),
    }


if __name__ == "__main__":
    branch = MotorVisionBranch.load(BRANCH)
    payload = {
        "branch_hash": branch.state_hash(),
        "judge": {"motion_threshold": MOTION_THRESHOLD, "presence_occupancy": PRESENCE_OCCUPANCY},
        "open_walk": open_walk(branch),
        "room_static": room_avatar(branch, moving=False),
        "room_moving": room_avatar(branch, moving=True),
        "cost": cost(),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "b_vision_after.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    for key in ("open_walk", "room_static", "room_moving"):
        row = payload[key]
        print(key, "learned_mobile", row["learned_mobile"], "/", row["total"], "judge_mobile", row["judge_mobile"], "|",
              [r["judge"]["class"] for r in row["rows"]][:12], flush=True)
    print("cost", payload["cost"], flush=True)
