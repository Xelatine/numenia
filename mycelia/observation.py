"""S39 — sonde d'observation passive du cerveau assemblé.

La sonde **lit** ce que le cerveau calcule et ne touche jamais à la matière :
elle ne modifie ni poids, ni mémoire, ni identité.  Elle est installée comme
greffe B4 ``sonde-observation`` (origine, plancher, réversibilité), et ses
points d'appel sont optionnels : sans sonde, le chemin de S38 est identique.

Ce qu'elle mesure réellement :

* le tokeniseur BPE (identifiants, durée) ;
* le scan de mémoire, dans l'ordre de ``MemoryStore.edges``, avec le score de
  chaque connexion et la connexion gagnante réellement renvoyée par ``ask`` ;
* chaque pas de génération du cortex : les masses d'attention de la dernière
  position, lues dans les poids du forward réel (jamais recalculées) ;
* les étiquettes d'origine de la loi 9, telles qu'elles existent dans la
  mémoire (aucune estimation).

Le flux de sortie est un anneau en mémoire + des files SSE : rien n'est écrit
sur disque, aucun octet ne sort de la machine.
"""

from __future__ import annotations

import colorsys
import hashlib
import os
import queue
import re
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Iterable

MAX_HISTORY = 40

# Couleurs de base : une teinte par origine connue, toutes séparées d'au moins
# 12° (la règle de non-collision est vérifiée par T39-1).
BASE_ORIGINS: list[dict[str, str]] = [
    {"key": "s27", "label": "naissance S27 (monde Numenia)", "color": "#1f3fae"},
    {"key": "birth", "label": "souvenirs de naissance PLANTÉS (P7)", "color": "#2fbf71"},
    {"key": "fused", "label": "savoir fusionné d'une conversation sandbox", "color": "#ef8a2b"},
    {"key": "organ", "label": "organes greffés S38 (tokeniseur, flux, attention, alignement)", "color": "#9a6bff"},
    {"key": "cortex", "label": "cortex sans étiquette d'origine explicite", "color": "#6a7f99"},
    {"key": "core", "label": "noyau sparse S38 (hors forward de réponse)", "color": "#7f8c8d"},
    {"key": "session", "label": "conversation en cours (copie sandbox)", "color": "#e0569b"},
]

def _hex_to_hsv(color: str) -> tuple[float, float, float]:
    color = color.lstrip("#")
    red, green, blue = (int(color[index : index + 2], 16) / 255.0 for index in (0, 2, 4))
    return colorsys.rgb_to_hsv(red, green, blue)


def _hsv_to_hex(hue: float, saturation: float, value: float) -> str:
    red, green, blue = colorsys.hsv_to_rgb(hue % 1.0, saturation, value)
    return "#%02x%02x%02x" % (round(red * 255), round(green * 255), round(blue * 255))


def hue_distance_degrees(first: float, second: float) -> float:
    delta = abs((first % 1.0) - (second % 1.0)) * 360.0
    return min(delta, 360.0 - delta)


class OriginPalette:
    """Une couleur par origine réelle ; la palette s'étend sans collision."""

    def __init__(self) -> None:
        self.entries: list[dict[str, str]] = [dict(item) for item in BASE_ORIGINS]
        self._by_key: dict[str, dict[str, str]] = {
            item["key"]: item for item in self.entries
        }

    def __contains__(self, key: str) -> bool:
        return key in self._by_key

    def get(self, key: str) -> dict[str, str]:
        return self._by_key[key]

    def ensure(self, key: str, label: str | None = None) -> dict[str, str]:
        if key in self._by_key:
            return self._by_key[key]
        digest = hashlib.sha256(str(key).encode("utf-8")).digest()
        hue = int.from_bytes(digest[:2], "big") / 65535.0
        existing = [_hex_to_hsv(entry["color"])[0] for entry in self.entries]
        # 12° minimum : une origine nouvelle ne doit jamais ressembler à une
        # autre.  Rotation déterministe par le nombre d'or si la teinte tombe
        # trop près d'une couleur déjà prise.
        for _ in range(720):
            if all(hue_distance_degrees(hue, other) >= 12.0 for other in existing):
                break
            hue = (hue + 0.3819660112501051) % 1.0
        color = _hsv_to_hex(hue, 0.62, 0.72)
        entry = {
            "key": str(key),
            "label": str(label or key),
            "color": color,
            "auto": "true",
        }
        self.entries.append(entry)
        self._by_key[key] = entry
        return entry

    def to_list(self) -> list[dict[str, str]]:
        return [dict(item) for item in self.entries]


