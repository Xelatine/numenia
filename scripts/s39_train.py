#!/usr/bin/env python3
"""Train Numenia S39 locally: identity first, then general.

No network, no external weights, no system prompt.  The identity stage starts
from random initialisation; the general stage loads that checkpoint and replays
identity QA at a fixed fraction.  Each stage records its own budget and
checkpoint hash.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.config import ModelConfig, TrainConfig, detect_machine, save_json, set_seed  # noqa: E402
from mycelia.core.data import IdentityQADataset, TokenDataset  # noqa: E402
from mycelia.core.eval import coherence_report, evaluate_identity, evaluate_loss  # noqa: E402
from mycelia.core.model import UnifiedNumenia, load_checkpoint, save_checkpoint  # noqa: E402
from mycelia.core.tokenizer import CoreTokenizer  # noqa: E402
from mycelia.core.train import train_general, train_identity  # noqa: E402

OUT = ROOT / "data" / "lab" / "s39" / "core"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["identity", "general", "all"], default="all")
    parser.add_argument("--identity-steps", type=int, default=900)
    parser.add_argument("--general-epochs", type=float, default=2.0)
    parser.add_argument("--general-max-steps", type=int, default=1200)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    set_seed(args.seed)
    tokenizer = CoreTokenizer(OUT / "tokenizer.json")
    identity_path = OUT / "identity_corpus.txt"
    identity_eval = OUT / "identity_eval.json"
    checkpoint_dir = OUT / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    machine = detect_machine()
    config = TrainConfig(
        seed=args.seed,
        batch_size=4 if args.smoke else args.batch_size,
        grad_accum=1 if args.smoke else args.grad_accum,
        lr=args.lr,
        max_steps=args.identity_steps,
        identity_replay=0.12,
        output_dir=str(checkpoint_dir),
    )
    model_config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        context=64 if args.smoke else 256,
        d_model=64 if args.smoke else 384,
        n_layers=2 if args.smoke else 8,
        n_heads=4 if args.smoke else 6,
        d_ff=256 if args.smoke else 1536,
    )
    identity_steps = 20 if args.smoke else args.identity_steps
    timing: dict[str, float] = {}

    identity_ckpt = checkpoint_dir / "identity.pt"
    general_ckpt = checkpoint_dir / "general.pt"
    if args.stage in ("identity", "all"):
        model = UnifiedNumenia(model_config)
        save_json(
            OUT / "architecture.json",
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
        result = train_identity(model, config, tokenizer, identity_path, identity_ckpt, steps=identity_steps)
        timing["identity_seconds"] = round(time.time() - started, 3)
        timing["identity_wall_seconds"] = timing["identity_seconds"]
        timing["identity_training_seconds"] = result["seconds"]
        identity_metrics = evaluate_identity(model, tokenizer, identity_eval)
        save_json(OUT / "identity_eval_identity.json", identity_metrics)
        val = TokenDataset(OUT / "general_val.bin", model_config.context, seed=args.seed)
        general_eval = evaluate_loss(model, val, windows=8 if args.smoke else 32)
        save_json(
            OUT / "identity_stage_metrics.json",
            {"training": result, "identity": identity_metrics, "general_validation": general_eval, "timing": timing},
        )
        print(json.dumps({"stage": "identity", "identity": identity_metrics["passed"], "floor": identity_metrics["floor"], "val_ppl": general_eval["perplexity"]}, ensure_ascii=False), flush=True)

    if args.stage in ("general", "all"):
        if not identity_ckpt.exists():
            raise SystemExit(f"identity checkpoint absent: {identity_ckpt}")
        model = load_checkpoint(identity_ckpt)
        model.to("cuda" if __import__("torch").cuda.is_available() else "cpu")
        train_tokens = len(TokenDataset(OUT / "general_train.bin", model_config.context))
        tokens_per_step = config.batch_size * config.grad_accum * model_config.context
        steps_per_epoch = max(1, train_tokens // tokens_per_step)
        steps = min(args.general_max_steps, max(1, int(steps_per_epoch * args.general_epochs)))
        if args.smoke:
            steps = 20
        started = time.time()
        result = train_general(
            model,
            config,
            tokenizer,
            OUT / "general_train.bin",
            OUT / "general_val.bin",
            identity_path,
            general_ckpt,
            steps=steps,
            epoch_steps=None if args.smoke else steps_per_epoch,
            identity_eval_path=identity_eval,
        )
        timing["general_seconds"] = round(time.time() - started, 3)
        timing["general_wall_seconds"] = timing["general_seconds"]
        timing["general_training_seconds"] = result["seconds"]
        identity_metrics = evaluate_identity(model, tokenizer, identity_eval)
        save_json(OUT / "identity_eval_general.json", identity_metrics)
        val = TokenDataset(OUT / "general_val.bin", model_config.context, seed=args.seed)
        coherence = coherence_report(model, tokenizer, val)
        save_json(OUT / "coherence_general.json", coherence)
        save_json(
            OUT / "general_stage_metrics.json",
            {
                "training": result,
                "identity": identity_metrics,
                "coherence": coherence,
                "steps_per_epoch": steps_per_epoch,
                "epochs_requested": args.general_epochs,
                "timing": timing,
            },
        )
        save_checkpoint(model, checkpoint_dir / "production.pt", {"stage": "production", "source": str(general_ckpt)})
        print(json.dumps({"stage": "general", "steps": steps, "identity": identity_metrics["passed"], "floor": identity_metrics["floor"], "val_ppl": coherence["validation"]["perplexity"]}, ensure_ascii=False), flush=True)
    # A general-only rerun must not erase the identity stage timing.  The
    # summary distinguishes training time from wall time around evaluation.
    identity_summary = OUT / "identity_stage_metrics.json"
    previous = json.loads(identity_summary.read_text(encoding="utf-8")) if identity_summary.exists() else {}
    merged_timing = dict(previous.get("timing", {}))
    merged_timing.update(timing)
    if "identity_seconds" in merged_timing and "general_seconds" in merged_timing:
        merged_timing.setdefault("general_training_seconds", timing.get("general_training_seconds"))
        if merged_timing.get("general_training_seconds") is not None:
            merged_timing["total_training_seconds"] = round(
                merged_timing.get("identity_training_seconds", 0.0)
                + merged_timing["general_training_seconds"], 3
            )
            merged_timing["total_wall_seconds"] = round(
                merged_timing.get("identity_wall_seconds", 0.0)
                + merged_timing.get("general_wall_seconds", 0.0), 3
            )
    save_json(OUT / "training_complete.json", {"machine": machine.to_dict(), "timing": merged_timing, "args": vars(args)})


if __name__ == "__main__":
    main()
