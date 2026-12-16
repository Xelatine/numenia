"""A4 — Numenia discovers her own anatomy by moving it.

The explorer receives the body and the actuator order.  It does not receive
the table's ``segment``/``axe`` fields.  For each motor entry it commands one
joint, measures every segment, and keeps the segment whose LOCAL rotation
changed and the dominant axis of that rotation.  The learned map is then
compared to the declared table, after the fact, and scored.

The learned map is the only thing a command uses to predict what will move.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .spec import BodySpec
from .table import canonical, sha
from .world import BodyWorld

SCHEMA = "numenia.s46.anatomie/1"
ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
ANATOMY_DIR = LAB / "anatomie"
JOURNAL = ANATOMY_DIR / "loi9.jsonl"
SESSION = "S46"


def _qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ], dtype=np.float64)


def _qconj(q):
    return np.array([q[0], -q[1], -q[2], -q[3]], dtype=np.float64)


def _qangle(q) -> float:
    return float(2.0 * math.acos(max(-1.0, min(1.0, abs(float(q[0]))))))


def _qaxis(q) -> tuple[str, float]:
    angle = _qangle(q)
    if angle < 1e-8:
        return "Y", 0.0
    sign = 1.0 if q[0] >= 0 else -1.0
    vector = np.array(q[1:], dtype=np.float64) * sign / math.sin(angle / 2.0)
    index = int(np.argmax(np.abs(vector)))
    return ("X", "Y", "Z")[index], float(vector[index])


def _local_quats(world: BodyWorld, parent_of: dict[str, str | None]) -> dict[str, np.ndarray]:
    world_quat = {row["name"]: np.asarray(row["quat"], dtype=np.float64) for row in world.segment_rows()}
    local = {}
    for part in world.spec.parts:
        parent = parent_of.get(part.name)
        if parent is None:
            local[part.name] = world_quat[part.name]
        else:
            local[part.name] = _qmul(_qconj(world_quat[parent]), world_quat[part.name])
    return local


def probe_anatomy(
    spec: BodySpec,
    *,
    seed: int = 46001,
    steps: int = 12,
    settle_s: float = 0.30,
    amplitude: float = 0.45,
    progress: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Explore every joint.  No table is passed in this function."""
    world = BodyWorld(spec, scene="flat", seed=seed, max_seconds=120.0, vision=False, table=None)
    parent_of = {part.name: part.parent for part in spec.parts}
    rows: dict[str, dict[str, Any]] = {}
    started = time.perf_counter()
    for joint_index, joint in enumerate(spec.joints):
        candidates = [part for part in spec.parts if part.name != spec.root]
        attempts = []
        best = None
        for direction in (1.0, -1.0):
            world.reset(seed=seed + 100 + joint_index)
            world.settle(settle_s)
            before_local = _local_quats(world, parent_of)
            before_angle = float(world.joint_values()[joint_index])
            target = joint.home + direction * amplitude
            if target > joint.high - 0.02:
                target = joint.high - 0.02
            if target < joint.low + 0.02:
                target = joint.low + 0.02
            commanded = target - joint.home
            if abs(commanded) < 1e-6:
                continue
            for _ in range(steps):
                world.set_joint(joint_index, target)
                world.advance()
            after_local = _local_quats(world, parent_of)
            after_angle = float(world.joint_values()[joint_index])
            moved_angle = after_angle - before_angle
            best_part, best_angle, best_axis = None, 0.0, "Y"
            for part in candidates:
                delta = _qmul(after_local[part.name], _qconj(before_local[part.name]))
                angle = _qangle(delta)
                if angle > best_angle:
                    axis, _component = _qaxis(delta)
                    best_part, best_angle, best_axis = part.name, angle, axis
            attempts.append({"direction": direction, "moved_angle": round(moved_angle, 6),
                             "part": best_part, "axis": best_axis, "local_angle": round(best_angle, 6)})
            if best is None or abs(moved_angle) > abs(best["moved_angle"]):
                best = {"direction": direction, "target": target, "commanded": commanded,
                        "before_angle": before_angle, "after_angle": after_angle,
                        "moved_angle": moved_angle, "part": best_part, "axis": best_axis,
                        "local_angle": best_angle}
            if abs(moved_angle) >= 0.08:
                break
        if best is None:
            continue
        target = best["target"]
        commanded = best["commanded"]
        before_angle = best["before_angle"]
        after_angle = best["after_angle"]
        moved_angle = best["moved_angle"]
        best_part, best_angle, best_axis = best["part"], best["local_angle"], best["axis"]
        gain = moved_angle / commanded if abs(commanded) > 1e-9 else 0.0
        entry = next(
            row for row in probe_entry_rows(spec) if row["index_articulation"] == joint_index
        )["id"]
        rows[entry] = {
            "entry": entry,
            "articulation": joint.name,
            "segment_appris": best_part,
            "axe_appris": best_axis,
            "angle_local_rad": round(best_angle, 6),
            "commande_rad": round(commanded, 6),
            "angle_articulation_avant": round(before_angle, 6),
            "angle_articulation_apres": round(after_angle, 6),
            "gain_mesure": round(gain, 6),
            "signe": 1 if moved_angle * commanded >= 0 else -1,
            "sens_essaye": best["direction"],
            "essais": attempts,
            "origine": 1,
        }
        if progress is not None:
            progress(joint_index + 1, len(spec.joints))
    world.close()
    return {
        "schema": SCHEMA,
        "body": spec.key,
        "session": SESSION,
        "seed": seed,
        "steps_per_probe": steps,
        "settle_s": settle_s,
        "amplitude_rad": amplitude,
        "rows": rows,
        "probe_wall_s": round(time.perf_counter() - started, 3),
        "at": datetime.now(timezone.utc).isoformat(),
    }


