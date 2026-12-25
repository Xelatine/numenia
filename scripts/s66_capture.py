#!/usr/bin/env python3
"""S66 — captures de la vraie fenêtre Tk (mode fenêtre, pas headless).

Ouvre l'application réelle, invoque les boutons réels, lit les zones de texte
et capture la fenêtre avec PIL.ImageGrab. Écrit un journal JSON des scènes.
Aucun clic souris OS : les actions passent par les widgets Tk réels (.invoke()).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import numenia_app as W  # noqa: E402


def trouver_bouton(widget, contient):
    import tkinter as tk

    if isinstance(widget, tk.Button) and contient.lower() in str(widget.cget("text")).lower():
        return widget
    for enfant in widget.winfo_children():
        r = trouver_bouton(enfant, contient)
        if r is not None:
            return r
    return None


def scene(app, root):
    nom = app.ecran
    res = {"ecran": nom}
    if nom == "dialogue":
        b = trouver_bouton(root, "afficher la surface")
        b.invoke()
        root.update()
        b2 = trouver_bouton(root, "citation exacte")
        b2.invoke()
        root.update()
        res["reponse_filtree"] = app.dlg_reponse.get("1.0", "end").strip()
        res["citation_exacte"] = app.dlg_citation.get("1.0", "end").strip()
        res["info"] = app.dlg_info.cget("text")
    elif nom == "chimie":
        b = trouver_bouton(root, "activer urgence")
        if b is not None:
            b.invoke()
            root.update()
        res["profils"] = [app.chimie_tree.item(i, "values") for i in app.chimie_tree.get_children()]
        res["actif"] = app.chimie_actif.cget("text") if hasattr(app, "chimie_actif") else None
        res["reponse_effet"] = app.chimie_reponse.get("1.0", "end").strip() if hasattr(app, "chimie_reponse") else None
        res["etat_fichier"] = W.CHIMIE.etat_actif()["actifs"]
    elif nom == "biographie":
        res["sources"] = [app.bio_tree.item(i, "values") for i in app.bio_tree.get_children()]
        res["narratif"] = app.bio_zone.get("1.0", "end").strip()[:900]
        if app.bio_tree.get_children():
            premier = app.bio_tree.get_children()[0]
            app.bio_tree.selection_set(premier)
            app.bio_tree.focus(premier)
            app.bio_tree.event_generate("<<TreeviewSelect>>")
            root.update()
        res["source_selectionnee"] = app.bio_source_detail.cget("text") if hasattr(app, "bio_source_detail") else None
    elif nom == "constructeur":
        res["detail"] = app.con_detail.get("1.0", "end").strip()[:300]
        res["visible_detail"] = bool(app.con_detail.winfo_ismapped() and app.con_detail.winfo_height() > 30)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ecran", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--journal", default=None)
    args = ap.parse_args()
    out = Path(args.sortie)
    out.parent.mkdir(parents=True, exist_ok=True)
    tk, _ttk, _mb = W._tk()
    from PIL import ImageGrab

    root = tk.Tk()
    root.geometry("1360x860+16+16")
    app = W.ApplicationPC(root, auto=False)
    journal = {"ok": False, "ecran": args.ecran, "capture": str(out), "scene": {}}

    def action():
        try:
            app.onglets[args.ecran].invoke()
            root.update_idletasks()
            root.update()
            time.sleep(0.25)
            journal["scene"] = scene(app, root)
            root.update_idletasks()
            root.update()
            time.sleep(0.25)
            x, y = root.winfo_rootx(), root.winfo_rooty()
            w, h = root.winfo_width(), root.winfo_height()
            root.lift()
            root.attributes("-topmost", True)
            root.update_idletasks()
            root.update()
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetAncestor(root.winfo_id(), 2)
            except Exception:
                hwnd = None
            img = None
            if hwnd:
                try:
                    img = ImageGrab.grab(window=hwnd)
                except Exception:
                    img = None
            if img is None or not img.getbbox() or img.convert("L").getextrema() == (0, 0):
                img = ImageGrab.grab(bbox=(x, y, x + w, y + h), include_layered_windows=True, all_screens=True)
            img.save(out, "PNG")
            extr = img.convert("L").getextrema()
            journal.update({"ok": bool(out.stat().st_size > 1500 and extr != (0, 0)), "fenetre": [x, y, w, h], "octets": out.stat().st_size,
                            "hwnd": int(hwnd) if hwnd else None, "extrema_luma": list(extr), "image_taille": list(img.size),
                            "titre_fenetre": root.title()})
        except Exception:
            journal["trace"] = traceback.format_exc()
        finally:
            if args.journal:
                pj = Path(args.journal)
                pj.parent.mkdir(parents=True, exist_ok=True)
                try:
                    acc = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else []
                except Exception:
                    acc = []
                acc.append(journal)
                pj.write_text(json.dumps(acc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            try:
                root.destroy()
            except Exception:
                pass

    root.after(700, action)
    root.mainloop()
    print(json.dumps({"ok": journal.get("ok"), "capture": str(out), "scene": journal.get("scene")}, ensure_ascii=False))
    return 0 if journal.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
