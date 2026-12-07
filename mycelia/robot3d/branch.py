"""La branche moteur-vision S42 — à côté du cerveau S40, jamais dedans.

Two encoders and two heads, all local and trainable:

* a proprioceptive head per skill (stand, walk, step, push), a linear map from
  the 74 measured sensors to twenty joint targets;
* a 2-frame 48x48 grayscale CNN (vision encoder) and a small reaction head that
  adds a visuomotor offset when a moving object is seen;
* a fixed CPG primitive (phase -> joint offsets) that gives the walk its
  rhythm.  The CPG is scripted, not learned; the linear head on top is what
  ARS trains, and the verdict says so.

Law 9 lives here, in its own S42 ledger.  Every parameter owns a uint8 origin
buffer saved in the same state dict, so ``load_state_dict(strict=True)`` cannot
restore the weights without their origins.  Code 1 is birth; codes 2+ are the
skills, each with the sessions that produced it.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import torch
import torch.nn as nn

SCHEMA = "numenia.s42.motor-vision/1"
MODES = ("stand", "walk", "step", "push")
FEATURES = 32
VISION_SIZE = 48

BIRTH_LABELS = {1: "naissance : branche moteur-vision S42"}

# (hip, knee, ankle, lean, hz).  The walk prior is the scripted CPG measured in
# the S42 prototype: 2.95 m in 30 s on flat ground, no fall.  It is a motor
# primitive, not a learned policy; the head beside it is trained.
CPG_PRESETS: dict[str, tuple[float, float, float, float, float]] = {
    "stand": (0.0, 0.0, 0.0, 0.0, 1.2),
    "walk": (0.70, 1.00, 0.40, 0.20, 1.2),
    "step": (0.70, 1.05, 0.40, 0.20, 1.2),
    "push": (0.80, 1.00, 0.40, 0.30, 1.2),
}

PHASE_SIN_INDEX = 1 + 3 + 3 + 3 + 20 + 20 + 2
PHASE_COS_INDEX = PHASE_SIN_INDEX + 1


def cpg_action(observation: np.ndarray, mode: str, presets=None) -> np.ndarray:
    """The scripted central pattern generator, read from the phase clock."""
    table = presets if presets is not None else CPG_PRESETS
    hip, knee, ankle, lean, _hz = table.get(mode, table["stand"])
    action = np.zeros(20, dtype=np.float64)
    if hip == 0.0 and knee == 0.0:
        return action
    phase = math.atan2(float(observation[PHASE_SIN_INDEX]), float(observation[PHASE_COS_INDEX]))
    index = {
        "waist_pitch": 0, "hip_pitch_l": 12, "knee_pitch_l": 13, "ankle_pitch_l": 14,
        "hip_pitch_r": 17, "knee_pitch_r": 18, "ankle_pitch_r": 19,
        "shoulder_pitch_l": 4, "shoulder_pitch_r": 7,
    }
    for side, offset in (("l", 0.0), ("r", math.pi)):
        p = phase + offset
        action[index[f"hip_pitch_{side}"]] = -hip * math.sin(p)
        action[index[f"knee_pitch_{side}"]] = knee * max(0.0, math.sin(p + 0.7))
        action[index[f"ankle_pitch_{side}"]] = -ankle * math.sin(p)
        action[index[f"shoulder_pitch_{side}"]] = hip * 0.8 * math.sin(p)
    action[index["waist_pitch"]] = lean
    return action


class VisionEncoder(nn.Module):
    """A tiny CNN: two grayscale frames in, 32 features and 3 classes out.

    The first channel is the absolute difference of the pair, the second the
    current frame.  This explicit motion cue is part of the encoder (no extra
    parameters, no pretrained weights): an empty/static pair has a zero
    difference, a moving ball does not.
    """

    def __init__(self, features: int = FEATURES) -> None:
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(2, 8, 5, stride=2, padding=2), nn.ReLU(),
            nn.Conv2d(8, 16, 3, stride=2, padding=1), nn.ReLU(),
            nn.Conv2d(16, 16, 3, stride=2, padding=1), nn.ReLU(),
            nn.Flatten(),
            nn.Linear(16 * 6 * 6, features), nn.ReLU(),
        )
        self.classifier = nn.Linear(features, 3)

    @staticmethod
    def motion_pair(frames: torch.Tensor) -> torch.Tensor:
        if frames.ndim != 4 or frames.shape[1] != 2:
            return frames
        difference = (frames[:, 1:2] - frames[:, 0:1]).abs()
        return torch.cat([difference, frames[:, 1:2]], dim=1)

    def features(self, frames: torch.Tensor) -> torch.Tensor:
        return self.conv(self.motion_pair(frames))

    def forward(self, frames: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(frames))


class MotorHead(nn.Module):
    def __init__(self, observation_size: int = 74, action_size: int = 20) -> None:
        super().__init__()
        self.fc = nn.Linear(observation_size, action_size)
        nn.init.zeros_(self.fc.weight)
        nn.init.zeros_(self.fc.bias)

    def forward(self, observation: torch.Tensor) -> torch.Tensor:
        return self.fc(observation)


class MotorVisionBranch(nn.Module):
    def __init__(
        self,
        observation_size: int = 74,
        action_size: int = 20,
        features: int = FEATURES,
        seed: int = 4200,
        modes: Iterable[str] = MODES,
    ) -> None:
        super().__init__()
        self.observation_size = int(observation_size)
        self.action_size = int(action_size)
        self.features = int(features)
        self.modes = tuple(modes)
        torch.manual_seed(int(seed))
        self.heads = nn.ModuleDict({mode: MotorHead(self.observation_size, self.action_size) for mode in self.modes})
        self.vision = VisionEncoder(self.features)
        self.reaction = nn.Linear(self.features, self.action_size)
        nn.init.zeros_(self.reaction.weight)
        nn.init.zeros_(self.reaction.bias)
        self.mode = "stand"
        self.use_vision = False
        self.events: dict[int, dict[str, Any]] = {}
        self._next_code = 2
        self.skills: list[dict[str, Any]] = []
        self.meta: dict[str, Any] = {}
        self.cpg = dict(CPG_PRESETS)
        self.install_origins()
        self.mark_birth()

    # --------------------------------------------------------------- law 9
    def install_origins(self) -> None:
        for name, parameter in self.named_parameters():
            module_name, local = name.rsplit(".", 1)
            module = self.get_submodule(module_name)
            buffer_name = f"_origin_{local}"
            existing = module._buffers.get(buffer_name)
            if existing is None or existing.shape != parameter.shape:
                module.register_buffer(buffer_name, torch.zeros(parameter.shape, dtype=torch.uint8), persistent=True)

    def _buffer(self, name: str) -> torch.Tensor:
        module_name, local = name.rsplit(".", 1)
        return getattr(self.get_submodule(module_name), f"_origin_{local}")

    def parameter_names(self) -> list[str]:
        return [name for name, _ in self.named_parameters()]

    def mark_birth(self) -> int:
        for name in self.parameter_names():
            self._buffer(name).fill_(1)
        return len(self.parameter_names())

    def mark_skill(self, name: str, label: str, sessions: str, names: Iterable[str] | None = None, extra: dict | None = None) -> int:
        code = self._next_code
        self._next_code += 1
        if code > 255:
            raise RuntimeError("trop d'événements loi 9 pour un buffer uint8")
        event = {
            "code": code,
            "label": label,
            "skill": name,
            "sessions": sessions,
            "date": datetime.now(timezone.utc).date().isoformat(),
        }
        if extra:
            event.update(extra)
        self.events[code] = event
        selected = list(names) if names is not None else self.parameter_names()
        for param in selected:
            self._buffer(param).fill_(code)
        self.skills = [row for row in self.skills if row.get("name") != name]
        self.skills.append(event)
        return code

    @property
    def codes(self) -> dict[int, str]:
        labels = dict(BIRTH_LABELS)
        for code, event in self.events.items():
            labels[int(code)] = event["label"]
        return labels

    def validate_origins(self) -> dict[str, Any]:
        names = set(self.parameter_names())
        covered: set[str] = set()
        bad: list[str] = []
        valid = set(self.codes)
        counts: dict[str, int] = {}
        unlabeled = 0
        for name, parameter in self.named_parameters():
            covered.add(name)
            tensor = self._buffer(name)
            if tensor.shape != parameter.shape:
                bad.append(name)
                continue
            values = sorted({int(v) for v in tensor.detach().cpu().flatten().tolist()})
            if not values or any(value not in valid for value in values):
                bad.append(name)
                continue
            unlabeled += sum(1 for value in values if value == 0)
            for value in values:
                counts[self.codes[value]] = counts.get(self.codes[value], 0) + int(tensor.numel())
        return {
            "ok": covered == names and not bad and unlabeled == 0,
            "parameters": len(names),
            "bad": bad,
            "unlabeled_values": unlabeled,
            "by_label": counts,
            "events": len(self.events),
            "labels": {str(code): label for code, label in self.codes.items()},
        }

    # --------------------------------------------------------------- compute
    def vision_features(self, frame_pair) -> np.ndarray:
        frames = torch.as_tensor(frame_pair, dtype=torch.float32)
        if frames.ndim == 3:
            frames = frames.unsqueeze(0)
        if frames.shape[-2:] != (VISION_SIZE, VISION_SIZE) or frames.shape[1] != 2:
            raise ValueError(f"paire d'images de forme {tuple(frames.shape)} au lieu de (2, {VISION_SIZE}, {VISION_SIZE})")
        frames = frames / 255.0
        with torch.no_grad():
            return self.vision.features(frames).reshape(-1).cpu().numpy()

    def classify(self, frame_pair) -> np.ndarray:
        frames = torch.as_tensor(frame_pair, dtype=torch.float32)
        if frames.ndim == 3:
            frames = frames.unsqueeze(0)
        frames = frames / 255.0
        with torch.no_grad():
            logits = self.vision(frames)
            return torch.softmax(logits, dim=1).reshape(-1).cpu().numpy()

    def act(self, observation, *, mode: str | None = None, frame_pair=None, use_vision: bool | None = None) -> np.ndarray:
        selected = mode or self.mode
        if selected not in self.heads:
            raise ValueError(f"mode inconnu : {selected}")
        obs = np.asarray(observation, dtype=np.float64).reshape(-1)
        with torch.no_grad():
            head = self.heads[selected](torch.as_tensor(obs, dtype=torch.float32)).cpu().numpy()
        action = cpg_action(obs, selected, self.cpg) + head
        wants_vision = self.use_vision if use_vision is None else bool(use_vision)
        if wants_vision and frame_pair is not None:
            features = self.vision_features(frame_pair)
            with torch.no_grad():
                reaction = self.reaction(torch.as_tensor(features, dtype=torch.float32)).cpu().numpy()
            action = action + 0.6 * reaction
        return np.clip(action, -1.0, 1.0)

    def parameter_count(self) -> int:
        return sum(int(p.numel()) for p in self.parameters())

    def flat_parameters(self, mode: str | None = None) -> np.ndarray:
        selected = mode or self.mode
        pieces = [parameter.detach().cpu().numpy().reshape(-1) for parameter in self.heads[selected].parameters()]
        return np.concatenate(pieces).astype(np.float64) if pieces else np.zeros(0)

    def set_flat_parameters(self, vector, mode: str | None = None) -> None:
        selected = mode or self.mode
        values = np.asarray(vector, dtype=np.float64).reshape(-1)
        offset = 0
        with torch.no_grad():
            for parameter in self.heads[selected].parameters():
                count = parameter.numel()
                block = torch.as_tensor(values[offset : offset + count], dtype=parameter.dtype).reshape(parameter.shape)
                parameter.copy_(block)
                offset += count
        if offset != values.size:
            raise ValueError(f"vecteur de {values.size} valeurs pour {offset} paramètres")

    # --------------------------------------------------------------- matter
    def state_hash(self) -> str:
        digest = hashlib.sha256()
        for name, parameter in sorted(self.state_dict().items()):
            if "_origin_" in name:
                continue
            digest.update(name.encode("utf-8"))
            digest.update(parameter.detach().cpu().contiguous().numpy().tobytes())
        return digest.hexdigest()

    def all_state_hash(self) -> str:
        digest = hashlib.sha256()
        for name, value in sorted(self.state_dict().items()):
            digest.update(name.encode("utf-8"))
            digest.update(value.detach().cpu().contiguous().numpy().tobytes())
        return digest.hexdigest()

    # --------------------------------------------------------------- persist
    def save(self, path: str | Path, meta: dict | None = None) -> str:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": SCHEMA,
            "config": {
                "observation_size": self.observation_size,
                "action_size": self.action_size,
                "features": self.features,
                "modes": list(self.modes),
                "cpg": self.cpg,
                "mode": self.mode,
            },
            "state_dict": {name: value.detach().cpu() for name, value in self.state_dict().items()},
            "events": {int(code): event for code, event in self.events.items()},
            "skills": self.skills,
            "meta": {**self.meta, **(meta or {})},
            "parameter_count": self.parameter_count(),
            "state_hash": self.state_hash(),
            "all_state_hash": self.all_state_hash(),
            "saved": datetime.now(timezone.utc).isoformat(),
        }
        temporary = path.with_suffix(path.suffix + ".tmp")
        torch.save(payload, temporary)
        temporary.replace(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @classmethod
    def load(cls, path: str | Path, *, strict: bool = True) -> "MotorVisionBranch":
        blob = torch.load(Path(path), map_location="cpu", weights_only=False)
        if blob.get("schema") != SCHEMA:
            raise ValueError("ce fichier n'est pas une branche moteur-vision S42")
        config = blob["config"]
        branch = cls(
            observation_size=int(config["observation_size"]),
            action_size=int(config["action_size"]),
            features=int(config["features"]),
            modes=tuple(config["modes"]),
        )
        branch.load_state_dict(blob["state_dict"], strict=strict)
        branch.install_origins()
        branch.events = {int(code): event for code, event in blob.get("events", {}).items()}
        branch._next_code = max(branch.events, default=1) + 1
        branch.skills = list(blob.get("skills", []))
        branch.meta = dict(blob.get("meta", {}))
        branch.cpg = dict(config.get("cpg", CPG_PRESETS))
        branch.mode = str(config.get("mode", "stand"))
        branch.loaded_hashes = {
            "state_hash": blob.get("state_hash"),
            "all_state_hash": blob.get("all_state_hash"),
        }
        origins = branch.validate_origins()
        if not origins["ok"]:
            raise ValueError(f"origines loi 9 invalides au rechargement : {origins['bad'][:4]}")
        return branch