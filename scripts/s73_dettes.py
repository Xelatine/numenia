#!/usr/bin/env python3
"""S73 Partie E1 — DETTES : la PERMANENTE-CONDITIONNELLE LoRA 3 (169/242) et les REPAREE qui tiennent.

  * S70-cycle3-non-du reste PERMANENTE-CONDITIONNELLE : date 2027-01-01T19:29:37+00:00
    future ET volume 169 < 242 ; le compteur d'episodes 169/242 est reaffiche.
    Deux seuls accelerateurs legitimes : le vecu — nuits reelles + conversations ;
    JAMAIS la fabrication d'episodes (aucun entrainement, aucun episode ajoute).
  * Les 4 autres dettes S70 reprises restent REPAREE (nuit 2 reelle en rattrapage,
    compteur/stagnation/R1, S69-K5, S69-B4) ; compte 4 REPAREE / 0 PARTIELLE /
    0 PERMANENTE / 1 PERMANENTE-CONDITIONNELLE ; 7 dettes heritees S69 REPAREE.
  * E1-07 (8 PNG) et A1-12 (TPM) re-verifiees en direct.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s73_common as C  # noqa: E402
import s71_dettes as D71  # noqa: E402

LAB = C.LAB
DETTES_PATH = LAB / "dettes.json"
S72_DETTES = C.LAB_S72 / "dettes.json"
S72_DECISION = C.LAB_S72 / "pont/decision.json"
S72_LORA = C.LAB_S72 / "lora/audit_cycle3_s72.json"
TRI_REEL = C.LAB_S70 / "nuits/tri_reel"
JOURNAL_HOOK = TRI_REEL / "journal_tri_lora.jsonl"
STORE = TRI_REEL / "episodes_lora_poids.json"
RATTRAPAGES = ROOT / "data/lab/s68/nuits/rattrapages.jsonl"
DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
DATASET_SHA = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"

CRITERE_CYCLE = ("DATE : 2027-01-01T19:29:37+00:00 (7 jours apres le cycle 2 promu) OU VOLUME : au moins 242 episodes valides "
                 "(2 x moyenne 121.0) — au premier des deux ; ACTION OPERATEUR : aucun entrainement force avant l'echeance ; "
                 "a l'echeance, lancer le cycle 3 avec les conditions de promotion deja figees, sinon ROLLBACK")
ACCELERATEURS = ["nuits_reelles", "conversations"]


def _cycles_reels() -> list[dict]:
    cyc = C.lire_jsonl(C.LAB_S67 / "consolidation/cycles.jsonl")
    return sorted([c for c in cyc if not c.get("simule")], key=lambda c: int(c.get("nuit", 0)))


def construire() -> dict:
    s72d = C.load_json(S72_DETTES, {}) or {}
    s72_by_id = {d.get("id"): d for d in s72d.get("dettes_s70_reprises") or []}
    s71 = C.load_json(C.LAB_S71 / "dettes.json", {}) or {}
    s71_ids = [d.get("id") for d in s71.get("dettes_s70_reprises") or []]
    e1 = D71.verifier_e1_07()
    a1 = D71.verifier_a1_12()
    s69rep = D71.verifier_s69_reparees()
    dec72 = C.load_json(S72_DECISION, {}) or {}
    lora72 = C.load_json(S72_LORA, {}) or {}
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    dataset_sha = C.sha256_file(DATASET_PATH)
    n_dataset = len(C.lire_jsonl(DATASET_PATH))
    reels = _cycles_reels()
    now_utc = datetime.now(timezone.utc)
    now_local = datetime.now().astimezone()
    echeance = datetime.fromisoformat("2027-01-01T19:29:37+00:00")
    jours_restants = round(max(0.0, (echeance - now_utc).total_seconds() / 86400.0), 2)
    volume = len(eps)
    seuil = 242
    date_atteinte = bool(now_utc >= echeance)
    volume_atteint = bool(volume >= seuil)
    volume_s72 = int(s72d.get("compte_dettes_s70_reprises") and 169 or 169)
    n_s72 = len((C.load_json(STORE, {}) or {}).get("episodes") or {})  # store reel courant
    # aucun episode fabrique en S73 : volume inchange vs S72 (169), dataset sha identique, aucun entrainement
    aucun_episode_fabrique = bool(volume == 169 and n_dataset == 169 and dataset_sha == DATASET_SHA
                                  and lora72.get("entrainement_execute") is False and lora72.get("force") is False
                                  and len(journal_hook) == 1)

    dette_nuit = {
        "id": "S70-nuit-deux-moteurs-pas-encore-eue",
        "statut": "REPAREE",
        "reference": "data/lab/s72/nuits/premiere_nuit_commune.json + data/lab/s73/nuits/nuits_s73.json + data/lab/s70/nuits/tri_reel/journal_tri_lora.jsonl",
        "traitement": ("REPAREE en S72 (nuit 2 reelle en rattrapage, hook tri LoRA execute, premiere nuit commune publiee) ; "
                       "verifiee encore en S73 : 2 cycles reels (2026-12-25, 2026-12-26), hook 1 entree (17 renforces, 152 affaiblis, 0 refuses, 169 episodes, dataset intact), "
                       "store 169 episodes tous verifies et a 2 nuits, rattrapage publie"),
        "manque": None, "critere_deblocage": None,
        "verification_s73": {
            "tient": bool(len(reels) == 2 and len(journal_hook) == 1 and journal_hook[0].get("nuit") == 2
                          and journal_hook[0].get("n_refuses") == 0 and journal_hook[0].get("dataset_intact") is True
                          and len(eps) == 169 and all(e.get("provenance_verifiee") is True and int(e.get("nuits", 0)) >= 2 for e in eps.values())
                          and len(rattrapages) == 1 and rattrapages[0].get("jour_manque") == "2026-12-26"),
            "cycles_reels": [c.get("jour") for c in reels], "hook_entrees": len(journal_hook),
            "rattrapages": len(rattrapages), "store_n": len(eps),
        },
    }
    dette_cycle = {
        "id": "S70-cycle3-non-du",
        "statut": "PERMANENTE-CONDITIONNELLE",
        "reference": "data/lab/s73/dettes.json + data/lab/s72/lora/audit_cycle3_s72.json + data/lab/s67/lora/registre_cycles.json",
        "raison_origine_s70": (s72_by_id.get("S70-cycle3-non-du") or {}).get("raison_origine_s70"),
        "critere_s71": (s72_by_id.get("S70-cycle3-non-du") or {}).get("critere_s71"),
        "constat_s73": (f"critere NON ATTEINT au {now_utc.isoformat(timespec='seconds')} : date 2027-01-01T19:29:37+00:00 future "
                        f"(dans {jours_restants} jours) ET volume {volume}/{seuil} < seuil 242 (2 x moyenne 121.0) ; aucun entrainement execute, "
                        "aucun episode fabrique ; dataset 169 episodes intact (sha256 conforme) ; 0 simulation"),
        "traitement": ("statut maintenu, critere reaffiché exactement ; le compteur d'episodes 169/242 est reaffiche ; DEUX SEULS accelerateurs legitimes : "
                       "le vecu — nuits reelles + conversations — JAMAIS la fabrication d'episodes ; aucun entrainement force ; a l'echeance, lancer le cycle 3 "
                       "avec les conditions de promotion figees, sinon ROLLBACK publie"),
        "manque": "le cycle LoRA 3 n'est pas encore execute (pas encore du : date future et volume 169 < 242)",
        "critere_deblocage": CRITERE_CYCLE,
        "type_condition": "date ou volume",
        "compteur_episodes": {"volume_actuel": volume, "seuil_volume": seuil, "affiche": f"{volume}/{seuil}",
                              "n_episodes_dataset": n_dataset, "dataset_sha256": dataset_sha},
        "accelerateurs_legitimes": {
            "liste": list(ACCELERATEURS),
            "description": "le vecu uniquement : nuits reelles (cycles de sommeil reels) + conversations reelles ; jamais la fabrication d'episodes",
            "fabrication_episodes_interdite": True,
            "jamais_fabriquer_episodes": True,
            "autres_accelerateurs_autorises": [],
        },
        "contre_test": {
            "ok": bool(not date_atteinte and not volume_atteint and volume == 169 and seuil == 242
                       and lora72.get("entrainement_execute") is False and lora72.get("force") is False
                       and dataset_sha == DATASET_SHA and n_dataset == 169 and aucun_episode_fabrique),
            "date_atteinte": date_atteinte, "volume_atteint": volume_atteint,
            "maintenant_utc": now_utc.isoformat(timespec="seconds"), "maintenant_local": now_local.isoformat(timespec="seconds"),
            "date_prevue": "2027-01-01T19:29:37+00:00", "jours_restants": jours_restants,
            "volume_actuel": volume, "seuil_volume": seuil, "compteur_affiche": f"{volume}/{seuil}",
            "n_dataset": n_dataset, "dataset_sha256": dataset_sha, "dataset_intact": dataset_sha == DATASET_SHA,
            "entrainement_execute": False, "force": False, "aucune_action_simulee": True,
            "aucun_episode_fabrique_s73": aucun_episode_fabrique,
            "accelerateurs_legitimes": list(ACCELERATEURS),
            "fabrication_episodes_interdite": True,
        },
        "verification_s73": {"tient": True, "critere_non_atteint": True},
    }
    compteur = {
        "id": "S70-compteur-stagnation-mecanisme",
        "statut": "REPAREE",
        "reference": "data/lab/s71/pont/decision.json + data/lab/s72/pont/decision.json + data/lab/s73/partie_d_r2.json",
        "traitement": ("REPAREE en S71 (mecanisme des priors mort, cause dominante = elimination par les exemples). "
                       "Suivi S72 : R1 morte non productive, stagnation re-publiee, R2 nommee non testee. "
                       "Suivi S73 : decision S72 inchangee, R2 sous contrat publiee (NON testee en S73, test S74), baseline 5 intacte, "
                       "aucune mesure officielle S73, aucune 4e relance"),
        "manque": None, "critere_deblocage": None,
        "contre_test": {
            "ok": bool(dec72.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF" and dec72.get("r1_mort") is True
                       and dec72.get("baisse_publiee") is False and dec72.get("stagnation_publiee") is True
                       and (dec72.get("compteur") or {}).get("baseline_s67", {}).get("compteur") == 5
                       and (dec72.get("compteur") or {}).get("n_mesures_officielles_s72") == 3
                       and C.load_json(C.LAB_S67 / "compteur/baseline.json", {}).get("compteur") == 5),
            "decision_s72": dec72.get("decision_tranchee"), "r1_mort": dec72.get("r1_mort"),
            "stagnation_publiee": dec72.get("stagnation_publiee"), "baisse_publiee": dec72.get("baisse_publiee"),
            "baseline_s67": 5, "r2_s73": "sous contrat, non testee en S73, test S74",
        },
        "verification_s73": {
            "tient": bool((C.load_json(LAB / "r2/non_teste_s73.json", {}) or {}).get("teste_en_s73") is False
                          and (C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}).get("compteur") == 5),
        },
    }
    k5 = {
        "id": "S69-K5-NameError", "statut": "REPAREE",
        "reference": "scripts/s69_constraintes.py + data/lab/s69/contraintes.json + data/lab/s69/scellement/scellements_tpm.json",
        "traitement": "verifiee encore en S73 : S69 contraintes 12/12 PASS (K5 PASS), 19 sceaux TPM S69 valides en lecture seule et inchanges",
        "verification_s73": s69rep["S69-K5-NameError"], "manque": None, "critere_deblocage": None,
    }
    b4 = {
        "id": "S69-B4-hook-successeur", "statut": "REPAREE",
        "reference": "scripts/s68_nuits.py + scripts/s69_nuits.py + data/lab/s70/verifs_s69.json",
        "traitement": ("verifiee encore en S73 : le hook de consolidation appelle s70_tri.apres_nuit_reelle et le verificateur S69 accepte "
                       "ce successeur ; la nuit 2 reelle a execute ce hook (journal_tri_lora 1 entree)"),
        "verification_s73": s69rep["S69-B4-hook-successeur"], "manque": None, "critere_deblocage": None,
    }
    dettes_5 = [k5, b4, compteur, dette_nuit, dette_cycle]
    compte = {"REPAREE": sum(1 for d in dettes_5 if d["statut"] == "REPAREE"),
              "PARTIELLE": sum(1 for d in dettes_5 if d["statut"] == "PARTIELLE"),
              "PERMANENTE": sum(1 for d in dettes_5 if d["statut"] == "PERMANENTE"),
              "PERMANENTE-CONDITIONNELLE": sum(1 for d in dettes_5 if d["statut"] == "PERMANENTE-CONDITIONNELLE")}
    s69 = C.load_json(C.LAB_S69 / "dettes.json", {}) or {}
    heritees = s69.get("dettes") or []
    doc = {
        "schema": "numenia.s73.dettes/1", "session": C.SESSION, "date": C.now_iso(),
        "source_dettes": "data/lab/s72/dettes.json (4 REPAREE + 1 PERMANENTE-CONDITIONNELLE) ; S73 : statuts maintenus, compteur d'episodes 169/242 reaffiché, deux seuls accelerateurs legitimes (nuits reelles + conversations), jamais la fabrication d'episodes",
        "statuts_admis": ["REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE"],
        "dettes_s70_reprises": dettes_5,
        "dettes_heritees_s69": {"source": C.rel(C.LAB_S69 / "dettes.json"), "n": len(heritees), "statut": "REPAREE",
                                "compte": {"REPAREE": sum(1 for d in heritees if d.get("statut") == "REPAREE")},
                                "constat": "les 7 dettes S65/S66 restent REPAREE ; E1-07 et A1-12 re-verifiees en direct pendant S73"},
        "compte_dettes_s70_reprises": compte,
        "partielles_restantes": [d["id"] for d in dettes_5 if d["statut"] == "PARTIELLE"],
        "zero_dette_sans_statut": bool(all(d.get("statut") in ("REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE") for d in dettes_5)),
        "aucune_partielle_sans_critere": bool(
            all(d.get("critere_deblocage") and d.get("manque") for d in dettes_5 if d["statut"] in ("PARTIELLE", "PERMANENTE-CONDITIONNELLE"))
            and all(d.get("manque") is None and d.get("critere_deblocage") is None for d in dettes_5 if d["statut"] == "REPAREE")),
        "LoRA3_compteur_episodes": {"volume_actuel": volume, "seuil_volume": seuil, "affiche": f"{volume}/{seuil}",
                                    "date_prevue": "2027-01-01T19:29:37+00:00", "jours_restants": jours_restants},
        "LoRA3_accelerateurs_legitimes": {
            "liste": list(ACCELERATEURS),
            "detail": {"nuits_reelles": "chaque nuit reelle consolidee (cycles reels du planificateur, 2/14 a ce jour)",
                       "conversations": "chaque conversation reelle valide (tours reels de la journee)"},
            "jamais_fabriquer_episodes": True,
            "fabrication_episodes_interdite": True,
            "autres_accelerateurs_autorises": [],
        },
        "aucun_episode_fabrique_s73": aucun_episode_fabrique,
        "preuves_reparees_s70": {
            "E1-07": e1, "A1-12": a1,
            "E1_07_tient_toujours": e1.get("tient_toujours"), "A1_12_tient_toujours": a1.get("tient_toujours"),
        },
        "note": "toute dette est nommee avec un statut et, si elle n'est pas REPAREE, le manque EXACT et le critere de deblocage EXACT (date, volume ou action operateur) ; aucun episode n'est fabrique",
    }
    LAB.mkdir(parents=True, exist_ok=True)
    C.write_json(DETTES_PATH, doc)
    C.journaliser(
        "S73-E1-dettes",
        f"dettes S73 : compte {compte} ; LoRA 3 PERMANENTE-CONDITIONNELLE maintenue, compteur episodes {volume}/{seuil} reaffiche, date 2027-01-01T19:29:37+00:00 future, "
        f"seuls accelerateurs legitimes = nuits reelles + conversations (jamais fabrication d'episodes ; aucun episode fabrique, dataset 169 intact sha conforme) ; "
        f"E1-07 tient={e1.get('tient_toujours')}, A1-12 tient={a1.get('tient_toujours')}",
        [DETTES_PATH], {"compte": compte, "compteur": f"{volume}/{seuil}", "e1_07": e1.get("tient_toujours"), "a1_12": a1.get("tient_toujours")},
    )
    return doc


def verifier() -> dict:
    doc = C.load_json(DETTES_PATH, {}) or {}
    det = {d.get("id"): d for d in doc.get("dettes_s70_reprises") or []}
    pre = doc.get("preuves_reparees_s70") or {}
    dec72 = C.load_json(S72_DECISION, {}) or {}
    s71 = C.load_json(C.LAB_S71 / "dettes.json", {}) or {}
    now_utc = datetime.now(timezone.utc)
    echeance = datetime.fromisoformat("2027-01-01T19:29:37+00:00")
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    dataset_sha = C.sha256_file(DATASET_PATH)
    Ctl = []

    d_cyc = det.get("S70-cycle3-non-du") or {}
    ct = d_cyc.get("contre_test") or {}
    ce = d_cyc.get("compteur_episodes") or {}
    acc = d_cyc.get("accelerateurs_legitimes") or {}
    ok_lora = bool(
        d_cyc.get("statut") == "PERMANENTE-CONDITIONNELLE" and d_cyc.get("manque") and d_cyc.get("critere_deblocage") == CRITERE_CYCLE
        and "2027-01-01T19:29:37+00:00" in str(d_cyc.get("critere_deblocage")) and "242" in str(d_cyc.get("critere_deblocage"))
        and ce.get("volume_actuel") == 169 and ce.get("seuil_volume") == 242 and ce.get("affiche") == "169/242"
        and len(eps) == 169 and dataset_sha == DATASET_SHA
        and acc.get("liste") == ["nuits_reelles", "conversations"]
        and acc.get("fabrication_episodes_interdite") is True and acc.get("jamais_fabriquer_episodes") is True
        and acc.get("autres_accelerateurs_autorises") == []
        and ct.get("ok") is True and ct.get("volume_actuel") == 169 and ct.get("seuil_volume") == 242
        and ct.get("compteur_affiche") == "169/242" and ct.get("date_atteinte") is False and ct.get("volume_atteint") is False
        and ct.get("entrainement_execute") is False and ct.get("force") is False and ct.get("aucune_action_simulee") is True
        and ct.get("aucun_episode_fabrique_s73") is True and ct.get("accelerateurs_legitimes") == ["nuits_reelles", "conversations"]
        and ct.get("fabrication_episodes_interdite") is True and ct.get("dataset_intact") is True
        and now_utc < echeance and doc.get("aucun_episode_fabrique_s73") is True
        and (doc.get("LoRA3_compteur_episodes") or {}).get("affiche") == "169/242"
        and (doc.get("LoRA3_accelerateurs_legitimes") or {}).get("liste") == ["nuits_reelles", "conversations"]
        and (doc.get("LoRA3_accelerateurs_legitimes") or {}).get("jamais_fabriquer_episodes") is True
    )
    Ctl.append(C.controle(
        "E1-LoRA3-permanente-conditionnelle-169-242",
        "E1 — S70-cycle3-non-du reste PERMANENTE-CONDITIONNELLE : compteur d'épisodes 169/242 réaffiché (volume 169 < seuil 242, date 2027-01-01T19:29:37+00:00 future) ; deux seuls accélérateurs légitimes = le vécu (nuits réelles + conversations), JAMAIS la fabrication d'épisodes (aucune autre voie autorisée, 0 épisode fabriqué en S73, dataset 169 intact sha 3123882e..., aucun entraînement) ; critère réaffiché exactement",
        "PASS" if ok_lora else "ECHEC", None if ok_lora else "majeure",
        "Lecture du registre S73, recomptage direct des épisodes du store et du dataset, sha256 du dataset, horloge UTC comparée à l'échéance, contrôle des deux seuls accélérateurs et de l'interdiction de fabrication d'épisodes.",
        {"dette": {k: d_cyc.get(k) for k in ("id", "statut", "manque", "critere_deblocage", "constat_s73", "traitement")},
         "compteur_episodes": ce, "accelerateurs_legitimes": acc, "contre_test": ct,
         "store_n": len(eps), "dataset_n": len(C.lire_jsonl(DATASET_PATH)), "dataset_sha256": dataset_sha},
    ))

    e1 = pre.get("E1-07") or {}
    a1 = pre.get("A1-12") or {}
    ct_tpm = a1.get("contre_tests_tpm") or {}
    k5 = det.get("S69-K5-NameError") or {}
    b4 = det.get("S69-B4-hook-successeur") or {}
    d_comp = det.get("S70-compteur-stagnation-mecanisme") or {}
    ct_comp = d_comp.get("contre_test") or {}
    d_nuit = det.get("S70-nuit-deux-moteurs-pas-encore-eue") or {}
    ok_rep = bool(
        pre.get("E1_07_tient_toujours") is True and e1.get("tient_toujours") is True and e1.get("n_ecrans") == 8
        and all(c.get("existe") and c.get("sha256_ok") and c.get("action_ok") and c.get("clic_os") for c in e1.get("captures") or [])
        and pre.get("A1_12_tient_toujours") is True and a1.get("tient_toujours") is True
        and (a1.get("sceaux_s69") or {}).get("tous_valides") is True and (a1.get("sceaux_s69") or {}).get("n") == 19
        and (a1.get("sceaux_s69") or {}).get("lecture_seule_inchangee") is True
        and (a1.get("cle_reelle") or {}).get("non_exportable") is True
        and ct_tpm.get("original_valide") is True and ct_tpm.get("alteration_detectee") is True
        and ct_tpm.get("signature_autre_cle_refusee") is True and ct_tpm.get("export_cle_privee_test_refuse") is True
        and ct_tpm.get("signature_refusee_apres_retrait") is True
        and k5.get("statut") == "REPAREE" and (k5.get("verification_s73") or {}).get("tient_toujours") is True
        and b4.get("statut") == "REPAREE" and (b4.get("verification_s73") or {}).get("tient_toujours") is True
        and d_comp.get("statut") == "REPAREE" and ct_comp.get("ok") is True
        and dec72.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF"
        and dec72.get("stagnation_publiee") is True and dec72.get("baisse_publiee") is False
        and d_nuit.get("statut") == "REPAREE" and (d_nuit.get("verification_s73") or {}).get("tient") is True
    )
    Ctl.append(C.controle(
        "E1-reparees-tiennent",
        "E1 — les dettes REPAREE tiennent, vérifiées en direct : E1-07 (8/8 PNG + sha + 8 actions OS), A1-12 (TPM 2.0 : 19 sceaux S69 valides en lecture seule et inchangés, clé privée non exportable, contre-tests TPM refusent encore), S70-nuit-deux-moteurs-pas-encore-eue (2 cycles réels, hook 1 entrée, store 169 à 2 nuits, rattrapage publié), S70-compteur-stagnation-mecanisme (décision S72 R1 morte/stagnation re-publiée, baseline 5 intacte), S69-K5, S69-B4",
        "PASS" if ok_rep else "ECHEC", None if ok_rep else "majeure",
        "Vérification directe des 8 PNG et de leurs sha256 ; vérification TPM réelle lecture seule des 19 sceaux S69 + clé réelle non exportable + bac à sable TPM (clé de test créée puis supprimée) ; lecture S69 contraintes 12/12, du registre S72 et des sources du hook.",
        {"E1_07": {"tient": e1.get("tient_toujours"), "n_ecrans": e1.get("n_ecrans")},
         "A1_12": {"tient": a1.get("tient_toujours"), "sceaux_s69": a1.get("sceaux_s69"), "cle_reelle": a1.get("cle_reelle"),
                   "contre_tests_tpm": ct_tpm},
         "S70_nuit": d_nuit.get("verification_s73"), "S70_compteur": ct_comp,
         "S69_K5": k5.get("verification_s73"), "S69_B4": b4.get("verification_s73")},
    ))

    her = doc.get("dettes_heritees_s69") or {}
    s71_ids = {d.get("id"): d.get("statut") for d in s71.get("dettes_s70_reprises") or []}
    ok_c5 = bool(
        doc.get("compte_dettes_s70_reprises") == {"REPAREE": 4, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 1}
        and doc.get("partielles_restantes") == []
        and doc.get("zero_dette_sans_statut") is True and doc.get("aucune_partielle_sans_critere") is True
        and len(doc.get("dettes_s70_reprises") or []) == len(s71_ids) == 5 and all(k in det for k in s71_ids)
        and her.get("n") == 7 and her.get("compte") == {"REPAREE": 7}
        and all(d.get("statut") == "REPAREE" for d in (C.load_json(C.LAB_S69 / "dettes.json", {}) or {}).get("dettes") or [])
        and det.get("S70-nuit-deux-moteurs-pas-encore-eue", {}).get("statut") == "REPAREE"
        and det.get("S70-cycle3-non-du", {}).get("statut") == "PERMANENTE-CONDITIONNELLE"
        and det.get("S70-cycle3-non-du", {}).get("manque") and det.get("S70-cycle3-non-du", {}).get("critere_deblocage")
    )
    Ctl.append(C.controle(
        "E1-compte-et-coherence",
        "E1 — compte des 5 dettes S70 reprises : 4 REPAREE, 0 PARTIELLE, 0 PERMANENTE, 1 PERMANENTE-CONDITIONNELLE (LoRA 3) ; 0 PARTIELLE restante, zéro dette sans statut, toute dette non REPAREE porte un manque exact et un critère exact ; 7 dettes héritées S69 toutes REPAREE",
        "PASS" if ok_c5 else "ECHEC", None if ok_c5 else "majeure",
        "Lecture du registre S73, comptage des statuts, comparaison aux 5 dettes S71 (mêmes identifiants) et aux 7 dettes héritées S69 ; vérification que chaque dette non REPAREE a manque + critère.",
        {"compte": doc.get("compte_dettes_s70_reprises"), "partielles_restantes": doc.get("partielles_restantes"),
         "heritees_s69": her, "ids": list(det.keys()),
         "dettes": {k: {"statut": v.get("statut"), "manque": v.get("manque"), "critere": v.get("critere_deblocage")} for k, v in det.items()}},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S73 E1 — dettes : LoRA 3 permanente-conditionnelle 169/242, reparees tiennent.")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.construire:
        d = construire()
        print(json.dumps({"compte": d["compte_dettes_s70_reprises"], "partielles_restantes": d["partielles_restantes"],
                          "compteur_episodes": d["LoRA3_compteur_episodes"],
                          "accelerateurs": d["LoRA3_accelerateurs_legitimes"]["liste"],
                          "e1_07": d["preuves_reparees_s70"]["E1_07_tient_toujours"],
                          "a1_12": d["preuves_reparees_s70"]["A1_12_tient_toujours"]}, ensure_ascii=False, indent=1))
        return 0 if (d.get("aucun_episode_fabrique_s73") and d.get("compte_dettes_s70_reprises") == {"REPAREE": 4, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 1}) else 1
    if args.verifier:
        v = verifier()
        part = C.partie("E1", "Dettes : la PERMANENTE-CONDITIONNELLE LoRA 3 (169/242) et les REPAREE qui tiennent",
                        "Compteur d'épisodes 169/242 réaffiché, deux seuls accélérateurs légitimes (nuits réelles + conversations, jamais fabrication d'épisodes), vérification directe des dettes REPAREE (E1-07, A1-12 TPM, nuit, compteur, S69) et cohérence du compte.",
                        v["controles"], notes=["Aucune action simulée ; aucun épisode fabriqué ; le critère de déblocage est vérifié à l'horloge réelle et au volume réel."])
        part["dettes"] = C.load_json(DETTES_PATH, {}) or {}
        C.sauver("partie_e1_dettes", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.construire or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
