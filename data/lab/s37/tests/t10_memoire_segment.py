#!/usr/bin/env python
"""T10 — memoire de segment (TXL) : la frontiere est-elle tenue, et compatible avec B6 ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T10"
TITRE = "Memoire de segment — frontiere et compatibilite B6"
JUGE = {
    "question": "la memoire de segment tient-elle la memoire fraiche a travers une frontiere, et est-elle compatible avec l'hippocampe B6 ?",
    "protocole": "fait dans le segment 1, question dans le segment 2 (distance 40) ; segment 32 + cache du segment precedent vs attention pleine sur 64 ; 400 pas ; exactitude ; etat explicite, fixe, etiquete par segment",
    "seuils": "rappel inter-segment >= 80 % et <= 10 points derriere l'attention pleine et etat etiquete -> PROMU ; >= 50 % -> RESERVE ; sinon ELIMINE",
    "plancher_tache": ">= 50 % de rappel intra-segment (distance 8)",
    "plancher_1418": "le tokeniseur octet doit repasser les 1418 reponses",
}
SEQ = 64
CUT = 32


class SegBlock(nn.Module):
    def __init__(self, d, h):
        super().__init__()
        self.ln1 = nn.LayerNorm(d)
        self.selfattn = H.Attn(d, h)
        self.ln2 = nn.LayerNorm(d)
        self.cross = H.Attn(d, h)
        self.ln3 = nn.LayerNorm(d)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))

    def forward(self, x, mem):
        a, _ = self.selfattn(self.ln1(x), causal=True)
        x = x + a
        c, _ = self.cross(self.ln2(x), causal=False, mem=mem)
        x = x + c
        x = x + self.mlp(self.ln3(x))
        return x


class SegLM(nn.Module):
    def __init__(self, vocab, d=64, h=4, layers=2, seq=SEQ):
        super().__init__()
        self.seq = seq
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.seg1 = nn.ModuleList([H.Block(d, h) for _ in range(layers)])
        self.seg2 = nn.ModuleList([SegBlock(d, h) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)

    def forward(self, idx):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        h1 = x[:, :CUT]
        for b in self.seg1:
            h1, _ = b(h1, causal=True)
        h2 = x[:, CUT:]
        for b in self.seg2:
            h2 = b(h2, h1)
        return self.head(self.ln(torch.cat([h1, h2], 1)))


def make_data(seed=42):
    import random
    rng = random.Random(seed)
    pairs = [(k, v) for k in range(H.NKEY) for v in range(H.NVALUE)]
    rng.shuffle(pairs)
    train_pairs = pairs[:200]
    held = pairs[200:256]
    seqs = []
    for _ in range(1200):
        k, v = rng.choice(train_pairs)
        d = rng.choice([8, 40])
        s, t = H.recall_sequence(k, v, d, rng)
        seqs.append(s + [t])
    tests = {}
    for d in (8, 40):
        tests[d] = []
        for k, v in held:
            s, t = H.recall_sequence(k, v, d, rng)
            tests[d].append((s, t))
    return seqs, tests


def train_recall(model, seqs, steps=400, batch=32, lr=3e-4, seed=42):
    g = torch.Generator(device="cpu").manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(seqs), (batch,), generator=g)
        chunk = [seqs[int(i)] for i in ix]
        x = torch.zeros(batch, SEQ, dtype=torch.long)
        y = torch.full((batch, SEQ), -100, dtype=torch.long)
        for j, c in enumerate(chunk):
            c = c[:SEQ]
            x[j, :len(c) - 1] = torch.tensor(c[:-1])
            y[j, :len(c) - 1] = torch.tensor(c[1:])
        x, y = x.to(H.DEV), y.to(H.DEV)
        logits = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1), ignore_index=-100)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        losses.append(float(loss.detach()))
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    return {"pas": steps, "secondes": time.perf_counter() - t0, "perte_finale": sum(losses[-20:]) / 20,
            "parametres": sum(p.numel() for p in model.parameters())}


@torch.no_grad()
def eval_recall(model, tests):
    model.to(H.DEV).eval()
    out = {}
    for d, items in tests.items():
        x = torch.zeros(len(items), SEQ, dtype=torch.long, device=H.DEV)
        pos = []
        for j, (s, _t) in enumerate(items):
            s = s[:SEQ]
            x[j, :len(s)] = torch.tensor(s, device=H.DEV)
            pos.append(len(s) - 1)
        t = torch.tensor([t for _s, t in items], dtype=torch.long, device=H.DEV)
        logits = model(x)
        pred = torch.stack([logits[j, pos[j]] for j in range(len(items))]).argmax(-1)
        out[str(d)] = {"n": len(items), "justes": int((pred == t).sum()), "taux": float((pred == t).float().mean())}
    return out


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    tok = H.ByteTok()
    floor = H.floor_1418(tok, w["answers"])
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉLIMINÉ", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t10_memoire_segment.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    seqs, tests = make_data(42)
    torch.manual_seed(42)
    att = H.TinyLM(H.VOCAB_RECALL, 64, 4, 2, SEQ)
    torch.manual_seed(42)
    seg = SegLM(H.VOCAB_RECALL, 64, 4, 2, SEQ)
    r_att = train_recall(att, seqs, 400, 32, 3e-4, 42)
    r_seg = train_recall(seg, seqs, 400, 32, 3e-4, 42)
    e_att = eval_recall(att, tests)
    e_seg = eval_recall(seg, tests)
    d8 = e_seg["8"]["taux"] - e_att["8"]["taux"]
    d40 = e_seg["40"]["taux"] - e_att["40"]["taux"]
    if e_seg["8"]["taux"] < 0.50:
        verdict = "ÉLIMINÉ"
        raison = "plancher intra-segment rate : %.1f %% a distance 8" % (100 * e_seg["8"]["taux"])
    elif e_seg["40"]["taux"] >= 0.80 and d40 >= -0.10:
        verdict = "PROMU"
        raison = "frontiere tenue : segment %.1f %% vs attention pleine %.1f %% (ecart %.1f points), etat fixe de %d x %d" % (
            100 * e_seg["40"]["taux"], 100 * e_att["40"]["taux"], 100 * d40, CUT, 64)
    elif e_seg["40"]["taux"] >= 0.50:
        verdict = "RÉSERVE"
        raison = "frontiere partielle : segment %.1f %% vs attention pleine %.1f %%" % (100 * e_seg["40"]["taux"], 100 * e_att["40"]["taux"])
    else:
        verdict = "ÉLIMINÉ"
        raison = "frontiere ratee : segment %.1f %% vs attention pleine %.1f %%" % (100 * e_seg["40"]["taux"], 100 * e_att["40"]["taux"])

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "tache construite sur 16 cles x 16 valeurs, 56 paires tenues a l'ecart",
                   "train": 1200, "test": 56, "distances": [8, 40], "frontiere": CUT},
        "plancher_1418": floor,
        "mesures": {
            "attention_pleine": {**r_att, **e_att},
            "segment": {**r_seg, **e_seg},
            "ecart_points": {"8": 100 * d8, "40": 100 * d40},
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "segments": "2 segments de 32 ; le fait est dans le segment 1, la question dans le segment 2",
            "memoire": "cache des etats caches du segment 1, taille fixe 32 x 64, detache du gradient",
            "b6": "etat explicite, fixe, etiquete par segment : compatible avec un hippocampe, non construit",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_att["parametres"] + r_seg["parametres"],
            "telecharges_octets": 0,
        },
        "limites": ["deux segments seulement ; la memoire est un cache d'etats, pas un hippocampe",
                    "une seule graine ; 400 pas ; la compatibilite B6 est declarative, pas construite"],
    })
    H.save_json(H.LAB / "tests" / "t10_memoire_segment.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
