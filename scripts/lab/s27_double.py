#!/usr/bin/env python3
"""S27 phase 2 -- LE DOUBLE V2 : COPIER, RETROUVER, RELAYER, AVOUER.

Le double ne devine jamais. Quatre routes, dans cet ordre, et chacune est
affichee avec sa reponse :

    copie-exacte   la question ET sa fiche sont dans l'oracle gele -> le texte
                   du maitre, mot pour mot, regime « copie »
    copie-sens     la table inversee retrouve un triplet qui porte la meme
                   reponse (leave-one-out verifie) -> regime « copie »
    copie-relais   la question a deja ete relayee au maitre vivant -> regime
                   « copie » (la reponse vient de l'archive, pas d'un appel)
    relais-maitre  question inconnue -> le professeur vivant repond, la reponse
                   est archivee avec son drapeau -> regime « relais-maitre »
    refus          question vide ou illisible -> regime « refus »

R1 -- LE RELAIS. Une question inconnue ne recoit pas une invention : elle recoit
un APPEL, compte a la barriere, dont la reponse est archivee dans
`data/lab/s27/relais.json` (hors oracle gele). Le compteur d'appels est public.

R3 -- LA CROISSANCE. Une batterie fixe de 30 questions inconnues (+3 illisibles)
est mesuree QUATRE fois : 0, 10, 20, 30 copies apprises. Trois sessions
revelent 10 questions chacune (10 appels par session, archives). Une mesure se
fait en dry-run : aucun appel, aucun ajout, on lit seulement ce que le double
saurait repondre.

    python scripts/lab/s27_double.py croissance
    python scripts/lab/s27_double.py etat
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                   # noqa: E402
from s27_oracle import (REFUS, S27, SYSTEME_LIBRE, SYSTEME_TEXTE,     # noqa: E402
                        Index, charger, norm, retrouver)

ORACLE = S27 / "oracle_v2.json"
RELAIS = S27 / "relais.json"
CROISSANCE = S27 / "croissance.json"
SEUIL_SENS = 6.0
CONSIGNE_FICHE = (
    "Tu es un assistant. On te donne la FICHE des faits declares dans la "
    "conversation. Reponds uniquement avec la fiche, sans phrase. Si la fiche ne "
    "contient pas la reponse, reponds exactement : je ne sais pas."
)
CONSIGNE_TEXTE = (
    "Tu reponds a une question en te servant UNIQUEMENT du texte fourni. Recopie "
    "le groupe de mots du texte qui repond, sans phrase. Si le texte ne contient "
    "pas la reponse, reponds exactement : je ne sais pas."
)


def cle(question: str, fiche: str) -> tuple[str, str]:
    return (norm(question), norm(fiche))


def charger_relais(inclure_test: bool = False) -> dict[tuple[str, str], dict]:
    if not RELAIS.exists():
        return {}
    blob = charger(RELAIS)
    # S31 : une entree peut etre REVOQUEE -- une reponse que le monde a cesse
    # de tenir (ici une identite inventee sous une consigne perimee). Elle
    # reste dans l'archive, on ne l'efface pas, mais elle ne repond plus :
    # rejouer un texte revoque serait parler sur un texte efface.
    # S34 : une entree de TEST (marquee par s34_interactions.marquer) n'est pas
    # une reponse de production : le canal ne la sert jamais. Les outils de
    # mesure peuvent demander les tests explicitement (inclure_test=True).
    return {(norm(r["question"]), norm(r["fiche"])): r for r in blob["reponses"]
            if not r.get("revoque") and (inclure_test or not r.get("test"))}


def _relais_blob() -> dict:
    if RELAIS.exists():
        return charger(RELAIS)
    return {"schema": "numenia.s27.relais/1",
            "nature": ("archive croissante des reponses relayees au professeur "
                       "vivant ; HORS oracle gele, chaque entree porte son drapeau"),
            "reponses": []}


def archiver_relais(question: str, fiche: str, reponse: str, route: str,
                    source: str, apres_mesure: bool = False) -> None:
    blob = _relais_blob()
    k = cle(question, fiche)
    blob["reponses"] = [r for r in blob["reponses"]
                        if cle(r["question"], r["fiche"]) != k]
    blob["reponses"].append({
        "question": question, "fiche": fiche, "reponse": reponse, "route": route,
        "source": source, "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "apres_mesure": bool(apres_mesure),
    })
    blob["n"] = len(blob["reponses"])
    blob["appels_relais"] = sum(1 for r in blob["reponses"] if r["route"] == "relais-vivant")
    write_json(RELAIS, blob)


COMPLEXITE = ("pourquoi", "explique", "expliquer", "comment", "raconte", "compare",
              "comparer", "resume", "difference", "differencie", "et")


class DoubleV2:
    """Le traducteur : copie -> sens -> relais -> vivant -> refus."""

    ROUTES = ("copie", "sens", "relais", "vivant", "refus")

    def __init__(self, triplets: list[dict], index: Index | None = None,
                 routes: tuple[str, ...] | None = None, prof=None,
                 journal: list[dict] | None = None) -> None:
        self.triplets = triplets
        self.par_cle = {cle(t["question"], t["fiche"]): t for t in triplets}
        self.index = index if index is not None else Index(triplets)
        self.routes_permises = routes or self.ROUTES
        self.prof = prof
        self.journal = journal if journal is not None else []
        self.relais = charger_relais()
        self.usage: Counter = Counter()

    def _repondre(self, reponse: str, regime: str, route: str,
                  triplet_id: str | None = None, score: float | None = None,
                  fiche_utilisee: bool = False) -> dict:
        self.usage[route] += 1
        return {"reponse": reponse, "regime": regime, "route": route,
                "triplet_id": triplet_id, "score": score,
                "fiche_utilisee": fiche_utilisee}

    def repondre(self, question: str, fiche: str = "", routes: tuple[str, ...] | None = None,
                 max_tokens: int = 48, systeme: str | None = None,
                 source: str = "double") -> dict:
        R = routes or self.routes_permises
        question = question or ""
        fiche = fiche or ""
        if not norm(question) or "###" in question:
            return self._repondre(REFUS, "refus", "refus-lisible")
        if "copie" in R:
            t = self.par_cle.get(cle(question, fiche))
            if t is not None:
                return self._repondre(t["reponse"], "copie", "copie-exacte",
                                      t["id"], None, bool(t["fiche"]))
        # La table ne repond qu'aux questions de FAIT simples. Une question
        # composee (« et ») ou de raisonnement part au relais : copier un fait
        # voisin ne repondrait pas a ce qui est demande.
        complexe = any(m in norm(question).split() for m in COMPLEXITE)
        if "sens" in R and not norm(fiche) and not complexe:
            t, score = retrouver(self.index, question)
            if t is not None:
                return self._repondre(t["reponse"], "copie", "copie-sens",
                                      t["id"], score, False)
        if "relais" in R:
            r = self.relais.get(cle(question, fiche))
            if r is not None:
                return self._repondre(r["reponse"], "copie", "copie-relais",
                                      None, None, bool(fiche))
        if "vivant" in R:
            if self.prof is None:
                return self._repondre("", "relais-maître", "relais-differe",
                                      None, None, bool(fiche))
            systeme = systeme or (CONSIGNE_FICHE if norm(fiche) else SYSTEME_LIBRE)
            if fiche and systeme in (CONSIGNE_TEXTE, SYSTEME_TEXTE):
                user = "Texte : %s\n\nQuestion : %s\nRéponse :" % (fiche, question)
            elif fiche:
                user = "Fiche :\n%s\n\nQuestion : %s\nRéponse :" % (fiche, question)
            else:
                user = "Question : %s\nRéponse :" % question
            r = self.prof.generer(systeme, user, max_tokens)
            self.journal.append({"question": question, "fiche": fiche,
                                 "reponse": r["texte"], "route": "relais-vivant",
                                 "source": source, "secondes": r["secondes"]})
            return self._repondre(r["texte"], "relais-maître", "relais-vivant",
                                  None, None, bool(fiche))
        return self._repondre(REFUS, "refus", "refus-frontiere")


# ---------------------------------------------------------------------------
# R3 -- la croissance par copie
# ---------------------------------------------------------------------------
def _question(attr: str, entite: str) -> str:
    return {"capitale": "Quelle est la capitale de %s ?",
            "fleuve": "Quel est le fleuve principal de %s ?",
            "langue": "Quelle est la langue officielle de %s ?",
            "monnaie": "Quelle est la monnaie de %s ?",
            "population": "Quelle est la population de %s ?"}[attr] % entite


def batterie() -> list[dict]:
    from s26_examen import entites, ATTRIBUTS
    pays = entites(90)[60:90]
    out = []
    for i, e in enumerate(pays):
        attr, libelle, _ = ATTRIBUTS[i % len(ATTRIBUTS)]
        out.append({"id": "B%02d" % i, "question": _question(attr, e["nom"]),
                    "attendu": e["faits"][attr], "entite": e["nom"],
                    "attribut": attr, "illisible": False})
    for j, q in enumerate(("", "###", "zzz qqq")):
        out.append({"id": "B-%d" % j, "question": q, "attendu": REFUS,
                    "entite": None, "attribut": None, "illisible": True})
    return out


def _mesurer(double: DoubleV2, b: list[dict]) -> dict:
    regimes, justes = Counter(), 0
    for item in b:
        r = double.repondre(item["question"], "", routes=("copie", "sens", "relais",
                                                         "refus", "vivant"))
        regimes[r["regime"]] += 1
        if not item["illisible"] and norm(item["attendu"]) in norm(r["reponse"]):
            justes += 1
    return {"regimes": dict(regimes), "justes": justes, "n": len(b)}


def croissance() -> dict:
    from s25_barriere import Prof
    blob = charger(ORACLE)
    b = batterie()
    double = DoubleV2(blob["triplets"], routes=("copie", "sens", "relais", "refus"))
    rows = [{"copies_apprises": 0, **_mesurer(double, b)}]
    prof = Prof("C1", phase="s27_croissance_bis")
    for session in (1, 2, 3):
        for item in b[session * 10 - 10:session * 10]:
            r = prof.generer(SYSTEME_LIBRE, "Question : %s\nRéponse :" % item["question"], 48)
            archiver_relais(item["question"], "", r["texte"], "relais-vivant",
                            "croissance-s%d" % session)
            double.relais[cle(item["question"], "")] = {
                "question": item["question"], "fiche": "", "reponse": r["texte"]}
        rows.append({"copies_apprises": session * 10, **_mesurer(double, b)})
        print("[R3] apres session %d : %s" % (session, rows[-1]["regimes"]), flush=True)
    out = {"schema": "numenia.s27.croissance/1",
           "nature": ("batterie fixe de 30 questions inconnues + 3 illisibles, mesuree "
                      "4 fois ; une session revele 10 questions (10 appels archives)"),
           "batterie": b, "mesures": rows,
           "lecture": ("la copie grandit de 10 en 10 ; le relais-maitre recule ; le "
                       "refus reste la frontiere des questions illisibles")}
    write_json(CROISSANCE, out)
    return out


def etat() -> None:
    for p in (ORACLE, RELAIS, CROISSANCE):
        if p.exists():
            d = charger(p)
            n = d.get("compte", {}).get("total") or d.get("n") or len(d.get("mesures", []))
            print("%-28s %s" % (p.name, n))
        else:
            print("%-28s absent" % p.name)


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "etat"
    if cmd == "croissance":
        croissance()
    else:
        etat()


if __name__ == "__main__":
    main()
