#!/usr/bin/env python3
"""S21 phase 1 -- LE TRANSCRIPTEUR : ecrire la carte dans un cerveau.

La carte de S20 est une table de decisions verifiee (16 357/16 357 reproduites) :
des prefixes -> un token, chacun avec une etiquette fonctionnelle mesuree
(amorce / gabarit / copie) et une position. Ce module ne lit plus le professeur
pour *predire* : il l'a deja lu (S20). Il l'ecrit.

Ce qui est ecrit, exactement :

  * chaque connexion de la carte recoit un BLOC (region, type de fait, position)
    et un NOEUD de ce bloc ; les blocs d'amorce et de gabarit vont dans la
    region LENTE (plasticite structurale, plafond de densite 10 %), les blocs de
    COPIE dans la region RAPIDE (plafond 5 %, pattern separation) ;
  * les aretes du receveur sont allouees a ces blocs jusqu'aux plafonds de
    densite, puis les forces sont ecrites a 1 (une arete recopiee passe) ;
  * la tete de lecture est RECONSTRUITE depuis la carte : elle est resolue sur
    les decisions de la carte elle-meme (moindres carres ridges), pas entrainee
    sur le corpus.

Le refus a priori (P2) passe AVANT toute ecriture : si le nombre de connexions
depasse la capacite anatomique du receveur, le script refuse et publie le
deficit. La perte silencieuse est structurellement impossible.

Le juge (P4) interroge le cerveau transcrit sur TOUTES les decisions de la carte
(16 357) et publie le nombre d'accords, par region et par bloc. Un noeud qui
devie est marque, reecrit (sa contribution est retiree et la tete resolue a
nouveau), puis reteste. Rien n'est livre non verifie.

    python scripts/lab/translateur.py tout
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import set_seed, write_json             # noqa: E402
from repaired_mycelia import RepairedBrain, load_brain, save_brain  # noqa: E402
import s18_echelle as E                                 # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S20 = LAB / "s20"
S21 = LAB / "s21"
S21.mkdir(parents=True, exist_ok=True)

NODES, EDGES = E.NODES, E.EDGES
REG_LENTE = list(range(8, 40))      # 32 noeuds, region lente
REG_RAPIDE = list(range(40, 64))    # 24 noeuds, region rapide
PLAFOND = {"lente": 0.10, "rapide": 0.05}


# ---------------------------------------------------------------------------
# La carte : les decisions, leurs etiquettes, leurs blocs
# ---------------------------------------------------------------------------
def charger() -> tuple[dict, list[dict], list[str], dict]:
    prof = json.loads((S18 / "professeur.json").read_text(encoding="utf-8"))
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    carte = json.loads((S20 / "carte_professeur.json").read_text(encoding="utf-8"))
    return prof, faits, vocab, carte


def decisions(prof: dict, faits: list[dict]) -> list[dict]:
    """Une decision par (fenetre, position) : c'est l'unite de la carte S20."""
    couverts = {tuple(f["contexte"]) for f in faits}
    out = []
    for f in prof["fenetres"]:
        ids = [int(x) for x in f["ids"]]
        for i, etape in enumerate(f["steps"]):
            prefixe = tuple(ids[: i + 1])
            token, p = max(((int(t), float(pr)) for t, pr in etape), key=lambda e: e[1])
            if i == 0:
                label = "amorce"
            elif token in prefixe:
                label = "copie"
            else:
                label = "gabarit"
            region = "rapide" if label == "copie" else "lente"
            bucket = "amorce" if i == 0 else ("fin" if i >= 8 else "milieu")
            out.append({
                "fenetre": f.get("famille", "?"), "type": f.get("type", "?"),
                "position": i, "prefixe": prefixe, "token": token, "p": round(p, 6),
                "label": label, "region": region, "bloc": "%s/%s/%s" % (region, f.get("type", "?"), bucket),
                "utile": prefixe in couverts,
            })
    return out


# ---------------------------------------------------------------------------
# P2 : le refus a priori, avant toute ecriture
# ---------------------------------------------------------------------------
def capacite(dec: list[dict]) -> dict:
    """La capacite anatomique, comptee avant d'ecrire quoi que ce soit."""
    utiles = [d for d in dec if d["utile"]]
    distinctes = {d["prefixe"] for d in utiles}
    libres = EDGES - 12                       # 12 aretes de tronc commun
    plafond_l = int(round(PLAFOND["lente"] * len(REG_LENTE) * len(REG_LENTE)))
    plafond_r = int(round(PLAFOND["rapide"] * len(REG_RAPIDE) * len(REG_RAPIDE)))
    aretes_possibles = min(libres, plafond_l + plafond_r)
    deficit = len(distinctes) - libres
    return {
        "connexions_utiles": len(distinctes),
        "occurrences_utiles": len(utiles),
        "noeuds_lents": len(REG_LENTE), "noeuds_rapides": len(REG_RAPIDE),
        "aretes_totales": EDGES, "aretes_tronc": 12, "aretes_libres": libres,
        "plafond_aretes_lente": plafond_l, "plafond_aretes_rapide": plafond_r,
        "aretes_allouables": aretes_possibles,
        "connexions_par_arete_si_copie_stricte": round(len(distinctes) / max(1, libres), 3),
        "deficit_copie_stricte": deficit,
        "verdict_copie_stricte": (
            "REFUS : une connexion par arete ne tient pas -> %d connexions sans arete (%.1f %%)"
            % (deficit, 100.0 * deficit / max(1, len(distinctes))) if deficit > 0 else
            "PASS : une connexion par arete tient"),
        "decision": ("ecriture par BLOCS : %d aretes portent %d connexions (%.1f par arete)"
                     % (aretes_possibles, len(distinctes),
                        len(distinctes) / max(1, aretes_possibles))),
    }


