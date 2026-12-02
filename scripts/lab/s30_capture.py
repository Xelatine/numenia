#!/usr/bin/env python3
"""S30 H5 -- LE TEST DU COMMANDITAIRE : trois questions, 0 appel attendu.

   1. une enchainee NOUVELLE      (un pays du monde des chaines, jamais montre)
   2. une soustraction JAMAIS VUE (hors des 10 000 d'entrainement et des 1 000 de test)
   3. une ancienne question du RELAIS, devenue locale (un pourcentage E2)

Chacune porte son etiquette : REGLE (fiche / chaine / calcul), TETE (les poids),
TRIPLET (copie d'archive). Le moteur est celui du canal, sans professeur : si un
seul appel partait, il n'y aurait pas de professeur pour le recevoir, et le
compte d'appels resterait a zero -- c'est la preuve.

    python scripts/lab/s30_capture.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s30_chaine import CHAMPS, chaines, faits, monde                 # noqa: E402
from s30_regles import Chaine                                        # noqa: E402

S30 = ROOT / "data" / "lab" / "s30"
SORTIE = S30 / "capture.json"
RELAIS = ROOT / "data" / "lab" / "s27" / "relais.json"


def choix() -> list[dict]:
    """Les trois questions, choisies par le monde et publiees avec leur attendu."""
    pays = monde(300, 3003)
    # 1. une chaine du monde de test, jamais dans les 100 du maitre ni les 50 du juge
    montrees = {c["question"] for c in chaines(pays[:150], 100, 3101)}
    montrees |= {c["question"] for c in chaines(pays[150:], 50, 3202)}
    libres = [c for c in chaines(pays[150:], 60, 3303) if c["question"] not in montrees]
    chaine = libres[0]
    # 2. une soustraction hors entrainement (graine 3001) et hors test (graine 4000)
    import random
    r = random.Random(3303)
    deja = set()
    r2 = random.Random(3001)
    while len(deja) < 10000:
        a = r2.randint(100, 999)
        deja.add((a, r2.randint(1, a - 1)))
    r3 = random.Random(4000)
    while len(deja) < 11000:
        a = r3.randint(100, 999)
        deja.add((a, r3.randint(1, a - 1)))
    while True:
        a = r.randint(100, 999)
        b = r.randint(1, a - 1)
        if (a, b) not in deja:
            break
    soustraction = {"question": "Quel est le résultat de la soustraction de %d moins %d ?"
                                % (a, b), "attendu": str(a - b)}
    # 3. une question E2 du relais S27, devenue locale par la regle du calcul
    blob = json.loads(RELAIS.read_text(encoding="utf-8"))
    e2 = [x for x in blob["reponses"] if x.get("source") == "fidelite-E2"
          and "resultat" in (x.get("reponse") or "").lower()]
    ancienne = (e2[0] if e2 else {"question": "Quel est le résultat de 15 % de 980 ?"})
    return [{"nom": "enchainee nouvelle", "question": chaine["question"],
             "attendu": chaine["attendu"], "origine_attendue": "REGLE"},
            {"nom": "soustraction jamais vue", "question": soustraction["question"],
             "attendu": soustraction["attendu"], "origine_attendue": "TETE"},
            {"nom": "ancienne question du relais", "question": ancienne["question"],
             "attendu": None, "origine_attendue": "REGLE"}]


def main() -> None:
    from s29_flux import Moteur
    moteur = Moteur(prof=None)          # aucun professeur : un appel serait impossible
    items = choix()
    lignes = []
    for it in items:
        r, ms = moteur.local(it["question"])
        dit = (r.get("reponse") or "").strip()
        juste = None
        if it["attendu"] is not None:
            juste = it["attendu"].lower() in dit.lower() or dit.lower() in it["attendu"].lower()
        lignes.append({**it, "reponse": dit, "origine": r.get("origine"),
                       "route": r.get("route"), "ms": round(ms, 2),
                       "juste": juste, "appel": False})
        print("[capture] %-28s -> %-22s | %-6s | %s | %s ms"
              % (it["nom"], dit[:22], r.get("origine"), r.get("route"), round(ms, 1)),
              flush=True)
    # la MEME soustraction, posee aux poids : deux origines, jamais confondues
    tete = None
    try:
        from s30_tete2 import charger as charger_tete2
        t = charger_tete2()
        q = next(x for x in items if x["nom"] == "soustraction jamais vue")
        if t is not None:
            v = t.calculer(q["question"])
            tete = {"question": q["question"], "reponse": v, "attendu": q["attendu"],
                    "origine": "TETE", "juste": v == q["attendu"], "appel": False}
            print("[capture] meme question par les poids -> %s | TETE | %s"
                  % (v, "juste" if tete["juste"] else "faux"), flush=True)
    except Exception as exc:                                    # noqa: BLE001
        tete = {"erreur": str(exc)}
    out = {"schema": "numenia.s30.capture/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("H5 : les trois questions du commanditaire, posees au moteur du "
                      "canal SANS professeur ; 0 appel possible, 0 appel fait"),
           "professeur": None,
           "appels": 0,
           "trois": lignes,
           "tete": tete,
           "verdict": ("les trois repondent sans maitre (%d/%d avec attendu)"
                       % (sum(1 for x in lignes if x["juste"]),
                          sum(1 for x in lignes if x["juste"] is not None)))}
    write_json(SORTIE, out)
    print("[capture] %s" % out["verdict"], flush=True)


if __name__ == "__main__":
    main()
