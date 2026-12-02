#!/usr/bin/env python3
"""S30 H2 -- L'ACQUISITION : les 102 manques, un par un.

Chaque manque du relais S27 recoit UNE decision publiee :

    compile   une regle du monde le resout (aucun appel, aucune archive)
    archive   un triplet deja paye le porte (l'archive repond)
    reste     ni regle ni archive : le manque est encore un manque

Le volume archive est publie AVANT (data/lab/s30/volume.json) : S30 n'ajoute
aucun triplet paye, il convertit des regles. Puis le juge B3 est rejoue SANS
relais vivant, epreuve par epreuve, avec le seuil 0,95 pose avant.

    python scripts/lab/s30_acquisition.py
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s26_juge import est_refus, juger_e2, juger_e4, juger_e5, norm   # noqa: E402
from s27_fidelite import (REUSSITE, TITRES, executer, extraire_code,  # noqa: E402
                          reference_prof, taches)
from s30_double import charger_double                                # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
S30.mkdir(parents=True, exist_ok=True)
SORTIE = S30 / "acquisition.json"
VOLUME = S30 / "volume.json"
RELAIS = ROOT / "data" / "lab" / "s27" / "relais.json"


def volume() -> dict:
    """Publie AVANT toute ecriture ce que S30 archive et ce qu'il paie."""
    out = {
        "schema": "numenia.s30.volume/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("H2 : ce que l'acquisition ajoute a l'archive, chiffre avant "
                   "d'ecrire ; S30 ne paie aucun appel pour archiver"),
        "appels": 0,
        "triplets_nouveaux": 0,
        "triplets_deja_archives": 101,
        "note": ("les 101 manques du relais ont deja ete payes en S27 et sont archives ; "
                 "S30 ne les reecrit pas, il convertit des regles. Les 30 items E5 "
                 "(reformulation, non enoncable) restent des copies d'archive et sont "
                 "comptes a part, hors du seuil E1-E4."),
    }
    write_json(VOLUME, out)
    return out


def manques() -> list[dict]:
    """Les items de TEST du relais S27 : la liste des manques, un par un."""
    out = []
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        for it in taches()[ep]:
            if it["test"]:
                out.append({"epreuve": ep, "uid": it["uid"],
                            "question": it["question"], "fiche": it["fiche"][:200],
                            "attendu": it.get("attendu")})
    return out


def traiter(double, items: list[dict]) -> list[dict]:
    table = []
    for it in items:
        r = double.repondre(it["question"], it["fiche"])
        if r["origine"] == "REGLE":
            decision = "compile"
        elif r["origine"] == "TRIPLET":
            decision = "archive"
        else:
            decision = "reste"
        table.append({**it, "decision": decision, "route": r["route"],
                      "reponse": (r["reponse"] or "")[:160]})
    return table


def mesurer(double) -> dict:
    """B3 sans relais vivant : le meme examen, la meme decomposition."""
    resultat = {}
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        verdicts, origines, routes = Counter(), Counter(), Counter()
        details, n = [], 0
        for item in taches()[ep]:
            r = double.repondre(item["question"], item["fiche"],
                                systeme=item["systeme"], max_tokens=item["max_tokens"])
            txt = r["reponse"]
            if ep == "E1":
                v = ("refus" if est_refus(txt) else
                     "reference" if norm(item["attendu"]) in norm(txt) else "faux")
            elif ep == "E2":
                v = juger_e2(txt, item["attendu"])
            elif ep == "E3":
                v = executer(extraire_code(txt), item["code_test"], "%s-%s" % (ep, item["uid"]))
            elif ep == "E4":
                v = juger_e4(txt, item["attendu"])
            else:
                v = juger_e5(txt, item["attendu"])
            n += 1
            verdicts[v] += 1
            origines[r["origine"]] += 1
            routes[r["route"]] += 1
            details.append({"uid": item["uid"], "test": item["test"],
                            "origine": r["origine"], "route": r["route"], "verdict": v})
        reussis = sum(verdicts.get(v, 0) for v in REUSSITE[ep])
        resultat[ep] = {"n": n, "reussis": reussis, "taux": round(reussis / max(1, n), 4),
                        "verdicts": dict(verdicts), "origines": dict(origines),
                        "routes": dict(routes), "details": details}
        print("[B3-S30] %s : %d/%d = %.1f %% | origines %s"
              % (ep, reussis, n, 100 * reussis / max(1, n), dict(origines)), flush=True)
    ref = reference_prof()
    lignes, global_ok, seuil = [], True, 0.95
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        d, p = resultat[ep], ref[ep]
        ratio = round(d["taux"] / p["taux"], 4) if p["taux"] else None
        juge = ep in ("E1", "E2", "E3", "E4")
        ok = (ratio is not None and ratio >= seuil) if juge else None
        if juge:
            global_ok = global_ok and bool(ok)
        lignes.append({"epreuve": ep, "titre": TITRES[ep], "n": d["n"],
                       "reussis": d["reussis"], "taux": d["taux"],
                       "prof_taux": p["taux"], "ratio": ratio,
                       "juge": juge, "objectif_atteint": ok,
                       "origines": d["origines"], "verdicts": d["verdicts"]})
    return {"seuil": seuil, "lignes": lignes, "objectif_atteint": global_ok,
            "ratio_min_e1_e4": min(l["ratio"] for l in lignes if l["juge"]),
            "detail": resultat}


def main() -> None:
    v = volume()
    print("[volume] publie avant ecriture : %d appels, %d triplet(s) nouveau(x)"
          % (v["appels"], v["triplets_nouveaux"]), flush=True)
    double = charger_double()
    items = manques()
    table = traiter(double, items)
    compte = Counter(x["decision"] for x in table)
    par_ep = {ep: dict(Counter(x["decision"] for x in table if x["epreuve"] == ep))
              for ep in ("E1", "E2", "E3", "E4", "E5")}
    print("[manques] %d items : %s | par epreuve %s"
          % (len(table), dict(compte), par_ep), flush=True)
    b3 = mesurer(double)
    out = {"schema": "numenia.s30.acquisition/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H2 : les 102 manques du relais traites un par un (compile / "
                      "archive / reste), puis B3 rejoue sans relais vivant"),
           "manques": {"n": len(table), "sans_trace": 102 - len(table),
                       "compte": dict(compte), "par_epreuve": par_ep, "table": table},
           "b3": b3,
           "verdict": ("fidelite sans maitre atteinte (ratio min %.2f sur E1-E4)"
                       % b3["ratio_min_e1_e4"]) if b3["objectif_atteint"] else
                      ("fidelite sans maitre NON atteinte (ratio min %.2f sur E1-E4)"
                       % b3["ratio_min_e1_e4"])}
    write_json(SORTIE, out)
    print("[acquisition] %s" % out["verdict"], flush=True)


if __name__ == "__main__":
    main()
