#!/usr/bin/env python3
"""S16 harvest: questions + Ollama qwen2.5:3b blackbox, checkpoint par fenetre."""
from __future__ import annotations
import argparse, json, math, subprocess, sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"scripts"/"lab"))
from lab_common import write_json
LAB = ROOT/"data"/"lab"; S16 = LAB/"s16"; S16.mkdir(parents=True, exist_ok=True)
VOCAB_PATH = LAB/"s15"/"vocab_v316.json"; PROF_PATH = LAB/"s15"/"professeur_v316.json"
Q_PATH = S16/"questions.json"; R_PATH = S16/"reponses.json"
MODEL = "qwen2.5:3b"; SEQ_LEN = 8; TOP_K = 32; TLP = 20

def ollama_gen(prompt):
    for a in range(3):
        try:
            r = subprocess.run(["curl","-s","-m","120","-X","POST","http://127.0.0.1:11434/api/generate",
                "-d", json.dumps({"model":MODEL,"prompt":prompt,"stream":False,"options":{"num_predict":1},
                                  "logprobs":True,"top_logprobs":TLP})], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=150)
            d = json.loads(r.stdout)
            if "error" in d: raise RuntimeError(d["error"])
            if not d.get("logprobs"): raise RuntimeError("no logprobs")
            return d
        except Exception as e:
            if a == 2: raise
            time.sleep(2**a)

def write_q():
    vocab = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
    prof = json.loads(PROF_PATH.read_text(encoding="utf-8"))
    fen = []
    for f in prof["fenetres"]:
        ids = [int(x) for x in f["ids"]]
        fen.append({"ids": ids, "texte": " ".join(vocab[i] for i in ids), "split": f["split"]})
    write_json(Q_PATH, {"schema":"numenia.questions/1","vocab":vocab,"seq_len":SEQ_LEN,
        "source":"data/lab/s15/professeur_v316.json","fenetres":fen})
    print("questions: %d fenetres" % len(fen))

def projeter(vocab, idx, tops):
    probs = [0.0]*len(vocab)
    for t in tops:
        i = idx.get(t["token"].strip().lower())
        if i is not None: probs[i] += math.exp(t["logprob"])
    mass = float(sum(probs))
    p = np.asarray(probs, dtype=np.float64)
    tot = float(p.sum())
    H = 0.0 if tot <= 0 else float(-( (p/tot)[(p/tot)>0] * np.log((p/tot)[(p/tot)>0])).sum())
    order = sorted(range(len(probs)), key=lambda i: -probs[i])[:TOP_K]
    steps = [[int(i), round(float(probs[i]), 6)] for i in order]
    return steps, round(H, 4), round(mass, 4)

def harvest():
    if not Q_PATH.exists(): write_q()
    qblob = json.loads(Q_PATH.read_text(encoding="utf-8"))
    vocab = qblob["vocab"]; idx = {w.lower(): i for i, w in enumerate(vocab)}
    fenetres = qblob["fenetres"]
    sorties = []; done = set()
    if R_PATH.exists():
        rb = json.loads(R_PATH.read_text(encoding="utf-8"))
        sorties = list(rb["fenetres"]); done = {(tuple(f["ids"]), f["split"]) for f in sorties}
    t0 = time.time()
    for fi, f in enumerate(fenetres):
        key = (tuple(f["ids"]), f["split"])
        if key in done: continue
        ids = [int(x) for x in f["ids"]]
        steps_all=[]; ents=[]; masses=[]
        for i in range(len(ids)-1):
            prefix = " ".join(vocab[ids[j]] for j in range(i+1))
            d = ollama_gen(prefix)
            st, H, m = projeter(vocab, idx, d["logprobs"][0]["top_logprobs"])
            steps_all.append(st); ents.append(H); masses.append(m)
        sorties.append({"ids":ids,"split":f["split"],"steps":steps_all,"entropie":ents,"masse_couverte":masses})
        done.add(key)
        tr=[x for x in sorties if x["split"]=="train"]; va=[x for x in sorties if x["split"]=="val"]
        allm=[m for x in sorties for m in x["masse_couverte"]]
        allH=[e for x in sorties for e in x["entropie"]]
        write_json(R_PATH, {"schema":"numenia.reponses/1","modele":"Qwen2.5-3B (Ollama, q4, 1.9 Go)",
            "role":"professeur boite noire","canal":"fichier de reponses : top-k + entropie, aucun poids",
            "vocab":len(vocab),"seq_len":SEQ_LEN,"k":TOP_K,"fenetres_train":len(tr),"fenetres_val":len(va),
            "entropie_moyenne":round(float(np.mean(allH)),4) if allH else 0.0,
            "projection":{"methode":"correspondance de chaine (minuscules), top_logprobs=%d"%TLP,
                "masse_couverte_moyenne":round(float(np.mean(allm)),4),
                "masse_couverte_min":round(float(np.min(allm)),4)},
            "fenetres":sorties})
        print("[%d/%d] mass=%.3f H=%.3f t=%.0fs" % (len(sorties),len(fenetres),
            masses[-1] if masses else 0, ents[-1] if ents else 0, time.time()-t0), flush=True)
    print("TERMINE: %d fenetres" % len(sorties))

def status():
    if not R_PATH.exists(): print("aucune cueillette"); return
    rb = json.loads(R_PATH.read_text(encoding="utf-8"))
    print("cueillies: %d (train %d val %d)" % (len(rb["fenetres"]),rb["fenetres_train"],rb["fenetres_val"]))
    print("masse moy: %s  H moy: %s" % (rb["projection"]["masse_couverte_moyenne"], rb["entropie_moyenne"]))

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("questions"); sub.add_parser("harvest"); sub.add_parser("status")
    args = ap.parse_args()
    if args.cmd == "questions": write_q()
    elif args.cmd == "harvest": harvest()
    elif args.cmd == "status": status()

if __name__ == "__main__":
    main()
