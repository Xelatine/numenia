#!/usr/bin/env python
"""T07 — MoE top-2 : la specialisation existe-t-elle a petite echelle ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import harness as H  # noqa: E402

TEST = "T07"
TITRE = "MoE top-2 — specialisation a petite echelle"
JUGE = {
    "question": "la specialisation des experts existe-t-elle a petite echelle (4 experts, top-2) ?",
    "protocole": "2 couches, d=64, 4 experts, top-2 ; reference dense de meme calcul actif (2 experts x largeur 2d) ; 400 pas, monde S27 80/20 ; entropie de routage normalisee, purete des experts par categorie de token, BPC",
    "seuils": "entropie <= 0,90 ET purete >= 0,35 ET BPC <= dense + 2 % -> PROMU ; entropie <= 0,98 ou BPC <= dense + 5 % -> RESERVE ; sinon ELIMINE",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}


class MoEBlock(nn.Module):
    def __init__(self, d, h, nexp=4, topk=2):
        super().__init__()
        self.d = d
        self.nexp = nexp
        self.topk = topk
        self.ln1 = nn.LayerNorm(d)
        self.attn = H.Attn(d, h)
        self.ln2 = nn.LayerNorm(d)
        self.router = nn.Linear(d, nexp)
        self.experts = nn.ModuleList([
            nn.Sequential(nn.Linear(d, 2 * d), nn.GELU(), nn.Linear(2 * d, d)) for _ in range(nexp)
        ])

    def forward(self, x, return_routing=False):
        a, _ = self.attn(self.ln1(x))
        x = x + a
        h = self.ln2(x)
        probs = self.router(h).softmax(-1)
        topv, topi = probs.topk(self.topk, -1)
        topv = topv / topv.sum(-1, keepdim=True)
        out = torch.zeros_like(h)
        for e in range(self.nexp):
            for slot in range(self.topk):
                m = topi[..., slot] == e
                if m.any():
                    out[m] = out[m] + self.experts[e](h[m]) * topv[..., slot][m][:, None]
        return x + out, (probs if return_routing else None)


class TinyMoE(nn.Module):
    def __init__(self, vocab, d=64, h=4, layers=2, seq=64):
        super().__init__()
        self.seq = seq
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(seq, d)
        self.blocks = nn.ModuleList([MoEBlock(d, h) for _ in range(layers)])
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab)

    def forward(self, idx, return_routing=False):
        B, T = idx.shape
        x = self.emb(idx) + self.pos(torch.arange(T, device=idx.device))[None]
        routes = []
        for b in self.blocks:
            x, r = b(x, return_routing)
            routes.append(r)
        logits = self.head(self.ln(x))
        return (logits, routes) if return_routing else logits


def cat_of(tok, tid):
    b = tok.expand(int(tid))[0]
    if 97 <= b <= 122 or 65 <= b <= 90 or b >= 128:
        return "lettre"
    if 48 <= b <= 57:
        return "chiffre"
    if b in (9, 10, 13, 32):
        return "espace"
    return "ponctuation"


@torch.no_grad()
def routing_stats(model, tok, data, seq=64, batch=128, seed=7):
    g = torch.Generator().manual_seed(seed)
    ix = torch.randint(0, len(data) - seq - 1, (batch,), generator=g)
    x = torch.stack([data[i:i + seq] for i in ix]).to(H.DEV)
    y = torch.stack([data[i + 1:i + seq + 1] for i in ix]).to(H.DEV)
    _, routes = model(x, return_routing=True)
    cats = [[cat_of(tok, int(t)) for t in row] for row in y]
    layer_ent = []
    layer_purity = []
    all_counts = []
    import collections
    for probs in routes:
        p = probs.reshape(-1, probs.size(-1))
        ent = float(-(p * (p.clamp_min(1e-12).log())).sum(-1).mean() / torch.log(torch.tensor(float(p.size(-1)))))
        layer_ent.append(ent)
        top = p.argmax(-1)
        flat_cats = [c for row in cats for c in row]
        counts = collections.Counter()
        per_expert = collections.defaultdict(collections.Counter)
        for e, c in zip(top.tolist(), flat_cats):
            counts[e] += 1
            per_expert[e][c] += 1
        total = sum(counts.values())
        purity = 0.0
        for e, n in counts.items():
            share = max(per_expert[e].values()) / n
            purity += (n / total) * share
        layer_purity.append(purity)
        all_counts.append(dict(counts))
    return {"entropie_moyenne": sum(layer_ent) / len(layer_ent), "purete_moyenne": sum(layer_purity) / len(layer_purity),
            "entropie_par_couche": layer_ent, "purete_par_couche": layer_purity, "usage": all_counts}


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t07_moe_top2.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    torch.manual_seed(42)
    moe = TinyMoE(tok.vocab_size, 64, 4, 2, 64)
    torch.manual_seed(42)
    dense = H.TinyLM(tok.vocab_size, 64, 4, 2, 64)
    r_moe = H.train_lm(moe, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    r_dense = H.train_lm(dense, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    e_moe = H.eval_lm(moe, data["val"], tok, seq=64)
    e_dense = H.eval_lm(dense, data["val"], tok, seq=64)
    stats = routing_stats(moe, tok, data["val"])
    bpc_ratio = e_moe["bpc"] / max(1e-12, e_dense["bpc"])
    special = stats["entropie_moyenne"] <= 0.90 and stats["purete_moyenne"] >= 0.35
    if special and bpc_ratio <= 1.02:
        verdict = "PROMU"
        raison = "specialisation mesuree (entropie %.3f, purete %.3f) et BPC %.4f vs dense %.4f (x%.2f)" % (
            stats["entropie_moyenne"], stats["purete_moyenne"], e_moe["bpc"], e_dense["bpc"], bpc_ratio)
    elif stats["entropie_moyenne"] <= 0.98 or bpc_ratio <= 1.05:
        verdict = "RÉSERVE"
        raison = "specialisation partielle (entropie %.3f, purete %.3f) ou cout BPC x%.2f" % (
            stats["entropie_moyenne"], stats["purete_moyenne"], bpc_ratio)
    else:
        verdict = "ÉLIMINÉ"
        raison = "pas de specialisation (entropie %.3f, purete %.3f) et BPC x%.2f" % (
            stats["entropie_moyenne"], stats["purete_moyenne"], bpc_ratio)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "S27 oracle_v2", "train": 1134, "val": 284},
        "plancher_1418": floor,
        "mesures": {
            "moe": {**r_moe, **e_moe, **stats},
            "dense": {**r_dense, **e_dense},
            "ratio_bpc": bpc_ratio,
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "routage": "routeur top-2 sur 4 experts, poids normalises par softmax",
            "categories": "premier octet du token cible (lettre, chiffre, espace, ponctuation)",
            "expert": "chaque token porte l'expert top-1 qui l'a traite",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_moe["parametres"] + r_dense["parametres"],
            "telecharges_octets": 0,
        },
        "limites": ["4 experts seulement ; specialisation mesuree par categorie de token, pas par tache",
                    "aucune activation eparse au-dela de top-2 ; reference dense de calcul actif comparable"],
    })
    H.save_json(H.LAB / "tests" / "t07_moe_top2.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
