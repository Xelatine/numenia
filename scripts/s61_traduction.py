#!/usr/bin/env python3
"""S61 — traduction multi-styles : interface uniforme + traducteurs.

- Interface uniforme : (entree typee -> sortie typee) pour tout organe, quelle
  que soit la modalite.
- Traducteurs : texte <-> voix (Piper local + STT parakeet du catalogue),
  texte <-> action (schema JSON scelle `numenia.act`), texte <-> vision
  (descriptions structurees <-> images), vecteurs <-> tout (espace commun
  qwen3-embedding, banque de prototypes).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s61_traduction.py --test
    .venv/Scripts/python.exe scripts/s61_traduction.py --texte "avance vers la droite puis saisis le cristal"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402

SCHEMA_ACT = C.LAB / "numenia.act.schema.json"
SCEL_ACT = C.LAB / "numenia.act.scellement.json"
BANQUE_DIR = C.LAB / "banque_v3"
DIR_TESTS = C.LAB / "traduction"
WORK_IMG = DIR_TESTS / "images"
WORK_WAV = DIR_TESTS / "audio"


# ---------------------------------------------------------------------------
# Schema numenia.act scelle
# ---------------------------------------------------------------------------

def charger_schema_act() -> dict:
    if not SCHEMA_ACT.exists() or not SCEL_ACT.exists():
        raise RuntimeError("schema numenia.act non scelle : lancer scripts/s61_sceller.py")
    scel = C.load_json(SCEL_ACT, {}) or {}
    digest = C.sha256_file(SCHEMA_ACT)
    if digest != scel.get("sha256"):
        raise RuntimeError("schema numenia.act modifie depuis le sceau : refus")
    return C.load_json(SCHEMA_ACT, {})


def valider_commande(cmd) -> dict:
    schema = charger_schema_act()
    if not isinstance(cmd, dict):
        raise ValueError("commande numenia.act : objet attendu")
    cles = set(cmd)
    if cles != {"schema", "cmd", "params"}:
        raise ValueError(f"champs interdits ou manquants : {sorted(cles)}")
    if cmd.get("schema") != "numenia.act":
        raise ValueError("schema doit valoir numenia.act")
    nom = cmd.get("cmd")
    if nom not in schema["commandes"]:
        raise ValueError(f"commande inconnue : {nom}")
    params = cmd.get("params")
    if not isinstance(params, dict):
        raise ValueError("params doit etre un objet")
    spec = schema["commandes"][nom]["params"]
    if set(params) != set(spec):
        raise ValueError(f"params de {nom} : attendu {sorted(spec)}, recu {sorted(params)}")
    if nom == "bouger":
        dx, dy = params.get("dx"), params.get("dy")
        if not isinstance(dx, int) or isinstance(dx, bool) or not isinstance(dy, int) or isinstance(dy, bool):
            raise ValueError("dx/dy doivent etre entiers")
        if dx not in (-1, 0, 1) or dy not in (-1, 0, 1) or abs(dx) + abs(dy) != 1:
            raise ValueError("deplacement invalide : un pas orthogonal seulement")
    elif nom == "saisir":
        cible = params.get("cible")
        if not isinstance(cible, str) or not (1 <= len(cible) <= 64):
            raise ValueError("cible invalide")
    return {"schema": "numenia.act", "cmd": nom, "params": params}


def valider_sequence(commandes) -> list[dict]:
    if not isinstance(commandes, list) or not commandes:
        raise ValueError("sequence de commandes numenia.act vide")
    return [valider_commande(c) for c in commandes]


def commande(cmd: str, **params) -> dict:
    return valider_commande({"schema": "numenia.act", "cmd": cmd, "params": params})


# ---------------------------------------------------------------------------
# Texte <-> action
# ---------------------------------------------------------------------------

NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}


def texte_vers_action(texte: str) -> list[dict]:
    """Traduit des ordres discrets francais en commandes numenia.act validees."""
    t = C.normaliser(texte)
    if not t:
        raise ValueError("texte vide")
    segments = [s.strip() for s in re.split(r"\bpuis\b|\bet\b|,|;|\.", t) if s.strip()]
    commandes: list[dict] = []
    for seg in segments:
        if re.search(r"\b(arrete|arret|stop|reste|immobile)\b", seg):
            commandes.append(commande("arreter"))
            continue
        m = re.search(r"\b(saisis|saisir|prends|prendre|attrape|attraper)\b(?:\s+(?:la|le|les|l))?\s*([a-z0-9_-]+)?", seg)
        if m:
            cible = m.group(2) or "cible"
            if cible in {"la", "le", "les", "l"}:
                cible = "cible"
            commandes.append(commande("saisir", cible=cible))
            continue
        direction = None
        if re.search(r"\b(droite)\b", seg):
            direction = (1, 0)
        elif re.search(r"\b(gauche)\b", seg):
            direction = (-1, 0)
        elif re.search(r"\b(bas|descend|descendre|recule|reculer)\b", seg):
            direction = (0, 1)
        elif re.search(r"\b(haut|monte|monter|avance|avancer)\b", seg):
            direction = (0, -1)
        if direction:
            n = 1
            md = re.search(r"\b(\d{1,2})\b", seg)
            if md:
                n = max(1, min(int(md.group(1)), 20))
            else:
                for mot, val in NOMBRES.items():
                    if re.search(rf"\b{mot}\b", seg):
                        n = val
                        break
            for _ in range(n):
                commandes.append(commande("bouger", dx=direction[0], dy=direction[1]))
            continue
        if re.search(r"\b(bouge|bouger|deplace|deplacer)\b", seg):
            commandes.append(commande("bouger", dx=1, dy=0))
    if not commandes:
        raise ValueError(f"aucune commande discrete reconnue dans : {texte}")
    return commandes


def actions_vers_texte(actions) -> str:
    if isinstance(actions, dict):
        actions = [actions]
    actions = valider_sequence(actions)
    bouts = []
    for a in actions:
        if a["cmd"] == "bouger":
            dx, dy = a["params"]["dx"], a["params"]["dy"]
            mot = "droite" if dx > 0 else "gauche" if dx < 0 else "bas" if dy > 0 else "haut"
            bouts.append(f"bouger vers {mot}")
        elif a["cmd"] == "saisir":
            bouts.append(f"saisir {a['params']['cible']}")
        else:
            bouts.append("s'arreter")
    return " puis ".join(bouts)


# ---------------------------------------------------------------------------
# Texte <-> vision (descriptions structurees)
# ---------------------------------------------------------------------------

PALETTE = {
    "rouge": (205, 45, 45),
    "bleu": (50, 90, 205),
    "vert": (50, 160, 80),
    "jaune": (215, 188, 45),
    "orange": (230, 130, 40),
    "violet": (140, 70, 180),
    "blanc": (240, 240, 240),
    "noir": (20, 20, 20),
    "gris": (150, 150, 150),
}


def _nom_couleur(rgb) -> str:
    r, g, b = [float(x) for x in rgb]
    best, dist = "gris", 1e9
    for nom, (pr, pg, pb) in PALETTE.items():
        d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if d < dist:
            best, dist = nom, d
    return best


def vision_vers_texte(image) -> dict:
    """Image -> description structuree locale (couleurs, formes, positions, comptage)."""
    from PIL import Image
    import numpy as np

    if isinstance(image, (str, Path)):
        p = Path(image)
        if not p.is_absolute():
            p = ROOT / p
        img = Image.open(p).convert("RGB")
        source = C.rel(p)
    else:
        img = image.convert("RGB")
        source = "image"
    W, H = img.size
    arr = np.asarray(img, dtype=np.float32)
    bord = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    fond = np.median(bord, axis=0)
    dist = np.sqrt(((arr - fond) ** 2).sum(axis=2))
    masque = dist > 75.0
    vu = np.zeros(masque.shape, dtype=bool)
    objets = []
    for y in range(H):
        for x in range(W):
            if not masque[y, x] or vu[y, x]:
                continue
            pile = [(x, y)]
            vu[y, x] = True
            pixels = []
            while pile:
                px, py = pile.pop()
                pixels.append((px, py))
                for nx, ny in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                    if 0 <= nx < W and 0 <= ny < H and masque[ny, nx] and not vu[ny, nx]:
                        vu[ny, nx] = True
                        pile.append((nx, ny))
            if len(pixels) < 150:
                continue
            xs = [p[0] for p in pixels]
            ys = [p[1] for p in pixels]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            bbox_a = max(1, (x1 - x0 + 1) * (y1 - y0 + 1))
            remplissage = len(pixels) / bbox_a
            if remplissage > 0.90:
                forme = "carre"
            elif remplissage > 0.62:
                forme = "cercle"
            else:
                forme = "triangle"
            couleur = _nom_couleur(arr[ys, xs].mean(axis=0))
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            pos_x = "gauche" if cx < W / 3 else ("droite" if cx > 2 * W / 3 else "centre")
            pos_y = "haut" if cy < H / 3 else ("bas" if cy > 2 * H / 3 else "milieu")
            objets.append({"couleur": couleur, "forme": forme, "position": f"{pos_y} {pos_x}", "bbox": [x0, y0, x1, y1], "aire": len(pixels)})
    objets.sort(key=lambda o: (o["bbox"][1], o["bbox"][0]))
    phrase = " ; ".join(f"{o['couleur']} {o['forme']} {o['position']}" for o in objets) or "aucun objet detecte"
    return {
        "schema": "numenia.vision.description/1",
        "source": source,
        "nb_objets": len(objets),
        "objets": objets,
        "phrase": phrase,
    }


def texte_vers_vision(description, sortie) -> str:
    """Description structuree -> image PNG locale (rendu des formes)."""
    from PIL import Image, ImageDraw

    if isinstance(description, str):
        t = C.normaliser(description)
        objets = []
        for seg in [s.strip() for s in re.split(r";|\bet\b", t) if s.strip()]:
            coul = next((c for c in PALETTE if re.search(rf"\b{c}\b", seg)), "gris")
            forme = "carre"
            if "cercle" in seg:
                forme = "cercle"
            elif "triangle" in seg:
                forme = "triangle"
            pos = "centre"
            if "gauche" in seg:
                pos = "gauche"
            elif "droite" in seg:
                pos = "droite"
            if any(m in seg for m in ("haut", "bas", "milieu")):
                pos = pos
            objets.append({"couleur": coul, "forme": forme, "position": pos})
    else:
        objets = list((description or {}).get("objets") or [])
    W, H = 320, 240
    img = Image.new("RGB", (W, H), (225, 228, 232))
    d = ImageDraw.Draw(img)
    compte = {}
    for o in objets:
        texte_pos = str(o.get("position") or "centre")
        if "gauche" in texte_pos:
            cx = 80
        elif "droite" in texte_pos:
            cx = 240
        else:
            cx = 160
        if "haut" in texte_pos:
            cy = 70
        elif "bas" in texte_pos:
            cy = 170
        else:
            cy = 120
        k = compte.get((cx, cy), 0)
        compte[(cx, cy)] = k + 1
        cx = min(W - 30, max(30, cx + k * 55))
        r = 34
        rgb = PALETTE.get(str(o.get("couleur") or "gris"), (150, 150, 150))
        forme = str(o.get("forme") or "carre")
        if forme == "cercle":
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgb)
        elif forme == "triangle":
            d.polygon([(cx, cy - r), (cx + r, cy + r), (cx - r, cy + r)], fill=rgb)
        else:
            d.rectangle([cx - r, cy - r, cx + r, cy + r], fill=rgb)
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    img.save(sortie)
    return C.rel(sortie)


# ---------------------------------------------------------------------------
# Texte <-> voix
# ---------------------------------------------------------------------------

def texte_vers_voix(texte: str, wav_path) -> dict:
    return C.tts_piper(texte, wav_path)


def voix_vers_texte(wav_path) -> dict:
    return C.stt_parakeet(wav_path)


# ---------------------------------------------------------------------------
# Interface uniforme (entree typee -> sortie typee)
# ---------------------------------------------------------------------------

def _gguf_principal(dossier: Path) -> Path | None:
    ggufs = sorted(dossier.glob("*.gguf"))
    mains = [p for p in ggufs if "mmproj" not in p.name.lower()] or ggufs
    return max(mains, key=lambda p: p.stat().st_size) if mains else None


def appeler_organe(fiche: dict, entree: dict) -> dict:
    """Enveloppe uniforme : {type, valeur} -> enveloppe fermee {ok, sortie, law9, writes: []}."""
    started = time.time()
    type_in = str((entree or {}).get("type") or "")
    valeur = (entree or {}).get("valeur")
    cap = fiche.get("capacite")
    alias = {
        "texte": {"texte", "texte/1"},
        "audio": {"audio", "audio/1", "audio.wav", "audio.wav/1"},
        "image": {"image", "image/1", "image.rgb", "image.rgb/1"},
        "vecteur": {"vecteur", "vecteur/1"},
        "profondeur": {"profondeur", "profondeur/1"},
        "action": {"action", "action/1", "numenia.act", "numenia.act/1"},
    }
    ent_types = set()
    for m in (fiche.get("modalites") or {}).get("entree", []):
        ent_types |= alias.get(m, {m, f"{m}/1"})
    ent_types |= set((fiche.get("modalites") or {}).get("entree", []))
    env = {
        "schema": "numenia.organ.appel/1",
        "session": C.SESSION,
        "organe": fiche["id"],
        "role": "organe",
        "capacite": cap,
        "entree": {"type": type_in},
        "law9": fiche.get("law9"),
        "writes": [],
        "ok": False,
        "sortie": None,
        "erreur": None,
    }
    if type_in and ent_types and type_in not in ent_types and type_in not in (fiche.get("modalites") or {}).get("entree", []):
        env["erreur"] = f"type d'entree refuse : {type_in} (acceptes : {sorted(ent_types)})"
        env["latence_ms"] = round((time.time() - started) * 1000, 3)
        return env
    dossier = ROOT / fiche["dossier"]
    try:
        if cap == "texte.generer":
            main = _gguf_principal(dossier)
            if main is None:
                raise RuntimeError("aucun GGUF principal")
            prompt = valeur if isinstance(valeur, str) else str((valeur or {}).get("prompt", ""))
            max_tokens = int((valeur or {}).get("max_tokens", 128)) if isinstance(valeur, dict) else 128
            resp = C.charger_gguf_texte({"kind": "gguf_chat", "modele": C.rel(main), "mode": "chat"}, {"appel": prompt}, max_tokens=max_tokens, timeout=900)
            if not resp.get("ok"):
                raise RuntimeError(str((resp.get("erreur") or {}).get("message")))
            texte = ((resp.get("sorties") or {}).get("appel") or {}).get("texte", "")
            env.update({"ok": True, "sortie": {"type": "texte/1", "valeur": texte}, "runtime": resp.get("runtime")})
        elif cap == "vecteur.texte":
            textes = valeur if isinstance(valeur, list) else [str(valeur)]
            resp = C.call_s60_worker({"kind": "text_embed", "model_dir": fiche["dossier"]}, {"appel": {"textes": textes}}, timeout=900)
            if not resp.get("ok"):
                raise RuntimeError(str((resp.get("erreur") or {}).get("message")))
            sortie = (resp.get("sorties") or {}).get("appel") or {}
            env.update({"ok": True, "sortie": {"type": "vecteur.texte/1", "valeur": sortie.get("vecteurs"), "dim": sortie.get("dim")}})
        elif cap == "vecteur.image":
            img = valeur if isinstance(valeur, str) else (valeur or {}).get("image")
            resp = C.call_s60_worker({"kind": "image_embed", "model_dir": fiche["dossier"]}, {"appel": {"image": img}}, timeout=900)
            if not resp.get("ok"):
                raise RuntimeError(str((resp.get("erreur") or {}).get("message")))
            sortie = (resp.get("sorties") or {}).get("appel") or {}
            env.update({"ok": True, "sortie": {"type": "vecteur.image/1", "valeur": sortie.get("vecteur"), "dim": sortie.get("dim")}})
        elif cap == "image.profondeur":
            img = valeur if isinstance(valeur, str) else (valeur or {}).get("image")
            resp = C.call_s60_worker({"kind": "image_depth_full", "model_dir": fiche["dossier"]}, {"appel": {"image": img}}, timeout=900)
            if not resp.get("ok"):
                raise RuntimeError(str((resp.get("erreur") or {}).get("message")))
            sortie = (resp.get("sorties") or {}).get("appel") or {}
            env.update({"ok": True, "sortie": {"type": "grille.profondeur/1", "valeur": sortie.get("grille")}})
        elif cap == "image.segmentation":
            img = valeur.get("image") if isinstance(valeur, dict) else valeur
            point = valeur.get("point") if isinstance(valeur, dict) else None
            entree_w = {"image": img}
            if point:
                entree_w["point"] = point
            resp = C.call_s60_worker({"kind": "image_segment_point", "model_dir": fiche["dossier"]}, {"appel": entree_w}, timeout=900)
            if not resp.get("ok"):
                raise RuntimeError(str((resp.get("erreur") or {}).get("message")))
            sortie = (resp.get("sorties") or {}).get("appel") or {}
            env.update({"ok": True, "sortie": {"type": "masque/1", "valeur": sortie.get("masques_16"), "ious": sortie.get("ious")}})
        elif cap == "audio.transcription":
            resp = C.stt_parakeet(valeur)
            if not resp.get("ok"):
                raise RuntimeError(str((resp.get("erreur") or {}).get("message")))
            env.update({"ok": True, "sortie": {"type": "texte/1", "valeur": resp.get("texte")}})
        elif cap == "audio.synthese":
            wav = WORK_WAV / "synthese_uniforme.wav"
            res = C.tts_piper(str(valeur), wav)
            env.update({"ok": True, "sortie": {"type": "audio.wav/1", "valeur": res["fichier"]}})
        else:
            raise RuntimeError(f"capacite sans adaptateur uniforme local : {cap}")
    except Exception as exc:  # noqa: BLE001
        env["erreur"] = f"{type(exc).__name__}: {exc}"
    env["latence_ms"] = round((time.time() - started) * 1000, 3)
    if env.get("sortie") is not None:
        env["hash_sortie"] = C.sha256_objet(env["sortie"])
    return env


# ---------------------------------------------------------------------------
# Vecteurs <-> tout (langue commune)
# ---------------------------------------------------------------------------

PROTOTYPES_TEXTE = [
    "un carre rouge a gauche et un cercle bleu a droite",
    "un triangle vert en haut et un carre jaune en bas",
    "trois cercles jaunes",
    "cinq carres bleus",
    "avancer vers la droite",
    "reculer vers la gauche",
    "descendre vers le bas",
    "monter vers le haut",
    "saisir la cible",
    "s arreter",
]
PROTOTYPES_ACTION = [
    {"description": "avancer vers la droite", "cmd": {"schema": "numenia.act", "cmd": "bouger", "params": {"dx": 1, "dy": 0}}},
    {"description": "reculer vers la gauche", "cmd": {"schema": "numenia.act", "cmd": "bouger", "params": {"dx": -1, "dy": 0}}},
    {"description": "descendre vers le bas", "cmd": {"schema": "numenia.act", "cmd": "bouger", "params": {"dx": 0, "dy": 1}}},
    {"description": "monter vers le haut", "cmd": {"schema": "numenia.act", "cmd": "bouger", "params": {"dx": 0, "dy": -1}}},
    {"description": "saisir la cible", "cmd": {"schema": "numenia.act", "cmd": "saisir", "params": {"cible": "cible"}}},
    {"description": "s arreter", "cmd": {"schema": "numenia.act", "cmd": "arreter", "params": {}}},
]
PROTOTYPES_IMAGE = [
    {"description": "un carre rouge a gauche et un cercle bleu a droite", "fichier": "data/lab/s61/banque_v3/assets/2d/D01.png"},
    {"description": "un triangle vert en haut et un carre jaune en bas", "fichier": "data/lab/s61/banque_v3/assets/2d/D02.png"},
    {"description": "trois cercles jaunes", "fichier": "data/lab/s61/banque_v3/assets/fusion/F01.png"},
    {"description": "cinq carres bleus", "fichier": "data/lab/s61/banque_v3/assets/fusion/F02.png"},
]


class EspaceVecteurs:
    """Espace vectoriel commun : tout devient un vecteur texte (qwen3-embedding)."""

    def __init__(self):
        self._cache: dict[str, list[float]] = {}
        self._charge = False

    def _encoder(self, textes: list[str]) -> list[list[float]]:
        manquants = [t for t in textes if t not in self._cache]
        if manquants:
            resp = C.call_s60_worker(
                {"kind": "text_embed", "model_dir": "data/models/s50/qwen3-embedding-0.6b"},
                {"appel": {"textes": manquants}},
                timeout=900,
            )
            if not resp.get("ok"):
                raise RuntimeError("vecteur.texte indisponible : " + str((resp.get("erreur") or {}).get("message")))
            vecs = ((resp.get("sorties") or {}).get("appel") or {}).get("vecteurs") or []
            for t, v in zip(manquants, vecs):
                self._cache[t] = [float(x) for x in v]
        return [self._cache[t] for t in textes]

    def _charger_prototypes(self):
        if self._charge:
            return
        self._proto_texte = self._encoder(PROTOTYPES_TEXTE)
        self._proto_action = self._encoder([p["description"] for p in PROTOTYPES_ACTION])
        self._proto_image = self._encoder([p["description"] for p in PROTOTYPES_IMAGE])
        self._charge = True

    @staticmethod
    def _cos(a, b) -> float:
        num = sum(x * y for x, y in zip(a, b))
        na = sum(x * x for x in a) ** 0.5
        nb = sum(x * x for x in b) ** 0.5
        return num / max(na * nb, 1e-12)

    def vers_vecteur(self, modalite: str, valeur) -> list[float]:
        m = modalite.lower()
        if m in ("texte", "text"):
            texte = str(valeur)
        elif m in ("image", "vision"):
            texte = vision_vers_texte(valeur)["phrase"]
        elif m in ("action", "actions"):
            texte = actions_vers_texte(valeur) if not isinstance(valeur, str) else valeur
        elif m in ("audio", "voix"):
            res = voix_vers_texte(valeur)
            if not res.get("ok"):
                raise RuntimeError("audio -> texte impossible : " + str(res.get("erreur")))
            texte = res.get("texte") or ""
        else:
            texte = str(valeur)
        return self._encoder([texte])[0]

    def depuis_vecteur(self, vecteur: list[float], cible: str) -> dict:
        self._charger_prototypes()
        c = cible.lower()
        if c in ("action", "actions"):
            sims = [self._cos(vecteur, p) for p in self._proto_action]
            i = max(range(len(sims)), key=lambda k: sims[k])
            return {"cible": "action", "valeur": valider_commande(PROTOTYPES_ACTION[i]["cmd"]), "description": PROTOTYPES_ACTION[i]["description"], "similarite": round(sims[i], 4)}
        if c in ("image", "vision"):
            sims = [self._cos(vecteur, p) for p in self._proto_image]
            i = max(range(len(sims)), key=lambda k: sims[k])
            return {"cible": "image", "valeur": PROTOTYPES_IMAGE[i]["fichier"], "description": PROTOTYPES_IMAGE[i]["description"], "similarite": round(sims[i], 4)}
        sims = [self._cos(vecteur, p) for p in self._proto_texte]
        i = max(range(len(sims)), key=lambda k: sims[k])
        return {"cible": "texte", "valeur": PROTOTYPES_TEXTE[i], "similarite": round(sims[i], 4)}

    def traduire(self, source: str, valeur, cible: str) -> dict:
        v = self.vers_vecteur(source, valeur)
        res = self.depuis_vecteur(v, cible)
        res["source"] = source
        res["dim"] = len(v)
        return res


# ---------------------------------------------------------------------------
# Tests reels
# ---------------------------------------------------------------------------

def tests() -> dict:
    DIR_TESTS.mkdir(parents=True, exist_ok=True)
    WORK_IMG.mkdir(parents=True, exist_ok=True)
    WORK_WAV.mkdir(parents=True, exist_ok=True)
    res: dict = {"schema": "numenia.s61.traduction.tests/1", "session": C.SESSION, "date": C.now_iso()}

    # 1. schema numenia.act
    charger_schema_act()
    ok_exemple = valider_commande({"schema": "numenia.act", "cmd": "bouger", "params": {"dx": 1, "dy": 0}})["cmd"] == "bouger"
    rejets = []
    for mauvais in (
        {"schema": "numenia.act", "cmd": "voler", "params": {}},
        {"schema": "numenia.act", "cmd": "bouger", "params": {"dx": 1, "dy": 1}},
        {"schema": "numenia.act", "cmd": "arreter", "params": {"x": 1}},
        {"schema": "autre", "cmd": "arreter", "params": {}},
    ):
        try:
            valider_commande(mauvais)
            rejets.append({"commande": mauvais, "rejete": False})
        except ValueError as exc:
            rejets.append({"commande": mauvais, "rejete": True, "raison": str(exc)})
    res["schema_act"] = {"ok": bool(ok_exemple and all(r["rejete"] for r in rejets)), "schema_sha256": C.sha256_file(SCHEMA_ACT), "rejets": rejets}

    # 2. texte <-> action
    phrase = "avance de deux cases vers la droite puis saisis le cristal et arrete-toi"
    actions = texte_vers_action(phrase)
    valides = valider_sequence(actions)
    retour = actions_vers_texte(valides)
    res["texte_action"] = {
        "ok": bool(len(valides) == 4 and valides[0]["params"] == {"dx": 1, "dy": 0} and valides[-1]["cmd"] == "arreter" and "droite" in retour and "cristal" in retour),
        "phrase": phrase,
        "commandes": valides,
        "retour_texte": retour,
    }

    # 3. texte <-> vision
    banque = C.load_json(BANQUE_DIR / "banque.json", {}) or {}
    descs = {}
    for nom in ("D01", "D02"):
        d = vision_vers_texte(BANQUE_DIR / "assets" / "2d" / f"{nom}.png")
        attendus = ((banque.get("2d") or {}).get("description") or {}).get(nom, {}).get("mots_attendus", [])
        norm = C.normaliser(d["phrase"])
        trouves = [m for m in attendus if C.normaliser(m) in norm]
        descs[nom] = {"description": d, "mots_attendus": attendus, "trouves": trouves, "score": round(len(trouves) / max(len(attendus), 1), 4)}
    fusion_counts = {}
    for nom, attendu in (("F01", 3), ("F02", 5)):
        d = vision_vers_texte(BANQUE_DIR / "assets" / "fusion" / f"{nom}.png")
        fusion_counts[nom] = {"nb_objets": d["nb_objets"], "attendu": attendu, "ok": d["nb_objets"] == attendu, "phrase": d["phrase"]}
    rendu = texte_vers_vision(descs["D01"]["description"], WORK_IMG / "D01_rendu.png")
    relecture = vision_vers_texte(rendu)
    res["texte_vision"] = {
        "ok": bool(all(descs[k]["score"] >= 0.8 for k in descs) and all(v["ok"] for v in fusion_counts.values()) and relecture["nb_objets"] == descs["D01"]["description"]["nb_objets"]),
        "descriptions": descs,
        "comptage_fusion": fusion_counts,
        "aller_retour": {"image_rendue": rendu, "nb_objets_relus": relecture["nb_objets"], "attendu": descs["D01"]["description"]["nb_objets"], "phrase": relecture["phrase"]},
    }

    # 4. texte <-> voix (Piper local + parakeet isole)
    wav = WORK_WAV / "test_douze.wav"
    tts = texte_vers_voix("La réponse est douze.", wav)
    stt = voix_vers_texte(wav)
    norm_stt = C.normaliser(stt.get("texte", ""))
    res["texte_voix"] = {
        "ok": bool(tts.get("ok") and stt.get("ok") and ("douze" in norm_stt or "12" in norm_stt)),
        "tts": tts,
        "stt": stt,
        "transcription_normalisee": norm_stt,
    }

    # 5. vecteurs <-> tout
    espace = EspaceVecteurs()
    t_act = espace.traduire("texte", "avancer vers la droite", "action")
    t_img = espace.traduire("texte", "un carre rouge a gauche et un cercle bleu a droite", "image")
    t_texte = espace.traduire("image", str(BANQUE_DIR / "assets" / "2d" / "D01.png"), "texte")
    res["vecteurs"] = {
        "ok": bool(
            t_act["valeur"]["cmd"] == "bouger"
            and t_act["valeur"]["params"] == {"dx": 1, "dy": 0}
            and t_img["valeur"].endswith("D01.png")
            and "rouge" in t_texte["valeur"]
        ),
        "texte_vers_action": t_act,
        "texte_vers_image": t_img,
        "image_vers_texte": t_texte,
        "dimension": t_act.get("dim"),
    }

    # 6. interface uniforme sur organes reels du catalogue
    fiche_texte = C.load_json(C.LAB / "organes" / "s50__qwen3-4b.json", {}) or {}
    fiche_stt = C.load_json(C.LAB / "organes" / "s50__parakeet-tdt-0.6b-v3.json", {}) or {}
    appels = {}
    if fiche_texte:
        env = appeler_organe(fiche_texte, {"type": "texte/1", "valeur": "Quelle est la capitale de la France ? Réponds par un mot."})
        appels["texte"] = {"ok": env.get("ok"), "type_sortie": (env.get("sortie") or {}).get("type"), "valeur": ((env.get("sortie") or {}).get("valeur") or "")[:120], "writes": env.get("writes"), "erreur": env.get("erreur")}
    if fiche_stt:
        env = appeler_organe(fiche_stt, {"type": "audio.wav/1", "valeur": str(C.S60 / "assets" / "audio" / "A01_propre.wav")})
        appels["audio"] = {"ok": env.get("ok"), "type_sortie": (env.get("sortie") or {}).get("type"), "valeur": ((env.get("sortie") or {}).get("valeur") or "")[:160], "writes": env.get("writes"), "erreur": env.get("erreur")}
    env_refus = appeler_organe(fiche_texte or {"id": "x", "capacite": "texte.generer", "modalites": {"entree": ["texte"]}}, {"type": "audio.wav/1", "valeur": "x"}) if fiche_texte else {}
    res["interface_uniforme"] = {
        "ok": bool(appels and all(a.get("ok") and a.get("type_sortie") for a in appels.values()) and env_refus.get("ok") is False),
        "appels": appels,
        "refus_type_invalide": {"ok": env_refus.get("ok"), "erreur": env_refus.get("erreur")},
    }

    cles = ("schema_act", "texte_action", "texte_vision", "texte_voix", "vecteurs", "interface_uniforme")
    res["ok"] = all(bool(res[k].get("ok")) for k in cles)
    C.write_json(DIR_TESTS / "tests.json", res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--texte", default=None)
    args = ap.parse_args()
    if args.test:
        res = tests()
        print(json.dumps({"ok": res["ok"], **{k: res[k]["ok"] for k in ("schema_act", "texte_action", "texte_vision", "texte_voix", "vecteurs", "interface_uniforme")}}, ensure_ascii=False, indent=1))
        return 0 if res["ok"] else 1
    if args.texte:
        print(json.dumps(texte_vers_action(args.texte), ensure_ascii=False, indent=1))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
