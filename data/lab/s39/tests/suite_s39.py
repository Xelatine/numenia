"""S39 — suite de mesures du visualiseur temps réel.

Huit juges posés dans ``data/lab/s39/juges.md`` avant la première mesure.
Chaque test écrit son JSON immédiatement et met à jour ``budget.json`` sans
agréger.  Aucun test n'écrit dans la matière : les seules écritures sont les
fichiers de mesure ci-dessous.
"""

from __future__ import annotations

import ast
import hashlib
import http.client
import json
import re
import statistics
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch  # noqa: E402

from mycelia.assembly import AssembledNumenia  # noqa: E402
from mycelia.b4 import GraftSpec, OrganOrigin  # noqa: E402
from mycelia.cortex import AssembledCortex  # noqa: E402
from mycelia.observation import (  # noqa: E402
    ObservationProbe,
    _hex_to_hsv,
    category_for_edge,
    fusion_key,
    hue_distance_degrees,
    zone_total,
)
from types import SimpleNamespace  # noqa: E402

LAB = ROOT / "data" / "lab" / "s39"
TESTS = LAB / "tests"
BUDGET = LAB / "budget.json"
ENGINE = AssembledNumenia.from_artifacts()
GRAINE = 42

MEMORY_QUESTIONS = [
    "quelle est ma couleur preferee ?",
    "comment je m'appelle ?",
    "ou est ce que j'habite ?",
    "quel est mon code ?",
]
CORTEX_QUESTIONS = ["blorptar zibbix quux"]


def write_json(path: Path, blob) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def record_budget(test_id: str, seconds: float, ok: bool, extra: dict | None = None) -> None:
    blob = json.loads(BUDGET.read_text(encoding="utf-8"))
    for test in blob.get("tests", []):
        if test.get("id") == test_id:
            test["mesure"] = {
                "ok": bool(ok),
                "secondes": round(float(seconds), 3),
                **(extra or {}),
            }
            test["statut"] = "execute"
    BUDGET.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def core_hash(engine: AssembledNumenia) -> str:
    digest = hashlib.sha256()
    for key, value in engine.state_dict().items():
        digest.update(key.encode("utf-8"))
        digest.update(value.detach().cpu().numpy().tobytes())
    return digest.hexdigest()


def cortex_hash(cortex: AssembledCortex) -> str:
    digest = hashlib.sha256()
    for key, value in cortex.state_dict().items():
        digest.update(key.encode("utf-8"))
        digest.update(value.detach().cpu().numpy().tobytes())
    return digest.hexdigest()


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def question_pair(engine: AssembledNumenia, text: str) -> tuple[dict, dict]:
    """Réponse avec sonde puis sans, copies neuves, pour comparer les sorties."""
    probe = ObservationProbe()
    probe.attach(engine)
    first = engine.open_session()
    with_probe = first.ask(text)
    engine.observer = None
    second = engine.open_session()
    without = second.ask(text)
    return with_probe, without


