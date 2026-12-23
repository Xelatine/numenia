#!/usr/bin/env python3
"""S62 — worker isole GGUF avec pre-traitement de la reflexion (100 % hors ligne).

Types :
  gguf_chat  texte : mode chat / completion / template
             preprocess : none | no_think | template_no_thinking | template_think
             Le template de chat est lu dans le GGUF (tokenizer.chat_template)
             et rendu localement avec jinja2 ; enable_thinking=False ferme le
             bloc de reflexion (reparation mesuree, pas declaree).

Un sous-processus par appel, aucun reseau, aucune ecriture, un seul JSON
prefixe S62_RESULT sur stdout.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "numenia.s62.worker/1"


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
            if fn(kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return round(float(pmc.PeakWorkingSetSize) / (1024.0 * 1024.0), 1)
        return None
    except Exception:
        return None


def _lire_metadonnees(chemin: Path) -> dict:
    """Lit l'integralite des metadonnees GGUF (clairs, sans tableaux geants)."""
    sys.path.insert(0, str(ROOT))
    from mycelia.gguf_reader import read_inventory

    md, tens = read_inventory(chemin)
    propre = {}
    for k, v in md.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            propre[k] = v
        else:
            propre[k] = f"<{type(v).__name__} de {len(v) if hasattr(v, '__len__') else '?'} elements>"
    return {"metadonnees": propre, "n_tenseurs": len(tens)}


def _stops_pour(meta: dict) -> list[str]:
    stops = []
    for key in ("tokenizer.ggml.eos_token", "tokenizer.ggml.eot_token", "tokenizer.ggml.end_of_turn_token"):
        v = meta.get(key)
        if isinstance(v, str) and v and v not in stops:
            stops.append(v)
    arch = str(meta.get("general.architecture") or "")
    for s in ("<|im_end|>", "<|endoftext|>", "<turn|>", "<end_of_turn>", "</s>"):
        if s not in stops:
            stops.append(s)
    return stops


def run_gguf_chat(req: dict, inputs: dict):
    import jinja2
    from llama_cpp import Llama

    started = time.time()
    path = ROOT / req["modele"]
    n_ctx = int(req.get("n_ctx", 2048))
    llm = Llama(
        model_path=str(path),
        n_ctx=n_ctx,
        n_batch=128,
        n_gpu_layers=0,
        verbose=False,
        seed=int(req.get("seed", 0)),
    )
    load_s = time.time() - started
    meta = _lire_metadonnees(path)
    md = meta["metadonnees"]
    tpl_src = md.get("tokenizer.chat_template") if isinstance(md.get("tokenizer.chat_template"), str) else None
    stops = _stops_pour(md)
    mode = req.get("mode", "chat")
    preprocess = req.get("preprocess", "none")
    template = None
    if tpl_src:
        try:
            template = jinja2.Environment(trim_blocks=True, lstrip_blocks=True).from_string(tpl_src)
        except Exception:
            template = None
    outputs = {}
    started = time.time()
    for name, entree in inputs.items():
        if isinstance(entree, str):
            entree = {"prompt": entree}
        prompt = str(entree["prompt"])
        max_tokens = int(entree.get("max_tokens", 128))
        temperature = float(entree.get("temperature", req.get("temperature", 0.0)))
        seed = int(entree.get("seed", req.get("seed", 0)))
        fin = None
        texte = ""
        brut = ""
        n_prompt_tokens = None
        hors_contexte = False
        erreur = None
        try:
            if preprocess in ("template_no_thinking", "template_think") or mode == "template":
                if template is None:
                    raise ValueError("aucun tokenizer.chat_template lisible dans le GGUF")
                rendu = template.render(
                    messages=[{"role": "user", "content": prompt}],
                    add_generation_prompt=True,
                    enable_thinking=(preprocess == "template_think"),
                    bos_token="",
                    eos_token="",
                )
                n_prompt_tokens = len(llm.tokenize(rendu.encode("utf-8"), add_bos=False))
                result = llm.create_completion(
                    prompt=rendu,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stop=stops,
                    seed=seed,
                )
                choice = result["choices"][0]
                brut = choice["text"]
                fin = choice.get("finish_reason")
            elif mode == "chat":
                p = prompt + " /no_think" if preprocess == "no_think" else prompt
                n_prompt_tokens = len(llm.tokenize(p.encode("utf-8"), add_bos=True))
                result = llm.create_chat_completion(
                    messages=[{"role": "user", "content": p}],
                    max_tokens=max_tokens,
                    temperature=temperature,
                    seed=seed,
                )
                choice = result["choices"][0]
                message = choice.get("message") or {}
                brut = str(message.get("content") or "")
                fin = choice.get("finish_reason")
            else:
                n_prompt_tokens = len(llm.tokenize(prompt.encode("utf-8"), add_bos=True))
                result = llm.create_completion(
                    prompt=prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stop=entree.get("stop", ["\n"]),
                    seed=seed,
                )
                choice = result["choices"][0]
                brut = choice["text"]
                fin = choice.get("finish_reason")
            texte = brut.strip()
            for s in stops:
                if s and s in texte:
                    texte = texte.split(s)[0].strip()
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            if "exceed" in msg.lower() or "context" in msg.lower():
                hors_contexte = True
                fin = "context"
                erreur = msg[:300]
            else:
                fin = "error"
                erreur = f"{type(exc).__name__}: {msg[:300]}"
        outputs[name] = {
            "texte": texte,
            "brut": brut[:1200],
            "mode": "template" if preprocess in ("template_no_thinking", "template_think") or mode == "template" else mode,
            "preprocess": preprocess,
            "finish_reason": fin,
            "truncated": bool(fin == "length"),
            "hors_contexte": bool(hors_contexte),
            "n_prompt_tokens": n_prompt_tokens,
            "erreur": erreur,
        }
    calc_s = time.time() - started
    architecture = str(md.get("general.architecture") or "")
    contexte_declare = None
    for k, v in md.items():
        if k.endswith(".context_length") and isinstance(v, int):
            contexte_declare = v
            break
    return outputs, {
        "classe": type(llm).__name__,
        "chargement_s": round(load_s, 2),
        "calcul_s": round(calc_s, 2),
        "appareil": "cpu",
        "n_ctx": n_ctx,
        "modele": req.get("modele"),
        "preprocess": preprocess,
        "architecture": architecture,
        "contexte_declare": contexte_declare,
        "chat_template_present": bool(tpl_src),
        "chat_template_sha256": __import__("hashlib").sha256(tpl_src.encode("utf-8")).hexdigest() if tpl_src else None,
        "eos": [md.get("tokenizer.ggml.eos_token_id"), md.get("tokenizer.ggml.eos_token")],
        "n_metadonnees": len(md),
        "n_tenseurs": meta["n_tenseurs"],
        "metadonnees": md,
    }


def main() -> int:
    request = json.loads(sys.stdin.read())
    kind = request.get("kind")
    started = time.time()
    response = {"schema": SCHEMA, "ok": False, "kind": kind}
    try:
        if kind == "gguf_chat":
            outputs, runtime = run_gguf_chat(request, request["inputs"])
        else:
            raise ValueError(f"type de worker inconnu : {kind}")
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
    except Exception as exc:  # noqa: BLE001
        response.update(
            {
                "ok": False,
                "erreur": {"type": type(exc).__name__, "message": str(exc)[:900]},
                "duree_s": round(time.time() - started, 2),
                "pic_memoire_mo": _peak_rss_mb(),
            }
        )
    print("S62_RESULT " + json.dumps(response, ensure_ascii=False))
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
