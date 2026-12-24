#!/usr/bin/env python3
"""Harnais visuel S65 — scene unique dans une copie bac a sable de l'application Numenia.

Copier le projet (scripts/, configs/, data/constructeur, data/lab/s61, s62, s64, s40/core/identity_eval.json,
data/oeuvres) dans un dossier temporaire, copier ce fichier dans <bac_a_sable>/scripts/, puis lancer :
    .venv/Scripts/python.exe <bac_a_sable>/scripts/scene_visuelle.py constructeur_apres C:/Temp/s65_scene.log
La fenetre Tk reelle s'ouvre ; la scene s'execute apres 500 ms sur les widgets reels et le resultat est ecrit dans le log.
Scenes : organes, objectifs, fusion, journal, api, parler, mouvements, constructeur, constructeur_apres.
Aucune ecriture dans le projet original : tout se passe dans la copie bac a sable.
"""
import json
import sys
import time
import traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import numenia_app as W  # noqa: E402

SCENE = sys.argv[1] if len(sys.argv) > 1 else "organes"
LOG = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("scene_visuelle.log")


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.time():.3f} {msg}\n")


def trouver_bouton(widget, texte):
    import tkinter as tk
    if isinstance(widget, tk.Button) and str(widget.cget("text")) == texte:
        return widget
    for enfant in widget.winfo_children():
        r = trouver_bouton(enfant, texte)
        if r is not None:
            return r
    return None


def main():
    tk, ttk, mb = W._tk()
    root = tk.Tk()
    app = W.ApplicationPC(root, auto=False)

    def scene():
        try:
            res = {}
            if SCENE in app.onglets:
                app.onglets[SCENE].invoke()
                res["ecran"] = app.ecran
            elif SCENE == "constructeur_apres":
                app.onglets["constructeur"].invoke()
                tree = app.con_tree
                tree.see("appellation")
                tree.selection_set("appellation")
                tree.focus("appellation")
                tree.event_generate("<<TreeviewSelect>>")
                avant = {"cle": app.con_cle_var.get(), "valeur": app.con_valeur.get()}
                app.con_valeur.delete(0, "end")
                app.con_valeur.insert(0, "Camille")
                b = trouver_bouton(root, "corriger la ligne")
                b.invoke()
                d = W.donnees_constructeur()
                ligne = [r for r in d["lignes"] if r["cle"] == "appellation"]
                res = {"ecran": app.ecran, "avant": avant, "statut": app.statut_label.cget("text"),
                       "ligne_appellation": ligne[0] if ligne else None, "info": app.con_info.cget("text"),
                       "nb_hypotheses": len(d.get("hypotheses", [])),
                       "detail_contient_appel": "appellation" in app.con_detail.get("1.0", "end")}
            else:
                res = {"erreur": "scene inconnue"}
            log(json.dumps({"ok": True, "scene": SCENE, "resultat": res}, ensure_ascii=False))
        except Exception:
            log(json.dumps({"ok": False, "scene": SCENE, "trace": traceback.format_exc()}, ensure_ascii=False))

    root.after(500, scene)
    root.mainloop()


if __name__ == "__main__":
    main()
