#!/usr/bin/env python3
"""Build the S40 identity corpus and the sealed holdout, locally.

Run from the repository root:

    .venv/Scripts/python.exe scripts/s40_build_identity.py

The script reads the S39 founding corpus and the S39 holdout, never trains on
the S39 holdout, generates at least 520 formulations per identity fact with
method A, generates the official S40 holdout with method B, and writes the
hashes and overlap evidence. No network, no external model, no downloaded byte.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.s40_identity import (  # noqa: E402
    FACTS,
    build_holdout_payload,
    build_identity_text,
    generate_training_pairs,
    normalize_question,
    parse_pairs,
)

S39 = ROOT / "data" / "lab" / "s39" / "core"
OUT = ROOT / "data" / "lab" / "s40" / "core"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    old_holdout_path = S39 / "identity_eval_holdout.json"
    old_holdout = json.loads(old_holdout_path.read_text(encoding="utf-8"))
    old_questions = [item["question"] for item in old_holdout["questions"]]

    training = generate_training_pairs(per_fact=520, seed=4040, forbidden=old_questions)
    training_questions = [item["question"] for item in training]
    official_payload = build_holdout_payload(training_questions, official=True, seed=4040)
    dev_payload = build_holdout_payload(training_questions, official=False, seed=4041)
    official_questions = [item["question"] for item in official_payload["questions"]]
    text, manifest = build_identity_text(
        legacy_path=S39 / "identity_corpus.txt",
        old_holdout_questions=old_questions,
        per_fact=520,
        seed=4040,
        training_pairs=training,
        official_questions=official_questions,
    )

    corpus_questions = [question for question, _ in parse_pairs(text)]
    normalized_corpus = {normalize_question(question) for question in corpus_questions}
    official_in_corpus = [
        item["question"]
        for item in official_payload["questions"]
        if normalize_question(item["question"]) in normalized_corpus
    ]
    old_in_corpus = [question for question in old_questions if normalize_question(question) in normalized_corpus]
    old_contained = [
        question
        for question in corpus_questions
        if any(normalize_question(item) in normalize_question(question) for item in old_questions)
    ]
    if official_in_corpus:
        raise SystemExit(f"holdout officiel présent dans le corpus : {official_in_corpus}")
    if old_in_corpus:
        raise SystemExit(f"holdout S39 présent dans le corpus : {old_in_corpus}")
    if old_contained:
        raise SystemExit(f"question d'entraînement contenant le holdout S39 : {old_contained[:3]}")
    if official_payload["overlap"]["exact_question_duplicates_with_training"]:
        raise SystemExit("doublon exact entre holdout officiel et entraînement")

    per_fact = {fact: 0 for fact in FACTS}
    for item in training:
        per_fact[item["fact"]] += 1
    short = {fact: count for fact, count in per_fact.items() if count < 500}
    if short:
        raise SystemExit(f"moins de 500 formulations pour : {short}")

    corpus_path = OUT / "identity_corpus.txt"
    corpus_path.write_text(text, encoding="utf-8")
    official_path = OUT / "identity_eval_holdout_s40.json"
    official_payload["sealed_at"] = datetime.now(timezone.utc).isoformat()
    official_payload["corpus_sha256"] = manifest["sha256"]
    official_path.write_text(json.dumps(official_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    dev_path = OUT / "identity_eval_dev_s40.json"
    dev_path.write_text(json.dumps(dev_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    reference = json.loads((S39 / "identity_eval.json").read_text(encoding="utf-8"))
    reference["schema"] = "numenia.s40.identity-eval-reference/1"
    reference["note"] = (
        "Questions de référence déjà présentes dans le corpus d'entraînement : "
        "elles mesurent la restitution, pas la généralisation. Le holdout S40 "
        "est identity_eval_holdout_s40.json."
    )
    (OUT / "identity_eval.json").write_text(
        json.dumps(reference, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    tokenizer_path = OUT / "tokenizer.json"
    shutil.copyfile(S39 / "tokenizer.json", tokenizer_path)
    tokenizer_meta = json.loads((S39 / "tokenizer_meta.json").read_text(encoding="utf-8"))
    tokenizer_meta["s40_note"] = (
        "Tokenizer S39 conservé à l'identique pour que la perplexité avant/après "
        "soit mesurée sur le même vocabulaire. Aucun fichier téléchargé."
    )
    tokenizer_meta["s40_source_sha256"] = sha256_file(S39 / "tokenizer.json")
    (OUT / "tokenizer_meta.json").write_text(
        json.dumps(tokenizer_meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    manifest.update(
        {
            "official_holdout": {
                "path": str(official_path.relative_to(ROOT)),
                "sha256": sha256_file(official_path),
                "questions": len(official_payload["questions"]),
                "method": official_payload["method"],
                "sealed_at": official_payload["sealed_at"],
                "overlap": official_payload["overlap"],
            },
            "dev_holdout": {
                "path": str(dev_path.relative_to(ROOT)),
                "sha256": sha256_file(dev_path),
                "questions": len(dev_payload["questions"]),
                "method": dev_payload["method"],
            },
            "corpus": {
                "path": str(corpus_path.relative_to(ROOT)),
                "sha256": sha256_file(corpus_path),
                "bytes": corpus_path.stat().st_size,
            },
            "per_fact": per_fact,
            "old_holdout": {
                "path": str(old_holdout_path.relative_to(ROOT)),
                "sha256": sha256_file(old_holdout_path),
                "questions": len(old_questions),
                "in_corpus": len(old_in_corpus),
            },
            "checks": {
                "official_holdout_in_corpus": len(official_in_corpus),
                "old_holdout_in_corpus": len(old_in_corpus),
                "old_holdout_contained_in_training": len(old_contained),
                "exact_duplicates_official_training": official_payload["overlap"][
                    "exact_question_duplicates_with_training"
                ],
                "min_per_fact": min(per_fact.values()),
            },
            "downloaded_bytes": 0,
            "external_model_calls": 0,
        }
    )
    (OUT / "identity_generation_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "holdout_seal.json").write_text(
        json.dumps(
            {
                "schema": "numenia.s40.holdout-seal/1",
                "path": str(official_path.relative_to(ROOT)),
                "sha256": sha256_file(official_path),
                "sealed_at": official_payload["sealed_at"],
                "method": official_payload["method"],
                "questions": len(official_payload["questions"]),
                "note": (
                    "Hash figé avant l'entraînement. Le holdout officiel n'est "
                    "évalué qu'après la sélection du palier final."
                ),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "corpus": str(corpus_path),
                "bytes": corpus_path.stat().st_size,
                "pairs": manifest["questions_total"],
                "per_fact": per_fact,
                "official_holdout": str(official_path),
                "official_questions": len(official_questions),
                "official_sha256": sha256_file(official_path),
                "old_holdout_in_corpus": len(old_in_corpus),
                "old_holdout_contained_in_training": len(old_contained),
                "official_in_corpus": len(official_in_corpus),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
