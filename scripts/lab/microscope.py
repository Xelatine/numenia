#!/usr/bin/env python3
"""S14 P3-P4 / C1 -- LE MICROSCOPE : ou l'information disparait, et qui parle.

Trois instruments, tous branches sur le traducteur SANS toucher au cerveau
(``mycelia/brain.py`` reste intact) :

1. ``attribuer`` -- pour une prediction donnee, la contribution de chaque
   ARETE, de chaque NOEUD et de chaque CANAL de lecture au logit
   ``correct - faux``. La contribution est ``gradient x valeur`` (premier ordre)
   mesuree par autograd sur ``_edge_mask`` et sur l'entree du mixage de
   lecture : ce n'est pas une histoire racontee sur le graphe, c'est la
   sensibilite reelle de la sortie.
2. ``classer`` -- la taxonomie des echecs, decidee par les chiffres :
   ``regle_absente`` (aucune arete ne parle pour le bon token),
   ``canal_rapide`` (la table bigramme decide, le graphe ne pese pas),
   ``conflit_arete`` (la meme arete pousse les deux tokens),
   ``saturation_noeud`` (le noeud qui porte la regle recoit trop d'aretes).
3. ``Genealogiste`` -- la generation : a quel pas l'arete est nee (observation
   des naissances pendant la vie) et quelle famille du corpus l'a sculptee
   (rejeu du corpus, gradient arete par fenetre).

``chirurgie`` ferme la boucle : sur une COPIE du traduit, on attenue les cinq
aretes accusees et on regarde si la reponse change. Une arete dont l'ablation
ne change rien n'etait pas la cause -- c'est la difference entre une
correlation et une cause.

Usage :

    python microscope.py --traduit ../../data/lab/s14/a_seed1.pt \
        --professeur ../../data/lab/s14/professeur_v312.json --exemples 5
"""

from __future__ import annotations

import argparse
import copy
import gc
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

SEQ = 8


# ---------------------------------------------------------------------------
# Les fenetres du professeur, avec ce que chaque position vaut
# ---------------------------------------------------------------------------
def fenetres_professeur(path: Path | str, split: str | None = None) -> list[dict]:
    """Fenetres du fichier de reponses, augmentees du drapeau << context unique >>.

    ``regles[t-1]`` decrit la position ``t`` du cerveau (1..7) : elle predit
    ``x[t]`` et correspond au pas ``t-1`` du professeur. ``unique`` veut dire
    que le corpus n'a qu'un successeur pour ce prefixe : c'est la seule
    position ou l'on peut demander 100 % sans mentir (ailleurs le plafond est
    la probabilite du successeur, publiee a cote).
    """
    blob = read_json(path)
    fenetres = []
    for f in blob.get("fenetres", []):
        if split is not None and f.get("split") != split:
            continue
        regles = []
        for etape in f["steps"][: SEQ - 1]:
            total = float(sum(float(p) for _t, p in etape)) or 1.0
            regles.append(
                {
                    "unique": len(etape) == 1,
                    "p_consequent": round(max(float(p) for _t, p in etape) / total, 4),
                }
            )
        fenetres.append(
            {
                "ids": [int(i) for i in f["ids"]],
                "famille": f.get("famille", "?"),
                "type": f.get("type", "?"),
                "split": f.get("split", "train"),
                "regles": regles,
            }
        )
    return fenetres


