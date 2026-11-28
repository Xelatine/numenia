#!/usr/bin/env python3
"""S23 phase 4 -- LA CONVERSATION COMPLETE (F1) ET SA PAGE.

Quatre types de tours dans UNE conversation, parce qu'un cerveau qui repond
seulement a des questions isolees n'est pas encore un correspondant :

    1. social     « salut »                        -> la salutation apprise
    2. fait       « ou est le chat ? »             -> le lieu du monde
    3. regle      « sept et huit ? »               -> quinze, calcule
    4. hors savoir « ou est la licorne ? »         -> je ne sais pas + region muette

Et le cinquieme tour, celui qui fait la difference avec une table : « et il dort
ou ? » -- la question ne nomme plus l'entite, elle reprend celle du tour
precedent. La regle de coreference est enoncee (loi S16), pas apprese.

La page est generee par une vraie session : chaque token affiche sa route
(copie / regle / tete / refus) et son temps. Aucune reponse n'est ecrite a la main.

    python scripts/lab/s23_chat.py --seed 1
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

from lab_common import write_json                                  # noqa: E402
from repaired_mycelia import load_brain                            # noqa: E402
from s23_cerveau import (BanqueReponses, CerveauQR, TableMonde,    # noqa: E402
                         charger)

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"

# Le tour de reprise est construit depuis le VERBE REEL de l'entite : demander
# « et il dort ou ? » a un chat qui lit serait une presupposition fausse, et le
# cerveau aurait raison de ne pas repondre.
TOURS = ("salut", "où est le chat ?", None, "sept et huit ?",
         "où est la licorne ?")


class ConversationQR:
    """Le cerveau + la memoire du tour precedent (une seule variable : l'entite)."""

    def __init__(self, cerveau: CerveauQR, vocab: list[str]) -> None:
        self.cerveau = cerveau
        self.vocab = vocab
        self.tours: list[dict] = []
        self.derniere_entite: list[str] | None = None

    def dire(self, message: str) -> dict:
        t0 = time.perf_counter()
        tokens = [t for t in message.strip().split() if t]
        if tokens and tokens[-1] != "?":
            tokens.append("?")
        repris = None
        # -- la coreference : « et il <verbe> ou ? » reprend l'entite du tour --
        if self.derniere_entite and tokens[:2] in (["et", "il"], ["et", "elle"]):
            verbe = tokens[2] if len(tokens) > 2 else ""
            sujets = {"le": self.derniere_entite[0], "la": self.derniere_entite[0]}
            if self.derniere_entite[0] in sujets and verbe:
                repris = list(self.derniere_entite)
                tokens = [self.derniere_entite[0], self.derniere_entite[1], verbe,
                          "où", "?"]
        reponse = self.cerveau.repondre(tokens)
        # la memoire ne retient une entite que si le tour l'a nommee
        for i in range(len(tokens) - 1):
            if tokens[i] in ("le", "la") and (tokens[i], tokens[i + 1]) in \
                    self.cerveau.monde.par_nom:
                self.derniere_entite = [tokens[i], tokens[i + 1]]
                break
        tour = {
            "message": message,
            "question_effective": " ".join(tokens),
            "reprise": " ".join(repris) if repris else None,
            "reponse": " ".join(reponse["reponse"]),
            "route": reponse["route"],
            "detail": reponse["detail"],
            "inconnus": reponse["inconnus"],
            "raison": reponse.get("raison"),
            "ms": round(1000 * (time.perf_counter() - t0), 2),
        }
        self.tours.append(tour)
        return tour


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S23 — le correspondant</title>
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
 main{padding:22px 28px;max-width:1000px}
 .tour{border:1px solid var(--ligne);border-radius:10px;margin:0 0 16px;overflow:hidden}
 .q{background:#111823;padding:11px 16px;border-bottom:1px solid var(--ligne)}
 .q b{color:var(--dim);font-weight:400;margin-right:10px}
 .a{padding:13px 16px;display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
 .mot{font-size:15px}
 .etiquette{font-size:10.5px;border:1px solid var(--ligne);border-radius:20px;
            padding:1px 8px;color:var(--dim)}
 .copie{color:var(--copie);border-color:#1d3a26}
 .regle{color:var(--regle);border-color:#3d3115}
 .tete{color:var(--tete);border-color:#17304d}
 .refus{color:var(--refus);border-color:#3d1515}
 .nm{color:var(--dim);font-size:11.5px;margin-left:auto}
 .note{color:var(--dim);font-size:11.5px;padding:0 16px 12px}
 .pied{color:var(--dim);font-size:11.5px;border-top:1px solid var(--ligne);
       margin-top:22px;padding-top:12px}
 table{border-collapse:collapse;font-size:12px;margin-top:8px}
 td,th{border:1px solid var(--ligne);padding:4px 9px;text-align:left}
 th{color:var(--dim);font-weight:400}
</style></head><body>
<header>
 <h1>NUMENIA <span>· S23 · le correspondant</span></h1>
 <div class="sous">format [Q] ... [R] ... · la reponse du professeur, pas une continuation
  · seed __SEED__ · __DATE__</div>
</header>
<main>
__TOURS__
<div class="pied">
 __COMPTEURS__
</div>
</main></body></html>
"""


def rendre(session: dict, seed: int, fichier: Path, juge: dict | None) -> None:
    tours = []
    for t in session["tours"]:
        route = t["route"]
        note = t["detail"] or t.get("raison") or ""
        if t["inconnus"]:
            note = (note + " · mots hors couverture : " + ", ".join(t["inconnus"])).strip(" ·")
        reprise = (" · reprend « %s »" % t["reprise"]) if t["reprise"] else ""
        tours.append(
            '<div class="tour"><div class="q"><b>vous</b>%s</div>'
            '<div class="a"><span class="mot">%s</span>'
            '<span class="etiquette %s">%s</span>'
            '<span class="nm">%.1f ms%s</span></div>'
            '<div class="note">%s</div></div>'
            % (H.escape(t["message"]), H.escape(t["reponse"]), route, route,
               t["ms"], H.escape(reprise), H.escape(note)))
    compteurs = ""
    if juge:
        r = juge.get("resume", {})
        compteurs = (
            "<b>Deux compteurs, jamais confondus.</b>"
            "<table><tr><th>tache</th><th>chiffre</th><th>ce que c'est</th></tr>"
            "<tr><td>continuation (S22)</td><td>16 357 / 16 357</td>"
            "<td>decisions de continuation transcrites, argmax + logits</td></tr>"
            "<tr><td>conversation (S23)</td><td>A-qr %.1f %% · B-qr %.1f %% · refus %.1f %%</td>"
            "<td>paires tenues a part : copie exacte, reformulation, refus honnete</td></tr>"
            "</table><div style='margin-top:8px'>Tete seule sur A-qr : %.1f %%. "
            "Le 100 %% de continuation ne dit rien de la conversation, et ce chiffre-ci "
            "ne dit rien de la continuation.</div>"
            % (100 * r.get("A_qr_copie", 0), 100 * r.get("B_qr", 0),
               100 * r.get("refus", 0), 100 * r.get("tete_seule", 0)))
    fichier.write_text(
        PAGE.replace("__TOURS__", "\n".join(tours)).replace("__SEED__", str(seed))
            .replace("__DATE__", time.strftime("%d/%m/%Y %H:%M"))
            .replace("__COMPTEURS__", compteurs), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="S23 : la conversation complete")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("messages", nargs="*", default=None)
    a = ap.parse_args()
    torch.set_num_threads(1)

    paires, oracle, vocab, monde_ = charger()
    monde = TableMonde(monde_, vocab)
    chat_ = monde.par_nom.get(("le", "chat"))
    reprise = ("et il %s où ?" % chat_["verbe"]) if chat_ else "et il lit où ?"
    messages = a.messages or [reprise if m is None else m for m in TOURS]
    banque = BanqueReponses(paires, oracle, monde.stoi)
    cerveau = load_brain(S23 / ("cerveau_qr_seed%d.pt" % a.seed))
    cq = CerveauQR(cerveau, banque, monde, vocab)
    chat = ConversationQR(cq, vocab)
    for message in messages:
        t = chat.dire(message)
        print("> %s" % message)
        print("< %s   [%s]%s" % (t["reponse"], t["route"],
                                 ("  <- %s" % (t["detail"] or t.get("raison") or "")).rstrip()))
        print()

    session = {"schema": "numenia.s23.chat/1", "seed": a.seed, "tours": chat.tours}
    write_json(S23 / "chat_session.json", session)
    juge = None
    if (S23 / "juge.json").exists():
        juge = json.loads((S23 / "juge.json").read_text(encoding="utf-8"))
    rendre(session, a.seed, S23 / "chat.html", juge)
    print("[S23] ecrit data/lab/s23/chat.html et chat_session.json")


if __name__ == "__main__":
    main()
