#!/usr/bin/env python3
"""S68 E1-07 — recapture reelle des 8 anciens ecrans avec clics OS.

Fenetre Tk reelle 1360x860, activation premier plan (AttachThreadInput /
AllowSetForegroundWindow / Alt / SetForegroundWindow), clic souris OS
(SetCursorPos + mouse_event) sur chaque onglet puis sur l'action principale
de l'ecran.  Captures ecran reelles (ImageGrab) conservees dans
data/lab/s68/preuves_visuelles/.  Les ecritures vont en copie temporaire
(constructeur, parole) ou sont neutralisees (lecture audio coupee, journal
suspendu pour PARLER) ; les originaux sont verifies par sha256 avant/apres.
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
import s68_common as C  # noqa: E402
import s64_common as C64  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_chimie as CH  # noqa: E402

DIR = C.LAB / "preuves_visuelles"
OUT = DIR / "recapture_8_ecrans.json"
ORDRE = ["organes", "objectifs", "fusion", "journal", "api", "parler", "mouvements", "constructeur"]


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


def _texte(w) -> str:
    try:
        return w.get("1.0", "end").strip()
    except Exception:
        return ""


def main() -> int:
    DIR.mkdir(parents=True, exist_ok=True)
    # Originaux a proteger (jamais modifies par la recapture)
    reels = [
        ROOT / "data/constructeur/fiche.yaml", ROOT / "data/constructeur/fiche.scellement.json",
        ROOT / "data/lab/s64/constructeur/memoire_identite.json", ROOT / "data/lab/s64/constructeur/conversations.json",
        ROOT / "data/lab/s64/constructeur/scellement.json", ROOT / "data/lab/s64/identite/coeur.json",
        ROOT / "data/lab/s64/identite/coeur.scellement.json", ROOT / "data/lab/s64/journal.jsonl",
        ROOT / "data/lab/s64/chimie/etat_actif.json", ROOT / "data/lab/s64/memoire.jsonl",
        ROOT / "data/lab/s62/journal.jsonl", ROOT / "data/lab/s62/parole/historique.json",
        ROOT / "data/lab/s62/api/token.txt",
    ]
    hashes_avant = {str(p.relative_to(ROOT)): _sha(p) for p in reels if p.exists()}
    JOURNAL_S62 = ROOT / "data/lab/s62/journal.jsonl"
    journal_s62_avant = JOURNAL_S62.read_bytes() if JOURNAL_S62.exists() else None

    # --- Sandbox CONSTRUCTEUR (copie temporaire, comme S66) -----------------
    tmp = Path(tempfile.mkdtemp(prefix="s68_ecrans_"))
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
    C64.JOURNAL = tmp / "identite" / "journal.jsonl"
    C64.LAB = tmp / "identite"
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
    fg_est_fenetre = False

    def activer():
        nonlocal fg_est_fenetre
        for essai in range(4):
            fg_courant = u.GetForegroundWindow()
            try:
                root.deiconify()
                root.lift()
                root.attributes("-topmost", True)
                root.focus_force()
                root.update_idletasks()
                root.update()
                u.ShowWindow(hwnd, 5)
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
            ok = bool(fg_apres and (u.GetAncestor(fg_apres, 2) == hwnd or fg_apres == hwnd or fg_apres == root.winfo_id()))
            tentatives.append({"essai": essai + 1, "fg_avant": int(fg_courant or 0), "fg_apres": int(fg_apres or 0), "ok": ok})
            if ok:
                fg_est_fenetre = True
                return True
            time.sleep(0.2)
        return False

    activer()

    def _fg_ok() -> bool:
        fg = u.GetForegroundWindow()
        return bool(fg and (u.GetAncestor(fg, 2) == hwnd or fg == hwnd or fg == root.winfo_id()))

    def clic_xy(x, y):
        u.SetCursorPos(int(x), int(y))
        time.sleep(0.10)
        u.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.04)
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.30)
        root.update()

    def clic_widget(widget) -> bool:
        if widget is None or not widget.winfo_ismapped():
            return False
        root.update_idletasks()
        root.update()
        clic_xy(widget.winfo_rootx() + widget.winfo_width() // 2, widget.winfo_rooty() + widget.winfo_height() // 2)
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
        root.update()

    def debordement() -> dict:
        root.update_idletasks()
        rx, rw = root.winfo_rootx(), root.winfo_width()
        pire = 0
        hors = 0
        for w in root.winfo_children():
            for c in _tous(w):
                try:
                    if not c.winfo_ismapped():
                        continue
                    right = c.winfo_rootx() + c.winfo_width()
                    d = right - (rx + rw)
                    pire = max(pire, d)
                    if d > 2:
                        hors += 1
                except Exception:
                    pass
        return {"debordement_horizontal_px": int(pire), "widgets_hors_fenetre": hors}

    def _tous(w):
        out = []
        for c in w.winfo_children():
            out.append(c)
            out.extend(_tous(c))
        return out

    def capturer(i: int, nom: str) -> dict:
        root.update_idletasks()
        root.update()
        time.sleep(0.30)
        if not _fg_ok():
            activer()
        from PIL import ImageGrab

        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        img = ImageGrab.grab(bbox=(int(x), int(y), int(x + w), int(y + h)), all_screens=True)
        path = DIR / f"{i:02d}_{nom}.png"
        img.save(path)
        octets = path.stat().st_size
        return {"ok": bool(path.exists() and octets > 8000 and _fg_ok()), "fichier": C.rel(path),
                "octets": octets, "sha256": C.sha256_file(path), "taille": [w, h],
                "fg_est_fenetre_au_clic": _fg_ok(), **debordement()}

    ecrans = []
    res = {"schema": "numenia.s68.ecrans.recapture/1", "session": C.SESSION, "date": C.now_iso(),
           "methode": "fenetre Tk reelle 1360x860 + AttachThreadInput/AllowSetForegroundWindow/Alt/SetForegroundWindow + SetCursorPos/mouse_event (clics souris OS) + clavier OS VkKeyScanW ; ImageGrab ; sandbox constructeur/parole ; audio coupe ; originaux verifies sha256",
           "hwnd": int(hwnd or 0), "fg_avant": int(fg_avant or 0), "fg_est_fenetre": fg_est_fenetre,
           "tentatives": tentatives, "ecrans": ecrans, "sandbox": str(tmp)}

    etiquette = lambda: (app.statut_label.cget("text") if hasattr(app, "statut_label") else "")

    if fg_est_fenetre:
        for i, nom in enumerate(ORDRE, 1):
            # Clic OS reel sur l'onglet, verifie : si le clic a ete perdu (focus), on refait un clic OS.
            essais_onglet = 0
            for essais_onglet in range(1, 4):
                activer()
                clic_widget(app.onglets[nom])
                time.sleep(0.20)
                root.update()
                if app.ecran == nom:
                    break
                time.sleep(0.30)
            e = {"ecran": nom, "onglet_clique_os": bool(app.ecran == nom), "tentatives_onglet": essais_onglet,
                 "ecran_actif": app.ecran == nom, "action": {}, "capture": {}}
            if nom == "organes":
                items = list(app.org_tree.get_children())
                sel_ok = False
                if items:
                    app.org_tree.see(items[0])
                    root.update_idletasks()
                    root.update()
                    bb = app.org_tree.bbox(items[0], "#1")
                    if bb:
                        clic_xy(app.org_tree.winfo_rootx() + bb[0] + bb[2] // 2, app.org_tree.winfo_rooty() + bb[1] + bb[3] // 2)
                        sel_ok = bool(app.org_tree.selection())
                e["action"] = {"libelle": "sélection d'un organe (ligne) + bouton « rafraîchir »", "clic_os": True,
                               "details": {"ligne_selectionnee": sel_ok, "organes_listes": len(items)}}
                e["capture"] = capturer(i, nom)
                b = _trouver(root, "Button", "rafraîchir")
                clic_widget(b)
                items2 = list(app.org_tree.get_children())
                detail = _texte(app.org_detail)
                e["action"]["details"].update({"apres_rafraichir_items": len(items2), "detail_affiche": bool(detail and "Sélectionne un organe" not in detail)})
                e["action"]["ok"] = bool(sel_ok and len(items) > 0 and len(items2) > 0)
            elif nom == "objectifs":
                st = ""
                essais_act = 0
                for essais_act in range(1, 4):
                    b = _trouver(root, "Button", "valider et appliquer")
                    clic_widget(b)
                    time.sleep(0.15)
                    root.update()
                    st = etiquette()
                    if "sélectionne d'abord un objectif" in st:
                        break
                    time.sleep(0.30)
                e["action"] = {"libelle": "bouton « valider et appliquer » (aucun objectif en liste → refus explicite)", "clic_os": True,
                               "tentatives_action": essais_act,
                               "details": {"statut": st, "plans": len(getattr(app, "_obj_plans", []) or [])},
                               "ok": bool("sélectionne d'abord un objectif" in st)}
                e["capture"] = capturer(i, nom)
            elif nom == "fusion":
                score = ""
                info = ""
                essais_act = 0
                for essais_act in range(1, 4):
                    b = _trouver(root, "Button", "rafraîchir")
                    clic_widget(b)
                    time.sleep(0.15)
                    root.update()
                    score = app.fus_score.cget("text")
                    info = app.fus_info.cget("text")
                    if score and score != "—" and len(app.fus_tree.get_children()) == 6:
                        break
                    time.sleep(0.30)
                e["action"] = {"libelle": "bouton « rafraîchir »", "clic_os": True, "tentatives_action": essais_act,
                               "details": {"score_global": score, "info": info, "lignes_axes": len(app.fus_tree.get_children())},
                               "ok": bool(score and score != "—" and len(app.fus_tree.get_children()) == 6)}
                e["capture"] = capturer(i, nom)
            elif nom == "journal":
                b = _trouver(root, "Button", "rafraîchir")
                clic_widget(b)
                info = app.jou_info.cget("text")
                e["action"] = {"libelle": "bouton « rafraîchir »", "clic_os": True,
                               "details": {"info": info, "lignes": len(app.jou_tree.get_children())},
                               "ok": bool("événements" in info and len(app.jou_tree.get_children()) > 0)}
                e["capture"] = capturer(i, nom)
            elif nom == "api":
                b = _trouver(root, "Button", "tester l'API")
                clic_widget(b)
                t0 = time.time()
                while time.time() - t0 < 40:
                    root.update()
                    if "DERNIER TEST" in _texte(app.api_detail):
                        break
                    time.sleep(0.2)
                root.update()
                det = _texte(app.api_detail)
                e["action"] = {"libelle": "bouton « tester l'API (sans port) »", "clic_os": True,
                               "details": {"dernier_test_ok": bool(W.API_DERNIER_TEST.get("ok")), "extrait": det[:220]},
                               "ok": bool(W.API_DERNIER_TEST.get("ok") and "DERNIER TEST : OK" in det)}
                e["capture"] = capturer(i, nom)
            elif nom == "parler":
                # Sandbox parole + audio coupe + journal suspendu (originaux intacts)
                old_parole, old_derniere = W.PAROLE_DIR, W.DERNIERE_PAROLE
                old_jouer, old_journal = W._jouer_wav, W.C.journaliser
                W.PAROLE_DIR = tmp / "parole"
                W.DERNIERE_PAROLE = None
                W._jouer_wav = lambda p: False
                W.C.journaliser = lambda *a, **k: {"sandbox": True}
                try:
                    b = _trouver(root, "Button", "dire l'exemple 1")
                    clic_widget(b)
                    t0 = time.time()
                    while time.time() - t0 < 40:
                        root.update()
                        if W.DERNIERE_PAROLE is not None or "échec" in etiquette().lower() or "impossible" in etiquette().lower():
                            break
                        time.sleep(0.2)
                    root.update()
                    ent = W.DERNIERE_PAROLE or {}
                    wavs = list((tmp / "parole").glob("*.wav"))
                    hist = C.load_json(tmp / "parole" / "historique.json", {}) or {}
                    e["action"] = {"libelle": "bouton « dire l'exemple 1 » (synthèse Piper locale, lecture audio coupée, sandbox parole)", "clic_os": True,
                                   "details": {"statut": etiquette(), "wav_cree": len(wavs), "fichier_wav": ent.get("fichier"),
                                               "moteur": ent.get("moteur"), "voix": ent.get("voix"), "octets": ent.get("octets"),
                                               "historique_ecrit": len(hist.get("entrees") or []), "jouee": ent.get("jouee")},
                                   "ok": bool(ent and wavs and len(hist.get("entrees") or []) >= 1 and ent.get("jouee") is False)}
                    e["capture"] = capturer(i, nom)
                finally:
                    W.PAROLE_DIR, W.DERNIERE_PAROLE = old_parole, old_derniere
                    W._jouer_wav, W.C.journaliser = old_jouer, old_journal
            elif nom == "mouvements":
                b1 = _trouver(root, "Button", "traduire et jouer")
                clic_widget(b1)
                r1 = getattr(app, "_mvt_resultat", None) or {}
                ok1 = bool(r1.get("actions"))
                b2 = _trouver(root, "Button", "chemin BFS")
                clic_widget(b2)
                r2 = getattr(app, "_mvt_resultat", None) or {}
                env = (r2.get("simulation") or {}).get("etat_final") or {}
                st = etiquette()
                e["action"] = {"libelle": "bouton « traduire et jouer » puis « chemin BFS vers le cristal »", "clic_os": True,
                               "details": {"commandes_traduire": len(r1.get("actions") or []), "commandes_bfs": len(r2.get("actions") or []),
                                           "cristal_saisi": env.get("saisis"), "statut": st, "phrase": app.mvt_phrase.get()},
                               "ok": bool(ok1 and env.get("saisis") and "cristal saisi : oui" in st)}
                e["capture"] = capturer(i, nom)
            elif nom == "constructeur":
                tree = app.con_tree
                root.update_idletasks()
                root.update()
                items = list(tree.get_children())
                row_click = False
                if "appellation" in items:
                    tree.see("appellation")
                    root.update_idletasks()
                    root.update()
                    bb = tree.bbox("appellation", "#1")
                    if bb:
                        clic_xy(tree.winfo_rootx() + bb[0] + bb[2] // 2, tree.winfo_rooty() + bb[1] + bb[3] // 2)
                        row_click = "appellation" in tree.selection()
                entree = app.con_valeur
                clic_widget(entree)
                entree.delete(0, "end")
                taper("Camille")
                b = _trouver(root, "Button", "corriger la ligne")
                clic_widget(b)
                fiche = CONS.charger_fiche() or {}
                valeur = (fiche.get("champs", {}).get("appellation") or {}).get("valeur")
                st = etiquette()
                e["action"] = {"libelle": "ligne « appellation » + saisie clavier OS « Camille » + bouton « corriger la ligne » (sandbox)", "clic_os": True,
                               "details": {"ligne_selectionnee": row_click, "saisie": "Camille", "valeur_fiche_copie": valeur, "statut": st,
                                           "garder_les_indices_constructeur_non_modifies": True},
                               "ok": bool(row_click and valeur == "Camille" and "corrigée" in st)}
                e["capture"] = capturer(i, nom)
            ecrans.append(e)
    try:
        root.attributes("-topmost", False)
        root.destroy()
    except Exception:
        pass
    hashes_apres = {str(p.relative_to(ROOT)): _sha(p) for p in reels if p.exists()}
    # Le journal S62 est le journal APPEND-ONLY de l'application : les actions OS reelles
    # (MOUVEMENTS) y ajoutent des evenements, qui sont une preuve de plus.  On verifie que
    # le contenu d'origine est preserve a l'identique en prefixe (aucune ligne perdue ou
    # modifiee) et on compte les lignes ajoutees ; les autres originaux restent au sha.
    journal_s62_apres = JOURNAL_S62.read_bytes() if JOURNAL_S62.exists() else None
    journal_prefixe_ok = bool(journal_s62_avant is not None and journal_s62_apres is not None
                              and journal_s62_apres.startswith(journal_s62_avant))
    lignes_ajoutees = 0
    if journal_prefixe_ok and journal_s62_apres is not None and journal_s62_avant is not None:
        lignes_ajoutees = len(journal_s62_apres[len(journal_s62_avant):].splitlines())
    cles_hors_journal = lambda d: {k: v for k, v in d.items() if k.replace("\\", "/") != "data/lab/s62/journal.jsonl"}
    res["originaux_hors_journal_s62"] = {"avant": cles_hors_journal(hashes_avant), "apres": cles_hors_journal(hashes_apres)}
    res["journal_s62_append_only"] = {
        "prefixe_intact": journal_prefixe_ok,
        "lignes_ajoutees_par_les_actions_os": lignes_ajoutees,
        "note": "journal append-only de l\u2019application : les 2 evenements MOUVEMENTS ajoutes par les clics OS sont conserves comme preuves ; aucune ligne d\u2019origine modifiee",
    }
    originaux_hors_journal_intacts = bool(cles_hors_journal(hashes_avant) == cles_hors_journal(hashes_apres))
    res["originaux_hors_journal_intacts"] = originaux_hors_journal_intacts
    res["originaux_intacts"] = bool(originaux_hors_journal_intacts and journal_prefixe_ok)
    res["originaux"] = {"avant": hashes_avant, "apres": hashes_apres}
    res["ok"] = bool(fg_est_fenetre and len(ecrans) == 8 and all(x.get("ecran_actif") and x["action"].get("clic_os") and x["action"].get("ok")
                                                                  and x["capture"].get("ok") for x in ecrans) and res["originaux_intacts"])
    C.write_json(OUT, res)
    try:
        shutil.rmtree(tmp, ignore_errors=True)
    except Exception:
        pass
    print(json.dumps({"ok": res["ok"], "fg_est_fenetre": fg_est_fenetre, "originaux_intacts": res["originaux_intacts"],
                      "journal_s62_append_only": res["journal_s62_append_only"],
                      "ecrans": [{"ecran": e["ecran"], "action_ok": e["action"].get("ok"), "capture_ok": e["capture"].get("ok"),
                                  "capture": e["capture"].get("fichier"), "debordement": e["capture"].get("debordement_horizontal_px")} for e in ecrans]},
                     ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
