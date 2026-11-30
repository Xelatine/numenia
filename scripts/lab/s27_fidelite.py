#!/usr/bin/env python3
"""S27 phase 2 (R2) -- LE JUGE DE FIDELITE : >= 90 % DU PROFESSEUR, PAR EPREUVE.

L'examen S26 est repasse au DOUBLE-V2 et compare, epreuve par epreuve, a la
meilleure voie publiee du PROFESSEUR dans S26 :

    E1 conversation   70 % (fiche fournie)      E2 maths   93 %
    E3 code          100 % (execute)            E4 texte   82 %
    E5 libre           3 % (sans contexte)

Le split 80/20 a ete ecrit AVANT la construction : les 20 % d'items de test ne
sont PAS dans l'oracle. Le double les traite par la seule route honnete qui
reste -- le RELAIS au professeur vivant, compte a la barriere (phase
`s27_relais`). Leurs reponses n'entrent dans l'archive qu'APRES la mesure, avec
le drapeau `apres_mesure`, et sont comptees a part.

Le juge est celui de S26, inchange : E1 « reference », E2 « exact », E3 « pass »
(execution), E4 « trouve », E5 « exacte » ou « reformulee ». Le refus reste
compte a part.

Le TEMOIN (S8, jamais vu une paire Q&R) n'est pas rejoue : sa mesure S26 sur le
MEME examen est archivee (0 reussite sur les 5 epreuves) ; recharger torch
pendant que le 7 B occupe la memoire est impossible sur cette machine, et la
session le dit plutot que de remplacer une mesure par une autre.

    python scripts/lab/s27_fidelite.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s25_barriere import Prof                                       # noqa: E402
from s26_juge import est_refus, juger_e2, juger_e4, juger_e5, norm  # noqa: E402
from s27_oracle import (ORACLE, REFUS, S27, SYSTEME_LIBRE, charger,  # noqa: E402
                        fiche_conversation)
from s27_double import (CONSIGNE_FICHE, CONSIGNE_TEXTE, DoubleV2,    # noqa: E402
                        archiver_relais)

S26 = ROOT / "data" / "lab" / "s26"
EX = S26 / "examen"
SPLIT = S27 / "split.json"
FID = S27 / "fidelite.json"
TITRES = {"E1": "conversation longue", "E2": "maths reelles",
          "E3": "code execute", "E4": "recherche dans un texte",
          "E5": "question libre"}
REUSSITE = {"E1": ("reference",), "E2": ("exact",), "E3": ("pass",),
            "E4": ("trouve",), "E5": ("exacte", "reformulee")}


def extraire_code(texte: str) -> str:
    m = re.search(r"```(?:python)?\s*(.+?)```", texte or "", re.S)
    return (m.group(1) if m else (texte or "")).strip()


def executer(prog: str, test: str, etiquette: str) -> str:
    if not prog.strip():
        return "refus"
    tmp = Path(tempfile.mkdtemp(prefix="s27_"))
    f = tmp / ("%s.py" % re.sub(r"[^A-Za-z0-9_]", "_", etiquette))
    f.write_text(prog + "\n\n" + test + "\nprint('S27-OK')\n", encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, "-I", str(f)], capture_output=True,
                           text=True, timeout=10, cwd=str(tmp))
        return "pass" if "S27-OK" in (r.stdout or "") else "fail"
    except subprocess.TimeoutExpired:
        return "fail"


def taches() -> dict[str, list[dict]]:
    exam = {n: charger(EX / ("%s.json" % n))["items"]
            for n in ("conversations", "maths", "code", "textes", "reformulations")}
    split = charger(SPLIT)["epreuves"]
    test = {e: set(split[e]["test"]) for e in ("E1", "E2", "E3", "E4", "E5")}
    out: dict[str, list[dict]] = {e: [] for e in ("E1", "E2", "E3", "E4", "E5")}
    for c in exam["conversations"]:
        for t in c["tours"]:
            if not t.get("attendu") or not t["texte"].rstrip().endswith("?"):
                continue
            out["E1"].append({"uid": "%s/%d" % (c["id"], t["tour"]),
                              "question": t["texte"],
                              "fiche": fiche_conversation(c["declares"]),
                              "systeme": CONSIGNE_FICHE, "max_tokens": 48,
                              "attendu": t["attendu"], "test": c["id"] in test["E1"]})
    for x in exam["maths"]:
        if not x.get("question"):
            continue
        out["E2"].append({"uid": x["id"], "question": x["question"], "fiche": "",
                          "systeme": SYSTEME_LIBRE, "max_tokens": 48,
                          "attendu": x["attendu"], "test": x["id"] in test["E2"]})
    for x in exam["code"]:
        out["E3"].append({"uid": x["id"], "question": "Ecris en Python %s." % x["tache"],
                          "fiche": "", "systeme": SYSTEME_LIBRE, "max_tokens": 300,
                          "attendu": None, "test": x["id"] in test["E3"],
                          "code_test": x["test"]})
    for x in exam["textes"]:
        if not x.get("valide"):
            continue
        out["E4"].append({"uid": x["id"], "question": x["question"],
                          "fiche": x["passage"], "systeme": CONSIGNE_TEXTE,
                          "max_tokens": 48, "attendu": x["attendu"],
                          "test": x["id"] in test["E4"]})
    for x in exam["reformulations"]:
        for j, v in enumerate(x.get("variantes", [])):
            out["E5"].append({"uid": "%s/%d" % (x["id"], j), "question": v, "fiche": "",
                              "systeme": SYSTEME_LIBRE, "max_tokens": 48,
                              "attendu": x["attendu"], "test": x["id"] in test["E5"]})
    return out


def reference_prof() -> dict:
    tableau = charger(S26 / "tableau.json")
    out = {}
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        cells = [c for c in tableau["cellules"] if c["candidat"] == "PROF"
                 and c["epreuve"] == ep and c.get("n")]
        best = max(cells, key=lambda c: c["taux"])
        out[ep] = {"voie": best["voie"], "reussis": best["reussis"], "n": best["n"],
                   "taux": best["taux"]}
    return out


def temoin() -> dict:
    tableau = charger(S26 / "tableau.json")
    out = {}
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        cells = [c for c in tableau["cellules"] if c["candidat"] == "TEMOIN"
                 and c["epreuve"] == ep and c.get("n")]
        out[ep] = {"reussis": sum(c["reussis"] for c in cells),
                   "n": sum(c["n"] for c in cells),
                   "taux": max((c["taux"] for c in cells), default=0.0)}
    return {"source": ("mesure S26 archivee (data/lab/s26/tableau.json), meme examen ; "
                       "non rejouee : torch ne charge pas pendant que le 7 B occupe la memoire"),
            "epreuves": out}


def mesurer() -> dict:
    blob = charger(ORACLE)
    prof = Prof("C1", phase="s27_relais")
    journal: list[dict] = []
    double = DoubleV2(blob["triplets"], prof=prof, journal=journal)
    taches_ = taches()
    resultat: dict[str, dict] = {}
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        verdicts, regimes, routes = {}, {}, {}
        n = test_n = test_relais = test_reussis = 0
        details = []
        for item in taches_[ep]:
            r = double.repondre(item["question"], item["fiche"],
                                systeme=item["systeme"], max_tokens=item["max_tokens"],
                                source="fidelite-%s" % ep)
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
            verdicts[v] = verdicts.get(v, 0) + 1
            regimes[r["regime"]] = regimes.get(r["regime"], 0) + 1
            routes[r["route"]] = routes.get(r["route"], 0) + 1
            if item["test"]:
                test_n += 1
                test_relais += int(r["route"] == "relais-vivant")
                test_reussis += int(v in REUSSITE[ep])
            details.append({"uid": item["uid"], "test": item["test"],
                            "regime": r["regime"], "route": r["route"],
                            "verdict": v})
        reussis = sum(verdicts.get(v, 0) for v in REUSSITE[ep])
        resultat[ep] = {"n": n, "reussis": reussis, "taux": round(reussis / max(1, n), 4),
                        "verdicts": verdicts, "regimes": regimes, "routes": routes,
                        "test": {"n": test_n, "relayes": test_relais,
                                 "reussis": test_reussis},
                        "details": details}
        print("[R2] %s : %d/%d = %.1f %% | regimes %s | test %d/%d relayes"
              % (ep, reussis, n, 100 * reussis / max(1, n), regimes, test_relais, test_n),
              flush=True)

    # -- les items de test entrent dans l'archive APRES la mesure -----------
    verses = 0
    for rec in journal:
        archiver_relais(rec["question"], rec["fiche"], rec["reponse"], "relais-vivant",
                        rec["source"], apres_mesure=True)
        verses += 1

    ref = reference_prof()
    lignes, global_ok = [], True
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        d, p = resultat[ep], ref[ep]
        ratio = round(d["taux"] / p["taux"], 4) if p["taux"] else None
        ok = ratio is not None and ratio >= 0.90
        global_ok = global_ok and ok
        lignes.append({"epreuve": ep, "titre": TITRES[ep], "n": d["n"],
                       "double_reussis": d["reussis"], "double_taux": d["taux"],
                       "prof_reussis": p["reussis"], "prof_n": p["n"],
                       "prof_taux": p["taux"], "prof_voie": p["voie"],
                       "ratio": ratio, "ecart_pt": round(100 * (d["taux"] - p["taux"]), 2),
                       "objectif_atteint": ok, "regimes": d["regimes"],
                       "test": d["test"]})
    # Etancheite : ce qui compte est la CLE DE COPIE (question + fiche). Une
    # question E1 se repete entre conversations (« Comment je m'appelle ? »)
    # avec une fiche differente : ce n'est pas une copie possible.
    oracle_cles = {(norm(t["question"]), norm(t["fiche"])) for t in blob["triplets"]}
    oracle_q = {norm(t["question"]) for t in blob["triplets"]}
    collisions, textuelles = [], []
    for ep in ("E1", "E2", "E3", "E4", "E5"):
        for item in taches_[ep]:
            if not item["test"]:
                continue
            if (norm(item["question"]), norm(item["fiche"])) in oracle_cles:
                collisions.append({"epreuve": ep, "uid": item["uid"]})
            elif norm(item["question"]) in oracle_q:
                textuelles.append({"epreuve": ep, "uid": item["uid"]})
    out = {
        "schema": "numenia.s27.fidelite/1",
        "cree": None,
        "nature": ("R2 : l'examen S26 repasse au double-v2 et compare au PROF, "
                   "epreuve par epreuve ; le test (20 %) passe par le relais vivant"),
        "objectif": {"regle": "taux_double / taux_prof >= 0,90 par epreuve", "seuil": 0.90},
        "lignes": lignes,
        "verdict": "fidelite atteinte" if global_ok else "fidelite NON atteinte",
        "global": {"objectif_atteint": global_ok,
                   "ratio_min": min((l["ratio"] for l in lignes if l["ratio"] is not None),
                                    default=None),
                   "appels_relais": len(journal), "verses_apres_mesure": verses},
        "prof_reference": ref,
        "temoin": temoin(),
        "etancheite": {"test_dans_oracle": len(collisions), "collisions": collisions[:10],
                       "questions_repetees_fiche_differente": len(textuelles),
                       "regle": ("la cle de copie est (question, fiche) : un item de test "
                                 "ne doit pas avoir la meme cle qu'un triplet de l'oracle")},
        "detail": resultat,
    }
    out["cree"] = __import__("time").strftime("%Y-%m-%dT%H:%M:%S")
    write_json(FID, out)
    return out


def md(f: dict) -> str:
    L = ["# S27 — JUGE DE FIDÉLITÉ (≥ 90 % du PROF, par épreuve)", "",
         "| épreuve | n | double-v2 | PROF | ratio | écart | objectif |",
         "|---|---|---|---|---|---|---|"]
    for l in f["lignes"]:
        L.append("| %s %s | %d | %d/%d = %.1f %% | %d/%d = %.1f %% (%s) | %.2f | %+.1f pt | %s |"
                 % (l["epreuve"], l["titre"], l["n"], l["double_reussis"], l["n"],
                    100 * l["double_taux"], l["prof_reussis"], l["prof_n"],
                    100 * l["prof_taux"], l["prof_voie"], l["ratio"] or 0,
                    l["ecart_pt"], "atteint" if l["objectif_atteint"] else "NON ATTEINT"))
    L += ["", "Régimes par épreuve (copie / relais-maître / refus) :", ""]
    for l in f["lignes"]:
        L.append("- **%s** : %s — items de test relayés %d/%d"
                 % (l["epreuve"], l["regimes"], l["test"]["relayes"], l["test"]["n"]))
    L += ["", "Témoin : %s" % ", ".join("%s %d/%d" % (e, v["reussis"], v["n"])
                                       for e, v in f["temoin"]["epreuves"].items()),
          "", "Étanchéité : %d item(s) de test présent(s) dans l'oracle."
          % f["etancheite"]["test_dans_oracle"], "",
          "Verdict : **%s** (ratio minimum %.2f)."
          % (f["verdict"], f["global"]["ratio_min"] or 0)]
    return "\n".join(L)


def verifier_etancheite() -> dict:
    """Recalcule l'etancheite sur les fichiers, sans rappeler le professeur."""
    f = charger(FID)
    blob = charger(ORACLE)
    cles = {(norm(t["question"]), norm(t["fiche"])) for t in blob["triplets"]}
    qs = {norm(t["question"]) for t in blob["triplets"]}
    coll, text = [], []
    for ep, items in taches().items():
        for item in items:
            if not item["test"]:
                continue
            if (norm(item["question"]), norm(item["fiche"])) in cles:
                coll.append({"epreuve": ep, "uid": item["uid"]})
            elif norm(item["question"]) in qs:
                text.append({"epreuve": ep, "uid": item["uid"]})
    f["etancheite"] = {"test_dans_oracle": len(coll), "collisions": coll[:10],
                       "questions_repetees_fiche_differente": len(text),
                       "regle": ("la cle de copie est (question, fiche) : un item de test "
                                 "ne doit pas avoir la meme cle qu'un triplet de l'oracle")}
    write_json(FID, f)
    (S27 / "fidelite.md").write_text(md(f), encoding="utf-8")
    print(md(f))
    return f


def main() -> None:
    if "--etancheite" in sys.argv:
        verifier_etancheite()
        return
    f = mesurer()
    (S27 / "fidelite.md").write_text(md(f), encoding="utf-8")
    print(md(f))
    print("[R2] ecrit data/lab/s27/fidelite.{json,md}")


if __name__ == "__main__":
    main()
