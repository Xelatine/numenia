#!/usr/bin/env python3
"""S29 phase F3 -- LA RECHERCHE O(1) PAR MOT, ET LA PREUVE QU'ELLE NE CHANGE RIEN.

Le defaut n°8 a une cause mesurable dans le code : `Index.chercher` parcourt les
1 418 triplets pour CHAQUE question, et `retrouver` y ajoute un `norm(question)`
recalcule a chaque tour de boucle. Le cout croit donc avec la longueur de la
phrase, pour un resultat qui ne depend que des mots-cles.

Cette recherche garde exactement les memes regles (classe d'attribut, entite
nommee, score log((n+1)/(1+df)), seuil 3,0) mais :

    * les mots-cles de chaque triplet sont calcules UNE fois, a la construction ;
    * chaque question est normalisee et decoupee UNE fois (cache) ;
    * les candidats viennent des listes inversees mot -> triplets, jamais d'un
      balayage complet : le cout suit le nombre de candidats, pas la longueur.

La validation est une egalite, pas une impression : les 149 reformulations de S26
et 500 questions tirees au hasard doivent rendre EXACTEMENT les memes triplets et
les memes scores que l'ancienne recherche.

    python scripts/lab/s29_recherche.py valider
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s27_oracle import (CLASSES, SEUIL_SENS, STOP, SYN, S27, Index,      # noqa: E402
                        charger, jetons, mots_cles, norm, retrouver)
from s28_triplets import type_de                                       # noqa: E402

LAB = ROOT / "data" / "lab"
S29 = LAB / "s29"
S29.mkdir(parents=True, exist_ok=True)
SORTIE = S29 / "recherche.json"


def _jetons_normes(nq: str) -> list[str]:
    """Les jetons d'une chaine DEJA normalisee : aucune normalisation en plus."""
    return [p for tok in nq.split() for p in tok.split("'") if p]


def _premiere_classe_norme(nq: str) -> str | None:
    for m in _jetons_normes(nq):
        c = SYN.get(m, m)
        if c in CLASSES:
            return c
    return None


class RetrouveurRapide:
    """Meme semantique que `retrouver(Index(...))`, sans balayage complet."""

    def __init__(self, triplets: list[dict]) -> None:
        self.triplets = triplets
        self.n = len(triplets)
        self.mots = [mots_cles(t) for t in triplets]        # calcule UNE fois
        self.postings: dict[str, list[int]] = defaultdict(list)
        for i, s in enumerate(self.mots):
            for m in s:
                self.postings[m].append(i)
        self.poids = {m: math.log((self.n + 1) / (1 + len(v)))
                      for m, v in self.postings.items()}
        # l'entite cherchee est la PREMIERE nommee par un triplet (ordre de la
        # liste), comme dans `retrouver` ; on garde cet ordre.
        vues: dict[str, tuple[int, str]] = {}
        for t in triplets:
            e = (t.get("meta") or {}).get("entite")
            if not e:
                continue
            k = norm(e)
            if k and k not in vues:
                vues[k] = (len(vues), e)
        self.entites = [k for k in vues]
        self.entite_nom = {k: v[1] for k, v in vues.items()}
        self._norm = functools.lru_cache(maxsize=8192)(norm)

    # -- la question, une seule fois -----------------------------------------
    def question(self, q: str) -> tuple[str, set[str]]:
        nq = self._norm(q)
        mots = {SYN.get(m, m) for m in _jetons_normes(nq)
                if len(m) >= 3 and m not in STOP}
        return nq, mots

    def retrouver(self, question: str, exclure: str | None = None):
        nq, q = self.question(question)
        une = _premiere_classe_norme(nq)
        classes = {une} if une else set()
        entite = None
        for k in self.entites:                     # O(entites), jamais O(triplets)
            if k in nq:
                entite = self.entite_nom[k]
                break
        if not classes or not entite:
            return None, 0.0
        # les seuls candidats possibles : ceux qui partagent un mot avec la question
        scores: dict[int, float] = defaultdict(float)
        for m in q:
            p = self.postings.get(m)
            if not p:
                continue
            w = self.poids[m]
            for i in p:
                scores[i] += w
        if not scores:
            return None, 0.0
        best_i, best_s = -1, -1.0
        for i, s in scores.items():
            t = self.triplets[i]
            if exclure is not None and t["id"] == exclure:
                continue
            meta = t.get("meta") or {}
            if classes and meta.get("attribut") not in classes:
                continue
            if entite and norm(meta.get("entite") or "") != norm(entite):
                continue
            if s > best_s or (s == best_s and i < best_i):
                best_i, best_s = i, s
        if best_i < 0:
            return None, 0.0
        t = self.triplets[best_i]
        score = round(best_s, 3)
        if score < SEUIL_SENS:
            return None, score
        return t, score


