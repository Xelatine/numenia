#!/usr/bin/env python3
"""S24 phase 3 (F1) -- LE CHAT DU POINT ZERO, ET SA PAGE.

Le chat du double ne raisonne pas : il COPIE. Chaque tour est une question du
corpus, et la reponse affichee est celle de l'oracle, mot pour mot, avec sa
provenance (id de la paire, zone, split). C'est la difference avec S23 : la
regle ne repond plus sur le corpus, et le refus n'est plus une decision du
cerveau -- quand le maitre a refuse, le double refuse parce qu'il copie.

Sept tours, chacun avec ce qu'il montre :

    1. « salut ? »              la salutation du maitre
    2. « ou est le chat ? »     un fait vu
    3. « et il lit ou ? »       la coreference (le tour precedent) puis la copie
    4. « sept et huit ? »       la somme, copiee -- pas calculee
    5. « ou est la licorne ? »  hors savoir : le maitre a dit « je ne sais pas »
    6. « le loup est ou ? »     le maitre s'est trompe : le double copie l'erreur
    7. « ou est le chien ? »    une entite tenue : jamais apprise, copiee quand meme

    python scripts/lab/s24_chat.py
"""
from __future__ import annotations

import html as H
import json
import sys
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                # noqa: E402
from repaired_mycelia import load_brain                          # noqa: E402
from s23_cerveau import TableMonde, charger as charger_s23       # noqa: E402
from s24_double import Double, construire_relais                 # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"

TOURS = (
    ("salut ?", "la salutation du maitre"),
    ("où est le chat ?", "un fait vu par le cerveau"),
    ("et il lit où ?", "la coreference du tour precedent, puis la copie"),
    ("sept et huit ?", "une somme copiee, pas calculee"),
    ("où est la licorne ?", "hors savoir : le maitre a refuse"),
    ("le loup est où ?", "le maitre se trompe : le double copie l'erreur"),
    ("où est le chien ?", "une entite tenue, jamais apprise, copiee quand meme"),
)


