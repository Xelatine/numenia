"""S48 — the orchestrator decides *when* to call an organ, never what to do.

Two layers:

1. a geometric route: an RGB frame with a vision intent goes to the depth
   organ; text goes nowhere (there is no language organ in S48);
2. a learned error gate: a linear model predicts the student's expected grid
   error from the student's own uncertainty and the image contrast.  The gate
   is born locally from calibration cases; it is never downloaded.

The gate writes no motor, no core weight and no organ weight.  It only returns
a boolean ``call``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "data" / "lab" / "s48" / "orchestrator" / "gate.json"
VISION_INTENTS = {"observer", "eviter", "depth", "voir"}


def geometric_route(request: dict[str, Any]) -> str | None:
    if request.get("type") == "image.rgb" and str(request.get("intent", "observer")) in VISION_INTENTS:
        return "depth-anything-v2-small"
    return None


def image_features(image, grid: list[list[float]]) -> list[float]:
    import numpy as np
    from PIL import Image

    if not isinstance(image, Image.Image):
        image = Image.fromarray(np.asarray(image, dtype=np.uint8), mode="RGB")
    grey = np.asarray(image.convert("L").resize((64, 48)), dtype=np.float32) / 255.0
    values = np.asarray(grid, dtype=np.float32)
    return [
        float(values.std()),
        float(values.mean()),
        float(values.max() - values.min()),
        float(grey.std()),
        float(grey.mean()),
    ]


class ErrorGate:
    """Tiny locally trained linear model: features -> expected grid MAE."""

    def __init__(self, weights: list[float] | None = None, mean: list[float] | None = None,
                 scale: list[float] | None = None, threshold: float | None = None):
        self.weights = weights
        self.mean = mean
        self.scale = scale
        self.threshold = threshold

    def _x(self, features: list[float]) -> np.ndarray:
        x = np.asarray(features, dtype=np.float64)
        if self.mean is not None and self.scale is not None:
            x = (x - np.asarray(self.mean)) / np.maximum(np.asarray(self.scale), 1e-9)
        return np.concatenate([[1.0], x])

    def predict(self, features: list[float]) -> float:
        if self.weights is None:
            return 0.0
        return float(self._x(features) @ np.asarray(self.weights))

    def should_call(self, features: list[float]) -> bool:
        return self.threshold is not None and self.predict(features) > self.threshold

    @classmethod
    def fit(cls, rows: list[tuple[list[float], float]], *, call_quantile: float = 0.8) -> "ErrorGate":
        x = np.asarray([row[0] for row in rows], dtype=np.float64)
        y = np.asarray([row[1] for row in rows], dtype=np.float64)
        mean = x.mean(axis=0)
        scale = x.std(axis=0)
        scale[scale < 1e-9] = 1.0
        z = np.concatenate([np.ones((len(x), 1)), (x - mean) / scale], axis=1)
        weights, *_ = np.linalg.lstsq(z, y, rcond=None)
        prediction = z @ weights
        ss_res = float(np.sum((y - prediction) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2)) or 1e-12
        threshold = float(np.quantile(prediction, call_quantile))
        return cls([float(value) for value in weights], [float(value) for value in mean],
                   [float(value) for value in scale], threshold)

    def metrics(self, rows: list[tuple[list[float], float]]) -> dict[str, float]:
        if self.weights is None:
            return {"r2": 0.0, "mae": 0.0}
        y = np.asarray([row[1] for row in rows], dtype=np.float64)
        prediction = np.asarray([self.predict(row[0]) for row in rows], dtype=np.float64)
        ss_res = float(np.sum((y - prediction) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2)) or 1e-12
        return {"r2": round(1.0 - ss_res / ss_tot, 4),
                "mae": round(float(np.mean(np.abs(y - prediction))), 6)}

    def state(self, *, r2: float, cases: int, call_rate: float) -> dict[str, Any]:
        return {
            "schema": "numenia.s48.error-gate/1",
            "born": "local",
            "downloaded": False,
            "weights": self.weights,
            "mean": self.mean,
            "scale": self.scale,
            "threshold": self.threshold,
            "r2_calibration": round(float(r2), 4),
            "training_cases": int(cases),
            "call_rate_calibration": round(float(call_rate), 4),
            "role": "decide whether to call the organ; never writes the decision",
        }

    @classmethod
    def load(cls, path: Path = GATE) -> "ErrorGate":
        blob = json.loads(path.read_text(encoding="utf-8"))
        return cls(blob["weights"], blob["mean"], blob["scale"], blob["threshold"])

    def save(self, path: Path = GATE, **metadata: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.state(**metadata), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