# ---------------------------------------------------------------------------
# La validation : egalite avec l'ancienne recherche, et les planchers S28
# ---------------------------------------------------------------------------
def _plancher_type() -> dict:
    """>= 3 280/3 280 : la mesure B2 de S28, refaite a l'identique sur son split.

    S28 comptait le type par `type_de` pour sept types, et pour le raisonnement
    par les mots-cles des premisses de la fiche (le schema, jamais la question
    exacte). La mesure est refaite avec la MEME regle, sinon elle ne compare
    rien : 2 960 par `type_de` + 320 de raisonnement = 3 280.
    """
    split = json.loads((LAB / "s28" / "split_b.json").read_text(encoding="utf-8"))
    triplets = json.loads((LAB / "s28" / "triplets.json").read_text(encoding="utf-8"))["triplets"]
    par_id = {t["id"]: t for t in triplets}
    bons, n, par_type = 0, 0, {}
    for type_, bloc in split["types"].items():
        b_type = 0
        for tid in bloc["test"]:
            t = par_id.get(tid)
            if t is None:
                continue
            n += 1
            if type_ == "raisonnement":
                f = norm(t["fiche"])
                b_type += int("tous les" in f or "plus grand que" in f)
            else:
                b_type += int(type_de(t["question"]) == type_)
        par_type[type_] = {"n": len(bloc["test"]), "type_retrouve": b_type}
        bons += b_type
    return {"n": n, "type_retrouve": bons, "taux": round(bons / max(1, n), 4),
            "par_type": par_type, "plancher_s28": "3 280/3 280"}


def _plancher_149() -> dict:
    """>= 142/149 : les reformulations S26, leave-one-out, index de test seul."""
    from s27_oracle import reformulations_s26, _mesure_retrouvaille
    reformes = reformulations_s26()
    vieux = _mesure_retrouvaille(reformes)

    rapide = RetrouveurRapide(reformes)
    meme_fait = 0
    desaccords = []
    for t in reformes:
        a, sa = retrouver(Index(reformes), t["question"], exclure=t["id"])
        b, sb = rapide.retrouver(t["question"], exclure=t["id"])
        if (a["id"] if a else None) != (b["id"] if b else None) or round(sa, 3) != round(sb, 3):
            desaccords.append({"id": t["id"], "vieux": a["id"] if a else None,
                               "rapide": b["id"] if b else None, "score_vieux": sa,
                               "score_rapide": sb})
        fait = (b is not None
                and (b.get("meta") or {}).get("entite") == (t.get("meta") or {}).get("entite")
                and (b.get("meta") or {}).get("attribut") == (t.get("meta") or {}).get("attribut"))
        meme_fait += int(fait)
    n = len(reformes)
    return {"n": n, "meme_fait_rapide": meme_fait,
            "taux_rapide": round(meme_fait / max(1, n), 4),
            "meme_fait_vieux": vieux["meme_fait"],
            "taux_vieux": vieux["taux_meme_fait"],
            "plancher_s27": "142/149",
            "desaccords_vieux_rapide": len(desaccords),
            "exemples_desaccord": desaccords[:5]}


