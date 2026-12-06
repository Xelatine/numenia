#!/usr/bin/env python3
"""S39 cadrage + tokenizer + tokenized corpora, all local.

The general corpus already exists in the repository.  This script never calls
the network.  It trains a fresh byte-level BPE on a deterministic sample of
those files plus the identity corpus, then writes uint16 token streams.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.config import detect_machine, save_json  # noqa: E402
from mycelia.core.data import build_general, build_identity  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer, sha256_file, train_bpe  # noqa: E402

OUT = ROOT / "data" / "lab" / "s39" / "core"
CACHE = ROOT / ".cache" / "s39"
GENERAL_FILES = [ROOT / "data" / "corpus_fr.txt", ROOT / "data" / "corpus_gutenberg.txt"]


def sample_source(path: Path, max_bytes: int) -> list[str]:
    lines: list[str] = []
    consumed = 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            text = line.strip()
            if len(text) < 24:
                continue
            lines.append(text)
            consumed += len(line.encode("utf-8"))
            if consumed >= max_bytes:
                break
    return lines


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--bytes-per-source", type=int, default=16_000_000)
    parser.add_argument("--tokenizer-only", action="store_true")
    args = parser.parse_args()

    identity_path = OUT / "identity_corpus.txt"
    if not identity_path.exists():
        raise SystemExit("identity_corpus.txt absent : run scripts/s39_build_corpus.py first")
    machine = detect_machine()
    save_json(OUT / "machine.json", machine.to_dict())

    sample_text = CACHE / "tokenizer_source.txt"
    parts = []
    for path in GENERAL_FILES:
        if not path.exists():
            raise SystemExit(f"general corpus absent: {path}")
        parts.append(f"# SOURCE {path.name}\n")
        parts.extend(sample_source(path, max(1, args.bytes_per_source // 2)))
    parts.append("\n# IDENTITY\n")
    parts.append(identity_path.read_text(encoding="utf-8"))
    sample_text.write_text("\n".join(parts), encoding="utf-8")

    tokenizer_path = OUT / "tokenizer.json"
    tokenizer_meta = train_bpe(
        [sample_text, identity_path],
        tokenizer_path,
        vocab_size=8192,
    )
    tokenizer_meta["corpus_sample"] = {
        "path": str(sample_text),
        "bytes": sample_text.stat().st_size,
        "sha256": sha256_file(sample_text),
        "origin_sources": [
            {"path": str(path.relative_to(ROOT)), "full_sha256": sha256_file(path)}
            for path in GENERAL_FILES
        ],
    }
    tokenizer_meta["method"] = "trained locally; zero downloaded bytes; deterministic sample"
    save_json(OUT / "tokenizer_meta.json", tokenizer_meta)
    print(f"tokenizer: {tokenizer_path} ({tokenizer_path.stat().st_size} octets, vocab {tokenizer_meta['vocab_size']})")
    if args.tokenizer_only:
        return

    tokenizer = CoreTokenizer(tokenizer_path)
    general_meta = build_general(
        GENERAL_FILES,
        tokenizer,
        OUT,
        max_bytes_per_source=args.bytes_per_source,
        val_fraction=0.02,
    )
    identity_meta = build_identity(identity_path, tokenizer, OUT)
    save_json(
        OUT / "dataset_manifest.json",
        {
            "schema": "numenia.s39.datasets/1",
            "general": general_meta,
            "identity": identity_meta,
            "machine": machine.to_dict(),
            "weights_downloaded_bytes": 0,
        },
    )
    print(f"general train={general_meta['train_tokens']} val={general_meta['val_tokens']} tokens")
    print(f"identity tokens={identity_meta['tokens']}")
    print(f"datasets: {OUT}")


if __name__ == "__main__":
    main()
