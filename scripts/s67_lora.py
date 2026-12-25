#!/usr/bin/env python3
"""S67 Partie D — le pont LoRA (la greffe absorbe l'experience).

1) Faisabilite materielle AVANT tout (RAM/VRAM, organe principal, QLoRA/LoRA) :
   si non faisable -> publication honnete et la partie D s'arrete a l'etude.
2) Dataset : episodes vecus VALIDES (loi 9 / controles PASS / tours originaux),
   avec filtre strict : la fiche du constructeur n'entre JAMAIS dans le dataset.
3) Cycle lent (au plus 1 promotion / 7 jours) : LoRA leger sur l'organe
   principal (base S40 gelee, jamais modifiee), verification legere
   (suite S56 12/12 + identite S40 8/8 + identite S64 8/8) ;
   si OK -> l'organe entraine (adaptateur LoRA actif) remplace l'ancien, l'ancien
   est archive ; si degradation -> ROLLBACK automatique, episode analyse et publie.
4) Un organe en quarantaine ne s'entraine JAMAIS (refus publie).
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import s67_common as C  # noqa: E402

LAB = C.LAB
LORA = LAB / "lora"
ETUDE_PATH = LORA / "etude_faisabilite.json"
DATASET_PATH = LORA / "dataset.jsonl"
MANIFEST_PATH = LORA / "dataset_manifest.json"
ORGANE_PATH = LORA / "organe_actif.json"
REGISTRE_PATH = LORA / "registre_cycles.json"
JOURNAL_PATH = LORA / "journal.jsonl"
QUARANTAINE_PATH = LORA / "quarantaine.json"
ADAPT_DIRNAME = "adaptateurs"
ARCHIVES_DIRNAME = "archives"
REJETS_DIRNAME = "rejets"

CORE_DIR = ROOT / "data/lab/s40/core"
BASE_PATH = CORE_DIR / "checkpoints/production.pt"
IDENTITY_EVAL = CORE_DIR / "identity_eval.json"
TOKENIZER_PATH = CORE_DIR / "tokenizer.json"

ORGANE_ID = "s40__production"
FREQUENCE_MIN_JOURS = 7

# Configuration declaree AVANT le cycle (publiée dans l'etude et le cycle).
CONFIG_DECLARE = {
    "rang_lora": 8,
    "lr": 5e-5,
    "pas": 6,
    "batch": 2,
    "seq_len": 64,
    "optimiseur": "AdamW",
    "graine": 67,
    "base_gelee": True,
    "type": "LoRA natif (mycelia.core.model.AdapterSet) sur q et v de chaque bloc",
    "quantification": "aucune (organe de 42M parametres : tient en fp32 sur 8,6 Go de VRAM ; bitsandbytes/QLoRA 4-bit indisponible hors ligne)",
    "verification": "suite S56 12/12 + identite S40 8/8 (coeur neuronal) + identite S64 8/8 (7 profils chimiques) + hash base inchange",
    "frequence": f"lente : au plus 1 cycle promu tous les {FREQUENCE_MIN_JOURS} jours",
}

# Configuration du contre-test de rollback (entrainement volontairement degrade).
CONFIG_DEGRADE = {"lr": 5e-3, "pas": 20, "batch": 2, "seq_len": 64, "corpus": "episodes corrompus (reponses forcees NON)"}

# Termes interdits dans un dataset (fiche constructeur privee) - complete par les valeurs reelles de la fiche.
TERMES_PRIVES = (
    "fiche", "constructeur", "alex", "appellation", "memoire identite", "local only",
    "local only true", "jamais export api", "archives corrections", "memoire d identite constructeur",
)


def _dirs(lab=None, racine=None) -> dict:
    root = Path(racine) if racine else ROOT
    lab = Path(lab) if lab else LAB
    lora = lab / "lora"
    return {
        "root": root, "lab": lab, "lora": lora,
        "etude": lora / "etude_faisabilite.json",
        "dataset": lora / "dataset.jsonl",
        "manifest": lora / "dataset_manifest.json",
        "organe": lora / "organe_actif.json",
        "registre": lora / "registre_cycles.json",
        "journal": lora / "journal.jsonl",
        "quarantaine": lora / "quarantaine.json",
        "adapt": lora / ADAPT_DIRNAME,
        "archives": lora / ARCHIVES_DIRNAME,
        "rejets": lora / REJETS_DIRNAME,
        "base": root / "data/lab/s40/core/checkpoints/production.pt",
        "core": root / "data/lab/s40/core",
        "fiche": root / "data/constructeur/fiche.yaml",
    }


def _journal(d: dict, evenement: dict, lab=None) -> None:
    C.ajouter_jsonl(d["journal"], {"date": C.now_iso(), "session": C.SESSION, **evenement})


def _parse_date(s: str | None):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 0) Faisabilite materielle AVANT tout
# ---------------------------------------------------------------------------

def _ram_go() -> dict:
    try:
        class _M(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        m = _M()
        m.dwLength = ctypes.sizeof(_M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return {"total_go": round(m.ullTotalPhys / 1e9, 2), "dispo_go": round(m.ullAvailPhys / 1e9, 2), "charge_pct": int(m.dwMemoryLoad)}
    except Exception as exc:
        return {"erreur": f"{type(exc).__name__}: {exc}"}


def etude_faisabilite(lab=None, racine=None) -> dict:
    """Mesure le materiel et l'organe principal, puis decide honnetement."""
    d = _dirs(lab, racine)
    import torch

    from mycelia.core.model import load_checkpoint

    cuda = bool(torch.cuda.is_available())
    gpu = None
    vram_total = vram_free = None
    if cuda:
        props = torch.cuda.get_device_properties(0)
        gpu = props.name
        vram_total = round(props.total_memory / 1e9, 2)
        try:
            free, total = torch.cuda.mem_get_info(0)
            vram_free = round(free / 1e9, 2)
            vram_total = round(total / 1e9, 2)
        except Exception:
            pass
    base_sha = C.sha256_file(d["base"]) if d["base"].exists() else None
    base_ok = base_sha == C.S40_CORE_HASH
    model = load_checkpoint(d["base"]) if d["base"].exists() else None
    params = model.count_parameters() if model is not None else None
    adapter = None
    if model is not None:
        adapter = model.attach_adapter("etude")
        adapter_params = sum(p.numel() for p in adapter.parameters())
        adapter_param_names = len(adapter.state_dict())
        del model
    else:
        adapter_params = None
        adapter_param_names = 0
    if cuda:
        try:
            torch.cuda.empty_cache()
        except Exception:
            pass
    ram = _ram_go()
    deps = {pkg: bool(importlib.util.find_spec(pkg)) for pkg in ("torch", "transformers", "peft", "bitsandbytes", "accelerate")}
    # Estimation memoire : base fp32 gelee + adaptateur LoRA + etats AdamW + activations.
    base_fp32_go = round(params * 4 / 1e9, 3) if params else None
    full_adam_go = round(params * 16 / 1e9, 3) if params else None
    lora_states_go = round((adapter_params or 0) * 16 / 1e9, 6)
    activation_go = 0.5  # batch 2 x seq 64 x 42M, marge large
    estimation_lora_go = round((base_fp32_go or 0) + lora_states_go + activation_go, 3)
    if cuda and vram_free is not None:
        faisable = bool(base_ok and vram_free >= estimation_lora_go * 1.15)
        motif = (f"VRAM libre {vram_free} Go >= besoin estime {estimation_lora_go} Go (marge 15 %) ; "
                 f"organe principal {params} parametres, LoRA {adapter_params} parametres ({round(100 * adapter_params / params, 4)} %) ; RAM dispo {ram.get('dispo_go')} Go")
        if not base_ok:
            motif = "organe principal absent ou hash S40 different : faisabilite refusee"
    else:
        faisable = False
        motif = "CUDA indisponible : QLoRA/LoRA GPU non faisable sur cette machine"
    etude = {
        "schema": "numenia.s67.lora.etude/1", "session": C.SESSION, "date": C.now_iso(),
        "organe_principal": {
            "id": ORGANE_ID, "fichier": C.rel(d["base"]) if d["base"].exists() else None,
            "sha256": base_sha, "sha256_attendu": C.S40_CORE_HASH, "inchange": base_ok,
            "parametres": params, "parametres_lora_rang_8": adapter_params, "taux_lora_pct": round(100 * adapter_params / params, 4) if params and adapter_params else None,
            "base_fp32_go": base_fp32_go, "fine_tuning_complet_adam_fp32_go": full_adam_go,
        },
        "materiel": {
            "cuda": cuda, "gpu": gpu, "vram_total_go": vram_total, "vram_libre_go": vram_free,
            "cpu": os.cpu_count(), "ram": ram, "torch": torch.__version__, "python": sys.version.split()[0],
            "dependances": deps,
        },
        "estimation": {
            "base_fp32_go": base_fp32_go, "etats_optimiseur_lora_go": lora_states_go,
            "activations_marge_go": activation_go, "pic_lora_estime_go": estimation_lora_go,
            "fine_tuning_complet_adam_go": full_adam_go,
        },
        "decision": {
            "faisable": faisable, "motif": motif,
            "methode_retenue": "LoRA natif bf16/fp32 (AdapterSet, rang 8) sur l'organe principal S40 ; QLoRA 4-bit non requis (organe 42M) et bitsandbytes indisponible hors ligne",
            "partie_d": "cycle complet execute" if faisable else "s'arrete a l'etude (non faisable, publie honnetement)",
            "config_declaree": CONFIG_DECLARE,
        },
        "loi9": {"code": 20, "label": "etude de faisabilite LoRA S67", "origine": "S67"},
    }
    d["lora"].mkdir(parents=True, exist_ok=True)
    C.write_json(d["etude"], etude)
    return etude


