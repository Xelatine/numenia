#!/usr/bin/env python3
"""S60 — worker isole pour les epreuves d'egalite de competence.

Un sous-processus par appel. Le worker ne fait aucun appel reseau (variables
hors ligne posees avant import), n'ecrit aucun fichier et rend un seul JSON
prefixe S60_RESULT sur stdout.  Il porte en plus la memoire pic du processus
(PeakWorkingSetSize sous Windows) pour la colonne « cout memoire » de S60.

Types de taches :
  gguf_chat           texte (organe ou enseignant GGUF)
  text_embed          vecteur.texte (qwen3-embedding)
  image_embed         vecteur.image (dinov2)
  image_depth_full    image.profondeur -> grille 45x60 (dav2-small)
  image_segment_point image.segmentation -> 3 masques 16x16 + scores (sam2.1)
  audio_parakeet      audio.transcription -> texte (parakeet)
  audio_qwen3_asr     audio.transcription -> texte (enseignant qwen3-asr-1.7b)

Usage (depuis G:/mycelia) :
    echo '{"kind":"gguf_chat",...}' | .venv/Scripts/python.exe scripts/s60_worker.py
    echo '{"kind":"gguf_chat",...}' | "C:/Users/alexw/AppData/Local/Programs/Python/Python312/python.exe" scripts/s60_worker.py
"""

from __future__ import annotations

import json
import os
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "numenia.s60.worker/1"


def _peak_rss_mb():
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi = ctypes.windll.psapi
            fn = psapi.GetProcessMemoryInfo
            fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            fn.restype = wintypes.BOOL
            handle = kernel32.GetCurrentProcess()
            if fn(handle, ctypes.byref(pmc), pmc.cb):
                return round(float(pmc.PeakWorkingSetSize) / (1024.0 * 1024.0), 1)
        else:
            import resource

            return round(float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024.0, 1)
    except Exception:
        return None
    return None


def _s54():
    sys.path.insert(0, str(ROOT / "scripts"))
    import s54_worker  # type: ignore

    return s54_worker


def run_gguf_chat(req: dict, inputs: dict):
    import time as _time
    from llama_cpp import Llama

    started = _time.time()
    path = ROOT / req["modele"]
    llm = Llama(
        model_path=str(path),
        n_ctx=int(req.get("n_ctx", 2048)),
        n_batch=128,
        n_gpu_layers=0,
        verbose=False,
        seed=0,
    )
    load_s = _time.time() - started
    mode = req.get("mode", "chat")
    outputs = {}
    started = _time.time()
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"prompt": entree}
        prompt = str(entree["prompt"])
        max_tokens = int(entree.get("max_tokens", 128))
        if mode == "chat":
            result = llm.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                temperature=0.0,
            )
            choice = result["choices"][0]
            text = choice["message"]["content"].strip()
        else:
            result = llm.create_completion(
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=0.0,
                stop=entree.get("stop", ["\n"]),
            )
            choice = result["choices"][0]
            text = choice["text"].strip()
        finish_reason = choice.get("finish_reason")
        outputs[name] = {
            "texte": text,
            "mode": mode,
            "finish_reason": finish_reason,
            "truncated": finish_reason == "length",
        }
    calc_s = _time.time() - started
    return outputs, {
        "classe": type(llm).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
        "n_ctx": int(req.get("n_ctx", 2048)),
        "modele": req.get("modele"),
    }


def run_text_embed(req: dict, inputs: dict):
    return _s54().run_text_embed(req, inputs)


def run_image_embed(req: dict, inputs: dict):
    return _s54().run_image_embed(req, inputs)


def run_audio_parakeet(req: dict, inputs: dict):
    return _s54().run_audio_parakeet(req, inputs)


