#!/usr/bin/env python3
"""S70 — re-test des branchements runtime S68 (refus profil inconnu, latence, abstention, quarantaine)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402
import s68_dettes as D  # noqa: E402


def main() -> int:
    tests = {
        "A1_08": D.tests_a1_08(), "A1_09": D.tests_a1_09(), "C1_05": D.tests_c1_05(),
        "C3_03": D.tests_c3_03(), "C3_04": D.tests_c3_04(),
    }
    res = {
        "schema": "numenia.s70.runtime_retest/1", "session": C.SESSION, "date": C.now_iso(),
        "fraiches_pendant_s70": True,
        "source": "re-execution reelle des contre-tests runtime de scripts/s68_dettes.py pendant S70 (donnees S68 restaurees apres)",
        "A1_08_profil_actif_quarantaine": bool(tests["A1_08"].get("ok")),
        "A1_08_decision_lit_etat_actif": tests["A1_08"].get("profil_actif_lu_depuis_etat_actif"),
        "A1_09_latence_abstention_quarantaine": bool(tests["A1_09"].get("ok")),
        "A1_09_latence": (tests["A1_09"].get("latence_runtime_voix") or {}).get("mesures"),
        "A1_09_abstention": tests["A1_09"].get("abstention_runtime"),
        "A1_09_quarantaine_ok": (tests["A1_09"].get("quarantaine") or {}).get("ok"),
        "C1_05_refus_profil_inconnu_runtime": bool(tests["C1_05"].get("ok")),
        "C1_05_runtime": tests["C1_05"].get("runtime"),
        "C3_03_tics": bool(tests["C3_03"].get("ok")),
        "C3_03_occurrences": tests["C3_03"].get("occurrences_voix_s68_etats_7"),
        "C3_04_hors_lexique": bool(tests["C3_04"].get("ok")),
        "C3_04_reponses_honnetes": tests["C3_04"].get("reponses_honnetes"),
        "detail": tests,
        "ok": bool(all(tests[k].get("ok") is True for k in tests)),
    }
    data = ROOT / "data/lab/s70/runtime_retest.json"
    data.parent.mkdir(parents=True, exist_ok=True)
    C.write_json(data, res)
    print(json.dumps({k: res[k] for k in ("ok", "A1_08_profil_actif_quarantaine", "A1_09_latence_abstention_quarantaine",
                                          "C1_05_refus_profil_inconnu_runtime", "C3_03_tics", "C3_04_hors_lexique")}, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
