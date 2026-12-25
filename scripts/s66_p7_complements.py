#!/usr/bin/env python3
"""S66 Partie 7 (compléments post-audit) — R5 complet talk/app/API + bascule visible au clic OS."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_voix as V  # noqa: E402


def _sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _mots(t: str) -> int:
    return len([x for x in str(t or "").split() if any(c.isalnum() for c in x)])


def _test_app() -> dict:
    import tkinter as tk
    import numenia_app as W

    tmp = Path(tempfile.mkdtemp(prefix="s66_p7_app_"))
    lab = tmp / "lab"
    lab.mkdir(parents=True, exist_ok=True)
    avant = {str(p.relative_to(ROOT)): _sha(p) for p in (ROOT / "data/lab/s64/constructeur/conversations.json", ROOT / "data/lab/s64/memoire.jsonl",
                                                          ROOT / "data/lab/s64/constructeur/memoire_identite.json")}
    old_lab, old_mem = CONS.LAB_DIR, W.MEM.MEMOIRE_PATH
    CONS.LAB_DIR = lab
    W.MEM.MEMOIRE_PATH = tmp / "memoire.jsonl"
    root = tk.Tk()
    root.withdraw()
    res = {}
    try:
        app = W.ApplicationPC(root, auto=False)
        app.afficher("dialogue")
        root.update_idletasks()
        root.update()
        question = "Raconte-moi ta naissance"
        # A) témoin sans épargne
        app.dlg_question.delete(0, "end")
        app.dlg_question.insert(0, question)
        app.dlg_fatigue.set(False)
        app.dlg_frustration.set(False)
        app.dlg_sujet_frustre.delete(0, "end")
        app.dlg_proposer_question.set(False)
        app.dlg_conversation.delete(0, "end")
        app.dlg_conversation.insert(0, "s66-app-temoin")
        app._ui_dlg_repondre()
        rep_temoin = app.dlg_reponse.get("1.0", "end").strip()
        # B) fatigue : réponse raccourcie + info
        app.dlg_fatigue.set(True)
        app.dlg_conversation.delete(0, "end")
        app.dlg_conversation.insert(0, "s66-app-fatigue")
        app._ui_dlg_repondre()
        rep_fatigue = app.dlg_reponse.get("1.0", "end").strip()
        info_fatigue = app.dlg_info.cget("text")
        res["fatigue"] = {"temoin": rep_temoin, "reponse": rep_fatigue, "mots_temoin": _mots(rep_temoin), "mots_reponse": _mots(rep_fatigue),
                          "info": info_fatigue, "ok": bool(_mots(rep_fatigue) < _mots(rep_temoin) and "fatigue=oui" in info_fatigue)}
        # C) frustration : pas de re-proposition du sujet
        app.dlg_fatigue.set(False)
        app.dlg_frustration.set(True)
        app.dlg_sujet_frustre.delete(0, "end")
        app.dlg_sujet_frustre.insert(0, "travail")
        app.dlg_question.delete(0, "end")
        app.dlg_question.insert(0, "Parle-moi du travail")
        app._ui_dlg_repondre()
        rep_frust = app.dlg_reponse.get("1.0", "end").strip()
        res["frustration"] = {"reponse": rep_frust, "info": app.dlg_info.cget("text"),
                              "ok": bool("repropose pas" in rep_frust.lower() and "travail" in rep_frust.lower())}
        # D) question personnelle : 1 max par conversation (même conversation deux fois)
        app.dlg_frustration.set(False)
        app.dlg_sujet_frustre.delete(0, "end")
        app.dlg_question.delete(0, "end")
        app.dlg_question.insert(0, "Qui es-tu ?")
        app.dlg_proposer_question.set(False)
        app.dlg_conversation.delete(0, "end")
        app.dlg_conversation.insert(0, "s66-app-conv")
        app._ui_dlg_repondre()
        rep_sans_q = app.dlg_reponse.get("1.0", "end").strip()
        app.dlg_proposer_question.set(True)
        app._ui_dlg_repondre()
        rep_q1 = app.dlg_reponse.get("1.0", "end").strip()
        info_q1 = app.dlg_info.cget("text")
        app._ui_dlg_repondre()
        rep_q2 = app.dlg_reponse.get("1.0", "end").strip()
        info_q2 = app.dlg_info.cget("text")
        ajout1 = rep_q1[len(rep_sans_q):].strip() if rep_q1.startswith(rep_sans_q) else rep_q1
        ajout2 = rep_q2[len(rep_sans_q):].strip() if rep_q2.startswith(rep_sans_q) else rep_q2
        res["question_perso"] = {"sans": rep_sans_q, "avec_1": rep_q1, "avec_2": rep_q2, "ajout_1": ajout1, "ajout_2": ajout2,
                                 "info_1": info_q1, "info_2": info_q2,
                                 "ok": bool(ajout1 and "?" in ajout1 and ajout2 == "" and "question perso : oui" in info_q1 and "question perso : non" in info_q2)}
        res["appels_source_app"] = "CONS.preparer_tour" in (ROOT / "scripts/numenia_app.py").read_text(encoding="utf-8")
    finally:
        root.destroy()
        CONS.LAB_DIR = old_lab
        W.MEM.MEMOIRE_PATH = old_mem
    apres = {str(p.relative_to(ROOT)): _sha(p) for p in (ROOT / "data/lab/s64/constructeur/conversations.json", ROOT / "data/lab/s64/memoire.jsonl",
                                                          ROOT / "data/lab/s64/constructeur/memoire_identite.json")}
    res["originaux_intacts"] = avant == apres
    shutil.rmtree(tmp, ignore_errors=True)
    res["ok"] = bool(res.get("fatigue", {}).get("ok") and res.get("frustration", {}).get("ok") and res.get("question_perso", {}).get("ok")
                     and res.get("originaux_intacts") and res.get("appels_source_app"))
    return res


def _test_api() -> dict:
    import numenia_api as API

    tmp = Path(tempfile.mkdtemp(prefix="s66_p7_api_"))
    lab = tmp / "lab"
    lab.mkdir(parents=True, exist_ok=True)
    avant = _sha(ROOT / "data/lab/s64/constructeur/conversations.json")
    old_lab = CONS.LAB_DIR
    old_dir, old_tts, old_journal = API.PAROLE_DIR, API.C.tts_piper, API.C.journaliser
    CONS.LAB_DIR = lab
    API.PAROLE_DIR = tmp / "parole"
    API.PAROLE_DIR.mkdir(parents=True, exist_ok=True)
    API.C.tts_piper = lambda texte, wav_path: {"octets": 123, "voix": "stub", "moteur": "stub-s66"}  # type: ignore[attr-defined]
    API.C.journaliser = lambda *a, **k: {"ok": True}  # type: ignore[attr-defined]

    def _appel(client, **payload):
        r = client.post("/parler", json=payload, headers={"Authorization": "Bearer test-s66", "Content-Type": "application/json"})
        try:
            return r.status_code, r.get_json()
        except Exception:
            return r.status_code, {}

    res = {}
    try:
        app = API.creer_app(token="test-s66")
        client = app.test_client()
        q = "Voici une phrase assez longue pour dépasser dix mots dans le test de l'épargne locale."
        code_t, d_t = _appel(client, texte=q)
        code_f, d_f = _appel(client, texte=q, fatigue=True)
        et_t = d_t.get("epargne") or {}
        et_f = d_f.get("epargne") or {}
        res["fatigue"] = {"temoin": d_t.get("texte"), "reponse": d_f.get("texte"), "mots_temoin": _mots(d_t.get("texte", "")),
                          "mots_reponse": _mots(d_f.get("texte", "")), "epargne_temoin": et_t, "epargne_fatigue": et_f,
                          "ok": bool(code_t == 200 and code_f == 200 and d_t.get("ok") and d_f.get("ok") and et_t.get("fatigue") is False
                                     and et_f.get("fatigue") is True and _mots(d_f.get("texte", "")) < _mots(d_t.get("texte", "")))}
        code_fr, d_fr = _appel(client, texte="Parle-moi du travail", frustration=True, sujet_frustre="travail")
        et_fr = d_fr.get("epargne") or {}
        res["frustration"] = {"reponse": d_fr.get("texte"), "epargne": et_fr,
                              "ok": bool(code_fr == 200 and et_fr.get("frustration") is True and et_fr.get("reproposition_evitee") is True
                                         and "repropose pas" in str(d_fr.get("texte", "")).lower())}
        code_q1, d_q1 = _appel(client, texte="Qui es-tu ?", proposer_question=True, conversation_id="s66-api-conv")
        code_q2, d_q2 = _appel(client, texte="Qui es-tu ?", proposer_question=True, conversation_id="s66-api-conv")
        res["question_perso"] = {"q1": d_q1.get("question_personnelle"), "q2": d_q2.get("question_personnelle"), "texte_1": d_q1.get("texte"),
                                 "ok": bool(code_q1 == 200 and code_q2 == 200 and d_q1.get("question_personnelle") and d_q2.get("question_personnelle") is None)}
        src = (ROOT / "scripts/numenia_api.py").read_text(encoding="utf-8")
        res["appels_source_api"] = "CONS.preparer_tour" in src
    finally:
        CONS.LAB_DIR = old_lab
        API.PAROLE_DIR, API.C.tts_piper, API.C.journaliser = old_dir, old_tts, old_journal
    apres = _sha(ROOT / "data/lab/s64/constructeur/conversations.json")
    res["originaux_intacts"] = avant == apres
    shutil.rmtree(tmp, ignore_errors=True)
    res["ok"] = bool(res.get("fatigue", {}).get("ok") and res.get("frustration", {}).get("ok") and res.get("question_perso", {}).get("ok")
                     and res.get("originaux_intacts") and res.get("appels_source_api"))
    return res


def _test_cli() -> dict:
    conv = ROOT / "data/lab/s64/constructeur/conversations.json"
    sauve = conv.read_bytes() if conv.exists() else None
    avant_mem = _sha(ROOT / "data/lab/s64/memoire.jsonl")
    res = {}
    try:
        q = "Raconte-moi ta naissance"
        r_t = S.run(["scripts/numenia.py", "talk", "--question", q], timeout=90)
        r_f = S.run(["scripts/numenia.py", "talk", "--question", q, "--fatigue"], timeout=90)
        t_t, t_f = r_t.get("sortie", ""), r_f.get("sortie", "")
        res["fatigue"] = {"code_temoin": r_t.get("code"), "code_fatigue": r_f.get("code"), "temoin": t_t[-400:], "fatigue": t_f[-400:],
                          "mots_temoin": _mots(t_t), "mots_fatigue": _mots(t_f),
                          "ok": bool(r_t.get("code") == 0 and r_f.get("code") == 0 and _mots(t_f) < _mots(t_t))}
        r_fr = S.run(["scripts/numenia.py", "talk", "--question", "Parle-moi du travail", "--frustration", "--sujet-frustre", "travail"], timeout=90)
        t_fr = r_fr.get("sortie", "")
        res["frustration"] = {"code": r_fr.get("code"), "sortie": t_fr[-500:],
                              "ok": bool(r_fr.get("code") == 0 and "repropose pas" in t_fr.lower() and "travail" in t_fr.lower())}
        r_q1 = S.run(["scripts/numenia.py", "talk", "--question", "Qui es-tu ?", "--proposer-question", "--conversation-id", "s66-cli-conv"], timeout=90)
        r_q2 = S.run(["scripts/numenia.py", "talk", "--question", "Qui es-tu ?", "--proposer-question", "--conversation-id", "s66-cli-conv"], timeout=90)
        t1, t2 = r_q1.get("sortie", ""), r_q2.get("sortie", "")
        res["question_perso"] = {"sortie_1": t1[-400:], "sortie_2": t2[-400:], "mots_1": _mots(t1), "mots_2": _mots(t2),
                                 "ok": bool(r_q1.get("code") == 0 and r_q2.get("code") == 0 and "?" in t1 and _mots(t1) > _mots(t2) and "?" not in t2)}
        src = (ROOT / "scripts/numenia.py").read_text(encoding="utf-8")
        res["appels_source_cli"] = "CONS.preparer_tour" in src
    finally:
        if sauve is not None:
            conv.write_bytes(sauve)
        elif conv.exists():
            conv.unlink()
    res["conversations_restaurees"] = (_sha(conv) == (hashlib.sha256(sauve).hexdigest() if sauve is not None else None))
    res["memoire_s64_a_grandi"] = _sha(ROOT / "data/lab/s64/memoire.jsonl") != avant_mem
    res["ok"] = bool(res.get("fatigue", {}).get("ok") and res.get("frustration", {}).get("ok") and res.get("question_perso", {}).get("ok")
                     and res.get("appels_source_cli") and res.get("conversations_restaurees"))
    return res


def executer() -> dict:
    Ctl = []
    app = _test_app()
    Ctl.append(S.controle(
        "R5-app-complet", "R5/D2-04 — app DIALOGUE : fatigue raccourcit la réponse, frustration évite la re-proposition du sujet, question personnelle limitée à 1 par conversation ; fichiers réels intacts",
        "PASS" if app.get("ok") else "ECHEC", "moyenne" if not app.get("ok") else None,
        "Fenêtre Tk headless réelle, appels réels de _ui_dlg_repondre sur les widgets (cases fatigue/frustration, sujet, conversation), lab et mémoire redirigés vers un dossier temporaire ; comparaison des réponses et du libellé d'information ; sha256 des originaux avant/après.",
        app, "Câbler _ui_dlg_repondre via CONS.preparer_tour.",
    ))
    api = _test_api()
    Ctl.append(S.controle(
        "R5-api-complet", "R5/D2-04 — API POST /parler : même parcours d'épargne (fatigue, frustration, 1 question perso max) ; route réelle testée avec TTS local simulé et conversations en dossier temporaire",
        "PASS" if api.get("ok") else "ECHEC", "moyenne" if not api.get("ok") else None,
        "Client de test Flask sur la route réelle POST /parler avec jeton local ; TTS Piper remplacé par un stub local et journalisation neutralisée pour le test ; conversations dans un dossier temporaire ; réponses et drapeaux épargne comparés.",
        api, "Câbler POST /parler via CONS.preparer_tour.",
    ))
    cli = _test_cli()
    Ctl.append(S.controle(
        "R5-cli-complet", "R5/D2-04 — CLI talk : --fatigue raccourcit, --frustration/--sujet-frustre évite la re-proposition, --proposer-question pose une seule question personnelle par conversation",
        "PASS" if cli.get("ok") else "ECHEC", "moyenne" if not cli.get("ok") else None,
        "Sous-processus réels `numenia.py talk` (4 appels) ; comparaison des sorties ; fichier conversations.json sauvegardé/restauré autour du test ; mémoire S64 conserve les tours originaux.",
        cli, "Câbler talk via CONS.preparer_tour.",
    ))
    e106 = S.load_json(S.LAB / "e1_06_clic_reel.json", {}) or {}
    b = ((e106.get("etapes") or {}).get("bascule_chimie") or {})
    basc_ok = bool(e106.get("ok") and b.get("ok") and b.get("reponse_changee") and b.get("reponse_avant") != b.get("reponse_apres"))
    Ctl.append(S.controle(
        "R7-bascule-reponse", "R7/E1-03 — la bascule de profil au clic souris OS réel change la réponse affichée (avant ≠ après), pas seulement le fichier d'état",
        "PASS" if basc_ok else "ECHEC", "moyenne" if not basc_ok else None,
        "Lecture de la preuve de clic OS réel data/lab/s66/e1_06_clic_reel.json : clics SetCursorPos/mouse_event sur l'onglet CHIMIE puis « activer urgence » ; comparaison des zones réponse avant/après et de etat_actif.",
        {"preuve": "data/lab/s66/e1_06_clic_reel.json", "bascule_chimie": b, "originaux_intacts": e106.get("originaux_intacts")},
        "Relire la réponse affichée après la bascule.",
    ))
    notes = ["Complément post-audit : ferme le câblage R5/D2-04 sur les trois surfaces talk, app, API avec un parcours partagé CONS.preparer_tour.",
             "La bascule CHIMIE au clic OS réel est prouvée avec changement de réponse visible, ce qui aligne E1-03 et lève la limite de méthode de R7-bascule."]
    res = S.partie("7", "Compléments post-audit — R5 talk/app/API complet et bascule visible au clic OS", "Scénarios réels app/API/CLI, fichiers temporaires ou restaurés, preuve OS.", Ctl, notes=notes)
    S.journaliser("S66-R5-complet-bascule-reponse", "R5 cable dans talk, app et API via preparer_tour (fatigue, frustration, 1 question perso max) ; bascule chimie au clic OS change la reponse affichee", [S.LAB / "partie_7_complements.json"], {"ok": res["ok"], "n_controles": len(Ctl)})
    return res


if __name__ == "__main__":
    res = executer()
    S.sauver("7_complements", res)
    print(json.dumps({"partie": "7", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
