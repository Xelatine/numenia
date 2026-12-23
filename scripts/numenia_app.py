#!/usr/bin/env python3
"""S61 — application Numenia : terminal + page web locale (style vert phosphore).

Ecrans : ORGANES (fiches, verdicts, boutons disséquer / quarantaine),
OBJECTIFS (créer/voir/éditer ; l'agent propose un plan AVANT application),
FUSION (score cumulé par axe + historique), JOURNAL (loi 9 en continu).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/numenia_app.py --web --port 8782
    .venv/Scripts/python.exe scripts/numenia_app.py --terminal
    .venv/Scripts/python.exe scripts/numenia_app.py --commande organes|objectifs|fusion|journal
"""

from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
from pathlib import Path

from flask import Flask, redirect, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402
import s61_config as CFG  # noqa: E402
import numenia_loop as LOOP  # noqa: E402
import s61_planificateur as PLAN  # noqa: E402

AUTO = {"actif": False}

CSS = """
body{background:#020a04;color:#39ff14;font-family:'Courier New',Courier,monospace;margin:0;padding:0 18px 40px}
header{border-bottom:1px solid #1f7a3a;padding:14px 0 8px;margin-bottom:12px}
h1{font-size:20px;letter-spacing:2px;margin:0 0 8px}
h2{font-size:15px;color:#7dffb0;margin:18px 0 6px;letter-spacing:1px}
nav a{color:#7dffb0;text-decoration:none;margin-right:16px;border:1px solid #1f7a3a;padding:4px 10px}
nav a.on{background:#073318;color:#b6ffd0}
.panel{border:1px solid #1f7a3a;background:#031408;padding:10px 12px;margin:10px 0}
table{border-collapse:collapse;width:100%;font-size:12px}
th,td{border:1px solid #145c2b;padding:4px 6px;text-align:left;vertical-align:top}
th{background:#06230f;color:#7dffb0}
.muted{color:#4f9c66}
.ok{color:#39ff14}.warn{color:#ffd24a}.ko{color:#ff5a5a}
button{background:#062b12;color:#7dffb0;border:1px solid #2fbf5a;padding:5px 10px;cursor:pointer;font-family:inherit;font-size:12px}
button:hover{background:#0a4a20;color:#d8ffe5}
input,textarea,select{background:#010703;color:#7dffb0;border:1px solid #1f7a3a;padding:4px 6px;font-family:inherit;font-size:12px;width:100%;box-sizing:border-box}
label{display:block;color:#4f9c66;font-size:11px;margin-top:6px}
pre{white-space:pre-wrap;word-break:break-word;font-size:12px;color:#9cffbe}
.msg{border:1px solid #2fbf5a;background:#05200f;padding:6px 10px;margin:8px 0}
form.inline{display:inline}
"""


def esc(v) -> str:
    return html.escape(str(v if v is not None else "—"))


def badge(verdict: dict | None) -> str:
    if not verdict:
        return "<span class='muted'>—</span>"
    e = verdict.get("emoji") or ""
    cls = "ok" if e == "🟢" else ("warn" if e == "🟡" else "ko")
    return f"<span class='{cls}'>{esc(e)} {esc(verdict.get('libelle') or '')}</span><br><span class='muted'>{esc(verdict.get('statut') or '')}</span>"


