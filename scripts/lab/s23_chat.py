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

La page porte les TROIS traductions de S23 (une semence = une traduction) : les
meme cinq tours y sont rendus cote a cote, avec la route de chaque reponse. Le
pied ne publie que les chiffres de S23 ; le compteur de continuation (S22) vit
au comptoir, ou il est nomme, et il ne mesure pas cette conversation (loi 9).

    python scripts/lab/s23_chat.py                 # les trois traductions
    python scripts/lab/s23_chat.py --seed 1        # une seule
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
from s23_comptoir import effectifs                                 # noqa: E402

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
 .a{padding:11px 16px;display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
 .a + .a{border-top:1px dashed var(--ligne)}
 .mot{font-size:15px}
 .etiquette{font-size:10.5px;border:1px solid var(--ligne);border-radius:20px;
            padding:1px 8px;color:var(--dim)}
 .seed{min-width:64px;text-align:center;border-color:#233043}
 .copie{color:var(--copie);border-color:#1d3a26}
 .regle{color:var(--regle);border-color:#3d3115}
 .tete{color:var(--tete);border-color:#17304d}
 .refus{color:var(--refus);border-color:#3d1515}
 .nm{color:var(--dim);font-size:11.5px;margin-left:auto}
 .note{color:var(--dim);font-size:11.5px;padding:9px 16px 12px;
       border-top:1px solid var(--ligne)}
 .pied{color:var(--dim);font-size:11.5px;border-top:1px solid var(--ligne);
       margin-top:22px;padding-top:12px;line-height:1.7}
 .pied b{color:var(--fg);font-weight:400}
 table{border-collapse:collapse;font-size:12px;margin:8px 0}
 td,th{border:1px solid var(--ligne);padding:4px 9px;text-align:left}
 th{color:var(--dim);font-weight:400}
 td.n{text-align:right}
</style></head><body>
<header>
 <h1>NUMENIA <span>· S23 · le correspondant</span></h1>
 <div class="sous">format [Q] ... [R] ... · la reponse du professeur, pas une continuation
  · __TRADUCTIONS__ · __DATE__</div>
</header>
<main>
__TOURS__
<div class="pied">
 __COMPTEURS__
</div>
</main></body></html>
"""


def _cell(bloc: dict) -> str:
    """Un taux du juge avec son effectif, sans recalculer de pourcentage a la main."""
    return "%.1f %% (%d/%d)" % (100 * bloc["exact_oracle"],
                                round(bloc["exact_oracle"] * bloc["n"]), bloc["n"])


def _note(tours: list[dict]) -> str:
    """La note d'un tour, prise sur la premiere traduction, sans doublon."""
    t = tours[0]
    detail = t["detail"] or t.get("raison") or ""
    bouts = [detail]
    # le detail peut deja nommer les mots inconnus : on ne les redit pas
    if t["inconnus"] and not all(mot in detail for mot in t["inconnus"]):
        bouts.append("mots hors couverture : " + ", ".join(t["inconnus"]))
    if t["reprise"]:
        bouts.append("reprend « %s »" % t["reprise"])
    return " · ".join(b for b in bouts if b)


def rendre(session: dict, fichier: Path, juge: dict | None,
           n: dict[str, int] | None) -> None:
    traductions = session["traductions"]
    blocs = []
    for i, message in enumerate(session["messages"]):
        lignes = []
        for trad in traductions:
            t = trad["tours"][i]
            lignes.append(
                '<div class="a"><span class="etiquette seed">seed %d</span>'
                '<span class="mot">%s</span>'
                '<span class="etiquette %s">%s</span>'
                '<span class="nm">%.1f ms</span></div>'
                % (trad["seed"], H.escape(t["reponse"]), t["route"], t["route"],
                   t["ms"]))
        reponses = {t["tours"][i]["reponse"] for t in traductions}
        if len(traductions) > 1:
            accord = ("les %d traductions repondent la meme chose"
                      % len(traductions)) if len(reponses) == 1 else \
                     ("reponses differentes entre traductions : %d formes"
                      % len(reponses))
        else:
            accord = ""
        note = _note([t["tours"][i] for t in traductions])
        blocs.append(
            '<div class="tour"><div class="q"><b>vous</b>%s</div>%s'
            '<div class="note">%s</div></div>'
            % (H.escape(message), "".join(lignes),
               H.escape(" · ".join(b for b in (note, accord) if b))))

    compteurs = ""
    if juge:
        seeds = juge.get("seeds") or []
        total = sum(n.values()) if n else 298
        lignes = [
            "<b>Ce que chaque traduction rend, mesure sur les %d paires (S23).</b>"
            % total,
            "<table><tr><th>traduction</th><th>A-qr copie</th>"
            "<th>A-qr hors copie</th><th>B-qr</th><th>refus</th>"
            "<th>tete seule</th></tr>",
        ]
        for s in seeds:
            lignes.append(
                "<tr><td>seed %d</td><td class='n'>%s</td><td class='n'>%s</td>"
                "<td class='n'>%s</td><td class='n'>%s</td>"
                "<td class='n'>%.1f %%</td></tr>"
                % (s["seed"], _cell(s["A_qr_copie"]),
                   _cell(s["A_qr_hors_copie"]), _cell(s["B_qr"]),
                   _cell(s["refus"]), 100 * s["tete_seule"]["exact_oracle"]))
        lignes.append("</table>")
        tete = [100 * s["tete_seule"]["exact_oracle"] for s in seeds]
        if tete:
            lignes.append(
                "<div>La <b>tete seule</b> — sans copie ni regle — va de %.1f %% "
                "a %.1f %% selon la traduction : c'est elle qui montre que les "
                "poids n'ont pas appris a repondre, et que ce sont la table et "
                "les regles qui repondent.</div>" % (min(tete), max(tete)))
        if n:
            lignes.append(
                "<div>Effectifs lus dans <code>oracle-qr.json</code> et recoupes "
                "avec <code>juge.json</code> : %d + %d + %d + %d = %d questions.</div>"
                % (n["A_qr_copie"], n["A_qr_hors_copie"], n["B_qr"], n["refus"],
                   sum(n.values())))
        lignes.append(
            "<div>Le compteur de <b>continuation</b> (S22, 16 357/16 357) reste au "
            "comptoir, nomme : il ne mesure pas cette conversation (loi 9).</div>")
        compteurs = "".join(lignes)

    fichier.write_text(
        PAGE.replace("__TOURS__", "\n".join(blocs))
            .replace("__TRADUCTIONS__", "%d traduction%s"
                     % (len(traductions), "s" if len(traductions) > 1 else ""))
            .replace("__DATE__", time.strftime("%d/%m/%Y %H:%M"))
            .replace("__COMPTEURS__", compteurs), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="S23 : la conversation complete")
    ap.add_argument("--seed", type=int, default=None,
                    help="une seule traduction (defaut : toutes celles presentes)")
    ap.add_argument("messages", nargs="*", default=None)
    a = ap.parse_args()
    torch.set_num_threads(1)

    paires, oracle_qr, vocab, monde_ = charger()
    monde = TableMonde(monde_, vocab)
    chat_ = monde.par_nom.get(("le", "chat"))
    reprise = ("et il %s où ?" % chat_["verbe"]) if chat_ else "et il lit où ?"
    messages = a.messages or [reprise if m is None else m for m in TOURS]
    banque = BanqueReponses(paires, oracle_qr, monde.stoi)

    if a.seed is not None:
        seeds = [a.seed]
    else:
        seeds = sorted(int(p.stem.rsplit("seed", 1)[1])
                       for p in S23.glob("cerveau_qr_seed*.pt"))
    if not seeds:
        raise SystemExit("aucun cerveau_qr_seed*.pt : lancer s23_cerveau.py d'abord")

    traductions = []
    for seed in seeds:
        chemin = S23 / ("cerveau_qr_seed%d.pt" % seed)
        if not chemin.exists():
            raise SystemExit("checkpoint absent : %s" % chemin)
        cerveau = load_brain(chemin)
        chat = ConversationQR(CerveauQR(cerveau, banque, monde, vocab), vocab)
        print("[S23] traduction seed %d" % seed)
        for message in messages:
            t = chat.dire(message)
            print("> %s" % message)
            print("< %s   [%s]%s" % (t["reponse"], t["route"],
                                     ("  <- %s" % (t["detail"] or t.get("raison") or "")).rstrip()))
        print()
        traductions.append({"seed": seed, "fichier": chemin.name, "tours": chat.tours})

    session = {"schema": "numenia.s23.chat/2", "messages": messages,
               "traductions": traductions}
    write_json(S23 / "chat_session.json", session)

    juge = None
    if (S23 / "juge.json").exists():
        juge = json.loads((S23 / "juge.json").read_text(encoding="utf-8"))
    n = None
    oracle_brut = S23 / "oracle-qr.json"
    if juge and oracle_brut.exists():
        n = effectifs(juge, json.loads(oracle_brut.read_text(encoding="utf-8")))
    rendre(session, S23 / "chat.html", juge, n)
    print("[S23] ecrit data/lab/s23/chat.html et chat_session.json (%d traduction%s)"
          % (len(traductions), "s" if len(traductions) > 1 else ""))


if __name__ == "__main__":
    main()
