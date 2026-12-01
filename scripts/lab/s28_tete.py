#!/usr/bin/env python3
"""S28 voie C -- LA CONSOLIDATION : l'addition dans les poids, prouvee sur 1 000.

C1  la voie C est la seule qui vise une intelligence PROPRE : sans maitre, sans
    fiche, la reponse sort des poids. Elle commence par UN comportement.
C2  la tete est entrainee sur 10 000 additions dont les resultats sont ceux du
    PROF (distillation de comportement : le maitre montre, la tete repete avec
    erreur corrigee). Elle est testee sur 1 000 additions JAMAIS VUES.
    Critere pose avant : >= 90 % = premier savoir dans les poids.

Ce que la tete est, exactement : un organe NEUF (embeddings de chiffres + deux
couches), pas la tete du cerveau transcrit de S21 -- celle-ci lit un vocabulaire
de mots fixes et n'a pas de chiffres. Le rapport le dit ; l'origine affichee est
« TETE » et rien d'autre.

PRECISION DE PREMISSE (publiee) : la mission cite « la preuve S22 que l'addition
dans les poids est possible ». L'archive S22 dit le contraire : l'addition y
etait une REGLE (`MoteurArithmetique`), « 0 parametre plastique », et le rapport
S22 ecrit « il n'est pas dans les poids ». C2 est donc le premier essai reel.

    python scripts/lab/s28_tete.py
"""
from __future__ import annotations

import json
import math
import random
import re
import sys
import time
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                   # noqa: E402
from s28_regles import problemes                                    # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"
MODEL = S28 / "tete_addition.pt"
RAPPORT = S28 / "tete.json"
EPOQUES = 30
BATCH = 256
LR = 2e-3


def chiffres(n: int, k: int = 3) -> list[int]:
    return [int(c) for c in str(n).zfill(k)[-k:]]


class TeteAddition(nn.Module):
    """6 chiffres en entree (a et b, poids fort en tete), 4 chiffres en sortie."""

    def __init__(self, dim: int = 16, cache: int = 256) -> None:
        super().__init__()
        self.emb = nn.Embedding(10, dim)
        self.fc1 = nn.Linear(6 * dim, cache)
        self.fc2 = nn.Linear(cache, cache)
        self.out = nn.Linear(cache, 40)
        self.parametres = sum(p.numel() for p in self.parameters())

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        e = self.emb(x).flatten(1)
        h = torch.relu(self.fc1(e))
        h = torch.relu(self.fc2(h))
        return self.out(h).view(-1, 4, 10)

    @torch.no_grad()
    def predire(self, a: int, b: int) -> int:
        x = torch.tensor([chiffres(a) + chiffres(b)], dtype=torch.long)
        d = self.forward(x).argmax(-1)[0].tolist()
        return int("".join(str(v) for v in d))

    def calculer(self, question: str) -> str | None:
        nums = [int(v) for v in re.findall(r"\d+", question)]
        if len(nums) != 2:
            return None
        return str(self.predire(nums[0], nums[1]))


def exemples() -> list[tuple[int, int, int]]:
    """Les 10 000 additions payees en B1 : le resultat est celui du professeur."""
    p = S28 / "triplets_addition.jsonl"
    out = []
    if p.exists():
        for ligne in p.read_text(encoding="utf-8").splitlines():
            if not ligne.strip():
                continue
            t = json.loads(ligne)
            m = t.get("meta") or {}
            if "a" in m and "b" in m:
                out.append((int(m["a"]), int(m["b"]), int(t["reponse"])))
    return out


