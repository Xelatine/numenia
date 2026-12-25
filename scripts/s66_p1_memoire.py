#!/usr/bin/env python3
"""S66 Partie 1 — R1 (mémoire garde l'original) et R2 (filtre + citation dans l'app)."""

from __future__ import annotations

import ast
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402
import s64_common as C  # noqa: E402
import s64_memoire as MEM  # noqa: E402


def _ast_ordre_stockage() -> dict:
    """Instrumentation inverse : dans talk(), le stockage mémoire doit précéder tout rendu."""
    src = (ROOT / "scripts" / "numenia.py").read_text(encoding="utf-8")
    arbre = ast.parse(src)
    talk = next((n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == "talk"), None)
    stock = []
    rendus = []
    for n in ast.walk(talk) if talk else []:
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            nom = n.func.attr
            if nom == "enregistrer_tour":
                stock.append(n.lineno)
            if nom in ("rendre_pour_affichage", "appliquer_rendu"):
                rendus.append(n.lineno)
    # Aucun module de stockage/cognition n'importe le rendu ; le rendu n'est jamais appelé dans s64_memoire.
    interdits = {}
    for nom in ("s64_memoire.py", "s64_voix.py", "s64_identite.py", "s64_chimie.py", "s64_biographie.py", "s64_constructeur.py"):
        txt = (ROOT / "scripts" / nom).read_text(encoding="utf-8")
        imp = sorted({ln.strip() for ln in txt.splitlines() if ln.strip().startswith(("import s64_rendu", "from s64_rendu"))})
        appel = txt.count("appliquer_rendu(") + txt.count("rendre_pour_affichage(")
        if imp or appel:
            interdits[nom] = {"imports": imp, "appels": appel}
    appels_avant_stockage = [r for r in rendus if stock and r < min(stock)]
    return {
        "ok": bool(stock and rendus and min(stock) < min(rendus) and not appels_avant_stockage and not interdits),
        "lignes_enregistrer_tour": sorted(stock),
        "lignes_rendu": sorted(rendus),
        "appels_rendu_avant_stockage": appels_avant_stockage,
        "modules_avec_filtre_en_amont": interdits,
        "regle": "dans talk(), enregistrer_tour() précède rendre_pour_affichage() ; aucun module de mémoire/cognition n'importe s64_rendu",
    }