def run_image_depth_full(req: dict, inputs: dict):
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    w54 = _s54()
    started = time.time()
    model_dir = str(ROOT / req["model_dir"])
    model = AutoModelForDepthEstimation.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    processor = AutoImageProcessor.from_pretrained(model_dir, local_files_only=True)
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"image": entree}
        image = w54._image_from_spec(entree["image"])
        batch = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            result = model(**batch)
        depth = result.predicted_depth.float()
        grid = torch.nn.functional.adaptive_avg_pool2d(depth[:, None], (45, 60))[0, 0]
        outputs[name] = {
            "image": entree["image"],
            "forme": list(depth.shape),
            "grille": [[round(float(x), 4) for x in row] for row in grid],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_image_segment_point(req: dict, inputs: dict):
    import numpy as np
    import torch
    from PIL import Image
    from transformers import Sam2Model

    w54 = _s54()
    started = time.time()
    model_dir = str(ROOT / req["model_dir"])
    model = Sam2Model.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    dtype = next(model.parameters()).dtype
    mean = np.asarray([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.asarray([0.229, 0.224, 0.225], dtype=np.float32)
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"image": entree}
        image = w54._image_from_spec(entree["image"])
        width, height = image.size
        px, py = entree.get("point", [width / 2.0, height / 2.0])
        resized = image.resize((1024, 1024), Image.BILINEAR)
        pixels = (np.asarray(resized, dtype=np.float32) / 255.0 - mean) / std
        pixel_values = torch.from_numpy(pixels).permute(2, 0, 1)[None].to(dtype)
        points = torch.tensor([[[[float(px) * 1024.0 / width, float(py) * 1024.0 / height]]]], dtype=torch.float32)
        labels = torch.tensor([[[1]]], dtype=torch.long)
        with torch.no_grad():
            result = model(pixel_values=pixel_values, input_points=points, input_labels=labels)
        masks = result.pred_masks[0, 0]
        masks_bin = (masks > 0).float()
        small = torch.nn.functional.adaptive_avg_pool2d(masks_bin[:, None], (16, 16))[:, 0]
        masques_16 = [
            [[1 if value > 0.5 else 0 for value in row] for row in mask.tolist()]
            for mask in small
        ]
        outputs[name] = {
            "image": entree["image"],
            "point": [float(px), float(py)],
            "formes": list(result.pred_masks.shape),
            "ious": [round(float(x), 4) for x in result.iou_scores.flatten()[:3].tolist()],
            "aires_masques": [round(float((mask > 0).float().mean()), 4) for mask in masks],
            "masques_16": masques_16,
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def _read_audio_16k(path: Path):
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if rate != 16000:
        count = int(round(len(samples) * 16000 / rate))
        samples = np.interp(
            np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples
        ).astype(np.float32)
    # Le encodeur Qwen3-ASR exige une longueur de trames multiple de 100 (1 s).
    pad = int(np.ceil(len(samples) / 16000.0)) * 16000
    if pad > len(samples):
        samples = np.pad(samples, (0, pad - len(samples))).astype(np.float32)
    return samples


def _remap_qwen3_asr(state: dict) -> dict:
    mapped = {}
    for key, value in state.items():
        if key.startswith("thinker.model."):
            new_key = "model.language_model." + key[len("thinker.model.") :]
        elif key.startswith("thinker.audio_tower.proj1."):
            new_key = "model.multi_modal_projector.linear_1." + key[len("thinker.audio_tower.proj1.") :]
        elif key.startswith("thinker.audio_tower.proj2."):
            new_key = "model.multi_modal_projector.linear_2." + key[len("thinker.audio_tower.proj2.") :]
        elif key.startswith("thinker.audio_tower."):
            new_key = "model.audio_tower." + key[len("thinker.audio_tower.") :]
        elif key.startswith("thinker.lm_head."):
            new_key = "lm_head." + key[len("thinker.lm_head.") :]
        else:
            new_key = key
        mapped[new_key] = value
    return mapped


def run_audio_qwen3_asr(req: dict, inputs: dict):
    import torch
    from safetensors.torch import load_file
    from transformers import (
        AutoProcessor,
        Qwen3ASRConfig,
        Qwen3ASREncoderConfig,
        Qwen3ASRForConditionalGeneration,
        Qwen3Config,
    )

    started = time.time()
    model_dir = ROOT / req["model_dir"]
    raw_config = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    if "thinker_config" in raw_config:
        # Le checkpoint officiel imbrique la config sous thinker_config et nomme
        # le sous-modele audio qwen3_asr_audio_encoder ; la classe transformers
        # attend la config plate qwen3_asr_encoder.  On reconstruit la config
        # plate sans toucher aux poids.
        thinker = dict(raw_config["thinker_config"])
        audio_raw = {k: v for k, v in thinker["audio_config"].items() if k not in ("model_type", "architectures")}
        text_raw = {k: v for k, v in thinker["text_config"].items() if k not in ("model_type", "architectures")}
        audio_fields = set(Qwen3ASREncoderConfig.__dataclass_fields__)
        text_fields = set(Qwen3Config.__dataclass_fields__)
        config = Qwen3ASRConfig(
            audio_config=Qwen3ASREncoderConfig(**{k: v for k, v in audio_raw.items() if k in audio_fields}),
            text_config=Qwen3Config(**{k: v for k, v in text_raw.items() if k in text_fields}),
            audio_token_id=thinker["audio_token_id"],
            audio_start_token_id=thinker["audio_start_token_id"],
            audio_end_token_id=thinker["audio_end_token_id"],
            initializer_range=thinker.get("initializer_range", 0.02),
        )
    else:
        config = Qwen3ASRConfig.from_dict(raw_config)
    processor = AutoProcessor.from_pretrained(str(model_dir), local_files_only=True)
    model = Qwen3ASRForConditionalGeneration(config).eval()
    index_path = model_dir / "model.safetensors.index.json"
    state = {}
    if index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))
        shards = sorted(set(index["weight_map"].values()))
    else:
        shards = [p.name for p in sorted(model_dir.glob("*.safetensors"))]
    for shard in shards:
        state.update(load_file(str(model_dir / shard), device="cpu"))
    mapped = _remap_qwen3_asr(state)
    incompatible = model.load_state_dict(mapped, strict=False)
    load_info = {
        "cles_renommees": "thinker.* -> model.language_model.* / model.audio_tower.* / lm_head.*",
        "manquantes": len(incompatible.missing_keys),
        "inattendues": len(incompatible.unexpected_keys),
        "exemples_manquantes": list(incompatible.missing_keys[:10]),
        "exemples_inattendues": list(incompatible.unexpected_keys[:10]),
    }
    del state, mapped
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    pad_kwargs = {}
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"audio": entree}
        audio_path = Path(entree["audio"])
        if not audio_path.is_absolute():
            audio_path = ROOT / audio_path
        samples = _read_audio_16k(audio_path)
        messages = [{"role": "user", "content": [{"type": "audio", "audio": samples}]}]
        prompt = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        batch = processor(
            text=prompt, audio=samples, sampling_rate=16000, return_tensors="pt"
        )
        with torch.no_grad():
            out = model.generate(**batch, max_new_tokens=128, do_sample=False)
        raw = processor.batch_decode(out, skip_special_tokens=True)
        raw_text = raw[0] if isinstance(raw, (list, tuple)) and raw else str(raw)
        text = raw_text
        try:
            parsed = processor.decode(out, return_format="transcription_only")
            if isinstance(parsed, (list, tuple)):
                parsed = parsed[0] if parsed else ""
            if isinstance(parsed, str) and parsed.strip():
                text = parsed
        except Exception:
            pass
        if "<asr_text>" in text:
            text = text.split("<asr_text>", 1)[1]
        text = text.strip()
        outputs[name] = {
            "audio": entree["audio"],
            "texte": text,
            "brut": raw_text[:600],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
        "chargement_poids": load_info,
    }


