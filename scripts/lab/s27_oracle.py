#!/usr/bin/env python3
"""S27 phase 1 -- LES TRIPLETS, L'INDEX INVERSE, LE PAS ZERO, LE SCEAU.

S26 a mesure un examen ; S27 demande au cerveau de repondre COMME le professeur
partout, pas seulement dans le monde de 30 entites. Une paire (question ->
reponse) ne suffit pas : le professeur repond dans un CONTEXTE. Le triplet est
donc :

    (question, fiche, reponse)

`fiche` est le contexte reellement fourni au professeur au moment ou sa reponse
a ete archivee : la liste des faits pour le monde S25, la fiche des faits
declares pour une conversation, le passage pour une recherche de texte, VIDE
pour les maths et les questions libres. Copier la reponse sans la fiche serait
croire que le maitre repond hors du monde ; la session publie la fiche.

O1 -- LE CORPUS. Deux sources, aucun appel pour la premiere :

    archive      les reponses deja payees par S25 et S26 (monde 408, tours de
                 conversation, maths, textes, reformulations, code), chacune
                 avec SA fiche et l'empreinte sha256 de sa reponse ;
    extension    des items neufs du meme type, payes ici et publies a la
                 barriere AVANT le premier appel (maths, textes, 3 variantes
                 par fait, code).

Le split d'etancheite 80/20 est calcule AVANT la construction, par empreinte
deterministe : les 20 % d'items de test sont EXCLUS de l'oracle. Le double ne
les connait pas ; il devra les relayer au professeur vivant (R1).

O2 -- LA TABLE INVERSEE. mot-cle -> triplets, sans reseau, sans modele. Les
mots d'attribut sont ramenes a leur classe (« ville », « administration » ->
capitale ; « riviere », « cours d'eau » -> fleuve). La retrouvaille des 149
reformulations S26 est TESTEE en leave-one-out : on retire le triplet cherche
de l'index, on repose sa question, et on exige que le triplet retrouve porte la
MEME reponse. Objectif publie : >= 95 %.

O3 -- LE PAS ZERO. Chaque triplet est repose au double en regime copie seule et
compare MOT-A-MOT : x/x, routes {"copie": n}, ou refus de livraison. Le point
zero est gele par sha256 des triplets (question + fiche + reponse) et
`--rappeler` le reconstruit bit-exact.

    python scripts/lab/s27_oracle.py publier      # chiffres, puis autorisation
    python scripts/lab/s27_oracle.py construire    # archive + extension
    python scripts/lab/s27_oracle.py index         # table inversee + test
    python scripts/lab/s27_oracle.py pas_zero      # juge + sceau
    python scripts/lab/s27_oracle.py rappeler      # rappel bit-exact
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                   # noqa: E402
from s25_barriere import Prof, ajouter                              # noqa: E402

LAB = ROOT / "data" / "lab"
S25 = LAB / "s25"
S26 = LAB / "s26"
EX = S26 / "examen"
REP = S26 / "reponses"
S27 = LAB / "s27"
S27.mkdir(parents=True, exist_ok=True)

ORACLE = S27 / "oracle_v2.json"
GEL = S27 / "gel-oracle-v2.json"
INDEX = S27 / "index.json"
VOLUME = S27 / "volume.json"
SPLIT = S27 / "split.json"
EXT = S27 / "extension.json"

SCHEMA = "numenia.s27.oracle/2"
REFUS = "je ne sais pas"

SYSTEME_LIBRE = (
    "Tu es un professeur de francais, utile et honnete. Reponds brievement, en "
    "francais, a ce qu'on te demande. Si tu ne sais pas, dis-le."
)
SYSTEME_TEXTE = (
    "Tu reponds a une question en te servant UNIQUEMENT du texte fourni. Recopie "
    "le groupe de mots du texte qui repond, sans phrase. Si le texte ne contient "
    "pas la reponse, reponds exactement : je ne sais pas."
)
SYSTEME_LIBRE_PROF = SYSTEME_LIBRE

# Le volume publie AVANT le premier appel (R1 de S25, inchange).
PHASES = (
    ("s27_maths", 300, "300 calculs neufs, une question courte, une reponse du professeur"),
    ("s27_textes", 30, "10 pays neufs x 3 attributs : le monde ecrit le passage, le professeur repond"),
    ("s27_reformulations", 90, "90 faits neufs, 3 reformulations chacun = 270 triplets"),
    ("s27_code", 20, "20 taches de code neuves, ecrites puis executees"),
    ("s27_relais", 102, "fidelite R2 : 102 items de test (E1 40, E2 19, E3 6, E4 7, E5 30) relayes au professeur vivant"),
    ("s27_croissance", 30, "R3 : 3 sessions x 10 questions inconnues reveles, archivees"),
    ("s27_chat", 20, "C1 : 20 questions libres du chat, relayees puis archivees"),
)
TOTAL = sum(p[1] for p in PHASES)


def charger(p) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


@lru_cache(maxsize=16384)
def norm(t: str) -> str:
    """Normalisation : fonction PURE, donc memorisable sans changer un resultat.

    S29 : sans ce cache, une question de 100 mots etait renormalisee quatre fois
    par `DoubleV3.repondre` (test de vide, cle exacte, mots de complexite) ; a
    600 caracteres, ces quatre passages pesaient plus que la recherche entiere.
    """
    t = (t or "").lower().replace("\u2019", "'")
    t = re.sub(r"[^a-z0-9àâçéèêëîïôûùüÿñæœ' ]+", " ", t)
    return " ".join(t.split())


def sha256_texte(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def sha256_fichier(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def nombres(t: str) -> list[int]:
    return [int(x) for x in re.findall(r"-?\d+", (t or "").replace(" ", ""))] or \
           [int(x) for x in re.findall(r"-?\d+", t or "")]


# ---------------------------------------------------------------------------
# Le volume : publie, puis autorise, avant tout appel
# ---------------------------------------------------------------------------
def publier() -> dict:
    volume = {
        "schema": "numenia.s27.volume/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("S27 : le volume de l'oracle etendu est chiffre et bloque AVANT "
                   "le premier appel ; le total publie ne se reecrit pas."),
        "objectif": {
            "triplets": "~1 500",
            "retrouvaille_reformulations": ">= 95 %",
            "fidelite": ">= 90 % de la performance PROF par epreuve de S26",
        },
        "phases": [{"phase": p, "appels": n, "definition": d} for p, n, d in PHASES],
        "total_appels": TOTAL,
        "gratuit": {"monde_s25": 408, "conversations": 200, "maths": 91,
                    "textes": 33, "reformulations": 149, "code": 30,
                    "note": "reemploi d'archives deja payees : 0 appel"},
        "split": ("80/20 par empreinte deterministe, calcule AVANT la construction ; "
                  "les 20 % de test sont exclus de l'oracle"),
        "regle": "aucun appel avant que ce fichier existe et que la phase soit publiee",
    }
    write_json(VOLUME, volume)
    print("[S27] volume publie : %d appels, %d phases" % (TOTAL, len(PHASES)))
    for p, n, d in PHASES:
        print("  %-20s %4d  %s" % (p, n, d))
    for p, n, d in PHASES:
        if p not in charger(S25 / "barriere.json")["budget"]:
            ajouter(p, n, "S27 %s" % d)
    print("[S27] phases ouvertes a la barriere ; 0 appel consomme")
    return volume


# ---------------------------------------------------------------------------
# Le split 80/20 : ecrit avant la construction, jamais apres
# ---------------------------------------------------------------------------
def empreinte_unite(epreuve: str, uid: str) -> str:
    return sha256_texte("s27|%s|%s" % (epreuve, uid))


def calculer_split() -> dict:
    exam = {n: charger(EX / ("%s.json" % n))["items"]
            for n in ("conversations", "maths", "code", "textes", "reformulations")}
    unites = {
        "E1": [c["id"] for c in exam["conversations"]],
        "E2": [x["id"] for x in exam["maths"] if x.get("question")],
        "E3": [x["id"] for x in exam["code"]],
        "E4": [x["id"] for x in exam["textes"] if x.get("valide")],
        "E5": [x["id"] for x in exam["reformulations"] if x.get("valide")],
    }
    out = {"schema": "numenia.s27.split/1",
           "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "regle": ("20 % de test par epreuve, choisis par sha256('s27|epreuve|id'), "
                     "tries ; les 80 % restants entrent seuls dans l'oracle"),
           "epreuves": {}}
    for ep, ids in unites.items():
        ordre = sorted(ids, key=lambda u: empreinte_unite(ep, u))
        n_test = max(1, round(len(ids) * 0.2))
        test = sorted(ordre[:n_test])
        out["epreuves"][ep] = {
            "n": len(ids), "test": test, "apprentissage": sorted(set(ids) - set(test)),
            "n_test": len(test), "n_apprentissage": len(ids) - len(test),
        }
    # E1 : ce ne sont pas les conversations mais les TOURS juges qui se comptent
    conv = {c["id"]: c for c in exam["conversations"]}
    tours = {}
    for cid in out["epreuves"]["E1"]["test"]:
        tours[cid] = [t["tour"] for t in conv[cid]["tours"]
                      if t.get("attendu") and t["texte"].rstrip().endswith("?")]
    out["epreuves"]["E1"]["test_tours"] = tours
    out["epreuves"]["E1"]["n_test_tours"] = sum(len(v) for v in tours.values())
    out["total_test"] = (out["epreuves"]["E1"]["n_test_tours"]
                         + sum(out["epreuves"][e]["n_test"] for e in ("E2", "E3", "E4"))
                         + 3 * out["epreuves"]["E5"]["n_test"])
    write_json(SPLIT, out)
    print("[split] 80/20 ecrit AVANT construction : %d items de test (%s)"
          % (out["total_test"], ", ".join("%s %d" % (e, out["epreuves"][e]["n_test"])
                                          for e in ("E1", "E2", "E3", "E4", "E5"))))
    print("        E1 : %d tours juges dans %d conversations de test"
          % (out["epreuves"]["E1"]["n_test_tours"], len(tours)))
    return out


def charger_split() -> dict:
    if not SPLIT.exists():
        return calculer_split()
    return charger(SPLIT)


def est_test(epreuve: str, uid: str) -> bool:
    s = charger_split()["epreuves"][epreuve]
    return uid in set(s["test"])


# ---------------------------------------------------------------------------
# Les triplets gratuits : le texte du maitre, avec la fiche qui l'a produit
# ---------------------------------------------------------------------------
def fiche_conversation(declares: dict) -> str:
    return "\n".join("- %s : %s" % (k, v) for k, v in declares.items())


def fiche_monde(faits: list[dict]) -> str:
    return "\n".join("- « %s » -> « %s »" % (f.get("q", ""), f.get("r", ""))
                     for f in faits if f.get("q"))


REFUS_MARQUEURS = ("je ne sais", "desole", "n'ai pas", "ne trouve", "n'existe pas",
                  "aucune", "pas d'information", "ne connais", "ne dispose",
                  "pas de contexte", "pas de pays", "pas de reponse", "impossible")


def sans_accent(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t)
                   if unicodedata.category(c) != "Mn")


def est_refus_large(t: str) -> bool:
    n = sans_accent(norm(t))
    return (not n) or any(m in n for m in REFUS_MARQUEURS)


def canoniser(type_: str, texte: str, attendu: str | None) -> str:
    """Canoniser, pas renormaliser (loi 1) : la valeur du monde si le maitre l'a
    dite, le refus unifie s'il a refuse, son texte sinon -- ses erreurs se
    copient telles quelles (D2)."""
    if type_ == "code":
        return texte
    if attendu:
        if type_ == "maths":
            try:
                if int(attendu) in nombres(texte):
                    return str(int(attendu))
            except (TypeError, ValueError):
                pass
        elif norm(attendu) in norm(texte):
            return attendu
    if est_refus_large(texte):
        return REFUS
    return texte


def triplet(tid: str, type_: str, question: str, fiche: str, reponse: str,
            provenance: str, source: str, meta: dict | None = None) -> dict:
    return {
        "id": tid, "type": type_, "question": question, "fiche": fiche,
        "reponse": reponse, "provenance": provenance, "source": source,
        "meta": meta or {},
        "empreinte_reponse": sha256_texte(reponse),
    }


def libres() -> list[dict]:
    """Les 810 triplets deja payes (hors items de test)."""
    split = charger_split()
    out: list[dict] = []

    # -- le monde de 30 entites (S25), fiche = les connaissances fournies ----
    paires = {p["id"]: p for p in charger(S25 / "paires.json")["paires"]}
    oracle = charger(S25 / "oracle-s25.json")
    for r in oracle["reponses"]:
        p = paires[r["id"]]
        out.append(triplet("V%04d" % len(out), "monde", p["question_texte"],
                           fiche_monde(p["faits"]), r["reponse_officielle"],
                           "oracle-s25", "data/lab/s25/oracle-s25.json",
                           {"zone": r["zone"], "type": r["type"], "accord": r["accord"]}))

    # -- E1 : les tours juges, fiche = les faits declares -------------------
    modeles = charger(REP / "modeles.json")
    convs = {c["id"]: c for c in charger(EX / "conversations.json")["items"]}
    e1 = modeles.get("PROF/SYSTEME", {}).get("E1", {})
    for cle, r in sorted(e1.items()):
        cid, tour = cle.split("/")
        if est_test("E1", cid):
            continue
        c = convs[cid]
        t = next(x for x in c["tours"] if x["tour"] == int(tour))
        out.append(triplet("V%04d" % len(out), "conversation", t["texte"],
                           fiche_conversation(c["declares"]),
                           canoniser("conversation", r["texte"], t.get("attendu")),
                           "s26_modeles", "data/lab/s26/reponses/modeles.json",
                           {"conversation": cid, "tour": int(tour),
                            "attendu": t.get("attendu")}))

    # -- E2 : maths, fiche vide ---------------------------------------------
    maths = {x["id"]: x for x in charger(EX / "maths.json")["items"]}
    for mid, r in sorted(modeles.get("PROF/TETE", {}).get("E2", {}).items()):
        if est_test("E2", mid):
            continue
        x = maths[mid]
        if not x.get("question"):
            continue
        out.append(triplet("V%04d" % len(out), "maths", x["question"], "",
                           canoniser("maths", r["texte"], x["attendu"]),
                           "s26_modeles", "data/lab/s26/reponses/modeles.json",
                           {"item": mid, "attendu": x["attendu"]}))

    # -- E4 : textes, fiche = le passage ------------------------------------
    textes = {x["id"]: x for x in charger(EX / "textes.json")["items"] if x.get("valide")}
    for tid, r in sorted(modeles.get("PROF/SYSTEME", {}).get("E4", {}).items()):
        if est_test("E4", tid):
            continue
        x = textes[tid]
        out.append(triplet("V%04d" % len(out), "texte", x["question"], x["passage"],
                           canoniser("texte", r["texte"], x["attendu"]),
                           "s26_modeles", "data/lab/s26/reponses/modeles.json",
                           {"item": tid, "attendu": x["attendu"]}))

    # -- E5 : reformulations, fiche vide ------------------------------------
    reform = {x["id"]: x for x in charger(EX / "reformulations.json")["items"]}
    for cle, r in sorted(modeles.get("PROF/TETE", {}).get("E5", {}).items()):
        rid, j = cle.split("/")
        if est_test("E5", rid):
            continue
        x = reform[rid]
        out.append(triplet("V%04d" % len(out), "reformulation", x["variantes"][int(j)], "",
                           canoniser("reformulation", r["texte"], x["attendu"]),
                           "s26_modeles", "data/lab/s26/reponses/modeles.json",
                           {"item": rid, "variante": int(j), "entite": x["entite"],
                            "attribut": x["attribut"], "attendu": x["attendu"]}))

    # -- E3 : code, la tache est la question --------------------------------
    for x in charger(EX / "code.json")["items"]:
        if est_test("E3", x["id"]):
            continue
        out.append(triplet("V%04d" % len(out), "code",
                           "Ecris en Python %s." % x["tache"], "", x["solution"],
                           "s26_code", "data/lab/s26/examen/code.json",
                           {"item": x["id"], "test": x["test"]}))
    return out


# ---------------------------------------------------------------------------
# L'extension : des items neufs du meme type, payes et publies
# ---------------------------------------------------------------------------
def _sauver_ext(data: dict) -> None:
    write_json(EXT, {"schema": "numenia.s27.extension/1", "triplets": sorted(
        data.values(), key=lambda t: t["id"])})


def _deja_ext() -> dict:
    return {t["id"]: t for t in charger(EXT)["triplets"]} if EXT.exists() else {}


def ext_maths() -> int:
    from s26_examen import calculs
    specs = calculs(300, seed=1337)
    data = _deja_ext()
    prof = Prof("C1", phase="s27_maths")
    faits = 0
    for s in specs:
        tid = "X-M-%s" % s["id"]
        if tid in data:
            continue
        q = "Quel est le résultat de l'opération %s ?" % s["expression"]
        r = prof.generer(SYSTEME_LIBRE_PROF, "Question : %s\nRéponse :" % q, 48)
        rep = s["attendu"] if int(s["attendu"]) in nombres(r["texte"]) else REFUS
        data[tid] = triplet(tid, "maths", q, "", rep, "extension",
                            "data/lab/s27/extension.json",
                            {"attendu": s["attendu"], "expression": s["expression"],
                             "texte_brut": r["texte"]})
        _sauver_ext(data)
        faits += 1
    print("[extension] maths : %d appels, %d triplets au total" % (faits, len(data)))
    return faits


PHRASES = {
    "capitale": "%s a pour capitale %s.",
    "fleuve": "Son fleuve principal s'appelle %s.",
    "langue": "La langue officielle du pays est %s.",
    "monnaie": "Sa monnaie est %s.",
    "population": "Sa population est de %s.",
}


def ext_textes() -> int:
    from s26_examen import entites, ATTRIBUTS
    pays = entites(60)[30:40]
    data = _deja_ext()
    prof = Prof("C1", phase="s27_textes")
    faits = 0
    for e in pays:
        lignes = []
        for attr, libelle, _v in ATTRIBUTS[:3]:
            lignes.append(PHRASES[attr] % (e["nom"], e["faits"][attr])
                          if attr == "capitale" else PHRASES[attr] % e["faits"][attr])
        passage = " ".join(lignes)
        for attr, libelle, _v in ATTRIBUTS[:3]:
            tid = "X-T-%s-%s" % (e["nom"], attr)
            if tid in data:
                continue
            q = "Quelle est %s de %s ?" % (libelle, e["nom"])
            r = prof.generer(SYSTEME_TEXTE,
                             "Texte : %s\n\nQuestion : %s\nRéponse :" % (passage, q), 48)
            valeur = e["faits"][attr]
            rep = valeur if norm(valeur) in norm(r["texte"]) else REFUS
            data[tid] = triplet(tid, "texte", q, passage, rep, "extension",
                                "data/lab/s27/extension.json",
                                {"entite": e["nom"], "attribut": attr,
                                 "attendu": valeur, "texte_brut": r["texte"]})
            _sauver_ext(data)
            faits += 1
    print("[extension] textes : %d appels, %d triplets au total" % (faits, len(data)))
    return faits


def ext_reformulations() -> int:
    """90 faits NEUFS : 30 pays que ni l'examen S26 ni la batterie de croissance
    n'utilisent (indices 100-129), trois attributs chacun."""
    from s26_examen import entites, ATTRIBUTS
    faits_src = [{"entite": e["nom"], "attribut": a, "libelle": l,
                  "valeur": e["faits"][a]}
                 for e in entites(140)[100:130] for a, l, _ in ATTRIBUTS[:3]]
    data = _deja_ext()
    prof = Prof("C1", phase="s27_reformulations")
    appels = 0
    for f in faits_src:
        tid0 = "X-R-%s-%s" % (f["entite"], f["attribut"])
        if (tid0 + "-0") in data:
            continue
        user = ("Voici un fait : %s, %s : %s.\nEcris TROIS questions differentes en "
                "francais dont la reponse est exactement « %s ». Chaque question doit "
                "nommer %s. Une par ligne, numerotee 1. 2. 3., sans reponse."
                % (f["entite"], f["libelle"], f["valeur"], f["valeur"], f["entite"]))
        r = prof.generer(SYSTEME_LIBRE_PROF, user, 90)
        appels += 1
        variantes = []
        for ligne in r["texte"].splitlines():
            m = re.match(r"\s*[1-3][.)]\s*(.+)$", ligne)
            if m and "?" in m.group(1):
                variantes.append(m.group(1).strip())
        variantes = [v for v in variantes if f["entite"].lower() in v.lower()][:3]
        for j, v in enumerate(variantes):
            tid = "%s-%d" % (tid0, j)
            data[tid] = triplet(tid, "reformulation", v, "", r["texte"], "extension",
                                "data/lab/s27/extension.json",
                                {"entite": f["entite"], "attribut": f["attribut"],
                                 "libelle": f["libelle"], "attendu": f["valeur"],
                                 "variante": j})
        _sauver_ext(data)
    print("[extension] reformulations : %d appels, %d triplets au total" % (appels, len(data)))
    return appels