class ChatDouble:
    """Le double + la memoire du tour precedent (la seule chose qui n'est pas copiee)."""

    def __init__(self, double: Double) -> None:
        self.double = double
        self.tours: list[dict] = []
        self.derniere_entite: list[str] | None = None

    def dire(self, message: str) -> dict:
        t0 = time.perf_counter()
        tokens = [t for t in message.strip().split() if t]
        if tokens and tokens[-1] != "?":
            tokens.append("?")
        repris = None
        if self.derniere_entite and tokens[:2] in (["et", "il"], ["et", "elle"]):
            verbe = tokens[2] if len(tokens) > 2 else ""
            if verbe:
                repris = list(self.derniere_entite)
                tokens = [self.derniere_entite[0], self.derniere_entite[1], verbe,
                          "où", "?"]
        reponse = self.double.repondre(tokens)
        for i in range(len(tokens) - 1):
            if tokens[i] in ("le", "la") and (tokens[i], tokens[i + 1]) in \
                    self.double.monde.par_nom:
                self.derniere_entite = [tokens[i], tokens[i + 1]]
                break
        ligne = reponse.get("ligne")
        tour = {
            "message": message,
            "question_effective": " ".join(tokens),
            "reprise": " ".join(repris) if repris else None,
            "reponse": " ".join(reponse["reponse"]),
            "route": reponse["route"],
            "detail": reponse["detail"],
            "id": ligne["id"] if ligne else None,
            "zone": ligne["zone"] if ligne else None,
            "split": ligne["split"] if ligne else None,
            "accord_au_monde": ligne["accord"] if ligne else None,
            "texte_brut": ligne["texte_brut"] if ligne else None,
            "inconnus": reponse["inconnus"],
            "raison": reponse.get("raison"),
            "ms": round(1000 * (time.perf_counter() - t0), 2),
        }
        self.tours.append(tour)
        return tour


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S24 — le double</title>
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
 .a{padding:12px 16px;display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
 .mot{font-size:15px}
 .etiquette{font-size:10.5px;border:1px solid var(--ligne);border-radius:20px;
            padding:1px 8px;color:var(--dim)}
 .copie{color:var(--copie);border-color:#1d3a26}
 .regle{color:var(--regle);border-color:#3d3115}
 .tete{color:var(--tete);border-color:#17304d}
 .refus{color:var(--refus);border-color:#3d1515}
 .nm{color:var(--dim);font-size:11.5px;margin-left:auto}
 .note{color:var(--dim);font-size:11.5px;padding:0 16px 12px;line-height:1.7}
 .pied{color:var(--dim);font-size:11.5px;border-top:1px solid var(--ligne);
       margin-top:22px;padding-top:12px;line-height:1.7}
 .pied b{color:var(--fg);font-weight:400}
 table{border-collapse:collapse;font-size:12px;margin:8px 0}
 td,th{border:1px solid var(--ligne);padding:4px 9px;text-align:left}
 th{color:var(--dim);font-weight:400}
 td.n{text-align:right}
</style></head><body>
<header>
 <h1>NUMENIA <span>· S24 · le double</span></h1>
 <div class="sous">copie litterale de l'oracle, avant toute regle · __IDENTITE__
  · point zero __EMPREINTE__ · __DATE__</div>
</header>
<main>
__TOURS__
<div class="pied">
 __COMPTEURS__
</div>
</main></body></html>
"""


def tours_note(tour: dict, caption: str) -> str:
    """Ce que le tour montre, pris dans les faits du tour (aucune phrase codee en dur)."""
    bouts = [caption]
    if tour["reprise"]:
        bouts.append("reprend « %s »" % tour["reprise"])
    if tour["id"]:
        bouts.append("paire %s (%s/%s)" % (tour["id"], tour["zone"], tour["split"]))
    if tour["accord_au_monde"] is False and tour["zone"] != "refus":
        bouts.append("le maitre s'ecarte du monde : le double copie le maitre")
    if tour["zone"] == "refus" and tour["texte_brut"]:
        bouts.append("texte brut du maitre : « %s » — la reponse retenue est le refus"
                     % tour["texte_brut"][:80])
    if tour["raison"]:
        bouts.append(tour["raison"])
    return " · ".join(b for b in bouts if b)


def rendre(session: dict, juge: dict | None, derive: dict | None) -> tuple[str, str]:
    blocs = []
    for i, tour in enumerate(session["tours"]):
        blocs.append(
            '<div class="tour"><div class="q"><b>vous</b>%s</div>'
            '<div class="a"><span class="etiquette %s">%s</span>'
            '<span class="mot">%s</span>'
            '<span class="etiquette">%s</span>'
            '<span class="nm">%.1f ms</span></div>'
            '<div class="note">%s</div></div>'
            % (H.escape(tour["message"]), tour["route"], tour["route"],
               H.escape(tour["reponse"]), H.escape(tour["detail"] or "—"),
               tour["ms"], H.escape(tours_note(tour, session["tours_attendus"][i][1]))))

    lignes = []
    if juge:
        lignes.append("<b>Le juge du pas zero : %d/%d mot-a-mot, binaire par question.</b>"
                      % (juge["identiques"], juge["n"]))
        lignes.append("<table><tr><th>zone</th><th>identiques</th><th>n</th>"
                      "<th>taux</th></tr>")
        for zone, bloc in juge["par_zone"].items():
            lignes.append("<tr><td>%s</td><td class='n'>%d</td><td class='n'>%d</td>"
                          "<td class='n'>%.1f %%</td></tr>"
                          % (zone, bloc["identiques"], bloc["n"], 100 * bloc["taux"]))
        lignes.append("</table>")
        lignes.append("<div>Le relais porte les 298 paires : %s. Les routes sont "
                      "%s — la copie a repondu seule.</div>"
                      % (", ".join("%s %d" % (k, v) for k, v in juge["relais"]["par_zone"].items()),
                         ", ".join("%s %d" % (k, v) for k, v in juge["routes"].items())))
        lignes.append("<div>Empreinte du point zero : <code>%s</code>.</div>"
                      % juge["empreinte"])
    if derive:
        lignes.append("<b>La derive du vivant contre ce point zero (V2), trois "
                      "chiffres par pas.</b>")
        lignes.append("<table><tr><th>pas de vie</th><th>identique</th>"
                      "<th>change et exact au monde</th><th>change et faux</th>"
                      "<th>maitre corrige (par semence, puis total)</th></tr>")
        for bloc in derive["resume"]:
            par_semence = " · ".join("%d" % v for v in
                                     bloc["maitre_corriges_par_semence"].values())
            lignes.append("<tr><td>%d</td><td class='n'>%.1f %% (%d)</td>"
                          "<td class='n'>%.1f %% (%d)</td><td class='n'>%.1f %% (%d)</td>"
                          "<td class='n'>%s · %d/%d</td></tr>"
                          % (bloc["pas"], 100 * bloc["taux"]["identique"], bloc["identique"],
                             100 * bloc["taux"]["corrige"], bloc["corrige"],
                             100 * bloc["taux"]["faux"], bloc["faux"],
                             par_semence, bloc["maitre_corriges"], bloc["maitre_occasions"]))
        lignes.append("</table>")
        rb = derive["rollback"]
        lignes.append("<div>Rollback : %s. Le double complet, copie en tete, redit le "
                      "point zero a chaque pas : %s.</div>"
                      % ("bit-exact pour les semences " + ", ".join(sorted(rb))
                         if derive["stabilite"]["rollback_bit_exact"] else "ECHEC",
                         "oui" if all(d["identique"] == d["n"] for d in derive["double"])
                         else "non"))
    lignes.append("<div>Le compteur de <b>continuation</b> (S22) et celui de "
                  "<b>conversation</b> (S23) restent au comptoir, nommes : ce chat "
                  "mesure l'identite du double, pas eux (loi 9).</div>")
    return "".join(blocs), "".join(lignes)


def main() -> None:
    torch.set_num_threads(1)
    paires, oracle, vocab, monde_ = charger_s23()
    monde = TableMonde(monde_, vocab)
    relais = construire_relais(paires, oracle)
    cerveau = load_brain(S23 / "cerveau_qr_seed1.pt")
    chat = ChatDouble(Double(relais, monde, vocab, cerveau=cerveau))

    for message, caption in TOURS:
        tour = chat.dire(message)
        print("> %s" % message)
        print("< %s   [%s] %s   (%s)" % (tour["reponse"], tour["route"],
                                         tour["detail"] or "", caption))
    print()

    session = {"schema": "numenia.s24.chat/1",
               "messages": [m for m, _ in TOURS],
               "tours_attendus": [list(t) for t in TOURS],
               "tours": chat.tours}
    write_json(S24 / "chat_session.json", session)

    juge = json.loads((S24 / "juge_point_zero.json").read_text(encoding="utf-8")) \
        if (S24 / "juge_point_zero.json").exists() else None
    derive = json.loads((S24 / "derive.json").read_text(encoding="utf-8")) \
        if (S24 / "derive.json").exists() else None
    empreinte = (json.loads((S24 / "point-zero" / "etat.json").read_text(encoding="utf-8"))
                 ["empreinte"][:16]) if (S24 / "point-zero" / "etat.json").exists() else "?"
    identite = ("%d/%d mot-a-mot" % (juge["identiques"], juge["n"])) if juge else "point zero non juge"
    blocs, compteurs = rendre(session, juge, derive)
    page = (PAGE.replace("__TOURS__", blocs)
        .replace("__COMPTEURS__", compteurs)
        .replace("__IDENTITE__", identite)
        .replace("__EMPREINTE__", empreinte)
        .replace("__DATE__", time.strftime("%d/%m/%Y %H:%M")))
    (S24 / "chat.html").write_text(page, encoding="utf-8")
    print("[F1] ecrit data/lab/s24/chat.html et chat_session.json (%d tours)"
          % len(chat.tours))


if __name__ == "__main__":
    main()
