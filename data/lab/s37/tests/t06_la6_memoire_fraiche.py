#!/usr/bin/env python
"""T06 — LA6 : cache KV vs ecriture directe dans les poids, meme test de memoire fraiche.

Correction d'audit : la cle du cache est l'etat du SUJET (pas la question exacte),
et le plancher est evalue avec W applique globalement, pas seulement sur le modele de base.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import harness as H  # noqa: E402

TEST = "T06"
TITRE = "LA6 — memoire fraiche : cache KV vs ecriture directe"
JUGE = {
    "question": "sur le meme test de memoire fraiche (5 faits par sujet), le cache KV et l'ecriture directe se comportent-ils differemment ?",
    "protocole": "base BPE d=64, 4 couches, 2 000 pas ; 8 sujets x 5 attributs = 40 faits ; bras A cache (cle = etat du sujet, valeur = reponse, cosinus) ; bras B 64 aretes (derniere reponse par sujet) ; rappel de tous, rappel du dernier, 3 capitales par sujet tenues a l'ecart, memoire, temps de mise a jour, plancher avant/apres avec W global",
    "seuils": "cache tous >= 90 % et direct dernier >= 90 % -> CONFIRMEE ; direct tous >= 90 % -> cache RESERVE ; cache dernier < 90 % -> cache ELIMINE ; sinon RESERVE",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}
DIMS = list(range(0, 64, 8))
SEQ = 128


def hidden_last(model, tok, text):
    ids = tok.encode(text)
    if len(ids) > SEQ:
        ids = ids[:SEQ]
    x = torch.tensor(ids, device=H.DEV)[None]
    with torch.no_grad():
        logits, h = model(x, need_hidden=True)
    return h[0, -1], logits[0, -1]


def hidden_subject(model, tok, text, prefix):
    ids = tok.encode(text)
    if len(ids) > SEQ:
        ids = ids[:SEQ]
    x = torch.tensor(ids, device=H.DEV)[None]
    with torch.no_grad():
        logits, h = model(x, need_hidden=True)
    pos = min(len(tok.encode(prefix)), h.size(1) - 1)
    return h[0, pos, DIMS], logits[0, -1]


def answer_ids(tok):
    return [tok.encode(a)[0] for a in H.CAPITALES]


def write_edges(model, tok, fact, W, lr=1.0):
    feat, _ = hidden_subject(model, tok, fact["texte"], "Le royaume de ")
    ans = H.CAPITALES.index(fact["reponse"])
    t0 = time.perf_counter()
    with torch.no_grad():
        p = torch.softmax(feat @ W, -1)
        onehot = torch.zeros(8, device=H.DEV)
        onehot[ans] = 1.0
        W += lr * torch.outer(feat, onehot - p)
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter() - t0


def ask_edge(model, tok, fact, W):
    prefix = f"Quel est le {fact['attribut']} de "
    feat, _ = hidden_subject(model, tok, f"{fact['question']} Réponse : ", prefix)
    ids_ans = answer_ids(tok)
    target = ids_ans[H.CAPITALES.index(fact["reponse"])]
    with torch.no_grad():
        logits, _ = model(torch.tensor(tok.encode(f"{fact['question']} Réponse : ")[:SEQ], device=H.DEV)[None], need_hidden=True)
        scores = logits[0, -1, torch.tensor(ids_ans, device=H.DEV)] + feat @ W
    return int(scores.argmax()) == ids_ans.index(target)


def ask_cache(model, tok, fact, keys):
    prefix = f"Quel est le {fact['attribut']} de "
    q, _ = hidden_subject(model, tok, f"{fact['question']} Réponse : ", prefix)
    q = q / q.norm().clamp_min(1e-6)
    sims = []
    for k, _ans in keys:
        kk = k / k.norm().clamp_min(1e-6)
        sims.append(float((q * kk).sum()))
    best = int(max(range(len(sims)), key=lambda i: sims[i]))
    return H.CAPITALES[keys[best][1]] == fact["reponse"]


@torch.no_grad()
def qa_with_W(model, tok, items, W, seq=SEQ, boost=8.0):
    """Plancher du monde AVEC l'ecriture globale : la seule mesure non triviale."""
    model.eval()
    ids_ans = answer_ids(tok)
    ok = 0
    for it in items:
        prompt = f"Question : {it['question']}\nFiche : {it['fiche']}\nRéponse : "
        ids = tok.encode(prompt)
        if len(ids) > seq:
            ids = ids[-seq:]
        x = torch.tensor(ids, device=H.DEV)[None]
        logits, h = model(x, need_hidden=True)
        last = logits[0, -1].clone()
        last[torch.tensor(ids_ans, device=H.DEV)] += boost * (h[0, -1, DIMS] @ W)
        target = tok.encode(it["reponse"])[0]
        ok += int(int(last.argmax()) == target)
    return {"n": len(items), "justes": ok, "taux": ok / max(1, len(items))}


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t06_la6_memoire_fraiche.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return
    ids_ans = answer_ids(tok)
    if len(set(ids_ans)) != 8:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "8 reponses non distinguables par premier token BPE"})
        H.save_json(H.LAB / "tests" / "t06_la6_memoire_fraiche.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "reponses non distinguables"})
        print(TEST, "reponses non distinguables")
        return

    torch.manual_seed(42)
    model = H.TinyLM(tok.vocab_size, 64, 4, 4, SEQ)
    train = H.train_lm(model, data["train"], steps=2000, batch=32, seq=96, lr=3e-4, seed=42)
    floor_avant = H.qa_accuracy(model, tok, w["val_items"], seq=SEQ)
    faits = H.fait_session_multi(seed=42)
    holdout = H.holdout_facts(seed=42)

    # cache : cle = etat du SUJET, pas la question exacte
    keys = []
    tcache = []
    for f in faits:
        t0f = time.perf_counter()
        k, _ = hidden_subject(model, tok, f["texte"], "Le royaume de ")
        keys.append((k.detach(), H.CAPITALES.index(f["reponse"])))
        tcache.append(time.perf_counter() - t0f)
    cache_tous = sum(int(ask_cache(model, tok, f, keys)) for f in faits)
    cache_derniers = 0
    for s in H.SUJETS:
        derniers = [f for f in faits if f["sujet"] == s]
        cache_derniers += int(ask_cache(model, tok, derniers[-1], keys))
    cache_holdout = sum(int(ask_cache(model, tok, f, keys)) for f in holdout)
    cache_octets = len(keys) * (64 + 8) * 4

    # ecriture directe
    W = torch.zeros(8, 8, device=H.DEV)
    W0 = torch.zeros(8, 8, device=H.DEV)
    tedges = []
    for f in faits:
        for _ in range(3):
            tedges.append(write_edges(model, tok, f, W))
    direct_tous = sum(int(ask_edge(model, tok, f, W)) for f in faits)
    direct_derniers = 0
    for s in H.SUJETS:
        derniers = [f for f in faits if f["sujet"] == s]
        direct_derniers += int(ask_edge(model, tok, derniers[-1], W))
    direct_holdout_avant = sum(int(ask_edge(model, tok, f, W0)) for f in holdout)
    direct_holdout = sum(int(ask_edge(model, tok, f, W)) for f in holdout)
    direct_octets = 64 * 4

    # plancher : base inchangee par construction ; W global mesure le danger
    floor_apres_base = H.qa_accuracy(model, tok, w["val_items"], seq=SEQ)
    floor_apres_global = qa_with_W(model, tok, w["val_items"], W)
    danger = floor_avant["justes"] - floor_apres_global["justes"]

    verdict = "RÉSERVE"
    raison = ""
    if cache_tous >= 36 and direct_derniers >= 8:
        if direct_tous >= 36:
            verdict = "RÉSERVE"
            raison = "le cache et l'ecriture directe gardent tous les faits : l'ecriture directe suffit, le cache reste une reserve"
        else:
            verdict = "CONFIRMÉE"
            raison = "deux regimes distincts : cache %d/40, ecriture directe %d/40 (dernier %d/8)" % (cache_tous, direct_tous, direct_derniers)
    elif cache_derniers < 8:
        verdict = "ÉCARTÉE"
        raison = "cache KV non teste : table associative de 40 sujets (%d/40, %d/8 dernier) ; aucun cache cles/valeurs par couche" % (cache_tous, cache_derniers)
    else:
        verdict = "RÉSERVE"
        raison = "cache %d/40, direct %d/40, dernier direct %d/8" % (cache_tous, direct_tous, direct_derniers)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "S27 oracle_v2", "train": 1134, "val": 284, "faits": 40,
                   "attributs": H.ATTRIBUTS, "sujets": H.SUJETS, "tenus_a_l_ecart": len(holdout)},
        "plancher_1418": floor,
        "mesures": {
            "entrainement": train,
            "plancher_avant": floor_avant,
            "plancher_apres_base": floor_apres_base,
            "plancher_apres_global": floor_apres_global,
            "plancher_note": "la base est inchangee par construction ; seul W global expose le plancher a l'ecriture",
            "danger_global": danger,
            "cache_kv": {"tous": cache_tous, "n_tous": len(faits), "derniers": cache_derniers, "n_derniers": 8,
                         "tenus_a_l_ecart": cache_holdout, "n_tenus": len(holdout),
                         "octets": cache_octets, "mise_a_jour_ms_moyenne": 1000 * sum(tcache) / len(tcache)},
            "ecriture_directe": {"tous": direct_tous, "n_tous": len(faits), "derniers": direct_derniers, "n_derniers": 8,
                                 "tenus_a_l_ecart_avant": direct_holdout_avant, "tenus_a_l_ecart": direct_holdout,
                                 "n_tenus": len(holdout), "octets": direct_octets,
                                 "mise_a_jour_ms_moyenne": 1000 * sum(tedges) / len(tedges)},
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "cache": "cle = etat du sujet (prefixe « Le royaume de »), valeur = indice de reponse, cosinus ; la question ne sert qu'a la requete",
            "directe": "64 aretes M[8 sujets x 8 reponses], ecriture de la derniere reponse par sujet",
            "plancher": "W applique globalement aux 284 items : le danger est mesure, pas suppose",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 2000,
            "parametres": train["parametres"],
            "telecharges_octets": 0,
        },
        "limites": ["cache de 40 cles par sujet, pas un cache de modele ; 3 capitales tenues a l'ecart par sujet",
                    "aucune generalisation a des sujets non vus ; aucune construction dans Numenia"],
    })
    H.save_json(H.LAB / "tests" / "t06_la6_memoire_fraiche.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)
    print("cache", cache_tous, "holdout", cache_holdout, "direct", direct_tous, "holdout", direct_holdout, "danger", danger)


if __name__ == "__main__":
    main()
