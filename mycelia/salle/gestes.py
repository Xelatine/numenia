"""Les gestes de S43 — une bibliothèque, une trajectoire de référence, une carte loi 9.

A reference trajectory is played by the avatar.  The room records the avatar's
ten joint angles and the head-camera frames.  The trajectory is resampled to 24
keyframes and stored as the gesture's TEMPLATE: that template is the learned
object, not a canned animation.  It is not a capture of the commander's body;
the page and the law-9 labels say « trajectoire de référence scriptée ».  A linear body map
turns the template into twenty humanoid servo commands.  The map is built from
a MEASURED diagonal Jacobian (a 20-action probe on the body, fixed seed) and a
fixed body-schema correspondence, then divided by that Jacobian.  It is not a
gradient-trained network, and the verdict says so.

Every stored number owns a uint8 origin (law 9).  Loading is strict: the state
must contain every parameter and every origin, and no origin may be zero.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ..robot3d.humanoid import ACTION_SCALE as ACTION_SCALE_KEEP
from ..robot3d.humanoid import JOINT_NAMES, STANCE as _STANCE

SCHEMA_NAME = "numenia.s43.gestes/1"
ROOT = Path(__file__).resolve().parents[2]
KEYFRAMES = 24
AVATAR_DIM = 10
ACTION_DIM = 20
STANCE = np.array([_STANCE[name] for name in JOINT_NAMES], dtype=np.float64)

# avatar joint index -> humanoid joint offsets.  This is a body correspondence,
# not a learned pose: shoulder lateral -> shoulder roll, shoulder forward ->
# shoulder pitch, elbow -> elbow, hip -> hip pitch (+ankle), knee -> knee.
SCHEMA = np.zeros((AVATAR_DIM, ACTION_DIM), dtype=np.float64)
SCHEMA[0, 5] = 0.55       # left lateral raise -> left shoulder roll (outward, -y)
SCHEMA[1, 4] = -0.85      # left forward reach -> left shoulder pitch
SCHEMA[2, 6] = -0.85      # left elbow bend
SCHEMA[3, 8] = -0.55      # right lateral raise -> right shoulder roll (outward, +y)
SCHEMA[4, 7] = -0.85      # right forward reach
SCHEMA[5, 9] = -0.85      # right elbow bend
SCHEMA[6, 12] = 0.90      # left hip forward (avatar negative -> humanoid negative)
SCHEMA[7, 13] = 0.90      # left knee bend
SCHEMA[8, 17] = 0.90
SCHEMA[9, 18] = 0.90

# Fixed judge, written before the first demonstration (data/lab/s43/juges.json).
# The published file is the only owner.  A missing or malformed judge is a
# startup failure, not a silent fallback to a duplicated constant.
_JUDGE_PATH = Path(__file__).resolve().parents[2] / "data" / "lab" / "s43" / "juges.json"
try:
    _published_gestures = json.loads(_JUDGE_PATH.read_text(encoding="utf-8"))["gestures"]
    JUDGE = {
        key: _published_gestures[key]
        for key in (
            "similarity_min",
            "amplitude_ratio_min",
            "amplitude_ratio_max",
            "correlation_min",
            "successes_target",
        )
    }
except Exception as error:
    raise RuntimeError(f"juge des gestes illisible : {_JUDGE_PATH}") from error


PROBE_STEPS = 10
PROBE_ACTION = 0.20


def _smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _pulse(u: float) -> float:
    return math.sin(math.pi * max(0.0, min(1.0, u)))


def lever_bras(u: float) -> np.ndarray:
    q = np.zeros(AVATAR_DIM)
    q[0] = -1.20 * _smooth(u / 0.45)
    q[2] = -0.18 * _smooth(u / 0.45)
    return q


def saluer(u: float) -> np.ndarray:
    q = np.zeros(AVATAR_DIM)
    lift = _smooth(u / 0.30)
    q[0] = -1.10 * lift
    wave = 0.0 if u < 0.30 else 0.5 - 0.5 * math.cos(2.0 * math.pi * 3.0 * (u - 0.30) / 0.70)
    q[2] = -0.20 - 0.55 * wave * lift
    return q


def pousser(u: float) -> np.ndarray:
    q = np.zeros(AVATAR_DIM)
    reach = _pulse(u)
    q[1] = -1.35 * reach
    q[4] = -1.35 * reach
    q[0] = -0.30 * reach
    q[3] = 0.30 * reach
    q[2] = -0.30 * reach
    q[5] = -0.30 * reach
    return q


def s_accroupir(u: float) -> np.ndarray:
    q = np.zeros(AVATAR_DIM)
    depth = _pulse(u) ** 0.7
    q[6] = -0.55 * depth
    q[8] = -0.55 * depth
    q[7] = 1.25 * depth
    q[9] = 1.25 * depth
    q[1] = -0.30 * depth
    q[4] = -0.30 * depth
    return q


GESTURES: dict[str, dict[str, Any]] = {
    "lever_bras": {
        "label": "lever le bras",
        "duration_s": 1.4,
        "trajectory": lever_bras,
        "root_drop": lambda q: 0.0,
        "defining": [5, 6],
        "order": "shoulder_peak_late",
    },
    "saluer": {
        "label": "saluer",
        "duration_s": 2.0,
        "trajectory": saluer,
        "root_drop": lambda q: 0.0,
        "defining": [5, 6],
        "order": "elbow_oscillates",
    },
    "pousser": {
        "label": "pousser",
        "duration_s": 1.3,
        "trajectory": pousser,
        "root_drop": lambda q: 0.0,
        "defining": [4, 7],
        "order": "both_shoulders_peak_together",
    },
    "s_accroupir": {
        "label": "s'accroupir",
        "duration_s": 1.8,
        "trajectory": s_accroupir,
        "root_drop": lambda q: -0.17 * max(0.0, (q[7] + q[9]) / 2.5),
        "defining": [12, 13, 17, 18],
        "order": "knees_and_hips_together",
    },
}
GESTURE_NAMES = tuple(GESTURES)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resample(rows: np.ndarray, count: int = KEYFRAMES) -> np.ndarray:
    rows = np.asarray(rows, dtype=np.float64)
    if rows.ndim != 2 or rows.shape[1] != AVATAR_DIM:
        raise ValueError(f"démonstration de forme {rows.shape}")
    if rows.shape[0] == 0:
        return np.zeros((count, AVATAR_DIM))
    index = np.linspace(0, rows.shape[0] - 1, count)
    return np.stack([np.interp(index, np.arange(rows.shape[0]), rows[:, j]) for j in range(AVATAR_DIM)], axis=1)


def probe_jacobian(world_factory, *, seed: int = 43000) -> dict:
    """Measure d(q_joint)/d(action) for the twenty servos, one at a time.

    A separate body with the same MJCF is used so the live room is untouched.
    Ten control steps per action, fixed seed, no learning involved.

    A gain measured under load can collapse (an ankle pressed on the floor moves
    by ~0.001 rad for a 0.2 command).  Dividing by that noise explodes the map,
    so a gain outside [0.20, 1.0] falls back to S42's action scale and the
    fallback is published joint by joint; it is never hidden.
    """
    baseline = world_factory(seed)
    for _ in range(PROBE_STEPS):
        baseline.step(np.zeros(ACTION_DIM))
    base_q = np.array([baseline.data.qpos[adr] for adr in baseline.qpos_adr])
    diagonal = np.zeros(ACTION_DIM)
    for index in range(ACTION_DIM):
        world = world_factory(seed)
        for _ in range(PROBE_STEPS):
            action = np.zeros(ACTION_DIM)
            action[index] = PROBE_ACTION
            world.step(action)
        q = np.array([world.data.qpos[adr] for adr in world.qpos_adr])
        diagonal[index] = float((q[index] - base_q[index]) / PROBE_ACTION)
        world.close()
    baseline.close()
    sane = (diagonal > 0.20) & (diagonal < 1.0)
    fallback = [int(index) for index in np.flatnonzero(~sane)]
    diagonal = np.where(sane, diagonal, ACTION_SCALE_KEEP)
    return {
        "diagonal": diagonal,
        "seed": seed,
        "steps": PROBE_STEPS,
        "probe": PROBE_ACTION,
        "fallback": fallback,
        "fallback_count": len(fallback),
    }


def build_map(jacobian: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """W (20x10) and b (20) so that W @ q_avatar + b is the servo command."""
    jacobian = np.asarray(jacobian, dtype=np.float64).reshape(ACTION_DIM)
    weight = (SCHEMA.T / jacobian[:, None]).astype(np.float64)
    bias = (-STANCE / jacobian).astype(np.float64)
    return weight, bias


class GestureBranch:
    """The law-9 branch of the learned gestures (own registry, own file)."""

    def __init__(self) -> None:
        self.gestures: dict[str, dict[str, Any]] = {}
        self.events: dict[int, dict[str, Any]] = {}
        self._next_code = 2
        self.skills: list[dict[str, Any]] = []
        self.jacobian: np.ndarray | None = None
        self.meta: dict[str, Any] = {}

    # ------------------------------------------------------------- law 9
    def _parameters(self) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {"birth": np.zeros(1, dtype=np.float64)}
        if self.jacobian is not None:
            out["jacobian"] = np.asarray(self.jacobian, dtype=np.float64)
        for name in GESTURE_NAMES:
            row = self.gestures.get(name)
            if not row:
                continue
            out[f"{name}.template"] = np.asarray(row["template"], dtype=np.float64)
            out[f"{name}.weight"] = np.asarray(row["weight"], dtype=np.float64)
            out[f"{name}.bias"] = np.asarray(row["bias"], dtype=np.float64)
            out[f"{name}.alpha"] = np.asarray([row["alpha"]], dtype=np.float64)
        return out

    def _origins(self) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {"birth": np.ones(1, dtype=np.uint8)}
        if self.jacobian is not None:
            out["jacobian"] = np.full(self.jacobian.shape, int(self.meta.get("jacobian_code", 1)), dtype=np.uint8)
        for name in GESTURE_NAMES:
            row = self.gestures.get(name)
            if not row:
                continue
            code = int(row.get("code", 1))
            for key, shape in (
                ("template", (KEYFRAMES, AVATAR_DIM)),
                ("weight", (ACTION_DIM, AVATAR_DIM)),
                ("bias", (ACTION_DIM,)),
                ("alpha", (1,)),
            ):
                out[f"{name}.{key}"] = np.full(shape, code, dtype=np.uint8)
        return out

    def parameter_count(self) -> int:
        return int(sum(value.size for value in self._parameters().values()))

    def mark(self, name: str, label: str, sessions: str, *, extra: dict | None = None) -> int:
        code = self._next_code
        self._next_code += 1
        if code > 255:
            raise RuntimeError("trop d'événements loi 9")
        event = {
            "code": code,
            "name": name,
            "label": label,
            "sessions": sessions,
            "date": datetime.now(timezone.utc).date().isoformat(),
        }
        if extra:
            event.update(extra)
        self.events[code] = event
        self.skills = [row for row in self.skills if row.get("name") != name]
        self.skills.append(event)
        if name in self.gestures:
            self.gestures[name]["code"] = code
            self.gestures[name]["label"] = label
        return code

    def mark_presence(self, label: str, sessions: str) -> int:
        return self.mark("presence", label, sessions)

    def codes(self) -> dict[int, str]:
        labels = {1: "naissance : branche des gestes S43"}
        for code, event in self.events.items():
            labels[int(code)] = str(event["label"])
        return labels

    def validate_origins(self) -> dict[str, Any]:
        params = self._parameters()
        origins = self._origins()
        valid = set(self.codes())
        bad = []
        unlabeled = 0
        counts: dict[str, int] = {}
        for key, value in params.items():
            origin = origins.get(key)
            if origin is None or origin.shape != value.shape:
                bad.append(key)
                continue
            values = sorted({int(v) for v in origin.flatten()})
            if not values or any(v not in valid for v in values):
                bad.append(key)
                continue
            unlabeled += sum(1 for origin_value in values if origin_value == 0)
            for code in values:
                counts[self.codes()[code]] = counts.get(self.codes()[code], 0) + int(origin.size)
        return {
            "ok": not bad and unlabeled == 0 and bool(params),
            "parameters": self.parameter_count(),
            "tensors": len(params),
            "bad": bad,
            "unlabeled": unlabeled,
            "by_label": counts,
            "events": len(self.events),
            "labels": {str(code): label for code, label in self.codes().items()},
        }

    # ------------------------------------------------------------- learning
    def learn(self, name: str, demo: np.ndarray, *, jacobian: np.ndarray, session: str, threshold_note: str = "", source: str = "trajectoire de référence scriptée") -> dict:
        template = _resample(demo)
        weight, bias = build_map(jacobian)
        self.jacobian = np.asarray(jacobian, dtype=np.float64)
        self.gestures[name] = {
            "template": template,
            "weight": weight,
            "bias": bias,
            "alpha": 1.0,
            "learned_at": _now(),
            "demo_frames": int(np.asarray(demo).shape[0]),
            # S45: a real capture keeps its own duration (2.4 s here) instead
            # of the 1.4 s of the scripted reference.
            "duration_s": round(float(np.asarray(demo).shape[0]) / 50.0, 3),
            "template_sha": hashlib.sha256(template.tobytes()).hexdigest()[:16],
            "sessions": session,
            "label": f"geste {GESTURES[name]['label']}, appris par {source}, session {session}",
        }
        code = self.mark(
            name,
            self.gestures[name]["label"],
            session,
            extra={"demo_frames": self.gestures[name]["demo_frames"], "template_sha": self.gestures[name]["template_sha"]},
        )
        self.gestures[name]["code"] = code
        self.meta["jacobian_code"] = 1
        return {k: v for k, v in self.gestures[name].items() if k not in ("template", "weight", "bias")} | {
            "code": code,
            "parameter_count": self.parameter_count(),
            "note": threshold_note,
        }

    def has(self, name: str) -> bool:
        return name in self.gestures

    def template(self, name: str) -> np.ndarray:
        return np.asarray(self.gestures[name]["template"], dtype=np.float64)

    def act(self, name: str, q_avatar: np.ndarray) -> np.ndarray:
        row = self.gestures[name]
        weight = np.asarray(row["weight"], dtype=np.float64)
        bias = np.asarray(row["bias"], dtype=np.float64)
        action = float(row["alpha"]) * (weight @ np.asarray(q_avatar, dtype=np.float64) + bias)
        return np.clip(action, -1.0, 1.0)

    def target_joints(self, name: str, q_avatar: np.ndarray) -> np.ndarray:
        offset = SCHEMA.T @ np.asarray(q_avatar, dtype=np.float64)
        limit = float(ACTION_SCALE_KEEP)
        return STANCE + np.clip(offset, -limit, limit)

    # ------------------------------------------------------------- persist
    def payload(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_NAME,
            "gestures": self.gestures,
            "events": self.events,
            "skills": self.skills,
            "next_code": self._next_code,
            "jacobian": self.jacobian,
            "meta": self.meta,
            "parameters": self._parameters(),
            "origins": self._origins(),
            "parameter_count": self.parameter_count(),
            "hash": self.state_hash(),
            "saved": _now(),
        }

    def state_hash(self) -> str:
        digest = hashlib.sha256()
        for key, value in sorted(self._parameters().items()):
            digest.update(key.encode())
            digest.update(np.ascontiguousarray(value).tobytes())
        return digest.hexdigest()

    def save(self, path: str | Path, meta: dict | None = None) -> str:
        import torch

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if meta:
            self.meta = {**self.meta, **meta}
        payload = self.payload()
        temporary = path.with_suffix(path.suffix + ".tmp")
        torch.save(payload, temporary)
        temporary.replace(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @classmethod
    def load(cls, path: str | Path, *, strict: bool = True) -> "GestureBranch":
        import torch

        blob = torch.load(Path(path), map_location="cpu", weights_only=False)
        if blob.get("schema") != SCHEMA_NAME:
            raise ValueError("ce fichier n'est pas une branche de gestes S43")
        branch = cls()
        branch.gestures = {str(k): dict(v) for k, v in blob.get("gestures", {}).items()}
        for row in branch.gestures.values():
            for key in ("template", "weight", "bias"):
                row[key] = np.asarray(row[key], dtype=np.float64)
            row["alpha"] = float(row["alpha"])
        branch.events = {int(k): dict(v) for k, v in blob.get("events", {}).items()}
        branch.skills = list(blob.get("skills", []))
        branch._next_code = int(blob.get("next_code", 2))
        branch.jacobian = None if blob.get("jacobian") is None else np.asarray(blob["jacobian"], dtype=np.float64)
        branch.meta = dict(blob.get("meta", {}))
        if strict:
            saved = {k: np.asarray(v) for k, v in blob.get("parameters", {}).items()}
            current = branch._parameters()
            if set(saved) != set(current):
                raise ValueError("état incomplet : paramètres manquants ou en trop")
            for key, value in current.items():
                if saved[key].shape != value.shape or not np.allclose(saved[key], value):
                    raise ValueError(f"paramètre {key} non restauré")
                origin_saved = np.asarray(blob["origins"][key], dtype=np.uint8)
                origin_current = branch._origins()[key]
                if origin_saved.shape != origin_current.shape or not np.array_equal(origin_saved, origin_current):
                    raise ValueError(f"origine loi 9 non restaurée pour {key}")
        checked = branch.validate_origins()
        if strict and not checked["ok"]:
            raise ValueError(f"loi 9 invalide au rechargement : {checked['bad'][:4]}")
        return branch


def gesture_report(branch: GestureBranch) -> dict:
    return {
        "library": {name: GESTURES[name]["label"] for name in GESTURE_NAMES},
        "learned": sorted(branch.gestures),
        "judge": JUDGE,
        "law9": branch.validate_origins(),
        "parameters": branch.parameter_count(),
        "hash": branch.state_hash(),
    }
