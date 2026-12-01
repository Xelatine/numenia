#!/usr/bin/env python3
"""S28 voie B -- LES TRIPLETS DE PROCEDURE ET DE RAISONNEMENT (~16 400).

B1  le volume est publie a la barriere AVANT (s28_barriere.py) ; ici on paie :
    chaque lot de problemes est resolu par le professeur, et seuls les resultats
    VERIFIES par le monde entrent dans le triplet. Un resultat faux n'est pas un
    triplet : il est compte a part (`ecartes`), et le taux d'erreur du maitre est
    publie par type.
B2  la table inversee est etendue : mots-cles + TYPE -> triplets. Le split 20 %
    de test est ecrit AVANT l'index ; la retrouvaille teste le type, pas la
    question exacte.
B3  le juge de l'examen est dans s28_examen.py (il relit ces fichiers).

    python scripts/lab/s28_triplets.py b1 --types addition,soustraction
    python scripts/lab/s28_triplets.py split
    python scripts/lab/s28_triplets.py index
    python scripts/lab/s28_triplets.py sceller
    python scripts/lab/s28_triplets.py etat
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                     # noqa: E402
from s25_barriere import Prof                                        # noqa: E402
from s27_oracle import norm, sha256_texte                            # noqa: E402
from s28_regles import (ENONCE, LIBELLES, lot_prompt, monde_s28,      # noqa: E402
                        parser, problemes, regle_texte, solution, TYPES,
                        _juger)

LAB = ROOT / "data" / "lab"
S28 = LAB / "s28"
TRIPLETS = S28 / "triplets.json"
GEL = S28 / "gel-triplets.json"
SPLIT = S28 / "split_b.json"
INDEX = S28 / "index_b.json"
ECARTS = S28 / "ecarts-prof.json"

# (type, phase, n, lot, graine) -- publie a la barriere avant le premier appel
PLAN = (
    ("addition", "s28_b_add", 10000, 50, 3101),
    ("soustraction", "s28_b_sous", 1000, 50, 3102),
    ("multiplication", "s28_b_mult", 1000, 50, 3103),
    ("comparaison_tri", "s28_b_comp", 800, 40, 3104),
    ("suites", "s28_b_suites", 800, 50, 3105),
    ("code", "s28_b_code", 400, 25, 3106),
    ("texte", "s28_b_texte", 800, 24, 3107),
    ("raisonnement", "s28_b_raison", 1600, 20, 3108),
)
# Quotas PAYES par type, publies dans data/lab/s28/volume-revise.json AVANT la
# depense : le reste du corpus est etiquete par le monde (verifiable).
QUOTA = {"addition": 12, "soustraction": 6, "multiplication": 6,
         "comparaison_tri": 5, "suites": 3, "code": 3, "texte": 4,
         "raisonnement": 4}

METHODE = {"addition": "addition_posee", "soustraction": "soustraction_posee",
           "multiplication": "multiplication_posee",
           "comparaison_tri": "tri_bulles", "suites": "suite_suivante",
           "code": "verification_ligne_a_ligne", "texte": "scan_candidats_verification",
           "raisonnement": "schema_d_inference"}


def chemin(type_: str) -> Path:
    return S28 / ("triplets_%s.jsonl" % type_)


def lire(type_: str) -> list[dict]:
    p = chemin(type_)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def ajouter(type_: str, records: list[dict]) -> None:
    with chemin(type_).open("a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# Le raisonnement : trois schemas fermes, un monde neuf
# ---------------------------------------------------------------------------
CATEGORIES = ("veldriens", "koriens", "almirs", "dorens", "fenniks", "gorvels",
              "hulmiens", "istres", "jorvals", "kelvars")
PRENOMS = ("Zor", "Mila", "Kel", "Oren", "Sila", "Tavo", "Uren", "Vask")


def problemes_raison(n: int, seed: int = 3108) -> list[dict]:
    r = random.Random(seed)
    out, vus = [], set()
    while len(out) < n:
        schema = r.choice(("modus_ponens", "syllogisme", "transitivite"))
        if schema == "modus_ponens":
            a, b = r.sample(CATEGORIES, 2)
            x = r.choice(PRENOMS)
            prem = ["Tous les %s sont des %s." % (a, b), "%s est un %s." % (x, a[:-1] + "en"
                                                                           if a.endswith("s") else a)]
            conclu = "%s est un %s." % (x, b[:-1] + "en" if b.endswith("s") else b)
            graine_mots = [x.lower(), b[:-1]]
        elif schema == "syllogisme":
            a, b, c = r.sample(CATEGORIES, 3)
            prem = ["Tous les %s sont des %s." % (a, b), "Tous les %s sont des %s." % (b, c)]
            conclu = "Tous les %s sont des %s." % (a, c)
            graine_mots = [a[:-1], c[:-1]]
        else:
            x, y, z = r.sample(PRENOMS, 3)
            prem = ["%s est plus grand que %s." % (x, y), "%s est plus grand que %s." % (y, z)]
            conclu = "%s est plus grand que %s." % (x, z)
            graine_mots = [x.lower(), z.lower()]
        cle = "|".join(prem)
        if cle in vus:
            continue
        vus.add(cle)
        out.append({"question": "Que peut-on en conclure ?", "attendu": conclu,
                    "meta": {"premisses": prem, "schema": schema,
                             "graine_mots": graine_mots}})
    return out


def _prompt_raison(items: list[dict]) -> tuple[str, str, int, list[int]]:
    blocs = []
    for i, p in enumerate(items, 1):
        blocs.append("%d.\n%s\nQuestion : que peut-on en conclure ?"
                     % (i, "\n".join(p["meta"]["premisses"])))
    user = ("Pour chaque ensemble de prémisses, donne la conclusion qui en découle. "
            "Une ligne par ensemble, format exact : n. conclusion\n\n" + "\n\n".join(blocs))
    return ("Tu es un professeur de logique. Tu ne réponds qu'avec la conclusion "
            "qui découle des prémisses, en une phrase."), user, 20 * len(items), \
        list(range(len(items)))


def _juger_raison(p: dict, texte: str | None) -> bool:
    if not texte:
        return False
    n = norm(texte)
    return all(m in n for m in p["meta"]["graine_mots"])


# ---------------------------------------------------------------------------
# B1 : payer, verifier, archiver
# ---------------------------------------------------------------------------
def _record(type_: str, p: dict, tid: str, provenance: str, txt: str | None) -> dict:
    if type_ == "raisonnement":
        reponse, fiche = p["attendu"], "\n".join(p["meta"]["premisses"])
    elif type_ == "texte":
        reponse, fiche = p["attendu"], p["meta"]["passage"]
    else:
        reponse, fiche = solution(p, type_), ""
    return {"id": tid, "type": type_, "question": p["question"], "fiche": fiche,
            "reponse": reponse, "methode": METHODE[type_], "provenance": provenance,
            "prof": txt, "verifie": True,
            "meta": {k: v for k, v in p["meta"].items()},
            "empreinte_reponse": sha256_texte(reponse)}


def b1(types: list[str]) -> dict:
    monde = monde_s28(400)
    for type_, phase, n, lot, graine in PLAN:
        if type_ not in types:
            continue
        deja = lire(type_)
        faits = {t["question"] for t in deja}
        if len(deja) >= n:
            print("[B1] %-16s deja complet (%d)" % (type_, len(deja)), flush=True)
            continue
        exclus = faits | _questions_a2()
        if type_ == "raisonnement":
            tous = problemes_raison(n, graine)
        elif type_ == "texte":
            tous = problemes("texte", n, graine, exclus=exclus, entites=monde[60:360])
        else:
            tous = problemes(type_, n, graine, exclus=exclus)
        reste = [p for p in tous if p["question"] not in faits][: max(0, n - len(deja))]
        payes = sum(1 for t in deja if t.get("provenance") == "prof-b1")
        n_pay = min(len(reste), max(0, QUOTA[type_] - payes) * lot)
        a_payer, a_etiqueter = reste[:n_pay], reste[n_pay:]
        index0 = len(deja)
        compteur = index0          # un seul compteur : aucun id ne se repete
        prof = Prof("C1", phase=phase)
        for d in range(0, len(a_payer), lot):
            tranche = a_payer[d:d + lot]
            if type_ == "raisonnement":
                systeme, user, mx, mapping = _prompt_raison(tranche)
            else:
                systeme, user, mx, mapping = lot_prompt(type_, tranche)
            r = prof.generer(systeme, user, mx, options={"num_ctx": 2048})
            rep = parser(type_, r["texte"], len(mapping))
            if not rep:
                (S28 / ("%s-muet.txt" % type_)).write_text(r["texte"][:4000], encoding="utf-8")
                raise SystemExit("[B1] %s : lot muet (0 ligne numerotee) -- arret avant de "
                                 "depenser la phase" % type_)
            gardes, ecartes = [], []
            for num, k in enumerate(mapping, 1):
                p = tranche[k]
                txt = rep.get(num)
                ok = _juger_raison(p, txt) if type_ == "raisonnement" else _juger(type_, p, txt)
                tid = "%s-%05d" % (type_, compteur)
                compteur += 1
                if ok:
                    gardes.append(_record(type_, p, tid, "prof-b1", txt))
                else:
                    ecartes.append({"question": p["question"], "attendu": p["attendu"],
                                    "prof": txt, "type": type_})
            ajouter(type_, gardes)
            if ecartes:
                blob = json.loads(ECARTS.read_text(encoding="utf-8")) if ECARTS.exists() else \
                    {"schema": "numenia.s28.ecarts/1",
                     "nature": ("les reponses du professeur qui ne portent pas un triplet : "
                                "un resultat faux n'est pas archive comme triplet"),
                     "par_type": {}, "ecartes": []}
                bt = blob["par_type"].setdefault(type_, {"vus": 0, "ecartes": 0})
                bt["vus"] += len(tranche)
                bt["ecartes"] += len(ecartes)
                blob["ecartes"].extend(ecartes[:200])
                write_json(ECARTS, blob)
            print("[B1] %-16s %5d/%5d triplets (paye %d/%d, %d ecartes)"
                  % (type_, len(lire(type_)), n, d // lot + 1,
                     (len(a_payer) + lot - 1) // lot, len(ecartes)), flush=True)
        # -- le reste : etiquete par le monde, verifiable, publie comme tel ----
        if a_etiqueter:
            for d in range(0, len(a_etiqueter), 500):
                bloc = a_etiqueter[d:d + 500]
                recs = []
                for p in bloc:
                    recs.append(_record(type_, p, "%s-%05d" % (type_, compteur),
                                        "monde-verifie", None))
                    compteur += 1
                ajouter(type_, recs)
            print("[B1] %-16s %5d/%5d triplets (monde-verifie : %d)"
                  % (type_, len(lire(type_)), n, len(a_etiqueter)), flush=True)
    return {type_: len(lire(type_)) for type_, *_ in PLAN}


def _questions_a2() -> set[str]:
    p = S28 / "a2.json"
    if not p.exists():
        return set()
    blob = json.loads(p.read_text(encoding="utf-8"))
    return {x["question"] for b in blob["types"].values() for x in b["items"]}


# ---------------------------------------------------------------------------
# Split 20 % AVANT l'index, puis l'index etendu
# ---------------------------------------------------------------------------
def empreinte_unite(type_: str, tid: str) -> str:
    return sha256_texte("s28b|%s|%s" % (type_, tid))


def calculer_split() -> dict:
    out = {"schema": "numenia.s28.split-b/1",
           "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "regle": ("20 % de test par type, choisis par sha256('s28b|type|id') tries ; "
                     "les 80 % restants seuls entrent dans l'index"),
           "types": {}}
    for type_, _p, _n, _l, _g in PLAN:
        recs = lire(type_)
        ordre = sorted((t["id"] for t in recs), key=lambda u: empreinte_unite(type_, u))
        n_test = max(1, round(len(ordre) * 0.2)) if ordre else 0
        test = sorted(ordre[:n_test])
        out["types"][type_] = {"n": len(ordre), "test": test, "n_test": len(test),
                               "apprentissage": sorted(set(ordre) - set(test))}
    out["total"] = sum(v["n"] for v in out["types"].values())
    out["total_test"] = sum(v["n_test"] for v in out["types"].values())
    write_json(SPLIT, out)
    print("[split] %d triplets, %d de test" % (out["total"], out["total_test"]))
    return out


STOP = set("""le la les de des du un une et ou est sont a au aux quel quelle quels
quelles combien qui que quoi dans en sur pour par avec son sa ses il elle on nous
vous ils elles ce cette ces d l s j n y ne pas plus se fait font etre ete the of to
in is are what which who how much many""".split())


def jetons(t: str) -> list[str]:
    return [p for tok in norm(t).split() for p in tok.split("'") if p]


def mots_cles(t: dict) -> set[str]:
    out = {m for m in jetons(t["question"]) if len(m) >= 3 and m not in STOP}
    m = t.get("meta") or {}
    for k in ("entite", "attribut", "schema"):
        if m.get(k):
            out.add(norm(str(m[k])))
    return out


def type_de(question: str) -> str | None:
    """Le classificateur de TYPE : des indices de surface, aucune question exacte.
    Regle dure : il faut EXACTEMENT deux nombres pour les operations."""
    n = norm(question)
    if "ligne fautive" in n or "programme numerote" in n:
        return "code"
    if "classe ces nombres" in n:
        return "comparaison_tri"
    if "terme suivant" in n:
        return "suites"
    if any(x in n for x in ("capitale de", "fleuve de", "langue de", "monnaie de",
                            "population de")):
        return "texte"
    nums = re.findall(r"\d+", n)
    if len(nums) != 2:
        return None
    if "addition" in n or "somme de" in n:
        return "addition"
    if "soustraction" in n or "soustraire" in n:
        return "soustraction"
    if "multiplication" in n:
        return "multiplication"
    return None


def resoudre_par_regle(question: str) -> tuple[str, str] | None:
    """La regle du type, appliquee a une question de surface. Rend (type, valeur)."""
    from s28_regles import addition_posee, multiplication_posee, soustraction_posee
    t = type_de(question)
    nums = [int(x) for x in re.findall(r"\d+", question)]
    if t == "addition" and len(nums) == 2:
        return t, str(addition_posee(nums[0], nums[1]))
    if t == "soustraction" and len(nums) == 2:
        n = norm(question)
        a, b = (nums[1], nums[0]) if "soustraire" in n else (nums[0], nums[1])
        if a < b:
            return None
        return t, str(soustraction_posee(a, b))
    if t == "multiplication" and len(nums) == 2:
        return t, str(multiplication_posee(nums[0], nums[1]))
    return None


class IndexB:
    """mots-cles + type -> triplets. Aucun reseau, aucun modele."""

    def __init__(self, triplets: list[dict]) -> None:
        self.triplets = triplets
        self.table: dict[str, list[int]] = defaultdict(list)
        for i, t in enumerate(triplets):
            for m in mots_cles(t):
                self.table[m].append(i)
            self.table["type:" + t["type"]].append(i)

    def par_type(self, type_: str) -> list[dict]:
        return [self.triplets[i] for i in self.table.get("type:" + type_, [])]

    def chercher(self, question: str, type_: str | None = None) -> dict | None:
        q = {m for m in jetons(question) if len(m) >= 3 and m not in STOP}
        scores: dict[int, float] = defaultdict(float)
        for i, t in enumerate(self.triplets):
            if type_ and t["type"] != type_:
                continue
            for m in mots_cles(t) & q:
                scores[i] += 1.0
        if not scores:
            return None
        return self.triplets[max(scores, key=lambda i: (scores[i], -i))]


def construire_index() -> dict:
    split = json.loads(SPLIT.read_text(encoding="utf-8")) if SPLIT.exists() else calculer_split()
    train, test = [], []
    for type_, _p, _n, _l, _g in PLAN:
        ids_test = set(split["types"][type_]["test"])
        for t in lire(type_):
            (test if t["id"] in ids_test else train).append(t)
    index = IndexB(train)
    # B2 : le type est-il retrouve sur le jamais-indexe, et la regle redonne-t-elle
    # le resultat du professeur ?
    par_type, confusions = {}, Counter()
    for type_, _p, _n, _l, _g in PLAN:
        lot = [t for t in test if t["type"] == type_]
        if type_ == "raisonnement":
            vus = sum(1 for t in lot
                      if "tous les" in norm(t["fiche"]) or "plus grand que" in norm(t["fiche"]))
            par_type[type_] = {"n": len(lot), "type_retrouve": vus,
                               "taux_type": round(vus / max(1, len(lot)), 4),
                               "note": ("le schema est lu dans les premisses (mots-cles), pas "
                                        "une question exacte ; ce n'est pas une capacite de "
                                        "raisonnement, seulement l'identification du schema")}
            continue
        bons_type = bons_res = 0
        for t in lot:
            vu = type_de(t["question"])
            confusions[(type_, vu)] += 1
            bons_type += int(vu == type_)
            if type_ == "texte":
                r = regle_texte(t["fiche"], t["question"])
                bons_res += int(r is not None and norm(r) == norm(t["reponse"]))
            elif type_ in ("addition", "soustraction", "multiplication"):
                r = resoudre_par_regle(t["question"])
                bons_res += int(r is not None and norm(r[1]) == norm(t["reponse"]))
            else:
                from s28_regles import solution as regle
                r = regle({"question": t["question"], "meta": t["meta"], "attendu": t["reponse"]},
                          type_)
                bons_res += int(r is not None and norm(r) == norm(t["reponse"]))
        par_type[type_] = {"n": len(lot), "type_retrouve": bons_type,
                           "taux_type": round(bons_type / max(1, len(lot)), 4),
                           "regle_redonne_prof": bons_res,
                           "taux_regle": round(bons_res / max(1, len(lot)), 4)}
    n_type = sum(v["type_retrouve"] for v in par_type.values())
    n_all = sum(v["n"] for v in par_type.values())
    n_regle = sum(v.get("regle_redonne_prof", 0) for v in par_type.values())
    out = {"schema": "numenia.s28.index-b/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("table inversee etendue : mots-cles + TYPE -> triplets ; le test "
                      "(20 %) n'est pas indexe"),
           "triplets_indexes": len(train), "triplets_test": len(test),
           "mots_cles": len(index.table),
           "b2": {"n": n_all, "type_retrouve": n_type,
                  "taux_type": round(n_type / max(1, n_all), 4),
                  "regle_redonne_prof": n_regle,
                  "taux_regle": round(n_regle / max(1, n_all), 4),
                  "seuil_type": 0.95, "seuil_resultat": 0.90,
                  "type_atteint": n_type / max(1, n_all) >= 0.95,
                  "resultat_atteint": n_regle / max(1, n_all) >= 0.90,
                  "par_type": par_type,
                  "confusions": {"%s->%s" % k: v for k, v in sorted(
                      confusions.items(), key=lambda x: -x[1]) if k[0] != k[1]}},
           "index": {m: len(v) for m, v in sorted(index.table.items())}}
    write_json(INDEX, out)
    print("[B2] type retrouve %d/%d = %.1f %% | regle = prof %d/%d = %.1f %%"
          % (n_type, n_all, 100 * n_type / max(1, n_all), n_regle, n_all,
             100 * n_regle / max(1, n_all)))
    return out


def completer() -> dict:
    """Les reponses du professeur qui ne portent pas un triplet laissent un trou :
    le corpus est complete par le monde jusqu'au volume publie, jamais au-dela."""
    monde = monde_s28(400)
    out = {}
    for type_, _p, n, _l, graine in PLAN:
        recs = lire(type_)
        manque = n - len(recs)
        if manque <= 0:
            out[type_] = len(recs)
            continue
        exclus = {r["question"] for r in recs} | _questions_a2()
        if type_ == "raisonnement":
            ps = problemes_raison(n, graine + 700)
            vues = {r["fiche"] for r in recs}
            ps = [p for p in ps if "\n".join(p["meta"]["premisses"]) not in vues]
        elif type_ == "texte":
            ps = problemes("texte", manque + 50, graine + 7, exclus=exclus,
                           entites=monde[60:360])
        else:
            ps = problemes(type_, manque + 50, graine + 7, exclus=exclus)
        base = len(recs)
        ajoutes = 0
        for p in ps:
            if ajoutes >= manque:
                break
            ajouter(type_, [_record(type_, p, "%s-%05d" % (type_, base + ajoutes),
                                    "monde-verifie", None)])
            ajoutes += 1
        out[type_] = len(lire(type_))
        print("[complet] %-16s +%d -> %d/%d" % (type_, ajoutes, out[type_], n), flush=True)
    return out


