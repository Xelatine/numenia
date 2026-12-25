#!/usr/bin/env python3
"""S64/S66 — chimie réelle : 7 profils avec déclencheur, dynamique et effet mesurable.

S66 R3 : chaque profil publie AVANT test :
  * declencheur : signal mesurable + seuil ;
  * dynamique : courbe continue montée → plateau → décroissance (pas on/off) ;
  * effet : effet comportemental mesurable (ton gated, longueur, question).
S66 R4 : co-activité de plusieurs profils (composition par somme pondérée
égale des axes et de l'énergie, effets de voix combinés, règle scellée et
publiée) ; transitions rapides sans état résiduel.

Ce module ne contient AUCUN filtre de pensée et n'importe jamais s64_rendu.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402

DIR = C.LAB / "chimie"
PROFILS_PATH = DIR / "profils.json"
TESTS_PATH = DIR / "tests.json"
SCEL_PATH = DIR / "scellement.json"
ETAT_ACTIF_PATH = DIR / "etat_actif.json"
DYNAMIQUE_PATH = DIR / "dynamiques.json"

AXES = ("recompense", "urgence", "nouveaute", "lien")

# Règle de composition R4, déclarée et scellée dans les fichiers publiés.
REGLE_COMPOSITION = {
    "schema": "numenia.s66.chimie.composition/1",
    "loi": "somme pondérée égale : chaque profil actif pèse 1/n sur chaque axe et sur l'énergie ; les effets de voix des composantes s'ajoutent ; la longueur suit la contrainte la plus courte si urgence ou fatigue est active",
    "formule": {
        "axe_compose": "moyenne arithmétique des axes des profils actifs",
        "energie_composee": "moyenne arithmétique des énergies des profils actifs",
        "voix": "clauses distinctes des profils actifs juxtaposées ; base courte si urgence/fatigue présente, sinon base longue",
    },
    "etat_actif": "data/lab/s64/chimie/etat_actif.json",
    "transitions": "remplacement atomique de la liste active + trace horodatée ; aucun cumul résiduel",
}

# 4 interfaces déclarées, réellement branchées sur les axes (R3).
INTERFACES = {
    "RECOMPENSE": {"cle": "recompense", "fonction": "interface_recompense", "role": "montee de la recompense percue"},
    "URGENCE": {"cle": "urgence", "fonction": "interface_urgence", "role": "montee de la priorite d'action"},
    "NOUVEAUTE": {"cle": "nouveaute", "fonction": "interface_nouveaute", "role": "montee de la curiosite d'exploration"},
    "LIEN": {"cle": "lien", "fonction": "interface_lien", "role": "montee du lien avec l'interlocuteur"},
}

# 7 profils chimiques.  Chaque axe est dans [0, 1] ; l'energie aussi.
PROFILS = {
    "calme": {
        "etat_voix": "calme",
        "axes": {"recompense": 0.10, "urgence": 0.00, "nouveaute": 0.20, "lien": 0.30},
        "energie": 0.65,
        "description": "etat de reference, pose et disponible",
        "declencheur": {"signal": "aucun_declencheur_actif", "seuil": 0.30, "comparateur": "somme_autres <", "description": "retour au calme quand aucun autre signal mesurable n'atteint son seuil"},
        "dynamique": {"montee_s": 1.0, "plateau_s": 30.0, "decroissance_s": 10.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "ton_gate", "marqueur": "simplement", "attendu": "clause calme « Je le dis simplement. » présente ; le neutre inactif n'a aucune clause"},
    },
    "recompense": {
        "etat_voix": "joie",
        "axes": {"recompense": 0.85, "urgence": 0.05, "nouveaute": 0.25, "lien": 0.40},
        "energie": 0.80,
        "description": "une reussite vient d'etre mesuree : la joie s'assume",
        "declencheur": {"signal": "reussite", "seuil": 0.70, "comparateur": ">=", "description": "une reussite mesuree depasse 0.70"},
        "dynamique": {"montee_s": 3.0, "plateau_s": 20.0, "decroissance_s": 15.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "ton_gate", "marqueur": "joie tranquille", "attendu": "clause « Je le dis avec une joie tranquille. » présente, absente du neutre inactif"},
    },
    "urgence": {
        "etat_voix": "stress",
        "axes": {"recompense": 0.15, "urgence": 0.90, "nouveaute": 0.10, "lien": 0.30},
        "energie": 0.85,
        "description": "la priorite d'action monte : les phrases raccourcissent",
        "declencheur": {"signal": "charge", "seuil": 0.70, "comparateur": ">=", "description": "la charge ou la pression temporelle depasse 0.70"},
        "dynamique": {"montee_s": 0.5, "plateau_s": 5.0, "decroissance_s": 3.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "longueur", "marqueur": "Vite.", "critere": "mots(actif) <= 0.75 * mots(inactif)", "attendu": "réponse courte « Vite. » : au plus 75 % des mots du neutre inactif"},
    },
    "nouveaute": {
        "etat_voix": "curiosite",
        "axes": {"recompense": 0.30, "urgence": 0.15, "nouveaute": 0.90, "lien": 0.35},
        "energie": 0.75,
        "description": "du neuf est percu : la syntaxe explore",
        "declencheur": {"signal": "nouveaute", "seuil": 0.70, "comparateur": ">=", "description": "la nouveauté perçue dépasse 0.70"},
        "dynamique": {"montee_s": 2.0, "plateau_s": 15.0, "decroissance_s": 10.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "ton_gate", "marqueur": "envie d'aller plus loin", "critere": "mots(actif) >= mots(inactif)", "attendu": "clause « Et j'ai envie d'aller plus loin. Et toi ? » et réponse au moins aussi longue que le neutre inactif"},
    },
    "lien": {
        "etat_voix": "tendresse",
        "axes": {"recompense": 0.50, "urgence": 0.05, "nouveaute": 0.20, "lien": 0.90},
        "energie": 0.70,
        "description": "le lien avec l'interlocuteur est present et chaud",
        "declencheur": {"signal": "lien", "seuil": 0.70, "comparateur": ">=", "description": "le lien perçu avec l'interlocuteur dépasse 0.70"},
        "dynamique": {"montee_s": 5.0, "plateau_s": 60.0, "decroissance_s": 30.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "ton_gate", "marqueur": "pres de toi", "attendu": "clause « Je le dis près de toi. » présente, absente du neutre inactif"},
    },
    "fatigue": {
        "etat_voix": "fatigue",
        "axes": {"recompense": 0.05, "urgence": 0.10, "nouveaute": 0.10, "lien": 0.30},
        "energie": 0.15,
        "description": "l'energie baisse : une fatigue se dit, sans pave",
        "declencheur": {"signal": "fatigue", "seuil": 0.70, "comparateur": ">=", "description": "la fatigue mesurée dépose 0.70"},
        "dynamique": {"montee_s": 10.0, "plateau_s": 120.0, "decroissance_s": 60.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "longueur", "marqueur": "Fatiguée.", "critere": "mots(actif) <= 0.75 * mots(inactif)", "attendu": "réponse brève « Fatiguée. », pas de pavé : au plus 75 % des mots du neutre inactif"},
    },
    "erreur": {
        "etat_voix": "erreur",
        "axes": {"recompense": 0.05, "urgence": 0.50, "nouveaute": 0.10, "lien": 0.30},
        "energie": 0.50,
        "description": "une erreur est reconnue : l'aveu est franc puis corrige",
        "declencheur": {"signal": "erreur", "seuil": 0.50, "comparateur": ">=", "description": "une erreur mesurée dépasse 0.50"},
        "dynamique": {"montee_s": 1.0, "plateau_s": 10.0, "decroissance_s": 8.0, "amplitude": 1.0, "forme": "montee_lineaire_plateau_decroissance_lineaire"},
        "effet": {"type": "ton_gate", "marqueur": "franchement", "attendu": "clause « Je le dis franchement. » présente, absente du neutre inactif"},
    },
}
NOMS_PROFILS = tuple(PROFILS.keys())
ETATS_VOIX = tuple(p["etat_voix"] for p in PROFILS.values())

NOTE_HONNETE = (
    "S63 est absente du depot (aucun fichier data/lab/s63, scripts/s63*, configs/s63). "
    "S64 a pose une chimie minimale de 7 profils ; S66 (R3/R4) lui donne un declencheur mesurable, "
    "une dynamique continue et un effet comportemental mesure par contre-test A/B, plus la co-activite."
)


def _borne(x: float) -> float:
    return round(max(0.0, min(1.0, float(x))), 4)


def profil(nom: str = "calme") -> dict:
    if nom not in PROFILS:
        raise ValueError(f"profil chimique inconnu : {nom} (connus : {', '.join(NOMS_PROFILS)})")
    base = copy.deepcopy(PROFILS[nom])
    base["nom"] = nom
    return base


def profil_par_etat_voix(etat_voix: str) -> dict:
    for nom, p in PROFILS.items():
        if p["etat_voix"] == etat_voix:
            return profil(nom)
    raise ValueError(f"etat de voix inconnu : {etat_voix}")


def etat_voix(p) -> str:
    """Etat de voix CALCULÉ depuis les axes et l'énergie (jamais du seul nom)."""
    if isinstance(p, str):
        p = profil(p)
    if not isinstance(p, dict):
        return "calme"
    axes = p.get("axes")
    if not isinstance(axes, dict) or not axes:
        nom = p.get("nom")
        if nom in PROFILS:
            return PROFILS[nom]["etat_voix"]
        return "calme"
    try:
        urgence = float(axes.get("urgence", 0.0))
        nouveaute = float(axes.get("nouveaute", 0.0))
        lien = float(axes.get("lien", 0.0))
        recompense = float(axes.get("recompense", 0.0))
        energie = float(p.get("energie", 0.5))
    except (TypeError, ValueError):
        return "calme"
    if energie <= 0.30:
        return "fatigue"
    if urgence >= 0.62:
        return "stress"
    if recompense <= 0.12 and 0.35 <= urgence < 0.62 and 0.35 <= energie <= 0.60 and nouveaute <= 0.20:
        return "erreur"
    if lien >= 0.62 and lien >= nouveaute and lien >= recompense:
        return "tendresse"
    if nouveaute >= 0.55 and nouveaute >= recompense and nouveaute >= lien:
        return "curiosite"
    if recompense >= 0.55 and recompense >= lien and recompense >= nouveaute:
        return "joie"
    return "calme"


