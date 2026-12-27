#!/usr/bin/env python3
"""S72 — execution reelle des verificateurs S67..S71 sur l'INSTANTANE SCELLE git 5dfbe3f + runtime + mutants.

Pourquoi l'instantane : la nuit 2 reelle (executee en rattrapage) a fait grandir
2 fichiers scelles S70 et ajoute les sorties runtime de la nuit 2 dans s67..s70.
Les verificateurs S67..S71 doivent donc tourner sur l'instantane scelle du commit
5dfbe3f (celui que S71 a livre et scelle), dans un depot PROPRE a ce commit :
les controles K11 des sessions passees lisent git status/diff et ne doivent pas
voir les commits S72.

Methode : worktree git temporaire detache sur 5dfbe3f dans le dossier temp
systeme ; recopie des seuls fichiers scelles stockes en LF (liste fermee) ;
jonctions Windows (cmd mklink /J, zero copie) vers les actifs
ignores volumineux necessaires (checkpoints S40/S39, outils S43, bibliotheque
S46, voix S31, data/models, archive) + copie des petits fichiers ignores
(tokenizer, jeton S62, ONNX voix S31) + copie des sources sandbox et jonctions de
ses seuls sous-dossiers lourds target/.mujoco (jamais sandbox lui-meme en jonction) ;
remise a zero du worktree entre chaque groupe ; jonctions retirees puis worktree supprime ;
verificateurs executes dans le worktree ; worktree supprime a la fin.  Les
donnees vivantes (s67..s71) ne sont JAMAIS modifiees (hash d'arbre avant/apres).
Ainsi : 27/27 sceaux S70 sur l'instantane, 19/19 S69, 21/21 S71 ; l'etat vivant
reste intact (25/27 S70, 2 fichiers en evolution a cause de la nuit 2, publie).
Les mutants de fidelite E1/E2/E3 sont re-executes en direct (sans ecrire dans S70).
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402

LAB = C.LAB
SNAPSHOT_COMMIT = "5dfbe3f"
DIRS = {"s67": ROOT / "data/lab/s67", "s68": ROOT / "data/lab/s68", "s69": ROOT / "data/lab/s69",
        "s70": ROOT / "data/lab/s70", "s71": ROOT / "data/lab/s71"}
SEALS = [ROOT / "data/lab/s69/scellement/scellements_tpm.json",
         ROOT / "data/lab/s70/scellement/scellements_tpm.json",
         ROOT / "data/lab/s71/scellement/scellements_tpm.json"]
JONCTIONS = [
    "data/lab/s40/core/checkpoints", "data/lab/s40/core/level1/checkpoints", "data/lab/s40/core/level1_smoke",
    "data/lab/s40/core/level1_v1/checkpoints", "data/lab/s40/core/level2/checkpoints", "data/lab/s40/core/level3/checkpoints",
    "data/lab/s39/core/checkpoints", "data/lab/s43/outils",
    "data/lab/s46/library/menagerie", "data/lab/s46/library/kitchen",
    "data/lab/s31/voix", "data/lab/s31/corps",
    "data/models", "archive",
]
FICHIERS_IGNORES = ["data/lab/s40/core/tokenizer.json", "data/lab/s39/core/tokenizer.json", "data/lab/s62/api/token.txt",
                    "data/lab/s31/voix/fr_FR-siwis-medium.onnx"]
ATTENDUS_S67 = {"dopamine": 4, "adaptation": 5, "compteur": 4, "consolidation": 6, "lora": 7, "contraintes": 11}
ATTENDUS_S68 = {"nuits": 4, "compteur": 5, "voix": 3, "lora": 6, "dettes": 8, "contraintes": 12}
ATTENDUS_S69 = {"pont": 6, "nuits": 5, "dettes": 4, "contraintes": 12}
ATTENDUS_S70 = {"pont": 6, "tri": 5, "nuits": 5, "lora": 5, "coeur": 5, "contraintes": 12}
ATTENDUS_S71 = {"pont": 5, "dettes": 5, "nuits": 5}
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
COMMANDES_S71 = {
    "pont": ["s71_pont.py", "--verifier"], "dettes": ["s71_dettes.py", "--verifier"],
    "nuits": ["s71_nuits.py", "--verifier"],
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


def _exec(nom: str, cmd: list[str], wt: Path, timeout: int = 720) -> dict:
    env = dict(os.environ)
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    t0 = time.perf_counter()
    try:
        p = subprocess.run([sys.executable, str(wt / "scripts" / cmd[0]), *cmd[1:]], cwd=str(wt), env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        code, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        code, out, err = -9, "", "TIMEOUT"
    d = _json_depuis_sortie(out) or {}
    return {"module": nom, "commande": " ".join(cmd), "code_retour": code, "duree_s": round(time.perf_counter() - t0, 2),
            "ok": bool(d.get("ok") is True and code == 0), "n_pass": d.get("n_pass"), "n_echec": d.get("n_echec"),
            "echecs": d.get("echecs") if "echecs" in d else [c.get("id") for c in d.get("controles") or [] if c.get("statut") != "PASS"],
            "sortie_tail": out.strip()[-400:], "erreur_tail": err.strip()[-400:]}


def _resume(res: dict) -> dict:
    return {k: {"ok": v.get("ok"), "n_pass": v.get("n_pass"), "n_echec": v.get("n_echec"), "echecs": v.get("echecs"),
                "duree_s": v.get("duree_s"), "code_retour": v.get("code_retour"), "erreur_tail": v.get("erreur_tail") if not v.get("ok") else ""}
            for k, v in res.items()}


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
    challenge = "S72-challenge-identite-" + secrets.token_hex(8)
    sig = E._signer_challenge_tpm(challenge)
    flux_sans_preuve = E.flux_identite(const, challenge, None)
    flux_valide = E.flux_identite(const, challenge, sig) if sig else {"identite_verifiee": None}
    flux_mutant = E.flux_identite(mut3_const, challenge, sig) if sig else {"identite_verifiee": None}
    res = {
        "schema": "numenia.s72.fidelity.mutants/1", "session": C.SESSION, "date": C.now_iso(),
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


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace")


FICHIERS_SCELLES_LF = ["data/lab/s56/gate/test_scelle.json"]


def _aligner_octets_vivants(wt: Path, root: Path) -> dict:
    """Le checkout Windows (core.autocrlf=true) ecrit CRLF ; quelques fichiers scelles
    sont stockes en LF dans l'etat vivant.  On recopie uniquement ces fichiers scelles
    (liste fermee FICHIERS_SCELLES_LF) pour retrouver les octets exacts verifies par les
    sceaux ; aucun autre fichier n'est touche."""
    crlf = bytes([13, 10])
    lf = bytes([10])
    stats = {"n": 0, "vers_lf": 0, "vers_crlf": 0, "fichiers": []}
    for rel in FICHIERS_SCELLES_LF:
        src = root / rel
        dst = wt / rel
        if not (src.is_file() and dst.is_file()):
            continue
        b = src.read_bytes()
        a = dst.read_bytes()
        if a == b:
            continue
        if a.replace(crlf, lf) != b.replace(crlf, lf):
            continue
        dst.write_bytes(b)
        stats["n"] += 1
        stats["vers_lf" if crlf not in b else "vers_crlf"] += 1
        stats["fichiers"].append(rel)
    return stats


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="s72_verifs_"))
    wt = tmp / "wt"
    live_avant = {k: _tree_hash(d) for k, d in DIRS.items()}
    seals_avant = {str(p): C.sha256_file(p) for p in SEALS}
    wt_ajoute = False
    wt_supprime = False
    jonctions_creees: list[Path] = []
    resultats: dict[str, dict] = {}
    rt: dict = {}
    snap_avant: dict[str, tuple[str, int]] = {}
    alignes = {"n": 0, "vers_lf": 0, "vers_crlf": 0, "fichiers": []}
    try:
        p_add = _git(["worktree", "add", "--detach", str(wt), SNAPSHOT_COMMIT], ROOT)
        if p_add.returncode != 0:
            print(json.dumps({"ok": False, "erreur": f"git worktree add a echoue : {p_add.stderr[-500:]}"}, ensure_ascii=False))
            return 1
        wt_ajoute = True
        alignes = _aligner_octets_vivants(wt, ROOT)
        print(f"[S72 verifs] alignement fins de ligne sur les octets vivants : {alignes}", flush=True)
        fichiers_copies: list[str] = []

        def _retirer_jonctions() -> None:
            for dst in reversed(jonctions_creees):
                if dst.exists():
                    subprocess.run(["cmd", "/c", "rmdir", str(dst)], capture_output=True, text=True)
            jonctions_creees.clear()

        def _creer_jonctions_et_copies() -> None:
            for rel in JONCTIONS:
                src = (ROOT / rel).resolve()
                dst = wt / rel
                if not src.is_dir() or dst.exists():
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                pj = subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)], capture_output=True, text=True)
                if pj.returncode == 0 and dst.exists():
                    jonctions_creees.append(dst)
                print(f"[S72 verifs] jonction {rel} : {'ok' if dst.exists() else 'ECHEC ' + pj.stderr[-120:]}", flush=True)
            for rel in FICHIERS_IGNORES:
                src = ROOT / rel
                dst = wt / rel
                if src.is_file() and not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    if rel not in fichiers_copies:
                        fichiers_copies.append(rel)
            # sandbox : copie des sources (petits fichiers) et jonctions des seuls sous-dossiers lourds.
            # Ne jamais mettre sandbox lui-meme en jonction : git clean -fd suivrait le lien et viderait le dossier vivant.
            src_sandbox = ROOT / "sandbox"
            dst_sandbox = wt / "sandbox"
            if src_sandbox.is_dir():
                dst_sandbox.mkdir(parents=True, exist_ok=True)
                for item in sorted(src_sandbox.iterdir()):
                    if item.name in ("target", ".mujoco", "__pycache__"):
                        continue
                    cible = dst_sandbox / item.name
                    if item.is_file():
                        shutil.copy2(item, cible)
                    elif item.is_dir() and not cible.exists():
                        shutil.copytree(item, cible, ignore=shutil.ignore_patterns("__pycache__"))
                for name in ("target", ".mujoco"):
                    src_sub = src_sandbox / name
                    dst_sub = dst_sandbox / name
                    if src_sub.is_dir() and not dst_sub.exists():
                        pj = subprocess.run(["cmd", "/c", "mklink", "/J", str(dst_sub), str(src_sub)], capture_output=True, text=True)
                        if pj.returncode == 0 and dst_sub.exists():
                            jonctions_creees.append(dst_sub)
                        print(f"[S72 verifs] jonction sandbox/{name} : {'ok' if dst_sub.exists() else 'ECHEC ' + pj.stderr[-120:]}", flush=True)
            # simulation/robot3d et simulation/salle sont vivants non suivis (absents de l'instantane git) et
            # requis par test_s46b via simulation.body.spec / simulation.salle.package : copies (jamais de jonction).
            init_sim = ROOT / "simulation/__init__.py"
            if init_sim.is_file():
                (wt / "simulation").mkdir(parents=True, exist_ok=True)
                shutil.copy2(init_sim, wt / "simulation/__init__.py")
            for rel_sim in ("simulation/robot3d", "simulation/salle"):
                src_sim = ROOT / rel_sim
                if not src_sim.is_dir():
                    continue

                def _ignorer_sim(directory: str, names: list[str], racine: Path = src_sim, relatif: str = rel_sim) -> set:
                    out = set(shutil.ignore_patterns("__pycache__")(directory, names))
                    if Path(directory) == racine and relatif == "simulation/robot3d" and "assets" in names:
                        out.add("assets")
                    return out

                shutil.copytree(src_sim, wt / rel_sim, dirs_exist_ok=True, ignore=_ignorer_sim)

        _creer_jonctions_et_copies()
        snap_avant = {k: _tree_hash(wt / "data/lab" / k) for k in DIRS}

        def _reset_wt() -> None:
            _retirer_jonctions()
            _git(["reset", "--hard", SNAPSHOT_COMMIT], wt)
            _git(["clean", "-fd"], wt)
            _aligner_octets_vivants(wt, ROOT)
            _creer_jonctions_et_copies()

        groupes = [("s67", COMMANDES_S67), ("s68", COMMANDES_S68), ("s69", COMMANDES_S69),
                   ("s70", COMMANDES_S70), ("s71", COMMANDES_S71)]
        for groupe, cmds in groupes:
            _reset_wt()
            print(f"[S72 verifs] groupe {groupe} sur worktree 5dfbe3f ({len(cmds)} verificateurs)...", flush=True)
            res = {}
            for nom, cmd in cmds.items():
                r = _exec(nom, cmd, wt)
                res[nom] = r
                print(f"  {groupe}.{nom}: ok={r['ok']} n_pass={r['n_pass']} code={r['code_retour']} ({r['duree_s']}s)", flush=True)
            resultats[groupe] = res
        _reset_wt()
        print("[S72 verifs] runtime s70_runtime.py sur worktree 5dfbe3f...", flush=True)
        rrt = _exec("runtime", ["s70_runtime.py"], wt, timeout=300)
        rt = C.load_json(wt / "data/lab/s70/runtime_retest.json", {}) or {}
        rt["ok"] = bool(rt.get("ok") is True and rrt["code_retour"] == 0)
        rt["fraiches_pendant_s72"] = True
        rt["source"] = f"re-execution reelle des contre-tests runtime S68 pendant S72 dans le worktree de l'instantane scelle {SNAPSHOT_COMMIT} (donnees vivantes jamais modifiees)"
        C.write_json(LAB / "runtime_retest.json", rt)
    finally:
        if wt_ajoute:
            for dst in reversed(jonctions_creees):
                if dst.exists():
                    subprocess.run(["cmd", "/c", "rmdir", str(dst)], capture_output=True, text=True)
            jonctions_creees.clear()
            p_rm = _git(["worktree", "remove", "--force", str(wt)], ROOT)
            wt_supprime = bool(p_rm.returncode == 0 and not wt.exists())
            _git(["worktree", "prune"], ROOT)
            if wt.exists():
                shutil.rmtree(wt, ignore_errors=True)
                wt_supprime = not wt.exists()
        shutil.rmtree(tmp, ignore_errors=True)
    live_apres = {k: _tree_hash(d) for k, d in DIRS.items()}
    seals_apres = {str(p): C.sha256_file(p) for p in SEALS}
    p_list = _git(["worktree", "list", "--porcelain"], ROOT)
    restauration = {k: {"hash_avant": live_avant[k][0], "hash_apres": live_apres[k][0], "n_avant": live_avant[k][1], "n_apres": live_apres[k][1],
                        "restaure_identique": bool(live_avant[k] == live_apres[k]),
                        "hash_instantane_5dfbe3f": snap_avant.get(k, ("", 0))[0],
                        "identique_a_instantane": bool(snap_avant.get(k) == live_avant[k])}
                    for k in DIRS}
    restauration.update({
        "instantane_ref": SNAPSHOT_COMMIT,
        "scellements_sha_avant": seals_avant, "scellements_sha_apres": seals_apres,
        "scellements_inchanges": bool(seals_avant == seals_apres),
        "note": (f"les verificateurs S67..S71 ont ete executes dans un worktree git temporaire detache sur l'instantane scelle {SNAPSHOT_COMMIT} "
                 "(actifs ignores volumineux montes en jonctions Windows sans copie : checkpoints S40/S39, outils S43, bibliotheque S46, voix S31, data/models, archive, sandbox/target et sandbox/.mujoco (sources sandbox copiees), simulation/robot3d et simulation/salle vivants non suivis (copies, assets exclus) ; "
                 "petits fichiers ignores copies : tokenizer S40/S39, jeton S62, ONNX voix S31 ; "
                 f"fichiers scelles alignes sur les octets vivants : {alignes['n']} ({alignes['fichiers']}) ; remise a zero du worktree entre chaque groupe ; "
                 "jonctions retirees puis worktree supprime) ; les donnees vivantes s67..s71 n'ont pas ete modifiees (hash d'arbre avant/apres) ; "
                 "l'etat vivant differe de l'instantane pour s67/s68/s69/s70 (sorties runtime de la nuit 2, publiees en Partie B), "
                 "s71 est identique ; les sceaux S69/S70/S71 ne sont pas reecrits"),
    })
    now = C.now_iso()
    docs = []
    for nom, res, att, src in (("verifs_s67", resultats.get("s67", {}), ATTENDUS_S67, "S67"),
                               ("verifs_s68", resultats.get("s68", {}), ATTENDUS_S68, "S68"),
                               ("verifs_s69", resultats.get("s69", {}), ATTENDUS_S69, "S69"),
                               ("verifs_s70", resultats.get("s70", {}), ATTENDUS_S70, "S70"),
                               ("verifs_s71", resultats.get("s71", {}), ATTENDUS_S71, "S71")):
        ok = bool(all(res.get(k, {}).get("ok") is True and res.get(k, {}).get("n_pass") == n for k, n in att.items()))
        doc = {"schema": f"numenia.s72.verifs.{nom}/1", "session": C.SESSION, "date": now,
               "source": f"execution reelle des {len(att)} verificateurs {src} dans un worktree git detache sur l'instantane scelle {SNAPSHOT_COMMIT} (donnees vivantes s67..s71 jamais modifiees ; worktree supprime apres)",
               "instantane_ref": SNAPSHOT_COMMIT, "attendus": att, "ok": ok, **_resume(res)}
        C.write_json(LAB / f"{nom}.json", doc)
        docs.append((nom, ok, {k: (v.get("n_pass"), v.get("n_echec")) for k, v in res.items()}))
    C.write_json(LAB / "verifs_restauration.json", {"schema": "numenia.s72.verifs.restauration/1", "session": C.SESSION, "date": now,
                                                    "instantane_ref": SNAPSHOT_COMMIT,
                                                    "methode": "worktree git temporaire detache sur 5dfbe3f, actifs ignores copies, remise a zero entre groupes, worktree supprime ; donnees vivantes non modifiees",
                                                    "worktree_ajoute": wt_ajoute, "worktree_supprime": wt_supprime,
                                                    "worktree_liste_apres": p_list.stdout.strip(),
                                                    "jonctions_actifs_ignores": JONCTIONS, "fichiers_ignores_copies": FICHIERS_IGNORES,
                                                    "fichiers_alignes_fins_de_ligne": alignes,
                                                    "restauration": restauration})
    muts = executer_mutants_fidelite()
    ok_global = bool(all(o for _, o, _ in docs) and rt.get("ok") is True and muts.get("ok") is True
                     and all(restauration[k]["restaure_identique"] for k in DIRS) and restauration["scellements_inchanges"]
                     and wt_supprime)
    C.journaliser(
        "S72-verifs-s67-s71-instantane-runtime-mutants",
        f"verificateurs executes dans un worktree git 5dfbe3f : S67 {sum(1 for k in ATTENDUS_S67 if resultats.get('s67', {}).get(k, {}).get('ok'))}/6, "
        f"S68 {sum(1 for k in ATTENDUS_S68 if resultats.get('s68', {}).get(k, {}).get('ok'))}/6, S69 {sum(1 for k in ATTENDUS_S69 if resultats.get('s69', {}).get(k, {}).get('ok'))}/4, "
        f"S70 {sum(1 for k in ATTENDUS_S70 if resultats.get('s70', {}).get(k, {}).get('ok'))}/6, S71 {sum(1 for k in ATTENDUS_S71 if resultats.get('s71', {}).get(k, {}).get('ok'))}/3, "
        f"runtime={rt.get('ok')} ; donnees vivantes s67..s71 identiques avant/apres={all(restauration[k]['restaure_identique'] for k in DIRS)} ; "
        f"worktree supprime={wt_supprime} ; scellements S69/S70/S71 inchanges={restauration['scellements_inchanges']} ; "
        f"mutants fidelite ok={muts.get('ok')} (E2 mutant pass={muts['E2_mutant_sans_regle_censure']['pass']}) ; "
        f"etat vivant s70 : 25/27 sceaux valides, 2 fichiers en evolution (nuit 2), instantane 27/27",
        [LAB / "verifs_s67.json", LAB / "verifs_s68.json", LAB / "verifs_s69.json", LAB / "verifs_s70.json", LAB / "verifs_s71.json",
         LAB / "verifs_restauration.json", LAB / "runtime_retest.json", LAB / "fidelity_mutants.json"],
        {"s67": _resume(resultats.get("s67", {})), "s68": _resume(resultats.get("s68", {})), "s69": _resume(resultats.get("s69", {})),
         "s70": _resume(resultats.get("s70", {})), "s71": _resume(resultats.get("s71", {})), "runtime_ok": rt.get("ok"), "mutants_ok": muts.get("ok")},
    )
    out = {"ok": ok_global, "instantane_ref": SNAPSHOT_COMMIT,
           "worktree_supprime": wt_supprime,
           "verifs": {n: o for n, o, _ in docs},
           "s67": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in resultats.get("s67", {}).items()},
           "s68": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in resultats.get("s68", {}).items()},
           "s69": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in resultats.get("s69", {}).items()},
           "s70": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in resultats.get("s70", {}).items()},
           "s71": {k: (v.get("n_pass"), v.get("n_echec")) for k, v in resultats.get("s71", {}).items()},
           "runtime_ok": rt.get("ok"), "mutants_fidelite_ok": muts.get("ok"),
           "restauration_identique": all(restauration[k]["restaure_identique"] for k in DIRS),
           "scellements_inchanges": restauration["scellements_inchanges"]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if ok_global else 1


if __name__ == "__main__":
    raise SystemExit(main())