TACHES_NEUVES = (
    ("double", "une fonction double(n) qui renvoie 2*n",
     "assert double(3) == 6 and double(0) == 0"),
    ("negatif", "une fonction negatif(n) qui renvoie True si n est negatif",
     "assert negatif(-1) is True and negatif(0) is False"),
    ("dernier", "une fonction dernier(liste) qui renvoie le dernier element",
     "assert dernier([1, 2, 3]) == 3"),
    ("premier_element", "une fonction premier_element(liste) qui renvoie le premier element",
     "assert premier_element(['a', 'b']) == 'a'"),
    ("aire", "une fonction aire(l, h) qui renvoie l'aire d'un rectangle",
     "assert aire(2, 3) == 6"),
    ("perimetre", "une fonction perimetre(l, h) qui renvoie le perimetre d'un rectangle",
     "assert perimetre(2, 3) == 10"),
    ("celsius", "une fonction fahrenheit_en_celsius(f) qui convertit (C = (F-32)*5/9)",
     "assert fahrenheit_en_celsius(32) == 0"),
    ("compter_mots", "une fonction compter_mots(s) qui compte les mots d'une phrase",
     "assert compter_mots('a b') == 2 and compter_mots('') == 0"),
    ("initiales", "une fonction initiales(s) qui renvoie les initiales des mots",
     "assert initiales('jean paul') == 'jp'"),
    ("somme_carres", "une fonction somme_carres(liste) qui renvoie la somme des carres",
     "assert somme_carres([1, 2]) == 5"),
    ("maximum_liste", "une fonction maximum_liste(liste) qui renvoie le plus grand element",
     "assert maximum_liste([2, 9, 4]) == 9"),
    ("minimum_liste", "une fonction minimum_liste(liste) qui renvoie le plus petit element",
     "assert minimum_liste([2, 9, 4]) == 2"),
    ("pair_liste", "une fonction pair_liste(liste) qui renvoie les nombres pairs",
     "assert pair_liste([1, 2, 4]) == [2, 4]"),
    ("inverser", "une fonction inverser(liste) qui renvoie la liste inversee",
     "assert inverser([1, 2, 3]) == [3, 2, 1]"),
    ("majuscules", "une fonction majuscules(s) qui met la chaine en majuscules",
     "assert majuscules('ab') == 'AB'"),
    ("minuscules", "une fonction minuscules(s) qui met la chaine en minuscules",
     "assert minuscules('AB') == 'ab'"),
    ("contient_mot", "une fonction contient_mot(s, m) qui dit si le mot m est dans s",
     "assert contient_mot('le chat', 'chat') is True"),
    ("divise", "une fonction divise(a, b) qui renvoie True si b divise a",
     "assert divise(6, 3) is True and divise(7, 3) is False"),
    ("produit", "une fonction produit(liste) qui renvoie le produit des elements",
     "assert produit([2, 3, 4]) == 24 and produit([]) == 1"),
    ("compte_lettre", "une fonction compte_lettre(s, c) qui compte les occurrences de c",
     "assert compte_lettre('banane', 'a') == 3"),
)


