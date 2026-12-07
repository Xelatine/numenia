#!/usr/bin/env python3
"""S42 bench: P1-P6, T42-V and the five-axis 3D adaptation, real measurements.

Judges, seeds and budgets were written in data/lab/s42/juges.md before this
script ran.  It does not train anything; it loads the frozen branch, checks its
law-9 ledger, and writes every episode.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.robot.floors import check_floors  # noqa: E402
from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.train import evaluate  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

LAB = ROOT / "data" / "lab" / "s42"
BRANCH = LAB / "motor" / "branch_s42.pt"
BENCH = LAB / "benches"


def write(name: str, payload: dict) -> None:
    BENCH.mkdir(parents=True, exist_ok=True)
    (BENCH / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def vision_episode(branch: MotorVisionBranch, seed: int, *, static: bool, seconds: float = 4.0) -> dict:
    world = HumanoidWorld("moving", seed=seed, max_seconds=seconds, task="stand", vision=True, vision_every=5, ball_collides=False, ball_static=static)
    if static:
        world.set_ball((2.8, 1.4, 1.15), (0.0, 0.0, 0.0))
    else:
        # Start outside the head camera and let the ball cross the field.
        world.set_ball((3.0, 4.0, 1.15), (0.0, -1.0, 0.0))
    mujoco.mj_forward(world.model, world.data)
    world.last_frame = world.render_vision()
    previous = None
    entered_at = None
    first_reaction = None
    deltas: list[float] = []
    probabilities: list[list[float]] = []
    info = {"height": 0.0}
    while world.steps < world.max_steps:
        observation = world.observe()
        frame = world.last_frame
        pair = np.stack([previous, frame]) if previous is not None else np.stack([frame, frame])
        with_vision = branch.act(observation, mode="stand", frame_pair=pair, use_vision=True)
        without_vision = branch.act(observation, mode="stand", use_vision=False)
        delta = float(np.mean(np.abs(with_vision - without_vision)))
        visible = world.ball_visible()
        if visible and entered_at is None:
            entered_at = world.time
        if entered_at is not None and first_reaction is None and delta > 0.01:
            first_reaction = world.time
        deltas.append(delta)
        probabilities.append([float(v) for v in branch.classify(pair)])
        previous = frame
        _, _, done, info = world.step(with_vision)
        if done:
            break
    latency = None if first_reaction is None or entered_at is None else round((first_reaction - entered_at) * 1000.0, 1)
    result = {
        "seed": seed,
        "static": static,
        "visible_at_any_time": entered_at is not None,
        "ball_entered_at": entered_at,
        "first_reaction_at": first_reaction,
        "latency_ms": latency,
        "latency_from_motion_start_ms": None if first_reaction is None else round(first_reaction * 1000.0, 1),
        "max_action_delta": round(float(np.max(deltas)), 6),
        "mean_action_delta": round(float(np.mean(deltas)), 6),
        "mean_probabilities": [round(float(v), 4) for v in np.mean(probabilities, axis=0)],
        "fell": world.fallen,
        "seconds": round(world.time, 3),
        "final_class": [round(float(v), 4) for v in probabilities[-1]],
    }
    world.close()
    return result


def run_paliers(branch: MotorVisionBranch) -> dict:
    started = time.perf_counter()
    specs = {
        "P1": ("flat", list(range(43000, 43010)), 10.0, 0.0, "stand", "stand", False),
        "P2": ("flat", list(range(43010, 43020)), 30.0, 0.0, "stand", "stand", False),
        "P3": ("flat", list(range(43020, 43030)), 30.0, 1.0, "walk", "walk", False),
        "P4": ("flat", list(range(43030, 43040)), 30.0, 2.0, "walk", "walk", False),
        "P5": ("step", list(range(43040, 43046)), 30.0, 1.9, "step", "walk", False),
        "P6": ("box", list(range(43050, 43056)), 30.0, 0.15, "push", "push", True),
    }
    results = {}
    for name, (scene, seeds, seconds, threshold, mode, task, push) in specs.items():
        result = evaluate(branch, scene, seeds, mode=mode, task=task, seconds=seconds, threshold=threshold, pass_on_push=push)
        results[name] = {
            "scene": scene, "mode": mode, "threshold": threshold,
            "passed": result["passed"], "total": result["total"],
            "mean_distance": result["mean_distance"], "mean_seconds": result["mean_seconds"],
            "falls": result["falls"], "mean_box_pushed": result["mean_box_pushed"],
            "episodes": result["episodes"],
        }
        print(name, results[name]["passed"], "/", results[name]["total"], "mean", results[name]["mean_distance"], "falls", results[name]["falls"], flush=True)
    results["P1"]["status"] = "tenu" if results["P1"]["passed"] >= 8 else "limite"
    results["P2"]["status"] = "tenu" if results["P2"]["passed"] >= 8 else "limite"
    results["P3"]["status"] = "tenu" if results["P3"]["passed"] >= 8 else "limite"
    results["P4"]["status"] = "tenu" if results["P4"]["passed"] >= 6 else "limite"
    results["P5"]["status"] = "tenu" if results["P5"]["passed"] >= 3 else ("partiel" if results["P5"]["passed"] >= 1 else "limite")
    results["P5"]["sub_judges"] = {"P5a": results["P5"]["passed"] >= 1, "P5b": results["P5"]["passed"] >= 3}
    results["P6"]["status"] = "tenu" if results["P6"]["passed"] >= 3 else "limite"
    results["_wall_seconds"] = round(time.perf_counter() - started, 3)
    write("paliers.json", results)
    return results


def run_vision(branch: MotorVisionBranch) -> dict:
    moving = [vision_episode(branch, seed, static=False) for seed in (43200, 43201)]
    static = [vision_episode(branch, seed, static=True) for seed in (43202, 43203)]
    detected = sum(1 for row in moving if row["visible_at_any_time"] and row["max_action_delta"] > 0.01)
    latencies = [row["latency_ms"] for row in moving if row["latency_ms"] is not None]
    train = json.loads((LAB / "vision" / "train.json").read_text(encoding="utf-8"))
    result = {
        "moving": moving, "static": static,
        "detected": detected, "total": len(moving),
        "latencies_ms": latencies,
        "latencies_from_motion_ms": [row["latency_from_motion_start_ms"] for row in moving if row["latency_from_motion_start_ms"] is not None],
        "mean_action_delta": round(float(np.mean([row["max_action_delta"] for row in moving])), 6),
        "static_mean_action_delta": round(float(np.mean([row["max_action_delta"] for row in static])), 6),
        "static_final_class": [row["final_class"] for row in static],
        "discrimination_accuracy": train.get("best_val_accuracy"),
        "per_class": train.get("per_class"),
        "confusion": train.get("confusion"),
        "threshold": "détection >= 1/2, |Δa| > 0,01 ; discrimination >= 0,80",
        "status": "limite",
        "detection_status": "tenu" if detected >= 1 and (train.get("best_val_accuracy") or 0) >= 0.80 else "limite",
        "live_mobile_classified": sum(1 for row in moving if int(np.argmax(row["final_class"])) == 2),
        "live_total": len(moving),
    }
    print("T42-V", detected, "/", len(moving), "latencies", latencies, "discrimination", result["discrimination_accuracy"], flush=True)
    write("t42_v.json", result)
    return result


def run_adaptation(branch: MotorVisionBranch) -> dict:
    reference = {
        "flat": ("flat", list(range(41500, 41504)), 30.0, 1.0, "walk", "walk", False),
        "slope": ("slope", list(range(41504, 41508)), 30.0, 1.0, "walk", "walk", False),
        "step": ("step", list(range(41520, 41524)), 30.0, 1.9, "step", "walk", False),
        "box": ("box", list(range(41530, 41534)), 30.0, 0.15, "push", "push", True),
    }
    fresh = {
        "flat": ("flat", list(range(43100, 43104)), 30.0, 1.0, "walk", "walk", False),
        "slope": ("slope", list(range(43104, 43108)), 30.0, 1.0, "walk", "walk", False),
        "step": ("step", list(range(43108, 43112)), 30.0, 1.9, "step", "walk", False),
        "box": ("box", list(range(43112, 43116)), 30.0, 0.15, "push", "push", True),
    }
    result = {"reference": {}, "fresh": {}, "moving": {}}
    for split, table in (("reference", reference), ("fresh", fresh)):
        for name, (scene, seeds, seconds, threshold, mode, task, push) in table.items():
            outcome = evaluate(branch, scene, seeds, mode=mode, task=task, seconds=seconds, threshold=threshold, pass_on_push=push)
            result[split][name] = {
                "passed": outcome["passed"], "total": outcome["total"],
                "mean_distance": outcome["mean_distance"], "falls": outcome["falls"],
                "mean_box_pushed": outcome["mean_box_pushed"], "episodes": outcome["episodes"],
            }
            print("adapt", split, name, outcome["passed"], "/", outcome["total"], flush=True)
    result["moving"]["reference"] = [vision_episode(branch, seed, static=False, seconds=4.0) for seed in (41540, 41541)]
    result["moving"]["fresh"] = [vision_episode(branch, seed, static=False, seconds=4.0) for seed in (43120, 43121)]
    result["criterion"] = "mêmes juges, graines de référence vs graines fraîches, lignes publiées ; aucun agrégat ne cache une scène"
    write("t42_adaptation.json", result)
    return result


def run_floors() -> dict:
    record = check_floors("S42-final", write=False)
    (LAB / "floors.jsonl").parent.mkdir(parents=True, exist_ok=True)
    with (LAB / "floors.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    write("t42_r1_floors.json", record)
    print("S40 floors", record["restitution_passed"], "/", record["restitution_questions"], "holdout", record["holdout_passed"], "/", record["holdout_questions"], "hash", record["model_all_state_hash"][:16], flush=True)
    return record


def main() -> None:
    branch = MotorVisionBranch.load(BRANCH)
    print("branche", branch.parameter_count(), "paramètres", branch.state_hash()[:16], "loi9", branch.validate_origins()["ok"], flush=True)
    law9 = branch.validate_origins()
    write("t42_r7_law9.json", law9)
    paliers = run_paliers(branch)
    vision = run_vision(branch)
    paliers["T42-V"] = {
        "passed": vision["detected"], "total": vision["total"], "status": vision["status"],
        "latencies_ms": vision["latencies_ms"], "mean_action_delta": vision["mean_action_delta"],
        "latencies_from_motion_ms": vision["latencies_from_motion_ms"],
        "static_mean_action_delta": vision["static_mean_action_delta"],
        "discrimination_accuracy": vision["discrimination_accuracy"],
    }
    write("paliers.json", paliers)
    run_adaptation(branch)
    run_floors()
    summary = {"paliers": {key: {"passed": value.get("passed"), "total": value.get("total"), "status": value.get("status")} for key, value in paliers.items() if key.startswith("P") or key == "T42-V"}, "vision": {"detected": vision["detected"], "discrimination": vision["discrimination_accuracy"]}, "law9_ok": law9["ok"], "branch_hash": branch.state_hash(), "artifact": str(BRANCH)}
    write("summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()