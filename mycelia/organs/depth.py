"""S48 — declared depth organ, isolated behind a typed interface.

The organ is a sensor.  It receives one RGB frame and returns relative nearness
for three sides (left, centre, right).  It never receives a motor target, never
imports the S40 core, and never writes a file outside its declared report.

The weights stay in ``data/models/s48`` (ignored by Git).  The manifest in
``data/lab/s48/organs/manifest.json`` is the source of truth: name, revision,
source, SHA-256, bytes, Apache-2.0 licence and law-9 label.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "lab" / "s48" / "organs" / "manifest.json"
MODEL_DIR = ROOT / "data" / "models" / "s48" / "depth-anything-v2-small"
LABEL = "organe-depth-anything-v2-small-5426e4f0"
CODE = 20
OUTPUT_SCHEMA = "depth.sides/1"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_manifest(manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check every declared byte before any tensor is loaded."""
    manifest = manifest or load_manifest()
    problems: list[str] = []
    for key in ("name", "version", "source", "license", "files", "law9", "interface"):
        if not manifest.get(key):
            problems.append(f"champ manquant : {key}")
    weights = [item for item in manifest.get("files", []) if item.get("name") == "model.safetensors"]
    if len(weights) != 1:
        problems.append("un seul fichier de poids attendu")
    for item in manifest.get("files", []):
        path = MODEL_DIR / item["name"]
        if not path.exists():
            problems.append(f"fichier absent : {item['name']}")
            continue
        if path.stat().st_size != int(item["bytes"]):
            problems.append(f"taille différente : {item['name']}")
        if _sha256(path) != item["sha256"]:
            problems.append(f"sha256 différent : {item['name']}")
    law9 = manifest.get("law9") or {}
    if law9.get("coverage") != 1.0 or law9.get("code") != CODE or law9.get("label") != LABEL:
        problems.append("étiquette loi 9 incomplète")
    if (manifest.get("license") or {}).get("spdx") != "Apache-2.0":
        problems.append("licence différente de Apache-2.0")
    return {"ok": not problems, "problems": problems, "weights_bytes": manifest.get("weights_bytes"),
            "install_bytes": manifest.get("install_bytes"), "parameters": manifest.get("parameters")}