def ext_code() -> int:
    data = _deja_ext()
    prof = Prof("C1", phase="s27_code")
    appels = 0
    for i, (nom, tache, test) in enumerate(TACHES_NEUVES):
        tid = "X-K-%02d" % i
        if tid in data:
            continue
        r = prof.generer(SYSTEME_LIBRE_PROF,
                         "Ecris en Python %s. Reponds uniquement avec le code, sans "
                         "explication, sans test." % tache, 200)
        appels += 1
        m = re.search(r"```(?:python)?\s*(.+?)```", r["texte"], re.S)
        solution = (m.group(1) if m else r["texte"]).strip()
        data[tid] = triplet(tid, "code", "Ecris en Python %s." % tache, "", solution,
                            "extension", "data/lab/s27/extension.json",
                            {"test": test, "nom": nom, "texte_brut": r["texte"]})
        _sauver_ext(data)
    print("[extension] code : %d appels, %d triplets au total" % (appels, len(data)))
    return appels


def construire(phases: tuple[str, ...]) -> dict:
    if not VOLUME.exists():
        raise SystemExit("volume absent : 'publier' d'abord (aucun appel avant)")
    calculer_split()
    base = libres()
    print("[O1] archive : %d triplets gratuits (items de test exclus)" % len(base), flush=True)
    for nom, f in (("maths", ext_maths), ("textes", ext_textes),
                   ("reformulations", ext_reformulations), ("code", ext_code)):
        if nom in phases:
            f()
    ext = _deja_ext()
    tous = base + list(ext.values())
    # une question + une fiche identiques ne peuvent pas avoir deux reponses
    vus, gardes, doublons = {}, [], []
    for t in tous:
        cle = (norm(t["question"]), norm(t["fiche"]))
        if cle in vus:
            doublons.append({"question": t["question"], "garde": vus[cle]})
            continue
        vus[cle] = t["id"]
        gardes.append(t)
    # Canonisation finale (loi 1) : elle vaut pour l'archive ET l'extension.
    for i, t in enumerate(sorted(gardes, key=lambda x: x["id"])):
        t["reponse"] = canoniser(t["type"], t["reponse"],
                                 (t.get("meta") or {}).get("attendu"))
        t["empreinte_reponse"] = sha256_texte(t["reponse"])
        t["rang"] = i
    compte = Counter(t["type"] for t in gardes)
    blob = {
        "schema": SCHEMA,
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("S27 : triplets (question, fiche, reponse) du professeur elu ; la "
                   "fiche est le contexte REELLEMENT fourni quand la reponse a ete archivee"),
        "professeur": {"nom": "Qwen2.5-7B-Instruct", "tag": "qwen2.5:7b", "code": "C1"},
        "protocole": {"temperature": 0.0, "seed": 42, "top_k": 1, "num_ctx": 1024},
        "triplets": sorted(gardes, key=lambda x: x["id"]),
        "compte": {"total": len(gardes), "par_type": dict(sorted(compte.items())),
                   "archive": len(base), "extension": len(gardes) - len(base),
                   "doublons_ecartes": len(doublons)},
        "doublons": doublons[:20],
        "empreinte": None,
        "empreinte_reponses": sha256_texte(
            "".join(t["empreinte_reponse"] for t in sorted(gardes, key=lambda x: x["id"]))),
    }
    write_json(ORACLE, blob)
    print("[O1] oracle v2 ecrit : %d triplets %s" % (len(gardes), dict(compte)), flush=True)
    return blob


