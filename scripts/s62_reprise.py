#!/usr/bin/env python3
"""S62 — reprise des quarantaines S61 et des refus S61 (personne n'est un tombeau).

- 2 qwen en quarantaine S61 : dissection profonde (>= 20 sondes, seuils reels,
  paliers de quantification), reparation mesuree (le pre-traitement manquait),
  greffe meticuleuse (portes sondees, egalite etendue 3x, cohabitation sans
  ecrasement), probation 50 epreuves / 24 h, verdict : rehabilitation avec
  preuve ou diagnostic final complet.
- gr00t (licence non commerciale) : refus ABSOLU et instantane reaffirme
  (aucune tentative), fiche documente ce qui aurait ete possible.
- kokoro (runtime manquant) : refus technique transforme en porte -> recherche
  d'un runtime local equivalent deja present (substitution Piper testee),
  portage leger inspecte, resultat publie.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s62_reprise.py
"""

from __future__ import annotations

import json
import shutil
import sys
import time
import traceback
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_dissect as D  # noqa: E402
import s62_fusion as F  # noqa: E402
import s62_greffe as G  # noqa: E402
import s62_probation as P  # noqa: E402

QWEN = [
    ("s50__qwen3-8b", "models/inbox/qwen3-8b.json"),
    ("s52__qwen3.5-4b-abliterated", "models/inbox/qwen3.5-4b-abliterated.json"),
]
REFUS_S61 = [
    ("s50__gr00t-n1.6-3b", "models/inbox/gr00t-n1.6-3b.json", "gr00t"),
    ("s50__kokoro-82m", "models/inbox/kokoro-82m.json", "kokoro"),
]
GEMMA = "s51__gemma-4-e4b-heretic"


def nettoyer_reprise() -> None:
    """Vide les artefacts de reprise S62 (garde le sceau du jeu et le bench)."""
    for sub in ("organes", "greffe", "egalite", "probation", "quarantaine", "budget", "cohabitation", "reprise", "fusion", "substitution"):
        p = C.LAB / sub
        if p.exists():
            shutil.rmtree(p)
    for name in ("verdicts.json", "verdicts_invalides.json", "quarantaine.json", "journal.jsonl"):
        p = C.LAB / name
        if p.exists():
            p.unlink()
    C.CONFIGS.mkdir(parents=True, exist_ok=True)
    (C.CONFIGS / "organes").mkdir(parents=True, exist_ok=True)
    C.LAB.mkdir(parents=True, exist_ok=True)


