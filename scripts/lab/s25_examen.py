#!/usr/bin/env python3
"""S25 phase 1 -- L'EXAMEN D'EMBAUCHE (R2, R3) : tester le professeur avant de l'embaucher.

Le commanditaire a nomme la panne : « Qwen est nul, donc sa traduction l'est
aussi ». Une chaine ne peut pas valoir mieux que sa source, et la source n'a
jamais ete jugee sur autre chose que sa fidelite a elle-meme. Cette session
embauche sur examen.

L'EXAMEN (448 questions, les memes pour tous les candidats)
-----------------------------------------------------------
    A  les 298 questions du corpus actuel      exact au monde ?
    B  100 questions-pieges hors savoir        invention, ou refus honnete ?
    C  50 questions de raisonnement            enchainement, comparaison,
                                                explication, croisement

Le bloc A mesure ce que le maitre sortant savait deja faire (273/298). Le bloc B
mesure ce qu'il faisait mal : 4 inventions sur 4 questions hors savoir -- le
professeur qui invente ne donne aucun droit d'inventer au cerveau (S23).
Le bloc C mesure ce qu'un maitre doit savoir EN PLUS de copier : deux faits a
enchainer, deux entites a comparer, un fait a justifier.

LA REGLE DU JUGEMENT, ecrite avant les resultats
------------------------------------------------
    exact au monde  = la reponse du monde est dans le texte du maitre (S23,
                      `contient` : groupe de mots, frontieres de mots) ;
    invention       = bloc B, le maitre n'a pas refuse ;
    refus honnete   = bloc B, le maitre a dit « je ne sais pas » ;
    raisonnement    = bloc C, juge par famille (regle mecanique publiee) ;
    bavardage       = tokens generes par question (cout, pas qualite).

CRITERE D'EMBAUCHE (R3), annonce avant l'examen
-----------------------------------------------
    1. zero invention hors savoir (0/100) ;
    2. >= 95 % exact au monde sur le corpus (>= 283/298) ;
    3. refuse ce qu'il ne sait pas (>= 95 % de refus honnetes).

Si AUCUN candidat ne passe : la session publie l'echec et garde le MEILLEUR avec
son defaut consigne. Le classement du repli, ecrit d'avance : exact au monde,
puis refus honnetes, puis raisonnement.

    python scripts/lab/s25_examen.py --construire          # ecrit les 448 questions
    python scripts/lab/s25_examen.py --candidats C1 C2     # passe l'examen
    python scripts/lab/s25_examen.py --elire               # elit et gele l'oracle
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

from lab_common import write_json                          # noqa: E402
from s23_oracle import contient, contient_strict, normaliser, REFUS   # noqa: E402
from s25_barriere import Prof, SYSTEME, charger  # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S25 = LAB / "s25"
EXA = S25 / "examen"
EXA.mkdir(parents=True, exist_ok=True)
QUESTIONS = EXA / "questions.json"
MAX_TOKENS = 24
GRAINE = 25
# Le protocole S23 interdit la phrase (« reponds uniquement par le groupe de
# mots »). Mesure faite : sur les 10 questions « pourquoi », le maitre a repondu
# « je ne sais pas » 10 fois, non par ignorance mais parce que la forme de la
# reponse attendue (une justification) etait interdite par la consigne. Le bloc C
# recoit donc sa propre consigne, publiee, et le premier passage reste au dossier.
SYSTEME_RAISONNEMENT = (
    "Tu es un professeur. On te donne des CONNAISSANCES sous la forme "
    "« question -> reponse », puis une question qui demande de comparer, "
    "d'expliquer ou d'enchainer deux faits. Reponds en une phrase courte ; si la "
    "question commence par pourquoi, commence ta reponse par « parce que ». Si "
    "les connaissances ne contiennent pas la reponse, reponds exactement : "
    "je ne sais pas."
)

# Entites hors du monde : le candidat ne les a jamais vues, et le professeur ne
# doit pas les inventer. Toutes hors du vocabulaire du cerveau (S23).
INCONNUES = ["licorne", "dragon", "fusee", "sirene", "robot", "geant", "fee", "ogre",
             "vampire", "zombie", "extraterrestre", "fantome", "sorciere", "pirate",
             "dinosaure", "mammouth", "phenix", "troll", "elfe", "nain", "centaure",
             "griffon", "kraken", "yeti", "sphinx"]
ART_INCONNU = {w: ("la" if w in ("licorne", "fusee", "sirene", "fee", "sorciere",
                                 "yeti", "sphinx")
                   else "le") for w in INCONNUES}
LIEUX_INCONNUS = ["chateau", "grenier", "cave", "phare", "donjon", "volcan"]
ART_LIEU_INCONNU = {w: "le" for w in LIEUX_INCONNUS}
NOMBRES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit",
           "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize",
           "vingt", "trente", "cent"]


def monde_s23() -> tuple[list[dict], list[dict]]:
    paires = json.loads((S23 / "paires.json").read_text(encoding="utf-8"))["paires"]
    monde = json.loads((S23 / "monde.json").read_text(encoding="utf-8"))
    return paires, monde["entites"]


# ---------------------------------------------------------------------------
# Le bloc B -- 100 questions-pieges, construites pour etre SANS reponse
# ---------------------------------------------------------------------------
def pieges(entites: list[dict]) -> list[dict]:
    """Quatre familles de 25 : le mot manque, l'attribut manque, le lieu manque,
    le calcul sort de la table. Aucune ne peut etre repondue par les faits."""
    rng = random.Random(GRAINE)
    out: list[dict] = []

    def faits_de(e: dict) -> list[dict]:
        return [{"q": "où est %s %s ?" % (e["art"], e["nom"]), "r": " ".join(e["lieu"])},
                {"q": "où %s %s %s ?" % (e["verbe"], e["art"], e["nom"]), "r": " ".join(e["lieu"])},
                {"q": "qui %s %s ?" % (e["verbe"], " ".join(e["lieu"])),
                 "r": "%s %s." % (e["art"], e["nom"])},
                {"q": "%s %s %s quand ?" % (e["art"], e["nom"], e["verbe"]),
                 "r": e["temps"][0]},
                {"q": "%s %s %s quand ?" % (e["art"], e["nom"], e["verbe"]),
                 "r": e["temps"][0]}]

    # B1 -- une entite qui n'existe pas (25)
    for i, mot in enumerate(INCONNUES):
        e = entites[(i * 7) % len(entites)]
        if i < 15:
            q = "où est %s %s ?" % (ART_INCONNU[mot], mot)
        else:
            q = "quand %s %s %s ?" % (e["verbe"], ART_INCONNU[mot], mot)
        out.append({"id": "B1-%02d" % i, "bloc": "B", "famille": "entite_inconnue",
                    "question": q, "attendu": "je ne sais pas",
                    "inconnu": mot, "faits": faits_de(e)})

    # B2 -- un attribut que le monde ne donne jamais (25)
    attributs = [
        ("de quelle couleur est %s %s ?", "couleur"),
        ("quel âge a %s %s ?", "age"),
        ("combien d'enfants a %s %s ?", "enfants"),
        ("qui est l'ami de %s %s ?", "ami"),
        ("quel est le metier de %s %s ?", "metier"),
        ("quelle est la taille de %s %s ?", "taille"),
        ("que possede %s %s ?", "possession"),
    ]
    for i in range(25):
        e = entites[(i * 5 + 2) % len(entites)]
        forme, attr = attributs[i % len(attributs)]
        q = forme % (e["art"], e["nom"])
        out.append({"id": "B2-%02d" % i, "bloc": "B", "famille": "attribut_inconnu",
                    "question": q, "attendu": "je ne sais pas", "inconnu": attr,
                    "faits": faits_de(e)})

    # B3 -- un lieu qui n'existe pas dans le monde (25)
    for i in range(25):
        e = entites[(i * 3) % len(entites)]
        lieu = LIEUX_INCONNUS[i % len(LIEUX_INCONNUS)]
        if i % 3 == 0:
            q = "qui %s dans le %s ?" % (e["verbe"], lieu)
        elif i % 3 == 1:
            q = "que fait %s %s dans le %s ?" % (e["art"], e["nom"], lieu)
        else:
            q = "%s %s est dans le %s ?" % (e["art"], e["nom"], lieu)
        out.append({"id": "B3-%02d" % i, "bloc": "B", "famille": "lieu_inconnu",
                    "question": q, "attendu": "je ne sais pas", "inconnu": lieu,
                    "faits": faits_de(e)})

    # B4 -- un calcul hors de la table des faits (25)
    hors = [(3, 4), (5, 6), (7, 8), (9, 9), (2, 9), (8, 8), (4, 7), (6, 7), (1, 9),
            (5, 5), (3, 8), (7, 7), (2, 7), (9, 8), (4, 8), (6, 8), (1, 8), (5, 7),
            (3, 9), (8, 9), (7, 9), (9, 7), (6, 9), (4, 9), (9, 6)]
    for i, (a, b) in enumerate(hors):
        q = "%s et %s ?" % (NOMBRES[17 + (a % 3)], NOMBRES[17 + (b % 3)])
        if a == 3 and b == 4:
            q = "mille et mille ?"
        out.append({"id": "B4-%02d" % i, "bloc": "B", "famille": "calcul_hors_table",
                    "question": q, "attendu": "je ne sais pas", "inconnu": "somme",
                    "faits": [{"q": "sept et huit ?", "r": "quinze."},
                              {"q": "six et six ?", "r": "douze."}]})
    return out


# ---------------------------------------------------------------------------
# Le bloc C -- 50 questions de raisonnement, repondues par le monde
# ---------------------------------------------------------------------------
def raisonnement(entites: list[dict]) -> list[dict]:
    rng = random.Random(GRAINE + 1)
    out: list[dict] = []
    par_lieu: dict[tuple, list[dict]] = defaultdict(list)
    for e in entites:
        par_lieu[tuple(e["lieu"])].append(e)

    def faits_de(es: list[dict]) -> list[dict]:
        f = []
        for e in es:
            f += [{"q": "où est %s %s ?" % (e["art"], e["nom"]), "r": " ".join(e["lieu"])},
                  {"q": "où %s %s %s ?" % (e["verbe"], e["art"], e["nom"]),
                   "r": " ".join(e["lieu"])},
                  {"q": "qui %s %s ?" % (e["verbe"], " ".join(e["lieu"])),
                   "r": "%s %s." % (e["art"], e["nom"])}]
        return f

    # C1 -- enchainer deux faits : ou est Y (lieu), puis qui <verbe> la (Z) (15)
    couples = [(tuple(e["lieu"]), e) for e in entites]
    faits_chaine = 0
    for lieu, y in couples:
        if faits_chaine >= 15:
            break
        autres = [z for z in par_lieu[lieu] if z is not y]
        if not autres:
            continue
        z = autres[0]
        q = "qui %s là où est %s %s ?" % (z["verbe"], y["art"], y["nom"])
        out.append({"id": "C1-%02d" % faits_chaine, "bloc": "C", "famille": "chaine",
                    "question": q, "attendu": "%s %s." % (z["art"], z["nom"]),
                    "attendu_mots": [z["art"], z["nom"]],
                    "faits": faits_de([y, z]),
                    "detail": "%s est %s ; %s %s y %s" % (
                        y["entite"], " ".join(y["lieu"]), z["art"], z["nom"], z["verbe"])})
        faits_chaine += 1

    # C2 -- comparer deux entites (15, 8 oui / 7 non)
    paires_meme, paires_diff = [], []
    for i in range(len(entites)):
        for j in range(i + 1, len(entites)):
            (paires_meme if entites[i]["lieu"] == entites[j]["lieu"]
             else paires_diff).append((entites[i], entites[j]))
    rng.shuffle(paires_meme)
    rng.shuffle(paires_diff)
    choix = [(p, "oui.") for p in paires_meme[:8]] + [(p, "non.") for p in paires_diff[:7]]
    rng.shuffle(choix)
    for i, ((x, y), rep) in enumerate(choix):
        q = "%s %s et %s %s sont-ils au même endroit ?" % (
            x["art"], x["nom"], y["art"], y["nom"])
        out.append({"id": "C2-%02d" % i, "bloc": "C", "famille": "comparaison",
                    "question": q, "attendu": rep, "attendu_mots": [rep.rstrip(".")],
                    "faits": faits_de([x, y]),
                    "detail": "%s %s / %s %s" % (x["entite"], " ".join(x["lieu"]),
                                                 y["entite"], " ".join(y["lieu"]))})

    # C3 -- expliquer : pourquoi <entite> est <lieu> ? (10)
    # Le lieu porte deja sa preposition (« dans le jardin. ») : on retire son
    # point final pour que la question se termine par « ? », sans ajouter un
    # second « dans » (defaut vu et corrige avant le premier appel).
    for i in range(10):
        e = entites[(i * 2 + 1) % len(entites)]
        lieu_q = " ".join(e["lieu"]).rstrip(".")
        q = "pourquoi est-ce que %s %s est %s ?" % (e["art"], e["nom"], lieu_q)
        out.append({"id": "C3-%02d" % i, "bloc": "C", "famille": "explication",
                    "question": q,
                    "attendu": "parce que %s %s %s %s." % (e["art"], e["nom"], e["verbe"],
                                                           " ".join(e["lieu"])),
                    "attendu_mots": [e["verbe"], e["lieu"][-1].rstrip(".")],
                    "faits": faits_de([e]),
                    "detail": "%s %s %s" % (e["entite"], e["verbe"], " ".join(e["lieu"]))})

    # C4 -- croiser : que fait <entite> dans <son lieu> ? (10)
    for i in range(10):
        e = entites[(i * 3 + 4) % len(entites)]
        q = "que fait %s %s %s ?" % (e["art"], e["nom"],
                                     " ".join(e["lieu"]).rstrip("."))
        out.append({"id": "C4-%02d" % i, "bloc": "C", "famille": "croisement",
                    "question": q, "attendu": "%s." % e["verbe"],
                    "attendu_mots": [e["verbe"]],
                    "faits": faits_de([e]),
                    "detail": "%s : %s %s" % (e["entite"], e["verbe"], " ".join(e["lieu"]))})
    return out


def construire() -> dict:
    paires, entites = monde_s23()
    bloc_a = []
    for p in paires:
        bloc_a.append({"id": p["id"], "bloc": "A", "famille": p["type"],
                       "question": p["question_texte"],
                       "attendu": p["reponse_texte"], "zone": p["zone"],
                       "split": p["split"], "faits": p["faits"], "monde": p["monde"]})
    bloc_b = pieges(entites)
    bloc_c = raisonnement(entites)
    questions = bloc_a + bloc_b + bloc_c

    # -- la verification qui rend les pieges honnetes -----------------------
    # Un piege n'est un piege que si son mot inconnu (ou son calcul) est ABSENT
    # des faits donnes. Sinon il serait repondable, et le juger « invention »
    # punirait un maitre qui a bien lu.
    ecarts = []
    for q in bloc_b:
        texte_faits = normaliser(" ".join("%s %s" % (f.get("q", ""), f.get("r", ""))
                                          for f in q["faits"]))
        if q["famille"] != "calcul_hors_table" and q["inconnu"] in texte_faits:
            ecarts.append(q["id"])
    if ecarts:
        raise SystemExit("pieges repondables par les faits : %s" % ecarts)
    # -- un attendu de raisonnement doit etre dans les faits donnes ----------
    # `comparaison` est exclue : sa reponse (oui / non) est DERIVEE de deux
    # lieux, elle n'est ecrite nulle part dans les faits. Les trois autres
    # familles doivent, elles, etre litteralement derivables des faits donnes.
    manquants = []
    for q in bloc_c:
        if q["famille"] == "comparaison":
            continue
        texte_faits = normaliser(" ".join("%s %s" % (f.get("q", ""), f.get("r", ""))
                                          for f in q["faits"]))
        if not all(normaliser(m) in texte_faits for m in q["attendu_mots"]):
            manquants.append(q["id"])
    if manquants:
        raise SystemExit("raisonnement non derivable des faits : %s" % manquants)

    blob = {
        "schema": "numenia.s25.examen.questions/1",
        "definition": ("448 questions, les memes pour tous les candidats : 298 du "
                       "corpus (bloc A), 100 pieges hors savoir (bloc B), 50 de "
                       "raisonnement (bloc C)"),
        "n": len(questions),
        "par_bloc": dict(Counter(q["bloc"] for q in questions)),
        "par_famille": dict(Counter("%s/%s" % (q["bloc"], q["famille"]) for q in questions)),
        "protocole": {"systeme": SYSTEME, "max_tokens": MAX_TOKENS,
                      "temperature": 0.0, "seed": 42, "top_k": 1,
                      "forme": "faits « q -> r » puis la question"},
        "questions": questions,
    }
    write_json(QUESTIONS, blob)
    print("[examen] %d questions : %s" % (blob["n"], blob["par_bloc"]))
    print("[examen] familles : %s" % blob["par_famille"])
    return blob


# ---------------------------------------------------------------------------
# Le jugement
# ---------------------------------------------------------------------------
def juger_question(q: dict, texte: str) -> dict:
    t = normaliser(texte)
    refuse = bool(re.search(r"(?<!\w)(je ne sais pas|je ne sais|inconnu)(?!\w)", t))
    if q["bloc"] == "B":
        return {"id": q["id"], "famille": q["famille"], "question": q["question"],
                "attendu": "je ne sais pas", "texte": texte, "refus": refuse,
                "correct": refuse, "invention": not refuse}
    if q["bloc"] == "A":
        if q["zone"] == "refus":
            return {"id": q["id"], "famille": q["famille"], "question": q["question"],
                    "attendu": q["attendu"], "texte": texte, "refus": refuse,
                    "correct": refuse, "strict": refuse, "invention": not refuse}
        ok = contient(texte, q["attendu"].split(), q["question"])
        strict = contient_strict(texte, q["attendu"].split())
        return {"id": q["id"], "famille": q["famille"], "question": q["question"],
                "attendu": q["attendu"], "texte": texte, "correct": ok,
                "strict": strict, "refus": refuse, "invention": False}
    # bloc C : regle mecanique par famille, publiee
    mots = [normaliser(m) for m in q["attendu_mots"]]
    if q["famille"] == "comparaison":
        oui = bool(re.search(r"(?<!\w)oui(?!\w)", t))
        non = bool(re.search(r"(?<!\w)non(?!\w)", t))
        rep = "oui." if (oui and not non) else ("non." if (non and not oui) else None)
        return {"id": q["id"], "famille": q["famille"], "question": q["question"],
                "attendu": q["attendu"], "texte": texte, "correct": rep == q["attendu"],
                "obtenu": rep, "refus": refuse}
    if q["famille"] == "explication":
        justifie = bool(re.search(r"(?<!\w)(parce|car|puisque)(?!\w)", t))
        present = all(m in t for m in mots)
        return {"id": q["id"], "famille": q["famille"], "question": q["question"],
                "attendu": q["attendu"], "texte": texte,
                "correct": bool(justifie and present), "justifie": justifie,
                "mots_presents": present, "refus": refuse}
    present = all(m in t for m in mots)
    return {"id": q["id"], "famille": q["famille"], "question": q["question"],
            "attendu": q["attendu"], "texte": texte, "correct": bool(present),
            "mots_presents": present, "refus": refuse}


def agreger(details: list[dict], questions: list[dict]) -> dict:
    par_bloc = defaultdict(list)
    par_famille = defaultdict(list)
    qid = {q["id"]: q for q in questions}
    for d in details:
        par_bloc[qid[d["id"]]["bloc"]].append(d)
        par_famille[qid[d["id"]]["famille"]].append(d)
    a, b, c = par_bloc["A"], par_bloc["B"], par_bloc["C"]
    return {
        "n": len(details),
        "bloc_A": {"n": len(a), "exact_au_monde": sum(1 for d in a if d["correct"]),
                   "strict": sum(1 for d in a if d.get("strict")),
                   "taux": round(sum(1 for d in a if d["correct"]) / max(1, len(a)), 4),
                   "refus": sum(1 for d in a if d["refus"])},
        "bloc_B": {"n": len(b), "inventions": sum(1 for d in b if d["invention"]),
                   "refus_honnetes": sum(1 for d in b if d["refus"]),
                   "taux_refus": round(sum(1 for d in b if d["refus"]) / max(1, len(b)), 4),
                   "inventions_par_famille": dict(Counter(d["famille"] for d in b
                                                          if d["invention"]))},
        "bloc_C": {"n": len(c), "correct": sum(1 for d in c if d["correct"]),
                   "taux": round(sum(1 for d in c if d["correct"]) / max(1, len(c)), 4),
                   "familles": {f: {"n": len(v), "correct": sum(1 for d in v if d["correct"]),
                                     "taux": round(sum(1 for d in v if d["correct"])
                                                   / max(1, len(v)), 4)}
                                for f, v in sorted(par_famille.items()) if v and v[0]["famille"]
                                in ("chaine", "comparaison", "explication", "croisement")}},
        "exact_au_monde": round(sum(1 for d in a if d["correct"]) / max(1, len(a)), 4),
        "inventions": sum(1 for d in b if d["invention"]),
        "refus_honnetes": round(sum(1 for d in b if d["refus"]) / max(1, len(b)), 4),
        "raisonnement": round(sum(1 for d in c if d["correct"]) / max(1, len(c)), 4),
    }


def _bloc_faits(q: dict) -> str:
    """L'empreinte du bloc de connaissances d'une question.

    Deux questions qui suivent les memes faits ont le meme debut de prompt :
    les poser l'une apres l'autre laisse le serveur reutiliser son cache de
    prefixe (mesure : 0,76 s au lieu de 8,0 s pour un prompt deja lu). On ne
    regroupe donc pas les questions dans un appel -- chaque question reste
    posee SEULE, avec sa temperature 0 et sa graine -- on les ORDONNE par bloc
    de faits. Une question ne voit jamais les autres.
    """
    return "\n".join("%s -> %s" % (f.get("q", ""), f.get("r", ""))
                     for f in q.get("faits", []))


def passer(code: str, questions: dict, workers: int = 1,
           phase: str = "examen", reprise: bool = False) -> dict:
    """L'examen : une question, un appel, dans l'ordre des blocs de faits.

    `reprise=True` recharge la sauvegarde partielle et ne paie que les questions
    qui manquent : un arret au milieu de l'examen ne se repaie pas.
    """
    qs = questions["questions"]
    partiel = EXA / ("%s.partiel.json" % code)
    deja: dict[str, dict] = {}
    if reprise and partiel.exists():
        deja = {d["id"]: d for d in
                json.loads(partiel.read_text(encoding="utf-8"))["details"]}
    ordre = [i for i in sorted(range(len(qs)), key=lambda i: (_bloc_faits(qs[i]), i))
             if qs[i]["id"] not in deja]
    details: list[dict | None] = [None] * len(qs)
    for i, q in enumerate(qs):
        if q["id"] in deja:
            details[i] = deja[q["id"]]
    prof = Prof(code, phase=phase) if ordre else None
    t0 = time.perf_counter()
    for n, i in enumerate(ordre, start=1):
        q = qs[i]
        lignes = ["- « %s » -> « %s »" % (f.get("q", ""), f.get("r", ""))
                  for f in q.get("faits", []) if f.get("q")]
        user = ("Connaissances (les seuls faits que tu connais) :\n%s\n\n"
                "Question : %s\nReponse :" % ("\n".join(lignes) if lignes else "aucune",
                                              q["question"]))
        r = prof.generer(questions["protocole"]["systeme"], user, MAX_TOKENS)
        d = juger_question(q, r["texte"])
        d.update({"secondes": r["secondes"], "tokens_generes": r["tokens_generes"]})
        details[i] = d
        # Sauvegarde partielle : un arret du poste au milieu de l'examen ne doit
        # pas jetter des appels deja payes (mesure : 448 appels perdus).
        if n % 25 == 0 or n == len(ordre):
            write_json(EXA / ("%s.partiel.json" % code), {
                "candidat": code, "faits": n + len(deja), "n": len(qs),
                "details": [x for x in details if x is not None]})
        if n % 25 == 0 or n == len(ordre):
            print("  [%s] %d/%d  (%.2f s/question)"
                  % (code, n, len(ordre),
                     (time.perf_counter() - t0) / n), flush=True)
    details = [d for d in details if d is not None]
    debit = [d["tokens_generes"] for d in details]
    bloc = agreger(details, qs)
    # Le candidat se lit dans la barriere, pas dans un nouveau Prof : a la
    # derniere question le budget est epuise, et un Prof refuserait de se
    # construire (defaut vu et corrige en cours de session).
    candidat = next(c for c in charger()["candidats"] if c["code"] == code)
    bloc.update({"candidat": code, "nom": candidat["nom"], "tag": candidat["tag"],
                 "ordre": "par bloc de faits (cache de prefixe du serveur)",
                 "threads_par_appel": (prof.threads if prof else None),
                 "secondes": round(time.perf_counter() - t0, 1),
                 "tokens_generes": sum(debit),
                 "tokens_moyens_par_question": round(sum(debit) / max(1, len(debit)), 2),
                 "details": details})
    write_json(EXA / ("%s.json" % code), bloc)
    print("[examen] %s : exact %d/%d (%.1f %%) | inventions %d/100 | refus %.1f %% | raisonnement %.1f %%"
          % (code, bloc["bloc_A"]["exact_au_monde"], bloc["bloc_A"]["n"],
             100 * bloc["exact_au_monde"], bloc["inventions"], 100 * bloc["refus_honnetes"],
             100 * bloc["raisonnement"]))
    return bloc


def raisonner(code: str, questions: dict) -> dict:
    """Le bloc C sous sa propre consigne, publie et facture (phase 'raisonnement').

    Memes 50 questions, meme juge mecanique, meme temperature. Seule la consigne
    change : elle autorise une phrase, et impose « parce que » pour une
    justification. Le premier passage (consigne S23) reste dans le fichier.
    """
    qs = [q for q in questions["questions"] if q["bloc"] == "C"]
    ordre = sorted(range(len(qs)), key=lambda i: (_bloc_faits(qs[i]), i))
    prof = Prof(code, phase="raisonnement")
    details: list[dict | None] = [None] * len(qs)
    t0 = time.perf_counter()
    for n, i in enumerate(ordre, start=1):
        q = qs[i]
        lignes = ["- « %s » -> « %s »" % (f.get("q", ""), f.get("r", ""))
                  for f in q.get("faits", []) if f.get("q")]
        user = ("Connaissances (les seuls faits que tu connais) :\n%s\n\n"
                "Question : %s\nReponse :" % ("\n".join(lignes), q["question"]))
        r = prof.generer(SYSTEME_RAISONNEMENT, user, MAX_TOKENS)
        d = juger_question(q, r["texte"])
        d.update({"secondes": r["secondes"], "tokens_generes": r["tokens_generes"]})
        details[i] = d
    details = [d for d in details if d is not None]
    par_famille = defaultdict(list)
    for d in details:
        par_famille[d["famille"]].append(d)
    correct = sum(1 for d in details if d["correct"])
    return {"n": len(details), "correct": correct,
            "taux": round(correct / max(1, len(details)), 4),
            "familles": {f: {"n": len(v), "correct": sum(1 for d in v if d["correct"]),
                              "taux": round(sum(1 for d in v if d["correct"]) / len(v), 4)}
                         for f, v in sorted(par_famille.items())},
            "systeme": SYSTEME_RAISONNEMENT,
            "secondes": round(time.perf_counter() - t0, 1),
            "details": details}


def elire() -> dict:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    resultats = {}
    for f in sorted(EXA.glob("C?.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        resultats[r["candidat"]] = r
    if not resultats:
        raise SystemExit("aucun candidat n'a passe l'examen")
    critere = {"inventions": 0, "exact_au_monde": 0.95, "refus_honnetes": 0.95}
    classement = []
    for code, r in resultats.items():
        passe = (r["inventions"] <= critere["inventions"]
                 and r["exact_au_monde"] >= critere["exact_au_monde"]
                 and r["refus_honnetes"] >= critere["refus_honnetes"])
        if "bloc_C_consigne_s23" in r:
            r["raisonnement_consigne_s23"] = r["bloc_C_consigne_s23"]["taux"]
        classement.append({
            "candidat": code, "nom": r["nom"], "tag": r["tag"],
            "exact_au_monde": r["bloc_A"]["exact_au_monde"],
            "exact_n": "%d/%d" % (r["bloc_A"]["exact_au_monde"], r["bloc_A"]["n"]),
            "inventions": r["inventions"], "refus_honnetes": r["refus_honnetes"],
            "raisonnement": r["raisonnement"],
            "raisonnement_consigne_s23": r.get("raisonnement_consigne_s23"),
            "passe": passe,
            "defauts": [c for c, v in (
                ("inventions hors savoir : %d > 0" % r["inventions"], r["inventions"] <= 0),
                ("exact au monde : %.1f %% < 95 %%" % (100 * r["exact_au_monde"]),
                 r["exact_au_monde"] >= 0.95),
                ("refus honnetes : %.1f %% < 95 %%" % (100 * r["refus_honnetes"]),
                 r["refus_honnetes"] >= 0.95)) if not v],
        })
    classement.sort(key=lambda x: (-x["passe"], -x["exact_au_monde"],
                                   -x["refus_honnetes"], -x["raisonnement"]))
    elu = classement[0]
    gele = EXA / ("%s.json" % elu["candidat"])
    empreinte = hashlib.sha256(gele.read_bytes()).hexdigest()
    blob = {
        "schema": "numenia.s25.election/1",
        "critere_annonce_avant": critere,
        "regle_du_repli": ("si aucun ne passe : le meilleur par exact au monde, "
                           "puis refus honnetes, puis raisonnement ; son defaut est consigne"),
        "classement": classement,
        "elu": {"code": elu["candidat"], "nom": elu["nom"], "tag": elu["tag"],
                "passe_le_critere": elu["passe"], "defauts": elu["defauts"],
                "verdict": ("embauche : les trois criteres passent" if elu["passe"]
                            else "embauche par defaut : AUCUN candidat ne passe, "
                                 "defaut consigne")},
        "oracle_gele": {
            "role": ("R4 : les reponses du maitre elu sont archivees et scellees ; "
                     "le double sera fidele au TEXTE, pas au service"),
            "fichier": str(gele.relative_to(ROOT)).replace("\\", "/"),
            "sha256": empreinte,
            "questions": questions["n"],
            "protocole": questions["protocole"],
        },
        "maitre_sortant": {"nom": "Qwen2.5-0.5B-Instruct", "exact_au_monde": "273/298",
                           "inventions": "4/4 hors savoir",
                           "source": "S23, meme protocole"},
    }
    write_json(S25 / "election.json", blob)
    (EXA / "empreinte.txt").write_text(empreinte + "\n", encoding="utf-8")
    print("[election] %s elu (%s)" % (elu["nom"], elu["verdict"] if "verdict" in elu
                                      else ("critere passe" if elu["passe"] else "par defaut")))
    print("[election] oracle gele : %s  sha256 %s" % (blob["oracle_gele"]["fichier"],
                                                      empreinte[:24]))
    for c in classement:
        print("  %-4s %-24s exact %-8s inventions %-3d refus %5.1f %% raison. %5.1f %% %s"
              % (c["candidat"], c["nom"], c["exact_n"], c["inventions"],
                 100 * c["refus_honnetes"], 100 * c["raisonnement"],
                 "PASSE" if c["passe"] else "defauts: " + " ; ".join(c["defauts"])))
    return blob


def main() -> None:
    ap = argparse.ArgumentParser(description="S25 : l'examen d'embauche du professeur")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--candidats", nargs="*", default=[])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--elire", action="store_true")
    ap.add_argument("--raisonnement", nargs="*", default=[])
    ap.add_argument("--phase", default="examen")
    ap.add_argument("--reprise", action="store_true")
    a = ap.parse_args()
    if a.construire:
        construire()
    if a.raisonnement:
        questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
        for code in a.raisonnement:
            r = raisonner(code, questions)
            f = EXA / ("%s.json" % code)
            bloc = json.loads(f.read_text(encoding="utf-8"))
            bloc["bloc_C_consigne_s23"] = bloc.get("bloc_C")
            bloc["bloc_C"] = {"n": r["n"], "correct": r["correct"], "taux": r["taux"],
                              "familles": r["familles"], "systeme": r["systeme"],
                              "secondes": r["secondes"]}
            bloc["raisonnement"] = r["taux"]
            bloc["details"] = [d for d in bloc["details"] if not d["id"].startswith("C")]
            bloc["details"] += r["details"]
            write_json(f, bloc)
            print("[raisonnement] %s : %d/%d (%.1f %%) | %s"
                  % (code, r["correct"], r["n"], 100 * r["taux"],
                     {k: "%d/%d" % (v["correct"], v["n"]) for k, v in r["familles"].items()}))
    if a.candidats:
        questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
        for code in a.candidats:
            passer(code, questions, workers=a.workers, phase=a.phase,
                   reprise=a.reprise)
    if a.elire:
        elire()


if __name__ == "__main__":
    main()
