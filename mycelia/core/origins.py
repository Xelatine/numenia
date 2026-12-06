"""Loi 9 native — chaque paramètre porte son origine dans la matière.

The label is not a sidecar that describes the model later.  For every
``nn.Parameter`` the owning module owns a persistent ``uint8`` buffer of the
same shape, registered beside the parameter in the module's ``state_dict``.  A
checkpoint therefore cannot lose the origins without losing the weights: both
are saved and loaded by the same strict call.

Codes 0-2 are foundation origins (initial, identity, general).  Codes 3+ are
conversation events and are resolved by ``events`` into a human label such as
``appris en conversation du 2026-12-06, sujet : ...``.  A conversation adapter
is a real delta of labelled weights, never a silent global update.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Mapping

import torch
import torch.nn as nn

FOUNDATION_LABELS: dict[int, str] = {
    0: "naissance : initialisation locale",
    1: "naissance : entraînement d'identité",
    2: "naissance : entraînement général",
}
FIRST_CONVERSATION_CODE = 3


@dataclass
class OriginLedger:
    model: nn.Module
    events: dict[int, dict] = field(default_factory=dict)
    _buffers: dict[str, tuple[nn.Module, str]] = field(default_factory=dict, init=False)
    _next_code: int = FIRST_CONVERSATION_CODE

    def __post_init__(self) -> None:
        self.install()

    def install(self) -> None:
        """Attach one persistent origin buffer to every parameter."""
        self._buffers.clear()
        for name, param in self.model.named_parameters():
            if "." not in name:
                continue
            module_name, local_name = name.rsplit(".", 1)
            module = self.model.get_submodule(module_name)
            buffer_name = f"_origin_{local_name}"
            existing = module._buffers.get(buffer_name)
            if existing is None or existing.shape != param.shape:
                module.register_buffer(
                    buffer_name,
                    torch.zeros(param.shape, dtype=torch.uint8),
                    persistent=True,
                )
            # Never wipe a label that already exists: attaching a conversation
            # adapter must preserve the foundation provenance of the base.
            self._buffers[name] = (module, buffer_name)

    @property
    def codes(self) -> Mapping[int, str]:
        labels = dict(FOUNDATION_LABELS)
        for code, event in self.events.items():
            labels[code] = event["label"]
        return labels

    def buffer_for(self, name: str) -> torch.Tensor:
        module, buffer_name = self._buffers[name]
        return getattr(module, buffer_name)

    def parameter_names(self) -> list[str]:
        return list(self._buffers)

    def validate(self) -> dict:
        missing = [name for name, _ in self.model.named_parameters() if name not in self._buffers]
        bad: list[str] = []
        valid = set(self.codes)
        for name in self._buffers:
            tensor = self.buffer_for(name)
            if tensor.numel() == 0:
                bad.append(name)
                continue
            allowed = torch.tensor(sorted(valid), dtype=torch.uint8, device=tensor.device)
            if not bool(torch.isin(tensor, allowed).all()):
                bad.append(name)
        return {"ok": not missing and not bad, "missing": missing, "bad_codes": bad, "parameters": len(self._buffers)}

    def mark_foundation(self, code: int, names: Iterable[str] | None = None) -> int:
        if code not in FOUNDATION_LABELS:
            raise ValueError(f"unknown foundation code {code}")
        selected = list(names) if names is not None else self.parameter_names()
        for name in selected:
            if name in self._buffers:
                self.buffer_for(name).fill_(code)
        return len(selected)

    def mark_conversation(
        self,
        subject: str,
        names: Iterable[str] | None = None,
        date: str | None = None,
    ) -> int:
        code = self._next_code
        self._next_code += 1
        date = date or datetime.now(timezone.utc).date().isoformat()
        label = f"appris en conversation du {date}, sujet : {subject.strip()[:80]}"
        self.events[code] = {"code": code, "label": label, "subject": subject, "date": date}
        selected = list(names) if names is not None else self.parameter_names()
        for name in selected:
            if name in self._buffers:
                self.buffer_for(name).fill_(code)
        return code

    def summary(self) -> dict:
        labels = self.codes
        counts: dict[str, int] = {}
        total = 0
        for name in self._buffers:
            tensor = self.buffer_for(name).detach().cpu()
            total += tensor.numel()
            for code in torch.unique(tensor).tolist():
                key = labels.get(int(code), f"code {code}")
                counts[key] = counts.get(key, 0) + int((tensor == int(code)).sum().item())
        return {
            "total": total,
            "parameters": len(self._buffers),
            "by_label": counts,
            "events": {str(key): value for key, value in self.events.items()},
        }

    def origin_of(self, name: str) -> dict:
        tensor = self.buffer_for(name).detach().cpu()
        labels = self.codes
        values = sorted({labels.get(int(v), f"code {v}") for v in torch.unique(tensor).tolist()})
        return {"parameter": name, "shape": list(tensor.shape), "origins": values}

    def hash(self) -> str:
        digest = hashlib.sha256()
        for name in sorted(self._buffers):
            digest.update(name.encode("utf-8"))
            digest.update(self.buffer_for(name).detach().cpu().numpy().tobytes())
        return digest.hexdigest()

    def state(self) -> dict:
        return {
            "events": {str(key): value for key, value in self.events.items()},
            "hash": self.hash(),
            "summary": self.summary(),
        }

    def load_events(self, events: Mapping[str, dict]) -> None:
        self.events = {int(key): dict(value) for key, value in (events or {}).items()}
        if self.events:
            self._next_code = max(self.events) + 1

    def export_manifest(self) -> dict:
        return {
            "schema": "numenia.s39.origins/1",
            "native": True,
            "storage": "persistent buffer per parameter; saved in the same state_dict",
            "foundation": FOUNDATION_LABELS,
            "events": {str(key): value for key, value in self.events.items()},
            "count": self.validate(),
            "digest": self.hash(),
        }


def save_ledger(path: str, ledger: OriginLedger) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(ledger.export_manifest(), handle, indent=2, ensure_ascii=False)


def load_ledger(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