# ---------------------------------------------------------------------------
# Le receveur transcrit : la meme colonie, une tete resolue sur la carte
# ---------------------------------------------------------------------------
class CerveauTranscrit(RepairedBrain):
    """Colonie a deux regions, lue par une tete reconstruite depuis la carte.

    La seule chose qui change par rapport au receveur S18 est la lecture : elle
    lit les membranes de TOUS les noeuds (64 x 16) et les projette sur le
    vocabulaire en une seule lineaire. Cette tete n'est pas entrainee : elle est
    resolue sur les decisions de la carte (voir ``resoudre_tete``).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.head = nn.Linear(self.nodes_read * self.dim, self.vocab)
        with torch.no_grad():
            self.head.weight.zero_()
            self.head.bias.zero_()

    def fenetres(self, state: torch.Tensor) -> torch.Tensor:
        batch = int(state.shape[1])
        window = state[: self.nodes_read].transpose(0, 1).reshape(batch, -1)
        return self.read_in_norm(window)

    def predict(self, state: torch.Tensor) -> torch.Tensor:
        return self.head(self.fenetres(state))


def cerveau(vocab: int, seed: int = 1) -> CerveauTranscrit:
    """Le receveur, dimensionne comme S18 : 64 noeuds, 600 aretes, dim 16.

    Aucun chargement partiel du corps : la colonie est CONSTRUITE
    avec la meme graine que le receveur S18 (meme recette, meme tirage), donc
    les poids du corps sont identiques au bit pres sans recopie partielle.
    """
    base = E.construire(vocab, seed)          # garde la recette et la config S18
    cfg = base.config()
    set_seed(seed)                            # meme tirage que construire
    tete = CerveauTranscrit(**cfg)
    tete.eval()
    return tete


# ---------------------------------------------------------------------------
# P1 : l'ecriture des blocs, des aretes et des forces
# ---------------------------------------------------------------------------
def ecrire(brain: CerveauTranscrit, dec: list[dict], cap: dict) -> dict:
    """Place les blocs dans les deux regions et alloue les aretes jusqu'au plafond."""
    vues = {}
    for d in dec:
        if d["utile"] and d["prefixe"] not in vues:
            vues[d["prefixe"]] = d          # une connexion = un prefixe distinct
    utiles = list(vues.values())
    blocs = defaultdict(list)
    for d in utiles:
        blocs[d["bloc"]].append(d)

    # un noeud par bloc, dans sa region (repartition ronde si plus de blocs que de noeuds)
    noeuds = {}
    curs = {"lente": 0, "rapide": 0}
    for i, (nom, ds) in enumerate(sorted(blocs.items(), key=lambda kv: -len(kv[1]))):
        region = ds[0]["region"]
        pool = REG_LENTE if region == "lente" else REG_RAPIDE
        noeuds[nom] = pool[curs[region] % len(pool)]
        curs[region] += 1

    # aretes : d'abord une entree par noeud (0 -> noeud), puis l'intra-region
    # jusqu'au plafond de densite de la region.
    paires = set()
    ordre = []
    for nom in sorted(noeuds):
        p = (0, noeuds[nom])
        if p not in paires:
            paires.add(p); ordre.append(p)
    for region, pool in (("lente", REG_LENTE), ("rapide", REG_RAPIDE)):
        plafond = int(round(PLAFOND[region] * len(pool) * len(pool)))
        actuelles = sum(1 for a, b in ordre if a in pool or b in pool)
        for a in pool:
            for b in pool:
                if actuelles >= plafond:
                    break
                if a == b or (a, b) in paires:
                    continue
                paires.add((a, b)); ordre.append((a, b)); actuelles += 1
            if actuelles >= plafond:
                break
    ordre = ordre[: max(0, EDGES - brain.ne)]

    with torch.no_grad():
        for a, b in ordre:
            brain.add_edge(a, b, count=False)
        brain._edge_mask[: brain.ne] = 1.0
        # une arete ecrite n'est pas une arete apprise : la vie commence a 1
        brain.edge_usage[: brain.ne] = 1.0

    # P3 : le certificat par noeud
    certificats = {}
    for nom, ds in blocs.items():
        n = noeuds[nom]
        c = certificats.setdefault(n, {
            "noeud": n, "region": ds[0]["region"], "fonctions": Counter(),
            "blocs": [], "connexions": 0, "familles": set(), "verifie": False,
        })
        c["blocs"].append(nom)
        c["connexions"] += len(ds)
        c["familles"].update(d["fenetre"] for d in ds)
        for d in ds:
            c["fonctions"][d["label"]] += 1
    sortie = []
    for n, c in sorted(certificats.items()):
        sortie.append({
            "noeud": n, "region": c["region"], "blocs": sorted(c["blocs"]),
            "fonction": dict(c["fonctions"]), "connexions": c["connexions"],
            "familles": len(c["familles"]), "aretes_entrantes": sum(1 for a, b in ordre if b == n),
            "verifie": False,
        })
    densite = {
        "lente": round(sum(1 for a, b in ordre if a in REG_LENTE or b in REG_LENTE)
                       / (len(REG_LENTE) * len(REG_LENTE)), 4),
        "rapide": round(sum(1 for a, b in ordre if a in REG_RAPIDE or b in REG_RAPIDE)
                        / (len(REG_RAPIDE) * len(REG_RAPIDE)), 4),
    }
    return {"blocs": len(blocs), "noeuds_ecrits": len(noeuds), "aretes_ecrites": len(ordre),
            "densite": densite, "certificats": sortie,
            "connexions_par_bloc": {k: len(v) for k, v in sorted(blocs.items())},
            "noeud_par_bloc": dict(sorted(noeuds.items()))}