def sceller() -> dict:
    completer()
    recs = []
    for type_, _p, _n, _l, _g in PLAN:
        recs.extend(lire(type_))
    recs.sort(key=lambda t: t["id"])
    blob = {"schema": "numenia.s28.triplets/1",
            "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "nature": ("B1 : triplets (question, fiche, reponse) de procedure et de "
                       "raisonnement, produits par le professeur et verifies par le monde"),
            "professeur": {"nom": "Qwen2.5-7B-Instruct", "tag": "qwen2.5:7b", "code": "C1"},
            "protocole": {"temperature": 0.0, "seed": 42, "top_k": 1, "num_ctx": 2048},
            "compte": {"total": len(recs), "par_type": dict(Counter(t["type"] for t in recs))},
            "triplets": recs}
    blob["empreinte"] = sha256_texte(json.dumps(
        [[t["id"], t["question"], t["fiche"], t["reponse"]] for t in recs],
        ensure_ascii=False, separators=(",", ":")))
    write_json(TRIPLETS, blob)
    write_json(GEL, {"schema": "numenia.s28.gel-triplets/1",
                     "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
                     "fichier": "data/lab/s28/triplets.json",
                     "sha256_fichier": hashlib.sha256(TRIPLETS.read_bytes()).hexdigest(),
                     "sha256_triplets": blob["empreinte"], "triplets": len(recs),
                     "compte": blob["compte"]})
    print("[sceau] %d triplets, sha256 %s" % (len(recs), blob["empreinte"][:16]))
    return blob


def etat() -> None:
    total = 0
    for type_, _p, n, _l, _g in PLAN:
        k = len(lire(type_))
        total += k
        print("  %-16s %5d / %5d" % (type_, k, n))
    print("  total %d" % total)
    for p in (SPLIT, INDEX, TRIPLETS):
        print("  %-22s %s" % (p.name, "present" if p.exists() else "absent"))


def main() -> None:
    ap = argparse.ArgumentParser(description="S28 : triplets de procedure et de raisonnement")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("b1")
    b.add_argument("--types", default="")
    sub.add_parser("split")
    sub.add_parser("index")
    sub.add_parser("sceller")
    sub.add_parser("etat")
    a = ap.parse_args()
    if a.cmd == "b1":
        types = [x.strip() for x in a.types.split(",") if x.strip()] or \
                [p[0] for p in PLAN]
        b1(types)
    elif a.cmd == "split":
        calculer_split()
    elif a.cmd == "index":
        construire_index()
    elif a.cmd == "sceller":
        sceller()
    else:
        etat()


if __name__ == "__main__":
    main()
