#!/usr/bin/env python3
"""S9-B -- distillation comportementale : le professeur est un FICHIER.

Le protocole S8 distillait un objet (des poids en memoire). Ici le professeur est
ramene a ce qu'il *fait* : pour chaque question du corpus, ses top-k et son
entropie, ecrits une fois pour toutes dans ``reponses.json``. Le fichier voyage,
les dependances non : la machine qui distille n'a besoin ni du modele, ni de son
framework, ni de ses poids.

Deux sous-commandes :

    python s9_blackbox.py generate      # interroge un dense maison (Qwen simule)
    python s9_blackbox.py translate     # distille depuis le seul fichier

La preuve cherchee : un receveur NUMENIA distille a partir des reponses seules
doit atteindre un KL du meme ordre que la traduction par poids du meme donneur.
Si oui, le traducteur est universel **par comportement** et plus seulement par
poids : n'importe quel Transformer dont on peut poser des questions devient un
professeur, y compris un modele qu'on n'a pas le droit de charger chez soi.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from lab_common import LAB, ToyCorpus, set_seed, write_json
from repaired_mycelia import build_repaired, save_brain, train_repaired
from s5_common import kl_direction, topk_overlap
from teacher import BlackboxTeacher

SEQ_LEN = 8
TOP_K = 32
TRAIN_STEPS = 600
BATCH_SIZE = 16
NUMENIA_LR = 2e-3
NUMENIA_WD = 0.01
CORPUS_PATH = LAB / "corpus_toy.txt"
OUT_DIR = LAB / "s9" / "blackbox"
REPONSES = OUT_DIR / "reponses.json"

# Le dense maison qui joue le role du modele exterieur. Il n'est interroge
# qu'une fois, dans ``generate`` ; ``translate`` ne le charge jamais.
DONOR_TAG = "B"
DONOR_LABEL = "dense maison B (joue le role d'un Transformer exterieur)"
N_TRAIN = 600
N_VAL = 100


class FileCorpus:
    """Un corpus fait de questions posees au professeur (aucun mot hors fichier).

    Meme interface que ``ToyCorpus`` pour que ``train_repaired`` n'ait pas une
    ligne a changer : ``batch``, ``fixed``, ``targets``, ``vocab_size``.
    """

    def __init__(self, path: Path | str, seq_len: int = SEQ_LEN) -> None:
        blob = json.loads(Path(path).read_text(encoding="utf-8"))
        self.vocab = int(blob["vocab"])
        self.seq_len = int(blob.get("seq_len", seq_len))
        train = [f["ids"] for f in blob["fenetres"] if f.get("split") == "train"]
        val = [f["ids"] for f in blob["fenetres"] if f.get("split") == "val"]
        self.train = torch.tensor(train, dtype=torch.long)
        self.val = torch.tensor(val, dtype=torch.long)
        if self.train.numel() == 0 or self.val.numel() == 0:
            raise ValueError("le fichier de reponses doit contenir train ET val")
        # Champs attendus ailleurs, remplis par coherence (pas d'usage ici).
        self.stoi = {str(i): i for i in range(self.vocab)}
        self.lines = [str(i) for i in range(int(self.train.shape[0]))]

    @property
    def vocab_size(self) -> int:
        return self.vocab

    def batch(self, size: int, split: str = "train", generator=None):
        stream = self.train if split == "train" else self.val
        idx = torch.randint(0, int(stream.shape[0]), (int(size),), generator=generator)
        x = stream[idx]
        return x, x

    def fixed(self, count: int, split: str = "val"):
        stream = self.train if split == "train" else self.val
        out = []
        for row in range(min(int(count), int(stream.shape[0]))):
            x = stream[row : row + 1]
            out.append((x, x))
        return out

    def targets(self, x: torch.Tensor) -> torch.Tensor:
        return x


def corpus_windows(corpus: ToyCorpus, count: int, split: str) -> list[list[int]]:
    """Fenetres contigues, sans recouvrement, dans l'ordre du flux."""
    stream = corpus.train if split == "train" else corpus.val
    windows = []
    for start in range(0, int(stream.numel()) - SEQ_LEN, SEQ_LEN):
        if len(windows) >= count:
            break
        windows.append(stream[start : start + SEQ_LEN].tolist())
    return windows


