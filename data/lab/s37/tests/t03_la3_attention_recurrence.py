#!/usr/bin/env python
"""T03 — LA3 : attention dense vs recurrence simple, references de session (« il » -> nom)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T03"
TITRE = "LA3 — attention dense vs recurrence simple (sessions il -> nom)"
JUGE = {
    "question": "attention dense vs recurrence simple : laquelle resout le mieux « il » -> le nom ?",
    "protocole": "octet, d=64, 2 couches, seq 160 ; 2 000 sessions train / 600 test ; 600 pas, batch 32 ; exactitude du nom complet (score des 12 noms) ; graines 42 et 43",
    "seuil": "attention >= recurrence + 5 points ; recurrence >= attention + 5 points ; sinon reserve",
    "plancher_tache": "les deux bras >= 60 % sur les sessions faciles (pronom unique par genre), sinon maquette morte",
    "plancher_1418": "le tokeniseur octet doit repasser les 1418 reponses",
}
PAD = 0
SEQ = 160


def pack(s):
    ids = tok.encode(f"{s['texte']} {s['question']} {s['reponse']}")
    return ids[:SEQ]


def train_coref(model, seqs, steps=600, batch=32, lr=3e-4, seed=42):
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


def measure(model, sessions, names, easy):
    all_r = H.score_names(model, tok, sessions, names, seq=SEQ)
    easy_r = H.score_names(model, tok, easy, names, seq=SEQ)
    return {"toutes": all_r, "faciles": easy_r}


def main():
    global tok
    t0 = time.perf_counter()
    w = H.load_world()
    tok = H.ByteTok()
    floor = H.floor_1418(tok, w["answers"])
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t03_la3_attention_recurrence.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    train_s, test_s = H.coref_sessions(seed=42)
    names = H.NOMS_M + H.NOMS_F
    easy = [s for s in test_s if s["facile"]]
    seqs = []
    for s in train_s:
        ids = pack(s)
        if len(ids) >= 8:
            seqs.append(ids)
    results = []
    for seed in (42, 43):
        torch.manual_seed(seed)
        m_att = H.TinyLM(256, 64, 4, 2, SEQ)
        r_att = train_coref(m_att, seqs, 2000, 32, 3e-4, seed)
        att = measure(m_att, test_s, names, easy)
        torch.manual_seed(seed)
        m_rec = H.RecurrentLM(256, 64, 2, SEQ)
        r_rec = train_coref(m_rec, seqs, 2000, 32, 3e-4, seed)
        rec = measure(m_rec, test_s, names, easy)
        results.append({"graine": seed, "attention": {**r_att, **att}, "recurrence": {**r_rec, **rec}})

    deltas = [r["attention"]["toutes"]["taux"] - r["recurrence"]["toutes"]["taux"] for r in results]
    signs = [1 if d > 0.05 else (-1 if d < -0.05 else 0) for d in deltas]
    floor_ok = all(r["attention"]["faciles"]["taux"] >= 0.60 and r["recurrence"]["faciles"]["taux"] >= 0.60 for r in results)
    if not floor_ok:
        verdict = "ÉCARTÉE"
        raison = "plancher de tache non tenu (facile < 60 %%) : attention %s, recurrence %s" % (
            [round(r["attention"]["faciles"]["taux"], 3) for r in results],
            [round(r["recurrence"]["faciles"]["taux"], 3) for r in results],
        )
    elif all(s == 1 for s in signs):
        verdict = "FERME"
        raison = "attention gagne sur les deux graines : deltas %s points" % [round(100 * d, 1) for d in deltas]
    elif all(s == -1 for s in signs):
        verdict = "ÉCARTÉE"
        raison = "recurrence gagne sur les deux graines : deltas %s points" % [round(100 * d, 1) for d in deltas]
    else:
        verdict = "RÉSERVE"
        raison = "les deux graines ne donnent pas le meme signe : deltas %s points" % [round(100 * d, 1) for d in deltas]

    # origines : la maquette d'attention porte les roles et les aretes ; exemple sur 1 session
    origines = {"roles": ["NAME1", "NAME2", "ACTION", "PRON", "QUERY", "ANSWER"],
                "mode": "aretes d'attention", "exemple": None}
    if results:
        m_att = H.TinyLM(256, 64, 4, 2, SEQ)
        torch.manual_seed(42)
        train_coref(m_att, seqs, 600, 32, 3e-4, 42)
        s = test_s[0]
        prompt = f"{s['texte']} {s['question']} "
        ids = tok.encode(prompt)[:SEQ]
        x = torch.tensor(ids, device=H.DEV)[None]
        _, ws = m_att(x, need_w=True)
        wlast = ws[-1][0].mean(0)[-1]  # moyenne des tetes, dernier token
        top = torch.topk(wlast, min(5, len(ids)))
        origines["exemple"] = {
            "session": prompt,
            "attendu": s["reponse"],
            "positions_top": [int(i) for i in top.indices.tolist()],
            "poids_top": [round(float(v), 4) for v in top.values.tolist()],
            "tokens_top": [tok.decode([int(ids[i])]) for i in top.indices.tolist()],
        }

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42, 43],
        "corpus": {"source": "monde Numenia, sessions construites avec graine 42", "train": 2000, "test": 600,
                   "faciles": len(easy), "noms": names},
        "plancher_1418": floor,
        "mesures": {"resultats": results, "deltas_points": [100 * d for d in deltas]},
        "verdict": verdict,
        "raison": raison,
        "origines": origines,
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 8000,
            "parametres": sum(r["attention"]["parametres"] + r["recurrence"]["parametres"] for r in results),
            "telecharges_octets": 0,
        },
        "limites": ["600 sessions de test, 12 noms ; la tache est une construction du monde, pas une conversation reelle",
                    "deux graines seulement ; aucune extrapolation au-dela de 160 octets"],
    })
    H.save_json(H.LAB / "tests" / "t03_la3_attention_recurrence.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
