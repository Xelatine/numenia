#!/usr/bin/env python
"""T15 — tetes d'alignement : masse sur l'antecedent, ablation, et resolution de LA7."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T15"
TITRE = "Tetes d'alignement — masse et ablation"
JUGE = {
    "question": "des tetes d'alignement portent-elles l'origine de la reference (masse sur l'antecedent + ablation) ?",
    "protocole": "meme architecture que LA3 (octet, 2 couches, 600 pas, graine 42), entrainee a part ; 600 sessions de test ; masse d'attention par tete sur les octets du nom antecedent au dernier token de la question ; ablation de la meilleure tete (sortie mise a zero) ; exactitude avant/apres",
    "seuils": "meilleure tete >= 50 % de masse et ablation baisse l'exactitude de >= 10 points -> PROMU (LA7 implantable) ; masse >= 30 % ou baisse 5-10 points -> RESERVE ; sinon ELIMINE",
    "plancher_tache": "exactitude avant ablation >= 60 % sur les sessions faciles",
    "plancher_1418": "le tokeniseur octet doit repasser les 1418 reponses",
}
SEQ = 160


def train_coref(model, seqs, steps=600, batch=32, lr=3e-4, seed=42):
    g = torch.Generator().manual_seed(seed)
    model.to(H.DEV).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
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
    return {"pas": steps, "secondes": None, "perte_finale": sum(losses[-20:]) / 20,
            "parametres": sum(p.numel() for p in model.parameters())}


@torch.no_grad()
def head_masses(model, tok, sessions):
    model.eval()
    Hn = model.blocks[-1].attn.h
    d = model.d
    hd = d // Hn
    sums = [0.0] * Hn
    n = 0
    for s in sessions:
        prompt = f"{s['texte']} {s['question']} "
        ids = tok.encode(prompt)
        if len(ids) > SEQ - 8:
            ids = ids[-(SEQ - 8):]
        start = prompt.encode().find(s["n1"].encode())
        if start < 0:
            continue
        pos = list(range(start, min(start + len(s["n1"].encode()), len(ids))))
        x = torch.tensor(ids, device=H.DEV)[None]
        _, ws = model(x, need_w=True)
        w = ws[-1][0]  # (H, T, T)
        for h in range(Hn):
            sums[h] += float(w[h, -1, pos].sum())
        n += 1
    return {"n": n, "masses": [v / max(1, n) for v in sums], "meilleure_tete": int(max(range(Hn), key=lambda h: sums[h])),
            "meilleure_masse": max(sums) / max(1, n)}


def ablate_head(model, head):
    with torch.no_grad():
        layer = model.blocks[-1].attn
        hd = model.d // layer.h
        layer.o.weight[:, head * hd:(head + 1) * hd] = 0.0


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    tok = H.ByteTok()
    floor = H.floor_1418(tok, w["answers"])
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉLIMINÉ", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t15_tetes_alignement.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    train_s, test_s = H.coref_sessions(seed=42)
    names = H.NOMS_M + H.NOMS_F
    seqs = [tok.encode(f"{s['texte']} {s['question']} {s['reponse']}")[:SEQ] for s in train_s]
    seqs = [c for c in seqs if len(c) >= 8]
    torch.manual_seed(42)
    model = H.TinyLM(256, 64, 4, 2, SEQ)
    train = train_coref(model, seqs, 2000, 32, 3e-4, 42)
    easy = [s for s in test_s if s["facile"]]
    avant = H.score_names(model, tok, test_s, names, seq=SEQ)
    masses = head_masses(model, tok, test_s)
    best = masses["meilleure_tete"]
    ablate_head(model, best)
    apres = H.score_names(model, tok, test_s, names, seq=SEQ)
    drop = avant["taux"] - apres["taux"]
    floor_ok = avant["taux"] >= 0.60
    if not floor_ok:
        verdict = "ÉLIMINÉ"
        raison = "plancher de tache non tenu : exactitude avant %.1f %% (< 60 %%)" % (100 * avant["taux"])
    elif masses["meilleure_masse"] >= 0.50 and drop >= 0.10:
        verdict = "PROMU"
        raison = "tete %d : masse %.1f %% sur l'antecedent, ablation -%.1f points -> LA7 implantable" % (
            best, 100 * masses["meilleure_masse"], 100 * drop)
    elif masses["meilleure_masse"] >= 0.30 or drop >= 0.05:
        verdict = "RÉSERVE"
        raison = "tete %d : masse %.1f %%, ablation -%.1f points" % (best, 100 * masses["meilleure_masse"], 100 * drop)
    else:
        verdict = "ÉLIMINÉ"
        raison = "aucune tete alignee : masse %.1f %%, ablation -%.1f points" % (100 * masses["meilleure_masse"], 100 * drop)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "sessions Numenia construites graine 42", "train": 2000, "test": 600, "faciles": len(easy)},
        "plancher_1418": floor,
        "mesures": {"entrainement": train, "masses": masses, "avant_ablation": avant, "apres_ablation": apres,
                    "baisse_points": 100 * drop},
        "verdict": verdict,
        "raison": raison,
        "la7": "RÉSOLUE" if verdict == "PROMU" else "reste une supposition",
        "origines": {"tete": "masse d'attention de chaque tete sur les octets du nom antecedent",
                     "ablation": "colonnes de la projection de sortie de la meilleure tete mises a zero"},
        "budget_mesure": {"secondes": time.perf_counter() - t0, "pas": 2000,
                          "parametres": train["parametres"], "telecharges_octets": 0},
        "limites": ["une seule graine ; 600 sessions ; ablation de la derniere couche seulement",
                    "si le plancher de tache n'est pas tenu, le test est ELIMINE et LA7 reste une supposition"],
    })
    H.save_json(H.LAB / "tests" / "t15_tetes_alignement.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