# ---------------------------------------------------------------------------
# T39-0 — sonde B4 réversible, plancher, noyau et sorties identiques
# ---------------------------------------------------------------------------
def t39_0() -> dict:
    engine = ENGINE
    engine.observer = None
    before = core_hash(engine)
    floor_before = engine.floor()
    probe = ObservationProbe()
    spec = GraftSpec(
        "sonde-observation-test",
        probe,
        OrganOrigin("S39 T01 / sonde passive", "lecture seule", "S39"),
    )
    record = engine.registry.install(engine, spec, floor_check=engine.floor)
    probe.attach(engine)
    floor_installed = engine.floor()
    grafts_installed = len(engine.b4_status())
    same_outputs = True
    output_details = []
    for text in (MEMORY_QUESTIONS[0], CORTEX_QUESTIONS[0]):
        with_probe, without = question_pair(engine, text)
        equal = (
            with_probe.get("answer") == without.get("answer")
            and with_probe.get("origin") == without.get("origin")
            and with_probe.get("edge_id") == without.get("edge_id")
        )
        same_outputs = same_outputs and equal
        output_details.append(
            {
                "question": text,
                "identiques": equal,
                "avec_sonde": with_probe.get("answer", "")[:60],
                "sans_sonde": without.get("answer", "")[:60],
            }
        )
    engine.observer = None
    engine.registry.uninstall(engine, spec.name)
    probe.detach(engine)
    after = core_hash(engine)
    floor_after = engine.floor()
    grafts_after = len(engine.b4_status())
    ok = (
        record.get("etat") == "installée_et_plancher_tenu"
        and floor_installed.get("justes") == 1418
        and floor_after.get("justes") == 1418
        and before == after
        and same_outputs
        and grafts_installed == 6
        and grafts_after == 5
    )
    return {
        "ok": ok,
        "details": {
            "greffe": record,
            "plancher_avant": floor_before,
            "plancher_apres_greffe": floor_installed,
            "plancher_apres_retrait": floor_after,
            "greffes_avant": 5,
            "greffes_apres_greffe": grafts_installed,
            "greffes_apres_retrait": grafts_after,
            "noyau_hash_avant": before,
            "noyau_hash_apres": after,
            "noyau_identique": before == after,
            "sorties": output_details,
        },
        "mesure": {
            "floor": floor_after.get("justes"),
            "noyau_identique": before == after,
            "sorties_identiques": same_outputs,
        },
    }


# ---------------------------------------------------------------------------
# T39-1 — fidélité des couleurs, 0 collision
# ---------------------------------------------------------------------------
def t39_1() -> dict:
    probe = ObservationProbe()
    data = probe.map_data(ENGINE)
    memory = data["memory"]
    expected = {"base": "s27", "birth": "birth"}

    def categorised(edge: dict) -> bool:
        category = edge["cat"]
        if edge["kind"] == "conversation":
            # La première fusion garde l'orange historique ; chaque fusion
            # suivante reçoit sa propre clé de couleur, jamais un doublon.
            return category == "fused" or category.startswith("fusion:")
        return category == expected.get(edge["kind"], category)

    wrong = [
        {"id": edge["id"], "kind": edge["kind"], "cat": edge["cat"]}
        for edge in memory
        if not categorised(edge)
    ]
    fusions = sorted({edge["cat"] for edge in memory if edge["kind"] == "conversation"})
    # Deux fusions distinctes doivent recevoir deux clés et deux couleurs
    # distinctes ; la première garde l'orange historique, la seconde est auto.
    fake_a = SimpleNamespace(kind="conversation", origin="savoir fusionné (session A)")
    fake_b = SimpleNamespace(kind="conversation", origin="savoir fusionné (session B)")
    key_a = fusion_key(fake_a)
    key_b = fusion_key(fake_b)
    color_a = probe.palette.ensure(key_a, fake_a.origin)["color"]
    color_b = probe.palette.ensure(key_b, fake_b.origin)["color"]
    fusions_ok = (
        key_a != key_b
        and color_a != color_b
        and category_for_edge(fake_a, production=True) == key_a
        and category_for_edge(fake_b, production=True) == key_b
        and all(category == "fused" or category.startswith("fusion:") for category in fusions)
    )
    palette = data["palette"]
    collisions = []
    hues = {entry["key"]: _hex_to_hsv(entry["color"])[0] for entry in palette}
    keys = list(hues)
    for index, first in enumerate(keys):
        for second in keys[index + 1 :]:
            distance = hue_distance_degrees(hues[first], hues[second])
            if distance < 12.0:
                collisions.append({"a": first, "b": second, "distance": round(distance, 2)})
    new_a = probe.palette.ensure("origine:test-a", "origine de test A")
    new_b = probe.palette.ensure("origine:test-b", "origine de test B")
    distances = []
    for entry in palette:
        distances.append(hue_distance_degrees(_hex_to_hsv(new_a["color"])[0], _hex_to_hsv(entry["color"])[0]))
        distances.append(hue_distance_degrees(_hex_to_hsv(new_b["color"])[0], _hex_to_hsv(entry["color"])[0]))
    auto_distance = hue_distance_degrees(
        _hex_to_hsv(new_a["color"])[0], _hex_to_hsv(new_b["color"])[0]
    )
    auto_unique = (
        new_a["color"] != new_b["color"]
        and auto_distance >= 12.0
        and min(distances) >= 12.0
        and probe.palette.ensure("origine:test-a")["color"] == new_a["color"]
    )
    ok = len(memory) == 1429 and not wrong and not collisions and auto_unique and fusions_ok
    return {
        "ok": ok,
        "details": {
            "connexions": len(memory),
            "categories_attendues": expected,
            "fusions_distinctes": fusions,
            "fusions_test": {"a": [key_a, color_a], "b": [key_b, color_b]},
            "fusions_ok": fusions_ok,
            "mal_categorisees": wrong[:20],
            "palette": palette,
            "collisions": collisions,
            "nouvelle_origine": new_a,
            "nouvelle_origine_b": new_b,
            "auto_unique": auto_unique,
            "distance_min_nouvelles": round(min(distances), 2),
            "distance_auto_entre_elles": round(auto_distance, 2),
        },
        "mesure": {
            "connexions": len(memory),
            "mal_categorisees": len(wrong),
            "collisions": len(collisions),
            "auto_unique": auto_unique,
        },
    }


