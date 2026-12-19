#!/usr/bin/env python3
"""S54 — isolated worker for one declared organ.

The orchestrator (s54_system.py) never imports torch, transformers, llama_cpp or
onnxruntime.  Each call spawns this script in a subprocess, sends one JSON
request on stdin, and reads one JSON result on stdout (prefix S54_RESULT).
The worker only reads the declared model directory and its test inputs.  It
writes no file.  Network is disabled by the offline environment variables set
before transformers is imported.
"""

from __future__ import annotations

import io
import json
import math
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
PAROLE_WAV = ROOT / "archive" / "supprime-2026-12-13" / "avatar" / "static" / "samples" / "01_jf_tebukuro.wav"
IMAGE_SIZE = (320, 240)


def _image_from_spec(spec: str):
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np

    if spec == "synthetic:formes":
        width, height = IMAGE_SIZE
        rng = np.random.default_rng(5400)
        base = np.zeros((height, width, 3), dtype=np.float32)
        base[:, :, 0] = 120.0 + np.linspace(0.0, 40.0, height)[:, None]
        base[:, :, 1] = 110.0 + np.linspace(0.0, 30.0, width)[None, :]
        base[:, :, 2] = 100.0
        image = Image.fromarray(np.clip(base, 0, 255).astype("uint8"))
        draw = ImageDraw.Draw(image)
        draw.rectangle([70, 50, 190, 170], fill=(150, 90, 50))
        draw.ellipse([200, 70, 290, 160], fill=(60, 110, 180))
        draw.polygon([(60, 210), (140, 190), (110, 225)], fill=(70, 150, 80))
        noisy = np.asarray(image, dtype=np.float32) + rng.normal(0.0, 2.0, (height, width, 3))
        return Image.fromarray(np.clip(noisy, 0, 255).astype("uint8"))
    if spec == "synthetic:flou":
        return _image_from_spec("synthetic:formes").filter(ImageFilter.GaussianBlur(radius=12))
    if spec == "synthetic:noir":
        return Image.new("RGB", IMAGE_SIZE, (0, 0, 0))
    path = Path(spec)
    if not path.is_absolute():
        path = ROOT / path
    return Image.open(path).convert("RGB")


def _read_wav(path: Path):
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples.astype(np.float32), rate


def _audio_from_spec(spec: str):
    import numpy as np

    if spec == "parole":
        return _read_wav(PAROLE_WAV)
    if spec == "silence":
        return np.zeros(16000 * 3, dtype=np.float32), 16000
    path = Path(spec)
    if not path.is_absolute():
        path = ROOT / path
    return _read_wav(path)


def _resample(samples, rate: int, target: int):
    import numpy as np

    if rate == target:
        return samples.astype(np.float32)
    count = int(round(len(samples) * target / rate))
    if count <= 0:
        return np.zeros(1, dtype=np.float32)
    return np.interp(np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples).astype(np.float32)


def _round_list(values, digits: int = 6):
    return [round(float(value), digits) for value in values]


def _norm_vector(vector):
    norm = float(vector.norm())
    if norm > 1e-12:
        vector = vector / norm
    return vector


# --------------------------------------------------------------------------
# Handlers.  Each loads one model once and runs every requested input.
# --------------------------------------------------------------------------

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
        max_tokens = int(entree.get("max_tokens", 32))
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
    }


