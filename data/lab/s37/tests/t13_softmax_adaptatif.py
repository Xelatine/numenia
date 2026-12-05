#!/usr/bin/env python
"""T13 — softmax adaptatif : deux niveaux vs plein, sur le vocabulaire du monde."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T13"
TITRE = "Softmax adaptatif — deux niveaux vs plein"
JUGE = {
    "question": "le softmax adaptatif tient-il le vocabulaire du monde a cout reduit ?",
    "protocole": "prediction du premier token de reponse sur les triplets de texte S28 (640/160) ; vocabulaire BPE 512 ; softmax plein vs deux niveaux (8 clusters de 64) ; 400 pas ; perte et temps par pas",
    "seuils": "perte adaptative <= plein + 2 % et temps <= 60 % -> PROMU ; perte <= plein + 5 % ou temps <= 80 % -> RESERVE ; sinon ELIMINE",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}
SEQ = 192
CLUSTERS = 8
PER = 64


class AdaptiveLM(nn.Module):
    def __init__(self, vocab, d=64, h=4, layers=2):
        super().__init__()
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(SEQ, d)
        self.blocks = nn.ModuleList([H.Block(d, h) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.cluster = nn.Linear(d, CLUSTERS)
        self.within = nn.ModuleList([nn.Linear(d, PER) for _ in range(CLUSTERS)])

    def forward(self, idx):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        for b in self.blocks:
            x, _ = b(x, causal=True)
        h = self.ln(x)
        return self.cluster(h), torch.stack([w(h) for w in self.within], 1)


def examples(tok, rows):
    xs, ys = [], []
    for r in rows:
        ids = tok.encode(f"Question : {r['question']}\nFiche : {r['fiche']}\nRéponse : ")
        ids = ids[-SEQ:]
        target = tok.encode(r["reponse"])[0]
        xs.append(ids)
        ys.append(target)
    m = max(len(x) for x in xs)
    x = torch.zeros(len(xs), m, dtype=torch.long)
    for i, s in enumerate(xs):
        x[i, :len(s)] = torch.tensor(s)
    return x, torch.tensor(ys, dtype=torch.long)


def train_full(model, tok, rows, steps=400, batch=32, lr=3e-4, seed=42):
    g = torch.Generator().manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    x, y = examples(tok, rows)
    x, y = x.to(H.DEV), y.to(H.DEV)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(x), (batch,), generator=g)
        logits = model(x[ix])
        loss = F.cross_entropy(logits[:, -1], y[ix])
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        losses.append(float(loss.detach()))
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    sec = time.perf_counter() - t0
    return {"pas": steps, "secondes": sec, "secondes_par_pas": sec / steps, "perte_finale": sum(losses[-20:]) / 20,
            "parametres": sum(p.numel() for p in model.parameters())}


def train_adapt(model, tok, rows, steps=400, batch=32, lr=3e-4, seed=42):
    g = torch.Generator().manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    x, y = examples(tok, rows)
    x, y = x.to(H.DEV), y.to(H.DEV)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(x), (batch,), generator=g)
        cl, wi = model(x[ix])
        cl = cl[:, -1]
        wi = wi[torch.arange(len(ix), device=H.DEV), y[ix] // PER, -1]
        target = y[ix]
        loss = F.cross_entropy(cl, target // PER) + F.cross_entropy(wi, target % PER)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        losses.append(float(loss.detach()))
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    sec = time.perf_counter() - t0
    return {"pas": steps, "secondes": sec, "secondes_par_pas": sec / steps, "perte_finale": sum(losses[-20:]) / 20,
            "parametres": sum(p.numel() for p in model.parameters())}


@torch.no_grad()
def eval_full(model, tok, rows):
    model.eval()
    x, y = examples(tok, rows)
    x, y = x.to(H.DEV), y.to(H.DEV)
    logits = model(x)
    loss = F.cross_entropy(logits[:, -1], y)
    return {"n": len(rows), "perte": float(loss)}


@torch.no_grad()
def eval_adapt(model, tok, rows):
    model.eval()
    x, y = examples(tok, rows)
    x, y = x.to(H.DEV), y.to(H.DEV)
    cl, wi = model(x)
    cl = cl[:, -1]
    pred_c = cl.argmax(-1)
    wi = wi[torch.arange(len(x), device=H.DEV), pred_c, -1]
    loss = F.cross_entropy(cl, y // PER) + F.cross_entropy(wi, y % PER)
    return {"n": len(rows), "perte": float(loss)}


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t13_softmax_adaptatif.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return
    texte = H.load_texte()
    torch.manual_seed(42)
    full = H.TinyLM(tok.vocab_size, 64, 4, 2, SEQ)
    r_full = train_full(full, tok, texte["train"], 400, 32, 3e-4, 42)
    torch.manual_seed(42)
    adapt = AdaptiveLM(tok.vocab_size, 64, 4, 2)
    r_adapt = train_adapt(adapt, tok, texte["train"], 400, 32, 3e-4, 42)
    e_full = eval_full(full, tok, texte["val"])
    e_adapt = eval_adapt(adapt, tok, texte["val"])
    ratio_l = e_adapt["perte"] / max(1e-12, e_full["perte"])
    ratio_t = r_adapt["secondes_par_pas"] / max(1e-12, r_full["secondes_par_pas"])
    if ratio_l <= 1.02 and ratio_t <= 0.60:
        verdict = "PROMU"
        raison = "adaptatif : perte x%.3f et temps x%.2f" % (ratio_l, ratio_t)
    elif ratio_l <= 1.05 or ratio_t <= 0.80:
        verdict = "RÉSERVE"
        raison = "adaptatif : perte x%.3f, temps x%.2f" % (ratio_l, ratio_t)
    else:
        verdict = "ÉLIMINÉ"
        raison = "adaptatif : perte x%.3f et temps x%.2f" % (ratio_l, ratio_t)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "S28 triplets_texte.jsonl", "train": 640, "test": 160, "vocab": tok.vocab_size},
        "plancher_1418": floor,
        "mesures": {"plein": {**r_full, **e_full}, "adaptatif": {**r_adapt, **e_adapt},
                    "ratio_perte": ratio_l, "ratio_temps": ratio_t},
        "verdict": verdict,
        "raison": raison,
        "origines": {"clusters": "8 clusters de 64 tokens (id // 64), deux niveaux",
                     "cible": "premier token de la reponse"},
        "budget_mesure": {"secondes": time.perf_counter() - t0, "pas": 800,
                          "parametres": r_full["parametres"] + r_adapt["parametres"], "telecharges_octets": 0},
        "limites": ["vocabulaire 512 seulement : le gain du softmax adaptatif augmente avec le vocabulaire",
                    "400 pas, une graine ; la perte est mesuree sur le premier token de reponse"],
    })
    H.save_json(H.LAB / "tests" / "t13_softmax_adaptatif.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