# ---------------------------------------------------------------------------
# La mesure honnete de la precision
# ---------------------------------------------------------------------------
@torch.no_grad()
def mesurer(brain, fenetres: list[dict], batch: int = 32) -> dict:
    """Top-1 global, top-1 sur les contextes uniques, et par type de regle.

    Deux chiffres, jamais un seul : le top-1 global inclut les contextes ou le
    corpus lui-meme hesite, le top-1 unique est le seul ou 100 % est possible.
    """
    if not fenetres:
        return {"top1": 0.0, "top1_unique": 0.0, "n": 0, "n_unique": 0}
    brain.eval()
    tous, uniques, par_type = [], [], defaultdict(list)
    ce_total, n_ce = 0.0, 0
    for debut in range(0, len(fenetres), int(batch)):
        chunk = fenetres[debut : debut + int(batch)]
        x = torch.tensor([f["ids"] for f in chunk], dtype=torch.long)
        logits = brain(x, grow=False, trace=False)[0]
        pred = logits[:, 1:].argmax(dim=-1)
        vrai = x[:, 1:]
        ce_total += float(
            F.cross_entropy(logits[:, 1:].reshape(-1, logits.shape[-1]), vrai.reshape(-1))
        )
        n_ce += 1
        for r, f in enumerate(chunk):
            for i in range(pred.shape[1]):
                ok = bool(pred[r, i] == vrai[r, i])
                tous.append(ok)
                par_type[f["type"]].append(ok)
                if f["regles"][i]["unique"]:
                    uniques.append(ok)
    return {
        "top1": round(sum(tous) / max(1, len(tous)), 4),
        "top1_unique": round(sum(uniques) / max(1, len(uniques)), 4),
        "n": len(tous),
        "n_unique": len(uniques),
        "ce": round(ce_total / max(1, n_ce), 4),
        "par_type": {k: round(sum(v) / max(1, len(v)), 4) for k, v in par_type.items()},
    }


def echecs(brain, fenetres: list[dict], limite: int = 8) -> list[dict]:
    """Les positions uniques ou le cerveau se trompe, avec la reponse attendue."""
    brain.eval()
    out = []
    for f in fenetres:
        ids = torch.tensor([f["ids"]], dtype=torch.long)
        with torch.no_grad():
            logits = brain(ids, grow=False, trace=False)[0]
            pred = logits[0, 1:].argmax(-1).tolist()
        for i, regle in enumerate(f["regles"]):
            attendu = int(f["ids"][i + 1])
            if regle["unique"] and pred[i] != attendu:
                out.append(
                    {
                        "famille": f["famille"],
                        "type": f["type"],
                        "prefixe": [int(t) for t in f["ids"][: i + 1]],
                        "attendu": attendu,
                        "predit": int(pred[i]),
                    }
                )
                if len(out) >= int(limite):
                    return out
    return out


# ---------------------------------------------------------------------------
# P3 : qui a parle
# ---------------------------------------------------------------------------
@torch.no_grad()
def probabilites(brain, prefix: list[int], top: int = 5) -> list[dict]:
    """Top-k du cerveau apres un prefixe (le vrai << pas suivant >>)."""
    brain.eval()
    _logits, etat, _ = brain(
        torch.tensor([list(prefix)], dtype=torch.long), grow=False, return_state=True
    )
    logits = brain.predict(etat)[0]
    probs = torch.softmax(logits, -1)
    return [
        {"token": int(i), "p": round(float(probs[i]), 4)}
        for i in torch.topk(probs, int(top)).indices
    ]


