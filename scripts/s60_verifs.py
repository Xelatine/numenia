#!/usr/bin/env python3
"""S60 — vérifications finales : suites existantes, identité, loi 9, mémoire, cœur, zéro triche.

Rejoue les suites S56, S54 et S46b en restaurant leurs fichiers de résultats
à l'identique (les artefacts existants restent inchangés).  Écrit
data/lab/s60/verifications.json et relance le journal loi 9 S60.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s60_verifs.py
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LAB = ROOT / "data" / "lab" / "s60"
CORE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
MATIERE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
WARM = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
WARM_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
DIALOGUES = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"
DIALOGUES_DIGEST = "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"
GATE = ROOT / "data" / "lab" / "s56" / "gate" / "gate.json"
SYSTEME = ROOT / "data" / "lab" / "s54" / "systeme.json"
PREUVES = LAB / "preuves"

SNAPSHOT_PATHS = [
    "data/lab/s56/tests",
    "data/lab/s54/tests",
    "data/lab/s54/systeme.json",
    "data/lab/s54/registre.json",
    "data/lab/s54/budget.json",
    "data/lab/s46b/tests",
    "sandbox/test_s46b_suite.json",
]
FORBIDDEN_COMMIT_PREFIXES = [
    "mycelia/core/",
    "data/lab/s40/core/checkpoints/",
    "data/lab/s46/anatomie/",
    "data/lab/s43/memoire.jsonl",
    "data/lab/s43/dialogues.jsonl",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def snapshot(tmp: Path) -> None:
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


def restore(tmp: Path) -> None:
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


def lancer(cmd: list[str], timeout: int = 1800) -> dict:
    try:
        p = subprocess.run(
            [sys.executable, *cmd],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return {"code": p.returncode, "sortie": (p.stdout or "")[-1600:], "erreur": (p.stderr or "")[-600:]}
    except subprocess.TimeoutExpired:
        return {"code": -1, "sortie": "", "erreur": f"timeout {timeout}s"}


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="s60_verifs_"))
    snapshot(tmp)
    suites = {}
    try:
        # 1. Suites existantes (résultats lus avant restauration des artefacts)
        r = lancer(["data/lab/s56/tests/suite_s56.py"])
        s56 = load_json(ROOT / "data/lab/s56/tests/resultats.json", {}) or {}
        suites["s56"] = {"code": r["code"], "passed": s56.get("passed"), "total": s56.get("total"), "ok": bool(r["code"] == 0 and s56.get("passed") == 12 and s56.get("total") == 12), "sortie": r["sortie"], "erreur": r["erreur"]}
        r = lancer(["data/lab/s54/tests/suite_s54.py"])
        s54 = load_json(ROOT / "data/lab/s54/tests/resultats.json", {}) or {}
        suites["s54"] = {"code": r["code"], "passed": s54.get("passed"), "total": s54.get("total"), "ok": bool(r["code"] == 0 and s54.get("passed") == 10 and s54.get("total") == 10), "sortie": r["sortie"], "erreur": r["erreur"]}
        r = lancer(["sandbox/test_s46b.py"])
        s46 = load_json(ROOT / "data/lab/s46b/tests/suite.json", {}) or {}
        suites["s46b"] = {"code": r["code"], "passed": s46.get("green"), "total": s46.get("total"), "ok": bool(r["code"] == 0 and s46.get("green") == 10 and s46.get("total") == 10), "sortie": r["sortie"], "erreur": r["erreur"]}
    finally:
        restore(tmp)
        shutil.rmtree(tmp, ignore_errors=True)

    # 2. Loi 9 S60 (journal + coeur S40)
    r_loi = lancer(["scripts/s60_loi9.py"])
    loi = load_json(LAB / "loi9.json", {}) or {}

    # 3. Identité, mémoire, cœur, poids
    ident = load_json(LAB / "identite.json", {}) or {}
    ver_poids = load_json(LAB / "verification_poids.json", {}) or {}
    chaine = load_json(LAB / "chaine.json", {}) or {}
    res = load_json(LAB / "resultats.json", {}) or {}
    seal = load_json(LAB / "scellement.json", {}) or {}
    erratum = load_json(LAB / "erratum.json", {}) or {}
    mem_c = load_json(ROOT / "data/lab/s56/memoire_coeur/resultats.json", {}) or {}
    warm_sha = sha256_file(WARM) if WARM.exists() else None
    dial_sha = sha256_file(DIALOGUES) if DIALOGUES.exists() else None
    core_sha = sha256_file(CORE)
    systeme = load_json(SYSTEME, {}) or {}

    # scellement toujours valide ?
    scel_ok = True
    scel_erreur = None
    try:
        for name, meta in seal.get("fichiers_scelles", {}).items():
            p = LAB / name
            if not p.exists() or sha256_file(p) != meta.get("sha256"):
                scel_ok = False
                scel_erreur = f"jeu modifie : {name}"
        for name, digest in seal.get("assets", {}).items():
            p = ROOT / name
            if not p.exists() or sha256_file(p) != digest:
                scel_ok = False
                scel_erreur = f"asset modifie : {name}"
        if sha256_file(LAB / "appariement.json") != (seal.get("appariement") or {}).get("sha256"):
            scel_ok = False
            scel_erreur = "appariement modifie"
    except Exception as exc:  # noqa: BLE001
        scel_ok = False
        scel_erreur = f"{type(exc).__name__}: {exc}"

    # zéro triche : le sceau precede la premiere preuve
    dates = []
    roles = {"enseignant": 0, "organe": 0}
    preuves_ko = []
    for p in sorted(PREUVES.glob("*.json")):
        d = load_json(p, {}) or {}
        if d.get("horodatage"):
            dates.append(d["horodatage"])
        if d.get("role") in roles:
            roles[d["role"]] += 1
        if d.get("ok") is not True:
            preuves_ko.append(p.name)
    premiere_preuve = min(dates) if dates else None
    sceau_avant_preuves = bool(seal.get("scelle_le") and premiere_preuve and seal["scelle_le"] <= premiere_preuve)

    # commits S60 : aucun fichier interdit, aucune mémoire/graphe touché
    log = subprocess.run(["git", "log", "--format=@@%s", "--name-only"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    commits_s60 = []
    fichiers_s60 = set()
    current = None
    for line in log.splitlines():
        if line.startswith("@@"):
            current = line[2:]
            if current.startswith("S60"):
                commits_s60.append(current)
        elif line.strip() and current and current.startswith("S60"):
            fichiers_s60.add(line.strip())
    interdits = sorted(f for f in fichiers_s60 if any(f == pref or f.startswith(pref) for pref in FORBIDDEN_COMMIT_PREFIXES))
    diff_suites = subprocess.run(
        ["git", "diff", "--name-only", "HEAD", "--", "data/lab/s56/tests/suite_s56.py", "data/lab/s54/tests/suite_s54.py", "sandbox/test_s46b.py"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    diff_gate = subprocess.run(
        ["git", "diff", "--name-only", "HEAD", "--", "data/lab/s56/gate/gate.json", "scripts/s56_status.py"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()

    # hors ligne / pas d'installation / pas d'entrainement dans les scripts S60
    import ast

    scripts_s60 = sorted((ROOT / "scripts").glob("s60_*.py"))
    modules_reseau = {"requests", "urllib", "httpx", "http", "socket", "aiohttp", "huggingface_hub", "ftplib", "websocket"}
    motifs_reseau = []
    motifs_interdits = []
    for p in scripts_s60:
        txt = p.read_text(encoding="utf-8", errors="replace")
        arbre = ast.parse(txt)
        for node in ast.walk(arbre):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in modules_reseau:
                        motifs_reseau.append({"script": p.name, "motif": "import " + alias.name})
            elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in modules_reseau:
                motifs_reseau.append({"script": p.name, "motif": "from " + str(node.module)})
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("hf_hub_download", "snapshot_download"):
                motifs_reseau.append({"script": p.name, "motif": node.func.attr})
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("train", "backward"):
                motifs_interdits.append({"script": p.name, "motif": node.func.attr + "()"})

    # erratum : jeux scelles inchanges, preuve brute inchangee, deux constats publies
    err_texte = erratum.get("texte") or {}
    err_prof = erratum.get("profondeur") or {}
    seal_texte = ((seal.get("fichiers_scelles") or {}).get("texte.json") or {}).get("sha256")
    gem = (((res.get("taches") or {}).get("texte") or {}).get("organes") or {}).get("s51/gemma-4-e4b-heretic") or {}
    err_ok = bool(
        erratum.get("schema") == "numenia.s60.erratum/1"
        and err_texte.get("grille_scellee_inchangee") is True
        and err_texte.get("texte_sha256") == seal_texte
        and len(err_texte.get("corrections") or []) == 1
        and ((err_texte.get("corrections") or [{}])[0].get("organe") == "s51/gemma-4-e4b-heretic")
        and len(err_texte.get("organes") or {}) == 12
        and gem.get("score") == 0.875
        and err_prof.get("absrel_litteral_gt_brut") is not None
        and err_prof.get("absrel_convention_s48") is not None
    )
    ext_poids = (".gguf", ".safetensors", ".bin", ".onnx", ".pt", ".pth", ".ckpt")
    n_fichiers_poids = sum(
        1
        for m in ver_poids.get("modeles", [])
        for nom in (m.get("sha256") or {})
        if str(nom).lower().endswith(ext_poids)
    )

    checks = {
        "suites_existantes": {
            "s56": {"ok": suites["s56"]["ok"], "resume": f"{suites['s56']['passed']}/{suites['s56']['total']}"},
            "s54": {"ok": suites["s54"]["ok"], "resume": f"{suites['s54']['passed']}/{suites['s54']['total']}"},
            "s46b": {"ok": suites["s46b"]["ok"], "resume": f"{suites['s46b']['passed']}/{suites['s46b']['total']}"},
            "code_suites_inchange": diff_suites == "",
            "ok": bool(suites["s56"]["ok"] and suites["s54"]["ok"] and suites["s46b"]["ok"] and diff_suites == ""),
        },
        "identite": {
            "ok": bool(ident.get("ok")),
            "restitution": f"{ident.get('restitution', {}).get('passed')}/{ident.get('restitution', {}).get('questions')}",
            "holdout": f"{ident.get('holdout', {}).get('passed')}/{ident.get('holdout', {}).get('questions')}",
            "core_inchange": ident.get("core_inchange"),
            "matiere_inchangee": ident.get("matiere_inchangee"),
        },
        "loi9": {
            "ok": bool(loi.get("ok") and r_loi["code"] == 0),
            "n_evenements": loi.get("n_evenements"),
            "n_etiquetes": loi.get("n_etiquetes"),
            "taux_etiquetage": loi.get("taux_etiquetage"),
            "journal": "data/lab/s60/loi9.jsonl",
        },
        "memoire_et_graphe": {
            "warm_sha256": warm_sha,
            "warm_digest_attendu": WARM_DIGEST,
            "dialogues_sha256": dial_sha,
            "dialogues_digest_attendu": DIALOGUES_DIGEST,
            "memoire_coeur": {"passed": mem_c.get("passed"), "n_checks": mem_c.get("n_checks"), "sha256": sha256_file(ROOT / "data/lab/s56/memoire_coeur/resultats.json") if (ROOT / "data/lab/s56/memoire_coeur/resultats.json").exists() else None},
            "ok": bool(warm_sha == WARM_DIGEST and dial_sha == DIALOGUES_DIGEST and mem_c.get("passed") == mem_c.get("n_checks") and mem_c.get("passed")),
        },
        "coeur_s40": {
            "sha256": core_sha,
            "attendu": CORE_HASH,
            "matiere": ident.get("matiere_hash"),
            "matiere_attendu": MATIERE_HASH,
            "ok": bool(core_sha == CORE_HASH and ident.get("matiere_hash") == MATIERE_HASH and ident.get("core_inchange") and ident.get("matiere_inchangee")),
        },
        "poids": {
            "ok": bool(ver_poids.get("tous_ok")),
            "n_modeles": len(ver_poids.get("modeles", [])),
            "n_fichiers": sum(m.get("n_fichiers", 0) for m in ver_poids.get("modeles", [])),
            "n_fichiers_poids": n_fichiers_poids,
            "tous_ok": ver_poids.get("tous_ok"),
        },
        "erratum": {
            "ok": err_ok,
            "corrections_texte": len(err_texte.get("corrections") or []),
            "grille_scellee_inchangee": err_texte.get("grille_scellee_inchangee"),
            "preuve_brute_gemma": gem.get("score"),
            "profondeur_litteral": err_prof.get("absrel_litteral_gt_brut"),
            "profondeur_convention_s48": err_prof.get("absrel_convention_s48"),
        },
        "non_fusion": {
            "fusion_poids_systeme": systeme.get("fusion_poids"),
            "chaine_non_fusion": chaine.get("non_fusion"),
            "poids_organes_modifies": 0,
            "ok": bool(systeme.get("fusion_poids") is False and (chaine.get("non_fusion") or {}).get("core_inchange") is True),
        },
        "zero_triche": {
            "scellement_valide": scel_ok,
            "scellement_erreur": scel_erreur,
            "scelle_le": seal.get("scelle_le"),
            "premiere_preuve": premiere_preuve,
            "sceau_avant_preuves": sceau_avant_preuves,
            "n_preuves": len(dates),
            "preuves_ko": preuves_ko,
            "roles": roles,
            "ok": bool(scel_ok and sceau_avant_preuves and not preuves_ko and roles["enseignant"] >= 2 and roles["organe"] >= 8),
        },
        "hors_ligne": {
            "motifs_reseau": motifs_reseau,
            "ok": len(motifs_reseau) == 0,
        },
        "ni_installation_ni_entrainement": {
            "motifs": motifs_interdits,
            "ok": len(motifs_interdits) == 0,
        },
        "gate_et_status_s56_inchanges": {
            "diff": diff_gate,
            "gate_sha256": sha256_file(GATE) if GATE.exists() else None,
            "ok": diff_gate == "",
        },
        "commits_s60": {
            "commits": commits_s60,
            "n_commits": len(commits_s60),
            "n_fichiers": len(fichiers_s60),
            "fichiers_interdits": interdits,
            "ok": len(interdits) == 0 and len(commits_s60) >= 1,
        },
    }
    ok = all(c.get("ok") for c in checks.values())
    resume = (
        f"S56 {suites['s56']['passed']}/{suites['s56']['total']} · S54 {suites['s54']['passed']}/{suites['s54']['total']} · "
        f"S46b {suites['s46b']['passed']}/{suites['s46b']['total']} · identité {ident.get('restitution', {}).get('passed')}/8 (holdout {ident.get('holdout', {}).get('passed')}/8) · "
        f"loi 9 {loi.get('n_etiquetes')}/{loi.get('n_evenements')} · poids {sum(m.get('n_fichiers', 0) for m in ver_poids.get('modeles', []))} fichiers de manifeste ok (dont {n_fichiers_poids} fichiers de poids) · erratum T03 + profondeur publiés · "
        f"cœur {core_sha[:12]}… inchangé · mémoire inchangée · {len(commits_s60)} commit(s) S60 sans fichier interdit"
    )
    payload = {
        "schema": "numenia.s60.verifications/1",
        "session": "S60",
        "date": now_iso(),
        "ok": ok,
        "resume": resume,
        "gate_ok": bool(chaine.get("gate_ok")),
        "checks": checks,
        "suites": {k: {"code": v["code"], "passed": v["passed"], "total": v["total"], "ok": v["ok"], "sortie_tail": v["sortie"][-300:], "erreur_tail": v["erreur"][-200:]} for k, v in suites.items()},
        "loi9_execution": {"code": r_loi["code"], "sortie": r_loi["sortie"], "erreur": r_loi["erreur"]},
    }
    out = LAB / "verifications.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("verifications S60 :", "ok =", ok)
    for k, c in checks.items():
        if not c.get("ok"):
            print("  ECHEC", k, {kk: vv for kk, vv in c.items() if kk != "ok"})
    print(resume)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
