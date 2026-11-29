#!/usr/bin/env python3
"""S25 phase 3 (C1, C2, C3) -- LE CHAT RENOMME : qui parle, et de qui il a appris.

C1 -- LE MENU. Les cerveaux du projet portaient des codes (D, A, B, seed1, S15).
Le menu les nomme :

    PROF        le professeur embauché (la source)
    DOUBLE      le double S25 : copie du maître élu, puis règles
    VIVANT-1/2/3  les trois cerveaux vivants de S24 (v319)
    TEMOIN      le témoin B/seed1 : même taille, jamais la tâche
    ANCIEN      le double S24 : copie de Qwen-0.5
    QWEN-0.5    le maître sortant

Les anciens codes restent en alias (`D`, `A`, `B`, `P`, `C1`, `Q0`, `V1..V3`) :
renommer n'efface pas l'histoire.

C2 -- TROIS ÉTIQUETTES PAR RÉPONSE. Nom simple · version du professeur · route.
Plus jamais une réponse sans dire qui parle et de qui il l'a apprise.

C3 -- LE COMPTOIR À DEUX PROFESSEURS. Chaque pourcentage porte le nom du maître
dont il vient ; les deux lignes coexistent.

    python scripts/lab/s25_chat.py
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
from s23_cerveau import TableMonde as TableMonde23, charger as charger_s23  # noqa: E402
from s24_double import Double as Double24, Relais, construire_relais      # noqa: E402
from s25_double import (Double, TableMonde25, charger_monde_et_vocab,      # noqa: E402
                        election, lignes_corpus, lignes_examen, unir)

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"
S25 = LAB / "s25"
PZ = S25 / "point-zero"

# C1 -- le menu, et les alias qui gardent les anciens codes
MENU = (
    {"nom": "PROF", "role": "le professeur embauché : la source du nouveau double",
     "alias": "P · C1 · C2", "appris_de": "lui-même", "organe": "modèle local"},
    {"nom": "DOUBLE", "role": "le double S25 : copie du maître élu, puis règles",
     "alias": "D", "appris_de": "PROF", "organe": "copie + règles"},
    {"nom": "VIVANT-1", "role": "cerveau vivant S24, semence 1 (v319)",
     "alias": "V1 · seed1", "appris_de": "Qwen-0.5 (S23)", "organe": "tête seule"},
    {"nom": "VIVANT-2", "role": "cerveau vivant S24, semence 2 (v319)",
     "alias": "V2 · seed2", "appris_de": "Qwen-0.5 (S23)", "organe": "tête seule"},
    {"nom": "VIVANT-3", "role": "cerveau vivant S24, semence 3 (v319)",
     "alias": "V3 · seed3", "appris_de": "Qwen-0.5 (S23)", "organe": "tête seule"},
    {"nom": "TEMOIN", "role": "témoin B/seed1 : même taille, jamais la tâche",
     "alias": "B · seed1", "appris_de": "aucun", "organe": "tête seule"},
    {"nom": "ANCIEN", "role": "le double S24 : copie de Qwen-0.5",
     "alias": "A · S24", "appris_de": "Qwen-0.5", "organe": "copie + règles"},
    {"nom": "QWEN-0.5", "role": "le maître sortant",
     "alias": "Q0 · Qwen", "appris_de": "lui-même", "organe": "modèle local"},
)

TOURS = (
    ("où est le chat ?", "un fait que l'ancien monde connaissait", "dans la chambre."),
    ("que porte le facteur ?", "la relation neuve (`porte`) et une entité neuve", "le foulard."),
    ("qui nage là où est le père ?", "deux faits enchaînés : le lieu du père, puis qui y nage",
     "le jardinier."),
    ("le loup et le renard sont-ils au même endroit ?", "comparer deux entités", "non."),
    ("pourquoi est-ce que le père est sous la table ?", "justifier un fait",
     "parce que le père dort sous la table."),
    ("où est la licorne ?", "hors savoir : refus honnête", "je ne sais pas"),
    ("le boulanger est où ?", "une entité que le monde S23 n'avait pas", "sur la route."),
)


def construire_doubles():
    e = election()["elu"]
    exam = json.loads((S25 / "examen" / ("%s.json" % e["code"])).read_text(encoding="utf-8"))
    questions = json.loads((S25 / "examen" / "questions.json").read_text(encoding="utf-8"))
    oracle = json.loads((S25 / "oracle-s25.json").read_text(encoding="utf-8"))
    paires = json.loads((S25 / "paires.json").read_text(encoding="utf-8"))
    monde25, vocab = charger_monde_et_vocab()
    union, _info = unir(lignes_corpus(oracle, paires), lignes_examen(exam, questions))
    relais = Relais(union)
    neuf = Double(relais, monde25, vocab, cerveau=None)

    p23, o23, v23, m23 = charger_s23()
    ancien = Double24(construire_relais(p23, o23), TableMonde23(m23, v23), v23,
                      cerveau=None)
    vivant1 = Double24(construire_relais(p23, o23), TableMonde23(m23, v23), v23,
                       cerveau=load_brain(S23 / "cerveau_qr_seed1.pt"))
    archive = {tuple(l["question"]): l for l in union}
    return {"DOUBLE": neuf, "ANCIEN": ancien, "VIVANT-1": vivant1,
            "PROF": None}, archive, e, {"union": len(union),
                                        "corpus": len(lignes_corpus(oracle, paires)),
                                        "examen": len(lignes_examen(exam, questions))}


def lire_questions(message: str) -> list[str]:
    # Le trait d'union separe deux mots (« sont-ils », « est-ce ») : sans cette
    # lecture, le chat croyait a un mot inconnu et refusait la question.
    tokens = [m for t in message.strip().split() for m in t.split("-") if m]
    if tokens and tokens[-1] != "?":
        tokens.append("?")
    return tokens


def construire_session() -> dict:
    doubles, archive, e, info = construire_doubles()
    tours = []
    for message, caption, attendu in TOURS:
        tokens = lire_questions(message)
        lignes = []
        for nom, double in doubles.items():
            if nom == "PROF":
                l = archive.get(tuple(tokens))
                lignes.append({
                    "nom": "PROF",
                    "professeur": "%s (lui-même)" % e["nom"],
                    "route": "archive" if l else "non interrogé",
                    "reponse": (l["texte_brut"] if l else "— hors archive"),
                    "detail": ("texte brut gelé de l'oracle" if l else
                               "cette question n'était pas dans l'examen ni dans le corpus"),
                })
                continue
            r = double.repondre(tokens,
                                routes=("copie", "refus", "regle", "tete")
                                if nom != "VIVANT-1" else ("tete",))
            lignes.append({
                "nom": nom,
                "professeur": ("%s" % e["nom"]) if nom == "DOUBLE" else "Qwen2.5-0.5B-Instruct",
                "route": r["route"],
                "reponse": " ".join(r["reponse"]) or "—",
                "detail": r["detail"] or (r.get("raison") or ""),
            })
        tours.append({"message": message, "montre": caption, "attendu": attendu,
                      "question": " ".join(tokens), "reponses": lignes})
    return {"schema": "numenia.s25.chat/1", "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "menu": [dict(m) for m in MENU], "professeur": e["nom"],
            "professeur_tag": e["tag"], "relais": info, "tours": tours}


def compteurs() -> list[dict]:
    """C3 -- chaque pourcentage porte le nom du maître dont il vient."""
    lignes = []
    j24 = S24 / "juge_point_zero.json"
    if j24.exists():
        j = json.loads(j24.read_text(encoding="utf-8"))
        lignes.append({"double": "DOUBLE/Qwen-0.5", "professeur": "Qwen2.5-0.5B-Instruct",
                       "identite": "%d/%d" % (j["identiques"], j["n"]),
                       "taux": j["taux"], "source": "S24 (data/lab/s24/juge_point_zero.json)"})
    j25 = S25 / "juge_point_zero.json"
    if j25.exists():
        j = json.loads(j25.read_text(encoding="utf-8"))
        lignes.append({"double": "DOUBLE/PROF", "professeur": j["professeur"]["nom"],
                       "identite": "%d/%d" % (j["identiques"], j["n"]),
                       "taux": j["taux"], "source": "S25 (data/lab/s25/juge_point_zero.json)"})
    el = S25 / "election.json"
    if el.exists():
        e = json.loads(el.read_text(encoding="utf-8"))
        for c in e["classement"]:
            lignes.append({"double": "PROF/%s (examen)" % c["candidat"],
                           "professeur": c["nom"],
                           "identite": "%s exact au monde" % c["exact_n"],
                           "taux": c["exact_au_monde"],
                           "source": "S25 examen d'embauche (%d inventions, %.0f %% refus)"
                                     % (c["inventions"], 100 * c["refus_honnetes"])})
    return lignes


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S25 — qui parle</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--copie:#3fb950;
       --regle:#d29922;--tete:#58a6ff;--refus:#f85149;--archive:#a371f7}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:32px 28px 14px}
 h1{margin:0;font-size:17px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:20px 28px;max-width:1060px}
 h2{font-size:12px;letter-spacing:.12em;color:var(--dim);text-transform:uppercase;
    font-weight:400;margin:26px 0 8px}
 table{border-collapse:collapse;font-size:12px;margin:6px 0;width:100%}
 td,th{border:1px solid var(--ligne);padding:5px 9px;text-align:left;vertical-align:top}
 th{color:var(--dim);font-weight:400}
 td.n{text-align:right;white-space:nowrap}
 .tour{border:1px solid var(--ligne);border-radius:10px;margin:0 0 14px;overflow:hidden}
 .q{background:#111823;padding:10px 16px;border-bottom:1px solid var(--ligne)}
 .q b{color:var(--dim);font-weight:400;margin-right:10px}
 .q i{color:var(--dim);font-style:normal;font-size:11.5px;display:block;margin-top:3px}
 .rep{display:flex;gap:10px;align-items:baseline;padding:7px 16px;
      border-bottom:1px solid #131c26;flex-wrap:wrap}
 .rep:last-child{border-bottom:0}
 .qui{min-width:128px;color:var(--fg)}
 .prof{color:var(--dim);font-size:11px}
 .mot{flex:1;min-width:180px}
 .et{font-size:10.5px;border:1px solid var(--ligne);border-radius:20px;padding:1px 8px;
     color:var(--dim)}
 .copie{color:var(--copie);border-color:#1d3a26}
 .regle{color:var(--regle);border-color:#3d3115}
 .tete{color:var(--tete);border-color:#17304d}
 .refus{color:var(--refus);border-color:#3d1515}
 .archive{color:var(--archive);border-color:#2d1d47}
 .aucune{color:var(--dim)}
 .pied{color:var(--dim);font-size:11.5px;border-top:1px solid var(--ligne);
       margin-top:24px;padding-top:12px;line-height:1.7}
 .pied b{color:var(--fg);font-weight:400}
</style></head><body>
<header>
 <h1>NUMENIA <span>· S25 · le nouveau maître</span></h1>
 <div class="sous">PROF __PROF__ · double __IDENTITE__ mot-à-mot · point zéro __EMPREINTE__
  · __DATE__</div>
</header>
<main>
 <h2>Le menu : qui parle, et de qui il a appris</h2>
 __MENU__
 <h2>La conversation : quatre voix par question</h2>
 __TOURS__
 <div class="pied">
  <h2>Le comptoir à deux professeurs</h2>
  __COMPTEURS__
  <div>Chaque réponse ci-dessus porte ses trois étiquettes : le nom simple, la
   version du professeur, la route. Le double ne répond jamais sans dire de qui
   il tient sa réponse.</div>
 </div>
</main></body></html>
"""


