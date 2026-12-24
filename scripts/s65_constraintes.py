#!/usr/bin/env python3
"""S65 — revalidation independante des suites et des contraintes dures.

- Snapshot des dossiers de suites dans le dossier temporaire systeme, execution des
  trois suites, lecture des resultats, restauration a l'identique, verification des hash.
- Digests S43 memoire/dialogues et coeur S40 production.pt.
- S64 inchange : comparaison octet a octet de tous les fichiers touches par S64 avec le commit de cloture ddb47ff.
- S65 hors ligne : scan AST des scripts s65_*, aucune bibliotheque/client reseau.
- Aucun push : origin/main reste d53b8bd ; les commits S65 ne touchent que scripts/s65_* et data/lab/s65/**.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402

BASELINE_S64 = S.BASELINE_S64
BASELINE_S62 = "f71fb2a"
ORIGIN_ATTENDU = S.ORIGIN_ATTENDU

SUITES = [
    ("S56", ROOT / "data/lab/s56", ROOT / "data/lab/s56/tests/suite_s56.py", "data/lab/s56/tests/resultats.json", 12),
    ("S54", ROOT / "data/lab/s54", ROOT / "data/lab/s54/tests/suite_s54.py", "data/lab/s54/tests/resultats.json", 10),
    ("S46b", ROOT / "data/lab/s46b", ROOT / "sandbox/test_s46b.py", "data/lab/s46b/tests/suite.json", 10),
]


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _tree_hash(d: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    for p in sorted(d.rglob("*")):
        if p.is_file():
            rel = p.relative_to(d).as_posix()
            data = p.read_bytes()
            h.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0" + _sha_bytes(data).encode() + b"\n")
            n += 1
    return h.hexdigest(), n


def _resume_resultat(nom: str, donnees: dict, attendu: int) -> dict:
    if nom == "S56":
        details = [{"id": r.get("id"), "ok": bool(r.get("ok"))} for r in donnees.get("resultats", [])]
        return {"passed": donnees.get("passed"), "total": donnees.get("total"), "ok": donnees.get("ok"),
                "attendu": attendu, "details": details, "ids": [d["id"] for d in details]}
    if nom == "S54":
        details = [{"id": r.get("id"), "ok": bool(r.get("ok"))} for r in donnees.get("tests", [])]
        return {"passed": donnees.get("passed"), "total": donnees.get("total"), "failed": donnees.get("failed"),
                "attendu": attendu, "details": details, "ids": [d["id"] for d in details]}
    details = [{"id": k, "ok": bool(v.get("ok"))} for k, v in (donnees.get("tests") or {}).items()]
    return {"green": donnees.get("green"), "total": donnees.get("total"), "wall_seconds": donnees.get("wall_seconds"),
            "attendu": attendu, "details": details, "ids": [d["id"] for d in details]}


def _suites() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="s65_constraintes_"))
    sauvegardes = []
    info = {}
    try:
        for nom, dossier, script, resultat_rel, attendu in SUITES:
            avant_hash, avant_n = _tree_hash(dossier)
            backup = tmp / nom
            shutil.copytree(dossier, backup)
            sauvegardes.append((nom, dossier, backup, avant_hash, avant_n))
            env = dict(os.environ)
            env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
            debut = time.perf_counter()
            try:
                p = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), env=env, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=420)
                code, sortie, err = p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
            except subprocess.TimeoutExpired as exc:
                code, sortie, err = -9, (exc.stdout or "") if isinstance(exc.stdout, str) else "", "TIMEOUT"
            duree = round(time.perf_counter() - debut, 2)
            chemin_res = ROOT / resultat_rel
            donnees = S.load_json(chemin_res, {}) or {}
            resume = _resume_resultat(nom, donnees, attendu)
            ok_nombre = attendu == 12 and resume.get("passed") == 12 if nom == "S56" else (
                attendu == 10 and resume.get("passed") == 10 if nom == "S54" else resume.get("green") == 10)
            info[nom] = {
                "script": S.rel(script), "resultat": resultat_rel, "code_retour": code, "duree_s": duree,
                "resume": resume, "sortie_tail": sortie[-700:], "erreur_tail": err[-500:],
                "attendu": attendu, "ok_nombre": bool(ok_nombre),
                "snapshot_avant": {"hash": avant_hash, "n_fichiers": avant_n},
            }
    finally:
        # Restauration inconditionnelle des dossiers de suites a l'identique.
        for nom, dossier, backup, avant_hash, avant_n in sauvegardes:
            if dossier.exists():
                shutil.rmtree(dossier)
            shutil.copytree(backup, dossier)
            apres_hash, apres_n = _tree_hash(dossier)
            info.setdefault(nom, {})["snapshot_apres"] = {"hash": apres_hash, "n_fichiers": apres_n}
            info[nom]["restaure_identique"] = bool(apres_hash == avant_hash and apres_n == avant_n)
        shutil.rmtree(tmp, ignore_errors=True)
    return info


def _s64_inchange() -> dict:
    rc, noms, err = S.git("diff", "--name-only", BASELINE_S62, BASELINE_S64)
    fichiers = [x.strip() for x in noms.splitlines() if x.strip()]
    resultats = []
    for rel in fichiers:
        show = subprocess.run(["git", "show", f"{BASELINE_S64}:{rel}"], cwd=str(ROOT), capture_output=True)
        p = ROOT / rel
        if show.returncode != 0:
            resultats.append({"fichier": rel, "statut_base": "absent", "ok": not p.exists()})
            continue
        base_brut = show.stdout
        cur_brut = p.read_bytes() if p.is_file() else None
        if cur_brut is None:
            resultats.append({"fichier": rel, "sha_base": _sha_bytes(base_brut), "sha_actuel": None, "ok": False})
            continue
        if b"\x00" in base_brut or b"\x00" in cur_brut:
            attendu, actuel = _sha_bytes(base_brut), _sha_bytes(cur_brut)
            brut_identique = attendu == actuel
        else:
            # Le worktree Windows est en CRLF alors que le blob Git est en LF (checkout autocrlf) :
            # on compare le contenu canonique (fins de ligne normalisees), et on garde trace du brut.
            attendu = _sha_bytes(base_brut.replace(b"\r\n", b"\n"))
            actuel = _sha_bytes(cur_brut.replace(b"\r\n", b"\n"))
            brut_identique = base_brut == cur_brut
        resultats.append({"fichier": rel, "sha_base": attendu, "sha_actuel": actuel, "brut_identique": brut_identique, "ok": attendu == actuel})
    rc2, diff_head, _ = S.git("diff", "--name-only", BASELINE_S64, "HEAD", "--", *fichiers)
    rc3, statut, _ = S.git("status", "--porcelain", "--untracked-files=all", "--", *fichiers)
    rc4, journal, _ = S.git("log", "--oneline", "-1", BASELINE_S64)
    return {
        "fichiers_touches_par_s64": len(fichiers), "identiques": sum(1 for r in resultats if r["ok"]),
        "bruts_identiques": sum(1 for r in resultats if r.get("brut_identique")),
        "normalisation_fins_de_ligne": "worktree Windows CRLF vs blob Git LF (checkout autocrlf) : comparaison du contenu canonique CRLF->LF ; git diff et git status sont vides",
        "divergents": [r for r in resultats if not r["ok"]][:30],
        "commit_cloture": journal, "commit_existe": rc4 == 0 and journal.startswith(BASELINE_S64),
        "diff_base_head_sur_fichiers_s64": [x for x in diff_head.splitlines() if x.strip()],
        "statut_worktree_sur_fichiers_s64": [x for x in statut.splitlines() if x.strip()],
        "details": [{"fichier": r["fichier"], "ok": r["ok"], "sha_actuel": r.get("sha_actuel")} for r in resultats],
    }


def _scan_offline() -> dict:
    interdits = {"requests", "urllib", "urllib3", "http", "httpx", "aiohttp", "ftplib", "smtplib", "telnetlib",
                 "websockets", "websocket", "openai", "anthropic", "boto3", "paramiko", "webbrowser", "pycurl"}
    fichiers = sorted((ROOT / "scripts").glob("s65_*.py"))
    rapport = []
    problemes = []
    for p in fichiers:
        src = p.read_text(encoding="utf-8", errors="replace")
        try:
            arbre = ast.parse(src)
        except SyntaxError as exc:
            problemes.append({"fichier": S.rel(p), "erreur": f"SyntaxError: {exc}"})
            continue
        imports = set()
        for n in ast.walk(arbre):
            if isinstance(n, ast.Import):
                for a in n.names:
                    imports.add(a.name.split(".")[0])
            elif isinstance(n, ast.ImportFrom) and n.module:
                imports.add(n.module.split(".")[0])
        mauvais = sorted(imports & interdits)
        socket_import = "socket" in imports
        socket_ok = (not socket_import) or p.name == "s65_d_constructeur.py"
        if p.name == "s65_d_constructeur.py":
            # le seul usage autorise est l'instrumentation qui bloque socket.connect / create_connection
            if "refuser_connect" not in src or "refuser_create_connection" not in src:
                socket_ok = False
        urls = [u for u in re.findall(r"https?://[^\s\"'<>)]+", src) if not re.match(r"https?://(127\.0\.0\.1|localhost)(:|\b)", u)]
        # s65_constraintes.py est le scanner lui-meme : sa liste de motifs contient les mots recherches.
        shell_reseau = [] if p.name == "s65_constraintes.py" else [m for m in ("curl ", "wget ", "Invoke-WebRequest", "Start-BitsTransfer") if m in src]
        if mauvais or not socket_ok or urls or shell_reseau:
            problemes.append({"fichier": S.rel(p), "imports_interdits": mauvais, "socket": socket_import,
                              "socket_autorise": socket_ok, "urls_externes": urls, "shell_reseau": shell_reseau})
        rapport.append({"fichier": S.rel(p), "imports": sorted(imports), "socket": socket_import, "socket_ok": socket_ok,
                        "urls_externes": urls, "shell_reseau": shell_reseau, "ok": not (mauvais or not socket_ok or urls or shell_reseau)})
    return {"fichiers_scannes": [S.rel(p) for p in fichiers], "n_fichiers": len(fichiers), "details": rapport, "problemes": problemes,
            "ok": bool(fichiers) and not problemes}


def executer() -> dict:
    Ctl = []

    # K1-01 : suites revalidees par execution independante
    info = _suites()
    tous = all(v.get("ok_nombre") and v.get("restaure_identique") and v.get("code_retour") == 0 for v in info.values())
    Ctl.append(S.controle(
        "K1-01", "Les suites S56 (12/12), S54 (10/10) et S46b (10/10) sont revalidees integralement et les dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure",
        "Execution independante des trois scripts de suite dans des sous-processus separes, avec snapshot complet des dossiers data/lab/s56, data/lab/s54, data/lab/s46b dans le dossier temporaire systeme avant execution, lecture des fichiers de resultats produits, puis restauration inconditionnelle et verification des hash d'arbre avant/apres.",
        {"suites": info, "restauration": "dossiers de suites restaures a l'identique (hash d'arbre avant == apres)"},
        "Corriger la suite en echec ou l'environnement d'execution puis relancer la suite independamment.",
    ))

    # K1-02 : digests S43 et coeur S40
    attendus = {
        "data/lab/s43/memoire.jsonl": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e",
        "data/lab/s43/dialogues.jsonl": "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee",
        "data/lab/s40/core/checkpoints/production.pt": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e",
    }
    mesures = {rel: S.sha256_file(ROOT / rel) for rel in attendus}
    ok_digests = all(mesures[k] == v for k, v in attendus.items())
    Ctl.append(S.controle(
        "K1-02", "Les digests memoire S43, dialogues S43 et coeur S40 sont inchanges",
        "PASS" if ok_digests else "ECHEC", "majeure",
        "Calcul SHA-256 direct des trois fichiers sur disque et comparaison aux digests de reference publies (S56/S40).",
        {"attendus": attendus, "mesures": mesures, "identiques": ok_digests},
        "Restaurer les fichiers depuis la reference scellee ; ne jamais ecraser la memoire ni le coeur.",
    ))

    # K1-03 : S64 inchange
    s64 = _s64_inchange()
    ok_s64 = bool(s64["fichiers_touches_par_s64"] > 0 and s64["identiques"] == s64["fichiers_touches_par_s64"]
                  and not s64["diff_base_head_sur_fichiers_s64"] and not s64["statut_worktree_sur_fichiers_s64"]
                  and s64["commit_existe"])
    Ctl.append(S.controle(
        "K1-03", "S64 est intacte : aucun fichier touche par S64 n'a ete modifie (ni par les commits S65, ni dans le worktree)",
        "PASS" if ok_s64 else "ECHEC", "majeure",
        "Enumeration git de tous les fichiers changes entre la baseline S62 f71fb2a et la cloture S64 ddb47ff ; comparaison SHA-256 du contenu canonique (fins de ligne CRLF du worktree Windows normalisees en LF comme le blob Git, binaires compares bruts) de chaque fichier courant avec son contenu au commit ddb47ff ; verification git diff ddb47ff..HEAD et git status sur ces memes fichiers.",
        {"fichiers_verifies": s64["fichiers_touches_par_s64"], "identiques": s64["identiques"], "divergents": s64["divergents"],
         "commit_cloture": s64["commit_cloture"], "diff_base_head": s64["diff_base_head_sur_fichiers_s64"],
         "statut_worktree": s64["statut_worktree_sur_fichiers_s64"], "details": s64["details"]},
        "Restaurer les fichiers S64 depuis ddb47ff ; les correctifs S65 ne sont pas appliques.",
    ))

    # K1-04 : offline scan
    scan = _scan_offline()
    Ctl.append(S.controle(
        "K1-04", "Les scripts S65 sont 100 % hors ligne : aucune bibliotheque cliente reseau, aucune URL externe, aucun appel curl/wget",
        "PASS" if scan["ok"] else "ECHEC", "majeure",
        "Analyse AST des imports de chaque scripts/s65_*.py, recherche des schemas http(s) externes hors 127.0.0.1/localhost, recherche des commandes shell reseau ; seul s65_d_constructeur.py importe socket, uniquement pour instrumenter et refuser socket.connect/create_connection.",
        {"n_fichiers_scannes": scan["n_fichiers"], "fichiers": scan["fichiers_scannes"], "problemes": scan["problemes"],
         "details": scan["details"]},
        "Retirer toute dependance ou appel reseau des scripts S65.",
    ))

    # K1-05 : commits S65 limites aux artefacts S65
    rc, noms, _ = S.git("log", "--name-only", "--format=", f"{BASELINE_S64}..HEAD")
    modifies = sorted({x.strip() for x in noms.splitlines() if x.strip()})
    hors = [f for f in modifies if not (f.startswith("scripts/s65_") or f.startswith("data/lab/s65/"))]
    Ctl.append(S.controle(
        "K1-05", "Les commits S65 ne touchent que les scripts s65_* et les artefacts data/lab/s65/** (aucune reparation S64)",
        "PASS" if not hors and modifies else "ECHEC", "majeure",
        "Liste git de tous les fichiers modifies ou ajoutes entre ddb47ff et HEAD ; filtre par prefixe autorise scripts/s65_ et data/lab/s65/.",
        {"n_fichiers_modifies": len(modifies), "fichiers": modifies, "hors_perimetre_s65": hors},
        "Sortir du perimetre S65 tout fichier hors scripts/s65_* ou data/lab/s65/** ; reverifier S64.",
    ))

    # K1-06 : pas de push
    rc, origin, _ = S.git("rev-parse", "origin/main")
    rc2, head, _ = S.git("rev-parse", "HEAD")
    rc3, branche, _ = S.git("branch", "--show-current")
    ok_origin = bool(origin.startswith(ORIGIN_ATTENDU))
    Ctl.append(S.controle(
        "K1-06", "Aucun push n'a ete effectue : origin/main reste a d53b8bd",
        "PASS" if ok_origin else "ECHEC", "majeure",
        "Lecture directe de git rev-parse origin/main, HEAD et de la branche courante ; comparaison a la reference attendue d53b8bd.",
        {"origin_main": origin, "origin_attendu": ORIGIN_ATTENDU, "head_au_moment_du_controle": head, "branche": branche,
         "commits_avance_locale": S.git("rev-list", "--count", f"origin/main..HEAD")[1],
         "note": "Le commit de publication du rapport et de constraintes.json peut suivre ce controle ; il n'ajoute que des fichiers data/lab/s65/** et scripts/s65_* dans le perimetre autorise. La contrainte verifiee ici est origin/main == d53b8bd."},
        "Ne pas pousser : attendre l'ordre explicite de l'operateur.",
    ))

    echecs = [c for c in Ctl if c["statut"] == "ECHEC"]
    dettes = [c for c in Ctl if c["statut"] == "DETTE"]
    return {
        "schema": "numenia.s65.constraintes/1",
        "session": "S65",
        "titre": "Contraintes dures : suites revalidees, digests, S64 intacte, hors ligne, pas de push",
        "date": S.now_iso(),
        "methode_independante": "Snapshots et executions en sous-processus, comparaisons SHA-256, git show/diff/status, AST.",
        "ok": not echecs,
        "n_controles": len(Ctl), "n_pass": len(Ctl) - len(echecs) - len(dettes), "n_echec": len(echecs), "n_dette": len(dettes),
        "echecs": [c["id"] for c in echecs], "dettes": [c["id"] for c in dettes],
        "controles": Ctl,
    }


if __name__ == "__main__":
    res = executer()
    S.write_json(S.LAB / "constraintes.json", res)
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "echecs": res["echecs"],
                      "suites": {k: v.get("resume") for k, v in next(c for c in res["controles"] if c["id"] == "K1-01")["preuve"]["suites"].items()}},
                     ensure_ascii=False, indent=1))
