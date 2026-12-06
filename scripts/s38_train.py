#!/usr/bin/env python3
"""Entraînement local du cortex S38 sur le monde S27.

Aucun poids externe, aucun hub, aucun appel réseau.  Le tokeniseur reprend les
fusions BPE déjà apprises en S37 (ou les réapprend si le cache local manque),
puis le cortex à deux couches est entraîné à prédire le token suivant sur les
fiches S27.  Le rapport écrit le plancher 1 418 avant de sauvegarder quoi que ce
soit : si le tokeniseur perd une réponse, le cortex n'est pas entraîné.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

from mycelia.cortex import AssembledCortex, CortexConfig  # noqa: E402
from mycelia.subword import SubwordTokenizer  # noqa: E402

LAB = ROOT / "data" / "lab" / "s38"
S27 = ROOT / "data" / "lab" / "s27" / "oracle_v2.json"
S37_TOK = ROOT / "data" / "lab" / "s37" / "cache" / "tok_world_bpe.json"
SEED = 42
SEQ = 192
STEPS = 1200
BATCH = 32
LR = 3e-4


def save_json(path: Path, blob) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def split_world(world: dict) -> tuple[list[dict], list[dict]]:
    rows = world["triplets"]
    order = sorted(
        range(len(rows)),
        key=lambda index: hashlib.sha256(rows[index]["id"].encode()).hexdigest(),
    )
    val = set(order[:284])
    train = [row for index, row in enumerate(rows) if index not in val]
    valid = [rows[index] for index in order[:284]]
    return train, valid


def main() -> int:
    started = time.perf_counter()
    LAB.mkdir(parents=True, exist_ok=True)
    world = json.loads(S27.read_text(encoding="utf-8"))
    train_rows, val_rows = split_world(world)
    all_answers = [row["reponse"] for row in world["triplets"]]

    if S37_TOK.exists():
        source = json.loads(S37_TOK.read_text(encoding="utf-8"))
        tokenizer = SubwordTokenizer(source["merges"])
        tokenizer_origin = "S37 cache local (mêmes 256 fusions)"
    else:
        text = "\n\n".join(
            f"Question : {row['question']}\nFiche : {row['fiche']}\nRéponse : {row['reponse']}"
            for row in train_rows
        )
        tokenizer = SubwordTokenizer.train(text, 256, seed=SEED)
        tokenizer_origin = "appris localement sur S27"
    tokenizer.save(LAB / "tokenizer-bpe.json")
    floor = tokenizer.roundtrip_floor(all_answers)
    if not floor["tenu"]:
        save_json(
            LAB / "assembly-report.json",
            {
                "schema": "numenia.s38.assembly-report/1",
                "statut": "refuse_plancher",
                "plancher_1418": floor,
                "telecharges_octets": 0,
            },
        )
        print("PLANCHER 1418 PERDU", floor)
        return 1

    def direct(row: dict) -> str:
        return f"Question : {row['question']}\nRéponse : {row['reponse']}"

    def with_fiche(row: dict) -> str:
        return f"Question : {row['question']}\nFiche : {row['fiche']}\nRéponse : {row['reponse']}"

    train_sequences = [
        tokenizer.encode(direct(row)) for row in train_rows
    ] + [
        tokenizer.encode(with_fiche(row)) for row in train_rows
    ]
    val_sequences = [tokenizer.encode(direct(row)) for row in val_rows]

    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)
        torch.backends.cuda.matmul.allow_tf32 = True
    device = "cuda" if torch.cuda.is_available() else "cpu"
    config = CortexConfig(vocab_size=tokenizer.vocab_size, dim=64, heads=4, layers=2, seq_len=SEQ)
    model = AssembledCortex(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    generator = torch.Generator().manual_seed(SEED)
    losses: list[float] = []

    for step in range(1, STEPS + 1):
        indices = torch.randint(0, len(train_sequences), (BATCH,), generator=generator)
        batch = [train_sequences[int(index)][:SEQ] for index in indices]
        batch = [sequence for sequence in batch if len(sequence) >= 2]
        if not batch:
            continue
        maxlen = max(len(sequence) for sequence in batch)
        x = torch.zeros(len(batch), maxlen - 1, dtype=torch.long)
        y = torch.full((len(batch), maxlen - 1), -100, dtype=torch.long)
        for row, sequence in enumerate(batch):
            x[row, : len(sequence) - 1] = torch.tensor(sequence[:-1], dtype=torch.long)
            y[row, : len(sequence) - 1] = torch.tensor(sequence[1:], dtype=torch.long)
        x, y = x.to(device), y.to(device)
        logits, _ = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1), ignore_index=-100)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
        if step % 200 == 0:
            print(f"pas {step:4d}  perte {sum(losses[-50:]) / len(losses[-50:]):.4f}", flush=True)

    model.eval()
    with torch.no_grad():
        val_losses = []
        for sequence in val_sequences[:64]:
            if len(sequence) < 2:
                continue
            x = torch.tensor([sequence[:-1]], dtype=torch.long, device=device)
            y = torch.tensor([sequence[1:]], dtype=torch.long, device=device)
            logits, _ = model(x)
            val_losses.append(
                float(
                    F.cross_entropy(
                        logits.reshape(-1, logits.size(-1)),
                        y.reshape(-1),
                        ignore_index=-100,
                    ).detach().cpu()
                )
            )
    val_loss = sum(val_losses) / max(1, len(val_losses))
    elapsed = time.perf_counter() - started
    params = int(sum(parameter.numel() for parameter in model.parameters()))
    checkpoint = LAB / "cortex.pt"
    model.save_checkpoint(
        checkpoint,
        step=STEPS,
        train_loss=sum(losses[-50:]) / max(1, len(losses[-50:])),
        val_loss=val_loss,
        val_bpc=val_loss / math.log(2.0),
        train_seconds=elapsed,
        tokenizer_sha=hashlib.sha256((LAB / "tokenizer-bpe.json").read_bytes()).hexdigest(),
        floor=floor,
        split={"train": len(train_rows), "val": len(val_rows), "rule": "sha256(id), 284 val"},
    )
    report = {
        "schema": "numenia.s38.assembly-report/1",
        "statut": "assemble",
        "date": "2026-12-06",
        "graine": SEED,
        "tokenizer": {
            "origine": tokenizer_origin,
            "fusions": len(tokenizer.merges),
            "vocab_size": tokenizer.vocab_size,
            "plancher_1418": floor,
        },
        "cortex": {
            "config": config.to_dict(),
            "parametres": params,
            "pas": STEPS,
            "perte_finale": sum(losses[-50:]) / max(1, len(losses[-50:])),
            "perte_validation": val_loss,
            "bpc_validation": val_loss / math.log(2.0),
            "checkpoint": str(checkpoint.relative_to(ROOT)),
            "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        },
        "split": {"train": len(train_rows), "val": len(val_rows), "regle": "sha256(id), 284 val"},
        "budget_mesure": {
            "secondes": elapsed,
            "pas": STEPS,
            "parametres": params,
            "telecharges_octets": 0,
            "device": device,
        },
        "telecharges_octets": 0,
        "poids_externes": 0,
        "limites": [
            "cortex 2 couches / 4 tetes, pas un LLM",
            "monde S27 seulement, 1134 documents d'entrainement",
            "une graine (42)",
        ],
    }
    save_json(LAB / "assembly-report.json", report)
    print(f"OK {params} parametres, {elapsed:.1f}s, BPC val {val_loss / math.log(2.0):.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
