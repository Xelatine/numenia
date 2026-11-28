#!/usr/bin/env python3
"""S22 K4 -- LE REJEU VARIE : GABARIT CONTRE COPIE (D4 contre D3).

S21 avait mesure le rejeu varie sur TROIS semences et publie un signe instable :

    B (D4 - D3) : +5,8 / +1,2 / -3,5  -> moyenne +1,2, ecart-type 4,6

Trois paires ne tranchent rien. Cette session reprend la question avec un plan
apparie et une discipline de reproductibilite qui manquait :

  * UNE seule variable : ``varier``. D3 rejoue l'episode tel quel ; D4 rejoue
    le meme episode avec UN token remplace par un token ATTESTE a la meme
    position (le gabarit plutot que la copie). Meme depart, meme ordre de lots,
    meme graine de perturbation ;
  * DETERMINISME : ``torch.set_num_threads(1)`` + graines globales semees. Le
    28/11/2026, deux runs identiques a 8 threads donnaient 2,4533 et 2,6328
    (reductions paralleles non associatives) ; a 1 thread ils donnent le meme
    flottant au bit pres. Sans cela, « l'instabilite du signe » mesure en partie
    le bruit de la machine, pas la vie ;
  * PLAN APPARIE : chaque semence produit une paire (D3, D4). L'analyse porte
    sur les differences appariEes, pas sur deux moyennes independantes ;
  * JUGES : identite plastique sur la sonde stratifiee de K3 (792 decisions),
    faits A/B/C (2 400), et le juge E3 complet (16 357) a 900 pas.

Le critere de D4 est ecrit d'avance (S21) : B doit monter SANS que A baisse.
On ajoute ici ce que K4 doit trancher : la RETENTION DU POSE (identite au
professeur a 900 pas) -- rejouer le gabarit sauve-t-il mieux la copie que
rejouer la copie ?

Verdict, regle pre-enregistree (avant de voir les donnees) :

  gabarit         IC95 de la difference appariee entierement > 0, A et B non
                  degrades (borne basse > -1 pt) ;
  copie           IC95 entierement < 0 ;
  equivalent      IC95 entierement dans [-2, +2] pts : l'ecart est borne, le
                  rejeu varie n'est pas un levier ;
  indistinguable  sinon : on publie la borne au lieu de conclure.

    python scripts/lab/s22_rejeu.py --bras D3 --seeds 1 2 3
    python scripts/lab/s22_rejeu.py --verdict
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                      # noqa: E402
from repaired_mycelia import save_brain, train_repaired                # noqa: E402
from s18_echelle import S18                                            # noqa: E402
from s21_vivant import CorpusVivant, charger_transcrit                 # noqa: E402
from s22_consolidation import SONDE, echantillon, identite             # noqa: E402
from s22_consolidation import identite_hybride                         # noqa: E402
from s22_moteur import (BanqueCircuits, CerveauHybride,                # noqa: E402
                        MoteurArithmetique, juger_faits)

LAB = ROOT / "data" / "lab"
S21 = LAB / "s21"
S22 = LAB / "s22"

STEPS = 900
LR = 2e-3
BATCH = 16
REJEU = 0.25

T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
        7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
        13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101,
        19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064,
        25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042}


def t975(df: int) -> float:
    """Quantile 0,975 de Student (table exacte jusqu'a 30, puis 1,96)."""
    if df in T975:
        return T975[df]
    return 1.96 + 2.4 / max(1, df)


class CorpusK4(CorpusVivant):
    """La vie de S21, mais la derive (D4) tire sur un flux de hasard a part.

    Dans `CorpusVivant`, `_perturber` consomme le meme generateur que le tirage
    des fenetres rejouees : en D4, les fenetres rejouees ne seraient plus les
    memes qu'en D3, et la difference mesurerait deux choses a la fois. Ici le
    flux du rejeu est identique dans les deux bras ; seule la valeur du token
    derive change. C'est la seule maniere de dire « une variable a la fois ».
    """

    def __init__(self, chemin, seed: int = 1, memoire: int = 64,
                 rejeu: float = REJEU, varier: bool = False) -> None:
        super().__init__(chemin, seed=seed, memoire=memoire, rejeu=rejeu, varier=varier)
        self.derive = torch.Generator().manual_seed(int(seed) + 7919)

    def _perturber(self, lot: torch.Tensor) -> torch.Tensor:
        lot = lot.clone()
        for ligne in range(lot.shape[0]):
            i = int(torch.randint(1, lot.shape[1] - 1, (1,), generator=self.derive))
            choix = self.par_position[i]
            j = int(torch.randint(0, len(choix), (1,), generator=self.derive))
            lot[ligne, i] = int(choix[j])
            self.perturbations += 1
        return lot


def empreinte(brain) -> str:
    h = hashlib.sha1()
    for _n, p in sorted(brain.named_parameters()):
        h.update(p.detach().cpu().numpy().tobytes())
    return h.hexdigest()[:16]


def charger_commun():
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    chemins = json.loads((S22 / "chemins_decisions.json").read_text(encoding="utf-8"))["decisions"]
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    banque = BanqueCircuits(chemins, vocab)
    moteur = MoteurArithmetique(vocab)
    return faits, chemins, banque, moteur


def faits_de(brain, banque, moteur, faits) -> dict:
    m = juger_faits(CerveauHybride(brain, banque, moteur), faits)
    return {"tete": m["tete"]["top1"], "circuits": m["circuits"]["top1"],
            "regle_d_abord": m["regle_d_abord"]["top1"]}


def run(bras: str, seed: int, steps: int, tag: str) -> dict:
    nom = S22 / ("rejeu_%s%s_seed%d.json" % (bras, ("_" + tag) if tag else "", seed))
    if nom.exists():
        ligne = json.loads(nom.read_text(encoding="utf-8"))
        print("[%s%s seed%d] deja mesure : retenu %.4f"
              % (bras, tag, seed, ligne["fin"]["identite_probe"]["taux"]), flush=True)
        return ligne

    faits, chemins, banque, moteur = charger_commun()
    t0 = time.perf_counter()
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)

    brain = charger_transcrit(seed)
    probe = echantillon(chemins, SONDE, seed)
    avant = {"identite_probe": identite(brain, probe),
             "faits": faits_de(brain, banque, moteur, faits),
             "empreinte": empreinte(brain)}

    corpus = CorpusK4(S18 / "professeur.json", seed=seed,
                      rejeu=REJEU, varier=(bras == "D4"))
    t_train = time.perf_counter()
    entraine = train_repaired(
        brain, corpus, steps, lr=LR, batch=BATCH, seed=seed,
        log_every=100, lifecycle_every=100, weight_decay=0.01,
        restore_best=False, teacher=None,
    )
    secondes_train = round(time.perf_counter() - t_train, 1)
    brain = entraine["brain"]

    t_juge = time.perf_counter()
    fin = {"identite_probe": identite(brain, probe),
           "faits": faits_de(brain, banque, moteur, faits),
           "empreinte": empreinte(brain)}
    fin["identite_hybride"] = identite_hybride(
        CerveauHybride(brain, banque, moteur), chemins)
    secondes_juge = round(time.perf_counter() - t_juge, 1)

    ligne = {
        "seed": seed, "bras": bras, "steps": steps, "rejeu": REJEU,
        "threads": int(torch.get_num_threads()),
        "varier": bras == "D4",
        "avant": avant, "fin": fin,
        "corpus": {"perturbations": corpus.perturbations,
                   "memoire": len(corpus.memoire)},
        "entrainement": {"final_val": entraine["final_val"],
                         "aretes": int(entraine["edges"]),
                         "edge_deaths": entraine["edge_deaths"],
                         "births": entraine["births"]},
        "secondes": round(time.perf_counter() - t0, 1),
        "secondes_entrainement": secondes_train, "secondes_juge": secondes_juge,
    }
    save_brain(S22 / ("rejeu_%s%s_seed%d.pt" % (bras, ("_" + tag) if tag else "", seed)),
               brain, step=steps,
               extra={"type": "brain", "canal": "S22 rejeu " + bras, "seed": seed})
    write_json(nom, ligne)
    print("[%s%s seed%d] retenu %.1f %% | faits A %.1f / B %.1f / C %.1f | hybride %.4f | %.0f s"
          % (bras, tag, seed, 100 * fin["identite_probe"]["taux"],
             100 * fin["faits"]["regle_d_abord"].get("A", 0),
             100 * fin["faits"]["regle_d_abord"].get("B", 0),
             100 * fin["faits"]["regle_d_abord"].get("C", 0),
             fin["identite_hybride"]["taux"], ligne["secondes"]), flush=True)
    return ligne


