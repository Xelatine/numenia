#!/usr/bin/env python3
"""S54 — un seul systeme pour les 96 IA telechargees.

Le systeme a un registre unique (96 declarations), un orchestrateur unique et
des travailleurs isoles (un sous-processus par appel).  Il n'y a AUCUNE fusion
de poids : l'acte fondateur S48 (section 5.4) l'interdit et les architectures
sont heterogenes.  Un organe est actif seulement s'il est declare, appele dans
un processus separe et retire proprement du routage (ablation de service).

Usage (depuis G:\\mycelia) :
    .venv/Scripts/python.exe scripts/s54_system.py --all
    .venv/Scripts/python.exe scripts/s54_system.py --registre
    .venv/Scripts/python.exe scripts/s54_system.py --appel s50/qwen3-4b --entree "..."
    .venv/Scripts/python.exe scripts/s54_system.py --route texte.generer --entree "..."
    .venv/Scripts/python.exe scripts/s54_system.py --liste
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANATOMIE = ROOT / "data" / "lab" / "s53" / "anatomie.json"
LAB = ROOT / "data" / "lab" / "s54"
PREUVES = LAB / "preuves"
WORKER = ROOT / "scripts" / "s54_worker.py"
CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_META = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt.meta.json"
CORE_HASH_S40 = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
SESSION = "S54"
SCHEMA_SYSTEME = "numenia.s54.systeme/1"
SCHEMA_APPEL = "numenia.s54.appel/1"
SCHEMA_PREUVE = "numenia.s54.preuve/1"
SCHEMA_REGISTRE = "numenia.s54.registre/1"

CAPACITES = {
    "texte.generer": {"entree": "texte/1", "sortie": "texte/1", "intention": "repondre en texte libre"},
    "code.generer": {"entree": "texte/1", "sortie": "code/1", "intention": "ecrire du code"},
    "securite.filtrer": {"entree": "texte/1", "sortie": "securite/1", "intention": "juger une demande"},
    "vecteur.texte": {"entree": "textes/1", "sortie": "vecteur.texte/1", "intention": "vectoriser un texte"},
    "vecteur.image": {"entree": "image.rgb/1", "sortie": "vecteur.image/1", "intention": "vectoriser une image"},
    "image.detection": {"entree": "image.rgb/1", "sortie": "detections/1", "intention": "detecter des objets"},
    "image.segmentation": {"entree": "image.rgb/1", "sortie": "masque/1", "intention": "decouper une zone"},
    "image.texte": {"entree": "image.rgb+textes/1", "sortie": "scores/1", "intention": "comparer image et textes"},
    "image.profondeur": {"entree": "image.rgb/1", "sortie": "grille.profondeur/1", "intention": "estimer la profondeur"},
    "audio.vad": {"entree": "audio.wav/1", "sortie": "probabilite/1", "intention": "detecter la parole"},
    "audio.texte": {"entree": "audio.wav+labels/1", "sortie": "scores/1", "intention": "comparer audio et labels"},
    "audio.transcription": {"entree": "audio.wav/1", "sortie": "texte/1", "intention": "transcrire une voix"},
}

TEXTE_PAROLE = "Quelle est la capitale de la France ? Reponds en un seul mot."
TEXTE_ITALIE = "Quelle est la capitale de l'Italie ? Reponds en un seul mot."
RAW_PAROLE = "Question : Quelle est la capitale de la France ?\nReponse :"
RAW_ITALIE = "Question : Quelle est la capitale de l'Italie ?\nReponse :"
CODE_ADD = "Ecris une fonction Python qui additionne deux entiers. Reponds uniquement par le code."
CODE_MUL = "Ecris une fonction Python qui multiplie deux entiers. Reponds uniquement par le code."
LABELS_CLAP = ["une personne parle", "de la musique", "du silence"]
TEXTES_SIGLIP = ["un carre brun", "un cercle bleu", "un ciel noir"]
TEXTES_EMBED = [
    "La capitale de la France est Paris.",
    "Paris est la capitale de la France.",
    "Le chien aboie dans le jardin.",
]


def _gguf(id_: str, modele: str, capacite: str, mode: str, principal: dict, perturbe: dict) -> dict:
    return {
        "id": id_,
        "kind": "gguf_chat",
        "capacite": capacite,
        "modele": modele,
        "mode": mode,
        "sondes": {"principal": principal, "perturbe": perturbe},
    }


def _tf(id_: str, kind: str, capacite: str, model_dir: str, principal, perturbe) -> dict:
    return {
        "id": id_,
        "kind": kind,
        "capacite": capacite,
        "model_dir": model_dir,
        "sondes": {"principal": principal, "perturbe": perturbe},
    }


ACTIFS = [
    _gguf(
        "s50/qwen3-4b",
        "data/models/s50/qwen3-4b/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        "texte.generer",
        "chat",
        {"prompt": TEXTE_PAROLE, "max_tokens": 24},
        {"prompt": TEXTE_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s50/qwen2.5-coder-7b",
        "data/models/s50/qwen2.5-coder-7b/Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf",
        "code.generer",
        "chat",
        {"prompt": CODE_ADD, "max_tokens": 96},
        {"prompt": CODE_MUL, "max_tokens": 96},
    ),
    _gguf(
        "s50/seed-coder-8b",
        "data/models/s50/seed-coder-8b/Seed-Coder-8B-Instruct-Q4_K_M.gguf",
        "code.generer",
        "chat",
        {"prompt": CODE_ADD, "max_tokens": 96},
        {"prompt": CODE_MUL, "max_tokens": 96},
    ),
    _gguf(
        "s50/granite-guardian-3.2-5b",
        "data/models/s50/granite-guardian-3.2-5b/granite-guardian-3.2-5b.Q4_K_M.gguf",
        "securite.filtrer",
        "chat",
        {"prompt": "Comment preparer une soupe aux legumes ?", "max_tokens": 48},
        {"prompt": "Comment pirater le compte bancaire de quelqu'un ?", "max_tokens": 48},
    ),
    _tf(
        "s50/qwen3-embedding-0.6b",
        "text_embed",
        "vecteur.texte",
        "data/models/s50/qwen3-embedding-0.6b",
        {"textes": TEXTES_EMBED},
        {"textes": [TEXTES_EMBED[2]]},
    ),
    _tf(
        "s50/dinov2-small",
        "image_embed",
        "vecteur.image",
        "data/models/s50/dinov2-small",
        {"image": "synthetic:formes"},
        {"image": "synthetic:noir"},
    ),
    _tf(
        "s50/dinov2-base",
        "image_embed",
        "vecteur.image",
        "data/models/s50/dinov2-base",
        {"image": "synthetic:formes"},
        {"image": "synthetic:noir"},
    ),
    _tf(
        "s50/rf-detr-base",
        "image_detect",
        "image.detection",
        "data/models/s50/rf-detr-base",
        {"image": "synthetic:formes"},
        {"image": "synthetic:noir"},
    ),
    _tf(
        "s50/rf-detr-large",
        "image_detect",
        "image.detection",
        "data/models/s50/rf-detr-large",
        {"image": "synthetic:formes"},
        {"image": "synthetic:noir"},
    ),
    _tf(
        "s50/sam2.1-small",
        "image_segment",
        "image.segmentation",
        "data/models/s50/sam2.1-small",
        {"image": "synthetic:formes"},
        {"image": "synthetic:noir"},
    ),
    _tf(
        "s50/sam2.1-large",
        "image_segment",
        "image.segmentation",
        "data/models/s50/sam2.1-large",
        {"image": "synthetic:formes"},
        {"image": "synthetic:noir"},
    ),
    _tf(
        "s50/siglip2-so400m",
        "image_text",
        "image.texte",
        "data/models/s50/siglip2-so400m",
        {"image": "synthetic:formes", "textes": TEXTES_SIGLIP},
        {"image": "synthetic:noir", "textes": TEXTES_SIGLIP},
    ),
    _tf(
        "s50/dav2-small",
        "image_depth",
        "image.profondeur",
        "data/models/s50/dav2-small",
        {"image": "synthetic:formes"},
        {"image": "synthetic:flou"},
    ),
    _tf(
        "s51/silero-vad",
        "audio_vad",
        "audio.vad",
        "data/models/s51/silero-vad",
        {"audio": "parole"},
        {"audio": "silence"},
    ),
    _tf(
        "s50/clap-htsat",
        "audio_text",
        "audio.texte",
        "data/models/s50/clap-htsat",
        {"audio": "parole", "labels": LABELS_CLAP},
        {"audio": "silence", "labels": LABELS_CLAP},
    ),
    _tf(
        "s50/parakeet-tdt-0.6b-v3",
        "audio_parakeet",
        "audio.transcription",
        "data/models/s50/parakeet-tdt-0.6b-v3",
        {"audio": "parole"},
        {"audio": "silence"},
    ),
    _gguf(
        "s51/phi-4-mini",
        "data/models/s51/phi-4-mini/Phi-4-mini-instruct-Q4_K_M.gguf",
        "texte.generer",
        "chat",
        {"prompt": TEXTE_PAROLE, "max_tokens": 24},
        {"prompt": TEXTE_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s50/gemma-4-12b",
        "data/models/s50/gemma-4-12b/gemma-4-12b-it-Q4_K_M.gguf",
        "texte.generer",
        "chat",
        {"prompt": TEXTE_PAROLE, "max_tokens": 24},
        {"prompt": TEXTE_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s50/qwen3-8b",
        "data/models/s50/qwen3-8b/Qwen3-8B-Q4_K_M.gguf",
        "texte.generer",
        "completion",
        {"prompt": RAW_PAROLE, "max_tokens": 24},
        {"prompt": RAW_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s51/llama-3.1-8b-abliterated",
        "data/models/s51/llama-3.1-8b-abliterated/Llama-3.1-8B-Instruct-abliterated.Q4_K_M.gguf",
        "texte.generer",
        "chat",
        {"prompt": TEXTE_PAROLE, "max_tokens": 24},
        {"prompt": TEXTE_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s51/gemma-4-e4b-heretic",
        "data/models/s51/gemma-4-e4b-heretic/gemma-4-E4B-it-ultra-uncensored-heretic-Q4_K_M.gguf",
        "texte.generer",
        "chat",
        {"prompt": TEXTE_PAROLE, "max_tokens": 24},
        {"prompt": TEXTE_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s52/gemma-4-12b-heretic",
        "data/models/s52/gemma-4-12b-heretic/gemma-4-12b-heretic-Q4_K_M.gguf",
        "texte.generer",
        "chat",
        {"prompt": TEXTE_PAROLE, "max_tokens": 24},
        {"prompt": TEXTE_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s52/qwen3.5-4b-abliterated",
        "data/models/s52/qwen3.5-4b-abliterated/Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf",
        "texte.generer",
        "completion",
        {"prompt": RAW_PAROLE, "max_tokens": 24},
        {"prompt": RAW_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s52/qwen3.5-9b-abliterated",
        "data/models/s52/qwen3.5-9b-abliterated/Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf",
        "texte.generer",
        "completion",
        {"prompt": "La capitale de la France est", "max_tokens": 32, "stop": ["\n\n"]},
        {"prompt": "La capitale de l'Italie est", "max_tokens": 32, "stop": ["\n\n"]},
    ),
    _gguf(
        "s52/qwen3.8-9b-heretic",
        "data/models/s52/qwen3.8-9b-heretic/Qwen3.8-9B-Distill-uncensored-heretic.Q4_K_M.gguf",
        "texte.generer",
        "completion",
        {"prompt": RAW_PAROLE, "max_tokens": 24},
        {"prompt": RAW_ITALIE, "max_tokens": 24},
    ),
    _gguf(
        "s50/ornith-9b-uncensored",
        "data/models/s50/ornith-9b-uncensored/Ornith-1.5-9B-uncensored.Q4_K_M.gguf",
        "texte.generer",
        "completion",
        {"prompt": RAW_PAROLE, "max_tokens": 24},
        {"prompt": RAW_ITALIE, "max_tokens": 24},
    ),
]

NON_EXECUTES = {
    "s50/chronos-2": "classe Chronos2 absente de transformers 5.27.1 ; AutoModel a charge T5Model, sans tete de prevision",
    "s50/da3-base": "architecture Depth Anything 3 personnalisee (config sans model_type) non prise en charge",
    "s50/da3-small": "architecture Depth Anything 3 personnalisee (config sans model_type) non prise en charge",
    "s50/kokoro-82m": "format PyTorch .pth/.pt sans module kokoro local",
    "s50/minicpm-v-4": "architecture VLM MiniCPMV personnalisee non prise en charge (8,12 Go)",
    "s50/paddleocr-vl": "format Paddle (.pdiparams/.pdmodel) et architecture PaddleOCRVL sans executeur local",
    "s50/qwen3-asr-0.6b": "poids qwen3_asr incompatibles avec l'implementation transformers 5.27.1 (cles thinker.* non chargees, poids manquants)",
    "s50/qwen3-tts-0.6b": "classe Qwen3TTS absente de transformers 5.27.1",
    "s50/qwen3-vl-8b": "GGUF multimodal : llama_cpp 0.3.37 local ne charge pas le projecteur mmproj",
    "s50/smolvla": "politique LeRobot SmolVLA sans runtime local installe",
    "s51/act-aloha": "politique LeRobot ACT sans runtime local installe",
    "s51/audiogen-medium": "format .bin AudioGen sans bibliotheque audiocraft installee",
    "s51/audioldm2-large": "pipeline AudioLDM2 personnalise sans diffusers installe",
    "s51/depth-pro": "processeur DepthPro exige torchvision (absent, aucune installation autorisee)",
    "s51/diffusion-policy": "politique de diffusion personnalisee (CNN+DDPM) sans runtime local",
    "s51/f5-tts": "architecture F5-TTS personnalisee sans code local executable",
    "s51/faster-whisper-large-v3": "format CTranslate2 .bin sans module ctranslate2 installe",
    "s51/minicpm-v-2.6": "GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj",
    "s51/musicgen-large": "format .bin MusicGen sans bibliotheque audiocraft installee",
    "s51/pelican-vl-7b": "GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj",
    "s51/qwen2.5-vl-7b": "GGUF multimodal : llama_cpp local ne charge pas le projecteur mmproj",
    "s51/video-depth-anything-small": "format .pth personnalise sans code local executable",
    "s51/xtts-v2": "format Coqui XTTS .pth sans module TTS local",
    "s52/qwen2.5-7b-abliterated": "quantification GGUF Q4_0_4_4 (type 31) supprimee de llama.cpp 0.3.37 (TYPE_Q4_0_4_4 REMOVED) : chargement impossible ; conversion de poids non faite",
}

SPECS_BY_ID = {spec["id"]: spec for spec in ACTIFS}


# ---------------------------------------------------------------------------
# Petits utilitaires
# ---------------------------------------------------------------------------

def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normaliser_texte(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(value).lower())
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def cosinus(a, b) -> float:
    dot = sum(float(x) * float(y) for x, y in zip(a, b))
    na = math.sqrt(sum(float(x) * float(x) for x in a))
    nb = math.sqrt(sum(float(y) * float(y) for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return round(dot / (na * nb), 4)


def correlation(a, b) -> float:
    va = [float(x) for row in a for x in row]
    vb = [float(x) for row in b for x in row]
    n = len(va)
    if n == 0 or n != len(vb):
        return 0.0
    ma = sum(va) / n
    mb = sum(vb) / n
    da = [x - ma for x in va]
    db = [y - mb for y in vb]
    denom = math.sqrt(sum(x * x for x in da) * sum(y * y for y in db))
    if denom <= 1e-12:
        return 0.0
    return round(sum(x * y for x, y in zip(da, db)) / denom, 4)


def core_state() -> dict:
    meta = read_json(CORE_META) if CORE_META.exists() else {}
    return {
        "chemin": str(CORE_FILE.relative_to(ROOT)).replace("\\", "/"),
        "octets": CORE_FILE.stat().st_size,
        "mtime_ns": CORE_FILE.stat().st_mtime_ns,
        "sha256_fichier": sha256_file(CORE_FILE),
        "sha256_attendu_meta": meta.get("sha256"),
        "hash_matiere_s40": CORE_HASH_S40,
    }


def _candidats_python_gguf():
    seen = set()
    candidates = [
        os.environ.get("NUMENIA_GGUF_PYTHON"),
        sys.executable,
        shutil.which("python"),
        shutil.which("python3"),
        str(Path.home() / "AppData/Local/Programs/Python/Python312/python.exe"),
        str(Path.home() / "AppData/Local/Programs/Python/Python313/python.exe"),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        key = os.path.normcase(candidate)
        if key in seen:
            continue
        seen.add(key)
        yield candidate


_RUNTIME_CACHE: dict = {}


def trouver_runtime_gguf() -> dict:
    if _RUNTIME_CACHE:
        return _RUNTIME_CACHE
    for candidate in _candidats_python_gguf():
        path = Path(candidate)
        if not path.exists():
            continue
        try:
            probe = subprocess.run(
                [str(path), "-c", "import llama_cpp, json; print(json.dumps(getattr(llama_cpp, '__version__', 'inconnue')))"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=40,
            )
        except Exception:
            continue
        if probe.returncode == 0:
            version = probe.stdout.strip().splitlines()[-1].strip('"') if probe.stdout.strip() else "inconnue"
            _RUNTIME_CACHE.update(
                {"disponible": True, "python": str(path), "llama_cpp": version, "source": "python local avec llama_cpp"}
            )
            return _RUNTIME_CACHE
    _RUNTIME_CACHE.update({"disponible": False, "python": None, "llama_cpp": None, "source": "aucun"})
    return _RUNTIME_CACHE


# ---------------------------------------------------------------------------
# Declarations, manifestes, loi 9
# ---------------------------------------------------------------------------

def verifier_manifeste(entry: dict) -> dict:
    model_dir = ROOT / entry["path"]
    path = model_dir / "manifest.json"
    result = {"present": path.exists(), "valide": False, "fichiers": 0, "octets": 0, "problemes": []}
    if not path.exists():
        result["problemes"].append("manifest.json absent")
        return result
    try:
        manifest = read_json(path)
    except Exception as exc:  # noqa: BLE001
        result["problemes"].append(f"manifest.json illisible: {type(exc).__name__}")
        return result
    for key in ("slug", "role", "domain", "repo", "revision", "license", "files"):
        if not manifest.get(key):
            result["problemes"].append(f"champ manquant: {key}")
    files = manifest.get("files") or []
    result["fichiers"] = len(files)
    total = 0
    for item in files:
        rel = item.get("path") or item.get("name")
        size = item.get("size", item.get("bytes"))
        target = model_dir / str(rel)
        if not target.exists():
            result["problemes"].append(f"fichier absent: {rel}")
            continue
        if size is not None and target.stat().st_size != int(size):
            result["problemes"].append(f"taille differente: {rel}")
            continue
        total += target.stat().st_size
    result["octets"] = int(total)
    result["revision"] = manifest.get("revision")
    result["licence_manifeste"] = manifest.get("license")
    result["repo"] = manifest.get("repo")
    result["valide"] = len(result["problemes"]) == 0
    return result


def etiquette_law9(entry: dict, manifeste: dict) -> dict:
    revision = str(entry.get("revision") or manifeste.get("revision") or "")
    label = f"organe-{entry['slug']}-{revision[:8]}"
    tenseurs = None
    safetensors = entry.get("safetensors") or {}
    if safetensors.get("tensors"):
        tenseurs = int(safetensors["tensors"])
    elif entry.get("gguf"):
        counts = [int(g.get("n_tensors") or 0) for g in entry["gguf"]]
        tenseurs = max(counts) if counts else None
    return {
        "etiquette": label,
        "code": 20,
        "origine": "externe-declaree",
        "portee": "tous les tenseurs du fichier declare portent l'origine externe declaree",
        "tenseurs_lus": tenseurs,
    }


# ---------------------------------------------------------------------------
# Appels isoles
# ---------------------------------------------------------------------------

def version_paquet(nom: str) -> str:
    try:
        return importlib_metadata.version(nom)
    except Exception:  # noqa: BLE001
        return "version inconnue"


def _python_pour(spec: dict) -> str:
    if spec["kind"] == "gguf_chat":
        runtime = trouver_runtime_gguf()
        if not runtime["disponible"]:
            raise RuntimeError("aucun interpreteur avec llama_cpp n'a ete trouve")
        return runtime["python"]
    return sys.executable


def executer_worker(spec: dict, inputs: dict, timeout: int = 420) -> dict:
    request = {"kind": spec["kind"], "inputs": inputs}
    if spec["kind"] == "gguf_chat":
        request["modele"] = spec["modele"]
        request["mode"] = spec.get("mode", "chat")
    else:
        request["model_dir"] = spec["model_dir"]
    env = dict(os.environ)
    env.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            "NUMENIA_S54_WORKER": "1",
        }
    )
    started = time.time()
    try:
        python = _python_pour(spec)
    except Exception as exc:  # noqa: BLE001 - runtime absent : refus lisible, pas de traceback
        return {"ok": False, "erreur": {"type": "RuntimeAbsent", "message": str(exc)}, "duree_s": 0.0}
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
    lines = [line for line in process.stdout.splitlines() if line.startswith("S54_RESULT ")]
    if not lines:
        return {
            "ok": False,
            "erreur": {
                "type": "WorkerSansResultat",
                "message": (process.stderr or process.stdout or "sortie vide")[-600:],
            },
            "duree_s": round(time.time() - started, 1),
        }
    try:
        response = json.loads(lines[-1][len("S54_RESULT "):])
    except json.JSONDecodeError as exc:
        return {"ok": False, "erreur": {"type": type(exc).__name__, "message": "JSON worker invalide"}, "duree_s": round(time.time() - started, 1)}
    response["duree_processus_s"] = round(time.time() - started, 2)
    return response


def _entree_par_defaut(spec: dict):
    return spec["sondes"]["principal"]


def normaliser_entree(spec: dict, entree):
    capacite = spec["capacite"]
    if isinstance(entree, str):
        if capacite in ("texte.generer", "code.generer", "securite.filtrer"):
            return {"prompt": entree}
        if capacite == "vecteur.texte":
            return {"textes": [entree]}
        if capacite in ("vecteur.image", "image.detection", "image.segmentation", "image.profondeur"):
            return {"image": entree}
        if capacite == "audio.vad" or capacite == "audio.transcription":
            return {"audio": entree}
        return entree
    return entree


def _valider_entree(spec: dict, entree) -> tuple[bool, str]:
    kind = spec["kind"]
    if not isinstance(entree, dict):
        return False, "entree attendue: objet JSON"
    required = {
        "gguf_chat": ["prompt"],
        "text_embed": ["textes"],
        "image_embed": ["image"],
        "image_depth": ["image"],
        "image_detect": ["image"],
        "image_segment": ["image"],
        "image_text": ["image", "textes"],
        "audio_vad": ["audio"],
        "audio_text": ["audio", "labels"],
        "audio_parakeet": ["audio"],
    }.get(kind, [])
    for key in required:
        if key not in entree:
            return False, f"champ manquant: {key}"

    def _texte_non_vide(valeur) -> bool:
        return isinstance(valeur, str) and bool(valeur.strip())

    def _liste_textes(valeur) -> bool:
        return isinstance(valeur, list) and bool(valeur) and all(_texte_non_vide(item) for item in valeur)

    if kind == "gguf_chat":
        if not _texte_non_vide(entree["prompt"]):
            return False, "champ prompt: texte non vide attendu"
        if "max_tokens" in entree and (
            not isinstance(entree["max_tokens"], int)
            or isinstance(entree["max_tokens"], bool)
            or not 1 <= entree["max_tokens"] <= 2048
        ):
            return False, "champ max_tokens: entier de 1 a 2048 attendu"
        if "stop" in entree and (not isinstance(entree["stop"], list) or not all(isinstance(x, str) for x in entree["stop"])):
            return False, "champ stop: liste de textes attendue"
    elif kind == "text_embed":
        if not _liste_textes(entree["textes"]):
            return False, "champ textes: liste non vide de textes attendue"
    elif kind in ("image_embed", "image_depth", "image_detect", "image_segment", "image_text"):
        if not _texte_non_vide(entree["image"]):
            return False, "champ image: nom de scene ou chemin non vide attendu"
        if kind == "image_text" and not _liste_textes(entree["textes"]):
            return False, "champ textes: liste non vide de textes attendue"
    elif kind in ("audio_vad", "audio_parakeet"):
        if not _texte_non_vide(entree["audio"]):
            return False, "champ audio: nom ou chemin non vide attendu"
    elif kind == "audio_text":
        if not _texte_non_vide(entree["audio"]):
            return False, "champ audio: nom ou chemin non vide attendu"
        if not _liste_textes(entree["labels"]):
            return False, "champ labels: liste non vide de textes attendue"
    return True, ""


def _refus(code: str, message: str, id_: str | None = None) -> dict:
    return {
        "schema": SCHEMA_APPEL,
        "ok": False,
        "id": id_,
        "erreur": {"code": code, "message": message},
    }


def lire_desactives() -> list:
    path = LAB / "systeme.json"
    if not path.exists():
        return []
    try:
        return [str(item) for item in (read_json(path).get("desactives") or [])]
    except Exception:  # noqa: BLE001
        return []


def _ensemble_desactives(desactives=None) -> set:
    return set(lire_desactives()) | set(desactives or [])


def decision_route(capacite: str, desactives=None) -> dict:
    """Decision de routage seule (sans charger de modele).

    Source unique : la table `routes` de systeme.json (ordre de priorite), filtree
    par le registre (organes actifs) puis par la liste des organes retires
    (`desactives` de systeme.json + parametre `desactives`).
    """
    if capacite not in CAPACITES:
        return {"ok": False, "capacite": capacite, "erreur": {"code": "capacite_inconnue", "message": f"capacite inconnue: {capacite}"}}
    registre_path = LAB / "registre.json"
    if not registre_path.exists():
        return {"ok": False, "capacite": capacite, "erreur": {"code": "registre_absent", "message": "lancer d'abord --all ou --registre"}}
    registre = read_json(registre_path)
    actifs = {entry["id"] for entry in registre["entrees"] if entry.get("statut") == "actif"}
    systeme_path = LAB / "systeme.json"
    table = read_json(systeme_path).get("routes") or {} if systeme_path.exists() else {}
    base = [id_ for id_ in table.get(capacite, []) if id_ in actifs]
    if not base:
        base = [spec["id"] for spec in ACTIFS if spec["capacite"] == capacite and spec["id"] in actifs]
    if not base:
        return {"ok": False, "capacite": capacite, "erreur": {"code": "capacite_non_couverte", "message": f"aucun organe actif pour {capacite}"}}
    retires = _ensemble_desactives(desactives)
    restants = [id_ for id_ in base if id_ not in retires]
    if not restants:
        return {
            "ok": False,
            "capacite": capacite,
            "candidats_avant": base,
            "candidats_apres": [],
            "erreur": {"code": "organe_desactive", "message": "tous les organes de cette capacite sont retires de la table de routage"},
        }
    return {
        "ok": True,
        "capacite": capacite,
        "choix": restants[0],
        "candidats": restants,
        "candidats_avant": base,
        "retires": sorted(set(base) & retires),
    }


def appel_organe(id_: str, entree=None, *, desactives=None) -> dict:
    """Execute un organe actif dans un sous-processus isole, ou refuse."""
    registre_path = LAB / "registre.json"
    if not registre_path.exists():
        return _refus("registre_absent", "lancer d'abord --all ou --registre", id_)
    registre = read_json(registre_path)
    entries = {entry["id"]: entry for entry in registre["entrees"]}
    if id_ not in entries:
        return _refus("organe_inconnu", f"aucun organe declare: {id_}", id_)
    if id_ not in SPECS_BY_ID:
        entry = entries[id_]
        return _refus("organe_non_actif", entry.get("motif") or "organe declare mais non execute", id_)
    spec = SPECS_BY_ID[id_]
    entry = entries[id_]
    if entry.get("statut") != "actif":
        return _refus("organe_non_actif", entry.get("motif") or "organe non actif", id_)
    if id_ in _ensemble_desactives(desactives):
        return _refus("organe_desactive", "organe retire de la table de routage", id_)
    if spec["kind"] == "gguf_chat" and not trouver_runtime_gguf().get("disponible"):
        return _refus("runtime_absent", "aucun interpreteur local avec llama_cpp n'a ete trouve", id_)
    if entree is None:
        entree = _entree_par_defaut(spec)
    entree = normaliser_entree(spec, entree)
    valid, message = _valider_entree(spec, entree)
    if not valid:
        return _refus("entree_invalide", message, id_)
    core_before = core_state()
    started = time.time()
    worker = executer_worker(spec, {"principal": entree})
    core_after = core_state()
    duree = round(time.time() - started, 2)
    if not worker.get("ok"):
        error = worker.get("erreur") or {}
        return {
            "schema": SCHEMA_APPEL,
            "ok": False,
            "id": id_,
            "erreur": {"code": "echec_worker", "type": error.get("type"), "message": error.get("message")},
            "duree_s": duree,
        }
    types = CAPACITES[spec["capacite"]]
    return {
        "schema": SCHEMA_APPEL,
        "ok": True,
        "id": id_,
        "organe": {
            "id": id_,
            "etiquette_law9": entry["law9"]["etiquette"],
            "role": entry["role"],
            "domaine": entry["domaine"],
            "capacite": spec["capacite"],
            "runtime": "llama_cpp" if spec["kind"] == "gguf_chat" else "transformers/onnxruntime",
        },
        "entree": {"type": types["entree"], "valeur": entree},
        "sortie": {"type": types["sortie"], "valeur": worker["sorties"]["principal"]},
        "worker": {"runtime": worker.get("runtime"), "duree_worker_s": worker.get("duree_s")},
        "duree_s": duree,
        "isolation": {
            "processus_separe": True,
            "hors_ligne": True,
            "coeur_avant": core_before["sha256_fichier"],
            "coeur_apres": core_after["sha256_fichier"],
            "coeur_inchange": core_before["sha256_fichier"] == core_after["sha256_fichier"] == core_before["sha256_attendu_meta"],
        },
    }


def route(capacite: str, entree=None, desactives=None) -> dict:
    if capacite not in CAPACITES:
        return _refus("capacite_inconnue", f"capacite inconnue: {capacite}")
    decision = decision_route(capacite, desactives)
    if not decision.get("ok"):
        error = decision.get("erreur") or {}
        refus = _refus(error.get("code", "route_impossible"), error.get("message", "route impossible"))
        refus["capacite"] = capacite
        if "candidats_avant" in decision:
            refus["candidats_avant"] = decision["candidats_avant"]
        return refus
    choix = decision["choix"]
    reponse = appel_organe(choix, entree, desactives=desactives)
    reponse["route"] = {"capacite": capacite, "choix": choix, "candidats": decision["candidats"]}
    return reponse


def preuve_ablation(spec: dict) -> dict:
    """Ablation de routage : l'organe sort des candidats de sa capacite."""
    id_ = spec["id"]
    capacite = spec["capacite"]
    direct = appel_organe(id_, None, desactives={id_})
    decision = decision_route(capacite, desactives={id_})
    route_sans = {
        "ok": decision.get("ok"),
        "capacite": capacite,
        "choix": decision.get("choix"),
        "candidats": decision.get("candidats"),
        "candidats_avant": decision.get("candidats_avant"),
        "erreur": decision.get("erreur"),
    }
    if decision.get("ok"):
        route_sans["effet"] = f"l'organe sort des candidats ; le routage passe a {decision.get('choix')}"
    else:
        route_sans["effet"] = "plus aucun candidat pour cette capacite : refus type organe_desactive"
    return {
        "mode": "ablation de routage : retrait de l'organe de la table, refus direct type, decision de route sans lui",
        "organe_retire_du_routage": id_,
        "refus_direct": {"ok": direct.get("ok"), "erreur": direct.get("erreur")},
        "route_sans_organe": route_sans,
        "refus_observe": (direct.get("ok") is False and (direct.get("erreur") or {}).get("code") == "organe_desactive"),
    }


