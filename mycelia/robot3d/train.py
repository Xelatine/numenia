"""ARS local pour la branche moteur-vision 3D — aucun gradient dans le simulateur.

Every episode is logged as its own JSONL line: seed, iteration, direction, sign,
reward, distance, fall, control steps.  Budgets are per episode and wall clock;
selection uses validation seeds, never the frozen official seeds.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .branch import MotorVisionBranch
from .world import HumanoidWorld


@dataclass
class ARSConfig:
    directions: int = 8
    top: int = 4
    step_size: float = 0.02
    noise: float = 0.03
    max_episodes: int = 600
    max_seconds: float = 180.0
    seed: int = 4200
    max_update_norm: float = 0.5
    mode: str = "stand"
    task: str = "stand"
    scene: str = "flat"
    episode_seconds: float = 10.0
    threshold: float = 0.0
    validation_seeds: list[int] = field(default_factory=list)
    validation_every: int = 10
    select_best: bool = True


def rollout(policy: MotorVisionBranch, world: HumanoidWorld, mode: str) -> dict[str, Any]:
    observation = world.observe()
    reward = 0.0
    steps = 0
    info: dict[str, Any] = {"distance": 0.0, "fallen": False, "height": 0.0, "upright": 0.0, "box_pushed": 0.0}
    while True:
        action = policy.act(observation, mode=mode)
        observation, step_reward, done, info = world.step(action)
        reward += step_reward
        steps += 1
        if done:
            break
    return {
        "reward": round(float(reward), 4),
        "distance": round(float(info["distance"]), 4),
        "fell": bool(info["fallen"]),
        "steps": int(steps),
        "seconds": round(float(world.time), 4),
        "height": round(float(info["height"]), 4),
        "upright": round(float(info["upright"]), 4),
        "box_pushed": round(float(info["box_pushed"]), 4),
    }


def evaluate(
    policy: MotorVisionBranch,
    scene: str,
    seeds: list[int],
    *,
    mode: str = "stand",
    task: str = "stand",
    seconds: float = 10.0,
    threshold: float = 0.0,
    pass_on_push: bool = False,
    log: Path | None = None,
    kind: str = "eval",
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for seed in seeds:
        world = HumanoidWorld(scene, seed=seed, max_seconds=seconds, task=task)
        row = rollout(policy, world, mode)
        world.close()
        row.update({"seed": int(seed), "kind": kind, "scene": scene, "mode": mode})
        rows.append(row)
        if log is not None:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    mean_box = round(float(np.mean([row["box_pushed"] for row in rows])), 4)
    if task == "stand":
        # P1/P2 judge survival only; a standing robot does not owe forward metres.
        passed = sum(1 for row in rows if not row["fell"])
    elif pass_on_push:
        passed = sum(1 for row in rows if row["box_pushed"] >= threshold)
    else:
        passed = sum(1 for row in rows if not row["fell"] and row["distance"] >= threshold)
    return {
        "kind": kind,
        "scene": scene,
        "mode": mode,
        "episodes": rows,
        "mean_distance": round(float(np.mean([row["distance"] for row in rows])), 4),
        "mean_seconds": round(float(np.mean([row["seconds"] for row in rows])), 4),
        "best_distance": round(float(np.max([row["distance"] for row in rows])), 4),
        "mean_box_pushed": mean_box,
        "falls": int(sum(row["fell"] for row in rows)),
        "passed": int(passed),
        "total": len(rows),
        "threshold": threshold,
    }


def train_ars(
    policy: MotorVisionBranch,
    make_world: Callable[[int], HumanoidWorld],
    *,
    seeds: list[int],
    config: ARSConfig,
    journal: Path | None = None,
    progress: Callable[[dict], None] | None = None,
) -> dict[str, Any]:
    policy.mode = config.mode
    theta = policy.flat_parameters(config.mode)
    n = theta.size
    rng = np.random.default_rng(config.seed)
    episodes = 0
    iteration = 0
    started = time.perf_counter()
    history: list[dict] = []
    validation_history: list[dict] = []

    # The CPG-only (or zero) policy is a real candidate: training must beat it,
    # not merely move away from it.
    initial = evaluate(policy, config.scene, config.validation_seeds, mode=config.mode, task=config.task, seconds=config.episode_seconds, threshold=config.threshold)
    best_score = float(initial["mean_distance"]) - 2.0 * float(initial["falls"]) / max(initial["total"], 1)
    if config.task == "stand":
        best_score = float(initial["mean_seconds"]) - 2.0 * float(initial["falls"])
    if config.task == "push":
        best_score = float(initial["mean_box_pushed"]) - 0.1 * float(initial["falls"])
    best_theta = theta.copy()
    best_iteration = 0
    best_episode = 0
    validation_history.append({"iteration": 0, "episodes": 0, "score": round(best_score, 4), **{k: initial[k] for k in ("mean_distance", "mean_seconds", "passed", "total", "falls")}})

    while episodes < config.max_episodes and (time.perf_counter() - started) < config.max_seconds:
        deltas = rng.standard_normal((config.directions, n))
        rewards_pos: list[float] = []
        rewards_neg: list[float] = []
        rows_all: list[dict] = []
        for index, delta in enumerate(deltas):
            seed = int(seeds[(episodes + index) % len(seeds)])
            for sign, store_r in ((1.0, rewards_pos), (-1.0, rewards_neg)):
                policy.set_flat_parameters(theta + sign * config.noise * delta, config.mode)
                world = make_world(seed)
                row = rollout(policy, world, config.mode)
                world.close()
                episodes += 1
                store_r.append(row["reward"])
                rows_all.append(row)
                if journal is not None:
                    journal.parent.mkdir(parents=True, exist_ok=True)
                    with journal.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps({
                            "kind": "train", "episode": episodes, "iteration": iteration,
                            "direction": index, "sign": "plus" if sign > 0 else "minus",
                            "seed": seed, "mode": config.mode, "scene": config.scene,
                            **{key: row[key] for key in ("reward", "distance", "fell", "steps", "seconds")},
                            "wall": round(time.time(), 6),
                        }, ensure_ascii=False) + "\n")
            if (time.perf_counter() - started) >= config.max_seconds:
                break
        all_rewards = rewards_pos + rewards_neg
        spread = float(np.std(all_rewards)) or 1e-6
        ranking = sorted(range(len(deltas)), key=lambda i: max(rewards_pos[i], rewards_neg[i]), reverse=True)[: config.top]
        update = np.zeros(n, dtype=np.float64)
        for index in ranking:
            advantage = (rewards_pos[index] - rewards_neg[index]) / spread
            update += advantage * deltas[index]
        update *= config.step_size / (max(len(ranking), 1) * config.noise)
        norm = float(np.linalg.norm(update))
        if norm > config.max_update_norm:
            update *= config.max_update_norm / norm
        theta = theta + update
        policy.set_flat_parameters(theta, config.mode)
        iteration += 1

        score = float(np.mean([row["distance"] for row in rows_all])) - 2.0 * float(sum(row["fell"] for row in rows_all)) / max(len(rows_all), 1)
        if iteration % max(1, config.validation_every) == 0:
            validation = evaluate(policy, config.scene, config.validation_seeds, mode=config.mode, task=config.task, seconds=config.episode_seconds, threshold=config.threshold)
            score = float(validation["mean_distance"]) - 2.0 * float(validation["falls"]) / max(validation["total"], 1)
            if config.task == "stand":
                score = float(validation["mean_seconds"]) - 2.0 * float(validation["falls"])
            if config.task == "push":
                score = float(validation["mean_box_pushed"]) - 0.1 * float(validation["falls"])
            validation_history.append({"iteration": iteration, "episodes": episodes, "score": round(score, 4), **{k: validation[k] for k in ("mean_distance", "mean_seconds", "passed", "total", "falls")}})
            if score > best_score:
                best_score = score
                best_theta = theta.copy()
                best_iteration = iteration
                best_episode = episodes
        entry = {
            "iteration": iteration, "episodes": episodes,
            "mean_reward": round(float(np.mean(all_rewards)), 4),
            "mean_distance": round(float(np.mean([row["distance"] for row in rows_all])), 4),
            "falls": int(sum(row["fell"] for row in rows_all)),
            "score": round(score, 4), "best_score": round(best_score, 4),
            "update_norm": round(norm, 5), "wall_seconds": round(time.perf_counter() - started, 3),
        }
        history.append(entry)
        if progress is not None:
            progress(entry)

    policy.set_flat_parameters(best_theta if config.select_best else theta, config.mode)
    return {
        "episodes": episodes,
        "iterations": iteration,
        "selected_iteration": best_iteration if config.select_best else iteration,
        "selected_episode": best_episode if config.select_best else episodes,
        "selected_score": round(best_score, 4),
        "validation_history": validation_history,
        "wall_seconds": round(time.perf_counter() - started, 3),
        "history": history,
        "parameters": int(n),
        "config": {
            "directions": config.directions, "top": config.top, "step_size": config.step_size,
            "noise": config.noise, "max_episodes": config.max_episodes, "max_seconds": config.max_seconds,
            "seed": config.seed, "mode": config.mode, "task": config.task, "scene": config.scene,
            "episode_seconds": config.episode_seconds,
        },
    }