class DepthOrgan:
    """Lazy loader.  Construction verifies the manifest; loading verifies bytes."""

    def __init__(self, *, device: str | None = None, manifest_path: Path = MANIFEST):
        self.manifest_path = manifest_path
        self.manifest = load_manifest(manifest_path)
        self.verification = verify_manifest(self.manifest)
        if not self.verification["ok"]:
            raise RuntimeError("organe depth refusé : " + "; ".join(self.verification["problems"]))
        self.requested_device = device
        self.device = None
        self.processor = None
        self.model = None
        self.load_ms = None
        self.calls = 0

    def load(self) -> "DepthOrgan":
        if self.model is not None:
            return self
        import torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation

        started = time.perf_counter()
        self.device = self.requested_device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = AutoImageProcessor.from_pretrained(str(MODEL_DIR), local_files_only=True)
        self.model = AutoModelForDepthEstimation.from_pretrained(
            str(MODEL_DIR), local_files_only=True, use_kernels=False
        ).to(self.device).eval()
        self.load_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return self

    def _image(self, value: Any) -> Image.Image:
        if isinstance(value, Image.Image):
            image = value.convert("RGB")
        elif isinstance(value, np.ndarray) and value.ndim == 3 and value.shape[2] == 3:
            array = np.asarray(value)
            if array.dtype != np.uint8:
                array = np.clip(array, 0, 255).astype(np.uint8)
            image = Image.fromarray(array, mode="RGB")
        else:
            raise TypeError("entrée attendue : image RGB (PIL ou uint8 HxWx3)")
        if image.width < 32 or image.height < 32:
            raise ValueError("image trop petite")
        return image

    def receive(self, request: dict[str, Any]) -> dict[str, Any]:
        """Validate the named protocol input before any tensor is touched.

        Shape: ``{type: "image.rgb", id: "frame", value: uint8[H,W,3]}``.
        A ``type`` other than ``image.rgb`` is refused: the organ has no motor
        input and no text input in S48.
        """
        if not isinstance(request, dict):
            raise TypeError("entrée nommée attendue : {type, id, value}")
        if request.get("type") != "image.rgb":
            raise ValueError(f"type refusé par l'organe : {request.get('type')!r}")
        if not isinstance(request.get("id"), str) or not request["id"].strip():
            raise ValueError("id d'entrée manquant")
        if "value" not in request:
            raise ValueError("valeur d'image manquante")
        return self.describe(request["value"])

    def describe(self, value: Any) -> dict[str, Any]:
        """One typed call: image -> depth.sides/1.  No motor field exists."""
        if self.model is None:
            self.load()
        import torch

        image = self._image(value)
        started = time.perf_counter()
        inputs = self.processor(images=image, return_tensors="pt")
        inputs = {key: tensor.to(self.device) for key, tensor in inputs.items()}
        with torch.inference_mode():
            output = self.model(**inputs).predicted_depth
            depth = torch.nn.functional.interpolate(
                output[None, ...], size=(image.height, image.width), mode="bilinear", align_corners=False
            )[0, 0].detach().float().cpu().numpy()
        latency_ms = (time.perf_counter() - started) * 1000.0
        self.calls += 1
        # Larger predicted depth means closer (verified against MuJoCo inverse
        # depth on 2026-12-12, correlation +0.91 before the graft).
        low, high = np.percentile(depth, [2.0, 98.0])
        nearness = np.clip((depth - low) / max(high - low, 1e-6), 0.0, 1.0)
        top, bottom = int(image.height * 0.25), int(image.height * 0.75)
        band = nearness[top:bottom, :]
        thirds = np.array_split(band, 3, axis=1)
        sides = [float(part.mean()) for part in thirds]
        order = np.argsort(sides)[::-1]
        nearest = int(order[0])
        confidence = float(sides[order[0]] - sides[order[1]])
        grid_tensor = torch.tensor(nearness, dtype=torch.float32)[None, None]
        grid = torch.nn.functional.adaptive_avg_pool2d(grid_tensor, (12, 16))[0, 0].cpu().numpy()
        payload = {
            "ok": True,
            "organ": self.manifest["name"],
            "version": self.manifest["version"],
            "role": "sensor",
            "input_type": "image.rgb",
            "output_type": OUTPUT_SCHEMA,
            "zones": [round(value, 6) for value in sides],
            "nearest_zone": nearest,
            "confidence": round(confidence, 6),
            "depth_grid": [[round(float(value), 6) for value in row] for row in grid],
            "latency_ms": round(latency_ms, 3),
            "law9": {"code": CODE, "label": LABEL, "coverage": 1.0},
            "writes": [],
        }
        canonical = json.dumps(
            {key: payload[key] for key in ("zones", "nearest_zone", "depth_grid", "version")},
            sort_keys=True, separators=(",", ":"),
        )
        payload["output_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return payload

    def budget(self, image: Any, repeats: int = 5) -> dict[str, Any]:
        if self.model is None:
            self.load()
        import torch

        latencies = []
        for _ in range(repeats):
            latencies.append(float(self.describe(image)["latency_ms"]))
        vram = None
        if self.device == "cuda":
            vram = int(torch.cuda.max_memory_allocated())
        return {
            "device": self.device,
            "load_ms": self.load_ms,
            "latency_ms_median": round(float(np.median(latencies)), 3),
            "latency_ms_min": round(float(np.min(latencies)), 3),
            "latency_ms_max": round(float(np.max(latencies)), 3),
            "weights_bytes": self.manifest["weights_bytes"],
            "install_bytes": self.manifest["install_bytes"],
            "parameters": self.manifest["parameters"],
            "vram_bytes": vram,
        }
