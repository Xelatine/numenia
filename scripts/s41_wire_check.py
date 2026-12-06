#!/usr/bin/env python3
"""S41 — câbler le cerveau au corps sans le modifier.

Loads the S40 production body, measures its identity, attaches the S41 motor
branch through ``MotorCompanion``, and measures again.  The only acceptable
result is: same matter hash, same 8/8 restitution, same sealed holdout, and a
motor branch whose every parameter carries its S41 birth label.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.core.eval import evaluate_identity  # noqa: E402
from mycelia.robot.companion import MotorCompanion  # noqa: E402

CORE = ROOT / "data" / "lab" / "s40" / "core"
OUT = ROOT / "data" / "lab" / "s41" / "wire_check.json"


def main() -> dict:
    engine = CoreEngine(base_dir=CORE)
    before_hash = engine.model.all_state_hash()
    before = evaluate_identity(engine.model, engine.tokenizer, engine.identity_eval)
    companion = MotorCompanion(engine)
    attached = companion.attach()
    after_hash = engine.model.all_state_hash()
    after = evaluate_identity(engine.model, engine.tokenizer, engine.identity_eval)
    holdout = json.loads((CORE / "identity_holdout_result.json").read_text(encoding="utf-8"))

    payload = {
        "schema": "numenia.s41.wire-check/1",
        "text_hash_before": before_hash,
        "text_hash_after": after_hash,
        "text_hash_unchanged": before_hash == after_hash == companion.text_hash_at_attach,
        "identity_before": {"passed": before["passed"], "questions": before["questions"], "f1": before["mean_char_f1"]},
        "identity_after": {"passed": after["passed"], "questions": after["questions"], "f1": after["mean_char_f1"]},
        "identity_floor_ok": after["passed"] >= 8,
        "holdout": {
            "passed": holdout.get("passed"),
            "questions": holdout.get("questions"),
            "hash_current": holdout.get("model_all_state_hash") == after_hash,
        },
        "holdout_ok": holdout.get("passed") >= 6 and holdout.get("model_all_state_hash") == after_hash,
        "attach": attached,
        "branch_law9_ok": attached["law9"]["ok"],
        "birth_label_count": sum(
            count for label, count in attached["law9"]["by_label"].items() if "branche motrice S41" in label
        ),
        "branch_parameters": attached["branch_parameters"],
        "branch_state_hash": attached["branch_state_hash"],
        "note": "La branche motrice vit à côté du transformeur : aucun poids de langue n'est modifié.",
    }
    payload["ok"] = bool(
        payload["text_hash_unchanged"]
        and payload["identity_floor_ok"]
        and payload["holdout_ok"]
        and payload["branch_law9_ok"]
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return payload


if __name__ == "__main__":
    result = main()
    raise SystemExit(0 if result["ok"] else 1)