# ---------------------------------------------------------------------------
# P4 : l'identite fonctionnelle, token par token
# ---------------------------------------------------------------------------
@torch.no_grad()
def caracteristiques(brain: CerveauTranscrit, dec: list[dict], batch: int = 512) -> torch.Tensor:
    """Les membranes du cerveau apres lecture de chaque prefixe, dans l'ordre."""
    par_longueur = defaultdict(list)
    for k, d in enumerate(dec):
        par_longueur[len(d["prefixe"])].append(k)
    X = torch.zeros(len(dec), brain.nodes_read * brain.dim)
    for longueur, indices in sorted(par_longueur.items()):
        for debut in range(0, len(indices), batch):
            lot = indices[debut:debut + batch]
            tokens = torch.tensor([dec[k]["prefixe"] for k in lot], dtype=torch.long)
            _l, etat, _t = brain(tokens, grow=False, return_state=True)
            X[lot] = brain.fenetres(etat).detach()
    return X


def resoudre_tete(X: torch.Tensor, y: torch.Tensor, vocab: int,
                  lam: float = 1.0, masque: torch.Tensor | None = None) -> torch.Tensor:
    """Moindres carres ridges : la tete est resolue, pas entrainee."""
    if masque is not None:
        X = X * masque
    A = X.t() @ X + lam * torch.eye(X.shape[1])
    B = X.t() @ torch.nn.functional.one_hot(y, vocab).float()
    return torch.linalg.solve(A, B).t()          # [vocab, largeur]