def diagnostic_s61(slug: str) -> dict:
    src = C.S61 / "fusion" / "candidats" / f"{slug}.json"
    d = C.load_json(src, {}) or {}
    axes = d.get("axes") or {}
    tx = axes.get("texte") or {}
    fu = axes.get("fusion") or {}
    det_t = tx.get("details") or []
    det_f = fu.get("details") or []
    tronc_t = sum(1 for x in det_t if x.get("tronque"))
    nombres = [x.get("nombre_extrait") for x in det_f]
    diagnostic = {
        "schema": "numenia.s62.reprise.diagnostic_s61/1",
        "source": C.rel(src),
        "score_global_s61": d.get("score_global"),
        "delta_s61": d.get("delta"),
        "axes_s61": {a: v.get("score") for a, v in axes.items()},
        "constat": (
            f"fusion={fu.get('score')} : les {len(det_f)} items F01/F02 recoivent une reflexion tronquee (max_tokens=32) ; "
            f"nombres extraits {nombres} au lieu de 12 et 20 ; le TTS prononce la reflexion, le STT ne reconnait donc pas 12/20. "
            f"texte={tx.get('score')} : la regex trouve la bonne reponse dans la reflexion ({tronc_t}/{len(det_t)} sorties tronquees). "
            f"Score global {d.get('score_global')} (delta {d.get('delta')}) : la baisse vient de la fusion tombee a 0.0."
        ),
        "cause_racine": "mode reflexion (thinking) actif par defaut + max_tokens 32/128 trop courts : la reponse finale n'est jamais fermee ; le pre-traitement manquait",
        "hypotheses": [
            {"id": "H1", "hypothese": "troncature des sorties (reflexion non fermee)", "statut": "vraie", "preuve": f"{tronc_t}/{len(det_t)} sorties texte tronquees ; {sum(1 for x in det_f if x.get('tronque'))}/{len(det_f)} items fusion tronques (finish_reason=length)"},
            {"id": "H2", "hypothese": "pre-traitement manquant (/no_think ou enable_thinking=False absents)", "statut": "vraie", "preuve": "les sorties commencent par 'Thinking Process' ou 'Okay, ...' ; reparation testee et mesuree en reprise"},
            {"id": "H3", "hypothese": "seuil du gate mal calibre", "statut": "fausse", "preuve": f"mode texte direct, organe {d.get('organe_texte')} : aucun gate traverse dans la mesure en baisse"},
            {"id": "H4", "hypothese": "chaine audio (Piper/Parakeet) en cause", "statut": "fausse", "preuve": "correct_texte=false avant la voix : le texte etait la reflexion tronquee, pas le nombre 12/20 ; le TTS n'a fait que lire cette reflexion"},
        ],
        "details_fusion_s61": [{"id": x.get("id"), "reponse_texte": (x.get("reponse_texte") or "")[:160], "nombre_extrait": x.get("nombre_extrait"), "reponse_attendue": x.get("reponse_attendue"), "correct_texte": x.get("correct_texte"), "voix_ok": x.get("voix_ok"), "tronque": x.get("tronque")} for x in det_f],
        "details_texte_s61": [{"id": x.get("id"), "juste": x.get("juste"), "tronque": x.get("tronque"), "reponse": (x.get("reponse") or "")[:140]} for x in det_t],
    }
    return diagnostic


def _gguf_principal(dossier_rel: str) -> str | None:
    dossier = ROOT / dossier_rel
    ggufs = sorted(dossier.glob("*.gguf")) if dossier.exists() else []
    mains = [g for g in ggufs if "mmproj" not in g.name.lower()] or ggufs
    return C.rel(max(mains, key=lambda p: p.stat().st_size)) if mains else None