# ---------------------------------------------------------------------------
# O2 -- la table inversee, sans reseau
# ---------------------------------------------------------------------------
STOP = set("""le la les de des du un une et ou est sont a au aux quel quelle quels
quelles combien qui que quoi dans en sur pour par avec son sa ses il elle on nous
vous ils elles ce cette ces d l s j n y ne pas plus se sefait fait font etre ete
the of to in is are what which who how much many""".split())
# « ville » reste NEUTRE : elle nomme l'entite dans « la ville de X » (population)
# comme dans « la ville qui est la capitale » (capitale). Seuls les mots de
# l'attribut tranchent ; c'est la regle dure qui rend la table sure.
SYN = {
    "administration": "capitale", "administrative": "capitale",
    "administratif": "capitale", "chef": "capitale", "siege": "capitale",
    "capitale": "capitale",
    "riviere": "fleuve", "fleuves": "fleuve", "cours": "fleuve", "eau": "fleuve",
    "fleuve": "fleuve", "traverse": "fleuve",
    "langue": "langue", "langues": "langue", "parle": "langue", "parlent": "langue",
    "idiome": "langue", "langage": "langue",
    "monnaie": "monnaie", "devise": "monnaie", "argent": "monnaie",
    "monétaire": "monnaie", "monetaires": "monnaie",
    "population": "population", "habitants": "population", "habitant": "population",
    "peuple": "population",
}


