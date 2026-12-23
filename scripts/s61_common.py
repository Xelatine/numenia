#!/usr/bin/env python3
"""S61 — socle commun du pont universel Numenia (100 % hors ligne)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import wave
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

LAB = ROOT / "data" / "lab" / "s61"
S60 = ROOT / "data" / "lab" / "s60"
S54 = ROOT / "data" / "lab" / "s54"
CONFIGS = ROOT / "configs" / "s61"
INBOX = ROOT / "models" / "inbox"
QUARANTAINE = ROOT / "models" / "quarantaine"
JOURNAL = LAB / "journal.jsonl"
WORKER = ROOT / "scripts" / "s60_worker.py"
VOIX_PIPER = ROOT / "data" / "lab" / "s31" / "voix" / "fr_FR-siwis-medium.onnx"
CORE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
MATIERE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
SESSION = "S61"
SEUIL_EGALITE = 95.0
SEUIL_JAUNE = 85.0

_PIPER_VOICE = None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, payload) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_objet(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def rel(path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def normaliser(texte: str) -> str:
    txt = unicodedata.normalize("NFKD", str(texte or ""))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = txt.lower()
    txt = re.sub(r"[^a-z0-9]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def s54():
    import s54_system  # type: ignore

    return s54_system


def runtime_gguf() -> dict:
    return s54().trouver_runtime_gguf()


def call_s60_worker(spec: dict, inputs: dict, timeout: int = 1800) -> dict:
    kind = spec["kind"]
    request = {"kind": kind, "inputs": inputs}
    if kind == "gguf_chat":
        request["modele"] = spec["modele"]
        request["mode"] = spec.get("mode", "chat")
        request["n_ctx"] = int(spec.get("n_ctx", 2048))
        rt = runtime_gguf()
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
            "NUMENIA_S61_WORKER": "1",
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
        return {
            "ok": False,
            "erreur": {"type": "TimeoutExpired", "message": f"worker depasse {timeout}s"},
            "duree_s": round(time.time() - started, 1),
        }
    lines = [line for line in process.stdout.splitlines() if line.startswith("S60_RESULT ")]
    if not lines:
        return {
            "ok": False,
            "erreur": {"type": "WorkerSansResultat", "message": (process.stderr or process.stdout or "sortie vide")[-700:]},
            "duree_s": round(time.time() - started, 1),
        }
    try:
        response = json.loads(lines[-1][len("S60_RESULT ") :])
    except json.JSONDecodeError:
        return {"ok": False, "erreur": {"type": "JSONInvalide", "message": "JSON worker invalide"}, "duree_s": round(time.time() - started, 1)}
    response["duree_processus_s"] = round(time.time() - started, 2)
    response["code_retour"] = process.returncode
    return response


def spec_modele(model_id: str) -> dict:
    """Spec worker pour un modele du catalogue (S50/S51/S52)."""
    import s60_egalite  # type: ignore

    return s60_egalite.spec_pour(model_id)


def spec_gguf_chemin(rel_path: str) -> dict:
    return {"kind": "gguf_chat", "capacite": "texte.generer", "modele": rel_path, "mode": "chat"}


def lire_wav_mono(path):
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples.astype(np.float32), rate


def tts_piper(texte: str, wav_path) -> dict:
    """Texte -> voix locale avec la voix Piper deja presente (data/lab/s31/voix)."""
    global _PIPER_VOICE
    started = time.time()
    if _PIPER_VOICE is None:
        from piper import PiperVoice

        _PIPER_VOICE = PiperVoice.load(str(VOIX_PIPER))
    wav_path = Path(wav_path)
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as handle:
        _PIPER_VOICE.synthesize_wav(texte, handle)
    return {
        "ok": True,
        "fichier": rel(wav_path),
        "octets": wav_path.stat().st_size if wav_path.exists() else 0,
        "duree_s": round(time.time() - started, 3),
        "voix": rel(VOIX_PIPER),
        "moteur": "piper local (voix deja presente, aucun telechargement)",
    }


def stt_parakeet(wav_path) -> dict:
    """Voix -> texte locale avec l'organe STT parakeet du catalogue (worker isole)."""
    spec = {"kind": "audio_parakeet", "model_dir": "data/models/s50/parakeet-tdt-0.6b-v3"}
    resp = call_s60_worker(spec, {"audio": {"audio": rel(wav_path)}}, timeout=900)
    texte = ""
    if resp.get("ok"):
        texte = ((resp.get("sorties") or {}).get("audio") or {}).get("texte", "")
    return {
        "ok": bool(resp.get("ok")),
        "texte": texte,
        "duree_s": resp.get("duree_s"),
        "pic_memoire_mo": resp.get("pic_memoire_mo"),
        "erreur": resp.get("erreur"),
    }


def charger_gguf_texte(spec: dict, prompts: dict, max_tokens: int = 128, timeout: int = 1800) -> dict:
    """Appelle un organe GGUF sur plusieurs prompts en un seul chargement."""
    inputs = {k: {"prompt": v, "max_tokens": max_tokens} for k, v in prompts.items()}
    resp = call_s60_worker(spec, inputs, timeout=timeout)
    out = {}
    if resp.get("ok"):
        for k, v in (resp.get("sorties") or {}).items():
            out[k] = {
                "texte": v.get("texte", ""),
                "truncated": bool(v.get("truncated")),
                "finish_reason": v.get("finish_reason"),
            }
    return {"ok": bool(resp.get("ok")), "sorties": out, "runtime": resp.get("runtime"), "erreur": resp.get("erreur"), "duree_s": resp.get("duree_s"), "pic_memoire_mo": resp.get("pic_memoire_mo")}


def verdict_pour(ratio) -> str:
    if ratio is None:
        return "🔴"
    if ratio >= 95.0:
        return "🟢"
    if ratio >= 85.0:
        return "🟡"
    return "🔴"


def journaliser(etiquette: str, evenement: str, artefacts=None, extra=None) -> dict:
    """Ajoute une ligne etiquetee loi 9 au journal S61."""
    LAB.mkdir(parents=True, exist_ok=True)
    artefacts = artefacts or []
    if not isinstance(artefacts, (list, tuple)):
        artefacts = [artefacts]
    refs = []
    for item in artefacts:
        p = Path(item)
        if not p.is_absolute():
            p = ROOT / p
        refs.append({"path": rel(p), "sha256": sha256_file(p) if p.exists() else None, "present": p.exists()})
    line = {
        "date": now_iso(),
        "session": SESSION,
        "etiquette": etiquette,
        "evenement": evenement,
        "origine": "S61 / Numenia (evenement local etiquete)",
        "loi9": {"code": 20, "label": f"evenement S61 etiquete : {etiquette}", "origine": "S61"},
        "artefact": refs[0] if refs else {"path": None, "sha256": None, "present": False},
        "artefacts": refs,
        "statut": "present" if all(r["present"] for r in refs) else "incomplet",
    }
    if extra:
        line["extra"] = extra
    line["etiquete"] = bool(
        line["date"] and line["session"] and line["etiquette"] and line["evenement"] and line["origine"] and line["loi9"].get("label")
    )
    with JOURNAL.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


def lire_journal() -> list[dict]:
    if not JOURNAL.exists():
        return []
    out = []
    for raw in JOURNAL.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.strip():
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                pass
    return out


def etat_core() -> dict:
    digest = sha256_file(CORE) if CORE.exists() else None
    return {"sha256": digest, "attendu": CORE_HASH, "inchange": digest == CORE_HASH}