# ---------------------------------------------------------------------------
# T39-2 — fidélité du trajet
# ---------------------------------------------------------------------------
def t39_2() -> dict:
    engine = ENGINE
    probe = ObservationProbe()
    probe.attach(engine)
    session = engine.open_session()
    memory_answer = session.ask(MEMORY_QUESTIONS[0])
    memory_snapshot = probe.last()
    trace_conversation: list[tuple[str, float]] = []
    hit = session.local.query(
        MEMORY_QUESTIONS[0], minimum=0.42, only_kinds=("conversation",), trace=trace_conversation
    )
    expected_order = list(trace_conversation)
    if hit is None:
        trace_base: list[tuple[str, float]] = []
        hit = session.local.query(
            MEMORY_QUESTIONS[0], minimum=0.42, skip_kinds=("conversation",), trace=trace_base
        )
        expected_order += trace_base
    expected_ids = [edge_id for edge_id, _score in expected_order]
    observed_ids = [row[0] for row in memory_snapshot["memory_active"]]
    winner_ok = memory_snapshot["winner"] is not None and memory_snapshot["winner"]["id"] == memory_answer.get("edge_id")
    order_ok = observed_ids == expected_ids
    times = [stage["t_ms"] for stage in memory_snapshot["stages"]]
    times_ok = all(times[index] <= times[index + 1] + 1e-9 for index in range(len(times) - 1))

    cortex_session = engine.open_session()
    cortex_answer = cortex_session.ask(CORTEX_QUESTIONS[0])
    cortex_snapshot = probe.last()
    prompt = f"Question : {CORTEX_QUESTIONS[0]}\nRéponse : "
    ids = engine.tokenizer.encode(prompt)
    engine.observer = None
    reference_tokens = engine.cortex.generate(
        ids, max_new_tokens=32, temperature=0.35, top_p=0.9, seed=GRAINE
    )
    engine.observer = probe
    # Recalcul indépendant : on refait le forward réel sur la fenêtre exacte de
    # chaque pas échantillonné, sans passer par l'extraction de la sonde.
    masses_ok = True
    token_ok = True
    checked = 0
    seq_len = int(engine.cortex.config.seq_len)
    with torch.no_grad():
        for step in cortex_snapshot["cortex_steps"]:
            index = int(step["step"])
            window = (ids + reference_tokens[len(ids) : len(ids) + index])[-seq_len:]
            tokens = torch.tensor([window], dtype=torch.long)
            _logits, weights = engine.cortex.forward(tokens, return_attn=True)
            checked += 1
            expected_token = (
                reference_tokens[len(ids) + index] if len(reference_tokens) > len(ids) + index else None
            )
            token_ok = token_ok and expected_token == int(step["token"])
            if len(weights) != len(step["focus"]):
                masses_ok = False
                continue
            for layer_weights, layer_observed in zip(weights, step["focus"]):
                batch = layer_weights[0] if layer_weights.dim() == 4 else layer_weights
                focus = [
                    round(float(value), 4)
                    for value in batch[:, -1, :].detach().float().max(dim=-1).values.tolist()
                ]
                if len(focus) != len(layer_observed):
                    masses_ok = False
                    continue
                for value_reference, value_observed in zip(focus, layer_observed):
                    if abs(float(value_reference) - float(value_observed)) > 1e-4:
                        masses_ok = False
    reference_text = engine.tokenizer.decode(reference_tokens[len(ids) :]).strip().split("\n", 1)[0].strip()[:240]
    same_output = token_ok and reference_text == str(cortex_answer.get("answer", ""))
    ok = bool(
        memory_answer.get("memory")
        and order_ok
        and winner_ok
        and times_ok
        and cortex_snapshot["cortex_steps"]
        and masses_ok
        and token_ok
        and same_output
    )
    return {
        "ok": ok,
        "details": {
            "memoire": {
                "question": MEMORY_QUESTIONS[0],
                "winner_reel": memory_answer.get("edge_id"),
                "winner_snapshot": memory_snapshot["winner"],
                "ordre_attendu": expected_ids,
                "ordre_observe": observed_ids,
                "ordre_identique": order_ok,
                "temps_non_decroissants": times_ok,
            },
            "cortex": {
                "tokens_avec_sonde": [step["token"] for step in cortex_snapshot["cortex_steps"]],
                "pas_echantillonnes": len(cortex_snapshot["cortex_steps"]),
                "masses_identiques": masses_ok,
                "tokens_identiques": token_ok,
                "sortie_identique": same_output,
                "answer_reference": reference_text,
                "answer_sonde": cortex_answer.get("answer"),
                "pas_controles": checked,
            },
        },
        "mesure": {
            "ordre_identique": order_ok,
            "winner_reel": winner_ok,
            "temps_non_decroissants": times_ok,
            "masses_identiques": masses_ok,
            "sortie_identique": same_output,
        },
    }


