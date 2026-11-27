#!/usr/bin/env python3
"""S22 -- LE CHAT COMPLET (V4) ET SON INTERFACE (F2).

S21 avait un chat en terminal : p et ms par token, retour arriere, refus avec
region muette. Ce n'etait pas une interface, et le manque a ete consigne trois
fois. Ici le chat produit une PAGE : la conversation, chaque token avec sa
probabilite, son temps, et la ROUTE qui a repondu (circuit copie / regle
calculee / tete du cerveau). C'est l'interface du cerveau hybride, et elle est
generee par une vraie session, pas dessinee a la main.

Trois choses que le chat fait et qu'un terminal ne montrait pas :

  * le FLUX CONTINU : chaque token apparait avec son p, son ms et sa route ;
  * le RETOUR ARRIERE : sous p = 0,25, le cerveau prend le second candidat et
    le dit (le doute biologique, garde de S21) ;
  * l'HONNETETE : un mot hors vocabulaire ne produit jamais une reponse
    assuree -- le chat dit « je ne sais pas » et nomme la region muette.

    python scripts/lab/s22_chat.py --seed 1 --html "où est le père ?" "sept et huit ?"
"""
from __future__ import annotations

import argparse
import html as H
import json
import sys
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                     # noqa: E402
from s21_chat import charger, regions                                 # noqa: E402
from s22_moteur import BanqueCircuits, CerveauHybride, MoteurArithmetique  # noqa: E402

LAB = ROOT / "data" / "lab"
S22 = LAB / "s22"
FIN = (".", "!", "…")


def mot_de_fin(mot: str) -> bool:
    return any(mot.endswith(f) for f in FIN)


def probabilite(logits: dict) -> float:
    """La probabilite du token, ramenee a 1 sur la masse top-32 stockee.

    Le professeur ne publie que 32 successeurs par prefixe : la probabilite est
    donc une probabilite CONDITIONNELLE a cette masse, et le chat le dit.
    """
    if not logits:
        return 0.0
    m = max(logits.values())
    total = sum(2.718281828 ** (v - m) for v in logits.values())
    return float(1.0 / total) if total else 0.0


