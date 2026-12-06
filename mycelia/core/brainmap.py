"""S40 — la carte du nouveau corps, construite sur les étiquettes réelles.

Chaque zone de la carte est un ensemble de paramètres réels du transformeur.
Sa couleur vient de la majorité des codes de la loi 9 dans le buffer d'origine
de ces paramètres, jamais d'une table décorative. Les zones sont :

* ``embed`` : embeddings de tokens et de positions ;
* ``L{i}.h{head}`` : les quatre projections d'attention (q, k, v, out) pour une
  tête, découpées par lignes de poids ; ``params`` est le nombre réel de poids ;
* ``L{i}.mlp`` : les deux matrices du MLP ;
* ``L{i}.norm`` : les deux LayerNorm du bloc ;
* ``output`` : la normale finale (la tête de sortie est liée aux embeddings).

La carte ne dessine pas 17 millions de points : elle dessine ces zones et
publie leurs volumes, comme S39. Le trajet est mesuré par ``probe.py`` dans
l'ordre réel des hooks ; la page ne reçoit que des mesures.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import torch

ORIGIN_COLORS = {
    "naissance": "#7f8c8d",
    "identité": "#2fbf71",
    "général": "#1f3fae",
    "fusion": "#ef8a2b",
    "conversation": "#e0569b",
}

LEGEND = [
    {"key": "naissance", "label": "naissance", "color": ORIGIN_COLORS["naissance"]},
    {"key": "identité", "label": "identité", "color": ORIGIN_COLORS["identité"]},
    {"key": "général", "label": "général", "color": ORIGIN_COLORS["général"]},
    {"key": "fusion", "label": "fusion", "color": ORIGIN_COLORS["fusion"]},
]


def category_for_code(code: int) -> str:
    if code == 0:
        return "naissance"
    if code == 1:
        return "identité"
    if code == 2:
        return "général"
    return "fusion"


def _counts(tensor: torch.Tensor, codes: dict[int, str]) -> dict[str, int]:
    values, counts = torch.unique(tensor.detach().cpu(), return_counts=True)
    result: dict[str, int] = {}
    for value, count in zip(values.tolist(), counts.tolist()):
        category = category_for_code(int(value))
        result[category] = result.get(category, 0) + int(count)
    return result


def _dominant(counts: dict[str, int]) -> str:
    order = {key: index for index, key in enumerate(ORIGIN_COLORS)}
    return max(counts, key=lambda key: (counts[key], -order.get(key, 99)))


def _zone(zone_id: str, kind: str, layer: int, head: int | None, counts: dict[str, int], *, full_label: str | None = None) -> dict:
    dominant = _dominant(counts) if counts else "général"
    return {
        "id": zone_id,
        "kind": kind,
        "layer": layer,
        "head": head,
        "params": int(sum(counts.values())),
        "origin_counts": dict(sorted(counts.items())),
        "dominant": dominant,
        "color": ORIGIN_COLORS.get(dominant, ORIGIN_COLORS["conversation"]),
        "origin_label": full_label or dominant,
    }


def _slice_rows(tensor: torch.Tensor, head: int, head_dim: int) -> torch.Tensor:
    return tensor[head * head_dim : (head + 1) * head_dim]


def build_map_data(model: Any, *, floors: dict | None = None) -> dict:
    """Build the static map from the model's real origin buffers."""
    config = model.config
    head_dim = int(config.head_dim)
    origin = model.origin
    codes = dict(origin.codes)

    zones: list[dict] = []
    embed_counts: Counter[str] = Counter()
    for name in ("token_embed.weight", "position_embed.weight"):
        if name in origin.parameter_names():
            embed_counts.update(_counts(origin.buffer_for(name), codes))
    zones.append(_zone("embed", "embed", 0, None, dict(embed_counts)))

    for layer in range(int(config.n_layers)):
        prefix = f"L{layer + 1}"
        for head in range(int(config.n_heads)):
            head_counts: Counter[str] = Counter()
            for suffix in ("q_proj", "k_proj", "v_proj", "out_proj"):
                name = f"blocks.{layer}.attn.{suffix}.weight"
                if name not in origin.parameter_names():
                    continue
                buffer = origin.buffer_for(name)
                if buffer.ndim != 2 or buffer.shape[0] != int(config.d_model):
                    head_counts.update(_counts(buffer, codes))
                    continue
                head_counts.update(_counts(_slice_rows(buffer, head, head_dim), codes))
            zones.append(_zone(f"{prefix}.h{head}", "head", layer + 1, head, dict(head_counts)))

        mlp_counts: Counter[str] = Counter()
        for suffix in ("fc", "proj"):
            name = f"blocks.{layer}.mlp.{suffix}.weight"
            if name in origin.parameter_names():
                mlp_counts.update(_counts(origin.buffer_for(name), codes))
        zones.append(_zone(f"{prefix}.mlp", "mlp", layer + 1, None, dict(mlp_counts)))

        norm_counts: Counter[str] = Counter()
        for suffix in ("norm1", "norm2"):
            for kind in ("weight", "bias"):
                name = f"blocks.{layer}.{suffix}.{kind}"
                if name in origin.parameter_names():
                    norm_counts.update(_counts(origin.buffer_for(name), codes))
        zones.append(_zone(f"{prefix}.norm", "norm", layer + 1, None, dict(norm_counts)))

    output_counts: Counter[str] = Counter()
    for suffix in ("weight", "bias"):
        name = f"final_norm.{suffix}"
        if name in origin.parameter_names():
            output_counts.update(_counts(origin.buffer_for(name), codes))
    zones.append(_zone("output", "output", int(config.n_layers) + 1, None, dict(output_counts)))

    legend_counts: Counter[str] = Counter()
    for zone in zones:
        legend_counts.update(zone["origin_counts"])
    legend = [
        {**item, "count": int(legend_counts.get(item["key"], 0))}
        for item in LEGEND
    ]
    if legend_counts.get("conversation"):
        legend.append(
            {
                "key": "conversation",
                "label": "conversation",
                "color": ORIGIN_COLORS["conversation"],
                "count": int(legend_counts["conversation"]),
            }
        )

    return {
        "ok": True,
        "model": {
            "parameters": int(model.count_parameters()),
            "config": config.to_dict(),
            "layers": int(config.n_layers),
            "heads": int(config.n_heads),
            "head_dim": head_dim,
            "vocab_size": int(config.vocab_size),
            "context": int(config.context),
        },
        "zones": zones,
        "legend": legend,
        "origins": origin.summary(),
        "adapter": model.adapter_name,
        "floors": floors or {},
        "probe": {
            "read_only": True,
            "measured_zones": [
                "embed",
                *[
                    item
                    for layer in range(int(config.n_layers))
                    for item in (
                        f"L{layer + 1}.norm1",
                        f"L{layer + 1}.q",
                        f"L{layer + 1}.v",
                        f"L{layer + 1}.fc",
                    )
                ],
                "final_norm",
                "lm_head",
            ],
            "note": (
                "q/v sont des activations de projection par tête, pas les poids "
                "d'attention (SDPA ne les expose pas). Les zones sont agrégées."
            ),
        },
        "note": (
            "Chaque zone est un ensemble réel de paramètres ; la couleur est la "
            "majorité de ses codes de loi 9. Les 17 M de poids ne sont pas dessinés "
            "un par un."
        ),
    }


