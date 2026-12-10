#!/usr/bin/env python3
"""A4: re-measure the jacobian on the S44 body and re-learn the four gestures.

The old branch reuses an S44 jacobian that was not re-measured after the final
body change.  This run probes the twenty servos again, rebuilds the linear
maps, replays every gesture and applies the new stable_at_end judge.  The
resulting branch is written to data/lab/s45/gestes/branch_s45.pt; the S44 file
is left untouched.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

GESTURES = ROOT / "data" / "lab" / "s44" / "gestes" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45"


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-a4-relearn-"))
    branch = temporary / "gestures.pt"
    shutil.copy2(GESTURES, branch)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        scene="room",
        gesture_path=branch,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=False,
        start_thread=True,
        seed=44000,
    )
    # Force a fresh probe of the current body, then rebuild every map.
    session.gestes.jacobian = None
    result = session.learn_all()
    jacobian = session.jacobian_meta
    rows = {}
    for name, row in result["gestures"].items():
        measured = row["imitation"]["measured"]
        rows[name] = {
            "similarity": measured["similarity"],
            "amplitude_ratio": measured["amplitude_ratio"],
            "correlation": measured["correlation"],
            "order_ok": measured["order_ok"],
            "fell": measured["fell"],
            "stable_at_end": measured["stable_at_end"],
            "final_height": measured["final_height"],
            "final_upright": measured["final_upright"],
            "passed": measured["passed"],
        }
    payload = {
        "session": "S45",
        "source_branch": str(GESTURES),
        "jacobian": jacobian,
        "successes": result["successes"],
        "failure": result["failure"],
        "target": result["target"],
        "rows": rows,
        "new_hash": session.gestes.state_hash(),
        "parameters": session.gestes.parameter_count(),
        "law9": session.gestes.validate_origins(),
    }
    (OUT / "tests" / "a4_relearn.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "gestes").mkdir(parents=True, exist_ok=True)
    shutil.copy2(branch, OUT / "gestes" / "branch_s45.pt")
    print(json.dumps(payload, indent=1, ensure_ascii=False))
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
