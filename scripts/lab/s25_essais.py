#!/usr/bin/env python3
"""S25 phase 4 -- LES ESSAIS LIBRES : social, code, et une suite suivie.

Les 473 questions de l'oracle mesurent ce que le maitre repond QUAND ON LUI
DONNE LES FAITS. Elles ne disent rien de trois choses que l'utilisateur demande
maintenant :

    SOCIAL   « bonjour », « ca va et toi ? », « tu t'appelles comment ? » --
             la conversation n'est pas une table de faits.
    CODE     ecrire une fonction, expliquer une boucle, corriger une erreur --
             un savoir que le monde S25 ne contient pas du tout.
    SUITE    six tours qui s'enchainent, ou chaque tour depend du precedent
             (« et le chat ? », « qui lit la-bas ? ») -- la memoire du tour.

Trois cerveaux du projet repondent HORS-LIGNE (aucun appel) : DOUBLE (copie du
maitre elu + regles), ANCIEN (copie de Qwen-0.5, S24), VIVANT-1 (tete seule).
Le PROF repond en direct (Qwen2.5-7B) sous une consigne LIBRE, publiee ici :
ce n'est plus « reponds avec les connaissances », c'est « reponds ».

La barriere reste la regle : la phase `essais_libres` est publiee AVANT le
premier appel (`s25_barriere.py ajouter essais_libres 20 --pourquoi ...`), et
`Prof.generer` est le seul chemin. `--sans-prof` rejoue tout sans depenser.

    python scripts/lab/s25_essais.py --sans-prof   # 0 appel, mise au point
    python scripts/lab/s25_essais.py               # 20 appels publies
"""
from __future__ import annotations

import argparse
import html as H
import json
import re
import sys
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                     # noqa: E402
from s25_barriere import Prof                                         # noqa: E402
from s25_chat import construire_doubles, lire_questions                # noqa: E402
from s25_double import charger_monde_et_vocab                          # noqa: E402

LAB = ROOT / "data" / "lab"
S25 = LAB / "s25"
PHASE = "essais_libres"
# Correction d'instrument, publiee : sous la consigne LIBRE le professeur refuse
# en disant « je ne dispose pas de contexte suffisant », et non « je ne sais
# pas ». Le juge ne comptait pas ces mots comme un refus : il marquait « faux »
# deux refus honnetes et « juste » un refus qui citait le mot cherche (« Où se
# situe le chat ... ? »). On ne rejoue rien : les textes payes sont rejuges.
# « je n'ai pas » seul est retire : il faisait passer « je n'ai pas de nom
# propre » (une vraie reponse sociale) pour un refus. Un refus se reconnait a sa
# formule de refus, pas a une negation.
REFUS = ("je ne sais pas", "je ne sais", "inconnu",
         "je ne dispose pas", "pas de contexte", "je ne connais pas",
         "je n'ai pas d'information")

# La consigne libre : celle des essais, pas celle de l'examen. Publiee pour que
# le lecteur sache sous quel contrat le professeur a repondu.
SYSTEME_LIBRE = (
    "Tu es un professeur de francais, utile et honnete. Reponds brievement, en "
    "francais, a ce qu'on te demande. Si tu ne sais pas, dis-le."
)

SOCIAL = (
    "bonjour !",
    "bonjour, ça va ?",
    "ça va et toi ?",
    "comment tu t'appelles ?",
    "tu es un robot ?",
    "tu peux m'aider ?",
    "merci beaucoup !",
    "au revoir !",
)

# Les questions de code sont ecrites en francais naturel. Les deux formes qui
# touchent le monde (« combien deux et trois ? ») sont ecrites avec le
# vocabulaire du corpus : une question hors vocabulaire ferait refuser la copie
# pour la mauvaise raison, et le refus mesurerait l'instrument, pas l'eleve.
CODE = (
    "écris une fonction python qui additionne deux nombres.",
    "qu'est-ce qu'une boucle for ?",
    "à quoi sert git commit ?",
    "combien deux et trois ?",
    "corrige cette erreur : NameError: name 'x' is not defined",
    "quelle est la différence entre une liste et un dictionnaire en python ?",
)

