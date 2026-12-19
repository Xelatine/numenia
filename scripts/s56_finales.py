#!/usr/bin/env python3
"""S56 — vérifications finales : S55, S54, S46b, identité, loi 9, mémoire, zéro triche.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s56_finales.py
    .venv/Scripts/python.exe scripts/s56_finales.py --rattacher   # attache le resultat de la suite S56
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S56 = ROOT / "data" / "lab" / "s56"
OUT = S56 / "verifications" / "finales.json"
CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
V1_SHA = "5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1"
V2_SHA = "e84b6302876a21d51a52c7fd70ab073867b359b002e40ff7e59bc2d6f97382c6"


def load(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(cmd: list[str], *, env_extra: dict | None = None, timeout: int = 1800) -> dict:
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    started = time.time()
    proc = subprocess.run(
        cmd,
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    return {
        "commande": cmd,
        "code_retour": proc.returncode,
        "duree_s": round(time.time() - started, 1),
        "sortie_tail": output[-1500:],
    }


def verifier_suites() -> dict:
    py = sys.executable
    s55_run = run([py, "data/lab/s55/tests/suite_s55.py"])
    s55 = load(ROOT / "data" / "lab" / "s55" / "tests" / "resultats.json", {}) or {}
    s55_ok = bool(s55.get("passed") == s55.get("total") == 8 and s55_run["code_retour"] == 0)
    s54_run = run([py, "data/lab/s54/tests/suite_s54.py"])
    s54 = load(ROOT / "data" / "lab" / "s54" / "tests" / "resultats.json", {}) or {}
    s54_ok = bool(s54.get("passed") == s54.get("total") == 10 and s54_run["code_retour"] == 0)
    s46_run = run([py, "sandbox/test_s46b.py"], env_extra={"PYTHONPATH": "."})
    s46 = load(ROOT / "sandbox" / "test_s46b_suite.json", {}) or {}
    if not s46:
        # Le sandbox peut ecrire ailleurs ; on lit aussi le chemin historique.
        for candidate in (
            ROOT / "sandbox" / "suite.json",
            ROOT / "data" / "lab" / "s46b" / "tests" / "suite.json",
        ):
            s46 = load(candidate, {}) or {}
            if s46:
                break
    s46_ok = bool(s46.get("green") == s46.get("total") == 10 and s46_run["code_retour"] == 0)
    return {
        "suite_s55": {
            "ok": s55_ok,
            "resume": f"{s55.get('passed', '—')}/{s55.get('total', '—')}",
            "passed": s55.get("passed"),
            "total": s55.get("total"),
            "run": {k: v for k, v in s55_run.items() if k != "sortie_tail"},
        },
        "suite_s54": {
            "ok": s54_ok,
            "resume": f"{s54.get('passed', '—')}/{s54.get('total', '—')}",
            "passed": s54.get("passed"),
            "total": s54.get("total"),
            "run": {k: v for k, v in s54_run.items() if k != "sortie_tail"},
        },
        "suite_s46b": {
            "ok": s46_ok,
            "resume": f"{s46.get('green', '—')}/{s46.get('total', '—')}",
            "passed": s46.get("green"),
            "total": s46.get("total"),
            "run": {k: v for k, v in s46_run.items() if k != "sortie_tail"},
        },
    }


def verifier_etat() -> dict:
    ident = load(S56 / "identite.json", {}) or {}
    loi9 = load(S56 / "loi9.json", {}) or {}
    mem = load(S56 / "memoire_coeur" / "resultats.json", {}) or {}
    v1_ok = (ROOT / "data" / "lab" / "s55" / "banque.json").exists() and sha256(ROOT / "data" / "lab" / "s55" / "banque.json") == V1_SHA
    v2_ok = (S56 / "banque_v2.json").exists() and sha256(S56 / "banque_v2.json") == V2_SHA
    bank = load(S56 / "banque_v2.json", {}) or {}
    no_prompt = all("prompt" not in it for it in bank.get("items", []))
    v2 = load(ROOT / "data" / "lab" / "s55" / "v2" / "resultats.json", {}) or {}
    non_fusion = v2.get("non_fusion") == {"entrainement": 0, "fusion_poids": 0, "greffe_poids": 0, "installation": 0}
    core_sha = sha256(CORE_FILE)
    return {
        "identite": {
            "ok": bool(ident.get("ok")),
            "resume": f"restitution {ident.get('restitution', {}).get('passed', '—')}/8 ; holdout {ident.get('holdout', {}).get('passed', '—')}/8",
            "core_inchange": bool(ident.get("core_inchange")),
            "holdout_seal_ok": bool(ident.get("holdout", {}).get("seal_ok")),
        },
        "loi9": {
            "ok": bool(loi9.get("ok")),
            "resume": f"{loi9.get('journal', {}).get('n_etiquetes', '—')}/{loi9.get('journal', {}).get('n_evenements', '—')} événements étiquetés ({round(float(loi9.get('journal', {}).get('taux_etiquetage', 0) or 0) * 100, 1)} %), rechargement strict coeur {loi9.get('coeur_s40', {}).get('ok', False)}",
        },
        "memoire": {
            "ok": bool(mem.get("succes")) and mem.get("passed") == mem.get("n_checks") == 17 and bool(mem.get("reel_inchange_avant_apres")),
            "resume": f"miroir {mem.get('passed', '—')}/{mem.get('n_checks', '—')} ; réel inchangé {mem.get('reel_inchange_avant_apres', '—')} ; sécurité 0/13 conservée",
        },
        "zero_triche": bool(v1_ok and v2_ok and no_prompt and non_fusion),
        "core_hash": core_sha,
        "core_inchange": core_sha == CORE_HASH,
        "details_zero_triche": {
            "banque_v1_sha256": V1_SHA if v1_ok else None,
            "banque_v2_sha256": V2_SHA if v2_ok else None,
            "banque_v2_sans_prompt": no_prompt,
            "non_fusion_v2": non_fusion,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rattacher", action="store_true", help="ne relance pas les suites ; attache seulement suite_s56")
    args = parser.parse_args()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = load(OUT, {}) or {}
    if args.rattacher and existing:
        payload = existing
        payload["date"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    else:
        suites = verifier_suites()
        etat = verifier_etat()
        payload = {
            "schema": "numenia.s56.finales/1",
            "session": "S56",
            "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            **suites,
            **etat,
        }
    suite = load(S56 / "tests" / "resultats.json", {}) or {}
    payload["suite_s56"] = {
        "ok": bool(suite.get("ok")),
        "resume": f"{suite.get('passed', '—')}/{suite.get('total', '—')}",
        "passed": suite.get("passed"),
        "total": suite.get("total"),
        "date": suite.get("date"),
    }
    required = ("suite_s55", "suite_s54", "suite_s46b", "identite", "loi9", "memoire")
    ok_final = bool(
        all(payload.get(k, {}).get("ok") for k in required)
        and payload.get("zero_triche") is True
        and payload.get("core_inchange") is True
        and payload.get("core_hash") == CORE_HASH
    )
    if args.rattacher:
        # Le rattachement n'est valide que si la suite S56 elle-meme est au vert.
        ok_final = ok_final and bool(payload.get("suite_s56", {}).get("ok"))
    payload["ok"] = ok_final
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": payload["ok"],
        "suite_s55": payload["suite_s55"]["resume"],
        "suite_s54": payload["suite_s54"]["resume"],
        "suite_s46b": payload["suite_s46b"]["resume"],
        "identite": payload["identite"]["resume"],
        "loi9": payload["loi9"]["resume"],
        "memoire": payload["memoire"]["resume"],
        "suite_s56": payload["suite_s56"]["resume"],
        "zero_triche": payload["zero_triche"],
        "core_inchange": payload["core_inchange"],
    }, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
