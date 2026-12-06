"""La branche motrice S41 — une extension du corps, à côté de l'identité.

The language body (S40) is never modified by this module.  The motor branch is
a separate, small network: 32 sensors in, six joint torques out.  It is born in
S41 and carries that birth in its own law-9 ledger, exactly as every text
parameter carries its origin:

    code 0  naissance : initialisation locale (branche motrice)
    code 1  naissance : branche motrice S41
    code 2+ compétence apprise en simulation, with its session range

The text body reserves codes 3+ for conversation events; the motor ledger has
its own code space so a motor skill can never be mistaken for a conversation.
Every parameter owns a persistent uint8 buffer beside it, saved by the same
``state_dict``.  ``load_state_dict(strict=True)`` therefore cannot restore the
weights without the origins.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import torch
import torch.nn as nn

MOTOR_BIRTH_LABELS: dict[int, str] = {
    0: "naissance : initialisation locale (branche motrice)",
    1: "naissance : branche motrice S41",
}
FIRST_SKILL_CODE = 2
SCHEMA = "numenia.s41.motor/1"


class MotorBranch(nn.Module):
    def __init__(self, observation_size: int = 32, action_size: int = 6, hidden: int = 64, seed: int = 4100) -> None:
        super().__init__()
        self.observation_size = int(observation_size)
        self.action_size = int(action_size)
        self.hidden = int(hidden)
        torch.manual_seed(int(seed))
        if self.hidden > 0:
            self.fc1 = nn.Linear(self.observation_size, self.hidden)
            self.fc2 = nn.Linear(self.hidden, self.hidden)
            self.fc3 = nn.Linear(self.hidden, self.action_size)
        else:
            # Linear policy: a weighted sum of sensors and of the phase clock,
            # i.e. a trainable central pattern generator.  ARS's published
            # locomotion results use exactly this regime.
            self.fc1 = None
            self.fc2 = None
            self.fc3 = nn.Linear(self.observation_size, self.action_size)
        # Small but non-zero torques: the body must learn to stand, not
        # inherit it, yet the first ARS directions need something to perturb.
        nn.init.zeros_(self.fc3.bias)
        nn.init.normal_(self.fc3.weight, std=0.10)
        self.events: dict[int, dict[str, Any]] = {}
        self._next_code = FIRST_SKILL_CODE
        self.skills: list[dict[str, Any]] = []
        self.meta: dict[str, Any] = {}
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

    def mark_skill(self, name: str, sessions: str, names: Iterable[str] | None = None, extra: dict | None = None) -> int:
        code = self._next_code
        self._next_code += 1
        if code > 255:
            raise RuntimeError("trop d'événements loi 9 pour un buffer uint8")
        label = f"{name}, appris en simu, sessions {sessions}"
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
        return code

    @property
    def codes(self) -> dict[int, str]:
        labels = dict(MOTOR_BIRTH_LABELS)
        for code, event in self.events.items():
            labels[int(code)] = event["label"]
        return labels

    def validate_origins(self) -> dict[str, Any]:
        names = set(self.parameter_names())
        covered = set()
        bad: list[str] = []
        valid = set(self.codes)
        counts: dict[str, int] = {}
        for name, parameter in self.named_parameters():
            covered.add(name)
            tensor = self._buffer(name)
            if tensor.shape != parameter.shape:
                bad.append(name)
                continue
            values = sorted({int(v) for v in tensor.detach().cpu().flatten().tolist()})
            if not values or any(value not in valid for value in values):
                bad.append(name)
            for value in values:
                counts[self.codes[value]] = counts.get(self.codes[value], 0) + int(tensor.numel())
        return {
            "ok": covered == names and not bad,
            "parameters": len(names),
            "bad": bad,
            "missing": sorted(names - covered),
            "by_label": counts,
            "events": len(self.events),
            "labels": {str(code): label for code, label in self.codes.items()},
        }

    # --------------------------------------------------------------- compute
    def forward(self, observation: torch.Tensor) -> torch.Tensor:
        if self.fc1 is not None:
            x = torch.tanh(self.fc1(observation))
            x = torch.tanh(self.fc2(x))
        else:
            x = observation
        return torch.tanh(self.fc3(x))

    @torch.no_grad()
    def act(self, observation) -> "torch.Tensor":
        obs = torch.as_tensor(observation, dtype=torch.float32).reshape(1, -1)
        return self.forward(obs).reshape(-1)

    def flat_parameters(self):
        import numpy as np

        pieces = [parameter.detach().cpu().numpy().reshape(-1) for parameter in self.parameters()]
        return np.concatenate(pieces).astype(np.float64) if pieces else np.zeros(0)

    def set_flat_parameters(self, vector) -> None:
        import numpy as np

        vector = np.asarray(vector, dtype=np.float64).reshape(-1)
        offset = 0
        with torch.no_grad():
            for parameter in self.parameters():
                count = parameter.numel()
                block = torch.as_tensor(vector[offset : offset + count], dtype=parameter.dtype).reshape(parameter.shape)
                parameter.copy_(block)
                offset += count
        if offset != vector.size:
            raise ValueError(f"vecteur de {vector.size} valeurs pour {offset} paramètres")

    def parameter_count(self) -> int:
        return sum(int(p.numel()) for p in self.parameters())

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

    def origin_summary(self) -> dict[str, Any]:
        return self.validate_origins()

    # --------------------------------------------------------------- persist
    def save(self, path: str | Path, meta: dict | None = None) -> str:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": SCHEMA,
            "config": {
                "observation_size": self.observation_size,
                "action_size": self.action_size,
                "hidden": self.hidden,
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
    def load(cls, path: str | Path, *, strict: bool = True) -> "MotorBranch":
        blob = torch.load(Path(path), map_location="cpu", weights_only=False)
        if blob.get("schema") != SCHEMA:
            raise ValueError("ce fichier n'est pas une branche motrice S41")
        config = blob["config"]
        branch = cls(
            observation_size=int(config["observation_size"]),
            action_size=int(config["action_size"]),
            hidden=int(config["hidden"]),
        )
        branch.load_state_dict(blob["state_dict"], strict=strict)
        branch.install_origins()
        branch.events = {int(code): event for code, event in blob.get("events", {}).items()}
        branch._next_code = max(branch.events, default=FIRST_SKILL_CODE - 1) + 1
        branch.skills = list(blob.get("skills", []))
        branch.meta = dict(blob.get("meta", {}))
        branch.loaded_hashes = {
            "state_hash": blob.get("state_hash"),
            "all_state_hash": blob.get("all_state_hash"),
        }
        return branch


def save_skill(path: str | Path, skill: dict[str, Any]) -> None:
    """Persist a skill record as a one-line JSONL event, never an aggregate."""
    import json

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    # One record per skill name: a rerun replaces its own record instead of
    # accumulating duplicate competences.
    rows = [row for row in rows if str(row.get("name")) != str(skill.get("name"))]
    rows.append(skill)
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
