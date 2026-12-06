"""Apprentissage moteur local — Augmented Random Search (ARS).

Nothing is downloaded and no gradient crosses the simulator.  ARS samples
directions in parameter space, runs one episode per direction and sign, and
keeps the best half.  Every rollout is written as its own JSONL line: seed,
iteration, direction, sign, reward, distance, fall, control steps.  The budget
is per episode (fixed seeds, fixed control steps), never an average that hides
a failed run.

The same trainer is used for the first walk and for adaptation: adaptation is
the same loop started from the learned parameters with a smaller noise.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
import torch

from .body import BipedBody
from .policy import MotorBranch


@dataclass
class ARSConfig:
    directions: int = 10
    top: int = 4
    step_size: float = 0.02
    noise: float = 0.03
    max_episodes: int = 1200
    max_seconds: float = 600.0
    seed: int = 4100
    base_seed: int = 41000
    max_update_norm: float = 0.35
    label: str = "flat"
    # Selecting the best training iterate is model selection, not a test;
    # adaptation turns it off because it stops on an explicit evaluation.
    select_best: bool = True
    validation_seeds: list[int] = field(default_factory=list)
    validation_every: int = 10


@dataclass
class RunLog:
    path: Path | None = None
    rows: list[dict] = field(default_factory=list)

    def write(self, row: dict) -> None:
        self.rows.append(row)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")


@torch.no_grad()
def rollout(
    policy: MotorBranch,
    body: BipedBody,
    *,
    seed: int,
    random_action: bool = False,
) -> dict:
    """One complete episode, from the first sensor reading to the fall/timeout."""
    obs = body.observe()
    rng = np.random.default_rng(seed + 7919)
    reward = 0.0
    steps = 0
    info: dict[str, Any] = {"distance": 0.0, "fallen": False, "contacts": [False, False], "height": 0.0, "pitch": 0.0}
    while True:
        if random_action:
            action = rng.uniform(-1.0, 1.0, size=body.action_size)
        else:
            action = policy.act(obs).cpu().numpy()
        obs, step_reward, done, info = body.step(action)
        reward += step_reward
        steps += 1
        if done:
            break
    return {
        "seed": int(seed),
        "reward": round(float(reward), 4),
        "distance": round(float(info["distance"]), 4),
        "fell": bool(info["fallen"]),
        "steps": int(steps),
        "seconds": round(float(body.time), 4),
        "contacts_end": list(info["contacts"]),
        "height_end": round(float(info["height"]), 4),
    }


def evaluate(
    policy: MotorBranch,
    terrain: str,
    seeds: list[int],
    *,
    max_seconds: float = 4.0,
    perturbation: dict | None = None,
    pushable: bool = False,
    log: RunLog | None = None,
    kind: str = "eval",
    **body_kwargs: Any,
) -> dict:
    rows = []
    for seed in seeds:
        body = BipedBody(
            terrain,
            seed=seed,
            max_seconds=max_seconds,
            perturbation=perturbation,
            pushable=pushable,
            **body_kwargs,
        )
        row = rollout(policy, body, seed=seed)
        row.update({"kind": kind, "terrain": terrain})
        rows.append(row)
        if log is not None:
            log.write({**row, "wall": round(time.time(), 6)})
    passed = [row for row in rows if not row["fell"] and row["distance"] >= 1.0]
    return {
        "kind": kind,
        "terrain": terrain,
        "episodes": rows,
        "mean_distance": round(float(np.mean([row["distance"] for row in rows])), 4),
        "best_distance": round(float(np.max([row["distance"] for row in rows])), 4),
        "falls": int(sum(row["fell"] for row in rows)),
        "passed": len(passed),
        "total": len(rows),
        "threshold_m": 1.0,
    }


def train_ars(
    policy: MotorBranch,
    make_body: Callable[[int], BipedBody],
    *,
    seeds: list[int],
    config: ARSConfig,
    journal: RunLog | None = None,
    progress: Callable[[dict], None] | None = None,
    on_iteration: Callable[[dict, MotorBranch], bool | None] | None = None,
) -> dict:
    theta = policy.flat_parameters()
    n = theta.size
    rng = np.random.default_rng(config.seed)
    episodes = 0
    iteration = 0
    started = time.perf_counter()
    history: list[dict] = []
    best_score = -float("inf")
    best_theta = theta.copy()
    best_iteration = 0
    best_episode = 0
    validation_history: list[dict] = []

    while episodes < config.max_episodes and (time.perf_counter() - started) < config.max_seconds:
        deltas = rng.standard_normal((config.directions, n))
        rewards_pos: list[float] = []
        rewards_neg: list[float] = []
        rollouts_pos: list[dict] = []
        rollouts_neg: list[dict] = []
        for index, delta in enumerate(deltas):
            seed = int(seeds[(episodes + index) % len(seeds)])
            for sign, store_r, store_roll in ((1.0, rewards_pos, rollouts_pos), (-1.0, rewards_neg, rollouts_neg)):
                policy.set_flat_parameters(theta + sign * config.noise * delta)
                body = make_body(seed)
                row = rollout(policy, body, seed=seed)
                episodes += 1
                store_r.append(row["reward"])
                store_roll.append(row)
                if journal is not None:
                    journal.write(
                        {
                            "kind": "train",
                            "episode": episodes,
                            "iteration": iteration,
                            "direction": index,
                            "sign": "plus" if sign > 0 else "minus",
                            "seed": seed,
                            "terrain": config.label,
                            **{key: row[key] for key in ("reward", "distance", "fell", "steps", "seconds")},
                            "wall": round(time.time(), 6),
                        }
                    )
            # The wall clock budget is checked inside the loop too: a big
            # direction count must not overshoot a small time budget.
            if (time.perf_counter() - started) >= config.max_seconds:
                break

        all_rewards = rewards_pos + rewards_neg
        spread = float(np.std(all_rewards)) or 1e-6
        ranking = sorted(
            range(len(deltas)),
            key=lambda index: max(rewards_pos[index], rewards_neg[index]),
            reverse=True,
        )[: config.top]
        update = np.zeros(n, dtype=np.float64)
        for index in ranking:
            advantage = (rewards_pos[index] - rewards_neg[index]) / spread
            update += advantage * deltas[index]
        update *= config.step_size / (max(len(ranking), 1) * config.noise)
        norm = float(np.linalg.norm(update))
        if norm > config.max_update_norm:
            update *= config.max_update_norm / norm
        theta = theta + update
        policy.set_flat_parameters(theta)
        iteration += 1

        rows = rollouts_pos + rollouts_neg
        # Selecting on the training batch is noisy.  When validation seeds are
        # given, model selection uses them -- never the official test seeds.
        score = float(np.mean([row["distance"] - 2.0 * float(row["fell"]) for row in rows]))
        selection_score = score
        if config.validation_seeds and iteration % config.validation_every == 0:
            validation = evaluate(policy, config.label, list(config.validation_seeds), max_seconds=4.0)
            selection_score = float(validation["mean_distance"]) - 2.0 * float(validation["falls"]) / max(validation["total"], 1)
            validation_history.append(
                {
                    "iteration": iteration,
                    "episodes": episodes,
                    "mean_distance": validation["mean_distance"],
                    "passed": validation["passed"],
                    "total": validation["total"],
                    "falls": validation["falls"],
                    "score": round(selection_score, 4),
                }
            )
        if selection_score > best_score:
            best_score = selection_score
            best_theta = theta.copy()
            best_iteration = iteration
            best_episode = episodes
        entry = {
            "iteration": iteration,
            "episodes": episodes,
            "mean_distance": round(float(np.mean([r["distance"] for r in rows])), 4),
            "best_distance": round(float(np.max([r["distance"] for r in rows])), 4),
            "mean_reward": round(float(np.mean(all_rewards)), 4),
            "selection_score": round(selection_score, 4),
            "update_norm": round(norm, 5),
            "wall_seconds": round(time.perf_counter() - started, 3),
        }
        history.append(entry)
        if progress is not None:
            progress(entry)
        if on_iteration is not None and on_iteration(entry, policy):
            break

    # Keep the best iterate seen, not whichever one the last noisy update left,
    # unless the caller stopped deliberately on its own evaluation.
    policy.set_flat_parameters(best_theta if config.select_best else theta)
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
            "directions": config.directions,
            "top": config.top,
            "step_size": config.step_size,
            "noise": config.noise,
            "max_episodes": config.max_episodes,
            "max_seconds": config.max_seconds,
            "seed": config.seed,
            "base_seed": config.base_seed,
            "label": config.label,
            "selection": "meilleure itération sur graines de validation (distance - 2 par chute)" if config.validation_seeds else "meilleure itération sur les graines d'entraînement",
        },
    }


def train_seeds(count: int, base: int = 41000) -> list[int]:
    return [int(base + index) for index in range(count)]


def eval_seeds(count: int, base: int = 91000) -> list[int]:
    return [int(base + index) for index in range(count)]