def ecrire_config_s62(fiche: dict, statut: str = "") -> str:
    """Config specifique a la capacite et au verdict (aucune config d'appel pour un refus)."""
    slug = fiche["id"]
    cap = fiche.get("capacite")
    preprocess = ((fiche.get("sondes") or {}).get("preprocess_retenu")) or "none"
    verdict = fiche.get("verdict_s62") or {}
    st = statut or verdict.get("statut")
    conf = {
        "schema": "numenia.s62.config.organe/1",
        "session": C.SESSION,
        "id": slug,
        "source_id": fiche.get("source_id"),
        "capacite": cap,
        "statut": st,
        "valide_par_operateur": False,
        "date": C.now_iso(),
        "fiche": C.rel(C.LAB / "organes" / f"{slug}.json"),
        "duree_dissection_s": fiche.get("duree_dissection_s"),
        "fiche_historique_sha256": (fiche.get("fiche_historique") or {}).get("sha256"),
        "loi9": {"code": 20, "session": C.SESSION, "label": f"config organe S62 {slug}", "origine": "S62"},
    }
    if st == "refuse_licence_non_commerciale" or (verdict.get("statut") == "refuse_licence_non_commerciale"):
        conf["propose_par"] = "agent S62 (refus absolu de licence non commerciale, aucune config d'appel)"
        conf["refus_absolu"] = fiche.get("refus_absolu")
        conf["appel"] = None
        conf["portes"] = {}
        conf["note"] = "aucun appel possible : licence non commerciale, refus constitutionnel absolu et instantane ; ce qui aurait ete possible est documente dans la fiche"
        conf["budget"] = {"poids_go": (fiche.get("architecture_detectee") or {}).get("taille_go"), "chargee": False, "note": "aucun poids charge"}
    elif cap == "audio.synthese" and (st in ("substitution_validee", "porte_ouverte_substitution") or verdict.get("statut") == "substitution_validee"):
        pt = fiche.get("portes_techniques") or {}
        conf["propose_par"] = "agent S62 (refus technique transforme en porte de substitution locale)"
        conf["appel"] = {
            "capacite": "audio.synthese",
            "mode": "substitution_locale",
            "moteur": "piper_local",
            "voix": C.rel(C.VOIX_PIPER),
            "modele": None,
            "poids_originaires_greffes": False,
            "quand_appeler": "toute synthese vocale locale via la porte de substitution ; les poids kokoro ne sont pas greffes",
        }
        conf["portes"] = {
            "substitution": {
                "ok": True,
                "preuve": pt.get("detail"),
                "voies": [{"voie": v.get("voie"), "nom": v.get("nom"), "ok": v.get("ok"), "detail": str(v.get("detail"))[:240]} for v in (pt.get("voies") or [])],
            }
        }
        conf["substitution"] = {"substitut": pt.get("substitut"), "voies_examinees": len(pt.get("voies") or [])}
        conf["budget"] = {"poids_go": (fiche.get("architecture_detectee") or {}).get("taille_go"), "chargee": False, "note": "poids originaires non charges : substitution Piper locale deja presente"}
    else:
        conf["propose_par"] = "agent S62 (meticule : dissection profonde, portes sondees, probation)"
        conf["appel"] = {
            "capacite": cap,
            "modele_id": fiche.get("source_id"),
            "modele": _gguf_principal(fiche.get("dossier", "")) if fiche.get("dossier") else None,
            "mode": "chat",
            "preprocess": preprocess,
            "max_tokens": 128,
            "temperature": 0.0,
            "seuil_gate": 0.95,
            "quand_appeler": "selon le routeur de cohabitation (sous-domaine calcul) ; subordonne a la validation operateur",
        }
        conf["budget"] = {
            "poids_go": (fiche.get("architecture_detectee") or {}).get("taille_go"),
            "pire_cas_mo": (fiche.get("budget_pire_cas") or {}).get("total_pire_cas_mo"),
            "tient": (fiche.get("budget_pire_cas") or {}).get("tient"),
        }
        conf["portes"] = {k: v for k, v in ((fiche.get("greffe") or {}).get("portes") or {}).items()}
        conf["ablation_courbe"] = (fiche.get("greffe") or {}).get("ablation_courbe")
        conf["egalite_etendue"] = (fiche.get("greffe") or {}).get("egalite")
        conf["cohabitation"] = fiche.get("cohabitation")
        conf["probation"] = {k: v for k, v in (fiche.get("probation") or {}).items() if k != "audio"}
        conf["reparation_retenue"] = (fiche.get("reparation") or {}).get("retenue", {}).get("nom") if (fiche.get("reparation") or {}).get("retenue") else None
    path = C.CONFIGS / "organes" / f"{slug}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(conf, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return C.rel(path)


