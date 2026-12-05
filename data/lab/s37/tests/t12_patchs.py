#!/usr/bin/env python
"""T12 — patchs : 4 tokens par patch, cout contre monde."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T12"
TITRE = "Patchs — 4 tokens par patch"
JUGE = {
    "question": "les patchs de 4 tokens reduisent-ils le cout sans perdre le monde ?",
    "protocole": "meme transformeur BPE, 400 pas ; token (seq 64, predit chaque token) vs patch (16 patchs de 4 tokens, predit les 4 tokens du patch suivant) ; meme nombre de tokens vus par pas ; BPC sur les tokens 4..63 et temps par pas",
    "seuils": "patch <= token + 2 % et temps <= 60 % -> PROMU ; patch <= token + 5 % -> RESERVE ; sinon ELIMINE",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}
SEQ = 64
PS = 4
NP = SEQ // PS


class PatchLM(nn.Module):
    def __init__(self, vocab, d=64, h=4, layers=2):
        super().__init__()
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(NP, d)
        self.blocks = nn.ModuleList([H.Block(d, h) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, PS * vocab)

    def forward(self, idx):
        B, T = idx.shape
        e = self.emb(idx).view(B, NP, PS, -1).mean(2)
        x = e + self.pos(torch.arange(NP, device=idx.device))[None]
        for b in self.blocks:
            x, _ = b(x, causal=True)
        z = self.head(self.ln(x)).view(B, NP, PS, -1)
        return z


def train_patch(model, ids, steps=400, batch=32, lr=3e-4, seed=42):
    g = torch.Generator().manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    data = ids.to(H.DEV)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(data) - SEQ - 1, (batch,), generator=g)
        x = torch.stack([data[i:i + SEQ] for i in ix])
        target = x[:, PS:].view(batch, NP - 1, PS)
        z = model(x)[:, :NP - 1]
        loss = F.cross_entropy(z.reshape(-1, z.size(-1)), target.reshape(-1))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        losses.append(float(loss.detach()))
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    return {"pas": steps, "secondes": time.perf_counter() - t0, "perte_finale": sum(losses[-20:]) / 20,
            "parametres": sum(p.numel() for p in model.parameters()), "secondes_par_pas": (time.perf_counter() - t0) / steps}


@torch.no_grad()
def bpc_patch(model, ids, tok, batch=32):
    model.eval(); data = ids.to(H.DEV)
    total = 0.0; nbytes = 0; n = 0
    for s in range(0, len(data) - SEQ - 1, SEQ):
        x = data[s:s + SEQ][None]
        target = x[:, PS:].view(1, NP - 1, PS)
        z = model(x)[:, :NP - 1]
        loss = F.cross_entropy(z.reshape(-1, z.size(-1)), target.reshape(-1), reduction="sum")
        total += float(loss)
        tids = target.reshape(-1).tolist()
        nbytes += tok.bytes_of_ids(tids)
        n += len(tids)
    return {"nats": total, "octets": nbytes, "perte": total / max(1, n), "bpc": (total / H.LN2) / max(1, nbytes)}


@torch.no_grad()
def bpc_token_aligned(model, ids, tok):
    model.eval(); data = ids.to(H.DEV)
    total = 0.0; nbytes = 0; n = 0
    for s in range(0, len(data) - SEQ - 1, SEQ):
        x = data[s:s + SEQ][None]
        logits = model(x)
        target = x[:, PS:]
        loss = F.cross_entropy(logits[:, PS - 1:SEQ - 1].reshape(-1, logits.size(-1)), target.reshape(-1), reduction="sum")
        total += float(loss)
        tids = target.reshape(-1).tolist()
        nbytes += tok.bytes_of_ids(tids)
        n += len(tids)
    return {"nats": total, "octets": nbytes, "perte": total / max(1, n), "bpc": (total / H.LN2) / max(1, nbytes)}


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t12_patchs.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    torch.manual_seed(42)
    token = H.TinyLM(tok.vocab_size, 64, 4, 2, 64)
    r_token = H.train_lm(token, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    torch.manual_seed(42)
    patch = PatchLM(tok.vocab_size, 64, 4, 2)
    r_patch = train_patch(patch, data["train"], 400, 32, 3e-4, 42)
    e_token = bpc_token_aligned(token, data["val"], tok)
    e_patch = bpc_patch(patch, data["val"], tok)
    ratio_bpc = e_patch["bpc"] / max(1e-12, e_token["bpc"])
    ratio_t = r_patch["secondes_par_pas"] / max(1e-12, r_token["secondes"] / 400)
    if ratio_bpc <= 1.02 and ratio_t <= 0.60:
        verdict = "PROMU"
        raison = "patchs : BPC x%.3f et temps x%.2f" % (ratio_bpc, ratio_t)
    elif ratio_bpc <= 1.05:
        verdict = "RÉSERVE"
        raison = "patchs : BPC x%.3f (<= +5 %%) mais temps x%.2f" % (ratio_bpc, ratio_t)
    else:
        verdict = "ÉLIMINÉ"
        raison = "patchs : BPC x%.3f (> +5 %%) malgre un temps x%.2f" % (ratio_bpc, ratio_t)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "S27 oracle_v2", "train": 1134, "val": 284},
        "plancher_1418": floor,
        "mesures": {
            "token": {**r_token, **e_token},
            "patch": {**r_patch, **e_patch},
            "ratio_bpc": ratio_bpc,
            "ratio_temps": ratio_t,
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "patch": "moyenne des embeddings de 4 tokens, 16 positions, tete 4 x vocab",
            "cible": "les 4 tokens du patch suivant (meme cible que le modele token sur 4..63)",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_token["parametres"] + r_patch["parametres"],
            "telecharges_octets": 0,
        },
        "limites": ["patch = moyenne, pas une convolution apprise ; 4 tokens fixes ; une seule graine"],
    })
    H.save_json(H.LAB / "tests" / "t12_patchs.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
