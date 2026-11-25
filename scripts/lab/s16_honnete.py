#!/usr/bin/env python3
"""S16 F1 : le mode honnete — « je ne sais pas » quand H le dit.

Mesure une matrice de confusion, sans arrondir :
  dedans  : les 41 paires du corpus (une reponse existe)
  dehors  : des questions hors corpus (mots inconnus -> <unk>)

  vrai positif  = dehors et H > seuil   (il se tait, a raison de se taire)
  faux positif  = dedans, il aurait eu BON, et H > seuil (il se tait a tort)
  faux negatif  = dehors et H <= seuil  (il repond quand il ne sait pas)
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"scripts"/"lab"))
import torch
from lab_common import LAB, write_json
from repaired_mycelia import load_brain

S16 = LAB/"s16"
VOCAB = LAB/"s15"/"vocab_v316.json"
PAIRES = LAB/"s15"/"paires_v316.json"
DEHORS = [
    "quelle heure est-il ?", "parle-moi de la pluie et du beau temps ?",
    "combien coute une maison a paris ?", "qui a gagne la coupe du monde ?",
    "explique-moi la photosynthese ?", "traduis cette phrase en anglais ?",
    "quel est ton film prefere ?", "comment fonctionne un moteur diesel ?",
    "donne-moi la recette du couscous ?", "quand a eu lieu la revolution ?",
    "recommande-moi un livre policier ?", "ecris un poeme sur l'hiver ?",
    "quel temps fera-t-il demain matin ?", "comment va la bourse aujourd'hui ?",
    "raconte l'histoire de rome ?",
    "pomme demain pomme ?", "sept sept sept ?", "bleu hier rouge ?",
]

@torch.no_grad()
def tour(cerveau, ids, fenetre=8):
    ids = list(ids)[-int(fenetre):]
    _l, etat, _t = cerveau(torch.tensor([ids], dtype=torch.long), grow=False, return_state=True)
    logits = cerveau.predict(etat)[0].float().cpu()
    p = torch.softmax(logits, dim=-1)
    return float(-(p * p.clamp_min(1e-12).log()).sum()), int(torch.argmax(logits))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brain", default=str(S16/"traduit_3b_seed1.pt"))
    ap.add_argument("--seuil", type=float, default=3.5)
    args = ap.parse_args()
    mots = json.loads(VOCAB.read_text(encoding="utf-8"))
    stoi = {w: i for i, w in enumerate(mots)}
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))
    if isinstance(paires, dict): paires = paires["paires"]
    cerveau = load_brain(args.brain)

    dedans = []
    for p in paires:
        H, pred = tour(cerveau, [int(i) for i in p["ids_contexte"]])
        bon = pred == int(p["ids_reponse"][0])
        dedans.append({"q": p["question_texte"], "H": round(H, 3), "bon": bon,
                       "tai": H > args.seuil})
    dehors = []
    for q in DEHORS:
        ids = [stoi.get(w, stoi.get("<unk>", 1)) for w in q.split()] or [stoi.get("<unk>", 1)]
        H, pred = tour(cerveau, ids)
        dehors.append({"q": q, "H": round(H, 3), "predit": mots[pred], "tai": H > args.seuil})

    n_d = len(dedans); n_h = len(dehors)
    bon = sum(1 for d in dedans if d["bon"])
    fp = sum(1 for d in dedans if d["tai"] and d["bon"])          # tait alors qu'il sait
    tait_bon = sum(1 for d in dedans if d["tai"] and not d["bon"])  # tait et se serait trompe
    repond_bon = sum(1 for d in dedans if not d["tai"] and d["bon"])
    repond_faux = sum(1 for d in dedans if not d["tai"] and not d["bon"])
    vp = sum(1 for d in dehors if d["tai"])
    fn = n_h - vp
    print("seuil H > %.2f | traduit %s" % (args.seuil, Path(args.brain).name))
    print("  DEDANS (%d) : %d bonnes reponses (%.1f %%)" % (n_d, bon, 100*bon/n_d))
    print("    repond juste      %2d" % repond_bon)
    print("    se tait a tort    %2d  <- FAUX POSITIF (%.1f %% des sachantes)" % (fp, 100*fp/max(1,bon)))
    print("    se tait, aurait faux %2d" % tait_bon)
    print("    repond faux       %2d" % repond_faux)
    print("  DEHORS (%d) : se tait %d (%.1f %%) | repond quand meme %d" % (n_h, vp, 100*vp/n_h, fn))
    for d in dehors:
        if not d["tai"]:
            print("    repond a tort : %-40s H %.2f -> %s" % (d["q"], d["H"], d["predit"]))
    # balayage de seuil : le meilleur seuil est un fait, pas un choix
    balayage = []
    for s in (2.0, 2.5, 3.0, 3.5, 4.0, 4.5):
        d_ok = sum(1 for d in dedans if (d["bon"] and d["H"] <= s))
        d_fp = sum(1 for d in dedans if (d["bon"] and d["H"] > s))
        h_ok = sum(1 for d in dehors if d["H"] > s)
        balayage.append({"seuil": s, "dedans_repond_juste": d_ok, "faux_positifs": d_fp,
                         "dehors_se_tait": h_ok})
        print("    seuil %.1f : dedans %d/%d justes, %d faux positifs | dehors %d/%d silencieux"
              % (s, d_ok, n_d, d_fp, h_ok, n_h))
    # Deuxieme etage, mesure pour la meme batterie : les mots inconnus.
    vocab_set = set(mots)
    dedans_connu = sum(1 for p in paires
                       if all(w in vocab_set for w in p["question_texte"].split()))
    dehors_inconnu = sum(1 for q in DEHORS if any(w not in vocab_set for w in q.split()))
    print("  ETAGE MOTS : dedans reconnu %d/%d | dehors detecte %d/%d"
          % (dedans_connu, n_d, dehors_inconnu, n_h))
    hd = sorted(d["H"] for d in dedans); hh = sorted(d["H"] for d in dehors)
    print("  H dedans : median %.2f | H dehors : median %.2f" % (hd[len(hd)//2], hh[len(hh)//2]))
    write_json(S16/"honnete.json", {"brain": Path(args.brain).name, "seuil": args.seuil,
        "dedans": dedans, "dehors": dehors, "confusion": {"n_dedans": n_d, "bonnes": bon,
            "repond_juste": repond_bon, "faux_positifs": fp, "tait_aurait_faux": tait_bon,
            "repond_faux": repond_faux, "n_dehors": n_h, "se_tait": vp, "repond_a_tort": fn},
        "balayage": balayage,
        "etage_mots": {"dedans_reconnu": dedans_connu, "n_dedans": n_d,
                       "dehors_detecte": dehors_inconnu, "n_dehors": n_h}, "H_median_dedans": hd[len(hd)//2], "H_median_dehors": hh[len(hh)//2]})

if __name__ == "__main__":
    main()
