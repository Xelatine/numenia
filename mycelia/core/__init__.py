"""Numenia S39 — a single local decoder-only transformer.

The public surface is intentionally small:

* :class:`ModelConfig` and :class:`TrainConfig` — the measured architecture;
* :class:`UnifiedNumenia` — token/position embeddings, pre-norm residual
  blocks, causal attention and a tied next-token head;
* :class:`OriginLedger` — law 9 labels stored with every parameter;
* :class:`CoreTokenizer` — the locally trained BPE;
* :class:`Sandbox` — a cloned copy, adapter-only fine-tuning, labelled delta,
  identity gate and verdict.

``mycelia.brain`` remains the historical sparse reference and is never imported
by this package.
"""

from .config import (
    MachineProfile,
    ModelConfig,
    TrainConfig,
    detect_machine,
    model_config_from_profile,
    set_seed,
)
from .model import UnifiedNumenia, count_parameters
from .origins import OriginLedger
from .sandbox import CoreSandbox
from .tokenizer import CoreTokenizer

Sandbox = CoreSandbox

__all__ = [
    "MachineProfile",
    "ModelConfig",
    "TrainConfig",
    "UnifiedNumenia",
    "OriginLedger",
    "CoreSandbox",
    "Sandbox",
    "CoreTokenizer",
    "count_parameters",
    "detect_machine",
    "model_config_from_profile",
    "set_seed",
]