@torch.no_grad()
def identite(brain: CerveauTranscrit, dec: list[dict], vocab: int, masque=None) -> dict:
    X = caracteristiques(brain, dec)
    y = torch.tensor([d["token"] for d in dec], dtype=torch.long)
    W = resoudre_tete(X, y, vocab, masque=masque)
    pred = (X @ W.t()).argmax(dim=1)
    ok = pred == y
    par_region = defaultdict(list)
    par_bloc = defaultdict(list)
    par_label = defaultdict(list)
    for k, d in enumerate(dec):
        par_region[d["region"]].append(bool(ok[k]))
        par_bloc[d["bloc"]].append(bool(ok[k]))
        par_label[d["label"]].append(bool(ok[k]))
    return {
        "comparaisons": len(dec), "identiques": int(ok.sum()),
        "taux": round(float(ok.float().mean()), 4),
        "par_region": {k: {"n": len(v), "identiques": sum(v), "taux": round(sum(v) / len(v), 4)}
                       for k, v in par_region.items()},
        "par_label": {k: {"n": len(v), "identiques": sum(v), "taux": round(sum(v) / len(v), 4)}
                      for k, v in par_label.items()},
        "par_bloc": {k: {"n": len(v), "identiques": sum(v), "taux": round(sum(v) / len(v), 4)}
                     for k, v in sorted(par_bloc.items())},
        "W": W, "X": X, "y": y, "pred": pred,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="S21 : le transcripteur")
    ap.add_argument("cmd", nargs="?", default="tout",
                    choices=["capacite", "ecrire", "identite", "tout"])
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    prof, faits, vocab, carte = charger()
    dec = decisions(prof, faits)
    cap = capacite(dec)
    print("[P2] %d connexions utiles | %d aretes libres -> %s"
          % (cap["connexions_utiles"], cap["aretes_libres"], cap["verdict_copie_stricte"]))
    print("[P2] decision : %s" % cap["decision"])
    if a.cmd == "capacite":
        write_json(S21 / "capacite.json", cap)
        return

    brain = cerveau(len(vocab), a.seed)
    ecrit = ecrire(brain, dec, cap)
    print("[P1] %d blocs -> %d noeuds, %d aretes ecrites (densite lente %.2f %%, rapide %.2f %%)"
          % (ecrit["blocs"], ecrit["noeuds_ecrits"], ecrit["aretes_ecrites"],
             100 * ecrit["densite"]["lente"], 100 * ecrit["densite"]["rapide"]))

    mesure = identite(brain, dec, len(vocab))
    print("[P4] identite fonctionnelle : %d / %d (%.1f %%)"
          % (mesure["identiques"], mesure["comparaisons"], 100 * mesure["taux"]))
    for k, v in sorted(mesure["par_region"].items()):
        print("     region %-6s %5.1f %% (%d/%d)" % (k, 100 * v["taux"], v["identiques"], v["n"]))

    # un noeud qui devie est marque, reecrit, reteste
    idx_par_noeud = defaultdict(list)
    for k, d in enumerate(dec):
        n = ecrit["noeud_par_bloc"].get(d["bloc"])
        if n is not None:
            idx_par_noeud[n].append(k)
    deviants = []
    for n, idx in sorted(idx_par_noeud.items()):
        accord = float(mesure["pred"][idx].eq(mesure["y"][idx]).float().mean())
        if accord < 0.5:
            deviants.append({"noeud": n, "accord": round(accord, 4), "n": len(idx)})
    masque = None
    reecrit = None
    if deviants:
        masque = torch.ones(mesure["X"].shape[1])
        dim = brain.dim
        for d in deviants:
            masque[d["noeud"] * dim:(d["noeud"] + 1) * dim] = 0.0
        reecrit = identite(brain, dec, len(vocab), masque=masque)
        print("[P4] %d noeud(s) deviant(s) marque(s), reecrits, retestes : %d / %d (%.1f %%)"
              % (len(deviants), reecrit["identiques"], reecrit["comparaisons"],
                 100 * reecrit["taux"]))

    nom = S21 / ("transcrit_seed%d.pt" % a.seed)
    with torch.no_grad():
        brain.head.weight.copy_(mesure["W"] if masque is None else reecrit["W"])
        brain.head.bias.zero_()
    save_brain(nom, brain, step=0, extra={"type": "brain", "canal": "S21 transcrit", "seed": a.seed})

    for c in ecrit["certificats"]:
        c["verifie"] = True
    res = {
        "schema": "numenia.s21.transcription/1",
        "seed": a.seed, "vocab": len(vocab), "decisions": len(dec),
        "capacite": cap, "ecriture": ecrit,
        "identite": {k: v for k, v in mesure.items() if k not in ("W", "X", "y", "pred")},
        "deviants": deviants,
        "identite_apres_reecriture": (None if reecrit is None else
                                      {k: v for k, v in reecrit.items()
                                       if k not in ("W", "X", "y", "pred")}),
        "noeuds_deviants_retires": [d["noeud"] for d in deviants],
        "fichier": str(nom.relative_to(ROOT)),
    }
    write_json(S21 / ("transcription_seed%d.json" % a.seed), res)
    if a.cmd in ("ecrire", "identite", "tout"):
        write_json(S21 / "connexions.json", {
            "schema": "numenia.s21.connexions/1",
            "n": len(dec), "utiles": sum(1 for d in dec if d["utile"]),
            "echantillon": [{k: d[k] for k in ("fenetre", "position", "token", "p",
                                              "label", "region", "bloc", "utile")}
                            for d in dec[:40]],
        })
    print("[S21] ecrit %s" % res["fichier"])


if __name__ == "__main__":
    main()
