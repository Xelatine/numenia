#!/usr/bin/env python3
"""S19/S20 phase 2 -- LES MECANISMES BIOLOGIQUES, UN PAR UN (D7 : l'ordre est la loi).

Chaque bras ne change QU'UNE variable par rapport au receveur plat de S18
(64 noeuds, 600 aretes, 900 pas, professeur oracle, arret="aucun", 3 semences,
memes zones A/B/C, memes faits). Le temoin est exactement la recette S18 : ses
trois cerveaux sont deja sur le disque, ils ne sont pas repayes.

Bras disponibles :

  plat   le temoin (relu de data/lab/s18, aucun entrainement)
  D2     la double plasticite : chaque arete porte un USAGE (moyenne mobile de
         son gradient). Une arete tres sollicitee se consolide (plasticite
         -> plancher), une arete rare reste plastique. C'est la solution
         biologique au compromis stabilite/plasticite -- la loi 6 de S15
         ("arret") est remplacee par un cout, pas par une regle globale.

Pourquoi ce bras et pas un autre d'abord : D7 impose D2 seul avant D3+D4, D1
et D5. Un mecanisme non mesure seul ne peut pas etre attribue.

    python scripts/lab/s19_mecanismes.py --bras D2 --seeds 1 2 3
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

import torch  # noqa: E402

from lab_common import write_json  # noqa: E402
import s15_vie as V  # noqa: E402
from s18_echelle import S18, Corpus18, construire, tenir  # noqa: E402
from repaired_mycelia import load_brain, save_brain  # noqa: E402

OUT = ROOT / "data" / "lab" / "s19"
OUT.mkdir(parents=True, exist_ok=True)
STEPS = 900


class DoublePlasticite:
    """D2 : l'usage d'une arete decide de sa plasticite (une seule variable).

    ``usage`` est une moyenne mobile du |gradient| de l'arete. La plasticite
    appliquee au pas suivant est

        plast = plancher + (1 - plancher) / (1 + usage / moyenne(usage))

    donc : arete jamais sollicitee -> 1 (libre), arete moyenne -> ~0.5,
    arete tres sollicitee -> plancher (consolidee). Rien d'autre ne change :
    ni le taux d'apprentissage global, ni la perte, ni le corpus.
    """

    def __init__(self, brain, plancher: float = 0.05, decay: float = 0.99) -> None:
        self.p = brain._edge_mask
        self.usage = torch.zeros_like(self.p)
        self.g = None
        self.plancher = float(plancher)
        self.decay = float(decay)
        self.appels = 0
        self.passes = 0
        self.handler = self.p.register_hook(self._hook)

    def _hook(self, grad):
        self.appels += 1
        self.g = grad.detach().abs()
        moyenne = float(self.usage.mean()) + 1e-12
        plast = self.plancher + (1.0 - self.plancher) / (1.0 + self.usage / moyenne)
        return grad * plast

    def pas(self) -> None:
        if self.g is None:
            return
        self.passes += 1
        self.usage = self.decay * self.usage + self.g
        self.g = None

    def etat(self) -> dict:
        moyenne = float(self.usage.mean()) + 1e-12
        plast = self.plancher + (1.0 - self.plancher) / (1.0 + self.usage / moyenne)
        return {"appels": self.appels, "pas": self.passes,
                "consolidees": int((plast < 0.5).sum()),
                "aretes": int(plast.numel()),
                "plasticite_moyenne": round(float(plast.mean()), 4),
                "plasticite_min": round(float(plast.min()), 4),
                "plasticite_max": round(float(plast.max()), 4)}


def main() -> None:
    ap = argparse.ArgumentParser(description="S19 : un mecanisme a la fois")
    ap.add_argument("--bras", default="D2", choices=["plat", "D2"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--plancher", type=float, default=0.05)
    ap.add_argument("--tag", default=None,
                    help="etiquette de sortie ; par defaut le bras, ou D2_p<plancher> "
                         "des que le plancher n'est plus 0,05 (une variante = une variable)")
    a = ap.parse_args()

    tag = a.tag
    if tag is None:
        tag = a.bras
        if a.bras == "D2" and abs(a.plancher - 0.05) > 1e-12:
            tag = "D2_p" + ("%g" % a.plancher).replace(".", "")

    prof = S18 / "professeur.json"
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    corpus = Corpus18(prof)
    res = {"schema": "numenia.s19.mecanismes/1", "bras": a.bras, "tag": tag, "steps": a.steps,
           "temoin": "receveur plat S18 (cerveau_s18_seedN.pt, meme recette)",
           "faits": len(faits), "seeds": []}
    if a.bras == "D2":
        res["plancher"] = a.plancher

    for seed in a.seeds:
        deja = OUT / ("%s_seed%d.json" % (tag, seed))
        if deja.exists():
            ligne = json.loads(deja.read_text(encoding="utf-8"))
            res["seeds"].append(ligne)
            print("[%s seed%d] deja mesure : %s (repris)"
                  % (tag, seed, ligne.get("top1")), flush=True)
            continue
        debut = time.perf_counter()
        brain = construire(corpus.vocab_size, seed)
        plast = None
        if a.bras == "D2":
            plast = DoublePlasticite(brain, plancher=a.plancher)

            def pas(_brain, _step, _x, plast=plast):
                plast.pas()

            on_step = pas
        else:
            on_step = None
        brain, trained = V.entrainer(prof, seed, a.steps, brain=brain, corpus=corpus,
                                     arret="aucun", on_step=on_step)
        nom = OUT / ("%s_seed%d.pt" % (tag, seed))
        save_brain(nom, brain, step=trained["best_step"],
                   extra={"type": "brain", "canal": "S19 " + a.bras, "seed": seed})
        mesure = tenir(load_brain(nom), faits)
        ligne = {"seed": seed, "top1": mesure["top1"], "n": mesure["n"],
                 "par_type": mesure["par_type"], "par_copie": mesure["par_copie"],
                 "secondes": round(time.perf_counter() - debut, 1),
                 "edge_deaths": trained.get("edge_deaths"), "pool": trained.get("pool")}
        if plast is not None:
            ligne["plasticite"] = plast.etat()
        res["seeds"].append(ligne)
        write_json(deja, ligne)
        print("[%s seed%d] A %.1f %% | B %.1f %% | C %.1f %% | %.0f s%s"
              % (tag, seed, 100 * mesure["top1"].get("A", 0),
                 100 * mesure["top1"].get("B", 0), 100 * mesure["top1"].get("C", 0),
                 ligne["secondes"],
                 "" if plast is None else " | consolidees %d/%d"
                 % (plast.etat()["consolidees"], plast.etat()["aretes"])), flush=True)

    def moy(cle, zone):
        v = [s["top1"].get(zone, 0) for s in res["seeds"]]
        return round(sum(v) / len(v), 4) if v else 0.0

    res["resume"] = {"zone_a": moy("top1", "A"), "zone_b": moy("top1", "B"),
                     "zone_c": moy("top1", "C")}
    res["resume"]["ecart_a_b"] = round(res["resume"]["zone_a"] - res["resume"]["zone_b"], 4)
    write_json(OUT / ("%s.json" % tag), res)
    print("[%s] A %.1f %% | B %.1f %% | C %.1f %% | ecart %.1f pts"
          % (tag, 100 * res["resume"]["zone_a"], 100 * res["resume"]["zone_b"],
             100 * res["resume"]["zone_c"], 100 * res["resume"]["ecart_a_b"]))


if __name__ == "__main__":
    main()
