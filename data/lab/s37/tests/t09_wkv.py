#!/usr/bin/env python
"""T09 — WKV (RWKV) : la variante recurrente tient-elle la meme memoire longue ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T09"
TITRE = "WKV — variante recurrente de la memoire longue"
JUGE = {
    "question": "la variante recurrente WKV tient-elle la meme memoire longue (cle -> valeur) sans attention ?",
    "protocole": "meme tache que T08 : 16 cles / 16 valeurs, distances 8/16/32 ; 2 couches d=64, WKV a decroissance apprise ; attention de reference ; 400 pas ; 56 paires tenues a l'ecart",
    "seuils": "distance 32 : WKV >= 70 % et <= 10 points derriere l'attention -> PROMU ; >= 40 % -> RESERVE ; sinon ELIMINE",
    "plancher_tache": "a distance 8, WKV doit etre a <= 10 points de l'attention",
    "plancher_1418": "le tokeniseur octet doit repasser les 1418 reponses",
}
SEQ = 48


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
        d = rng.choice([8, 16, 32])
        s, t = H.recall_sequence(k, v, d, rng)
        seqs.append(s + [t])
    tests = {}
    for d in (8, 16, 32):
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
        maxlen = max(len(c) for c in chunk)
        x = torch.zeros(batch, maxlen, dtype=torch.long)
        y = torch.full((batch, maxlen), -100, dtype=torch.long)
        for j, c in enumerate(chunk):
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
        x = torch.tensor([s for s, _t in items], dtype=torch.long, device=H.DEV)
        t = torch.tensor([t for _s, t in items], dtype=torch.long, device=H.DEV)
        logits = model(x)
        pred = logits[:, -1].argmax(-1)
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
        H.save_json(H.LAB / "tests" / "t09_wkv.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    seqs, tests = make_data(42)
    torch.manual_seed(42)
    att = H.TinyLM(H.VOCAB_RECALL, 64, 4, 2, SEQ)
    torch.manual_seed(42)
    wkv = H.WKVLM(H.VOCAB_RECALL, 64, 2, SEQ)
    r_att = train_recall(att, seqs, 400, 32, 3e-4, 42)
    r_wkv = train_recall(wkv, seqs, 400, 32, 3e-4, 42)
    e_att = eval_recall(att, tests)
    e_wkv = eval_recall(wkv, tests)
    d8 = e_wkv["8"]["taux"] - e_att["8"]["taux"]
    d32 = e_wkv["32"]["taux"] - e_att["32"]["taux"]
    if d8 < -0.10:
        verdict = "ÉLIMINÉ"
        raison = "plancher de tache rate : a distance 8, WKV %.1f %% vs attention %.1f %%" % (100 * e_wkv["8"]["taux"], 100 * e_att["8"]["taux"])
    elif e_wkv["32"]["taux"] >= 0.70 and d32 >= -0.10:
        verdict = "PROMU"
        raison = "distance 32 : WKV %.1f %% vs attention %.1f %% (ecart %.1f points)" % (100 * e_wkv["32"]["taux"], 100 * e_att["32"]["taux"], 100 * d32)
    elif e_wkv["32"]["taux"] >= 0.40:
        verdict = "RÉSERVE"
        raison = "distance 32 : WKV %.1f %% vs attention %.1f %% (ecart %.1f points)" % (100 * e_wkv["32"]["taux"], 100 * e_att["32"]["taux"], 100 * d32)
    else:
        verdict = "ÉLIMINÉ"
        raison = "distance 32 : WKV %.1f %% vs attention %.1f %%" % (100 * e_wkv["32"]["taux"], 100 * e_att["32"]["taux"])

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "tache construite sur 16 cles x 16 valeurs, 56 paires tenues a l'ecart",
                   "train": 1200, "test": 56, "distances": [8, 16, 32]},
        "plancher_1418": floor,
        "mesures": {
            "attention": {**r_att, **e_att},
            "wkv": {**r_wkv, **e_wkv},
            "ecart_points": {"8": 100 * d8, "32": 100 * d32},
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "etat": "etat par canal, taille constante d, mis a jour a chaque token",
            "wkv": "somme ponderee des valeurs passees, decroissance exponentielle apprise, bonus courant",
            "pas_de_cache": "aucun cache KV ; l'etat est la memoire",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_att["parametres"] + r_wkv["parametres"],
            "telecharges_octets": 0,
        },
        "limites": ["une seule graine ; 56 paires ; 400 pas ; etat par canal sans mode parallele"],
    })
    H.save_json(H.LAB / "tests" / "t09_wkv.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
