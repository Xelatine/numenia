#!/usr/bin/env python3
"""Train one S40 level: identity first, then the complete general corpus.

    .venv/Scripts/python.exe scripts/s40_train.py --level 1
    .venv/Scripts/python.exe scripts/s40_train.py --level 2
    .venv/Scripts/python.exe scripts/s40_train.py --level 3

Each level starts from random initialisation, learns the 4,739-pair identity
corpus, then the full 22.5M-token general stream with 15 % identity replay.
Every epoch is logged separately. Law 9 is validated and reloaded strictly
after each stage. Nothing is downloaded.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.config import (  # noqa: E402
    ModelConfig,
    TrainConfig,
    configure_runtime,
    detect_machine,
    save_json,
    set_seed,
)
from mycelia.core.data import TokenDataset  # noqa: E402
from mycelia.core.eval import coherence_report, evaluate_identity  # noqa: E402
from mycelia.core.model import UnifiedNumenia, load_checkpoint, save_checkpoint  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer  # noqa: E402
from mycelia.core.train import relabel_after_general, train_general, train_identity  # noqa: E402

CORE = ROOT / "data" / "lab" / "s40" / "core"
IDENTITY = CORE / "identity_corpus.txt"
REFERENCE = CORE / "identity_eval.json"
DEV = CORE / "identity_eval_dev_s40.json"
TRAIN = CORE / "general_train.bin"
VAL = CORE / "general_val.bin"

LEVELS: dict[int, dict] = {
    1: {"n_layers": 8, "d_model": 384, "n_heads": 6, "d_ff": 1536, "batch_size": 16, "grad_accum": 4},
    2: {"n_layers": 10, "d_model": 512, "n_heads": 8, "d_ff": 2048, "batch_size": 8, "grad_accum": 8},
    3: {"n_layers": 12, "d_model": 512, "n_heads": 8, "d_ff": 2048, "batch_size": 8, "grad_accum": 8},
}


def law9_report(model: UnifiedNumenia, checkpoint: Path) -> dict:
    checked = model.origin.validate()
    try:
        reloaded = load_checkpoint(checkpoint)
        reloaded_ok = reloaded.origin.validate()
        reloaded_summary = reloaded.origin.summary()
        error = None
    except Exception as exc:  # a failed strict reload is a failure, not a detail
        reloaded_ok = False
        reloaded_summary = None
        error = f"{type(exc).__name__}: {exc}"
    return {
        "validate": checked,
        "origin_buffers": len([key for key in model.state_dict() if "_origin_" in key]),
        "parameters": len(model.origin.parameter_names()),
        "reloaded_ok": reloaded_ok,
        "reloaded_summary": reloaded_summary,
        "reload_error": error,
        "ok": bool(checked["ok"] and reloaded_ok),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", type=int, choices=sorted(LEVELS), required=True)
    parser.add_argument("--stage", choices=["all", "identity", "general"], default="all")
    parser.add_argument("--identity-steps", type=int, default=1600)
    parser.add_argument("--general-epochs", type=float, default=2.0)
    parser.add_argument("--general-max-steps", type=int, default=3200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    configure_runtime()
    set_seed(args.seed)
    level = int(args.level)
    arch = LEVELS[level]
    out = CORE / f"level{level}"
    checkpoints = out / "checkpoints"
    checkpoints.mkdir(parents=True, exist_ok=True)
    if args.smoke:
        arch = {**arch, "n_layers": 2, "d_model": 64, "n_heads": 4, "d_ff": 256}
        args.identity_steps = 20
        args.general_epochs = 0.05
        args.general_max_steps = 20
        out = CORE / f"level{level}_smoke"
        checkpoints = out / "checkpoints"
        checkpoints.mkdir(parents=True, exist_ok=True)

    tokenizer = CoreTokenizer(CORE / "tokenizer.json")
    machine = detect_machine()
    model_config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        context=256,
        d_model=int(arch["d_model"]),
        n_layers=int(arch["n_layers"]),
        n_heads=int(arch["n_heads"]),
        d_ff=int(arch["d_ff"]),
        dropout=0.05,
        tie_weights=True,
        lora_rank=8,
    )
    train_config = TrainConfig(
        seed=args.seed,
        batch_size=int(arch["batch_size"]),
        grad_accum=int(arch["grad_accum"]),
        seq_len=256,
        lr=3e-4,
        min_lr=3e-5,
        weight_decay=0.1,
        warmup=100,
        max_steps=args.identity_steps,
        eval_interval=100,
        log_interval=20,
        grad_clip=1.0,
        identity_replay=0.15,
        device="auto",
        dtype="bf16",
        output_dir=str(checkpoints),
    )
    tokens_per_step = train_config.batch_size * train_config.grad_accum * model_config.context
    general = TokenDataset(TRAIN, model_config.context, seed=args.seed)
    steps_per_epoch = max(1, len(general) // tokens_per_step)
    general_steps = min(args.general_max_steps, max(1, int(steps_per_epoch * args.general_epochs)))

    timing: dict[str, float] = {}
    summary: dict = {
        "schema": "numenia.s40.level/1",
        "level": level,
        "smoke": bool(args.smoke),
        "model_config": model_config.to_dict(),
        "machine": machine.to_dict(),
        "train_config": train_config.to_dict(),
        "general_train_tokens": len(general),
        "steps_per_epoch": steps_per_epoch,
        "general_steps": general_steps,
        "identity_steps": args.identity_steps,
        "identity_replay": train_config.identity_replay,
        "identity_grad_accum": 1,
        "seed": args.seed,
    }

    identity_ckpt = checkpoints / "identity.pt"
    general_ckpt = checkpoints / "general.pt"
    production_ckpt = checkpoints / "production.pt"

    if args.stage in ("identity", "all"):
        model = UnifiedNumenia(model_config)
        summary["parameters"] = model.count_parameters()
        summary["layers"] = model.layer_summary()
        save_json(
            out / "architecture.json",
            {
                "model_config": model_config.to_dict(),
                "parameter_estimate": model_config.parameter_estimate(),
                "parameters": model.count_parameters(),
                "machine": machine.to_dict(),
                "layers": model.layer_summary(),
                "objective": "next-token prediction",
                "external_weights": 0,
            },
        )
        started = time.time()
        # L'identité n'a pas besoin d'un batch effectif de 64 : le corpus est
        # petit et l'accumulation multipliait les époques jusqu'au sur-apprentissage.
        identity_config = replace(train_config, grad_accum=1)
        result = train_identity(
            model,
            identity_config,
            tokenizer,
            IDENTITY,
            identity_ckpt,
            steps=args.identity_steps,
            dev_path=DEV if DEV.exists() else None,
            eval_every=200,
        )
        timing["identity_wall_seconds"] = round(time.time() - started, 3)
        timing["identity_training_seconds"] = result["seconds"]
        # Sélection sur le holdout de développement : le holdout officiel reste
        # scellé. Le meilleur point évite de livrer un modèle sur-entraîné.
        best_identity_ckpt = checkpoints / "identity_best.pt"
        selected_identity_ckpt = best_identity_ckpt if best_identity_ckpt.exists() else identity_ckpt
        if selected_identity_ckpt != identity_ckpt:
            model = load_checkpoint(selected_identity_ckpt)
            model.to("cuda" if torch.cuda.is_available() else "cpu")
        reference = evaluate_identity(model, tokenizer, REFERENCE)
        dev = evaluate_identity(model, tokenizer, DEV)
        law9 = law9_report(model, selected_identity_ckpt)
        save_json(out / "identity_eval.json", reference)
        save_json(out / "dev_eval_identity.json", dev)
        save_json(
            out / "identity_stage.json",
            {"training": result, "reference": reference, "dev": dev, "law9": law9, "timing": timing},
        )
        summary.update(
            {
                "identity": {
                    "reference": f"{reference['passed']}/{reference['questions']}",
                    "reference_exact": reference["exact"],
                    "reference_f1": reference["mean_char_f1"],
                    "dev": f"{dev['passed']}/{dev['questions']}",
                    "dev_exact": dev["exact"],
                    "dev_f1": dev["mean_char_f1"],
                    "loss": result["last_loss"],
                    "tokens_seen": result["tokens_seen"],
                    "training_seconds": result["seconds"],
                },
                "identity_law9": law9,
                "checkpoint_identity": str(selected_identity_ckpt),
                "identity_dev_best": result.get("dev_best"),
                "identity_dev_epochs": result.get("dev_epochs"),
            }
        )
        print(
            json.dumps(
                {
                    "level": level,
                    "stage": "identity",
                    "params": summary["parameters"],
                    "reference": summary["identity"]["reference"],
                    "dev": summary["identity"]["dev"],
                    "law9": law9["ok"],
                    "seconds": result["seconds"],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    if args.stage in ("general", "all"):
        if args.stage == "general":
            if not identity_ckpt.exists():
                raise SystemExit(f"identity checkpoint absent: {identity_ckpt}")
            selected_identity_ckpt = (
                checkpoints / "identity_best.pt"
                if (checkpoints / "identity_best.pt").exists()
                else identity_ckpt
            )
            summary["parameters"] = load_checkpoint(selected_identity_ckpt).count_parameters()
        model = load_checkpoint(selected_identity_ckpt)
        model.to("cuda" if torch.cuda.is_available() else "cpu")
        started = time.time()
        result = train_general(
            model,
            train_config,
            tokenizer,
            TRAIN,
            VAL,
            IDENTITY,
            general_ckpt,
            steps=general_steps,
            epoch_steps=steps_per_epoch,
            identity_eval_path=REFERENCE,
        )
        timing["general_wall_seconds"] = round(time.time() - started, 3)
        timing["general_training_seconds"] = result["seconds"]
        # Law 9 keeps a measured distinction between the identity value that
        # survived general training (≤10 % relative L2) and the weights that
        # were rewritten. This is computed from the tensors, not painted on.
        identity_state = load_checkpoint(selected_identity_ckpt).state_dict()
        origin_relabel = relabel_after_general(model, identity_state, threshold=0.10)
        save_checkpoint(
            model,
            general_ckpt,
            {
                "stage": "general",
                "steps": result["steps"],
                "tokens_seen": result["tokens_seen"],
                "seconds": result["seconds"],
                "origin_relabel": origin_relabel,
            },
        )
        timing["total_training_seconds"] = round(
            timing.get("identity_training_seconds", 0.0) + timing["general_training_seconds"], 3
        )
        timing["total_wall_seconds"] = round(
            timing.get("identity_wall_seconds", 0.0) + timing["general_wall_seconds"], 3
        )
        reference = evaluate_identity(model, tokenizer, REFERENCE)
        dev = evaluate_identity(model, tokenizer, DEV)
        val = TokenDataset(VAL, model_config.context, seed=args.seed)
        coherence = coherence_report(model, tokenizer, val)
        law9 = law9_report(model, general_ckpt)
        save_json(out / "identity_eval_general.json", reference)
        save_json(out / "dev_eval_general.json", dev)
        save_json(out / "coherence_general.json", coherence)
        save_checkpoint(
            model,
            production_ckpt,
            {
                "stage": "production",
                "source": str(general_ckpt),
                "level": level,
                "reference": f"{reference['passed']}/{reference['questions']}",
                "dev": f"{dev['passed']}/{dev['questions']}",
            },
        )
        save_json(
            out / "general_stage.json",
            {
                "training": result,
                "reference": reference,
                "dev": dev,
                "coherence": coherence,
                "law9": law9,
                "origin_relabel": origin_relabel,
                "timing": timing,
            },
        )
        summary.update(
            {
                "general": {
                    "reference": f"{reference['passed']}/{reference['questions']}",
                    "reference_exact": reference["exact"],
                    "reference_f1": reference["mean_char_f1"],
                    "dev": f"{dev['passed']}/{dev['questions']}",
                    "dev_exact": dev["exact"],
                    "dev_f1": dev["mean_char_f1"],
                    "validation_loss": coherence["validation"]["loss"],
                    "validation_ppl": coherence["validation"]["perplexity"],
                    "training_seconds": result["seconds"],
                },
                "general_law9": law9,
                "origin_relabel": origin_relabel,
                "timing": timing,
                "checkpoint_general": str(general_ckpt),
                "checkpoint_production": str(production_ckpt),
                "epochs": [
                    {
                        "epoch": row.get("epoch"),
                        "step": row.get("step"),
                        "tokens_seen": row.get("tokens_seen"),
                        "seconds": row.get("seconds"),
                        "validation": row.get("validation"),
                        "identity_passed": (row.get("identity") or {}).get("passed"),
                    }
                    for row in result.get("epochs", [])
                ],
            }
        )
        print(
            json.dumps(
                {
                    "level": level,
                    "stage": "general",
                    "reference": summary["general"]["reference"],
                    "dev": summary["general"]["dev"],
                    "ppl": summary["general"]["validation_ppl"],
                    "law9": law9["ok"],
                    "seconds": result["seconds"],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    save_json(out / "level_summary.json", summary)
    save_json(CORE / f"level{level}_summary.json", summary)
    print(json.dumps({"level": level, "done": True, "summary": str(out / "level_summary.json")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
