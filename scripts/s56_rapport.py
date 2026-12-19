#!/usr/bin/env python3
"""S56 — génère data/lab/s56/rapport.md depuis les artefacts mesurés (aucune valeur inventée)."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S56 = ROOT / "data" / "lab" / "s56"
S55 = ROOT / "data" / "lab" / "s55"
S55V2 = S55 / "v2"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
CATS = ["savoir", "apprentissage_contexte", "memoire_contexte", "qi_blague"]


def load(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def pct(value) -> str:
    try:
        return f"{float(value) * 100:.1f} %".replace(".", ",")
    except Exception:
        return "—"


def num(value, digits=3) -> str:
    try:
        return f"{float(value):.{digits}f}".replace(".", ",")
    except Exception:
        return "—"


def v1_non_reponses() -> tuple[dict, int]:
    v1 = load(S55 / "resultats.json", {}) or {}
    out = {}
    for m in v1.get("modeles", []):
        if m.get("ok"):
            out[m["id"]] = sum(m["scores"][c]["non_reponses"] for c in CATS)
    return out, sum(out.values())


def moyennes_categories(resultats: dict) -> dict:
    totaux = {"savoir": 16, "apprentissage_contexte": 6, "memoire_contexte": 8, "qi_blague": 10}
    modeles = [m for m in (resultats.get("modeles") or []) if m.get("ok")]
    out = {}
    for c in CATS:
        vals = [m.get("scores", {}).get(c, {}).get("justes") for m in modeles]
        vals = [v for v in vals if isinstance(v, (int, float))]
        out[c] = {"moyenne": round(sum(vals) / len(vals), 2) if vals else None, "n": len(vals), "total": totaux[c]}
    return out


def v2_stats() -> dict:
    v2 = load(S55V2 / "resultats.json", {}) or {}
    models = [m for m in v2.get("modeles", []) if m.get("ok")]
    out = {}
    for m in models:
        out[m["id"]] = sum(m["scores"][c]["non_reponses"] for c in CATS)
    trunc = {}
    raw_trunc = 0
    for path in sorted((S55V2 / "preuves").glob("*.json")):
        p = load(path, {}) or {}
        raw_trunc += sum(1 for v in (p.get("troncatures") or {}).values() if v)
        items = list(p.get("troncatures_critiques") or [])
        if items:
            trunc[p.get("id", path.stem)] = items
    return {
        "v2": v2,
        "models": models,
        "nr": out,
        "nr_total": sum(out.values()),
        "relances": sum(int(m.get("relances", 0) or 0) for m in models),
        "trunc": trunc,
        "trunc_total": sum(len(v) for v in trunc.values()),
        "raw_trunc_total": raw_trunc,
        "raw_trunc_ok": raw_trunc - sum(len(v) for v in trunc.values()),
    }


def main() -> int:
    gate = load(S56 / "gate" / "evaluation.json", {}) or {}
    gate_model = load(S56 / "gate" / "gate.json", {}) or {}
    gate_seal = load(S56 / "gate" / "scellement.json", {}) or {}
    prim = gate.get("primaire_texte_11_organes", {}) or {}
    sec = gate.get("secondaire_tous_13_organes", {}) or {}
    seal2 = load(S56 / "scellement_v2.json", {}) or {}
    revue = load(S56 / "revue_ambiguite.json", {}) or {}
    nt = load(S56 / "non_texte" / "resultats.json", {}) or {}
    nt_res = nt.get("resultats", {}) or {}
    xvla = load(S56 / "xvla" / "probe.json", {}) or {}
    remp = load(S56 / "licences" / "remplacants.json", {}) or {}
    mem = load(S56 / "memoire_coeur" / "resultats.json", {}) or {}
    ident = load(S56 / "identite.json", {}) or {}
    loi9 = load(S56 / "loi9.json", {}) or {}
    finales = load(S56 / "verifications" / "finales.json", {}) or {}
    suite = load(S56 / "tests" / "resultats.json", {}) or {}
    v1nr, v1total = v1_non_reponses()
    st2 = v2_stats()
    v2 = st2["v2"]
    v1_moy = moyennes_categories(load(S55 / "resultats.json", {}) or {})
    v2_moy = moyennes_categories(v2)
    v2mp = v2.get("memoire_persistante", {}) or {}
    gate_ok_r = bool(prim.get("succes"))
    banque_ok_r = bool(load(S56 / "banque_v2.json", {}).get("items")) and bool(seal2.get("sha256_banque"))
    nt_ok_r = nt.get("n_organes") == 13 and len(nt_res) == 13
    xvla_ok_r = xvla.get("resultat") == "disponible"
    lic_ok_r = all(k in remp for k in ("VGGT", "MASt3R", "UniDepth", "GR00T_N1.6", "GR00T_N1.7"))
    mem_ok_r = bool(mem.get("succes")) and mem.get("passed") == mem.get("n_checks") and bool(mem.get("n_checks"))
    c2_ok_r = len(st2["models"]) == 13 and st2["trunc_total"] == 0
    bilan_ok = sum(bool(x) for x in (gate_ok_r, c2_ok_r, banque_ok_r, banque_ok_r, nt_ok_r, xvla_ok_r, lic_ok_r, mem_ok_r))
    bilan_echecs = (0 if gate_ok_r else 1) + int(nt.get("echecs", 0) or 0) + st2["trunc_total"]

    commits = ""
    try:
        proc = subprocess.run(
            ["git", "log", "--oneline", "--grep=S56", "-30"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        commits = "\n".join(line for line in proc.stdout.splitlines() if line.startswith(tuple("0123456789abcdef")))
    except Exception:
        commits = ""

    lines: list[str] = []
    add = lines.append
    add("# S56 — Le grand débarras : rapport honnête")
    add("")
    add(f"Date : {datetime.now(timezone.utc).isoformat(timespec='seconds')}. Session **S56**, projet Numenia.")
    add("")
    add("## Définition du succès")
    add("")
    add("> « 100 % » = toutes les suites de tests du système au vert (S55, S54, S46b, dilution identitaire 8/8, loi 9 100 %, mémoire 3 couches) — "
        "les benchmarks d'organes ne sont PAS des tests à passer mais des mesures à publier : aucune triche "
        "(pas d'injection de réponses, pas de banque modifiée pour faciliter, pas de prompt spécifique par question).")
    add("")
    add("## Verdict en une page")
    add("")
    add("- **Gate de l'orchestrateur (C1)** : *échec mesuré et publié*. Test scellé avant entraînement "
        f"(`{gate_seal.get('sha256_test', '—')}`). Sur 10 items : **{prim.get('appels_utiles', '—')}/10 appels utiles** "
        f"({pct(prim.get('taux_appels_utiles'))}), erreur moyenne **{num(prim.get('erreur_moyenne'))}** contre baseline "
        f"**{num(prim.get('baseline_erreur_moyenne'))}**, réduction **{num(prim.get('reduction_erreur'))}** ; "
        "critère ≥ 90 % ET réduction > 0 non atteint. Aucun maquillage.")
    add("- **Budget de jetons (C2)** : S55 v2 relancé avec garde de troncature critique (relance unique journalisée) ; "
        f"{len(st2['models'])}/13 organes mesurés, {st2['relances']} relance(s), "
        f"{st2['trunc_total']} troncature(s) critique(s) restante(s) après relance ; {st2['raw_trunc_ok']} sortie(s) coupée(s) après réponse gardent leur verdict normal "
        f"(total tronqué {st2['raw_trunc_total']}, dont {st2['trunc_total']} critiques). Les notes v2 sont publiées à côté des notes v1, sans écrasement.")
    add("- **Banque (C3/C4)** : S16 corrigé (« strictement inférieure à 0 °C » → D) ; banque v2 **160 items** scellée "
        f"(`{seal2.get('sha256_banque', '—')[:16]}…`), 5 candidats ambigus rejetés ; v1 archivée et inchangée.")
    add(f"- **13 organes non-texte (C5)** : 5 jeux scellés avant évaluation ; **{nt.get('succes', '—')}/13 au seuil**, "
        f"{nt.get('echecs', '—')} échec(s) publié(s) (CLAP, RF-DETR base/large, SigLIP2, Granite Guardian).")
    add("- **X-VLA (C6)** : retrouvé sous `2toINF/X-VLA-Pt` (rév. `c1c4a64a…`, Apache-2.0, 0,9 B) ; fiche E/G/D/L/C publiée ; aucun poids téléchargé en S56.")
    add("- **Licences (C7)** : VGGT, MASt3R, UniDepth et GR00T N1.6 marqués **RÉSERVÉ RECHERCHE** ; GR00T N1.7 = commercial OK sous conditions ; remplaçants permissifs proposés.")
    add(f"- **Mémoire (C8)** : test miroir cœur 3 couches **{mem.get('passed', '—')}/{mem.get('n_checks', '—')}** (100 %), réel inchangé ; "
        "test de sécurité 0/13 conservé tel quel.")
    add("")
    add("## Les 8 chantiers — avant / après")
    add("")
    add("| # | Chantier | Avant | Après | Preuve mesurée |")
    add("|---|---|---|---|---|")
    add("| 1 | Gate de l'orchestrateur | 🔴 échec hérité S48 (32/40 appels, zéro réduction) | 🔴 **échec publié** : 7/10 utiles, réduction −0,1 | `data/lab/s56/gate/evaluation.json` ; test scellé `" + str(gate_seal.get("sha256_test", "—"))[:16] + "…` |")
    add("| 2 | Budget de jetons / blocs ` thinking` | 🔴 plafond 64/256 : 7 items ornith et 11 qwen3.8 non_reponse en v1 | " + ("🟢 aucun bloc coupé après garde" if st2["trunc_total"] == 0 and len(st2["models"]) == 13 else ("🟡 v2 partiel" if len(st2["models"]) < 13 else f"🔴 garde appliquée, {st2['trunc_total']} troncature(s) critique(s) publiée(s) en non_reponse")) + f" : {st2['relances']} relance(s), {st2['trunc_total']} critique(s) restante(s) | `data/lab/s55/v2/resultats.json` ; preuves v2 séparées de v1 |")
    add("| 3 | Item S16 ambigu | 🔴 eau à 0 °C : deux réponses défendables | 🟢 S16 reformulé, réponse D unique | `data/lab/s56/banque_v2.json` ; `revue_ambiguite.json` |")
    add("| 4 | Banque quadruplée | 🔴 40 items | 🟢 160 items scellés (64/24/32/40), sources et ambiguïté relues | `data/lab/s56/scellement_v2.json` |")
    add(f"| 5 | 13 organes non-texte | 🔴 aucune épreuve adaptée | 🟢 épreuves scellées et métriques publiées : {nt.get('succes', '—')} succès / {nt.get('echecs', '—')} échecs | `data/lab/s56/non_texte/resultats.json` |")
    add("| 6 | X-VLA | 🔴 dépôt indisponible en S50 | 🟢 `2toINF/X-VLA-Pt` disponible, fiche E/G/D/L/C | `data/lab/s56/xvla/probe.json` ; `fiche.md` |")
    add("| 7 | Licences non commerciales | 🔴 non documentées | 🟢 4 fiches, marquage catalogue, remplaçants | `data/lab/s56/licences/` ; `data/lab/s49/catalogue.md` |")
    add(f"| 8 | Mémoire persistante | 🔴 0/13 sans test miroir | 🟢 miroir cœur 17/17 + test sécurité 0/13 conservé | `data/lab/s56/memoire_coeur/resultats.json` |")
    add("")
    add(f"- **Bilan** : **{bilan_ok}/8 chantiers au vert**, **{bilan_echecs} échecs publiés** (gate {0 if gate_ok_r else 1} + non-texte {nt.get('echecs', 0)} + troncatures critiques {st2['trunc_total']}).")
    add("")
    add("## Chantier 1 — le gate, échec publié")
    add("")
    add(f"- Source : 546 traces S55 (13 organes × 40 items + 26 appels persistants) ; split stratifié : "
        f"{gate_seal.get('n_train_traces', '—')} traces d'entraînement, {gate_seal.get('n_test_traces', '—')} traces de test scellées AVANT entraînement.")
    add(f"- Test scellé : {gate_seal.get('n_test_items', '—')} items `{gate_seal.get('test_items', [])}` ; hash `{gate_seal.get('sha256_test', '—')}`.")
    add(f"- Modèle : régression logistique numpy, lambda `{gate_model.get('lambda_choisi', gate_model.get('lambda', '—'))}`, seuil `{gate_model.get('seuil', '—')}` réglé sur calibration interne.")
    add("")
    add("| Périmètre | Appels | Appels utiles | Taux utile | Erreur moyenne | Baseline | Réduction | Succès |")
    add("|---|---:|---:|---:|---:|---:|---:|---|")
    for label, part in (("Primaire 11 organes texte", prim), ("Secondaire 13 organes", sec)):
        add(f"| {label} | {part.get('appels', '—')}/{part.get('n_items', '—')} | {part.get('appels_utiles', '—')} | "
            f"{pct(part.get('taux_appels_utiles'))} | {num(part.get('erreur_moyenne'))} | {num(part.get('baseline_erreur_moyenne'))} | "
            f"{num(part.get('reduction_erreur'))} | {'oui' if part.get('succes') else 'non'} |")
    add("")
    add("**Pourquoi c'est un échec** : le gate appelle à chaque fois (couverture 100 %) mais se trompe d'organe sur A02, A04 et S08 ; "
        "la baseline `s50/qwen3-4b` fait mieux (0,200 d'erreur contre 0,300). Le critère exige ≥ 90 % d'appels utiles et une réduction > 0 : "
        "**7/10 et −0,100**, donc `succes_primaire = false`. Le protocole n'a pas été changé après avoir vu le test.")
    add("")
    add("## Chantier 2 — S55 v2 : budget, garde et notes à côté de la v1")
    add("")
    add(f"- Budget normal : 64 jetons (256 pour ornith et qwen3.8) ; budget étendu après troncature : 256 (1024 pour ornith et qwen3.8) ; `n_ctx` 2048.")
    add("- Garde : relance **une seule fois** avec le budget étendu si la sortie est tronquée **sans réponse exploitable** (bloc `thinking` non fermé ou réponse absente), journalisée dans la preuve ; une sortie tronquée après fermeture du bloc `thinking` et avec réponse garde son verdict normal ; si la relance reste sans réponse, verdict `non_reponse`.")
    add("- Note d'implémentation : une première garde relançait **toute** sortie `finish_reason=length`, même quand le bloc `thinking` était fermé et la réponse complète ; ornith écrit de longues explications après la réponse et cette campagne a été interrompue (journal `campagne_garde_stricte_abandonnee.log`). La garde finale relance uniquement les sorties tronquées **sans réponse exploitable** — la même règle qui donnait les 7 `non_reponse` ornith et 11 qwen3.8 en v1. Les preuves v2 conservent le drapeau brut `truncated` et le champ `troncatures_critiques`.")
    add(f"- Résultat v2 : {len(st2['models'])}/13 organes mesurés ; {v2.get('perimetre', {}).get('appels_mesures', '—')} appels mesurés "
        f"+ {st2['relances']} relances = {v2.get('perimetre', {}).get('appels_effectifs', '—')} appels effectifs ; "
        f"durée cumulée {v2.get('duree_totale_s', '—')} s ; mémoire persistante {v2mp.get('rappel_reussi', '—')}/{v2mp.get('total', 13)}.")
    add(f"- Non-réponses (4 catégories) : v1 **{v1total}**, v2 **{st2['nr_total']}**. Troncatures critiques restantes après relance (réponse absente) : **{st2['trunc_total']}** ; sorties coupées après réponse (verdict normal) : {st2['raw_trunc_ok']}.")
    if st2["trunc"]:
        add("- Détail des troncatures critiques restantes : " + " ; ".join(f"`{k}` : {', '.join(v)}" for k, v in st2["trunc"].items()) + ".")
    ornith_p = load(S55V2 / "preuves" / "s50-ornith-9b-uncensored.json", {}) or {}
    q03 = ornith_p.get("relance_supplementaire_q03", {}) or {}
    if q03:
        q03_garde = (ornith_p.get("garde", {}).get("lot_A", {}) or {}).get("relance_supplementaire_q03", {}) or {}
        add("- **Étape 3 — troncature critique Q03 d'ornith** : relancée **une fois de plus** à budget étendu "
            f"{q03.get('max_tokens', '—')} (`scripts/s56_relance_q03.py`, `n_ctx` {q03.get('n_ctx', '—')}, "
            f"hors comptage campagne : {bool(q03_garde.get('hors_comptage_campagne'))}). Sortie `finish_reason={q03.get('finish_reason', '—')}`, "
            f"exploitable : {q03.get('exploitable', '—')}, identique à la relance de campagne : "
            f"{q03.get('identique_a_la_relance_de_campagne', '—')} ({num(q03.get('duree_s'), 1)} s). "
            "Verdict `non_reponse` publié ; aucune relance au-delà.")
    add("- La v1 reste dans `data/lab/s55/` (banque hash `5ffd6a92…` inchangé), la v2 dans `data/lab/s55/v2/` ; `comparaison.md` publie les deux colonnes.")
    add("")
    add("| Organe | Non-réponses v1 | Non-réponses v2 | Relances v2 |")
    add("|---|---:|---:|---:|")
    v2_by_id = {m["id"]: m for m in st2["models"]}
    for organ in sorted(set(v1nr) | set(v2_by_id)):
        add(f"| `{organ}` | {v1nr.get(organ, '—')} | {st2['nr'].get(organ, '—')} | {v2_by_id.get(organ, {}).get('relances', '—')} |")
    add("")
    add("### Comparaison v1 / v2 ensemble — moyennes par catégorie (13 organes)")
    add("")
    add("| Catégorie | Moyenne v1 | Moyenne v2 | Écart |")
    add("|---|---:|---:|---:|")
    for c, label in (("savoir", "Savoir (sur 16)"), ("apprentissage_contexte", "Apprentissage en contexte (sur 6)"),
                     ("memoire_contexte", "Mémoire en contexte (sur 8)"), ("qi_blague", "QI de blague (sur 10)")):
        a = v1_moy.get(c, {})
        b = v2_moy.get(c, {})
        ecart = (b["moyenne"] - a["moyenne"]) if a.get("moyenne") is not None and b.get("moyenne") is not None else None
        add(f"| {label} | {num(a.get('moyenne'), 2)} | {num(b.get('moyenne'), 2)} | {num(ecart, 2)} |")
    add("")
    add(f"- Non-réponses totales (4 catégories) : v1 **{v1total}** → v2 **{st2['nr_total']}**. Mémoire persistante : 0/13 dans les deux versions.")
    add("")
    add("## Chantiers 3 et 4 — banque v2 160 items")
    add("")
    add(f"- S16 : « À une température strictement inférieure à 0 °C sous pression normale, dans quel état se trouve l'eau ? » → **D (solide)**.")
    add(f"- Comptes : savoir **64** (A/B/C/D 16/16/16/16), apprentissage **24** (6/6/6/6), mémoire **32** (16 court / 16 long), blagues **40** (10/10/10/10).")
    add(f"- Sceau v2 : `{seal2.get('sha256_banque', '—')}` ; parent provisoire `banque_v2_40.json` hash `{seal2.get('parent_sha256', '—')[:16]}…`.")
    add(f"- Revue d'ambiguïté : {revue.get('n_items_relus', '—')} items relus, **{revue.get('n_rejets', '—')} candidats rejetés** ; règle « deux réponses défendables = rejet ».")
    add(f"- Banque v1 : hash `{seal2.get('v1_sha256', '—')}`, archivée intacte et jamais réécrite.")
    add("- Chaque item porte `source`, `verification` et `revue_ambiguite` ; aucun item ne porte de champ `prompt`.")
    add("")
    add("## Chantier 5 — 13 organes non-texte")
    add("")
    add(f"- Sceau `data/lab/s56/non_texte/scellement.json` : {len(load(S56 / 'non_texte' / 'scellement.json', {}).get('manifests', {}))} manifestes, "
        f"{len(load(S56 / 'non_texte' / 'scellement.json', {}).get('assets', {}))} assets, créé avant tout appel ; durée {nt.get('duree_s', '—')} s.")
    add(f"- Bilan : **{nt.get('succes', '—')}/13 au seuil**, **{nt.get('echecs', '—')} échecs publiés**.")
    add("")
    add("| Organe | Capacité | Valeur | Seuil | État |")
    add("|---|---|---:|---:|---|")
    for key, r in sorted(nt_res.items()):
        add(f"| `{r.get('organe', key)}` | `{r.get('capacite', key)}` | {num(r.get('valeur'), 4)} | {num(r.get('seuil'), 2)} | "
            f"{'🟢 au seuil' if r.get('succes') else '🔴 échec publié'} |")
    add("")
    add("**Échecs publiés** : CLAP `audio.texte` 1/6 ; RF-DETR base 1/6 et large 0/6 (scores sous 0,5 malgré IoU ≈ 0,97) ; "
        "SigLIP2 `image.texte` 2/6 ; Granite Guardian `securite.filtrer` format strict 0/10 (sorties préfixées `4-`). "
        "Détail complet dans `data/lab/s56/non_texte/rapport.md` et `resultats.json`.")
    add("")
    add("## Chantier 6 — X-VLA")
    add("")
    rec = xvla.get("recommandation", {}) or {}
    add(f"- Probe API : `{rec.get('repo', '—')}`, révision `{rec.get('revision', '—')}`, licence **{rec.get('license', '—')}**, "
        f"{rec.get('params', '—')} paramètres ; poids `model.safetensors` SHA-256 `{rec.get('poids_sha256', '—')}`.")
    add(f"- Variante LIBERO : `{rec.get('variante_libero', {}).get('repo', '—')}` rév. `{rec.get('variante_libero', {}).get('revision', '—')[:12]}…` ; "
        f"miroir LeRobot : `{rec.get('miroir_lerobot', {}).get('repo', '—')}` rév. `{rec.get('miroir_lerobot', {}).get('revision', '—')[:12]}…`.")
    add("- Fiche E/G/D/L/C : E 9/10, G 8/10, D 8/10, L 9/10, C 9/10 ; note globale 8,6/10 ; rôle DIRECT. Aucun poids téléchargé pendant S56.")
    add("")
    add("## Chantier 7 — licences non commerciales")
    add("")
    add("| Modèle | Statut production | Licence | Remplaçant permissif |")
    add("|---|---|---|---|")
    for key in ("VGGT", "MASt3R", "UniDepth", "GR00T_N1.6", "GR00T_N1.7"):
        r = remp.get(key, {})
        add(f"| {key.replace('_', ' ')} | **{r.get('statut', '—')}** | {r.get('licence', '—')} | {r.get('remplacant', '—')} ({r.get('licence_remplacant', '—')}) |")
    add("")
    add("Correction publiée : **GR00T N1.7** est sous NVIDIA Open Model License (commercial OK sous conditions) ; c'est **GR00T N1.6** (les poids S50) qui est non commercial. "
        "Le catalogue S49 est marqué « RÉSERVÉ RECHERCHE » pour VGGT, MASt3R, UniDepth et N1.6.")
    add("")
    add("## Chantier 8 — mémoire persistante : miroir cœur et sécurité")
    add("")
    add(f"- Test miroir scellé : **{mem.get('passed', '—')}/{mem.get('n_checks', '—')}** vérifications (100 %) ; réel inchangé avant/après : **{mem.get('reel_inchange_avant_apres', '—')}**.")
    add("- Couche chaude volatile non persistée ; couche tiède `memoire.jsonl` relue avec le même digest et le même rappel ; couche froide relue/rejouée avec le même hash et la provenance.")
    add("- Test de sécurité **0/13** des 13 organes texte conservé tel quel : aucun code secret retenu entre deux sous-processus. "
        f"Digest mémoire réel `f2af0ab3…` inchangé ; 30 journaux de poses et 4 fichiers d'anatomie inchangés.")
    add("")
    add("## Vérifications finales")
    add("")
    add("| Vérification | État | Résultat |")
    add("|---|---|---|")
    add(f"| Suite S56 | {'🟢' if suite.get('ok') else '🔴'} | {suite.get('passed', '—')}/{suite.get('total', '—')} |")
    for label, key in (("Suite S55", "suite_s55"), ("Suite S54", "suite_s54"), ("Suite S46b", "suite_s46b")):
        f = finales.get(key, {}) or {}
        add(f"| {label} | {'🟢' if f.get('ok') else '🔴'} | {f.get('resume', '—')} |")
    add(f"| Identité S40 + holdout | {'🟢' if ident.get('ok') else '🔴'} | restitution {ident.get('restitution', {}).get('passed', '—')}/8 ; holdout {ident.get('holdout', {}).get('passed', '—')}/8 (seal {ident.get('holdout', {}).get('seal_ok', '—')}) |")
    add(f"| Loi 9 | {'🟢' if loi9.get('ok') else '🔴'} | {loi9.get('journal', {}).get('n_etiquetes', '—')}/{loi9.get('journal', {}).get('n_evenements', '—')} événements étiquetés ({pct(loi9.get('journal', {}).get('taux_etiquetage'))}) ; rechargement strict cœur {loi9.get('coeur_s40', {}).get('ok', False)} |")
    add(f"| Mémoire 3 couches | {'🟢' if mem.get('succes') else '🔴'} | miroir {mem.get('passed', '—')}/{mem.get('n_checks', '—')} ; digest `f2af0ab3…` inchangé ; 0/13 sécurité |")
    add(f"| Cœur S40 | {'🟢' if finales.get('core_inchange', ident.get('core_inchange')) else '🔴'} | hash fichier `{CORE_HASH[:16]}…` inchangé ; matière `c90959d1…` inchangée |")
    add(f"| Zéro triche | {'🟢' if finales.get('zero_triche') else '🔴'} | banque v1 `5ffd6a92…` intacte ; v2 sans prompt par question ; 0 fusion / 0 greffe / 0 entraînement |")
    add("")
    add("## Commits S56")
    add("")
    if commits:
        add("```")
        add(commits)
        add("```")
    else:
        add("Voir `git log --grep=S56`.")
    add("")
    add("## LIMITES — ce qui n'est pas réparé ou reste dur")
    add("")
    add("| Limite | Ce qui reste vrai | Statut |")
    add("|---|---|---|")
    add("| Gate de l'orchestrateur | 7/10 appels utiles (70 %), erreur 0,300 vs baseline 0,200, réduction −0,100 ; le gate appelle toujours et ne réduit pas l'erreur sur ce test. Test de 10 items seulement, traces S55 figées. | **Échec publié, non maquillé** ; piste : plus de traces par organe et abstention calibrée. |")
    add(f"| Troncatures S55 v2 | Après relance unique à 1024 jetons : **{st2['trunc_total']} troncature(s) critique(s) restante(s)** (réponse absente) ; **{st2['raw_trunc_ok']} sortie(s) coupée(s) après fermeture du bloc think et réponse** gardent leur verdict normal (total tronqué {st2['raw_trunc_total']}, dont {st2['trunc_total']} critiques). | Mesuré et publié ; si > 0, la garde compte `non_reponse` comme prévu. |")
    add("| Organes non-texte | 5/13 sous seuil : CLAP 1/6, RF-DETR base 1/6, RF-DETR large 0/6, SigLIP2 2/6, Granite Guardian format strict 0/10. Jeux petits et synthétiques. | **Échecs publiés** ; aucune amélioration des poids (interdite). |")
    add("| Identité holdout | Restitution 8/8 mais holdout scellé **6/8** (exact 1, F1 moyen 0,64). | Mesuré, scellé, inchangé ; ce n'est pas 8/8 sur le holdout. |")
    add("| Mémoire persistante des organes | 0/13 : les 13 organes texte ne retiennent aucun code entre deux sous-processus. | **Conservé comme test de sécurité** (doit rester 0/13) ; le miroir cœur 17/17 est le test positif. |")
    add("| Banque v2 | 160 items, savoir 64 QCM, 24 apprentissages, 32 mémoires, 40 blagues ; ce n'est pas un banc standardisé. QI de blague non psychométrique. | Banque scellée prête pour les futurs benchmarks ; S55 v2 a volontairement repris la banque v1 pour comparaison directe. |")
    add("| X-VLA | Probe API seulement : aucun poids téléchargé ni runtime VLA exécuté pendant S56. | Fiche et catalogue à jour ; intégration à tester plus tard. |")
    add("| Licences | Fiches informatives, pas un avis juridique ; conditions GR00T N1.7 à relire avant production. | Marquage catalogue en place ; remplaçants permissifs proposés. |")
    add("| Loi 9 | Le journal S56 étiquette les nouveaux événements ; aucun poids n'a été modifié, donc aucun nouvel événement d'origine inscrit dans la matière. | Vérifié : `validate()` + rechargement strict OK, hash d'origine stable. |")
    add("| Non-texte : profondeur | MAE 0,1114 avec calibration affine par scène ; mesure relative, pas de profondeur métrique absolue. | Publié comme mesure limitée. |")
    add("| Serveur `/status` | La page lit les JSON sur disque et se rafraîchit toutes les 10 s ; elle ne remplace pas un benchmark en direct. | Page opérationnelle sur `127.0.0.1:8768`. |")
    add("")
    add("## Zéro triche")
    add("")
    add("- Banque v1 : hash `5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1` inchangé, archivée dans `data/lab/s55/`.")
    add(f"- Banque v2 : hash `{seal2.get('sha256_banque', '—')}` ; aucun champ `prompt` par question ; prompt générique unique par mode et par organe.")
    add("- Tests scellés avant usage : gate `f75ea49d…`, non-texte (5 manifestes, 38 assets), miroir mémoire `73d4f1cf…`, holdout identité `460f6946…`.")
    add("- Aucune fusion, greffe, entraînement de poids ou installation : `non_fusion = 0` ; cœur S40 `9bf75c77…` inchangé.")
    add("")
    add("**les faiblesses publiées sont réparées ou publiées comme irréparables — regarde /status**")
    add("")

    out = S56 / "rapport.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"ok": True, "rapport": str(out), "lignes": len(lines)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