def rendre(session: dict, comptes: list[dict], juge: dict | None) -> str:
    menu = ["<table><tr><th>nom</th><th>ce qu'il est</th><th>appris de</th>"
            "<th>organe</th><th>ancien code</th></tr>"]
    for m in session["menu"]:
        menu.append("<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td>"
                    "<td class='prof'>%s</td></tr>"
                    % (H.escape(m["nom"]), H.escape(m["role"]), H.escape(m["appris_de"]),
                       H.escape(m["organe"]), H.escape(m["alias"])))
    menu.append("</table>")

    blocs = []
    for t in session["tours"]:
        reps = []
        for r in t["reponses"]:
            reps.append(
                "<div class='rep'><span class='qui'>%s</span>"
                "<span class='prof'>appris de %s</span>"
                "<span class='mot'>%s</span>"
                "<span class='et %s'>%s</span></div>"
                % (H.escape(r["nom"]), H.escape(r["professeur"]),
                   H.escape(r["reponse"]), H.escape(r["route"]), H.escape(r["route"])))
        blocs.append("<div class='tour'><div class='q'><b>vous</b>%s"
                     "<i>%s — le monde répond : %s</i></div>%s</div>"
                     % (H.escape(t["message"]), H.escape(t["montre"]),
                        H.escape(t["attendu"]), "".join(reps)))

    tab = ["<table><tr><th>compteur</th><th>professeur</th><th>chiffre</th><th>source</th></tr>"]
    for c in comptes:
        tab.append("<tr><td><b>%s</b></td><td>%s</td><td class='n'>%s</td>"
                   "<td class='prof'>%s</td></tr>"
                   % (H.escape(c["double"]), H.escape(c["professeur"]),
                      H.escape(c["identite"]), H.escape(c["source"])))
    tab.append("</table>")
    identite = ("%d/%d" % (juge["identiques"], juge["n"])) if juge else "non jugé"
    empreinte = (json.loads((PZ / "etat.json").read_text(encoding="utf-8"))["empreinte"][:16]
                 if (PZ / "etat.json").exists() else "?")
    return (PAGE.replace("__MENU__", "".join(menu))
            .replace("__TOURS__", "".join(blocs))
            .replace("__COMPTEURS__", "".join(tab))
            .replace("__PROF__", H.escape(session["professeur"]))
            .replace("__IDENTITE__", identite)
            .replace("__EMPREINTE__", empreinte)
            .replace("__DATE__", time.strftime("%d/%m/%Y %H:%M")))


def main() -> None:
    torch.set_num_threads(1)
    session = construire_session()
    write_json(S25 / "chat_session.json", session)
    for t in session["tours"]:
        print("> %s" % t["message"])
        for r in t["reponses"]:
            print("   %-9s %-38s [%-8s] %s"
                  % (r["nom"], r["professeur"], r["route"], r["reponse"]))
    comptes = compteurs()
    write_json(S25 / "comptoir.json", {"schema": "numenia.s25.chat.compteurs/1",
                                       "lignes": comptes})
    juge = (json.loads((S25 / "juge_point_zero.json").read_text(encoding="utf-8"))
            if (S25 / "juge_point_zero.json").exists() else None)
    page = rendre(session, comptes, juge)
    (S25 / "chat.html").write_text(page, encoding="utf-8")
    print("[C1/C2/C3] ecrit data/lab/s25/chat.html (%d tours, %d compteurs)"
          % (len(session["tours"]), len(comptes)))


if __name__ == "__main__":
    main()
