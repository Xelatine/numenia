#!/usr/bin/env python3
"""S25 phase 2 (N2, R4) -- LE NOUVEL ORACLE, GELE SOUS EMPREINTE.

Le professeur elu repond au nouveau corpus, une question a la fois, dans l'ordre
des blocs de faits (le serveur reutilise alors son cache de prefixe). Puis ses
reponses sont CANONISEES, pas renormalisees (loi 1) :

    la reponse du monde est dans son texte   -> la reponse officielle est celle
                                               du monde, mot pour mot ;
    sinon                                    -> « je ne sais pas ».

Pour trois types de questions, la reponse exacte n'est pas un groupe de mots mais
une phrase ; la canonisation le dit, type par type, AVANT de lire les resultats :

    comparaison   « oui. » / « non. » presents dans le texte ;
    explication   « parce que » (ou car, puisque) ET le verbe ET le lieu ;
    defaut        le groupe de mots du monde, frontieres comprises (S23, `contient`).

R4 -- LE GEL. Le fichier ecrit est scelle par sha256 dans `gel-oracle.json` :
le double sera fidele au TEXTE archive, pas au service qui l'a produit. Un modele
qui change de version, un serveur qui disparait, un cache qui se vide : l'oracle
reste.

    python scripts/lab/s25_oracle.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                          # noqa: E402
from s23_oracle import contient, contient_strict, normaliser, REFUS   # noqa: E402
from s25_barriere import Prof, SYSTEME                     # noqa: E402

LAB = ROOT / "data" / "lab"
S25 = LAB / "s25"
PAIRES = S25 / "paires.json"
ORACLE = S25 / "oracle-s25.json"
GEL = S25 / "gel-oracle.json"
MAX_TOKENS = 24


def elu() -> dict:
    chemin = S25 / "election.json"
    if not chemin.exists():
        raise SystemExit("election absente : l'examen d'embauche doit passer avant")
    e = json.loads(chemin.read_text(encoding="utf-8"))
    if not e.get("elu"):
        raise SystemExit("aucun professeur elu")
    return e["elu"]


def canoniser(p: dict, texte: str) -> tuple[list[str], bool, str]:
    """Texte du professeur -> reponse officielle. Une regle par type, publiee."""
    t = normaliser(texte)
    monde = p["reponse_texte"]
    if p["type"] == "comparaison":
        oui = bool(re.search(r"(?<!\w)oui(?!\w)", t))
        non = bool(re.search(r"(?<!\w)non(?!\w)", t))
        rep = "oui." if (oui and not non) else ("non." if (non and not oui) else None)
        if rep is not None and rep == monde:
            return list(p["reponse"]), True, "comparaison : oui/non sans ambiguite"
        return list(REFUS), False, "comparaison : pas de oui/non unique"
    if p["type"] == "explication":
        justifie = bool(re.search(r"(?<!\w)(parce|car|puisque)(?!\w)", t))
        verbe, lieu = p["reponse"][4], p["reponse"][-1].rstrip(".")
        if justifie and verbe in t and lieu in t:
            return list(p["reponse"]), True, "explication : parce que + verbe + lieu"
        return list(REFUS), False, "explication : justification incomplete"
    if p["zone"] == "refus":
        invente = not contient(texte, REFUS, p["question_texte"])
        return list(REFUS), not invente, ("hors savoir : le professeur a refuse"
                                          if not invente else "hors savoir : il a invente")
    if contient(texte, p["reponse"], p["question_texte"]):
        return list(p["reponse"]), True, "le professeur a dit la reponse du monde"
    return list(REFUS), False, "le professeur n'a pas dit la reponse du monde"


def agreger(sorties: list[dict]) -> dict:
    par_type = defaultdict(lambda: [0, 0])
    par_zone = defaultdict(lambda: [0, 0])
    for s in sorties:
        par_type[s["type"]][0] += int(s["accord"])
        par_type[s["type"]][1] += 1
        par_zone[s["zone"]][0] += int(s["accord"])
        par_zone[s["zone"]][1] += 1
    inventions = [s for s in sorties if s["zone"] == "refus" and not s["accord"]]
    return {
        "accord_global": round(sum(1 for s in sorties if s["accord"]) / max(1, len(sorties)), 4),
        "accord_par_type": {t: {"accord": v[0], "n": v[1], "taux": round(v[0] / v[1], 4)}
                            for t, v in sorted(par_type.items())},
        "accord_par_zone": {z: {"accord": v[0], "n": v[1], "taux": round(v[0] / v[1], 4)}
                            for z, v in sorted(par_zone.items())},
        "inventions_hors_savoir": {"n": len(inventions),
                                   "cas": [{"id": s["id"], "texte": s["texte_brut"]}
                                           for s in inventions[:6]]},
    }


def refaire(type_: tuple[str, ...], phase: str, systeme: str, label: str,
            echecs_seulement: bool = False) -> dict:
    """Repose une famille de paires sous une consigne publiee, puis re-scelle.

    Sert deux fois dans la session, pour la meme raison : une consigne qui
    interdit la phrase interdit la forme de la reponse. Le premier passage reste
    au dossier ; le second est publie et facture dans sa propre phase.
    """
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))["paires"]
    oracle = json.loads(ORACLE.read_text(encoding="utf-8"))
    e = elu()
    prof = Prof(e["code"], phase=phase)
    par_id = {r["id"]: r for r in oracle["reponses"]}
    cibles = [p for p in paires if p["type"] in type_]
    if echecs_seulement:
        cibles = [p for p in cibles if not par_id[p["id"]]["accord"]]
    t0 = time.perf_counter()
    for n, p in enumerate(cibles, start=1):
        r = prof.generer(systeme, prompt(p["faits"], p["question_texte"]), MAX_TOKENS)
        officielle, accord, motif = canoniser(p, r["texte"])
        par_id[p["id"]].update({
            "reponse_officielle": " ".join(officielle), "accord": bool(accord),
            "strict": bool(accord), "motif": motif, "texte_brut": r["texte"],
            "secondes": r["secondes"]})
        if n % 10 == 0 or n == len(cibles):
            print("  [%s] %d/%d (%.1f s/question)"
                  % (label, n, len(cibles), (time.perf_counter() - t0) / n), flush=True)
    sorties = [par_id[r["id"]] for r in oracle["reponses"]]
    oracle.update(agreger(sorties))
    oracle["reponses"] = sorties
    oracle["paires"] = len(sorties)
    oracle.setdefault("refaits", {})[label] = {
        "n": len(cibles), "phase": phase, "systeme": systeme[:120],
        "raison": "consigne qui autorise la phrase (premier passage : consigne S23)"}
    write_json(ORACLE, oracle)
    empreinte = hashlib.sha256(ORACLE.read_bytes()).hexdigest()
    gel = json.loads(GEL.read_text(encoding="utf-8"))
    gel.update({"sha256": empreinte, "octets": ORACLE.stat().st_size,
                "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "paires": len(sorties), "refaits": oracle["refaits"]})
    write_json(GEL, gel)
    (S25 / "empreinte-oracle.txt").write_text(empreinte + "\n", encoding="utf-8")
    print("[%s] %d paires reposees, oracle re-scelle : sha256 %s"
          % (label, len(cibles), empreinte))
    for t, v in oracle["accord_par_type"].items():
        print("     %-14s %3d/%-3d  %.1f %%" % (t, v["accord"], v["n"], 100 * v["taux"]))
    return oracle


def refaire_sommes(reprise: bool = False) -> dict:
    """Repose UNIQUEMENT les sommes, sous la table que le monde enonce.

    Publie comme une phase a part (`sommes`) : le premier passage est reste au
    dossier, et la raison est ecrite dans la barriere. L'oracle est re-scelle
    apres fusion ; l'ancien sceau n'est pas efface du rapport.
    """
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))["paires"]
    oracle = json.loads(ORACLE.read_text(encoding="utf-8"))
    e = elu()
    prof = Prof(e["code"], phase="sommes")
    par_id = {r["id"]: r for r in oracle["reponses"]}
    cibles = [p for p in paires if p["type"] in ("somme", "somme_trois")]
    t0 = time.perf_counter()
    for n, p in enumerate(cibles, start=1):
        r = prof.generer(SYSTEME, prompt(p["faits"], p["question_texte"]), MAX_TOKENS)
        officielle, accord, motif = canoniser(p, r["texte"])
        par_id[p["id"]].update({
            "reponse_officielle": " ".join(officielle), "accord": bool(accord),
            "strict": bool(accord), "motif": motif, "texte_brut": r["texte"],
            "secondes": r["secondes"]})
        if n % 25 == 0 or n == len(cibles):
            print("  [sommes] %d/%d (%.2f s/question)"
                  % (n, len(cibles), (time.perf_counter() - t0) / n), flush=True)
    sorties = [par_id[r["id"]] for r in oracle["reponses"]]
    oracle.update(agreger(sorties))
    oracle["reponses"] = sorties
    oracle["paires"] = len(sorties)
    oracle["sommes_refaites"] = {"n": len(cibles),
                                 "raison": "le monde enonce ses sommes (premier passage : 3 exemples, consigne sans calcul)"}
    write_json(ORACLE, oracle)
    empreinte = hashlib.sha256(ORACLE.read_bytes()).hexdigest()
    gel = json.loads(GEL.read_text(encoding="utf-8"))
    gel.update({"sha256": empreinte, "octets": ORACLE.stat().st_size,
                "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "paires": len(sorties),
                "sommes_refaites": oracle["sommes_refaites"]})
    write_json(GEL, gel)
    (S25 / "empreinte-oracle.txt").write_text(empreinte + "\n", encoding="utf-8")
    print("[sommes] oracle re-scelle : sha256 %s" % empreinte)
    for t, v in oracle["accord_par_type"].items():
        print("     %-14s %3d/%-3d  %.1f %%" % (t, v["accord"], v["n"], 100 * v["taux"]))
    return oracle


def prompt(faits: list[dict], question: str) -> str:
    lignes = ["- « %s » -> « %s »" % (f.get("q", ""), f.get("r", ""))
              for f in faits if f.get("q")]
    return ("Connaissances (les seuls faits que tu connais) :\n%s\n\n"
            "Question : %s\nReponse :" % ("\n".join(lignes) if lignes else "aucune",
                                          question))


def main() -> None:
    ap = argparse.ArgumentParser(description="S25 : le nouvel oracle gele")
    ap.add_argument("--reprise", action="store_true",
                    help="reprend la sauvegarde partielle et ne paie que le manquant")
    ap.add_argument("--sommes", action="store_true",
                    help="repasse les seules sommes sous la table que le monde enonce")
    ap.add_argument("--raisonnement", action="store_true",
                    help="repasse les paires de raisonnement sous une consigne qui autorise la phrase")
    ap.add_argument("--chaines", action="store_true",
                    help="repasse les seules chaines/comparaisons que le maitre a manquees")
    a = ap.parse_args()
    if a.sommes:
        refaire_sommes(a.reprise)
        return
    if a.raisonnement:
        from s25_examen import SYSTEME_RAISONNEMENT
        refaire(("explication", "croisement"), "raisonnement_corpus",
                SYSTEME_RAISONNEMENT, "raisonnement")
        return
    if a.chaines:
        from s25_examen import SYSTEME_RAISONNEMENT
        refaire(("chaine", "comparaison"), "chaine_corpus_fin",
                SYSTEME_RAISONNEMENT, "chaine", echecs_seulement=True)
        return
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))["paires"]
    vocab = json.loads((S25 / ("vocab_v%d.json" % json.loads(
        PAIRES.read_text(encoding="utf-8"))["vocab"])).read_text(encoding="utf-8"))
    e = elu()
    prof = Prof(e["code"], phase="regeneration")
    ordre = sorted(range(len(paires)),
                   key=lambda i: ("\n".join("%s -> %s" % (f.get("q"), f.get("r"))
                                            for f in paires[i]["faits"]), i))
    sorties: list[dict | None] = [None] * len(paires)
    partiel = S25 / "oracle-s25.partiel.json"
    deja = {}
    if a.reprise and partiel.exists():
        deja = {r["id"]: r for r in json.loads(partiel.read_text(encoding="utf-8"))["reponses"]}
    par_id = {p["id"]: i for i, p in enumerate(paires)}
    for rid, r in deja.items():
        if rid in par_id:
            sorties[par_id[rid]] = r
    ordre = [i for i in ordre if paires[i]["id"] not in deja]
    t0 = time.perf_counter()
    for n, i in enumerate(ordre, start=1):
        p = paires[i]
        r = prof.generer(SYSTEME, prompt(p["faits"], p["question_texte"]), MAX_TOKENS)
        officielle, accord, motif = canoniser(p, r["texte"])
        sorties[i] = {
            "id": p["id"], "zone": p["zone"], "type": p["type"], "split": p["split"],
            "question": p["question_texte"], "reponse_monde": p["reponse_texte"],
            "reponse_officielle": " ".join(officielle), "accord": bool(accord),
            "strict": bool(contient_strict(r["texte"], p["reponse"])) if p["zone"] != "refus" else accord,
            "motif": motif, "texte_brut": r["texte"], "secondes": r["secondes"],
            "inconnus": p["inconnus"],
        }
        if n % 50 == 0 or n == len(ordre):
            # Sauvegarde partielle : 448 appels payes ont deja ete perdus une
            # fois dans cette session (redemarrage du runner).
            write_json(partiel, {"reponses": [x for x in sorties if x is not None]})
            print("  [oracle] %d/%d  (%.2f s/question)" % (n + len(deja), len(paires),
                                                           (time.perf_counter() - t0) / n),
                  flush=True)
    sorties = [s for s in sorties if s is not None]

    par_type = defaultdict(lambda: [0, 0])
    par_zone = defaultdict(lambda: [0, 0])
    for s in sorties:
        par_type[s["type"]][0] += int(s["accord"])
        par_type[s["type"]][1] += 1
        par_zone[s["zone"]][0] += int(s["accord"])
        par_zone[s["zone"]][1] += 1
    inventions = [s for s in sorties if s["zone"] == "refus" and not s["accord"]]

    blob = {
        "schema": "numenia.s25.oracle/1",
        "modele": e["nom"], "modele_tag": e["tag"], "candidat": e["code"],
        "role": "professeur de reponses du nouveau corpus (S25)",
        "canal": "fichier de reponses : texte brut + reponse officielle canonisee",
        "protocole": {"systeme": SYSTEME, "max_tokens": MAX_TOKENS,
                      "temperature": 0.0, "seed": 42, "top_k": 1,
                      "forme": "faits « q -> r » puis la question",
                      "ordre": "par bloc de faits (cache de prefixe du serveur)"},
        "vocab": len(vocab), "paires": len(sorties),
        "secondes": round(time.perf_counter() - t0, 1),
        "accord_global": round(sum(1 for s in sorties if s["accord"]) / max(1, len(sorties)), 4),
        "accord_par_type": {t: {"accord": v[0], "n": v[1], "taux": round(v[0] / v[1], 4)}
                            for t, v in sorted(par_type.items())},
        "accord_par_zone": {z: {"accord": v[0], "n": v[1], "taux": round(v[0] / v[1], 4)}
                            for z, v in sorted(par_zone.items())},
        "inventions_hors_savoir": {"n": len(inventions),
                                   "cas": [{"id": s["id"], "texte": s["texte_brut"]}
                                           for s in inventions[:6]]},
        "reponses": sorties,
    }
    write_json(ORACLE, blob)
    empreinte = hashlib.sha256(ORACLE.read_bytes()).hexdigest()
    write_json(GEL, {
        "schema": "numenia.s25.gel-oracle/1",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "fichier": "data/lab/s25/oracle-s25.json",
        "sha256": empreinte,
        "octets": ORACLE.stat().st_size,
        "paires": len(sorties),
        "professeur": {"nom": e["nom"], "tag": e["tag"], "candidat": e["code"],
                       "elu_le": (json.loads((S25 / "election.json").read_text(encoding="utf-8"))
                                  .get("oracle_gele", {}).get("fichier"))},
        "protocole": blob["protocole"],
        "regle": ("R4 : le double copie ce texte-la. Le service qui l'a produit "
                  "n'est pas la reference ; le fichier scelle l'est."),
        "recall": ("`python scripts/lab/s25_double.py --rappeler` verifie l'empreinte "
                   "et rejoue le juge sur ce fichier seul"),
    })
    (S25 / "empreinte-oracle.txt").write_text(empreinte + "\n", encoding="utf-8")
    print("[oracle] %d paires en %.0f s | accord global %.1f %%"
          % (len(sorties), blob["secondes"], 100 * blob["accord_global"]))
    for t, v in blob["accord_par_type"].items():
        print("     %-14s %3d/%-3d  %.1f %%" % (t, v["accord"], v["n"], 100 * v["taux"]))
    print("[oracle] inventions hors savoir : %d" % len(inventions))
    print("[R4] oracle gele : sha256 %s" % empreinte)


if __name__ == "__main__":
    main()
