#!/usr/bin/env python3
"""S64 — application Numenia : fenêtre PC native (Tkinter, vert phosphore) + terminal.

S62 : lit et ecrit l'etat S62 (data/lab/s62, configs/s62) — journal, organes,
fusion, objectifs, API locale, parole et mouvements S62.
S64 : ajoute le huitieme ecran CONSTRUCTEUR — la fiche du constructeur, locale
et scellee (faits confirmes / hypotheses en cours), chaque ligne corrigeable
par l'operateur (la correction se propage dans la memoire d'identite).

Application PC locale, vert phosphore, huit écrans : ORGANES, OBJECTIFS,
FUSION, JOURNAL, API (service local 127.0.0.1 à jeton, CORS fermé), PARLER
(synthèse Piper locale + écoute Parakeet locale), MOUVEMENTS (phrase
française → commandes numenia.act scellées → simulation sur grille, agent BFS)
et CONSTRUCTEUR (fiche locale scellée, jamais exportable par l'API).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia_app.py --pc
    .venv/Scripts/python.exe scripts/numenia_app.py --terminal
    .venv/Scripts/python.exe scripts/numenia_app.py --commande organes|objectifs|fusion|journal|api|parler|mouvements|constructeur
"""

from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import sys
import threading
import time
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_planificateur as PLAN  # noqa: E402
import s62_mouvements as MVT  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_biographie as BIO  # noqa: E402
import s64_chimie as CHIMIE  # noqa: E402
import s64_memoire as MEM  # noqa: E402
import s64_rendu as RENDU  # noqa: E402
import s64_voix as VOIX  # noqa: E402

COULEURS = {
    "fond": "#020a04",
    "panneau": "#031408",
    "champ": "#010703",
    "bord": "#1f7a3a",
    "texte": "#39ff14",
    "titre": "#b6ffd0",
    "accent": "#7dffb0",
    "doux": "#4f9c66",
    "bouton": "#062b12",
    "bouton2": "#0a4a20",
    "select": "#073318",
    "ok": "#39ff14",
    "warn": "#ffd24a",
    "ko": "#ff5a5a",
    "detail": "#9cffbe",
    "entete": "#06230f",
}

# Sous Windows, les sous-processus de l'application (dissection, boucle) ne
# doivent pas ouvrir de console quand la fenêtre tourne sans console.
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0

# S62 — la regle du temps, affichee dans l'application (bandeau permanent + journal)
REGLE_TEMPS = "un verdict rendu en 5 minutes est suspect — un verdict rendu après une nuit est normal"


# ---------------------------------------------------------------------------
# Donnees (lues sur disque, sans interface)
# ---------------------------------------------------------------------------

def _vlib(verdict: dict | None) -> str:
    if not verdict:
        return "—"
    return f"{verdict.get('emoji') or ''} {verdict.get('libelle') or ''} ({verdict.get('statut') or ''})".strip()


def _config_organe(ident: str) -> dict:
    try:
        import yaml

        p = C.CONFIGS / "organes" / f"{ident}.yaml"
        if ident and p.exists():
            d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            return d if isinstance(d, dict) else {}
    except Exception:
        pass
    return {}


def _fiches() -> list[dict]:
    out = []
    for p in sorted((C.LAB / "organes").glob("*.json")):
        f = C.load_json(p, {}) or {}
        if f:
            f["_fiche_path"] = C.rel(p)
            f["_config"] = _config_organe(str(f.get("id") or ""))
            out.append(f)
    return out


def _inbox_items() -> list[str]:
    C.INBOX.mkdir(parents=True, exist_ok=True)
    return [C.rel(p) for p in sorted(C.INBOX.iterdir()) if not p.name.startswith(".") and p.name.lower() != "readme.md"]


def donnees_organes() -> dict:
    fiches = _fiches()
    verdicts = (C.load_json(C.LAB / "verdicts.json", {}) or {}).get("entrees", []) or []
    quarantaine = (C.load_json(C.LAB / "quarantaine.json", {}) or {}).get("entrees", []) or []
    return {
        "fiches": fiches,
        "inbox": _inbox_items(),
        "n_verdicts": len(verdicts),
        "n_quarantaine": len(quarantaine),
    }


def donnees_objectifs() -> dict:
    plans = []
    for p in sorted((C.LAB / "objectifs").glob("*.json")):
        if p.name == "exemples.json":
            continue
        d = C.load_json(p, {}) or {}
        if d.get("nom"):
            plans.append(d)
    entrees, sorties = [], []
    try:
        import yaml

        if PLAN.ENTREES_FILE.exists():
            entrees = (yaml.safe_load(PLAN.ENTREES_FILE.read_text(encoding="utf-8")) or {}).get("entrees", []) or []
        if PLAN.SORTIES_FILE.exists():
            sorties = (yaml.safe_load(PLAN.SORTIES_FILE.read_text(encoding="utf-8")) or {}).get("sorties", []) or []
    except Exception:
        pass
    return {"plans": plans, "entrees": entrees, "sorties": sorties}


def donnees_fusion() -> dict:
    res = C.load_json(C.LAB / "fusion" / "resultat.json", {}) or {}
    hist = (C.load_json(C.LAB / "fusion" / "historique.json", {}) or {}).get("points", []) or []
    return {"resultat": res, "historique": hist}


def detail_axe(a: str, v: dict) -> str:
    if a == "2d":
        return ", ".join(f"{k} {sub.get('score')}" for k, sub in (v.get("sous_axes") or {}).items())
    if a == "3d":
        return ", ".join(f"{k} {val}" for k, val in (v.get("composantes") or {}).items())
    if a == "environnement":
        return f"réussite {v.get('reussis')}/{v.get('n')}, actions moy {v.get('actions_moyennes')}, collisions {v.get('collisions_totales')}"
    if a == "reflexion":
        return f"latence médiane {v.get('latence_mediane_ms')} ms, budget {v.get('budget_ms')} ms, qualité {v.get('qualite')}"
    if a == "fusion":
        return " ; ".join(f"{d.get('id')}: texte={d.get('correct_texte')} voix={d.get('voix_ok')}" for d in (v.get("details") or []))
    if a == "texte":
        return f"{v.get('reussis')}/{v.get('n')} justes, mode {v.get('mode')}"
    return ""


# ---------------------------------------------------------------------------
# Textes (terminal et zone de detail)
# ---------------------------------------------------------------------------

def _texte_plan(plan: dict) -> str:
    lignes = [f"Plan proposé — {plan.get('nom')} ({plan.get('slug')}) — statut {plan.get('statut')}", f"Description : {plan.get('description')}"]
    lignes.append("Besoins détectés : " + json.dumps(plan.get("besoins_detectes"), ensure_ascii=False))
    lignes.append("Organes proposés :")
    for o in plan.get("organes") or []:
        lignes.append(f"  - {o.get('capacite')} → {o.get('organe')} (seuil {o.get('seuil_gate')}, statut {o.get('statut')})")
    lignes.append("Pipeline :")
    for e in plan.get("pipeline") or []:
        lignes.append(f"  - {e.get('etape')} [{e.get('organe')}] : {e.get('entree')} → {e.get('sortie')}")
    lignes.append("Config exécutable :")
    lignes.append(json.dumps(plan.get("config_executable"), ensure_ascii=False, indent=1))
    lignes.append("Coût estimé : " + json.dumps(plan.get("cout_estime"), ensure_ascii=False))
    if plan.get("config_fichier"):
        lignes.append("Config fichier : " + str(plan.get("config_fichier")))
    return "\n".join(lignes)


def texte_organes() -> str:
    d = donnees_organes()
    lignes = ["ORGANES — fiches, verdicts d'égalité, greffe", ""]
    lignes.append("Inbox opérateur (models/inbox) : " + (", ".join(d["inbox"]) if d["inbox"] else "vide"))
    lignes.append("Déposer une IA : chemin local dans le projet (dossier, manifeste JSON ou modèle du catalogue).")
    lignes.append("")
    for f in d["fiches"]:
        lic = f.get("licence") or {}
        conf = f.get("_config") or {}
        arch = f.get("architecture_detectee") or {}
        lignes.append(f"- {f.get('id')} | source {f.get('source_id') or '—'} | capacité {f.get('capacite') or '—'} | architecture {arch.get('architecture') or '—'}")
        autorisee = lic.get("greffe_autorisee") if "greffe_autorisee" in lic else (lic.get("statut") == "permissive")
        lignes.append(f"  licence {lic.get('declaree') or '—'} ({'greffe autorisée' if autorisee else 'greffe refusée'}) | verdict {_vlib(f.get('verdict_s62'))} | config {conf.get('statut') or '—'} ({f.get('config_fichier') or '—'})")
    lignes.append("")
    lignes.append(f"Verdicts publiés : {d['n_verdicts']} ingestion(s). Quarantaine : {d['n_quarantaine']}.")
    lignes.append("Actions : disséquer | mettre en quarantaine | déposer et lancer la boucle.")
    return "\n".join(lignes)


def texte_objectifs(plan_slug: str | None = None) -> str:
    d = donnees_objectifs()
    lignes = ["OBJECTIFS — l'agent propose, l'opérateur valide", ""]
    lignes.append("Créer / éditer un objectif (nom, description, entrées nom|source|format, sorties nom|cible|format, contraintes JSON).")
    lignes.append("L'agent traduit l'objectif en config exécutable et montre le plan AVANT de l'appliquer.")
    lignes.append("")
    lignes.append("Objectifs :")
    for pl in d["plans"]:
        lignes.append(f"- {pl.get('nom')} | {len(pl.get('organes') or [])} organe(s), {len(pl.get('pipeline') or [])} étape(s) | statut {pl.get('statut')}" + (f" | config {pl.get('config_fichier')}" if pl.get("config_fichier") else ""))
    if not d["plans"]:
        lignes.append("- aucun objectif")
    lignes.append("")
    cible = None
    if plan_slug:
        for pl in d["plans"]:
            if pl.get("slug") == plan_slug:
                cible = pl
                break
    if cible:
        lignes.append(_texte_plan(cible))
        lignes.append("")
    lignes.append("Entrées déclarées :")
    for e in d["entrees"]:
        lignes.append(f"- {e.get('nom')} — {e.get('source')} ({e.get('format')})")
    if not d["entrees"]:
        lignes.append("- aucune")
    lignes.append("Sorties déclarées :")
    for s in d["sorties"]:
        lignes.append(f"- {s.get('nom')} — {s.get('cible')} ({s.get('format')})")
    if not d["sorties"]:
        lignes.append("- aucune")
    return "\n".join(lignes)


def texte_fusion() -> str:
    d = donnees_fusion()
    res = d["resultat"]
    axes = res.get("axes") or {}
    poids = res.get("poids_axes") or {}
    scel = res.get("scellement") or {}
    lignes = ["FUSION — vérité du corps entier", ""]
    lignes.append(f"Score de fusion global : {res.get('score_global')} (moyenne pondérée des six axes ; mode texte {res.get('mode_texte')} ; organe {res.get('organe_texte')})")
    lignes.append(f"Banque scellée v3 : {scel.get('sha256_fichier_banque')} · scellée le {scel.get('scelle_le')}")
    lignes.append("")
    lignes.append("Axe | Poids | Score | Détail")
    for a in ("texte", "2d", "3d", "environnement", "reflexion", "fusion"):
        v = axes.get(a) or {}
        lignes.append(f"{a} | {poids.get(a)} | {v.get('score')} | {detail_axe(a, v)}")
    lignes.append("")
    lignes.append("Historique (le score doit monter à chaque ingestion) :")
    for p in d["historique"]:
        lignes.append(f"{p.get('date')} | {p.get('evenement')} | {p.get('organe')} | {p.get('mode_texte')} | {p.get('score_global')} | {p.get('delta')}")
    if not d["historique"]:
        lignes.append("- aucun point")
    return "\n".join(lignes)


