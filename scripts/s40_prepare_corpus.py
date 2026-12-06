#!/usr/bin/env python3
"""S40 — tokenize the complete local general corpus, identity first-class.

S39 read only 16 MB per source. S40 passes ``max_bytes_per_source=None`` so the
whole ``data/corpus_fr.txt`` and ``data/corpus_gutenberg.txt`` are read. The
tokenizer is the S39 local BPE, unchanged, so perplexity before/after uses the
same vocabulary. Nothing is downloaded.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.config import detect_machine, save_json, set_seed  # noqa: E402
from mycelia.core.data import build_general, build_identity  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer, sha256_file  # noqa: E402

OUT = ROOT / "data" / "lab" / "s40" / "core"
SOURCES = [ROOT / "data" / "corpus_fr.txt", ROOT / "data" / "corpus_gutenberg.txt"]


def main() -> None:
    set_seed(42)
    for source in SOURCES:
        if not source.is_file():
            raise SystemExit(f"corpus général absent : {source}")
    tokenizer = CoreTokenizer(OUT / "tokenizer.json")
    machine = detect_machine()
    save_json(OUT / "machine.json", machine.to_dict())

    general_meta = build_general(
        SOURCES,
        tokenizer,
        OUT,
        max_bytes_per_source=None,
        val_fraction=0.02,
        progress_every=20_000,
    )
    identity_meta = build_identity(OUT / "identity_corpus.txt", tokenizer, OUT)
    manifest = {
        "schema": "numenia.s40.datasets/1",
        "general": general_meta,
        "identity": identity_meta,
        "sources": [
            {
                "path": str(source.relative_to(ROOT)),
                "bytes": source.stat().st_size,
                "sha256": sha256_file(source),
            }
            for source in SOURCES
        ],
        "total_source_bytes": sum(source.stat().st_size for source in SOURCES),
        "full_read": general_meta.get("reads_full_sources"),
        "tokenizer": {
            "path": str((OUT / "tokenizer.json").relative_to(ROOT)),
            "sha256": sha256_file(OUT / "tokenizer.json"),
            "vocab_size": tokenizer.vocab_size,
            "reused_from_s39": True,
        },
        "machine": machine.to_dict(),
        "weights_downloaded_bytes": 0,
        "downloaded_bytes": 0,
    }
    save_json(OUT / "dataset_manifest.json", manifest)
    print(
        json.dumps(
            {
                "sources": len(SOURCES),
                "source_bytes": manifest["total_source_bytes"],
                "train_tokens": general_meta["train_tokens"],
                "val_tokens": general_meta["val_tokens"],
                "identity_tokens": identity_meta["tokens"],
                "full_read": general_meta.get("reads_full_sources"),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