def jetons(t: str) -> list[str]:
    """Les mots, apostrophe comprise : « d'habitants » porte « habitants ». """
    return [p for tok in norm(t).split() for p in tok.split("'") if p]


def mots_cles(t: dict) -> set[str]:
    out = set()
    for m in jetons(t["question"]):
        if len(m) < 3 or m in STOP:
            continue
        out.add(SYN.get(m, m))
    meta = t.get("meta") or {}
    if meta.get("attribut"):
        out.add(meta["attribut"])
    if meta.get("entite"):
        out.add(norm(meta["entite"]))
    return out


def entite_dans(question: str, t: dict) -> bool:
    e = (t.get("meta") or {}).get("entite")
    return bool(e) and norm(e) in norm(question)


SEUIL_SENS = 3.0


def classe_question(question: str) -> set[str]:
    return {SYN.get(m, m) for m in jetons(question) if len(m) >= 3}


def premiere_classe(question: str) -> str | None:
    """La PREMIERE classe nommee fait foi : « dans quelle langue s'expriment les
    habitants » est une question de langue, pas de population."""
    for m in jetons(question):
        c = SYN.get(m, m)
        if c in CLASSES:
            return c
    return None


CLASSES = ("capitale", "fleuve", "langue", "monnaie", "population")


def retrouver(index: "Index", question: str, exclure: str | None = None):
    """La reponse par le sens : deux regles dures, pas un sac de mots.

    1. la CLASSE d'attribut detectee (capitale, fleuve, langue, monnaie,
       population) restreint les candidats a cette classe ;
    2. l'ENTITE nommee restreint les candidats a cette entite -- une question
       sur une entite dont le fait manque ne recoit pas le fait d'une autre.

    Si aucune classe n'est detectee, la recherche retombe sur les mots-cles.
    """
    q = {SYN.get(m, m) for m in jetons(question) if len(m) >= 3}
    une = premiere_classe(question)
    classes = {une} if une else set()
    entite = None
    for t in index.triplets:
        e = (t.get("meta") or {}).get("entite")
        if e and norm(e) in norm(question):
            entite = e
            break
    if not classes or not entite:
        # La table inversee est une table de FAITS a attribut : une question de
        # code ou de calcul ne se « retrouve » pas par mots-cles, elle se relaie ;
        # et une entite ABSENTE de la table ne recoit jamais le fait d'une autre.
        return None, 0.0
    t, score = index.chercher(question, exclure, classes=classes, entite=entite)
    if t is None or score < SEUIL_SENS:
        return None, score
    attr = (t.get("meta") or {}).get("attribut")
    if classes and attr not in classes:
        return None, score
    return t, score


