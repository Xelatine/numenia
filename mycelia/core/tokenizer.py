"""BPE trained locally, from the project corpora only.

No vocabulary, merges or tokenizer file is downloaded.  ``tokenizers`` is a
local implementation package (already present in the environment); the model it
produces belongs to this repository.  The meta file records the source hashes
and the exact training budget so a later reader can reproduce the tokenizer.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

from tokenizers import ByteLevelBPETokenizer, Tokenizer

SPECIALS = ["<pad>", "<unk>", "<bos>", "<eos>"]
PAD_ID = 0
UNK_ID = 1
BOS_ID = 2
EOS_ID = 3


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def train_bpe(files: Iterable[str | Path], output: str | Path, vocab_size: int = 8192) -> dict:
    """Train a byte-level BPE on the given local files and return its manifest."""
    paths = [str(Path(path)) for path in files]
    if not paths:
        raise ValueError("at least one local file is required")
    for path in paths:
        if not Path(path).is_file() or Path(path).stat().st_size == 0:
            raise FileNotFoundError(f"empty or missing tokenizer source: {path}")
    tokenizer = ByteLevelBPETokenizer()
    tokenizer.train(
        files=paths,
        vocab_size=int(vocab_size),
        min_frequency=2,
        special_tokens=SPECIALS,
    )
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    tokenizer.save(str(output))
    manifest = {
        "schema": "numenia.s39.tokenizer/1",
        "kind": "byte-level BPE, trained locally",
        "vocab_size": tokenizer.get_vocab_size(),
        "requested_vocab_size": int(vocab_size),
        "specials": SPECIALS,
        "sources": [
            {"path": path, "bytes": Path(path).stat().st_size, "sha256": sha256_file(path)}
            for path in paths
        ],
        "downloaded_bytes": 0,
    }
    (output.parent / "tokenizer_meta.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


class CoreTokenizer:
    """Thin, deterministic wrapper around the local BPE."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"tokenizer not found: {self.path}")
        self.tokenizer: Tokenizer = Tokenizer.from_file(str(self.path))
        self.vocab_size = self.tokenizer.get_vocab_size()

    @property
    def eos_id(self) -> int:
        return EOS_ID

    @property
    def pad_id(self) -> int:
        return PAD_ID

    def encode(self, text: str, add_eos: bool = True) -> list[int]:
        encoded = self.tokenizer.encode(str(text), add_special_tokens=False)
        ids = list(encoded.ids)
        if add_eos:
            ids.append(EOS_ID)
        return ids

    def encode_batch(self, texts: Iterable[str], add_eos: bool = True) -> list[list[int]]:
        encoded = self.tokenizer.encode_batch([str(text) for text in texts], add_special_tokens=False)
        result = [list(item.ids) for item in encoded]
        if add_eos:
            for ids in result:
                ids.append(EOS_ID)
        return result

    def decode(self, ids: Iterable[int], skip_special_tokens: bool = True) -> str:
        return self.tokenizer.decode(list(ids), skip_special_tokens=skip_special_tokens)

    def __len__(self) -> int:
        return self.vocab_size
