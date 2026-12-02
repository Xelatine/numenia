#!/usr/bin/env python3
"""S30 H2 -- LES TROIS TACHES DE CODE REFUSEES PAR LA CONSIGNE.

Defaut d'instrument publie : les 3 taches E3 du relais ont ete posees au maitre
sous la consigne de francais (« reponds brievement »), qui interdit d'ecrire du
code ; le maitre a refuse, et le refus a ete archive. Ce n'est pas de
l'ignorance, c'est une consigne qui ne couvre pas la tache.

Correction : les 3 taches sont reposees sous une consigne de CODE, en UN appel.
Le monde EXECUTE chaque solution avant de l'archiver : ce qui ne passe pas
l'epreuve n'entre pas. Phase `s30_e3` publiee avant (2 appels).

    python scripts/lab/s30_e3.py
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s25_barriere import Prof                                       # noqa: E402
from s27_fidelite import executer, extraire_code, taches             # noqa: E402
from s27_oracle import norm                                         # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
S30.mkdir(parents=True, exist_ok=True)
ARCHIVE = S30 / "archive.json"
SORTIE = S30 / "e3.json"

CONSIGNE_CODE = (
    "Tu es un professeur de programmation. Ecris uniquement du code Python "
    "correct, dans un bloc ```python, sans explication autour."
)


def taches_refusees() -> list[dict]:
    from s30_double import charger_double
    d = charger_double()
    out = []
    for it in taches()["E3"]:
        r = d.repondre(it["question"], it["fiche"])
        if r["origine"] == "REFUS" and it["test"]:
            out.append(it)
    return out


def demander(prof: Prof, items: list[dict]) -> str:
    corps = "\n\n".join("Tache %d : %s" % (i, it["question"])
                        for i, it in enumerate(items, 1))
    user = ("Voici %d taches. Pour chacune, ecris la fonction demandee.\n"
            "Reponds par des blocs numerotes :\n"
            "```python\n# tache 1\n<code>\n```\n```python\n# tache 2\n<code>\n```\n\n%s"
            % (len(items), corps))
    r = prof.generer(CONSIGNE_CODE, user, 400)
    return r["texte"]


def blocs(texte: str, n: int) -> dict[int, str]:
    out: dict[int, str] = {}
    for m in re.finditer(r"```(?:python)?\s*(.*?)```", texte or "", re.S):
        code = m.group(1)
        num = None
        mnum = re.search(r"#\s*tache\s*(\d+)", code, re.I)
        if mnum:
            num = int(mnum.group(1))
        if num is None:
            continue
        out[num] = re.sub(r"^\s*#\s*tache\s*\d+.*$", "", code, flags=re.I).strip()
    # sans numerotation : l'ordre des blocs
    if not out:
        for i, m in enumerate(re.finditer(r"```(?:python)?\s*(.*?)```", texte or "", re.S), 1):
            if i <= n:
                out[i] = m.group(1).strip()
    return out


def main() -> None:
    items = taches_refusees()
    print("[e3] %d tache(s) refusee(s) : %s"
          % (len(items), ", ".join(it["uid"] for it in items)), flush=True)
    if not items:
        print("[e3] rien a reprendre", flush=True)
        return
    prof = Prof("C1", phase="s30_e3")
    t0 = time.perf_counter()
    texte = demander(prof, items)
    code = blocs(texte, len(items))
    arch = json.loads(ARCHIVE.read_text(encoding="utf-8")) if ARCHIVE.exists() else {
        "schema": "numenia.s30.archive/1", "triplets": []}
    deja = {(norm(t["question"]), norm(t.get("fiche", ""))) for t in arch["triplets"]}
    resultats = []
    for i, it in enumerate(items, 1):
        prog = code.get(i) or extraire_code(texte if len(items) == 1 else "")
        verdict = executer(prog, it["code_test"], "s30-%s" % it["uid"]) if prog else "refus"
        entre = verdict == "pass"
        if entre and (norm(it["question"]), norm(it["fiche"])) not in deja:
            arch["triplets"].append({
                "id": "s30-code-%s" % it["uid"].replace("/", "-"),
                "type": "code", "question": it["question"], "fiche": it["fiche"],
                "reponse": prog, "provenance": "relais-code-consigne",
                "verifie_par": "execution", "verdict_execution": verdict,
                "quand": time.strftime("%Y-%m-%dT%H:%M:%S")})
        resultats.append({"uid": it["uid"], "question": it["question"],
                          "code": prog, "verdict": verdict, "archive": entre})
        print("[e3] %s : %s%s" % (it["uid"], verdict, " (archive)" if entre else ""),
              flush=True)
    if arch["triplets"]:
        write_json(ARCHIVE, arch)
    out = {"schema": "numenia.s30.e3/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H2 : les 3 taches de code du relais, reposees sous consigne de "
                      "code ; seules les solutions qui passent l'execution sont archivees"),
           "consigne": CONSIGNE_CODE, "appels": 1,
           "secondes": round(time.perf_counter() - t0, 1),
           "texte_brut": texte, "resultats": resultats,
           "compte": {"taches": len(items),
                      "passees": sum(1 for r in resultats if r["verdict"] == "pass"),
                      "archivees": sum(1 for r in resultats if r["archive"])}}
    write_json(SORTIE, out)
    print("[e3] %d/%d passent, %d archivees"
          % (out["compte"]["passees"], out["compte"]["taches"],
             out["compte"]["archivees"]), flush=True)


if __name__ == "__main__":
    main()
