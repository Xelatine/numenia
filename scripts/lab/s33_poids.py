#!/usr/bin/env python3
"""S33 P3 -- LA CROISSANCE DES POIDS : la tete se renforce sur ses propres fautes.

Les traces `TETE` + `verifie faux` ne sont pas des dechets : ce sont les seuls
exemples dont on sait qu'ils sont durs POUR CETTE TETE. Elles entrent dans
l'entrainement avec une priorite (repetition) et la tete est reentrainee.

La garde est posee avant l'entrainement, pas apres : le modele candidat est
evalue sur les 1 000 soustractions JAMAIS VUES (graine 4000, disjointes de
l'entrainement 3001) et il n'est ecrit QUE si le score ne baisse pas. Un renfort
qui degrade l'acquis est refuse et publie comme refuse -- la plasticite ne doit
pas produire la catastrophe.

Les fautes qui servent a l'entrainement viennent d'un TROISIEME monde (graine
5000), ni l'entrainement ni le test : renforcer sur les erreurs du test puis
mesurer sur ce meme test serait mentir sur le score.

    python scripts/lab/s33_poids.py
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s30_tete2 import (MODEL, TeteSoustraction, chiffres, charger,   # noqa: E402
                       donnees)
from s33_traces import actives                                       # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
RAPPORT = S33 / "poids.json"
AVANT = S33 / "tete_avant.pt"
GRAINE_FAUTES = 5000
N_FAUTES = 8000
REPETITION_FAUTE = 20
EPOQUES = 6
LR = 3e-5
BATCH = 256
RAPPEL = 512           # exemples ordinaires rejoues a chaque epoque


def monde_des_fautes() -> list[tuple[int, int]]:
    """Un troisieme monde, disjoint de l'entrainement (3001) et du test (4000)."""
    train, test = donnees()
    pris = set(train) | set(test)
    r = random.Random(GRAINE_FAUTES)
    out: list[tuple[int, int]] = []
    while len(out) < N_FAUTES:
        a = r.randint(100, 999)
        b = r.randint(1, a - 1)
        if (a, b) in pris:
            continue
        pris.add((a, b))
        out.append((a, b))
    return out


def evaluer(tete, test: list[tuple[int, int]]) -> dict:
    tete.eval()
    with torch.no_grad():
        pred = tete(torch.tensor([chiffres(a) + chiffres(b) for a, b in test],
                                 dtype=torch.long)).argmax(-1)
        vals = pred[:, 0] * 100 + pred[:, 1] * 10 + pred[:, 2]
        justes = int((vals == torch.tensor([a - b for a, b in test])).sum())
    return {"n": len(test), "justes": justes,
            "taux": round(justes / max(1, len(test)), 4)}


def fautes_des_traces(head, monde: list[tuple[int, int]]) -> list[tuple[int, int, int]]:
    """Les soustractions ou la tete se trompe, vues par elle (0 appel)."""
    out = []
    head.eval()
    with torch.no_grad():
        for a, b in monde:
            d = head(torch.tensor([chiffres(a) + chiffres(b)], dtype=torch.long)).argmax(-1)[0]
            p = int("".join(str(v) for v in d.tolist()))
            if p != a - b:
                out.append((a, b, a - b))
    return out


def fautes_du_buffer() -> list[tuple[int, int, int]]:
    """Les traces TETE + verifie faux deja ecrites par le canal."""
    out = []
    for t in actives():
        if t.get("origine") != "TETE" or t.get("verdict") != "verifie_faux":
            continue
        q = (t.get("question") or "").replace("?", " ").split()
        nums = [int(x) for x in q if x.isdigit()]
        if len(nums) != 2 or t.get("verite") is None:
            continue
        a, b = nums
        if "soustraire" in (t.get("question") or "").lower():
            a, b = b, a
        if a >= b:
            out.append((a, b, int(t["verite"])))
    return out


def justes(tete, fautes: list[tuple[int, int, int]]) -> int:
    """Combien de ses propres fautes la tete commet encore (elles sont peu nombreuses)."""
    tete.eval()
    n = 0
    with torch.no_grad():
        for a, b, v in fautes:
            d = tete(torch.tensor([chiffres(a) + chiffres(b)], dtype=torch.long)).argmax(-1)[0]
            n += int(int("".join(str(x) for x in d.tolist())) == v)
    return n


