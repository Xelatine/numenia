#!/usr/bin/env python3
"""S14 I1 -- L'INJECTEUR DE REGLES : cabler le receveur avant qu'il vive.

Le constat qui commande ce fichier (mesure en tete de S14) : un receveur neuf
ne peut pas exprimer une regle par ses seules aretes. Sa tete de lecture
commence sur la voie rapide (``read_mix`` = identite sur le bloc bigramme, les
deux voies du graphe a zero) : quoi qu'on cable, la sortie ne lit pas le
graphe. Une arete injectee sans detecteur et sans ligne de sortie ne change
donc rien -- et ce n'est pas une opinion, c'est l'ablation mesuree ici
(``sans_tete``).

Une regle se cable en TROIS morceaux, tous poses avant la premiere vie :

1. le DETECTEUR -- le noeud ``k`` de la regle ne s'ouvre que sur son
   antecedent : sa porte est reglee pour valoir 1 sur la membrane de
   l'antecedent et ~0 ailleurs (un separateur lineaire sur la membrane, calibre
   sur le corpus, pas sur une intention) ;
2. les ARETES -- ``entree(0) -> k`` et ``k -> sortie(1)`` avec un poids ;
3. la LIGNE DE SORTIE -- les poids de ``output_head`` sont resolus en UNE passe
   (moindres carres + ride) sur les contextes des regles, apres avoir lu ce que
   le receveur produit reellement. Aucun pas de gradient, aucune vie : c'est du
   cablage, pas de l'apprentissage.

Format ``regles.json`` :

    {"regles": [{"antecedent": ["deux", "et"], "consequent": "deux",
                 "poids": 1.0}, ...]}

Usage :

    python injecteur_regles.py --professeur ../../data/lab/s14/professeur_v312.json \
        --seed 1 --nodes 64 --sortie ../../data/lab/s14/b_injecte_seed1.pt
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import torch
import torch.nn.functional as F

from lab_common import LAB, read_json, write_json  # noqa: E402
from microscope import fenetres_professeur, mesurer  # noqa: E402

OUT = LAB / "s14"


# ---------------------------------------------------------------------------
# Les regles, extraites du corpus (contexte unique -> consequent)
# ---------------------------------------------------------------------------
def charger_regles(professeur_path, longueur: int = 2, max_regles: int = 62) -> list[dict]:
    """Les regles du corpus : un antecedent COURT, un consequent, une seule issue.

    ``longueur=2`` (<< les deux derniers mots >>) est le plus court antecedent
    qui reste non ambigu sur ce corpus. Aller plus court melangerait des regles
    distinctes ("et" -> beaucoup de choses), aller plus long ne serait plus une
    regle mais une memorisation de fenetre.
    """
    blob = read_json(professeur_path)
    table: dict[tuple, Counter] = defaultdict(Counter)
    exemple: dict[tuple, list[int]] = {}
    for f in blob.get("fenetres", []):
        if f.get("split") != "train":
            continue
        ids = [int(i) for i in f["ids"]]
        for i in range(len(ids) - 1):
            if i + 1 - int(longueur) < 0:
                continue
            cle = tuple(ids[i + 1 - int(longueur) : i + 1])
            table[cle][ids[i + 1]] += 1
            exemple.setdefault(cle, ids[: i + 1])
    regles = []
    for cle, compte in table.items():
        if len(compte) != 1:
            continue
        (consequent, _n), = compte.items()
        regles.append(
            {
                "antecedent": list(cle),
                "consequent": int(consequent),
                "poids": 1.0,
                "prefixe": list(exemple[cle]),
            }
        )
    regles.sort(key=lambda r: (r["antecedent"], r["consequent"]))
    return regles[: int(max_regles)]


def ecrire_regles(regles: list[dict], vocab: list[str], chemin) -> Path:
    payload = {
        "format": "numenia.regles/1",
        "vocabulaire": len(vocab),
        "regles": [
            {
                "antecedent": [vocab[t] for t in r["antecedent"]],
                "consequent": vocab[r["consequent"]],
                "consequent_id": int(r["consequent"]),
                "ids_antecedent": list(r["antecedent"]),
                "poids": float(r["poids"]),
            }
            for r in regles
        ],
    }
    write_json(chemin, payload)
    return Path(chemin)


# ---------------------------------------------------------------------------
# Le cablage
# ---------------------------------------------------------------------------
def _slot(brain, source: int, target: int) -> int:
    for e in range(int(brain.ne)):
        if int(brain.edge_index[0, e]) == int(source) and int(brain.edge_index[1, e]) == int(target):
            return e
    return -1


def _membranes(brain, prefix: list[int], banc: bool = True) -> dict:
    """Ce que le banc de noeuds recoit au dernier token, et ce que la tete lit.

    Deux hooks, jamais une reimplementation : ce sont les tenseurs reels du
    forward. Le dernier passage est celui de la prediction du token suivant.
    """
    prise: dict = {}
    handles = []
    # Le banc n'est PAS appele comme un module (``bank.forward_rows`` est une
    # methode) : un hook de module ne verrait rien -- mesure : 61 detecteurs
    # << sans membrane >>. On enveloppe donc la methode elle-meme, le temps d'un
    # forward, et on la remet exactement comme elle etait.
    methodes = []
    if banc:
        original = brain.bank.forward_rows
        appels: list[tuple[torch.Tensor, list[int]]] = []

        def enveloppe(x, ids):
            # On garde TOUS les appels : un forward fait un appel par tour de
            # diffusion, et le dernier tour ne contient plus forcement le noeud
            # qu'on cherche (mesure : << noeud muet >> sur 61 detecteurs).
            appels.append((x.detach().clone(), ids.tolist()))
            return original(x, ids)

        brain.bank.forward_rows = enveloppe
        methodes.append(("forward_rows", original))
        prise["appels"] = appels
    handles.append(
        brain.output_head.register_forward_hook(
            lambda _m, inputs, _o: prise.__setitem__("tete", inputs[0].detach())
        )
    )
    try:
        with torch.no_grad():
            _logits, etat, _ = brain(
                torch.tensor([list(prefix)], dtype=torch.long), grow=False, return_state=True
            )
            brain.predict(etat)
    finally:
        for h in handles:
            h.remove()
        for nom, original in methodes:
            setattr(brain.bank, nom, original)
    return prise


def membrane_de(prise: dict, noeud: int) -> torch.Tensor | None:
    """La membrane recue par ``noeud`` au DERNIER token, dans le dernier tour
    de diffusion ou il apparait (c'est l'entree exacte de sa porte)."""
    for x, ids in reversed(prise.get("appels") or []):
        if int(noeud) in ids:
            return x[ids.index(int(noeud)), -1]
    return None


def injecter(brain, regles: list[dict], force: float = 8.0, cos_seuil: float = 0.45,
             calibrer_tete: bool = True, seuil_separateur: float = 12.0) -> dict:
    """Cable les regles dans le receveur ; rend un rapport, jamais un silence."""
    noeuds = list(range(2, int(brain.n_nodes) - 1))  # 0 = entree, 1 = sortie
    retenues = list(regles)[: len(noeuds)]
    with torch.no_grad():
        # La sortie doit pouvoir parler : sans cela aucun message n'arrive.
        brain.bank.gate_w[1].zero_()
        brain.bank.gate_b[1].fill_(6.0)
        for k in noeuds:
            brain.bank.gate_b[k].fill_(6.0)
    cablage = []
    for k, regle in zip(noeuds, retenues):
        fait_a = brain.add_edge(0, k)
        fait_b = brain.add_edge(k, 1)
        for source, cible in ((0, k), (k, 1)):
            slot = _slot(brain, source, cible)
            if slot >= 0:
                with torch.no_grad():
                    brain._edge_mask.data[slot] = float(force) * float(regle.get("poids", 1.0))
        cablage.append({"noeud": k, "aretes": int(fait_a) + int(fait_b), **regle})

    # -- 1. le detecteur : un separateur lineaire sur la membrane -----------
    detecteurs = []
    for entree in cablage:
        k = entree["noeud"]
        prise = _membranes(brain, entree["prefixe"])
        u = membrane_de(prise, k)
        if u is None:
            detecteurs.append({"noeud": k, "ouvert": False, "raison": "noeud muet"})
            continue
        norme = float(u.norm())
        if norme <= 1e-8:
            detecteurs.append({"noeud": k, "ouvert": False, "raison": "membrane nulle"})
            continue
        with torch.no_grad():
            brain.bank.gate_w[k].copy_((seuil_separateur / (norme * norme)) * u.unsqueeze(0))
            brain.bank.gate_b[k].fill_(-seuil_separateur * float(cos_seuil))
        detecteurs.append({"noeud": k, "ouvert": True, "norme": round(norme, 4)})

    # -- 2. la ligne de sortie : moindres carres sur les contextes -----------
    tete = {"calibree": False}
    if calibrer_tete:
        sains = [c for c in cablage if any(d["noeud"] == c["noeud"] and d["ouvert"] for d in detecteurs)]
        if sains:
            traits, cibles = [], []
            for entree in sains:
                prise = _membranes(brain, entree["prefixe"], banc=False)
                if "tete" not in prise:
                    continue
                traits.append(prise["tete"][0])
                cibles.append(int(entree["consequent"]))
            if traits:
                H = torch.stack(traits)  # [n, d]
                Y = torch.zeros((H.shape[0], int(brain.vocab)))
                for r, c in enumerate(cibles):
                    Y[r, c] = 1.0
                Ha = torch.cat([H, torch.ones(H.shape[0], 1)], dim=1)
                ride = 1e-3 * float((Ha.T @ Ha).diagonal().mean())
                A = Ha.T @ Ha + ride * torch.eye(Ha.shape[1])
                W = torch.linalg.solve(A, Ha.T @ Y)  # [d+1, vocab]
                with torch.no_grad():
                    brain.output_head.weight.copy_(W[:-1].T)
                    brain.output_head.bias.copy_(W[-1])
                tete = {
                    "calibree": True,
                    "contextes": int(H.shape[0]),
                    "rang": _rang(H),
                    "condition": round(float(torch.linalg.cond(A)), 2),
                }
    brain.eval()
    return {
        "noeuds_cables": len(cablage),
        "aretes_ajoutees": int(sum(c["aretes"] for c in cablage)),
        "detecteurs_ouverts": int(sum(1 for d in detecteurs if d["ouvert"])),
        "tete": tete,
        "cablage": [{k: v for k, v in c.items() if k != "prefixe"} for c in cablage],
        "detecteurs": detecteurs,
    }


def _rang(H: torch.Tensor) -> int:
    return int(torch.linalg.matrix_rank(H).item())


def main() -> None:
    parser = argparse.ArgumentParser(description="S14 I1 : injecter des regles dans un receveur")
    parser.add_argument("--professeur", default=str(OUT / "professeur_v312.json"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--nodes", type=int, default=64)
    parser.add_argument("--edges", type=int, default=600)
    parser.add_argument("--lecture", type=int, default=0)
    parser.add_argument("--sans-tete", action="store_true", help="ablation : aretes seules")
    parser.add_argument("--sortie", default="")
    parser.add_argument("--out", default=str(OUT / "injection.json"))
    args = parser.parse_args()

    from repaired_mycelia import build_repaired, save_brain
    from s9_blackbox import FileCorpus

    corpus = FileCorpus(args.professeur)
    vocab = list(read_json(LAB / "vocab.json")["vocab"])[: int(corpus.vocab_size)]
    regles = charger_regles(args.professeur)
    brain = build_repaired(
        corpus.vocab_size,
        seed=args.seed,
        two_speeds=True,
        overrides={
            "n_nodes": int(args.nodes),
            "max_edges": int(args.edges),
            "max_population": int(args.nodes),
            "max_node_births": 0,
        },
        read_width=int(args.lecture) or None,
    )
    rapport = injecter(brain, regles, calibrer_tete=not args.sans_tete)
    val = fenetres_professeur(args.professeur, split="val")
    train = fenetres_professeur(args.professeur, split="train")
    mesure_val = mesurer(brain, val)
    mesure_train = mesurer(brain, train)
    rapport.update(
        {
            "regles": len(regles),
            "sans_tete": bool(args.sans_tete),
            "mesure_val": mesure_val,
            "mesure_train": mesure_train,
            "seed": args.seed,
        }
    )
    print("[injection] %d regles, %d noeuds, %d detecteurs ouverts, tete %s"
          % (rapport["noeuds_cables"], rapport["noeuds_utilises"] if "noeuds_utilises" in rapport else args.nodes,
             rapport["detecteurs_ouverts"], rapport["tete"]))
    print("  top-1 val %.2f %% (unique %.2f %%) | train %.2f %% (unique %.2f %%)"
          % (100 * mesure_val["top1"], 100 * mesure_val["top1_unique"],
             100 * mesure_train["top1"], 100 * mesure_train["top1_unique"]))
    if args.sortie:
        save_brain(args.sortie, brain, step=0, extra={"type": "brain", "canal": "injection",
                                                      "regles": len(regles), "seed": args.seed})
    write_json(args.out, rapport)
    print("  -> %s" % args.out)


if __name__ == "__main__":
    main()