def attribuer(brain, prefix: list[int], token: int, top: int = 5) -> dict:
    """Contribution de chaque arete / noeud / canal au logit de ``token``.

    Le gradient est pris sur UNE prediction (le prefixe est lu, puis
    ``predict`` est appele une fois) : c'est exactement le pas que le chat
    utilise. ``gradient x valeur`` est une attribution au premier ordre ; elle
    se lit comme << de combien ce logit bougerait si cette arete changeait de
    1 % >>, et elle n'est valable que pour ce token-la.
    """
    brain.eval()
    prise: dict[str, torch.Tensor] = {}

    def hook_mix(_module, inputs, _output):
        prise["mix"] = inputs[0]

    handle = brain.read_mix.register_forward_hook(hook_mix)
    # L'etat du gradient est RENDU tel qu'on l'a trouve : laisser le mode
    # desactive apres une attribution ferait tourner l'entrainement suivant
    # sans aucun gradient, en silence (le pire des bugs).
    precedent = torch.is_grad_enabled()
    try:
        torch.set_grad_enabled(True)
        _logits, etat, _ = brain(
            torch.tensor([list(prefix)], dtype=torch.long), grow=False, return_state=True
        )
        logits = brain.predict(etat)[0]
        cible = logits[token]
        mask = brain._edge_mask
        grads = torch.autograd.grad(
            cible, [prise["mix"], mask], allow_unused=True, retain_graph=False
        )
    finally:
        handle.remove()
        torch.set_grad_enabled(precedent)

    mask_grad, mix_grad = grads[1], grads[0]
    valeurs = mask.detach()
    if mask_grad is None:
        mask_grad = torch.zeros_like(valeurs)
    contribution = (mask_grad * valeurs).detach()

    dim = int(brain.dim)
    entree = prise["mix"].detach()[0]
    gradient = mix_grad.detach()[0]
    blocs = {"lent": (0, dim), "noeud1": (dim, 2 * dim), "rapide": (2 * dim, 3 * dim)}
    canaux = {
        nom: round(float((gradient[a:b] * entree[a:b]).sum()), 5)
        for nom, (a, b) in blocs.items()
    }
    canaux["total"] = round(sum(canaux.values()), 5)

    src = brain.edge_index[0, : brain.ne].tolist()
    tgt = brain.edge_index[1, : brain.ne].tolist()
    aretes = [
        {
            "slot": e,
            "source": int(src[e]),
            "cible": int(tgt[e]),
            "force": round(float(valeurs[e]), 4),
            "contribution": round(float(contribution[e]), 5),
        }
        for e in range(int(brain.ne))
    ]
    aretes.sort(key=lambda a: -abs(a["contribution"]))
    par_source, par_cible = defaultdict(float), defaultdict(float)
    for a in aretes:
        par_source[a["source"]] += a["contribution"]
        par_cible[a["cible"]] += a["contribution"]
    return {
        "token": int(token),
        "logit": round(float(cible.detach()), 4),
        "canaux": canaux,
        "aretes": aretes[: int(top)],
        "noeuds_source": [
            {"noeud": n, "contribution": round(v, 5)}
            for n, v in sorted(par_source.items(), key=lambda kv: -abs(kv[1]))[: int(top)]
        ],
        "noeuds_cible": [
            {"noeud": n, "contribution": round(v, 5)}
            for n, v in sorted(par_cible.items(), key=lambda kv: -abs(kv[1]))[: int(top)]
        ],
        "entrantes": _entrantes(brain),
    }


def _entrantes(brain) -> dict[int, int]:
    compte: Counter = Counter()
    for t in brain.edge_index[1, : brain.ne].tolist():
        compte[int(t)] += 1
    return dict(compte)


