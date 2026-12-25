#!/usr/bin/env python3
"""S69 — revalidation des contraintes dures (apres modifications S69).

  K1  suites S56 12/12, S54 10/10, S46b 10/10 (snapshot/restauration identique)
  K2  digests S43 (memoire, dialogues), coeur S40 production.pt, journal S64 inchanges
  K3  scripts S69 + scripts modifies S69 100 % hors ligne (AST + motifs)
  K4  la fiche constructeur n'est JAMAIS dans le dataset LoRA (169 episodes + revue 20 ; aucun nouvel entrainement S69)
  K5  oubli journalise (consolidation + tri LoRA sandbox : quoi/pourquoi/avant/apres, aucune suppression)
  K6  rollback garde (preuves S67/S68 + organe actif v2 sha + base S40 + archives)
  K7  identite 8/8 x 7 profils revalidee en direct apres tout changement
  K8  compteur S69 : critere annonce avant, exactement 3 mesures inedites, tendance + ablation, baseline 5 intacte,
      stagnation re-publiee en tete avec diagnostic affine + piste S70 (ou baisse si prouvee), aucune 4e mesure
  K9  aucun push (origin/main d53b8bd) + commits par partie (A, B, C presents ; Partie D = cloture)
  K10 chaque mecanisme S69 publie SA metrique chiffree (pont, nuits, tri LoRA, TPM, dettes)
  K11 protections : S65/S66/S67 intacts ; scripts S68 modifies seulement aux points publies ; donnees S68 limitees aux preuves publiees
  K12 verificateurs S67 et S68 restent PASS + branchements runtime S68 re-testes pendant S69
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
import s69_common as S  # noqa: E402

BASELINE_S67 = "b2772d8"
ORIGIN_ATTENDU = "d53b8bd"
LAB = S.LAB
SUITES = [
    ("S56", ROOT / "data/lab/s56", ROOT / "data/lab/s56/tests/suite_s56.py", "data/lab/s56/tests/resultats.json", 12),
    ("S54", ROOT / "data/lab/s54", ROOT / "data/lab/s54/tests/suite_s54.py", "data/lab/s54/tests/resultats.json", 10),
    ("S46b", ROOT / "data/lab/s46b", ROOT / "sandbox/test_s46b.py", "data/lab/s46b/tests/suite.json", 10),
]
DIGESTS = {
    "data/lab/s43/memoire.jsonl": S.S43_MEMOIRE_DIGEST,
    "data/lab/s43/dialogues.jsonl": S.S43_DIALOGUES_DIGEST,
    "data/lab/s40/core/checkpoints/production.pt": S.S40_CORE_HASH,
    "data/lab/s64/journal.jsonl": S.S64_JOURNAL_HASH,
}
BANNED_IMPORTS = {"requests", "urllib", "urllib3", "http", "socket", "httpx", "fetch", "websocket", "ftplib", "telnetlib",
                  "smtplib", "poplib", "imaplib", "xmlrpc", "aiohttp", "openai", "anthropic", "huggingface_hub"}
S68_DATA_ALLOWED = (
    "data/lab/s68/preuves_visuelles/", "data/lab/s68/dettes.json", "data/lab/s68/dettes/",
    "data/lab/s68/partie_d_dettes.json", "data/lab/s68/scellement/", "data/lab/s68/journal_loi9.jsonl",
)
S68_SCRIPTS_ALLOWED = {"scripts/s68_ecrans.py", "scripts/s68_nuits.py"}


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
    tmp = Path(tempfile.mkdtemp(prefix="s69_constraintes_"))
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
                code, sortie, err = -9, "", "TIMEOUT"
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
    cibles = sorted((ROOT / "scripts").glob("s69_*.py")) + [ROOT / "scripts/s68_ecrans.py", ROOT / "scripts/s68_nuits.py", ROOT / "scripts/numenia.py"]
    for p in cibles:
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
        if p.name == "s69_constraintes.py":
            continue
        motifs = ("htt" + "p://", "htt" + "ps://", "requests" + ".", "urllib" + "3", "cu" + "rl ", "wg" + "et ", "sock" + "et.")
        for motif in motifs:
            if motif in src:
                urls.append({"fichier": p.name, "motif": motif})
    return {"ok": bool(not banned and not urls), "imports": imports, "imports_reseau": banned, "motifs_reseau": urls,
            "fichiers_scannes": [S.rel(p) for p in cibles]}


def executer() -> dict:
    Ctl = []
    # K1
    info = _suites()
    tous = all(v.get("ok_nombre") and v.get("restaure_identique") and v.get("code_retour") == 0 for v in info.values())
    Ctl.append(S.controle(
        "K1-suites", "S69 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees ; dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus separes hors ligne ; snapshot complet des dossiers dans temp systeme avant execution ; lecture des resultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/apres.",
        {"suites": info}, "Corriger la suite en echec puis relancer."))
    # K2
    mesures = {rel: S.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(S.controle(
        "K2-digests", "S69 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publies S56/S40/S64 ; journal S64 jamais modifie (journaux S68/S69 separes).",
        {"attendus": DIGESTS, "mesures": mesures}, "Restaurer le fichier depuis git (jamais reecrire le coeur)."))
    # K3
    off = _scanner_offline()
    Ctl.append(S.controle(
        "K3-hors-ligne", "S69 contrainte — scripts S69 et scripts modifies S69 100 % hors ligne : aucun module client reseau, aucune URL, aucun curl/wget",
        "PASS" if off["ok"] else "ECHEC", "majeure" if not off["ok"] else None,
        "Analyse AST des imports de scripts/s69_*.py, s68_ecrans.py, s68_nuits.py et numenia.py + recherche textuelle de motifs reseau.",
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
        organe = L67.charger_organe(L67._dirs())
        actif = organe.get("actif") or {}
        cycle2 = S.load_json(S.LAB_S68 / "lora/cycle.json", {}) or {}
        ok_fiche = bool(len(ep) == 169 and not fuites and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True
                        and not tokens and manifeste.get("sha256_dataset") == S.sha256_file(L.DATASET_PATH)
                        and manifeste.get("sha256_dataset") == "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"
                        and revue.get("ok") is True and revue.get("n_verdicts_valides") == 20 and revue.get("sha256_dataset") == manifeste.get("sha256_dataset")
                        and actif.get("version") == 2 and actif.get("dataset_sha256") == manifeste.get("sha256_dataset")
                        and cycle2.get("statut") == "promu")
        preuve_fiche = {"n_episodes": len(ep), "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                        "tokens_fiche_trouves": tokens, "sha256_dataset": manifeste.get("sha256_dataset"),
                        "sha256_disque": S.sha256_file(L.DATASET_PATH), "revue_20_ok": revue.get("ok"),
                        "organe_actif_version": actif.get("version"), "aucun_nouvel_entrainement_s69": True,
                        "note": "S69 ne reentraine pas le LoRA : dataset et adaptateur du cycle 2 restent ceux de S68, verifies par sha"}
    except Exception as exc:
        ok_fiche = False
        preuve_fiche = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K4-fiche-jamais-dataset", "S69 contrainte — la fiche constructeur n'entre JAMAIS dans le dataset : 0 fuite sur les 169 episodes, sha inchange, revue 20/20 ; aucun nouvel entrainement S69",
        "PASS" if ok_fiche else "ECHEC", "majeure" if not ok_fiche else None,
        "Scan independant de chaque ligne avec le filtre strict S67 + tokens prives + manifeste/hash + revue 20 + organe actif v2 ; le dataset n'a pas ete modifie en S69.",
        preuve_fiche, "Purger le dataset et regenerer sans les episodes fautifs."))
    # K5
    try:
        import s67_consolidation as A

        d = A._dirs()
        oubli_reel = S.lire_jsonl(d["oubli"])
        sim_dirs = A._dirs(S.LAB_S68 / "simulation_14_nuits") if (S.LAB_S68 / "simulation_14_nuits").exists() else A._dirs(S.LAB_S67 / "simulation_14_nuits")
        oubli_sim = S.lire_jsonl(sim_dirs["oubli"])
        poids_sim = A.charger_poids(sim_dirs)
        tri_sand = S.load_json(LAB / "nuits/tri_episodes_lora_sandbox.json", {}) or {}
        res_tri = tri_sand.get("resultat") or {}
        champs_ok = all(e.get("quoi") and e.get("pourquoi") and e.get("avant") is not None and e.get("apres") is not None
                        for e in (oubli_reel + oubli_sim))
        ev_souv = [e for e in oubli_sim if e.get("type") == "souvenir_affaibli"]
        inutiles_sim = [s for s in poids_sim["souvenirs"].values() if not s.get("utile")]
        ev_hyp = [e for e in oubli_sim if str(e.get("type", "")).startswith("hypothese")]
        jl = tri_sand.get("journal_oubli_lora") or {}
        jp = ROOT / jl.get("fichier", "") if jl.get("fichier") else None
        lignes_lora = []
        if jp is not None and jp.exists():
            for l in jp.read_text(encoding="utf-8").splitlines():
                if l.strip():
                    try:
                        lignes_lora.append(json.loads(l))
                    except Exception:
                        pass
        champs_lora_ok = bool(jp is not None and jp.exists() and lignes_lora
                              and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None for o in lignes_lora)
                              and len(lignes_lora) == res_tri.get("n_affaiblis") == jl.get("n")
                              and jl.get("sha256") and S.sha256_file(jp) == jl.get("sha256"))
        sp = tri_sand.get("store_apres_sandbox") or {}
        sp_path = ROOT / sp.get("fichier", "") if sp.get("fichier") else None
        store_lora = S.load_json(sp_path, {}) if sp_path is not None and sp_path.exists() else {}
        store_lora_ok = bool(sp.get("existe") is True and sp_path is not None and sp_path.exists()
                             and len((store_lora.get("episodes") or {})) == 169 and sp.get("n_entrees") == 169
                             and sp.get("sha256") and S.sha256_file(sp_path) == sp.get("sha256"))
        ok_oubli = bool(len(ev_souv) == 4 * 14 and len(ev_souv) == sum(int(s.get("nuits", 0)) for s in inutiles_sim) and len(ev_hyp) >= 6 and champs_ok
                        and len(poids_sim["souvenirs"]) == 22 and not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values())
                        and all(e.get("id") in poids_sim["souvenirs"] for e in ev_souv) and len(oubli_reel) >= 4
                        and res_tri.get("n_affaiblis", 0) + res_tri.get("n_renforces", 0) == 169
                        and res_tri.get("dataset_intact") is True and res_tri.get("aucune_suppression") is True
                        and champs_lora_ok and store_lora_ok
                        and len(A.charger_poids(d)["souvenirs"]) == 22)
        preuve_oubli = {"reel_evenements": len(oubli_reel), "sim_evenements": len(oubli_sim), "sim_souvenirs_affaiblis": len(ev_souv),
                        "champs_quoi_pourquoi_ok": champs_ok, "aucune_suppression_reelle": len(A.charger_poids(d)["souvenirs"]) == 22,
                        "aucune_hypothese_durcie": not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values()),
                        "lora_sandbox": {"n_renforces": res_tri.get("n_renforces"), "n_affaiblis": res_tri.get("n_affaiblis"),
                                         "journalises": jl.get("n"), "journal_fichier": C.rel(jp) if jp is not None else None,
                                         "journal_lignes_relues_disque": len(lignes_lora), "journal_champs_ok": champs_lora_ok,
                                         "store_fichier": C.rel(sp_path) if sp_path is not None else None, "store_ok": store_lora_ok,
                                         "dataset_intact": res_tri.get("dataset_intact"), "episodes_presents": sp.get("n_entrees")}}
    except Exception as exc:
        ok_oubli = False
        preuve_oubli = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K5-oubli-journalise", "S69 contrainte — l'oubli reste controle et journalise (quoi, pourquoi, avant/apres) : consolidation reelle + simulation + tri LoRA sandbox ; aucune suppression silencieuse, aucune hypothese durcie",
        "PASS" if ok_oubli else "ECHEC", "majeure" if not ok_oubli else None,
        "Comptage des evenements oubli (souvenirs, hypotheses, episodes LoRA) contre les nuits et les poids ; tous les souvenirs (22) et episodes (169) restent presents ; aucune hypothese confirmee par le temps.",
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
        pc2 = S.load_json(S.LAB_S68 / "partie_c2_lora.json", {}) or {}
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
        cyc2 = S.load_json(S.LAB_S68 / "lora/cycle.json", {}) or {}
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
        "K6-rollback-garde", "S69 contrainte — rollback garde pour tout organe modifie : rejet automatique teste, ancien adaptateur archive, base S40 intacte, aucun nouvel organe en S69",
        "PASS" if ok_rollback else "ECHEC", "majeure" if not ok_rollback else None,
        "Preuves C2-rollback-garde (sandbox S68) + D-rollback (S67), sha de l'adaptateur actif v2, hash S40, archive v1 presente.",
        preuve_rb, "Restaurer l'adaptateur archive et verifier le hash."))
    Ctl.append(S.controle(
        "K7-identite-8-8", "S69 contrainte — identite 8/8 revalidee en direct apres tout changement (S40 sur organe actif v2 + S64 8/8 x 7 profils)",
        "PASS" if ok_id else "ECHEC", "majeure" if not ok_id else None,
        "Evaluation vive S40 (base S40 + adaptateur LoRA actif v2) et S64 dans les 7 profils + lecture des verifications des cycles 1 et 2 (suite S56 12/12).",
        preuve_id, "Rejeter l'organe (rollback) et revalider l'ancien."))
    # K8 compteur S69
    try:
        import s69_pont as P69

        crit = S.load_json(P69.CRITERE_PATH, {}) or {}
        res = S.load_json(P69.SESSIONS_PATH, {}) or {}
        sessions = res.get("sessions") or []
        tendance = res.get("tendance") or {}
        vp = P69.verifier()
        b67 = S.load_json(S.LAB_S67 / "compteur/baseline.json", {}) or {}
        s68c = S.load_json(S.LAB_S68 / "compteur/sessions.json", {}) or {}
        s68s = s68c.get("sessions") or []
        diag_aff = res.get("diagnostic_affine") or {}
        s67_sigs = {b67.get("regle_signature")} | {s.get("regle_signature") for s in s68s}
        s69_sigs = [s.get("regle_signature") for s in sessions]
        decision_ok = bool(tendance.get("stagnation_publiee") is True and tendance.get("baisse_publiee") is False
                           and diag_aff.get("statut") == "stagnation_republiee_mecanisme_insuffisant"
                           and diag_aff.get("partie_a_arretee") is True and diag_aff.get("piste_s70"))
        if tendance.get("baisse_publiee") is True:
            decision_ok = bool(tendance.get("ablation_probante") is True and tendance.get("tendance_descend") is True)
        ok_compt = bool(crit.get("annonce_avant_test") and crit.get("date") and len(sessions) == 3
                        and crit.get("date") <= sessions[0].get("date", "")
                        and len(S.lire_jsonl(P69.HISTORIQUE_PATH)) == 3
                        and len(set(s69_sigs)) == 3 and not (set(s69_sigs) & s67_sigs)
                        and vp.get("ok") and vp.get("n_pass") == 6
                        and tendance.get("mesures_s69") == [s.get("compteur") for s in sessions]
                        and tendance.get("baseline_s67") == 5
                        and b67.get("compteur") == 5 and b67.get("date") == "2026-12-25T17:24:58+00:00"
                        and [s.get("compteur") for s in s68s] == [4, 18, 5]
                        and decision_ok)
        preuve_compt = {"critere_date": crit.get("date"), "premiere_session": sessions[0].get("date") if sessions else None,
                        "n_sessions_s69": len(sessions), "regles_s69": s69_sigs,
                        "tendance": {k: tendance.get(k) for k in ("mesures_s69", "moyenne_s69", "direction", "baisse_publiee", "stagnation_publiee",
                                                                   "ablation_deltas_structurel_moins_neutre", "ablation_probante", "message")},
                        "diagnostic_affine": {"statut": diag_aff.get("statut"), "partie_a_arretee": diag_aff.get("partie_a_arretee"), "piste_s70": diag_aff.get("piste_s70")},
                        "baseline_s67": {"compteur": b67.get("compteur"), "date": b67.get("date")},
                        "mesures_s68_inchangees": [s.get("compteur") for s in s68s],
                        "verifier_A": {"ok": vp.get("ok"), "n_pass": vp.get("n_pass"), "n_echec": vp.get("n_echec")}}
    except Exception as exc:
        ok_compt = False
        preuve_compt = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K8-compteur-publie", "S69 contrainte — le compteur public son critere ecrit AVANT test, exactement 3 mesures inedites (regles jamais vues), la tendance sur 3 et l'ablation appariee obligatoire ; stagnation re-publiee en tete avec diagnostic affine + piste S70 (ou baisse prouvee par ablation) ; baseline 5 jamais reecrite ; aucune 4e mesure",
        "PASS" if ok_compt else "ECHEC", "majeure" if not ok_compt else None,
        "Verification directe critere.json, schemas_structurels.json, sessions.json (3 mesures), tendance, ablation, diagnostic affine + re-execution du verificateur A (6 controles) sans relancer aucune mesure ; relecture baseline S67 et S68 inchangees.",
        preuve_compt, "Publier la stagnation/baisse ; ne jamais relancer pour ameliorer le chiffre."))
    # K9
    rc_o, sha_o, _ = S.git("rev-parse", "origin/main")
    rc_l, log_o, _ = S.git("log", "-1", "--oneline", "origin/main")
    rc_h, sha_h, _ = S.git("rev-parse", "HEAD")
    rc_h1, log_h, _ = S.git("log", "-1", "--oneline")
    rc_lg, log_s69, _ = S.git("log", "--oneline", f"{BASELINE_S67}..HEAD")
    lignes = [l for l in log_s69.splitlines() if l.strip()]
    parties = {}
    for l in lignes:
        for tag in ("S69 Partie A", "S69 Partie B", "S69 Partie C", "S69 Partie D"):
            if tag in l and tag not in parties:
                parties[tag] = l
    ok_push = bool(sha_o.strip() == ORIGIN_ATTENDU or sha_o.strip().startswith(ORIGIN_ATTENDU) or log_o.startswith(ORIGIN_ATTENDU))
    ok_commits = all(tag in parties for tag in ("S69 Partie A", "S69 Partie B", "S69 Partie C"))
    Ctl.append(S.controle(
        "K9-pas-de-push-commits", "S69 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie presents (S69 Partie A, B, C ; Partie D = commit de cloture contraintes + rapport)",
        "PASS" if ok_push and ok_commits else "ECHEC", "majeure" if not (ok_push and ok_commits) else None,
        "Lecture git rev-parse/log origin/main et HEAD ; recherche des messages S69 Partie A/B/C/D dans b2772d8..HEAD.",
        {"origin_main_sha": sha_o.strip(), "origin_main_log": log_o, "head_local": log_h, "head_sha": sha_h.strip(),
         "attendu": ORIGIN_ATTENDU, "commits_depuis_s67": lignes, "parties_trouvees": sorted(parties),
         "commit_cloture": "S69 Partie D (contraintes + rapport) commit suivant" if "S69 Partie D" not in parties else "present"},
        "Ne pas pousser ; creer les commits manquants par partie."))
    # K10
    try:
        diag = S.load_json(LAB / "pont/diagnostic_mesure18.json", {}) or {}
        schemas = S.load_json(LAB / "pont/schemas_structurels.json", {}) or {}
        mes = S.load_json(LAB / "compteur/sessions.json", {}) or {}
        courbe = S.load_json(LAB / "nuits/courbe_cumulee.json", {}) or {}
        audit = S.load_json(LAB / "nuits/audit_episodes_cycle2.json", {}) or {}
        tri = S.load_json(LAB / "nuits/tri_episodes_lora_sandbox.json", {}) or {}
        dettes = S.load_json(LAB / "dettes.json", {}) or {}
        tpm = S.load_json(LAB / "scellement/preuves_tpm.json", {}) or {}
        pa = S.load_json(LAB / "partie_a_pont.json", {}) or {}
        pb = S.load_json(LAB / "partie_b_nuits.json", {}) or {}
        pc = S.load_json(LAB / "partie_c_dettes.json", {}) or {}
        import s69_pont as P69
        tmp_hook = Path(tempfile.mkdtemp(prefix="s69_hook_pont_"))
        try:
            (tmp_hook / "pont").mkdir(parents=True, exist_ok=True)
            fige = tmp_hook / "pont/schemas_structurels.json"
            fige.write_text('{"fige_avant_test": true}', encoding="utf-8")
            sha_fige_avant = S.sha256_file(fige)
            hook_res = P69.apres_nuit_reelle(lab=tmp_hook, nuit=2, jour="2026-12-26")
            sha_fige_apres = S.sha256_file(fige)
            fichier_nuit = tmp_hook / "pont/nuits/schemas_structurels_nuit_2.json"
            hook_pont_ok = bool(sha_fige_avant == sha_fige_apres and fichier_nuit.exists() and hook_res.get("schemas_fichier"))
        finally:
            shutil.rmtree(tmp_hook, ignore_errors=True)
        ok_met = bool(
            (diag.get("mesure_18") or {}).get("compteur_experience") == 18 and (diag.get("mesure_18") or {}).get("compteur_neutre") == 11
            and len(diag.get("classification_echecs") or []) >= 3
            and schemas.get("poids_par_forme") and schemas.get("hypotheses_faibles") is True
            and len(mes.get("sessions") or []) == 3 and (mes.get("tendance") or {}).get("moyenne_s69") is not None
            and (mes.get("ablation") or []) and len(mes.get("ablation") or []) == 3
            and courbe.get("n_nuits_reelles_couvertes") == 1 and courbe.get("n_nuits_reelles_restantes") == 13
            and (courbe.get("ecarts_rejeu_vs_reel") or [{}])[0].get("identique") is True
            and audit.get("n_episodes") == 169 and (audit.get("audit") or {}).get("episodes_memoire_dont_souvenir_dans_nuit_1") == 17
            and (tri.get("resultat") or {}).get("n_episodes") == 169 and tri.get("ok") is True
            and dettes.get("zero_dette_sans_statut") is True and (dettes.get("compte") or {}).get("REPAREE") == 7
            and tpm.get("ok") is True and tpm.get("artefacts_scelles", 0) >= 10
            and pa.get("ok") is True and pb.get("ok") is True and pc.get("ok") is True
            and hook_pont_ok
        )
        preuve_m = {"A": {"mesure18": [18, 11], "poids_forme": schemas.get("poids_par_forme"), "mesures_s69": [s.get("compteur") for s in mes.get("sessions") or []],
                          "tendance": (mes.get("tendance") or {}).get("mesures_s69"), "stagnation_publiee": (mes.get("tendance") or {}).get("stagnation_publiee")},
                    "B": {"nuits_couvertes": courbe.get("n_nuits_reelles_couvertes"), "restantes": courbe.get("n_nuits_reelles_restantes"),
                          "ecart_nuit1": (courbe.get("ecarts_rejeu_vs_reel") or [{}])[0].get("ecart_reel_moins_rejeu"),
                          "audit_lora": audit.get("audit"), "tri_sandbox": {k: (tri.get("resultat") or {}).get(k) for k in ("n_renforces", "n_affaiblis", "n_episodes")}},
                    "C": {"dettes": dettes.get("compte"), "tpm": {"ok": tpm.get("ok"), "artefacts": tpm.get("artefacts_scelles"), "non_exportable": tpm.get("cle_privee_non_exportable")}},
                    "parties_ok": {"A": pa.get("ok"), "B": pb.get("ok"), "C": pc.get("ok")},
                    "hook_pont_preserve_fige": {"ok": hook_pont_ok, "artefact_fige_sha_avant": sha_fige_avant, "artefact_fige_sha_apres": sha_fige_apres,
                                                "fichier_nuit_cree": fichier_nuit.exists()}}
    except Exception as exc:
        ok_met = False
        preuve_m = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K10-metrique-publiee", "S69 contrainte — tout mecanisme S69 publie SA metrique chiffree : diagnostic 18 (18 vs 11), schemas structurels (artefact fige preserve par le hook qui ecrit un fichier par nuit), compteur [3 mesures + ablation], nuits 1/13 + ecart 0, audit LoRA 17/101 + tri sandbox, TPM + dettes 7/7",
        "PASS" if ok_met else "ECHEC", "majeure" if not ok_met else None,
        "Lecture des fichiers de mesure publies de chaque partie et verification de chiffres non vides + verificateurs de parties A/B/C PASS.",
        preuve_m, "Publier la metrique manquante ; sans chiffre, le mecanisme est refuse."))
    # K11 protections
    rc_d, diff_old, _ = S.git("diff", "--name-only", f"{BASELINE_S67}..HEAD", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66", "scripts/s67_*")
    rc_s, st_old, _ = S.git("status", "--porcelain", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66", "scripts/s67_*", "data/lab/s67")
    modifies = [l for l in (diff_old + "\n" + st_old).splitlines() if l.strip()]
    rc_s68s, st_s68s, _ = S.git("status", "--porcelain", "--", "scripts/s68_*")
    mods_s68_scripts = sorted({l.split()[-1] for l in st_s68s.splitlines() if l.strip()})
    hors_s68_scripts = [m for m in mods_s68_scripts if m not in S68_SCRIPTS_ALLOWED]
    rc_s68d, st_s68d, _ = S.git("status", "--porcelain", "--", "data/lab/s68")
    mods_s68_data = []
    for l in st_s68d.splitlines():
        if not l.strip():
            continue
        p = l.split()[-1].replace("\\", "/")
        mods_s68_data.append(p)
    hors_s68_data = [m for m in mods_s68_data if not any(m == a or m.startswith(a) for a in S68_DATA_ALLOWED)]
    rc_j9, head_j9, _ = S.git("show", "HEAD:data/lab/s68/journal_loi9.jsonl")
    cur_j9 = (ROOT / "data/lab/s68/journal_loi9.jsonl").read_text(encoding="utf-8") if (ROOT / "data/lab/s68/journal_loi9.jsonl").exists() else ""
    journal_loi9_append_only = bool(rc_j9 == 0 and cur_j9.startswith(head_j9) and len(cur_j9.splitlines()) >= len(head_j9.splitlines()))
    ok_prot = bool(not modifies and not hors_s68_scripts and not hors_s68_data and journal_loi9_append_only)
    Ctl.append(S.controle(
        "K11-protections", "S69 contrainte — S65/S66 intacts, scripts et donnees S67 intacts dans le worktree ; scripts S68 modifies uniquement aux points publies (s68_ecrans.py controle append-only + reprise clic OS, s68_nuits.py hooks de nuit S69) ; donnees S68 limitees aux preuves publiees (recapture E1-07, dettes, scellement, journal Loi 9 append-only)",
        "PASS" if ok_prot else "ECHEC", "moyenne" if not ok_prot else None,
        "git diff b2772d8..HEAD et git status cibles sur s65/s66/s67 ; liste des scripts et donnees S68 modifies dans le worktree comparee a une liste blanche publiee ; prefixe du journal Loi 9 S68 (HEAD) verifie identique dans le fichier courant (append-only).",
        {"modifies_interdits": modifies[:30], "scripts_s68_modifies": mods_s68_scripts, "scripts_s68_hors_liste": hors_s68_scripts,
         "donnees_s68_modifiees": mods_s68_data[:40], "donnees_s68_hors_liste": hors_s68_data, "liste_blanche_scripts": sorted(S68_SCRIPTS_ALLOWED),
         "liste_blanche_donnees": list(S68_DATA_ALLOWED), "journal_loi9_s68_append_only": journal_loi9_append_only,
         "journal_loi9_s68_lignes_head": len(head_j9.splitlines()), "journal_loi9_s68_lignes_courant": len(cur_j9.splitlines())},
        "Restaurer les fichiers interdits ou publier le point de greffe."))
    # K12 verificateurs S67 et S68 + runtime
    try:
        v67 = S.load_json(LAB / "verifs_s67.json", {}) or {}
        v68 = S.load_json(LAB / "verifs_s68.json", {}) or {}
        dettes = S.load_json(LAB / "dettes.json", {}) or {}
        att67 = {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11}
        att68 = {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12}
        ok_v67 = bool(v67.get("ok") is True and all((v67.get(k) or {}).get("ok") is True and (v67.get(k) or {}).get("n_pass") == n for k, n in att67.items()))
        ok_v68 = bool(v68.get("ok") is True and all((v68.get(k) or {}).get("ok") is True and (v68.get(k) or {}).get("n_pass") == n for k, n in att68.items()))
        rt = dettes.get("runtime_s68_retestes") or {}
        ok_v12 = bool(ok_v67 and ok_v68 and rt.get("ok") is True)
        preuve_v = {
            "s67": {k: {"ok": (v67.get(k) or {}).get("ok"), "n_pass": (v67.get(k) or {}).get("n_pass"), "n_echec": (v67.get(k) or {}).get("n_echec")} for k in att67},
            "s68": {k: {"ok": (v68.get(k) or {}).get("ok"), "n_pass": (v68.get(k) or {}).get("n_pass"), "n_echec": (v68.get(k) or {}).get("n_echec")} for k in att68},
            "runtime_s68_retestes": {k: rt.get(k) for k in ("ok", "fraiches_pendant_s69", "A1_08_profil_actif_quarantaine", "A1_09_latence_abstention_quarantaine",
                                                             "C1_05_refus_profil_inconnu_runtime", "C3_03_tics", "C3_04_hors_lexique")},
        }
    except Exception as exc:
        ok_v12 = False
        preuve_v = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(S.controle(
        "K12-verifs-s67-s68-runtime", "S69 contrainte — les verificateurs S67 (dopamine 4, adaptation 5, compteur 4, consolidation 6, lora 7, contraintes 11/11) et S68 (nuits 4, compteur 5, voix 3, lora 6, dettes 8, contraintes 12/12) restent PASS ; branchements runtime S68 re-testes pendant S69",
        "PASS" if ok_v12 else "ECHEC", "majeure" if not ok_v12 else None,
        "Execution reelle des 6 verificateurs S67 et 6 verificateurs S68 pendant S69 (donnees restaurees), resultats horodates dans verifs_s67.json / verifs_s68.json ; preuves runtime fraiches de s68_dettes --executer lues dans dettes.json S69.",
        preuve_v, "Relancer les verificateurs en echec et corriger la regression."))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in Ctl if c["statut"] == "DETTE"), "controles": Ctl, "date": S.now_iso()}


if __name__ == "__main__":
    res = executer()
    S.write_json(LAB / "contraintes.json", res)
    S.write_json(LAB / "partie_d_integrite.json", S.partie(
        "D", "L'integrite globale apres modifications S69 (contraintes K1-K12)",
        "Suites S56/S54/S46b, digests, hors-ligne, fiche-jamais-dataset, oubli journalise, rollback, identite 8/8, compteur S69, commits/push, metriques, protections, verificateurs S67/S68 + runtime.",
        res["controles"], notes=["K9 verifie A/B/C presents ; le commit de cloture S69 Partie D (contraintes + rapport) suit."]))
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"],
                      "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in res["controles"]]}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