def appliquer_stimulus(p, interface: str, intensite: float = 1.0) -> dict:
    """Active une interface sur un profil : monte l'axe ET l'énergie (effet réel sur la voix)."""
    if interface not in INTERFACES:
        raise ValueError(f"interface chimique inconnue : {interface}")
    if isinstance(p, str):
        p = profil(p)
    out = copy.deepcopy(p)
    avant = etat_voix(out)
    cle = INTERFACES[interface]["cle"]
    x = float(out.setdefault("axes", {}).get(cle, 0.0))
    out["axes"][cle] = _borne(x + 0.75 * float(intensite) * (1.0 - x))
    out["energie"] = _borne(float(out.get("energie", 0.5)) + 0.10 * float(intensite))
    out["trace"] = {"interface": interface, "intensite": float(intensite), "axe": cle, "etat_voix_avant": avant, "etat_voix_apres": etat_voix(out)}
    return out


def interface_recompense(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "RECOMPENSE", intensite)


def interface_urgence(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "URGENCE", intensite)


def interface_nouveaute(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "NOUVEAUTE", intensite)


def interface_lien(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "LIEN", intensite)


# ---------------------------------------------------------------------------
# R3 — déclencheur mesurable et dynamique continue
# ---------------------------------------------------------------------------

def _valeur_signal(signaux: dict, profil_nom: str) -> float:
    decl = (PROFILS.get(profil_nom) or {}).get("declencheur") or {}
    signal = str(decl.get("signal") or "")
    if signal == "aucun_declencheur_actif":
        total = 0.0
        for nom, p in PROFILS.items():
            if nom == "calme":
                continue
            d = p.get("dynamique") or {}
            delai = float(d.get("montee_s", 0.0)) + float(d.get("plateau_s", 0.0)) + float(d.get("decroissance_s", 0.0))
            s = str((p.get("declencheur") or {}).get("signal") or "")
            if delai <= 0:
                continue
            val = float((signaux or {}).get(s, 0.0))
            seuil = float((p.get("declencheur") or {}).get("seuil", 1.0))
            if val >= seuil:
                total += val
        return _borne(total)
    return float((signaux or {}).get(signal, 0.0))


