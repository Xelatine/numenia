#!/usr/bin/env python3
"""S62 — API REST locale Numenia (100 % locale, jeton obligatoire, CORS ferme).

Routes declarees (les seules) :
  GET  /etat                    etat du service, routes, session S62
  GET  /organes                 liste des organes + fiches + verdicts S62
  POST /ia          {chemin}    deposer une IA dans l'inbox et lancer la boucle S62
  POST /objectifs   {nom, description, entrees, sorties, contraintes}
  POST /entrees     {nom, source, format}
  POST /sorties     {nom, cible, format}
  GET  /fusion                  score du benchmark + detail par axe + historique
  GET  /journal                 journal loi 9 complet
  POST /parler      {texte}     synthese vocale locale Piper -> WAV
  POST /mouvements  {phrase}    phrase -> commandes numenia.act -> simulation grille
  POST /mouvements/bfs          chemin BFS local vers le cristal -> simulation

Securite : jeton local (env NUMENIA_TOKEN ou data/lab/s62/api/token.txt),
CORS ferme (aucun en-tete Access-Control-*, Origin etranger refuse), aucune
route d'ecriture hors inbox et configs/objectifs declares.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia_api.py --port 8781
    .venv/Scripts/python.exe scripts/numenia_api.py --verifier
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
import time
import wave
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_planificateur as PLAN  # noqa: E402
import s62_mouvements as MVT  # noqa: E402

TOKEN_FILE = C.LAB / "api" / "token.txt"
PAROLE_DIR = C.LAB / "parole"

ROUTES = [
    {"methode": "GET", "route": "/etat", "role": "etat du service local et liste des routes"},
    {"methode": "GET", "route": "/organes", "role": "organes, fiches, verdicts S62 et quarantaine"},
    {"methode": "POST", "route": "/ia", "role": "deposer une IA dans l'inbox et lancer la boucle S62"},
    {"methode": "POST", "route": "/objectifs", "role": "proposer (ou valider) un objectif S62"},
    {"methode": "POST", "route": "/entrees", "role": "declarer une entree S62"},
    {"methode": "POST", "route": "/sorties", "role": "declarer une sortie S62"},
    {"methode": "GET", "route": "/fusion", "role": "score de fusion S62, axes et historique"},
    {"methode": "GET", "route": "/journal", "role": "journal loi 9 S62 complet"},
    {"methode": "POST", "route": "/parler", "role": "synthese vocale Piper locale d'une phrase"},
    {"methode": "POST", "route": "/mouvements", "role": "phrase francaise -> commandes numenia.act -> simulation"},
    {"methode": "POST", "route": "/mouvements/bfs", "role": "chemin BFS local vers le cristal -> simulation"},
]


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
        chemin.resolve().relative_to(ROOT.resolve())
        return True
    except (ValueError, OSError):
        return False


def creer_app(token: str | None = None) -> Flask:
    tok = token or obtenir_token()
    app = Flask(__name__, static_folder=None)
    try:
        app.json.ensure_ascii = False
    except Exception:
        pass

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

    def _horodatage() -> str:
        return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"

    @app.get("/etat")
    def get_etat():
        return jsonify(
            {
                "ok": True,
                "session": C.SESSION,
                "service": "numenia-api-s62",
                "local_only": True,
                "auth": "jeton local (Authorization: Bearer ... ou X-Numenia-Token)",
                "cors": "ferme",
                "routes": ROUTES,
                "token_fichier": C.rel(TOKEN_FILE),
                "journal": C.rel(C.LAB / "journal.jsonl"),
            }
        )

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
                    "verdict_s62": f.get("verdict_s62"),
                    "greffe": (f.get("greffe") or {}).get("statut"),
                    "config_statut": (conf or {}).get("statut"),
                    "fiche": C.rel(p),
                }
            )
        quarantaine = C.load_json(C.LAB / "quarantaine.json", {}) or {}
        return jsonify(
            {
                "ok": True,
                "n": len(organes),
                "organes": organes,
                "quarantaine": quarantaine.get("entrees", []),
                "verdicts": (C.load_json(C.LAB / "verdicts.json", {}) or {}).get("entrees", []),
            }
        )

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
            [sys.executable, str(ROOT / "scripts" / "numenia_loop_s62.py"), "--once"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        etat = C.load_json(C.LAB / "boucle" / "etat.json", {}) or {}
        verdicts = C.load_json(C.LAB / "verdicts.json", {}) or {}
        derniers = (verdicts.get("entrees") or [])[-6:]
        return jsonify(
            {
                "ok": proc.returncode == 0,
                "depose": C.rel(dest),
                "sortie": (proc.stdout or "")[-1200:],
                "erreur": (proc.stderr or "")[-400:],
                "derniers_verdicts": derniers,
                "n_traites": len(etat.get("traites", {})),
            }
        )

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
        C.journaliser(
            "S62-objectif-" + plan["slug"],
            f"objectif {'valide' if valider else 'propose'} via API : {plan['nom']}",
            [C.LAB / "objectifs" / f"{plan['slug']}.json"],
            {"statut": plan["statut"]},
        )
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

    @app.post("/parler")
    def post_parler():
        data = _json()
        texte = str(data.get("texte") or "").strip()
        if not texte:
            return jsonify({"ok": False, "erreur": "champ texte requis"}), 400
        if len(texte) > 500:
            return jsonify({"ok": False, "erreur": "texte trop long (500 caracteres max)"}), 400
        stamp = _horodatage()
        wav_path = PAROLE_DIR / f"api_{stamp}.wav"
        epargne_info = None
        question_perso = None
        try:
            # R5 S66 : même parcours d'épargne que talk et l'app (fatigue/charge, frustration, 1 question perso max).
            import s64_constructeur as CONS

            try:
                charge = float(data.get("charge") or 0.0)
            except (TypeError, ValueError):
                charge = 0.0
            signaux = {"fatigue": bool(data.get("fatigue")), "charge": charge,
                       "frustration": bool(data.get("frustration")), "sujet_frustre": data.get("sujet_frustre") or ""}
            prep = CONS.preparer_tour(texte, texte, signaux, conversation_id=data.get("conversation_id") or "api",
                                      demander_question=bool(data.get("proposer_question")))
            texte_original = texte
            texte = prep["reponse"]
            epargne_info = {"fatigue": prep["epargne"].get("fatigue"), "frustration": prep["epargne"].get("frustration"),
                            "raccourcie": prep["application"].get("raccourcie"), "reproposition_evitee": prep["application"].get("reproposition_evitee"),
                            "texte_original": texte_original}
            question_perso = prep.get("question_personnelle")
        except Exception as exc:  # noqa: BLE001
            epargne_info = {"erreur": f"{type(exc).__name__}: {exc}"}
        try:
            t0 = time.time()
            res = C.tts_piper(texte, wav_path)
            duree_wav = 0.0
            try:
                with wave.open(str(wav_path), "rb") as handle:
                    duree_wav = round(handle.getnframes() / float(handle.getframerate() or 1), 3)
            except Exception:
                pass
            resultat = {
                "ok": True,
                "texte": texte,
                "fichier": C.rel(wav_path),
                "octets": res.get("octets"),
                "duree_s": round(time.time() - t0, 3),
                "duree_wav_s": duree_wav,
                "voix": res.get("voix"),
                "moteur": res.get("moteur"),
                "epargne": epargne_info,
                "question_personnelle": question_perso,
            }
            C.journaliser(
                "S62-api-parler-" + stamp,
                f"API POST /parler : phrase synthetisee ({len(texte)} caracteres) -> {resultat['fichier']}",
                [wav_path],
                {"octets": resultat["octets"], "duree_wav_s": duree_wav},
            )
            try:
                anciens = sorted(PAROLE_DIR.glob("api_*.wav"), key=lambda x: x.stat().st_mtime, reverse=True)
                for vieux in anciens[20:]:
                    vieux.unlink()
            except Exception:
                pass
            return jsonify(resultat)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"ok": False, "erreur": f"{type(exc).__name__}: {exc}"}), 500

    @app.post("/mouvements")
    def post_mouvements():
        data = _json()
        phrase = str(data.get("phrase") or "").strip()
        if not phrase:
            return jsonify({"ok": False, "erreur": "champ phrase requis"}), 400
        try:
            resultat = MVT.executer_phrase(phrase)
        except ValueError as exc:
            return jsonify({"ok": False, "erreur": str(exc)}), 400
        MVT.sauvegarder_dernier(resultat)
        stamp = _horodatage()
        env = resultat["simulation"]["etat_final"]
        C.journaliser(
            "S62-api-mouvements-" + stamp,
            f"API POST /mouvements : phrase traduite en {len(resultat['actions'])} commande(s), position finale {env['position']}, saisis {env['saisis']}",
            [C.LAB / "mouvements" / "dernier.json"],
            {"mode": resultat.get("mode"), "position": env.get("position"), "saisis": env.get("saisis")},
        )
        return jsonify({"ok": True, "resultat": resultat, "resume": MVT.resume_texte(resultat)})

    @app.post("/mouvements/bfs")
    def post_mouvements_bfs():
        try:
            resultat = MVT.executer_bfs()
        except ValueError as exc:
            return jsonify({"ok": False, "erreur": str(exc)}), 400
        MVT.sauvegarder_dernier(resultat)
        stamp = _horodatage()
        env = resultat["simulation"]["etat_final"]
        C.journaliser(
            "S62-api-mouvements-bfs-" + stamp,
            f"API POST /mouvements/bfs : {len(resultat['actions'])} commande(s), position finale {env['position']}, saisis {env['saisis']}",
            [C.LAB / "mouvements" / "dernier.json"],
            {"mode": "bfs", "position": env.get("position"), "saisis": env.get("saisis")},
        )
        return jsonify({"ok": True, "resultat": resultat, "resume": MVT.resume_texte(resultat)})

    @app.errorhandler(404)
    def _404(_e):
        return jsonify({"ok": False, "erreur": "route inconnue"}), 404

    return app


def verifier_service() -> int:
    """Verification locale en memoire : aucun port, aucun reseau, aucune ecriture persistante."""
    global PAROLE_DIR
    env = os.environ.get("NUMENIA_TOKEN", "").strip()
    tok = env
    if not tok and TOKEN_FILE.exists():
        tok = TOKEN_FILE.read_text(encoding="utf-8").strip()
    jeton_present = TOKEN_FILE.exists()
    if not tok:
        tok = "jeton-verif-ephemere"
    app = creer_app(tok)
    client = app.test_client()

    orig_journal = C.journaliser
    orig_save = MVT.sauvegarder_dernier
    orig_dir = PAROLE_DIR
    orig_plan = (PLAN.proposer, PLAN.enregistrer, PLAN.declarer_entree, PLAN.declarer_sortie)
    real_dir = C.LAB / "parole"
    avant_wav = sorted(p.name for p in real_dir.glob("*.wav")) if real_dir.exists() else []
    avant_journal = len(C.lire_journal())
    dernier_path = C.LAB / "mouvements" / "dernier.json"
    avant_dernier = dernier_path.read_bytes() if dernier_path.exists() else None
    tmp_dir = real_dir / ("_verif_" + str(int(time.time() * 1000)))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    C.journaliser = lambda *a, **k: None
    MVT.sauvegarder_dernier = lambda r: None
    PLAN.proposer = lambda data, valider=False: {
        "slug": "verif-objectif",
        "nom": data.get("nom"),
        "description": data.get("description"),
        "statut": "valide" if valider else "propose",
        "organes": [],
        "pipeline": [],
    }
    PLAN.enregistrer = lambda plan: dict(plan, config_fichier=None)
    PLAN.declarer_entree = lambda nom, source, fmt: {"nom": nom, "source": source, "format": fmt}
    PLAN.declarer_sortie = lambda nom, cible, fmt: {"nom": nom, "cible": cible, "format": fmt}
    PAROLE_DIR = tmp_dir
    checks = {}
    try:
        h = {"Authorization": f"Bearer {tok}"}
        r_sans = client.get("/etat")
        checks["jeton_obligatoire"] = r_sans.status_code == 401
        r_cors = client.get("/etat", headers={**h, "Origin": "http://exemple.invalide"})
        checks["cors_ferme"] = r_cors.status_code == 403
        r_etat = client.get("/etat", headers=h)
        j_etat = r_etat.get_json() or {}
        checks["etat"] = bool(r_etat.status_code == 200 and j_etat.get("session") == "S62" and j_etat.get("local_only") is True and len(j_etat.get("routes") or []) >= 11)
        r_org = client.get("/organes", headers=h)
        j_org = r_org.get_json() or {}
        checks["organes"] = bool(r_org.status_code == 200 and j_org.get("ok") is True and any(o.get("verdict_s62") for o in (j_org.get("organes") or [])) and all("verdict_s61" not in o for o in (j_org.get("organes") or [])))
        r_fus = client.get("/fusion", headers=h)
        j_fus = r_fus.get_json() or {}
        checks["fusion"] = bool(r_fus.status_code == 200 and j_fus.get("ok") is True and j_fus.get("score_global") is not None)
        r_jou = client.get("/journal", headers=h)
        j_jou = r_jou.get_json() or {}
        checks["journal"] = bool(r_jou.status_code == 200 and j_jou.get("ok") is True and bool(j_jou.get("journal")))
        r_mvt = client.post("/mouvements", headers=h, json={"phrase": MVT.PHRASES[0]})
        j_mvt = r_mvt.get_json() or {}
        fin = ((j_mvt.get("resultat") or {}).get("simulation") or {}).get("etat_final") or {}
        checks["mouvements"] = bool(r_mvt.status_code == 200 and j_mvt.get("ok") is True and fin.get("sur_cible") is True and "cristal" in (fin.get("saisis") or []))
        r_bfs = client.post("/mouvements/bfs", headers=h, json={})
        j_bfs = r_bfs.get_json() or {}
        fin_b = ((j_bfs.get("resultat") or {}).get("simulation") or {}).get("etat_final") or {}
        checks["mouvements_bfs"] = bool(r_bfs.status_code == 200 and j_bfs.get("ok") is True and fin_b.get("sur_cible") is True)
        r_bad = client.post("/mouvements", headers=h, json={"phrase": "tourne a gauche"})
        checks["mouvement_inconnu_refuse"] = r_bad.status_code == 400
        r_par = client.post("/parler", headers=h, json={"texte": "La réponse est douze."})
        j_par = r_par.get_json() or {}
        checks["parler_valide"] = bool(r_par.status_code == 200 and j_par.get("ok") is True and (j_par.get("octets") or 0) > 1000 and (j_par.get("duree_wav_s") or 0) > 0.2 and j_par.get("fichier"))
        r_obj = client.post("/objectifs", headers=h, json={"nom": "Objectif verif", "description": "verification sans ecriture"})
        j_obj = r_obj.get_json() or {}
        checks["objectifs"] = bool(r_obj.status_code == 200 and j_obj.get("ok") is True and (j_obj.get("plan") or {}).get("slug") == "verif-objectif")
        r_ent = client.post("/entrees", headers=h, json={"nom": "verif", "source": "models/inbox", "format": "dossier surveille"})
        j_ent = r_ent.get_json() or {}
        checks["entrees"] = bool(r_ent.status_code == 200 and j_ent.get("ok") is True)
        r_sor = client.post("/sorties", headers=h, json={"nom": "verif", "cible": "ecran local", "format": "texte_ecran"})
        j_sor = r_sor.get_json() or {}
        checks["sorties"] = bool(r_sor.status_code == 200 and j_sor.get("ok") is True)
        r_ia = client.post("/ia", headers=h, json={})
        checks["ia_validation"] = r_ia.status_code == 400
    finally:
        C.journaliser = orig_journal
        MVT.sauvegarder_dernier = orig_save
        PAROLE_DIR = orig_dir
        PLAN.proposer, PLAN.enregistrer, PLAN.declarer_entree, PLAN.declarer_sortie = orig_plan
        try:
            for f in tmp_dir.glob("*"):
                f.unlink()
            tmp_dir.rmdir()
        except Exception:
            pass
    apres_wav = sorted(p.name for p in real_dir.glob("*.wav")) if real_dir.exists() else []
    apres_dernier = dernier_path.read_bytes() if dernier_path.exists() else None
    checks["sans_ecriture"] = bool(len(C.lire_journal()) == avant_journal and apres_dernier == avant_dernier and apres_wav == avant_wav)
    payload = {
        "ok": all(checks.values()),
        "service": "numenia-api-s62",
        "session": C.SESSION,
        "jeton_fichier": C.rel(TOKEN_FILE),
        "jeton_present": jeton_present,
        "routes": len(ROUTES),
        "checks": checks,
        "note": "verification en memoire avec Flask test_client : aucun port ouvert, aucun reseau, aucune ecriture persistante (journal, dernier.json, wav, token inchanges)",
    }
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8781)
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.verifier:
        return verifier_service()
    app = creer_app()
    obtenir_token()
    print(f"API Numenia S62 locale sur http://127.0.0.1:{args.port} (jeton dans {C.rel(TOKEN_FILE)})")
    print(f"routes : {', '.join(r['methode'] + ' ' + r['route'] for r in ROUTES)}")
    app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False, threaded=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
