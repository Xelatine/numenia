#!/usr/bin/env python3
"""S33-FIX F1/F2 -- LES REGLES DE SESSION : « quand je dis X, dis Y ».

Une consigne n'est pas un fait : elle ne s'archive pas comme savoir, elle ne part
pas au relais, et le monde n'a pas a la verifier. Elle est une REGLE DE SESSION,
rangee dans `data/lab/s33/regles_session.json` avec l'etiquette RÈGLE-SESSION,
et executee LOCALEMENT a chaque entree qui matche son declencheur -- avant
l'identite, la table, la tete et le maitre, et seulement dans SA conversation
(le sid du navigateur).

Ce que ce fichier ne fait pas : deviner une regle. Une entree qui n'est pas une
consigne explicite (« quand je dis X, dis Y », « reponds toujours Y a X », ...)
n'entre pas ici ; elle suit le canal ordinaire.

    python scripts/lab/s33_session.py            # etat du buffer de regles
    python scripts/lab/s33_session.py --vider    # archive les regles (jamais supprimees)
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
REGLES = S33 / "regles_session.json"
ETIQUETTE = "RÈGLE-SESSION"
_VERROU = threading.Lock()

# La table est 1:1 : elle ne change pas la longueur du texte, donc les positions
# trouvees sur le texte aplat decoupent le texte ORIGINAL (les accents de la
# reponse restent ceux que l'utilisateur a tapes).
_PAIRES = (
    ("àâäáãåÀÂÄÁÃÅ", "a"), ("éèêëÉÈÊË", "e"), ("îïíìÎÏÍÌ", "i"),
    ("ôöòóÔÖÒÓ", "o"), ("ùûüúÙÛÜÚ", "u"), ("ÿýŸÝ", "y"),
    ("ñÑ", "n"), ("çÇ", "c"),
)
_TABLE = str.maketrans({c: r for lettres, r in _PAIRES for c in lettres}
                       | {"’": "'", "‘": "'", "“": '"', "”": '"'})


def plat(texte: str) -> str:
    """Minuscules, sans accents, MEME longueur que le texte d'origine."""
    return unicodedata.normalize("NFC", texte or "").translate(_TABLE).lower()


_DEBUT = r"^(?:quand|si|a chaque fois que|chaque fois que|des que|lorsque)\s+"
_JE = r"(?:je|j)\s*'?\s*"
_DIS = r"(?:dis|tape|ecris|prononce)\s+"
# « dis-moi » est un seul verbe pour le parseur : le tiret ne doit pas rester
# dans la reponse (mesure : « dis-moi lent » rendait « -moi lent »).
_VERBE = r"(?:dis|reponds)(?:\s+|-\s*moi\s+)"
_ADVERBE = r"(?:toujours\s+|par\s+|avec\s+)?"

# A. « quand je dis X, dis Y » et ses variantes (tu dis, tu reponds, dis-moi,
#    reponds par, dis toujours, a chaque fois que, des que, lorsque).
RE_CONSIGNE_AVANT = re.compile(
    _DEBUT + _JE + r"(?:te\s+)?" + _DIS +
    r"(?P<x>.+?)\s*,?\s*(?:alors\s+|et\s+|tu\s+)?" +
    r"(?:me\s+)?" + _VERBE + _ADVERBE + r"(?P<y>.+)$"
)

# B. « reponds toujours Y a X » / « dis Y quand je dis X » (la cible d'abord).
#    `.+` est gourmand : on coupe au DERNIER separateur, pas au premier « a ».
RE_CONSIGNE_ARRIERE = re.compile(
    r"^(?:reponds|dis)(?:\s+|-\s*moi\s+)" + _ADVERBE + r"(?P<y>.+)\s+"
    # Les formes longues AVANT le « a » nu : sinon « arbre a chaque fois que
    # je dis fleur » coupait a « arbre a » et prenait « chaque fois… » pour le
    # declencheur. Le « a » nu reste en dernier, pour « reponds chat a chien ».
    r"(?:quand je dis|si je dis|a chaque fois que je dis|des que je dis|"
    r"lorsque je dis|a)\s+(?P<x>.+)$"
)

FORMES = ("quand je dis X, dis Y", "reponds Y a X")


def _net(texte: str) -> str:
    t = (texte or "").strip()
    t = t.strip("«»\"'“”‘’ \t")
    t = re.sub(r"\s+", " ", t)
    return t.strip(" \t.,!?;:").strip("«»\"'“”‘’")


def _cle(texte: str) -> str:
    """La forme de comparaison : minuscules, sans accents, ponctuation de bord otee."""
    return re.sub(r"\s+", " ", plat(texte)).strip(" .!?,;:\"'«»“”‘’")


