"""Planchers S40 : la restitution et le holdout doivent rester ceux du corps S40.

The motor branch lives beside the transformer.  After every S41 step this
helper reloads the production text body, measures the eight reference identity
questions again and checks that the sealed holdout result still describes the
current matter hash.  A failure is reported as a failure, never smoothed.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "data" / "lab" / "s40" / "core"
JOURNAL = ROOT / "data" / "lab" / "s41" / "floors.jsonl"


def check_floors(stage: str, *, write: bool = True) -> dict:
    from mycelia.core.chat import CoreEngine
    from mycelia.core.eval import evaluate_identity

    engine = CoreEngine(base_dir=CORE)
    identity = evaluate_identity(engine.model, engine.tokenizer, engine.identity_eval)
    holdout = json.loads((CORE / "identity_holdout_result.json").read_text(encoding="utf-8"))
    current = engine.model.all_state_hash()
    record = {
        "at": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "restitution_passed": identity["passed"],
        "restitution_questions": identity["questions"],
        "restitution_floor_ok": identity["passed"] >= 8,
        "holdout_passed": holdout.get("passed"),
        "holdout_questions": holdout.get("questions"),
        "holdout_hash_current": holdout.get("model_all_state_hash") == current,
        "model_all_state_hash": current,
        # Same count as /health: count_parameters(), which includes the law-9
        # origin buffers; the verdict and health.json quote this exact number.
        "text_parameters": engine.model.count_parameters(),
    }
    record["ok"] = bool(
        record["restitution_floor_ok"]
        and record["holdout_hash_current"]
        and (record["holdout_passed"] or 0) >= 6
    )
    if write:
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


if __name__ == "__main__":
    print(json.dumps(check_floors("manuel"), indent=2, ensure_ascii=False))
