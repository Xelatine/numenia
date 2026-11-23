#!/usr/bin/env python3
"""S9-V -- tokenizer visuel : la deuxieme modalite non-texte (gabarit du son).

Rien dans le protocole ne parle de mots, ni de son, ni d'images. Il demande une
suite de symboles discrets et un professeur qui predit le suivant. Le son a
fourni les symboles par fenetres temporelles (50 ms) et un k-means ; ici la seule
chose qui change est **l'extraction** : des tuiles au lieu de fenetres.

1. ``synthese``  : un corpus video SYNTHETIQUE (regles, deterministe) : 60 clips
   de 14 images 64x64, trois decors qui alternent et un objet qui se deplace.
   Le corpus n'est pas stocke : il est rejoue depuis la graine (regles + seed),
   donc le depot reste leger.
2. ``decoupe``   : 4 tuiles de 32x32 par image -> 7 traits par tuile -> k-means
   maison a 312 classes. Un clip devient une phrase de tokens.
3. ``distille``  : professeur dense sur le flux de tokens, receveur NUMENIA
   vierge, protocole S8 inchange (a1b1g0, 600 pas, KL).
4. ``resynthese``: le cerveau genere une suite de tokens, chaque classe redevient
   sa tuile prototype, les tuiles redeviennent des images -- et la structure
   (ordre des decors, alternance) est comparee a celle du corpus.

La lecon du son est appliquee d'emblee : l'unite significative doit tenir dans
le contexte. Un decor dure 2 images ; 4 tuiles par image et un contexte de 8
tokens couvrent donc 2 images pleines -- l'alternance est dans le contexte. En
tuiles de 8x8 (64 par image), un contexte de 8 n'aurait vu qu'un huitieme
d'image et aucune scene, exactement comme les fenetres de 25 ms ne contenaient
aucun battement.

Tout tourne sur CPU : numpy pour les images, torch pour le k-means et le cerveau,
PIL seulement pour ecrire l'image de comparaison.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from lab_common import LAB, SEED, kmeans, set_seed, write_json
from repaired_mycelia import build_repaired, load_brain, save_brain, train_repaired
from s5_common import kl_direction, topk_overlap
from s9_audio import autocorrelation, pic_periode
from teacher import DenseTeacher

SIDE = 64            # image 64x64
TILE = 32            # tuile 32x32 -> 4 tuiles par image
TILES_PER_FRAME = (SIDE // TILE) ** 2
K_CLASSES = 312      # le meme vocabulaire que le texte et le son
N_CLIPS = 120   # 60 clips donnaient ~11 exemples par classe : trop peu pour 312 classes
FRAMES = 14          # images par clip
SEQ_LEN = 8          # un contexte = 2 images
TRAIN_STEPS = 600
TEACHER_STEPS = 400
BATCH_SIZE = 16
NUMENIA_LR = 2e-3
NUMENIA_WD = 0.01

OUT = LAB / "s9" / "video"
TOKENS = OUT / "tokens.json"
PROTOS = OUT / "prototypes.npz"
CORPUS = OUT / "corpus.json"

DECORS = ("rayures verticales", "rayures horizontales", "damier")


# ---------------------------------------------------------------------------
# 1. Corpus synthetique (rejouable depuis la graine)
# ---------------------------------------------------------------------------
def decor(kind: int, period: int = 8, phase: int = 0, size: int = SIDE) -> np.ndarray:
    """Un des trois decors, en niveaux de gris 0..1.

    La periode et la phase varient d'un clip a l'autre : sans cela le corpus
    synthetique n'avait que 129 apparences de tuile distinctes pour 312 classes
    demandees (inertie 0), et le vocabulaire etait a moitie vide.
    """
    yy, xx = np.mgrid[0:size, 0:size]
    if kind == 0:      # rayures verticales
        return (((xx // period) + phase) % 2).astype(np.float32) * 0.5 + 0.25
    if kind == 1:      # rayures horizontales
        return (((yy // period) + phase) % 2).astype(np.float32) * 0.5 + 0.25
    return ((((xx // period) + (yy // period)) + phase) % 2).astype(np.float32) * 0.5 + 0.25


def clip(seed: int) -> tuple[np.ndarray, dict]:
    """Un clip : un decor qui alterne toutes les 2 images, un objet qui avance.

    Le decor est tire une fois (periode, phase) ; l'objet change de taille et de
    hauteur d'un clip a l'autre ; un bruit faible rend les tuiles distinctes sans
    toucher a la structure -- c'est elle que le cerveau doit apprendre.
    """
    rng = np.random.default_rng(seed)
    first = int(rng.integers(0, len(DECORS)))
    ordre = [first, (first + int(rng.integers(1, 3))) % len(DECORS)]
    period = int(rng.choice([4, 8, 16]))
    phase = int(rng.integers(0, 2))
    taille = int(rng.choice([16, 20, 24, 28]))
    haut = int(rng.choice([8, 16, 24, 32]))
    # Le bruit reste quasi nul : a 0,02-0,05 il rendait chaque tuile unique et la
    # suite de classes devenait indiscernable du hasard (KL 1,20, top-3 0,00).
    # La variete doit venir des PARAMETRES du clip (decor, periode, phase, objet,
    # hauteur, luminosite), qui sont stables sur 14 images -- donc apprenables.
    bruit = float(rng.uniform(0.001, 0.004))
    delta = float(rng.choice([-0.06, 0.0, 0.06]))
    frames = np.zeros((FRAMES, SIDE, SIDE), dtype=np.float32)
    scenes = []
    fond = [decor(scene, period, phase) for scene in ordre]
    for f in range(FRAMES):
        slot = (f // 2) % 2
        scenes.append(ordre[slot])
        image = (fond[slot] + delta).copy()
        image += rng.normal(0.0, bruit, image.shape).astype(np.float32)
        # L'objet : un carre clair qui traverse l'image d'un bord a l'autre.
        left = int(round((f / max(1, FRAMES - 1)) * (SIDE - taille)))
        image[haut:haut + taille, left:left + taille] = 0.95
        frames[f] = np.clip(image, 0.0, 1.0)
    meta = {"clip": seed, "decors": [DECORS[s] for s in ordre], "scenes": scenes,
            "periode_decor": period, "phase": phase, "objet": taille,
            "duree_images": FRAMES}
    return frames, meta


def synthese(args) -> None:
    """Ecrire la DESCRIPTION du corpus (les images se rejouent depuis la graine)."""
    OUT.mkdir(parents=True, exist_ok=True)
    meta = []
    for index in range(int(args.count)):
        _frames, info = clip(SEED + index)
        meta.append(info)
    write_json(CORPUS, {
        "side": SIDE, "tile": TILE, "tiles_par_image": TILES_PER_FRAME,
        "images_par_clip": FRAMES, "decors": list(DECORS),
        "note": "corpus synthetique deterministe : images rejouees depuis la graine",
        "clips": meta,
    })
    print("[synthese] %d clips de %d images %dx%d (rejouables depuis la graine) -> %s"
          % (len(meta), FRAMES, SIDE, SIDE, CORPUS))


# ---------------------------------------------------------------------------
# 2. Decoupe : la seule chose qui change par rapport au son
# ---------------------------------------------------------------------------
def traits(image: np.ndarray) -> np.ndarray:
    """Une ligne de 7 traits par tuile : moyenne, ecart, gradients, contours."""
    rows = []
    for ty in range(0, SIDE, TILE):
        for tx in range(0, SIDE, TILE):
            tile = image[ty:ty + TILE, tx:tx + TILE]
            gx = np.abs(np.diff(tile, axis=1)).mean()
            gy = np.abs(np.diff(tile, axis=0)).mean()
            edge = float((np.abs(np.diff(tile, axis=1)) > 0.2).mean())
            rows.append([
                float(tile.mean()), float(tile.std()), float(tile.min()), float(tile.max()),
                float(gx), float(gy), edge,
            ])
    return np.asarray(rows, dtype=np.float32)


def tuiles(image: np.ndarray) -> np.ndarray:
    """Les 4 tuiles brutes, pour la re-synthese (comme les fenetres du son)."""
    out = []
    for ty in range(0, SIDE, TILE):
        for tx in range(0, SIDE, TILE):
            out.append(image[ty:ty + TILE, tx:tx + TILE].astype(np.float32))
    return np.stack(out)


def decoupe(args) -> None:
    """k-means a 312 classes sur les tuiles : un clip devient une phrase."""
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    feats, raws, owner = [], [], []
    for index in range(len(corpus["clips"])):
        frames, _info = clip(SEED + index)
        for frame in frames:
            feats.append(traits(frame))
            raws.append(tuiles(frame))
            owner.extend([index] * TILES_PER_FRAME)
    X = np.concatenate(feats, axis=0)
    R = np.concatenate(raws, axis=0)
    mu, sigma = X.mean(0), X.std(0) + 1e-6
    Z = (X - mu) / sigma
    labels, centres, inertia = kmeans(Z, K_CLASSES, iters=args.iters, seed=SEED)

    # Prototype d'une classe : la tuile BRUTE la plus proche du centre. C'est ce
    # qui permet de reconstruire une image, pas seulement une etiquette.
    protos = np.zeros((K_CLASSES, TILE, TILE), dtype=np.float32)
    for classe in range(K_CLASSES):
        members = np.flatnonzero(labels == classe)
        if members.size == 0:
            continue
        distance = np.linalg.norm(Z[members] - centres[classe], axis=1)
        protos[classe] = R[members[int(np.argmin(distance))]]
    np.savez_compressed(PROTOS, protos=protos, mu=mu, sigma=sigma)

    owner = np.asarray(owner)
    phrases = []
    for index in range(len(corpus["clips"])):
        ids = labels[owner == index].tolist()
        info = corpus["clips"][index]
        phrases.append({"clip": index, "decors": info["decors"], "scenes": info["scenes"],
                        "tokens": ids})
    write_json(TOKENS, {"side": SIDE, "tile": TILE, "tiles_par_image": TILES_PER_FRAME,
                        "n_tuiles": int(len(labels)), "n_clips": len(phrases),
                        "classes": K_CLASSES, "inertie": round(float(inertia), 2),
                        "phrases": phrases})
    print("[decoupe] %d tuiles, %d classes utilisees sur %d, inertie %.0f"
          % (len(labels), len(set(labels.tolist())), K_CLASSES, inertia))
    print("[decoupe] longueur moyenne d'un clip : %.0f tokens"
          % float(np.mean([len(p["tokens"]) for p in phrases])))


# ---------------------------------------------------------------------------
# 3. Distillation (protocole S8, comme le son)
# ---------------------------------------------------------------------------
class TileCorpus:
    """Le flux de tuiles, lu comme un corpus de mots (meme contrat que ToyCorpus)."""

    def __init__(self, tokens_path: Path | str, seq_len: int = SEQ_LEN,
                 val_fraction: float = 0.1) -> None:
        blob = json.loads(Path(tokens_path).read_text(encoding="utf-8"))
        self.vocab = int(blob["classes"])
        self.seq_len = int(seq_len)
        stream: list[int] = []
        for phrase in blob["phrases"]:
            stream.extend(int(t) for t in phrase["tokens"])
        tokens = torch.tensor(stream, dtype=torch.long)
        cut = max(self.seq_len + 1, int(tokens.numel() * (1.0 - val_fraction)))
        self.train = tokens[:cut]
        self.val = tokens[cut - self.seq_len - 1 :]
        self.lines = [str(i) for i in range(len(blob["phrases"]))]
        self.stoi = {str(i): i for i in range(self.vocab)}

    @property
    def vocab_size(self) -> int:
        return self.vocab

    def _windows(self, split: str) -> int:
        stream = self.train if split == "train" else self.val
        return max(0, (stream.numel() - 1) // self.seq_len)

    def batch(self, size: int, split: str = "train", generator=None):
        stream = self.train if split == "train" else self.val
        windows = self._windows(split)
        if windows == 0:
            raise ValueError("split %s plus court qu'une fenetre" % split)
        starts = torch.randint(0, windows, (int(size),), generator=generator) * self.seq_len
        idx = starts.unsqueeze(1) + torch.arange(self.seq_len).unsqueeze(0)
        return stream[idx], stream[idx + 1]

    def fixed(self, count: int, split: str = "val"):
        stream = self.train if split == "train" else self.val
        out = []
        for w in range(min(int(count), self._windows(split))):
            idx = w * self.seq_len + torch.arange(self.seq_len)
            out.append((stream[idx].unsqueeze(0), stream[idx + 1].unsqueeze(0)))
        return out

    def targets(self, x: torch.Tensor) -> torch.Tensor:
        return x


def mesure(teacher, val, brain, temperature: float = 1.0) -> dict:
    totals = {"kl": 0.0, "identiques": 0.0, "recouvrement": 0.0}
    brain.eval()
    for x, _y in val:
        with torch.no_grad():
            out = brain(x, grow=False, trace=False)
            logits = out[0] if isinstance(out, tuple) else out
            s_logits = logits[:, 1:] / temperature
            t_logits = teacher.forward(x)
            totals["kl"] += kl_direction(t_logits, s_logits, temperature)
            overlap = topk_overlap(t_logits.reshape(-1, t_logits.shape[-1]),
                                   s_logits.reshape(-1, s_logits.shape[-1]))
            totals["identiques"] += overlap["identiques"]
            totals["recouvrement"] += overlap["recouvrement"]
    n = float(max(1, len(val)))
    return {"kl": round(totals["kl"] / n, 4),
            "top3_identiques": round(totals["identiques"] / n, 4),
            "top3_recouvrement": round(totals["recouvrement"] / n, 4)}


def distille(args) -> None:
    """Un receveur vierge apprend la langue des tuiles."""
    from micro_dense import build_model, n_parameters, train_dense

    corpus = TileCorpus(TOKENS)
    val = corpus.fixed(100, "val")
    print("[distille] flux de %d tuiles (vocabulaire %d)"
          % (int(corpus.train.numel() + corpus.val.numel()), corpus.vocab_size))

    set_seed(SEED)
    dense = build_model(corpus.vocab_size, seed=SEED)
    apprendre = train_dense(dense, corpus, args.teacher_steps, lr=3e-3, batch=32,
                            seed=SEED, log_every=100, val_batches=val)
    dense.eval()
    print("[distille] professeur dense : %d parametres, perte finale %.4f"
          % (n_parameters(dense), float(apprendre["curve"][-1]["loss"])))
    teacher = DenseTeacher(dense)

    seed = int(args.seed)
    set_seed(seed)
    brain = build_repaired(
        corpus.vocab_size, seed=seed, two_speeds=True,
        overrides={"n_nodes": 24, "max_edges": 220, "max_population": 24,
                   "max_node_births": 0},
    )
    trained = train_repaired(
        brain, corpus, args.steps, lr=NUMENIA_LR, batch=BATCH_SIZE, seed=seed,
        log_every=100, weight_decay=NUMENIA_WD, val_batches=val, lifecycle_every=100,
        teacher=teacher, alpha=1.0, beta=1.0, gamma=0.0, temperature=1.0,
        projector_init="random", restore_best=True,
    )
    fidelite = mesure(teacher, val, brain)
    kl = fidelite["kl"]
    verdict = "🟢" if kl < 0.6 else ("🟡" if kl < 1.0 else "🔴")
    result = {
        "modalite": "video (decors qui alternent, objet qui avance)",
        "tokenizer": {"classes": corpus.vocab_size, "tuile": TILE, "image": SIDE,
                      "tokens_par_image": TILES_PER_FRAME,
                      "contexte_images": SEQ_LEN / TILES_PER_FRAME,
                      "methode": "k-means sur 7 traits par tuile"},
        "professeur": {"type": "dense maison sur tuiles",
                       "parametres": n_parameters(dense),
                       "perte_finale": float(apprendre["curve"][-1]["loss"])},
        "seed_receveur": seed,
        "entrainement": {"best_val": trained["best_val"], "best_step": trained["best_step"],
                         "seconds": trained["seconds"]},
        "fidelite": fidelite,
        "verdict": verdict,
        "protocole": "S8 inchange : pool 24 vierge, a1b1g0, 600 pas, KL(prof ‖ cerveau)",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "resultat_video.json", result)
    save_brain(OUT / "recipient_video.pt", brain, step=trained["best_step"],
               extra={"type": "brain", "seed": seed, "modalite": "video"})
    print("[distille] KL=%.4f top3_identiques=%.4f -> %s"
          % (kl, fidelite["top3_identiques"], verdict))


# ---------------------------------------------------------------------------
# 4. Re-synthese : le cerveau voit, on regarde
# ---------------------------------------------------------------------------
def signature(image: np.ndarray) -> np.ndarray:
    """La signature du DECOR d'une image : les deux tuiles de fond.

    Prendre les quatre tuiles mesurait surtout la position de l'objet (le carre
    clair), donc la suite des etiquettes ne montrait plus l'alternance des
    decors : elle montrait l'objet qui avance. Le fond d'une tuile est sa
    variance faible ; les deux tuiles les plus calmes sont le decor.
    """
    t = traits(image)
    order = np.argsort(t[:, 1])
    return np.concatenate([t[i] for i in order[:2]])


def scenes_estimees(sigs: np.ndarray, centres: np.ndarray) -> list[int]:
    """Ranger chaque image dans le decor dont la signature est la plus proche."""
    d = ((sigs[:, None, :] - centres[None, :, :]) ** 2).sum(-1)
    return d.argmin(1).tolist()


def structure(sequence: list[int], hop: float = 1.0) -> dict:
    """Periode d'alternance d'une suite d'etiquettes de decor (en images)."""
    if len(set(sequence)) < 2:
        return {"periode_images": None, "contraste": 0.0, "changements": 0}
    x = np.asarray(sequence, dtype=np.float32)
    x = (x == x[0]).astype(np.float32)  # 1 pour le premier decor, 0 pour l'autre
    if x.size < 8:
        return {"periode_images": None, "contraste": 0.0, "changements": 0}
    pic = pic_periode(autocorrelation(x), hop)
    return {"periode_images": pic["periode_ms"], "contraste": pic["contraste"],
            "changements": int((np.diff(x) != 0).sum())}


