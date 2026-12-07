#!/usr/bin/env python3
"""Reject the 10-s ARS walk candidate and restore the CPG-only walk head.

The 10-s validation selected a fast gait (2.5 m in 10 s) that falls or walks
backwards on the frozen 30-s judges (P3 0/10, P4 0/10).  The CPG alone passed
P3 8/10 and P4 10/10.  The head is zeroed, a new law-9 event records the
rejection and the retained policy, and the artifact is re-saved.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import CPG_PRESETS, MotorVisionBranch  # noqa: E402
from mycelia.robot3d.train import evaluate  # noqa: E402

BRANCH = ROOT / "data" / "lab" / "s42" / "motor" / "branch_s42.pt"


def main() -> None:
    branch = MotorVisionBranch.load(BRANCH)
    old_hash = branch.state_hash()
    rejected = branch.events.get(3, {})
    with torch.no_grad():
        branch.heads["walk"].fc.weight.zero_()
        branch.heads["walk"].fc.bias.zero_()
    branch.cpg["step"] = CPG_PRESETS["step"]
    branch.cpg["push"] = CPG_PRESETS["push"]
    branch.mode = "walk"
    code = branch.mark_skill(
        "walk",
        "marcher en 3D, CPG scriptée seule retenue après rejet ARS 10 s, sessions S42-P3/P4",
        "S42-P3/P4",
        names=["heads.walk.fc.weight", "heads.walk.fc.bias"],
        extra={
            "episodes": 0,
            "rejected_candidate": rejected,
            "rejection_reason": "P3 0/10, P4 0/10 en 30 s (le candidat ARS 10 s était 2,512 en validation 10 s)",
        },
    )
    artifact = branch.save(BRANCH, meta={"walk_policy": "CPG seule", "rejected_walk_code": 3})
    p3 = evaluate(branch, "flat", list(range(43020, 43030)), mode="walk", task="walk", seconds=30.0, threshold=1.0)
    p4 = evaluate(branch, "flat", list(range(43030, 43040)), mode="walk", task="walk", seconds=30.0, threshold=2.0)
    summary = {
        "old_state_hash": old_hash,
        "new_state_hash": branch.state_hash(),
        "artifact_sha256": artifact,
        "law9_code": code,
        "rejected_candidate": rejected,
        "P3": {"passed": p3["passed"], "total": p3["total"], "mean_distance": p3["mean_distance"], "falls": p3["falls"], "episodes": p3["episodes"]},
        "P4": {"passed": p4["passed"], "total": p4["total"], "mean_distance": p4["mean_distance"], "falls": p4["falls"], "episodes": p4["episodes"]},
        "law9": branch.validate_origins(),
    }
    (ROOT / "data" / "lab" / "s42" / "motor" / "walk_rejection.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("old_state_hash", "new_state_hash", "artifact_sha256", "law9_code")}, ensure_ascii=False))
    print("P3", p3["passed"], "/", p3["total"], "mean", p3["mean_distance"], "falls", p3["falls"])
    print("P4", p4["passed"], "/", p4["total"], "mean", p4["mean_distance"], "falls", p4["falls"])


if __name__ == "__main__":
    main()