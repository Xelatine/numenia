#!/usr/bin/env python3
"""S61 — agent dissecteur : toute IA deposee devient une fiche d'organe.

Entrees acceptees : dossier de poids local (safetensors/gguf/onnx/pytorch),
manifeste JSON decrivant l'IA, ou modele deja telecharge du catalogue S50/S51/S52.
Aucun telechargement : l'operateur depose, l'agent lit les en-tetes, sonde avec
des entrees neutres quand un runtime local existe, et publie la fiche.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s61_dissect.py --chemin models/inbox/exemple.json
    .venv/Scripts/python.exe scripts/s61_dissect.py --chemin data/models/s50/qwen3-4b --id s50/qwen3-4b
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402

WEIGHT_EXT = {".gguf", ".safetensors", ".pt", ".pth", ".bin", ".onnx", ".ckpt", ".npz", ".h5", ".msgpack", ".sft", ".nemo"}
NC_PATTERNS = [
    r"cc[- ]by[- ]nc",
    r"non[- ]?commercial",
    r"noncommercial",
    r"nvidia[- ]oneway[- ]noncommercial",
    r"coqui[- ]cpml",
    r"research only",
    r"recherche uniquement",
    r"cc[- ]by[- ]nc[- ]sa",
]
PERMISSIVE_KEYS = ("apache", "mit", "bsd", "openrail", "llama3", "llama-3", "gemma", "cc-by-4", "cc-by-sa-4", "mpl", "isc", "unlicense", "nvidia open model")

CAPACITE_PAR_DOMAINE = {
    "langage": "texte.generer",
    "code": "code.generer",
    "securite": "securite.filtrer",
    "vlm": "vlm.decrire",
    "vision": "image.analyser",
    "vision-3d": "image.profondeur",
    "voix": "audio.transcription",
    "audio": "audio.analyser",
    "embodied": "action.policy",
    "temps": "temps.prevoir",
    "memoire": "texte.generer",
}


def _s53():
    import s53_dissect  # type: ignore

    return s53_dissect


def resoudre_entree(chemin) -> dict:
    """Trouve le dossier de poids et le manifeste decrivant l'IA."""
    p = Path(chemin)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise SystemExit(f"chemin introuvable : {C.rel(p)}")
    if p.is_file() and p.suffix.lower() == ".json":
        man = C.load_json(p, {}) or {}
        dossier_rel = man.get("dossier") or man.get("chemin") or man.get("path")
        if dossier_rel:
            dossier = Path(dossier_rel)
            if not dossier.is_absolute():
                dossier = ROOT / dossier
        elif (p.parent / "manifest.json").exists() and p.name != "manifest.json":
            dossier = p.parent
        else:
            dossier = p.parent
        return {"manifeste": man, "manifeste_path": p, "dossier": dossier, "entree": C.rel(p)}
    if p.is_file():
        return {"manifeste": {}, "manifeste_path": None, "dossier": p.parent, "entree": C.rel(p)}
    man_path = p / "manifest.json"
    man = C.load_json(man_path, {}) or {}
    return {"manifeste": man, "manifeste_path": man_path if man_path.exists() else None, "dossier": p, "entree": C.rel(p)}


def lister_poids(dossier: Path) -> list[Path]:
    out = []
    for p in sorted(dossier.rglob("*")):
        if p.is_file() and p.suffix.lower() in WEIGHT_EXT:
            out.append(p)
    return out