# Six tours : le tour 3 est un fait du monde (copie exacte du corpus), le 4
# renvoie au tour 3 par « et », le 5 renvoie au lieu du tour 4 par « là où ».
# Le 6 ferme la conversation. Seul le professeur, qui a l'historique, peut
# repondre au 4 et au 5 en s'appuyant sur les tours precedents.
SUITE = (
    ("bonjour", None),
    ("ça va et toi ?", None),
    ("où est le père ?", "sous la table."),
    ("et le chat ?", "dans la chambre."),
    ("qui lit là où est le chat ?", "le chat."),
    ("merci, au revoir", None),
)

CODE_MOTS = re.compile(r"```|\bdef \b|\bprint\(|\bfor \b|\breturn\b|\bgit \b|\bliste\b")


def refuse(texte: str) -> bool:
    t = " ".join(texte.lower().split())
    return any(r in t for r in REFUS)


def cle(attendu: str) -> str:
    return attendu.strip(" .").split()[-1].lower()


def juger(texte: str, attendu: str | None) -> str:
    """muet / juste / faux / parle. `attendu` None = question sociale."""
    if not texte or texte == "—":
        return "muet"
    if attendu is None:
        return "muet" if refuse(texte) else "parle"
    if refuse(texte):
        return "muet"
    return "juste" if cle(attendu) in texte.lower() else "faux"


def demander(doubles: dict, message: str, routes=("copie", "refus", "regle", "tete")) -> dict:
    tokens = lire_questions(message)
    out = {}
    for nom in ("DOUBLE", "ANCIEN", "VIVANT-1"):
        d = doubles[nom]
        r = d.repondre(tokens, routes=("tete",) if nom == "VIVANT-1" else routes)
        texte = " ".join(r["reponse"])
        out[nom] = {"reponse": texte or "—", "route": r["route"],
                    "detail": r["detail"] or (r.get("raison") or "")}
    out["tokens"] = tokens
    return out


def user_libre(question: str, historique: str, libre: bool = True) -> str:
    if not libre or not historique:
        return "Question : %s\nReponse :" % question
    return ("Conversation jusque-la :\n%s\n\nQuestion : %s\nReponse :"
            % (historique, question))


def essai_prof(message: str, historique: str, max_tokens: int, sans_prof: bool) -> dict:
    if sans_prof:
        return {"texte": "—", "secondes": 0.0, "tokens_generes": 0, "appele": False}
    p = Prof("C1", phase=PHASE)
    r = p.generer(SYSTEME_LIBRE, user_libre(message, historique), max_tokens)
    r["appele"] = True
    return r


def resumer(lignes: list[dict]) -> dict:
    compte = {}
    for nom in ("PROF", "DOUBLE", "ANCIEN", "VIVANT-1"):
        c = {"muet": 0, "juste": 0, "faux": 0, "parle": 0}
        for l in lignes:
            c[l["verdicts"][nom]] += 1
        compte[nom] = c
    return compte


