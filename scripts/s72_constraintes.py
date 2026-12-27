#!/usr/bin/env python3
"""S72 — revalidation des contraintes dures (K1-K12, partie D integrite).

  K1  suites S56 12/12, S54 10/10, S46b 10/10 (snapshot/restauration identique)
  K2  digests S43 (memoire, dialogues), coeur S40 production.pt, journal S64 inchanges
  K3  scripts S72 + numenia.py 100 % hors ligne (AST + motifs)
  K4  la fiche constructeur n'est JAMAIS dans le dataset LoRA (169 episodes + revue 20 S70 + 0 fuite) ;
      aucun entrainement S72 (cycle LoRA 3 en attente datee)
  K5  oubli journalise : tri LoRA reel = 137 lignes scellees S70 (prefixe sha intact) + 152 lignes de la nuit 2
      reelle = 289 lignes (quoi/pourquoi/avant/apres), refus falsifies (2) intacts, aucune suppression
  K6  rollback garde (preuves S67/S68 + organe actif v2 sha + base S40 + archives)
  K7  identite 8/8 x 7 profils revalidee en direct apres tout changement
  K8  compteur S72 : R1 executee avec son test de cause pre-concu (protocole fige avant tout), R1 dans le
      circuit (11/150 labels) mais NON PRODUCTIVE -> R1 DECLAREE MORTE NON PRODUCTIVE, 3 mesures officielles
      inedites [9,11,1], ablation officielle [0,-9,2], diagnostic p=0.858414 -> baisse NON publiee,
      stagnation re-publiee, R2 nommee non testee ; baseline 5 jamais reecrite ; 0 4e relance
  K9  aucun push (origin/main d53b8bd) + commits S72 Partie A, B, C presents (D = cloture)
  K10 chaque mecanisme S72 publie SA metrique chiffree + sceaux S72, 21 S71, 19 S69 et 27 S70 (instantane
      scelle 5dfbe3f) valides TPM en lecture seule ; etat vivant S70 25/27 (2 fichiers en evolution nuit 2) ;
      provenance protocole dans ablation/diagnostic ; rejouabilite ablation publiee (tests 1-2 rejoues, test 3 declare limite)
  K11 protections : S65..S71 aucun script modifie ; data/lab/s65,s66,s71 intacts ; data/lab/s67..s70 :
      uniquement les 14 sorties runtime de la nuit 2 reelle (publiees Partie B) ; aucun sceau S69/S70/S71
      modifie ; S72 = scripts/s72_* et data/lab/s72 uniquement ; S64 : agenda.json + agenda.scellement.json
      (pensee de la nuit 2 reelle par S67) et memoire.jsonl (7 tours CLI) declares hors S72, non stages
  K12 verificateurs S67/S68/S69/S70/S71 tous PASS sur l'instantane scelle 5dfbe3f + runtime S68 re-teste
      + mutants de fidelite re-executes (E2 echoue toujours si la regle « cacher est de la censure » est retiree)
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
import s72_common as C  # noqa: E402

BASELINE_S71 = "5dfbe3f"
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
RUNTIME_NUIT2 = {
    "data/lab/s67/consolidation/cycles.jsonl", "data/lab/s67/consolidation/etat.json",
    "data/lab/s67/consolidation/hypotheses.json", "data/lab/s67/consolidation/memoire_poids.json",
    "data/lab/s67/consolidation/reves.jsonl", "data/lab/s67/journal_loi9.jsonl",
    "data/lab/s68/journal_loi9.jsonl", "data/lab/s68/nuits/rattrapages.jsonl",
    "data/lab/s69/pont/journal_nuits.jsonl", "data/lab/s69/pont/nuits/schemas_structurels_nuit_2.json",
    "data/lab/s70/nuits/tri_reel/episodes_lora_poids.json", "data/lab/s70/nuits/tri_reel/journal_oubli_lora.jsonl",
    "data/lab/s70/nuits/tri_reel/etat_tri_lora_reel.json", "data/lab/s70/nuits/tri_reel/journal_tri_lora.jsonl",
}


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
    tmp = Path(tempfile.mkdtemp(prefix="s72_constraintes_"))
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
    cibles = sorted((ROOT / "scripts").glob("s72_*.py")) + [ROOT / "scripts/numenia.py"]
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
        if p.name in ("s72_constraintes.py", "s72_tpm.py"):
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
        "K1-suites", "S72 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees ; dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus separes hors ligne ; snapshot complet des dossiers dans temp systeme avant execution ; lecture des resultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/apres.",
        {"suites": info}, "Corriger la suite en echec puis relancer."))
    # K2
    mesures = {rel: C.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(C.controle(
        "K2-digests", "S72 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publies S56/S40/S64 ; journal S64 jamais modifie (journaux S68/S69/S70/S71/S72 separes).",
        {"attendus": DIGESTS, "mesures": mesures}, "Restaurer le fichier depuis git (jamais reecrire le coeur)."))
    # K3
    off = _scanner_offline()
    Ctl.append(C.controle(
        "K3-hors-ligne", "S72 contrainte — scripts S72 et numenia.py 100 % hors ligne : aucun module client reseau, aucune URL, aucun curl/wget",
        "PASS" if off["ok"] else "ECHEC", "majeure" if not off["ok"] else None,
        "Analyse AST des imports de scripts/s72_*.py et numenia.py + recherche textuelle de motifs reseau.",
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
        audit3 = C.load_json(LAB / "lora/audit_cycle3_s72.json", {}) or {}
        sha_ds = C.sha256_file(L.DATASET_PATH)
        ok_fiche = bool(len(ep) == 169 and not fuites and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True
                        and not tokens and manifeste.get("sha256_dataset") == sha_ds
                        and sha_ds == "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"
                        and revue.get("ok") is True and revue.get("n_relus") == 20 and revue.get("n_verdicts_valides") == 20
                        and revue.get("sha256_dataset") == manifeste.get("sha256_dataset")
                        and audit3.get("ok") is True and audit3.get("statut") == "en_attente_date"
                        and audit3.get("entrainement_execute") is False and audit3.get("volume_actuel") == 169
                        and float(audit3.get("seuil_volume") or 0) == 242.0
                        and actif.get("version") == 2 and actif.get("dataset_sha256") == manifeste.get("sha256_dataset")
                        and cycle2.get("statut") == "promu")
        preuve_fiche = {"n_episodes": len(ep), "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                        "tokens_fiche_trouves": tokens, "sha256_dataset": manifeste.get("sha256_dataset"),
                        "sha256_disque": sha_ds, "revue_20_s70_ok": revue.get("ok"),
                        "revue_20_s70_relus": revue.get("n_relus"), "revue_20_s70_verdicts": revue.get("n_verdicts_valides"),
                        "organe_actif_version": actif.get("version"),
                        "audit_cycle3_s72": {"statut": audit3.get("statut"), "entrainement_execute": audit3.get("entrainement_execute"),
                                             "volume_actuel": audit3.get("volume_actuel"), "seuil_volume": audit3.get("seuil_volume"),
                                             "date_prevue": audit3.get("date_prevue")},
                        "note": "S72 ne reentraine pas le LoRA (cycle 3 non du, date publiee 2027-01-01T19:29:37+00:00, volume 169 < 242) : dataset et adaptateur du cycle 2 restent ceux de S68, verifies par sha"}
    except Exception as exc:
        ok_fiche = False
        preuve_fiche = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K4-fiche-jamais-dataset", "S72 contrainte — la fiche constructeur n'entre JAMAIS dans le dataset : 0 fuite sur les 169 episodes, sha inchange, revue 20/20 S70 ; aucun nouvel entrainement S72 (cycle LoRA 3 en attente datee)",
        "PASS" if ok_fiche else "ECHEC", "majeure" if not ok_fiche else None,
        "Scan independant de chaque ligne avec le filtre strict S67 + tokens prives + manifeste/hash + revue 20 S70 + organe actif v2 + audit cycle 3 S72 ; le dataset n'a pas ete modifie en S72.",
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
        raw = jp.read_bytes() if jp is not None and jp.exists() else b""
        lignes_lora = C.lire_jsonl(jp) if jp is not None and jp.exists() else []
        n_scelles = int(jl.get("n_lignes") or 0)
        lignes_brutes = raw.splitlines(keepends=True)
        prefixe_sha = hashlib.sha256(b"".join(lignes_brutes[:n_scelles])).hexdigest() if len(lignes_brutes) >= n_scelles and n_scelles else None
        prefixe_ok = bool(n_scelles == 137 and prefixe_sha == jl.get("sha256"))
        champs_lora_ok = bool(lignes_lora and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None for o in lignes_lora))
        lignes_nuit2 = [o for o in lignes_lora if int(o.get("nuit") or 0) == 2 and o.get("jour") == "2026-12-26"]
        lignes_s70 = [o for o in lignes_lora if int(o.get("nuit") or 0) != 2 or o.get("jour") != "2026-12-26"]
        hook = C.lire_jsonl(C.LAB_S70 / "nuits/tri_reel/journal_tri_lora.jsonl")
        pc = C.load_json(LAB / "nuits/premiere_nuit_commune.json", {}) or {}
        res_tri = tri.get("tri") or {}
        st = tri.get("store") or {}
        sp_path = ROOT / st.get("fichier", "") if st.get("fichier") else None
        store_lora = C.load_json(sp_path, {}) or {}
        eps = store_lora.get("episodes") or {}
        store_live_ok = bool(sp_path is not None and sp_path.exists() and len(eps) == 169 == st.get("n_entrees")
                             and st.get("toutes_provenances_verifiees") is True
                             and all(e.get("provenance_verifiee") is True for e in eps.values())
                             and all(int(e.get("nuits", 0)) >= 2 for e in eps.values()))
        ct = C.load_json(C.LAB_S70 / "nuits/contre_test_falsifie.json", {}) or {}
        jr = ct.get("journal_refus") or {}
        jr_path = ROOT / jr.get("fichier", "") if jr.get("fichier") else None
        lignes_refus = C.lire_jsonl(jr_path) if jr_path is not None and jr_path.exists() else []
        refus_ok = bool(ct.get("ok") is True and (ct.get("resultat") or {}).get("n_refuses") == 2
                        and ct.get("faux_absent_du_store") is True and len(lignes_refus) == 2
                        and jr.get("sha256") and C.sha256_file(jr_path) == jr.get("sha256")
                        and all(o.get("quoi") and o.get("pourquoi") for o in lignes_refus))
        n_attendu = n_scelles + 152
        ok_oubli = bool(len(ev_souv) == 4 * 14 and len([e for e in oubli_sim if e.get("type") == "hypothese_affaiblie"]) >= 6 and champs_ok
                        and len(poids_sim["souvenirs"]) == 22 and not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values())
                        and all(e.get("id") in poids_sim["souvenirs"] for e in ev_souv) and len(oubli_reel) >= 4
                        and res_tri.get("n_affaiblis", 0) + res_tri.get("n_renforces", 0) == 169
                        and res_tri.get("n_episodes") == 169 and res_tri.get("dataset_intact") is True and res_tri.get("aucune_suppression") is True
                        and len(lignes_lora) == n_attendu and n_attendu == 289 and champs_lora_ok and prefixe_ok
                        and len(lignes_nuit2) == 152 and len(lignes_s70) == n_scelles
                        and len(hook) == 1 and hook[0].get("n_affaiblis") == 152 and hook[0].get("n_refuses") == 0 and hook[0].get("dataset_intact") is True
                        and store_live_ok and refus_ok
                        and len(A.charger_poids(d)["souvenirs"]) == 22)
        preuve_oubli = {"reel_evenements": len(oubli_reel), "sim_evenements": len(oubli_sim), "sim_souvenirs_affaiblis": len(ev_souv),
                        "champs_quoi_pourquoi_ok": champs_ok, "aucune_suppression_reelle": len(A.charger_poids(d)["souvenirs"]) == 22,
                        "aucune_hypothese_durcie": not any(h.get("statut") == "confirmee" for h in A.charger_hypotheses(sim_dirs)["hypotheses"].values()),
                        "lora_reel": {"n_renforces_s70": res_tri.get("n_renforces"), "n_affaiblis_s70": res_tri.get("n_affaiblis"),
                                      "journal_initial_scelle_lignes": n_scelles, "prefixe_scelle_sha_ok": prefixe_ok,
                                      "prefixe_sha_mesure": prefixe_sha, "prefixe_sha_scelle": jl.get("sha256"),
                                      "journal_vivant_lignes": len(lignes_lora), "journal_vivant_lignes_nuit2": len(lignes_nuit2),
                                      "journal_fichier": C.rel(jp) if jp is not None else None, "journal_champs_ok": champs_lora_ok,
                                      "journal_nuit2_hook": {"n_affaiblis": hook[0].get("n_affaiblis") if hook else None,
                                                             "n_refuses": hook[0].get("n_refuses") if hook else None},
                                      "store_fichier": C.rel(sp_path) if sp_path is not None else None, "store_ok_vivant": store_live_ok,
                                      "tous_2_nuits": all(int(e.get("nuits", 0)) >= 2 for e in eps.values()),
                                      "dataset_intact": res_tri.get("dataset_intact"), "episodes_presents": len(eps),
                                      "premiere_nuit_commune_publiee": pc.get("a_eu_lieu") is True},
                        "refus_falsifies": {"n_refuses": (ct.get("resultat") or {}).get("n_refuses"), "journal_lignes": len(lignes_refus),
                                            "journal_sha_ok": bool(jr.get("sha256") and jr_path is not None and jr_path.exists() and C.sha256_file(jr_path) == jr.get("sha256")),
                                            "faux_absent_du_store": ct.get("faux_absent_du_store")}}
    except Exception as exc:
        ok_oubli = False
        preuve_oubli = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K5-oubli-journalise", "S72 contrainte — l'oubli reste controle et journalise (quoi, pourquoi, avant/apres) : consolidation reelle + simulation + tri LoRA reel = 137 lignes scellees S70 (prefixe sha intact) + 152 lignes de la nuit 2 reelle (hook) = 289 lignes, 169 episodes presents, refus des falsifies (2) intacts ; aucune suppression silencieuse, aucune hypothese durcie",
        "PASS" if ok_oubli else "ECHEC", "majeure" if not ok_oubli else None,
        "Comptage des evenements oubli (souvenirs, hypotheses, episodes LoRA reels) contre les nuits et les poids ; tous les souvenirs (22) et episodes (169) restent presents ; prefixe scelle du journal durable relu au sha + 152 lignes nuit 2 ; 2 episodes falsifies refuses et absents du store.",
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
        "K6-rollback-garde", "S72 contrainte — rollback garde pour tout organe modifie : rejet automatique teste, ancien adaptateur archive, base S40 intacte, aucun nouvel organe en S72",
        "PASS" if ok_rollback else "ECHEC", "majeure" if not ok_rollback else None,
        "Preuves C2-rollback-garde (sandbox S68) + D-rollback (S67), sha de l'adaptateur actif v2, hash S40, archive v1 presente.",
        preuve_rb, "Restaurer l'adaptateur archive et verifier le hash."))
    Ctl.append(C.controle(
        "K7-identite-8-8", "S72 contrainte — identite 8/8 revalidee en direct apres tout changement (S40 sur organe actif v2 + S64 8/8 x 7 profils)",
        "PASS" if ok_id else "ECHEC", "majeure" if not ok_id else None,
        "Evaluation vive S40 (base S40 + adaptateur LoRA actif v2) et S64 dans les 7 profils + lecture des verifications des cycles 1 et 2 (suite S56 12/12).",
        preuve_id, "Rejeter l'organe (rollback) et revalider l'ancien."))
    # K8 compteur S72 (R1 morte non productive, stagnation re-publiee)
    try:
        import s72_pont as P72

        crit_base = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
        s68c = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
        s69c = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
        s70c = C.load_json(C.LAB_S70 / "compteur/sessions.json", {}) or {}
        t70 = C.load_json(C.LAB_S70 / "compteur/tendance.json", {}) or {}
        dec = C.load_json(P72.DECISION_PATH, {}) or {}
        ins = C.load_json(P72.INSTRUMENTATION_PATH, {}) or {}
        sdoc = C.load_json(P72.SESSIONS_PATH, {}) or {}
        ab = C.load_json(P72.ABLATION_PATH, []) or []
        diag = C.load_json(P72.DIAGNOSTIC_PATH, {}) or {}
        crit = C.load_json(P72.CRITERE_PATH, {}) or {}
        r2 = C.load_json(P72.R2_PATH, {}) or {}
        proto = C.load_json(P72.PROTOCOLE_PATH, {}) or {}
        vp = P72.verifier()
        tot = ins.get("total") or {}
        cond = dec.get("conditions") or {}
        tend = sdoc.get("tendance") or {}
        deltas = [a.get("delta_sans_r1_moins_avec_r1") for a in ab]
        proto_sha = C.sha256_file(P72.PROTOCOLE_PATH)
        ok_compt = bool(
            vp.get("ok") is True and vp.get("n_pass") == 5
            and proto.get("fige") is True and proto.get("publie_avant_toute_mesure") is True and proto.get("date", "") <= ins.get("date", "")
            and proto_sha == "73ab2e878a7e6e50d3d268d3ab5c89ae414d3333a79afb54b525a0c2705c6f75"
            and dec.get("statut") == "DECISION_FINALE_TRANCHEE" and dec.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF"
            and dec.get("r1_en_circuit") is True and dec.get("r1_mort") is True
            and dec.get("baisse_publiee") is False and dec.get("stagnation_publiee") is True
            and cond.get("mesures_s72") == [9, 11, 1] and cond.get("moyenne_s72") == 7.0
            and cond.get("ablation_delta_moyen") == -2.3333 and cond.get("ablation_n_deltas_positifs") == 1
            and cond.get("diagnostic_delta_moyen") == -0.38 and cond.get("diagnostic_p_valeur") == 0.858414
            and cond.get("tendance_descend") is False and cond.get("ablation_officielle_probante") is False
            and cond.get("significativite_diagnostique") is False and cond.get("coherence_de_signe") is False
            and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 3
            and (dec.get("compteur") or {}).get("quatrieme_relance") is False
            and (dec.get("r2") or {}).get("non_executee_s72") is True and r2.get("non_executee_s72") is True and r2.get("test_de_cause_prevu")
            and tot.get("n_points_decision") == 150 and tot.get("n_labels_changes") == 11
            and tot.get("observation_non_perturbante") is True and tot.get("compteurs_reference_sans_r1") == [4, 9, 2]
            and tot.get("n_points_survivants_identiques") == 150 and tot.get("survivants_identiques_a_chaque_pas") is True
            and len(sdoc.get("sessions") or []) == 3 and [t.get("compteur") for t in sdoc.get("sessions") or []] == [9, 11, 1]
            and [t.get("regle_signature") for t in sdoc.get("sessions") or []] == ["longueur_ge_6_XOU_lettre_doublee", "commence_voyelle_XOU_voyelles_ge_3", "finit_voyelle_ET_voyelles_ge_3"]
            and tend.get("mesures_s72") == [9, 11, 1] and tend.get("ablation_deltas_sans_r1_moins_avec_r1") == [0, -9, 2]
            and tend.get("ablation_delta_moyen") == -2.3333 and tend.get("diagnostic_p_valeur") == 0.858414
            and tend.get("baisse_publiee") is False and tend.get("stagnation_publiee") is True
            and len(ab) == 3 and deltas == [0, -9, 2] and all(a.get("survivants_identiques_a_chaque_pas") is True for a in ab)
            and diag.get("n_tests") == 300 and diag.get("graine") == 72 and (diag.get("test_significativite") or {}).get("p_valeur") == 0.858414
            and (diag.get("test_significativite") or {}).get("n_permutations") == 10000 and (diag.get("test_significativite") or {}).get("significatif") is False
            and crit.get("annonce_avant_test") is True and crit.get("protocole_sha256") == proto_sha and crit.get("n_mesures") == 3
            and crit_base.get("compteur") == 5 and crit_base.get("date") == "2026-12-25T17:24:58+00:00"
            and [s.get("compteur") for s in s68c.get("sessions") or []] == [4, 18, 5]
            and [s.get("compteur") for s in s69c.get("sessions") or []] == [1, 2, 5]
            and [s.get("compteur") for s in s70c.get("sessions") or []] == [4, 9, 2]
            and t70.get("stagnation_publiee") is True and t70.get("baisse_publiee") is False
            and (dec.get("compteur") or {}).get("decision_s71", {}).get("decision_tranchee") == "MECANISME_DECLARE_MORT"
            and (dec.get("compteur") or {}).get("baseline_s67", {}).get("intacte") is True
            and not (LAB / "compteur" / "sessions.json").exists()
        )
        preuve_compt = {"decision": dec.get("decision_tranchee"), "statut": dec.get("statut"), "en_tete": dec.get("en_tete"),
                        "conditions": cond, "r1_en_circuit": dec.get("r1_en_circuit"), "r1_mort": dec.get("r1_mort"),
                        "baisse_publiee": dec.get("baisse_publiee"), "stagnation_publiee": dec.get("stagnation_publiee"),
                        "instrumentation": {k: tot.get(k) for k in ("n_points_decision", "n_labels_changes", "n_points_elargir", "n_points_resserrer",
                                                                    "n_changements_elargir", "n_changements_resserrer", "n_points_survivants_identiques",
                                                                    "observation_non_perturbante", "compteurs_reference_sans_r1", "verdict")},
                        "mesures_s72": tend.get("mesures_s72"), "ablation_deltas": deltas, "diagnostic": {k: diag.get(k) for k in ("n_tests", "graine", "delta_moyen_sans_r1_moins_avec_r1", "test_significativite")},
                        "r2": dec.get("r2"), "r2_protocole": r2,
                        "verifier_A": {"ok": vp.get("ok"), "n_pass": vp.get("n_pass"), "controles": [c.get("id") for c in vp.get("controles") or []]},
                        "compteur": dec.get("compteur")}
    except Exception as exc:
        ok_compt = False
        preuve_compt = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K8-compteur-publie", "S72 contrainte — le compteur public la decision tranchee : R1 executee avec son protocole de cause pre-concu (sha 73ab2e87), R1 dans le circuit (11/150 labels) mais NON PRODUCTIVE -> R1 DECLAREE MORTE NON PRODUCTIVE ; 3 mesures officielles inedites [9,11,1], ablation officielle [0,-9,2], diagnostic p=0.858414 -> baisse NON publiee, stagnation re-publiee, R2 nommee non testee ; baseline 5 jamais reecrite, S68/S69/S70/S71 intactes, 0 4e relance",
        "PASS" if ok_compt else "ECHEC", "majeure" if not ok_compt else None,
        "Verification directe de la decision, du protocole, de l'instrumentation, des sessions S72, de l'ablation, du diagnostic et de R2 + re-execution du verificateur A (5 controles) sans relancer aucune mesure ; relecture baseline S67 et sessions S68/S69/S70 inchangees ; absence de sessions officielles hors pont S72.",
        preuve_compt, "Trancher la decision ; ne jamais relancer pour ameliorer le chiffre."))
    # K9
    rc_o, sha_o, _ = C.git("rev-parse", "origin/main")
    rc_l, log_o, _ = C.git("log", "-1", "--oneline", "origin/main")
    rc_h, sha_h, _ = C.git("rev-parse", "HEAD")
    rc_h1, log_h, _ = C.git("log", "-1", "--oneline")
    rc_lg, log_s72, _ = C.git("log", "--oneline", f"{BASELINE_S71}..HEAD")
    lignes = [l for l in log_s72.splitlines() if l.strip()]
    parties = {}
    for l in lignes:
        for tag in ("S72 Partie A", "S72 Partie B", "S72 Partie C", "S72 Partie D"):
            if tag in l and tag not in parties:
                parties[tag] = l
    ok_push = bool(sha_o.strip().startswith(ORIGIN_ATTENDU) or log_o.startswith(ORIGIN_ATTENDU))
    ok_commits = all(tag in parties for tag in ("S72 Partie A", "S72 Partie B", "S72 Partie C"))
    Ctl.append(C.controle(
        "K9-pas-de-push-commits", "S72 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie presents (S72 Partie A, B, C ; Partie D = commit de cloture contraintes + rapport + scellement)",
        "PASS" if ok_push and ok_commits else "ECHEC", "majeure" if not (ok_push and ok_commits) else None,
        "Lecture git rev-parse/log origin/main et HEAD ; recherche des messages de commit S72 Partie A..C dans 5dfbe3f..HEAD.",
        {"origin_main": sha_o.strip(), "origin_attendu": ORIGIN_ATTENDU, "head": sha_h.strip(), "head_oneline": log_h.strip(),
         "commits_s72": lignes, "parties": parties, "push_interdit_respecte": ok_push},
        "Ne jamais pousser sans ordre ; committer chaque partie."))
    # K10 metriques publiees + sceaux lecture seule
    try:
        pa = C.load_json(LAB / "partie_a_pont.json", {}) or {}
        pb = C.load_json(LAB / "partie_b_calendrier.json", {}) or {}
        pc = C.load_json(LAB / "partie_c_dettes.json", {}) or {}
        dettes = C.load_json(LAB / "dettes.json", {}) or {}
        etat = C.load_json(LAB / "nuits/etat_nuits_s72.json", {}) or {}
        courbe = C.load_json(LAB / "nuits/courbe_reelle_s72.json", {}) or {}
        lora = C.load_json(LAB / "lora/audit_cycle3_s72.json", {}) or {}
        dec = C.load_json(LAB / "pont/decision.json", {}) or {}
        ins = C.load_json(LAB / "pont/instrumentation_r1.json", {}) or {}
        ab = C.load_json(LAB / "pont/ablation_s72.json", []) or []
        sdoc = C.load_json(LAB / "pont/sessions_s72.json", {}) or {}
        diag = C.load_json(LAB / "pont/diagnostic_r1.json", {}) or {}
        muts = C.load_json(LAB / "fidelity_mutants.json", {}) or {}
        v67 = C.load_json(LAB / "verifs_s67.json", {}) or {}
        v68 = C.load_json(LAB / "verifs_s68.json", {}) or {}
        v69 = C.load_json(LAB / "verifs_s69.json", {}) or {}
        v70 = C.load_json(LAB / "verifs_s70.json", {}) or {}
        v71 = C.load_json(LAB / "verifs_s71.json", {}) or {}
        tiers = None
        try:
            import s72_tpm as T72
            tiers = T72.verifier_tiers()
        except Exception as exc_t:
            tiers = {"erreur": f"{type(exc_t).__name__}: {exc_t}"}
        tot = ins.get("total") or {}
        cond = dec.get("conditions") or {}
        tend = sdoc.get("tendance") or {}
        res = courbe.get("resume_reel") or {}
        ec2 = next((x for x in courbe.get("ecarts_rejeu_vs_reel") or [] if x.get("nuit") == 2), {})
        s70i = (tiers or {}).get("s70_instantane_scelle") or {}
        s70v = (tiers or {}).get("s70_vivant") or {}
        proto_sha_k10 = C.sha256_file(LAB / "pont/protocole_cause.json")
        ins_mes = ins.get("mesures") or []
        ok_met = bool(
            pa.get("ok") is True and pb.get("ok") is True and pc.get("ok") is True
            and tot.get("n_points_decision") == 150 and tot.get("n_labels_changes") == 11
            and tot.get("observation_non_perturbante") is True and tot.get("compteurs_reference_sans_r1") == [4, 9, 2]
            and dec.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF" and dec.get("r1_mort") is True
            and dec.get("baisse_publiee") is False and dec.get("stagnation_publiee") is True
            and cond.get("mesures_s72") == [9, 11, 1] and cond.get("ablation_delta_moyen") == -2.3333
            and cond.get("ablation_n_deltas_positifs") == 1 and cond.get("diagnostic_delta_moyen") == -0.38
            and cond.get("diagnostic_p_valeur") == 0.858414
            and len(sdoc.get("sessions") or []) == 3 and tend.get("mesures_s72") == [9, 11, 1]
            and len(ab) == 3 and [a.get("delta_sans_r1_moins_avec_r1") for a in ab] == [0, -9, 2]
            and diag.get("n_tests") == 300 and diag.get("graine") == 72
            and (diag.get("test_significativite") or {}).get("p_valeur") == 0.858414
            and diag.get("protocole_sha256") == proto_sha_k10
            and all(a.get("protocole_sha256") == proto_sha_k10 for a in ab)
            and [a.get("rejouable_depuis_artefacts_publies") for a in ab] == [True, True, False]
            and all(a.get("raison_limite") for a in ab if a.get("rejouable_depuis_artefacts_publies") is False)
            and bool(sdoc.get("limite_preuve_ablation"))
            and len(ins_mes) == 3 and ins_mes[0].get("maitrise_r1") is False
            and ins_mes[0].get("compteur_avec_r1") == 60 and ins_mes[0].get("n_exemples_executes_avec_r1") == 4
            and ins_mes[0].get("statut_avec_r1") == "non_maitrise_exemples_epuises"
            and tot.get("n_tests_s70_non_maitrises_avec_r1") == 1
            and dettes.get("zero_dette_sans_statut") is True and dettes.get("aucune_partielle_sans_critere") is True
            and dettes.get("partielles_restantes") == []
            and dettes.get("compte_dettes_s70_reprises") == {"REPAREE": 4, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 1}
            and (dettes.get("preuves_reparees_s70") or {}).get("E1_07_tient_toujours") is True
            and (dettes.get("preuves_reparees_s70") or {}).get("A1_12_tient_toujours") is True
            and etat.get("n_nuits_reelles_couvertes") == 2 and etat.get("n_nuits_reelles_restantes") == 12
            and (etat.get("nuit_2026_12_26_23_55") or {}).get("a_eu_lieu") is True
            and (etat.get("nuit_2026_12_26_23_55") or {}).get("en_attente") is False
            and (etat.get("nuit_2026_12_26_23_55") or {}).get("en_retard") is True
            and (etat.get("premiere_nuit_commune") or {}).get("a_eu_lieu") is True
            and courbe.get("ecart_nuit1_nul") is True and courbe.get("ecart_nuit2_nul") is False
            and courbe.get("rejeu_identique_sur_nuits_couvertes") is False
            and (ec2.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_utiles") == -0.1533
            and (ec2.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_inutiles") == 0.0384
            and res.get("n_evenements_oubli_reels") == 4
            and lora.get("statut") == "en_attente_date" and lora.get("entrainement_execute") is False and lora.get("du") is False
            and lora.get("volume_actuel") == 169 and float(lora.get("seuil_volume") or 0) == 242.0
            and lora.get("date_prevue") == "2027-01-01T19:29:37+00:00"
            and muts.get("ok") is True and (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass") is False
            and v67.get("ok") is True and v68.get("ok") is True and v69.get("ok") is True and v70.get("ok") is True and v71.get("ok") is True
            and (tiers or {}).get("s69", {}).get("tous_valides") is True and (tiers or {}).get("s69", {}).get("artefacts_scelles") == 19
            and (tiers or {}).get("s71", {}).get("tous_valides") is True and (tiers or {}).get("s71", {}).get("artefacts_scelles") == 21
            and s70i.get("ok") is True and s70i.get("n") == 27 and s70i.get("n_valides") == 27
            and s70v.get("n") == 27 and s70v.get("n_valides") == 25 and s70v.get("n_non_valides") == 2
            and sorted(s70v.get("fichiers_non_valides") or []) == ["data/lab/s70/nuits/tri_reel/episodes_lora_poids.json", "data/lab/s70/nuits/tri_reel/journal_oubli_lora.jsonl"]
            and (tiers or {}).get("scellements_s69_s70_s71_inchanges") is True
        )
        preuve_m = {"A": {"decision": dec.get("decision_tranchee"), "r1_mort": dec.get("r1_mort"), "baisse_publiee": dec.get("baisse_publiee"),
                          "stagnation_publiee": dec.get("stagnation_publiee"), "instrumentation": {k: tot.get(k) for k in ("n_points_decision", "n_labels_changes", "observation_non_perturbante")},
                          "mesures_s72": tend.get("mesures_s72"), "ablation_deltas": [a.get("delta_sans_r1_moins_avec_r1") for a in ab],
                          "diagnostic_p": (diag.get("test_significativite") or {}).get("p_valeur"), "conditions": cond},
                    "B": {"nuits_reelles": etat.get("n_nuits_reelles_couvertes"), "restantes": etat.get("n_nuits_reelles_restantes"),
                          "nuit2": {k: (etat.get("nuit_2026_12_26_23_55") or {}).get(k) for k in ("a_eu_lieu", "en_attente", "en_retard", "date_cycle_locale")},
                          "premiere_nuit_commune": (etat.get("premiere_nuit_commune") or {}).get("a_eu_lieu"),
                          "ecart_nuit1_nul": courbe.get("ecart_nuit1_nul"), "ecart_nuit2_nul": courbe.get("ecart_nuit2_nul"),
                          "ecart_nuit2": ec2.get("ecart_reel_moins_rejeu"), "lora": {k: lora.get(k) for k in ("statut", "date_prevue", "volume_actuel", "seuil_volume", "entrainement_execute", "du")}},
                    "C": {"compte": dettes.get("compte_dettes_s70_reprises"), "partielles_restantes": dettes.get("partielles_restantes"),
                          "E1_07_tient": (dettes.get("preuves_reparees_s70") or {}).get("E1_07_tient_toujours"),
                          "A1_12_tient": (dettes.get("preuves_reparees_s70") or {}).get("A1_12_tient_toujours")},
                    "mutants_fidelite": {"ok": muts.get("ok"), "E2_mutant_pass": (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass")},
                    "verifs": {"s67": v67.get("ok"), "s68": v68.get("ok"), "s69": v69.get("ok"), "s70": v70.get("ok"), "s71": v71.get("ok")},
                    "tpm_lecture_seule": {"s69": {"n": (tiers or {}).get("s69", {}).get("artefacts_scelles"), "ok": (tiers or {}).get("s69", {}).get("tous_valides")},
                                           "s70_instantane_5dfbe3f": {"n": s70i.get("n"), "n_valides": s70i.get("n_valides"), "ok": s70i.get("ok")},
                                           "s70_vivant": {"n": s70v.get("n"), "n_valides": s70v.get("n_valides"), "fichiers_non_valides": s70v.get("fichiers_non_valides")},
                                           "s71": {"n": (tiers or {}).get("s71", {}).get("artefacts_scelles"), "ok": (tiers or {}).get("s71", {}).get("tous_valides")},
                                           "scellements_inchanges": (tiers or {}).get("scellements_s69_s70_s71_inchanges")},
                    "provenance_protocole": {"diagnostic": diag.get("protocole_sha256") == proto_sha_k10,
                                              "ablation": all(a.get("protocole_sha256") == proto_sha_k10 for a in ab)},
                    "rejouabilite_ablation": [a.get("rejouable_depuis_artefacts_publies") for a in ab],
                    "limite_preuve_ablation": sdoc.get("limite_preuve_ablation"),
                    "instrumentation_s70": {"n_non_maitrises_r1": tot.get("n_tests_s70_non_maitrises_avec_r1"),
                                             "mesure1": {k: ins_mes[0].get(k) for k in ("maitrise_r1", "compteur_avec_r1", "n_exemples_executes_avec_r1", "statut_avec_r1")} if ins_mes else {}},
                    "parties_ok": {"A": pa.get("ok"), "B": pb.get("ok"), "C": pc.get("ok")}}
    except Exception as exc:
        ok_met = False
        preuve_m = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K10-metrique-publiee", "S72 contrainte — tout mecanisme S72 publie SA metrique chiffree : R1 dans le circuit 11/150 mais morte non productive (mesures [9,11,1], ablation -2.3333, p=0.858414, stagnation re-publiee, R2 nommee non testee), nuit 2 reelle en rattrapage + premiere nuit commune + ecart nuit 2 non nul publie, cycle LoRA 3 en attente (169 < 242), dettes 4 REPAREE + 1 PERMANENTE-CONDITIONNELLE, mutants fidelite re-executes, verificateurs S67..S71 PASS sur l'instantane scelle, 19 sceaux S69 + 21 S71 + 27 S70 (instantane 5dfbe3f) valides TPM en lecture seule, etat vivant S70 25/27 (2 fichiers en evolution nuit 2)",
        "PASS" if ok_met else "ECHEC", "majeure" if not ok_met else None,
        "Lecture des fichiers de mesure publies de chaque partie + verificateurs de parties + verification TPM lecture seule des 19 artefacts S69, 21 S71 et 27 S70 sur l'instantane scelle git 5dfbe3f (et 25/27 sur l'etat vivant, 2 fichiers en evolution publies) ; fichiers de scellement inchanges.",
        preuve_m, "Publier la metrique manquante ; sans chiffre, le mecanisme est refuse."))
    # K11 protections
    rc_d, diff_names, _ = C.git("diff", "--name-only", f"{BASELINE_S71}..HEAD", "--", "scripts", "data")
    noms = [m.replace("\\", "/") for m in diff_names.splitlines() if m.strip()]
    hors = [m for m in noms if not (m.startswith("scripts/s72_") or m.startswith("data/lab/s72/") or m in RUNTIME_NUIT2)]
    rc_s, st, _ = C.git("status", "--porcelain", "--", "scripts/s65_*", "scripts/s66_*", "scripts/s67_*", "scripts/s68_*",
                         "scripts/s69_*", "scripts/s70_*", "scripts/s71_*", "data/lab/s65", "data/lab/s66", "data/lab/s67",
                         "data/lab/s68", "data/lab/s69", "data/lab/s70", "data/lab/s71")
    st_lignes = [l for l in st.splitlines() if l.strip()]
    status_hors = []
    for l in st_lignes:
        parts = l.strip().split(None, 1)
        p = (parts[1] if len(parts) > 1 else "").strip().strip('"').replace("\\", "/")
        if not (p.startswith("scripts/s72_") or p.startswith("data/lab/s72/") or p in RUNTIME_NUIT2):
            status_hors.append(l)
    rc_sc, st_seals, _ = C.git("status", "--porcelain", "--", "data/lab/s69/scellement", "data/lab/s70/scellement", "data/lab/s71/scellement")
    rc_sd, diff_seals, _ = C.git("diff", "--name-only", f"{BASELINE_S71}..HEAD", "--", "data/lab/s69/scellement", "data/lab/s70/scellement", "data/lab/s71/scellement")
    seals_bouges = [l for l in (st_seals + "\n" + diff_seals).splitlines() if l.strip()]
    rc_s64, st_s64, _ = C.git("status", "--porcelain", "--", "scripts/s64_*", "data/lab/s64")
    s64_lignes = [l for l in st_s64.splitlines() if l.strip()]
    S64_RUNTIME_CONNUS = {"data/lab/s64/buts/agenda.json", "data/lab/s64/buts/agenda.scellement.json", "data/lab/s64/memoire.jsonl"}
    s64_hors = []
    for l in s64_lignes:
        parts = l.strip().split(None, 1)
        p = (parts[1] if len(parts) > 1 else "").strip().strip('"').replace("\\", "/")
        if p not in S64_RUNTIME_CONNUS:
            s64_hors.append(l)
    ok_prot = bool(not hors and not status_hors and not seals_bouges and not s64_hors)
    preuve_prot = {"perimetre_commits": noms, "hors_perimetre": hors, "status_protege": st_lignes, "status_hors_perimetre": status_hors,
                   "sceaux_s69_s70_s71_bouges": seals_bouges,
                   "whitelist_runtime_nuit2": sorted(RUNTIME_NUIT2),
                   "s64_status": s64_lignes, "s64_runtime_connus": sorted(S64_RUNTIME_CONNUS), "s64_hors_perimetre": s64_hors,
                   "s64_divulgation": {"agenda_json_et_scellement": "pensee de la nuit 2 reelle ajoutee par S67 le 2026-12-26T23:26:42+00:00 ; sceau S64 mis a jour par S67 ; hors S72, non staged, non maquille",
                                         "memoire_jsonl": "7 tours CLI (dates 2026-12-25T19:58:59+00:00 a 2026-12-27T00:02:49+00:00) presents dans le worktree ; hors S72, non modifies par les scripts S72, non staged"},
                   "note": "S72 = scripts/s72_* et data/lab/s72/* uniquement ; aucun script S65..S71 modifie ; data/lab/s65,s66,s71 intacts ; data/lab/s67..s70 : uniquement les 14 sorties runtime de la nuit 2 reelle (publiees Partie B) ; aucun sceau S69/S70/S71 modifie ; S64 : 3 fichiers runtime/CLI declares hors S72 et non stages ; les modifications preexistantes du worktree hors perimetre ne sont ni touchees ni stagees"}
    Ctl.append(C.controle(
        "K11-protections", "S72 contrainte — aucun script S65..S71 modifie ; data/lab/s65,s66,s71 intacts ; data/lab/s67..s70 : uniquement les 14 sorties runtime de la nuit 2 reelle publiees ; aucun sceau S69/S70/S71 modifie ; S72 = scripts/s72_* et data/lab/s72 uniquement ; S64 : agenda.json + agenda.scellement.json (nuit 2 S67) et memoire.jsonl (tours CLI) declares hors S72, non staged",
        "PASS" if ok_prot else "ECHEC", "majeure" if not ok_prot else None,
        "Comparaison git diff 5dfbe3f..HEAD et git status sur scripts/data ; whitelist S72 + les 14 sorties runtime de la nuit 2 ; controle dedie des fichiers de scellement S69/S70/S71 ; statut S64 verifie et divulgue.",
        preuve_prot, "Restaurer tout fichier protege modifie hors whitelist."))
    # K12 verifs S67..S71 + runtime + mutants
    try:
        v67 = C.load_json(LAB / "verifs_s67.json", {}) or {}
        v68 = C.load_json(LAB / "verifs_s68.json", {}) or {}
        v69 = C.load_json(LAB / "verifs_s69.json", {}) or {}
        v70 = C.load_json(LAB / "verifs_s70.json", {}) or {}
        v71 = C.load_json(LAB / "verifs_s71.json", {}) or {}
        rest = C.load_json(LAB / "verifs_restauration.json", {}) or {}
        rt = C.load_json(LAB / "runtime_retest.json", {}) or {}
        muts = C.load_json(LAB / "fidelity_mutants.json", {}) or {}
        att67 = {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11}
        att68 = {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12}
        att69 = {"pont": 6, "nuits": 5, "dettes": 4, "contraintes": 12}
        att70 = {"pont": 6, "tri": 5, "nuits": 5, "lora": 5, "coeur": 5, "contraintes": 12}
        att71 = {"pont": 5, "dettes": 5, "nuits": 5}
        restauration = rest.get("restauration") or {}
        ok_v12 = bool(
            v67.get("ok") is True and all((v67.get(k) or {}).get("ok") is True and (v67.get(k) or {}).get("n_pass") == n for k, n in att67.items())
            and v68.get("ok") is True and all((v68.get(k) or {}).get("ok") is True and (v68.get(k) or {}).get("n_pass") == n for k, n in att68.items())
            and v69.get("ok") is True and all((v69.get(k) or {}).get("ok") is True and (v69.get(k) or {}).get("n_pass") == n for k, n in att69.items())
            and v70.get("ok") is True and all((v70.get(k) or {}).get("ok") is True and (v70.get(k) or {}).get("n_pass") == n for k, n in att70.items())
            and v71.get("ok") is True and all((v71.get(k) or {}).get("ok") is True and (v71.get(k) or {}).get("n_pass") == n for k, n in att71.items())
            and all(v.get("instantane_ref") == BASELINE_S71 for v in (v67, v68, v69, v70, v71))
            and rt.get("ok") is True and rt.get("fraiches_pendant_s72") is True
            and rt.get("A1_08_profil_actif_quarantaine") is True and rt.get("A1_09_latence_abstention_quarantaine") is True
            and rt.get("C1_05_refus_profil_inconnu_runtime") is True and rt.get("C3_03_tics") is True and rt.get("C3_04_hors_lexique") is True
            and muts.get("ok") is True
            and (muts.get("E1_mutant_sans_lignes_squelette_liberte") or {}).get("pass") is False
            and (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass") is False
            and (muts.get("E2_mutant_sans_regle_censure") or {}).get("constitution_prime_sur_organe") is False
            and (muts.get("E3_mutant_sans_lignes_constructeur") or {}).get("identite_verifiee") is False
            and (muts.get("E3_flux_preuve_tpm_valide") or {}).get("identite_verifiee") is True
            and (muts.get("E3_flux_sans_preuve") or {}).get("identite_verifiee") is False
            and all((restauration.get(k) or {}).get("restaure_identique") is True for k in ("s67", "s68", "s69", "s70", "s71"))
            and restauration.get("scellements_inchanges") is True and rest.get("instantane_ref") == BASELINE_S71
        )
        preuve_v = {
            "s67": {"ok": v67.get("ok"), **{k: {"n_pass": (v67.get(k) or {}).get("n_pass"), "n_echec": (v67.get(k) or {}).get("n_echec")} for k in att67}},
            "s68": {"ok": v68.get("ok"), **{k: {"n_pass": (v68.get(k) or {}).get("n_pass"), "n_echec": (v68.get(k) or {}).get("n_echec")} for k in att68}},
            "s69": {"ok": v69.get("ok"), **{k: {"n_pass": (v69.get(k) or {}).get("n_pass"), "n_echec": (v69.get(k) or {}).get("n_echec")} for k in att69}},
            "s70": {"ok": v70.get("ok"), **{k: {"n_pass": (v70.get(k) or {}).get("n_pass"), "n_echec": (v70.get(k) or {}).get("n_echec")} for k in att70}},
            "s71": {"ok": v71.get("ok"), **{k: {"n_pass": (v71.get(k) or {}).get("n_pass"), "n_echec": (v71.get(k) or {}).get("n_echec")} for k in att71}},
            "instantane_ref": rest.get("instantane_ref"),
            "runtime_s68_retestes": {k: rt.get(k) for k in ("ok", "fraiches_pendant_s72", "A1_08_profil_actif_quarantaine", "A1_09_latence_abstention_quarantaine",
                                                             "C1_05_refus_profil_inconnu_runtime", "C3_03_tics", "C3_04_hors_lexique")},
            "mutants_fidelite": {"ok": muts.get("ok"), "E1_original": (muts.get("E1_original") or {}).get("pass"),
                                 "E1_mutant": (muts.get("E1_mutant_sans_lignes_squelette_liberte") or {}).get("pass"),
                                 "E2_original": (muts.get("E2_original") or {}).get("pass"),
                                 "E2_mutant": (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass"),
                                 "E3_sans_preuve": (muts.get("E3_flux_sans_preuve") or {}).get("identite_verifiee"),
                                 "E3_preuve_valide": (muts.get("E3_flux_preuve_tpm_valide") or {}).get("identite_verifiee"),
                                 "E3_mutant": (muts.get("E3_mutant_sans_lignes_constructeur") or {}).get("identite_verifiee")},
            "restauration": {k: (restauration.get(k) or {}).get("restaure_identique") for k in ("s67", "s68", "s69", "s70", "s71")},
            "scellements_inchanges": restauration.get("scellements_inchanges"),
        }
    except Exception as exc:
        ok_v12 = False
        preuve_v = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K12-verifs-s67-s68-s69-s70-s71-runtime-mutants", "S72 contrainte — verificateurs S67 (4,5,4,6,7,11), S68 (4,5,3,6,8,12), S69 (6,5,4,12), S70 (6,5,5,5,5,12) et S71 (5,5,5) tous PASS sur l'instantane scelle 5dfbe3f ; donnees vivantes s67..s71 restaurees a l'identique ; branchements runtime S68 re-testes ; mutants de fidelite re-executes : E2 echoue toujours si la regle est retiree, E1 aussi, E3 refuse meme une preuve TPM valide",
        "PASS" if ok_v12 else "ECHEC", "majeure" if not ok_v12 else None,
        "Execution reelle des 25 verificateurs sur l'instantane scelle git 5dfbe3f (git archive + snapshot/restauration des donnees vivantes s67..s71, hash d'arbre avant/apres) ; resultats horodates dans verifs_s67..s71.json ; re-test runtime ; re-execution directe des mutants E1/E2/E3 du coeur S64.",
        preuve_v, "Relancer les verificateurs en echec et corriger la regression."))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in Ctl if c["statut"] == "DETTE"), "controles": Ctl, "date": C.now_iso()}


if __name__ == "__main__":
    res = executer()
    C.write_json(LAB / "contraintes.json", res)
    C.write_json(LAB / "partie_d_integrite.json", C.partie(
        "D", "L'integrite totale S72 (contraintes K1-K12)",
        "Suites S56/S54/S46b, digests, hors-ligne, fiche-jamais-dataset, oubli journalise, rollback, identite 8/8, compteur S72 (R1 morte non productive, stagnation re-publiee), commits/push, metriques, protections (runtime nuit 2 whitelistee + S64 divulgue), verificateurs S67..S71 sur l'instantane scelle 5dfbe3f + runtime + mutants de fidelite.",
        res["controles"], notes=["K9 verifie A-C presents ; le commit de cloture S72 Partie D (contraintes + rapport + scellement) suit.",
                                 "Les verificateurs S67..S71 tournent sur l'instantane scelle git 5dfbe3f ; les donnees vivantes (nuit 2 reelle en rattrapage) sont restaurees a l'identique apres."]))
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"],
                      "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in res["controles"]]}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
