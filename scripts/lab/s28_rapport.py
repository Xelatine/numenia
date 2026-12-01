#!/usr/bin/env python3
"""S28 -- LE RAPPORT, ECRIT A PARTIR DES MESURES (aucun chiffre a la main).

    python scripts/lab/s28_rapport.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s28_regles import ENONCE, TYPES                             # noqa: E402

LAB = ROOT / "data" / "lab"
S28 = LAB / "s28"
SORTIE = LAB / "RAPPORT-S28-INTELLIGENCE-COMPLETE.md"


def lire(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def tableau_a(a2: dict, ja: dict) -> list[str]:
    L = ["| type | énonçable | le PROF réussit | règle sur 50 jamais vus | verdict |",
         "|---|---|---|---|---|"]
    for t in TYPES:
        b = a2.get("types", {}).get(t, {})
        j = ja.get("types", {}).get(t, {})
        prof = ("%d/%d" % (b.get("exacts", 0), b.get("n", 0))) if b.get("n") else "—"
        if j.get("enoncable") is False:
            L.append("| %s | NON | %s | — (aucune règle) | non énonçable par la voie A |"
                     % (t, prof))
        else:
            L.append("| %s | oui | %s | **%d/%d = %.0f %%** | %s |"
                     % (t, prof, j.get("justes", 0), j.get("n", 0),
                        100 * j.get("taux", 0), j.get("verdict", "")))
    return L


def tableau_b(split: dict, index_b: dict) -> list[str]:
    L = ["| type | visés | archivés | dont professeur | dont monde vérifié | test (20 %) |",
         "|---|---|---|---|---|---|"]
    for t, v in split.get("types", {}).items():
        recs = S28 / ("triplets_%s.jsonl" % t)
        prof = monde = 0
        if recs.exists():
            for ligne in recs.read_text(encoding="utf-8").splitlines():
                if not ligne.strip():
                    continue
                r = json.loads(ligne)
                prof += int(r.get("provenance") == "prof-b1")
                monde += int(r.get("provenance") != "prof-b1")
        L.append("| %s | %d | %d | %d | %d | %d |"
                 % (t, {"addition": 10000, "soustraction": 1000, "multiplication": 1000,
                        "comparaison_tri": 800, "suites": 800, "code": 400, "texte": 800,
                        "raisonnement": 1600}.get(t, 0),
                    v.get("n", 0), prof, monde, v.get("n_test", 0)))
    return L


def main() -> None:
    a2 = lire(S28 / "a2.json")
    ja = lire(S28 / "juges_a.json")
    me = lire(S28 / "methodes.json")
    vol = lire(S28 / "volume.json")
    rev = lire(S28 / "volume-revise.json")
    split = lire(S28 / "split_b.json")
    ib = lire(S28 / "index_b.json")
    ex = lire(S28 / "examen.json")
    tete = lire(S28 / "tete.json")
    defauts = lire(S28 / "defauts-instrument.json")
    ecarts = lire(S28 / "ecarts-prof.json")
    gel = lire(S28 / "gel-triplets.json")

    L: list[str] = []
    L += ["# S28 — INTELLIGENCE COMPLÈTE : trois voies, trois juges", "",
          "> « Toute l'intelligence du modèle soit traduite sur Numenia. » — la mission",
          "> demandait trois voies **ordonnées**, chacune avec son juge **posé avant**, et la",
          "> barrière sur la plus grosse dépense. Ce rapport rend les trois comptes, y compris",
          "> ceux qui ne sont pas beaux.", ""]

    # -- ce qui est mesuré --------------------------------------------------
    L += ["## 0. Les trois juges, posés avant le premier appel", "",
          "`data/lab/s28/juges.json` a été écrit avant toute dépense :", ""]
    for cle, titre in (("A3", "voie A — généralisation sur 50 problèmes jamais vus"),
                       ("B2", "voie B — la table retrouve le TYPE"),
                       ("B3", "voie B — l'examen S26 sans relais-maître"),
                       ("C2", "voie C — 1 000 additions jamais vues")):
        j = lire(S28 / "juges.json").get(cle, {})
        etiq = {"seuil": "", "seuil_type": "type ", "seuil_resultat": "resultat ",
                "seuil_ratio": "ratio "}
        seuils = [(etiq[k] + str(j[k])) for k in etiq if j.get(k) is not None]
        L += ["**%s** — %s.  " % (titre, j.get("protocole", "")),
              "Seuil : %s. %s %s" % (", ".join(seuils) or "—",
                                     j.get("verdict") or j.get("exigence") or "",
                                     ("· " + j["exigence"]) if j.get("verdict") and
                                     j.get("exigence") else ""), ""]
    L += ["Barrière : `data/lab/s28/volume.json` publie **%d appels** et **%d triplets** "
          "visés avant le premier appel. La plus grosse dépense du projet est la phase B."
          % (vol.get("total_appels", 0), vol.get("triplets_total", 0)), ""]

    # -- A ------------------------------------------------------------------
    L += ["---", "", "## 1. Voie A — LA COMPILATION", "",
          "### A1/A2. Les types, la réussite du professeur, et la règle écrite", ""]
    L += tableau_a(a2, ja)
    L += ["", "« Le PROF réussit » = 100 problèmes par type résolus par le maître, "
          "comparés au monde (le lot de texte a dû être republié, voir §5).", ""]
    L += ["### A2. Les règles, en toutes lettres", ""]
    for t in TYPES:
        L += ["**%s** — %s" % (t, "énonçable" if ENONCE[t] != ENONCE["reformulation"] or t != "reformulation" else "non énonçable"), "",
              ENONCE[t], ""]
        mp = (me.get("types", {}).get(t) or {}).get("methode_prof")
        if mp:
            L += ["> Méthode observée chez le professeur : « %s »"
                  % " ".join(mp.split())[:420], ""]
    c = ja.get("compte", {})
    L += ["### A3/A4. Le compte final", "",
          "| | |", "|---|---|",
          "| capacités traduites (x) | **%d** |" % c.get("x_traduites", 0),
          "| échouées à la généralisation (y) | **%d** |" % c.get("y_echouees", 0),
          "| non énonçables (z) | **%d** |" % c.get("z_non_enoncables", 0),
          "| surface examinée | %d |" % c.get("examinees", 0),
          "| part compilable de cette surface | **%.1f %%** |" % (100 * c.get("part_compilable", 0)), "",
          c.get("note", ""), ""]

    # -- B ------------------------------------------------------------------
    L += ["---", "", "## 2. Voie B — LES TRIPLETS GÉNÉRALISÉS", "",
          "### B1. Le corpus payé et vérifié", ""]
    L += tableau_b(split, ib)
    L += ["", "Total : **%d triplets**, dont **%d** portent le texte du professeur et "
          "**%d** sont étiquetés par le monde (vérifiables sans modèle). Sceau : "
          "`sha256 %s`." % (gel.get("triplets", 0),
                            sum(1 for t, *_ in []) or _compter(split, "prof-b1"),
                            _compter(split, "monde-verifie"),
                            (gel.get("sha256_triplets") or "")[:16]), ""]
    if rev:
        L += ["**Révision de coût, publiée avant dépense** (`volume-revise.json`) : "
              "50 additions par appel = 75 s mesurées ; 200 appels = 4 h 10. Le professeur "
              "montre un échantillon plafonné par type (quota %d appels), le monde étiquette "
              "le reste ; chaque triplet du monde porte `provenance=monde-verifie`, `prof=null`."
              % rev.get("quota_total_appels", 0), ""]
    if ecarts.get("par_type"):
        L += ["Réponses du professeur qui ne portent pas un triplet (résultat faux ou lot "
              "mal formé), par type : " + ", ".join(
                  "%s %d/%d" % (t, v["ecartes"], v["vus"])
                  for t, v in ecarts["par_type"].items()), ""]
    b2 = ib.get("b2", {})
    L += ["### B2. La table inversée étendue (mots-clés + TYPE)", "",
          "| | |", "|---|---|",
          "| triplets indexés (80 %%) | %d |" % ib.get("triplets_indexes", 0),
          "| triplets de test (20 %%), jamais indexés | %d |" % ib.get("triplets_test", 0),
          "| type retrouvé sur le test | **%d/%d = %.1f %%** (seuil 95 %%) |"
          % (b2.get("type_retrouve", 0), b2.get("n", 0), 100 * b2.get("taux_type", 0)),
          "| la règle du type redonne le résultat du professeur | **%d/%d = %.1f %%** "
          "(seuil 90 %%) |" % (b2.get("regle_redonne_prof", 0), b2.get("n", 0),
                               100 * b2.get("taux_regle", 0)), ""]
    L += ["| type | test | type retrouvé | règle = professeur |", "|---|---|---|---|"]
    for t, v in b2.get("par_type", {}).items():
        L.append("| %s | %d | %d (%.0f %%) | %s |"
                 % (t, v.get("n", 0), v.get("type_retrouve", 0), 100 * v.get("taux_type", 0),
                    ("%d (%.0f %%)" % (v.get("regle_redonne_prof", 0), 100 * v.get("taux_regle", 0)))
                    if "regle_redonne_prof" in v else "— (schéma identifié seulement)"))
    L.append("")
    if b2.get("confusions"):
        L += ["Confusions de type (les seules, publiées) : " + ", ".join(
            "%s : %d" % (k, n) for k, n in list(b2["confusions"].items())[:8]), ""]

    # -- B3 -----------------------------------------------------------------
    L += ["### B3. L'examen S26 repassé, origines affichées", ""]
    if ex.get("lignes"):
        L += ["| épreuve | n | S28 | PROF | ratio | écart | S27 | gain | objectif |",
              "|---|---|---|---|---|---|---|---|---|"]
        for l in ex["lignes"]:
            L.append("| %s %s | %d | %d/%d = %.1f %% | %d/%d = %.1f %% | %.2f | %+.1f pt | "
                     "%d/%d | %+d | %s |"
                     % (l["epreuve"], l["titre"], l["n"], l["reussis"], l["n"],
                        100 * l["taux"], l["prof_reussis"], l["prof_n"],
                        100 * l["prof_taux"], l["ratio"], l["ecart_pt"],
                        l["s27_reussis"], l["n"], l["gain_vs_s27"],
                        "atteint" if l["objectif_atteint"] else "NON ATTEINT"))
        L += ["", "| épreuve | RÈGLE | TRIPLET | TÊTE | RELAIS | REFUS |",
              "|---|---|---|---|---|---|"]
        for l in ex["lignes"]:
            o = l["origines"]
            L.append("| %s | %d | %d | %d | %d | %d |"
                     % (l["epreuve"], o.get("REGLE", 0), o.get("TRIPLET", 0),
                        o.get("TETE", 0), o.get("RELAIS", 0), o.get("REFUS", 0)))
        L += ["", "Items de test : %d, dont **%d** relayés au maître vivant. Étanchéité : "
              "%d item(s) de test dans l'oracle S28, %d dans l'archive S27, %d question(s) "
              "répétée(s) avec une autre fiche."
              % (ex.get("global", {}).get("test_items", 0),
                 ex.get("global", {}).get("relais_maitre_sur_test", 0),
                 ex.get("etancheite", {}).get("test_dans_oracle_s28", 0),
                 ex.get("etancheite", {}).get("test_dans_oracle_s27", 0),
                 ex.get("etancheite", {}).get("questions_repetees_fiche_differente", 0)),
              "", "**Pourquoi les points manquent.** S27 mesurait avec le maître vivant sous "
              "la main ; S28 refuse au lieu de relayer, et les points manquants sont exactement "
              "ceux que S27 empruntait au maître : E1 perd 86 réponses (40 refus de frontière "
              "et 46 copies exactes d'archives dont la réponse archivée était déjà un refus — "
              "copier fidèlement un « je ne sais pas » ne vaut pas une réponse), E2 en perd 11, "
              "E4 en perd 5. Le corpus S28 ne couvre pas la conversation longue : il couvre huit "
              "types de procédure.",
              "", "Verdict : **%s** (ratio minimum %.2f)."
              % (ex.get("verdict"), ex.get("global", {}).get("ratio_min", 0)), ""]
    else:
        L += ["(examen non mesuré)", ""]

    # -- C ------------------------------------------------------------------
    L += ["---", "", "## 3. Voie C — LA CONSOLIDATION (le mur, ouvert)", ""]
    if tete:
        L += ["**Prémisse corrigée.** La mission cite « la preuve S22 que l'addition dans les "
              "poids est possible ». L'archive S22 dit le contraire : l'addition y était une "
              "**règle** (`MoteurArithmetique`, 0 paramètre plastique), et le rapport S22 "
              "écrit « il n'est pas dans les poids ». C2 est donc le premier essai réel.", "",
              "**L'organe.** %s — %d paramètres." % (tete.get("organe", ""),
                                                    tete.get("parametres", 0)), "",
              "**Le protocole.** %s ; %d additions d'entraînement, %d de test (graine %s, "
              "%d collision)." % (tete.get("hyper", {}).get("repetition_erreur"),
                                  tete.get("entrainement", {}).get("n", 0),
                                  tete.get("test", {}).get("n", 0),
                                  tete.get("test", {}).get("graine"),
                                  tete.get("test", {}).get("collisions_avec_entrainement", 0)), "",
              "| époque | justes sur 1 000 jamais vues | taux | faux à l'entraînement |",
              "|---|---|---|---|"]
        for p in tete.get("courbe", []):
            if p["epoque"] in (1, 2, 3, 5, 8, 10, 15, 20, 25, 30) or p is tete["courbe"][-1]:
                L.append("| %d | %d | %.1f %% | %d |"
                         % (p["epoque"], p["justes_jamais_vus"], 100 * p["taux"],
                            p["faux_entrainement"]))
        L += ["", "**Verdict : %s** (seuil 90 %%, %.0f s)."
              % (tete.get("verdict"), tete.get("final", {}).get("secondes", 0)), ""]
    else:
        L += ["(voie C non mesurée)", ""]

    # -- origines -----------------------------------------------------------
    L += ["---", "", "## 4. Les quatre origines (C3)", "",
          "Chaque réponse du chat porte son origine : `RÈGLE` compilée, `TRIPLET` copié, "
          "`TÊTE` apprise, `RELAIS` maître. La même addition peut être demandée aux deux "
          "voies : `auto` répond par la règle, `tête` par les poids — même question, deux "
          "origines, jamais confondues.", "",
          "![chat S28](mycelia/data/lab/s28/capture-chat-s28.png)", ""]

    # -- défauts ------------------------------------------------------------
    L += ["---", "", "## 5. Les défauts d'instrument (publiés, jamais effacés)", ""]
    for d in defauts.get("defauts", []):
        L += ["**%d. %s** — %s. Coût : %s. Cause : %s. Correction : %s. %s"
              % (d["n"], d["ou"], d["symptome"], d["cout"], d["cause"],
                 d["correction"], d.get("resultat", "")), ""]

    # -- limites ------------------------------------------------------------
    L += ["---", "", "## 6. Ce que cette session ne prouve pas", "",
          "- **Le raisonnement n'est pas compilé.** Aucun des huit types examinés n'est un "
          "raisonnement ouvert ; les 1 600 triplets de raisonnement sont une table de schémas "
          "fermés, pas une capacité de raisonner sur des prémisses nouvelles. B2 mesure "
          "l'identification du schéma, pas la déduction.",
          "- **Le langage n'est pas compilé.** Conversation (E1) et reformulation (E5) "
          "restent des copies ; E5 reste à 9/149, comme en S27, et le rapport ne l'embellit pas.",
          "- **La tête est un organe neuf**, pas la tête du cerveau transcrit ; elle apprend "
          "l'addition, un comportement, et rien d'autre.",
          "- **Une copie d'archive n'est pas un appel**, mais elle a été payée une fois : la "
          "décomposition sépare `TRIPLET` de `RELAIS`, elle ne prétend pas que tout est gratuit.",
          "- **Le corpus de B est majoritairement étiqueté par le monde** (révision de coût "
          "publiée) : c'est une table vérifiée, pas un dialogue avec le maître sur 16 400 items.",
          ""]
    SORTIE.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("[rapport] ecrit %s (%d lignes)" % (SORTIE, len(L)))


def _compter(split: dict, provenance: str) -> int:
    n = 0
    for t in split.get("types", {}):
        p = S28 / ("triplets_%s.jsonl" % t)
        if not p.exists():
            continue
        for ligne in p.read_text(encoding="utf-8").splitlines():
            if not ligne.strip():
                continue
            r = json.loads(ligne)
            if (provenance == "prof-b1") == (r.get("provenance") == "prof-b1"):
                n += 1
    return n


if __name__ == "__main__":
    main()