def fusion_key(edge: Any) -> str:
    """Une clé de couleur par fusion réelle, lue dans l'étiquette d'origine."""
    match = re.search(r"session ([^)]+)", str(getattr(edge, "origin", "") or ""))
    return "fusion:" + match.group(1).strip() if match else "fused"


def category_for_edge(edge: Any, *, production: bool) -> str:
    """Catégorie d'origine d'une connexion, lue dans la matière (loi 9)."""
    kind = getattr(edge, "kind", "")
    if kind == "base":
        return "s27"
    if kind == "birth":
        return "birth"
    if kind == "conversation":
        return fusion_key(edge) if production else "session"
    origin = str(getattr(edge, "origin", "") or "")
    if origin.startswith("monde S27"):
        return "s27"
    if origin.startswith("naissance"):
        return "birth"
    return origin or "inconnue"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def build_zones(cortex: Any) -> list[dict]:
    """Zones cortex agrégées : 177 408 paramètres, sommation vérifiable."""
    config = cortex.config
    dim = int(config.dim)
    layers = int(config.layers)
    heads = int(config.heads)
    head_dim = dim // heads
    zones: list[dict] = []

    def add(zone_id: str, label: str, params: int, group: str, **extra) -> None:
        zones.append(
            {
                "id": zone_id,
                "label": label,
                "params": int(params),
                "group": group,
                "color": "#9a6bff",
                **extra,
            }
        )

    add(
        "embed",
        "embeddings (tokens 512 × 64 + positions 192 × 64)",
        int(config.vocab_size) * dim + int(config.seq_len) * dim,
        "embed",
    )
    for layer in range(layers):
        for head in range(heads):
            # q, k, v et o : une tranche de 16 colonnes par tête et par
            # matrice, soit 4 × 64 × 16 = 4 096 paramètres.
            add(
                f"L{layer}.H{head}",
                f"couche {layer + 1} · tête {head + 1}",
                4 * dim * head_dim,
                "attention",
                layer=layer,
                head=head,
            )
        add(
            f"L{layer}.mlp",
            f"couche {layer + 1} · MLP 64→256→64",
            2 * (4 * dim * dim) + 4 * dim + dim,
            "mlp",
            layer=layer,
        )
        add(
            f"L{layer}.norm",
            f"couche {layer + 1} · normalisations",
            4 * dim,
            "norm",
            layer=layer,
        )
    add("sortie.norm", "normalisation finale", 2 * dim, "norm")
    add("sortie.head", "tête de lecture 64 × 512", int(config.vocab_size) * dim, "head")
    return zones


def zone_total(zones: Iterable[dict]) -> int:
    return sum(int(zone["params"]) for zone in zones)


