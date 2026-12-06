#!/usr/bin/env python3
"""S41 — le banc d'essai d'adaptation, mesuré, pas raconté.

T41-A  marche plate (référence)
T41-B  sol penché : zéro-shot, puis réadaptation ; épisodes avant réussite
T41-C  transfert : degré et caisse, jamais entraînés
T41-D  mémoire motrice : rechargement strict, distances identiques
T41-E  objet en mouvement : détection par les rayons, latence, réaction

Judges are in ``data/lab/s41/juges.md``, written before this script was run.
Every episode carries its seed; no aggregate hides a failed run.
"""

from __future__ import annotations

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
from mycelia.robot.floors import check_floors  # noqa: E402
from mycelia.robot.policy import MotorBranch, save_skill  # noqa: E402

OUT = ROOT / "data" / "lab" / "s41"
MOTOR = OUT / "motor"
BENCH = OUT / "benches"
BRANCH_FLAT = MOTOR / "branch_flat.pt"
BRANCH_SLOPE = MOTOR / "branch_slope.pt"
SKILLS = MOTOR / "skills.jsonl"


def save(name: str, payload: dict) -> None:
    BENCH.mkdir(parents=True, exist_ok=True)
    (BENCH / f"{name}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def flat_judge(evaluation: dict) -> dict:
    rows = evaluation["episodes"]
    passed = [row for row in rows if not row["fell"] and row["distance"] >= 1.0]
    distances = sorted(row["distance"] for row in rows)
    return {
        "rule": "au moins 6/8 épisodes avec distance >= 1,0 m et aucune chute",
        "passed": len(passed),
        "total": len(rows),
        "mean_distance": round(float(np.mean(distances)), 4),
        "median_distance": round(float(np.median(distances)), 4),
        "falls": int(sum(row["fell"] for row in rows)),
        "threshold_m": 1.0,
    }


def bench_a(policy: MotorBranch, log: RunLog) -> dict:
    evaluation = evaluate(policy, "flat", eval_seeds(8, 97000), log=log, kind="T41-A")
    judge = flat_judge(evaluation)
    payload = {
        "schema": "numenia.s41.t41-a/1",
        "judge": judge,
        "episodes": evaluation["episodes"],
        "ok": judge["passed"] >= 6,
        "seeds": eval_seeds(8, 97000),
        "reference": "compétence entraînée sur sol plat, sessions 1-1404",
    }
    save("t41_a_walk", payload)
    return payload


def bench_b(policy: MotorBranch, log: RunLog) -> dict:
    zero = evaluate(policy, "slope", eval_seeds(4, 97100), log=log, kind="T41-B_zero_shot")
    monitor = eval_seeds(4, 94000)
    adapted = MotorBranch.load(BRANCH_FLAT)
    checkpoints: list[dict] = []

    def on_iteration(entry: dict, current: MotorBranch) -> bool:
        if entry["iteration"] % 5 != 0:
            return False
        evaluation = evaluate(current, "slope", monitor, log=log, kind="T41-B_monitor")
        checkpoints.append(
            {
                "iteration": entry["iteration"],
                "training_episodes": entry["episodes"],
                "passed": evaluation["passed"],
                "total": evaluation["total"],
                "mean_distance": evaluation["mean_distance"],
                "falls": evaluation["falls"],
                "episodes": evaluation["episodes"],
            }
        )
        if entry["iteration"] % 10 == 0:
            print(
                json.dumps(
                    {"adapt_iter": entry["iteration"], "ep": entry["episodes"], "pass": f"{evaluation['passed']}/{evaluation['total']}", "d": evaluation["mean_distance"]},
                    ensure_ascii=False,
                ),
                flush=True,
            )
        return evaluation["passed"] >= 3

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
    started = time.perf_counter()
    adaptation = train_ars(
        adapted,
        lambda seed: BipedBody("slope", seed=seed, max_seconds=4.0),
        seeds=train_seeds(500, 52000),
        config=config,
        journal=log,
        on_iteration=on_iteration,
    )
    adaptation["wall_seconds_total"] = round(time.perf_counter() - started, 3)
    first = next((row for row in checkpoints if row["passed"] >= 3), None)
    final = evaluate(adapted, "slope", eval_seeds(4, 97100), log=log, kind="T41-B_final")
    episodes_to_recover = first["training_episodes"] if first else None

    status = "echec" if first is None else ("acquise" if final["passed"] >= 3 else "partielle")
    skill = None
    branch_sha = None
    if first is not None:
        # ARS seeds are 52000 .. 52000 + episodes - 1; the span says so.
        span = f"52000-{52000 + adaptation['episodes'] - 1}"
        code = adapted.mark_skill(
            "marcher en pente",
            span,
            extra={"terrain": "slope", "episodes": adaptation["episodes"], "policy_hash": adapted.state_hash()},
        )
        skill = {
            "name": "marcher en pente",
            "label": adapted.codes[code],
            "code": code,
            "sessions": span,
            "episodes": adaptation["episodes"],
            "first_seed": 52000,
            "last_seed": 52000 + adaptation["episodes"] - 1,
            "date": datetime.now(timezone.utc).date().isoformat(),
            "terrain": "slope 8,021°",
            "status": status,
            "monitor": {key: first[key] for key in ("training_episodes", "passed", "total", "mean_distance")},
            "generalization_ok": final["passed"] >= 3,
            "threshold_m": 1.0,
            "evaluation": {key: final[key] for key in ("mean_distance", "best_distance", "falls", "passed", "total")},
            "policy_hash": adapted.state_hash(),
            "derived_from": "marcher (branche plate, sessions 1-1404)",
            "adaptation": {
                "episodes_to_recover": episodes_to_recover,
                "monitor_seeds": monitor,
                "final_seeds": eval_seeds(4, 97100),
                "zero_shot_passed": zero["passed"],
                "zero_shot_total": zero["total"],
            },
            "origins_ok": adapted.validate_origins()["ok"],
        }
        adapted.skills = list(adapted.skills) + [skill]
        branch_sha = adapted.save(BRANCH_SLOPE, meta={"stage": "marche en pente apprise", "law9": adapted.validate_origins()})
        save_skill(SKILLS, skill)

    payload = {
        "schema": "numenia.s41.t41-b/1",
        "reference": {
            "terrain": "flat",
            "threshold_m": 1.0,
            "episodes": "T41-A",
            "policy": "branche plate, sessions 1-1404",
        },
        "adaptation_target": {
            "terrain": "slope",
            "slope_degrees": 8.021,
            "threshold_m": 1.0,
            "episodes_max": 500,
            "episodes_max_to_recover": 500,
            "monitor_seeds": monitor,
            "final_seeds": eval_seeds(4, 97100),
        },
        "zero_shot": zero,
        "checkpoints": checkpoints,
        "episodes_to_recover": episodes_to_recover,
        "final": final,
        "adaptation": adaptation,
        "skill": skill,
        "branch_slope_sha256": branch_sha,
        "adaptation_status": status,
        "generalization_ok": final["passed"] >= 3,
        "ok": first is not None,
        "rule": "juge : 3/4 au point de surveillance (graines 94000-94003) dans les 500 épisodes ; la mesure finale 97100-97103 est publiée séparément et peut être plus faible (statut « partielle »)",
    }
    save("t41_b_adaptation", payload)
    return payload


def bench_c(policy: MotorBranch, log: RunLog) -> dict:
    step = evaluate(policy, "step", eval_seeds(6, 95000), log=log, kind="T41-C_step")
    step_rows = []
    for row in step["episodes"]:
        step_rows.append(
            {
                **row,
                "crossed": bool(row["distance"] >= 1.9 and not row["fell"]),
                "crossed_far_edge": bool(row["distance"] >= 1.75 and not row["fell"]),
            }
        )
    step_success = sum(row["crossed"] for row in step_rows)
    step_far_edge = sum(row["crossed_far_edge"] for row in step_rows)

    box_rows = []
    for seed in eval_seeds(6, 95100):
        body = BipedBody("box", seed=seed, max_seconds=4.0)
        row = rollout(policy, body, seed=seed)
        start_x = 1.6
        displacement = float(body.box_body.position.x) - start_x
        box_rows.append({**row, "box_displacement": round(displacement, 4), "pushed": bool(displacement >= 0.15)})
        log.write({**row, "kind": "T41-C_box", "terrain": "box", "box_displacement": round(displacement, 4)})
    box_success = sum(row["pushed"] for row in box_rows)

    payload = {
        "schema": "numenia.s41.t41-c/1",
        "trained_on_these_terrains": False,
        "step": {
            "judge": "franchir x >= 1,9 m sans chute sur au moins 1/6",
            "passed": step_success,
            "total": len(step_rows),
            "episodes": step_rows,
            "ok": step_success >= 1,
            "info_far_edge": {
                "rule": "information secondaire : torse au-delà de l'arête aval x > 1,75 m sans chute",
                "passed": step_far_edge,
                "total": len(step_rows),
            },
        },
        "box": {
            "judge": "déplacer la caisse d'au moins 0,15 m sur au moins 1/6",
            "passed": box_success,
            "total": len(box_rows),
            "episodes": box_rows,
            "ok": box_success >= 1,
        },
        "ok": bool(step_success >= 1 or box_success >= 1),
        "note": "Un 0/6 est un échec de transfert publié, pas une erreur de mesure.",
    }
    save("t41_c_transfer", payload)
    return payload


def bench_d(policy: MotorBranch, log: RunLog) -> dict:
    before_state = policy.state_hash()
    before_all = policy.all_state_hash()
    reloaded = MotorBranch.load(BRANCH_FLAT)
    ev_before = evaluate(policy, "flat", eval_seeds(8), log=log, kind="T41-D_before")
    ev_after = evaluate(reloaded, "flat", eval_seeds(8), log=log, kind="T41-D_after")
    pairs = [
        {"seed": a["seed"], "before": a["distance"], "after": b["distance"], "equal": a["distance"] == b["distance"]}
        for a, b in zip(ev_before["episodes"], ev_after["episodes"])
    ]
    labels = reloaded.validate_origins()
    skill_events = [event for event in reloaded.events.values() if event.get("skill")]
    distances_equal = all(row["equal"] for row in pairs)
    hashes_equal = reloaded.state_hash() == before_state and reloaded.all_state_hash() == before_all
    payload = {
        "schema": "numenia.s41.t41-d/1",
        "hash_before": before_state,
        "hash_after_reload": reloaded.state_hash(),
        "all_hash_before": before_all,
        "all_hash_after_reload": reloaded.all_state_hash(),
        "hashes_equal": hashes_equal,
        "per_seed": pairs,
        "distances_equal": distances_equal,
        "law9": labels,
        "skill_events": skill_events,
        "skill_label_persisted": any("marcher" in event.get("label", "") for event in skill_events),
        "before": ev_before,
        "after": ev_after,
        "ok": bool(hashes_equal and distances_equal and labels["ok"] and any("marcher" in event.get("label", "") for event in skill_events)),
    }
    save("t41_d_memory", payload)
    return payload


def trace_episode(policy: MotorBranch, terrain: str, seed: int) -> dict:
    body = BipedBody(terrain, seed=seed, max_seconds=4.0)
    obs = body.observe()
    actions: list[list[float]] = []
    ball_flags: list[bool] = []
    times: list[float] = []
    ball_x: list[float] = []
    torso_x: list[float] = []
    while True:
        action = policy.act(obs).cpu().numpy()
        obs, _reward, done, info = body.step(action)
        actions.append([round(float(value), 6) for value in action])
        times.append(round(float(body.time), 6))
        torso_x.append(round(float(body.torso.position.x), 6))
        ball_flags.append(bool(any(body._ray_ball_hits)))
        if body.ball_body is not None:
            ball_x.append(round(float(body.ball_body.position.x), 6))
        if done:
            break
    return {
        "seed": seed,
        "terrain": terrain,
        "actions": actions,
        "times": times,
        "ball_flags": ball_flags,
        "ball_x": ball_x,
        "torso_x": torso_x,
        "distance": round(float(body.distance), 4),
        "fallen": bool(body.fallen),
        "steps": body.steps,
        "last_rays": body._ray_state,
    }


def bench_e(policy: MotorBranch, log: RunLog) -> dict:
    episodes = []
    for seed in (96000, 96001):
        moving = trace_episode(policy, "moving", seed)
        flat = trace_episode(policy, "flat", seed)
        # The ray range is measured to the ball's surface: its centre can be
        # beyond 4 m while the leading edge is already inside the fan.
        entry_index = next(
            (
                index
                for index, x in enumerate(moving["ball_x"])
                if x - 0.15 <= moving["torso_x"][index] + 4.0
            ),
            None,
        )
        detection_index = next((index for index, flag in enumerate(moving["ball_flags"]) if flag), None)
        latency_ms = None
        if entry_index is not None and detection_index is not None:
            latency_ms = round((moving["times"][detection_index] - moving["times"][entry_index]) * 1000.0, 1)
        length = min(len(moving["actions"]), len(flat["actions"]))
        deltas = [
            abs(moving["actions"][index][joint] - flat["actions"][index][joint])
            for index in range(length)
            for joint in range(6)
        ]
        mean_delta = round(float(np.mean(deltas)), 6) if deltas else 0.0
        max_delta = round(float(np.max(deltas)), 6) if deltas else 0.0
        episodes.append(
            {
                "seed": seed,
                "entry_step": entry_index,
                "entry_time_s": moving["times"][entry_index] if entry_index is not None else None,
                "detection_step": detection_index,
                "detection_time_s": moving["times"][detection_index] if detection_index is not None else None,
                "latency_ms": latency_ms,
                "detected": detection_index is not None,
                "mean_action_delta": mean_delta,
                "max_action_delta": max_delta,
                "distance_with_ball": moving["distance"],
                "distance_without_ball": flat["distance"],
                "distance_delta": round(moving["distance"] - flat["distance"], 4),
                "with_ball": moving,
                "without_ball": flat,
            }
        )
        log.write(
            {
                "kind": "T41-E",
                "seed": seed,
                "terrain": "moving",
                "reward": 0.0,
                "distance": moving["distance"],
                "fell": moving["fallen"],
                "steps": moving["steps"],
                "seconds": moving["times"][-1] if moving["times"] else 0.0,
                "detected": detection_index is not None,
                "latency_ms": latency_ms,
                "mean_action_delta": mean_delta,
            }
        )
    detected = sum(row["detected"] for row in episodes)
    mean_delta = round(float(np.mean([row["mean_action_delta"] for row in episodes])), 6)
    payload = {
        "schema": "numenia.s41.t41-e/1",
        "judge": {
            "detection": "au moins un rayon touche la balle sur au moins 1/2 épisodes",
            "reaction": "écart moyen des actions |Δa| > 0,01",
            "latency_reported_ms": True,
        },
        "episodes": episodes,
        "detected": detected,
        "mean_action_delta": mean_delta,
        "detection_ok": detected >= 1,
        "reaction_ok": mean_delta > 0.01,
        "ok": bool(detected >= 1 and mean_delta > 0.01),
        "note": "La balle ne collisionne pas : seules les perceptions et l'action changent.",
    }
    save("t41_e_moving", payload)
    return payload


def main() -> dict:
    torch.set_num_threads(1)
    BENCH.mkdir(parents=True, exist_ok=True)
    if (BENCH / "episodes_bench.jsonl").exists():
        (BENCH / "episodes_bench.jsonl").unlink()
    log = RunLog(path=BENCH / "episodes_bench.jsonl")
    floors_before = check_floors("avant banc d'essai")
    if not floors_before["ok"]:
        raise SystemExit("planchers S40 non tenus avant le banc : arrêt")
    policy = MotorBranch.load(BRANCH_FLAT)

    a = bench_a(policy, log)
    print(json.dumps({"T41-A": {"ok": a["ok"], "passed": a["judge"]["passed"], "total": a["judge"]["total"], "mean": a["judge"]["mean_distance"]}}, ensure_ascii=False), flush=True)
    b = bench_b(policy, log)
    print(json.dumps({"T41-B": {"ok": b["ok"], "zero_shot": b["zero_shot"]["passed"], "episodes_to_recover": b["episodes_to_recover"], "final": b["final"]["passed"]}}, ensure_ascii=False), flush=True)
    c = bench_c(policy, log)
    print(json.dumps({"T41-C": {"step": f"{c['step']['passed']}/{c['step']['total']}", "box": f"{c['box']['passed']}/{c['box']['total']}"}}, ensure_ascii=False), flush=True)
    d = bench_d(policy, log)
    print(json.dumps({"T41-D": {"ok": d["ok"], "hashes": d["hashes_equal"], "distances": d["distances_equal"], "labels": d["law9"]["ok"]}}, ensure_ascii=False), flush=True)
    e = bench_e(policy, log)
    print(json.dumps({"T41-E": {"ok": e["ok"], "detected": e["detected"], "delta": e["mean_action_delta"]}}, ensure_ascii=False), flush=True)

    floors_after = check_floors("après banc d'essai")
    summary = {
        "schema": "numenia.s41.bench-summary/1",
        "at": datetime.now(timezone.utc).isoformat(),
        "branch_flat_sha256": __import__("hashlib").sha256(BRANCH_FLAT.read_bytes()).hexdigest(),
        "policy_hash": policy.state_hash(),
        "A": {key: a[key] for key in ("ok", "judge")},
        "B": {
            "ok": b["ok"],
            "status": b["adaptation_status"],
            "generalization_ok": b["generalization_ok"],
            "zero_shot": {"passed": b["zero_shot"]["passed"], "total": b["zero_shot"]["total"]},
            "episodes_to_recover": b["episodes_to_recover"],
            "final": {"passed": b["final"]["passed"], "total": b["final"]["total"], "mean_distance": b["final"]["mean_distance"]},
            "adaptation_episodes": b["adaptation"]["episodes"],
        },
        "C": {
            "step": f"{c['step']['passed']}/{c['step']['total']}",
            "box": f"{c['box']['passed']}/{c['box']['total']}",
            "ok": c["ok"],
        },
        "D": {key: d[key] for key in ("ok", "hashes_equal", "distances_equal", "skill_label_persisted")},
        "E": {key: e[key] for key in ("ok", "detected", "mean_action_delta")},
        "floors_before": floors_before,
        "floors_after": floors_after,
        "all_ok": bool(a["ok"] and b["adaptation_status"] == "acquise" and d["ok"] and e["ok"] and floors_before["ok"] and floors_after["ok"]),
    }
    save("summary", summary)
    print(json.dumps({"summary": {"A": summary["A"]["ok"], "B": summary["B"]["ok"], "C": summary["C"], "D": summary["D"]["ok"], "E": summary["E"]["ok"], "floors": floors_after["ok"]}}, ensure_ascii=False), flush=True)
    return summary


if __name__ == "__main__":
    main()
