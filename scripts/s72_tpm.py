#!/usr/bin/env python3
"""S72 — scellement TPM 2.0 des artefacts S72 avec la cle materielle existante NumeniaS69_Sceau.

La cle privee reste dans le TPM (non exportable).  Chaque artefact S72 est scelle
par SHA-256 + signature ECDSA P-256 ; verification lecture seule + contre-tests
(alteration, autre cle, export prive refuse, retrait de la cle -> refus) sur une
cle TPM de test creee puis supprimee.  Les sceaux S69 (19), S71 (21) et S70 (27)
sont verifies en LECTURE SEULE : leurs fichiers ne sont jamais reecrits.

Constat d'honnetete S72 : la nuit 2 reelle a fait grandir 2 fichiers scelles S70
(journal_oubli_lora.jsonl 137 -> 289 lignes, episodes_lora_poids.json) ; sur
l'etat vivant la verification S70 donne 25/27 valides, 2 en evolution ; sur
l'instantane scelle du commit 5dfbe3f les 27 sceaux S70 restent valides 27/27.
Aucun sceau S70 n'est reecrit, aucun fichier vivant n'est restaure de force.
100 % hors ligne.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402
import s69_tpm as T  # noqa: E402
import s70_tpm as T70  # noqa: E402
import s71_tpm as T71  # noqa: E402

DIR = C.LAB / "scellement"
SEAL_PATH = DIR / "scellements_tpm.json"
PREUVES_PATH = DIR / "preuves_tpm.json"
NOM_CLE = T.KEY_NAME
REF_INSTANTANE_S70 = "5dfbe3f"
FICHIERS_S70_EN_EVOLUTION = [
    "data/lab/s70/nuits/tri_reel/episodes_lora_poids.json",
    "data/lab/s70/nuits/tri_reel/journal_oubli_lora.jsonl",
]

ARTEFACTS = [
    "data/lab/s72/protocole_cause.md",
    "data/lab/s72/pont/protocole_cause.json",
    "data/lab/s72/pont/instrumentation_r1.json",
    "data/lab/s72/pont/critere_mesures.json",
    "data/lab/s72/pont/sessions_s72.json",
    "data/lab/s72/pont/ablation_s72.json",
    "data/lab/s72/pont/diagnostic_r1.json",
    "data/lab/s72/pont/decision.json",
    "data/lab/s72/pont/r2_protocole.json",
    "data/lab/s72/partie_a_pont.json",
    "data/lab/s72/nuits/etat_nuits_s72.json",
    "data/lab/s72/nuits/courbe_reelle_s72.json",
    "data/lab/s72/nuits/premiere_nuit_commune.json",
    "data/lab/s72/lora/audit_cycle3_s72.json",
    "data/lab/s72/partie_b_calendrier.json",
    "data/lab/s72/dettes.json",
    "data/lab/s72/partie_c_dettes.json",
    "data/lab/s72/verifs_s67.json",
    "data/lab/s72/verifs_s68.json",
    "data/lab/s72/verifs_s69.json",
    "data/lab/s72/verifs_s70.json",
    "data/lab/s72/verifs_s71.json",
    "data/lab/s72/verifs_restauration.json",
    "data/lab/s72/runtime_retest.json",
    "data/lab/s72/fidelity_mutants.json",
    "data/lab/s72/contraintes.json",
    "data/lab/s72/partie_d_integrite.json",
    "data/lab/s72/rapport.md",
    "data/lab/s72/rapport.json",
]


def sceller_artefacts() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    hprov, hkey = T.ouvrir_cle_existante(NOM_CLE)
    try:
        pub = T.exporter_public(hkey)
        entrees = []
        for rp in ARTEFACTS:
            f = ROOT / rp
            if not f.exists():
                continue
            inf = T.signer_fichier(hkey, f)
            entrees.append({
                "fichier": C.rel(f), **inf, "scelle_le": C.now_iso(),
                "verification_par_cle_publique": T.verifier_signature(pub, hashlib.sha256(f.read_bytes()).digest(), bytes.fromhex(inf["signature_ecdsa_p256"])),
            })
        doc = {
            "schema": "numenia.s72.scellement.tpm/1", "session": C.SESSION, "date": C.now_iso(),
            "methode": "signature ECDSA P-256 par la cle persistee DANS le TPM 2.0 (fournisseur CNG Microsoft Platform Crypto Provider) ; cle privee non exportable, jamais sur disque ; SHA-256 de chaque artefact S72 signe ; cle publique publiee pour verification",
            "fournisseur_cng": T.PROVIDER, "algorithme": T.ALGO, "cle_nom": NOM_CLE, "cle_etat": "existante (meme cle TPM que S69/S70/S71)",
            "cle_publique_eccpublicblob_hex": pub.hex(), "cle_publique_sha256": hashlib.sha256(pub).hexdigest(),
            "cle_privee_sur_disque": False, "export_cle_privee_autorise": False,
            "detection_materielle": T.detection_materielle(),
            "scellements": entrees,
            "s69_s70_s71_scellements_non_modifies_par_s72": True,
            "note_s70_vivant": ("la nuit 2 reelle a fait grandir 2 fichiers scelles S70 (journal_oubli_lora.jsonl, episodes_lora_poids.json) : "
                                "sur l'etat vivant 25/27 sceaux S70 valides, 2 en evolution ; sur l'instantane scelle 5dfbe3f 27/27 ; aucun sceau S70 reecrit"),
        }
        C.write_json(SEAL_PATH, doc)
        return doc
    finally:
        T.fermer(hkey)
        T.fermer(hprov)


def verifier_scellement_s72(doc: dict | None = None) -> dict:
    doc = doc or C.load_json(SEAL_PATH, {}) or {}
    pub = bytes.fromhex(doc.get("cle_publique_eccpublicblob_hex") or "")
    res = []
    for e in doc.get("scellements") or []:
        ok = T.verifier_entree(ROOT / e.get("fichier", ""), e, pub)
        res.append({"fichier": e.get("fichier"), "ok": ok, "sha256": e.get("sha256")})
    return {"ok": bool(res and all(x["ok"] for x in res)), "n": len(res), "entrees": res, "cle_publique_sha256": doc.get("cle_publique_sha256")}


def _verifier_digest(digest_hex: str | None, e: dict, pub: bytes) -> bool:
    if not digest_hex or digest_hex != e.get("sha256"):
        return False
    try:
        sig = bytes.fromhex(e.get("signature_ecdsa_p256") or "")
    except ValueError:
        return False
    return T.verifier_signature(pub, bytes.fromhex(digest_hex), sig)


def verifier_s70_instantane_scelle(ref: str = REF_INSTANTANE_S70) -> dict:
    """Verifie les 27 sceaux S70 contre les octets de l'instantane scelle git (lecture seule)."""
    doc = C.load_json(ROOT / "data/lab/s70/scellement/scellements_tpm.json", {}) or {}
    pub = bytes.fromhex(doc.get("cle_publique_eccpublicblob_hex") or "")
    res = []
    for e in doc.get("scellements") or []:
        p = e.get("fichier", "")
        proc = subprocess.run(["git", "show", f"{ref}:{p}"], cwd=str(ROOT), capture_output=True)
        digest = hashlib.sha256(proc.stdout).hexdigest() if proc.returncode == 0 else None
        ok = _verifier_digest(digest, e, pub)
        if not ok and proc.returncode == 0:
            # .gitattributes (text=auto) stocke les blobs en LF ; les sceaux S70 portent sur les octets vivants CRLF.
            # On reconstitue strictement le CRLF a partir du blob LF, puis on verifie le sceau sur ces octets.
            crlf = proc.stdout.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            digest_crlf = hashlib.sha256(crlf).hexdigest()
            if _verifier_digest(digest_crlf, e, pub):
                digest = digest_crlf
                ok = True
        res.append({"fichier": p, "ok": ok, "sha256_scelle": e.get("sha256"), "sha256_instantane": digest,
                    "octets_git_sha256": hashlib.sha256(proc.stdout).hexdigest() if proc.returncode == 0 else None})
    return {"ok": bool(res and all(x["ok"] for x in res)), "n": len(res), "n_valides": sum(1 for x in res if x["ok"]),
            "n_non_valides": sum(1 for x in res if not x["ok"]), "ref": ref,
            "echecs": [x["fichier"] for x in res if not x["ok"]], "entrees": res,
            "note": (f"lecture seule des octets de l'instantane scelle git {ref} : 27/27 (blobs git normalises LF par .gitattributes ; "
                     "octets CRLF vivants reconstitues pour la comparaison des sceaux S70) ; aucun fichier vivant n'est modifie")}


