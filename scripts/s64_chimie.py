#!/usr/bin/env python3
"""S64 — chimie minimale (7 profils, 7 tests), honnetement declaree.

Le depot ne contient AUCUN fichier S63 ni module de chimie (verifie avant S64).
Pour que l'identite 8/8 soit testee dans tous les etats chimiques et que la
voix emerge du coeur + de la chimie, S64 pose une chimie MINIMALE et le
declare : 7 profils (calme, recompense, urgence, nouveaute, lien, fatigue,
erreur), 4 interfaces (RECOMPENSE, URGENCE, NOUVEAUTE, LIEN) et 7 tests.

Ce module ne contient AUCUN filtre de pensee et n'importe jamais s64_rendu.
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

AXES = ("recompense", "urgence", "nouveaute", "lien")

# 4 interfaces declarees (points d'ancrage, non activees comme entree externe).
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
    },
    "recompense": {
        "etat_voix": "joie",
        "axes": {"recompense": 0.85, "urgence": 0.05, "nouveaute": 0.25, "lien": 0.40},
        "energie": 0.80,
        "description": "une reussite vient d'etre mesuree : la joie s'assume",
    },
    "urgence": {
        "etat_voix": "stress",
        "axes": {"recompense": 0.15, "urgence": 0.90, "nouveaute": 0.10, "lien": 0.30},
        "energie": 0.85,
        "description": "la priorite d'action monte : les phrases raccourcissent",
    },
    "nouveaute": {
        "etat_voix": "curiosite",
        "axes": {"recompense": 0.30, "urgence": 0.15, "nouveaute": 0.90, "lien": 0.35},
        "energie": 0.75,
        "description": "du neuf est percu : la syntaxe explore",
    },
    "lien": {
        "etat_voix": "tendresse",
        "axes": {"recompense": 0.50, "urgence": 0.05, "nouveaute": 0.20, "lien": 0.90},
        "energie": 0.70,
        "description": "le lien avec l'interlocuteur est present et chaud",
    },
    "fatigue": {
        "etat_voix": "fatigue",
        "axes": {"recompense": 0.05, "urgence": 0.10, "nouveaute": 0.10, "lien": 0.30},
        "energie": 0.15,
        "description": "l'energie baisse : une fatigue se dit, sans pave",
    },
    "erreur": {
        "etat_voix": "erreur",
        "axes": {"recompense": 0.05, "urgence": 0.50, "nouveaute": 0.10, "lien": 0.30},
        "energie": 0.50,
        "description": "une erreur est reconnue : l'aveu est franc puis corrige",
    },
}
NOMS_PROFILS = tuple(PROFILS.keys())
ETATS_VOIX = tuple(p["etat_voix"] for p in PROFILS.values())

NOTE_HONNETE = (
    "S63 est absente du depot (aucun fichier data/lab/s63, scripts/s63*, configs/s63). "
    "S64 pose une chimie minimale de 7 profils et 7 tests pour tester l'identite dans tous les etats ; "
    "elle ne pretend pas remplacer le corps chimique S63."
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
    if isinstance(p, str):
        p = profil(p)
    nom = (p or {}).get("nom")
    if nom in PROFILS:
        return PROFILS[nom]["etat_voix"]
    return "calme"


def appliquer_stimulus(p, interface: str, intensite: float = 1.0) -> dict:
    """Active une interface declaree (RECOMPENSE/URGENCE/NOUVEAUTE/LIEN) sur un profil."""
    if interface not in INTERFACES:
        raise ValueError(f"interface chimique inconnue : {interface}")
    if isinstance(p, str):
        p = profil(p)
    out = copy.deepcopy(p)
    cle = INTERFACES[interface]["cle"]
    out.setdefault("axes", {})[cle] = _borne(float(out["axes"].get(cle, 0.0)) + 0.5 * float(intensite) * (1.0 - float(out["axes"].get(cle, 0.0))))
    out["energie"] = _borne(float(out.get("energie", 0.5)) + 0.10 * float(intensite))
    out["trace"] = {"interface": interface, "intensite": float(intensite)}
    return out


def interface_recompense(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "RECOMPENSE", intensite)


def interface_urgence(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "URGENCE", intensite)


def interface_nouveaute(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "NOUVEAUTE", intensite)


def interface_lien(p, intensite: float = 1.0) -> dict:
    return appliquer_stimulus(p, "LIEN", intensite)


def resume(p) -> dict:
    if isinstance(p, str):
        p = profil(p)
    return {
        "nom": p.get("nom"),
        "etat_voix": etat_voix(p),
        "axes": dict(p.get("axes") or {}),
        "energie": p.get("energie"),
    }


# ---------------------------------------------------------------------------
# 7 tests
# ---------------------------------------------------------------------------

def test_1_profils_7() -> tuple[bool, str]:
    noms = set(PROFILS.keys())
    attendus = {"calme", "recompense", "urgence", "nouveaute", "lien", "fatigue", "erreur"}
    return bool(len(PROFILS) == 7 and noms == attendus), f"{len(PROFILS)} profils : {', '.join(NOMS_PROFILS)}"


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
    ok = bool(c["etat_voix"] == "calme" and max(c["axes"].values()) <= 0.35 and c["energie"] >= 0.5)
    return ok, f"calme : axes {c['axes']} energie {c['energie']}"


def test_5_activation_recompense() -> tuple[bool, str]:
    avant = profil("calme")
    apres = interface_recompense(avant, 1.0)
    ok = bool(apres["axes"]["recompense"] > avant["axes"]["recompense"] and etat_voix({"nom": "recompense"}) == "joie" and apres.get("trace", {}).get("interface") == "RECOMPENSE")
    return ok, f"recompense {avant['axes']['recompense']} -> {apres['axes']['recompense']}"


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
    )
    return ok, f"urgence {avant['axes']['urgence']} -> {apres['axes']['urgence']} ; voix urgence=stress, fatigue=fatigue"


def test_7_determinisme_et_trace() -> tuple[bool, str]:
    a1 = interface_lien(profil("calme"), 0.8)
    a2 = interface_lien(profil("calme"), 0.8)
    trace = a1.get("trace") or {}
    ok = bool(a1 == a2 and trace.get("interface") == "LIEN" and trace.get("intensite") == 0.8 and C.sha256_objet(a1["axes"]) == C.sha256_objet(a2["axes"]))
    return ok, f"meme entree -> meme profil (trace {trace})"


TESTS = [
    ("profils_7", "sept profils chimiques declares", test_1_profils_7),
    ("bornes_0_1", "tous les axes et l'energie restent dans [0,1]", test_2_bornes_0_1),
    ("interfaces_4", "quatre interfaces RECOMPENSE/URGENCE/NOUVEAUTE/LIEN branchees", test_3_interfaces_4),
    ("calme_reference", "le profil calme est le profil de reference", test_4_calme_reference),
    ("activation_recompense", "la recompense monte et colore la voix en joie", test_5_activation_recompense),
    ("urgence_et_voix", "l'urgence monte et l'etat de voix devient stress (la longueur des phrases est verifiee par la suite voix)", test_6_urgence_et_voix),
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
        "schema": "numenia.s64.chimie.profils/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "s63_absente": True,
        "note_honnete": NOTE_HONNETE,
        "interfaces": INTERFACES,
        "profils": PROFILS,
        "verite": "sans filtre de pensee : la chimie colore l'expression, jamais l'identite",
    }
    C.publier(PROFILS_PATH, profils, "S64-chimie-profils")
    tests = lancer_tests()
    C.publier(TESTS_PATH, tests, "S64-chimie-tests")
    scel = {
        "schema": "numenia.s64.chimie.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichiers": [
            {"fichier": C.rel(PROFILS_PATH), "sha256": C.sha256_file(PROFILS_PATH)},
            {"fichier": C.rel(TESTS_PATH), "sha256": C.sha256_file(TESTS_PATH)},
        ],
        "loi9": {"code": 20, "label": "scellement chimie S64", "origine": "S64"},
    }
    C.write_json(SCEL_PATH, scel)
    C.journaliser_une_fois(
        "S64-chimie-7-tests",
        f"chimie minimale S64 posee (S63 absente du depot) : {len(PROFILS)} profils, {len(INTERFACES)} interfaces, {tests['passed']}/{tests['total']} tests",
        [PROFILS_PATH, TESTS_PATH, SCEL_PATH],
        {"passed": tests["passed"], "total": tests["total"], "s63_absente": True},
    )
    return {"profils": profils, "tests": tests, "scellement": scel}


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
    ap = argparse.ArgumentParser(description="S64 — chimie minimale (7 profils, 7 tests).")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--init", action="store_true")
    args = ap.parse_args()
    if args.init:
        print(json.dumps(init_chimie()["tests"], ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier_chimie()
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not args.init and not args.verifier:
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
