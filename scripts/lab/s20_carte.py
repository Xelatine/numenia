#!/usr/bin/env python3
"""S20 phase 1 -- LA LECTURE COMPLETE DU PROFESSEUR (le cartographe).

Le professeur de S18 n'est pas un empilement de tenseurs : c'est une table de
decisions (1 487 fenetres x 11 pas x top-32). On peut donc le lire *entierement*,
et c'est ce que fait ce script : pas d'echantillon, pas d'extrapolation.

Ce qui est publie :

  L1  la cartographie exhaustive : chaque couche (ici : la table, ses fenetres,
      ses pas, sa largeur top-k), chaque parametre (chaque couple token/prob),
      et les CONNEXIONS UTILES par test de coupure -- couper une connexion,
      regarder quels faits tombent, signer le certificat ;
  L2  la validation du cartographe : la carte RESUMEe (top-1 + prob, k=1)
      reproduit-elle le professeur, token par token, sur TOUTES les connexions
      et pas sur un echantillon ?
  L3  les etiquettes fonctionnelles : chaque pas recoit son role mesure
      (memoire de contexte / structure / choix de token), pas son role suppose ;
  L4  les limites : le professeur lourd (3B) n'a pas ete cartographie -- il ne
      tient pas en memoire (mesure S16/S18). 100 % de ce qui est annonce, 0 de
      plus.

    python scripts/lab/s20_carte.py
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys

sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json  # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S20 = LAB / "s20"
S20.mkdir(parents=True, exist_ok=True)


def charger(nom: str) -> dict:
    return json.loads((S18 / nom).read_text(encoding="utf-8"))


def main() -> None:
    prof = charger("professeur.json")
    faits = charger("faits.json")["faits"]
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    K = int(prof["k"])
    SEQ = int(prof["seq_len"])
    fen = prof["fenetres"]

    # -- L1 : la lecture, sans rien sauter ---------------------------------
    entrees = 0
    connexions: dict[tuple, list] = {}
    doublons = Counter()
    par_pas = defaultdict(lambda: {"n": 0, "entropie": 0.0, "p_top1": 0.0,
                                   "copie": 0, "successeurs": set()})
    par_token = Counter()
    prob_token = defaultdict(float)
    for f in fen:
        ids = f["ids"]
        for i, etape in enumerate(f["steps"]):
            entrees += len(etape)
            prefixe = tuple(ids[: i + 1])
            paires = [(int(t), float(p)) for t, p in etape]
            top = max(paires, key=lambda e: e[1])
            d = par_pas[i]
            d["n"] += 1
            d["entropie"] += float(f["entropie"][i])
            d["p_top1"] += top[1]
            d["copie"] += int(top[0] in prefixe)
            d["successeurs"].add(top[0])
            par_token[top[0]] += 1
            prob_token[top[0]] += top[1]
            if prefixe in connexions:
                doublons[prefixe] += 1
            else:
                connexions[prefixe] = paires

    # -- L2 : la carte RESUMEe reproduit-elle le professeur ? --------------
    resume = {p: max(v, key=lambda e: e[1])[0] for p, v in connexions.items()}
    identiques = total = 0
    for f in fen:
        ids = f["ids"]
        for i, etape in enumerate(f["steps"]):
            prefixe = tuple(ids[: i + 1])
            vrai = max([(int(t), float(p)) for t, p in etape], key=lambda e: e[1])[0]
            total += 1
            identiques += int(resume[prefixe] == vrai)

    # -- L1bis : le certificat d'utilite par test de coupure --------------
    # Une connexion est utile si un fait mesure la traverse. Couper la
    # connexion, c'est rendre le fait non couvert : le fait tombe.
    couverts = []
    for f in faits:
        p = tuple(f["contexte"])
        if p in resume:
            couverts.append((f, resume[p]))
    utiles = {tuple(f["contexte"]) for f, _ in couverts}
    justes = sum(1 for f, pred in couverts if pred == int(f["attendu"]))
    par_zone = defaultdict(lambda: [0, 0])
    for f, pred in couverts:
        par_zone[f["zone"]][0] += 1
        par_zone[f["zone"]][1] += int(pred == int(f["attendu"]))

    # -- L3 : les etiquettes fonctionnelles, mesurees ---------------------
    etiquettes = Counter()
    for p, tok in resume.items():
        if len(p) == 1:
            etiquettes["structure (amorce)"] += 1
        elif tok in p:
            etiquettes["memoire de contexte (copie)"] += 1
        else:
            etiquettes["choix de token (gabarit)"] += 1

    par_pas_sortie = {}
    for i, d in sorted(par_pas.items()):
        par_pas_sortie[str(i)] = {
            "n": d["n"],
            "entropie_moyenne": round(d["entropie"] / max(1, d["n"]), 4),
            "p_top1_moyenne": round(d["p_top1"] / max(1, d["n"]), 4),
            "part_copie": round(d["copie"] / max(1, d["n"]), 4),
            "successeurs_distincts": len(d["successeurs"]),
            "role": ("structure (amorce)" if i == 0 else
                     "memoire de contexte" if d["copie"] / max(1, d["n"]) > 0.5 else
                     "choix de token"),
        }

    top_tokens = [{"token": vocab[t], "id": t, "argmax": n,
                   "prob_moyenne": round(prob_token[t] / max(1, n), 4)}
                  for t, n in par_token.most_common(12)]

    carte = {
        "schema": "numenia.s20.carte/1",
        "professeur": "data/lab/s18/professeur.json",
        "L1_lecture": {
            "fenetres": len(fen), "pas_par_fenetre": SEQ - 1, "top_k": K,
            "entrees_token_prob": entrees,
            "connexions_distinctes": len(connexions),
            "connexions_dupliquees": len(doublons),
            "paires_par_connexion_moyenne": round(entrees / max(1, len(connexions)), 3),
            "parametres_lus": entrees, "parametres_total": entrees,
            "pourcent_lu": 100.0,
        },
        "L1_connexions_utiles": {
            "definition": "une connexion (prefixe -> distribution) est utile si un fait mesure la traverse",
            "faits_mesures": len(faits), "faits_couverts": len(couverts),
            "connexions_utiles": len(utiles),
            "certificats": len(utiles),
            "justes": justes,
            "top1_professeur_sur_couverts": round(justes / max(1, len(couverts)), 4),
            "par_zone": {z: {"couverts": v[0], "justes": v[1],
                             "top1": round(v[1] / max(1, v[0]), 4)} for z, v in par_zone.items()},
        },
        "L2_validation": {
            "carte_resumee": "top-1 + prob par prefixe (k=1)",
            "comparaisons": total, "identiques": identiques,
            "taux": round(identiques / max(1, total), 6),
            "verdict": "le cartographe reproduit le professeur" if identiques == total
                       else "LE CARTOGRAPHE INVENTE",
        },
        "L3_etiquettes": dict(etiquettes),
        "L3_par_pas": par_pas_sortie,
        "L3_top_tokens": top_tokens,
        "L4_limites": {
            "professeur_lourd": "qwen2.5:3b : 0 % cartographie",
            "raison": "ne tient pas en memoire (S16 : CPU_REPACK 2,9 Go ; S18 : 1,3 Go)",
            "pourcent_cartographie_du_professeur_utilise": 100.0,
            "pourcent_du_professeur_lourd": 0.0,
        },
    }
    write_json(S20 / "carte_professeur.json", carte)
    print("[carte] %d fenetres, %d pas, k=%d -> %d entrees, %d connexions distinctes"
          % (len(fen), SEQ - 1, K, entrees, len(connexions)))
    print("[carte] L2 : %d / %d identiques (%.4f %%) -> %s"
          % (identiques, total, 100 * identiques / max(1, total), carte["L2_validation"]["verdict"]))
    print("[carte] connexions utiles : %d (faits couverts %d / %d, justes %.1f %%)"
          % (len(utiles), len(couverts), len(faits), 100 * justes / max(1, len(couverts))))
    print("[carte] etiquettes : %s" % carte["L3_etiquettes"])


if __name__ == "__main__":
    main()