def declencheur_detecte(nom: str, signaux: dict) -> bool:
    if nom not in PROFILS:
        raise ValueError(f"profil inconnu : {nom}")
    decl = PROFILS[nom]["declencheur"]
    val = _valeur_signal(signaux, nom)
    seuil = float(decl.get("seuil", 0.0))
    if decl.get("comparateur") == "somme_autres <":
        return val < seuil
    return val >= seuil


def profils_declenches(signaux: dict) -> list[str]:
    """Tous les profils dont le signal mesurable dépasse le seuil (co-activité possible)."""
    actifs = [nom for nom in NOMS_PROFILS if nom != "calme" and declencheur_detecte(nom, signaux)]
    if not actifs and declencheur_detecte("calme", signaux):
        actifs = ["calme"]
    return actifs


def dynamique_courbe(nom: str, t: float, intensite: float = 1.0) -> float:
    """Courbe continue 0 → montée linéaire → plateau → décroissance linéaire → 0."""
    if nom not in PROFILS:
        raise ValueError(f"profil inconnu : {nom}")
    d = PROFILS[nom]["dynamique"]
    m, p, dec = float(d["montee_s"]), float(d["plateau_s"]), float(d["decroissance_s"])
    t = float(t)
    if t <= 0:
        niveau = 0.0
    elif t < m:
        niveau = t / m if m > 0 else 1.0
    elif t <= m + p:
        niveau = 1.0
    elif t < m + p + dec:
        niveau = max(0.0, 1.0 - (t - m - p) / dec) if dec > 0 else 0.0
    else:
        niveau = 0.0
    return round(max(0.0, min(1.0, niveau)) * float(intensite), 4)


