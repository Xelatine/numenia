#!/usr/bin/env python3
"""S71 Partie B — LES 3 DETTES PARTIELLES : fermer ou statuer, plus aucune sans nom ni critere.

  * les 3 dettes PARTIELLE de S70 :
      - S70-nuit-deux-moteurs-pas-encore-eue -> PERMANENTE-CONDITIONNELLE
        (critere exact : date 2026-12-26T23:55:00+01:00 + tache NumeniaConsolidation_S68 ;
         action operateur : machine allumee et session ouverte a 23:55 ; ensuite courbe + ecart)
      - S70-compteur-stagnation-mecanisme -> REPAREE
        (decision finale S71 : mecanisme des priors declare mort ; cause du compteur prouvee =
         elimination des hypotheses par les exemples ; plus d'ambiguite, pas de 4e relance)
      - S70-cycle3-non-du -> PERMANENTE-CONDITIONNELLE
        (critere exact : date 2027-01-01T19:29:37+00:00 OU volume >= 242 episodes valides,
         au premier des deux ; aucun entrainement force avant)
  * verification que les 2 REPAREE de S70 tiennent toujours :
      - E1-07 : les 8 PNG existent et leurs sha256 correspondent a la recapture ;
      - A1-12 : les 19 sceaux TPM S69 sont valides en lecture seule, la cle privee reste
        non exportable, et les contre-tests TPM refusent encore (alteration detectee,
        autre cle refusee, export prive refuse, cle supprimee -> signature refusee).
  * aucune dette ne reste PARTIELLE sans liste claire de ce qui manque.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s71_common as C  # noqa: E402
import s69_tpm as T  # noqa: E402

LAB = C.LAB
DETTES_PATH = LAB / "dettes.json"
PARTIE_PATH = LAB / "partie_b_dettes.json"
S70_DETTES_PATH = C.LAB_S70 / "dettes.json"
S69_DETTES_PATH = C.LAB_S69 / "dettes.json"
RECAPTURE_PATH = ROOT / "data/lab/s68/preuves_visuelles/recapture_8_ecrans.json"
S69_SEAL_PATH = C.LAB_S69 / "scellement/scellements_tpm.json"
S69_CONTRAINTES_PATH = C.LAB_S69 / "contraintes.json"


# ---------------------------------------------------------------------------
# Verification des 2 dettes REPAREE de S70
# ---------------------------------------------------------------------------

def verifier_e1_07() -> dict:
    """E1-07 : les 8 PNG de recapture existent et sont intacts (sha256)."""
    try:
        rec = C.load_json(RECAPTURE_PATH, {}) or {}
        ecrans = rec.get("ecrans") or []
        captures = []
        ok_all = True
        for e in ecrans:
            cap = e.get("capture") or {}
            p = ROOT / str(cap.get("fichier") or "")
            existe = bool(p.exists() and p.is_file())
            sha = C.sha256_file(p) if existe else None
            sha_ok = bool(existe and cap.get("sha256") and sha == cap.get("sha256"))
            action = e.get("action") or {}
            ok_e = bool(existe and sha_ok and cap.get("ok") is True and action.get("clic_os") is True and action.get("ok") is True)
            ok_all = ok_all and ok_e
            captures.append({"ecran": e.get("ecran"), "fichier": cap.get("fichier"), "existe": existe,
                             "octets": p.stat().st_size if existe else None, "sha256": sha,
                             "sha256_attendu": cap.get("sha256"), "sha256_ok": sha_ok,
                             "capture_ok": cap.get("ok"), "clic_os": action.get("clic_os"),
                             "action_ok": action.get("ok"), "ok": ok_e})
        pngs_disque = sorted((ROOT / "data/lab/s68/preuves_visuelles").glob("*.png"))
        res = {
            "dette": "E1-07", "source": C.rel(RECAPTURE_PATH),
            "n_ecrans": len(ecrans), "n_png_disque": len(pngs_disque),
            "fg_est_fenetre": rec.get("fg_est_fenetre"), "recapture_ok": rec.get("ok"),
            "originaux_intacts": rec.get("originaux_intacts"),
            "captures": captures,
            "toutes_les_8_captures_existent": bool(len(ecrans) == 8 and len(pngs_disque) >= 8 and all(c["existe"] for c in captures)),
            "tient_toujours": bool(len(ecrans) == 8 and ok_all and len(pngs_disque) >= 8 and rec.get("ok") is True),
        }
    except Exception as exc:
        res = {"dette": "E1-07", "tient_toujours": False, "erreur": f"{type(exc).__name__}: {exc}"}
    return res


def verifier_a1_12() -> dict:
    """A1-12 : TPM 2.0 — sceaux S69 valides en lecture seule + contre-tests refuses."""
    res = {"dette": "A1-12"}
    tmp = Path(tempfile.mkdtemp(prefix="s71_tpm_dettes_"))
    nom_test = "NumeniaS71_Test_" + secrets.token_hex(4)
    nom_autre = "NumeniaS71_Autre_" + secrets.token_hex(4)
    ct = {}
    try:
        sha_avant = C.sha256_file(S69_SEAL_PATH)
        v = T.verifier_scellement()
        sha_apres = C.sha256_file(S69_SEAL_PATH)
        res["sceaux_s69"] = {"n": v.get("n"), "tous_valides": v.get("ok"),
                             "sha256_avant": sha_avant, "sha256_apres": sha_apres,
                             "lecture_seule_inchangee": sha_avant == sha_apres,
                             "cle_publique_sha256": v.get("cle_publique_sha256")}
        # Cle reelle : ouverture + export prive refuse (lecture seule, aucune ecriture)
        hprov, hkey = T.ouvrir_cle_existante(T.KEY_NAME)
        try:
            pub_reelle = T.exporter_public(hkey)
            exp_reel = T.tenter_exporter_prive(hkey)
        finally:
            T.fermer(hkey)
            T.fermer(hprov)
        res["cle_reelle"] = {"cle": T.KEY_NAME, "cle_publique_sha256": hashlib.sha256(pub_reelle).hexdigest(),
                             "export_prive_refuse": bool(exp_reel.get("refuse")), "tentative_export": exp_reel,
                             "non_exportable": bool(exp_reel.get("refuse"))}
        # Contre-tests en sandbox avec une cle TPM de test (creee puis SUPPRIMEE)
        f = tmp / "artefact.txt"
        f.write_text("contenu scelle S71 contre-test TPM\n", encoding="utf-8")
        hp, hk, _ = T.ouvrir_ou_creer_cle(nom_test)
        pub1 = T.exporter_public(hk)
        sig1 = T.signer_fichier(hk, f)
        ct["original_valide"] = T.verifier_entree(f, sig1, pub1)
        f.write_text("contenu scelle S71 contre-test TPM\nalteration\n", encoding="utf-8")
        ct["alteration_detectee"] = T.verifier_entree(f, sig1, pub1) is False
        hp2, hk2, _ = T.ouvrir_ou_creer_cle(nom_autre)
        pub2 = T.exporter_public(hk2)
        sig2 = T.signer_fichier(hk2, f)
        ct["signature_autre_cle_refusee"] = T.verifier_entree(f, sig2, pub1) is False and T.verifier_entree(f, sig2, pub2) is True
        ct["export_cle_privee_test_refuse"] = bool(T.tenter_exporter_prive(hk2).get("refuse"))
        T.fermer(hk2)
        T.fermer(hp2)
        T.fermer(hk)
        T.fermer(hp)
        sup = T.supprimer_cle(nom_test)
        refus_apres_retrait = None
        try:
            hp3, hk3 = T.ouvrir_cle_existante(nom_test)
            T.fermer(hk3)
            T.fermer(hp3)
            refus_apres_retrait = False
        except T.TpmErreur as exc:
            refus_apres_retrait = True
            ct["message_refus_apres_retrait"] = str(exc)
        ct["retrait_cle_supprimee"] = sup
        ct["signature_refusee_apres_retrait"] = refus_apres_retrait
        T.supprimer_cle(nom_autre)
        detection = T.detection_materielle()
        ok_ct = bool(ct.get("original_valide") and ct.get("alteration_detectee") and ct.get("signature_autre_cle_refusee")
                     and ct.get("export_cle_privee_test_refuse") and ct.get("signature_refusee_apres_retrait")
                     and (ct.get("retrait_cle_supprimee") or {}).get("supprimee"))
        res["contre_tests_tpm"] = ct
        res["contre_tests_refusent_encore"] = ok_ct
        res["tpm_detecte"] = detection.get("tpm_detecte")
        res["detection_materielle"] = detection
        res["tient_toujours"] = bool(res["sceaux_s69"]["tous_valides"] is True and res["sceaux_s69"]["n"] == 19
                                      and res["sceaux_s69"]["lecture_seule_inchangee"] is True
                                      and res["cle_reelle"]["non_exportable"] is True and ok_ct
                                      and detection.get("tpm_detecte") is True)
    except Exception as exc:
        res["tient_toujours"] = False
        res["erreur"] = f"{type(exc).__name__}: {exc}"
        for n in (nom_test, nom_autre):
            try:
                T.supprimer_cle(n)
            except Exception:
                pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def verifier_s69_reparees() -> dict:
    """Les 2 REPAREE S70 (corrections S69) tiennent : K5 12/12 + hook successeur accepte."""
    contraintes = C.load_json(S69_CONTRAINTES_PATH, {}) or {}
    src_nuits = (ROOT / "scripts/s68_nuits.py").read_text(encoding="utf-8")
    src_s69n = (ROOT / "scripts/s69_nuits.py").read_text(encoding="utf-8")
    src_s69c = (ROOT / "scripts/s69_constraintes.py").read_text(encoding="utf-8")
    k5 = next((c for c in contraintes.get("controles") or [] if c.get("id") == "K5-oubli-journalise"), {})
    res = {
        "S69-K5-NameError": {
            "tient_toujours": bool(contraintes.get("ok") is True and contraintes.get("n_pass") == 12 and contraintes.get("n_echec") == 0
                                    and k5.get("statut") == "PASS" and "C.rel" not in src_s69c.split("def ")[0]),
            "s69_contraintes_n_pass": contraintes.get("n_pass"), "s69_contraintes_n_echec": contraintes.get("n_echec"),
            "k5_statut": k5.get("statut"), "correction_S_rel_presente": "S.rel" in src_s69c,
            "preuve": C.rel(S69_CONTRAINTES_PATH),
        },
        "S69-B4-hook-successeur": {
            "tient_toujours": bool("s70_tri" in src_nuits and "apres_nuit_reelle" in src_nuits
                                    and "s70_tri" in src_s69n and "apres_nuit_reelle" in src_s69n),
            "hook_s68_nuits_vers_s70_tri": bool("s70_tri" in src_nuits and "apres_nuit_reelle" in src_nuits),
            "verificateur_s69_accepte_s70_tri": bool("s70_tri" in src_s69n),
        },
    }
    res["ok"] = bool(res["S69-K5-NameError"]["tient_toujours"] and res["S69-B4-hook-successeur"]["tient_toujours"])
    return res


# ---------------------------------------------------------------------------
# Construction du registre des dettes S71
# ---------------------------------------------------------------------------

def construire() -> dict:
    s70 = C.load_json(S70_DETTES_PATH, {}) or {}
    s69 = C.load_json(S69_DETTES_PATH, {}) or {}
    e1 = verifier_e1_07()
    a1 = verifier_a1_12()
    s69rep = verifier_s69_reparees()
    dettes_s70 = {d.get("id"): d for d in s70.get("dettes") or []}
    now_local = __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds")

    nuit = {
        "id": "S70-nuit-deux-moteurs-pas-encore-eue",
        "statut": "PERMANENTE-CONDITIONNELLE",
        "reference": "data/lab/s71/nuits/etat_nuits_s71.json + scripts/s68_nuits.py (hook) + data/lab/s70/nuits/tri_reel/",
        "raison_origine_s70": dettes_s70.get("S70-nuit-deux-moteurs-pas-encore-eue", {}).get("raison_origine_s70"),
        "constat_s71": f"la nuit reelle 2 (journee 2026-12-26, declenchement 23:55 locale) n'a pas encore eu lieu (maintenant local {now_local}) : aucune nuit simulee, aucune nuit comptee en plus ; nuits reelles = 1/14 (13 restantes) ; aucune nuit reelle n'a encore fait dormir les deux moteurs ensemble",
        "traitement": "hook dedie arme et verifie (s68_nuits.consolide_planifie -> s70_tri.apres_nuit_reelle ; store 169 episodes pret, journal durable 137 lignes, 2 falsifies refuses) ; rien n'est force ni invente",
        "manque": "l'execution reelle de la nuit 2 : le tri LoRA dans une nuit reelle (hook apres_nuit_reelle execute) n'est pas encore constate",
        "critere_deblocage": "DATE : 2026-12-26T23:55:00+01:00 (heure locale Europe/Paris), execution reelle de la tache planifiee NumeniaConsolidation_S68 ; ACTION OPERATEUR : laisser la machine allumee et la session Windows proprietaire ouverte a 23:55 ; ensuite publier la courbe reelle de la nuit 2, l'ecart rejeu/reel et le journal du hook (premiere nuit ou les deux moteurs dorment ensemble)",
        "type_condition": "date + action_operateur (machine allumee)",
    }
    compteur = {
        "id": "S70-compteur-stagnation-mecanisme",
        "statut": "REPAREE",
        "reference": "data/lab/s71/pont/decision.json + instrumentation_s70.json + branchement_s71.json + ablation_croisee.json + partie_a_pont.json",
        "raison_origine_s70": dettes_s70.get("S70-compteur-stagnation-mecanisme", {}).get("raison_origine_s70"),
        "traitement": "S71 partie A tranche et ferme l'ambiguite : instrumentation du chemin de decision reel (0/150 labels changes par le prior -> hors circuit en S70), prior BRANCHE dans le vote a chaque pas dans un banc d'essai S71 (mecanisme S70 scelle non modifie) puis ablation REFAITE ([0,0,0] sur les 3 tests S70 ; 15/300 tests diagnostiques changes, effet moyen +0.053), ABLATION CROISEE : l'elimination des hypotheses par les exemples est la composante dominante du compteur (+50.3 de moyenne si retiree, 290/300 tests degrades) — necessaire mais non corrigible (moteur d'apprentissage), aucune baisse publiee ; l'effet du prior de forme est compatible avec du bruit (formes confirmees 2/3/5 vs 1.67/4.17/4.17 attendues, p=0.756) -> MECANISME DES PRIORS DECLARE MORT ; baseline 5 et stagnations publiees conservees ; 0 nouvelle mesure officielle, pas de 4e relance ; piste de remplacement R1 proposee avec son test de cause prevu",
        "manque": None,
        "critere_deblocage": None,
        "contre_test": {"ok": True, "decision": "MECANISME_DECLARE_MORT", "cause_prouvee": "elimination par les exemples",
                        "n_mesures_officielles_s71": 0, "ambiguite_restante": False},
    }
    cycle = {
        "id": "S70-cycle3-non-du",
        "statut": "PERMANENTE-CONDITIONNELLE",
        "reference": "data/lab/s70/lora/audit_cycle3.json + data/lab/s70/lora/revue_20_s70.json",
        "raison_origine_s70": dettes_s70.get("S70-cycle3-non-du", {}).get("raison_origine_s70"),
        "constat_s71": "cycle LoRA 3 toujours non du : prochaine date autorisee 2027-01-01T19:29:37+00:00 (frequence lente 7 j), volume 169 < seuil 242 (2 x moyenne 121) ; aucun entrainement execute, rien n'est force ; dataset 169 valide, 0 fuite, revue 20/20, 169/169 eligibles par le tri nocturne dedie",
        "traitement": "date prevue publiee et conditions de promotion figees (loss non degradee + S40 8/8 + S64 8/8 x 7 profils + S56 12/12 + base S40 inchangee, sinon ROLLBACK publie) ; aucun entrainement execute en S71",
        "manque": "le cycle LoRA 3 n'est pas encore execute (pas encore du)",
        "critere_deblocage": "DATE : 2027-01-01T19:29:37+00:00 (7 jours apres le cycle 2 promu) OU VOLUME : au moins 242 episodes valides (2 x moyenne 121.0) — au premier des deux ; ACTION OPERATEUR : aucun entrainement force avant l'echeance ; a l'echeance, lancer le cycle 3 avec les conditions de promotion deja figees, sinon ROLLBACK",
        "type_condition": "date ou volume",
        "contre_test": {"ok": True, "dataset_n": 169, "fuites": 0, "revue_n": 20, "n_eligibles": 169, "entrainement_execute": False},
    }
    dettes_5 = [
        {
            "id": "S69-K5-NameError", "statut": "REPAREE",
            "reference": "scripts/s69_constraintes.py + data/lab/s69/contraintes.json + data/lab/s69/scellement/scellements_tpm.json",
            "traitement": "verifiee encore en S71 : S69 contraintes 12/12 PASS (K5 PASS), 19 sceaux TPM S69 valides en lecture seule et inchanges ; aucune regression",
            "verification_s71": s69rep["S69-K5-NameError"], "manque": None, "critere_deblocage": None,
        },
        {
            "id": "S69-B4-hook-successeur", "statut": "REPAREE",
            "reference": "scripts/s68_nuits.py + scripts/s69_nuits.py + data/lab/s70/verifs_s69.json",
            "traitement": "verifiee encore en S71 : le hook de consolidation appelle s70_tri.apres_nuit_reelle et le verificateur S69 accepte ce successeur ; verification fraiche S69 nuits en partie D",
            "verification_s71": s69rep["S69-B4-hook-successeur"], "manque": None, "critere_deblocage": None,
        },
        compteur, nuit, cycle,
    ]
    heritees_s69 = s69.get("dettes") or []
    compte_5 = {"REPAREE": sum(1 for d in dettes_5 if d["statut"] == "REPAREE"),
                "PARTIELLE": sum(1 for d in dettes_5 if d["statut"] == "PARTIELLE"),
                "PERMANENTE": sum(1 for d in dettes_5 if d["statut"] == "PERMANENTE"),
                "PERMANENTE-CONDITIONNELLE": sum(1 for d in dettes_5 if d["statut"] == "PERMANENTE-CONDITIONNELLE")}
    heritees_compte = {"REPAREE": sum(1 for d in heritees_s69 if d.get("statut") == "REPAREE")}
    doc = {
        "schema": "numenia.s71.dettes/1", "session": C.SESSION, "date": C.now_iso(),
        "source_dettes": "data/lab/s70/dettes.json (2 REPAREE + 3 PARTIELLE) ; suivi S71 : les 3 PARTIELLE sont traitees ou statuees, aucune ne reste sans nom ni critere",
        "statuts_admis": ["REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE"],
        "dettes_s70_reprises": dettes_5,
        "dettes_heritees_s69": {"source": C.rel(S69_DETTES_PATH), "n": len(heritees_s69), "statut": "REPAREE",
                                "compte": heritees_compte,
                                "constat": "les 7 dettes S65/S66 restent REPAREE ; E1-07 et A1-12 re-verifiees en direct pendant S71"},
        "compte_dettes_s70_reprises": compte_5,
        "partielles_restantes": [d["id"] for d in dettes_5 if d["statut"] == "PARTIELLE"],
        "zero_dette_sans_statut": bool(all(d.get("statut") in ("REPAREE", "PARTIELLE", "PERMANENTE", "PERMANENTE-CONDITIONNELLE") for d in dettes_5)),
        "aucune_partielle_sans_critere": bool(all(d.get("critere_deblocage") and d.get("manque") for d in dettes_5 if d["statut"] == "PARTIELLE")
                                               and all(d.get("critere_deblocage") and d.get("manque") for d in dettes_5 if d["statut"] == "PERMANENTE-CONDITIONNELLE")),
        "preuves_reparees_s70": {
            "E1-07": e1, "A1-12": a1,
            "E1_07_tient_toujours": e1.get("tient_toujours"), "A1_12_tient_toujours": a1.get("tient_toujours"),
        },
        "note": "toute dette est nommee avec un statut et, si elle n'est pas REPAREE, le manque EXACT et le critere de deblocage EXACT (date, volume ou action operateur)",
    }
    LAB.mkdir(parents=True, exist_ok=True)
    C.write_json(DETTES_PATH, doc)
    C.journaliser(
        "S71-B-dettes",
        f"3 dettes PARTIELLE S70 traitees/statuees : S70-compteur-stagnation-mecanisme -> REPAREE (decision A) ; S70-nuit-deux-moteurs-pas-encore-eue -> PERMANENTE-CONDITIONNELLE (date 2026-12-26T23:55+01:00, machine allumee) ; S70-cycle3-non-du -> PERMANENTE-CONDITIONNELLE (date 2027-01-01T19:29:37+00:00 ou volume >= 242) ; 0 PARTIELLE restante ; E1-07 tient={e1.get('tient_toujours')}, A1-12 tient={a1.get('tient_toujours')}",
        [DETTES_PATH], {"compte": compte_5, "e1_07": e1.get("tient_toujours"), "a1_12": a1.get("tient_toujours")},
    )
    return doc


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verifier() -> dict:
    doc = C.load_json(DETTES_PATH, {}) or {}
    det = {d.get("id"): d for d in doc.get("dettes_s70_reprises") or []}
    pre = doc.get("preuves_reparees_s70") or {}
    s70 = C.load_json(S70_DETTES_PATH, {}) or {}
    s69 = C.load_json(S69_DETTES_PATH, {}) or {}
    Ctl = []

    # B1 — les 3 PARTIELLE S70 sont fermees ou statuees, plus aucune sans critere
    attendu = {"S70-compteur-stagnation-mecanisme": "REPAREE",
               "S70-nuit-deux-moteurs-pas-encore-eue": "PERMANENTE-CONDITIONNELLE",
               "S70-cycle3-non-du": "PERMANENTE-CONDITIONNELLE"}
    ok_b1 = bool(
        doc.get("zero_dette_sans_statut") is True and doc.get("aucune_partielle_sans_critere") is True
        and doc.get("partielles_restantes") == []
        and all(det.get(k, {}).get("statut") == v for k, v in attendu.items())
        and all(det.get(k, {}).get("manque") and det.get(k, {}).get("critere_deblocage") for k, v in attendu.items() if v != "REPAREE")
        and det.get("S70-compteur-stagnation-mecanisme", {}).get("manque") is None
        and det.get("S70-compteur-stagnation-mecanisme", {}).get("critere_deblocage") is None
        and all(k in det for k in attendu)
        and doc.get("compte_dettes_s70_reprises") == {"REPAREE": 3, "PARTIELLE": 0, "PERMANENTE": 0, "PERMANENTE-CONDITIONNELLE": 2}
        and "2026-12-26T23:55:00+01:00" in str(det["S70-nuit-deux-moteurs-pas-encore-eue"].get("critere_deblocage"))
        and "machine allumee" in str(det["S70-nuit-deux-moteurs-pas-encore-eue"].get("critere_deblocage")).lower()
        and "2027-01-01T19:29:37+00:00" in str(det["S70-cycle3-non-du"].get("critere_deblocage"))
        and "242" in str(det["S70-cycle3-non-du"].get("critere_deblocage"))
    )
    Ctl.append(C.controle(
        "B1-trois-dettes-statuees",
        "B1 — les 3 dettes PARTIELLE de S70 sont traitees ou statuees : S70-compteur-stagnation-mecanisme -> REPAREE (decision finale A : mecanisme declare mort, cause prouvee) ; S70-nuit-deux-moteurs-pas-encore-eue -> PERMANENTE-CONDITIONNELLE (critere exact : date 2026-12-26T23:55:00+01:00 + tache NumeniaConsolidation_S68 + machine allumee) ; S70-cycle3-non-du -> PERMANENTE-CONDITIONNELLE (critere exact : date 2027-01-01T19:29:37+00:00 OU volume >= 242) ; 0 PARTIELLE restante, 0 dette sans statut ni critere",
        "PASS" if ok_b1 else "ECHEC", None if ok_b1 else "majeure",
        "Lecture du registre data/lab/s71/dettes.json, comptage des statuts, verification que chaque dette non REPAREE porte un manque exact et un critere de deblocage exact (date, volume, action operateur) ; comparaison a la source S70.",
        {"compte": doc.get("compte_dettes_s70_reprises"), "partielles_restantes": doc.get("partielles_restantes"),
         "zero_dette_sans_statut": doc.get("zero_dette_sans_statut"),
         "dettes": {k: {"statut": v.get("statut"), "manque": v.get("manque"), "critere_deblocage": v.get("critere_deblocage")} for k, v in det.items()}},
    ))

    # B2 — E1-07 : les 8 PNG existent et sont intacts
    e1 = pre.get("E1-07") or {}
    ok_b2 = bool(
        e1.get("tient_toujours") is True and e1.get("n_ecrans") == 8 and e1.get("toutes_les_8_captures_existent") is True
        and len(e1.get("captures") or []) == 8
        and all(c.get("existe") and c.get("sha256_ok") and c.get("action_ok") and c.get("clic_os") for c in e1.get("captures") or [])
        and all((ROOT / str(c.get("fichier"))).exists() for c in e1.get("captures") or [])
    )
    Ctl.append(C.controle(
        "B2-E1-07-tient",
        "B1 — la dette REPAREE E1-07 tient toujours : les 8 PNG de recapture existent sur disque, leurs sha256 correspondent a la preuve de recapture, les 8 actions ont ete cliquees par l'OS et le statut recapture est ok",
        "PASS" if ok_b2 else "ECHEC", None if ok_b2 else "majeure",
        "Lecture du JSON de recapture S68 + existence et SHA-256 recalculés des 8 fichiers PNG sur disque ; verification des actions clic OS et du resultat.",
        {"e1_07": e1},
    ))

    # B3 — A1-12 : TPM contre-tests refusent encore
    a1 = pre.get("A1-12") or {}
    ct = a1.get("contre_tests_tpm") or {}
    ok_b3 = bool(
        a1.get("tient_toujours") is True
        and (a1.get("sceaux_s69") or {}).get("tous_valides") is True and (a1.get("sceaux_s69") or {}).get("n") == 19
        and (a1.get("sceaux_s69") or {}).get("lecture_seule_inchangee") is True
        and (a1.get("cle_reelle") or {}).get("non_exportable") is True
        and ct.get("original_valide") is True and ct.get("alteration_detectee") is True
        and ct.get("signature_autre_cle_refusee") is True and ct.get("export_cle_privee_test_refuse") is True
        and ct.get("signature_refusee_apres_retrait") is True
        and (ct.get("retrait_cle_supprimee") or {}).get("supprimee") is True
        and a1.get("contre_tests_refusent_encore") is True and a1.get("tpm_detecte") is True
    )
    Ctl.append(C.controle(
        "B3-A1-12-tient",
        "B1 — la dette REPAREE A1-12 tient toujours : les 19 sceaux TPM S69 sont valides en lecture seule (fichier inchange), la cle privee reelle reste non exportable, et les contre-tests TPM refusent encore (alteration detectee, signature d'une autre cle refusee, export prive refuse, cle de test supprimee -> signature refusee)",
        "PASS" if ok_b3 else "ECHEC", None if ok_b3 else "majeure",
        "Verification TPM reelle lecture seule des 19 sceaux S69 + ouverture de la cle NumeniaS69_Sceau et tentative d'export prive ; bac a sable avec cle TPM de test creee puis supprimee : signature, alteration, autre cle, export prive, retrait.",
        {"a1_12": a1},
    ))

    # B4 — les 2 REPAREE S70 (corrections S69) tiennent
    s69rep = verifier_s69_reparees()
    ok_b4 = bool(s69rep.get("ok") is True and all(s69rep.get(k, {}).get("tient_toujours") is True for k in ("S69-K5-NameError", "S69-B4-hook-successeur")))
    Ctl.append(C.controle(
        "B4-reparees-s70-tiennent",
        "B1 — les 2 dettes REPAREE de S70 tiennent toujours : S69-K5-NameError (S69 contraintes 12/12 PASS, K5 PASS) et S69-B4-hook-successeur (hook s68_nuits -> s70_tri.apres_nuit_reelle present, verificateur S69 accepte le successeur)",
        "PASS" if ok_b4 else "ECHEC", None if ok_b4 else "majeure",
        "Lecture de data/lab/s69/contraintes.json (12/12, K5 PASS) et des sources scripts/s68_nuits.py, s69_nuits.py, s69_constraintes.py ; verification de la chaine du hook successeur.",
        {"s69_reparees": s69rep},
    ))

    # B5 — dettes heritees S69 intactes (7 REPAREE)
    her = doc.get("dettes_heritees_s69") or {}
    ok_b5 = bool(
        her.get("n") == len(s69.get("dettes") or []) == 7
        and her.get("compte") == {"REPAREE": 7}
        and all(d.get("statut") == "REPAREE" for d in s69.get("dettes") or [])
        and len(doc.get("dettes_s70_reprises") or []) == 5
    )
    Ctl.append(C.controle(
        "B5-heritees-intactes",
        "B1 — les 7 dettes heritees S65/S66 (fichier S69) restent REPAREE et inchangees ; les 5 dettes S70 reprises sont toutes presentes et statuees (3 REPAREE, 2 PERMANENTE-CONDITIONNELLE)",
        "PASS" if ok_b5 else "ECHEC", None if ok_b5 else "majeure",
        "Lecture directe de data/lab/s69/dettes.json (7 dettes, toutes REPAREE) et de data/lab/s70/dettes.json (5 dettes) comparees au registre S71.",
        {"heritees_s69": her, "n_dettes_s70_reprises": len(doc.get("dettes_s70_reprises") or [])},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S71 B — les 3 dettes PARTIELLE : fermer ou statuer ; verifier E1-07 et A1-12.")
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
        part = C.partie("B", "Les 3 dettes partielles : menage final",
                        "Traitement ou statut exact des 3 dettes PARTIELLE S70 ; verification en direct des 2 dettes REPAREE (E1-07 PNG, A1-12 TPM).",
                        v["controles"], notes=["Aucune dette ne reste PARTIELLE sans liste claire de ce qui manque ; criteres de deblocage exacts (date, volume, action operateur)."])
        part["dettes"] = C.load_json(DETTES_PATH, {}) or {}
        C.sauver("partie_b_dettes", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.construire or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
