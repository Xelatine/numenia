#!/usr/bin/env python3
"""S41 — apprendre la marche au bipède, localement, par ARS.

Every episode is journaled with its seed.  The S40 identity floors are measured
before and after the motor work: if the text body moved, the script refuses to
call the step green.  No push, no external model.

    PYTHONPATH=. .venv/Scripts/python.exe scripts/s41_train_walk.py
    PYTHONPATH=. .venv/Scripts/python.exe scripts/s41_train_walk.py --quick
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import torch  # noqa: E402

from mycelia.robot.ars import ARSConfig, RunLog, eval_seeds, evaluate, rollout, train_ars, train_seeds  # noqa: E402
from mycelia.robot.body import BipedBody  # noqa: E402
from mycelia.robot.policy import MotorBranch  # noqa: E402

OUT = ROOT / "data" / "lab" / "s41"
MOTOR = OUT / "motor"
BRANCH = MOTOR / "branch_flat.pt"
JOURNAL = MOTOR / "episodes_flat.jsonl"
EVAL = OUT / "benches" / "t41_a_walk.json"
BUDGET = json.loads((OUT / "budget.json").read_text(encoding="utf-8"))
FLOORS = OUT / "floors.jsonl"


def check_floors(stage: str) -> dict:
    """The text body must be exactly the S40 body, and still answer 8/8."""
    from mycelia.core.chat import CoreEngine
    from mycelia.core.eval import evaluate_identity

    core = ROOT / "data" / "lab" / "s40" / "core"
    engine = CoreEngine(base_dir=core)
    identity = evaluate_identity(engine.model, engine.tokenizer, engine.identity_eval)
    holdout = json.loads((core / "identity_holdout_result.json").read_text(encoding="utf-8"))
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
        "text_parameters": engine.model.count_parameters(),
    }
    record["ok"] = bool(record["restitution_floor_ok"] and record["holdout_hash_current"] and record["holdout_passed"] >= 6)
    FLOORS.parent.mkdir(parents=True, exist_ok=True)
    with FLOORS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps({"floors": record}, ensure_ascii=False), flush=True)
    return record


def main() -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=BUDGET["training"]["walk"]["episodes_max"])
    parser.add_argument("--seconds", type=float, default=BUDGET["training"]["walk"]["secondes_max"])
    parser.add_argument("--hidden", type=int, default=0, help="0 = politique linéaire (CPG)")
    parser.add_argument("--directions", type=int, default=8)
    parser.add_argument("--top", type=int, default=4)
    parser.add_argument("--noise", type=float, default=0.03)
    parser.add_argument("--step-size", type=float, default=0.02)
    parser.add_argument("--seed", type=int, default=4100)
    parser.add_argument("--quick", action="store_true", help="court test, n'écrit ni branche ni compétence")
    args = parser.parse_args()

    torch.set_num_threads(1)
    MOTOR.mkdir(parents=True, exist_ok=True)
    (OUT / "benches").mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    if not args.quick:
        before = check_floors("avant entraînement moteur")
        if not before["ok"]:
            raise SystemExit("planchers S40 non tenus avant l'entraînement : arrêt")

    policy = MotorBranch(observation_size=32, action_size=6, hidden=args.hidden, seed=args.seed)
    # A fresh journal: rerunning must not append a second, ambiguous history.
    if JOURNAL.exists() and not args.quick:
        JOURNAL.unlink()
    journal = RunLog(path=JOURNAL)
    seeds = train_seeds(1400, base=41000)

    random_baseline = evaluate(policy, "flat", eval_seeds(3), max_seconds=4.0, kind="initial_policy")
    print(json.dumps({"depart": {k: random_baseline[k] for k in ("mean_distance", "falls", "passed", "total")}}, ensure_ascii=False), flush=True)

    config = ARSConfig(
        directions=args.directions,
        top=args.top,
        step_size=args.step_size,
        noise=args.noise,
        max_episodes=args.episodes,
        max_seconds=args.seconds,
        seed=args.seed,
        base_seed=41000,
        label="flat",
        validation_seeds=eval_seeds(16, 92000),
        validation_every=15,
    )

    def progress(entry: dict) -> None:
        if entry["iteration"] % 10 == 0 or entry["iteration"] == 1:
            print(json.dumps({"iter": entry["iteration"], "ep": entry["episodes"], "mean_d": entry["mean_distance"], "wall": entry["wall_seconds"]}, ensure_ascii=False), flush=True)

    result = train_ars(
        policy,
        lambda seed: BipedBody("flat", seed=seed, max_seconds=4.0),
        seeds=seeds,
        config=config,
        journal=journal,
        progress=progress,
    )
    result["baseline"] = random_baseline
    result["wall_total_seconds"] = round(time.perf_counter() - started, 3)

    # Validation, not the official test: 97000+ stays untouched for the bench.
    evaluation = evaluate(policy, "flat", eval_seeds(8, 92000), max_seconds=4.0, log=journal, kind="validation_flat")
    evaluation["threshold_m"] = 1.0
    evaluation["success_rule"] = "distance >= 1,0 m ET aucune chute ; 8 épisodes publiés"
    evaluation["judged_before"] = "budget.json training.walk.seuil_a_apprendre_m"
    evaluation["seeds"] = list(eval_seeds(8, 92000))
    evaluation["role"] = "validation (sélection de modèle), jamais les graines de mesure 97000+"
    result["evaluation"] = evaluation

    summary = {
        "schema": "numenia.s41.walk-training/1",
        "at": datetime.now(timezone.utc).isoformat(),
        "policy_hash": policy.state_hash(),
        "parameters": policy.parameter_count(),
        "training": result,
        "evaluation": evaluation,
        "quick": bool(args.quick),
    }
    (MOTOR / "train_flat_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"eval": {k: evaluation[k] for k in ("mean_distance", "falls", "passed", "total", "threshold_m")}, "policy_hash": policy.state_hash()}, ensure_ascii=False), flush=True)

    if not args.quick:
        session_span = f"1-{result['episodes']}"
        code = policy.mark_skill("marcher", session_span, extra={"terrain": "flat", "episodes": result["episodes"], "policy_hash": policy.state_hash()})
        skill = {
            "name": "marcher",
            "label": policy.codes[code],
            "code": code,
            "sessions": session_span,
            "episodes": result["episodes"],
            "first_seed": 41000,
            "last_seed": 41000 + result["episodes"] - 1,
            "date": datetime.now(timezone.utc).date().isoformat(),
            "terrain": "flat",
            "threshold_m": 1.0,
            "evaluation": {key: evaluation[key] for key in ("mean_distance", "best_distance", "falls", "passed", "total")},
            "validation_seeds": eval_seeds(8, 92000),
            "policy_hash": policy.state_hash(),
            "origins_ok": policy.validate_origins()["ok"],
        }
        policy.skills = [skill]
        digest = policy.save(
            BRANCH,
            meta={
                "stage": "marche plate apprise",
                "sessions": session_span,
                "episodes": result["episodes"],
                "law9": policy.validate_origins(),
            },
        )
        summary["branch_file_sha256"] = digest
        summary["skill"] = skill
        (MOTOR / "train_flat_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        # A fresh flat training replaces the flat skill record; failed retries
        # must not accumulate as if they were separate competences.  The bench
        # appends the slope skill to this single record.
        (MOTOR / "skills.jsonl").write_text(json.dumps(skill, ensure_ascii=False) + "\n", encoding="utf-8")
        (MOTOR / "validation_flat.json").write_text(json.dumps(evaluation, indent=2, ensure_ascii=False), encoding="utf-8")
        after = check_floors("après entraînement moteur")
        summary["floors_after"] = after
        (MOTOR / "train_flat_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"saved": str(BRANCH), "sha256": digest, "law9": policy.validate_origins()["ok"], "floors": after["ok"]}, ensure_ascii=False), flush=True)
    return summary


if __name__ == "__main__":
    main()
