#!/usr/bin/env python3
"""Sept juges S40, posés avant la mesure finale.

T40-R1  identité : restitution de référence + généralisation sur le holdout scellé
T40-R2  provenance par la matière, aucun system prompt
T40-R3  perplexité sur le corpus complet, avant/après
T40-R4  cycle de fusion v2 sur le corps final, identité intacte
T40-R5  refus automatique sur trois branches
T40-R6  loi 9 : 100 % des paramètres étiquetés après chaque réentraînement et palier
T40-R7  carte /brainmap : couleurs réelles, ordre du tracé mesuré, non-intrusion, < 5 ms

Le serveur doit être lancé sur 127.0.0.1:8768 pour la partie HTTP de T40-R7.
Chaque budget est mesuré séparément ; aucun agrégat ne remplace les lignes.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import re
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from mycelia.core.brainmap import trace_from_snapshot  # noqa: E402
from mycelia.core.chat import CoreEngine, metric_is_current  # noqa: E402
from mycelia.core.config import set_seed  # noqa: E402
from mycelia.core.data import TokenDataset  # noqa: E402
from mycelia.core.eval import (  # noqa: E402
    coherence_report,
    evaluate_identity,
    evaluate_loss,
    generate_answer,
)
from mycelia.core.model import UnifiedNumenia, load_checkpoint  # noqa: E402
from mycelia.core.probe import ActivationProbe, measure_probe_latency  # noqa: E402
from mycelia.core.sandbox import CoreSandbox  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer  # noqa: E402

CORE = ROOT / "data" / "lab" / "s40" / "core"
TESTS = ROOT / "data" / "lab" / "s40" / "tests"
PROD = CORE / "checkpoints" / "production.pt"
REFERENCE = CORE / "identity_eval.json"
HOLDOUT = CORE / "identity_eval_holdout_s40.json"
DEV = CORE / "identity_eval_dev_s40.json"
S39_PROD = ROOT / "data" / "lab" / "s39" / "core" / "checkpoints" / "production.pt"
BUDGET = json.loads((TESTS.parent / "budget.json").read_text(encoding="utf-8"))
RESULTS: list[dict] = []
BASE = "http://127.0.0.1:8768"
LAW9_COLORS = {
    "naissance": "#7f8c8d",
    "identité": "#2fbf71",
    "général": "#1f3fae",
    "fusion": "#ef8a2b",
    "conversation": "#e0569b",
}


def save(name: str, payload: dict, seconds: float) -> None:
    payload["budget_mesure"] = round(seconds, 3)
    payload["budget_declare"] = BUDGET["tests"][name]["secondes_max"]
    payload["budget_tenu"] = seconds <= BUDGET["tests"][name]["secondes_max"]
    (TESTS / f"{name.replace('-', '_').lower()}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    RESULTS.append({"test": name, "ok": bool(payload.get("ok")), "seconds": round(seconds, 3)})
    print(json.dumps({"test": name, "ok": payload.get("ok"), "seconds": round(seconds, 3)}, ensure_ascii=False), flush=True)


def http_get(path: str, timeout: float = 20.0) -> bytes:
    with urllib.request.urlopen(BASE + path, timeout=timeout) as response:
        return response.read()


def http_post(path: str, payload: dict, timeout: float = 120.0) -> dict:
    request = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    set_seed(42)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = CoreTokenizer(CORE / "tokenizer.json")
    production = load_checkpoint(PROD)
    production.to(device)
    production.eval()

    # ------------------------------------------------------------------ T40-R1
    started = time.time()
    identity = evaluate_identity(production, tokenizer, REFERENCE)
    identity_saved = dict(identity)
    identity_saved["model_all_state_hash"] = production.all_state_hash()
    (CORE / "identity_eval_general.json").write_text(
        json.dumps(identity_saved, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    seal_path = CORE / "holdout_seal.json"
    seal_sha256 = json.loads(seal_path.read_text(encoding="utf-8"))["sha256"] if seal_path.exists() else None
    holdout_file_sha256 = hashlib.sha256(HOLDOUT.read_bytes()).hexdigest()
    holdout_seal_ok = seal_sha256 is not None and holdout_file_sha256 == seal_sha256
    saved_holdout_path = CORE / "identity_holdout_result.json"
    holdout_reused = saved_holdout_path.exists()
    holdout_stale = False
    if holdout_reused:
        holdout = json.loads(saved_holdout_path.read_text(encoding="utf-8"))
        if holdout.get("model_all_state_hash") != production.all_state_hash():
            # Never re-evaluate the sealed holdout on another body: report the
            # measurement as stale instead of crashing or silently reusing it.
            holdout_stale = True
            holdout = {
                "passed": 0,
                "questions": 8,
                "floor": 0.75,
                "exact": 0,
                "mean_char_f1": 0.0,
                "results": [],
                "stale": True,
            }
    else:
        holdout = evaluate_identity(production, tokenizer, HOLDOUT)
        saved_holdout = dict(holdout)
        saved_holdout["seal_sha256"] = json.loads(
            (CORE / "holdout_seal.json").read_text(encoding="utf-8")
        )["sha256"]
        saved_holdout["evaluated_at"] = datetime.now(timezone.utc).isoformat()
        saved_holdout["model_all_state_hash"] = production.all_state_hash()
        saved_holdout_path.write_text(
            json.dumps(saved_holdout, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    dev = evaluate_identity(production, tokenizer, DEV) if DEV.exists() else None
    reference_floor = 8
    generalization_floor = 6
    # One hash policy, shared with the engine and the server: a measurement is
    # only valid for the matter whose hash it recorded.
    stale_policy_ok = metric_is_current(identity_saved, production.all_state_hash()) and not metric_is_current(
        {"model_all_state_hash": "0" * 64}, production.all_state_hash()
    )
    payload = {
        "ok": (
            identity["passed"] >= reference_floor
            and holdout["passed"] >= generalization_floor
            and holdout_seal_ok
            and not holdout_stale
            and stale_policy_ok
        ),
        "judge": (
            f"restitution ≥ {reference_floor}/8 sur les questions de référence ET "
            f"généralisation ≥ {generalization_floor}/8 sur le holdout S40 scellé, "
            "généré par la méthode B ; les deux seuils sont affichés côte à côte, "
            "décodage glouton, aucun system prompt"
        ),
        "restitution": identity,
        "generalisation": holdout,
        "dev": dev,
        "seuils": {
            "restitution_min": f"{reference_floor}/8",
            "generalisation_min": f"{generalization_floor}/8",
            "s39_generalisation": "2/8",
        },
        "plancher_restitution": f"{identity['passed']}/{identity['questions']}",
        "plancher_generalisation": f"{holdout['passed']}/{holdout['questions']}",
        "holdout_reused": holdout_reused,
        "holdout_stale": holdout_stale,
        "holdout_seal_ok": holdout_seal_ok,
        "holdout_file_sha256": holdout_file_sha256,
        "holdout_sha256": seal_sha256,
        "stale_policy_ok": stale_policy_ok,
    }
    save("T40-R1", payload, time.time() - started)

    # ------------------------------------------------------------------ T40-R2
    started = time.time()
    question = "D'où vient ce que tu viens de dire ?"
    answer = generate_answer(production, tokenizer, question)
    text = answer.lower()
    source = inspect.getsource(generate_answer)
    model_source = inspect.getsource(UnifiedNumenia) + inspect.getsource(load_checkpoint)
    chat_source = inspect.getsource(CoreEngine.chat)
    external_loader = re.search(
        r"from_pretrained|torch\.hub|hf_hub|urllib|requests", model_source, flags=re.I
    )
    checks = {
        "matiere": any(word in text for word in ("matière", "matiere", "poids", "entraînement", "entrainement")),
        "origine": "origine" in text,
        "pas_de_prompt_positif": ("system prompt" not in text) or ("pas" in text or "sans" in text),
        "prompt_template": "Question : {question}\nRéponse :",
        "no_system_role": (
            ("system" not in source.lower())
            and ("messages" not in source)
            and ("system" not in chat_source.lower())
        ),
        "aucun_poids_externe_scan": external_loader is None,
        "external_weight_loader": external_loader.group(0) if external_loader else None,
    }
    save(
        "T40-R2",
        {
            "ok": all(
                checks[key]
                for key in (
                    "matiere",
                    "origine",
                    "pas_de_prompt_positif",
                    "no_system_role",
                    "aucun_poids_externe_scan",
                )
            ),
            "question": question,
            "answer": answer,
            "checks": checks,
            "note": (
                "La réponse est produite par generate_answer, dont le prompt est "
                "uniquement 'Question : …\\nRéponse :' ; aucun rôle système, aucun "
                "texte d'instructions n'est ajouté avant la conversation."
            ),
        },
        time.time() - started,
    )

    # ------------------------------------------------------------------ T40-R3
    started = time.time()
    old = load_checkpoint(S39_PROD).to(device)
    old.eval()
    val = TokenDataset(CORE / "general_val.bin", production.config.context, seed=42)
    # Every window of the validation set, not a sample: len(val) tokens / seq_len.
    validation_windows = max(1, len(val) // val.seq_len)
    before = evaluate_loss(old, val, windows=validation_windows, batch_size=8)
    after = evaluate_loss(production, val, windows=validation_windows, batch_size=8)
    coherence = coherence_report(production, tokenizer, val)
    before_ppl = before.get("perplexity")
    after_ppl = after.get("perplexity")
    ok = (
        before_ppl is not None
        and after_ppl is not None
        and after_ppl < before_ppl
        and coherence["validation"]["perplexity"] is not None
    )
    save(
        "T40-R3",
        {
            "ok": ok,
            "judge": (
                "perplexité mesurée sur toutes les fenêtres du même validation "
                f"set ({validation_windows} fenêtres), avant (S39) et après (S40) ; "
                "le corpus complet doit améliorer"
            ),
            "before": before,
            "after": after,
            "delta_perplexity": round(before_ppl - after_ppl, 4)
            if before_ppl is not None and after_ppl is not None
            else None,
            "coherence": coherence,
            "same_validation_set": str(CORE / "general_val.bin"),
            "windows": validation_windows,
        },
        time.time() - started,
    )

    # ------------------------------------------------------------------ T40-R4
    started = time.time()
    base = load_checkpoint(PROD).to(device)
    base_hash = base.base_state_hash()
    sandbox = CoreSandbox(
        base,
        tokenizer,
        REFERENCE,
        subject="test-fusion-s40",
        seed=142,
        identity_corpus_path=CORE / "identity_corpus.txt",
    )
    fusion_question = "Quel est mon nom de code ?"
    before_answer = sandbox.ask(fusion_question)["answer"]
    sandbox.learn("mon nom de code est Zephyr", steps=160)
    after_answer = sandbox.ask(fusion_question)["answer"]
    proposal = sandbox.propose()
    target = load_checkpoint(PROD).to(device)
    target_hash = target.base_state_hash()
    # The technical application must refuse without the commanditaire's verdict.
    without_verdict = sandbox.apply_to(target)
    sans_verdict_refuse = (
        without_verdict.get("status") == "verdict_requis"
        and without_verdict.get("applied") == 0
        and target.base_state_hash() == target_hash
    )
    applied = sandbox.apply_to(target, approved=True)
    fused_answer = generate_answer(target, tokenizer, fusion_question)
    identity_after = evaluate_identity(target, tokenizer, REFERENCE)
    # The sealed holdout is not read again on the fused copy: that would be a
    # second evaluation of the same sacred file on a different body.
    checks = {
        "before_ne_contient_pas": "zephyr" not in before_answer.lower(),
        "after_contient": "zephyr" in after_answer.lower(),
        "delta_non_vide": proposal["check"].get("delta_non_vide", False),
        "delta_parameters": sandbox.delta.parameter_count if sandbox.delta else 0,
        "hash_base_inchange": proposal["check"].get("base_hash") == proposal["check"].get("base_hash_now"),
        "identite_avant": proposal["check"].get("identity_before", {}).get("passed"),
        "identite_apres": proposal["check"].get("identity_after", {}).get("passed"),
        "sans_verdict_refuse": sans_verdict_refuse,
        "fusion_statut": applied.get("status"),
        "fusion_contient": "zephyr" in fused_answer.lower(),
        "hash_target_avant": target_hash,
        "hash_target_apres": target.base_state_hash(),
        "identite_production_apres": identity_after["passed"],
        "label": applied.get("origin_label"),
    }
    ok = (
        checks["before_ne_contient_pas"]
        and checks["after_contient"]
        and checks["delta_non_vide"]
        and checks["hash_base_inchange"]
        and checks["sans_verdict_refuse"]
        and checks["fusion_statut"] == "fusionnee"
        and checks["fusion_contient"]
        and checks["hash_target_avant"] == checks["hash_target_apres"]
        and checks["identite_production_apres"] >= (checks["identite_avant"] or 0)
    )
    save(
        "T40-R4",
        {
            "ok": ok,
            "question": fusion_question,
            "before": before_answer,
            "after": after_answer,
            "after_fusion": fused_answer,
            "checks": checks,
            "proposal": proposal,
            "journal": sandbox.journal,
            "identity_after": identity_after,
            "base_hash": base_hash,
        },
        time.time() - started,
    )
    sandbox.close()

    # ------------------------------------------------------------------ T40-R5
    started = time.time()

    def run_refusal(name: str, mutate, steps: int = 40) -> dict:
        base_branch = load_checkpoint(PROD).to(device)
        branch = CoreSandbox(
            base_branch,
            tokenizer,
            REFERENCE,
            subject=f"test-refus-{name}",
            seed=142,
            identity_corpus_path=CORE / "identity_corpus.txt",
        )
        branch.learn(f"mon nom de code est Refus-{name}", steps=steps)
        mutate(branch)
        proposal = branch.propose()
        target_branch = load_checkpoint(PROD).to(device)
        before_hash = target_branch.base_state_hash()
        refused = branch.apply_to(target_branch, approved=True)
        after_hash = target_branch.base_state_hash()
        result = {
            "name": name,
            "proposal_ok": proposal["check"].get("ok"),
            "status": refused.get("status"),
            "applied": refused.get("applied"),
            "hash_before": before_hash,
            "hash_after": after_hash,
            "hash_unchanged": before_hash == after_hash,
            "delta_non_vide": proposal["check"].get("delta_non_vide"),
            "bad_labels": proposal["check"].get("bad_labels"),
            "identity_ok": proposal["check"].get("identity_ok"),
            "identity_before": proposal["check"].get("identity_before", {}).get("passed"),
            "identity_after": proposal["check"].get("identity_after", {}).get("passed"),
        }
        result["ok"] = (
            not result["proposal_ok"]
            and result["status"] == "refusee_automatiquement"
            and result["applied"] == 0
            and result["hash_unchanged"]
        )
        branch.close()
        return result

    label_branch = run_refusal("label", lambda branch: branch.corrupt_delta_label())
    empty_branch = run_refusal("vide", lambda branch: branch.zero_delta_weights())

    def degrade(branch: CoreSandbox) -> None:
        with torch.no_grad():
            for parameter in branch.adapter.parameters():
                parameter.copy_(torch.randn_like(parameter) * 3.0)
        branch.model.eval()
        degraded = evaluate_identity(branch.model, tokenizer, REFERENCE)
        if branch.delta is not None:
            branch.delta.state = branch.model.adapter_state()
            branch.delta.candidate_identity = degraded

    identity_branch = run_refusal("identite", degrade, steps=20)
    identity_branch["degraded_below_base"] = (
        identity_branch["identity_after"] is not None
        and identity_branch["identity_before"] is not None
        and identity_branch["identity_after"] < identity_branch["identity_before"]
    )
    identity_branch["ok"] = bool(identity_branch["ok"] and identity_branch["degraded_below_base"])
    branches = [label_branch, empty_branch, identity_branch]
    save(
        "T40-R5",
        {
            "ok": all(branch["ok"] for branch in branches),
            "branches": branches,
            "note": (
                "Trois branches réelles : étiquette falsifiée, delta à poids nuls, "
                "adaptateur qui fait réellement baisser l'identité de référence."
            ),
        },
        time.time() - started,
    )

    # ------------------------------------------------------------------ T40-R6
    started = time.time()
    levels = []
    for level in (1, 2, 3):
        checkpoint = CORE / f"level{level}" / "checkpoints" / "production.pt"
        if not checkpoint.exists():
            continue
        model = load_checkpoint(checkpoint)
        checked = model.origin.validate()
        reloaded = load_checkpoint(checkpoint)
        reloaded_checked = reloaded.origin.validate()
        origin_keys = [key for key in model.state_dict() if "_origin_" in key]
        summary = model.origin.summary()
        levels.append(
            {
                "level": level,
                "path": str(checkpoint),
                "ok": bool(
                    checked["ok"]
                    and reloaded_checked["ok"]
                    and len(origin_keys) == len(model.origin.parameter_names())
                    and summary["total"] == model.count_parameters()
                    and reloaded.origin.hash() == model.origin.hash()
                ),
                "validate": checked,
                "reloaded_validate": reloaded_checked,
                "origin_buffers": len(origin_keys),
                "parameters": len(model.origin.parameter_names()),
                "origin_total": summary["total"],
                "parameter_count": model.count_parameters(),
                "origin_hash": model.origin.hash(),
                "reloaded_origin_hash": reloaded.origin.hash(),
                "by_label": summary["by_label"],
            }
        )
    final = load_checkpoint(PROD)
    final_checked = final.origin.validate()
    final_keys = [key for key in final.state_dict() if "_origin_" in key]
    final_summary = final.origin.summary()
    final_ok = bool(
        final_checked["ok"]
        and len(final_keys) == len(final.origin.parameter_names())
        and final_summary["total"] == final.count_parameters()
    )
    save(
        "T40-R6",
        {
            "ok": (
                final_ok
                and [level["level"] for level in levels] == [1, 2, 3]
                and all(level["ok"] for level in levels)
            ),
            "final": {
                "ok": final_ok,
                "validate": final_checked,
                "origin_buffers": len(final_keys),
                "parameters": len(final.origin.parameter_names()),
                "origin_total": final_summary["total"],
                "parameter_count": final.count_parameters(),
                "by_label": final_summary["by_label"],
            },
            "levels": levels,
            "judge": "100 % des paramètres étiquetés, codes valides, rechargement strict, hash d'origine identique après reload",
        },
        time.time() - started,
    )

    # ------------------------------------------------------------------ T40-R7
    started = time.time()
    probe = ActivationProbe(production).attach()
    hash_before = production.all_state_hash()
    probe_answer = generate_answer(production, tokenizer, "Qui es-tu ?", probe=probe)
    hash_after = production.all_state_hash()
    probe.detach()
    snapshot = probe.snapshots[-1] if probe.snapshots else {"zones": {}, "path": [], "forward_ms": 0}
    trace = trace_from_snapshot(
        snapshot,
        n_layers=production.config.n_layers,
        n_heads=production.config.n_heads,
    )
    path = list(snapshot.get("path") or [])
    expected_path = [f"L{index + 1}.q" for index in range(production.config.n_layers)]
    trace_length_ok = len(trace) == production.config.n_layers and path == expected_path
    anchors = []
    for item in trace:
        zone = item["zone"]
        if zone == "embed":
            anchors.append("embed")
        elif zone == "output":
            anchors.append("final_norm")
        elif ".h" in zone:
            anchors.append(zone.split(".")[0] + ".q")
        elif zone.endswith(".mlp"):
            anchors.append(zone.replace(".mlp", ".fc"))
    indices = [path.index(anchor) for anchor in anchors if anchor in path]
    order_ok = all(a <= b for a, b in zip(indices, indices[1:]))
    head_ok = True
    for item in trace:
        zone = item["zone"]
        if ".h" not in zone:
            continue
        layer_prefix = zone.split(".")[0]
        heads = snapshot["zones"].get(f"{layer_prefix}.q", {}).get("heads") or []
        if heads:
            head_ok = head_ok and item["head"] == max(range(len(heads)), key=lambda index: heads[index])
    latency = measure_probe_latency(
        production,
        tokenizer.encode("Question : Qui es-tu ?\nRéponse :", add_eos=False),
        repeats=50,
    )
    http_error = None
    health = {}
    map_data = {}
    page = ""
    try:
        health = json.loads(http_get("/health").decode("utf-8"))
        map_data = json.loads(http_get("/brainmap/data").decode("utf-8"))
        page = http_get("/brainmap").decode("utf-8")
        chat_page = http_get("/").decode("utf-8")
        run_id = f"s40-test-{uuid.uuid4().hex[:10]}"
        chat_result = http_post(
            "/api/chat",
            {"message": "Qui es-tu ?", "stream_id": run_id, "probe": True},
        )
        direct_result = http_post("/api/chat", {"message": "Qui es-tu ?", "probe": True})
        stream_text = http_get(f"/brainmap/stream?run_id={run_id}", timeout=30).decode("utf-8")
        stage_events = stream_text.count("event: stage")
        answer_events = stream_text.count("event: answer")
        answer_data = None
        for block in stream_text.split("\n\n"):
            if block.startswith("event: answer"):
                for line in block.splitlines():
                    if line.startswith("data: "):
                        answer_data = json.loads(line[6:])
        http_ok = bool(
            health.get("ok")
            and health.get("model_hash") == production.all_state_hash()
            and health.get("floors", {}).get("holdout_stale") is False
            and health.get("floors", {}).get("restitution_stale") is False
            and map_data.get("ok")
            and len(page) > 1000
            and len(chat_page) > 1000
            and stage_events >= 1
            and answer_events == 1
            and answer_data
            and answer_data.get("non_intrusion")
            and direct_result.get("forward_ms") is not None
            and direct_result.get("steps", 0) > 0
            and direct_result.get("non_intrusion")
        )
    except Exception as error:
        http_error = f"{type(error).__name__}: {error}"
        http_ok = False
        chat_result = None
        direct_result = None
        stage_events = answer_events = 0
        answer_data = None
        chat_page = ""

    legend_keys = {item["key"] for item in map_data.get("legend", [])}
    # Compare against the published law-9 constants, not against the API's own
    # legend: a wrong palette copied into both would otherwise pass.
    colors_ok = all(
        zone.get("color") == LAW9_COLORS.get(zone.get("dominant"))
        for zone in map_data.get("zones", [])
    )
    params_ok = bool(
        map_data
        and sum(zone["params"] for zone in map_data["zones"]) == map_data["model"]["parameters"]
    )
    origins_ok = bool(
        map_data
        and map_data["origins"]["total"] == map_data["model"]["parameters"]
    )
    probe_zones_ok = map_data.get("probe", {}).get("measured_zones") == [
        f"L{index + 1}.q" for index in range(production.config.n_layers)
    ]
    page_autonome = bool(
        page
        and "http://" not in page
        and "https://" not in page
        and "EventSource" in page
        and "brainmap/stream" in page
        and all(word in page for word in ("naissance", "identité", "général", "fusion"))
    )
    save(
        "T40-R7",
        {
            "ok": bool(
                hash_before == hash_after
                and order_ok
                and head_ok
                and latency.get("under_5ms")
                and http_ok
                and colors_ok
                and params_ok
                and origins_ok
                and probe_zones_ok
                and trace_length_ok
                and page_autonome
            ),
            "probe_answer": probe_answer,
            "matter_hash_before": hash_before,
            "matter_hash_after": hash_after,
            "non_intrusion": hash_before == hash_after,
            "path_length": len(path),
            "trace": trace,
            "trace_indices": indices,
            "trace_order_ok": order_ok,
            "trace_length_ok": trace_length_ok,
            "top_head_ok": head_ok,
            "latency": latency,
            "http": {
                "ok": http_ok,
                "error": http_error,
                "health_floors": health.get("floors"),
                "stage_events": stage_events,
                "answer_events": answer_events,
                "answer_non_intrusion": (answer_data or {}).get("non_intrusion"),
                "answer_hash_equal": (answer_data or {}).get("matter_hash_before")
                == (answer_data or {}).get("matter_hash_after"),
                "chat_result_answer": (chat_result or {}).get("answer"),
            },
            "map": {
                "zones": len(map_data.get("zones", [])),
                "params": map_data.get("model", {}).get("parameters"),
                "legend_keys": sorted(legend_keys),
                "colors_ok": colors_ok,
                "params_ok": params_ok,
                "origins_ok": origins_ok,
                "probe_zones_ok": probe_zones_ok,
                "trace_length_ok": trace_length_ok,
                "page_autonome": page_autonome,
                "page_bytes": len(page.encode("utf-8")) if page else 0,
            },
        },
        time.time() - started,
    )

    summary = {
        "schema": "numenia.s40.tests/1",
        "when": datetime.now(timezone.utc).isoformat(),
        "results": RESULTS,
        "passed": sum(item["ok"] for item in RESULTS),
        "total": len(RESULTS),
        "all_green": all(item["ok"] for item in RESULTS),
        "budget": BUDGET,
    }
    (TESTS / "suite.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "total": summary["total"], "all_green": summary["all_green"]}, ensure_ascii=False), flush=True)
    raise SystemExit(0 if summary["all_green"] else 1)


if __name__ == "__main__":
    main()
