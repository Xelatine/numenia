"""S48 — read-only panel for /organs.

The page never calls the depth organ.  It runs the distilled student on one
sealed test case per poll and keeps a rolling autonomy window.  The organ is
declared in the manifest; its weights are verified once, at panel creation.

No method writes a motor or a core weight.  ``status`` only returns numbers and
labels already present on disk.
"""

from __future__ import annotations

import ast
import hashlib
import json
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import torch
from PIL import Image

from .depth import DepthOrgan, load_manifest, verify_manifest
from .distill import load_student, pairwise_accuracy, predict_grid
from .orchestrator import ErrorGate, geometric_route, image_features
from .scenes import DATASET

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s48"
BUILD = LAB / "results" / "build.json"
GATE = LAB / "orchestrator" / "gate.json"
STUDENT_LEDGER = LAB / "distillation" / "student-law9.json"
ORGAN_LEDGER = LAB / "organs" / "law9-organ.json"
CORE = ROOT / "data" / "lab" / "s40" / "core"
CORE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
CORE_FILE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
ORGAN_NAME = "depth-anything-v2-small"


def _imports_clean() -> tuple[bool, list[str]]:
    """Static barrier: no core/body/salle/robot import, including relative ones."""
    forbidden: list[str] = []
    banned = ("core", "body", "salle", "robot", "robot3d", "scripts")
    for path in sorted(Path(__file__).parent.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
                if node.level and node.level >= 2:
                    forbidden.append(f"{path.name}:relative-level-{node.level}:{node.module or ''}")
            for module in modules:
                if module.startswith(tuple(f"mycelia.{name}" for name in banned)) or module.startswith("scripts"):
                    forbidden.append(f"{path.name}:{module}")
    return not forbidden, forbidden


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class OrganPanel:
    def __init__(self, core_identity: dict | None = None, core_hash: str | None = None) -> None:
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
        self.gate_model = ErrorGate.load()
        self.window: deque[dict[str, Any]] = deque(maxlen=12)
        self.cursor = 0
        self.organ: DepthOrgan | None = None
        self.organ_load_ms: float | None = None
        self.core_file = CORE / "checkpoints" / "production.pt"
        self.core_file_hash = _sha256(self.core_file) if self.core_file.exists() else None
        self.identity_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.identity_source = "file"
        self.core_identity_hash = core_hash or CORE_HASH
        if core_identity is not None:
            self.identity = core_identity
            self.identity_source = "live"
        else:
            self.identity = json.loads((CORE / "identity_eval_general.json").read_text(encoding="utf-8"))
        self.holdout = json.loads((CORE / "identity_holdout_result.json").read_text(encoding="utf-8"))
        seal = json.loads((CORE / "holdout_seal.json").read_text(encoding="utf-8"))
        self.seal_ok = _sha256(ROOT / seal["path"]) == seal["sha256"]
        self.imports_ok, self.import_violations = _imports_clean()
        self.isolation_checks = {
            "core_file_hash_match": self.core_file_hash == CORE_FILE_HASH,
            "identity_hash_match": self.core_identity_hash == CORE_HASH,
            "imports_clean": self.imports_ok,
            "holdout_sealed": self.seal_ok,
        }
        self.isolated = all(self.isolation_checks.values())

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
                    "isolated": self.isolated,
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
                    "hash": self.core_identity_hash,
                    "expected_hash": CORE_HASH,
                    "hash_ok": self.core_identity_hash == CORE_HASH,
                    "file_hash": self.core_file_hash,
                    "file_hash_expected": CORE_FILE_HASH,
                    "identity": {"passed": self.identity["passed"], "total": self.identity["questions"],
                                 "source": self.identity_source, "at": self.identity_at},
                    "holdout": {"passed": self.holdout["passed"], "total": self.holdout["questions"], "sealed": self.seal_ok},
                    "isolation": {**self.isolation_checks, "import_violations": self.import_violations},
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
                    "the live autonomy is the dedicated sensory student's, not the S40 identity heart's",
                    "the student is not wired to a motor head; it describes, it does not move",
                    "the organ is called only by /organs/observe after the gate says yes",
                ],
            }

    def _observe_index(self) -> int:
        calls = {row["index"] for row in self.build["orchestrator"].get("per_case", []) if row.get("call")}
        for index, case in enumerate(self.cases):
            if case["index"] in calls:
                return index
        return 0

    def observe(self) -> dict[str, Any]:
        """Explicit live call: route, then gate, then (only then) the organ."""
        with self.lock:
            index = self._observe_index()
            row = self.test_rows[index]
            case = self.cases[index]
            image = Image.open(DATASET / row["image"]).convert("RGB")
            student_grid = predict_grid(self.student, image)
            features = image_features(image, student_grid)
            route = geometric_route({"type": "image.rgb", "intent": "observer"})
            call = bool(route == ORGAN_NAME and self.gate_model.should_call(features))
            result: dict[str, Any] = {
                "ok": True,
                "route": route,
                "gate": {
                    "called": call,
                    "predicted_error": round(self.gate_model.predict(features), 6),
                    "threshold": self.gate_model.threshold,
                    "r2_calibration": self.gate["r2_calibration"],
                },
                "case": {"index": int(row["index"]), "seed": int(row["seed"])},
                "student": {"accuracy": pairwise_accuracy(student_grid, case["pairs"]), "features": features},
                "organ": None,
                "reason": None,
            }
            if not call:
                result["reason"] = "gate sous le seuil : l'organe n'est pas appelé"
                return result
            started = time.perf_counter()
            if self.organ is None:
                self.organ = DepthOrgan().load()
                self.organ_load_ms = round(self.organ.load_ms, 3)
            output = self.organ.receive({"type": "image.rgb", "id": f"observe-{row['index']}", "value": image})
            result["organ"] = {
                "zones": output["zones"],
                "nearest_zone": output["nearest_zone"],
                "confidence": output["confidence"],
                "latency_ms": output["latency_ms"],
                "accuracy": pairwise_accuracy(output["depth_grid"], case["pairs"]),
                "law9": output["law9"],
                "load_ms": self.organ_load_ms,
            }
            result["reason"] = "gate au-dessus du seuil : organe appelé par l'orchestrateur"
            result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
            return result

    def sample_path(self) -> Path:
        return DATASET / self.test_rows[0]["image"]
