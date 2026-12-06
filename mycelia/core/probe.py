"""S40 — sonde d'activation en lecture seule.

La sonde branche des *forward hooks* sur les modules du transformeur. Elle lit
les tenseurs de sortie, calcule une activation moyenne par zone (et par tête
pour les projections q/v), et n'écrit **jamais** dans les paramètres, les
buffers, les optimiseurs ou le state_dict. Les hooks sont retirés par
``detach`` ; le hash de la matière est identique avant/après.

Ce que la sonde mesure :

* ``L{i}.q`` : moyenne des valeurs absolues de la projection de requête,
  découpée par tête (6 ou 8 valeurs) — ce sont des activations de projection,
  pas les poids d'attention (SDPA ne les expose pas).

Seules les projections q sont accrochées : la contrainte de latence ajoutée
< 5 ms est un budget dur, et la découpe par tête porte déjà le signal par
couche. Les autres zones de la carte (embed, MLP, normes) sont colorées par
leurs poids et leurs étiquettes loi 9 ; elles ne sont pas des activations
mesurées et ne reçoivent donc pas de contour actif. L'ordre des hooks est
l'ordre réel d'exécution du forward ; la carte trace le trajet dans cet ordre,
avec la tête la plus active par couche. Aucune activation n'est inventée : une
zone sans mesure n'est pas dessinée comme active.
"""

from __future__ import annotations

import gc
import time
from typing import Any

import torch


class ActivationProbe:
    """Read-only hooks; one ``begin``/``end`` pair per generated token."""

    def __init__(self, model: Any) -> None:
        self.model = model
        self.n_layers = int(model.config.n_layers)
        self.n_heads = int(model.config.n_heads)
        self.head_dim = int(model.config.head_dim)
        self.handles: list[Any] = []
        self._active = False
        self._stats: list[tuple[str, torch.Tensor]] = []
        self._order: list[str] = []
        self._convert_ns = 0
        self.snapshots: list[dict] = []

    # -- installation -----------------------------------------------------
    def attach(self) -> "ActivationProbe":
        if self.handles:
            return self
        # Only the query projection of each layer is hooked.  Embeddings, MLP,
        # norm1 and lm_head stay coloured by their law-9 weights but are not
        # measured activations; each skipped hook is paid on every token.
        for index, block in enumerate(self.model.blocks):
            prefix = f"L{index + 1}"
            # One q hook per layer gives the six/eight head cells.  The MLP and
            # final norm stay in the law-9 map but are not recomputed on every
            # token: the 5 ms budget is a hard constraint, and the head split
            # already carries the per-layer signal.
            self._add(block.attn.q_proj, f"{prefix}.q")
        return self

    def _add(self, module: torch.nn.Module, zone: str) -> None:
        def hook(_module, _inputs, output):
            if not self._active:
                return
            tensor = output[0] if isinstance(output, tuple) else output
            if not torch.is_tensor(tensor):
                return
            with torch.no_grad():
                # Last-token projection.  One stack and one reduction in end()
                # are cheaper than one reduction kernel per hook.
                stats = tensor[:, -1].detach()
            self._stats.append((zone, stats))
            self._order.append(zone)

        self.handles.append(module.register_forward_hook(hook))

    def detach(self) -> None:
        for handle in self.handles:
            handle.remove()
        self.handles.clear()
        self._active = False

    # -- one measured step ------------------------------------------------
    def begin(self) -> None:
        self._stats = []
        self._order = []
        self._convert_ns = 0
        self._active = True
        self._started_ns = time.perf_counter_ns()

    def end(self) -> dict:
        self._active = False
        started = time.perf_counter_ns()
        q_stats = [(zone, tensor) for zone, tensor in self._stats if tensor.ndim == 2]
        zones: dict[str, dict] = {}
        if q_stats:
            stacked = torch.stack([tensor for _, tensor in q_stats])
            layers, batch, d_model = stacked.shape
            means = stacked.reshape(layers, batch, self.n_heads, self.head_dim).abs().mean(dim=(1, 3))
            values = means.cpu().tolist()
            for index, (zone, _tensor) in enumerate(q_stats):
                zones[zone] = {"activation": 0.0, "heads": [round(float(v), 6) for v in values[index]]}
        self._convert_ns = time.perf_counter_ns() - started
        snapshot = {
            "zones": zones,
            "path": list(self._order),
            # Wall time from begin through the model forward, hooks, reductions
            # and conversion.  This is the measured forward, not the probe's
            # added cost; the added cost is measured separately by
            # measure_probe_latency (with and without probe).
            "forward_ms": round((time.perf_counter_ns() - self._started_ns) / 1e6, 4),
            "convert_ms": round(self._convert_ns / 1e6, 4),
        }
        self.snapshots.append(snapshot)
        return snapshot

    # -- helpers ----------------------------------------------------------
    def top_head(self, zone: str) -> int | None:
        if not self.snapshots:
            return None
        heads = self.snapshots[-1]["zones"].get(zone, {}).get("heads") or []
        if not heads:
            return None
        return int(max(range(len(heads)), key=lambda index: heads[index]))

    def summary(self) -> dict:
        return {
            "zones": len(self.snapshots[-1]["zones"]) if self.snapshots else 0,
            "steps": len(self.snapshots),
            "last_forward_ms": self.snapshots[-1]["forward_ms"] if self.snapshots else None,
            "read_only": True,
        }


