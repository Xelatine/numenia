"""Local training loops for the unified transformer.

Order is part of the contract: identity first, then general.  General training
replays a fixed fraction of complete identity QA sequences so the identity is
not washed away by the larger corpus.  Every epoch/budget line is logged
separately in JSONL; there is no single aggregate that hides a failed epoch.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Callable

import numpy as np
import torch

from .config import TrainConfig
from .data import IdentityQADataset, MixedDataset, TokenDataset
from .model import UnifiedNumenia, save_checkpoint
from .tokenizer import CoreTokenizer


def _autocast(device: str, dtype: str):
    if device == "cuda":
        return torch.autocast(device_type="cuda", dtype=torch.bfloat16 if dtype == "bf16" else torch.float16)
    return torch.autocast(device_type="cpu", enabled=False)


def lr_at(step: int, config: TrainConfig, total_steps: int) -> float:
    if step < config.warmup:
        return config.lr * (step + 1) / max(1, config.warmup)
    progress = (step - config.warmup) / max(1, total_steps - config.warmup)
    cosine = 0.5 * (1.0 + math.cos(math.pi * min(1.0, progress)))
    return config.min_lr + (config.lr - config.min_lr) * cosine


def _to_tensor(x: np.ndarray, y: np.ndarray, device: torch.device):
    return (
        torch.tensor(x, dtype=torch.long, device=device),
        torch.tensor(y, dtype=torch.long, device=device),
    )


def train_stage(
    model: UnifiedNumenia,
    config: TrainConfig,
    *,
    stage: str,
    batch_provider: Callable[[int], tuple[np.ndarray, np.ndarray]],
    steps: int,
    output_path: str | Path,
    log_path: str | Path,
    metadata: dict | None = None,
    epoch_steps: int | None = None,
    epoch_callback: Callable[[int, UnifiedNumenia, int, int, float], dict] | None = None,
) -> dict:
    device = torch.device(config.resolve_device())
    model.to(device)
    model.train()
    optimizer = torch.optim.AdamW(
        [parameter for parameter in model.parameters() if parameter.requires_grad],
        lr=config.lr,
        betas=(0.9, 0.95),
        weight_decay=config.weight_decay,
    )
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = log_path.open("w", encoding="utf-8")
    started = time.time()
    tokens_seen = 0
    last_loss = float("nan")
    epoch_records: list[dict] = []
    try:
        for step in range(int(steps)):
            lr = lr_at(step, config, int(steps))
            for group in optimizer.param_groups:
                group["lr"] = lr
            optimizer.zero_grad(set_to_none=True)
            accum_loss = 0.0
            for _ in range(max(1, config.grad_accum)):
                x, y = batch_provider(config.batch_size)
                xb, yb = _to_tensor(x, y, device)
                with _autocast(str(device), config.dtype):
                    _, loss = model(xb, yb)
                assert loss is not None
                scaled = loss / max(1, config.grad_accum)
                scaled.backward()
                accum_loss += float(loss.detach().cpu())
                tokens_seen += int(xb.numel())
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.grad_clip)
            optimizer.step()
            last_loss = accum_loss / max(1, config.grad_accum)
            if epoch_steps and (step + 1) % int(epoch_steps) == 0:
                epoch_index = (step + 1) // int(epoch_steps)
                elapsed = time.time() - started
                if epoch_callback is not None:
                    evaluation = epoch_callback(epoch_index, model, step + 1, tokens_seen, elapsed)
                else:
                    evaluation = {}
                epoch_record = {
                    "stage": stage,
                    "epoch": epoch_index,
                    "step": step + 1,
                    "tokens_seen": tokens_seen,
                    "seconds": round(elapsed, 3),
                    **evaluation,
                }
                epoch_records.append(epoch_record)
                log.write(json.dumps({"epoch_end": epoch_record}, ensure_ascii=False) + "\n")
                log.flush()
            if step % max(1, config.log_interval) == 0 or step == int(steps) - 1:
                elapsed = time.time() - started
                record = {
                    "stage": stage,
                    "step": step,
                    "steps": int(steps),
                    "loss": round(last_loss, 6),
                    "perplexity": round(math.exp(last_loss), 4) if last_loss < 20 else None,
                    "lr": round(lr, 8),
                    "tokens_seen": tokens_seen,
                    "seconds": round(elapsed, 3),
                    "tokens_per_second": round(tokens_seen / elapsed, 1) if elapsed > 0 else 0.0,
                }
                if epoch_steps:
                    record["epoch"] = min((step // int(epoch_steps)) + 1, int(steps) // int(epoch_steps))
                log.write(json.dumps(record, ensure_ascii=False) + "\n")
                log.flush()
                print(json.dumps(record, ensure_ascii=False), flush=True)
    finally:
        log.close()
    elapsed = time.time() - started
    # The optimizer has touched every trainable parameter in this stage.  The
    # origin buffer records the stage at which the current value was learned.
    # Adapters are not part of this path; the base stage marks foundation only.
    model.origin.mark_foundation(1 if stage.startswith("identite") else 2)
    digest = save_checkpoint(
        model,
        output_path,
        {
            "stage": stage,
            "steps": int(steps),
            "tokens_seen": tokens_seen,
            "seconds": round(elapsed, 3),
            "last_loss": round(last_loss, 6),
            "config": config.to_dict(),
            "identity_replay": config.identity_replay,
            **(metadata or {}),
        },
    )
    return {
        "stage": stage,
        "steps": int(steps),
        "tokens_seen": tokens_seen,
        "seconds": round(elapsed, 3),
        "last_loss": round(last_loss, 6),
        "checkpoint": str(output_path),
        "checkpoint_sha256": digest,
        "origin": model.origin.summary(),
        "epochs": epoch_records,
    }


def relabel_after_general(
    model: UnifiedNumenia,
    identity_state: dict,
    *,
    threshold: float = 0.10,
) -> dict:
    """Mesure la dernière réécriture au-delà d'un seuil relatif.

    La loi 9 stocke un code par paramètre. Après l'entraînement général, tous
    les paramètres ont été *touchés* par l'optimiseur ; les étiqueter tous
    « général » effacerait la distinction visuelle entre ce qui a réellement
    été réécrit et ce qui est resté, à 10 % près, la valeur de l'identité. Ce
    n'est pas une table décorative : on compare les tenseurs avant/après et on
    publie le seuil, les normes et les comptes. Un paramètre dont la valeur a
    bougé de moins de 10 % en norme L2 relative garde le code identité ; au-delà,
    il reçoit le code général.
    """
    if not 0.0 <= threshold < 1.0:
        raise ValueError("threshold must be in [0, 1)")
    counts = {1: 0, 2: 0}
    changes: list[dict] = []
    for name, parameter in model.named_parameters():
        if name not in model.origin.parameter_names():
            continue
        before = identity_state.get(name)
        after = parameter.detach().cpu().float()
        if before is None:
            code = 2
            relative = None
        else:
            before = before.detach().cpu().float()
            delta = float((after - before).norm().item())
            base = float(before.norm().item())
            relative = delta / max(base, 1e-8)
            code = 1 if relative < threshold else 2
        model.origin.buffer_for(name).fill_(code)
        counts[code] += 1
        changes.append(
            {
                "parameter": name,
                "relative_l2": round(relative, 6) if relative is not None else None,
                "code": code,
            }
        )
    return {
        "threshold_relative_l2": threshold,
        "identity_parameters": counts[1],
        "general_parameters": counts[2],
        "parameters": counts[1] + counts[2],
        "largest_changes": sorted(
            changes,
            key=lambda item: item["relative_l2"] if item["relative_l2"] is not None else 1e9,
            reverse=True,
        )[:8],
        "smallest_changes": sorted(
            changes,
            key=lambda item: item["relative_l2"] if item["relative_l2"] is not None else 1e9,
        )[:8],
        "note": (
            "code 1 = valeur restée à moins de 10 % (norme L2 relative) de la valeur "
            "d'identité ; code 2 = réécrite au-delà. Ce n'est pas une couleur "
            "décorative : le calcul est refait depuis les tenseurs."
        ),
    }


def train_identity(
    model: UnifiedNumenia,
    config: TrainConfig,
    tokenizer: CoreTokenizer,
    identity_path: str | Path,
    output_path: str | Path,
    *,
    steps: int = 900,
    dev_path: str | Path | None = None,
    eval_every: int = 200,
) -> dict:
    dataset = IdentityQADataset(identity_path, tokenizer, context=model.config.context, seed=config.seed)
    # Full sequences, not random cuts: the answer must be present in the loss.
    def provider(batch_size: int):
        return dataset.batch(batch_size)

    best_path = Path(output_path).with_name("identity_best.pt")
    best_dev: dict | None = None
    dev_epochs: list[dict] = []
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    (Path(output_path).parent / "identity_dev.jsonl").write_text("", encoding="utf-8")

    def on_dev(epoch: int, current: UnifiedNumenia, step: int, tokens: int, elapsed: float) -> dict:
        from .eval import evaluate_identity

        was_training = current.training
        current.eval()
        with torch.no_grad():
            dev = evaluate_identity(current, tokenizer, dev_path)
        if was_training:
            current.train()
        nonlocal best_dev
        record = {
            "epoch": int(epoch),
            "step": int(step),
            "seconds": round(float(elapsed), 3),
            "passed": int(dev["passed"]),
            "questions": int(dev["questions"]),
            "mean_char_f1": dev["mean_char_f1"],
        }
        dev_epochs.append(record)
        with (Path(output_path).parent / "identity_dev.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        score = (int(dev["passed"]), float(dev["mean_char_f1"]))
        best_score = (
            (int(best_dev["passed"]), float(best_dev["mean_char_f1"]))
            if best_dev is not None
            else (-1, -1.0)
        )
        if score > best_score:
            best_dev = dev
            current.origin.mark_foundation(1)
            save_checkpoint(
                current,
                best_path,
                {
                    "stage": "identite_best_dev",
                    "epoch": int(epoch),
                    "step": int(step),
                    "dev": record,
                    "corpus": str(identity_path),
                },
            )
        return {"dev": record}

    result = train_stage(
        model,
        config,
        stage="identite",
        batch_provider=provider,
        steps=steps,
        output_path=output_path,
        log_path=Path(output_path).parent / "identity_log.jsonl",
        epoch_steps=eval_every if dev_path is not None else None,
        epoch_callback=on_dev if dev_path is not None else None,
        metadata={"examples": len(dataset.x), "corpus": str(identity_path)},
    )
    if dev_path is not None:
        result["dev_best"] = best_dev
        result["dev_epochs"] = dev_epochs
        result["best_checkpoint"] = str(best_path)
    return result


def train_general(
    model: UnifiedNumenia,
    config: TrainConfig,
    tokenizer: CoreTokenizer,
    general_train: str | Path,
    general_val: str | Path,
    identity_path: str | Path,
    output_path: str | Path,
    *,
    steps: int,
    epoch_steps: int | None = None,
    identity_eval_path: str | Path | None = None,
) -> dict:
    general = TokenDataset(general_train, model.config.context, seed=config.seed)
    identity = IdentityQADataset(identity_path, tokenizer, context=model.config.context, seed=config.seed)
    mixed = MixedDataset(general, identity, identity_ratio=config.identity_replay, seed=config.seed)

    def provider(batch_size: int):
        return mixed.batch(batch_size)

    val_dataset = TokenDataset(general_val, model.config.context, seed=config.seed)
    epoch_records: list[dict] = []
    # A rerun must not inherit the previous run's epoch lines.
    (Path(output_path).parent / "general_epochs.jsonl").write_text("", encoding="utf-8")

    def on_epoch(epoch: int, current: UnifiedNumenia, step: int, tokens: int, elapsed: float) -> dict:
        from .eval import evaluate_identity, evaluate_loss

        was_training = current.training
        current.eval()
        with torch.no_grad():
            validation = evaluate_loss(current, val_dataset, windows=32, batch_size=8)
            identity = (
                evaluate_identity(current, tokenizer, identity_eval_path)
                if identity_eval_path is not None
                else None
            )
        if was_training:
            current.train()
        record = {
            "epoch": int(epoch),
            "step": int(step),
            "tokens_seen": int(tokens),
            "seconds": round(float(elapsed), 3),
            "validation": validation,
            "identity": identity,
        }
        epoch_records.append(record)
        epoch_log = Path(output_path).parent / "general_epochs.jsonl"
        with epoch_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return {"validation": validation, "identity": identity}

    result = train_stage(
        model,
        config,
        stage="general",
        batch_provider=provider,
        steps=steps,
        output_path=output_path,
        log_path=Path(output_path).parent / "general_log.jsonl",
        epoch_steps=epoch_steps,
        epoch_callback=on_epoch,
        metadata={
            "general_tokens": len(general),
            "general_steps": int(steps),
            "validation": str(general_val),
            "identity_replay": config.identity_replay,
        },
    )
    result["general_tokens"] = len(general)
    result["epochs"] = epoch_records
    return result
