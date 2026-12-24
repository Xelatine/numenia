#!/usr/bin/env python3
"""S62 — mouvements : phrases francaises -> commandes numenia.act -> simulation sur grille 8x8.

Le contrat numenia.act S62 (schema ferme + sceau S62) vit dans data/lab/s62/act :
bouger (dx, dy), saisir (cible), arreter. Aucun reseau, aucun modele de langue :
la traduction est locale et deterministe, puis les commandes sont validees et
jouees sur une grille avec depart, cristal et obstacle. Un agent BFS local
calcule aussi le chemin le plus court vers le cristal.

Usage :
    .venv/Scripts/python.exe scripts/s62_mouvements.py --phrase "..."
    .venv/Scripts/python.exe scripts/s62_mouvements.py --bfs
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402

ACT_DIR = C.LAB / "act"
SCHEMA_ACT = ACT_DIR / "numenia.act.schema.json"
SCEL_ACT = ACT_DIR / "numenia.act.scellement.json"

TAILLE = 8
DEPART = (1, 3)
CIBLE = (4, 1)
OBSTACLE = (2, 2)
CRISTAL = "cristal"

PHRASES = [
    "avance de trois cases vers la droite, monte de deux cases puis saisis le cristal et arrete-toi",
    "avance de deux cases vers la droite",
    "descends de trois cases puis va a gauche d'une case",
    "recule de deux cases puis arrete-toi",
    "monte de deux cases",
]

NOMBRES = {
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
    "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
}


# ---------------------------------------------------------------------------
# Contrat numenia.act (copie S62 scellee)
# ---------------------------------------------------------------------------

def charger_schema_act() -> dict:
    if not SCHEMA_ACT.exists() or not SCEL_ACT.exists():
        raise RuntimeError("schema numenia.act absent de data/lab/s62/act")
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
# Texte <-> action (phrases francaises locales)
# ---------------------------------------------------------------------------

VERBES_DIRECTION = {
    "avance": (0, -1), "avancer": (0, -1), "monte": (0, -1), "monter": (0, -1), "montes": (0, -1),
    "descend": (0, 1), "descendre": (0, 1), "descends": (0, 1), "recule": (0, 1), "reculer": (0, 1),
}
VERBES_GENERIQUES = {"va", "aller", "bouge", "bouger", "deplace", "deplacer"}


def texte_vers_action(texte: str) -> list[dict]:
    """Traduit des ordres discrets francais en commandes numenia.act validees.

    Strict : chaque segment doit etre soit un arret, soit une saisie complete,
    soit un deplacement avec un verbe de mouvement reconnu et une direction
    non ambigue. Un verbe inconnu (tourne, salto...) ou une clause non reconnue
    fait echouer toute la phrase : aucun contresens silencieux.
    """
    brut = str(texte or "").strip()
    if not brut:
        raise ValueError("texte vide")
    morceaux = re.split(r"\bpuis\b|\bet\b|[,;.]", brut, flags=re.IGNORECASE)
    segments = [C.normaliser(m).strip() for m in morceaux if C.normaliser(m).strip()]
    if not segments:
        raise ValueError("texte vide")
    commandes: list[dict] = []
    for seg in segments:
        mots = seg.split()
        if not mots:
            continue
        if re.search(r"\b(arrete|arret|stop|reste|immobile)\b", seg):
            if re.fullmatch(r"(arrete|arret|stop|reste|immobile)(?:\s+toi)?(?:\s+stp)?", seg):
                commandes.append(commande("arreter"))
                continue
            raise ValueError(f"clause d'arret invalide : « {seg} »")
        if re.match(r"^(saisis|saisir|prends|prendre|attrape|attraper)\b", seg):
            m = re.fullmatch(r"(saisis|saisir|prends|prendre|attrape|attraper)(?:\s+(?:la|le|les|l))?\s+([a-z0-9_-]+)", seg)
            if not m:
                raise ValueError(f"commande saisir invalide : « {seg} »")
            commandes.append(commande("saisir", cible=m.group(2)))
            continue
        verbes = [w for w in mots if w in VERBES_DIRECTION or w in VERBES_GENERIQUES]
        if not verbes:
            raise ValueError(f"segment inconnu ou verbe non reconnu : « {seg} »")
        implied = None
        for w in verbes:
            if w in VERBES_DIRECTION:
                d = VERBES_DIRECTION[w]
                if implied is not None and implied != d:
                    raise ValueError(f"directions contradictoires dans : « {seg} »")
                implied = d
        droite = "droite" in mots
        gauche = "gauche" in mots
        haut = "haut" in mots
        bas = "bas" in mots
        if droite and gauche:
            raise ValueError(f"directions contradictoires dans : « {seg} »")
        if haut and bas:
            raise ValueError(f"directions contradictoires dans : « {seg} »")
        if (droite or gauche) and (haut or bas):
            raise ValueError(f"directions contradictoires dans : « {seg} »")
        explicite = None
        if droite:
            explicite = (1, 0)
        elif gauche:
            explicite = (-1, 0)
        elif haut:
            explicite = (0, -1)
        elif bas:
            explicite = (0, 1)
        if explicite is not None:
            if explicite[0] == 0 and implied is not None and implied != explicite:
                raise ValueError(f"directions contradictoires dans : « {seg} »")
            direction = explicite
        else:
            if implied is None:
                raise ValueError(f"direction absente dans : « {seg} »")
            direction = implied
        n = 1
        md = re.search(r"\b(\d{1,2})\b", seg)
        if md:
            n = max(1, min(int(md.group(1)), 20))
        else:
            for mot in mots:
                if mot in NOMBRES:
                    n = NOMBRES[mot]
                    break
        for _ in range(n):
            commandes.append(commande("bouger", dx=direction[0], dy=direction[1]))
    if not commandes:
        raise ValueError("aucune commande discrete reconnue")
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
# Simulation sur grille
# ---------------------------------------------------------------------------

def etat_initial(taille: int = TAILLE, depart: tuple = DEPART, cible: tuple = CIBLE, obstacle: tuple = OBSTACLE) -> dict:
    return {
        "taille": int(taille),
        "depart": [int(depart[0]), int(depart[1])],
        "position": [int(depart[0]), int(depart[1])],
        "cible": [int(cible[0]), int(cible[1])],
        "obstacle": [int(obstacle[0]), int(obstacle[1])],
        "cristal": CRISTAL,
        "saisis": [],
        "arrete": False,
        "collisions": [],
        "trace": [[int(depart[0]), int(depart[1])]],
    }


def simuler(actions, taille: int = TAILLE, depart: tuple = DEPART, cible: tuple = CIBLE, obstacle: tuple = OBSTACLE) -> dict:
    acts = valider_sequence(actions)
    env = etat_initial(taille, depart, cible, obstacle)
    x, y = env["position"]
    etapes = []
    for n, cmd in enumerate(acts, 1):
        nom = cmd["cmd"]
        if env["arrete"]:
            etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": "ignore : deja arrete"})
            continue
        if nom == "bouger":
            dx, dy = cmd["params"]["dx"], cmd["params"]["dy"]
            nx, ny = x + dx, y + dy
            if not (0 <= nx < taille and 0 <= ny < taille):
                env["collisions"].append({"etape": n, "cause": "bord", "case": [nx, ny]})
                etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": f"collision bord en ({nx},{ny})"})
            elif [nx, ny] == env["obstacle"]:
                env["collisions"].append({"etape": n, "cause": "obstacle", "case": [nx, ny]})
                etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": f"collision obstacle en ({nx},{ny})"})
            else:
                x, y = nx, ny
                env["position"] = [x, y]
                env["trace"].append([x, y])
                etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": f"position ({x},{y})"})
        elif nom == "saisir":
            cible_dem = C.normaliser(str(cmd["params"].get("cible") or ""))
            if [x, y] == env["cible"] and (cible_dem == CRISTAL or CRISTAL in cible_dem):
                if CRISTAL not in env["saisis"]:
                    env["saisis"].append(CRISTAL)
                etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": f"{CRISTAL} saisi en ({x},{y})"})
            else:
                etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": f"rien a saisir ici ({x},{y})"})
        else:
            env["arrete"] = True
            etapes.append({"n": n, "cmd": nom, "params": cmd["params"], "resultat": "arret"})
    env["sur_cible"] = env["position"] == env["cible"]
    return {
        "ok": True,
        "commandes": acts,
        "texte_retour": actions_vers_texte(acts),
        "etat_initial": etat_initial(taille, depart, cible, obstacle),
        "etat_final": env,
        "etapes": etapes,
        "grille": {"taille": taille, "depart": list(depart), "cible": list(cible), "obstacle": list(obstacle)},
    }


def bfs_chemin(depart: tuple = DEPART, cible: tuple = CIBLE, obstacle: tuple = OBSTACLE, taille: int = TAILLE) -> list[list[int]]:
    start, goal, mur = (int(depart[0]), int(depart[1])), (int(cible[0]), int(cible[1])), (int(obstacle[0]), int(obstacle[1]))
    if start == wall_or_invalid(mur, taille) or goal == wall_or_invalid(mur, taille):
        raise ValueError("depart ou cible sur un obstacle")
    file = deque([start])
    venu = {start: None}
    while file:
        x, y = file.popleft()
        if (x, y) == goal:
            break
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < taille and 0 <= ny < taille):
                continue
            if (nx, ny) == mur or (nx, ny) in venu:
                continue
            venu[(nx, ny)] = (x, y)
            file.append((nx, ny))
    if goal not in venu:
        raise ValueError("chemin introuvable vers le cristal")
    chemin = []
    cur = goal
    while cur is not None:
        chemin.append([cur[0], cur[1]])
        cur = venu[cur]
    return list(reversed(chemin))


def wall_or_invalid(mur, taille):
    return mur if 0 <= mur[0] < taille and 0 <= mur[1] < taille else (-99, -99)


def commandes_depuis_chemin(chemin: list[list[int]]) -> list[dict]:
    acts = []
    for a, b in zip(chemin, chemin[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        acts.append(commande("bouger", dx=dx, dy=dy))
    acts.append(commande("saisir", cible=CRISTAL))
    acts.append(commande("arreter"))
    return acts


def executer_phrase(phrase: str, taille: int = TAILLE, depart: tuple = DEPART, cible: tuple = CIBLE, obstacle: tuple = OBSTACLE) -> dict:
    phrase = str(phrase or "").strip()
    if not phrase:
        raise ValueError("phrase vide")
    actions = texte_vers_action(phrase)
    sim = simuler(actions, taille=taille, depart=depart, cible=cible, obstacle=obstacle)
    return {"mode": "phrase", "phrase": phrase, "actions": actions, "simulation": sim, "texte_retour": sim["texte_retour"]}


def executer_bfs(taille: int = TAILLE, depart: tuple = DEPART, cible: tuple = CIBLE, obstacle: tuple = OBSTACLE) -> dict:
    chemin = bfs_chemin(depart, cible, obstacle, taille)
    actions = commandes_depuis_chemin(chemin)
    sim = simuler(actions, taille=taille, depart=depart, cible=cible, obstacle=obstacle)
    return {
        "mode": "bfs",
        "phrase": f"chemin BFS de {list(depart)} vers le {CRISTAL} {list(cible)} en evitant {list(obstacle)}",
        "chemin_bfs": chemin,
        "actions": actions,
        "simulation": sim,
        "texte_retour": sim["texte_retour"],
    }


def grille_texte(resultat: dict | None = None) -> str:
    if resultat:
        sim = resultat.get("simulation") or resultat
        env = sim.get("etat_final") or etat_initial()
        trace = env.get("trace") or []
    else:
        env = etat_initial()
        trace = []
    taille = int(env.get("taille") or TAILLE)
    depart = env.get("depart") or env.get("position")
    cible = env.get("cible")
    obstacle = env.get("obstacle")
    pos = env.get("position")
    cases_trace = {tuple(p) for p in trace}
    lignes = ["   " + " ".join(str(x) for x in range(taille))]
    for y in range(taille):
        ligne = []
        for x in range(taille):
            if [x, y] == pos and [x, y] == cible:
                c = "A*"
            elif [x, y] == pos:
                c = "A"
            elif [x, y] == cible:
                c = "C"
            elif [x, y] == obstacle:
                c = "X"
            elif [x, y] == depart:
                c = "D"
            elif (x, y) in cases_trace:
                c = "o"
            else:
                c = "."
            ligne.append(c.rjust(2))
        lignes.append(f"{y:2d} " + " ".join(ligne))
    return "\n".join(lignes)


def resume_texte(resultat: dict) -> str:
    sim = resultat.get("simulation") or {}
    env = sim.get("etat_final") or {}
    lignes = [
        f"MODE : {resultat.get('mode')} — {resultat.get('phrase')}",
        f"TEXTE -> ACTIONS : {resultat.get('texte_retour')}",
        f"COMMANDES ({len(resultat.get('actions') or [])}) :",
    ]
    for i, c in enumerate(resultat.get("actions") or [], 1):
        lignes.append(f"  {i:2d}. {json.dumps(c, ensure_ascii=False)}")
    lignes.append("ÉTAPES :")
    for e in sim.get("etapes") or []:
        lignes.append(f"  {e.get('n'):2d}. {e.get('cmd')} {json.dumps(e.get('params'), ensure_ascii=False)} -> {e.get('resultat')}")
    lignes.append(f"POSITION FINALE : {env.get('position')} · sur cible : {env.get('sur_cible')} · saisis : {env.get('saisis')} · arrêté : {env.get('arrete')} · collisions : {env.get('collisions')}")
    if resultat.get("chemin_bfs"):
        lignes.append(f"CHEMIN BFS : {resultat.get('chemin_bfs')}")
    lignes.append("GRILLE (D départ, A agent, C cristal, X obstacle, o trace) :")
    lignes.append(grille_texte(resultat))
    return "\n".join(lignes)


def sauvegarder_dernier(resultat: dict) -> Path:
    dossier = C.LAB / "mouvements"
    dossier.mkdir(parents=True, exist_ok=True)
    p = dossier / "dernier.json"
    C.write_json(p, resultat)
    return p


def main() -> int:
    ap = argparse.ArgumentParser(description="S62 — test de phrases et mouvements numenia.act")
    ap.add_argument("--phrase", default=None)
    ap.add_argument("--bfs", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        res = executer_bfs() if args.bfs else executer_phrase(args.phrase or PHRASES[0])
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "erreur": str(exc)}, ensure_ascii=False))
        return 1
    sauvegarder_dernier(res)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(resume_texte(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