def run_text_embed(req: dict, inputs: dict):
    import torch
    from transformers import AutoModel, AutoTokenizer

    started = time.time()
    model_dir = req["model_dir"]
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModel.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    load_s = time.time() - started
    outputs = {}
    started = time.time()

    def embed(texts):
        batch = tokenizer(texts, padding=True, truncation=True, max_length=64, return_tensors="pt")
        with torch.no_grad():
            result = model(**batch)
        hidden = result.last_hidden_state.float()
        mask = batch.attention_mask.unsqueeze(-1).float()
        vectors = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1.0)
        vectors = vectors / vectors.norm(dim=-1, keepdim=True).clamp(min=1e-9)
        return vectors

    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"textes": [entree]}
        texts = entree["textes"]
        vectors = embed(texts)
        outputs[name] = {
            "textes": texts,
            "dim": int(vectors.shape[1]),
            "vecteurs": [[round(float(x), 6) for x in row] for row in vectors],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_image_embed(req: dict, inputs: dict):
    import torch
    from transformers import AutoImageProcessor, AutoModel

    started = time.time()
    model_dir = req["model_dir"]
    model = AutoModel.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    processor = AutoImageProcessor.from_pretrained(model_dir, local_files_only=True)
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"image": entree}
        image = _image_from_spec(entree["image"])
        batch = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            result = model(**batch)
        vector = _norm_vector(result.last_hidden_state[0, 0].float())
        outputs[name] = {
            "image": entree["image"],
            "dim": int(vector.shape[0]),
            "vecteur": [round(float(x), 6) for x in vector],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_image_depth(req: dict, inputs: dict):
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    started = time.time()
    model_dir = req["model_dir"]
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
        image = _image_from_spec(entree["image"])
        batch = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            result = model(**batch)
        depth = result.predicted_depth.float()
        grid = torch.nn.functional.adaptive_avg_pool2d(depth[:, None], (8, 8))[0, 0]
        outputs[name] = {
            "image": entree["image"],
            "forme": list(depth.shape),
            "moyenne": round(float(depth.mean()), 4),
            "ecart_type": round(float(depth.std()), 4),
            "grille": [[round(float(x), 4) for x in row] for row in grid],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_image_detect(req: dict, inputs: dict):
    import numpy as np
    import torch
    from transformers import RfDetrForObjectDetection

    started = time.time()
    model_dir = req["model_dir"]
    model = RfDetrForObjectDetection.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    preprocessor = json.loads((Path(model_dir) / "preprocessor_config.json").read_text(encoding="utf-8"))
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    dtype = next(model.parameters()).dtype
    mean = np.asarray(preprocessor.get("image_mean", [0.485, 0.456, 0.406]), dtype=np.float32)
    std = np.asarray(preprocessor.get("image_std", [0.229, 0.224, 0.225]), dtype=np.float32)
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"image": entree}
        image = _image_from_spec(entree["image"])
        size = preprocessor.get("size", {})
        if isinstance(size, dict):
            width = int(size.get("width", 560))
            height = int(size.get("height", 560))
        else:
            width = height = int(size or 560)
        pixels = np.asarray(image.resize((width, height)), dtype=np.float32) / 255.0
        pixels = (pixels - mean) / std
        pixel_values = torch.from_numpy(pixels).permute(2, 0, 1)[None].to(dtype)
        pixel_mask = torch.ones((1, height, width), dtype=torch.long)
        with torch.no_grad():
            result = model(pixel_values=pixel_values, pixel_mask=pixel_mask)
        scores = result.logits.sigmoid()[0].max(dim=-1).values
        top = torch.topk(scores, k=min(3, scores.numel()))
        boxes = [
            {"score": round(float(score), 4), "boite": _round_list(result.pred_boxes[0, index].tolist(), 4)}
            for score, index in zip(top.values.tolist(), top.indices.tolist())
        ]
        outputs[name] = {
            "image": entree["image"],
            "requetes": int(result.logits.shape[1]),
            "classes": int(result.logits.shape[2]),
            "score_max": round(float(top.values[0]), 4),
            "detections_sup_0_5": int((scores > 0.5).sum()),
            "boites_top": boxes,
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_image_segment(req: dict, inputs: dict):
    import numpy as np
    import torch
    from PIL import Image
    from transformers import Sam2Model

    started = time.time()
    model_dir = req["model_dir"]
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
        image = _image_from_spec(entree["image"])
        resized = image.resize((1024, 1024), Image.BILINEAR)
        pixels = (np.asarray(resized, dtype=np.float32) / 255.0 - mean) / std
        pixel_values = torch.from_numpy(pixels).permute(2, 0, 1)[None].to(dtype)
        points = torch.tensor([[[[512.0, 512.0]]]], dtype=torch.float32)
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


def run_image_text(req: dict, inputs: dict):
    import torch
    from transformers import AutoModel, AutoProcessor

    started = time.time()
    model_dir = req["model_dir"]
    model = AutoModel.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        image = _image_from_spec(entree["image"])
        texts = list(entree["textes"])
        batch = processor(text=texts, images=image, padding=True, return_tensors="pt")
        with torch.no_grad():
            result = model(**batch)
        logits = [round(float(x), 3) for x in result.logits_per_image[0].tolist()]
        outputs[name] = {
            "image": entree["image"],
            "textes": texts,
            "logits": logits,
            "meilleur": texts[max(range(len(logits)), key=lambda i: logits[i])],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_audio_vad(req: dict, inputs: dict):
    import numpy as np
    import onnxruntime as ort

    started = time.time()
    model_path = Path(req["model_dir"]) / "onnx" / "model.onnx"
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"audio": entree}
        samples, rate = _audio_from_spec(entree["audio"])
        samples16 = _resample(samples, rate, 16000)
        state = np.zeros((2, 1, 128), dtype=np.float32)
        probabilities = []
        for offset in range(0, max(0, len(samples16) - 511), 512):
            chunk = samples16[offset : offset + 512][None, :].astype(np.float32)
            output, state = session.run(
                None,
                {"input": chunk, "state": state, "sr": np.asarray(16000, dtype=np.int64)},
            )
            probabilities.append(float(output.reshape(-1)[0]))
        probabilities = probabilities or [0.0]
        outputs[name] = {
            "audio": entree["audio"],
            "prob_max": round(max(probabilities), 4),
            "prob_moyenne": round(float(np.mean(probabilities)), 4),
            "trames": len(probabilities),
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(session).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_audio_text(req: dict, inputs: dict):
    import torch
    from transformers import AutoProcessor, ClapModel

    started = time.time()
    model_dir = req["model_dir"]
    model = ClapModel.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        labels = list(entree["labels"])
        samples, rate = _audio_from_spec(entree["audio"])
        samples48 = _resample(samples, rate, 48000)
        batch = processor(
            text=labels, audio=samples48, sampling_rate=48000, return_tensors="pt", padding=True
        )
        with torch.no_grad():
            result = model(**batch)
        logits = [round(float(x), 3) for x in result.logits_per_audio[0].tolist()]
        outputs[name] = {
            "audio": entree["audio"],
            "labels": labels,
            "logits": logits,
            "meilleur": labels[max(range(len(logits)), key=lambda i: logits[i])],
        }
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


def run_audio_parakeet(req: dict, inputs: dict):
    import torch
    from transformers import AutoModelForTDT, AutoProcessor

    started = time.time()
    model_dir = req["model_dir"]
    model = AutoModelForTDT.from_pretrained(
        model_dir, local_files_only=True, torch_dtype="auto", use_kernels=False
    ).eval()
    processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
    load_s = time.time() - started
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"audio": entree}
        samples, rate = _audio_from_spec(entree["audio"])
        samples16 = _resample(samples, rate, 16000)
        batch = processor(samples16, sampling_rate=16000, return_tensors="pt")
        with torch.no_grad():
            generated = model.generate(**batch, return_dict_in_generate=True)
        decoded = processor.decode(generated.sequences, skip_special_tokens=True)
        if isinstance(decoded, (list, tuple)):
            decoded = decoded[0] if decoded else ""
        outputs[name] = {"audio": entree["audio"], "texte": str(decoded).strip()}
    calc_s = time.time() - started
    return outputs, {
        "classe": type(model).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
    }


HANDLERS = {
    "gguf_chat": run_gguf_chat,
    "text_embed": run_text_embed,
    "image_embed": run_image_embed,
    "image_depth": run_image_depth,
    "image_detect": run_image_detect,
    "image_segment": run_image_segment,
    "image_text": run_image_text,
    "audio_vad": run_audio_vad,
    "audio_text": run_audio_text,
    "audio_parakeet": run_audio_parakeet,
}


def main() -> int:
    request = json.loads(sys.stdin.read())
    kind = request.get("kind")
    started = time.time()
    response = {"schema": "numenia.s54.worker/1", "ok": False, "kind": kind}
    try:
        handler = HANDLERS.get(kind)
        if handler is None:
            raise ValueError(f"type de worker inconnu : {kind}")
        req = dict(request)
        if req.get("model_dir"):
            req["model_dir"] = str(ROOT / request["model_dir"])
        outputs, runtime = handler(req, request["inputs"])
        response.update(
            {
                "ok": True,
                "sorties": outputs,
                "runtime": runtime,
                "duree_s": round(time.time() - started, 2),
            }
        )
    except Exception as exc:  # noqa: BLE001 - the orchestrator records the cause
        response.update(
            {
                "ok": False,
                "erreur": {"type": type(exc).__name__, "message": str(exc)[:700]},
                "duree_s": round(time.time() - started, 2),
            }
        )
    print("S54_RESULT " + json.dumps(response, ensure_ascii=False))
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
