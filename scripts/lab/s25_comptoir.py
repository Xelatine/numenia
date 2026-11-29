#!/usr/bin/env python3
"""S25 -- LE COMPTOIR A DEUX PROFESSEURS (C3).

Chaque pourcentage porte le nom du maitre dont il vient. Les deux lignes de
l'identite coexistent -- DOUBLE/Qwen-0.5 : 298/298 (S24) et DOUBLE/PROF : N/N
(S25) -- et celle de l'examen porte le nom de chaque candidat. Aucune ne
remplace l'autre (loi 9), et aucune ne sort sans sa tache (loi 7, `nommer_taches`
est importe de `s22_comptoir`, pas recopie).

    python scripts/lab/s25_comptoir.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                        # noqa: E402
from s22_comptoir import nommer_taches, TACHES           # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"
S25 = LAB / "s25"


def lire(chemin: Path):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def main() -> None:
    election = lire(S25 / "election.json")
    examen = {c: lire(S25 / "examen" / ("%s.json" % c))
              for c in ("C1", "C2") if (S25 / "examen" / ("%s.json" % c)).exists()}
    gel = lire(S25 / "gel-oracle.json")
    juge25 = lire(S25 / "juge_point_zero.json")
    juge24 = lire(S24 / "juge_point_zero.json")
    gain = lire(S25 / "gain.json")
    carte = lire(S25 / "carte.json")
    barriere = lire(S25 / "barriere.json")
    volume = lire(S25 / "volume.json")

    etat = {
        "schema": "numenia.s25.comptoir/1",
        "session": "S25",
        "matiere": {
            "entites": volume["entites"] if volume else None,
            "paires": volume["paires"] if volume else None,
            "vocabulaire": volume["vocabulaire"] if volume else None,
            "vocab_ajoute": volume["vocab_ajoute"] if volume else None,
            "questions_deux_faits": sum(v for k, v in (volume["par_type"] or {}).items()
                                        if k in ("chaine", "comparaison", "explication",
                                                 "croisement")) if volume else None,
        },
        "barriere": {
            "appels_publies": sum(b["appels"] for b in barriere["budget"].values()) if barriere else None,
            "appels_consommes": barriere["consommation"]["appels"] if barriere else None,
            "tokens_generes": barriere["consommation"]["tokens_generes"] if barriere else None,
            "secondes": barriere["consommation"]["secondes"] if barriere else None,
        },
        "examen_prof": {c: {"exact": r["bloc_A"]["exact_au_monde"], "n": r["bloc_A"]["n"],
                       "taux": r["exact_au_monde"], "inventions": r["inventions"],
                       "refus_honnetes": r["refus_honnetes"],
                       "raisonnement": r["raisonnement"], "nom": r["nom"],
                       "passe": next((x["passe"] for x in (election or {}).get("classement", [])
                                      if x["candidat"] == c), False)}
                   for c, r in examen.items()},
        "identite_s25": {"identiques": juge25["identiques"], "n": juge25["n"],
                         "taux": juge25["taux"]} if juge25 else None,
        "identite": {"identiques": juge24["identiques"], "n": juge24["n"],
                     "taux": juge24["taux"]} if juge24 else None,
        "carte_s25": {"rejouees": carte["rejouees_identiques"], "n": carte["reponses_lues"],
                  "taux": carte["taux_rejoue"], "verdict": carte["verdict"]} if carte else None,
        "oracle": {"paires": gel["paires"], "sha256": gel["sha256"]} if gel else None,
        "gain": gain["gain"] if gain else None,
        "gain_s25_detail": gain["mesures"] if gain else None,
    }
    etat = nommer_taches(etat)
    write_json(S25 / "comptoir.json", etat)

    def pct(x):
        return "%.1f %%" % (100 * x) if isinstance(x, (int, float)) else "non mesuré"

    lignes = [
        "# COMPTOIR S25 — LE NOUVEAU MAÎTRE",
        "",
        "| | valeur |",
        "|---|---|",
        "| entités du monde | **%s** (S23 : 22) |" % etat["matiere"]["entites"],
        "| paires du corpus | **%s** (S23 : 298) |" % etat["matiere"]["paires"],
        "| vocabulaire | **v%s** (+%s mots sur v319, anciens fichiers intacts) |"
        % (etat["matiere"]["vocabulaire"], etat["matiere"]["vocab_ajoute"]),
        "| questions à deux faits | **%s** |" % etat["matiere"]["questions_deux_faits"],
        "| barrière : appels publiés / consommés | **%s / %s** |"
        % (etat["barriere"]["appels_publies"], etat["barriere"]["appels_consommes"]),
        "| tokens générés par le maître | **%s** en %s s |"
        % (etat["barriere"]["tokens_generes"], etat["barriere"]["secondes"]),
        "| oracle gelé | `%s` · sha256 `%s` |"
        % ("data/lab/s25/oracle-s25.json", (etat["oracle"] or {}).get("sha256", "?")[:24]),
        "",
        "## L'embauche, candidat par candidat",
        "",
        "| candidat | exact au monde | inventions hors savoir | refus honnêtes | raisonnement | verdict |",
        "|---|---|---|---|---|---|",
    ]
    # `nommer_taches` a pose sa tache dans le bloc : on ne liste que les candidats.
    for c in sorted(k for k in etat["examen_prof"] if k.startswith("C")):
        r = etat["examen_prof"][c]
        lignes.append("| **%s** (%s) | **%d/%d** (%s) | **%d/100** | %s | **%s** | %s |"
                      % (c, r["nom"], r["exact"], r["n"], pct(r["taux"]), r["inventions"],
                         pct(r["refus_honnetes"]), pct(r["raisonnement"]),
                         "embauché" if r["passe"] else "non retenu"))
    if election:
        elu = election["elu"]
        lignes += ["", "**Élu : %s** — %s." % (elu["nom"], elu["verdict"])]
        if elu["defauts"]:
            lignes.append("Défauts consignés : %s." % " ; ".join(elu["defauts"]))
    lignes += [
        "",
        "## L'identité : deux lignes, deux maîtres, jamais une seule",
        "",
        "| compteur | maître | chiffre |",
        "|---|---|---|",
        "| DOUBLE/Qwen-0.5 (S24) | Qwen2.5-0.5B-Instruct | **%s/%s** (%s) |"
        % ((etat["identite"] or {}).get("identiques", "?"),
           (etat["identite"] or {}).get("n", "?"),
           pct((etat["identite"] or {}).get("taux"))),
        "| DOUBLE/PROF (S25) | %s | **%s/%s** (%s) |"
        % ((examen and election and election["elu"]["nom"]) or "?",
           (etat["identite_s25"] or {}).get("identiques", "?"),
           (etat["identite_s25"] or {}).get("n", "?"),
           pct((etat["identite_s25"] or {}).get("taux"))),
        "",
        "La cartographie du nouvel oracle : **%s/%s** réponses rejouées identiques (%s)."
        % ((etat["carte_s25"] or {}).get("rejouees", "?"),
           (etat["carte_s25"] or {}).get("n", "?"),
           (etat["carte_s25"] or {}).get("verdict", "?")),
        "",
        "## Le gain : les mêmes questions aux deux doubles",
        "",
        "| axe | ANCIEN (Qwen-0.5) | NOUVEAU (PROF) | gain |",
        "|---|---|---|---|",
    ]
    m = etat["gain_s25_detail"] or {}
    a, n = (m.get("ANCIEN") or {}), (m.get("NOUVEAU") or {})
    if a and n:
        lignes += [
            "| exact au monde (298 questions) | %d/298 (%s) | %d/298 (%s) | **%+.2f pt** |"
            % (a["corpus_298"]["exact"], pct(a["corpus_298"]["taux"]),
               n["corpus_298"]["exact"], pct(n["corpus_298"]["taux"]),
               etat["gain"]["exactitude_pt"]),
            "| inventions (100 pièges) | %d | %d | **%+d** |"
            % (a["pieges_100"]["inventions"], n["pieges_100"]["inventions"],
               etat["gain"]["inventions"]),
            "| refus honnêtes (100 pièges) | %d | %d | **%+d** |"
            % (a["pieges_100"]["refus_honnetes"], n["pieges_100"]["refus_honnetes"],
               etat["gain"]["refus_honnetes"]),
            "| silences (100 pièges) | %d | %d | %+d |"
            % (a["pieges_100"]["silences"], n["pieges_100"]["silences"],
               n["pieges_100"]["silences"] - a["pieges_100"]["silences"]),
            "| raisonnement (50 questions) | %d/50 (%s) | %d/50 (%s) | **%+.1f pt** |"
            % (a["raisonnement_50"]["correct"], pct(a["raisonnement_50"]["taux"]),
               n["raisonnement_50"]["correct"], pct(n["raisonnement_50"]["taux"]),
               etat["gain"]["raisonnement_pt"]),
            "| étendue (faits du monde, 150) | %d | %d | **%+d** |"
            % (a["etendue"]["faits"], n["etendue"]["faits"], etat["gain"]["etendue_faits"]),
            "",
            "**%s.**" % etat["gain"]["verdict"],
        ]
    lignes += [
        "",
        "## Les tâches (loi 7) — chaque chiffre porte la sienne",
        "",
        "| bloc | tâche |",
        "|---|---|",
    ] + ["| `%s` | %s |" % (c, t) for c, t in TACHES.items() if c in (
        "identite", "identite_s25", "examen_prof", "oracle_prof", "carte_s25",
        "gain_s25", "gain_s25_detail", "conversation", "continuation", "vivant",
        "temoin_B_seed1")] + [
        "",
        "> Le compteur de continuation (S22) et celui de conversation (S23) restent au",
        "> comptoir S23 : aucun n'est retiré, aucun n'est remplacé (loi 9).",
        "",
    ]
    (S25 / "COMPTOIR-S25.md").write_text("\n".join(lignes), encoding="utf-8")
    (S25 / "comptoir.html").write_text(vers_html(lignes), encoding="utf-8")
    print("\n".join(lignes))


def vers_html(lignes: list[str]) -> str:
    """Le comptoir en page : memes lignes, rendu minimal pour etre regarde."""
    import re
    sortie, i = [], 0
    while i < len(lignes):
        ligne = lignes[i]
        if ligne.startswith("| ") and i + 1 < len(lignes) and set(lignes[i + 1]) <= set("|- "):
            entetes = [c.strip() for c in ligne.strip("|").split("|")]
            i += 2
            corps = []
            while i < len(lignes) and lignes[i].startswith("|"):
                corps.append([c.strip() for c in lignes[i].strip("|").split("|")])
                i += 1
            sortie.append("<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
                "".join("<th>%s</th>" % gras(c) for c in entetes),
                "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % gras(c) for c in r)
                        for r in corps)))
            continue
        if ligne.startswith("# "):
            sortie.append("<h1>%s</h1>" % gras(ligne[2:]))
        elif ligne.startswith("## "):
            sortie.append("<h2>%s</h2>" % gras(ligne[3:]))
        elif ligne.startswith("> "):
            sortie.append("<blockquote>%s</blockquote>" % gras(ligne[2:]))
        elif ligne.strip():
            sortie.append("<p>%s</p>" % gras(ligne))
        i += 1
    tete = ("<!doctype html>\n<html lang=\"fr\"><head><meta charset=\"utf-8\">"
            "<title>Comptoir S25</title><style>"
            "body{font:16px/1.55 Georgia,serif;max-width:62rem;margin:2rem auto;padding:0 1.2rem;"
            "color:#1d1b18;background:#faf8f4}h1{font-size:2rem}h2{margin-top:2.2rem;"
            "border-top:1px solid #d8d2c6;padding-top:1.2rem}table{border-collapse:collapse;"
            "width:100%;margin:1rem 0;font:14px/1.45 ui-monospace,Consolas,monospace}"
            "th,td{border:1px solid #d8d2c6;padding:.4rem .6rem;text-align:left;"
            "vertical-align:top}th{background:#efe9dd}strong{color:#7a3b1d}"
            "blockquote{border-left:3px solid #b9a889;margin:1rem 0;padding:.2rem 1rem;color:#4a453d}"
            "code{background:#eee7da;padding:0 .2rem}</style></head><body>\n")
    return tete + "\n".join(sortie) + "\n</body></html>\n"


def gras(t: str) -> str:
    import html as H
    import re
    t = H.escape(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", t)


if __name__ == "__main__":
    main()
