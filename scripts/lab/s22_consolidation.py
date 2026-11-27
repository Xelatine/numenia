#!/usr/bin/env python3
"""S22 phase 3 -- LA CONSOLIDATION (K1, K2, K3, K4).

Le fait de S21 : une transcription est un instantane. La fumee de cinq pas avait
fait tomber A de 66,8 a 23,4. Un 100 % qui fond a la premiere vie ne vaut rien.

L'organe biologique existe deja dans le projet et n'a jamais servi a ca : la
region lente (plasticite structurale) contre la region rapide (copie). Le
cerveau a deux vitesses ; la consolidation consiste a proteger ce qui vient
d'etre pose pendant que le reste apprend autour (CLS : l'hippocampe tient le
nouveau, le neocortex l'integre lentement).

Ce qui est protege, et c'est une variable NOUVELLE (pas la double plasticite D2,
refusee trois fois) :

  * les ARETES PORTANTES -- les synapses qui touchent les noeuds ecrits par la
    transcription : gradient nul pendant N pas, puis relachement progressif ;
  * la LECTURE -- la tete resolue est gelee pendant N pas (une tete qui bouge
    pendant que ses entrees bougent ne mesure rien).

Deux bras, une seule variable :

  nu        la vie de S21 (buffer episodique, rejeu 0,25), rien de protege ;
  protege   la meme vie, mais le pose est protege puis relache (600 pas de
            protection, relachement lineaire de 600 a 900).

Le juge est relance a 0, 100, 300, 600 et 900 pas. On publie DEUX courbes :
celle du cerveau hybride (circuits + regle + tete, qui vaut 100 % au depart) et
celle du cerveau PLASTIQUE seul (la tete, circuits debranches). La premiere dit
ce que porte l'ecrit ; la seconde dit ce que la vie peut dissoudre -- et c'est
la seule qui puisse echouer.

    python scripts/lab/s22_consolidation.py --reinit
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                        # noqa: E402
from repaired_mycelia import save_brain, train_repaired                  # noqa: E402
from s18_echelle import S18, Corpus18, tenir                             # noqa: E402
from s21_vivant import CorpusVivant, charger_transcrit                   # noqa: E402
from s22_moteur import (BanqueCircuits, CerveauHybride, MoteurArithmetique,  # noqa: E402
                        juger_faits, tete_par_lot)

LAB = ROOT / "data" / "lab"
S21 = LAB / "s21"
S22 = LAB / "s22"
STEPS = 900
PROTEGE_JUSQUA = 600
LR = 2e-3
BATCH = 16
SONDE = 800


def aretes_portantes(brain, seed: int) -> tuple[list[int], list[int]]:
    """Les synapses qui touchent un noeud ecrit, et les noeuds ecrits.

    La transcription ne sauve pas la liste de ses aretes : elle sauve ses noeuds
    (certificats) et son nombre d'aretes. On retrouve donc les portantes par
    adjacence aux noeuds ecrits -- et on publie le compte, jamais l'estimation.
    """
    trans = json.loads((S21 / ("transcription_seed%d.json" % seed)).read_text(encoding="utf-8"))
    noeuds = sorted({int(n) for n in trans["ecriture"]["noeud_par_bloc"].values()})
    portantes = []
    for e, (s, t) in enumerate(brain.edge_index[:, : brain.ne].t().tolist()):
        if int(s) in noeuds or int(t) in noeuds:
            portantes.append(e)
    return portantes, noeuds


def echantillon(dec: list[dict], n: int, seed: int) -> list[dict]:
    """Sous-echantillon stratifie par (type, position) : la sonde de la courbe."""
    par = defaultdict(list)
    for d in dec:
        par[(d["type"], d["position"])].append(d)
    rng = random.Random(seed)
    out = []
    for cle in sorted(par):
        groupe = par[cle]
        k = max(1, int(round(len(groupe) * n / len(dec))))
        out.extend(rng.sample(groupe, min(k, len(groupe))))
    return out


@torch.no_grad()
def identite(brain, dec: list[dict]) -> dict:
    """L'identite de la tete seule, par lots de longueur egale."""
    prefixes = [tuple(d["prefixe"]) for d in dec]
    logits = tete_par_lot(brain, prefixes)
    ok = [int(l.argmax()) == int(d["token"]) for l, d in zip(logits, dec)]
    par_type = defaultdict(list)
    for k, d in enumerate(dec):
        par_type["%s/%d" % (d["type"], d["position"])].append(ok[k])
    return {"n": len(dec), "identiques": sum(ok),
            "taux": round(sum(ok) / max(1, len(ok)), 4),
            "par_type": {k: round(sum(v) / len(v), 4) for k, v in sorted(par_type.items())}}


