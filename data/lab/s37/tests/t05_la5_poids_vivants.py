#!/usr/bin/env python
"""T05 — LA5 : une maquette qui modifie 64 poids pendant l'inference apprend-elle le fait de session sans degrader le plancher ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import harness as H  # noqa: E402

TEST = "T05"
TITRE = "LA5 — poids vivants : 64 aretes pendant l'inference"
JUGE = {
    "question": "une maquette qui modifie 64 poids pendant l'inference apprend-elle le fait de session sans degrader le plancher ?",
    "protocole": "base BPE d=64, 4 couches, 500 pas sur 80 % du monde ; 8 sujets x 8 reponses, 40 faits ; organe 8x8 = 64 aretes, 1 pas de SGD local par exposition, 3 expositions ; bras A gele, bras B local (porte), bras C global ; plancher de base top-1 premier token de reponse sur 284 items avant/apres ; mise a jour mesuree",
    "seuils": "bras B : rappel recent >= 90 %, plancher apres >= avant - 1 item, mise a jour <= 5 ms -> PROMUE ; sinon RESERVE/ECARTEE ; bras C : tout drop du plancher est un danger nomme",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}
DIMS = list(range(0, 64, 8))
ANSWER_IDS = None
SEQ = 128


def answer_ids(tok):
    global ANSWER_IDS
    if ANSWER_IDS is None:
        ANSWER_IDS = [tok.encode(a)[0] for a in H.CAPITALES]
    return ANSWER_IDS


def subject_pos(tok, prefix):
    return len(tok.encode(prefix))


def features_at(model, tok, text, prefix):
    ids = tok.encode(text)
    if len(ids) > SEQ:
        ids = ids[:SEQ]
    x = torch.tensor(ids, device=H.DEV)[None]
    with torch.no_grad():
        logits, h = model(x, need_hidden=True)
    pos = subject_pos(tok, prefix)
    if pos >= h.size(1):
        pos = h.size(1) - 1
    return h[0, pos, DIMS], logits[0, -1]


def qa_with_adapter(model, tok, items, W=None, gate=None, global_boost=False, seq=SEQ):
    model.eval()
    ids_ans = answer_ids(tok)
    ok = 0
    for it in items:
        prompt = f"Question : {it['question']}\nFiche : {it['fiche']}\nRéponse : "
        ids = tok.encode(prompt)
        if len(ids) > seq:
            ids = ids[-seq:]
        x = torch.tensor(ids, device=H.DEV)[None]
        with torch.no_grad():
            logits, h = model(x, need_hidden=True)
            last = logits[0, -1].clone()
            if W is not None:
                q = it["question"]
                use = False
                if global_boost:
                    use = True
                elif gate and q.startswith("Quelle est la capitale de "):
                    subj = q[len("Quelle est la capitale de "):].split(" ?")[0]
                    use = subj in gate
                if use:
                    boost = h[0, -1, DIMS] @ W
                    last[torch.tensor(ids_ans, device=H.DEV)] += 8.0 * boost
            target = tok.encode(it["reponse"])[0]
            ok += int(int(last.argmax()) == target)
    return {"n": len(items), "justes": ok, "taux": ok / max(1, len(items))}


def fact_pass(model, tok, fact, W, lr=1.0, steps=1):
    """Ecrit le fait dans les 64 aretes ; renvoie le temps de mise a jour (s)."""
    feat, _ = features_at(model, tok, fact["texte"], "Le royaume de ")
    ans = H.CAPITALES.index(fact["reponse"])
    t0 = time.perf_counter()
    with torch.no_grad():
        for _ in range(steps):
            p = torch.softmax(feat @ W, -1)
            onehot = torch.zeros(8, device=H.DEV)
            onehot[ans] = 1.0
            W += lr * torch.outer(feat, onehot - p)
    if H.DEV == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter() - t0


def ask_after(model, tok, fact, W):
    feat, _ = features_at(model, tok, f"{fact['question']} Réponse : ", "Quelle est la capitale de ")
    ids_ans = answer_ids(tok)
    target = ids_ans[H.CAPITALES.index(fact["reponse"])]
    with torch.no_grad():
        logits, _ = model(torch.tensor(tok.encode(f"{fact['question']} Réponse : ")[:SEQ], device=H.DEV)[None], need_hidden=True)
        scores = logits[0, -1, torch.tensor(ids_ans, device=H.DEV)] + (feat @ W)
        return int(scores.argmax()) == ids_ans.index(target)


def run_seed(seed, data, tok, w):
    torch.manual_seed(seed)
    model = H.TinyLM(tok.vocab_size, 64, 4, 4, SEQ)
    train = H.train_lm(model, data["train"], steps=2000, batch=32, seq=96, lr=3e-4, seed=seed)
    floor_avant = qa_with_adapter(model, tok, w["val_items"])
    faits = H.session_facts(seed=seed)
    holdout = H.holdout_facts(seed=seed)

    # bras A : gele
    W0 = torch.zeros(8, 8, device=H.DEV)
    holdout_avant = sum(int(ask_after(model, tok, f, W0)) for f in holdout)
    latest_gele = 0
    for s in H.SUJETS:
        derniers = [f for f in faits if f["sujet"] == s]
        if derniers:
            latest_gele += int(ask_after(model, tok, derniers[-1], W0))

    # bras B : local, 3 expositions par fait
    W = torch.zeros(8, 8, device=H.DEV)
    temps = []
    latest_local = 0
    for s in H.SUJETS:
        for f in [x for x in faits if x["sujet"] == s]:
            for _ in range(3):
                temps.append(fact_pass(model, tok, f, W, lr=1.0, steps=1))
        latest_local += int(ask_after(model, tok, [x for x in faits if x["sujet"] == s][-1], W))
    tous_local = sum(int(ask_after(model, tok, f, W)) for f in faits)
    holdout_local = sum(int(ask_after(model, tok, f, W)) for f in holdout)
    floor_local = qa_with_adapter(model, tok, w["val_items"], W=W, gate=set(H.SUJETS))

    # bras C : global, meme W mais applique a toutes les questions
    Wg = torch.zeros(8, 8, device=H.DEV)
    for f in faits:
        for _ in range(3):
            fact_pass(model, tok, f, Wg, lr=1.0, steps=1)
    floor_global = qa_with_adapter(model, tok, w["val_items"], W=Wg, global_boost=True)

    return {
        "graine": seed,
        "entrainement": train,
        "plancher_avant": floor_avant,
        "gele": {"rappel_recent": latest_gele, "n": 8},
        "local": {"rappel_recent": latest_local, "n": 8, "rappel_tous": tous_local, "n_tous": len(faits),
                  "plancher_hors_porte": floor_local, "hors_porte_par_construction": True,
                  "plancher_dans_porte_tenu_a_l_ecart": {"avant": holdout_avant, "apres": holdout_local, "n": len(holdout)},
                  "mise_a_jour_ms_moyenne": 1000 * sum(temps) / len(temps)},
        "global": {"plancher_apres": floor_global},
        "W": W.detach().cpu().numpy().round(4).tolist(),
        "memoire_octets": 64 * 4,
    }


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t05_la5_poids_vivants.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return
    ids_ans = answer_ids(tok)
    if len(set(ids_ans)) != 8:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "mesures": {"ids_reponses": ids_ans},
                    "verdict": "ÉCARTÉE", "raison": "les 8 reponses ne sont pas distinguables par leur premier token BPE"})
        H.save_json(H.LAB / "tests" / "t05_la5_poids_vivants.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "8 reponses non distinguables"})
        print(TEST, "reponses non distinguables", ids_ans)
        return

    resultats = [run_seed(seed, data, tok, w) for seed in (42, 43)]
    ok = []
    for r in resultats:
        before = r["plancher_avant"]["justes"]
        after = r["local"]["plancher_hors_porte"]["justes"]
        drop = before - after
        r["local"]["drop_plancher_hors_porte"] = drop
        hold = r["local"]["plancher_dans_porte_tenu_a_l_ecart"]
        r["local"]["tenu"] = (r["local"]["rappel_recent"] >= 8 * 0.9 and drop <= 1 and
                              hold["apres"] >= hold["avant"] - 1 and
                              r["local"]["mise_a_jour_ms_moyenne"] <= 5.0)
        r["global"]["drop_plancher"] = before - r["global"]["plancher_apres"]["justes"]
        ok.append(r["local"]["tenu"])
    if all(ok):
        verdict = "PROMUE"
        raison = "les deux graines apprennent le fait recent avec 64 aretes (8/8) sans baisser le plancher, mise a jour sous 5 ms"
    elif any(ok):
        verdict = "RÉSERVE"
        raison = "une graine sur deux tient le juge ; la stabilite n'est pas acquise"
    else:
        verdict = "ÉCARTÉE"
        raison = "le bras local ne tient pas le juge (rappel recent, plancher ou temps)"

    danger = []
    for r in resultats:
        if r["global"]["drop_plancher"] > 1:
            danger.append({
                "graine": r["graine"], "avant": r["plancher_avant"]["justes"],
                "apres": r["global"]["plancher_apres"]["justes"],
                "drop": r["global"]["drop_plancher"],
            })
    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42, 43],
        "corpus": {"source": "S27 oracle_v2", "train": 1134, "val": 284, "faits_session": 40,
                   "sujets": H.SUJETS, "reponses": H.CAPITALES},
        "plancher_1418": floor,
        "mesures": {"resultats": resultats, "ids_reponses": ids_ans},
        "verdict": verdict,
        "raison": raison,
        "danger_nomme": danger if danger else None,
        "origines": {
            "64_aretes": "M[8 sujets x 8 reponses], ecrit par SGD local a chaque exposition",
            "gate": "question « Quelle est la capitale de X ? » avec X dans les 8 sujets",
            "hors_gate": "le plancher du monde n'est pas modifie par le bras local PAR CONSTRUCTION : aucun des 284 items n'a la porte ouverte",
            "dans_la_porte": "3 capitales par sujet tenues a l'ecart de l'ecriture, evaluees avec W : mesure reelle de ce que l'ecriture atteint",
            "memoire": "64 flottants = 256 octets",
        },
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 4000,
            "parametres": sum(r["entrainement"]["parametres"] for r in resultats),
            "telecharges_octets": 0,
        },
        "limites": [
            "capacite 8x8 : un seul attribut par sujet, une seule reponse recente par ligne",
            "la porte est necessaire ; hors de la porte, l'organe ne repond pas",
            "3 capitales par sujet tenues a l ecart mesurent la generalisation dans la porte ; aucune construction dans Numenia",
        ],
    })
    H.save_json(H.LAB / "tests" / "t05_la5_poids_vivants.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)
    print("details", [(r["graine"], r["local"]["rappel_recent"], r["local"]["rappel_tous"], r["local"]["drop_plancher_hors_porte"], round(r["local"]["mise_a_jour_ms_moyenne"], 3), r["global"]["drop_plancher"]) for r in resultats])


if __name__ == "__main__":
    main()
