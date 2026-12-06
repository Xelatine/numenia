"""Fusion sandbox motrice — la même discipline que la fusion de texte S40.

A motor skill learned in a session is a real delta: the sandbox trains a small
residual *on top of* the production gait, with the base frozen.  The fusion is
additive, so the production branch's matter hash cannot move; only the residual
is new matter, labelled by law 9 ("adaptation motrice, appris en simu, sessions
...").  ``apply_to`` refuses unless the caller passes ``approved=True``, which
only a commanditaire verdict provides.

The base policy is never edited by this module.  A refused fusion leaves it
byte-identical.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import torch

from .ars import ARSConfig, RunLog, train_ars, train_seeds
from .body import BipedBody
from .policy import MotorBranch


class MotorFusionRefused(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class FusedMotor:
    """base + residual, clipped like a real actuator command."""

    def __init__(self, base: MotorBranch, residual: MotorBranch) -> None:
        self.base = base
        self.residual = residual

    def act(self, observation):
        return torch.clamp(self.base.act(observation) + self.residual.act(observation), -1.0, 1.0)

    def flat_parameters(self):
        return self.residual.flat_parameters()

    def set_flat_parameters(self, vector) -> None:
        self.residual.set_flat_parameters(vector)

    def parameter_count(self) -> int:
        return self.residual.parameter_count()

    def state_hash(self) -> str:
        digest = hashlib.sha256()
        digest.update(self.base.state_hash().encode("ascii"))
        digest.update(self.residual.state_hash().encode("ascii"))
        return digest.hexdigest()


@dataclass
class MotorDelta:
    base_hash: str
    subject: str
    date: str
    label: str
    sessions: str
    episodes: int
    state: dict[str, torch.Tensor]
    origins: dict[str, list[int]]
    training: dict[str, Any] = field(default_factory=dict)

    @property
    def parameter_count(self) -> int:
        return sum(int(tensor.numel()) for name, tensor in self.state.items() if "_origin_" not in name)

    @property
    def non_empty(self) -> bool:
        return any(float(tensor.abs().sum()) > 0 for name, tensor in self.state.items() if "_origin_" not in name)


class MotorSandbox:
    def __init__(self, production: MotorBranch, *, subject: str = "commanditaire", seed: int = 5300) -> None:
        self.production = production
        self.subject = subject
        self.base_hash = production.state_hash()
        self.base_all_hash = production.all_state_hash()
        self.residual = MotorBranch(
            observation_size=production.observation_size,
            action_size=production.action_size,
            hidden=production.hidden,
            seed=seed,
        )
        # A fresh residual is exactly zero: attached, the gait is unchanged.
        with torch.no_grad():
            for parameter in self.residual.parameters():
                parameter.zero_()
        self.residual.mark_birth()
        self.fused = FusedMotor(production, self.residual)
        self.delta: MotorDelta | None = None
        self._behavior: dict | None = None
        self.status = "ouverte"
        self.journal: list[dict] = []
        self.session_id = f"S41-{seed}-{int(time.time()) % 100000:05d}"

    def learn(
        self,
        terrain: str = "slope",
        *,
        episodes: int = 24,
        seconds: float = 60.0,
        seed: int = 5300,
        journal_path: str | Path | None = None,
    ) -> dict:
        config = ARSConfig(
            directions=6,
            top=3,
            step_size=0.010,
            noise=0.020,
            max_episodes=episodes,
            max_seconds=seconds,
            seed=seed,
            base_seed=53000,
            label=terrain,
            select_best=False,
        )
        result = train_ars(
            self.fused,
            lambda episode_seed: BipedBody(terrain, seed=episode_seed, max_seconds=4.0),
            seeds=train_seeds(episodes, 53000),
            config=config,
            journal=RunLog(Path(journal_path) if journal_path else None),
        )
        # Seeds 53000 .. 53000 + episodes - 1: the span names the episodes
        # actually trained, the same rule as the flat walk.
        span = f"53000-{53000 + result['episodes'] - 1}"
        code = self.residual.mark_skill("adaptation motrice", span)
        self.delta = MotorDelta(
            base_hash=self.base_hash,
            subject=self.subject,
            date=datetime.now(timezone.utc).date().isoformat(),
            label=self.residual.codes[code],
            sessions=span,
            episodes=result["episodes"],
            state={name: value.detach().clone() for name, value in self.residual.state_dict().items()},
            origins={
                name: sorted({int(value) for value in self.residual._buffer(name).flatten().tolist()})
                for name in self.residual.parameter_names()
            },
            training=result,
        )
        self._behavior = None
        self.status = "delta_prêt"
        self.journal.append({"event": "delta", "at": _now(), "episodes": result["episodes"], "terrain": terrain})
        return result

    def preflight(self) -> dict:
        if self.delta is None:
            return {"ok": False, "reason": "delta_absent"}
        bad_labels = {
            name: codes
            for name, codes in self.delta.origins.items()
            if not codes or any(code < 2 for code in codes)
        }
        base_ok = self.production.state_hash() == self.base_hash
        ok = bool(self.delta.non_empty and not bad_labels and base_ok)
        return {
            "ok": ok,
            "delta_non_vide": self.delta.non_empty,
            "delta_parameters": self.delta.parameter_count,
            "bad_labels": bad_labels,
            "base_hash": self.base_hash,
            "base_hash_now": self.production.state_hash(),
            "base_ok": base_ok,
            "label": self.delta.label,
        }

    def behavior(
        self,
        *,
        flat_seeds: tuple[int, ...] = (97500, 97501, 97502, 97503),
        slope_seeds: tuple[int, ...] = (97510, 97511, 97512, 97513),
        max_seconds: float = 4.0,
        refresh: bool = False,
    ) -> dict:
        """Measure what the residual does, instead of asserting that it exists.

        Fresh seeds (97500+) are disjoint from training, adaptation and the
        official benches.  The fused policy must visibly change the action at
        spawn, and the four distances per terrain are published even when the
        residual makes the gait worse.
        """
        if self._behavior is not None and not refresh:
            return self._behavior
        from .ars import evaluate

        flat_base = evaluate(self.production, "flat", list(flat_seeds), max_seconds=max_seconds)
        flat_fused = evaluate(self.fused, "flat", list(flat_seeds), max_seconds=max_seconds)
        slope_base = evaluate(self.production, "slope", list(slope_seeds), max_seconds=max_seconds)
        slope_fused = evaluate(self.fused, "slope", list(slope_seeds), max_seconds=max_seconds)

        def summary(evaluation: dict) -> dict:
            return {
                "passed": evaluation["passed"],
                "total": evaluation["total"],
                "mean_distance": evaluation["mean_distance"],
                "falls": evaluation["falls"],
            }

        probe = BipedBody("flat", seed=97520)
        observation = probe.observe()
        action_delta = float(torch.mean(torch.abs(self.fused.act(observation) - self.production.act(observation))).item())
        result = {
            "flat": {"base": summary(flat_base), "fused": summary(flat_fused), "episodes": flat_fused["episodes"]},
            "slope": {"base": summary(slope_base), "fused": summary(slope_fused), "episodes": slope_fused["episodes"]},
            "action_delta_at_spawn": round(action_delta, 6),
            "regression_on_reference": bool(
                flat_fused["passed"] < flat_base["passed"] or flat_fused["falls"] > flat_base["falls"]
            ),
            "flat_seeds": list(flat_seeds),
            "slope_seeds": list(slope_seeds),
            "criterion": "la politique fusionnée s'exécute, change l'action au spawn, et ses distances sont publiées ; aucune amélioration n'est promise",
        }
        self._behavior = result
        return result

    def propose(self) -> dict:
        check = self.preflight()
        # The commanditaire must see the measured behaviour before approving:
        # a structural green is not a competent residual.
        behavior = self.behavior() if self.delta is not None else None
        regression = bool(behavior and behavior.get("regression_on_reference"))
        proposal_check = {
            **check,
            "behavior": behavior,
            "regression_on_reference": regression,
            "acceptable": bool(check["ok"] and not regression),
        }
        self.journal.append({"event": "proposition", "at": _now(), "ok": check["ok"], "acceptable": proposal_check["acceptable"]})
        return {"session_id": self.session_id, "check": proposal_check, "delta": None if self.delta is None else {
            "label": self.delta.label,
            "sessions": self.delta.sessions,
            "episodes": self.delta.episodes,
            "parameters": self.delta.parameter_count,
        }}

    def apply_to(self, target: MotorBranch, *, approved: bool = False) -> dict:
        if self.delta is None:
            raise MotorFusionRefused("delta_absent")
        if not approved:
            self.status = "verdict_requis"
            self.journal.append({"event": "refus", "at": _now(), "reason": "verdict_commanditaire_absent"})
            return {"status": self.status, "applied": 0, "reason": "verdict_commanditaire_absent"}
        check = self.preflight()
        if not check["ok"]:
            self.status = "refusee_automatiquement"
            self.journal.append({"event": "refus", "at": _now(), "check": check})
            return {"status": self.status, "applied": 0, **check}
        base_unchanged = target.state_hash() == self.base_hash
        behavior = self.behavior()
        reason = None
        if not base_unchanged:
            reason = "base_modifiee"
        elif behavior["action_delta_at_spawn"] <= 1e-9:
            reason = "delta_sans_effet"
        elif behavior["regression_on_reference"]:
            # A verdict approves a skill, not a regression: a residual that
            # breaks the known flat walk is refused even with approved=True.
            reason = "regression_sur_la_marche"
        if reason is not None:
            self.status = "refusee_automatiquement"
            self.journal.append(
                {
                    "event": "refus",
                    "at": _now(),
                    "reason": reason,
                    "behavior": behavior,
                }
            )
            return {
                "status": self.status,
                "applied": 0,
                "reason": reason,
                "behavior": behavior,
            }
        self.status = "fusionnee"
        record = {
            "event": "fusion",
            "at": _now(),
            "status": self.status,
            "subject": self.subject,
            # The residual is additive: `applied` is what was merged into the
            # fused motor, while the production branch stays byte-identical.
            "applied": int(self.delta.parameter_count),
            "delta_parameters": self.delta.parameter_count,
            "base_hash": self.base_hash,
            "base_unchanged": base_unchanged,
            "label": self.delta.label,
            "sessions": self.delta.sessions,
            "fused_hash": self.fused.state_hash(),
            "behavior": behavior,
        }
        self.journal.append(record)
        return record

    def refuse(self, reason: str = "verdict_non") -> dict:
        self.status = "refusee" if reason == "verdict_non" else "refusee_automatiquement"
        record = {"event": "refus", "at": _now(), "reason": reason, "session_id": self.session_id}
        self.journal.append(record)
        return record

    def corrupt_label(self) -> None:
        if self.delta is None:
            raise RuntimeError("delta absent")
        name = self.residual.parameter_names()[0]
        self.residual._buffer(name).fill_(0)
        self.delta.origins[name] = [0]
        self._behavior = None

    def zero_delta(self) -> None:
        if self.delta is None:
            raise RuntimeError("delta absent")
        with torch.no_grad():
            for parameter in self.residual.parameters():
                parameter.zero_()
            # The delta snapshot is what preflight reads: zero it too, but keep
            # the law-9 origin buffers valid so the refusal is about emptiness,
            # not about a corrupted label.
            for name, tensor in self.delta.state.items():
                if "_origin_" not in name:
                    tensor.zero_()
        self._behavior = None

    def save_fused(self, path: str | Path, meta: dict | None = None) -> str:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "numenia.s41.motor-fused/1",
            "config": {
                "observation_size": self.production.observation_size,
                "action_size": self.production.action_size,
                "hidden": self.production.hidden,
            },
            "base": {name: value.detach().cpu() for name, value in self.production.state_dict().items()},
            "residual": {name: value.detach().cpu() for name, value in self.residual.state_dict().items()},
            # Two separate ledgers: the same code number means a different
            # label in each branch, so they are never merged into one map.
            "base_events": {int(code): event for code, event in self.production.events.items()},
            "residual_events": {int(code): event for code, event in self.residual.events.items()},
            "meta": {
                "base_hash": self.base_hash,
                "residual_hash": self.residual.state_hash(),
                "fused_hash": self.fused.state_hash(),
                "label": None if self.delta is None else self.delta.label,
                "sessions": None if self.delta is None else self.delta.sessions,
                **(meta or {}),
            },
            "saved": _now(),
        }
        temporary = path.with_suffix(path.suffix + ".tmp")
        torch.save(payload, temporary)
        temporary.replace(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @classmethod
    def load_fused(cls, path: str | Path, *, base: MotorBranch | None = None, strict: bool = True) -> "tuple[FusedMotor, dict]":
        """Reload a saved fused policy and verify both matter hashes.

        The loader is what makes the artifact a capability rather than a file:
        it rebuilds base and residual from their full state dicts (origins
        included), never merges the two law-9 ledgers, and refuses a file whose
        recorded hashes no longer describe the tensors it carries.
        """
        blob = torch.load(Path(path), map_location="cpu", weights_only=False)
        if blob.get("schema") != "numenia.s41.motor-fused/1":
            raise ValueError("ce fichier n'est pas une fusion motrice S41")
        config = blob["config"]

        def rebuild(state: dict, events: dict) -> MotorBranch:
            branch = MotorBranch(
                observation_size=int(config["observation_size"]),
                action_size=int(config["action_size"]),
                hidden=int(config["hidden"]),
            )
            branch.load_state_dict(state, strict=strict)
            branch.events = {int(code): event for code, event in events.items()}
            branch._next_code = max(branch.events, default=1) + 1
            return branch

        base_branch = rebuild(blob["base"], blob.get("base_events", {}))
        residual = rebuild(blob["residual"], blob.get("residual_events", {}))
        for branch, name in ((base_branch, "base"), (residual, "résidu")):
            origins = branch.validate_origins()
            if not origins["ok"]:
                raise ValueError(f"origines loi 9 invalides dans le {name}: {origins['bad'][:4]}")
        fused = FusedMotor(base_branch, residual)
        meta = dict(blob.get("meta", {}))
        if meta.get("base_hash") != base_branch.state_hash():
            raise ValueError("hash de base incompatible avec les tenseurs sauvegardés")
        if meta.get("fused_hash") != fused.state_hash():
            raise ValueError("hash fusionné incompatible avec les tenseurs sauvegardés")
        if base is not None and base.state_hash() != base_branch.state_hash():
            raise ValueError("la base fournie n'est pas celle de la fusion")
        return fused, meta