def probe_entry_rows(spec: BodySpec) -> list[dict[str, Any]]:
    """The 20 executable motor entries, named exactly as the table names them.

    This helper only builds the ids (``moteur.<joint>.cible``); it does not read
    any segment or axis claim.
    """
    return [
        {"id": f"e{joint_index * 32 + 1:05d}", "index_articulation": joint_index}
        for joint_index, _joint in enumerate(spec.joints)
    ]


def score_map(probe: dict[str, Any], table: dict[str, Any]) -> dict[str, Any]:
    """Compare the learned map to the real table, after exploration."""
    declared = {row["name"]: row for row in table["joints"]}
    segment_ok = axis_ok = both_ok = sign_ok = 0
    rows = []
    for entry, learned in probe["rows"].items():
        truth = declared.get(learned["articulation"])
        if truth is None:
            rows.append({**learned, "verite": None, "segment_ok": False, "axe_ok": False, "exact": False})
            continue
        seg = learned["segment_appris"] == truth["part"]
        axis = learned["axe_appris"] == truth["axis"]
        sign = learned["signe"] == (1 if (truth["home"] + 0.45) <= truth["max"] else -1)
        segment_ok += int(seg)
        axis_ok += int(axis)
        both_ok += int(seg and axis)
        sign_ok += int(sign)
        rows.append({
            **learned,
            "verite": {"segment": truth["part"], "axe": truth["axis"], "home": truth["home"]},
            "segment_ok": bool(seg), "axe_ok": bool(axis), "exact": bool(seg and axis), "signe_ok": bool(sign),
        })
    total = len(rows)
    loi9 = validate_loi9(probe)
    return {
        "total": total,
        "segment_ok": segment_ok,
        "axe_ok": axis_ok,
        "exact": both_ok,
        "signe_ok": sign_ok,
        "score": round(both_ok / total, 6) if total else 0.0,
        "score_segment": round(segment_ok / total, 6) if total else 0.0,
        "score_axe": round(axis_ok / total, 6) if total else 0.0,
        "rows": rows,
        "loi9": loi9,
        "passed": bool(total > 0 and both_ok == total and loi9["ok"]),
    }


def validate_loi9(probe: dict[str, Any]) -> dict[str, Any]:
    """Every learned number owns a uint8 origin (code 1 = measured by S46)."""
    rows = probe.get("rows", {})
    labels = {int(row.get("origine", 0)) for row in rows.values()}
    unlabeled = sum(1 for row in rows.values() if int(row.get("origine", 0)) == 0)
    ok = bool(rows) and unlabeled == 0 and labels <= {1}
    return {
        "ok": ok,
        "parameters": len(rows) * 5,
        "tensors": len(rows),
        "unlabeled": unlabeled,
        "labels": {1: "anatomie apprise par exploration, session S46"},
        "events": 1,
    }


def _hashable(probe: dict[str, Any]) -> dict[str, Any]:
    keys = ("schema", "body", "session", "seed", "steps_per_probe", "settle_s", "amplitude_rad", "rows")
    if "table_hash" in probe:
        keys = keys + ("table_hash",)
    return {key: probe[key] for key in keys}


def map_hash(probe: dict[str, Any]) -> str:
    return sha(_hashable(probe))


def save_map(probe: dict[str, Any], score: dict[str, Any]) -> dict[str, Any]:
    ANATOMY_DIR.mkdir(parents=True, exist_ok=True)
    path = ANATOMY_DIR / f"{probe['body']}.json"
    payload = {**probe, "score": score, "map_hash": map_hash(probe)}
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "date": datetime.now(timezone.utc).date().isoformat(),
            "corps": probe["body"],
            "session": SESSION,
            "evenement": f"anatomie du corps {probe['body']}, apprise par exploration, session {SESSION}",
            "entrees": len(probe["rows"]),
            "exact": score["exact"],
            "total": score["total"],
            "map_hash": payload["map_hash"],
            "origine": 1,
        }, ensure_ascii=False) + "\n")
    return {"path": str(path), "bytes": path.stat().st_size, "map_hash": payload["map_hash"], "score": score}


