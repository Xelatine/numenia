#!/usr/bin/env python3
"""S66 — tentative réelle de clic souris OS au premier plan (dette E1-06).

Ouvre la vraie fenêtre Tk, tente de l'activer au premier plan (AttachThreadInput
+ Alt + SetForegroundWindow), puis clique avec SetCursorPos/mouse_event :
  1. onglet DIALOGUE, bouton « afficher la surface (filtrée) », bouton
     « demander citation exacte » ;
  2. onglet CONSTRUCTEUR, ligne « appellation » du tableau, champ VALEUR
     (saisie clavier OS), bouton « corriger la ligne » — dans une COPIE
     temporaire des fichiers (l'original n'est jamais touché).

Écrit un JSON honnête : si Windows refuse le premier plan, fg_ok=false et
les clics ne sont pas envoyés (jamais un PASS déguisé).
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import shutil
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import numenia_app as W  # noqa: E402
import s64_common as C  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_chimie as CH  # noqa: E402


def _sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _trouver(w, cls_name, contient):
    for c in w.winfo_children():
        if c.winfo_class() == cls_name or isinstance(c, (tk.Button, tk.Entry, tk.Text)):
            try:
                if isinstance(c, tk.Button) and contient.lower() in str(c.cget("text")).lower():
                    return c
            except Exception:
                pass
        r = _trouver(c, cls_name, contient)
        if r is not None:
            return r
    return None


def main() -> int:
    reels = [ROOT / "data/constructeur/fiche.yaml", ROOT / "data/lab/s64/constructeur/memoire_identite.json",
             ROOT / "data/lab/s64/identite/coeur.json", ROOT / "data/lab/s64/journal.jsonl",
             ROOT / "data/lab/s64/chimie/etat_actif.json"]
    hashes_avant = {str(p.relative_to(ROOT)): _sha(p) for p in reels}
    tmp = Path(tempfile.mkdtemp(prefix="s66_clic_reel_"))
    (tmp / "constructeur").mkdir(parents=True, exist_ok=True)
    (tmp / "lab").mkdir(parents=True, exist_ok=True)
    (tmp / "identite").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "data/constructeur/fiche.yaml", tmp / "constructeur" / "fiche.yaml")
    seal_src = ROOT / "data/constructeur/fiche.scellement.json"
    if seal_src.exists():
        shutil.copy2(seal_src, tmp / "constructeur" / "fiche.scellement.json")
    for nom in ("fiche_publiee.json", "memoire_identite.json", "conversations.json", "scellement.json", "archives_corrections.jsonl", "archives_manifest.json"):
        src = ROOT / "data/lab/s64/constructeur" / nom
        if src.exists():
            shutil.copy2(src, tmp / "lab" / nom)
    for nom in ("coeur.json", "coeur.scellement.json"):
        src = ROOT / "data/lab/s64/identite" / nom
        if src.exists():
            shutil.copy2(src, tmp / "identite" / nom)
    shutil.copy2(ROOT / "data/lab/s64/journal.jsonl", tmp / "identite" / "journal.jsonl")
    (tmp / "chimie").mkdir(parents=True, exist_ok=True)
    for src in (ROOT / "data/lab/s64/chimie").glob("*.json"):
        shutil.copy2(src, tmp / "chimie" / src.name)
    # Redirection du système vers la copie (les originaux restent intacts).
    CONS.FICHE_PATH = tmp / "constructeur" / "fiche.yaml"
    CONS.SEAL_PATH = tmp / "constructeur" / "fiche.scellement.json"
    CONS.LAB_DIR = tmp / "lab"
    CONS.PUBLIEE_PATH = tmp / "lab" / "fiche_publiee.json"
    CONS.MEMOIRE_IDENTITE = tmp / "lab" / "memoire_identite.json"
    CONS.CONVERSATIONS_PATH = tmp / "lab" / "conversations.json"
    CONS.SEAL_LAB_PATH = tmp / "lab" / "scellement.json"
    CONS.ARCHIVE_CORRECTIONS = tmp / "lab" / "archives_corrections.jsonl"
    CONS.ARCHIVE_MANIFEST = tmp / "lab" / "archives_manifest.json"
    ID.COEUR_PATH = tmp / "identite" / "coeur.json"
    ID.COEUR_SCEL = tmp / "identite" / "coeur.scellement.json"
    C.JOURNAL = tmp / "identite" / "journal.jsonl"
    C.LAB = tmp / "identite"  # journaliser() ecrit dans LAB/journal.jsonl : tout reste dans la copie
    CH.DIR = tmp / "chimie"
    CH.ETAT_ACTIF_PATH = tmp / "chimie" / "etat_actif.json"

    root = tk.Tk()
    root.geometry("1360x860+16+16")
    app = W.ApplicationPC(root, auto=False)
    root.update_idletasks()
    root.update()
    time.sleep(0.3)
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    hwnd = u.GetAncestor(root.winfo_id(), 2)
    fg_avant = u.GetForegroundWindow()
    tentatives = []
    fg_apres = fg_avant
    fg_est_fenetre = False
    for essai in range(4):
        try:
            root.deiconify()
            root.lift()
            root.attributes("-topmost", True)
            root.focus_force()
            root.update_idletasks()
            root.update()
            u.ShowWindow(hwnd, 5)
            fg_courant = u.GetForegroundWindow()
            fg_tid = u.GetWindowThreadProcessId(fg_courant, None)
            cur_tid = k.GetCurrentThreadId()
            u.AttachThreadInput(cur_tid, fg_tid, True)
            u.AllowSetForegroundWindow(-1)
            for _ in range(2):
                u.keybd_event(0x12, 0, 0, 0)
                u.keybd_event(0x12, 0, 2, 0)
                time.sleep(0.05)
            u.ShowWindow(hwnd, 9)
            u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
            u.BringWindowToTop(hwnd)
            u.SetForegroundWindow(hwnd)
            u.SetFocus(hwnd)
            try:
                u.SwitchToThisWindow(hwnd, True)
            except Exception:
                pass
            u.AttachThreadInput(cur_tid, fg_tid, False)
        except Exception:
            pass
        time.sleep(0.35)
        root.update()
        fg_apres = u.GetForegroundWindow()
        fg_est_fenetre = bool(fg_apres and (u.GetAncestor(fg_apres, 2) == hwnd or fg_apres == hwnd or fg_apres == root.winfo_id()))
        tentatives.append({"essai": essai + 1, "fg_avant": int(fg_courant or 0), "fg_apres": int(fg_apres or 0), "ok": fg_est_fenetre})
        if fg_est_fenetre:
            break
        time.sleep(0.2)

    def clic_widget(widget) -> bool:
        if widget is None or not widget.winfo_ismapped():
            return False
        root.update_idletasks()
        x = widget.winfo_rootx() + widget.winfo_width() // 2
        y = widget.winfo_rooty() + widget.winfo_height() // 2
        u.SetCursorPos(int(x), int(y))
        time.sleep(0.12)
        u.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.04)
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.35)
        root.update()
        return True

    def taper(texte: str) -> None:
        for ch in texte:
            code = u.VkKeyScanW(ord(ch))
            vk = code & 0xFF
            shift = (code >> 8) & 1
            if shift:
                u.keybd_event(0x10, 0, 0, 0)
            u.keybd_event(vk, 0, 0, 0)
            u.keybd_event(vk, 0, 2, 0)
            if shift:
                u.keybd_event(0x10, 0, 2, 0)
            time.sleep(0.04)

    res = {"ok": False, "hwnd": int(hwnd or 0), "fg_avant": int(fg_avant or 0), "fg_apres": int(fg_apres or 0),
           "fg_est_fenetre": fg_est_fenetre, "fg_bloque_par_windows": not fg_est_fenetre,
           "tentatives": tentatives, "etapes": {}, "sandbox": str(tmp)}
    if fg_est_fenetre:
        # 1) DIALOGUE : clic onglet + deux boutons d'action réels
        e = res["etapes"]
        clic_widget(app.onglets["dialogue"])
        e["onglet_dialogue"] = app.ecran == "dialogue"
        b_surf = _trouver(root, "Button", "afficher la surface")
        clic_widget(b_surf)
        rep = app.dlg_reponse.get("1.0", "end").strip()
        e["bouton_surface"] = {"texte": rep, "ok": "p****n" in rep}
        b_cit = _trouver(root, "Button", "demander citation")
        clic_widget(b_cit)
        cit = app.dlg_citation.get("1.0", "end").strip()
        e["bouton_citation"] = {"texte": cit, "ok": cit == "« putain »"}
        # 2) CONSTRUCTEUR : clic onglet + ligne appellation + champ + clic corriger
        clic_widget(app.onglets["constructeur"])
        e["onglet_constructeur"] = app.ecran == "constructeur"
        tree = app.con_tree
        root.update_idletasks()
        root.update()
        items = list(tree.get_children())
        bbox = None
        row_click = False
        if "appellation" in items:
            tree.see("appellation")
            root.update_idletasks()
            root.update()
            bbox = tree.bbox("appellation", "#1")
        if bbox:
            x = tree.winfo_rootx() + bbox[0] + bbox[2] // 2
            y = tree.winfo_rooty() + bbox[1] + bbox[3] // 2
            u.SetCursorPos(int(x), int(y))
            time.sleep(0.12)
            u.mouse_event(0x0002, 0, 0, 0, 0)
            u.mouse_event(0x0004, 0, 0, 0, 0)
            time.sleep(0.35)
            root.update()
            row_click = "appellation" in tree.selection()
        e["ligne_appellation"] = {"items": items, "bbox": bbox, "selection": list(tree.selection()), "ok": row_click}
        entree = app.con_valeur
        clic_widget(entree)
        entree.delete(0, "end")
        taper("Camille")
        root.update()
        e["saisie"] = {"valeur": entree.get(), "ok": entree.get() == "Camille"}
        b_cor = _trouver(root, "Button", "corriger la ligne")
        clic_widget(b_cor)
        fiche = CONS.charger_fiche() or {}
        valeur = (fiche.get("champs", {}).get("appellation") or {}).get("valeur")
        statut = app.statut_label.cget("text") if hasattr(app, "statut_label") else ""
        e["bouton_corriger"] = {"valeur_fiche_copie": valeur, "statut": statut, "ok": valeur == "Camille"}
        # 3) CHIMIE : clic onglet + bouton « activer urgence » dans la copie d'état
        clic_widget(app.onglets["chimie"])
        e["onglet_chimie"] = app.ecran == "chimie"
        rep_avant = app.chimie_reponse.get("1.0", "end").strip() if hasattr(app, "chimie_reponse") else ""
        b_urg = _trouver(root, "Button", "activer urgence")
        clic_widget(b_urg)
        etat_ch = CH.etat_actif()
        rep_apres = app.chimie_reponse.get("1.0", "end").strip() if hasattr(app, "chimie_reponse") else ""
        e["bascule_chimie"] = {"actifs": etat_ch.get("actifs"), "reponse_avant": rep_avant, "reponse_apres": rep_apres,
                               "reponse_changee": bool(rep_avant and rep_apres and rep_avant != rep_apres),
                               "ok": bool("urgence" in (etat_ch.get("actifs") or []) and rep_avant and rep_apres and rep_avant != rep_apres)}
        res["ok"] = bool(e.get("onglet_dialogue") and e["bouton_surface"]["ok"] and e["bouton_citation"]["ok"]
                         and e.get("onglet_constructeur") and row_click and e["saisie"]["ok"] and e["bouton_corriger"]["ok"]
                         and e.get("onglet_chimie") and e["bascule_chimie"]["ok"])
    try:
        root.attributes("-topmost", False)
        root.destroy()
    except Exception:
        pass
    hashes_apres = {str(p.relative_to(ROOT)): _sha(p) for p in reels}
    res["originaux_intacts"] = bool(hashes_avant == hashes_apres)
    res["originaux"] = {"avant": hashes_avant, "apres": hashes_apres}
    res["sandbox_fiche"] = str(tmp / "constructeur" / "fiche.yaml")
    res["methode"] = "Tk réel visible + AttachThreadInput/AllowSetForegroundWindow/Alt/SetForegroundWindow + SetCursorPos/mouse_event + clavier OS VkKeyScanW ; correction dans une copie temporaire"
    try:
        shutil.rmtree(tmp, ignore_errors=True)
    except Exception:
        pass
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
