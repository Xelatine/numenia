#!/usr/bin/env python3
"""S40 v2 — élargit le corpus d'identité sans rouvrir le holdout scellé.

La première passe (520 formulations/fait) a montré 8/8 en restitution mais
4/8 sur le holdout de développement. Le défaut n'était pas le nombre de paires
mais l'absence de **cadres situationnels** dans la méthode A : le modèle
apprenait des débuts de phrase, pas à isoler la question. Cette passe ajoute
des cadres distincts de la méthode B, des variantes de noyaux, et garantit que
chaque noyau nu est vu. Elle ne régénère **jamais** le holdout officiel : le
fichier scellé et son hash sont vérifiés avant et après.

Aucun réseau, aucun modèle externe, aucun octet téléchargé.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.s40_identity import (  # noqa: E402
    FACTS,
    build_identity_text,
    generate_training_pairs,
    normalize_question,
    parse_pairs,
)

S39 = ROOT / "data" / "lab" / "s39" / "core"
OUT = ROOT / "data" / "lab" / "s40" / "core"
PER_FACT = 800


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def questions(path: Path) -> list[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [item["question"] for item in payload["questions"]]


def main() -> None:
    official_path = OUT / "identity_eval_holdout_s40.json"
    dev_path = OUT / "identity_eval_dev_s40.json"
    seal_path = OUT / "holdout_seal.json"
    seal = json.loads(seal_path.read_text(encoding="utf-8"))
    sealed_hash = seal["sha256"]
    before = sha256_file(official_path)
    if before != sealed_hash:
        raise SystemExit(f"holdout officiel modifié avant la passe : {before} != {sealed_hash}")

    old_questions = questions(S39 / "identity_eval_holdout.json")
    official_questions = questions(official_path)
    dev_questions = questions(dev_path)
    forbidden = old_questions + official_questions + dev_questions

    training = generate_training_pairs(per_fact=PER_FACT, seed=4040, forbidden=forbidden)
    text, manifest = build_identity_text(
        legacy_path=S39 / "identity_corpus.txt",
        old_holdout_questions=old_questions,
        per_fact=PER_FACT,
        seed=4040,
        training_pairs=training,
        official_questions=official_questions,
    )
    manifest["method"] = (
        "A v2 — 40 questions sources par fait, 36 préfixes (20 méta + 16 "
        "situationnels distincts de la méthode B), 12 suffixes, noyaux nus "
        "garantis, déduplication, tirage déterministe graine 4040, cible "
        f"{PER_FACT} formulations par fait."
    )
    manifest["situational_prefixes"] = 16
    manifest["holdout_unchanged"] = {
        "sha256_before": before,
        "sha256_after": sha256_file(official_path),
        "sealed_sha256": sealed_hash,
    }
    manifest["dev_questions_blocked"] = len(dev_questions)

    corpus_questions = [question for question, _ in parse_pairs(text)]
    normalized = {normalize_question(question) for question in corpus_questions}
    official_in = [q for q in official_questions if normalize_question(q) in normalized]
    dev_in = [q for q in dev_questions if normalize_question(q) in normalized]
    old_in = [q for q in old_questions if normalize_question(q) in normalized]
    old_contained = [
        question
        for question in corpus_questions
        if any(normalize_question(item) in normalize_question(question) for item in old_questions)
    ]
    per_fact = {fact: 0 for fact in FACTS}
    for item in training:
        per_fact[item["fact"]] += 1
    short = {fact: count for fact, count in per_fact.items() if count < 500}
    if official_in or dev_in or old_in or old_contained:
        raise SystemExit(
            f"contamination : official={official_in} dev={dev_in} old={old_in} "
            f"old_contained={old_contained[:2]}"
        )
    if short:
        raise SystemExit(f"moins de 500 formulations pour : {short}")

    corpus_path = OUT / "identity_corpus.txt"
    corpus_path.write_text(text, encoding="utf-8")
    # One canonical representation: the bytes actually written (CRLF on
    # Windows).  The top-level fields and the corpus block must agree, or the
    # manifest publishes two hashes for the same file.
    corpus_sha256 = sha256_file(corpus_path)
    corpus_bytes = corpus_path.stat().st_size
    manifest.update(
        {
            "schema": "numenia.s40.identity-corpus/2",
            "sha256": corpus_sha256,
            "bytes": corpus_bytes,
            "corpus": {
                "path": str(corpus_path.relative_to(ROOT)),
                "sha256": corpus_sha256,
                "bytes": corpus_bytes,
            },
            "per_fact": per_fact,
            "checks": {
                "official_holdout_in_corpus": len(official_in),
                "dev_holdout_in_corpus": len(dev_in),
                "old_holdout_in_corpus": len(old_in),
                "old_holdout_contained_in_training": len(old_contained),
                "min_per_fact": min(per_fact.values()),
            },
        }
    )
    (OUT / "identity_generation_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    after = sha256_file(official_path)
    if after != sealed_hash:
        raise SystemExit(f"holdout officiel modifié par la passe : {after} != {sealed_hash}")
    print(
        json.dumps(
            {
                "corpus": str(corpus_path),
                "bytes": corpus_path.stat().st_size,
                "pairs": len(corpus_questions),
                "per_fact": per_fact,
                "official_holdout_sha256": after,
                "official_in_corpus": len(official_in),
                "dev_in_corpus": len(dev_in),
                "old_in_corpus": len(old_in),
                "old_contained": len(old_contained),
                "holdout_unchanged": after == sealed_hash,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