def charger_paires(tag: str) -> list[dict]:
    out = []
    for f in sorted(S22.glob("rejeu_D3%s_seed*.json" % (("_" + tag) if tag else ""))):
        seed = int(f.stem.split("_seed")[-1])
        f4 = S22 / ("rejeu_D4%s_seed%d.json" % (("_" + tag) if tag else "", seed))
        if not f4.exists():
            continue
        out.append({"seed": seed,
                    "D3": json.loads(f.read_text(encoding="utf-8")),
                    "D4": json.loads(f4.read_text(encoding="utf-8"))})
    return out


def resume(diffs: list[float], rng: random.Random) -> dict:
    n = len(diffs)
    m = statistics.fmean(diffs)
    s = statistics.stdev(diffs) if n > 1 else 0.0
    se = s / math.sqrt(n) if n else 0.0
    demi = t975(n - 1) * se if n > 1 else float("inf")
    positifs = sum(1 for d in diffs if d > 0)
    # test du signe exact, bilaterale
    k = max(positifs, n - positifs)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / (2 ** n))
    boot = []
    for _ in range(4000):
        ech = [diffs[rng.randrange(n)] for _ in range(n)]
        boot.append(statistics.fmean(ech))
    boot.sort()
    return {"n": n, "moyenne": round(m, 4), "ecart_type": round(s, 4),
            "se": round(se, 4), "ic95": [round(m - demi, 4), round(m + demi, 4)],
            "demi_largeur": round(demi, 4),
            "positives": positifs, "negatives": n - positifs, "signe_p": round(p, 4),
            "bootstrap_ic95": [round(boot[int(0.025 * len(boot))], 4),
                               round(boot[int(0.975 * len(boot))], 4)],
            "valeurs": [round(d, 4) for d in diffs]}