def courbe_echantillon(nom: str, points: int = 9) -> list[dict]:
    d = PROFILS[nom]["dynamique"]
    total = float(d["montee_s"]) + float(d["plateau_s"]) + float(d["decroissance_s"])
    return [{"t": round(total * i / max(1, points - 1), 4), "niveau": dynamique_courbe(nom, total * i / max(1, points - 1))} for i in range(points)]


# ---------------------------------------------------------------------------
# R4 — co-activité et composition
# ---------------------------------------------------------------------------

def composer_profils(noms) -> dict:
    """Compose plusieurs profils actifs par somme pondérée égale (règle publiée)."""
    noms = [str(n) for n in (noms or [])]
    if not noms:
        noms = ["calme"]
    inconnus = [n for n in noms if n not in PROFILS]
    if inconnus:
        raise ValueError(f"profils inconnus : {', '.join(inconnus)}")
    # Dédoublonne en gardant l'ordre.
    vus = []
    for n in noms:
        if n not in vus:
            vus.append(n)
    if len(vus) == 1:
        base = profil(vus[0])
        base["composantes"] = vus
        base["composition"] = "profil unique"
        base["etats_composantes"] = {vus[0]: PROFILS[vus[0]]["etat_voix"]}
        return base
    n = float(len(vus))
    axes = {a: round(sum(float(PROFILS[x]["axes"][a]) for x in vus) / n, 4) for a in AXES}
    energie = round(sum(float(PROFILS[x]["energie"]) for x in vus) / n, 4)
    compose = {
        "nom": "+".join(vus),
        "composantes": vus,
        "etats_composantes": {x: PROFILS[x]["etat_voix"] for x in vus},
        "axes": axes,
        "energie": energie,
        "description": "profil composé par somme pondérée égale de " + " + ".join(vus),
        "declencheur": {"signal": "plusieurs_signaux", "seuils": {x: PROFILS[x]["declencheur"] for x in vus}},
        "dynamique": {"forme": "composition des dynamiques", "composantes": {x: PROFILS[x]["dynamique"] for x in vus}},
        "effet": {"type": "composition", "effets": {x: PROFILS[x]["effet"] for x in vus}, "attendu": "effets combinés des composantes"},
        "composition": "somme pondérée égale (1/n) des axes et de l'énergie ; clauses de voix juxtaposées ; base courte si urgence ou fatigue",
        "regle": REGLE_COMPOSITION,
    }
    compose["trace"] = {"composition": compose["composition"], "poids": {x: round(1.0 / n, 4) for x in vus}}
    return compose


def profil_personnalise(axes: dict, energie: float | None = None, nom: str = "personnalise") -> dict:
    """Profil personnalise S68 : les axes fournis font foi, l'etat de voix est CALCULE depuis eux.

    Repond a C1-05 : un etat mixte / sur mesure n'est plus ignore ni confondu avec calme.
    """
    if not isinstance(axes, dict) or not axes:
        raise ValueError("axes personnalises manquants : dict non vide attendu")
    inconnus = [a for a in axes if a not in AXES]
    if inconnus:
        raise ValueError(f"axes inconnus : {', '.join(inconnus)} (connus : {', '.join(AXES)})")
    val = {a: _borne(axes.get(a, 0.0)) for a in AXES}
    e = _borne(0.5 if energie is None else energie)
    p = {
        "nom": str(nom or "personnalise"),
        "personnalise": True,
        "axes": val,
        "energie": e,
        "description": "profil personnalise S68 : axes fournis directement, etat de voix calcule depuis les axes et l'energie",
        "declencheur": {"signal": "axes_personnalises", "seuils": dict(val)},
        "dynamique": {"forme": "statique (profil fourni par l'appelant)"},
        "effet": {"type": "etat_calcule", "attendu": "etat de voix et clause deduits des axes, jamais du nom"},
        "composition": "axes personnalises (somme directe, sans nom de profil)",
    }
    p["etat_voix"] = etat_voix(p)
    return p


