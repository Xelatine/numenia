#!/usr/bin/env python3
"""S56 — vérification identité S40 (8/8) et holdout scellé, sans toucher au cœur."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="final")
    args = parser.parse_args()
    import torch
    from mycelia.core.eval import evaluate_identity
    from mycelia.core.model import load_checkpoint
    from mycelia.core.tokenizer import CoreTokenizer

    core = ROOT / "data" / "lab" / "s40" / "core"
    prod = core / "checkpoints" / "production.pt"
    tokenizer = CoreTokenizer(core / "tokenizer.json")
    production = load_checkpoint(prod)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    production.to(device)
    production.eval()
    core_sha = sha256_file(prod)
    model_hash = production.all_state_hash()

    reference = evaluate_identity(production, tokenizer, core / "identity_eval.json")
    holdout_path = core / "identity_eval_holdout_s40.json"
    seal_path = core / "holdout_seal.json"
    seal = json.loads(seal_path.read_text(encoding="utf-8")) if seal_path.exists() else {}
    holdout_sha = sha256_file(holdout_path) if holdout_path.exists() else None
    seal_ok = bool(seal and holdout_sha == seal.get("sha256"))
    saved_path = core / "identity_holdout_result.json"
    holdout = None
    reused = False
    if saved_path.exists():
        saved = json.loads(saved_path.read_text(encoding="utf-8"))
        if saved.get("model_all_state_hash") == model_hash:
            holdout = saved
            reused = True
        else:
            holdout = {"passed": None, "questions": 8, "stale": True,
                       "note": "résultat holdout enregistré pour un autre hash de matière : non réutilisé"}
    if holdout is None:
        holdout = evaluate_identity(production, tokenizer, holdout_path)
        reused = False

    payload = {
        "schema": "numenia.s56.identite/1",
        "session": "S56",
        "label": args.label,
        "date": datetime.now(timezone.utc).isoformat(),
        "core_file_sha256": core_sha,
        "core_hash_attendu": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e",
        "core_inchange": core_sha == "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e",
        "model_all_state_hash": model_hash,
        "restitution": {"passed": reference.get("passed"), "questions": reference.get("questions"), "floor": reference.get("floor")},
        "holdout": {"passed": holdout.get("passed"), "questions": holdout.get("questions"), "exact": holdout.get("exact"),
                    "mean_char_f1": holdout.get("mean_char_f1"), "reused": reused,
                    "seal_ok": seal_ok, "file_sha256": holdout_sha, "seal_sha256": seal.get("sha256"),
                    "stale": bool(holdout.get("stale"))},
        "ok": bool(reference.get("passed") == 8 and reference.get("questions") == 8
                   and holdout.get("passed") == 6 and holdout.get("questions") == 8
                   and seal_ok and not holdout.get("stale") and core_sha == "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"),
    }
    out_dir = ROOT / "data" / "lab" / "s56" / "verifications"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"identite_{args.label}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "data" / "lab" / "s56" / "identite.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
