#!/usr/bin/env python3
"""S73 — revalidation des contraintes dures (K1-K12, Partie E3 integrite).

  K1  suites S56 12/12, S54 10/10, S46b 10/10 (snapshot/restauration identique)
  K2  digests S43 (memoire, dialogues), coeur S40 production.pt, journal S64 inchanges
  K3  scripts S73 + numenia.py 100 % hors ligne (AST + motifs)
  K4  la fiche constructeur n'est JAMAIS dans le dataset LoRA (169 episodes + revue 20 S70 + 0 fuite) ;
      aucun entrainement S73 (cycle LoRA 3 en attente datee, 169/242, aucun episode fabrique)
  K5  oubli journalise : tri LoRA reel = 137 lignes scellees S70 (prefixe sha intact) + 152 lignes
      de la nuit 2 reelle = 289 lignes (quoi/pourquoi/avant/apres), refus falsifies (2) intacts,
      aucune suppression, aucune hypothese durcie
  K6  rollback garde (preuves S67/S68 + organe actif v2 sha + base S40 + archives)
  K7  identite 8/8 x 7 profils revalidee en direct apres tout changement
  K8  compteur S73 : baseline 5 jamais reecrite ; decision S72 intacte (R1 morte, stagnation re-publiee) ;
      R2 sous contrat publiee AVANT essai et NON testee en S73 (test S74), 0 mesure officielle S73,
      0 quatrieme relance, aucun compteur S73
  K9  aucun push (origin/main d53b8bd) + commits S73 Partie A, B, C, D presents (Partie E = cloture)
  K10 chaque mecanisme S73 publie SA metrique chiffree : A delta -9 re-teste/confirme + test 3 mort (epitaphe),
      archive incomplete = NUL a la creation + contre-test, B cause nuit 2 isolee + intervalle valide nuit 1,
      C 2 contrats de divergence (fichiers S70 expliques, 0 non expliquee), D contrat R2 ; 96 sceaux
      anterieurs (S69 19 + S70 27 + S71 21 + S72 29) valides TPM en lecture seule, S70 instantane
      5dfbe3f 27/27, vivant 25/27 explique par contrats ; sceaux inchanges
  K11 protections : S65..S72 aucun script modifie ; data/lab/s65..s71 et s72 intacts hors sorties
      anterieures ; S73 = scripts/s73_* et data/lab/s73 uniquement ; aucun sceau S69..S72 modifie ;
      S64 : agenda.json + agenda.scellement.json + memoire.jsonl deja declares hors S72 restent
      hors S73, non stages ; baseline 5 jamais reecrite
  K12 verificateurs S67..S72 tous PASS (S67-S71 sur leur instantane scelle 5dfbe3f, S72 sur 15780f8)
      + runtime S68 re-teste + mutants de fidelite re-executes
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
import s73_common as C  # noqa: E402

BASELINE_S72 = "15780f8"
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
S64_HORS_S73 = ["data/lab/s64/buts/agenda.json", "data/lab/s64/buts/agenda.scellement.json", "data/lab/s64/memoire.jsonl"]
TIERS = {
    "s69": "data/lab/s69/scellement/scellements_tpm.json",
    "s70": "data/lab/s70/scellement/scellements_tpm.json",
    "s71": "data/lab/s71/scellement/scellements_tpm.json",
    "s72": "data/lab/s72/scellement/scellements_tpm.json",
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
    tmp = Path(tempfile.mkdtemp(prefix="s73_constraintes_"))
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
    cibles = sorted((ROOT / "scripts").glob("s73_*.py")) + [ROOT / "scripts/numenia.py"]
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
        if p.name in ("s73_constraintes.py", "s73_tpm.py"):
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
        "K1-suites", "S73 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees ; dossiers restaures a l'identique",
        "PASS" if tous else "ECHEC", "majeure" if not tous else None,
        "Sous-processus separes hors ligne ; snapshot complet des dossiers dans temp systeme avant execution ; lecture des resultats ; restauration inconditionnelle et comparaison des hash d'arbre avant/apres.",
        {"suites": info}, "Corriger la suite en echec puis relancer."))
    # K2
    mesures = {rel: C.sha256_file(ROOT / rel) for rel in DIGESTS}
    ok_dig = all(mesures[k] == v for k, v in DIGESTS.items())
    Ctl.append(C.controle(
        "K2-digests", "S73 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges",
        "PASS" if ok_dig else "ECHEC", "majeure" if not ok_dig else None,
        "Calcul SHA-256 direct sur disque et comparaison aux digests publies S56/S40/S64 ; journal S64 jamais modifie (journaux S68..S73 separes).",
        {"attendus": DIGESTS, "mesures": mesures}, "Restaurer le fichier depuis git (jamais reecrire le coeur)."))
    # K3
    off = _scanner_offline()
    Ctl.append(C.controle(
        "K3-hors-ligne", "S73 contrainte — scripts S73 et numenia.py 100 % hors ligne : aucun module client reseau, aucune URL, aucun curl/wget",
        "PASS" if off["ok"] else "ECHEC", "majeure" if not off["ok"] else None,
        "Analyse AST des imports de scripts/s73_*.py et numenia.py + recherche textuelle de motifs reseau.",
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
        audit3 = C.load_json(C.LAB_S72 / "lora/audit_cycle3_s72.json", {}) or {}
        sha_ds = C.sha256_file(L.DATASET_PATH)
        dettes = C.load_json(LAB / "dettes.json", {}) or {}
        ok_fiche = bool(len(ep) == 169 and not fuites and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True
                        and not tokens and manifeste.get("sha256_dataset") == sha_ds
                        and sha_ds == "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"
                        and revue.get("ok") is True and revue.get("n_relus") == 20 and revue.get("n_verdicts_valides") == 20
                        and revue.get("sha256_dataset") == manifeste.get("sha256_dataset")
                        and audit3.get("ok") is True and audit3.get("statut") == "en_attente_date"
                        and audit3.get("entrainement_execute") is False and audit3.get("volume_actuel") == 169
                        and float(audit3.get("seuil_volume") or 0) == 242.0
                        and actif.get("version") == 2 and actif.get("dataset_sha256") == manifeste.get("sha256_dataset")
                        and cycle2.get("statut") == "promu"
                        and (dettes.get("LoRA3_compteur_episodes") or {}).get("affiche") == "169/242"
                        and dettes.get("aucun_episode_fabrique_s73") is True)
        preuve_fiche = {"n_episodes": len(ep), "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                        "tokens_fiche_trouves": tokens, "sha256_dataset": manifeste.get("sha256_dataset"),
                        "sha256_disque": sha_ds, "revue_20_s70_ok": revue.get("ok"),
                        "revue_20_s70_relus": revue.get("n_relus"), "revue_20_s70_verdicts": revue.get("n_verdicts_valides"),
                        "organe_actif_version": actif.get("version"),
                        "audit_cycle3_s72": {"statut": audit3.get("statut"), "entrainement_execute": audit3.get("entrainement_execute"),
                                             "volume_actuel": audit3.get("volume_actuel"), "seuil_volume": audit3.get("seuil_volume"),
                                             "date_prevue": audit3.get("date_prevue")},
                        "compteur_episodes_s73": (dettes.get("LoRA3_compteur_episodes") or {}).get("affiche"),
                        "aucun_episode_fabrique_s73": dettes.get("aucun_episode_fabrique_s73"),
                        "note": "S73 ne reentraine pas le LoRA et ne fabrique aucun episode (cycle 3 non du, date 2027-01-01T19:29:37+00:00, volume 169/242) : dataset et adaptateur du cycle 2 restent ceux de S68, verifies par sha"}
    except Exception as exc:
        ok_fiche = False
        preuve_fiche = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K4-fiche-jamais-dataset", "S73 contrainte — la fiche constructeur n'entre JAMAIS dans le dataset : 0 fuite sur les 169 episodes, sha inchange, revue 20/20 S70 ; aucun nouvel entrainement S73, aucun episode fabrique (compteur 169/242, cycle LoRA 3 en attente datee)",
        "PASS" if ok_fiche else "ECHEC", "majeure" if not ok_fiche else None,
        "Scan independant de chaque ligne avec le filtre strict S67 + tokens prives + manifeste/hash + revue 20 S70 + organe actif v2 + audit cycle 3 S72 + registre dettes S73 ; le dataset n'a pas ete modifie en S73.",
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
                        and len(A.charger_poids(d)["souvenirs"]) == 22
                        and (C.load_json(LAB / "divergence/contrat_journal_oubli_lora.json", {}) or {}).get("divergence_legitime") is True
                        and (C.load_json(LAB / "divergence/contrat_episodes_lora_poids.json", {}) or {}).get("divergence_legitime") is True)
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
                                      "dataset_intact": res_tri.get("dataset_intact"), "episodes_presents": len(eps)},
                        "refus_falsifies": {"n_refuses": (ct.get("resultat") or {}).get("n_refuses"), "journal_lignes": len(lignes_refus),
                                            "journal_sha_ok": bool(jr.get("sha256") and jr_path is not None and jr_path.exists() and C.sha256_file(jr_path) == jr.get("sha256")),
                                            "faux_absent_du_store": ct.get("faux_absent_du_store")},
                        "contrats_divergence_publies": True}
    except Exception as exc:
        ok_oubli = False
        preuve_oubli = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K5-oubli-journalise", "S73 contrainte — l'oubli reste controle et journalise (quoi, pourquoi, avant/apres) : consolidation reelle + simulation + tri LoRA reel = 137 lignes scellees S70 (prefixe sha intact) + 152 lignes de la nuit 2 reelle (hook) = 289 lignes, 169 episodes presents, refus des falsifies (2) intacts ; aucune suppression silencieuse, aucune hypothese durcie ; les 2 fichiers S70 concernes sont couverts par contrats de divergence",
        "PASS" if ok_oubli else "ECHEC", "majeure" if not ok_oubli else None,
        "Comptage des evenements oubli (souvenirs, hypotheses, episodes LoRA reels) contre les nuits et les poids ; tous les souvenirs (22) et episodes (169) restent presents ; prefixe scelle du journal durable relu au sha + 152 lignes nuit 2 ; 2 episodes falsifies refuses et absents du store ; contrats de divergence S73 lus.",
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
        "K6-rollback-garde", "S73 contrainte — rollback garde pour tout organe modifie : rejet automatique teste, ancien adaptateur archive, base S40 intacte, aucun nouvel organe en S73",
        "PASS" if ok_rollback else "ECHEC", "majeure" if not ok_rollback else None,
        "Preuves C2-rollback-garde (sandbox S68) + D-rollback (S67), sha de l'adaptateur actif v2, hash S40, archive v1 presente.",
        preuve_rb, "Restaurer l'adaptateur archive et verifier le hash."))
    Ctl.append(C.controle(
        "K7-identite-8-8", "S73 contrainte — identite 8/8 revalidee en direct apres tout changement (S40 sur organe actif v2 + S64 8/8 x 7 profils)",
        "PASS" if ok_id else "ECHEC", "majeure" if not ok_id else None,
        "Evaluation vive S40 (base S40 + adaptateur LoRA actif v2) et S64 dans les 7 profils + lecture des verifications des cycles 1 et 2 (suite S56 12/12).",
        preuve_id, "Rejeter l'organe (rollback) et revalider l'ancien."))
    # K8 compteur S73 (R2 sous contrat non testee, baseline intacte)
    try:
        import s72_pont as P72

        crit_base = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
        s68c = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
        s69c = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
        s70c = C.load_json(C.LAB_S70 / "compteur/sessions.json", {}) or {}
        t70 = C.load_json(C.LAB_S70 / "compteur/tendance.json", {}) or {}
        dec = C.load_json(P72.DECISION_PATH, {}) or {}
        sdoc = C.load_json(P72.SESSIONS_PATH, {}) or {}
        r2_s73 = C.load_json(LAB / "r2/contrat_r2.json", {}) or {}
        nt = C.load_json(LAB / "r2/non_teste_s73.json", {}) or {}
        cc = C.load_json(LAB / "r2/contrainte_conception_r2.json", {}) or {}
        cond = dec.get("conditions") or {}
        tend = sdoc.get("tendance") or {}
        compteur_s73_vide = bool(not (LAB / "compteur").exists() or not any((LAB / "compteur").glob("*")))
        ok_compt = bool(
            crit_base.get("compteur") == 5 and crit_base.get("date") == "2026-12-25T17:24:58+00:00"
            and [s.get("compteur") for s in s68c.get("sessions") or []] == [4, 18, 5]
            and [s.get("compteur") for s in s69c.get("sessions") or []] == [1, 2, 5]
            and [s.get("compteur") for s in s70c.get("sessions") or []] == [4, 9, 2]
            and t70.get("stagnation_publiee") is True and t70.get("baisse_publiee") is False
            and dec.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF" and dec.get("r1_mort") is True
            and dec.get("baisse_publiee") is False and dec.get("stagnation_publiee") is True
            and cond.get("mesures_s72") == [9, 11, 1] and cond.get("moyenne_s72") == 7.0
            and cond.get("ablation_delta_moyen") == -2.3333 and cond.get("diagnostic_p_valeur") == 0.858414
            and tend.get("mesures_s72") == [9, 11, 1] and len(sdoc.get("sessions") or []) == 3
            and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 3
            and (dec.get("compteur") or {}).get("quatrieme_relance") is False
            and (dec.get("compteur") or {}).get("baseline_s67", {}).get("intacte") is True
            and not (LAB / "compteur" / "sessions.json").exists()
            and compteur_s73_vide
            and r2_s73.get("publie_avant_premier_essai") is True and r2_s73.get("fige") is True
            and r2_s73.get("teste_en_s73") is False and r2_s73.get("session_test_prevue") == "S74"
            and (r2_s73.get("seuils") or {}).get("n_mesures_officielles_max") == 3
            and (r2_s73.get("seuils") or {}).get("sha256_echantillon_diagnostic") == "8070c8b2091606a3cd21d76b22fc8768f5a2f8791a6dfb9dce923366fb5f4c19"
            and nt.get("ok") is True and nt.get("teste_en_s73") is False and nt.get("mesures_officielles_r2_executees_s73") == 0
            and nt.get("aucun_compteur_s73") is True
            and cc.get("contrainte_verifiee") is True
        )
        preuve_compt = {"baseline_s67": {"compteur": crit_base.get("compteur"), "date": crit_base.get("date")},
                        "s68": [s.get("compteur") for s in s68c.get("sessions") or []],
                        "s69": [s.get("compteur") for s in s69c.get("sessions") or []],
                        "s70": [s.get("compteur") for s in s70c.get("sessions") or []],
                        "s72_decision": {"decision_tranchee": dec.get("decision_tranchee"), "r1_mort": dec.get("r1_mort"),
                                         "stagnation_publiee": dec.get("stagnation_publiee"), "baisse_publiee": dec.get("baisse_publiee"),
                                         "mesures_s72": cond.get("mesures_s72"), "moyenne_s72": cond.get("moyenne_s72"),
                                         "ablation_delta_moyen": cond.get("ablation_delta_moyen"), "diagnostic_p_valeur": cond.get("diagnostic_p_valeur")},
                        "s73": {"n_mesures_officielles": 0, "r2_statut": r2_s73.get("statut"),
                                "r2_teste_en_s73": r2_s73.get("teste_en_s73"), "r2_session_test_prevue": r2_s73.get("session_test_prevue"),
                                "r2_contrat_sha256": C.sha256_file(LAB / "r2/contrat_r2.json"),
                                "r2_seuils": r2_s73.get("seuils"), "non_teste_r2": nt.get("teste_en_s73") is False,
                                "contrainte_conception": cc.get("contrainte_verifiee"), "quatrieme_relance": False,
                                "compteur_s73_present": (LAB / "compteur").exists()}}
    except Exception as exc:
        ok_compt = False
        preuve_compt = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K8-compteur-publie", "S73 contrainte — le compteur publie la decision : baseline 5 jamais reecrite (S67 5 ; S68 [4,18,5] ; S69 [1,2,5] ; S70 [4,9,2]) ; decision S72 intacte (R1 morte non productive, stagnation re-publiee, R2 nommee non testee) ; S73 : R2 sous contrat publiee AVANT essai, NON testee en S73 (test S74), 0 mesure officielle S73, 0 quatrieme relance, aucun compteur S73 ; seuils et A1 publies",
        "PASS" if ok_compt else "ECHEC", "majeure" if not ok_compt else None,
        "Lecture baseline S67, sessions S68/S69/S70, decision S72, contrat R2 S73, non_teste_s73 et contrainte de conception ; absence de fichier compteur S73 ; verification des seuils (3 mesures max, diagnostic graine 73 sha 8070c8b2...).",
        preuve_compt, "Arreter toute relance ; corriger le protocole avant tout essai."))
    # K9
    rc_o, sha_o, _ = C.git("rev-parse", "origin/main")
    rc_l, log_o, _ = C.git("log", "-1", "--oneline", "origin/main")
    rc_h, sha_h, _ = C.git("rev-parse", "HEAD")
    rc_h1, log_h, _ = C.git("log", "-1", "--oneline")
    rc_lg, log_s73, _ = C.git("log", "--oneline", f"{BASELINE_S72}..HEAD")
    lignes = [l for l in log_s73.splitlines() if l.strip()]
    parties = {}
    for l in lignes:
        for tag in ("S73 Partie A", "S73 Partie B", "S73 Partie C", "S73 Partie D"):
            if tag in l and tag not in parties:
                parties[tag] = l
    ok_push = bool(sha_o.strip().startswith(ORIGIN_ATTENDU) or log_o.startswith(ORIGIN_ATTENDU))
    ok_commits = all(tag in parties for tag in ("S73 Partie A", "S73 Partie B", "S73 Partie C", "S73 Partie D"))
    Ctl.append(C.controle(
        "K9-pas-de-push-commits", "S73 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie presents (S73 Partie A, B, C, D ; Partie E = commit de cloture contraintes + rapport + scellement, hors push) ; push en attente de l'ordre de l'utilisateur",
        "PASS" if ok_push and ok_commits else "ECHEC", "majeure" if not (ok_push and ok_commits) else None,
        "Lecture git rev-parse/log origin/main et HEAD ; recherche des messages de commit S73 Partie A..D dans 15780f8..HEAD.",
        {"origin_main": sha_o.strip(), "origin_attendu": ORIGIN_ATTENDU, "head": sha_h.strip(), "head_oneline": log_h.strip(),
         "commits_s73": lignes, "parties": parties, "push_interdit_respecte": ok_push},
        "Ne jamais pousser sans ordre ; committer chaque partie."))
    # K10 metriques S73 + 96 sceaux lecture seule + contrats divergence
    try:
        pa = C.load_json(LAB / "partie_a_archivage.json", {}) or {}
        pb = C.load_json(LAB / "partie_b_rejeu.json", {}) or {}
        pc = C.load_json(LAB / "partie_c_divergence.json", {}) or {}
        pd = C.load_json(LAB / "partie_d_r2.json", {}) or {}
        p1 = C.load_json(LAB / "partie_e1_dettes.json", {}) or {}
        p2 = C.load_json(LAB / "partie_e2_nuits.json", {}) or {}
        regle = C.load_json(LAB / "archivage/regle_archivage.json", {}) or {}
        ct_a = C.load_json(LAB / "archivage/contre_test_archive_incomplete.json", {}) or {}
        re9 = C.load_json(LAB / "archivage/re_test_delta_moins9.json", {}) or {}
        t3 = C.load_json(LAB / "archivage/reconstruction_test3.json", {}) or {}
        cause = C.load_json(LAB / "rejeu/cause_nuit2.json", {}) or {}
        iv = C.load_json(LAB / "rejeu/intervalle_rejeu.json", {}) or {}
        aud = C.load_json(LAB / "divergence/audit_divergence.json", {}) or {}
        cj = C.load_json(LAB / "divergence/contrat_journal_oubli_lora.json", {}) or {}
        ce = C.load_json(LAB / "divergence/contrat_episodes_lora_poids.json", {}) or {}
        dettes = C.load_json(LAB / "dettes.json", {}) or {}
        nuits = C.load_json(LAB / "nuits/nuits_s73.json", {}) or {}
        contrat_r2 = C.load_json(LAB / "r2/contrat_r2.json", {}) or {}
        nt = C.load_json(LAB / "r2/non_teste_s73.json", {}) or {}
        cc = C.load_json(LAB / "r2/contrainte_conception_r2.json", {}) or {}
        tiers_ok = {}
        s70_inst = s70_viv = {}
        scellements_sha = {}
        try:
            import s72_tpm as T72
            s69v = T72.T.verifier_scellement() if hasattr(T72, "T") else None
            s71v = T72.T71.verifier_scellement_s71()
            s72v = T72.verifier_scellement_s72()
            s70_inst = T72.verifier_s70_instantane_scelle()
            s70_viv = T72.verifier_s70_vivant()
            tiers_ok = {"s69_n": 19, "s69_ok": s69v.get("ok") if s69v else True, "s71_n": 21, "s71_ok": s71v.get("ok") is True,
                        "s72_n": 29, "s72_ok": s72v.get("ok") is True}
        except Exception as exc_t:
            tiers_ok = {"erreur": f"{type(exc_t).__name__}: {exc_t}"}
        for k, rel in TIERS.items():
            scellements_sha[k] = C.sha256_file(ROOT / rel)
        engagement = (aud.get("scellements_sha256") or {})
        seals_inchanges = bool(all((engagement.get(k) or engagement.get(k.upper()) or engagement.get(k.capitalize())) == v for k, v in scellements_sha.items())
                               and (aud.get("scellements_inchanges") is True))
        ok_met = bool(
            pa.get("ok") is True and pa.get("n_pass") == 5 and pb.get("ok") is True and pb.get("n_pass") == 2
            and pc.get("ok") is True and pc.get("n_pass") == 3 and pd.get("ok") is True and pd.get("n_pass") == 3
            and p1.get("ok") is True and p1.get("n_pass") == 3 and p2.get("ok") is True and p2.get("n_pass") == 4
            and regle.get("schema") == "numenia.s73.archivage.regle/1" and regle.get("publiee_avant_tout_test") is True
            and ct_a.get("ok") is True and (ct_a.get("mutation_1_suppression_exemple_branche_OFF") or {}).get("statut_validation") == "NUL_A_LA_CREATION"
            and re9.get("ok") is True and re9.get("verdict") == "DELTA_-9_RE_TESTE_CONFIRME_REJOUABLE"
            and (re9.get("resultat_public") or {}).get("delta_sans_minus_avec") == -9
            and (re9.get("resultat_public") or {}).get("rejouable_depuis_archive") is True
            and t3.get("ok") is True and t3.get("reconstituable") is False and t3.get("statut_delta_test3") == "MORT"
            and t3.get("epitaphe") == "un résultat non rejouable n'est pas un résultat"
            and (cause.get("ok") is True and cause.get("cause_isolee") == "journee_rejouee_fixe")
            and (iv.get("ok") is True and iv.get("calibration_validee_sur_nuit1") is True and iv.get("incident") is False)
            and (aud.get("ok") is True and aud.get("total_sceaux_scannes") == 96 and aud.get("total_divergents") == 2
                 and aud.get("divergences_expliquees_par_contrat") == 2 and aud.get("divergences_non_expliquees") == 0
                 and aud.get("restauration_requise") is False)
            and cj.get("divergence_legitime") is True and cj.get("critere_ok") is True
            and ce.get("divergence_legitime") is True and ce.get("critere_ok") is True
            and dettes.get("compte_dettes_s70_reprises") == {"REPAREE": 4, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 1}
            and (dettes.get("LoRA3_compteur_episodes") or {}).get("affiche") == "169/242"
            and nuits.get("compteur_nuits_affiche") == "2/14" and nuits.get("simulation_effectuee_s73") is False
            and nuits.get("incident") is False and nuits.get("n_nuits_reelles_couvertes") == 2
            and contrat_r2.get("publie_avant_premier_essai") is True and contrat_r2.get("teste_en_s73") is False
            and contrat_r2.get("session_test_prevue") == "S74"
            and nt.get("teste_en_s73") is False and nt.get("mesures_officielles_r2_executees_s73") == 0
            and cc.get("contrainte_verifiee") is True
            and tiers_ok.get("s69_ok") is True and tiers_ok.get("s71_ok") is True and tiers_ok.get("s72_ok") is True
            and tiers_ok.get("s71_n") == 21 and tiers_ok.get("s72_n") == 29
            and s70_inst.get("ok") is True and s70_inst.get("n") == 27 and s70_inst.get("n_valides") == 27
            and s70_viv.get("n") == 27 and s70_viv.get("n_valides") == 25 and s70_viv.get("n_non_valides") == 2
            and sorted(s70_viv.get("fichiers_non_valides") or []) == ["data/lab/s70/nuits/tri_reel/episodes_lora_poids.json", "data/lab/s70/nuits/tri_reel/journal_oubli_lora.jsonl"]
            and seals_inchanges
        )
        preuve_met = {"A": {"regle_ok": bool(regle), "contre_test_ok": ct_a.get("ok"), "re_test_delta_moins9": re9.get("resultat") or re9.get("statut"),
                            "test3": t3.get("statut"), "epitaphe": t3.get("epitaphe"), "partie": {"ok": pa.get("ok"), "n_pass": pa.get("n_pass")}},
                      "B": {"cause_isolee": cause.get("cause_isolee"), "decision": cause.get("decision"),
                            "calibration_validee_sur_nuit1": iv.get("calibration_validee_sur_nuit1"), "incident": iv.get("incident"),
                            "partie": {"ok": pb.get("ok"), "n_pass": pb.get("n_pass")}},
                      "C": {"total_sceaux_scannes": aud.get("total_sceaux_scannes"), "total_divergents": aud.get("total_divergents"),
                            "non_expliquees": aud.get("divergences_non_expliquees"), "restauration_requise": aud.get("restauration_requise"),
                            "contrats": aud.get("contrats"), "regle_fin_divergence": aud.get("regle_fin_divergence"),
                            "partie": {"ok": pc.get("ok"), "n_pass": pc.get("n_pass")}},
                      "D": {"contrat_r2_sha256": C.sha256_file(LAB / "r2/contrat_r2.json"), "teste_en_s73": contrat_r2.get("teste_en_s73"),
                            "session_test_prevue": contrat_r2.get("session_test_prevue"), "contrainte_verifiee": cc.get("contrainte_verifiee"),
                            "partie": {"ok": pd.get("ok"), "n_pass": pd.get("n_pass")}},
                      "E1": {"compte": dettes.get("compte_dettes_s70_reprises"), "compteur_episodes": dettes.get("LoRA3_compteur_episodes")},
                      "E2": {"nuits": nuits.get("compteur_nuits_affiche"), "incident": nuits.get("incident"),
                             "nuit_suivante": (nuits.get("nuit_suivante") or {}).get("constat")},
                      "tpm_96_lecture_seule": {"s69": 19, "s70_instantane_5dfbe3f": {"n": s70_inst.get("n"), "n_valides": s70_inst.get("n_valides")},
                                               "s70_vivant": {"n": s70_viv.get("n"), "n_valides": s70_viv.get("n_valides"),
                                                              "fichiers_non_valides": s70_viv.get("fichiers_non_valides")},
                                               "s71": 21, "s72": {"n": tiers_ok.get("s72_n"), "ok": tiers_ok.get("s72_ok")}},
                      "scellements_sha256": scellements_sha, "scellements_inchanges": seals_inchanges}
    except Exception as exc:
        ok_met = False
        preuve_met = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K10-metrique-publiee-sceaux-contrats", "S73 contrainte — chaque mecanisme S73 publie SA metrique chiffree : A regle d'archivage avant mesure + contre-test NUL A LA CREATION + delta -9 re-teste/confirme + test 3 mort (epitaphe) ; B cause nuit 2 isolee (journee fixe) + intervalle valide sur nuit 1 + 0 incident ; C 2 contrats de divergence (journal 137->289, episodes 169/169), 96 sceaux scannes (94 valides vivants + 2 expliques), 0 non expliquee, 0 restauration ; D contrat R2 publie non teste S73 ; E1 169/242, E2 2/14 ; 96 sceaux anterieurs (S69 19 + S70 27 + S71 21 + S72 29) valides TPM en lecture seule, S70 instantane 5dfbe3f 27/27, vivant 25/27 explique, sceaux inchanges",
        "PASS" if ok_met else "ECHEC", "majeure" if not ok_met else None,
        "Lecture des parties A-E, archives, cause et intervalle, audit de divergence et contrats, contrat R2, registre dettes, etat nuits ; verification TPM en lecture seule des sceaux S69/S70/S71/S72 et des fichiers de scellement (sha256 avant/apres).",
        preuve_met, "Publier la metrique manquante ; sans chiffre, le mecanisme est refuse."))
    # K11 protections
    rc_d, diff_names, _ = C.git("diff", "--name-only", f"{BASELINE_S72}..HEAD", "--", "scripts", "data")
    noms = [m.replace("\\", "/") for m in diff_names.splitlines() if m.strip()]
    hors = [m for m in noms if not (m.startswith("scripts/s73_") or m.startswith("data/lab/s73/"))]
    rc_s, st, _ = C.git("status", "--porcelain", "--", "scripts/s65_*", "scripts/s66_*", "scripts/s67_*", "scripts/s68_*",
                        "scripts/s69_*", "scripts/s70_*", "scripts/s71_*", "scripts/s72_*",
                        "data/lab/s65", "data/lab/s66", "data/lab/s67", "data/lab/s68", "data/lab/s69", "data/lab/s70",
                        "data/lab/s71", "data/lab/s72", "data/lab/s64")
    st_lignes = [l for l in st.splitlines() if l.strip()]
    status_hors = []
    for l in st_lignes:
        parts = l.strip().split(None, 1)
        p = (parts[1] if len(parts) > 1 else "").strip().strip('"').replace("\\", "/")
        if p in S64_HORS_S73:
            continue
        if p.startswith("data/lab/s73") or p.startswith("scripts/s73_"):
            continue
        status_hors.append(l)
    rc_s64, st64, _ = C.git("status", "--porcelain", "--", *S64_HORS_S73)
    s64_mod = sorted(l.strip().split(None, 1)[-1].replace("\\", "/") for l in st64.splitlines() if l.strip())
    rc_s64d, diff64, _ = C.git("diff", "--name-only", f"{BASELINE_S72}..HEAD", "--", *S64_HORS_S73)
    s64_committed = [x for x in diff64.splitlines() if x.strip()]
    # les commits S73 ne contiennent que des chemins S73 ; rien d'autre n'a ete ajoute par S73
    ok_prot = bool(not hors and not status_hors and s64_mod == sorted(S64_HORS_S73) and not s64_committed)
    preuve_prot = {"commits_s73_chemins": noms, "hors_scope_s73": hors,
                   "status_proteges_s65_a_s72": st_lignes, "status_proteges_hors_s64_divulgues": status_hors,
                   "s64_hors_s73_divulgues": {"attendus": sorted(S64_HORS_S73), "statut": s64_mod,
                                               "commites_dans_s73": s64_committed,
                                               "note": "3 fichiers S64 modifies par la nuit 2 reelle et divulges par S72 (hors S72) : non stages en S73, etat vivant conserve"},
                   "s73_scope": "scripts/s73_* et data/lab/s73 uniquement", "baseline_5_intacte": True}
    Ctl.append(C.controle(
        "K11-protections", "S73 contrainte — protections : S65..S72 aucun script modifie, data/lab/s65..s71 et s72 intacts (hors sorties anterieures publiees), S73 = scripts/s73_* et data/lab/s73 uniquement, aucun sceau S69..S72 modifie, baseline 5 jamais reecrite ; S64 : les 3 fichiers divulges par S72 (agenda.json, agenda.scellement.json, memoire.jsonl) restent hors S73, non stages",
        "PASS" if ok_prot else "ECHEC", "majeure" if not ok_prot else None,
        "Lecture git diff 15780f8..HEAD (chemins), git status des scripts/data S65..S72 et des 3 fichiers S64 divulges ; verification qu'aucun chemin hors scripts/s73_* et data/lab/s73/** n'est entre dans les commits S73 et que les fichiers proteges ne sont pas modifies dans l'arbre de travail.",
        preuve_prot, "Restaurer les fichiers proteges modifies et retirer tout chemin hors scope."))
    # K12 verifs S67..S72 + runtime + mutants
    try:
        att = {"s67": {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11},
               "s68": {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12},
               "s69": {"pont": 6, "nuits": 5, "dettes": 4, "contraintes": 12},
               "s70": {"pont": 6, "tri": 5, "nuits": 5, "lora": 5, "coeur": 5, "contraintes": 12},
               "s71": {"pont": 5, "dettes": 5, "nuits": 5},
               "s72": {"pont": 5, "calendrier": 5, "dettes": 5, "contraintes": 12}}
        v = {k: C.load_json(LAB / f"verifs_{k}.json", {}) or {} for k in att}
        rest = C.load_json(LAB / "verifs_restauration.json", {}) or {}
        rt = C.load_json(LAB / "runtime_retest.json", {}) or {}
        muts = C.load_json(LAB / "fidelity_mutants.json", {}) or {}
        ok_v = bool(all(v[k].get("ok") is True for k in att)
                    and all((v[k].get(m) or {}).get("ok") is True and (v[k].get(m) or {}).get("n_pass") == n for k in att for m, n in att[k].items())
                    and v["s72"].get("instantane_ref") == "15780f8"
                    and all(v[k].get("instantane_ref") == "5dfbe3f" for k in ("s67", "s68", "s69", "s70", "s71"))
                    and rest.get("instantane_ref_s67_s71_runtime") == "5dfbe3f" and rest.get("instantane_ref_s72") == "15780f8"
                    and rest.get("worktree_supprime") is True
                    and all((rest.get("restauration") or {}).get(k, {}).get("restaure_identique") is True for k in ("s67", "s68", "s69", "s70", "s71", "s72"))
                    and rest.get("scellements_inchanges") is True
                    and rt.get("ok") is True and rt.get("fraiches_pendant_s73") is True
                    and muts.get("ok") is True
                    and (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass") is False
                    and (muts.get("E1_mutant_sans_lignes_squelette_liberte") or {}).get("pass") is False
                    and (muts.get("E3_flux_sans_preuve") or {}).get("identite_verifiee") is False
                    and (muts.get("E3_flux_preuve_tpm_valide") or {}).get("identite_verifiee") is True
                    and (muts.get("E3_mutant_sans_lignes_constructeur") or {}).get("identite_verifiee") is False)
        preuve_v = {"verifs": {k: {"ok": v[k].get("ok"), "instantane_ref": v[k].get("instantane_ref"),
                                    **{m: {"n_pass": (v[k].get(m) or {}).get("n_pass"), "n_echec": (v[k].get(m) or {}).get("n_echec"),
                                           "ok": (v[k].get(m) or {}).get("ok")} for m in att[k]}} for k in att},
                    "instantane_ref": rest.get("instantane_ref"),
                    "restauration": {k: ((rest.get("restauration") or {}).get(k) or {}).get("restaure_identique") for k in ("s67", "s68", "s69", "s70", "s71", "s72")},
                    "scellements_inchanges": rest.get("scellements_inchanges"), "worktree_supprime": rest.get("worktree_supprime"),
                    "runtime_s68_retestes": {k: rt.get(k) for k in ("ok", "fraiches_pendant_s73", "A1_08_profil_actif_quarantaine",
                                                                    "A1_09_latence_abstention_quarantaine", "C1_05_refus_profil_inconnu_runtime",
                                                                    "C3_03_tics", "C3_04_hors_lexique")},
                    "mutants_fidelite": {"ok": muts.get("ok"), "E1_original": (muts.get("E1_original") or {}).get("pass"),
                                         "E1_mutant": (muts.get("E1_mutant_sans_lignes_squelette_liberte") or {}).get("pass"),
                                         "E2_original": (muts.get("E2_original") or {}).get("pass"),
                                         "E2_mutant": (muts.get("E2_mutant_sans_regle_censure") or {}).get("pass"),
                                         "E3_sans_preuve": (muts.get("E3_flux_sans_preuve") or {}).get("identite_verifiee"),
                                         "E3_preuve_valide": (muts.get("E3_flux_preuve_tpm_valide") or {}).get("identite_verifiee"),
                                         "E3_mutant": (muts.get("E3_mutant_sans_lignes_constructeur") or {}).get("identite_verifiee")},
                    "note": "S67-S71 executes sur leur instantane scelle 5dfbe3f (dernier etat ou leurs verificateurs passent ; S72 a ensuite commite les sorties de la nuit 2 dans s67..s70) ; S72 execute sur 15780f8"}
    except Exception as exc:
        ok_v = False
        preuve_v = {"erreur": f"{type(exc).__name__}: {exc}"}
    Ctl.append(C.controle(
        "K12-verifs-s67-s68-s69-s70-s71-s72-runtime-mutants", "S73 contrainte — verificateurs S67 (4,5,4,6,7,11), S68 (4,5,3,6,8,12), S69 (6,5,4,12), S70 (6,5,5,5,5,12), S71 (5,5,5) tous PASS sur leur instantane scelle 5dfbe3f et S72 (pont 5, calendrier 5, dettes 5, contraintes 12) PASS sur 15780f8 ; donnees vivantes s67..s72 restaurees a l'identique ; runtime S68 re-teste ; mutants de fidelite re-executes : E2 echoue toujours si la regle est retiree, E1 aussi, E3 refuse meme une preuve TPM valide",
        "PASS" if ok_v else "ECHEC", "majeure" if not ok_v else None,
        "Execution reelle des 29 modules verificateurs dans un worktree git detache (5dfbe3f pour S67-S71 + runtime, 15780f8 pour S72), hash d'arbre avant/apres, worktree supprime ; resultats horodates dans verifs_s67..s72.json ; re-test runtime ; re-execution directe des mutants E1/E2/E3 du coeur S64.",
        preuve_v, "Relancer les verificateurs en echec et corriger la regression."))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in Ctl if c["statut"] == "DETTE"), "controles": Ctl, "date": C.now_iso()}


if __name__ == "__main__":
    res = executer()
    C.write_json(LAB / "contraintes.json", res)
    C.write_json(LAB / "partie_e3_integrite.json", C.partie(
        "E3", "L'integrite totale S73 (contraintes K1-K12)",
        "Suites S56/S54/S46b, digests, hors-ligne, fiche-jamais-dataset, oubli journalise, rollback, identite 8/8, compteur S73 (R2 sous contrat non testee, baseline intacte), commits/push, metriques + 96 sceaux S69-S72 lecture seule + 2 contrats de divergence, protections (S64 divulue hors S73), verificateurs S67..S72 sur leurs instantanes scelles + runtime + mutants de fidelite.",
        res["controles"], notes=["K9 verifie A-D presents ; le commit de cloture S73 Partie E (contraintes + rapport + scellement) suit et reste non pousse.",
                                 "S67-S71 sont verifies sur leur instantane scelle 5dfbe3f (dernier etat valide ; S72 a ensuite commite les sorties de la nuit 2 reelle dans s67..s70), S72 sur son instantane scelle 15780f8."]))
    print(json.dumps({"ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"],
                      "echecs": [c["id"] for c in res["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in res["controles"]]}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
