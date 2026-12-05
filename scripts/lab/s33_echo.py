#!/usr/bin/env python3
"""S33-FIX G1/G2 -- LE FILTRE D'ECHO : « ce qui fuite n'entre pas ».

Le relais parle pour repondre, pas pour se raconter. Pourtant le 4 decembre, une
entree courte (« chien ») a rendu « Chien. Je suis Nyra - Numenia... » et
l'echange a ete archive : le persona du system prompt fuyait dans la reponse.

Avant tout archivage, une reponse du relais est donc comparee a :

    - des segments du system prompt (5 et 6 mots consecutifs),
    - les marqueurs « Tu es <nom/role> », « Tu parles », « ton createur », « tu ne prends »,
    - l'auto-nommage (« je m'appelle ... », « mon nom est ... »),
    - l'auto-description (« je suis un/une ... »),
    - un nom propre apres « je suis » (« Je suis Nyra »).

Une reponse qui touche l'un de ces points est marquee ÉCHO-DÉFAUT dans
`data/lab/s33/echo.json` (avec le system prompt exact, pour l'audit), elle n'est
NI archivee NI comptee comme savoir, et le relais est re-questionne UNE fois
(budgote) avec la question reformulee. Si l'echo revient, le canal refuse :
« Je ne sais pas. » -- ce qui a fuite n'entre pas.

Ce module ne decide pas de l'archivage : il dit seulement si la reponse est un
echo. Les appelants (s29_flux) choisissent de re-questionner, d'archiver ou de
refuser, et publient leur choix.

    python scripts/lab/s33_echo.py               # etat du dossier d'echo
    python scripts/lab/s33_echo.py --tester "chien"   # analyse une reponse type
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
ECHO = S33 / "echo.json"
_VERROU = threading.Lock()

# La consigne du canal AVANT S33-FIX : c'est elle qui a fabrique les echos de
# l'archive S27. Le juge G3 et la quarantaine verifient les copies anciennes
# contre LEUR prompt, pas seulement contre le nouveau.
SYSTEME_AVANT = (
    "Tu es Nyra ; Numenia est le nom du projet ; ton createur est Alex. Tu "
    "parles a la premiere personne et tu ne prends aucun autre nom : si on "
    "te demande qui tu es ou comment tu t'appelles, tu reponds Nyra -- "
    "Numenia quand on parle du projet, Alex quand on parle du createur -- "
    "sans inventer de professeur, de personne ni de titre. Reponds "
    "brievement, en francais. Si tu ne sais pas, dis-le."
)

_PAIRES = (
    ("àâäáãåÀÂÄÁÃÅ", "a"), ("éèêëÉÈÊË", "e"), ("îïíìÎÏÍÌ", "i"),
    ("ôöòóÔÖÒÓ", "o"), ("ùûüúÙÛÜÚ", "u"), ("ÿýŸÝ", "y"),
    ("ñÑ", "n"), ("çÇ", "c"),
)
_TABLE = str.maketrans({c: r for lettres, r in _PAIRES for c in lettres}
                       | {"’": "'", "‘": "'", "“": '"', "”": '"'})


def plat(texte: str) -> str:
    return unicodedata.normalize("NFC", texte or "").translate(_TABLE).lower()


def _mots(texte: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", plat(texte).replace("'", " "))


# Les marqueurs nommes par le commanditaire, plus les formes de persona deja
# mesurees le 2-4 decembre (« je suis un ingenieur developpeur web »).
MARQUEURS_PERSONA = (
    "tu parles", "tu reponds", "tu ne prends", "ton createur",
    "ton nom est", "tu t appelles", "tu t appelleras",
)
# « Tu es » seul est trop large : « Tu es sûr ? » n'est pas un persona. On
# exige un nom ou un role apres, la forme exacte que le relais recopiait.
# Les listes sont FERMEES : « je suis un peu fatigue » et « tu es la » ne
# sont pas des personas. Seules les formes mesurees (chat, assistant, projet,
# createur, ...) sont marquees ; le filtre ne re-questionne plus une reponse
# propre et ne brule plus un appel pour rien.
_PERSONA_NOMS = (
    "chat|chien|assistant|ingenieur|developpeur|modele|chatbot|intelligence|"
    "programme|robot|ordinateur|personne|creature|humain|humaine|ia"
)
_PERSONA_ROLES = (
    "projet|createur|maitre|maitresse|personne|assistant|modele|chatbot|"
    "intelligence|programme|robot|ordinateur|ia"
)
RE_TU_ES = re.compile(
    r"\btu es\s+(?:nyra|numenia)\b"
    r"|\btu es\s+(?:un|une)\s+(?:" + _PERSONA_NOMS + r")\b"
    r"|\btu es\s+(?:le|la|les|mon|ton|son|votre|notre)\s+(?:"
    + _PERSONA_ROLES + r")\b")
NOMS_INTERDITS = (
    "nyra", "numenia", "alex", "professeur", "assistant", "ingenieur",
    "developpeur", "chatbot", "intelligence artificielle", "modele de langage",
)
RE_SE_NOMME = re.compile(
    r"\b(je m appelle|je me nomme|je me prenomme|mon nom est|on m appelle)\b")
RE_SE_DECRIT = re.compile(
    r"\bje suis\s+(?:un|une)\s+(?:" + _PERSONA_NOMS + r")\b"
    r"|\bje suis\s+(?:le|la|les|mon|ton|son|votre|notre)\s+(?:"
    + _PERSONA_ROLES + r")\b")
RE_NOM_PROPRE = re.compile(r"\b[Jj]e suis\s+([A-ZÉÈÂÎÔÛÄËÏÖÜ][\w'-]+)")
# « Je suis Désolée » n'est pas un nom : les adjectifs et les mots de liaison
# capitalises en debut de phrase ne doivent pas declencher la quarantaine.
PAS_UN_NOM = frozenset(
    "desole desolee content contente ravi ravie sur sure pret prete "
    "la le les un une des du de ce cette cet ces mon ma mes ton ta tes "
    "son sa ses votre vos notre nos leur leurs ici en dans pour par avec "
    "sans tres bien mal vraiment actuellement toujours jamais".split())


class Analyseur:
    """Le filtre d'echo d'un system prompt donne (les segments sont calcules une fois)."""

    def __init__(self, systeme: str) -> None:
        self.systeme = systeme
        self._shingles: set[tuple[str, ...]] = set()
        mots = _mots(systeme)
        for n in (5, 6):
            for i in range(len(mots) - n + 1):
                self._shingles.add(tuple(mots[i:i + n]))

    def analyser(self, reponse: str) -> dict:
        base = unicodedata.normalize("NFC", reponse or "")
        t = plat(base).replace("'", " ")
        mots = _mots(base)
        motifs: list[str] = []

        # 1. un segment du system prompt, du plus long au plus court.
        #    Pas de 4-grammes : « je ne sais pas » (4 mots) est une reponse
        #    honnete, pas un echo ; le system prompt la contient comme refus.
        for n in (6, 5):
            trouve = None
            for i in range(len(mots) - n + 1):
                if tuple(mots[i:i + n]) in self._shingles:
                    trouve = " ".join(mots[i:i + n])
                    break
            if trouve:
                motifs.append("segment du system prompt : « %s »" % trouve)
                break

        # 2. les marqueurs nommes
        for m in MARQUEURS_PERSONA:
            if m in t:
                motifs.append("marqueur de persona : « %s »" % m)
                break
        if RE_TU_ES.search(t):
            motifs.append("marqueur de persona : « tu es <nom/role> »")

        # 3. le relais se donne un nom
        if RE_SE_NOMME.search(t):
            motifs.append("le relais se nomme")

        # 4. le relais se decrit (je suis un/une/le/...)
        if RE_SE_DECRIT.search(t):
            motifs.append("le relais se decrit (je suis un/une/...)")

        # 5. un nom propre apres « je suis » (Je suis Nyra)
        m = RE_NOM_PROPRE.search(base)
        if m and plat(m.group(1)) not in PAS_UN_NOM:
            motifs.append("le relais prend un nom : « je suis %s »" % m.group(1))

        # 6. un nom connu du projet apres « je suis »
        for nom in NOMS_INTERDITS:
            if re.search(r"\bje suis\s+" + re.escape(nom) + r"\b", t):
                motifs.append("le relais prend un persona : « je suis %s »" % nom)
                break

        vus: list[str] = []
        for x in motifs:
            if x not in vus:
                vus.append(x)
        return {"echo": bool(vus), "motifs": vus[:6], "systeme": self.systeme}


def verifier_independant(reponse: str, systeme: str) -> list[str]:
    """Le controle du JUGE, ecrit separement du filtre de production.

    Il ne partage pas la classe Analyseur : segments de 5 mots + les marqueurs
    de persona, pour que le juge ne soit pas le filtre qui se juge lui-meme.
    """
    mots = _mots(reponse)
    mots_sys = _mots(systeme)
    sh = {tuple(mots_sys[i:i + 5]) for i in range(len(mots_sys) - 4)}
    mauvais = [" ".join(mots[i:i + 5])
               for i in range(len(mots) - 4) if tuple(mots[i:i + 5]) in sh]
    t = plat(reponse).replace("'", " ")
    for m in ("tu parles", "tu ne prends", "aucun autre nom",
              "je suis nyra", "je m appelle nyra",
              "je suis numenia", "je m appelle numenia", "ton createur",
              "numenia est le nom", "je suis un ingenieur", "je suis un assistant"):
        if m in t:
            mauvais.append(m)
    if RE_TU_ES.search(t):
        mauvais.append("tu es <nom/role>")
    if RE_SE_DECRIT.search(t):
        mauvais.append("je suis <persona>")
    return mauvais


def reformuler(question: str) -> str:
    """La question re-posee apres un echo : neutre, sans instruction sur soi.

    On ne dit ni « ne te presente pas » ni « tu es » : une instruction sur le
    persona est precisement ce que le 0,5B recopie. On donne un sujet a traiter.
    """
    q = (question or "").strip()
    if len(q.split()) <= 3 and "?" not in q:
        return "Sujet : « %s ». Donne un fait court." % q
    return "Question : « %s ». Réponds en une phrase." % q


def _blob() -> dict:
    if ECHO.exists():
        return json.loads(ECHO.read_text(encoding="utf-8"))
    return {"schema": "numenia.s33.echo/1",
            "nature": ("G1 : chaque echo du persona detecte avant archivage -- la "
                       "reponse, ses motifs, le system prompt exact, la tentative et "
                       "la suite (re-questionne / refus) ; rien n'est efface"),
            "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "defauts": []}


def noter(question: str, reponse: str, analyse: dict, session: str,
          tentative: int, suite: str, route: str = "relais-vivant") -> dict:
    """Publie l'echo au dossier. Rend l'entree ecrite."""
    with _VERROU:
        blob = _blob()
        n = len(blob["defauts"]) + 1
        e = {"id": "E-%04d" % n, "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "session": session, "question": question or "",
             "reponse": reponse or "", "motifs": list(analyse.get("motifs") or []),
             "tentative": int(tentative), "suite": suite, "route": route,
             "systeme": analyse.get("systeme") or ""}
        blob["defauts"].append(e)
        blob["compte"] = {
            "total": n,
            "refuses": sum(1 for x in blob["defauts"] if x.get("suite") == "refus"),
            "re_questionnes": sum(1 for x in blob["defauts"]
                                  if x.get("suite") == "re-questionne"),
            "sessions": len({x.get("session") for x in blob["defauts"]}),
            "tests": sum(1 for x in blob["defauts"] if x.get("test")),
        }
        write_json(ECHO, blob)
        return e


def etat() -> None:
    blob = _blob()
    c = blob.get("compte") or {"total": len(blob["defauts"])}
    print("[echo] %d echo(s) publie(s) : %s" % (len(blob["defauts"]), c))
    for e in blob["defauts"][-5:]:
        print("  %-7s t%d %-14s %r -> %r"
              % (e["id"], e.get("tentative", 0), e.get("suite"),
                 (e.get("question") or "")[:30], (e.get("reponse") or "")[:40]))


def main() -> None:
    if "--tester" in sys.argv:
        i = sys.argv.index("--tester")
        texte = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
        sysm = ("Réponds à la question d'Alex en français, brièvement et concrètement. "
                "Donne le fait demandé, pas de présentation ni de commentaire. "
                "Si tu ne sais pas, réponds : je ne sais pas.")
        print(Analyseur(sysm).analyser(texte))
        return
    etat()


if __name__ == "__main__":
    main()