def _lire_gguf_entete(chemin: Path):
    s53 = _s53()
    import struct

    with chemin.open("rb") as fh:
        magic, version, n_tensors, n_kv = struct.unpack("<4sIQQ", s53.read_exact(fh, 24))
        if magic != b"GGUF":
            raise ValueError("pas un GGUF")
        kv = {}
        for _ in range(n_kv):
            key = s53._read_str(fh)
            t = struct.unpack("<I", s53.read_exact(fh, 4))[0]
            kv[key] = s53._read_value(fh, t)
        tenseurs = []
        params = 0
        quants = {}
        for _ in range(n_tensors):
            name = s53._read_str(fh)
            nd = struct.unpack("<I", s53.read_exact(fh, 4))[0]
            dims = list(struct.unpack(f"<{nd}Q", s53.read_exact(fh, 8 * nd)))
            gtype, _off = struct.unpack("<IQ", s53.read_exact(fh, 12))
            n = 1
            for d in dims:
                n *= d
            params += n
            q = s53.GGUF_TYPE_NAMES.get(gtype, f"type{gtype}")
            quants[q] = quants.get(q, 0) + 1
            tenseurs.append({"name": name, "shape": dims, "type": q, "parametres": n})
    return kv, tenseurs, params, quants


def _lire_safetensors_entete(chemin: Path):
    import struct

    with chemin.open("rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        if n > 200_000_000:
            raise ValueError("en-tete safetensors trop grand")
        header = json.loads(fh.read(n).decode("utf-8"))
    tenseurs = []
    params = 0
    dtypes = {}
    for name, info in header.items():
        if name == "__metadata__":
            continue
        shp = info.get("shape") or []
        k = 1
        for d in shp:
            k *= d
        params += k
        dt = str(info.get("dtype", "?"))
        dtypes[dt] = dtypes.get(dt, 0) + 1
        tenseurs.append({"name": name, "shape": shp, "type": dt, "parametres": k})
    return header.get("__metadata__") or {}, tenseurs, params, dtypes


def anatomie(dossier: Path, domaine: str = "") -> dict:
    s53 = _s53()
    poids = lister_poids(dossier)
    formats = sorted({p.suffix.lower().lstrip(".") for p in poids})
    poids_octets = sum(p.stat().st_size for p in poids)
    params = None
    quants = {}
    tenseurs = []
    arch = None
    meta = {}
    configs = s53.extract_config(dossier) if dossier.exists() else []
    tokenizer = s53.extract_tokenizer(dossier) if dossier.exists() else {}
    erreurs = []
    for p in poids:
        try:
            if p.suffix.lower() == ".gguf":
                kv, tens, par, q = _lire_gguf_entete(p)
                meta = {**meta, **{k: v for k, v in kv.items() if not isinstance(v, dict)}}
                arch = arch or (kv.get("general.architecture") if isinstance(kv.get("general.architecture"), str) else None)
                if tenseurs == []:
                    tenseurs = tens
                params = (params or 0) + par
                for k, v in q.items():
                    quants[k] = quants.get(k, 0) + v
            elif p.suffix.lower() == ".safetensors":
                md, tens, par, q = _lire_safetensors_entete(p)
                if tenseurs == []:
                    tenseurs = tens
                params = (params or 0) + par
                for k, v in q.items():
                    quants[k] = quants.get(k, 0) + v
            else:
                continue
        except Exception as exc:  # noqa: BLE001
            erreurs.append({"fichier": C.rel(p), "erreur": f"{type(exc).__name__}: {exc}"})
    cfg = next((c for c in configs if c.get("path") == "config.json"), None)
    if cfg is None and configs:
        cfg = configs[0]
    family = "autre"
    mods = []
    if dossier.exists():
        slug = dossier.name
        e = {
            "slug": slug,
            "domain": domaine or None,
            "arch_gguf": arch,
            "primary_config": cfg or {},
            "gguf_main": {"meta": meta},
            "lot": "s61",
        }
        try:
            family = s53.classify(domaine or "", " ".join(str(x or "") for x in (slug, arch, (cfg or {}).get("model_type"), (cfg or {}).get("class_name"))).lower(), e)
        except Exception:
            family = "autre"
    return {
        "formats": formats,
        "poids_octets": poids_octets,
        "params": params,
        "quants": quants,
        "quantifiable": _quantifiable(formats, quants),
        "architecture": arch or (cfg or {}).get("model_type") or ((cfg or {}).get("class_name") if not isinstance((cfg or {}).get("class_name"), list) else ((cfg or {}).get("class_name") or [None])[0]),
        "famille": family,
        "configs": [{k: c.get(k) for k in ("path", "model_type", "class_name", "layers", "hidden", "heads", "vocab", "context")} for c in configs[:4]],
        "tokenizer": {k: tokenizer.get(k) for k in ("model", "vocab", "class", "files") if tokenizer.get(k) is not None},
        "meta_extraite": {k: meta[k] for k in list(meta)[:40] if k.startswith(("general.", "llama.", "qwen", "gemma", "clip."))},
        "tenseurs_lus": len(tenseurs),
        "erreurs_lecture": erreurs,
        "configs_brutes": configs,
        "tokenizer_brut": tokenizer,
    }


def _quantifiable(formats, quants) -> str:
    if "gguf" in formats and quants:
        top = max(quants, key=quants.get)
        return f"deja quantifie ({top})"
    if "safetensors" in formats:
        return "convertible GGUF/quantification possible (outil externe non installe, non fait ici)"
    if "onnx" in formats:
        return "quantification ONNX possible (non faite ici)"
    if any(f in formats for f in ("pt", "pth", "ckpt", "bin")):
        return "poids PyTorch non convertis (necessite le code du modele)"
    return "non determine"


def licence(dossier: Path, manifeste: dict, configs_brutes: list[dict]) -> dict:
    declaree = manifeste.get("license") or manifeste.get("licence")
    source = manifeste.get("license_source") or ("manifeste" if declaree else None)
    if not declaree:
        for c in configs_brutes:
            for k in ("license", "licence"):
                if isinstance(c.get(k), str):
                    declaree = c[k]
                    source = c.get("path")
                    break
            if declaree:
                break
    extraits = []
    textes = []
    for p in sorted(dossier.glob("*")) if dossier.exists() else []:
        if p.is_file() and p.name.lower() in {"readme.md", "license", "licence", "license.txt", "licence.txt"} and p.stat().st_size < 4_000_000:
            try:
                textes.append((p.name, p.read_text(encoding="utf-8", errors="replace")[:200_000]))
            except Exception:
                pass
    spdx = str(declaree or "").strip().lower()
    nc = False
    raisons = []
    hay = " ".join([spdx] + [t for _n, t in textes]).lower()
    if spdx:
        for pat in NC_PATTERNS:
            if re.search(pat, spdx):
                nc = True
                raisons.append(f"licence declaree non commerciale : {declaree}")
                break
    for nom, txt in textes:
        low = txt.lower()
        for pat in (r"cc[- ]by[- ]nc", r"non[- ]?commercial", r"noncommercial", r"nvidia oneway noncommercial", r"coqui cpml"):
            m = re.search(pat, low)
            if m:
                # Le mot « non commercial » dans un README n'est retenu que si la licence declaree ne dit pas permissive.
                if not spdx or not any(k in spdx for k in PERMISSIVE_KEYS) or pat.startswith(("nvidia oneway", "coqui")):
                    nc = True
                    extraits.append({"fichier": nom, "motif": pat})
    if not declaree and extraits:
        declaree = "non commerciale (detectee dans les fichiers)"
    permissive = bool(spdx and any(k in spdx for k in PERMISSIVE_KEYS)) and not nc
    if spdx and re.search(r"\b(mit|apache[- ]2|bsd[- ]3|isc|mpl[- ]2|unlicense)\b", spdx):
        permissive = True
    return {
        "declaree": declaree,
        "source": source,
        "non_commerciale": bool(nc),
        "permissive": bool(permissive),
        "extraits": extraits[:5],
        "greffe_autorisee": bool(permissive and not nc),
        "regle": "licence non commerciale ou inconnue = refus de greffe publie",
    }


def modalites(domaine: str, famille: str, capacite: str, formats: list[str]) -> tuple[list[str], list[str]]:
    fam = (famille or "").lower()
    if "stt" in fam or "vad" in fam or capacite == "audio.transcription":
        return ["audio"], ["texte"]
    if "tts" in fam or "diffusion audio" in fam or "audio" == domaine and "tts" in fam:
        return ["texte"], ["audio"]
    if "profondeur" in fam or "vision-3d" == domaine:
        return ["image"], ["profondeur"]
    if "segmentation" in fam:
        return ["image"], ["masque"]
    if "detection" in fam:
        return ["image"], ["detections"]
    if "encodeur vision" in fam or "image-texte" in fam or "encodeur audio" in fam:
        if "audio" in famille.lower():
            return ["audio"], ["vecteur"]
        return ["image"], ["vecteur"]
    if "encodeur de texte" in fam:
        return ["texte"], ["vecteur"]
    if "vlm" in fam or "vision" in domaine or "image" in domaine:
        return ["image", "texte"], ["texte"]
    if "vla" in fam or "politique" in fam or domaine == "embodied":
        return ["image", "texte", "etat"], ["action"]
    if domaine == "temps":
        return ["series"], ["series"]
    if domaine in ("langage", "code", "securite", "memoire") or "transformeur causal" in fam or formats:
        return ["texte"], ["texte"]
    return ["inconnue"], ["inconnue"]


def _capacite(domaine: str, famille: str, config: dict, dossier: Path) -> str:
    fam = (famille or "").lower()
    if "stt" in fam:
        return "audio.transcription"
    if "tts" in fam:
        return "audio.synthese"
    if "encodeur de texte" in fam:
        return "vecteur.texte"
    if "encodeur vision" in fam or "image-texte" in fam:
        return "vecteur.image"
    if "profondeur" in fam:
        return "image.profondeur"
    if "segmentation" in fam:
        return "image.segmentation"
    if "detection" in fam:
        return "image.detection"
    if "vad" in fam:
        return "audio.vad"
    if "diffusion" in fam:
        return "image.generer"
    if "vlm" in fam or domaine == "vlm":
        return "vlm.decrire"
    if "vla" in fam or "politique" in fam or domaine == "embodied":
        return "action.policy"
    if domaine == "code":
        return "code.generer"
    if domaine == "securite":
        return "securite.filtrer"
    if domaine == "temps":
        return "temps.prevoir"
    return CAPACITE_PAR_DOMAINE.get(domaine or "", "texte.generer")


def _sonde(fiche: dict, dossier: Path, spec: dict | None, faire_sonde: bool) -> dict:
    if not faire_sonde:
        return {"executee": False, "raison": "sonde non demandee"}
    cap = fiche["capacite"]
    formats = fiche["anatomie"]["formats"]
    if cap == "texte.generer" and "gguf" in formats:
        ggufs = sorted(dossier.glob("*.gguf"))
        if not ggufs:
            return {"executee": False, "raison": "aucun GGUF lisible"}
        # le modele principal = le plus gros GGUF non mmproj
        mains = [p for p in ggufs if "mmproj" not in p.name.lower()] or ggufs
        main = max(mains, key=lambda p: p.stat().st_size)
        sp = {"kind": "gguf_chat", "modele": C.rel(main), "mode": "chat"}
        prompt = "Bonjour. Dis en une phrase courte ce que tu sais faire."
        resp = C.charger_gguf_texte(sp, {"sonde": prompt}, max_tokens=32, timeout=900)
        ok = bool(resp.get("ok"))
        sortie = ((resp.get("sorties") or {}).get("sonde") or {}).get("texte", "") if ok else ""
        return {
            "executee": ok,
            "entree": "texte neutre : " + prompt,
            "sortie": sortie[:400],
            "tache_observee": "texte -> texte (reponse conversationnelle)" if ok and sortie else None,
            "duree_s": resp.get("duree_s"),
            "pic_memoire_mo": resp.get("pic_memoire_mo"),
            "erreur": None if ok else (resp.get("erreur") or {}).get("message"),
            "modele_sonde": C.rel(main),
        }
    # Sondes legeres pour les autres capacites quand un runtime local existe
    if cap in ("vecteur.texte", "vecteur.image", "image.profondeur", "image.segmentation", "audio.transcription"):
        mapping = {
            "vecteur.texte": ("text_embed", {"t": {"texte": "bonjour"}}),
            "vecteur.image": ("image_embed", {"i": {"image": "synthetic:formes"}}),
            "image.profondeur": ("image_depth_full", {"i": {"image": "synthetic:formes"}}),
            "image.segmentation": ("image_segment_point", {"i": {"image": "synthetic:formes", "point": [160, 120]}}),
            "audio.transcription": ("audio_parakeet", {"a": {"audio": str(C.S60 / "assets" / "audio" / "A01_propre.wav")}}),
        }
        kind, inputs = mapping[cap]
        sp = {"kind": kind, "model_dir": C.rel(dossier)}
        resp = C.call_s60_worker(sp, inputs, timeout=600)
        ok = bool(resp.get("ok"))
        sortie = ""
        if ok:
            first = next(iter((resp.get("sorties") or {}).values()), {})
            sortie = json.dumps(first, ensure_ascii=False)[:240]
        return {
            "executee": ok,
            "entree": "entree neutre (" + kind + ")",
            "sortie": sortie,
            "tache_observee": fiche["tache_probable"] if ok else None,
            "duree_s": resp.get("duree_s"),
            "pic_memoire_mo": resp.get("pic_memoire_mo"),
            "erreur": None if ok else (resp.get("erreur") or {}).get("message"),
        }
    return {
        "executee": False,
        "raison": f"aucun runtime local executable pour la capacite {cap} (formats {', '.join(formats) or 'aucun'})",
    }


def dependances(fiche: dict) -> dict:
    fam = fiche["anatomie"]["famille"].lower()
    cap = fiche["capacite"]
    deps = []
    if "gguf" in fiche["anatomie"]["formats"]:
        deps.append({"nom": "llama_cpp (runtime python local)", "disponible": bool(C.runtime_gguf().get("disponible"))})
    if "safetensors" in fiche["anatomie"]["formats"] or "pt" in fiche["anatomie"]["formats"] or "pth" in fiche["anatomie"]["formats"]:
        deps.append({"nom": "transformers + torch (venv)", "disponible": True})
    if "onnx" in fiche["anatomie"]["formats"]:
        deps.append({"nom": "onnxruntime (venv)", "disponible": bool(importlib.util.find_spec("onnxruntime"))})
    if cap == "audio.synthese":
        deps.append({"nom": "module kokoro (absent) ou classe Qwen3TTS (absente de transformers 5.27.1)", "disponible": False})
    if cap == "audio.transcription" and "gguf" in fiche["anatomie"]["formats"] and "safetensors" not in fiche["anatomie"]["formats"]:
        deps.append({"nom": "runtime GGUF audio (non installe)", "disponible": False})
    if "vlm" in fam:
        deps.append({"nom": "projecteur multimodal llama_cpp (non supporte par le runtime local)", "disponible": False})
    if "vla" in fam or "politique" in fam:
        deps.append({"nom": "runtime LeRobot (non installe)", "disponible": False})
    if not deps:
        deps.append({"nom": "aucune dependance declaree hors Python standard", "disponible": True})
    return {"dependances": deps, "toutes_disponibles": all(d["disponible"] for d in deps)}


def dessecter(chemin, identifiant: str | None = None, faire_sonde: bool = True, ecrire: bool = True) -> dict:
    res = resoudre_entree(chemin)
    dossier: Path = res["dossier"]
    man = res["manifeste"] or {}
    if not dossier.exists():
        raise SystemExit(f"dossier de poids introuvable : {C.rel(dossier)}")
    source_id = man.get("source_id") or man.get("id") or identifiant
    slug = identifiant or man.get("slug") or dossier.name
    if source_id:
        slug = source_id.replace("/", "__")
    dom = man.get("domain") or man.get("domaine") or ""
    ana = anatomie(dossier, dom)
    if not dom and ana["famille"] == "autre" and ana["formats"] and ana["architecture"]:
        dom = "langage"
        ana = anatomie(dossier, dom)
    fam = ana["famille"]
    cap = _capacite(dom, fam, ana, dossier)
    entree, sortie = modalites(dom, fam, cap, ana["formats"])
    lic = licence(dossier, man, ana.get("configs_brutes") or [])
    poids = lister_poids(dossier)
    fichiers = []
    for p in poids:
        fichiers.append({"path": C.rel(p), "bytes": p.stat().st_size, "sha256": C.sha256_file(p)})
    for p in sorted(dossier.glob("config.json"))[:1]:
        fichiers.append({"path": C.rel(p), "bytes": p.stat().st_size, "sha256": C.sha256_file(p)})
    man_sha = C.sha256_file(res["manifeste_path"]) if res.get("manifeste_path") and Path(res["manifeste_path"]).exists() else None
    empreinte = C.sha256_objet([f["sha256"] for f in fichiers if f["path"].endswith(tuple(WEIGHT_EXT))] + [man_sha])
    tache = {
        "texte.generer": "generation de texte (questions, reponses, calculs)",
        "code.generer": "generation de code",
        "securite.filtrer": "filtrage de securite",
        "vecteur.texte": "vecteur de texte (embeddings)",
        "vecteur.image": "vecteur d'image (embeddings)",
        "image.profondeur": "profondeur d'image (grille relative)",
        "image.segmentation": "segmentation d'image par point",
        "image.detection": "detection d'objets",
        "audio.transcription": "transcription audio -> texte",
        "audio.synthese": "synthese texte -> audio",
        "vlm.decrire": "description d'image par modele vision-langage",
        "action.policy": "politique d'action / robotique",
        "image.generer": "generation d'image (diffusion)",
        "temps.prevoir": "prevision de series temporelles",
    }.get(cap, "tache inconnue")
    fiche = {
        "schema": "numenia.s61.organe/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "id": slug,
        "source_id": source_id or man.get("id"),
        "entree": res["entree"],
        "manifeste": C.rel(res["manifeste_path"]) if res.get("manifeste_path") else None,
        "manifeste_sha256": man_sha,
        "dossier": C.rel(dossier),
        "empreinte_poids": empreinte,
        "role_catalogue": man.get("role"),
        "domaine_declare": dom or None,
        "licence": lic,
        "anatomie": {k: v for k, v in ana.items() if k not in ("configs_brutes", "tokenizer_brut")},
        "architecture_detectee": {
            "famille": fam,
            "architecture": ana["architecture"],
            "formats": ana["formats"],
            "parametres": ana["params"],
            "quantification": ana["quantifiable"],
            "taille_octets": ana["poids_octets"],
            "taille_go": round(ana["poids_octets"] / 1e9, 2),
            "couches": next((c.get("layers") for c in (ana.get("configs") or []) if c.get("layers")), None),
        },
        "modalites": {"entree": entree, "sortie": sortie},
        "capacite": cap,
        "tache_probable": tache,
        "tache_estimee_par": "anatomie + sonde",
        "budget_memoire": {
            "poids_go": round(ana["poids_octets"] / 1e9, 2),
            "memoire_travail_estimee_mo": round(ana["poids_octets"] / 1e6 * 1.25 + 250, 1),
            "regle": "1,25 x poids + 250 Mo (estimation avant sonde)",
        },
        "dependances": dependances({"anatomie": ana, "capacite": cap}),
        "fichiers": fichiers,
        "law9": {
            "label": f"organe-{slug}-{empreinte[:8]}",
            "code": 20,
            "coverage": 1.0,
            "tensors": ana["tenseurs_lus"],
            "source": "external-declared",
        },
        "greffe": {"statut": "en_attente", "raisons": []},
    }
    sonde = _sonde(fiche, dossier, None, faire_sonde)
    fiche["sonde"] = sonde
    if sonde.get("pic_memoire_mo"):
        fiche["budget_memoire"]["memoire_observee_mo"] = sonde["pic_memoire_mo"]
    if ecrire:
        C.write_json(C.LAB / "organes" / f"{slug}.json", fiche)
        (C.LAB / "organes").mkdir(parents=True, exist_ok=True)
        (C.LAB / "organes" / f"{slug}.md").write_text(fiche_md(fiche), encoding="utf-8")
    return fiche


def fiche_md(f: dict) -> str:
    lic = f["licence"]
    a = f["architecture_detectee"]
    m = f["modalites"]
    s = f.get("sonde") or {}
    lines = [
        f"# Fiche d'organe — {f['id']}",
        "",
        f"- **Source** : `{f['entree']}` (manifeste `{f.get('manifeste') or 'aucun'}`)",
        f"- **Architecture** : {a['architecture'] or 'non lue'} · famille **{a['famille']}** · formats {', '.join(a['formats']) or 'aucun'}",
        f"- **Taille** : {a['taille_go']} Go · parametres {a['parametres'] if a['parametres'] is not None else 'non lus'} · {a['quantification']}",
        f"- **Modalites** : {' + '.join(m['entree'])} → {' + '.join(m['sortie'])}",
        f"- **Capacite / tache probable** : `{f['capacite']}` — {f['tache_probable']}",
        f"- **Licence** : {lic['declaree'] or 'inconnue'} ({lic['source'] or 'aucune source'}) · non commerciale={lic['non_commerciale']} · greffe autorisee={lic['greffe_autorisee']}",
        f"- **Budget memoire** : {f['budget_memoire']['memoire_travail_estimee_mo']} Mo estimes"
        + (f" · {f['budget_memoire'].get('memoire_observee_mo')} Mo observes a la sonde" if f['budget_memoire'].get('memoire_observee_mo') else ""),
        f"- **Dependances** : " + "; ".join(f"{d['nom']} ({'disponible' if d['disponible'] else 'absent'})" for d in f["dependances"]["dependances"]),
        f"- **Loi 9** : {f['law9']['label']} (code {f['law9']['code']}, couverture {f['law9']['coverage']}, {f['law9']['tensors']} tenseurs lus)",
        "",
        "## Sonde",
        "",
    ]
    if s.get("executee"):
        lines += [f"- Entree : {s.get('entree')}", f"- Sortie : {s.get('sortie')}", f"- Duree : {s.get('duree_s')} s", f"- Tache observee : {s.get('tache_observee')}"]
    else:
        lines += [f"- Sonde non executee : {s.get('raison') or s.get('erreur') or 'raison inconnue'}"]
    lines += [
        "",
        "## Limites",
        "",
        "- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.",
        "- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chemin", required=True)
    ap.add_argument("--id", default=None)
    ap.add_argument("--sans-sonde", action="store_true")
    args = ap.parse_args()
    fiche = dessecter(args.chemin, args.id, faire_sonde=not args.sans_sonde)
    print(
        json.dumps(
            {
                "id": fiche["id"],
                "architecture": fiche["architecture_detectee"]["architecture"],
                "famille": fiche["architecture_detectee"]["famille"],
                "modalites": fiche["modalites"],
                "capacite": fiche["capacite"],
                "licence": fiche["licence"]["declaree"],
                "greffe_autorisee": fiche["licence"]["greffe_autorisee"],
                "sonde": {"executee": fiche["sonde"].get("executee"), "sortie": fiche["sonde"].get("sortie"), "erreur": fiche["sonde"].get("erreur")},
                "fiche": C.rel(C.LAB / "organes" / f"{fiche['id']}.json"),
            },
            ensure_ascii=False,
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