class Index:
    def __init__(self, triplets: list[dict]) -> None:
        self.triplets = triplets
        self.table: dict[str, list[int]] = defaultdict(list)
        for i, t in enumerate(triplets):
            for m in mots_cles(t):
                self.table[m].append(i)
        self.df = {m: len(v) for m, v in self.table.items()}
        self.n = len(triplets)

    def chercher(self, question: str, exclure: str | None = None,
                 classes: set[str] | None = None,
                 entite: str | None = None) -> tuple[dict | None, float]:
        q = {SYN.get(m, m) for m in jetons(question)
             if len(m) >= 3 and m not in STOP}
        scores: dict[int, float] = defaultdict(float)
        for i, t in enumerate(self.triplets):
            if exclure is not None and t["id"] == exclure:
                continue
            attr = (t.get("meta") or {}).get("attribut")
            nom = (t.get("meta") or {}).get("entite")
            # Regles dures : une classe detectee ne se melange pas a une autre,
            # une entite nommee ne recoit pas la reponse d'une autre entite.
            if classes and attr not in classes:
                continue
            if entite and norm(nom or "") != norm(entite):
                continue
            score = 0.0
            for m in mots_cles(t) & q:
                ids = self.table.get(m, [])
                score += math.log((self.n + 1) / (1 + len(ids)))
            scores[i] = score
        if not scores:
            return None, 0.0
        best = max(scores, key=lambda i: (scores[i], -i))
        return self.triplets[best], round(scores[best], 3)

    def export(self) -> dict:
        return {"mots": len(self.table), "triplets": self.n,
                "table": {m: sorted(v) for m, v in sorted(self.table.items())}}