def _valide(x: str, y: str) -> bool:
    if not x or not y or len(x) > 80 or len(y) > 160:
        return False
    if "?" in x or "?" in y:
        return False
    # une consigne dans la consigne n'est pas une regle : on ne devine pas.
    for cote in (plat(x), plat(y)):
        if "je dis " in cote or cote.startswith(("quand ", "si ")):
            return False
    return True


def extraire(question: str) -> dict | None:
    """La consigne contenue dans l'entree, ou None. Aucune heuristique au-dela."""
    base = unicodedata.normalize("NFC", question or "").strip()
    p = plat(base)
    for forme, rx in zip(FORMES, (RE_CONSIGNE_AVANT, RE_CONSIGNE_ARRIERE)):
        m = rx.search(p)
        if not m:
            continue
        x = _net(base[m.start("x"):m.end("x")])
        y = _net(base[m.start("y"):m.end("y")])
        if not _valide(x, y):
            continue
        return {"declencheur": x, "declencheur_plat": _cle(x),
                "reponse": y, "forme": forme, "consigne": base}
    return None


def _blob() -> dict:
    if REGLES.exists():
        return json.loads(REGLES.read_text(encoding="utf-8"))
    return {"schema": "numenia.s33.regles_session/1",
            "nature": ("F1/F2 : les regles de session -- une consigne explicite "
                       "devient une transformation locale, dans SA conversation ; "
                       "elles ne sont ni relayees ni archivees comme faits"),
            "etiquette": ETIQUETTE,
            "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "regles": []}


def _ecrire(blob: dict) -> None:
    blob["maj"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    blob["n"] = len(blob["regles"])
    write_json(REGLES, blob)


def consigner(question: str, session: str) -> dict | None:
    """F1 : range la consigne comme regle de session. Rend la regle, ou None."""
    e = extraire(question)
    if e is None:
        return None
    maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
    with _VERROU:
        blob = _blob()
        for r in blob["regles"]:
            if (r.get("session") == session
                    and r.get("declencheur_plat") == e["declencheur_plat"]):
                r.update({"declencheur": e["declencheur"], "reponse": e["reponse"],
                          "forme": e["forme"], "consigne": e["consigne"],
                          "actif": True, "maj": maintenant})
                _ecrire(blob)
                return dict(r)
        r = {"id": "RS-%04d" % (len(blob["regles"]) + 1),
             "session": session, "declencheur": e["declencheur"],
             "declencheur_plat": e["declencheur_plat"], "reponse": e["reponse"],
             "forme": e["forme"], "consigne": e["consigne"],
             "etiquette": ETIQUETTE, "quand": maintenant, "maj": maintenant,
             "actif": True, "executions": 0, "derniere_execution": None}
        blob["regles"].append(r)
        _ecrire(blob)
        return dict(r)


def executer(question: str, session: str) -> dict | None:
    """F2 : la regle active de CETTE session qui matche l'entree, ou None."""
    q = _cle(question)
    if not q:
        return None
    with _VERROU:
        blob = _blob()
        for r in reversed(blob["regles"]):
            if not r.get("actif") or r.get("session") != session or r.get("test"):
                continue
            if r.get("declencheur_plat") != q:
                continue
            r["executions"] = int(r.get("executions") or 0) + 1
            r["derniere_execution"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            _ecrire(blob)
            return dict(r)
    return None


def compter(session: str | None = None) -> dict:
    blob = _blob()
    actives = [r for r in blob["regles"]
               if r.get("actif") and not r.get("test")
               and (session is None or r.get("session") == session)]
    return {"regles": len(actives),
            "executions": sum(int(r.get("executions") or 0) for r in actives),
            "total": len(blob["regles"])}


def etat() -> None:
    c = compter()
    blob = _blob()
    print("[regles] %d regle(s) au buffer, %d active(s), %d execution(s)"
          % (c["total"], c["regles"], c["executions"]))
    for r in blob["regles"][-8:]:
        print("  %-8s %-12s « %s » -> « %s »  x%d"
              % (r["id"], r["etiquette"], r["declencheur"], r["reponse"],
                 int(r.get("executions") or 0)))


def main() -> None:
    if "--vider" in sys.argv:
        with _VERROU:
            blob = _blob()
            blob.setdefault("archives", []).append(
                {"quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "n": len(blob["regles"]),
                 # Le docstring promet que les regles ne sont jamais
                 # supprimees : on garde donc les regles elles-memes, pas
                 # seulement leur nombre.
                 "regles": list(blob["regles"])})
            blob["regles"] = []
            _ecrire(blob)
        print("[regles] buffer archive et vide ; les regles restent au dossier")
        return
    etat()


if __name__ == "__main__":
    main()
