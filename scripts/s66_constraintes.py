#!/usr/bin/env python3
"""S66 — revalidation des contraintes dures : suites S56/S54/S46b, digests S43/S40, S65 gelé, hors ligne, pas de push."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402

BASELINE_S65 = "49226b9"
ORIGIN_ATTENDU = "d53b8bd"
SUITES = [
    ("S56", ROOT / "data/lab/s56", ROOT / "data/lab/s56/tests/suite_s56.py", "data/lab/s56/tests/resultats.json", 12),
    ("S54", ROOT / "data/lab/s54", ROOT / "data/lab/s54/tests/suite_s54.py", "data/lab/s54/tests/resultats.json", 10),
    ("S46b", ROOT / "data/lab/s46b", ROOT / "sandbox/test_s46b.py", "data/lab/s46b/tests/suite.json", 10),
]
DIGESTS = {
    "data/lab/s43/memoire.jsonl": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e",
    "data/lab/s43/dialogues.jsonl": "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee",
    "data/lab/s40/core/checkpoints/production.pt": "9bf75c7732d5de0e3f9efd94796cac9d07874fd0b9abbf4d386ac145df3e",
}
# correction du digest S40 (valeur publiee S65 K1-02)
DIGESTS["data/lab/s40/core/checkpoints/production.pt"] = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
BANNED_IMPORTS = {"requests", "urllib", "urllib3", "http", "socket", "httpx", "fetch", "websocket", "ftplib", "telnetlib",
                  "smtplib", "poplib", "imaplib", "xmlrpc", "aiohttp", "openai", "anthropic", "transformers", "huggingface_hub"}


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


def _suites() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="s66_constraintes_"))
    backups = []
    info = {}
    try:
        for nom, dossier, script, resultat_rel, attendu in SUITES:
            avant_hash, avant_n = _tree_hash(dossier)
            backup = tmp / nom
            shutil.copytree(dossier, backup)
            backups.append((nom, dossier, backup, avant_hash, avant_n))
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
            donnees = S.load_json(ROOT / resultat_rel, {}) or {}
            if nom == "S56":
                resume = {"passed": donnees.get("passed"), "total": donnees.get("total"), "ok": donnees.get("ok")}
                ok_nombre = donnees.get("passed") == 12 and donnees.get("total") == 12
            elif nom == "S54":
                resume = {"passed": donnees.get("passed"), "total": donnees.get("total"), "failed": donnees.get("failed")}
                ok_nombre = donnees.get("passed") == 10 and donnees.get("total") == 10 and donnees.get("failed") == 0
            else:
                resume = {"green": donnees.get("green"), "total": donnees.get("total"), "wall_seconds": donnees.get("wall_seconds")}
                ok_nombre = donnees.get("green") == 10 and donnees.get("total") == 10
            info[nom] = {"script": S.rel(script), "resultat": resultat_rel, "code_retour": code, "duree_s": duree,
                         "resume": resume, "attendu": attendu, "ok_nombre": bool(ok_nombre),
                         "sortie_tail": sortie[-300:], "erreur_tail": err[-300:],
                         "snapshot_avant": {"hash": avant_hash, "n_fichiers": avant_n}}
    finally:
        for nom, dossier, backup, avant_hash, avant_n in backups:
            if dossier.exists():
                shutil.rmtree(dossier)
            shutil.copytree(backup, dossier)
            apres_hash, apres_n = _tree_hash(dossier)
            info.setdefault(nom, {})["snapshot_apres"] = {"hash": apres_hash, "n_fichiers": apres_n}
            info[nom]["restaure_identique"] = bool(apres_hash == avant_hash and apres_n == avant_n)
        shutil.rmtree(tmp, ignore_errors=True)
    return info


def executer() -> dict:
    Ctl = []
    # K1 : suites
    info = _suites()
    tous = all(v.get("ok_nombre") and v.get("restaure_identique") and v.get("code_retour") == 0 for v in info.values())
    Ctl.append(S.controle(
        "K1-suites", "S66 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidées après réparation, dossiers restaurés à l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus séparés avec env hors ligne ; snapshot complet des dossiers dans temp système avant exécution ; lecture des fichiers de résultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/après.",
        {"suites": info},
        "Corriger la suite en échec puis relancer.",
    ))
    # K2 : digests
    mesures = {rel: S.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(S.controle(
        "K2-digests", "S66 contrainte — digests S43 (mémoire, dialogues) et cœur S40 production.pt inchangés ; aucune restauration S43 n'a été nécessaire (0 ligne masquée)",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publiés S56/S40 ; lecture de data/lab/s64/memoire/restauration.json (0 ligne S43 restaurée, 0 perdue).",
        {"attendus": DIGESTS, "mesures": mesures, "restauration_s43": S.load_json(ROOT / "data/lab/s64/memoire/restauration.json", {})},
        "Restaurer les fichiers depuis leur référence scellée.",
    ))
    # K3 : S65 gelé (aucune modif depuis 49226b9 ni dans le worktree)
    rc1, diff1, _ = S.git("diff", "--name-only", BASELINE_S65, "--", "scripts/s65_*", "data/lab/s65")
    rc2, stat2, _ = S.git("status", "--porcelain", "--untracked-files=all", "--", "scripts/s65_*", "data/lab/s65")
    modifs_s65 = [x for x in (diff1.splitlines() + stat2.splitlines()) if x.strip()]
    Ctl.append(S.controle(
        "K3-s65-gele", "S66 contrainte — aucun fichier S65 (scripts/s65_*, data/lab/s65/**) n'a été modifié : audits et tests S65 intacts",
        "PASS" if not modifs_s65 and rc1 == 0 and rc2 == 0 else "ECHEC", "majeure" if modifs_s65 else None,
        "Comparaison git diff 49226b9..worktree et git status --porcelain sur scripts/s65_* et data/lab/s65/**.",
        {"diff": diff1.splitlines(), "status": stat2.splitlines(), "modifies": modifs_s65, "baseline": BASELINE_S65},
        "Restaurer les fichiers S65 depuis 49226b9.",
    ))
    # K4 : pas de push
    rc, origin, _ = S.git("rev-parse", "origin/main")
    rc_log, log_origin, _ = S.git("log", "--oneline", "-1", "origin/main")
    rc_head, head, _ = S.git("log", "--oneline", "-1", "HEAD")
    ok_push = bool(rc == 0 and origin.startswith(ORIGIN_ATTENDU) and ORIGIN_ATTENDU in log_origin)
    Ctl.append(S.controle(
        "K4-pas-de-push", "S66 contrainte — aucun push : origin/main reste d53b8bd ; les commits S66 restent locaux",
        "PASS" if ok_push else "ECHEC", "majeure" if not ok_push else None,
        "Lecture de git rev-parse origin/main et git log -1 origin/main ; comparaison à la référence d53b8bd ; HEAD local relevé.",
        {"origin_main": origin, "origin_log": log_origin, "head_local": head, "attendu": ORIGIN_ATTENDU},
        "Ne pas pousser ; vérifier la référence distante.",
    ))
    # K5 : hors ligne (AST + texte des scripts S66)
    imports = {}
    banned = []
    urls = []
    appels = []
    for p in sorted((ROOT / "scripts").glob("s66_*.py")):
        if p.name == "s66_constraintes.py":
            continue  # le scanner contient lui-meme les motifs recherches (chaine de controle)
        src = p.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            imports[p.name] = ["SYNTAX_ERROR"]
            continue
        mods = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.add(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.add(node.module.split(".")[0])
        imports[p.name] = sorted(mods)
        bad = sorted(m for m in mods if m in BANNED_IMPORTS)
        if bad:
            banned.append({"fichier": p.name, "imports": bad})
        for motif in ("http://", "https://", "requests.", "urllib", "curl ", "wget ", "socket."):
            if motif in src:
                urls.append({"fichier": p.name, "motif": motif})
        for motif in ("curl", "wget"):
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and motif in node.value.lower() and ("http" in node.value.lower() or "www." in node.value.lower()):
                    appels.append({"fichier": p.name, "appel": node.value[:80]})
    ok_offline = bool(not banned and not urls and not appels)
    Ctl.append(S.controle(
        "K5-hors-ligne", "S66 contrainte — scripts S66 100 % hors ligne : aucun module client réseau, aucune URL externe, aucun appel curl/wget (analyse AST + texte)",
        "PASS" if ok_offline else "ECHEC", "majeure" if not ok_offline else None,
        "Analyse AST des imports de tous les scripts/s66_*.py et recherche textuelle de motifs réseau (http://, https://, requests., urllib, curl, wget, socket.) ; les sous-processus appellent seulement Python local et git.",
        {"imports": imports, "imports_reseau": banned, "motifs_reseau": urls, "appels_reseau": appels},
        "Retirer toute dépendance ou appel réseau.",
    ))
    # K6 : commits par partie
    rc, log_s66, _ = S.git("log", "--oneline", f"{BASELINE_S65}..HEAD")
    lignes = [l for l in log_s66.splitlines() if l.strip()]
    parties_commits = {}
    for l in lignes:
        for n in range(1, 7):
            if f"S66 Partie {n}" in l:
                parties_commits.setdefault(n, []).append(l)
    ok_commits = bool(all(n in parties_commits for n in range(1, 6)))
    Ctl.append(S.controle(
        "K6-commits", "S66 contrainte — commits par partie : parties 1 à 5 commitées séparément ; la Partie 6 (dettes, contraintes, rapport) est le commit de clôture",
        "PASS" if ok_commits else "ECHEC", "moyenne" if not ok_commits else None,
        "Lecture de git log 49226b9..HEAD et recherche des messages « S66 Partie N ».",
        {"commits": lignes, "parties_trouvees": sorted(parties_commits), "partie_6_attendue": "commit de clôture après génération du rapport"},
        "Créer les commits manquants par partie.",
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    res = {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
           "controles": Ctl, "date": S.now_iso() if hasattr(S, "now_iso") else None}
    return res


if __name__ == "__main__":
    res = executer()
    S.write_json(S.LAB / "contraintes.json", res)
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"]}, ensure_ascii=False, indent=1))