PROBE_ZONE_TO_MAP = {
    "embed": "embed",
    "final_norm": "output",
    "lm_head": "output",
}


def map_zone_for_probe(zone: str) -> str | None:
    """Map a probe zone (``L3.q``) to a drawable map zone (head chosen later)."""
    if zone in PROBE_ZONE_TO_MAP:
        return PROBE_ZONE_TO_MAP[zone]
    if zone.endswith(".q") or zone.endswith(".v") or zone.endswith(".fc"):
        return zone
    if zone.endswith(".norm1"):
        return zone.replace(".norm1", ".norm")
    return None


def trace_from_snapshot(snapshot: dict, *, n_layers: int, n_heads: int) -> list[dict]:
    """Drawable path: top query head per layer, in measured hook order.

    The probe hooks ``q_proj`` on each layer (the latency budget rules out a
    second hook per layer); ``fc``, ``embed`` and ``final_norm`` are still
    handled here for older snapshots, but are not emitted by the current probe.
    The trace is a strict subsequence of ``snapshot['path']``: it is built by
    walking the measured path, never by re-sorting zones. The raw path stays in
    the event so T40-R7 can verify the order.
    """
    path = list(snapshot.get("path") or [])
    zones = snapshot.get("zones") or {}
    trace: list[dict] = []
    for zone in path:
        if zone == "embed":
            trace.append({"zone": "embed", "head": None, "activation": zones.get("embed", {}).get("activation", 0.0)})
        elif zone.endswith(".q"):
            layer = int(zone[1:-2])
            heads = zones.get(zone, {}).get("heads") or []
            if heads:
                head = max(range(len(heads)), key=lambda index: heads[index])
                trace.append(
                    {
                        "zone": f"L{layer}.h{head}",
                        "head": head,
                        "activation": heads[head],
                    }
                )
        elif zone.endswith(".fc"):
            layer = int(zone[1:-3])
            trace.append(
                {
                    "zone": f"L{layer}.mlp",
                    "head": None,
                    "activation": zones.get(zone, {}).get("activation", 0.0),
                }
            )
        elif zone == "final_norm":
            trace.append({"zone": "output", "head": None, "activation": zones.get(zone, {}).get("activation", 0.0)})
    return trace


def page_path() -> Path:
    return Path(__file__).with_name("brainmap_page.html")


def load_page() -> str:
    return page_path().read_text(encoding="utf-8")
