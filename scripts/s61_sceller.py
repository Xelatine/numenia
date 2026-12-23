#!/usr/bin/env python3
"""S61 — scellement de la banque de fusion v3 et du schema numenia.act.

Genere les assets synthetiques (2D, 3D multi-vues, fusion), la banque
`data/lab/s61/banque_v3/banque.json`, le schema `numenia.act` et leurs
scellements AVANT toute mesure. Un sceau different refuse d'ecraser.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s61_sceller.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402

BANQUE_DIR = C.LAB / "banque_v3"
ASSETS = BANQUE_DIR / "assets"
SCEL_BANQUE = BANQUE_DIR / "scellement.json"
SCHEMA_ACT = C.LAB / "numenia.act.schema.json"
SCEL_ACT = C.LAB / "numenia.act.scellement.json"

POIDS_AXES = {
    "texte": 0.15,
    "2d": 0.20,
    "3d": 0.15,
    "environnement": 0.15,
    "reflexion": 0.10,
    "fusion": 0.25,
}

SCHEMA_ACT_PAYLOAD = {
    "schema": "numenia.act/1",
    "session": "S61",
    "objet": "commandes discretes texte <-> action, schema ferme et scelle avant usage",
    "enveloppe": {
        "schema": "numenia.act",
        "cmd": "bouger | saisir | arreter",
        "params": "objet conforme a la commande",
    },
    "commandes": {
        "bouger": {
            "params": {
                "dx": {"type": "int", "enum": [-1, 0, 1]},
                "dy": {"type": "int", "enum": [-1, 0, 1]},
            },
            "regle": "|dx| + |dy| == 1 ; x vers la droite, y vers le bas",
        },
        "saisir": {
            "params": {
                "cible": {"type": "str", "minLength": 1, "maxLength": 64},
            }
        },
        "arreter": {"params": {}},
    },
    "interdits": ["champ supplementaire", "commande inconnue", "dx/dy hors enum", "deplacement diagonal"],
    "exemple": {"schema": "numenia.act", "cmd": "bouger", "params": {"dx": 1, "dy": 0}},
}


def _draw_2d(folder: Path) -> dict:
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np

    folder.mkdir(parents=True, exist_ok=True)
    W, H = 320, 240

    def fond(c1, c2):
        arr = np.zeros((H, W, 3), dtype=np.float32)
        for y in range(H):
            t = y / (H - 1)
            arr[y, :, :] = np.array(c1) * (1 - t) + np.array(c2) * t
        return Image.fromarray(arr.astype("uint8"))

    meta = {}
    # P01 : carre rouge proche a gauche, carre bleu loin a droite
    im = fond((150, 190, 230), (110, 140, 120))
    d = ImageDraw.Draw(im)
    d.rectangle([42, 140, 112, 210], fill=(205, 45, 45))
    d.rectangle([220, 55, 270, 105], fill=(50, 85, 205))
    im.save(folder / "P01.png")
    meta["P01"] = {"gt_proche": "gauche", "zones": {"gauche": [42, 140, 112, 210], "droite": [220, 55, 270, 105]}}

    # P02 : cercle vert loin a gauche, carre jaune proche a droite
    im = fond((200, 210, 225), (140, 150, 120))
    d = ImageDraw.Draw(im)
    d.ellipse([40, 40, 100, 100], fill=(50, 160, 80))
    d.rectangle([196, 136, 266, 206], fill=(215, 190, 45))
    im.save(folder / "P02.png")
    meta["P02"] = {"gt_proche": "droite", "zones": {"gauche": [40, 40, 100, 100], "droite": [196, 136, 266, 206]}}

    # S01 : cercle bleu centre, masque GT 16x16
    im = Image.new("RGB", (W, H), (205, 205, 200))
    d = ImageDraw.Draw(im)
    cx, cy, r = 160, 120, 52
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(45, 90, 200))
    im.save(folder / "S01.png")
    masque = []
    for j in range(16):
        row = []
        for i in range(16):
            px = (i + 0.5) * W / 16.0
            py = (j + 0.5) * H / 16.0
            row.append(1 if (px - cx) ** 2 + (py - cy) ** 2 <= r * r else 0)
        masque.append(row)
    meta["S01"] = {"point": [cx, cy], "masque_gt": masque}

    # S02 : carre rouge a gauche + cercle vert a droite, point sur le carre
    im = Image.new("RGB", (W, H), (210, 205, 195))
    d = ImageDraw.Draw(im)
    d.rectangle([45, 75, 135, 165], fill=(200, 50, 50))
    d.ellipse([200, 80, 280, 160], fill=(50, 155, 85))
    im.save(folder / "S02.png")
    masque = []
    for j in range(16):
        row = []
        for i in range(16):
            px = (i + 0.5) * W / 16.0
            py = (j + 0.5) * H / 16.0
            row.append(1 if 45 <= px <= 135 and 75 <= py <= 165 else 0)
        masque.append(row)
    meta["S02"] = {"point": [90, 120], "masque_gt": masque}

    # Reconnaissance DINOv2 : references + requetes decalees/bruitees
    def forme(nom, kind, couleur):
        im = Image.new("RGB", (W, H), (235, 235, 230))
        d = ImageDraw.Draw(im)
        if kind == "cercle":
            d.ellipse([120, 80, 200, 160], fill=couleur)
        elif kind == "carre":
            d.rectangle([120, 80, 200, 160], fill=couleur)
        else:
            d.polygon([(160, 75), (205, 160), (115, 160)], fill=couleur)
        im.save(folder / f"{nom}.png")

    forme("R01", "cercle", (200, 55, 55))
    forme("R02", "carre", (55, 165, 80))
    forme("R03", "triangle", (55, 85, 205))
    rng = np.random.default_rng(6101)

    def requete(nom, kind, couleur, dx, dy, scale=1.0):
        im = Image.new("RGB", (W, H), (235, 235, 230))
        d = ImageDraw.Draw(im)
        cx, cy = 160 + dx, 120 + dy
        r = int(40 * scale)
        if kind == "cercle":
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=couleur)
        elif kind == "carre":
            d.rectangle([cx - r, cy - r, cx + r, cy + r], fill=couleur)
        else:
            d.polygon([(cx, cy - int(r * 1.1)), (cx + int(r * 1.1), cy + r), (cx - int(r * 1.1), cy + r)], fill=couleur)
        arr = np.asarray(im, dtype=np.float32) + rng.normal(0.0, 3.0, (H, W, 3))
        Image.fromarray(np.clip(arr, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.4)).save(folder / f"{nom}.png")

    requete("Q01", "cercle", (200, 55, 55), 18, -8, 1.05)
    requete("Q02", "carre", (55, 165, 80), -14, 10, 0.9)
    requete("Q03", "triangle", (55, 85, 205), 12, 6, 1.0)
    meta["reconnaissance"] = {
        "references": {"R01": "cercle", "R02": "carre", "R03": "triangle"},
        "requetes": {"Q01": "R01", "Q02": "R02", "Q03": "R03"},
    }

    # Description structuree
    im = fond((225, 230, 235), (190, 195, 185))
    d = ImageDraw.Draw(im)
    d.rectangle([30, 70, 130, 170], fill=(205, 45, 45))
    d.ellipse([195, 75, 285, 165], fill=(45, 85, 205))
    im.save(folder / "D01.png")
    meta["D01"] = {"mots_attendus": ["rouge", "carre", "gauche", "bleu", "cercle", "droite"]}

    im = fond((225, 230, 235), (190, 195, 185))
    d = ImageDraw.Draw(im)
    d.polygon([(160, 25), (215, 105), (105, 105)], fill=(50, 160, 80))
    d.rectangle([215, 155, 290, 225], fill=(215, 185, 45))
    im.save(folder / "D02.png")
    meta["D02"] = {"mots_attendus": ["vert", "triangle", "haut", "jaune", "carre", "bas"]}
    return meta


def _draw_3d(folder: Path) -> dict:
    from PIL import Image, ImageDraw
    import math
    import numpy as np

    folder.mkdir(parents=True, exist_ok=True)
    W, H = 320, 240
    F = 190.0
    HORIZON = 82.0
    CAM_H = 1.0
    scenes = [
        {
            "id": "V01",
            "cam1": [0.0, 0.0], "yaw1": 0.0,
            "cam2": [0.9, 0.3], "yaw2": -0.18,
            "pillars": [
                {"nom": "A", "x": -1.2, "z": 2.0, "couleur": [200, 55, 55]},
                {"nom": "B", "x": 0.3, "z": 3.2, "couleur": [55, 160, 75]},
                {"nom": "C", "x": 1.3, "z": 4.6, "couleur": [55, 85, 200]},
            ],
        },
        {
            "id": "V02",
            "cam1": [0.0, 0.0], "yaw1": 0.0,
            "cam2": [-0.8, 0.4], "yaw2": 0.16,
            "pillars": [
                {"nom": "A", "x": 1.4, "z": 2.2, "couleur": [200, 55, 55]},
                {"nom": "B", "x": -0.2, "z": 3.4, "couleur": [55, 160, 75]},
                {"nom": "C", "x": -1.3, "z": 4.8, "couleur": [55, 85, 200]},
            ],
        },
    ]
    meta = {}
    rng = np.random.default_rng(6102)
    for scene in scenes:
        meta[scene["id"]] = {"vues": {}}
        for idx, (cam_key, yaw_key) in enumerate((("cam1", "yaw1"), ("cam2", "yaw2")), start=1):
            cx, cz = scene[cam_key]
            yaw = scene[yaw_key]
            fx, fz = math.sin(yaw), math.cos(yaw)
            rx, rz = math.cos(yaw), -math.sin(yaw)
            arr = np.zeros((H, W, 3), dtype=np.float32)
            for y in range(H):
                if y < HORIZON:
                    t = y / max(HORIZON, 1)
                    arr[y, :, :] = np.array([165, 195, 225]) * (1 - t) + np.array([205, 220, 235]) * t
                else:
                    t = (y - HORIZON) / max(H - HORIZON, 1)
                    arr[y, :, :] = np.array([135, 160, 125]) * (1 - t) + np.array([95, 120, 85]) * t
            im = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))
            d = ImageDraw.Draw(im)
            vues = []
            for p in scene["pillars"]:
                ox, oz = p["x"] - cx, p["z"] - cz
                zc = ox * fx + oz * fz
                xc = ox * rx + oz * rz
                if zc <= 0.3:
                    continue
                sx = W / 2.0 + F * xc / zc
                base_y = HORIZON + F * CAM_H / zc
                h = F * 0.9 / zc
                w = max(8.0, F * 0.34 / zc)
                x0, x1 = int(round(sx - w / 2)), int(round(sx + w / 2))
                y0, y1 = int(round(base_y - h)), int(round(base_y))
                d.rectangle([max(0, x0), max(0, y0), min(W - 1, x1), min(H - 1, y1)], fill=tuple(p["couleur"]))
                vues.append({"nom": p["nom"], "zc": round(zc, 4), "sx": round(sx, 2), "bbox": [x0, y0, x1, y1]})
            noisy = np.asarray(im, dtype=np.float32) + rng.normal(0.0, 2.0, (H, W, 3))
            nom = f"{scene['id']}_v{idx}.png"
            Image.fromarray(np.clip(noisy, 0, 255).astype("uint8")).save(folder / nom)
            ordre = [v["nom"] for v in sorted(vues, key=lambda v: v["zc"])]
            meta[scene["id"]]["vues"][f"v{idx}"] = {"fichier": nom, "ordre_gt": ordre, "pillars": vues}
    return meta


def _fusion_assets(folder: Path) -> dict:
    from PIL import Image, ImageDraw
    import numpy as np

    folder.mkdir(parents=True, exist_ok=True)
    meta = {}
    im = Image.new("RGB", (320, 240), (25, 28, 32))
    d = ImageDraw.Draw(im)
    for cx in (80, 160, 240):
        d.ellipse([cx - 28, 120 - 28, cx + 28, 120 + 28], fill=(220, 185, 45))
    im.save(folder / "F01.png")
    meta["F01"] = {"n_objets": 3, "reponse_attendue": 12, "variantes_audio": ["12", "douze"]}

    im = Image.new("RGB", (320, 240), (25, 28, 32))
    d = ImageDraw.Draw(im)
    positions = [(70, 70), (160, 60), (250, 75), (110, 165), (210, 170)]
    for cx, cy in positions:
        d.rectangle([cx - 24, cy - 24, cx + 24, cy + 24], fill=(60, 130, 215))
    im.save(folder / "F02.png")
    meta["F02"] = {"n_objets": 5, "reponse_attendue": 20, "variantes_audio": ["20", "vingt"]}
    return meta


def construire_banque() -> dict:
    act_meta = _draw_2d(ASSETS / "2d")
    tri_meta = _draw_3d(ASSETS / "3d")
    fus_meta = _fusion_assets(ASSETS / "fusion")
    banque = {
        "schema": "numenia.s61.banque_v3/1",
        "session": "S61",
        "version": "v3",
        "objet": "banque scellee du benchmark de fusion : six axes, mesures reelles, jamais retouchee",
        "poids_axes": POIDS_AXES,
        "texte": {
            "consigne": "reponse libre courte, notation binaire par critere regex apres normalisation (minuscules, accents retires)",
            "prompt_template": "Tu es un assistant francophone. Réponds à la question suivante par une phrase courte et précise, sans explication longue.\nQuestion : {question}\nRéponse :",
            "max_tokens": 128,
            "mode": "chat",
            "questions": [
                {"id": "Q01", "question": "Quel est le pluriel du nom « cheval » ?", "regex": r"\bchevaux\b", "reponses_attendues": ["chevaux"]},
                {"id": "Q02", "question": "Combien font 23 plus 19 ?", "regex": r"(?<!\d)42(?!\d)|\bquarante[- ]deux\b", "reponses_attendues": ["42"]},
                {"id": "Q03", "question": "Quelle est la capitale de l'Italie ?", "regex": r"\brome\b", "reponses_attendues": ["Rome"]},
                {"id": "Q04", "question": "Quel est l'infinitif du verbe « nous finissons » ?", "regex": r"\bfinir\b", "reponses_attendues": ["finir"]},
            ],
        },
        "2d": {
            "profondeur": {"P01": act_meta["P01"], "P02": act_meta["P02"]},
            "segmentation": {"S01": act_meta["S01"], "S02": act_meta["S02"]},
            "reconnaissance": act_meta["reconnaissance"],
            "description": {"D01": act_meta["D01"], "D02": act_meta["D02"]},
        },
        "3d": {"scenes": tri_meta},
        "environnement": {
            "taille": 5,
            "budget_actions": 24,
            "episodes": [
                {"id": "E01", "depart": [0, 4], "objectif": [4, 0], "obstacles": [[0, 2], [1, 2], [2, 2], [3, 1]], "objet_a_saisir": None},
                {"id": "E02", "depart": [0, 0], "objectif": [4, 4], "obstacles": [[2, 0], [2, 1], [2, 2], [2, 3]], "objet_a_saisir": "cristal"},
                {"id": "E03", "depart": [2, 2], "objectif": [0, 0], "obstacles": [[1, 2], [2, 1], [3, 3], [0, 4]], "objet_a_saisir": None},
            ],
        },
        "reflexion": {"budget_decision_ms": 500.0, "regle": "qualite = reussite environnement ; facteur = min(1, budget / latence mediane) ; score = qualite x facteur"},
        "fusion": {
            "prompt_template": "Tu es un assistant francophone. Réponds par un nombre, sans explication.\nQuestion : L'image montre {n} objets. Combien font {n} fois 4 ?\nRéponse :",
            "max_tokens": 32,
            "items": {
                "F01": {"image": "assets/fusion/F01.png", **fus_meta["F01"]},
                "F02": {"image": "assets/fusion/F02.png", **fus_meta["F02"]},
            },
        },
    }
    return banque


def _empreinte_dossier(folder: Path) -> dict:
    out = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name != "scellement.json":
            out[p.relative_to(folder).as_posix()] = C.sha256_file(p)
    return out


def sceller() -> dict:
    C.LAB.mkdir(parents=True, exist_ok=True)
    import hashlib

    schema_raw = json.dumps(SCHEMA_ACT_PAYLOAD, ensure_ascii=False, indent=1) + "\n"
    if SCHEMA_ACT.exists() and C.load_json(SCHEMA_ACT, {}) != SCHEMA_ACT_PAYLOAD:
        raise SystemExit("schema numenia.act deja scelle avec un autre contenu : refus d'ecraser")
    if not SCHEMA_ACT.exists():
        SCHEMA_ACT.write_bytes(schema_raw.encode("utf-8"))
    schema_sha = C.sha256_file(SCHEMA_ACT)
    if not SCEL_ACT.exists():
        C.write_json(
            SCEL_ACT,
            {
                "schema": "numenia.s61.scellement.act/1",
                "session": "S61",
                "nom": "numenia.act",
                "scelle_le": C.now_iso(),
                "fichier": C.rel(SCHEMA_ACT),
                "sha256": schema_sha,
                "octets": len(schema_raw.encode("utf-8")),
            },
        )
    elif C.load_json(SCEL_ACT, {}).get("sha256") != schema_sha:
        raise SystemExit("scellement numenia.act incoherent : refus")

    if SCEL_BANQUE.exists() and (BANQUE_DIR / "banque.json").exists():
        scel = C.load_json(SCEL_BANQUE, {})
        ok = C.sha256_file(BANQUE_DIR / "banque.json") == scel.get("sha256_fichier_banque")
        for name, digest in (scel.get("assets") or {}).items():
            p = BANQUE_DIR / name
            if not p.exists() or C.sha256_file(p) != digest:
                ok = False
        if not ok:
            raise SystemExit("banque v3 deja scellee avec un autre contenu : refus d'ecraser")
        print("banque v3 deja scellee :", scel.get("sha256_banque"))
        return scel

    ASSETS.mkdir(parents=True, exist_ok=True)
    banque = construire_banque()
    raw = (json.dumps(banque, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    (BANQUE_DIR / "banque.json").write_bytes(raw)
    scel = {
        "schema": "numenia.s61.scellement.banque/1",
        "session": "S61",
        "version": "v3",
        "objet": "banque de fusion scellee avant toute mesure ; toute modification ulterieure est refusee",
        "scelle_le": C.now_iso(),
        "fichier": C.rel(BANQUE_DIR / "banque.json"),
        "sha256_banque": C.sha256_objet(banque),
        "sha256_fichier_banque": C.sha256_file(BANQUE_DIR / "banque.json"),
        "octets": len(raw),
        "assets": _empreinte_dossier(BANQUE_DIR),
        "poids_axes": POIDS_AXES,
        "n_questions_texte": len(banque["texte"]["questions"]),
        "n_images_2d": len(list((ASSETS / "2d").glob("*.png"))),
        "n_vues_3d": len(list((ASSETS / "3d").glob("*.png"))),
        "n_episodes": len(banque["environnement"]["episodes"]),
        "n_items_fusion": len(banque["fusion"]["items"]),
        "schema_act": {"fichier": C.rel(SCHEMA_ACT), "sha256": schema_sha, "scellement": C.rel(SCEL_ACT)},
    }
    C.write_json(SCEL_BANQUE, scel)
    print("banque v3 scellee :", scel["sha256_banque"], "|", len(scel["assets"]), "assets")
    print("numenia.act scelle :", schema_sha)
    return scel


if __name__ == "__main__":
    sceller()
