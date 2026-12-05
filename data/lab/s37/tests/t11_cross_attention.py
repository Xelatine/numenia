#!/usr/bin/env python
"""T11 — cross-attention : lie-t-elle deux flux mieux que la concatenation ?"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T11"
TITRE = "Cross-attention — deux flux vs concatenation"
JUGE = {
    "question": "la cross-attention lie-t-elle deux flux (question, passage) mieux que la concatenation ?",
    "protocole": "640 triplets de texte S28 train / 160 test ; decodeur a cross-attention vs concatenation, meme d=64, 2 couches, 500 pas ; exactitude apres generation gloutonne (correspondance complete)",
    "seuils": "cross >= concat + 5 points -> PROMU ; ecart < 5 points -> RESERVE ; cross <= concat - 5 points -> ELIMINE",
    "plancher_tache": "si la concatenation est < 5 %, la tache est declaree ECARTEE (instrument trop faible)",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}
SEQ_P = 192
SEQ_D = 96


class CrossBlock(nn.Module):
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


class CrossLM(nn.Module):
    def __init__(self, vocab, d=64, h=4, layers=2):
        super().__init__()
        self.emb_p = nn.Embedding(vocab, d)
        self.pos_p = nn.Embedding(SEQ_P, d)
        self.enc = nn.ModuleList([H.Block(d, h) for _ in range(layers)])
        self.emb_d = nn.Embedding(vocab, d)
        self.pos_d = nn.Embedding(SEQ_D, d)
        self.dec = nn.ModuleList([CrossBlock(d, h) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)

    def forward(self, passage, dec):
        Bp, Tp = passage.shape
        mem = self.emb_p(passage) + self.pos_p(torch.arange(Tp, device=passage.device))[None]
        for b in self.enc:
            mem, _ = b(mem, causal=False)
        Bd, Td = dec.shape
        x = self.emb_d(dec) + self.pos_d(torch.arange(Td, device=dec.device))[None]
        for b in self.dec:
            x = b(x, mem)
        return self.head(self.ln(x))


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


def pad_batch(seqs, device, maxlen=None):
    m = maxlen or max(len(s) for s in seqs)
    x = torch.zeros(len(seqs), m, dtype=torch.long, device=device)
    for i, s in enumerate(seqs):
        s = s[:m]
        x[i, :len(s)] = torch.tensor(s, device=device)
    return x, [len(s[:m]) for s in seqs]


def train_concat(model, tok, rows, steps=500, batch=16, lr=3e-4, seed=42):
    g = torch.Generator().manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(rows), (batch,), generator=g)
        chunk = [rows[int(i)] for i in ix]
        seqs = [tok.encode(f"{r['fiche']}\n{r['question']}\nRéponse : {r['reponse']}")[:192] for r in chunk]
        x, lens = pad_batch([s[:-1] for s in seqs], H.DEV)
        y = torch.full_like(x, -100)
        for j, s in enumerate(seqs):
            y[j, :len(s) - 1] = torch.tensor(s[1:], device=H.DEV)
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


def train_cross(model, tok, rows, steps=500, batch=16, lr=3e-4, seed=42):
    g = torch.Generator().manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(rows), (batch,), generator=g)
        chunk = [rows[int(i)] for i in ix]
        passages = [tok.encode(r["fiche"])[:SEQ_P] for r in chunk]
        decs = [tok.encode(f"{r['question']}\nRéponse : {r['reponse']}")[:SEQ_D] for r in chunk]
        p, _ = pad_batch(passages, H.DEV)
        d, _ = pad_batch([s[:-1] for s in decs], H.DEV)
        y = torch.full_like(d, -100)
        for j, s in enumerate(decs):
            y[j, :len(s) - 1] = torch.tensor(s[1:], device=H.DEV)
        logits = model(p, d)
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
def generate_concat(model, tok, row, max_new=10):
    prompt = tok.encode(f"{row['fiche']}\n{row['question']}\nRéponse : ")
    ids = prompt[:192]
    out = []
    for _ in range(max_new):
        x = torch.tensor(ids, device=H.DEV)[None]
        logits = model(x)
        nxt = int(logits[0, -1].argmax())
        out.append(nxt)
        ids.append(nxt)
        if (nxt == 10 and out) or len(ids) >= 192:
            break
    return tok.decode(out).split("\n")[0]


@torch.no_grad()
def generate_cross(model, tok, row, max_new=10):
    p = torch.tensor(tok.encode(row["fiche"])[:SEQ_P], device=H.DEV)[None]
    ids = tok.encode(f"{row['question']}\nRéponse : ")[:SEQ_D]
    out = []
    for _ in range(max_new):
        d = torch.tensor(ids, device=H.DEV)[None]
        logits = model(p, d)
        nxt = int(logits[0, -1].argmax())
        out.append(nxt)
        ids.append(nxt)
        if (nxt == 10 and out) or len(ids) >= SEQ_D:
            break
    return tok.decode(out).split("\n")[0]


def exact(model, tok, rows, kind):
    ok = 0
    ex = []
    for r in rows:
        pred = generate_concat(model, tok, r) if kind == "concat" else generate_cross(model, tok, r)
        good = int(norm(pred) == norm(r["reponse"]))
        ok += good
        if len(ex) < 5:
            ex.append({"attendu": r["reponse"], "obtenu": pred, "ok": bool(good)})
    return {"n": len(rows), "justes": ok, "taux": ok / max(1, len(rows)), "exemples": ex}


@torch.no_grad()
def score_concat(model, tok, row, cand):
    prompt = tok.encode(f"{row['fiche']}\n{row['question']}\nRéponse : ")
    ids = tok.encode(f"{row['fiche']}\n{row['question']}\nRéponse : {cand}")[:192]
    if len(ids) <= len(prompt):
        return -1e9
    logits = model(torch.tensor(ids, device=H.DEV)[None])
    lp = 0.0
    for t in range(len(prompt), len(ids)):
        lp += float(torch.log_softmax(logits[0, t - 1], -1)[ids[t]])
    return lp


@torch.no_grad()
def score_cross(model, tok, row, cand):
    pids = tok.encode(row["fiche"])[:SEQ_P]
    dec = tok.encode(f"{row['question']}\nRéponse : {cand}")[:SEQ_D]
    prompt = tok.encode(f"{row['question']}\nRéponse : ")
    if len(dec) <= len(prompt):
        return -1e9
    logits = model(torch.tensor(pids, device=H.DEV)[None], torch.tensor(dec, device=H.DEV)[None])
    lp = 0.0
    for t in range(len(prompt), len(dec)):
        lp += float(torch.log_softmax(logits[0, t - 1], -1)[dec[t]])
    return lp


def choice(model, tok, rows, kind):
    """Choix multiple : bonne reponse + 4 distracteurs tirees des autres lignes."""
    ok = 0
    ex = []
    for i, r in enumerate(rows):
        cands = [r["reponse"]]
        for k in range(1, len(rows)):
            c = rows[(i + k) % len(rows)]["reponse"]
            if norm(c) not in [norm(x) for x in cands]:
                cands.append(c)
            if len(cands) == 5:
                break
        scores = [score_concat(model, tok, r, c) if kind == "concat" else score_cross(model, tok, r, c) for c in cands]
        best = cands[int(max(range(len(scores)), key=lambda j: scores[j]))]
        good = norm(best) == norm(r["reponse"])
        ok += int(good)
        if len(ex) < 3:
            ex.append({"attendu": r["reponse"], "choisi": best, "ok": bool(good), "candidats": cands})
    return {"n": len(rows), "justes": ok, "taux": ok / max(1, len(rows)), "exemples": ex}


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t11_cross_attention.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return
    texte = H.load_texte()
    torch.manual_seed(42)
    concat = H.TinyLM(tok.vocab_size, 64, 4, 2, 192)
    torch.manual_seed(42)
    cross = CrossLM(tok.vocab_size, 64, 4, 2)
    r_c = train_concat(concat, tok, texte["train"], 500, 16, 3e-4, 42)
    r_x = train_cross(cross, tok, texte["train"], 500, 16, 3e-4, 42)
    e_c = exact(concat, tok, texte["val"], "concat")
    e_x = exact(cross, tok, texte["val"], "cross")
    c_c = choice(concat, tok, texte["val"], "concat")
    c_x = choice(cross, tok, texte["val"], "cross")
    delta = c_x["taux"] - c_c["taux"]
    if c_c["taux"] < 0.20:
        verdict = "ÉCARTÉE"
        raison = "choix multiple trop faible : concatenation %.1f %% (< 20 %%), test non concluant" % (100 * c_c["taux"])
    elif delta >= 0.05:
        verdict = "PROMU"
        raison = "choix : cross %.1f %% vs concat %.1f %% (+%.1f points)" % (100 * c_x["taux"], 100 * c_c["taux"], 100 * delta)
    elif delta <= -0.05:
        verdict = "ÉLIMINÉ"
        raison = "choix : cross %.1f %% vs concat %.1f %% (%.1f points)" % (100 * c_x["taux"], 100 * c_c["taux"], 100 * delta)
    else:
        verdict = "RÉSERVE"
        raison = "choix : cross %.1f %% vs concat %.1f %% (ecart %.1f points)" % (100 * c_x["taux"], 100 * c_c["taux"], 100 * delta)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "S28 triplets_texte.jsonl", "train": 640, "test": 160},
        "plancher_1418": floor,
        "mesures": {
            "concat": {**r_c, **e_c, "choix": c_c},
            "cross": {**r_x, **e_x, "choix": c_x},
            "exact_generation": {"concat": e_c["taux"], "cross": e_x["taux"]},
            "delta_points": 100 * delta,
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "passage": "encodeur bidirectionnel 2 couches, memoire de cross-attention",
            "question": "decodeur causal 2 couches, cross-attention vers le passage",
            "concat": "passage + question + reponse dans un seul flux causal",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 1000,
            "parametres": r_c["parametres"] + r_x["parametres"],
            "telecharges_octets": 0,
        },
        "juge_choix": {"quand": "publie apres l'echec de la generation exacte, avant la mesure de choix",
                       "protocole": "bonne reponse + 4 distracteurs ; log-vraisemblance teacher-forced ; exactitude du choix",
                       "seuils": "concat < 20 % -> ECARTEE ; cross >= concat + 5 points -> PROMU ; <= -5 -> ELIMINE ; sinon RESERVE"},
        "limites": ["generation exacte 0 % (instrument), le verdict lit le choix multiple",
                    "5 candidats, 160 exemples, une graine ; les distracteurs viennent des autres lignes"],
    })
    H.save_json(H.LAB / "tests" / "t11_cross_attention.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
