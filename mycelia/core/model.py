"""The unified body: a complete decoder-only transformer, built from zero.

Architecture (S39):

    token embedding + learned position embedding
        -> N x [pre-norm -> causal multi-head attention -> residual
                pre-norm -> MLP (GELU) -> residual]
        -> final pre-norm -> tied softmax head -> next-token prediction

The residual stream is complete at every block (LA2), attention is strictly
causal (LA3), and the training objective is next-token prediction (LA4).  No
weights, tokenizer vocabulary or architecture artefact is imported from a
third-party model.

Law 9 lives in ``origins.py``: every parameter has a persistent origin buffer.
Conversation learning uses a low-rank adapter on q and v projections.  The
adapter is a real weight delta; the base is frozen in the sandbox, so a refused
fusion cannot move the original.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any, Callable, Iterable

import torch
import torch.nn as nn
import torch.nn.functional as F

from .config import ModelConfig
from .origins import OriginLedger


class LoRAAdapter(nn.Module):
    """Low-rank delta for one attention block.

    ``q_b`` and ``v_b`` start at zero, so attaching a fresh adapter is exactly
    the original model.  Only ``q_a/q_b/v_a/v_b`` are trainable in a sandbox;
    the base attention remains frozen.
    """

    def __init__(self, config: ModelConfig) -> None:
        super().__init__()
        rank = int(config.lora_rank)
        d = int(config.d_model)
        self.rank = rank
        self.scale = 0.5
        self.q_a = nn.Parameter(torch.randn(rank, d) / math.sqrt(d))
        self.q_b = nn.Parameter(torch.zeros(d, rank))
        self.v_a = nn.Parameter(torch.randn(rank, d) / math.sqrt(d))
        self.v_b = nn.Parameter(torch.zeros(d, rank))

    def q_delta(self, x: torch.Tensor) -> torch.Tensor:
        return ((x @ self.q_a.T) @ self.q_b.T) * self.scale

    def v_delta(self, x: torch.Tensor) -> torch.Tensor:
        return ((x @ self.v_a.T) @ self.v_b.T) * self.scale


class AdapterSet(nn.Module):
    def __init__(self, config: ModelConfig) -> None:
        super().__init__()
        self.layers = nn.ModuleList([LoRAAdapter(config) for _ in range(config.n_layers)])
        self.config = config

    def parameters_for_optimizer(self) -> list[nn.Parameter]:
        return [p for p in self.parameters() if p.requires_grad]

    def state_dict(self, *args, **kwargs):  # type: ignore[override]
        return super().state_dict(*args, **kwargs)


class CausalSelfAttention(nn.Module):
    def __init__(self, config: ModelConfig) -> None:
        super().__init__()
        self.n_heads = config.n_heads
        self.head_dim = config.head_dim
        self.d_model = config.d_model
        self.q_proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.k_proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.v_proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.out_proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.attn_dropout = config.dropout
        self.adapter: LoRAAdapter | None = None

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, time, channels = x.shape
        q = self.q_proj(x)
        k = self.k_proj(x)
        v = self.v_proj(x)
        if self.adapter is not None:
            q = q + self.adapter.q_delta(x)
            v = v + self.adapter.v_delta(x)
        q = q.view(batch, time, self.n_heads, self.head_dim).transpose(1, 2)
        k = k.view(batch, time, self.n_heads, self.head_dim).transpose(1, 2)
        v = v.view(batch, time, self.n_heads, self.head_dim).transpose(1, 2)
        dropout = self.attn_dropout if self.training else 0.0
        out = F.scaled_dot_product_attention(
            q, k, v, attn_mask=None, dropout_p=dropout, is_causal=True
        )
        out = out.transpose(1, 2).contiguous().view(batch, time, channels)
        return self.out_proj(out)


class MLP(nn.Module):
    def __init__(self, config: ModelConfig) -> None:
        super().__init__()
        self.fc = nn.Linear(config.d_model, config.d_ff, bias=False)
        self.proj = nn.Linear(config.d_ff, config.d_model, bias=False)
        self.dropout = nn.Dropout(config.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.dropout(self.proj(F.gelu(self.fc(x))))


class Block(nn.Module):
    def __init__(self, config: ModelConfig) -> None:
        super().__init__()
        self.norm1 = nn.LayerNorm(config.d_model)
        self.attn = CausalSelfAttention(config)
        self.norm2 = nn.LayerNorm(config.d_model)
        self.mlp = MLP(config)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.norm1(x))
        x = x + self.mlp(self.norm2(x))
        return x


class UnifiedNumenia(nn.Module):
    """One language brain, not a core with external organs."""

    def __init__(self, config: ModelConfig) -> None:
        super().__init__()
        self.config = config
        self.token_embed = nn.Embedding(config.vocab_size, config.d_model)
        self.position_embed = nn.Embedding(config.context, config.d_model)
        self.embed_dropout = nn.Dropout(config.dropout)
        self.blocks = nn.ModuleList([Block(config) for _ in range(config.n_layers)])
        self.final_norm = nn.LayerNorm(config.d_model)
        self.lm_head = nn.Linear(config.d_model, config.vocab_size, bias=False)
        if config.tie_weights:
            self.lm_head.weight = self.token_embed.weight
        self.apply(self._init_weights)
        # The residual output projections start smaller: a deep pre-norm
        # transformer otherwise begins with an unnecessarily large logit scale.
        for block in self.blocks:
            nn.init.normal_(block.attn.out_proj.weight, mean=0.0, std=0.02 / math.sqrt(2 * config.n_layers))
            nn.init.normal_(block.mlp.proj.weight, mean=0.0, std=0.02 / math.sqrt(2 * config.n_layers))
        self.origin = OriginLedger(self)
        self.adapter_name: str | None = None
        self._adapter_names: dict[str, AdapterSet] = {}

    def _init_weights(self, module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(
        self,
        idx: torch.Tensor,
        targets: torch.Tensor | None = None,
        *,
        return_hidden: bool = False,
    ) -> tuple[torch.Tensor, torch.Tensor | None] | tuple[torch.Tensor, None, torch.Tensor]:
        if idx.ndim != 2:
            raise ValueError("idx must be [batch, time]")
        batch, time = idx.shape
        if time > self.config.context:
            raise ValueError(f"sequence {time} exceeds context {self.config.context}")
        positions = torch.arange(time, device=idx.device)
        x = self.token_embed(idx) + self.position_embed(positions)[None, :, :]
        x = self.embed_dropout(x)
        for block in self.blocks:
            x = block(x)
        x = self.final_norm(x)
        logits = self.lm_head(x)
        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.reshape(batch * time, -1),
                targets.reshape(batch * time),
                ignore_index=-100,
            )
        if return_hidden:
            return logits, loss, x
        return logits, loss

    def attach_adapter(self, name: str, adapter: AdapterSet | None = None) -> AdapterSet:
        if adapter is None:
            adapter = AdapterSet(self.config)
        for block, layer in zip(self.blocks, adapter.layers):
            block.attn.adapter = layer
        self._adapter_names[name] = adapter
        self.adapter_name = name
        # Keep existing foundation labels; only the new adapter parameters get
        # fresh (initially zero) origin buffers.
        self.origin.install()
        return adapter

    def detach_adapter(self) -> None:
        for block in self.blocks:
            block.attn.adapter = None
        self.adapter_name = None

    def adapter_parameters(self) -> list[nn.Parameter]:
        if not self.adapter_name:
            return []
        adapter = self._adapter_names[self.adapter_name]
        return [parameter for parameter in adapter.parameters() if parameter.requires_grad]

    def adapter_state(self) -> dict[str, torch.Tensor]:
        if not self.adapter_name:
            return {}
        adapter = self._adapter_names[self.adapter_name]
        return {f"adapter.{key}": value.detach().cpu().clone() for key, value in adapter.state_dict().items()}

    def adapter_names(self) -> list[str]:
        return sorted(self._adapter_names)

    def base_state_hash(self) -> str:
        """Hash all base weights, excluding adapters and origin buffers."""
        digest = hashlib.sha256()
        for name, value in self.state_dict().items():
            if "adapter." in name or name.startswith("_origin_") or "._origin_" in name:
                continue
            digest.update(name.encode("utf-8"))
            digest.update(value.detach().cpu().contiguous().numpy().tobytes())
        return digest.hexdigest()

    def all_state_hash(self) -> str:
        digest = hashlib.sha256()
        for name, value in sorted(self.state_dict().items()):
            digest.update(name.encode("utf-8"))
            digest.update(value.detach().cpu().contiguous().numpy().tobytes())
        return digest.hexdigest()

    def count_parameters(self, trainable_only: bool = False) -> int:
        return count_parameters(self, trainable_only)

    def layer_summary(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for index, block in enumerate(self.blocks):
            rows.append(
                {
                    "zone": f"L{index + 1}",
                    "attention": "causale multi-têtes",
                    "heads": self.config.n_heads,
                    "d_model": self.config.d_model,
                    "d_ff": self.config.d_ff,
                    "parameters": sum(p.numel() for p in block.parameters() if p.requires_grad),
                    "origin": "native",
                }
            )
        return rows

    @torch.no_grad()
    def generate(
        self,
        prompt_ids: Iterable[int],
        *,
        max_new_tokens: int = 64,
        temperature: float = 0.0,
        top_k: int | None = 40,
        repetition_penalty: float = 1.05,
        stop_ids: set[int] | None = None,
        device: str | torch.device | None = None,
        probe: Any | None = None,
        on_step: Callable[[int, int, dict | None], None] | None = None,
    ) -> list[int]:
        if temperature < 0:
            raise ValueError("temperature must be >= 0")
        device = device or next(self.parameters()).device
        ids = list(int(token) for token in prompt_ids)
        if not ids:
            ids = [2]
        stop = set(stop_ids or {})
        generated: list[int] = []
        was_training = self.training
        self.eval()
        for step_index in range(int(max_new_tokens)):
            window = torch.tensor([ids[-self.config.context :]], dtype=torch.long, device=device)
            if probe is not None:
                probe.begin()
            logits, _ = self(window)
            snapshot = probe.end() if probe is not None else None
            next_logits = logits[0, -1].float()
            if repetition_penalty != 1.0 and generated:
                seen = set(generated[-32:])
                if seen:
                    index = torch.tensor(sorted(seen), device=device, dtype=torch.long)
                    values = next_logits[index]
                    next_logits[index] = torch.where(values > 0, values / repetition_penalty, values * repetition_penalty)
            if temperature <= 0:
                next_id = int(torch.argmax(next_logits).item())
            else:
                scaled = next_logits / temperature
                if top_k:
                    values, indices = torch.topk(scaled, k=min(top_k, scaled.numel()))
                    probs = torch.softmax(values, dim=-1)
                    choice = torch.multinomial(probs, num_samples=1)
                    next_id = int(indices[choice].item())
                else:
                    next_id = int(torch.multinomial(torch.softmax(scaled, dim=-1), 1).item())
            generated.append(next_id)
            ids.append(next_id)
            if on_step is not None:
                on_step(step_index, next_id, snapshot)
            if next_id in stop or next_id == 3:  # EOS
                break
        if was_training:
            self.train()
        return generated


def count_parameters(model: nn.Module, trainable_only: bool = False) -> int:
    seen: set[int] = set()
    total = 0
    for parameter in model.parameters():
        if id(parameter) in seen:
            continue
        seen.add(id(parameter))
        if not trainable_only or parameter.requires_grad:
            total += parameter.numel()
    return total


def save_checkpoint(model: UnifiedNumenia, path: str | Path, metadata: dict | None = None) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "numenia.s39.core/1",
        "config": model.config.to_dict(),
        "stage": (metadata or {}).get("stage", "unknown"),
        "metadata": metadata or {},
        "model": model.state_dict(),
        "origins": model.origin.state(),
        "parameters": model.count_parameters(),
    }
    temporary = path.with_suffix(path.suffix + ".tmp")
    torch.save(payload, temporary)
    temporary.replace(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    metadata_path = path.with_suffix(path.suffix + ".meta.json")
    metadata_path.write_text(
        __import__("json").dumps(
            {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": digest,
                "stage": payload["stage"],
                "parameters": payload["parameters"],
                "origins": model.origin.hash(),
                "metadata": metadata or {},
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return digest


def load_checkpoint(path: str | Path, map_location: str = "cpu") -> UnifiedNumenia:
    blob = torch.load(Path(path), map_location=map_location, weights_only=False)
    if "config" not in blob or "model" not in blob:
        raise ValueError("not a Numenia S39 checkpoint")
    config = ModelConfig(**blob["config"])
    model = UnifiedNumenia(config)
    has_adapter = any(".adapter." in key for key in blob["model"])
    if has_adapter:
        model.attach_adapter("fused")
    model.load_state_dict(blob["model"], strict=True)
    model.origin.install()
    model.origin.load_events((blob.get("origins") or {}).get("events", {}))
    return model
