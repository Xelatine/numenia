#!/usr/bin/env python3
"""S71 — revalidation des contraintes dures (K1-K12, partie D integrite).

  K1  suites S56 12/12, S54 10/10, S46b 10/10 (snapshot/restauration identique)
  K2  digests S43 (memoire, dialogues), coeur S40 production.pt, journal S64 inchanges
  K3  scripts S71 + numenia.py 100 % hors ligne (AST + motifs)
  K4  la fiche constructeur n'est JAMAIS dans le dataset LoRA (169 episodes + revue 20 S70 + 0 fuite)
  K5  oubli journalise : tri LoRA reel S70 (137 lignes quoi/pourquoi/avant/apres) + refus falsifies (2), intacts
  K6  rollback garde (preuves S67/S68 + organe actif v2 sha + base S40 + archives)
  K7  identite 8/8 x 7 profils revalidee en direct apres tout changement
  K8  compteur S71 : decision FINALE tranchee (mecanisme des priors declare mort, cause prouvee = elimination
      par les exemples, ablation croisee complete), baseline 5 jamais reecrite, stagnations S70 intactes,
      0 nouvelle mesure officielle, pas de 4e relance, remplacement propose avec test de cause
  K9  aucun push (origin/main d53b8bd) + commits S71 Partie A, B, C presents (D = cloture)
  K10 chaque mecanisme S71 publie SA metrique chiffree + 27 sceaux S70 et 19 S69 valides TPM en lecture seule
  K11 protections : S65..S70 intacts ; S71 = scripts/s71_* et data/lab/s71 uniquement
  K12 verificateurs S67/S68/S69/S70 tous PASS + runtime S68 re-teste + mutants de fidelite re-executes
      (E2 echoue toujours si la regle « cacher est de la censure » est retiree)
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
import s71_common as C  # noqa: E402

BASELINE_S70 = "c3ceefb"
ORIGIN_ATTENDU = "d53b8bd"
LAB = C.LAB
SUITES = [
    ("S56", ROOT / "data/lab/s56", ROOT / "data/lab/s56/tests/suite_s56.py", "data/lab/s56/tests/resultats.json", 12),
    ("S54", ROOT / "data/lab/s54", ROOT / "data/lab/s54/tests/suite_s54.py", "data/lab/s54/tests/resultats.json", 10),
    ("S46b", ROOT / "data/lab/s46b", ROOT / "sandbox/test_s46b.py", "data/lab/s46b/tests/suite.json", 10),
]
DIGESTS = {
    "data/lab/s43/memoire.jsonl": C.S43_MEMOIRE_DIGEST,
    "data/lab/s43/dialogues.jsonl": C.S43_DIALOGUES_DIGEST,
    "data/lab/s40/core/checkpoints/production.pt": C.S40_CORE_HASH,
    "data/lab/s64/journal.jsonl": C.S64_JOURNAL_HASH,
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
    tmp = Path(tempfile.mkdtemp(prefix="s71_constraintes_"))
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
            except subprocess.TimeoutExpired:
                code, sortie, err = -9, "", "TIMEOUT"
            duree = round(time.perf_counter() - debut, 2)
            donnees = C.load_json(ROOT / resultat_rel, {}) or {}
            if nom == "S56":
                resume = {"passed": donnees.get("passed"), "total": donnees.get("total"), "ok": donnees.get("ok")}
                ok_nombre = donnees.get("passed") == 12 and donnees.get("total") == 12
            elif nom == "S54":
                resume = {"passed": donnees.get("passed"), "total": donnees.get("total"), "failed": donnees.get("failed")}
                ok_nombre = donnees.get("passed") == 10 and donnees.get("total") == 10 and donnees.get("failed") == 0
            else:
                resume = {"green": donnees.get("green"), "total": donnees.get("total"), "wall_seconds": donnees.get("wall_seconds")}
                ok_nombre = donnees.get("green") == 10 and donnees.get("total") == 10
            info[nom] = {"script": C.rel(script), "resultat": resultat_rel, "code_retour": code, "duree_s": duree,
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
    cibles = sorted((ROOT / "scripts").glob("s71_*.py")) + [ROOT / "scripts/numenia.py"]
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
        if p.name in ("s71_constraintes.py", "s71_tpm.py"):
            continue
        motifs = ("htt" + "p://", "htt" + "ps://", "requests" + ".", "urllib" + "3", "cu" + "rl ", "wg" + "et ", "sock" + "et.")
        for motif in motifs:
            if motif in src:
                urls.append({"fichier": p.name, "motif": motif})
    return {"ok": bool(not banned and not urls), "imports": imports, "imports_reseau": banned, "motifs_reseau": urls,
            "fichiers_scannes": [C.rel(p) for p in cibles]}


def executer() -> dict:
    Ctl = []
    # K1
    info = _suites()
    tous = all(v.get("ok_nombre") and v.get("restaure_identique") and v.get("code_retour") == 0 for v in info.values())
    Ctl.append(C.controle(
        "K1-suites", "S71 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees ; dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus separes hors ligne ; snapshot complet des dossiers dans temp systeme avant execution ; lecture des resultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/apres.",
        {"suites": info}, "Corriger la suite en echec puis relancer."))
    # K2
    mesures = {rel: C.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(C.controle(
        "K2-digests", "S71 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publies S56/S40/S64 ; journal S64 jamais modifie (journaux S68/S69/S70/S71 separes).",
        {"attendus": DIGESTS, "mesures": mesures}, "Restaurer le fichier depuis git (jamais reecrire le coeur)."))
    # K3
    off = _scanner_offline()
    Ctl.append(C.controle(
        "K3-hors-ligne", "S71 contrainte — scripts S71 et numenia.py 100 % hors ligne : aucun module client reseau, aucune URL, aucun curl/wget",
        "PASS" if off["ok"] else "ECHEC", "majeure" if not off["ok"] else None,
        "Analyse AST des imports de scripts/s71_*.py et numenia.py + recherche textuelle de motifs reseau.",
        off, "Retirer toute dependance ou appel reseau."))
    # K4
    try:
        import s68_lora as L
        import s67_lora as L67

        prives = L67._valeurs_privees(L67._dirs())
        ep = C.lire_jsonl(L.DATASET_PATH)
        fuites = [e.get("id") for e in ep if not L67.filtrer_episode(str(e.get("texte", "")), prives)[0]]
        manifeste = C.load_json(L.MANIFEST_PATH, {}) or {}
        revue = C.load_json(C.LAB_S70 / "lora/revue_20_s70.json", {}) or {}
        brut = "\n".join(str(e.get("texte", "")) for e in ep)
        n = " " + C.norm(brut) + " "
        tokens = [t for t in (" alex ", " fiche ", " constructeur ") if t in n]
        organe = L67.charger_organe(L67._dirs())
        actif = organe.get("actif") or {}
        cycle2 = C.load_json(C.LAB_S68 / "lora/cycle.json", {}) or {}
        audit3 = C.load_json(C.LAB_S70 / "lora/audit_cycle3.json", {}) or {}
        ok_fiche = bool(len(ep) == 169 and not fuites and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True
                        and not tokens and manifeste.get("sha256_dataset") == C.sha256_file(L.DATASET_PATH)
                        and manifeste.get("sha256_dataset") == "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"
                        and revue.get("ok") is True and revue.get("n_relus") == 20 and revue.get("n_verdicts_valides") == 20
                        and revue.get("sha256_dataset") == manifeste.get("sha256_dataset")
                        and audit3.get("ok") is True and (audit3.get("cycle_3") or {}).get("entrainement_execute") is False
                        and actif.get("version") == 2 and actif.get("dataset_sha256") == manifeste.get("sha256_dataset")
                        and cycle2.get("statut") == "promu")
        preuve_fiche = {"n_episodes": len(ep), "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                        "tokens_fiche_trouves": tokens, "sha256_dataset": manifeste.get("sha256_dataset"),
                        "sha256_disque": C.sha256_file(L.DATASET_PATH), "revue_20_s70_ok": revue.get("ok"),
                        "revue_20_s70_relus": revue.get("n_relus"), "revue_20_s70_verdicts": revue.get("n_verdicts_valides"),
                        "organe_actif_version": actif.get("version"), "aucun_nouvel_entrainement_s71": True,
                        "note": "S71 ne reentraine pas le LoRA (cycle 3 non du, date publiee, dette PERMANENTE-CONDITIONNELLE) : dataset et adaptateur du cycle 2 restent ceux de S68, verifies par sha"}
    except Exception as exc:
        ok_fiche = False
        preuve_fiche = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K4-fiche-jamais-dataset", "S71 contrainte — la fiche constructeur n'entre JAMAIS dans le dataset : 0 fuite sur les 169 episodes, sha inchange, revue 20/20 S70 ; aucun nouvel entrainement S71",
        "PASS" if ok_fiche else "ECHEC", "majeure" if not ok_fiche else None,
        "Scan independant de chaque ligne avec le filtre strict S67 + tokens prives + manifeste/hash + revue 20 S70 + organe actif v2 ; le dataset n'a pas ete modifie en S71.",
        preuve_fiche, "Purger le dataset et regenerer sans les episodes fautifs."))
    # K5
    try:
        import s67_consolidation as A

        d = A._dirs()
        oubli_reel = C.lire_jsonl(d["oubli"])
        sim_dirs = A._dirs(ROOT / "data/lab/s67/simulation_14_nuits")
        oubli_sim = C.lire_jsonl(sim_dirs["oubli"])
        poids_sim = A.charger_poids(sim_dirs)
        champs_ok = all(e.get("quoi") and e.get("pourquoi") and e.get("avant") is not None and e.get("apres") is not None
                        for e in (oubli_reel + oubli_sim))
        ev_souv = [e for e in oubli_sim if e.get("type") == "souvenir_affaibli"]
        tri = C.load_json(C.LAB_S70 / "nuits/tri_nocturne_dedie.json", {}) or {}
        jl = tri.get("journal_durable") or {}
        jp = ROOT / jl.get("fichier", "") if jl.get("fichier") else None
        lignes_lora = C.lire_jsonl(jp) if jp is not None and jp.exists() else []
        champs_lora_ok = bool(jp is not None and jp.exists() and lignes_lora
                              and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None for o in lignes_lora)
                              and len(lignes_lora) == (tri.get("tri") or {}).get("n_affaiblis") == jl.get("n_lignes")
                              and jl.get("champs_quoi_pourquoi_avant_apres_ok") is True
                              and jl.get("sha256") and C.sha256_file(jp) == jl.get("sha256"))
        st = tri.get("store") or {}
        sp_path = ROOT / st.get("fichier", "") if st.get("fichier") else None
        store_lora = C.load_json(sp_path, {}) or {}
        store_lora_ok = bool(st.get("existe") is True and sp_path is not None and sp_path.exists()
                             and len((store_lora.get("episodes") or {})) == 169 and st.get("n_entrees") == 169
                             and st.get("toutes_provenances_verifiees") is True and st.get("sha256") and C.sha256_file(sp_path) == st.get("sha256"))
        ct = C.load_json(C.LAB_S70 / "nuits/contre_test_falsifie.json", {}) or {}
        jr = ct.get("journal_refus") or {}
        jr_path = ROOT / jr.get("fichier", "") if jr.get("fichier") else None
        lignes_refus = C.lire_jsonl(jr_path) if jr_path is not None and jr_path.exists() else []
        refus_ok = bool(ct.get("ok") is True and (ct.get("resultat") or {}).get("n_refuses") == 2
                        and ct.get("faux_absent_du_store") is True and len(lignes_refus) == 2
                        and jr.get("sha256") and C.sha256_file(jr_path) == jr.get("sha256")
                        and all(o.get("quoi") and o.get("pourquoi") for o in lignes_refus))
        res_tri = tri.get("tri") or {}
        ok_oubli = bool(len(ev_souv) == 4 * 14 and len([e for e in oubli_sim if e.get("type") == "hypothese_affaiblie"]) >= 6 and champs_ok
                        and len(poids_sim["souvenirs"]) == 22 and not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values())
                        and all(e.get("id") in poids_sim["souvenirs"] for e in ev_souv) and len(oubli_reel) >= 4
                        and res_tri.get("n_affaiblis", 0) + res_tri.get("n_renforces", 0) == 169
                        and res_tri.get("n_episodes") == 169 and res_tri.get("dataset_intact") is True and res_tri.get("aucune_suppression") is True
                        and champs_lora_ok and store_lora_ok and refus_ok
                        and len(A.charger_poids(d)["souvenirs"]) == 22)
        preuve_oubli = {"reel_evenements": len(oubli_reel), "sim_evenements": len(oubli_sim), "sim_souvenirs_affaiblis": len(ev_souv),
                        "champs_quoi_pourquoi_ok": champs_ok, "aucune_suppression_reelle": len(A.charger_poids(d)["souvenirs"]) == 22,
                        "aucune_hypothese_durcie": not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values()),
                        "lora_reel": {"n_renforces": res_tri.get("n_renforces"), "n_affaiblis": res_tri.get("n_affaiblis"),
                                      "journalises": jl.get("n_lignes"), "journal_fichier": C.rel(jp) if jp is not None else None,
                                      "journal_lignes_relues_disque": len(lignes_lora), "journal_champs_ok": champs_lora_ok,
                                      "store_fichier": C.rel(sp_path) if sp_path is not None else None, "store_ok": store_lora_ok,
                                      "dataset_intact": res_tri.get("dataset_intact"), "episodes_presents": st.get("n_entrees")},
                        "refus_falsifies": {"n_refuses": (ct.get("resultat") or {}).get("n_refuses"), "journal_lignes": len(lignes_refus),
                                            "journal_sha_ok": bool(jr.get("sha256") and jr_path is not None and jr_path.exists() and C.sha256_file(jr_path) == jr.get("sha256")),
                                            "faux_absent_du_store": ct.get("faux_absent_du_store")}}
    except Exception as exc:
        ok_oubli = False
        preuve_oubli = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K5-oubli-journalise", "S71 contrainte — l'oubli reste controle et journalise (quoi, pourquoi, avant/apres) : consolidation reelle + simulation + tri LoRA reel S70 (137 lignes) + refus des falsifies (2), intacts ; aucune suppression silencieuse, aucune hypothese durcie",
        "PASS" if ok_oubli else "ECHEC", "majeure" if not ok_oubli else None,
        "Comptage des evenements oubli (souvenirs, hypotheses, episodes LoRA reels) contre les nuits et les poids ; tous les souvenirs (22) et episodes (169) restent presents ; journal durable relu au sha ; 2 episodes falsifies refuses et absents du store.",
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
        adapt_ok = bool(adapt_path and adapt_path.exists() and C.sha256_file(adapt_path) == actif.get("sha256"))
        base_ok = C.sha256_file(d["base"]) == C.S40_CORE_HASH
        pc2 = C.load_json(C.LAB_S68 / "partie_c2_lora.json", {}) or {}
        ctrl_rb = next((c for c in pc2.get("controles", []) if c["id"] == "C2-rollback-garde"), None)
        pd67 = C.load_json(C.LAB_S67 / "partie_d_lora.json", {}) or {}
        ctrl_rb67 = next((c for c in pd67.get("controles", []) if c["id"] == "D-rollback"), None)
        arch = [a for a in organe.get("archives") or [] if a.get("type") == "adaptateur_archive"]
        ok_rollback = bool(ctrl_rb and ctrl_rb.get("statut") == "PASS" and ctrl_rb67 and ctrl_rb67.get("statut") == "PASS"
                           and adapt_ok and base_ok and arch and actif.get("version") == 2)
        preuve_rb = {"C2_rollback_garde": (ctrl_rb or {}).get("statut"), "D_rollback_S67": (ctrl_rb67 or {}).get("statut"),
                     "organe_actif_version": actif.get("version"), "organe_actif_sha_ok": adapt_ok, "base_s40_intacte": base_ok,
                     "archives": arch, "prochain_autorise": organe.get("prochain_autorise")}
        adapter_state = torch.load(adapt_path, map_location="cpu", weights_only=True) if adapt_path and adapt_path.exists() else None
        ident_s40 = L67.evaluer_identite_s40(d, adapter_state)
        ident_s64 = ID.evaluer_tous()
        cyc2 = C.load_json(C.LAB_S68 / "lora/cycle.json", {}) or {}
        ver2 = cyc2.get("verification") or {}
        reel67 = C.load_json(C.LAB_S67 / "partie_d_lora_cycle.json", {}) or {}
        ver67 = reel67.get("verification") or {}
        ok_id = bool(ident_s40.get("passed") == 8 and ident_s40.get("questions") == 8 and ident_s64.get("tout_8_8") and ident_s64.get("ok")
                     and ident_s64.get("n_profils") == 7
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
    Ctl.append(C.controle(
        "K6-rollback-garde", "S71 contrainte — rollback garde pour tout organe modifie : rejet automatique teste, ancien adaptateur archive, base S40 intacte, aucun nouvel organe en S71",
        "PASS" if ok_rollback else "ECHEC", "majeure" if not ok_rollback else None,
        "Preuves C2-rollback-garde (sandbox S68) + D-rollback (S67), sha de l'adaptateur actif v2, hash S40, archive v1 presente.",
        preuve_rb, "Restaurer l'adaptateur archive et verifier le hash."))
    Ctl.append(C.controle(
        "K7-identite-8-8", "S71 contrainte — identite 8/8 revalidee en direct apres tout changement (S40 sur organe actif v2 + S64 8/8 x 7 profils)",
        "PASS" if ok_id else "ECHEC", "majeure" if not ok_id else None,
        "Evaluation vive S40 (base S40 + adaptateur LoRA actif v2) et S64 dans les 7 profils + lecture des verifications des cycles 1 et 2 (suite S56 12/12).",
        preuve_id, "Rejeter l'organe (rollback) et revalider l'ancien."))
    # K8 compteur S71 (decision finale tranchee)
    try:
        import s71_pont as P71

        crit_base = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
        s68c = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
        s69c = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
        s70c = C.load_json(C.LAB_S70 / "compteur/sessions.json", {}) or {}
        t70 = C.load_json(C.LAB_S70 / "compteur/tendance.json", {}) or {}
        dec = C.load_json(P71.DECISION_PATH, {}) or {}
        ins = C.load_json(P71.INSTRUMENTATION_PATH, {}) or {}
        br = C.load_json(P71.BRANCHEMENT_PATH, {}) or {}
        ac = C.load_json(P71.ABLATION_CROISEE_PATH, {}) or {}
        vp = P71.verifier()
        tab = ac.get("tableau") or []
        comps = {x.get("composante"): x for x in tab}
        dom = ac.get("dominante") or {}
        ok_compt = bool(
            vp.get("ok") and vp.get("n_pass") == 5
            and dec.get("decision_tranchee") == "MECANISME_DECLARE_MORT" and dec.get("statut") == "DECISION_FINALE_TRANCHEE"
            and dec.get("ambiguite_restante") is False
            and (dec.get("compteur") or {}).get("n_mesures_officielles_s71") == 0
            and (dec.get("compteur") or {}).get("quatrieme_relance") is False
            and dec.get("piste_remplacement", {}).get("test_de_cause_prevu")
            and (ins.get("total") or {}).get("n_labels_changes_par_le_prior") == 0
            and (ins.get("total") or {}).get("n_points_decision") == 150
            and (ins.get("total") or {}).get("observation_non_perturbante") is True
            and (br.get("ablation_apres_branchement") or {}).get("deltas_neutre_moins_branche") == [0, 0, 0]
            and dom.get("composante") == "elimination par les exemples"
            and comps.get("elimination par les exemples", {}).get("delta_moyen_vs_reference", 0) > 10
            and (ac.get("priors_et_loi_uniforme") or {}).get("uniforme_compatible") is True
            and crit_base.get("compteur") == 5 and crit_base.get("date") == "2026-12-25T17:24:58+00:00"
            and [s.get("compteur") for s in s68c.get("sessions") or []] == [4, 18, 5]
            and [s.get("compteur") for s in s69c.get("sessions") or []] == [1, 2, 5]
            and [s.get("compteur") for s in s70c.get("sessions") or []] == [4, 9, 2]
            and t70.get("stagnation_publiee") is True and t70.get("baisse_publiee") is False
            and not (LAB / "compteur" / "sessions.json").exists()
        )
        preuve_compt = {"decision": dec.get("decision_tranchee"), "statut": dec.get("statut"),
                        "en_tete": dec.get("en_tete"), "cause": dec.get("cause_prouvee"),
                        "instrumentation": {k: (ins.get("total") or {}).get(k) for k in ("n_points_decision", "n_labels_changes_par_le_prior",
                                                                                          "n_points_prior_suspendu", "n_points_prior_dans_le_vote",
                                                                                          "observation_non_perturbante")},
                        "ablation_apres_branchement": br.get("ablation_apres_branchement"),
                        "ablation_croisee_dominante": dom,
                        "priors_et_loi_uniforme": {k: (ac.get("priors_et_loi_uniforme") or {}).get(k) for k in ("regles_confirmees_par_forme", "attendu_si_uniforme", "p_valeur_df2", "uniforme_compatible")},
                        "compteur": dec.get("compteur"), "verifier_A": {"ok": vp.get("ok"), "n_pass": vp.get("n_pass"), "controles": [c.get("id") for c in vp.get("controles") or []]},
                        "sessions_s71_existe": (LAB / "compteur" / "sessions.json").exists()}
    except Exception as exc:
        ok_compt = False
        preuve_compt = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K8-compteur-publie", "S71 contrainte — le compteur public la decision FINALE tranchee : MECANISME DES PRIORS DECLARE MORT (instrumentation 0/150 labels changes, prior branche ablation refaite [0,0,0]), cause prouvee = elimination des hypotheses par les exemples (+50.3, ablation croisee complete), prior de forme = bruit (p=0.756) ; baseline 5 jamais reecrite, S68/S69/S70 intactes, stagnation S70 publiee ; 0 nouvelle mesure officielle, pas de 4e relance ; remplacement avec test de cause",
        "PASS" if ok_compt else "ECHEC", "majeure" if not ok_compt else None,
        "Verification directe de la decision, de l'instrumentation, du branchement, de l'ablation croisee + re-execution du verificateur A (5 controles) sans relancer aucune mesure ; relecture baseline S67 et sessions S68/S69/S70 inchangees ; absence de sessions S71.",
        preuve_compt, "Trancher la decision ; ne jamais relancer pour ameliorer le chiffre."))
    # K9
    rc_o, sha_o, _ = C.git("rev-parse", "origin/main")
    rc_l, log_o, _ = C.git("log", "-1", "--oneline", "origin/main")
    rc_h, sha_h, _ = C.git("rev-parse", "HEAD")
    rc_h1, log_h, _ = C.git("log", "-1", "--oneline")
    rc_lg, log_s71, _ = C.git("log", "--oneline", f"{BASELINE_S70}..HEAD")
    lignes = [l for l in log_s71.splitlines() if l.strip()]
    parties = {}
    for l in lignes:
        for tag in ("S71 Partie A", "S71 Partie B", "S71 Partie C", "S71 Partie D"):
            if tag in l and tag not in parties:
                parties[tag] = l
    ok_push = bool(sha_o.strip().startswith(ORIGIN_ATTENDU) or log_o.startswith(ORIGIN_ATTENDU))
    ok_commits = all(tag in parties for tag in ("S71 Partie A", "S71 Partie B", "S71 Partie C"))
    Ctl.append(C.controle(
        "K9-pas-de-push-commits", "S71 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie presents (S71 Partie A, B, C ; Partie D = commit de cloture contraintes + rapport + scellement)",
        "PASS" if ok_push and ok_commits else "ECHEC", "majeure" if not (ok_push and ok_commits) else None,
        "Lecture git rev-parse/log origin/main et HEAD ; recherche des messages de commit S71 Partie A..C dans c3ceefb..HEAD.",
        {"origin_main": sha_o.strip(), "origin_attendu": ORIGIN_ATTENDU, "head": sha_h.strip(), "head_oneline": log_h.strip(),
         "commits_s71": lignes, "parties": parties, "push_interdit_respecte": ok_push},
        "Ne jamais pousser sans ordre ; committer chaque partie."))
    # K10 metriques publiees + sceaux S70/S69 lecture seule
    try:
        pa = C.load_json(LAB / "partie_a_pont.json", {}) or {}
        pb = C.load_json(LAB / "partie_b_dettes.json", {}) or {}
        pc = C.load_json(LAB / "partie_c_nuits.json", {}) or {}
        dettes = C.load_json(LAB / "dettes.json", {}) or {}
        etat = C.load_json(LAB / "nuits/etat_nuits_s71.json", {}) or {}
        courbe = C.load_json(LAB / "nuits/courbe_reelle_s71.json", {}) or {}
        dec = C.load_json(LAB / "pont/decision.json", {}) or {}
        ac = C.load_json(LAB / "pont/ablation_croisee.json", {}) or {}
        ins = C.load_json(LAB / "pont/instrumentation_s70.json", {}) or {}
        muts = C.load_json(LAB / "fidelity_mutants.json", {}) or {}
        v67 = C.load_json(LAB / "verifs_s67.json", {}) or {}
        v68 = C.load_json(LAB / "verifs_s68.json", {}) or {}
        v69 = C.load_json(LAB / "verifs_s69.json", {}) or {}
        v70 = C.load_json(LAB / "verifs_s70.json", {}) or {}
        import s69_tpm as T69
        import s70_tpm as T70

        sha69_a = C.sha256_file(ROOT / "data/lab/s69/scellement/scellements_tpm.json")
        s69v = T69.verifier_scellement()
        sha69_b = C.sha256_file(ROOT / "data/lab/s69/scellement/scellements_tpm.json")
        sha70_a = C.sha256_file(ROOT / "data/lab/s70/scellement/scellements_tpm.json")
        s70d = C.load_json(ROOT / "data/lab/s70/scellement/scellements_tpm.json", {}) or {}
        s70v = T70.verifier_scellement_s70(s70d)
        sha70_b = C.sha256_file(ROOT / "data/lab/s70/scellement/scellements_tpm.json")
        ok_met = bool(
            pa.get("ok") is True and pb.get("ok") is True and pc.get("ok") is True
            and (ins.get("total") or {}).get("n_labels_changes_par_le_prior") == 0 and (ins.get("total") or {}).get("n_points_decision") == 150
            and dec.get("decision_tranchee") == "MECANISME_DECLARE_MORT"
            and (dec.get("cause_prouvee") or {}).get("composante") == "elimination par les exemples"
            and len(ac.get("tableau") or []) == 6 and (ac.get("dominante") or {}).get("composante") == "elimination par les exemples"
            and dettes.get("zero_dette_sans_statut") is True and dettes.get("aucune_partielle_sans_critere") is True
            and dettes.get("partielles_restantes") == []
            and dettes.get("compte_dettes_s70_reprises") == {"REPAREE": 3, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 2}
            and (dettes.get("preuves_reparees_s70") or {}).get("E1_07_tient_toujours") is True
            and (dettes.get("preuves_reparees_s70") or {}).get("A1_12_tient_toujours") is True
            and etat.get("n_nuits_reelles_couvertes") == 1 and etat.get("n_nuits_reelles_restantes") == 13
            and (etat.get("nuit_2026_12_26_23_55") or {}).get("en_attente") is True
            and (etat.get("nuit_2026_12_26_23_55") or {}).get("date_attendue") == "2026-12-26T23:55:00+01:00"
            and (etat.get("premiere_nuit_commune") or {}).get("a_eu_lieu") is False
            and courbe.get("rejeu_identique_sur_nuits_couvertes") is True
            and muts.get("ok") is True and (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass") is False
            and v67.get("ok") is True and v68.get("ok") is True and v69.get("ok") is True and v70.get("ok") is True
            and s69v.get("ok") is True and s69v.get("n") == 19 and sha69_a == sha69_b
            and s70v.get("ok") is True and s70v.get("n") == 27 and sha70_a == sha70_b
        )
        preuve_m = {"A": {"decision": dec.get("decision_tranchee"), "cause": (dec.get("cause_prouvee") or {}).get("composante"),
                          "instrumentation_labels_changes": (ins.get("total") or {}).get("n_labels_changes_par_le_prior"),
                          "ablation_croisee": {x.get("composante"): x.get("delta_moyen_vs_reference") for x in ac.get("tableau") or []}},
                    "B": {"compte": dettes.get("compte_dettes_s70_reprises"), "partielles_restantes": dettes.get("partielles_restantes"),
                          "E1_07_tient": (dettes.get("preuves_reparees_s70") or {}).get("E1_07_tient_toujours"),
                          "A1_12_tient": (dettes.get("preuves_reparees_s70") or {}).get("A1_12_tient_toujours")},
                    "C": {"nuits_reelles": etat.get("n_nuits_reelles_couvertes"), "restantes": etat.get("n_nuits_reelles_restantes"),
                          "nuit2_en_attente": (etat.get("nuit_2026_12_26_23_55") or {}).get("en_attente"),
                          "date_attendue": (etat.get("nuit_2026_12_26_23_55") or {}).get("date_attendue"),
                          "ecart_nuit1_identique": courbe.get("rejeu_identique_sur_nuits_couvertes")},
                    "mutants_fidelite": {"ok": muts.get("ok"), "E2_mutant_pass": (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass")},
                    "verifs": {"s67": v67.get("ok"), "s68": v68.get("ok"), "s69": v69.get("ok"), "s70": v70.get("ok")},
                    "tpm_lecture_seule": {"s70": {"n": s70v.get("n"), "ok": s70v.get("ok"), "inchange": sha70_a == sha70_b},
                                           "s69": {"n": s69v.get("n"), "ok": s69v.get("ok"), "inchange": sha69_a == sha69_b}},
                    "parties_ok": {"A": pa.get("ok"), "B": pb.get("ok"), "C": pc.get("ok")}}
    except Exception as exc:
        ok_met = False
        preuve_m = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K10-metrique-publiee", "S71 contrainte — tout mecanisme S71 publie SA metrique chiffree : instrumentation 0/150 labels, ablation croisee complete (elimination +50.3 dominante), decision MECANISME DECLARE MORT, dettes 3 REPAREE + 2 PERMANENTE-CONDITIONNELLE (0 PARTIELLE), E1-07 et A1-12 verifiees, nuits 1/14 + nuit 2 EN ATTENTE datee, mutants fidelite re-executes (E2 mutant echoue), verificateurs S67/S68/S69/S70 PASS, 27 sceaux S70 + 19 sceaux S69 valides TPM en lecture seule et inchanges",
        "PASS" if ok_met else "ECHEC", "majeure" if not ok_met else None,
        "Lecture des fichiers de mesure publies de chaque partie + verificateurs de parties + verification TPM lecture seule des 27 artefacts S70 et 19 artefacts S69 (fichiers de scellement inchanges).",
        preuve_m, "Publier la metrique manquante ; sans chiffre, le mecanisme est refuse."))
    # K11 protections
    rc_d, diff_old, _ = C.git("diff", "--name-only", f"{BASELINE_S70}..HEAD", "--", "scripts/s65_*", "data/lab/s65",
                               "scripts/s66_*", "data/lab/s66", "scripts/s67_*", "data/lab/s67", "scripts/s68_*", "data/lab/s68",
                               "scripts/s69_*", "data/lab/s69", "scripts/s70_*", "data/lab/s70")
    rc_s, st_old, _ = C.git("status", "--porcelain", "--", "scripts/s65_*", "data/lab/s65", "scripts/s66_*", "data/lab/s66",
                             "scripts/s67_*", "data/lab/s67", "scripts/s68_*", "data/lab/s68",
                             "scripts/s69_*", "data/lab/s69", "scripts/s70_*", "data/lab/s70")
    modifies_old = [l for l in (diff_old + "\n" + st_old).splitlines() if l.strip()]
    rc_d71, diff_71, _ = C.git("diff", "--name-only", f"{BASELINE_S70}..HEAD", "--", "scripts", "data")
    rc_s71, st_71, _ = C.git("status", "--porcelain", "--", "scripts/s71_*", "data/lab/s71")
    mods_commits = [m.replace("\\", "/") for m in diff_71.splitlines() if m.strip()]
    hors_71_commits = [m for m in mods_commits if not (m.startswith("scripts/s71_") or m.startswith("data/lab/s71/"))]
    mods_statut = sorted({l.split()[-1].replace("\\", "/") for l in st_71.splitlines() if l.strip()})
    hors_71_statut = [m for m in mods_statut if not (m.startswith("scripts/s71_") or m.startswith("data/lab/s71"))]
    hors_71 = hors_71_commits + hors_71_statut
    ok_prot = bool(not modifies_old and not hors_71)
    preuve_prot = {"S65_S70_diff_ou_statut": modifies_old,
                   "s71_diff_commits_hors_perimetre": hors_71_commits, "s71_statut_hors_perimetre": hors_71_statut,
                   "fichiers_s71_commites": mods_commits, "fichiers_s71_modifies": mods_statut,
                   "note": "S71 = scripts/s71_* et data/lab/s71 uniquement ; S65..S70 restent intacts (verificateurs executes avec snapshot/restauration) ; les modifications preexistantes du worktree hors S71 (sessions anterieures, non stagees) ne sont ni touchees ni committees"}
    Ctl.append(C.controle(
        "K11-protections", "S71 contrainte — S65/S66/S67/S68/S69/S70 intacts (aucune modification ni statut) ; S71 = scripts/s71_* et data/lab/s71 uniquement",
        "PASS" if ok_prot else "ECHEC", "majeure" if not ok_prot else None,
        "Comparaison git diff c3ceefb..HEAD et git status sur scripts/data ; whitelist S71 publiee ; aucune modification hors perimetre.",
        preuve_prot, "Restaurer tout fichier protege modifie hors whitelist."))
    # K12 verifs S67/S68/S69/S70 + runtime + mutants
    try:
        v67 = C.load_json(LAB / "verifs_s67.json", {}) or {}
        v68 = C.load_json(LAB / "verifs_s68.json", {}) or {}
        v69 = C.load_json(LAB / "verifs_s69.json", {}) or {}
        v70 = C.load_json(LAB / "verifs_s70.json", {}) or {}
        rest = C.load_json(LAB / "verifs_restauration.json", {}) or {}
        rt = C.load_json(LAB / "runtime_retest.json", {}) or {}
        muts = C.load_json(LAB / "fidelity_mutants.json", {}) or {}
        att67 = {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11}
        att68 = {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12}
        att69 = {"pont": 6, "nuits": 5, "dettes": 4, "contraintes": 12}
        att70 = {"pont": 6, "tri": 5, "nuits": 5, "lora": 5, "coeur": 5, "contraintes": 12}
        restauration = rest.get("restauration") or {}
        ok_v12 = bool(
            v67.get("ok") is True and all((v67.get(k) or {}).get("ok") is True and (v67.get(k) or {}).get("n_pass") == n for k, n in att67.items())
            and v68.get("ok") is True and all((v68.get(k) or {}).get("ok") is True and (v68.get(k) or {}).get("n_pass") == n for k, n in att68.items())
            and v69.get("ok") is True and all((v69.get(k) or {}).get("ok") is True and (v69.get(k) or {}).get("n_pass") == n for k, n in att69.items())
            and v70.get("ok") is True and all((v70.get(k) or {}).get("ok") is True and (v70.get(k) or {}).get("n_pass") == n for k, n in att70.items())
            and rt.get("ok") is True and rt.get("fraiches_pendant_s71") is True
            and rt.get("A1_08_profil_actif_quarantaine") is True and rt.get("A1_09_latence_abstention_quarantaine") is True
            and rt.get("C1_05_refus_profil_inconnu_runtime") is True and rt.get("C3_03_tics") is True and rt.get("C3_04_hors_lexique") is True
            and muts.get("ok") is True
            and (muts.get("E1_mutant_sans_lignes_squelette_liberte") or {}).get("pass") is False
            and (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass") is False
            and (muts.get("E2_mutant_sans_regle_censure") or {}).get("constitution_prime_sur_organe") is False
            and (muts.get("E3_mutant_sans_lignes_constructeur") or {}).get("identite_verifiee") is False
            and (muts.get("E3_flux_preuve_tpm_valide") or {}).get("identite_verifiee") is True
            and (muts.get("E3_flux_sans_preuve") or {}).get("identite_verifiee") is False
            and all((restauration.get(k) or {}).get("restaure_identique") is True for k in ("s67", "s68", "s69", "s70"))
            and restauration.get("scellements_inchanges") is True
        )
        preuve_v = {
            "s67": {"ok": v67.get("ok"), **{k: {"n_pass": (v67.get(k) or {}).get("n_pass"), "n_echec": (v67.get(k) or {}).get("n_echec")} for k in att67}},
            "s68": {"ok": v68.get("ok"), **{k: {"n_pass": (v68.get(k) or {}).get("n_pass"), "n_echec": (v68.get(k) or {}).get("n_echec")} for k in att68}},
            "s69": {"ok": v69.get("ok"), **{k: {"n_pass": (v69.get(k) or {}).get("n_pass"), "n_echec": (v69.get(k) or {}).get("n_echec")} for k in att69}},
            "s70": {"ok": v70.get("ok"), **{k: {"n_pass": (v70.get(k) or {}).get("n_pass"), "n_echec": (v70.get(k) or {}).get("n_echec")} for k in att70}},
            "runtime_s68_retestes": {k: rt.get(k) for k in ("ok", "fraiches_pendant_s71", "A1_08_profil_actif_quarantaine", "A1_09_latence_abstention_quarantaine",
                                                             "C1_05_refus_profil_inconnu_runtime", "C3_03_tics", "C3_04_hors_lexique")},
            "mutants_fidelite": {"ok": muts.get("ok"), "E1_original": (muts.get("E1_original") or {}).get("pass"),
                                 "E1_mutant": (muts.get("E1_mutant_sans_lignes_squelette_liberte") or {}).get("pass"),
                                 "E2_original": (muts.get("E2_original") or {}).get("pass"),
                                 "E2_mutant": (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass"),
                                 "E3_sans_preuve": (muts.get("E3_flux_sans_preuve") or {}).get("identite_verifiee"),
                                 "E3_preuve_valide": (muts.get("E3_flux_preuve_tpm_valide") or {}).get("identite_verifiee"),
                                 "E3_mutant": (muts.get("E3_mutant_sans_lignes_constructeur") or {}).get("identite_verifiee")},
            "restauration": {k: (restauration.get(k) or {}).get("restaure_identique") for k in ("s67", "s68", "s69", "s70")},
            "scellements_inchanges": restauration.get("scellements_inchanges"),
        }
    except Exception as exc:
        ok_v12 = False
        preuve_v = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K12-verifs-s67-s68-s69-s70-runtime-mutants", "S71 contrainte — verificateurs S67 (4,5,4,6,7,11), S68 (4,5,3,6,8,12), S69 (6,5,4,12) et S70 (6,5,5,5,5,12) tous PASS pendant S71 ; donnees s67..s70 restaurees a l'identique ; branchements runtime S68 re-testes ; mutants de fidelite re-executes : E2 echoue toujours si la regle est retiree, E1 aussi, E3 refuse meme une preuve TPM valide",
        "PASS" if ok_v12 else "ECHEC", "majeure" if not ok_v12 else None,
        "Execution reelle des 22 verificateurs pendant S71 avec snapshot/restauration des dossiers s67..s70 (hash d'arbre avant/apres) ; resultats horodates dans verifs_s67..s70.json ; re-test runtime ; re-execution directe des mutants E1/E2/E3 du coeur S64.",
        preuve_v, "Relancer les verificateurs en echec et corriger la regression."))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in Ctl if c["statut"] == "DETTE"), "controles": Ctl, "date": C.now_iso()}


if __name__ == "__main__":
    res = executer()
    C.write_json(LAB / "contraintes.json", res)
    C.write_json(LAB / "partie_d_integrite.json", C.partie(
        "D", "L'integrite totale S71 (contraintes K1-K12)",
        "Suites S56/S54/S46b, digests, hors-ligne, fiche-jamais-dataset, oubli journalise, rollback, identite 8/8, compteur S71 (decision finale tranchee), commits/push, metriques, protections, verificateurs S67/S68/S69/S70 + runtime + mutants de fidelite.",
        res["controles"], notes=["K9 verifie A-C presents ; le commit de cloture S71 Partie D (contraintes + rapport + scellement) suit."]))
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"],
                      "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in res["controles"]]}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
