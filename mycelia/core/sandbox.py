"""Fusion sandbox v2 on the unified transformer.

The original is never trained.  A conversation opens a copy, freezes the base,
attaches a low-rank adapter and trains only that adapter on complete
question/answer sequences.  The delta is a real set of labelled weights; it is
not a memory sidecar.

The commanditaire's verdict is required.  ``apply_to`` refuses unless its
caller passes ``approved=True``; the product gate that turns the verdict into
that flag is ``CoreEngine.verdict``.  Before applying, the sandbox checks four
things: the delta is non-empty, every delta parameter has a conversation
origin, the identity floor has not fallen, and the original base hash is
unchanged.  A failure returns ``refusee_automatiquement`` and leaves the
production model intact.
"""

from __future__ import annotations

import hashlib
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
import torch
import torch.nn.functional as F

from .eval import evaluate_identity, generate_answer
from .model import AdapterSet, UnifiedNumenia, save_checkpoint
from .tokenizer import CoreTokenizer


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize(text: str) -> str:
    return " ".join(str(text).lower().split())


@dataclass
class Fact:
    subject: str
    question: str
    answer: str
    relation: str


_FACT_PATTERNS: list[tuple[str, str]] = [
    (r"\bje m'appelle\s+([\wÀ-ÿ' -]{2,40})", "nom"),
    (r"\bmon nom est\s+([\wÀ-ÿ' -]{2,40})", "nom"),
    (r"\bmon nom de code est\s+([\wÀ-ÿ' -]{2,40})", "nom de code"),
    (r"\bma couleur (?:préférée|fétiche|fetiche) est\s+([\wÀ-ÿ' -]{2,30})", "couleur"),
    (r"\bmon projet est\s+([\wÀ-ÿ' -]{2,40})", "projet"),
    (r"\bmon mot de passe est\s+([\wÀ-ÿ' -]{2,40})", "mot de passe"),
]


def parse_facts(message: str) -> list[Fact]:
    text = " ".join(message.strip().split())
    facts: list[Fact] = []
    for pattern, relation in _FACT_PATTERNS:
        for match in re.finditer(pattern, text, flags=re.I):
            value = " ".join(match.group(1).split()).strip(" .,;:!?'\"")
            if not value or "?" in value:
                continue
            if relation == "nom de code":
                # A code name is an alias, not the identity name.  Asking the
                # identity question here would teach the delta to overwrite
                # "Comment tu t'appelles ?" with the alias.
                question = "Quel est mon nom de code ?"
            elif relation == "nom":
                question = "Comment je m'appelle ?"
            elif relation == "couleur":
                question = "Quelle est ma couleur préférée ?"
            elif relation == "projet":
                question = "Quel est mon projet ?"
            else:
                question = "Quel est mon mot de passe ?"
            facts.append(Fact(subject=relation, question=question, answer=value, relation=relation))
    # Deduplicate by (relation, answer).
    unique: dict[tuple[str, str], Fact] = {}
    for fact in facts:
        unique[(fact.relation, _normalize(fact.answer))] = fact
    return list(unique.values())


@dataclass
class Delta:
    state: dict[str, torch.Tensor]
    origins: dict[str, list[int]]
    subject: str
    date: str
    facts: list[dict]
    base_hash: str
    base_identity: dict
    candidate_identity: dict
    learned_answers: dict[str, str]
    created: str = field(default_factory=_now)
    corrupted: bool = False

    @property
    def parameter_count(self) -> int:
        # ``state`` also carries the persistent origin buffers; they are
        # provenance, not trainable delta weights.
        return sum(
            tensor.numel()
            for name, tensor in self.state.items()
            if "_origin_" not in name
        )

    @property
    def non_empty(self) -> bool:
        # Origin buffers are provenance, not compute weights.  A delta whose
        # only non-zero entries are labels is empty and must be refused.
        return any(
            float(tensor.abs().sum()) > 0
            for name, tensor in self.state.items()
            if "_origin_" not in name
        )

    def to_public(self) -> dict:
        return {
            "subject": self.subject,
            "date": self.date,
            "facts": self.facts,
            "base_hash": self.base_hash,
            "base_identity": self.base_identity,
            "candidate_identity": self.candidate_identity,
            "learned_answers": self.learned_answers,
            "parameters": self.parameter_count,
            "non_empty": self.non_empty,
            "origins": self.origins,
            "corrupted": self.corrupted,
            "created": self.created,
        }


class FusionRefused(RuntimeError):
    pass


