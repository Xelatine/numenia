#!/usr/bin/env python3
"""A4: test the pousser sign and the crouch stability on the real body.

The judge change (stable_at_end) is already in SalleSession._replay.  This
script only varies the stored linear map in memory; it never edits the branch
on disk.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

GESTURES = ROOT / "data" / "lab" / "s44" / "gestes" / "branch_s44.pt"
OUT = ROOT / "data" / "lab" / "s45" / "tests"


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-a4-"))
    branch = temporary / "gestures.pt"
    shutil.copy2(GESTURES, branch)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        scene="room",
        gesture_path=branch,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=False,
        start_thread=False,
        seed=44000,
    )
    variants = {}

    def replay(label: str, name: str, mutate=None) -> dict:
        row = session.gestes.gestures[name]
        weight = np.asarray(row["weight"], dtype=np.float64).copy()
        bias = np.asarray(row["bias"], dtype=np.float64).copy()
        alpha = float(row["alpha"])
        before = {"weight": weight.copy(), "bias": bias.copy(), "alpha": alpha}
        if mutate is not None:
            mutate(weight, bias)
        result = session._replay(name, weight=weight, bias=bias, alpha=alpha)
        session.gestes.gestures[name]["weight"] = before["weight"]
        session.gestes.gestures[name]["bias"] = before["bias"]
        session.gestes.gestures[name]["alpha"] = before["alpha"]
        row = {
            "variant": label,
            "gesture": name,
            "similarity": result["similarity"],
            "amplitude_ratio": result["amplitude_ratio"],
            "correlation": result["correlation"],
            "order_ok": result["order_ok"],
            "fell": result["fell"],
            "stable_at_end": result["stable_at_end"],
            "final_height": result["final_height"],
            "final_upright": result["final_upright"],
            "passed": result["passed"],
        }
        print(label, json.dumps(row, ensure_ascii=False), flush=True)
        return row

    for name in ("lever_bras", "saluer", "pousser", "s_accroupir"):
        variants[f"baseline_{name}"] = replay("baseline", name)

    def flip_push(weight, bias):
        weight[[4, 7]] *= -1.0
        bias[[4, 7]] *= -1.0

    variants["pousser_flip"] = replay("pousser_flip", "pousser", flip_push)

    for scale, lean in ((0.8, 0.3), (0.7, 0.4), (0.6, 0.5)):
        def crouch(weight, bias, scale=scale, lean=lean):
            weight[[12, 13, 17, 18]] *= scale
            bias[0] += lean
        variants[f"crouch_{scale}_{lean}"] = replay(f"crouch_{scale}_{lean}", "s_accroupir", crouch)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "a4_try.json").write_text(json.dumps(variants, indent=1, ensure_ascii=False), encoding="utf-8")
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
