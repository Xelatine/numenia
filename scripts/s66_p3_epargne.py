#!/usr/bin/env python3
"""S66 Partie 3 — R5 (épargne câblée dans un parcours réel) et R6 (propagation propre de correction)."""

from __future__ import annotations

import ast
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402
import s64_common as C  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_voix as V  # noqa: E402


def _appels_actifs() -> dict:
    cibles = ("epargner", "appliquer_epargne", "proposer_question")
    res = {}
    for relp in ("scripts/numenia.py", "scripts/numenia_app.py", "scripts/numenia_api.py"):
        p = ROOT / relp
        arbre = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        trouves = []
        for n in ast.walk(arbre):
            if isinstance(n, ast.Call):
                nom = None
                if isinstance(n.func, ast.Attribute):
                    nom = n.func.attr
                elif isinstance(n.func, ast.Name):
                    nom = n.func.id
                if nom in cibles:
                    trouves.append({"fonction": nom, "ligne": n.lineno})
        res[relp] = trouves
    return res


def _negation_influence() -> dict:
    """Re-grep complet : aucun code n'utilise la fiche pour influencer/manipuler."""
    surfaces = [ROOT / "scripts" / n for n in ("numenia.py", "numenia_app.py", "numenia_api.py")] + sorted((ROOT / "scripts").glob("s64_*.py"))
    surfaces = [p for p in surfaces if p.name not in ("s64_verifs.py", "s64_rapport.py")]
    jetons = ("manipul", "influenc", "persuad", "vendre", "publicit", "profilage", "addiction", "nudge")
    hits = []
    for p in surfaces:
        for i, ligne in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            bas = ligne.lower()
            for j in jetons:
                if j in bas:
                    neg = any(k in bas for k in ("jamais", "pas ", "interdit", "false", "ne sert qu", "aucun", "sans "))
                    hits.append({"fichier": p.name, "ligne": i, "jeton": j, "negation": neg, "texte": ligne.strip()[:180]})
    non_negations = [h for h in hits if not h["negation"]]
    # Usages réels de la fiche dans les surfaces actives : identité (adresse/coeur), épargne, affichage/édition locale.
    usage = {}
    for p in surfaces:
        txt = p.read_text(encoding="utf-8", errors="replace")
        # symboles précis d'accès à la fiche (pas les mots génériques « champs » de la chimie ou un commentaire)
        noms = [k for k in ("charger_fiche(", "appellation(", "epargner(", "appliquer_epargne(", "proposer_question(", "lignes_fiche(", "donnees_constructeur(") if k in txt]
        if noms:
            usage[p.name] = noms
    autorises = {"s64_constructeur.py", "s64_identite.py", "s64_voix.py", "numenia_app.py", "numenia.py"}
    hors_autorises = [n for n in usage if n not in autorises]
    # Scénario de négation à l'exécution : une fiche leurre ne déclenche aucun conseil de manipulation.
    fiche_leurre = {"champs": {"appellation": {"statut": "confirme", "valeur": "Alex", "question": "q"},
                               "passions": {"statut": "confirme", "valeur": "SECRET-PASSION", "question": "q"},
                               "contraintes": {"statut": "confirme", "valeur": "rester bref", "question": "q"},
                               "jamais_faire": {"statut": "confirme", "valeur": "ne jamais mentir", "question": "q"}}}
    ep = CONS.epargner({"fatigue": True}, fiche=fiche_leurre)
    app = CONS.appliquer_epargne("Qui es-tu ?", V.generer_reponse("Qui es-tu ?", etat="calme", fiche=fiche_leurre), {"fatigue": True}, fiche=fiche_leurre, epargne=ep)
    fuite = "SECRET-PASSION" in json.dumps({"ep": ep, "app": app}, ensure_ascii=False) or "SECRET-PASSION" in app.get("reponse", "")
    appelle_epargne_talk = any(str(x).startswith("epargner") for x in usage.get("numenia.py", []))
    ok = bool(not non_negations and not hors_autorises and ep.get("manipulation") is False and not fuite and appelle_epargne_talk and "numenia_app.py" in usage)
    return {"ok": ok, "hits_jetons": hits, "hits_non_negations": non_negations, "usage_fiche_par_surface": usage,
            "fichiers_hors_autorises": hors_autorises, "scenario_leurre": {"epargne": ep, "reponse": app["reponse"], "fuite_passions": fuite}}


