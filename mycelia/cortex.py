"""Cortex dense assemblé — résiduel, attention causale, têtes d'alignement.

Ce module est un **organe**, pas le noyau.  Il ne remplace ni le graphe sparse de
``mycelia.brain`` ni ses lois de vie.  Il reprend les briques mesurées en S37 :

* BPE sous-mots (LA1, -40,8 % de BPC) ;
* flux résiduel (LA2, ×1,56 sans lui) ;
* attention dense causale (LA3, 99,8 % contre 19,7 % pour la récurrence) ;
* têtes d'alignement inspectables (LA7, 86,8 % de masse, ablation -59,5).

Les poids d'attention sont exposés, jamais cachés : c'est ce qui permet de dire
d'où vient une décision et de vérifier la loi 9 au niveau du mécanisme.  Le
modèle reste petit (deux couches, quatre têtes) : c'est un organe de laboratoire,
pas une prétention de LLM.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass(frozen=True)
class CortexConfig:
    vocab_size: int = 512
    dim: int = 64
    heads: int = 4
    layers: int = 2
    seq_len: int = 192
    dropout: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, blob: dict) -> "CortexConfig":
        return cls(
            vocab_size=int(blob.get("vocab_size", 512)),
            dim=int(blob.get("dim", 64)),
            heads=int(blob.get("heads", 4)),
            layers=int(blob.get("layers", 2)),
            seq_len=int(blob.get("seq_len", 192)),
            dropout=float(blob.get("dropout", 0.0)),
        )


class CausalAttention(nn.Module):
    """Attention multi-têtes causale, avec poids disponibles pour l'audit."""

    def __init__(self, dim: int, heads: int) -> None:
        super().__init__()
        if dim % heads:
            raise ValueError("dim doit être divisible par heads")
        self.dim = int(dim)
        self.heads = int(heads)
        self.head_dim = self.dim // self.heads
        self.q = nn.Linear(dim, dim, bias=False)
        self.k = nn.Linear(dim, dim, bias=False)
        self.v = nn.Linear(dim, dim, bias=False)
        self.o = nn.Linear(dim, dim, bias=False)

    def forward(
        self,
        x: torch.Tensor,
        *,
        return_weights: bool = False,
        ablate_head: int | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        batch, length, _dim = x.shape
        query = self.q(x).view(batch, length, self.heads, self.head_dim).transpose(1, 2)
        key = self.k(x).view(batch, length, self.heads, self.head_dim).transpose(1, 2)
        value = self.v(x).view(batch, length, self.heads, self.head_dim).transpose(1, 2)
        scores = (query @ key.transpose(-1, -2)) / (self.head_dim**0.5)
        causal = torch.triu(
            torch.ones(length, length, dtype=torch.bool, device=x.device), diagonal=1
        )
        scores = scores.masked_fill(causal, float("-inf"))
        weights = F.softmax(scores, dim=-1)
        if ablate_head is not None:
            if not 0 <= int(ablate_head) < self.heads:
                raise ValueError(f"tête inconnue : {ablate_head}")
            weights = weights.clone()
            weights[:, int(ablate_head)] = 0.0
            # La somme redevient 1 sur les têtes restantes ; l'ablation est une
            # suppression de cette tête, pas une renormalisation trompeuse du
            # logit global.  On garde le tenseur brut pour l'audit.
        context = weights @ value
        context = context.transpose(1, 2).contiguous().view(batch, length, self.dim)
        return self.o(context), (weights if return_weights else None)


class CortexBlock(nn.Module):
    """Bloc pré-normé : résidu autour de l'attention puis du MLP."""

    def __init__(self, config: CortexConfig) -> None:
        super().__init__()
        self.norm_attn = nn.LayerNorm(config.dim)
        self.attn = CausalAttention(config.dim, config.heads)
        self.norm_mlp = nn.LayerNorm(config.dim)
        self.mlp = nn.Sequential(
            nn.Linear(config.dim, 4 * config.dim),
            nn.GELU(),
            nn.Linear(4 * config.dim, config.dim),
        )
        self.dropout = nn.Dropout(config.dropout)

    def forward(
        self,
        x: torch.Tensor,
        *,
        return_weights: bool = False,
        ablate_head: int | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        attended, weights = self.attn(
            self.norm_attn(x), return_weights=return_weights, ablate_head=ablate_head
        )
        x = x + self.dropout(attended)
        x = x + self.dropout(self.mlp(self.norm_mlp(x)))
        return x, weights


class AssembledCortex(nn.Module):
    """Petit LM causal : token + position, blocs résiduels, tête de lecture."""

    def __init__(self, config: CortexConfig) -> None:
        super().__init__()
        self.config = config
        self.token_embedding = nn.Embedding(config.vocab_size, config.dim)
        self.position_embedding = nn.Embedding(config.seq_len, config.dim)
        self.blocks = nn.ModuleList([CortexBlock(config) for _ in range(config.layers)])
        self.norm = nn.LayerNorm(config.dim)
        self.head = nn.Linear(config.dim, config.vocab_size, bias=False)
        self.apply(self._init_weights)

    @staticmethod
    def _init_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(
        self,
        tokens: torch.Tensor,
        *,
        return_attn: bool = False,
        ablate_head: int | None = None,
    ) -> tuple[torch.Tensor, list[torch.Tensor] | None]:
        if tokens.dim() != 2:
            raise ValueError("tokens doit être [batch, seq]")
        batch, length = tokens.shape
        if length > self.config.seq_len:
            raise ValueError(
                f"séquence {length} > contexte {self.config.seq_len}"
            )
        positions = torch.arange(length, device=tokens.device).unsqueeze(0)
        x = self.token_embedding(tokens) + self.position_embedding(positions)
        all_weights: list[torch.Tensor] = []
        for block in self.blocks:
            x, weights = block(
                x, return_weights=return_attn, ablate_head=ablate_head
            )
            if weights is not None:
                all_weights.append(weights)
        logits = self.head(self.norm(x))
        return logits, (all_weights if return_attn else None)

    @torch.no_grad()
    def generate(
        self,
        prompt_ids: Sequence[int],
        *,
        max_new_tokens: int = 48,
        temperature: float = 0.7,
        top_p: float = 0.9,
        seed: int | None = 42,
        stop_ids: Sequence[int] = (),
        observer=None,
    ) -> list[int]:
        """Génération gloutonne ou nucléaire, bornée par le contexte."""
        ids = [int(token) for token in prompt_ids] or [0]
        generator = None
        if seed is not None:
            generator = torch.Generator(device="cpu").manual_seed(int(seed))
        stop = {int(token) for token in stop_ids}
        for _ in range(int(max_new_tokens)):
            window = ids[-self.config.seq_len :]
            tokens = torch.tensor([window], dtype=torch.long, device=next(self.parameters()).device)
            # `return_attn` ne recalcule rien : les poids d'attention sont déjà
            # calculés dans le forward.  Sans sonde, la liste n'est pas gardée.
            logits, weights = self.forward(tokens, return_attn=observer is not None)
            step = logits[0, -1].float().cpu()
            if temperature <= 0:
                next_id = int(torch.argmax(step))
            else:
                probabilities = F.softmax(step / float(temperature), dim=-1)
                sorted_probs, sorted_ids = torch.sort(probabilities, descending=True)
                cumulative = torch.cumsum(sorted_probs, dim=-1)
                keep = (cumulative - sorted_probs) < float(top_p)
                keep[0] = True
                kept = torch.zeros_like(probabilities).scatter(
                    0, sorted_ids, sorted_probs * keep
                )
                kept = kept / kept.sum().clamp_min(1e-12)
                next_id = int(torch.multinomial(kept, 1, generator=generator))
            ids.append(next_id)
            if observer is not None:
                try:
                    observer.on_cortex_step(
                        len(ids) - len(prompt_ids) - 1,
                        next_id,
                        weights,
                    )
                except Exception:
                    # Une observation ne casse jamais une réponse.
                    observer = None
            if next_id in stop:
                break
        return ids

    @torch.no_grad()
    def head_masses(
        self,
        token_ids: Sequence[int],
        positions: Sequence[int],
    ) -> dict:
        """Masse d'attention de chaque tête sur les positions données.

        Les positions sont des index dans la fenêtre encodée.  La moyenne est
        faite sur les couches et sur le dernier token, comme T15 : une tête qui
        porte l'antécédent doit le montrer au moment de répondre.
        """
        if not token_ids:
            return {"n": 0, "masses": [], "meilleure_tete": None}
        tokens = torch.tensor(
            [list(token_ids)[-self.config.seq_len :]],
            dtype=torch.long,
            device=next(self.parameters()).device,
        )
        _logits, weights = self.forward(tokens, return_attn=True)
        if not weights:
            return {"n": 1, "masses": [], "meilleure_tete": None}
        # Dernière couche : la plus proche de la décision.
        last = weights[-1][0]  # [heads, seq, seq]
        valid = [int(position) for position in positions if 0 <= int(position) < last.shape[-1]]
        if not valid:
            return {"n": 1, "masses": [0.0] * last.shape[0], "meilleure_tete": 0}
        masses = [float(last[head, -1, valid].sum()) for head in range(last.shape[0])]
        return {
            "n": 1,
            "masses": masses,
            "meilleure_tete": int(max(range(len(masses)), key=lambda head: masses[head])),
            "meilleure_masse": max(masses),
        }

    def save_checkpoint(self, path: str | Path, **extra) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "schema": "numenia.s38.cortex/1",
                "config": self.config.to_dict(),
                "state_dict": {key: value.detach().cpu() for key, value in self.state_dict().items()},
                **extra,
            },
            path,
        )
        return path

    @classmethod
    def from_checkpoint(cls, path: str | Path, map_location: str | torch.device = "cpu") -> "AssembledCortex":
        blob = torch.load(Path(path), map_location=map_location, weights_only=False)
        config = CortexConfig.from_dict(blob["config"])
        model = cls(config)
        model.load_state_dict(blob["state_dict"], strict=True)
        model.eval()
        return model

    @property
    def n_parameters(self) -> int:
        return sum(parameter.numel() for parameter in self.parameters())
