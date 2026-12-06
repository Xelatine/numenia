#!/usr/bin/env python3
"""Huit juges S41, posés après les budgets mais avant la mesure finale.

T41-R1  simulateur : gravité, chute, contacts, servo, rayons, déterminisme
T41-R2  planchers S40 après attache de la branche motrice
T41-R3  T41-A marche plate sur les graines officielles 97000+
T41-R4  T41-B réadaptation : artefact rejoué sur les graines finales 97100+
T41-R5  T41-C transfert : degré et caisse, juges reconstruits depuis les seuils
T41-R6  T41-D mémoire motrice : rechargement strict et distances identiques
T41-R7  provenance + fusion sandbox motrice, refus sans verdict, identité S40
T41-R8  T41-E objet en mouvement : détection, latence, réaction

Chaque test écrit son JSON et son temps ; le total n'est jamais publié à la
place des huit lignes. Aucun test ne touche au holdout scellé.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pymunk  # noqa: E402
import torch  # noqa: E402

from mycelia.core.eval import evaluate_identity  # noqa: E402
from mycelia.core.model import load_checkpoint  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer  # noqa: E402
from mycelia.robot.ars import ARSConfig, eval_seeds, evaluate, rollout, train_ars, train_seeds  # noqa: E402
from mycelia.robot.body import BipedBody  # noqa: E402
from mycelia.robot.companion import MotorCompanion  # noqa: E402
from mycelia.robot.policy import MotorBranch  # noqa: E402
from mycelia.robot.sandbox import MotorSandbox  # noqa: E402

OUT = ROOT / "data" / "lab" / "s41"
TESTS = OUT / "tests"
BENCH = OUT / "benches"
MOTOR = OUT / "motor"
CORE = ROOT / "data" / "lab" / "s40" / "core"
BRANCH_FLAT = MOTOR / "branch_flat.pt"
BRANCH_SLOPE = MOTOR / "branch_slope.pt"
BUDGET = json.loads((OUT / "budget.json").read_text(encoding="utf-8"))
RESULTS: list[dict] = []
ENGINE = None


def save(name: str, payload: dict, seconds: float) -> None:
    payload["budget_mesure"] = round(seconds, 3)
    payload["budget_declare"] = BUDGET["tests"][name]["secondes_max"]
    payload["budget_tenu"] = seconds <= BUDGET["tests"][name]["secondes_max"]
    (TESTS / f"{name.replace('-', '_').lower()}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    RESULTS.append({"test": name, "ok": bool(payload.get("ok")), "seconds": round(seconds, 3)})
    print(json.dumps({"test": name, "ok": payload.get("ok"), "seconds": round(seconds, 3)}, ensure_ascii=False), flush=True)


def engine():
    global ENGINE
    if ENGINE is None:
        from mycelia.core.chat import CoreEngine

        ENGINE = CoreEngine(base_dir=CORE)
    return ENGINE


def floors_live() -> dict:
    current = engine()
    identity = evaluate_identity(current.model, current.tokenizer, current.identity_eval)
    holdout = json.loads((CORE / "identity_holdout_result.json").read_text(encoding="utf-8"))
    return {
        "restitution_passed": identity["passed"],
        "restitution_questions": identity["questions"],
        "holdout_passed": holdout.get("passed"),
        "holdout_questions": holdout.get("questions"),
        "holdout_hash_current": holdout.get("model_all_state_hash") == current.model.all_state_hash(),
        "model_hash": current.model.all_state_hash(),
    }


def test_r1() -> dict:
    space = pymunk.Space()
    space.gravity = (0.0, -9.81)
    body = pymunk.Body(1.0, 1.0)
    body.position = (0.0, 5.0)
    space.add(body, pymunk.Circle(body, 0.05))
    for _ in range(240):
        space.step(1.0 / 240.0)
    measured_g = 2.0 * (5.0 - float(body.position.y))

    rest = BipedBody("flat", seed=1)
    for _ in range(180):
        obs, _r, done, _info = rest.step(np.zeros(6))
        if done:
            break
    drop = BipedBody("flat", seed=8, motors_enabled=False, spawn_height=1.0, max_seconds=3.0)
    for _ in range(180):
        _obs, _r, done, _info = drop.step(np.zeros(6))
        if done:
            break
    torqued = BipedBody("flat", seed=3)
    before = torqued.joint_angles.copy()
    action = np.zeros(6)
    action[0] = 1.0
    for _ in range(10):
        _obs, _r, done, _info = torqued.step(action)
        if done:
            break
    moved = abs(float(torqued.joint_angles[0] - before[0]))

    def run(seed: int) -> str:
        b = BipedBody("flat", seed=seed)
        rng = np.random.default_rng(7)
        for _ in range(120):
            _obs, _r, done, _i = b.step(rng.uniform(-0.3, 0.3, size=6))
            if done:
                break
        return b.trace_hash()

    hash_a, hash_b, hash_c = run(11), run(11), run(12)
    ball = BipedBody("moving", seed=96000)
    hits = 0
    for _ in range(240):
        _obs, _r, done, _info = ball.step(np.zeros(6))
        hits += int(any(ball._ray_ball_hits))
        if done:
            break

    payload = {
        "schema": "numenia.s41.t41-r1/1",
        "free_fall": {
            "measured_g": round(measured_g, 4),
            "expected_g": 9.81,
            "error_rel": round(abs(measured_g - 9.81) / 9.81, 5),
            "ok": abs(measured_g - 9.81) / 9.81 < 0.01,
        },
        "rest_stands": {"fallen": rest.fallen, "contacts": list(rest.contacts), "height": round(float(rest.torso.position.y), 4)},
        "gravity_drop": {"fell": drop.fallen, "landed": bool(any(drop.contacts)), "seconds": round(drop.time, 3)},
        "servo_moves_joint": {"delta_rad": round(moved, 4), "ok": moved > 0.05},
        "determinism": {"same_seed": hash_a == hash_b, "different_seed": hash_a != hash_c},
        "vision": {"ball_hit_steps": hits, "ok": hits > 0},
    }
    payload["ok"] = bool(
        payload["free_fall"]["ok"]
        and not payload["rest_stands"]["fallen"]
        and all(payload["rest_stands"]["contacts"])
        and payload["gravity_drop"]["fell"]
        and payload["gravity_drop"]["landed"]
        and payload["servo_moves_joint"]["ok"]
        and payload["determinism"]["same_seed"]
        and payload["determinism"]["different_seed"]
        and payload["vision"]["ok"]
    )
    return payload


def test_r2() -> dict:
    current = engine()
    before = evaluate_identity(current.model, current.tokenizer, current.identity_eval)
    companion = MotorCompanion(current)
    attach = companion.attach()
    after = evaluate_identity(current.model, current.tokenizer, current.identity_eval)
    holdout = json.loads((CORE / "identity_holdout_result.json").read_text(encoding="utf-8"))
    payload = {
        "schema": "numenia.s41.t41-r2/1",
        "identity_before": {"passed": before["passed"], "questions": before["questions"]},
        "identity_after": {"passed": after["passed"], "questions": after["questions"]},
        "holdout": {
            "passed": holdout.get("passed"),
            "questions": holdout.get("questions"),
            "hash_current": holdout.get("model_all_state_hash") == current.model.all_state_hash(),
        },
        "attach": attach,
        "text_hash_unchanged": attach["ok"],
        "text_parameters": current.model.count_parameters(),
    }
    payload["ok"] = bool(
        before["passed"] >= 8
        and after["passed"] >= 8
        and payload["holdout"]["hash_current"]
        and (payload["holdout"]["passed"] or 0) >= 6
        and attach["ok"]
        and attach["law9"]["ok"]
    )
    return payload


def test_r3() -> dict:
    policy = MotorBranch.load(BRANCH_FLAT)
    evaluation = evaluate(policy, "flat", eval_seeds(8, 97000))
    recorded = json.loads((BENCH / "t41_a_walk.json").read_text(encoding="utf-8"))
    recorded_rows = {row["seed"]: row["distance"] for row in recorded["episodes"]}
    matches = [abs(row["distance"] - recorded_rows.get(row["seed"], -99)) < 1e-6 for row in evaluation["episodes"]]
    payload = {
        "schema": "numenia.s41.t41-r3/1",
        "seeds": eval_seeds(8, 97000),
        "passed": evaluation["passed"],
        "total": evaluation["total"],
        "mean_distance": evaluation["mean_distance"],
        "falls": evaluation["falls"],
        "threshold_m": 1.0,
        "recorded_matches": matches,
        "episodes": evaluation["episodes"],
    }
    payload["ok"] = bool(evaluation["passed"] >= 6 and all(matches))
    return payload


def test_r4() -> dict:
    """Re-run the adaptation from the frozen flat branch, not just re-read it.

    The recorded run stopped at the first monitor checkpoint with 3/4.  This
    judge replays the exact same ARS loop (same config, same seeds, same
    monitor) and requires the same stopping episode, the same monitor score,
    the same final distances and the same policy hash.
    """
    recorded = json.loads((BENCH / "t41_b_adaptation.json").read_text(encoding="utf-8"))
    monitor = eval_seeds(4, 94000)
    checkpoints: list[dict] = []

    def on_iteration(entry: dict, current: MotorBranch) -> bool:
        if entry["iteration"] % 5 != 0:
            return False
        evaluation = evaluate(current, "slope", monitor)
        checkpoints.append(
            {
                "iteration": entry["iteration"],
                "training_episodes": entry["episodes"],
                "passed": evaluation["passed"],
                "total": evaluation["total"],
                "mean_distance": evaluation["mean_distance"],
            }
        )
        return evaluation["passed"] >= 3

    adapted = MotorBranch.load(BRANCH_FLAT)
    zero = evaluate(adapted, "slope", eval_seeds(4, 97100))
    config = ARSConfig(
        directions=6,
        top=3,
        step_size=0.010,
        noise=0.020,
        max_episodes=500,
        max_seconds=240.0,
        seed=5200,
        base_seed=52000,
        label="slope",
        select_best=False,
    )
    adaptation = train_ars(
        adapted,
        lambda seed: BipedBody("slope", seed=seed, max_seconds=4.0),
        seeds=train_seeds(500, 52000),
        config=config,
        on_iteration=on_iteration,
    )
    first = next((row for row in checkpoints if row["passed"] >= 3), None)
    final = evaluate(adapted, "slope", eval_seeds(4, 97100))
    recorded_rows = {row["seed"]: row["distance"] for row in recorded["final"]["episodes"]}
    matches = [abs(row["distance"] - recorded_rows.get(row["seed"], -99)) < 1e-6 for row in final["episodes"]]
    status = recorded.get("adaptation_status")
    consistent = (status == "acquise" and final["passed"] >= 3) or (
        status == "partielle" and final["passed"] < 3
    )
    skill = recorded.get("skill") or {}
    payload = {
        "schema": "numenia.s41.t41-r4/1",
        "zero_shot": {
            "passed": zero["passed"],
            "total": zero["total"],
            "recorded_passed": recorded["zero_shot"]["passed"],
            "matches": zero["passed"] == recorded["zero_shot"]["passed"],
            "episodes": zero["episodes"],
        },
        "episodes_to_recover": first["training_episodes"] if first else None,
        "recorded_episodes_to_recover": recorded.get("episodes_to_recover"),
        "adaptation_episodes": adaptation["episodes"],
        "monitor": checkpoints,
        "monitor_matches": [
            (row["training_episodes"], row["passed"]) for row in checkpoints
        ] == [(row["training_episodes"], row["passed"]) for row in recorded.get("checkpoints", [])],
        "final": {
            "passed": final["passed"],
            "total": final["total"],
            "mean_distance": final["mean_distance"],
            "falls": final["falls"],
            "episodes": final["episodes"],
        },
        "recorded_matches": matches,
        "policy_hash": adapted.state_hash(),
        "recorded_policy_hash": skill.get("policy_hash"),
        "status": status,
        "status_consistent": consistent,
        "branch_slope_sha256": recorded.get("branch_slope_sha256"),
    }
    payload["ok"] = bool(
        payload["zero_shot"]["matches"]
        and first is not None
        and first["training_episodes"] == recorded.get("episodes_to_recover")
        and 0 < first["training_episodes"] <= BUDGET["training"]["adaptation"]["episodes_max_pour_reussir"]
        and payload["monitor_matches"]
        and all(matches)
        and consistent
        and adapted.state_hash() == skill.get("policy_hash")
        and BRANCH_SLOPE.exists()
    )
    return payload


def test_r5() -> dict:
    """Recompute both transfer judges on all twelve recorded seeds."""
    recorded = json.loads((BENCH / "t41_c_transfer.json").read_text(encoding="utf-8"))
    policy = MotorBranch.load(BRANCH_FLAT)
    step_rows = []
    for seed in eval_seeds(6, 95000):
        body = BipedBody("step", seed=seed, max_seconds=4.0)
        row = rollout(policy, body, seed=seed)
        step_rows.append(
            {
                "seed": seed,
                "distance": row["distance"],
                "fell": row["fell"],
                "crossed": bool(row["distance"] >= 1.9 and not row["fell"]),
                "crossed_far_edge": bool(row["distance"] >= 1.75 and not row["fell"]),
            }
        )
    box_rows = []
    for seed in eval_seeds(6, 95100):
        body = BipedBody("box", seed=seed, max_seconds=4.0)
        row = rollout(policy, body, seed=seed)
        displacement = float(body.box_body.position.x) - 1.6
        box_rows.append(
            {
                "seed": seed,
                "distance": row["distance"],
                "box_displacement": round(displacement, 4),
                "pushed": bool(displacement >= 0.15),
            }
        )
    recorded_step = {row["seed"]: row["distance"] for row in recorded["step"]["episodes"]}
    recorded_box = {row["seed"]: row["box_displacement"] for row in recorded["box"]["episodes"]}
    matches = all(abs(row["distance"] - recorded_step.get(row["seed"], -99)) < 1e-6 for row in step_rows) and all(
        abs(row["box_displacement"] - recorded_box.get(row["seed"], -99)) < 1e-4 for row in box_rows
    )
    step_passed = sum(row["crossed"] for row in step_rows)
    box_passed = sum(row["pushed"] for row in box_rows)
    far_edge = sum(row["crossed_far_edge"] for row in step_rows)
    payload = {
        "schema": "numenia.s41.t41-r5/1",
        "step": step_rows,
        "box": box_rows,
        "recomputed_judge": {
            "step": f"{step_passed}/{len(step_rows)}",
            "step_far_edge": f"{far_edge}/{len(step_rows)}",
            "box": f"{box_passed}/{len(box_rows)}",
        },
        "recorded_matches": matches,
        "recorded_judge": {
            "step": f"{recorded['step']['passed']}/{recorded['step']['total']}",
            "box": f"{recorded['box']['passed']}/{recorded['box']['total']}",
            "step_far_edge": recorded["step"].get("info_far_edge"),
        },
        "trained_on_these_terrains": False,
    }
    payload["ok"] = bool(
        matches
        and step_passed == 0
        and step_passed == recorded["step"]["passed"]
        and box_passed == 6
        and box_passed == recorded["box"]["passed"]
    )
    return payload


def test_r6() -> dict:
    policy = MotorBranch.load(BRANCH_FLAT)
    before_hash = policy.state_hash()
    before_all = policy.all_state_hash()
    reloaded = MotorBranch.load(BRANCH_FLAT)
    distances = []
    for seed in (97000, 97001):
        a = rollout(policy, BipedBody("flat", seed=seed, max_seconds=4.0), seed=seed)
        b = rollout(reloaded, BipedBody("flat", seed=seed, max_seconds=4.0), seed=seed)
        distances.append({"seed": seed, "before": a["distance"], "after": b["distance"], "equal": a["distance"] == b["distance"]})
    labels = reloaded.validate_origins()
    skill_persisted = any("marcher" in event.get("label", "") for event in reloaded.events.values())
    payload = {
        "schema": "numenia.s41.t41-r6/1",
        "hash_before": before_hash,
        "hash_after": reloaded.state_hash(),
        "all_hash_before": before_all,
        "all_hash_after": reloaded.all_state_hash(),
        "hashes_equal": reloaded.state_hash() == before_hash and reloaded.all_state_hash() == before_all,
        "distances": distances,
        "distances_equal": all(row["equal"] for row in distances),
        "law9": labels,
        "skill_label_persisted": skill_persisted,
        "events": list(reloaded.events.values()),
    }
    payload["ok"] = bool(
        payload["hashes_equal"] and payload["distances_equal"] and labels["ok"] and skill_persisted
    )
    return payload


def test_r7() -> dict:
    base = MotorBranch.load(BRANCH_FLAT)
    base_hash = base.state_hash()

    refused = MotorSandbox(base, subject="test-refus", seed=5310)
    refused.learn("slope", episodes=12, seconds=40)
    no_verdict = refused.apply_to(base, approved=False)

    corrupted = MotorSandbox(base, subject="test-etiquette", seed=5311)
    corrupted.learn("slope", episodes=12, seconds=40)
    corrupted.corrupt_label()
    corrupt_result = corrupted.apply_to(base, approved=True)

    empty = MotorSandbox(base, subject="test-vide", seed=5312)
    empty.learn("slope", episodes=12, seconds=40)
    empty.zero_delta()
    empty_result = empty.apply_to(base, approved=True)

    fused = MotorSandbox(base, subject="test-fusion", seed=5313)
    fused.learn("slope", episodes=12, seconds=40)
    fusion = fused.apply_to(base, approved=True)
    artifact_path = Path(tempfile.mkdtemp(prefix="s41-fused-")) / "branch_fused.pt"
    fused_hash = fused.save_fused(artifact_path, meta={"test": "T41-R7"})
    loaded, loaded_meta = MotorSandbox.load_fused(artifact_path, base=base)
    original_probe = evaluate(fused.fused, "flat", [97500, 97501])
    loaded_probe = evaluate(loaded, "flat", [97500, 97501])
    roundtrip = [
        abs(a["distance"] - b["distance"]) < 1e-9
        for a, b in zip(original_probe["episodes"], loaded_probe["episodes"])
    ]

    floors = floors_live()
    companion = MotorCompanion(engine())
    provenance = companion.provenance("marcher")
    answer = provenance.get("answer", "")
    residual_label = fused.delta.label if fused.delta else ""
    residual_sessions = fused.delta.sessions if fused.delta else ""
    base_labels = [str(event.get("label", "")) for event in base.events.values()]
    behavior = fusion.get("behavior") or {}
    flat_behavior = behavior.get("flat") or {}

    payload = {
        "schema": "numenia.s41.t41-r7/1",
        "base_hash_before": base_hash,
        "base_hash_after": base.state_hash(),
        "base_unchanged": base.state_hash() == base_hash,
        "no_verdict": no_verdict,
        "corrupt_label": {"status": corrupt_result.get("status"), "applied": corrupt_result.get("applied", 0)},
        "zero_delta": {"status": empty_result.get("status"), "applied": empty_result.get("applied", 0)},
        "fusion": fusion,
        "fusion_applied": fusion.get("applied"),
        "behavior": behavior,
        "regression_on_reference": behavior.get("regression_on_reference"),
        "behavior_ok": bool(
            behavior.get("action_delta_at_spawn", 0) > 0
            and flat_behavior.get("fused", {}).get("total") == 4
            and flat_behavior.get("base", {}).get("total") == 4
        ),
        "labels": {
            "residual": residual_label,
            "residual_sessions": residual_sessions,
            "base_events": base_labels,
            "residual_ok": bool(residual_label.startswith("adaptation motrice") and residual_sessions == "53000-53011"),
            "base_ok": any("marcher" in label for label in base_labels),
        },
        "loader": {
            "base_hash": loaded_meta.get("base_hash"),
            "fused_hash": loaded_meta.get("fused_hash"),
            "state_match": loaded.state_hash() == fused.fused.state_hash(),
            "roundtrip": roundtrip,
            "action_delta_at_spawn": round(
                float((loaded.act(BipedBody("flat", seed=97520).observe()) - fused.fused.act(BipedBody("flat", seed=97520).observe())).abs().mean().item()),
                9,
            ),
        },
        "fused_artifact_sha256": fused_hash,
        "floors": floors,
        "provenance": provenance,
        "provenance_answer_ok": bool(
            provenance.get("ok")
            and "loi 9" in answer
            and "sessions" in answer
            and "simulation" in answer
        ),
    }
    payload["ok"] = bool(
        no_verdict.get("status") == "verdict_requis"
        and no_verdict.get("applied", 0) == 0
        and corrupt_result.get("status") == "refusee_automatiquement"
        and corrupt_result.get("applied", 0) == 0
        and empty_result.get("status") == "refusee_automatiquement"
        and empty_result.get("applied", 0) == 0
        and fusion.get("status") == "fusionnee"
        and fusion.get("applied") == 198
        and not behavior.get("regression_on_reference")
        and fusion.get("base_unchanged")
        and payload["base_unchanged"]
        and payload["behavior_ok"]
        and payload["labels"]["residual_ok"]
        and payload["labels"]["base_ok"]
        and payload["loader"]["state_match"]
        and all(roundtrip)
        and floors["restitution_passed"] >= 8
        and floors["holdout_hash_current"]
        and payload["provenance_answer_ok"]
    )
    return payload


def test_r8() -> dict:
    policy = MotorBranch.load(BRANCH_FLAT)
    recorded = json.loads((BENCH / "t41_e_moving.json").read_text(encoding="utf-8"))
    recorded_rows = {row["seed"]: row for row in recorded["episodes"]}
    rows = []
    for seed in (96000, 96001):
        moving = BipedBody("moving", seed=seed, max_seconds=4.0)
        flat = BipedBody("flat", seed=seed, max_seconds=4.0)
        obs_m, obs_f = moving.observe(), flat.observe()
        actions_m, actions_f, flags, times, ball_x, torso_x = [], [], [], [], [], []
        done_m = done_f = False
        while not (done_m and done_f):
            if not done_m:
                a = policy.act(obs_m).cpu().numpy()
                actions_m.append(a)
                obs_m, _r, done_m, _i = moving.step(a)
                flags.append(bool(any(moving._ray_ball_hits)))
                times.append(moving.time)
                ball_x.append(float(moving.ball_body.position.x))
                torso_x.append(float(moving.torso.position.x))
            if not done_f:
                a = policy.act(obs_f).cpu().numpy()
                actions_f.append(a)
                obs_f, _r, done_f, _i = flat.step(a)
        entry = next((i for i, x in enumerate(ball_x) if x - 0.15 <= torso_x[i] + 4.0), None)
        detection = next((i for i, flag in enumerate(flags) if flag), None)
        latency = None if entry is None or detection is None else round((times[detection] - times[entry]) * 1000.0, 1)
        length = min(len(actions_m), len(actions_f))
        delta = float(np.mean([abs(actions_m[i][j] - actions_f[i][j]) for i in range(length) for j in range(6)]))
        rec = recorded_rows[seed]
        rows.append(
            {
                "seed": seed,
                "detected": detection is not None,
                "latency_ms": latency,
                "mean_action_delta": round(delta, 6),
                "recorded_latency_ms": rec["latency_ms"],
                "recorded_action_delta": rec["mean_action_delta"],
                "latency_matches": latency == rec["latency_ms"],
                "delta_matches": abs(delta - rec["mean_action_delta"]) < 1e-5,
            }
        )
    payload = {
        "schema": "numenia.s41.t41-r8/1",
        "judge": recorded["judge"],
        "episodes": rows,
        "detected": sum(row["detected"] for row in rows),
        "mean_action_delta": round(float(np.mean([row["mean_action_delta"] for row in rows])), 6),
    }
    payload["ok"] = bool(
        payload["detected"] >= 1
        and payload["mean_action_delta"] > 0.01
        and all(row["latency_matches"] and row["delta_matches"] for row in rows)
        and all(row["latency_ms"] is not None and row["latency_ms"] >= 0 for row in rows)
    )
    return payload


TESTS_MAP = {
    "T41-R1": test_r1,
    "T41-R2": test_r2,
    "T41-R3": test_r3,
    "T41-R4": test_r4,
    "T41-R5": test_r5,
    "T41-R6": test_r6,
    "T41-R7": test_r7,
    "T41-R8": test_r8,
}


def main() -> dict:
    torch.set_num_threads(1)
    TESTS.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    for name, function in TESTS_MAP.items():
        if only and name not in only:
            continue
        started = time.perf_counter()
        try:
            payload = function()
        except Exception as error:  # a crashed judge is a red judge, not a skip
            payload = {"schema": f"numenia.s41.{name.lower()}/1", "ok": False, "error": f"{type(error).__name__}: {error}"}
        save(name, payload, time.perf_counter() - started)
    summary = {
        "schema": "numenia.s41.suite/1",
        "passed": sum(1 for row in RESULTS if row["ok"]),
        "total": len(RESULTS),
        "all_green": all(row["ok"] for row in RESULTS) and bool(RESULTS),
        "results": RESULTS,
        "budget": BUDGET["tests"],
    }
    (TESTS / "suite.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "total": summary["total"], "all_green": summary["all_green"]}, ensure_ascii=False), flush=True)
    return summary


if __name__ == "__main__":
    result = main()
    raise SystemExit(0 if result["all_green"] else 1)