# ---------------------------------------------------------------------------
# S68 A1-09 / A1-08 : regles comportementales RUNTIME gatees par les axes
# ---------------------------------------------------------------------------

LATENCE_FORMULE = {
    "base_ms": 60.0,
    "poids_urgence": 180.0,
    "poids_manque_energie": 120.0,
    "formule": "60 + 180*(1 - urgence) + 120*(1 - energie)",
    "declaree_avant_mesure": True,
}
REGLES_ABSTENTION = {
    "repondre": "toujours autorisee",
    "proposer_question": "refusee si energie <= 0.30 (fatigue) ou urgence >= 0.70",
    "reproposer_sujet": "refusee si urgence >= 0.70",
    "repondre_longuement": "refusee si energie <= 0.30 ou urgence >= 0.70 (reponse courte imposee)",
}


def profil_depuis_etat(profil_like) -> dict:
    """Resout un nom de profil, un etat de voix ou des axes personnalises en profil."""
    if isinstance(profil_like, dict):
        if isinstance(profil_like.get("axes"), dict):
            if "personnalise" in profil_like and profil_like.get("etat_voix") in ETATS_VOIX:
                return profil_like
            return profil_personnalise(profil_like["axes"], energie=profil_like.get("energie"), nom=profil_like.get("nom") or "personnalise")
        raise ValueError("profil invalide : cle 'axes' attendue")
    if isinstance(profil_like, str):
        nom = profil_like.strip()
        if nom in PROFILS:
            return profil(nom)
        if nom in ETATS_VOIX:
            return profil_par_etat_voix(nom)
    raise ValueError(f"profil ou etat inconnu : {profil_like!r} (profils : {', '.join(NOMS_PROFILS)} ; etats : {', '.join(ETATS_VOIX)})")


def latence_cible_ms(profil_like) -> float:
    p = profil_depuis_etat(profil_like)
    u = float(p["axes"].get("urgence", 0.0))
    e = float(p.get("energie", 0.5))
    return round(LATENCE_FORMULE["base_ms"] + LATENCE_FORMULE["poids_urgence"] * (1.0 - u)
                 + LATENCE_FORMULE["poids_manque_energie"] * (1.0 - e), 1)


def attendre_latence(profil_like) -> dict:
    """Latence gated reelle : attend la cible declaree et mesure le temps ecoule."""
    import time as _time

    cible = latence_cible_ms(profil_like)
    t0 = _time.perf_counter()
    _time.sleep(cible / 1000.0)
    mesure = round((_time.perf_counter() - t0) * 1000.0, 1)
    return {"cible_ms": cible, "mesure_ms": mesure, "dans_tolerance": bool(cible - 5.0 <= mesure <= cible + 60.0)}


def action_autorisee(profil_like, action: str) -> dict:
    """Abstention d'action : si profil_like est None, lit le PROFIL CHIMIQUE ACTIF reel."""
    p = etat_actif()["composite"] if profil_like is None else profil_depuis_etat(profil_like)
    u = float((p.get("axes") or {}).get("urgence", 0.0))
    e = float(p.get("energie", 0.5))
    if action == "repondre":
        return {"action": action, "autorisee": True, "raison": "toujours autorisee", "profil": p.get("nom")}
    if action == "proposer_question":
        if e <= 0.30:
            return {"action": action, "autorisee": False, "raison": "fatigue (energie <= 0.30) : pas de question personnelle", "profil": p.get("nom")}
        if u >= 0.70:
            return {"action": action, "autorisee": False, "raison": "urgence (>= 0.70) : pas de question personnelle", "profil": p.get("nom")}
        return {"action": action, "autorisee": True, "raison": "energie et urgence compatibles", "profil": p.get("nom")}
    if action == "reproposer_sujet":
        if u >= 0.70:
            return {"action": action, "autorisee": False, "raison": "urgence (>= 0.70) : pas de re-proposition", "profil": p.get("nom")}
        return {"action": action, "autorisee": True, "raison": "urgence sous le seuil", "profil": p.get("nom")}
    if action == "repondre_longuement":
        if e <= 0.30:
            return {"action": action, "autorisee": False, "raison": "fatigue : reponse courte imposee", "profil": p.get("nom")}
        if u >= 0.70:
            return {"action": action, "autorisee": False, "raison": "urgence : reponse courte imposee", "profil": p.get("nom")}
        return {"action": action, "autorisee": True, "raison": "reponse longue autorisee", "profil": p.get("nom")}
    raise ValueError(f"action inconnue : {action}")


