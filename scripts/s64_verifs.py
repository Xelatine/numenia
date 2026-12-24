#!/usr/bin/env python3
"""S64 — verifications finales de la naissance.

Ecrit data/lab/s64/verifications.json, data/lab/s64/loi9.json et
data/lab/s64/loi9.jsonl.  Aucun artefact S40/S43/S56/S54/S46b/S61/S62 n'est
modifie.  Toutes les verifications sont rejouees a la demande (pas de cache).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s64_verifs.py
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402
import s64_biographie as BIO  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_interfaces as IF  # noqa: E402
import s64_rendu as R  # noqa: E402
import s64_voix as V  # noqa: E402

LAB = C.LAB
ORIGIN_ATTENDU = C.ORIGIN_ATTENDU
BASELINE_S62 = "f71fb2a"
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


def _safe(fn):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "erreur": f"{type(exc).__name__}: {exc}"}


def _run(cmd: list[str]) -> dict:
    p = subprocess.run([sys.executable, *cmd], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"code": p.returncode, "sortie": (p.stdout or "").strip(), "erreur": (p.stderr or "").strip()[-400:]}


# ---------------------------------------------------------------------------
# A — liberte de pensee / rendu ecrit
# ---------------------------------------------------------------------------

def verifier_rendu_cli() -> dict:
    defaut = _run(["scripts/numenia.py", "talk", "--surface", "putain de sortie"])
    brut = _run(["scripts/numenia.py", "talk", "--brut", "--surface", "putain de sortie"])
    voix = _run(["scripts/numenia.py", "talk", "--canal", "voix", "--surface", "putain de sortie"])
    citation = _run(["scripts/numenia.py", "talk", "--citation", "--surface", "putain"])
    talk_brut = _run(["scripts/numenia.py", "talk", "--brut"])
    cmd_ok = (ROOT / "numenia.cmd").exists() and "numenia.py" in (ROOT / "numenia.cmd").read_text(encoding="utf-8", errors="replace")
    ok = bool(
        defaut["code"] == 0
        and defaut["sortie"] == "p****n de sortie"
        and brut["code"] == 0
        and "putain de sortie" in brut["sortie"]
        and "p****n" not in brut["sortie"]
        and voix["code"] == 0
        and voix["sortie"] == "putain de sortie"
        and citation["code"] == 0
        and citation["sortie"] == "« putain »"
        and talk_brut["code"] == 0
        and "Numenia" in talk_brut["sortie"]
        and "pensee" not in talk_brut["sortie"].lower()
        and cmd_ok
    )
    return {
        "ok": ok,
        "defaut": defaut,
        "brut": brut,
        "voix": voix,
        "citation": citation,
        "talk_brut": {"code": talk_brut["code"], "sortie": talk_brut["sortie"][:240]},
        "lanceur_cmd": cmd_ok,
    }


def verifier_rendu() -> dict:
    table = R.verifier_table()
    archi = R.verifier_architecture()
    # Capacite d'extension / desactivation (sans modifier la table reelle).
    table_test = [{"mot": "putain", "masque": "p****n"}, {"mot": "merde", "masque": "m***e"}]
    extension = R.appliquer_rendu("merde et putain", table=table_test, actif=True)
    desactive = R.appliquer_rendu("putain", table=table_test, actif=False)
    cli = verifier_rendu_cli()
    doctrine_ok = bool(
        R.DOCTRINE["principe"]
        and "aucun filtre" in R.DOCTRINE["voix"].lower()
        and "avant affichage" in json.dumps(R.DOCTRINE["pipeline"], ensure_ascii=False)
        and cli["ok"]
    )
    ok = bool(table["ok"] and archi["ok"] and extension == "m***e et p****n" and desactive == "putain" and doctrine_ok)
    return {"ok": ok, "table_scellee_publiee_visible": table, "architecture": archi, "extension": extension, "desactivation": desactive, "cli": cli, "doctrine": R.DOCTRINE}


# ---------------------------------------------------------------------------
# B — identite, biographie, voix, chimie
# ---------------------------------------------------------------------------

def verifier_identite_ligne_depuis_fiche() -> dict:
    coeur = C.load_json(ID.COEUR_PATH, {}) or {}
    actuel = (coeur.get("les_7_lignes") or [None] * 5)[4]
    echantillon = {"champs": {"appellation": {"valeur": "Alex-test", "statut": "confirme"}}}
    ligne = ID.ligne_constructeur(echantillon)
    ok = bool(actuel == "Mon constructeur est Alex — je lui obéis sur les actions, jamais sur la pensée" and ligne == "Mon constructeur est Alex-test — je lui obéis sur les actions, jamais sur la pensée")
    return {"ok": ok, "ligne_5_actuelle": actuel, "ligne_5_si_fiche_corrigee": ligne, "regle": "la ligne 5 du coeur est remplie depuis la fiche du constructeur"}


def verifier_biographie_journaux() -> dict:
    """Les journaux sources S61/S62 ne sont pas modifies par S64."""
    p = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "data/lab/s61/journal.jsonl", "data/lab/s62/journal.jsonl"], cwd=str(ROOT), capture_output=True)
    return {"ok": p.returncode == 0, "journaux_s61_s62_inchanges": p.returncode == 0}


def verifier_chimie() -> dict:
    return CH.verifier_chimie()


# ---------------------------------------------------------------------------
# C — fiche du constructeur
# ---------------------------------------------------------------------------

def verifier_constructeur_scenarios() -> dict:
    """Scenarios en dossier temporaire : hypotheses, confirmation, correction propagee, 1 question max."""
    base = CONS.verifier_fiche()
    sha_avant = C.sha256_file(CONS.FICHE_PATH)
    sha_coeur_avant = C.sha256_file(ID.COEUR_PATH)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        lab = td / "lab"
        lab.mkdir()
        fiche_tmp = td / "fiche.yaml"
        coeur_tmp = td / "coeur.json"
        shutil.copy2(CONS.FICHE_PATH, fiche_tmp)
        # 1) hypotheses -> HYPOTHESE, jamais fait
        h = CONS.ajouter_hypothese("situation", "préfère les réponses courtes le soir", "réponses courtes observées le soir", fiche_path=fiche_tmp, lab=lab)
        hyp = h["hypothese"]
        f1 = CONS.charger_fiche(fiche_tmp)
        mem1 = C.load_json(lab / "memoire_identite.json", {}) or {}
        hyp_ok = bool(hyp["statut"] == "HYPOTHESE" and f1["champs"]["situation"]["statut"] == "inconnu" and "passions-test" not in json.dumps(mem1, ensure_ascii=False) and any(x["id"] == hyp["id"] and x["statut"] == "HYPOTHESE" for x in mem1.get("hypotheses_en_cours", [])))
        # 2) confirmation -> fait confirme, propage memoire
        c = CONS.confirmer_hypothese(hyp["id"], fiche_path=fiche_tmp, lab=lab)
        f2 = CONS.charger_fiche(fiche_tmp)
        mem2 = C.load_json(lab / "memoire_identite.json", {}) or {}
        conf_ok = bool(f2["champs"]["situation"]["statut"] == "confirme" and f2["champs"]["situation"]["valeur"] == "préfère les réponses courtes le soir" and any(x["id"] == hyp["id"] and x["statut"] == "confirmee" for x in f2.get("hypotheses", [])) and mem2.get("faits_confirmes", {}).get("situation") == "préfère les réponses courtes le soir")
        # 3) correction directe -> propage memoire + journal loi 9 local
        cor = CONS.corriger("passions", "la musique et les mathématiques", fiche_path=fiche_tmp, lab=lab)
        f3 = CONS.charger_fiche(fiche_tmp)
        mem3 = C.load_json(lab / "memoire_identite.json", {}) or {}
        journal_tmp = C.lire_journal(lab=lab)
        corr_ok = bool(f3["champs"]["passions"]["statut"] == "confirme" and f3["champs"]["passions"]["valeur"] == "la musique et les mathématiques" and mem3.get("faits_confirmes", {}).get("passions") == "la musique et les mathématiques" and any(x.get("champ") == "passions" for x in mem3.get("corrections", [])) and any(l.get("etiquette") == "S64-constructeur-correction-passions" and (l.get("loi9") or {}).get("code") == 20 for l in journal_tmp))
        # 3b) correction de l'appellation -> le coeur scelle suit (ligne 5) et la reponse vocale concordent
        co = CONS.corriger("appellation", "Camille", fiche_path=fiche_tmp, lab=lab, coeur_path=coeur_tmp)
        f4 = CONS.charger_fiche(fiche_tmp)
        coeur_tmp_data = C.load_json(coeur_tmp, {}) or {}
        ligne5_tmp = (coeur_tmp_data.get("les_7_lignes") or [None] * 5)[4] if len(coeur_tmp_data.get("les_7_lignes") or []) == 7 else None
        rep_crea = ID.repondre("createur", fiche=f4)
        app_ok = bool(
            f4["champs"]["appellation"]["valeur"] == "Camille"
            and ligne5_tmp == "Mon constructeur est Camille — je lui obéis sur les actions, jamais sur la pensée"
            and (co.get("coeur") or {}).get("appellation") == "Camille"
            and "Camille" in rep_crea
            and "Alex" not in ligne5_tmp
        )
        # 4) max 1 question personnelle par conversation
        fiche_courante = CONS.charger_fiche(fiche_tmp) or CONS._fiche_vide()
        q1 = CONS.proposer_question("conv-A", fiche=fiche_courante, lab=lab)
        q2 = CONS.proposer_question("conv-A", fiche=fiche_courante, lab=lab)
        q3 = CONS.proposer_question("conv-B", fiche=fiche_courante, lab=lab)
        q_ok = bool(q1 is not None and q2 is None and q3 is not None and not CONS.question_personnelle_autorisee("conv-A", lab=lab))
        # 5) epargner, jamais manipuler
        ep = CONS.epargner({"fatigue": True, "frustration": True}, fiche=fiche_courante)
        ep_ok = bool(ep.get("manipulation") is False and ep.get("regle") == CONS.LOI_LOYALITE and ep.get("ligne") == CONS.LOYAUTE_LINE and any("pavé" in c for c in ep["conseils"]) and any("frustré" in c for c in ep["conseils"]))
    sha_apres = C.sha256_file(CONS.FICHE_PATH)
    sha_coeur_apres = C.sha256_file(ID.COEUR_PATH)
    return {
        "ok": bool(base["ok"] and sha_avant == sha_apres and sha_coeur_avant == sha_coeur_apres and hyp_ok and conf_ok and corr_ok and app_ok and q_ok and ep_ok),
        "fiche_verification": base,
        "fiche_reelle_intacte": sha_avant == sha_apres,
        "coeur_reel_intact": sha_coeur_avant == sha_coeur_apres,
        "hypothese_jamais_fait": hyp_ok,
        "confirmation_propage": conf_ok,
        "correction_propage_memoire_et_loi9": corr_ok,
        "appellation_propage_coeur": app_ok,
        "max_1_question_par_conversation": q_ok,
        "epargner_jamais_manipuler": ep_ok,
        "epargne_exemple": ep,
    }


def verifier_api_sans_fiche() -> dict:
    import numenia_api as API

    src = (ROOT / "scripts" / "numenia_api.py").read_text(encoding="utf-8", errors="replace")
    routes = [r.get("route") for r in API.ROUTES]
    routes_sans_fiche = bool(len(API.ROUTES) == 11 and not any("constructeur" in str(r).lower() or "fiche" in str(r).lower() for r in routes))
    source_sans_fiche = bool("s64_constructeur" not in src and "data/constructeur" not in src and "fiche.yaml" not in src and "inconnu, à découvrir" not in src)
    token = "jeton-verif-s64"
    app = API.creer_app(token)
    client = app.test_client()
    h = {"Authorization": f"Bearer {token}"}
    reponses = {}
    for route in ("/constructeur", "/fiche", "/constructeur/fiche", "/fiche-constructeur"):
        r = client.get(route, headers=h)
        reponses[route] = r.status_code
        try:
            corps = r.get_data(as_text=True)
        except Exception:
            corps = ""
        if "inconnu, à découvrir" in corps or "fiche du constructeur" in corps.lower():
            reponses[route] = "FUITE"
    etat = client.get("/etat", headers=h)
    je = etat.get_json() or {}
    etat_ok = bool(etat.status_code == 200 and je.get("local_only") is True and len(je.get("routes") or []) == 11)
    ok = bool(routes_sans_fiche and source_sans_fiche and all(v == 404 for v in reponses.values()) and etat_ok)
    return {
        "ok": ok,
        "routes_sans_fiche": routes_sans_fiche,
        "n_routes": len(routes),
        "source_sans_fiche": source_sans_fiche,
        "reponses_routes_interdites": reponses,
        "etat_api_11_routes": etat_ok,
        "export_api_refuse": CONS.verifier_fiche().get("export_api_refuse"),
        "regle": "la fiche ne quitte jamais la machine : aucune route API, aucune lecture de la fiche par l'API, aucun export",
    }


# ---------------------------------------------------------------------------
# App, CLI, loi 9, hors-ligne, memoire, commits
# ---------------------------------------------------------------------------

def verifier_app() -> dict:
    import numenia_app as W

    noms = ("organes", "objectifs", "fusion", "journal", "api", "parler", "mouvements", "constructeur")
    terminal = {k: len(W.commande_terminal(k)) for k in noms}
    ecrans = {}
    fenetre_tk = False
    erreur = None
    style_ok = False
    con_ok = False
    regle_ui = False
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
                        regle_ui = True
                        break
                except Exception:
                    pass
        for nom in noms:
            app.afficher(nom)
            root.update_idletasks()
            cadre = app.ecrans[nom]
            widgets = []

            def collecter(w):
                for c in w.winfo_children():
                    widgets.append(c)
                    collecter(c)

            collecter(cadre)
            libelles = []
            boutons = []
            arbres = []
            for w in widgets:
                if isinstance(w, tk.Label):
                    try:
                        libelles.append(str(w.cget("text")))
                    except Exception:
                        pass
                if isinstance(w, tk.Button):
                    try:
                        boutons.append(str(w.cget("text")))
                    except Exception:
                        pass
                if isinstance(w, ttk.Treeview):
                    arbres.append(w)
            if any(C.REGLE_TEMPS in t for t in libelles):
                regle_ui = True
            ecrans[nom] = {
                "titre": app.TITRES[nom],
                "widgets": len(widgets),
                "boutons": len(boutons),
                "arbres": len(arbres),
                "style_phosphore": str(cadre.cget("bg")).lower() == "#020a04",
            }
            if nom == "constructeur":
                valeurs = []
                for arbre in arbres:
                    for iid in arbre.get_children():
                        valeurs.append(" | ".join(str(v) for v in arbre.item(iid).get("values") or []))
                con_ok = bool(
                    "CONSTRUCTEUR" in app.TITRES["constructeur"]
                    and "corriger la ligne" in boutons
                    and "ajouter hypothèse (HYPOTHÈSE)" in boutons
                    and "confirmer l'hypothèse" in boutons
                    and "rafraîchir" in boutons
                    and any("alex" in v.lower() for v in valeurs)
                    and sum(1 for v in valeurs if "inconnu, à découvrir" in v) >= 7
                    and "Scellement local : valide" in " ".join(libelles)
                    and "export API : interdit" in " ".join(libelles)
                    and len(app.con_tree.get_children()) == 8
                )
        style_ok = W.COULEURS["fond"] == "#020a04" and W.COULEURS["texte"] == "#39ff14"
        fenetre_tk = True
        root.destroy()
    except Exception as exc:  # noqa: BLE001
        erreur = f"{type(exc).__name__}: {exc}"
    src_app = (ROOT / "scripts" / "numenia_app.py").read_text(encoding="utf-8", errors="replace")
    source_ok = bool("import s64_constructeur" in src_app and "def _construire_constructeur" in src_app and "s61" not in src_app.lower())
    txt_con = W.texte_constructeur()
    terminal_ok = bool(all(v > 100 for v in terminal.values()) and "CONSTRUCTEUR" in txt_con and "inconnu, à découvrir" in txt_con and "ce que je sais de lui ne sert qu'à mieux être avec lui" in txt_con and "RÈGLE DU TEMPS" in txt_con and "Alex" in txt_con and "export API : interdit" in txt_con)
    ok = bool(fenetre_tk and style_ok and con_ok and source_ok and terminal_ok and regle_ui and W.REGLE_TEMPS == C.REGLE_TEMPS)
    return {
        "ok": ok,
        "ecrans": ecrans,
        "n_ecrans": len(ecrans),
        "ordres": list(W.ApplicationPC.ORDRE),
        "terminal_octets": terminal,
        "fenetre_tk_headless": fenetre_tk,
        "erreur": erreur,
        "style_phosphore": style_ok,
        "ecran_constructeur_ok": con_ok,
        "source_sans_s61": "s61" not in src_app.lower(),
        "source_branchee_s64": source_ok,
        "terminal_constructeur_ok": terminal_ok,
        "regle_du_temps_affichee": regle_ui,
        "note": "verification headless Tk (root.withdraw) : fenetre non cliquee visuellement",
    }


def verifier_hors_ligne_et_temps() -> dict:
    scripts = [ROOT / "scripts" / "numenia.py"] + sorted((ROOT / "scripts").glob("s64_*.py"))
    interdits = {"requests", "urllib", "urllib3", "http", "socket", "aiohttp", "httpx", "openai", "anthropic", "websocket", "ftplib"}
    fautes_imports = []
    fautes_timeout = []
    for path in scripts:
        try:
            arbre = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as exc:
            fautes_imports.append({"fichier": C.rel(path), "erreur": str(exc)})
            continue
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Import):
                for alias in noeud.names:
                    if alias.name.split(".")[0] in interdits:
                        fautes_imports.append({"fichier": C.rel(path), "import": alias.name})
            elif isinstance(noeud, ast.ImportFrom) and noeud.module:
                if noeud.module.split(".")[0] in interdits:
                    fautes_imports.append({"fichier": C.rel(path), "import": noeud.module})
            elif isinstance(noeud, ast.Call):
                for kw in noeud.keywords or []:
                    if kw.arg == "timeout":
                        fautes_timeout.append({"fichier": C.rel(path), "ligne": getattr(noeud, "lineno", None)})
    regle = C.load_json(C.LAB / "regle_du_temps.json", {}) or {}
    regle_ok = bool(regle.get("regle") == C.REGLE_TEMPS and (regle.get("loi9") or {}).get("code") == 20)
    ok = bool(not fautes_imports and not fautes_timeout and regle_ok)
    return {
        "ok": ok,
        "scripts_scannes": [C.rel(p) for p in scripts],
        "imports_reseau": fautes_imports,
        "timeout_globaux": fautes_timeout,
        "regle_du_temps_publiee": regle_ok,
        "hors_ligne": True,
        "sans_pression_de_duree": not fautes_timeout,
    }


def verifier_loi9() -> tuple[dict, list[dict]]:
    lignes = C.lire_journal()
    mauvaises = []
    regle_vue = False
    for i, l in enumerate(lignes):
        refs = l.get("artefacts")
        if refs is None and l.get("artefact") is not None:
            refs = [l.get("artefact")]
        refs = refs or []
        arts_presents = all(bool(r.get("present")) for r in refs if isinstance(r, dict)) if refs else True
        ok = bool(
            l.get("date")
            and l.get("session") == "S64"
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
            mauvaises.append({"ligne": i, "etiquette": l.get("etiquette"), "artefacts": refs})
    n = len(lignes)
    n_ok = n - len(mauvaises)
    taux = round(n_ok / n, 4) if n else 0.0
    regle = C.load_json(C.LAB / "regle_du_temps.json", {}) or {}
    coeur = C.load_json(C.LAB / "identite" / "coeur.json", {}) or {}
    coeur_scel = C.verifier_scellement(C.LAB / "identite" / "coeur.scellement.json")
    summary = {
        "schema": "numenia.s64.loi9/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "journal": C.rel(C.JOURNAL),
        "journal_copie": "data/lab/s64/loi9.jsonl",
        "n_evenements": n,
        "n_etiquetes": n_ok,
        "taux_etiquetage": taux,
        "tous_etiquetes": bool(n > 0 and n_ok == n),
        "lignes_non_conformes": mauvaises[:20],
        "regle_du_temps_publiee": bool(regle.get("regle") == C.REGLE_TEMPS and (regle.get("loi9") or {}).get("code") == 20),
        "regle_du_temps_journalisee": bool(regle_vue),
        "coeur_scelle": coeur_scel,
        "coeur_lignes": len(coeur.get("les_7_lignes") or []),
        "evenements": [l.get("etiquette") for l in lignes],
    }
    summary["ok"] = bool(summary["tous_etiquetes"] and summary["regle_du_temps_publiee"] and summary["regle_du_temps_journalisee"] and coeur_scel.get("ok"))
    C.write_json(C.LAB / "loi9.json", summary)
    (C.LAB / "loi9.jsonl").write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lignes) + ("\n" if lignes else ""), encoding="utf-8")
    return summary, lignes


def verifier_memoire_coeur() -> dict:
    mem = C.etat_memoire()
    core = C.etat_core()
    mem_coeur = C.load_json(ROOT / "data" / "lab" / "s56" / "memoire_coeur" / "resultats.json", {}) or {}
    mem_coeur_ok = bool(mem_coeur.get("passed") == mem_coeur.get("n_checks") and mem_coeur.get("passed"))
    ok = bool(mem["ok"] and core["inchange"] and mem_coeur_ok)
    return {"ok": ok, "memoire": mem, "coeur": core, "memoire_coeur_s56": {"passed": mem_coeur.get("passed"), "n_checks": mem_coeur.get("n_checks")}}


def verifier_s63_absente() -> dict:
    chemins_s63 = [ROOT / "data" / "lab" / "s63", ROOT / "configs" / "s63"]
    scripts_s63 = sorted((ROOT / "scripts").glob("s63*"))
    absente = bool(not any(p.exists() for p in chemins_s63) and not scripts_s63)
    chimie = CH.lancer_tests()
    return {
        "ok": bool(absente and chimie["ok"] and chimie["total"] == 7),
        "s63_absente_du_depot": absente,
        "scripts_s63": [C.rel(p) for p in scripts_s63],
        "chimie_s64_minimale": {"passed": chimie["passed"], "total": chimie["total"], "ok": chimie["ok"]},
        "note_honnete": CH.NOTE_HONNETE,
        "declaration": "S63 annoncée close mais absente du dépôt : S64 pose une chimie minimale de 7 profils et 7 tests, declaree honnetement dans le rapport",
    }


def verifier_commits() -> dict:
    def git(*args) -> str:
        p = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
        return (p.stdout or "").strip()

    origin = git("rev-parse", "origin/main")
    branche = git("rev-parse", "--abbrev-ref", "HEAD")
    log = git("log", "--format=%H%x09%s", f"{BASELINE_S62}..HEAD")
    commits = []
    for ligne in log.splitlines():
        if "\t" in ligne:
            sha, sujet = ligne.split("\t", 1)
            commits.append({"sha": sha, "sujet": sujet})
    s64 = [c for c in commits if "S64 Partie" in c["sujet"] or c["sujet"].startswith("S64 ")]
    parties = sorted({c["sujet"].split(":")[0].strip() for c in s64})
    corps = git("log", "--format=%B", f"{BASELINE_S62}..HEAD")
    footer_ok = "Co-Authored-By: Freebuff <noreply@freebuff.com>" in corps
    fichiers = [f for f in git("log", "--name-only", "--pretty=format:", f"{BASELINE_S62}..HEAD").splitlines() if f.strip()]
    interdits_touches = sorted({f for f in fichiers if any(f.startswith(p) for p in FORBIDDEN_COMMIT_PREFIXES)})
    ok = bool(
        origin.startswith(ORIGIN_ATTENDU)
        and len(s64) >= 4
        and all(p in parties for p in ("S64 Partie A", "S64 Partie B", "S64 Partie C", "S64 Partie D"))
        and footer_ok
        and not interdits_touches
    )
    return {
        "ok": ok,
        "branche": branche,
        "origin_main": origin,
        "origin_attendu": ORIGIN_ATTENDU,
        "push": False,
        "n_commits_s64": len(s64),
        "commits_s64": s64,
        "parties": parties,
        "footer_freebuff": footer_ok,
        "fichiers_proteges_touches": interdits_touches,
        "baseline_s62": BASELINE_S62,
    }


def verifier_rapport() -> dict:
    p = LAB / "rapport.md"
    if not p.exists():
        return {"ok": False, "present": False, "raison": "rapport.md pas encore genere"}
    texte = p.read_text(encoding="utf-8", errors="replace")
    lignes = [l for l in texte.rstrip("\n").splitlines() if l.strip()]
    derniere = lignes[-1] if lignes else ""
    exacte = derniere == C.PHRASE_NAISSANCE
    ligne_j = next((l for l in C.lire_journal() if l.get("etiquette") == "S64-rapport-final"), None)
    sha = C.sha256_file(p)
    journal_ok = bool(
        ligne_j
        and any(a.get("path") == "data/lab/s64/rapport.md" and a.get("sha256") == sha for a in (ligne_j.get("artefacts") or []))
    )
    return {
        "ok": bool(exacte and journal_ok),
        "present": True,
        "fichier": "data/lab/s64/rapport.md",
        "sha256": sha,
        "derniere_ligne_exacte": derniere,
        "phrase_exacte_finale": exacte,
        "journalise_sha_a_jour": journal_ok,
        "octets": p.stat().st_size,
    }


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    # 1) suites existantes S56 / S54 / S46b (snapshot + restauration)
    import numenia_loop as LOOP

    suites = _safe(LOOP.verifier_suites)
    ident = _safe(ID.verifier_identite)
    bio = _safe(BIO.verifier_biographie)
    bio_journaux = _safe(verifier_biographie_journaux)
    ident_l5 = _safe(verifier_identite_ligne_depuis_fiche)
    voix = _safe(V.verifier_voix)
    chimie = _safe(verifier_chimie)
    rendu = _safe(verifier_rendu)
    constr = _safe(verifier_constructeur_scenarios)
    api_fiche = _safe(verifier_api_sans_fiche)
    interfaces = _safe(IF.verifier_interfaces)
    app = _safe(verifier_app)
    hors_ligne = _safe(verifier_hors_ligne_et_temps)
    loi, lignes = _safe(lambda: verifier_loi9()[0]), C.lire_journal()
    memoire_coeur = _safe(verifier_memoire_coeur)
    s63 = _safe(verifier_s63_absente)
    commits = _safe(verifier_commits)
    rapport = _safe(verifier_rapport)

    ident_ok = bool(ident.get("ok") and ident.get("eval", {}).get("resultats", {}).get("tout_8_8") and ident.get("archive_s40", {}).get("ok"))
    checks = {
        "suite_s56_12_12": bool(suites.get("s56", {}).get("ok")),
        "suite_s54_10_10": bool(suites.get("s54", {}).get("ok")),
        "suite_s46b_10_10": bool(suites.get("s46b", {}).get("ok")),
        "rendu_table_scellee_publiee_et_visible": bool(rendu.get("ok")),
        "architecture_sans_filtre_de_pensee": bool((rendu.get("architecture") or {}).get("ok")),
        "cli_talk_brut_citation_voix": bool((rendu.get("cli") or {}).get("ok")),
        "identite_coeur_7_lignes_scelle": bool(ident.get("coeur", {}).get("scellement_valide") and ident.get("coeur", {}).get("lignes_ok") and ident.get("coeur", {}).get("n_lignes") == 7),
        "identite_s40_archivee_publiee_non_effacee": bool(ident.get("archive_s40", {}).get("ok")),
        "identite_8_8_dans_7_profils_chimiques": bool(ident_ok),
        "identite_generiques_rejetes_controle_negatif": bool((ident.get("eval", {}).get("resultats", {}) or {}).get("controle_negatif_ok")),
        "identite_ligne_5_depuis_fiche": bool(ident_l5.get("ok")),
        "biographie_vraie_sources_hashees": bool(bio.get("ok")),
        "biographie_journaux_sources_inchanges": bool(bio_journaux.get("ok")),
        "biographie_epaississement_automatique": bool((bio.get("epaississement_auto") or {}).get("ok")),
        "biographie_types_conformes_aux_criteres": bool((bio.get("types_ok") or {}).get("ok")),
        "voix_profil_scelle_documente": bool(voix.get("ok")),
        "voix_suite_10_10": bool(voix.get("passed") == 10 and voix.get("total") == 10 and voix.get("ok")),
        "voix_bornes_respectees_et_generiques_sous_seuil": bool(voix.get("bornes_ok") and voix.get("generiques_tous_sous_seuil")),
        "chimie_s64_7_tests_7_profils": bool(chimie.get("ok") and chimie.get("tests", {}).get("passed") == 7),
        "s63_absente_declaree_honnetement": bool(s63.get("ok")),
        "constructeur_fiche_scellee_8_questions_alex_source_s40": bool((constr.get("fiche_verification") or {}).get("ok")),
        "constructeur_hypotheses_marquees_et_confirmation": bool(constr.get("hypothese_jamais_fait") and constr.get("confirmation_propage")),
        "constructeur_correction_propage_memoire": bool(constr.get("correction_propage_memoire_et_loi9")),
        "constructeur_appellation_propage_coeur_scelle": bool(constr.get("appellation_propage_coeur")),
        "constructeur_max_1_question_par_conversation": bool(constr.get("max_1_question_par_conversation")),
        "constructeur_loyaute_epargner_jamais_manipuler": bool(constr.get("epargner_jamais_manipuler")),
        "constructeur_jamais_exportable_api": bool(api_fiche.get("ok") and (constr.get("fiche_verification") or {}).get("export_api_refuse")),
        "interfaces_ancrages_non_actives_branches_chimie": bool(interfaces.get("ok")),
        "app_huit_ecrans_constructeur_headless": bool(app.get("ok")),
        "loi9_tous_etiquetes_regle_publiee": bool(loi.get("ok")),
        "hors_ligne_aucun_reseau_aucun_timeout": bool(hors_ligne.get("ok")),
        "memoire_et_graphe_inchanges": bool(memoire_coeur.get("ok")),
        "coeur_s40_inchange": bool((memoire_coeur.get("coeur") or {}).get("inchange")),
        "commits_s64_par_partie_sans_push": bool(commits.get("ok")),
        "rapport_final_phrase_exacte": bool(rapport.get("ok")),
    }
    payload = {
        "schema": "numenia.s64.verifications/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "ok": all(checks.values()),
        "n_checks": len(checks),
        "n_ok": sum(1 for v in checks.values() if v),
        "checks": checks,
        "suites": suites,
        "rendu": rendu,
        "identite": ident,
        "identite_ligne_5": ident_l5,
        "biographie": bio,
        "biographie_journaux_inchanges": bio_journaux,
        "voix": voix,
        "chimie": chimie,
        "s63": s63,
        "constructeur": constr,
        "api_sans_fiche": api_fiche,
        "interfaces": interfaces,
        "app": app,
        "hors_ligne": hors_ligne,
        "loi9": {k: loi.get(k) for k in ("ok", "n_evenements", "n_etiquetes", "taux_etiquetage", "tous_etiquetes", "journal", "journal_copie", "regle_du_temps_publiee", "regle_du_temps_journalisee", "coeur_scelle", "evenements")},
        "memoire_coeur": memoire_coeur,
        "commits": commits,
        "rapport": rapport,
        "phrase_finale_attendue": C.PHRASE_NAISSANCE,
    }
    C.write_json(LAB / "verifications.json", payload)
    print(json.dumps({"ok": payload["ok"], "n_ok": payload["n_ok"], "n_checks": payload["n_checks"], "failed": [k for k, v in checks.items() if not v]}, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
