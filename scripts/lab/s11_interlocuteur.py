#!/usr/bin/env python3
"""S11 -- rendre le traduit *interlocuteur* : distiller la bonne cible.

Le probleme mesure avant cette session : le traduit de Qwen (KL 0,80 annoncee)
repond « chat et poisson crie souvent » a « il y a neuf ». Ni le cerveau ni la
tete de lecture ne sont en cause (elle lit bien les 24 noeuds). La cause est dans
la CIBLE d'entrainement :

    le fichier de reponses de Qwen ne couvre que ~13 % de sa masse sur nos 312
    symboles (le reste part dans ses 151 936 tokens). ``BlackboxTeacher`` en
    mode brut repartit les 87 % manquants UNIFORMEMENT sur tout notre
    vocabulaire : le professeur devient quasi uniforme (H 5,65 / 5,74) et
    l'eleve apprend surtout a etre uniforme. La KL 0,80 mesure cette
    ressemblance-la, pas le savoir.

Ce script garde le fichier intact (loi L1 : probabilites brutes, jamais gonflees)
et change UNE chose : le denominateur de la distillation. En mode
``conditionnelle``, on divise par la masse qui tombait vraiment sur notre
vocabulaire -- c'est-a-dire qu'on demande au cerveau : « sachant que le prochain
symbole est l'un des notres, lequel Qwen prefere-t-il ? ». La question qu'on lui
pose vraiment, au lieu d'une distribution a 87 % inventee.

Il compare les deux cibles sur la meme validation, puis interroge le cerveau sur
les prefixes qui comptent (dont « il y a neuf » -> « dix », le controle S9-Q).

    python s11_interlocuteur.py --cible conditionnelle --steps 600 --seed 1
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import torch  # noqa: E402

from lab_common import LAB, ToyCorpus, set_seed, write_json  # noqa: E402
from repaired_mycelia import build_repaired, save_brain, train_repaired  # noqa: E402
from s5_common import kl_direction, topk_overlap  # noqa: E402
from s9_blackbox import REPONSES, FileCorpus, measure  # noqa: E402
from teacher import BlackboxTeacher  # noqa: E402

SEQ = 8
TOP_K = 32
NUMENIA_LR = 2e-3
NUMENIA_WD = 0.01
BATCH_SIZE = 16
OUT_DIR = LAB / "s11"

# Les prefixes du controle. « il y a neuf » -> « dix » est le cas valide par
# S9-Q sur le fichier de Qwen : si le cerveau le dit, le savoir a passe.
PREFIXES = [
    "il y a neuf",
    "le chat dort",
    "la fille regarde la lune",
    "mon frère arrive demain",
    "le chien court",
]


def interroger(brain, corpus: ToyCorpus, prefixes, top: int = 4) -> list:
    """Top-k du cerveau apres le prefixe complet (le vrai pas suivant)."""
    brain.eval()
    lignes = []
    for texte in prefixes:
        ids = corpus.encode(texte)
        with torch.no_grad():
            _logits, etat, _trace = brain(
                torch.tensor([ids], dtype=torch.long), grow=False, return_state=True
            )
            logits = brain.predict(etat)[0].float()
        probs = torch.softmax(logits, -1)
        lignes.append(
            {
                "prefixe": texte,
                "top": [
                    {"token": corpus.vocab[int(i)], "p": round(float(probs[i]), 4)}
                    for i in torch.topk(probs, top).indices
                ],
                "entropie": round(float(-(probs * probs.clamp_min(1e-12).log()).sum()), 4),
            }
        )
    return lignes


def main() -> None:
    parser = argparse.ArgumentParser(description="S11 : distiller la cible conditionnelle")
    parser.add_argument("--reponses", default=str(REPONSES))
    parser.add_argument("--cible", default="conditionnelle", choices=["brute", "conditionnelle"])
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--steps", type=int, default=600)
    parser.add_argument("--nodes", type=int, default=24)
    parser.add_argument("--edges", type=int, default=220)
    parser.add_argument(
        "--lecture",
        type=int,
        default=0,
        help="largeur de la tete de lecture (0 = dim, comportement historique)",
    )
    parser.add_argument("--sortie", default="")
    args = parser.parse_args()

    fichier = Path(args.reponses)
    if not fichier.exists():
        raise SystemExit("fichier absent : %s" % fichier)
    corpus = FileCorpus(fichier)
    val = corpus.fixed(100, "val")
    train_corpus = ToyCorpus(seq_len=SEQ, path=LAB / "corpus_toy.txt")  # seulement le vocabulaire

    set_seed(args.seed)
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
    teacher = BlackboxTeacher.from_file(
        fichier, split="train", hidden_dim=int(brain.dim), cible=args.cible
    )
    val_teacher = BlackboxTeacher.from_file(
        fichier, split="val", hidden_dim=int(brain.dim), cible=args.cible
    )

    print(
        "[%s] %s, %d fenetres train, %d val, cible=%s, %d noeuds"
        % (
            fichier.name,
            "Qwen (boite noire)",
            len(teacher.table),
            len(val_teacher.table),
            args.cible,
            args.nodes,
        )
    )
    debut = time.perf_counter()
    trained = train_repaired(
        brain,
        corpus,
        int(args.steps),
        lr=NUMENIA_LR,
        batch=BATCH_SIZE,
        seed=args.seed,
        log_every=100,
        weight_decay=NUMENIA_WD,
        val_batches=val,
        lifecycle_every=100,
        teacher=teacher,
        alpha=1.0,
        beta=1.0,
        gamma=0.0,
        temperature=1.0,
        projector_init="random",
        restore_best=True,
    )
    # ``restore_best`` rend un cerveau (eventuellement reconstruit) : c'est lui
    # qu'on sauve, jamais la variable locale restée au dernier pas.
    brain = trained.get("brain", brain)
    secondes = round(time.perf_counter() - debut, 1)
    if teacher.misses:
        raise RuntimeError("%d fenetres d'entrainement absentes du fichier" % teacher.misses)

    suffixe = args.cible[:3] + ("_l%d" % int(args.lecture) if int(args.lecture) else "")
    nom = args.sortie or str(OUT_DIR / ("recipient_qwen_%s_seed%d.pt" % (suffixe, args.seed)))
    Path(nom).parent.mkdir(parents=True, exist_ok=True)
    save_brain(
        nom,
        brain,
        step=trained["best_step"],
        extra={
            "type": "brain",
            "seed": args.seed,
            "canal": "blackbox-conditionnel",
            "cible": args.cible,
            "professeur": fichier.name,
        },
    )
    # On remesure sur le fichier RELU : c'est ce cerveau-la que le chat chargera.
    # (Mesurer l'objet en memoire juste apres l'entrainement a deja donne un
    # nombre different du fichier : on ne publie que ce qui est rechargeable.)
    from repaired_mycelia import load_brain

    brain = load_brain(nom)

    # La mesure publiee (cible brute) reste la reference : on la donne toujours.
    # Et la mesure TRAIN dit si le modele a au moins fitte ce qu'il a vu : c'est
    # la que se voit un manque de capacite (top-3 train bas = il n'apprend rien).
    brut = measure(
        BlackboxTeacher.from_file(fichier, split="val", hidden_dim=int(brain.dim), cible="brute"),
        val,
        brain,
    )
    cond = measure(
        BlackboxTeacher.from_file(
            fichier, split="val", hidden_dim=int(brain.dim), cible="conditionnelle"
        ),
        val,
        brain,
    )
    train_brut = measure(
        BlackboxTeacher.from_file(fichier, split="train", hidden_dim=int(brain.dim), cible="brute"),
        corpus.fixed(400, "train"),
        brain,
    )
    sondes = interroger(brain, train_corpus, PREFIXES)

    resultat = {
        "schema": "numenia.interlocuteur/1",
        "traduit": Path(nom).name,
        "professeur": fichier.name,
        "cible": args.cible,
        "seed": args.seed,
        "noeuds": int(args.nodes),
        "aretes": int(args.edges),
        "lecture": int(getattr(brain, "read_width", brain.dim)),
        "pas_demandes": int(args.steps),
        # ``train_repaired`` rend le cerveau dans son dictionnaire : on ne garde
        # que les nombres, sinon le JSON ne s'ecrit pas.
        "entrainement": {
            "best_val": trained.get("best_val"),
            "best_step": trained.get("best_step"),
            "seconds": trained.get("seconds"),
        },
        "secondes": secondes,
        "kl_val_cible_brute": brut["kl"],
        "kl_val_cible_conditionnelle": cond["kl"],
        "kl_train_cible_brute": train_brut["kl"],
        "top3_train_recouvrement_brut": train_brut["top3_recouvrement"],
        "top3_identiques_brut": brut["top3_identiques"],
        "top3_recouvrement_brut": brut["top3_recouvrement"],
        "top3_identiques_cond": cond["top3_identiques"],
        "top3_recouvrement_cond": cond["top3_recouvrement"],
        "sondes": sondes,
    }
    chemin = Path(nom).with_suffix(".json")
    write_json(chemin, resultat)

    print(
        "  KL val : brut %.4f | conditionnel %.4f   (top-3 brut %.3f / cond %.3f)"
        % (brut["kl"], cond["kl"], brut["top3_recouvrement"], cond["top3_recouvrement"])
    )
    print(
        "  fit TRAIN : KL brut %.4f | top-3 %.3f  (bas = capacite insuffisante, pas surapprentissage)"
        % (train_brut["kl"], train_brut["top3_recouvrement"])
    )
    print("  %d pas en %s s (meilleur pas %s)" % (args.steps, secondes, trained["best_step"]))
    for sonde in sondes:
        print(
            "  %-28s -> %s   H=%.2f"
            % (
                sonde["prefixe"],
                " · ".join("%s(%.2f)" % (t["token"], t["p"]) for t in sonde["top"]),
                sonde["entropie"],
            )
        )
    print("  cerveau : %s" % nom)
    print("  mesures : %s" % chemin)


if __name__ == "__main__":
    main()