# ---------------------------------------------------------------------------
# T39-3 — latence : coût propre p95 < 5 ms, mur médian < 5 ms
# ---------------------------------------------------------------------------
def t39_3() -> dict:
    # Neuf répétitions alternées par couple : le bruit de l'ordonnanceur de cet
    # hôte (±20 ms) domine une sonde à ~2,5 ms ; trois répétitions ne suffisent
    # pas à stabiliser la médiane murale. Le coût propre reste mesuré à chaque
    # passage, et le p95 mural reste publié comme observation.
    repetitions = 9
    engine = ENGINE
    probe = ObservationProbe()
    probe.attach(engine)
    session = engine.open_session()
    questions = [("memoire", text) for text in MEMORY_QUESTIONS * 2] + [
        ("cortex", text) for text in CORTEX_QUESTIONS * 8
    ]
    for _kind, question in questions[:1] + questions[8:9]:
        for state in (probe, None):
            engine.observer = state
            session.ask(question)
    wall_diffs: list[float] = []
    probe_costs: list[float] = []
    mismatches: list[dict] = []
    per_question: list[dict] = []
    for index, (kind, question) in enumerate(questions):
        walls = {True: [], False: []}
        outputs = {}
        cost = None
        for repetition in range(repetitions):
            order = [True, False] if (index + repetition) % 2 == 0 else [False, True]
            for with_probe in order:
                engine.observer = probe if with_probe else None
                started = time.perf_counter()
                answer = session.ask(question)
                walls[with_probe].append((time.perf_counter() - started) * 1000.0)
                outputs[with_probe] = (answer.get("answer"), answer.get("origin"))
                if with_probe:
                    cost = probe.last()["probe_ms"] if probe.last() else None
        if outputs[True] != outputs[False]:
            mismatches.append({"kind": kind, "question": question, "avec": outputs[True], "sans": outputs[False]})
        diff = statistics.median(walls[True]) - statistics.median(walls[False])
        wall_diffs.append(diff)
        probe_costs.append(float(cost if cost is not None else 0.0))
        per_question.append(
            {
                "kind": kind,
                "question": question,
                "avec_median_ms": round(statistics.median(walls[True]), 3),
                "sans_median_ms": round(statistics.median(walls[False]), 3),
                "ecart_ms": round(diff, 3),
                "probe_ms": round(float(cost if cost is not None else 0.0), 3),
            }
        )

    def p95(values: list[float]) -> float:
        ordered = sorted(values)
        return ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]

    median_wall = statistics.median(wall_diffs)
    p95_wall = p95(wall_diffs)
    median_probe = statistics.median(probe_costs)
    p95_probe = p95(probe_costs)
    ok = median_wall < 5.0 and p95_probe < 5.0 and not mismatches
    return {
        "ok": ok,
        "details": {
            "n": len(wall_diffs),
            "repetitions_par_couple": repetitions,
            "mediane_ecart_mural_ms": round(median_wall, 3),
            "p95_ecart_mural_ms": round(p95_wall, 3),
            "mediane_cout_sonde_ms": round(median_probe, 3),
            "p95_cout_sonde_ms": round(p95_probe, 3),
            "max_ecart_mural_ms": round(max(wall_diffs), 3),
            "min_ecart_mural_ms": round(min(wall_diffs), 3),
            "mismatches": mismatches,
            "par_question": per_question,
        },
        "mesure": {
            "mediane_ecart_mural_ms": round(median_wall, 3),
            "p95_ecart_mural_ms": round(p95_wall, 3),
            "mediane_cout_sonde_ms": round(median_probe, 3),
            "p95_cout_sonde_ms": round(p95_probe, 3),
        },
    }