def rangs(values: list[int]) -> np.ndarray:
    """Rang de chaque valeur (1..n), sans dependance externe."""
    order = np.argsort(np.asarray(values))
    out = np.empty(len(values), dtype=np.float64)
    out[order] = np.arange(1, len(values) + 1)
    return out


def correspondance(frames_gen: np.ndarray, frames_ref: np.ndarray) -> dict:
    """Chaque image generee, appariee a l'image du corpus qui lui ressemble le plus.

    C'est la version image de la mesure de rythme du son : si la progression des
    images generee suit l'ordre du clip, la structure est la ; si elle saute au
    hasard, les indices apparies seront disperses et la correlation de rang
    proche de zero.
    """
    diff = ((frames_gen[:, None, :, :] - frames_ref[None, :, :, :]) ** 2).mean(axis=(2, 3))
    idx = diff.argmin(1)
    dist = diff.min(1)
    a = rangs(list(range(len(idx))))
    b = rangs([int(i) for i in idx])
    r = float(np.corrcoef(a, b)[0, 1]) if len(idx) > 2 else 0.0
    hasard = float(((frames_ref[0][None] - frames_ref) ** 2).mean(axis=(1, 2)).mean())
    return {
        "indices_apparies": [int(i) for i in idx],
        "distance_moyenne": round(float(dist.mean()), 5),
        "distance_reference_aleatoire": round(hasard, 5),
        "correlation_rang": round(r, 3),
    }


