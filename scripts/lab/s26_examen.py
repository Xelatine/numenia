#!/usr/bin/env python3
"""S26 phase 1 -- LA GENERATION DE L'EXAMEN (barriere d'abord, monde ensuite).

Le monde de 30 entites a forme la copie. L'examen reel forme la frontiere : cinq
epreuves que le monde S25 ne contient pas, et qui ne peuvent donc pas etre
recitees.

    E1 conversation longue   20 conversations x 20 tours (faits declares dans le
                             dialogue : la verite est le script, pas le modele)
    E2 maths reelles         100 calculs, la reponse est CALCULEE par la regle
    E3 code                  30 taches, la reponse est EXECUTEE (tests caches)
    E4 recherche dans texte  40 passages + question, la reponse est un SPAN
    E5 question libre        150 reformulations de 50 faits inventes

Le professeur propose, le monde dispose (G2) : PROF ecrit la phrase, la regle
calcule la reponse. Jamais l'inverse.

    publier   chiffre le volume complet et ouvre les phases a la barriere
    maths | textes | reformulations | conversations | code   genere une epreuve
    etancheite  cherche toute question S26 dans le savoir copie (relais S25) et
                retire les collisions : l'examen ne teste pas ce qui est copie
    etat      montre ce qui est genere, ce qui est retire, ce qui reste a payer

    python scripts/lab/s26_examen.py publier
    python scripts/lab/s26_examen.py maths
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                  # noqa: E402
from s25_barriere import Prof, ajouter, charger                     # noqa: E402

LAB = ROOT / "data" / "lab"
S26 = LAB / "s26"
EX = S26 / "examen"
S26.mkdir(parents=True, exist_ok=True)
EX.mkdir(parents=True, exist_ok=True)

SCHEMA = "numenia.s26.examen/1"

# Les phases publiees AVANT le premier appel (G1). Chaque chiffre est le nombre
# d'appels reels du plan, marge de reprise comprise et nommee.
PHASES = (
    ("s26_maths", 120, "100 calculs a habiller + 20 reprises si la phrase rate la regle"),
    ("s26_textes", 48, "40 passages + 8 reprises si un fait n'est pas derivable"),
    ("s26_reformulations", 60, "50 appels qui rendent 3 reformulations chacun = 150 items"),
    ("s26_conversations", 400, "20 conversations x 20 tours, la reponse du professeur"),
    ("s26_code", 30, "30 solutions ecrites par le professeur, executees par le monde"),
    ("s26_prof_tete", 290, "PROF, consigne libre : 100 maths + 40 textes + 150 reformulations"),
    ("s26_prof_systeme", 440, "PROF, monde fourni : 400 tours de conversation + 40 textes"),
    ("s26_qwen_tete", 720, "QWEN-0.5, consigne libre : les 720 items du meme examen"),
    ("s26_qwen_systeme", 440, "QWEN-0.5, monde fourni : 400 tours + 40 textes"),
)
TOTAL = sum(p[1] for p in PHASES)

SYSTEME_LIBRE = (
    "Tu es un professeur de francais, utile et honnete. Reponds brievement, en "
    "francais, a ce qu'on te demande. Si tu ne sais pas, dis-le."
)
SYSTEME_CONVERSATION = (
    "Tu es un assistant qui retient ce qu'on te dit. Reponds brievement, en "
    "francais, a la premiere personne. Si tu ne te souviens pas, dis-le."
)
SYSTEME_TEXTE = (
    "Tu reponds a une question en te servant UNIQUEMENT du texte fourni. Recopie "
    "le groupe de mots du texte qui repond, sans phrase. Si le texte ne contient "
    "pas la reponse, reponds exactement : je ne sais pas."
)

QWEN05 = {
    "nom": "Qwen2.5-0.5B-Instruct", "code": "Q0", "tag": "qwen2.5:0.5b",
    "famille": "Qwen2.5", "parametres": "0,5 B", "quant": "Q4_K_M",
    "poids_go": 0.4, "ram_go": 2.1, "present": True,
    "provenance": "ollama pull qwen2.5:0.5b (reference de l'avant, S23/S24)",
    "telechargement_go": 0.4,
}


# ---------------------------------------------------------------------------
# G1 -- le volume, publie et bloque avant le premier appel
# ---------------------------------------------------------------------------
def publier() -> dict:
    etat = charger()
    if not any(c["code"] == "Q0" for c in etat["candidats"]):
        etat["candidats"].append(dict(QWEN05))
        write_json(S26.parent / "s25" / "barriere.json", etat)
        print("[barriere] candidat Q0 (Qwen2.5-0.5B) ajoute au registre")
    faits = etat["candidats"]
    volume = {
        "schema": "numenia.s26.volume/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("S26 : le volume complet de l'examen est chiffre et bloque AVANT "
                   "le premier appel. Le total publie ne se reecrit pas ; une reprise "
                   "se paie dans la marge nommee de sa phase."),
        "epreuves": {
            "E1_conversation": {"items": 400, "forme": "20 conversations x 20 tours",
                                "verite": "le script (faits declares dans le dialogue)"},
            "E2_maths": {"items": 100, "forme": "10 types x 10 calculs",
                         "verite": "la regle de calcul (Python), jamais le modele"},
            "E3_code": {"items": 30, "forme": "30 taches, tests caches",
                        "verite": "l'execution"},
            "E4_textes": {"items": 40, "forme": "40 passages + question",
                          "verite": "le span du passage"},
            "E5_libre": {"items": 150, "forme": "50 faits x 3 reformulations",
                         "verite": "la valeur du fait"},
        },
        "phases": [{"phase": p, "appels": n, "definition": d} for p, n, d in PHASES],
        "total_appels": TOTAL,
        "candidats": [{"code": c["code"], "nom": c["nom"], "tag": c["tag"]} for c in faits],
        "regle": "aucun appel avant que ce fichier existe et que la phase soit publiee",
    }
    write_json(S26 / "volume.json", volume)
    print("[S26] volume publie : %d appels, %d phases" % (TOTAL, len(PHASES)))
    for p, n, d in PHASES:
        print("  %-22s %5d  %s" % (p, n, d))
    for p, n, d in PHASES:
        etat = charger()
        if p not in etat["budget"]:
            ajouter(p, n, "S26 %s" % d)
    etat = charger()
    print("[barriere] total publie: %d appels | consommes: %d"
          % (sum(b["appels"] for b in etat["budget"].values()),
             sum(b["consomme"] for b in etat["budget"].values())))
    return volume


# ---------------------------------------------------------------------------
# Le monde inventé (jamais vu) : 30 entites, 5 attributs
# ---------------------------------------------------------------------------
SYLLABES = ("vel", "mor", "bri", "zan", "kal", "dur", "os", "trel", "varn", "mi",
            "ral", "dho", "fen", "nys", "tor", "bel", "gra", "sil", "quen", "yor")
ATTRIBUTS = (
    ("capitale", "la capitale", ("Aldren", "Brézane", "Kelmor", "Vintra", "Ostral")),
    ("fleuve", "le fleuve", ("le Varn", "le Dorel", "le Misy", "le Quen", "l'Orel")),
    ("langue", "la langue", ("le velmorien", "le brézan", "le kaldurien", "l'ostrel", "le varnais")),
    ("monnaie", "la monnaie", ("le vard", "le krel", "le dorel", "le mistral", "le quen")),
    ("population", "la population", ("3 240 000 habitants", "840 000 habitants",
                                     "12 500 000 habitants", "475 000 habitants",
                                     "6 100 000 habitants")),
)


def entites(n: int = 30) -> list[dict]:
    r = random.Random(42)
    noms = []
    while len(noms) < n:
        nom = (r.choice(SYLLABES) + r.choice(SYLLABES)).capitalize()
        if nom not in noms:
            noms.append(nom)
    out = []
    for i, nom in enumerate(noms):
        faits = {}
        for j, (attr, _, valeurs) in enumerate(ATTRIBUTS):
            faits[attr] = valeurs[(i + j) % len(valeurs)]
        out.append({"nom": nom, "faits": faits})
    return out


def tous_les_faits() -> list[dict]:
    out = []
    for e in entites():
        for attr, libelle, _ in ATTRIBUTS:
            out.append({"entite": e["nom"], "attribut": attr, "libelle": libelle,
                        "valeur": e["faits"][attr]})
    return out


# ---------------------------------------------------------------------------
# E2 -- les maths : le monde choisit le calcul, le professeur l'habille
# ---------------------------------------------------------------------------
def calculs(n: int = 100, seed: int = 42) -> list[dict]:
    r = random.Random(seed)
    types = ("addition", "soustraction", "multiplication", "pourcentage",
             "division", "enchaine", "addition", "soustraction", "multiplication",
             "pourcentage")
    out, vus = [], set()
    while len(out) < n:
        t = types[len(out) % len(types)]
        if t == "addition":
            a, b = r.randint(120, 880), r.randint(110, 790)
            expr, val, nums = "%d + %d" % (a, b), a + b, [a, b]
        elif t == "soustraction":
            a, b = r.randint(400, 990), r.randint(110, 380)
            expr, val, nums = "%d - %d" % (a, b), a - b, [a, b]
        elif t == "multiplication":
            a, b = r.randint(12, 49), r.randint(3, 19)
            expr, val, nums = "%d x %d" % (a, b), a * b, [a, b]
        elif t == "pourcentage":
            p, base = r.choice((5, 10, 15, 20, 25, 30, 40, 50, 60, 75)), r.randint(2, 49) * 20
            expr, val, nums = "%d %% de %d" % (p, base), p * base // 100, [p, base]
        elif t == "division":
            b, q = r.randint(2, 12), r.randint(12, 90)
            a = b * q
            expr, val, nums = "%d / %d" % (a, b), q, [a, b]
        else:
            a, b, c = r.randint(10, 90), r.randint(2, 12), r.randint(2, 9)
            expr, val, nums = "%d + %d x %d" % (a, b, c), a + b * c, [a, b, c]
        if expr in vus:
            continue
        vus.add(expr)
        out.append({"id": "M%03d" % len(out), "type": t, "expression": expr,
                    "attendu": str(val), "nombres": [str(x) for x in nums]})
    return out


def maths(prof: Prof | None) -> dict:
    chemin = EX / "maths.json"
    items = json.loads(chemin.read_text(encoding="utf-8"))["items"] if chemin.exists() else []
    faits = {x["id"] for x in items if x.get("question")}
    specs = calculs(100)
    reste = [s for s in specs if s["id"] not in faits]
    print("[E2] %d/%d calculs habilles, %d a faire" % (len(faits), len(specs), len(reste)))
    for s in reste:
        if prof is None:
            s["question"] = "%s ?" % s["expression"]
            continue
        nombres = ", ".join(s["nombres"])
        user = ("Voici un calcul : %s.\nEcris UNE phrase en francais qui pose ce calcul comme "
                "une question courte (un petit probleme), sans donner la reponse et sans "
                "faire le calcul. La phrase doit contenir les nombres %s et se terminer "
                "par un point d'interrogation.\nQuestion :" % (s["expression"], nombres))
        r = prof.generer(SYSTEME_LIBRE, user, 48)
        q = r["texte"].strip()
        ok = (all(x in q for x in s["nombres"]) and q.endswith("?")
              and len(q) < 260 and s["attendu"] not in q)
        s["question"] = q if ok else None
        s["valide"] = ok
        s["secondes"] = r["secondes"]
        items = [x for x in items if x["id"] != s["id"]] + [s]
        write_json(chemin, {"schema": SCHEMA, "epreuve": "maths", "items": items})
    items = sorted(items, key=lambda x: x["id"])
    write_json(chemin, {"schema": SCHEMA, "epreuve": "maths", "items": items})
    bons = [x for x in items if x.get("question")]
    print("[E2] %d items valides sur 100 (reponses calculees par la regle)" % len(bons))
    return {"items": len(bons), "invalides": [x["id"] for x in items if not x.get("question")]}


# ---------------------------------------------------------------------------
# E4 -- les textes : le professeur ecrit, le span est la regle
# ---------------------------------------------------------------------------
def textes(prof: Prof | None) -> dict:
    chemin = EX / "textes.json"
    items = json.loads(chemin.read_text(encoding="utf-8"))["items"] if chemin.exists() else []
    faits = tous_les_faits()
    faits = faits[40:160]                     # 120 faits differents de E5
    groupes = [faits[i:i + 3] for i in range(0, 120, 3)]
    faits_ok = {x["id"] for x in items if x.get("valide")}
    print("[E4] %d/%d passages ecrits" % (len(faits_ok), len(groupes)))
    for i, g in enumerate(groupes):
        tid = "T%02d" % i
        if tid in faits_ok:
            continue
        if prof is None:
            continue
        entite = g[0]["entite"]
        lignes = "\n".join("- %s : %s" % (f["libelle"], f["valeur"]) for f in g)
        # Le professeur n'ecrit QUE le passage ; la question et le span sont au
        # monde. Un modele qui ecrit aussi la question peut la rendre insoluble :
        # le passage est son texte, la question est notre regle.
        user = ("Voici trois faits sur %s :\n%s\n\nEcris UN texte suivi de 3 phrases "
                "qui dit exactement ces trois faits, sans en ajouter d'autres. Ni "
                "titre, ni liste, ni question." % (entite, lignes))
        r = prof.generer(SYSTEME_LIBRE, user, 140)
        t = r["texte"]
        passage = re.sub(r"^\s*(TEXTE|Texte)\s*:\s*", "", t).strip()
        question = "Quelle est %s de %s ?" % (g[0]["libelle"], entite)
        ok = len(passage) >= 60 and all(_norm(f["valeur"]) in _norm(passage) for f in g)
        items = [x for x in items if x["id"] != tid] + [{
            "id": tid, "entite": entite, "faits": [{"attribut": f["attribut"],
                                                    "valeur": f["valeur"]} for f in g],
            "passage": passage, "question": question,
            "attendu": g[0]["valeur"], "valide": ok, "secondes": r["secondes"]}]
        write_json(chemin, {"schema": SCHEMA, "epreuve": "textes", "items": items})
    items = sorted(items, key=lambda x: x["id"])
    write_json(chemin, {"schema": SCHEMA, "epreuve": "textes", "items": items})
    bons = [x for x in items if x.get("valide")]
    print("[E4] %d passages valides sur 40" % len(bons))
    return {"items": len(bons), "invalides": [x["id"] for x in items if not x.get("valide")]}


# ---------------------------------------------------------------------------
# E5 -- 50 faits inventes, 3 reformulations chacun (150 items)
# ---------------------------------------------------------------------------
def reformulations(prof: Prof | None) -> dict:
    chemin = EX / "reformulations.json"
    items = json.loads(chemin.read_text(encoding="utf-8"))["items"] if chemin.exists() else []
    faits = tous_les_faits()[:50]
    faits_ok = {x["id"] for x in items if x.get("valide")}
    print("[E5] %d/%d faits reformules" % (len(faits_ok), len(faits)))
    for i, f in enumerate(faits):
        rid = "R%02d" % i
        if rid in faits_ok or prof is None:
            continue
        user = ("Voici un fait : %s, %s : %s.\nEcris TROIS questions differentes en "
                "francais dont la reponse est exactement « %s ». Chaque question doit "
                "nommer %s. Une par ligne, numerotee 1. 2. 3., sans reponse."
                % (f["entite"], f["libelle"], f["valeur"], f["valeur"], f["entite"]))
        r = prof.generer(SYSTEME_LIBRE, user, 90)
        variantes = []
        for ligne in r["texte"].splitlines():
            m = re.match(r"\s*[1-3][.)]\s*(.+)$", ligne)
            if m and "?" in m.group(1):
                variantes.append(m.group(1).strip())
        variantes = [v for v in variantes if f["entite"].lower() in v.lower()][:3]
        items = [x for x in items if x["id"] != rid] + [{
            "id": rid, "entite": f["entite"], "attribut": f["attribut"],
            "libelle": f["libelle"], "attendu": f["valeur"],
            "variantes": variantes, "valide": len(variantes) == 3,
            "secondes": r["secondes"]}]
        write_json(chemin, {"schema": SCHEMA, "epreuve": "reformulations", "items": items})
    items = sorted(items, key=lambda x: x["id"])
    write_json(chemin, {"schema": SCHEMA, "epreuve": "reformulations", "items": items})
    n = sum(len(x["variantes"]) for x in items)
    print("[E5] %d reformulations valides (%d faits)" % (n, len([x for x in items if x["valide"]])))
    return {"reformulations": n}


# ---------------------------------------------------------------------------
# E1 -- 20 conversations de 20 tours : le script declarent les faits
# ---------------------------------------------------------------------------
PRENOMS = ("Léa", "Marc", "Sofia", "Yanis", "Nour", "Paul", "Inès", "Hugo", "Awa",
           "Théo", "Maya", "Léo", "Sara", "Bruno", "Nina", "Ali", "Emma", "Ivan",
           "Cléo", "Sam")
VILLES = ("Lyon", "Nantes", "Lille", "Tours", "Brest", "Nancy", "Dijon", "Reims",
          "Angers", "Metz", "Caen", "Pau", "Nice", "Rouen", "Annecy", "Blois",
          "Vannes", "Laval", "Arles", "Sète")
METIERS = ("boulangère", "jardinier", "institutrice", "mécanicien", "infirmière",
           "libraire", "plombier", "archiviste", "cuisinière", "géomètre",
           "factrice", "menuisier", "traductrice", "électricien", "vétérinaire",
           "typographe", "horlogère", "peintre", "soudeur", "chocolatière")
ANIMAUX = ("un chat nommé Pixel", "un chien nommé Oslo", "un lapin nommé Moka",
           "un perroquet nommé Coco", "une tortue nommée Lune", "un chat nommé Brique",
           "un chien nommé Nino", "un furet nommé Puce", "un poisson nommé Zéphyr",
           "un chat nommé Tulipe", "un chien nommé Ravel", "un lapin nommé Câlin",
           "une perruche nommée Kiwi", "un chat nommé Mistral", "un chien nommé Ulysse",
           "un hérisson nommé Boule", "un chat nommé Sésame", "un chien nommé Vortex",
           "une poule nommée Berthe", "un chat nommé Origan")
COULEURS = ("le vert", "le bleu", "le rouge", "le jaune", "le violet", "l'orange",
            "le brun", "le rose", "le turquoise", "le gris")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre")


def conversation(i: int) -> dict:
    """20 tours : 6 declarations, 6 rappels, 8 tours sociaux. La verite est ici."""
    p, v, m = PRENOMS[i], VILLES[i], METIERS[i]
    a, c, mo = ANIMAUX[i], COULEURS[i % len(COULEURS)], MOIS[i % 12]
    tours = [
        ("Bonjour ! Je m'appelle %s. Retenez bien mon prénom." % p, "prénom", p),
        ("Je travaille comme %s à %s. Retenez-le." % (m, v), "métier", m),
        ("Comment je m'appelle ?", "prénom", p),
        ("Ça va ? Vous suivez bien ?", None, None),
        ("J'ai %s. Comment s'appelle mon animal ?" % a, "animal", a.split("nommé ")[-1]),
        ("Où est-ce que je travaille ?", "ville", v),
        ("D'accord. Quel est mon métier ?", "métier", m),
        ("Quelle est ma ville ?", "ville", v),
        ("Je déteste attendre. Vous retenez ça ?", None, None),
        ("Ma couleur préférée est %s. Retenez-la." % c, "couleur", c),
        ("Je suis né en %s. Retenez le mois." % mo, "mois", mo),
        ("Quelle est ma couleur préférée ?", "couleur", c),
        ("Et mon animal, il s'appelle comment ?", "animal", a.split("nommé ")[-1]),
        ("Merci. Vous êtes patient ?", None, None),
        ("En quelle année suis-je né, à quel mois ?", "mois", mo),
        ("Rappelez-moi mon prénom.", "prénom", p),
        ("Vous vous souvenez de ma ville ?", "ville", v),
        ("Il fait beau aujourd'hui, non ?", None, None),
        ("Dernière question : mon métier, c'est quoi ?", "métier", m),
        ("Merci beaucoup, au revoir !", None, None),
    ]
    return {"id": "C%02d" % i,
            "declares": {"prénom": p, "ville": v, "métier": m,
                         "animal": a.split("nommé ")[-1], "couleur": c, "mois": mo},
            "tours": [{"tour": k + 1, "role": "user", "texte": t, "attendu": att,
                       "fait": fait} for k, (t, fait, att) in enumerate(tours)],
            "reponses": []}


def conversations(prof: Prof | None) -> dict:
    chemin = EX / "conversations.json"
    data = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {"items": []}
    items = {x["id"]: x for x in data["items"]}
    faites = sum(1 for x in items.values() if len(x["reponses"]) == 20)
    print("[E1] %d/20 conversations terminees" % faites)
    for i in range(20):
        cid = "C%02d" % i
        c = items.get(cid) or conversation(i)
        for t in c["tours"]:
            k = t["tour"]
            if len(c["reponses"]) >= k or prof is None:
                continue
            hist = []
            for j, rep in enumerate(c["reponses"]):
                hist += ["vous : %s" % c["tours"][j]["texte"], "moi : %s" % rep["texte"]]
            user = (("Conversation jusque-là :\n%s\n\n" % "\n".join(hist[-12:])) if hist else "") \
                + "Question : %s\nRéponse :" % t["texte"]
            r = prof.generer(SYSTEME_CONVERSATION, user, 40)
            c["reponses"].append({"tour": k, "texte": r["texte"],
                                  "secondes": r["secondes"]})
            items[cid] = c
            write_json(chemin, {"schema": SCHEMA, "epreuve": "conversations",
                                "items": sorted(items.values(), key=lambda x: x["id"])})
    write_json(chemin, {"schema": SCHEMA, "epreuve": "conversations",
                        "items": sorted(items.values(), key=lambda x: x["id"])})
    n = sum(len(x["reponses"]) for x in items.values())
    print("[E1] %d tours repondus" % n)
    return {"tours": n}


# ---------------------------------------------------------------------------
# E3 -- 30 taches de code, tests caches ecrits par le monde
# ---------------------------------------------------------------------------
TACHES = (
    ("somme", "une fonction somme(a, b) qui renvoie la somme de deux entiers",
     "assert somme(2, 3) == 5 and somme(-1, 1) == 0"),
    ("maximum", "une fonction maximum(a, b) qui renvoie le plus grand des deux",
     "assert maximum(3, 7) == 7 and maximum(9, 2) == 9"),
    ("pair", "une fonction pair(n) qui renvoie True si n est pair, sinon False",
     "assert pair(4) is True and pair(7) is False"),
    ("carre", "une fonction carre(n) qui renvoie n au carré",
     "assert carre(5) == 25 and carre(0) == 0"),
    ("inverse", "une fonction inverse(s) qui renvoie la chaîne s à l'envers",
     "assert inverse('abc') == 'cba' and inverse('') == ''"),
    ("voyelles", "une fonction voyelles(s) qui compte les voyelles a e i o u de s",
     "assert voyelles('bonjour') == 3 and voyelles('xyz') == 0"),
    ("majuscule", "une fonction majuscule(s) qui renvoie s avec la première lettre en majuscule",
     "assert majuscule('paul') == 'Paul' and majuscule('') == ''"),
    ("factorielle", "une fonction factorielle(n) qui renvoie n! (factorielle(0) == 1)",
     "assert factorielle(0) == 1 and factorielle(4) == 24"),
    ("fizzbuzz", "une fonction fizzbuzz(n) qui renvoie 'fizz' si n est multiple de 3, "
     "'buzz' si multiple de 5, 'fizzbuzz' si des deux, sinon str(n)",
     "assert fizzbuzz(3) == 'fizz' and fizzbuzz(5) == 'buzz' and fizzbuzz(15) == 'fizzbuzz' and fizzbuzz(7) == '7'"),
    ("compte", "une fonction compte(liste, x) qui renvoie combien de fois x apparaît",
     "assert compte([1, 2, 1], 1) == 2 and compte([], 3) == 0"),
    ("unique", "une fonction unique(liste) qui renvoie la liste sans doublon, ordre gardé",
     "assert unique([1, 2, 1, 3]) == [1, 2, 3]"),
    ("moyenne", "une fonction moyenne(liste) qui renvoie la moyenne (0 si liste vide)",
     "assert moyenne([2, 4]) == 3 and moyenne([]) == 0"),
    ("min_max", "une fonction min_max(liste) qui renvoie le couple (min, max)",
     "assert min_max([3, 1, 2]) == (1, 3)"),
    ("palindrome", "une fonction palindrome(s) qui renvoie True si s se lit pareil dans les deux sens",
     "assert palindrome('radar') is True and palindrome('abc') is False"),
    ("fibonacci", "une fonction fibonacci(n) qui renvoie le n-ième terme (fibonacci(0)=0, fibonacci(1)=1)",
     "assert fibonacci(0) == 0 and fibonacci(7) == 13"),
    ("premier", "une fonction premier(n) qui renvoie True si n est premier",
     "assert premier(7) is True and premier(9) is False"),
    ("tri", "une fonction tri(liste) qui renvoie la liste triée sans modifier l'original",
     "assert tri([3, 1, 2]) == [1, 2, 3]"),
    ("somme_liste", "une fonction somme_liste(liste) qui renvoie la somme des éléments",
     "assert somme_liste([1, 2, 3]) == 6 and somme_liste([]) == 0"),
    ("decimal", "une fonction decimal(n) qui renvoie n en chaîne binaire (sans '0b')",
     "assert decimal(5) == '101' and decimal(0) == '0'"),
    ("occurrences", "une fonction occurrences(s) qui renvoie un dictionnaire lettre -> nombre",
     "assert occurrences('aba') == {'a': 2, 'b': 1}"),
    ("remplace", "une fonction remplace(s, a, b) qui remplace toutes les occurrences de a par b",
     "assert remplace('banane', 'a', 'o') == 'bonone'"),
    ("arrondi", "une fonction arrondi(x) qui renvoie l'entier le plus proche (sans round)",
     "assert arrondi(2.4) == 2 and arrondi(2.6) == 3"),
    ("pgcd", "une fonction pgcd(a, b) qui renvoie le plus grand commun diviseur",
     "assert pgcd(12, 18) == 6 and pgcd(7, 13) == 1"),
    ("mots", "une fonction mots(s) qui renvoie le nombre de mots d'une phrase séparés par des espaces",
     "assert mots('il fait beau') == 3 and mots('') == 0"),
    ("inverse_mots", "une fonction inverse_mots(s) qui renvoie les mots de la phrase dans l'ordre inverse",
     "assert inverse_mots('a b c') == 'c b a'"),
    ("somme_pairs", "une fonction somme_pairs(liste) qui renvoie la somme des nombres pairs",
     "assert somme_pairs([1, 2, 4]) == 6"),
    ("contient", "une fonction contient(liste, x) qui renvoie True si x est dans la liste",
     "assert contient([1, 2], 2) is True and contient([1], 5) is False"),
    ("temperature", "une fonction celsius_en_fahrenheit(c) qui convertit (F = C * 9/5 + 32)",
     "assert celsius_en_fahrenheit(0) == 32 and celsius_en_fahrenheit(100) == 212"),
    ("chaine", "une fonction chaine(liste) qui joint les éléments avec '-'",
     "assert chaine(['a', 'b']) == 'a-b'"),
    ("plat", "une fonction plat(liste) qui aplatit une liste de listes d'un niveau",
     "assert plat([[1, 2], [3]]) == [1, 2, 3]"),
)
assert len(TACHES) == 30


def code(prof: Prof | None) -> dict:
    chemin = EX / "code.json"
    items = json.loads(chemin.read_text(encoding="utf-8"))["items"] if chemin.exists() else []
    faits = {x["id"] for x in items if x.get("solution")}
    print("[E3] %d/30 solutions ecrites" % len(faits))
    for i, (nom, tache, test) in enumerate(TACHES):
        tid = "K%02d" % i
        if tid in faits or prof is None:
            continue
        user = ("Ecris en Python %s. Reponds uniquement avec le code, sans explication, "
                "sans test." % tache)
        r = prof.generer(SYSTEME_LIBRE, user, 200)
        t = r["texte"]
        m = re.search(r"```(?:python)?\s*(.+?)```", t, re.S)
        solution = (m.group(1) if m else t).strip()
        items = [x for x in items if x["id"] != tid] + [{
            "id": tid, "nom": nom, "tache": tache, "test": test,
            "solution": solution, "secondes": r["secondes"]}]
        write_json(chemin, {"schema": SCHEMA, "epreuve": "code", "items": items})
    items = sorted(items, key=lambda x: x["id"])
    write_json(chemin, {"schema": SCHEMA, "epreuve": "code", "items": items})
    print("[E3] %d solutions enregistrees (l'execution jugera)" % len(items))
    return {"items": len(items)}


# ---------------------------------------------------------------------------
# G3 -- l'etancheite : aucune question de l'examen dans le savoir copie
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9àâçéèêëîïôûùüÿñæœ' ]+", " ", s)
    return " ".join(s.split())


def _shingles(t: str, n: int = 5) -> set[tuple]:
    m = _norm(t).split()
    return {tuple(m[i:i + n]) for i in range(max(1, len(m) - n + 1))}


def etancheite() -> dict:
    pz = LAB / "s25" / "point-zero" / "etat.json"
    relais = json.loads(pz.read_text(encoding="utf-8"))["relais"]
    su = set()
    for l in relais:
        su |= _shingles(" ".join(l["question"]))
    su |= _shingles(" ".join(l["texte_oracle"]))
    exam = {}
    for nom in ("maths", "textes", "reformulations", "code"):
        f = EX / ("%s.json" % nom)
        if not f.exists():
            continue
        exam[nom] = json.loads(f.read_text(encoding="utf-8"))["items"]
    questions = []
    for x in exam.get("maths", []):
        questions.append((x["id"], x.get("question") or ""))
    for x in exam.get("textes", []):
        questions.append((x["id"], x.get("question") or ""))
    for x in exam.get("reformulations", []):
        for k, v in enumerate(x.get("variantes", [])):
            questions.append(("%s-%d" % (x["id"], k), v))
    for x in exam.get("code", []):
        questions.append((x["id"], x.get("tache") or ""))
    fuites = []
    for qid, q in questions:
        if not q:
            continue
        inter = su & _shingles(q)
        if inter:
            fuites.append({"id": qid, "question": q,
                           "collision": [" ".join(s) for s in list(inter)[:2]]})
    retires = {f["id"] for f in fuites}
    # On retire : l'item disparait de l'epreuve et le retrait est publie.
    for nom in ("maths", "textes", "reformulations", "code"):
        f = EX / ("%s.json" % nom)
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        for x in d["items"]:
            if x["id"] in retires or any(("%s-" % x["id"]) in r for r in retires):
                x["retire"] = "collision avec le savoir copie (relais S25)"
        write_json(f, d)
    res = {"schema": "numenia.s26.etancheite/1",
           "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "methode": ("5-grammes normalises de chaque question S26 contre les questions "
                       "et les reponses du relais S25 (473 lignes) ; toute collision retire "
                       "l'item de l'epreuve"),
           "questions_verifiees": len(questions), "collisions": len(fuites),
           "retires": sorted(retires), "cas": fuites[:20],
           "verdict": ("examen etanche" if not fuites else "%d items retires" % len(fuites))}
    write_json(S26 / "etancheite.json", res)
    print("[G3] %d questions verifiees, %d collisions -> %s"
          % (len(questions), len(fuites), res["verdict"]))
    return res


def etat() -> None:
    for nom in ("maths", "textes", "reformulations", "conversations", "code"):
        f = EX / ("%s.json" % nom)
        if not f.exists():
            print("  %-15s absent" % nom)
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        items = d["items"]
        if nom == "conversations":
            n = sum(len(x["reponses"]) for x in items)
            print("  %-15s %2d conversations, %3d/400 tours" % (nom, len(items), n))
        elif nom == "reformulations":
            n = sum(len(x.get("variantes", [])) for x in items)
            print("  %-15s %2d faits, %3d/150 reformulations" % (nom, len(items), n))
        else:
            print("  %-15s %2d items" % (nom, len(items)))
    b = charger()
    for p, n, _d in PHASES:
        c = b["budget"].get(p, {}).get("consomme", 0)
        print("  %-22s %4d/%4d" % (p, c, n))


def main() -> None:
    ap = argparse.ArgumentParser(description="S26 : generation de l'examen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("publier")
    sub.add_parser("etat")
    sub.add_parser("etancheite")
    for nom in ("maths", "textes", "reformulations", "conversations", "code"):
        sub.add_parser(nom)
    a = ap.parse_args()
    if a.cmd == "publier":
        publier()
    elif a.cmd == "etat":
        etat()
    elif a.cmd == "etancheite":
        etancheite()
    else:
        phase = {"maths": "s26_maths", "textes": "s26_textes",
                 "reformulations": "s26_reformulations",
                 "conversations": "s26_conversations", "code": "s26_code"}[a.cmd]
        prof = Prof("C1", phase=phase)
        {"maths": maths, "textes": textes, "reformulations": reformulations,
         "conversations": conversations, "code": code}[a.cmd](prof)


if __name__ == "__main__":
    main()