HANDLERS = {
    "gguf_chat": run_gguf_chat,
    "text_embed": run_text_embed,
    "image_embed": run_image_embed,
    "image_depth_full": run_image_depth_full,
    "image_segment_point": run_image_segment_point,
    "audio_parakeet": run_audio_parakeet,
    "audio_qwen3_asr": run_audio_qwen3_asr,
}


def main() -> int:
    request = json.loads(sys.stdin.read())
    kind = request.get("kind")
    started = time.time()
    response = {"schema": SCHEMA, "ok": False, "kind": kind}
    try:
        handler = HANDLERS.get(kind)
        if handler is None:
            raise ValueError(f"type de worker inconnu : {kind}")
        req = dict(request)
        if req.get("model_dir"):
            req["model_dir"] = str(ROOT / request["model_dir"])
        outputs, runtime = handler(req, request["inputs"])
        runtime["pic_memoire_mo"] = _peak_rss_mb()
        response.update(
            {
                "ok": True,
                "sorties": outputs,
                "runtime": runtime,
                "duree_s": round(time.time() - started, 2),
                "pic_memoire_mo": runtime.get("pic_memoire_mo"),
            }
        )
    except Exception as exc:  # noqa: BLE001 - le parent enregistre la cause
        response.update(
            {
                "ok": False,
                "erreur": {"type": type(exc).__name__, "message": str(exc)[:900]},
                "duree_s": round(time.time() - started, 2),
                "pic_memoire_mo": _peak_rss_mb(),
            }
        )
    print("S60_RESULT " + json.dumps(response, ensure_ascii=False))
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
