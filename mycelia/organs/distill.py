"""S48 — the matter learns the organ's description, never its weights.

The student is a small convolutional network born with random weights.  It
learns to predict the depth grid produced by the organ.  It is not a copy of
the organ: the architecture differs, the initialisation is random, and no
organ tensor is loaded into it.

The student checkpoint carries a law-9 sidecar ledger (code 22, label
``né-par-distillation``).  The teaching journal is written separately, one line
per training example (code 21).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[2]
STUDENT = ROOT / "data" / "models" / "s48" / "depth_student.pt"
BEFORE = ROOT / "data" / "models" / "s48" / "depth_student_before.pt"
LEDGER = ROOT / "data" / "lab" / "s48" / "distillation" / "student-law9.json"
JOURNAL = ROOT / "data" / "lab" / "s48" / "distillation" / "journal.jsonl"
SCHEMA = "numenia.s48.depth-student/1"
TEACH_CODE = 21
STUDENT_CODE = 22
TEACH_LABEL = "enseignement reçu de organe-depth-anything-v2-small"
STUDENT_LABEL = "représentation de matière née par distillation, S48"


class DepthStudent(nn.Module):
    """96x96 RGB -> 12x16 relative nearness.  About 15k parameters."""

    def __init__(self) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, 5, stride=2, padding=2), nn.ReLU(inplace=True),
            nn.Conv2d(16, 32, 3, stride=2, padding=1), nn.ReLU(inplace=True),
            nn.Conv2d(32, 32, 3, stride=1, padding=1), nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d((12, 16)),
        )
        self.head = nn.Conv2d(32, 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.head(self.features(x)))[:, 0]


def _image_tensor(image) -> torch.Tensor:
    from PIL import Image

    if not isinstance(image, Image.Image):
        image = Image.fromarray(np.asarray(image, dtype=np.uint8), mode="RGB")
    image = image.convert("RGB").resize((96, 96), Image.BILINEAR)
    array = np.asarray(image, dtype=np.float32) / 255.0
    return torch.from_numpy(array).permute(2, 0, 1)


def make_student(seed: int = 48042) -> DepthStudent:
    torch.manual_seed(int(seed))
    return DepthStudent()


def save_checkpoint(model: DepthStudent, path: Path, *, metadata: dict[str, Any]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {key: value.detach().cpu() for key, value in model.state_dict().items()}
    torch.save({"schema": SCHEMA, "state_dict": state, "metadata": metadata}, path)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    ledger = {
        "schema": "numenia.law9.distilled/1",
        "code": STUDENT_CODE,
        "label": STUDENT_LABEL,
        "coverage": 1.0,
        "parameters": int(sum(value.numel() for value in state.values())),
        "tensors": [
            {"name": name, "shape": list(value.shape), "parameters": int(value.numel()),
             "code": STUDENT_CODE, "label": STUDENT_LABEL}
            for name, value in state.items()
        ],
        "checkpoint": str(path.relative_to(ROOT)).replace("\\", "/"),
        "checkpoint_sha256": sha,
        "teacher_weights_copied": 0,
    }
    if path == STUDENT:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps(ledger, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"path": path, "sha256": sha, "parameters": ledger["parameters"]}


def load_student(path: Path = STUDENT, *, strict: bool = True) -> tuple[DepthStudent, dict[str, Any]]:
    blob = torch.load(path, map_location="cpu", weights_only=False)
    if blob.get("schema") != SCHEMA:
        raise ValueError("schéma d'élève inconnu")
    model = DepthStudent()
    model.load_state_dict(blob["state_dict"], strict=strict)
    model.eval()
    metadata = {key: value for key, value in blob.items() if key != "state_dict"}
    metadata["state_dict"] = blob["state_dict"]
    metadata["checkpoint_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return model, metadata


def train_student(
    examples: list[tuple[Any, list[list[float]]]],
    *,
    epochs: int = 180,
    seed: int = 48043,
    device: str | None = None,
    log: bool = True,
    model: DepthStudent | None = None,
) -> tuple[DepthStudent, dict[str, Any]]:
    """MSE distillation on teacher grids.  Returns a trained, evaluated student.

    When ``model`` is given, training starts from that exact checkpoint.  The
    build passes the same model whose random initialisation it measured, so the
    before/after comparison uses one initialisation, not two.
    """
    torch.manual_seed(int(seed))
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = (model if model is not None else DepthStudent()).to(device)
    initial = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-3)
    xs = torch.stack([_image_tensor(image) for image, _ in examples]).to(device)
    ys = torch.tensor(np.asarray([grid for _, grid in examples], dtype=np.float32), device=device)
    generator = torch.Generator(device="cpu").manual_seed(int(seed))
    history = []
    model.train()
    for epoch in range(1, epochs + 1):
        order = torch.randperm(len(xs), generator=generator).to(device)
        total = 0.0
        for start in range(0, len(xs), 16):
            index = order[start:start + 16]
            prediction = model(xs[index])
            loss = torch.nn.functional.mse_loss(prediction, ys[index])
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            total += float(loss.detach()) * len(index)
        history.append({"epoch": epoch, "mse": total / len(xs)})
        if log and (epoch == 1 or epoch % 30 == 0 or epoch == epochs):
            print(f"distillation epoch {epoch:03d} mse {history[-1]['mse']:.6f}", flush=True)
    model.eval()
    metadata = {
        "schema": SCHEMA,
        "born": "local",
        "initialization": "random",
        "seed": int(seed),
        "teacher": "organe-depth-anything-v2-small-5426e4f0",
        "teacher_weights_copied": 0,
        "epochs": int(epochs),
        "train_cases": len(examples),
        "loss": "mse",
        "final_train_mse": history[-1]["mse"],
        "history": history,
        "law9": {"code": STUDENT_CODE, "label": STUDENT_LABEL, "coverage": 1.0},
        "bias_check": {
            "initial_max_abs": float(max(float(value.abs().max()) for value in initial.values())),
            "not_identical": any(
                not torch.equal(initial[name], value.detach().cpu()) for name, value in model.state_dict().items()
            ),
        },
    }
    return model, metadata


def predict_grid(model: DepthStudent, image, *, device: str | None = None) -> list[list[float]]:
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = model.to(device).eval()
    with torch.inference_mode():
        output = model(_image_tensor(image)[None].to(device))[0].cpu().numpy()
    return [[round(float(value), 6) for value in row] for row in output]


def pairwise_accuracy(
    predicted_grid: list[list[float]],
    pairs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Success = the closer ground-truth point has the larger predicted nearness."""
    correct = 0
    for pair in pairs:
        a, b = pair["a"], pair["b"]
        # Grid cells are 16 columns x 12 rows over the 240x180 image.
        pa = predicted_grid[min(11, int(a["y"] * 12 / 180))][min(15, int(a["x"] * 16 / 240))]
        pb = predicted_grid[min(11, int(b["y"] * 12 / 180))][min(15, int(b["x"] * 16 / 240))]
        # ``a`` is the closer point in the pair manifest.
        correct += int(pa > pb)
    return {"correct": correct, "total": len(pairs), "rate": round(correct / max(len(pairs), 1), 4)}