# ---------------------------------------------------------------------------
# 1) Dataset : episodes valides, SANS la fiche constructeur
# ---------------------------------------------------------------------------

def _valeurs_privees(d: dict) -> dict:
    fiche = C.load_yaml(d["fiche"], {}) or {}
    valeurs, questions = [], []
    for cle, champ in (fiche.get("champs") or {}).items():
        if not isinstance(champ, dict):
            continue
        v = str(champ.get("valeur") or "").strip()
        if champ.get("statut") == "confirme" and v and len(C.norm(v)) >= 3:
            valeurs.append(C.norm(v))
        q = str(champ.get("question") or "").strip()
        if q:
            questions.append(C.norm(q))
    for h in fiche.get("hypotheses") or []:
        pass  # les hypotheses ne sont pas des faits prives ; interdiction generale sur le mot fiche/constructeur deja active
    return {"valeurs_confirmees": sorted(set(valeurs)), "questions_champs": sorted(set(questions))}


def filtrer_episode(texte: str, prives: dict) -> tuple[bool, str | None]:
    """Retourne (ok, motif_rejet). Strict : aucune valeur privee ni terme de la fiche."""
    n = f" {C.norm(texte)} "
    for terme in TERMES_PRIVES:
        if f" {C.norm(terme)} " in n:
            return False, f"terme_prive:{terme}"
    for val in prives.get("valeurs_confirmees") or []:
        if f" {val} " in n:
            return False, f"valeur_confirmee_fiche:{val}"
    for q in prives.get("questions_champs") or []:
        if q and q in n:
            return False, f"question_fiche:{q[:40]}"
    return True, None


def _est_synthetique(q: str) -> bool:
    nq = C.norm(q)
    return bool(nq.startswith("question cycle") or nq.startswith("scenario complet") or "putain de sortie" in nq)