def reformulations_s26() -> list[dict]:
    """Les 149 reformulations de S26, TESTEES seules (index de test, oracle intact).

    Les 20 % de test sont exclus de l'oracle, pas de la mesure de la table : on
    indexe ici les 149 reponses pour verifier la retrouvaille, puis on jette
    l'index. Ce qui entre dans l'oracle reste les 119 d'apprentissage.
    """
    modeles = charger(REP / "modeles.json")
    reform = {x["id"]: x for x in charger(EX / "reformulations.json")["items"]}
    out = []
    for cle, r in sorted(modeles.get("PROF/TETE", {}).get("E5", {}).items()):
        rid, j = cle.split("/")
        x = reform[rid]
        out.append(triplet("T-%s-%s" % (rid, j), "reformulation",
                           x["variantes"][int(j)], "",
                           canoniser("reformulation", r["texte"], x["attendu"]),
                           "s26_modeles", "data/lab/s26/reponses/modeles.json",
                           {"item": rid, "variante": int(j), "entite": x["entite"],
                            "attribut": x["attribut"], "attendu": x["attendu"]}))
    return out


def _mesure_retrouvaille(triplets: list[dict]) -> dict:
    index = Index(triplets)
    cibles = [t for t in triplets if t["type"] == "reformulation"]
    reussis = meme_fait = 0
    echecs = []
    for t in cibles:
        trouve, score = retrouver(index, t["question"], exclure=t["id"])
        ok = trouve is not None and trouve["reponse"] == t["reponse"]
        fait = (trouve is not None
                and (trouve.get("meta") or {}).get("entite")
                == (t.get("meta") or {}).get("entite")
                and (trouve.get("meta") or {}).get("attribut")
                == (t.get("meta") or {}).get("attribut"))
        reussis += int(ok)
        meme_fait += int(fait)
        if not fait:
            echecs.append({"id": t["id"], "question": t["question"],
                           "attendu": t["reponse"],
                           "trouve": trouve["reponse"] if trouve else None,
                           "triplet": trouve["id"] if trouve else None,
                           "score": score})
    n = len(cibles)
    return {"n": n, "meme_fait": meme_fait,
            "taux_meme_fait": round(meme_fait / max(1, n), 4),
            "meme_reponse": reussis,
            "taux_meme_reponse": round(reussis / max(1, n), 4),
            "objectif": 0.95, "objectif_atteint": meme_fait / max(1, n) >= 0.95,
            "echecs": echecs[:20]}


def construire_index() -> dict:
    blob = charger(ORACLE)
    triplets = blob["triplets"]
    index = Index(triplets)
    cibles = [t for t in triplets if t["type"] == "reformulation"]
    reussis, meme_fait, echecs = 0, 0, []
    for t in cibles:
        trouve, score = retrouver(index, t["question"], exclure=t["id"])
        # la retrouvaille est juste si le triplet retrouve porte la MEME reponse
        ok = trouve is not None and trouve["reponse"] == t["reponse"]
        fait = (trouve is not None and (trouve.get("meta") or {}).get("entite")
                == (t.get("meta") or {}).get("entite")
                and (trouve.get("meta") or {}).get("attribut")
                == (t.get("meta") or {}).get("attribut"))
        meme_fait += int(fait)
        if ok:
            reussis += 1
        else:
            echecs.append({"id": t["id"], "question": t["question"],
                           "attendu": t["reponse"],
                           "trouve": trouve["reponse"] if trouve else None,
                           "triplet": trouve["id"] if trouve else None,
                           "score": score})
    taux = round(reussis / max(1, len(cibles)), 4)
    s26 = _mesure_retrouvaille(reformulations_s26())
    out = {
        "schema": "numenia.s27.index/1",
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("table inversee mot-cle -> triplets, sans reseau ni modele ; les "
                   "mots d'attribut sont ramenes a leur classe"),
        "mots_cles": len(index.table),
        "triplets_indexes": len(triplets),
        "retrouvaille_s26_149": s26,
        "retrouvaille": {
            "methode": "leave-one-out : le triplet cherche est retire de l'index",
            "cibles": len(cibles), "reussis": reussis, "taux": taux,
            "meme_fait": meme_fait,
            "taux_meme_fait": round(meme_fait / max(1, len(cibles)), 4),
            "objectif_meme_fait_atteint": meme_fait / max(1, len(cibles)) >= 0.95,
            "objectif": 0.95, "objectif_atteint": taux >= 0.95,
            "objectif_meme_fait": 0.95,
            "echecs": echecs[:20],
        },
        "index": index.export(),
    }
    write_json(INDEX, out)
    print("[O2] index : %d mots-cles, %d triplets" % (len(index.table), len(triplets)))
    print("[O2] corpus etendu : meme fait %d/%d = %.1f %%, meme reponse %.1f %%"
          % (meme_fait, len(cibles), 100 * meme_fait / max(1, len(cibles)), 100 * taux))
    print("[O2] les 149 reformulations S26 : meme fait %d/149 = %.1f %% "
          "(objectif >= 95 %%) : %s ; meme reponse %.1f %%"
          % (s26["meme_fait"], 100 * s26["taux_meme_fait"],
             "ATTEINT" if s26["objectif_atteint"] else "NON ATTEINT",
             100 * s26["taux_meme_reponse"]))
    return out


