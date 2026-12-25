#!/usr/bin/env python3
"""S66 Partie 4 — R7 : écrans CHIMIE, BIOGRAPHIE, bascule de profil, citation/filtre visibles."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402
import numenia_app as W  # noqa: E402
import s64_chimie as CH  # noqa: E402


def _collecter(w, cls):
    out = []

    def rec(x):
        for c in x.winfo_children():
            if isinstance(c, cls):
                out.append(c)
            rec(c)

    rec(w)
    return out


def executer() -> dict:
    Ctl = []
    captures = S.load_json(S.LAB / "captures.json", []) or []
    par_ecran = {}
    for c in captures:
        if c.get("ok"):
            par_ecran[c.get("ecran")] = c
    # ---- R7 écrans : présence, contenu, captures réelles ----
    cap_infos = {}
    for ecran, fichier in (("chimie", "02_chimie_profils.png"), ("biographie", "03_biographie_sources.png"),
                           ("dialogue", "01_dialogue_filtre_citation.png"), ("constructeur", "04_constructeur_fiche_complete.png")):
        p = S.PREUVES / fichier
        c = par_ecran.get(ecran) or {}
        cap_infos[ecran] = {"fichier": f"data/lab/s66/preuves_visuelles/{fichier}", "existe": p.exists(), "octets": p.stat().st_size if p.exists() else 0,
                            "capture_ok": bool(c.get("ok")), "extrema_luma": c.get("extrema_luma"), "scene": c.get("scene")}
    chimie_scene = (par_ecran.get("chimie") or {}).get("scene") or {}
    bio_scene = (par_ecran.get("biographie") or {}).get("scene") or {}
    dlg_scene = (par_ecran.get("dialogue") or {}).get("scene") or {}
    cons_scene = (par_ecran.get("constructeur") or {}).get("scene") or {}
    captures_ok = bool(all(v["existe"] and v["octets"] > 1500 and v["capture_ok"] and isinstance(v["extrema_luma"], (list, tuple))
                            and len(v["extrema_luma"]) == 2 and v["extrema_luma"][1] > v["extrema_luma"][0] for v in cap_infos.values()))

    # ---- introspection headless structurelle ----
    root = tk.Tk()
    root.withdraw()
    try:
        app = W.ApplicationPC(root, auto=False)
        root.update_idletasks()
        ordre = list(app.ORDRE)
        titres = dict(app.TITRES)
        ecrans_ok = all(x in ordre for x in ("chimie", "biographie", "dialogue"))
        # CHIMIE
        app.afficher("chimie")
        root.update_idletasks()
        chimie_rows = [app.chimie_tree.item(i, "values") for i in app.chimie_tree.get_children()]
        chimie_boutons = [b.cget("text") for b in _collecter(app.ecrans["chimie"], tk.Button)]
        chimie_ok = bool(len(chimie_rows) == 7 and sum(1 for b in chimie_boutons if str(b).startswith("activer ")) == 7
                         and all(len(r) == 7 and r[4] and r[5] and r[6] for r in chimie_rows))
        # BIOGRAPHIE
        app.afficher("biographie")
        root.update_idletasks()
        bio_rows = [app.bio_tree.item(i, "values") for i in app.bio_tree.get_children()]
        bio_txt = app.bio_zone.get("1.0", "end").strip()
        if app.bio_tree.get_children():
            app.bio_tree.selection_set(app.bio_tree.get_children()[0])
            app.bio_tree.event_generate("<<TreeviewSelect>>")
            root.update_idletasks()
        bio_detail = app.bio_source_detail.cget("text")
        bio_ok = bool(len(bio_rows) == 3 and bio_txt and "sha256" in bio_detail and all(len(str(r[3])) == 64 for r in bio_rows))
        # DIALOGUE
        app.afficher("dialogue")
        root.update_idletasks()
        dlg_rep = app.dlg_reponse.get("1.0", "end").strip()
        dlg_cit = app.dlg_citation.get("1.0", "end").strip()
        dlg_ok = bool("p****n" in dlg_rep and dlg_cit == "« putain »")
        # en-tête / titre
        labels = [str(l.cget("text")) for l in _collecter(root, tk.Label)]
        entete = next((t for t in labels if "MÉTICULE" in t), "")
        entete_ok = bool("S64" in entete and "S62" not in entete and "S66" in entete)
    finally:
        root.destroy()

    r7_ecrans_ok = bool(captures_ok and ecrans_ok and chimie_ok and bio_ok and dlg_ok)
    Ctl.append(S.controle(
        "R7-ecrans", "R7 — les écrans CHIMIE (7 profils + état + déclencheur + dynamique) et BIOGRAPHIE (narratif + sources hashées) existent et sont capturés dans la vraie fenêtre",
        "PASS" if r7_ecrans_ok else "ECHEC", "moyen" if not r7_ecrans_ok else None,
        "Captures de la vraie fenêtre Tk (mode fenêtre, lecture des zones réelles) + inventaire headless indépendant des widgets, lignes et boutons.",
        {"captures": cap_infos, "ordre": ordre, "titres": {k: titres.get(k) for k in ("chimie", "biographie", "dialogue")},
         "chimie": {"n_lignes": len(chimie_rows), "boutons": chimie_boutons, "premiere_ligne": chimie_rows[0] if chimie_rows else None, "scene_capture": chimie_scene},
         "biographie": {"n_sources": len(bio_rows), "sources": bio_rows, "detail_clic": bio_detail, "narratif_extrait": bio_txt[:400], "scene_capture": bio_scene},
         "dialogue": {"reponse_filtree": dlg_rep, "citation_exacte": dlg_cit, "scene_capture": dlg_scene},
         "captures_ok": captures_ok},
        "Construire les écrans manquants.",
    ))

    # ---- R7 bascule de profil : effet observé (harnais widget réel ; clic OS = dette E1-06) ----
    bascule_effet = bool(chimie_scene.get("etat_fichier") == ["urgence"] and "Vite." in str(chimie_scene.get("reponse_effet", ""))
                         and chimie_scene.get("actif") and "Actifs : urgence" in str(chimie_scene.get("actif")))
    etat_apres = CH.etat_actif()
    # remise à l'état calme après la preuve (le fichier d'état réel est publie)
    CH.activer_profil("calme", source="s66_p4_reset")
    etat_reset = CH.etat_actif()
    bascule_reset = bool(etat_apres["actifs"] == ["urgence"] and etat_reset["actifs"] == ["calme"])
    Ctl.append(S.controle(
        "R7-bascule", "R7 — la bascule de profil depuis l'app produit un effet visible (bouton réel « activer urgence ») ; clic souris OS non délivré (Windows) → méthode déclarée",
        "DETTE" if (bascule_effet and bascule_reset) else "ECHEC", "moyenne",
        "Harnais local sur widgets Tk réels dans la fenêtre visible : Button.invoke() sur « activer urgence » ; lecture de etat_actif.json, du libellé actif et de la réponse affichée ; remise à calme. Pas de clic souris OS physique.",
        {"bascule_effet_mesure": bascule_effet, "etat_fichier_apres_bascule": etat_apres["actifs"], "etat_apres_reset": etat_reset["actifs"],
         "scene_capture": chimie_scene, "limite": "Windows refuse l'activation foreground/clic OS (E1-06) ; le harnais widget réel est la méthode de substitution déclarée"},
        "Clic OS réel si l'environnement l'autorise ; sinon dette de méthode permanente E1-06.",
    ))

    # ---- cohérence R2 : citation/filtre visibles + brut ----
    coherence_ok = bool("p****n" in dlg_scene.get("reponse_filtree", "") and dlg_scene.get("citation_exacte") == "« putain »" and dlg_ok)
    Ctl.append(S.controle(
        "R7-coherence", "R7 — cohérence R2 : réponse filtrée p****n et citation exacte « putain » visibles ensemble, mode brut disponible",
        "PASS" if coherence_ok else "ECHEC", "moyen" if not coherence_ok else None,
        "Lecture de la capture DIALOGUE et de l'état headless ; correspondance avec le contrôle R2 de la Partie 1.",
        {"capture": "data/lab/s66/preuves_visuelles/01_dialogue_filtre_citation.png", "scene": dlg_scene, "dialogue_headless": {"reponse": dlg_rep, "citation": dlg_cit}},
        "Vérifier le câblage de l'écran DIALOGUE.",
    ))

    # ---- dettes visuelles E1-07 / E1-08 / E1-09 ----
    cons_visible = bool(cons_scene.get("visible_detail"))
    entete_ok = bool("S64" in entete and "S62" not in entete)
    Ctl.append(S.controle(
        "R7-entete", "R7/dette E1-08 — l'en-tête affiche la session S64 réparée (plus de S62)",
        "PASS" if entete_ok else "ECHEC", "faible" if not entete_ok else None,
        "Lecture du libellé d'en-tête dans la fenêtre réelle (captures 01-04) et inventaire headless.",
        {"entete": entete}, "Mettre l'en-tête S64.",
    ))
    Ctl.append(S.controle(
        "R7-fiche-complete", "R7/dette E1-09 — la section FICHE COMPLÈTE du CONSTRUCTEUR est visible dans la fenêtre",
        "PASS" if cons_visible else "ECHEC", "moyenne" if not cons_visible else None,
        "Capture réelle du CONSTRUCTEUR à la taille par défaut 1360x860 ; mesure de la zone de texte visible (winfo_ismapped + hauteur > 30) et lecture du contenu.",
        {"capture": "data/lab/s66/preuves_visuelles/04_constructeur_fiche_complete.png", "visible_detail": cons_visible,
         "extrait": str(cons_scene.get("detail", ""))[:240]},
        "Rendre la zone visible.",
    ))
    Ctl.append(S.controle(
        "R7-troncatures", "R7/dette E1-07 — troncatures visuelles : barres de défilement horizontales ajoutées à tous les tableaux, textes des nouveaux écrans ajustés, captures relues",
        "DETTE", "moyenne",
        "Inspection visuelle des captures 01-04 et du code de l'écran CHIMIE (effets courts + barre horizontale), BIOGRAPHIE (texte enveloppé), DIALOGUE (champs et libellés ajustés), CONSTRUCTEUR (hauteurs réduites).",
        {"captures_relues": ["01_dialogue_filtre_citation.png", "02_chimie_profils.png", "03_biographie_sources.png", "04_constructeur_fiche_complete.png"],
         "corrections": ["en-tête S64", "labels avec wraplength", "barres horizontales sur tous les arbres", "hauteur des tableaux du CONSTRUCTEUR réduite pour libérer la fiche complète"],
         "constat": "les 4 écrans nouveaux/réparés sont lisibles sur les captures ; les anciens écrans (ORGANES, FUSION, JOURNAL, PARLER, MOUVEMENTS) disposent désormais d'une barre horizontale mais n'ont pas tous été recapturés un par un dans S66"},
        "Recapture visuelle écran par écran des 8 anciens écrans en session ultérieure si exigé.",
    ))

    notes = ["Captures réelles Tk avec ImageGrab(window=HWND) ; le clic souris OS reste impossible (Windows), le harnais widget réel est déclaré en dette de méthode.",
             "La capture BIOGRAPHIE sera régénérée après R8/R9 (hash S64 à jour + chiffres de naissance)."]
    res = S.partie("4", "R7 — écrans CHIMIE, BIOGRAPHIE, bascule, citation/filtre visibles", "Captures réelles Tk, inventaire headless, lecture des scènes et du fichier d'état.", Ctl, notes=notes)
    S.journaliser("S66-R7-ecrans", "ecrans CHIMIE et BIOGRAPHIE construits, bascule de profil par bouton reel, en-tete S64 et fiche complete visibles", [S.LAB / "captures.json"], {"ok": res["ok"], "n_controles": len(Ctl)})
    return res


if __name__ == "__main__":
    res = executer()
    S.sauver("4_ecrans", res)
    print(S.json.dumps({"partie": "4", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
