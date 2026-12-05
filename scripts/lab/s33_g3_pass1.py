#!/usr/bin/env python3
"""S33-FIX -- LA PASSE G3 FORTE, PUBLIEE EN ECHEC AVANT LA QUARANTAINE.

Le 1er passage G3 (session `fix-g3-182815`, 18:28) a rendu 30 reponses :
28 au relais (25 propres + 3 echos re-questionnes) et 2 copies de l'archive
S27. La copie « chien » rendait encore « Chien. Je suis Nyra - Numenia... » :
c'est **1 violation rendue**, pas un echo du relais (le filtre ne s'applique
qu'aux reponses du relais, pas aux copies de l'archive). La quarantaine de
18:32 a revoque les 10 anciennes copies ; le 2e passage (`fix.json`) est propre.

Ce script reconstitue les 30 lignes depuis les traces publiees, verifie chaque
reponse contre le prompt ACTUEL et l'ANCIEN, et publie l'echec -- jamais retire.

    python scripts/lab/s33_g3_pass1.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s29_flux import SYSTEME_CANAL                                  # noqa: E402
from s33_echo import SYSTEME_AVANT, verifier_independant            # noqa: E402
from s33_fix_mesure import G3_CAS                                    # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
TRACES = S33 / "traces.json"
ECHO = S33 / "echo.json"
OUT = S33 / "g3_pass1.json"
SESSION = "fix-g3-182815"


def main() -> None:
    traces = json.loads(TRACES.read_text(encoding="utf-8")).get("traces", [])
    echos = json.loads(ECHO.read_text(encoding="utf-8")).get("defauts", [])
    by = {t.get("question"): t for t in traces if t.get("session") == SESSION}
    lignes: list[dict] = []
    violations: list[dict] = []
    for q in G3_CAS:
        t = by.get(q)
        if t is None:
            lignes.append({"question": q, "reponse": "", "origine": "ABSENT",
                           "route": "trace-absente", "appel": False,
                           "archive": False, "echo": False, "appels": 0,
                           "segments": ["trace absente"]})
            continue
        rep = t.get("reponse") or ""
        e = next((x for x in echos
                  if x.get("session") == SESSION and x.get("question") == q), None)
        segments = list(dict.fromkeys(
            verifier_independant(rep, SYSTEME_CANAL)
            + verifier_independant(rep, SYSTEME_AVANT)))
        ligne = {
            "question": q, "reponse": rep,
            "origine": t.get("origine"), "route": t.get("route"),
            "appel": bool(t.get("appel")),
            # Une copie-relais n'est pas une NOUVELLE archive : elle vient de
            # l'archive. On marque archive=True seulement pour un relais neuf.
            "archive": t.get("origine") == "RELAIS",
            # « archive_source » : la reponse vient deja de l'archive (copie),
            # meme si elle n'est pas une NOUVELLE archive de ce passage.
            "archive_source": t.get("origine") == "TRIPLET",
            "echo": bool(e),
            "appels": 2 if e else (1 if t.get("origine") == "RELAIS" else 0),
            "segments": segments,
        }
        lignes.append(ligne)
        if segments:
            violations.append({
                "ou": ("copie-relais" if t.get("origine") == "TRIPLET"
                       else "relais"),
                "question": q, "reponse": rep, "segments": segments,
                "archive": False,
                "archive_source": t.get("origine") == "TRIPLET",
            })
    appels = sum(int(l.get("appels") or 0) for l in lignes)
    out = {
        "schema": "numenia.s33.g3_pass1/1",
        "nature": ("la passe G3 FORTE du 1er passage, avant la quarantaine : "
                   "30 questions, 28 relais + 3 re-questions, 3 echos filtres, "
                   "et 1 violation rendue par l'ancienne copie « chien » ; "
                   "publiee en echec, jamais retiree"),
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "session": SESSION,
        "n": len(lignes),
        "lignes": lignes,
        "violations": violations,
        "appels": appels,
        "appels_relais": sum(1 for l in lignes if l.get("origine") == "RELAIS"),
        "copies": sum(1 for l in lignes if l.get("origine") == "TRIPLET"),
        "re_questions": sum(1 for l in lignes if l.get("echo")),
        "echos": [e for e in echos if e.get("session") == SESSION],
        "note": ("Les 30 lignes sont reconstruites depuis les traces publiees "
                 "de la session `fix-g3-182815` ; les 3 echos sont dans "
                 "echo.json ; la copie « chien » est la violation que la "
                 "quarantaine a corrigee (10 copies revoquees)."),
        "verdict": "",
        "tenu": False,
    }
    if violations:
        out["verdict"] = (
            "ECHEC publie : %d violation(s) rendue(s) avant la quarantaine "
            "(%s) ; %d echos filtres ; %d appels ; les 10 copies anciennes "
            "ont ete revoquees ensuite, le 2e passage est dans fix.json"
            % (len(violations),
               ", ".join(v["question"] for v in violations),
               sum(1 for l in lignes if l.get("echo")), appels))
    else:
        out["tenu"] = True
        out["verdict"] = ("30/30 propres, %d appels" % appels)
    write_json(OUT, out)
    print("[G3-pass1] %s -> %s" % (out["verdict"], OUT))


if __name__ == "__main__":
    main()
