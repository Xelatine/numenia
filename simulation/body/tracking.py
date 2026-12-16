"""C1 — the tracking journal: one archived session, one life recording.

Each control tick writes one JSON line:

    {"t": 1.24, "frame": 62, "body": "bipede", "fallen": false,
     "segments": {"bassin": {"p": [...], "q": [...]}, ...}}

The journal is readable, hashable and replayable.  It is the only source the
stylised renderer receives: the page never reads MuJoCo directly.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ..robot3d.branch import MotorVisionBranch
from ..robot3d.life import LifeController
from .spec import BodySpec, body_spec
from .world import BodyWorld

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
TRACKING = LAB / "tracking"
SCHEMA = "numenia.s46.tracking/1"
HZ = 50


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


class PoseRecorder:
    def __init__(self, path: str | Path, body: str, *, mode: str = "marche") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("w", encoding="utf-8")
        self.body = body
        self.mode = mode
        self.frames = 0
        self.started = time.perf_counter()
        self.segment_counts: set[int] = set()
        self.fallen_events: list[int] = []
        self.last_t = -1.0
        self.monotonic = True

    def push(self, t: float, segments: list[dict[str, Any]], *, fallen: bool = False) -> None:
        if t <= self.last_t:
            self.monotonic = False
        self.last_t = float(t)
        row = {
            "t": round(float(t), 6),
            "frame": self.frames,
            "body": self.body,
            "mode": self.mode,
            "fallen": bool(fallen),
            "segments": {
                item["name"]: {"p": [round(float(v), 6) for v in item["pos"]],
                               "q": [round(float(v), 6) for v in item["quat"]]}
                for item in segments
            },
        }
        self.handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.frames += 1
        self.segment_counts.add(len(segments))
        if fallen and (not self.fallen_events or self.fallen_events[-1] != self.frames - 1):
            self.fallen_events.append(self.frames)
        if self.frames % 25 == 0:
            self.handle.flush()

    def close(self) -> dict[str, Any]:
        self.handle.flush()
        self.handle.close()
        return {
            "schema": SCHEMA,
            "path": str(self.path),
            "body": self.body,
            "mode": self.mode,
            "frames": self.frames,
            "hz": HZ,
            "seconds": round(self.frames / HZ, 3),
            "segment_counts": sorted(self.segment_counts),
            "monotonic": self.monotonic,
            "fallen_events": self.fallen_events,
            "bytes": self.path.stat().st_size,
            "sha256": _sha(self.path),
            "wall_s": round(time.perf_counter() - self.started, 3),
        }


def _quad_params() -> dict[str, float]:
    return {"amp": 0.35, "lift": 0.15, "hz": 2.0, "knee_phase": 0.35}


def record_session(
    key: str,
    *,
    seed: int = 46050,
    seconds: float = 4.8,
    mode: str = "marche",
    path: str | Path | None = None,
) -> dict[str, Any]:
    spec = body_spec(key)
    world = BodyWorld(spec, scene="open" if key == "bipede" else "flat", seed=seed, max_seconds=seconds + 2.0)
    world.settle(0.30)
    if path is None:
        TRACKING.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = TRACKING / f"session_{stamp}_{key}.jsonl"
    recorder = PoseRecorder(path, key, mode=mode)
    branch = MotorVisionBranch.load(ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt") if key == "bipede" else None
    life = LifeController(seed=seed) if key == "bipede" else None
    index = {joint.mujoco: i for i, joint in enumerate(spec.joints)}
    steps = int(round(seconds * HZ))
    for step in range(steps):
        if key == "bipede":
            action = branch.act(world.observation(), mode="walk", use_vision=False)
            action = life.apply(world, action, mode="walk", life_scale=0.7)
            world.step(action)
        elif key == "quadrupede":
            phase = 2.0 * math.pi * _quad_params()["hz"] * (step / HZ)
            for leg, offset in (("avant_gauche", 0.0), ("avant_droit", math.pi), ("arriere_gauche", math.pi), ("arriere_droit", 0.0)):
                wave = math.sin(phase + offset)
                world.set_joint(index[f"hanche_tangage_{leg}"], -0.30 + _quad_params()["amp"] * wave)
                world.set_joint(index[f"genou_{leg}"], 0.60 + _quad_params()["lift"] * max(0.0, math.sin(phase + offset + _quad_params()["knee_phase"])))
                world.set_joint(index[f"cheville_{leg}"], -0.30 - 0.6 * _quad_params()["amp"] * wave)
            world.advance()
        else:
            world.set_joint(index["coude_tangage"], 0.35 + 0.25 * math.sin(2.0 * math.pi * 0.4 * step / HZ))
            world.advance()
        recorder.push(world.time, world.segment_rows(), fallen=world.fallen)
        if world.fallen:
            # A fall is part of the life recording; do not hide it.
            continue
    summary = recorder.close()
    world.close()
    return summary


def read_journal(path: str | Path, *, limit: int | None = None) -> dict[str, Any]:
    rows = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for index, line in enumerate(handle):
            if limit is not None and index >= limit:
                break
            if line.strip():
                rows.append(json.loads(line))
    return {"rows": rows, "frames": len(rows)}


def replay_check(path: str | Path, *, expected_segments: int | None = None) -> dict[str, Any]:
    data = read_journal(path)
    rows = data["rows"]
    if not rows:
        return {"ok": False, "reason": "journal vide"}
    times = [float(row["t"]) for row in rows]
    monotonic = all(b > a for a, b in zip(times, times[1:]))
    counts = sorted({len(row["segments"]) for row in rows})
    names_ok = all(all(isinstance(value.get("p"), list) and len(value["p"]) == 3 and isinstance(value.get("q"), list) and len(value["q"]) == 4 for value in row["segments"].values()) for row in rows)
    expected = expected_segments if expected_segments is not None else counts[0] if counts else 0
    return {
        "ok": bool(monotonic and names_ok and counts == [expected] and len(rows) >= 2),
        "frames": len(rows),
        "seconds": round(times[-1] - times[0], 4) if len(times) > 1 else 0.0,
        "hz": round((len(rows) - 1) / max(1e-9, times[-1] - times[0]), 3) if len(times) > 1 else 0.0,
        "monotonic": monotonic,
        "segment_counts": counts,
        "expected_segments": expected,
        "names_ok": names_ok,
        "fallen_frames": sum(1 for row in rows if row.get("fallen")),
        "sha256": _sha(Path(path)),
        "bytes": Path(path).stat().st_size,
    }


def list_sessions() -> list[dict[str, Any]]:
    rows = []
    if TRACKING.exists():
        for path in sorted(TRACKING.glob("*.jsonl"), key=lambda item: item.stat().st_mtime, reverse=True)[:40]:
            rows.append({"name": path.name, "bytes": path.stat().st_size,
                         "mtime": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()})
    return rows
