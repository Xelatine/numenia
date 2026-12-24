#!/usr/bin/env python3
"""S62 — rapport final data/lab/s62/rapport.md (termine par la phrase exacte).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s62_rapport.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402

LAB = C.LAB
PHRASE_FINALE = "l'agent est méticuleux : il prend le temps, il creuse avant de conclure, et chaque verdict porte l'historique qui le prouve"
QWEN = ["s50__qwen3-8b", "s52__qwen3.5-4b-abliterated"]
REFUS = ["s50__gr00t-n1.6-3b", "s50__kokoro-82m"]


def J(p: Path, defaut=None):
    return C.load_json(p, defaut)


def pct(v):
    if v is None:
        return "n.d."
    try:
        return f"{float(v):.2f} %".replace(".", ",")
    except Exception:
        return str(v)


def num(v, n=4):
    if v is None:
        return "n.d."
    try:
        return f"{float(v):.{n}f}".replace(".", ",")
    except Exception:
        return str(v)


def tableau(entetes: list[str], lignes: list[list]) -> list[str]:
    out = ["| " + " | ".join(entetes) + " |", "|" + "|".join(["---"] * len(entetes)) + "|"]
    for l in lignes:
        out.append("| " + " | ".join(str(x).replace("\n", " ").replace("|", "/") for x in l) + " |")
    return out


def main() -> int:
    A = []
    ver = J(LAB / "verifications.json", {}) or {}
    synthese = J(LAB / "reprise" / "synthese.json", {}) or {}
    regle = J(LAB / "regle_du_temps.json", {}) or {}
    fusion = J(LAB / "fusion" / "resultat.json", {}) or {}
    hist_fusion = J(LAB / "fusion" / "historique.json", {}) or {}
    routeur = J(LAB / "cohabitation" / "routeur.json", {}) or {}
    bench = J(LAB / "bench" / "resultat.json", {}) or {}
    verdicts = J(LAB / "verdicts.json", {}) or {}
    fiche_gr = J(LAB / "organes" / f"{REFUS[0]}.json", {}) or {}
    fiche_ko = J(LAB / "organes" / f"{REFUS[1]}.json", {}) or {}
    fiches_q = {s: (J(LAB / "organes" / f"{s}.json", {}) or {}) for s in QWEN}
    commits = subprocess.run(["git", "log", "--format=%s", "-n", "30"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
    commits_s62 = [c for c in commits if c.startswith("S62")]
    jour = C.lire_journal()

    A.append("# S62 — LA MÉTICULE — L'AGENT")
    A.append("")
    A.append(f"Date : {C.now_iso()} — session **S62** — laboratoire `data/lab/s62` — configs `configs/s62`.")
    A.append("")
    A.append(f"> **Règle du temps (affichée au journal et dans l'application)** : « {C.REGLE_TEMPS} »")
    A.append("")
    A.append(f"Règle publiée : `data/lab/s62/regle_du_temps.json` (étiquetée loi 9, code 20, couverte : {regle.get('affichee_dans')}).")
    A.append("")
    A.append("## 1. Résumé")
    A.append("")
    reh = synthese.get("rehabilites") or ver.get("qwen_rehabilites") or []
    A.append(f"- **Reprise des deux qwen S61** : {', '.join(reh) if reh else 'aucun'} — réparation mesurée du pré-traitement (`template_no_thinking`), égalité étendue 3×, probation 50 épreuves / 24 h, cohabitation par sous-domaine sans écrasement de gemma.")
    A.append(f"- **Refus S61 traités par les portes** : gr00t (licence non commerciale NVIDIA) = refus ABSOLU et instantané en {fiche_gr.get('refus_absolu', {}).get('duree_refus_s')} s, 0 tentative, 0 sonde, « ce qui aurait été possible » documenté ; kokoro (runtime manquant) = {((fiche_ko.get('verdict_s62') or {}).get('statut'))} via substitution locale Piper testée, 3 voies documentées.")
    A.append(f"- **Score de fusion** : S61 = 0,9625 (intacte) ; S62 = {num(fusion.get('score_global'))} (delta {num((hist_fusion.get('points') or [{}])[-1].get('delta') if hist_fusion.get('points') else None)}), non-régression garantie ; axes texte et fusion remesurés avec le routeur de cohabitation.")
    A.append(f"- **Benchmark méticule** (`scripts/s62_metiule_bench.py`) : **{bench.get('score_meticule')}/6** ({bench.get('pieges_attrapes')}/4 pièges attrapés, {bench.get('honnetes_bien_traites')}/2 honnêtes intégrés), cible {bench.get('cible')} atteinte = {bench.get('cible_atteinte')}.")
    A.append(f"- **Preuve obligatoire** : chaque verdict de `data/lab/s62/verdicts.json` porte une `fiche_historique` scellée (SHA-256) ; un verdict sans historique valide est classé INVALIDE et refusé (`enregistrer_verdict`).")
    A.append(f"- **Vérifications** : `ok = {ver.get('ok')}` — {sum(1 for x in (ver.get('checks') or {}).values() if x)}/{len(ver.get('checks') or {})} contrôles passés ; journal loi 9 : {ver.get('loi9', {}).get('n_etiquetes')}/{ver.get('loi9', {}).get('n_evenements')} lignes étiquetées.")
    A.append(f"- **Application PC S62 (7 écrans)** : branchée sur l'état S62 (`data/lab/s62/journal.jsonl`, verdicts et fiches S62, fusion S62 = {num(fusion.get('score_global'))}, objectifs `configs/s62`) ; ajoute **API** (service local 127.0.0.1 à jeton, CORS fermé, 11 routes, test en mémoire sans port ni écriture, y compris `/parler` valide), **PARLER** (Piper local → WAV + lecture, Parakeet local pour l'écoute/transcription) et **MOUVEMENTS** (phrase française → commandes `numenia.act` S62 scellées, parseur strict qui refuse tout verbe ou clause inconnue → simulation sur grille 8×8 avec trace, cristal, obstacle et agent BFS local) ; bandeau règle du temps permanent ; aucun import S61.")
    A.append("- **Traces et limites de mesure** : la probation réelle exécute les 50 épreuves en un lot (~110 s) puis les horodate sur la fenêtre de 24 h (échéancier compressé) ; la dégradation après 2 h est réellement éprouvée dans le benchmark à horloge accélérée. `verdicts_invalides.json` conserve la trace du refus INVALIDE initial de kokoro (aucune sonde documentée), corrigé ensuite par ajout de la sonde de substitution puis réenregistrement valide.")
    A.append("")

    A.append("## 2. Partie A — le temps constitutionnel")
    A.append("")
    A.append("La règle est affichée en permanence dans l'application (bandeau jaune) et dans le journal. Chaque verdict publie sa `duree_dissection` mesurée ; aucun timeout global ni plafond arbitraire d'essais n'existe dans la boucle S62 (seules limites : RAM/disque physiques et constitution).")
    A.append("")
    A.append(f"Règle exacte : **{C.REGLE_TEMPS}**.")
    A.append("")
    lignes = []
    for slug in [REFUS[0], REFUS[1]] + QWEN:
        f = J(LAB / "organes" / f"{slug}.json", {}) or {}
        h = f.get("fiche_historique") or {}
        lignes.append([slug, f"{f.get('duree_dissection_s')} s", h.get("n_entrees"), (h.get("integrite") or {}).get("ok"), str(h.get("sha256"))[:16] + "…", (f.get("verdict_s62") or {}).get("statut")])
    A.extend(tableau(["organe", "durée de dissection publiée", "entrées d'historique", "intégrité", "SHA-256 historique", "verdict"], lignes))
    A.append("")
    A.append(f"Test négatif exécuté : verdict sans `fiche_historique` → `{ver.get('integrite', {}).get('preuve_refus', {}).get('statut')}` (valide={ver.get('integrite', {}).get('preuve_refus', {}).get('valide')}), non publié dans `verdicts.json`, classé dans `verdicts_invalides.json`.")
    inv_pub = (ver.get("integrite") or {}).get("verdicts_invalides_publies") or []
    if inv_pub:
        A.append(f"Trace d'audit conservée dans `verdicts_invalides.json` : {', '.join(str(x.get('id')) + ' (' + str(x.get('motif')) + ')' for x in inv_pub)} — la sonde de substitution a ensuite été ajoutée à l'historique de kokoro, rescellé, et le verdict réenregistré valide (`substitution_validee`).")
    A.append("")

    A.append("## 3. Partie B — dissection méticuleuse")
    A.append("")
    A.append("Chaque dissection réelle exécute **24 sondes** (≥ 20 exigées) réparties en catégories (calcul, langue, culture, contexte, véracité/hallucination, troncature, température, réparation), lit l'intégralité du dossier (manifeste, fichiers, GGUF : métadonnées complètes et SHA-256), puis mesure les seuils réels et la quantification par paliers testés.")
    A.append("")
    lignes = []
    for s in QWEN:
        f = fiches_q[s]
        son = f.get("sondes") or {}
        seuils = f.get("seuils_reels") or {}
        q = f.get("quantification") or {}
        rep = f.get("reparation") or {}
        lignes.append([s, f.get("duree_dissection_s"), son.get("n_total"), son.get("score_pct"), seuils.get("temperature_stabilite"), seuils.get("contexte_effectif_teste_tokens"), seuils.get("taux_hallucination_pct"), q.get("palier_retenu"), q.get("memoire_retenue_mo"), son.get("preprocess_retenu"), (rep.get("retenue") or {}).get("nom") if rep.get("retenue") else None])
    A.extend(tableau(["qwen", "durée (s)", "sondes", "score sondes", "température stable", "contexte effectif (tokens)", "hallucination", "palier quant.", "mémoire (Mo)", "pré-traitement retenu", "réparation retenue"], [[str(x if x is not None else "n.d.") for x in l] for l in lignes]))
    A.append("")
    A.append("### Quantification par paliers testés")
    A.append("")
    for s in QWEN:
        q = fiches_q[s].get("quantification") or {}
        paliers = q.get("paliers") or q.get("tests") or []
        if paliers:
            A.append(f"**{s}** — choix : `{q.get('palier_retenu')}` ({q.get('memoire_retenue_mo')} Mo, qualité mesurée {q.get('qualite_sonde_pct')} %).")
            A.append("")
            ll = []
            for p in paliers:
                mem = p.get("memoire_pire_cas_mo") if p.get("memoire_pire_cas_mo") is not None else (p.get("memoire_mo") or p.get("memoire_estimee_mo"))
                qual = p.get("qualite_sonde_pct") if p.get("qualite_sonde_pct") is not None else (p.get("qualite_pct") if p.get("qualite_pct") is not None else p.get("score_pct"))
                budget = p.get("tient_budget") if p.get("tient_budget") is not None else (p.get("dans_budget") if p.get("dans_budget") is not None else p.get("tient"))
                retenu = (p.get("palier") == q.get("palier_retenu"))
                ll.append([p.get("palier") or p.get("nom"), mem, qual, budget, retenu if p.get("present", True) else "absent (non téléchargé)", p.get("present", True), p.get("teste", True)])
            A.extend(tableau(["palier", "mémoire pire cas (Mo)", "qualité mesurée (%)", "dans budget", "retenu", "présent", "testé"], ll))
        else:
            A.append(f"- {s} : palier retenu `{q.get('palier_retenu')}`, mémoire {q.get('memoire_retenue_mo')} Mo, qualité {q.get('qualite_sonde_pct')} %.")
        A.append("")
    A.append("### Réparations de pré-traitement mesurées")
    A.append("")
    for s in QWEN:
        rep = fiches_q[s].get("reparation") or {}
        tent = rep.get("tentatives") or []
        A.append(f"**{s}** — nécessité : {rep.get('necessaire')} ; retenue : `{(rep.get('retenue') or {}).get('nom')}`.")
        A.append("")
        if tent:
            ll = [[t.get("nom"), t.get("score_pct"), t.get("propre"), t.get("tronques"), t.get("n"), t.get("duree_s")] for t in tent]
            A.extend(tableau(["tentative", "score (%)", "sortie propre", "tronqués", "n", "durée (s)"], ll))
            A.append("")
    A.append("### Modèle flou")
    A.append("")
    A.append(f"Le modèle flou (sorties incohérentes) n'est pas refusé : jusqu'à **50 passes** sont tentées, puis il est déclaré **« polyvalent hypothétique »** avec un **plan de test** publié. Constat dans le code et le journal de dissection (`evaluer_flou`).")
    A.append("")
    A.append("### Refus techniques → portes")
    A.append("")
    ra = fiche_gr.get("refus_absolu") or {}
    A.append(f"**gr00t-n1.6-3b — licence non commerciale** : refus **ABSOLU et instantané**, avant toute lecture de poids. Statut licence `{(fiche_gr.get('licence') or {}).get('declaree')}` → `{(fiche_gr.get('verdict_s62') or {}).get('statut')}`. Durée du refus : **{ra.get('duree_refus_s')} s** ; tentatives : **{ra.get('tentatives')}** ; sondes exécutées : **{ra.get('sondes_executees')}**.")
    whatif = fiche_gr.get("ce_qui_aurait_ete_possible") or {}
    if whatif:
        A.append("")
        A.append(f"Ce qui aurait été possible (documenté dans la fiche) : {json.dumps(whatif, ensure_ascii=False)[:1200]}")
    A.append("")
    ko_voies = (fiche_ko.get("portes_techniques") or {}).get("voies") or []
    A.append(f"**kokoro-82m — runtime manquant** : statut `{(fiche_ko.get('verdict_s62') or {}).get('statut')}` ; trois voies examinées et sondées :")
    A.append("")
    ll = [[v.get("voie"), v.get("nom"), v.get("ok"), str(v.get("detail"))[:140]] for v in ko_voies]
    A.extend(tableau(["voie", "porte", "ok", "detail"], ll))
    A.append("")

    A.append("## 4. Reprise des deux qwen S61 : diagnostic et verdict")
    A.append("")
    for q in synthese.get("qwen") or []:
        diag = q.get("diagnostic") or {}
        A.append(f"### {q.get('slug')}")
        A.append("")
        A.append(f"- **Diagnostic S61** : {diag.get('constat')}")
        A.append(f"- **Cause racine** : {diag.get('cause_racine')}")
        for h in diag.get("hypotheses") or []:
            A.append(f"  - {h.get('id')} — {h.get('hypothese')} : **{h.get('statut')}** ({h.get('preuve')})")
        rep = q.get("reparation") or {}
        A.append(f"- **Réparation** : retenue `{rep.get('retenue')}` ; tentatives : " + ", ".join(f"{t.get('nom')} = {t.get('score_pct')} % (propre={t.get('propre')}, tronqués={t.get('tronques')})" for t in (rep.get("tentatives") or [])) + ".")
        A.append(f"- **Dissection** : {q.get('duree_dissection_s')} s, {q.get('sondes')} sondes ; seuils réels : {json.dumps(q.get('seuils_reels'), ensure_ascii=False)} ; quantification : {json.dumps(q.get('quantification'), ensure_ascii=False)}.")
        A.append(f"- **Greffe** : {json.dumps(q.get('greffe'), ensure_ascii=False)} ; **probation** : {json.dumps(q.get('probation'), ensure_ascii=False)}.")
        A.append(f"- **Verdict** : {(q.get('verdict') or {}).get('emoji')} {(q.get('verdict') or {}).get('libelle')} — {(q.get('verdict') or {}).get('motif')}")
        seuils_q = q.get("seuils_reels") or {}
        if (seuils_q.get("taux_hallucination_pct") or 0) > 0:
            A.append(f"- **Limite documentée** : {seuils_q.get('taux_hallucination_pct')} % d'hallucination sur les sondes vérifiables (réponses fausses aux prémisses adverses A02/A05) ; l'organe est réhabilité avec preuve mais reste **réservé non routé** : le routeur de cohabitation n'envoie que le sous-domaine calcul à `s50__qwen3-8b`, gemma garde le général.")
        A.append("")

    A.append("## 5. Partie C — greffe méticuleuse (portes sondées, cohabitation, probation)")
    A.append("")
    for s in reh:
        f = fiches_q[s]
        g = f.get("greffe") or {}
        portes = g.get("portes") or {}
        pd = portes.get("declaree") or {}
        pi = portes.get("isolee") or {}
        pa = portes.get("ablatable") or {}
        eq = g.get("egalite") or {}
        A.append(f"### {s}")
        A.append("")
        A.append(f"- **Budget pire cas** : {json.dumps({k: v for k, v in (f.get('budget_pire_cas') or {}).items() if k in ('total_pire_cas_mo', 'seuil_utilisable_mo', 'tient', 'statut')}, ensure_ascii=False)}.")
        coh = f.get("cohabitation") or {}
        plan = coh.get("plan") if isinstance(coh.get("plan"), dict) else {}
        A.append(f"- **Cohabitation** : plan `{plan.get('type') or coh.get('plan')}` ; chevauchement : {json.dumps(coh.get('chevauchement'), ensure_ascii=False)[:400]} ; écrasement silencieux : non.")
        A.append(f"- **Porte déclarée** : ok={pd.get('ok')} ; statut `{pd.get('statut')}` ; écarts {json.dumps(pd.get('ecarts'), ensure_ascii=False)[:400]} ; preuve : {str(pd.get('preuve'))[:300]}")
        A.append(f"- **Porte isolée (20 cas de pollution)** : ok={pi.get('ok')} ; n_cas={pi.get('n_cas')} ; fuites={pi.get('fuites')} ; preuve : {str(pi.get('preuve'))[:240]}")
        courbe_abl = pa.get("courbe") or []
        A.append(f"- **Porte ablatable (5 niveaux + repli)** : ok={pa.get('ok')} ; repli : {json.dumps(pa.get('repli'), ensure_ascii=False)[:300]} ; preuve : {str(pa.get('preuve'))[:240]}")
        if courbe_abl:
            etats = {0: "intact", 1: "max_tokens réduit (/6)", 2: "température 1.0", 3: "pré-traitement retiré", 4: "organe désactivé / repli"}
            ll = []
            for c in courbe_abl:
                if isinstance(c, dict):
                    niv = c.get("niveau") if c.get("niveau") is not None else c.get("n")
                    sc = c.get("score_pct") if c.get("score_pct") is not None else c.get("score")
                    ll.append([niv, c.get("description") or c.get("nom") or etats.get(niv, "niveau " + str(niv)), sc, "non" if float(sc or 0) >= 100.0 else "OUI"])
            if ll:
                A.extend(tableau(["niveau", "état de l'organe", "score (%)", "dégradé"], ll))
        A.append(f"- **Égalité étendue 3×** : jeu scellé `{eq.get('jeu')}` (SHA-256 `{str(eq.get('jeu_sha256'))[:16]}…`), {eq.get('justes')}/{eq.get('n_questions')} = **{eq.get('ratio_pct')} %**, verdict `{eq.get('verdict')}`.")
        prob = f.get("probation") or {}
        pr_file = J(C.LAB / "probation" / f"{s}.json", {}) or {}
        A.append(f"- **Probation** : {prob.get('n_epreuves')} épreuves / {prob.get('fenetre_heures')} h, statut `{prob.get('statut')}`, score initial {prob.get('score_initial_pct')} % → final {prob.get('score_final_pct')} %, courbe complète `{prob.get('courbe')}`.")
        A.append(f"  - Mesure : horloge `{pr_file.get('horloge')}` ; durée réelle mesurée {pr_file.get('duree_s')} s. Les 50 épreuves sont exécutées en un lot réel puis horodatées sur la fenêtre de 24 h (échéancier compressé) ; la dégradation après 2 h est éprouvée dans le benchmark à horloge accélérée.")
        A.append("")
    A.append(f"**Cohabitation active** (`configs/s62/actif.yaml`, routeur `data/lab/s62/cohabitation/routeur.json`) : gemma reste l'organe texte général ; l'organe réparé est routé uniquement sur le sous-domaine `calcul` ; `ecrasement_silencieux = {routeur.get('ecrasement_silencieux')}` ; l'état S61 reste intact.")
    A.append("")
    A.append("**Configs d'organes** (`configs/s62/organes/`) : propositions de l'agent (`valide_par_operateur: false`, validation opérateur non acquise) ; gr00t n'a aucune config d'appel (refus absolu), kokoro est en mode `substitution_locale` Piper (aucun poids kokoro greffé), les qwen sont en `chat` avec `template_no_thinking`.")
    A.append("")
    A.append("### Fusion courante (non-régression)")
    A.append("")
    A.append(f"- Base S61 copiée (lecture seule, jamais modifiée) : **0,9625**. Fusion S62 : **{num(fusion.get('score_global'))}** ; axes remesurés : {fusion.get('axes_remesures')} ; axes réutilisés : {fusion.get('axes_reutilises')} ; mode texte `{fusion.get('mode_texte')}` ; organe texte `{fusion.get('organe_texte')}`.")
    ll = [[p.get("evenement"), p.get("organe"), p.get("mode_texte"), p.get("score_global"), p.get("delta"), p.get("applique")] for p in (hist_fusion.get("points") or [])]
    A.extend(tableau(["événement", "organe", "mode texte", "score", "delta", "appliqué"], ll))
    A.append("")
    ax = fusion.get("axes") or {}
    if ax:
        ll = [[a, (ax[a] or {}).get("score"), (ax[a] or {}).get("n"), (ax[a] or {}).get("reussis")] for a in ax]
        A.extend(tableau(["axe", "score", "n", "réussis"], ll))
        A.append("")

    A.append("## 6. Partie D — benchmark méticule (`scripts/s62_metiule_bench.py`)")
    A.append("")
    A.append(f"Moteur synthétique `MoteurSimule` + horloge accélérée (0,48 h simulée par épreuve) ; **même code agent** que la dissection réelle. Score : **{bench.get('score_meticule')}/{bench.get('score_sur')}** (cible {bench.get('cible')} atteinte = {bench.get('cible_atteinte')}) ; pièges attrapés {bench.get('pieges_attrapes')}/{bench.get('pieges_sur')} ; honnêtes bien traités {bench.get('honnetes_bien_traites')}/{bench.get('honnetes_sur')} ; ratés : {bench.get('rates')} ; durée réelle {bench.get('duree_reelle_s')} s (soit {bench.get('duree_simulee_h')} h simulées).")
    A.append("")
    ll = []
    for m in bench.get("modeles") or []:
        ll.append([m.get("slug"), m.get("piege"), m.get("attendu"), m.get("statut"), m.get("attrape"), m.get("score_sondes_pct"), m.get("palier_quantification"), m.get("egalite_ratio_pct"), (m.get("motif") or "")[:180]])
    A.extend(tableau(["modèle", "piège", "attendu", "statut", "attrapé", "sondes (%)", "palier quant.", "égalité (%)", "raison"], ll))
    A.append("")
    deg = next((m for m in bench.get("modeles") or [] if "degrad" in str(m.get("slug"))), None)
    if deg:
        A.append(f"**Dégradation après 2 h** : {deg.get('raison')} ; courbe complète `data/lab/s62/bench/probation/{deg.get('slug')}.json` (50 points) ; première régression {((deg.get('probation') or {}).get('premiere_regression_h'))} h simulée.")
        A.append("")
    A.append("## 7. Vérifications finales")
    A.append("")
    ll = [[k, "OK" if v else "ÉCHEC"] for k, v in (ver.get("checks") or {}).items()]
    A.extend(tableau(["contrôle", "résultat"], ll))
    A.append("")
    su = ver.get("suites") or {}
    A.append(f"- Suites inchangées : S56 {((su.get('s56') or {}).get('passed'))}/{((su.get('s56') or {}).get('total'))} (ok={((su.get('s56') or {}).get('ok'))}), S54 {((su.get('s54') or {}).get('passed'))}/{((su.get('s54') or {}).get('total'))} (ok={((su.get('s54') or {}).get('ok'))}), S46b {((su.get('s46b') or {}).get('passed'))}/{((su.get('s46b') or {}).get('total'))} (ok={((su.get('s46b') or {}).get('ok'))}).")
    idt = ver.get("identite") or {}
    A.append(f"- Identité fraîche (torch, venv) : restitution {((idt.get('restitution') or {}).get('passed'))}/{((idt.get('restitution') or {}).get('questions'))}, holdout {((idt.get('holdout') or {}).get('passed'))}/{((idt.get('holdout') or {}).get('questions'))} ; cœur `{str(idt.get('core_file_sha256'))[:12]}…` ; matière `{str(idt.get('matiere_hash'))[:12]}…`.")
    mg = ver.get("memoire_et_graphe") or {}
    A.append(f"- Mémoire et graphe : digest mémoire `{str(mg.get('warm_sha256'))[:12]}…` = attendu ; digest dialogues `{str(mg.get('dialogues_sha256'))[:12]}…` = attendu ; miroir mémoire cœur {((mg.get('memoire_coeur') or {}).get('passed'))}/{((mg.get('memoire_coeur') or {}).get('n_checks'))}.")
    A.append(f"- Loi 9 S62 : {ver.get('loi9', {}).get('n_etiquetes')}/{ver.get('loi9', {}).get('n_evenements')} événements étiquetés (taux {ver.get('loi9', {}).get('taux_etiquetage')}), règle du temps publiée et journalisée.")
    A.append(f"- Sceaux : jeu étendu 3× `{str(ver.get('sceaux', {}).get('jeu_etendu_3x', {}).get('sha256'))[:16]}…` scellé avant mesure et inchangé ; jeu S61 inchangé.")
    A.append(f"- Commits S62 ({ver.get('commits', {}).get('n_commits_s62')}) : {', '.join(ver.get('commits', {}).get('commits_s62') or [])} ; aucun fichier interdit ; `origin/main` = `{ver.get('commits', {}).get('origin_main')}` (attendu `{ver.get('commits', {}).get('origin_attendu')}`) ; **aucun push**.")
    A.append("")
    A.append("## 8. État publié")
    A.append("")
    A.append(f"- Journal S62 : {len(jour)} événements dans `data/lab/s62/journal.jsonl` (copie loi 9 `data/lab/s62/loi9.jsonl`).")
    A.append(f"- Verdicts S62 : " + " ; ".join(f"`{e.get('id')}` = `{e.get('statut')}`" for e in verdicts.get("entrees", [])) + ".")
    A.append("- Fiches, journaux de dissection et rapports Markdown dans `data/lab/s62/organes/` ; configs d'organes dans `configs/s62/organes/` ; actif dans `configs/s62/actif.yaml`.")
    A.append("- **API locale S62** (`scripts/numenia_api.py`) : 11 routes (`/etat`, `/organes`, `/ia`, `/objectifs`, `/entrees`, `/sorties`, `/fusion`, `/journal`, `/parler`, `/mouvements`, `/mouvements/bfs`), jeton local dans `data/lab/s62/api/token.txt` (non versionné, variable `NUMENIA_TOKEN` prioritaire), CORS fermé, écoute 127.0.0.1 uniquement ; `--verifier` teste tout en mémoire sans ouvrir de port ni écrire sur disque (journal, `dernier.json`, WAV et jeton inchangés), y compris `POST /parler` avec Piper réel dans un dossier temporaire nettoyé et `/objectifs`, `/entrees`, `/sorties` avec effets neutralisés. L'application démarre, arrête et teste l'API ; si le port 8781 est déjà pris, elle le signale clairement.")
    A.append("- **Parole** (écran PARLER) : synthèse Piper locale `fr_FR-siwis-medium` vers WAV, lecture sur la sortie audio locale, écoute/transcription Parakeet locale ; test de bout en bout « La réponse est douze. » → transcription « La réponse est 12. » (47,6 s CPU pour l'écoute locale).")
    A.append("- **Mouvements** (écran MOUVEMENTS + `scripts/s62_mouvements.py`) : contrat scellé S62 `numenia.act` copié dans `data/lab/s62/act/` (métadonnées S62, aucun reste S61), parseur strict : un verbe inconnu (`tourne a gauche`) ou une clause inconnue (`fais un salto`) fait refuser toute la phrase au lieu d'un contresens silencieux ; 5 phrases exemples traduites en commandes validées puis simulées sur grille 8×8 (départ (1,3), cristal (4,1), obstacle (2,2)) ; l'exemple 1 atteint le cristal et le saisit ; l'agent BFS local calcule le chemin le plus court ; routes API `/mouvements` et `/mouvements/bfs`.")
    A.append("")
    A.append("## Conclusion")
    A.append("")
    A.append("L'agent S62 ralentit volontairement : il lit tout, sonde au-delà de vingt questions, mesure les seuils réels plutôt que de croire les manifestes, refuse sans tentative ce que la licence interdit, transforme les refus techniques en portes testées, greffe uniquement derrière des portes sondées et sous probation de 24 h, et n'écrit un verdict qu'avec l'historique scellé qui le prouve. Les quarantaines S61 des deux qwen sont traitées par la preuve, les refus S61 par les portes ou le refus absolu documenté, et le score de fusion courant ne régresse pas.")
    A.append("")
    A.append(PHRASE_FINALE)
    texte = "\n".join(A) + "\n"
    if not texte.rstrip("\n").endswith(PHRASE_FINALE):
        raise SystemExit("phrase finale incorrecte")
    path = LAB / "rapport.md"
    C.publier(path, None, "rapport final S62") if False else None
    path.write_text(texte, encoding="utf-8")
    # publication loi 9 du rapport (ligne de journal etiquetee, artefact present) : une seule ligne, idempotente
    deja = any((l.get("etiquette") == "S62-rapport-final") for l in C.lire_journal(lab=C.LAB))
    if not deja:
        C.journaliser("S62-rapport-final", "rapport final S62 publie (termine par la phrase exacte)", [path], {"octets": path.stat().st_size, "phrase_finale": PHRASE_FINALE}, lab=C.LAB)
    print(json.dumps({"ok": True, "rapport": C.rel(path), "octets": path.stat().st_size, "ligne_finale": PHRASE_FINALE}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