def make_pairs(depth: np.ndarray, valid: np.ndarray, *, seed: int, count: int = 12) -> list[dict[str, Any]]:
    """Pick pixel pairs with a real ground-truth depth gap (ratio >= 1.4)."""
    rng = np.random.default_rng(int(seed))
    ys, xs = np.nonzero(valid & (depth > 0.2) & (depth < 15.0))
    if len(xs) < 40:
        return []
    pairs = []
    attempts = 0
    while len(pairs) < count and attempts < count * 80:
        attempts += 1
        i, j = rng.integers(0, len(xs), size=2)
        da, db = float(depth[ys[i], xs[i]]), float(depth[ys[j], xs[j]])
        if da <= 0 or db <= 0:
            continue
        if max(da, db) / min(da, db) < 1.4:
            continue
        near, far = ((xs[i], ys[i], da), (xs[j], ys[j], db)) if da < db else ((xs[j], ys[j], db), (xs[i], ys[i], da))
        pairs.append({
            "a": {"x": int(near[0]), "y": int(near[1]), "depth": round(float(near[2]), 5)},
            "b": {"x": int(far[0]), "y": int(far[1]), "depth": round(float(far[2]), 5)},
        })
    return pairs


def write_journal(rows: list[dict[str, Any]], path: Path = JOURNAL) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()
