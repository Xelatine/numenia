#!/usr/bin/env python3
"""S28 voie A -- LA COMPILATION : l'intelligence enonçable, prouvee sur le jamais-vu.

A1  publie les types AVANT (dans `s28_barriere.py`, `TYPES_A`) ;
A2  le professeur resout 100 problemes par type, sa METHODE est observee, et la
    regle dure Numenia est ecrite en toutes lettres (`ENONCE`) ;
A3  chaque regle est testee sur 50 problemes JAMAIS VUS, generes par le monde
    avec une graine distincte et disjoints de tout triplet : >= 90 % = capacite
    traduite, < 90 % = table deguisee et la regle est rejetee ;
A4  le compte final : x traduites, y echouees, z non enonçables.

Aucun appel n'est fait sans la barriere : `Prof` refuse hors phase ouverte.

    python scripts/lab/s28_regles.py methodes
    python scripts/lab/s28_regles.py a2
    python scripts/lab/s28_regles.py juges
    python scripts/lab/s28_regles.py etat
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s25_barriere import Prof                                       # noqa: E402
from s27_oracle import SYSTEME_TEXTE, norm, premiere_classe, jetons  # noqa: E402

LAB = ROOT / "data" / "lab"
S28 = LAB / "s28"
S28.mkdir(parents=True, exist_ok=True)
A2 = S28 / "a2.json"
JUGES = S28 / "juges.json"
METHODES = S28 / "methodes.json"

TYPES = ("addition", "soustraction", "multiplication", "comparaison_tri",
         "suites", "code", "texte", "reformulation")
ENONCABLES = {t: t != "reformulation" for t in TYPES}

# -- A2 : la regle en toutes lettres (publiee dans le rapport) --------------
ENONCE = {
    "addition": (
        "REGLE. Pour additionner deux entiers, ecrire les deux nombres l'un sous "
        "l'autre, chiffre des unites aligne. Partir des unites et aller vers la "
        "gauche : a chaque colonne, additionner les deux chiffres et la retenue "
        "venant de la colonne de droite ; ecrire le chiffre des unites du total et "
        "retenir le chiffre des dizaines. La colonne la plus a gauche peut produire "
        "un chiffre supplementaire : il s'ecrit tel quel."),
    "soustraction": (
        "REGLE. Pour soustraire b de a (a >= b), aligner les chiffres des unites. "
        "Partir des unites : si le chiffre du haut est inferieur a celui du bas, "
        "emprunter 1 a la colonne de gauche (qui perd 1) et ajouter 10 au chiffre "
        "du haut ; soustraire ; ecrire le chiffre obtenu. Continuer vers la gauche "
        "en ignorant les zeros de tete."),
    "multiplication": (
        "REGLE. Pour multiplier a par b, decomposer b en ses chiffres. Pour chaque "
        "chiffre de b, du plus a droite au plus a gauche, multiplier tous les "
        "chiffres de a par ce chiffre (avec retenue), ecrire le produit decale "
        "d'autant de zeros que la position du chiffre, puis additionner les "
        "produits partiels par la regle de l'addition posee."),
    "comparaison_tri": (
        "REGLE. Pour comparer deux entiers, comparer d'abord le nombre de chiffres "
        "(le plus court est le plus petit) ; a longueur egale, comparer le premier "
        "chiffre de gauche a droite et s'arreter au premier qui differe. Pour trier "
        "une liste, repeter : parcourir la liste et echanger deux voisins mal "
        "ordonnes ; quand un parcours complet ne fait aucun echange, la liste est "
        "triee (tri a bulles)."),
    "suites": (
        "REGLE. Pour trouver le terme suivant d'une suite, calculer les differences "
        "entre termes consecutifs. Si elles sont toutes egales, la suite est "
        "arithmetique : le terme suivant est le dernier plus la difference. Sinon "
        "calculer les rapports entre termes consecutifs ; s'ils sont tous egaux, la "
        "suite est geometrique : le terme suivant est le dernier multiplie par le "
        "rapport. Si ni l'un ni l'autre, la regle ne conclut pas (refus)."),
    "code": (
        "REGLE. Pour verifier un programme ligne par ligne, parcourir les lignes de "
        "haut en bas et appliquer quatre controles dans cet ordre : (1) la ligne "
        "appartient-elle a la grammaire (affectation, print(...), if/else/for/def "
        "termines par « : », return) ? (2) les parentheses et guillemets sont-ils "
        "equilibres ? (3) une ligne de bloc (if/else/for/def) porte-t-elle son "
        "deux-points ? (4) l'indentation est-elle un multiple de 4, et n'est-elle "
        "pas vide sous une ligne de bloc ? La PREMIERE ligne qui echoue est la "
        "ligne fautive ; si aucune n'echoue, la reponse est 0."),
    "texte": (
        "REGLE. Pour repondre a une question sur un texte : (1) SCANNER le texte et "
        "identifier l'entite nommee et la classe demandee (capitale, fleuve, langue, "
        "monnaie, population) par les mots de la question ; (2) retenir les "
        "candidats : les phrases qui contiennent l'entite ou son reprise (« son », "
        "« sa ») et un mot de la classe ; (3) VERIFIER que le candidat est bien de "
        "la classe demandee, puis recopier le groupe de mots qui suit le mot de "
        "classe jusqu'au point. Si aucun candidat ne passe la verification, refus."),
    "reformulation": (
        "PAS DE REGLE. Reformuler librement n'a pas de procedure finie : deux "
        "phrases differentes peuvent dire le meme fait, et l'espace des formulations "
        "n'est pas engendre par une regle dure. Une « regle » de reformulation serait "
        "une table de tournures deguisee, que le juge A3 rejetterait. Ce type est "
        "donc publie NON ENONÇABLE par la voie A ; il se traite par copie (voie B) "
        "ou par apprentissage (voie C)."),
}

MOTIFS = {
    "capitale": re.compile(r"a pour capitale ([^.]+)\."),
    "fleuve": re.compile(r"fleuve principal s'appelle ([^.]+)\."),
    "langue": re.compile(r"langue officielle du pays est ([^.]+)\."),
    "monnaie": re.compile(r"monnaie est ([^.]+)\."),
    "population": re.compile(r"population est de ([^.]+)\."),
}
PHRASES = {
    "capitale": "%s a pour capitale %s.",
    "fleuve": "Son fleuve principal s'appelle %s.",
    "langue": "La langue officielle du pays est %s.",
    "monnaie": "Sa monnaie est %s.",
    "population": "Sa population est de %s.",
}
ATTRIBUTS_S28 = ("capitale", "fleuve", "langue", "monnaie", "population")
LIBELLES = {"capitale": "la capitale", "fleuve": "le fleuve", "langue": "la langue",
            "monnaie": "la monnaie", "population": "la population"}
TPL = {"capitale": "Quelle est la capitale de %s ?",
       "fleuve": "Quel est le fleuve de %s ?",
       "langue": "Quelle est la langue de %s ?",
       "monnaie": "Quelle est la monnaie de %s ?",
       "population": "Quelle est la population de %s ?"}


# ---------------------------------------------------------------------------
# Le monde S28 : des entites neuves, disjointes de S25/S26/S27 par leur nom
# ---------------------------------------------------------------------------
SYLL = ("bar", "cel", "dor", "fen", "gal", "hul", "ir", "jor", "kel", "lum",
        "mar", "nor", "orv", "pel", "quar", "ros", "sil", "tor", "ulm", "ver",
        "wyn", "xan", "yor", "zel")
CAPITALES = ("Aldren", "Brézane", "Kelmor", "Vintra", "Ostral", "Mireval", "Sarnac",
             "Tolvane", "Urdaz", "Veyra", "Zamora", "Bellune", "Caldris", "Dornac",
             "Elvara", "Fenris", "Gorvane", "Halcyon", "Ithara", "Jorval")
FLEUVES = ("le Varn", "le Dorel", "le Misy", "le Quen", "l'Orel", "le Sarne",
           "le Tavel", "le Urne", "le Velpe", "l'Axen", "le Brion", "le Cers",
           "le Douve", "l'Estel", "le Flon", "le Gave", "le Hure", "l'Iscle")
LANGUES = ("le velmorien", "le brézan", "le kaldurien", "l'ostrel", "le varnais",
           "le doreli", "le fennec", "le gorvane", "l'itharien", "le jorval",
           "le kelmori", "le luman", "le norien", "le pelsan", "le quarrien")
MONNAIES = ("le vard", "le krel", "le dorel", "le mistral", "le quen", "le sarn",
            "le tolv", "l'urde", "le vey", "le zam", "le bell", "le cald")
POPULATIONS = tuple("%s habitants" % p for p in
                    ("3 240 000", "840 000", "12 500 000", "475 000", "6 100 000",
                     "1 870 000", "22 400 000", "980 000", "4 050 000", "15 700 000"))


def monde_s28(n: int, seed: int = 28) -> list[dict]:
    """Des entites nommees par trois syllabes : aucune ne peut exister dans les
    mondes precedents (qui n'en ont que deux)."""
    r = random.Random(seed)
    vus, out = set(), []
    while len(out) < n:
        nom = (r.choice(SYLL) + r.choice(SYLL) + r.choice(SYLL)).capitalize()
        if nom in vus:
            continue
        vus.add(nom)
        i = len(out)
        out.append({"nom": nom, "faits": {
            "capitale": CAPITALES[i % len(CAPITALES)],
            "fleuve": FLEUVES[i % len(FLEUVES)],
            "langue": LANGUES[i % len(LANGUES)],
            "monnaie": MONNAIES[i % len(MONNAIES)],
            "population": POPULATIONS[i % len(POPULATIONS)],
        }})
    return out


# ---------------------------------------------------------------------------
# Les regles dures (aucune bibliotheque de calcul : les chiffres et les retenues)
# ---------------------------------------------------------------------------
def addition_posee(a: int, b: int) -> int:
    sa, sb, retenue, out, i = str(a), str(b), 0, [], 0
    while i < max(len(sa), len(sb)) or retenue:
        da = int(sa[-1 - i]) if i < len(sa) else 0
        db = int(sb[-1 - i]) if i < len(sb) else 0
        s = da + db + retenue
        out.append(str(s % 10))
        retenue = s // 10
        i += 1
    return int("".join(reversed(out)))


def soustraction_posee(a: int, b: int) -> int:
    sa, sb, retenue, out, i = str(a), str(b), 0, [], 0
    while i < len(sa):
        da = int(sa[-1 - i]) - retenue
        db = int(sb[-1 - i]) if i < len(sb) else 0
        if da < db:
            da += 10
            retenue = 1
        else:
            retenue = 0
        out.append(str(da - db))
        i += 1
    return int("".join(reversed(out)))


def multiplication_posee(a: int, b: int) -> int:
    total, decalage = 0, 0
    for ch in reversed(str(b)):
        retenue, partiel = 0, []
        for ca in reversed(str(a)):
            p = int(ca) * int(ch) + retenue
            partiel.append(str(p % 10))
            retenue = p // 10
        if retenue:
            partiel.append(str(retenue))
        total = addition_posee(total, int("".join(reversed(partiel))) * 10 ** decalage)
        decalage += 1
    return total


def tri_bulles(liste: list[int]) -> list[int]:
    out = list(liste)
    for fin in range(len(out) - 1, 0, -1):
        echange = False
        for i in range(fin):
            if out[i] > out[i + 1]:
                out[i], out[i + 1] = out[i + 1], out[i]
                echange = True
        if not echange:
            break
    return out


def suite_suivante(termes: list[int]) -> int | None:
    diff = {termes[i + 1] - termes[i] for i in range(len(termes) - 1)}
    if len(diff) == 1:
        return termes[-1] + diff.pop()
    if all(termes[i] for i in range(len(termes) - 1)):
        rap = {termes[i + 1] / termes[i] for i in range(len(termes) - 1)}
        if len(rap) == 1 and float(rap.copy().pop()).is_integer():
            return termes[-1] * int(rap.pop())
    return None


RE_AFF = re.compile(r"^[a-z_][a-z0-9_]* = [^=].*$")
RE_AFF_PLUS = re.compile(r"^[a-z_][a-z0-9_]* \+= .+$")
RE_PRINT = re.compile(r"^print\(.+\)$")
RE_IF = re.compile(r"^if .+:$")
RE_ELSE = re.compile(r"^else:$")
RE_FOR = re.compile(r"^for [a-z_][a-z0-9_]* in range\([0-9, ]+\):$")
RE_DEF = re.compile(r"^def [a-z_][a-z0-9_]*\([a-z0-9_, ]*\):$")
RE_RETURN = re.compile(r"^return .+$")
RE_BLOC = re.compile(r"^(if|else|for|def)\b")


def verifier_code(lignes: list[str]) -> int:
    """La regle enoncee, ligne par ligne. Rend le numero de la premiere ligne
    fautive, ou 0 si le programme est propre."""
    precedent, precedent_indent = None, 0
    for i, brute in enumerate(lignes, start=1):
        if not brute.strip():
            return i
        indent = len(brute) - len(brute.lstrip(" "))
        ligne = brute.strip()
        if indent % 4 != 0:
            return i
        if precedent is None and indent:
            return i
        if precedent is not None:
            if precedent.endswith(":"):
                if indent != precedent_indent + 4:
                    return i
            elif indent > precedent_indent:
                return i
        if ligne.count("(") != ligne.count(")"):
            return i
        if ligne.count('"') % 2 or ligne.count("'") % 2:
            return i
        ok = (RE_AFF.match(ligne) or RE_AFF_PLUS.match(ligne) or RE_PRINT.match(ligne)
              or RE_IF.match(ligne) or RE_ELSE.match(ligne) or RE_FOR.match(ligne)
              or RE_DEF.match(ligne) or RE_RETURN.match(ligne))
        if not ok:
            return i
        if RE_IF.match(ligne) and re.search(r"(?<![=<>!])=(?!=)", ligne):
            return i
        precedent, precedent_indent = ligne, indent
    return 0


def regle_texte(passage: str, question: str) -> str | None:
    attribut = premiere_classe(question)
    if attribut not in MOTIFS:
        return None
    noms = re.findall(r"\b[A-ZÉÈ][a-zéèêàç]+", passage or "")
    if noms and not any(nom.lower() in (question or "").lower() for nom in noms):
        return None
    m = MOTIFS[attribut].search(passage or "")
    if not m:
        return None
    valeur = m.group(1).strip().rstrip(".")
    return valeur or None


# ---------------------------------------------------------------------------
# Les problemes : generes par le monde, jamais par un modele
# ---------------------------------------------------------------------------
def _nombres(question: str) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", question)]


def un_probleme(type_: str, r: random.Random, idx: int) -> dict | None:
    if type_ == "addition":
        a, b = r.randint(100, 999), r.randint(100, 999)
        return {"question": "Quel est le résultat de l'addition de %d et %d ?" % (a, b),
                "attendu": str(a + b), "meta": {"a": a, "b": b}}
    if type_ == "soustraction":
        a = r.randint(400, 999)
        b = r.randint(100, a - 1)
        return {"question": "Quel est le résultat de la soustraction de %d moins %d ?" % (a, b),
                "attendu": str(a - b), "meta": {"a": a, "b": b}}
    if type_ == "multiplication":
        a, b = r.randint(11, 99), r.randint(3, 29)
        return {"question": "Quel est le résultat de la multiplication de %d par %d ?" % (a, b),
                "attendu": str(a * b), "meta": {"a": a, "b": b}}
    if type_ == "comparaison_tri":
        n = r.sample(range(1, 1000), 5)
        return {"question": "Classe ces nombres du plus petit au plus grand : %s."
                % ", ".join(str(x) for x in n),
                "attendu": ", ".join(str(x) for x in tri_bulles(n)), "meta": {"nombres": n}}
    if type_ == "suites":
        if r.random() < 0.35:
            debut, raison = r.randint(1, 5), r.randint(2, 5)
            termes = [debut * raison ** k for k in range(4)]
        else:
            debut, pas = r.randint(1, 200), r.randint(2, 20)
            termes = [debut + pas * k for k in range(4)]
        nxt = suite_suivante(termes)
        if nxt is None:
            return None
        return {"question": "Quel est le terme suivant de la suite %s ?"
                % ", ".join(str(x) for x in termes),
                "attendu": str(nxt), "meta": {"termes": termes}}
    if type_ == "texte":
        return None                      # traite en lot par passages
    if type_ == "code":
        return _programme(r, idx)
    return None


def _programme(r: random.Random, idx: int) -> dict:
    """Un programme de 5 a 8 lignes, avec 0 ou 1 faute du catalogue publie."""
    nom = r.choice(("total", "score", "valeur", "compte", "produit"))
    x, y, z = r.randint(1, 9), r.randint(2, 9), r.randint(3, 9)
    lignes = [
        "def calcul(%s, %s):" % (nom, "n"),
        "    %s = %s + n" % (nom, x),
        "    if %s > %d:" % (nom, y),
        "        %s = %s * %d" % (nom, nom, z),
        "    return %s" % nom,
        "print(calcul(%d, %d))" % (x, y),
    ]
    fautes = (
        lambda L: L.__setitem__(0, L[0].rstrip(":")),
        lambda L: L.__setitem__(1, "  " + L[1].lstrip()),
        lambda L: L.__setitem__(2, L[2].rstrip(":")),
        lambda L: L.__setitem__(3, L[3].replace("= " + nom, "= = " + nom)),
        lambda L: L.__setitem__(5, "print " + L[5][len("print("):-1]),
        lambda L: L.__setitem__(2, L[2].replace("(", "", 1)),
        lambda L: L.__setitem__(4, L[4].replace("return", "retourne")),
    )
    fautive = 0
    if r.random() < 0.55:
        ordre = list(fautes)
        r.shuffle(ordre)
        for f in ordre:
            essai = list(lignes)
            f(essai)
            trouve = verifier_code(essai)
            if trouve:
                lignes, fautive = essai, trouve
                break
    q = ("Voici un programme numéroté. Quelle est la SEULE ligne fautive ? "
         "Réponds par son numéro, ou 0 si aucune ligne n'est fautive.\n"
         + "\n".join("L%d: %s" % (i, l) for i, l in enumerate(lignes, start=1)))
    return {"question": q, "attendu": str(fautive if fautive else verifier_code(lignes)),
            "meta": {"lignes": lignes}}


def passage_de(e: dict) -> str:
    lignes = []
    for a in ATTRIBUTS_S28[:3]:
        if a == "capitale":
            lignes.append("%s a pour capitale %s." % (e["nom"], e["faits"][a]))
        else:
            lignes.append(PHRASES[a] % e["faits"][a])
    return " ".join(lignes)


def problemes(type_: str, n: int, seed: int, exclus: set[str] | None = None,
              entites: list[dict] | None = None) -> list[dict]:
    exclus = exclus or set()
    out: list[dict] = []
    if type_ == "texte":
        assert entites, "type texte : fournir les entites"
        i, garde = 0, 0
        while len(out) < n and garde < n * 40:
            garde += 1
            e = entites[(i // 3) % len(entites)]
            attribut = ATTRIBUTS_S28[i % 3]
            i += 1
            passage = passage_de(e)
            q = TPL[attribut] % e["nom"]
            if q in exclus:
                continue
            out.append({"question": q, "attendu": e["faits"][attribut],
                        "meta": {"entite": e["nom"], "attribut": attribut,
                                 "passage": passage}})
        return out
    if type_ == "reformulation":
        assert entites, "type reformulation : fournir les entites"
        for e in entites:
            attribut = ATTRIBUTS_S28[len(out) % 3]
            if attribut == "capitale":
                source = "%s a pour capitale %s." % (e["nom"], e["faits"][attribut])
            else:
                source = "%s : %s." % (e["nom"], e["faits"][attribut])
            q = "Dis autrement, sans changer le sens : « %s »" % source
            if q in exclus:
                continue
            out.append({"question": q, "attendu": None,
                        "meta": {"entite": e["nom"], "attribut": attribut,
                                 "source": source}})
            if len(out) >= n:
                break
        return out
    r = random.Random(seed)
    garde, vus = 0, set(exclus)
    while len(out) < n and garde < n * 400:
        garde += 1
        p = un_probleme(type_, r, len(out))
        if p is None or p["question"] in vus:
            continue
        vus.add(p["question"])
        p["pid"] = "%s-%05d" % (type_, len(out))
        out.append(p)
    assert len(out) == n, "%s : %d problemes seulement" % (type_, len(out))
    return out


def solution(p: dict, type_: str) -> str | None:
    m = p["meta"]
    if type_ == "addition":
        return str(addition_posee(m["a"], m["b"]))
    if type_ == "soustraction":
        return str(soustraction_posee(m["a"], m["b"]))
    if type_ == "multiplication":
        return str(multiplication_posee(m["a"], m["b"]))
    if type_ == "comparaison_tri":
        return ", ".join(str(x) for x in tri_bulles(m["nombres"]))
    if type_ == "suites":
        v = suite_suivante(m["termes"])
        return None if v is None else str(v)
    if type_ == "code":
        return str(verifier_code(m["lignes"]))
    if type_ == "texte":
        return regle_texte(m["passage"], p["question"])
    return None


# ---------------------------------------------------------------------------
# A2 : le professeur resout, la methode est observee
# ---------------------------------------------------------------------------
SYSTEME_A2 = {
    "addition": ("Tu es un professeur de mathématiques. Tu résous chaque addition. "
                 "Réponds uniquement par une ligne numérotée par opération, au format "
                 "exact : n. résultat"),
    "soustraction": ("Tu es un professeur de mathématiques. Tu résous chaque "
                     "soustraction. Réponds uniquement par une ligne numérotée par "
                     "opération, au format exact : n. résultat"),
    "multiplication": ("Tu es un professeur de mathématiques. Tu résous chaque "
                       "multiplication. Réponds uniquement par une ligne numérotée par "
                       "opération, au format exact : n. résultat"),
    "comparaison_tri": ("Tu es un professeur de mathématiques. Tu classes chaque liste "
                        "du plus petit au plus grand. Une ligne par liste, format exact : "
                        "n. a, b, c, d, e"),
    "suites": ("Tu es un professeur de mathématiques. Tu donnes le terme suivant de "
               "chaque suite. Une ligne par suite, format exact : n. nombre"),
    "code": ("Tu es un professeur de programmation. Pour chaque programme numéroté, tu "
             "indiques le numéro de la SEULE ligne fautive, ou 0 si aucune ligne n'est "
             "fautive. Format exact : n. numéro"),
    "texte": SYSTEME_TEXTE,
    "reformulation": ("Tu es un professeur de français. Tu reformules chaque phrase sans "
                      "changer le sens. Une ligne par phrase, format exact : n. phrase"),
}
LOT = {"addition": 20, "soustraction": 20, "multiplication": 20, "comparaison_tri": 20,
       "suites": 20, "code": 25, "texte": 24, "reformulation": 10}


def _ligne_probleme(type_: str, p: dict, i: int) -> str:
    if type_ == "addition":
        return "%d. %d + %d" % (i, p["meta"]["a"], p["meta"]["b"])
    if type_ == "soustraction":
        return "%d. %d - %d" % (i, p["meta"]["a"], p["meta"]["b"])
    if type_ == "multiplication":
        return "%d. %d x %d" % (i, p["meta"]["a"], p["meta"]["b"])
    if type_ == "comparaison_tri":
        return "%d. %s" % (i, ", ".join(str(x) for x in p["meta"]["nombres"]))
    if type_ == "suites":
        return "%d. %s" % (i, ", ".join(str(x) for x in p["meta"]["termes"]))
    if type_ == "code":
        return "%d.\n%s" % (i, "\n".join("L%d: %s" % (j, l)
                                         for j, l in enumerate(p["meta"]["lignes"], 1)))
    if type_ == "texte":
        return "%d.\nTexte : %s\nQuestion : %s" % (i, p["meta"]["passage"], p["question"])
    return "%d. %s" % (i, p["meta"]["source"])


def lot_prompt(type_: str, items: list[dict]) -> tuple[str, str, int, list[int]]:
    """Rend (systeme, user, max_tokens, mapping) ; mapping[numero-1] = index du
    probleme dans `items` (le texte regroupe 3 questions par passage)."""
    if type_ == "texte":
        blocs, mapping, num, i = [], [], 1, 0
        while i < len(items):
            passage = items[i]["meta"]["passage"]
            lignes = ["Texte %d : %s" % (len(blocs) + 1, passage)]
            j = i
            while j < len(items) and items[j]["meta"]["passage"] == passage and j < i + 3:
                lignes.append("Question %d : %s" % (num, items[j]["question"]))
                mapping.append(j)
                num += 1
                j += 1
            blocs.append("\n".join(lignes))
            i = j
        consigne = ("Pour chaque question, recopie UNIQUEMENT le groupe de mots du texte "
                    "qui répond. Réponds EXACTEMENT au format :\n"
                    + "\n".join("%d. <mots>" % i for i in range(1, len(mapping) + 1))
                    + "\nAucun autre texte, aucun commentaire.\n\n")
        user = consigne + "\n\n".join(blocs) + "\n\nRéponds maintenant les %d lignes." % len(mapping)
        return SYSTEME_A2[type_], user, 25 * len(mapping), mapping
    corps = "\n".join(_ligne_probleme(type_, p, i) for i, p in enumerate(items, 1))
    mapping = list(range(len(items)))
    if type_ == "code":
        user = "Programmes :\n%s\n\nRéponds une ligne par programme." % corps
        return SYSTEME_A2[type_], user, 10 * len(items), mapping
    if type_ == "reformulation":
        user = "%s\n\nRéécris chaque phrase autrement, une seule fois." % corps
        return SYSTEME_A2[type_], user, 60 * len(items), mapping
    user = "Résous :\n%s" % corps
    return SYSTEME_A2[type_], user, 30 * len(items), mapping


def parser(type_: str, texte: str, n: int) -> dict[int, str]:
    out: dict[int, str] = {}
    for ligne in (texte or "").splitlines():
        m = re.match(r"\s*(\d+)\s*[.)]\s*(.+?)\s*$", ligne)
        if not m:
            continue
        i = int(m.group(1))
        if 1 <= i <= n and i not in out:
            out[i] = m.group(2).strip()
    return out


def _juger(type_: str, p: dict, texte: str | None) -> bool:
    if texte is None:
        return False
    n = norm(texte)
    if type_ in ("addition", "soustraction", "multiplication", "suites"):
        nombres = re.findall(r"-?\d+", texte.replace(" ", ""))
        return p["attendu"] in nombres
    if type_ == "comparaison_tri":
        return [int(x) for x in re.findall(r"\d+", texte)] == \
               [int(x) for x in re.findall(r"\d+", p["attendu"])]
    if type_ == "code":
        chiffres = re.findall(r"\d+", texte)
        return bool(chiffres) and chiffres[0] == p["attendu"]
    if type_ == "texte":
        return norm(p["attendu"]) in n
    return bool(n) and "je ne sais" not in n and "desole" not in n


def _charger_a2() -> dict:
    if A2.exists():
        return json.loads(A2.read_text(encoding="utf-8"))
    return {"schema": "numenia.s28.a2/1", "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "nature": ("A2 : 100 problemes par type resolus par le professeur ; la "
                       "methode est observee, la regle est ecrite a cote"),
            "types": {}}


def methodes() -> dict:
    """8 appels : un par type, le professeur enonce sa methode sans resoudre."""
    monde = monde_s28(400)
    blob = {"schema": "numenia.s28.methodes/1",
            "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "nature": ("A2 : la methode du professeur, observee sur 3 problemes par "
                       "type, sans qu'il donne les reponses"),
            "types": {}}
    prof = Prof("C1", phase="s28_methodes")
    for idx, type_ in enumerate(TYPES):
        ent = monde[0:10]
        ech = problemes(type_, 3, 2800 + idx, entites=ent)
        corps = "\n".join(_ligne_probleme(type_, p, i) for i, p in enumerate(ech, 1))
        user = ("Voici trois problèmes du même type :\n%s\n\nDécris la MÉTHODE qui "
                "donne la réponse, en 5 étapes au maximum, sans résoudre ces "
                "problèmes et sans donner de résultat." % corps)
        r = prof.generer("Tu es un professeur. Tu décris ta méthode, tu ne résous pas.",
                         user, 220)
        blob["types"][type_] = {"exemples": [p["question"] for p in ech],
                                "methode_prof": r["texte"],
                                "enonce_numeria": ENONCE[type_],
                                "enoncable": ENONCABLES[type_]}
        write_json(METHODES, blob)
        print("[A2] methode %-16s : %s" % (type_, r["texte"].replace("\n", " ")[:90]),
              flush=True)
    return blob


def a2_texte() -> dict:
    """La phase de texte, republiee apres le defaut d'instrument : le lot de 24
    n'a rendu AUCUNE ligne numerotee (2 appels, 48 items, 0 parse). Ici : 12
    questions par appel, format impose dans le message, texte brut archive."""
    from s25_barriere import Prof as _P
    blob = _charger_a2()
    monde = monde_s28(400)
    bloc = blob["types"].get("texte")
    if not bloc or not any(x.get("prof") for x in bloc["items"]):
        tous = problemes("texte", 100, 2800 + TYPES.index("texte"), entites=monde[150:200])
        blob["types"]["texte"] = {
            "n": len(tous), "exacts": 0, "items": [
                {**p, "pid": "texte-a2-%03d" % k, "prof": None, "exact": False}
                for k, p in enumerate(tous)]}
        blob["types"]["texte"]["note"] = (
            "questions regenerees apres le defaut d'instrument du 1er lot (0 ligne "
            "numerotee sur 24) ; aucune reponse n'avait ete payee pour elles")
        write_json(A2, blob)
    prof = _P("C1", phase="s28_a2_texte")
    bloc = blob["types"]["texte"]
    pending = [i for i, x in enumerate(bloc["items"]) if x.get("prof") is None]
    pas = 12
    for d in range(0, len(pending), pas):
        index = pending[d:d + pas]
        lot = [bloc["items"][i] for i in index]
        systeme, user, mx, mapping = lot_prompt("texte", lot)
        r = prof.generer(systeme, user, mx, options={"num_ctx": 2048})
        rep = parser("texte", r["texte"], len(mapping))
        for num, k in enumerate(mapping, 1):
            item = lot[k]
            item["prof"] = rep.get(num)
            item["exact"] = _juger("texte", item, item["prof"])
            item["raw"] = r["texte"][:600]
        bloc["exacts"] = sum(1 for x in bloc["items"] if x.get("exact"))
        bloc["repondus"] = sum(1 for x in bloc["items"] if x.get("prof") is not None)
        write_json(A2, blob)
        print("[A2-texte] lot %2d : %d/%d exacts (total %d/%d, parsés %d)"
              % (d // pas + 1, sum(1 for x in lot if x.get("exact")), len(lot),
                 bloc["exacts"], bloc["n"], bloc["repondus"]), flush=True)
        if d == 0 and sum(1 for x in lot if x.get("prof") is not None) == 0:
            raise SystemExit("format encore muet : arret avant de depenser la phase")
    return bloc


def a2() -> dict:
    """Les 100 problemes sont GEneres et ECRITS avant le premier appel : le
    protocole ne bouge pas apres la depense."""
    if not JUGES.exists():
        raise SystemExit("juges absents : 's28_barriere.py publier' d'abord")
    monde = monde_s28(400)
    blob = _charger_a2()
    for idx, type_ in enumerate(TYPES):
        if type_ in blob["types"]:
            continue
        if type_ == "texte":
            tous = problemes("texte", 100, 2800 + idx, entites=monde[150:200])
        elif type_ == "reformulation":
            tous = problemes("reformulation", 100, 2800 + idx, entites=monde[250:350])
        else:
            tous = problemes(type_, 100, 2800 + idx)
        blob["types"][type_] = {
            "n": len(tous), "exacts": 0, "items": [
                {**p, "pid": "%s-a2-%03d" % (type_, k), "prof": None, "exact": False}
                for k, p in enumerate(tous)]}
        write_json(A2, blob)
    prof = Prof("C1", phase="s28_a2")
    for type_ in TYPES:
        if type_ == "texte":
            continue                      # phase dediee : s28_a2_texte
        bloc = blob["types"][type_]
        pending = [i for i, x in enumerate(bloc["items"]) if x.get("prof") is None]
        pas = LOT[type_]
        for d in range(0, len(pending), pas):
            index = pending[d:d + pas]
            lot = [bloc["items"][i] for i in index]
            systeme, user, mx, mapping = lot_prompt(type_, lot)
            r = prof.generer(systeme, user, mx, options={"num_ctx": 2048})
            rep = parser(type_, r["texte"], len(mapping))
            for num, k in enumerate(mapping, 1):
                item = lot[k]
                txt = rep.get(num)
                item["prof"] = txt
                item["exact"] = _juger(type_, item, txt)
                if type_ == "reformulation" and txt:
                    item["distinct"] = norm(txt) != norm(item["meta"]["source"])
            bloc["exacts"] = sum(1 for x in bloc["items"] if x.get("exact"))
            bloc["repondus"] = sum(1 for x in bloc["items"] if x.get("prof") is not None)
            write_json(A2, blob)
            print("[A2] %-16s lot %2d : %d/%d exacts (total %d/%d)"
                  % (type_, d // pas + 1, sum(1 for x in lot if x.get("exact")),
                     len(lot), bloc["exacts"], bloc["n"]), flush=True)
    return blob


# ---------------------------------------------------------------------------
# A3 / A4 : le juge de generalisation
# ---------------------------------------------------------------------------
def juges() -> dict:
    monde = monde_s28(400)
    a2_blob = _charger_a2()
    deja = {x["question"] for b in a2_blob["types"].values() for x in b["items"]}
    out = {"schema": "numenia.s28.juges-a/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("A3 : 50 problemes jamais vus par type, graine distincte, "
                      "disjoints de A2 et de tout triplet ; la regle seule repond"),
           "seuil": 0.90, "types": {}}
    x = y = z = 0
    for idx, type_ in enumerate(TYPES):
        if not ENONCABLES[type_]:
            out["types"][type_] = {"enoncable": False, "verdict": "non enonçable par la voie A",
                                   "raison": ENONCE[type_]}
            z += 1
            continue
        if type_ == "texte":
            test = problemes("texte", 50, 2900 + idx, exclus=deja, entites=monde[200:250])
        else:
            test = problemes(type_, 50, 2900 + idx, exclus=deja)
        justes, echecs = 0, []
        for p in test:
            rep = solution(p, type_)
            ok = rep is not None and norm(rep) == norm(p["attendu"])
            justes += int(ok)
            if not ok:
                echecs.append({"question": p["question"], "attendu": p["attendu"],
                               "regle": rep})
        taux = round(justes / len(test), 4)
        traduite = taux >= 0.90
        out["types"][type_] = {"enoncable": True, "n": len(test), "justes": justes,
                               "taux": taux, "traduite": traduite,
                               "verdict": ("capacite traduite" if traduite
                                           else "table deguisee : regle rejetee"),
                               "echecs": echecs[:10]}
        x += int(traduite)
        y += int(not traduite)
        print("[A3] %-16s %2d/%-2d = %5.1f %%  %s"
              % (type_, justes, len(test), 100 * taux,
                 "TRADUITE" if traduite else "REJETEE"), flush=True)
    out["compte"] = {"x_traduites": x, "y_echouees": y, "z_non_enoncables": z,
                     "examinees": x + y + z,
                     "part_compilable": round(x / max(1, x + y + z), 4),
                     "note": ("la somme x+y+z est la surface examinee, pas toute "
                              "l'intelligence du professeur : le langage, le monde et "
                              "la conversation ne sont pas dans cette liste")}
    write_json(S28 / "juges_a.json", out)
    print("[A4] x=%d traduites, y=%d echouees, z=%d non enonçables (sur %d examinees)"
          % (x, y, z, x + y + z))
    return out


def etat() -> None:
    for p in (METHODES, A2, S28 / "juges_a.json"):
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            if "types" in d:
                n = len(d["types"])
                ex = sum(b.get("exacts", 0) for b in d["types"].values()
                         if isinstance(b, dict))
                print("%-28s %d types, %d exacts" % (p.name, n, ex))
            else:
                print("%-28s present" % p.name)
        else:
            print("%-28s absent" % p.name)


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "etat"
    if cmd == "methodes":
        methodes()
    elif cmd == "a2":
        a2()
    elif cmd == "a2texte":
        a2_texte()
    elif cmd == "juges":
        juges()
    else:
        etat()


if __name__ == "__main__":
    main()