def verifier_s70_vivant() -> dict:
    doc = C.load_json(ROOT / "data/lab/s70/scellement/scellements_tpm.json", {}) or {}
    v = T70.verifier_scellement_s70(doc)
    non = [x.get("fichier") for x in v.get("entrees") or [] if not x.get("ok")]
    return {"ok": bool(v.get("ok")), "n": v.get("n"), "n_valides": sum(1 for x in v.get("entrees") or [] if x.get("ok")),
            "n_non_valides": len(non), "fichiers_non_valides": non,
            "attendu_n_non_valides": len(FICHIERS_S70_EN_EVOLUTION), "fichiers_en_evolution_attendus": FICHIERS_S70_EN_EVOLUTION,
            "note": ("etat vivant apres la nuit 2 reelle : 25/27 valides, 2 en evolution (journal_oubli_lora.jsonl 137->289 lignes, "
                     "episodes_lora_poids.json poids mis a jour par le tri LoRA de la nuit 2) ; les sceaux S70 ne sont pas reecrits")}


def verifier_tiers() -> dict:
    """Lecture seule des sceaux S69 (19), S70 (instantane 27/27 + vivant 25/27) et S71 (21)."""
    p69 = ROOT / "data/lab/s69/scellement/scellements_tpm.json"
    p70 = ROOT / "data/lab/s70/scellement/scellements_tpm.json"
    p71 = ROOT / "data/lab/s71/scellement/scellements_tpm.json"
    sha69_a, sha70_a, sha71_a = C.sha256_file(p69), C.sha256_file(p70), C.sha256_file(p71)
    s69v = T.verifier_scellement()
    s70_inst = verifier_s70_instantane_scelle()
    s70_viv = verifier_s70_vivant()
    s71v = T71.verifier_scellement_s71()
    sha69_b, sha70_b, sha71_b = C.sha256_file(p69), C.sha256_file(p70), C.sha256_file(p71)
    return {
        "s69": {"artefacts_scelles": s69v.get("n"), "n_valides": sum(1 for x in s69v.get("entrees") or [] if x.get("ok")),
                "tous_valides": s69v.get("ok") is True and s69v.get("n") == 19,
                "scellements_inchanges": sha69_a == sha69_b, "scellements_tpm_sha256": sha69_a},
        "s70_instantane_scelle": s70_inst,
        "s70_vivant": s70_viv,
        "s71": {"artefacts_scelles": s71v.get("n"), "n_valides": sum(1 for x in s71v.get("entrees") or [] if x.get("ok")),
                "tous_valides": s71v.get("ok") is True and s71v.get("n") == 21,
                "scellements_inchanges": sha71_a == sha71_b, "scellements_tpm_sha256": sha71_a},
        "scellements_s69_s70_s71_inchanges": bool(sha69_a == sha69_b and sha70_a == sha70_b and sha71_a == sha71_b),
    }