def _egalite_500(triplets: list[dict]) -> dict:
    """500 questions tirees au hasard : meme triplet, meme score, ou desaccord."""
    graine = random.Random(2901)
    questions = [graine.choice(triplets)["question"] for _ in range(500)]
    vieux_index = Index(triplets)
    rapide = RetrouveurRapide(triplets)
    desaccords = []
    for q in questions:
        a, sa = retrouver(vieux_index, q)
        b, sb = rapide.retrouver(q)
        if (a["id"] if a else None) != (b["id"] if b else None) or round(sa, 3) != round(sb, 3):
            desaccords.append({"question": q, "vieux": a["id"] if a else None,
                               "rapide": b["id"] if b else None,
                               "score_vieux": sa, "score_rapide": sb})
    return {"n": len(questions), "desaccords": len(desaccords),
            "exemples": desaccords[:5]}


def _vitesse(triplets: list[dict]) -> dict:
    """Le meme balayage, chronometre, des deux cotes."""
    graine = random.Random(2902)
    questions = [graine.choice(triplets)["question"] for _ in range(200)]
    vieux_index = Index(triplets)
    rapide = RetrouveurRapide(triplets)
    t0 = time.perf_counter()
    for q in questions:
        retrouver(vieux_index, q)
    t_vieux = (time.perf_counter() - t0) / len(questions)
    t0 = time.perf_counter()
    for q in questions:
        rapide.retrouver(q)
    t_rapide = (time.perf_counter() - t0) / len(questions)
    return {"n": len(questions), "ms_vieux": round(t_vieux * 1000, 2),
            "ms_rapide": round(t_rapide * 1000, 3),
            "facteur": round(t_vieux / max(1e-9, t_rapide), 1)}


def valider() -> dict:
    o27 = charger(S27 / "oracle_v2.json")
    triplets = o27["triplets"]
    out = {
        "schema": "numenia.s29.recherche/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("recherche par listes inversees : un mot -> ses triplets, "
                   "intersection des candidats, mots-cles et decoupage caches ; "
                   "meme classe, meme entite, meme score, meme seuil"),
        "algorithme": {
            "construction": "mots_cles(t) une fois par triplet, liste inversee mot -> ids",
            "question": "norm + jetons + SYN une fois par question (cache lru)",
            "candidats": "union des listes inversees des mots de la question",
            "score": "somme de log((n+1)/(1+df)) sur les mots communs, comme avant",
            "cout": "O(mots de la question + candidats), independant de la longueur de la phrase",
        },
        "plancher_type_s28": _plancher_type(),
        "plancher_149": _plancher_149(),
        "egalite_500": _egalite_500(triplets),
        "vitesse_index_s27": _vitesse(triplets),
    }
    ok = (out["plancher_149"]["meme_fait_rapide"] >= 142
          and out["plancher_type_s28"]["type_retrouve"] >= out["plancher_type_s28"]["n"]
          and out["plancher_149"]["desaccords_vieux_rapide"] == 0
          and out["egalite_500"]["desaccords"] == 0)
    out["verdict"] = "egalite tenue et planchers tenus" if ok else "ECHEC : voir les desaccords"
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[F3] type S28 : %d/%d" % (out["plancher_type_s28"]["type_retrouve"],
                                     out["plancher_type_s28"]["n"]))
    print("[F3] 149 reformulations : rapide %d/%d | vieux %d/%d | desaccords %d"
          % (out["plancher_149"]["meme_fait_rapide"], out["plancher_149"]["n"],
             out["plancher_149"]["meme_fait_vieux"], out["plancher_149"]["n"],
             out["plancher_149"]["desaccords_vieux_rapide"]))
    print("[F3] 500 questions : %d desaccord(s)" % out["egalite_500"]["desaccords"])
    print("[F3] vitesse (1 418 triplets) : %.2f ms -> %.3f ms (x%s)"
          % (out["vitesse_index_s27"]["ms_vieux"], out["vitesse_index_s27"]["ms_rapide"],
             out["vitesse_index_s27"]["facteur"]))
    print("[F3] %s" % out["verdict"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="S29 : la recherche O(1) par mot")
    ap.add_argument("cmd", nargs="?", default="valider", choices=["valider"])
    ap.parse_args()
    valider()


if __name__ == "__main__":
    main()