def page(titre: str, actif: str, corps: str, msg: str | None = None) -> str:
    nav = [("/organes", "ORGANES"), ("/objectifs", "OBJECTIFS"), ("/fusion", "FUSION"), ("/journal", "JOURNAL")]
    liens = "".join(f"<a class='{'on' if p == actif else ''}' href='{p}'>{lab}</a>" for p, lab in nav)
    bloc_msg = f"<div class='msg'>{esc(msg)}</div>" if msg else ""
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Numenia S61 — {esc(titre)}</title><style>{CSS}</style></head>
<body><header><h1>NUMENIA // PONT UNIVERSEL S61</h1><nav>{liens}</nav></header>
{bloc_msg}<main><h2>{esc(titre)}</h2>{corps}</main>
<footer class="muted" style="margin-top:24px;font-size:11px">100 % hors ligne · jeton local pour l'API · l'agent propose, l'opérateur dispose{ ' · mode --auto actif' if AUTO['actif'] else '' }</footer>
</body></html>"""


def _fiches() -> list[dict]:
    out = []
    for p in sorted((C.LAB / "organes").glob("*.json")):
        f = C.load_json(p, {}) or {}
        if f:
            f["_fiche_path"] = C.rel(p)
            out.append(f)
    return out


def _inbox_items() -> list[str]:
    C.INBOX.mkdir(parents=True, exist_ok=True)
    return [C.rel(p) for p in sorted(C.INBOX.iterdir()) if not p.name.startswith(".") and p.name.lower() != "readme.md"]


# ---------------------------------------------------------------------------
# Ecrans web
# ---------------------------------------------------------------------------

def html_organes(msg=None) -> str:
    lignes = []
    for f in _fiches():
        v = f.get("verdict_s61")
        conf = CFG.charger_config(f["id"]) if (CFG.BASE_DIR / f"{f['id']}.yaml").exists() else {}
        lic = f.get("licence") or {}
        lignes.append(
            "<tr>"
            f"<td>{esc(f.get('id'))}<br><span class='muted'>{esc(f.get('source_id') or '')}</span></td>"
            f"<td>{esc(f.get('capacite'))}<br><span class='muted'>{esc((f.get('architecture_detectee') or {}).get('architecture'))}</span></td>"
            f"<td>{esc(lic.get('declaree'))}<br><span class='{'ko' if not lic.get('greffe_autorisee') else 'ok'}'>{'greffe autorisée' if lic.get('greffe_autorisee') else 'greffe refusée'}</span></td>"
            f"<td>{badge(v)}</td>"
            f"<td>{esc(conf.get('statut') or '—')}<br><span class='muted'>{esc(f.get('config_fichier') or '')}</span></td>"
            "<td>"
            f"<form class='inline' method='post' action='/organes/dissecter'><input type='hidden' name='fiche' value='{esc(f.get('id'))}'><button type='submit'>disséquer</button></form> "
            f"<form class='inline' method='post' action='/organes/quarantaine'><input type='hidden' name='slug' value='{esc(f.get('id'))}'><button type='submit'>mettre en quarantaine</button></form>"
            "</td></tr>"
        )
    inbox = "".join(f"<li>`{esc(x)}`</li>" for x in _inbox_items())
    corps = f"""
<div class="panel"><b>Inbox opérateur</b> — déposer une IA (dossier, manifeste, poids) : l'agent dissèque, greffe, teste et publie.
<form method="post" action="/organes/deposer" style="margin-top:6px"><label>chemin local dans le projet (dossier, manifeste JSON ou modèle du catalogue)</label>
<input name="chemin" placeholder="models/inbox/mon-ia.json ou data/models/s50/qwen3-4b"><button type="submit">déposer et lancer la boucle</button></form>
<div class="muted" style="margin-top:6px">Éléments présents dans models/inbox : </div><ul>{inbox or '<li class="muted">vide</li>'}</ul></div>
<table><tr><th>Organe</th><th>Capacité / architecture</th><th>Licence</th><th>Verdict S61</th><th>Config</th><th>Actions</th></tr>
{''.join(lignes) or "<tr><td colspan='6' class='muted'>aucune fiche d'organe</td></tr>"}</table>
<div class="muted" style="margin-top:8px">Verdicts publiés : {esc(len((C.load_json(C.LAB / 'verdicts.json', {}) or {}).get('entrees', [])))} ingestion(s). Quarantaine : {esc(len((C.load_json(C.LAB / 'quarantaine.json', {}) or {}).get('entrees', [])))}.</div>
"""
    return page("ORGANES — fiches, verdicts d'égalité, greffe", "/organes", corps, msg)


def html_objectifs(msg=None, plan_slug: str | None = None) -> str:
    plans = []
    for p in sorted((C.LAB / "objectifs").glob("*.json")):
        if p.name == "exemples.json":
            continue
        d = C.load_json(p, {}) or {}
        if d.get("nom"):
            plans.append(d)
    lignes = []
    for pl in plans:
        sel = " ▶" if plan_slug and pl.get("slug") == plan_slug else ""
        statut = pl.get("statut")
        cls = "ok" if statut == "valide" else "warn"
        actions = ""
        if statut != "valide":
            actions = f"<form class='inline' method='post' action='/objectifs/valider'><input type='hidden' name='slug' value='{esc(pl.get('slug'))}'><button type='submit'>valider et appliquer</button></form>"
        lignes.append(
            "<tr>"
            f"<td>{sel}{esc(pl.get('nom'))}<br><span class='muted'>{esc(pl.get('description'))[:160]}</span></td>"
            f"<td>{len(pl.get('organes') or [])} organe(s)<br>{len(pl.get('pipeline') or [])} étape(s)</td>"
            f"<td class='{cls}'>{esc(statut)}{'<br>' + esc(pl.get('config_fichier')) if pl.get('config_fichier') else ''}</td>"
            f"<td><a href='/objectifs?plan={esc(pl.get('slug'))}'>voir le plan</a> {actions}</td></tr>"
        )
    detail = ""
    cible = None
    if plan_slug:
        cible = C.load_json(C.LAB / "objectifs" / f"{plan_slug}.json", {})
    if cible:
        orgs = "".join(f"<tr><td>{esc(o.get('capacite'))}</td><td>{esc(o.get('organe'))}</td><td>{esc(o.get('seuil_gate'))}</td><td>{esc(o.get('statut'))}</td></tr>" for o in cible.get("organes") or [])
        pipe = "".join(f"<tr><td>{esc(e.get('etape'))}</td><td>{esc(e.get('entree'))}</td><td>{esc(e.get('sortie'))}</td><td>{esc(e.get('organe'))}</td></tr>" for e in cible.get("pipeline") or [])
        detail = f"""
