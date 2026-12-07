"""Les deux organes vocaux de S43 — Piper pour parler, Vosk pour écouter.

These are TOOLS, not matter.  Their weights stay on disk under
``data/lab/s31/voix`` (Piper, 63 221 984 bytes) and
``data/lab/s43/outils/vosk-model-small-fr-0.22`` (66 MB); they are never counted
in Numenia's parameters, never enter the law-9 ledger, and are never sent over
the network.  0 byte of tool weight enters the brain.  0 call.

The cycle is deliberately plain: microphone PCM -> Vosk words -> the S40 brain
-> Piper waveform.  Nothing in this file answers a question or invents text.
"""

from __future__ import annotations

import io
import json
import queue
import threading
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PIPER_MODEL = ROOT / "data" / "lab" / "s31" / "voix" / "fr_FR-siwis-medium.onnx"
VOSK_MODEL = ROOT / "data" / "lab" / "s43" / "outils" / "vosk-model-small-fr-0.22"

TOOL_VOIX = {
    "organe": "VOIX",
    "outil": "piper",
    "modele": "fr_FR-siwis-medium",
    "lieu": "local (onnxruntime, CPU)",
    "appels": 0,
    "poids_outil_octets": PIPER_MODEL.stat().st_size if PIPER_MODEL.exists() else 0,
    "dans_la_matiere": False,
    "loi9": "hors matière : outil documenté, aucun paramètre de Numenia",
    "role": "prononcer le texte rendu par le cerveau S40 ; ne répond jamais",
}

TOOL_OREILLE = {
    "organe": "OREILLE",
    "outil": "vosk",
    "modele": "vosk-model-small-fr-0.22",
    "lieu": "local (Kaldi, CPU)",
    "appels": 0,
    "poids_outil_octets": sum(p.stat().st_size for p in VOSK_MODEL.rglob("*") if p.is_file())
    if VOSK_MODEL.exists() else 0,
    "dans_la_matiere": False,
    "loi9": "hors matière : outil documenté, aucun paramètre de Numenia",
    "role": "transcrire la voix du commanditaire ; ne répond jamais",
}


def wav_bytes(pcm: bytes, sample_rate: int, width: int = 2, channels: int = 1) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(width)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)
    return buffer.getvalue()


def decode_pcm(payload: bytes) -> tuple[bytes, int]:
    """Accept a WAV file or raw PCM16 little-endian; return mono 16-bit PCM."""
    if payload[:4] == b"RIFF":
        with wave.open(io.BytesIO(payload), "rb") as handle:
            rate = handle.getframerate()
            channels = handle.getnchannels()
            width = handle.getsampwidth()
            frames = handle.readframes(handle.getnframes())
        samples = np.frombuffer(frames, dtype=np.uint8)
        if width == 2:
            data = samples.view(np.int16).astype(np.float32)
        elif width == 4:
            data = samples.view(np.int32).astype(np.float32) / 65536.0
        else:
            raise ValueError(f"largeur d'échantillon non gérée : {width}")
        if channels > 1:
            data = data.reshape(-1, channels).mean(axis=1)
    else:
        rate = 16000
        data = np.frombuffer(payload, dtype="<i2").astype(np.float32)
    return data.astype(np.float32), int(rate)


def resample(data: np.ndarray, source: int, target: int = 16000) -> np.ndarray:
    if source == target or data.size == 0:
        return data
    count = int(round(data.size * target / source))
    if count <= 1:
        return data[:1].copy()
    positions = np.linspace(0, data.size - 1, count)
    return np.interp(positions, np.arange(data.size), data).astype(np.float32)