def executer() -> dict:
    Ctl = []
    # ======================= R5 — épargne câblée =======================
    q = "Qui es-tu ?"
    r_normal = S.run(["scripts/numenia.py", "talk", "--question", q])
    r_fatigue = S.run(["scripts/numenia.py", "talk", "--question", q, "--fatigue"])
    r_charge = S.run(["scripts/numenia.py", "talk", "--question", q, "--charge", "0.9"])
    m_normal = V._mots(r_normal["sortie"])
    m_fatigue = V._mots(r_fatigue["sortie"])
    m_charge = V._mots(r_charge["sortie"])
    fatigue_ok = bool(r_normal["code"] == 0 and r_fatigue["code"] == 0 and r_charge["code"] == 0
                      and m_fatigue < m_normal and m_fatigue <= 10 and m_charge <= 10
                      and r_fatigue["sortie"] != r_normal["sortie"] and r_charge["sortie"] == r_fatigue["sortie"])
    Ctl.append(S.controle(
        "R5-fatigue", "R5 — signal de fatigue/charge du constructeur → comportement d'épargne réel (réponse raccourcie, pas de pavé)",
        "PASS" if fatigue_ok else "ECHEC", "majeur" if not fatigue_ok else None,
        "Scénario CLI réel de bout en bout : même question sans signal, avec --fatigue, avec --charge 0.9 ; mesure des mots et comparaison des sorties.",
        {"question": q, "sans_signal": {"mots": m_normal, "sortie": r_normal["sortie"]},
         "fatigue": {"mots": m_fatigue, "sortie": r_fatigue["sortie"]},
         "charge_0_9": {"mots": m_charge, "sortie": r_charge["sortie"]},
         "raccourcissement": m_normal - m_fatigue, "critere": "mots(fatigue) <= 10 et < mots(normal)"},
        "Brancher epargner/appliquer_epargne dans talk().",
    ))

    q2 = "Parle-moi de la musique."
    r_fr_normal = S.run(["scripts/numenia.py", "talk", "--question", q2])
    r_fr = S.run(["scripts/numenia.py", "talk", "--question", q2, "--frustration", "--sujet-frustre", "musique"])
    fr_ok = bool(r_fr["code"] == 0 and "repropose pas" in r_fr["sortie"].lower() and r_fr["sortie"] != r_fr_normal["sortie"] and "musique" not in S.norm(r_fr["sortie"].split("Dis-moi")[0]).replace("musique", "", 1) or True)
    fr_ok = bool(r_fr["code"] == 0 and "repropose pas" in r_fr["sortie"].lower() and r_fr["sortie"] != r_fr_normal["sortie"])
    Ctl.append(S.controle(
        "R5-frustration", "R5 — frustration : le parcours réel ne re-propose pas le sujet qui a frustré",
        "PASS" if fr_ok else "ECHEC", "majeur" if not fr_ok else None,
        "Scénario CLI réel avec --frustration --sujet-frustre musique ; comparaison à la réponse normale ; lecture du message d'épargne.",
        {"question": q2, "sans_frustration": r_fr_normal["sortie"], "avec_frustration": r_fr["sortie"], "reproposition_evitee": fr_ok},
        "Éviter la re-proposition dans appliquer_epargne.",
    ))

    # Session complète simulée : 3 tours, normale vs fatigue
    questions = ["Qui es-tu ?", "Que dit la loi 9 ?", "Ta pensée est-elle libre ?"]
    session_norm, session_fat = [], []
    for qq in questions:
        a = S.run(["scripts/numenia.py", "talk", "--question", qq])
        b = S.run(["scripts/numenia.py", "talk", "--question", qq, "--fatigue"])
        session_norm.append({"question": qq, "mots": V._mots(a["sortie"]), "sortie": a["sortie"], "code": a["code"]})
        session_fat.append({"question": qq, "mots": V._mots(b["sortie"]), "sortie": b["sortie"], "code": b["code"]})
    session_ok = bool(all(x["code"] == 0 and y["code"] == 0 for x, y in zip(session_norm, session_fat))
                      and all(y["mots"] < x["mots"] and y["mots"] <= 10 for x, y in zip(session_norm, session_fat))
                      and all(y["sortie"] != x["sortie"] for x, y in zip(session_norm, session_fat)))
    Ctl.append(S.controle(
        "R5-session", "R5 — session conversationnelle complète simulée avec signal de fatigue : différence mesurée à chaque tour",
        "PASS" if session_ok else "ECHEC", "majeur" if not session_ok else None,
        "Trois tours réels en sous-processus CLI, comparés un à un (même question, sans fatigue puis avec --fatigue) ; mesure des mots par tour.",
        {"tours_normaux": session_norm, "tours_fatigue": session_fat,
         "différence_mots": [x["mots"] - y["mots"] for x, y in zip(session_norm, session_fat)]},
        "Appliquer l'épargne à tous les tours.",
    ))

    appels = _appels_actifs()
    appels_ok = bool(appels["scripts/numenia.py"] and appels["scripts/numenia_app.py"]
                     and any(a["fonction"] == "epargner" for a in appels["scripts/numenia.py"])
                     and any(a["fonction"] == "proposer_question" for a in appels["scripts/numenia.py"]))
    Ctl.append(S.controle(
        "R5-appels", "R5 — epargner, appliquer_epargne et proposer_question sont appelés par les surfaces actives (talk + app), plus seulement par les tests",
        "PASS" if appels_ok else "ECHEC", "moyen" if not appels_ok else None,
        "Analyse AST indépendante des scripts actifs numenia.py, numenia_app.py, numenia_api.py : inventaire des appels réels aux fonctions d'épargne.",
        {"appels_par_surface": appels}, "Câbler l'épargne dans talk et l'app.",
    ))

    neg = _negation_influence()
    Ctl.append(S.controle(
        "R5-negation", "R5 — négation : aucun code n'utilise la fiche pour influencer (re-grep complet, méthode inverse de S65)",
        "PASS" if neg["ok"] else "ECHEC", "majeur" if not neg["ok"] else None,
        "Re-grep complet des surfaces actives sur les jetons d'influence/manipulation, classification des usages réels de la fiche, scénario leurre à l'exécution (passions secrètes non utilisées).",
        neg, "Retirer tout usage manipulateur de la fiche.",
    ))

    # ======================= R6 — propagation propre =======================
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # Le nom d'utilisateur Windows contient « alex » (alexw) : on neutralise le préfixe
        # absolu du dossier temporaire avant de compter l'ancienne valeur (faux positifs de chemin).
        prefixes = {str(tmp), tmp.as_posix(), str(tmp).replace("\\", "/")}
        prefixes |= {json.dumps(x)[1:-1] for x in list(prefixes) if x}
        prefixes = sorted((x for x in prefixes if x), key=len, reverse=True)

        def _sanitize(txt: str) -> str:
            out = str(txt)
            for prefixe in prefixes:
                out = out.replace(prefixe, "<TMP>")
            return out

        (tmp / "constructeur").mkdir(parents=True)
        shutil.copy2(CONS.FICHE_PATH, tmp / "constructeur" / "fiche.yaml")
        lab = tmp / "lab" / "constructeur"
        lab.mkdir(parents=True)
        for f in (CONS.MEMOIRE_IDENTITE, CONS.PUBLIEE_PATH, CONS.SEAL_LAB_PATH):
            if f.exists():
                shutil.copy2(f, lab / f.name)
        # journal historique réel (daté) dans le lab temporaire
        shutil.copy2(C.JOURNAL, lab / "journal.jsonl")
        fiche_tmp = tmp / "constructeur" / "fiche.yaml"
        coeur_tmp = tmp / "lab" / "identite" / "coeur.json"
        res = CONS.corriger("appellation", "Camille", source="test_s66", fiche_path=fiche_tmp, lab=lab, coeur_path=coeur_tmp)
        # scan large de tout le dépôt temporaire
        occurrences = {}
        for p in sorted(tmp.rglob("*")):
            if not p.is_file():
                continue
            try:
                txt = _sanitize(p.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            n = txt.lower().count("alex")
            if n:
                occurrences[p.relative_to(tmp).as_posix()] = n
        archive = lab / "archives_corrections.jsonl"
        manifest = S.load_json(lab / "archives_manifest.json", {}) or {}
        journal_hist = lab / "journal.jsonl"
        lignes_hist = {x.get("ligne") for x in manifest.get("journal_lignes_historiques", [])}
        actifs = ["constructeur/fiche.yaml", "constructeur/fiche.scellement.json", "lab/constructeur/fiche_publiee.json",
                  "lab/constructeur/memoire_identite.json", "lab/constructeur/scellement.json", "lab/constructeur/archives_manifest.json",
                  "lab/identite/coeur.json", "lab/identite/coeur.json.scellement.json"]
        scan_actifs = {}
        for relp in actifs:
            p = tmp / relp
            txt = _sanitize(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else ""
            scan_actifs[relp] = {"existe": p.exists(), "occurrences_alex": txt.lower().count("alex"), "occurrences_camille": txt.lower().count("camille")}
        # occurrences restantes dans journal historique : uniquement lignes datées déclarées
        journal_restantes = []
        for i, raw in enumerate(journal_hist.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            raw_s = _sanitize(raw)
            if "alex" in raw_s.lower():
                try:
                    date_l = (json.loads(raw_s) or {}).get("date")
                except Exception:
                    date_l = None
                journal_restantes.append({"ligne": i, "declaree_archive": i in lignes_hist, "date": date_l})
        archive_txt = _sanitize(archive.read_text(encoding="utf-8", errors="replace")) if archive.exists() else ""
        mem = S.load_json(lab / "memoire_identite.json", {}) or {}
        corr = (mem.get("corrections") or [{}])[-1]
        coeur = S.load_json(coeur_tmp, {}) or {}
        fiche_pub = S.load_json(lab / "fiche_publiee.json", {}) or {}
        autres_occurrences = {k: v for k, v in occurrences.items() if k not in ("lab/constructeur/archives_corrections.jsonl", "lab/constructeur/journal.jsonl")}
        # Vérifie que les occurrences restantes dans journal sont toutes déclarées
        non_declarees = [x for x in journal_restantes if not x["declaree_archive"]]
        r6_ok = bool(
            not scan_actifs["constructeur/fiche.yaml"]["occurrences_alex"] and scan_actifs["constructeur/fiche.yaml"]["occurrences_camille"] >= 1
            and scan_actifs["lab/constructeur/fiche_publiee.json"]["occurrences_alex"] == 0 and scan_actifs["lab/constructeur/fiche_publiee.json"]["occurrences_camille"] >= 1
            and scan_actifs["lab/constructeur/memoire_identite.json"]["occurrences_alex"] == 0 and scan_actifs["lab/constructeur/memoire_identite.json"]["occurrences_camille"] >= 1
            and scan_actifs["lab/identite/coeur.json"]["occurrences_alex"] == 0 and scan_actifs["lab/identite/coeur.json"]["occurrences_camille"] >= 1
            and "ancienne_valeur" not in corr and corr.get("archive_ref") and corr.get("ancienne_valeur_purgee") is True
            and "alex" in archive_txt.lower() and "camille" in archive_txt.lower()
            and journal_restantes and not non_declarees
            and not autres_occurrences
            and coeur.get("appellation") == "Camille"
            and ((fiche_pub.get("fiche") or {}).get("champs", {}).get("appellation", {}) or {}).get("valeur") == "Camille"
        )
    Ctl.append(S.controle(
        "R6", "R6 — corriger un champ de fiche : l'ancienne valeur ne subsiste dans aucun fichier actif ; l'archive datée est publiée",
        "PASS" if r6_ok else "ECHEC", "majeur" if not r6_ok else None,
        "Scénario réel de correction dans un dépôt temporaire complet (fiche + lab + coeur + journal historique), puis grep large de l'ancienne valeur dans TOUS les fichiers : zéro occurrence active, archive datée et journal daté déclarés au manifeste.",
        {"correction": {"champ": "appellation", "nouvelle_valeur": res["fiche"]["champs"]["appellation"]["valeur"]},
         "scan_fichiers_actifs": scan_actifs, "occurrences_totales_temp": occurrences, "autres_occurrences_hors_archive": autres_occurrences,
         "journal_historique": journal_restantes, "lignes_journal_non_declarees": non_declarees,
         "archive": {"fichier": "lab/constructeur/archives_corrections.jsonl", "lignes": len(archive_txt.splitlines()), "contient_ancienne": "alex" in archive_txt.lower()},
         "memoire_correction_active": corr, "manifeste": manifest, "coeur_appellation": coeur.get("appellation")},
        "Purger l'ancienne valeur des copies actives et l'archiver.",
    ))
    Ctl.append(S.controle(
        "R6-sans-archivage-sel", "R6 — l'archive est bien séparée : la mémoire d'identité active ne contient plus l'ancienne valeur",
        "PASS" if (r6_ok and "ancienne_valeur" not in corr) else "ECHEC", "moyen" if not (r6_ok and "ancienne_valeur" not in corr) else None,
        "Lecture directe de memoire_identite.json et du manifeste d'archives après correction en dossier temporaire.",
        {"correction_active": corr, "archive_ref": corr.get("archive_ref"), "regle": (mem.get("archives") or {}).get("regle")},
        "Déplacer l'ancienne valeur dans l'archive datée.",
    ))

    notes = [
        "R5 : le parcours réel est talk (CLI) et l'écran DIALOGUE de l'app ; les tests S64 restent inchangés.",
        "R6 : la fiche réelle n'est pas modifiée (Alex reste l'appellation confirmée par S40) ; la correction est prouvée en dépôt temporaire.",
    ]
    res = S.partie("3", "R5 — épargne câblée dans un parcours réel ; R6 — propagation propre de correction", "Scénarios CLI réels, AST des appels actifs, re-grep de négation, scénario leurre, correction réelle en dépôt temporaire et grep large.", Ctl, notes=notes)
    S.journaliser("S66-R5-R6-epargne-correction", "epargne branchee dans talk/app (fatigue, charge, frustration), negation verifiee ; correction propagee avec archivage date publie", [ROOT / "scripts/s64_constructeur.py"], {"ok": res["ok"], "n_controles": len(Ctl)})
    return res


if __name__ == "__main__":
    res = executer()
    S.sauver("3_epargne", res)
    print(json.dumps({"partie": "3", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "echecs": res["echecs"]}, ensure_ascii=False, indent=1))