def tests(nom_cle_reelle: str = NOM_CLE, reseeller: bool = False) -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    if reseeller:
        hprov_r, hkey_r, etat_cle = T.ouvrir_ou_creer_cle(nom_cle_reelle)
    else:
        hprov_r, hkey_r = T.ouvrir_cle_existante(nom_cle_reelle)
        etat_cle = "existante (verification lecture seule)"
    try:
        pub_reelle = T.exporter_public(hkey_r)
        export_prive_reel = T.tenter_exporter_prive(hkey_r)
        non_exportable = bool(export_prive_reel["refuse"])
    finally:
        T.fermer(hkey_r)
        T.fermer(hprov_r)
    doc = sceller_artefacts() if reseeller else (C.load_json(SEAL_PATH, {}) or {})
    verif_reel = verifier_scellement_s72(doc)
    cle_doc_ok = bool(doc.get("cle_publique_sha256") == hashlib.sha256(pub_reelle).hexdigest())
    tous_scellements_valides = bool(cle_doc_ok and doc.get("scellements") and verif_reel.get("ok")
                                    and all(e.get("verification_par_cle_publique") for e in doc.get("scellements", [])))
    tiers = verifier_tiers()
    s70_inst = tiers["s70_instantane_scelle"]
    s70_viv = tiers["s70_vivant"]

    # Contre-tests en sandbox avec une cle TPM de test (creee puis SUPPRIMEE du TPM).
    tmp = Path(tempfile.mkdtemp(prefix="s72_tpm_"))
    nom_test = "NumeniaS72_Test_" + secrets.token_hex(4)
    nom_autre = "NumeniaS72_Autre_" + secrets.token_hex(4)
    ct = {}
    try:
        f = tmp / "artefact.txt"
        f.write_text("contenu scelle S72 par TPM\n", encoding="utf-8")
        hp, hk, _ = T.ouvrir_ou_creer_cle(nom_test)
        pub1 = T.exporter_public(hk)
        sig1 = T.signer_fichier(hk, f)
        ct["original_valide"] = T.verifier_entree(f, sig1, pub1)
        f.write_text("contenu scelle S72 par TPM\ncontrevenu\n", encoding="utf-8")
        ct["alteration_detectee"] = T.verifier_entree(f, sig1, pub1) is False
        hp2, hk2, _ = T.ouvrir_ou_creer_cle(nom_autre)
        pub2 = T.exporter_public(hk2)
        sig2 = T.signer_fichier(hk2, f)
        ct["signature_autre_cle_refusee"] = T.verifier_entree(f, sig2, pub1) is False and T.verifier_entree(f, sig2, pub2) is True
        ct["export_cle_privee_test_refuse"] = bool(T.tenter_exporter_prive(hk2)["refuse"])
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
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    detection = T.detection_materielle()
    ok_ct = bool(ct.get("original_valide") and ct.get("alteration_detectee") and ct.get("signature_autre_cle_refusee")
                 and ct.get("export_cle_privee_test_refuse") and ct.get("signature_refusee_apres_retrait")
                 and (ct.get("retrait_cle_supprimee") or {}).get("supprimee"))
    s69_ok = bool(tiers["s69"]["tous_valides"] and tiers["s69"]["scellements_inchanges"])
    s71_ok = bool(tiers["s71"]["tous_valides"] and tiers["s71"]["scellements_inchanges"])
    s70_inst_ok = bool(s70_inst.get("ok") is True and s70_inst.get("n") == 27 and s70_inst.get("n_valides") == 27)
    s70_viv_ok = bool(s70_viv.get("n") == 27 and s70_viv.get("n_valides") == 25
                      and sorted(s70_viv.get("fichiers_non_valides") or []) == sorted(FICHIERS_S70_EN_EVOLUTION))
    res = {
        "schema": "numenia.s72.scellement.tpm.preuves/1", "session": C.SESSION, "date": C.now_iso(),
        "mode": "scellement" if reseeller else "verification_lecture_seule",
        "scellements_modifies_par_verification": False,
        "scellements_fichier_date": doc.get("date"),
        "fournisseur_cng": T.PROVIDER, "algorithme": T.ALGO, "cle_reelle": nom_cle_reelle, "cle_reelle_etat": etat_cle,
        "detection_materielle": detection,
        "cle_publique_sha256": hashlib.sha256(pub_reelle).hexdigest(),
        "cle_privee_non_exportable": non_exportable, "tentative_export_privee_reelle": export_prive_reel,
        "artefacts_scelles": len(doc.get("scellements") or []),
        "tous_scellements_reels_valides": tous_scellements_valides,
        "verifier_scellement": {"ok": verif_reel.get("ok"), "n": verif_reel.get("n")},
        "s69_lecture_seule": {**tiers["s69"], "note": "lecture seule : les 19 sceaux S69 ne sont jamais reecrits par S72"},
        "s70_lecture_seule_instantane_scelle": {**{k: v for k, v in s70_inst.items() if k != "entrees"},
                                                 "entrees_echecs": [x for x in s70_inst.get("entrees") or [] if not x["ok"]],
                                                 "note": (f"instantane scelle git {REF_INSTANTANE_S70} : 27/27 valides ; lecture seule des blobs git (LF normalises par "
                                                          ".gitattributes text=auto), octets CRLF vivants reconstitues pour la comparaison des sceaux S70 ; "
                                                          "aucun fichier vivant n'est modifie")},
        "s70_etat_vivant_nuit2": s70_viv,
        "s71_lecture_seule": {**tiers["s71"], "note": "lecture seule : les 21 sceaux S71 ne sont jamais reecrits par S72"},
        "scellements_s69_s70_s71_inchanges": tiers["scellements_s69_s70_s71_inchanges"],
        "contre_test_sandbox_cle_test": ct,
        "contre_test_ok": ok_ct,
        "limite": "la cle privee reste dans le TPM local de cette machine : un acteur qui controle physiquement le TPM et la session Windows proprietaire peut l'utiliser ; la cle ne peut pas etre lue ni resceler hors TPM",
        "ok": bool(non_exportable and tous_scellements_valides and ok_ct and s69_ok and s71_ok and s70_inst_ok and s70_viv_ok
                   and detection.get("tpm_detecte") and cle_doc_ok and doc.get("scellements")),
    }
    C.write_json(PREUVES_PATH, res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="S72 — scellement TPM 2.0 des artefacts S72.")
    ap.add_argument("--sceller", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args()
    if a.sceller:
        doc = sceller_artefacts()
        print(json.dumps({"ok": True, "artefacts": len(doc.get("scellements") or []), "cle": doc.get("cle_nom"),
                          "etat": doc.get("cle_etat"), "cle_publique_sha256": doc.get("cle_publique_sha256")}, ensure_ascii=False, indent=1))
        if not a.verifier:
            return 0
    if a.verifier or not a.sceller:
        r = tests(reseeller=False)
        print(json.dumps({k: r[k] for k in ("ok", "mode", "cle_reelle", "artefacts_scelles", "tous_scellements_reels_valides",
                                            "cle_privee_non_exportable", "contre_test_ok", "s69_lecture_seule",
                                            "s70_lecture_seule_instantane_scelle", "s70_etat_vivant_nuit2", "s71_lecture_seule",
                                            "contre_test_sandbox_cle_test")}, ensure_ascii=False, indent=1))
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