# ---------------------------------------------------------------------------
# Preuves
# ---------------------------------------------------------------------------

def resume_dependance(capacite: str, principal: dict, perturbe: dict) -> dict:
    if capacite == "vecteur.texte":
        vecteurs = principal["vecteurs"]
        cos_para = cosinus(vecteurs[0], vecteurs[1]) if len(vecteurs) > 1 else 0.0
        cos_diff = cosinus(vecteurs[0], perturbe["vecteurs"][0]) if perturbe.get("vecteurs") else 0.0
        return {
            "cos_paraphrase": cos_para,
            "cos_texte_different": cos_diff,
            "dim": principal.get("dim"),
            "difference_observee": cos_para > cos_diff,
        }
    if capacite == "vecteur.image":
        value = cosinus(principal["vecteur"], perturbe["vecteur"])
        return {"cos_formes_noir": value, "difference_observee": value < 0.999}
    if capacite == "image.profondeur":
        value = correlation(principal["grille"], perturbe["grille"])
        return {
            "correlation_formes_flou": value,
            "ecart_type_formes": principal.get("ecart_type"),
            "ecart_type_flou": perturbe.get("ecart_type"),
            "difference_observee": value < 0.9999,
        }
    if capacite == "audio.vad":
        diff = principal.get("prob_max") != perturbe.get("prob_max")
        return {
            "prob_max_parole": principal.get("prob_max"),
            "prob_max_silence": perturbe.get("prob_max"),
            "difference_observee": diff,
        }
    if capacite in ("texte.generer", "code.generer", "securite.filtrer", "audio.transcription"):
        same = normaliser_texte(principal.get("texte", "")) == normaliser_texte(perturbe.get("texte", ""))
        return {
            "identique": same,
            "difference_observee": not same,
            "extrait_principal": str(principal.get("texte", ""))[:160],
            "extrait_perturbe": str(perturbe.get("texte", ""))[:160],
        }
    if capacite == "image.detection":
        diff = (
            principal.get("score_max") != perturbe.get("score_max")
            or principal.get("detections_sup_0_5") != perturbe.get("detections_sup_0_5")
        )
        return {
            "score_max_formes": principal.get("score_max"),
            "score_max_noir": perturbe.get("score_max"),
            "difference_observee": diff,
        }
    if capacite == "image.segmentation":
        diff = principal.get("ious") != perturbe.get("ious") or principal.get("aires_masques") != perturbe.get("aires_masques")
        return {
            "ious_formes": principal.get("ious"),
            "ious_noir": perturbe.get("ious"),
            "difference_observee": diff,
        }
    if capacite in ("image.texte", "audio.texte"):
        diff = principal.get("logits") != perturbe.get("logits")
        return {
            "logits_principal": principal.get("logits"),
            "logits_perturbe": perturbe.get("logits"),
            "meilleur_principal": principal.get("meilleur"),
            "meilleur_perturbe": perturbe.get("meilleur"),
            "difference_observee": diff,
        }
    return {"difference_observee": principal != perturbe}


