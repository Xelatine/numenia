#!/usr/bin/env python3
"""S28 voie B -- LE JUGE B3 : l'examen S26 repasse, avec la DECOMPOSITION.

Chaque epreuve publie son ratio au PROF (le meilleur de S26, inchange) ET la
part de chaque origine :

    regle     une regle compilee de la voie A a calcule
    triplet   un triplet archive (S27 ou S28) a porte la reponse
    tete      les poids ont calcule (voie C)
    relais    le maitre vivant a repondu -- un appel compte
    refus     la frontiere

Le critere pose avant : ratio >= 90 % par epreuve, et ZERO relais-maitre sur les
types couverts. Les items de test du split S27 ont ete archives APRES leur
mesure : ils reviennent ici en copie d'archive, et la colonne le dit -- une
copie d'archive n'est pas un appel, mais elle a ete payee une fois.

    python scripts/lab/s28_examen.py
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
                          reference_prof, taches, temoin)
from s27_oracle import S27, charger                                  # noqa: E402
from s28_double import DoubleV3                                      # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"
SORTIE = S28 / "examen.json"


def mesurer() -> dict:
    o27 = charger(S27 / "oracle_v2.json")
    t28 = charger(S28 / "triplets.json")
    double = DoubleV3(o27, t28, live=False)
    taches_ = taches()
    resultat: dict[str, dict] = {}
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        verdicts, origines, routes = Counter(), Counter(), Counter()
        details, n = [], 0
        for item in taches_[ep]:
            r = double.repondre(item["question"], item["fiche"],
                                systeme=item["systeme"], max_tokens=item["max_tokens"],
                                source="s28-%s" % ep)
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
        print("[B3] %s : %d/%d = %.1f %% | origines %s"
              % (ep, reussis, n, 100 * reussis / max(1, n), dict(origines)), flush=True)

    ref = reference_prof()
    s27 = json.loads((S27 / "fidelite.json").read_text(encoding="utf-8"))["lignes"]
    s27_par = {l["epreuve"]: l for l in s27}
    lignes, global_ok = [], True
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        d, p = resultat[ep], ref[ep]
        ratio = round(d["taux"] / p["taux"], 4) if p["taux"] else None
        ok = ratio is not None and ratio >= 0.90
        global_ok = global_ok and ok
        lignes.append({
            "epreuve": ep, "titre": TITRES[ep], "n": d["n"], "reussis": d["reussis"],
            "taux": d["taux"], "prof_reussis": p["reussis"], "prof_n": p["n"],
            "prof_taux": p["taux"], "prof_voie": p["voie"], "ratio": ratio,
            "ecart_pt": round(100 * (d["taux"] - p["taux"]), 2), "objectif_atteint": ok,
            "origines": d["origines"], "routes": d["routes"], "verdicts": d["verdicts"],
            "s27_reussis": s27_par[ep]["double_reussis"],
            "s27_taux": s27_par[ep]["double_taux"],
            "gain_vs_s27": d["reussis"] - s27_par[ep]["double_reussis"],
            "test": {"n": sum(1 for x in d["details"] if x["test"]),
                     "par_origine": dict(Counter(x["origine"] for x in d["details"]
                                                 if x["test"]))},
        })
    test_total = sum(l["test"]["n"] for l in lignes)
    relais_test = sum(l["test"]["par_origine"].get("RELAIS", 0) for l in lignes)
    # Etancheite : cle (question, fiche) et question contre les deux oracles
    cles28 = {(norm(t["question"]), norm(t["fiche"])) for t in t28["triplets"]}
    q28 = {norm(t["question"]) for t in t28["triplets"]}
    cles27 = {(norm(t["question"]), norm(t["fiche"])) for t in o27["triplets"]}
    collisions, textuelles = [], []
    for ep, items in taches_.items():
        for item in items:
            if not item["test"]:
                continue
            cle = (norm(item["question"]), norm(item["fiche"]))
            if cle in cles28:
                collisions.append({"epreuve": ep, "uid": item["uid"], "source": "S28"})
            elif cle in cles27:
                collisions.append({"epreuve": ep, "uid": item["uid"], "source": "S27"})
            elif norm(item["question"]) in q28:
                textuelles.append({"epreuve": ep, "uid": item["uid"]})
    out = {"schema": "numenia.s28.examen/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("B3 : examen S26 repasse au double-v3 ; ratio au PROF et "
                      "decomposition par origine (regle / triplet / tete / relais / refus)"),
           "objectif": {"ratio": 0.90, "relais_maitre": 0,
                        "regle": "ratio >= 0,90 par epreuve ET zero relais-maitre"},
           "lignes": lignes, "global": {"objectif_atteint": global_ok,
                                        "ratio_min": min(l["ratio"] for l in lignes),
                                        "test_items": test_total,
                                        "relais_maitre_sur_test": relais_test},
           "verdict": "fidelite atteinte" if global_ok else "fidelite NON atteinte",
           "prof_reference": ref, "temoin": temoin(),
           "etancheite": {"test_dans_oracle_s28": sum(1 for c in collisions if c["source"] == "S28"),
                          "test_dans_oracle_s27": sum(1 for c in collisions if c["source"] == "S27"),
                          "collisions": collisions[:10],
                          "questions_repetees_fiche_differente": len(textuelles)},
           "detail": resultat}
    write_json(SORTIE, out)
    return out


def md(f: dict) -> str:
    L = ["# S28 — JUGE B3 : L'EXAMEN S26, ORIGINES AFFICHÉES", "",
         "| épreuve | n | S28 | PROF | ratio | écart | S27 | gain | objectif |",
         "|---|---|---|---|---|---|---|---|---|"]
    for l in f["lignes"]:
        L.append("| %s %s | %d | %d/%d = %.1f %% | %d/%d = %.1f %% | %.2f | %+.1f pt | "
                 "%d/%d = %.1f %% | %+d | %s |"
                 % (l["epreuve"], l["titre"], l["n"], l["reussis"], l["n"],
                    100 * l["taux"], l["prof_reussis"], l["prof_n"], 100 * l["prof_taux"],
                    l["ratio"], l["ecart_pt"], l["s27_reussis"], l["n"],
                    100 * l["s27_taux"], l["gain_vs_s27"],
                    "atteint" if l["objectif_atteint"] else "NON ATTEINT"))
    L += ["", "## Décomposition par origine", "",
          "| épreuve | REGLE | TRIPLET | TÊTE | RELAIS | REFUS |", "|---|---|---|---|---|---|"]
    for l in f["lignes"]:
        o = l["origines"]
        L.append("| %s | %d | %d | %d | %d | %d |"
                 % (l["epreuve"], o.get("REGLE", 0), o.get("TRIPLET", 0),
                    o.get("TETE", 0), o.get("RELAIS", 0), o.get("REFUS", 0)))
    L += ["", "Items de test (20 %%) : %d, dont %d relayés au maître vivant."
          % (f["global"]["test_items"], f["global"]["relais_maitre_sur_test"]),
          "", "Étanchéité : %d item(s) de test dans l'oracle S28, %d dans l'archive S27 "
          "(tous deux antérieurs à la mesure), %d question(s) répétée(s) avec une autre fiche."
          % (f["etancheite"]["test_dans_oracle_s28"], f["etancheite"]["test_dans_oracle_s27"],
             f["etancheite"]["questions_repetees_fiche_differente"]),
          "", "Témoin (mesure S26 archivée) : %s"
          % ", ".join("%s %d/%d" % (e, v["reussis"], v["n"])
                      for e, v in f["temoin"]["epreuves"].items()),
          "", "Verdict : **%s** (ratio minimum %.2f)." % (f["verdict"], f["global"]["ratio_min"])]
    return "\n".join(L)


def main() -> None:
    f = mesurer()
    (S28 / "examen.md").write_text(md(f), encoding="utf-8")
    print(md(f))
    print("[B3] ecrit data/lab/s28/examen.{json,md}")


if __name__ == "__main__":
    main()