def construire() -> dict:
    torch.set_num_threads(1)
    torch.manual_seed(2808)
    random.seed(2808)
    train = exemples()
    if not train:
        raise SystemExit("aucun triplet d'addition : lancer s28_triplets.py b1 --types addition")
    vues = {(a, b) for a, b, _ in train}
    exclus = {"Quel est le résultat de l'addition de %d et %d ?" % (a, b) for a, b, _ in train}
    test = problemes("addition", 1000, 4000, exclus=exclus)
    collisions = [p for p in test if (p["meta"]["a"], p["meta"]["b"]) in vues]
    if collisions:
        raise SystemExit("etancheite : %d additions de test sont dans l'entrainement"
                         % len(collisions))
    torch.manual_seed(2808)
    tete = TeteAddition()
    opt = torch.optim.Adam(tete.parameters(), lr=LR)
    perte = nn.CrossEntropyLoss(reduction="none")
    X = torch.tensor([chiffres(a) + chiffres(b) for a, b, _ in train], dtype=torch.long)
    Y = torch.tensor([chiffres(s, 4) for _, _, s in train], dtype=torch.long)
    Xt = torch.tensor([chiffres(p["meta"]["a"]) + chiffres(p["meta"]["b"]) for p in test],
                      dtype=torch.long)
    Yt = torch.tensor([int(p["attendu"]) for p in test], dtype=torch.long)
    Yt_chiffres = torch.tensor([chiffres(int(p["attendu"]), 4) for p in test],
                               dtype=torch.long)
    courbe, poids = [], torch.ones(len(train))
    t0 = time.perf_counter()
    for epoque in range(1, EPOQUES + 1):
        # repetition avec erreur corrigee : les exemples faux reviennent 4 fois
        ech = torch.multinomial(poids, len(train), replacement=True)
        tete.train()
        for d in range(0, len(ech), BATCH):
            idx = ech[d:d + BATCH]
            logits = tete(X[idx])
            l = sum(perte(logits[:, j, :], Y[idx][:, j]) for j in range(4)).mean()
            opt.zero_grad()
            l.backward()
            opt.step()
        tete.eval()
        with torch.no_grad():
            pred = tete(X).argmax(-1)
            faux = (pred != Y).any(-1)
            predt = tete(Xt)
            bons = (predt.argmax(-1)[:, 0] * 1000 + predt.argmax(-1)[:, 1] * 100
                    + predt.argmax(-1)[:, 2] * 10 + predt.argmax(-1)[:, 3])
            justes = int((bons == Yt).sum())
            exacts_chiffres = int((predt.argmax(-1) == Yt_chiffres).all(-1).sum())
        poids = torch.where(faux, torch.full_like(poids, 5.0), torch.ones_like(poids))
        courbe.append({"epoque": epoque, "justes_jamais_vus": justes,
                       "taux": round(justes / len(test), 4),
                       "exacts_chiffres": exacts_chiffres,
                       "faux_entrainement": int(faux.sum()),
                       "perte": round(float(l), 4)})
        print("[C2] epoque %2d : %4d/1000 = %5.1f %% (faux train %d, perte %.4f)"
              % (epoque, justes, 100 * justes / len(test), int(faux.sum()), float(l)),
              flush=True)
    final = courbe[-1]["taux"]
    out = {"schema": "numenia.s28.tete/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("C2 : distillation de comportement -- le PROF montre 10 000 "
                      "additions, la tete repete avec erreur corrigee, puis calcule "
                      "1 000 additions jamais vues"),
           "organe": ("tete NEUVE (embeddings de chiffres 10x16 + 2 couches de 256 + "
                      "sortie 40) : ce n'est pas la tete du cerveau transcrit S21"),
           "parametres": tete.parametres,
           "hyper": {"epoques": EPOQUES, "batch": BATCH, "lr": LR,
                     "repetition_erreur": "les exemples faux reviennent 5 fois au tirage suivant"},
           "entrainement": {"n": len(train), "source": "data/lab/s28/triplets_addition.jsonl",
                            "etiquettes": "resultats du professeur (distillation)"},
           "test": {"n": len(test), "graine": 4000, "collisions_avec_entrainement": 0},
           "courbe": courbe,
           "final": {"jamais_vues": final, "justes": courbe[-1]["justes_jamais_vus"],
                     "seuil": 0.90, "atteint": final >= 0.90,
                     "secondes": round(time.perf_counter() - t0, 1)},
           "verdict": ("premier savoir dans les poids : %d/1000" % courbe[-1]["justes_jamais_vus"])
                      if final >= 0.90 else
                      ("la tete ne generalise pas : %d/1000 (courbe publiee)"
                       % courbe[-1]["justes_jamais_vus"])}
    torch.save({"etat": tete.state_dict(), "parametres": tete.parametres}, MODEL)
    write_json(RAPPORT, out)
    print("[C2] %s" % out["verdict"])
    return out


def charger() -> TeteAddition | None:
    if not MODEL.exists():
        return None
    d = torch.load(MODEL, map_location="cpu", weights_only=True)
    tete = TeteAddition()
    tete.load_state_dict(d["etat"])
    tete.eval()
    return tete


if __name__ == "__main__":
    construire()
