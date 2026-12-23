#!/usr/bin/env python3
"""S62 — application Numenia : fenêtre PC native (Tkinter, vert phosphore) + terminal.

S62 : lit et ecrit l'etat S62 (data/lab/s62, configs/s62) — journal, organes,
fusion et objectifs S62 ; autonome de la session precedente.

Aucun serveur web, aucun navigateur, aucun port : l'application est une
fenêtre PC locale. Quatre écrans : ORGANES (fiches, verdicts, actions),
OBJECTIFS (créer/voir/éditer ; l'agent propose un plan AVANT application),
FUSION (score cumulé par axe + historique), JOURNAL (loi 9 en continu).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia_app.py --pc
    .venv/Scripts/python.exe scripts/numenia_app.py --terminal
    .venv/Scripts/python.exe scripts/numenia_app.py --commande organes|objectifs|fusion|journal
"""

from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_planificateur as PLAN  # noqa: E402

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
# Fenetre PC native (Tkinter)
# ---------------------------------------------------------------------------

def _tk():
    import tkinter as tk
    from tkinter import messagebox, ttk

    return tk, ttk, messagebox


class ApplicationPC:
    """Fenêtre PC native Numenia (Tkinter), vert phosphore, quatre écrans."""

    ORDRE = ("organes", "objectifs", "fusion", "journal")
    TITRES = {
        "organes": "ORGANES — fiches, verdicts d'égalité, greffe",
        "objectifs": "OBJECTIFS — l'agent propose, l'opérateur valide",
        "fusion": "FUSION — vérité du corps entier",
        "journal": "JOURNAL — la vie de Numenia en continu (loi 9)",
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
        root.title("Numenia S62 — La méticule (application PC)")
        root.configure(bg=COULEURS["fond"])
        root.geometry("1180x780")
        root.minsize(960, 640)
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
        tk.Label(entete, text="NUMENIA // LA MÉTICULE S62", bg=COULEURS["fond"], fg=COULEURS["texte"], font=("Courier New", 18, "bold")).pack(anchor="w")
        tk.Label(
            entete,
            text="Application PC locale — fenêtre native, aucun navigateur, aucun serveur, aucun port",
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
        texte_pied = "100 % hors ligne · jeton local pour l'API · l'agent propose, l'opérateur dispose" + (" · mode --auto actif" if self.auto else "")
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
            arbre.column(cle, anchor="w", width=(largeurs or {}).get(cle, 120), stretch=True)
        sb = ttk.Scrollbar(cadre, orient="vertical", command=arbre.yview, style="Numenia.Vertical.TScrollbar")
        arbre.configure(yscrollcommand=sb.set)
        arbre.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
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

    def fermer(self):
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
    return "choix inconnu : organes | objectifs | fusion | journal"


def terminal(auto: bool = False) -> int:
    print("NUMENIA S62 — poste de commande (terminal). Tape 1 organes, 2 objectifs, 3 fusion, 4 journal, q quitter.")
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
    ap = argparse.ArgumentParser(description="Application Numenia S62 : fenêtre PC native (Tkinter) ou terminal.")
    ap.add_argument("--pc", action="store_true", help="ouvrir la fenêtre PC native (aucun serveur, aucun navigateur)")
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
