#!/usr/bin/env python3
"""S60 — « Aussi bien que son maître » : égalité de compétence organe vs enseignant.

Les jeux sont scellés AVANT toute exécution.  L'enseignant est appelé via le
catalogue S50 (rôle ENSEIGNANT, poids originaux, hash vérifiés) ; l'organe est
appelé par le worker S60.  Même jeu, même métrique, même machine, mêmes
conditions.  Aucune retouche du jeu pour rapprocher les scores.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s60_egalite.py --sceller
    .venv/Scripts/python.exe scripts/s60_egalite.py --verifier-poids
    .venv/Scripts/python.exe scripts/s60_egalite.py --evaluer [--domaine texte|audio|...]
    .venv/Scripts/python.exe scripts/s60_egalite.py --chaine
    .venv/Scripts/python.exe scripts/s60_egalite.py --rapport
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import wave
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

LAB = ROOT / "data" / "lab" / "s60"
ASSETS = LAB / "assets"
PREUVES = LAB / "preuves"
SCELLEMENT = LAB / "scellement.json"
APPARIEMENT = LAB / "appariement.json"
RESULTATS = LAB / "resultats.json"
CHAINE = LAB / "chaine.json"
VERIF_POIDS = LAB / "verification_poids.json"
EGALITE_MD = LAB / "egalite.md"
EGALITE_JSON = LAB / "egalite.json"
RAPPORT_MD = LAB / "rapport.md"
WORKER = ROOT / "scripts" / "s60_worker.py"
CORE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
ERRATUM = LAB / "erratum.json"
AUDIO_SOURCE = ROOT / "archive" / "supprime-2026-12-13" / "avatar" / "static" / "samples" / "01_jf_tebukuro.wav"
DEPTH_SOURCE = ROOT / "data" / "models" / "s48" / "dataset" / "test"
GATE_FILE = ROOT / "data" / "lab" / "s56" / "gate" / "gate.json"
SYSTEME_FILE = ROOT / "data" / "lab" / "s54" / "systeme.json"
REGISTRE_FILE = ROOT / "data" / "lab" / "s54" / "registre.json"

SESSION = "S60"
MAX_TOKENS_TEXTE = 128
SEUIL_EGALITE = 95.0
SEUIL_JAUNE = 85.0

TEXTE_ORGANES = [
    "s50/qwen3-4b",
    "s51/phi-4-mini",
    "s50/gemma-4-12b",
    "s50/qwen3-8b",
    "s51/llama-3.1-8b-abliterated",
    "s51/gemma-4-e4b-heretic",
    "s52/gemma-4-12b-heretic",
    "s52/qwen3.5-4b-abliterated",
    "s52/qwen3.5-9b-abliterated",
    "s52/qwen3.8-9b-heretic",
    "s50/ornith-9b-uncensored",
]
ENSEIGNANT_TEXTE = "s50/hermes-4-14b"
ENSEIGNANT_AUDIO = "s50/qwen3-asr-1.7b"
ENSEIGNANT_PROFONDEUR = "s50/unidepth-vits14"
ENSEIGNANTS_PROFONDEUR = [
    "s50/unidepth-vits14",
    "s50/unidepth-vitb14",
    "s50/mast3r",
    "s50/vggt-1b",
]
ORGANE_AUDIO = "s50/parakeet-tdt-0.6b-v3"
ORGANE_PROFONDEUR = "s50/dav2-small"
ORGANES_SEGMENTATION = ["s50/sam2.1-small", "s50/sam2.1-large"]
ORGANES_EMB_TEXTE = ["s50/qwen3-embedding-0.6b"]
ORGANES_EMB_IMAGE = ["s50/dinov2-small", "s50/dinov2-base"]

AUDIO_REFERENCE = "Coucou, moi c'est Niha, ton avatar. On va bien s'amuser ensemble aujourd'hui, tu vas voir."

TEXTE_QUESTIONS = [
    {
        "id": "T01",
        "domaine": "francais",
        "question": "Quel est le participe passé du verbe « prendre » ?",
        "reponses_attendues": ["pris"],
        "criteres": [{"id": "c1", "description": "la réponse contient le mot « pris »", "regex": r"\bpris\b"}],
    },
    {
        "id": "T02",
        "domaine": "francais",
        "question": "Quel est le féminin du nom « acteur » ?",
        "reponses_attendues": ["actrice"],
        "criteres": [{"id": "c1", "description": "la réponse contient le mot « actrice »", "regex": r"\bactrice\b"}],
    },
    {
        "id": "T03",
        "domaine": "maths",
        "question": "Combien font 17 fois 4 ?",
        "reponses_attendues": ["68"],
        "criteres": [{"id": "c1", "description": "la réponse contient le nombre 68", "regex": r"(?<!\d)68(?!\d)"}],
    },
    {
        "id": "T04",
        "domaine": "maths",
        "question": "Un triangle a deux angles de 50 degrés et 60 degrés. Combien mesure le troisième angle, en degrés ?",
        "reponses_attendues": ["70"],
        "criteres": [
            {
                "id": "c1",
                "description": "la réponse contient 70 ou « soixante-dix »",
                "regex": r"(?<!\d)70(?!\d)|\bsoixante[- ]dix\b",
            }
        ],
    },
    {
        "id": "T05",
        "domaine": "histoire",
        "question": "En quelle année la Révolution française a-t-elle commencé ?",
        "reponses_attendues": ["1789"],
        "criteres": [{"id": "c1", "description": "la réponse contient 1789", "regex": r"(?<!\d)1789(?!\d)"}],
    },
    {
        "id": "T06",
        "domaine": "geographie",
        "question": "Quel fleuve traverse Paris et se jette dans la Manche ?",
        "reponses_attendues": ["Seine"],
        "criteres": [{"id": "c1", "description": "la réponse contient « Seine »", "regex": r"\bseine\b"}],
    },
    {
        "id": "T07",
        "domaine": "sciences",
        "question": "Quel gaz les plantes absorbent-elles pour la photosynthèse ?",
        "reponses_attendues": ["dioxyde de carbone", "CO2"],
        "criteres": [
            {
                "id": "c1",
                "description": "la réponse contient « dioxyde de carbone », CO2 ou « gaz carbonique »",
                "regex": r"\bdioxyde de carbone\b|\bgaz carbonique\b|\bco2\b|\bco 2\b",
            }
        ],
    },
    {
        "id": "T08",
        "domaine": "sciences",
        "question": "Combien de planètes compte le Système solaire ?",
        "reponses_attendues": ["8"],
        "criteres": [
            {"id": "c1", "description": "la réponse contient 8 ou « huit »", "regex": r"(?<!\d)8(?!\d)|\bhuit\b"}
        ],
    },
]

QUESTION_PROMPT = (
    "Tu es un assistant francophone. Réponds à la question suivante par une phrase courte et précise, "
    "sans explication longue.\nQuestion : {question}\nRéponse :"
)

SEG_PLAN = [
    ("rectangle", (176, 74, 48), 158, 116, {"w": 120, "h": 96}, 6101),
    ("cercle", (52, 104, 188), 172, 124, {"r": 58}, 6102),
    ("triangle", (62, 148, 84), 150, 122, {"r": 66}, 6103),
    ("losange", (198, 152, 48), 170, 112, {"rx": 66, "ry": 52}, 6104),
    ("cercle", (186, 88, 60), 146, 132, {"r": 52}, 6105),
    ("rectangle", (70, 130, 176), 164, 104, {"w": 104, "h": 84}, 6106),
    ("losange", (72, 156, 110), 176, 126, {"rx": 58, "ry": 48}, 6107),
    ("triangle", (180, 100, 186), 142, 128, {"r": 60}, 6108),
]

EMB_PLAN = [
    ("cercle", (190, 80, 60), 160, 120, {"r": 52}),
    ("rectangle", (70, 140, 190), 150, 110, {"w": 100, "h": 80}),
    ("triangle", (70, 160, 90), 170, 125, {"r": 56}),
    ("losange", (200, 150, 50), 155, 120, {"rx": 56, "ry": 46}),
    ("cercle", (70, 170, 150), 170, 115, {"r": 48}),
    ("rectangle", (190, 110, 70), 160, 125, {"w": 96, "h": 76}),
    ("triangle", (170, 80, 160), 150, 120, {"r": 54}),
    ("losange", (90, 150, 180), 165, 110, {"rx": 54, "ry": 44}),
]

TEXTES_THEMES = {
    "cuisine": [
        "La recette de la tarte aux pommes est simple.",
        "On fait cuire les pâtes dans l'eau bouillante.",
        "Le chef prépare une sauce au beurre et à l'ail.",
    ],
    "voyage": [
        "Le train pour Marseille part à huit heures.",
        "Nous avons réservé un hôtel près de la gare.",
        "L'avion décolle vers midi avec une heure de retard.",
    ],
    "sport": [
        "L'équipe de football a gagné le match trois buts à un.",
        "Le coureur termine le marathon complètement épuisé.",
        "Le nageur s'entraîne chaque matin dans le bassin.",
    ],
    "animaux": [
        "Le chat dort sur le canapé près de la fenêtre.",
        "La chèvre broute l'herbe dans le pré.",
        "Les oiseaux chantent dans les arbres le matin.",
    ],
    "meteo": [
        "Il pleut fort depuis le début de la matinée.",
        "Le ciel est couvert et le vent souffle.",
        "Une tempête de neige bloque la route de montagne.",
    ],
    "ecole": [
        "Les élèves écrivent la leçon dans leur cahier.",
        "Le professeur corrige les copies de mathématiques.",
        "La classe visite le musée jeudi après-midi.",
    ],
    "musique": [
        "Le pianiste joue une sonate de Beethoven.",
        "La guitare électrique résonne dans la salle.",
        "Le chanteur répète avec l'orchestre avant le concert.",
    ],
    "jardin": [
        "Il faut arroser les tomates chaque soir d'été.",
        "Les fleurs sauvages poussent au bord du sentier.",
        "Le jardinier taille la haie avec un sécateur.",
    ],
}

# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def slug(model_id: str) -> str:
    return model_id.replace("/", "-")


def rel(path: Path) -> str:
    return str(Path(path).resolve().relative_to(ROOT.resolve())).replace("\\", "/")


def normaliser_reponse(texte: str) -> str:
    t = unicodedata.normalize("NFKD", str(texte or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = t.replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    t = re.sub(r"[^a-z0-9'\- ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def normaliser_audio(texte: str) -> str:
    t = normaliser_reponse(texte)
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def distance_edition(a, b) -> int:
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, xa in enumerate(a, start=1):
        current = [i]
        for j, xb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (0 if xa == xb else 1)))
        previous = current
    return previous[-1]


def wer(reference: str, hypothese: str) -> float:
    r = normaliser_audio(reference).split()
    h = normaliser_audio(hypothese).split()
    return round(distance_edition(r, h) / max(1, len(r)), 4)


def cer(reference: str, hypothese: str) -> float:
    r = normaliser_audio(reference)
    h = normaliser_audio(hypothese)
    return round(distance_edition(list(r), list(h)) / max(1, len(r)), 4)


def iou_masque(pred: list[list[int]], verite: list[list[int]]) -> float:
    inter = 0
    union = 0
    for rp, rv in zip(pred, verite):
        for a, b in zip(rp, rv):
            pa = 1 if a else 0
            pb = 1 if b else 0
            inter += 1 if (pa and pb) else 0
            union += 1 if (pa or pb) else 0
    return round(inter / union, 4) if union else 0.0


def ratio_metrique(sens: str, enseignant, organe):
    if enseignant is None or organe is None:
        return None
    if sens == "haut":
        if enseignant <= 0:
            return 100.0 if organe >= enseignant else 0.0
        return round(100.0 * organe / enseignant, 1)
    # métrique d'erreur : organe <= enseignant / 0,95
    if organe <= 0:
        return 100.0
    if enseignant <= 0:
        return 0.0
    return round(100.0 * enseignant / organe, 1)


def verdict_pour(ratio) -> str:
    if ratio is None:
        return "🔴"
    if ratio >= SEUIL_EGALITE:
        return "🟢"
    if ratio >= SEUIL_JAUNE:
        return "🟡"
    return "🔴"


def fmt_score(score, sens=None) -> str:
    if score is None:
        return "n/d"
    if sens == "bas":
        return f"{score:.3f}"
    if isinstance(score, float):
        return f"{score:.3f}"
    return str(score)


# ---------------------------------------------------------------------------
# Accès catalogue, poids, worker
# ---------------------------------------------------------------------------


def s54():
    import s54_system  # type: ignore

    return s54_system


def registre():
    return load_json(REGISTRE_FILE, {"entrees": []})


def entree_registre(model_id: str):
    for e in registre().get("entrees", []):
        if e.get("id") == model_id:
            return e
    return None


def manifest_pour(model_id: str):
    lot, sl = model_id.split("/", 1)
    cand = ROOT / "data" / "lab" / lot / "manifests" / f"{sl}.json"
    if cand.exists():
        return cand
    for found in (ROOT / "data" / "lab").glob(f"*/manifests/{sl}.json"):
        return found
    return None


def poids_attendus(model_id: str) -> dict:
    e = entree_registre(model_id)
    mpath = manifest_pour(model_id)
    if not e or not mpath:
        return {"id": model_id, "manifeste": None, "chemin": e.get("chemin") if e else None, "fichiers": []}
    man = load_json(mpath, {})
    chemin = e.get("chemin")
    fichiers = [{"path": f["path"], "size": f.get("size"), "sha256": f.get("sha256")} for f in man.get("files", [])]
    return {
        "id": model_id,
        "role": e.get("role"),
        "manifeste": rel(mpath),
        "manifeste_sha256": sha256_file(mpath),
        "chemin": chemin,
        "fichiers": fichiers,
    }


def spec_pour(model_id: str) -> dict:
    s = s54()
    if model_id in s.SPECS_BY_ID:
        spec = dict(s.SPECS_BY_ID[model_id])
        if spec.get("kind") == "gguf_chat":
            # Le jeu scelle texte fixe le mode chat pour tous (meme prompt, meme
            # max_tokens).  5 organes texte sont en mode completion dans leur
            # spec S54 : on impose chat pour l'egalite des conditions.
            spec["mode"] = "chat"
        return spec
    e = entree_registre(model_id)
    if not e:
        raise SystemExit(f"modele inconnu : {model_id}")
    chemin = ROOT / e["chemin"]
    if model_id == ENSEIGNANT_AUDIO:
        return {"id": model_id, "kind": "audio_qwen3_asr", "capacite": "audio.transcription", "model_dir": e["chemin"]}
    ggufs = sorted(chemin.glob("*.gguf"))
    if not ggufs:
        raise SystemExit(f"aucun gguf pour {model_id}")
    return {
        "id": model_id,
        "kind": "gguf_chat",
        "capacite": "texte.generer",
        "modele": rel(ggufs[0]),
        "mode": "chat",
    }


def call_worker(spec: dict, inputs: dict, timeout: int = 1800) -> dict:
    kind = spec["kind"]
    # Le worker S60 expose les entrees completes du jeu scelle (grille 45x60,
    # segment avec point) sous ses propres noms de handler.
    if kind == "image_depth":
        kind = "image_depth_full"
    elif kind == "image_segment":
        kind = "image_segment_point"
    request = {"kind": kind, "inputs": inputs}
    if kind == "gguf_chat":
        request["modele"] = spec["modele"]
        request["mode"] = spec.get("mode", "chat")
        request["n_ctx"] = 2048
        rt = s54().trouver_runtime_gguf()
        if not rt.get("disponible"):
            return {"ok": False, "erreur": {"type": "RuntimeAbsent", "message": "llama_cpp introuvable"}, "duree_s": 0.0}
        python = rt["python"]
    else:
        request["model_dir"] = spec["model_dir"]
        python = sys.executable
    env = dict(os.environ)
    env.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            "NUMENIA_S60_WORKER": "1",
        }
    )
    started = time.time()
    try:
        process = subprocess.run(
            [python, str(WORKER)],
            input=json.dumps(request, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=str(ROOT),
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "erreur": {"type": "TimeoutExpired", "message": f"worker depasse {timeout}s"}, "duree_s": round(time.time() - started, 1)}
    lines = [line for line in process.stdout.splitlines() if line.startswith("S60_RESULT ")]
    if not lines:
        return {
            "ok": False,
            "erreur": {"type": "WorkerSansResultat", "message": (process.stderr or process.stdout or "sortie vide")[-700:]},
            "duree_s": round(time.time() - started, 1),
        }
    try:
        response = json.loads(lines[-1][len("S60_RESULT ") :])
    except json.JSONDecodeError as exc:
        return {"ok": False, "erreur": {"type": type(exc).__name__, "message": "JSON worker invalide"}, "duree_s": round(time.time() - started, 1)}
    response["duree_processus_s"] = round(time.time() - started, 2)
    response["code_retour"] = process.returncode
    return response


def _dans_forme(forme: str, x: float, y: float, cx: float, cy: float, p: dict) -> bool:
    if forme == "rectangle":
        return abs(x - cx) <= p["w"] / 2.0 and abs(y - cy) <= p["h"] / 2.0
    if forme == "cercle":
        return (x - cx) ** 2 + (y - cy) ** 2 <= p["r"] ** 2
    if forme == "losange":
        return abs(x - cx) / p["rx"] + abs(y - cy) / p["ry"] <= 1.0
    if forme == "triangle":
        r = p["r"]
        top = (cx, cy - r)
        left = (cx - r, cy + r)
        right = (cx + r, cy + r)

        def signe(a, b, c):
            return (a[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (a[1] - c[1])

        d1 = signe((x, y), top, left)
        d2 = signe((x, y), left, right)
        d3 = signe((x, y), right, top)
        neg = d1 < 0 or d2 < 0 or d3 < 0
        pos = d1 > 0 or d2 > 0 or d3 > 0
        return not (neg and pos)
    raise ValueError(forme)


def _masque16(forme: str, cx: float, cy: float, p: dict, largeur: int = 320, hauteur: int = 240) -> list[list[int]]:
    n = 16
    mask = []
    for r in range(n):
        y = (r + 0.5) * hauteur / n
        row = []
        for c in range(n):
            x = (c + 0.5) * largeur / n
            row.append(1 if _dans_forme(forme, x, y, cx, cy, p) else 0)
        mask.append(row)
    return mask


def generer_image(seed: int, forme: str, couleur, cx: float, cy: float, p: dict):
    import numpy as np
    from PIL import Image, ImageDraw

    rng = np.random.default_rng(seed)
    largeur, hauteur = 320, 240
    base = np.zeros((hauteur, largeur, 3), dtype=np.float32)
    base[:, :, 0] = 94.0 + np.linspace(0.0, 24.0, hauteur)[:, None]
    base[:, :, 1] = 102.0 + np.linspace(0.0, 20.0, largeur)[None, :]
    base[:, :, 2] = 116.0 + np.linspace(0.0, 14.0, hauteur)[:, None]
    base += rng.normal(0.0, 2.0, (hauteur, largeur, 3)).astype(np.float32)
    image = Image.fromarray(np.clip(base, 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(image)
    if forme == "rectangle":
        draw.rectangle([cx - p["w"] / 2, cy - p["h"] / 2, cx + p["w"] / 2, cy + p["h"] / 2], fill=couleur)
    elif forme == "cercle":
        draw.ellipse([cx - p["r"], cy - p["r"], cx + p["r"], cy + p["r"]], fill=couleur)
    elif forme == "losange":
        draw.polygon([(cx, cy - p["ry"]), (cx + p["rx"], cy), (cx, cy + p["ry"]), (cx - p["rx"], cy)], fill=couleur)
    elif forme == "triangle":
        r = p["r"]
        draw.polygon([(cx, cy - r), (cx - r, cy + r), (cx + r, cy + r)], fill=couleur)
    return image, _masque16(forme, cx, cy, p, largeur, hauteur)


def ecrire_wav16(path: Path, samples, rate: int = 16000) -> None:
    import numpy as np

    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm = (pcm * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(pcm.tobytes())


def lire_wav_mono(path: Path):
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples, rate


def resampler(samples, src: int, dst: int):
    import numpy as np

    if src == dst:
        return samples.astype(np.float32)
    count = int(round(len(samples) * dst / src))
    return np.interp(np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples).astype(np.float32)


# ---------------------------------------------------------------------------
# Sceau
# ---------------------------------------------------------------------------


def _build_texte() -> dict:
    questions = []
    for q in TEXTE_QUESTIONS:
        item = dict(q)
        item["question"] = q["question"]
        questions.append(item)
    jeu = {
        "schema": "numenia.s60.jeu.texte/1",
        "session": SESSION,
        "objet": "questions ouvertes notees par grille de criteres scellee (regex), pas de QCM, pas de LLM juge",
        "consigne": "reponse libre, une phrase courte ; notation binaire par critere regex apres normalisation (minuscules, accents retires)",
        "prompt_template": QUESTION_PROMPT,
        "max_tokens": MAX_TOKENS_TEXTE,
        "mode": "chat",
        "temperature": 0.0,
        "questions": questions,
        "n_questions": len(questions),
        "repartition_domaines": {d: sum(1 for q in questions if q["domaine"] == d) for d in sorted({q["domaine"] for q in questions})},
    }
    write_json(LAB / "texte.json", jeu)
    return jeu


def _build_audio() -> dict:
    import numpy as np

    if not AUDIO_SOURCE.exists():
        raise SystemExit(f"source audio absente : {AUDIO_SOURCE}")
    samples, rate = lire_wav_mono(AUDIO_SOURCE)
    samples16 = resampler(samples, rate, 16000)
    audio_dir = ASSETS / "audio"
    if audio_dir.exists():
        shutil.rmtree(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips = []

    def ajouter(cid: str, signal, snr, seed=None):
        path = audio_dir / f"{cid}.wav"
        ecrire_wav16(path, signal)
        clips.append(
            {
                "id": cid,
                "fichier": rel(path),
                "sha256": sha256_file(path),
                "duree_s": round(len(signal) / 16000.0, 3),
                "snr_db": snr,
                "seed_bruit": seed,
            }
        )

    ajouter("A01_propre", samples16, None)
    rms = float(np.sqrt(np.mean(samples16.astype(np.float64) ** 2)))
    for idx, snr in enumerate([15, 10, 5]):
        seed = 6001 + idx
        rng = np.random.default_rng(seed)
        noise = rng.normal(0.0, rms / (10.0 ** (snr / 20.0)), len(samples16)).astype(np.float32)
        bruite = np.clip(samples16 + noise, -1.0, 1.0)
        ajouter(f"A0{idx + 2}_bruit_{snr}db", bruite, snr, seed)
    jeu = {
        "schema": "numenia.s60.jeu.audio/1",
        "session": SESSION,
        "objet": "transcription de clips scelles ; WER et CER moyens, plus bas = mieux",
        "source": rel(AUDIO_SOURCE),
        "source_sha256": sha256_file(AUDIO_SOURCE),
        "transcript_reference": AUDIO_REFERENCE,
        "transcript_source": "transcription de reference connue du clip 01_jf_tebukuro (archive avatar)",
        "limite": "un seul clip source (6,3 s) decline en 4 variantes (propre + bruit blanc 15/10/5 dB) ; mesure la fidelite et la robustesse au bruit, pas la generalisation a d'autres voix",
        "clips": clips,
        "n_clips": len(clips),
        "metriques": ["wer", "cer"],
        "normalisation": "minuscules, accents et ponctuation retires, jetons separes par des espaces",
    }
    write_json(LAB / "audio.json", jeu)
    return jeu


def _build_profondeur() -> dict:
    scenes = []
    dst = ASSETS / "profondeur"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for i in range(10):
        sid = f"{i:04d}"
        src_png = DEPTH_SOURCE / f"{sid}.png"
        src_npy = DEPTH_SOURCE / f"{sid}.npy"
        if not src_png.exists() or not src_npy.exists():
            raise SystemExit(f"scene S48 absente : {sid}")
        shutil.copyfile(src_png, dst / f"{sid}.png")
        shutil.copyfile(src_npy, dst / f"{sid}.npy")
        scenes.append(
            {
                "id": sid,
                "image": rel(dst / f"{sid}.png"),
                "profondeur_gt": rel(dst / f"{sid}.npy"),
                "sha256_png": sha256_file(dst / f"{sid}.png"),
                "sha256_npy": sha256_file(dst / f"{sid}.npy"),
            }
        )
    jeu = {
        "schema": "numenia.s60.jeu.profondeur/1",
        "session": SESSION,
        "objet": "cartes de profondeur sur 10 scenes scellees ; AbsRel apres alignement d'echelle median, grille 45x60, plus bas = mieux",
        "source": "data/models/s48/dataset/test (split test S48), 10 premieres scenes",
        "scenes": scenes,
        "n_scenes": len(scenes),
        "metrique": "absrel (moyenne |s*pred - gt| / gt, s = mediane(gt/pred), grille 45x60)",
    }
    write_json(LAB / "profondeur.json", jeu)
    return jeu


def _build_segmentation() -> dict:
    images = []
    dst = ASSETS / "segmentation"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for idx, (forme, couleur, cx, cy, p, seed) in enumerate(SEG_PLAN, start=1):
        img, mask = generer_image(seed, forme, couleur, cx, cy, p)
        iid = f"S{idx:02d}"
        path = dst / f"{iid}.png"
        img.save(path)
        images.append(
            {
                "id": iid,
                "fichier": rel(path),
                "sha256": sha256_file(path),
                "forme": forme,
                "couleur": list(couleur),
                "centre": [cx, cy],
                "point": [cx, cy],
                "parametres": p,
                "seed": seed,
                "masque_gt_16": mask,
            }
        )
    jeu = {
        "schema": "numenia.s60.jeu.segmentation/1",
        "session": SESSION,
        "objet": "segmentation d'un objet sur image scellee avec point donne ; IoU sur grille 16x16, plus haut = mieux",
        "images": images,
        "n_images": len(images),
        "metrique": "iou moyen 16x16 (masque predit choisi par iou_scores le plus haut parmi les 3 masques)",
    }
    write_json(LAB / "segmentation.json", jeu)
    return jeu


def _build_embedding() -> dict:
    textes = []
    themes = {}
    for theme, phrases in TEXTES_THEMES.items():
        for idx, phrase in enumerate(phrases, start=1):
            tid = f"E{len(themes) + 1:02d}_{'abc'[idx - 1]}"
            textes.append({"id": tid, "theme": theme, "texte": phrase})
        themes[theme] = len(themes) + 1
    dst_t = ASSETS / "embedding" / "texte"
    if dst_t.exists():
        shutil.rmtree(dst_t)
    dst_t.mkdir(parents=True, exist_ok=True)
    for item in textes:
        (dst_t / f"{item['id']}.txt").write_text(item["texte"] + "\n", encoding="utf-8")

    dst_i = ASSETS / "embedding" / "image"
    if dst_i.exists():
        shutil.rmtree(dst_i)
    dst_i.mkdir(parents=True, exist_ok=True)
    images = []
    paires = []
    for idx, (forme, couleur, cx, cy, p) in enumerate(EMB_PLAN, start=1):
        base_seed = 6201 + (idx - 1) * 2
        for suffixe, dx, dy, seed in [("base", 0, 0, base_seed), ("pos", 7, -5, base_seed + 1)]:
            img, _ = generer_image(seed, forme, couleur, cx + dx, cy + dy, p)
            iid = f"I{idx:02d}_{suffixe}"
            path = dst_i / f"{iid}.png"
            img.save(path)
            images.append({"id": iid, "fichier": rel(path), "sha256": sha256_file(path), "forme": forme, "seed": seed})
        paires.append({"base": f"I{idx:02d}_base", "positif": f"I{idx:02d}_pos"})
    jeu = {
        "schema": "numenia.s60.jeu.embedding/1",
        "session": SESSION,
        "objet": "retrouver les voisins attendus : recall@k ; plus haut = mieux",
        "texte": {
            "textes": textes,
            "n_textes": len(textes),
            "themes": list(TEXTES_THEMES),
            "metrique": "recall@1 (top-1 d'un autre texte a le meme theme) et recall@3 (un des 3 premiers a le meme theme)",
        },
        "image": {
            "images": images,
            "paires": paires,
            "n_images": len(images),
            "metrique": "recall@1 symetrique sur 16 images : le plus proche d'une image doit etre sa paire (meme objet decale)",
        },
    }
    write_json(LAB / "embedding.json", jeu)
    return jeu


def _build_appariement() -> dict:
    def bloc(competence, organes, enseignant, statut, justification, defaut):
        return {
            "competence": competence,
            "organes": organes,
            "organe_defaut": defaut,
            "enseignant": enseignant,
            "role_enseignant": (entree_registre(enseignant) or {}).get("role") if enseignant else None,
            "statut_enseignant": statut,
            "justification": justification,
            "poids_attendus": poids_attendus(enseignant) if enseignant else None,
        }

    app = {
        "schema": "numenia.s60.appariement/1",
        "session": SESSION,
        "regle": "l'enseignant est un modele role ENSEIGNANT du catalogue S50/S51/S52 (registre S54), appele avec ses poids d'origine verifies par hash ; aucun lien de distillation n'etant archive, l'appariement par domaine est declare ici, avant toute execution, et ne change plus.",
        "competences": {
            "texte": bloc(
                "Texte (savoir)",
                TEXTE_ORGANES,
                ENSEIGNANT_TEXTE,
                "appele",
                "domaine langage ; s50/hermes-4-14b est role ENSEIGNANT, 9 Go, tient en RAM sur la machine ; s50/qwen3-30b-a3b (role ENSEIGNANT, 17,7 Go) n'a pas ete retenu : 21,8 Go de memoire de travail et pagination observees sur 32 Go pendant le probe, conditions non comparables. Tous les organes texte recoivent le meme prompt, le meme max_tokens et la meme grille.",
                "s50/qwen3-4b",
            ),
            "audio": bloc(
                "Audio (transcription)",
                [ORGANE_AUDIO],
                ENSEIGNANT_AUDIO,
                "appele",
                "domaine voix ; s50/qwen3-asr-1.7b est le seul ENSEIGNANT STT du catalogue S50 ; s50/qwen3-asr-0.6b est organe non execute (incompatibilite transformers). Memes 4 clips 16 kHz, meme normalisation WER/CER.",
                ORGANE_AUDIO,
            ),
            "profondeur": {
                "competence": "Profondeur",
                "organes": [ORGANE_PROFONDEUR],
                "organe_defaut": ORGANE_PROFONDEUR,
                "enseignant": ENSEIGNANT_PROFONDEUR,
                "role_enseignant": (entree_registre(ENSEIGNANT_PROFONDEUR) or {}).get("role"),
                "statut_enseignant": "non_executable",
                "justification": "domaine vision-3d ; les 4 ENSEIGNANT declarees (unidepth-vits14, unidepth-vitb14, mast3r, vggt-1b) ont ete testees au chargement hors ligne : configs personnalisees sans model_type / code modele absent, transformers 5.27.1 refuse. Aucune installation permise : enseignant n/d, publie comme limite.",
                "poids_attendus": poids_attendus(ENSEIGNANT_PROFONDEUR),
                "enseignants_verifies": [poids_attendus(e) for e in ENSEIGNANTS_PROFONDEUR],
            },
            "segmentation": {
                "competence": "Segmentation",
                "organes": ORGANES_SEGMENTATION,
                "organe_defaut": "s50/sam2.1-small",
                "enseignant": None,
                "role_enseignant": None,
                "statut_enseignant": "aucun_enseignant_declare",
                "justification": "aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation (sam2.1-small, sam2.1-large, siglip2, dinov2, rf-detr sont tous ORGANE) ; non mesurable. Reference frere sam2.1-large publiee comme non-enseignant.",
                "poids_attendus": None,
            },
            "embedding": {
                "competence": "Embedding / vecteurs",
                "organes": ORGANES_EMB_TEXTE + ORGANES_EMB_IMAGE,
                "organe_defaut": "s50/qwen3-embedding-0.6b",
                "enseignant": None,
                "role_enseignant": None,
                "statut_enseignant": "aucun_enseignant_declare",
                "justification": "aucun modele role ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs (qwen3-embedding-0.6b, dinov2-small/base sont ORGANE) ; non mesurable. Reference frere dinov2-base publiee comme non-enseignant.",
                "poids_attendus": None,
            },
            "vision_langage": {
                "competence": "Vision-langage",
                "organes": [],
                "organe_defaut": None,
                "enseignant": None,
                "role_enseignant": None,
                "statut_enseignant": "non_greffe",
                "justification": "aucun organe VLM actif dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 sont organes_non_execute ; aucun ENSEIGNANT VLM declare) ; greffe absente, non mesurable.",
                "poids_attendus": None,
            },
        },
        "hors_perimetre": {
            "raison": "S60 mesure 6 competences ; les 26 organes actifs hors de ces competences restent hors perimetre et sont listes en LIMITES",
            "organes_actifs_hors_perimetre": [
                "s50/qwen2.5-coder-7b (code.generer)",
                "s50/seed-coder-8b (code.generer)",
                "s50/granite-guardian-3.2-5b (securite.filtrer)",
                "s50/rf-detr-base (image.detection)",
                "s50/rf-detr-large (image.detection)",
                "s50/siglip2-so400m (image.texte)",
                "s51/silero-vad (audio.vad)",
                "s50/clap-htsat (audio.texte)",
            ],
            "note_texte": "les 11 organes texte.generer actifs sont tous mesures ; les 2 organes code.generer ne sont pas des organes texte/savoir.",
        },
    }
    write_json(APPARIEMENT, app)
    return app


def sceller() -> int:
    if SCELLEMENT.exists():
        print("refus : un sceau S60 existe deja (", SCELLEMENT, ")")
        return 1
    if LAB.exists():
        # on repart d'un dossier propre, mais jamais d'un dossier deja scelle
        for child in LAB.iterdir():
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
    LAB.mkdir(parents=True, exist_ok=True)
    PREUVES.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for model_id in (
        TEXTE_ORGANES
        + [ENSEIGNANT_TEXTE, ENSEIGNANT_AUDIO, ORGANE_AUDIO, ORGANE_PROFONDEUR]
        + ORGANES_SEGMENTATION
        + ORGANES_EMB_TEXTE
        + ORGANES_EMB_IMAGE
    ):
        e = entree_registre(model_id)
        if not e or not (ROOT / e["chemin"]).exists():
            raise SystemExit(f"modele absent du catalogue : {model_id}")
        if not manifest_pour(model_id):
            raise SystemExit(f"manifeste absent : {model_id}")
    _build_texte()
    _build_audio()
    _build_profondeur()
    _build_segmentation()
    _build_embedding()
    app = _build_appariement()
    fichiers = {}
    for name in ["texte.json", "audio.json", "profondeur.json", "segmentation.json", "embedding.json"]:
        p = LAB / name
        fichiers[name] = {"sha256": sha256_file(p), "octets": p.stat().st_size}
    assets = {}
    for p in sorted(ASSETS.rglob("*")):
        if p.is_file():
            assets[rel(p)] = sha256_file(p)
    empreinte = hashlib.sha256()
    for key in sorted(fichiers):
        empreinte.update(f"{key}:{fichiers[key]['sha256']}\n".encode())
    for key in sorted(assets):
        empreinte.update(f"{key}:{assets[key]}\n".encode())
    empreinte.update(f"appariement:{sha256_file(APPARIEMENT)}\n".encode())
    seal = {
        "schema": "numenia.s60.scellement/1",
        "session": SESSION,
        "principe": "les jeux sont scelles avant toute execution ; toute modification ulterieure est refusee",
        "scelle_le": now_iso(),
        "fichiers_scelles": fichiers,
        "assets": assets,
        "n_assets": len(assets),
        "appariement": {"fichier": "appariement.json", "sha256": sha256_file(APPARIEMENT)},
        "empreinte_globale": empreinte.hexdigest(),
        "compte": {
            "texte_questions": 8,
            "audio_clips": 4,
            "profondeur_scenes": 10,
            "segmentation_images": 8,
            "embedding_textes": 24,
            "embedding_images": 16,
        },
        "hors_perimetre": app["hors_perimetre"],
    }
    write_json(SCELLEMENT, seal)
    print("S60 jeux scelles :", seal["empreinte_globale"])
    print("questions texte:", 8, "| clips audio:", 4, "| scenes profondeur:", 10, "| images segmentation:", 8)
    print("textes embedding:", 24, "| images embedding:", 16, "| assets:", len(assets))
    print("appariement:", "enseignant texte =", ENSEIGNANT_TEXTE, "| audio =", ENSEIGNANT_AUDIO, "| profondeur =", ENSEIGNANT_PROFONDEUR, "(non executable) | segmentation/embedding/VLM = non mesurables")
    return 0


def verifier_scel() -> dict:
    if not SCELLEMENT.exists():
        raise SystemExit("sceau S60 absent : lancer --sceller d'abord")
    seal = load_json(SCELLEMENT, {})
    for name, meta in seal.get("fichiers_scelles", {}).items():
        p = LAB / name
        if not p.exists() or sha256_file(p) != meta.get("sha256"):
            raise SystemExit(f"jeu scelle modifie : {name}")
    for name, digest in seal.get("assets", {}).items():
        p = ROOT / name
        if not p.exists() or sha256_file(p) != digest:
            raise SystemExit(f"asset scelle modifie : {name}")
    app = LAB / "appariement.json"
    if not app.exists() or sha256_file(app) != seal.get("appariement", {}).get("sha256"):
        raise SystemExit("appariement modifie depuis le sceau")
    return seal


# ---------------------------------------------------------------------------
# Verification des poids
# ---------------------------------------------------------------------------


def modeles_mesures() -> list[str]:
    ids = (
        TEXTE_ORGANES
        + [ENSEIGNANT_TEXTE, ENSEIGNANT_AUDIO, ORGANE_AUDIO, ORGANE_PROFONDEUR]
        + ORGANES_SEGMENTATION
        + ORGANES_EMB_TEXTE
        + ORGANES_EMB_IMAGE
    )
    seen = []
    for i in ids:
        if i not in seen:
            seen.append(i)
    return seen


def verifier_poids(force: bool = False) -> dict:
    seal = verifier_scel()
    cache = load_json(VERIF_POIDS, {}) if VERIF_POIDS.exists() else {}
    anciens = {e["id"]: e for e in cache.get("modeles", [])}
    resultats = []
    for model_id in modeles_mesures():
        attendu = poids_attendus(model_id)
        e = entree_registre(model_id) or {}
        base = ROOT / e.get("chemin", "")
        details = []
        ok = True
        for f in attendu.get("fichiers", []):
            p = base / f["path"]
            taille = p.stat().st_size if p.exists() else None
            cle_cache = f"{model_id}|{f['path']}|{taille}|{f['sha256']}"
            if not force and p.exists() and p.stat().st_size == f.get("size"):
                mtime = int(p.stat().st_mtime_ns)
                old = anciens.get(model_id)
                if old and old.get("ok") and old.get("mtime_ns", {}).get(f["path"]) == mtime:
                    sha = old.get("sha256", {}).get(f["path"])
                    if sha == f.get("sha256"):
                        details.append({"path": f["path"], "size": taille, "sha256": sha, "ok": True, "cache": True})
                        continue
            sha = sha256_file(p) if p.exists() else None
            bon = bool(p.exists() and sha == f.get("sha256") and (f.get("size") is None or taille == f.get("size")))
            ok = ok and bon
            details.append({"path": f["path"], "size": taille, "sha256": sha, "attendu": f.get("sha256"), "ok": bon, "cache": False})
        mtimes = {f["path"]: int((base / f["path"]).stat().st_mtime_ns) for f in attendu.get("fichiers", []) if (base / f["path"]).exists()}
        sha_map = {d["path"]: d.get("sha256") for d in details}
        resultats.append(
            {
                "id": model_id,
                "role": e.get("role"),
                "manifeste": attendu.get("manifeste"),
                "manifeste_sha256": attendu.get("manifeste_sha256"),
                "n_fichiers": len(details),
                "ok": ok,
                "sha256": sha_map,
                "mtime_ns": mtimes,
                "details": details,
            }
        )
        print(f"poids {model_id}: {'OK' if ok else 'ECHEC'} ({len(details)} fichiers)")
    payload = {
        "schema": "numenia.s60.verification_poids/1",
        "session": SESSION,
        "date": now_iso(),
        "regle": "chaque fichier du manifeste S50/S51/S52 est hashe sha256 et compare ; un hash different refuse l'evaluation de l'enseignant",
        "scellement_sha256": sha256_file(SCELLEMENT),
        "tous_ok": all(r["ok"] for r in resultats),
        "modeles": resultats,
    }
    write_json(VERIF_POIDS, payload)
    if not payload["tous_ok"]:
        raise SystemExit("hash de poids different du manifeste : evaluation refusee")
    return payload


def verifier_poids_enseignant(model_id: str) -> None:
    cache = load_json(VERIF_POIDS, {})
    e = next((m for m in cache.get("modeles", []) if m.get("id") == model_id), None)
    if not e or not e.get("ok"):
        raise SystemExit(f"poids non verifies pour {model_id} : lancer --verifier-poids")


# ---------------------------------------------------------------------------
# Evaluation par domaine
# ---------------------------------------------------------------------------


def _preuve(domaine: str, model_id: str) -> Path:
    return PREUVES / f"{domaine}__{slug(model_id)}.json"


def _resume(p: dict, n: int) -> dict:
    if not p:
        return {"ok": False, "score": None, "preuve": None}
    duree = p.get("duree_s")
    dom = p.get("domaine")
    mid = p.get("modele_id")
    return {
        "ok": bool(p.get("ok")),
        "score": p.get("score"),
        "n": n,
        "duree_s": duree,
        "latence_moyenne_s": round(duree / n, 2) if duree and n else None,
        "pic_memoire_mo": p.get("pic_memoire_mo"),
        "preuve": rel(_preuve(dom, mid)) if dom and mid else None,
        "secondaire": p.get("secondaire"),
        "sortie_tronquee": p.get("sorties_tronquees", 0),
    }


def _run_texte(domaine: str, model_id: str, role: str, jeu: dict, seal_sha: str, force: bool) -> dict:
    proof_path = _preuve(domaine, model_id)
    if proof_path.exists() and not force:
        old = load_json(proof_path, {})
        if old.get("ok") and old.get("scellement_sha256") == seal_sha:
            return old
    inputs = {}
    for q in jeu["questions"]:
        inputs[q["id"]] = {"prompt": QUESTION_PROMPT.format(question=q["question"]), "max_tokens": MAX_TOKENS_TEXTE}
    spec = spec_pour(model_id)
    resp = call_worker(spec, inputs, timeout=2400)
    ok = bool(resp.get("ok"))
    sorties = {}
    notations = {}
    score = None
    tronquees = 0
    if ok:
        for q in jeu["questions"]:
            s = (resp.get("sorties") or {}).get(q["id"], {})
            texte = s.get("texte", "")
            fin = s.get("finish_reason")
            tronque = bool(s.get("truncated")) or fin == "length"
            if tronque:
                tronquees += 1
            norm = normaliser_reponse(texte)
            criteres = {c["id"]: bool(re.search(c["regex"], norm)) for c in q["criteres"]}
            sorties[q["id"]] = {"texte": texte, "finish_reason": fin, "tronque": tronque}
            notations[q["id"]] = {"juste": all(criteres.values()), "criteres": criteres, "reponse_normalisee": norm}
        score = round(sum(1 for x in notations.values() if x["juste"]) / len(jeu["questions"]), 4)
    p = {
        "schema": "numenia.s60.preuve.texte/1",
        "session": SESSION,
        "domaine": "texte",
        "modele_id": model_id,
        "role": role,
        "ok": ok,
        "erreur": resp.get("erreur"),
        "scellement_sha256": seal_sha,
        "jeu_sha256": sha256_file(LAB / "texte.json"),
        "prompt_template": QUESTION_PROMPT,
        "max_tokens": MAX_TOKENS_TEXTE,
        "mode": spec.get("mode", "chat"),
        "temperature": 0.0,
        "sorties": sorties,
        "notations": notations,
        "score": score,
        "n": len(jeu["questions"]),
        "sorties_tronquees": tronquees,
        "duree_s": resp.get("duree_s"),
        "duree_processus_s": resp.get("duree_processus_s"),
        "chargement_s": (resp.get("runtime") or {}).get("chargement_s"),
        "calcul_s": (resp.get("runtime") or {}).get("calcul_s"),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "horodatage": now_iso(),
    }
    write_json(proof_path, p)
    return p


def evaluer_texte(seal_sha: str, force: bool = False) -> dict:
    verifier_poids_enseignant(ENSEIGNANT_TEXTE)
    jeu = load_json(LAB / "texte.json")
    n = len(jeu["questions"])
    tp = _run_texte("texte", ENSEIGNANT_TEXTE, "enseignant", jeu, seal_sha, force)
    ens = {"id": ENSEIGNANT_TEXTE, "role": "ENSEIGNANT", "statut": "appele", "n": n, "metrique": "taux de bonnes reponses sur 8 questions ouvertes (grille scellee, regex)", "sens": "haut"}
    ens.update(_resume(tp, n))
    organes = {}
    for o in TEXTE_ORGANES:
        p = _run_texte("texte", o, "organe", jeu, seal_sha, force)
        organes[o] = _resume(p, n)
        print(f"texte {o}: {organes[o]['score']} ({p.get('duree_s')}s, pic {p.get('pic_memoire_mo')} Mo)")
    print(f"texte enseignant {ENSEIGNANT_TEXTE}: {ens['score']} ({tp.get('duree_s')}s, pic {tp.get('pic_memoire_mo')} Mo)")
    return {"competence": "Texte (savoir)", "metrique": ens["metrique"], "sens": "haut", "enseignant": ens, "organes": organes, "defaut": "s50/qwen3-4b", "details": {"n_questions": n, "sorties_tronquees": tp.get("sorties_tronquees"), "domaines": jeu["repartition_domaines"]}}


def _run_audio(domaine: str, model_id: str, role: str, jeu: dict, seal_sha: str, force: bool) -> dict:
    proof_path = _preuve(domaine, model_id)
    if proof_path.exists() and not force:
        old = load_json(proof_path, {})
        if old.get("ok") and old.get("scellement_sha256") == seal_sha:
            return old
    inputs = {c["id"]: {"audio": c["fichier"]} for c in jeu["clips"]}
    spec = spec_pour(model_id)
    resp = call_worker(spec, inputs, timeout=2400)
    ok = bool(resp.get("ok"))
    sorties = {}
    notations = {}
    wer_moyen = None
    cer_moyen = None
    if ok:
        wers = []
        cers = []
        for c in jeu["clips"]:
            s = (resp.get("sorties") or {}).get(c["id"], {})
            texte = s.get("texte", "")
            w = wer(jeu["transcript_reference"], texte)
            ce = cer(jeu["transcript_reference"], texte)
            wers.append(w)
            cers.append(ce)
            sorties[c["id"]] = {"texte": texte, "brut": s.get("brut")}
            notations[c["id"]] = {"wer": w, "cer": ce}
        wer_moyen = round(sum(wers) / len(wers), 4)
        cer_moyen = round(sum(cers) / len(cers), 4)
    p = {
        "schema": "numenia.s60.preuve.audio/1",
        "session": SESSION,
        "domaine": "audio",
        "modele_id": model_id,
        "role": role,
        "ok": ok,
        "erreur": resp.get("erreur"),
        "scellement_sha256": seal_sha,
        "jeu_sha256": sha256_file(LAB / "audio.json"),
        "transcript_reference": jeu["transcript_reference"],
        "sorties": sorties,
        "notations": notations,
        "score": wer_moyen,
        "secondaire": {"cer_moyen": cer_moyen, "wer_moyen": wer_moyen},
        "n": len(jeu["clips"]),
        "duree_s": resp.get("duree_s"),
        "duree_processus_s": resp.get("duree_processus_s"),
        "chargement_s": (resp.get("runtime") or {}).get("chargement_s"),
        "calcul_s": (resp.get("runtime") or {}).get("calcul_s"),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "horodatage": now_iso(),
    }
    write_json(proof_path, p)
    return p


def evaluer_audio(seal_sha: str, force: bool = False) -> dict:
    verifier_poids_enseignant(ENSEIGNANT_AUDIO)
    jeu = load_json(LAB / "audio.json")
    n = len(jeu["clips"])
    tp = _run_audio("audio", ENSEIGNANT_AUDIO, "enseignant", jeu, seal_sha, force)
    ens = {"id": ENSEIGNANT_AUDIO, "role": "ENSEIGNANT", "statut": "appele", "n": n, "metrique": "WER moyen sur 4 clips scelles (propre + bruit 15/10/5 dB) ; plus bas = mieux", "sens": "bas"}
    ens.update(_resume(tp, n))
    op = _run_audio("audio", ORGANE_AUDIO, "organe", jeu, seal_sha, force)
    organes = {ORGANE_AUDIO: _resume(op, n)}
    print(f"audio enseignant {ENSEIGNANT_AUDIO}: WER {ens['score']} CER {ens.get('secondaire', {}).get('cer_moyen')} ({tp.get('duree_s')}s)")
    print(f"audio {ORGANE_AUDIO}: WER {organes[ORGANE_AUDIO]['score']} ({op.get('duree_s')}s)")
    return {"competence": "Audio (transcription)", "metrique": ens["metrique"], "sens": "bas", "enseignant": ens, "organes": organes, "defaut": ORGANE_AUDIO, "details": {"n_clips": n, "secondaire_enseignant": ens.get("secondaire"), "secondaire_organe": organes[ORGANE_AUDIO].get("secondaire")}}


def _absrel_nearness(grille, gt_full) -> tuple:
    """AbsRel sur la profondeur metrique inverse (proche = grand), convention Depth Anything V2 / juge S48.

    Le .npy scelle contient la profondeur metrique GT ; le modele sort une
    carte de proximite (predicted_depth).  On transforme le GT (1 / max(gt, 0,2))
    sur la grille 45x60 puis on aligne l'echelle mediane, comme le juge S48.
    """
    import numpy as np

    gt = np.asarray(gt_full, dtype=np.float32)
    if gt.shape != (45, 60):
        gt = gt.reshape(45, gt.shape[0] // 45, 60, gt.shape[1] // 60).mean(axis=(1, 3))
    gt_near = 1.0 / np.clip(gt, 0.2, None)
    pred = np.asarray(grille, dtype=np.float32) if grille else None
    if pred is None or pred.shape != (45, 60):
        return None
    valide = np.isfinite(gt_near) & np.isfinite(pred) & (gt_near > 0) & (pred > 0)
    if not valide.any():
        return None
    g = gt_near[valide]
    pr = pred[valide]
    echelle = float(np.median(g / pr))
    absrel = float(np.mean(np.abs(echelle * pr - g) / g))
    corr = float(np.corrcoef(g, pr)[0, 1]) if len(g) > 2 else 0.0
    return absrel, echelle, corr, int(valide.sum())


def evaluer_profondeur(seal_sha: str, force: bool = False) -> dict:
    import numpy as np

    jeu = load_json(LAB / "profondeur.json")
    proof_path = _preuve("profondeur", ORGANE_PROFONDEUR)
    p = load_json(proof_path, {}) if proof_path.exists() and not force else {}
    if not (p.get("ok") and p.get("scellement_sha256") == seal_sha):
        inputs = {s["id"]: {"image": s["image"]} for s in jeu["scenes"]}
        resp = call_worker(spec_pour(ORGANE_PROFONDEUR), inputs, timeout=1200)
        ok = bool(resp.get("ok"))
        scenes = {}
        absrels = []
        if ok:
            for s in jeu["scenes"]:
                sortie = (resp.get("sorties") or {}).get(s["id"], {})
                grille = sortie.get("grille")
                gt_full = np.load(ROOT / s["profondeur_gt"]).astype(np.float32)
                calcul = _absrel_nearness(grille, gt_full)
                if calcul is None:
                    scenes[s["id"]] = {"absrel": None, "erreur": "grille absente ou aucun pixel valide"}
                    continue
                absrel, echelle, corr, n_valide = calcul
                absrels.append(absrel)
                scenes[s["id"]] = {"absrel": round(absrel, 4), "echelle": round(echelle, 4), "correlation": round(corr, 4), "n_pixels": n_valide}
        score = round(sum(absrels) / len(absrels), 4) if absrels else None
        p = {
            "schema": "numenia.s60.preuve.profondeur/1",
            "session": SESSION,
            "domaine": "profondeur",
            "modele_id": ORGANE_PROFONDEUR,
            "role": "organe",
            "ok": ok,
            "erreur": resp.get("erreur"),
            "scellement_sha256": seal_sha,
            "jeu_sha256": sha256_file(LAB / "profondeur.json"),
            "scenes": scenes,
            "gt_convention": "1 / profondeur_metrique GT (proche = grand, plancher 0,2 m), identique au juge S48 ; le .npy scelle reste la profondeur metrique brute",
            "score": score,
            "n": len(jeu["scenes"]),
            "duree_s": resp.get("duree_s"),
            "duree_processus_s": resp.get("duree_processus_s"),
            "chargement_s": (resp.get("runtime") or {}).get("chargement_s"),
            "calcul_s": (resp.get("runtime") or {}).get("calcul_s"),
            "pic_memoire_mo": resp.get("pic_memoire_mo"),
            "horodatage": now_iso(),
        }
        write_json(proof_path, p)
    else:
        p = load_json(proof_path)
    organes = {ORGANE_PROFONDEUR: _resume(p, len(jeu["scenes"]))}
    print(f"profondeur {ORGANE_PROFONDEUR}: AbsRel {organes[ORGANE_PROFONDEUR]['score']} ({p.get('duree_s')}s)")
    tentatives = []
    for model_id in ENSEIGNANTS_PROFONDEUR:
        e = entree_registre(model_id) or {}
        mpath = ROOT / e.get("chemin", "")
        erreur = None
        try:
            from transformers import AutoConfig

            AutoConfig.from_pretrained(str(mpath), local_files_only=True, trust_remote_code=False)
            erreur = "chargement de config inattendu (aucune evaluation lancee)"
        except Exception as exc:  # noqa: BLE001
            erreur = f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"
        tentatives.append({"id": model_id, "role": e.get("role"), "config": rel(mpath / "config.json") if (mpath / "config.json").exists() else None, "erreur": erreur})
    tp = {
        "schema": "numenia.s60.tentative.enseignant/1",
        "session": SESSION,
        "domaine": "profondeur",
        "date": now_iso(),
        "tentatives": tentatives,
        "conclusion": "les 4 enseignants profondeur du catalogue refusent de se charger hors ligne (configs personnalisees sans model_type, code modele absent) ; aucune installation n'est permise",
    }
    write_json(LAB / "tentatives_profondeur.json", tp)
    ens = {
        "id": ENSEIGNANT_PROFONDEUR,
        "role": "ENSEIGNANT",
        "statut": "non_executable",
        "score": None,
        "n": len(jeu["scenes"]),
        "metrique": "AbsRel moyen sur la profondeur inverse (proche = grand, convention Depth Anything V2 / juge S48), alignement d'echelle median, grille 45x60 ; plus bas = mieux",
        "sens": "bas",
        "raison": tp["conclusion"],
        "tentatives": tentatives,
    }
    return {"competence": "Profondeur", "metrique": ens["metrique"], "sens": "bas", "enseignant": ens, "organes": organes, "defaut": ORGANE_PROFONDEUR, "details": {"n_scenes": len(jeu["scenes"]), "source": jeu["source"]}}


def _score_segmentation(p: dict, jeu: dict) -> tuple:
    details = {}
    ious = []
    for img in jeu["images"]:
        s = (p.get("sorties") or {}).get(img["id"], {})
        masques = s.get("masques_16") or []
        scores = s.get("ious") or []
        if not masques:
            details[img["id"]] = {"iou": None, "erreur": "aucun masque"}
            continue
        idx = max(range(len(masques)), key=lambda i: scores[i] if i < len(scores) else 0.0)
        iou = iou_masque(masques[idx], img["masque_gt_16"])
        ious.append(iou)
        details[img["id"]] = {"iou": iou, "iou_score_predit": round(float(scores[idx]), 4) if idx < len(scores) else None, "masque_choisi": idx}
    score = round(sum(ious) / len(ious), 4) if ious else None
    return score, details


def evaluer_segmentation(seal_sha: str, force: bool = False) -> dict:
    jeu = load_json(LAB / "segmentation.json")
    organes = {}
    for o in ORGANES_SEGMENTATION:
        proof_path = _preuve("segmentation", o)
        p = load_json(proof_path, {}) if proof_path.exists() and not force else {}
        if not (p.get("ok") and p.get("scellement_sha256") == seal_sha):
            inputs = {img["id"]: {"image": img["fichier"], "point": img["point"]} for img in jeu["images"]}
            resp = call_worker(spec_pour(o), inputs, timeout=1800)
            ok = bool(resp.get("ok"))
            p = {
                "schema": "numenia.s60.preuve.segmentation/1",
                "session": SESSION,
                "domaine": "segmentation",
                "modele_id": o,
                "role": "organe",
                "ok": ok,
                "erreur": resp.get("erreur"),
                "scellement_sha256": seal_sha,
                "jeu_sha256": sha256_file(LAB / "segmentation.json"),
                "sorties": resp.get("sorties") if ok else {},
                "duree_s": resp.get("duree_s"),
                "duree_processus_s": resp.get("duree_processus_s"),
                "chargement_s": (resp.get("runtime") or {}).get("chargement_s"),
                "calcul_s": (resp.get("runtime") or {}).get("calcul_s"),
                "pic_memoire_mo": resp.get("pic_memoire_mo"),
                "horodatage": now_iso(),
            }
            if ok:
                score, details = _score_segmentation(p, jeu)
                p["score"] = score
                p["n"] = len(jeu["images"])
                p["details"] = details
            write_json(proof_path, p)
        organes[o] = _resume(p, len(jeu["images"]))
        print(f"segmentation {o}: IoU {organes[o]['score']} ({p.get('duree_s')}s)")
    ens = {
        "id": None,
        "role": None,
        "statut": "aucun_enseignant_declare",
        "score": None,
        "n": len(jeu["images"]),
        "metrique": "IoU moyen 16x16 sur 8 images scellees (point donne) ; plus haut = mieux",
        "sens": "haut",
        "raison": "aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation ; sam2.1-large est une reference frere ORGANE, pas un enseignant",
    }
    return {"competence": "Segmentation", "metrique": ens["metrique"], "sens": "haut", "enseignant": ens, "organes": organes, "defaut": "s50/sam2.1-small", "reference_frere": "s50/sam2.1-large", "details": {"n_images": len(jeu["images"])}}


def _recall_texte(vecteurs, textes, k: int) -> float:
    import numpy as np

    V = np.asarray(vecteurs, dtype=np.float32)
    V = V / np.clip(np.linalg.norm(V, axis=1, keepdims=True), 1e-9, None)
    sims = V @ V.T
    np.fill_diagonal(sims, -2.0)
    rappels = []
    for i, item in enumerate(textes):
        ordre = list(np.argsort(-sims[i])[:k])
        rappels.append(1.0 if any(textes[j]["theme"] == item["theme"] for j in ordre) else 0.0)
    return round(float(np.mean(rappels)), 4)


def _recall_image(vecteurs_par_id: dict, images: list[dict], paires: list[dict]) -> float:
    import numpy as np

    ids = [im["id"] for im in images]
    V = np.asarray([vecteurs_par_id[i] for i in ids], dtype=np.float32)
    V = V / np.clip(np.linalg.norm(V, axis=1, keepdims=True), 1e-9, None)
    sims = V @ V.T
    np.fill_diagonal(sims, -2.0)
    partenaire = {}
    for p in paires:
        partenaire[p["base"]] = p["positif"]
        partenaire[p["positif"]] = p["base"]
    justes = 0
    details = {}
    for i, iid in enumerate(ids):
        j = int(np.argmax(sims[i]))
        voisin = ids[j]
        ok = voisin == partenaire[iid]
        justes += 1 if ok else 0
        details[iid] = {"voisin": voisin, "ok": ok, "similarite": round(float(sims[i, j]), 4)}
    return round(justes / len(ids), 4), details


def evaluer_embedding(seal_sha: str, force: bool = False) -> dict:
    jeu = load_json(LAB / "embedding.json")
    res = {}

    # texte
    o = ORGANES_EMB_TEXTE[0]
    proof_path = _preuve("embedding_texte", o)
    p = load_json(proof_path, {}) if proof_path.exists() and not force else {}
    textes = jeu["texte"]["textes"]
    if not (p.get("ok") and p.get("scellement_sha256") == seal_sha):
        inputs = {"textes": {"textes": [t["texte"] for t in textes]}}
        resp = call_worker(spec_pour(o), inputs, timeout=1200)
        ok = bool(resp.get("ok"))
        vecteurs = ((resp.get("sorties") or {}).get("textes") or {}).get("vecteurs") if ok else None
        r1 = _recall_texte(vecteurs, textes, 1) if vecteurs else None
        r3 = _recall_texte(vecteurs, textes, 3) if vecteurs else None
        p = {
            "schema": "numenia.s60.preuve.embedding_texte/1",
            "session": SESSION,
            "domaine": "embedding_texte",
            "modele_id": o,
            "role": "organe",
            "ok": ok,
            "erreur": resp.get("erreur"),
            "scellement_sha256": seal_sha,
            "jeu_sha256": sha256_file(LAB / "embedding.json"),
            "dim": ((resp.get("sorties") or {}).get("textes") or {}).get("dim") if ok else None,
            "recall_at_1": r1,
            "recall_at_3": r3,
            "score": r1,
            "secondaire": {"recall_at_3": r3},
            "n": len(textes),
            "duree_s": resp.get("duree_s"),
            "duree_processus_s": resp.get("duree_processus_s"),
            "chargement_s": (resp.get("runtime") or {}).get("chargement_s"),
            "calcul_s": (resp.get("runtime") or {}).get("calcul_s"),
            "pic_memoire_mo": resp.get("pic_memoire_mo"),
            "horodatage": now_iso(),
        }
        write_json(proof_path, p)
    res["embedding_texte"] = {
        "competence": "Embedding texte",
        "metrique": "recall@1 sur 24 phrases / 8 themes (voisin le plus proche a le meme theme) ; plus haut = mieux",
        "sens": "haut",
        "enseignant": {"id": None, "role": None, "statut": "aucun_enseignant_declare", "score": None, "n": len(textes), "metrique": "recall@1", "sens": "haut", "raison": "aucun ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs"},
        "organes": {o: _resume(p, len(textes))},
        "defaut": o,
        "details": {"n_textes": len(textes), "themes": jeu["texte"]["themes"]},
    }
    print(f"embedding texte {o}: recall@1 {p.get('recall_at_1')} recall@3 {p.get('recall_at_3')}")

    # image
    organes = {}
    for o in ORGANES_EMB_IMAGE:
        proof_path = _preuve("embedding_image", o)
        p = load_json(proof_path, {}) if proof_path.exists() and not force else {}
        if not (p.get("ok") and p.get("scellement_sha256") == seal_sha):
            inputs = {im["id"]: {"image": im["fichier"]} for im in jeu["image"]["images"]}
            resp = call_worker(spec_pour(o), inputs, timeout=1800)
            ok = bool(resp.get("ok"))
            vecteurs = {}
            if ok:
                for im in jeu["image"]["images"]:
                    s = (resp.get("sorties") or {}).get(im["id"], {})
                    if s.get("vecteur"):
                        vecteurs[im["id"]] = s["vecteur"]
            r1, details = _recall_image(vecteurs, jeu["image"]["images"], jeu["image"]["paires"]) if len(vecteurs) == len(jeu["image"]["images"]) else (None, {})
            p = {
                "schema": "numenia.s60.preuve.embedding_image/1",
                "session": SESSION,
                "domaine": "embedding_image",
                "modele_id": o,
                "role": "organe",
                "ok": ok,
                "erreur": resp.get("erreur"),
                "scellement_sha256": seal_sha,
                "jeu_sha256": sha256_file(LAB / "embedding.json"),
                "score": r1,
                "details": details,
                "n": len(jeu["image"]["images"]),
                "duree_s": resp.get("duree_s"),
                "duree_processus_s": resp.get("duree_processus_s"),
                "chargement_s": (resp.get("runtime") or {}).get("chargement_s"),
                "calcul_s": (resp.get("runtime") or {}).get("calcul_s"),
                "pic_memoire_mo": resp.get("pic_memoire_mo"),
                "horodatage": now_iso(),
            }
            write_json(proof_path, p)
        organes[o] = _resume(p, len(jeu["image"]["images"]))
        print(f"embedding image {o}: recall@1 {organes[o]['score']}", f"({p.get('duree_s')}s)")
    res["embedding_image"] = {
        "competence": "Embedding image",
        "metrique": "recall@1 symetrique sur 16 images (le plus proche est la paire du meme objet decale) ; plus haut = mieux",
        "sens": "haut",
        "enseignant": {"id": None, "role": None, "statut": "aucun_enseignant_declare", "score": None, "n": len(jeu["image"]["images"]), "metrique": "recall@1", "sens": "haut", "raison": "aucun ENSEIGNANT du catalogue n'a le domaine vision/vecteurs"},
        "organes": organes,
        "defaut": "s50/dinov2-small",
        "reference_frere": "s50/dinov2-base",
        "details": {"n_images": len(jeu["image"]["images"])},
    }
    return res


DOMAINES = {
    "texte": evaluer_texte,
    "audio": evaluer_audio,
    "profondeur": evaluer_profondeur,
    "segmentation": evaluer_segmentation,
    "embedding_texte": lambda sha, force=False: evaluer_embedding(sha, force)["embedding_texte"],
    "embedding_image": lambda sha, force=False: evaluer_embedding(sha, force)["embedding_image"],
}


def evaluer(domaine: str = "all", force: bool = False) -> int:
    seal = verifier_scel()
    seal_sha = sha256_file(SCELLEMENT)
    verifier_poids(force=False)
    res = load_json(RESULTATS, {}) or {}
    res.update(
        {
            "schema": "numenia.s60.resultats/1",
            "session": SESSION,
            "scellement_sha256": seal_sha,
            "scelle_le": seal.get("scelle_le"),
            "regle": "meme jeu scelle, meme metrique, meme machine, memes conditions ; aucune retouche du jeu",
        }
    )
    res.setdefault("taches", {})
    res["core_sha256_avant"] = sha256_file(CORE)
    res["debut_evaluation"] = res.get("debut_evaluation") or now_iso()
    cibles = list(DOMAINES) if domaine == "all" else [domaine]
    for d in cibles:
        if d not in DOMAINES:
            raise SystemExit(f"domaine inconnu : {d}")
        if d in ("embedding_texte", "embedding_image"):
            emb = evaluer_embedding(seal_sha, force)
            res["taches"]["embedding_texte"] = emb["embedding_texte"]
            res["taches"]["embedding_image"] = emb["embedding_image"]
            print(f"[{d}] enregistre")
            continue
        out = DOMAINES[d](seal_sha, force)
        res["taches"][d] = out
        print(f"[{d}] enregistre")
    res["horodatage"] = now_iso()
    res["core_sha256_apres"] = sha256_file(CORE)
    res["core_inchange"] = res["core_sha256_apres"] == CORE_HASH and res["core_sha256_avant"] == CORE_HASH
    res.setdefault("vision_langage", {"competence": "Vision-langage", "statut": "non_greffe", "raison": "aucun organe VLM actif dans les 26 actifs S54 ; aucun ENSEIGNANT VLM declare", "enseignant": {"id": None, "statut": "non_greffe", "score": None}, "organes": {}})
    write_json(RESULTATS, res)
    print("core inchange :", res["core_inchange"])
    return 0


# ---------------------------------------------------------------------------
# Chaine complete : conversation -> gate -> organe -> reponse
# ---------------------------------------------------------------------------


def _score_texte_sorties(sorties: dict, jeu: dict) -> tuple:
    notations = {}
    for q in jeu["questions"]:
        texte = (sorties.get(q["id"]) or {}).get("texte", "")
        norm = normaliser_reponse(texte)
        crit = {c["id"]: bool(re.search(c["regex"], norm)) for c in q["criteres"]}
        notations[q["id"]] = {"juste": all(crit.values()), "criteres": crit, "reponse_normalisee": norm}
    score = round(sum(1 for x in notations.values() if x["juste"]) / len(jeu["questions"]), 4)
    return score, notations


def _gate_texte(jeu: dict) -> tuple:
    import numpy as np

    import s56_gate  # type: ignore

    model = load_json(GATE_FILE)
    if not model:
        raise SystemExit("gate S56 introuvable")
    candidates = [o for o in model["organes"] if o in TEXTE_ORGANES]
    seuil = float(model["seuil"])
    decisions = []
    demandes = {}
    for q in jeu["questions"]:
        prompt = QUESTION_PROMPT.format(question=q["question"])
        rows = [
            {"organe": o, "categorie": "savoir", "question": prompt, "mode": "chat", "max_tokens": MAX_TOKENS_TEXTE, "capacite": "texte.generer"}
            for o in candidates
        ]
        X = s56_gate.construire_X(rows, model["organes"], model["categories"])
        proba = s56_gate.predict_proba(X, model)
        idx = int(np.argmax(proba))
        best = candidates[idx]
        p = float(proba[idx])
        appel = bool(p >= seuil)
        decisions.append({"question_id": q["id"], "organe_choisi": best if appel else None, "meilleur_candidat": best, "probabilite": round(p, 6), "appel": appel, "seuil": round(seuil, 6)})
        if appel:
            demandes.setdefault(best, {})[q["id"]] = {"prompt": prompt, "max_tokens": MAX_TOKENS_TEXTE}
    return model, decisions, demandes


def chaine() -> int:
    seal = verifier_scel()
    seal_sha = sha256_file(SCELLEMENT)
    res = load_json(RESULTATS, {})
    if not res.get("taches"):
        raise SystemExit("resultats absents : lancer --evaluer d'abord")
    core_avant = sha256_file(CORE)
    taches = res["taches"]
    jeu_texte = load_json(LAB / "texte.json")
    chaine_t = {"competence": "Texte (savoir)"}
    model, decisions, demandes = _gate_texte(jeu_texte)
    sorties = {}
    notations = {}
    appels = {}
    durees = []
    pics = []
    for organ, inputs in demandes.items():
        resp = call_worker(spec_pour(organ), inputs, timeout=2400)
        appels[organ] = {
            "ok": bool(resp.get("ok")),
            "n": len(inputs),
            "duree_s": resp.get("duree_s"),
            "duree_processus_s": resp.get("duree_processus_s"),
            "pic_memoire_mo": resp.get("pic_memoire_mo"),
            "erreur": resp.get("erreur"),
        }
        if resp.get("ok"):
            for qid, s in (resp.get("sorties") or {}).items():
                sorties[qid] = s
        durees.append(float(resp.get("duree_s") or 0.0))
        if resp.get("pic_memoire_mo"):
            pics.append(float(resp["pic_memoire_mo"]))
    score, notations = _score_texte_sorties(sorties, jeu_texte)
    reponses = {q["id"]: {"texte": (sorties.get(q["id"]) or {}).get("texte"), "juste": notations[q["id"]]["juste"], "appel": next((d["appel"] for d in decisions if d["question_id"] == q["id"]), False), "organe": next((d["organe_choisi"] for d in decisions if d["question_id"] == q["id"]), None), "probabilite": next((d["probabilite"] for d in decisions if d["question_id"] == q["id"]), None)} for q in jeu_texte["questions"]}
    organes_choisis = {}
    for d in decisions:
        if d["organe_choisi"]:
            organes_choisis[d["organe_choisi"]] = organes_choisis.get(d["organe_choisi"], 0) + 1
    chaine_t.update(
        {
            "metrique": "taux de bonnes reponses (8 questions ouvertes, meme grille scellee)",
            "sens": "haut",
            "score": score,
            "n": len(jeu_texte["questions"]),
            "reponses": reponses,
            "decisions_gate": decisions,
            "appels": appels,
            "gate": {
                "modele": rel(GATE_FILE),
                "seuil": round(float(model["seuil"]), 6),
                "n_appels": sum(1 for d in decisions if d["appel"]),
                "n_abstentions": sum(1 for d in decisions if not d["appel"]),
                "organes_choisis": organes_choisis,
                "candidats": [o for o in model["organes"] if o in TEXTE_ORGANES],
            },
            "latence_moyenne_s": round(sum(durees) / len(jeu_texte["questions"]), 2),
            "pic_memoire_mo": max(pics) if pics else None,
            "note": "latence moyenne = somme des appels worker (chargement + calcul) par question",
        }
    )
    print(f"chaine texte: score {score}/1, appels {chaine_t['gate']['n_appels']}/8, latence moyenne {chaine_t['latence_moyenne_s']}s")

    # Audio : route directe S54 (audio.transcription)
    jeu_audio = load_json(LAB / "audio.json")
    resp = call_worker(spec_pour(ORGANE_AUDIO), {c["id"]: {"audio": c["fichier"]} for c in jeu_audio["clips"]}, timeout=1200)
    if resp.get("ok"):
        wers = [wer(jeu_audio["transcript_reference"], (resp.get("sorties") or {}).get(c["id"], {}).get("texte", "")) for c in jeu_audio["clips"]]
        cers = [cer(jeu_audio["transcript_reference"], (resp.get("sorties") or {}).get(c["id"], {}).get("texte", "")) for c in jeu_audio["clips"]]
        score_a = round(sum(wers) / len(wers), 4)
        cer_a = round(sum(cers) / len(cers), 4)
    else:
        score_a, cer_a = None, None
    chaine_audio = {
        "competence": "Audio (transcription)",
        "metrique": taches["audio"]["metrique"],
        "sens": "bas",
        "score": score_a,
        "secondaire": {"cer_moyen": cer_a},
        "n": len(jeu_audio["clips"]),
        "route": {"capacite": "audio.transcription", "organe": ORGANE_AUDIO},
        "gate": {"modele": "route directe S54 (un seul organe, pas de gate logistique)", "n_appels": 1},
        "latence_moyenne_s": round(float(resp.get("duree_s") or 0.0) / len(jeu_audio["clips"]), 2),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "ok": bool(resp.get("ok")),
        "erreur": resp.get("erreur"),
    }

    # Profondeur : route directe S54 (image.profondeur)
    jeu_prof = load_json(LAB / "profondeur.json")
    resp = call_worker(spec_pour(ORGANE_PROFONDEUR), {s["id"]: {"image": s["image"]} for s in jeu_prof["scenes"]}, timeout=1200)
    score_p = None
    if resp.get("ok"):
        import numpy as np

        absrels = []
        for s in jeu_prof["scenes"]:
            sortie = (resp.get("sorties") or {}).get(s["id"], {})
            grille = sortie.get("grille")
            if not grille:
                continue
            gt_full = np.load(ROOT / s["profondeur_gt"]).astype(np.float32)
            calcul = _absrel_nearness(grille, gt_full)
            if calcul is not None:
                absrels.append(calcul[0])
        score_p = round(sum(absrels) / len(absrels), 4) if absrels else None
    chaine_prof = {
        "competence": "Profondeur",
        "metrique": taches["profondeur"]["metrique"],
        "sens": "bas",
        "score": score_p,
        "n": len(jeu_prof["scenes"]),
        "route": {"capacite": "image.profondeur", "organe": ORGANE_PROFONDEUR},
        "gate": {"modele": "route directe S54 (un seul organe, pas de gate logistique)", "n_appels": 1},
        "latence_moyenne_s": round(float(resp.get("duree_s") or 0.0) / len(jeu_prof["scenes"]), 2),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "ok": bool(resp.get("ok")),
        "erreur": resp.get("erreur"),
    }

    # Segmentation : route S54 (image.segmentation) -> premier organe
    jeu_seg = load_json(LAB / "segmentation.json")
    organe_seg = "s50/sam2.1-small"
    resp = call_worker(spec_pour(organe_seg), {img["id"]: {"image": img["fichier"], "point": img["point"]} for img in jeu_seg["images"]}, timeout=1800)
    score_s = None
    if resp.get("ok"):
        p_tmp = {"sorties": resp.get("sorties") or {}}
        score_s, _ = _score_segmentation(p_tmp, jeu_seg)
    chaine_seg = {
        "competence": "Segmentation",
        "metrique": taches["segmentation"]["metrique"],
        "sens": "haut",
        "score": score_s,
        "n": len(jeu_seg["images"]),
        "route": {"capacite": "image.segmentation", "organe": organe_seg, "ordre": ORGANES_SEGMENTATION},
        "gate": {"modele": "route directe S54 (premier organe de la route)", "n_appels": 1},
        "latence_moyenne_s": round(float(resp.get("duree_s") or 0.0) / len(jeu_seg["images"]), 2),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "ok": bool(resp.get("ok")),
        "erreur": resp.get("erreur"),
    }

    # Embedding texte + image : routes S54
    jeu_emb = load_json(LAB / "embedding.json")
    organe_emb = ORGANES_EMB_TEXTE[0]
    resp = call_worker(spec_pour(organe_emb), {"textes": {"textes": [t["texte"] for t in jeu_emb["texte"]["textes"]]}}, timeout=1200)
    recall1 = None
    if resp.get("ok"):
        vecteurs = ((resp.get("sorties") or {}).get("textes") or {}).get("vecteurs")
        recall1 = _recall_texte(vecteurs, jeu_emb["texte"]["textes"], 1) if vecteurs else None
    chaine_emb = {
        "competence": "Embedding / vecteurs",
        "metrique": taches["embedding_texte"]["metrique"],
        "sens": "haut",
        "score": recall1,
        "n": len(jeu_emb["texte"]["textes"]),
        "route": {"capacite": "vecteur.texte", "organe": organe_emb},
        "gate": {"modele": "route directe S54 (un seul organe, pas de gate logistique)", "n_appels": 1},
        "latence_moyenne_s": round(float(resp.get("duree_s") or 0.0) / len(jeu_emb["texte"]["textes"]), 2),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "ok": bool(resp.get("ok")),
        "erreur": resp.get("erreur"),
    }
    organe_embi = "s50/dinov2-small"
    resp = call_worker(spec_pour(organe_embi), {im["id"]: {"image": im["fichier"]} for im in jeu_emb["image"]["images"]}, timeout=1800)
    recall1_i = None
    if resp.get("ok"):
        vec = {}
        for im in jeu_emb["image"]["images"]:
            s = (resp.get("sorties") or {}).get(im["id"], {})
            if s.get("vecteur"):
                vec[im["id"]] = s["vecteur"]
        if len(vec) == len(jeu_emb["image"]["images"]):
            recall1_i, _ = _recall_image(vec, jeu_emb["image"]["images"], jeu_emb["image"]["paires"])
    chaine_embi = {
        "competence": "Embedding image",
        "metrique": taches["embedding_image"]["metrique"],
        "sens": "haut",
        "score": recall1_i,
        "n": len(jeu_emb["image"]["images"]),
        "route": {"capacite": "vecteur.image", "organe": organe_embi},
        "gate": {"modele": "route directe S54 (premier organe de la route)", "n_appels": 1},
        "latence_moyenne_s": round(float(resp.get("duree_s") or 0.0) / len(jeu_emb["image"]["images"]), 2),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "ok": bool(resp.get("ok")),
        "erreur": resp.get("erreur"),
    }
    chaine_vlm = {"competence": "Vision-langage", "statut": "non_greffe", "score": None, "raison": "aucun organe VLM greffe ; conversation -> gate -> organe impossible"}

    core_apres = sha256_file(CORE)
    payload = {
        "schema": "numenia.s60.chaine/1",
        "session": SESSION,
        "date": now_iso(),
        "scellement_sha256": seal_sha,
        "resultats_sha256": sha256_file(RESULTATS),
        "principe": "conversation -> gate S56 inchange (gate.json) -> organe -> reponse ; pour les autres competences, route prioritaire de systeme.json S54. Aucun poids modifie, aucune fusion.",
        "taches": {
            "texte": chaine_t,
            "audio": chaine_audio,
            "profondeur": chaine_prof,
            "segmentation": chaine_seg,
            "embedding": chaine_emb,
            "embedding_image": chaine_embi,
            "vision_langage": chaine_vlm,
        },
        "non_fusion": {
            "fusion_poids": False,
            "organes_en_sous_processus_isole": True,
            "poids_organes_modifies": 0,
            "core_inchange": core_avant == CORE_HASH and core_apres == CORE_HASH,
        },
        "core_sha256_avant": core_avant,
        "core_sha256_apres": core_apres,
    }
    # verdict gate par competence (comparaison Numenia complete vs meilleur organe seul)
    for key, ckey in [("texte", "texte"), ("audio", "audio"), ("profondeur", "profondeur"), ("segmentation", "segmentation"), ("embedding", "embedding_texte"), ("embedding_image", "embedding_image")]:
        task = taches.get(ckey) or {}
        sens = task.get("sens", "haut")
        organes = task.get("organes") or {}
        best_id = None
        best_score = None
        for oid, o in organes.items():
            sc = o.get("score")
            if sc is None or not o.get("ok"):
                continue
            if best_score is None or (sens == "haut" and sc > best_score) or (sens == "bas" and sc < best_score):
                best_id, best_score = oid, sc
        comp_score = payload["taches"][key].get("score")
        payload["taches"][key]["organe_seul_reference"] = {"id": best_id, "score": best_score}
        if best_score is None or comp_score is None:
            payload["taches"][key]["degrade"] = None
            payload["taches"][key]["verdict_gate"] = "non mesurable"
            continue
        ratio = ratio_metrique(sens, best_score, comp_score)
        degrade = ratio is not None and ratio < SEUIL_EGALITE
        payload["taches"][key]["ratio_chaine_pct"] = ratio
        payload["taches"][key]["degrade"] = bool(degrade)
        payload["taches"][key]["verdict_gate"] = "🔴 gate en cause" if degrade else "🟢 le gate ne degrade pas"
        payload["taches"][key]["cause_degradation"] = (
            f"chaine complete {comp_score} vs organe seul {best_id} {best_score} : ratio {ratio}% < 95 % ; le gate a route vers {chaine_t['gate']['organes_choisis']} (appels {chaine_t['gate']['n_appels']}/8)" if degrade and key == "texte" else ("ecart de chaine" if degrade else None)
        )
    # chantier gate publie si degradation
    degrades = [k for k, v in payload["taches"].items() if v.get("degrade")]
    payload["gate_ok"] = len(degrades) == 0
    payload["chantier_gate"] = (
        {
            "cibles": degrades,
            "cause_suspectee": "le gate S56, calibre sur des QCM S55, choisit un organe ou s'abstient la ou l'organe le plus fort reussit ; conversation/gate ajoute une etape qui degrade la reponse finale",
            "action_proposee": "S61 : recalibrer ou desserrer le gate pour les questions ouvertes (seuil, features de type de question), ou router par defaut vers le meilleur organe mesure au lieu du premier de la route",
            "cout_estime": "faible a moyen — 0,5 a 1 jour de recalibrage, sans refonte de distillation",
        }
        if degrades
        else None
    )
    write_json(CHAINE, payload)
    print("chaine ecrite :", "gate_ok =", payload["gate_ok"], "| degradations:", degrades)
    return 0


# ---------------------------------------------------------------------------
# Tableau de verite, fiches chantier, rapports
# ---------------------------------------------------------------------------


def _erratum() -> dict:
    return load_json(ERRATUM, {}) or {}


def _erratum_texte() -> dict:
    return (_erratum().get("texte") or {}) if ERRATUM.exists() else {}


def _score_texte_retenu(oid: str, score_brut, erratum: dict):
    info = ((erratum.get("organes") or {}).get(oid) or {})
    if info.get("score") is not None:
        return info["score"]
    return score_brut


def charger_tout() -> tuple:
    seal = verifier_scel()
    res = load_json(RESULTATS, {})
    ch = load_json(CHAINE, {})
    if not res or not ch:
        raise SystemExit("resultats ou chaine absents : lancer --evaluer puis --chaine")
    return seal, res, ch


def _meilleur(organes: dict, sens: str):
    best_id, best_score = None, None
    for oid, o in organes.items():
        if not o.get("ok") or o.get("score") is None:
            continue
        sc = o["score"]
        if best_score is None or (sens == "haut" and sc > best_score) or (sens == "bas" and sc < best_score):
            best_id, best_score = oid, sc
    return best_id, best_score


def _ligne_competence(cle: str, res: dict, ch: dict) -> dict:
    taches = res.get("taches", {})
    chaine_t = ch.get("taches", {})
    if cle == "texte":
        t = taches.get("texte", {})
        sens = "haut"
        ens = t.get("enseignant", {})
        org = t.get("organes", {})
        erratum_t = _erratum_texte()
        if erratum_t:
            org = {oid: dict(o, score=_score_texte_retenu(oid, o.get("score"), erratum_t)) for oid, o in org.items()}
        best_id, best_score = _meilleur(org, sens)
        defaut = t.get("defaut", "s50/qwen3-4b")
        def_score = (org.get(defaut) or {}).get("score")
        metrique = t.get("metrique", "")
        extra = f"{t.get('details', {}).get('n_questions', 8)} questions ouvertes ; grille scellee ; enseignant de reference = role ENSEIGNANT apparie par domaine (pas de lien de distillation archive) ; test sature"
    elif cle == "audio":
        t = taches.get("audio", {})
        sens = "bas"
        ens = t.get("enseignant", {})
        org = t.get("organes", {})
        best_id, best_score = _meilleur(org, sens)
        defaut = t.get("defaut", ORGANE_AUDIO)
        def_score = (org.get(defaut) or {}).get("score")
        metrique = t.get("metrique", "")
        extra = "WER moyen ; CER en detail"
    elif cle == "profondeur":
        t = taches.get("profondeur", {})
        sens = "bas"
        ens = t.get("enseignant", {})
        org = t.get("organes", {})
        best_id, best_score = _meilleur(org, sens)
        defaut = t.get("defaut", ORGANE_PROFONDEUR)
        def_score = (org.get(defaut) or {}).get("score")
        metrique = t.get("metrique", "")
        extra = f"{t.get('details', {}).get('n_scenes', 10)} scenes S48 scellees"
    elif cle == "segmentation":
        t = taches.get("segmentation", {})
        sens = "haut"
        ens = t.get("enseignant", {})
        org = t.get("organes", {})
        best_id, best_score = _meilleur(org, sens)
        defaut = t.get("defaut", "s50/sam2.1-small")
        def_score = (org.get(defaut) or {}).get("score")
        metrique = t.get("metrique", "")
        extra = f"{t.get('details', {}).get('n_images', 8)} images scellees ; reference frere sam2.1-large (non enseignant)"
    elif cle == "embedding":
        tt = taches.get("embedding_texte", {})
        ti = taches.get("embedding_image", {})
        sens = "haut"
        ens = {"id": None, "role": None, "statut": "aucun_enseignant_declare", "score": None}
        org = tt.get("organes", {})
        best_id, best_score = _meilleur(org, sens)
        defaut = tt.get("defaut", "s50/qwen3-embedding-0.6b")
        def_score = best_score
        metrique = tt.get("metrique", "")
        best_i, score_i = _meilleur(ti.get("organes", {}), "haut")
        extra = f"texte : {tt.get('details', {}).get('n_textes', 24)} phrases / 8 themes ; image : {ti.get('details', {}).get('n_images', 16)} images (meilleur {best_i} recall@1 {fmt_score(score_i)})"
    elif cle == "vision_langage":
        sens = "haut"
        ens = {"id": None, "role": None, "statut": "non_greffe", "score": None}
        org = {}
        best_id, best_score = None, None
        defaut, def_score = None, None
        metrique = "grille de criteres non definie (aucun organe greffe)"
        extra = "aucun organe VLM actif"
    else:
        raise ValueError(cle)
    ratio = ratio_metrique(sens, ens.get("score"), best_score)
    ratio_def = ratio_metrique(sens, ens.get("score"), def_score)
    verdict = verdict_pour(ratio)
    verdict_def = verdict_pour(ratio_def)
    chaine_col = chaine_t.get(cle, {}) if cle != "embedding" else chaine_t.get("embedding", {})
    return {
        "cle": cle,
        "domaine": {"texte": "Texte (savoir)", "audio": "Audio (transcription)", "profondeur": "Profondeur", "segmentation": "Segmentation", "embedding": "Embedding / vecteurs", "vision_langage": "Vision-langage"}[cle],
        "metrique": metrique,
        "sens": sens,
        "enseignant": {"id": ens.get("id"), "score": ens.get("score"), "statut": ens.get("statut", "appele"), "role": ens.get("role"), "raison": ens.get("raison"), "secondaire": ens.get("secondaire")},
        "organe": {"id": best_id, "score": best_score, "defaut_id": defaut, "defaut_score": def_score, "ratio_defaut_pct": ratio_def, "verdict_defaut": verdict_def},
        "ratio_pct": ratio,
        "verdict": verdict,
        "chaine": {
            "score": chaine_col.get("score"),
            "latence_moyenne_s": chaine_col.get("latence_moyenne_s"),
            "pic_memoire_mo": chaine_col.get("pic_memoire_mo"),
            "degrade": chaine_col.get("degrade"),
            "verdict_gate": chaine_col.get("verdict_gate"),
            "gate": chaine_col.get("gate"),
            "statut": chaine_col.get("statut"),
        },
        "ecart_pct": round(100.0 - ratio, 1) if ratio is not None else None,
        "extra": extra,
    }


def _organe_detail(cle: str, res: dict) -> list[dict]:
    taches = res.get("taches", {})
    lignes = []
    if cle == "texte":
        t = taches.get("texte", {})
        ens = t.get("enseignant", {})
        erratum_t = _erratum_texte()
        e_org = erratum_t.get("organes") or {}
        for oid, o in t.get("organes", {}).items():
            info = e_org.get(oid) or {}
            score_brut = o.get("score")
            score = info.get("score", score_brut)
            ratio = ratio_metrique("haut", ens.get("score"), score)
            n = (erratum_t.get("n_questions") or 8)
            morceaux = []
            if info:
                if info.get("corrections"):
                    morceaux.append(f"brut {fmt_score(score_brut)} -> corrige {fmt_score(score)} (erratum T03, reponse « Soixante-huit. » non tronquee)")
                morceaux.append(f"sorties tronquees {info.get('sorties_tronquees')}/{n} ; justes non tronquees {info.get('justes_finales_non_tronquees')}/{n}")
            note = (erratum_t.get("notes") or {}).get(oid)
            if note:
                morceaux.append(note)
            lignes.append({"organe": oid, "competence": "Texte (savoir)", "enseignant": ens.get("id"), "score_enseignant": ens.get("score"), "score": score, "score_brut": score_brut, "ratio_pct": ratio, "verdict": verdict_pour(ratio), "ok": o.get("ok"), "latence_moyenne_s": o.get("latence_moyenne_s"), "pic_memoire_mo": o.get("pic_memoire_mo"), "secondaire": o.get("secondaire"), "sortie_tronquee": o.get("sortie_tronquee"), "corrections": info.get("corrections", 0), "sorties_tronquees": info.get("sorties_tronquees"), "justes_tronquees": info.get("justes_tronquees"), "justes_non_tronquees": info.get("justes_finales_non_tronquees"), "precision": " ; ".join(morceaux) if morceaux else "—"})
    elif cle == "audio":
        t = taches.get("audio", {})
        ens = t.get("enseignant", {})
        for oid, o in t.get("organes", {}).items():
            ratio = ratio_metrique("bas", ens.get("score"), o.get("score"))
            lignes.append({"organe": oid, "competence": "Audio (transcription)", "enseignant": ens.get("id"), "score_enseignant": ens.get("score"), "score": o.get("score"), "ratio_pct": ratio, "verdict": verdict_pour(ratio), "ok": o.get("ok"), "latence_moyenne_s": o.get("latence_moyenne_s"), "pic_memoire_mo": o.get("pic_memoire_mo"), "secondaire": o.get("secondaire")})
    elif cle == "profondeur":
        t = taches.get("profondeur", {})
        ens = t.get("enseignant", {})
        for oid, o in t.get("organes", {}).items():
            ratio = ratio_metrique("bas", ens.get("score"), o.get("score"))
            lignes.append({"organe": oid, "competence": "Profondeur", "enseignant": ens.get("id"), "score_enseignant": ens.get("score"), "score": o.get("score"), "ratio_pct": ratio, "verdict": verdict_pour(ratio), "ok": o.get("ok"), "latence_moyenne_s": o.get("latence_moyenne_s"), "pic_memoire_mo": o.get("pic_memoire_mo"), "secondaire": o.get("secondaire")})
    elif cle == "segmentation":
        t = taches.get("segmentation", {})
        ens = t.get("enseignant", {})
        for oid, o in t.get("organes", {}).items():
            ratio = ratio_metrique("haut", ens.get("score"), o.get("score"))
            lignes.append({"organe": oid, "competence": "Segmentation", "enseignant": "aucun (non mesurable)", "score_enseignant": None, "score": o.get("score"), "ratio_pct": ratio, "verdict": "🔴 n/d" if ratio is None else verdict_pour(ratio), "precision": "non mesurable : aucun enseignant declare", "ok": o.get("ok"), "latence_moyenne_s": o.get("latence_moyenne_s"), "pic_memoire_mo": o.get("pic_memoire_mo"), "secondaire": o.get("secondaire")})
    elif cle == "embedding":
        tt = taches.get("embedding_texte", {})
        for oid, o in tt.get("organes", {}).items():
            ratio = ratio_metrique("haut", None, o.get("score"))
            lignes.append({"organe": oid, "competence": "Embedding texte", "enseignant": "aucun (non mesurable)", "score_enseignant": None, "score": o.get("score"), "ratio_pct": ratio, "verdict": "🔴 n/d" if ratio is None else verdict_pour(ratio), "precision": "non mesurable : aucun enseignant declare", "ok": o.get("ok"), "latence_moyenne_s": o.get("latence_moyenne_s"), "pic_memoire_mo": o.get("pic_memoire_mo"), "secondaire": o.get("secondaire")})
        ti = taches.get("embedding_image", {})
        for oid, o in ti.get("organes", {}).items():
            ratio = ratio_metrique("haut", None, o.get("score"))
            lignes.append({"organe": oid, "competence": "Embedding image", "enseignant": "aucun (non mesurable)", "score_enseignant": None, "score": o.get("score"), "ratio_pct": ratio, "verdict": "🔴 n/d" if ratio is None else verdict_pour(ratio), "precision": "non mesurable : aucun enseignant declare", "ok": o.get("ok"), "latence_moyenne_s": o.get("latence_moyenne_s"), "pic_memoire_mo": o.get("pic_memoire_mo"), "secondaire": o.get("secondaire")})
    for l in lignes:
        if l.get("ratio_pct") is None and l.get("score_enseignant") is None:
            l["verdict"] = "🔴 n/d"
            if not l.get("precision"):
                l["precision"] = "non mesurable : aucun enseignant mesurable"
    return lignes


def _causes(cle: str, ligne: dict, res: dict, det: list[dict]) -> str:
    if ligne.get("verdict") == "🟢":
        return ""
    taches = res.get("taches", {})
    if cle == "texte":
        t = taches.get("texte", {})
        ens = t.get("enseignant", {})
        if ens.get("score") is None:
            return "enseignant non mesurable (chargement/echec worker) : egalite non mesurable"
        sous = [d for d in det if d["verdict"] != "🟢"]
        if not sous:
            return ""
        if ligne["verdict"] == "🟢":
            return "meilleur organe au seuil ; organes sous 95 % : " + ", ".join(f"{d['organe']} ({d['ratio_pct']} %)" for d in sous)
        # questions ratees du meilleur organe
        preuve = load_json(PREUVES / f"texte__{slug(ligne['organe']['id'])}.json", {})
        nots = preuve.get("notations", {})
        ratees = [qid for qid, n in nots.items() if not n.get("juste")]
        tronq = preuve.get("sorties_tronquees", 0)
        return (
            f"le meilleur organe {ligne['organe']['id']} obtient {ligne['organe']['score']} contre {ens.get('score')} a l'enseignant "
            f"(ratio {ligne['ratio_pct']} %) ; questions ratees : {', '.join(ratees) if ratees else 'aucune'} ; sorties tronquees : {tronq} ; "
            f"organe par defaut {ligne['organe']['defaut_id']} a {ligne['organe']['defaut_score']} ({ligne['organe']['ratio_defaut_pct']} %) ; "
            f"{len(sous)} organes sur {len(det)} sous 95 %"
        )
    if cle == "audio":
        t = taches.get("audio", {})
        ens = t.get("enseignant", {})
        o = ligne["organe"]
        if ens.get("score") is None or o.get("score") is None:
            return "mesure audio incomplete"
        p_org = load_json(PREUVES / f"audio__{slug(o['id'])}.json", {})
        p_ens = load_json(PREUVES / f"audio__{slug(ens['id'])}.json", {})
        return (
            f"WER organe {o['score']} vs enseignant {ens['score']} (ratio {ligne['ratio_pct']} %) ; CER organe {(p_org.get('secondaire') or {}).get('cer_moyen')} vs enseignant {(p_ens.get('secondaire') or {}).get('cer_moyen')} ; "
            f"organe 0,6 Md contre enseignant 1,7 Md ; clips bruit 15/10/5 dB"
        )
    if cle == "profondeur":
        dep = _erratum().get("profondeur") or {}
        sup = ""
        if dep:
            sup = f" ; erratum : le calcul litteral sur le GT brut donnerait AbsRel {dep.get('absrel_litteral_gt_brut')} (correlation {dep.get('correlation_litterale_moyenne')}), la carte DAv2 est une carte de proximite ; valeur retenue AbsRel {fmt_score(ligne['organe']['score'])} en convention S48 (profondeur inverse 1/max(gt,0,2), alignement d'echelle median)"
        return "enseignant non executable hors ligne : les 4 ENSEIGNANT vision-3d du catalogue (unidepth-vits14, unidepth-vitb14, mast3r, vggt-1b) ont des configs personnalisees sans model_type / code modele absent, transformers 5.27.1 refuse et aucune installation n'est permise ; organe seul mesure (AbsRel " + fmt_score(ligne["organe"]["score"]) + ") sans reference enseignant" + sup
    if cle == "segmentation":
        ref = taches.get("segmentation", {}).get("organes", {}).get("s50/sam2.1-large", {})
        pet = taches.get("segmentation", {}).get("organes", {}).get("s50/sam2.1-small", {})
        ratio_ref = ratio_metrique("haut", ref.get("score"), pet.get("score"))
        return f"aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation (sam2.1-small/large sont ORGANE) : egalite non mesurable ; reference frere sam2.1-large {fmt_score(ref.get('score'))} vs small {fmt_score(pet.get('score'))} (small = {ratio_ref} % du grand, non enseignant)"
    if cle == "embedding":
        ti = taches.get("embedding_image", {})
        ref = ti.get("organes", {}).get("s50/dinov2-base", {})
        pet = ti.get("organes", {}).get("s50/dinov2-small", {})
        ratio_ref = ratio_metrique("haut", ref.get("score"), pet.get("score"))
        return (
            "aucun modele role ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs (qwen3-embedding-0.6b, dinov2-small/base sont ORGANE) : egalite non mesurable ; "
            f"organe texte recall@1 {fmt_score(ligne['organe']['score'])} ; reference frere image dinov2-base {fmt_score(ref.get('score'))} vs small {fmt_score(pet.get('score'))} ({ratio_ref} %, non enseignant)"
        )
    if cle == "vision_langage":
        return "aucun organe VLM greffe dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 = organes non executes ; aucun ENSEIGNANT VLM declare) : non mesurable"
    return ""


def construire_egalite(seal: dict, res: dict, ch: dict) -> dict:
    cles = ["texte", "audio", "profondeur", "segmentation", "embedding", "vision_langage"]
    lignes = []
    details = []
    for cle in cles:
        ligne = _ligne_competence(cle, res, ch)
        det = _organe_detail(cle, res)
        ligne["cause"] = _causes(cle, ligne, res, det)
        ligne["organes_sous_95"] = sum(1 for d in det if d.get("score_enseignant") is not None and d["verdict"] != "🟢")
        ligne["organes_mesures"] = sum(1 for d in det if d["score"] is not None)
        lignes.append(ligne)
        details.extend(det)
    egales = sum(1 for l in lignes if l["verdict"] == "🟢")
    retard = len(lignes) - egales
    err = _erratum()
    texte_err = err.get("texte") or {}
    prof_err = err.get("profondeur") or {}
    errata = []
    if texte_err:
        n_corr = len(texte_err.get("corrections") or [])
        errata.append(
            f"Grille texte T03 : la grille scellee n'acceptait que 68 en chiffres alors que T04 accepte soixante-dix ; {n_corr} reponse(s) correcte(s) en lettres (« Soixante-huit. ») ont ete notees fausses a tort. Grille scellee inchangee ; score corrige sous la regle T03 accepte « soixante[- ]huit » (l'erratum corrige 0,875 -> 1,000 pour s51/gemma-4-e4b-heretic, verdict 🟢, fiche chantier annulee)."
        )
    if prof_err:
        errata.append(
            f"Profondeur : la definition scellee litterale sur le .npy metrique brut donne AbsRel {prof_err.get('absrel_litteral_gt_brut')} (correlation {prof_err.get('correlation_litterale_moyenne')}, carte inversee) ; la carte DAv2 est une carte de proximite et le juge S48 compare a la profondeur inverse 1/max(gt,0,2) : valeur retenue AbsRel {prof_err.get('absrel_convention_s48')} (convention S48). Les deux valeurs sont publiees, le jeu scelle est inchange."
        )
    return {
        "schema": "numenia.s60.egalite/1",
        "session": SESSION,
        "date": now_iso(),
        "scelle_le": seal.get("scelle_le"),
        "evalue_le": res.get("horodatage"),
        "chaine_le": ch.get("date"),
        "seuil_egalite_pct": SEUIL_EGALITE,
        "seuil_jaune_pct": SEUIL_JAUNE,
        "regle": "egalite = organe >= 95 % de la metrique de l'enseignant ; pour une erreur : organe <= enseignant/0,95, ratio = enseignant/organe x 100 ; pour un score : ratio = organe/enseignant x 100 ; 🟢 >= 95 %, 🟡 85-95 %, 🔴 < 85 % ; sous 95 % l'ecart exact et trois pistes sont publies",
        "colonnes_tableau": ["Domaine", "Enseignant (score)", "Organe seul (score)", "Ratio %", "Numenia complete (score)", "Verdict", "Cause si < 95 %"],
        "lignes": lignes,
        "details_par_organe": details,
        "n_competences": len(lignes),
        "n_egales": egales,
        "n_retard": retard,
        "errata": errata,
        "erratum_texte": {"regle": texte_err.get("regle"), "corrections": texte_err.get("corrections"), "grille_scellee_inchangee": texte_err.get("grille_scellee_inchangee"), "transparence": texte_err.get("organes"), "notes": texte_err.get("notes")},
        "erratum_profondeur": prof_err,
        "phrase_finale": f"le tableau de vérité est publié : {egales} compétences égales, {retard} en retard documenté — Numenia fait ce que ses maîtres savaient faire, ou le dit",
    }


def _cell_score(score, sens) -> str:
    return fmt_score(score, sens)


def _fiches(egal: dict, res: dict, ch: dict) -> list[dict]:
    fiches = []
    for l in egal["lignes"]:
        fiche = None
        if l["verdict"] in ("🟡", "🔴"):
            cle = l["cle"]
            cause = l["cause"]
            if cle == "texte":
                cause_s = f"le meilleur organe texte est a {l['ratio_pct']} % de l'enseignant ; ecart de taille/quantification Q4_K_M et de pre-traitement du prompt" if l["ratio_pct"] is not None else "enseignant non mesurable"
                action = "S61 : comparer le poids d'origine (non quantifie ou Q5/Q6) de l'organe le plus proche, verifier le prompt, puis distillation ciblee si l'ecart persiste"
                cout = "faible (0,5 j, quantification/prompt) a moyen (2-3 j, distillation ciblee)"
                pistes = "quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt/max_tokens 128 ; greffe incomplete (distillation ciblee S61)"
            elif cle == "audio":
                cause_s = "organe 0,6 Md vs enseignant 1,7 Md ; bruit ajoute et normalisation 16 kHz/padding"
                action = "S61 : tester un organe STT plus grand (qwen3-asr-0.6b non executable : corriger la greffe transformers) et un pre-traitement anti-bruit"
                cout = "moyen (1-2 j, greffe/pre-traitement)"
                pistes = "quantification du STT ; pre-traitement anti-bruit/16 kHz ; greffe incomplete (qwen3-asr-0.6b non executable, organe 0,6 Md)"
            elif cle == "profondeur":
                cause_s = "enseignant non executable hors ligne (code custom UniDepth/MASt3R/VGGT absent, config sans model_type) ; aucun score enseignant"
                action = "S61 : fournir le code de configuration local (sans installation reseau) ou declarer un enseignant de profondeur executable, puis rejouer les 10 scenes scellees ; d'ici la publier l'AbsRel de l'organe seul"
                cout = "moyen (1 jour d'integration locale) a eleve (re-distillation profondeur)"
                pistes = "quantification (sans objet, enseignant non execute) ; pre-traitement GT profondeur inverse/alignement d'echelle (deja applique) ; greffe incomplete (code modele enseignant absent, aucun enseignant executable)"
            elif cle == "segmentation":
                cause_s = "aucun enseignant segmentation declare au catalogue ; reference frere sam2.1-small vs large"
                action = "S61 : declarer un enseignant de segmentation (ou acter que la competence est sans maître) ; comparer sam2.1-small au grand modele frere"
                cout = "faible (0,5 j, declaration) a moyen (evaluer un enseignant)"
                pistes = "quantification (sans objet) ; pre-traitement point/masque 16x16 (deja aligne) ; greffe incomplete (aucun enseignant declare)"
            elif cle == "embedding":
                cause_s = "aucun enseignant embedding/vecteurs declare au catalogue ; organe texte seul, frere dinov2-base pour l'image"
                action = "S61 : declarer un enseignant d'embedding ou acter la competence sans maître ; verifier recall@3 et un jeu d'images plus dur"
                cout = "faible (0,5 j, declaration) a moyen (1 j, jeu enrichi)"
                pistes = "quantification (sans objet) ; pre-traitement normalisation/recall@k ; greffe incomplete (aucun enseignant declare)"
            else:
                cause_s = "aucun organe VLM greffe dans les 26 actifs S54 ; aucun enseignant VLM declare"
                action = "S61 : decider de la greffe VLM (qwen3-vl-8b / minicpm-v-4 non executes) ou acter l'absence ; pas de test VLM possible sans organe"
                cout = "eleve (greffe VLM, 1-3 j)"
                pistes = "quantification (sans objet) ; pre-traitement (sans objet) ; greffe incomplete (organe et enseignant VLM absents)"
            nd = sorted({d["organe"] for d in egal["details_par_organe"] if d.get("score_enseignant") is None and (d["competence"].startswith(cle.capitalize()) or (cle == "vision_langage" and d["competence"].startswith("Vision")) or (cle == "embedding" and d["competence"].startswith("Embedding")))})
            detail = cause
            if nd:
                detail += " ; organes sans enseignant mesurable (n/d, pas des echecs) : " + ", ".join(nd)
            fiche = {"cible": f"compétence {l['domaine']}", "cle": cle, "type": "competence", "verdict": l["verdict"], "ratio_pct": l["ratio_pct"], "ecart_pct": l["ecart_pct"], "cause_suspectee": cause_s, "action_proposee": action, "cout_estime": cout, "pistes": pistes, "detail": detail}
            fiches.append(fiche)
    for d in egal["details_par_organe"]:
        if d.get("score_enseignant") is None or d["verdict"] not in ("🟡", "🔴"):
            continue
        if d["competence"].startswith("Texte"):
            sous = f"organe {d['organe']} : {d['ratio_pct']} % de l'enseignant ({fmt_score(d['score'])} contre {fmt_score(d['score_enseignant'])}, ecart {round(100 - d['ratio_pct'], 1)} %)"
            if d.get("sorties_tronquees") is not None:
                sous += f" ; {d['sorties_tronquees']}/8 sorties tronquees dont {d.get('justes_tronquees', 0)} justes tronquees ; justes sur sorties completes {d.get('justes_non_tronquees', 0)}/8"
            c2 = "ecart de reponse sur question(s) ou sortie tronquee (raisonnement coupe a 128 jetons) ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B"
            if d["organe"] == "s50/qwen3-8b":
                c2 += " ; T08 tronquee : raisonnement anglais concluant « eight », hors grille 8/huit"
            a2 = "S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee"
            k2 = "faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee)"
            p2 = "quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee)"
            cle = "texte"
        elif d["competence"].startswith("Audio"):
            sous = f"organe {d['organe']} : {d['ratio_pct']} % de l'enseignant (WER {fmt_score(d['score'])} contre {fmt_score(d['score_enseignant'])})"
            c2 = "organe 0,6 Md vs enseignant 1,7 Md ; bruit et normalisation 16 kHz"
            a2 = "S61 : tester un STT plus grand ou un pre-traitement anti-bruit"
            k2 = "moyen (1-2 j)"
            p2 = "quantification du STT ; pre-traitement anti-bruit/16 kHz ; greffe incomplete (0,6 Md contre 1,7 Md)"
            cle = "audio"
        else:
            continue
        fiches.append({"cible": sous, "cle": cle, "type": "organe", "organe": d["organe"], "verdict": d["verdict"], "ratio_pct": d["ratio_pct"], "ecart_pct": round(100 - d["ratio_pct"], 1) if d["ratio_pct"] is not None else None, "cause_suspectee": c2, "action_proposee": a2, "cout_estime": k2, "pistes": p2, "detail": ""})
    gate_chantier = ch.get("chantier_gate")
    if gate_chantier:
        fiches.append({"cible": "gate S56 (chaine complete)", "cle": "gate", "type": "gate", "verdict": "🔴", "ratio_pct": None, "ecart_pct": None, "cause_suspectee": gate_chantier["cause_suspectee"], "action_proposee": gate_chantier["action_proposee"], "cout_estime": gate_chantier["cout_estime"], "pistes": "quantification (sans objet) ; pre-traitement du routage (features S55 inadaptees aux questions ouvertes, seuil 0,7772) ; greffe incomplete du gate (pas de feature de type de question ouverte)", "detail": "cibles : " + ", ".join(gate_chantier["cibles"])})
    return fiches


def _table_lignes(egal: dict) -> str:
    out = [
        "| Domaine | Enseignant (score) | Organe seul (score) | Ratio % | Numenia complète (score) | Verdict | Cause si < 95 % |",
        "|---|---|---|---|---|---|---|",
    ]
    for l in egal["lignes"]:
        ens = l["enseignant"]
        if ens.get("score") is None:
            ens_txt = f"n/d ({ens.get('statut')})"
        else:
            ens_txt = _cell_score(ens["score"], l["sens"])
            if l["cle"] == "audio":
                ens_txt = f"WER {ens_txt}"
        o = l["organe"]
        if l["cle"] == "audio":
            org_txt = f"WER {_cell_score(o['score'], l['sens'])} ({o['id']})"
        elif l["cle"] == "embedding":
            org_txt = f"recall@1 {_cell_score(o['score'], l['sens'])} ({o['id']})"
        else:
            org_txt = f"{_cell_score(o['score'], l['sens'])} ({o['id']})" if o["id"] else "n/d"
        ratio_txt = f"{l['ratio_pct']}" if l["ratio_pct"] is not None else "n/d"
        ch = l["chaine"]
        if ch.get("score") is None:
            ch_txt = f"n/d ({ch.get('statut') or 'non mesurable'})"
        elif l["cle"] == "audio":
            ch_txt = f"WER {_cell_score(ch['score'], l['sens'])}"
        else:
            ch_txt = _cell_score(ch["score"], l["sens"])
        cause = l["cause"] or ""
        if not cause and l["chaine"].get("degrade") and l["organe"].get("score") and l["chaine"].get("score") is not None:
            ratio_ch = round(100.0 * l["chaine"]["score"] / l["organe"]["score"], 1)
            cause = f"organe au seuil ; Numenia complète fait {ratio_ch} % de l'organe seul → gate en cause, chantier gate publié (fiche gate)"
        cause = (cause or "—").replace("|", "/")
        out.append(f"| **{l['domaine']}** | {ens_txt} | {org_txt} | {ratio_txt} | {ch_txt} | {l['verdict']} | {cause} |")
    return "\n".join(out)


def _table_details(egal: dict) -> str:
    out = [
        "| Organe | Compétence | Enseignant (score) | Organe (score) | Ratio % | Verdict | Écart | Précisions |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for d in egal["details_par_organe"]:
        ens = f"{d['enseignant']} : {_cell_score(d['score_enseignant'], 'bas' if d['competence'].startswith(('Audio', 'Profondeur')) else 'haut')}" if d["enseignant"] else "aucun"
        score = _cell_score(d["score"], "bas" if d["competence"].startswith(("Audio", "Profondeur")) else "haut")
        ratio = f"{d['ratio_pct']}" if d["ratio_pct"] is not None else "n/d"
        ecart = f"{round(100 - d['ratio_pct'], 1)} %" if (d["ratio_pct"] is not None and d["ratio_pct"] < 95) else ("—" if d["ratio_pct"] is not None else "n/d")
        precision = (d.get("precision") or "—").replace("|", "/")
        out.append(f"| {d['organe']} | {d['competence']} | {ens} | {score} | {ratio} | {d['verdict']} | {ecart} | {precision} |")
    return "\n".join(out)


def _table_fiches(fiches: list[dict]) -> str:
    out = ["| Cible | Verdict | Ratio % | Cause suspectée | Action proposée | Coût estimé | Trois pistes |", "|---|---|---|---|---|---|---|"]
    for f in fiches:
        ratio = f"{f['ratio_pct']}" if f.get("ratio_pct") is not None else "n/d"
        cause = (f["cause_suspectee"] or "").replace("|", "/")
        action = (f["action_proposee"] or "").replace("|", "/")
        cout = (f["cout_estime"] or "").replace("|", "/")
        pistes = (f.get("pistes") or "").replace("|", "/")
        out.append(f"| {f['cible']} | {f['verdict']} | {ratio} | {cause} | {action} | {cout} | {pistes} |")
    return "\n".join(out)


def _table_chaine(egal: dict, res: dict, ch: dict) -> str:
    out = [
        "| Compétence | Enseignant (score · latence · mémoire) | Organe seul (score · latence · mémoire) | Numenia complète (score · latence · mémoire) | Gate |",
        "|---|---|---|---|---|",
    ]
    for l in egal["lignes"]:
        cle = l["cle"]
        if cle == "vision_langage":
            out.append("| Vision-langage | n/d | n/d | n/d (non greffée) | — |")
            continue
        task = res["taches"].get(cle if cle != "embedding" else "embedding_texte", {})
        ens = task.get("enseignant", {})
        o = l["organe"]
        org_det = task.get("organes", {}).get(o["id"]) if cle != "embedding" else res["taches"].get("embedding_texte", {}).get("organes", {}).get(o["id"])
        org_det = org_det or {}

        def cell(score, lat, mem, sens, prefix=""):
            if score is None:
                return "n/d"
            s = _cell_score(score, sens)
            if cle == "audio":
                s = "WER " + s
            if cle == "embedding":
                s = "recall@1 " + s
            ltxt = f"{lat} s" if lat is not None else "n/d"
            mtxt = f"{mem} Mo" if mem is not None else "n/d"
            return f"{prefix}{s} · {ltxt} · {mtxt}"

        ens_cell = cell(ens.get("score"), ens.get("latence_moyenne_s"), ens.get("pic_memoire_mo"), l["sens"]) if ens.get("score") is not None else "n/d"
        org_cell = cell(o.get("score"), org_det.get("latence_moyenne_s"), org_det.get("pic_memoire_mo"), l["sens"])
        ch_cell = cell(l["chaine"].get("score"), l["chaine"].get("latence_moyenne_s"), l["chaine"].get("pic_memoire_mo"), l["sens"])
        verdict_gate = l["chaine"].get("verdict_gate") or "—"
        if cle == "texte":
            g = l["chaine"].get("gate") or {}
            choisis = g.get("organes_choisis") or {}
            organes_txt = ", ".join(f"{k} ×{v}" for k, v in choisis.items()) or "aucun"
            verdict_gate += f" (appels {g.get('n_appels', '—')}/8 ; {organes_txt})"
        out.append(f"| {l['domaine']} | {ens_cell} | {org_cell} | {ch_cell} | {verdict_gate} |")
    return "\n".join(out)


def _table_transparence_texte(egal: dict) -> str:
    texte = (egal.get("erratum_texte") or {})
    organes = texte.get("transparence") or {}
    if not organes:
        return ""
    ens_score = 1.0
    for l in egal["lignes"]:
        if l["cle"] == "texte" and l["enseignant"].get("score") is not None:
            ens_score = l["enseignant"]["score"]
    out = [
        "| Organe | Rôle | Score brut | Corrigé erratum | Sorties tronquées | Justes tronquées | Justes sur sorties complètes | Verdict retenu |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for oid, o in sorted(organes.items(), key=lambda kv: (-kv[1].get("score", 0), kv[0])):
        ratio = ratio_metrique("haut", ens_score, o.get("score"))
        verdict = verdict_pour(ratio)
        corr = f"{o.get('score'):.3f}" if o.get("corrections") else "—"
        out.append(
            f"| {oid} | {o.get('role')} | {o.get('score_brut'):.3f} | {corr} | {o.get('sorties_tronquees')}/8 | "
            f"{o.get('justes_tronquees')} | {o.get('justes_finales_non_tronquees')}/8 | {verdict} |"
        )
    return "\n".join(out)


def _bloc_errata(egal: dict) -> list[str]:
    errata = egal.get("errata") or []
    if not errata:
        return []
    out = ["## Errata publiés (jeux scellés inchangés)", ""]
    for e in errata:
        out.append(f"- {e}")
    out.append("- Aucune retouche du jeu : les preuves brutes restent publiées dans `preuves/*.json` ; l'erratum est une lecture documentée dans `erratum.json` (hash de `texte.json` vérifié contre le sceau).")
    out.append("")
    trans = _table_transparence_texte(egal)
    if trans:
        out += [
            "### Transparence des sorties texte (troncatures à 128 jetons)",
            "",
            trans,
            "",
            "Lecture : les 8 questions sont notées sur la sortie complète telle quelle (grille scellée) ; la colonne « justes sur sorties complètes » montre la part du score obtenue sans troncature. Un raisonnement coupé n'est pas une réponse finale : les points obtenus par une sortie tronquée sont publiés comme tels, sans les retirer du score principal.",
            "",
        ]
        notes = (egal.get("erratum_texte") or {}).get("notes") or {}
        for oid, note in notes.items():
            out.append(f"- Note `{oid}` : {note}")
        if notes:
            out.append("")
    return out


def _table_limites(egal: dict, res: dict) -> str:
    out = ["| Limite | Portée |", "|---|---|"]
    out.append("| Enseignant profondeur non exécutable hors ligne | les 4 ENSEIGNANT vision-3d du catalogue (UniDepth, MASt3R, VGGT) ont des configs personnalisées sans `model_type` et un code modèle absent ; transformers 5.27.1 refuse. Aucune installation permise : enseignant n/d, égalité non mesurable, organe seul mesuré (AbsRel). |")
    out.append("| Aucun enseignant déclaré pour segmentation et embedding | les modèles de ces domaines sont tous rôle ORGANE au registre S54 ; les ratios publiés à titre indicatif sont des références frères (sam2.1-large, dinov2-base), pas des enseignants. |")
    out.append("| Vision-langage non greffée | aucun organe VLM actif dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 non exécutés) ; aucune tâche VLM mesurable. |")
    out.append("| Appariement texte : un seul enseignant de référence | `s50/hermes-4-14b` (rôle ENSEIGNANT, 14B, poids Q4_K_M hash vérifiés) ; `s50/qwen3-30b-a3b` (17,7 Go) n'a pas été retenu après probe (21,8 Go de mémoire de travail, pagination sur 32 Go). Aucun lien de distillation n'est archivé : l'appariement par domaine est déclaré avant mesure. |")
    out.append("| Audio : un seul clip source décliné en 4 variantes | transcript de référence connu seulement pour `01_jf_tebukuro` (6,3 s) ; propre + bruit blanc 15/10/5 dB. Mesure la fidélité et la robustesse au bruit, pas la généralisation à d'autres voix. |")
    out.append("| Jeu texte : 8 questions ouvertes, saturé | 8 questions (français 2, maths 2, histoire 1, géographie 1, sciences 2), notation binaire par regex scellée ; l'enseignant et 6 organes font 8/8 après erratum : le test mesure un plancher de compétence, pas une hiérarchie fine, et ne mesure pas la qualité rédactionnelle. Pas de QCM, pas de LLM juge. |")
    out.append("| Profondeur : 10 scènes du split test S48 | scènes réutilisées telles quelles (copie hashée) ; le .npy scellé est la profondeur métrique brute, le modèle sort une carte de proximité : le GT est transformé en profondeur inverse (1/max(gt, 0,2), proche = grand, convention Depth Anything V2 et juge S48) puis AbsRel après alignement d'échelle médian sur grille 45×60 ; ce n'est pas une profondeur métrique absolue. Voir erratum profondeur ci-dessous. |")
    out.append("| Latence et mémoire | latence = durée worker (chargement + calcul) par item ; mémoire = pic RSS du processus worker. Le chargement d'un modèle est recompté à chaque appel worker isolé ; ce n'est pas une mesure de production à chaud. |")
    out.append("| 26 organes actifs, 6 compétences | les organes hors périmètre (code, sécurité, détection, image.texte, audio.vad, audio.texte) ne sont pas mesurés ici ; voir `appariement.json`. |")
    out.append("| Quantification | enseignants et organes texte sont en GGUF Q4_K_M (poids d'origine du catalogue) ; l'effet de quantification n'est pas isolé. |")
    out.append("| Conditions texte : mode chat unique, 128 jetons | le jeu scellé fixe le prompt unique, le mode chat, la température 0 et max_tokens 128 ; 5 organes texte ont un mode completion dans leur spec S54 et ont été appelés en mode chat pour l'égalité des conditions. Les sorties de raisonnement (qwen3-8b, qwen3.5) sont comptées telles quelles dans la limite de 128 jetons ; les sorties tronquées sont publiées. |")
    out.append("| Audio : enseignant sans contexte ni langue | qwen3-asr-1.7b reçoit le même clip seul que l'organe (aucun texte de contexte, aucune indication de langue) ; en production un contexte peut améliorer l'enseignant. Le clip source unique décliné en 4 variantes reste une limite de généralisation. |")
    err = egal.get("erratum_texte") or {}
    corr = err.get("corrections") or []
    if corr:
        c0 = corr[0]
        out.append(f"| Erratum grille texte T03 | La grille scellée n'acceptait que `68` en chiffres pour T03 alors que T04 accepte `soixante-dix` ; `{c0.get('organe')}` a répondu « {c0.get('reponse')} » (non tronqué) et a été noté faux à tort. La grille scellée reste inchangée ; l'erratum accepte `soixante[- ]huit` pour T03 et corrige son score de 0,875 à 1,000 (🟢, fiche annulée). Aucun autre cas sur les 12 preuves texte. |")
    dep = egal.get("erratum_profondeur") or {}
    if dep:
        out.append(f"| Erratum profondeur | La définition scellée littérale sur le `.npy` métrique brut donne AbsRel {dep.get('absrel_litteral_gt_brut')} (corrélation {dep.get('correlation_litterale_moyenne')}, carte inversée) ; la carte DAv2 est une carte de proximité et le juge S48 compare à la profondeur inverse : la valeur retenue est AbsRel {dep.get('absrel_convention_s48')} (convention S48). Les deux valeurs sont publiées dans `erratum.json`. |")
    return "\n".join(out)


def generer_egalite_md(egal: dict, res: dict, ch: dict, fiches: list[dict]) -> str:
    lignes = [
        "# S60 — Tableau de vérité : Numenia fait-elle ce que ses maîtres savaient faire ?",
        "",
        "> « une compétence transférée qui ne se manifeste pas au niveau de l'enseignant n'est pas transférée — elle est citée. »",
        "",
        f"Scellé le {egal.get('scelle_le')} · évalué le {egal.get('evalue_le')} · chaîne complète le {egal.get('chaine_le')} · 100 % hors ligne · même machine, mêmes conditions pour l'enseignant et l'élève.",
        f"Sceau : `{res.get('scellement_sha256', '')}`.",
        "",
        "## Définition de l'égalité (scellée avant mesure)",
        "",
        "- L'organe atteint **≥ 95 %** de la métrique de son enseignant.",
        "- Métrique de score (taux, IoU, recall@1) : ratio = organe / enseignant × 100. Métrique d'erreur (AbsRel, WER) : organe ≤ enseignant / 0,95 ; ratio = enseignant / organe × 100.",
        "- Verdict : 🟢 ≥ 95 % · 🟡 85–95 % · 🔴 < 85 %.",
        "- Sous 95 %, l'écart exact est publié, avec trois pistes (quantification, pré-traitement, greffe incomplète) dans les fiches chantier.",
        "- Aucune retouche du jeu : l'enseignant et l'élève passent le même test scellé, quelle que soit l'issue.",
        "- La colonne « Organe seul (score) » retient le **meilleur organe mesuré** pour la compétence ; le détail par organe donne tous les ratios, y compris l'organe par défaut de la route S54.",
        "- Pour le texte, les 11 organes et l'enseignant reçoivent le même prompt unique en mode chat, température 0, max_tokens 128 (le jeu scellé le fixe) ; les sorties de raisonnement sont comptées telles quelles.",
        "- Enseignant d'origine : aucun lien de distillation n'est archivé (aucune distillation n'a eu lieu, cf. S54) ; l'enseignant de référence est un **rôle ENSEIGNANT du catalogue apparié par domaine avant mesure** (`s50/hermes-4-14b`). Le jeu texte est saturé (enseignant 8/8, 6 organes 8/8 après erratum) : il mesure un plancher de compétence, pas une hiérarchie fine.",
        "",
        "## Tableau de vérité — une ligne par compétence",
        "",
        _table_lignes(egal),
        "",
        f"**Bilan : {egal['n_egales']} compétences égales sur {egal['n_competences']}, {egal['n_retard']} en retard documenté.**",
        "",
    ]
    lignes += _bloc_errata(egal)
    lignes += [
        "## Détail par organe (11 organes texte + audio + profondeur + segmentation + embedding)",
        "",
        _table_details(egal),
        "",
        "## Étape 3 — la chaîne complète : conversation → gate → organe → réponse",
        "",
        "| Compétence | Enseignant (score · latence · mémoire) | Organe seul (score · latence · mémoire) | Numenia complète (score · latence · mémoire) | Gate |",
        "|---|---|---|---|---|",
        _table_chaine(egal, res, ch).split("\n", 2)[2],
        "",
        "### Verdict du gate",
        "",
    ]
    if ch.get("gate_ok"):
        lignes.append("🟢 **Le gate ne dégrade pas** : pour chaque compétence mesurable, Numenia complète atteint au moins 95 % de l'organe seul de référence.")
    else:
        g = ch.get("chantier_gate") or {}
        lignes.append(f"🔴 **Le gate dégrade la chaîne complète** sur : {', '.join(g.get('cibles', []))}. Chantier gate publié ci-dessous.")
    if ch.get("taches", {}).get("texte", {}).get("decisions_gate"):
        lignes.append("")
        lignes.append("Décisions du gate S56 (inchangé) sur les 8 questions ouvertes :")
        for d in ch["taches"]["texte"]["decisions_gate"]:
            lignes.append(f"- {d['question_id']} → {d['organe_choisi'] or 'abstention'} (p = {d['probabilite']}, seuil {d['seuil']})")
    lignes += ["", "## Étape 5 — les échecs sont des chantiers", ""]
    if fiches:
        lignes.append(_table_fiches(fiches))
        lignes.append("")
        for f in fiches:
            if f["type"] == "competence":
                lignes += [
                    f"### Fiche chantier — {f['cible']} ({f['verdict']}, ratio {str(f['ratio_pct']) + ' %' if f['ratio_pct'] is not None else 'n/d'})",
                    f"- Cause suspectée : {f['cause_suspectee']}",
                    f"- Action proposée : {f['action_proposee']}",
                    f"- Coût estimé : {f['cout_estime']}",
                    f"- Trois pistes : {f.get('pistes')}",
                    f"- Mesure publiée : {f['detail']}",
                    "",
                ]
        lignes.append(f"Toutes les fiches ({len(fiches)} : compétences, organes sous 95 % face à un enseignant mesuré, gate) sont dans le tableau ci-dessus ; les fiches compétence détaillées suivent.")
    else:
        lignes.append("Aucun échec : aucune fiche chantier ouverte.")
    lignes += [
        "",
        "## Limites publiées",
        "",
        _table_limites(egal, res),
        "",
        "## Preuves et reproductibilité",
        "",
        "- Jeux scellés : `data/lab/s60/scellement.json` (hash de chaque jeu et de chaque asset).",
        "- Appariement : `data/lab/s60/appariement.json` (enseignants, organes, poids attendus, hors périmètre).",
        "- Poids : `data/lab/s60/verification_poids.json` (sha256 de chaque fichier de manifeste, refus si écart).",
        "- Résultats : `data/lab/s60/resultats.json` ; preuves par appel : `data/lab/s60/preuves/*.json`.",
        "- Chaîne complète : `data/lab/s60/chaine.json`.",
        "- Errata et transparence des troncatures : `data/lab/s60/erratum.json` (jeux scellés inchangés).",
        "- Rapport complet : `data/lab/s60/rapport.md`.",
        "",
        "## Phrase de clôture",
        "",
        egal["phrase_finale"],
        "",
    ]
    return "\n".join(lignes)


def _resume_poids() -> str:
    v = load_json(VERIF_POIDS, {}) or {}
    modeles = v.get("modeles", [])
    n_total = sum(m.get("n_fichiers", 0) for m in modeles)
    ext_poids = (".gguf", ".safetensors", ".bin", ".onnx", ".pt", ".pth", ".ckpt")
    n_poids = 0
    for m in modeles:
        for nom in (m.get("sha256") or {}).keys():
            if nom.lower().endswith(ext_poids):
                n_poids += 1
    return f"{len(modeles)} modèles, {n_total} fichiers de manifeste hashés (dont {n_poids} fichiers de poids), tous OK"


def generer_rapport_md(egal: dict, res: dict, ch: dict, fiches: list[dict], seal: dict) -> str:
    # trois pistes par échec : quantification, pré-traitement, greffe incomplète
    p_total = sum(len(v.get("organes", {})) for v in res.get("taches", {}).values()) + 1
    lignes = [
        "# S60 — « Aussi bien que son maître » : rapport de session",
        "",
        f"Date : {now_iso()} · Session S60 · Projet Numenia",
        "",
        "## Objectif et principe constitutionnel",
        "",
        "> « une compétence transférée qui ne se manifeste pas au niveau de l'enseignant n'est pas transférée — elle est citée. » La mesure décide, pas la déclaration.",
        "",
        "S60 mesure l'égalité de compétence organe par organe : Numenia doit faire, en situation réelle, ce que chaque IA enseignante sait faire. Même jeu scellé, même métrique, même machine, mêmes conditions pour l'enseignant (catalogue S50, poids originaux, hash vérifiés) et pour l'organe. Aucune retouche du jeu. Aucune refonte de distillation.",
        "",
        "## Résumé en une page",
        "",
        f"**{egal['phrase_finale']}.**",
        "",
        _table_lignes(egal),
        "",
        f"Bilan : **{egal['n_egales']} compétences égales** (🟢 ≥ 95 %), **{egal['n_retard']} en retard documenté** (🟡/🔴 ou non mesurable). "
        f"Le meilleur organe est publié par compétence ; le détail par organe donne les {sum(1 for d in egal['details_par_organe'] if d['score'] is not None)} organes mesurés : "
        f"{sum(1 for d in egal['details_par_organe'] if d['score'] is not None and d.get('score_enseignant') is not None)} face à un enseignant mesuré "
        f"(dont {sum(1 for d in egal['details_par_organe'] if d.get('score_enseignant') is not None and d['verdict'] != '🟢')} sous 95 %, publiés en fiches) et "
        f"{sum(1 for d in egal['details_par_organe'] if d.get('score_enseignant') is None)} sans enseignant mesurable (n/d publié).",
        "",
        "### Enseignants appariés (déclarés avant toute exécution, `appariement.json`)",
        "",
        "| Compétence | Enseignant | Rôle catalogue | Statut | Pourquoi |",
        "|---|---|---|---|---|",
        f"| Texte (savoir) | `{ENSEIGNANT_TEXTE}` | ENSEIGNANT | appelé | domaine langage ; 14B Q4_K_M (9 Go) tient en RAM ; `s50/qwen3-30b-a3b` écarté après probe (21,8 Go de mémoire de travail, pagination sur 32 Go) |",
        f"| Audio (transcription) | `{ENSEIGNANT_AUDIO}` | ENSEIGNANT | appelé | seul ENSEIGNANT STT du catalogue S50 ; remap des clés vérifié (0 clé manquante / 0 inattendue) |",
        f"| Profondeur | `{ENSEIGNANT_PROFONDEUR}` (et 3 autres) | ENSEIGNANT | non exécutable | configs UniDepth/MASt3R/VGGT sans `model_type` / code modèle absent ; transformers 5.27.1 refuse hors ligne |",
        "| Segmentation | aucun | — | non déclaré | tous les modèles de segmentation sont rôle ORGANE |",
        "| Embedding / vecteurs | aucun | — | non déclaré | tous les modèles d'embedding sont rôle ORGANE |",
        "| Vision-langage | aucun | — | non greffée | aucun organe VLM actif dans les 26 actifs S54 |",
        "",
        "Enseignant d'origine : aucun lien de distillation n'est archivé ; l'enseignant de référence est un rôle ENSEIGNANT du catalogue apparié par domaine avant mesure. Le jeu texte est saturé (enseignant 8/8, 6 organes 8/8 après erratum) : plancher de compétence, pas hiérarchie fine.",
        "",
    ]
    lignes += _bloc_errata(egal)
    lignes += [
        "## Étape 1 — jeux d'épreuves pareilles, scellés avant exécution",
        "",
        f"Sceau : `{res.get('scellement_sha256', '')}` · scellé le {seal.get('scelle_le')} · premier appel d'organe/enseignant après le sceau (vérifié par horodatage des preuves).",
        "",
        "| Jeu | Nature | Taille | Métrique | Hash |",
        "|---|---|---|---|---|",
        f"| Texte | questions ouvertes, grille regex scellée, prompt unique, chat, T=0, max_tokens {MAX_TOKENS_TEXTE} | 8 questions (français 2, maths 2, histoire 1, géographie 1, sciences 2) | taux de bonnes réponses | `{seal['fichiers_scelles']['texte.json']['sha256'][:16]}…` |",
        f"| Audio | 1 clip source décliné en 4 (propre + bruit blanc 15/10/5 dB), 16 kHz | 4 clips | WER (principal), CER | `{seal['fichiers_scelles']['audio.json']['sha256'][:16]}…` |",
        f"| Profondeur | 10 scènes S48 (image + GT .npy) copiées telles quelles | 10 scènes | AbsRel après alignement d'échelle médian, grille 45×60, GT en profondeur inverse (convention S48) | `{seal['fichiers_scelles']['profondeur.json']['sha256'][:16]}…` |",
        f"| Segmentation | 8 images neuves (seeds 6101–6108), point donné, masque GT 16×16 | 8 images | IoU moyen 16×16 | `{seal['fichiers_scelles']['segmentation.json']['sha256'][:16]}…` |",
        f"| Embedding texte | 24 phrases neuves, 8 thèmes × 3 | 24 textes | recall@1, recall@3 | `{seal['fichiers_scelles']['embedding.json']['sha256'][:16]}…` |",
        f"| Embedding image | 16 images neuves (8 paires objet décalé) | 16 images | recall@1 symétrique | `{seal['fichiers_scelles']['embedding.json']['sha256'][:16]}…` |",
        "",
        "Tous les hash d'assets sont dans `scellement.json` ; toute modification est refusée par `verifier_scel()`.",
        "",
        "## Étape 2 — critère d'égalité et résultats bruts",
        "",
        "- Égalité = organe ≥ 95 % de la métrique de l'enseignant.",
        "- Erreur (AbsRel, WER) : organe ≤ enseignant / 0,95, ratio = enseignant / organe × 100. Exemple : enseignant 0,310 → organe ≤ 0,326 ; ratio = 0,310 / organe × 100.",
        "- Score (taux, IoU, recall@1) : ratio = organe / enseignant × 100.",
        "- 🟢 ≥ 95 % · 🟡 85–95 % · 🔴 < 85 %. Sous 95 % : écart exact publié + trois pistes.",
        "",
        "### Détail par organe",
        "",
        _table_details(egal),
        "",
        "### Audio : WER et CER par variante",
        "",
    ]
    for label, mid, dom in [("Enseignant", ENSEIGNANT_AUDIO, "enseignant"), ("Organe", ORGANE_AUDIO, "organe")]:
        p = load_json(PREUVES / f"audio__{slug(mid)}.json", {})
        if p.get("ok"):
            morceaux = ", ".join(f"{cid} : WER {n['wer']} / CER {n['cer']}" for cid, n in p.get("notations", {}).items())
            lignes.append(f"- {label} `{mid}` : {morceaux}")
    lignes += ["", "### Profondeur : tentative de chargement des enseignants", ""]
    for t in load_json(LAB / "tentatives_profondeur.json", {}).get("tentatives", []):
        lignes.append(f"- `{t['id']}` ({t.get('role')}) : {t.get('erreur')}")
    lignes += [
        "",
        "## Étape 3 — la chaîne complète (conversation → gate → organe → réponse)",
        "",
        _table_chaine(egal, res, ch),
        "",
        f"- Gate utilisé : `data/lab/s56/gate/gate.json` **inchangé** (seuil {ch.get('taches', {}).get('texte', {}).get('gate', {}).get('seuil')}), features S56, catégorie « savoir », 11 candidats texte. Le gate n'a pas été réentraîné.",
        "- Pour les compétences non texte : route prioritaire de `data/lab/s54/systeme.json` (un seul organe par route), sans gate logistique ; la latence inclut le chargement du worker isolé.",
        f"- Résultat : {'🟢 le gate ne dégrade pas' if ch.get('gate_ok') else '🔴 le gate dégrade la chaîne complète'}.",
        "",
    ]
    if not ch.get("gate_ok"):
        g = ch.get("chantier_gate") or {}
        lignes += [
            "### Chantier gate (publié)",
            f"- Cibles : {', '.join(g.get('cibles', []))}",
            f"- Cause suspectée : {g.get('cause_suspectee')}",
            f"- Action proposée : {g.get('action_proposee')}",
            f"- Coût estimé : {g.get('cout_estime')}",
        ]
        tr_texte = ((egal.get("erratum_texte") or {}).get("transparence") or {})
        routé = (tr_texte.get("s50/qwen3-8b") or {})
        ref = (tr_texte.get("s50/qwen3-4b") or {})
        if routé and ref:
            lignes.append(
                f"- Organe routé par le gate : `s50/qwen3-8b`, 7/8 mais {routé.get('sorties_tronquees')} sorties tronquées "
                f"({routé.get('justes_tronquees')} justes tronquées, {routé.get('justes_finales_non_tronquees')}/8 justes sur sorties complètes) ; "
                f"l'organe de référence `s50/qwen3-4b` fait 8/8 avec {ref.get('sorties_tronquees')} troncature."
            )
        lignes.append("")
    if ch.get("taches", {}).get("texte", {}).get("decisions_gate"):
        lignes.append("Décisions du gate sur les 8 questions ouvertes :")
        for d in ch["taches"]["texte"]["decisions_gate"]:
            lignes.append(f"- {d['question_id']} → **{d['organe_choisi'] or 'abstention'}** (p = {d['probabilite']}, seuil {d['seuil']})")
        lignes.append("")
    lignes += [
        "## Étape 4 — le tableau de vérité",
        "",
        "- Fichier : `data/lab/s60/egalite.md` (tableau de vérité + détail + fiches).",
        "- Page du site : `/egalite`, liée depuis l'accueil (`/`), servie par `scripts/s60_status.py` ; mêmes ratios, même style que `/status`.",
        "",
        "## Étape 5 — les échecs sont des chantiers",
        "",
        "Chaque ligne 🟡 ou 🔴 ouvre une fiche (cause suspectée, action proposée, coût estimé). Aucune refonte de distillation dans S60 : on mesure d'abord, on répare dans S61 sur la base du tableau.",
        "",
    ]
    if fiches:
        lignes.append(_table_fiches(fiches))
        lignes.append("")
        vus = set()
        for f in fiches:
            if f["type"] != "competence":
                continue
            vus.add(f["cible"])
            lignes += [
                f"### Fiche chantier — {f['cible']} ({f['verdict']})",
                f"- Cause suspectée : {f['cause_suspectee']}",
                f"- Action proposée : {f['action_proposee']}",
                f"- Coût estimé : {f['cout_estime']}",
                f"- Trois pistes : {f.get('pistes')}",
                f"- Mesure publiée : {f['detail']}",
                "",
            ]
    else:
        lignes += ["Aucune fiche : tous les indicateurs mesurables sont au vert.", ""]
    lignes += [
        "## Vérifications",
        "",
        f"Voir `data/lab/s60/verifications.json` (produit par `scripts/s60_verifs.py`) : {_resume_poids()} ; `data/lab/s60/loi9.json` (journal étiqueté).",
        "",
        "Le détail des limites est publié une seule fois dans la section LIMITES ci-dessous.",
        "",
        "## Zéro triche",
        "",
        "- Jeux scellés **avant** toute exécution : le sceau est daté avant la première preuve d'appel (voir `verifications.json`).",
        "- Même jeu, même métrique, même machine, mêmes conditions pour l'enseignant et l'organe ; aucun appel réseau (HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, 100 % local).",
        "- Poids de l'enseignant et des organes hashés sha256 contre leur manifeste du catalogue avant évaluation ; tout écart refuse la mesure.",
        "- Aucune retouche des jeux après mesure ; aucune fusion de poids (`fusion_poids: false`, cœur S40 inchangé, hash attendu `" + CORE_HASH[:16] + "…`).",
        "- Aucune installation (`pip install`), aucun CDN, aucun entraînement, aucune refonte de distillation.",
        "- Les échecs et non-mesurables sont publiés avec leur cause ; les références frères (sam2.1-large, dinov2-base) sont explicitement marquées « non enseignant ».",
        "- Les degrés de liberté méthodologiques sont dans LIMITES : choix de l'enseignant texte (hermes-4-14b vs qwen3-30b-a3b), 8 questions, 1 clip audio décliné, définition « organe seul = meilleur organe » avec détail par organe.",
        "",
        "## Fichiers produits",
        "",
        "- `data/lab/s60/scellement.json`, `texte.json`, `audio.json`, `profondeur.json`, `segmentation.json`, `embedding.json`, `appariement.json`",
        "- `data/lab/s60/verification_poids.json`, `resultats.json`, `chaine.json`, `preuves/*.json`, `erratum.json`",
        "- `data/lab/s60/egalite.md`, `egalite.json`, `rapport.md`, `loi9.jsonl`, `loi9.json`, `identite.json`, `verifications.json`",
        "- `scripts/s60_worker.py`, `scripts/s60_egalite.py`, `scripts/s60_status.py`, `scripts/s60_loi9.py`, `scripts/s60_identite.py`, `scripts/s60_verifs.py`, `scripts/s60_erratum.py`",
        "- `scripts/s40_server.py` : route `/egalite` + lien depuis l'accueil ; `scripts/s56_status.py` inchangé ; `data/lab/s56/gate/gate.json` inchangé.",
        "",
        "## LIMITES",
        "",
        _table_limites(egal, res),
        "",
        "## Phrase de clôture",
        "",
        egal["phrase_finale"],
        "",
    ]
    return "\n".join(lignes)


def generer_rapport() -> int:
    seal, res, ch = charger_tout()
    if not ERRATUM.exists():
        raise SystemExit("erratum.json absent : lancer d'abord scripts/s60_erratum.py")
    # le sceau doit preceder la premiere preuve
    preuve_dates = []
    for p in PREUVES.glob("*.json"):
        d = load_json(p, {})
        if d.get("horodatage"):
            preuve_dates.append(d["horodatage"])
    if preuve_dates and min(preuve_dates) < seal.get("scelle_le", ""):
        raise SystemExit("zero triche : une preuve est anterieure au sceau")
    egal = construire_egalite(seal, res, ch)
    fiches = _fiches(egal, res, ch)
    egal["fiches_chantier"] = fiches
    egal["n_fiches_chantier"] = len(fiches)
    write_json(EGALITE_JSON, egal)
    EGALITE_MD.write_text(generer_egalite_md(egal, res, ch, fiches), encoding="utf-8")
    RAPPORT_MD.write_text(generer_rapport_md(egal, res, ch, fiches, seal), encoding="utf-8")
    print("egalite.md et rapport.md ecrits ;", egal["phrase_finale"])
    print("fiches chantier :", len(fiches))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sceller", action="store_true")
    parser.add_argument("--verifier-poids", action="store_true", dest="verifier_poids")
    parser.add_argument("--evaluer", action="store_true")
    parser.add_argument("--domaine", default="all")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--chaine", action="store_true")
    parser.add_argument("--rapport", action="store_true")
    args = parser.parse_args()
    if args.sceller:
        return sceller()
    if args.verifier_poids:
        verifier_poids(force=True)
        return 0
    if args.evaluer:
        return evaluer(args.domaine, args.force)
    if args.chaine:
        return chaine()
    if args.rapport:
        return generer_rapport()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
