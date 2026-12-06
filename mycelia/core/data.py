"""Local corpus preparation, validation split and next-token batches."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

import numpy as np

from .tokenizer import CoreTokenizer


def _docs(path: Path, max_bytes: int | None = None, min_chars: int = 24) -> Iterator[str]:
    consumed = 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if max_bytes is not None and consumed >= max_bytes:
                break
            consumed += len(line.encode("utf-8"))
            text = " ".join(line.split())
            if len(text) >= min_chars:
                yield text


def encode_documents(
    path: Path,
    tokenizer: CoreTokenizer,
    *,
    max_bytes: int | None = None,
    val_fraction: float = 0.02,
    seed: int = 42,
    progress_every: int = 0,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Encode a local text file to uint16 token arrays.

    The validation split is by document, computed from a stable hash, so no
    training window can leak into validation.  An EOS token separates documents.
    """
    train: list[int] = []
    val: list[int] = []
    train_docs = 0
    val_docs = 0
    for index, text in enumerate(_docs(path, max_bytes=max_bytes)):
        if progress_every and index and index % int(progress_every) == 0:
            print(
                f"[encode] {path.name}: {index} documents, "
                f"{len(train) + len(val)} tokens",
                flush=True,
            )
        marker = int(hashlib.sha256(f"{seed}:{index}:{text[:80]}".encode("utf-8")).hexdigest()[:8], 16)
        is_val = (marker / 0xFFFFFFFF) < val_fraction
        ids = tokenizer.encode(text, add_eos=True)
        if is_val:
            val.extend(ids)
            val_docs += 1
        else:
            train.extend(ids)
            train_docs += 1
    meta = {
        "path": str(path),
        "bytes_read": path.stat().st_size if max_bytes is None else min(max_bytes, path.stat().st_size),
        "train_tokens": len(train),
        "val_tokens": len(val),
        "train_docs": train_docs,
        "val_docs": val_docs,
        "val_fraction": val_fraction,
        "seed": seed,
    }
    return np.asarray(train, dtype=np.uint16), np.asarray(val, dtype=np.uint16), meta