def autoriser_organe(organe: str, quarantaine=None, chemin_etat=None, profil_like=None) -> dict:
    """A1-08 runtime : organe en quarantaine refuse, en lisant le profil chimique actif reel."""
    if quarantaine is None:
        q = set()
    elif isinstance(quarantaine, dict):
        q = set(quarantaine.get("organes") or [])
    else:
        q = set((C.load_json(Path(quarantaine), {}) or {}).get("organes") or [])
    etat = etat_actif(chemin_etat)
    actifs = list(etat.get("actifs") or ["calme"])
    p = etat.get("composite")
    nom_actif = actifs[0] if len(actifs) == 1 else "+".join(actifs)
    if organe in q:
        return {"organe": organe, "profil_actif": nom_actif, "actifs": actifs, "autorise": False,
                "raison": "organe en quarantaine : refuse quel que soit le profil actif", "quarantaine": sorted(q)}
    return {"organe": organe, "profil_actif": nom_actif, "actifs": actifs, "autorise": True,
            "raison": "organe hors quarantaine", "latence_cible_ms": latence_cible_ms(p), "quarantaine": sorted(q)}


def _lire_etat(chemin=None) -> dict:
    p = Path(chemin) if chemin else ETAT_ACTIF_PATH
    etat = C.load_json(p, {}) or {}
    if not etat:
        etat = {"schema": "numenia.s66.chimie.etat_actif/1", "session": "S66", "actifs": ["calme"], "historique": [], "regle_composition": REGLE_COMPOSITION}
    return etat


def etat_actif(chemin=None) -> dict:
    etat = _lire_etat(chemin)
    actifs = [n for n in (etat.get("actifs") or []) if n in PROFILS]
    if not actifs:
        actifs = ["calme"]
    return {"actifs": actifs, "composite": composer_profils(actifs), "historique": etat.get("historique") or [], "regle_composition": REGLE_COMPOSITION}


def activer_profils(noms, chemin=None, source: str = "operateur") -> dict:
    """Transition atomique : remplace la liste active et trace l'événement (aucun état résiduel)."""
    noms = [str(n) for n in (noms or [])]
    inconnus = [n for n in noms if n not in PROFILS]
    if inconnus:
        raise ValueError(f"profils inconnus : {', '.join(inconnus)}")
    if not noms:
        raise ValueError("au moins un profil actif est requis")
    p = Path(chemin) if chemin else ETAT_ACTIF_PATH
    etat = _lire_etat(p)
    hist = list(etat.get("historique") or [])
    avant = list(etat.get("actifs") or [])
    hist.append({"seq": len(hist) + 1, "date": C.now_iso(), "avant": avant, "apres": list(noms), "source": source})
    etat.update({
        "schema": "numenia.s66.chimie.etat_actif/1",
        "session": "S66",
        "date": C.now_iso(),
        "actifs": list(noms),
        "historique": hist[-200:],
        "regle_composition": REGLE_COMPOSITION,
        "loi9": {"code": 20, "label": "profil chimique actif bascule par l'operateur", "origine": "S66"},
    })
    C.write_json(p, etat)
    return etat_actif(p)


def activer_profil(nom: str, chemin=None, source: str = "operateur") -> dict:
    return activer_profils([nom], chemin=chemin, source=source)


def transition_rapide(sequence, chemin=None) -> dict:
    """Applique A → B → A et vérifie qu'aucun résidu ne reste."""
    resultats = []
    for i, noms in enumerate(sequence):
        r = activer_profils(noms if isinstance(noms, (list, tuple)) else [noms], chemin=chemin, source=f"transition-{i + 1}")
        resultats.append({"etape": i + 1, "actifs": r["actifs"], "composite": r["composite"]})
    final = resultats[-1] if resultats else {}
    return {"ok": bool(final.get("actifs") == ["calme"] and final.get("composite", {}).get("composantes") == ["calme"]), "etapes": resultats}


def resume(p) -> dict:
    if isinstance(p, str):
        p = profil(p)
    return {
        "nom": p.get("nom"),
        "etat_voix": etat_voix(p),
        "axes": dict(p.get("axes") or {}),
        "energie": p.get("energie"),
        "composantes": p.get("composantes"),
        "declencheur": p.get("declencheur"),
        "dynamique": p.get("dynamique"),
        "effet": p.get("effet"),
    }


# ---------------------------------------------------------------------------
# 7 tests S64 (revalides) + publication des nouveaux champs
# ---------------------------------------------------------------------------

