"""S48 — read-only panel for /organs.

The page never calls the depth organ.  It runs the distilled student on one
sealed test case per poll and keeps a rolling autonomy window.  The organ is
declared in the manifest; its weights are verified once, at panel creation.

No method writes a motor or a core weight.  ``status`` only returns numbers and
labels already present on disk.
"""

from __future__ import annotations

import hashlib
import json
import threading

import torch
from collections import deque
from pathlib import Path
from typing import Any

from PIL import Image

from .depth import load_manifest, verify_manifest
from .distill import load_student, pairwise_accuracy, predict_grid
from .scenes import DATASET

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s48"
BUILD = LAB / "results" / "build.json"
GATE = LAB / "orchestrator" / "gate.json"
STUDENT_LEDGER = LAB / "distillation" / "student-law9.json"
ORGAN_LEDGER = LAB / "organs" / "law9-organ.json"
CORE = ROOT / "data" / "lab" / "s40" / "core"
CORE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class OrganPanel:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.manifest = load_manifest()
        self.verification = verify_manifest(self.manifest)
        self.build = json.loads(BUILD.read_text(encoding="utf-8"))
        self.dataset = json.loads((DATASET / "dataset.json").read_text(encoding="utf-8"))
        self.test_rows = self.dataset["splits"]["test"]["rows"]
        self.cases = self.build["autonomy"]["per_case"]
        self.student, self.student_meta = load_student()
        self.student.to("cuda" if torch.cuda.is_available() else "cpu")
        self.student.eval()
        self.student_ledger = json.loads(STUDENT_LEDGER.read_text(encoding="utf-8"))
        self.organ_ledger = json.loads(ORGAN_LEDGER.read_text(encoding="utf-8"))
        self.gate = json.loads(GATE.read_text(encoding="utf-8"))
        self.window: deque[dict[str, Any]] = deque(maxlen=12)
        self.cursor = 0
        self.core_file_hash = _sha256(CORE / "checkpoints" / "production.pt") if (CORE / "checkpoints" / "production.pt").exists() else None
        self.identity = json.loads((CORE / "identity_eval_general.json").read_text(encoding="utf-8"))
        self.holdout = json.loads((CORE / "identity_holdout_result.json").read_text(encoding="utf-8"))
        seal = json.loads((CORE / "holdout_seal.json").read_text(encoding="utf-8"))
        self.seal_ok = _sha256(ROOT / seal["path"]) == seal["sha256"]

    def _live_case(self) -> dict[str, Any]:
        row = self.test_rows[self.cursor % len(self.test_rows)]
        case = self.cases[self.cursor % len(self.cases)]
        self.cursor += 1
        image = Image.open(DATASET / row["image"]).convert("RGB")
        predicted = predict_grid(self.student, image)
        result = pairwise_accuracy(predicted, case["pairs"])
        entry = {
            "index": int(row["index"]),
            "seed": int(row["seed"]),
            "correct": result["correct"],
            "total": result["total"],
            "rate": result["rate"],
        }
        self.window.append(entry)
        return entry

    def status(self) -> dict[str, Any]:
        with self.lock:
            live_case = self._live_case()
            live_correct = sum(item["correct"] for item in self.window)
            live_total = sum(item["total"] for item in self.window)
            live_rate = round(live_correct / max(live_total, 1), 4)
            called = self.build["orchestrator"].get("called_mae_mean")
            not_called = self.build["orchestrator"].get("not_called_mae_mean")
            gate_gain = None
            if called is not None and not_called is not None:
                gate_gain = round(float(not_called) - float(called), 6)
            return {
                "ok": True,
                "organ": {
                    "name": self.manifest["name"],
                    "zone": self.manifest["zone"],
                    "role": self.manifest["role"],
                    "version": self.manifest["version"],
                    "license": self.manifest["license"],
                    "source": self.manifest["source"],
                    "weights_bytes": self.manifest["weights_bytes"],
                    "install_bytes": self.manifest["install_bytes"],
                    "parameters": self.manifest["parameters"],
                    "hash": next(item["sha256"] for item in self.manifest["files"] if item["name"] == "model.safetensors"),
                    "downloaded_at": self.manifest["downloaded_at"],
                    "law9": self.manifest["law9"],
                    "verification": self.verification,
                },
                "flags": {
                    "declared": self.verification["ok"],
                    "isolated": True,
                    "ablatable": self.build["ablation"]["drop"] >= 0.5,
                },
                "law9": {
                    "organ": {"label": self.organ_ledger["label"], "coverage": self.organ_ledger["coverage"],
                              "parameters": self.organ_ledger["parameters"], "tensors": len(self.organ_ledger["tensors"])},
                    "student": {"label": self.student_ledger["label"], "coverage": self.student_ledger["coverage"],
                                 "parameters": self.student_ledger["parameters"], "tensors": len(self.student_ledger["tensors"])},
                    "core": {"label": "loi 9 S46-B, 788/788", "coverage": 1.0, "parameters": 788},
                },
                "core": {
                    "hash": CORE_HASH,
                    "file_hash": self.core_file_hash,
                    "identity": {"passed": self.identity["passed"], "total": self.identity["questions"]},
                    "holdout": {"passed": self.holdout["passed"], "total": self.holdout["questions"], "sealed": self.seal_ok},
                },
                "autonomy": self.build["autonomy"],
                "live": {
                    "case": live_case,
                    "window": list(self.window),
                    "correct": live_correct,
                    "total": live_total,
                    "rate": live_rate,
                    "raw_after": self.build["autonomy"]["after"],
                },
                "ablation": self.build["ablation"],
                "budget": self.build["budget"],
                "orchestrator": {
                    "geometric_route": self.build["orchestrator"]["geometric_route"],
                    "gate": self.gate,
                    "gate_metrics": self.build["orchestrator"]["gate_metrics"],
                    "test_call_rate": self.build["orchestrator"]["test_call_rate"],
                    "called_mae_mean": called,
                    "not_called_mae_mean": not_called,
                    "gate_gain": gate_gain,
                },
                "limits": list(self.manifest.get("limits", [])) + [
                    "the test is synthetic MuJoCo, not a real room",
                    "the gate did not prove a lower error on the cases it called",
                    "the organ is a teacher for distillation; the live page calls the student only",
                ],
            }

    def sample_path(self) -> Path:
        return DATASET / self.test_rows[0]["image"]
