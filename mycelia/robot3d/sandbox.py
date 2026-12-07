"""Fusion sandbox v2 pour la branche moteur-vision 3D.

The production branch is frozen.  A residual is a 1500-parameter delta on the
walk head, with its own law-9 ledger (code "adaptation motrice 3D").  A fusion
is accepted only with an explicit verdict AND only if it does not lower the
already-held P3/P4 paliers.  A regression is refused even with approved=True.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

from .branch import MotorVisionBranch
from .train import evaluate

RESIDUAL_LABEL = "adaptation motrice 3D, appris en simu, sessions S42-fusion"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class FusedMotorVision:
    def __init__(self, base: MotorVisionBranch, residual: np.ndarray) -> None:
        self.base = base
        self.residual = np.asarray(residual, dtype=np.float64).reshape(-1)
        self.mode = "walk"

    def _split(self):
        weight = self.base.heads["walk"].fc.weight
        count = int(weight.numel())
        return self.residual[:count].reshape(weight.shape), self.residual[count:]

    def act(self, observation, *, mode=None, frame_pair=None, use_vision=None):
        selected = mode or self.mode
        action = self.base.act(observation, mode=selected, frame_pair=frame_pair, use_vision=use_vision)
        if selected == "walk":
            weight, bias = self._split()
            delta = weight @ np.asarray(observation, dtype=np.float64) + bias
            action = np.clip(action + delta, -1.0, 1.0)
        return action

    def flat_parameters(self, mode=None):
        return self.residual

    def set_flat_parameters(self, vector, mode=None):
        self.residual = np.asarray(vector, dtype=np.float64).reshape(-1)

    def parameter_count(self) -> int:
        return int(self.residual.size)


class MotorVisionFusion:
    def __init__(self, base: MotorVisionBranch, *, seed: int = 6200) -> None:
        self.base = base
        self.base_hash = base.state_hash()
        self.base_all_hash = base.all_state_hash()
        weight = base.heads["walk"].fc.weight
        self.n = int(weight.numel() + base.heads["walk"].fc.bias.numel())
        self.residual = np.zeros(self.n, dtype=np.float64)
        # The residual owns its own law-9 ledger.  Constructing a fusion must
        # not mutate the frozen base, not even its event bookkeeping.
        self.base_events = {int(code): dict(event) for code, event in base.events.items()}
        self.base_skills = [dict(row) for row in base.skills]
        self.base_next_code = int(base._next_code)
        self.code = max(self.base_events, default=1) + 1
        self.origins = np.full(self.n, self.code, dtype=np.uint8)
        self.fused = FusedMotorVision(base, self.residual)
        self.status = "ouverte"
        self.journal: list[dict] = []
        self.session_id = f"S42-fusion-{seed}"
        self._measurement: dict | None = None
        self._base_behavior: dict | None = None

    def _base_unchanged(self) -> bool:
        """The base must be frozen in weights *and* in its law-9 metadata."""
        return bool(
            self.base.state_hash() == self.base_hash
            and {int(code): dict(event) for code, event in self.base.events.items()} == self.base_events
            and [dict(row) for row in self.base.skills] == self.base_skills
            and int(self.base._next_code) == self.base_next_code
        )

    # --------------------------------------------------------------- delta
    def set_residual(self, vector, *, origins=None) -> None:
        self.residual = np.asarray(vector, dtype=np.float64).reshape(-1)
        if self.residual.size != self.n:
            raise ValueError(f"résidu de {self.residual.size} valeurs pour {self.n}")
        if origins is not None:
            self.origins = np.asarray(origins, dtype=np.uint8).reshape(-1)
        self.fused.set_flat_parameters(self.residual)
        self._measurement = None

    def corrupt_label(self) -> None:
        self.origins[0] = 0

    # --------------------------------------------------------------- measure
    def measure(self, *, refresh: bool = False) -> dict:
        if self._measurement is not None and not refresh:
            return self._measurement
        seeds_p3 = list(range(43020, 43022))
        seeds_p4 = list(range(43030, 43032))
        if self._base_behavior is None:
            base_p3 = evaluate(self.base, "flat", seeds_p3, mode="walk", task="walk", seconds=30.0, threshold=1.0)
            base_p4 = evaluate(self.base, "flat", seeds_p4, mode="walk", task="walk", seconds=30.0, threshold=2.0)
            self._base_behavior = {"P3": base_p3, "P4": base_p4}
        base_p3 = self._base_behavior["P3"]
        base_p4 = self._base_behavior["P4"]
        fused_p3 = evaluate(self.fused, "flat", seeds_p3, mode="walk", task="walk", seconds=30.0, threshold=1.0)
        fused_p4 = evaluate(self.fused, "flat", seeds_p4, mode="walk", task="walk", seconds=30.0, threshold=2.0)
        spawn = self.base.act(np.zeros(self.base.observation_size), mode="walk")
        fused_spawn = self.fused.act(np.zeros(self.base.observation_size), mode="walk")
        self._measurement = {
            "base": {"P3": base_p3["passed"], "P4": base_p4["passed"], "P3_total": base_p3["total"], "P4_total": base_p4["total"]},
            "fused": {"P3": fused_p3["passed"], "P4": fused_p4["passed"], "P3_total": fused_p3["total"], "P4_total": fused_p4["total"]},
            "regression_sur_les_paliers": bool(fused_p3["passed"] < base_p3["passed"] or fused_p4["passed"] < base_p4["passed"]),
            "action_delta_at_spawn": round(float(np.mean(np.abs(fused_spawn - spawn))), 9),
            "criterion": "la fusion doit changer l'action et ne pas baisser P3/P4 ; mesure sur 2+2 graines (juge de porte, pas le juge officiel à 10+10)",
        }
        return self._measurement

    def preflight(self) -> dict:
        base_ok = self._base_unchanged()
        labels_ok = bool(np.all(self.origins >= 2))
        non_empty = bool(np.any(np.abs(self.residual) > 0))
        return {
            "ok": bool(base_ok and labels_ok and non_empty),
            "base_ok": base_ok,
            "labels_ok": labels_ok,
            "delta_non_vide": non_empty,
            "delta_parameters": int(self.residual.size),
            "label": RESIDUAL_LABEL,
            "code": int(self.code),
        }

    def propose(self) -> dict:
        check = self.preflight()
        behavior = self.measure() if check["delta_non_vide"] else None
        regression = bool(behavior and behavior["regression_sur_les_paliers"])
        acceptable = bool(check["ok"] and not regression and behavior and behavior["action_delta_at_spawn"] > 1e-9)
        proposal = {"session_id": self.session_id, "check": {**check, "acceptable": acceptable}, "behavior": behavior, "delta": {"label": RESIDUAL_LABEL, "parameters": int(self.residual.size)}}
        self.journal.append({"event": "proposition", "at": _now(), "acceptable": acceptable})
        return proposal

    def apply_to(self, target: MotorVisionBranch, *, approved: bool = False) -> dict:
        if not approved:
            self.status = "verdict_requis"
            self.journal.append({"event": "refus", "at": _now(), "reason": "verdict_commanditaire_absent"})
            return {"status": self.status, "applied": 0, "reason": "verdict_commanditaire_absent"}
        check = self.preflight()
        if not check["ok"]:
            self.status = "refusee_automatiquement"
            self.journal.append({"event": "refus", "at": _now(), "check": check})
            return {"status": self.status, "applied": 0, "reason": "etiquette_ou_delta_invalide", "check": check}
        if not self._base_unchanged() or target.state_hash() != self.base_hash:
            self.status = "refusee_automatiquement"
            return {"status": self.status, "applied": 0, "reason": "base_modifiee"}
        behavior = self.measure()
        if behavior["regression_sur_les_paliers"]:
            self.status = "refusee_automatiquement"
            self.journal.append({"event": "refus", "at": _now(), "reason": "regression_sur_les_paliers", "behavior": behavior})
            return {"status": self.status, "applied": 0, "reason": "regression_sur_les_paliers", "behavior": behavior}
        if behavior["action_delta_at_spawn"] <= 1e-9:
            self.status = "refusee_automatiquement"
            return {"status": self.status, "applied": 0, "reason": "delta_sans_effet", "behavior": behavior}
        self.status = "fusionnee"
        record = {
            "event": "fusion", "at": _now(), "status": self.status,
            "applied": int(self.residual.size), "base_unchanged": self._base_unchanged() and target.state_hash() == self.base_hash,
            "label": RESIDUAL_LABEL, "code": int(self.code),
            "fused_hash": hashlib.sha256(self.residual.tobytes()).hexdigest(),
            "behavior": behavior,
        }
        self.journal.append(record)
        return record

    def save_fused(self, path: str | Path, meta: dict | None = None) -> str:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "numenia.s42.motor-vision-fused/1",
            "base": {name: value.detach().cpu() for name, value in self.base.state_dict().items()},
            "base_events": {int(code): event for code, event in self.base.events.items()},
            "base_skills": self.base.skills,
            "residual": torch.as_tensor(self.residual, dtype=torch.float64),
            "origins": torch.as_tensor(self.origins, dtype=torch.uint8),
            "meta": {"base_hash": self.base_hash, "fused_hash": hashlib.sha256(self.residual.tobytes()).hexdigest(), "label": RESIDUAL_LABEL, **(meta or {})},
            "saved": _now(),
        }
        temporary = path.with_suffix(path.suffix + ".tmp")
        torch.save(payload, temporary)
        temporary.replace(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @classmethod
    def load_fused(cls, path: str | Path, *, base: MotorVisionBranch | None = None, strict: bool = True):
        blob = torch.load(Path(path), map_location="cpu", weights_only=False)
        if blob.get("schema") != "numenia.s42.motor-vision-fused/1":
            raise ValueError("ce fichier n'est pas une fusion moteur-vision S42")
        rebuilt = MotorVisionBranch()
        rebuilt.load_state_dict(blob["base"], strict=strict)
        rebuilt.events = {int(code): event for code, event in blob.get("base_events", {}).items()}
        rebuilt._next_code = max(rebuilt.events, default=1) + 1
        rebuilt.skills = list(blob.get("base_skills", []))
        residual = blob["residual"].numpy().astype(np.float64)
        origins = blob["origins"].numpy().astype(np.uint8)
        if not np.all(origins >= 2):
            raise ValueError("origines loi 9 du résidu invalides")
        fused = FusedMotorVision(rebuilt, residual)
        meta = dict(blob.get("meta", {}))
        if meta.get("base_hash") != rebuilt.state_hash():
            raise ValueError("hash de base incompatible avec les tenseurs sauvegardés")
        if meta.get("fused_hash") != hashlib.sha256(residual.tobytes()).hexdigest():
            raise ValueError("hash fusionné incompatible avec le résidu sauvegardé")
        if base is not None and base.state_hash() != rebuilt.state_hash():
            raise ValueError("la base fournie n'est pas celle de la fusion")
        return fused, meta