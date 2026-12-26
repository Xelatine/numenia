#!/usr/bin/env python3
"""S71 — scellement TPM 2.0 des artefacts S71 avec la cle materielle existante NumeniaS69_Sceau.

La cle privee reste dans le TPM (non exportable).  Chaque artefact S71 est scelle
par SHA-256 + signature ECDSA P-256 ; verification lecture seule + contre-tests
(alteration, autre cle, export prive refuse, retrait de la cle -> refus) sur une
cle TPM de test creee puis supprimee.  Les sceaux S70 (27) et S69 (19) sont
verifies en LECTURE SEULE : leurs fichiers de scellement ne sont jamais reecrits.
100 % hors ligne.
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
import s70_tpm as T70  # noqa: E402

DIR = C.LAB / "scellement"
SEAL_PATH = DIR / "scellements_tpm.json"
PREUVES_PATH = DIR / "preuves_tpm.json"
NOM_CLE = T.KEY_NAME

ARTEFACTS = [
    "data/lab/s71/pont/instrumentation_s70.json",
    "data/lab/s71/pont/branchement_s71.json",
    "data/lab/s71/pont/ablation_croisee.json",
    "data/lab/s71/pont/decision.json",
    "data/lab/s71/dettes.json",
    "data/lab/s71/nuits/etat_nuits_s71.json",
    "data/lab/s71/nuits/courbe_reelle_s71.json",
    "data/lab/s71/partie_a_pont.json",
    "data/lab/s71/partie_b_dettes.json",
    "data/lab/s71/partie_c_nuits.json",
    "data/lab/s71/verifs_s67.json",
    "data/lab/s71/verifs_s68.json",
    "data/lab/s71/verifs_s69.json",
    "data/lab/s71/verifs_s70.json",
    "data/lab/s71/verifs_restauration.json",
    "data/lab/s71/runtime_retest.json",
    "data/lab/s71/fidelity_mutants.json",
    "data/lab/s71/contraintes.json",
    "data/lab/s71/partie_d_integrite.json",
    "data/lab/s71/rapport.md",
    "data/lab/s71/rapport.json",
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
            "schema": "numenia.s71.scellement.tpm/1", "session": C.SESSION, "date": C.now_iso(),
            "methode": "signature ECDSA P-256 par la cle persistee DANS le TPM 2.0 (fournisseur CNG Microsoft Platform Crypto Provider) ; cle privee non exportable, jamais sur disque ; SHA-256 de chaque artefact S71 signe ; cle publique publiee pour verification",
            "fournisseur_cng": T.PROVIDER, "algorithme": T.ALGO, "cle_nom": NOM_CLE, "cle_etat": "existante (meme cle TPM que S69/S70)",
            "cle_publique_eccpublicblob_hex": pub.hex(), "cle_publique_sha256": hashlib.sha256(pub).hexdigest(),
            "cle_privee_sur_disque": False, "export_cle_privee_autorise": False,
            "detection_materielle": T.detection_materielle(),
            "scellements": entrees,
            "s69_s70_scellements_non_modifies_par_s71": True,
        }
        C.write_json(SEAL_PATH, doc)
        return doc
    finally:
        T.fermer(hkey)
        T.fermer(hprov)


def verifier_scellement_s71(doc: dict | None = None) -> dict:
    doc = doc or C.load_json(SEAL_PATH, {}) or {}
    pub = bytes.fromhex(doc.get("cle_publique_eccpublicblob_hex") or "")
    res = []
    for e in doc.get("scellements") or []:
        ok = T.verifier_entree(ROOT / e.get("fichier", ""), e, pub)
        res.append({"fichier": e.get("fichier"), "ok": ok, "sha256": e.get("sha256")})
    return {"ok": bool(res and all(x["ok"] for x in res)), "n": len(res), "entrees": res, "cle_publique_sha256": doc.get("cle_publique_sha256")}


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
    verif_reel = verifier_scellement_s71(doc)
    cle_doc_ok = bool(doc.get("cle_publique_sha256") == hashlib.sha256(pub_reelle).hexdigest())
    tous_scellements_valides = bool(cle_doc_ok and doc.get("scellements") and verif_reel.get("ok")
                                    and all(e.get("verification_par_cle_publique") for e in doc.get("scellements", [])))

    # Lecture seule des sceaux S70 (27) et S69 (19) : leurs fichiers ne sont jamais reecrits ici.
    s70_avant = C.sha256_file(ROOT / "data/lab/s70/scellement/scellements_tpm.json")
    s70_doc = C.load_json(ROOT / "data/lab/s70/scellement/scellements_tpm.json", {}) or {}
    s70_verif = T70.verifier_scellement_s70(s70_doc)
    s70_apres = C.sha256_file(ROOT / "data/lab/s70/scellement/scellements_tpm.json")
    s70_ok = bool(s70_verif.get("ok") is True and s70_verif.get("n") == 27 and s70_avant == s70_apres)
    s69_avant = C.sha256_file(ROOT / "data/lab/s69/scellement/scellements_tpm.json")
    s69_verif = T.verifier_scellement()
    s69_apres = C.sha256_file(ROOT / "data/lab/s69/scellement/scellements_tpm.json")
    s69_ok = bool(s69_verif.get("ok") is True and s69_verif.get("n") == 19 and s69_avant == s69_apres)

    # Contre-tests en sandbox avec une cle TPM de test (creee puis SUPPRIMEE du TPM).
    tmp = Path(tempfile.mkdtemp(prefix="s71_tpm_"))
    nom_test = "NumeniaS71_Test_" + secrets.token_hex(4)
    nom_autre = "NumeniaS71_Autre_" + secrets.token_hex(4)
    ct = {}
    try:
        f = tmp / "artefact.txt"
        f.write_text("contenu scelle S71 par TPM\n", encoding="utf-8")
        hp, hk, _ = T.ouvrir_ou_creer_cle(nom_test)
        pub1 = T.exporter_public(hk)
        sig1 = T.signer_fichier(hk, f)
        ct["original_valide"] = T.verifier_entree(f, sig1, pub1)
        f.write_text("contenu scelle S71 par TPM\ncontrevenu\n", encoding="utf-8")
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
    res = {
        "schema": "numenia.s71.scellement.tpm.preuves/1", "session": C.SESSION, "date": C.now_iso(),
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
        "s70_lecture_seule": {
            "artefacts_scelles": s70_verif.get("n"), "tous_valides": s70_verif.get("ok"),
            "scellements_tpm_sha256_avant": s70_avant, "scellements_tpm_sha256_apres": s70_apres,
            "scellements_inchanges": bool(s70_avant == s70_apres),
            "note": "lecture seule : les 27 sceaux S70 ne sont jamais reecrits par S71",
        },
        "s69_lecture_seule": {
            "artefacts_scelles": s69_verif.get("n"), "tous_valides": s69_verif.get("ok"),
            "scellements_tpm_sha256_avant": s69_avant, "scellements_tpm_sha256_apres": s69_apres,
            "scellements_inchanges": bool(s69_avant == s69_apres),
            "note": "lecture seule : les 19 sceaux S69 ne sont jamais reecrits par S71",
        },
        "contre_test_sandbox_cle_test": ct,
        "contre_test_ok": ok_ct,
        "limite": "la cle privee reste dans le TPM local de cette machine : un acteur qui controle physiquement le TPM et la session Windows proprietaire peut l'utiliser ; la cle ne peut pas etre lue ni resceler hors TPM",
        "ok": bool(non_exportable and tous_scellements_valides and ok_ct and s69_ok and s70_ok
                   and detection.get("tpm_detecte") and cle_doc_ok and doc.get("scellements")),
    }
    C.write_json(PREUVES_PATH, res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="S71 — scellement TPM 2.0 des artefacts S71.")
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
                                            "cle_privee_non_exportable", "contre_test_ok", "s70_lecture_seule", "s69_lecture_seule",
                                            "contre_test_sandbox_cle_test")}, ensure_ascii=False, indent=1))
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