class Voix:
    """Piper, loaded once and warmed once (the first synthesis pays the graph)."""

    def __init__(self, model: Path = PIPER_MODEL) -> None:
        self.model = Path(model)
        self._voice = None
        self._lock = threading.Lock()
        self.loaded_ms: float | None = None
        self.warm_ms: float | None = None
        self.syntheses = 0
        self.synth_ms_total = 0.0
        self.son_ms_total = 0.0
        self.last_ms: float | None = None

    @property
    def present(self) -> bool:
        return self.model.exists()

    def load(self) -> None:
        if self._voice is not None:
            return
        from piper.voice import PiperVoice

        started = time.perf_counter()
        self._voice = PiperVoice.load(str(self.model))
        self.loaded_ms = round((time.perf_counter() - started) * 1000.0, 1)
        self.warm_ms = round(self.say("Oui.")["synth_ms"], 1)

    def say(self, text: str) -> dict:
        from piper import SynthesisConfig

        self.load()
        started = time.perf_counter()
        with self._lock:
            chunks = list(self._voice.synthesize(text, SynthesisConfig()))
        elapsed = (time.perf_counter() - started) * 1000.0
        if not chunks:
            raise RuntimeError("synthèse vide")
        first = chunks[0]
        pcm = b"".join(chunk.audio_int16_bytes for chunk in chunks)
        bytes_per_ms = first.sample_width * first.sample_channels * first.sample_rate / 1000.0
        duration = len(pcm) / bytes_per_ms if bytes_per_ms else 0.0
        self.syntheses += 1
        self.synth_ms_total += elapsed
        self.son_ms_total += duration
        self.last_ms = round(elapsed, 1)
        return {
            "wav": wav_bytes(pcm, first.sample_rate, first.sample_width, first.sample_channels),
            "synth_ms": round(elapsed, 1),
            "duree_ms": round(duration, 1),
            "sr": first.sample_rate,
            "octets": len(pcm),
        }

    def status(self) -> dict:
        return {
            **TOOL_VOIX,
            "present": self.present,
            "loaded_ms": self.loaded_ms,
            "warm_ms": self.warm_ms,
            "syntheses": self.syntheses,
            "synth_ms_moyen": round(self.synth_ms_total / max(1, self.syntheses), 1),
            "facteur_temps_reel": round(self.son_ms_total / max(1e-9, self.synth_ms_total), 2),
        }


class Oreille:
    """Vosk, small French model, one recogniser per utterance (thread safe)."""

    def __init__(self, model: Path = VOSK_MODEL) -> None:
        self.model_path = Path(model)
        self._model = None
        self._lock = threading.Lock()
        self.loaded_ms: float | None = None
        self.utterances = 0
        self.audio_ms_total = 0.0
        self.stt_ms_total = 0.0
        self.last = {"text": "", "ms": None, "words": []}

    @property
    def present(self) -> bool:
        return self.model_path.exists()

    def load(self) -> None:
        if self._model is not None:
            return
        from vosk import Model, SetLogLevel

        SetLogLevel(-1)
        started = time.perf_counter()
        self._model = Model(str(self.model_path))
        self.loaded_ms = round((time.perf_counter() - started) * 1000.0, 1)

    def listen(self, payload: bytes) -> dict:
        """bytes (WAV or PCM16@16k) -> {text, stt_ms, audio_ms, words}."""
        self.load()
        from vosk import KaldiRecognizer

        data, rate = decode_pcm(payload)
        audio_ms = 1000.0 * data.size / max(1, rate)
        samples = resample(data, rate, 16000)
        pcm = np.clip(samples, -32768, 32767).astype("<i2").tobytes()
        started = time.perf_counter()
        with self._lock:
            recognizer = KaldiRecognizer(self._model, 16000)
            recognizer.SetWords(True)
            recognizer.AcceptWaveform(pcm)
            result = json.loads(recognizer.FinalResult())
        elapsed = (time.perf_counter() - started) * 1000.0
        text = " ".join(str(result.get("text", "")).split())
        words = result.get("result", [])
        self.utterances += 1
        self.audio_ms_total += audio_ms
        self.stt_ms_total += elapsed
        self.last = {"text": text, "ms": round(elapsed, 1), "words": words}
        return {
            "text": text,
            "stt_ms": round(elapsed, 1),
            "audio_ms": round(audio_ms, 1),
            "words": words,
            "rate_in": rate,
        }

    def status(self) -> dict:
        return {
            **TOOL_OREILLE,
            "present": self.present,
            "loaded_ms": self.loaded_ms,
            "utterances": self.utterances,
            "stt_ms_moyen": round(self.stt_ms_total / max(1, self.utterances), 1),
            "facteur_temps_reel": round(self.stt_ms_total / max(1e-9, self.audio_ms_total), 3),
            "last": self.last,
        }


class Organes:
    """The two organs together, plus the honest latency ledger."""

    def __init__(self) -> None:
        self.voix = Voix()
        self.oreille = Oreille()
        self.cycles: list[dict] = []

    def prepare(self) -> None:
        if self.voix.present:
            self.voix.load()
        if self.oreille.present:
            self.oreille.load()

    def ecouter(self, payload: bytes) -> dict:
        return self.oreille.listen(payload)

    def dire(self, text: str) -> dict:
        return self.voix.say(text)

    def status(self) -> dict:
        return {
            "ok": True,
            "voix": self.voix.status(),
            "oreille": self.oreille.status(),
            "outils_hors_matiere": True,
            "appels": 0,
            "poids_dans_la_matiere": 0,
            "cycles": len(self.cycles),
        }
