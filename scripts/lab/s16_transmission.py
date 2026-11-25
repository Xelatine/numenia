#!/usr/bin/env python3
"""S16 : traduire le professeur lourd (3B, boite noire) en cerveau de 64 noeuds.

Protocole S14 condition c : injection des regles PUIS vie 600 pas, 3 semences,
arret "aucun" (loi 6 de S15). Mesure sur les 41 paires du corpus, KL contre le
fichier du professeur, et le top-1 du professeur lui-meme sur les memes paires.
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"scripts"/"lab"))
import torch
from lab_common import LAB, set_seed, write_json
from repaired_mycelia import load_brain, save_brain
import s15_corpus
import s15_vie as V
from injecteur_regles import charger_regles, injecter
from microscope import fenetres_professeur
from teacher import BlackboxTeacher

S16 = LAB/"s16"
PROF = S16/"reponses.json"
PAIRES = LAB/"s15"/"paires_v316.json"
STEPS = 600

def enrichir_types():
    """Copie famille/type du professeur S15 (memes fenetres) dans le fichier 3B."""
    src = json.loads((LAB/"s15"/"professeur_v316.json").read_text(encoding="utf-8"))
    ref = {(tuple(f["ids"]), f["split"]): f for f in src["fenetres"]}
    blob = json.loads(PROF.read_text(encoding="utf-8"))
    for f in blob["fenetres"]:
        r = ref.get((tuple(f["ids"]), f["split"]), {})
        f["famille"] = r.get("famille", "?"); f["type"] = r.get("type", "?")
    PROF.write_text(json.dumps(blob, ensure_ascii=False), encoding="utf-8")
    return blob

def regles_dures(blob):
    """Combien de pas du professeur n'ont qu'UN candidat en nos mots (p=1 dur)?"""
    uniques = total = 0
    for f in blob["fenetres"]:
        for etape in f["steps"]:
            total += 1
            if len(etape) == 1: uniques += 1
    return uniques, total

@torch.no_grad()
def kl_vers_cerveau(brain, professeur, fenetres) -> float:
    """KL(professeur || cerveau) moyenne par position, sur les fenetres donnees."""
    teacher = BlackboxTeacher.from_file(professeur, split="val", hidden_dim=int(brain.dim))
    total, n = 0.0, 0
    for f in fenetres:
        x = torch.tensor([f["ids"]], dtype=torch.long)
        pt = teacher.parts(x)[0][0].exp().float()        # [seq-1, V], probabilites
        out = brain(x, grow=False, trace=False)[0]
        # batch=1 : la colonne de batch disparait, on la remet avant de decaler.
        logits = out.reshape(1, x.shape[1], -1)[0].float()[1:]
        logpb = torch.log_softmax(logits, dim=-1)
        pb = logpb.exp()
        total += float((pt * (torch.log(pt.clamp_min(1e-12)) - logpb)).sum())
        n += int(pt.shape[0])
    return round(total / max(1, n), 4)

def professeur_sur_paires(blob, paires, vocab):
    """Le professeur 3B, sur les memes 41 questions : donne-t-il notre reponse ?"""
    # index des fenetres par prefixe
    par_prefixe = {}
    for f in blob["fenetres"]:
        ids = [int(i) for i in f["ids"]]
        for k in range(len(ids) - 1):
            par_prefixe.setdefault(tuple(ids[: k + 1]), []).append((ids[k + 1], f["steps"][k]))
    ok = n = hors_mots = 0
    detail = []
    for p in paires:
        q = [int(i) for i in p.get("ids_contexte", p.get("question_ids"))]
        attendu = int(p.get("ids_reponse", p.get("reponse_ids"))[0])
        cand = par_prefixe.get(tuple(q))
        if not cand:
            continue
        # on prend la premiere fenetre qui porte ce prefixe
        vrai, etape = cand[0]
        n += 1
        if len(etape) == 1:
            pred = int(etape[0][0])
        else:
            pred = int(max(etape, key=lambda e: e[1])[0])
        ok += int(pred == attendu)
        if len(etape) == 1 and int(etape[0][0]) != vrai:
            hors_mots += 1
        detail.append({"id": p["id"], "attendu": vocab[attendu], "predit": vocab[pred], "ok": pred == attendu})
    return {"top1": round(ok / max(1, n), 4), "n": n, "detail": detail[:12]}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", nargs="+", type=int, default=[1,2,3])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--metric-only", action="store_true",
                    help="ne pas reentrainer : mesurer les .pt deja sur le disque")
    args = ap.parse_args()
    S16.mkdir(parents=True, exist_ok=True)
    blob = enrichir_types()
    u, t = regles_dures(blob)
    print("[s16] regles dures du professeur 3B : %d pas sur %d (%.2f %%)" % (u, t, 100*u/max(1,t)))
    vocab = json.loads((LAB/"s15"/"vocab_v316.json").read_text(encoding="utf-8"))
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))
    paires = paires["paires"] if isinstance(paires, dict) else paires
    val = fenetres_professeur(PROF, split="val")
    resultat = {"professeur": "Qwen2.5-3B (Ollama q4, 1.9 Go)",
                "canal": "fichier top-k + entropie (masse 62.9 %)",
                "regles_dures": {"uniques": u, "total": t}, "seeds": []}
    for seed in args.seeds:
        debut = time.perf_counter()
        if args.metric_only:
            nom = S16/("traduit_3b_seed%d.pt" % seed)
            if not nom.exists():
                continue
            brain = load_brain(nom)
            apres = V.bilan(brain, PROF, paires)
            kl = kl_vers_cerveau(brain, PROF, val)
            ligne = {"seed": seed, "regles": len(charger_regles(PROF, longueur=2)),
                     "bilan": apres, "kl": kl, "secondes": 0}
            resultat["seeds"].append(ligne)
            write_json(S16/("traduit_seed%d.json" % seed), ligne)
            print("[seed%d mesure] top-1 %.1f %% | H %.2f | KL %.4f"
                  % (seed, 100*apres["corpus"]["top1"], apres["corpus"]["H"], kl), flush=True)
            continue
        brain = V.construire_receveur(PROF, seed, V.NODES, V.EDGES, 0)
        regles = charger_regles(PROF, longueur=2)
        rapport = injecter(brain, regles)
        avant = V.bilan(brain, PROF, paires)
        brain, trained = V.entrainer(PROF, seed, args.steps, brain=brain, arret="aucun")
        nom = S16/("traduit_3b_seed%d.pt" % seed)
        save_brain(nom, brain, step=trained["best_step"],
                   extra={"type": "brain", "canal": "injection+vie", "seed": seed,
                          "professeur": "qwen2.5:3b"})
        apres = V.bilan(load_brain(nom), PROF, paires)
        kl = kl_vers_cerveau(load_brain(nom), PROF, val)
        ligne = {"seed": seed, "regles": len(regles),
                 "injection": {k: rapport[k] for k in ("noeuds_cables","detecteurs_ouverts","tete")},
                 "avant_vie": {"top1": avant["corpus"]["top1"], "H": avant["corpus"]["H"]},
                 "bilan": apres, "kl": kl,
                 "secondes": round(time.perf_counter() - debut, 1)}
        resultat["seeds"].append(ligne)
        write_json(S16/("traduit_seed%d.json" % seed), ligne)
        print("[seed%d] top-1 %.1f %% (train %.1f, val %.1f) | H %.2f | KL %.4f | regles %d | %.0f s"
              % (seed, 100*apres["corpus"]["top1"], 100*apres["train"]["top1"],
                 100*apres["val"]["top1"], apres["corpus"]["H"], kl, len(regles),
                 time.perf_counter()-debut), flush=True)
    # resume
    import statistics as st
    def moy(f): return round(st.mean(f(s) for s in resultat["seeds"]), 4)
    def ec(f):
        xs = [f(s) for s in resultat["seeds"]]
        return round(st.pstdev(xs) if len(xs) > 1 else 0.0, 4)
    resultat["resume"] = {
        "top1": {"moyenne": moy(lambda s: s["bilan"]["corpus"]["top1"]), "sd": ec(lambda s: s["bilan"]["corpus"]["top1"])},
        "train": {"moyenne": moy(lambda s: s["bilan"]["train"]["top1"])},
        "val": {"moyenne": moy(lambda s: s["bilan"]["val"]["top1"])},
        "H": {"moyenne": moy(lambda s: s["bilan"]["corpus"]["H"]), "sd": ec(lambda s: s["bilan"]["corpus"]["H"])},
        "exact": {"moyenne": moy(lambda s: s["bilan"]["corpus"]["exact"])},
        "kl": {"moyenne": moy(lambda s: s["kl"])},
        "fenetres": {"moyenne": moy(lambda s: s["bilan"]["fenetres"]["top1_unique"])},
        "par_type": {t: round(st.mean(s["bilan"][t]["top1"] for s in resultat["seeds"] if t in s["bilan"]), 4)
                     for t in ("salutation","enchaine","logique")},
    }
    resultat["professeur_sur_paires"] = professeur_sur_paires(blob, paires, vocab)
    write_json(S16/"traduction.json", resultat)
    r = resultat["resume"]
    print("[traduction] top-1 %.1f %% +/- %.1f | H %.2f | KL %.4f | prof sur paires %.1f %%"
          % (100*r["top1"]["moyenne"], 100*r["top1"]["sd"], r["H"]["moyenne"], r["kl"]["moyenne"],
             100*resultat["professeur_sur_paires"]["top1"]))

if __name__ == "__main__":
    main()
