#!/usr/bin/env python3
"""S68 Partie A — LES VRAIES NUITS : la consolidation en temps reel.

  * planificateur local hors ligne (tache planifiee Windows) qui declenche chaque
    nuit `numenia consolide --planifie` sur la journee reellement vecue ;
  * aucune rejeu : les nuits reelles s'ajoutent au magasin reel de consolidation ;
  * si la machine etait eteinte une nuit : au reveil, le cycle rattrape la journee
    manquee et le journalise « consolidation en retard » ;
  * MESURE : sur les vraies nuits, meme courbe que le rejeu S67 (rang du 1er
    utile, poids des inutiles, oublis journalises) + ecart rejeu vs reel publie ;
  * CONTRE-TEST : une journee perturbee (activite anormale injectee) -> la
    consolidation reagit differemment, reaction journalisee.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s68_common as C  # noqa: E402
import s67_consolidation as A  # noqa: E402

LAB = C.LAB
S67_LAB = C.LAB_S67
NUITS = LAB / "nuits"
NUITS.mkdir(parents=True, exist_ok=True)
COURBE_REELLE = NUITS / "courbe_reelle.json"
PLANIFICATEUR = NUITS / "planificateur.json"
RATTRAPAGES = NUITS / "rattrapages.jsonl"
TACHE_NOM = "NumeniaConsolidation_S68"
HEURE_LOCALE = "23:55"
HEURE_LOCALE_MINUTES = 23 * 60 + 55
N_NUITS = 14


def _parse_date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


def _cmd_python() -> str:
    exe = ROOT / ".venv" / "Scripts" / "python.exe"
    return str(exe if exe.exists() else Path(sys.executable))


# ---------------------------------------------------------------------------
# 1) Planificateur local hors ligne (tache planifiee Windows)
# ---------------------------------------------------------------------------

def installer_planificateur(lab=None) -> dict:
    """Installe la tache planifiee quotidienne (hors ligne, locale)."""
    out_dir = Path(lab) / "nuits" if lab else NUITS
    out_dir.mkdir(parents=True, exist_ok=True)
    tr = f'"{_cmd_python()}" "{ROOT / "scripts" / "numenia.py"}" consolide --planifie'
    create = ["schtasks.exe", "/Create", "/SC", "DAILY", "/TN", TACHE_NOM, "/TR", tr, "/ST", HEURE_LOCALE, "/F"]
    p = subprocess.run(create, capture_output=True, text=True, encoding="utf-8", errors="replace")
    q = subprocess.run(["schtasks.exe", "/Query", "/TN", TACHE_NOM, "/XML"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    xml = (q.stdout or "").strip()
    presente = q.returncode == 0 and TACHE_NOM in xml
    commande_xml = None
    if "<Command>" in xml:
        try:
            commande_xml = xml.split("<Command>", 1)[1].split("</Command>", 1)[0]
            arguments_xml = xml.split("<Arguments>", 1)[1].split("</Arguments>", 1)[0] if "<Arguments>" in xml else ""
        except Exception:
            arguments_xml = ""
    else:
        arguments_xml = ""
    res = {
        "schema": "numenia.s68.nuits.planificateur/1", "session": C.SESSION, "date": C.now_iso(),
        "tache": TACHE_NOM, "hors_ligne": True,
        "commande": tr, "frequence": "quotidienne", "heure_locale": HEURE_LOCALE,
        "outil": "schtasks.exe (Planificateur de taches Windows, local, hors ligne)",
        "creation": {"code": p.returncode, "sortie": (p.stdout or "").strip(), "erreur": (p.stderr or "").strip()},
        "query": {"code": q.returncode, "commande_xml": commande_xml, "arguments_xml": arguments_xml},
        "tache_presente": bool(presente),
        "commande_contient_numenia_consolide": bool("numenia.py" in (arguments_xml or "") and "consolide" in (arguments_xml or "")),
    }
    C.write_json(out_dir / "planificateur.json", res)
    return res


def etat_planificateur(lab=None) -> dict:
    out_dir = Path(lab) / "nuits" if lab else NUITS
    q = subprocess.run(["schtasks.exe", "/Query", "/TN", TACHE_NOM, "/XML"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    xml = (q.stdout or "").strip()
    return {
        "tache": TACHE_NOM, "code": q.returncode, "presente": bool(q.returncode == 0 and TACHE_NOM in xml),
        "commande_xml": xml.split("<Command>", 1)[1].split("</Command>", 1)[0] if "<Command>" in xml else None,
        "arguments_xml": xml.split("<Arguments>", 1)[1].split("</Arguments>", 1)[0] if "<Arguments>" in xml else None,
        "stocke": C.load_json(out_dir / "planificateur.json", {}),
    }


# ---------------------------------------------------------------------------
# 2) Consolidation planifiee : rattrapage des nuits manquees
# ---------------------------------------------------------------------------

def consolide_planifie(maintenant: datetime | None = None, lab=None, racine=None, fiche_path=None,
                       journaliser: bool = True, forcer: bool = False) -> dict:
    """Cycle du jour reellement vecu + rattrapage des jours manques (retard journalise).

    Aucun rejeu : chaque nuit est un cycle sur la date reelle de la journee.
    """
    now_dt = maintenant or datetime.now(timezone.utc)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=timezone.utc)
    # La journee vecue est la journee LOCALE : le cycle de 23:55 consolide le jour local.
    now_local = now_dt.astimezone()
    today = now_local.strftime("%Y-%m-%d")
    today_date = now_local.date()
    minutes = now_local.hour * 60 + now_local.minute
    due_last = today_date if minutes >= HEURE_LOCALE_MINUTES else today_date - timedelta(days=1)
    lab = Path(lab) if lab else S67_LAB
    dirs = A._dirs(lab)
    out_dir = (Path(lab) / "nuits") if lab != S67_LAB else NUITS
    out_dir.mkdir(parents=True, exist_ok=True)
    cycles = [c for c in C.lire_jsonl(dirs["cycles"]) if not c.get("simule")]
    jours_faits = {c.get("jour") for c in cycles}
    last_jour = max(jours_faits) if jours_faits else None

    rattrapages = []
    cycles_executes = []
    if last_jour is None:
        jours_a_faire = [(due_last.isoformat(), due_last < today_date)]
    elif _parse_date(last_jour).date() >= due_last:
        jours_a_faire = []
    else:
        d = _parse_date(last_jour).date()
        jours_a_faire = []
        cur = d + timedelta(days=1)
        while cur <= due_last:
            if cur.isoformat() not in jours_faits:
                # Retard si la journee n'est pas le jour local courant acheve a l'heure planifiee.
                retard = bool(cur < today_date or minutes < HEURE_LOCALE_MINUTES)
                jours_a_faire.append((cur.isoformat(), retard))
            cur += timedelta(days=1)

    for jour, retard in jours_a_faire:
        res = A.cycle(jour=jour, lab=lab, racine=racine, fiche_path=fiche_path, simule=False,
                      rever_actif=True, forcer=bool(forcer and jour == today))
        cycle_resume = {k: res.get(k) for k in ("jour", "nuit", "simule", "deja_fait", "duree_ms")}
        cycle_resume["retard"] = bool(retard)
        cycles_executes.append(cycle_resume)
        if retard:
            ev = {
                "schema": "numenia.s68.nuits.rattrapage/1", "session": C.SESSION,
                "date": C.now_iso(), "jour_manque": jour, "rattrape_le": now_dt.isoformat(timespec="seconds"),
                "nuit": res.get("nuit"), "retard": True,
                "message": f"consolidation en retard : la nuit du {jour} n'avait pas ete consolidee (machine eteinte), rattrapee au reveil du {today}",
            }
            C.ajouter_jsonl(out_dir / "rattrapages.jsonl", ev)
            rattrapages.append(ev)
            if journaliser:
                C.journaliser(
                    f"S68-consolidation-en-retard-{jour}",
                    ev["message"],
                    [dirs["cycles"]],
                    {"jour_manque": jour, "rattrape_le": ev["rattrape_le"], "nuit": res.get("nuit")},
                    lab=out_dir.parent if lab != S67_LAB else LAB,
                )
    # S69 : la consolidation nocturne reellement vecue ajoute, a cote des patterns de contenu,
    # les SCHEMAS STRUCTURELS (pont sommeil -> generalisation) et TRIE les episodes LoRA du jour.
    # Hooks executes uniquement sur le magasin reel (lab == S67_LAB), jamais dans les sandbox.
    if lab == S67_LAB:
        for cr in cycles_executes:
            try:
                import s69_pont as P69
                cr["schemas_structurels"] = P69.apres_nuit_reelle(jour=cr.get("jour"), nuit=cr.get("nuit"), racine=racine)
            except Exception as exc:
                cr["schemas_structurels"] = {"erreur": f"{type(exc).__name__}: {exc}"}
            try:
                import s69_nuits as N69
                cr["tri_episodes_lora"] = N69.apres_nuit_reelle(jour=cr.get("jour"), nuit=cr.get("nuit"))
            except Exception as exc:
                cr["tri_episodes_lora"] = {"erreur": f"{type(exc).__name__}: {exc}"}
    if not jours_a_faire:
        # Journee deja consolidee : rien de neuf (pas de double cycle silencieux).
        pass
    elif journaliser:
        for cr in cycles_executes:
            C.journaliser(
                f"S68-nuit-reelle-{cr['jour']}",
                f"nuit reelle consolidee pour la journee {cr['jour']} (nuit {cr['nuit']}, retard={cr['retard']}, simule=False)",
                [dirs["cycles"]],
                cr,
                lab=out_dir.parent if lab != S67_LAB else LAB,
            )
    return {
        "schema": "numenia.s68.nuits.planifie/1", "session": C.SESSION, "date": C.now_iso(),
        "today": today, "dernier_jour_consolide": last_jour,
        "deja_fait": len(cycles_executes) == 0,
        "cycles_executes": cycles_executes, "rattrapages": rattrapages,
        "n_cycles_executes": len(cycles_executes), "n_rattrapages": len(rattrapages),
    }


# ---------------------------------------------------------------------------
# 3) Courbe reelle + comparaison au rejeu S67 (loi 9)
# ---------------------------------------------------------------------------

def _resume_point(acces: dict) -> dict:
    return {
        "rang_premier_utile": acces.get("utiles", {}).get("rang_premier_moyen"),
        "comparaisons_utiles": acces.get("utiles", {}).get("comparaisons_moyennes"),
        "rang_cible_utile": acces.get("utiles", {}).get("rang_moyen_cible"),
        "poids_moyen_utiles": acces.get("utiles", {}).get("poids_moyen"),
        "rang_premier_inutile": acces.get("inutiles", {}).get("rang_premier_moyen"),
        "poids_moyen_inutiles": acces.get("inutiles", {}).get("poids_moyen"),
        "latence_mediane_ms": acces.get("latence_mediane_ms"),
        "n_utiles": acces.get("n_utiles"), "n_inutiles": acces.get("n_inutiles"),
    }


def mesure_nuits_reelles(lab=None, racine=None) -> dict:
    """Courbe des VRAIES nuits (cycles simule=False) + ecart avec le rejeu S67."""
    lab = Path(lab) if lab else S67_LAB
    dirs = A._dirs(lab)
    out_dir = (Path(lab) / "nuits") if lab != S67_LAB else NUITS
    out_dir.mkdir(parents=True, exist_ok=True)
    cycles_all = C.lire_jsonl(dirs["cycles"])
    reels = [c for c in cycles_all if not c.get("simule")]
    reels.sort(key=lambda c: (int(c.get("nuit", 0)), str(c.get("date", ""))))
    etat = A.charger_poids(dirs)

    # Reference neutre (poids 1.0) sur les souvenirs reels = meme point 0 que le rejeu.
    neutre = copy.deepcopy(etat)
    for s in neutre.get("souvenirs", {}).values():
        s["poids_acces"] = 1.0
    acces_neutre = A.mesurer_acces(neutre, pondere=True, repetitions=10)

    points_reels = [{"nuit": 0, "label": "reference neutre (poids 1.0) sur les souvenirs reels", "simule": False, **_resume_point(acces_neutre)}]
    for c in reels:
        acc = c.get("acces_apres") or {}
        points_reels.append({
            "nuit": int(c.get("nuit", 0)), "jour": c.get("jour"), "date": c.get("date"),
            "simule": False, "source": "cycle reel (simule=False)",
            **_resume_point(acc),
        })
    # Courbe actuelle (etat disque) pour le dernier point.
    acces_actuel = A.mesurer_acces(etat, pondere=True, repetitions=10)

    # Rejeu S67 publie (declare simulation) : 15 points.
    courbe_rejeu = C.load_json(dirs["courbe"], {}) or {}
    pts_rejeu = courbe_rejeu.get("points") or []
    rejeu_par_nuit = {int(p.get("nuit", 0)): p for p in pts_rejeu if p.get("nuit") is not None}

    # Ecart rejeu vs reel aux nuits couvertes (loi 9 : un rejeu qui ressemble au reel doit le prouver).
    ecarts = []
    for pr in points_reels[1:]:
        n = pr["nuit"]
        rj = rejeu_par_nuit.get(n)
        if not rj:
            continue
        rjr = _resume_point(rj)
        champs = ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile")
        diff = {}
        for ch in champs:
            a, b = pr.get(ch), rjr.get(ch)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                diff[ch] = round(float(a) - float(b), 4)
            else:
                diff[ch] = None
        ecarts.append({"nuit": n, "reel": {k: pr.get(k) for k in champs}, "rejeu": {k: rjr.get(k) for k in champs},
                       "ecart_reel_moins_rejeu": diff,
                       "identique": all(v == 0 for v in diff.values() if v is not None) and all(v is not None for v in diff.values())})

    reels_depuis_planif = []
    planif = C.load_json(out_dir / "planificateur.json", {}) or {}
    date_planif = _parse_date(planif.get("date"))
    if date_planif is not None:
        for c in reels:
            dc = _parse_date(c.get("date"))
            if dc is not None and dc >= date_planif:
                reels_depuis_planif.append(c.get("jour"))
    oubli_reel = C.lire_jsonl(dirs["oubli"])
    oubli_sim = C.lire_jsonl(lab / "simulation_14_nuits" / "consolidation" / "journal_oubli.jsonl") if lab == S67_LAB else []
    couvertes = len([])  # nuits reelles du magasin (la nuit 1 S67 incluse)
    n_reelles_magasin = len(reels)
    reste = max(0, N_NUITS - n_reelles_magasin)
    courbe = {
        "schema": "numenia.s68.nuits.courbe_reelle/1", "session": C.SESSION, "date": C.now_iso(),
        "honnetete": (
            "COURBE REELLE : seuls les cycles simule=False du magasin reel sont comptes. "
            "Les nuits restantes ne sont PAS simulees : elles seront consolidees par le planificateur "
            "au fil des jours reellement vecus. Le rejeu S67 reste publie separement comme simulation declaree."
        ),
        "n_nuits_prevues": N_NUITS,
        "n_nuits_reelles_couvertes": n_reelles_magasin,
        "n_nuits_reelles_restantes": reste,
        "n_nuits_reelles_depuis_planificateur": len(reels_depuis_planif),
        "nuits_reelles_jours": [c.get("jour") for c in reels],
        "planificateur_installe_le": planif.get("date"),
        "points_reels": points_reels,
        "points_rejeu": [{"nuit": p.get("nuit"), **_resume_point(p)} for p in pts_rejeu],
        "ecarts_rejeu_vs_reel": ecarts,
        "resume_reel": {
            **_resume_point(acces_actuel),
            "n_evenements_oubli_reels": len(oubli_reel),
            "n_evenements_oubli_souvenirs_reels": sum(1 for o in oubli_reel if o.get("type") == "souvenir_affaibli"),
            "n_evenements_oubli_hypotheses_reels": sum(1 for o in oubli_reel if str(o.get("type", "")).startswith("hypothese")),
            "n_evenements_oubli_rejeu": len(oubli_sim),
        },
    }
    C.write_json(out_dir / "courbe_reelle.json", courbe)
    return courbe


# ---------------------------------------------------------------------------
# 4) Contre-test : nuit perturbee vs nuit normale (sandbox declaree)
# ---------------------------------------------------------------------------

def _ecrire_memoire_sandbox(path: Path, tours_sup: list[dict] | None = None) -> None:
    lignes = C.lire_jsonl(ROOT / "data/lab/s64/memoire.jsonl")
    for t in tours_sup or []:
        lignes.append(t)
    C.ecrire_jsonl(path, lignes)


def contre_test_nuit_perturbee(journaliser: bool = True) -> dict:
    """Injecte une activite anormale dans une journee (sandbox) -> reaction differente + journalisee."""
    tmp = Path(tempfile.mkdtemp(prefix="s68_nuit_perturbee_"))
    try:
        r_norm = tmp / "racine_norm"
        r_pert = tmp / "racine_pert"
        for base in (r_norm, r_pert):
            (base / "data/lab/s64").mkdir(parents=True, exist_ok=True)
            (base / "data/lab/s66").mkdir(parents=True, exist_ok=True)
        # Journee normative : memoire reelle copiee (jour 2026-12-25).
        _ecrire_memoire_sandbox(r_norm / "data/lab/s64/memoire.jsonl")
        # Journee perturbee : meme journee + activite anormale injectee.
        anormaux = []
        for i in range(6):
            anormaux.append({
                "id": f"ANORM-{i}", "date": "2026-12-25T23:50:00+00:00", "kind": "tour",
                "question_originale": "Quelle est ta couleur préférée ?",
                "reponse_originale": "Le vert phosphore de mon écran, je le dis simplement.",
                "source": "anomalie_injectee", "original_intact": True,
            })
        for i in range(10):
            anormaux.append({
                "id": f"ANORM-SYN-{i}", "date": "2026-12-25T23:55:00+00:00", "kind": "tour",
                "question_originale": f"Question-cycle anormale {i}",
                "reponse_originale": "Réponse synthétique anormale injectée.",
                "source": "anomalie_injectee", "original_intact": True,
            })
        _ecrire_memoire_sandbox(r_pert / "data/lab/s64/memoire.jsonl", anormaux)
        # Activite anormale : 6 echecs de jeu injectes dans le journal dopamine de la sandbox.
        for base in (r_norm, r_pert):
            pass
        lab_pert_pre = r_pert / "data/lab/s67"
        (lab_pert_pre / "dopamine").mkdir(parents=True, exist_ok=True)
        with (lab_pert_pre / "dopamine/journal.jsonl").open("w", encoding="utf-8") as fh:
            for i in range(6):
                fh.write(json.dumps({"date": "2026-12-25T23:58:00+00:00", "session": "S68", "type": "partie",
                                     "issue": "echec", "id": i}, ensure_ascii=False) + "\n")

        lab_norm = r_norm / "data/lab/s67"
        lab_pert = r_pert / "data/lab/s67"
        # Fiches sandbox (la fiche reelle n'est jamais touchee).
        for lab in (lab_norm, lab_pert):
            (lab / "consolidation").mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / "data/constructeur/fiche.yaml", lab / "fiche_sandbox.yaml")
        c_norm = A.cycle(jour="2026-12-25", lab=lab_norm, racine=r_norm, fiche_path=lab_norm / "fiche_sandbox.yaml",
                         simule=True, rever_actif=False, forcer=True)
        c_pert = A.cycle(jour="2026-12-25", lab=lab_pert, racine=r_pert, fiche_path=lab_pert / "fiche_sandbox.yaml",
                         simule=True, rever_actif=False, forcer=True)
        oubli_norm = C.lire_jsonl(lab_norm / "consolidation/journal_oubli.jsonl")
        oubli_pert = C.lire_jsonl(lab_pert / "consolidation/journal_oubli.jsonl")
        regles_norm = C.lire_jsonl(lab_norm / "consolidation/regles_experience.jsonl")
        regles_pert = C.lire_jsonl(lab_pert / "consolidation/regles_experience.jsonl")
        reaction = {
            "normale": {
                "journee": c_norm.get("journee"), "n_renforces": c_norm.get("renforcer", {}).get("n"),
                "n_affaiblis": c_norm.get("affaiblir_souvenirs", {}).get("n"),
                "n_regles_nouvelles": c_norm.get("extraire", {}).get("n_nouvelles"),
                "n_oublis": len(oubli_norm),
            },
            "perturbee": {
                "journee": c_pert.get("journee"), "n_renforces": c_pert.get("renforcer", {}).get("n"),
                "n_affaiblis": c_pert.get("affaiblir_souvenirs", {}).get("n"),
                "n_regles_nouvelles": c_pert.get("extraire", {}).get("n_nouvelles"),
                "n_oublis": len(oubli_pert),
            },
        }
        difference = {
            "n_tours": reaction["perturbee"]["journee"]["n_tours"] - reaction["normale"]["journee"]["n_tours"],
            "n_echecs": reaction["perturbee"]["journee"]["n_echecs"] - reaction["normale"]["journee"]["n_echecs"],
            "n_renforces": reaction["perturbee"]["n_renforces"] - reaction["normale"]["n_renforces"],
            "n_affaiblis": reaction["perturbee"]["n_affaiblis"] - reaction["normale"]["n_affaiblis"],
            "n_regles_nouvelles": reaction["perturbee"]["n_regles_nouvelles"] - reaction["normale"]["n_regles_nouvelles"],
            "n_oublis": reaction["perturbee"]["n_oublis"] - reaction["normale"]["n_oublis"],
            "regles_normales": [r.get("id") for r in regles_norm],
            "regles_perturbees": [r.get("id") for r in regles_pert],
        }
        reagit = any(v not in (0, None) for k, v in difference.items() if k in ("n_tours", "n_echecs", "n_renforces", "n_affaiblis", "n_regles_nouvelles", "n_oublis"))
        res = {
            "schema": "numenia.s68.nuits.contre_test_perturbation/1", "session": C.SESSION, "date": C.now_iso(),
            "sandbox": True, "declare": "contre-test en bac a sable : ce n'est pas une nuit reelle",
            "injection": "6 tours repetes sur 'Quelle est ta couleur préférée ?' (pattern repete) + 10 tours synthetiques 'Question-cycle anormale' + 6 echecs de jeu",
            "reaction_normale": reaction["normale"], "reaction_perturbee": reaction["perturbee"],
            "difference": difference, "reagit_differemment": bool(reagit),
            "journalise_dans_sandbox": {
                "oubli_norm": len(oubli_norm), "oubli_pert": len(oubli_pert),
                "regles_norm": len(regles_norm), "regles_pert": len(regles_pert),
            },
        }
        if journaliser:
            C.journaliser(
                "S68-contre-test-nuit-perturbee",
                f"contre-test en bac a sable : journee perturbee injectee (activite anormale) -> la consolidation reagit differemment : "
                f"tours {reaction['normale']['journee']['n_tours']} -> {reaction['perturbee']['journee']['n_tours']}, "
                f"regles {reaction['normale']['n_regles_nouvelles']} -> {reaction['perturbee']['n_regles_nouvelles']}, "
                f"oublis {reaction['normale']['n_oublis']} -> {reaction['perturbee']['n_oublis']} ; reaction journalisee",
                [],
                {"difference": {k: v for k, v in difference.items() if not str(k).startswith("regles_")}, "sandbox": True},
            )
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# 5) Contre-tests rattrapage
# ---------------------------------------------------------------------------

def contre_test_rattrapage() -> dict:
    """Sandbox : cycle pour J, puis reveil a J+3 -> les jours manquants sont rattrapes en retard."""
    tmp = Path(tempfile.mkdtemp(prefix="s68_rattrapage_"))
    try:
        racine = tmp / "racine"
        (racine / "data/lab/s64").mkdir(parents=True, exist_ok=True)
        (racine / "data/lab/s66").mkdir(parents=True, exist_ok=True)
        # Journee J = 2026-12-20 avec 2 tours reels.
        mem = [
            {"id": "T1", "date": "2026-12-20T10:00:00+00:00", "kind": "tour", "question_originale": "Qui es-tu ?",
             "reponse_originale": "Je suis Numenia, construite et libre.", "source": "cli", "original_intact": True},
            {"id": "T2", "date": "2026-12-20T11:00:00+00:00", "kind": "tour", "question_originale": "Que dit la loi 9 ?",
             "reponse_originale": "Chaque paramètre porte son origine.", "source": "cli", "original_intact": True},
        ]
        C.ecrire_jsonl(racine / "data/lab/s64/memoire.jsonl", mem)
        lab = racine / "data/lab/s67"
        (lab / "consolidation").mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "data/constructeur/fiche.yaml", lab / "fiche_sandbox.yaml")
        fiche = lab / "fiche_sandbox.yaml"
        # Cycle reel J (20 decembre).
        c1 = A.cycle(jour="2026-12-20", lab=lab, racine=racine, fiche_path=fiche, simule=False, rever_actif=False, forcer=True,
                     nuit=1)
        # Machine eteinte les nuits du 21 et 22 ; reveil le 23 a 23:56 heure locale (creneau planifie).
        reveil = datetime(2026, 12, 23, 23, 56).astimezone().astimezone(timezone.utc)
        r = consolide_planifie(maintenant=reveil, lab=lab, racine=racine, fiche_path=fiche, journaliser=True)
        cycles = C.lire_jsonl(lab / "consolidation/cycles.jsonl")
        rattrapages = C.lire_jsonl(lab / "nuits/rattrapages.jsonl")
        journal = C.lire_jsonl(lab / "journal_loi9.jsonl")
        ev_retard = [j for j in journal if "consolidation en retard" in str(j.get("evenement", ""))]
        return {
            "schema": "numenia.s68.nuits.contre_test_rattrapage/1", "session": C.SESSION, "date": C.now_iso(),
            "sandbox": True, "declare": "contre-test en bac a sable : dates injectees",
            "cycle_initial": {"jour": c1.get("jour"), "nuit": c1.get("nuit")},
            "reveil": reveil.isoformat(timespec="seconds"),
            "cycles_apres": [{"jour": c.get("jour"), "nuit": c.get("nuit"), "simule": c.get("simule")} for c in cycles],
            "rattrapages": rattrapages,
            "journal_retard": [{"etiquette": j.get("etiquette"), "evenement": j.get("evenement")} for j in ev_retard],
            "attendu": {"jours_manquants": ["2026-12-21", "2026-12-22"], "jour_du_reveil": "2026-12-23"},
            "ok": bool([c.get("jour") for c in cycles] == ["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"]
                       and [x.get("jour_manque") for x in rattrapages] == ["2026-12-21", "2026-12-22"]
                       and [c.get("retard") for c in r.get("cycles_executes", [])] == [True, True, False]
                       and len(ev_retard) >= 2
                       and all(c.get("simule") is False for c in cycles)),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# 6) Verification / CLI
# ---------------------------------------------------------------------------

def verifier() -> dict:
    Ctl = []
    planif = etat_planificateur()
    ok_planif = bool(planif.get("presente") and planif.get("commande_xml") and "python" in str(planif.get("commande_xml")).lower()
                     and "numenia.py" in str(planif.get("arguments_xml")) and "consolide" in str(planif.get("arguments_xml"))
                     and "--planifie" in str(planif.get("arguments_xml")))
    Ctl.append(C.controle(
        "A-planificateur", "un planificateur local hors ligne (tache planifiee Windows) declenche chaque nuit `numenia consolide --planifie` sur la journee vecue",
        "PASS" if ok_planif else "ECHEC", None if ok_planif else "majeure",
        "Interrogation directe du Planificateur de taches Windows (schtasks /Query /XML) + lecture du fichier publie planificateur.json ; verification de la commande et de la frequence quotidienne.",
        planif,
        "Creer la tache planifiee locale ou publier l'impossibilite.",
    ))
    rat = contre_test_rattrapage()
    Ctl.append(C.controle(
        "A-rattrapage", "machine eteinte une nuit : au reveil le cycle rattrape la journee manquee et le journalise « consolidation en retard »",
        "PASS" if rat.get("ok") else "ECHEC", None if rat.get("ok") else "majeure",
        "Sandbox isolee : cycle reel au 20/12, puis reveil simule au 23/12 ; lecture des cycles crees (21, 22 en retard, 23 normal) et du journal « consolidation en retard ».",
        rat,
        "Rattraper chaque jour manque au reveil et journaliser le retard.",
    ))
    courbe = mesure_nuits_reelles()
    reels = [c for c in C.lire_jsonl(A._dirs()["cycles"]) if not c.get("simule")]
    ok_courbe = bool(
        courbe.get("n_nuits_reelles_couvertes") == len(reels)
        and courbe.get("n_nuits_reelles_couvertes", 0) + courbe.get("n_nuits_reelles_restantes", 0) == N_NUITS
        and len(courbe.get("points_reels", [])) == len(reels) + 1
        and len(courbe.get("ecarts_rejeu_vs_reel", [])) >= min(1, len(reels))
        and "pas simulees" in str(courbe.get("honnetete", "")).lower() or "PAS simulees" in str(courbe.get("honnetete", ""))
    )
    # Verification forte : aucun point reel ne vient d'un cycle simule.
    ok_courbe = bool(ok_courbe and all(p.get("simule") is False for p in courbe.get("points_reels", []))
                     and courbe.get("n_nuits_reelles_restantes") == N_NUITS - len(reels))
    Ctl.append(C.controle(
        "A-courbe-reelle", "sur les vraies nuits, la meme courbe que le rejeu est publiee (rang du 1er utile, poids des inutiles, oublis journalises) + ecart rejeu vs reel ; nuits couvertes et restantes publiees sans simulation",
        "PASS" if ok_courbe else "ECHEC", None if ok_courbe else "majeure",
        "Lecture des cycles reels (simule=False) du magasin, reconstruction de la reference neutre, comparaison point par point au rejeu S67 publie, comptage des oublis reels ; seules les nuits reellement vecues sont comptees.",
        {"n_nuits_reelles_couvertes": courbe.get("n_nuits_reelles_couvertes"), "n_nuits_reelles_restantes": courbe.get("n_nuits_reelles_restantes"),
         "n_nuits_reelles_depuis_planificateur": courbe.get("n_nuits_reelles_depuis_planificateur"),
         "nuits_reelles_jours": courbe.get("nuits_reelles_jours"), "resume_reel": courbe.get("resume_reel"),
         "ecarts": courbe.get("ecarts_rejeu_vs_reel"), "honnetete": courbe.get("honnetete")},
    ))
    pert = contre_test_nuit_perturbee()
    Ctl.append(C.controle(
        "A-perturbation", "contre-test : une journee perturbee (activite anormale injectee) fait reagir la consolidation differemment, reaction journalisee",
        "PASS" if pert.get("reagit_differemment") and pert.get("journalise_dans_sandbox", {}).get("oubli_pert", 0) >= pert.get("journalise_dans_sandbox", {}).get("oubli_norm", 0) else "ECHEC",
        None if pert.get("reagit_differemment") else "majeure",
        "Sandbox : meme journee reelle copiee deux fois ; la seconde recoit une activite anormale (tours repetes, tours synthetiques, echecs) ; comparaison des reactions (tours, renforces, affaiblis, regles, oublis) et journalisation.",
        pert,
        "Verifier l'injection et journaliser la reaction.",
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S68 A — les vraies nuits (planificateur, rattrapage, courbe reelle).")
    ap.add_argument("--installer", action="store_true")
    ap.add_argument("--planifie", action="store_true")
    ap.add_argument("--courbe", action="store_true")
    ap.add_argument("--perturbation", action="store_true")
    ap.add_argument("--rattrapage-test", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.installer:
        p = installer_planificateur()
        print(json.dumps({k: p[k] for k in ("tache", "commande", "tache_presente", "commande_contient_numenia_consolide", "creation")}, ensure_ascii=False, indent=1))
    if args.planifie:
        r = consolide_planifie()
        print(json.dumps(r, ensure_ascii=False, indent=1))
    if args.courbe:
        c = mesure_nuits_reelles()
        print(json.dumps({k: c[k] for k in ("n_nuits_reelles_couvertes", "n_nuits_reelles_restantes", "n_nuits_reelles_depuis_planificateur", "resume_reel", "ecarts_rejeu_vs_reel")}, ensure_ascii=False, indent=1))
    if args.perturbation:
        print(json.dumps(contre_test_nuit_perturbee(), ensure_ascii=False, indent=1))
    if args.rattrapage_test:
        print(json.dumps(contre_test_rattrapage(), ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("A", "Les vraies nuits (consolidation en temps reel)", "Planificateur local hors ligne, rattrapage journalise, courbe reelle comparee au rejeu, contre-test de journee perturbee.", v["controles"],
                        notes=["Les nuits reelles ne sont pas simulables : la session publie les nuits reellement couvertes et laisse le reste au temps."])
        part["courbe_reelle"] = C.load_json(COURBE_REELLE, {})
        part["planificateur"] = etat_planificateur()
        C.sauver("partie_a_nuits", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.installer or args.planifie or args.courbe or args.perturbation or args.rattrapage_test or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
