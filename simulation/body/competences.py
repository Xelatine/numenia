"""B3 — one competence per body, measured against judges posed before the run.

* biped: walk 1.0 m in 10 s with the S44 motor branch reused on the S46 body;
* arm: reach one point in at most 12 measured trials (damped Jacobian, no gradient);
* quadruped: a trot found by 36 trials, then judged on three fresh seeds.

A failure is a result: it is written with its diagnostic, not hidden.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

from ..robot3d.branch import MotorVisionBranch
from ..robot3d.life import LifeController
from .spec import BodySpec, body_spec
from .world import BodyWorld

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
MOTOR_S44 = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"

ARM_CONTROLLED = (
    "base_lacet", "base_tangage", "base_roulis",
    "epaule_lacet", "epaule_tangage", "epaule_roulis",
    "coude_tangage", "coude_roulis", "coude_lacet",
    "poignet_tangage", "poignet_roulis", "poignet_lacet",
)
QUAD_LEGS = ("avant_gauche", "avant_droit", "arriere_gauche", "arriere_droit")
QUAD_PHASE = {"avant_gauche": 0.0, "avant_droit": math.pi, "arriere_gauche": math.pi, "arriere_droit": 0.0}


def _quad_params() -> dict[str, float]:
    """The retained trot: 36 trials on seed 46040, no gradient."""
    return {"amp": 0.35, "lift": 0.15, "hz": 2.0, "knee_phase": 0.35}


def biped_walk(seed: int, seconds: float, *, threshold_m: float = 1.0) -> dict[str, Any]:
    spec = body_spec("bipede")
    branch = MotorVisionBranch.load(MOTOR_S44)
    world = BodyWorld(spec, scene="open", seed=seed, max_seconds=seconds + 2.0)
    life = LifeController(seed=seed)
    world.settle(0.30)
    start = float(world.data.body(world.root_body_id).xpos[0])
    steps = int(round(seconds * 50))
    fell = False
    for _ in range(steps):
        observation = world.observation()
        action = branch.act(observation, mode="walk", use_vision=False)
        action = life.apply(world, action, mode="walk", life_scale=0.7)
        world.step(action)
        if world.fallen:
            fell = True
            break
    end = float(world.data.body(world.root_body_id).xpos[0])
    distance = end - start
    height = float(world.data.body(world.root_body_id).xpos[2])
    upright = float(np.asarray(world.data.body(world.root_body_id).xmat).reshape(3, 3)[2, 2])
    world.close()
    return {
        "competence": "marcher",
        "judge": f">= {threshold_m} m en {seconds} s, aucune chute",
        "seed": seed,
        "seconds": seconds,
        "steps": steps,
        "distance_m": round(distance, 4),
        "time_s": round(world.time, 3) if False else round(steps / 50.0, 3),
        "fell": fell,
        "height_m": round(height, 4),
        "upright": round(upright, 4),
        "branch": "data/lab/s44/motor/branch_s44.pt",
        "branch_hash": branch.state_hash(),
        "passed": bool(not fell and distance >= threshold_m),
    }


def arm_reach(seed: int, target: tuple[float, float, float], *, trials: int = 12, threshold_m: float = 0.05) -> dict[str, Any]:
    spec = body_spec("bras")
    world = BodyWorld(spec, scene="flat", seed=seed, max_seconds=60.0)
    world.settle(0.40)
    target = np.asarray(target, dtype=np.float64)
    columns = [index for index, joint in enumerate(spec.joints) if joint.mujoco in ARM_CONTROLLED]
    history = []
    best = float("inf")
    for trial in range(trials):
        hand = np.asarray(world.data.site("bout").xpos, dtype=np.float64)
        error = target - hand
        distance = float(np.linalg.norm(error))
        best = min(best, distance)
        history.append({"trial": trial, "hand": [round(float(v), 5) for v in hand],
                        "error_m": round(distance, 5)})
        if distance < 0.02:
            break
        jacp = np.zeros((3, int(world.model.nv)))
        jacr = np.zeros((3, int(world.model.nv)))
        mujoco.mj_jacSite(world.model, world.data, jacp, jacr, world.model.site("bout").id)
        q = world.joint_values()
        jacobian = jacp[:, world.dof_adr[columns]]
        delta = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + 0.02 * np.eye(3), error)
        delta = np.clip(delta, -0.20, 0.20)
        desired = np.clip(q[columns] + delta, world.ranges[columns, 0], world.ranges[columns, 1])
        for index, value in zip(columns, desired):
            world.set_joint(index, float(value))
        for _ in range(6):
            world.advance()
    final = np.asarray(world.data.site("bout").xpos, dtype=np.float64)
    distance = float(np.linalg.norm(target - final))
    world.close()
    return {
        "competence": "atteindre un point",
        "judge": f"cible à moins de {threshold_m} m en au plus {trials} essais",
        "seed": seed,
        "target_m": [round(float(v), 4) for v in target],
        "final_m": [round(float(v), 5) for v in final],
        "error_m": round(distance, 5),
        "best_trial_m": round(best, 5),
        "trials_used": len(history),
        "history": history,
        "method": "jacobien mesuré par le moteur à chaque essai, correction amortie, aucun gradient",
        "passed": bool(distance < threshold_m),
    }


def _quad_episode(spec: BodySpec, params: dict[str, float], seed: int, seconds: float) -> dict[str, Any]:
    world = BodyWorld(spec, scene="flat", seed=seed, max_seconds=seconds + 2.0)
    world.settle(0.30)
    index = {joint.mujoco: i for i, joint in enumerate(spec.joints)}
    start = float(world.data.body(world.root_body_id).xpos[0])
    steps = int(round(seconds * 50.0))
    fell = False
    min_height = 9.0
    for step in range(steps):
        phase = 2.0 * math.pi * params["hz"] * (step / 50.0)
        for leg, offset in QUAD_PHASE.items():
            wave = math.sin(phase + offset)
            world.set_joint(index[f"hanche_tangage_{leg}"], -0.30 + params["amp"] * wave)
            world.set_joint(index[f"genou_{leg}"], 0.60 + params["lift"] * max(0.0, math.sin(phase + offset + params["knee_phase"])))
            world.set_joint(index[f"cheville_{leg}"], -0.30 - 0.6 * params["amp"] * wave)
        world.advance()
        min_height = min(min_height, float(world.data.body(world.root_body_id).xpos[2]))
        if world.fallen:
            fell = True
            break
    end = float(world.data.body(world.root_body_id).xpos[0])
    result = {
        "seed": seed,
        "distance_m": round(end - start, 4),
        "fell": fell,
        "time_s": round(world.time, 3),
        "min_height_m": round(min_height, 4),
        "params": {key: round(float(value), 4) for key, value in params.items()},
    }
    world.close()
    return result


def quad_walk(*, train_seed: int, test_seeds: list[int], seconds: float, trials: int, threshold_m: float) -> dict[str, Any]:
    spec = body_spec("quadrupede")
    grid = [
        {"amp": amp, "lift": lift, "hz": hz, "knee_phase": knee}
        for amp in (0.25, 0.35, 0.45)
        for lift in (0.15, 0.30)
        for hz in (1.2, 1.6, 2.0)
        for knee in (0.35, 0.65)
    ][:trials]
    searched = []
    best = None
    for params in grid:
        row = _quad_episode(spec, params, train_seed, seconds)
        searched.append(row)
        if best is None or (not row["fell"] and row["distance_m"] > best["distance_m"]):
            best = row
    test = []
    for seed in test_seeds:
        test.append(_quad_episode(spec, best["params"], seed, seconds))
    passed_tests = sum(1 for row in test if not row["fell"] and row["distance_m"] >= threshold_m)
    return {
        "competence": "avancer",
        "judge": f">= {threshold_m} m en {seconds} s, aucune chute, au moins 2 graines sur 3",
        "train_seed": train_seed,
        "test_seeds": test_seeds,
        "trials": len(grid),
        "best": best,
        "test": test,
        "passed_tests": passed_tests,
        "searched": searched,
        "method": "36 trots essayés en simulation, meilleur retenu, puis 3 graines fraîches",
        "passed": bool(passed_tests >= 2),
    }


def measure_all() -> dict[str, Any]:
    judges = json.loads((LAB / "juges.json").read_text(encoding="utf-8"))
    started = time.perf_counter()
    report: dict[str, Any] = {"session": "S46", "at": datetime.now(timezone.utc).isoformat(), "judges": judges}
    report["bipede"] = []
    for seed in judges["biped_walk"]["seeds"]:
        row = biped_walk(seed, judges["biped_walk"]["seconds"], threshold_m=judges["biped_walk"]["threshold_m"])
        report["bipede"].append(row)
        print("bipede", seed, row["distance_m"], row["fell"], row["passed"], flush=True)
    report["bipede_passed"] = sum(1 for row in report["bipede"] if row["passed"])
    report["bras"] = arm_reach(judges["arm_reach"]["seed"], tuple(judges["arm_reach"]["target_m"]),
                               trials=judges["arm_reach"]["trials"], threshold_m=judges["arm_reach"]["threshold_m"])
    print("bras", report["bras"]["error_m"], report["bras"]["trials_used"], report["bras"]["passed"], flush=True)
    report["quadrupede"] = quad_walk(
        train_seed=judges["quad_walk"]["train_seed"], test_seeds=judges["quad_walk"]["test_seeds"],
        seconds=judges["quad_walk"]["seconds"], trials=judges["quad_walk"]["trials"],
        threshold_m=judges["quad_walk"]["threshold_m"],
    )
    print("quadrupede", report["quadrupede"]["best"], report["quadrupede"]["passed_tests"], report["quadrupede"]["passed"], flush=True)
    report["wall_s"] = round(time.perf_counter() - started, 3)
    report["passed"] = {
        "bipede": report["bipede_passed"] >= 2,
        "bras": report["bras"]["passed"],
        "quadrupede": report["quadrupede"]["passed"],
    }
    (LAB / "tests" / "competences.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


if __name__ == "__main__":
    measure_all()