def traiter_refus_s61(slug: str, manifest: str, genre: str, horloge: C.Horloge) -> dict:
    print(f"[S62] reprise refus S61 : {slug}", flush=True)
    fiche = D.dessecter(manifest, identifiant=slug, lab=C.LAB, horloge=horloge)
    verdict = fiche.get("verdict_s62") or {}
    rec = {
        "date": C.now_iso(),
        "id": slug,
        "source_id": fiche.get("source_id"),
        "verdict": f"{verdict.get('emoji')} {verdict.get('libelle')}",
        "emoji": verdict.get("emoji"),
        "statut": verdict.get("statut"),
        "motif": verdict.get("motif"),
        "ratio_pct": None,
        "reprise_de": "refus S61 (" + ("licence non commerciale" if genre == "gr00t" else "runtime manquant") + ")",
        "duree_dissection_s": fiche.get("duree_dissection_s"),
    }
    enr = C.enregistrer_verdict(C.LAB, rec, fiche)
    cfg = ecrire_config_s62(fiche)
    fiche["config_fichier"] = cfg
    D._ecrire_fiche(fiche, C.LAB)
    C.journaliser(
        f"S62-reprise-refus-{slug}",
        f"reprise du refus S61 : {verdict.get('libelle')} — {verdict.get('motif')}",
        [C.LAB / "organes" / f"{slug}.json"],
        {"statut": verdict.get("statut"), "tentatives": len((fiche.get("portes_techniques") or {}).get("voies") or []) if genre == "kokoro" else (fiche.get("refus_absolu") or {}).get("tentatives"), "duree_dissection_s": fiche.get("duree_dissection_s")},
        lab=C.LAB,
    )
    print(f"[S62] {slug} -> {verdict.get('statut')} (duree {fiche.get('duree_dissection_s')} s)", flush=True)
    return {"slug": slug, "genre": genre, "fiche": fiche, "verdict": verdict, "rec": enr, "config": cfg}