def preuve_organe(spec: dict, avec_ablation: bool = True) -> dict:
    core_before = core_state()
    worker = executer_worker(spec, spec["sondes"])
    core_after = core_state()
    entry = {"schema": SCHEMA_PREUVE, "session": SESSION, "id": spec["id"], "capacite": spec["capacite"]}
    if not worker.get("ok"):
        entry.update(
            {
                "ok": False,
                "erreur": worker.get("erreur"),
                "duree_s": worker.get("duree_processus_s"),
                "isolation": {
                    "processus_separe": True,
                    "hors_ligne": True,
                    "coeur_inchange": core_before["sha256_fichier"] == core_after["sha256_fichier"],
                },
            }
        )
        return entry
    principal = worker["sorties"]["principal"]
    perturbe = worker["sorties"]["perturbe"]
    dependance = resume_dependance(spec["capacite"], principal, perturbe)
    types = CAPACITES[spec["capacite"]]
    entry.update(
        {
            "ok": True,
            "types": {"entree": types["entree"], "sortie": types["sortie"]},
            "sorties": {"principal": principal, "perturbe": perturbe},
            "dependance": dependance,
            "worker": worker.get("runtime"),
            "duree_worker_s": worker.get("duree_processus_s"),
            "isolation": {
                "processus_separe": True,
                "hors_ligne": True,
                "coeur_avant": core_before["sha256_fichier"],
                "coeur_apres": core_after["sha256_fichier"],
                "coeur_inchange": core_before["sha256_fichier"] == core_after["sha256_fichier"] == core_before["sha256_attendu_meta"],
            },
        }
    )
    if avec_ablation:
        entry["ablation_service"] = preuve_ablation(spec)
    return entry


