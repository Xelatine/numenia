#!/usr/bin/env python3
"""S33 P2/P4 -- LE SAVOIR CONSOLIDE : rien n'entre sans le verdict du monde.

Le savoir de S33 n'est pas une archive de plus : c'est la partie du buffer que
le monde a PROUVEE et que la repetition a rendue stable. Chaque entree porte

    force        le nombre de traces verifiees qui la portent (compteur de force)
    preuve       la regle du monde qui a recalcule le resultat
    traces       les echanges d'ou elle vient (la matiere premiere, nommee)
    corrections  l'historique publie de toute reecriture (loi V0606 : l'ancien
                 texte reste au dossier, il n'est jamais efface)

Deux gestes, et deux seulement :

    promouvoir   une reponse repetee et verifiee entre (ou renforce une entree)
    corriger     une reponse verifiee fausse est reecrite avec la verite du monde

Les deux passent par `s33_traces.verdict_de` AVANT d'ecrire : une reponse que le
monde ne peut pas prouver est refusee, meme si cent echanges la repetent. C'est
la garde du monde (P4) : apprendre n'est pas obeir.

    python scripts/lab/s33_savoir.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s27_oracle import norm                                          # noqa: E402
from s28_triplets import type_de                                     # noqa: E402
from s33_traces import verdict_de                                    # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S33.mkdir(parents=True, exist_ok=True)
SAVOIR = S33 / "savoir.json"


def _blob() -> dict:
    if SAVOIR.exists():
        return json.loads(SAVOIR.read_text(encoding="utf-8"))
    return {"schema": "numenia.s33.savoir/1",
            "nature": ("P2/P4 : le savoir consolide de S33 -- seulement ce que le monde "
                       "a recalcule ; chaque entree porte sa force, sa preuve et les "
                       "traces qui la portent"),
            "cree": time.strftime("%Y-%m-%dT%H:%M:%S"), "triplets": []}


def charger() -> dict:
    return _blob()


def cle(question: str, fiche: str = "") -> tuple[str, str]:
    return (norm(question or ""), norm(fiche or ""))


def trouver(question: str, fiche: str = "", inclure_revoque: bool = False,
            inclure_test: bool = False) -> dict | None:
    """Le triplet consolide de cette question, jamais un triplet revoque ni de test."""
    k = cle(question, fiche)
    for t in _blob()["triplets"]:
        if t.get("revoque") and not inclure_revoque:
            continue
        if t.get("test") and not inclure_test:
            continue
        if cle(t["question"], t.get("fiche") or "") == k:
            return t
    return None


def marquer_revoque(traces_ids: list[str], motif: str = "trace revoquee") -> int:
    """Marque revoques les triplets qui portent une trace revoquee (texte intact)."""
    cibles = set(traces_ids)
    if not cibles:
        return 0
    blob = _blob()
    n = 0
    for t in blob["triplets"]:
        if t.get("revoque"):
            continue
        inter = cibles & set(t.get("traces") or [])
        if inter:
            t["revoque"] = True
            t["revocation"] = {"le": time.strftime("%Y-%m-%dT%H:%M:%S"),
                               "motif": motif, "traces": sorted(inter)}
            n += 1
    if n:
        _ecrire(blob)
    return n


def _ecrire(blob: dict) -> None:
    blob["maj"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    blob["n"] = len(blob["triplets"])
    write_json(SAVOIR, blob)


def promouvoir(question: str, fiche: str, reponse: str, force: int,
               traces: list[str], maintenant: str | None = None) -> tuple[dict | None, dict]:
    """Fait entrer une reponse repetee et verifiee, ou renforce l'entree existante.

    Rend (triplet, info) ; info porte le verdict du monde et l'action retenue.
    """
    maintenant = maintenant or time.strftime("%Y-%m-%dT%H:%M:%S")
    v = verdict_de(question, reponse)
    if v["verdict"] != "verifie_juste":
        return None, {"action": "refusee-par-le-monde", "gate": v}
    blob = _blob()
    k = cle(question, fiche)
    existant = next((t for t in blob["triplets"]
                     if cle(t["question"], t.get("fiche") or "") == k), None)
    if existant is not None:
        if existant.get("revoque") or existant.get("test"):
            return None, {"action": ("refusee-revoquee" if existant.get("revoque")
                                     else "refusee-test"), "gate": v}
        avant = int(existant.get("force") or 1)
        existant["force"] = avant + int(force)
        existant["maj"] = maintenant
        existant.setdefault("renforcements", []).append(
            {"quand": maintenant, "force_avant": avant, "force_apres": existant["force"],
             "traces": list(traces), "preuve": v["preuve"]})
        existant["traces"] = sorted(set(list(existant.get("traces") or []) + list(traces)))
        _ecrire(blob)
        return existant, {"action": "renforcement", "gate": v,
                          "force_avant": avant, "force_apres": existant["force"]}
    t = {"id": "s33-%04d" % (len(blob["triplets"]) + 1),
         "type": type_de(question) or "calcul",
         "question": question, "fiche": fiche or "", "reponse": reponse,
         "provenance": "trace-consolidee", "verifie_par": "monde",
         "preuve": v["preuve"], "force": int(force),
         "cree": maintenant, "maj": maintenant, "traces": list(traces)}
    blob["triplets"].append(t)
    _ecrire(blob)
    return t, {"action": "promotion", "gate": v, "force_apres": t["force"]}


def corriger(question: str, fiche: str, verite: int, ancien: str,
             traces: list[str], preuve: str | None = None,
             maintenant: str | None = None) -> tuple[dict | None, dict]:
    """Reecrit une reponse fausse avec la verite du monde, historique publie (V0606)."""
    maintenant = maintenant or time.strftime("%Y-%m-%dT%H:%M:%S")
    v = verdict_de(question, str(verite))
    if v["verdict"] != "verifie_juste":
        return None, {"action": "correction-refusee-par-le-monde", "gate": v}
    blob = _blob()
    k = cle(question, fiche)
    t = next((x for x in blob["triplets"]
              if cle(x["question"], x.get("fiche") or "") == k), None)
    if t is not None and (t.get("revoque") or t.get("test")):
        return None, {"action": ("correction-refusee-revoquee"
                                  if t.get("revoque") else "correction-refusee-test"),
                      "gate": v}
    if t is None:
        t = {"id": "s33-%04d" % (len(blob["triplets"]) + 1),
             "type": type_de(question) or "calcul",
             "question": question, "fiche": fiche or "", "reponse": str(verite),
             "provenance": "trace-corrigee", "verifie_par": "monde",
             "preuve": v["preuve"], "force": 1,
             "cree": maintenant, "maj": maintenant, "traces": list(traces),
             "corrections": []}
        blob["triplets"].append(t)
    t.setdefault("corrections", []).append(
        {"quand": maintenant, "par": "monde", "loi": "V0606 : l'ancien texte reste au dossier",
         "reponse_avant": ancien, "reponse_apres": str(verite), "traces": list(traces),
         "preuve": preuve or v["preuve"]})
    t["reponse"] = str(verite)
    t["maj"] = maintenant
    t["preuve"] = v["preuve"]
    t["force"] = max(1, int(t.get("force") or 1))
    t["traces"] = sorted(set(list(t.get("traces") or []) + list(traces)))
    _ecrire(blob)
    return t, {"action": "correction", "gate": v}


def main() -> None:
    blob = charger()
    revoques = sum(1 for t in blob["triplets"] if t.get("revoque"))
    print("[savoir] %d entrees consolidees, %d revoquees"
          % (len(blob["triplets"]), revoques))
    for t in blob["triplets"][-10:]:
        print("  %-10s force %d  %r -> %r"
              % (t["id"], t.get("force", 1), t["question"][:52], t["reponse"][:24]))


if __name__ == "__main__":
    main()
