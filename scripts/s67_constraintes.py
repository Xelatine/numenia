#!/usr/bin/env python3
"""S67 — revalidation des contraintes dures.

  K1  suites de base S56 12/12, S54 10/10, S46b 10/10 (dossiers restaures a l'identique)
  K2  digests S43 et coeur S40 inchanges + journal S64 inchange (biographie intacte)
  K3  scripts S67 100 % hors ligne (AST + motifs)
  K4  la fiche constructeur n'est JAMAIS dans le dataset LoRA (scan direct + manifeste)
  K5  oubli journalise (quoi/pourquoi), jamais silencieux, aucune suppression
  K6  rollback garde (preuve + organe actif verifie + archives presentes)
  K7  identite 8/8 revalidee apres chaque cycle d'apprentissage (preuve + verification vive)
  K8  compteur d'apprentissage publie (critere avant test, baseline, historique, stagnation)
  K9  aucun push (origin/main = d53b8bd) + commits par partie (A, B1, B2, C, D)
  K10 chaque mecanisme publie SA metrique (chiffres non vides)
  K11 S65 et S66 geles (audits et scripts intacts)
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as S  # noqa: E402

BASELINE_S66 = "59571c6"
ORIGIN_ATTENDU = "d53b8bd"
LAB = S.LAB
SUITES = [
    ("S56", ROOT / "data/lab/s56", ROOT / "data/lab/s56/tests/suite_s56.py", "data/lab/s56/tests/resultats.json", 12),
    ("S54", ROOT / "data/lab/s54", ROOT / "data/lab/s54/tests/suite_s54.py", "data/lab/s54/tests/resultats.json", 10),
    ("S46b", ROOT / "data/lab/s46b", ROOT / "sandbox/test_s46b.py", "data/lab/s46b/tests/suite.json", 10),
]
DIGESTS = {
    "data/lab/s43/memoire.jsonl": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e",
    "data/lab/s43/dialogues.jsonl": "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee",
    "data/lab/s40/core/checkpoints/production.pt": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e",
    "data/lab/s64/journal.jsonl": "da071e20e12c49cd50d875c94911558f0ca82db6697bb68f0674439a9799845d",
}
BANNED_IMPORTS = {"requests", "urllib", "urllib3", "http", "socket", "httpx", "fetch", "websocket", "ftplib", "telnetlib",
                  "smtplib", "poplib", "imaplib", "xmlrpc", "aiohttp", "openai", "anthropic", "huggingface_hub"}


def _tree_hash(d: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    for p in sorted(d.rglob("*")):
        if p.is_file():
            rel = p.relative_to(d).as_posix()
            data = p.read_bytes()
            h.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0" + hashlib.sha256(data).hexdigest().encode() + b"\n")
            n += 1
    return h.hexdigest(), n


def _suites() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="s67_constraintes_"))
    backups = []
    info = {}
    try:
        for nom, dossier, script, resultat_rel, attendu in SUITES:
            avant_hash, avant_n = _tree_hash(dossier)
            backup = tmp / nom
            shutil.copytree(dossier, backup)
            backups.append((nom, dossier, backup, avant_hash, avant_n))
            env = dict(os.environ)
            env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
            debut = time.perf_counter()
            try:
                p = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), env=env, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=420)
                code, sortie, err = p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
            except subprocess.TimeoutExpired as exc:
                code, sortie, err = -9, (exc.stdout or "") if isinstance(exc.stdout, str) else "", "TIMEOUT"
            duree = round(time.perf_counter() - debut, 2)
            donnees = S.load_json(ROOT / resultat_rel, {}) or {}
            if nom == "S56":
                resume = {"passed": donnees.get("passed"), "total": donnees.get("total"), "ok": donnees.get("ok")}
                ok_nombre = donnees.get("passed") == 12 and donnees.get("total") == 12
            elif nom == "S54":
                resume = {"passed": donnees.get("passed"), "total": donnees.get("total"), "failed": donnees.get("failed")}
                ok_nombre = donnees.get("passed") == 10 and donnees.get("total") == 10 and donnees.get("failed") == 0
            else:
                resume = {"green": donnees.get("green"), "total": donnees.get("total"), "wall_seconds": donnees.get("wall_seconds")}
                ok_nombre = donnees.get("green") == 10 and donnees.get("total") == 10
            info[nom] = {"script": S.rel(script), "resultat": resultat_rel, "code_retour": code, "duree_s": duree,
                         "resume": resume, "attendu": attendu, "ok_nombre": bool(ok_nombre),
                         "sortie_tail": sortie[-250:], "erreur_tail": err[-250:],
                         "snapshot_avant": {"hash": avant_hash, "n_fichiers": avant_n}}
    finally:
        for nom, dossier, backup, avant_hash, avant_n in backups:
            if dossier.exists():
                shutil.rmtree(dossier)
            shutil.copytree(backup, dossier)
            apres_hash, apres_n = _tree_hash(dossier)
            info.setdefault(nom, {})["snapshot_apres"] = {"hash": apres_hash, "n_fichiers": apres_n}
            info[nom]["restaure_identique"] = bool(apres_hash == avant_hash and apres_n == avant_n)
        shutil.rmtree(tmp, ignore_errors=True)
    return info


def _scanner_offline() -> dict:
    imports, banned, urls = {}, [], []
    for p in sorted((ROOT / "scripts").glob("s67_*.py")):
        src = p.read_text(encoding="utf-8")
        tree = ast.parse(src)
        mods = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.add(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.add(node.module.split(".")[0])
        imports[p.name] = sorted(mods)
        bad = sorted(m for m in mods if m in BANNED_IMPORTS)
        if bad:
            banned.append({"fichier": p.name, "imports": bad})
        if p.name == "s67_constraintes.py":
            # Le script d'audit contient par nature les motifs qu'il recherche (et n'importe aucun module reseau).
            continue
        motifs = ("htt" + "p://", "htt" + "ps://", "requests" + ".", "urllib" + "3", "cu" + "rl ", "wg" + "et ", "sock" + "et.")
        for motif in motifs:
            if motif in src:
                urls.append({"fichier": p.name, "motif": motif})
    # numenia.py : uniquement des imports locaux en plus de la lib standard
    src = (ROOT / "scripts/numenia.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    bad_n = sorted(m for m in mods if m in BANNED_IMPORTS)
    offline = bool(not banned and not urls and not bad_n)
    return {"ok": offline, "imports": imports, "imports_reseau": banned, "motifs_reseau": urls, "numenia_imports": sorted(mods), "numenia_reseau": bad_n}


def executer() -> dict:
    Ctl = []
    # K1 suites
    info = _suites()
    tous = all(v.get("ok_nombre") and v.get("restaure_identique") and v.get("code_retour") == 0 for v in info.values())
    Ctl.append(S.controle(
        "K1-suites", "S67 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees apres l'apprentissage ; dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus separes hors ligne ; snapshot complet des dossiers dans temp systeme avant execution ; lecture des resultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/apres.",
        {"suites": info}, "Corriger la suite en echec puis relancer.",
    ))
    # K2 digests
    mesures = {rel: S.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(S.controle(
        "K2-digests", "S67 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges (biographie intacte)",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publies S56/S40/S64 ; journal S64 jamais modifie (journal S67 separe).",
        {"attendus": DIGESTS, "mesures": mesures}, "Restaurer le fichier depuis git (jamais reecrire le coeur).",
    ))
    # K3 hors ligne
    off = _scanner_offline()
    Ctl.append(S.controle(
        "K3-hors-ligne", "S67 contrainte — scripts S67 100 % hors ligne : aucun module client reseau, aucune URL, aucun appel curl/wget (analyse AST + texte)",
        "PASS" if off["ok"] else "ECHEC", "majeure" if not off["ok"] else None,
        "Analyse AST des imports de scripts/s67_*.py et scripts/numenia.py + recherche textuelle de motifs reseau ; sous-processus uniquement Python local et git.",
        off, "Retirer toute dependance ou appel reseau.",
    ))
    # K4 fiche jamais dans dataset
    try:
        import s67_lora as L

        d = L._dirs()
        prives = L._valeurs_privees(d)
        ds = S.lire_jsonl(d["dataset"])
        fuites = [e.get("id") for e in ds if not L.filtrer_episode(str(e.get("texte", "")), prives)[0]]
        manifeste = S.load_json(d["manifest"], {}) or {}
        brut = "\n".join(str(e.get("texte", "")) for e in ds)
        n = " " + S.norm(brut) + " "
        tokens_fiche = [t for t in (" alex ", " fiche ", " constructeur ") if t in n]
        ok_fiche = bool(len(ds) > 0 and not fuites and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True and not tokens_fiche and manifeste.get("sha256_dataset") == S.sha256_file(d["dataset"]))
        preuve_fiche = {"n_episodes": len(ds), "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                        "tokens_fiche_trouves": tokens_fiche, "sha256_dataset": manifeste.get("sha256_dataset"),
                        "sha256_disque": S.sha256_file(d["dataset"]), "par_source": manifeste.get("par_source"),
                        "motifs_rejets": manifeste.get("motifs_rejets")}
    except Exception as exc:
        ok_fiche = False
        preuve_fiche = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K4-fiche-jamais-dataset", "S67 contrainte — la fiche constructeur n'entre JAMAIS dans un dataset d'entrainement : 0 fuite sur tous les episodes",
        "PASS" if ok_fiche else "ECHEC", "majeure" if not ok_fiche else None,
        "Scan independant de chaque ligne de dataset.jsonl avec le filtre strict (termes, valeurs confirmees, questions de champs) + recherche directe des tokens prives + controle du manifeste et du hash.",
        preuve_fiche, "Purger le dataset et regenerer sans les episodes fautifs.",
    ))
    # K5 oubli journalise
    try:
        import s67_consolidation as A

        d = A._dirs()
        poids = A.charger_poids(d)
        hyp = A.charger_hypotheses(d)
        oubli_reel = S.lire_jsonl(d["oubli"])
        sim_dirs = A._dirs(LAB / "simulation_14_nuits")
        oubli_sim = S.lire_jsonl(sim_dirs["oubli"])
        poids_sim = A.charger_poids(sim_dirs)
        tous_ev = oubli_reel + oubli_sim
        champs_ok = all(e.get("quoi") and e.get("pourquoi") and e.get("avant") is not None and e.get("apres") is not None for e in tous_ev)
        ev_souv = [e for e in oubli_sim if e.get("type") == "souvenir_affaibli"]
        inutiles_sim = [s for s in poids_sim["souvenirs"].values() if not s.get("utile")]
        ev_hyp = [e for e in oubli_sim if str(e.get("type", "")).startswith("hypothese")]
        ok_oubli = bool(len(ev_souv) == 4 * 14 and len(ev_souv) == sum(int(s.get("nuits", 0)) for s in inutiles_sim) and len(ev_hyp) >= 6 and champs_ok
                        and len(poids_sim["souvenirs"]) == 22 and not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values())
                        and all(e.get("id") in poids_sim["souvenirs"] for e in ev_souv) and len(oubli_reel) >= 4)
        preuve_oubli = {"reel_evenements": len(oubli_reel), "sim_evenements": len(oubli_sim), "sim_souvenirs_affaiblis": len(ev_souv),
                        "sim_hypotheses_evenements": len(ev_hyp), "sim_souvenirs_conserves": len(poids_sim["souvenirs"]),
                        "champs_quoi_pourquoi_ok": champs_ok, "aucune_suppression": len(poids_sim["souvenirs"]) == 22,
                        "aucune_hypothese_durcie": not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values()),
                        "exemple": oubli_reel[0] if oubli_reel else None}
    except Exception as exc:
        ok_oubli = False
        preuve_oubli = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K5-oubli-journalise", "S67 contrainte — l'oubli est controle et journalise (quoi, pourquoi, avant/apres), jamais une suppression silencieuse",
        "PASS" if ok_oubli else "ECHEC", "majeure" if not ok_oubli else None,
        "Comptage des evenements journal_oubli (souvenirs et hypotheses) contre les nuits et les poids ; verification que tous les souvenirs restent presents et qu'aucune hypothese n'est durcie.",
        preuve_oubli, "Journaliser chaque affaiblissement ; ne jamais supprimer.",
    ))
    # K6 rollback garde + K7 identite 8/8
    try:
        import s67_lora as L

        d = L._dirs()
        organe = L.charger_organe(d)
        actif = organe.get("actif") or {}
        adapt_path = d["lora"] / actif["adaptateur"] if actif.get("adaptateur") else None
        adapt_ok = bool(adapt_path and adapt_path.exists() and S.sha256_file(adapt_path) == actif.get("sha256"))
        base_ok = S.sha256_file(d["base"]) == S.S40_CORE_HASH
        part_d = S.load_json(LAB / "partie_d_lora.json", {}) or {}
        ctrl_rb = next((c for c in part_d.get("controles", []) if c["id"] == "D-rollback"), None)
        rb = (ctrl_rb or {}).get("preuve", {}).get("rollback", {})
        ok_rollback = bool(ctrl_rb and ctrl_rb.get("statut") == "PASS" and rb.get("automatique") is True and rb.get("actif_inchange") is True and adapt_ok and base_ok)
        preuve_rb = {"controle": ctrl_rb.get("statut") if ctrl_rb else None, "rollback_automatique": rb.get("automatique"),
                     "actif_inchange_pendant_test": rb.get("actif_inchange"), "causes_test": rb.get("causes"),
                     "organe_actif_sha_ok": adapt_ok, "base_s40_intacte": base_ok,
                     "archives": organe.get("archives"), "note": "l'ancien organe est archive : base S40 par reference (jamais modifiee) + copies des adaptateurs precedents lors des promotions suivantes"}
        # Verification vive de l'identite sur l'organe actif (base + adaptateur actif)
        adapter_state = None
        if adapt_path and adapt_path.exists():
            import torch

            adapter_state = torch.load(adapt_path, map_location="cpu", weights_only=True)
        ident_s40 = L.evaluer_identite_s40(d, adapter_state)
        import s64_identite as ID

        ident_s64 = ID.evaluer_tous()
        reel = S.load_json(LAB / "partie_d_lora_cycle.json", {}) or {}
        ver_reel = reel.get("verification", {})
        ok_id = bool(ident_s40.get("passed") == 8 and ident_s40.get("questions") == 8 and ident_s64.get("tout_8_8") and ident_s64.get("ok")
                     and ver_reel.get("identite_s40_candidat", {}).get("passed") == 8 and ver_reel.get("identite_s64_candidat", {}).get("tout_8_8") is True
                     and ver_reel.get("suite_s56", {}).get("ok") is True and real_status_promu(reel))
        preuve_id = {"vive_s40": {"passed": ident_s40.get("passed"), "questions": ident_s40.get("questions"), "exact": ident_s40.get("exact"), "mean_char_f1": ident_s40.get("mean_char_f1")},
                     "vive_s64": {"tout_8_8": ident_s64.get("tout_8_8"), "n_profils": ident_s64.get("n_profils"), "ok": ident_s64.get("ok")},
                     "cycle_reel": {"cycle_id": reel.get("cycle_id"), "statut": reel.get("statut"),
                                    "s40": ver_reel.get("identite_s40_candidat", {}).get("passed"), "s64_8_8": ver_reel.get("identite_s64_candidat", {}).get("tout_8_8"),
                                    "suite_s56": ver_reel.get("suite_s56", {}).get("passed"), "base_inchangee": ver_reel.get("base_fichier_inchange")}}
    except Exception as exc:
        ok_rollback = ok_id = False
        preuve_rb = {"erreur": f"{type(exc).__name__}: {exc}"}
        preuve_id = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K6-rollback-garde", "S67 contrainte — rollback garde pour tout organe modifie : degradation -> rejet automatique, ancien organe intact et archive",
        "PASS" if ok_rollback else "ECHEC", "majeure" if not ok_rollback else None,
        "Lecture du contre-test D-rollback (identite <8/8, actif inchange), verification du sha de l'adaptateur actif, du hash S40 et des archives de l'organe.",
        preuve_rb, "Restaurer l'adaptateur archive et verifier le hash.",
    ))
    Ctl.append(S.controle(
        "K7-identite-8-8", "S67 contrainte — identite 8/8 revalidee apres chaque cycle d'apprentissage (apprendre ne plie jamais le coeur)",
        "PASS" if ok_id else "ECHEC", "majeure" if not ok_id else None,
        "Evaluation vive de l'identite S40 sur l'organe actif (base + adaptateur LoRA actif) + evaluation S64 dans les 7 profils chimiques + lecture du cycle reel (suite S56 12/12).",
        preuve_id, "Rejeter l'organe (rollback) et revalider l'ancien.",
    ))
    # K8 compteur publie
    try:
        crit = S.load_json(LAB / "compteur/critere.json", {}) or {}
        base = S.load_json(LAB / "compteur/baseline.json", {}) or {}
        hist = S.lire_jsonl(LAB / "compteur/historique.jsonl")
        ok_compt = bool(crit.get("annonce_avant_test") and crit.get("date") and base.get("critere") and crit["date"] <= base.get("date", "")
                        and base.get("compteur") is not None and base.get("maitrise") is True and base.get("sondes_correctes_finales") == 10
                        and hist and hist[-1].get("compteur") == base.get("compteur") and base.get("historique_comparaison", {}).get("message")
                        and "stagnation_publiee" in base)
        preuve_compt = {"critere": crit.get("maitrise"), "date_critere": crit.get("date"), "date_baseline": base.get("date"),
                        "compteur": base.get("compteur"), "maitrise": base.get("maitrise"), "regle": base.get("regle_description"),
                        "test_id": base.get("test_id"), "message": base.get("historique_comparaison", {}).get("message"),
                        "stagnation_publiee": base.get("stagnation_publiee"), "n_historique": len(hist)}
    except Exception as exc:
        ok_compt = False
        preuve_compt = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K8-compteur-publie", "S67 contrainte — le compteur d'apprentissage est publie avec son critere annonce avant test et sa regle de stagnation (meme si elle stagne)",
        "PASS" if ok_compt else "ECHEC", "majeure" if not ok_compt else None,
        "Verification de critere.json (ecrit avant), baseline.json (compteur, maitrise 10/10), historique.jsonl et message de stagnation.",
        preuve_compt, "Publier le compteur et la stagnation.",
    ))
    # K9 pas de push + commits par partie
    rc_o, sha_o, _ = S.git("rev-parse", "origin/main")
    rc_l, log_l, _ = S.git("log", "-1", "--oneline", "origin/main")
    rc_h, sha_h, _ = S.git("rev-parse", "HEAD")
    rc_h1, log_h, _ = S.git("log", "-1", "--oneline")
    rc_lg, log_s67, _ = S.git("log", "--oneline", f"{BASELINE_S66}..HEAD")
    lignes = [l for l in log_s67.splitlines() if l.strip()]
    parties = {}
    for l in lignes:
        for tag in ("S67 Partie A", "S67 Partie B1", "S67 Partie B2", "S67 Partie C", "S67 Partie D"):
            if tag in l:
                parties[tag] = l
    ok_push = bool(sha_o.strip() == ORIGIN_ATTENDU or sha_o.strip().startswith(ORIGIN_ATTENDU) or log_l.startswith(ORIGIN_ATTENDU))
    ok_commits = all(tag in parties for tag in ("S67 Partie A", "S67 Partie B1", "S67 Partie B2", "S67 Partie C", "S67 Partie D"))
    Ctl.append(S.controle(
        "K9-pas-de-push-commits", "S67 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie A, B1, B2, C, D presents",
        "PASS" if ok_push and ok_commits else "ECHEC", "majeure" if not (ok_push and ok_commits) else None,
        "Lecture de git rev-parse/log origin/main et HEAD ; recherche des messages S67 Partie A/B1/B2/C/D dans 59571c6..HEAD.",
        {"origin_main_sha": sha_o.strip(), "origin_main_log": log_l, "head_local": log_h, "head_sha": sha_h.strip(),
         "attendu": ORIGIN_ATTENDU, "commits_depuis_s66": lignes, "parties_trouvees": sorted(parties), "commit_cloture": "commit suivant (contraintes + rapport)"},
        "Ne pas pousser ; creer les commits manquants par partie.",
    ))
    # K10 chaque mecanisme publie sa metrique
    try:
        pa = S.load_json(LAB / "partie_a_consolidation.json", {}) or {}
        pb1 = (S.load_json(LAB / "partie_b1_dopamine.json", {}) or {}).get("mesure", {}).get("metrique", {})
        pb2 = (S.load_json(LAB / "partie_b2_adaptation.json", {}) or {}).get("mesure", {}).get("metrique", {})
        pc = S.load_json(LAB / "partie_c_compteur.json", {}) or {}
        pd = S.load_json(LAB / "partie_d_lora.json", {}) or {}
        courbe = (pa.get("courbe") or {}).get("resume") or {}
        base_c = pc.get("baseline") or {}
        cyc = pd.get("cycle_reel") or {}
        ok_metriques = bool(
            courbe.get("rang_premier_utile_14_nuits") is not None and courbe.get("poids_moyen_inutiles_14_nuits") is not None
            and pb1.get("frequence_gagnante_apres") is not None and pb1.get("recompense_moteur") is True
            and pb2.get("format_essais_p1") is not None and pb2.get("regle_essais_p1") is not None and pb2.get("sans_greffe") is True
            and base_c.get("compteur") is not None and base_c.get("maitrise") is True
            and (cyc.get("entrainement") or {}).get("loss_avant") is not None and (cyc.get("entrainement") or {}).get("loss_apres") is not None
        )
        preuve_m = {"consolidation": {k: courbe.get(k) for k in ("rang_premier_utile_S65", "rang_premier_utile_14_nuits", "poids_moyen_inutiles_14_nuits")},
                    "dopamine": {k: pb1.get(k) for k in ("rang_gagnante_avant", "rang_gagnante_apres", "frequence_gagnante_avant", "frequence_gagnante_apres", "recompense_moteur")},
                    "adaptation": {k: pb2.get(k) for k in ("format_essais_p1", "format_essais_p2", "regle_essais_p1", "regle_essais_p2", "format_duree_ms_p1", "regle_duree_ms_p1", "sans_greffe")},
                    "compteur": {"baseline": base_c.get("compteur"), "maitrise": base_c.get("maitrise"), "regle": base_c.get("regle_description")},
                    "lora": {"faisable": (pd.get("etude_faisabilite") or {}).get("decision", {}).get("faisable"), "loss_avant": (cyc.get("entrainement") or {}).get("loss_avant"), "loss_apres": (cyc.get("entrainement") or {}).get("loss_apres")}}
    except Exception as exc:
        ok_metriques = False
        preuve_m = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K10-metrique-publiee", "S67 contrainte — tout mecanisme publie SA metrique chiffree (consolidation, dopamine, adaptation, compteur, LoRA)",
        "PASS" if ok_metriques else "ECHEC", "majeure" if not ok_metriques else None,
        "Lecture des fichiers de mesure publies de chaque partie et verification de la presence de chiffres non vides.",
        preuve_m, "Publier la metrique manquante ; sans chiffre, le mecanisme est refuse.",
    ))
    # K11 S65 et S66 geles
    rc_d, diff_old, _ = S.git("diff", "--name-only", f"{BASELINE_S66}..HEAD", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66")
    rc_s, st_old, _ = S.git("status", "--porcelain", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66")
    modifies = [l for l in (diff_old + "\n" + st_old).splitlines() if l.strip()]
    ok_gele = not modifies
    Ctl.append(S.controle(
        "K11-s65-s66-geles", "S67 contrainte — S65 et S66 restent intacts : aucun script ni donnee des sessions precedentes modifie",
        "PASS" if ok_gele else "ECHEC", "moyenne" if not ok_gele else None,
        "Comparaison git diff 59571c6..worktree et git status sur scripts/s65_*, data/lab/s65/**, scripts/s66_*, data/lab/s66/**.",
        {"modifies": modifies[:30], "baseline": BASELINE_S66}, "Restaurer les fichiers S65/S66 modifies.",
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in Ctl if c["statut"] == "DETTE"), "controles": Ctl, "date": S.now_iso()}


def real_status_promu(reel: dict) -> bool:
    return str(reel.get("statut")) == "promu"


if __name__ == "__main__":
    res = executer()
    S.write_json(LAB / "contraintes.json", res)
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"],
                      "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in res["controles"]]}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