def sonde(brain, hybride, faits, dec_sonde) -> dict:
    t0 = time.perf_counter()
    plat = identite(brain, dec_sonde)
    faits_m = juger_faits(hybride, faits)
    return {"identite_plastique": plat,
            "faits_tete": faits_m["tete"]["top1"],
            "faits_circuits": faits_m["circuits"]["top1"],
            "faits_regle": faits_m["regle_d_abord"]["top1"],
            "par_type_regle": faits_m["regle_d_abord"]["par_type"],
            "secondes": round(time.perf_counter() - t0, 1)}


def identite_hybride(hybride, dec: list[dict]) -> dict:
    """Le juge E3 du cerveau complet : circuits, regle, puis tete.

    Aucun forward n'est evite par complaisance : une decision prise par la tete
    est calculee, une decision prise par un circuit est adressee. On publie la
    part de chacune, c'est elle qui dit ce que la vie peut dissoudre.
    """
    ok = 0
    par_source = defaultdict(int)
    par_source_ok = defaultdict(int)
    for c in dec:
        r = hybride.route(tuple(c["prefixe"]), moteur_premier=True)
        bon = int(r["token"]) == int(c["token"])
        ok += int(bon)
        par_source[r["source"]] += 1
        par_source_ok[r["source"]] += int(bon)
    return {"n": len(dec), "identiques": ok, "taux": round(ok / max(1, len(dec)), 6),
            "par_source": dict(par_source), "par_source_identiques": dict(par_source_ok)}