<div class="panel"><b>Plan proposé — {esc(cible.get('nom'))}</b> <span class="muted">(statut {esc(cible.get('statut'))})</span>
<p>{esc(cible.get('description'))}</p>
<table><tr><th>Capacité</th><th>Organe</th><th>Seuil gate</th><th>Statut</th></tr>{orgs}</table>
<h2>Pipeline</h2><table><tr><th>Étape</th><th>Entrée</th><th>Sortie</th><th>Organe</th></tr>{pipe}</table>
<h2>Config exécutable proposée</h2><pre>{esc(json.dumps(cible.get('config_executable'), ensure_ascii=False, indent=1))}</pre>
<div class="muted">Coût estimé : {esc(cible.get('cout_estime'))}</div>
{'' if cible.get('statut') == 'valide' else f"<form method='post' action='/objectifs/valider'><input type='hidden' name='slug' value='{esc(cible.get('slug'))}'><button type='submit'>valider et appliquer</button></form>"}
</div>"""
    entrees = {}
    try:
        import yaml

        entrees = yaml.safe_load(PLAN.ENTREES_FILE.read_text(encoding="utf-8")) if PLAN.ENTREES_FILE.exists() else {}
        sorties = yaml.safe_load(PLAN.SORTIES_FILE.read_text(encoding="utf-8")) if PLAN.SORTIES_FILE.exists() else {}
    except Exception:
        sorties = {}
    ent_lignes = "".join(f"<li>{esc(e.get('nom'))} — {esc(e.get('source'))} ({esc(e.get('format'))})</li>" for e in (entrees or {}).get("entrees", []))
    sor_lignes = "".join(f"<li>{esc(s.get('nom'))} — {esc(s.get('cible'))} ({esc(s.get('format'))})</li>" for s in (sorties or {}).get("sorties", []))
    corps = f"""
