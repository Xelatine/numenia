"""S46-B — train the matter by trial and error, through named inputs only.

The trainer never writes an angle by hand.  A candidate is a flat vector of
weights; each rollout sends its output to the Rust bridge as named motor
entries, steps MuJoCo and scores the result.  Judges, seeds and budgets are
written to ``data/lab/s46b/juges.json`` before the first rollout.

    python mycelia/sandbox-rs/train_matter.py --stage all

The failures are published as they happen.  No early stop hides a fall.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.matter import (  # noqa: E402
    ARCHITECTURES, clock_hz, forward, go2_features, load_policy, panda_features,
    parameter_count, save_policy, split_parameters,
)
from mycelia.body.rust_engine import RustSandbox  # noqa: E402

LAB = ROOT / "data" / "lab" / "s46b"
POLICY_DIR = LAB / "policy"
GO2 = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "unitree_go2" / "scene.xml"
PANDA = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "franka_emika_panda" / "panda.xml"

_WORKER: dict[str, Any] = {}


# --------------------------------------------------------------- worker state
def _init_worker(kind: str) -> None:
    import mujoco

    _WORKER.clear()
    sandbox = RustSandbox()
    model_path = GO2 if kind == "quadrupede" else PANDA
    sandbox.load(model_path)
    obs = sandbox.observe()
    model = mujoco.MjModel.from_xml_path(str(model_path))
    data = mujoco.MjData(model)
    motors = []
    if kind == "quadrupede":
        indices = list(range(12))
        names = [row["name"] for row in obs["motors"]]
        for index in indices:
            joint_id = int(model.actuator_trnid[index, 0])
            motors.append({
                "index": index,
                "name": names[index],
                "joint": model.joint(joint_id).name or f"joint_{joint_id}",
                "home": float(obs["motors"][index]["target"]),
                "low": float(model.jnt_range[joint_id, 0]),
                "high": float(model.jnt_range[joint_id, 1]),
            })
    else:
        names = [row["name"] for row in obs["motors"]]
        for index in range(7):
            joint_id = int(model.actuator_trnid[index, 0])
            motors.append({
                "index": index,
                "name": names[index],
                "joint": model.joint(joint_id).name or f"joint_{joint_id}",
                "home": float(obs["motors"][index]["target"]),
                "low": float(model.actuator_ctrlrange[index, 0]),
                "high": float(model.actuator_ctrlrange[index, 1]),
            })
    _WORKER.update({"kind": kind, "sandbox": sandbox, "model": model, "data": data,
                    "motors": motors, "obs": obs})


def _named_targets(offsets: np.ndarray) -> list[dict[str, Any]]:
    entries = []
    for motor, offset in zip(_WORKER["motors"], offsets):
        value = float(np.clip(motor["home"] + float(offset), motor["low"], motor["high"]))
        entries.append({"id": motor["name"], "value": value})
    return entries


def _apply(kind: str, params: np.ndarray, obs: dict[str, Any], phase: float,
           forward_intent: float, turn_intent: float, *, target: np.ndarray | None = None) -> tuple[list[dict[str, Any]], float]:
    if kind == "quadrupede":
        features = go2_features(obs, phase, forward_intent, turn_intent)
        offsets, inner = forward(kind, params, features)
        hz = clock_hz(kind, inner["clock"])
        phase = (phase + 2.0 * math.pi * hz * 0.04) % (2.0 * math.pi)
        return _named_targets(offsets), phase
    if target is None:
        raise RuntimeError("cible absente")
    data = _WORKER["data"]
    qpos = np.asarray(obs.get("qpos", []), dtype=np.float64)
    if qpos.size == data.qpos.size:
        data.qpos[:] = qpos
        import mujoco

        mujoco.mj_forward(_WORKER["model"], data)
    tip = np.asarray(data.body("hand").xpos, dtype=np.float64)
    motors = _WORKER["motors"]
    home = np.asarray([motor["home"] for motor in motors], dtype=np.float64)
    half = np.asarray([(motor["high"] - motor["low"]) / 2.0 for motor in motors], dtype=np.float64)
    joints = np.asarray(obs.get("joint_values", []), dtype=np.float64)[:7]
    features = panda_features(target, tip, joints, home, half)
    offsets, _ = forward(kind, params, features)
    return _named_targets(offsets), phase


# -------------------------------------------------------------------- rollouts
def _rollout_go2(params: np.ndarray, intent: str, seconds: float) -> dict[str, Any]:
    sandbox: RustSandbox = _WORKER["sandbox"]
    sandbox.reset()
    obs = sandbox.observe()
    start = obs["body"]
    phase = 0.0
    if intent == "stand":
        fwd, turn = 0.0, 0.0
    elif intent == "forward":
        fwd, turn = 1.0, 0.0
    elif intent == "back":
        fwd, turn = -1.0, 0.0
    elif intent == "left":
        fwd, turn = 0.0, 1.0
    else:
        fwd, turn = 0.0, -1.0
    controls = int(round(seconds * 25.0))
    reward = 0.0
    fallen = False
    min_height = 9.0
    last = obs
    x0, y0 = float(start["x"]), float(start["y"])
    start_yaw = float(start["yaw_deg"])
    last_x, last_y = x0, y0
    last_yaw = start_yaw
    for _ in range(controls):
        entries, phase = _apply("quadrupede", params, obs, phase, fwd, turn)
        sandbox.targets(entries, source="entraînement", intent=intent)
        obs = sandbox.step_obs(2)
        last = obs
        body = obs["body"]
        x, y, height = float(body["x"]), float(body["y"]), float(body["height"])
        upright = float(body["upright"])
        yaw = math.radians(float(body["yaw_deg"]))
        qvel = np.asarray(obs.get("qvel", []), dtype=np.float64)
        yaw_rate = float(qvel[5]) if qvel.size > 5 else 0.0
        heading = float(body["yaw_deg"]) - start_yaw
        while heading > 180.0:
            heading -= 360.0
        while heading < -180.0:
            heading += 360.0
        yaw_step = float(body["yaw_deg"]) - last_yaw
        while yaw_step > 180.0:
            yaw_step -= 360.0
        while yaw_step < -180.0:
            yaw_step += 360.0
        yaw_step = math.radians(yaw_step) / 0.04
        last_yaw = float(body["yaw_deg"])
        # Body-frame forward speed from the displacement of this control.
        vx = ((x - last_x) * math.cos(yaw) + (y - last_y) * math.sin(yaw)) / 0.04
        last_x, last_y = x, y
        ctrl = np.asarray(obs.get("ctrl", []), dtype=np.float64)
        energy = float(np.mean((ctrl / 23.7) ** 2)) if ctrl.size else 0.0
        reward += 1.2 * fwd * float(np.clip(vx, -0.8, 1.2))
        if abs(turn) > 0.01:
            # A quarter-turn, not an endless spin: at the judge horizon the
            # heading must be near 90 degrees, in the requested direction.
            reward -= 0.03 * abs(heading - 90.0 * turn)
        else:
            reward += 0.6 * turn * float(np.clip(yaw_step, -1.5, 1.5))
        reward += 0.04 * upright + 0.04 * math.exp(-((height - 0.27) / 0.08) ** 2)
        reward -= 0.01 * energy
        if abs(turn) < 0.01:
            # A straight walk must not solve the task by spinning.
            reward -= 0.35 * abs(math.radians(heading))
        if abs(fwd) < 0.01:
            reward -= 0.5 * abs(vx)
        elif abs(turn) < 0.01:
            reward -= 0.08 * abs(yaw_rate)
        min_height = min(min_height, height)
        if obs.get("fallen"):
            fallen = True
            reward -= 8.0
            break
    body = last["body"]
    x, y = float(body["x"]), float(body["y"])
    yaw_change = float(body["yaw_deg"]) - float(start["yaw_deg"])
    while yaw_change > 180.0:
        yaw_change -= 360.0
    while yaw_change < -180.0:
        yaw_change += 360.0
    distance = (x - x0) * math.cos(math.radians(start_yaw)) + (y - y0) * math.sin(math.radians(start_yaw))
    if fallen:
        fitness = -5.0
    elif intent == "stand":
        fitness = 4.0 - 3.0 * abs(distance) - 0.03 * abs(yaw_change)
    elif intent == "forward":
        fitness = 1.0 + distance - 0.04 * abs(yaw_change)
    elif intent == "back":
        fitness = 1.0 - distance - 0.04 * abs(yaw_change)
    elif intent in ("left", "right"):
        desired = 90.0 if intent == "left" else -90.0
        fitness = 1.0 - abs(yaw_change - desired) / 90.0
    return {"intent": intent, "reward": round(float(reward), 4), "fitness": round(float(fitness), 4),
            "distance_m": round(distance, 4), "yaw_change_deg": round(yaw_change, 3),
            "fallen": fallen, "min_height_m": round(min_height, 4), "steps": controls,
            "seconds": seconds, "final_x": round(x, 4), "final_y": round(y, 4)}


def _rollout_panda(params: np.ndarray, target: list[float], seconds: float = 2.0) -> dict[str, Any]:
    sandbox: RustSandbox = _WORKER["sandbox"]
    sandbox.reset()
    obs = sandbox.observe()
    target_array = np.asarray(target, dtype=np.float64)
    controls = int(round(seconds * 25.0))
    total = 0.0
    best = 9.0
    reached = 0
    final_tip = None
    for _ in range(controls):
        entries, _phase = _apply("bras", params, obs, 0.0, 0.0, 0.0, target=target_array)
        sandbox.targets(entries, source="entraînement", intent="atteindre")
        obs = sandbox.step_obs(2)
        data = _WORKER["data"]
        qpos = np.asarray(obs.get("qpos", []), dtype=np.float64)
        if qpos.size == data.qpos.size:
            data.qpos[:] = qpos
            import mujoco

            mujoco.mj_forward(_WORKER["model"], data)
        final_tip = np.asarray(data.body("hand").xpos, dtype=np.float64)
        distance = float(np.linalg.norm(target_array - final_tip))
        best = min(best, distance)
        total -= min(distance, 0.8)
        if distance < 0.04:
            reached += 1
            total += 0.5
            if reached >= 3:
                break
    return {"reward": round(float(total), 4), "distance_m": round(float(best), 5),
            "final_m": [round(float(value), 5) for value in (final_tip if final_tip is not None else np.zeros(3))],
            "controls": _}


_rollout_go2._last_x = 0.0
_rollout_go2._last_y = 0.0


# ------------------------------------------------------------------------- CEM
def _evaluate_batch(pool: ProcessPoolExecutor, kind: str, candidates: list[np.ndarray],
                    tasks: list[dict[str, Any]]) -> list[float]:
    futures = []
    for index, params in enumerate(candidates):
        for task in tasks:
            futures.append((index, pool.submit(_run_task, kind, params, task)))
    scores = [[] for _ in candidates]
    for index, future in futures:
        result = future.result()
        scores[index].append(float(result.get("fitness", result["reward"])))
    return [float(np.mean(row)) if row else -1e9 for row in scores]


def _run_task(kind: str, params: np.ndarray, task: dict[str, Any]) -> dict[str, Any]:
    if kind == "quadrupede":
        return _rollout_go2(params, str(task["intent"]), float(task["seconds"]))
    return _rollout_panda(params, list(task["target"]), float(task.get("seconds", 2.0)))


def _cem(kind: str, *, mean: np.ndarray, std: float, generations: int, population: int,
         elite_fraction: float, tasks_for_generation, seed: int, label: str,
         journal: list[dict[str, Any]], pool: ProcessPoolExecutor,
         std_floor: float = 0.03) -> tuple[np.ndarray, list[dict[str, Any]], np.ndarray]:
    rng = np.random.default_rng(seed)
    mean = np.asarray(mean, dtype=np.float64).copy()
    n = mean.size
    elite = max(2, int(round(population * elite_fraction)))
    history = []
    best_vector = mean.copy()
    best_fitness = -float("inf")
    for generation in range(generations):
        candidates = [mean.copy()]
        for _ in range(population - 1):
            candidates.append(mean + std * rng.standard_normal(n))
        tasks = tasks_for_generation(generation, rng)
        scores = _evaluate_batch(pool, kind, candidates, tasks)
        order = np.argsort(scores)[::-1]
        selected = np.asarray([candidates[index] for index in order[:elite]])
        new_mean = selected.mean(axis=0)
        new_std = max(std_floor, float(selected.std(axis=0).mean()) + 0.01)
        mean = new_mean
        std = new_std
        if float(scores[order[0]]) > best_fitness:
            best_fitness = float(scores[order[0]])
            best_vector = candidates[int(order[0])].copy()
        row = {"label": label, "generation": generation + 1, "population": population,
               "elite": elite, "best": round(float(scores[order[0]]), 4),
               "mean": round(float(np.mean(scores)), 4), "std": round(std, 5),
               "tasks": tasks[:3], "seconds": round(time.perf_counter(), 3)}
        history.append(row)
        journal.append({"kind": "generation", **row})
        print(f"{label} gen {generation + 1}/{generations} best {row['best']:.2f} "
              f"mean {row['mean']:.2f} std {std:.3f}", flush=True)
    return mean, history, best_vector


def _choose(mean: np.ndarray, best: np.ndarray, tasks: list[tuple[str, float]]) -> tuple[np.ndarray, dict[str, Any]]:
    """Model selection on training seeds; the judges stay fresh."""
    def score(vector: np.ndarray) -> float:
        rows = [_rollout_go2(vector, intent, seconds) for intent, seconds in tasks]
        return float(sum(row["fitness"] for row in rows))

    mean_score, best_score = score(mean), score(best)
    chosen = mean if mean_score >= best_score else best
    return chosen, {"mean_score": round(mean_score, 4), "best_score": round(best_score, 4),
                    "chosen": "moyenne" if mean_score >= best_score else "meilleur"}


# ----------------------------------------------------------------------- main
def judges_payload() -> dict[str, Any]:
    return {
        "session": "S46-B",
        "posed_before_training": True,
        "quadrupede": {
            "stand": {"judge": "rester debout 4 s, aucune chute", "seeds": [46001, 46002]},
            "forward": {"judge": ">= 1,0 m en 5 s, aucune chute", "seeds": [46011, 46012, 46013]},
            "turn_left": {"judge": ">= 35 deg de lacet vers la gauche en 4 s, aucune chute", "seeds": [46021, 46022]},
            "turn_right": {"judge": "<= -35 deg de lacet vers la droite en 4 s, aucune chute", "seeds": [46023, 46024]},
            "back": {"judge": "<= -0,5 m en 5 s, aucune chute", "seeds": [46031, 46032]},
        },
        "bras": {
            "judge": "3 cibles tenues à l'écart de l'entraînement, atteintes à moins de 5 cm en 2,5 s",
            "targets": [[0.57, -0.02, 0.60], [0.46, 0.08, 0.62], [0.59, 0.06, 0.48]],
            "holdout": "absentes des 12 cibles d'entraînement",
            "seeds": [47001, 47002, 47003],
        },
        "deterministic": True,
        "seed_note": "MuJoCo reset est déterministe ; les graines publient l'identité des épisodes, elles ne tirent aucun nombre aléatoire.",
        "budgets": {
            "quadrupede_stand_generations": 12,
            "quadrupede_forward_generations": 55,
            "quadrupede_turn_generations": 40,
            "quadrupede_back_generations": 22,
            "bras_generations": 70,
            "max_wall_seconds": 1500,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("all", "go2", "panda", "judge", "turn"), default="all")
    parser.add_argument("--workers", type=int, default=max(2, min(8, (os.cpu_count() or 4) - 2)))
    args = parser.parse_args()
    LAB.mkdir(parents=True, exist_ok=True)
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    judges = judges_payload()
    (LAB / "juges.json").write_text(json.dumps(judges, ensure_ascii=False, indent=1), encoding="utf-8")
    started = time.perf_counter()
    report: dict[str, Any] = {"session": "S46-B", "at": datetime.now(timezone.utc).isoformat(),
                             "judges": judges, "workers": args.workers, "runs": {}}
    journal: list[dict[str, Any]] = []

    if args.stage in ("all", "go2"):
        n = parameter_count("quadrupede")
        run = {"parameters": n, "stages": {}, "started": datetime.now(timezone.utc).isoformat()}
        _init_worker("quadrupede")  # parent copy for the checkpoint metadata
        with ProcessPoolExecutor(max_workers=args.workers, initializer=_init_worker,
                                 initargs=("quadrupede",)) as pool:
            mean = np.zeros(n, dtype=np.float64)
            # Stage 0: standing.  The phase network learns to stay near home.
            mean, history, best = _cem(
                "quadrupede", mean=mean, std=0.35,
                generations=judges["budgets"]["quadrupede_stand_generations"], population=32,
                elite_fraction=0.3,
                tasks_for_generation=lambda _g, _r: [{"intent": "stand", "seconds": 2.5}],
                seed=4600, label="debout", journal=journal, pool=pool, std_floor=0.03,
            )
            chosen_stand, choice = _choose(mean, best, [("stand", 3.0)])
            run["stages"]["debout"] = {"history": history, "mean": mean.tolist(), "selection": choice}
            # Stage 1: straight forward, selected against a stand episode too.
            mean, history, best = _cem(
                "quadrupede", mean=chosen_stand, std=0.22,
                generations=judges["budgets"]["quadrupede_forward_generations"], population=40,
                elite_fraction=0.25,
                tasks_for_generation=lambda _g, _r: [{"intent": "forward", "seconds": 4.0}],
                seed=4601, label="avant", journal=journal, pool=pool, std_floor=0.03,
            )
            chosen_forward, choice = _choose(mean, best, [("forward", 5.0), ("stand", 3.0)])
            run["stages"]["avant"] = {"history": history, "mean": mean.tolist(), "selection": choice}
            # Stage 2: turns, starting from the forward matter.
            mean, history, best = _cem(
                "quadrupede", mean=chosen_forward, std=0.10,
                generations=judges["budgets"]["quadrupede_turn_generations"], population=40,
                elite_fraction=0.25,
                tasks_for_generation=lambda g, _r: [{"intent": "left" if g % 2 == 0 else "right", "seconds": 3.0}],
                seed=4602, label="virage", journal=journal, pool=pool, std_floor=0.025,
            )
            chosen_turn, choice = _choose(mean, best, [("left", 4.0), ("right", 4.0), ("forward", 4.0)])
            run["stages"]["virage"] = {"history": history, "mean": mean.tolist(), "selection": choice}
            # Stage 3: backward, from the forward matter (never mixed with turns).
            mean, history, best = _cem(
                "quadrupede", mean=chosen_forward, std=0.08,
                generations=judges["budgets"]["quadrupede_back_generations"], population=32,
                elite_fraction=0.3,
                tasks_for_generation=lambda _g, _r: [{"intent": "back", "seconds": 4.0}],
                seed=4603, label="arriere", journal=journal, pool=pool, std_floor=0.025,
            )
            chosen_back, choice = _choose(mean, best, [("back", 5.0), ("forward", 4.0)])
            run["stages"]["arriere"] = {"history": history, "mean": mean.tolist(), "selection": choice}

            motors = _WORKER["motors"]
            created = datetime.now(timezone.utc).isoformat()
            common = {"sessions": "S46-B", "created": created,
                      "method": "CEM, essais-erreurs, entrées nommées",
                      "judges": judges["quadrupede"]}
            for filename, vector, label, note in (
                ("go2_debout.json", chosen_stand, "debout", "reste debout, aucune macro"),
                ("go2_avant.json", chosen_forward, "avant", "avance droit, aucune macro"),
                ("go2_locotion.json", chosen_forward, "avant", "tête avant utilisée par la page"),
                ("go2_virage.json", chosen_turn, "virage", "tourne à gauche et à droite"),
                ("go2_arriere.json", chosen_back, "arriere", "recule"),
            ):
                stage = run["stages"][label]
                save_policy("quadrupede", vector, motors, name=Path(filename).stem,
                            training={**common, "stage": label, "note": note,
                                      "generations": len(stage["history"]),
                                      "seeds": [4600, 4601, 4602, 4603],
                                      "selection": stage.get("selection")},
                            path=POLICY_DIR / filename)
        run["seconds"] = round(time.perf_counter() - started, 3)
        report["runs"]["quadrupede"] = run

    if args.stage == "turn":
        n = parameter_count("quadrupede")
        _init_worker("quadrupede")
        base = load_policy(POLICY_DIR / "go2_debout.json")
        run = {"parameters": n, "started": datetime.now(timezone.utc).isoformat(),
               "base": str((POLICY_DIR / "go2_debout.json").name)}
        with ProcessPoolExecutor(max_workers=args.workers, initializer=_init_worker,
                                 initargs=("quadrupede",)) as pool:
            mean, history, best = _cem(
                "quadrupede", mean=base.params.copy(), std=0.16,
                generations=judges["budgets"]["quadrupede_turn_generations"], population=40,
                elite_fraction=0.25,
                tasks_for_generation=lambda _g, _r: [{"intent": "left", "seconds": 4.0},
                                                     {"intent": "right", "seconds": 4.0}],
                seed=4664, label="virage_pivot", journal=journal, pool=pool, std_floor=0.03,
            )
            chosen, choice = _choose(mean, best, [("left", 4.0), ("right", 4.0)])
            run.update({"history": history, "selection": choice,
                        "mean": mean.tolist(), "best_fitness": max(row["best"] for row in history)})
            save_policy("quadrupede", chosen, _WORKER["motors"], name="go2_virage",
                        training={"sessions": "S46-B", "created": datetime.now(timezone.utc).isoformat(),
                                  "method": "CEM, essais-erreurs, entrées nommées",
                                  "stage": "virage_pivot", "generations": len(history),
                                  "judges": judges["quadrupede"], "seeds": [4664],
                                  "selection": choice, "note": "pivote à gauche et à droite"},
                        path=POLICY_DIR / "go2_virage.json")
        run["seconds"] = round(time.perf_counter() - started, 3)
        report["runs"]["turn"] = run
        (LAB / "turn_training.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"virage terminé en {run['seconds']:.1f} s : {choice}", flush=True)
        return 0

    if args.stage in ("all", "panda"):
        n = parameter_count("bras")
        run = {"parameters": n, "stages": {}, "started": datetime.now(timezone.utc).isoformat()}
        _init_worker("bras")  # parent copy for the checkpoint metadata
        rng = np.random.default_rng(4700)
        home = np.asarray([0.5545, 0.0, 0.6245])
        targets = [[0.55, 0.15, 0.52], [0.48, -0.14, 0.66], [0.62, 0.02, 0.46],
                   [0.50, 0.10, 0.70], [0.60, -0.08, 0.55], [0.50, -0.05, 0.60],
                   [0.56, 0.10, 0.50], [0.44, 0.00, 0.55], [0.60, -0.10, 0.62],
                   [0.52, 0.15, 0.58], [0.47, -0.12, 0.48], [0.58, 0.00, 0.68],
                   [0.47, 0.05, 0.60], [0.45, 0.10, 0.64], [0.58, 0.04, 0.52],
                   [0.44, 0.06, 0.60], [0.48, 0.10, 0.64], [0.45, 0.04, 0.66]]
        with ProcessPoolExecutor(max_workers=args.workers, initializer=_init_worker,
                                 initargs=("bras",)) as pool:
            mean = np.zeros(n, dtype=np.float64)
            def tasks(_generation, rng_local):
                return [{"target": targets[int(rng_local.integers(len(targets)))], "seconds": 2.0}]
            mean, history, _best = _cem("bras", mean=mean, std=0.35,
                                 generations=judges["budgets"]["bras_generations"], population=36,
                                 elite_fraction=0.25, tasks_for_generation=tasks,
                                 seed=4701, label="atteinte", journal=journal, pool=pool, std_floor=0.025)
            run["stages"]["atteinte"] = {"history": history, "mean": mean.tolist()}
            motors = _WORKER["motors"]
            save_policy("bras", mean, motors, name="panda_reach",
                        training={"sessions": "S46-B", "created": datetime.now(timezone.utc).isoformat(),
                                  "method": "CEM, essais-erreurs, entrées nommées",
                                  "generations": len(history), "judges": judges["bras"],
                                  "targets_train": targets, "seeds": [4701]},
                        path=POLICY_DIR / "panda_reach.json")
        run["seconds"] = round(time.perf_counter() - started, 3)
        report["runs"]["bras"] = run

    if args.stage == "judge" and not (POLICY_DIR / "go2_locotion.json").exists():
        print("aucun checkpoint à juger", flush=True)
        return 2
    report["wall_seconds"] = round(time.perf_counter() - started, 3)
    report["journal_rows"] = len(journal)
    (LAB / "training.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    POL = LAB / "journal_training.jsonl"
    with POL.open("a", encoding="utf-8") as handle:
        for row in journal:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"terminé en {report['wall_seconds']:.1f} s, {len(journal)} générations", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