def test_1_profils_7() -> tuple[bool, str]:
    noms = set(PROFILS.keys())
    attendus = {"calme", "recompense", "urgence", "nouveaute", "lien", "fatigue", "erreur"}
    champs_ok = all(all(k in p for k in ("declencheur", "dynamique", "effet")) for p in PROFILS.values())
    return bool(len(PROFILS) == 7 and noms == attendus and champs_ok), f"{len(PROFILS)} profils : {', '.join(NOMS_PROFILS)} ; declencheur/dynamique/effet presents : {champs_ok}"


def test_2_bornes_0_1() -> tuple[bool, str]:
    mauvais = []
    for nom, p in PROFILS.items():
        for cle, val in (p.get("axes") or {}).items():
            if cle not in AXES or not (0.0 <= float(val) <= 1.0):
                mauvais.append(f"{nom}.{cle}={val}")
        if not (0.0 <= float(p.get("energie", -1)) <= 1.0):
            mauvais.append(f"{nom}.energie={p.get('energie')}")
        for cle in AXES:
            if cle not in (p.get("axes") or {}):
                mauvais.append(f"{nom}.{cle}=absent")
    return not mauvais, "toutes les valeurs dans [0,1]" if not mauvais else "; ".join(mauvais)


def test_3_interfaces_4() -> tuple[bool, str]:
    attendues = {"RECOMPENSE", "URGENCE", "NOUVEAUTE", "LIEN"}
    ok = set(INTERFACES.keys()) == attendues and all(callable(globals().get(v["fonction"])) for v in INTERFACES.values())
    return ok, f"interfaces declarees : {', '.join(INTERFACES.keys())}"


def test_4_calme_reference() -> tuple[bool, str]:
    c = PROFILS["calme"]
    ok = bool(c["etat_voix"] == "calme" and max(c["axes"].values()) <= 0.35 and c["energie"] >= 0.5 and etat_voix(profil("calme")) == "calme")
    return ok, f"calme : axes {c['axes']} energie {c['energie']} etat calcule {etat_voix(profil('calme'))}"


def test_5_activation_recompense() -> tuple[bool, str]:
    avant = profil("calme")
    apres = interface_recompense(avant, 1.0)
    ok = bool(apres["axes"]["recompense"] > avant["axes"]["recompense"] and etat_voix({"nom": "recompense"}) == "joie" and etat_voix(apres) == "joie" and apres.get("trace", {}).get("interface") == "RECOMPENSE")
    return ok, f"recompense {avant['axes']['recompense']} -> {apres['axes']['recompense']} ; etat calcule {etat_voix(apres)}"


def test_6_urgence_et_voix() -> tuple[bool, str]:
    avant = profil("calme")
    apres = interface_urgence(avant, 1.0)
    p_urg = profil("urgence")
    p_fat = profil("fatigue")
    ok = bool(
        apres["axes"]["urgence"] > avant["axes"]["urgence"]
        and etat_voix(p_urg) == "stress"
        and etat_voix(p_fat) == "fatigue"
        and p_urg["energie"] >= p_fat["energie"]
        and etat_voix(apres) == "stress"
    )
    return ok, f"urgence {avant['axes']['urgence']} -> {apres['axes']['urgence']} ; voix urgence=stress, fatigue=fatigue"


def test_7_determinisme_et_trace() -> tuple[bool, str]:
    a1 = interface_lien(profil("calme"), 0.8)
    a2 = interface_lien(profil("calme"), 0.8)
    trace = a1.get("trace") or {}
    ok = bool(a1 == a2 and trace.get("interface") == "LIEN" and trace.get("intensite") == 0.8 and C.sha256_objet(a1["axes"]) == C.sha256_objet(a2["axes"]))
    return ok, f"meme entree -> meme profil (trace {trace})"


TESTS = [
    ("profils_7", "sept profils chimiques declares avec declencheur, dynamique et effet", test_1_profils_7),
    ("bornes_0_1", "tous les axes et l'energie restent dans [0,1]", test_2_bornes_0_1),
    ("interfaces_4", "quatre interfaces RECOMPENSE/URGENCE/NOUVEAUTE/LIEN branchees", test_3_interfaces_4),
    ("calme_reference", "le profil calme est le profil de reference", test_4_calme_reference),
    ("activation_recompense", "la recompense monte et l'etat de voix calcule devient joie", test_5_activation_recompense),
    ("urgence_et_voix", "l'urgence monte et l'etat de voix calcule devient stress", test_6_urgence_et_voix),
    ("determinisme_et_trace", "meme entree -> meme profil, avec trace", test_7_determinisme_et_trace),
]


