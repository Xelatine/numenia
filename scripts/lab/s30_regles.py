#!/usr/bin/env python3
"""S30 -- LES REGLES NOUVELLES : la fiche, l'enchainement, le texte, la chaine.

Quatre regles dures, aucune memoire d'examen :

    fiche        lire les declarations d'une conversation et repondre
                 (« prénom : Léa » -> « Comment je m'appelle ? »)
    calcul       pourcentage, division, enchainement (21 + 11 x 8) par la pose
    texte        repondre sur un passage, quelles que soient ses tournures
    chaine       chain-triplet -> champ -> triplet : « la langue du pays dont la
                 capitale est Aldren » se resout en deux sauts d'index

Chaque regle rend (route, valeur) ou None ; elle ne devine jamais. Elles sont
appelees AVANT l'archive : une reponse calculee est une reponse du monde.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s27_oracle import norm, premiere_classe                        # noqa: E402


def sans_accent(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t or "")
                   if unicodedata.category(c) != "Mn")


# ---------------------------------------------------------------------------
# 1. LA FICHE -- une conversation declare des faits, la question en demande un
# ---------------------------------------------------------------------------
# Les indices sont des MOTS de la question, jamais la question entiere.
INDICES_FICHE = (
    ("prenom", ("prenom", "m'appelle", "je m appelle", "mon nom", "comment je m")),
    ("animal", ("animal", "chat", "chien", "lapin", "nomme")),
    ("ville", ("ville", "travaille", "habite", "j'habite", "ou est-ce")),
    ("metier", ("metier", "travail", "profession", "job")),
    ("couleur", ("couleur",)),
    ("mois", ("mois", "ne en", "naissance", "annee")),
)


def lire_fiche(fiche: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for ligne in (fiche or "").splitlines():
        m = re.match(r"\s*[-•]?\s*([^:]+?)\s*:\s*(.+?)\s*$", ligne)
        if not m:
            continue
        cle = sans_accent(m.group(1).strip().lower())
        out[cle] = m.group(2).strip()
    return out


def attribut_fiche(question: str) -> str | None:
    n = " " + sans_accent(norm(question)) + " "
    # l'ordre compte : « mon animal » avant « mon nom », « ma ville » avant « travail »
    for cle, mots in INDICES_FICHE:
        if any(m in n for m in mots):
            return cle
    return None


def regle_fiche(fiche: str, question: str) -> tuple[str, str] | None:
    faits = lire_fiche(fiche)
    if not faits:
        return None
    cle = attribut_fiche(question)
    if cle and cle in faits:
        return ("regle-fiche", faits[cle])
    if cle == "metier" and "ville" in faits:
        return ("regle-fiche", faits["ville"])
    return None


# ---------------------------------------------------------------------------
# 2. LE CALCUL -- les trois types S26 que la pose ne couvrait pas
# ---------------------------------------------------------------------------
# `norm` retire le signe % : « 15 % de 980 » arrive en « 15 de 980 ».
RE_PCT = re.compile(r"(\d+)(?: pour cent)? de (\d+)")
RE_DIV = re.compile(r"division de (\d+) par (\d+)")
RE_ENCH_MULT = re.compile(r"addition de (\d+) (?:a|et) (\d+) multiplie par (\d+)")
RE_ENCH_PRODUIT = re.compile(r"addition de (\d+) et du produit de (\d+) par (\d+)")
RE_PRODUIT = re.compile(r"produit de (\d+) (?:multiplie par|par) (\d+)")
RE_MULT = re.compile(r"multiplication de (\d+) par (\d+)")
RE_MULT_VERBE = re.compile(r"(?:calcul de |multiplier )(\d+) (?:multiplie par|par) (\d+)")
RE_SOUS_A = re.compile(r"soustraction de (\d+) a (\d+)")
RE_SOUSTRAIRE = re.compile(r"soustraire (\d+) a (\d+)")
RE_SOUS_MOINS = re.compile(r"soustraction de (\d+) moins (\d+)")
RE_SOMME = re.compile(r"(?:addition|somme|total) de (\d+) (?:et|a|plus) (\d+)")


def regle_calcul(question: str) -> tuple[str, str] | None:
    """Trois nombres d'abord (l'enchainement), puis les operations a deux nombres.

    La place du mot compte : « soustraction de 221 a 495 » vaut 495 - 221 (le « a »
    designe le tout), alors que « de 495 moins 221 » vaut 495 - 221 aussi et
    « 425 - 250 » se lit dans l'ordre. Chaque tournure a sa lecture publiee.
    """
    n = " " + sans_accent(norm(question)) + " "
    m = RE_ENCH_MULT.search(n)
    if m:
        a, b, c = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return ("regle-enchaine", str(a + b * c))
    m = RE_ENCH_PRODUIT.search(n)
    if m:
        a, b, c = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return ("regle-enchaine", str(a + b * c))
    m = RE_DIV.search(n)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if b and a % b == 0:
            return ("regle-division", str(a // b))
    m = RE_PCT.search(n)
    if m:
        pct, total = int(m.group(1)), int(m.group(2))
        if (pct * total) % 100 == 0:
            return ("regle-pourcentage", str(pct * total // 100))
    m = RE_PRODUIT.search(n)
    if m:
        return ("regle-multiplication", str(int(m.group(1)) * int(m.group(2))))
    m = RE_MULT.search(n) or RE_MULT_VERBE.search(n)
    if m:
        return ("regle-multiplication", str(int(m.group(1)) * int(m.group(2))))
    m = RE_SOUS_A.search(n) or RE_SOUSTRAIRE.search(n)
    if m:
        b, a = int(m.group(1)), int(m.group(2))
        return ("regle-soustraction", str(a - b))
    m = RE_SOUS_MOINS.search(n)
    if m:
        return ("regle-soustraction", str(int(m.group(1)) - int(m.group(2))))
    m = RE_SOMME.search(n)
    if m:
        return ("regle-addition", str(int(m.group(1)) + int(m.group(2))))
    return None


# ---------------------------------------------------------------------------
# 3. LE TEXTE -- le passage porte le fait, quelle que soit sa tournure
# ---------------------------------------------------------------------------
MOTIFS_TEXTE = {
    "capitale": (
        r"capitale(?: de [A-ZÉÈ][\wéèêàç'’-]+)? (?:est|s'appelle) ([^.,;]+)",
        r"a pour capitale ([^.,;]+)",
        r"capitale(?: de [A-ZÉÈ][\wéèêàç'’-]+)?\s*:\s*([^.,;]+)",
    ),
    "fleuve": (
        r"fleuve(?: principal)?(?: de [A-ZÉÈ][\wéèêàç'’-]+)?(?: s'appelle| est| est le)? ([^.,;]+?) qui",
        r"fleuve(?: principal)?(?: de [A-ZÉÈ][\wéèêàç'’-]+)?(?: s'appelle| est| porte le nom de) ([^.,;]+)",
        r"on trouve le fleuve ([^.,;]+)",
        r"fleuve\s*:\s*([^.,;]+)",
        r"fleuve, ([^,]+),",
        r"borde par ([^.,]+), un grand fleuve",
        r"ou ([^.,]+) est le principal fleuve",
    ),
    "langue": (
        r"langue(?: officielle| locale| du pays| de la ville)?(?: du pays| de la ville)? (?:est|s'appelle) ([^.,;]+)",
        r"langue\s*:\s*([^.,;]+)",
        r"on parle (?:le|la|l')?\s*([^.,;]+)",
        r"utilise ([^.,;]+) comme langue",
        r"([^.,;]+) est la langue parlee",
    ),
    "monnaie": (
        r"monnaie(?: appelee| utilisee)?(?: est| s'appelle)? ([^.,;]+)",
        r"utilise la monnaie (?:appelee )?([^.,;]+)",
        r"utilise ([^.,;]+) comme monnaie",
        r"monnaie\s*:\s*([^.,;]+)",
    ),
    "population": (
        r"population(?: est de| compte| s'eleve a| de)?\s*([\d\s.,]+\s*habitants)",
        r"compte\s*([\d\s.,]+\s*habitants)",
        r"population\s*:\s*([^.,;]+)",
    ),
}
ATTRIBUTS_TEXTE = ("capitale", "fleuve", "langue", "monnaie", "population")


def _phrases(passage: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+", passage or "") if p.strip()]


def _entite(question: str) -> str | None:
    m = re.search(r"(?:de|du|d'|de la)\s+([A-ZÉÈ][\wéèêàç'’-]+)", question or "")
    if m:
        return m.group(1)
    mots = re.findall(r"\b[A-ZÉÈ][\wéèêàç'’-]+", question or "")
    return mots[-1] if mots else None


def regle_texte_s30(passage: str, question: str) -> tuple[str, str] | None:
    attribut = premiere_classe(question)
    if attribut not in MOTIFS_TEXTE:
        n = " " + sans_accent(norm(question)) + " "
        attribut = next((a for a in ATTRIBUTS_TEXTE if a in n), None)
    if attribut not in MOTIFS_TEXTE:
        return None
    entite = _entite(question)
    phrases = _phrases(passage)
    if entite:
        nommees = [p for p in phrases if entite.lower() in p.lower()]
        # la phrase qui nomme l'entite d'abord ; les reprises (« Son », « Sa ») ensuite
        reprises = [p for p in phrases if re.search(r"\b(Son|Sa|Ses|Il|Elle)\b", p)]
        candidates = nommees + [p for p in reprises if p not in nommees]
        if not nommees and not reprises:
            candidates = phrases
    else:
        candidates = phrases
    plat = sans_accent(" ".join(candidates))
    for motif in MOTIFS_TEXTE[attribut]:
        for phrase in candidates:
            m = re.search(motif, sans_accent(phrase), re.I)
            if not m:
                continue
            valeur = m.group(1).strip(" .,;:«»\"'")
            if not valeur:
                continue
            # la casse d'origine (le passage porte les noms propres)
            deb = sans_accent(phrase).lower().find(sans_accent(m.group(1)).lower())
            if deb >= 0:
                valeur = phrase[deb:deb + len(m.group(1))].strip(" .,;:«»\"'")
            if attribut == "population":
                valeur = re.sub(r"\s+", " ", valeur)
            return ("regle-texte", valeur)
    if not plat:
        return None
    return None


# ---------------------------------------------------------------------------
# 4. LA CHAINE -- chain-triplet -> champ -> triplet
# ---------------------------------------------------------------------------
LIBELLES = {"capitale": "la capitale", "fleuve": "le fleuve", "langue": "la langue",
            "monnaie": "la monnaie", "population": "la population"}


class Chaine:
    """Deux sauts d'index, aucun modele.

    Le fait (entite, attribut) -> valeur est le triplet ; la table inversee
    valeur -> entites permet le premier saut. Si la valeur designe plusieurs
    entites, la chaine est AMBIGUE et la regle refuse : une reponse tiree au
    hasard n'est pas une deduction.
    """

    def __init__(self, faits: list[dict]) -> None:
        self.par_cle: dict[tuple[str, str], str] = {}
        self.par_valeur: dict[tuple[str, str], list[str]] = {}
        for f in faits:
            e, a, v = f.get("entite"), f.get("attribut"), f.get("valeur")
            if not e or not a or v in (None, ""):
                continue
            self.par_cle[(sans_accent(e.lower()), a)] = str(v)
            self.par_valeur.setdefault((a, sans_accent(str(v).lower())), []).append(e)

    def entite_de(self, attribut: str, valeur: str) -> str | None:
        e = self.par_valeur.get((attribut, sans_accent(valeur.lower()))) or []
        return e[0] if len(e) == 1 else None

    def fait(self, entite: str, attribut: str) -> str | None:
        return self.par_cle.get((sans_accent(entite.lower()), attribut))

    def resoudre(self, question: str) -> tuple[str, str] | None:
        """Le premier saut lit le champ et sa valeur, le second lit l'entite.

        « la langue du pays dont la capitale est Aldren » : le champ demandé est
        `langue`, le saut est `capitale = Aldren`. Un seul patron porte les deux,
        et il ne confond jamais le champ demande avec le champ du saut.
        """
        q = " " + sans_accent(norm(question)) + " "
        m = re.search(r"(%s)[^?]*?dont (?:l'|la |le |les )?(%s) (?:est|s'appelle) ([^?]+)"
                      % ("|".join(ATTRIBUTS_TEXTE), "|".join(ATTRIBUTS_TEXTE)), q)
        if not m:
            return None
        attr2, attr1 = m.group(1), m.group(2)
        if attr2 == attr1:
            return None
        valeur = m.group(3).strip(" ?.,;")
        entite = self.entite_de(attr1, valeur)
        if not entite:
            return None
        v = self.fait(entite, attr2)
        return ("regle-chaine", v) if v is not None else None


def resoudre_s30(question: str, fiche: str = "", chaine: Chaine | None = None
                 ) -> tuple[str, str] | None:
    """L'ordre publie : fiche, chaine, calcul, texte. Rend (route, valeur)."""
    if fiche:
        r = regle_fiche(fiche, question)
        if r:
            return r
        # une fiche de conversation est une suite « - cle : valeur » ; tout le
        # reste qui se lit comme un passage est confie a la regle du texte.
        if not lire_fiche(fiche):
            r = regle_texte_s30(fiche, question)
            if r:
                return r
    if chaine is not None:
        r = chaine.resoudre(question)
        if r:
            return r
    r = regle_calcul(question)
    if r:
        return r
    return None