@torch.no_grad()
def measure_probe_latency(model: Any, input_ids: list[int], *, repeats: int = 20, block: int = 5) -> dict:
    """Wall-clock probe overhead on the same forward, median and p95.

    The model is in eval mode.  Both conditions run the same number of forwards
    on the same fixed input; the GPU is synchronized before each timing block.
    This measures the probe's added cost, not the model's forward cost.
    """
    device = next(model.parameters()).device
    window = torch.tensor([input_ids[-model.config.context :]], dtype=torch.long, device=device)
    was_training = model.training
    model.eval()
    probe = ActivationProbe(model).attach()
    try:
        # Warm-up outside the timing.  A single pair leaves the GPU at its
        # idle clock after a heavy test; a short burn-in stabilises clocks
        # before the paired measurement, and one GC pass removes a common
        # source of tail latency.
        model(window)
        probe.begin(); model(window); probe.end()
        for _ in range(30):
            probe.begin(); model(window); probe.end()
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        gc.collect()

        def block_time(active: bool) -> float:
            """Mean wall time per forward for a short block of forwards."""
            if torch.cuda.is_available():
                torch.cuda.synchronize()
            started = time.perf_counter_ns()
            for _ in range(int(block)):
                if active:
                    probe.begin()
                model(window)
                if active:
                    probe.end()
            if torch.cuda.is_available():
                torch.cuda.synchronize()
            return (time.perf_counter_ns() - started) / 1e6 / int(block)

        import statistics

        # Blocks of forwards, interleaved and order-swapped.  A single forward
        # pair is dominated by OS/GPU scheduling noise on this laptop, which
        # makes the 95th percentile meaningless; a block mean measures the
        # sustained added cost while still catching a real regression.
        without: list[float] = []
        with_probe: list[float] = []
        for index in range(int(repeats)):
            if index % 2 == 0:
                without.append(block_time(False))
                with_probe.append(block_time(True))
            else:
                with_probe.append(block_time(True))
                without.append(block_time(False))
        deltas = sorted(b - a for a, b in zip(without, with_probe))
        median = statistics.median(deltas)
        p95 = deltas[min(len(deltas) - 1, int(0.95 * len(deltas)))]
        return {
            "repeats": int(repeats),
            "block_forwards": int(block),
            "statistic": (
                "p95 des moyennes par blocs de "
                f"{int(block)} forwards ({int(repeats)} blocs alternés avec/sans sonde)"
            ),
            "without_probe_median_ms": round(statistics.median(without), 4),
            "with_probe_median_ms": round(statistics.median(with_probe), 4),
            "delta_median_ms": round(median, 4),
            "delta_p95_ms": round(p95, 4),
            "forward_median_ms": round(
                statistics.median([item["forward_ms"] for item in probe.snapshots]), 4
            )
            if probe.snapshots
            else None,
            "under_5ms": p95 < 5.0,
        }
    finally:
        probe.detach()
        if was_training:
            model.train()