class ObservationProbe:
    """Sonde passive : un snapshot mesuré par réponse, jamais une simulation."""

    name = "sonde-observation"
    # Échantillonnage des pas cortex : 1 pas sur 2 est mesuré (le pas 0 et les
    # pas pairs), ce qui garde l'ordre réel sans payer 32 lectures de poids.
    cortex_sample = 2

    def __init__(self, engine: Any | None = None, history: int = MAX_HISTORY) -> None:
        self.engine = engine
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + f"-{os.getpid()}"
        self.palette = OriginPalette()
        self._history: deque[dict] = deque(maxlen=int(history))
        self._subscribers: set[queue.Queue] = set()
        self._lock = threading.RLock()
        self._seq = 0
        self._answer: dict | None = None
        self._zones_cache: list[dict] | None = None
        if engine is not None:
            self.attach(engine)

    # -- attachement -----------------------------------------------------
    def attach(self, engine: Any) -> None:
        self.engine = engine
        engine.observer = self

    def detach(self, engine: Any | None = None) -> None:
        target = engine or self.engine
        if target is not None and getattr(target, "observer", None) is self:
            target.observer = None

    # -- cycle d'une réponse --------------------------------------------
    def begin(self, question: str, session_id: str, sandbox: Any = None) -> None:
        with self._lock:
            self._answer = {
                "t0": time.perf_counter(),
                "live_id": f"{self.run_id}:{session_id}:{int(time.time() * 1000)}",
                "question": str(question),
                "session_id": str(session_id),
                "sandbox": sandbox,
                "stages": [],
                "tokens": None,
                "overhead_ms": 0.0,
                "scans": [],
                "steps": [],
                "winner": None,
                "identity": False,
                "cortex": False,
            }
            self.stage("entree", "question", detail=str(question)[:160])

    def _ensure(self) -> dict:
        if self._answer is None:
            raise RuntimeError("sonde : aucune réponse en cours")
        return self._answer

    def _elapsed_ms(self, answer: dict) -> float:
        return (time.perf_counter() - answer["t0"]) * 1000.0

    def _mark(self, started: float) -> None:
        answer = self._answer
        if answer is not None:
            answer["overhead_ms"] += (time.perf_counter() - started) * 1000.0

    def _broadcast(self, payload: dict) -> None:
        for subscriber in list(self._subscribers):
            try:
                subscriber.put_nowait(payload)
            except queue.Full:
                try:
                    subscriber.get_nowait()
                except queue.Empty:
                    pass
                try:
                    subscriber.put_nowait(payload)
                except queue.Full:
                    pass

    def stage(self, zone: str, label: str, detail: Any = None, **extra) -> dict:
        answer = self._ensure()
        step = {
            "i": len(answer["stages"]),
            "t_ms": round(self._elapsed_ms(answer), 3),
            "zone": str(zone),
            "label": str(label),
            "detail": detail,
        }
        step.update(extra)
        answer["stages"].append(step)
        self._broadcast(
            {
                "kind": "stage",
                "run_id": self.run_id,
                "live_id": answer["live_id"],
                "session_id": answer["session_id"],
                "stage": step,
            }
        )
        return step

    def tokenise(self, n_tokens: int, ms: float) -> None:
        started = time.perf_counter()
        answer = self._ensure()
        answer["tokens"] = {"n": int(n_tokens)}
        self.stage("tokeniseur", "tokeniseur BPE", detail={"tokens": int(n_tokens), "ms": round(ms, 3)})
        self._mark(started)

    def memory_scan(
        self,
        trace: list[tuple[str, float]] | None,
        hit: Any,
        phase: str,
        ms: float,
        scanned: int | None = None,
    ) -> None:
        started = time.perf_counter()
        answer = self._ensure()
        rows = [{"id": str(edge_id), "score": round(float(score), 6)} for edge_id, score in (trace or [])]
        count = int(scanned if scanned is not None else len(rows))
        answer["scans"].append(
            {"phase": str(phase), "n": len(rows), "scanned": count, "ms": round(ms, 3), "rows": rows}
        )
        self.stage(
            "memoire",
            f"scan mémoire · {count} examinées · {len(rows)} actives",
            detail={
                "phase": phase,
                "ms": round(ms, 3),
                "n": len(rows),
                "scanned": count,
                "rows": rows,
            },
        )
        self._mark(started)

    def memory_winner(self, hit: Any) -> None:
        started = time.perf_counter()
        answer = self._ensure()
        answer["winner"] = {
            "id": str(hit.edge.id),
            "score": round(float(hit.score), 6),
            "label": str(hit.edge.label),
            "origin": str(hit.edge.origin),
        }
        self.stage(
            "memoire",
            "connexion gagnante",
            detail={"id": str(hit.edge.id), "score": round(float(hit.score), 6)},
        )
        self._mark(started)

    def identity(self, ms: float) -> None:
        answer = self._ensure()
        answer["identity"] = True
        self.stage("identite", "identité native", detail={"ms": round(ms, 3)})

    def on_cortex_step(self, step: int, token: int, weights: Any) -> None:
        """Lit les masses d'attention du forward réel, sans refaire de forward."""
        if self.cortex_sample > 1 and int(step) % int(self.cortex_sample) != 0:
            return
        answer = self._ensure()
        answer["cortex"] = True
        focus_layers: list[list[float]] = []
        best: list[int] = []
        started = time.perf_counter()
        for layer_weights in weights or []:
            # Poids d'attention [batch, têtes, positions, positions] ; la sonde
            # ne regarde que la ligne de la dernière position du batch.
            batch_weights = layer_weights[0] if layer_weights.dim() == 4 else layer_weights
            row = batch_weights[:, -1, :].detach().float()  # [têtes, positions]
            focus_tensor = row.max(dim=-1).values
            focus_values = [round(float(value), 4) for value in focus_tensor.tolist()]
            focus_layers.append(focus_values)
            best.append(max(range(len(focus_values)), key=lambda index: focus_values[index]) if focus_values else 0)
        answer["steps"].append(
            {
                "step": int(step),
                "token": int(token),
                "focus": focus_layers,
                "best": best,
                "t_ms": round(self._elapsed_ms(answer), 3),
            }
        )
        self._mark(started)
        extra = {"best": best}
        if len(answer["steps"]) == 1:
            # Premier pas mesuré : publier les 15 zones avec leurs actifs, pour
            # que le contour cortex s'allume pendant le calcul, pas après.
            if self._zones_cache is None and self.engine is not None:
                self._zones_cache = build_zones(self.engine.cortex)
            live_zones: dict[str, dict] = {}
            for zone in self._zones_cache or []:
                if zone["group"] == "attention":
                    focus = float(focus_layers[int(zone["layer"])][int(zone["head"])])
                elif zone["group"] in ("embed", "mlp", "norm", "head"):
                    focus = None
                else:
                    continue
                live_zones[zone["id"]] = {
                    "focus": focus,
                    "steps": 1,
                    "params": int(zone["params"]),
                    "actifs": int(zone["params"]),
                }
            extra["zones"] = live_zones
        self.stage(
            "cortex.step",
            f"forward cortex · token {int(step) + 1}",
            detail={"token": int(token)},
            **extra,
        )

    def abort(self) -> None:
        with self._lock:
            self._answer = None

    # -- clôture ---------------------------------------------------------
    def finish(self, result: dict) -> dict | None:
        finish_started = time.perf_counter()
        with self._lock:
            answer = self._answer
            if answer is None:
                return None
            self._answer = None
            sandbox = answer.get("sandbox")
            engine = self.engine
            base_ids = {edge.id for edge in engine.base_store.edges} if engine is not None else set()
            local_edges = list(getattr(sandbox, "local", None).edges) if sandbox is not None and getattr(sandbox, "local", None) is not None else []
            by_id = {edge.id: edge for edge in local_edges}
            # Union des scans : le score maximal observé pour chaque connexion,
            # dans l'ordre réel du premier scan.
            active: dict[str, float] = {}
            for scan in answer["scans"]:
                for row in scan["rows"]:
                    edge_id = row["id"]
                    if edge_id not in active or row["score"] > active[edge_id]:
                        active[edge_id] = row["score"]
            memory_active: list[list[Any]] = []
            session_edges: list[dict] = []
            for edge_id, score in active.items():
                edge = by_id.get(edge_id)
                if edge is None:
                    continue
                production = edge_id in base_ids
                if production and edge.kind == "conversation":
                    # La carte donne déjà l'orange à la première fusion et une
                    # clé propre aux suivantes ; le snapshot n'a pas à dupliquer
                    # cette origine dans la palette.
                    category = "fused"
                    self.palette.ensure("fused")
                else:
                    category = category_for_edge(edge, production=production)
                memory_active.append([edge_id, round(float(score), 4)])
                if not production:
                    session_edges.append(
                        {
                            "id": edge.id,
                            "cat": category,
                            "label": edge.label,
                            "origin": edge.origin,
                            "created_at": edge.created_at,
                            "kind": edge.kind,
                            "subject": edge.subject,
                            "relation": edge.relation,
                            "value": edge.value,
                        }
                    )
            # Zones cortex : chaque paramètre dense participe au forward ; les
            # têtes publient leur focus mesuré (pas une estimation).
            zones: dict[str, dict] = {}
            steps = answer["steps"]
            if steps:
                sums: dict[str, list[float]] = {}
                for step in steps:
                    for layer_index, focus_values in enumerate(step["focus"]):
                        for head_index, focus in enumerate(focus_values):
                            key = f"L{layer_index}.H{head_index}"
                            sums.setdefault(key, []).append(float(focus))
                if self._zones_cache is None and self.engine is not None:
                    self._zones_cache = build_zones(self.engine.cortex)
                static_by_id = {zone["id"]: zone for zone in (self._zones_cache or [])}
                for zone_key, values in sums.items():
                    meta = static_by_id.get(zone_key, {})
                    zones[zone_key] = {
                        "focus": round(sum(values) / len(values), 6),
                        "steps": len(values),
                        "params": int(meta.get("params", 0)),
                        "actifs": int(meta.get("params", 0)),
                    }
                # Le cortex est dense : embeddings, MLP, tête de lecture ont
                # participé à chaque pas.  On publie leur compteur réel.
                for zone in self._zones_cache or []:
                    if zone["group"] not in ("embed", "mlp", "norm", "head"):
                        continue
                    zones.setdefault(
                        zone["id"],
                        {
                            "focus": None,
                            "steps": len(steps),
                            "params": int(zone["params"]),
                            "actifs": int(zone["params"]),
                        },
                    )
            self._seq += 1
            snapshot = {
                "schema": "numenia.s39.snapshot/1",
                "kind": "answer",
                "run_id": self.run_id,
                "live_id": answer["live_id"],
                "seq": int(self._seq),
                "answer_id": f"S39-{self._seq:05d}",
                "ts": _now_iso(),
                "session_id": answer["session_id"],
                "question": answer["question"],
                "answer": str(result.get("answer", "")),
                "origin": str(result.get("origin", "")),
                "memory": bool(result.get("memory", False)),
                "score": result.get("score"),
                "edge_id": result.get("edge_id"),
                "latency_ms": round(float(result.get("latency_ms", 0.0)), 3),
                "probe_ms": round(float(answer.get("overhead_ms", 0.0)) + (time.perf_counter() - finish_started) * 1000.0, 3),
                "memory_scanned": sum(int(scan.get("scanned", 0)) for scan in answer["scans"]),
                "memory_actives": sum(int(scan.get("n", 0)) for scan in answer["scans"]),
                "session_edges": session_edges,
                "memory_active": memory_active,
                "winner": answer["winner"],
                "stages": answer["stages"],
                "tokens": answer["tokens"],
                "cortex_steps": steps,
                "zones": zones,
                "palette": self.palette.to_list(),
            }
            self._history.append(snapshot)
            self._broadcast(snapshot)
            return snapshot

    # -- diffusion -------------------------------------------------------
    def subscribe(self) -> queue.Queue:
        channel: queue.Queue = queue.Queue(maxsize=64)
        with self._lock:
            self._subscribers.add(channel)
        return channel

    def unsubscribe(self, channel: queue.Queue) -> None:
        with self._lock:
            self._subscribers.discard(channel)

    def history(self) -> list[dict]:
        with self._lock:
            return list(self._history)

    def last(self) -> dict | None:
        with self._lock:
            return self._history[-1] if self._history else None

    # -- carte statique --------------------------------------------------
    def map_data(self, engine: Any | None = None) -> dict:
        target = engine or self.engine
        if target is None:
            raise RuntimeError("sonde : aucun cerveau attaché")
        journal_blob = {}
        try:
            journal_blob = target.journal.read()
        except Exception:
            journal_blob = {}
        verdicts: dict[str, dict] = {}
        for entry in journal_blob.get("entries", []) if isinstance(journal_blob, dict) else []:
            for connection in entry.get("connexions", []) or []:
                edge_id = str(connection.get("id", ""))
                if edge_id:
                    verdicts[edge_id] = {
                        "verdict": entry.get("verdict_commanditaire"),
                        "date": entry.get("date"),
                        "journal_id": entry.get("id"),
                    }
        memory: list[dict] = []
        fused_first = True
        for edge in target.base_store.edges:
            if edge.kind == "conversation":
                # La première fusion garde l'orange historique ; les suivantes
                # reçoivent une clé et une teinte propres, sans collision.
                category = "fused" if fused_first else fusion_key(edge)
                fused_first = False
                self.palette.ensure(category, edge.origin)
            else:
                category = category_for_edge(edge, production=True)
            memory.append(
                {
                    "id": edge.id,
                    "cat": category,
                    "label": edge.label,
                    "origin": edge.origin,
                    "created_at": edge.created_at,
                    "kind": edge.kind,
                    "subject": edge.subject,
                    "relation": edge.relation,
                    "value": edge.value,
                    "verdict": verdicts.get(edge.id),
                }
            )
        self.palette.ensure("core")
        self.palette.ensure("organ")
        self.palette.ensure("cortex")
        core = {
            "nodes": int(target.brain.n_nodes),
            "edges": [
                [int(left), int(right)]
                for left, right in target.brain.edge_index[:, : int(target.brain.ne)].t().tolist()
            ],
            "params": int(sum(parameter.numel() for parameter in target.brain.parameters())),
            "forward": False,
        }
        zones = build_zones(target.cortex)
        organ_color = self.palette.ensure("organ")["color"]
        for zone in zones:
            zone["color"] = organ_color
        return {
            "schema": "numenia.s39.map/1",
            "generated_at": _now_iso(),
            "meta": {
                "memory": len(memory),
                "core_nodes": core["nodes"],
                "core_edges": len(core["edges"]),
                "core_params": core["params"],
                "cortex_params": int(target.cortex.n_parameters),
                "zones_params": zone_total(zones),
                "cortex_config": target.cortex.config.to_dict(),
                "floor": target.floor(),
                "no_system_prompt": True,
                "external_weights": 0,
                "probe": self.name,
            },
            "palette": self.palette.to_list(),
            "memory": memory,
            "core": core,
            "zones": zones,
        }
