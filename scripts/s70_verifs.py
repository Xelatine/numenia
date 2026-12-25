#!/usr/bin/env python3
"""S70 — execution reelle des verificateurs S67, S68, S69 + runtime, avec donnees restaurees a l'identique.

Les verificateurs S67/S68/S69 reecrivent leurs fichiers de preuve : on prend un
snapshot complet de data/lab/s67, s68, s69 avant, on execute, puis on restaure
et on compare les hash d'arbre avant/apres (les 19 artefacts scelles S69 restent
inchanges a l'octet).  Les resultats frais sont ecrits dans data/lab/s70/.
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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402

LAB = C.LAB
DIRS = {"s67": ROOT / "data/lab/s67", "s68": ROOT / "data/lab/s68", "s69": ROOT / "data/lab/s69"}
ATTENDUS_S67 = {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11}
ATTENDUS_S68 = {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12}
ATTENDUS_S69 = {"pont": 6, "nuits": 5, "dettes": 4, "contraintes": 12}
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


def _exec(nom: str, cmd: list[str], timeout: int = 420) -> dict:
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


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="s70_verifs_"))
    backups = {}
    avant = {}
    for k, d in DIRS.items():
        avant[k] = _tree_hash(d)
        b = tmp / k
        shutil.copytree(d, b)
        backups[k] = b
    seals_avant = C.sha256_file(ROOT / "data/lab/s69/scellement/scellements_tpm.json")

    def _restaurer() -> None:
        for kk, dd in DIRS.items():
            if dd.exists():
                shutil.rmtree(dd)
            shutil.copytree(backups[kk], dd)

    try:
        res67, res68, res69, rt = {}, {}, {}, None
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
            if nom == "contraintes":
                # Marqueur de l'execution reelle : le resultat de S69 contraintes est capture avant restauration.
                r = _exec(nom, cmd, timeout=600)
                d = _json_depuis_sortie(r["sortie_tail"]) or {}
                s69_ctrl = d.get("controles")
            r = _exec(nom, cmd, timeout=600) if nom != "contraintes" else r
            res69[nom] = {"ok": r["ok"], "n_pass": r["n_pass"], "n_echec": r["n_echec"], "echecs": r["echecs"],
                          "duree_s": r["duree_s"], "code_retour": r["code_retour"], "erreur_tail": r["erreur_tail"] if not r["ok"] else ""}
        rrt = _exec("runtime", ["s70_runtime.py"], timeout=300)
        rt = C.load_json(LAB / "runtime_retest.json", {}) or {}
        rt["ok"] = bool(rt.get("ok") is True and rrt["code_retour"] == 0)
    finally:
        for k, d in DIRS.items():
            if d.exists():
                shutil.rmtree(d)
            shutil.copytree(backups[k], d)
        shutil.rmtree(tmp, ignore_errors=True)
    apres = {k: _tree_hash(d) for k, d in DIRS.items()}
    seals_apres = C.sha256_file(ROOT / "data/lab/s69/scellement/scellements_tpm.json")
    restauration = {k: {"hash_avant": avant[k][0], "hash_apres": apres[k][0], "n_avant": avant[k][1], "n_apres": apres[k][1],
                        "restaure_identique": bool(avant[k] == apres[k])} for k in DIRS}
    restauration["s69_scellements_tpm_sha_avant"] = seals_avant
    restauration["s69_scellements_tpm_sha_apres"] = seals_apres
    restauration["s69_scellements_tpm_inchanges"] = bool(seals_avant == seals_apres)
    now = C.now_iso()
    docs = []
    for nom, res, att in (("verifs_s67", res67, ATTENDUS_S67), ("verifs_s68", res68, ATTENDUS_S68), ("verifs_s69", res69, ATTENDUS_S69)):
        ok = bool(all(res.get(k, {}).get("ok") is True and res.get(k, {}).get("n_pass") == n for k, n in att.items()))
        doc = {"schema": f"numenia.s70.verifs.{nom}/1", "session": C.SESSION, "date": now,
               "source": f"execution reelle des {len(att)} verificateurs {nom.split('_')[1].upper()} pendant S70 (donnees restaurees a l'identique apres)",
               "attendus": att, "ok": ok, **res}
        C.write_json(LAB / f"{nom}.json", doc)
        docs.append((nom, ok, {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res.items()}))
    C.write_json(LAB / "runtime_retest.json", rt)
    C.write_json(LAB / "verifs_restauration.json", {"schema": "numenia.s70.verifs.restauration/1", "session": C.SESSION, "date": now,
                                                    "restauration": restauration})
    C.journaliser(
        "S70-verifs-s67-s68-s69-runtime",
        f"verificateurs re-executes en S70 : S67 {sum(1 for k in ATTENDUS_S67 if res67.get(k,{}).get('ok'))}/6, "
        f"S68 {sum(1 for k in ATTENDUS_S68 if res68.get(k,{}).get('ok'))}/6, S69 {sum(1 for k in ATTENDUS_S69 if res69.get(k,{}).get('ok'))}/4, "
        f"runtime={rt.get('ok')} ; donnees s67/s68/s69 restaurees a l'identique={all(restauration[k]['restaure_identique'] for k in DIRS)} ; "
        f"scellements S69 inchanges={restauration['s69_scellements_tpm_inchanges']}",
        [LAB / "verifs_s67.json", LAB / "verifs_s68.json", LAB / "verifs_s69.json", LAB / "runtime_retest.json", LAB / "verifs_restauration.json"],
        {"s67": res67, "s68": res68, "s69": res69, "runtime_ok": rt.get("ok")},
    )
    out = {"verifs": {n: o for n, o, _ in docs}, "s67": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res67.items()},
           "s68": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res68.items()},
           "s69": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res69.items()},
           "runtime_ok": rt.get("ok"), "restauration_identique": all(restauration[k]["restaure_identique"] for k in DIRS),
           "s69_scellements_inchanges": restauration["s69_scellements_tpm_inchanges"]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    ok = all(o for _, o, _ in docs) and bool(rt.get("ok")) and all(restauration[k]["restaure_identique"] for k in DIRS)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
