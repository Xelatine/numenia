#!/usr/bin/env python3
"""S48 — build the declared depth organ, distil the student, measure autonomy.

Run from G:\\mycelia:
    PYTHONPATH=. .venv/Scripts/python.exe scripts/s48_build.py

The test split is built and sealed before this script calls the organ.  The
script never trains on test.  It writes JSON, a law-9 journal and two student
checkpoints; no weight is copied from the organ into the student.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mycelia.organs.depth import DepthOrgan, LABEL, load_manifest, verify_manifest  # noqa: E402
from mycelia.organs.distill import (  # noqa: E402
    BEFORE, JOURNAL, STUDENT, TEACH_CODE, TEACH_LABEL, load_student, make_pairs, make_student,
    pairwise_accuracy, predict_grid, save_checkpoint, train_student, write_journal,
)
from mycelia.organs.orchestrator import ErrorGate, geometric_route, image_features  # noqa: E402
from mycelia.organs.scenes import DATASET, load_manifest as load_dataset  # noqa: E402

SESSION = "S48"
RESULTS = ROOT / "data" / "lab" / "s48" / "results"
TEACHER = ROOT / "data" / "lab" / "s48" / "teacher"
DIST = ROOT / "data" / "lab" / "s48" / "distillation"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def image_path(row: dict) -> Path:
    return DATASET / row["image"]


def depth_path(row: dict) -> Path:
    return DATASET / row["depth"]


def gt_grid(depth: np.ndarray) -> list[list[float]]:
    """Independent judge: inverse metric depth, normalised per image."""
    import torch

    inverse = 1.0 / np.maximum(depth.astype(np.float32), 0.2)
    tensor = torch.tensor(inverse)[None, None]
    small = torch.nn.functional.adaptive_avg_pool2d(tensor, (12, 16))[0, 0].numpy()
    low, high = np.percentile(small, [2, 98])
    normalised = np.clip((small - low) / max(float(high - low), 1e-6), 0.0, 1.0)
    return [[round(float(value), 6) for value in row] for row in normalised]


def correlation(a: list[list[float]], b: list[list[float]]) -> float:
    return float(np.corrcoef(np.asarray(a).ravel(), np.asarray(b).ravel())[0, 1])


def teacher_call(organ: DepthOrgan, row: dict, split: str) -> dict:
    image = Image.open(image_path(row)).convert("RGB")
    output = organ.describe(image)
    return {
        "schema": "numenia.s48.teaching/1",
        "session": SESSION,
        "split": split,
        "image": row["image"],
        "image_sha256": row["image_sha256"],
        "depth_grid": output["depth_grid"],
        "zones": output["zones"],
        "nearest_zone": output["nearest_zone"],
        "output_hash": output["output_hash"],
        "latency_ms": output["latency_ms"],
        "law9": {"code": TEACH_CODE, "label": f"{TEACH_LABEL}, session {SESSION}"},
    }


def build_teacher(organ: DepthOrgan, rows: list[dict], split: str, *, limit: int | None = None) -> list[dict]:
    result = []
    subset = rows if limit is None else rows[:limit]
    for index, row in enumerate(subset):
        result.append(teacher_call(organ, row, split))
        if (index + 1) % 40 == 0:
            print(f"  organ {split}: {index + 1}/{len(subset)}", flush=True)
    return result


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def rss_bytes() -> int | None:
    try:
        output = subprocess.check_output(
            ["powershell.exe", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).WorkingSet64"],
            text=True, timeout=10,
        ).strip()
        return int(output)
    except Exception:
        return None


def main() -> int:
    started = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest = load_manifest()
    verification = verify_manifest(manifest)
    print("organ verification", verification, flush=True)
    if not verification["ok"]:
        raise SystemExit("organe refusé")

    dataset = load_dataset()
    if not dataset.get("test_sealed_before_distillation"):
        raise SystemExit("le test n'est pas scellé")
    for split in ("train", "val", "cal", "test"):
        for row in dataset["splits"][split]["rows"]:
            if sha256(image_path(row)) != row["image_sha256"]:
                raise SystemExit(f"image modifiée: {row['image']}")
    test_rows = dataset["splits"]["test"]["rows"]
    test_seal = hashlib.sha256(
        "".join(row["image_sha256"] for row in test_rows).encode("ascii")
    ).hexdigest()
    print(f"test sealed: {len(test_rows)} images, sha256 {test_seal[:16]}…", flush=True)

    # Seal the 480 questions before the organ is loaded and before any
    # gradient step.  Only the ground-truth depth and the image seeds enter
    # this manifest; the teacher never sees it until the test read.
    test_cases = []
    for row in test_rows:
        depth = np.load(depth_path(row)).astype(np.float32)
        valid = (depth > 0) & (depth < 20)
        pairs = make_pairs(depth, valid, seed=row["seed"] + 77, count=12)
        if len(pairs) != 12:
            raise SystemExit(f"paires incomplètes: {row['image']}")
        test_cases.append({"index": int(row["index"]), "seed": int(row["seed"]), "pairs": pairs})
    pairs_blob = json.dumps(test_cases, sort_keys=True, separators=(",", ":"))
    pairs_seal = hashlib.sha256(pairs_blob.encode("utf-8")).hexdigest()
    pairs_sealed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_json(RESULTS / "test_seal.json", {
        "schema": "numenia.s48.test-seal/1",
        "session": SESSION,
        "sealed_at": pairs_sealed_at,
        "test_images_sha256": test_seal,
        "pairs_sha256": pairs_seal,
        "cases": test_cases,
        "count": sum(len(case["pairs"]) for case in test_cases),
        "rule": "pairs are fixed before organ load and before any gradient step",
    })
    print(f"test pairs sealed: {sum(len(case['pairs']) for case in test_cases)} pairs, {pairs_seal[:16]}…", flush=True)

    organ = DepthOrgan().load()
    print(f"organ loaded on {organ.device} in {organ.load_ms} ms", flush=True)

    TEACHER.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)
    train_teacher = build_teacher(organ, dataset["splits"]["train"]["rows"], "train")
    val_teacher = build_teacher(organ, dataset["splits"]["val"]["rows"], "val")
    cal_teacher = build_teacher(organ, dataset["splits"]["cal"]["rows"], "cal")
    for name, rows in (("train", train_teacher), ("val", val_teacher), ("cal", cal_teacher)):
        with (TEACHER / f"{name}.jsonl").open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    # The journal is the teaching trace, not the test trace.  One line per
    # training example; each line carries the law-9 code and label.
    journal_rows = []
    for row in train_teacher:
        journal_rows.append({
            "schema": "numenia.s48.distillation/1",
            "session": SESSION,
            "organ": "depth-anything-v2-small",
            "version": manifest["version"],
            "image": row["image"],
            "image_sha256": row["image_sha256"],
            "output_hash": row["output_hash"],
            "zones": row["zones"],
            "nearest_zone": row["nearest_zone"],
            "law9": {"code": TEACH_CODE, "label": f"{TEACH_LABEL}, session {SESSION}"},
        })
    journal_sha = write_journal(journal_rows)
    print(f"journal: {len(journal_rows)} teaching lines, {journal_sha[:16]}…", flush=True)

    examples = [(Image.open(image_path(row)).convert("RGB"), row["depth_grid"]) for row in train_teacher]
    before_model = make_student(seed=48042)
    before_info = save_checkpoint(before_model, BEFORE, metadata={
        "schema": "numenia.s48.depth-student/1", "born": "local", "initialization": "random",
        "seed": 48042, "teacher": LABEL, "teacher_weights_copied": 0, "epochs": 0,
        "train_cases": 0, "law9": {"code": 22, "label": "représentation de matière née par distillation, S48"},
    })
    print(f"student before: {before_info['parameters']} parameters", flush=True)

    student, student_meta = train_student(examples, epochs=180, seed=48043, device=organ.device, model=before_model)
    student_meta["init_seed"] = 48042
    student_meta["init_checkpoint_sha256"] = before_info["sha256"]
    val_errors = []
    for row in val_teacher:
        image = Image.open(image_path(row)).convert("RGB")
        grid = predict_grid(student, image, device=organ.device)
        val_errors.append(float(np.mean(np.abs(np.asarray(grid) - np.asarray(row["depth_grid"])))))
    student_meta["validation_mse"] = round(float(np.mean(val_errors)), 6)
    after_info = save_checkpoint(student, STUDENT, metadata=student_meta)
    print(f"student after: {after_info['parameters']} parameters, sha {after_info['sha256'][:16]}…", flush=True)

    # Test is read once, after the student is frozen.  Its labels are never
    # used in a gradient step.
    test_teacher = build_teacher(organ, test_rows, "test")
    with (TEACHER / "test.jsonl").open("w", encoding="utf-8") as handle:
        for row in test_teacher:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    before_model, _ = load_student(BEFORE)
    student, _ = load_student(STUDENT)
    before_model = before_model.to(organ.device).eval()
    student = student.to(organ.device).eval()

    per_case = []
    for row, teacher, sealed in zip(test_rows, test_teacher, test_cases):
        image = Image.open(image_path(row)).convert("RGB")
        pairs = sealed["pairs"]
        predicted_before = predict_grid(before_model, image, device=organ.device)
        predicted_after = predict_grid(student, image, device=organ.device)
        teacher_grid = teacher["depth_grid"]
        before_mae = float(np.mean(np.abs(np.asarray(predicted_before) - np.asarray(teacher_grid))))
        after_mae = float(np.mean(np.abs(np.asarray(predicted_after) - np.asarray(teacher_grid))))
        per_case.append({
            "index": row["index"], "seed": row["seed"], "pairs": pairs,
            "before": pairwise_accuracy(predicted_before, pairs),
            "after": pairwise_accuracy(predicted_after, pairs),
            "teacher": pairwise_accuracy(teacher_grid, pairs),
            "before_mae": round(before_mae, 6), "after_mae": round(after_mae, 6),
            "features": image_features(image, predicted_after),
        })

    def pooled(key: str) -> dict:
        correct = sum(case[key]["correct"] for case in per_case)
        total = sum(case[key]["total"] for case in per_case)
        return {"correct": correct, "total": total, "rate": round(correct / max(total, 1), 4)}

    autonomy = {
        "task": "depth order: for 12 pixel pairs per image (ground-truth ratio >= 1.4), the closer point must get the larger predicted nearness; student alone, no organ call",
        "test_cases": len(per_case),
        "test_pairs": sum(case["after"]["total"] for case in per_case),
        "before": pooled("before"),
        "after": pooled("after"),
        "teacher": pooled("teacher"),
        "mae_before": round(float(np.mean([case["before_mae"] for case in per_case])), 6),
        "mae_after": round(float(np.mean([case["after_mae"] for case in per_case])), 6),
        "gain": round(pooled("after")["rate"] - pooled("before")["rate"], 4),
        "per_case": per_case,
    }
    print("autonomy", {key: autonomy[key] for key in ("before", "after", "teacher", "mae_before", "mae_after")}, flush=True)

    # Ablation: blur destroys the high-frequency structure the organ needs.
    ablation_cases = []
    for row in test_rows[:20]:
        depth = np.load(depth_path(row)).astype(np.float32)
        truth = gt_grid(depth)
        image = Image.open(image_path(row)).convert("RGB")
        clean = organ.describe(image)["depth_grid"]
        blurred = organ.describe(image.filter(ImageFilter.GaussianBlur(25)))["depth_grid"]
        ablation_cases.append({
            "index": row["index"],
            "clean_correlation": round(correlation(clean, truth), 4),
            "blurred_correlation": round(correlation(blurred, truth), 4),
        })
    clean_mean = float(np.mean([case["clean_correlation"] for case in ablation_cases]))
    blur_mean = float(np.mean([case["blurred_correlation"] for case in ablation_cases]))
    ablation = {
        "organ": "depth-anything-v2-small",
        "corruption": "Gaussian blur radius 25 on the RGB input",
        "cases": len(ablation_cases),
        "clean_correlation_mean": round(clean_mean, 4),
        "blurred_correlation_mean": round(blur_mean, 4),
        "drop": round(clean_mean - blur_mean, 4),
        "per_case": ablation_cases,
        "judge": "MuJoCo inverse metric depth, 12x16 grid, per-image normalisation",
    }

    # Learned call gate: predict the student's grid error from its own
    # uncertainty and the image statistics.  It never decides the action.
    cal_rows = cal_teacher
    cal_examples = []
    for row in cal_rows:
        image = Image.open(image_path(row)).convert("RGB")
        grid = predict_grid(student, image, device=organ.device)
        error = float(np.mean(np.abs(np.asarray(grid) - np.asarray(row["depth_grid"]))))
        cal_examples.append((image_features(image, grid), error))
    gate = ErrorGate.fit(cal_examples)
    gate_metrics = gate.metrics(cal_examples)
    test_gate_rows = []
    for case, row in zip(per_case, test_rows):
        predicted_error = gate.predict(case["features"])
        test_gate_rows.append({
            "index": row["index"], "predicted_error": round(predicted_error, 6),
            "actual_mae": case["after_mae"], "call": bool(gate.should_call(case["features"])),
        })
    called = [row["actual_mae"] for row in test_gate_rows if row["call"]]
    not_called = [row["actual_mae"] for row in test_gate_rows if not row["call"]]
    cal_call_rate = float(np.mean([gate.should_call(features) for features, _ in cal_examples]))
    gate.save(r2=gate_metrics["r2"], cases=len(cal_examples), call_rate=cal_call_rate)
    gate_state = json.loads((ROOT / "data" / "lab" / "s48" / "orchestrator" / "gate.json").read_text(encoding="utf-8"))

    budget = organ.budget(Image.open(image_path(test_rows[0])).convert("RGB"), repeats=5)
    budget["rss_bytes"] = rss_bytes()
    budget["phase3_budget_gb"] = {"low": 15, "high": 40}
    budget["disk_share_of_low_budget"] = round(budget["install_bytes"] / (15 * 1024 ** 3), 6)
    budget["vram_share_note"] = "VRAM is measured, not counted in the 15-40 GB disk budget"

    result = {
        "schema": "numenia.s48.build/1",
        "session": SESSION,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_s": round(time.perf_counter() - started, 3),
        "dataset": {
            "path": str(DATASET.relative_to(ROOT)).replace("\\", "/"),
            "manifest_sha256": sha256(DATASET / "dataset.json"),
            "split_counts": {key: dataset["splits"][key]["count"] for key in dataset["splits"]},
            "test_seed": dataset["splits"]["test"]["seed"],
            "test_sealed_sha256": test_seal,
            "test_pairs_seal_sha256": pairs_seal,
            "test_pairs_sealed_at": pairs_sealed_at,
            "test_sealed_before_distillation": True,
        },
        "organ": {
            "name": manifest["name"], "version": manifest["version"], "license": manifest["license"]["spdx"],
            "weights_sha256": next(item["sha256"] for item in manifest["files"] if item["name"] == "model.safetensors"),
            "weights_bytes": manifest["weights_bytes"], "install_bytes": manifest["install_bytes"],
            "parameters": manifest["parameters"], "verification": verification,
            "law9": manifest["law9"],
        },
        "distillation": {
            "train_cases": len(examples), "epochs": student_meta["epochs"],
            "final_train_mse": student_meta["final_train_mse"],
            "validation_mse": student_meta["validation_mse"],
            "init_seed": student_meta["init_seed"],
            "init_checkpoint_sha256": student_meta["init_checkpoint_sha256"],
            "student_parameters": after_info["parameters"],
            "before_sha256": before_info["sha256"], "after_sha256": after_info["sha256"],
            "teacher_weights_copied": 0,
            "journal_lines": len(journal_rows), "journal_sha256": journal_sha,
        },
        "autonomy": autonomy,
        "ablation": ablation,
        "orchestrator": {
            "geometric_route": geometric_route({"type": "image.rgb", "intent": "observer"}),
            "gate": gate_state,
            "gate_metrics": gate_metrics,
            "test_call_rate": round(float(np.mean([row["call"] for row in test_gate_rows])), 4),
            "called_cases": len(called), "called_mae_mean": round(float(np.mean(called)), 6) if called else None,
            "not_called_mae_mean": round(float(np.mean(not_called)), 6) if not_called else None,
            "per_case": test_gate_rows,
        },
        "budget": budget,
    }
    write_json(RESULTS / "build.json", result)
    print(json.dumps({key: result[key] for key in ("autonomy", "ablation", "budget")}, indent=1)[:5000])
    print("wrote", RESULTS / "build.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
