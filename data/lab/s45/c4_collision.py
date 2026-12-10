#!/usr/bin/env python3
"""C4: the commander's avatar cannot cross the closed-room walls.

The avatar root is kinematic and clamped to ROOM_HALF - 0.35 = 2.65 m.  The
inner wall face is ROOM_HALF - ROOM_WALL = 2.94 m.  The torso half-width is
read from the compiled model, not assumed.  Objects: the room scene has none
(scene_description('room')['objects'] == 0); the open world has no avatar.
That residual is published, not hidden.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.robot3d.humanoid import ROOM_HALF, ROOM_WALL, scene_description  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

OUT = ROOT / "data" / "lab" / "s45"
LIMIT = ROOM_HALF - ROOM_WALL - 0.34 - 0.02
WALL_INNER = ROOM_HALF - ROOM_WALL


def pose_x(session: SalleSession) -> float:
    return float(session.world.avatar_pose()["pos"][0])


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-c4-"))
    gesture = temporary / "gestures.pt"
    shutil.copy2(ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt", gesture)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        scene="room",
        gesture_path=gesture,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=False,
        start_thread=True,
        seed=45000,
    )
    torso = session.world.model.geom("avatar_torso")
    half_width = float(max(torso.size[0], torso.size[1]))
    limit = ROOM_HALF - ROOM_WALL - half_width - 0.02
    placed = session.place_avatar(4.5, 0.0)["avatar"]["pos"]
    walked = session.move_avatar(10.0, 0.0)["avatar"]["pos"]
    corner = session.place_avatar(-9.0, 9.0)["avatar"]["pos"]
    x_after_walk = float(walked[0])
    corner_x, corner_y = float(corner[0]), float(corner[1])
    outer = max(abs(x_after_walk), abs(corner_x), abs(corner_y)) + half_width
    checks = {
        "placed_inside": abs(float(placed[0])) <= limit + 1e-6,
        "walk_clamped": abs(x_after_walk) <= limit + 1e-6,
        "corner_clamped": abs(corner_x) <= limit + 1e-6 and abs(corner_y) <= limit + 1e-6,
        "body_inside_wall": outer < WALL_INNER,
    }
    payload = {
        "session": "S45",
        "scene": "room",
        "judge": "racine <= ROOM_HALF - ROOM_WALL - demi-torse - 0,02 ; racine + demi-torse < face interne",
        "room_half_m": ROOM_HALF,
        "wall_inner_m": round(WALL_INNER, 4),
        "avatar_limit_m": round(limit, 4),
        "torso_half_width_m": round(half_width, 4),
        "placed_4_5_m": round(float(placed[0]), 4),
        "walk_from_limit_by_10_m": round(x_after_walk, 4),
        "corner_minus9_plus9": [round(corner_x, 4), round(corner_y, 4)],
        "body_outer_m": round(outer, 4),
        "wall_gap_m": round(WALL_INNER - outer, 4),
        "checks": checks,
        "ok": all(checks.values()),
        "objects_in_room": int(scene_description("room")["objects"]),
        "residual": "les objets du monde ouvert n'ont pas d'avatar ; l'avatar de la salle peut encore traverser les objets visuels (aucun dans la salle) — dette C4 partielle, raison publiée",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tests" / "c4_collision.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=1, ensure_ascii=False))
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