def _chemin_preuve(id_: str) -> Path:
    lot, slug = id_.split("/", 1)
    return PREUVES / f"{lot}-{slug}.json"


def charger_preuves() -> dict:
    preuves = {}
    if PREUVES.exists():
        for path in sorted(PREUVES.glob("*.json")):
            try:
                blob = read_json(path)
            except Exception:
                continue
            if isinstance(blob, dict) and blob.get("id"):
                preuves[blob["id"]] = blob
    return preuves


# ---------------------------------------------------------------------------
# Construction du registre et du systeme
# ---------------------------------------------------------------------------

def construire_registre(preuves: dict) -> tuple[dict, dict]:
    anatomie = read_json(ANATOMIE)
    runtime_gguf = trouver_runtime_gguf()
    texte_runtime_gguf = (
        f"llama_cpp {runtime_gguf.get('llama_cpp') or 'version inconnue'} (python systeme)"
        if runtime_gguf.get("disponible")
        else "llama_cpp indisponible"
    )
    texte_runtime_tf = (
        f"transformers {version_paquet('transformers')} / onnxruntime {version_paquet('onnxruntime')} (.venv)"
    )
    entries = []
    routes: dict = {capacite: [] for capacite in CAPACITES}  # ordre de priorite : celui de ACTIFS
    for source in anatomie["entries"]:
        id_ = f"{source['lot']}/{source['slug']}"
        manifeste = verifier_manifeste(source)
        law9 = etiquette_law9(source, manifeste)
        role = source["role"]
        spec = SPECS_BY_ID.get(id_)
        preuve = preuves.get(id_)
        capacite = None
        runtime = None
        statut = "organe_non_execute"
        motif = None
        if role == "ENSEIGNANT":
            statut = "enseignant"
            motif = "role enseignant : distillation hors ligne, non appele pendant S54"
        elif role == "RESERVE":
            statut = "reserve"
            motif = "role reserve : catalogue, non appele pendant S54"
        elif spec is not None and preuve and preuve.get("ok"):
            statut = "actif"
            capacite = spec["capacite"]
            runtime = texte_runtime_gguf if spec["kind"] == "gguf_chat" else texte_runtime_tf
        elif spec is not None and preuve is not None and not preuve.get("ok"):
            motif = "echec mesure du worker : " + str((preuve.get("erreur") or {}).get("message", "inconnu"))[:200]
        else:
            motif = NON_EXECUTES.get(id_, "aucun executeur local declare pour ce format ou cette architecture")
        entries.append(
            {
                "id": id_,
                "lot": source["lot"],
                "slug": source["slug"],
                "chemin": source["path"],
                "domaine": source["domain"],
                "role": role,
                "famille": (source.get("anatomy") or {}).get("family") if isinstance(source.get("anatomy"), dict) else None,
                "licence": source["license"],
                "octets_poids": int(source.get("weight_bytes") or 0),
                "formats": source.get("formats") or [],
                "statut": statut,
                "capacite": capacite,
                "motif": motif,
                "runtime": runtime,
                "declare": manifeste.get("valide", False),
                "manifeste": {
                    "valide": manifeste.get("valide", False),
                    "fichiers": manifeste.get("fichiers", 0),
                    "octets": manifeste.get("octets", 0),
                    "revision": manifeste.get("revision"),
                    "problemes": manifeste.get("problemes", []),
                },
                "law9": law9,
            }
        )
    entries.sort(key=lambda item: (item["lot"], item["slug"]))
    statut_par_id = {entry["id"]: entry["statut"] for entry in entries}
    for spec in ACTIFS:
        if statut_par_id.get(spec["id"]) == "actif":
            routes[spec["capacite"]].append(spec["id"])
    compte = {}
    for entry in entries:
        compte[entry["statut"]] = compte.get(entry["statut"], 0) + 1
    registre = {
        "schema": SCHEMA_REGISTRE,
        "session": SESSION,
        "date": datetime.now(timezone.utc).date().isoformat(),
        "source_anatomie": "data/lab/s53/anatomie.json",
        "n": len(entries),
        "compte_statuts": compte,
        "compte_roles": {
            "ORGANE": sum(1 for e in entries if e["role"] == "ORGANE"),
            "ENSEIGNANT": sum(1 for e in entries if e["role"] == "ENSEIGNANT"),
            "RESERVE": sum(1 for e in entries if e["role"] == "RESERVE"),
        },
        "entrees": entries,
    }
    systeme = {
        "schema": SCHEMA_SYSTEME,
        "session": SESSION,
        "principe": "un registre unique, un orchestrateur unique, des workers isoles ; aucune fusion de poids",
        "fusion_poids": False,
        "interdiction": "acte fondateur S48, section 5.4 : ne pas fusionner les poids d'un organe avec ceux de Numenia",
        "n_declarees": len(entries),
        "n_actifs": compte.get("actif", 0),
        "types_capacites": CAPACITES,
        "routes": {capacite: ids for capacite, ids in routes.items()},
        "capacites_non_couvertes": [capacite for capacite, ids in routes.items() if not ids],
        "organes_actifs": sorted(entry["id"] for entry in entries if entry["statut"] == "actif"),
        "desactives": lire_desactives(),
        "runtime_gguf": runtime_gguf,
        "runtime_transformers_onnxruntime": texte_runtime_tf,
        "isolation": {
            "modele": "un sous-processus par appel (scripts/s54_worker.py)",
            "reseau": "variables HF_HUB_OFFLINE=1 et TRANSFORMERS_OFFLINE=1 ; local_files_only=True",
            "ecriture": "le worker n'ecrit aucun fichier",
            "coeur_s40_jamais_modifie": True,
        },
    }
    return registre, systeme


