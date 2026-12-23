#!/usr/bin/env python3
"""S61 — API REST locale Numenia (100 % locale, jeton obligatoire, CORS ferme).

Routes declarees (les seules) :
  POST /ia          {chemin}         deposer une IA dans l'inbox et lancer la dissection
  GET  /organes                     liste des organes + fiches + verdicts
  POST /objectifs   {nom, description, entrees/entrées, sorties, contraintes}
  POST /entrees     {nom, source, format}
  POST /sorties     {nom, cible, format}
  GET  /fusion                      score du benchmark + detail par axe + historique
  GET  /journal                     journal loi 9 complet

Securite : jeton local (env NUMENIA_TOKEN ou data/lab/s61/api/token.txt),
CORS ferme (aucun en-tete Access-Control-*, Origin etranger refuse), aucune
route d'ecriture hors inbox et configs/objectifs declarees.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia_api.py --port 8781
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402
import s61_planificateur as PLAN  # noqa: E402

TOKEN_FILE = C.LAB / "api" / "token.txt"


def obtenir_token() -> str:
    env = os.environ.get("NUMENIA_TOKEN")
    if env:
        return env.strip()
    if TOKEN_FILE.exists():
        tok = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if tok:
            return tok
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    tok = secrets.token_urlsafe(32)
    TOKEN_FILE.write_text(tok + "\n", encoding="utf-8")
    try:
        os.chmod(TOKEN_FILE, 0o600)
    except Exception:
        pass
    return tok


def _dans_racine(chemin: Path) -> bool:
    try:
        return str(chemin.resolve()).lower().startswith(str(ROOT.resolve()).lower())
    except Exception:
        return False


def creer_app(token: str | None = None) -> Flask:
    tok = token or obtenir_token()
    app = Flask(__name__, static_folder=None)
    app.config["JSON_AS_ASCII"] = False

    @app.before_request
    def _securite():
        if request.headers.get("Origin"):
            return jsonify({"ok": False, "erreur": "CORS ferme : requete cross-origin refusee"}), 403
        fourni = ""
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            fourni = auth[7:].strip()
        elif request.headers.get("X-Numenia-Token"):
            fourni = request.headers.get("X-Numenia-Token", "").strip()
        if not fourni or not hmac.compare_digest(fourni, tok):
            return jsonify({"ok": False, "erreur": "jeton local requis"}), 401
        return None

    @app.after_request
    def _sans_cors(resp):
        for h in list(resp.headers.keys()):
            if str(h).lower().startswith("access-control-"):
                resp.headers.pop(h, None)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    def _json() -> dict:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    @app.post("/ia")
    def post_ia():
        data = _json()
        chemin = str(data.get("chemin") or "").strip()
        if not chemin:
            return jsonify({"ok": False, "erreur": "champ chemin requis"}), 400
        p = Path(chemin)
        if not p.is_absolute():
            p = ROOT / p
        if not _dans_racine(p):
            return jsonify({"ok": False, "erreur": "chemin hors du dossier du projet"}), 400
        if not p.exists():
            return jsonify({"ok": False, "erreur": "chemin introuvable"}), 404
        C.INBOX.mkdir(parents=True, exist_ok=True)
        if p.is_file() and p.suffix.lower() == ".json":
            nom = p.name
            dest = C.INBOX / nom
            if p.resolve() != dest.resolve():
                shutil.copy2(p, dest)
        else:
            dossier = p.parent if p.is_file() else p
            man = C.load_json(dossier / "manifest.json", None) if (dossier / "manifest.json").exists() else None
            if isinstance(man, dict) and man.get("slug"):
                nom = f"{man['slug']}.json"
                dest = C.INBOX / nom
                if p.is_file() and p.suffix.lower() == ".json":
                    if p.resolve() != dest.resolve():
                        shutil.copy2(p, dest)
                elif not dest.exists() or C.load_json(dest, {}) != man:
                    C.write_json(dest, man)
            else:
                nom = f"{dossier.name}.json"
                dest = C.INBOX / nom
                C.write_json(dest, {"slug": dossier.name, "dossier": C.rel(dossier), "note": "depot via API POST /ia", "license": None})
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "numenia_loop.py"), "--once", "--auto", "--sans-commit"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=1500,
        )
        etat = C.load_json(ROOT / "data" / "lab" / "s61" / "boucle" / "etat.json", {}) or {}
        verdicts = C.load_json(ROOT / "data" / "lab" / "s61" / "verdicts.json", {}) or {}
        derniers = (verdicts.get("entrees") or [])[-6:]
        return jsonify({"ok": proc.returncode == 0, "depose": C.rel(dest), "sortie": (proc.stdout or "")[-1200:], "erreur": (proc.stderr or "")[-400:], "derniers_verdicts": derniers, "n_traites": len(etat.get("traites", {}))})

    @app.get("/organes")
    def get_organes():
        organes = []
        for p in sorted((C.LAB / "organes").glob("*.json")):
            f = C.load_json(p, {}) or {}
            conf = None
            if f.get("id"):
                cpath = C.CONFIGS / "organes" / f"{f['id']}.yaml"
                if cpath.exists():
                    import yaml

                    try:
                        conf = yaml.safe_load(cpath.read_text(encoding="utf-8")) or {}
                    except Exception:
                        conf = None
            organes.append(
                {
                    "id": f.get("id"),
                    "source_id": f.get("source_id"),
                    "capacite": f.get("capacite"),
                    "architecture": (f.get("architecture_detectee") or {}).get("architecture"),
                    "famille": (f.get("architecture_detectee") or {}).get("famille"),
                    "licence": (f.get("licence") or {}).get("declaree"),
                    "verdict_s61": f.get("verdict_s61"),
                    "greffe": (f.get("greffe") or {}).get("statut"),
                    "config_statut": (conf or {}).get("statut"),
                    "fiche": C.rel(p),
                }
            )
        quarantaine = C.load_json(C.LAB / "quarantaine.json", {}) or {}
        return jsonify({"ok": True, "n": len(organes), "organes": organes, "quarantaine": quarantaine.get("entrees", []), "verdicts": (C.load_json(C.LAB / "verdicts.json", {}) or {}).get("entrees", [])})

    @app.post("/objectifs")
    def post_objectifs():
        data = _json()
        if not str(data.get("nom") or "").strip() or not str(data.get("description") or "").strip():
            return jsonify({"ok": False, "erreur": "nom et description obligatoires"}), 400
        valider = bool(data.get("valider") is True or data.get("valide_par_operateur") is True)
        try:
            plan = PLAN.proposer(data, valider=valider)
            plan = PLAN.enregistrer(plan)
        except ValueError as exc:
            return jsonify({"ok": False, "erreur": str(exc)}), 400
        C.journaliser("S61-objectif-" + plan["slug"], f"objectif {'valide' if valider else 'propose'} : {plan['nom']}", [C.LAB / "objectifs" / f"{plan['slug']}.json"], {"statut": plan["statut"]})
        return jsonify({"ok": True, "plan": plan, "applique": bool(valider)})

    @app.post("/entrees")
    def post_entrees():
        data = _json()
        try:
            item = PLAN.declarer_entree(data.get("nom"), data.get("source"), data.get("format"))
        except ValueError as exc:
            return jsonify({"ok": False, "erreur": str(exc)}), 400
        return jsonify({"ok": True, "entree": item, "fichier": C.rel(PLAN.ENTREES_FILE)})

    @app.post("/sorties")
    def post_sorties():
        data = _json()
        try:
            item = PLAN.declarer_sortie(data.get("nom"), data.get("cible"), data.get("format"))
        except ValueError as exc:
            return jsonify({"ok": False, "erreur": str(exc)}), 400
        return jsonify({"ok": True, "sortie": item, "fichier": C.rel(PLAN.SORTIES_FILE)})

    @app.get("/fusion")
    def get_fusion():
        res = C.load_json(C.LAB / "fusion" / "resultat.json", {}) or {}
        hist = C.load_json(C.LAB / "fusion" / "historique.json", {}) or {}
        return jsonify(
            {
                "ok": bool(res),
                "score_global": res.get("score_global"),
                "mode_texte": res.get("mode_texte"),
                "organe_texte": res.get("organe_texte"),
                "axes": {a: {"score": v.get("score"), "details": v.get("details")} for a, v in (res.get("axes") or {}).items()},
                "poids_axes": res.get("poids_axes"),
                "historique": hist.get("points", []),
                "axe_global": "moyenne ponderee des six axes",
            }
        )

    @app.get("/journal")
    def get_journal():
        lignes = C.lire_journal()
        return jsonify({"ok": True, "n": len(lignes), "journal": lignes, "tous_etiquetes": all(l.get("etiquete") for l in lignes) if lignes else False})

    @app.errorhandler(404)
    def _404(_e):
        return jsonify({"ok": False, "erreur": "route inconnue"}), 404

    return app


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8781)
    args = ap.parse_args()
    app = creer_app()
    tok = obtenir_token()
    print(f"API Numenia S61 locale sur http://127.0.0.1:{args.port} (jeton dans {C.rel(TOKEN_FILE)})")
    print(f"jeton local : {tok}")
    app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False, threaded=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
