#!/usr/bin/env python3
"""S10-V -- la video REFIRE : un corpus qui a quelque chose a dire.

S9 avait la bonne machine et le mauvais materiau : le diagnostic a mesure
H(professeur)=3,15, CE=4,68 et un rang de -0,14 sur un corpus ou 129 apparences
de tuile occupaient 312 classes, ou un objet de 10 px se deplacait en continu
et ou un bruit de 0,001 a 0,004 rendait chaque tuile unique. Le protocole etait
innocent ; c'est le corpus qui ne disait rien.

La v2 applique les trois echecs de S9, point par point :

1. **contre "129 classes sur 312, inertie 0"** -- 120 decors distincts
   (motif x periode x niveau x luminosite, chacun avec son repere statique) et
   un alphabet de 12 formes franches : les tuiles se distinguent par du
   CONTENU mesurable, pas par du bruit.
2. **contre "le bruit tient lieu de variete"** -- aucun bruit. La variete vient
   de parametres de clip (decor, fenetre de depart, sens), stables sur 14
   images. Une image est donc une fonction deterministe de (decor, etat).
3. **contre "la metrique regarde l'objet au lieu du decor"** -- la metrique de
   succes est la correlation de rang de l'ORDRE des images (S9 : -0,14).

La grammaire est un FLIP-BOOK : trois tuiles portent le decor (immobile, c'est
l'identite de la scene) et la quatrieme est une fenetre qui fait defiler un
alphabet de 12 formes, une par image, dans un sens choisi par clip. L'etat
temporel tient donc dans une seule tuile, avec une apparence propre par forme :
c'est ce qui manquait a l'objet de 10 px de la premiere version, dont les
traits de tuile ne distinguaient pas deux cases (mesure : 16 images ambigues sur
272, professeur bloque a H=3,03).

Pourquoi cette forme de recit et pas un objet qui traverse : une statistique de
tuile est invariante par translation dans un motif periodique. Un petit objet
deplace de 16 px donne exactement les memes sept traits -- le k-means ne peut
pas le voir. Une forme PLEINE, a fort contraste, change la moyenne, l'ecart,
les gradients et les contours de la tuile : l'etat devient lisible.

    python s10_video.py synthese        # decrit le corpus (rejouable)
    python s10_video.py decoupe         # k-means 312 + tokens
    python s10_video.py verifie         # LE VERIFICATEUR, avant tout cerveau
    python s10_video.py distille        # professeur + receveur pool 24, 600 pas
    python s10_video.py resynthese      # images regenerees + rang + PNG

``distille`` appelle la barriere : un corpus refuse par le verificateur ne peut
pas atteindre le receveur (loi L2, testee par test_material_verifier_gates_corpus).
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
from teacher import DenseTeacher
from verificateur_materiau import FluxCorpus, barriere, fenetre_aliginee, mesurer_materiau

SIDE = 64            # image 64x64
TILE = 32            # 4 tuiles par image
TILES_PER_FRAME = (SIDE // TILE) ** 2
GRID = 4             # grille 4x4 de cases de 16 px (pour le repere des decors)
CELL = SIDE // GRID
K_CLASSES = 312
N_CLIPS = 120
N_THEMES = 120       # un decor par clip : aucune image n'est partagee
ALPHABET = 14        # formes distinctes : aucune image ne se repete dans un clip
FRAMES = 14          # un tour complet du RECIT, sans recouvrement
SEQ_LEN = 8          # 2 images de contexte (4 tuiles par image)
TRAIN_STEPS = 600
TEACHER_STEPS = 400
BATCH_SIZE = 16
NUMENIA_LR = 2e-3
NUMENIA_WD = 0.01
N_GEN_FRAMES = 12    # images regenerees : la suite continue du corpus, sans rebouclage

OUT = LAB / "s9" / "video" / "v2"
TOKENS = OUT / "tokens.json"
PROTOS = OUT / "prototypes.npz"
CORPUS = OUT / "corpus.json"
COMPARAISON = LAB / "s9" / "video" / "comparaison_v2.png"

MOTIFS = ("rayures verticales", "rayures horizontales", "damier", "treillis")
LUMINOSITES = (-0.06, -0.03, 0.0, 0.03, 0.06)
# L'ORDRE DU RECIT : une suite fixe de 12 formes, la meme pour tous les clips.
# Ce n'est pas l'ordre des tailles (qui demanderait une arithmetique "+1" a un
# modele de 16 dimensions), c'est une CHAINE de 12 liens : forme -> forme
# suivante. Un modele n'a qu'a retenir douze transitions, ce qui est a sa
# portee ; la suite reste non triviale pour l'oeil (l'ordre saute d'une forme a
# l'autre). Mesure de la variante "+1 mod 12" : le professeur restait a 1,7 nat
# sur la forme suivante, c'est-a-dire au hasard (ln 12 = 2,48).
RECIT = (3, 9, 0, 12, 5, 1, 10, 7, 13, 2, 8, 4, 11, 6)


def anneau() -> tuple[tuple[int, int], ...]:
    """Les 12 cases du bord, dans l'ordre horaire : ou se pose le repere."""
    cases = [(0, x) for x in range(GRID)]
    cases += [(y, GRID - 1) for y in range(1, GRID)]
    cases += [(GRID - 1, x) for x in range(GRID - 2, -1, -1)]
    cases += [(y, 0) for y in range(GRID - 2, 0, -1)]
    return tuple(cases)


