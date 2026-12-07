#!/usr/bin/env python3
"""S42 vision: build the 48x48 two-frame dataset, train the CNN and the guard.

Classes: 0 empty, 1 static ball, 2 moving ball.  The pair is (previous frame,
current frame); static and empty pairs are identical, a moving pair is not.
The CNN is trained by supervision on frames rendered by the same head camera
used live.  The guard head is a small learned map from visual features to a
brace offset; it is supervised, and the verdict says so.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402

OUT = ROOT / "data" / "lab" / "s42" / "vision"
BRANCH = ROOT / "data" / "lab" / "s42" / "motor" / "branch_s42.pt"


def brace_target(action_size: int = 20) -> np.ndarray:
    target = np.zeros(action_size, dtype=np.float32)
    target[0] = -0.28   # waist: lean back
    target[4] = -0.55   # shoulders: arms forward
    target[7] = -0.55
    target[6] = -0.30
    target[9] = -0.30
    target[12] = 0.10
    target[17] = 0.10
    target[13] = 0.25
    target[18] = 0.25
    target[14] = -0.12
    target[19] = -0.12
    return target


def shift_image(image: np.ndarray, shift: tuple[int, int]) -> np.ndarray:
    if shift == (0, 0):
        return image
    return np.roll(image, shift, axis=(0, 1))


def make_pair(world: HumanoidWorld, position: tuple[float, float, float], delta: tuple[float, float, float], label: int, shift: tuple[int, int] = (0, 0)) -> np.ndarray:
    if label == 0:
        world.set_ball((100.0, 100.0, 100.0))
        mujoco.mj_forward(world.model, world.data)
        first = world.render_vision()
        return np.stack([first, shift_image(first.copy(), shift)])
    world.set_ball(position)
    mujoco.mj_forward(world.model, world.data)
    first = world.render_vision()
    second_position = (position[0] + delta[0], position[1] + delta[1], position[2] + delta[2])
    world.set_ball(second_position if label == 2 else position)
    mujoco.mj_forward(world.model, world.data)
    second = shift_image(world.render_vision(), shift)
    return np.stack([first, second])


def build_dataset(count_per_class: int, seed_base: int) -> tuple[np.ndarray, np.ndarray]:
    world = HumanoidWorld("moving", seed=seed_base, max_seconds=1.0, task="stand", vision=True)
    rng = np.random.default_rng(seed_base)
    frames: list[np.ndarray] = []
    labels: list[int] = []
    for label in (0, 1, 2):
        for _ in range(count_per_class):
            distance = float(rng.uniform(1.3, 3.8))
            yaw = float(rng.uniform(-0.52, 0.52))
            pitch = float(rng.uniform(-0.40, 0.40))
            position = (
                distance * math.cos(yaw) * math.cos(pitch),
                distance * math.sin(yaw),
                1.58 + distance * math.sin(pitch),
            )
            if label == 2:
                delta = (float(rng.uniform(-0.20, 0.05)), float(rng.uniform(-0.35, 0.35)), float(rng.uniform(-0.12, 0.12)))
            else:
                delta = (0.0, 0.0, 0.0)
            # The ego-motion experiment (global 1-2 px shift) is archived in
            # train_shift.json: it fell to 0.733 val and 0/2 live, so the
            # published encoder uses the stationary-pair dataset.
            frames.append(make_pair(world, position, delta, label, shift=(0, 0)))
            labels.append(label)
    world.close()
    order = rng.permutation(len(frames))
    return np.asarray(frames, dtype=np.uint8)[order], np.asarray(labels, dtype=np.int64)[order]


def generate() -> dict:
    started = time.perf_counter()
    train_x, train_y = build_dataset(200, 43220)
    val_x, val_y = build_dataset(40, 43210)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "dataset.npz", train_x=train_x, train_y=train_y, val_x=val_x, val_y=val_y)
    summary = {
        "train": int(train_x.shape[0]), "val": int(val_x.shape[0]),
        "shape": list(train_x.shape[1:]), "classes": ["vide", "statique", "mobile"],
        "train_seeds": "43220", "val_seeds": "43210",
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    (OUT / "dataset.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return summary


def train() -> dict:
    started = time.perf_counter()
    data = np.load(OUT / "dataset.npz")
    train_x = torch.as_tensor(data["train_x"], dtype=torch.float32) / 255.0
    train_y = torch.as_tensor(data["train_y"], dtype=torch.long)
    val_x = torch.as_tensor(data["val_x"], dtype=torch.float32) / 255.0
    val_y = torch.as_tensor(data["val_y"], dtype=torch.long)
    branch = MotorVisionBranch.load(BRANCH)
    optimizer = torch.optim.Adam(branch.vision.parameters(), lr=1e-3)
    best_accuracy = -1.0
    best_state = copy.deepcopy(branch.vision.state_dict())
    history = []
    for epoch in range(30):
        branch.vision.train()
        permutation = torch.randperm(train_x.shape[0])
        total_loss = 0.0
        for start in range(0, train_x.shape[0], 64):
            index = permutation[start : start + 64]
            optimizer.zero_grad()
            logits = branch.vision(train_x[index])
            loss = F.cross_entropy(logits, train_y[index])
            loss.backward()
            optimizer.step()
            total_loss += float(loss) * index.numel()
        branch.vision.eval()
        with torch.no_grad():
            predictions = branch.vision(val_x).argmax(dim=1)
        accuracy = float((predictions == val_y).float().mean())
        history.append({"epoch": epoch + 1, "loss": round(total_loss / train_x.shape[0], 5), "val_accuracy": round(accuracy, 4)})
        if accuracy > best_accuracy:
            best_accuracy = accuracy
            best_state = copy.deepcopy(branch.vision.state_dict())
    branch.vision.load_state_dict(best_state)
    branch.vision.eval()
    with torch.no_grad():
        predictions = branch.vision(val_x).argmax(dim=1)
    per_class = {}
    for label, name in enumerate(("vide", "statique", "mobile")):
        mask = val_y == label
        per_class[name] = {"accuracy": round(float((predictions[mask] == val_y[mask]).float().mean()), 4), "total": int(mask.sum())}
    confusion = torch.zeros(3, 3, dtype=torch.int64)
    for truth, predicted in zip(val_y.tolist(), predictions.tolist()):
        confusion[truth, predicted] += 1

    # The guard is a learned linear map from the frozen visual features to a
    # brace offset.  Moving frames ask for the brace, still/empty frames ask
    # for zero.  Supervision, not reward; disclosed as such.
    branch.vision.eval()
    with torch.no_grad():
        train_features = branch.vision.features(train_x)
    target = torch.zeros(train_x.shape[0], 20)
    target[train_y == 2] = torch.as_tensor(brace_target(), dtype=torch.float32)
    guard = torch.optim.Adam(branch.reaction.parameters(), lr=5e-3)
    for epoch in range(120):
        guard.zero_grad()
        prediction = branch.reaction(train_features)
        loss = F.mse_loss(prediction, target)
        loss.backward()
        guard.step()
    with torch.no_grad():
        guard_error = float(F.mse_loss(branch.reaction(train_features), target))
        static_delta = float(branch.reaction(train_features[train_y == 1]).abs().mean())
        moving_delta = float(branch.reaction(train_features[train_y == 2]).abs().mean())

    code = branch.mark_skill(
        "voir le mouvement",
        "voir le mouvement, appris en simu S42",
        "S42-V-600",
        names=[name for name in branch.parameter_names() if name.startswith("vision.") or name.startswith("reaction.")],
        extra={"val_accuracy": round(best_accuracy, 4), "classes": 3, "frames": "2x48x48"},
    )
    artifact = branch.save(BRANCH, meta={"vision_accuracy": round(best_accuracy, 4), "vision_law9": code})
    summary = {
        "best_val_accuracy": round(best_accuracy, 4),
        "per_class": per_class,
        "confusion": confusion.tolist(),
        "guard_mse": round(guard_error, 6),
        "guard_static_mean_abs": round(static_delta, 6),
        "guard_moving_mean_abs": round(moving_delta, 6),
        "law9_code": code,
        "artifact_sha256": artifact,
        "history": history[-6:],
        "wall_seconds": round(time.perf_counter() - started, 3),
    }
    (OUT / "train.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("best_val_accuracy", "per_class", "confusion", "guard_mse", "guard_static_mean_abs", "guard_moving_mean_abs", "law9_code", "wall_seconds")}, ensure_ascii=False), flush=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["data", "train", "all"], default="all")
    args = parser.parse_args()
    if args.stage in ("data", "all"):
        generate()
    if args.stage in ("train", "all"):
        train()


if __name__ == "__main__":
    main()