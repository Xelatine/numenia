"""Honest evaluation of the new body.

Identity is scored on facts that the corpus actually contains, with groups of
keywords (alternatives inside a group) rather than a vague "sounds right".
Exact-match is reported separately and is allowed to be low: a small local
model does not have to produce the reference character-for-character to
restitute an identity fact.  The floor is the fraction of questions whose
required facts are all present, as pre-registered in ``juges.md``.
"""

from __future__ import annotations

import difflib
import json
import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import torch

from .data import TokenDataset
from .model import UnifiedNumenia
from .tokenizer import CoreTokenizer


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text)).encode("ascii", "ignore").decode("ascii")
    text = text.replace("'", "'").replace("`", "'")
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def _clean_answer(text: str) -> str:
    text = text.strip()
    for marker in ("\nQuestion", "\nRéponse", "\n\n"):
        if marker in text:
            text = text.split(marker, 1)[0]
    return text.strip()


@dataclass
class IdentityQuestionResult:
    id: str
    question: str
    reference: str
    answer: str
    passed: bool
    missing: list[list[str]]
    char_f1: float
    exact: bool

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "question": self.question,
            "reference": self.reference,
            "answer": self.answer,
            "passed": self.passed,
            "missing": self.missing,
            "char_f1": round(self.char_f1, 4),
            "exact": self.exact,
        }


def _load_questions(path: str | Path) -> list[dict]:
    blob = json.loads(Path(path).read_text(encoding="utf-8"))
    questions = blob.get("questions") if isinstance(blob, dict) else blob
    if not isinstance(questions, list) or not questions:
        raise ValueError(f"identity eval has no questions: {path}")
    return questions


@torch.no_grad()
def generate_answer(
    model: UnifiedNumenia,
    tokenizer: CoreTokenizer,
    question: str,
    *,
    max_new_tokens: int = 64,
    probe=None,
    on_step=None,
) -> str:
    prompt = f"Question : {question.strip()}\nRéponse :"
    ids = tokenizer.encode(prompt, add_eos=False)
    out = model.generate(
        ids,
        max_new_tokens=max_new_tokens,
        temperature=0.0,
        top_k=1,
        repetition_penalty=1.0,
        stop_ids={tokenizer.eos_id},
        probe=probe,
        on_step=on_step,
    )
    answer = _clean_answer(tokenizer.decode(out, skip_special_tokens=True))
    return answer


def score_answer(question: dict, answer: str) -> IdentityQuestionResult:
    normalized = normalize(answer)
    missing: list[list[str]] = []
    for group in question.get("required", []):
        alternatives = [normalize(item) for item in group]
        if not any(item in normalized for item in alternatives):
            missing.append(list(group))
    reference = str(question.get("reference", ""))
    ratio = difflib.SequenceMatcher(None, normalized, normalize(reference)).ratio()
    return IdentityQuestionResult(
        id=str(question.get("id", "")),
        question=str(question.get("question", "")),
        reference=reference,
        answer=answer,
        passed=not missing,
        missing=missing,
        char_f1=float(ratio),
        exact=normalized == normalize(reference),
    )


def evaluate_identity(
    model: UnifiedNumenia,
    tokenizer: CoreTokenizer,
    eval_path: str | Path,
    *,
    max_new_tokens: int = 64,
    limit: int | None = None,
) -> dict:
    questions = _load_questions(eval_path)
    if limit:
        questions = questions[:limit]
    results = []
    for question in questions:
        answer = generate_answer(model, tokenizer, question["question"], max_new_tokens=max_new_tokens)
        results.append(score_answer(question, answer))
    passed = sum(result.passed for result in results)
    total = len(results)
    return {
        "schema": "numenia.s39.identity-result/1",
        "questions": total,
        "passed": passed,
        "floor": round(passed / total, 4) if total else 0.0,
        "exact": sum(result.exact for result in results),
        "mean_char_f1": round(float(np.mean([result.char_f1 for result in results])), 4) if results else 0.0,
        "results": [result.to_dict() for result in results],
        "no_system_prompt": True,
    }


@torch.no_grad()
def evaluate_loss(model: UnifiedNumenia, dataset: TokenDataset, *, windows: int = 32, batch_size: int = 8, device: str | None = None) -> dict:
    device = device or next(model.parameters()).device
    x, y = dataset.fixed_windows(windows)
    losses: list[float] = []
    was_training = model.training
    model.eval()
    for start in range(0, len(x), batch_size):
        xb = torch.tensor(x[start : start + batch_size], dtype=torch.long, device=device)
        yb = torch.tensor(y[start : start + batch_size], dtype=torch.long, device=device)
        _, loss = model(xb, yb)
        assert loss is not None
        losses.append(float(loss.detach().cpu()))
    if was_training:
        model.train()
    mean = float(np.mean(losses)) if losses else float("nan")
    return {
        # ``windows`` is the number of validation windows, not the number of
        # optimizer-style batches used to walk them.  Keep both explicit.
        "windows": int(len(x)),
        "batches": int(len(losses)),
        "batch_size": batch_size,
        "loss": round(mean, 6),
        "perplexity": round(math.exp(mean), 4) if mean < 20 else None,
    }


@torch.no_grad()
def generate_sample(
    model: UnifiedNumenia,
    tokenizer: CoreTokenizer,
    prompt: str,
    *,
    max_new_tokens: int = 48,
    temperature: float = 0.0,
    seed: int = 42,
) -> str:
    torch.manual_seed(seed)
    ids = tokenizer.encode(prompt, add_eos=False)
    out = model.generate(
        ids,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        top_k=40 if temperature > 0 else 1,
        repetition_penalty=1.05,
        stop_ids={tokenizer.eos_id},
    )
    return tokenizer.decode(out, skip_special_tokens=True).strip()


def coherence_report(model: UnifiedNumenia, tokenizer: CoreTokenizer, val: TokenDataset, *, seed: int = 42) -> dict:
    loss = evaluate_loss(model, val, windows=32, batch_size=8)
    prompts = ["Il était une fois", "Le chat noir", "Dans la forêt"]
    samples = [generate_sample(model, tokenizer, prompt, max_new_tokens=32, seed=seed + index) for index, prompt in enumerate(prompts)]
    french_letters = set("abcdefghijklmnopqrstuvwxyzàâçéèêëîïôûùüÿœæ' -.,;:!?")
    ratios = []
    for text in samples:
        if not text:
            ratios.append(0.0)
            continue
        good = sum(char.lower() in french_letters for char in text) / len(text)
        ratios.append(round(good, 3))
    return {
        "schema": "numenia.s39.coherence/1",
        "validation": loss,
        "prompts": prompts,
        "samples": samples,
        "french_char_ratio": ratios,
        "honest_limit": "petit modèle local : échantillons non garantis grammaticalement",
        "seed": seed,
    }


def save_report(path: str | Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