<div class="panel"><b>Créer / éditer un objectif</b> — l'agent traduit l'objectif en config exécutable et montre le plan AVANT de l'appliquer.
<form method="post" action="/objectifs">
<label>nom</label><input name="nom" required>
<label>description</label><textarea name="description" rows="2" required></textarea>
<label>entrées (une par ligne : nom|source|format ; formats : fichier, dossier surveille, micro, camera, texte)</label><textarea name="entrees" rows="2" placeholder="inbox|models/inbox|dossier surveille"></textarea>
<label>sorties (une par ligne : nom|cible|format ; formats : texte_ecran, voix, fichier, numenia.act)</label><textarea name="sorties" rows="2" placeholder="voix|haut-parleur local|voix"></textarea>
<label>contraintes (JSON, ex. {{"hors_ligne": true}})</label><input name="contraintes" value='{{"hors_ligne": true}}'>
<button type="submit">proposer le plan</button></form></div>
<table><tr><th>Objectif</th><th>Taille</th><th>Statut / config</th><th>Actions</th></tr>{''.join(lignes) or "<tr><td colspan='4' class='muted'>aucun objectif</td></tr>"}</table>
{detail}
<h2>Entrées déclarées</h2><ul>{ent_lignes or '<li class="muted">aucune</li>'}</ul>
<form method="post" action="/entrees" class="panel"><label>nom</label><input name="nom"><label>source</label><input name="source"><label>format</label><input name="format" placeholder="fichier, dossier surveille, micro, camera, texte"><button type="submit">déclarer une entrée</button></form>
<h2>Sorties déclarées</h2><ul>{sor_lignes or '<li class="muted">aucune</li>'}</ul>
<form method="post" action="/sorties" class="panel"><label>nom</label><input name="nom"><label>cible</label><input name="cible"><label>format</label><input name="format" placeholder="texte_ecran, voix, fichier, numenia.act"><button type="submit">déclarer une sortie</button></form>
"""
    return page("OBJECTIFS — l'agent propose, l'opérateur valide", "/objectifs", corps, msg)


def html_fusion(msg=None) -> str:
    res = C.load_json(C.LAB / "fusion" / "resultat.json", {}) or {}
    hist = (C.load_json(C.LAB / "fusion" / "historique.json", {}) or {}).get("points", [])
    axes = res.get("axes") or {}
    poids = res.get("poids_axes") or {}
    lignes = []
    for a in ("texte", "2d", "3d", "environnement", "reflexion", "fusion"):
        v = axes.get(a) or {}
        sc = v.get("score")
        cls = "ok" if sc is not None and sc >= 0.95 else ("warn" if sc is not None and sc >= 0.85 else "ko")
        extra = ""
        if a == "2d":
            extra = ", ".join(f"{k} {sub.get('score')}" for k, sub in (v.get("sous_axes") or {}).items())
        elif a == "3d":
            extra = ", ".join(f"{k} {val}" for k, val in (v.get("composantes") or {}).items())
        elif a == "environnement":
            extra = f"réussite {v.get('reussis')}/{v.get('n')}, actions moy {v.get('actions_moyennes')}, collisions {v.get('collisions_totales')}"
        elif a == "reflexion":
            extra = f"latence médiane {v.get('latence_mediane_ms')} ms, budget {v.get('budget_ms')} ms, qualité {v.get('qualite')}"
        elif a == "fusion":
            extra = " ; ".join(f"{d.get('id')}: texte={d.get('correct_texte')} voix={d.get('voix_ok')}" for d in (v.get("details") or []))
        elif a == "texte":
            extra = f"{v.get('reussis')}/{v.get('n')} justes, mode {v.get('mode')}"
        lignes.append(f"<tr><td>{esc(a)}</td><td>{esc(poids.get(a))}</td><td class='{cls}'>{esc(sc)}</td><td>{esc(extra)}</td></tr>")
    hlines = "".join(
        f"<tr><td>{esc(p.get('date'))}</td><td>{esc(p.get('evenement'))}</td><td>{esc(p.get('organe'))}</td><td>{esc(p.get('mode_texte'))}</td><td>{esc(p.get('score_global'))}</td><td>{esc(p.get('delta'))}</td></tr>"
        for p in hist
    )
    corps = f"""
<div class="panel"><b>Score de fusion global : <span class="{'ok' if (res.get('score_global') or 0) >= 0.95 else 'warn'}" style="font-size:22px">{esc(res.get('score_global'))}</span></b>
<span class="muted"> moyenne pondérée des six axes · mode texte {esc(res.get('mode_texte'))} · organe {esc(res.get('organe_texte'))}</span>
<div class="muted">Banque scellée v3 : {esc((res.get('scellement') or {}).get('sha256_fichier_banque'))} · scellée le {esc((res.get('scellement') or {}).get('scelle_le'))}</div></div>
<table><tr><th>Axe</th><th>Poids</th><th>Score</th><th>Détail</th></tr>{''.join(lignes)}</table>
<h2>Historique (le score doit monter à chaque ingestion)</h2>
<table><tr><th>Date</th><th>Événement</th><th>Organe</th><th>Mode texte</th><th>Score global</th><th>Delta</th></tr>{hlines or "<tr><td colspan='6' class='muted'>aucun point</td></tr>"}</table>
"""
    return page("FUSION — vérité du corps entier", "/fusion", corps, msg)


def html_journal(msg=None) -> str:
    lignes = C.lire_journal()
    rows = "".join(
        f"<tr><td>{esc(l.get('date'))}</td><td>{esc(l.get('etiquette'))}</td><td>{esc(l.get('evenement'))}</td><td>{esc((l.get('loi9') or {}).get('label'))}</td><td class='{'ok' if l.get('etiquete') else 'ko'}'>{'étiqueté' if l.get('etiquete') else 'non étiqueté'}</td></tr>"
        for l in reversed(lignes[-300:])
    )
    corps = f"""<div class="panel"><b>{len(lignes)} événements</b> · tous étiquetés : <span class="{'ok' if lignes and all(l.get('etiquete') for l in lignes) else 'ko'}">{lignes and all(l.get('etiquete') for l in lignes)}</span> · journal `data/lab/s61/journal.jsonl`</div>
