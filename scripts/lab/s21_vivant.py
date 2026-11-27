#!/usr/bin/env python3
"""S21 phase 2 -- LE VIVANT SUR LE TRANSCRIT : D3 puis D4 (ordre de D7).

Trois bras, une variable entre chacun :

  statique  le cerveau transcrit de P4, non entraine : c'est le temoin de la
            phase 2 (la transcription ecrite vaut ce qu'elle vaut, mesuree) ;
  D3        le MEME cerveau, entraine 900 pas, avec un BUFFER EPISODIQUE : la
            region rapide garde les dernieres fenetres vues et une part du lot
            de chaque pas est rejouee depuis ce buffer (le corpus externe n'est
            plus la seule source). Rien d'autre ne change ;
  D4        D3, mais le rejeu est GENERATIF : chaque fenetre rejouee est
            derivee (un token remplace par un token atteste a la meme position).
            Le rejeu identique (D3) et le rejeu varie (D4) ne different que par
            cette variation : la difference entre les deux EST la mesure de
            « rejouer la regle plutot que l'episode ».

Le critere de D4 est ecrit d'avance : la zone B doit monter sans que la zone A
baisse. Un bras qui monte B en baissant A recite autre chose, il ne comprend
pas.

    python scripts/lab/s21_vivant.py --bras statique --seeds 1 2 3
    python scripts/lab/s21_vivant.py --bras D3 --seeds 1 2 3
    python scripts/lab/s21_vivant.py --bras D4 --seeds 1 2 3
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                  # noqa: E402
from repaired_mycelia import save_brain, train_repaired            # noqa: E402
from s18_echelle import S18, Corpus18, tenir                       # noqa: E402
from translateur import CerveauTranscrit, S21                      # noqa: E402

STEPS = 900
BATCH = 16
LR = 2e-3
REJEU = 0.25


def charger_transcrit(seed: int) -> CerveauTranscrit:
    """Reconstruit le cerveau transcrit depuis son fichier (classe dediee)."""
    blob = torch.load(str(S21 / ("transcrit_seed%d.pt" % seed)), weights_only=False)
    brain = CerveauTranscrit(**blob["config"])
    brain.load_state_dict(blob["state_dict"])
    brain.ne = int(blob.get("ne", brain.ne))
    brain._rebuild_edge_keys()
    brain.eval()
    return brain


class CorpusVivant(Corpus18):
    """Le corpus S18 + un buffer interne : la region rapide garde ce qu'elle voit.

    ``varier=False`` rejoue l'episode tel quel (D3) ; ``varier=True`` le derive
    (D4). La derivation est volontairement pauvre : un seul token change, et il
    est remplace par un token ATTESTE a la meme position dans le corpus. On ne
    fabrique pas de phrase, on deplace un mot dans un gabarit connu.
    """

    def __init__(self, chemin, seed: int = 1, memoire: int = 64,
                 rejeu: float = REJEU, varier: bool = False) -> None:
        super().__init__(chemin)
        self.memoire: deque = deque(maxlen=int(memoire))
        self.rejeu = float(rejeu)
        self.varier = bool(varier)
        self.generateur = torch.Generator().manual_seed(int(seed))
        self.par_position = defaultdict(list)
        for row in self.train.tolist():
            for i, t in enumerate(row):
                self.par_position[i].append(t)
        self.perturbations = 0

    def _perturber(self, lot: torch.Tensor) -> torch.Tensor:
        lot = lot.clone()
        for ligne in range(lot.shape[0]):
            i = int(torch.randint(1, lot.shape[1] - 1, (1,), generator=self.generateur))
            choix = self.par_position[i]
            j = int(torch.randint(0, len(choix), (1,), generator=self.generateur))
            lot[ligne, i] = int(choix[j])
            self.perturbations += 1
        return lot

    def batch(self, size: int, split: str = "train", generator=None):
        x, _y = super().batch(size, split, generator)
        for row in x:
            self.memoire.append(row.clone())
        k = int(round(self.rejeu * size))
        if k > 0 and len(self.memoire) > 1:
            idx = torch.randint(0, len(self.memoire), (k,), generator=self.generateur)
            rej = torch.stack([self.memoire[int(i)] for i in idx])
            if self.varier:
                rej = self._perturber(rej)
            x = torch.cat([x[: size - k], rej], 0)
        return x, x


def mesure(brain, faits) -> dict:
    m = tenir(brain, faits)
    return {"top1": m["top1"], "n": m["n"], "par_type": m["par_type"],
            "par_copie": m["par_copie"], "erreurs": m["erreurs"][:6]}


def main() -> None:
    ap = argparse.ArgumentParser(description="S21 phase 2 : le vivant sur le transcrit")
    ap.add_argument("--bras", default="statique", choices=["statique", "D3", "D4"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--rejeu", type=float, default=REJEU)
    a = ap.parse_args()

    prof = S18 / "professeur.json"
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    res = {"schema": "numenia.s21.vivant/1", "bras": a.bras, "steps": a.steps,
           "rejeu": a.rejeu, "corpus": "Corpus18 (fenetres S18)",
           "temoin": "transcrit statique de P4 (non entraine)", "seeds": []}

    for seed in a.seeds:
        deja = S21 / ("vivant_%s_seed%d.json" % (a.bras, seed))
        if deja.exists():
            ligne = json.loads(deja.read_text(encoding="utf-8"))
            res["seeds"].append(ligne)
            print("[%s seed%d] deja mesure : %s (repris)"
                  % (a.bras, seed, ligne["top1"]), flush=True)
            continue
        debut = time.perf_counter()
        brain = charger_transcrit(seed)
        entraine = None
        corpus = None
        if a.bras != "statique":
            corpus = CorpusVivant(prof, seed=seed, rejeu=a.rejeu, varier=(a.bras == "D4"))
            entraine = train_repaired(
                brain, corpus, a.steps, lr=LR, batch=BATCH, seed=seed,
                log_every=200, lifecycle_every=100, weight_decay=0.01,
                restore_best=False, teacher=None,
            )
            brain = entraine["brain"]
        m = mesure(brain, faits)
        nom = S21 / ("vivant_%s_seed%d.pt" % (a.bras, seed))
        save_brain(nom, brain, step=(0 if entraine is None else a.steps),
                   extra={"type": "brain", "canal": "S21 vivant " + a.bras, "seed": seed})
        ligne = {"seed": seed, "top1": m["top1"], "n": m["n"],
                 "par_type": m["par_type"], "par_copie": m["par_copie"],
                 "erreurs": m["erreurs"], "pool": int(brain.n_nodes),
                 "aretes": int(brain.ne),
                 "secondes": round(time.perf_counter() - debut, 1)}
        if entraine is not None:
            ligne["entrainement"] = {
                "final_val": entraine["final_val"], "best_val": entraine["best_val"],
                "edge_deaths": entraine["edge_deaths"], "births": entraine["births"],
                "perturbations": (corpus.perturbations if corpus else 0),
                "memoire": len(corpus.memoire) if corpus else 0,
                "courbe": entraine["curve"][-3:],
            }
        res["seeds"].append(ligne)
        write_json(deja, ligne)
        print("[%s seed%d] A %.1f %% | B %.1f %% | C %.1f %% | %.0f s%s"
              % (a.bras, seed, 100 * m["top1"].get("A", 0), 100 * m["top1"].get("B", 0),
                 100 * m["top1"].get("C", 0), ligne["secondes"],
                 "" if entraine is None else
                 " | aretes %d | perturbations %d" % (ligne["aretes"],
                                                      ligne["entrainement"]["perturbations"])),
              flush=True)

    def moy(zone):
        v = [s["top1"].get(zone, 0) for s in res["seeds"]]
        return round(sum(v) / len(v), 4) if v else 0.0

    res["resume"] = {z: moy(z) for z in ("A", "B", "C")}
    res["resume"]["ecart_a_b"] = round(res["resume"]["A"] - res["resume"]["B"], 4)
    write_json(S21 / ("vivant_%s.json" % a.bras), res)
    print("[%s] A %.1f %% | B %.1f %% | C %.1f %% | ecart %.1f pts"
          % (a.bras, 100 * res["resume"]["A"], 100 * res["resume"]["B"],
             100 * res["resume"]["C"], 100 * res["resume"]["ecart_a_b"]))


if __name__ == "__main__":
    main()