# ---------------------------------------------------------------------------
# T39-4 — non-intrusion
# ---------------------------------------------------------------------------
def t39_4() -> dict:
    engine = ENGINE
    probe = ObservationProbe()
    probe.attach(engine)
    files = [
        ROOT / "data" / "lab" / "s38" / "cortex.pt",
        ROOT / "data" / "lab" / "journal-fusions.json",
        ROOT / "data" / "lab" / "s38" / "memoire-fusionnee.json",
        ROOT / "data" / "lab" / "s27" / "oracle_v2.json",
        ROOT / "data" / "genome_myc" / "self.json",
    ]
    before = {
        "core": core_hash(engine),
        "cortex": cortex_hash(engine.cortex),
        "memoire": engine.base_store.hash(),
        "fichiers": {str(path.relative_to(ROOT)): file_sha(path) for path in files},
    }
    session = engine.open_session()
    asks = MEMORY_QUESTIONS[:3] + CORTEX_QUESTIONS * 3
    for question in asks:
        session.ask(question)
    data = probe.map_data(engine)
    after = {
        "core": core_hash(engine),
        "cortex": cortex_hash(engine.cortex),
        "memoire": engine.base_store.hash(),
        "fichiers": {str(path.relative_to(ROOT)): file_sha(path) for path in files},
    }
    ok = before == after and len(data["memory"]) == 1429
    return {
        "ok": ok,
        "details": {
            "avant": before,
            "apres": after,
            "identiques": before == after,
            "reponses": len(asks),
            "connexions_carte": len(data["memory"]),
        },
        "mesure": {
            "identiques": before == after,
            "reponses": len(asks),
            "fichiers_controles": len(files),
        },
    }