def parler(hybride: CerveauHybride, vocab: list[str], message: str,
           max_new: int = 10, retour: bool = False, temperature: float = 0.0) -> dict:
    stoi = {w: i for i, w in enumerate(vocab)}
    mots = message.split()
    inconnus = [w for w in mots if w not in stoi]
    if inconnus:
        couv = regions(LAB)
        muettes = {}
        for w in inconnus:
            i = stoi.get(w)
            muettes[w] = [r for r in ("lente", "rapide")
                          if i is not None and i in couv[r]]
        return {"question": message, "refus": True, "inconnus": inconnus,
                "muettes": muettes, "tokens": [],
                "reponse": "je ne sais pas",
                "raison": ("mot(s) hors vocabulaire : %s ; muet en %s"
                           % (", ".join(inconnus),
                              ", ".join(r for w in inconnus for r in ("lente", "rapide")
                                        if r not in muettes[w]) or "aucune region"))}
    suite = [stoi[w] for w in mots]
    tokens = []
    for _ in range(max_new):
        debut = time.perf_counter()
        prefixe = tuple(suite[-11:])
        r = hybride.route(prefixe, moteur_premier=True)
        if r["source"] == "moteur":
            tokens.append({"token": vocab[r["token"]], "p": 1.0, "route": "moteur",
                           "note": r["regle"], "retour": False,
                           "ms": round(1000 * (time.perf_counter() - debut), 2)})
            break
        if r["source"] == "circuit":
            p = probabilite({int(k): v for k, v in r["logits"].items()})
            tok = int(r["token"])
        else:
            logits = r["logits"]
            probs = torch.softmax(logits, dim=-1)
            if temperature > 0:
                tok = int(torch.multinomial(probs, 1))
            else:
                tok = int(logits.argmax())
            p = float(probs[tok])
        recul = False
        if retour and r["source"] == "tete" and p < 0.25:
            alt = int(torch.topk(torch.softmax(r["logits"], dim=-1), 2).indices[1])
            if alt != tok:
                recul, tok = True, alt
                p = float(torch.softmax(r["logits"], dim=-1)[tok])
        suite.append(tok)
        tokens.append({"token": vocab[tok], "p": round(p, 4), "route": r["source"],
                       "retour": recul, "note": None,
                       "ms": round(1000 * (time.perf_counter() - debut), 2)})
        if mot_de_fin(vocab[tok]):
            break
    return {"question": message, "refus": False, "tokens": tokens,
            "reponse": " ".join(t["token"] for t in tokens),
            "ms_total": round(sum(t["ms"] for t in tokens), 1),
            "doutes": sum(1 for t in tokens if t["p"] < 0.25),
            "reculs": sum(1 for t in tokens if t["retour"])}


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S22 — le cerveau hybride</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--copie:#3fb950;
       --regle:#d29922;--tete:#58a6ff;--refus:#f85149}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:34px 28px 16px}
 h1{margin:0;font-size:17px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:22px 28px;max-width:1080px}
 .tour{border:1px solid var(--ligne);border-radius:10px;margin:0 0 18px;overflow:hidden}
 .q{background:#111823;padding:11px 16px;border-bottom:1px solid var(--ligne)}
 .q b{color:var(--dim);font-weight:400;margin-right:10px}
 .a{padding:14px 16px}
 .jetons{display:flex;flex-wrap:wrap;gap:7px;align-items:flex-end}
 .jeton{border:1px solid var(--ligne);border-radius:7px;padding:5px 8px;min-width:74px}
 .jeton .mot{font-size:14px}
 .jeton .m{font-size:10.5px;color:var(--dim);margin-top:3px}
 .barre{height:3px;border-radius:2px;background:#243040;margin-top:4px}
 .barre i{display:block;height:3px;border-radius:2px}
 .circuit{color:var(--copie);border-color:#1d3a26}
 .circuit .barre i{background:var(--copie)}
 .moteur{color:var(--regle);border-color:#3d3115}
 .moteur .barre i{background:var(--regle)}
 .tete{color:var(--tete);border-color:#17304d}
 .tete .barre i{background:var(--tete)}
 .refus{color:var(--refus)}
 .refus .note{display:block;margin-top:8px;color:var(--dim)}
 .note{color:var(--dim);font-size:11.5px;margin-top:9px}
 .pied{color:var(--dim);font-size:11.5px;border-top:1px solid var(--ligne);
       margin-top:22px;padding-top:12px}
 .legende{display:flex;gap:18px;font-size:11.5px;color:var(--dim);margin-top:10px}
 .legende b{font-weight:400}
</style></head><body>
<header>
 <h1>NUMENIA <span>· S22 · cerveau hybride</span></h1>
 <div class="sous">16 357 / 16 357 décisions copiées · 4 972 circuits · 1 règle calculatoire
  · lecture par la tête du transcrit (seed __SEED__)</div>
</header>
<main>
__TOURS__
<div class="legende">
 <span><b style="color:var(--copie)">■</b> circuit copié</span>
 <span><b style="color:var(--regle)">■</b> règle calculatoire</span>
 <span><b style="color:var(--tete)">■</b> tête du cerveau</span>
</div>
<div class="pied">__PIED__</div>
</main></body></html>
"""


def rendre(session: dict, seed: int, fichier: Path) -> None:
    tours = []
    for t in session["tours"]:
        if t["refus"]:
            corps = ('<div class="a refus">%s<span class="note">%s</span></div>'
                     % (H.escape(t["reponse"]), H.escape(t["raison"])))
        else:
            jetons = []
            for j in t["tokens"]:
                largeur = max(2, int(round(100 * j["p"])))
                classe = j["route"]
                marque = " ↺" if j["retour"] else ""
                note = j["note"]["resultat"] if j.get("note") else ""
                jetons.append(
                    '<div class="jeton %s"><div class="mot">%s%s</div>'
                    '<div class="m">p %.2f · %.1f ms%s</div>'
                    '<div class="barre"><i style="width:%d%%"></i></div></div>'
                    % (classe, H.escape(j["token"]), marque, j["p"], j["ms"],
                       (" · " + H.escape(note)) if note else "", largeur))
            corps = ('<div class="a"><div class="jetons">%s</div>'
                     '<div class="note">%d tokens · %.1f ms · %d doute(s) · %d retour(s)</div></div>'
                     % ("".join(jetons), len(t["tokens"]), t["ms_total"],
                        t["doutes"], t["reculs"]))
        tours.append('<div class="tour"><div class="q"><b>vous</b>%s</div>%s</div>'
                     % (H.escape(t["question"]), corps))
    pied = ("%d tours · temps par token mesuré en direct · aucune réponse n'est "
            "écrite à la main : chaque token est le résultat d'une route du cerveau"
            % len(session["tours"]))
    fichier.write_text(PAGE.replace("__TOURS__", "\n".join(tours))
                       .replace("__SEED__", str(seed))
                       .replace("__PIED__", H.escape(pied)), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="S22 : le chat hybride")
    ap.add_argument("messages", nargs="*", default=["où est le père ?"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-new", type=int, default=10)
    ap.add_argument("--retour", action="store_true")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--html", action="store_true", help="ecrit data/lab/s22/chat.html")
    a = ap.parse_args()

    cerveau, vocab = charger(a.seed)
    chemins = json.loads((S22 / "chemins_decisions.json").read_text(encoding="utf-8"))["decisions"]
    hybride = CerveauHybride(cerveau, BanqueCircuits(chemins, vocab), MoteurArithmetique(vocab))
    session = {"schema": "numenia.s22.chat/1", "seed": a.seed, "tours": []}
    for message in a.messages:
        t0 = time.perf_counter()
        tour = parler(hybride, vocab, message, a.max_new, a.retour, a.temperature)
        tour["secondes"] = round(time.perf_counter() - t0, 2)
        session["tours"].append(tour)
        print("> %s" % message)
        print("< %s" % (" ".join(t["token"] for t in tour["tokens"])
                        if tour["tokens"] else tour["reponse"]))
        for t in tour["tokens"]:
            print("   %-12s p=%.3f %-8s %6.1f ms%s"
                  % (t["token"], t["p"], t["route"], t["ms"],
                     "  <- %s" % t["note"]["regle"] if t.get("note") else ""))
        if tour.get("refus"):
            print("   %s" % tour["raison"])
        print()
    write_json(S22 / "chat_session.json", session)
    if a.html:
        rendre(session, a.seed, S22 / "chat.html")
        print("[S22] ecrit data/lab/s22/chat.html")


if __name__ == "__main__":
    main()