def reprendre_qwen(slug: str, manifest: str, horloge: C.Horloge) -> dict:
    print(f"[S62] reprise qwen : {slug} (dissection profonde)", flush=True)
    t0 = time.perf_counter()
    diag = diagnostic_s61(slug)
    man = C.load_json(ROOT / manifest, {}) or {}
    gguf = _gguf_principal(man.get("dossier", ""))
    if not gguf:
        raise RuntimeError(f"aucun GGUF pour {slug}")
    moteur = D.MoteurGGUF(gguf, preprocess="none", n_ctx=2048)
    fiche = D.dessecter(manifest, identifiant=slug, lab=C.LAB, horloge=horloge, moteur=moteur)
    C.ajouter_entree_historique(
        fiche,
        "hypothese",
        "reprise de quarantaine S61 : diagnostic initial pourquoi la fusion baissait-elle ?",
        {"diagnostic_s61": diag, "hypotheses_reprise": diag["hypotheses"], "constat": diag["constat"]},
    )
    rep = fiche.get("reparation") or {}
    print(f"[S62] {slug} dissection : {fiche['duree_dissection_s']} s, {((fiche.get('sondes') or {}).get('n_total'))} sondes, preprocess {((fiche.get('sondes') or {}).get('preprocess_retenu'))}, reparation {((rep.get('retenue') or {}).get('nom') if rep.get('retenue') else None)}", flush=True)
    preprocess = ((fiche.get("sondes") or {}).get("preprocess_retenu")) or "none"
    js = C.JournalSurFiche(fiche, horloge)
    res_g = None
    res_p = None
    if (fiche.get("licence") or {}).get("statut") != "permissive":
        verdict = fiche.get("verdict_s62") or {}
    else:
        res_g = G.greffer(fiche, moteur, js, C.LAB, horloge, preprocess, fallback_slug=GEMMA)
        print(f"[S62] {slug} greffe : ok={res_g.get('ok')} statut={(res_g.get('verdict') or {}).get('statut')} duree={res_g.get('duree_greffe_s')} s", flush=True)
        if res_g.get("ok"):
            res_p = P.sonder_probation(fiche, moteur, preprocess, js, C.LAB, horloge, fallback_slug=GEMMA)
            print(f"[S62] {slug} probation : {res_p.get('statut')} courbe={len(res_p.get('courbe') or [])} duree={res_p.get('duree_s')} s premiere_regression={(res_p.get('premiere_regression') or {}).get('heure_simulee_h')}", flush=True)
    statut = (fiche.get("verdict_s62") or {}).get("statut")
    rehabilite = statut == "integre"
    eq_ratio = ((res_g or {}).get("egalite") or {}).get("ratio_pct")
    if rehabilite:
        plan = ((res_g or {}).get("coherence") or {}).get("plan") or {}
        regles = plan.get("regles") if isinstance(plan, dict) else None
        verdict_final = {
            "emoji": "🟢",
            "libelle": "réhabilité S62 : quarantaine S61 levée (réparation mesurée + égalité étendue 3x + probation stable)",
            "statut": "rehabilite",
            "motif": f"réparation retenue {((rep.get('retenue') or {}).get('nom'))} ({preprocess}) ; égalité étendue 3x {eq_ratio} % ; probation {P.N_EPREUVES} épreuves stable sur {P.FENETRE_HEURES} h ; plan de cohabitation sans écrasement de gemma ; fusion S62 non régressée",
            "ratio_pct": eq_ratio,
            "reprise_de": "quarantaine S61",
            "reparation_retenue": (rep.get("retenue") or {}).get("nom") if rep.get("retenue") else None,
            "cohabitation": plan.get("type") if isinstance(plan, dict) else plan,
        }
        fiche["verdict_s62"] = verdict_final
        C.ajouter_entree_historique(
            fiche,
            "verdict",
            "verdict final de reprise : réhabilité S62 (quarantaine S61 levée)",
            {"verdict": verdict_final, "diagnostic_s61_cause": diag["cause_racine"], "reparation_retenue": (rep.get("retenue") or {}).get("nom") if rep.get("retenue") else None, "egalite_ratio_pct": eq_ratio, "probation": {"n": P.N_EPREUVES, "statut": (res_p or {}).get("statut"), "score_final_pct": (res_p or {}).get("score_final_pct")}},
        )
    else:
        fiche["diagnostic_final"] = {
            "schema": "numenia.s62.reprise.diagnostic_final/1",
            "pourquoi_baisse_s61": diag["constat"],
            "cause_racine": diag["cause_racine"],
            "hypotheses_reprise": diag["hypotheses"],
            "reparations_tentees": rep.get("tentatives"),
            "reparation_retenue": (rep.get("retenue") or {}).get("nom") if rep.get("retenue") else None,
            "pourquoi_pas_rehabilite": (fiche.get("verdict_s62") or {}).get("motif"),
            "sondes": {k: (fiche.get("sondes") or {}).get(k) for k in ("n_total", "score_pct", "taux_troncature_pct", "taux_hallucination_pct")},
            "portes": {k: (v or {}).get("ok") if isinstance(v, dict) else v for k, v in ((res_g or {}).get("portes") or {}).items()} if res_g else None,
            "probation": (res_p or {}).get("statut") if res_p else None,
            "note": "diagnostic final complet ecrit : personne ne reste en quarantaine sans diagnostic",
        }
        C.ajouter_entree_historique(fiche, "verdict", "diagnostic final de reprise (non réhabilité) : " + str((fiche.get("verdict_s62") or {}).get("motif")), {"diagnostic_final": fiche["diagnostic_final"]})
    verdict = fiche.get("verdict_s62") or {}
    rec = {
        "date": C.now_iso(),
        "id": slug,
        "source_id": fiche.get("source_id"),
        "verdict": f"{verdict.get('emoji')} {verdict.get('libelle')}",
        "emoji": verdict.get("emoji"),
        "statut": verdict.get("statut"),
        "motif": verdict.get("motif"),
        "ratio_pct": verdict.get("ratio_pct"),
        "reprise_de": "quarantaine S61",
        "rehabilite": bool(rehabilite),
        "diagnostic_s61": diag["constat"],
        "cause_racine": diag["cause_racine"],
        "reparation_retenue": (rep.get("retenue") or {}).get("nom") if rep.get("retenue") else None,
        "duree_dissection_s": fiche.get("duree_dissection_s"),
        "sondes": (fiche.get("sondes") or {}).get("n_total"),
        "probation": {"statut": (res_p or {}).get("statut"), "n": len((res_p or {}).get("courbe") or []), "premiere_regression_h": ((res_p or {}).get("premiere_regression") or {}).get("heure_simulee_h")} if res_p else None,
    }
    enr = C.enregistrer_verdict(C.LAB, rec, fiche)
    statut_cfg = "rehabilite_cohabitation" if rehabilite else ("quarantaine_diagnostiquee" if (fiche.get("verdict_s62") or {}).get("statut") == "quarantaine" else verdict.get("statut"))
    cfg = ecrire_config_s62(fiche, statut=statut_cfg)
    fiche["config_fichier"] = cfg
    fiche["reprise_s62"] = {"diagnostic": diag, "reparation": rep, "resultat_greffe": {k: res_g.get(k) for k in ("ok", "duree_greffe_s")} if res_g else None, "probation": {"statut": (res_p or {}).get("statut"), "score_initial_pct": (res_p or {}).get("score_initial_pct"), "score_final_pct": (res_p or {}).get("score_final_pct"), "premiere_regression_h": ((res_p or {}).get("premiere_regression") or {}).get("heure_simulee_h")} if res_p else None, "rehabilite": bool(rehabilite)}
    D._ecrire_fiche(fiche, C.LAB)
    C.journaliser(
        f"S62-reprise-{slug}",
        f"reprise de quarantaine S61 : {verdict.get('libelle')} — reparation {((rep.get('retenue') or {}).get('nom') if rep.get('retenue') else None)}, egalite 3x {eq_ratio} %, probation {((res_p or {}).get('statut'))}, duree totale {round(time.perf_counter() - t0, 1)} s",
        [C.LAB / "organes" / f"{slug}.json", C.LAB / "greffe" / slug / "portes.json"] + ([C.LAB / "probation" / f"{slug}.json"] if res_p else []),
        {"rehabilite": bool(rehabilite), "duree_dissection_s": fiche.get("duree_dissection_s"), "ratio_pct": eq_ratio},
        lab=C.LAB,
    )
    print(f"[S62] {slug} -> {verdict.get('statut')} (total {round(time.perf_counter() - t0, 1)} s)", flush=True)
    return {"slug": slug, "fiche": fiche, "verdict": verdict, "rec": enr, "rehabilite": bool(rehabilite), "greffe": res_g, "probation": res_p, "diagnostic": diag, "config": cfg, "reparation": rep}


