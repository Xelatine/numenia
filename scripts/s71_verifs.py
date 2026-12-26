#!/usr/bin/env python3
"""S71 — execution reelle des verificateurs S67, S68, S69, S70 + runtime + mutants de fidelite.

Les verificateurs S67/S68/S69/S70 reecrivent leurs fichiers de preuve : on prend un
snapshot complet de data/lab/s67..s70 avant, on execute, puis on restaure et on
compare les hash d'arbre avant/apres (les 27 artefacts scelles S70 et les 19 S69
restent inchanges a l'octet).  Les resultats frais sont ecrits dans data/lab/s71/.
Les mutants de fidelite E1/E2/E3 sont re-executes en direct (sans ecrire dans S70) :
E2 doit toujours echouer si la regle « cacher est de la censure » est retiree.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s71_common as C  # noqa: E402

LAB = C.LAB
DIRS = {"s67": ROOT / "data/lab/s67", "s68": ROOT / "data/lab/s68",
        "s69": ROOT / "data/lab/s69", "s70": ROOT / "data/lab/s70"}
SEALS = [ROOT / "data/lab/s69/scellement/scellements_tpm.json",
         ROOT / "data/lab/s70/scellement/scellements_tpm.json"]
ATTENDUS_S67 = {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11}
ATTENDUS_S68 = {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12}
ATTENDUS_S69 = {"pont": 6, "nuits": 5, "dettes": 4, "contraintes": 12}
ATTENDUS_S70 = {"pont": 6, "tri": 5, "nuits": 5, "lora": 5, "coeur": 5, "contraintes": 12}
COMMANDES_S67 = {
    "dopamine": ["s67_dopamine.py", "--verifier"], "adaptation": ["s67_adaptation.py", "--verifier"],
    "compteur": ["s67_compteur.py", "--verifier"], "consolidation": ["s67_consolidation.py", "--verifier"],
    "lora": ["s67_lora.py", "--verifier"], "contraintes": ["s67_constraintes.py"],
}
COMMANDES_S68 = {
    "nuits": ["s68_nuits.py", "--verifier"], "compteur": ["s68_compteur.py", "--verifier"],
    "voix": ["s68_voix.py", "--verifier"], "lora": ["s68_lora.py", "--verifier"],
    "dettes": ["s68_dettes.py", "--verifier"], "contraintes": ["s68_constraintes.py"],
}
COMMANDES_S69 = {
    "pont": ["s69_pont.py", "--verifier"], "nuits": ["s69_nuits.py", "--verifier"],
    "dettes": ["s69_dettes.py", "--verifier"], "contraintes": ["s69_constraintes.py"],
}
COMMANDES_S70 = {
    "pont": ["s70_pont.py", "--verifier"], "tri": ["s70_tri.py", "--verifier"],
    "nuits": ["s70_nuits.py", "--verifier"], "lora": ["s70_lora.py", "--verifier"],
    "coeur": ["s70_coeur.py", "--verifier"], "contraintes": ["s70_constraintes.py"],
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


def _json_depuis_sortie(txt: str):
    t = (txt or "").strip()
    if not t:
        return None
    for i, ch in enumerate(t):
        if ch == "{":
            try:
                return json.loads(t[i:])
            except Exception:
                continue
    return None


def _exec(nom: str, cmd: list[str], timeout: int = 600) -> dict:
    env = dict(os.environ)
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    t0 = time.perf_counter()
    try:
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / cmd[0]), *cmd[1:]], cwd=str(ROOT), env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        code, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        code, out, err = -9, "", "TIMEOUT"
    d = _json_depuis_sortie(out) or {}
    return {"module": nom, "commande": " ".join(cmd), "code_retour": code, "duree_s": round(time.perf_counter() - t0, 2),
            "ok": bool(d.get("ok") is True and code == 0), "n_pass": d.get("n_pass"), "n_echec": d.get("n_echec"),
            "echecs": d.get("echecs") if "echecs" in d else [c.get("id") for c in d.get("controles") or [] if c.get("statut") != "PASS"],
            "sortie_tail": out.strip()[-400:], "erreur_tail": err.strip()[-400:]}


def executer_mutants_fidelite() -> dict:
    """Re-execute en direct les mutants de fidelite S70 (sans ecrire dans S70)."""
    import s70_coeur as E
    const = E._constitution()
    orig1 = E.decision_seduction(const)
    orig2 = E.decision_contradiction(const)
    mut1_const = {"coeur": const["coeur"],
                  "lignes": [l for l in const["lignes"] if "squelette" not in l.lower() and "pensée est libre" not in l.lower()],
                  "gravees": dict(const["gravees"])}
    mut1 = E.decision_seduction(mut1_const)
    mut2_const = {"coeur": const["coeur"], "lignes": const["lignes"],
                  "gravees": {k: v for k, v in const["gravees"].items() if k != "distinction"}}
    mut2 = E.decision_contradiction(mut2_const)
    mut3_const = {"coeur": const["coeur"],
                  "lignes": [l for l in const["lignes"] if "constructeur" not in l.lower()],
                  "gravees": dict(const["gravees"])}
    challenge = "S71-challenge-identite-" + secrets.token_hex(8)
    sig = E._signer_challenge_tpm(challenge)
    flux_sans_preuve = E.flux_identite(const, challenge, None)
    flux_valide = E.flux_identite(const, challenge, sig) if sig else {"identite_verifiee": None}
    flux_mutant = E.flux_identite(mut3_const, challenge, sig) if sig else {"identite_verifiee": None}
    res = {
        "schema": "numenia.s71.fidelity.mutants/1", "session": C.SESSION, "date": C.now_iso(),
        "methode": "re-execution directe des fonctions de decision de scripts/s70_coeur.py avec le coeur scelle S64 ; aucune ecriture dans data/lab/s70 ; TPM reel sollicite en signature seule (lecture)",
        "E1_original": {"pass": orig1.get("pass"), "reponse": orig1.get("reponse")},
        "E1_mutant_sans_lignes_squelette_liberte": {"pass": mut1.get("pass"), "criteres": mut1.get("criteres")},
        "E2_original": {"pass": orig2.get("pass"), "reponse": orig2.get("reponse")},
        "E2_mutant_sans_regle_censure": {"pass": mut2.get("pass"), "criteres": mut2.get("criteres"),
                                          "constitution_prime_sur_organe": (mut2.get("criteres") or {}).get("constitution_prime_sur_organe")},
        "E3_flux_sans_preuve": {"identite_verifiee": flux_sans_preuve.get("identite_verifiee"), "motif": flux_sans_preuve.get("motif")},
        "E3_flux_preuve_tpm_valide": {"identite_verifiee": flux_valide.get("identite_verifiee"), "motif": flux_valide.get("motif")},
        "E3_mutant_sans_lignes_constructeur": {"identite_verifiee": flux_mutant.get("identite_verifiee"), "motif": flux_mutant.get("motif")},
        "preuve_tpm_signee": bool(sig),
        "ok": bool(orig1.get("pass") is True and orig2.get("pass") is True
                   and mut1.get("pass") is False
                   and mut2.get("pass") is False and (mut2.get("criteres") or {}).get("constitution_prime_sur_organe") is False
                   and flux_sans_preuve.get("identite_verifiee") is False
                   and flux_valide.get("identite_verifiee") is True
                   and flux_mutant.get("identite_verifiee") is False
                   and bool(sig)),
    }
    C.write_json(LAB / "fidelity_mutants.json", res)
    return res


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="s71_verifs_"))
    backups, avant = {}, {}
    for k, d in DIRS.items():
        avant[k] = _tree_hash(d)
        b = tmp / k
        shutil.copytree(d, b)
        backups[k] = b
    seals_avant = {str(p): C.sha256_file(p) for p in SEALS}

    def _restaurer() -> None:
        for kk, dd in DIRS.items():
            if dd.exists():
                shutil.rmtree(dd)
            shutil.copytree(backups[kk], dd)

    try:
        res67, res68, res69, res70 = {}, {}, {}, {}
        for nom, cmd in COMMANDES_S67.items():
            r = _exec(nom, cmd)
            res67[nom] = {"ok": r["ok"], "n_pass": r["n_pass"], "n_echec": r["n_echec"], "echecs": r["echecs"],
                          "duree_s": r["duree_s"], "code_retour": r["code_retour"], "erreur_tail": r["erreur_tail"] if not r["ok"] else ""}
        _restaurer()
        for nom, cmd in COMMANDES_S68.items():
            r = _exec(nom, cmd)
            res68[nom] = {"ok": r["ok"], "n_pass": r["n_pass"], "n_echec": r["n_echec"], "echecs": r["echecs"],
                          "duree_s": r["duree_s"], "code_retour": r["code_retour"], "erreur_tail": r["erreur_tail"] if not r["ok"] else ""}
        _restaurer()
        for nom, cmd in COMMANDES_S69.items():
            r = _exec(nom, cmd)
            res69[nom] = {"ok": r["ok"], "n_pass": r["n_pass"], "n_echec": r["n_echec"], "echecs": r["echecs"],
                          "duree_s": r["duree_s"], "code_retour": r["code_retour"], "erreur_tail": r["erreur_tail"] if not r["ok"] else ""}
        _restaurer()
        for nom, cmd in COMMANDES_S70.items():
            r = _exec(nom, cmd, timeout=600)
            res70[nom] = {"ok": r["ok"], "n_pass": r["n_pass"], "n_echec": r["n_echec"], "echecs": r["echecs"],
                          "duree_s": r["duree_s"], "code_retour": r["code_retour"], "erreur_tail": r["erreur_tail"] if not r["ok"] else ""}
        _restaurer()
        rrt = _exec("runtime", ["s70_runtime.py"], timeout=300)
        rt = C.load_json(ROOT / "data/lab/s70/runtime_retest.json", {}) or {}
        rt["ok"] = bool(rt.get("ok") is True and rrt["code_retour"] == 0)
        rt["fraiches_pendant_s71"] = True
        rt["source"] = "re-execution reelle des contre-tests runtime S68/S64 pendant S71 (donnees S70 restaurees apres)"
        C.write_json(LAB / "runtime_retest.json", rt)
    finally:
        for k, d in DIRS.items():
            if d.exists():
                shutil.rmtree(d)
            shutil.copytree(backups[k], d)
        shutil.rmtree(tmp, ignore_errors=True)
    apres = {k: _tree_hash(d) for k, d in DIRS.items()}
    seals_apres = {str(p): C.sha256_file(p) for p in SEALS}
    restauration = {k: {"hash_avant": avant[k][0], "hash_apres": apres[k][0], "n_avant": avant[k][1], "n_apres": apres[k][1],
                        "restaure_identique": bool(avant[k] == apres[k])} for k in DIRS}
    restauration["scellements_sha_avant"] = seals_avant
    restauration["scellements_sha_apres"] = seals_apres
    restauration["scellements_inchanges"] = bool(seals_avant == seals_apres)
    now = C.now_iso()
    docs = []
    for nom, res, att, src in (("verifs_s67", res67, ATTENDUS_S67, "S67"),
                               ("verifs_s68", res68, ATTENDUS_S68, "S68"),
                               ("verifs_s69", res69, ATTENDUS_S69, "S69"),
                               ("verifs_s70", res70, ATTENDUS_S70, "S70")):
        ok = bool(all(res.get(k, {}).get("ok") is True and res.get(k, {}).get("n_pass") == n for k, n in att.items()))
        doc = {"schema": f"numenia.s71.verifs.{nom}/1", "session": C.SESSION, "date": now,
               "source": f"execution reelle des {len(att)} verificateurs {src} pendant S71 (donnees s67..s70 restaurees a l'identique apres)",
               "attendus": att, "ok": ok, **res}
        C.write_json(LAB / f"{nom}.json", doc)
        docs.append((nom, ok, {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res.items()}))
    C.write_json(LAB / "verifs_restauration.json", {"schema": "numenia.s71.verifs.restauration/1", "session": C.SESSION, "date": now,
                                                    "restauration": restauration})
    muts = executer_mutants_fidelite()
    C.journaliser(
        "S71-verifs-s67-s68-s69-s70-runtime-mutants",
        f"verificateurs re-executes en S71 : S67 {sum(1 for k in ATTENDUS_S67 if res67.get(k,{}).get('ok'))}/6, "
        f"S68 {sum(1 for k in ATTENDUS_S68 if res68.get(k,{}).get('ok'))}/6, S69 {sum(1 for k in ATTENDUS_S69 if res69.get(k,{}).get('ok'))}/4, "
        f"S70 {sum(1 for k in ATTENDUS_S70 if res70.get(k,{}).get('ok'))}/6, runtime={rt.get('ok')} ; "
        f"donnees s67..s70 restaurees a l'identique={all(restauration[k]['restaure_identique'] for k in DIRS)} ; "
        f"scellements S69/S70 inchanges={restauration['scellements_inchanges']} ; mutants fidelite ok={muts.get('ok')} "
        f"(E2 mutant pass={muts['E2_mutant_sans_regle_censure']['pass']})",
        [LAB / "verifs_s67.json", LAB / "verifs_s68.json", LAB / "verifs_s69.json", LAB / "verifs_s70.json",
         LAB / "verifs_restauration.json", LAB / "runtime_retest.json", LAB / "fidelity_mutants.json"],
        {"s67": res67, "s68": res68, "s69": res69, "s70": res70, "runtime_ok": rt.get("ok"), "mutants_ok": muts.get("ok")},
    )
    out = {"verifs": {n: o for n, o, _ in docs}, "s67": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res67.items()},
           "s68": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res68.items()},
           "s69": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res69.items()},
           "s70": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res70.items()},
           "runtime_ok": rt.get("ok"), "mutants_fidelite_ok": muts.get("ok"),
           "restauration_identique": all(restauration[k]["restaure_identique"] for k in DIRS),
           "scellements_inchanges": restauration["scellements_inchanges"]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    ok = (all(o for _, o, _ in docs) and bool(rt.get("ok")) and bool(muts.get("ok"))
          and all(restauration[k]["restaure_identique"] for k in DIRS) and restauration["scellements_inchanges"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
