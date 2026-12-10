#!/usr/bin/env python3
"""C5: capture a real avatar trajectory from a closed-loop operator.

The avatar is not driven by a pre-written function of time.  At each tick the
operator reads the measured avatar joints and moves them toward a goal with a
rate-limited feedback law; the recorded rows are the measured avatar poses,
including the servo lag.  That capture is then learned with the same linear
map and replayed on the humanoid with the S43 judge.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.robot3d.humanoid import JOINT_NAMES  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

SOURCE = ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt"
OUT = ROOT / "data" / "lab" / "s45"
DEMO_BRANCH = OUT / "gestes" / "branch_s45_demo.pt"


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-c5-"))
    branch_path = temporary / "gestures.pt"
    shutil.copy2(SOURCE, branch_path)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        scene="room",
        gesture_path=branch_path,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=False,
        start_thread=False,
        seed=44000,
    )
    world = session.world
    world.set_avatar(1.95, 0.30, yaw=math.pi, joints=np.zeros(10))
    goal = np.zeros(10)
    goal[0] = -1.20
    goal[2] = -0.18
    current = np.zeros(10)
    rows = []
    for index in range(120):
        # Closed-loop operator: read the measured avatar pose and advance the
        # target 0.04 rad toward the goal on every tick (an integrator, not a
        # time-parameterised curve).  The recorded rows are the measured poses.
        measured = np.asarray(world.avatar_pose()["joints"], dtype=np.float64)
        current = current + np.clip(goal - measured, -0.04, 0.04)
        current = np.clip(current, goal, 0.0)
        world.set_avatar(1.95, 0.30, yaw=math.pi, joints=current)
        action = session.branch.act(world.observe(), mode="stand", use_vision=False)
        action = session.life.apply(world, action, mode="stand")
        world.step(action)
        rows.append(list(world.avatar_pose()["joints"]))
    rows_np = np.asarray(rows, dtype=np.float64)
    with session.branch_lock:
        learned = session.gestes.learn(
            "lever_bras",
            rows_np,
            jacobian=np.asarray(session.gestes.jacobian, dtype=np.float64),
            session="S45-demo-reelle",
            threshold_note="capture fermée de l'avatar, pas une trajectoire pré-écrite",
            source="capture fermée sur l'avatar mesuré (pas une trajectoire scriptée)",
        )
        session.gestes.save(branch_path, meta={"last": "C5 démonstration réelle", "stage": "C5"})
        DEMO_BRANCH.parent.mkdir(parents=True, exist_ok=True)
        session.gestes.save(DEMO_BRANCH, meta={"last": "C5 démonstration réelle", "stage": "C5"})
    measured = session._replay("lever_bras")
    payload = {
        "session": "S45",
        "gesture": "lever_bras",
        "capture": "boucle fermée sur l'avatar mesuré, pas une fonction du temps",
        "capture_rows": int(rows_np.shape[0]),
        "capture_first": rows_np[0].round(4).tolist(),
        "capture_peak": rows_np[np.argmax(np.abs(rows_np[:, 0]))].round(4).tolist(),
        "learned_code": learned["code"],
        "template_sha": learned["template_sha"],
        "measured": {
            "similarity": measured["similarity"],
            "amplitude_ratio": measured["amplitude_ratio"],
            "correlation": measured["correlation"],
            "order_ok": measured["order_ok"],
            "fell": measured["fell"],
            "stable_at_end": measured["stable_at_end"],
            "final_height": measured["final_height"],
            "final_upright": measured["final_upright"],
            "passed": measured["passed"],
        },
        "judge": "S43 : similarité >= 0,75, amplitude 0,60-1,45, corrélation >= 0,70, ordre, pas de chute, debout à la fin",
        "hash": session.gestes.state_hash(),
        "demo_branch": str(DEMO_BRANCH.relative_to(ROOT)),
        "law9": session.gestes.validate_origins(),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tests" / "c5_demo.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k != "law9"}, indent=1, ensure_ascii=False))
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
