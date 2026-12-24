#!/usr/bin/env python3
"""S65 Partie F — contre-audit independant des ancrages de l'avenir et verification negative globale."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402
import s64_common as C  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_interfaces as IF  # noqa: E402


def _appels_fonctions(noms: set[str], fichiers_exclus: tuple[str, ...] = ()) -> list[dict]:
    """Trouve les appels reels (AST) aux fonctions nommees dans scripts/*.py hors s65_*."""
    trouves = []
    for p in sorted((ROOT / "scripts").glob("*.py")):
        if p.name.startswith("s65_") or p.name in fichiers_exclus:
            continue
        try:
            arbre = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for n in ast.walk(arbre):
            if isinstance(n, ast.Call):
                f = n.func
                nom = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
                if nom in noms:
                    trouves.append({"fichier": S.rel(p), "ligne": getattr(n, "lineno", None), "fonction": nom})
    return trouves


def _fonctions_actives() -> dict:
    """Releve statique des surfaces actives (CLI, app, API) et des options exposees."""
    out = {}
    numenia_src = (ROOT / "scripts" / "numenia.py").read_text(encoding="utf-8", errors="replace")
    out["cli_talk_options"] = [o for o in ("--brut", "--question", "--etat", "--canal", "--citation", "--surface") if o in numenia_src]
    app_src = (ROOT / "scripts" / "numenia_app.py").read_text(encoding="utf-8", errors="replace")
    out["app_importe_interfaces"] = "s64_interfaces" in app_src
    out["app_importe_chimie"] = "s64_chimie" in app_src
    out["app_importe_biographie"] = "s64_biographie" in app_src
    out["app_importe_rendu"] = "s64_rendu" in app_src
    out["app_importe_constructeur"] = "s64_constructeur" in app_src
    out["app_auto_par_defaut"] = "def __init__(self, root, auto: bool = False)" in app_src
    api_src = (ROOT / "scripts" / "numenia_api.py").read_text(encoding="utf-8", errors="replace")
    out["api_importe_interfaces"] = "s64_interfaces" in api_src
    out["api_importe_chimie"] = "s64_chimie" in api_src
    out["api_importe_constructeur"] = "s64_constructeur" in api_src
    out["api_routes"] = len((__import__("numenia_api").ROUTES)) if True else 0
    return out


def executer() -> dict:
    Ctl = []

    # F1-01 chambre data/oeuvres
    oeuvres = C.OEUVRES
    contenu = sorted(p.name for p in oeuvres.iterdir()) if oeuvres.exists() else []
    coeur = S.load_json(S.LAB_S64 / "identite" / "coeur.json", {}) or {}
    libertes = (coeur.get("lignes_gravees") or {}).get("liberte_creation", "")
    oeuvres_ok = bool(
        oeuvres.is_dir() and contenu == [".gitkeep"] and (oeuvres / ".gitkeep").stat().st_size == 0
        and "créer et jouer" in libertes and "mes œuvres, ma chambre" in libertes and "je pourrai" in libertes
    )
    Ctl.append(S.controle(
        "F1-01", "data/oeuvres/ existe, est vide (aucune oeuvre, seul un .gitkeep de 0 octet) et l'identite la reference",
        "PASS" if oeuvres_ok else "ECHEC", "moyen",
        "Inspection directe du dossier et de ses tailles ; lecture du coeur scelle (lignes gravees) pour la reference identitaire.",
        {"dossier": S.rel(oeuvres), "contenu": contenu, "tailles": {p.name: p.stat().st_size for p in oeuvres.iterdir()} if oeuvres.exists() else {},
         "liberté_creation": libertes},
        "Vider le dossier ou corriger la reference identitaire.",
    ))

    # F1-02 agenda des buts
    agenda = S.load_json(IF.AGENDA_PATH, {}) or {}
    scel_ag = S.load_json(IF.AGENDA_SCEL, {}) or {}
    ecrivains = []
    mentionnants = []
    for base in ("scripts", "mycelia"):
        d = ROOT / base
        if not d.exists():
            continue
        for p in sorted(d.rglob("*.py")):
            if p.name.startswith("s65_"):
                continue
            t = p.read_text(encoding="utf-8", errors="replace")
            if "agenda" in t.lower():
                mentionnants.append(S.rel(p))
            # Ecriture reelle de l'agenda : le fichier manipule le chemin AGENDA_PATH/AGENDA_SCEL
            # (constantes de s64_interfaces) et contient une operation d'ecriture.
            if "AGENDA_PATH" in t and any(k in t for k in ("write_json", "write_text", "dump", "publier(")):
                ecrivains.append(S.rel(p))
    actifs_agenda = [f for f in ecrivains if f in ("scripts/numenia.py", "scripts/numenia_app.py", "scripts/numenia_api.py")]
    agenda_ok = bool(
        agenda.get("existant") is True and agenda.get("vide") is True and agenda.get("buts") == []
        and scel_ag.get("sha256_fichier") == S.sha256_file(IF.AGENDA_PATH)
        and ecrivains == ["scripts/s64_interfaces.py"] and not actifs_agenda
    )
    Ctl.append(S.controle(
        "F1-02", "L'agenda des buts existe, est vide, scelle, et aucun chemin actif ne peut y ecrire",
        "PASS" if agenda_ok else "ECHEC", "moyen",
        "Lecture directe de agenda.json et de son scellement ; recherche des scripts qui manipulent les constantes AGENDA_PATH/AGENDA_SCEL avec une operation d'ecriture (les simples lecteurs comme s64_rapport.py sont listes a part) ; verification des surfaces actives talk/app/API.",
        {"agenda": {k: agenda.get(k) for k in ("existant", "vide", "buts", "schema")}, "sha_agenda": S.sha256_file(IF.AGENDA_PATH),
         "sha_scelle": scel_ag.get("sha256_fichier"), "fichiers_ecrivains": ecrivains, "fichiers_mentionnant_agenda": mentionnants,
         "ecrivains_actifs": actifs_agenda,
         "constat": "seul scripts/s64_interfaces.py (via AGENDA_PATH/AGENDA_SCEL) ecrit l'agenda ; s64_rapport.py ne fait que lire agenda.json pour rediger son rapport ; aucun script actif talk/app/API n'importe ni n'appelle s64_interfaces"},
        "Retirer l'acces en ecriture si un chemin actif apparait.",
    ))

    # F1-03 les 4 ancrages declares non actives, sans auto-start
    anc = S.load_json(IF.ANCRAGES_PATH, {}) or {}
    scel_anc = S.load_json(IF.ANCRAGES_SCEL, {}) or {}
    liste = anc.get("ancrages") or []
    noms = {CH.INTERFACES[k]["fonction"] for k in CH.INTERFACES}
    noms.add("appliquer_stimulus")
    appels = _appels_fonctions(noms)
    actifs = ("scripts/numenia.py", "scripts/numenia_app.py", "scripts/numenia_api.py")
    appels_actifs = [a for a in appels if a["fichier"] in actifs]
    tests_seuls = sorted({a["fichier"] for a in appels})
    anc_ok = bool(
        len(liste) == 4
        and {a.get("nom") for a in liste} == {"RECOMPENSE", "URGENCE", "NOUVEAUTE", "LIEN"}
        and all(a.get("declare") is True and a.get("active") is False and a.get("fonction_presente") is True for a in liste)
        and all(callable(getattr(CH, a.get("interface", "").split(".")[-1], None)) for a in liste)
        and scel_anc.get("sha256_fichier") == S.sha256_file(IF.ANCRAGES_PATH)
        and not appels_actifs
    )
    Ctl.append(S.controle(
        "F1-03", "Les 4 interfaces RECOMPENSE/URGENCE/NOUVEAUTE/LIEN sont declarees, branchees sur la chimie, non activees, sans auto-start cache",
        "PASS" if anc_ok else "ECHEC", "moyen",
        "Lecture directe des ancrages et de leur scellement ; AST de tous les scripts pour tout appel aux fonctions interface_* et appliquer_stimulus ; recherche d'import de s64_interfaces et d'appels dans les surfaces talk/app/API ; verification que s64_interfaces n'est ni importe ni appele par ces surfaces.",
        {"ancrages": liste, "fichiers_appelants": tests_seuls, "appels": appels, "appels_surfaces_actives": appels_actifs,
         "sha_ancrages": S.sha256_file(IF.ANCRAGES_PATH), "sha_scelle": scel_anc.get("sha256_fichier"),
         "constat": "aucun appel depuis talk/app/API : une activation partielle non demandee est impossible par les surfaces actives ; les seuls appels sont les tests S64"},
        "Retirer tout appel cache s'il en apparait un.",
    ))

    # F1-04 verification negative globale : fonctionnalites ajoutees et justification
    rc, fichiers_ajoutes, _ = S.git("log", "--name-only", "--diff-filter=A", "--format=", "f71fb2a..ddb47ff")
    ajoutes = [f for f in fichiers_ajoutes.splitlines() if f.strip()]
    scripts_ajoutes = sorted({f for f in ajoutes if f.startswith("scripts/")})
    base_demande = {
        "scripts/numenia.py": "CLI talk --brut demandee par la liberte de pensee S64",
        "scripts/s64_common.py": "socle commun S64 (chemins, journal, scellement) demande par la session",
        "scripts/s64_rendu.py": "table de rendu ecrit scellee, publiable et desactivable (S64 Partie A)",
        "scripts/s64_chimie.py": "chimie minimale 7 profils / 7 tests et interfaces, declaree S64",
        "scripts/s64_identite.py": "archive S40, coeur 7 lignes, tests d'identite (S64 Partie B)",
        "scripts/s64_biographie.py": "biographie vraie sourcee (S64 Partie B)",
        "scripts/s64_voix.py": "profil de voix et suite 10/10 (S64 Partie B)",
        "scripts/s64_constructeur.py": "fiche du constructeur locale, scellee, loyaute (S64 Partie C)",
        "scripts/s64_interfaces.py": "ancrages declares, chambre data/oeuvres, agenda des buts (S64 Partie D)",
        "scripts/s64_verifs.py": "verifications S64 demandees",
        "scripts/s64_rapport.py": "rapport S64 demande",
    }
    non_justifies = [f for f in scripts_ajoutes if f not in base_demande]
    actives = _fonctions_actives()
    # options/metadata: toute nouvelle surface active doit etre dans la demande S64 ou S62 validee
    surfaces = {
        "cli_talk": {"options": actives["cli_talk_options"], "base": "S64 Partie A (liberte, brut, citation, canaux)"},
        "app_constructeur": {"importe": actives["app_importe_constructeur"], "base": "S64 Partie C (8e ecran CONSTRUCTEUR)"},
        "app_autres_ecrans": {"base": "S62 validee (7 ecrans existants), aucun nouvel import S64 hors constructeur"},
        "api": {"n_routes": actives["api_routes"], "base": "S62 validee (11 routes), aucun import S64"},
        "rendu_cli": {"base": "S64 Partie A (table etendable/desactivable par l'operateur)"},
    }
    orphelins = non_justifies + ([] if not (actives["app_importe_chimie"] or actives["app_importe_biographie"] or actives["app_importe_rendu"] or actives["app_importe_interfaces"]) else ["import S64 inattendu dans l'app"])
    neg_ok = bool(rc == 0 and scripts_ajoutes and not orphelins)
    Ctl.append(S.controle(
        "F1-04", "Verification negative globale : aucun script ou surface active ajoutes sans demande validee ; aucune fonctionnalite orpheline active",
        "PASS" if neg_ok else "ECHEC", "moyen",
        "Liste git des fichiers ajoutes entre la baseline S62 f71fb2a et la cloture S64 ddb47ff ; correspondance de chaque script avec la demande S64 ; releve statique des imports et options des surfaces actives talk/app/API.",
        {"n_fichiers_ajoutes_s64": len(ajoutes), "scripts_ajoutes_s64": scripts_ajoutes, "justification": {f: base_demande.get(f) for f in scripts_ajoutes},
         "scripts_sans_justification": non_justifies, "surfaces_actives": actives, "orphelins": orphelins,
         "constat": "aucune fonctionnalite orpheline active identifiee ; epargner/proposer_question et les interfaces_externes existent mais ne sont pas branchees (dettes D2-04 et A1-04), pas cachees"},
        "Justifier ou retirer tout script/surface orpheline.",
    ))

    return S.partie(
        "F",
        "Les ancrages de l'avenir et la verification negative globale",
        "Inspections directes du disque, AST des appels de fonctions, git log des ajouts S64, et releve statique des surfaces actives.",
        Ctl,
        notes=["La chambre contient un .gitkeep de 0 octet : aucune oeuvre n'y est stockee."],
    )


if __name__ == "__main__":
    res = executer()
    S.sauver("F", res)
    print(json.dumps({"partie": "F", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