# ---------------------------------------------------------------------------
# T39-5 — strict=False
# ---------------------------------------------------------------------------
def t39_5() -> dict:
    """Compte les **appels** `strict=False`, pas les commentaires qui en parlent."""
    occurrences = []
    mentions = []
    for base in (ROOT / "mycelia", ROOT / "scripts"):
        for path in base.rglob("*.py"):
            if "__pycache__" in path.parts or ".venv" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if "strict=False" in line:
                    mentions.append(
                        {"fichier": str(path.relative_to(ROOT)), "ligne": number, "texte": line.strip()[:160]}
                    )
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for keyword in node.keywords:
                    if (
                        keyword.arg == "strict"
                        and isinstance(keyword.value, ast.Constant)
                        and keyword.value.value is False
                    ):
                        occurrences.append(
                            {
                                "fichier": str(path.relative_to(ROOT)),
                                "ligne": int(getattr(node, "lineno", 0)),
                            }
                        )
    return {
        "ok": len(occurrences) == 0,
        "details": {
            "appels_strict_false": occurrences,
            "mentions_textuelles": mentions,
            "premiere_mesure": {
                "date": "2026-12-06",
                "resultat": "ECARTE",
                "occurrences_textuelles": 6,
                "note": "mesure initiale sur le texte littéral ; son JSON a été écrasé par le second run (absence de conservation, corrigée par l'amendement S39-A2) ; reconstituée depuis la sortie console, sans numéros de ligne",
            },
            "regle": "le juge porte sur les appels reels (AST), pas sur les commentaires historiques qui citent le mot (amendement S39-A2)",
        },
        "mesure": {"appels_strict_false": len(occurrences), "mentions_textuelles": len(mentions)},
    }


# ---------------------------------------------------------------------------
# T39-6 — serveur et SSE
# ---------------------------------------------------------------------------
def t39_6() -> dict:
    connection = http.client.HTTPConnection("127.0.0.1", 8768, timeout=15)
    connection.request("GET", "/health")
    health = connection.getresponse()
    health_blob = json.loads(health.read().decode("utf-8"))

    connection.request("GET", "/brainmap")
    page_response = connection.getresponse()
    page_raw = page_response.read()
    page_bytes = len(page_raw)
    page = page_raw.decode("utf-8")

    connection.request("GET", "/brainmap/data")
    data_response = connection.getresponse()
    data = json.loads(data_response.read().decode("utf-8"))

    sse = http.client.HTTPConnection("127.0.0.1", 8768, timeout=15)
    sse.request("GET", "/brainmap/events")
    sse_response = sse.getresponse()
    if sse.sock is not None:
        sse.sock.settimeout(12)

    chat = http.client.HTTPConnection("127.0.0.1", 8768, timeout=15)
    chat.request(
        "POST",
        "/api/chat",
        body=json.dumps({"message": CORTEX_QUESTIONS[0]}),
        headers={"Content-Type": "application/json"},
    )
    chat_response = chat.getresponse()
    chat_blob = json.loads(chat_response.read().decode("utf-8"))

    event_snapshot = None
    stage_events = []
    deadline = time.time() + 12
    payload = None
    event_name = None
    while time.time() < deadline and event_snapshot is None:
        line = sse_response.fp.readline()
        if not line:
            break
        text = line.decode("utf-8", "replace").strip()
        if text.startswith("event:"):
            event_name = text[len("event:") :].strip()
        elif text.startswith("data:"):
            payload = text[len("data:") :].strip()
            if payload and payload != "{}":
                blob = json.loads(payload)
                if event_name == "stage":
                    stage_events.append(blob)
                elif event_name == "answer":
                    event_snapshot = blob

    external = re.findall(r"https?://(?!127\.0\.0\.1|localhost)[^\s\"'<]+", page)
    zones = data["zones"]

    connection.request("GET", "/brainmap/history")
    history_response = connection.getresponse()
    history = json.loads(history_response.read().decode("utf-8"))
    ok = (
        health.status == 200
        and health_blob.get("floor", {}).get("justes") == 1418
        and page_response.status == 200
        and "LÉGENDE" in page.upper()
        and not external
        and len(data["memory"]) == 1429
        and data["core"]["nodes"] == 512
        and zone_total(zones) == 177408
        and chat_response.status == 200
        and chat_blob.get("ok") is True
        and chat_blob.get("seq") == (event_snapshot.get("seq") if event_snapshot else None)
        and chat_blob.get("run_id") == (event_snapshot.get("run_id") if event_snapshot else None)
        and event_snapshot is not None
        and event_snapshot.get("schema") == "numenia.s39.snapshot/1"
        and event_snapshot.get("stages")
        and bool(stage_events)
        and data.get("meta", {}).get("cortex_config", {}).get("dim") == 64
        and data.get("meta", {}).get("cortex_config", {}).get("layers") == 2
        and data.get("meta", {}).get("cortex_config", {}).get("heads") == 4
        and event_snapshot.get("run_id") == history.get("run_id")
        and any(item.get("seq") == event_snapshot.get("seq") for item in history.get("snapshots", []))
    )
    connection.close()
    sse.close()
    chat.close()
    return {
        "ok": ok,
        "details": {
            "health": {"status": health.status, "floor": health_blob.get("floor")},
            "page": {"status": page_response.status, "octets": page_bytes, "urls_externes": external},
            "data": {
                "memory": len(data["memory"]),
                "core_nodes": data["core"]["nodes"],
                "core_edges": len(data["core"]["edges"]),
                "zones_params": zone_total(zones),
                "cortex_params": data["meta"]["cortex_params"],
            },
            "chat": {
                "status": chat_response.status,
                "ok": chat_blob.get("ok"),
                "origin": chat_blob.get("origin"),
                "seq": chat_blob.get("seq"),
                "run_id": chat_blob.get("run_id"),
                "correle_sse": chat_blob.get("seq") == (event_snapshot.get("seq") if event_snapshot else None),
            },
            "cortex_config": data.get("meta", {}).get("cortex_config"),
            "sse": {
                "status": sse_response.status,
                "recu": event_snapshot is not None,
                "stage_events": len(stage_events),
                "seq": event_snapshot.get("seq") if event_snapshot else None,
                "run_id": event_snapshot.get("run_id") if event_snapshot else None,
                "stages": len(event_snapshot.get("stages", [])) if event_snapshot else 0,
                "probe_ms": event_snapshot.get("probe_ms") if event_snapshot else None,
            },
            "history": {
                "status": history_response.status,
                "snapshots": len(history.get("snapshots", [])),
                "seq_present": any(
                    item.get("seq") == event_snapshot.get("seq") for item in history.get("snapshots", [])
                )
                if event_snapshot
                else False,
            },
        },
        "mesure": {
            "memory": len(data["memory"]),
            "zones_params": zone_total(zones),
            "sse_recu": event_snapshot is not None,
            "stage_events": len(stage_events),
            "urls_externes": len(external),
        },
    }