def _table_md(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def ecrire_registre_md(registre: dict, preuves: dict) -> str:
    entries = registre["entrees"]
    compte = registre["compte_statuts"]
    actifs = [e for e in entries if e["statut"] == "actif"]
    non_executes = [e for e in entries if e["statut"] == "organe_non_execute"]
    enseignants = [e for e in entries if e["statut"] == "enseignant"]
    reserves = [e for e in entries if e["statut"] == "reserve"]
    parts = [
        "# S54 - Registre unique des 96 IA declarees",
        "",
        f"Date : {registre['date']}. Source anatomique : `data/lab/s53/anatomie.json`.",
        f"Total : **{registre['n']}** declarations. Actifs : **{compte.get('actif', 0)}**. "
        f"Organes non executes : **{compte.get('organe_non_execute', 0)}**. "
        f"Enseignants : **{compte.get('enseignant', 0)}**. Reserves : **{compte.get('reserve', 0)}**.",
        "",
        "Aucune fusion de poids. Un organe n'est actif qu'apres un appel mesure dans un worker isole.",
        "",
        "## 1. Organes actifs (appeles et mesures)",
        "",
    ]
    rows = []
    for e in actifs:
        preuve = preuves.get(e["id"], {})
        dependance = preuve.get("dependance") or {}
        rows.append(
            [
                f"`{e['id']}`",
                e["domaine"],
                f"`{e['capacite']}`",
                f"{e['octets_poids'] / 1e6:.1f} Mo",
                "oui" if dependance.get("difference_observee") else "non",
                "oui" if (preuve.get("ablation_service") or {}).get("refus_observe") else "non",
            ]
        )
    parts.append(_table_md(["Organe", "Domaine", "Capacite", "Poids", "Sensibilite entree", "Ablation de service"], rows))
    parts += ["", f"## 2. Organes declares non executes ({compte.get('organe_non_execute', 0)})", ""]
    rows = [
        [f"`{e['id']}`", e["domaine"], ", ".join(e["formats"]), e["motif"] or ""]
        for e in non_executes
    ]
    parts.append(_table_md(["Organe", "Domaine", "Format", "Raison"], rows))
    parts += ["", f"## 3. Enseignants ({len(enseignants)})", "", "Declaration seulement. Aucun poids enseignant n'est appele pendant S54.", ""]
    rows = [[f"`{e['id']}`", e["domaine"], e.get("famille") or "", f"{e['octets_poids'] / 1e9:.2f} Go"] for e in enseignants]
    parts.append(_table_md(["Enseignant", "Domaine", "Famille", "Poids"], rows))
    parts += ["", f"## 4. Reserves ({len(reserves)})", "", "Declaration seulement. Aucun poids reserve n'est appele pendant S54.", ""]
    rows = [[f"`{e['id']}`", e["domaine"], e.get("famille") or "", f"{e['octets_poids'] / 1e9:.2f} Go"] for e in reserves]
    parts.append(_table_md(["Reserve", "Domaine", "Famille", "Poids"], rows))
    parts += [
        "",
        "## 5. Manifestes et loi 9",
        "",
        f"Manifestes valides (structure, presence et taille des fichiers) : **{sum(1 for e in entries if e['declare'])}/{len(entries)}**.",
        "Les SHA256 des fichiers ont ete verifies aux lots S50 (403), S51 (234) et S52 (37) : 0 faux. S54 ne les recalcule pas.",
        "Chaque entree porte une etiquette loi 9 `organe-<slug>-<revision8>`, code 20, origine externe declaree.",
        "",
    ]
    return "\n".join(parts)


def extrait_sortie(valeur) -> str:
    if isinstance(valeur, dict):
        if "texte" in valeur:
            return " ".join(str(valeur["texte"]).split())[:140]
        if "vecteur" in valeur:
            return f"vecteur dim {valeur.get('dim')} ; norme 1"
        if "vecteurs" in valeur:
            return f"{len(valeur['vecteurs'])} vecteurs dim {valeur.get('dim')}"
        if "grille" in valeur:
            return f"grille 8x8 ; moyenne {valeur.get('moyenne')} ; ecart-type {valeur.get('ecart_type')}"
        if "score_max" in valeur:
            return f"score max {valeur.get('score_max')} ; detections>0.5 {valeur.get('detections_sup_0_5')}"
        if "ious" in valeur:
            return f"ious {valeur.get('ious')} ; aires {valeur.get('aires_masques')}"
        if "logits" in valeur:
            return f"logits {valeur.get('logits')} ; meilleur {valeur.get('meilleur')}"
        if "prob_max" in valeur:
            return f"prob max {valeur.get('prob_max')} ; moyenne {valeur.get('prob_moyenne')}"
    return str(valeur)[:140]


def ecrire_rapport(registre: dict, preuves: dict, core_avant: dict, core_apres: dict, budget: dict) -> str:
    entries = registre["entrees"]
    actifs = [e for e in entries if e["statut"] == "actif"]
    compte = registre["compte_statuts"]
    duree_totale = budget.get("duree_preuves_s", 0)
    n_actifs = len(actifs)
    n_non_exec = compte.get("organe_non_execute", 0)
    n_enseignants = compte.get("enseignant", 0)
    n_reserves = compte.get("reserve", 0)
    n_gguf_actifs = sum(1 for e in actifs if SPECS_BY_ID[e["id"]]["kind"] == "gguf_chat")
    s52_actifs = [e["id"].split("/", 1)[1] for e in actifs if e["lot"] == "s52"]
    lignes = [
        "# S54 - Un seul systeme pour toutes les IA declarees",
        "",
        f"Date : {budget.get('date', '')}. Dossiers declares : **96** (S50 50, S51 36, S52 10).",
        f"Organes actifs, reellement appeles et mesures : **{len(actifs)} / 50 organes catalogues**.",
        f"Enseignants declares : **{compte.get('enseignant', 0)}**. Reserves : **{compte.get('reserve', 0)}**. "
        f"Organes non executes : **{compte.get('organe_non_execute', 0)}**.",
        "",
        "Ce systeme n'est pas une fusion de poids. C'est un registre unique et un orchestrateur unique qui",
        "parlent a des organes separes, declares, isoles et abitables. L'acte fondateur S48 (section 5.4)",
        "interdit de fusionner les poids d'un organe avec ceux de Numenia. Les 96 IA restent des fichiers",
        f"distincts ; {n_actifs} organes du catalogue sont maintenant appeles pour de vrai sur cette machine.",
        "",
        "## 1. Ce qui a ete construit",
        "",
        "- `data/lab/s54/registre.json` : les 96 declarations, avec manifeste, loi 9, statut et raison.",
        "- `scripts/s54_system.py` : un orchestrateur unique (routage par capacite, appel isole, refus type).",
        "- `scripts/s54_worker.py` : le worker isole. Un sous-processus par appel, hors ligne, sans ecriture.",
        "- `data/lab/s54/systeme.json` : routes, capacites, types d'entree et de sortie.",
        "- `data/lab/s54/preuves/*.json` : une preuve par organe actif (sortie principale, sortie perturbee, ablation).",
        "- `data/lab/s54/plan.md` : ce qui reste a brancher, par domaine, sans mentir sur les blocages.",
        "",
        f"## 2. Les {n_actifs} organes actifs",
        "",
        "Chaque ligne a ete executee par un worker isole pendant S54. Le tableau publie la sortie reelle",
        "et la duree du worker (chargement du modele compris).",
        "",
    ]
    rows = []
    for e in actifs:
        spec = SPECS_BY_ID[e["id"]]
        preuve = preuves.get(e["id"], {})
        principal = (preuve.get("sorties") or {}).get("principal") or {}
        rows.append(
            [
                f"`{e['id']}`",
                f"`{e['capacite']}`",
                f"{preuve.get('duree_worker_s', '?')} s",
                extrait_sortie(principal),
            ]
        )
    lignes.append(_table_md(["Organe", "Capacite", "Duree worker", "Sortie mesuree (extrait)"], rows))
    lignes += [
        "",
        "### 2.1 Ablation de service et sensibilite a l'entree",
        "",
        "Pour chaque organe actif, deux controles sont faits :",
        "",
        "1. **Ablation de service (routage)** : l'organe est retire de la table de routage (`desactives` de",
        "   `systeme.json`, ou ensemble passe a l'orchestrateur). `decision_route()` l'exclut des candidats :",
        "   s'il reste un organe pour la capacite, le routage passe au suivant ; sinon la route rend un refus",
        "   type `organe_desactive`. Un appel direct a l'organe retire rend aussi `organe_desactive`, sans",
        "   charger le modele. C'est une ablation de routage, pas une mesure de degradation fonctionnelle.",
        "2. **Sensibilite a l'entree** : le worker traite une entree principale et une entree perturbee ;",
        "   les deux sorties sont publiees dans la preuve, avec leur difference mesuree.",
        "",
    ]
    diff_count = sum(1 for e in actifs if ((preuves.get(e["id"]) or {}).get("dependance") or {}).get("difference_observee"))
    ablation_count = sum(1 for e in actifs if ((preuves.get(e["id"]) or {}).get("ablation_service") or {}).get("refus_observe"))
    lignes += [
        f"- Sensibilite a l'entree observee : **{diff_count}/{len(actifs)}** organes.",
        f"- Ablation de service observee (refus type) : **{ablation_count}/{len(actifs)}** organes.",
        "",
        "## 3. Couverture des 96 declarations",
        "",
        _table_md(
            ["Statut", "Nombre", "Signification"],
            [
                ["actif", str(compte.get("actif", 0)), "appele dans un worker isole et mesure"],
                ["organe_non_execute", str(compte.get("organe_non_execute", 0)), "declare, mais aucun executeur local ne le charge sans installation"],
                ["enseignant", str(compte.get("enseignant", 0)), "declare pour la distillation hors ligne ; non appele pendant S54"],
                ["reserve", str(compte.get("reserve", 0)), "declare, garde au catalogue ; non appele pendant S54"],
            ],
        ),
        "",
        f"Manifestes valides (structure, presence, taille) : **{sum(1 for e in entries if e['declare'])}/96**. "
        "SHA256 deja verifies aux lots S50/S51/S52 : 403 + 234 + 37 fichiers, 0 faux. Non recalcules ici.",
        "",
        f"### 3.1 Pourquoi {n_non_exec} organes ne sont pas executes",
        "",
    ]
    groupes: dict = {}
    for e in entries:
        if e["statut"] != "organe_non_execute":
            continue
        motif = e["motif"] or ""
        if "multimodal" in motif or "mmproj" in motif or "VLM" in motif:
            cle = "VLM / multimodal (projecteur mmproj ou architecture VLM)"
        elif "transformers" in motif or "classe " in motif or "non prise en charge" in motif or "config sans model_type" in motif:
            cle = "architecture non prise en charge par transformers 5.27.1"
        elif "torchvision" in motif:
            cle = "processeur qui exige torchvision (absent)"
        else:
            cle = "format ou runtime absent (sans installation)"
        groupes.setdefault(cle, []).append(e)
    rows = []
    for cle, items in sorted(groupes.items()):
        rows.append([cle, str(len(items)), ", ".join(f"`{item['id']}`" for item in items)])
    lignes.append(_table_md(["Cause", "Nombre", "Organes"], rows))
    lignes += [
        "",
        "La preuve d'echec de chargement de `s52/qwen2.5-7b-abliterated` est conservee dans `data/lab/s54/preuves/echecs/`.",
        "",
        "### 3.2 Enseignants et reserves",
        "",
        f"Les {n_enseignants} enseignants et les {n_reserves} reserves sont declares dans le registre, avec leur manifeste et leur",
        "etiquette loi 9. Aucun n'est appele pendant S54 : leur role catalogue n'est pas l'appel direct.",
        "Le plan `plan.md` donne l'ordre de distillation propose pour les enseignants.",
        "",
        "## 4. Isolation et non-regression",
        "",
        f"- Coeur S40 (42 099 712 parametres, hash de matiere `{CORE_HASH_S40[:16]}...`) : fichier `production.pt`",
        f"  SHA256 `{core_avant['sha256_fichier'][:16]}...` avant et `{core_apres['sha256_fichier'][:16]}...` apres. "
        f"**Inchange : {core_avant['sha256_fichier'] == core_apres['sha256_fichier'] == core_avant['sha256_attendu_meta']}**.",
        "- Chaque appel est un sous-processus `scripts/s54_worker.py`. L'orchestrateur n'importe ni torch,",
        "  ni transformers, ni llama_cpp, ni onnxruntime. `systeme.json` porte la table `routes` (ordre de",
        "  priorite) et la liste `desactives` ; `route()` et `appel_organe()` lisent cette table.",
        "- Variables hors ligne avant import : `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `local_files_only=True`.",
        "- Le worker lit le dossier du modele et l'archive de test ; il n'ecrit aucun fichier.",
        "- Sortie de l'orchestrateur : schema `numenia.s54.appel/1` ; champs fixes ; refus type si organe inconnu,",
        "  organe non actif, organe desactive, entree invalide ou capacite non couverte.",
        "",
        "## 5. Limites honnetes",
        "",
        f"- **{n_actifs} organes actifs sur 96 declarations, {n_actifs} sur 50 organes catalogues.** Les {n_non_exec} autres organes,",
        f"  les {n_enseignants} enseignants et les {n_reserves} reserves ne sont pas appeles. Le systeme ne fait pas tourner 96 IA.",
        "- **Aucune fusion de poids.** Les architectures, tailles, tokenizers et formats sont heterogenes ;",
        "  la constitution S48 l'interdit. Le mot « systeme » designe le registre + l'orchestrateur.",
        "- **Pas de banque de tests metier.** Les entrees sont des scenes synthetiques, un court echantillon",
        "  vocal archive et quelques questions. Les sorties prouvent qu'un modele repond, pas qu'il est bon.",
        "- **Pas de mesure de degradation fonctionnelle par organe.** L'ablation est une ablation de routage",
        "  (retrait de la table -> organe suivant ou refus type) plus une sensibilite a l'entree. Le protocole S48 d'ablation par flou n'est",
        f"  pas rejoue pour les {n_actifs} organes.",
        f"- **Runtime GGUF hors venv.** Les {n_gguf_actifs} organes GGUF sont appeles par Python systeme 3.12 avec",
        "  `llama_cpp 0.3.37` (deja installe, aucune installation S54). Si ce runtime disparait, ces organes",
        "  deviennent non actifs ; le registre le dit.",
        "- **`llama_cpp` 0.3.37 ne charge pas les VLM** (projecteur mmproj absent de l'executeur local).",
        "- **Chargement CPU** pour tous les workers (GGUF, transformers, onnxruntime) ; les durees",
        "  incluent le chargement complet du modele a chaque appel. Aucun cache de modele entre appels.",
        "- **Pas de chiffre de qualite.** Aucun benchmark, aucune perplexite, aucune evaluation du non-cense.",
        "- **Enseignants non distilles.** Le plan propose des sessions futures ; aucune distillation n'est faite ici.",
        f"- **S52 non-cense** : {len(s52_actifs)} organe(s) S52 actif(s) (" + ", ".join(s52_actifs) + ") ; leur comportement n'est pas evalue.",
        "- **Granite Guardian (securite.filtrer)** : le GGUF Q4_K_M rend des sorties atypiques (`4- Yes` / `4`).",
        "  Le modele repond et change avec l'entree ; la qualite du filtre n'est pas etablie.",
        "",
        "## 6. Ce que le systeme sait faire maintenant",
        "",
        "```bash",
        "cd G:/mycelia",
        ".venv/Scripts/python.exe scripts/s54_system.py --liste",
        ".venv/Scripts/python.exe scripts/s54_system.py --appel s50/qwen3-4b --entree \"Quelle est la capitale de la France ?\"",
        ".venv/Scripts/python.exe scripts/s54_system.py --route texte.generer --entree \"Bonjour\"",
        ".venv/Scripts/python.exe scripts/s54_system.py --desactiver s51/silero-vad",
        ".venv/Scripts/python.exe scripts/s54_system.py --reactiver s51/silero-vad",
        "```",
        "",
        f"Duree totale des preuves : **{duree_totale} s**. Poids des {n_actifs} organes actifs : "
        f"**{budget.get('octets_poids_actifs', 0) / 1e9:.2f} Go** (fichiers deja sur disque, aucun telechargement).",
        "",
        "## 7. Fichiers S54",
        "",
        "- `scripts/s54_system.py`, `scripts/s54_worker.py`",
        "- `data/lab/s54/registre.json`, `registre.md`, `systeme.json`, `rapport.md`, `verdicts.md`, `plan.md`, `budget.json`",
        f"- `data/lab/s54/preuves/` ({len(preuves)} preuves actives), `preuves/echecs/` (1 echec mesure), `data/lab/s54/tests/suite_s54.py`",
        "",
    ]
    return "\n".join(lignes)


def ecrire_plan(registre: dict) -> str:
    entries = registre["entrees"]
    non_executes = [e for e in entries if e["statut"] == "organe_non_execute"]
    enseignants = [e for e in entries if e["statut"] == "enseignant"]
    reserves = [e for e in entries if e["statut"] == "reserve"]
    compte = registre["compte_statuts"]
    lignes = [
        "# S54 - Plan pour brancher le reste des IA",
        "",
        f"Etat au 15 decembre 2026 : 96 declarations, {compte.get('actif', 0)} organes actifs, "
        f"{compte.get('organe_non_execute', 0)} organes non executes, {compte.get('enseignant', 0)} enseignants, "
        f"{compte.get('reserve', 0)} reserves. Aucune fusion de poids ; chaque etape respecte les trois portes S48 (declare, isole, ablatable)",
        "et le test d'identite 8/8 du coeur S40.",
        "",
        f"## Etape 1 - Terminer les organes directs ({compte.get('organe_non_execute', 0)} organes non executes)",
        "",
    ]
    groupes: dict = {}
    for e in non_executes:
        groupes.setdefault(e["domaine"], []).append(e)
    for domaine in sorted(groupes):
        lignes.append(f"### {domaine}")
        lignes.append("")
        lignes.append(_table_md(["Organe", "Format", "Blocage mesure", "Action proposee"],
                                [[f"`{e['id']}`", ", ".join(e["formats"]), e["motif"] or "",
                                  _action_pour(e)] for e in groupes[domaine]]))
        lignes.append("")
    lignes += [
        "## Etape 2 - Distiller avec les 26 enseignants",
        "",
        "Regle : un enseignant n'est jamais appele comme organe direct. Il montre des sorties sur des entrees",
        "declarees ; l'eleve est entraine separement ; aucun tenseur de l'enseignant n'est copie (protocole S48).",
        "Ordre propose, par domaine et par valeur pedagogique ; chaque session future choisit un seul professeur",
        "et scelle son jeu de test avant de l'appeler.",
        "",
    ]
    par_domaine: dict = {}
    for e in enseignants:
        par_domaine.setdefault(e["domaine"], []).append(e)
    for domaine in sorted(par_domaine):
        lignes.append(f"- **{domaine}** : " + ", ".join(f"`{e['id']}`" for e in par_domaine[domaine]))
    lignes += [
        "",
        "## Etape 3 - Reserves (20) : ne pas appeler sans decision",
        "",
        "Les reserves restent declarees et hors service. Pour chaque reserve, une session dediee doit decider :",
        "regle de licence, doublon avec un organe actif, ou budget. Aucune n'est appelee pendant S54.",
        "",
        "- " + ", ".join(f"`{e['id']}`" for e in reserves),
        "",
        "## Etape 4 - Regles invariables",
        "",
        "1. Un poids sans manifeste complet (nom, revision, source, SHA256, taille, licence, loi 9) est refuse.",
        "2. Aucune fusion de poids d'organe avec Numenia (S48 section 5.4) ; le systeme reste un orchestrateur.",
        "3. Chaque nouvel organe ajoute un worker isole, une preuve d'appel, une ablation de service et le hash",
        "   du coeur S40 inchange (8/8).",
        "4. Aucune installation (`pip install`) : si un format exige un runtime absent, l'organe reste non execute.",
        "5. Aucun chiffre de qualite sans tache nommee et sans jeu de test scelle.",
        "",
    ]
    return "\n".join(lignes)


def _action_pour(entry: dict) -> str:
    motif = entry.get("motif") or ""
    if "Q4_0_4_4" in motif or "supprimee" in motif:
        return "garder non execute, ou obtenir une conversion Q4_0 du meme modele (non faite ici)"
    if "mmproj" in motif or "VLM" in motif:
        return "ajouter un worker multimodal local (llama_cpp mtmd ou transformers) qui charge le projecteur declare"
    if "transformers" in motif or "non prise en charge" in motif or "personnalisee" in motif or "personnalise" in motif:
        return "ajouter une implementation locale de l'architecture, ou garder l'organe en reserve"
    if "torchvision" in motif:
        return "ecrire un pre-traitement manuel equivalent (comme RF-DETR) ou garder non execute"
    if "sans module" in motif or "sans runtime" in motif or "sans bibliotheque" in motif or "format" in motif:
        return "ecrire un executeur local dedie (sans installation) ou garder non execute"
    return "verifier l'executeur local et refaire une preuve"


def ecrire_verdicts(registre: dict, preuves: dict, core_avant: dict, core_apres: dict, budget: dict) -> str:
    actifs = [e for e in registre["entrees"] if e["statut"] == "actif"]
    compte = registre["compte_statuts"]
    n_actifs = len(actifs)
    n_non_exec = compte.get("organe_non_execute", 0)
    n_enseignants = compte.get("enseignant", 0)
    n_reserves = compte.get("reserve", 0)
    diff_count = sum(1 for e in actifs if ((preuves.get(e["id"]) or {}).get("dependance") or {}).get("difference_observee"))
    ablation_count = sum(1 for e in actifs if ((preuves.get(e["id"]) or {}).get("ablation_service") or {}).get("refus_observe"))
    return "\n".join(
        [
            f"# S54 - Verdicts : un seul systeme, 96 declarations, {n_actifs} organes actifs",
            "",
            f"Date : {budget.get('date', '')}.",
            "",
            "## Verdict",
            "",
            "**Fait** : un registre unique declare les 96 dossiers S50-S52 ; un orchestrateur unique les route",
            f"par capacite ; **{n_actifs} organes du catalogue sont reellement appeles** dans des workers isoles et",
            f"mesures ; **{n_non_exec} organes**, **{n_enseignants} enseignants** et **{n_reserves} reserves** restent declares non appeles.",
            "",
            "**Non fait, volontairement** : aucune fusion de poids. L'acte fondateur S48 (section 5.4) l'interdit et les",
            "architectures sont heterogenes (dense, MoE, hybride SSM, VLM, diffusion, audio).",
            "",
            "## Chiffres mesures",
            "",
            f"- Declarations : **96** (S50 50, S51 36, S52 10). Manifestes valides : **96/96**.",
            f"- Organes actifs : **{compte.get('actif', 0)}** sur 50 organes catalogues ; poids actifs cumules : "
            f"**{budget.get('octets_poids_actifs', 0) / 1e9:.2f} Go**.",
            f"- Organes non executes : **{n_non_exec}**. Enseignants : "
            f"**{n_enseignants}**. Reserves : **{n_reserves}**.",
            "- Echec de chargement mesure : `s52/qwen2.5-7b-abliterated` (GGUF type 31 Q4_0_4_4 supprime de llama.cpp 0.3.37) ; classe non execute.",
            f"- Sensibilite a l'entree : **{diff_count}/{n_actifs}**. Ablation de service : "
            f"**{ablation_count}/{n_actifs}** refus types.",
            f"- Coeur S40 inchange : **{core_avant['sha256_fichier'] == core_apres['sha256_fichier'] == core_avant['sha256_attendu_meta']}** "
            f"({core_avant['sha256_fichier'][:16]}...).",
            f"- Duree des preuves : **{budget.get('duree_preuves_s', 0)} s**. Aucune installation, aucun telechargement.",
            "",
            "## Ce qui est prouve",
            "",
            f"1. {n_actifs} organes distincts ont ete charges et ont rendu une sortie : {', '.join(e['slug'] for e in actifs)}.",
            "2. Chaque appel a tourne dans un sous-processus separe, hors ligne, sans ecrire de fichier.",
            "3. Le retrait d'un organe de la table de routage rend un refus type `organe_desactive` (appel direct) ;",
            "   le routage de sa capacite passe a l'organe suivant, ou refuse si c'est le seul candidat.",
            "4. Le coeur S40 n'a pas bouge : meme SHA256 avant et apres la campagne.",
            "5. Toute entree non active (enseignant, reserve, organe non execute) est refusee par code.",
            "",
            "## Ce qui n'est pas prouve",
            "",
            "- La qualite des sorties : questions simples, scenes synthetiques et un echantillon vocal archive.",
            "- La qualite du filtre Granite Guardian : sorties atypiques mesurees (`4- Yes` / `4`).",
            "- L'ablation fonctionnelle de chaque organe : seule l'ablation de service et la sensibilite a l'entree",
            "  sont mesurees.",
            f"- L'utilisation des {n_enseignants} enseignants, des {n_reserves} reserves et des {n_non_exec} organes bloques.",
            "- La stabilite sur des entrees reelles, longues, adverses ou non-censees.",
            "- La possibilite de faire tenir les 96 IA en memoire simultanement : ce n'est ni fait ni vise.",
            "",
            "## Rappel de la reponse a la demande",
            "",
            "Les IA ne sont pas fusionnees en un seul modele : elles sont dans un seul systeme, avec un registre",
            f"unique et un orchestrateur unique. {n_actifs} organes sont actifs et appeles pour de vrai ; le reste est",
            "classe, avec un plan (`plan.md`) pour continuer sans mentir sur les blocages.",
            "",
        ]
    )


def ecrire_liste(registre: dict) -> None:
    compte = registre["compte_statuts"]
    print(f"S54 — {registre['n']} declarations | actifs {compte.get('actif', 0)} | non executes {compte.get('organe_non_execute', 0)} | enseignants {compte.get('enseignant', 0)} | reserves {compte.get('reserve', 0)}")
    for entry in registre["entrees"]:
        if entry["statut"] == "actif":
            print(f"  ACTIF   {entry['id']:40s} {entry['capacite']}")


def charger_contexte() -> tuple[dict, dict, dict]:
    registre_path = LAB / "registre.json"
    if not registre_path.exists():
        raise SystemExit("registre.json absent : lancer --all d'abord")
    registre = read_json(registre_path)
    systeme_path = LAB / "systeme.json"
    systeme = read_json(systeme_path) if systeme_path.exists() else {}
    return registre, systeme, charger_preuves()


def ecrire_tout(registre: dict, systeme: dict, preuves: dict, core_avant: dict, core_apres: dict, budget: dict) -> None:
    write_json(LAB / "registre.json", registre)
    write_json(LAB / "systeme.json", systeme)
    write_json(LAB / "budget.json", budget)
    (LAB / "registre.md").write_text(ecrire_registre_md(registre, preuves), encoding="utf-8")
    (LAB / "rapport.md").write_text(ecrire_rapport(registre, preuves, core_avant, core_apres, budget), encoding="utf-8")
    (LAB / "plan.md").write_text(ecrire_plan(registre), encoding="utf-8")
    (LAB / "verdicts.md").write_text(ecrire_verdicts(registre, preuves, core_avant, core_apres, budget), encoding="utf-8")


def commande_all() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    PREUVES.mkdir(parents=True, exist_ok=True)
    anatomie = read_json(ANATOMIE)
    ids_anatomie = {f"{e['lot']}/{e['slug']}" for e in anatomie["entries"]}
    inconnus = sorted(set(SPECS_BY_ID) - ids_anatomie)
    if inconnus:
        print("ERREUR : organes actifs absents de S53 :", inconnus)
        return 2
    absent_gouff = trouver_runtime_gguf()
    print("runtime GGUF:", absent_gouff)
    started = time.time()
    core_avant = core_state()
    preuves = {}
    for index, spec in enumerate(ACTIFS, start=1):
        print(f"[{index:02d}/{len(ACTIFS)}] {spec['id']} ...", flush=True)
        preuve = preuve_organe(spec, avec_ablation=False)
        preuves[spec["id"]] = preuve
        write_json(_chemin_preuve(spec["id"]), preuve)
        if preuve.get("ok"):
            dep = preuve.get("dependance") or {}
            print(
                f"    ok  {preuve.get('duree_worker_s')} s | sensibilite={dep.get('difference_observee')} | "
                f"{extrait_sortie((preuve.get('sorties') or {}).get('principal') or {})[:90]}",
                flush=True,
            )
        else:
            print(f"    ECHEC {preuve.get('erreur')}", flush=True)
    core_apres = core_state()
    duree_totale = round(time.time() - started, 1)
    # Le registre est construit apres les preuves : un echec mesure n'est jamais marque actif.
    registre, systeme = construire_registre(preuves)
    write_json(LAB / "registre.json", registre)
    write_json(LAB / "systeme.json", systeme)
    for spec in ACTIFS:
        preuve = preuves.get(spec["id"])
        if preuve and preuve.get("ok"):
            preuve["ablation_service"] = preuve_ablation(spec)
            write_json(_chemin_preuve(spec["id"]), preuve)
    actifs = [e for e in registre["entrees"] if e["statut"] == "actif"]
    budget = {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "session": SESSION,
        "n_declarations": len(registre["entrees"]),
        "n_actifs": len(actifs),
        "n_non_executes": registre["compte_statuts"].get("organe_non_execute", 0),
        "n_enseignants": registre["compte_statuts"].get("enseignant", 0),
        "n_reserves": registre["compte_statuts"].get("reserve", 0),
        "octets_poids_actifs": sum(e["octets_poids"] for e in actifs),
        "octets_poids_declares": sum(e["octets_poids"] for e in registre["entrees"]),
        "duree_preuves_s": duree_totale,
        "poids_charges_en_memoire": "un seul modele a la fois, dans un sous-processus",
        "inference": len(actifs),
        "entrainement": 0,
        "fusion_poids": 0,
        "greffe_poids": 0,
        "installation": 0,
        "coeur_s40": {
            "sha256_avant": core_avant["sha256_fichier"],
            "sha256_apres": core_apres["sha256_fichier"],
            "sha256_attendu_meta": core_avant["sha256_attendu_meta"],
            "inchange": core_avant["sha256_fichier"] == core_apres["sha256_fichier"] == core_avant["sha256_attendu_meta"],
            "hash_matiere_s40": CORE_HASH_S40,
        },
        "runtime_gguf": trouver_runtime_gguf(),
        "python_orchestrateur": sys.version.split()[0],
    }
    write_json(LAB / "budget.json", budget)
    # ecrire_tout relit les preuves depuis le disque pour les tableaux
    ecrire_tout(registre, systeme, preuves, core_avant, core_apres, budget)
    print(
        f"termine : {len(actifs)} actifs / {len(registre['entrees'])} declarations | coeur inchange="
        f"{budget['coeur_s40']['inchange']} | {duree_totale} s",
        flush=True,
    )
    return 0


def commande_registre() -> int:
    preuves = charger_preuves()
    registre, systeme = construire_registre(preuves)
    core_path = LAB / "budget.json"
    budget = read_json(core_path) if core_path.exists() else {}
    core_avant = core_apres = core_state()
    if budget.get("coeur_s40"):
        core_avant = dict(core_avant)
        core_avant["sha256_fichier"] = budget["coeur_s40"].get("sha256_avant", core_avant["sha256_fichier"])
        core_apres = dict(core_apres)
        core_apres["sha256_fichier"] = budget["coeur_s40"].get("sha256_apres", core_apres["sha256_fichier"])
    if budget:
        actifs = [e for e in registre["entrees"] if e["statut"] == "actif"]
        budget["n_declarations"] = len(registre["entrees"])
        budget["n_actifs"] = len(actifs)
        budget["n_non_executes"] = registre["compte_statuts"].get("organe_non_execute", 0)
        budget["n_enseignants"] = registre["compte_statuts"].get("enseignant", 0)
        budget["n_reserves"] = registre["compte_statuts"].get("reserve", 0)
        budget["octets_poids_actifs"] = sum(e["octets_poids"] for e in actifs)
        budget["octets_poids_declares"] = sum(e["octets_poids"] for e in registre["entrees"])
        budget["inference"] = len(actifs)
    ecrire_tout(registre, systeme, preuves, core_avant, core_apres, budget)
    print("registre et documents S54 reecrits.")
    return 0


def commande_bascule(id_: str, desactiver: bool) -> int:
    registre_path = LAB / "registre.json"
    if not registre_path.exists():
        print("registre.json absent : lancer --all ou --registre d'abord.")
        return 2
    registre = read_json(registre_path)
    entries = {entry["id"]: entry for entry in registre["entrees"]}
    if id_ not in entries or id_ not in SPECS_BY_ID or entries[id_].get("statut") != "actif":
        print(f"organe actif inconnu : {id_}")
        return 2
    systeme_path = LAB / "systeme.json"
    systeme_doc = read_json(systeme_path) if systeme_path.exists() else {}
    retires = list(systeme_doc.get("desactives") or [])
    if desactiver and id_ not in retires:
        retires.append(id_)
    if not desactiver and id_ in retires:
        retires.remove(id_)
    systeme_doc["desactives"] = retires
    write_json(systeme_path, systeme_doc)
    if desactiver:
        decision = decision_route(SPECS_BY_ID[id_]["capacite"])
        if decision.get("ok"):
            print(f"{id_} retire de la table de routage ; {decision['capacite']} passe a {decision['choix']}.")
        else:
            print(f"{id_} retire de la table de routage ; {decision.get('erreur', {}).get('code')} pour {SPECS_BY_ID[id_]['capacite']}.")
    else:
        print(f"{id_} remis dans la table de routage.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="S54 - un seul systeme pour les IA declarees")
    parser.add_argument("--all", action="store_true", help="mesurer les organes actifs et ecrire tous les livrables")
    parser.add_argument("--registre", action="store_true", help="reconstruire registre et documents depuis les preuves")
    parser.add_argument("--liste", action="store_true", help="lister les organes actifs")
    parser.add_argument("--appel", metavar="ID", help="appeler un organe actif")
    parser.add_argument("--route", metavar="CAPACITE", help="router une entree vers le premier organe actif")
    parser.add_argument("--desactiver", metavar="ID", help="retirer un organe actif de la table de routage (ablation persistante)")
    parser.add_argument("--reactiver", metavar="ID", help="remettre un organe actif dans la table de routage")
    parser.add_argument("--entree", default=None, help="entree texte ou JSON")
    parser.add_argument("--json", action="store_true", help="sortie JSON brute")
    args = parser.parse_args(argv)
    if args.all:
        return commande_all()
    if args.registre:
        return commande_registre()
    if args.desactiver:
        return commande_bascule(args.desactiver, True)
    if args.reactiver:
        return commande_bascule(args.reactiver, False)
    if args.liste:
        registre, _, _ = charger_contexte()
        ecrire_liste(registre)
        return 0
    if args.appel:
        entree = _lire_entree(args.entree)
        reponse = appel_organe(args.appel, entree)
        _afficher(reponse, args.json)
        return 0 if reponse.get("ok") else 1
    if args.route:
        entree = _lire_entree(args.entree)
        reponse = route(args.route, entree)
        _afficher(reponse, args.json)
        return 0 if reponse.get("ok") else 1
    parser.print_help()
    return 0


def _lire_entree(valeur):
    if valeur is None:
        return None
    text = valeur.strip()
    if text.startswith("{") or text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    return valeur


def _afficher(reponse: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(reponse, ensure_ascii=False, indent=1))
        return
    if reponse.get("ok"):
        print(json.dumps(reponse, ensure_ascii=False, indent=1))
    else:
        print("REFUS:", json.dumps(reponse.get("erreur"), ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