class CoreSandbox:
    """A copy that can learn a tiny labelled delta and then be committed/refused."""

    def __init__(
        self,
        production: UnifiedNumenia,
        tokenizer: CoreTokenizer,
        identity_eval_path: str | Path,
        *,
        subject: str = "commanditaire",
        session_id: str | None = None,
        seed: int = 142,
        identity_corpus_path: str | Path | None = None,
    ) -> None:
        self.production = production
        self.tokenizer = tokenizer
        self.identity_eval_path = Path(identity_eval_path)
        if identity_corpus_path is None:
            candidates = [
                Path(__file__).resolve().parents[2] / "data" / "lab" / "s40" / "core" / "identity_corpus.txt",
                Path(__file__).resolve().parents[2] / "data" / "lab" / "s39" / "core" / "identity_corpus.txt",
            ]
            identity_corpus_path = next((path for path in candidates if path.exists()), candidates[-1])
        self.identity_corpus_path = Path(identity_corpus_path)
        self.subject = subject
        self.session_id = session_id or f"S39-{uuid.uuid4().hex[:12]}"
        self.seed = int(seed)
        self.base_hash = production.base_state_hash()
        self.base_identity = evaluate_identity(production, tokenizer, self.identity_eval_path)
        self.model = self._copy_model(production)
        self.model.eval()
        for parameter in self.model.parameters():
            parameter.requires_grad_(False)
        self.adapter = self.model.attach_adapter(f"sandbox-{self.session_id}")
        for parameter in self.adapter.parameters():
            parameter.requires_grad_(True)
        # Attach first, then move: a fresh adapter is created on CPU and must
        # follow the body, never be left behind on another device.
        self.model.to(next(production.parameters()).device)
        self.delta: Delta | None = None
        self.status = "ouverte"
        self.journal: list[dict] = []
        self.learned_facts: list[Fact] = []
        self._rng = np.random.default_rng(self.seed)

    def _copy_model(self, source: UnifiedNumenia) -> UnifiedNumenia:
        """Clone base weights without sharing tensors; detached from any adapter."""
        clone = UnifiedNumenia(source.config)
        had_adapter = source.adapter_name is not None
        if had_adapter:
            clone.attach_adapter("source")
        clone.load_state_dict(source.state_dict(), strict=True)
        clone.origin.load_events(source.origin.events)
        # The sandbox learns a new adapter on top of the base body.  A previous
        # fused adapter is not silently stacked into the candidate.
        clone.detach_adapter()
        return clone

    def ask(self, question: str, *, max_new_tokens: int = 64) -> dict:
        answer = generate_answer(self.model, self.tokenizer, question, max_new_tokens=max_new_tokens)
        return {
            "question": question,
            "answer": answer,
            "session_id": self.session_id,
            "origin": self.model.origin.summary(),
            "adapter": self.model.adapter_name,
        }

    def learn(self, message: str, *, steps: int = 110, lr: float = 1e-3) -> list[Fact]:
        facts = parse_facts(message)
        if not facts:
            return []
        self.learned_facts.extend(facts)
        self._train_delta(facts, steps=steps, lr=lr)
        return facts

    def _make_example(self, question: str, answer: str) -> tuple[list[int], list[int]]:
        prompt = f"Question : {question}\nRéponse :"
        prompt_ids = self.tokenizer.encode(prompt, add_eos=False)
        answer_ids = self.tokenizer.encode(" " + answer, add_eos=True)
        tokens = (prompt_ids + answer_ids)[: self.model.config.context + 1]
        length = len(tokens)
        tokens = tokens + [0] * (self.model.config.context + 1 - length)
        x = tokens[:-1]
        # Only the answer and EOS are supervised; the prompt is context.
        y = [-100 if index < len(prompt_ids) - 1 else token for index, token in enumerate(tokens[1:])]
        for index in range(length - 1, len(y)):
            y[index] = -100
        return x, y

    def _train_delta(self, facts: list[Fact], *, steps: int, lr: float) -> None:
        examples: list[tuple[list[int], list[int]]] = []
        for fact in facts:
            for _ in range(8):
                examples.append(self._make_example(fact.question, fact.answer))
        # Replay a few identity answers so the delta does not casually erase the
        # name.  This is training material, not a system prompt.
        # Resolve from the package, not from the caller's cwd: the identity
        # replay must not silently disappear when the server starts elsewhere.
        identity_path = self.identity_corpus_path
        if identity_path.exists():
            text = identity_path.read_text(encoding="utf-8")
            pairs = re.findall(r"Question\s*:\s*(.*?)\s*\n\s*Réponse\s*:\s*(.*?)(?=\n\s*Question\s*:|\Z)", text, flags=re.S)
            # Replay is spread over the whole corpus: the first eight pairs only
            # cover the name, creator and origin, and a delta trained without
            # the rest (history, law 9, provenance) rewrites them.
            if pairs:
                wanted = min(48, len(pairs))
                span = max(wanted - 1, 1)
                indices = sorted({round(i * (len(pairs) - 1) / span) for i in range(wanted)})
                for index in indices:
                    question, answer = pairs[index]
                    examples.append(self._make_example(" ".join(question.split()), " ".join(answer.split())))
        device = next(self.model.parameters()).device
        optimizer = torch.optim.AdamW(
            [p for p in self.adapter.parameters() if p.requires_grad], lr=lr, weight_decay=0.0
        )
        self.model.train()
        for step in range(int(steps)):
            indices = self._rng.integers(0, len(examples), size=4)
            x = torch.tensor([examples[int(i)][0] for i in indices], dtype=torch.long, device=device)
            y = torch.tensor([examples[int(i)][1] for i in indices], dtype=torch.long, device=device)
            optimizer.zero_grad(set_to_none=True)
            _, loss = self.model(x, y)
            assert loss is not None
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.adapter.parameters(), 1.0)
            optimizer.step()
        self.model.eval()
        # Label only the adapter parameters; the base labels remain their
        # foundation origins.
        adapter_names = [name for name, _ in self.model.named_parameters() if "adapter." in name]
        self.model.origin.mark_conversation(
            f"{self.subject} — {', '.join(fact.relation for fact in facts)}",
            names=adapter_names,
            date=datetime.now(timezone.utc).date().isoformat(),
        )
        learned_answers = {}
        for fact in facts:
            learned_answers[fact.question] = generate_answer(self.model, self.tokenizer, fact.question)
        origins = {
            name: sorted(set(self.model.origin.buffer_for(name).detach().cpu().flatten().tolist()))
            for name in adapter_names
        }
        self.delta = Delta(
            state=self.model.adapter_state(),
            origins=origins,
            subject=self.subject,
            date=datetime.now(timezone.utc).date().isoformat(),
            facts=[fact.__dict__ for fact in facts],
            base_hash=self.base_hash,
            base_identity=self.base_identity,
            candidate_identity=evaluate_identity(self.model, self.tokenizer, self.identity_eval_path),
            learned_answers=learned_answers,
        )
        self.status = "delta_prêt"
        self.journal.append({"event": "delta", "at": _now(), "facts": len(facts), "steps": int(steps)})

    def corrupt_delta_label(self) -> None:
        """Test hook: a forged origin must be refused, not silently accepted."""
        if self.delta is None:
            raise RuntimeError("no delta")
        adapter_names = [name for name in self.model.origin.parameter_names() if "adapter." in name]
        if not adapter_names:
            raise RuntimeError("no adapter labels")
        self.model.origin.buffer_for(adapter_names[0]).fill_(0)
        self.delta.origins[adapter_names[0]] = [0]
        self.delta.corrupted = True

    def zero_delta_weights(self) -> None:
        """Test hook: zero the LoRA weights while keeping labels non-zero."""
        if self.delta is None:
            raise RuntimeError("no delta")
        for name, tensor in self.delta.state.items():
            if "_origin_" not in name:
                tensor.zero_()

    def preflight(self) -> dict:
        if self.delta is None:
            return {"ok": False, "reason": "delta_absent"}
        adapter_names = [name for name in self.model.origin.parameter_names() if "adapter." in name]
        missing_labels = [name for name in adapter_names if name not in self.delta.origins]
        bad_labels = {
            name: values
            for name, values in self.delta.origins.items()
            if not values or any(int(value) < 3 for value in values)
        }
        identity_ok = self.delta.candidate_identity["passed"] >= self.delta.base_identity["passed"]
        hash_ok = self.model.base_state_hash() == self.base_hash
        ok = bool(self.delta.non_empty and not missing_labels and not bad_labels and identity_ok and hash_ok)
        return {
            "ok": ok,
            "delta_non_vide": self.delta.non_empty,
            "missing_labels": missing_labels,
            "bad_labels": bad_labels,
            "identity_before": self.delta.base_identity,
            "identity_after": self.delta.candidate_identity,
            "identity_ok": identity_ok,
            "base_hash": self.base_hash,
            "base_hash_now": self.model.base_state_hash(),
            "hash_ok": hash_ok,
        }

    def propose(self) -> dict:
        check = self.preflight()
        self.journal.append({"event": "proposition", "at": _now(), "ok": check["ok"]})
        return {"session_id": self.session_id, "check": check, "delta": self.delta.to_public() if self.delta else None}

    def apply_to(self, target: UnifiedNumenia, *, approved: bool = False) -> dict:
        """Apply the validated delta after the commanditaire's verdict.

        ``approved`` is the technical encoding of the verdict.  It defaults to
        False so a direct caller cannot fuse by accident; ``CoreEngine.verdict``
        passes True only after an explicit "oui".
        """
        if self.delta is None:
            raise FusionRefused("delta_absent")
        if not approved:
            self.status = "verdict_requis"
            self.journal.append({"event": "refus", "at": _now(), "reason": "verdict_commanditaire_absent"})
            return {"status": self.status, "applied": 0, "reason": "verdict_commanditaire_absent"}
        check = self.preflight()
        if not check["ok"]:
            self.status = "refusee_automatiquement"
            self.journal.append({"event": "refus", "at": _now(), "check": check})
            return {"status": self.status, "applied": 0, **check}
        before_hash = target.base_state_hash()
        before_identity = evaluate_identity(target, self.tokenizer, self.identity_eval_path)
        adapter = AdapterSet(target.config)
        # Origin buffers are part of the delta's provenance, not of the
        # AdapterSet's compute state.  They are recreated (and relabelled) on
        # the production side, so strip them from the strict load.
        stripped = {
            key.removeprefix("adapter."): value
            for key, value in self.delta.state.items()
            if "._origin_" not in key
        }
        adapter.load_state_dict(stripped, strict=True)
        for parameter in adapter.parameters():
            parameter.requires_grad_(False)
        adapter.to(next(target.parameters()).device)
        target.detach_adapter()
        target.attach_adapter("fused", adapter)
        target.origin.install()
        adapter_names = [name for name, _ in target.named_parameters() if "adapter." in name]
        target.origin.mark_conversation(
            f"{self.subject} — fusion validée",
            names=adapter_names,
            date=self.delta.date,
        )
        after_identity = evaluate_identity(target, self.tokenizer, self.identity_eval_path)
        after_hash = target.base_state_hash()
        ok = after_hash == before_hash and after_identity["passed"] >= before_identity["passed"]
        if not ok:
            target.detach_adapter()
            self.status = "refusee_automatiquement"
            self.journal.append(
                {
                    "event": "refus_apres_copie",
                    "at": _now(),
                    "hash_ok": after_hash == before_hash,
                    "identity_before": before_identity,
                    "identity_after": after_identity,
                }
            )
            return {"status": self.status, "applied": 0, "identity_before": before_identity, "identity_after": after_identity}
        self.status = "fusionnee"
        record = {
            "event": "fusion",
            "at": _now(),
            "status": self.status,
            "subject": self.subject,
            "delta_parameters": self.delta.parameter_count,
            "base_hash": before_hash,
            "identity_before": before_identity,
            "identity_after": after_identity,
            "origins": sorted({label for values in self.delta.origins.values() for label in values}),
            "origin_label": f"appris en conversation du {self.delta.date}, sujet : {self.subject}",
        }
        self.journal.append(record)
        return record

    def refuse(self, reason: str = "verdict_non") -> dict:
        self.status = "refusee" if reason == "verdict_non" else "refusee_automatiquement"
        record = {"event": "refus", "at": _now(), "reason": reason, "session_id": self.session_id}
        self.journal.append(record)
        return record

    def close(self) -> None:
        self.delta = None
        self.model.detach_adapter()
        self.status = "detruite"


def save_delta(delta: Delta, path: str | Path) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": "numenia.s39.delta/1", "state": delta.state, "origins": delta.origins, "public": delta.to_public()}
    torch.save(payload, path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_delta(path: str | Path) -> Delta:
    blob = torch.load(Path(path), map_location="cpu", weights_only=False)
    public = blob["public"]
    return Delta(
        state=blob["state"],
        origins=blob["origins"],
        subject=public["subject"],
        date=public["date"],
        facts=public["facts"],
        base_hash=public["base_hash"],
        base_identity=public["base_identity"],
        candidate_identity=public["candidate_identity"],
        learned_answers=public["learned_answers"],
        created=public["created"],
    )
