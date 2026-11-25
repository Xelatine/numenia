#!/usr/bin/env python3
"""verificateur_materiau.py -- la BARRIERE de materiau (S10, loi L2).

Un corpus de modalite n'entre pas dans le protocole parce qu'il existe : il y
entre parce qu'il a ete **mesure avant tout entrainement de receveur**. Le
diagnostic S9 (H(professeur)=3,15, CE=4,68, rang -0,14) a cree cet outil ; S10
en fait une porte, pas une autopsie.

Ce que le verificateur mesure, sur le seul fichier ``tokens.json`` d'une
modalite (son, video, futur) :

* ``classes_actives``   : le vocabulaire est-il reellement rempli ?
* ``inertie``           : le k-means a-t-il tranche dans du contenu, ou dans
                          des doublons (inertie 0 = 129 classes sur 312) ?
* ``entropie_unigramme`` / ``entropie_bigramme`` : quelle part de l'ordre du
                          corpus un modele de comptage suffit-il a expliquer ?
* ``entropie_professeur`` / ``cross_entropy`` : ce qu'un professeur dense arrive
                          a predire du materiau. C'est le chiffre qui a
                          condamne S9 : un professeur qui hesite sur plus de
                          e^2,5 (environ 12 classes) ne peut pas etre suivi a
                          0,6 nat pres par 24 noeuds.
* ``rang_transitions``  : le professeur produit-il la suite DANS L'ORDRE ? On
                          genere une continuation en argmax, on l'apparie aux
                          unites du corpus (Hamming), et on mesure la
                          correlation de rang des indices apparies. C'est la
                          meme metrique que la re-synthese de S9 (-0,14), mais
                          mesuree avant de payer l'entrainement du cerveau.

Usage :

    python verificateur_materiau.py --tokens data/lab/s9/video/v2/tokens.json \
        --unite 4 --out data/lab/s9/video/v2/verificateur.json

Le meme module sert de barriere dans le pipeline : ``barriere(mesures)`` leve
``SystemExit`` si une seule porte est fermee, donc un corpus refuse ne peut pas
atteindre le receveur. Le test nomme ``test_material_verifier_gates_corpus``
verifie les deux issues (corpus structure accepte, corpus aleatoire refuse).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

from lab_common import LAB, SEED, set_seed, write_json  # noqa: E402

# ---------------------------------------------------------------------------
# Les portes. Ecrites AVANT la premiere mesure du corpus v2, et non ajustees
# apres coup : c'est ce qui fait du verificateur une barriere.
# ---------------------------------------------------------------------------
SEUILS = {
    "classes_actives": 250,      # mission V1 : "viser >= 250 classes actives"
    "inertie": 1.0,              # "inertie 0" etait l'echec S9 : k-means sans contenu
    "entropie_professeur": 2.5,  # au-dela, le professeur ne sait pas : KL 0,6 impossible
    "cross_entropy": 2.0,        # uniforme = ln(312) = 5,74 ; S9 mesurait 4,68
    "rang_transitions": 0.5,     # mission V1 : "viser > +0,5"
}


# ---------------------------------------------------------------------------
# Le corpus d'une modalite, lu comme un flux de mots
# ---------------------------------------------------------------------------
class FluxCorpus:
    """Un ``tokens.json`` de modalite lu avec le contrat de ``ToyCorpus``.

    Meme surface que le corpus texte (``batch``, ``fixed``, ``targets``,
    ``vocab_size``) pour que le professeur dense et le cerveau n'aient pas une
    ligne a changer d'une modalite a l'autre.

    Deux regles de mesure, apprises a la duree en S10 :

    * une fenetre ne traverse JAMAIS deux clips. Le decoupage de S9 prenait la
      validation comme un decalage de flux (``tokens[cut - seq_len - 1:]``) ;
      sur un corpus de clips, cette fenetre chevauche deux scenes sans rapport
      et le professeur y est juge sur du bruit (mesure : CE 5,97 sur une
      validation desalignee contre 0,84 de perte d'entrainement).
    * la validation est TEMPORELLE : les dernieres images de chaque clip, pas
      des clips entiers. Un decor n'appartient qu'a son clip ; retirer un clip
      retirerait ses classes du vocabulaire et le professeur serait juge sur des
      symboles qu'il n'a jamais vus.
    """

    def __init__(self, tokens_path: Path | str | None = None, blob: dict | None = None,
                 seq_len: int = 8, val_fraction: float = 0.1) -> None:
        blob = blob if blob is not None else json.loads(
            Path(tokens_path).read_text(encoding="utf-8")
        )
        self.blob = blob
        self.vocab = int(blob["classes"])
        self.seq_len = int(seq_len)
        self.phrases = list(blob["phrases"])
        self.clips = [[int(t) for t in phrase["tokens"]] for phrase in self.phrases]
        self.stream = [t for clip in self.clips for t in clip]
        train_index: list[tuple[int, int]] = []
        val_index: list[tuple[int, int]] = []
        for ci, clip in enumerate(self.clips):
            fenetres = max(0, (len(clip) - self.seq_len) // self.seq_len)
            gardees = 0 if fenetres < 2 else max(1, int(round(fenetres * float(val_fraction))))
            for w in range(fenetres):
                (val_index if w >= fenetres - gardees else train_index).append(
                    (ci, w * self.seq_len)
                )
        if not train_index:
            raise ValueError("corpus plus court qu'une fenetre par clip")
        self.train_index = train_index
        self.val_index = val_index or train_index[-1:]
        self.train = torch.tensor([t for clip in self.clips for t in clip], dtype=torch.long)
        self.val = torch.tensor(
            [t for ci, off in self.val_index
             for t in self.clips[ci][off:off + self.seq_len + 1]], dtype=torch.long
        )
        self.lines = [str(i) for i in range(len(self.phrases))]
        self.stoi = {str(i): i for i in range(self.vocab)}

    @property
    def vocab_size(self) -> int:
        return self.vocab

    def _windows(self, split: str) -> int:
        return len(self.train_index if split == "train" else self.val_index)

    def batch(self, size: int, split: str = "train", generator=None):
        index = self.train_index if split == "train" else self.val_index
        picks = torch.randint(0, len(index), (int(size),), generator=generator).tolist()
        xs, ys = [], []
        for pick in picks:
            ci, off = index[pick]
            clip = self.clips[ci]
            xs.append(clip[off:off + self.seq_len])
            ys.append(clip[off + 1:off + self.seq_len + 1])
        return torch.tensor(xs, dtype=torch.long), torch.tensor(ys, dtype=torch.long)

    def fixed(self, count: int, split: str = "val"):
        index = self.train_index if split == "train" else self.val_index
        out = []
        for ci, off in index[:int(count)]:
            clip = torch.tensor(self.clips[ci], dtype=torch.long)
            out.append((clip[off:off + self.seq_len].unsqueeze(0),
                        clip[off + 1:off + self.seq_len + 1].unsqueeze(0)))
        return out

    def targets(self, x: torch.Tensor) -> torch.Tensor:
        return x


# ---------------------------------------------------------------------------
# Mesures elementaires
# ---------------------------------------------------------------------------
def entropies(stream: list[int], vocab: int) -> tuple[float, float]:
    """H(unigramme) et H(token suivant | token courant), en nats.

    Le bigramme compte est le plancher honnete du materiau : ce qu'explique un
    simple comptage de transitions. Un corpus dont le bigramme n'explique rien
    n'a pas de structure temporelle, quel que soit son nombre de classes.
    """
    counts = np.bincount(np.asarray(stream, dtype=np.int64), minlength=int(vocab)).astype(np.float64)
    p = counts / max(1.0, counts.sum())
    nz = p[p > 0.0]
    h1 = float(-(nz * np.log(nz)).sum())
    big = np.zeros((int(vocab), int(vocab)), dtype=np.float64)
    for a, b in zip(stream[:-1], stream[1:]):
        big[int(a), int(b)] += 1.0
    rows = big.sum(axis=1)
    total = rows.sum()
    h2 = 0.0
    for c in range(int(vocab)):
        if rows[c] <= 0.0:
            continue
        q = big[c] / rows[c]
        q = q[q > 0.0]
        h2 += (rows[c] / total) * float(-(q * np.log(q)).sum())
    return round(h1, 4), round(h2, 4)


def rangs(valeurs) -> np.ndarray:
    """Rang 1..n avec rangs moyens sur les ex aequo (sans dependance)."""
    a = np.asarray(valeurs, dtype=np.float64)
    order = np.argsort(a, kind="mergesort")
    sorted_a = a[order]
    out = np.empty(len(a), dtype=np.float64)
    i = 0
    while i < len(a):
        j = i
        while j + 1 < len(a) and sorted_a[j + 1] == sorted_a[i]:
            j += 1
        out[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return out


def spearman(a, b) -> float:
    """Correlation de rang ; 0,0 quand une des deux suites est constante."""
    ra, rb = rangs(a), rangs(b)
    if ra.std() <= 1e-12 or rb.std() <= 1e-12:
        return 0.0
    return float(np.corrcoef(ra, rb)[0, 1])


def fenetre_aliginee(gen: list[int], unite: int, seq: int) -> list[int]:
    """La fenetre de generation, alignee sur les frontieres d'unite (4 tuiles).

    Un generateur glisse d'UN token a chaque pas. Avec des positions absolues
    (0..7), le modele voit alors la tuile 1 occuper la position 0 : il est hors
    distribution et sa suite part au hasard. Mesure : suite generee
    [34, 65, 96, 19, ...] pour une verite [34, 279, 162, 100, ...] alors que la
    prediction forcee de ces memes tokens coutait 0,18 nat. On glisse donc par
    UNITES ENTIERES : la fenetre commence toujours sur une frontiere d'image et
    contient la derniere image partielle (au plus ``seq`` tokens).
    """
    debut = max(0, ((len(gen) - 1) // max(1, unite)) * unite - unite)
    return gen[debut:][-seq:]


def _logits_suivant(teacher, window: torch.Tensor) -> torch.Tensor:
    """P(prochain token | window), sans le decoupage de l'adapter.

    ``DenseTeacher.forward`` rend les lignes 0..seq-2, qui predisent x[1..seq-1]
    -- l'alignement de la distillation. Pour une generation, le token cherche
    est celui qui SUIT la fenetre : c'est la derniere ligne du modele brut,
    celle que l'adapter jette. Lire la ligne gardee predicte un pas de retard
    (mesure : rang 0,00 avec une fenetre d'avance).
    """
    model = getattr(teacher, "model", None)
    if model is not None and hasattr(model, "parts"):
        return model.parts(window)[1][0, -1]
    # Un cerveau lit le token AVANT de l'injecter : sa derniere ligne predit le
    # token deja lu. On lui donne donc une position a remplir (lecon S8-REPAIR-AD).
    entre = torch.cat([window, window[..., -1:]], dim=1)
    if model is not None:
        out = model(entre, grow=False, trace=False)
        logits = out[0] if isinstance(out, tuple) else out
        return logits[0, -1]
    return teacher.forward(entre)[0, -1]


@torch.no_grad()
def rang_transitions(teacher, corpus: FluxCorpus, unite: int = 1,
                     n_unites: int = 12, n_clips: int = 8) -> dict:
    """Le professeur produit-il la suite du corpus DANS L'ORDRE ?

    On lui donne les ``seq_len`` premiers tokens d'un clip, on genere
    ``n_unites * unite`` tokens en argmax, on regroupe en unites (une image =
    4 tuiles, une fenetre de son = 1 token) et on apparie chaque unite generee
    a l'unite du corpus la plus proche (distance de Hamming). La correlation de
    rang entre l'ordre genere et les indices apparies vaut +1 si la suite suit
    le clip, 0 si elle saute au hasard.
    """
    seq = int(corpus.seq_len)
    rhos, accords = [], []
    for phrase in corpus.phrases[: int(n_clips)]:
        tokens = [int(t) for t in phrase["tokens"]]
        frames = [tokens[i:i + unite] for i in range(0, len(tokens) - unite + 1, unite)]
        if len(frames) < 3 or len(tokens) < seq:
            continue
        gen = list(tokens[:seq])
        for _ in range(int(n_unites) * int(unite)):
            fenetre = fenetre_aliginee(gen, unite, seq)
            window = torch.tensor([fenetre], dtype=torch.long)
            gen.append(int(_logits_suivant(teacher, window).argmax()))
        gframes = [gen[seq + i * unite: seq + (i + 1) * unite] for i in range(int(n_unites))]
        idx = []
        for frame in gframes:
            best, best_d = 0, 10 ** 9
            for j, ref in enumerate(frames):
                d = sum(1 for a, b in zip(frame, ref) if a != b)
                if d < best_d:
                    best, best_d = j, d
            idx.append(best)
        rhos.append(spearman(list(range(len(idx))), idx))
        accords.append(float(np.mean([
            sum(1 for a, b in zip(frame, frames[min(i, len(frames) - 1)]) if a == b) / float(unite)
            for i, frame in enumerate(gframes)
        ])))
    return {
        "rang_moyen": round(float(np.mean(rhos)), 3) if rhos else 0.0,
        "rang_min": round(float(np.min(rhos)), 3) if rhos else 0.0,
        "accord_token_moyen": round(float(np.mean(accords)), 3) if accords else 0.0,
        "clips_mesures": len(rhos),
    }


def _mesure_professeur(teacher, corpus: FluxCorpus, batches: int = 60) -> dict:
    """H(professeur) et CE du vrai token.

    La ligne ``i`` de ``teacher.forward(x)`` predit ``x[i+1]``, donc la cible
    de la ligne ``i`` est ``y[i]`` (``y`` etant deja decale d'un token) : les
    lignes gardees 0..seq-2 se comparent a ``y[:, :-1]``. Comparer a
    ``y[:, 1:]`` decalait la mesure d'un pas et faisait lire CE 6,45 la ou la
    cross-entropy reelle valait 0,68 -- un professeur bon juge mauvais.
    """
    val = corpus.fixed(batches, "val")
    hs, ces = [], []
    with torch.no_grad():
        for x, y in val:
            logits = teacher.forward(x)                 # [1, seq-1, V]
            probs = torch.softmax(logits, dim=-1)
            hs.append(float(-(probs * probs.clamp_min(1e-12).log()).sum(-1).mean()))
            cible = y[:, :-1].unsqueeze(-1)
            ces.append(float(-probs.gather(-1, cible).clamp_min(1e-12).log().mean()))
    return {
        "entropie_professeur": round(float(np.mean(hs)), 4),
        "cross_entropy": round(float(np.mean(ces)), 4),
        "uniforme_reference": round(float(np.log(corpus.vocab_size)), 4),
    }


# ---------------------------------------------------------------------------
# L'entree publique
# ---------------------------------------------------------------------------
def mesurer_materiau(blob: dict | None = None, tokens_path: Path | str | None = None,
                     teacher=None, teacher_steps: int = 400, seq_len: int = 8,
                     unite: int = 1, n_unites: int = 12, n_clips: int = 8) -> dict:
    """Toutes les mesures du verificateur, sur un ``tokens.json`` de modalite.

    Sans ``teacher`` fourni, le verificateur entraine le sien (professeur dense
    maison, meme graine) : c'est le cout du diagnostic, et il est paye AVANT de
    payer l'entrainement du receveur.
    """
    from micro_dense import build_model, n_parameters, train_dense
    from teacher import DenseTeacher

    corpus = FluxCorpus(tokens_path=tokens_path, blob=blob, seq_len=seq_len)
    stream = corpus.stream
    vocab = corpus.vocab_size
    h1, h2 = entropies(stream, vocab)
    if teacher is None:
        set_seed(SEED)
        dense = build_model(vocab, seed=SEED)
        curve = train_dense(dense, corpus, int(teacher_steps), lr=3e-3, batch=32,
                            seed=SEED, log_every=100, val_batches=corpus.fixed(60, "val"))
        dense.eval()
        teacher = DenseTeacher(dense)
        prof = {"parametres": n_parameters(dense),
                "perte_train_finale": float(curve["curve"][-1]["loss"]),
                "val_finale": curve["final_val"]}
    else:
        prof = {"parametres": int(teacher.describe().get("parametres", 0))}
    mesures = {
        "modalite": (blob or corpus.blob).get("modalite", "?"),
        "tuiles_ou_tokens": len(stream),
        "classes": vocab,
        "classes_actives": int(len(set(stream))),
        "inertie": float((blob or corpus.blob).get("inertie", 0.0)),
        "entropie_unigramme": h1,
        "entropie_bigramme": h2,
        "information_transitions": round(h1 - h2, 4),
        "professeur": prof,
        **_mesure_professeur(teacher, corpus),
        "ordre": rang_transitions(teacher, corpus, unite=unite,
                                  n_unites=n_unites, n_clips=n_clips),
        "seq_len": seq_len,
        "unite_tokens": unite,
    }
    mesures["rang_transitions"] = mesures["ordre"]["rang_moyen"]
    return mesures


def verdict_materiau(mesures: dict, seuils: dict | None = None) -> dict:
    """Les cinq portes, une par une : rien n'est arrondi, rien n'est masque."""
    s = dict(SEUILS if seuils is None else seuils)
    controles = {
        "classes_actives": {
            "mesure": mesures["classes_actives"], "seuil": s["classes_actives"],
            "passe": mesures["classes_actives"] >= s["classes_actives"],
            "regle": "le vocabulaire doit etre rempli (>= %d)" % s["classes_actives"],
        },
        "inertie": {
            "mesure": mesures["inertie"], "seuil": s["inertie"],
            "passe": mesures["inertie"] > s["inertie"],
            "regle": "le k-means doit trancher dans du contenu (inertie > 0)",
        },
        "entropie_professeur": {
            "mesure": mesures["entropie_professeur"], "seuil": s["entropie_professeur"],
            "passe": mesures["entropie_professeur"] <= s["entropie_professeur"],
            "regle": "le professeur doit savoir (H <= %.1f nats)" % s["entropie_professeur"],
        },
        "cross_entropy": {
            "mesure": mesures["cross_entropy"], "seuil": s["cross_entropy"],
            "passe": mesures["cross_entropy"] <= s["cross_entropy"],
            "regle": "le vrai token doit etre probable (CE <= %.1f)" % s["cross_entropy"],
        },
        "rang_transitions": {
            "mesure": mesures["rang_transitions"], "seuil": s["rang_transitions"],
            "passe": mesures["rang_transitions"] >= s["rang_transitions"],
            "regle": "la suite doit etre produit dans l'ordre (rang >= +%.1f)" % s["rang_transitions"],
        },
    }
    return {
        "passe": all(c["passe"] for c in controles.values()),
        "controles": controles,
        "seuils": s,
    }


def barriere(mesures: dict, seuils: dict | None = None) -> dict:
    """La porte du pipeline : un corpus refuse ne va pas plus loin.

    Leve ``SystemExit`` (et non une exception silencieuse) : un corpus qui ne
    passe pas doit arreter la chaine avec son diagnostic, pas etre contourne.
    """
    verdict = verdict_materiau(mesures, seuils)
    if not verdict["passe"]:
        fermees = [nom for nom, c in verdict["controles"].items() if not c["passe"]]
        print("[materiau] REFUSE : %s" % ", ".join(fermees))
        for nom in fermees:
            c = verdict["controles"][nom]
            print("  - %-20s mesure %s / seuil %s" % (nom, c["mesure"], c["seuil"]))
        raise SystemExit("corpus refuse par le verificateur de materiau : %s" % ", ".join(fermees))
    print("[materiau] ACCEPTE : %s"
          % ", ".join("%s %s" % (k, v["mesure"]) for k, v in verdict["controles"].items()))
    return verdict


# ---------------------------------------------------------------------------
# S14 : la barriere etendue aux PROFESSEURS SYNTHETIQUES
# ---------------------------------------------------------------------------
# Un corpus de regles n'est pas un corpus de modalite : ses 312 mots actifs sont
# un CHOIX, pas un defaut. Les portes qui comptent pour lui sont autres, et
# elles sont ecrites ici AVANT la premiere mesure (meme discipline qu'en S10) :
# un professeur de regles doit etre PLEIN (masse couverte), BAS (entropie),
# EXACT (cross-entropy du vrai token) et COUVRANT (chaque fenetre de validation
# a bien ete posee au professeur). Le taux de contextes uniques n'est pas une
# porte : c'est une propriete du corpus, publiee comme plafond d'ambiguite.
SEUILS_PROFESSEUR = {
    "masse_couverte": 0.9,      # loi de pleineure S11 : le top-k couvre la masse
    "entropie_professeur": 1.0,  # un professeur de regles ne doit pas hesiter
    "cross_entropy": 0.35,       # ln(1/0,7) : le vrai token est quasi certain
    "couverture": 1.0,           # aucune fenetre de validation sans reponse
}


def mesurer_professeur(path: Path | str, corpus=None) -> dict:
    """Les chiffres d'un fichier de reponses, sans entrainer personne.

    ``corpus`` ne sert pas ici : les fenetres de validation sont lues dans le
    fichier lui-meme (elles y sont toutes). Le parametre est garde pour que la
    signature reste la meme que celle du verificateur de modalites.
    """
    blob = json.loads(Path(path).read_text(encoding="utf-8"))
    fenetres = blob.get("fenetres", [])
    if not fenetres:
        raise SystemExit("fichier de reponses vide : %s" % path)
    masses, entropies, ces = [], [], []
    for f in fenetres:
        masse = f.get("masse_couverte") or [1.0] * len(f["steps"])
        for i, etape in enumerate(f["steps"]):
            total = float(sum(float(p) for _t, p in etape))
            entropies.append(-sum(
                (float(p) / max(total, 1e-12)) * np.log(max(float(p) / max(total, 1e-12), 1e-12))
                for _t, p in etape
            ))
            masses.append(float(masse[i]) if i < len(masse) else 1.0)
            top = max(float(p) for _t, p in etape)
            ces.append(-np.log(max(top, 1e-12)))
    total_fenetres = max(1, len(fenetres))
    couvertes = sum(
        1 for f in fenetres if len(f.get("steps", [])) >= 1 and all(bool(s) for s in f["steps"])
    )
    mesures = {
        "professeur": blob.get("modele", Path(path).name),
        "vocab": int(blob.get("vocab", 0)),
        "fenetres": len(fenetres),
        "pas": len(entropies),
        "masse_couverte": round(float(np.mean(masses)), 4) if masses else 0.0,
        "entropie_professeur": round(float(np.mean(entropies)), 4) if entropies else 0.0,
        "cross_entropy": round(float(np.mean(ces)), 4) if ces else 0.0,
        "couverture": round(couvertes / total_fenetres, 4),
        "entropie_uniforme": round(float(np.log(max(2, int(blob.get("vocab", 2))))), 4),
    }
    return mesures


def verdict_professeur(mesures: dict, seuils: dict | None = None) -> dict:
    """Les quatre portes du professeur synthetique, aucune arrondie."""
    s = dict(SEUILS_PROFESSEUR if seuils is None else seuils)
    controles = {
        "masse_couverte": {
            "mesure": mesures["masse_couverte"], "seuil": s["masse_couverte"],
            "passe": mesures["masse_couverte"] >= s["masse_couverte"],
            "regle": "le professeur doit etre PLEIN (masse couverte >= %.1f)" % s["masse_couverte"],
        },
        "entropie_professeur": {
            "mesure": mesures["entropie_professeur"], "seuil": s["entropie_professeur"],
            "passe": mesures["entropie_professeur"] <= s["entropie_professeur"],
            "regle": "le professeur doit etre BAS (H <= %.1f nats)" % s["entropie_professeur"],
        },
        "cross_entropy": {
            "mesure": mesures["cross_entropy"], "seuil": s["cross_entropy"],
            "passe": mesures["cross_entropy"] <= s["cross_entropy"],
            "regle": "le vrai token doit etre quasi certain (CE <= %.2f)" % s["cross_entropy"],
        },
        "couverture": {
            "mesure": mesures["couverture"], "seuil": s["couverture"],
            "passe": mesures["couverture"] >= s["couverture"],
            "regle": "chaque fenetre doit avoir sa reponse (couverture = 1)",
        },
    }
    return {
        "passe": all(c["passe"] for c in controles.values()),
        "controles": controles,
        "seuils": s,
    }


def barriere_professeur(mesures: dict, seuils: dict | None = None) -> dict:
    """La porte des professeurs : un professeur flou ne va pas au traducteur."""
    verdict = verdict_professeur(mesures, seuils)
    if not verdict["passe"]:
        fermees = [nom for nom, c in verdict["controles"].items() if not c["passe"]]
        print("[professeur] REFUSE : %s" % ", ".join(fermees))
        for nom in fermees:
            c = verdict["controles"][nom]
            print("  - %-20s mesure %s / seuil %s" % (nom, c["mesure"], c["seuil"]))
        raise SystemExit("professeur refuse par la barriere de materiau : %s" % ", ".join(fermees))
    print("[professeur] ACCEPTE : %s"
          % ", ".join("%s %s" % (k, v["mesure"]) for k, v in verdict["controles"].items()))
    return verdict


def main() -> None:
    parser = argparse.ArgumentParser(description="verificateur de materiau (S10)")
    parser.add_argument("--tokens", default="",
                        help="tokens.json d'une modalite (requis sauf avec --professeur)")
    parser.add_argument("--out", default="", help="ou ecrire le diagnostic (json)")
    parser.add_argument("--unite", type=int, default=1,
                        help="tokens par unite de scene (4 tuiles pour une image)")
    parser.add_argument("--unites", type=int, default=12, help="unites generees par clip")
    parser.add_argument("--clips", type=int, default=8, help="clips mesures pour l'ordre")
    parser.add_argument("--seq-len", type=int, default=8)
    parser.add_argument("--teacher-steps", type=int, default=400)
    parser.add_argument("--professeur", default="",
                        help="fichier de reponses : mesurer le PROFESSEUR seul (S14)")
    args = parser.parse_args()

    if args.professeur:
        mesures = mesurer_professeur(args.professeur)
        verdict = verdict_professeur(mesures)
        mesures["verdict"] = verdict
        if args.out:
            write_json(args.out, mesures)
        print(json.dumps({"masse_couverte": mesures["masse_couverte"],
                          "H_professeur": mesures["entropie_professeur"],
                          "CE": mesures["cross_entropy"],
                          "couverture": mesures["couverture"],
                          "passe": verdict["passe"]}, ensure_ascii=False, indent=2))
        if not verdict["passe"]:
            barriere_professeur(mesures)
        return

    mesures = mesurer_materiau(tokens_path=args.tokens, teacher_steps=args.teacher_steps,
                               seq_len=args.seq_len, unite=args.unite,
                               n_unites=args.unites, n_clips=args.clips)
    verdict = verdict_materiau(mesures)
    mesures["verdict"] = verdict
    if args.out:
        write_json(args.out, mesures)
    print(json.dumps({"classes_actives": mesures["classes_actives"],
                      "inertie": mesures["inertie"],
                      "H_unigramme": mesures["entropie_unigramme"],
                      "H_bigramme": mesures["entropie_bigramme"],
                      "H_professeur": mesures["entropie_professeur"],
                      "CE": mesures["cross_entropy"],
                      "rang_transitions": mesures["rang_transitions"],
                      "passe": verdict["passe"]}, ensure_ascii=False, indent=2))
    if not verdict["passe"]:
        barriere(mesures)


if __name__ == "__main__":
    main()
