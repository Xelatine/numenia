"""Runtime facade for the S39 server.

The production model is loaded from ``production.pt`` (or ``general.pt``).
Conversations without a session answer from production.  Opening a session
creates a sandbox copy; only a validated verdict can change production.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import torch

from .config import load_json, save_json
from .eval import evaluate_identity, generate_answer
from .model import UnifiedNumenia, load_checkpoint, save_checkpoint
from .sandbox import CoreSandbox
from .tokenizer import CoreTokenizer

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "lab" / "s39" / "core"


def metric_is_current(metric: dict | None, model_hash: str) -> bool:
    """A measurement only describes the matter whose hash it recorded."""
    return bool(metric) and metric.get("model_all_state_hash") == model_hash


class CoreEngine:
    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.base_dir = Path(base_dir) if base_dir else OUT
        self.tokenizer = CoreTokenizer(self.base_dir / "tokenizer.json")
        self.identity_eval = self.base_dir / "identity_eval.json"
        checkpoint = self.base_dir / "checkpoints" / "production.pt"
        if not checkpoint.exists():
            checkpoint = self.base_dir / "checkpoints" / "general.pt"
        if not checkpoint.exists():
            raise FileNotFoundError("aucun checkpoint de production S40")
        self.checkpoint_path = checkpoint
        self.model = load_checkpoint(checkpoint)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)
        self.model.eval()
        self.lock = threading.RLock()
        self.sessions: dict[str, CoreSandbox] = {}
        self.started = time.time()
        self.identity_baseline = self._load_metric("identity_eval_general.json")
        self.generalization = self._load_metric("identity_holdout_result.json")
        self.coherence = self._load_metric("coherence_general.json")
        self.journal_path = self.base_dir / "journal-fusions.json"
        self._journal: list[dict] = self._load_journal()

    def _load_metric(self, name: str) -> dict | None:
        path = self.base_dir / name
        if path.exists():
            try:
                return load_json(path)
            except Exception:
                return None
        return None

    def _load_journal(self) -> list[dict]:
        if self.journal_path.exists():
            try:
                blob = load_json(self.journal_path)
                return blob if isinstance(blob, list) else blob.get("entries", [])
            except Exception:
                return []
        return []

    def _write_journal(self) -> None:
        save_json(
            self.journal_path,
            {
                "schema": "numenia.s39.journal-fusions/1",
                "entries": self._journal,
                "updated": datetime.now(timezone.utc).isoformat(),
            },
        )

    def status(self) -> dict:
        origins = self.model.origin.summary()
        current_hash = self.model.all_state_hash()
        identity = self.identity_baseline or {}
        generalization = self.generalization or {}
        # A fused production is a different model.  Measurements are only
        # reported while their recorded matter hash is the current one.
        identity_current = metric_is_current(identity, current_hash)
        generalization_current = metric_is_current(generalization, current_hash)
        return {
            "ok": True,
            "service": "numenia-s40-core",
            "model": self.model.config.to_dict(),
            "parameters": self.model.count_parameters(),
            "tokenizer": {
                "vocab_size": self.tokenizer.vocab_size,
                "path": str(self.base_dir / "tokenizer.json"),
                "source": "BPE entraîné localement",
            },
            "device": self.device,
            "checkpoint": str(self.checkpoint_path),
            "model_hash": current_hash,
            "identity": {
                "passed": identity.get("passed") if identity_current else None,
                "total": identity.get("questions") if identity_current else None,
                "floor": identity.get("floor") if identity_current else None,
                "stale": not identity_current,
                "no_system_prompt": True,
            },
            "generalization": {
                "passed": generalization.get("passed") if generalization_current else None,
                "total": generalization.get("questions") if generalization_current else None,
                "floor": generalization.get("floor") if generalization_current else None,
                "exact": generalization.get("exact") if generalization_current else None,
                "f1": generalization.get("mean_char_f1") if generalization_current else None,
                "stale": not generalization_current,
                "holdout": "identity_eval_holdout_s40.json",
            },
            "coherence": self.coherence,
            "origins": origins,
            "fusion": {
                "version": 2,
                "active_adapter": self.model.adapter_name,
                "journal_entries": len(self._journal),
                "sessions": len(self.sessions),
            },
            "external_weights_bytes": 0,
            "system_prompt": False,
            "started": datetime.fromtimestamp(self.started, timezone.utc).isoformat(),
        }

    def chat(
        self,
        message: str,
        *,
        session_id: str | None = None,
        probe=None,
        on_step=None,
    ) -> dict:
        message = " ".join(str(message).split())
        if not message:
            raise ValueError("message vide")
        with self.lock:
            sandbox = self.sessions.get(session_id) if session_id else None
            if sandbox is not None:
                facts = sandbox.learn(message)
                answer = sandbox.ask(message)
                return {
                    "ok": True,
                    "session_id": sandbox.session_id,
                    "sandbox": True,
                    "answer": answer["answer"],
                    "origin": self._origin_text(sandbox.model),
                    "learned": [fact.__dict__ for fact in facts],
                }
            answer = generate_answer(
                self.model,
                self.tokenizer,
                message,
                probe=probe,
                on_step=on_step,
            )
            return {
                "ok": True,
                "session_id": None,
                "sandbox": False,
                "answer": answer,
                "origin": self._origin_text(self.model),
                "learned": [],
            }

    def _origin_text(self, model: UnifiedNumenia) -> str:
        summary = model.origin.summary()
        labels = summary.get("by_label", {})
        if not labels:
            return "aucune origine"
        # The major label is enough for a chat badge; the full manifest is in
        # /api/status and every checkpoint.
        label, count = max(labels.items(), key=lambda item: item[1])
        return f"{label} ({count} poids)"

    def open_session(self, *, subject: str = "commanditaire", seed: int = 142) -> CoreSandbox:
        with self.lock:
            sandbox = CoreSandbox(
                self.model,
                self.tokenizer,
                self.identity_eval,
                subject=subject,
                seed=seed,
                identity_corpus_path=self.base_dir / "identity_corpus.txt",
            )
            self.sessions[sandbox.session_id] = sandbox
            return sandbox

    def propose(self, session_id: str) -> dict:
        with self.lock:
            sandbox = self.sessions.get(session_id)
            if sandbox is None:
                raise KeyError("session inconnue")
            return sandbox.propose()

    def verdict(self, session_id: str, verdict: str) -> dict:
        verdict = str(verdict).strip().lower()
        if verdict not in {"oui", "non"}:
            raise ValueError("le verdict doit être 'oui' ou 'non'")
        with self.lock:
            sandbox = self.sessions.get(session_id)
            if sandbox is None:
                raise KeyError("session inconnue")
            if verdict == "non":
                result = sandbox.refuse("verdict_non")
                # The record returned by refuse/apply is itself appended to
                # the journal.  Copy entries so the response cannot contain a
                # self-reference (Flask would raise "Circular reference").
                result["journal"] = [dict(entry) for entry in sandbox.journal]
                self._journal.append(
                    {
                        "at": datetime.now(timezone.utc).isoformat(),
                        "session_id": session_id,
                        "statut": "refusee",
                        "verdict": "non",
                        "budget_ms": 0,
                    }
                )
                self._write_journal()
                return result
            if sandbox.delta is None:
                result = sandbox.refuse("delta_absent")
                result["journal"] = sandbox.journal
                return result
            result = sandbox.apply_to(self.model, approved=True)
            if result.get("status") == "fusionnee":
                checkpoint = self.base_dir / "checkpoints" / "production.pt"
                save_checkpoint(self.model, checkpoint, {"stage": "production", "fusion": sandbox.delta.to_public()})
                # The fused body is new matter: keep its restitution score,
                # but the sealed holdout describes the previous body.
                self.identity_baseline = dict(result.get("identity_after") or {})
                self.identity_baseline["model_all_state_hash"] = self.model.all_state_hash()
                save_json(self.base_dir / "identity_eval_general.json", self.identity_baseline)
                self.generalization = None
                self._journal.append(
                    {
                        "at": datetime.now(timezone.utc).isoformat(),
                        "session_id": session_id,
                        "statut": "fusionnee",
                        "sujet": sandbox.subject,
                        "delta_parameters": sandbox.delta.parameter_count,
                        "base_hash": sandbox.base_hash,
                        "identity_before": sandbox.delta.base_identity,
                        "identity_after": sandbox.delta.candidate_identity,
                        "label": f"appris en conversation du {sandbox.delta.date}, sujet : {sandbox.subject}",
                    }
                )
                self._write_journal()
            else:
                self._journal.append(
                    {
                        "at": datetime.now(timezone.utc).isoformat(),
                        "session_id": session_id,
                        "statut": result.get("status"),
                        "raison": result.get("reason", "preflight"),
                    }
                )
                self._write_journal()
            result["journal"] = [dict(entry) for entry in sandbox.journal]
            return result

    def close(self) -> None:
        for sandbox in list(self.sessions.values()):
            sandbox.close()
        self.sessions.clear()
