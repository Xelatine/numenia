#!/usr/bin/env python3
"""S22 phase 1 -- LE TRACAGE DES CHEMINS DE CALCUL (C1, C2, C3).

Le premier fait de cette session, et il commande tout le reste : le professeur
de S18 n'a AUCUN poids. Son propre fichier le declare (« canal : fichier de
reponses : top-k + entropie, aucun poids »). Ce n'est pas un reseau : c'est un
oracle construit en comptant, sur le flux du corpus, les successeurs de chaque
prefixe. Il n'y a donc ni couche, ni tete d'attention, ni dimension de MLP a
tracer -- les demander serait tracer le vide.

Ce que l'on trace a la place, et qui est l'equivalent exact pour une table :
LA PROVENANCE DE CHAQUE ENTREE. Chaque decision (prefixe -> distribution) est
reconstruite depuis les positions du corpus qui l'ont votee. Un chemin, ici,
c'est cet ensemble de positions ; le rejouer, c'est recompter ses suffrages.

  C1  chemin_decisions.json : pour chacune des 16 357 decisions, le prefixe, la
      distribution de reference, ses LOGITS (ln p), son support (nombre et
      positions des occurrences dans le flux), et la signature de sa regle.
  C2  la validation du trace : recompter chaque distribution depuis SON support
      et la comparer a la table, terme a terme, sans tolerance. Un chemin qui
      ne rejoue pas est signale -- le trace est juge comme la carte l'etait.
  C3  la clusterisation : le plus court suffixe du prefixe qui suffit a
      determiner le successeur (toutes ses occurrences dans le flux donnent le
      meme mot). Un « circuit » est ce couple (suffixe suffisant, successeur) :
      il est reutilise par toutes les decisions qui le partagent. C'est la
      question posee : combien de circuits porte ce professeur.

    python scripts/lab/s22_trace.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                    # noqa: E402
import s18_echelle as E                              # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S22 = LAB / "s22"
S22.mkdir(parents=True, exist_ok=True)
SEQ = E.SEQ
TOP_K = E.TOP_K


def charger() -> tuple[dict, list[dict], list[str]]:
    prof = json.loads((S18 / "professeur.json").read_text(encoding="utf-8"))
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    return prof, faits, vocab


def flux(vocab: list[str]) -> tuple[list[int], dict]:
    """Le flux d'entrainement, reconstruit exactement comme s18.matiere().

    Aucune fenetre n'est relue depuis le disque : le flux est recalcule depuis
    les lignes et le partage, tous deux deterministes. C'est ce qui permet de
    dire d'ou vient chaque suffrage au lieu de le supposer.
    """
    stoi = {w: i for i, w in enumerate(vocab)}
    L = E.lignes(vocab)
    rang = E.partage(L)
    train = [l for l in L if rang[l["id"]] == "train"]
    stream: list[int] = []
    debut = {}
    for l in train:
        debut[l["id"]] = len(stream)
        stream.extend(stoi[t] for t in l["tokens"])
    return stream, {"lignes": len(L), "lignes_vues": len(train),
                    "tokens": len(stream), "debuts": debut}


def successeurs(stream: list[int]) -> dict[tuple, dict]:
    """Suffixe -> {successeur : (compte, positions)}. Un seul balayage."""
    out: dict[tuple, dict] = defaultdict(lambda: defaultdict(lambda: [0, []]))
    for i in range(len(stream) - 1):
        for longueur in range(1, SEQ):
            d = i + 1 - longueur
            if d < 0:
                continue
            dico = out[tuple(stream[d:i + 1])]
            entree = dico[stream[i + 1]]
            entree[0] += 1
            if len(entree[1]) < 8:
                entree[1].append(i)
    return out


def decisions(prof: dict, faits: list[dict]) -> list[dict]:
    """Les 16 357 decisions de la table, avec leur etape de reference brute."""
    couverts = {tuple(f["contexte"]) for f in faits}
    out = []
    for f in prof["fenetres"]:
        ids = [int(x) for x in f["ids"]]
        for i, etape in enumerate(f["steps"]):
            prefixe = tuple(ids[: i + 1])
            paires = [(int(t), float(p)) for t, p in etape]
            token = max(paires, key=lambda e: e[1])[0]
            out.append({
                "fenetre": f.get("famille", "?"), "type": f.get("type", "?"),
                "position": i, "prefixe": prefixe, "token": token,
                "p": round(dict(paires)[token], 6), "etape": paires,
                "utile": prefixe in couverts,
            })
    return out


def support(prefixe: tuple, succ: dict) -> dict | None:
    """Les suffrages reels derriere une entree : compte par successeur."""
    dico = succ.get(prefixe)
    if not dico:
        return None
    total = sum(v[0] for v in dico.values())
    return {"total": total, "par_token": {int(t): int(v[0]) for t, v in dico.items()},
            "positions": {int(t): v[1] for t, v in dico.items()}}


def rejoue(sup: dict) -> list[list]:
    """Recalcule la distribution publiee depuis le support SEUL.

    C'est le rejeu du chemin : meme comptage, meme tri (par compte decroissant,
    ordre d'insertion conserve), meme arrondi. Aucune tolerance : la table
    arrondit a 6 decimales, on arrondit a 6 decimales.
    """
    total = float(sup["total"])
    paires = sorted(((int(t), c) for t, c in sup["par_token"].items()),
                    key=lambda kv: -kv[1])[:TOP_K]
    return [[t, round(c / total, 6)] for t, c in paires]


def suffixe_suffisant(prefixe: tuple, token: int, succ: dict) -> tuple:
    """Le plus court suffixe dont TOUTES les occurrences donnent ce successeur.

    Un suffixe qui admet deux successeurs dans le flux ne determine rien : il
    faut remonter d'un cran. Si aucun suffixe ne suffit, le prefixe entier est
    rendu (le chemin est alors l'entree elle-meme, sans reutilisation).
    """
    for k in range(1, len(prefixe) + 1):
        dico = succ.get(prefixe[-k:])
        if dico and len(dico) == 1 and next(iter(dico)) == token:
            return prefixe[-k:]
    return prefixe


def main() -> None:
    ap = argparse.ArgumentParser(description="S22 : tracer les chemins de calcul")
    ap.add_argument("--limite", type=int, default=0, help="0 = les 16 357")
    a = ap.parse_args()
    t0 = time.perf_counter()

    prof, faits, vocab = charger()
    stream, info = flux(vocab)
    succ = successeurs(stream)
    dec = decisions(prof, faits)
    if a.limite:
        dec = dec[: a.limite]
    print("[C1] flux %d tokens (%d lignes vues) | %d suffixes indexes | %d decisions"
          % (info["tokens"], info["lignes_vues"], len(succ), len(dec)), flush=True)

    chemins, sans_support = [], 0
    validation = 0
    for d in dec:
        sup = support(d["prefixe"], succ)
        if sup is None:
            sans_support += 1
            sup = {"total": 0, "par_token": {}, "positions": {}}
        recalc = rejoue(sup)
        ok = recalc == [[int(t), float(p)] for t, p in d["etape"]]
        validation += int(ok)
        logits = {int(t): round(math.log(max(1e-12, float(p))), 6) for t, p in d["etape"]}
        suf = suffixe_suffisant(d["prefixe"], d["token"], succ)
        circuit = "%s>%d" % (",".join(str(x) for x in suf), d["token"])
        chemins.append({
            "prefixe": list(d["prefixe"]), "token": d["token"], "p": d["p"],
            "logits": logits, "type": d["type"], "position": d["position"],
            "support": sup["total"], "suffrages": sup["par_token"],
            "positions": sup["positions"],
            "suffixe": list(suf), "circuit": circuit,
            "circuit_id": hashlib.sha1(circuit.encode()).hexdigest()[:12],
            "rejoue": ok,
        })
        if len(chemins) % 4000 == 0:
            print("     %d decisions tracees (%.0f s)" % (len(chemins),
                                                         time.perf_counter() - t0), flush=True)

    # -- C2 : le verdict du trace, sans tolerance -------------------------
    verdict = {
        "comparaisons": len(chemins), "rejouees": validation,
        "taux": round(validation / max(1, len(chemins)), 6),
        "sans_support": sans_support,
        "verdict": ("le trace rejoue : chaque distribution se recompte depuis son "
                    "support, terme a terme" if validation == len(chemins) else
                    "LE TRACE NE REJOUE PAS : %d chemins divergent"
                    % (len(chemins) - validation)),
    }

    # -- C3 : les circuits -------------------------------------------------
    par_circuit = defaultdict(list)
    for c in chemins:
        par_circuit[c["circuit"]].append(c)
    longueurs = Counter(len(c["suffixe"]) for c in chemins)
    par_type = defaultdict(lambda: Counter())
    for c in chemins:
        par_type[c["type"]][len(c["suffixe"])] += 1
    reutilisation = Counter(len(v) for v in par_circuit.values())
    partages = {k: v for k, v in par_circuit.items() if len(v) > 1}
    # les circuits qui couvrent le plus de decisions
    top = sorted(par_circuit.items(), key=lambda kv: -len(kv[1]))[:12]
    frag = []
    for nom, groupe in top:
        c0 = groupe[0]
        frag.append({"circuit": nom, "decisions": len(groupe),
                     "suffixe": [vocab[int(x)] for x in c0["suffixe"]],
                     "successeur": vocab[int(c0["token"])],
                     "types": dict(Counter(g["type"] for g in groupe))})

    # ce que la copie par circuits economiserait vraiment
    total = len(chemins)
    circuits = len(par_circuit)
    # la seule compression qui compte : une decision repondue par une regle PLUS
    # COURTE que son prefixe est une regle, pas une entree memorisee.
    courtes = sum(1 for c in chemins if len(c["suffixe"]) < len(c["prefixe"]))
    suffixes_courts = sum(1 for c in par_circuit if len(next(iter(par_circuit[c]))["suffixe"]) <= 2)
    circuits_ = {
        "decisions": total,
        "circuits_distincts": circuits,
        "compression": round(total / max(1, circuits), 4),
        "decisions_par_regle_plus_courte": courtes,
        "part_par_regle_plus_courte": round(courtes / max(1, total), 4),
        "prefixe_longueur_moyenne": round(
            sum(len(c["prefixe"]) for c in chemins) / max(1, total), 3),
        "circuits_de_longueur_1_ou_2": suffixes_courts,
        "decisions_couvertes_par_un_circuit_partage": sum(len(v) for v in partages.values()),
        "circuits_partages": len(partages),
        "reutilisation_histogramme": {str(k): v for k, v in sorted(reutilisation.items())},
        "longueur_suffixe_histogramme": {str(k): v for k, v in sorted(longueurs.items())},
        "longueur_suffixe_moyenne": round(
            sum(len(c["suffixe"]) for c in chemins) / max(1, total), 3),
        "par_type": {t: {str(k): v for k, v in sorted(c.items())}
                     for t, c in sorted(par_type.items())},
        "top_partages": frag,
        "lecture": ("la table se comprime en circuits : %d decisions -> %d regles "
                    "(%.2f par circuit), dont %d (%.1f %%) repondues par une regle plus "
                    "courte que le prefixe et %d regles de longueur <= 2"
                    % (total, circuits, total / max(1, circuits), courtes,
                       100.0 * courtes / max(1, total), suffixes_courts)),
    }

    res = {
        "schema": "numenia.s22.trace/1",
        "professeur": {
            "poids": 0,
            "nature": "oracle : comptage de successeurs sur le flux du corpus",
            "declare_par": "data/lab/s18/professeur.json -> canal",
            "attention": 0, "couches": 0, "dimensions_mlp": 0,
            "consequence": ("il n'y a pas de chemin de calcul neuronal a extraire ; "
                            "le chemin d'une decision est son support corpus"),
        },
        "corpus": {k: v for k, v in info.items() if k != "debuts"},
        "C1_chemins": {"fichier": "data/lab/s22/chemins_decisions.json",
                       "decisions": len(chemins)},
        "C2_validation": verdict,
        "C3_circuits": circuits_,
        "limite": ("le professeur lourd (3B) reste a 0 % : hors memoire, non trace ; "
                   "le trace porte sur le professeur cartographie"),
        "secondes": round(time.perf_counter() - t0, 1),
    }
    write_json(S22 / "chemins_decisions.json", {
        "schema": "numenia.s22.chemins/1", "seq": SEQ, "top_k": TOP_K,
        "decisions": chemins})
    write_json(S22 / "trace.json", res)
    print("[C2] %d / %d rejouees (%.4f %%) -> %s"
          % (validation, len(chemins), 100 * verdict["taux"], verdict["verdict"]))
    print("[C3] %d decisions -> %d circuits distincts (%.2f par circuit) | suffixe moyen %.2f"
          % (total, circuits, circuits_["compression"], circuits_["longueur_suffixe_moyenne"]))
    print("[C3] %s" % circuits_["lecture"])
    for f in frag[:5]:
        print("     %-40s %4d decisions  %s -> %s"
              % (" ".join(f["suffixe"]), f["decisions"],
                 " ".join(f["suffixe"]), f["successeur"]))
    print("[S22] ecrit data/lab/s22/trace.json (%.0f s)" % res["secondes"])


if __name__ == "__main__":
    main()