RING = anneau()


# ---------------------------------------------------------------------------
# 1. Le corpus : des decors composes, un alphabet franc, aucun bruit
# ---------------------------------------------------------------------------
def motif_image(motif: int, periode: int, niveau: float) -> np.ndarray:
    """Un decor : un motif periodique et son niveau de gris."""
    yy, xx = np.mgrid[0:SIDE, 0:SIDE]
    if motif == 0:
        masque = (xx // periode) % 2
    elif motif == 1:
        masque = (yy // periode) % 2
    elif motif == 2:
        masque = ((xx // periode) + (yy // periode)) % 2
    else:
        masque = (((xx // periode) + 1) * ((yy // periode) + 1)) % 2
    return (niveau + 0.30 * masque.astype(np.float32)).astype(np.float32)


def theme_image(index: int) -> np.ndarray:
    """Un decor unique : motif x periode x niveau x luminosite + trois reperes.

    Un repere par tuile de decor (une barre de 0,55 a une position propre au
    decor) : c'est ce qui casse l'invariance par translation. Sans lui, deux
    decors de meme motif et de meme periode rendent des tuiles identiques au
    trait pres, et le k-means n'a rien a trancher (mesure v2 sans reperes : 222
    apparences pour 312 classes, inertie 0 -- l'echec S9 sous une autre forme).
    Avec un repere par tuile, chaque clip possede trois tuiles qui n'ont
    qu'a lui : les collisions eventuelles du k-means portent sur des tuiles
    immobiles, dont le successeur est la tuile elle-meme, donc elles ne
    creent aucune ambiguite de prediction.
    """
    motif = index % len(MOTIFS)
    periode = (4, 8)[(index // len(MOTIFS)) % 2]
    niveau = (0.10, 0.20, 0.30)[(index // 8) % 3]
    lumi = LUMINOSITES[(index // 24) % len(LUMINOSITES)]
    image = motif_image(motif, periode, niveau) + lumi
    for j in range(TILES_PER_FRAME - 1):          # la tuile 3 est la fenetre
        ty = (j // (SIDE // TILE)) * TILE
        tx = (j % (SIDE // TILE)) * TILE
        h = (index * 7 + j * 5) % 9
        top = ty + 3 + (h // 3) * 9
        left = tx + 3 + (h % 3) * 6
        # Un repere a 0,55 disparaissait sur les rayures claires (0,66) ; a
        # taille fixe, sa POSITION n'etait pas vue par les sept traits (min,
        # max, moyenne, gradients sont invariants par translation). On fait donc
        # varier sa TAILLE, qui, elle, change la moyenne et les contours :
        # mesure sans cela, 305 apparences pour 312 classes, inertie 0.
        haut = 2 + ((index + 2 * j) % 3)
        large = 4 + ((index + j) % 5)
        image[top:top + haut, left:left + large] = 0.98
    return np.clip(image, 0.0, 1.0).astype(np.float32)


def glyphe(g: int) -> np.ndarray:
    """Une forme PLEINE de 32x32 sur un papier fixe : l'etat se lit d'un coup.

    Un carre dont le cote vaut 8 + g (8 a 21 px), sur un papier fixe a 0,10,
    encre 0,95 : quatorze apparences distinctes, lisibles par les sept traits
    (moyenne, contours, gradients), sans dependre d'une position.

    Le contraste et le papier fixe garantissent qu'une forme n'est jamais
    confondue avec une tuile de decor (0,00 a 0,66) ni avec son repere (18 px a
    0,98) : deux etats du recit ne partagent jamais une classe.
    """
    cote = 8 + int(g)
    tuile = np.full((TILE, TILE), 0.10, dtype=np.float32)
    depart = (TILE - cote) // 2
    tuile[depart:depart + cote, depart:depart + cote] = 0.95
    return tuile


def clip(index: int) -> tuple[np.ndarray, dict]:
    """Un clip : un decor immobile et une fenetre qui suit le RECIT.

    Image ``k`` : trois tuiles de decor + la quatrieme (en bas a droite) qui
    montre la forme ``RECIT[(depart + k) mod 12]``. L'etat tient dans
    l'apparence d'une tuile, donc l'image suivante est une fonction
    deterministe de la forme courante : douze transitions, pas d'arithmetique.
    Aucun bruit : le meme index redonne exactement les memes images.
    """
    decor = index % N_THEMES
    depart = index % ALPHABET
    fond = theme_image(decor)
    frames = np.tile(fond, (FRAMES, 1, 1))
    formes = []
    for f in range(FRAMES):
        g = RECIT[(depart + f) % ALPHABET]
        formes.append(int(g))
        frames[f, TILE:, TILE:] = glyphe(g)
    meta = {
        "clip": int(index),
        "decor": int(decor),
        "motif": MOTIFS[decor % len(MOTIFS)],
        "periode": int((4, 8)[(decor // len(MOTIFS)) % 2]),
        "niveau": float((0.10, 0.20, 0.30)[(decor // 8) % 3]),
        "luminosite": float(LUMINOSITES[(decor // 24) % len(LUMINOSITES)]),
        "depart": int(depart),
        "formes": formes,
        "images": FRAMES,
    }
    return frames, meta


def synthese(args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    metas = []
    for index in range(int(args.count)):
        _frames, info = clip(index)
        metas.append(info)
    write_json(CORPUS, {
        "modalite": "video v2 (flip-book de 14 formes, 120 decors, sans bruit)",
        "side": SIDE, "tile": TILE, "tiles_par_image": TILES_PER_FRAME,
        "images_par_clip": FRAMES, "alphabet": ALPHABET, "decors": N_THEMES,
        "anneau": [list(c) for c in RING], "luminosites": list(LUMINOSITES),
        "note": "corpus synthetique deterministe : images rejouees depuis l'index, aucun bruit",
        "clips": metas,
    })
    print("[synthese] %d clips de %d images %dx%d | %d decors distincts, %d departs -> %s"
          % (len(metas), FRAMES, SIDE, SIDE, len({m["decor"] for m in metas}),
             len({m["depart"] for m in metas}), CORPUS))


# ---------------------------------------------------------------------------
# 2. Decoupe : le meme tokenizer que le texte et le son
# ---------------------------------------------------------------------------
def traits(image: np.ndarray) -> np.ndarray:
    """7 traits par tuile : moyenne, ecart, min, max, deux gradients, contours."""
    rows = []
    for ty in range(0, SIDE, TILE):
        for tx in range(0, SIDE, TILE):
            tuile = image[ty:ty + TILE, tx:tx + TILE]
            gx = np.abs(np.diff(tuile, axis=1)).mean()
            gy = np.abs(np.diff(tuile, axis=0)).mean()
            edge = float((np.abs(np.diff(tuile, axis=1)) > 0.2).mean())
            rows.append([float(tuile.mean()), float(tuile.std()), float(tuile.min()),
                         float(tuile.max()), float(gx), float(gy), edge])
    return np.asarray(rows, dtype=np.float32)


def tuiles(image: np.ndarray) -> np.ndarray:
    out = []
    for ty in range(0, SIDE, TILE):
        for tx in range(0, SIDE, TILE):
            out.append(image[ty:ty + TILE, tx:tx + TILE].astype(np.float32))
    return np.stack(out)


def decoupe(args) -> None:
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    feats, raws, owner = [], [], []
    for index in range(len(corpus["clips"])):
        frames, _info = clip(index)
        for frame in frames:
            feats.append(traits(frame))
            raws.append(tuiles(frame))
            owner.extend([index] * TILES_PER_FRAME)
    X = np.concatenate(feats, axis=0)
    R = np.concatenate(raws, axis=0)
    distants = len({tuple(np.round(row, 5)) for row in X})
    mu, sigma = X.mean(0), X.std(0) + 1e-6
    Z = (X - mu) / sigma
    labels, centres, inertia = kmeans(Z, K_CLASSES, iters=args.iters, seed=SEED)

    protos = np.zeros((K_CLASSES, TILE, TILE), dtype=np.float32)
    for classe in range(K_CLASSES):
        membres = np.flatnonzero(labels == classe)
        if membres.size == 0:
            continue
        distance = np.linalg.norm(Z[membres] - centres[classe], axis=1)
        protos[classe] = R[membres[int(np.argmin(distance))]]
    np.savez_compressed(PROTOS, protos=protos, mu=mu, sigma=sigma)

    owner = np.asarray(owner)
    phrases = []
    for index in range(len(corpus["clips"])):
        ids = labels[owner == index].tolist()
        info = corpus["clips"][index]
        phrases.append({"clip": index, "decor": info["decor"],
                        "formes": info["formes"], "tokens": ids})
    write_json(TOKENS, {
        "modalite": "video v2 (flip-book de 14 formes, 120 decors, sans bruit)",
        "side": SIDE, "tile": TILE, "tiles_par_image": TILES_PER_FRAME,
        "images_par_clip": FRAMES, "n_tuiles": int(len(labels)),
        "n_clips": len(phrases), "classes": K_CLASSES,
        "inertie": round(float(inertia), 2),
        "apparences_distinctes": int(distants),
        "phrases": phrases,
    })
    actives = len(set(labels.tolist()))
    print("[decoupe] %d tuiles, %d apparences distinctes, %d classes actives sur %d, inertie %.0f"
          % (len(labels), distants, actives, K_CLASSES, inertia))


# ---------------------------------------------------------------------------
# 3. Distillation (protocole S8 inchange) -- derriere la barriere
# ---------------------------------------------------------------------------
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


def verifie(args) -> dict:
    """Le verificateur de materiau (V0) : etape obligatoire avant le receveur."""
    mesures = mesurer_materiau(tokens_path=TOKENS, teacher_steps=int(args.teacher_steps),
                               seq_len=SEQ_LEN, unite=TILES_PER_FRAME,
                               n_unites=N_GEN_FRAMES, n_clips=int(args.clips_verifies))
    verdict = barriere(mesures)
    mesures["verdict"] = verdict
    write_json(OUT / "verificateur.json", mesures)
    print("[verifie] -> %s" % (OUT / "verificateur.json"))
    return mesures


def distille(args) -> None:
    """Un receveur vierge apprend la langue des tuiles -- si le materiau passe."""
    from micro_dense import build_model, n_parameters, train_dense

    corpus = FluxCorpus(tokens_path=TOKENS, seq_len=SEQ_LEN)
    val = corpus.fixed(100, "val")
    print("[distille] flux de %d tuiles (vocabulaire %d)"
          % (len(corpus.stream), corpus.vocab_size))

    set_seed(SEED)
    dense = build_model(corpus.vocab_size, seed=SEED)
    apprendre = train_dense(dense, corpus, int(args.teacher_steps), lr=3e-3, batch=32,
                            seed=SEED, log_every=100, val_batches=val)
    dense.eval()
    print("[distille] professeur dense : %d parametres, perte finale %.4f"
          % (n_parameters(dense), float(apprendre["curve"][-1]["loss"])))
    teacher = DenseTeacher(dense)

    # LA BARRIERE : le materiau est mesure avant de payer le receveur.
    mesures = mesurer_materiau(tokens_path=TOKENS, teacher=teacher, seq_len=SEQ_LEN,
                               unite=TILES_PER_FRAME, n_unites=N_GEN_FRAMES,
                               n_clips=int(args.clips_verifies))
    verdict = barriere(mesures, None if not args.seuils_ouverts else {
        "classes_actives": 0, "inertie": 0.0, "entropie_professeur": 99.0,
        "cross_entropy": 99.0, "rang_transitions": -1.0,
    })
    mesures["verdict"] = verdict
    write_json(OUT / "verificateur.json", mesures)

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
    verdict_kl = "🟢" if kl < 0.6 else ("🟡" if kl < 1.0 else "🔴")
    decoupe_info = json.loads(TOKENS.read_text(encoding="utf-8"))
    result = {
        "modalite": "video v2 (flip-book de 14 formes, 120 decors, sans bruit)",
        "tokenizer": {"classes": corpus.vocab_size, "tuile": TILE, "image": SIDE,
                      "tokens_par_image": TILES_PER_FRAME,
                      "contexte_images": SEQ_LEN / TILES_PER_FRAME,
                      "methode": "k-means sur 7 traits par tuile",
                      "apparences_distinctes": decoupe_info.get("apparences_distinctes"),
                      "inertie": decoupe_info.get("inertie")},
        "professeur": {"type": "dense maison sur tuiles",
                       "parametres": n_parameters(dense),
                       "perte_finale": float(apprendre["curve"][-1]["loss"]),
                       "H": mesures["entropie_professeur"],
                       "CE": mesures["cross_entropy"]},
        "materiau": {k: mesures[k] for k in
                     ("classes_actives", "inertie", "entropie_unigramme",
                      "entropie_bigramme", "information_transitions",
                      "rang_transitions", "ordre")},
        "verificateur": {"passe": verdict["passe"],
                         "controles": {k: v["passe"] for k, v in verdict["controles"].items()}},
        "seed_receveur": seed,
        "entrainement": {"best_val": trained["best_val"], "best_step": trained["best_step"],
                         "seconds": trained["seconds"]},
        "fidelite": fidelite,
        "verdict": verdict_kl,
        "critere": {"kl_max": 0.6, "rang_min": 0.5},
        "protocole": "S8 inchange : pool 24 vierge, a1b1g0, 600 pas, KL(prof || cerveau)",
    }
    write_json(OUT / "resultat_video_v2.json", result)
    save_brain(OUT / "recipient_video_v2.pt", brain, step=trained["best_step"],
               extra={"type": "brain", "seed": seed, "modalite": "video_v2"})
    print("[distille] KL=%.4f top3_identiques=%.4f rang_materiau=%+.3f -> %s"
          % (kl, fidelite["top3_identiques"], mesures["rang_transitions"], verdict_kl))


# ---------------------------------------------------------------------------
# 4. Re-synthese : l'ordre doit etre visible
# ---------------------------------------------------------------------------
def correspondance(frames_gen: np.ndarray, frames_ref: np.ndarray) -> dict:
    """Chaque image generee, appariee a l'image du corpus qui lui ressemble le plus.

    C'est la metrique du diagnostic S9 : si la progression generee suit celle du
    clip, les indices apparies montent et la correlation de rang vaut +1 ; si
    elle saute, ils se dispersent et elle tombe vers 0.
    """
    diff = ((frames_gen[:, None, :, :] - frames_ref[None, :, :, :]) ** 2).mean(axis=(2, 3))
    idx = diff.argmin(1)
    dist = diff.min(1)
    order = np.argsort(np.asarray(idx, dtype=np.float64), kind="mergesort")
    tri = np.asarray(idx, dtype=np.float64)[order]
    rang_gen = np.arange(1, len(idx) + 1, dtype=np.float64)
    rang_ref = np.empty(len(idx), dtype=np.float64)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and tri[j + 1] == tri[i]:
            j += 1
        rang_ref[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    r = 0.0
    if len(idx) > 2 and rang_gen.std() > 1e-12 and rang_ref.std() > 1e-12:
        r = float(np.corrcoef(rang_gen, rang_ref)[0, 1])
    return {
        "indices_apparies": [int(i) for i in idx],
        "distance_moyenne": round(float(dist.mean()), 5),
        "correlation_rang": round(r, 3),
    }


def ecrire_png(chemin: Path, image: np.ndarray) -> None:
    """Ecrire un PNG RVB sans aucune bibliotheque (zlib + struct).

    PIL n'existe pas dans l'environnement torch du labo et le projet interdit
    d'installer quoi que ce soit : quinze lignes de la bibliotheque standard
    suffisent, et la re-synthese ne depend plus de l'interpreteur choisi.
    """
    import struct
    import zlib

    hauteur, largeur, _ = image.shape
    brut = b"".join(b"\x00" + image[y].tobytes() for y in range(hauteur))

    def bloc(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0))
    png += bloc(b"IDAT", zlib.compress(brut, 9))
    png += bloc(b"IEND", b"")
    chemin.write_bytes(png)


def resynthese(args) -> None:
    """Le cerveau genere, chaque classe redevient sa tuile, l'ordre est mesure."""
    blob = json.loads(TOKENS.read_text(encoding="utf-8"))
    protos = np.load(PROTOS)["protos"]
    brain = load_brain(OUT / "recipient_video_v2.pt")
    brain.eval()

    frames_ref, meta_ref = clip(0)          # depart 0, sens horaire
    phrase = blob["phrases"][0]["tokens"]
    generated = list(phrase[:SEQ_LEN])
    cible = SEQ_LEN + int(args.frames) * TILES_PER_FRAME
    while len(generated) < cible:
        # Fenetre alignee sur les frontieres d'image : glisser d'un seul token
        # faisait tourner la phase et sortait le cerveau de sa distribution
        # (trouvaille S10, valable pour la re-synthese S9 aussi).
        feed = fenetre_aliginee(generated, TILES_PER_FRAME, SEQ_LEN)
        feed = feed + [feed[-1]]          # une position a remplir (le cerveau lit avant d'injecter)
        with torch.no_grad():
            out = brain(torch.tensor([feed], dtype=torch.long), grow=False, trace=False)
            logits = out[0] if isinstance(out, tuple) else out
        generated.append(int(logits[0, -1].argmax()))   # argmax : ce que le cerveau SAIT

    n_frames = min(int(args.frames), (len(generated) - SEQ_LEN) // TILES_PER_FRAME)
    frames_gen = np.zeros((n_frames, SIDE, SIDE), dtype=np.float32)
    for f in range(n_frames):
        for t in range(TILES_PER_FRAME):
            token = generated[SEQ_LEN + f * TILES_PER_FRAME + t]
            ty = (t // (SIDE // TILE)) * TILE
            tx = (t % (SIDE // TILE)) * TILE
            frames_gen[f, ty:ty + TILE, tx:tx + TILE] = protos[token]

    appariement = correspondance(frames_gen, frames_ref)
    appariement_corpus = correspondance(frames_ref[:n_frames], frames_ref)
    formes_ref = meta_ref["formes"][:n_frames]
    formes_lues = [int(formes_ref[i]) if i < len(formes_ref) else -1
                   for i in appariement["indices_apparies"]]

    # Image de comparaison : corpus en haut, traduit en bas, cote a cote.
    scale, gap = 3, 6
    cellpix = SIDE * scale + gap
    width = max(len(frames_ref), n_frames) * cellpix
    height = 2 * cellpix + gap
    canvas = np.ones((height, width, 3), dtype=np.float32)
    for row, frames in ((0, frames_ref), (1, frames_gen)):
        for i, frame in enumerate(frames):
            block = np.repeat(np.repeat(frame, scale, 0), scale, 1)
            top = row * (cellpix + gap)
            left = i * cellpix
            canvas[top:top + block.shape[0], left:left + block.shape[1]] = \
                block[..., None].repeat(3, axis=2)
    COMPARAISON.parent.mkdir(parents=True, exist_ok=True)
    ecrire_png(COMPARAISON, (np.clip(canvas, 0, 1) * 255).astype(np.uint8))

    suite = [b - a for a, b in zip(formes_lues[:-1], formes_lues[1:])]
    result = {
        "modalite": "video v2 (flip-book)",
        "tokens_generes": len(generated) - SEQ_LEN,
        "images_regenerees": n_frames,
        "appariement": appariement,
        "appariement_du_corpus_a_lui_meme": appariement_corpus,
        "formes_corpus": formes_ref,
        "formes_lues_regenere": formes_lues,
        "pas_de_progression": suite,
        "progression_monotone": round(
            float(np.mean([s == 1 for s in suite])) if suite else 0.0, 3),
        "formes_distinctes_lues": len({f for f in formes_lues if f >= 0}),
        "generation": "argmax (ce que le cerveau sait, pas ce qu'il tire au sort)",
        "image_comparaison": str(COMPARAISON),
    }
    write_json(OUT / "resultat_resynthese_v2.json", result)
    print("[resynthese] rang=%+.3f distance=%.5f images=%d formes=%s -> %s"
          % (appariement["correlation_rang"], appariement["distance_moyenne"], n_frames,
             formes_lues, COMPARAISON))


def main() -> None:
    parser = argparse.ArgumentParser(description="S10-V : corpus video structure")
    sub = parser.add_subparsers(dest="cmd", required=True)

    syn = sub.add_parser("synthese", help="decrire le corpus v2")
    syn.add_argument("--count", type=int, default=N_CLIPS)

    dec = sub.add_parser("decoupe", help="k-means 312 classes sur les tuiles")
    dec.add_argument("--iters", type=int, default=40)

    ver = sub.add_parser("verifie", help="le verificateur de materiau")
    ver.add_argument("--teacher-steps", type=int, default=TEACHER_STEPS)
    ver.add_argument("--clips-verifies", type=int, default=8)

    dis = sub.add_parser("distille", help="professeur + receveur, derriere la barriere")
    dis.add_argument("--seed", type=int, default=1)
    dis.add_argument("--steps", type=int, default=TRAIN_STEPS)
    dis.add_argument("--teacher-steps", type=int, default=TEACHER_STEPS)
    dis.add_argument("--clips-verifies", type=int, default=8)
    dis.add_argument("--seuils-ouverts", action="store_true",
                     help="diagnostic seulement : ne pas bloquer sur le verificateur")

    res = sub.add_parser("resynthese", help="images regenerees + ordre + PNG")
    res.add_argument("--frames", type=int, default=N_GEN_FRAMES)

    args = parser.parse_args()
    {"synthese": synthese, "decoupe": decoupe, "verifie": verifie,
     "distille": distille, "resynthese": resynthese}[args.cmd](args)


if __name__ == "__main__":
    main()