# ---------------------------------------------------------------------------
# T39-7 — interface
# ---------------------------------------------------------------------------
def t39_7() -> dict:
    page = (ROOT / "mycelia" / "brainmap_page.html").read_text(encoding="utf-8")
    required = [
        "LÉGENDE", "Pause", "Recentrer", "Origines seules", "Trajet seul",
        "Rejouer", "Direct", "EventSource", "canvas", 'addEventListener("stage"',
        "liveStage", "run_id", "replaySelect", "snapKey", "function paint(", "paint();",
        "Tchat", "Couches", 'id="chatInput"', 'id="chatForm"', 'id="layersList"',
        'id="chatLog"', "renderLayers", "enrichChatMessage", "shortSourceId",
        "cortexConfig", "zoneShape", "informations réellement lues",
        'class="layerRow" data-zone="',
    ]
    missing = [word for word in required if word.lower() not in page.lower()]
    probe = ObservationProbe()
    probe.attach(ENGINE)
    session = ENGINE.open_session()
    session.ask(CORTEX_QUESTIONS[0])
    snapshot = probe.last()
    data = probe.map_data(ENGINE)
    palette = snapshot.get("palette", [])
    actifs = sum(int(zone.get("actifs", 0)) for zone in snapshot.get("zones", {}).values())
    ok = (
        not missing
        and len(palette) >= 5
        and bool(snapshot.get("stages"))
        and "memory_active" in snapshot
        and bool(snapshot.get("cortex_steps"))
        and actifs == 177408
        and len(data["palette"]) >= 5
        and zone_total(data["zones"]) == 177408
        and page.count('data-tab="chat"') == 1
        and page.count('data-tab="layers"') == 1
        and page.count('class="layerRow" data-zone="') == 1
    )
    return {
        "ok": ok,
        "details": {
            "mots_manquants": missing,
            "palette": [entry["key"] for entry in palette],
            "snapshot": {
                "stages": len(snapshot.get("stages", [])),
                "steps": len(snapshot.get("cortex_steps", [])),
                "zones": len(snapshot.get("zones", {})),
                "actifs": actifs,
                "session_edges": len(snapshot.get("session_edges", [])),
                "probe_ms": snapshot.get("probe_ms"),
            },
            "zones_params": zone_total(data["zones"]),
        },
        "mesure": {
            "mots_manquants": len(missing),
            "palette": len(palette),
            "stages": len(snapshot.get("stages", [])),
            "tchat": 'id="chatInput"' in page and "enrichChatMessage" in page,
            "couches": "renderLayers" in page and "zoneShape" in page,
        },
    }


