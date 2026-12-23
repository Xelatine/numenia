#!/usr/bin/env python3
"""S61 — la boucle permanente : detecter, disséquer, greffer, tester, publier.

Surveille `models/inbox/`. Chaque IA deposee :
  1. est detectee (empreinte) ;
  2. disséquee -> fiche d'organe ;
  3. licence non commerciale ou inconnue -> refus publie, aucune greffe ;
  4. greffee par le tunnel S48 (declaree . isolee . ablatable) ;
  5. testee pour l'egalite S60 sur la specialite detectee (jeu scelle S60 ou
     jeu minimal scelle) ;
  6. verdict publie : 🟢 integre / 🟡 integre avec retard documente / 🔴 refuse ;
  7. suites S56/S54/S46b + identite 8/8 verifiees ; si rouge -> quarantaine ;
  8. score de fusion recalcule sur la banque v3 scellee ; si le score baisse ->
     quarantaine automatique publiee, config jamais active ;
  9. tout est etiquete loi 9, journalise, commit par ingestion (sauf --sans-commit).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia_loop.py --once --auto
    .venv/Scripts/python.exe scripts/numenia_loop.py --boucle 30 --auto
    .venv/Scripts/python.exe scripts/numenia_loop.py --statut
    .venv/Scripts/python.exe scripts/numenia_loop.py --desactiver <slug>
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import s61_common as C  # noqa: E402
import s61_config as CFG  # noqa: E402
import s61_dissect as DIS  # noqa: E402
import s61_fusion_bench as BENCH  # noqa: E402
import s61_greffe as GREFFE  # noqa: E402

ETAT = C.LAB / "boucle" / "etat.json"
VERDICTS = C.LAB / "verdicts.json"
QUARANTAINE_REG = C.LAB / "quarantaine.json"
IDENTITE = C.LAB / "identite.json"
JEU_MIN_DIR = C.LAB / "jeux_min"
JEU_MIN_TEXTE = JEU_MIN_DIR / "texte_min.json"
JEU_MIN_SCEL = JEU_MIN_DIR / "texte_min.scellement.json"
SNAPSHOT_PATHS = [
    "data/lab/s56/tests",
    "data/lab/s54/tests",
    "data/lab/s54/systeme.json",
    "data/lab/s54/registre.json",
    "data/lab/s54/budget.json",
    "data/lab/s46b/tests",
    "sandbox/test_s46b_suite.json",
]
MAPPING_S60 = {
    "texte.generer": "texte",
    "audio.transcription": "audio",
    "image.profondeur": "profondeur",
    "image.segmentation": "segmentation",
    "vecteur.texte": "embedding_texte",
    "vecteur.image": "embedding_image",
}
JEU_MIN_TEXTE_PAYLOAD = {
    "schema": "numenia.s61.jeu_min.texte/1",
    "session": "S61",
    "objet": "jeu minimal scelle pour une IA texte inconnue de S60 (cree AVANT mesure)",
    "prompt_template": "Tu es un assistant francophone. Réponds à la question suivante par une phrase courte et précise, sans explication longue.\nQuestion : {question}\nRéponse :",
    "max_tokens": 128,
    "questions": [
        {"id": "M01", "question": "Combien font 6 fois 7 ?", "regex": r"(?<!\d)42(?!\d)|\bquarante[- ]deux\b"},
        {"id": "M02", "question": "Quelle est la capitale de l'Espagne ?", "regex": r"\bmadrid\b"},
    ],
}


def _etat() -> dict:
    return C.load_json(ETAT, {"schema": "numenia.s61.boucle.etat/1", "session": C.SESSION, "traites": {}}) or {
        "schema": "numenia.s61.boucle.etat/1",
        "session": C.SESSION,
        "traites": {},
    }


def _ecrire_etat(etat: dict) -> None:
    C.write_json(ETAT, etat)


def empreinte_item(item: Path) -> str:
    if item.is_file():
        return C.sha256_objet({"entree": C.rel(item), "sha256": C.sha256_file(item)})
    man = item / "manifest.json"
    return C.sha256_objet({"entree": C.rel(item), "manifeste": C.sha256_file(man) if man.exists() else None, "fichiers": sorted(p.name for p in item.iterdir())[:50]})


def detecter_inbox() -> list[Path]:
    C.INBOX.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(C.INBOX.iterdir()):
        if p.name.startswith(".") or p.name.lower() in {"readme.md", "readme.txt", "traites"}:
            continue
        if p.is_dir() or p.suffix.lower() in {".json", ".gguf", ".safetensors", ".onnx", ".pt", ".pth", ".bin"}:
            out.append(p)
    return out


# ---------------------------------------------------------------------------
# Jeu minimal scelle (specialite inconnue de S60)
# ---------------------------------------------------------------------------

def jeu_min_texte() -> dict:
    if not JEU_MIN_TEXTE.exists() or not JEU_MIN_SCEL.exists():
        JEU_MIN_DIR.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(JEU_MIN_TEXTE_PAYLOAD, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        JEU_MIN_TEXTE.write_bytes(raw)
        C.write_json(
            JEU_MIN_SCEL,
            {
                "schema": "numenia.s61.scellement.jeu_min/1",
                "session": "S61",
                "nom": "texte_min",
                "scelle_le": C.now_iso(),
                "fichier": C.rel(JEU_MIN_TEXTE),
                "sha256": C.sha256_file(JEU_MIN_TEXTE),
            },
        )
    scel = C.load_json(JEU_MIN_SCEL, {}) or {}
    if C.sha256_file(JEU_MIN_TEXTE) != scel.get("sha256"):
        raise RuntimeError("jeu minimal texte modifie depuis le sceau : refus")
    return C.load_json(JEU_MIN_TEXTE, {}) or JEU_MIN_TEXTE_PAYLOAD


def eval_min_texte(fiche: dict) -> dict:
    jeu = jeu_min_texte()
    dossier = ROOT / fiche["dossier"]
    ggufs = sorted(dossier.glob("*.gguf"))
    mains = [g for g in ggufs if "mmproj" not in g.name.lower()] or ggufs
    if not mains:
        return {"statut": "non_mesure", "raison": "aucun GGUF", "ratio_pct": None, "verdict": "🔴", "ok": False}
    main = max(mains, key=lambda p: p.stat().st_size)
    spec = {"kind": "gguf_chat", "modele": C.rel(main), "mode": "chat"}
    inputs = {q["id"]: {"prompt": jeu["prompt_template"].format(question=q["question"]), "max_tokens": int(jeu["max_tokens"])} for q in jeu["questions"]}
    resp = C.call_s60_worker(spec, inputs, timeout=1200)
    if not resp.get("ok"):
        return {"statut": "erreur", "raison": str((resp.get("erreur") or {}).get("message")), "ratio_pct": None, "verdict": "🔴", "ok": False}
    justes = 0
    details = []
    for q in jeu["questions"]:
        txt = (((resp.get("sorties") or {}).get(q["id"]) or {}).get("texte") or "")
        juste = bool(re.search(q["regex"], C.normaliser(txt)))
        justes += 1 if juste else 0
        details.append({"id": q["id"], "juste": juste, "reponse": txt[:200]})
    ratio = 100.0 * justes / len(jeu["questions"])
    return {
        "statut": "mesure",
        "source": "jeu minimal scelle S61 (specialite inconnue de S60, reference = 100 % de reponses attendues)",
        "score": round(justes / len(jeu["questions"]), 4),
        "enseignant": 1.0,
        "ratio_pct": round(ratio, 2),
        "seuil": 95.0,
        "verdict": C.verdict_pour(ratio),
        "ok": ratio >= 95.0,
        "jeu": C.rel(JEU_MIN_TEXTE),
        "jeu_sha256": C.sha256_file(JEU_MIN_TEXTE),
        "details": details,
    }


# ---------------------------------------------------------------------------
# Egalite S60 (lecture seule des resultats scelles)
# ---------------------------------------------------------------------------

def egalite_s60(fiche: dict) -> dict:
    sid = fiche.get("source_id") or fiche["id"]
    tache = MAPPING_S60.get(fiche["capacite"])
    if not tache:
        return {"statut": "n/d", "raison": f"aucune competence S60 pour {fiche['capacite']}", "ratio_pct": None, "verdict": "🔴", "ok": False}
    res = C.load_json(C.S60 / "resultats.json", {}) or {}
    t = (res.get("taches") or {}).get(tache) or {}
    ens = t.get("enseignant") or {}
    org = (t.get("organes") or {}).get(sid)
    if not org:
        if tache == "texte":
            return eval_min_texte(fiche)
        return {"statut": "non_mesure", "raison": f"organe {sid} absent des resultats S60 pour {tache} et aucun jeu minimal pour cette specialite", "ratio_pct": None, "verdict": "🔴", "ok": False}
    score = org.get("score")
    if tache == "texte":
        err = C.load_json(C.S60 / "erratum.json", {}) or {}
        eo = ((err.get("texte") or {}).get("organes") or {}).get(sid)
        if eo and eo.get("score") is not None:
            score = eo["score"]
    teacher = ens.get("score")
    sens = t.get("sens") or "haut"
    if teacher is None or score is None:
        return {
            "statut": "n/d",
            "raison": "enseignant S60 non executable ou absent : egalite non mesurable (publie n/d en S60)",
            "tache": tache,
            "score": score,
            "enseignant": teacher,
            "ratio_pct": None,
            "verdict": "🔴",
            "ok": False,
        }
    if sens == "bas":
        ratio = teacher / score * 100.0 if score and score > 0 else 0.0
    else:
        ratio = score / teacher * 100.0 if teacher else 0.0
    verdict = C.verdict_pour(ratio)
    return {
        "statut": "mesure",
        "source": "resultats S60 scelles (lecture seule, jeu inchange)",
        "tache": tache,
        "score": score,
        "enseignant": teacher,
        "sens": sens,
        "ratio_pct": round(ratio, 2),
        "seuil": 95.0,
        "verdict": verdict,
        "ok": ratio >= 95.0,
        "preuve": f"data/lab/s60/preuves/{tache}__{sid.replace('/', '-')}.json",
    }


# ---------------------------------------------------------------------------
# Suites, identite, quarantaine
# ---------------------------------------------------------------------------

def _snapshot(tmp: Path) -> None:
    for rel in SNAPSHOT_PATHS:
        src = ROOT / rel
        dst = tmp / rel
        if not src.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def _restore(tmp: Path) -> None:
    for rel in SNAPSHOT_PATHS:
        src = tmp / rel
        dst = ROOT / rel
        existed = src.exists()
        if dst.exists():
            if dst.is_dir():
                shutil.rmtree(dst)
            else:
                dst.unlink()
        if existed:
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)


def _lancer(cmd: list[str], timeout: int = 1800) -> dict:
    try:
        p = subprocess.run([sys.executable, *cmd], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return {"code": p.returncode, "sortie": (p.stdout or "")[-800:], "erreur": (p.stderr or "")[-400:]}
    except subprocess.TimeoutExpired:
        return {"code": -1, "sortie": "", "erreur": f"timeout {timeout}s"}


def verifier_suites() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="s61_loop_"))
    _snapshot(tmp)
    try:
        r = _lancer(["data/lab/s56/tests/suite_s56.py"])
        s56 = C.load_json(ROOT / "data/lab/s56/tests/resultats.json", {}) or {}
        s56_res = {"code": r["code"], "passed": s56.get("passed"), "total": s56.get("total"), "ok": bool(r["code"] == 0 and s56.get("passed") == 12 and s56.get("total") == 12)}
        r = _lancer(["data/lab/s54/tests/suite_s54.py"])
        s54 = C.load_json(ROOT / "data/lab/s54/tests/resultats.json", {}) or {}
        s54_res = {"code": r["code"], "passed": s54.get("passed"), "total": s54.get("total"), "ok": bool(r["code"] == 0 and s54.get("passed") == 10 and s54.get("total") == 10)}
        r = _lancer(["sandbox/test_s46b.py"])
        s46 = C.load_json(ROOT / "data/lab/s46b/tests/suite.json", {}) or {}
        s46_res = {"code": r["code"], "passed": s46.get("green"), "total": s46.get("total"), "ok": bool(r["code"] == 0 and s46.get("green") == 10 and s46.get("total") == 10)}
    finally:
        _restore(tmp)
        shutil.rmtree(tmp, ignore_errors=True)
    ok = bool(s56_res["ok"] and s54_res["ok"] and s46_res["ok"])
    return {"s56": s56_res, "s54": s54_res, "s46b": s46_res, "ok": ok}


def verifier_identite() -> dict:
    ident = C.load_json(IDENTITE, {}) or {}
    core = C.etat_core()
    frais = ident.get("date") and (time.time() - time.mktime(time.strptime(ident["date"][:19], "%Y-%m-%dT%H:%M:%S"))) < 300 if ident.get("date") else False
    if frais and ident.get("ok"):
        return ident
    try:
        import torch  # noqa: F401
        from mycelia.core.eval import evaluate_identity
        from mycelia.core.model import load_checkpoint
        from mycelia.core.tokenizer import CoreTokenizer

        core_dir = ROOT / "data" / "lab" / "s40" / "core"
        prod = core_dir / "checkpoints" / "production.pt"
        tokenizer = CoreTokenizer(core_dir / "tokenizer.json")
        production = load_checkpoint(prod)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        production.to(device)
        production.eval()
        reference = evaluate_identity(production, tokenizer, core_dir / "identity_eval.json")
        holdout = evaluate_identity(production, tokenizer, core_dir / "identity_eval_holdout_s40.json")
        model_hash = production.all_state_hash()
        ok = bool(
            reference.get("passed") == 8
            and reference.get("questions") == 8
            and holdout.get("passed") == 6
            and holdout.get("questions") == 8
            and core["inchange"]
            and model_hash == C.MATIERE_HASH
        )
        payload = {
            "schema": "numenia.s61.identite/1",
            "session": C.SESSION,
            "date": C.now_iso(),
            "core_file_sha256": core["sha256"],
            "core_inchange": core["inchange"],
            "matiere_hash": model_hash,
            "matiere_inchangee": model_hash == C.MATIERE_HASH,
            "restitution": {"passed": reference.get("passed"), "questions": reference.get("questions")},
            "holdout": {"passed": holdout.get("passed"), "questions": holdout.get("questions")},
            "ok": ok,
        }
    except Exception as exc:  # noqa: BLE001
        payload = {"schema": "numenia.s61.identite/1", "session": C.SESSION, "date": C.now_iso(), "ok": False, "erreur": f"{type(exc).__name__}: {exc}", "core_inchange": core["inchange"]}
    C.write_json(IDENTITE, payload)
    return payload


def mettre_en_quarantaine(fiche: dict, motif: str, verdict: str = "🟡") -> dict:
    slug = fiche["id"]
    C.QUARANTAINE.mkdir(parents=True, exist_ok=True)
    note = {
        "schema": "numenia.s61.quarantaine/1",
        "session": C.SESSION,
        "organe": slug,
        "source_id": fiche.get("source_id"),
        "date": C.now_iso(),
        "motif": motif,
        "verdict_egalite": verdict,
        "jamais_integre": True,
        "raison": "un organe qui degrade le corps ou un systeme rouge est mis en quarantaine, pas cache",
    }
    C.write_json(C.QUARANTAINE / f"{slug}.json", note)
    reg = C.load_json(QUARANTAINE_REG, {"schema": "numenia.s61.quarantaine.registre/1", "session": C.SESSION, "entrees": []}) or {"entrees": []}
    reg.setdefault("entrees", []).append({"organe": slug, "date": note["date"], "motif": motif, "verdict_egalite": verdict, "note": C.rel(C.QUARANTAINE / f"{slug}.json")})
    C.write_json(QUARANTAINE_REG, reg)
    base = CFG.BASE_DIR / f"{slug}.yaml"
    if not base.exists():
        base_conf = CFG.construire_config(fiche)
        gp = C.load_json(C.LAB / "greffe" / slug / "portes.json", {}) or {}
        if gp.get("portes"):
            base_conf["portes"] = gp["portes"]
        base_conf["statut"] = "quarantaine"
        base_conf["valide_par_operateur"] = False
        base_conf["date_statut"] = note["date"]
        base_conf["raison_statut"] = motif
        base_conf.pop("_meta", None)
        base_conf["egalite"] = {k: (fiche.get("egalite_s60") or {}).get(k) for k in ("ratio_pct", "verdict", "score", "enseignant", "tache", "source")}
        CFG.ecrire_proposition(fiche, base_conf)
    fiche["config_fichier"] = C.rel(base)
    CFG.marquer_statut(slug, "quarantaine", motif)
    CFG.retirer_actif(slug)
    return note


def _maj_fiche(fiche: dict, bloc: dict) -> dict:
    fiche.update(bloc)
    C.write_json(C.LAB / "organes" / f"{fiche['id']}.json", fiche)
    md = DIS.fiche_md(fiche)
    v = fiche.get("verdict_s61") or {}
    md += "\n## Verdict S61\n\n"
    md += f"- **Verdict** : {v.get('emoji') or '—'} {v.get('libelle') or ''}\n"
    md += f"- **Statut** : {v.get('statut') or '—'}\n"
    md += f"- **Motif** : {v.get('motif') or '—'}\n"
    if v.get("ratio_pct") is not None:
        md += f"- **Egalite S60** : ratio {v.get('ratio_pct')} % (seuil 95 %)\n"
    if fiche.get("config_fichier"):
        md += f"- **Config** : `{fiche['config_fichier']}`\n"
    md += ""
    (C.LAB / "organes" / f"{fiche['id']}.md").write_text(md, encoding="utf-8")
    return fiche


def _commit_item(item: Path, fiche: dict, verdict: dict) -> str | None:
    paths = ["data/lab/s61", "configs/s61", C.rel(C.QUARANTAINE / f"{fiche['id']}.json")]
    if item.exists() and C.rel(item).startswith("models/"):
        paths.append(C.rel(item) if item.is_file() else C.rel(item))
    subprocess.run(["git", "add", "--", *[p for p in paths if (ROOT / p).exists()]], cwd=str(ROOT), capture_output=True, text=True)
    msg = f"S61 boucle : ingestion {fiche['id']} — {verdict.get('emoji')} {verdict.get('statut')}"
    p = subprocess.run(["git", "commit", "-m", msg], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode == 0:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT), capture_output=True, text=True)
        return h.stdout.strip()
    return None


def traiter_item(item: Path, auto: bool = False, faire_commit: bool = True) -> dict:
    debut = C.now_iso()
    empreinte = empreinte_item(item)
    # 1. dissection
    try:
        fiche = DIS.dessecter(item, None, faire_sonde=True)
    except Exception as exc:  # noqa: BLE001
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": item.stem, "verdict": "🔴 refusé", "emoji": "🔴", "statut": "refuse_dissection", "motif": f"dissection impossible : {type(exc).__name__}: {exc}"}
        C.journaliser(f"S61-ingestion-{item.stem}", "dissection impossible", [item], {"verdict": "🔴"})
        return rec
    slug = fiche["id"]
    sid = fiche.get("source_id") or slug
    journal_art = [C.LAB / "organes" / f"{slug}.json"]
    C.journaliser(f"S61-dissection-{slug}", "dissection terminee : fiche d'organe publiee", journal_art, {"capacite": fiche["capacite"], "sonde": bool((fiche.get("sonde") or {}).get("executee"))})

    # 2. licence
    lic = fiche.get("licence") or {}
    if not lic.get("greffe_autorisee"):
        motif = (
            "licence non commerciale detectee : " + str(lic.get("declaree"))
            if lic.get("non_commerciale")
            else "licence inconnue ou non permissive : " + str(lic.get("declaree") or "aucune")
        )
        verdict = {"emoji": "🔴", "libelle": "refusé", "statut": "refuse_licence", "motif": motif, "ratio_pct": None}
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "refuse", "raisons": [motif], "portes": None}})
        C.journaliser(f"S61-refus-licence-{slug}", motif, journal_art, {"verdict": "🔴"})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": "🔴 refusé", "emoji": "🔴", "statut": "refuse_licence", "motif": motif}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)

    # 3. executable ?
    if not (fiche.get("sonde") or {}).get("executee"):
        raison = (fiche.get("sonde") or {}).get("raison") or (fiche.get("sonde") or {}).get("erreur") or "sonde non executee"
        motif = "aucune greffe sans tunnel complet : appel isole impossible (" + str(raison) + ")"
        verdict = {"emoji": "🔴", "libelle": "refusé", "statut": "refuse_non_executable", "motif": motif, "ratio_pct": None}
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "refuse", "raisons": [motif], "portes": None}})
        C.journaliser(f"S61-refus-execution-{slug}", motif, journal_art, {"verdict": "🔴"})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": "🔴 refusé", "emoji": "🔴", "statut": "refuse_non_executable", "motif": motif}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)

    # 4. greffe tunnel S48
    conf = CFG.construire_config(fiche)
    greffe = GREFFE.greffer(fiche, conf)
    conf["portes"] = greffe["portes"]
    if not greffe["ok"]:
        portes = {k: v["ok"] for k, v in greffe["portes"].items()}
        motif = f"tunnel S48 incomplet : portes {portes}"
        verdict = {"emoji": "🔴", "libelle": "refusé", "statut": "refuse_tunnel", "motif": motif, "ratio_pct": None}
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "refuse", "raisons": [motif], "portes": greffe["portes"]}})
        C.journaliser(f"S61-refus-tunnel-{slug}", motif, [C.LAB / "greffe" / slug / "portes.json"], {"verdict": "🔴"})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": "🔴 refusé", "emoji": "🔴", "statut": "refuse_tunnel", "motif": motif}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)
    C.journaliser(f"S61-greffe-{slug}", "greffe tunnel S48 : declaree, isolee, ablatable", [C.LAB / "greffe" / slug / "manifest.json", C.LAB / "greffe" / slug / "law9-organ.json", C.LAB / "greffe" / slug / "portes.json"], {"portes": {k: v["ok"] for k, v in greffe["portes"].items()}})

    # 5. egalite S60
    egal = egalite_s60(fiche)
    fiche["egalite_s60"] = egal
    if not (egal.get("verdict") in ("🟢", "🟡") and egal.get("ratio_pct") is not None and float(egal.get("ratio_pct")) >= 85.0):
        motif = "egalite S60 🔴 sous 85 % : " + (f"ratio {egal.get('ratio_pct')} %" if egal.get("ratio_pct") is not None else str(egal.get("raison")))
        verdict = {"emoji": "🔴", "libelle": "refusé", "statut": "refuse_egalite", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "refuse", "raisons": [motif], "portes": greffe["portes"]}})
        C.journaliser(f"S61-refus-egalite-{slug}", motif, journal_art, {"verdict": "🔴", "ratio_pct": egal.get("ratio_pct")})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": "🔴 refusé", "emoji": "🔴", "statut": "refuse_egalite", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)
    emoji = egal.get("verdict") or "🟢"

    # 6. suites + identite : systeme vert obligatoire
    suites = verifier_suites()
    ident = verifier_identite()
    systeme_ok = bool(suites["ok"] and ident.get("ok"))
    if not systeme_ok:
        motif = f"systeme rouge apres ingestion : suites ok={suites['ok']}, identite ok={ident.get('ok')} ; mise en quarantaine"
        verdict = {"emoji": emoji, "libelle": "integré avec retard documenté" if emoji == "🟡" else "integré", "statut": "quarantaine", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        note = mettre_en_quarantaine(fiche, motif, emoji)
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "recuse_quarantaine", "portes": greffe["portes"]}, "suites": suites, "identite": ident, "quarantaine": note})
        C.journaliser(f"S61-quarantaine-{slug}", motif, [C.QUARANTAINE / f"{slug}.json"], {"verdict": emoji})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": f"{emoji} quarantaine", "emoji": emoji, "statut": "quarantaine", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)

    # 7. fusion : recalcul reel sur la banque v3 scellee
    try:
        bench = BENCH.recalculer(sid, sauver=False, evenement=f"ingestion {slug}")
    except Exception as exc:  # noqa: BLE001
        motif = f"recalcul du score de fusion impossible : {type(exc).__name__}: {exc} ; quarantaine par prudence"
        verdict = {"emoji": emoji, "libelle": "integré avec retard documenté" if emoji == "🟡" else "integré", "statut": "quarantaine", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        note = mettre_en_quarantaine(fiche, motif, emoji)
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "recuse_quarantaine", "portes": greffe["portes"]}, "suites": suites, "identite": ident, "quarantaine": note})
        C.journaliser(f"S61-quarantaine-{slug}", motif, [C.QUARANTAINE / f"{slug}.json"], {"verdict": emoji})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": f"{emoji} quarantaine", "emoji": emoji, "statut": "quarantaine", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)
    C.write_json(C.LAB / "fusion" / "candidats" / f"{slug}.json", bench)
    delta = bench.get("delta")
    if delta is not None and delta < 0:
        motif = f"degrade le score de fusion : {bench.get('score_global_avant')} -> {bench.get('score_global')} (delta {delta}) ; quarantaine automatique, config jamais active"
        verdict = {"emoji": emoji, "libelle": "integré avec retard documenté" if emoji == "🟡" else "integré", "statut": "quarantaine", "motif": motif, "ratio_pct": egal.get("ratio_pct")}
        BENCH._ajouter_historique(bench, f"ingestion {slug} — quarantaine (essai non applique)", sid, delta)
        note = mettre_en_quarantaine(fiche, motif, emoji)
        _maj_fiche(fiche, {"verdict_s61": verdict, "greffe": {"statut": "recuse_quarantaine", "portes": greffe["portes"]}, "suites": suites, "identite": ident, "fusion_candidat": {k: bench.get(k) for k in ("score_global", "score_global_avant", "delta")}, "quarantaine": note})
        C.journaliser(f"S61-quarantaine-{slug}", motif, [C.QUARANTAINE / f"{slug}.json", C.LAB / "fusion" / "candidats" / f"{slug}.json"], {"verdict": emoji, "delta": delta})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": f"{emoji} quarantaine", "emoji": emoji, "statut": "quarantaine", "motif": motif, "ratio_pct": egal.get("ratio_pct"), "delta_fusion": delta}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)

    # 8. integration : validation
    if not auto:
        conf["statut"] = "propose"
        conf["valide_par_operateur"] = False
        conf["egalite"] = {k: egal.get(k) for k in ("ratio_pct", "verdict", "score", "enseignant", "tache", "source")}
        conf["fusion_candidat"] = {k: bench.get(k) for k in ("score_global", "score_global_avant", "delta")}
        CFG.ecrire_proposition(fiche, conf)
        _maj_fiche(fiche, {"verdict_s61": {"emoji": emoji, "libelle": "propose (en attente de validation operateur)", "statut": "en_attente_validation", "ratio_pct": egal.get("ratio_pct")}, "greffe": {"statut": "greffe_proposee", "portes": greffe["portes"]}, "suites": suites, "identite": ident, "config_fichier": C.rel(CFG.BASE_DIR / f"{slug}.yaml")})
        C.journaliser(f"S61-proposition-{slug}", "config proposee, en attente de validation operateur (mode sans --auto)", [CFG.BASE_DIR / f"{slug}.yaml"], {"verdict": emoji})
        rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": f"{emoji} proposé", "emoji": emoji, "statut": "en_attente_validation", "ratio_pct": egal.get("ratio_pct"), "delta_fusion": delta}
        if faire_commit:
            rec["commit"] = _commit_item(item, fiche, verdict)
        return _enregistrer(rec)

    # mode --auto explicitement active : la config proposee devient valide
    resultat_applique = BENCH.appliquer(bench, sid, evenement=f"ingestion {slug}")
    if fiche["capacite"] == "texte.generer" and (delta is None or delta > 0):
        CFG.definir_actif("texte.generer", slug, sid, mode="direct")
    conf["valide_par_operateur"] = True
    conf["statut"] = "valide"
    conf["date_statut"] = C.now_iso()
    conf["raison_statut"] = "mode --auto active"
    conf["egalite"] = {k: egal.get(k) for k in ("ratio_pct", "verdict", "score", "enseignant", "tache", "source")}
    conf["fusion_candidat"] = {k: bench.get(k) for k in ("score_global", "score_global_avant", "delta")}
    conf.pop("_meta", None)
    CFG.ecrire_proposition(fiche, conf)
    # ecrire aussi la partie surcharge statut (l'operateur peut surcharger n'importe quel champ)
    over = CFG.marquer_statut(slug, "valide", "mode --auto active")
    libelle = "integré avec retard documenté" if emoji == "🟡" else "integré"
    verdict = {"emoji": emoji, "libelle": libelle, "statut": "integre", "motif": "egalite S60 >= seuil, systeme vert, fusion non degradee", "ratio_pct": egal.get("ratio_pct")}
    _maj_fiche(
        fiche,
        {
            "verdict_s61": verdict,
            "greffe": {"statut": "greffe", "portes": greffe["portes"], "manifeste": greffe["manifeste"], "law9": greffe["law9"]},
            "suites": suites,
            "identite": ident,
            "fusion_candidat": {k: bench.get(k) for k in ("score_global", "score_global_avant", "delta")},
            "fusion_apres": {k: resultat_applique.get(k) for k in ("score_global", "mode_texte", "organe_texte", "date")},
            "config_fichier": C.rel(CFG.BASE_DIR / f"{slug}.yaml"),
            "surcharge_fichier": C.rel(CFG.SURCH_DIR / f"{slug}.yaml"),
        },
    )
    C.journaliser(f"S61-integration-{slug}", f"organe integre ({libelle}) ; score fusion {resultat_applique.get('score_global')} (delta {delta})", [C.LAB / "organes" / f"{slug}.json", C.LAB / "fusion" / "resultat.json", CFG.BASE_DIR / f"{slug}.yaml"], {"verdict": emoji, "delta": delta})
    rec = {"date": debut, "empreinte": empreinte, "entree": C.rel(item), "id": slug, "source_id": sid, "verdict": f"{emoji} {libelle}", "emoji": emoji, "statut": "integre", "ratio_pct": egal.get("ratio_pct"), "delta_fusion": delta, "score_fusion": resultat_applique.get("score_global")}
    if faire_commit:
        rec["commit"] = _commit_item(item, fiche, verdict)
    return _enregistrer(rec)


def _enregistrer(rec: dict) -> dict:
    reg = C.load_json(VERDICTS, {"schema": "numenia.s61.verdicts/1", "session": C.SESSION, "entrees": []}) or {"entrees": []}
    reg.setdefault("entrees", []).append(rec)
    C.write_json(VERDICTS, reg)
    return rec


def once(auto: bool = False, faire_commit: bool = True, verbeux: bool = True) -> list[dict]:
    etat = _etat()
    resultats = []
    for item in detecter_inbox():
        emp = empreinte_item(item)
        if emp in etat.get("traites", {}):
            continue
        rec = traiter_item(item, auto=auto, faire_commit=faire_commit)
        etat.setdefault("traites", {})[emp] = {"id": rec.get("id"), "date": rec.get("date"), "verdict": rec.get("verdict"), "statut": rec.get("statut"), "motif": rec.get("motif"), "commit": rec.get("commit")}
        _ecrire_etat(etat)
        resultats.append(rec)
        if verbeux:
            print(json.dumps({k: rec.get(k) for k in ("id", "verdict", "statut", "ratio_pct", "delta_fusion", "commit", "motif")}, ensure_ascii=False))
    if verbeux and not resultats:
        print("inbox : aucun nouvel element")
    return resultats


def desactiver(slug: str) -> dict:
    fiche = C.load_json(C.LAB / "organes" / f"{slug}.json", {}) or {}
    motif = "desactivation manuelle par l'operateur (ablation de service)"
    if fiche:
        fiche["verdict_s61"] = {"emoji": "🟡", "libelle": "desactive", "statut": "desactive", "motif": motif, "ratio_pct": (fiche.get("egalite_s60") or {}).get("ratio_pct")}
        _maj_fiche(fiche, {})
    CFG.marquer_statut(slug, "quarantaine", motif)
    retires = CFG.retirer_actif(slug)
    C.journaliser(f"S61-desactivation-{slug}", motif, [CFG.ACTIF_FILE], {"capacites_retirees": retires})
    return {"organe": slug, "desactive": True, "capacites_retirees": retires, "motif": motif}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--boucle", type=float, default=None, help="intervalle en secondes")
    ap.add_argument("--auto", action="store_true", help="applique les configs sans validation manuelle (explicitement active)")
    ap.add_argument("--sans-commit", action="store_true")
    ap.add_argument("--desactiver", default=None)
    ap.add_argument("--statut", action="store_true")
    args = ap.parse_args()
    if args.desactiver:
        print(json.dumps(desactiver(args.desactiver), ensure_ascii=False))
        return 0
    if args.statut:
        etat = _etat()
        print(json.dumps({"traites": len(etat.get("traites", {})), "entrees": etat.get("traites", {}), "verdicts": C.load_json(VERDICTS, {}), "quarantaine": C.load_json(QUARANTAINE_REG, {}), "fusion": BENCH.statut()}, ensure_ascii=False, indent=1)[:4000])
        return 0
    if args.boucle is not None:
        print(f"boucle S61 : intervalle {args.boucle}s (Ctrl+C pour arreter)")
        try:
            while True:
                once(auto=args.auto, faire_commit=not args.sans_commit)
                time.sleep(max(1.0, float(args.boucle)))
        except KeyboardInterrupt:
            print("boucle S61 arretee")
        return 0
    if args.once:
        res = once(auto=args.auto, faire_commit=not args.sans_commit)
        return 0 if all(r.get("statut") != "erreur" for r in res) else 1
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