def write_tokens(path: str | Path, tokens: np.ndarray) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tokens.astype(np.uint16, copy=False).tofile(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class TokenDataset:
    path: str | Path
    seq_len: int
    seed: int = 42
    _data: np.memmap | None = None

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self._data = np.memmap(self.path, dtype=np.uint16, mode="r")
        if len(self._data) < self.seq_len + 1:
            raise ValueError(f"dataset too short for seq_len: {self.path}")
        self._rng = np.random.default_rng(self.seed)

    def __len__(self) -> int:
        return int(len(self._data))

    @property
    def data(self) -> np.ndarray:
        assert self._data is not None
        return self._data

    def batch(self, batch_size: int, *, generator: np.random.Generator | None = None) -> tuple[np.ndarray, np.ndarray]:
        rng = generator or self._rng
        starts = rng.integers(0, len(self.data) - self.seq_len - 1, size=int(batch_size))
        x = np.stack([np.asarray(self.data[s : s + self.seq_len], dtype=np.int64) for s in starts])
        y = np.stack([np.asarray(self.data[s + 1 : s + 1 + self.seq_len], dtype=np.int64) for s in starts])
        return x, y

    def fixed_windows(self, count: int, *, stride: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        stride = stride or self.seq_len
        starts = list(range(0, max(1, len(self.data) - self.seq_len - 1), stride))[:count]
        x = np.stack([np.asarray(self.data[s : s + self.seq_len], dtype=np.int64) for s in starts])
        y = np.stack([np.asarray(self.data[s + 1 : s + 1 + self.seq_len], dtype=np.int64) for s in starts])
        return x, y


class MixedDataset:
    """General next-token batches with a fixed identity replay fraction."""

    def __init__(self, general: TokenDataset, identity: TokenDataset, identity_ratio: float = 0.12, seed: int = 42):
        if not 0.0 <= identity_ratio <= 1.0:
            raise ValueError("identity_ratio must be in [0, 1]")
        self.general = general
        self.identity = identity
        self.identity_ratio = float(identity_ratio)
        self.rng = np.random.default_rng(seed)

    def batch(self, batch_size: int) -> tuple[np.ndarray, np.ndarray]:
        n_identity = int(round(batch_size * self.identity_ratio))
        n_general = batch_size - n_identity
        xs: list[np.ndarray] = []
        ys: list[np.ndarray] = []
        if n_general:
            x, y = self.general.batch(n_general, generator=self.rng)
            xs.append(x); ys.append(y)
        if n_identity:
            x, y = self.identity.batch(n_identity, generator=self.rng)
            xs.append(x); ys.append(y)
        if len(xs) == 1:
            return xs[0], ys[0]
        return np.concatenate(xs, axis=0), np.concatenate(ys, axis=0)


@dataclass
class IdentityQADataset:
    """Complete question/answer sequences for identity training and replay.

    Unlike a random token stream, this preserves the whole answer.  Every
    example is truncated to the context and padded with ``-100`` labels so the
    loss never learns padding.  The corpus is parsed from the explicit
    ``Question :`` / ``Réponse :`` blocks; paragraphs remain documents.
    """

    path: str | Path
    tokenizer: CoreTokenizer
    context: int = 256
    seed: int = 42
    prompts: list[str] | None = None
    _x: np.ndarray | None = None
    _y: np.ndarray | None = None

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        text = self.path.read_text(encoding="utf-8")
        pairs = re.findall(r"Question\s*:\s*(.*?)\s*\n\s*Réponse\s*:\s*(.*?)(?=\n\s*Question\s*:|\Z)", text, flags=re.S)
        examples: list[str] = []
        for question, answer in pairs:
            question = " ".join(question.split())
            answer = " ".join(answer.split())
            if question and answer:
                examples.append(f"Question : {question}\nRéponse : {answer}")
        # Paragraphs keep the prose part of the founding texts alive.
        for paragraph in re.split(r"\n\s*\n", text):
            paragraph = " ".join(paragraph.split())
            if paragraph and not paragraph.startswith("Question :") and len(paragraph) > 80:
                examples.append(paragraph)
        if not examples:
            raise ValueError(f"no identity examples parsed from {self.path}")
        xs: list[list[int]] = []
        ys: list[list[int]] = []
        for example in examples:
            ids = self.tokenizer.encode(example, add_eos=True)[: self.context + 1]
            if len(ids) < 2:
                continue
            tokens = ids + [0] * (self.context + 1 - len(ids))
            x = tokens[:-1]
            y = [token if index < len(ids) - 1 else -100 for index, token in enumerate(tokens[1:])]
            xs.append(x)
            ys.append(y)
        self._x = np.asarray(xs, dtype=np.int64)
        self._y = np.asarray(ys, dtype=np.int64)
        self.prompts = [f"Question : {question}\nRéponse :" for question, _ in pairs]
        self._rng = np.random.default_rng(self.seed)

    @property
    def x(self) -> np.ndarray:
        assert self._x is not None
        return self._x

    @property
    def y(self) -> np.ndarray:
        assert self._y is not None
        return self._y

    def batch(self, batch_size: int, *, generator: np.random.Generator | None = None) -> tuple[np.ndarray, np.ndarray]:
        rng = generator or self._rng
        indices = rng.integers(0, len(self.x), size=int(batch_size))
        return self.x[indices], self.y[indices]

    def fixed(self, count: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        count = count or len(self.x)
        return self.x[:count], self.y[:count]


def build_general(
    sources: Iterable[Path],
    tokenizer: CoreTokenizer,
    out_dir: str | Path,
    *,
    max_bytes_per_source: int | None = None,
    val_fraction: float = 0.02,
    progress_every: int = 0,
) -> dict:
    """Tokenize every local source.

    S39 capped each source at 16 MB.  S40's default is ``None``: the whole
    local corpus is read.  A cap can still be passed explicitly for a smoke
    test, and the manifest records it so a partial read is never mistaken for
    the full corpus.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    train_parts: list[np.ndarray] = []
    val_parts: list[np.ndarray] = []
    per_source = []
    for source in sources:
        train, val, meta = encode_documents(
            Path(source),
            tokenizer,
            max_bytes=max_bytes_per_source,
            val_fraction=val_fraction,
            progress_every=progress_every,
        )
        train_parts.append(train)
        val_parts.append(val)
        per_source.append(meta)
    train = np.concatenate(train_parts) if train_parts else np.zeros(0, dtype=np.uint16)
    val = np.concatenate(val_parts) if val_parts else np.zeros(0, dtype=np.uint16)
    train_hash = write_tokens(out_dir / "general_train.bin", train)
    val_hash = write_tokens(out_dir / "general_val.bin", val)
    manifest = {
        "schema": "numenia.s39.tokens/1",
        "kind": "general corpus, local only",
        "sources": per_source,
        "train_tokens": int(len(train)),
        "val_tokens": int(len(val)),
        "train_sha256": train_hash,
        "val_sha256": val_hash,
        "max_bytes_per_source": max_bytes_per_source,
        "reads_full_sources": max_bytes_per_source is None,
        "seed": 42,
    }
    (out_dir / "general_meta.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def build_identity(path: Path, tokenizer: CoreTokenizer, out_dir: str | Path) -> dict:
    out_dir = Path(out_dir)
    tokens = np.asarray(tokenizer.encode(path.read_text(encoding="utf-8"), add_eos=True), dtype=np.uint16)
    digest = write_tokens(out_dir / "identity.bin", tokens)
    manifest = {
        "schema": "numenia.s39.tokens/1",
        "kind": "identity corpus, local only",
        "source": str(path),
        "tokens": int(len(tokens)),
        "sha256": digest,
    }
    (out_dir / "identity_meta.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
