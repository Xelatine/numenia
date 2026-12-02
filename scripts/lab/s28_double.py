#!/usr/bin/env python3
"""S28 -- LE DOUBLE V3 : QUATRE ORIGINES, JAMAIS CONFONDUES.

    REGLE    une regle compilee calcule (voie A)      -- aucun appel
    TRIPLET  un triplet archive porte la reponse      -- aucun appel
    TETE     les poids d'une tete apprise calculent   -- aucun appel
    RELAIS   le maitre vivant repond                  -- un appel compte
    REFUS    la frontiere du savoir

L'ordre est publie : la regle d'abord (elle est verifiee), puis le triplet
(copie exacte, copie par le sens, copie d'un relais archive), puis la tete si on
la demande, puis le relais vivant. Une reponse ne porte qu'UNE origine.

    python scripts/lab/s28_double.py etat
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s27_double import COMPLEXITE, charger_relais                      # noqa: E402
from s27_oracle import REFUS, S27, Index, charger, norm, retrouver    # noqa: E402
from s28_regles import ENONCABLES, regle_texte                        # noqa: E402
from s28_triplets import resoudre_par_regle, type_de                  # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"


def est_passage(fiche: str) -> bool:
    f = fiche or ""
    return (" a pour capitale " in f) or ("fleuve principal s'appelle" in f) \
        or ("langue officielle du pays est" in f)


class DoubleV3:
    ORIGINES = ("REGLE", "TRIPLET", "TETE", "RELAIS", "REFUS")

    def __init__(self, oracle_s27: dict, triplets_s28: dict | None = None,
                 tete=None, prof=None, live: bool = False,
                 chercheur=None) -> None:
        self.t27 = oracle_s27["triplets"]
        self.t28 = (triplets_s28 or {}).get("triplets", [])
        self.cles27 = {(norm(t["question"]), norm(t["fiche"])): t for t in self.t27}
        self.cles28 = {(norm(t["question"]), norm(t["fiche"])): t for t in self.t28}
        self.index27 = Index(self.t27)
        # S29 : le chemin de la recherche peut etre remplace sans changer la
        # semantique (meme classe, meme entite, meme score) ; l'ancien reste le
        # defaut, donc S28 repond exactement comme avant.
        self.chercheur = chercheur or (lambda q, exclure=None: retrouver(self.index27, q,
                                                                        exclure))
        self.relais = charger_relais()
        self.tete = tete
        self.prof = prof
        self.live = live
        self.usage: Counter = Counter()

    def _r(self, reponse: str, origine: str, route: str, tid: str | None = None,
           score: float | None = None, fiche: bool = False) -> dict:
        self.usage[origine] += 1
        return {"reponse": reponse, "origine": origine, "route": route,
                "triplet_id": tid, "score": score, "fiche_utilisee": fiche}

    def repondre(self, question: str, fiche: str = "", voie: str = "auto",
                 max_tokens: int = 160, systeme: str | None = None,
                 source: str = "double") -> dict:
        q, f = question or "", fiche or ""
        if not norm(q) or "###" in q:
            return self._r(REFUS, "REFUS", "refus-lisible")
        # 1. la tete, si on la demande explicitement (C3 : l'origine s'affiche)
        if voie == "tete" and self.tete is not None and type_de(q) == "addition":
            v = self.tete.calculer(q)
            if v is not None:
                return self._r(v, "TETE", "tete-poids")
        # 2. la regle compilee
        if est_passage(f):
            v = regle_texte(f, q)
            if v:
                return self._r(v, "REGLE", "regle-texte")
        elif not norm(f):
            r = resoudre_par_regle(q)
            if r:
                return self._r(r[1], "REGLE", "regle-" + r[0])
        # 3. le triplet
        cle = (norm(q), norm(f))
        t = self.cles28.get(cle) or self.cles27.get(cle)
        if t is not None:
            return self._r(t["reponse"], "TRIPLET", "copie-exacte", t["id"],
                           None, bool(t["fiche"]))
        complexe = any(m in norm(q).split() for m in COMPLEXITE)
        if not norm(f) and not complexe:
            t, score = self.chercheur(q)
            if t is not None:
                return self._r(t["reponse"], "TRIPLET", "copie-sens", t["id"], score)
        r = self.relais.get(cle)
        if r is not None:
            return self._r(r["reponse"], "TRIPLET", "copie-relais", None, None, bool(f))
        # 4. le maitre vivant
        if self.live and self.prof is not None:
            from s27_double import CONSIGNE_FICHE, CONSIGNE_TEXTE
            from s27_oracle import SYSTEME_LIBRE, SYSTEME_TEXTE
            systeme = systeme or (CONSIGNE_FICHE if norm(f) else SYSTEME_LIBRE)
            if f and systeme in (CONSIGNE_TEXTE, SYSTEME_TEXTE):
                user = "Texte : %s\n\nQuestion : %s\nRéponse :" % (f, q)
            elif f:
                user = "Fiche :\n%s\n\nQuestion : %s\nRéponse :" % (f, q)
            else:
                user = "Question : %s\nRéponse :" % q
            r = self.prof.generer(systeme, user, max_tokens)
            return self._r(r["texte"], "RELAIS", "relais-vivant", None, None, bool(f))
        return self._r(REFUS, "REFUS", "refus-frontiere")


def charger_tout(tete=None, prof=None, live: bool = False) -> DoubleV3:
    o27 = charger(S27 / "oracle_v2.json")
    t28 = charger(S28 / "triplets.json") if (S28 / "triplets.json").exists() else None
    return DoubleV3(o27, t28, tete=tete, prof=prof, live=live)


def etat() -> None:
    o27 = charger(S27 / "oracle_v2.json")
    t28 = charger(S28 / "triplets.json") if (S28 / "triplets.json").exists() else None
    print("[double v3] S27 %d triplets | S28 %d triplets | origines %s"
          % (len(o27["triplets"]), len((t28 or {}).get("triplets", [])),
             ", ".join(DoubleV3.ORIGINES)))
    print("           regles compilees : %s"
          % ", ".join(t for t, v in ENONCABLES.items() if v))


if __name__ == "__main__":
    etat()
