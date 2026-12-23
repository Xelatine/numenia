#!/usr/bin/env python3
"""S60 — page /egalite : tableau de vérité Numenia vs enseignants (même style que /status)."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "data" / "lab" / "s60"


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def esc(value) -> str:
    return html.escape(str(value if value is not None else "—"))


def badge(verdict: str) -> str:
    cls = "ok" if verdict == "🟢" else ("warn" if verdict == "🟡" else "ko")
    return f'<span class="badge {cls}">{esc(verdict)}</span>'


def score_txt(score, sens=None, prefix="") -> str:
    if score is None:
        return "n/d"
    try:
        txt = f"{float(score):.3f}"
    except Exception:
        txt = str(score)
    return f"{prefix}{txt}"


def render_status() -> str:
    egal = load_json(LAB / "egalite.json", {}) or {}
    ver = load_json(LAB / "verifications.json", {}) or {}
    loi = load_json(LAB / "loi9.json", {}) or {}
    seal = load_json(LAB / "scellement.json", {}) or {}
    lignes = egal.get("lignes", []) or []
    details = egal.get("details_par_organe", []) or []
    fiches = egal.get("fiches_chantier", []) or []
    n_comp = egal.get("n_competences", len(lignes))
    n_egales = egal.get("n_egales", 0)
    n_retard = egal.get("n_retard", 0)

    truth_rows = []
    for l in lignes:
        ens = l.get("enseignant", {}) or {}
        o = l.get("organe", {}) or {}
        ch = l.get("chaine", {}) or {}
        sens = l.get("sens")
        if ens.get("score") is None:
            ens_txt = f"n/d ({ens.get('statut') or '—'})"
        else:
            ens_txt = score_txt(ens.get("score"), sens, "WER " if l.get("cle") == "audio" else "")
        if o.get("score") is None:
            org_txt = "n/d"
        elif l.get("cle") == "audio":
            org_txt = f"WER {score_txt(o.get('score'))} ({o.get('id')})"
        elif l.get("cle") == "embedding":
            org_txt = f"recall@1 {score_txt(o.get('score'))} ({o.get('id')})"
        else:
            org_txt = f"{score_txt(o.get('score'))} ({o.get('id')})"
        ratio = l.get("ratio_pct")
        ratio_txt = f"{ratio} %" if ratio is not None else "n/d"
        if ch.get("score") is None:
            ch_txt = f"n/d ({ch.get('statut') or 'non mesurable'})"
        elif l.get("cle") == "audio":
            ch_txt = f"WER {score_txt(ch.get('score'))}"
        else:
            ch_txt = score_txt(ch.get("score"))
        truth_rows.append(
            "<tr>"
            f"<td><b>{esc(l.get('domaine'))}</b><br><span class=\"muted\">{esc(l.get('metrique'))}</span></td>"
            f"<td>{esc(ens_txt)}</td><td>{esc(org_txt)}</td><td><b>{esc(ratio_txt)}</b></td>"
            f"<td>{esc(ch_txt)}</td><td>{badge(l.get('verdict', '🔴'))}</td>"
            f"<td>{esc(l.get('cause') or '—')}</td>"
            "</tr>"
        )
    detail_rows = []
    for d in details:
        ratio = d.get("ratio_pct")
        detail_rows.append(
            "<tr>"
            f"<td>{esc(d.get('organe'))}</td><td>{esc(d.get('competence'))}</td>"
            f"<td>{esc(score_txt(d.get('score_enseignant')))}</td><td>{esc(score_txt(d.get('score')))}</td>"
            f"<td>{esc(str(ratio) + ' %' if ratio is not None else 'n/d')}</td>"
            f"<td>{badge(d.get('verdict', '🔴'))}</td>"
            f"<td>{esc(d.get('latence_moyenne_s'))} s · {esc(d.get('pic_memoire_mo'))} Mo</td>"
            f"<td>{esc(d.get('precision') or '—')}</td>"
            "</tr>"
        )
    chaine_rows = []
    for l in lignes:
        cle = l.get("cle")
        ch = l.get("chaine", {}) or {}
        ens = l.get("enseignant", {}) or {}
        o = l.get("organe", {}) or {}
        if cle == "vision_langage":
            chaine_rows.append("<tr><td>Vision-langage</td><td>n/d</td><td>n/d</td><td>n/d (non greffée)</td><td>—</td></tr>")
            continue
        task = (load_json(LAB / "resultats.json", {}) or {}).get("taches", {})
        tkey = "embedding_texte" if cle == "embedding" else cle
        t = task.get(tkey, {}) or {}
        od = (t.get("organes", {}) or {}).get(o.get("id"), {}) or {}
        prefix = "WER " if cle == "audio" else ("recall@1 " if cle == "embedding" else "")

        def cell(score, lat, mem):
            if score is None:
                return "n/d"
            return f"{prefix}{score_txt(score)} · {esc(lat if lat is not None else '—')} s · {esc(mem if mem is not None else '—')} Mo"

        gate_txt = ch.get("verdict_gate") or "—"
        if cle == "texte":
            g = ch.get("gate") or {}
            gate_txt += f" (appels {g.get('n_appels', '—')}/8 ; {g.get('organes_choisis')})"
        chaine_rows.append(
            "<tr>"
            f"<td><b>{esc(l.get('domaine'))}</b></td>"
            f"<td>{cell(ens.get('score'), ens.get('latence_moyenne_s'), ens.get('pic_memoire_mo'))}</td>"
            f"<td>{cell(o.get('score'), od.get('latence_moyenne_s'), od.get('pic_memoire_mo'))}</td>"
            f"<td>{cell(ch.get('score'), ch.get('latence_moyenne_s'), ch.get('pic_memoire_mo'))}</td>"
            f"<td>{esc(gate_txt)}</td>"
            "</tr>"
        )
    fiche_rows = []
    for f in fiches:
        fiche_rows.append(
            "<tr>"
            f"<td>{esc(f.get('cible'))}</td><td>{badge(f.get('verdict', '🔴'))}</td>"
            f"<td>{esc(str(f.get('ratio_pct')) + ' %' if f.get('ratio_pct') is not None else 'n/d')}</td>"
            f"<td>{esc(f.get('cause_suspectee'))}</td><td>{esc(f.get('action_proposee'))}</td>"
            f"<td>{esc(f.get('cout_estime'))}</td><td>{esc(f.get('pistes') or '—')}</td>"
            "</tr>"
        )
    ok_all = bool(ver.get("ok"))
    gate_ok = ver.get("gate_ok", True)
    n_mesures = sum(1 for d in details if d.get("score") is not None)
    n_sous = sum(1 for d in details if d.get("verdict") != "🟢" and d.get("score") is not None and d.get("score_enseignant") is not None)
    errata_txt = " — ".join(egal.get("errata") or [])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    phrase = egal.get("phrase_finale") or "le tableau de vérité est publié."
    doc = f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="30">
<title>Numenia — S60 /egalite</title>
<style>
body {{ font-family: system-ui, Segoe UI, Arial, sans-serif; background:#f4f6f8; color:#1d2733; margin:0; padding:24px; }}
h1 {{ margin:0 0 4px 0; font-size:24px; }}
h2 {{ margin:28px 0 8px 0; font-size:18px; }}
.sub {{ color:#5b6b7c; font-size:13px; margin-bottom:18px; }}
table {{ border-collapse:collapse; width:100%; background:#fff; border-radius:8px; overflow:hidden; box-shadow:0 1px 3px rgba(0,0,0,.08); }}
th, td {{ padding:8px 10px; border-bottom:1px solid #e6ebf0; text-align:left; vertical-align:top; font-size:13px; }}
th {{ background:#eef2f6; font-weight:600; }}
.badge {{ display:inline-block; padding:2px 7px; border-radius:10px; font-weight:600; }}
.badge.ok {{ background:#dff3e4; color:#146c2e; }}
.badge.warn {{ background:#fff3cd; color:#7a5b00; }}
.badge.ko {{ background:#fde2e1; color:#a1251b; }}
.cards {{ display:flex; gap:12px; flex-wrap:wrap; margin:12px 0 4px 0; }}
.card {{ background:#fff; border-radius:8px; padding:12px 16px; box-shadow:0 1px 3px rgba(0,0,0,.08); min-width:150px; }}
.card .v {{ font-size:22px; font-weight:700; }}
.card .l {{ color:#5b6b7c; font-size:12px; }}
.muted {{ color:#5b6b7c; font-size:12px; }}
.footer {{ color:#5b6b7c; font-size:12px; margin-top:22px; }}
.phrase {{ background:#101820; color:#e8f0f7; border-radius:8px; padding:14px 16px; font-size:15px; margin:18px 0; }}
</style>
</head>
<body>
<h1>Numenia — S60 « Aussi bien que son maître »</h1>
<div class="sub">Page /egalite servie par le serveur 127.0.0.1:8768 · rafraîchie toutes les 30 s · {esc(now)} · scellé le {esc(seal.get('scelle_le'))} · sceau {esc(str(seal.get('empreinte_globale', ''))[:16])}…</div>

<div class="phrase">{esc(phrase)}</div>

<div class="cards">
  <div class="card"><div class="v">{n_egales}/{n_comp}</div><div class="l">compétences égales (🟢 ≥ 95 %)</div></div>
  <div class="card"><div class="v">{n_retard}</div><div class="l">en retard documenté (🟡/🔴)</div></div>
  <div class="card"><div class="v">{n_mesures}</div><div class="l">organes mesurés</div></div>
  <div class="card"><div class="v">{n_sous}</div><div class="l">organes sous 95 %</div></div>
  <div class="card"><div class="v">{len(fiches)}</div><div class="l">fiches chantier</div></div>
  <div class="card"><div class="v">{'🟢' if gate_ok else '🔴'}</div><div class="l">chaîne complète / gate</div></div>
</div>

<h2>Tableau de vérité — une ligne par compétence</h2>
<table>
<tr><th>Domaine</th><th>Enseignant (score)</th><th>Organe seul (score)</th><th>Ratio %</th><th>Numenia complète (score)</th><th>Verdict</th><th>Cause si &lt; 95 %</th></tr>
{''.join(truth_rows)}
</table>
<div class="muted" style="margin-top:8px">Égalité = organe ≥ 95 % de la métrique de l'enseignant ; pour une erreur : organe ≤ enseignant / 0,95, ratio = enseignant / organe × 100. « Organe seul » retient le meilleur organe mesuré ; le détail ci-dessous donne tous les ratios. « 🔴 n/d » = non mesurable (aucun enseignant déclaré), pas un échec mesuré. Enseignant de référence = rôle ENSEIGNANT apparié par domaine avant mesure (aucun lien de distillation archivé) ; jeu texte saturé (enseignant 8/8, 6 organes 8/8 après erratum).</div>
{f'<div class="muted" style="margin-top:6px"><b>Errata publiés (jeux scellés inchangés) :</b> {esc(errata_txt)}</div>' if errata_txt else ''}

<h2>Détail par organe</h2>
<table>
<tr><th>Organe</th><th>Compétence</th><th>Enseignant (score)</th><th>Organe (score)</th><th>Ratio %</th><th>Verdict</th><th>Latence · mémoire</th><th>Précisions</th></tr>
{''.join(detail_rows)}
</table>

<h2>La chaîne complète — enseignant · organe seul · Numenia complète</h2>
<table>
<tr><th>Compétence</th><th>Enseignant (score · latence · mémoire)</th><th>Organe seul (score · latence · mémoire)</th><th>Numenia complète (score · latence · mémoire)</th><th>Gate</th></tr>
{''.join(chaine_rows)}
</table>

<h2>Les échecs sont des chantiers</h2>
{f'<table><tr><th>Cible</th><th>Verdict</th><th>Ratio %</th><th>Cause suspectée</th><th>Action proposée</th><th>Coût estimé</th><th>Trois pistes</th></tr>{"".join(fiche_rows)}</table>' if fiches else '<div class="muted">Aucune fiche chantier : tous les indicateurs mesurables sont au vert.</div>'}

<h2>Vérifications</h2>
<table>
<tr><th>Contrôle</th><th>État</th><th>Détail</th></tr>
<tr><td>Vérifications finales S60</td><td>{badge('🟢' if ok_all else '🔴')}</td><td>{esc(ver.get('resume', '—'))}</td></tr>
<tr><td>Loi 9 (journal S60 étiqueté)</td><td>{badge('🟢' if loi.get('ok') else '🔴')}</td><td>{esc(loi.get('taux_etiquetage', '—'))} · {esc(loi.get('n_evenements', '—'))} événements</td></tr>
<tr><td>Poids (hash sha256 vs manifestes)</td><td>{badge('🟢' if (load_json(LAB / 'verification_poids.json', {}) or {}).get('tous_ok') else '🔴')}</td><td>enseignants et organes mesurés</td></tr>
</table>

<div class="footer">Sources : data/lab/s60/egalite.md · rapport.md · resultats.json · chaine.json · scellement.json · preuves/*.json<br>Pages sœurs : <a href="/">accueil</a> · <a href="/status">/status S56</a> · <a href="/brainmap">/brainmap</a></div>
</body>
</html>"""
    return doc


if __name__ == "__main__":
    print(render_status())