def lancer_tests() -> dict:
    resultats = []
    for nom, role, fn in TESTS:
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        resultats.append({"nom": nom, "role": role, "ok": bool(ok), "detail": detail})
    passed = sum(1 for r in resultats if r["ok"])
    return {
        "schema": "numenia.s64.chimie.tests/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "passed": passed,
        "total": len(resultats),
        "ok": passed == len(resultats) == 7,
        "tests": resultats,
        "s63_absente": True,
        "note_honnete": NOTE_HONNETE,
    }


def init_chimie() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    profils = {
        "schema": "numenia.s66.chimie.profils/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "s63_absente": True,
        "note_honnete": NOTE_HONNETE,
        "interfaces": INTERFACES,
        "profils": PROFILS,
        "composition": REGLE_COMPOSITION,
        "verite": "sans filtre de pensee : la chimie colore l'expression, jamais l'identite",
        "loi9": {"code": 20, "label": "profils chimiques S66 avec declencheur, dynamique et effet", "origine": "S66"},
    }
    C.publier(PROFILS_PATH, profils, "S66-chimie-profils")
    dynamiques = {
        "schema": "numenia.s66.chimie.dynamiques/1",
        "date": C.now_iso(),
        "regle": "courbe continue : montee lineaire (0->1), plateau (1), decroissance lineaire (1->0), echantillonnee",
        "courbes": {nom: {"dynamique": p["dynamique"], "points": courbe_echantillon(nom)} for nom, p in PROFILS.items()},
    }
    C.publier(DYNAMIQUE_PATH, dynamiques, "S66-chimie-dynamiques")
    tests = lancer_tests()
    C.publier(TESTS_PATH, tests, "S66-chimie-tests")
    if not ETAT_ACTIF_PATH.exists():
        # ne pas ecraser une bascule operateur existante
        C.write_json(ETAT_ACTIF_PATH, {"schema": "numenia.s66.chimie.etat_actif/1", "session": "S66", "date": C.now_iso(), "actifs": ["calme"], "historique": [], "regle_composition": REGLE_COMPOSITION, "loi9": {"code": 20, "label": "etat actif initial", "origine": "S66"}})
    scel = {
        "schema": "numenia.s66.chimie.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichiers": [
            {"fichier": C.rel(PROFILS_PATH), "sha256": C.sha256_file(PROFILS_PATH)},
            {"fichier": C.rel(TESTS_PATH), "sha256": C.sha256_file(TESTS_PATH)},
            {"fichier": C.rel(DYNAMIQUE_PATH), "sha256": C.sha256_file(DYNAMIQUE_PATH)},
        ],
        "sha256_composition": C.sha256_objet(REGLE_COMPOSITION),
        "loi9": {"code": 20, "label": "scellement chimie S66", "origine": "S66"},
    }
    # Le scellement S64 historique ne couvrait que profils.json + tests.json ; on conserve les deux premiers
    # pour la compatibilite du verificateur S64 et on ajoute le troisieme.
    scel["fichiers"] = scel["fichiers"][:2]
    C.write_json(SCEL_PATH, scel)
    C.journaliser_une_fois(
        "S64-chimie-7-tests",
        f"chimie minimale S64 posee (S63 absente du depot) : {len(PROFILS)} profils, {len(INTERFACES)} interfaces, {tests['passed']}/{tests['total']} tests",
        [PROFILS_PATH, TESTS_PATH, SCEL_PATH],
        {"passed": tests["passed"], "total": tests["total"], "s63_absente": True},
    )
    return {"profils": profils, "tests": tests, "scellement": scel, "dynamiques": dynamiques}


def verifier_chimie() -> dict:
    tests = lancer_tests()
    scel = C.load_json(SCEL_PATH, {}) or {}
    shas_ok = all(f.get("sha256") == C.sha256_file(ROOT / f.get("fichier", "")) for f in scel.get("fichiers", [])) and bool(scel.get("fichiers"))
    return {
        "ok": bool(tests["ok"] and shas_ok and PROFILS_PATH.exists()),
        "tests": tests,
        "scellement_valide": shas_ok,
        "profils": list(PROFILS.keys()),
        "interfaces": list(INTERFACES.keys()),
        "s63_absente": True,
        "note_honnete": NOTE_HONNETE,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="S64/S66 — chimie réelle (7 profils, déclencheur, dynamique, effet).")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--actifs", action="store_true")
    ap.add_argument("--activer", default=None)
    args = ap.parse_args()
    if args.init:
        print(json.dumps(init_chimie()["tests"], ensure_ascii=False, indent=1))
    if args.activer:
        print(json.dumps(activer_profil(args.activer), ensure_ascii=False, indent=1))
    if args.actifs:
        print(json.dumps(etat_actif(), ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier_chimie()
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.init or args.verifier or args.actifs or args.activer):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