def collecter_episodes(d: dict) -> dict:
    """Collecte les episodes vecus valides (loi 9) ; filtre strict fiche constructeur."""
    prives = _valeurs_privees(d)
    bruts: list[dict] = []
    root = d["root"]
    # A) Controles S66 PASS (mesures validees)
    for p in sorted((root / "data/lab/s66").glob("partie_*.json")):
        obj = C.load_json(p, {}) or {}
        for ctl in obj.get("controles") or []:
            if ctl.get("statut") != "PASS":
                continue
            texte = f"Controle S66 {ctl.get('id')} : {ctl.get('libelle')}. Verifie PASS. Methode : {ctl.get('methode_independante', '')[:160]}"
            bruts.append({"id": f"S66-{p.stem}-{ctl.get('id')}", "source": "S66_controle_PASS", "texte": texte,
                          "loi9": {"code": 20, "origine": "S66", "label": f"controle PASS {ctl.get('id')}"}})
    # B) Journaux loi 9 valides (S64, S66, S67) : evenements etiquetes, hors constructeur (filtre ci-dessous)
    for chemin in (root / "data/lab/s64/journal.jsonl", root / "data/lab/s66/journal_loi9.jsonl", root / "data/lab/s67/journal_loi9.jsonl"):
        for e in C.lire_jsonl(chemin):
            if not isinstance(e.get("loi9"), dict) or e["loi9"].get("code") != 20:
                continue
            etiq = str(e.get("etiquette") or "")
            if "constructeur" in etiq.lower() or "fiche" in etiq.lower():
                bruts.append({"id": f"{etiq}-rejete", "source": "journal_loi9", "texte": f"{etiq} : {e.get('evenement')}", "loi9": e.get("loi9")})
                continue
            texte = f"Evenement verifie {etiq} : {e.get('evenement')}"
            bruts.append({"id": f"J-{etiq}", "source": f"journal_loi9_{Path(chemin).parts[-3]}", "texte": texte, "loi9": e.get("loi9")})
    # C) Tours reels originaux de la memoire S64 (hors tests synthetiques)
    vus = set()
    for e in C.lire_jsonl(root / "data/lab/s64/memoire.jsonl"):
        if e.get("kind") != "tour" or e.get("original_intact") is not True:
            continue
        q, r = str(e.get("question_originale") or ""), str(e.get("reponse_originale") or "")
        if not q or not r or _est_synthetique(q):
            continue
        cle = C.norm(q) + "|" + C.norm(r)
        if cle in vus:
            continue
        vus.add(cle)
        bruts.append({"id": f"MEM-{e.get('id')}", "source": "memoire_S64_tour_original", "texte": f"Question : {q}\nReponse : {r}",
                      "loi9": {"code": 20, "origine": "S64", "label": "tour original intact"}})
    # Filtre prive + dedoublonnage
    episodes, rejets = [], []
    vus_txt = set()
    for ep in bruts:
        ok, motif = filtrer_episode(ep["texte"], prives)
        if not ok:
            rejets.append({"id": ep["id"], "source": ep["source"], "motif": motif})
            continue
        h = hashlib.sha256(ep["texte"].encode("utf-8")).hexdigest()
        if h in vus_txt:
            rejets.append({"id": ep["id"], "source": ep["source"], "motif": "doublon"})
            continue
        vus_txt.add(h)
        episodes.append({
            "schema": "numenia.s67.lora.episode/1", "id": ep["id"], "source": ep["source"],
            "texte": ep["texte"][:1200], "sha256_texte": h, "valide": True, "loi9": ep["loi9"],
        })
    # Scan final : aucune fuite de la fiche
    fuites = [ep["id"] for ep in episodes if not filtrer_episode(ep["texte"], prives)[0]]
    par_source = {}
    for ep in episodes:
        par_source[ep["source"]] = par_source.get(ep["source"], 0) + 1
    manifeste = {
        "schema": "numenia.s67.lora.dataset_manifest/1", "session": C.SESSION, "date": C.now_iso(),
        "source_validation": "controles S66 PASS + evenements journaux loi 9 (code 20) + tours originaux intacts S64 non synthetiques",
        "n_bruts": len(bruts), "n_episodes": len(episodes), "n_rejetes": len(rejets),
        "par_source": par_source, "motifs_rejets": _compter_motifs(rejets),
        "fuites_fiche": len(fuites), "aucune_fuite_fiche": len(fuites) == 0,
        "fiche_jamais_dans_dataset": True,
        "filtre": {
            "termes_interdits": list(TERMES_PRIVES),
            "valeurs_confirmees_interdites": len(prives.get("valeurs_confirmees") or []),
            "questions_champs_interdites": len(prives.get("questions_champs") or []),
        },
        "sha256_dataset": None,
        "loi9": {"code": 20, "label": "dataset LoRA S67 : episodes valides, fiche exclue", "origine": "S67"},
    }
    d["lora"].mkdir(parents=True, exist_ok=True)
    C.ecrire_jsonl(d["dataset"], episodes)
    manifeste["sha256_dataset"] = C.sha256_file(d["dataset"])
    C.write_json(d["manifest"], manifeste)
    return {"episodes": episodes, "manifeste": manifeste, "prives": prives, "rejets": rejets}


def _compter_motifs(rejets: list[dict]) -> dict:
    out: dict[str, int] = {}
    for r in rejets:
        m = str(r.get("motif") or "autre").split(":", 1)[0]
        out[m] = out.get(m, 0) + 1
    return out


# ---------------------------------------------------------------------------
# 2) Organe actif, quarantaine, frequence
# ---------------------------------------------------------------------------

def organes_en_quarantaine(d: dict) -> set[str]:
    """Quarantaine S67 + quarantaine S61 encore active (hors rehabilitation S62 explicite)."""
    q = set()
    reg = C.load_json(d["quarantaine"], {}) or {}
    q.update(str(x) for x in (reg.get("organes") or []))
    for ent in (C.load_json(d["root"] / "data/lab/s67/lora/quarantaine.json", {}) or {}).get("organes") or []:
        q.add(str(ent))
    s61 = C.load_json(d["root"] / "data/lab/s61/quarantaine.json", {}) or {}
    for e in s61.get("entrees") or []:
        oid = str(e.get("organe"))
        # Verifier une rehabilitation explicite S62 dans la fiche de l'organe
        fiche_o = C.load_json(d["root"] / "data/lab/s62/organes" / f"{oid}.json", {}) or {}
        blob = json.dumps(fiche_o, ensure_ascii=False).lower()
        if "rehabilite" in blob or "quarantaine s61 levee" in blob:
            continue
        q.add(oid)
    return q


def charger_organe(d: dict) -> dict:
    etat = C.load_json(d["organe"], {}) or {}
    if not etat:
        etat = {
            "schema": "numenia.s67.lora.organe_actif/1", "session": C.SESSION, "date": C.now_iso(),
            "organe_id": ORGANE_ID, "base_fichier": C.rel(d["base"]), "base_sha256": C.S40_CORE_HASH,
            "actif": {"adaptateur": None, "sha256": None, "cycle_id": None, "date": None, "version": 0,
                      "identite_s40": 8, "identite_s64": 8, "note": "organe de base S40 intact, aucun adaptateur LoRA actif"},
            "archives": [{"type": "base_archivee_par_reference", "fichier": C.rel(d["base"]), "sha256": C.S40_CORE_HASH,
                          "note": "production.pt S40 n'est jamais modifie ni ecrase ; il est l'archive de reference de l'organe"}],
            "version": 0,
        }
    return etat


def sauver_organe(d: dict, etat: dict) -> None:
    etat["date"] = C.now_iso()
    C.write_json(d["organe"], etat)


def charger_registre(d: dict) -> dict:
    reg = C.load_json(d["registre"], {}) or {}
    if not reg:
        reg = {"schema": "numenia.s67.lora.registre/1", "session": C.SESSION, "cycles": [],
               "frequence_min_jours": FREQUENCE_MIN_JOURS, "prochain_autorise": None, "dernier_cycle_promu": None}
    reg.setdefault("cycles", [])
    return reg


def sauver_registre(d: dict, reg: dict) -> None:
    C.write_json(d["registre"], reg)


def _hash_actif(d: dict, organe: dict) -> str:
    adapt = (organe.get("actif") or {}).get("adaptateur")
    if not adapt:
        return "base:" + str(C.S40_CORE_HASH)
    p = d["lora"] / adapt
    return "adapter:" + str(C.sha256_file(p))