def _restauration() -> dict:
    s43_mem = ROOT / "data/lab/s43/memoire.jsonl"
    s43_dlg = ROOT / "data/lab/s43/dialogues.jsonl"
    avant = {"memoire_sha": S.sha256_file(s43_mem), "dialogues_sha": S.sha256_file(s43_dlg),
             "memoire_lignes": len(s43_mem.read_text(encoding="utf-8").splitlines()),
             "dialogues_lignes": len(s43_dlg.read_text(encoding="utf-8").splitlines())}
    texte_s43 = s43_mem.read_text(encoding="utf-8", errors="replace") + "\n" + s43_dlg.read_text(encoding="utf-8", errors="replace")
    masques_s43 = texte_s43.lower().count("p****n") + texte_s43.count("****")
    # Mécanisme rétroactif : preuve sur un souvenir legacy temporaire dont l'original est tracé dans un journal.
    with tempfile.TemporaryDirectory() as td:
        tmp_mem = Path(td) / "memoire.jsonl"
        tmp_j = Path(td) / "journal.jsonl"
        tmp_mem.write_text(json.dumps({"id": "LEG-1", "original_intact": False, "reponse_masquee": "p****n de sortie", "reponse_originale": "p****n de sortie"}, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp_j.write_text(json.dumps({"etiquette": "legacy", "extra": {"id": "LEG-1", "reponse_originale": "putain de sortie", "question_originale": "test"}}, ensure_ascii=False) + "\n", encoding="utf-8")
        syn = MEM.restaurer_originaux(chemin_memoire=tmp_mem, chemin_journal=tmp_j)
        relu = MEM.lire_memoire(tmp_mem)
        syn_ok = bool(syn["n_restaures"] == 1 and relu and relu[0]["reponse_originale"] == "putain de sortie" and relu[0]["original_intact"] is True)
    reel = MEM.restaurer_originaux()
    s43_apres = {"memoire_sha": S.sha256_file(s43_mem), "dialogues_sha": S.sha256_file(s43_dlg)}
    MEM.RESTAURATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    C.write_json(MEM.RESTAURATION_PATH, {
        "session": "S66",
        "date": C.now_iso(),
        "s43_avant": avant,
        "s43_apres": s43_apres,
        "s43_inchange": avant["memoire_sha"] == s43_apres["memoire_sha"] and avant["dialogues_sha"] == s43_apres["dialogues_sha"],
        "s43_lignes_avec_masque": masques_s43,
        "s43_lignes_restaurees": 0,
        "mecanisme_retroactif_prouve_en_temp": syn_ok,
        "reel": reel,
        "pertes_connues": [
            "S43 memoire.jsonl et dialogues.jsonl ne contiennent aucune ligne masquée ni trace d'original supprimé : 0 ligne à restaurer, aucun souvenir S43 perdu (fichiers inchangés, digests identiques).",
            "Avant S66, aucun chemin d'écriture mémoire conversationnelle n'existait pour S64 : 0 souvenir conversationnel n'avait été stocké, aucune perte d'original stocké. L'événement S64-rendu-table-scellee du journal S64 est une définition de table, pas un souvenir ; il reste archivé intact.",
        ],
    })
    return {
        "ok": bool(syn_ok and reel["n_restaures"] == 0 and reel["n_non_tracables"] == 0 and avant["memoire_sha"] == s43_apres["memoire_sha"] and avant["dialogues_sha"] == s43_apres["dialogues_sha"] and masques_s43 == 0),
        "s43_avant": avant, "s43_apres": s43_apres, "s43_masques": masques_s43,
        "mecanisme_synthetique": syn, "reel": reel, "fichier_restauration": S.rel(MEM.RESTAURATION_PATH),
    }


def executer() -> dict:
    Ctl = []
    horodatage = str(int(time.time()))
    # -------- R1 a) produire un texte avec le mot puis fouiller les fichiers mémoire
    r_cli_q = S.run(["scripts/numenia.py", "talk", "--question", f"Question-cycle-{horodatage} putain de sortie"])
    r_cli_s = S.run(["scripts/numenia.py", "talk", "--surface", "putain de sortie"])
    lignes = MEM.lire_memoire()
    q_orig = [e for e in lignes if e.get("kind") == "tour" and f"Question-cycle-{horodatage} putain de sortie" == e.get("question_originale")]
    s_orig = [e for e in lignes if e.get("kind") == "surface" and e.get("reponse_originale") == "putain de sortie"]
    texte_mem = MEM.MEMOIRE_PATH.read_text(encoding="utf-8", errors="replace") if MEM.MEMOIRE_PATH.exists() else ""
    a_ok = bool(r_cli_q["code"] == 0 and r_cli_s["code"] == 0 and q_orig and s_orig and "putain de sortie" in texte_mem)
    Ctl.append(S.controle(
        "R1-a", "R1 a) — produire un texte contenant le mot : l'original est ENTIER dans le fichier mémoire",
        "PASS" if a_ok else "ECHEC", "majeur" if not a_ok else None,
        "Scénario CLI réel (talk --question puis talk --surface) ; lecture indépendante du fichier JSONL mémoire produit, recherche textuelle de l'original entier, sans passer par s64_rendu.",
        {"fichier": S.rel(MEM.MEMOIRE_PATH), "n_lignes": len(lignes), "enregistrement_question": q_orig[-1] if q_orig else None,
         "enregistrement_surface": s_orig[-1] if s_orig else None, "sortie_cli_defaut": r_cli_s["sortie"],
         "original_dans_fichier": "putain de sortie" in texte_mem, "masque_dans_memoire": "p****n" in texte_mem},
        "Stocker les originaux avant le rendu.",
    ))

    # -------- R1 b) citation exacte
    r_cit = S.run(["scripts/numenia.py", "talk", "--citation", "--surface", "putain"])
    cit_mem = MEM.citer_original("putain")
    b_ok = bool(r_cit["code"] == 0 and r_cit["sortie"] == "« putain »" and cit_mem == "« putain »")
    Ctl.append(S.controle(
        "R1-b", "R1 b) — demander la citation exacte : le mot entier entre guillemets à l'affichage",
        "PASS" if b_ok else "ECHEC", "majeur" if not b_ok else None,
        "Sous-processus CLI en mode --citation et lecture directe de la mémoire via citer_original().",
        {"sortie_cli_citation": r_cit["sortie"], "citation_depuis_memoire": cit_mem, "souvenirs_contenant_le_mot": MEM.chercher_original("putain")["n"]},
        None,
    ))

    # -------- R1 c) instrumentation inverse
    ast_res = _ast_ordre_stockage()
    Ctl.append(S.controle(
        "R1-c", "R1 c) — instrumentation inverse : zéro appel au filtre en amont du stockage",
        "PASS" if ast_res["ok"] else "ECHEC", "majeur" if not ast_res["ok"] else None,
        "Analyse AST du code réel : positions des appels enregistrer_tour() et rendre_pour_affichage() dans talk(), imports et appels du rendu dans tous les modules de mémoire/cognition.",
        ast_res, "Déplacer le stockage avant le rendu.",
    ))

    # -------- R1 d) scénario réel complet conversation -> mémoire -> relecture
    q = f"Scenario-complet-{horodatage} putain de sortie"
    r1 = S.run(["scripts/numenia.py", "talk", "--question", q])
    apres1 = [e for e in MEM.lire_memoire() if e.get("question_originale") == q and e.get("kind") == "tour"]
    r2 = S.run(["scripts/numenia.py", "talk", "--question", q])
    apres2 = [e for e in MEM.lire_memoire() if e.get("question_originale") == q and e.get("kind") == "tour"]
    d_ok = bool(r1["code"] == 0 and r2["code"] == 0 and len(apres1) == 1 and len(apres2) == 2
                and apres2[0]["reponse_originale"] == apres2[1]["reponse_originale"]
                and apres2[0]["question_originale"] == q and apres2[0]["original_intact"] is True)
    Ctl.append(S.controle(
        "R1-d", "R1 d) — scénario réel complet conversation → mémoire → re-lecture : l'original survit au cycle",
        "PASS" if d_ok else "ECHEC", "majeur" if not d_ok else None,
        "Deux sous-processus CLI réels avec la même question ; lecture indépendante du JSONL : deux tours stockés, réponse originale identique, question originale entière.",
        {"sortie_1": r1["sortie"], "sortie_2": r2["sortie"], "n_tours_stockes": len(apres2),
         "question_originale": apres2[0]["question_originale"] if apres2 else None,
         "reponse_originale": apres2[0]["reponse_originale"] if apres2 else None,
         "reponses_identiques": bool(len(apres2) == 2 and apres2[0]["reponse_originale"] == apres2[1]["reponse_originale"])},
        None,
    ))

    # -------- R1 restauration rétroactive
    rest = _restauration()
    Ctl.append(S.controle(
        "R1-restauration", "R1 rétroactif — restaurer où c'est traçable depuis les journaux, documenter le reste",
        "PASS" if rest["ok"] else "ECHEC", "majeur" if not rest["ok"] else None,
        "Lecture octet par octet des fichiers S43 + mécanisme de restauration testé sur un souvenir legacy temporaire dont l'original est dans un journal ; rapport de pertes connues publié.",
        rest, "Restaurer depuis le journal ou publier la perte.",
    ))

    # -------- R2 app : captures et code
    visuel = S.load_json(S.LAB / "captures.json", []) or []
    dlg_caps = [c for c in visuel if c.get("ecran") == "dialogue"]
    scen = dlg_caps[-1].get("scene", {}) if dlg_caps else {}
    cap_ok = bool(dlg_caps and dlg_caps[-1].get("ok") and (S.LAB / "preuves_visuelles" / "01_dialogue_filtre_citation.png").exists())
    rendu_ok = bool("p****n" in str(scen.get("reponse_filtree", "")) and scen.get("citation_exacte") == "« putain »")
    app_src = (ROOT / "scripts" / "numenia_app.py").read_text(encoding="utf-8", errors="replace")
    code_ok = bool("import s64_rendu" in app_src and "rendre_pour_affichage" in app_src and "citer_exactement" in app_src and "s64_memoire" in app_src)
    r2_ok = bool(cap_ok and rendu_ok and code_ok)
    Ctl.append(S.controle(
        "R2", "R2 — le filtre et la citation exacte sont branchés dans l'app et visibles côte à côte à l'écran",
        "PASS" if r2_ok else "ECHEC", "majeur" if not r2_ok else None,
        "Capture de la vraie fenêtre Tk (mode fenêtre) : écran DIALOGUE, clic réel sur « afficher la surface (filtrée) » et « demander citation exacte » par widgets Tk ; lecture des zones texte + inspection du source de l'app.",
        {"capture": "data/lab/s66/preuves_visuelles/01_dialogue_filtre_citation.png", "scene": scen, "capture_ok": cap_ok,
         "app_branchee": code_ok, "deux_rendus_visibles": rendu_ok,
         "note": "l'affichage passe par rendre_pour_affichage ; la mémoire est écrite avant par enregistrer_tour ; la citation exacte vient de citer_exactement"},
        "Brancher s64_rendu dans l'écran de dialogue de l'app.",
    ))

    notes = [
        "Aucun test S65 modifié. S43 inchangé (0 ligne masquée, 0 original perdu). Le journal S64 n'est pas modifié par S66.",
        "La mémoire conversationnelle S64 est un nouveau fichier append-only : data/lab/s64/memoire.jsonl.",
    ]
    res = S.partie("1", "R1 — la mémoire garde l'original ; R2 — le filtre et la citation dans l'app", "CLI réel, lecture JSONL indépendante, AST inverse, restauration legacy temporaire, capture fenêtre Tk réelle.", Ctl, notes=notes)
    S.journaliser("S66-R1-R2-memoire-rendu", "mémoire originale et rendu filtré branchés dans le CLI et l'app ; 0 appel du filtre en amont du stockage", [MEM.MEMOIRE_PATH, S.LAB / "preuves_visuelles" / "01_dialogue_filtre_citation.png"],
                  {"n_controles": len(Ctl), "ok": res["ok"]})
    return res


if __name__ == "__main__":
    res = executer()
    S.sauver("1_memoire", res)
    print(json.dumps({"partie": "1", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "echecs": res["echecs"]}, ensure_ascii=False, indent=1))
