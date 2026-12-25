#!/usr/bin/env python3
"""S69 C2 — A1-12 : scellement par CLE MATERIELLE TPM 2.0 (non exportable).

Le TPM 2.0 de la machine (peripherique de securite Windows) expose le fournisseur
CNG "Microsoft Platform Crypto Provider".  Une cle ECDSA P-256 persistee est
creee DANS le TPM ; la cle privee ne sort jamais du materiel (export refuse).
Chaque artefact est scelle par SHA-256 + signature ECDSA P-256 TPM ; la cle
publique (ECCPUBLICBLOB) est publiee dans le scellement pour verification.

Contre-tests : alteration detectee ; signature d'une autre cle refusee ; cle de
test supprimee du TPM -> signer refuse (retrait de la cle = refus) ; export de
la cle privee refuse (non exportable).  100 % hors ligne.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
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
import s69_common as C  # noqa: E402

DIR = C.LAB / "scellement"
SEAL_PATH = DIR / "scellements_tpm.json"
PREUVES_PATH = DIR / "preuves_tpm.json"
PROVIDER = "Microsoft Platform Crypto Provider"
ALGO = "ECDSA_P256"
KEY_NAME = "NumeniaS69_Sceau"
BLOB_PUB = "ECCPUBLICBLOB"
BLOB_PRIV = "ECCPRIVATEBLOB"

ARTEFACTS = [
    "data/lab/s69/pont/diagnostic_mesure18.json",
    "data/lab/s69/pont/schemas_structurels.json",
    "data/lab/s69/compteur/critere.json",
    "data/lab/s69/compteur/sessions.json",
    "data/lab/s69/compteur/tendance.json",
    "data/lab/s69/compteur/ablation.json",
    "data/lab/s69/nuits/courbe_cumulee.json",
    "data/lab/s69/nuits/audit_episodes_cycle2.json",
    "data/lab/s69/nuits/tri_episodes_lora_sandbox.json",
    "data/lab/s69/dettes.json",
    "data/lab/s69/partie_a_pont.json",
    "data/lab/s69/partie_b_nuits.json",
    "data/lab/s69/partie_c_dettes.json",
    "data/lab/s69/partie_d_integrite.json",
    "data/lab/s68/preuves_visuelles/recapture_8_ecrans.json",
    "data/lab/s68/compteur/sessions.json",
    "data/lab/s68/lora/dataset.jsonl",
    "data/lab/s68/dettes.json",
    "data/lab/s69/rapport.md",
]

_ncrypt = ctypes.WinDLL("ncrypt.dll", use_last_error=True)
SEC = ctypes.c_long
PV = ctypes.c_void_p
PBYTE = ctypes.POINTER(ctypes.c_ubyte)
PDWORD = ctypes.POINTER(wt.DWORD)

_ncrypt.NCryptOpenStorageProvider.argtypes = [ctypes.POINTER(PV), ctypes.c_wchar_p, wt.DWORD]
_ncrypt.NCryptOpenStorageProvider.restype = SEC
_ncrypt.NCryptCreatePersistedKey.argtypes = [PV, ctypes.POINTER(PV), ctypes.c_wchar_p, ctypes.c_wchar_p, wt.DWORD, wt.DWORD]
_ncrypt.NCryptCreatePersistedKey.restype = SEC
_ncrypt.NCryptOpenKey.argtypes = [PV, ctypes.POINTER(PV), ctypes.c_wchar_p, wt.DWORD, wt.DWORD]
_ncrypt.NCryptOpenKey.restype = SEC
_ncrypt.NCryptFinalizeKey.argtypes = [PV, wt.DWORD]
_ncrypt.NCryptFinalizeKey.restype = SEC
_ncrypt.NCryptSignHash.argtypes = [PV, PV, PBYTE, wt.DWORD, PBYTE, wt.DWORD, PDWORD, wt.DWORD]
_ncrypt.NCryptSignHash.restype = SEC
_ncrypt.NCryptVerifySignature.argtypes = [PV, PV, PBYTE, wt.DWORD, PBYTE, wt.DWORD, wt.DWORD]
_ncrypt.NCryptVerifySignature.restype = SEC
_ncrypt.NCryptExportKey.argtypes = [PV, PV, ctypes.c_wchar_p, PV, PBYTE, wt.DWORD, PDWORD, wt.DWORD]
_ncrypt.NCryptExportKey.restype = SEC
_ncrypt.NCryptImportKey.argtypes = [PV, PV, ctypes.c_wchar_p, PV, ctypes.POINTER(PV), PBYTE, wt.DWORD, wt.DWORD]
_ncrypt.NCryptImportKey.restype = SEC
_ncrypt.NCryptDeleteKey.argtypes = [PV, wt.DWORD]
_ncrypt.NCryptDeleteKey.restype = SEC
_ncrypt.NCryptFreeObject.argtypes = [PV]
_ncrypt.NCryptFreeObject.restype = SEC
_ncrypt.NCryptGetProperty.argtypes = [PV, ctypes.c_wchar_p, PBYTE, wt.DWORD, PDWORD, wt.DWORD]
_ncrypt.NCryptGetProperty.restype = SEC


def _buf(n: int):
    return (ctypes.c_ubyte * n)()


def _pbytes(b: bytes):
    return (ctypes.c_ubyte * len(b)).from_buffer_copy(b)


class TpmErreur(RuntimeError):
    pass


def ouvrir_provider() -> int:
    h = PV()
    r = _ncrypt.NCryptOpenStorageProvider(ctypes.byref(h), PROVIDER, 0)
    if r != 0:
        raise TpmErreur(f"NCryptOpenStorageProvider({PROVIDER}) = 0x{r & 0xffffffff:08x}")
    return h


def fermer(handle) -> None:
    if handle:
        try:
            _ncrypt.NCryptFreeObject(handle)
        except Exception:
            pass


def cle_existe(nom: str = KEY_NAME) -> bool:
    hprov = ouvrir_provider()
    try:
        hkey = PV()
        r = _ncrypt.NCryptOpenKey(hprov, ctypes.byref(hkey), nom, 0, 0)
        if r == 0 and hkey.value:
            fermer(hkey)
            return True
        return False
    finally:
        fermer(hprov)


def ouvrir_ou_creer_cle(nom: str = KEY_NAME):
    hprov = ouvrir_provider()
    hkey = PV()
    r = _ncrypt.NCryptOpenKey(hprov, ctypes.byref(hkey), nom, 0, 0)
    if r == 0 and hkey.value:
        return hprov, hkey, "ouverte"
    r = _ncrypt.NCryptCreatePersistedKey(hprov, ctypes.byref(hkey), ALGO, nom, 0, 0)
    if r != 0:
        fermer(hprov)
        raise TpmErreur(f"NCryptCreatePersistedKey({ALGO}, {nom}) = 0x{r & 0xffffffff:08x}")
    r = _ncrypt.NCryptFinalizeKey(hkey, 0)
    if r != 0:
        fermer(hkey)
        fermer(hprov)
        raise TpmErreur(f"NCryptFinalizeKey = 0x{r & 0xffffffff:08x}")
    return hprov, hkey, "creee"


def ouvrir_cle_existante(nom: str = KEY_NAME):
    """Ouvre une cle SANS la creer : si elle a ete retiree du TPM, refus explicite."""
    hprov = ouvrir_provider()
    hkey = PV()
    r = _ncrypt.NCryptOpenKey(hprov, ctypes.byref(hkey), nom, 0, 0)
    if r != 0 or not hkey.value:
        fermer(hprov)
        raise TpmErreur(f"cle absente du TPM ({nom}) : 0x{r & 0xffffffff:08x} — signature refusee")
    return hprov, hkey


def signer_hash(hkey, digest: bytes) -> bytes:
    if len(digest) != 32:
        raise ValueError("digest SHA-256 attendu (32 octets)")
    buf = _buf(64)
    cb = wt.DWORD(64)
    r = _ncrypt.NCryptSignHash(hkey, None, _pbytes(digest), 32, buf, cb.value, ctypes.byref(cb), 0)
    if r != 0:
        raise TpmErreur(f"NCryptSignHash = 0x{r & 0xffffffff:08x}")
    return bytes(buf[: cb.value])


def exporter_public(hkey) -> bytes:
    cb = wt.DWORD(0)
    r = _ncrypt.NCryptExportKey(hkey, None, BLOB_PUB, None, None, 0, ctypes.byref(cb), 0)
    if cb.value <= 0:
        raise TpmErreur(f"NCryptExportKey(public) taille = 0x{r & 0xffffffff:08x}")
    buf = _buf(cb.value)
    r = _ncrypt.NCryptExportKey(hkey, None, BLOB_PUB, None, buf, cb.value, ctypes.byref(cb), 0)
    if r != 0:
        raise TpmErreur(f"NCryptExportKey(public) = 0x{r & 0xffffffff:08x}")
    return bytes(buf[: cb.value])


def tenter_exporter_prive(hkey) -> dict:
    cb = wt.DWORD(0)
    r = _ncrypt.NCryptExportKey(hkey, None, BLOB_PRIV, None, None, 0, ctypes.byref(cb), 0)
    return {"code": int(r & 0xffffffff), "refuse": bool(r != 0), "octets_attendus": int(cb.value)}


def verifier_signature(pub_blob: bytes, digest: bytes, signature: bytes) -> bool:
    hprov = ouvrir_provider()
    hkey = PV()
    try:
        r = _ncrypt.NCryptImportKey(hprov, None, BLOB_PUB, None, ctypes.byref(hkey), _pbytes(pub_blob), len(pub_blob), 0)
        if r != 0 or not hkey.value:
            return False
        r = _ncrypt.NCryptVerifySignature(hkey, None, _pbytes(digest), len(digest), _pbytes(signature), len(signature), 0)
        return bool(r == 0)
    finally:
        fermer(hkey)
        fermer(hprov)


def supprimer_cle(nom: str) -> dict:
    hprov = ouvrir_provider()
    hkey = PV()
    try:
        r = _ncrypt.NCryptOpenKey(hprov, ctypes.byref(hkey), nom, 0, 0)
        if r != 0 or not hkey.value:
            return {"supprimee": False, "code": int(r & 0xffffffff)}
        r = _ncrypt.NCryptDeleteKey(hkey, 0)
        return {"supprimee": bool(r == 0), "code": int(r & 0xffffffff)}
    finally:
        fermer(hprov)


def signer_fichier(hkey, path) -> dict:
    p = Path(path)
    digest = hashlib.sha256(p.read_bytes()).digest()
    sig = signer_hash(hkey, digest)
    return {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "digest_sha256": digest.hex(),
            "signature_ecdsa_p256": sig.hex(), "algorithme": "ECDSA-P256 + SHA-256 (cle TPM 2.0 non exportable)"}


def verifier_entree(path, entree: dict, pub_blob: bytes) -> bool:
    p = Path(path)
    if not p.exists():
        return False
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != entree.get("sha256"):
        return False
    try:
        sig = bytes.fromhex(entree.get("signature_ecdsa_p256") or "")
    except ValueError:
        return False
    return verifier_signature(pub_blob, hashlib.sha256(data).digest(), sig)


def detection_materielle() -> dict:
    ps = ("Get-PnpDevice -Class SecurityDevices -ErrorAction SilentlyContinue | "
          "Select-Object -ExpandProperty FriendlyName")
    try:
        p = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        noms = [x.strip() for x in (p.stdout or "").splitlines() if x.strip()]
    except Exception as exc:
        noms = []
        p = None
    tpm_nom = next((n for n in noms if "plateforme" in n.lower() or "platform" in n.lower() or "tpm" in n.lower() or "trusted" in n.lower()), None)
    return {
        "fournisseur_cng": PROVIDER, "algorithme": ALGO,
        "peripheriques_securite": noms, "tpm_detecte": bool(tpm_nom), "tpm_nom": tpm_nom,
        "aucune_yubikey_fido": not any(k in " ".join(noms).lower() for k in ("yubikey", "yubico", "fido", "security key")),
        "methode_detection": "Get-PnpDevice -Class SecurityDevices + ouverture reelle du fournisseur CNG " + PROVIDER,
        "code_retour_ps": None if p is None else p.returncode,
    }


def sceller_artefacts(relpaths=None, nom_cle: str = KEY_NAME) -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    hprov, hkey, etat = ouvrir_ou_creer_cle(nom_cle)
    try:
        pub = exporter_public(hkey)
        entrees = []
        for rp in (relpaths or ARTEFACTS):
            f = ROOT / rp
            if not f.exists():
                continue
            inf = signer_fichier(hkey, f)
            entrees.append({"fichier": C.rel(f), **inf, "scelle_le": C.now_iso(),
                            "verification_par_cle_publique": verifier_signature(
                                pub, hashlib.sha256(f.read_bytes()).digest(), bytes.fromhex(inf["signature_ecdsa_p256"]))})
        doc = {
            "schema": "numenia.s69.scellement.tpm/1", "session": C.SESSION, "date": C.now_iso(),
            "methode": "signature ECDSA P-256 par cle persistee DANS le TPM 2.0 (fournisseur CNG Microsoft Platform Crypto Provider) ; cle privee non exportable, jamais sur disque ; SHA-256 de chaque artefact signe ; cle publique publiee pour verification",
            "fournisseur_cng": PROVIDER, "algorithme": ALGO, "cle_nom": nom_cle, "cle_etat": etat,
            "cle_publique_eccpublicblob_hex": pub.hex(), "cle_publique_sha256": hashlib.sha256(pub).hexdigest(),
            "cle_privee_sur_disque": False, "export_cle_privee_autorise": False,
            "detection_materielle": detection_materielle(),
            "avertissement": None,
            "scellements": entrees,
        }
        C.write_json(SEAL_PATH, doc)
        return doc
    finally:
        fermer(hkey)
        fermer(hprov)


def verifier_scellement(doc: dict | None = None) -> dict:
    doc = doc or C.load_json(SEAL_PATH, {}) or {}
    pub = bytes.fromhex(doc.get("cle_publique_eccpublicblob_hex") or "")
    res = []
    for e in doc.get("scellements") or []:
        ok = verifier_entree(ROOT / e.get("fichier", ""), e, pub)
        res.append({"fichier": e.get("fichier"), "ok": ok, "sha256": e.get("sha256")})
    return {"ok": bool(res and all(x["ok"] for x in res)), "n": len(res), "entrees": res,
            "cle_publique_sha256": doc.get("cle_publique_sha256")}


def tests(nom_cle_reelle: str = KEY_NAME, reseeller: bool = False) -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    # 1) Cle reelle : en verification (defaut) on OUVRE la cle existante, sans creation ni rescellement.
    if reseeller:
        hprov_r, hkey_r, etat_cle = ouvrir_ou_creer_cle(nom_cle_reelle)
    else:
        hprov_r, hkey_r = ouvrir_cle_existante(nom_cle_reelle)
        etat_cle = "existante (verification lecture seule)"
    try:
        pub_reelle = exporter_public(hkey_r)
        export_prive_reel = tenter_exporter_prive(hkey_r)
        non_exportable = bool(export_prive_reel["refuse"])
    finally:
        fermer(hkey_r)
        fermer(hprov_r)
    doc = sceller_artefacts(nom_cle=nom_cle_reelle) if reseeller else (C.load_json(SEAL_PATH, {}) or {})
    verif_reel = verifier_scellement(doc)
    cle_doc_ok = bool(doc.get("cle_publique_sha256") == hashlib.sha256(pub_reelle).hexdigest())
    tous_scellements_valides = bool(cle_doc_ok and doc.get("scellements") and verif_reel.get("ok")
                                    and all(e.get("verification_par_cle_publique") for e in doc.get("scellements", [])))

    # 2) Contre-tests en sandbox avec une cle TPM de test (creee puis SUPPRIMEE du TPM).
    tmp = Path(tempfile.mkdtemp(prefix="s69_tpm_"))
    nom_test = "NumeniaS69_Test_" + secrets.token_hex(4)
    nom_autre = "NumeniaS69_Autre_" + secrets.token_hex(4)
    ct = {}
    try:
        f = tmp / "artefact.txt"
        f.write_text("contenu scelle S69 par TPM\n", encoding="utf-8")
        hp, hk, _ = ouvrir_ou_creer_cle(nom_test)
        pub1 = exporter_public(hk)
        sig1 = signer_fichier(hk, f)
        ct["original_valide"] = verifier_entree(f, sig1, pub1)
        # Alteration
        f.write_text("contenu scelle S69 par TPM\ncontrevenu\n", encoding="utf-8")
        ct["alteration_detectee"] = verifier_entree(f, sig1, pub1) is False
        # Une autre cle TPM ne peut pas produire la meme signature valide
        hp2, hk2, _ = ouvrir_ou_creer_cle(nom_autre)
        pub2 = exporter_public(hk2)
        sig2 = signer_fichier(hk2, f)
        ct["signature_autre_cle_refusee"] = verifier_entree(f, sig2, pub1) is False and verifier_entree(f, sig2, pub2) is True
        ct["export_cle_privee_test_refuse"] = bool(tenter_exporter_prive(hk2)["refuse"])
        fermer(hk2)
        fermer(hp2)
        fermer(hk)
        fermer(hp)
        # Retrait de la cle du TPM -> signer refuse
        sup = supprimer_cle(nom_test)
        refus_apres_retrait = None
        try:
            hp3, hk3 = ouvrir_cle_existante(nom_test)
            fermer(hk3)
            fermer(hp3)
            refus_apres_retrait = False
        except TpmErreur as exc:
            refus_apres_retrait = True
            ct["message_refus_apres_retrait"] = str(exc)
        ct["retrait_cle_supprimee"] = sup
        ct["signature_refusee_apres_retrait"] = refus_apres_retrait
        supprimer_cle(nom_autre)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    detection = detection_materielle()
    ok_ct = bool(ct.get("original_valide") and ct.get("alteration_detectee") and ct.get("signature_autre_cle_refusee")
                 and ct.get("export_cle_privee_test_refuse") and ct.get("signature_refusee_apres_retrait")
                 and ct.get("retrait_cle_supprimee", {}).get("supprimee"))
    res = {
        "schema": "numenia.s69.scellement.tpm.preuves/1", "session": C.SESSION, "date": C.now_iso(),
        "mode": "scellement" if reseeller else "verification_lecture_seule",
        "scellements_modifies_par_verification": False,
        "scellements_fichier_date": doc.get("date"),
        "fournisseur_cng": PROVIDER, "algorithme": ALGO, "cle_reelle": nom_cle_reelle, "cle_reelle_etat": etat_cle,
        "detection_materielle": detection,
        "cle_publique_sha256": hashlib.sha256(pub_reelle).hexdigest(),
        "cle_privee_non_exportable": non_exportable, "tentative_export_privee_reelle": export_prive_reel,
        "artefacts_scelles": len(doc.get("scellements") or []),
        "tous_scellements_reels_valides": tous_scellements_valides,
        "verifier_scellement": {"ok": verif_reel.get("ok"), "n": verif_reel.get("n")},
        "contre_test_sandbox_cle_test": ct,
        "contre_test_ok": ok_ct,
        "limite": "la cle privee reste dans le TPM local de cette machine : un acteur qui controle physiquement le TPM et la session Windows proprietaire peut l'utiliser ; la cle ne peut pas etre lue ni resceler hors TPM",
        "ok": bool(non_exportable and tous_scellements_valides and ok_ct and detection.get("tpm_detecte") and cle_doc_ok and doc.get("scellements")),
    }
    C.write_json(PREUVES_PATH, res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="S69 C2 — scellement TPM 2.0 (A1-12).")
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
        r = tests()
        print(json.dumps({k: r[k] for k in ("ok", "mode", "scellements_modifies_par_verification", "cle_reelle", "artefacts_scelles",
                                            "tous_scellements_reels_valides", "cle_privee_non_exportable", "contre_test_ok",
                                            "contre_test_sandbox_cle_test")}, ensure_ascii=False, indent=1))
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
