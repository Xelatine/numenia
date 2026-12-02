#!/usr/bin/env python3
"""S30 H1 -- LE MONDE VERIFIE AVANT QUE LA COPIE N'ENTRE.

Une erreur archivee est une dette qui ment a chaque lecture : V0606 disait 598
pour 232 + 266. Le monde sait calculer ; il ne lui demande rien au maitre.

Trois gestes, dans cet ordre :

1. `verite` : pour un triplet a META VERIFIABLE (a, b, attendu, type), le monde
   recalcule le resultat sans modele ;
2. `affirme` : ce que la reponse AFFIRME (le dernier nombre qu'elle pose) ;
3. `balayer` : tous les triplets verifiables du projet (S27, S28) sont compares,
   les erreurs sont LISTEES, CORRIGEES (l'ancien texte reste au dossier) et
   re-verifiees ; le compte x erreurs / y corrigees / 0 restante est publie.

`avant_archivage` est la PORTE : tout texte qui entre est recalcule d'abord. Un
appel qui rend un resultat faux n'entre pas tel quel dans l'archive.

    python scripts/lab/s30_verite.py            # balayage + corrections
    python scripts/lab/s30_verite.py --blanc    # montre, n'ecrit rien
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402

S27 = ROOT / "data" / "lab" / "s27"
S28 = ROOT / "data" / "lab" / "s28"
S30 = ROOT / "data" / "lab" / "s30"
S30.mkdir(parents=True, exist_ok=True)
BALAYAGE = S30 / "balayage.json"
ORACLE27 = S27 / "oracle_v2.json"
TRIPLETS28 = S28 / "triplets.json"
RELAIS27 = S27 / "relais.json"


def nombres(texte: str) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", (texte or "").replace(" ", ""))] or \
           [int(x) for x in re.findall(r"\d+", texte or "")]


def affirme(texte: str) -> int | None:
    """Le nombre que la reponse POSE, pas ceux qu'elle traverse.

    Une reponse pose son resultat en dernier (« ... ce qui donne 101. Puis ...
    donc 167 ») ; les nombres intermediaires ne sont pas le resultat. Un texte
    coupe avant sa conclusion affirme donc son dernier nombre -- et c'est
    exactement ce que le juge doit voir.
    """
    n = nombres(texte)
    return n[-1] if n else None


def _type_operation(t: dict) -> str | None:
    ty = (t.get("type") or "").lower()
    q = (t.get("question") or "").lower()
    if "addition" in ty or "addition" in q or "somme de" in q:
        return "addition"
    if "soustraction" in ty or "soustraction" in q or "soustraire" in q:
        return "soustraction"
    if "multiplication" in ty or "multiplication" in q or "produit de" in q:
        return "multiplication"
    return None


def verite(t: dict) -> int | None:
    """Le resultat du MONDE pour un triplet a meta verifiable, sinon None."""
    m = t.get("meta") or {}
    if "a" in m and "b" in m:
        a, b = int(m["a"]), int(m["b"])
        op = _type_operation(t)
        if op == "addition":
            return a + b
        if op == "soustraction":
            return a - b
        if op == "multiplication":
            return a * b
    if (t.get("type") or "") == "maths" and "attendu" in m:
        try:
            return int(str(m["attendu"]).strip())
        except ValueError:
            return None
    return None


def verifier(t: dict) -> dict:
    v = verite(t)
    if v is None:
        return {"verifiable": False}
    a = affirme(t.get("reponse") or "")
    # Un refus n'est pas un mensonge : « je ne sais pas » ne contredit rien. Il
    # est compte a part et n'est JAMAIS reecrit -- le balayage corrige les
    # resultats faux, il n'invente pas de reponses a la place d'un refus.
    refus = a is None
    return {"verifiable": True, "attendu": v, "affirme": a,
            "ok": (a is not None and a == v), "refus": refus,
            "motif": ("refus : aucun nombre pose" if refus else
                      (None if a == v else "resultat faux"))}


def canonique(t: dict, v: int) -> str:
    q = (t.get("question") or "").rstrip()
    return "Le résultat de « %s » est %d." % (q, v)


def corriger(t: dict, v: int, maintenant: str) -> bool:
    avant = t.get("reponse") or ""
    apres = canonique(t, v)
    if avant == apres:
        return False
    t.setdefault("correction", {})
    if not t["correction"]:
        t["correction"] = {"par": "monde", "quand": maintenant,
                           "regle": "le resultat est recalcule depuis meta (a, b, attendu) ; "
                                    "l'ancien texte reste au dossier",
                           "reponse_avant": avant, "reponse_apres": apres,
                           "verite": v, "affirme_avant": affirme(avant)}
    t["reponse"] = apres
    return True


def _charger(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def balayer(blanc: bool = False) -> dict:
    """Compare, liste, corrige, re-verifie. Ne rappelle aucun modele."""
    maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
    sources = []
    total_v = total_ok = 0
    erreurs: list[dict] = []
    for nom, chemin in (("S27-oracle", ORACLE27), ("S28-triplets", TRIPLETS28)):
        blob = _charger(chemin)
        triplets = blob["triplets"]
        c = {"source": nom, "fichier": str(chemin.relative_to(ROOT)),
             "triplets": len(triplets), "verifiables": 0, "refus": 0, "faux": 0,
             "corriges": 0, "restants": 0}
        for t in triplets:
            r = verifier(t)
            if not r["verifiable"]:
                continue
            c["verifiables"] += 1
            if r["ok"]:
                continue
            if r.get("refus"):
                c["refus"] += 1
                continue
            c["faux"] += 1
            ligne = {"source": nom, "id": t.get("id"), "question": t.get("question"),
                     "reponse_archivee": t.get("reponse"),
                     "verite": r["attendu"], "affirme": r["affirme"],
                     "motif": r["motif"]}
            if not blanc:
                if corriger(t, r["attendu"], maintenant):
                    c["corriges"] += 1
                r2 = verifier(t)
                ligne["apres"] = t.get("reponse")
                ligne["reverifie"] = r2["ok"]
                if not r2["ok"]:
                    c["restants"] += 1
            erreurs.append(ligne)
        if not blanc and c["corriges"]:
            blob["corrections"] = list(blob.get("corrections") or []) + [
                {"quand": maintenant, "par": "monde",
                 "regle": "balayage des triplets a meta verifiable avant lecture",
                 "corriges": c["corriges"]}]
            write_json(chemin, blob)
        total_v += c["verifiables"]
        total_ok += c["verifiables"] - c["faux"] - c["refus"]
        sources.append(c)
    out = {
        "schema": "numenia.s30.balayage/1",
        "cree": maintenant,
        "nature": ("H1 : le monde recalcule tout triplet a meta verifiable et corrige "
                   "l'archive AVANT qu'elle ne serve ; aucune correction n'efface "
                   "l'ancien texte"),
        "blanc": blanc,
        "sources": sources,
        "compte": {"triplets_vus": sum(s["triplets"] for s in sources),
                   "verifiables": total_v, "justes": total_ok,
                   "refus": sum(s["refus"] for s in sources),
                   "erreurs": len(erreurs),
                   "corrigees": sum(s["corriges"] for s in sources),
                   "restantes": sum(s["restants"] for s in sources),
                   "exemple": erreurs[0] if erreurs else None},
        "erreurs": erreurs,
        "regle": ("une reponse n'entre qu'apres recalcul quand sa meta est verifiable ; "
                  "un resultat faux n'est pas une copie, c'est une dette"),
    }
    write_json(BALAYAGE, out)
    return out


# ---------------------------------------------------------------------------
# LA PORTE : avant d'archiver (le canal relais l'appelle)
# ---------------------------------------------------------------------------
def avant_archivage(question: str, reponse: str) -> tuple[str, dict | None]:
    """Recalcule la reponse AVANT qu'elle n'entre. Rend (texte, controle)."""
    t = {"question": question, "reponse": reponse, "type": None, "meta": {}}
    from s28_triplets import resoudre_par_regle, type_de
    ty = type_de(question or "")
    if not ty:
        return reponse, None
    r = resoudre_par_regle(question or "")
    if not r:
        return reponse, None
    v = int(r[1])
    a = affirme(reponse)
    if a == v:
        return reponse, {"verifie": True, "attendu": v, "affirme": a}
    return canonique(t, v), {"verifie": False, "attendu": v, "affirme": a,
                            "corrige": True}


def main() -> None:
    blanc = "--blanc" in sys.argv
    out = balayer(blanc=blanc)
    c = out["compte"]
    print("[verite] %d triplets vus, %d verifiables, %d erreurs, %d corrigees, %d restantes%s"
          % (c["triplets_vus"], c["verifiables"], c["erreurs"], c["corrigees"],
             c["restantes"], " (blanc)" if blanc else ""), flush=True)
    for e in out["erreurs"]:
        print("  %-6s %-14s archive %r -> verite %s (%s)"
              % (e["source"], e["id"], e["reponse_archivee"], e["verite"], e["motif"]),
              flush=True)


if __name__ == "__main__":
    main()