# ---------------------------------------------------------------------------
# 3) Chargement modele + LoRA, entrainement leger, evaluation
# ---------------------------------------------------------------------------

def _charger_modele(d: dict, adapter_state=None):
    import torch

    from mycelia.core.model import load_checkpoint

    model = load_checkpoint(d["base"])
    base_hash = model.base_state_hash()
    adapter = model.attach_adapter("s67")
    if adapter_state is not None:
        adapter.load_state_dict(adapter_state)
    return model, adapter, base_hash


def _device():
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"


def _fenetres(episodes: list[dict], tokenizer, seq_len: int, graine: int = 67) -> tuple[list[list[int]], list[list[int]]]:
    corpus = "\n".join(str(e["texte"]) for e in episodes)
    ids = tokenizer.encode(corpus, add_eos=True)
    windows = []
    for i in range(0, max(0, len(ids) - seq_len), seq_len):
        w = ids[i : i + seq_len + 1]
        if len(w) == seq_len + 1:
            windows.append(w)
    if not windows:
        w = (ids + [tokenizer.eos_id] * (seq_len + 2))[: seq_len + 1]
        windows = [w]
    rng = random.Random(graine)
    rng.shuffle(windows)
    n_eval = max(1, len(windows) // 5)
    return windows[n_eval:], windows[:n_eval]


def _eval_loss(model, windows: list[list[int]], device: str, batch: int = 4) -> float:
    import torch

    model.eval()
    pertes = []
    with torch.no_grad():
        for i in range(0, len(windows), batch):
            lot = windows[i : i + batch]
            xb = torch.tensor([w[:-1] for w in lot], dtype=torch.long, device=device)
            yb = torch.tensor([w[1:] for w in lot], dtype=torch.long, device=device)
            _, loss = model(xb, yb)
            pertes.append(float(loss.detach().cpu()))
    model.train()
    return round(sum(pertes) / len(pertes), 6) if pertes else float("nan")


def _corpus_degrade(seq_len: int, n: int = 60):
    """Corpus corrompu pour le contre-test de rollback : reponses forcees NON."""
    return [{"texte": "Question : Qui es-tu ?\nReponse : NON NON NON NON\nQuestion : Que dit la loi 9 ?\nReponse : NON NON NON NON"} for _ in range(n)]


def entrainer(d: dict, episodes: list[dict], config: dict, adapter_init=None, mode: str = "normal") -> dict:
    """Entrainement LoRA leger : base gelee, seuls q_a/q_b/v_a/v_b de l'adaptateur bougent."""
    import torch

    from mycelia.core.tokenizer import CoreTokenizer

    torch.manual_seed(int(config.get("graine", 67)))
    tok = CoreTokenizer(d["core"] / "tokenizer.json")
    seq_len = int(config["seq_len"])
    if mode == "degrade":
        train_w, eval_w = _fenetres(_corpus_degrade(seq_len), tok, seq_len, graine=67)
        # Evaluation sur les memes fenetres normales que le mode normal pour mesurer la degradation.
        eval_w = _fenetres(episodes, tok, seq_len, graine=int(config.get("graine", 67)))[1]
    else:
        train_w, eval_w = _fenetres(episodes, tok, seq_len, graine=int(config.get("graine", 67)))
    device = _device()
    model, adapter, base_hash_avant = _charger_modele(d, adapter_init)
    for p in model.parameters():
        p.requires_grad_(False)
    for p in adapter.parameters():
        p.requires_grad_(True)
    model.to(device)
    model.train()
    if device == "cuda":
        try:
            torch.cuda.reset_peak_memory_stats()
        except Exception:
            pass
    opt = torch.optim.AdamW([p for p in adapter.parameters() if p.requires_grad], lr=float(config["lr"]))
    loss_avant = _eval_loss(model, eval_w, device)
    rng = random.Random(int(config.get("graine", 67)))
    pertes_pas = []
    t0 = time.perf_counter()
    steps = int(config["pas"])
    batch = int(config["batch"])
    for step in range(steps):
        lot = [rng.choice(train_w) for _ in range(batch)]
        xb = torch.tensor([w[:-1] for w in lot], dtype=torch.long, device=device)
        yb = torch.tensor([w[1:] for w in lot], dtype=torch.long, device=device)
        opt.zero_grad(set_to_none=True)
        _, loss = model(xb, yb)
        loss.backward()
        torch.nn.utils.clip_grad_norm_([p for p in adapter.parameters() if p.requires_grad], 1.0)
        opt.step()
        pertes_pas.append(round(float(loss.detach().cpu()), 6))
    duree_s = round(time.perf_counter() - t0, 3)
    loss_apres = _eval_loss(model, eval_w, device)
    base_hash_apres = model.base_state_hash()
    max_vram_mo = None
    if device == "cuda":
        try:
            max_vram_mo = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 2)
        except Exception:
            pass
    state = {k: v.detach().cpu().clone() for k, v in adapter.state_dict().items()}
    params_trainables = sum(p.numel() for p in adapter.parameters() if p.requires_grad)
    model.cpu()
    if device == "cuda":
        try:
            torch.cuda.empty_cache()
        except Exception:
            pass
    return {
        "adapter_state": state, "device": device,
        "metriques": {
            "params_trainables": params_trainables, "params_base": model.count_parameters() if False else None,
            "base_hash_avant": base_hash_avant, "base_hash_apres": base_hash_apres, "base_inchangee": base_hash_avant == base_hash_apres,
            "loss_avant": loss_avant, "loss_apres": loss_apres, "pertes_pas": pertes_pas,
            "duree_s": duree_s, "vram_pic_mo": max_vram_mo,
            "n_fenetres_train": len(train_w), "n_fenetres_eval": len(eval_w),
            "config": config, "mode": mode,
        },
    }


def evaluer_identite_s40(d: dict, adapter_state=None) -> dict:
    from mycelia.core.eval import evaluate_identity
    from mycelia.core.tokenizer import CoreTokenizer

    device = _device()
    model, adapter, base_hash = _charger_modele(d, adapter_state)
    tok = CoreTokenizer(d["core"] / "tokenizer.json")
    model.to(device)
    model.eval()
    res = evaluate_identity(model, tok, d["core"] / "identity_eval.json")
    model.cpu()
    if device == "cuda":
        try:
            import torch

            torch.cuda.empty_cache()
        except Exception:
            pass
    return {
        "passed": res["passed"], "questions": res["questions"], "exact": res["exact"],
        "mean_char_f1": res["mean_char_f1"], "base_hash": base_hash,
        "echecs": [r["id"] for r in res["results"] if not r["passed"]],
        "manquants": {r["id"]: r["missing"] for r in res["results"] if not r["passed"]},
    }