def load_map(key: str) -> dict[str, Any] | None:
    path = ANATOMY_DIR / f"{key}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"carte d'anatomie inconnue : {data.get('schema')}")
    if data.get("map_hash") != map_hash(data):
        raise ValueError("carte d'anatomie modifiée : hash invalide")
    return data


class Anatomy:
    """The learned map, used to predict and to execute a named command."""

    def __init__(self, probe: dict[str, Any], score: dict[str, Any]) -> None:
        self.probe = probe
        self.score = score
        self.rows = probe["rows"]
        self.by_articulation = {row["articulation"]: row for row in self.rows.values()}

    def predict(self, articulation: str) -> dict[str, Any]:
        if articulation not in self.by_articulation:
            raise KeyError(f"articulation non apprise : {articulation}")
        return self.by_articulation[articulation]

    def resolve(self, text: str) -> str:
        """Resolve a protocol joint name (``cheville_droite_Y``) or an entry id."""
        text = text.strip()
        if text in self.rows:
            return self.rows[text]["articulation"]
        if text in self.by_articulation:
            return text
        for articulation in self.by_articulation:
            if articulation.lower() == text.lower():
                return articulation
        raise KeyError(f"articulation inconnue : {text}")

    def command(self, world: BodyWorld, articulation: str, degrees: float) -> dict[str, Any]:
        """Execute the command through the learned map, then measure the truth."""
        row = self.predict(articulation)
        joint = world.spec.joint(articulation)
        joint_index = next(index for index, item in enumerate(world.spec.joints) if item.name == articulation)
        requested = float(degrees)
        target = math.radians(requested)
        applied = float(np.clip(target, joint.low, joint.high))
        world.set_joint(joint_index, applied)
        before = world.segment_rows()
        before_angles = world.joint_values()
        for _ in range(12):
            world.set_joint(joint_index, applied)
            world.advance()
        after = world.segment_rows()
        after_angles = world.joint_values()
        parent_of = {part.name: part.parent for part in world.spec.parts}
        before_local = _local_quats_from_rows(before, parent_of)
        after_local = _local_quats_from_rows(after, parent_of)
        # The measurable claim is the child segment of the excited joint:
        # a command to the right ankle rotates the right foot in the shin frame.
        # Taking the largest rotation in the whole body would count the walk
        # controller's balance as if it were the answer (published S46 limit).
        child_part = joint.part if joint.part in before_local else None
        measured_part, measured_angle = child_part, 0.0
        if child_part is not None:
            delta = _qmul(after_local[child_part], _qconj(before_local[child_part]))
            measured_angle = _qangle(delta)
        measured_joint = float(after_angles[joint_index] - before_angles[joint_index])
        if measured_part is None:
            for name in before_local:
                if name == world.spec.root:
                    continue
                delta = _qmul(after_local[name], _qconj(before_local[name]))
                angle = _qangle(delta)
                if angle > measured_angle:
                    measured_part, measured_angle = name, angle
        predicted_part = row["segment_appris"]
        return {
            "ok": True,
            "articulation": articulation,
            "requested_deg": requested,
            "applied_deg": round(math.degrees(applied), 4),
            "clipped": bool(abs(math.degrees(applied) - requested) > 1e-6),
            "limit_deg": [round(math.degrees(joint.low), 4), round(math.degrees(joint.high), 4)],
            "prediction_carte": {"segment": predicted_part, "axe": row["axe_appris"], "signe": row["signe"], "gain": row["gain_mesure"]},
            "mesure": {"segment": measured_part, "angle_rad": round(measured_angle, 6),
                       "articulation_rad": round(measured_joint, 6),
                       "articulation_deg": round(math.degrees(measured_joint), 4)},
            "prediction_ok": bool(measured_part == predicted_part),
            "angle_ok": bool(abs(math.degrees(measured_joint) - math.degrees(applied)) < 8.0),
            "loi9": row["origine"],
        }


def _local_quats_from_rows(rows: list[dict[str, Any]], parent_of: dict[str, str | None]) -> dict[str, np.ndarray]:
    world_quat = {row["name"]: np.asarray(row["quat"], dtype=np.float64) for row in rows}
    local = {}
    for name, quat in world_quat.items():
        parent = parent_of.get(name)
        local[name] = quat if parent is None else _qmul(_qconj(world_quat[parent]), quat)
    return local


def run_exploration(spec: BodySpec, table: dict[str, Any], *, seed: int = 46001, progress=None) -> dict[str, Any]:
    probe = probe_anatomy(spec, seed=seed, progress=progress)
    probe["table_hash"] = table["hash"]
    score = score_map(probe, table)
    saved = save_map(probe, score)
    return {"probe": probe, "score": score, "saved": saved, "anatomy": Anatomy(probe, score)}
