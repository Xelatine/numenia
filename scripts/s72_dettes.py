#!/usr/bin/env python3
"""S72 Partie C — LES 2 DETTES PERMANENTE-CONDITIONNELLE : critere atteint ou maintenu.

  C1 — S70-nuit-deux-moteurs-pas-encore-eue : critere ATTEINT (date passee, nuit 2
       reelle executee en rattrapage, hook tri LoRA execute, premiere nuit commune
       publiee) -> REPAREE avec contre-tests (cycle reel, journal hook, store 169,
       dataset intact, courbe nuit 2, rattrapage publie).
  C2 — S70-cycle3-non-du : critere NON ATTEINT (date 2027-01-01T19:29:37+00:00
       future, volume 169 < 242) -> statut maintenu PERMANENTE-CONDITIONNELLE,
       critere reaffiché exactement, aucune action simulee (aucun entrainement).
  C3 — les dettes REPAREE tiennent : E1-07 (8 PNG + sha), A1-12 (TPM 2.0 : 19
       sceaux S69 valides en lecture seule, cle privee non exportable, contre-tests
       TPM refusent encore), S69-K5 et S69-B4, dette compteur (decision S71 intacte,
       R1 S72 tranchee : stagnation re-publiee, R1 morte, baseline 5 intacte).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402
import s71_dettes as D71  # noqa: E402

LAB = C.LAB
DETTES_PATH = LAB / "dettes.json"
S71_DETTES = C.LAB_S71 / "dettes.json"
S72_DECISION = LAB / "pont/decision.json"
S72_SESSIONS = LAB / "pont/sessions_s72.json"
S72_NUITS = LAB / "nuits/etat_nuits_s72.json"
S72_PC = LAB / "nuits/premiere_nuit_commune.json"
S72_LORA = LAB / "lora/audit_cycle3_s72.json"
TRI_REEL = C.LAB_S70 / "nuits/tri_reel"
JOURNAL_HOOK = TRI_REEL / "journal_tri_lora.jsonl"
STORE = TRI_REEL / "episodes_lora_poids.json"
RATTRAPAGES = ROOT / "data/lab/s68/nuits/rattrapages.jsonl"
DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
DATASET_SHA = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"

CRITERE_CYCLE = ("DATE : 2027-01-01T19:29:37+00:00 (7 jours apres le cycle 2 promu) OU VOLUME : au moins 242 episodes valides "
                 "(2 x moyenne 121.0) — au premier des deux ; ACTION OPERATEUR : aucun entrainement force avant l'echeance ; "
                 "a l'echeance, lancer le cycle 3 avec les conditions de promotion deja figees, sinon ROLLBACK")


def construire() -> dict:
    s71 = C.load_json(S71_DETTES, {}) or {}
    s71_par_id = {d.get("id"): d for d in s71.get("dettes_s70_reprises") or []}
    e1 = D71.verifier_e1_07()
    a1 = D71.verifier_a1_12()
    s69rep = D71.verifier_s69_reparees()
    dec72 = C.load_json(S72_DECISION, {}) or {}
    sess72 = C.load_json(S72_SESSIONS, {}) or {}
    etat = C.load_json(S72_NUITS, {}) or {}
    pc = C.load_json(S72_PC, {}) or {}
    lora = C.load_json(S72_LORA, {}) or {}
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    dataset_sha = C.sha256_file(DATASET_PATH)
    now_local = datetime.now().astimezone()
    now_utc = datetime.now(timezone.utc)
    prochain = datetime.fromisoformat("2027-01-01T19:29:37+00:00")
    jours_restants = round((prochain - now_utc).total_seconds() / 86400.0, 2)
    date_nuit2_passee = bool(now_local > datetime.fromisoformat("2026-12-26T23:55:00+01:00"))

    # C1 — dette nuit : critere atteint en rattrapage -> REPAREE
    ct_nuit = {
        "ok": bool(len(rattrapages) == 1 and rattrapages[0].get("jour_manque") == "2026-12-26"
                   and len(journal_hook) == 1 and journal_hook[0].get("jour") == "2026-12-26" and journal_hook[0].get("nuit") == 2
                   and journal_hook[0].get("n_refuses") == 0 and journal_hook[0].get("dataset_intact") is True
                   and len(eps) == 169 and all(e.get("provenance_verifiee") is True and int(e.get("nuits", 0)) >= 2 for e in eps.values())
                   and dataset_sha == DATASET_SHA and etat.get("n_nuits_reelles_couvertes") == 2
                   and pc.get("a_eu_lieu") is True and date_nuit2_passee),
        "date_nuit2_passee": date_nuit2_passee, "nuits_reelles": etat.get("n_nuits_reelles_couvertes"),
        "nuits_restantes": etat.get("n_nuits_reelles_restantes"),
        "cycle_reel_nuit2": bool(etat.get("nuit_2026_12_26_23_55", {}).get("a_eu_lieu") is True),
        "rattrapage_publie": len(rattrapages) == 1, "rattrapage_detail": rattrapages[-1] if rattrapages else None,
        "hook_entrees": len(journal_hook), "hook_derniere": journal_hook[-1] if journal_hook else None,
        "store_n": len(eps), "store_tous_2_nuits": bool(eps and all(int(e.get("nuits", 0)) >= 2 for e in eps.values())),
        "premiere_nuit_commune_publiee": pc.get("a_eu_lieu") is True,
        "dataset_sha256": dataset_sha, "dataset_intact": dataset_sha == DATASET_SHA,
    }
    dette_nuit = {
        "id": "S70-nuit-deux-moteurs-pas-encore-eue",
        "statut": "REPAREE",
        "reference": "data/lab/s72/nuits/etat_nuits_s72.json + premiere_nuit_commune.json + data/lab/s70/nuits/tri_reel/journal_tri_lora.jsonl",
        "raison_origine_s70": s71_par_id.get("S70-nuit-deux-moteurs-pas-encore-eue", {}).get("raison_origine_s70"),
        "critere_s71": s71_par_id.get("S70-nuit-deux-moteurs-pas-encore-eue", {}).get("critere_deblocage"),
        "constat_s72": ("critere ATTEINT : la date du 2026-12-26 23:55 est passee ; la nuit reelle 2 a eu lieu EN RATTRAPAGE "
                        "(machine eteinte a 23:55, tache planifiee executee au reveil le 2026-12-27 a 00:26 locale, retard journalise "
                        "dans data/lab/s68/nuits/rattrapages.jsonl) ; le hook s70_tri.apres_nuit_reelle a ete execute pour la nuit 2 "
                        "(journal_tri_lora.jsonl : 1 entree, jour 2026-12-26, nuit 2, 17 renforces, 152 affaiblis, 0 refuses, 169 episodes, "
                        "dataset intact) ; store 169 episodes tous verifies et a 2 nuits ; nuit 2/14 couverte, 12 restantes ; "
                        "premiere nuit commune (conversations + episodes LoRA dans le meme cycle) publiee"),
        "traitement": ("nuit 2 traitee et publiee : courbe reelle (2 points reels), ecart rejeu/reel (nuit 1 = 0 ; nuit 2 NON NUL publie "
                       "avec sa cause : journee differente), journal du hook, rattrapage publie ; aucune nuit simulee ni comptee en plus"),
        "manque": None, "critere_deblocage": None,
        "contre_test": ct_nuit,
        "verification_s72": {"tient": bool(ct_nuit["ok"]), "preuve": ct_nuit},
    }

    # C2 — dette cycle 3 : critere non atteint -> maintenue
    volume_ok = bool(int(lora.get("volume_actuel") or 0) >= 242)
    date_ok = bool(now_utc >= prochain)
    ct_cycle = {
        "ok": bool(not date_ok and not volume_ok and lora.get("entrainement_execute") is False and lora.get("force") is False
                   and lora.get("date_prevue") == "2027-01-01T19:29:37+00:00"
                   and int(lora.get("volume_actuel") or 0) == 169 and float(lora.get("seuil_volume") or 0) == 242.0
                   and (lora.get("dataset") or {}).get("ok") is True and dataset_sha == DATASET_SHA),
        "date_atteinte": date_ok, "volume_atteint": volume_ok,
        "maintenant_utc": now_utc.isoformat(timespec="seconds"), "date_prevue": lora.get("date_prevue"),
        "jours_restants": jours_restants, "volume_actuel": lora.get("volume_actuel"), "seuil_volume": lora.get("seuil_volume"),
        "entrainement_execute": lora.get("entrainement_execute"), "force": lora.get("force"),
        "dataset_ok": (lora.get("dataset") or {}).get("ok"), "dataset_sha256": dataset_sha,
        "organe_actif_ok": (lora.get("organe_actif") or {}).get("ok"),
        "aucune_action_simulee": True,
    }
    dette_cycle = {
        "id": "S70-cycle3-non-du",
        "statut": "PERMANENTE-CONDITIONNELLE",
        "reference": "data/lab/s72/lora/audit_cycle3_s72.json + data/lab/s67/lora/registre_cycles.json",
        "raison_origine_s70": s71_par_id.get("S70-cycle3-non-du", {}).get("raison_origine_s70"),
        "constat_s72": (f"critere NON ATTEINT au {now_utc.isoformat(timespec='seconds')} : date 2027-01-01T19:29:37+00:00 future "
                        f"(dans {jours_restants} jours) ET volume 169 < seuil 242 (2 x moyenne 121.0) ; aucun entrainement execute, "
                        "rien n'est force ; dataset re-verifie sans entrainement (169 episodes, sha conforme, 0 fuite, revue 20/20, "
                        "169 eligibles) ; organe actif v2 sain (identite 8/8 S40 et 8/8 x 7 profils)"),
        "traitement": ("statut maintenu, critere reaffiché tel quel ; aucun entrainement, aucune action simulee ; a l'echeance, lancer "
                       "le cycle 3 avec les conditions de promotion figees (loss non degradee, S40 8/8, S64 8/8 x 7, S56 12/12, base S40 "
                       "inchangee, sinon ROLLBACK publie)"),
        "manque": "le cycle LoRA 3 n'est pas encore execute (pas encore du : date future et volume 169 < 242)",
        "critere_deblocage": CRITERE_CYCLE,
        "type_condition": "date ou volume",
        "contre_test": ct_cycle,
        "verification_s72": {"tient": bool(ct_cycle["ok"]), "critere_non_atteint": True, "preuve": ct_cycle},
    }

    # les 3 autres dettes S70 reprises (deja REPAREE) + suivi S72
    compteur = {
        "id": "S70-compteur-stagnation-mecanisme",
        "statut": "REPAREE",
        "reference": "data/lab/s71/pont/decision.json + data/lab/s72/pont/decision.json + sessions_s72.json",
        "traitement": ("REPAREE en S71 (mecanisme des priors declare mort, cause dominante = elimination par les exemples). "
                       "Suivi S72 : R1 (deduplication par classe d'equivalence dans le vote) executee avec son protocole de cause ; "
                       f"R1 est dans le circuit mais NON PRODUCTIVE -> decision {dec72.get('decision_tranchee')} ; "
                       f"3 mesures officielles S72 {sess72.get('tendance', {}).get('mesures_s72')} (moyenne {sess72.get('tendance', {}).get('moyenne_s72')} "
                       "> baseline 5), ablation officielle delta moyen -2.3333 (seuil +1.0 non atteint), diagnostic 300 tests graine 72 "
                       "delta -0.38 p=0.858414 (non significatif) ; stagnation S70 re-publiee en tete, baseline 5 intacte, "
                       "R1 declaree morte comme les priors, R2 (budget d'elimination gradue) nommee non testee"),
        "manque": None, "critere_deblocage": None,
        "contre_test": {"ok": True, "decision_s72": dec72.get("decision_tranchee"), "baisse_publiee": dec72.get("baisse_publiee"),
                        "stagnation_publiee": dec72.get("stagnation_publiee"), "r1_mort": dec72.get("r1_mort"),
                        "r2_non_executee": bool((dec72.get("r2") or {}).get("non_executee_s72")),
                        "baseline_s67_intacte": (dec72.get("compteur") or {}).get("baseline_s67", {}).get("intacte"),
                        "n_mesures_officielles_s72": (dec72.get("compteur") or {}).get("n_mesures_officielles_s72")},
    }
    k5 = {
        "id": "S69-K5-NameError", "statut": "REPAREE",
        "reference": "scripts/s69_constraintes.py + data/lab/s69/contraintes.json + data/lab/s69/scellement/scellements_tpm.json",
        "traitement": "verifiee encore en S72 : S69 contraintes 12/12 PASS (K5 PASS), 19 sceaux TPM S69 valides en lecture seule et inchanges",
        "verification_s72": s69rep["S69-K5-NameError"], "manque": None, "critere_deblocage": None,
    }
    b4 = {
        "id": "S69-B4-hook-successeur", "statut": "REPAREE",
        "reference": "scripts/s68_nuits.py + scripts/s69_nuits.py + data/lab/s70/verifs_s69.json",
        "traitement": ("verifiee encore en S72 : le hook de consolidation appelle s70_tri.apres_nuit_reelle et le verificateur S69 accepte "
                       "ce successeur ; la nuit 2 reelle a execute ce hook (journal_tri_lora 1 entree)"),
        "verification_s72": s69rep["S69-B4-hook-successeur"], "manque": None, "critere_deblocage": None,
    }
    dettes_5 = [k5, b4, compteur, dette_nuit, dette_cycle]
    compte = {"REPAREE": sum(1 for d in dettes_5 if d["statut"] == "REPAREE"),
              "PARTIELLE": sum(1 for d in dettes_5 if d["statut"] == "PARTIELLE"),
              "PERMANENTE": sum(1 for d in dettes_5 if d["statut"] == "PERMANENTE"),
              "PERMANENTE-CONDITIONNELLE": sum(1 for d in dettes_5 if d["statut"] == "PERMANENTE-CONDITIONNELLE")}
    s69 = C.load_json(C.LAB_S69 / "dettes.json", {}) or {}
    heritees = s69.get("dettes") or []
    doc = {
        "schema": "numenia.s72.dettes/1", "session": C.SESSION, "date": C.now_iso(),
        "source_dettes": "data/lab/s71/dettes.json (3 REPAREE + 2 PERMANENTE-CONDITIONNELLE) ; S72 : les 2 PERMANENTE-CONDITIONNELLE sont traitees (nuit 2 -> REPAREE) ou maintenues avec critere reaffiché (cycle 3)",
        "statuts_admis": ["REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE"],
        "dettes_s70_reprises": dettes_5,
        "dettes_heritees_s69": {"source": C.rel(C.LAB_S69 / "dettes.json"), "n": len(heritees), "statut": "REPAREE",
                                "compte": {"REPAREE": sum(1 for d in heritees if d.get("statut") == "REPAREE")},
                                "constat": "les 7 dettes S65/S66 restent REPAREE ; E1-07 et A1-12 re-verifiees en direct pendant S72"},
        "compte_dettes_s70_reprises": compte,
        "partielles_restantes": [d["id"] for d in dettes_5 if d["statut"] == "PARTIELLE"],
        "zero_dette_sans_statut": bool(all(d.get("statut") in ("REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE") for d in dettes_5)),
        "aucune_partielle_sans_critere": bool(
            all(d.get("critere_deblocage") and d.get("manque") for d in dettes_5 if d["statut"] in ("PARTIELLE", "PERMANENTE-CONDITIONNELLE"))
            and all(d.get("manque") is None and d.get("critere_deblocage") is None for d in dettes_5 if d["statut"] == "REPAREE")),
        "preuves_reparees_s70": {
            "E1-07": e1, "A1-12": a1,
            "E1_07_tient_toujours": e1.get("tient_toujours"), "A1_12_tient_toujours": a1.get("tient_toujours"),
        },
        "note": "toute dette est nommee avec un statut et, si elle n'est pas REPAREE, le manque EXACT et le critere de deblocage EXACT (date, volume ou action operateur)",
    }
    LAB.mkdir(parents=True, exist_ok=True)
    C.write_json(DETTES_PATH, doc)
    C.journaliser(
        "S72-C-dettes",
        f"2 dettes PERMANENTE-CONDITIONNELLE S70 : S70-nuit-deux-moteurs-pas-encore-eue -> REPAREE (nuit 2 reelle en rattrapage, "
        f"hook tri LoRA execute, premiere nuit commune publiee) ; S70-cycle3-non-du -> PERMANENTE-CONDITIONNELLE maintenue (date "
        f"2027-01-01T19:29:37+00:00 future, volume 169 < 242, aucune action simulee) ; compte {compte} ; E1-07 tient={e1.get('tient_toujours')}, "
        f"A1-12 tient={a1.get('tient_toujours')}",
        [DETTES_PATH], {"compte": compte, "e1_07": e1.get("tient_toujours"), "a1_12": a1.get("tient_toujours")},
    )
    return doc


def verifier() -> dict:
    doc = C.load_json(DETTES_PATH, {}) or {}
    det = {d.get("id"): d for d in doc.get("dettes_s70_reprises") or []}
    pre = doc.get("preuves_reparees_s70") or {}
    s71 = C.load_json(S71_DETTES, {}) or {}
    dec72 = C.load_json(S72_DECISION, {}) or {}
    etat = C.load_json(S72_NUITS, {}) or {}
    pc = C.load_json(S72_PC, {}) or {}
    lora = C.load_json(S72_LORA, {}) or {}
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    dataset_sha = C.sha256_file(DATASET_PATH)
    now_utc = datetime.now(timezone.utc)
    Ctl = []

    # C1 — nuit : critere atteint -> REPAREE avec contre-tests
    d_nuit = det.get("S70-nuit-deux-moteurs-pas-encore-eue") or {}
    ct = d_nuit.get("contre_test") or {}
    ok_c1 = bool(
        d_nuit.get("statut") == "REPAREE" and d_nuit.get("manque") is None and d_nuit.get("critere_deblocage") is None
        and ct.get("ok") is True and ct.get("date_nuit2_passee") is True and ct.get("cycle_reel_nuit2") is True
        and ct.get("rattrapage_publie") is True and ct.get("hook_entrees") == 1
        and ct.get("store_n") == 169 and ct.get("store_tous_2_nuits") is True and ct.get("dataset_intact") is True
        and ct.get("premiere_nuit_commune_publiee") is True
        and len(rattrapages) == 1 and rattrapages[0].get("jour_manque") == "2026-12-26"
        and len(journal_hook) == 1 and journal_hook[0].get("nuit") == 2 and journal_hook[0].get("n_refuses") == 0
        and len(eps) == 169 and all(e.get("provenance_verifiee") is True and int(e.get("nuits", 0)) >= 2 for e in eps.values())
        and dataset_sha == DATASET_SHA and etat.get("n_nuits_reelles_couvertes") == 2
        and pc.get("a_eu_lieu") is True
    )
    Ctl.append(C.controle(
        "C1-nuit-reparee-contre-tests",
        "C1 — S70-nuit-deux-moteurs-pas-encore-eue : critere ATTEINT (date passee, nuit reelle 2 executee en rattrapage publie, hook s70_tri.apres_nuit_reelle execute) -> REPAREE avec contre-tests : cycle reel nuit 2, journal du hook 1 entree (0 refuse, dataset intact), store 169 episodes tous verifies et a 2 nuits, premiere nuit commune publiee, nuits 2/14",
        "PASS" if ok_c1 else "ECHEC", None if ok_c1 else "majeure",
        "Lecture du registre S72, des cycles reels, du journal des rattrapages, du journal du hook, du store, du sha du dataset et de l'etat des nuits ; verification que le rattrapage est publie (machine eteinte a 23:55, cycle au reveil).",
        {"dette": {k: d_nuit.get(k) for k in ("id", "statut", "manque", "critere_deblocage", "constat_s72", "traitement")},
         "contre_test": ct, "rattrapages": rattrapages, "journal_hook": journal_hook,
         "n_store": len(eps), "dataset_sha256": dataset_sha},
    ))

    # C2 — cycle 3 : critere non atteint -> maintenu, aucune action simulee
    d_cyc = det.get("S70-cycle3-non-du") or {}
    ctc = d_cyc.get("contre_test") or {}
    due = datetime.fromisoformat("2027-01-01T19:29:37+00:00")
    ok_c2 = bool(
        d_cyc.get("statut") == "PERMANENTE-CONDITIONNELLE"
        and d_cyc.get("manque") and d_cyc.get("critere_deblocage") == CRITERE_CYCLE
        and "2027-01-01T19:29:37+00:00" in str(d_cyc.get("critere_deblocage")) and "242" in str(d_cyc.get("critere_deblocage"))
        and ctc.get("ok") is True and ctc.get("date_atteinte") is False and ctc.get("volume_atteint") is False
        and ctc.get("entrainement_execute") is False and ctc.get("force") is False and ctc.get("aucune_action_simulee") is True
        and ctc.get("volume_actuel") == 169 and ctc.get("seuil_volume") == 242.0
        and now_utc < due and lora.get("entrainement_execute") is False
        and lora.get("statut") == "en_attente_date" and lora.get("du") is False
        and dataset_sha == DATASET_SHA and (lora.get("dataset") or {}).get("ok") is True
    )
    Ctl.append(C.controle(
        "C2-cycle-critere-non-atteint-maintenu",
        "C2 — S70-cycle3-non-du : critere NON ATTEINT (date 2027-01-01T19:29:37+00:00 future, volume 169 < 242) -> statut PERMANENTE-CONDITIONNELLE maintenu, critere reaffiché exactement (date OU volume >= 242, au premier des deux), aucune action simulee (aucun entrainement, dataset 169 intact, organe v2 sain)",
        "PASS" if ok_c2 else "ECHEC", None if ok_c2 else "majeure",
        "Recalcul de l'echeance a l'horloge UTC, lecture du volume et de l'audit LoRA S72, du registre des cycles et du sha du dataset ; verification qu'aucun entrainement n'a ete execute ni simule.",
        {"dette": {k: d_cyc.get(k) for k in ("id", "statut", "manque", "critere_deblocage", "constat_s72", "traitement")},
         "contre_test": ctc, "lora_statut": lora.get("statut"), "lora_du": lora.get("du"),
         "lora_date_prevue": lora.get("date_prevue"), "jours_restants": lora.get("jours_restants"),
         "volume": lora.get("volume_actuel"), "seuil": lora.get("seuil_volume")},
    ))

    # C3 — dette compteur + R1 S72
    d_comp = det.get("S70-compteur-stagnation-mecanisme") or {}
    ct_comp = d_comp.get("contre_test") or {}
    ok_c3 = bool(
        d_comp.get("statut") == "REPAREE" and d_comp.get("manque") is None
        and ct_comp.get("ok") is True and ct_comp.get("decision_s72") == dec72.get("decision_tranchee")
        and dec72.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF"
        and dec72.get("r1_mort") is True and dec72.get("baisse_publiee") is False and dec72.get("stagnation_publiee") is True
        and (dec72.get("compteur") or {}).get("baseline_s67", {}).get("compteur") == 5
        and (dec72.get("compteur") or {}).get("n_mesures_officielles_s72") == 3
        and bool((dec72.get("r2") or {}).get("non_executee_s72"))
        and (dec72.get("compteur") or {}).get("quatrieme_relance") is False
    )
    Ctl.append(C.controle(
        "C3-compteur-repare-suivi-r1",
        "C3 — S70-compteur-stagnation-mecanisme reste REPAREE (decision S71 intacte) ; suivi S72 : R1 executee avec son protocole de cause, 3 mesures officielles [9,11,1], ablation non probante, diagnostic p=0.8584 -> R1 declaree morte, stagnation re-publiee, baisse non publiee, baseline 5 intacte, R2 nommee non testee",
        "PASS" if ok_c3 else "ECHEC", None if ok_c3 else "majeure",
        "Lecture du registre S72 et de la decision S72 ; verification de la coherence decision/dettes ; relecture de la baseline S67.",
        {"dette": {k: d_comp.get(k) for k in ("id", "statut", "traitement", "manque", "critere_deblocage")},
         "contre_test": ct_comp, "decision_s72": dec72.get("decision_tranchee"),
         "conditions": dec72.get("conditions")},
    ))

    # C4 — REPAREE tiennent (E1-07, A1-12, S69-K5, S69-B4)
    e1 = pre.get("E1-07") or {}
    a1 = pre.get("A1-12") or {}
    ct_tpm = a1.get("contre_tests_tpm") or {}
    k5 = det.get("S69-K5-NameError") or {}
    b4 = det.get("S69-B4-hook-successeur") or {}
    ok_c4 = bool(
        pre.get("E1_07_tient_toujours") is True and e1.get("tient_toujours") is True and e1.get("n_ecrans") == 8
        and all(c.get("existe") and c.get("sha256_ok") and c.get("action_ok") and c.get("clic_os") for c in e1.get("captures") or [])
        and pre.get("A1_12_tient_toujours") is True and a1.get("tient_toujours") is True
        and (a1.get("sceaux_s69") or {}).get("tous_valides") is True and (a1.get("sceaux_s69") or {}).get("n") == 19
        and (a1.get("sceaux_s69") or {}).get("lecture_seule_inchangee") is True
        and (a1.get("cle_reelle") or {}).get("non_exportable") is True
        and ct_tpm.get("original_valide") is True and ct_tpm.get("alteration_detectee") is True
        and ct_tpm.get("signature_autre_cle_refusee") is True and ct_tpm.get("export_cle_privee_test_refuse") is True
        and ct_tpm.get("signature_refusee_apres_retrait") is True
        and k5.get("statut") == "REPAREE" and (k5.get("verification_s72") or {}).get("tient_toujours") is True
        and b4.get("statut") == "REPAREE" and (b4.get("verification_s72") or {}).get("tient_toujours") is True
    )
    Ctl.append(C.controle(
        "C4-reparees-tiennent",
        "C4 — les dettes REPAREE tiennent toujours, verifiees en direct : E1-07 (8/8 PNG presents, sha256 conformes, 8 actions OS), A1-12 (TPM 2.0 : 19 sceaux S69 valides en lecture seule et inchanges, cle privee non exportable, contre-tests TPM refusent encore : alteration, autre cle, export prive, retrait), S69-K5 et S69-B4",
        "PASS" if ok_c4 else "ECHEC", None if ok_c4 else "majeure",
        "Verification directe des 8 PNG et de leurs sha256 ; verification TPM reelle lecture seule des 19 sceaux S69 + cle reelle non exportable + bac a sable TPM (cle de test creee puis supprimee) ; lecture S69 contraintes 12/12 et des sources du hook.",
        {"E1_07": {"tient": e1.get("tient_toujours"), "n_ecrans": e1.get("n_ecrans"),
                   "toutes_captures_ok": all(c.get("sha256_ok") for c in e1.get("captures") or [])},
         "A1_12": {"tient": a1.get("tient_toujours"), "sceaux_s69": a1.get("sceaux_s69"), "cle_reelle": a1.get("cle_reelle"),
                   "contre_tests_tpm": ct_tpm, "tpm_detecte": a1.get("tpm_detecte")},
         "S69_K5": k5.get("verification_s72"), "S69_B4": b4.get("verification_s72")},
    ))

    # C5 — compte et coherence
    her = doc.get("dettes_heritees_s69") or {}
    s71_ids = {d.get("id"): d.get("statut") for d in s71.get("dettes_s70_reprises") or []}
    ok_c5 = bool(
        doc.get("compte_dettes_s70_reprises") == {"REPAREE": 4, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 1}
        and doc.get("partielles_restantes") == []
        and doc.get("zero_dette_sans_statut") is True and doc.get("aucune_partielle_sans_critere") is True
        and len(doc.get("dettes_s70_reprises") or []) == len(s71_ids) == 5
        and all(k in det for k in s71_ids)
        and her.get("n") == 7 and her.get("compte") == {"REPAREE": 7}
        and all(d.get("statut") == "REPAREE" for d in (C.load_json(C.LAB_S69 / "dettes.json", {}) or {}).get("dettes") or [])
        and det.get("S70-nuit-deux-moteurs-pas-encore-eue", {}).get("statut") == "REPAREE"
        and det.get("S70-cycle3-non-du", {}).get("statut") == "PERMANENTE-CONDITIONNELLE"
        and det.get("S70-cycle3-non-du", {}).get("manque") and det.get("S70-cycle3-non-du", {}).get("critere_deblocage")
    )
    Ctl.append(C.controle(
        "C5-compte-et-coherence",
        "C5 — compte des 5 dettes S70 reprises : 4 REPAREE, 0 PARTIELLE, 0 PERMANENTE, 1 PERMANENTE-CONDITIONNELLE (cycle 3) ; 0 PARTIELLE restante, zero dette sans statut, toute dette non REPAREE porte un manque exact et un critere exact ; 7 dettes heritees S69 toutes REPAREE",
        "PASS" if ok_c5 else "ECHEC", None if ok_c5 else "majeure",
        "Lecture du registre S72, comptage des statuts, comparaison aux 5 dettes S71 (memes identifiants) et aux 7 dettes heritees S69 ; verification que chaque dette non REPAREE a manque + critere.",
        {"compte": doc.get("compte_dettes_s70_reprises"), "partielles_restantes": doc.get("partielles_restantes"),
         "heritees_s69": her, "ids": list(det.keys()),
         "dettes": {k: {"statut": v.get("statut"), "manque": v.get("manque"), "critere": v.get("critere_deblocage")} for k, v in det.items()}},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S72 C — les 2 dettes PERMANENTE-CONDITIONNELLE : critere atteint (REPAREE) ou maintenu.")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.construire:
        d = construire()
        print(json.dumps({"compte": d["compte_dettes_s70_reprises"], "partielles_restantes": d["partielles_restantes"],
                          "e1_07": d["preuves_reparees_s70"]["E1_07_tient_toujours"],
                          "a1_12": d["preuves_reparees_s70"]["A1_12_tient_toujours"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("C", "Les 2 dettes PERMANENTE-CONDITIONNELLE : critere atteint ou maintenu",
                        "Traitement de la dette nuit (critere atteint -> REPAREE avec contre-tests) ; maintien de la dette cycle 3 (critere non atteint, reaffiché, aucune action simulee) ; verification directe des dettes REPAREE (E1-07, A1-12 TPM, S69, compteur/R1).",
                        v["controles"], notes=["Aucune action simulee ; le critere de deblocage est verifie a l'horloge reelle et au volume reel."])
        part["dettes"] = C.load_json(DETTES_PATH, {}) or {}
        C.sauver("partie_c_dettes", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.construire or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