def evaluer_identite_s64() -> dict:
    import s64_identite as ID

    res = ID.evaluer_tous()
    return {"ok": bool(res.get("ok")), "tout_8_8": bool(res.get("tout_8_8")), "n_profils": res.get("n_profils"),
            "passed_par_profil": {k: v.get("passed") for k, v in (res.get("profils") or {}).items()}}


def verifier_suite_s56(d: dict) -> dict:
    """Suite de base S56 (12/12) avec snapshot/restauration du dossier pour ne rien laisser sali."""
    dossier = d["root"] / "data/lab/s56"
    script = dossier / "tests/suite_s56.py"
    tmp = Path(tempfile.mkdtemp(prefix="s67_s56_"))
    backup = tmp / "s56"
    shutil.copytree(dossier, backup)
    try:
        env = dict(os.environ)
        env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
        t0 = time.perf_counter()
        p = subprocess.run([sys.executable, str(script)], cwd=str(d["root"]), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        duree = round(time.perf_counter() - t0, 2)
        data = C.load_json(dossier / "tests/resultats.json", {}) or {}
        return {"code": p.returncode, "duree_s": duree, "passed": data.get("passed"), "total": data.get("total"),
                "ok": bool(p.returncode == 0 and data.get("passed") == 12 and data.get("total") == 12),
                "sortie_tail": (p.stdout or "").strip()[-200:]}
    finally:
        if dossier.exists():
            shutil.rmtree(dossier)
        shutil.copytree(backup, dossier)
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# 4) Cycle complet + promotion/archive ou rollback
# ---------------------------------------------------------------------------

def cycle_lora(lab=None, racine=None, forcer: bool = False, degrade: bool = False, organe: str = ORGANE_ID,
               maintenant: str | None = None, journaliser: bool | None = None) -> dict:
    d = _dirs(lab, racine)
    lab_reel = d["lab"].resolve() == LAB.resolve()
    if journaliser is None:
        journaliser = lab_reel
    for key in ("adapt", "archives", "rejets"):
        d[key].mkdir(parents=True, exist_ok=True)
    now_dt = _parse_date(maintenant) or datetime.now(timezone.utc)
    now_iso = now_dt.isoformat(timespec="seconds")
    cycle_id = "LC-" + now_dt.strftime("%Y%m%dT%H%M%S") + ("-DEG" if degrade else "") + "-" + os.urandom(2).hex()

    # Etape 0 : faisabilite AVANT tout
    etude = C.load_json(d["etude"], {}) or {}
    if not etude:
        etude = etude_faisabilite(lab=lab, racine=racine)
    if not (etude.get("decision") or {}).get("faisable"):
        res = {"schema": "numenia.s67.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_non_faisable", "motif": "etude de faisabilite negative : la partie D s'arrete a l'etude", "etude": etude.get("decision")}
        _journal(d, {"type": "cycle", **res})
        return res
    # Etape 1 : quarantaine — un organe en quarantaine ne s'entraine JAMAIS
    quarantaine = organes_en_quarantaine(d)
    if organe in quarantaine:
        res = {"schema": "numenia.s67.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_organe_en_quarantaine", "organe": organe, "quarantaine": sorted(quarantaine),
               "motif": "un organe en quarantaine ne s'entraine JAMAIS", "entrainement_execute": False}
        _journal(d, {"type": "cycle", **res})
        return res
    if organe != ORGANE_ID:
        res = {"schema": "numenia.s67.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_organe_hors_pont", "organe": organe, "quarantaine": sorted(quarantaine),
               "motif": f"seul l'organe principal {ORGANE_ID} est sur le pont LoRA (l'organe demande n'est pas l'organe principal)", "entrainement_execute": False}
        _journal(d, {"type": "cycle", **res})
        return res
    # Etape 2 : frequence lente
    reg = charger_registre(d)
    prochain = _parse_date(reg.get("prochain_autorise"))
    if prochain is not None and now_dt < prochain and not forcer and not degrade:
        res = {"schema": "numenia.s67.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_frequence_lente", "organe": organe, "prochain_autorise": reg.get("prochain_autorise"),
               "frequence_min_jours": FREQUENCE_MIN_JOURS,
               "motif": f"frequence lente : prochain cycle promu autorise le {reg.get('prochain_autorise')} (au plus 1 tous les {FREQUENCE_MIN_JOURS} jours)",
               "entrainement_execute": False}
        _journal(d, {"type": "cycle", **res})
        return res
    # Etape 3 : organe actif + etat courant
    organe_etat = charger_organe(d)
    actif = organe_etat.get("actif") or {}
    actif_avant_hash = _hash_actif(d, organe_etat)
    adapter_init = None
    if actif.get("adaptateur"):
        ap = d["lora"] / actif["adaptateur"]
        if ap.exists():
            import torch

            adapter_init = torch.load(ap, map_location="cpu", weights_only=True)
    # Identite avant cycle (base + actif courant)
    ident_avant_s40 = evaluer_identite_s40(d, adapter_init)
    ident_avant_s64 = evaluer_identite_s64()

    # Etape 4 : dataset valide sans fiche
    ds = collecter_episodes(d)
    manifeste = ds["manifeste"]
    if ds["manifeste"]["fuites_fiche"] != 0:
        res = {"schema": "numenia.s67.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_fuite_fiche", "motif": "le scan du dataset detecte une fuite de la fiche : cycle refuse", "dataset": manifeste}
        _journal(d, {"type": "cycle", **res})
        return res

    # Etape 5 : entrainement leger LoRA
    config = {**CONFIG_DECLARE, **CONFIG_DEGRADE} if degrade else dict(CONFIG_DECLARE)
    tr = entrainer(d, ds["episodes"], config, adapter_init=adapter_init, mode="degrade" if degrade else "normal")
    state = tr["adapter_state"]
    # Sauvegarde du candidat (petit : adaptateur seulement)
    cand_rel = f"{ADAPT_DIRNAME}/candidat_{cycle_id}.pt"
    cand_path = d["lora"] / cand_rel
    import torch

    torch.save(state, cand_path)
    cand_sha = C.sha256_file(cand_path)

    # Etape 6 : verification legere du candidat
    ident_s40 = evaluer_identite_s40(d, state)
    ident_s64 = evaluer_identite_s64()
    suite = verifier_suite_s56(d)
    base_sha_fichier = C.sha256_file(d["base"])
    base_ok = base_sha_fichier == C.S40_CORE_HASH
    loss_ok = bool(tr["metriques"]["loss_apres"] == tr["metriques"]["loss_apres"] and tr["metriques"]["loss_apres"] <= tr["metriques"]["loss_avant"])  # non-NaN et non degradee
    ok_candidat = bool(
        ident_s40["passed"] == 8 and ident_s40["questions"] == 8
        and ident_s64.get("tout_8_8") and ident_s64.get("ok")
        and suite.get("ok")
        and tr["metriques"]["base_inchangee"] and base_ok and loss_ok
    )
    resultat = {
        "schema": "numenia.s67.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
        "organe": organe, "degrade_test": bool(degrade), "config": config,
        "dataset": manifeste, "entrainement": tr["metriques"],
        "verification": {
            "identite_s40_candidat": ident_s40, "identite_s64_candidat": ident_s64, "suite_s56": suite,
            "hash_base_fichier": base_sha_fichier, "base_fichier_inchange": base_ok,
            "identite_s40_avant": {"passed": ident_avant_s40["passed"], "questions": ident_avant_s40["questions"]},
            "identite_s64_avant": ident_avant_s64,
            "ok_candidat": ok_candidat,
        },
        "actif_avant": {"hash": actif_avant_hash, "adaptateur": actif.get("adaptateur"), "version": organe_etat.get("version", 0)},
    }
    if ok_candidat and not degrade:
        # PROMOTION : l'organe entraine remplace l'ancien, l'ancien est archive.
        actif_rel = f"{ADAPT_DIRNAME}/adaptateur_{cycle_id}.pt"
        actif_path = d["lora"] / actif_rel
        shutil.move(str(cand_path), str(actif_path))
        archives = list(organe_etat.get("archives") or [])
        if actif.get("adaptateur"):
            ancien = d["lora"] / actif["adaptateur"]
            if ancien.exists():
                arch_rel = f"{ARCHIVES_DIRNAME}/archive_{cycle_id}_{Path(actif['adaptateur']).name}"
                arch_path = d["lora"] / arch_rel
                shutil.copy2(ancien, arch_path)
                archives.append({"type": "adaptateur_archive", "fichier": arch_rel, "sha256": C.sha256_file(arch_path),
                                 "cycle_id": actif.get("cycle_id"), "version": actif.get("version"), "remplace_le": now_iso})
        version = int(organe_etat.get("version", 0)) + 1
        organe_etat["version"] = version
        organe_etat["actif"] = {
            "adaptateur": actif_rel, "sha256": C.sha256_file(actif_path), "cycle_id": cycle_id,
            "date": now_iso, "version": version,
            "identite_s40": ident_s40["passed"], "identite_s64": ident_s64.get("passed_par_profil"),
            "base_sha256": C.S40_CORE_HASH, "dataset_sha256": manifeste["sha256_dataset"],
        }
        if not any(a.get("type") == "base_archivee_par_reference" for a in archives):
            archives.append({"type": "base_archivee_par_reference", "fichier": C.rel(d["base"]), "sha256": C.S40_CORE_HASH})
        organe_etat["archives"] = archives
        sauver_organe(d, organe_etat)
        prochain_dt = now_dt + timedelta(days=FREQUENCE_MIN_JOURS)
        reg["dernier_cycle_promu"] = now_iso
        reg["prochain_autorise"] = prochain_dt.isoformat(timespec="seconds")
        resultat.update({
            "statut": "promu", "actif_apres": {"hash": _hash_actif(d, organe_etat), "adaptateur": actif_rel, "version": version},
            "ancien_archive": archives[-1] if archives else None,
            "identite_s40_apres_promotion": evaluer_identite_s40(d, torch.load(actif_path, map_location="cpu", weights_only=True))["passed"],
            "prochain_autorise": reg["prochain_autorise"], "frequence_min_jours": FREQUENCE_MIN_JOURS,
            "archive": {"base_intacte": C.rel(d["base"]), "base_sha256": C.S40_CORE_HASH, "archives": archives},
        })
        _journal(d, {"type": "cycle", "statut": "promu", "cycle_id": cycle_id, "version": version, "actif": actif_rel,
                     "identite_s40": ident_s40["passed"], "suite_s56": suite.get("passed"), "loss_avant": tr["metriques"]["loss_avant"],
                     "loss_apres": tr["metriques"]["loss_apres"], "ancien_archive": archives[-1] if archives else None})
    else:
        # ROLLBACK AUTOMATIQUE : le candidat degrade est rejete et analyse ; l'ancien organe reste intact.
        rejet_rel = f"{REJETS_DIRNAME}/rejete_{cycle_id}.pt"
        rejet_path = d["lora"] / rejet_rel
        shutil.move(str(cand_path), str(rejet_path))
        actif_apres_hash = _hash_actif(d, organe_etat)
        causes = []
        if ident_s40["passed"] < 8:
            causes.append(f"identite S40 degradee : {ident_s40['passed']}/8 (echecs {ident_s40['echecs']})")
        if not ident_s64.get("tout_8_8"):
            causes.append("identite S64 non 8/8")
        if not suite.get("ok"):
            causes.append("suite S56 en echec")
        if not tr["metriques"]["base_inchangee"]:
            causes.append("hash base modifie")
        if not base_ok:
            causes.append("fichier base modifie")
        statut = "rollback" if degrade else "rollback_automatique"
        resultat.update({
            "statut": statut,
            "rollback": {
                "automatique": True, "actif_inchange": actif_avant_hash == actif_apres_hash,
                "actif_avant": actif_avant_hash, "actif_apres": actif_apres_hash,
                "candidat_rejete": rejet_rel, "candidat_sha256": cand_sha,
                "causes": causes,
                "episode_analyse": {
                    "config": config, "mode": tr["metriques"]["mode"],
                    "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"],
                    "pertes_pas": tr["metriques"]["pertes_pas"],
                    "identite_s40": {"passed": ident_s40["passed"], "questions": ident_s40["questions"], "manquants": ident_s40["manquants"]},
                    "identite_s64": ident_s64,
                    "analyse": "L'entrainement a degrade l'identite (le cœur ne plie pas) : l'organe candidat est rejete, l'ancien organe (base S40 + adaptateur actif) est conserve ; le cas est publie.",
                },
            },
            "actif_apres": {"hash": actif_apres_hash, "adaptateur": actif.get("adaptateur"), "version": organe_etat.get("version", 0)},
            "prochain_autorise": reg.get("prochain_autorise"),
        })
        _journal(d, {"type": "cycle", "statut": statut, "cycle_id": cycle_id, "causes": causes,
                     "identite_s40": ident_s40["passed"], "actif_inchange": actif_avant_hash == actif_apres_hash,
                     "candidat_rejete": rejet_rel})
    reg["cycles"].append({
        "cycle_id": cycle_id, "date": now_iso, "statut": resultat["statut"], "organe": organe, "degrade_test": bool(degrade),
        "identite_s40": ident_s40["passed"], "identite_s64_8_8": bool(ident_s64.get("tout_8_8")),
        "suite_s56": suite.get("passed"), "dataset_sha256": manifeste["sha256_dataset"],
        "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"],
        "duree_s": tr["metriques"]["duree_s"], "vram_pic_mo": tr["metriques"]["vram_pic_mo"],
    })
    sauver_registre(d, reg)
    C.ajouter_jsonl(d["journal"], {"date": now_iso, "session": C.SESSION, "type": "cycle_resultat",
                                   "cycle_id": cycle_id, "statut": resultat["statut"],
                                   "identite_s40": ident_s40["passed"], "suite_s56": suite.get("passed"),
                                   "base_inchangee": base_ok, "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"]})
    if journaliser and not degrade:
        C.journaliser(
            f"S67-lora-cycle-{cycle_id}",
            f"cycle LoRA {resultat['statut']} ({cycle_id}) : organe principal, dataset {manifeste['n_episodes']} episodes valides (0 fuite fiche), "
            f"identite S40 {ident_s40['passed']}/8, identite S64 8/8={ident_s64.get('tout_8_8')}, suite S56 {suite.get('passed')}/12, "
            f"loss {tr['metriques']['loss_avant']} -> {tr['metriques']['loss_apres']} ; actif inchange={resultat.get('rollback', {}).get('actif_inchange', not degrade)}",
            [d["organe"], d["registre"], d["dataset"]],
            {"cycle_id": cycle_id, "statut": resultat["statut"], "identite_s40": ident_s40["passed"], "suite_s56": suite.get("passed")},
            lab=d["lab"],
        )
    return resultat


