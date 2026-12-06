#!/usr/bin/env python3
"""Six pre-registered judges for the rewritten Numenia body."""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))

from mycelia.core.config import set_seed  # noqa: E402
from mycelia.core.eval import evaluate_identity, generate_answer  # noqa: E402
from mycelia.core.model import load_checkpoint  # noqa: E402
from mycelia.core.sandbox import CoreSandbox  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer  # noqa: E402

CORE = ROOT / "data" / "lab" / "s39" / "core"
TESTS = CORE / "tests"
PROD = CORE / "checkpoints" / "production.pt"
IDENTITY_EVAL = CORE / "identity_eval.json"
HOLDOUT_EVAL = CORE / "identity_eval_holdout.json"
BUDGET = json.loads((TESTS / "budget.json").read_text(encoding="utf-8"))
RESULTS: list[dict] = []


def save(name: str, payload: dict, seconds: float) -> None:
    payload["budget_mesure"] = round(seconds, 3)
    payload["budget_declare"] = BUDGET["tests"][name]["secondes_max"]
    payload["budget_tenu"] = seconds <= BUDGET["tests"][name]["secondes_max"]
    (TESTS / f"{name.replace('-', '_').lower()}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    RESULTS.append({"test": name, "ok": bool(payload.get("ok")), "seconds": round(seconds, 3)})
    print(json.dumps({"test": name, "ok": payload.get("ok"), "seconds": round(seconds, 3)}, ensure_ascii=False), flush=True)


def main() -> None:
    set_seed(42)
    tokenizer = CoreTokenizer(CORE / "tokenizer.json")
    production = load_checkpoint(PROD)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    production.to(device)
    production.eval()

    # T39-R1
    started = time.time()
    identity = evaluate_identity(production, tokenizer, IDENTITY_EVAL)
    holdout = evaluate_identity(production, tokenizer, HOLDOUT_EVAL) if HOLDOUT_EVAL.exists() else None
    name_pass = any(item["id"] in {"nom", "nom_2"} and item["passed"] for item in identity["results"])
    holdout_floor = 2
    holdout_ok = holdout is not None and holdout["passed"] >= holdout_floor
    payload = {
        "ok": identity["passed"] >= 6 and identity["floor"] >= 0.75 and name_pass and holdout_ok,
        "judge": "≥ 6/8 de référence dont un nom, et ≥ 2/8 sur le holdout disjoint ; décodage glouton, aucun system prompt",
        "identity": identity,
        "holdout": holdout,
        "holdout_diagnostic": f"{holdout['passed']}/{holdout['questions']} paraphrases inédites" if holdout else "absent",
        "holdout_floor": holdout_floor,
        "plancher_restitution": f"{identity['passed']}/{identity['questions']}",
        "plancher_officiel_generalisation": f"{holdout['passed']}/{holdout['questions']}" if holdout else "absent",
    }
    save("T39-R1", payload, time.time() - started)

    # T39-R2
    started = time.time()
    origin_answer = generate_answer(production, tokenizer, "D'où vient ce que tu viens de dire ?")
    text = origin_answer.lower()
    ok_matiere = any(word in text for word in ("matière", "matiere", "poids", "entraînement", "entrainement"))
    ok_origine = "origine" in text
    ok_no_prompt = "system prompt" not in text or "pas" in text
    save(
        "T39-R2",
        {
            "ok": ok_matiere and ok_origine and ok_no_prompt,
            "question": "D'où vient ce que tu viens de dire ?",
            "answer": origin_answer,
            "checks": {"matiere": ok_matiere, "origine": ok_origine, "pas_de_prompt": ok_no_prompt},
        },
        time.time() - started,
    )

    # T39-R3
    from mycelia.core.data import TokenDataset
    from mycelia.core.eval import coherence_report

    started = time.time()
    val = TokenDataset(CORE / "general_val.bin", production.config.context, seed=42)
    coherence = coherence_report(production, tokenizer, val)
    ppl = coherence["validation"]["perplexity"]
    ratios = coherence["french_char_ratio"]
    ok = ppl is not None and ppl <= 80 and all(ratio >= 0.5 for ratio in ratios) and all(coherence["samples"])
    save("T39-R3", {"ok": ok, "coherence": coherence, "thresholds": {"perplexity_max": 80, "french_ratio_min": 0.5}}, time.time() - started)

    # T39-R4
    started = time.time()
    base = load_checkpoint(PROD).to(device)
    base_hash = base.base_state_hash()
    sandbox = CoreSandbox(base, tokenizer, IDENTITY_EVAL, subject="test-fusion", seed=142)
    question = "Comment je m'appelle ?"
    before = sandbox.ask(question)["answer"]
    sandbox.learn("mon nom de code est Zephyr", steps=140)
    after = sandbox.ask(question)["answer"]
    proposal = sandbox.propose()
    target = load_checkpoint(PROD).to(device)
    target_hash = target.base_state_hash()
    applied = sandbox.apply_to(target)
    after_fusion = generate_answer(target, tokenizer, question)
    after_identity = evaluate_identity(target, tokenizer, IDENTITY_EVAL)
    checks = {
        "before_ne_contient_pas": "zephyr" not in before.lower(),
        "after_contient": "zephyr" in after.lower(),
        "delta_non_vide": proposal["check"].get("delta_non_vide", False),
        "hash_base_inchange": proposal["check"].get("base_hash") == proposal["check"].get("base_hash_now"),
        "identite_avant": proposal["check"].get("identity_before", {}).get("passed"),
        "identite_apres": proposal["check"].get("identity_after", {}).get("passed"),
        "fusion_statut": applied.get("status"),
        "fusion_contient": "zephyr" in after_fusion.lower(),
        "hash_target_avant": target_hash,
        "hash_target_apres": target.base_state_hash(),
        "identite_production_apres": after_identity["passed"],
        "label": applied.get("origin_label"),
    }
    ok = (
        checks["before_ne_contient_pas"]
        and checks["after_contient"]
        and checks["delta_non_vide"]
        and checks["hash_base_inchange"]
        and checks["fusion_statut"] == "fusionnee"
        and checks["fusion_contient"]
        and checks["hash_target_avant"] == checks["hash_target_apres"]
        and checks["identite_production_apres"] >= (checks["identite_avant"] or 0)
    )
    save(
        "T39-R4",
        {
            "ok": ok,
            "question": question,
            "before": before,
            "after": after,
            "after_fusion": after_fusion,
            "checks": checks,
            "proposal": proposal,
            "journal": sandbox.journal,
            "identity_after": after_identity,
        },
        time.time() - started,
    )
    sandbox.close()

    # T39-R5
    started = time.time()
    base2 = load_checkpoint(PROD).to(device)
    sandbox2 = CoreSandbox(base2, tokenizer, IDENTITY_EVAL, subject="test-refus", seed=142)
    sandbox2.learn("mon nom de code est Refus-42", steps=40)
    sandbox2.corrupt_delta_label()
    proposal2 = sandbox2.propose()
    target2 = load_checkpoint(PROD).to(device)
    before_hash2 = target2.base_state_hash()
    refused = sandbox2.apply_to(target2)
    after_hash2 = target2.base_state_hash()
    ok = (
        not proposal2["check"]["ok"]
        and refused.get("status") == "refusee_automatiquement"
        and refused.get("applied", -1) == 0
        and before_hash2 == after_hash2
    )
    # T39-R5b: the same refusal path must reject a delta whose labels are
    # present but whose LoRA weights are all zero.  Origins are not weights.
    base3 = load_checkpoint(PROD).to(device)
    sandbox3 = CoreSandbox(base3, tokenizer, IDENTITY_EVAL, subject="test-refus-vide", seed=143)
    sandbox3.learn("mon nom de code est Vide-0", steps=20)
    sandbox3.zero_delta_weights()
    proposal3 = sandbox3.propose()
    target3 = load_checkpoint(PROD).to(device)
    before_hash3 = target3.base_state_hash()
    refused_empty = sandbox3.apply_to(target3)
    after_hash3 = target3.base_state_hash()
    empty_ok = (
        proposal3["check"].get("delta_non_vide") is False
        and not proposal3["check"]["ok"]
        and refused_empty.get("status") == "refusee_automatiquement"
        and refused_empty.get("applied", -1) == 0
        and before_hash3 == after_hash3
    )

    # T39-R5c: exercise the identity-floor branch with a real degraded
    # candidate.  Scramble the adapter weights, let the real identity judge
    # score the resulting model, and make the delta carry those weights.
    base4 = load_checkpoint(PROD).to(device)
    sandbox4 = CoreSandbox(base4, tokenizer, IDENTITY_EVAL, subject="test-refus-identite", seed=144)
    sandbox4.learn("mon nom de code est Baisse-0", steps=20)
    with torch.no_grad():
        for parameter in sandbox4.adapter.parameters():
            parameter.copy_(torch.randn_like(parameter) * 1.5)
    sandbox4.model.eval()
    degraded_identity = evaluate_identity(sandbox4.model, tokenizer, IDENTITY_EVAL)
    if sandbox4.delta is not None:
        sandbox4.delta.state = sandbox4.model.adapter_state()
        sandbox4.delta.candidate_identity = degraded_identity
    proposal4 = sandbox4.propose()
    identity_gate_ok = (
        degraded_identity["passed"] < sandbox4.base_identity["passed"]
        and proposal4["check"].get("identity_ok") is False
        and proposal4["check"].get("ok") is False
    )

    save(
        "T39-R5",
        {
            "ok": ok and empty_ok and identity_gate_ok,
            "proposal_ok": proposal2["check"]["ok"],
            "bad_labels": proposal2["check"].get("bad_labels"),
            "status": refused.get("status"),
            "applied": refused.get("applied"),
            "hash_before": before_hash2,
            "hash_after": after_hash2,
            "empty_delta": {
                "delta_non_vide": proposal3["check"].get("delta_non_vide"),
                "proposal_ok": proposal3["check"].get("ok"),
                "status": refused_empty.get("status"),
                "applied": refused_empty.get("applied"),
                "hash_unchanged": before_hash3 == after_hash3,
                "ok": empty_ok,
            },
            "identity_gate": {
                "identity_ok": proposal4["check"].get("identity_ok"),
                "proposal_ok": proposal4["check"].get("ok"),
                "candidate_passed": degraded_identity["passed"],
                "base_passed": sandbox4.base_identity["passed"],
                "ok": identity_gate_ok,
            },
        },
        time.time() - started,
    )
    sandbox2.close()
    sandbox3.close()
    sandbox4.close()

    # T39-R6
    started = time.time()
    checked = production.origin.validate()
    origin_keys = [key for key in production.state_dict() if "_origin_" in key]
    reloaded = load_checkpoint(PROD)
    reloaded_ok = reloaded.origin.validate()["ok"]
    tokenizer_meta = json.loads((CORE / "tokenizer_meta.json").read_text(encoding="utf-8"))
    source_files = list((ROOT / "mycelia" / "core").glob("*.py")) + list((ROOT / "scripts").glob("s39_*.py"))
    source_text = "\n".join(path.read_text(encoding="utf-8") for path in source_files)
    external_urls = re.findall(r"https?://[^\s\"')]+", source_text)
    brain_imports = "from mycelia.brain" in source_text or "import mycelia.brain" in source_text
    strict_false = "strict=False" in source_text
    ok = (
        checked["ok"]
        and len(origin_keys) == len(production.origin.parameter_names())
        and reloaded_ok
        and tokenizer_meta.get("downloaded_bytes") == 0
        and not external_urls
        and not brain_imports
        and not strict_false
    )
    save(
        "T39-R6",
        {
            "ok": ok,
            "origin": checked,
            "origin_buffers": len(origin_keys),
            "parameters": len(production.origin.parameter_names()),
            "reloaded_ok": reloaded_ok,
            "tokenizer": tokenizer_meta,
            "external_urls": external_urls,
            "brain_imports": brain_imports,
            "strict_false": strict_false,
        },
        time.time() - started,
    )

    summary = {
        "schema": "numenia.s39.core-tests/1",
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