def resynthese(args) -> None:
    """Faire voir le cerveau, reconstruire les images, comparer la structure."""
    from PIL import Image

    blob = json.loads(TOKENS.read_text(encoding="utf-8"))
    protos = np.load(PROTOS)["protos"]
    brain = load_brain(OUT / "recipient_video.pt")
    brain.eval()

    # Les trois decors du corpus, comme reperes de lecture (et non comme cible).
    sigs_corpus, scenes_corpus, frames_corpus = [], [], []
    for index in range(3):
        frames, _info = clip(SEED + index)
        for frame in frames:
            sigs_corpus.append(signature(frame))
            frames_corpus.append(frame)
    sigs_corpus = np.asarray(sigs_corpus, dtype=np.float32)
    labels, centres, _inertia = kmeans(sigs_corpus, 3, iters=60, seed=SEED)
    scenes_corpus = labels.tolist()

    # Genere des tokens a partir du debut d'un clip entendu a l'entrainement.
    phrase = blob["phrases"][0]["tokens"][:SEQ_LEN]
    generated = list(phrase)
    generator = torch.Generator().manual_seed(int(args.seed))
    for _ in range(int(args.tokens)):
        context = generated[-(SEQ_LEN - 1):]
        feed = context + [context[-1]]  # une position a remplir (lecon du son)
        with torch.no_grad():
            out = brain(torch.tensor([feed], dtype=torch.long), grow=False, trace=False)
            logits = out[0] if isinstance(out, tuple) else out
        row = logits[0, -1] / max(1e-3, float(args.temperature))
        top = torch.topk(row, 8).indices
        choice = int(torch.multinomial(torch.softmax(row[top], dim=-1), 1,
                                       generator=generator))
        generated.append(int(top[choice]))
        if len(generated) >= int(args.tokens):
            break

    # Reconstitution : chaque classe redevient sa tuile prototype.
    n_frames = min(int(args.frames), len(generated) // TILES_PER_FRAME)
    frames_gen = np.zeros((n_frames, SIDE, SIDE), dtype=np.float32)
    for f in range(n_frames):
        for t in range(TILES_PER_FRAME):
            token = generated[f * TILES_PER_FRAME + t]
            ty = (t // (SIDE // TILE)) * TILE
            tx = (t % (SIDE // TILE)) * TILE
            frames_gen[f, ty:ty + TILE, tx:tx + TILE] = protos[token]

    scenes_gen = scenes_estimees(
        np.asarray([signature(f) for f in frames_gen], dtype=np.float32), centres
    )
    # La suite generee est coupee aux images completes ; une image de moins
    # n'est pas une erreur, c'est une tuile en trop.

    # Corpus de reference : les memes images, dans l'ordre d'un clip.
    frames_ref, _info = clip(SEED)
    scenes_ref = scenes_estimees(
        np.asarray([signature(f) for f in frames_ref], dtype=np.float32), centres
    )

    # Image de comparaison : corpus en haut, traduit en bas, x4 pour l'oeil.
    scale = 4
    gap = 8
    width = max(len(frames_ref), n_frames) * (SIDE * scale + gap)
    canvas = np.ones(((FRAMES + int(args.frames)) * (SIDE * scale + gap), width, 3),
                     dtype=np.float32)
    for i, frame in enumerate(frames_ref):
        block = np.repeat(np.repeat(frame, scale, 0), scale, 1)
        canvas[i * (SIDE * scale + gap):(i + 1) * (SIDE * scale + gap) - gap + 0,
               0:block.shape[1]] = block[..., None].repeat(3, axis=2)
    offset = FRAMES * (SIDE * scale + gap)
    for i, frame in enumerate(frames_gen):
        block = np.repeat(np.repeat(frame, scale, 0), scale, 1)
        top = offset + i * (SIDE * scale + gap)
        canvas[top:top + block.shape[0], 0:block.shape[1]] = block[..., None].repeat(3, axis=2)
    path = OUT / "comparaison.png"
    Image.fromarray((np.clip(canvas, 0, 1) * 255).astype(np.uint8)).save(path)

    appariement = correspondance(frames_gen, frames_ref)
    appariement_corpus = correspondance(frames_ref, frames_ref)
    result = {
        "tokens_generes": len(generated),
        "images_regenerees": n_frames,
        "appariement": appariement,
        "appariement_du_corpus_a_lui_meme": appariement_corpus,
        "structure_corpus": structure(scenes_ref),
        "structure_regeneree": structure(scenes_gen),
        "sequence_scenes_corpus": scenes_ref,
        "sequence_scenes_regeneree": scenes_gen,
        "decor_identique_en_proportion": round(
            float(np.mean([a == b for a, b in zip(scenes_ref, scenes_gen)])), 4
        ),
        "image_comparaison": str(path),
    }
    write_json(OUT / "resultat_resynthese.json", result)
    print("[resynthese] %s" % json.dumps(result, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="S9-V : tokenizer visuel")
    sub = parser.add_subparsers(dest="cmd", required=True)

    syn = sub.add_parser("synthese", help="ecrire la description du corpus video")
    syn.add_argument("--count", type=int, default=N_CLIPS)

    dec = sub.add_parser("decoupe", help="k-means 312 classes sur les tuiles")
    dec.add_argument("--iters", type=int, default=40)

    dis = sub.add_parser("distille", help="receveur sur tuiles")
    dis.add_argument("--seed", type=int, default=1)
    dis.add_argument("--steps", type=int, default=TRAIN_STEPS)
    dis.add_argument("--teacher-steps", type=int, default=TEACHER_STEPS)

    res = sub.add_parser("resynthese", help="images regenerees + structure")
    res.add_argument("--tokens", type=int, default=112)
    res.add_argument("--frames", type=int, default=12)
    res.add_argument("--temperature", type=float, default=0.9)
    res.add_argument("--seed", type=int, default=7)

    args = parser.parse_args()
    {"synthese": synthese, "decoupe": decoupe, "distille": distille,
     "resynthese": resynthese}[args.cmd](args)


if __name__ == "__main__":
    main()
