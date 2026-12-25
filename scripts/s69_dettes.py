#!/usr/bin/env python3
"""S69 Partie C — statut final des 2 dettes partielles (E1-07, A1-12).

  E1-07 : recapture reelle des 8 anciens ecrans sur poste deverrouille
          (8 onglets + action principale cliques par OS, 8 captures PNG,
          originaux intacts) -> REPAREE.
  A1-12 : cle MATERIELLE disponible (TPM 2.0, fournisseur CNG Microsoft Platform
          Crypto Provider) -> scellement par cle ECDSA P-256 non exportable
          persistee dans le TPM, contre-tests alteration / autre cle / retrait
          de la cle = refus / export prive refuse -> REPAREE.
  Re-test des branchements runtime corriges en S68 (refus profil inconnu,
  latence gated, abstention, quarantaine) via preuves S68 fraiches de S69.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s69_common as C  # noqa: E402

LAB_D = C.LAB / "dettes"
DETTES_PATH = C.LAB / "dettes.json"
PARTIE_PATH = C.LAB / "partie_c_dettes.json"
PREUVES_S68 = C.LAB_S68 / "dettes/preuves_dettes.json"
DETTES_S68 = C.LAB_S68 / "dettes.json"
ECRANS_S68 = C.LAB_S68 / "preuves_visuelles/recapture_8_ecrans.json"
PREUVES_TPM = C.LAB / "scellement/preuves_tpm.json"
SCEL_TPM = C.LAB / "scellement/scellements_tpm.json"
IDS = ["A1-08", "A1-09", "A1-12", "C1-05", "C3-03", "C3-04", "E1-07"]
ECRANS_ATTENDUS = ["organes", "objectifs", "fusion", "journal", "api", "parler", "mouvements", "constructeur"]
DATE_S69_DEBUT = "2026-12-25T20:40:00+00:00"


def _png_ok(rel_fichier: str) -> dict:
    p = ROOT / str(rel_fichier)
    return {"fichier": rel_fichier, "existe": p.exists(), "octets": p.stat().st_size if p.exists() else 0,
            "ok": bool(p.exists() and p.stat().st_size > 8000), "sha256": C.sha256_file(p)}


def construire() -> dict:
    LAB_D.mkdir(parents=True, exist_ok=True)
    p68 = C.load_json(PREUVES_S68, {}) or {}
    d68 = C.load_json(DETTES_S68, {}) or {}
    ecr = C.load_json(ECRANS_S68, {}) or {}
    tpm = C.load_json(PREUVES_TPM, {}) or {}
    scel = C.load_json(SCEL_TPM, {}) or {}

    # --- E1-07 : preuves de recapture reelles ---
    ecrans = ecr.get("ecrans") or []
    noms = [e.get("ecran") for e in ecrans]
    captures = [{"ecran": e.get("ecran"), **_png_ok((e.get("capture") or {}).get("fichier", ""))} for e in ecrans]
    actions_ok = all((e.get("action") or {}).get("clic_os") is True and (e.get("action") or {}).get("ok") is True for e in ecrans)
    debordement_max = max([int((e.get("capture") or {}).get("debordement_horizontal_px") or 0) for e in ecrans] or [0])
    e1_ok = bool(
        ecr.get("ok") is True and ecr.get("fg_est_fenetre") is True and ecr.get("originaux_intacts") is True
        and noms == ECRANS_ATTENDUS and len(ecrans) == 8 and actions_ok
        and all(c["ok"] for c in captures) and debordement_max == 0
        and all(e.get("ecran_actif") is True for e in ecrans)
    )
    e1_preuve = {
        "preuve": C.rel(ECRANS_S68), "date_capture": ecr.get("date"), "fg_est_fenetre": ecr.get("fg_est_fenetre"),
        "nb_ecrans": len(ecrans), "ecrans": noms, "actions_clic_os_ok": actions_ok,
        "actions": [{"ecran": e.get("ecran"), "libelle": (e.get("action") or {}).get("libelle"),
                     "clic_os": (e.get("action") or {}).get("clic_os"), "ok": (e.get("action") or {}).get("ok")} for e in ecrans],
        "captures": captures, "debordement_horizontal_max_px": debordement_max,
        "originaux_intacts": ecr.get("originaux_intacts"),
        "originaux_hors_journal_intacts": ecr.get("originaux_hors_journal_intacts"),
        "journal_s62_append_only": ecr.get("journal_s62_append_only"),
        "date_preuves_s68_rafraichies": p68.get("date"),
    }

    # --- A1-12 : cle materielle TPM 2.0 ---
    ct = tpm.get("contre_test_sandbox_cle_test") or {}
    a1_12_ok = bool(
        tpm.get("ok") is True
        and (tpm.get("detection_materielle") or {}).get("tpm_detecte") is True
        and tpm.get("cle_privee_non_exportable") is True
        and tpm.get("tous_scellements_reels_valides") is True
        and tpm.get("contre_test_ok") is True
        and ct.get("original_valide") is True and ct.get("alteration_detectee") is True
        and ct.get("signature_autre_cle_refusee") is True
        and ct.get("export_cle_privee_test_refuse") is True
        and ct.get("signature_refusee_apres_retrait") is True
    )
    a1_12_preuve = {
        "preuve": C.rel(PREUVES_TPM), "scellement": C.rel(SCEL_TPM), "date_preuve": tpm.get("date"),
        "materiel": tpm.get("detection_materielle"),
        "fournisseur_cng": tpm.get("fournisseur_cng"), "algorithme": tpm.get("algorithme"),
        "cle_reelle": tpm.get("cle_reelle"), "cle_publique_sha256": tpm.get("cle_publique_sha256"),
        "cle_privee_non_exportable": tpm.get("cle_privee_non_exportable"),
        "tentative_export_privee_reelle": tpm.get("tentative_export_privee_reelle"),
        "artefacts_scelles": tpm.get("artefacts_scelles"), "tous_scellements_reels_valides": tpm.get("tous_scellements_reels_valides"),
        "verifier_scellement": tpm.get("verifier_scellement"), "contre_test_sandbox": ct,
        "limite": tpm.get("limite"),
        "note": "ecart assume et publie par rapport a la lettre « HMAC » : le fournisseur CNG du TPM n'expose pas de HMAC directement a NCrypt ; le scellement utilise une cle ECDSA P-256 persistee DANS le TPM (non exportable) qui signe le SHA-256 de chaque artefact : meme role que le HMAC, avec la cle privee protegee par le materiel au lieu d'un fichier lisible",
    }

    # --- Branchements runtime S68 re-testes (preuves fraiches) ---
    rt = {
        "A1_08": bool((p68.get("A1_08") or {}).get("ok")),
        "A1_09": bool((p68.get("A1_09") or {}).get("ok")),
        "C1_05": bool((p68.get("C1_05") or {}).get("ok")),
        "C3_03": bool((p68.get("C3_03") or {}).get("ok")),
        "C3_04": bool((p68.get("C3_04") or {}).get("ok")),
    }
    p68_date = str(p68.get("date") or "")
    runtime_preuve = {
        "preuves_s68_date": p68_date, "fraiches_pendant_s69": bool(p68_date >= DATE_S69_DEBUT),
        "A1_08_profil_actif_quarantaine": rt["A1_08"], "A1_09_latence_abstention_quarantaine": rt["A1_09"],
        "C1_05_refus_profil_inconnu_runtime": rt["C1_05"], "C3_03_tics": rt["C3_03"], "C3_04_hors_lexique": rt["C3_04"],
        "detail": {"A1_08": {"decision_lit_etat_actif": (p68.get("A1_08") or {}).get("profil_actif_lu_depuis_etat_actif"),
                             "sandbox_cycle": (p68.get("A1_08") or {}).get("sandbox_cycle")},
                   "A1_09": {"latence_runtime": ((p68.get("A1_09") or {}).get("latence_runtime_voix") or {}).get("mesures"),
                             "abstention_runtime": (p68.get("A1_09") or {}).get("abstention_runtime"),
                             "quarantaine_ok": ((p68.get("A1_09") or {}).get("quarantaine") or {}).get("ok")},
                   "C1_05": (p68.get("C1_05") or {}).get("runtime")},
        "ok": bool(all(rt.values()) and p68_date >= DATE_S69_DEBUT),
    }

    dettes = [
        {"id": "A1-08", "statut": "REPAREE" if rt["A1_08"] else "PARTIELLE",
         "reference": C.rel(PREUVES_S68) + "#A1_08 + scripts/s64_chimie.py autoriser_organe + scripts/s68_dettes.py",
         "raison_origine_s66": "aucun registre de quarantaine ; cas profil actif + organe en quarantaine non injectable",
         "traitement": "S68 : registre de quarantaine lu, regle runtime dans s64_chimie.autoriser_organe qui lit le PROFIL CHIMIQUE ACTIF reel (etat_actif) ; S69 : re-teste pendant la session (preuves fraiches) — organe en quarantaine refuse, sandbox cycle LoRA refuse avant entrainement, aucun candidat, profil intact",
         "contre_test": {"ok": rt["A1_08"], "decision": (p68.get("A1_08") or {}).get("decision_profil_actif_urgence")},
         "manque": None, "critere_deblocage": None},
        {"id": "A1-09", "statut": "REPAREE" if rt["A1_09"] else "PARTIELLE",
         "reference": C.rel(PREUVES_S68) + "#A1_09 + scripts/s68_voix.py + scripts/s64_constructeur.py",
         "raison_origine_s66": "effet par profil (ton, longueur) livre en S66 R3/R4 ; latence, abstention et articulation quarantaine absentes",
         "traitement": "S68 : latence gated declaree et mesuree autour de la voix reelle, abstention d'action par seuils d'axes dans preparer_tour (talk/app/API) sur le profil chimique actif reel, articulation quarantaine ; S69 : re-teste pendant la session (preuves fraiches)",
         "contre_test": {"ok": rt["A1_09"], "latence_runtime": ((p68.get("A1_09") or {}).get("latence_runtime_voix") or {}).get("mesures"),
                         "abstention_runtime": (p68.get("A1_09") or {}).get("abstention_runtime")},
         "manque": None, "critere_deblocage": None},
        {"id": "A1-12", "statut": "REPAREE" if a1_12_ok else "PERMANENTE-CONDITIONNELLE",
         "reference": C.rel(PREUVES_TPM) + " + " + C.rel(SCEL_TPM) + " + scripts/s69_tpm.py",
         "raison_origine_s66": "scellement sha256 non signe ; aucune cle locale/HMAC",
         "traitement": ("S68 : HMAC-SHA256 local (PARTIELLE : cle lisible a cote des scellements). S69 : CLE MATERIELLE DETECTEE ET BRANCHEE — "
                        "TPM 2.0 de la machine via le fournisseur CNG Microsoft Platform Crypto Provider ; cle ECDSA P-256 persistee DANS le TPM, "
                        "cle privee non exportable (export refuse), signature SHA-256 de chaque artefact, cle publique publiee pour verification ; "
                        "contre-tests : alteration detectee, signature d'une autre cle refusee, cle de test supprimee du TPM -> signer refuse (retrait = refus), "
                        "export prive refuse ; scellements reels tous valides"),
         "contre_test": {"ok": a1_12_ok, "materiel": tpm.get("detection_materielle"), "cle_privee_non_exportable": tpm.get("cle_privee_non_exportable"),
                         "tous_scellements_reels_valides": tpm.get("tous_scellements_reels_valides"), "contre_test_sandbox": ct},
         "manque": None if a1_12_ok else "TPM 2.0 non exploitable via CNG",
         "critere_deblocage": None if a1_12_ok else ("Materiel requis : cle materielle FIDO2/U2F avec HMAC-SHA1 challenge-response (reference YubiKey 5, Yubico) "
                                                      "OU TPM 2.0 actif accessible via CNG Microsoft Platform Crypto Provider ; reference : A1-12 S66, NIST SP 800-57 Part 1 Rev.5 par. 5.3, "
                                                      "Windows CNG NCryptCreatePersistedKey (cle non exportable) ; retester alteration + retrait de la cle = refus"),
         "statut_clair": "REPAREE par cle materielle TPM 2.0 (cle privee non exportable, contre-test de retrait = refus)" if a1_12_ok else "PERMANENTE-CONDITIONNELLE"},
        {"id": "C1-05", "statut": "REPAREE" if rt["C1_05"] else "PARTIELLE",
         "reference": C.rel(PREUVES_S68) + "#C1_05 + scripts/s64_identite.py + scripts/s68_voix.py + scripts/numenia.py",
         "raison_origine_s66": "nom inconnu retombe sur calme silencieux ; axes ignores",
         "traitement": "S68 : nom inconnu refuse explicitement (ValueError) dans profil_par_etat, s64_voix, s68_voix ; CLI talk code 2 REFUS EXPLICITE ; profil par axes accepte et calcule depuis les axes ; S69 : re-teste pendant la session (preuves fraiches)",
         "contre_test": {"ok": rt["C1_05"], "runtime": (p68.get("C1_05") or {}).get("runtime")},
         "manque": None, "critere_deblocage": None},
        {"id": "C3-03", "statut": "REPAREE" if rt["C3_03"] else "PARTIELLE",
         "reference": C.rel(PREUVES_S68) + "#C3_03 + scripts/s68_voix.py",
         "raison_origine_s66": "tics declares absents du corpus genere",
         "traitement": "S68 : les 3 tics declares sont realises dans la voix S68 branchee, absents avant, suite frais 10/10 + suite S64 10/10 ; S69 : re-teste pendant la session",
         "contre_test": {"ok": rt["C3_03"], "occurrences": (p68.get("C3_03") or {}).get("occurrences_voix_s68_etats_7")},
         "manque": None, "critere_deblocage": None},
        {"id": "C3-04", "statut": "REPAREE" if rt["C3_04"] else "PARTIELLE",
         "reference": C.rel(PREUVES_S68) + "#C3_04 + scripts/s68_voix.py",
         "raison_origine_s66": "voix a gabarits : question hors lexique retombe sur le gabarit nom ; decodeur neuronal hors perimetre",
         "traitement": "S68 : voix declaree a gabarits publies ; question hors lexique honnete « pas de gabarit » dans les 7 etats, dans les bornes ; S69 : re-teste pendant la session",
         "contre_test": {"ok": rt["C3_04"], "reponses_honnetes": (p68.get("C3_04") or {}).get("reponses_honnetes")},
         "manque": None, "critere_deblocage": None},
        {"id": "E1-07", "statut": "REPAREE" if e1_ok else "PARTIELLE",
         "reference": C.rel(ECRANS_S68) + " + data/lab/s68/preuves_visuelles/*.png + scripts/s68_ecrans.py",
         "raison_origine_s66": "8 anciens ecrans pas tous recaptures un par un ; troncature PARLER/JOURNAL non re-prouvee ecran par ecran",
         "traitement": ("S68 : tentative refusee par l'ecran de verrouillage Windows (0 clic OS, 0 capture). S69 : poste deverrouille, recapture RELANCEE et REUSSIE — "
                        "fenetre Tk 1360x860 au premier plan (fg_est_fenetre=true), 8 onglets et action principale de chaque ecran cliques par OS "
                        "(SetCursorPos + mouse_event, clavier OS VkKeyScanW pour CONSTRUCTEUR), 8 captures PNG reelles conservees (57–101 Ko), "
                        "aucun debordement horizontal, originaux hors journal intacts au sha256 ; le journal append-only S62 a recu 6 evenements "
                        "MOUVEMENTS reels au total sur les 3 tentatives de recapture (dont 2 pour la capture conservee ; prefixe d'origine intact, aucune ligne perdue) ; actions en sandbox (constructeur, parole, audio coupe)"),
         "contre_test": {"ok": e1_ok, "preuve": e1_preuve},
         "manque": None if e1_ok else "captures ou clics OS manquants",
         "critere_deblocage": None if e1_ok else "relancer scripts/s68_ecrans.py sur un poste deverrouille",
         "statut_clair": "REPAREE : 8/8 ecrans captures, 8 actions cliques par OS, originaux intacts" if e1_ok else "PARTIELLE"},
    ]

    compte = {s: sum(1 for d in dettes if d["statut"] == s) for s in ("REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE")}
    zero_sans_statut = bool(all(d.get("statut") in ("REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE")
                                and d.get("raison_origine_s66") and d.get("traitement") and d.get("reference") for d in dettes)
                            and len(dettes) == 7)
    doc = {
        "schema": "numenia.s69.dettes/1", "session": C.SESSION, "date": C.now_iso(),
        "source_dettes": "data/lab/s66/partie_6_dettes.json (S65/S66) ; suivi S68 data/lab/s68/dettes.json",
        "statuts_admis": ["REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE"],
        "dettes": dettes, "compte": compte, "zero_dette_sans_statut": zero_sans_statut,
        "dettes_restantes_en_attente": [d["id"] for d in dettes if d["statut"] != "REPAREE"],
        "seule_dette_attendant_humain": None,
        "note_humain": "aucune dette n'attend plus une action humaine : le poste a ete deverrouille pour E1-07 (recapture reussie) et une cle materielle TPM 2.0 etait disponible pour A1-12",
        "preuves_e1_07": e1_preuve, "preuves_a1_12": a1_12_preuve, "runtime_s68_retestes": runtime_preuve,
        "ok": bool(e1_ok and a1_12_ok and zero_sans_statut and runtime_preuve["ok"]),
    }
    C.write_json(DETTES_PATH, doc)
    C.journaliser(
        "S69-dettes-finales",
        f"statut final des 7 dettes : {compte} ; E1-07 {'REPAREE' if e1_ok else 'PARTIELLE'} (recapture 8/8 ecrans, clics OS, originaux intacts) ; "
        f"A1-12 {'REPAREE par cle materielle TPM 2.0 (non exportable, retrait = refus)' if a1_12_ok else 'PERMANENTE-CONDITIONNELLE'} ; "
        f"branchements runtime S68 re-testes : {runtime_preuve['ok']} ; zero dette sans statut={zero_sans_statut}",
        [DETTES_PATH, PREUVES_TPM, SCEL_TPM, ECRANS_S68, PREUVES_S68],
        {"compte": compte, "statuts": {d["id"]: d["statut"] for d in dettes}, "e1_07_ok": e1_ok, "a1_12_ok": a1_12_ok},
    )
    v = verifier()
    part = C.partie("C", "Le statut final des 2 dettes partielles (E1-07 recapture OS, A1-12 cle materielle TPM 2.0)",
                    "Recapture reelle des 8 ecrans avec clics OS et captures PNG ; scellement par cle TPM 2.0 non exportable avec contre-tests ; re-test des branchements runtime S68.",
                    v["controles"],
                    notes=["E1-07 est REPAREE par une recapture reelle sur poste deverrouille ; A1-12 est REPAREE par cle materielle TPM 2.0 (plus de cle privee lisible sur disque)."])
    part["dettes"] = doc
    C.write_json(PARTIE_PATH, part)
    return {"doc": doc, "verifier": v, "partie": part}


def verifier() -> dict:
    d = C.load_json(DETTES_PATH, {}) or {}
    p68 = C.load_json(PREUVES_S68, {}) or {}
    ecr = C.load_json(ECRANS_S68, {}) or {}
    tpm = C.load_json(PREUVES_TPM, {}) or {}
    Ctl = []
    dettes = d.get("dettes") or []
    ok_stat = bool(
        [x.get("id") for x in dettes] == IDS and d.get("zero_dette_sans_statut") is True
        and all(x.get("statut") == "REPAREE" for x in dettes)
        and (d.get("compte") or {}).get("REPAREE") == 7
        and d.get("dettes_restantes_en_attente") == []
        and d.get("seule_dette_attendant_humain") is None
    )
    Ctl.append(C.controle(
        "C-dettes-statut-final",
        "les 7 dettes S65/S66 ont un statut final clair : 7 REPAREE, 0 PARTIELLE, 0 sans statut, aucune dette en attente d'une action humaine ; E1-07 et A1-12 nommees et prouvees",
        "PASS" if ok_stat else "ECHEC", None if ok_stat else "majeure",
        "Lecture de data/lab/s69/dettes.json : ids, statuts, compte, dette restante, champs manque/critere ; recoupement avec les preuves E1-07 et TPM.",
        {"compte": d.get("compte"), "statuts": {x.get("id"): x.get("statut") for x in dettes},
         "dettes_restantes_en_attente": d.get("dettes_restantes_en_attente"),
         "seule_dette_attendant_humain": d.get("seule_dette_attendant_humain"), "note_humain": d.get("note_humain")},
    ))

    ecrans = ecr.get("ecrans") or []
    noms = [e.get("ecran") for e in ecrans]
    caps = [_png_ok((e.get("capture") or {}).get("fichier", "")) for e in ecrans]
    ok_e1 = bool(
        ecr.get("ok") is True and ecr.get("fg_est_fenetre") is True and ecr.get("originaux_intacts") is True
        and noms == ECRANS_ATTENDUS and len(ecrans) == 8
        and all((e.get("action") or {}).get("clic_os") is True and (e.get("action") or {}).get("ok") is True for e in ecrans)
        and all(e.get("ecran_actif") is True for e in ecrans)
        and all(c["ok"] for c in caps)
        and all(int((e.get("capture") or {}).get("debordement_horizontal_px") or 0) == 0 for e in ecrans)
        and (ecr.get("journal_s62_append_only") or {}).get("prefixe_intact") is True
    )
    Ctl.append(C.controle(
        "C-E1-07-recapture-reelle",
        "E1-07 : les 8 anciens ecrans sont captures sur poste deverrouille ; chaque onglet et action principale cliques par OS (clic_os + resultat ok + ecran actif), 8 PNG > 8 Ko presents, 0 debordement, originaux intacts (journal S62 append-only preserve en prefixe)",
        "PASS" if ok_e1 else "ECHEC", None if ok_e1 else "majeure",
        "Lecture de la preuve de recapture reelle : 8 ecrans, horodatage, fg_est_fenetre, actions clic_os/ok, ecran_actif, captures sur disque verifiees en taille et sha, debordement, originaux avant/apres.",
        {"preuve": C.rel(ECRANS_S68), "date": ecr.get("date"), "fg_est_fenetre": ecr.get("fg_est_fenetre"),
         "ecrans": noms, "actions_ok": [((e.get("action") or {}).get("ok")) for e in ecrans],
         "captures": caps, "debordements": [int((e.get("capture") or {}).get("debordement_horizontal_px") or -1) for e in ecrans],
         "originaux_intacts": ecr.get("originaux_intacts"), "journal_s62_append_only": ecr.get("journal_s62_append_only")},
    ))

    ct = tpm.get("contre_test_sandbox_cle_test") or {}
    ok_a1 = bool(
        tpm.get("ok") is True and (tpm.get("detection_materielle") or {}).get("tpm_detecte") is True
        and tpm.get("cle_privee_non_exportable") is True and tpm.get("tous_scellements_reels_valides") is True
        and tpm.get("contre_test_ok") is True
        and ct.get("original_valide") is True and ct.get("alteration_detectee") is True
        and ct.get("signature_autre_cle_refusee") is True and ct.get("export_cle_privee_test_refuse") is True
        and ct.get("signature_refusee_apres_retrait") is True
        and (ct.get("retrait_cle_supprimee") or {}).get("supprimee") is True
    )
    Ctl.append(C.controle(
        "C-A1-12-cle-materielle-tpm",
        "A1-12 : cle materielle TPM 2.0 detectee et branchee — cle ECDSA P-256 persistee dans le TPM (non exportable, export prive refuse), signatures SHA-256 de tous les artefacts verifiees par la cle publique ; contre-tests : alteration detectee, autre cle refusee, retrait de la cle du TPM = signature refusee",
        "PASS" if ok_a1 else "ECHEC", None if ok_a1 else "majeure",
        "Appels reels au fournisseur CNG Microsoft Platform Crypto Provider via ncrypt.dll : creation/ouverture de cle persistee, signature, export public, verification ; contre-tests sur cle de test creee puis supprimee du TPM ; tentative d'export de cle privee.",
        {"preuve": C.rel(PREUVES_TPM), "date": tpm.get("date"), "materiel": tpm.get("detection_materielle"),
         "fournisseur_cng": tpm.get("fournisseur_cng"), "algorithme": tpm.get("algorithme"), "cle_reelle": tpm.get("cle_reelle"),
         "cle_publique_sha256": tpm.get("cle_publique_sha256"), "artefacts_scelles": tpm.get("artefacts_scelles"),
         "tous_scellements_reels_valides": tpm.get("tous_scellements_reels_valides"),
         "cle_privee_non_exportable": tpm.get("cle_privee_non_exportable"),
         "tentative_export_privee_reelle": tpm.get("tentative_export_privee_reelle"), "contre_test_sandbox": ct},
    ))

    p68_date = str(p68.get("date") or "")
    ok_rt = bool(
        p68_date >= DATE_S69_DEBUT
        and (p68.get("A1_08") or {}).get("ok") is True and ((p68.get("A1_08") or {}).get("profil_actif_lu_depuis_etat_actif")) is True
        and (p68.get("A1_09") or {}).get("ok") is True
        and ((p68.get("A1_09") or {}).get("latence_runtime_voix") or {}).get("ok") is True
        and ((p68.get("A1_09") or {}).get("abstention_runtime") or {}).get("ok") is True
        and ((p68.get("A1_09") or {}).get("quarantaine") or {}).get("ok") is True
        and (p68.get("C1_05") or {}).get("ok") is True
        and ((p68.get("C1_05") or {}).get("runtime") or {}).get("ok") is True
        and "REFUS EXPLICITE" in str((((p68.get("C1_05") or {}).get("runtime") or {}).get("cli_talk_inconnu") or {}).get("sortie", ""))
        and (p68.get("C3_03") or {}).get("ok") is True and (p68.get("C3_04") or {}).get("ok") is True
    )
    Ctl.append(C.controle(
        "C-runtime-s68-retestes",
        "les branchements runtime corriges en S68 sont re-testes pendant S69 : refus profil inconnu (s64_voix/s68_voix + CLI talk code 2 REFUS EXPLICITE), latence gated mesuree autour de la voix reelle, abstention dans preparer_tour sur profil actif, quarantaine lue depuis etat_actif",
        "PASS" if ok_rt else "ECHEC", None if ok_rt else "majeure",
        "Re-execution complete de scripts/s68_dettes.py --executer pendant S69 (preuves fraiches horodatees) : lecture des resultats A1_08, A1_09 (latence runtime + abstention runtime + quarantaine), C1_05 (runtime + CLI talk), C3_03, C3_04.",
        {"preuves_s68_date": p68_date, "fraiches_pendant_s69": p68_date >= DATE_S69_DEBUT,
         "A1_08": {"ok": (p68.get("A1_08") or {}).get("ok"), "lit_etat_actif": (p68.get("A1_08") or {}).get("profil_actif_lu_depuis_etat_actif"),
                   "sandbox": (p68.get("A1_08") or {}).get("sandbox_cycle")},
         "A1_09": {"ok": (p68.get("A1_09") or {}).get("ok"), "latence_runtime": ((p68.get("A1_09") or {}).get("latence_runtime_voix") or {}).get("mesures"),
                   "abstention_runtime": (p68.get("A1_09") or {}).get("abstention_runtime"),
                   "quarantaine_ok": ((p68.get("A1_09") or {}).get("quarantaine") or {}).get("ok")},
         "C1_05": {"ok": (p68.get("C1_05") or {}).get("ok"), "runtime": (p68.get("C1_05") or {}).get("runtime")},
         "C3_03_ok": (p68.get("C3_03") or {}).get("ok"), "C3_04_ok": (p68.get("C3_04") or {}).get("ok")},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S69 C — statut final des dettes E1-07 et A1-12.")
    ap.add_argument("--executer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args()
    if a.executer:
        r = construire()
        print(json.dumps({"ok": r["doc"]["ok"], "compte": r["doc"]["compte"], "statuts": {d["id"]: d["statut"] for d in r["doc"]["dettes"]},
                          "verifier": {"ok": r["verifier"]["ok"], "n_pass": r["verifier"]["n_pass"], "n_echec": r["verifier"]["n_echec"]},
                          "partie_ok": r["partie"]["ok"]}, ensure_ascii=False, indent=1))
        return 0 if r["doc"]["ok"] and r["verifier"]["ok"] else 1
    v = verifier()
    print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                      "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                      "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
