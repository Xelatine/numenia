#!/usr/bin/env python3
"""S30 H3 -- LES CHAINES : chain-triplet -> champ -> triplet.

Le monde fabrique un pays, ses champs et leurs valeurs ; chaque valeur ne
designe qu'UN pays, sinon la chaine serait ambigue et la regle refuserait (une
reponse tiree au hasard n'est pas une deduction). Deux jeux disjoints :

    100 chaines  le PROF les resout, 10 par appel, chaque lot portant son petit
                 monde de trois pays ; sa reponse est comparee a la verite ;
    50 chaines   JAMAIS VUES (autres pays, autres compositions) : la regle seule
                 repond. Seuil pose avant : >= 90 % ou la regle est rejetee.

    python scripts/lab/s30_chaine.py --juger      # local, aucun appel
    python scripts/lab/s30_chaine.py --prof       # 10 appels, phase s30_chaine
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s25_barriere import Prof                                       # noqa: E402
from s30_regles import Chaine, sans_accent                           # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
S30.mkdir(parents=True, exist_ok=True)
SORTIE = S30 / "chaine.json"

SYLL = ("bar", "cel", "dor", "fen", "gal", "hul", "ir", "jor", "kel", "lum",
        "mar", "nor", "orv", "pel", "quar", "ros", "sil", "tor", "ulm", "ver",
        "wyn", "xan", "yor", "zel")
ATTRIBUTS = ("capitale", "fleuve", "langue", "monnaie", "population")
# Le lot du maitre doit tenir dans num_ctx=1024 : trois champs suffisent a la
# chaine (le saut et la lecture) et deux pays suffisent au leurre.
CHAMPS = ("capitale", "fleuve", "langue")
PHASE = "s30_chaine_ter"
LIBELLE = {"capitale": "la capitale", "fleuve": "le fleuve", "langue": "la langue",
           "monnaie": "la monnaie", "population": "la population"}
def _noms(n: int, seed: int, prefixe: str = "") -> list[str]:
    """n noms inventes distincts (trois syllabes), jamais deux fois le meme."""
    r = random.Random(seed)
    out, vus = [], set()
    while len(out) < n:
        nom = prefixe + r.choice(SYLL) + r.choice(SYLL) + r.choice(SYLL)
        if nom not in vus:
            vus.add(nom)
            out.append(nom)
    return out


def monde(n: int, seed: int) -> list[dict]:
    """n pays, cinq champs, une valeur DISTINCTE par pays : aucune chaine ambigue.

    Le monde des chaines est fabrique, pas recopie : l'archive S28 a vingt
    capitales pour 267 pays, donc « dont la capitale est X » y designe quinze
    pays. Une chaine sur une valeur partagee n'est pas une deduction, c'est un
    tirage ; ce monde-la n'en contient aucune.
    """
    capitales = _noms(n, seed + 1, "")
    fleuves = _noms(n, seed + 2, "F")
    langues = _noms(n, seed + 3, "L").copy()
    monnaies = _noms(n, seed + 4, "M")
    pays = []
    for i in range(n):
        pays.append({
            "entite": (capitales[i][:3] + fleuves[i][:3] + langues[i][:3]).capitalize(),
            "capitale": capitales[i],
            "fleuve": "le " + fleuves[i],
            "langue": "le " + langues[i].lower() + "ien",
            "monnaie": "le " + monnaies[i].lower(),
            "population": "%d habitants" % (1000 + 7 * i),
        })
    return pays


def faits(pays: list[dict]) -> list[dict]:
    return [{"entite": p["entite"], "attribut": a, "valeur": p[a]}
            for p in pays for a in ATTRIBUTS if a in p]


def chaines(pays: list[dict], n: int, seed: int) -> list[dict]:
    """attr2 du pays dont attr1 = valeur ; question jamais deux fois la meme."""
    r = random.Random(seed)
    out, vus = [], set()
    combos = [(p, a1, a2) for p in pays for a1 in CHAMPS for a2 in CHAMPS
              if a1 != a2 and a1 in p and a2 in p]
    r.shuffle(combos)
    for p, a1, a2 in combos:
        q = "Quelle est %s du pays dont %s est %s ?" % (LIBELLE[a2], LIBELLE[a1], p[a1])
        if q in vus:
            continue
        vus.add(q)
        out.append({"question": q, "attendu": p[a2], "entite": p["entite"],
                    "champ": a2, "saut": a1, "valeur_saut": p[a1],
                    "pays": [x["entite"] for x in pays]})
        if len(out) >= n:
            break
    return out


def table_lot(items: list[dict], pays: list[dict]) -> tuple[str, dict[str, dict]]:
    """UN monde partage, puis les questions : la table n'est ecrite qu'une fois.

    Deux echecs publies avant celui-ci : 3 pays x 5 champs par question (4 appels,
    0 ligne lue), puis 2 pays x 3 champs par question (30 lignes repete, 3/10 --
    le maitre lisait la mauvaise ligne). Un monde de 15 pays tient entier dans
    num_ctx=1024 ; chaque question y fait son saut.
    """
    r = random.Random(3003 + len(items))
    par_nom = {p["entite"]: p for p in pays}
    vus: set[str] = set()
    cibles = [x for x in (par_nom[it["entite"]] for it in items)
              if not (x["entite"] in vus or vus.add(x["entite"]))]
    noms = set(vus)
    leurres = [p for p in pays if p["entite"] not in noms]
    r.shuffle(leurres)
    monde_pays = cibles + leurres[:max(0, 15 - len(cibles))]
    lignes = ["Monde :"]
    for p in monde_pays:
        faits_ = " ; ".join("%s : %s" % (a, p[a]) for a in CHAMPS if a in p)
        lignes.append("- %s -> %s." % (p["entite"], faits_))
    lignes.append("")
    monde_ = {}
    for i, it in enumerate(items, 1):
        monde_[str(i)] = {"cible": it["entite"]}
        lignes.append("Question %d : %s" % (i, it["question"]))
    return "\n".join(lignes), monde_


CONSIGNE = (
    "Tu resous des enchainements sur un petit monde. Pour chaque question, tu "
    "trouves d'abord le pays dont le champ indique vaut la valeur indiquee, puis "
    "tu lis l'autre champ de CE pays. Tu recopies la valeur du tableau, tu "
    "n'inventes rien, tu ne reponds jamais par le nom du pays.\n\n"
    "EXEMPLE\nMonde :\n- Alpha -> capitale : Rila ; fleuve : le Dur ; langue : le Rilien.\n"
    "- Beta -> capitale : Vano ; fleuve : le Sern ; langue : le Vanien.\n"
    "Question : Quelle est la langue du pays dont la capitale est Rila ?\n"
    "Le pays dont la capitale est Rila est Alpha ; sa langue est le Rilien.\n"
    "Reponse : 1. le Rilien\n\n"
    "Reponds uniquement par des lignes numerotees, la valeur seule, sans phrase :\n"
    "1. <valeur>\n2. <valeur>\n..."
)


def parser(texte: str, n: int) -> dict[int, str]:
    out: dict[int, str] = {}
    for ligne in (texte or "").splitlines():
        m = re.match(r"\s*(\d+)\s*[.)\-:]\s*(.+)", ligne)
        if m and 1 <= int(m.group(1)) <= n:
            out[int(m.group(1))] = m.group(2).strip().strip("*`\"'")
    return out


def prof(pays: list[dict], items: list[dict], lots: int | None = None) -> dict:
    p = Prof("C1", phase=PHASE)
    out, journal = [], []
    tranches = list(range(0, len(items), 10))
    if lots:
        tranches = tranches[:lots]
    for d in tranches:
        lot = items[d:d + 10]
        corps, monde_ = table_lot(lot, pays)
        # la consigne est le SYSTEME, pas le message : la repeter dans le user
        # doublait le prompt et depassait encore num_ctx=1024 (defaut publie).
        user = corps
        t0 = time.perf_counter()
        r = p.generer(CONSIGNE, user, 200)
        rep = parser(r["texte"], len(lot))
        for i, it in enumerate(lot, 1):
            dit = rep.get(i)
            # la valeur PRESENTE dans la ligne : le maitre a le droit d'ecrire
            # « la langue est le X » ; on ne lui demande pas la forme exacte.
            juste = bool(dit) and sans_accent(it["attendu"].lower()) in sans_accent(dit.lower())
            out.append({"question": it["question"], "attendu": it["attendu"], "prof": dit,
                        "juste": juste, "monde": monde_[str(i)]})
        journal.append({"lot": d // 10 + 1, "appels": 1,
                        "secondes": round(time.perf_counter() - t0, 1),
                        "reponses_parsed": len(rep), "texte": r["texte"][:600]})
        print("[chaine] lot %d/10 : %d/%d justes"
              % (d // 10 + 1, sum(1 for x in out[-len(lot):] if x["juste"]), len(lot)),
              flush=True)
    return {"items": out, "journal": journal,
            "justes": sum(1 for x in out if x["juste"]), "n": len(out),
            "texte_brut": None}


def juger(pays_test: list[dict], items: list[dict]) -> dict:
    ch = Chaine(faits(pays_test))
    t0 = time.perf_counter()
    justes, detail = 0, []
    for it in items:
        r = ch.resoudre(it["question"])
        ok = bool(r) and sans_accent(r[1].lower()) == sans_accent(it["attendu"].lower())
        justes += ok
        detail.append({"question": it["question"], "attendu": it["attendu"],
                       "regle": r[1] if r else None, "route": r[0] if r else None,
                       "juste": ok})
    return {"n": len(items), "justes": justes, "taux": round(justes / max(1, len(items)), 4),
            "seuil": 0.90, "atteint": justes / max(1, len(items)) >= 0.90,
            "ms": round((time.perf_counter() - t0) * 1000, 1), "detail": detail}


def main() -> None:
    pays = monde(300, 3003)
    pays_prof, pays_test = pays[:150], pays[150:]
    items_prof = chaines(pays_prof, 100, 3101)
    items_test = chaines(pays_test, 50, 3202)
    # etancheite : aucune question de test dans les 100, aucun pays commun
    q_prof = {x["question"] for x in items_prof}
    communs = {p["entite"] for p in pays_prof} & {p["entite"] for p in pays_test}
    etanche = {"questions_communes": len(q_prof & {x["question"] for x in items_test}),
               "pays_communs": len(communs),
               "regle": "les 50 de test portent sur 150 autres pays et 50 autres compositions"}
    res_prof = json.loads(SORTIE.read_text(encoding="utf-8")).get("prof") if SORTIE.exists() else None
    if "--prof" in sys.argv:
        lots = None
        if "--lots" in sys.argv:
            lots = int(sys.argv[sys.argv.index("--lots") + 1])
        res_prof = prof(pays, items_prof, lots)
    j = juger(pays_test, items_test)
    out = {"schema": "numenia.s30.chaine/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H3 : chain-triplet -> champ -> triplet ; le PROF resout 100 "
                      "enchainements, la regle seule resout 50 jamais vus"),
           "monde": {"pays": len(pays), "champs": list(ATTRIBUTS),
                     "regle_du_monde": "chaque valeur ne designe qu'un pays (chaine non ambigue)"},
           "prof": res_prof,
           "juge": j,
           "etancheite": etanche,
           "methode": ("1. lire le champ demande et le champ du saut dans la question ; "
                       "2. inverser la table (champ du saut, valeur) -> pays, exiger UN seul "
                       "pays ; 3. lire le champ demande de ce pays dans la table des "
                       "triplets. Deux sauts, aucun modele."),
           "verdict": ("regle validee %d/%d" % (j["justes"], j["n"])) if j["atteint"]
                      else ("regle rejetee : %d/%d (loi 21)" % (j["justes"], j["n"]))}
    write_json(SORTIE, out)
    print("[chaine] juge %d/%d = %.1f %% (%s)"
          % (j["justes"], j["n"], 100 * j["taux"], out["verdict"]), flush=True)
    if res_prof:
        print("[chaine] prof %d/%d" % (res_prof["justes"], res_prof["n"]), flush=True)


if __name__ == "__main__":
    main()
