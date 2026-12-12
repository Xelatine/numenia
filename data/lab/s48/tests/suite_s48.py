#!/usr/bin/env python3
"""S48 — T48-R1..R7.  Run from G:\\mycelia with PYTHONPATH=."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from mycelia.organs.depth import DepthOrgan, verify_manifest  # noqa: E402
from mycelia.organs.distill import load_student  # noqa: E402
from mycelia.organs.scenes import DATASET  # noqa: E402

LAB = ROOT / "data" / "lab" / "s48"
BUILD = LAB / "results" / "build.json"
CORE = ROOT / "data" / "lab" / "s40" / "core"
ORGAN_DIR = ROOT / "mycelia" / "organs"
MEMORY = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
POLICY = ROOT / "data" / "lab" / "s46b" / "policy"
ACTIVE = ("go2_debout", "go2_avant", "go2_virage", "go2_arriere", "panda_reach")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def gt_grid(depth: np.ndarray) -> list[list[float]]:
    import torch

    inverse = 1.0 / np.maximum(depth.astype(np.float32), 0.2)
    tensor = torch.tensor(inverse)[None, None]
    small = torch.nn.functional.adaptive_avg_pool2d(tensor, (12, 16))[0, 0].numpy()
    low, high = np.percentile(small, [2, 98])
    normalised = np.clip((small - low) / max(float(high - low), 1e-6), 0.0, 1.0)
    return [[float(value) for value in row] for row in normalised]


def corr(a, b) -> float:
    return float(np.corrcoef(np.asarray(a).ravel(), np.asarray(b).ravel())[0, 1])


def r1_constitution() -> dict:
    acte = (LAB / "acte-fondateur.md").read_text(encoding="utf-8")
    lois = (ROOT / "data" / "lab" / "LOIS-NUMENIA.md").read_text(encoding="utf-8")
    library = (ROOT / "mycelia" / "body" / "library.html").read_text(encoding="utf-8")
    old = "0 octet de poids d'IA téléchargé"
    new = "0 poids NON DÉCLARÉ"
    checks = {
        "ancienne_loi": old in acte,
        "nouvelle_loi": new in acte,
        "date": "12 décembre 2026" in acte,
        "ratification": "Ratification" in acte and "ordre de mission S48" in acte,
        "trois_portes": all(word in acte for word in ("DÉCLARÉ", "ISOLÉ", "ABLATABLE")),
        "stop_sans_ratification": "STOP" in acte,
        "loi_26": "Loi 26" in lois and new in lois,
        "ui_non_declare": "0 poids d'IA non déclaré" in library,
        "histoire_ancienne_conservee": "0 octet téléchargé" in (ROOT / "mycelia" / "verdicts_s40.md").read_text(encoding="utf-8"),
        "identite_verrou": "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b" in acte,
    }
    return {"ok": all(checks.values()), "checks": checks}


def r2_organ() -> dict:
    manifest = read_json(LAB / "organs" / "manifest.json")
    verification = verify_manifest(manifest)
    organ_law = read_json(LAB / "organs" / "law9-organ.json")
    student_law = read_json(LAB / "distillation" / "student-law9.json")
    weights = next(item for item in manifest["files"] if item["name"] == "model.safetensors")

    forbidden = []
    for path in sorted(ORGAN_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
                if node.level and node.level >= 2:
                    forbidden.append(f"{path.name}:relative-level-{node.level}:{node.module or ''}")
            for name in names:
                if name.startswith(("mycelia.core", "mycelia.body", "mycelia.salle", "mycelia.robot", "scripts")):
                    forbidden.append(f"{path.name}:{name}")

    code = (
        "import sys\n"
        "import mycelia.organs.depth\n"
        "import mycelia.organs.distill\n"
        "print('core_loaded=' + str('mycelia.core' in sys.modules))\n"
    )
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    probe = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
    core_isolated = "core_loaded=False" in probe.stdout and probe.returncode == 0

    core_file = CORE / "checkpoints" / "production.pt"
    before = sha256(core_file)
    model_files = {path: sha256(path) for path in (ROOT / "data" / "models" / "s48").glob("*") if path.is_file()}
    image = Image.open(DATASET / read_json(DATASET / "dataset.json")["splits"]["test"]["rows"][0]["image"]).convert("RGB")
    organ = DepthOrgan().load()
    output = organ.receive({"type": "image.rgb", "id": "test-frame", "value": image})
    after = sha256(core_file)
    files_unchanged = model_files == {path: sha256(path) for path in model_files}
    network_probe = subprocess.run(
        [sys.executable, "-c", (
            "import socket\n"
            "def denied(*a, **k): raise RuntimeError('network blocked by test')\n"
            "socket.create_connection = denied\n"
            "socket.socket.connect = denied\n"
            "import mycelia.organs.depth as d\n"
            "o = d.DepthOrgan().load()\n"
            "from PIL import Image\n"
            "im = Image.open(r'" + str(DATASET / read_json(DATASET / 'dataset.json')['splits']['test']['rows'][0]['image']).replace(chr(92), '/') + "').convert('RGB')\n"
            "out = o.describe(im)\n"
            "print('network_free', out['output_type'])\n"
        )],
        cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1"),
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
    )
    network_free = network_probe.returncode == 0 and "network_free depth.sides/1" in network_probe.stdout
    schema_ok = not ({"motor", "motors", "target", "joint", "named_inputs", "action"} & set(output))
    try:
        organ.receive({"type": "motor", "id": "FL_thigh", "value": 1.0})
        refusal = False
    except (TypeError, ValueError):
        refusal = True
    checks = {
        "manifest": verification["ok"],
        "hash": weights["sha256"] == "3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70",
        "bytes": weights["bytes"] == 99173660 and manifest["install_bytes"] == 99179785,
        "licence": manifest["license"]["spdx"] == "Apache-2.0",
        "law9_organ": organ_law["coverage"] == 1.0 and organ_law["parameters"] == manifest["parameters"] == 24785089 and len(organ_law["tensors"]) == 287,
        "law9_student": student_law["coverage"] == 1.0 and student_law["code"] == 22,
        "imports_isoles": not forbidden,
        "processus_isole": core_isolated,
        "schema_ferme": schema_ok and output["output_type"] == "depth.sides/1",
        "entree_moteur_refusee": refusal,
        "coeur_inchange": before == after,
        "organe_ecrit_rien": output.get("writes") == [] and files_unchanged,
        "sans_reseau": network_free,
    }
    return {"ok": all(checks.values()), "checks": checks,
            "forbidden": forbidden, "probe": (probe.stdout or "").strip(), "network_probe": ((network_probe.stdout or "") + (network_probe.stderr or ""))[-300:],
            "core_before": before, "core_after": after, "files_unchanged": files_unchanged,
            "output_keys": sorted(output), "latency_ms": output["latency_ms"]}


def r3_ablation() -> dict:
    build = read_json(BUILD)
    cases = build["ablation"]["per_case"][:2]
    organ = DepthOrgan().load()
    rerun = []
    for case in cases:
        row = read_json(DATASET / "dataset.json")["splits"]["test"]["rows"][case["index"]]
        image = Image.open(DATASET / row["image"]).convert("RGB")
        truth = gt_grid(np.load(DATASET / row["depth"]).astype(np.float32))
        clean = corr(organ.describe(image)["depth_grid"], truth)
        blurred = corr(organ.describe(image.filter(ImageFilter.GaussianBlur(25)))["depth_grid"], truth)
        rerun.append({"index": case["index"], "clean": round(clean, 4), "blurred": round(blurred, 4), "drop": round(clean - blurred, 4)})
    checks = {
        "drop_public": build["ablation"]["drop"] >= 0.5,
        "clean_public": build["ablation"]["clean_correlation_mean"] >= 0.8,
        "blurred_public": build["ablation"]["blurred_correlation_mean"] <= 0.25,
        "rerun_effective": all(item["drop"] >= 0.3 and item["clean"] >= 0.8 for item in rerun),
        "cases": build["ablation"]["cases"] >= 20,
    }
    return {"ok": all(checks.values()), "checks": checks, "rerun": rerun,
            "public": {key: build["ablation"][key] for key in ("clean_correlation_mean", "blurred_correlation_mean", "drop")}}


def r4_identity() -> dict:
    from mycelia.core.chat import CoreEngine
    from mycelia.core.eval import evaluate_identity

    engine = CoreEngine(base_dir=CORE)
    identity = evaluate_identity(engine.model, engine.tokenizer, CORE / "identity_eval.json")
    status = engine.status()
    holdout = read_json(CORE / "identity_holdout_result.json")
    seal = read_json(CORE / "holdout_seal.json")
    seal_ok = sha256(ROOT / seal["path"]) == seal["sha256"]
    checks = {
        "restitution_8_8": identity["passed"] == 8 and identity["questions"] == 8 and identity["floor"] == 1.0,
        "hash_c909": status["model_hash"] == "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b",
        "holdout_6_8": holdout["passed"] == 6 and holdout["questions"] == 8,
        "sceau": seal_ok,
        "pas_de_system_prompt": identity.get("no_system_prompt") is True,
    }
    return {"ok": all(checks.values()), "checks": checks,
            "identity": {key: identity[key] for key in ("passed", "questions", "floor", "exact", "mean_char_f1")},
            "model_hash": status["model_hash"], "holdout_seal": seal["sha256"]}


def r5_distillation() -> dict:
    build = read_json(BUILD)
    autonomy = build["autonomy"]
    journal = [json.loads(line) for line in (LAB / "distillation" / "journal.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    train_hashes = {row["image_sha256"] for row in journal}
    test_hashes = {row["image_sha256"] for row in read_json(DATASET / "dataset.json")["splits"]["test"]["rows"]}
    student = read_json(LAB / "distillation" / "student-law9.json")
    seal = read_json(LAB / "results" / "test_seal.json")
    sealed_pairs = [case["pairs"] for case in seal["cases"]]
    evaluated_pairs = [case["pairs"] for case in autonomy["per_case"]]
    before_path = ROOT / "data" / "models" / "s48" / "depth_student_before.pt"
    after_path = ROOT / "data" / "models" / "s48" / "depth_student.pt"
    model, metadata = load_student()
    digest = sha256(after_path)
    checks = {
        "test_scelle": read_json(DATASET / "dataset.json")["test_sealed_before_distillation"] is True,
        "paires_scellees": seal["pairs_sha256"] == build["dataset"]["test_pairs_seal_sha256"] and seal["count"] == 480,
        "paires_identiques": sealed_pairs == evaluated_pairs,
        "sceau_avant_eleve": (LAB / "results" / "test_seal.json").stat().st_mtime <= before_path.stat().st_mtime,
        "meme_initialisation": build["distillation"]["init_checkpoint_sha256"] == build["distillation"]["before_sha256"]
            and build["distillation"]["init_seed"] == 48042,
        "test_absent_du_journal": not (train_hashes & test_hashes),
        "autonomie_baisse_avant": autonomy["after"]["rate"] > autonomy["before"]["rate"] + 0.2,
        "autonomie_haute": autonomy["after"]["rate"] >= 0.8,
        "paires": autonomy["test_pairs"] >= 400,
        "journal_120": len(journal) == 120,
        "journal_law9": all(row.get("law9", {}).get("code") == 21 for row in journal),
        "eleve_law9": student["coverage"] == 1.0 and student["code"] == 22,
        "aucune_copie": build["distillation"]["teacher_weights_copied"] == 0 and build["distillation"]["student_parameters"] == 15137,
        "checkpoint": digest == build["distillation"]["after_sha256"] and metadata["checkpoint_sha256"] == digest,
        "rechargement_strict": len(model.state_dict()) > 0,
    }
    checks["tetes_differentes"] = set(student["tensors"][i]["name"] for i in range(len(student["tensors"]))).isdisjoint(
        set(read_json(LAB / "organs" / "law9-organ.json")["tensors"][i]["name"] for i in range(287))
    )
    return {"ok": all(checks.values()), "checks": checks,
            "autonomy": {key: autonomy[key] for key in ("before", "after", "teacher", "gain", "test_cases", "test_pairs", "mae_before", "mae_after")},
            "journal_lines": len(journal), "student_parameters": build["distillation"]["student_parameters"]}


def r6_budget() -> dict:
    from mycelia.organs.panel import OrganPanel

    build = read_json(BUILD)
    budget = build["budget"]
    gate = read_json(LAB / "orchestrator" / "gate.json")
    observed = OrganPanel().observe()
    checks = {
        "poids": budget["weights_bytes"] == 99173660,
        "installation": budget["install_bytes"] == 99179785,
        "part_budget": budget["disk_share_of_low_budget"] < 0.01,
        "latence": 0 < budget["latency_ms_median"] < 500,
        "vram": (budget["vram_bytes"] or 0) > 0,
        "budget_phase3": budget["phase3_budget_gb"] == {"low": 15, "high": 40},
        "gate_local": gate["downloaded"] is False and gate["born"] == "local",
        "gate_publie": 0.0 <= build["orchestrator"]["test_call_rate"] <= 1.0,
        "observe_gate": observed.get("ok") is True and observed["gate"]["called"] is True
            and observed["organ"] is not None and observed["organ"]["accuracy"]["total"] == 12,
    }
    return {"ok": all(checks.values()), "checks": checks,
            "budget": {key: budget[key] for key in ("device", "load_ms", "latency_ms_median", "weights_bytes", "install_bytes", "vram_bytes", "rss_bytes", "disk_share_of_low_budget")},
            "gate": {key: build["orchestrator"][key] for key in ("test_call_rate", "called_mae_mean", "not_called_mae_mean")},
            "observe": {"case": observed.get("case"), "called": observed.get("gate", {}).get("called"),
                        "organ_accuracy": (observed.get("organ") or {}).get("accuracy")}}


def r7_regression() -> dict:
    env = dict(os.environ, PYTHONPATH=str(ROOT), MUJOCO_DOWNLOAD_DIR=str(ROOT / "mycelia" / "sandbox-rs" / ".mujoco"))
    run = subprocess.run([sys.executable, str(ROOT / "mycelia" / "sandbox-rs" / "test_s46b.py")],
                         cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
    output = run.stdout + run.stderr
    memory_hash = sha256(MEMORY)
    dialogues_hash = sha256(ROOT / "data" / "lab" / "s43" / "dialogues.jsonl")
    anatomy = []
    for name in ("bipede", "bras", "quadrupede"):
        blob = read_json(ROOT / "data" / "lab" / "s46" / "anatomie" / f"{name}.json")
        anatomy.append(blob["score"]["exact"] == 20 and blob["score"]["total"] == 20)
    tracking_files = sorted((ROOT / "data" / "lab" / "s46" / "tracking").glob("live_*.jsonl"))
    tracking_ok = False
    if tracking_files:
        lines = [line for line in tracking_files[-1].read_text(encoding="utf-8").splitlines() if line.strip()]
        try:
            tracking_ok = bool(lines) and isinstance(json.loads(lines[-1]), dict)
        except json.JSONDecodeError:
            tracking_ok = False
    total = 0
    coverage = []
    for name in ACTIVE:
        blob = read_json(POLICY / f"{name}.json")
        total += len(blob["parameters"])
        coverage.append(blob.get("law9", {}).get("coverage", 0.0))
    checks = {
        "purge_10_10": "10/10 verts" in output and run.returncode == 0,
        "memoire_inchangee": memory_hash == "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e",
        "dialogues_inchanges": dialogues_hash == "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee",
        "anatomie_20_20": all(anatomy),
        "couche_froide_lisible": tracking_ok,
        "loi9_788": total == 788 and all(value == 1.0 for value in coverage),
        "strict": "R6 vert" in output,
    }
    return {"ok": all(checks.values()), "checks": checks, "tail": output[-400:], "law9_parameters": total}


TESTS = (("R1", r1_constitution), ("R2", r2_organ), ("R3", r3_ablation), ("R4", r4_identity),
         ("R5", r5_distillation), ("R6", r6_budget), ("R7", r7_regression))


def main() -> int:
    results = {}
    started = time.perf_counter()
    for name, function in TESTS:
        begin = time.perf_counter()
        try:
            payload = function()
        except Exception as error:  # noqa: BLE001 - a failed test is a result
            payload = {"ok": False, "error": f"{type(error).__name__}: {error}"}
        payload["seconds"] = round(time.perf_counter() - begin, 3)
        results[name] = payload
        print(f"{name} {'vert' if payload['ok'] else 'ROUGE'} {payload['seconds']}s", flush=True)
    summary = {"passed": sum(1 for item in results.values() if item.get("ok")), "total": len(results)}
    report = {"session": "S48", "schema": "numenia.s48.tests/1", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "seconds": round(time.perf_counter() - started, 3), "summary": summary, "tests": results}
    (LAB / "results").mkdir(parents=True, exist_ok=True)
    (LAB / "results" / "suite.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"suite: {summary['passed']}/{summary['total']} verts en {report['seconds']} s")
    return 0 if summary["passed"] == summary["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
