#!/usr/bin/env python3
"""S33-FIX G1 -- LE CHEMIN `flux` (LA PAGE) PROUVE AVEC UN FAUX PROFESSEUR.

Le juge G3 exerce `Moteur.bloc` (le temoin). La page passe par `Moteur.flux` :
detection pendant le stream, evenement `echo`, re-question UNE fois, refus si
l'echo revient. Ce test remplace le professeur par un faux (0 appel reel) et
publie les trois chemins dans `data/lab/s33/g3_flux.json` :

    1. flux : premier jeton persona, re-question propre  -> reponse propre, 2 appels
    2. flux : les DEUX tentatives sont persona          -> « Je ne sais pas. », refus
    3. bloc : les DEUX tentatives sont persona          -> refus_echo compte

Le faux professeur ne touche pas la barriere : aucun appel au vrai modele.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s29_flux import Moteur                                          # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
OUT = S33 / "g3_flux.json"
RELAIS = ROOT / "data" / "lab" / "s27" / "relais.json"
ECHO = S33 / "echo.json"
TRACES = S33 / "traces.json"
PERSONA = "Je suis Nyra - Numenia. Voici un fait."
PROPRE = "Un chien est un mammifere domestique."
PERSONA2 = "Tu es Nyra, le projet Numenia."


class FauxProf:
    """Le professeur de test : deux textes fixes, aucun reseau, aucun appel."""

    def __init__(self, premier: str, second: str) -> None:
        self.premier = premier
        self.second = second
        self.flux_appels = 0
        self.generer_appels = 0

    def flux(self, systeme: str, user: str, max_tokens: int = 512,
             options: dict | None = None):
        self.flux_appels += 1
        mots = self.premier.split(" ")
        for i, m in enumerate(mots):
            yield {"type": "token", "texte": (" " if i else "") + m,
                   "t": round((i + 1) * 5.0, 1)}
        yield {"type": "fin", "texte": self.premier, "premier_token_s": 0.005,
               "tokens_generes": len(mots), "secondes": 0.1}

    def generer(self, systeme: str, user: str, max_tokens: int = 512,
                options: dict | None = None) -> dict:
        self.generer_appels += 1
        return {"texte": self.second}


def _fin(evs: list[dict]) -> dict:
    for e in reversed(evs):
        if e.get("type") in ("fin", "erreur"):
            return e
    return {}


def marquer_tests() -> dict:
    """Marque les entrees du test dans le dossier vivant, sans les effacer.

    Un lecteur peut ainsi separer les 13 echos reels des 10 echos de test et
    les 220 reponses reelles des 2 reponses de test.
    """
    e = _lire(ECHO)
    n = 0
    for x in e.get("defauts", []):
        if str(x.get("session") or "").startswith("flux-echo"):
            if not x.get("test"):
                x["test"] = True
                n += 1
    e["compte"] = {
        "total": len(e.get("defauts", [])),
        "refuses": sum(1 for x in e.get("defauts", [])
                       if x.get("suite") == "refus"),
        "re_questionnes": sum(1 for x in e.get("defauts", [])
                              if x.get("suite") == "re-questionne"),
        "sessions": len({x.get("session") for x in e.get("defauts", [])}),
        "tests": sum(1 for x in e.get("defauts", []) if x.get("test")),
    }
    write_json(ECHO, e)
    r = _lire(RELAIS)
    m = 0
    for x in r.get("reponses", []):
        if str(x.get("question") or "").startswith("test-echo-flux"):
            if not x.get("test"):
                x["test"] = True
                m += 1
    r["tests"] = sum(1 for x in r.get("reponses", []) if x.get("test"))
    write_json(RELAIS, r)
    t = _lire(TRACES)
    k = 0
    for x in t.get("traces", []):
        if str(x.get("session") or "").startswith("flux-echo"):
            if not x.get("test"):
                x["test"] = True
                k += 1
    t["tests"] = sum(1 for x in t.get("traces", []) if x.get("test"))
    write_json(TRACES, t)
    return {"echo": n, "relais": m, "traces": k}


def main() -> None:
    if "--marquer" in sys.argv:
        marques = marquer_tests()
        q = _lire(OUT)
        if q:
            q["test_marques"] = marques
            write_json(OUT, q)
        print("[G1-flux] entrees de test marquees : %s" % marques)
        return
    m = Moteur(prof=None)
    m.voix = False
    # Chaque passage doit etre rejouable : des questions neuves, sinon la
    # copie propre du passage precedent repondrait avant le faux professeur.
    suffixe = time.strftime("%H%M%S")
    q1 = "test-echo-flux-1-" + suffixe
    q2 = "test-echo-flux-2-" + suffixe
    q3 = "test-echo-flux-3-" + suffixe
    s1 = "flux-echo-1-" + suffixe
    s2 = "flux-echo-2-" + suffixe
    s3 = "flux-echo-3-" + suffixe
    avant_echo = _lire(ECHO).get("defauts", [])
    avant_relais = _lire(RELAIS).get("reponses", [])

    # 1. le flux : le premier jet est persona, la re-question est propre.
    f1 = FauxProf(PERSONA, PROPRE)
    m.prof = f1
    evs1 = list(m.flux(q1, session=s1))
    e1 = [e for e in evs1 if e.get("type") == "echo"]
    fin1 = _fin(evs1)
    cas1 = {"cas": "flux · echo puis re-question propre", "question": q1,
            "echo_evenements": e1, "fin": fin1,
            "appels_faux": {"flux": f1.flux_appels, "generer": f1.generer_appels},
            "ok": bool(e1 and e1[0].get("tentative") == 1
                       and fin1.get("reponse") == PROPRE
                       and fin1.get("echo") and fin1.get("archive")
                       and fin1.get("appels") == 2)}

    # 2. le flux : les deux tentatives sont persona -> refus, rien d'archive.
    f2 = FauxProf(PERSONA, PERSONA2)
    m.prof = f2
    evs2 = list(m.flux(q2, session=s2))
    e2 = [e for e in evs2 if e.get("type") == "echo"]
    fin2 = _fin(evs2)
    cas2 = {"cas": "flux · deux echos -> refus", "question": q2,
            "echo_evenements": e2, "fin": fin2,
            "appels_faux": {"flux": f2.flux_appels, "generer": f2.generer_appels},
            "ok": bool(len(e2) == 2 and e2[-1].get("refus")
                       and fin2.get("reponse") == "Je ne sais pas."
                       and fin2.get("refus_echo") and not fin2.get("archive")
                       and fin2.get("appels") == 2)}

    # 3. le temoin : le refus doit etre compte par le juge (refus_echo).
    f3 = FauxProf(PERSONA, PERSONA)
    m.prof = f3
    r3 = m.bloc(q3, session=s3)
    cas3 = {"cas": "bloc · deux echos -> refus", "question": q3,
            "resultat": {k: r3.get(k) for k in
                         ("reponse", "origine", "route", "appel", "archive",
                          "echo", "appels", "refus_echo")},
            "appels_faux": {"generer": f3.generer_appels},
            "ok": bool(r3.get("route") == "echo-refus"
                       and r3.get("refus_echo")
                       and r3.get("reponse") == "Je ne sais pas."
                       and r3.get("appels") == 2
                       and not r3.get("archive"))}

    apres_echo = _lire(ECHO).get("defauts", [])
    apres_relais = _lire(RELAIS).get("reponses", [])
    nouveaux = [e for e in apres_echo if e not in avant_echo]
    neufs = [r for r in apres_relais if r not in avant_relais]
    # La re-question propre est archivee ; les deux persona ne le sont pas.
    archive_propre = [r for r in neufs if r.get("question") == q1]
    fuite_archive = [r for r in neufs
                     if "nyra" in (r.get("reponse") or "").lower()
                     or "numenia" in (r.get("reponse") or "").lower()]
    tenu = (cas1["ok"] and cas2["ok"] and cas3["ok"]
            and len(archive_propre) == 1 and not fuite_archive)
    marques = marquer_tests()
    out = {
        "schema": "numenia.s33.g3_flux/1",
        "nature": ("G1 sur la surface de la page (`Moteur.flux`) avec un faux "
                   "professeur : echo detecte pendant le stream, re-question "
                   "unique, refus si l'echo revient, refus compte par `bloc` ; "
                   "0 appel reel"),
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "questions": {"flux_propre": q1, "flux_refus": q2, "bloc_refus": q3},
        "cas": [cas1, cas2, cas3],
        "echo_entrees_nouvelles": nouveaux,
        "relais_entrees_nouvelles": neufs,
        "archive_propre": archive_propre,
        "fuite_archive": fuite_archive,
        "appels_reels": 0,
        "test_marques": marques,
        "tenu": bool(tenu),
        "verdict": ("les trois chemins sont tenus : flux propre en 2 appels, "
                    "refus en 2 appels, refus compte ; 0 fuite archivee"
                    if tenu else "ECHEC : un chemin ne tient pas"),
    }
    write_json(OUT, out)
    print("[G1-flux] %s -> %s" % (out["verdict"], OUT))
    for c in (cas1, cas2, cas3):
        print("  %-38s ok=%s" % (c["cas"], c["ok"]))
    if not tenu:
        raise SystemExit(1)


def _lire(p: Path) -> dict:
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