def verdict(tag: str) -> dict:
    paires = charger_paires(tag)
    if len(paires) < 3:
        raise SystemExit("moins de 3 paires : rien a trancher (%d)" % len(paires))
    rng = random.Random(20261128)

    def delta(cle, zone=None, sous="regle_d_abord"):
        """D4 - D3, en points, pour chaque paire."""
        out = []
        for p in paires:
            a = p["D3"]["fin"][cle]
            b = p["D4"]["fin"][cle]
            if zone is None:
                a, b = a["taux"], b["taux"]
            else:
                a = a[sous].get(zone, 0.0)
                b = b[sous].get(zone, 0.0)
            out.append(100 * (b - a))
        return out

    retention = resume(delta("identite_probe"), rng)
    # les zones se lisent sur la TETE : la route hybride (circuits + regle)
    # repond la meme chose a tous les pas, elle ne mesure pas la vie.
    zone_a = resume(delta("faits", "A", sous="tete"), rng)
    zone_b = resume(delta("faits", "B", sous="tete"), rng)
    zone_c = resume(delta("faits", "C", sous="tete"), rng)

    bas, haut = retention["ic95"]
    b_bas, _ = zone_b["ic95"]
    a_bas, _ = zone_a["ic95"]
    if bas > 0 and a_bas >= -1.0 and b_bas >= -1.0:
        nom = "gabarit"
        phrase = ("le rejeu varie (gabarit) retient plus que le rejeu identique (copie) : "
                  "+%.2f pt [%.2f, %.2f], A et B non degrades." % (retention["moyenne"], bas, haut))
    elif haut < 0:
        nom = "copie"
        phrase = ("le rejeu identique (copie) retient plus que le rejeu varie (gabarit) : "
                  "%.2f pt [%.2f, %.2f]." % (retention["moyenne"], bas, haut))
    elif bas >= -2.0 and haut <= 2.0:
        nom = "equivalent"
        phrase = ("aucun avantage du gabarit : ecart de retention %.2f pt, IC95 [%.2f, %.2f], "
                  "entierement dans +/-2 pts -- le rejeu varie n'est pas un levier pour cette "
                  "anatomie." % (retention["moyenne"], bas, haut))
    else:
        nom = "indistinguable"
        phrase = ("le signe reste non conclu a %d paires : ecart %.2f pt, IC95 [%.2f, %.2f] ; "
                  "tout avantage du gabarit est borne par %.2f pt."
                  % (retention["n"], retention["moyenne"], bas, haut, max(abs(bas), abs(haut))))

    retenues = {"D3": [100 * p["D3"]["fin"]["identite_probe"]["taux"] for p in paires],
                "D4": [100 * p["D4"]["fin"]["identite_probe"]["taux"] for p in paires]}
    res = {"schema": "numenia.s22.rejeu/1", "paires": len(paires),
           "seeds": [p["seed"] for p in paires],
           "variable": "varier (D4 derive un token du rejeu ; D3 le rejoue tel quel)",
           "protocole": {"steps": STEPS, "lr": LR, "batch": BATCH, "rejeu": REJEU,
                         "threads": 1, "germes": "torch/random/numpy semes par semence"},
           "retenu": {"D3": round(statistics.fmean(retenues["D3"]), 4),
                      "D4": round(statistics.fmean(retenues["D4"]), 4),
                      "par_semence": {"D3": [round(x, 2) for x in retenues["D3"]],
                                      "D4": [round(x, 2) for x in retenues["D4"]]}},
           "delta_retention": retention, "delta_A_tete": zone_a, "delta_B_tete": zone_b,
           "delta_C_tete": zone_c,
           "hybride_900": {"D3": [p["D3"]["fin"]["identite_hybride"]["taux"] for p in paires],
                           "D4": [p["D4"]["fin"]["identite_hybride"]["taux"] for p in paires]},
           "verdict": nom, "phrase": phrase}
    write_json(S22 / ("rejeu_verdict%s.json" % (("_" + tag) if tag else "")), res)

    lignes = ["# K4 -- rejeu varie (gabarit) contre rejeu identique (copie)", "",
              "%d paires appariees, %d pas, une seule variable (`varier`)." % (len(paires), STEPS), "",
              "| | D3 (copie) | D4 (gabarit) | D4 - D3 | IC95 apparie | signe p |",
              "|---|---|---|---|---|---|",
              "| retention du pose (792) | %.2f %% | %.2f %% | %+.2f pt | [%+.2f, %+.2f] | %.3f |"
              % (res["retenu"]["D3"], res["retenu"]["D4"], retention["moyenne"],
                 bas, haut, retention["signe_p"]),
              "| faits tete A | | | %+.2f pt | [%+.2f, %+.2f] | %.3f |"
              % (zone_a["moyenne"], zone_a["ic95"][0], zone_a["ic95"][1], zone_a["signe_p"]),
              "| faits tete B | | | %+.2f pt | [%+.2f, %+.2f] | %.3f |"
              % (zone_b["moyenne"], zone_b["ic95"][0], zone_b["ic95"][1], zone_b["signe_p"]),
              "| faits tete C | | | %+.2f pt | [%+.2f, %+.2f] | %.3f |"
              % (zone_c["moyenne"], zone_c["ic95"][0], zone_c["ic95"][1], zone_c["signe_p"]),
              "", "Negatif : %d / %d paires (test du signe exact, p = %.3f)."
              % (retention["negatives"], retention["n"], retention["signe_p"]),
              "**Verdict : %s.** %s" % (nom, phrase),
              "", "Ecart-type apparie de la retention : %.2f pt ; demi-largeur %.2f pt pour n=%d."
              % (retention["ecart_type"], retention["demi_largeur"], retention["n"])]
    (S22 / ("REJEU-K4%s.md" % (("_" + tag) if tag else ""))).write_text(
        "\n".join(lignes) + "\n", encoding="utf-8")
    print("\n".join(lignes))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="S22 K4 : rejeu varie contre rejeu identique")
    ap.add_argument("--bras", default="D3", choices=["D3", "D4"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--tag", default="")
    ap.add_argument("--verdict", action="store_true")
    a = ap.parse_args()
    if a.verdict:
        verdict(a.tag)
        return
    for seed in a.seeds:
        run(a.bras, seed, a.steps, a.tag)


if __name__ == "__main__":
    main()
