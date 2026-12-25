#!/usr/bin/env python3
"""S68 — revalidation des contraintes dures.

  K1  suites S56 12/12, S54 10/10, S46b 10/10 (snapshot/restauration identique)
  K2  digests S43 (memoire, dialogues), coeur S40 production.pt, journal S64 inchanges
  K3  scripts S68 100 % hors ligne (AST + motifs)
  K4  la fiche constructeur n'est JAMAIS dans le dataset LoRA S68 (scan + manifeste + revue 20)
  K5  oubli journalise (quoi/pourquoi, aucun suppression)
  K6  rollback garde (preuve sandbox S68 C2 + organe actif sha + base S40 + archives)
  K7  identite 8/8 revalidee apres chaque cycle (S40 et S64 x 7 profils, verification vive)
  K8  compteur publie : critere avant test, 3 mesures, tendance, stagnation en tete
  K9  aucun push (origin/main d53b8bd) + commits par partie A, B, C, D
  K10 chaque mecanisme publie SA metrique chiffree
  K11 S65/S66 geles, scripts S67 intacts ; donnees S67 modifiees seulement par les points de greffe publies
  K12 verificateurs S67 restent PASS (dopamine, adaptation, compteur, consolidation, lora, contraintes 11/11)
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
import s68_common as S  # noqa: E402

BASELINE_S67 = "b2772d8"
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
S67_ALLOWED_DATA = ("lora/", "consolidation/memoire_poids.json", "dopamine/etat.json", "dopamine/journal.jsonl",
                    "consolidation/cycles.jsonl", "consolidation/oubli.jsonl", "contraintes.json",
                    "partie_a_consolidation.json", "partie_b1_dopamine.json", "partie_b2_adaptation.json",
                    "partie_c_compteur.json", "partie_d_lora.json")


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
    tmp = Path(tempfile.mkdtemp(prefix="s68_constraintes_"))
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
    for p in sorted((ROOT / "scripts").glob("s68_*.py")):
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
        if p.name == "s68_constraintes.py":
            continue
        motifs = ("htt" + "p://", "htt" + "ps://", "requests" + ".", "urllib" + "3", "cu" + "rl ", "wg" + "et ", "sock" + "et.")
        for motif in motifs:
            if motif in src:
                urls.append({"fichier": p.name, "motif": motif})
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
    # K1
    info = _suites()
    tous = all(v.get("ok_nombre") and v.get("restaure_identique") and v.get("code_retour") == 0 for v in info.values())
    Ctl.append(S.controle(
        "K1-suites", "S68 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees ; dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus separes hors ligne ; snapshot complet des dossiers dans temp systeme avant execution ; lecture des resultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/apres.",
        {"suites": info}, "Corriger la suite en echec puis relancer."))
    # K2
    mesures = {rel: S.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(S.controle(
        "K2-digests", "S68 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publies S56/S40/S64 ; journal S64 jamais modifie (journal S68 separe).",
        {"attendus": DIGESTS, "mesures": mesures}, "Restaurer le fichier depuis git (jamais reecrire le coeur)."))
    # K3
    off = _scanner_offline()
    Ctl.append(S.controle(
        "K3-hors-ligne", "S68 contrainte — scripts S68 100 % hors ligne : aucun module client reseau, aucune URL, aucun curl/wget",
        "PASS" if off["ok"] else "ECHEC", "majeure" if not off["ok"] else None,
        "Analyse AST des imports de scripts/s68_*.py et scripts/numenia.py + recherche textuelle de motifs reseau.",
        off, "Retirer toute dependance ou appel reseau."))
    # K4
    try:
        import s68_lora as L
        import s67_lora as L67

        prives = L67._valeurs_privees(L67._dirs())
        ep = S.lire_jsonl(L.DATASET_PATH)
        fuites = [e.get("id") for e in ep if not L67.filtrer_episode(str(e.get("texte", "")), prives)[0]]
        manifeste = S.load_json(L.MANIFEST_PATH, {}) or {}
        revue = S.load_json(L.REVUE_PATH, {}) or {}
        brut = "\n".join(str(e.get("texte", "")) for e in ep)
        n = " " + S.norm(brut) + " "
        tokens = [t for t in (" alex ", " fiche ", " constructeur ") if t in n]
        ok_fiche = bool(len(ep) == 169 and not fuites and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True
                        and not tokens and manifeste.get("sha256_dataset") == S.sha256_file(L.DATASET_PATH)
                        and revue.get("ok") is True and revue.get("n_verdicts_valides") == 20 and revue.get("sha256_dataset") == manifeste.get("sha256_dataset"))
        preuve_fiche = {"n_episodes": len(ep), "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                        "tokens_fiche_trouves": tokens, "sha256_dataset": manifeste.get("sha256_dataset"),
                        "sha256_disque": S.sha256_file(L.DATASET_PATH), "revue_20_ok": revue.get("ok"),
                        "par_source": manifeste.get("par_source"), "motifs_rejets": manifeste.get("motifs_rejets")}
    except Exception as exc:
        ok_fiche = False
        preuve_fiche = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K4-fiche-jamais-dataset", "S68 contrainte — la fiche constructeur n'entre JAMAIS dans le dataset : 0 fuite sur les 169 episodes + revue a l'oeil de 20",
        "PASS" if ok_fiche else "ECHEC", "majeure" if not ok_fiche else None,
        "Scan independant de chaque ligne avec le filtre strict S67 + tokens prives + manifeste/hash + revue 20 chiffree.",
        preuve_fiche, "Purger le dataset et regenerer sans les episodes fautifs."))
    # K5
    try:
        import s67_consolidation as A

        d = A._dirs()
        oubli_reel = S.lire_jsonl(d["oubli"])
        sim_dirs = A._dirs(LAB / "simulation_14_nuits") if (LAB / "simulation_14_nuits").exists() else A._dirs(S.LAB_S67 / "simulation_14_nuits")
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
                        "champs_quoi_pourquoi_ok": champs_ok, "aucune_suppression": len(poids_sim["souvenirs"]) == 22,
                        "aucune_hypothese_durcie": not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values())}
    except Exception as exc:
        ok_oubli = False
        preuve_oubli = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K5-oubli-journalise", "S68 contrainte — l'oubli reste controle et journalise (quoi, pourquoi, avant/apres), aucune suppression silencieuse",
        "PASS" if ok_oubli else "ECHEC", "majeure" if not ok_oubli else None,
        "Comptage des evenements oubli (souvenirs et hypotheses) contre les nuits et les poids ; tous les souvenirs restent presents ; aucune hypothese durcie.",
        preuve_oubli, "Journaliser chaque affaiblissement ; ne jamais supprimer."))
    # K6 + K7
    try:
        import s67_lora as L67
        import s64_identite as ID
        import torch

        d = L67._dirs()
        organe = L67.charger_organe(d)
        actif = organe.get("actif") or {}
        adapt_path = d["lora"] / actif["adaptateur"] if actif.get("adaptateur") else None
        adapt_ok = bool(adapt_path and adapt_path.exists() and S.sha256_file(adapt_path) == actif.get("sha256"))
        base_ok = S.sha256_file(d["base"]) == S.S40_CORE_HASH
        pc2 = S.load_json(LAB / "partie_c2_lora.json", {}) or {}
        ctrl_rb = next((c for c in pc2.get("controles", []) if c["id"] == "C2-rollback-garde"), None)
        pd67 = S.load_json(S.LAB_S67 / "partie_d_lora.json", {}) or {}
        ctrl_rb67 = next((c for c in pd67.get("controles", []) if c["id"] == "D-rollback"), None)
        arch = [a for a in organe.get("archives") or [] if a.get("type") == "adaptateur_archive"]
        ok_rollback = bool(ctrl_rb and ctrl_rb.get("statut") == "PASS" and ctrl_rb67 and ctrl_rb67.get("statut") == "PASS"
                           and adapt_ok and base_ok and arch and actif.get("version") == 2)
        preuve_rb = {"C2_rollback_garde": (ctrl_rb or {}).get("statut"), "D_rollback_S67": (ctrl_rb67 or {}).get("statut"),
                     "organe_actif_version": actif.get("version"), "organe_actif_sha_ok": adapt_ok, "base_s40_intacte": base_ok,
                     "archives": arch, "prochain_autorise": organe.get("prochain_autorise") or (S.load_json(d["registre"], {}) or {}).get("prochain_autorise")}
        adapter_state = torch.load(adapt_path, map_location="cpu", weights_only=True) if adapt_path and adapt_path.exists() else None
        ident_s40 = L67.evaluer_identite_s40(d, adapter_state)
        ident_s64 = ID.evaluer_tous()
        cyc2 = S.load_json(LAB / "lora/cycle.json", {}) or {}
        ver2 = cyc2.get("verification") or {}
        reel67 = S.load_json(S.LAB_S67 / "partie_d_lora_cycle.json", {}) or {}
        ver67 = reel67.get("verification") or {}
        ok_id = bool(ident_s40.get("passed") == 8 and ident_s40.get("questions") == 8 and ident_s64.get("tout_8_8") and ident_s64.get("ok")
                     and ver2.get("identite_s40_candidat", {}).get("passed") == 8 and ver2.get("identite_s64_candidat", {}).get("tout_8_8") is True
                     and ver2.get("suite_s56", {}).get("ok") is True and cyc2.get("statut") == "promu"
                     and ver67.get("identite_s40_candidat", {}).get("passed") == 8 and ver67.get("identite_s64_candidat", {}).get("tout_8_8") is True
                     and ver67.get("suite_s56", {}).get("ok") is True and reel67.get("statut") == "promu")
        preuve_id = {"vive_s40": {"passed": ident_s40.get("passed"), "questions": ident_s40.get("questions"), "exact": ident_s40.get("exact"), "mean_char_f1": ident_s40.get("mean_char_f1")},
                     "vive_s64": {"tout_8_8": ident_s64.get("tout_8_8"), "n_profils": ident_s64.get("n_profils"), "ok": ident_s64.get("ok")},
                     "cycle2_s68": {"cycle_id": cyc2.get("cycle_id"), "statut": cyc2.get("statut"), "s40": ver2.get("identite_s40_candidat", {}).get("passed"),
                                    "s64_8_8": ver2.get("identite_s64_candidat", {}).get("tout_8_8"), "suite_s56": ver2.get("suite_s56", {}).get("passed"), "base_inchangee": ver2.get("base_fichier_inchange")},
                     "cycle1_s67": {"cycle_id": reel67.get("cycle_id"), "statut": reel67.get("statut"), "s40": ver67.get("identite_s40_candidat", {}).get("passed")}}
    except Exception as exc:
        ok_rollback = ok_id = False
        preuve_rb = {"erreur": f"{type(exc).__name__}: {exc}"}
        preuve_id = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K6-rollback-garde", "S68 contrainte — rollback garde pour tout organe modifie : rejet automatique teste, ancien adaptateur archive, base S40 intacte",
        "PASS" if ok_rollback else "ECHEC", "majeure" if not ok_rollback else None,
        "Preuves C2-rollback-garde (sandbox S68) + D-rollback (S67), sha de l'adaptateur actif v2, hash S40, archive v1 presente.",
        preuve_rb, "Restaurer l'adaptateur archive et verifier le hash."))
    Ctl.append(S.controle(
        "K7-identite-8-8", "S68 contrainte — identite 8/8 revalidee apres chaque cycle (S40 sur organe actif v2 + S64 8/8 x 7 profils, verification vive)",
        "PASS" if ok_id else "ECHEC", "majeure" if not ok_id else None,
        "Evaluation vive S40 (base S40 + adaptateur LoRA actif v2) et S64 dans les 7 profils + lecture des verifications des cycles 1 et 2 (suite S56 12/12).",
        preuve_id, "Rejeter l'organe (rollback) et revalider l'ancien."))
    # K8 compteur publie S68
    try:
        import s68_compteur as B

        crit = S.load_json(B.CRITERE_PATH, {}) or {}
        res = S.load_json(B.SESSIONS_PATH, {}) or {}
        sessions = res.get("sessions") or []
        tendance = res.get("tendance") or {}
        vb = B.verifier()
        ok_compt = bool(crit.get("annonce_avant_test") and crit.get("date") and len(sessions) >= 3
                        and crit.get("date") <= sessions[0].get("date", "")
                        and vb.get("ok") and tendance and ("stagnation" in str(tendance).lower() or tendance.get("baisse_publiee") is False))
        preuve_compt = {"critere_date": crit.get("date"), "premiere_session": sessions[0].get("date") if sessions else None,
                        "n_sessions": len(sessions), "tendance": tendance, "verifier_B": {"ok": vb.get("ok"), "n_pass": vb.get("n_pass"), "n_echec": vb.get("n_echec")},
                        "compteurs": [s.get("compteur") for s in sessions]}
    except Exception as exc:
        ok_compt = False
        preuve_compt = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K8-compteur-publie", "S68 contrainte — le compteur publie son critere ecrit AVANT test, ses 3 mesures inedites, sa tendance et sa stagnation en tete",
        "PASS" if ok_compt else "ECHEC", "majeure" if not ok_compt else None,
        "Verification directe critere.json, sessions.json (3 mesures), tendance + re-execution du verificateur B (5 controles) sans relancer aucune mesure.",
        preuve_compt, "Publier la stagnation/tendance ; ne jamais relancer pour ameliorer le chiffre."))
    # K9
    rc_o, sha_o, _ = S.git("rev-parse", "origin/main")
    rc_l, log_l, _ = S.git("log", "-1", "--oneline", "origin/main")
    rc_h, sha_h, _ = S.git("rev-parse", "HEAD")
    rc_h1, log_h, _ = S.git("log", "-1", "--oneline")
    rc_lg, log_s68, _ = S.git("log", "--oneline", f"{BASELINE_S67}..HEAD")
    lignes = [l for l in log_s68.splitlines() if l.strip()]
    parties = {}
    for l in lignes:
        for tag in ("S68 Partie A", "S68 Partie B", "S68 Partie C", "S68 Partie D"):
            if tag in l and tag not in parties:
                parties[tag] = l
    ok_push = bool(sha_o.strip() == ORIGIN_ATTENDU or sha_o.strip().startswith(ORIGIN_ATTENDU) or log_l.startswith(ORIGIN_ATTENDU))
    ok_commits = all(tag in parties for tag in ("S68 Partie A", "S68 Partie B", "S68 Partie C", "S68 Partie D"))
    Ctl.append(S.controle(
        "K9-pas-de-push-commits", "S68 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie A, B, C, D presents",
        "PASS" if ok_push and ok_commits else "ECHEC", "majeure" if not (ok_push and ok_commits) else None,
        "Lecture git rev-parse/log origin/main et HEAD ; recherche des messages S68 Partie A/B/C/D dans b2772d8..HEAD.",
        {"origin_main_sha": sha_o.strip(), "origin_main_log": log_l, "head_local": log_h, "head_sha": sha_h.strip(),
         "attendu": ORIGIN_ATTENDU, "commits_depuis_s67": lignes, "parties_trouvees": sorted(parties), "commit_cloture": "commit suivant (contraintes + rapport)"},
        "Ne pas pousser ; creer les commits manquants par partie."))
    # K10
    try:
        pa = S.load_json(LAB / "partie_a_nuits.json", {}) or {}
        cnt = S.load_json(LAB / "compteur/sessions.json", {}) or {}
        c1 = S.load_json(LAB / "partie_c1_voix.json", {}) or {}
        c2 = S.load_json(LAB / "partie_c2_lora.json", {}) or {}
        dd = S.load_json(LAB / "dettes.json", {}) or {}
        av = S.load_json(LAB / "voix/voix_avant_apres.json", {}) or {}
        cyc = S.load_json(LAB / "lora/cycle.json", {}) or {}
        sessions = cnt.get("sessions") or []
        ok_met = bool(pa.get("controles") and len(sessions) == 3 and (cnt.get("tendance") or {}).get("moyenne_s68") is not None
                      and av.get("episode_change") is True and av.get("reponse_changee") is True and (av.get("apres", {}).get("suite_frais", {}) or {}).get("ok") is True
                      and len(S.lire_jsonl(LAB / "lora/dataset.jsonl")) == 169 and (cyc.get("entrainement") or {}).get("loss_avant") is not None
                      and (cyc.get("entrainement") or {}).get("loss_apres") is not None
                      and dd.get("zero_dette_sans_statut") is True and (dd.get("compte") or {}).get("REPAREE") is not None)
        preuve_m = {"A": {"n_nuits_reelles_couvertes": (S.load_json(LAB / "nuits/courbe_reelle.json", {}) or {}).get("n_nuits_reelles_couvertes"),
                          "n_restantes": (S.load_json(LAB / "nuits/courbe_reelle.json", {}) or {}).get("n_nuits_reelles_restantes")},
                    "B": {"compteurs": [s.get("compteur") for s in sessions], "tendance": cnt.get("tendance")},
                    "C1": {"episode_change": av.get("episode_change"), "suite_apres": (av.get("apres", {}).get("suite_frais", {}) or {}).get("passed")},
                    "C2": {"dataset_n": len(S.lire_jsonl(LAB / "lora/dataset.jsonl")), "loss_avant": (cyc.get("entrainement") or {}).get("loss_avant"),
                           "loss_apres": (cyc.get("entrainement") or {}).get("loss_apres")},
                    "D": {"compte": dd.get("compte"), "zero_dette_sans_statut": dd.get("zero_dette_sans_statut")}}
    except Exception as exc:
        ok_met = False
        preuve_m = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K10-metrique-publiee", "S68 contrainte — tout mecanisme publie SA metrique chiffree (nuits, compteur, voix, LoRA, dettes)",
        "PASS" if ok_met else "ECHEC", "majeure" if not ok_met else None,
        "Lecture des fichiers de mesure publies de chaque partie et verification de chiffres non vides.",
        preuve_m, "Publier la metrique manquante ; sans chiffre, le mecanisme est refuse."))
    # K11 S65/S66 geles + scripts S67 intacts + donnees S67 passages publies seulement
    rc_d, diff_old, _ = S.git("diff", "--name-only", f"{BASELINE_S67}..HEAD", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66", "scripts/s67_*")
    rc_s, st_old, _ = S.git("status", "--porcelain", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66", "scripts/s67_*")
    modifies = [l for l in (diff_old + "\n" + st_old).splitlines() if l.strip()]
    rc_d67, diff67, _ = S.git("diff", "--name-only", f"{BASELINE_S67}..HEAD", "--", "data/lab/s67")
    rc_s67, st67, _ = S.git("status", "--porcelain", "--", "data/lab/s67")
    bruts67 = [l for l in (diff67 + "\n" + st67).splitlines() if l.strip()]
    mods67 = sorted({l.split()[-1] for l in bruts67})
    hors = [m for m in mods67 if not any(m == "data/lab/s67/" + a or m.startswith("data/lab/s67/" + a) for a in S67_ALLOWED_DATA)]
    ok_gele = bool(not modifies and not hors)
    Ctl.append(S.controle(
        "K11-s65-s66-geles-s67-scripts", "S68 contrainte — S65/S66 intacts, scripts S67 intacts ; donnees S67 modifiees uniquement aux points de greffe publies (organe LoRA, poids consolidation, dopamine compteur)",
        "PASS" if ok_gele else "ECHEC", "moyenne" if not ok_gele else None,
        "git diff/status depuis b2772d8 sur scripts/s65-67, data/lab/s65-66 et data/lab/s67 ; liste blanche des chemins S67 modifies.",
        {"modifies_interdits": modifies[:30], "s67_modifies": mods67[:40], "s67_hors_liste_blanche": hors, "liste_blanche": list(S67_ALLOWED_DATA)},
        "Restaurer les fichiers S65/S66/S67 interdits."))
    # K12 verificateurs S67 restent PASS
    try:
        v67 = S.load_json(LAB / "verifs_s67.json", {}) or {}
        attendus_v = {"dopamine": True, "adaptation": True, "compteur": True, "consolidation": True, "lora": True, "contraintes": True}
        ok_v67 = bool(all(v67.get(k, {}).get("ok") is True for k in attendus_v) and v67.get("contraintes", {}).get("n_pass") == 11
                      and v67.get("contraintes", {}).get("n_echec") == 0)
        preuve_v67 = {k: {"ok": v67.get(k, {}).get("ok"), "n_pass": v67.get(k, {}).get("n_pass"), "n_echec": v67.get(k, {}).get("n_echec")} for k in attendus_v}
    except Exception as exc:
        ok_v67 = False
        preuve_v67 = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K12-verifs-s67", "S68 contrainte — les verificateurs S67 restent tous PASS apres les modifications S68 (dopamine, adaptation, compteur, consolidation, lora, contraintes 11/11)",
        "PASS" if ok_v67 else "ECHEC", "majeure" if not ok_v67 else None,
        "Lecture de data/lab/s68/verifs_s67.json produit par l'execution reelle des 6 verificateurs S67.",
        preuve_v67, "Relancer les verificateurs S67 et corriger la regression."))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in Ctl if c["statut"] == "DETTE"), "controles": Ctl, "date": S.now_iso()}


if __name__ == "__main__":
    res = executer()
    S.write_json(LAB / "contraintes.json", res)
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"],
                      "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in res["controles"]]}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