def texte_journal() -> str:
    lignes = C.lire_journal()
    tous = bool(lignes) and all(l.get("etiquete") for l in lignes)
    out = ["JOURNAL — la vie de Numenia en continu (loi 9)", "", "RÈGLE DU TEMPS — " + REGLE_TEMPS, ""]
    out.append(f"{len(lignes)} événements · tous étiquetés : {tous} · journal data/lab/s62/journal.jsonl")
    out.append("")
    for l in reversed(lignes[-300:]):
        out.append(f"{l.get('date')} | {l.get('etiquette')} | {l.get('evenement')} | {(l.get('loi9') or {}).get('label')} | {'étiqueté' if l.get('etiquete') else 'non étiqueté'}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Actions (meme logique que les anciens boutons web, sans HTTP)
# ---------------------------------------------------------------------------

def _python_console() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.exists():
            return str(alt)
    return sys.executable


def action_dissecter(ident: str) -> tuple[bool, str]:
    ident = (ident or "").strip()
    fiche = C.load_json(C.LAB / "organes" / f"{ident}.json", {})
    if not fiche:
        return False, "fiche inconnue"
    chemin = fiche.get("entree")
    source_id = fiche.get("source_id")
    cmd = [_python_console(), str(ROOT / "scripts" / "s62_dissect.py"), "--chemin", str(chemin)]
    if source_id:
        cmd += ["--id", str(source_id)]
    # aucune pression de duree : pas de timeout global, la dissection prend le temps necessaire
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    C.journaliser(f"S62-dissection-ui-{ident}", "dissection relancee depuis l'application PC S62", [C.LAB / "organes" / f"{ident}.json"], {"code": p.returncode})
    return (p.returncode == 0), ("dissection terminée" if p.returncode == 0 else f"dissection en échec (code {p.returncode})")


def action_deposer(chemin_txt: str) -> tuple[bool, str]:
    chemin = (chemin_txt or "").strip()
    if not chemin:
        return False, "chemin requis"
    p = Path(chemin)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return False, "chemin invalide"
    try:
        p.resolve().relative_to(ROOT.resolve())
    except (ValueError, OSError):
        return False, "chemin invalide"
    C.INBOX.mkdir(parents=True, exist_ok=True)
    if p.is_file() and p.suffix.lower() == ".json":
        dest = C.INBOX / p.name
        if p.resolve() != dest.resolve():
            shutil.copy2(p, dest)
    else:
        dossier = p.parent if p.is_file() else p
        dest = C.INBOX / f"{dossier.name}.json"
        man = C.load_json(dossier / "manifest.json", None)
        if isinstance(man, dict) and man.get("slug"):
            C.write_json(dest, man)
        else:
            C.write_json(dest, {"slug": dossier.name, "dossier": C.rel(dossier), "note": "depot via application S62"})
    proc = subprocess.run(
        [_python_console(), str(ROOT / "scripts" / "numenia_loop_s62.py"), "--once"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    return (proc.returncode == 0), ("boucle exécutée" if proc.returncode == 0 else f"boucle en échec (code {proc.returncode})")


def action_quarantaine(slug: str) -> tuple[bool, str]:
    slug = (slug or "").strip()
    fiche = C.load_json(C.LAB / "organes" / f"{slug}.json", {})
    if not fiche:
        return False, "fiche inconnue"
    reg_file = C.LAB / "quarantaine.json"
    reg = C.load_json(reg_file, {"schema": "numenia.s62.quarantaine.registre/1", "session": C.SESSION, "entrees": []}) or {"entrees": []}
    reg.setdefault("entrees", []).append({"organe": slug, "date": C.now_iso(), "motif": "mise en quarantaine manuelle par l'operateur", "courbe": None})
    C.write_json(reg_file, reg)
    fiche["quarantaine"] = {"schema": "numenia.s62.quarantaine/1", "session": C.SESSION, "organe": slug, "date": C.now_iso(), "motif": "mise en quarantaine manuelle par l'operateur", "statut": "quarantaine", "jamais_integre": True}
    C.write_json(C.LAB / "organes" / f"{slug}.json", fiche)
    C.journaliser("S62-quarantaine-ui-" + slug, "organe mis en quarantaine manuelle par l'operateur depuis l'application PC", [reg_file, C.LAB / "organes" / f"{slug}.json"], {"organe": slug})
    return True, "organe mis en quarantaine"


def _parser_lignes(txt: str, cle_source: str, cle_cible: str) -> list[dict]:
    out = []
    for ligne in (txt or "").splitlines():
        if not ligne.strip():
            continue
        parts = [x.strip() for x in ligne.split("|")]
        if len(parts) < 3:
            continue
        out.append({"nom": parts[0], cle_source: parts[1], cle_cible: parts[2]})
    return out


def action_creer_objectif(nom: str, description: str, entrees_txt: str, sorties_txt: str, contraintes_txt: str, auto: bool = False) -> tuple[bool, str, str | None]:
    nom = (nom or "").strip()
    description = (description or "").strip()
    if not nom or not description:
        return False, "nom et description obligatoires", None
    entrees = _parser_lignes(entrees_txt, "source", "format")
    sorties = _parser_lignes(sorties_txt, "cible", "format")
    try:
        contraintes = json.loads(contraintes_txt or "{}")
    except Exception:
        contraintes = {"hors_ligne": True}
    try:
        plan = PLAN.proposer(
            {"nom": nom, "description": description, "entrées": entrees, "sorties": sorties, "contraintes": contraintes},
            valider=auto,
        )
        plan = PLAN.enregistrer(plan)
    except ValueError as exc:
        return False, str(exc), None
    C.journaliser(
        "S62-objectif-" + plan["slug"],
        f"objectif {'valide (--auto)' if auto else 'propose depuis l application PC'} : {nom}",
        [C.LAB / "objectifs" / f"{plan['slug']}.json"],
        {"statut": plan["statut"]},
    )
    return True, "plan proposé : validation requise" + (" puis appliqué (--auto)" if auto else ""), plan["slug"]


def action_valider_objectif(slug: str) -> tuple[bool, str]:
    slug = (slug or "").strip()
    plan = C.load_json(C.LAB / "objectifs" / f"{slug}.json", {})
    if not plan:
        return False, "objectif inconnu"
    plan["valide_par_operateur"] = True
    plan["statut"] = "valide"
    plan = PLAN.enregistrer(plan)
    C.journaliser(
        "S62-objectif-valide-" + slug,
        "objectif valide et config executable ecrite par l'operateur",
        [C.LAB / "objectifs" / f"{slug}.json"],
        {"statut": "valide"},
    )
    return True, "objectif valide : config executable ecrite"


def action_declarer_entree(nom: str, source: str, format_: str) -> tuple[bool, str]:
    try:
        PLAN.declarer_entree(nom, source, format_)
        return True, "entrée déclarée"
    except ValueError as exc:
        return False, str(exc)


def action_declarer_sortie(nom: str, cible: str, format_: str) -> tuple[bool, str]:
    try:
        PLAN.declarer_sortie(nom, cible, format_)
        return True, "sortie déclarée"
    except ValueError as exc:
        return False, str(exc)


# ---------------------------------------------------------------------------
# API locale, parole et mouvements : etat, actions et textes (terminal + UI)
# ---------------------------------------------------------------------------

API_PORT = 8781
ROUTES_API = [
    {"methode": "GET", "route": "/etat", "role": "état du service local et liste des routes"},
    {"methode": "GET", "route": "/organes", "role": "organes, fiches, verdicts S62 et quarantaine"},
    {"methode": "POST", "route": "/ia", "role": "déposer une IA dans l'inbox et lancer la boucle S62"},
    {"methode": "POST", "route": "/objectifs", "role": "proposer (ou valider) un objectif S62"},
    {"methode": "POST", "route": "/entrees", "role": "déclarer une entrée S62"},
    {"methode": "POST", "route": "/sorties", "role": "déclarer une sortie S62"},
    {"methode": "GET", "route": "/fusion", "role": "score de fusion S62, axes et historique"},
    {"methode": "GET", "route": "/journal", "role": "journal loi 9 S62 complet"},
    {"methode": "POST", "route": "/parler", "role": "synthèse vocale Piper locale d'une phrase"},
    {"methode": "POST", "route": "/mouvements", "role": "phrase française → commandes numenia.act → simulation"},
    {"methode": "POST", "route": "/mouvements/bfs", "role": "chemin BFS local vers le cristal → simulation"},
]
API_PROC = None
API_DERNIER_TEST = {"ok": None, "sortie": ""}
PAROLE_DIR = C.LAB / "parole"
PH_PHRASES = [
    "La réponse est douze.",
    "Bonjour, je suis Numenia, l'agent méticuleux.",
    "Avance de trois cases vers la droite, monte de deux cases puis saisis le cristal et arrête-toi.",
]
DERNIERE_PAROLE = None


def api_token() -> str | None:
    env = os.environ.get("NUMENIA_TOKEN")
    if env and env.strip():
        return env.strip()
    p = C.LAB / "api" / "token.txt"
    if p.exists():
        try:
            tok = p.read_text(encoding="utf-8").strip()
            return tok or None
        except Exception:
            return None
    return None


def api_etat() -> dict:
    proc = API_PROC
    actif = bool(proc is not None and proc.poll() is None)
    tok = api_token()
    return {
        "url": f"http://127.0.0.1:{API_PORT}",
        "actif": actif,
        "pid": proc.pid if actif else None,
        "token": tok,
        "token_present": bool(tok),
        "token_fichier": C.rel(C.LAB / "api" / "token.txt"),
        "routes": ROUTES_API,
    }


def api_demarrer(port: int = API_PORT) -> tuple[bool, str]:
    global API_PROC
    if API_PROC is not None and API_PROC.poll() is None:
        return True, f"API déjà en cours (PID {API_PROC.pid})"
    dossier = C.LAB / "api"
    dossier.mkdir(parents=True, exist_ok=True)
    log_path = dossier / "serveur.log"
    with open(log_path, "a", encoding="utf-8") as log:
        API_PROC = subprocess.Popen(
            [_python_console(), str(ROOT / "scripts" / "numenia_api.py"), "--port", str(port)],
            cwd=str(ROOT),
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW,
        )
    time.sleep(0.8)
    if API_PROC.poll() is not None:
        API_PROC = None
        detail = ""
        try:
            extrait = log_path.read_text(encoding="utf-8", errors="replace")[-600:]
            if "address already in use" in extrait.lower():
                detail = " — le port 8781 est déjà utilisé (une API écoute peut-être déjà ailleurs)"
            elif extrait.strip():
                detail = " — " + extrait.strip().splitlines()[-1][:160]
        except Exception:
            pass
        return False, "API arrêtée au démarrage" + detail + " (voir data/lab/s62/api/serveur.log)"
    C.journaliser(
        "S62-api-ui-demarree",
        f"API locale S62 démarrée depuis l'application PC sur http://127.0.0.1:{port} (jeton local obligatoire, CORS fermé)",
        [log_path],
        {"port": port, "pid": API_PROC.pid},
    )
    return True, f"API locale démarrée sur http://127.0.0.1:{port} (PID {API_PROC.pid})"


def api_arreter() -> tuple[bool, str]:
    global API_PROC
    if API_PROC is None or API_PROC.poll() is not None:
        API_PROC = None
        return True, "API déjà arrêtée"
    pid = API_PROC.pid
    API_PROC.terminate()
    for _ in range(20):
        if API_PROC.poll() is not None:
            break
        time.sleep(0.1)
    if API_PROC.poll() is None:
        API_PROC.kill()
    API_PROC = None
    C.journaliser(
        "S62-api-ui-arretee",
        f"API locale S62 arrêtée depuis l'application PC (PID {pid})",
        [C.LAB / "api" / "serveur.log"],
        {"pid": pid},
    )
    return True, f"API arrêtée (PID {pid})"


def api_tester() -> tuple[bool, str]:
    global API_DERNIER_TEST
    p = subprocess.run(
        [_python_console(), str(ROOT / "scripts" / "numenia_api.py"), "--verifier"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    sortie = (p.stdout or "").strip()
    if not sortie:
        sortie = (p.stderr or "").strip()[-1200:]
    API_DERNIER_TEST = {"ok": p.returncode == 0, "sortie": sortie[-3000:]}
    if p.returncode == 0:
        return True, "test API local réussi (jeton obligatoire, CORS fermé, S62 vérifié, aucun port ouvert)"
    return False, "test API local en échec"


def texte_api() -> str:
    d = api_etat()
    lignes = ["API — service local Numenia S62 (127.0.0.1, jeton obligatoire, CORS fermé)", ""]
    etat = f"en cours (PID {d['pid']})" if d["actif"] else "arrêtée (bouton démarrer dans l'application)"
    lignes.append(f"URL locale : {d['url']} · état : {etat}")
    lignes.append(f"Jeton local : {d['token_fichier']} ({'présent' if d['token_present'] else 'non généré — démarre l’API ou lance un test'}) · env NUMENIA_TOKEN prioritaire")
    lignes.append("Écoute 127.0.0.1 uniquement · CORS fermé · aucune requête sortante · aucune écriture hors inbox/configs/objectifs.")
    lignes.append("")
    lignes.append("Routes (toutes protégées par le jeton) :")
    for r in ROUTES_API:
        lignes.append(f"  {r['methode']:4s} {r['route']:18s} — {r['role']}")
    lignes.append("")
    lignes.append('Exemple : curl -H "Authorization: Bearer <jeton>" http://127.0.0.1:8781/etat')
    if API_DERNIER_TEST.get("sortie"):
        lignes.append("")
        lignes.append("Dernier test : " + ("OK" if API_DERNIER_TEST.get("ok") else "ÉCHEC"))
        lignes.append(API_DERNIER_TEST["sortie"][-1500:])
    return "\n".join(lignes)


def _duree_wav(path: Path) -> float | None:
    try:
        import wave

        with wave.open(str(path), "rb") as handle:
            return round(handle.getnframes() / float(handle.getframerate() or 1), 3)
    except Exception:
        return None


def _lire_hist_parole() -> list[dict]:
    data = C.load_json(PAROLE_DIR / "historique.json", {}) or {}
    return list(data.get("entrees") or [])


def _ecrire_hist_parole(entrees: list[dict]) -> None:
    PAROLE_DIR.mkdir(parents=True, exist_ok=True)
    entrees = entrees[-20:]
    C.write_json(PAROLE_DIR / "historique.json", {"schema": "numenia.s62.parole.historique/1", "session": C.SESSION, "entrees": entrees})
    gardes = {str(e.get("fichier") or "") for e in entrees}
    try:
        for wav in PAROLE_DIR.glob("phrase_*.wav"):
            if C.rel(wav) not in gardes:
                wav.unlink()
    except Exception:
        pass


def _jouer_wav(path: Path) -> bool:
    try:
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return True
    except Exception:
        return False


def action_arreter_son() -> tuple[bool, str]:
    try:
        import winsound

        winsound.PlaySound(None, winsound.SND_PURGE)
        return True, "son arrêté"
    except Exception:
        return True, "aucun son en cours"


def action_parler(texte: str, jouer: bool = True) -> tuple[bool, str]:
    global DERNIERE_PAROLE
    texte = " ".join(str(texte or "").split())
    if not texte:
        return False, "phrase vide"
    if len(texte) > 500:
        return False, "phrase trop longue (500 caractères max)"
    PAROLE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
    wav = PAROLE_DIR / f"phrase_{stamp}.wav"
    t0 = time.time()
    res = C.tts_piper(texte, wav)
    duree = round(time.time() - t0, 3)
    entree = {
        "date": C.now_iso(),
        "texte": texte,
        "fichier": C.rel(wav),
        "octets": res.get("octets"),
        "duree_s": duree,
        "duree_wav_s": _duree_wav(wav),
        "voix": res.get("voix"),
        "moteur": res.get("moteur"),
        "transcription": None,
        "jouee": False,
    }
    if jouer:
        entree["jouee"] = _jouer_wav(wav)
    hist = _lire_hist_parole()
    hist.append(entree)
    _ecrire_hist_parole(hist)
    DERNIERE_PAROLE = entree
    C.journaliser(
        "S62-parole-ui-" + stamp,
        f"phrase synthétisée depuis l'application PC : {texte[:80]} → {entree['fichier']}",
        [wav],
        {"octets": entree["octets"], "duree_wav_s": entree["duree_wav_s"]},
    )
    return True, f"phrase parlée ({entree['duree_wav_s']} s de son) — {entree['fichier']}"


def action_ecouter() -> tuple[bool, str]:
    global DERNIERE_PAROLE
    entree = DERNIERE_PAROLE
    if not entree:
        hist = _lire_hist_parole()
        entree = hist[-1] if hist else None
    if not entree or not entree.get("fichier"):
        return False, "aucune phrase synthétisée à écouter"
    wav = ROOT / entree["fichier"]
    if not wav.exists():
        return False, "fichier audio introuvable"
    res = C.stt_parakeet_batch({"phrase": str(wav)})
    if not res.get("ok"):
        return False, "écoute locale impossible : " + str(res.get("erreur"))
    trans = str((res.get("sorties") or {}).get("phrase") or C.normaliser((res.get("sorties") or {}).get("phrase") or ""))
    entree["transcription"] = trans
    DERNIERE_PAROLE = entree
    hist = _lire_hist_parole()
    for e in reversed(hist):
        if e.get("fichier") == entree["fichier"]:
            e["transcription"] = trans
            break
    _ecrire_hist_parole(hist)
    C.journaliser(
        "S62-ecoute-ui-" + time.strftime("%Y%m%dT%H%M%S"),
        f"écoute locale (Parakeet) de {entree['fichier']} : {trans or '(vide)'}",
        [wav],
        {"transcription": trans},
    )
    return True, f"transcription locale : {trans or '(vide)'}"


def texte_parler() -> str:
    lignes = ["PARLER — synthèse vocale locale (Piper) et écoute (Parakeet)", ""]
    lignes.append("Texte → voix : Piper local, voix fr_FR-siwis-medium (aucun téléchargement, aucun réseau).")
    lignes.append("Voix → texte : Parakeet local (modèle déjà présent). La lecture audio utilise la sortie locale du PC.")
    lignes.append("")
    lignes.append("Exemples de phrases :")
    for i, ph in enumerate(PH_PHRASES, 1):
        lignes.append(f"  {i}. {ph}")
    lignes.append("")
    hist = _lire_hist_parole()
    lignes.append(f"Dernières phrases ({len(hist)} au total, 20 conservées) :")
    for e in reversed(hist[-10:]):
        tr = e.get("transcription")
        lignes.append(f"  {e.get('date')} | {e.get('texte')} | {e.get('fichier')} | {e.get('duree_wav_s')} s | écoute : {tr if tr is not None else '—'}")
    if not hist:
        lignes.append("  - aucune")
    return "\n".join(lignes)


def _horodatage_court() -> str:
    return time.strftime("%Y%m%dT%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"


def action_mouvement(phrase: str) -> dict:
    res = MVT.executer_phrase(phrase)
    MVT.sauvegarder_dernier(res)
    stamp = _horodatage_court()
    env = res["simulation"]["etat_final"]
    C.journaliser(
        "S62-mouvement-ui-" + stamp,
        f"phrase testée depuis l'application PC : {len(res['actions'])} commande(s), position finale {env['position']}, saisis {env['saisis']}",
        [C.LAB / "mouvements" / "dernier.json"],
        {"mode": res.get("mode"), "position": env.get("position"), "saisis": env.get("saisis")},
    )
    return res


def action_mouvement_bfs() -> dict:
    res = MVT.executer_bfs()
    MVT.sauvegarder_dernier(res)
    stamp = _horodatage_court()
    env = res["simulation"]["etat_final"]
    C.journaliser(
        "S62-mouvement-ui-bfs-" + stamp,
        f"chemin BFS testé depuis l'application PC : {len(res['actions'])} commande(s), position finale {env['position']}, saisis {env['saisis']}",
        [C.LAB / "mouvements" / "dernier.json"],
        {"mode": "bfs", "position": env.get("position"), "saisis": env.get("saisis")},
    )
    return res


def _charger_dernier_mouvement() -> dict | None:
    d = C.load_json(C.LAB / "mouvements" / "dernier.json", None)
    return d if isinstance(d, dict) else None


def texte_mouvements() -> str:
    lignes = ["MOUVEMENTS — phrases → commandes numenia.act → simulation sur grille 8×8", ""]
    lignes.append(f"Contrat scellé numenia.act : bouger (dx, dy), saisir (cible), arreter · grille {MVT.TAILLE}×{MVT.TAILLE} · départ {list(MVT.DEPART)} · cristal {list(MVT.CIBLE)} · obstacle {list(MVT.OBSTACLE)}")
    lignes.append("Exemples de phrases :")
    for i, ph in enumerate(MVT.PHRASES, 1):
        lignes.append(f"  {i}. {ph}")
    dernier = _charger_dernier_mouvement()
    if dernier:
        lignes.append("")
        lignes.append(MVT.resume_texte(dernier))
    else:
        lignes.append("")
        lignes.append(MVT.grille_texte(None))
    return "\n".join(lignes)


def donnees_constructeur() -> dict:
    fiche = CONS.charger_fiche() or {}
    return {
        "fiche": fiche,
        "lignes": CONS.lignes_fiche(fiche),
        "hypotheses": CONS.hypotheses_en_cours(fiche),
        "verification": CONS.verifier_fiche(),
        "loyaute": CONS.LOYAUTE_LINE,
    }


def texte_constructeur() -> str:
    d = donnees_constructeur()
    v = d["verification"]
    lignes = ["CONSTRUCTEUR — la fiche de celui qui m'a construite (100 % locale, scellée, jamais exportable par l'API)", ""]
    lignes.append("RÈGLE DU TEMPS — " + REGLE_TEMPS)
    lignes.append("Loyauté : " + d["loyaute"] + " · ce qui est su sert à épargner, jamais à manipuler.")
    lignes.append("Max 1 question personnelle par conversation, et seulement si naturelle.")
    lignes.append("Ce qui n'est pas rempli vaut exactement : « " + CONS.INCONNU + " » — jamais inventé.")
    lignes.append("")
    lignes.append("FAITS CONFIRMÉS / CHAMPS (" + str(len(d["lignes"])) + ") :")
    for row in d["lignes"]:
        src = row.get("source") or {}
        marque = "FAIT CONFIRMÉ" if row["statut"] == "confirme" else ("INCONNU" if row["statut"] == "inconnu" else str(row["statut"]).upper())
        lignes.append(f"- {row['cle']} [{marque}] : {row['valeur']}" + (f" (source : {src.get('fichier')} sha256 {str(src.get('sha256') or '')[:16]}…)" if src.get("fichier") else ""))
    lignes.append("")
    lignes.append("HYPOTHÈSES EN COURS (HYPOTHÈSE jusqu'à confirmation) :")
    for h in d["hypotheses"]:
        lignes.append(f"- {h.get('id')} [HYPOTHÈSE] {h.get('champ')} : {h.get('valeur')} — observation : {h.get('observation')}")
    if not d["hypotheses"]:
        lignes.append("- aucune")
    lignes.append("")
    lignes.append(f"Scellement local : {'valide' if v.get('seal_ok') else 'invalide'} · sha256 fiche {v.get('sha256_fiche')} · export API : interdit · local_only : {d['fiche'].get('local_only')}")
    lignes.append("Chaque ligne est corrigeable par l'opérateur ; la correction se propage dans la mémoire d'identité et le journal loi 9.")
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Fenetre PC native (Tkinter)
# ---------------------------------------------------------------------------

def _tk():
    import tkinter as tk
    from tkinter import messagebox, ttk

    return tk, ttk, messagebox


class ApplicationPC:
    """Fenêtre PC native Numenia (Tkinter), vert phosphore, quatre écrans."""

    ORDRE = ("organes", "objectifs", "fusion", "journal", "api", "parler", "mouvements", "constructeur", "chimie", "biographie", "dialogue")
    TITRES = {
        "organes": "ORGANES — fiches, verdicts d'égalité, greffe",
        "chimie": "CHIMIE — état interne : 7 profils, déclencheur, dynamique, effet mesurable",
        "biographie": "BIOGRAPHIE — narratif vrai + sources hashées cliquables",
        "dialogue": "DIALOGUE — réponses filtrées à l'écran et citation exacte (mémoire : original intact)",
        "objectifs": "OBJECTIFS — l'agent propose, l'opérateur valide",
        "fusion": "FUSION — vérité du corps entier",
        "journal": "JOURNAL — la vie de Numenia en continu (loi 9)",
        "api": "API — service local Numenia (127.0.0.1, jeton, CORS fermé)",
        "parler": "PARLER — synthèse vocale locale (Piper) et écoute (Parakeet)",
        "mouvements": "MOUVEMENTS — phrases → commandes numenia.act → simulation",
        "constructeur": "CONSTRUCTEUR — la fiche de celui qui m'a construite (locale, scellée)",
    }

    def __init__(self, root, auto: bool = False):
        self.tk, self.ttk, self.messagebox = _tk()
        self.root = root
        self.auto = bool(auto)
        self.ecran = "organes"
        self.ecrans: dict[str, "tk.Frame"] = {}
        self.onglets: dict[str, "tk.Button"] = {}
        self._resultats: queue.Queue = queue.Queue()
        self._occupe = False
        self._plan_selection: str | None = None
        self._org_fiches: list[dict] = []
        self._obj_plans: list[dict] = []
        self._api_voir_jeton = False
        self._mvt_resultat = _charger_dernier_mouvement()
        root.title("Numenia S64 — La naissance (application PC, réparée S66)")
        root.configure(bg=COULEURS["fond"])
        root.geometry("1360x860")
        root.minsize(1100, 700)
        self._style()
        self._cadre()
        for nom in self.ORDRE:
            cadre = self.tk.Frame(self.contenu, bg=COULEURS["fond"])
            cadre.grid(row=0, column=0, sticky="nsew")
            self.ecrans[nom] = cadre
            self._construire_ecran(nom, cadre)
        self.contenu.grid_rowconfigure(0, weight=1)
        self.contenu.grid_columnconfigure(0, weight=1)
        self.afficher("organes")
        self.root.protocol("WM_DELETE_WINDOW", self.fermer)
        self.root.bind("<F5>", lambda _e: self.rafraichir())
        self.root.bind("<Control-q>", lambda _e: self.fermer())

    # -- style et cadre ------------------------------------------------------

    def _style(self):
        st = self.ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure(
            "Numenia.Treeview",
            background=COULEURS["panneau"],
            fieldbackground=COULEURS["panneau"],
            foreground=COULEURS["texte"],
            bordercolor=COULEURS["bord"],
            lightcolor=COULEURS["bord"],
            darkcolor=COULEURS["bord"],
            rowheight=22,
            font=("Courier New", 9),
        )
        st.map("Numenia.Treeview", background=[("selected", COULEURS["select"])], foreground=[("selected", COULEURS["titre"])])
        st.configure(
            "Numenia.Treeview.Heading",
            background=COULEURS["entete"],
            foreground=COULEURS["accent"],
            bordercolor=COULEURS["bord"],
            relief="flat",
            font=("Courier New", 9, "bold"),
        )
        st.map("Numenia.Treeview.Heading", background=[("active", COULEURS["bouton2"])])
        st.configure(
            "Numenia.Vertical.TScrollbar",
            background=COULEURS["bouton"],
            troughcolor=COULEURS["fond"],
            bordercolor=COULEURS["bord"],
            arrowcolor=COULEURS["accent"],
            darkcolor=COULEURS["bouton"],
            lightcolor=COULEURS["bouton"],
        )
        st.configure("Numenia.Horizontal.TScrollbar", background=COULEURS["bouton"], troughcolor=COULEURS["fond"], bordercolor=COULEURS["bord"], arrowcolor=COULEURS["accent"])

    def _cadre(self):
        tk = self.tk
        entete = tk.Frame(self.root, bg=COULEURS["fond"])
        entete.pack(side="top", fill="x", padx=16, pady=(12, 0))
        tk.Label(entete, text="NUMENIA // LA MÉTICULE S64 — RÉPARÉE S66", bg=COULEURS["fond"], fg=COULEURS["texte"], font=("Courier New", 18, "bold")).pack(anchor="w")
        tk.Label(
            entete,
            text="Application PC locale — fenêtre native, API locale optionnelle (127.0.0.1, jeton), aucun navigateur, aucun cloud",
            bg=COULEURS["fond"],
            fg=COULEURS["doux"],
            font=("Courier New", 9),
        ).pack(anchor="w", pady=(2, 2))
        tk.Label(
            entete,
            text="RÈGLE DU TEMPS — " + REGLE_TEMPS,
            bg=COULEURS["fond"],
            fg=COULEURS["warn"],
            font=("Courier New", 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        barre = tk.Frame(entete, bg=COULEURS["fond"])
        barre.pack(anchor="w", pady=(0, 8))
        for nom in self.ORDRE:
            b = tk.Button(
                barre,
                text=nom.upper(),
                command=lambda n=nom: self.afficher(n),
                bg=COULEURS["panneau"],
                fg=COULEURS["accent"],
                activebackground=COULEURS["bouton2"],
                activeforeground=COULEURS["titre"],
                relief="ridge",
                bd=1,
                highlightthickness=0,
                font=("Courier New", 10, "bold"),
                padx=14,
                pady=5,
                cursor="hand2",
            )
            b.pack(side="left", padx=(0, 8))
            self.onglets[nom] = b
        tk.Frame(self.root, bg=COULEURS["bord"], height=1).pack(side="top", fill="x", padx=16)

        pied = tk.Frame(self.root, bg=COULEURS["fond"])
        pied.pack(side="bottom", fill="x", padx=16, pady=(0, 10))
        self.statut_label = tk.Label(pied, text="Prêt.", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 10), anchor="w", justify="left")
        self.statut_label.pack(fill="x")
        texte_pied = "100 % hors ligne · API locale optionnelle sur 127.0.0.1 avec jeton · l'agent propose, l'opérateur dispose" + (" · mode --auto actif" if self.auto else "")
        tk.Label(pied, text=texte_pied, bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 8)).pack(anchor="w", pady=(2, 0))

        self.contenu = tk.Frame(self.root, bg=COULEURS["fond"])
        self.contenu.pack(side="top", fill="both", expand=True, padx=16, pady=8)

    def _bouton(self, parent, texte, commande, **kw):
        opts = dict(
            text=texte,
            command=commande,
            bg=COULEURS["bouton"],
            fg=COULEURS["accent"],
            activebackground=COULEURS["bouton2"],
            activeforeground=COULEURS["titre"],
            disabledforeground="#2f6b44",
            relief="ridge",
            bd=1,
            highlightthickness=0,
            font=("Courier New", 9),
            padx=8,
            pady=3,
            cursor="hand2",
        )
        opts.update(kw)
        return self.tk.Button(parent, **opts)

    def _champ(self, parent, var=None, largeur=30, **kw):
        opts = dict(
            bg=COULEURS["champ"],
            fg=COULEURS["accent"],
            insertbackground=COULEURS["texte"],
            readonlybackground=COULEURS["champ"],
            disabledbackground=COULEURS["champ"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=COULEURS["bord"],
            highlightcolor=COULEURS["texte"],
            font=("Courier New", 10),
            width=largeur,
        )
        if var is not None:
            opts["textvariable"] = var
        opts.update(kw)
        return self.tk.Entry(parent, **opts)

    def _zone(self, parent, hauteur=6, largeur=40, lecture=False):
        t = self.tk.Text(
            parent,
            height=hauteur,
            width=largeur,
            bg=COULEURS["champ"],
            fg=COULEURS["detail"],
            insertbackground=COULEURS["texte"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=COULEURS["bord"],
            highlightcolor=COULEURS["texte"],
            font=("Courier New", 10),
            wrap="word",
            padx=6,
            pady=4,
        )
        if lecture:
            t.configure(state="disabled")
        return t

    def _zone_defilante(self, parent, hauteur=6, largeur=60):
        cadre = self.tk.Frame(parent, bg=COULEURS["fond"])
        zone = self._zone(cadre, hauteur=hauteur, largeur=largeur, lecture=True)
        sb = self.ttk.Scrollbar(cadre, orient="vertical", command=zone.yview, style="Numenia.Vertical.TScrollbar")
        zone.configure(yscrollcommand=sb.set)
        zone.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return cadre, zone

    def _remplir_zone(self, zone, texte):
        zone.configure(state="normal")
        zone.delete("1.0", "end")
        zone.insert("1.0", texte)
        zone.configure(state="disabled")

    def _lire_zone(self, zone) -> str:
        return zone.get("1.0", "end").strip()

    def _vider_zone(self, zone):
        zone.delete("1.0", "end")

    def _libelle(self, parent, texte, couleur=None, gras=False, taille=10, **kw):
        return self.tk.Label(
            parent,
            text=texte,
            bg=COULEURS["fond"],
            fg=couleur or COULEURS["doux"],
            font=("Courier New", taille, "bold" if gras else "normal"),
            justify="left",
            anchor="w",
            **kw,
        )

    def _arbre(self, parent, colonnes, hauteur=6, largeurs=None):
        tk, ttk = self.tk, self.ttk
        cadre = tk.Frame(parent, bg=COULEURS["fond"])
        arbre = ttk.Treeview(cadre, columns=[c[0] for c in colonnes], show="headings", height=hauteur, style="Numenia.Treeview", selectmode="browse")
        for cle, titre in colonnes:
            arbre.heading(cle, text=titre, anchor="w")
            arbre.column(cle, anchor="w", width=(largeurs or {}).get(cle, 120), stretch=True, minwidth=50)
        sb = ttk.Scrollbar(cadre, orient="vertical", command=arbre.yview, style="Numenia.Vertical.TScrollbar")
        xsb = ttk.Scrollbar(cadre, orient="horizontal", command=arbre.xview, style="Numenia.Horizontal.TScrollbar")
        arbre.configure(yscrollcommand=sb.set, xscrollcommand=xsb.set)
        arbre.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        cadre.grid_rowconfigure(0, weight=1)
        cadre.grid_columnconfigure(0, weight=1)
        return cadre, arbre

    # -- navigation ----------------------------------------------------------

    def statut(self, message: str, ok: bool | None = None):
        couleur = COULEURS["doux"] if ok is None else (COULEURS["ok"] if ok else COULEURS["ko"])
        self.statut_label.configure(text=message, fg=couleur)

    def afficher(self, nom: str):
        self.ecran = nom
        for cle, cadre in self.ecrans.items():
            if cle == nom:
                cadre.tkraise()
        for cle, b in self.onglets.items():
            if cle == nom:
                b.configure(bg=COULEURS["select"], fg=COULEURS["titre"])
            else:
                b.configure(bg=COULEURS["panneau"], fg=COULEURS["accent"])
        self.rafraichir()

    def rafraichir(self):
        if self.ecran == "organes":
            self._rafraichir_organes()
        elif self.ecran == "objectifs":
            self._rafraichir_objectifs()
        elif self.ecran == "fusion":
            self._rafraichir_fusion()
        elif self.ecran == "journal":
            self._rafraichir_journal()
        elif self.ecran == "api":
            self._rafraichir_api()
        elif self.ecran == "parler":
            self._rafraichir_parler()
        elif self.ecran == "mouvements":
            self._rafraichir_mouvements()
        elif self.ecran == "constructeur":
            self._rafraichir_constructeur()
        elif self.ecran == "dialogue":
            self._rafraichir_dialogue()
        elif self.ecran == "chimie":
            self._rafraichir_chimie()
        elif self.ecran == "biographie":
            self._rafraichir_biographie()

    def fermer(self):
        if API_PROC is not None and API_PROC.poll() is None:
            try:
                api_arreter()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # -- actions longues en arriere-plan ------------------------------------

    def _lancer_en_fond(self, travail, attente: str):
        if self._occupe:
            self.statut("une action est déjà en cours — patiente…", None)
            return
        self._occupe = True
        self.statut(attente, None)

        def cible():
            try:
                ok, msg = travail()
            except Exception as exc:
                ok, msg = False, f"erreur : {exc}"
            self._resultats.put((ok, msg))

        threading.Thread(target=cible, daemon=True).start()
        self.root.after(150, self._surveiller_fond)

    def _surveiller_fond(self):
        try:
            ok, msg = self._resultats.get_nowait()
        except queue.Empty:
            self.root.after(150, self._surveiller_fond)
            return
        self._occupe = False
        self.statut(msg, ok)
        self.rafraichir()

    # -- construction des ecrans --------------------------------------------

    def _construire_ecran(self, nom, cadre):
        if nom == "organes":
            self._construire_organes(cadre)
        elif nom == "objectifs":
            self._construire_objectifs(cadre)
        elif nom == "fusion":
            self._construire_fusion(cadre)
        elif nom == "journal":
            self._construire_journal(cadre)
        elif nom == "api":
            self._construire_api(cadre)
        elif nom == "parler":
            self._construire_parler(cadre)
        elif nom == "mouvements":
            self._construire_mouvements(cadre)
        elif nom == "constructeur":
            self._construire_constructeur(cadre)
        elif nom == "dialogue":
            self._construire_dialogue(cadre)
        elif nom == "chimie":
            self._construire_chimie(cadre)
        elif nom == "biographie":
            self._construire_biographie(cadre)

    # CHIMIE ---------------------------------------------------------------

    def _construire_chimie(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["chimie"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 4))
        self.chimie_info = tk.Label(cadre, text="", bg=COULEURS["fond"], fg=COULEURS["accent"], font=("Courier New", 9, "bold"), anchor="w", justify="left", wraplength=1280)
        self.chimie_info.pack(anchor="w", pady=(0, 4))
        cols = [("profil", "Profil"), ("etat", "État voix"), ("axes", "Axes"), ("energie", "Énergie"), ("declencheur", "Déclencheur"), ("dynamique", "Dynamique"), ("effet", "Effet mesurable attendu")]
        cadre_tree, self.chimie_tree = self._arbre(cadre, cols, hauteur=8, largeurs={"profil": 95, "etat": 85, "axes": 230, "energie": 55, "declencheur": 200, "dynamique": 200, "effet": 380})
        cadre_tree.pack(fill="x", pady=(2, 4))
        barre = tk.Frame(cadre, bg=COULEURS["fond"])
        barre.pack(fill="x", pady=(0, 3))
        for nom in CHIMIE.NOMS_PROFILS:
            self._bouton(barre, f"activer {nom}", lambda n=nom: self._ui_chimie_activer(n)).pack(side="left", padx=(0, 4))
        self._bouton(barre, "co-activer urgence+nouveaute", self._ui_chimie_composer).pack(side="left", padx=(0, 4))
        self.chimie_actif = tk.Label(cadre, text="", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 9), anchor="w", justify="left", wraplength=1280, padx=6, pady=4)
        self.chimie_actif.pack(fill="x", pady=(2, 3))
        self._libelle(cadre, "EFFET SUR LA RÉPONSE RÉELLE (« Qui es-tu ? ») SELON LE PROFIL ACTIF", COULEURS["accent"], True, 9).pack(anchor="w")
        cadre_rep, self.chimie_reponse = self._zone_defilante(cadre, hauteur=3, largeur=100)
        cadre_rep.pack(fill="both", expand=True, pady=(2, 0))

    def _rafraichir_chimie(self):
        etat = CHIMIE.etat_actif()
        actifs = etat["actifs"]
        self.chimie_tree.delete(*self.chimie_tree.get_children())
        for nom, p in CHIMIE.PROFILS.items():
            axes = p["axes"]
            d = p["dynamique"]
            eff = p["effet"]
            if eff.get("type") == "longueur":
                effet_court = "longueur <=75% : " + str(eff.get("marqueur"))
            else:
                effet_court = "ton gated : " + str(eff.get("marqueur"))
            self.chimie_tree.insert("", "end", iid=nom, values=(
                nom, p["etat_voix"], f"R{axes['recompense']} U{axes['urgence']} N{axes['nouveaute']} L{axes['lien']}", p["energie"],
                p["declencheur"]["signal"] + " " + str(p["declencheur"]["comparateur"]) + " " + str(p["declencheur"]["seuil"]),
                f"monte {d['montee_s']}s / plateau {d['plateau_s']}s / decroit {d['decroissance_s']}s",
                effet_court,
            ))
        comp = etat["composite"]
        self.chimie_actif.configure(
            text=f"Actifs : {' + '.join(actifs)} · état de voix : {CHIMIE.etat_voix(comp)} · axes composés : {comp['axes']} · énergie : {comp['energie']} · règle : {CHIMIE.REGLE_COMPOSITION['loi']}"
        )
        self._remplir_zone(self.chimie_reponse, VOIX.generer_reponse("Qui es-tu ?", profils=actifs))

    def _ui_chimie_activer(self, nom):
        try:
            CHIMIE.activer_profil(nom, source="app")
        except ValueError as exc:
            self.statut(str(exc), False)
            return
        self.statut(f"profil chimique actif : {nom} (journalisé dans etat_actif.json)", True)
        self._rafraichir_chimie()

    def _ui_chimie_composer(self):
        CHIMIE.activer_profils(["urgence", "nouveaute"], source="app")
        self.statut("co-activité urgence+nouveauté active : effets composés", True)
        self._rafraichir_chimie()

    # BIOGRAPHIE ---------------------------------------------------------------

    def _construire_biographie(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["biographie"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 4))
        barre = tk.Frame(cadre, bg=COULEURS["fond"])
        barre.pack(fill="x", pady=(0, 3))
        self._bouton(barre, "vérifier les sources (sha256)", self._ui_bio_verifier).pack(side="left", padx=(0, 6))
        self._bouton(barre, "rafraîchir", self._rafraichir_biographie).pack(side="left", padx=(0, 6))
        self.bio_info = tk.Label(barre, text="", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9), anchor="w")
        self.bio_info.pack(side="left", padx=(6, 0))
        self._libelle(cadre, "NARRATIF VRAI (source : journaux loi 9)", COULEURS["accent"], True, 9).pack(anchor="w")
        cadre_zone, self.bio_zone = self._zone_defilante(cadre, hauteur=11, largeur=110)
        cadre_zone.pack(fill="both", expand=True, pady=(2, 4))
        self._libelle(cadre, "SOURCES HASHÉES CLIQUABLES (sélectionne une ligne pour voir le hash complet)", COULEURS["accent"], True, 9).pack(anchor="w")
        cols = [("session", "Session"), ("fichier", "Fichier"), ("lignes", "Lignes"), ("sha256", "sha256"), ("present", "Présent")]
        cadre_tree, self.bio_tree = self._arbre(cadre, cols, hauteur=3, largeurs={"session": 70, "fichier": 300, "lignes": 60, "sha256": 520, "present": 70})
        cadre_tree.pack(fill="x", pady=(2, 2))
        self.bio_tree.bind("<<TreeviewSelect>>", self._selection_biographie)
        self.bio_source_detail = tk.Label(cadre, text="", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 9), anchor="w", justify="left", wraplength=1280, padx=6, pady=4)
        self.bio_source_detail.pack(fill="x", pady=(2, 0))

    def _rafraichir_biographie(self):
        bio = BIO.charger_biographie()
        if not bio:
            self._remplir_zone(self.bio_zone, "Biographie absente : lance s64_biographie.py --construire.")
            self.bio_tree.delete(*self.bio_tree.get_children())
            return
        ver = BIO.verifier_sources(bio)
        self.bio_info.configure(text=f"{bio.get('n_chapitres')} chapitres · sources vérifiées : {'OK' if ver.get('ok') else 'SIGNALÉES'} · sha256 bio {str(CONS.C.sha256_file(BIO.BIO_PATH) or '')[:16]}…")
        self.bio_tree.delete(*self.bio_tree.get_children())
        sources = bio.get("sources") or []
        for s in sources:
            sess = str(s.get("session") or "")
            self.bio_tree.insert("", "end", iid=sess, values=(sess, s.get("fichier"), s.get("n_lignes"), s.get("sha256"), "oui" if s.get("present") else "non"))
        texte = bio.get("raconte_naissance") or ""
        self._remplir_zone(self.bio_zone, texte.rstrip())
        if sources:
            self.bio_tree.selection_set(str(sources[0].get("session")))
            self._selection_biographie()

    def _selection_biographie(self, _event=None):
        sel = self.bio_tree.selection()
        if not sel:
            return
        bio = BIO.charger_biographie()
        ver = BIO.verifier_sources(bio)
        for s in bio.get("sources") or []:
            if str(s.get("session")) == str(sel[0]):
                etat = "vérifiée OK" if ver.get("ok") else "SIGNALÉE : source modifiée depuis l'écriture"
                self.bio_source_detail.configure(
                    text=f"Source {s.get('session')} — {s.get('fichier')} · {s.get('n_lignes')} lignes · sha256 {s.get('sha256')} · présente : {s.get('present')} · {etat}"
                )
                return

    def _ui_bio_verifier(self):
        bio = BIO.charger_biographie()
        ver = BIO.verifier_sources(bio)
        self.statut("sources de la biographie vérifiées : " + ("OK" if ver.get("ok") else "MODIFIÉES — la biographie le signale"), bool(ver.get("ok")))
        self._rafraichir_biographie()

    # DIALOGUE ---------------------------------------------------------------

    def _construire_dialogue(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["dialogue"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 4))
        tk.Label(
            cadre,
            text="La réponse est stockée ORIGINALE dans la mémoire (data/lab/s64/memoire.jsonl) puis filtrée à l'affichage seulement. La citation exacte rend le mot entier entre guillemets. La voix ne filtre jamais.",
            bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9), anchor="w", justify="left", wraplength=1260,
        ).pack(anchor="w", pady=(0, 4))
        ligne = tk.Frame(cadre, bg=COULEURS["fond"])
        ligne.pack(fill="x", pady=(0, 3))
        tk.Label(ligne, text="QUESTION ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.dlg_question = self._champ(ligne, largeur=34)
        self.dlg_question.insert(0, "Qui es-tu ?")
        self.dlg_question.pack(side="left", fill="x", expand=True)
        self._bouton(ligne, "répondre (filtré, mémoire original)", self._ui_dlg_repondre).pack(side="left", padx=(6, 0))
        surface = tk.Frame(cadre, bg=COULEURS["fond"])
        surface.pack(fill="x", pady=(0, 3))
        tk.Label(surface, text="SURFACE (test du filtre) ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.dlg_surface = self._champ(surface, largeur=28)
        self.dlg_surface.insert(0, "putain de sortie")
        self.dlg_surface.pack(side="left", fill="x", expand=True)
        self.dlg_brut = tk.BooleanVar(value=False)
        self._bouton(surface, "afficher la surface (filtrée)", self._ui_dlg_surface).pack(side="left", padx=(6, 0))
        self._bouton(surface, "demander citation exacte", self._ui_dlg_citation).pack(side="left", padx=(6, 0))
        tk.Checkbutton(
            surface, text="mode brut opérateur", variable=self.dlg_brut, command=self._rafraichir_dialogue,
            bg=COULEURS["fond"], fg=COULEURS["doux"], selectcolor=COULEURS["champ"], activebackground=COULEURS["fond"],
            activeforeground=COULEURS["accent"], font=("Courier New", 9), highlightthickness=0,
        ).pack(side="left", padx=(6, 0))
        self.dlg_fatigue = tk.BooleanVar(value=False)
        tk.Checkbutton(
            surface, text="épargne (fatigue)", variable=self.dlg_fatigue, command=self._rafraichir_dialogue,
            bg=COULEURS["fond"], fg=COULEURS["doux"], selectcolor=COULEURS["champ"], activebackground=COULEURS["fond"],
            activeforeground=COULEURS["accent"], font=("Courier New", 9), highlightthickness=0,
        ).pack(side="left", padx=(6, 0))
        ligne_ep = tk.Frame(cadre, bg=COULEURS["fond"])
        ligne_ep.pack(fill="x", pady=(0, 3))
        self.dlg_frustration = tk.BooleanVar(value=False)
        tk.Checkbutton(
            ligne_ep, text="frustration (ne pas re-proposer)", variable=self.dlg_frustration,
            bg=COULEURS["fond"], fg=COULEURS["doux"], selectcolor=COULEURS["champ"], activebackground=COULEURS["fond"],
            activeforeground=COULEURS["accent"], font=("Courier New", 9), highlightthickness=0,
        ).pack(side="left")
        tk.Label(ligne_ep, text=" SUJET FRUSTRÉ ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9)).pack(side="left")
        self.dlg_sujet_frustre = self._champ(ligne_ep, largeur=16)
        self.dlg_sujet_frustre.pack(side="left")
        self.dlg_proposer_question = tk.BooleanVar(value=False)
        tk.Checkbutton(
            ligne_ep, text="question perso (1 max)", variable=self.dlg_proposer_question,
            bg=COULEURS["fond"], fg=COULEURS["doux"], selectcolor=COULEURS["champ"], activebackground=COULEURS["fond"],
            activeforeground=COULEURS["accent"], font=("Courier New", 9), highlightthickness=0,
        ).pack(side="left", padx=(8, 0))
        tk.Label(ligne_ep, text=" CONVERSATION ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9)).pack(side="left")
        self.dlg_conversation = self._champ(ligne_ep, largeur=12)
        self.dlg_conversation.insert(0, "app")
        self.dlg_conversation.pack(side="left")
        panneaux = tk.Frame(cadre, bg=COULEURS["fond"])
        panneaux.pack(fill="both", expand=True, pady=(4, 2))
        gauche = tk.Frame(panneaux, bg=COULEURS["fond"])
        gauche.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self._libelle(gauche, "RÉPONSE FILTRÉE (écrit — p****n)", COULEURS["accent"], True, 10).pack(anchor="w")
        cadre_r, self.dlg_reponse = self._zone_defilante(gauche, hauteur=8, largeur=54)
        cadre_r.pack(fill="both", expand=True, pady=(2, 0))
        droite = tk.Frame(panneaux, bg=COULEURS["fond"])
        droite.pack(side="left", fill="both", expand=True)
        self._libelle(droite, "CITATION EXACTE (mot entier entre guillemets)", COULEURS["accent"], True, 10).pack(anchor="w")
        cadre_c, self.dlg_citation = self._zone_defilante(droite, hauteur=8, largeur=28)
        cadre_c.pack(fill="both", expand=True, pady=(2, 0))
        self.dlg_info = tk.Label(cadre, text="", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9), anchor="w", justify="left", wraplength=1240)
        self.dlg_info.pack(fill="x", pady=(2, 0))

    def _ui_dlg_repondre(self):
        question = self.dlg_question.get().strip() or "Qui es-tu ?"
        fatigue = bool(self.dlg_fatigue.get())
        frustration = bool(self.dlg_frustration.get())
        sujet = self.dlg_sujet_frustre.get().strip()
        conv = (self.dlg_conversation.get().strip() if hasattr(self, "dlg_conversation") else "app") or "app"
        original = VOIX.generer_reponse(question, etat="fatigue" if fatigue else "calme")
        fiche = CONS.charger_fiche()
        signaux = {"fatigue": fatigue, "charge": 0.9 if fatigue else 0.0, "frustration": frustration, "sujet_frustre": sujet}
        prep = CONS.preparer_tour(question, original, signaux, fiche=fiche, conversation_id=conv,
                                  demander_question=bool(self.dlg_proposer_question.get()))
        original = prep["reponse"]
        rec = MEM.enregistrer_tour(question, original, source="app", kind="tour")
        affiche = RENDU.rendre_pour_affichage(original, brut=bool(self.dlg_brut.get()))
        self._remplir_zone(self.dlg_reponse, affiche)
        self.dlg_info.configure(
            text=f"Mémoire : original intact enregistré ({rec['id']}) avant rendu · réponse filtrée à l'écran · mode brut : {'oui' if self.dlg_brut.get() else 'non'} · épargne : fatigue={'oui' if fatigue else 'non'}, frustration={'oui' if frustration else 'non'} · question perso : {'oui' if prep.get('question_personnelle') else 'non'}"
        )
        self.statut("réponse affichée après stockage de l'original ; filtre appliqué à l'affichage seulement", True)

    def _ui_dlg_surface(self):
        surface = self.dlg_surface.get().strip()
        if not surface:
            self.statut("écris une surface de test", False)
            return
        rec = MEM.enregistrer_tour(None, surface, source="app_surface", kind="surface")
        affiche = RENDU.rendre_pour_affichage(surface, brut=bool(self.dlg_brut.get()))
        self._remplir_zone(self.dlg_reponse, affiche)
        self.dlg_info.configure(
            text=f"Mémoire : original intact « {surface} » ({rec['id']}) · affichage filtré : « {affiche} »"
        )
        self.statut("surface stockée originale puis rendue filtrée", True)

    def _ui_dlg_citation(self):
        regles = RENDU.charger_table()
        mot = str((regles[0] if regles else {}).get("mot") or "putain")
        citation = RENDU.citer_exactement(mot)
        self._remplir_zone(self.dlg_citation, citation)
        trouve = MEM.chercher_original(mot)
        self.dlg_info.configure(
            text=f"Citation exacte : {citation} · mot entier, jamais masqué · présent dans la mémoire originale : {trouve['n']} souvenir(s)"
        )
        self.statut(f"citation exacte affichée : {citation}", True)

    def _rafraichir_dialogue(self):
        if not self.dlg_reponse.get("1.0", "end").strip():
            surface = self.dlg_surface.get().strip()
            if surface:
                self._remplir_zone(self.dlg_reponse, RENDU.rendre_pour_affichage(surface, brut=bool(self.dlg_brut.get())))
        if not self.dlg_citation.get("1.0", "end").strip():
            regles = RENDU.charger_table()
            mot = str((regles[0] if regles else {}).get("mot") or "putain")
            self._remplir_zone(self.dlg_citation, RENDU.citer_exactement(mot))

    # ORGANES ---------------------------------------------------------------

    def _construire_organes(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["organes"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))

        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 8))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=8)
        tk.Label(
            inner,
            text="Inbox opérateur — dépose une IA (dossier, manifeste JSON ou modèle du catalogue) : l'agent dissèque, greffe, teste et publie.",
            bg=COULEURS["panneau"],
            fg=COULEURS["accent"],
            font=("Courier New", 10, "bold"),
            anchor="w",
        ).pack(anchor="w")
        ligne = tk.Frame(inner, bg=COULEURS["panneau"])
        ligne.pack(fill="x", pady=(6, 2))
        self.org_inbox_var = tk.StringVar()
        self._champ(ligne, self.org_inbox_var).pack(side="left", fill="x", expand=True)
        self._bouton(ligne, "déposer et lancer la boucle", self._ui_deposer).pack(side="left", padx=(8, 0))
        self.org_inbox_label = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 9), anchor="w", justify="left", wraplength=1040)
        self.org_inbox_label.pack(anchor="w", pady=(4, 0))

        actions = tk.Frame(cadre, bg=COULEURS["fond"])
        actions.pack(fill="x", pady=(0, 4))
        self._bouton(actions, "disséquer", self._ui_dissecter).pack(side="left")
        self._bouton(actions, "mettre en quarantaine", self._ui_quarantaine).pack(side="left", padx=(8, 0))
        self._bouton(actions, "rafraîchir", self.rafraichir).pack(side="left", padx=(8, 0))
        self.org_compte = tk.Label(actions, text="", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9))
        self.org_compte.pack(side="right")

        cols = [
            ("organe", "Organe"),
            ("capacite", "Capacité"),
            ("licence", "Licence"),
            ("verdict", "Verdict S62"),
            ("config", "Config"),
        ]
        cadre_arbre, self.org_tree = self._arbre(
            cadre,
            cols,
            hauteur=8,
            largeurs={"organe": 220, "capacite": 150, "licence": 225, "verdict": 165, "config": 100},
        )
        cadre_arbre.pack(fill="both", expand=True, pady=(0, 6))
        self.org_tree.bind("<<TreeviewSelect>>", self._selection_organe)

        self._libelle(cadre, "DÉTAIL DE L'ORGANE SÉLECTIONNÉ", COULEURS["accent"], True, 10).pack(anchor="w")
        cadre_detail, self.org_detail = self._zone_defilante(cadre, hauteur=6, largeur=80)
        cadre_detail.pack(fill="x", pady=(2, 0))
        self._remplir_zone(self.org_detail, "Sélectionne un organe pour voir sa fiche, puis « disséquer » ou « mettre en quarantaine ».")

    def _rafraichir_organes(self):
        d = donnees_organes()
        self._org_fiches = d["fiches"]
        self.org_tree.delete(*self.org_tree.get_children())
        for i, f in enumerate(self._org_fiches):
            lic = f.get("licence") or {}
            conf = f.get("_config") or {}
            verdict = f.get("verdict_s62") or {}
            libelle_court = str(verdict.get("libelle") or "").split(" (")[0]
            verdict_court = f"{verdict.get('emoji') or ''} {libelle_court}".strip() or "—"
            self.org_tree.insert(
                "",
                "end",
                iid=str(i),
                values=(
                    f.get("id"),
                    f.get("capacite") or "—",
                    lic.get("declaree") or "—",
                    verdict_court,
                    conf.get("statut") or "—",
                ),
            )
        self.org_inbox_label.configure(text="Éléments présents dans models/inbox : " + (", ".join(d["inbox"]) if d["inbox"] else "vide"))
        self.org_compte.configure(text=f"Verdicts publiés : {d['n_verdicts']} ingestion(s) · quarantaine : {d['n_quarantaine']}")
        if self.org_tree.selection():
            self._selection_organe()

    def _selection_organe(self, _event=None):
        sel = self.org_tree.selection()
        if not sel:
            return
        try:
            f = self._org_fiches[int(sel[0])]
        except (ValueError, IndexError):
            return
        lic = f.get("licence") or {}
        conf = f.get("_config") or {}
        arch = f.get("architecture_detectee") or {}
        v = f.get("verdict_s62") or {}
        lignes = [
            f"Organe : {f.get('id')}  ·  source : {f.get('source_id') or '—'}  ·  entrée : {f.get('entree') or '—'}",
            f"Capacité : {f.get('capacite') or '—'}  ·  architecture : {arch.get('architecture') or '—'} ({arch.get('famille') or '—'})",
            f"Licence : {lic.get('declaree') or '—'}  ·  {'greffe autorisée' if lic.get('greffe_autorisee') else 'greffe refusée'}",
            f"Verdict S62 : {_vlib(f.get('verdict_s62'))}" + (f"  ·  motif : {v.get('motif')}" if v.get("motif") else ""),
            f"Config : {conf.get('statut') or '—'}  ·  {f.get('config_fichier') or '—'}  ·  fiche : {f.get('_fiche_path') or '—'}",
        ]
        self._remplir_zone(self.org_detail, "\n".join(lignes))

    def _organe_selectionne(self) -> str | None:
        sel = self.org_tree.selection()
        if not sel:
            return None
        try:
            return str(self._org_fiches[int(sel[0])].get("id"))
        except (ValueError, IndexError):
            return None

    def _ui_deposer(self):
        chemin = self.org_inbox_var.get()
        self._lancer_en_fond(lambda: action_deposer(chemin), "Dépôt et boucle en cours (l'agent dissèque, greffe, teste et publie)…")

    def _ui_dissecter(self):
        ident = self._organe_selectionne()
        if not ident:
            self.statut("sélectionne d'abord un organe dans la liste.", False)
            return
        self._lancer_en_fond(lambda: action_dissecter(ident), f"Dissection de {ident} en cours…")

    def _ui_quarantaine(self):
        ident = self._organe_selectionne()
        if not ident:
            self.statut("sélectionne d'abord un organe dans la liste.", False)
            return
        if not self.messagebox.askyesno("Numenia — quarantaine", f"Mettre l'organe {ident} en quarantaine ?\nSa config sera désactivée."):
            return
        ok, msg = action_quarantaine(ident)
        self.statut(f"{msg} : {ident}" if ok else msg, ok)
        self.rafraichir()

    # OBJECTIFS -------------------------------------------------------------

    def _construire_objectifs(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["objectifs"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))
        corps = tk.Frame(cadre, bg=COULEURS["fond"])
        corps.pack(fill="both", expand=True)

        gauche = tk.Frame(corps, bg=COULEURS["fond"])
        gauche.pack(side="left", fill="y", padx=(0, 12))
        droite = tk.Frame(corps, bg=COULEURS["fond"])
        droite.pack(side="left", fill="both", expand=True)

        self._libelle(gauche, "CRÉER / ÉDITER UN OBJECTIF", COULEURS["accent"], True, 10).pack(anchor="w")
        self._libelle(
            gauche,
            "L'agent traduit l'objectif en config exécutable et montre le plan AVANT de l'appliquer.",
            COULEURS["doux"],
            False,
            9,
            wraplength=380,
        ).pack(anchor="w", pady=(0, 4))
        self._libelle(gauche, "nom", COULEURS["doux"], False, 9).pack(anchor="w")
        self.obj_nom = self._champ(gauche, largeur=46)
        self.obj_nom.pack(fill="x")
        self._libelle(gauche, "description", COULEURS["doux"], False, 9).pack(anchor="w")
        self.obj_desc = self._zone(gauche, hauteur=2, largeur=46)
        self.obj_desc.pack(fill="x")
        self._libelle(gauche, "entrées (une par ligne : nom|source|format)", COULEURS["doux"], False, 9).pack(anchor="w")
        self.obj_entrees = self._zone(gauche, hauteur=2, largeur=46)
        self.obj_entrees.pack(fill="x")
        self._libelle(gauche, "sorties (une par ligne : nom|cible|format)", COULEURS["doux"], False, 9).pack(anchor="w")
        self.obj_sorties = self._zone(gauche, hauteur=2, largeur=46)
        self.obj_sorties.pack(fill="x")
        self._libelle(gauche, "contraintes (JSON)", COULEURS["doux"], False, 9).pack(anchor="w")
        self.obj_contraintes = self._champ(gauche, largeur=46)
        self.obj_contraintes.insert(0, '{"hors_ligne": true}')
        self.obj_contraintes.pack(fill="x")
        self._bouton(gauche, "proposer le plan", self._ui_proposer).pack(anchor="w", pady=(6, 8))
        self._libelle(gauche, "ENTRÉES ET SORTIES DÉCLARÉES", COULEURS["accent"], True, 10).pack(anchor="w")
        self.obj_declarees = self._zone(gauche, hauteur=5, largeur=46, lecture=True)
        self.obj_declarees.pack(fill="both", expand=True, pady=(2, 0))

        cols = [("objectif", "Objectif"), ("taille", "Taille"), ("statut", "Statut / config")]
        cadre_arbre, self.obj_tree = self._arbre(droite, cols, hauteur=4, largeurs={"objectif": 320, "taille": 180, "statut": 220})
        cadre_arbre.pack(fill="x", pady=(0, 4))
        self.obj_tree.bind("<<TreeviewSelect>>", self._selection_objectif)
        barre = tk.Frame(droite, bg=COULEURS["fond"])
        barre.pack(fill="x", pady=(0, 4))
        self._bouton(barre, "valider et appliquer", self._ui_valider).pack(side="left")
        self._bouton(barre, "rafraîchir", self.rafraichir).pack(side="left", padx=(8, 0))
        self._libelle(droite, "PLAN PROPOSÉ", COULEURS["accent"], True, 10).pack(anchor="w")
        cadre_detail, self.obj_detail = self._zone_defilante(droite, hauteur=10, largeur=80)
        cadre_detail.pack(fill="both", expand=True, pady=(2, 6))
        self._remplir_zone(self.obj_detail, "Sélectionne un objectif pour voir le plan proposé, puis « valider et appliquer ».")

        self._libelle(droite, "DÉCLARER UNE ENTRÉE", COULEURS["accent"], True, 9).pack(anchor="w")
        self._libelle(droite, "nom · source (dossier du projet) · format (fichier, dossier surveille, micro, camera, texte)", COULEURS["doux"], False, 8).pack(anchor="w")
        le = tk.Frame(droite, bg=COULEURS["fond"])
        le.pack(fill="x", pady=(1, 3))
        self.ent_nom = self._champ(le, largeur=14)
        self.ent_nom.pack(side="left")
        self.ent_source = self._champ(le, largeur=26)
        self.ent_source.pack(side="left", padx=(4, 0))
        self.ent_format = self._champ(le, largeur=16)
        self.ent_format.pack(side="left", padx=(4, 0))
        self._bouton(le, "déclarer l'entrée", self._ui_declarer_entree).pack(side="left", padx=(6, 0))

        self._libelle(droite, "DÉCLARER UNE SORTIE", COULEURS["accent"], True, 9).pack(anchor="w")
        self._libelle(droite, "nom · cible · format (texte_ecran, voix, fichier, numenia.act)", COULEURS["doux"], False, 8).pack(anchor="w")
        ls = tk.Frame(droite, bg=COULEURS["fond"])
        ls.pack(fill="x", pady=(1, 0))
        self.sor_nom = self._champ(ls, largeur=14)
        self.sor_nom.pack(side="left")
        self.sor_cible = self._champ(ls, largeur=26)
        self.sor_cible.pack(side="left", padx=(4, 0))
        self.sor_format = self._champ(ls, largeur=16)
        self.sor_format.pack(side="left", padx=(4, 0))
        self._bouton(ls, "déclarer la sortie", self._ui_declarer_sortie).pack(side="left", padx=(6, 0))

    def _rafraichir_objectifs(self):
        d = donnees_objectifs()
        self._obj_plans = d["plans"]
        self.obj_tree.delete(*self.obj_tree.get_children())
        for i, pl in enumerate(self._obj_plans):
            self.obj_tree.insert(
                "",
                "end",
                iid=str(i),
                values=(
                    pl.get("nom") or "—",
                    f"{len(pl.get('organes') or [])} organe(s) · {len(pl.get('pipeline') or [])} étape(s)",
                    f"{pl.get('statut') or '—'}" + (f" · {pl.get('config_fichier')}" if pl.get("config_fichier") else ""),
                ),
            )
        lignes = ["Entrées déclarées :"]
        lignes += [f"- {e.get('nom')} — {e.get('source')} ({e.get('format')})" for e in d["entrees"]] or ["- aucune"]
        lignes += ["", "Sorties déclarées :"]
        lignes += [f"- {s.get('nom')} — {s.get('cible')} ({s.get('format')})" for s in d["sorties"]] or ["- aucune"]
        self._remplir_zone(self.obj_declarees, "\n".join(lignes))
        if self._plan_selection:
            for i, pl in enumerate(self._obj_plans):
                if pl.get("slug") == self._plan_selection:
                    self.obj_tree.selection_set(str(i))
                    self.obj_tree.see(str(i))
                    break
        self._afficher_plan_selectionne()

    def _selection_objectif(self, _event=None):
        self._afficher_plan_selectionne()

    def _afficher_plan_selectionne(self):
        sel = self.obj_tree.selection()
        if not sel:
            self._remplir_zone(self.obj_detail, "Sélectionne un objectif pour voir le plan proposé, puis « valider et appliquer ».")
            return
        try:
            pl = self._obj_plans[int(sel[0])]
        except (ValueError, IndexError):
            return
        self._plan_selection = pl.get("slug")
        self._remplir_zone(self.obj_detail, _texte_plan(pl))

    def _ui_proposer(self):
        ok, msg, slug = action_creer_objectif(
            self.obj_nom.get(),
            self._lire_zone(self.obj_desc),
            self._lire_zone(self.obj_entrees),
            self._lire_zone(self.obj_sorties),
            self.obj_contraintes.get(),
            auto=self.auto,
        )
        if ok:
            self._plan_selection = slug
            self.obj_nom.delete(0, "end")
            self._vider_zone(self.obj_desc)
            self._vider_zone(self.obj_entrees)
            self._vider_zone(self.obj_sorties)
            self.obj_contraintes.delete(0, "end")
            self.obj_contraintes.insert(0, '{"hors_ligne": true}')
            self.statut(f"{msg} — {slug}", True)
        else:
            self.statut(msg, False)
        self.rafraichir()

    def _ui_valider(self):
        sel = self.obj_tree.selection()
        if not sel:
            self.statut("sélectionne d'abord un objectif dans la liste.", False)
            return
        try:
            pl = self._obj_plans[int(sel[0])]
        except (ValueError, IndexError):
            return
        slug = pl.get("slug")
        self._plan_selection = slug
        if pl.get("statut") == "valide":
            self.statut(f"objectif déjà valide : {slug}", True)
            return
        ok, msg = action_valider_objectif(slug)
        self.statut(f"{msg} : {slug}" if ok else msg, ok)
        self.rafraichir()

    def _ui_declarer_entree(self):
        ok, msg = action_declarer_entree(self.ent_nom.get(), self.ent_source.get(), self.ent_format.get())
        if ok:
            for champ in (self.ent_nom, self.ent_source, self.ent_format):
                champ.delete(0, "end")
        self.statut(msg, ok)
        self.rafraichir()

    def _ui_declarer_sortie(self):
        ok, msg = action_declarer_sortie(self.sor_nom.get(), self.sor_cible.get(), self.sor_format.get())
        if ok:
            for champ in (self.sor_nom, self.sor_cible, self.sor_format):
                champ.delete(0, "end")
        self.statut(msg, ok)
        self.rafraichir()

    # FUSION ----------------------------------------------------------------

    def _construire_fusion(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["fusion"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))
        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 8))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=8)
        ligne = tk.Frame(inner, bg=COULEURS["panneau"])
        ligne.pack(anchor="w")
        tk.Label(ligne, text="Score de fusion global : ", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 11, "bold")).pack(side="left")
        self.fus_score = tk.Label(ligne, text="—", bg=COULEURS["panneau"], fg=COULEURS["ok"], font=("Courier New", 20, "bold"))
        self.fus_score.pack(side="left")
        self.fus_info = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 9), anchor="w")
        self.fus_info.pack(anchor="w", pady=(2, 0))
        self.fus_scel = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 8), anchor="w")
        self.fus_scel.pack(anchor="w")

        barre = tk.Frame(cadre, bg=COULEURS["fond"])
        barre.pack(fill="x", pady=(0, 4))
        self._bouton(barre, "rafraîchir", self.rafraichir).pack(side="left")
        cols = [("axe", "Axe"), ("poids", "Poids"), ("score", "Score"), ("detail", "Détail mesuré")]
        cadre_arbre, self.fus_tree = self._arbre(cadre, cols, hauteur=6, largeurs={"axe": 120, "poids": 70, "score": 80, "detail": 700})
        cadre_arbre.pack(fill="x", pady=(0, 8))
        self._libelle(cadre, "HISTORIQUE (le score doit monter à chaque ingestion)", COULEURS["accent"], True, 10).pack(anchor="w")
        cols_h = [("date", "Date"), ("evenement", "Événement"), ("organe", "Organe"), ("mode", "Mode texte"), ("score", "Score global"), ("delta", "Delta")]
        cadre_hist, self.fus_hist = self._arbre(
            cadre,
            cols_h,
            hauteur=6,
            largeurs={"date": 135, "evenement": 505, "organe": 200, "mode": 80, "score": 100, "delta": 65},
        )
        cadre_hist.pack(fill="both", expand=True, pady=(2, 0))

    def _rafraichir_fusion(self):
        d = donnees_fusion()
        res = d["resultat"]
        axes = res.get("axes") or {}
        poids = res.get("poids_axes") or {}
        scel = res.get("scellement") or {}
        sg = res.get("score_global")
        self.fus_score.configure(text=str(sg if sg is not None else "—"), fg=COULEURS["ok"] if sg is not None and sg >= 0.95 else COULEURS["warn"])
        self.fus_info.configure(text=f"moyenne pondérée des six axes · mode texte {res.get('mode_texte')} · organe {res.get('organe_texte')}")
        self.fus_scel.configure(text=f"Banque scellée v3 : {scel.get('sha256_fichier_banque')} · scellée le {scel.get('scelle_le')}")
        self.fus_tree.delete(*self.fus_tree.get_children())
        for a in ("texte", "2d", "3d", "environnement", "reflexion", "fusion"):
            v = axes.get(a) or {}
            self.fus_tree.insert("", "end", values=(a, poids.get(a), v.get("score"), detail_axe(a, v)))
        self.fus_hist.delete(*self.fus_hist.get_children())
        for p in d["historique"]:
            date = str(p.get("date") or "")
            self.fus_hist.insert(
                "",
                "end",
                values=(date[:16].replace("T", " "), p.get("evenement"), p.get("organe"), p.get("mode_texte"), p.get("score_global"), p.get("delta")),
            )
        if not d["historique"]:
            self.fus_hist.insert("", "end", values=("—", "aucun point", "", "", "", ""))

    # JOURNAL ---------------------------------------------------------------

    def _construire_journal(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["journal"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))
        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 8))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=8)
        self.jou_info = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 10), anchor="w", justify="left")
        self.jou_info.pack(anchor="w")
        barre = tk.Frame(cadre, bg=COULEURS["fond"])
        barre.pack(fill="x", pady=(0, 4))
        self._bouton(barre, "rafraîchir", self.rafraichir).pack(side="left")
        cols = [("date", "Date"), ("etiquette", "Étiquette"), ("evenement", "Événement"), ("loi9", "Loi 9"), ("statut", "Statut")]
        cadre_arbre, self.jou_tree = self._arbre(
            cadre,
            cols,
            hauteur=20,
            largeurs={"date": 135, "etiquette": 285, "evenement": 395, "loi9": 175, "statut": 95},
        )
        cadre_arbre.pack(fill="both", expand=True)

    def _rafraichir_journal(self):
        lignes = C.lire_journal()
        tous = bool(lignes) and all(l.get("etiquete") for l in lignes)
        self.jou_info.configure(
            text=f"{len(lignes)} événements · tous étiquetés : {'oui' if tous else 'non'} · journal data/lab/s62/journal.jsonl",
            fg=COULEURS["ok"] if tous else COULEURS["ko"],
        )
        self.jou_tree.delete(*self.jou_tree.get_children())
        for l in reversed(lignes[-300:]):
            date = str(l.get("date") or "")
            self.jou_tree.insert(
                "",
                "end",
                values=(date[:16].replace("T", " "), l.get("etiquette"), l.get("evenement"), str((l.get("loi9") or {}).get("label") or "").split(" : ")[0], "étiqueté" if l.get("etiquete") else "non étiqueté"),
            )


    # API -------------------------------------------------------------------

    def _construire_api(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["api"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))
        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 8))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=8)
        self.api_statut_label = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 10, "bold"), anchor="w")
        self.api_statut_label.pack(anchor="w")
        self.api_info_label = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 8), anchor="w", justify="left", wraplength=1040)
        self.api_info_label.pack(anchor="w", pady=(2, 4))
        ligne = tk.Frame(inner, bg=COULEURS["panneau"])
        ligne.pack(fill="x", pady=(2, 0))
        tk.Label(ligne, text="JETON LOCAL ", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 9, "bold")).pack(side="left")
        self.api_token_var = tk.StringVar()
        self.api_token_champ = self._champ(ligne, self.api_token_var, largeur=52, state="readonly")
        self.api_token_champ.pack(side="left", fill="x", expand=True)
        self._bouton(ligne, "afficher / masquer", self._ui_api_voir_jeton).pack(side="left", padx=(6, 0))
        self._bouton(ligne, "copier le jeton", self._ui_api_copier).pack(side="left", padx=(6, 0))
        barre = tk.Frame(cadre, bg=COULEURS["fond"])
        barre.pack(fill="x", pady=(0, 4))
        self._bouton(barre, "démarrer l'API", self._ui_api_demarrer).pack(side="left")
        self._bouton(barre, "arrêter l'API", self._ui_api_arreter).pack(side="left", padx=(6, 0))
        self._bouton(barre, "tester l'API (sans port)", self._ui_api_tester).pack(side="left", padx=(6, 0))
        self._bouton(barre, "rafraîchir", self.rafraichir).pack(side="left", padx=(6, 0))
        cols = [("methode", "Méthode"), ("route", "Route"), ("role", "Rôle")]
        cadre_arbre, self.api_tree = self._arbre(cadre, cols, hauteur=8, largeurs={"methode": 80, "route": 220, "role": 700})
        cadre_arbre.pack(fill="x", pady=(0, 6))
        self._libelle(cadre, "DERNIER TEST ET MODE D'EMPLOI", COULEURS["accent"], True, 10).pack(anchor="w")
        cadre_detail, self.api_detail = self._zone_defilante(cadre, hauteur=9, largeur=80)
        cadre_detail.pack(fill="both", expand=True, pady=(2, 0))

    def _rafraichir_api(self):
        d = api_etat()
        if d["actif"]:
            self.api_statut_label.configure(text=f"● API EN COURS — PID {d['pid']} — {d['url']}", fg=COULEURS["ok"])
        else:
            self.api_statut_label.configure(text=f"○ API ARRÊTÉE — {d['url']} (démarre-la pour l'utiliser)", fg=COULEURS["warn"])
        self.api_info_label.configure(
            text="Écoute 127.0.0.1 uniquement · jeton obligatoire (data/lab/s62/api/token.txt, env NUMENIA_TOKEN prioritaire) · CORS fermé · aucune requête sortante · écritures limitées à l'inbox, aux objectifs, à la parole et aux mouvements."
        )
        tok = d.get("token")
        if tok and self._api_voir_jeton:
            self.api_token_var.set(tok)
        elif tok:
            self.api_token_var.set("•" * min(32, max(12, len(tok))))
        else:
            self.api_token_var.set("(non généré — démarre l'API pour le créer)")
        self.api_tree.delete(*self.api_tree.get_children())
        for r in ROUTES_API:
            self.api_tree.insert("", "end", values=(r["methode"], r["route"], r["role"]))
        lignes = []
        if API_DERNIER_TEST.get("sortie"):
            lignes.append("DERNIER TEST : " + ("OK" if API_DERNIER_TEST.get("ok") else "ÉCHEC"))
            lignes.append(API_DERNIER_TEST["sortie"])
            lignes.append("")
        else:
            lignes.append("Aucun test lancé depuis l'application. Le bouton « tester l'API (sans port) » vérifie tout sans ouvrir de port.")
            lignes.append("")
        lignes.extend([
            "Service local optionnel : Flask sur 127.0.0.1, jeton local en en-tête Authorization: Bearer <jeton> ou X-Numenia-Token.",
            "« tester l'API (sans port) » exécute une vérification en mémoire (Flask test_client) : jeton obligatoire, CORS fermé, routes S62, mouvements.",
            "",
            "Exemple de requête locale :",
            '  curl -H "Authorization: Bearer <jeton>" http://127.0.0.1:8781/etat',
            '  curl -X POST -H "Authorization: Bearer <jeton>" -H "Content-Type: application/json" -d "{\"phrase\":\"avance de deux cases vers la droite\"}" http://127.0.0.1:8781/mouvements',
            "",
        ])
        self._remplir_zone(self.api_detail, "\n".join(lignes))

    def _ui_api_voir_jeton(self):
        self._api_voir_jeton = not self._api_voir_jeton
        self._rafraichir_api()

    def _ui_api_copier(self):
        tok = api_token()
        if not tok:
            self.statut("aucun jeton local : démarre l'API ou lance un test pour le générer", False)
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(tok)
            self.root.update()
            self.statut("jeton local copié dans le presse-papiers", True)
        except Exception as exc:
            self.statut(f"copie impossible : {exc}", False)

    def _ui_api_demarrer(self):
        ok, msg = api_demarrer()
        self.statut(msg, ok)
        self.rafraichir()

    def _ui_api_arreter(self):
        ok, msg = api_arreter()
        self.statut(msg, ok)
        self.rafraichir()

    def _ui_api_tester(self):
        self._lancer_en_fond(api_tester, "Test de l'API local (mémoire, sans port)…")

    # PARLER ----------------------------------------------------------------

    def _construire_parler(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["parler"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))
        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 6))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=6)
        tk.Label(inner, text="Texte → voix : Piper local fr_FR-siwis-medium · voix → texte : Parakeet local · lecture sur la sortie audio du PC", bg=COULEURS["panneau"], fg=COULEURS["accent"], font=("Courier New", 9, "bold"), anchor="w").pack(anchor="w")
        ligne = tk.Frame(inner, bg=COULEURS["panneau"])
        ligne.pack(fill="x", pady=(4, 0))
        tk.Label(ligne, text="PHRASE ", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.par_texte = self._champ(ligne, largeur=58)
        self.par_texte.insert(0, PH_PHRASES[0])
        self.par_texte.pack(side="left", fill="x", expand=True)
        self._bouton(ligne, "parler (synthèse + lecture)", self._ui_par_parler).pack(side="left", padx=(6, 0))
        presets = tk.Frame(cadre, bg=COULEURS["fond"])
        presets.pack(fill="x", pady=(0, 4))
        self._libelle(presets, "exemples :", COULEURS["doux"], False, 9).pack(side="left")
        for i in range(len(PH_PHRASES)):
            self._bouton(presets, f"dire l'exemple {i + 1}", lambda i=i: self._ui_par_preset(i)).pack(side="left", padx=(4, 0))
        self._bouton(presets, "réécouter", self._ui_par_rejouer).pack(side="left", padx=(8, 0))
        self._bouton(presets, "arrêter le son", self._ui_par_arreter_son).pack(side="left", padx=(4, 0))
        self._bouton(presets, "écouter / transcrire (Parakeet)", self._ui_par_ecouter).pack(side="left", padx=(4, 0))
        self._bouton(presets, "rafraîchir", self.rafraichir).pack(side="left", padx=(4, 0))
        corps = tk.Frame(cadre, bg=COULEURS["fond"])
        corps.pack(fill="both", expand=True)
        gauche = tk.Frame(corps, bg=COULEURS["fond"])
        gauche.pack(side="left", fill="y", padx=(0, 10))
        self._libelle(gauche, "ONDE DU DERNIER SON", COULEURS["accent"], True, 9).pack(anchor="w")
        self.par_canvas = tk.Canvas(gauche, width=390, height=96, bg=COULEURS["champ"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        self.par_canvas.pack(anchor="w", pady=(2, 4))
        self._libelle(gauche, "DÉTAIL DE LA DERNIÈRE PHRASE", COULEURS["accent"], True, 9).pack(anchor="w")
        cadre_det, self.par_detail = self._zone_defilante(gauche, hauteur=5, largeur=48)
        cadre_det.pack(fill="both", expand=True)
        droite = tk.Frame(corps, bg=COULEURS["fond"])
        droite.pack(side="left", fill="both", expand=True)
        self._libelle(droite, "HISTORIQUE DES PHRASES TESTÉES", COULEURS["accent"], True, 9).pack(anchor="w")
        cols = [("date", "Date"), ("texte", "Phrase"), ("fichier", "Fichier audio"), ("duree", "Durée"), ("ecoute", "Écoute / transcription")]
        cadre_arbre, self.par_tree = self._arbre(droite, cols, hauteur=11, largeurs={"date": 100, "texte": 190, "fichier": 170, "duree": 55, "ecoute": 180})
        cadre_arbre.pack(fill="both", expand=True, pady=(2, 0))
        self.par_tree.bind("<<TreeviewSelect>>", self._selection_parole)

    def _dessiner_onde(self, wav_path: Path | None):
        c = self.par_canvas
        c.delete("all")
        w, h = 390, 96
        c.create_line(0, h // 2, w, h // 2, fill=COULEURS["bord"])
        if not wav_path or not Path(wav_path).exists():
            c.create_text(w // 2, h // 2 - 12, text="aucun son — écris une phrase puis « parler »", fill=COULEURS["doux"], font=("Courier New", 9))
            return
        try:
            import struct
            import wave

            with wave.open(str(wav_path), "rb") as handle:
                frames = handle.readframes(handle.getnframes())
                width = handle.getsampwidth()
                channels = handle.getnchannels()
            if width != 2 or not frames:
                raise ValueError("format audio non PCM16")
            samples = struct.unpack("<" + "h" * (len(frames) // 2), frames)
            if channels > 1:
                samples = samples[::channels]
            n = len(samples)
            pas = max(1, n // w)
            for x in range(w):
                bloc = samples[x * pas:(x + 1) * pas]
                if not bloc:
                    continue
                amp = max(abs(v) for v in bloc) / 32768.0
                demi = max(1, int(amp * (h // 2 - 4)))
                couleur = COULEURS["texte"] if amp > 0.15 else COULEURS["doux"]
                c.create_line(x, h // 2 - demi, x, h // 2 + demi, fill=couleur)
        except Exception as exc:
            c.create_text(8, 10, anchor="nw", text=f"onde indisponible : {exc}", fill=COULEURS["ko"], font=("Courier New", 8))

    def _rafraichir_parler(self):
        hist = _lire_hist_parole()
        self.par_tree.delete(*self.par_tree.get_children())
        for i, e in enumerate(reversed(hist)):
            date = str(e.get("date") or "")
            self.par_tree.insert(
                "",
                "end",
                iid=str(i),
                values=(date[5:16].replace("T", " "), e.get("texte"), e.get("fichier"), f"{e.get('duree_wav_s')} s", e.get("transcription") or "—"),
            )
        e = DERNIERE_PAROLE
        if not e and hist:
            e = hist[-1]
        if e:
            wav = ROOT / str(e.get("fichier") or "")
            lignes = [
                f"Phrase : {e.get('texte')}",
                f"Fichier : {e.get('fichier')} ({e.get('octets')} octets, {e.get('duree_wav_s')} s de son)",
                f"Synthèse : {e.get('duree_s')} s · voix {e.get('voix')} · {e.get('moteur')}",
                f"Lecture locale demandée : {'oui' if e.get('jouee') else 'non ou indisponible'}",
                f"Écoute / transcription Parakeet : {e.get('transcription') if e.get('transcription') is not None else '— (bouton « écouter / transcrire »)'}",
            ]
            self._remplir_zone(self.par_detail, "\n".join(lignes))
            self._dessiner_onde(wav)
        else:
            self._remplir_zone(self.par_detail, "Aucune phrase testée. Écris une phrase ou choisis un exemple, puis clique « parler (synthèse + lecture) ». Puis « écouter / transcrire » pour vérifier le retour voix → texte.")
            self._dessiner_onde(None)

    def _selection_parole(self, _event=None):
        sel = self.par_tree.selection()
        if not sel:
            return
        hist = list(reversed(_lire_hist_parole()))
        try:
            e = hist[int(sel[0])]
        except (ValueError, IndexError):
            return
        wav = ROOT / str(e.get("fichier") or "")
        lignes = [
            f"Phrase : {e.get('texte')}",
            f"Fichier : {e.get('fichier')} ({e.get('octets')} octets, {e.get('duree_wav_s')} s de son)",
            f"Synthèse : {e.get('duree_s')} s · voix {e.get('voix')} · {e.get('moteur')}",
            f"Écoute / transcription Parakeet : {e.get('transcription') if e.get('transcription') is not None else '— (bouton « écouter / transcrire »)'}",
        ]
        self._remplir_zone(self.par_detail, "\n".join(lignes))
        self._dessiner_onde(wav)

    def _ui_par_preset(self, i: int):
        if 0 <= i < len(PH_PHRASES):
            self.par_texte.delete(0, "end")
            self.par_texte.insert(0, PH_PHRASES[i])
            self._ui_par_parler()

    def _ui_par_parler(self):
        texte = self.par_texte.get()
        if not texte.strip():
            self.statut("écris une phrase ou choisis un exemple", False)
            return
        self._lancer_en_fond(lambda: action_parler(texte, jouer=True), "Synthèse vocale locale (Piper) et lecture…")

    def _ui_par_rejouer(self):
        entree = DERNIERE_PAROLE
        if not entree:
            hist = _lire_hist_parole()
            entree = hist[-1] if hist else None
        if not entree:
            self.statut("aucune phrase à réécouter", False)
            return
        wav = ROOT / str(entree.get("fichier") or "")
        if _jouer_wav(wav):
            self.statut(f"lecture locale : {entree.get('fichier')}", True)
        else:
            self.statut("lecture audio indisponible sur ce poste", False)

    def _ui_par_arreter_son(self):
        ok, msg = action_arreter_son()
        self.statut(msg, ok)

    def _ui_par_ecouter(self):
        entree = DERNIERE_PAROLE
        if not entree:
            hist = _lire_hist_parole()
            if not hist:
                self.statut("synthétise d'abord une phrase à écouter", False)
                return
            DERNIERE_PAROLE = hist[-1]
        self._lancer_en_fond(action_ecouter, "Écoute locale (Parakeet) en cours…")

    # MOUVEMENTS ------------------------------------------------------------

    def _construire_mouvements(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["mouvements"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 6))
        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 6))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=6)
        tk.Label(
            inner,
            text=f"Contrat scellé numenia.act : bouger (dx, dy), saisir (cible), arreter · grille {MVT.TAILLE}×{MVT.TAILLE} · départ {list(MVT.DEPART)} · cristal {list(MVT.CIBLE)} · obstacle {list(MVT.OBSTACLE)}",
            bg=COULEURS["panneau"],
            fg=COULEURS["accent"],
            font=("Courier New", 9, "bold"),
            anchor="w",
        ).pack(anchor="w")
        ligne = tk.Frame(inner, bg=COULEURS["panneau"])
        ligne.pack(fill="x", pady=(4, 0))
        tk.Label(ligne, text="PHRASE ", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.mvt_phrase = self._champ(ligne, largeur=70)
        self.mvt_phrase.insert(0, MVT.PHRASES[0])
        self.mvt_phrase.pack(side="left", fill="x", expand=True)
        self._bouton(ligne, "traduire et jouer", self._ui_mvt_jouer).pack(side="left", padx=(6, 0))
        self._bouton(ligne, "chemin BFS vers le cristal", self._ui_mvt_bfs).pack(side="left", padx=(6, 0))
        self._bouton(ligne, "réinitialiser", self._ui_mvt_reset).pack(side="left", padx=(6, 0))
        exemples = tk.Frame(cadre, bg=COULEURS["fond"])
        exemples.pack(fill="x", pady=(0, 4))
        self._libelle(exemples, "exemples :", COULEURS["doux"], False, 9).pack(side="left")
        for i, lib in enumerate(("cristal (droite+monte+saisir)", "droite ×2", "descendre ×3 + gauche", "reculer ×2", "monter ×2")):
            self._bouton(exemples, lib, lambda i=i: self._ui_mvt_preset(i)).pack(side="left", padx=(4, 0))
        corps = tk.Frame(cadre, bg=COULEURS["fond"])
        corps.pack(fill="both", expand=True)
        gauche = tk.Frame(corps, bg=COULEURS["fond"])
        gauche.pack(side="left", fill="y", padx=(0, 10))
        self.mvt_canvas = tk.Canvas(gauche, width=366, height=366, bg=COULEURS["champ"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        self.mvt_canvas.pack(anchor="w")
        self._libelle(gauche, "D = départ · A = agent · C = cristal · X = obstacle · ligne = trace", COULEURS["doux"], False, 8).pack(anchor="w", pady=(3, 0))
        droite = tk.Frame(corps, bg=COULEURS["fond"])
        droite.pack(side="left", fill="both", expand=True)
        self._libelle(droite, "COMMANDES EXÉCUTÉES", COULEURS["accent"], True, 9).pack(anchor="w")
        cols = [("n", "#"), ("cmd", "Commande"), ("params", "Paramètres"), ("resultat", "Résultat")]
        cadre_arbre, self.mvt_tree = self._arbre(droite, cols, hauteur=8, largeurs={"n": 40, "cmd": 90, "params": 170, "resultat": 390})
        cadre_arbre.pack(fill="x", pady=(2, 4))
        self._libelle(droite, "DÉTAIL COMPLET (COMMANDES JSON, ÉTAT FINAL, GRILLE)", COULEURS["accent"], True, 9).pack(anchor="w")
        cadre_det, self.mvt_detail = self._zone_defilante(droite, hauteur=10, largeur=80)
        cadre_det.pack(fill="both", expand=True, pady=(2, 0))

    def _dessiner_grille(self, resultat: dict | None):
        c = self.mvt_canvas
        c.delete("all")
        sim = (resultat or {}).get("simulation") or {}
        env = sim.get("etat_final") or MVT.etat_initial()
        taille = int(env.get("taille") or MVT.TAILLE)
        marge, cell = 38, 36
        x0 = y0 = marge
        cote = cell * taille
        c.create_text(x0 + cote // 2, 14, text="GRILLE 8×8 — AGENT LOCAL", fill=COULEURS["doux"], font=("Courier New", 8))
        for i in range(taille + 1):
            c.create_line(x0 + i * cell, y0, x0 + i * cell, y0 + cote, fill=COULEURS["bord"])
            c.create_line(x0, y0 + i * cell, x0 + cote, y0 + i * cell, fill=COULEURS["bord"])
        for i in range(taille):
            c.create_text(x0 + i * cell + cell // 2, y0 + cote + 12, text=str(i), fill=COULEURS["doux"], font=("Courier New", 8))
            c.create_text(x0 - 14, y0 + i * cell + cell // 2, text=str(i), fill=COULEURS["doux"], font=("Courier New", 8))

        def centre(pos):
            return (x0 + int(pos[0]) * cell + cell // 2, y0 + int(pos[1]) * cell + cell // 2)

        depart = env.get("depart")
        cible = env.get("cible")
        obstacle = env.get("obstacle")
        trace = env.get("trace") or []
        if len(trace) > 1:
            pts = []
            for p in trace:
                pts.extend(centre(p))
            c.create_line(*pts, fill=COULEURS["texte"], width=2, smooth=False)
        if depart:
            cx, cy = centre(depart)
            c.create_text(cx, cy, text="D", fill=COULEURS["doux"], font=("Courier New", 10, "bold"))
        if obstacle:
            cx, cy = centre(obstacle)
            c.create_rectangle(cx - cell // 2 + 4, cy - cell // 2 + 4, cx + cell // 2 - 4, cy + cell // 2 - 4, outline=COULEURS["ko"], fill="#2a0808")
            c.create_text(cx, cy, text="X", fill=COULEURS["ko"], font=("Courier New", 10, "bold"))
        if cible:
            cx, cy = centre(cible)
            r = 11
            c.create_polygon(cx, cy - r - 2, cx + r, cy, cx, cy + r + 2, cx - r, cy, outline=COULEURS["warn"], fill="#3a2e08", width=2)
            c.create_text(cx, cy, text="C", fill=COULEURS["warn"], font=("Courier New", 9, "bold"))
        pos = env.get("position")
        if pos:
            cx, cy = centre(pos)
            r = 13
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=COULEURS["texte"], fill="#0b5a24", width=2)
            c.create_text(cx, cy, text="A", fill=COULEURS["titre"], font=("Courier New", 10, "bold"))
        if trace:
            for p in trace[1:-1]:
                cx, cy = centre(p)
                c.create_oval(cx - 2, cy - 2, cx + 2, cy + 2, fill=COULEURS["texte"], outline="")

    def _afficher_mouvement(self, resultat: dict | None):
        self.mvt_tree.delete(*self.mvt_tree.get_children())
        if resultat:
            sim = resultat.get("simulation") or {}
            for e in sim.get("etapes") or []:
                self.mvt_tree.insert("", "end", values=(e.get("n"), e.get("cmd"), json.dumps(e.get("params"), ensure_ascii=False), e.get("resultat")))
            self._remplir_zone(self.mvt_detail, MVT.resume_texte(resultat))
        else:
            self._remplir_zone(
                self.mvt_detail,
                "Grille initiale — aucune commande jouée.\n\n"
                + MVT.grille_texte(None)
                + "\n\nExemples :\n"
                + "\n".join(f"  {i}. {p}" for i, p in enumerate(MVT.PHRASES, 1))
                + "\n\n« traduire et jouer » : phrase française → commandes numenia.act validées → simulation. « chemin BFS vers le cristal » : itinéraire le plus court calculé localement.",
            )
        self._dessiner_grille(resultat)

    def _rafraichir_mouvements(self):
        self._afficher_mouvement(getattr(self, "_mvt_resultat", None))

    def _ui_mvt_preset(self, i: int):
        if 0 <= i < len(MVT.PHRASES):
            self.mvt_phrase.delete(0, "end")
            self.mvt_phrase.insert(0, MVT.PHRASES[i])
            self._ui_mvt_jouer()

    def _ui_mvt_jouer(self):
        phrase = self.mvt_phrase.get().strip()
        if not phrase:
            self.statut("écris une phrase de mouvement ou choisis un exemple", False)
            return
        try:
            res = action_mouvement(phrase)
        except ValueError as exc:
            self.statut(str(exc), False)
            self._remplir_zone(self.mvt_detail, f"Phrase refusée : {exc}\n\nLa grille et le dernier résultat restent inchangés.")
            return
        self._mvt_resultat = res
        env = res["simulation"]["etat_final"]
        msg = f"{len(res['actions'])} commande(s) · position {env['position']} · cristal saisi : {'oui' if env['saisis'] else 'non'} · collisions : {len(env['collisions'])}"
        self.statut(msg, bool(env.get("sur_cible") and env.get("saisis")))
        self._rafraichir_mouvements()

    def _ui_mvt_bfs(self):
        try:
            res = action_mouvement_bfs()
        except ValueError as exc:
            self.statut(str(exc), False)
            return
        self._mvt_resultat = res
        env = res["simulation"]["etat_final"]
        self.mvt_phrase.delete(0, "end")
        self.mvt_phrase.insert(0, res["phrase"])
        self.statut(f"chemin BFS : {len(res['chemin_bfs'])} cases, {len(res['actions'])} commande(s) · position {env['position']} · cristal saisi : {'oui' if env['saisis'] else 'non'}", bool(env.get("saisis")))
        self._rafraichir_mouvements()

    def _ui_mvt_reset(self):
        self._mvt_resultat = None
        self._rafraichir_mouvements()
        self.statut("grille réinitialisée", None)

    # CONSTRUCTEUR ----------------------------------------------------------

    def _construire_constructeur(self, cadre):
        tk = self.tk
        self._libelle(cadre, self.TITRES["constructeur"], COULEURS["titre"], True, 13).pack(anchor="w", pady=(2, 4))
        panneau = tk.Frame(cadre, bg=COULEURS["panneau"], highlightthickness=1, highlightbackground=COULEURS["bord"])
        panneau.pack(fill="x", pady=(0, 6))
        inner = tk.Frame(panneau, bg=COULEURS["panneau"])
        inner.pack(fill="x", padx=10, pady=6)
        tk.Label(
            inner,
            text="Fiche locale scellée — ce qui n'est pas rempli vaut « " + CONS.INCONNU + " », jamais inventé. Ce que je sais de lui ne sert qu'à mieux être avec lui (épargner, jamais manipuler).",
            bg=COULEURS["panneau"],
            fg=COULEURS["accent"],
            font=("Courier New", 9, "bold"),
            anchor="w",
            justify="left",
            wraplength=1040,
        ).pack(anchor="w")
        self.con_info = tk.Label(inner, text="", bg=COULEURS["panneau"], fg=COULEURS["doux"], font=("Courier New", 9), anchor="w", justify="left", wraplength=1040)
        self.con_info.pack(anchor="w", pady=(3, 0))

        self._libelle(cadre, "FAITS CONFIRMÉS / CHAMPS DE LA FICHE", COULEURS["accent"], True, 10).pack(anchor="w")
        cols = [("cle", "Champ"), ("question", "Question"), ("valeur", "Valeur"), ("statut", "Statut"), ("source", "Source")]
        cadre_arbre, self.con_tree = self._arbre(cadre, cols, hauteur=6, largeurs={"cle": 110, "question": 220, "valeur": 190, "statut": 95, "source": 210})
        cadre_arbre.pack(fill="x", pady=(2, 4))
        self.con_tree.bind("<<TreeviewSelect>>", self._selection_constructeur)

        edition = tk.Frame(cadre, bg=COULEURS["fond"])
        edition.pack(fill="x", pady=(0, 4))
        tk.Label(edition, text="CHAMP ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.con_cle_var = tk.StringVar(value="")
        self.con_cle_label = tk.Label(edition, textvariable=self.con_cle_var, bg=COULEURS["champ"], fg=COULEURS["accent"], font=("Courier New", 10), width=16, anchor="w", padx=4)
        self.con_cle_label.pack(side="left")
        tk.Label(edition, text=" VALEUR ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.con_valeur = self._champ(edition, largeur=48)
        self.con_valeur.pack(side="left", fill="x", expand=True)
        self._bouton(edition, "corriger la ligne", self._ui_con_corriger).pack(side="left", padx=(6, 0))
        self._bouton(edition, "rafraîchir", self.rafraichir).pack(side="left", padx=(6, 0))

        hypothese = tk.Frame(cadre, bg=COULEURS["fond"])
        hypothese.pack(fill="x", pady=(0, 4))
        tk.Label(hypothese, text="OBSERVATION ", bg=COULEURS["fond"], fg=COULEURS["doux"], font=("Courier New", 9, "bold")).pack(side="left")
        self.con_obs = self._champ(hypothese, largeur=58)
        self.con_obs.pack(side="left", fill="x", expand=True)
        self._bouton(hypothese, "ajouter hypothèse (HYPOTHÈSE)", self._ui_con_hypothese).pack(side="left", padx=(6, 0))
        self._bouton(hypothese, "confirmer l'hypothèse", self._ui_con_confirmer).pack(side="left", padx=(6, 0))

        self._libelle(cadre, "HYPOTHÈSES EN COURS — marquées HYPOTHÈSE jusqu'à confirmation de l'opérateur", COULEURS["accent"], True, 10).pack(anchor="w")
        cols_h = [("id", "Id"), ("champ", "Champ"), ("valeur", "Valeur"), ("observation", "Observation"), ("statut", "Statut")]
        cadre_h, self.con_hyp_tree = self._arbre(cadre, cols_h, hauteur=2, largeurs={"id": 70, "champ": 110, "valeur": 200, "observation": 300, "statut": 90})
        cadre_h.pack(fill="x", pady=(2, 4))

        self._libelle(cadre, "FICHE COMPLÈTE (SCELLÉE, 100 % LOCALE, JAMAIS EXPORTABLE PAR L'API)", COULEURS["accent"], True, 10).pack(anchor="w")
        cadre_detail, self.con_detail = self._zone_defilante(cadre, hauteur=5, largeur=90)
        cadre_detail.pack(fill="both", expand=True, pady=(2, 0))

    def _rafraichir_constructeur(self):
        d = donnees_constructeur()
        self.con_tree.delete(*self.con_tree.get_children())
        for row in d["lignes"]:
            src = row.get("source") or {}
            source = (str(src.get("fichier") or "") + " sha256 " + str(src.get("sha256") or "")[:12] + "…") if src.get("fichier") else "—"
            self.con_tree.insert("", "end", iid=row["cle"], values=(row["cle"], row["question"], row["valeur"], row["statut"], source))
        self.con_hyp_tree.delete(*self.con_hyp_tree.get_children())
        for h in d["hypotheses"]:
            self.con_hyp_tree.insert("", "end", iid=str(h.get("id")), values=(h.get("id"), h.get("champ"), h.get("valeur"), h.get("observation"), h.get("statut")))
        v = d["verification"]
        self.con_info.configure(text=f"Scellement local : {'valide' if v.get('seal_ok') else 'invalide'} · sha256 fiche {v.get('sha256_fiche')} · faits confirmés : {sum(1 for r in d['lignes'] if r['statut'] == 'confirme')}/8 · inconnus : {v.get('n_inconnus')} · hypothèses en cours : {len(d['hypotheses'])} · export API : interdit · local_only : {d['fiche'].get('local_only')}")
        self._remplir_zone(self.con_detail, texte_constructeur())
        if self.con_tree.selection():
            self._selection_constructeur()

    def _selection_constructeur(self, _event=None):
        sel = self.con_tree.selection()
        if not sel:
            return
        cle = str(sel[0])
        d = donnees_constructeur()
        for row in d["lignes"]:
            if row["cle"] == cle:
                self.con_cle_var.set(row["cle"])
                self.con_valeur.delete(0, "end")
                self.con_valeur.insert(0, row["valeur"])
                return

    def _ui_con_corriger(self):
        cle = self.con_cle_var.get().strip()
        if not cle:
            sel = self.con_tree.selection()
            cle = str(sel[0]) if sel else ""
        if not cle:
            self.statut("sélectionne d'abord une ligne de la fiche", False)
            return
        valeur = self.con_valeur.get().strip()
        try:
            CONS.corriger(cle, valeur, source="operateur (application PC)")
        except ValueError as exc:
            self.statut(str(exc), False)
            return
        self.statut(f"ligne « {cle} » corrigée par l'opérateur ; correction propagée dans la mémoire d'identité", True)
        self.rafraichir()

    def _ui_con_hypothese(self):
        sel = self.con_tree.selection()
        cle = self.con_cle_var.get().strip() or (str(sel[0]) if sel else "")
        valeur = self.con_valeur.get().strip()
        observation = self.con_obs.get().strip()
        if not cle or not valeur or not observation:
            self.statut("sélectionne un champ, écris la valeur observée et l'observation", False)
            return
        try:
            res = CONS.ajouter_hypothese(cle, valeur, observation)
        except ValueError as exc:
            self.statut(str(exc), False)
            return
        self.statut(f"hypothèse {res['hypothese']['id']} ajoutée — marquée HYPOTHÈSE, jamais un fait avant confirmation", True)
        self.rafraichir()

    def _ui_con_confirmer(self):
        sel = self.con_hyp_tree.selection()
        if not sel:
            self.statut("sélectionne d'abord une hypothèse en cours", False)
            return
        hyp_id = str(sel[0])
        try:
            CONS.confirmer_hypothese(hyp_id)
        except ValueError as exc:
            self.statut(str(exc), False)
            return
        self.statut(f"hypothèse {hyp_id} confirmée par l'opérateur : fait confirmé, mémoire mise à jour", True)
        self.rafraichir()


def lancer_fenetre(auto: bool = False) -> int:
    try:
        tk = _tk()[0]
        root = tk.Tk()
    except Exception as exc:
        if sys.stdout is not None:
            print(f"ERREUR : Tkinter indisponible ({exc}). Utilise --terminal.")
        return 1
    ApplicationPC(root, auto=auto)
    root.mainloop()
    return 0


# ---------------------------------------------------------------------------
# Terminal
# ---------------------------------------------------------------------------

def commande_terminal(choix: str, plan_slug: str | None = None) -> str:
    choix = (choix or "").lower()
    if choix in ("organes", "1"):
        return texte_organes()
    if choix in ("objectifs", "2"):
        return texte_objectifs(plan_slug=plan_slug)
    if choix in ("fusion", "3"):
        return texte_fusion()
    if choix in ("journal", "4"):
        return texte_journal()
    if choix in ("api", "5"):
        return texte_api()
    if choix in ("parler", "6"):
        return texte_parler()
    if choix in ("mouvements", "mouvement", "7"):
        return texte_mouvements()
    if choix in ("constructeur", "8"):
        return texte_constructeur()
    return "choix inconnu : organes | objectifs | fusion | journal | api | parler | mouvements | constructeur"


def terminal(auto: bool = False) -> int:
    print("NUMENIA S64 — poste de commande (terminal). Tape 1 organes, 2 objectifs, 3 fusion, 4 journal, 5 api, 6 parler, 7 mouvements, 8 constructeur, q quitter.")
    while True:
        try:
            choix = input("numenia> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choix in ("q", "quitter", "exit"):
            return 0
        if choix:
            print(commande_terminal(choix))


def main() -> int:
    ap = argparse.ArgumentParser(description="Application Numenia S64 : fenêtre PC native (Tkinter) ou terminal, huit écrans dont CONSTRUCTEUR.")
    ap.add_argument("--pc", action="store_true", help="ouvrir la fenêtre PC native (aucun navigateur ; API locale optionnelle avec jeton)")
    ap.add_argument("--terminal", action="store_true")
    ap.add_argument("--commande", default=None)
    ap.add_argument("--plan", default=None)
    ap.add_argument("--auto", action="store_true", help="mode --auto explicitement active : les objectifs crees sont valides d'office")
    args = ap.parse_args()
    if args.commande:
        print(commande_terminal(args.commande, args.plan))
        return 0
    if args.terminal:
        return terminal(auto=args.auto)
    if args.pc:
        return lancer_fenetre(auto=args.auto)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