def classer(brain, prefix: list[int], attendu: int, predit: int) -> dict:
    """La taxonomie : pourquoi CE contexte echoue, decide par les contributions.

    Les seuils sont relatifs a l'ecart de logits (``gap``) et non absolus : un
    cerveau globalement mou et un cerveau tranche se jugent a la meme aune.
    """
    bon = attribuer(brain, prefix, attendu)
    faux = attribuer(brain, prefix, predit)
    gap = faux["logit"] - bon["logit"]
    canaux_bon, canaux_faux = bon["canaux"], faux["canaux"]
    graphe_bon = canaux_bon["lent"] + canaux_bon["noeud1"]
    rapide_bon = canaux_bon["rapide"]
    appui_bon = max([a["contribution"] for a in bon["aretes"]] or [0.0])
    appui_faux = max([a["contribution"] for a in faux["aretes"]] or [0.0])
    partage = {
        (a["source"], a["cible"])
        for a in bon["aretes"]
        if a["contribution"] > 0
    } & {
        (a["source"], a["cible"])
        for a in faux["aretes"]
        if a["contribution"] > 0
    }
    entrantes = bon["entrantes"]
    noeud_fort = faux["noeuds_cible"][0]["noeud"] if faux["noeuds_cible"] else -1
    mediane = sorted(entrantes.values())[len(entrantes) // 2] if entrantes else 0
    if appui_bon <= 1e-4:
        etiquette = "regle_absente"
    elif rapide_bon < 0 and abs(rapide_bon) > 0.5 * abs(graphe_bon) and rapide_bon < 0:
        etiquette = "canal_rapide"
    elif partage:
        etiquette = "conflit_arete"
    elif entrantes.get(noeud_fort, 0) > 2 * max(1, mediane):
        etiquette = "saturation_noeud"
    else:
        etiquette = "autre"
    return {
        "etiquette": etiquette,
        "gap": round(gap, 4),
        "appui_du_bon": round(appui_bon, 5),
        "appui_du_faux": round(appui_faux, 5),
        "canaux_bon": canaux_bon,
        "canaux_faux": canaux_faux,
        "aretes_partagees": len(partage),
        "entrantes_noeud_fort": entrantes.get(noeud_fort, 0),
        "entrantes_medianes": mediane,
        "bon": bon,
        "faux": faux,
    }


# ---------------------------------------------------------------------------
# P4 : la generation (a quel pas, par quel exemple)
# ---------------------------------------------------------------------------
class Genealogiste:
    """Note les naissances d'aretes pendant la vie, sans toucher au cerveau.

    ``observer`` est appele a chaque pas d'entrainement (``on_step`` de
    ``train_repaired``) : il compare l'ensemble des cles d'aretes a celui du pas
    precedent et note le pas de naissance. Les slots sont append-only dans
    ``Brain`` : un slot garde son arete, donc la cle est un identifiant stable.
    """

    def __init__(self) -> None:
        self.naissance: dict[tuple[int, int], int] = {}
        for s, t in ((0, k) for k in range(2, 8)):
            self.naissance[(s, t)] = 0
        for s in range(2, 8):
            self.naissance[(s, 1)] = 0
        self.connues = set(self.naissance)
        self.trace: list[dict] = []

    def observer(self, brain, step: int, _x) -> None:
        cles = {
            (int(s), int(t))
            for s, t in zip(
                brain.edge_index[0, : brain.ne].tolist(),
                brain.edge_index[1, : brain.ne].tolist(),
            )
        }
        neuves = cles - self.connues
        if neuves:
            self.trace.append({"pas": int(step), "aretes": sorted(neuves)[:12], "n": len(neuves)})
            for cle in neuves:
                self.naissance.setdefault(cle, int(step))
            self.connues |= neuves


def genealogie_par_corpus(brain, fenetres: list[dict], professeur_path, limite: int = 400) -> dict:
    """Quelle famille du corpus pousse le plus chaque arete vivante.

    Rejeu du corpus d'entrainement, une fenetre a la fois, avec la MEME perte
    que la distillation (KL eleve || professeur). Pour chaque arete on cumule
    ``|gradient|`` par famille : l'exemple qui a sculpte l'arete est celui dont
    le gradient est le plus fort, mesure, pas suppose.
    """
    from teacher import BlackboxTeacher

    prof = BlackboxTeacher.from_file(professeur_path, split="train", hidden_dim=int(brain.dim))
    dim = int(brain.vocab)
    familles: dict[int, Counter] = defaultdict(Counter)
    maxima: dict[int, float] = defaultdict(float)
    detail: dict[int, dict] = {}
    brain.train()
    for f in fenetres[: int(limite)]:
        x = torch.tensor([f["ids"]], dtype=torch.long)
        brain.zero_grad(set_to_none=True)
        logits = brain(x, grow=False, trace=False)[0]
        with torch.no_grad():
            t_logits = prof.forward(x)
        logp = F.log_softmax(logits[:, 1:], dim=-1)
        logq = F.log_softmax(t_logits, dim=-1)
        loss = (logp.exp() * (logp - logq)).sum(-1).mean()
        loss.backward()
        grad = brain._edge_mask.grad
        if grad is not None:
            g = grad.detach().abs().tolist()
            for e in range(int(brain.ne)):
                valeur = float(g[e])
                if valeur <= 0.0:
                    continue
                familles[e][f["famille"]] += valeur
                if valeur > maxima[e]:
                    maxima[e] = valeur
                    detail[e] = {"famille": f["famille"], "fenetre": list(f["ids"])}
        if len(familles) and len(detail) % 32 == 0:
            gc.collect()
    brain.zero_grad(set_to_none=True)
    gc.collect()
    brain.eval()
    return {
        "familles": {
            e: [list(kv) for kv in compteur.most_common(3)] for e, compteur in familles.items()
        },
        "meilleur": detail,
        "maxima": {e: round(v, 6) for e, v in maxima.items()},
    }


# ---------------------------------------------------------------------------
# C1 : la chirurgie (cause ou correlation)
# ---------------------------------------------------------------------------
def copie(brain):
    """Une copie independante du cerveau (jamais l'original)."""
    fresh = type(brain)(**copy.deepcopy(brain.config()))
    fresh.load_state_dict({k: v.clone() for k, v in brain.state_dict().items()})
    fresh.ne = int(brain.ne)
    fresh.clock = int(brain.clock)
    fresh._rebuild_edge_keys()
    fresh.eval()
    return fresh


@torch.no_grad()
def _proba(brain, prefix: list[int]) -> torch.Tensor:
    brain.eval()
    _logits, etat, _ = brain(
        torch.tensor([list(prefix)], dtype=torch.long), grow=False, return_state=True
    )
    return torch.softmax(brain.predict(etat)[0], -1)


def chirurgie(brain, prefix: list[int], attendu: int, predit: int,
              slots: list[int], facteurs=(0.5, 0.1, 0.0)) -> dict:
    """Attenuer/couper des aretes sur une copie : la reponse tombe-t-elle ?

    Trois doses (moitie, dixieme, coupe) et un controle : les memes doses sur
    des aretes tirees au hasard parmi les vivantes. Sans ce controle, une
    ablation qui change la sortie ne prouve rien -- le reseau est non lineaire
    et n'importe quelle coupure deplace quelque chose.
    """
    alea = torch.randperm(int(brain.ne))[: len(slots)].tolist()
    resultats = []
    for nom, liste in (("accusees", list(slots)), ("controle", alea)):
        for facteur in facteurs:
            essai = copie(brain)
            with torch.no_grad():
                for slot in liste:
                    if 0 <= int(slot) < int(essai.ne):
                        essai._edge_mask[int(slot)] *= float(facteur)
            probs = _proba(essai, prefix)
            resultats.append(
                {
                    "groupe": nom,
                    "facteur": float(facteur),
                    "p_attendu": round(float(probs[attendu]), 4),
                    "p_predit": round(float(probs[predit]), 4),
                    "gagnant": int(probs.argmax()),
                    "corrige": bool(int(probs.argmax()) == int(attendu)),
                }
            )
    return {
        "aretes": list(slots),
        "controle": alea,
        "avant": {
            "p_attendu": round(float(_proba(brain, prefix)[attendu]), 4),
            "p_predit": round(float(_proba(brain, prefix)[predit]), 4),
        },
        "essais": resultats,
    }


# ---------------------------------------------------------------------------
# CLI : une reponse reelle, sa genealogie, et sa chirurgie
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="S14 : microscope du traducteur")
    parser.add_argument("--traduit", required=True)
    parser.add_argument("--professeur", required=True)
    parser.add_argument("--exemples", type=int, default=5)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    from repaired_mycelia import load_brain

    brain = load_brain(args.traduit)
    vocab = list(read_json(LAB / "vocab.json")["vocab"])
    if int(brain.vocab) != len(vocab):
        vocab = [str(i) for i in range(int(brain.vocab))]
    val = fenetres_professeur(args.professeur, split="val")
    mesure = mesurer(brain, val)
    print("[mesure] top-1 %.2f %% | unique %.2f %% | CE %.3f (%d positions uniques)"
          % (100 * mesure["top1"], 100 * mesure["top1_unique"], mesure["ce"], mesure["n_unique"]))

    cas = echecs(brain, val, args.exemples)
    detail = []
    for cas_ in cas:
        verdict = classer(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"])
        slots = [a["slot"] for a in verdict["faux"]["aretes"][:5]]
        chir = chirurgie(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"], slots)
        detail.append(
            {
                "prefixe": [vocab[t] for t in cas_["prefixe"]],
                "attendu": vocab[cas_["attendu"]],
                "predit": vocab[cas_["predit"]],
                "etiquette": verdict["etiquette"],
                "canaux_faux": verdict["canaux_faux"],
                "aretes_accusees": [
                    {
                        "arete": "%s->%s" % (a["source"], a["cible"]),
                        "contribution": a["contribution"],
                        "force": a["force"],
                    }
                    for a in verdict["faux"]["aretes"][:5]
                ],
                "noeuds": verdict["faux"]["noeuds_source"][:5],
                "chirurgie": chir,
            }
        )
        print("  %-26s attendu %-10s predit %-10s  %s"
              % (" ".join(vocab[t] for t in cas_["prefixe"])[-26:],
                 vocab[cas_["attendu"]], vocab[cas_["predit"]], verdict["etiquette"]))

    rapport = {"traduit": Path(args.traduit).name, "mesure": mesure, "cas": detail}
    if args.out:
        write_json(args.out, rapport)
        print("[microscope] %s" % args.out)


if __name__ == "__main__":
    main()
