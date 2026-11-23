#!/usr/bin/env python3
"""S9-C -- tokenizer son : la premiere modalite non-texte.

Rien dans le protocole de distillation ne parle de mots. Il ne demande qu'une
chose : une suite de symboles discrets et un professeur qui predit le suivant.
Ce module fabrique ces symboles a partir de **son** :

1. ``synthese``  : un corpus audio court (frappes rythmees, 8 kHz) ecrit en WAV ;
2. ``tokenise``  : fenetres de 25 ms -> traits spectraux -> k-means a 312 classes.
   Les 312 classes sont le vocabulaire ; un WAV devient une phrase de tokens ;
3. ``distille``  : un receveur NUMENIA vierge apprend cette langue avec le MEME
   protocole S8 (professeur dense, a1b1g0, 600 pas, KL) ;
4. ``resynthese``: la suite produite par le cerveau vivant est reconstituee en
   audio a partir des prototypes de chaque classe, puis son rythme est compare a
   celui du corpus.

Tout tourne sur CPU, sans dependance nouvelle : numpy pour le signal, torch pour
le k-means et le cerveau, la bibliotheque standard ``wave`` pour les fichiers.
"""

from __future__ import annotations

import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1]))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from lab_common import LAB, SEED, kmeans, set_seed, write_json
from repaired_mycelia import build_repaired, load_brain, save_brain, train_repaired
from s5_common import kl_direction, topk_overlap
from teacher import DenseTeacher

SR = 8000            # 8 kHz : la parole suffit, le rythme aussi
# 50 ms par fenetre : un contexte de 8 tokens couvre alors 400 ms, soit un
# battement entier (0,40-0,60 s). En 25 ms / 12,5 ms le contexte ne voyait que
# 100 ms et le rythme etait hors de portee, quel que soit l'entrainement.
FRAME = 400          # 50 ms
HOP = 400            # 50 ms
K_CLASSES = 312      # le vocabulaire du texte, pour comparer ce qui est comparable
N_UTTERANCES = 60
SEQ_LEN = 8
TRAIN_STEPS = 600
TEACHER_STEPS = 400
BATCH_SIZE = 16
NUMENIA_LR = 2e-3
NUMENIA_WD = 0.01

OUT = LAB / "s9" / "audio"
WAV_DIR = OUT / "wav"
TOKENS = OUT / "tokens.json"
PROTOS = OUT / "prototypes.npz"

# Frequences des frappes : un petit alphabet de hauteurs, comme un alphabet de
# mots. Le rythme (quand on frappe) est ce que le modele doit apprendre en
# premier ; la hauteur est le contenu.
PITCHES = [180.0, 220.0, 260.0, 320.0, 380.0]


# ---------------------------------------------------------------------------
# 1. Corpus audio
# ---------------------------------------------------------------------------
def synthese(args) -> None:
    """Ecrire un corpus audio court : des frappes rythmees, deterministes."""
    rng = np.random.default_rng(SEED)
    WAV_DIR.mkdir(parents=True, exist_ok=True)
    meta = []
    for index in range(args.count):
        # Chaque phrase a son tempo, entre 100 et 150 battements/minute.
        period = float(rng.uniform(0.40, 0.60))
        beats = int(rng.integers(6, 11))
        total = int((beats * period + 0.4) * SR)
        signal = rng.normal(0.0, 0.003, total).astype(np.float32)
        onsets = []
        for beat in range(beats):
            start = int(beat * period * SR)
            pitch = PITCHES[int(rng.integers(0, len(PITCHES)))]
            length = int(rng.uniform(0.10, 0.14) * SR)
            t = np.arange(length) / SR
            # Attaque nette puis decroissance : une frappe, pas une note tenue.
            env = np.exp(-t * 22.0) * (1.0 - np.exp(-t * 400.0))
            burst = np.sin(2.0 * np.pi * pitch * t) * env * 0.6
            signal[start : start + length] += burst.astype(np.float32)
            onsets.append(round(start / SR, 4))
        # Normalisation douce : le volume ne doit pas porter d'information.
        peak = float(np.max(np.abs(signal))) or 1.0
        signal = (signal / peak * 0.9).astype(np.float32)
        path = WAV_DIR / ("utt_%03d.wav" % index)
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(SR)
            handle.writeframes((signal * 32767.0).astype(np.int16).tobytes())
        meta.append({"fichier": path.name, "tempo_s": round(period, 4), "frappes": beats,
                     "debuts_s": onsets, "duree_s": round(total / SR, 3)})
    write_json(OUT / "corpus.json", {"sr": SR, "phrase": "frappes rythmees",
                                     "utterances": meta})
    print("[synthese] %d WAV de %.1f s en moyenne -> %s"
          % (len(meta), float(np.mean([m["duree_s"] for m in meta])), WAV_DIR))