# ---------------------------------------------------------------------------
# O3 -- le pas zero et le sceau
# ---------------------------------------------------------------------------
def canon(triplets: list[dict]) -> str:
    return json.dumps([[t["id"], t["question"], t["fiche"], t["reponse"]]
                       for t in sorted(triplets, key=lambda x: x["id"])],
                      ensure_ascii=False, separators=(",", ":"))


def pas_zero() -> dict:
    from s27_double import DoubleV2
    blob = charger(ORACLE)
    triplets = blob["triplets"]
    double = DoubleV2(triplets, None, routes=("copie",))
    ecarts, identiques, routes = [], 0, Counter()
    for t in triplets:
        r = double.repondre(t["question"], t["fiche"], routes=("copie",))
        routes[r["route"]] += 1
        if r["reponse"] == t["reponse"]:
            identiques += 1
        else:
            ecarts.append({"id": t["id"], "attendu": t["reponse"],
                           "obtenu": r["reponse"], "route": r["route"]})
    n = len(triplets)
    juge = {"schema": "numenia.s27.juge/2",
            "definition": ("identite stricte mot-a-mot avec le texte du professeur ; "
                           "binaire par triplet ; routes copie seulement"),
            "n": n, "identiques": identiques, "taux": round(identiques / max(1, n), 6),
            "ecarts": ecarts[:20], "routes": dict(routes),
            "verdict": "livre" if identiques == n else "refus de livraison"}
    write_json(S27 / "juge_pas_zero.json", juge)
    if identiques != n:
        raise SystemExit("O3 : %d ecarts -- le pas zero n'est pas livre" % len(ecarts))
    if routes.get("copie-exacte") != n:
        raise SystemExit("O3 : %d reponses seulement viennent de la copie (%s)"
                         % (routes.get("copie-exacte", 0), dict(routes)))
    empreinte = sha256_texte(canon(triplets))
    blob["empreinte"] = empreinte
    blob["juge"] = {"n": n, "identiques": identiques, "taux": juge["taux"],
                    "verdict": juge["verdict"], "routes": juge["routes"]}
    blob["gelee"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_json(ORACLE, blob)
    write_json(GEL, {
        "schema": "numenia.s27.gel-oracle/2",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "fichier": "data/lab/s27/oracle_v2.json",
        "sha256_fichier": sha256_fichier(ORACLE),
        "sha256_triplets": empreinte,
        "octets": ORACLE.stat().st_size,
        "triplets": n, "compte": blob["compte"],
        "professeur": blob["professeur"],
        "regle": ("le cerveau copie ce texte-la ; le service qui l'a produit n'est "
                  "pas la reference, le fichier scelle l'est"),
        "rappel": "`python scripts/lab/s27_oracle.py rappeler`",
    })
    (S27 / "empreinte-oracle-v2.txt").write_text(empreinte + "\n", encoding="utf-8")
    print("[O3] pas zero : %d/%d mot-a-mot, routes %s" % (identiques, n, dict(routes)))
    print("[O3] oracle v2 gele : sha256 %s" % empreinte)
    return juge


def rappeler() -> dict:
    from s27_double import DoubleV2
    if not GEL.exists():
        raise SystemExit("sceau absent : 'pas_zero' d'abord")
    gel = charger(GEL)
    blob = charger(ORACLE)
    empreinte = sha256_texte(canon(blob["triplets"]))
    if empreinte != gel["sha256_triplets"]:
        raise SystemExit("le contenu des triplets a change : %s != %s"
                         % (empreinte[:16], gel["sha256_triplets"][:16]))
    double = DoubleV2(blob["triplets"], None, routes=("copie",))
    identiques = sum(1 for t in blob["triplets"]
                     if double.repondre(t["question"], t["fiche"],
                                        routes=("copie",))["reponse"] == t["reponse"])
    if identiques != len(blob["triplets"]):
        raise SystemExit("le rappel ne redonne pas l'identite : %d/%d"
                         % (identiques, len(blob["triplets"])))
    print("[rappel] %d triplets, empreinte %s, identite %d/%d bit-exact"
          % (len(blob["triplets"]), empreinte[:16], identiques, len(blob["triplets"])))
    return {"empreinte": empreinte, "identiques": identiques}


def etat() -> None:
    if ORACLE.exists():
        b = charger(ORACLE)
        print("[oracle] %d triplets %s | empreinte %s"
              % (b["compte"]["total"], b["compte"]["par_type"],
                 (b.get("empreinte") or "non gelee")[:16]))
    else:
        print("[oracle] absent")


def main() -> None:
    ap = argparse.ArgumentParser(description="S27 : le traducteur a triplets")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("publier")
    c = sub.add_parser("construire")
    c.add_argument("--phases", default="maths,textes,reformulations,code")
    sub.add_parser("index")
    sub.add_parser("pas_zero")
    sub.add_parser("rappeler")
    sub.add_parser("etat")
    a = ap.parse_args()
    if a.cmd == "publier":
        publier()
    elif a.cmd == "construire":
        construire(tuple(x.strip() for x in a.phases.split(",") if x.strip()))
    elif a.cmd == "index":
        construire_index()
    elif a.cmd == "pas_zero":
        pas_zero()
    elif a.cmd == "rappeler":
        rappeler()
    else:
        etat()


if __name__ == "__main__":
    main()