def generate(args) -> None:
    """Interroger le dense maison et ecrire ses reponses (top-k + entropie)."""
    from dense_model import load_dense_donor

    corpus = ToyCorpus(seq_len=SEQ_LEN, path=CORPUS_PATH)
    donor = load_dense_donor(LAB / "s8" / "donors" / (DONOR_TAG + ".pt"))
    donor.eval()

    fenetres = []
    for split, count in (("train", args.train), ("val", args.val)):
        for ids in corpus_windows(corpus, count, split):
            x = torch.tensor([ids], dtype=torch.long)
            with torch.no_grad():
                # Le pas i du dense predit le token i+1 : 8 pas pour 8 tokens.
                logits = donor.parts(x)[1][0]
                logp = torch.log_softmax(logits, dim=-1)
                probs = logp.exp()
                steps = []
                entropies = []
                for position in range(logits.shape[0]):
                    row = probs[position]
                    values, indices = torch.topk(row, TOP_K)
                    # Probabilites BRUTES : renormaliser le top-k effacerait la
                    # masse de la queue (~50 % ici) et le fichier mentirait sur
                    # la forme du professeur (KL 4,1 mesure). Le reste est
                    # reparti par l'adapter, pas supprime.
                    steps.append(
                        [[int(i), round(float(v), 6)] for i, v in zip(indices, values)]
                    )
                    entropies.append(round(float(-(row * logp[position]).sum()), 4))
            fenetres.append(
                {"ids": list(ids), "split": split, "steps": steps, "entropie": entropies}
            )

    payload = {
        "modele": DONOR_LABEL,
        "role": "professeur boite noire (Qwen simule)",
        "canal": "fichier de reponses : top-k + entropie, aucun poids",
        "vocab": corpus.vocab_size,
        "seq_len": SEQ_LEN,
        "k": TOP_K,
        "fenetres_train": args.train,
        "fenetres_val": args.val,
        "entropie_moyenne": round(
            sum(e for f in fenetres for e in f["entropie"])
            / max(1, sum(len(f["entropie"]) for f in fenetres)),
            4,
        ),
        "fenetres": fenetres,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_json(REPONSES, payload)
    size = REPONSES.stat().st_size
    print("[generate] %d fenetres, %.0f Ko -> %s" % (len(fenetres), size / 1024, REPONSES))
    print("[generate] entropie moyenne du professeur : %s" % payload["entropie_moyenne"])


def measure(teacher: BlackboxTeacher, val, brain, temperature: float = 1.0) -> dict:
    """KL(receveur || fichier) et accord top-3 sur les questions de validation."""
    totals = {"kl": 0.0, "identiques": 0.0, "recouvrement": 0.0}
    brain.eval()
    for x, _y in val:
        with torch.no_grad():
            out = brain(x, grow=False, trace=False)
            logits = out[0] if isinstance(out, tuple) else out
            s_logits = logits[:, 1:] / temperature
            t_logits = teacher.forward(x)
            totals["kl"] += kl_direction(t_logits, s_logits, temperature)
            overlap = topk_overlap(
                t_logits.reshape(-1, t_logits.shape[-1]),
                s_logits.reshape(-1, s_logits.shape[-1]),
            )
            totals["identiques"] += overlap["identiques"]
            totals["recouvrement"] += overlap["recouvrement"]
    n = float(max(1, len(val)))
    return {
        "kl": round(totals["kl"] / n, 4),
        "top3_identiques": round(totals["identiques"] / n, 4),
        "top3_recouvrement": round(totals["recouvrement"] / n, 4),
    }


def translate(args) -> None:
    """Distiller un receveur a partir du SEUL fichier de reponses.

    Le fichier et le dossier de sortie sont des parametres : c'est ce qui permet
    de traduire un Qwen reel (ou n'importe quelle boite noire) sans changer une
    ligne du traducteur -- il ne sait pas qui a repondu.
    """
    global REPONSES, OUT_DIR
    REPONSES = Path(getattr(args, "reponses", "") or REPONSES)
    OUT_DIR = Path(getattr(args, "out_dir", "") or OUT_DIR)
    if not REPONSES.exists():
        raise SystemExit("fichier absent : %s (lancer generate d'abord)" % REPONSES)
    corpus = FileCorpus(REPONSES)
    val = corpus.fixed(args.val, "val")

    blob = json.loads(REPONSES.read_text(encoding="utf-8"))
    questions = len(FileCorpus(REPONSES).train)
    print("[translate] professeur : %s (%d questions train)" % (blob.get("modele"), questions))

    results = []
    for seed in args.seeds:
        set_seed(seed)
        brain = build_repaired(
            corpus.vocab_size,
            seed=seed,
            two_speeds=True,
            overrides={
                "n_nodes": 24,
                "max_edges": 220,
                "max_population": 24,
                "max_node_births": 0,
            },
        )
        # La boite noire n'a pas d'etat cache a offrir : on aligne des zeros sur
        # la dimension du receveur (gamma=0, le terme ne sert pas) -- sinon
        # train_repaired compare 16 et 32 dimensions.
        train_teacher = BlackboxTeacher.from_file(
            REPONSES, split="train", hidden_dim=int(brain.dim)
        )
        val_teacher = BlackboxTeacher.from_file(
            REPONSES, split="val", hidden_dim=int(brain.dim)
        )
        trained = train_repaired(
            brain,
            corpus,
            args.steps,
            lr=NUMENIA_LR,
            batch=BATCH_SIZE,
            seed=seed,
            log_every=100,
            weight_decay=NUMENIA_WD,
            val_batches=val,
            lifecycle_every=100,
            teacher=train_teacher,  # <- le fichier, pas le modele
            alpha=1.0,
            beta=1.0,
            gamma=0.0,  # a1b1g0, comme le banc S8
            temperature=1.0,
            projector_init="random",
            restore_best=True,
        )
        fidelity = measure(val_teacher, val, brain)
        if train_teacher.misses:
            raise RuntimeError(
                "%d fenetres d'entrainement absentes du fichier" % train_teacher.misses
            )

        # Parite : la meme traduction faite par poids (banc S8 du meme donneur).
        par_poids = []
        for other in (1, 2, 3):
            path = LAB / "s8" / ("bench_%s_seed%d.json" % (DONOR_TAG, other))
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                par_poids.append(data["avant_vie"]["kl_teacher_vers_brain"])

        kl = fidelity["kl"]
        verdict = "🟢" if kl < 0.6 else ("🟡" if kl < 1.0 else "🔴")
        result = {
            "canal": "fichier de reponses (top-k + entropie)",
            "professeur": blob.get("modele"),
            "fichier_reponses": str(REPONSES),
            "projection": blob.get("projection"),
            "poids_vus_par_le_traducteur": False,
            "seed_receveur": seed,
            "fenetres_train": len(train_teacher.table),
            "fenetres_val": len(val_teacher.table),
            "pas_demandes": int(args.steps),
            "entrainement": {
                "best_val": trained["best_val"],
                "best_step": trained["best_step"],
                "seconds": trained["seconds"],
            },
            "fidelite": fidelity,
            "par_poids_meme_donneur": par_poids,
            "verdict": verdict,
        }
        path = OUT_DIR / ("resultat_seed%d.json" % seed)
        write_json(path, result)
        save_brain(
            OUT_DIR / ("recipient_blackbox_seed%d.pt" % seed),
            brain,
            step=trained["best_step"],
            extra={
                "type": "brain",
                "seed": seed,
                "canal": "blackbox",
                "teacher": DONOR_LABEL,
            },
        )
        print(
            "  [seed%d] KL=%s top3_identiques=%s top3_neuf=%s -> %s"
            % (
                seed,
                fidelity["kl"],
                fidelity["top3_identiques"],
                fidelity["top3_recouvrement"],
                path.name,
            )
        )
        results.append(result)

    h = OUT_DIR / "blackbox.md"
    lignes = [
        "# S9-B -- distillation comportementale",
        "",
        "Le professeur n'a ete vu qu'a travers un fichier de reponses.",
        "",
        "| Semence | KL fichier | Top-3 identiques | Par poids (meme donneur) | Verdict |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        ref = ", ".join(str(v) for v in r["par_poids_meme_donneur"]) or "-"
        f = r["fidelite"]
        lignes.append(
            "| %d | %s | %s | %s | %s |"
            % (r["seed_receveur"], f["kl"], f["top3_identiques"], ref, r["verdict"])
        )
    h.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print("[translate] tableau -> %s" % h)


def main() -> None:
    parser = argparse.ArgumentParser(description="S9-B : distillation comportementale")
    sub = parser.add_subparsers(dest="cmd", required=True)

    gen = sub.add_parser("generate", help="interroger le dense maison et ecrire ses reponses")
    gen.add_argument("--train", type=int, default=N_TRAIN)
    gen.add_argument("--val", type=int, default=N_VAL)

    tra = sub.add_parser("translate", help="distiller depuis le fichier seul")
    tra.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    tra.add_argument("--steps", type=int, default=TRAIN_STEPS)
    tra.add_argument("--val", type=int, default=100)
    tra.add_argument("--reponses", default="", help="fichier de reponses (defaut : S9 dense B)")
    tra.add_argument("--out-dir", default="", help="dossier des resultats")

    args = parser.parse_args()
    if args.cmd == "generate":
        generate(args)
    else:
        translate(args)


if __name__ == "__main__":
    main()