<table><tr><th>Date</th><th>Étiquette</th><th>Événement</th><th>Loi 9</th><th>Statut</th></tr>{rows}</table>"""
    return page("JOURNAL — la vie de Numenia en continu (loi 9)", "/journal", corps, msg)


# ---------------------------------------------------------------------------
# Actions web
# ---------------------------------------------------------------------------

def creer_app_web(auto: bool = False) -> Flask:
    AUTO["actif"] = bool(auto)
    app = Flask(__name__, static_folder=None)

    @app.get("/")
    def _racine():
        return redirect("/organes")

    @app.get("/organes")
    def _organes():
        return html_organes(request.args.get("msg"))

    @app.post("/organes/dissecter")
    def _dissecter():
        ident = request.form.get("fiche", "").strip()
        fiche = C.load_json(C.LAB / "organes" / f"{ident}.json", {})
        if not fiche:
            return redirect("/organes?msg=fiche+inconnue")
        chemin = fiche.get("entree")
        source_id = fiche.get("source_id")
        cmd = [sys.executable, str(ROOT / "scripts" / "s61_dissect.py"), "--chemin", str(chemin)]
        if source_id:
            cmd += ["--id", str(source_id)]
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200)
        C.journaliser(f"S61-dissection-ui-{ident}", "dissection relancee depuis l'application", [C.LAB / "organes" / f"{ident}.json"], {"code": p.returncode})
        return redirect("/organes?msg=dissection+terminee" if p.returncode == 0 else "/organes?msg=dissection+en+echec")

    @app.post("/organes/deposer")
    def _deposer():
        chemin = request.form.get("chemin", "").strip()
        if not chemin:
            return redirect("/organes?msg=chemin+requis")
        p = Path(chemin)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            return redirect("/organes?msg=chemin+invalide")
        try:
            p.resolve().relative_to(ROOT.resolve())
        except (ValueError, OSError):
            return redirect("/organes?msg=chemin+invalide")
        C.INBOX.mkdir(parents=True, exist_ok=True)
        if p.is_file() and p.suffix.lower() == ".json":
            import shutil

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
                C.write_json(dest, {"slug": dossier.name, "dossier": C.rel(dossier), "note": "depot via application S61"})
        proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "numenia_loop.py"), "--once", "--auto", "--sans-commit"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)
        return redirect("/organes?msg=boucle+executee" if proc.returncode == 0 else "/organes?msg=boucle+en+echec")

    @app.post("/organes/quarantaine")
    def _quarantaine():
        slug = request.form.get("slug", "").strip()
        fiche = C.load_json(C.LAB / "organes" / f"{slug}.json", {})
        if fiche:
            LOOP.mettre_en_quarantaine(fiche, "mise en quarantaine manuelle par l'operateur", (fiche.get("egalite_s60") or {}).get("verdict") or "🟡")
            LOOP.desactiver(slug)
        return redirect("/organes?msg=organe+mis+en+quarantaine")

    @app.get("/objectifs")
    def _objectifs():
        return html_objectifs(request.args.get("msg"), request.args.get("plan"))

    @app.post("/objectifs")
    def _creer_objectif():
        nom = request.form.get("nom", "").strip()
        description = request.form.get("description", "").strip()

        def parser_lignes(txt: str, cle_source: str, cle_cible: str):
            out = []
            for ligne in (txt or "").splitlines():
                if not ligne.strip():
                    continue
                parts = [x.strip() for x in ligne.split("|")]
                if len(parts) < 3:
                    continue
                out.append({"nom": parts[0], cle_source if cle_source else "source": parts[1], cle_cible: parts[2]})
            return out

        entrees = parser_lignes(request.form.get("entrees", ""), "source", "format")
        sorties = parser_lignes(request.form.get("sorties", ""), "cible", "format")
        try:
            contraintes = json.loads(request.form.get("contraintes") or "{}")
        except Exception:
            contraintes = {"hors_ligne": True}
        if not nom or not description:
            return redirect("/objectifs?msg=nom+et+description+obligatoires")
        try:
            plan = PLAN.proposer({"nom": nom, "description": description, "entrées": entrees, "sorties": sorties, "contraintes": contraintes}, valider=AUTO["actif"])
            plan = PLAN.enregistrer(plan)
            C.journaliser("S61-objectif-" + plan["slug"], f"objectif {'valide (--auto)' if AUTO['actif'] else 'propose depuis l application'} : {nom}", [C.LAB / "objectifs" / f"{plan['slug']}.json"], {"statut": plan["statut"]})
        except ValueError as exc:
            return redirect("/objectifs?msg=" + html.escape(str(exc)))
        return redirect(f"/objectifs?plan={plan['slug']}&msg=plan+propose+:+validation+requise" + ("+puis+applique+par+--auto" if AUTO["actif"] else ""))

    @app.post("/objectifs/valider")
    def _valider_objectif():
        slug = request.form.get("slug", "").strip()
        plan = C.load_json(C.LAB / "objectifs" / f"{slug}.json", {})
        if not plan:
            return redirect("/objectifs?msg=objectif+inconnu")
        plan["valide_par_operateur"] = True
        plan["statut"] = "valide"
        plan = PLAN.enregistrer(plan)
        C.journaliser("S61-objectif-valide-" + slug, "objectif valide et config executable ecrite par l'operateur", [C.LAB / "objectifs" / f"{slug}.json"], {"statut": "valide"})
        return redirect(f"/objectifs?plan={slug}&msg=objectif+valide+:+config+executable+ecrite")

    @app.post("/entrees")
    def _entree():
        try:
            PLAN.declarer_entree(request.form.get("nom"), request.form.get("source"), request.form.get("format"))
            return redirect("/objectifs?msg=entree+declaree")
        except ValueError as exc:
            return redirect("/objectifs?msg=" + html.escape(str(exc)))

    @app.post("/sorties")
    def _sortie():
        try:
            PLAN.declarer_sortie(request.form.get("nom"), request.form.get("cible"), request.form.get("format"))
            return redirect("/objectifs?msg=sortie+declaree")
        except ValueError as exc:
            return redirect("/objectifs?msg=" + html.escape(str(exc)))

    @app.get("/fusion")
    def _fusion():
        return html_fusion(request.args.get("msg"))

    @app.get("/journal")
    def _journal():
        return html_journal(request.args.get("msg"))

    return app


# ---------------------------------------------------------------------------
# Terminal
# ---------------------------------------------------------------------------

def _texte_sans_html(page_html: str) -> str:
    import re

    t = re.sub(r"<style>.*?</style>", "", page_html, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


def commande_terminal(choix: str, plan_slug: str | None = None) -> str:
    choix = (choix or "").lower()
    if choix in ("organes", "1"):
        return _texte_sans_html(html_organes())
    if choix in ("objectifs", "2"):
        return _texte_sans_html(html_objectifs(plan_slug=plan_slug))
    if choix in ("fusion", "3"):
        return _texte_sans_html(html_fusion())
    if choix in ("journal", "4"):
        return _texte_sans_html(html_journal())
    return "choix inconnu : organes | objectifs | fusion | journal"


def terminal(auto: bool = False) -> int:
    AUTO["actif"] = bool(auto)
    print("NUMENIA S61 — poste de commande (terminal). Tape 1 organes, 2 objectifs, 3 fusion, 4 journal, q quitter.")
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", action="store_true")
    ap.add_argument("--port", type=int, default=8782)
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
    if args.web:
        app = creer_app_web(auto=args.auto)
        print(f"Application Numenia S61 sur http://127.0.0.1:{args.port} (vert phosphore, 4 ecrans)")
        app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False, threaded=True)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
