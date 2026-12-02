#!/usr/bin/env python3
"""S30 H4 -- LA TETE 2 : LA SOUSTRACTION DANS LES POIDS.

La tete de S28 a appris l'addition (983/1000). La deuxieme tache est la
soustraction, avec la retenue : c'est la ou un reseau de chiffres casse, et la
courbe dira ou.

    entrainement  10 000 soustractions (a >= b, trois chiffres), etiquettes du
                  MONDE (a - b), 0 appel : l'arithmetique n'a pas besoin du maitre
    test          1 000 soustractions JAMAIS VUES (graine 4000), disjointes de
                  l'entrainement
    critere pose avant : >= 90 % ; echec publie avec la courbe, jamais cache

    python scripts/lab/s30_tete2.py
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
S30.mkdir(parents=True, exist_ok=True)
MODEL = S30 / "tete_soustraction.pt"
RAPPORT = S30 / "tete2.json"
EPOQUES, BATCH, LR = 30, 256, 2e-3


def chiffres(n: int, k: int = 3) -> list[int]:
    return [int(c) for c in str(n).zfill(k)[-k:]]


class TeteSoustraction(nn.Module):
    """6 chiffres en entree (a puis b), 3 chiffres en sortie (a - b)."""

    def __init__(self, dim: int = 16, cache: int = 256) -> None:
        super().__init__()
        self.emb = nn.Embedding(10, dim)
        self.fc1 = nn.Linear(6 * dim, cache)
        self.fc2 = nn.Linear(cache, cache)
        self.out = nn.Linear(cache, 30)
        self.parametres = sum(p.numel() for p in self.parameters())

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        e = self.emb(x).flatten(1)
        h = torch.relu(self.fc1(e))
        h = torch.relu(self.fc2(h))
        return self.out(h).view(-1, 3, 10)

    @torch.no_grad()
    def predire(self, a: int, b: int) -> int:
        x = torch.tensor([chiffres(a) + chiffres(b)], dtype=torch.long)
        d = self.forward(x).argmax(-1)[0].tolist()
        return int("".join(str(v) for v in d))

    def calculer(self, question: str) -> str | None:
        nums = [int(v) for v in re.findall(r"\d+", question)]
        if len(nums) != 2:
            return None
        a, b = nums
        n = question.lower()
        if "soustraire" in n:
            a, b = b, a
        if a < b:
            return None
        return str(self.predire(a, b))


def donnees() -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    r = random.Random(3001)
    train: list[tuple[int, int]] = []
    vus: set[tuple[int, int]] = set()
    while len(train) < 10000:
        a = r.randint(100, 999)
        b = r.randint(1, a - 1)
        if (a, b) in vus:
            continue
        vus.add((a, b))
        train.append((a, b))
    r2 = random.Random(4000)
    test: list[tuple[int, int]] = []
    while len(test) < 1000:
        a = r2.randint(100, 999)
        b = r2.randint(1, a - 1)
        if (a, b) in vus or (a, b) in test:
            continue
        test.append((a, b))
    return train, test


def construire() -> dict:
    torch.set_num_threads(1)
    torch.manual_seed(3001)
    train, test = donnees()
    collisions = len(set(train) & set(test))
    if collisions:
        raise SystemExit("etancheite : %d soustractions de test dans l'entrainement" % collisions)
    tete = TeteSoustraction()
    opt = torch.optim.Adam(tete.parameters(), lr=LR)
    perte = nn.CrossEntropyLoss(reduction="none")
    X = torch.tensor([chiffres(a) + chiffres(b) for a, b in train], dtype=torch.long)
    Y = torch.tensor([chiffres(a - b) for a, b in train], dtype=torch.long)
    Xt = torch.tensor([chiffres(a) + chiffres(b) for a, b in test], dtype=torch.long)
    Yt = torch.tensor([a - b for a, b in test], dtype=torch.long)
    courbe, poids = [], torch.ones(len(train))
    t0 = time.perf_counter()
    for epoque in range(1, EPOQUES + 1):
        ech = torch.multinomial(poids, len(train), replacement=True)
        tete.train()
        for d in range(0, len(ech), BATCH):
            idx = ech[d:d + BATCH]
            logits = tete(X[idx])
            l = sum(perte(logits[:, j, :], Y[idx][:, j]) for j in range(3)).mean()
            opt.zero_grad()
            l.backward()
            opt.step()
        tete.eval()
        with torch.no_grad():
            pred = tete(X).argmax(-1)
            faux = (pred != Y).any(-1)
            pt = tete(Xt).argmax(-1)
            vals = pt[:, 0] * 100 + pt[:, 1] * 10 + pt[:, 2]
            justes = int((vals == Yt).sum())
            exacts = int((pt == torch.tensor([chiffres(v)[:3] for v in Yt.tolist()])).all(-1).sum())
        poids = torch.where(faux, torch.full_like(poids, 5.0), torch.ones_like(poids))
        courbe.append({"epoque": epoque, "justes_jamais_vus": justes,
                       "taux": round(justes / len(test), 4),
                       "exacts_chiffres": exacts,
                       "faux_entrainement": int(faux.sum()),
                       "perte": round(float(l), 4)})
        print("[tete2] epoque %2d : %4d/1000 = %5.1f %% (faux train %d, perte %.4f)"
              % (epoque, justes, 100 * justes / len(test), int(faux.sum()), float(l)),
              flush=True)
    final = courbe[-1]["taux"]
    out = {"schema": "numenia.s30.tete2/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H4 : la soustraction dans les poids ; 10 000 soustractions "
                      "d'entrainement etiquetees par le MONDE (0 appel), 1 000 jamais vues"),
           "organe": "tete NEUVE (embeddings 10x16 + 2 couches de 256 + sortie 30)",
           "parametres": tete.parametres,
           "hyper": {"epoques": EPOQUES, "batch": BATCH, "lr": LR,
                     "repetition_erreur": "les exemples faux reviennent 5 fois"},
           "entrainement": {"n": len(train), "etiquettes": "a - b (monde), 0 appel"},
           "test": {"n": len(test), "graine": 4000, "collisions_avec_entrainement": collisions},
           "courbe": courbe,
           "final": {"jamais_vues": final, "justes": courbe[-1]["justes_jamais_vus"],
                     "seuil": 0.90, "atteint": final >= 0.90,
                     "secondes": round(time.perf_counter() - t0, 1)},
           "verdict": ("soustraction dans les poids : %d/1000"
                       % courbe[-1]["justes_jamais_vus"]) if final >= 0.90 else
                      ("la tete ne generalise pas : %d/1000 (courbe publiee)"
                       % courbe[-1]["justes_jamais_vus"])}
    torch.save({"etat": tete.state_dict(), "parametres": tete.parametres}, MODEL)
    write_json(RAPPORT, out)
    print("[tete2] %s" % out["verdict"], flush=True)
    return out


def charger():
    if not MODEL.exists():
        return None
    d = torch.load(MODEL, map_location="cpu", weights_only=True)
    tete = TeteSoustraction()
    tete.load_state_dict(d["etat"])
    tete.eval()
    return tete


if __name__ == "__main__":
    construire()
