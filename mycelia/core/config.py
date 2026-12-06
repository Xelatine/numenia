"""S39 — configuration du cerveau unifié.

The skeleton is deliberately small enough to be trained on the machine that
serves it, but it is a complete decoder-only transformer: BPE, token and
position embeddings, pre-norm blocks, causal multi-head attention, residual
streams, an MLP, a softmax next-token head, and local training only.

No weight is ever loaded from an external model.  ``ModelConfig`` describes the
body; ``TrainConfig`` describes the local run.  The detector chooses the safe
size from the measured device, never the reverse.
"""

from __future__ import annotations

import json
import os
import random
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import torch

DEFAULT_VOCAB = 8192
DEFAULT_CONTEXT = 256
DEFAULT_D_MODEL = 384
DEFAULT_LAYERS = 8
DEFAULT_HEADS = 6
DEFAULT_FF = 1536


@dataclass(frozen=True)
class ModelConfig:
    vocab_size: int = DEFAULT_VOCAB
    context: int = DEFAULT_CONTEXT
    d_model: int = DEFAULT_D_MODEL
    n_layers: int = DEFAULT_LAYERS
    n_heads: int = DEFAULT_HEADS
    d_ff: int = DEFAULT_FF
    dropout: float = 0.05
    tie_weights: bool = True
    lora_rank: int = 8

    def __post_init__(self) -> None:
        if self.vocab_size < 256:
            raise ValueError("vocab_size must be at least 256")
        if self.context < 16:
            raise ValueError("context must be at least 16")
        if self.d_model % self.n_heads:
            raise ValueError("d_model must be divisible by n_heads")
        if self.d_ff < self.d_model:
            raise ValueError("d_ff must be at least d_model")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in [0, 1)")

    @property
    def head_dim(self) -> int:
        return self.d_model // self.n_heads

    def parameter_estimate(self) -> int:
        """Approximate parameter count before construction (tied head)."""
        embed = self.vocab_size * self.d_model + self.context * self.d_model
        attn = 4 * self.d_model * self.d_model
        mlp = 2 * self.d_model * self.d_ff
        norms = 4 * self.d_model
        return embed + self.n_layers * (attn + mlp + norms) + 2 * self.d_model

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TrainConfig:
    seed: int = 42
    batch_size: int = 16
    grad_accum: int = 4
    seq_len: int = DEFAULT_CONTEXT
    lr: float = 3e-4
    min_lr: float = 3e-5
    weight_decay: float = 0.1
    warmup: int = 100
    max_steps: int = 1200
    eval_interval: int = 100
    log_interval: int = 20
    grad_clip: float = 1.0
    identity_replay: float = 0.12
    device: str = "auto"
    dtype: str = "bf16"
    output_dir: str = "data/lab/s39/core/checkpoints"

    def resolve_device(self) -> str:
        if self.device != "auto":
            return self.device
        return "cuda" if torch.cuda.is_available() else "cpu"

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["device"] = self.resolve_device()
        return result


@dataclass
class MachineProfile:
    platform: str
    python: str
    cpu_count: int
    ram_gb: float
    cuda: bool
    gpu: str | None
    vram_gb: float | None
    torch: str
    chosen: dict[str, int]
    rationale: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def configure_runtime() -> None:
    """Deterministic, CPU-friendly defaults for this repository."""
    os.environ.setdefault("PYTHONHASHSEED", "42")
    torch.set_num_threads(min(4, max(1, os.cpu_count() or 1)))
    try:
        torch.set_float32_matmul_precision("high")
    except Exception:
        pass


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    # CUDA kernels are deterministic where the implementation allows it.
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def _ram_gb() -> float:
    """Read physical RAM without adding a dependency.

    Windows: ctypes GlobalMemoryStatusEx.  POSIX: sysconf.  The value is only a
    cadrage input; a failed read is published as 0, never guessed.
    """
    try:
        if sys.platform == "win32":
            import ctypes

            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(MemoryStatus)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return round(status.ullTotalPhys / 1e9, 2)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9, 2)
    except Exception:
        return 0.0


def detect_machine() -> MachineProfile:
    """Measure the host and choose a conservative level of the architecture."""
    import platform as _platform

    cuda = torch.cuda.is_available()
    gpu = torch.cuda.get_device_name(0) if cuda else None
    vram = round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2) if cuda else None
    ram = _ram_gb()
    cpu = os.cpu_count() or 1

    # The task's envelope is 6-8 layers, 4-8 heads, d_model 256-512.  On 8 GB
    # VRAM, 8x384x6 is safe at context 256 with bf16 and leaves room for the
    # optimizer and a sandbox copy.  Below 6 GB we step down, never up silently.
    if cuda and vram and vram >= 7.5:
        chosen = {"n_layers": 8, "d_model": 384, "n_heads": 6, "context": 256, "vocab_size": 8192}
        rationale = "8 couches / 384 / 6 têtes : tient en bf16 avec marge sur 8 Go."
    elif cuda and vram and vram >= 5.5:
        chosen = {"n_layers": 6, "d_model": 320, "n_heads": 5, "context": 256, "vocab_size": 8192}
        rationale = "6 couches / 320 / 5 têtes : marge réduite sur GPU."
    else:
        chosen = {"n_layers": 6, "d_model": 256, "n_heads": 4, "context": 192, "vocab_size": 4096}
        rationale = "6 couches / 256 / 4 têtes : repli CPU, entraînement plus court."
    return MachineProfile(
        platform=_platform.platform(),
        python=sys.version.split()[0],
        cpu_count=cpu,
        ram_gb=ram,
        cuda=cuda,
        gpu=gpu,
        vram_gb=vram,
        torch=torch.__version__,
        chosen=chosen,
        rationale=rationale,
    )


def model_config_from_profile(profile: MachineProfile) -> ModelConfig:
    levels = profile.chosen
    d_model = int(levels["d_model"])
    return ModelConfig(
        vocab_size=int(levels["vocab_size"]),
        context=int(levels["context"]),
        d_model=d_model,
        n_layers=int(levels["n_layers"]),
        n_heads=int(levels["n_heads"]),
        d_ff=4 * d_model,
    )


def save_json(path: str | Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))
