#!/usr/bin/env python
"""T04 — LA4 : la prediction causale apprend-elle l'ordre du monde mieux qu'un sac de mots ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T04"
TITRE = "LA4 — prediction sequentielle (causal vs ordre melange)"
JUGE = {
    "question": "la prediction causale apprend-elle l'ordre du monde mieux qu'un sac de mots ?",
    "protocole": "meme transformeur BPE, 400 pas ; bras A causal ; bras B memes fenetres, ordre des tokens melange ; evaluation sur l'ordre vrai ; BPC",
    "seuil_ferme": "causal <= 0,95 x melange",
    "seuil_ecartee": "causal >= 0,98 x melange",
    "plancher_1418": "le tokeniseur doit repasser les 1418 reponses",
}


def train_shuffled(model, ids, steps=400, batch=32, seq=64, lr=3e-4, seed=42):
    g = torch.Generator(device="cpu").manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    data = ids.to(H.DEV)
    t0 = time.perf_counter()
    losses = []
    for _ in range(steps):
        ix = torch.randint(0, len(data) - seq - 1, (batch,), generator=g)
        x = torch.stack([data[i:i + seq] for i in ix])
        y = torch.stack([data[i + 1:i + seq + 1] for i in ix])
        perm = torch.randperm(seq, generator=g)
        x = x[:, perm]
        y = y[:, perm]
        logits = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        losses.append(float(loss.detach()))
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    return {"pas": steps, "secondes": time.perf_counter() - t0, "perte_finale": sum(losses[-20:]) / 20,
            "parametres": sum(p.numel() for p in model.parameters())}


def run():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        return {"ok": False, "raison": "plancher 1418 perdu", "plancher_1418": floor}

    torch.manual_seed(42)
    m_causal = H.TinyLM(tok.vocab_size, 64, 4, 4, 64)
    r_causal = H.train_lm(m_causal, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    torch.manual_seed(42)
    m_melange = H.TinyLM(tok.vocab_size, 64, 4, 4, 64)
    r_melange = train_shuffled(m_melange, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    e_causal = H.eval_lm(m_causal, data["val"], tok, seq=64)
    e_melange = H.eval_lm(m_melange, data["val"], tok, seq=64)
    ratio = e_causal["bpc"] / max(1e-12, e_melange["bpc"])
    if ratio <= 0.95:
        verdict = "FERME"
        raison = "l'ordre compte : causal %.4f vs melange %.4f BPC (x%.2f)" % (e_causal["bpc"], e_melange["bpc"], ratio)
    elif ratio >= 0.98:
        verdict = "ÉCARTÉE"
        raison = "l'ordre ne paie pas : causal %.4f vs melange %.4f BPC (x%.2f)" % (e_causal["bpc"], e_melange["bpc"], ratio)
    else:
        verdict = "RÉSERVE"
        raison = "ecart intermediaire : causal %.4f vs melange %.4f BPC (x%.2f)" % (e_causal["bpc"], e_melange["bpc"], ratio)
    return {
        "ok": True,
        "plancher_1418": floor,
        "mesures": {
            "causal": {**r_causal, **e_causal},
            "melange": {**r_melange, **e_melange},
            "ratio": ratio,
        },
        "verdict": verdict,
        "raison": raison,
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_causal["parametres"] + r_melange["parametres"],
            "telecharges_octets": 0,
        },
        "origines": {
            "ordre": "permutation aleatoire des fenetres d'entrainement, meme distribution de paires",
            "evaluation": "ordre vrai, fenetres fixes de 64 tokens",
        },
        "limites": ["le melange detruit l'ordre mais garde les paires locales ; ce n'est pas un vrai sac de mots global"],
    }


def main():
    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    r = run()
    out.update(r)
    out["graines"] = [42]
    out["corpus"] = {"source": "S27 oracle_v2", "s27": 1418, "train": 1134, "val": 284}
    H.save_json(H.LAB / "tests" / "t04_la4_prediction_sequentielle.json", out)
    H.record_budget(TEST, {"ok": r.get("ok", False), **r.get("budget_mesure", {})})
    print(TEST, out.get("verdict"), out.get("raison"))


if __name__ == "__main__":
    main()