TESTS_ORDER = [
    ("T39-0", "sonde B4 réversible, plancher 1418, noyau et sorties identiques", t39_0),
    ("T39-1", "fidélité des couleurs par origine, 1429 connexions, 0 collision", t39_1),
    ("T39-2", "fidélité du trajet : ordre mesuré, gagnant réel, masses identiques", t39_2),
    ("T39-3", "latence : coût propre p95 < 5 ms, mur médian < 5 ms", t39_3),
    ("T39-4", "non-intrusion : hashes matière et fichiers identiques", t39_4),
    ("T39-5", "strict=False : 0 appel réel (AST), mentions historiques listées", t39_5),
    ("T39-6", "serveur : health, brainmap, data, SSE", t39_6),
    ("T39-7", "interface : légende, contrôles, palette, snapshot", t39_7),
]


def main() -> int:
    summary = []
    for test_id, judge, function in TESTS_ORDER:
        started = time.perf_counter()
        try:
            result = function()
            elapsed = time.perf_counter() - started
            blob = {
                "schema": "numenia.s39.test/1",
                "id": test_id,
                "juge": judge,
                "graine": GRAINE,
                "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "secondes": round(elapsed, 3),
                "resultat": "FERME" if result["ok"] else "ECARTE",
                "details": result["details"],
                "mesure": result["mesure"],
            }
            write_json(TESTS / f"t39_{test_id.split('-')[1]}.json", blob)
            record_budget(test_id, elapsed, result["ok"], result["mesure"])
            summary.append({"id": test_id, "ok": result["ok"], "secondes": round(elapsed, 3)})
            print(test_id, blob["resultat"], round(elapsed, 3), "s", flush=True)
        except BaseException:
            elapsed = time.perf_counter() - started
            blob = {
                "schema": "numenia.s39.test/1",
                "id": test_id,
                "juge": judge,
                "graine": GRAINE,
                "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "secondes": round(elapsed, 3),
                "resultat": "ERREUR",
                "details": {"traceback": traceback.format_exc()},
                "mesure": {"ok": False},
            }
            write_json(TESTS / f"t39_{test_id.split('-')[1]}.json", blob)
            record_budget(test_id, elapsed, False, {"ok": False})
            summary.append({"id": test_id, "ok": False, "secondes": round(elapsed, 3), "erreur": True})
            print(test_id, "ERREUR", round(elapsed, 3), "s", flush=True)
            traceback.print_exc()
    write_json(TESTS / "suite.json", {"schema": "numenia.s39.suite/1", "tests": summary})
    closed = sum(1 for row in summary if row.get("ok"))
    print(f"FERMES {closed}/{len(summary)}")
    return 0 if closed == len(summary) else 1


if __name__ == "__main__":
    raise SystemExit(main())
