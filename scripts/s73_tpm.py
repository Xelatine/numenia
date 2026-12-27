#!/usr/bin/env python3
"""S73 — scellement TPM 2.0 des artefacts S73 avec la cle materielle existante NumeniaS69_Sceau.

Chaque artefact S73 est signe (SHA-256 + ECDSA P-256) par la cle persistee dans
le TPM 2.0 (CNG Microsoft Platform Crypto Provider), cle privee non exportable.
Verification en LECTURE SEULE des 96 sceaux anterieurs (S69 19, S70 27, S71 21,
S72 29) : aucun fichier de scellement anterieur n'est reecrit.  S70 vivant reste
25/27 (2 fichiers divergents couverts par les contrats S73), S70 instantane scelle
5dfbe3f reste 27/27.  Contre-tests sur une cle TPM de test creee puis supprimee.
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
import s73_common as C  # noqa: E402
import s69_tpm as T  # noqa: E402
import s72_tpm as T72  # noqa: E402

DIR = C.LAB / "scellement"
SEAL_PATH = DIR / "scellements_tpm.json"
PREUVES_PATH = DIR / "preuves_tpm.json"
NOM_CLE = T.KEY_NAME
REF_S70 = "5dfbe3f"
FICHIERS_S70_DIVERGENTS = [
    "data/lab/s70/nuits/tri_reel/episodes_lora_poids.json",
    "data/lab/s70/nuits/tri_reel/journal_oubli_lora.jsonl",
]

ARTEFACTS = [
    "data/lab/s73/archivage/regle_archivage.json",
    "data/lab/s73/archivage/archive_test2_r1.json",
    "data/lab/s73/archivage/contre_test_archive_incomplete.json",
    "data/lab/s73/archivage/reconstruction_test3.json",
    "data/lab/s73/archivage/re_test_delta_moins9.json",
    "data/lab/s73/partie_a_archivage.json",
    "data/lab/s73/rejeu/cause_nuit2.json",
    "data/lab/s73/rejeu/intervalle_rejeu.json",
    "data/lab/s73/partie_b_rejeu.json",
    "data/lab/s73/divergence/contrat_journal_oubli_lora.json",
    "data/lab/s73/divergence/contrat_episodes_lora_poids.json",
    "data/lab/s73/divergence/audit_divergence.json",
    "data/lab/s73/partie_c_divergence.json",
    "data/lab/s73/r2/contrat_r2.json",
    "data/lab/s73/r2/contrat_r2.md",
    "data/lab/s73/r2/contrainte_conception_r2.json",
    "data/lab/s73/r2/non_teste_s73.json",
    "data/lab/s73/partie_d_r2.json",
    "data/lab/s73/dettes.json",
    "data/lab/s73/partie_e1_dettes.json",
    "data/lab/s73/nuits/nuits_s73.json",
    "data/lab/s73/partie_e2_nuits.json",
    "data/lab/s73/verifs_s67.json",
    "data/lab/s73/verifs_s68.json",
    "data/lab/s73/verifs_s69.json",
    "data/lab/s73/verifs_s70.json",
    "data/lab/s73/verifs_s71.json",
    "data/lab/s73/verifs_s72.json",
    "data/lab/s73/verifs_restauration.json",
    "data/lab/s73/runtime_retest.json",
    "data/lab/s73/fidelity_mutants.json",
    "data/lab/s73/contraintes.json",
    "data/lab/s73/partie_e3_integrite.json",
    "data/lab/s73/rapport.md",
    "data/lab/s73/rapport.json",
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
            "schema": "numenia.s73.scellement.tpm/1", "session": C.SESSION, "date": C.now_iso(),
            "methode": "signature ECDSA P-256 par la cle persistee DANS le TPM 2.0 (fournisseur CNG Microsoft Platform Crypto Provider) ; cle privee non exportable, jamais sur disque ; SHA-256 de chaque artefact S73 signe ; cle publique publiee pour verification",
            "fournisseur_cng": T.PROVIDER, "algorithme": T.ALGO, "cle_nom": NOM_CLE, "cle_etat": "existante (meme cle TPM que S69/S70/S71/S72)",
            "cle_publique_eccpublicblob_hex": pub.hex(), "cle_publique_sha256": hashlib.sha256(pub).hexdigest(),
            "cle_privee_sur_disque": False, "export_cle_privee_autorise": False,
            "detection_materielle": T.detection_materielle(),
            "scellements": entrees,
            "s69_s70_s71_s72_scellements_non_modifies_par_s73": True,
            "note_s70_vivant": ("S70 vivant 25/27 : les 2 fichiers divergents (journal_oubli_lora.jsonl, episodes_lora_poids.json) sont couverts par les contrats de divergence S73 ; "
                                "S70 instantane scelle 5dfbe3f reste 27/27 ; aucun sceau S70 reecrit"),
        }
        C.write_json(SEAL_PATH, doc)
        return doc
    finally:
        T.fermer(hkey)
        T.fermer(hprov)


def verifier_scellement_s73(doc: dict | None = None) -> dict:
    doc = doc or C.load_json(SEAL_PATH, {}) or {}
    pub = bytes.fromhex(doc.get("cle_publique_eccpublicblob_hex") or "")
    res = []
    for e in doc.get("scellements") or []:
        ok = T.verifier_entree(ROOT / e.get("fichier", ""), e, pub)
        res.append({"fichier": e.get("fichier"), "ok": ok, "sha256": e.get("sha256")})
    return {"ok": bool(res and all(x["ok"] for x in res)), "n": len(res), "entrees": res,
            "cle_publique_sha256": doc.get("cle_publique_sha256")}


def verifier_anterieurs() -> dict:
    """Lecture seule des 96 sceaux anterieurs (S69 19, S70 27, S71 21, S72 29)."""
    seals = {
        "S69": ROOT / "data/lab/s69/scellement/scellements_tpm.json",
        "S70": ROOT / "data/lab/s70/scellement/scellements_tpm.json",
        "S71": ROOT / "data/lab/s71/scellement/scellements_tpm.json",
        "S72": ROOT / "data/lab/s72/scellement/scellements_tpm.json",
    }
    sha_avant = {k: C.sha256_file(p) for k, p in seals.items()}
    tiers = T72.verifier_tiers()
    s72v = T72.verifier_scellement_s72()
    sha_apres = {k: C.sha256_file(p) for k, p in seals.items()}
    s69 = tiers["s69"]
    s70_inst = tiers["s70_instantane_scelle"]
    s70_viv = tiers["s70_vivant"]
    s71 = tiers["s71"]
    s72 = {
        "artefacts_scelles": s72v.get("n"),
        "n_valides": sum(1 for x in s72v.get("entrees") or [] if x.get("ok")),
        "tous_valides": s72v.get("ok") is True and s72v.get("n") == 29,
        "scellements_inchanges": sha_avant["S72"] == sha_apres["S72"],
        "scellements_tpm_sha256": sha_avant["S72"],
    }
    total = sum(x.get("artefacts_scelles") or 0 for x in (s69, s72, s71)) + (s70_inst.get("n") or 0)
    return {
        "s69": s69,
        "s70_instantane_scelle": s70_inst,
        "s70_vivant": s70_viv,
        "s71": s71,
        "s72": s72,
        "total_sceaux_anterieurs": total,
        "scellements_inchanges": bool(tiers.get("scellements_s69_s70_s71_inchanges") and sha_avant["S72"] == sha_apres["S72"]),
        "sha256_scellements_avant": sha_avant,
        "sha256_scellements_apres": sha_apres,
        "note": "lecture seule : aucun fichier de scellement S69/S70/S71/S72 n'est reecrit par S73",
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
    verif_reel = verifier_scellement_s73(doc)
    cle_doc_ok = bool(doc.get("cle_publique_sha256") == hashlib.sha256(pub_reelle).hexdigest())
    tous_scellements_valides = bool(cle_doc_ok and doc.get("scellements") and verif_reel.get("ok")
                                    and all(e.get("verification_par_cle_publique") for e in doc.get("scellements", [])))
    anter = verifier_anterieurs()
    s69 = anter["s69"]
    s70_inst = anter["s70_instantane_scelle"]
    s70_viv = anter["s70_vivant"]
    s71 = anter["s71"]
    s72 = anter["s72"]

    tmp = Path(tempfile.mkdtemp(prefix="s73_tpm_"))
    nom_test = "NumeniaS73_Test_" + secrets.token_hex(4)
    nom_autre = "NumeniaS73_Autre_" + secrets.token_hex(4)
    ct = {}
    try:
        f = tmp / "artefact.txt"
        f.write_text("contenu scelle S73 par TPM\n", encoding="utf-8")
        hp, hk, _ = T.ouvrir_ou_creer_cle(nom_test)
        pub1 = T.exporter_public(hk)
        sig1 = T.signer_fichier(hk, f)
        ct["original_valide"] = T.verifier_entree(f, sig1, pub1)
        f.write_text("contenu scelle S73 par TPM\ncontrevenu\n", encoding="utf-8")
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
    s69_ok = bool(s69.get("tous_valides") and s69.get("scellements_inchanges") and s69.get("artefacts_scelles") == 19)
    s71_ok = bool(s71.get("tous_valides") and s71.get("scellements_inchanges") and s71.get("artefacts_scelles") == 21)
    s72_ok = bool(s72.get("tous_valides") and s72.get("scellements_inchanges") and s72.get("artefacts_scelles") == 29)
    s70_inst_ok = bool(s70_inst.get("ok") is True and s70_inst.get("n") == 27 and s70_inst.get("n_valides") == 27)
    s70_viv_ok = bool(s70_viv.get("n") == 27 and s70_viv.get("n_valides") == 25
                      and sorted(s70_viv.get("fichiers_non_valides") or []) == sorted(FICHIERS_S70_DIVERGENTS))
    res = {
        "schema": "numenia.s73.scellement.tpm.preuves/1", "session": C.SESSION, "date": C.now_iso(),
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
        "sceaux_anterieurs_lecture_seule": {
            "total_sceaux_scannes": anter["total_sceaux_anterieurs"],
            "s69": {**s69, "note": "lecture seule : les 19 sceaux S69 ne sont jamais reecrits par S73"},
            "s70_instantane_scelle": {**{k: v for k, v in s70_inst.items() if k != "entrees"},
                                      "note": f"instantane scelle git {REF_S70} : 27/27 valides, lecture seule"},
            "s70_vivant": s70_viv,
            "s71": {**s71, "note": "lecture seule : les 21 sceaux S71 ne sont jamais reecrits par S73"},
            "s72": {**s72, "note": "lecture seule : les 29 sceaux S72 ne sont jamais reecrits par S73"},
            "scellements_s69_s70_s71_s72_inchanges": anter["scellements_inchanges"],
            "sha256_scellements_avant": anter["sha256_scellements_avant"],
            "sha256_scellements_apres": anter["sha256_scellements_apres"],
        },
        "contre_test_sandbox_cle_test": ct,
        "contre_test_ok": ok_ct,
        "limite": "la cle privee reste dans le TPM local de cette machine : un acteur qui controle physiquement le TPM et la session Windows proprietaire peut l'utiliser ; la cle ne peut pas etre lue ni resceler hors TPM",
        "ok": bool(non_exportable and tous_scellements_valides and ok_ct and s69_ok and s71_ok and s72_ok and s70_inst_ok and s70_viv_ok
                   and detection.get("tpm_detecte") and cle_doc_ok and doc.get("scellements")),
    }
    C.write_json(PREUVES_PATH, res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="S73 — scellement TPM 2.0 des artefacts S73.")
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
                                            "cle_privee_non_exportable", "contre_test_ok", "sceaux_anterieurs_lecture_seule",
                                            "contre_test_sandbox_cle_test")}, ensure_ascii=False, indent=1))
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
