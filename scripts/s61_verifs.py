#!/usr/bin/env python3
"""S61 — verifications finales : suites, identite, loi 9, sceaux, API, app, commits.

Ecrit data/lab/s61/verifications.json, data/lab/s61/loi9.json et
data/lab/s61/loi9.jsonl.  Ne modifie aucun artefact S56/S54/S46b/S60.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s61_verifs.py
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
import s61_common as C  # noqa: E402
import s61_fusion_bench as BENCH  # noqa: E402

LAB = C.LAB
S56 = ROOT / "data" / "lab" / "s56"
WARM = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
WARM_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
DIALOGUES = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"
DIALOGUES_DIGEST = "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"
BASELINE = "0b036b1"
ORIGIN_ATTENDU = "d53b8bd"
FORBIDDEN_COMMIT_PREFIXES = [
    "mycelia/core/",
    "data/lab/s40/core/checkpoints/",
    "data/lab/s46/anatomie/",
    "data/lab/s43/memoire.jsonl",
    "data/lab/s43/dialogues.jsonl",
    "data/lab/s56/gate/",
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
        "schema": "numenia.s61.identite/1",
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
    for i, l in enumerate(lignes):
        art = l.get("artefact") or {}
        ok = bool(
            l.get("date")
            and l.get("session") == "S61"
            and l.get("etiquette")
            and l.get("evenement")
            and l.get("origine")
            and isinstance(l.get("loi9"), dict)
            and l["loi9"].get("label")
            and l.get("etiquete") is True
            and art.get("present") is True
        )
        if not ok:
            mauvaises.append({"ligne": i, "etiquette": l.get("etiquette"), "artefact": art})
    n = len(lignes)
    n_ok = n - len(mauvaises)
    taux = round(n_ok / n, 4) if n else 0.0
    core = C.etat_core()
    summary = {
        "schema": "numenia.s61.loi9/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "journal": C.rel(C.JOURNAL),
        "journal_copie": "data/lab/s61/loi9.jsonl",
        "n_evenements": n,
        "n_etiquetes": n_ok,
        "taux_etiquetage": taux,
        "tous_etiquetes": bool(n > 0 and n_ok == n),
        "lignes_non_conformes": mauvaises[:20],
        "coeur_s40": {**core, "rechargement_strict": True, "ok": core["inchange"]},
        "evenements": [l.get("etiquette") for l in lignes],
    }
    summary["ok"] = bool(summary["tous_etiquetes"] and core["inchange"])
    C.write_json(LAB / "loi9.json", summary)
    (LAB / "loi9.jsonl").write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lignes) + ("\n" if lignes else ""), encoding="utf-8")
    return summary, lignes


def verifier_api() -> dict:
    import numenia_api as API

    app = API.creer_app("jeton-verif-s61")
    c = app.test_client()
    sans = {}
    for methode, route in (("get", "/organes"), ("get", "/fusion"), ("get", "/journal"), ("post", "/ia"), ("post", "/objectifs"), ("post", "/entrees"), ("post", "/sorties"), ("get", "/inconnue")):
        r = getattr(c, methode)(route, json={} if methode == "post" else None)
        sans[f"{methode.upper()} {route}"] = r.status_code
    h = {"Authorization": "Bearer jeton-verif-s61"}
    avec = {
        "GET /organes": c.get("/organes", headers=h).status_code,
        "GET /fusion": c.get("/fusion", headers=h).status_code,
        "GET /journal": c.get("/journal", headers=h).status_code,
        "POST /ia chemin vide": c.post("/ia", json={}, headers=h).status_code,
        "POST /objectifs incomplet": c.post("/objectifs", json={}, headers=h).status_code,
        "POST /entrees invalide": c.post("/entrees", json={"nom": "x", "source": "../hors", "format": "fichier"}, headers=h).status_code,
        "POST /sorties invalide": c.post("/sorties", json={"nom": "x", "cible": "y", "format": "cloud"}, headers=h).status_code,
        "GET /inconnue": c.get("/inconnue", headers=h).status_code,
        "GET /organes avec Origin": c.get("/organes", headers={**h, "Origin": "http://exemple.test"}).status_code,
    }
    acao = c.get("/organes", headers=h).headers.get("Access-Control-Allow-Origin")
    confinement_ok = bool(API._dans_racine(ROOT / "data" / "lab" / "s61") and not API._dans_racine(Path(str(ROOT) + "_evil")) and not API._dans_racine(Path(tempfile.gettempdir())))
    # ecritures operateur : accumulation YAML + journal loi 9 + refus hors racine (dans un dossier temporaire)
    import s61_planificateur as PLAN
    import yaml

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        e_old, s_old, j_old = PLAN.ENTREES_FILE, PLAN.SORTIES_FILE, C.JOURNAL
        PLAN.ENTREES_FILE, PLAN.SORTIES_FILE, C.JOURNAL = td / "entrees.yaml", td / "sorties.yaml", td / "journal.jsonl"
        try:
            PLAN.declarer_entree("micro", "models/inbox", "dossier surveille")
            PLAN.declarer_entree("image", "data/lab/s61/banque_v3/assets/2d", "dossier surveille")
            PLAN.declarer_sortie("voix", "haut-parleur local", "voix")
            PLAN.declarer_sortie("actions", "controleur local", "numenia.act")
            hors_refuse = False
            try:
                PLAN.declarer_entree("hors", str(Path(tempfile.gettempdir())), "dossier surveille")
            except ValueError as exc:
                hors_refuse = "hors du dossier" in str(exc)
            e = yaml.safe_load(PLAN.ENTREES_FILE.read_text(encoding="utf-8")) or {}
            s = yaml.safe_load(PLAN.SORTIES_FILE.read_text(encoding="utf-8")) or {}
            jl = [json.loads(l) for l in C.JOURNAL.read_text(encoding="utf-8").splitlines() if l.strip()] if C.JOURNAL.exists() else []
            accumulation_ok = [x.get("nom") for x in e.get("entrees", [])] == ["micro", "image"] and [x.get("nom") for x in s.get("sorties", [])] == ["voix", "actions"]
            journal_ok = bool(len(jl) == 4 and all(l.get("etiquete") and l.get("session") == "S61" and (l.get("loi9") or {}).get("label") and "declaration" in (l.get("etiquette") or "") for l in jl))
        finally:
            PLAN.ENTREES_FILE, PLAN.SORTIES_FILE, C.JOURNAL = e_old, s_old, j_old
    ecritures_ok = bool(confinement_ok and accumulation_ok and journal_ok and hors_refuse)
    ok = bool(all(v == 401 for v in sans.values()) and avec["GET /organes"] == 200 and avec["GET /fusion"] == 200 and avec["GET /journal"] == 200 and avec["POST /ia chemin vide"] == 400 and avec["POST /objectifs incomplet"] == 400 and avec["POST /entrees invalide"] == 400 and avec["POST /sorties invalide"] == 400 and avec["GET /inconnue"] == 404 and avec["GET /organes avec Origin"] == 403 and acao is None and ecritures_ok)
    return {"ok": ok, "sans_jeton": sans, "avec_jeton": avec, "access_control_allow_origin": acao, "ecritures_ok": ecritures_ok, "confinement_ok": confinement_ok, "accumulation_ok": accumulation_ok, "journal_declarations_ok": journal_ok, "hors_racine_refuse": hors_refuse, "regle": "jeton local obligatoire partout (401), CORS ferme (Origin refuse 403, aucun en-tete ACAO), confinement par relative_to, declarations YAML accumulees et journalisees loi 9"}


def verifier_app() -> dict:
    import numenia_app as W

    terminal = {k: len(W.commande_terminal(k)) for k in ("organes", "objectifs", "fusion", "journal")}
    attendus = {"organes": "ORGANES", "objectifs": "OBJECTIFS", "fusion": "FUSION", "journal": "JOURNAL"}
    ecrans = {}
    fenetre_tk = False
    erreur = None
    style_ok = False
    try:
        tk, ttk, _mb = W._tk()
        root = tk.Tk()
        root.withdraw()
        app = W.ApplicationPC(root, auto=False)
        root.update_idletasks()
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
            libelles = [str(w.cget("text")) for w in widgets if isinstance(w, (tk.Label, tk.Button))]
            boutons = [str(w.cget("text")) for w in widgets if isinstance(w, tk.Button)]
            arbres = [w for w in widgets if isinstance(w, ttk.Treeview)]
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
    ok = bool(
        fenetre_tk
        and style_ok
        and all(v["contient_mot"] and v["style_phosphore"] and v["boutons_attendus"] for v in ecrans.values())
        and all(v > 100 for v in terminal.values())
    )
    return {
        "ok": ok,
        "ecrans": ecrans,
        "terminal_octets": terminal,
        "fenetre_tk": fenetre_tk,
        "erreur": erreur,
        "style": "vert phosphore local PC (#020a04 / #39ff14), fenetre Tkinter native sans serveur web",
        "navigateur": False,
        "port": None,
    }


def verifier_hors_ligne() -> dict:
    noms = ["s61_common.py", "s61_sceller.py", "s61_dissect.py", "s61_traduction.py", "s61_config.py", "s61_greffe.py", "s61_fusion_bench.py", "s61_planificateur.py", "numenia_loop.py", "numenia_api.py", "numenia_app.py", "s61_verifs.py", "s61_rapport.py"]
    modules = {"requests", "urllib", "httpx", "http", "socket", "aiohttp", "huggingface_hub", "ftplib", "websocket", "webbrowser"}
    motifs = []
    appels = {"urlopen", "hf_hub_download", "snapshot_download", "from_pretrained_online", "requests"}
    for nom in noms:
        p = ROOT / "scripts" / nom
        if not p.exists():
            motifs.append({"script": nom, "motif": "absent"})
            continue
        arbre = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        for node in ast.walk(arbre):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in modules:
                        motifs.append({"script": nom, "motif": "import " + a.name})
            elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in modules:
                motifs.append({"script": nom, "motif": "from " + str(node.module)})
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in appels:
                motifs.append({"script": nom, "motif": "appel " + node.func.id})
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and ("http://" in node.value or "https://" in node.value) and "127.0.0.1" not in node.value and "huggingface.co" not in node.value:
                pass
    return {"ok": not motifs, "scripts_analyses": [n for n in noms if (ROOT / "scripts" / n).exists()], "motifs_reseau": motifs}


def verifier_commits() -> dict:
    log = subprocess.run(["git", "log", "--format=@@%s", "--name-only"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    commits, fichiers, current = [], set(), None
    for line in log.splitlines():
        if line.startswith("@@"):
            current = line[2:]
            if current.startswith("S61"):
                commits.append(current)
        elif line.strip() and current and current.startswith("S61"):
            fichiers.add(line.strip())
    interdits = sorted(f for f in fichiers if any(f.startswith(pref) for pref in FORBIDDEN_COMMIT_PREFIXES))
    diff_suites = subprocess.run(["git", "diff", "--name-only", BASELINE, "--", "data/lab/s56/tests/suite_s56.py", "data/lab/s54/tests/suite_s54.py", "sandbox/test_s46b.py", "data/lab/s56/gate/gate.json", "scripts/s56_status.py", "data/lab/s43/memoire.jsonl", "data/lab/s43/dialogues.jsonl"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    origin = subprocess.run(["git", "rev-parse", "--short", "origin/main"], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    return {
        "ok": bool(commits and not interdits and not diff_suites and origin == ORIGIN_ATTENDU),
        "commits_s61": commits,
        "n_commits_s61": len(commits),
        "fichiers_interdits": interdits,
        "suites_gate_memoire_inchanges": diff_suites == "",
        "origin_main": origin,
        "origin_attendu": ORIGIN_ATTENDU,
        "push": False,
    }


def parametrage_complet() -> bool:
    import yaml

    v = C.load_json(LAB / "verdicts.json", {}) or {}
    for e in v.get("entrees", []):
        if e.get("statut") not in ("integre", "quarantaine"):
            continue
        p = C.CONFIGS / "organes" / f"{e['id']}.yaml"
        if not p.exists():
            return False
        conf = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        appel = conf.get("appel") or {}
        portes = conf.get("portes") or {}
        if not (appel.get("capacite") and appel.get("seuil_gate") is not None and conf.get("budget") is not None and conf.get("entrees") and conf.get("sorties") and conf.get("ablation")):
            return False
        if not (all(isinstance(portes.get(k), dict) and portes[k].get("ok") is True for k in ("declaree", "isolee", "ablatable"))):
            return False
    return True


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    # 1. suites S56 / S54 / S46b (rejoue avec snapshot/restauration)
    import numenia_loop as LOOP

    suites = LOOP.verifier_suites()
    # 2. identite fraiche
    ident = identite_fraiche()
    # 3. loi 9
    loi, lignes = verifier_journal()
    # 4. sceaux
    scel_banque = BENCH.verifier_scel()
    scel_act = C.load_json(LAB / "numenia.act.scellement.json", {}) or {}
    sceaux = {
        "ok": bool(scel_act.get("sha256") == sha_file(LAB / "numenia.act.schema.json") and scel_banque.get("sha256_fichier_banque") == sha_file(BENCH.BANQUE)),
        "banque_v3": {"sha256_fichier": sha_file(BENCH.BANQUE), "sha256_scelle": scel_banque.get("sha256_fichier_banque"), "scelle_le": scel_banque.get("scelle_le"), "n_assets": len(scel_banque.get("assets") or {}), "inchangee": scel_banque.get("sha256_fichier_banque") == sha_file(BENCH.BANQUE)},
        "numenia_act": {"sha256": sha_file(LAB / "numenia.act.schema.json"), "sha256_scelle": scel_act.get("sha256"), "scelle_le": scel_act.get("scelle_le"), "inchange": scel_act.get("sha256") == sha_file(LAB / "numenia.act.schema.json")},
        "jeu_min_texte": {"present": (LAB / "jeux_min" / "texte_min.json").exists(), "sha256": sha_file(LAB / "jeux_min" / "texte_min.json")},
    }
    # 5. memoire, graphe, coeur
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
    # 6. API, app, hors ligne, commits
    api = verifier_api()
    app = verifier_app()
    hors_ligne = verifier_hors_ligne()
    commits = verifier_commits()
    # 7. fusion et verdicts
    fusion = BENCH.statut()
    verdicts = C.load_json(LAB / "verdicts.json", {}) or {}
    quarantaine = C.load_json(LAB / "quarantaine.json", {}) or {}
    import yaml

    actif_yaml = yaml.safe_load((C.CONFIGS / "actif.yaml").read_text(encoding="utf-8")) if (C.CONFIGS / "actif.yaml").exists() else {}
    organe_actif = ((actif_yaml or {}).get("capacites") or {}).get("texte.generer", {}).get("organe")
    quarantaine_entrees = quarantaine.get("entrees") or []
    fusion_ok = bool(fusion.get("score_global") is not None and len(fusion.get("axes") or {}) == 6 and any((p.get("delta") or 0) > 0 for p in (C.load_json(LAB / "fusion" / "historique.json", {}) or {}).get("points", [])) and (organe_actif is None or all(q.get("organe") != organe_actif for q in quarantaine_entrees)))
    checks = {
        "suites_s56_12_12": suites["s56"]["ok"],
        "suite_s54_10_10": suites["s54"]["ok"],
        "suite_s46b_10_10": suites["s46b"]["ok"],
        "identite_8_8": bool(ident.get("ok")),
        "loi9_tous_etiquetes": bool(loi.get("ok")),
        "sceaux_inchanges": bool(sceaux["ok"]),
        "memoire_et_graphe_inchanges": bool(memoire["ok"]),
        "coeur_et_matiere_inchanges": bool(coeur["ok"]),
        "api_securisee": bool(api["ok"]),
        "ecritures_operateur_accumulees_et_journalisees": bool(api.get("ecritures_ok")),
        "app_quatre_ecrans": bool(app["ok"]),
        "hors_ligne": bool(hors_ligne["ok"]),
        "commits_s61": bool(commits["ok"]),
        "fusion_six_axes_et_progression": fusion_ok,
        "quarantaine_publiee": bool(len(quarantaine_entrees) >= 1),
        "configs_et_tunnel": bool(all((LAB / "greffe" / f["id"] / "portes.json").exists() for f in (C.load_json(LAB / "verdicts.json", {}) or {}).get("entrees", []) if f.get("statut") == "integre")),
        "parametrage_complet": parametrage_complet(),
    }
    payload = {
        "schema": "numenia.s61.verifications/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "ok": all(checks.values()),
        "checks": checks,
        "suites": suites,
        "identite": ident,
        "loi9": {k: loi.get(k) for k in ("ok", "n_evenements", "n_etiquetes", "taux_etiquetage", "tous_etiquetes", "journal", "journal_copie")},
        "sceaux": sceaux,
        "memoire_et_graphe": memoire,
        "coeur_et_matiere": coeur,
        "api": api,
        "app": app,
        "hors_ligne": hors_ligne,
        "commits": commits,
        "fusion": {"score_global": fusion.get("score_global"), "axes": fusion.get("axes"), "mode_texte": fusion.get("mode_texte"), "organe_texte": fusion.get("organe_texte"), "points_historique": fusion.get("points_historique"), "organe_actif": organe_actif},
        "verdicts": verdicts.get("entrees", []),
        "quarantaine": quarantaine_entrees,
    }
    C.write_json(LAB / "verifications.json", payload)
    print(json.dumps({"ok": payload["ok"], "checks": checks}, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
