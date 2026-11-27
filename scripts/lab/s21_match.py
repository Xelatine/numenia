#!/usr/bin/env python3
"""S21 phase 3 -- LE MATCH 3x3 (M1) et l'hypothese fondatrice (M2).

Trois cerveaux, les trois memes zones, les memes faits :

  * le cerveau TRANSCRIT de P4 (savoir ecrit en disposition cerebrale) ;
  * le DISTILLE de S18 (le meme savoir, ecrit en disposition plate : le
    receveur plat qui a servi de temoin a toutes les sessions) ;
  * le PROFESSEUR (la table S18), qui n'est pas un cerveau : il est mesure sur
    les faits qu'il couvre, et son absence de couverture est publiee, pas
    comptee comme une erreur.

M2 tranche une seule chose : a zone A egale, le transcrit tient-il mieux la zone
B (jamais-vu) que le plat ? La reponse est un signe et une taille, avec
l'etendue par semence a cote -- sans elle, une difference de 1 point entre deux
bras qui s'etalent sur 5 n'est pas un resultat.

    python scripts/lab/s21_match.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                  # noqa: E402
from s18_echelle import index_prefixes                             # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S21 = LAB / "s21"


def moyennes(lignes: list[dict]) -> dict:
    out = {}
    for z in "ABC":
        v = [l["top1"].get(z, 0.0) for l in lignes if l["top1"].get(z) is not None]
        out[z] = round(sum(v) / len(v), 4) if v else None
        out[z + "_par_semence"] = [round(x, 4) for x in v]
        out[z + "_etendue"] = round(max(v) - min(v), 4) if v else None
    return out


def professeur(prof_path: Path, faits: list[dict]) -> dict:
    idx = index_prefixes(prof_path)
    par_zone = {}
    for f in faits:
        etape = idx.get(tuple(f["contexte"]))
        if not etape:
            continue
        pred = int(etape[0][0]) if len(etape) == 1 else int(max(etape, key=lambda e: e[1])[0])
        d = par_zone.setdefault(f["zone"], [0, 0])
        d[0] += 1
        d[1] += int(pred == int(f["attendu"]))
    return {"zone_%s" % z: {"couverts": v[0], "justes": v[1], "top1": round(v[1] / v[0], 4)}
            for z, v in sorted(par_zone.items())}


def main() -> None:
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    transcrit = json.loads((S21 / "vivant_statique.json").read_text(encoding="utf-8"))["seeds"]
    plat = [json.loads((S18 / ("resultat_seed%d.json" % s)).read_text(encoding="utf-8"))
            for s in (1, 2, 3)]

    t = moyennes(transcrit)
    p = moyennes(plat)
    prof = professeur(S18 / "professeur.json", faits)

    lignes = []
    for zone in "ABC":
        lignes.append({
            "zone": zone,
            "transcrit": t[zone], "distille_s18": p[zone],
            "professeur": (prof.get("zone_%s" % zone) or {}).get("top1"),
            "professeur_couverts": (prof.get("zone_%s" % zone) or {}).get("couverts"),
            "ecart_transcrit_plat": round((t[zone] or 0) - (p[zone] or 0), 4),
        })

    d_b = (t["B"] or 0) - (p["B"] or 0)
    d_a = (t["A"] or 0) - (p["A"] or 0)
    etendue = max((t["B_etendue"] or 0), (p["B_etendue"] or 0))
    if d_b > 0 and d_b > etendue:
        verdict = ("l'architecture du receveur organise le savoir : B monte de %.1f pt "
                   "pour A a %.1f pt, au-dela de l'etendue (%.1f pt)" % (100 * d_b, 100 * d_a, 100 * etendue))
    elif d_b > 0:
        verdict = ("B monte de %.1f pt mais reste DANS l'etendue des semences (%.1f pt) : "
                   "non tranche" % (100 * d_b, 100 * etendue))
    else:
        verdict = ("B baisse de %.1f pt : la disposition cerebrale ne generalise PAS mieux "
                   "que la disposition plate" % (-100 * d_b))

    res = {
        "schema": "numenia.s21.match/1",
        "definition": "top-1 par zone, 3 semences, memes 2 400 faits S18",
        "transcrit": {"moyennes": t, "par_semence": [l["top1"] for l in transcrit]},
        "distille_s18": {"moyennes": p, "par_semence": [l["top1"] for l in plat]},
        "professeur": prof,
        "lignes": lignes,
        "M2": {"delta_zone_b": round(d_b, 4), "delta_zone_a": round(d_a, 4),
               "etendue_max_zone_b": etendue, "verdict": verdict},
    }
    write_json(S21 / "match_3x3.json", res)

    print("| cerveau | zone A (vus) | zone B (jamais vus) | zone C |")
    print("|---|---|---|---|")
    for nom, m in (("transcrit", t), ("distille S18", p)):
        print("| %s | %.1f %% | %.1f %% | %.1f %% |"
              % (nom, 100 * (m["A"] or 0), 100 * (m["B"] or 0), 100 * (m["C"] or 0)))
    print("| professeur (couverts) | %s | %s | %s |"
          % tuple(("%.1f %% (%d)" % (100 * (prof.get("zone_%s" % z) or {}).get("top1", 0),
                                     (prof.get("zone_%s" % z) or {}).get("couverts", 0)))
                  for z in "ABC"))
    print("[M2] %s" % verdict)


if __name__ == "__main__":
    main()