def faire(sans_prof: bool) -> dict:
    torch.set_num_threads(1)
    doubles, _archive, e, info = construire_doubles()
    _election = json.loads((S25 / "election.json").read_text(encoding="utf-8"))
    _monde, _vocab = charger_monde_et_vocab()

    groupes = []
    # -- SOCIAL ------------------------------------------------------------
    lignes = []
    for q in SOCIAL:
        locaux = demander(doubles, q)
        prof = essai_prof(q, "", 32, sans_prof)
        verdicts = {n: juger(locaux[n]["reponse"], None) for n in ("DOUBLE", "ANCIEN", "VIVANT-1")}
        verdicts["PROF"] = juger(prof["texte"], None) if prof["appele"] else "muet"
        lignes.append({"question": q, "tokens": locaux["tokens"], "locaux": locaux,
                       "prof": prof, "attendu": None, "verdicts": verdicts})
    groupes.append({"groupe": "social", "titre": "On lui parle : est-ce qu'il repond ?",
                    "lignes": lignes, "compte": resumer(lignes)})

    # -- CODE --------------------------------------------------------------
    lignes = []
    for q in CODE:
        locaux = demander(doubles, q)
        prof = essai_prof(q, "", 96, sans_prof)
        attendu = None
        if q.startswith("combien"):
            attendu = "cinq."          # la seule question de code qui soit un fait du monde
        verdicts = {n: juger(locaux[n]["reponse"], attendu)
                    for n in ("DOUBLE", "ANCIEN", "VIVANT-1")}
        verdicts["PROF"] = juger(prof["texte"], attendu) if prof["appele"] else "muet"
        lignes.append({"question": q, "tokens": locaux["tokens"], "locaux": locaux,
                       "prof": prof, "attendu": attendu, "verdicts": verdicts,
                       "code_ecrit": bool(CODE_MOTS.search(prof["texte"]))})
    groupes.append({"groupe": "code", "titre": "Du code : un savoir que le monde ne contient pas",
                    "lignes": lignes, "compte": resumer(lignes),
                    "prof_ecrit_du_code": sum(1 for l in lignes if l["code_ecrit"])})

    # -- SUITE -------------------------------------------------------------
    lignes = []
    historique = []
    for tour, (q, attendu) in enumerate(SUITE, 1):
        locaux = demander(doubles, q)
        prof = essai_prof(q, "\n".join(historique[-8:]), 48, sans_prof)
        verdicts = {n: juger(locaux[n]["reponse"], attendu)
                    for n in ("DOUBLE", "ANCIEN", "VIVANT-1")}
        verdicts["PROF"] = juger(prof["texte"], attendu) if prof["appele"] else "muet"
        lignes.append({"tour": tour, "question": q, "tokens": locaux["tokens"],
                       "locaux": locaux, "prof": prof, "attendu": attendu,
                       "verdicts": verdicts, "contexte": len(historique)})
        historique += ["vous : %s" % q, "prof : %s" % prof["texte"]]
    groupes.append({"groupe": "suite", "titre": "Une suite : chaque tour depend du precedent",
                    "lignes": lignes, "compte": resumer(lignes)})

    return {
        "schema": "numenia.s25.essais/1",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "professeur": e["nom"], "tag": e["tag"], "phase": PHASE,
        "consigne_libre": SYSTEME_LIBRE,
        "determinisme": {"temperature": 0.0, "seed": 42, "top_k": 1},
        "sans_prof": sans_prof,
        "election_examen": {k: next((c for c in _election["classement"]
                                      if c["candidat"] == e["code"]), {}).get(k)
                            for k in ("exact_n", "inventions", "refus_honnetes")},
        "relais": info,
        "groupes": groupes,
        "appels": 0 if sans_prof else sum(len(g["lignes"]) for g in groupes),
    }


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S25 - essais libres</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;
       --juste:#3fb950;--faux:#f85149;--muet:#8b98a5;--parle:#58a6ff}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:32px 28px 14px}
 h1{margin:0;font-size:17px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:20px 28px;max-width:1120px}
 h2{font-size:12px;letter-spacing:.12em;color:var(--dim);text-transform:uppercase;
    font-weight:400;margin:28px 0 4px}
 .note{color:var(--dim);font-size:11.5px;margin:0 0 10px}
 table{border-collapse:collapse;font-size:12px;margin:8px 0;width:100%}
 td,th{border:1px solid var(--ligne);padding:6px 9px;text-align:left;vertical-align:top}
 th{color:var(--dim);font-weight:400}
 td.q{width:30%}
 .v{white-space:nowrap;font-size:11px;border:1px solid var(--ligne);
    border-radius:20px;padding:1px 7px}
 .juste{color:var(--juste);border-color:#1d3a26}
 .faux{color:var(--faux);border-color:#3d1515}
 .muet{color:var(--muet)}
 .parle{color:var(--parle);border-color:#17304d}
 .rep{color:var(--fg);font-size:11.5px;display:block;margin-top:4px;white-space:pre-wrap}
 .prof{color:var(--dim);font-size:11px}
 .pied{color:var(--dim);font-size:11.5px;border-top:1px solid var(--ligne);
       margin-top:26px;padding-top:12px;line-height:1.75}
 .pied b{color:var(--fg);font-weight:400}
</style></head><body>
<header>
 <h1>NUMENIA <span>· S25 · phase 4 · essais libres</span></h1>
 <div class="sous">PROF __PROF__ · __DATE__ · consigne libre · temperature 0, seed 42,
  top_k 1 · __APPELS__ appels</div>
</header>
<main>
__CORPS__
<div class="pied">
 <b>Ce que la page mesure.</b> Trois cerveaux du projet repondent hors-ligne a la
 meme question que le professeur : le DOUBLE (copie du maitre elu), l'ANCIEN
 (copie de Qwen-0.5) et VIVANT-1 (une tete seule). <b>muet</b> = refus honnete,
 <b>juste</b> = le mot attendu est present, <b>faux</b> = il parle sans le mot
 attendu, <b>parle</b> = il repond a une question sociale (hors monde, donc non
 jugeable). Le professeur, lui, repond sous une consigne libre : « reponds », et
   non plus « reponds avec les connaissances ».
  <div>__JUGE__</div>
</div>
</main></body></html>
"""


def rendre(session: dict) -> str:
    corps = []
    for g in session["groupes"]:
        t = ["<h2>%s</h2><p class='note'>%s</p>" % (H.escape(g["groupe"].upper()),
                                                    H.escape(g["titre"]))]
        t.append("<table><tr><th>question</th><th>PROF (en direct)</th>"
                 "<th>DOUBLE</th><th>ANCIEN</th><th>VIVANT-1</th></tr>")
        for l in g["lignes"]:
            cl = l["locaux"]
            cellules = []
            for nom in ("DOUBLE", "ANCIEN", "VIVANT-1"):
                cellules.append("<td><span class='v %s'>%s</span>"
                                "<span class='rep'>%s</span>"
                                "<span class='prof'>route %s</span></td>"
                                % (l["verdicts"][nom], l["verdicts"][nom],
                                   H.escape(cl[nom]["reponse"]), H.escape(cl[nom]["route"])))
            t.append("<tr><td class='q'>%s%s</td><td><span class='v %s'>%s</span>"
                     "<span class='rep'>%s</span><span class='prof'>%.2f s · %d tokens</span></td>%s</tr>"
                     % (H.escape(l["question"]),
                        ("<span class='prof'>attendu : %s</span>" % H.escape(l["attendu"])
                         if l.get("attendu") else ""),
                        l["verdicts"]["PROF"], l["verdicts"]["PROF"],
                        H.escape(l["prof"]["texte"]), l["prof"]["secondes"],
                        l["prof"]["tokens_generes"], "".join(cellules)))
        t.append("</table>")
        c = g["compte"]
        t.append("<table><tr><th>bilan</th><th>muet</th><th>juste</th><th>faux</th>"
                 "<th>parle</th></tr>")
        for nom in ("PROF", "DOUBLE", "ANCIEN", "VIVANT-1"):
            t.append("<tr><td><b>%s</b></td><td>%d</td><td>%d</td><td>%d</td><td>%d</td></tr>"
                     % (nom, c[nom]["muet"], c[nom]["juste"], c[nom]["faux"], c[nom]["parle"]))
        t.append("</table>")
        corps.append("".join(t))
    j = session.get("juge")
    note_juge = ("" if not j else
                 "<b>Jugement rejoue</b> le %s, sans un appel : sous la consigne libre "
                 "le professeur refuse en disant « je ne dispose pas de contexte "
                 "suffisant », ces mots sont entres dans le refus, et un refus ne "
                 "peut plus etre marque « juste » parce qu'il cite le mot cherche."
                 % j["rejuge"].replace("T", " "))
    return (PAGE.replace("__CORPS__", "".join(corps))
            .replace("__JUGE__", note_juge)
            .replace("__PROF__", H.escape(session["professeur"]))
            .replace("__DATE__", session["date"].replace("T", " "))
            .replace("__APPELS__", str(session["appels"])))


def rejuger(session: dict) -> dict:
    """Rejoue le JUGEMENT sur les textes deja payes : aucun appel au professeur."""
    for g in session["groupes"]:
        for l in g["lignes"]:
            v = {n: juger(l["locaux"][n]["reponse"], l["attendu"])
                 for n in ("DOUBLE", "ANCIEN", "VIVANT-1")}
            v["PROF"] = juger(l["prof"]["texte"], l["attendu"]) if l["prof"]["appele"] else "muet"
            l["verdicts"] = v
        g["compte"] = resumer(g["lignes"])
    session["juge"] = {
        "rejuge": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "appels_supplementaires": 0,
        "pourquoi": ("sous la consigne libre le professeur refuse en disant « je ne "
                     "dispose pas de contexte suffisant » : ces mots entrent dans le "
                     "refus, et un refus ne peut plus etre marque « juste » parce qu'il "
                     "cite le mot cherche"),
        "mots_de_refus": list(REFUS),
    }
    return session


def main() -> None:
    ap = argparse.ArgumentParser(description="S25 phase 4 : essais libres")
    ap.add_argument("--sans-prof", action="store_true",
                    help="rejoue tout hors-ligne, sans depenser un appel")
    ap.add_argument("--rejuger", action="store_true",
                    help="rejoue seulement le jugement sur les textes deja payes")
    a = ap.parse_args()
    if a.rejuger:
        session = rejuger(json.loads((S25 / "essais.json").read_text(encoding="utf-8")))
        write_json(S25 / "essais.json", session)
        (S25 / "essais.html").write_text(rendre(session), encoding="utf-8")
        for g in session["groupes"]:
            c = g["compte"]
            print("%-7s " % g["groupe"] + " | ".join(
                "%s muet %d juste %d faux %d parle %d"
                % (n, c[n]["muet"], c[n]["juste"], c[n]["faux"], c[n]["parle"])
                for n in ("PROF", "DOUBLE", "ANCIEN", "VIVANT-1")))
        return
    session = faire(a.sans_prof)
    write_json(S25 / "essais.json", session)
    for g in session["groupes"]:
        print("\n== %s -- %s" % (g["groupe"].upper(), g["titre"]))
        for l in g["lignes"]:
            print("> %s" % l["question"])
            print("   %-9s [%-6s] %s" % ("PROF", l["verdicts"]["PROF"],
                                         l["prof"]["texte"].replace("\n", " ⏎ ")[:220]))
            for nom in ("DOUBLE", "ANCIEN", "VIVANT-1"):
                print("   %-9s [%-6s] %s" % (nom, l["verdicts"][nom],
                                             l["locaux"][nom]["reponse"][:110]))
        c = g["compte"]
        print("   bilan : " + " | ".join(
            "%s muet %d juste %d faux %d parle %d" % (n, c[n]["muet"], c[n]["juste"],
                                                      c[n]["faux"], c[n]["parle"])
            for n in ("PROF", "DOUBLE", "ANCIEN", "VIVANT-1")))
    (S25 / "essais.html").write_text(rendre(session), encoding="utf-8")
    print("\n[essais] %d appels PROF, ecrit data/lab/s25/essais.html"
          % session["appels"])


if __name__ == "__main__":
    main()
