"""The matter — a small learned network that outputs motor values.

S46-B law: every movement of Numenia starts in the matter.  The matter reads
named observations (body pose, phase clock, operator intent) and writes named
motor inputs ``[moteur, id, valeur]``.  The Rust bridge only transmits and
clamps them; it never composes a gait or a pose.

Two heads ship with this session:

* ``quadrupede`` (Unitree Go2): a phase-clock network with learned amplitudes,
  phases and frequency.  The phase clock is network structure; every motor
  value is a weighted function of it, learned by trial and error.
* ``bras`` (Franka Panda): a learned reach map from a named target position to
  seven joint targets, also learned by trial and error.

No parameter is downloaded.  Each checkpoint carries a law-9 ledger: one
origin byte per parameter, a skill event, and a strict state hash.  Loading
fails if one byte is missing or if the hash does not match.

The text parser is a language channel: it turns a sentence into an intent
(forward, turn, reach…), never into an angle or a sequence.  The angles come
from the weights below.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46b"
POLICY_DIR = LAB / "policy"
SCHEMA = "numenia.s46b.matter/1"
SKILL_CODE = 2
SKILL_LABEL = "compétence apprise en simulation, essais-erreurs S46-B"

# The architecture is fixed; the numbers inside it are learned.  Bounds are
# physical normalisations, not amplitudes: a joint range is a property of the
# body, not a movement.
ARCHITECTURES: dict[str, dict[str, Any]] = {
    "quadrupede": {
        "features": 12,
        "outputs": 12,
        "scale_low": 0.05,
        "scale_high": 0.75,
        "hz_low": 0.7,
        "hz_high": 3.0,
        "feature_names": [
            "sin(phase)", "cos(phase)", "biais", "avant", "virage",
            "avant*sin", "avant*cos", "virage*sin", "virage*cos",
            "assiette-0.9", "hauteur-0.27", "vitesse_lacet",
        ],
    },
    "bras": {
        "features": 14,
        "outputs": 7,
        "scale_low": 0.02,
        "scale_high": 0.6,
        "hz_low": 0.0,
        "hz_high": 0.0,
        "feature_names": [
            "cible_x", "cible_y", "cible_z",
            "erreur_x", "erreur_y", "erreur_z",
            "q1", "q2", "q3", "q4", "q5", "q6", "q7", "biais",
        ],
    },
}

BODY_POLICY = {
    "unitree_go2": "go2_locotion.json",
    "franka_emika_panda": "panda_reach.json",
}


def _sigmoid(value: float) -> float:
    value = float(np.clip(value, -30.0, 30.0))
    return 1.0 / (1.0 + math.exp(-value))


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFD", str(text).lower())
    folded = "".join(char for char in folded if unicodedata.category(char) != "Mn")
    return re.sub(r"\s+", " ", folded).strip()


@dataclass
class Motor:
    index: int
    name: str
    joint: str
    home: float
    low: float
    high: float


def parameter_count(kind: str) -> int:
    architecture = ARCHITECTURES[kind]
    if kind == "quadrupede":
        return architecture["features"] * architecture["outputs"] + architecture["outputs"] * 2 + 1
    return architecture["features"] * architecture["outputs"] + architecture["outputs"] * 2


def split_parameters(kind: str, params: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    architecture = ARCHITECTURES[kind]
    inputs, outputs = architecture["features"], architecture["outputs"]
    expected = parameter_count(kind)
    vector = np.asarray(params, dtype=np.float64).reshape(-1)
    if vector.size != expected:
        raise ValueError(f"{kind}: {vector.size} paramètres au lieu de {expected}")
    offset = 0
    weights = vector[offset:offset + inputs * outputs].reshape(outputs, inputs)
    offset += inputs * outputs
    bias = vector[offset:offset + outputs]
    offset += outputs
    scale_raw = vector[offset:offset + outputs]
    offset += outputs
    clock = float(vector[offset]) if kind == "quadrupede" else 0.0
    return weights, bias, scale_raw, clock


def pack_parameters(kind: str, weights: np.ndarray, bias: np.ndarray,
                    scale_raw: np.ndarray, clock: float = 0.0) -> np.ndarray:
    pieces = [np.asarray(weights, dtype=np.float64).reshape(-1),
              np.asarray(bias, dtype=np.float64).reshape(-1),
              np.asarray(scale_raw, dtype=np.float64).reshape(-1)]
    if kind == "quadrupede":
        pieces.append(np.asarray([float(clock)], dtype=np.float64))
    return np.concatenate(pieces)


def scale_of(kind: str, raw: np.ndarray) -> np.ndarray:
    architecture = ARCHITECTURES[kind]
    low, high = architecture["scale_low"], architecture["scale_high"]
    return low + (high - low) / (1.0 + np.exp(-np.clip(raw, -30.0, 30.0)))


def clock_hz(kind: str, clock: float) -> float:
    architecture = ARCHITECTURES[kind]
    return architecture["hz_low"] + (architecture["hz_high"] - architecture["hz_low"]) * _sigmoid(clock)


def go2_features(obs: dict[str, Any], phase: float, forward: float, turn: float) -> np.ndarray:
    sine, cosine = math.sin(phase), math.cos(phase)
    qvel = np.asarray(obs.get("qvel", []), dtype=np.float64)
    yaw_rate = float(qvel[5]) if qvel.size > 5 else 0.0
    body = obs.get("body") or {}
    height = float(body.get("height", 0.27))
    upright = float(body.get("upright", 1.0))
    return np.asarray([
        sine, cosine, 1.0, forward, turn,
        forward * sine, forward * cosine, turn * sine, turn * cosine,
        upright - 0.9,
        float(np.clip((height - 0.27) / 0.1, -1.0, 1.0)),
        float(np.clip(yaw_rate * 0.25, -1.0, 1.0)),
    ], dtype=np.float64)


def panda_features(target: np.ndarray, tip: np.ndarray, joints: np.ndarray,
                   home: np.ndarray, half_range: np.ndarray) -> np.ndarray:
    target = np.asarray(target, dtype=np.float64).reshape(3)
    tip = np.asarray(tip, dtype=np.float64).reshape(3)
    error = target - tip
    normalized = (np.asarray(joints, dtype=np.float64).reshape(7) - home) / np.maximum(half_range, 1e-6)
    return np.asarray([
        target[0] * 2.0, target[1] * 2.0, target[2] * 2.0,
        float(np.clip(error[0], -0.4, 0.4)) * 4.0,
        float(np.clip(error[1], -0.4, 0.4)) * 4.0,
        float(np.clip(error[2], -0.4, 0.4)) * 4.0,
        *normalized, 1.0,
    ], dtype=np.float64)


def forward(kind: str, params: np.ndarray, features: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    weights, bias, scale_raw, clock = split_parameters(kind, params)
    pre = weights @ np.asarray(features, dtype=np.float64) + bias
    unit = np.tanh(pre)
    offsets = unit * scale_of(kind, scale_raw)
    return offsets, {"pre": pre, "unit": unit, "clock": clock}


class MatterPolicy:
    """A loaded checkpoint plus its phase clock and operator intent."""

    def __init__(self, payload: dict[str, Any], path: Path) -> None:
        if payload.get("schema") != SCHEMA:
            raise ValueError("ce fichier n'est pas une matière S46-B")
        self.path = Path(path)
        self.payload = payload
        self.kind: str = str(payload["kind"])
        if self.kind not in ARCHITECTURES:
            raise ValueError(f"type de matière inconnu : {self.kind}")
        self.name: str = str(payload.get("name") or path.stem)
        self.state_hash: str = str(payload["state_hash"])
        self.params = np.asarray(payload["parameters"], dtype=np.float64).reshape(-1)
        if self.params.size != parameter_count(self.kind):
            raise ValueError("taille de paramètres incohérente")
        self.origins = [int(value) for value in payload["origins"]]
        self.events = {int(code): dict(event) for code, event in payload["law9"]["events"].items()}
        self._check_law9()
        recomputed = parameter_hash(self.kind, self.params, [m["name"] for m in payload["motors"]])
        if recomputed != self.state_hash:
            raise ValueError("hash de matière différent : rechargement strict refusé")
        self.motors = [Motor(int(row["index"]), str(row["name"]), str(row.get("joint", "")),
                             float(row["home"]), float(row["low"]), float(row["high"]))
                       for row in payload["motors"]]
        self.phase = 0.0
        self.steps = 0
        self.intent = "stand"
        self.forward_intent = 0.0
        self.turn_intent = 0.0
        self.target: np.ndarray | None = None
        self.last_provenance: dict[str, Any] | None = None
        self.law9 = self._law9_summary()

    def _check_law9(self) -> None:
        if len(self.origins) != self.params.size:
            raise ValueError("loi 9 : un paramètre sans origine")
        valid = set(self.events)
        if not valid or any(code not in valid for code in self.origins):
            raise ValueError("loi 9 : origine inconnue")
        if any(code <= 0 for code in self.origins):
            raise ValueError("loi 9 : origine non renseignée")

    def _law9_summary(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for code in self.origins:
            label = self.events[code]["label"]
            counts[label] = counts.get(label, 0) + 1
        return {"ok": len(self.origins) == self.params.size, "parameters": self.params.size,
                "origins": len(self.origins), "by_label": counts,
                "events": {str(code): event for code, event in self.events.items()},
                "coverage": 1.0 if self.params.size else 0.0}

    def reset(self) -> None:
        self.phase = 0.0
        self.steps = 0
        self.intent = "stand"
        self.forward_intent = 0.0
        self.turn_intent = 0.0
        self.target = None
        self.last_provenance = None

    def set_intent(self, text: str, target: list[float] | None = None) -> dict[str, Any]:
        """Language → intent.  This never writes a motor value."""
        folded = _fold(text)
        stop = any(word in folded for word in ("arrete", "stop", "immobile", "tiens", "repos", "stand"))
        reach_words = any(word in folded for word in ("salue", "leve", "atteins", "reach"))
        if stop:
            # A stop always wins: it clears the arm target instead of letting
            # the previous reach keep the arm busy.
            self.intent, self.forward_intent, self.turn_intent = "stand", 0.0, 0.0
            self.target = None
        elif self.kind == "bras":
            if target is not None:
                self.target = np.asarray(target, dtype=np.float64).reshape(3)
            if reach_words or self.target is not None:
                if self.target is None:
                    return {"intent": "reach", "error": "cible absente : donne x, y, z dans l'entrée nommée"}
                self.intent, self.forward_intent, self.turn_intent = "reach", 0.0, 0.0
                return {"intent": self.intent, "target": self.target.tolist()}
            return {"intent": self.intent, "understood": False}
        elif any(word in folded for word in ("recule", "arriere", "back")):
            self.intent, self.forward_intent, self.turn_intent = "back", -1.0, 0.0
        elif any(word in folded for word in ("gauche", "left", "tourne", "pivote")):
            self.intent, self.forward_intent, self.turn_intent = "left", 0.0, 1.0
        elif any(word in folded for word in ("droite", "right")):
            self.intent, self.forward_intent, self.turn_intent = "right", 0.0, -1.0
        elif any(word in folded for word in ("avance", "marche", "trotte", "forward", "bouge")):
            self.intent, self.forward_intent, self.turn_intent = "forward", 1.0, 0.0
        elif reach_words:
            self.intent = "reach"
        else:
            return {"intent": self.intent, "understood": False}
        return {"intent": self.intent, "forward": self.forward_intent, "turn": self.turn_intent}

    def _panda_limits(self) -> tuple[np.ndarray, np.ndarray]:
        home = np.asarray([motor.home for motor in self.motors], dtype=np.float64)
        low = np.asarray([motor.low for motor in self.motors], dtype=np.float64)
        high = np.asarray([motor.high for motor in self.motors], dtype=np.float64)
        return home, np.maximum((high - low) / 2.0, 1e-6)

    def act(self, obs: dict[str, Any], *, tip: np.ndarray | None = None, dt: float = 0.04) -> dict[str, Any]:
        """Compute targets from weights.  Returns the named entries and the chain."""
        if self.kind == "quadrupede":
            features = go2_features(obs, self.phase, self.forward_intent, self.turn_intent)
            offsets, inner = forward(self.kind, self.params, features)
            hz = clock_hz(self.kind, inner["clock"])
            self.phase = (self.phase + 2.0 * math.pi * hz * dt) % (2.0 * math.pi)
            entries = []
            target_values = []
            for motor, offset in zip(self.motors, offsets):
                value = float(np.clip(motor.home + float(offset), motor.low, motor.high))
                entries.append({"id": motor.name, "value": value})
                target_values.append(value)
            detail = {"clock_hz": round(hz, 4), "phase": round(self.phase, 5)}
        else:
            if self.target is None:
                return {"ok": False, "error": "aucune cible nommée", "entries": []}
            home, half_range = self._panda_limits()
            joints = np.asarray(obs.get("joint_values", []), dtype=np.float64)[:7]
            if joints.size != 7 or tip is None:
                return {"ok": False, "error": "observation du bras incomplète", "entries": []}
            features = panda_features(self.target, np.asarray(tip, dtype=np.float64), joints, home, half_range)
            offsets, inner = forward(self.kind, self.params, features)
            entries = []
            target_values = []
            for motor, offset in zip(self.motors, offsets):
                value = float(np.clip(motor.home + float(offset), motor.low, motor.high))
                entries.append({"id": motor.name, "value": value})
                target_values.append(value)
            detail = {"target": self.target.tolist(), "tip": np.asarray(tip, dtype=np.float64).tolist()}
        self.steps += 1
        provenance = {
            "policy": self.name,
            "policy_hash": self.state_hash,
            "parameters": int(self.params.size),
            "law9_coverage": 1.0,
            "intent": self.intent,
            "phase": round(self.phase, 6),
            "features": [round(float(value), 6) for value in features],
            "features_hash": hashlib.sha256(np.asarray(features, dtype=np.float64).tobytes()).hexdigest()[:16],
            "named_inputs": entries,
            "targets": [round(value, 6) for value in target_values],
            **detail,
        }
        self.last_provenance = provenance
        return {"ok": True, **provenance}

    def state(self) -> dict[str, Any]:
        return {
            "ok": True,
            "name": self.name,
            "kind": self.kind,
            "policy_hash": self.state_hash,
            "present": True,
            "parameters": int(self.params.size),
            "law9": self.law9,
            "intent": self.intent,
            "phase": round(self.phase, 5),
            "clock_hz": round(clock_hz(self.kind, float(self.params[-1])), 4) if self.kind == "quadrupede" else None,
            "target": self.target.tolist() if self.target is not None else None,
            "last_provenance": self.last_provenance,
        }


class MatterEnsemble:
    """Several learned heads, routed by intent — never by a hardcoded pose.

    Each head owns all of its motor values.  The router only selects which
    learned checkpoint answers a named intent; it writes no angle.  The phase
    clock is carried over so a change of head does not restart the gait.
    """

    def __init__(self, heads: dict[str, MatterPolicy]) -> None:
        if not heads:
            raise ValueError("aucune tête de matière")
        self.heads = heads
        self.order = [key for key in ("debout", "avant", "virage", "arriere") if key in heads]
        self.head_key = self.order[0]
        self.active = heads[self.head_key]
        self.kind = "quadrupede"
        self.name = "go2_ensemble"
        self.state_hash = self.active.state_hash
        self.last_provenance: dict[str, Any] | None = None

    def reset(self) -> None:
        for head in self.heads.values():
            head.reset()
        self.head_key = self.order[0]
        self.active = self.heads[self.head_key]
        self.state_hash = self.active.state_hash
        self.last_provenance = None

    def _route(self, folded: str) -> tuple[str, str]:
        if "droite" in folded or "right" in folded:
            return ("virage" if "virage" in self.heads else "avant", "droite")
        if "gauche" in folded or "left" in folded or "tourne" in folded or "pivote" in folded:
            return ("virage" if "virage" in self.heads else "avant", "gauche")
        if any(word in folded for word in ("recule", "arriere", "back")):
            return ("arriere" if "arriere" in self.heads else "avant", "recule")
        if any(word in folded for word in ("avance", "marche", "trotte", "forward", "bouge")):
            return ("avant" if "avant" in self.heads else self.order[0], "avance")
        return ("debout" if "debout" in self.heads else self.order[0], "tiens-toi")

    def set_intent(self, text: str, target: list[float] | None = None) -> dict[str, Any]:
        folded = _fold(text)
        known = ("tiens", "debout", "repos", "stand", "arrete", "stop", "immobile",
                 "avance", "marche", "trotte", "forward", "bouge",
                 "recule", "arriere", "back", "gauche", "left", "tourne", "pivote",
                 "droite", "right")
        if not any(word in folded for word in known):
            # The router never turns an unknown sentence into a stand: that
            # would silently play a competence the operator did not ask for.
            return {"intent": self.active.intent, "understood": False}
        key, sentence = self._route(folded)
        head = self.heads[key]
        head.phase = self.active.phase
        head.forward_intent = self.active.forward_intent
        head.turn_intent = self.active.turn_intent
        head.set_intent(sentence, target=target)
        self.head_key = key
        self.active = head
        self.state_hash = head.state_hash
        return {"intent": head.intent, "head": key, "forward": head.forward_intent,
                "turn": head.turn_intent}

    def act(self, obs: dict[str, Any], *, tip: np.ndarray | None = None, dt: float = 0.04) -> dict[str, Any]:
        result = self.active.act(obs, tip=tip, dt=dt)
        if result.get("ok"):
            self.last_provenance = result
        return result

    def state(self) -> dict[str, Any]:
        payload = self.active.state()
        payload["name"] = self.name
        payload["active_head"] = self.head_key
        payload["heads"] = {key: head.state_hash for key, head in self.heads.items()}
        payload["ensemble"] = True
        return payload


def parameter_hash(kind: str, params: np.ndarray, motor_names: list[str]) -> str:
    digest = hashlib.sha256()
    digest.update(kind.encode("utf-8"))
    digest.update(np.asarray(params, dtype=np.float64).tobytes())
    digest.update("|".join(motor_names).encode("utf-8"))
    return digest.hexdigest()


def build_payload(kind: str, params: np.ndarray, motors: list[dict[str, Any]], *,
                  name: str, training: dict[str, Any]) -> dict[str, Any]:
    params = np.asarray(params, dtype=np.float64).reshape(-1)
    if params.size != parameter_count(kind):
        raise ValueError("taille de paramètres incohérente")
    names = [str(motor["name"]) for motor in motors]
    state_hash = parameter_hash(kind, params, names)
    origins = [SKILL_CODE] * int(params.size)
    return {
        "schema": SCHEMA,
        "kind": kind,
        "name": name,
        "created": training.get("created"),
        "parameters": [float(value) for value in params],
        "motors": motors,
        "architecture": ARCHITECTURES[kind],
        "origins": origins,
        "law9": {
            "events": {str(SKILL_CODE): {"code": SKILL_CODE, "label": SKILL_LABEL,
                                          "sessions": training.get("sessions", "S46-B"),
                                          "date": training.get("created")}},
            "coverage": 1.0,
        },
        "training": training,
        "state_hash": state_hash,
    }


def save_policy(kind: str, params: np.ndarray, motors: list[dict[str, Any]], *,
                name: str, training: dict[str, Any], path: Path | None = None) -> Path:
    payload = build_payload(kind, params, motors, name=name, training=training)
    target = Path(path) if path else POLICY_DIR / f"{name}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    temporary.replace(target)
    return target


def load_policy(path: str | Path) -> MatterPolicy:
    path = Path(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return MatterPolicy(payload, path)


def policy_for_model(model_path: str | Path) -> MatterPolicy | MatterEnsemble | None:
    target = str(model_path).lower().replace("\\", "/")
    if "unitree_go2" in target:
        heads: dict[str, MatterPolicy] = {}
        for key, filename in (("debout", "go2_debout.json"), ("avant", "go2_avant.json"),
                              ("virage", "go2_virage.json"), ("arriere", "go2_arriere.json")):
            path = POLICY_DIR / filename
            if path.exists():
                heads[key] = load_policy(path)
        if not heads:
            legacy = POLICY_DIR / "go2_locotion.json"
            return load_policy(legacy) if legacy.exists() else None
        if len(heads) == 1:
            return next(iter(heads.values()))
        return MatterEnsemble(heads)
    for needle, filename in BODY_POLICY.items():
        if needle in target:
            path = POLICY_DIR / filename
            if path.exists():
                return load_policy(path)
    return None


def checkpoint_state(path: str | Path) -> dict[str, Any] | None:
    path = Path(path)
    if not path.exists():
        return None
    policy = load_policy(path)
    return policy.state()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        for filename in BODY_POLICY.values():
            path = POLICY_DIR / filename
            print(filename, "present" if path.exists() else "absent")
    else:
        print(json.dumps(load_policy(sys.argv[1]).state(), ensure_ascii=False, indent=1))