def lire(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as handle:
        raw = handle.readframes(handle.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0


# ---------------------------------------------------------------------------
# 2. Tokenizer
# ---------------------------------------------------------------------------
def traits(signal: np.ndarray) -> np.ndarray:
    """Un vecteur par fenetre : energie, 8 bandes spectrales, centroide, zcr."""
    starts = range(0, max(1, len(signal) - FRAME), HOP)
    rows = []
    window = np.hanning(FRAME).astype(np.float32)
    for start in starts:
        chunk = signal[start : start + FRAME]
        if len(chunk) < FRAME:
            chunk = np.pad(chunk, (0, FRAME - len(chunk)))
        energy = float(np.log(1e-8 + np.mean(chunk * chunk)))
        spectrum = np.abs(np.fft.rfft(chunk * window, n=256)) ** 2
        bands = np.array([float(np.log(1e-8 + b.mean())) for b in np.array_split(spectrum[:129], 8)])
        freqs = np.fft.rfftfreq(256, 1.0 / SR)
        centroid = float((spectrum * freqs).sum() / max(1e-8, spectrum.sum())) / 2000.0
        zcr = float(np.mean(np.abs(np.diff(np.sign(chunk))) > 0)) if len(chunk) > 1 else 0.0
        rows.append(np.concatenate([[energy], bands, [centroid, zcr]]))
    return np.asarray(rows, dtype=np.float32)


def tokenise(args) -> None:
    """k-means a 312 classes : un WAV devient une phrase de tokens."""
    corpus = json.loads((OUT / "corpus.json").read_text(encoding="utf-8"))
    feats, frames, owner = [], [], []
    for index, meta in enumerate(corpus["utterances"]):
        signal = lire(WAV_DIR / meta["fichier"])
        matrix = traits(signal)
        feats.append(matrix)
        owner.extend([index] * len(matrix))
        # On garde la forme brute de chaque fenetre pour la re-synthese.
        for start in range(0, max(1, len(signal) - FRAME), HOP):
            chunk = signal[start : start + FRAME]
            if len(chunk) < FRAME:
                chunk = np.pad(chunk, (0, FRAME - len(chunk)))
            frames.append(chunk.astype(np.float32))
    X = np.concatenate(feats, axis=0)
    mu, sigma = X.mean(0), X.std(0) + 1e-6
    Z = (X - mu) / sigma
    labels, centres, inertia = kmeans(Z, K_CLASSES, iters=args.iters, seed=SEED)

    # Prototype d'une classe : la fenetre brute la plus proche du centre. C'est
    # ce qui permet de reconstruire du son, pas seulement des numeros.
    frames_arr = np.asarray(frames, dtype=np.float32)
    protos = np.zeros((K_CLASSES, FRAME), dtype=np.float32)
    for classe in range(K_CLASSES):
        members = np.flatnonzero(labels == classe)
        if members.size == 0:
            continue
        distance = np.linalg.norm(Z[members] - centres[classe], axis=1)
        protos[classe] = frames_arr[members[int(np.argmin(distance))]]
    np.savez_compressed(PROTOS, protos=protos, mu=mu, sigma=sigma)

    # Une phrase audio = la suite de ses classes.
    owner = np.asarray(owner)
    tokens = []
    for index, meta in enumerate(corpus["utterances"]):
        ids = labels[owner == index].tolist()
        tokens.append({"fichier": meta["fichier"], "tempo_s": meta["tempo_s"],
                       "frappes": meta["frappes"], "tokens": ids})
    write_json(TOKENS, {"sr": SR, "frame": FRAME, "hop": HOP, "classes": K_CLASSES,
                        "inertie": round(float(inertia), 2),
                        "phrases": tokens})
    used = int(len(set(labels.tolist())))
    print("[tokenise] %d fenetres, %d classes utilisees sur %d, inertie %.0f"
          % (len(labels), used, K_CLASSES, inertia))
    print("[tokenise] longueur moyenne d'une phrase : %.1f tokens"
          % float(np.mean([len(t["tokens"]) for t in tokens])))


# ---------------------------------------------------------------------------
# 3. Distillation (meme protocole que S8)
# ---------------------------------------------------------------------------
class TokenCorpus:
    """Le flux de tokens audio, lu comme un corpus de mots.

    Meme contrat que ``ToyCorpus`` : ``batch``, ``fixed``, ``targets``,
    ``vocab_size``. C'est ce qui permet de reutiliser ``train_repaired`` sans
    une ligne de changement -- le cerveau ne sait pas qu'il ecoute.
    """

    def __init__(self, tokens_path: Path | str, seq_len: int = SEQ_LEN,
                 val_fraction: float = 0.1) -> None:
        blob = json.loads(Path(tokens_path).read_text(encoding="utf-8"))
        self.vocab = int(blob["classes"])
        self.seq_len = int(seq_len)
        stream = []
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
            start = w * self.seq_len
            idx = start + torch.arange(self.seq_len)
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
    """Un receveur vierge apprend la langue des tokens audio."""
    from micro_dense import build_model, n_parameters, train_dense

    corpus = TokenCorpus(TOKENS)
    val = corpus.fixed(100, "val")
    print("[distille] flux de %d tokens (vocabulaire %d)"
          % (int(corpus.train.numel() + corpus.val.numel()), corpus.vocab_size))

    # Professeur : un dense maison sur le meme flux. C'est le seul role qu'il
    # joue -- il fournit des distributions, pas des mots.
    set_seed(SEED)
    dense = build_model(corpus.vocab_size, seed=SEED)
    aprendre = train_dense(dense, corpus, args.teacher_steps, lr=3e-3, batch=32,
                           seed=SEED, log_every=100, val_batches=val)
    dense.eval()
    print("[distille] professeur dense : %d parametres, perte finale %.4f"
          % (n_parameters(dense), float(aprendre["curve"][-1]["loss"])))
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
        "modalite": "son (frappes rythmees)",
        "tokenizer": {"classes": corpus.vocab_size, "frame_ms": FRAME / SR * 1000,
                      "hop_ms": HOP / SR * 1000, "methode": "k-means sur 11 traits"},
        "professeur": {"type": "dense maison sur tokens audio",
                       "parametres": n_parameters(dense),
                       "perte_finale": float(aprendre["curve"][-1]["loss"])},
        "seed_receveur": seed,
        "entrainement": {"best_val": trained["best_val"], "best_step": trained["best_step"],
                         "seconds": trained["seconds"]},
        "fidelite": fidelite,
        "verdict": verdict,
        "protocole": "S8 inchange : pool 24 vierge, a1b1g0, 600 pas, KL(prof ‖ cerveau)",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "resultat_audio.json", result)
    save_brain(OUT / "recipient_audio.pt", brain, step=trained["best_step"],
               extra={"type": "brain", "seed": seed, "modalite": "son"})
    print("[distille] KL=%.4f top3_identiques=%.4f -> %s"
          % (kl, fidelite["top3_identiques"], verdict))


# ---------------------------------------------------------------------------
# 4. Re-synthese : le cerveau parle, on ecoute
# ---------------------------------------------------------------------------
def pic_periode(auto: np.ndarray, hop_s: float) -> dict:
    """Pic d'autocorrelation normalisee entre 250 et 900 ms -> periode."""
    low = max(1, int(round(0.25 / hop_s)))
    high = min(int(round(0.90 / hop_s)), auto.size - 1)
    if high <= low:
        return {"periode_ms": None, "contraste": 0.0}
    lag = low + int(np.argmax(auto[low:high]))
    return {"periode_ms": round(lag * hop_s * 1000.0, 1),
            "contraste": round(float(auto[lag]), 3)}


def autocorrelation(x: np.ndarray) -> np.ndarray:
    x = x - x.mean()
    if not np.any(x):
        return np.zeros(1, dtype=np.float32)
    auto = np.correlate(x, x, mode="full")[x.size - 1 :]
    return (auto / (auto[0] or 1.0)).astype(np.float32)


def rythme(envelope: np.ndarray, hop_s: float) -> dict:
    """Periode dominante d'une enveloppe d'energie, en ms."""
    return pic_periode(autocorrelation(envelope), hop_s)


def enveloppe(signal: np.ndarray) -> np.ndarray:
    return np.asarray([float(np.sqrt(np.mean(signal[i : i + HOP] ** 2)))
                       for i in range(0, max(1, len(signal) - HOP), HOP)])


def resynthese(args) -> None:
    """Faire parler le cerveau, rendre le son, comparer le rythme au corpus."""
    blob = json.loads(TOKENS.read_text(encoding="utf-8"))
    protos = np.load(PROTOS)["protos"]
    brain = load_brain(OUT / "recipient_audio.pt")
    brain.eval()

    # Prompt : le debut d'une phrase entendue a l'entrainement.
    phrase = blob["phrases"][0]["tokens"][:SEQ_LEN]
    generated = list(phrase)
    temperature = float(args.temperature)
    generator = torch.Generator().manual_seed(int(args.seed))
    for _ in range(int(args.tokens)):
        # Un cerveau predit le token qu'il lit : le logit de la derniere position
        # est la distribution de CE token. Pour produire le suivant il faut donc
        # une position a remplir -- sinon on repete la frappe en cours (mesure :
        # 90 % de classes fortes contre 22 % dans le corpus, periode 2x trop
        # courte).
        context = generated[-(SEQ_LEN - 1) :]
        feed = context + [context[-1]]
        with torch.no_grad():
            out = brain(torch.tensor([feed], dtype=torch.long), grow=False, trace=False)
            logits = out[0] if isinstance(out, tuple) else out
        row = logits[0, -1] / max(1e-3, temperature)
        top = torch.topk(row, 8).indices
        probs = torch.softmax(row[top], dim=-1)
        choice = int(torch.multinomial(probs, 1, generator=generator))
        generated.append(int(top[choice]))

    # Reconstitution : chaque classe devient sa fenetre prototype, recouvrement
    # additif avec une fenetre de Hann pour eviter les clics.
    fade = np.hanning(FRAME).astype(np.float32)
    length = HOP * (len(generated) - 1) + FRAME
    audio = np.zeros(length, dtype=np.float32)
    for index, token in enumerate(generated):
        chunk = protos[token] * fade
        audio[index * HOP : index * HOP + FRAME] += chunk
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = (audio / peak * 0.9).astype(np.float32)
    path = OUT / "resynthese.wav"
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes((audio * 32767.0).astype(np.int16).tobytes())

    # Rythme du corpus : moyenne des autocorrelations de chaque phrase (tempos
    # differents, donc on moyenne les courbes et pas les signaux).
    hop_s = HOP / SR
    curves = []
    for meta in blob["phrases"]:
        signal = lire(WAV_DIR / meta["fichier"])
        env = enveloppe(signal)
        if env.size < 8:
            continue
        curves.append(autocorrelation(env)[: len(autocorrelation(enveloppe(signal)))])
    # Tempos differents d'une phrase a l'autre : on moyenne les courbes
    # d'autocorrelation, pas les signaux (un signal moyen s'annulerait).
    width = min(len(c) for c in curves)
    corpus_auto = np.mean(np.stack([c[:width] for c in curves]), axis=0)
    corpus_rythme = pic_periode(corpus_auto, hop_s)
    resynth_rythme = rythme(enveloppe(audio), hop_s)
    attendu = float(np.mean([m["tempo_s"] for m in blob["phrases"]])) * 1000.0
    ecart = (None if not resynth_rythme["periode_ms"]
             else round(abs(resynth_rythme["periode_ms"] - attendu) / attendu * 100.0, 1))
    result = {
        "tokens_generes": len(generated),
        "prompt": phrase,
        "audio_s": round(len(audio) / SR, 3),
        "periode_corpus_ms": corpus_rythme["periode_ms"],
        "periode_attendue_ms": round(attendu, 1),
        "periode_resynthese_ms": resynth_rythme["periode_ms"],
        "contraste_corpus": corpus_rythme["contraste"],
        "contraste_resynthese": resynth_rythme["contraste"],
        "ecart_resynthese_pct": ecart,
    }
    write_json(OUT / "resultat_resynthese.json", result)
    print("[resynthese] %s" % json.dumps(result, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="S9-C : tokenizer son")
    sub = parser.add_subparsers(dest="cmd", required=True)

    syn = sub.add_parser("synthese", help="ecrire le corpus audio")
    syn.add_argument("--count", type=int, default=N_UTTERANCES)

    tok = sub.add_parser("tokenise", help="k-means 312 classes")
    tok.add_argument("--iters", type=int, default=40)

    dis = sub.add_parser("distille", help="receveur NUMENIA sur tokens audio")
    dis.add_argument("--seed", type=int, default=1)
    dis.add_argument("--steps", type=int, default=TRAIN_STEPS)
    dis.add_argument("--teacher-steps", type=int, default=TEACHER_STEPS)

    res = sub.add_parser("resynthese", help="rendre le son genere et mesurer le rythme")
    res.add_argument("--tokens", type=int, default=96)
    res.add_argument("--temperature", type=float, default=0.9)
    res.add_argument("--seed", type=int, default=7)

    args = parser.parse_args()
    {"synthese": synthese, "tokenise": tokenise, "distille": distille,
     "resynthese": resynthese}[args.cmd](args)


if __name__ == "__main__":
    main()