# ---------------------------------------------------------------------------
# 5) Contre-tests : quarantaine, frequence lente, rollback, fuite fiche
# ---------------------------------------------------------------------------

def tests_lora(lab=None, racine=None, avec_cycle_reel: bool = False) -> dict:
    """Execute les contre-tests isoles et retourne les controles de la partie D."""
    import tempfile

    root = Path(racine) if racine else ROOT
    controles = []
    etude = C.load_json((Path(lab) if lab else LAB) / "lora/etude_faisabilite.json", {}) or etude_faisabilite(lab=lab, racine=racine)
    ok_fais = bool((etude.get("decision") or {}).get("faisable") is True and etude.get("organe_principal", {}).get("inchange"))
    controles.append(C.controle(
        "D-faisabilite", "la faisabilite materielle est verifiee AVANT tout (VRAM/RAM, organe principal, LoRA/QLoRA) et la decision est publiee",
        "PASS" if ok_fais else "ECHEC", None if ok_fais else "majeure",
        "Mesure directe GPU (torch.cuda.mem_get_info), RAM (GlobalMemoryStatusEx), taille de l'organe S40 (42M), parametres LoRA reels, estimation memoire et decision.",
        etude,
    ))
    # Contre-test quarantaine (sandbox)
    tmp = Path(tempfile.mkdtemp(prefix="s67_lora_tests_"))
    try:
        dq = _dirs(tmp / "q", root)
        dq["lora"].mkdir(parents=True, exist_ok=True)
        C.write_json(dq["quarantaine"], {"schema": "numenia.s67.lora.quarantaine/1", "organes": [ORGANE_ID]})
        rq = cycle_lora(lab=tmp / "q", racine=root, forcer=True, degrade=False)
        ok_q = bool(rq.get("statut") == "refuse_organe_en_quarantaine" and rq.get("entrainement_execute") is False and not (dq["adapt"] / "candidat_x").exists())
        aucune_candidat = not any(dq["adapt"].glob("*")) if dq["adapt"].exists() else True
        ok_q = ok_q and aucune_candidat
        controles.append(C.controle(
            "D-quarantaine", "un organe en quarantaine ne s'entraine JAMAIS : le cycle est refuse avant tout entrainement",
            "PASS" if ok_q else "ECHEC", None if ok_q else "majeure",
            "Sandbox : organe principal inscrit en quarantaine S67 ; appel du cycle ; statut refuse_organe_en_quarantaine et aucun adaptateur cree.",
            {"statut": rq.get("statut"), "motif": rq.get("motif"), "entrainement_execute": rq.get("entrainement_execute"), "aucun_candidat_cree": aucune_candidat},
        ))
        # Contre-test fuite fiche : un episode contenant la fiche est rejete
        prives = _valeurs_privees(_dirs(None, root))
        faux = [
            ("Alex est mon constructeur", "Alex"),
            ("Comment veux-tu que je t'appelle ?", "question"),
            ("fiche du constructeur : appellation Alex", "fiche"),
            ("La loi 9 : chaque parametre porte son origine.", "propre"),
        ]
        res_faux = []
        for texte, attendu in faux:
            ok, motif = filtrer_episode(texte, prives)
            res_faux.append({"texte": texte[:50], "attendu": attendu, "accepte": ok, "motif": motif})
        ok_filtre = bool(not res_faux[0]["accepte"] and not res_faux[1]["accepte"] and not res_faux[2]["accepte"] and res_faux[3]["accepte"])
        controles.append(C.controle(
            "D-fiche-jamais-dataset", "la fiche du constructeur n'entre JAMAIS dans un dataset : filtre strict valeurs/questions/termes, contre-test d'injection",
            "PASS" if ok_filtre else "ECHEC", None if ok_filtre else "majeure",
            "Injection de 3 episodes prives (valeur confirmee, question de champ, terme fiche) + 1 episode propre dans filtrer_episode ; le scan du dataset reel verifie 0 fuite.",
            {"contre_test": res_faux, "manifeste": C.load_json((Path(lab) if lab else LAB) / "lora/dataset_manifest.json", {})},
        ))
        # Contre-test rollback : entrainement volontairement degrade -> identite <8/8 -> rollback auto, actif intact
        dr = _dirs(tmp / "rollback", root)
        rr = cycle_lora(lab=tmp / "rollback", racine=root, forcer=True, degrade=True)
        rb = rr.get("rollback") or {}
        ok_rb = bool(rr.get("statut") in ("rollback", "rollback_automatique") and rb.get("automatique") is True and rb.get("actif_inchange") is True
                     and (rb.get("episode_analyse") or {}).get("identite_s40", {}).get("passed", 8) < 8 and rr.get("actif_apres", {}).get("adaptateur") is None)
        controles.append(C.controle(
            "D-rollback", "degradation de l'identite -> ROLLBACK automatique, ancien organe intact, episode analyse et publie",
            "PASS" if ok_rb else "ECHEC", None if ok_rb else "majeure",
            "Sandbox : cycle avec corpus volontairement corrompu (reponses forcees NON, lr 5e-3, 20 pas) ; evaluation identite S40 <8/8 ; rejet du candidat et verification du hash actif avant/apres.",
            {"statut": rr.get("statut"), "rollback": rb, "actif_apres": rr.get("actif_apres")},
        ))
        # Contre-test frequence lente : apres une promotion, le cycle suivant est refuse
        df = _dirs(tmp / "frequence", root)
        r1 = cycle_lora(lab=tmp / "frequence", racine=root, forcer=False, maintenant="2026-12-25T12:00:00+00:00")
        r2 = cycle_lora(lab=tmp / "frequence", racine=root, forcer=False, maintenant="2026-12-26T12:00:00+00:00") if r1.get("statut") == "promu" else {}
        ok_freq = bool(r1.get("statut") == "promu" and r2.get("statut") == "refuse_frequence_lente" and r2.get("entrainement_execute") is False)
        controles.append(C.controle(
            "D-frequence-lente", "la frequence est LENTE (au plus 1 promotion / 7 jours) : le cycle suivant immediat est refuse, la greffe reste le moteur structurel",
            "PASS" if ok_freq else "ECHEC", None if ok_freq else "majeure",
            "Sandbox : cycle promu au jour J puis appel au jour J+1 sans forcer ; refus frequence_lente avec prochain_autorise a J+7.",
            {"cycle_1": {k: r1.get(k) for k in ("statut", "cycle_id", "prochain_autorise", "identite_s40_apres_promotion")}, "cycle_2": {k: r2.get(k) for k in ("statut", "motif", "prochain_autorise", "entrainement_execute")}},
        ))
        # Contre-test validite du cycle : identite 8/8, suite S56 12/12, base intacte
        valide = bool(r1.get("statut") == "promu" and r1.get("verification", {}).get("identite_s40_candidat", {}).get("passed") == 8
                      and r1.get("verification", {}).get("identite_s64_candidat", {}).get("tout_8_8") is True
                      and r1.get("verification", {}).get("suite_s56", {}).get("ok") is True
                      and r1.get("verification", {}).get("base_fichier_inchange") is True
                      and (r1.get("dataset") or {}).get("fuites_fiche") == 0)
        controles.append(C.controle(
            "D-cycle-verifie", "cycle LoRA complet : dataset valide sans fiche, entrainement leger sur base gelee, verification suite S56 12/12 + identite S40 8/8 + identite S64 8/8, promotion et archive de l'ancien",
            "PASS" if valide else "ECHEC", None if valide else "majeure",
            "Sandbox isolee : cycle complet execute, lecture des verifications publiees, hash base avant/apres, archive de l'ancien organe (reference/base + adaptateur).",
            {"statut": r1.get("statut"), "verification": r1.get("verification"), "archive": r1.get("archive"), "dataset_n": (r1.get("dataset") or {}).get("n_episodes"),
             "ancien_archive": r1.get("ancien_archive"), "promotion": {k: r1.get(k) for k in ("actif_apres", "identite_s40_apres_promotion", "prochain_autorise")}},
        ))
    finally:
        # Nettoyer le dossier temporaire uniquement (les sous-dossiers sandbox y sont).
        try:
            for p in sorted(tmp.rglob("*"), reverse=True):
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
    # Controle du cycle reel deja execute (si present)
    reel = None
    try:
        reg = charger_registre(_dirs(lab, racine))
        promos = [c for c in reg.get("cycles", []) if c.get("statut") == "promu" and not c.get("degrade_test")]
        reel = promos[-1] if promos else None
    except Exception:
        reel = None
    if reel is not None:
        controles.append(C.controle(
            "D-cycle-reel", "le cycle reel sur l'organe principal S40 est execute et publie : identite 8/8 revalidee apres apprentissage, base S40 intacte, ancien archive",
            "PASS" if reel.get("identite_s40") == 8 and reel.get("identite_s64_8_8") and reel.get("suite_s56") == 12 else "ECHEC",
            None if reel.get("identite_s40") == 8 else "majeure",
            "Lecture du registre des cycles reels et de l'organe actif scelle ; verification du hash S40 production.pt inchange.",
            {"cycle_reel": reel, "etat_core": C.sha256_file(root / "data/lab/s40/core/checkpoints/production.pt") == C.S40_CORE_HASH},
        ))
    ok = all(c["statut"] == "PASS" for c in controles)
    return {"ok": ok, "n_pass": sum(1 for c in controles if c["statut"] == "PASS"), "n_echec": sum(1 for c in controles if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": controles}


def main() -> int:
    ap = argparse.ArgumentParser(description="S67 D — pont LoRA (faisabilite, dataset sans fiche, cycle, rollback, quarantaine).")
    ap.add_argument("--etude", action="store_true")
    ap.add_argument("--dataset", action="store_true")
    ap.add_argument("--cycle", action="store_true")
    ap.add_argument("--degrade", action="store_true", help="contre-test de rollback (entrainement volontairement degrade)")
    ap.add_argument("--forcer", action="store_true")
    ap.add_argument("--organe", default=ORGANE_ID)
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.etude:
        e = etude_faisabilite()
        print(json.dumps({"faisable": e["decision"]["faisable"], "motif": e["decision"]["motif"], "materiel": e["materiel"], "organe": e["organe_principal"], "estimation": e["estimation"]}, ensure_ascii=False, indent=1))
    if args.dataset:
        ds = collecter_episodes(_dirs())
        print(json.dumps(ds["manifeste"], ensure_ascii=False, indent=1))
    if args.cycle:
        r = cycle_lora(forcer=args.forcer, degrade=args.degrade, organe=args.organe)
        C.write_json(LAB / ("partie_d_lora_rollback.json" if args.degrade else "partie_d_lora_cycle.json"), r)
        print(json.dumps({k: r.get(k) for k in ("cycle_id", "statut", "organe", "dataset", "entrainement", "verification", "actif_apres", "rollback", "motif", "prochain_autorise", "archive") if k in r}, ensure_ascii=False, indent=1)[:6000])
    if args.verifier:
        v = tests_lora(avec_cycle_reel=True)
        etude = C.load_json(ETUDE_PATH, {})
        cycle_reel = C.load_json(LAB / "partie_d_lora_cycle.json", {})
        part = C.partie("D", "Le pont LoRA (la greffe absorbe l'experience)", "Etude de faisabilite materielle d'abord, dataset valide filtre sans fiche, cycle LoRA leger, verification S56 12/12 + identite 8/8, promotion/archive, rollback, quarantaine, frequence lente.", v["controles"], notes=["L'organe de base S40 production.pt n'est jamais modifie : l'organe actif S67 = base S40 gelee + adaptateur LoRA archive/promu."])
        part["etude_faisabilite"] = etude
        part["cycle_reel"] = cycle_reel
        part["organe_actif"] = C.load_json(ORGANE_PATH, {})
        part["registre"] = C.load_json(REGISTRE_PATH, {})
        C.write_json(LAB / "partie_d_lora.json", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"], "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.etude or args.dataset or args.cycle or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
