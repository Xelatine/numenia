#!/usr/bin/env python3
"""S60 — vérification identité S40 (8/8) et holdout scellé, sans toucher au cœur.

Écrit uniquement dans data/lab/s60/identite.json (les artefacts S56 restent intacts).
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
MATIERE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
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
            holdout = {"passed": None, "questions": 8, "stale": True, "note": "résultat holdout enregistré pour un autre hash de matière : non réutilisé"}
    if holdout is None:
        holdout = evaluate_identity(production, tokenizer, holdout_path)
        reused = False

    ok = bool(
        reference.get("passed") == 8
        and reference.get("questions") == 8
        and holdout.get("passed") == 6
        and holdout.get("questions") == 8
        and seal_ok
        and not holdout.get("stale")
        and core_sha == CORE_HASH
        and model_hash == MATIERE_HASH
    )
    payload = {
        "schema": "numenia.s60.identite/1",
        "session": "S60",
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "core_file_sha256": core_sha,
        "core_hash_attendu": CORE_HASH,
        "core_inchange": core_sha == CORE_HASH,
        "matiere_hash": model_hash,
        "matiere_attendue": MATIERE_HASH,
        "matiere_inchangee": model_hash == MATIERE_HASH,
        "restitution": {"passed": reference.get("passed"), "questions": reference.get("questions"), "floor": reference.get("floor")},
        "holdout": {
            "passed": holdout.get("passed"),
            "questions": holdout.get("questions"),
            "exact": holdout.get("exact"),
            "mean_char_f1": holdout.get("mean_char_f1"),
            "reused": reused,
            "seal_ok": seal_ok,
            "file_sha256": holdout_sha,
            "seal_sha256": seal.get("sha256"),
            "stale": bool(holdout.get("stale")),
        },
        "ok": ok,
    }
    out = ROOT / "data" / "lab" / "s60" / "identite.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"identite S60 : restitution {reference.get('passed')}/8, holdout {holdout.get('passed')}/8, core ok={core_sha == CORE_HASH}, matiere ok={model_hash == MATIERE_HASH}, ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
