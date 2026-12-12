"""S48 — deterministic synthetic depth scenes for the first organ.

The organ is a sensor, not a brain.  This module only builds RGB frames and a
ground-truth depth buffer for measurement.  It never touches the S40 core, the
matter or a motor.

A scene is: floor, back wall, two coloured boxes, one fixed camera.  Boxes move
and change size with the seed.  The depth buffer comes from MuJoCo, not from
the organ: it is the independent judge used by the ablation test.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "data" / "models" / "s48" / "dataset"
WIDTH, HEIGHT = 240, 180
SCENE_SCHEMA = "numenia.s48.depth-scene/1"


@dataclass(frozen=True)
class Scene:
    rgb: np.ndarray
    depth: np.ndarray
    valid: np.ndarray
    boxes: list[dict[str, float]]
    seed: int


def _xml(boxes: list[dict[str, float]]) -> str:
    parts = [
        '<mujoco><visual><global offwidth="320" offheight="240"/></visual><worldbody>',
        '<light pos="0 -1 3" dir="0 1 -1" diffuse="0.9 0.9 0.9"/>',
        '<geom name="floor" type="plane" size="4 4 0.05" rgba=".58 .58 .58 1"/>',
        '<geom name="wall" type="box" pos="0 2.35 1.2" size="3 .08 1.2" rgba=".42 .46 .52 1"/>',
    ]
    for index, box in enumerate(boxes):
        parts.append(
            f'<body name="box{index}" pos="{box["x"]:.4f} {box["y"]:.4f} {box["z"]:.4f}">'
            f'<geom type="box" size="{box["sx"]:.4f} {box["sy"]:.4f} {box["sz"]:.4f}" '
            f'rgba="{box["r"]:.3f} {box["g"]:.3f} {box["b"]:.3f} 1"/></body>'
        )
    parts.append(
        '<camera name="cam" pos="0 -2.2 0.98" xyaxes="1 0 0 0 0.22 0.975" fovy="58"/>'
        "</worldbody></mujoco>"
    )
    return "".join(parts)


def make_scene(seed: int) -> Scene:
    import mujoco

    rng = np.random.default_rng(int(seed))
    boxes = []
    for _ in range(2):
        sx = float(rng.uniform(0.12, 0.34))
        sy = float(rng.uniform(0.12, 0.34))
        sz = float(rng.uniform(0.14, 0.42))
        boxes.append(
            {
                "x": float(rng.uniform(-0.95, 0.95)),
                "y": float(rng.uniform(0.25, 1.85)),
                "z": sz,
                "sx": sx,
                "sy": sy,
                "sz": sz,
                "r": float(rng.uniform(0.15, 0.95)),
                "g": float(rng.uniform(0.15, 0.95)),
                "b": float(rng.uniform(0.15, 0.95)),
            }
        )
    model = mujoco.MjModel.from_xml_string(_xml(boxes))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    renderer = mujoco.Renderer(model, height=HEIGHT, width=WIDTH)
    try:
        renderer.update_scene(data, camera="cam")
        rgb = renderer.render().copy()
        renderer.enable_depth_rendering()
        renderer.update_scene(data, camera="cam")
        depth = renderer.render().copy().astype(np.float32)
    finally:
        renderer.close()
    valid = np.isfinite(depth) & (depth > 0) & (depth < 20.0)
    depth = np.where(valid, depth, 20.0).astype(np.float32)
    return Scene(rgb=rgb, depth=depth, valid=valid, boxes=boxes, seed=int(seed))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_split(name: str, count: int, seed: int, *, root: Path = DATASET) -> dict[str, Any]:
    split = root / name
    split.mkdir(parents=True, exist_ok=True)
    rows = []
    for index in range(count):
        scene_seed = int(seed + index)
        scene = make_scene(scene_seed)
        image = Image.fromarray(scene.rgb)
        image_path = split / f"{index:04d}.png"
        depth_path = split / f"{index:04d}.npy"
        image.save(image_path)
        np.save(depth_path, scene.depth.astype(np.float16))
        rows.append(
            {
                "index": index,
                "seed": scene_seed,
                "image": str(image_path.relative_to(root)).replace("\\", "/"),
                "depth": str(depth_path.relative_to(root)).replace("\\", "/"),
                "image_sha256": _sha256_bytes(image_path.read_bytes()),
                "depth_sha256": _sha256_bytes(depth_path.read_bytes()),
                "boxes": scene.boxes,
                "valid_fraction": float(scene.valid.mean()),
            }
        )
    return {"name": name, "seed": int(seed), "count": count, "rows": rows}


def build_dataset(
    root: Path = DATASET,
    *,
    train: int = 120,
    val: int = 20,
    cal: int = 20,
    test: int = 40,
    seed: int = 48000,
) -> dict[str, Any]:
    """Build the four splits and seal the test set before any organ call."""
    root.mkdir(parents=True, exist_ok=True)
    splits = {
        "train": build_split("train", train, seed + 1000, root=root),
        "val": build_split("val", val, seed + 2000, root=root),
        "cal": build_split("cal", cal, seed + 3000, root=root),
        "test": build_split("test", test, seed + 4000, root=root),
    }
    manifest = {
        "schema": SCENE_SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "width": WIDTH,
        "height": HEIGHT,
        "seed": seed,
        "splits": {key: {"seed": value["seed"], "count": value["count"], "rows": value["rows"]} for key, value in splits.items()},
        "test_sealed_before_distillation": True,
        "test_teacher_calls_before_seal": 0,
        "note": "Synthetic MuJoCo scenes. The organ sees RGB only; the depth buffer is the independent judge.",
    }
    (root / "dataset.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def load_manifest(root: Path = DATASET) -> dict[str, Any]:
    return json.loads((root / "dataset.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    print(json.dumps(build_dataset(), indent=1)[:800])