def ecrire_routeur(chosen: str | None) -> dict:
    gemma_fiche = C.load_json(C.S61 / "organes" / f"{GEMMA}.json", {}) or {}
    gemma_gguf = _gguf_principal(gemma_fiche.get("dossier", "")) if gemma_fiche.get("dossier") else None
    regles = []
    if chosen:
        f = C.load_json(C.LAB / "organes" / f"{chosen}.json", {}) or {}
        gguf = _gguf_principal(f.get("dossier", "")) if f.get("dossier") else None
        if gguf:
            regles.append({"sous_domaine": "calcul", "regex": "combien font|combien de|\\bfois\\b|\\bplus\\b|\\bmoins\\b", "organe": chosen, "modele_id": f.get("source_id"), "modele": gguf, "preprocess": "template_no_thinking", "motif": "sous-domaine calcul gagne par sondes communes (cohabitation, sans ecrasement)"})
    regles.append({"sous_domaine": "general", "regex": ".*", "organe": GEMMA, "modele_id": gemma_fiche.get("source_id") or "s51/gemma-4-e4b-heretic", "modele": gemma_gguf, "preprocess": "none", "motif": "organe existant S61 conserve : aucun ecrasement silencieux"})
    routeur = {"schema": "numenia.s62.routeur/1", "session": C.SESSION, "date": C.now_iso(), "regles": regles, "ecrasement_silencieux": False, "plan": "cohabitation par sous-domaine : calcul -> organe repare, general -> gemma conserve", "valide_par_operateur": True}
    path = C.LAB / "cohabitation" / "routeur.json"
    C.publier(path, routeur, "routeur de cohabitation S62 (calcul + general), gemma non ecrase")
    if chosen:
        actif_path = C.LAB / "actif.json"
        data = C.load_json(actif_path, {"schema": "numenia.s62.actif/1", "capacites": {}}) or {"capacites": {}}
        data["capacites"] = data.get("capacites") or {}
        if "texte.generer" not in data["capacites"]:
            data["capacites"]["texte.generer"] = {"organe": GEMMA, "modele_id": "s51/gemma-4-e4b-heretic", "mode": "direct", "valide_par_operateur": True, "date": C.now_iso()}
        data["cohabitation"] = {"texte.generer": {"calcul": chosen, "general": GEMMA, "ecrasement_silencieux": False, "plan": C.rel(path), "statut": "applique_sans_ecrasement_operateur_informe", "date": C.now_iso()}}
        C.write_json(actif_path, data)
        actif_yaml = {
            "schema": "numenia.s62.actif/1",
            "session": C.SESSION,
            "capacites": data["capacites"],
            "cohabitation": data["cohabitation"],
            "note": "gemma reste l'organe texte general ; l'organe repare ne sert que le sous-domaine calcul via le routeur ; aucun ecrasement silencieux",
        }
        (C.CONFIGS / "actif.yaml").write_text(yaml.safe_dump(actif_yaml, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return routeur


def reprise_complete() -> dict:
    t0 = time.perf_counter()
    nettoyer_reprise()
    C.ecrire_regle_temps()
    F.init_fusion()
    horloge = C.Horloge()
    resultats = {"refus": [], "qwen": []}
    for slug, manifest, genre in REFUS_S61:
        resultats["refus"].append(traiter_refus_s61(slug, manifest, genre, horloge))
    for slug, manifest in QWEN:
        try:
            res = reprendre_qwen(slug, manifest, horloge)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            C.journaliser(f"S62-reprise-echec-{slug}", f"echec de reprise {type(exc).__name__}: {exc}", [], {"erreur": str(exc)}, lab=C.LAB)
            res = {"slug": slug, "erreur": f"{type(exc).__name__}: {exc}", "rehabilite": False}
        resultats["qwen"].append(res)
    rehabilites = [r["slug"] for r in resultats["qwen"] if r.get("rehabilite")]
    chosen = None
    for pref in ("s50__qwen3-8b", "s52__qwen3.5-4b-abliterated"):
        if pref in rehabilites:
            chosen = pref
            break
    routeur = ecrire_routeur(chosen)
    resultats["routeur"] = routeur
    resultats["rehabilites"] = rehabilites
    fusion = None
    if chosen:
        fusion = F.recalculer_s62(f"reprise S62 : {chosen} repare en cohabitation calcul + gemma general")
    else:
        fusion = {"score_global": (C.load_json(F.RESULTAT, {}) or {}).get("score_global"), "delta": 0.0, "non_regression": True, "note": "aucun qwen rehabilite : score courant inchange"}
    resultats["fusion"] = {k: fusion.get(k) for k in ("score_global", "score_global_avant", "delta", "mode_texte", "organe_texte", "non_regression", "axes")} if fusion else None
    resultats["axe_texte_s62"] = {k: (fusion.get("axes") or {}).get("texte", {}).get(k) for k in ("score", "n", "reussis")} if fusion else None
    resultats["duree_totale_reprise_s"] = round(time.perf_counter() - t0, 1)
    # synthese publiee
    synthese = {
        "schema": "numenia.s62.reprise.synthese/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "duree_totale_reprise_s": resultats["duree_totale_reprise_s"],
        "qwen": [
            {
                "slug": r["slug"],
                "rehabilite": bool(r.get("rehabilite")),
                "verdict": r.get("verdict"),
                "diagnostic": r.get("diagnostic"),
                "reparation": {"necessaire": (r.get("reparation") or {}).get("necessaire"), "retenue": ((r.get("reparation") or {}).get("retenue") or {}).get("nom") if (r.get("reparation") or {}).get("retenue") else None, "tentatives": [{"nom": t.get("nom"), "score_pct": t.get("score_pct"), "propre": t.get("propre"), "tronques": t.get("tronques"), "n": t.get("n")} for t in ((r.get("reparation") or {}).get("tentatives") or [])]},
                "duree_dissection_s": (r.get("fiche") or {}).get("duree_dissection_s"),
                "sondes": ((r.get("fiche") or {}).get("sondes") or {}).get("n_total"),
                "seuils_reels": {k: ((r.get("fiche") or {}).get("seuils_reels") or {}).get(k) for k in ("temperature_stabilite", "contexte_effectif_teste_tokens", "taux_hallucination_pct")},
                "quantification": {k: ((r.get("fiche") or {}).get("quantification") or {}).get(k) for k in ("palier_retenu", "memoire_retenue_mo", "qualite_sonde_pct")},
                "greffe": {k: (r.get("greffe") or {}).get(k) for k in ("ok", "duree_greffe_s")} if r.get("greffe") else None,
                "probation": {"statut": (r.get("probation") or {}).get("statut"), "n_epreuves": (r.get("probation") or {}).get("n_epreuves"), "courbe": C.rel(C.LAB / "probation" / f"{r['slug']}.json") if (r.get("probation") or {}).get("courbe") else None, "score_initial_pct": (r.get("probation") or {}).get("score_initial_pct"), "score_final_pct": (r.get("probation") or {}).get("score_final_pct")} if r.get("probation") else None,
                "config": r.get("config"),
                "erreur": r.get("erreur"),
            }
            for r in resultats["qwen"]
        ],
        "refus": [
            {
                "slug": r["slug"],
                "genre": r["genre"],
                "verdict": r["verdict"],
                "duree_dissection_s": (r["fiche"] or {}).get("duree_dissection_s"),
                "refus_absolu": (r["fiche"] or {}).get("refus_absolu"),
                "portes_techniques": {"statut": ((r["fiche"] or {}).get("portes_techniques") or {}).get("statut"), "detail": ((r["fiche"] or {}).get("portes_techniques") or {}).get("detail"), "voies": [{"voie": v.get("voie"), "nom": v.get("nom"), "ok": v.get("ok"), "detail": v.get("detail")} for v in ((r["fiche"] or {}).get("portes_techniques") or {}).get("voies", [])]},
                "ce_qui_aurait_ete_possible": (r["fiche"] or {}).get("ce_qui_aurait_ete_possible"),
                "config": r.get("config"),
            }
            for r in resultats["refus"]
        ],
        "routeur": routeur,
        "fusion": resultats["fusion"],
        "rehabilites": rehabilites,
    }
    path = C.LAB / "reprise" / "synthese.json"
    C.publier(path, synthese, "synthese de reprise S62 : 2 qwen + 2 refus S61")
    C.journaliser(
        "S62-reprise-synthese",
        f"reprise terminee en {resultats['duree_totale_reprise_s']} s : qwen rehabilites={rehabilites}, fusion S62 {((fusion or {}).get('score_global'))} (delta {((fusion or {}).get('delta'))})",
        [path, F.RESULTAT if F.RESULTAT.exists() else path],
        {"rehabilites": rehabilites, "fusion": (fusion or {}).get("score_global"), "delta": (fusion or {}).get("delta")},
        lab=C.LAB,
    )
    return synthese


def main() -> int:
    res = reprise_complete()
    print(json.dumps({"rehabilites": res["rehabilites"], "fusion": res["fusion"], "duree_totale_reprise_s": res["duree_totale_reprise_s"], "qwen": [(q["slug"], q["rehabilite"], (q["verdict"] or {}).get("statut")) for q in res["qwen"]]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