def main() -> None:
    ap = argparse.ArgumentParser(description="S22 : consolidation du pose")
    ap.add_argument("--bras", default="protege", choices=["nu", "protege"])
    ap.add_argument("--portee", default="pose", choices=["aretes", "pose", "complet"],
                    help="aretes = synapses seules ; pose = + organes des noeuds "
                         "ecrits (lecture libre) ; complet = + lecture gelee")
    ap.add_argument("--tag", default="", help="suffixe des fichiers de sortie")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--reset", action="store_true")
    a = ap.parse_args()

    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    chemins = json.loads((S22 / "chemins_decisions.json").read_text(encoding="utf-8"))["decisions"]
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    banque = BanqueCircuits(chemins, vocab)
    moteur = MoteurArithmetique(vocab)
    res = {"schema": "numenia.s22.consolidation/1", "bras": a.bras,
           "steps": a.steps, "portee": a.portee,
           "protections": {"aretes": True, "noeuds_ecrits": a.portee == "complet",
                           "lecture": a.portee == "complet"},
           "protege_jusqua": PROTEGE_JUSQUA, "lr": LR, "batch": BATCH,
           "vie": "CorpusVivant de S21 (buffer 64, rejeu 0,25, non varie)",
           "sonde": {"decisions": SONDE, "faits": len(faits)},
           "seeds": []}

    for seed in a.seeds:
        etiquette = ("%s_%s" % (a.bras, a.tag)) if a.tag else a.bras
        nom = S22 / ("consolid_%s_seed%d.json" % (etiquette, seed))
        if nom.exists() and not a.reset:
            ligne = json.loads(nom.read_text(encoding="utf-8"))
            res["seeds"].append(ligne)
            print("[%s seed%d] deja mesure (repris) : %s"
                  % (a.bras, seed, ligne.get("fin", {}).get("identite_plastique", {}).get("taux")),
                  flush=True)
            continue
        t0 = time.perf_counter()
        brain = charger_transcrit(seed)
        hybride = CerveauHybride(brain, banque, moteur)
        portantes, noeuds = aretes_portantes(brain, seed)
        rng = random.Random(1000 + seed)
        ordre_portantes = list(portantes)
        rng.shuffle(ordre_portantes)
        protegées = set(portantes)

        dec_sonde = echantillon(chemins, SONDE, seed)
        courbe = [{"pas": 0, **sonde(brain, hybride, faits, dec_sonde)}]
        print("[%s seed%d] pas 0 : plastique %.1f %% | faits tete A %.1f / B %.1f | %d aretes portantes sur %d"
              % (a.bras, seed, 100 * courbe[0]["identite_plastique"]["taux"],
                 100 * courbe[0]["faits_tete"].get("A", 0), 100 * courbe[0]["faits_tete"].get("B", 0),
                 len(portantes), int(brain.ne)), flush=True)

        ordre_noeuds = list(noeuds)
        etat = {"protege": a.bras == "protege", "aretes": set(portantes),
                "noeuds": set(noeuds)}
        lecture = [p for n, p in brain.named_parameters()
                   if n.startswith(("head", "read_", "fast_embed"))]

        def masque_aretes(grad):
            if not etat["aretes"]:
                return grad
            idx = torch.tensor(sorted(etat["aretes"]), dtype=torch.long)
            grad = grad.clone()
            grad[idx] = 0.0
            return grad

        def masque_noeuds(grad):
            if not etat["noeuds"]:
                return grad
            idx = torch.tensor(sorted(etat["noeuds"]), dtype=torch.long)
            grad = grad.clone()
            grad[idx] = 0.0
            return grad

        if etat["protege"] and brain._edge_mask.requires_grad:
            brain._edge_mask.register_hook(masque_aretes)
        if etat["protege"] and a.portee in ("pose", "complet"):
            from mycelia.node import COMPUTE_PARAMS
            for nom_param in COMPUTE_PARAMS + ("q_w", "q_b", "k_w", "k_b"):
                p = getattr(brain.bank, nom_param, None)
                if p is not None and p.requires_grad:
                    p.register_hook(masque_noeuds)
            if a.portee == "complet":
                for p in lecture:
                    p.requires_grad_(False)

        def on_step(br, step, x):
            if not etat["protege"]:
                return
            if step == PROTEGE_JUSQUA and a.portee == "complet":
                for p in lecture:
                    p.requires_grad_(True)
            if step >= PROTEGE_JUSQUA:
                # relachement progressif : a chaque pas, on rend une fraction
                frac = (step - PROTEGE_JUSQUA) / max(1, a.steps - PROTEGE_JUSQUA)
                garder_a = int(round(len(ordre_portantes) * (1.0 - frac)))
                garder_n = int(round(len(ordre_noeuds) * (1.0 - frac)))
                etat["aretes"] = set(ordre_portantes[:garder_a])
                etat["noeuds"] = set(ordre_noeuds[:garder_n])

        corpus = CorpusVivant(S18 / "professeur.json", seed=seed, rejeu=0.25, varier=False)
        points = {100, 300, 600, 900}
        if a.steps not in points:
            points.add(a.steps)

        def sonde_mi_parcours(br, step, x):
            if step in points:
                courbe.append({"pas": step,
                               **sonde(br, CerveauHybride(br, banque, moteur),
                                       faits, dec_sonde)})
                print("     pas %3d : plastique %.1f %% | faits tete A %.1f / B %.1f / C %.1f"
                      % (step, 100 * courbe[-1]["identite_plastique"]["taux"],
                         100 * courbe[-1]["faits_tete"].get("A", 0),
                         100 * courbe[-1]["faits_tete"].get("B", 0),
                         100 * courbe[-1]["faits_tete"].get("C", 0)), flush=True)
            on_step(br, step, x)

        entraine = train_repaired(
            brain, corpus, a.steps, lr=LR, batch=BATCH, seed=seed,
            log_every=100, lifecycle_every=100, weight_decay=0.01,
            restore_best=False, teacher=None, on_step=sonde_mi_parcours,
        )
        brain = entraine["brain"]
        hybride_fin = CerveauHybride(brain, banque, moteur)
        fin = sonde(brain, hybride_fin, faits, chemins)
        fin["identite_hybride"] = identite_hybride(
            CerveauHybride(brain, banque, moteur), chemins)
        ligne = {
            "seed": seed, "noeuds_ecrits": len(noeuds), "aretes_portantes": len(portantes),
            "courbe": courbe, "fin": fin,
            "entrainement": {"final_val": entraine["final_val"],
                             "aretes": int(entraine["edges"]),
                             "edge_deaths": entraine["edge_deaths"],
                             "births": entraine["births"],
                             "perturbations": corpus.perturbations},
            "secondes": round(time.perf_counter() - t0, 1),
        }
        save_brain(S22 / ("consolid_%s_seed%d.pt" % (etiquette, seed)), brain, step=a.steps,
                   extra={"type": "brain", "canal": "S22 consolidation " + a.bras, "seed": seed})
        res["seeds"].append(ligne)
        write_json(nom, ligne)
        print("[%s seed%d] fin : plastique %.1f %% (pas 0 : %.1f) | hybride 16 357 : %.4f | faits A %.1f / B %.1f / C %.1f | %.0f s"
              % (a.bras, seed, 100 * fin["identite_plastique"]["taux"],
                 100 * courbe[0]["identite_plastique"]["taux"],
                 fin["identite_hybride"]["taux"],
                 100 * fin["faits_regle"].get("A", 0), 100 * fin["faits_regle"].get("B", 0),
                 100 * fin["faits_regle"].get("C", 0), ligne["secondes"]), flush=True)

    def moy(court: str, cle: str):
        v = [s["fin"]["identite_plastique"][cle] for s in res["seeds"]]
        return round(sum(v) / max(1, len(v)), 4)

    res["resume"] = {
        "plastique_pas0": round(sum(s["courbe"][0]["identite_plastique"]["taux"]
                                    for s in res["seeds"]) / max(1, len(res["seeds"])), 4),
        "plastique_fin": moy("fin", "taux"),
        "hybride_fin": round(sum(s["fin"]["identite_hybride"]["taux"] for s in res["seeds"])
                             / max(1, len(res["seeds"])), 4),
        "faits_fin": {k: round(sum(s["fin"]["faits_regle"].get(k, 0) for s in res["seeds"])
                               / max(1, len(res["seeds"])), 4) for k in "ABC"},
        "courbe": {},
    }
    for pas in sorted({p["pas"] for s in res["seeds"] for p in s["courbe"]}):
        v = [next((p["identite_plastique"]["taux"] for p in s["courbe"] if p["pas"] == pas), None)
             for s in res["seeds"]]
        v = [x for x in v if x is not None]
        res["resume"]["courbe"][str(pas)] = round(sum(v) / max(1, len(v)), 4)
    retenu = res["resume"]["plastique_fin"]
    res["K3"] = {
        "critere": ">= 95 % retenu a 900 pas sur le cerveau plastique (le nu : 23,4 % a 5 pas)",
        "retenu": retenu, "atteint": retenu >= 0.95,
        "verdict": ("la consolidation tient le pose : %.1f %% retenu a 900 pas" % (100 * retenu))
                   if retenu >= 0.95 else
                   ("la consolidation ne suffit pas : %.1f %% retenu (protection de %d pas, "
                    "relachement jusqu'a %d)" % (100 * retenu, PROTEGE_JUSQUA, a.steps)),
    }
    write_json(S22 / ("consolid_%s.json" % ((a.bras + "_" + a.tag) if a.tag else a.bras)), res)
    print("[%s] plastique %.1f %% -> %.1f %% | hybride %.4f | courbe %s"
          % (a.bras, 100 * res["resume"]["plastique_pas0"], 100 * retenu,
             res["resume"]["hybride_fin"], res["resume"]["courbe"]))


if __name__ == "__main__":
    main()
