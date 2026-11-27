#!/usr/bin/env python3
"""S21 -- PARLER AU CERVEAU TRANSCRIT (le test humain, sans interface web).

Ce module ne mesure rien : il montre. Il charge le cerveau transcrit, lui donne
un prefixe, et imprime ce qu'il produit, token par token, avec la probabilite de
chaque choix et le temps par token. Deux modes, et une regle :

  * ``--temperature 0`` : le cerveau repond son meilleur token (lecture) ;
  * ``--temperature 0.7`` : il echantillonne (parole) ;
  * ``--honnete`` : si un mot du prefixe n'est ni dans la carte ni dans les deux
    regions (region lente / region rapide), il repond « je ne sais pas » et dit
    LAQUELLE des deux regions est muette. Un mot absent ne doit jamais produire
    une reponse assuree : c'est le zero faux positif de S16, a preserver.

    python scripts/lab/s21_chat.py --seed 1 "où est le père ?"
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from translateur import CerveauTranscrit, S21                     # noqa: E402

LAB = ROOT / "data" / "lab"


def charger(seed: int) -> tuple[CerveauTranscrit, list[str]]:
    blob = torch.load(str(S21 / ("transcrit_seed%d.pt" % seed)), weights_only=False)
    brain = CerveauTranscrit(**blob["config"])
    brain.load_state_dict(blob["state_dict"])
    brain.ne = int(blob.get("ne", brain.ne))
    brain._rebuild_edge_keys()
    brain.eval()
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    return brain, vocab


def regions(lab: Path) -> dict[str, set[int]]:
    """La couverture lexicale de chaque region, mesuree sur les decisions.

    Un mot est « dans » une region s'il y est un successeur predit par au moins
    une connexion de cette region. C'est la couverture lexcicale regionale :
    elle dit quelle region est muette, pas pourquoi le cerveau se trompe.
    """
    prof = json.loads((lab / "s18" / "professeur.json").read_text(encoding="utf-8"))
    out = {"lente": set(), "rapide": set()}
    for f in prof["fenetres"]:
        ids = [int(x) for x in f["ids"]]
        for i, etape in enumerate(f["steps"]):
            token = int(max(((int(t), float(p)) for t, p in etape), key=lambda e: e[1])[0])
            region = "rapide" if (i > 0 and token in ids[: i + 1]) else "lente"
            out[region].add(token)
    return out


def repondre(brain, vocab, ids: list[int], max_new: int = 8,
             temperature: float = 0.0, retour: bool = False) -> list[dict]:
    stoi = {w: i for i, w in enumerate(vocab)}
    sortie = []
    suite = list(ids)
    for _ in range(max_new):
        debut = time.perf_counter()
        x = torch.tensor([suite[-11:]], dtype=torch.long)
        with torch.no_grad():
            _l, etat, _t = brain(x, grow=False, return_state=True)
            logits = brain.predict(etat)[0]
            probs = torch.softmax(logits, dim=-1)
            if temperature > 0:
                tok = int(torch.multinomial(probs, 1))
            else:
                tok = int(logits.argmax())
        recul = False
        if retour and float(probs[tok]) < 0.25:
            # le doute biologique : le meilleur token n'est pas sur, la region
            # rapide propose le suivant et on garde la trace du retour.
            alt = int(torch.topk(probs, 2).indices[1])
            recul = alt != tok
            tok = alt
        suite.append(tok)
        sortie.append({"token": vocab[tok], "p": round(float(probs[tok]), 4),
                       "retour": recul,
                       "ms": round(1000 * (time.perf_counter() - debut), 2)})
    return sortie


def main() -> None:
    ap = argparse.ArgumentParser(description="S21 : parler au cerveau transcrit")
    ap.add_argument("message", nargs="?", default="où est le père ?")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-new", type=int, default=8)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--honnete", action="store_true")
    ap.add_argument("--retour", action="store_true",
                    help="sous p=0,25, prendre le second candidat et le dire")
    a = ap.parse_args()

    brain, vocab = charger(a.seed)
    stoi = {w: i for i, w in enumerate(vocab)}
    mots = a.message.split()
    inconnus = [w for w in mots if w not in stoi]
    if a.honnete and inconnus:
        couv = regions(LAB)
        stoi_local = {w: i for i, w in enumerate(vocab)}
        detail = []
        for w in inconnus:
            i = stoi_local.get(w)
            ou = [r for r in ("lente", "rapide") if i is not None and i in couv[r]]
            detail.append("%s : muet en %s" % (w, " et ".join(r for r in ("lente", "rapide")
                                                            if r not in ou) or "aucune"))
        print("je ne sais pas : %s" % " ; ".join(detail))
        print("   (couverture lexicale regionale : %d mots lents, %d mots rapides)"
              % (len(couv["lente"]), len(couv["rapide"])))
        return
    ids = [stoi[w] for w in mots if w in stoi]
    if not ids:
        print("je ne sais pas : aucun mot connu (couverture lexicale nulle)")
        return
    t0 = time.perf_counter()
    sortie = repondre(brain, vocab, ids, a.max_new, a.temperature, a.retour)
    print("> %s" % a.message)
    print("< %s" % " ".join(t["token"] for t in sortie))
    for t in sortie:
        barre = "#" * max(1, int(round(20 * t["p"])))
        print("   %-12s p=%.3f %s %.1f ms" % (t["token"], t["p"], barre, t["ms"]))
    doutes = [t for t in sortie if t["p"] < 0.25]
    if doutes:
        print("   hesitation : %d token(s) sous p=0.25 (%s)"
              % (len(doutes), ", ".join(t["token"] for t in doutes)))
    reculs = [t["token"] for t in sortie if t["retour"]]
    if reculs:
        print("   retours arriere : %d (%s)" % (len(reculs), ", ".join(reculs)))
    print("   total %.2f s | modele seed%d | %d aretes"
          % (time.perf_counter() - t0, a.seed, int(brain.ne)))


if __name__ == "__main__":
    main()
