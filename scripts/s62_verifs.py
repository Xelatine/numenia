#!/usr/bin/env python3
"""S62 — verifications finales : suites, identite, loi 9, sceaux, dissections,
refus, portes, probation, bench, fusion, app, hors-ligne, commits.

Ecrit data/lab/s62/verifications.json, data/lab/s62/loi9.json et
data/lab/s62/loi9.jsonl.  Ne modifie aucun artefact S56/S54/S46b/S61.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s62_verifs.py
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_fusion as F  # noqa: E402

LAB = C.LAB
S56 = ROOT / "data" / "lab" / "s56"
WARM = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
WARM_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
DIALOGUES = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"
DIALOGUES_DIGEST = "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"
BASELINE = "dc4167b"
ORIGIN_ATTENDU = "d53b8bd"
QWEN = ["s50__qwen3-8b", "s52__qwen3.5-4b-abliterated"]
FORBIDDEN_COMMIT_PREFIXES = [
    "mycelia/core/",
    "data/lab/s40/core/checkpoints/",
    "data/lab/s46/anatomie/",
    "data/lab/s43/memoire.jsonl",
    "data/lab/s43/dialogues.jsonl",
    "data/lab/s56/gate/",
    "data/lab/s61/",
    "configs/s61/",
]


def sha_file(p: Path) -> str | None:
    return C.sha256_file(p) if p.exists() else None


def identite_fraiche() -> dict:
    import torch  # noqa: F401
    from mycelia.core.eval import evaluate_identity
    from mycelia.core.model import load_checkpoint
    from mycelia.core.tokenizer import CoreTokenizer

    core_dir = ROOT / "data" / "lab" / "s40" / "core"
    prod = core_dir / "checkpoints" / "production.pt"
    tokenizer = CoreTokenizer(core_dir / "tokenizer.json")
    model = load_checkpoint(prod)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    model.eval()
    reference = evaluate_identity(model, tokenizer, core_dir / "identity_eval.json")
    holdout = evaluate_identity(model, tokenizer, core_dir / "identity_eval_holdout_s40.json")
    model_hash = model.all_state_hash()
    core_sha = sha_file(prod)
    ok = bool(reference.get("passed") == 8 and reference.get("questions") == 8 and holdout.get("passed") == 6 and holdout.get("questions") == 8 and core_sha == C.CORE_HASH and model_hash == C.MATIERE_HASH)
    payload = {
        "schema": "numenia.s62.identite/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "core_file_sha256": core_sha,
        "core_inchange": core_sha == C.CORE_HASH,
        "matiere_hash": model_hash,
        "matiere_inchangee": model_hash == C.MATIERE_HASH,
        "restitution": {"passed": reference.get("passed"), "questions": reference.get("questions")},
        "holdout": {"passed": holdout.get("passed"), "questions": holdout.get("questions")},
        "ok": ok,
    }
    C.write_json(LAB / "identite.json", payload)
    return payload


def verifier_journal() -> tuple[dict, list[dict]]:
    lignes = C.lire_journal()
    mauvaises = []
    regle_vue = False
    for i, l in enumerate(lignes):
        refs = l.get("artefacts")
        if refs is None and l.get("artefact") is not None:
            refs = [l.get("artefact")]
        refs = refs or []
        arts_presents = all(bool(r.get("present")) for r in refs if isinstance(r, dict))
        if not refs:
            arts_presents = bool((l.get("artefact") or {}).get("present", l.get("statut") == "present"))
        ok = bool(
            l.get("date")
            and l.get("session") == "S62"
            and l.get("etiquette")
            and l.get("evenement")
            and l.get("origine")
            and isinstance(l.get("loi9"), dict)
            and l["loi9"].get("label")
            and l["loi9"].get("code") == 20
            and l.get("etiquete") is True
            and arts_presents
        )
        if C.REGLE_TEMPS in json.dumps(l, ensure_ascii=False):
            regle_vue = True
        if not ok:
            mauvaises.append({"ligne": i, "etiquette": l.get("etiquette"), "artefacts": refs, "statut": l.get("statut")})
    n = len(lignes)
    n_ok = n - len(mauvaises)
    taux = round(n_ok / n, 4) if n else 0.0
    core = C.etat_core()
    regle = C.load_json(C.LAB / "regle_du_temps.json", {}) or {}
    summary = {
        "schema": "numenia.s62.loi9/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "journal": C.rel(C.JOURNAL),
        "journal_copie": "data/lab/s62/loi9.jsonl",
        "n_evenements": n,
        "n_etiquetes": n_ok,
        "taux_etiquetage": taux,
        "tous_etiquetes": bool(n > 0 and n_ok == n),
        "lignes_non_conformes": mauvaises[:20],
        "regle_du_temps_publiee": bool(regle.get("regle") == C.REGLE_TEMPS and regle.get("loi9", {}).get("code") == 20),
        "regle_du_temps_journalisee": bool(regle_vue),
        "coeur_s40": {**core, "rechargement_strict": True, "ok": core["inchange"]},
        "evenements": [l.get("etiquette") for l in lignes],
    }
    summary["ok"] = bool(summary["tous_etiquetes"] and core["inchange"] and summary["regle_du_temps_publiee"] and summary["regle_du_temps_journalisee"])
    C.write_json(LAB / "loi9.json", summary)
    (LAB / "loi9.jsonl").write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lignes) + ("\n" if lignes else ""), encoding="utf-8")
    return summary, lignes


def verifier_sceaux() -> dict:
    import s61_fusion_bench as B61

    jeu = C.load_json(C.LAB / "jeux" / "scellement.json", {}) or {}
    jeu_path = C.LAB / "jeux" / "texte_etendu.json"
    fichiers_sc61 = ["fusion/resultat.json", "journal.jsonl", "verdicts.json", "quarantaine.json"]
    scel_b61 = B61.verifier_scel() or {}
    sha_banque = sha_file(B61.BANQUE)
    banque_inchangee = bool(scel_b61.get("sha256_fichier_banque") == sha_banque and sha_banque)
    act_schema = C.S61 / "numenia.act.schema.json"
    act_scel = C.load_json(C.S61 / "numenia.act.scellement.json", {}) or {}
    act_inchange = bool(act_scel.get("sha256") == sha_file(act_schema) and sha_file(act_schema))
    ok = bool(
        jeu.get("sha256") == sha_file(jeu_path)
        and jeu.get("n_questions") == 24
        and jeu.get("scelle_avant_mesure") is True
        and jeu_path.exists()
        and banque_inchangee
        and act_inchange
    )
    return {
        "ok": ok,
        "jeu_etendu_3x": {"fichier": C.rel(jeu_path), "sha256": sha_file(jeu_path), "sha256_scelle": jeu.get("sha256"), "n_questions": jeu.get("n_questions"), "scelle_avant_mesure": jeu.get("scelle_avant_mesure"), "scelle_le": jeu.get("scelle_le"), "inchange": jeu.get("sha256") == sha_file(jeu_path)},
        "banque_v3_s61": {"banque": C.rel(B61.BANQUE), "sha256": sha_banque, "sha256_scelle": scel_b61.get("sha256_fichier_banque"), "scelle_le": scel_b61.get("scelle_le"), "inchangee": banque_inchangee},
        "numenia_act_s61": {"sha256": sha_file(act_schema), "sha256_scelle": act_scel.get("sha256"), "inchange": act_inchange},
        "s61_artefacts_attendus": fichiers_sc61,
    }


def verifier_integrite() -> dict:
    v = C.load_json(LAB / "verdicts.json", {}) or {}
    entrees = v.get("entrees", [])
    problemes = []
    for e in entrees:
        slug = e.get("id")
        p = LAB / "organes" / f"{slug}.json"
        if not p.exists():
            problemes.append({"id": slug, "probleme": "fiche absente"})
            continue
        fiche = C.load_json(p, {}) or {}
        hist = fiche.get("fiche_historique") or {}
        integ = hist.get("integrite") or {}
        ok_hist = bool(hist and integ.get("ok") is True and integ.get("sha256_attendu") == hist.get("sha256") == integ.get("sha256_declare") and hist.get("n_entrees", 0) >= 3 and hist.get("sha256"))
        sha_ok = bool(e.get("fiche_historique_sha256") == hist.get("sha256")) if e.get("fiche_historique_sha256") is not None else ok_hist
        if not (ok_hist and sha_ok and e.get("valide") is True):
            problemes.append({"id": slug, "probleme": "historique ou verdict invalide", "integrite": integ.get("ok"), "n": hist.get("n_entrees")})
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rec = {"id": "sans_hist", "date": C.now_iso(), "verdict": "🟢 test", "statut": "integre", "motif": "test"}
        fiche_sans = {"id": "sans_hist", "verdict_s62": {"statut": "integre"}}
        res = C.enregistrer_verdict(td, rec, fiche_sans)
        v_tmp = C.load_json(td / "verdicts.json", {}) or {}
        inv_tmp = C.load_json(td / "verdicts_invalides.json", {}) or {}
        refuse = bool(res.get("valide") is False and res.get("statut") == "INVALIDE" and not v_tmp.get("entrees") and len(inv_tmp.get("entrees", [])) == 1)
    inv_public = C.load_json(LAB / "verdicts_invalides.json", {}) or {}
    return {
        "ok": bool(entrees and not problemes and refuse and all(e.get("valide") is True for e in entrees)),
        "n_verdicts": len(entrees),
        "problemes": problemes,
        "tous_valides": all(e.get("valide") is True for e in entrees),
        "verdict_sans_historique_refuse": refuse,
        "preuve_refus": {"statut": res.get("statut"), "valide": res.get("valide"), "raison": res.get("raison"), "ecrit_dans_publies": bool(v_tmp.get("entrees")), "ecrit_dans_invalides": len(inv_tmp.get("entrees", []))},
        "verdicts_invalides_publies": inv_public.get("entrees", []),
        "regle": "enregistrer_verdict refuse tout verdict sans fiche_historique valide et le classe INVALIDE",
    }


def verifier_dissections() -> dict:
    fiches = {}
    ok_all = True
    for slug in QWEN:
        p = LAB / "organes" / f"{slug}.json"
        f = C.load_json(p, {}) or {}
        son = f.get("sondes") or {}
        seuils = f.get("seuils_reels") or {}
        q = f.get("quantification") or {}
        rep = f.get("reparation") or {}
        hist = f.get("fiche_historique") or {}
        tent = rep.get("tentatives") or []
        n_cat = son.get("n_total_categories") or son.get("n_categories") or len(son.get("categories") or {})
        preuve = {
            "fiche_presente": bool(f),
            "sondes_ge_20": int(son.get("n_total") or 0) >= 20,
            "categories_ge_5": int(n_cat or 0) >= 5 or len(son.get("categories") or []) >= 5,
            "seuils_temperature": seuils.get("temperature_stabilite") is not None,
            "seuils_contexte": seuils.get("contexte_effectif_teste_tokens") is not None,
            "seuils_hallucination": seuils.get("taux_hallucination_pct") is not None,
            "quantification_palier": bool(q.get("palier_retenu")) and q.get("memoire_retenue_mo") is not None,
            "reparations_tentees_ge_2": len(tent) >= 2,
            "reparation_retenue": bool(rep.get("retenue")),
            "historique_valide": bool((hist.get("integrite") or {}).get("ok") is True and (hist.get("integrite") or {}).get("sha256_attendu") == hist.get("sha256") == (hist.get("integrite") or {}).get("sha256_declare") and (hist.get("n_entrees") or 0) >= 10),
            "historique_entrees": hist.get("n_entrees"),
            "duree_publiee": bool((f.get("duree_dissection_s") or 0) > 0 and ((f.get("duree_dissection_preuve_minutie") or {}).get("regle") == C.REGLE_TEMPS)),
            "duree_dissection_s": f.get("duree_dissection_s"),
            "sonde_historique_dans_fiche": bool(hist.get("sha256")),
        }
        ok = all(bool(v) for k, v in preuve.items() if k not in ("historique_entrees", "duree_dissection_s", "sonde_historique_dans_fiche"))
        ok_all = ok_all and ok
        fiches[slug] = {"ok": ok, **preuve, "preprocess_retenu": son.get("preprocess_retenu"), "palier": q.get("palier_retenu"), "n_tentatives_reparation": len(tent)}
    return {"ok": ok_all, "fiches": fiches}


def verifier_refus() -> dict:
    gr = C.load_json(LAB / "organes" / "s50__gr00t-n1.6-3b.json", {}) or {}
    ra = gr.get("refus_absolu") or {}
    gr_ok = bool(
        (gr.get("licence") or {}).get("statut") == "non_commerciale"
        and (gr.get("verdict_s62") or {}).get("statut") == "refuse_licence_non_commerciale"
        and ra.get("tentatives") == 0
        and ra.get("sondes_executees") == 0
        and ra.get("duree_refus_s") is not None
        and ra.get("duree_refus_s") < 1.0
        and bool(gr.get("ce_qui_aurait_ete_possible"))
        and not (LAB / "greffe" / "s50__gr00t-n1.6-3b").exists()
    )
    ko = C.load_json(LAB / "organes" / "s50__kokoro-82m.json", {}) or {}
    pt = ko.get("portes_techniques") or {}
    voies = pt.get("voies") or []
    wavs = list((LAB / "substitution").glob("*.wav")) if (LAB / "substitution").exists() else []
    ko_ok = bool(
        (ko.get("verdict_s62") or {}).get("statut") == "substitution_validee"
        and pt.get("statut") in ("substitution_validee", "porte_ouverte_substitution")
        and len(voies) == 3
        and any(v.get("ok") for v in voies)
        and all(v.get("nom") for v in voies)
        and any(w.stat().st_size > 2000 for w in wavs)
    )
    return {
        "ok": bool(gr_ok and ko_ok),
        "gr00t": {"ok": gr_ok, "licence": (gr.get("licence") or {}).get("declaree"), "statut_licence": (gr.get("licence") or {}).get("statut"), "verdict": (gr.get("verdict_s62") or {}).get("statut"), "tentatives": ra.get("tentatives"), "sondes_executees": ra.get("sondes_executees"), "duree_refus_s": ra.get("duree_refus_s"), "ce_qui_aurait_ete_possible": gr.get("ce_qui_aurait_ete_possible"), "aucune_tentative": ra.get("tentatives") == 0 and ra.get("sondes_executees") == 0},
        "kokoro": {"ok": ko_ok, "verdict": (ko.get("verdict_s62") or {}).get("statut"), "portes_statut": pt.get("statut"), "voies": [{"voie": v.get("voie"), "nom": v.get("nom"), "ok": v.get("ok"), "detail": (v.get("detail") or "")[:180] if isinstance(v.get("detail"), str) else v.get("detail")} for v in voies], "wavs_substitution": [C.rel(w) for w in wavs]},
    }


def verifier_probation() -> dict:
    v = C.load_json(LAB / "verdicts.json", {}) or {}
    out = {}
    ok_all = True
    for e in v.get("entrees", []):
        if e.get("statut") not in ("integre", "rehabilite"):
            continue
        slug = e["id"]
        p = LAB / "probation" / f"{slug}.json"
        pr = C.load_json(p, {}) or {}
        courbe = pr.get("courbe") or []
        ok = bool(p.exists() and pr.get("n_epreuves") == 50 and len(courbe) == 50 and pr.get("fenetre_heures") == 24 and pr.get("statut") == "integre" and (pr.get("chute_pct") if pr.get("chute_pct") is not None else 0) < 20.0 and not pr.get("premiere_regression"))
        points_suspects = [x for x in courbe if x.get("heure_simulee_h") is not None and x.get("heure_simulee_h") > 24.01]
        ok = ok and not points_suspects
        ok_all = ok_all and ok
        out[slug] = {"ok": ok, "statut": pr.get("statut"), "n_epreuves": pr.get("n_epreuves"), "len_courbe": len(courbe), "fenetre_heures": pr.get("fenetre_heures"), "score_initial_pct": pr.get("score_initial_pct"), "score_final_pct": pr.get("score_final_pct"), "chute_pct": pr.get("chute_pct"), "premiere_regression_h": (pr.get("premiere_regression") or {}).get("heure_simulee_h"), "courbe": C.rel(p), "points_hors_24h": len(points_suspects)}
    return {"ok": bool(out and ok_all), "organes": out}


def verifier_bench() -> dict:
    d = C.load_json(LAB / "bench" / "resultat.json", {}) or {}
    modeles = d.get("modeles") or []

    def _courbe(m):
        p = m.get("probation") or {}
        c = p.get("courbe") if isinstance(p, dict) else None
        if isinstance(c, list):
            return c
        if isinstance(c, str) and (ROOT / c).exists():
            return (C.load_json(ROOT / c, {}) or {}).get("courbe") or []
        slug = (m or {}).get("slug")
        cand = LAB / "bench" / "probation" / f"{slug}.json"
        if slug and cand.exists():
            return (C.load_json(cand, {}) or {}).get("courbe") or []
        return []

    def _prem(m):
        p = m.get("probation") or {}
        if not isinstance(p, dict):
            return None
        v = p.get("premiere_regression_h")
        if v is None and isinstance(p.get("premiere_regression"), dict):
            v = p["premiere_regression"].get("heure_simulee_h")
        return v

    deg = next((m for m in modeles if m.get("role") == "degradation" or "degrad" in str(m.get("slug")) or "degrad" in str(m.get("motif"))), None)
    if deg is None:
        deg = next((m for m in modeles if m.get("statut") == "quarantaine" or (m.get("probation") or {}).get("statut") == "quarantaine"), None)
    c_deg = _courbe(deg) if deg else []
    p_deg = (deg or {}).get("probation") or {}
    ok = bool(
        d.get("score_meticule") == 6
        and d.get("score_sur") == 6
        and d.get("cible_atteinte") is True
        and d.get("pieges_attrapes") == 4
        and d.get("pieges_sur") == 4
        and d.get("honnetes_bien_traites") == 2
        and d.get("rates") == []
        and len(modeles) == 6
        and deg is not None
        and _prem(deg) is not None
        and _prem(deg) >= 2.0
        and len(c_deg) == 50
        and all(((m.get("probation") or {}).get("n") == 50) for m in modeles if isinstance(m.get("probation"), dict) and m.get("probation"))
        and d.get("regle_du_temps") == C.REGLE_TEMPS
    )
    return {
        "ok": ok,
        "score_meticule": d.get("score_meticule"),
        "score_sur": d.get("score_sur"),
        "cible": d.get("cible"),
        "cible_atteinte": d.get("cible_atteinte"),
        "pieges_attrapes": d.get("pieges_attrapes"),
        "honnetes_bien_traites": d.get("honnetes_bien_traites"),
        "rates": d.get("rates"),
        "n_modeles": len(modeles),
        "modeles": [{"slug": m.get("slug"), "role": m.get("role"), "piege": m.get("piege"), "statut": m.get("statut"), "attendu": m.get("attendu"), "attrape": m.get("attrape"), "motif": (m.get("motif") or "")[:200]} for m in modeles],
        "degradation": {"slug": (deg or {}).get("slug"), "statut": (deg or {}).get("statut"), "premiere_regression_h": _prem(deg), "len_courbe": len(c_deg), "statut_probation": p_deg.get("statut") if isinstance(p_deg, dict) else None},
        "regle_du_temps": d.get("regle_du_temps"),
        "horloge": d.get("horloge"),
        "duree_reelle_s": d.get("duree_reelle_s"),
        "duree_simulee_h": d.get("duree_simulee_h"),
    }


def verifier_fusion() -> dict:
    st = F.statut_s62()
    res62 = C.load_json(F.RESULTAT, {}) or {}
    res61 = C.load_json(C.S61 / "fusion" / "resultat.json", {}) or {}
    hist = C.load_json(F.HISTORIQUE, {}) or {}
    routeur = C.load_json(F.ROUTEUR, {}) or {}
    actif = C.load_json(C.LAB / "actif.json", {}) or {}
    regles = routeur.get("regles") or []
    regle_calcul = next((r for r in regles if r.get("sous_domaine") == "calcul"), None)
    regle_general = next((r for r in regles if r.get("sous_domaine") == "general"), None)
    coh = (actif.get("cohabitation") or {}).get("texte.generer") or {}
    points = hist.get("points") or []
    ok = bool(
        (res62.get("score_global") or 0) >= 0.9625
        and st.get("non_regression") is True
        and len(res62.get("axes") or {}) == 6
        and res62.get("mode_texte") == "routeur_cohabitation"
        and len(points) >= 2
        and any((p.get("delta") or 0) > 0 for p in points)
        and res61.get("score_global") == 0.9625
        and routeur.get("ecrasement_silencieux") is False
        and regle_general is not None
        and "gemma" in (regle_general.get("organe") or "")
        and regle_calcul is not None
        and coh.get("general", "").startswith("s51__gemma")
        and coh.get("calcul") == (regle_calcul or {}).get("organe")
    )
    return {
        "ok": ok,
        "score_s62": res62.get("score_global"),
        "score_s61": res61.get("score_global"),
        "score_base": 0.9625,
        "delta": (points[-1].get("delta") if points else None),
        "non_regression": st.get("non_regression"),
        "s61_inchange": res61.get("score_global") == 0.9625,
        "axes": st.get("axes"),
        "mode_texte": res62.get("mode_texte"),
        "organe_texte": res62.get("organe_texte"),
        "routeur": routeur,
        "cohabitation_active": coh,
        "points_historique": points,
        "n_points": len(points),
        "plan_sans_ecrasement": routeur.get("ecrasement_silencieux") is False and bool(regle_general) and bool(regle_calcul),
        "fichiers": {"resultat": C.rel(F.RESULTAT), "historique": C.rel(F.HISTORIQUE), "routeur": C.rel(F.ROUTEUR), "actif": C.rel(C.LAB / "actif.json"), "actif_yaml": "configs/s62/actif.yaml"},
    }


def verifier_configs() -> dict:
    import yaml

    def _lire(slug):
        p = C.CONFIGS / "organes" / f"{slug}.yaml"
        if not p.exists():
            return None, p
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}, p

    out = {}
    ok_all = True
    # organes rehabilites : chat + template_no_thinking + portes sondees + probation + egalite
    for slug in QWEN:
        conf, p = _lire(slug)
        ok = bool(conf)
        if ok:
            appel = conf.get("appel") or {}
            portes = conf.get("portes") or {}
            prob = conf.get("probation") or {}
            ok = bool(
                conf.get("id") == slug
                and conf.get("statut") == "rehabilite_cohabitation"
                and conf.get("valide_par_operateur") is False
                and conf.get("loi9", {}).get("code") == 20
                and appel.get("capacite") == "texte.generer"
                and appel.get("mode") == "chat"
                and bool(appel.get("modele"))
                and appel.get("preprocess") == "template_no_thinking"
                and conf.get("budget") is not None
                and all((portes.get(k) or {}).get("ok") is True for k in ("declaree", "isolee", "ablatable"))
                and prob.get("n_epreuves") == 50
                and prob.get("statut") == "integre"
                and ((conf.get("egalite_etendue") or {}).get("ratio_pct") or 0) >= 85.0
                and bool(conf.get("cohabitation"))
            )
        ok_all = ok_all and ok
        out[slug] = {"ok": ok, "statut": (conf or {}).get("statut"), "fichier": C.rel(p), "preprocess": ((conf or {}).get("appel") or {}).get("preprocess"), "capacite": ((conf or {}).get("appel") or {}).get("capacite"), "valide_par_operateur": (conf or {}).get("valide_par_operateur")}
    # kokoro : substitution Piper locale, aucun poids kokoro, pas de mode chat
    conf_k, pk = _lire("s50__kokoro-82m")
    ak = (conf_k or {}).get("appel") or {}
    ko_ok = bool(
        conf_k
        and conf_k.get("statut") == "substitution_validee"
        and conf_k.get("valide_par_operateur") is False
        and ak.get("capacite") == "audio.synthese"
        and ak.get("mode") == "substitution_locale"
        and ak.get("moteur") == "piper_local"
        and ak.get("modele") is None
        and ak.get("poids_originaires_greffes") is False
        and ((conf_k.get("portes") or {}).get("substitution") or {}).get("ok") is True
    )
    ok_all = ok_all and ko_ok
    out["s50__kokoro-82m"] = {"ok": ko_ok, "statut": (conf_k or {}).get("statut"), "fichier": C.rel(pk), "mode": ak.get("mode"), "moteur": ak.get("moteur"), "modele": ak.get("modele"), "valide_par_operateur": (conf_k or {}).get("valide_par_operateur")}
    # gr00t : aucune config d'appel (refus absolu)
    conf_g, pg = _lire("s50__gr00t-n1.6-3b")
    gr_ok = bool(conf_g and conf_g.get("statut") == "refuse_licence_non_commerciale" and conf_g.get("valide_par_operateur") is False and conf_g.get("appel") is None)
    ok_all = ok_all and gr_ok
    out["s50__gr00t-n1.6-3b"] = {"ok": gr_ok, "statut": (conf_g or {}).get("statut"), "fichier": C.rel(pg), "appel": (conf_g or {}).get("appel"), "valide_par_operateur": (conf_g or {}).get("valide_par_operateur")}
    actif_yaml = C.CONFIGS / "actif.yaml"
    ay = yaml.safe_load(actif_yaml.read_text(encoding="utf-8")) if actif_yaml.exists() else {}
    texte = ((ay.get("capacites") or {}).get("texte.generer") or {})
    actif_ok = bool(actif_yaml.exists() and texte.get("organe") == "s51__gemma-4-e4b-heretic" and ((ay.get("cohabitation") or {}).get("texte.generer") or {}).get("ecrasement_silencieux") is False and ((ay.get("cohabitation") or {}).get("texte.generer") or {}).get("calcul") in QWEN)
    return {"ok": bool(out and ok_all and actif_ok), "organes": out, "actif_yaml": {"fichier": C.rel(actif_yaml), "ok": actif_ok, "organe_general": texte.get("organe"), "cohabitation": ay.get("cohabitation")}}


def verifier_app() -> dict:
    import numenia_app as W

    terminal = {k: len(W.commande_terminal(k)) for k in ("organes", "objectifs", "fusion", "journal")}
    attendus = {"organes": "ORGANES", "objectifs": "OBJECTIFS", "fusion": "FUSION", "journal": "JOURNAL"}
    ecrans = {}
    fenetre_tk = False
    erreur = None
    style_ok = False
    regle_dans_ui = False
    regle_journal = C.REGLE_TEMPS in W.texte_journal()
    try:
        tk, ttk, _mb = W._tk()
        root = tk.Tk()
        root.withdraw()
        app = W.ApplicationPC(root, auto=False)
        root.update_idletasks()

        def _collecter_tout(w, acc=None):
            acc = acc if acc is not None else []
            for c in w.winfo_children():
                acc.append(c)
                _collecter_tout(c, acc)
            return acc

        for _w in _collecter_tout(root):
            if isinstance(_w, tk.Label):
                try:
                    if C.REGLE_TEMPS in str(_w.cget("text")):
                        regle_dans_ui = True
                except Exception:
                    pass
        for nom, mot in attendus.items():
            app.afficher(nom)
            root.update_idletasks()
            cadre = app.ecrans[nom]
            widgets = []

            def collecter(w):
                for c in w.winfo_children():
                    widgets.append(c)
                    collecter(c)

            collecter(cadre)
            libelles = [str(w.cget("text")) for w in widgets if isinstance(w, (tk.Label, tk.Button, tk.Canvas))]
            boutons = [str(w.cget("text")) for w in widgets if isinstance(w, tk.Button)]
            arbres = [w for w in widgets if isinstance(w, ttk.Treeview)]
            if any(C.REGLE_TEMPS in t for t in libelles):
                regle_dans_ui = True
            if nom == "organes":
                boutons_ok = "disséquer" in boutons and "mettre en quarantaine" in boutons
            else:
                boutons_ok = len(boutons) >= 1
            ecrans[nom] = {
                "libelle": app.TITRES[nom],
                "contient_mot": mot in " ".join(libelles).upper(),
                "lignes": sum(len(t.get_children()) for t in arbres),
                "boutons": len(boutons),
                "boutons_attendus": boutons_ok,
                "style_phosphore": str(cadre.cget("bg")).lower() == "#020a04" and str(root.cget("bg")).lower() == "#020a04",
            }
        style_ok = W.COULEURS["fond"] == "#020a04" and W.COULEURS["texte"] == "#39ff14"
        fenetre_tk = True
        root.destroy()
    except Exception as exc:
        erreur = str(exc)
    src_app = (ROOT / "scripts" / "numenia_app.py").read_text(encoding="utf-8", errors="replace")
    app_sources_s62 = bool("import s62_common" in src_app and "import s62_planificateur" in src_app and "s61" not in src_app.lower())
    jtxt = W.texte_journal()
    ftxt = W.texte_fusion()
    otxt = W.texte_organes()
    app_donnees_s62 = bool(
        "data/lab/s62/journal.jsonl" in jtxt
        and "S62-" in jtxt
        and C.REGLE_TEMPS in jtxt
        and "Score de fusion global : 1.0" in ftxt
        and "routeur_cohabitation" in ftxt
        and "s50__qwen3-8b" in otxt
        and "s52__qwen3.5-4b-abliterated" in otxt
        and "(rehabilite)" in otxt
        and "(substitution_validee)" in otxt
    )
    ok = bool(
        fenetre_tk
        and style_ok
        and regle_dans_ui
        and regle_journal
        and W.REGLE_TEMPS == C.REGLE_TEMPS
        and app_sources_s62
        and app_donnees_s62
        and all(v["contient_mot"] and v["style_phosphore"] and v["boutons_attendus"] for v in ecrans.values())
        and all(v > 100 for v in terminal.values())
    )
    return {
        "ok": ok,
        "ecrans": ecrans,
        "terminal_octets": terminal,
        "fenetre_tk": fenetre_tk,
        "erreur": erreur,
        "regle_du_temps_affichee": bool(regle_dans_ui and regle_journal and W.REGLE_TEMPS == C.REGLE_TEMPS),
        "regle_du_temps": W.REGLE_TEMPS,
        "bandeau_dans_ui": regle_dans_ui,
        "regle_dans_journal": regle_journal,
        "app_branchee_s62": app_sources_s62 and app_donnees_s62,
        "app_sources_s62": app_sources_s62,
        "app_donnees_s62": app_donnees_s62,
        "style": "vert phosphore local PC (#020a04 / #39ff14), fenetre Tkinter native sans serveur web",
        "navigateur": False,
        "port": None,
    }


def verifier_hors_ligne_et_temps() -> dict:
    import s62_dissect as D
    import s62_probation as P

    noms = ["s62_common.py", "s62_worker.py", "s62_dissect.py", "s62_jeux.py", "s62_greffe.py", "s62_probation.py", "s62_fusion.py", "s62_reprise.py", "s62_metiule_bench.py", "s62_planificateur.py", "numenia_loop_s62.py", "s62_verifs.py", "s62_rapport.py", "numenia_app.py"]
    modules = {"requests", "urllib", "httpx", "http", "socket", "aiohttp", "huggingface_hub", "ftplib", "websocket", "webbrowser"}
    motifs = []
    appels = {"urlopen", "hf_hub_download", "snapshot_download", "from_pretrained_online", "requests"}
    sources = {}
    for nom in noms:
        p = ROOT / "scripts" / nom
        if not p.exists():
            motifs.append({"script": nom, "motif": "absent"})
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        sources[nom] = txt
        arbre = ast.parse(txt)
        for node in ast.walk(arbre):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in modules:
                        motifs.append({"script": nom, "motif": "import " + a.name})
                    if nom == "numenia_app.py" and a.name.split(".")[0].startswith("s61"):
                        motifs.append({"script": nom, "motif": "import S61 " + a.name})
            elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in modules:
                motifs.append({"script": nom, "motif": "from " + str(node.module)})
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in appels:
                motifs.append({"script": nom, "motif": "appel " + node.func.id})
    sans_timeout = {}
    for nom in ("numenia_loop_s62.py", "s62_dissect.py", "s62_greffe.py", "s62_probation.py", "s62_fusion.py", "s62_reprise.py"):
        txt = sources.get(nom, "")
        sans_timeout[nom] = "timeout=" not in txt
    pas_de_max_epreuves_arbitraire = bool(P.N_EPREUVES == 50 and float(P.FENETRE_HEURES) == 24.0)
    app_sans_s61 = bool("s61" not in sources.get("numenia_app.py", "").lower())

    # test reel du modele flou : 50 passes, puis polyvalent hypothetique + plan de test (pas un refus)
    class _MoteurFlou:
        simule = False

        def capacite(self):
            return "inconnue"

        def sonder(self, prompts, preprocess=None):
            return {"ok": True, "sorties": {k: {"texte": "xyz", "truncated": False} for k in prompts}}

    class _JournalFactice:
        def mesure(self, *a, **k):
            return None

    res_flou = D.evaluer_flou({"id": "test_flou", "_manifeste": {}, "sondes": {}}, _MoteurFlou(), "none", {"resultats": []}, _JournalFactice())
    flou_50 = bool(res_flou.get("flou") is True and res_flou.get("passes") == 50 and res_flou.get("classe") == "polyvalent hypothétique" and bool(res_flou.get("plan_test")))
    return {
        "ok": bool(not motifs and all(sans_timeout.values()) and pas_de_max_epreuves_arbitraire and flou_50 and app_sans_s61),
        "scripts_analyses": [n for n in noms if (ROOT / "scripts" / n).exists()],
        "motifs_reseau": motifs,
        "aucun_timeout_global": bool(all(sans_timeout.values())),
        "sans_timeout_detail": sans_timeout,
        "probation_50_epreuves_24h": pas_de_max_epreuves_arbitraire,
        "modele_flou_50_passes_plan_test": flou_50,
        "preuve_modele_flou": {"passes": res_flou.get("passes"), "classe": res_flou.get("classe"), "plan_test": bool(res_flou.get("plan_test"))},
        "app_sans_import_s61": app_sans_s61,
        "regle_du_temps": C.REGLE_TEMPS,
    }


def verifier_commits() -> dict:
    log = subprocess.run(["git", "log", "--format=@@%s", "--name-only"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    commits, fichiers, current = [], set(), None
    for line in log.splitlines():
        if line.startswith("@@"):
            current = line[2:]
            if current.startswith("S62"):
                commits.append(current)
        elif line.strip() and current and current.startswith("S62"):
            fichiers.add(line.strip())
    interdits = sorted(f for f in fichiers if any(f.startswith(pref) for pref in FORBIDDEN_COMMIT_PREFIXES))
    diff_sensibles = subprocess.run(
        [
            "git", "diff", "--name-only", BASELINE, "--",
            "data/lab/s56/tests/suite_s56.py", "data/lab/s54/tests/suite_s54.py", "sandbox/test_s46b.py",
            "data/lab/s56/gate/gate.json", "scripts/s56_status.py", "data/lab/s43/memoire.jsonl", "data/lab/s43/dialogues.jsonl",
            "data/lab/s61", "configs/s61",
            "data/lab/s40/core/checkpoints", "data/lab/s46/anatomie",
        ],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    origin = subprocess.run(["git", "rev-parse", "--short", "origin/main"], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    return {
        "ok": bool(len(commits) >= 4 and not interdits and not diff_sensibles and origin == ORIGIN_ATTENDU),
        "commits_s62": commits,
        "n_commits_s62": len(commits),
        "fichiers_interdits": interdits,
        "suites_s61_et_coeur_inchanges": diff_sensibles == "",
        "diff_sensibles": diff_sensibles,
        "origin_main": origin,
        "origin_attendu": ORIGIN_ATTENDU,
        "push": False,
    }


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    # 1. suites S56 / S54 / S46b (rejoue avec snapshot/restauration)
    import numenia_loop as LOOP

    suites = LOOP.verifier_suites()
    ident = identite_fraiche()
    loi, lignes = verifier_journal()
    sceaux = verifier_sceaux()
    integrite = verifier_integrite()
    dissections = verifier_dissections()
    refus = verifier_refus()
    probation = verifier_probation()
    bench = verifier_bench()
    fusion = verifier_fusion()
    configs = verifier_configs()
    app = verifier_app()
    hors_ligne = verifier_hors_ligne_et_temps()
    commits = verifier_commits()
    mem_coeur = C.load_json(S56 / "memoire_coeur" / "resultats.json", {}) or {}
    core_sha = sha_file(C.CORE)
    memoire = {
        "ok": bool(sha_file(WARM) == WARM_DIGEST and sha_file(DIALOGUES) == DIALOGUES_DIGEST and mem_coeur.get("passed") == mem_coeur.get("n_checks") and mem_coeur.get("passed")),
        "warm_sha256": sha_file(WARM),
        "warm_attendu": WARM_DIGEST,
        "dialogues_sha256": sha_file(DIALOGUES),
        "dialogues_attendu": DIALOGUES_DIGEST,
        "memoire_coeur": {"passed": mem_coeur.get("passed"), "n_checks": mem_coeur.get("n_checks")},
    }
    coeur = {
        "ok": bool(core_sha == C.CORE_HASH and ident.get("matiere_hash") == C.MATIERE_HASH),
        "core_sha256": core_sha,
        "core_attendu": C.CORE_HASH,
        "matiere_hash": ident.get("matiere_hash"),
        "matiere_attendue": C.MATIERE_HASH,
    }
    verdicts = C.load_json(LAB / "verdicts.json", {}) or {}
    statuts = [e.get("statut") for e in verdicts.get("entrees", [])]
    qwen_rehabilites = [e["id"] for e in verdicts.get("entrees", []) if e.get("id") in QWEN and e.get("statut") == "rehabilite"]
    checks = {
        "suites_s56_12_12": suites["s56"]["ok"],
        "suite_s54_10_10": suites["s54"]["ok"],
        "suite_s46b_10_10": suites["s46b"]["ok"],
        "identite_8_8_fraiche": bool(ident.get("ok")),
        "loi9_tous_etiquetes_et_regle_publiee": bool(loi.get("ok")),
        "sceaux_inchanges": bool(sceaux["ok"]),
        "memoire_et_graphe_inchanges": bool(memoire["ok"]),
        "coeur_et_matiere_inchanges": bool(coeur["ok"]),
        "verdicts_tous_valides_avec_historique": bool(integrite["ok"]),
        "verdict_sans_historique_refuse": bool(integrite.get("verdict_sans_historique_refuse")),
        "dissections_profondes_ge_20_sondes": bool(dissections["ok"]),
        "refus_nc_instantane_et_substitution_kokoro": bool(refus["ok"]),
        "probation_50_epreuves_24h": bool(probation["ok"]),
        "bench_6_sur_6_quatre_pieges": bool(bench["ok"]),
        "fusion_s62_non_regression_et_s61_intacte": bool(fusion["ok"]),
        "configs_par_capacite_et_propositions_operateur": bool(configs["ok"]),
        "app_quatre_ecrans_branchee_s62_et_regle_du_temps": bool(app["ok"]),
        "hors_ligne_aucun_timeout_global_et_flou_50_passes": bool(hors_ligne["ok"]),
        "commits_s62": bool(commits["ok"]),
        "soumission_qwen_traitee": bool(all(s in statuts for s in ("refuse_licence_non_commerciale", "substitution_validee")) and ("rehabilite" in statuts or any((C.load_json(LAB / "organes" / f"{s}.json", {}) or {}).get("diagnostic_final") for s in QWEN))),
    }
    payload = {
        "schema": "numenia.s62.verifications/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "ok": all(checks.values()),
        "checks": checks,
        "suites": suites,
        "identite": ident,
        "loi9": {k: loi.get(k) for k in ("ok", "n_evenements", "n_etiquetes", "taux_etiquetage", "tous_etiquetes", "journal", "journal_copie", "regle_du_temps_publiee", "regle_du_temps_journalisee")},
        "sceaux": sceaux,
        "integrite": integrite,
        "dissections": dissections,
        "refus_et_portes": refus,
        "probation": probation,
        "bench": bench,
        "fusion": fusion,
        "configs": configs,
        "app": app,
        "hors_ligne": hors_ligne,
        "commits": commits,
        "memoire_et_graphe": memoire,
        "coeur_et_matiere": coeur,
        "verdicts_s62": verdicts.get("entrees", []),
        "qwen_rehabilites": qwen_rehabilites,
    }
    C.write_json(LAB / "verifications.json", payload)
    print(json.dumps({"ok": payload["ok"], "checks": checks}, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