def renforcer(epoques: int = EPOQUES) -> dict:
    torch.set_num_threads(1)
    tete = charger()
    if tete is None:
        return {"schema": "numenia.s33.poids/1", "verdict": "aucune tete au dossier"}
    train, test = donnees()
    avant = evaluer(tete, test)
    monde = monde_des_fautes()
    fautes = set(fautes_des_traces(tete, monde))
    for f in fautes_du_buffer():
        fautes.add(f)
    fautes = sorted(fautes)
    if not fautes:
        out = {"schema": "numenia.s33.poids/1", "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "nature": "P3 : aucun exemple dur trouve, la tete est laissee telle quelle",
               "avant": avant, "apres": avant, "fautes": 0, "accepte": False,
               "verdict": "aucune faute a apprendre (score inchange)"}
        write_json(RAPPORT, out)
        return out

    torch.manual_seed(GRAINE_FAUTES)
    cand = TeteSoustraction()
    cand.load_state_dict({k: v.clone() for k, v in tete.state_dict().items()})
    opt = torch.optim.Adam(cand.parameters(), lr=LR)
    perte = nn.CrossEntropyLoss(reduction="none")
    Xt = torch.tensor([chiffres(a) + chiffres(b) for a, b in train], dtype=torch.long)
    Yt = torch.tensor([chiffres(a - b) for a, b in train], dtype=torch.long)
    Xe = torch.tensor([chiffres(a) + chiffres(b) for a, b, _v in fautes], dtype=torch.long)
    Ye = torch.tensor([chiffres(v) for _a, _b, v in fautes], dtype=torch.long)
    Xall = torch.cat([Xe, Xt])
    Yall = torch.cat([Ye, Yt])
    n_e, n_t = len(Xe), len(Xt)
    courbe = []
    # Le meilleur etat vu, pas le dernier : une epoque qui degrade le jamais-vu
    # est jetee meme si la suivante allait mieux.
    meilleur = {"etat": {k: v.clone() for k, v in cand.state_dict().items()},
                "mesure": avant, "epoque": 0, "corriges": 0}
    t0 = time.perf_counter()
    for e in range(1, int(epoques) + 1):
        cand.train()
        # les fautes d'abord (priorite x REPETITION_FAUTE), un rappel du monde
        # ordinaire ensuite : corriger sans oublier le reste.
        ech_f = torch.multinomial(torch.full((n_e,), float(REPETITION_FAUTE)),
                                  max(n_e, n_e * 4), replacement=True)
        ech_t = n_e + torch.randint(0, n_t, (RAPPEL,))
        ech = torch.cat([ech_f, ech_t])
        for d in range(0, len(ech), BATCH):
            idx = ech[d:d + BATCH]
            logits = cand(Xall[idx])
            l = sum(perte(logits[:, j, :], Yall[idx][:, j]) for j in range(3)).mean()
            opt.zero_grad()
            l.backward()
            opt.step()
        cand.eval()
        m = evaluer(cand, test)
        courbe.append({"epoque": e, "justes": m["justes"], "taux": m["taux"],
                       "perte": round(float(l.detach()), 4)})
        # Un etat n'est candidat que s'il ne baisse pas le jamais-vu ; entre
        # deux etats qui le tiennent, on garde celui qui corrige le plus de
        # fautes. Le dernier mot revient au plancher, jamais a la perte.
        if m["taux"] >= avant["taux"]:
            k = justes(cand, fautes)
            if k > meilleur["corriges"]:
                meilleur = {"etat": {kk: vv.clone() for kk, vv in cand.state_dict().items()},
                            "mesure": m, "epoque": e, "corriges": k}
        print("[poids] epoque %d : test jamais vu %d/%d = %.1f %% | fautes corrigees %d/%d"
              % (e, m["justes"], m["n"], 100 * m["taux"],
                 justes(cand, fautes), len(fautes)), flush=True)
    cand.load_state_dict(meilleur["etat"])
    cand.eval()
    apres = meilleur["mesure"]
    corriger = meilleur["corriges"]
    accepte = corriger > 0 and apres["taux"] >= avant["taux"]
    out = {"schema": "numenia.s33.poids/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("P3 : la tete reentrainee sur ses propres fautes (priorite x%d), "
                      "ecrite SEULEMENT si le test jamais vu ne baisse pas" % REPETITION_FAUTE),
           "monde_des_fautes": {"graine": GRAINE_FAUTES, "n": len(monde),
                                "disjoint": "entrainement 3001 et test 4000"},
           "fautes": len(fautes), "fautes_corrigees": corriger,
           "repetition_faute": REPETITION_FAUTE, "rappel": RAPPEL,
           "epoques": int(epoques), "lr": LR, "courbe": courbe,
           "meilleure_epoque": meilleur["epoque"],
           "avant": avant, "apres": apres, "accepte": bool(accepte),
           "secondes": round(time.perf_counter() - t0, 1),
           "verdict": ("tete renforcee : %d/%d fautes corrigees, jamais-vu %d/%d -> %d/%d "
                       "(plancher tenu)"
                       % (corriger, len(fautes), avant["justes"], avant["n"],
                          apres["justes"], apres["n"])) if accepte else
                      ("renfort REFUSE : %d/%d -> %d/%d, %d/%d fautes corrigees "
                       "(la garde anti-regression tient : les poids ne sont pas ecrits)"
                       % (avant["justes"], avant["n"], apres["justes"], apres["n"],
                          corriger, len(fautes)))}
    if accepte:
        if not AVANT.exists():
            torch.save({"etat": tete.state_dict(), "parametres": tete.parametres,
                        "quand": time.strftime("%Y-%m-%dT%H:%M:%S")}, AVANT)
        torch.save({"etat": cand.state_dict(), "parametres": cand.parametres}, MODEL)
        out["ecrit"] = str(MODEL.relative_to(ROOT))
        out["avant_sauvegarde"] = str(AVANT.relative_to(ROOT))
    write_json(RAPPORT, out)
    return out


if __name__ == "__main__":
    o = renforcer()
    print("[poids] %s" % o["verdict"])
