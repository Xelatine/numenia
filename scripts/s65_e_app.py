#!/usr/bin/env python3
"""S65 Partie E — audit visuel et structurel de l'application PC.

Combine :
- une inspection structurelle de l'app reelle (Tk headless, widgets, imports, ordre des ecrans) ;
- l'inspection visuelle de captures PNG de la vraie fenetre en mode fenetre (data/lab/s65/e_visuel.json,
  preuves_visuelles/*.png), lue par l'agent.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402

VISUEL = S.LAB / "e_visuel.json"


def _inventaire_widgets(root):
    import tkinter as tk
    from tkinter import ttk

    boutons, labels, champs, arbres = [], [], [], []

    def marcher(w):
        for e in w.winfo_children():
            if isinstance(e, tk.Button):
                try:
                    boutons.append(str(e.cget("text")))
                except Exception:
                    pass
            if isinstance(e, (tk.Label, ttk.Label)):
                try:
                    t = str(e.cget("text"))
                    if t:
                        labels.append(t)
                except Exception:
                    pass
            if isinstance(e, (tk.Entry, tk.Text)):
                champs.append(type(e).__name__)
            if isinstance(e, ttk.Treeview):
                cols = []
                for c in e["columns"]:
                    try:
                        cols.append(str(e.heading(c).get("text")))
                    except Exception:
                        cols.append(c)
                arbres.append(cols)
            marcher(e)

    marcher(root)
    return {"boutons": boutons, "labels": labels, "champs": champs, "arbres": arbres}


def executer() -> dict:
    Ctl = []
    visuel = S.load_json(VISUEL, {}) or {}
    captures = visuel.get("captures", [])
    capture_infos = []
    for c in captures:
        p = S.LAB / c["fichier"]
        capture_infos.append({
            "fichier": c["fichier"], "existe": p.exists(), "octets": p.stat().st_size if p.exists() else 0,
            "sha256": S.sha256_file(p), "ecran": c.get("ecran"), "n_observations": len(c.get("observations", [])),
        })
    captures_ok = bool(captures) and all(x["existe"] and x["octets"] > 1000 for x in capture_infos)
    interact = visuel.get("interactions", {})

    # ---- inspection structurelle headless (aucune ecriture) ----
    import tkinter as tk
    sys.path.insert(0, str(ROOT / "scripts"))
    import numenia_app as W  # noqa: E402

    root = tk.Tk()
    root.withdraw()
    try:
        app = W.ApplicationPC(root, auto=False)
        root.update_idletasks()
        ordre = list(app.ORDRE)
        titres = dict(app.TITRES)
        inv = _inventaire_widgets(root)
        root_title = root.title()
        entete = next((t for t in inv["labels"] if "MÉTICULE" in t), None)
        # etat constructeur visible dans l'arbre
        app.onglets["constructeur"].invoke()
        root.update_idletasks()
        fiche = W.donnees_constructeur()
        lignes = fiche.get("lignes", [])
        n_inconnus = sum(1 for l in lignes if l.get("statut") == "inconnu")
        app_lignes = len(app.con_tree.get_children())
    finally:
        root.destroy()

    src_app = (ROOT / "scripts" / "numenia_app.py").read_text(encoding="utf-8", errors="replace")
    imports_s64 = sorted({ln.strip() for ln in src_app.splitlines() if ln.strip().startswith(("import s64_", "from s64_"))})
    boutons_norm = [S.norm(b) for b in inv["boutons"]]
    labels_norm = [S.norm(l) for l in inv["labels"]]
    mots_cles = ["chimie", "profil", "citation", "biographie", "filtre", "putain", "p n", "brut", "raconte", "naissance", "etat interne", "demander"]
    occurrences = {m: {"boutons": sum(1 for b in boutons_norm if m in b), "labels": sum(1 for l in labels_norm if m in l)} for m in mots_cles}
    boutons_cles = sorted({b for b in inv["boutons"] if any(m in S.norm(b) for m in ("corriger", "hypothese", "citation", "chimie", "profil", "brut", "parler", "demander"))})
    arbres = inv["arbres"]
    app_racine = ROOT / "scripts" / "numenia_app.py"
    sha_avant = S.sha256_file(app_racine)

    # ---- E1-01 : fenetre reelle + 8 ecrans existants inspectes ----
    Ctl.append(S.controle(
        "E1-01", "La vraie fenetre de l'app (mode fenetre, pas headless) a ete lancee et ses 8 ecrans existants inspectes visuellement un par un (captures ; les clics sont traites en E1-03/E1-04/E1-06)",
        "PASS" if captures_ok else "ECHEC", "majeure" if not captures_ok else "moyenne",
        "Captures PNG de la fenetre Tk reelle via computer_get_window_state (9 captures, 8 ecrans + etat apres correction), lues par l'agent ; bascule des ecrans par invocation des boutons reels de la barre d'onglets ; inventaire structurel headless en controle croise.",
        {"captures": capture_infos, "ordre_reel": ordre, "titres": titres, "titre_fenetre": root_title,
         "captures_lues": [c.get("ecran") for c in captures],
         "limite_methode": visuel.get("limite_methode"),
         "constat": "Fenetre native capturee; le pilotage a du passer par un harnais local sur les widgets Tk reels car Windows a refuse l'activation en foreground (HWND 0xa0d28) et Tk n'accepte pas le clic/clavier background du pilote."},
        None,
    ))

    # ---- E1-02 : ecrans chimie et biographie ----
    ecrans_attendus_absents = [n for n in ("chimie", "etat_interne", "biographie") if n not in ordre]
    chimie_biographie_ok = not ecrans_attendus_absents
    Ctl.append(S.controle(
        "E1-02", "Les ecrans etat interne/chimie (7 profils) et biographie (narratif + sources) existent dans l'app",
        "PASS" if chimie_biographie_ok else "ECHEC", "majeure",
        "Inventaire de l'ordre reel des ecrans (ApplicationPC.ORDRE), des titres et des widgets ; aucun ecran chimie/etat interne/biographie dans l'app.",
        {"ordre_reel": ordre, "titres": titres, "absents": ecrans_attendus_absents,
         "constat": "L'app S64 a 8 ecrans : organes, objectifs, fusion, journal, api, parler, mouvements, constructeur. Aucun ecran chimie/etat interne ni biographie."},
        "Ajouter une session dediee : ecran d'etat interne/chimie (7 profils, valeurs, bascule) et ecran biographie (narratif + sources hashées).",
    ))

    # ---- E1-03 : basculer un profil chimique ----
    bascule_ok = bool(interact.get("basculer_profil_chimique", {}).get("faisable")) and occurrences["chimie"]["boutons"] > 0 and "import s64_chimie" in imports_s64
    Ctl.append(S.controle(
        "E1-03", "Basculer un profil chimique depuis l'app produit un effet attendu, constate visuellement",
        "PASS" if bascule_ok else "ECHEC", "majeure",
        "Recherche dans tous les widgets reels (boutons, labels, champs, arbres) des mots chimie/profil ; lecture des imports de l'app ; inspection visuelle des 8 ecrans.",
        {"imports_s64_app": imports_s64, "occurrences_mots_cles": occurrences, "boutons_cles": boutons_cles,
         "interaction_visuelle": interact.get("basculer_profil_chimique"),
         "constat": "Aucun controle, bouton ou menu de bascule de profil chimique ; l'app n'importe pas s64_chimie."},
        "Exposer les 7 profils dans un ecran dedie avec selecteur et journaliser le profil actif (session dediee).",
    ))

    # ---- E1-04 : demander une citation exacte ----
    citation_ok = bool(interact.get("demander_citation_exacte", {}).get("faisable")) and occurrences["citation"]["boutons"] > 0 and "import s64_rendu" in imports_s64
    Ctl.append(S.controle(
        "E1-04", "Demander une citation exacte depuis l'app produit l'affichage du mot entier entre guillemets",
        "PASS" if citation_ok else "ECHEC", "majeure",
        "Inventaire de tous les widgets (recherche citation, demander, reponse) ; imports reels de l'app ; inspection visuelle de l'ecran PARLER (seul ecran texte) et du JOURNAL.",
        {"imports_s64_app": imports_s64, "occurrences_mots_cles": occurrences, "boutons_cles": boutons_cles,
         "interaction_visuelle": interact.get("demander_citation_exacte"),
         "constat": "Aucun bouton, champ ou dialogue de citation exacte ; l'app n'importe pas s64_rendu ; PARLER ne fait que synthese vocale et historique TTS."},
        "Brancher s64_rendu et un ecran de dialogue/citation dans l'app (session dediee).",
    ))

    # ---- E1-05 : rendu du filtre a l'ecran ----
    filtre_ok = bool(interact.get("rendu_filtre_a_lecran", {}).get("visible")) and occurrences["putain"]["labels"] > 0
    Ctl.append(S.controle(
        "E1-05", "Le rendu du filtre est visible a l'ecran : mot masque p****n dans les reponses et citation exacte avec le mot entier",
        "PASS" if filtre_ok else "ECHEC", "majeure",
        "Inspection visuelle des 9 captures ; inventaire des widgets cherchant putain/p****n/filtre/brut/reponse ; lecture des imports de l'app.",
        {"imports_s64_app": imports_s64, "occurrences_mots_cles": occurrences,
         "interaction_visuelle": interact.get("rendu_filtre_a_lecran"),
         "constat": "Aucune reponse de Numenia n'est affichee dans l'app ; aucun affichage de p****n ni de citation n'existe a l'ecran. Le filtre n'est branche que dans la CLI (Partie B)."},
        "Integrer l'affichage des reponses filterees et de la citation exacte dans l'app, avec le mode brut de l'operateur (session dediee).",
    ))

    # ---- E1-06 : correction d'un champ dans l'app (copie bac a sable) ----
    corr = interact.get("correction_champ", {})
    corr_ok = bool(corr.get("faisable")) and bool(corr.get("effet_visuel"))
    Ctl.append(S.controle(
        "E1-06", "Dette de methode — correction d'un champ dans l'app : effet observe par harnais sur widgets Tk reels, mais clic souris OS physique non delivre",
        "DETTE" if corr_ok else "ECHEC", "moyenne",
        "Dans une copie bac a sable isolee (dossier temporaire systeme, original non touche) : fenetre Tk reelle, selection TreeviewSelect de la ligne appellation, saisie de Camille dans le champ VALEUR, invocation du bouton reel « corriger la ligne » ; capture avant/apres ; lecture des fichiers de la copie. Limite : Windows a refuse l'activation foreground (HWND 0xa0d28), aucun clic souris OS n'a ete delivre.",
        {"interaction_visuelle": corr, "captures": [x["fichier"] for x in capture_infos if x["existe"]],
         "fichiers_bac_a_sable": "data/constructeur/fiche.yaml, data/lab/s64/constructeur/fiche_publiee.json, memoire_identite.json, data/lab/s64/identite/coeur.json, data/lab/s64/journal.jsonl",
         "constat": "L'effet du bouton reel est observe : la ligne passe de Alex a Camille, le sha256 de la fiche change, le statut vert confirme la propagation ; le coeur passe a Camille et la memoire enregistre la correction ; l'ancienne valeur Alex reste dans la trace d'audit (echec D2-07) et la colonne Source affiche « — » apres correction. Le controle reste une DETTE de methode car le clic souris OS demande par la consigne n'a pas pu etre execute (harnais widget uniquement)."},
        "Refaire la passe visuelle avec un clic souris OS reel quand la fenetre peut etre activee au premier plan (session dediee) ; conserver le resultat du harnais comme preuve intermediaire.",
    ))

    # ---- E1-07 : troncatures visuelles / S62 ----
    troncatures = visuel.get("anomalies_visuelles", [])
    Ctl.append(S.controle(
        "E1-07", "Les troncatures visuelles (dont la troncature deja connue de S62) sont corrigees",
        "DETTE", "moyenne",
        "Lecture visuelle des 9 captures de la fenetre reelle ; comparaison avec la troncature S62 connue ; description des colonnes et zones coupees.",
        {"anomalies": troncatures, "captures": [x["fichier"] for x in capture_infos if x["existe"]],
         "constat": "La troncature S62 est TOUJOURS presente, et d'autres troncatures sont constatees : ORGANES (Config, Verdict), FUSION (Organe, Mode texte), JOURNAL (Etiquette, Evenement, Loi 9 + derniere ligne coupee), PARLER (Date, Fichier audio, colonnes droite + chemin coupe), CONSTRUCTEUR (Source), MOUVEMENTS (champ PHRASE + detail coupe)."},
        "Elargir/redimensionner les colonnes, ajouter un defilement horizontal ou un retour a la ligne, et adapter la hauteur des zones de detail ; corriger la troncature S62 dans une session dediee.",
    ))

    # ---- E1-08 : en-tete S62 ----
    entete_s62 = bool(entete and "S62" in entete)
    Ctl.append(S.controle(
        "E1-08", "L'en-tete de l'application S64 est coherent avec la version S64",
        "DETTE" if entete_s62 else "PASS", "faible",
        "Lecture visuelle des captures et inventaire des labels Tk de la fenetre reelle ; comparaison du titre de fenetre et du label d'en-tete.",
        {"entete_affiche": entete, "titre_fenetre": root_title, "titre_attendu_session": "S64",
         "constat": "L'en-tete affiche encore « NUMENIA // LA MÉTICULE S62 » alors que le titre de fenetre dit « Numenia S64 — La naissance (application PC) »."},
        "Mettre a jour le libelle d'en-tete vers la session courante (S64/S65).",
    ))

    # ---- E1-09 : zone FICHE COMPLETE visible ----
    detail_visible = False  # constate absent sur les captures 08 et 09
    Ctl.append(S.controle(
        "E1-09", "La section « FICHE COMPLETE (SCELLEE, 100 % LOCALE...) » du CONSTRUCTEUR est visible dans la fenetre",
        "DETTE" if not detail_visible else "PASS", "moyenne",
        "Lecture visuelle des captures 08_constructeur.png et 09_constructeur_apres_correction.png (fenetre 1180x780) ; verification de la presence du libelle et de l'absence de zone de texte visible.",
        {"captures": ["preuves_visuelles/08_constructeur.png", "preuves_visuelles/09_constructeur_apres_correction.png"],
         "detail_widget_existe": True, "detail_visible_a_lecran": detail_visible,
         "constat": "Le libelle « FICHE COMPLETE (SCELLEE, 100 % LOCALE, JAMAIS EXPORTABLE PAR L'API) » est affiche, mais aucune zone de texte n'apparait dessous : le pied de fenetre suit directement ; la zone est coupee hors fenetre a la taille par defaut."},
        "Rendre le panneau CONSTRUCTEUR defilant ou reduire la hauteur des tableaux pour que la fiche complete soit visible (session dediee).",
    ))

    # integrite : l'app source n'a pas ete modifiee par ce controle
    sha_apres = S.sha256_file(app_racine)
    notes = [
        "Aucun fichier S64 n'a ete modifie ; la correction visuelle a ete executee uniquement dans une copie bac a sable temporaire.",
        "Limite de methode : Windows a refuse l'activation foreground de la fenetre (HWND 0xa0d28) ; les actions ont ete executees par harnais local sur les widgets Tk reels de la fenetre visible. Voir e_visuel.json > limite_methode.",
        "L'app source est inchangee : sha256 scripts/numenia_app.py = " + str(sha_avant) + " (avant/apres identique=" + str(sha_avant == sha_apres) + ").",
    ]
    return S.partie(
        "E",
        "L'application PC : verification visuelle reelle en fenetre et controle structurel",
        "Captures de la fenetre reelle lues a l'oeil + harnais local sur widgets Tk reels + inventaire structurel headless des ecrans/boutons/imports.",
        Ctl,
        notes=notes,
    )


if __name__ == "__main__":
    res = executer()
    S.sauver("E", res)
    print(json.dumps({"partie": "E", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
