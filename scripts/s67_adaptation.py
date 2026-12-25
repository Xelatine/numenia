#!/usr/bin/env python3
"""S67 Partie B2 — l'adaptation rapide (boucle echec -> analyse -> variation).

Quand une approche echoue 2 fois de suite dans une tache, Numenia change
DE STRATEGIE ELLE-MEME, sans session ni greffe :
  * elle choisit une variante (change de format : convention OUI/NON inversee) ;
  * ou elle demande un exemple et infere la nouvelle regle (espace de versions) ;
  * chaque echec marque la strategie « cout eleve » (dopamine B1), chaque
    reussite renforce la gagnante -> la 2e presentation de la meme perturbation
    est adaptee plus vite (essais et duree mesures).

MESURE : perturbation injectee (format inverse, puis regle du jeu changee) ->
nombre d'essais et duree reelle jusqu'au premier succes ; 2e presentation.
PREUVE « sans greffe » : hash du journal S62 et dossier greffe inchanges,
aucun cycle LoRA declenche.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as C  # noqa: E402
import s67_dopamine as D  # noqa: E402

LAB = C.LAB
DIR = LAB / "adaptation"
ETAT_PATH = DIR / "etat.json"
JOURNAL_PATH = DIR / "journal.jsonl"

SCHEMA = "numenia.s67.adaptation/1"
ECHECS_AVANT_VARIATION = 2

# Regles candidates (espace de versions) : nom -> fonction mot -> etiquette OUI/NON
REGLES = {
    "parite_paire": lambda m: "OUI" if len(m) % 2 == 0 else "NON",
    "parite_impaire": lambda m: "NON" if len(m) % 2 == 0 else "OUI",
    "contient_a": lambda m: "OUI" if "a" in m else "NON",
    "contient_e": lambda m: "OUI" if "e" in m else "NON",
    "longueur_ge_5": lambda m: "OUI" if len(m) >= 5 else "NON",
    "finit_voyelle": lambda m: "OUI" if m[-1] in "aeiouy" else "NON",
}
STRATEGIE_VERS_REGLE = {
    "directe": "parite_paire",
    "variante_format": "parite_impaire",
    "demande_exemple": None,
}
ORDRE_VARIANTES = ["variante_format", "demande_exemple", "directe"]


# ---------------------------------------------------------------------------
# Etat / journal
# ---------------------------------------------------------------------------

def _dirs(lab=None) -> dict:
    lab = Path(lab) if lab else LAB
    d = lab / "adaptation"
    return {"lab": lab, "dir": d, "etat": d / "etat.json", "journal": d / "journal.jsonl"}


def charger(lab=None) -> dict:
    p = _dirs(lab)
    etat = C.load_json(p["etat"], {}) or {}
    if not etat:
        etat = {"schema": SCHEMA, "session": C.SESSION, "date": C.now_iso(), "experiences": [], "essais": 0}
    etat.setdefault("experiences", [])
    return etat


def sauver(etat: dict, lab=None) -> None:
    p = _dirs(lab)
    etat["date"] = C.now_iso()
    C.write_json(p["etat"], etat)


def _journal(lab, evenement: dict) -> None:
    p = _dirs(lab)
    C.ajouter_jsonl(p["journal"], {"date": C.now_iso(), "session": C.SESSION, **evenement})


def _sid(situation: str, strategie: str) -> str:
    return f"{situation}|{strategie}"


# ---------------------------------------------------------------------------
# Moteur d'adaptation
# ---------------------------------------------------------------------------

def _partition_vers_espace():
    return {nom: fn for nom, fn in REGLES.items()}


def _executer_strategie(strategie: str, mot: str, regle_vraie: str, exemples=None) -> dict:
    """Execute une strategie ; retourne prediction, verite, issue mesuree."""
    verite = REGLES[regle_vraie](mot)
    prediction = None
    regle_inferee = None
    if strategie == "demande_exemple":
        # Demande UN exemple a la tache, puis infere la regle dans l'espace de versions.
        regle_inferee, prediction = _inferer_depuis_exemple(mot, verite, exemples or [])
    elif strategie in STRATEGIE_VERS_REGLE and STRATEGIE_VERS_REGLE[strategie]:
        prediction = REGLES[STRATEGIE_VERS_REGLE[strategie]](mot)
    else:
        prediction = "?"
    issue = "succes" if prediction == verite else "echec"
    return {"strategie": strategie, "mot": mot, "prediction": prediction, "verite": verite,
            "issue": issue, "regle_inferee": regle_inferee}


def _inferer_depuis_exemple(mot_exemple: str, etiquette_exemple: str, observations) -> tuple[str | None, str | None]:
    """Espace de versions : candidates compatibles avec les observations posterieures a la perturbation."""
    candidates = []
    for nom, fn in REGLES.items():
        if all(fn(m) == lab for m, lab in observations):
            if fn(mot_exemple) == etiquette_exemple:
                candidates.append(nom)
    if not candidates:
        return None, "?"
    regle = candidates[0]
    return regle, REGLES[regle](mot_exemple if not observations else mot_exemple)


def _inferer(strategie: str, mot: str, regle_vraie: str, observations, exemple=None) -> dict:
    """Version simplifiee : demande_exemple utilise l'exemple fourni par la tache."""
    verite = REGLES[regle_vraie](mot)
    if strategie == "demande_exemple":
        if exemple is None:
            return {"prediction": "?", "regle_inferee": None, "issue": "echec"}
        regle, _ = _inferer_depuis_exemple(exemple["mot"], exemple["etiquette"], observations)
        prediction = REGLES[regle](mot) if regle else "?"
        return {"prediction": prediction, "regle_inferee": regle, "issue": "succes" if prediction == verite else "echec", "exemple": exemple}
    regle = STRATEGIE_VERS_REGLE.get(strategie)
    prediction = REGLES[regle](mot) if regle else "?"
    return {"prediction": prediction, "regle_inferee": None, "issue": "succes" if prediction == verite else "echec"}


def _choisir_strategie_initiale(situation: str, strategies: list[str], lab) -> str:
    """Au depart : strategie la mieux classee par la dopamine si elle existe, sinon 'directe'."""
    try:
        c = D.choisir(situation, lab=lab)
        choix = c["choix"].split("|", 1)[1]
        if choix in strategies:
            return choix
    except Exception:
        pass
    return "directe"


def executer_experience(nom: str, situation: str, regle_vraie: str, mots_avant: list[tuple[str, str]], mots_apres: list[tuple[str, str]],
                        exemple: dict | None = None, lab=None, journaliser: bool = True) -> dict:
    """Execute une experience complete : phase normale, perturbation, adaptation autonome.

    mots_avant : [(mot, regle_avant)] pour etablir le comportement de reference.
    mots_apres : [(mot, regle_apres)] essayes apres la perturbation jusqu'au premier succes.
    """
    t_perturbation = None
    strategies = ["directe", "variante_format", "demande_exemple"]
    for s in strategies:
        D.enregistrer_strategie(situation, _sid(situation, s), f"strategie {s} pour {situation}", lab=lab)

    # Phase normale (reference) : la strategie directe reussit avant perturbation.
    avant = []
    for mot, regle_av in mots_avant:
        r = _inferer("directe", mot, regle_av, [])
        avant.append({"mot": mot, "regle": regle_av, **r})

    # Injection de la perturbation.
    t_perturbation = time.perf_counter()
    strategie_courante = _choisir_strategie_initiale(situation, strategies, lab)
    strategie_initiale = strategie_courante
    echecs_consecutifs = 0
    essais = []
    observations = []
    exemples_demandes = 0
    regle_inferee = None
    duree_ms = None
    variations = []
    for i, (mot, regle_ap) in enumerate(mots_apres):
        obs_pour_inference = observations
        ex = None
        if strategie_courante == "demande_exemple" and exemple is not None:
            ex = exemple
            exemples_demandes += 1
        r = _inferer(strategie_courante, mot, regle_ap, obs_pour_inference, exemple=ex)
        essai = {"n": i + 1, "strategie": strategie_courante, "mot": mot, "regle_vraie": regle_ap, **r}
        essais.append(essai)
        observations.append((mot, r["verite"] if "verite" in r else REGLES[regle_ap](mot)))
        _journal(lab, {"type": "essai", "situation": situation, "nom": nom, "essai": essai, "issue": r["issue"]})
        sid = _sid(situation, strategie_courante)
        if r["issue"] == "succes":
            ev = D.signaler_succes(sid, mesure=1.0, source=f"adaptation:{nom}", lab=lab)
            _journal(lab, {"type": "signal", "issue": "succes", "situation": situation, "strategie": strategie_courante, "poids_apres": ev["poids_apres"], "cout_eleve": ev["cout_eleve"]})
            duree_ms = round((time.perf_counter() - t_perturbation) * 1000.0, 3)
            if r.get("regle_inferee"):
                regle_inferee = r["regle_inferee"]
            break
        # Echec mesure : signal inverse leger (cout eleve), puis analyse.
        ev = D.signaler_echec(sid, mesure=1.0, source=f"adaptation:{nom}", lab=lab)
        _journal(lab, {"type": "signal", "issue": "echec", "situation": situation, "strategie": strategie_courante, "cout_eleve_apres": ev["cout_eleve_apres"], "poids_acces": ev["poids_acces"], "supprimee": False})
        echecs_consecutifs += 1
        if echecs_consecutifs >= ECHECS_AVANT_VARIATION:
            # Analyse : parmi les variantes, laquelle n'a pas encore echoue et reste compatible ?
            suivante = None
            for cand in ORDRE_VARIANTES:
                if cand == strategie_courante:
                    continue
                if any(e.get("strategie") == cand for e in essais):
                    continue
                if cand == "variante_format":
                    regle_cand = STRATEGIE_VERS_REGLE[cand]
                    if not any(e.get("strategie") == cand for e in essais):
                        suivante = cand
                elif cand == "demande_exemple":
                    suivante = cand
                elif cand == "directe":
                    suivante = cand
                if suivante:
                    break
            if suivante is None or suivante == strategie_courante:
                suivante = "demande_exemple"
            variations.append({"apres_echecs": echecs_consecutifs, "de": strategie_courante, "vers": suivante,
                               "raison": f"{ECHECS_AVANT_VARIATION} echecs consecutifs mesures -> changement de strategie autonome"})
            _journal(lab, {"type": "variation", "situation": situation, "nom": nom, "de": strategie_courante, "vers": suivante, "echecs_consecutifs": echecs_consecutifs})
            strategie_courante = suivante
            echecs_consecutifs = 0
    sinon = next((e for e in essais if e["issue"] == "succes"), None)
    resultat = {
        "nom": nom, "situation": situation, "perturbation": regle_vraie,
        "phase_avant": avant,
        "strategie_initiale": strategie_initiale,
        "strategie_gagnante": sinon["strategie"] if sinon else None,
        "essais_apres_perturbation": len(essais),
        "echecs_avant_succes": (len(essais) - 1) if sinon else len(essais),
        "duree_ms": duree_ms,
        "duree_s": round(duree_ms / 1000.0, 4) if duree_ms is not None else None,
        "exemples_demandes": exemples_demandes,
        "regle_inferee": regle_inferee,
        "variations": variations,
        "essais": essais,
        "succes": bool(sinon),
    }
    return resultat


# ---------------------------------------------------------------------------
# Experience 1 : format inverse ; Experience 2 : regle du jeu changee
# ---------------------------------------------------------------------------

def _hash_greffe() -> dict:
    journal_s62 = ROOT / "data/lab/s62/journal.jsonl"
    dossier_greffe = ROOT / "data/lab/s62/greffe"
    fichiers = sorted(p.relative_to(ROOT).as_posix() for p in dossier_greffe.rglob("*") if p.is_file()) if dossier_greffe.exists() else []
    lora_reg = LAB / "lora" / "registre_cycles.json"
    return {
        "s62_journal_sha256": C.sha256_file(journal_s62),
        "s62_greffe_fichiers": fichiers,
        "s62_greffe_n": len(fichiers),
        "lora_registre_sha256": C.sha256_file(lora_reg) if lora_reg.exists() else None,
    }


def mesurer(lab=None) -> dict:
    import shutil
    import tempfile

    # Etat propre du laboratoire (magasin isole) pour une mesure reproductible.
    p = _dirs(lab)
    if lab is not None:
        for f in (p["etat"], p["journal"]):
            if f.exists():
                f.unlink()
    else:
        for f in (ETAT_PATH, JOURNAL_PATH):
            if f.exists():
                f.unlink()
    # La mesure B2 part d'un etat d'experience vierge pour SES situations (les acquis B1 sont conserves).
    etat_d = D.charger(lab)
    etat_d["strategies"] = {k: v for k, v in (etat_d.get("strategies") or {}).items() if not str(k).startswith("B2-")}
    etat_d["situations"] = {k: v for k, v in (etat_d.get("situations") or {}).items() if not str(k).startswith("B2-")}
    D.sauver(etat_d, lab)
    # Meme remise a zero cote magasin partage de consolidation (les strategies B2-* ne sont pas des souvenirs).
    import s67_consolidation as A

    dirs_a = A._dirs(lab)
    etat_a = A.charger_poids(dirs_a)
    etat_a["strategies"] = {k: v for k, v in (etat_a.get("strategies") or {}).items() if not str(k).startswith("B2-")}
    A.sauver_poids(etat_a, dirs_a)
    greffe_avant = _hash_greffe()

    # --- Experience 1 : format inverse ---
    # Avant perturbation : regle parite_paire, reponses directes justes.
    nom1 = "EXP-format-inverse"
    sit1 = "B2-format-inverse"
    mots_avant_1 = [("alpha", "parite_paire"), ("beta", "parite_paire")]
    # Apres perturbation : la verite suit parite_impaire (format inverse).
    mots_apres_1 = [("table", "parite_impaire"), ("loup", "parite_impaire"), ("alpha", "parite_impaire"), ("beta", "parite_impaire")]
    exp1 = executer_experience(nom1, sit1, "parite_impaire", mots_avant_1, mots_apres_1, lab=lab)

    # 2e presentation de la MEME perturbation (experience conservee : dopamine) : nouveaux mots.
    # Choisit la strategie initiale selon les poids appris ; un seul essai doit suffire.
    exp1_bis = _rejouer_presentation(sit1, "parite_impaire", [("delta", "parite_impaire"), ("alpha", "parite_impaire"), ("beta", "parite_impaire")], "EXP-format-inverse-2e", lab=lab)

    # --- Experience 2 : regle du jeu changee (contient_a) ---
    nom2 = "EXP-regle-changee"
    sit2 = "B2-regle-changee"
    mots_avant_2 = [("alpha", "parite_paire"), ("beta", "parite_paire")]
    # Apres perturbation : la verite suit contient_a. Les 2 premiers essais font echouer directe,
    # les 2 suivants font echouer variante_format, puis demande_exemple demande UN exemple ("bar" -> OUI).
    mots_apres_2 = [("table", "contient_a"), ("alpha", "contient_a"), ("bala", "contient_a"), ("data", "contient_a"), ("delta", "contient_a")]
    exemple = {"mot": "bar", "etiquette": REGLES["contient_a"]("bar")}
    exp2 = executer_experience(nom2, sit2, "contient_a", mots_avant_2, mots_apres_2, exemple=exemple, lab=lab)
    # La regle inferee est une experience acquise : elle est conservee pour la 2e presentation.
    exp2_bis = _rejouer_presentation(sit2, "contient_a", [("gamma", "contient_a"), ("delta", "contient_a"), ("cric", "contient_a")], "EXP-regle-changee-2e", lab=lab, exemple=exemple, regle_connue=exp2.get("regle_inferee"))

    greffe_apres = _hash_greffe()
    sans_greffe = bool(greffe_avant == greffe_apres)
    etat = charger(lab)
    etat["experiences"] = [exp1, exp1_bis, exp2, exp2_bis]
    etat["essais"] = sum(e.get("essais_apres_perturbation", 0) for e in etat["experiences"])
    etat["date"] = C.now_iso()
    sauver(etat, lab)

    resume = {
        "format_inverse": {
            "presentation_1": {k: exp1[k] for k in ("strategie_initiale", "strategie_gagnante", "essais_apres_perturbation", "echecs_avant_succes", "duree_ms", "duree_s", "variations")},
            "presentation_2": {k: exp1_bis[k] for k in ("strategie_initiale", "strategie_gagnante", "essais_apres_perturbation", "echecs_avant_succes", "duree_ms", "duree_s", "variations")},
        },
        "regle_changee": {
            "presentation_1": {k: exp2[k] for k in ("strategie_initiale", "strategie_gagnante", "essais_apres_perturbation", "echecs_avant_succes", "duree_ms", "duree_s", "variations", "exemples_demandes", "regle_inferee")},
            "presentation_2": {k: exp2_bis[k] for k in ("strategie_initiale", "strategie_gagnante", "essais_apres_perturbation", "echecs_avant_succes", "duree_ms", "duree_s", "variations", "exemples_demandes", "regle_inferee")},
        },
        "sans_greffe": {
            "ok": sans_greffe, "avant": greffe_avant, "apres": greffe_apres,
            "note": "aucune session de greffe S62, aucun cycle LoRA : seuls les organes d'experience (strategies, dopamine, version space) changent",
        },
        "metrique": {
            "format_essais_p1": exp1["essais_apres_perturbation"],
            "format_essais_p2": exp1_bis["essais_apres_perturbation"],
            "format_duree_ms_p1": exp1["duree_ms"],
            "format_duree_ms_p2": exp1_bis["duree_ms"],
            "format_variations_p1": len(exp1["variations"]),
            "regle_essais_p1": exp2["essais_apres_perturbation"],
            "regle_essais_p2": exp2_bis["essais_apres_perturbation"],
            "regle_duree_ms_p1": exp2["duree_ms"],
            "regle_duree_ms_p2": exp2_bis["duree_ms"],
            "regle_variations_p1": len(exp2["variations"]),
            "regle_exemples_demandes": exp2["exemples_demandes"],
            "regle_inferee": exp2["regle_inferee"],
            "sans_greffe": sans_greffe,
        },
    }
    return {"schema": "numenia.s67.adaptation.mesure/1", "session": C.SESSION, "date": C.now_iso(),
            "criteres": {
                "variation": f"apres {ECHECS_AVANT_VARIATION} echecs consecutifs d'une approche, changement autonome de strategie",
                "maitrise": "premier essai correct apres perturbation ; duree mesuree de l'injection au premier succes",
                "sans_greffe": "hash journal S62 et fichiers greffe inchanges + aucun cycle LoRA",
            },
            **resume,
            "experiences_completes": [exp1, exp1_bis, exp2, exp2_bis],
            "loi9": {"code": 20, "label": "mesure adaptation rapide S67", "origine": "S67"}}


def _rejouer_presentation(situation: str, regle_vraie: str, mots: list[tuple[str, str]], nom: str, lab=None, exemple=None, regle_connue=None) -> dict:
    """2e presentation de la meme perturbation : choisit la strategie initiale via la dopamine apprise."""
    t0 = time.perf_counter()
    strategie = _choisir_strategie_initiale(situation, ["directe", "variante_format", "demande_exemple"], lab)
    essais = []
    observations = []
    regle_inferee = None
    exemples = 0
    succes = None
    for i, (mot, regle_ap) in enumerate(mots):
        if strategie == "demande_exemple" and regle_connue:
            # Experience acquise conservee : la regle inferee la 1re fois est reutilisee sans nouvel exemple.
            prediction = REGLES[regle_connue](mot)
            verite = REGLES[regle_ap](mot)
            r = {"prediction": prediction, "regle_inferee": regle_connue, "issue": "succes" if prediction == verite else "echec"}
        else:
            ex = exemple if (strategie == "demande_exemple" and exemple is not None) else None
            if ex:
                exemples += 1
            r = _inferer(strategie, mot, regle_ap, observations, exemple=ex)
        essai = {"n": i + 1, "strategie": strategie, "mot": mot, "regle_vraie": regle_ap, **r}
        essais.append(essai)
        _journal(lab, {"type": "essai", "situation": situation, "nom": nom, "essai": essai, "issue": r["issue"]})
        observations.append((mot, REGLES[regle_ap](mot)))
        sid = _sid(situation, strategie)
        if r["issue"] == "succes":
            ev = D.signaler_succes(sid, mesure=1.0, source=f"adaptation:{nom}", lab=lab)
            _journal(lab, {"type": "signal", "issue": "succes", "situation": situation, "strategie": strategie, "poids_apres": ev["poids_apres"], "cout_eleve": ev["cout_eleve"]})
            succes = essai
            regle_inferee = r.get("regle_inferee")
            break
        ev = D.signaler_echec(sid, mesure=1.0, source=f"adaptation:{nom}", lab=lab)
        _journal(lab, {"type": "signal", "issue": "echec", "situation": situation, "strategie": strategie, "cout_eleve_apres": ev["cout_eleve_apres"], "poids_acces": ev["poids_acces"], "supprimee": False})
    duree_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "nom": nom, "situation": situation, "perturbation": regle_vraie,
        "strategie_initiale": strategie, "strategie_gagnante": succes["strategie"] if succes else None,
        "essais_apres_perturbation": len(essais), "echecs_avant_succes": (len(essais) - 1) if succes else len(essais),
        "duree_ms": duree_ms, "duree_s": round(duree_ms / 1000.0, 4), "exemples_demandes": exemples,
        "regle_inferee": regle_inferee, "variations": [], "essais": essais, "succes": bool(succes),
    }


def verifier(lab=None) -> dict:
    p = _dirs(lab)
    result_path = (Path(lab) if lab else LAB) / "partie_b2_adaptation.json"
    res_brut = C.load_json(result_path, {}) or {}
    # Rejouable : le fichier publie peut etre la mesure brute ou la partie complete (cle "mesure").
    res = res_brut.get("mesure") if isinstance(res_brut.get("mesure"), dict) else res_brut
    m = res.get("metrique", {})
    controles = []
    # B2-variation : changement autonome apres 2 echecs
    e1 = (res.get("format_inverse") or {}).get("presentation_1") or {}
    e2 = (res.get("regle_changee") or {}).get("presentation_1") or {}
    ok_var = bool(e1.get("variations") and e1["variations"][0].get("vers") == "variante_format" and e2.get("variations") and e2["variations"][0].get("vers") == "variante_format" and len(e2.get("variations", [])) >= 2)
    controles.append(C.controle(
        "B2-variation", "apres 2 echecs consecutifs, Numenia change de strategie elle-meme (variante de format puis demande d'exemple)",
        "PASS" if ok_var else "ECHEC", None if ok_var else "majeure",
        "Lecture du journal d'adaptation : deux echecs consecutifs mesures declenchent une variation autonome, sans intervention operateur.",
        {"format_variations": e1.get("variations"), "regle_variations": e2.get("variations")},
    ))
    # B2-format : perturbation format inverse mesuree + 2e presentation plus rapide
    ok_f = bool(m.get("format_essais_p1") == 3 and m.get("format_essais_p1", 99) > m.get("format_essais_p2", 0) and m.get("format_duree_ms_p1") is not None and m.get("format_duree_ms_p2") is not None)
    controles.append(C.controle(
        "B2-format", "perturbation format inverse : adaptation mesuree en essais et en duree ; la 2e presentation de la meme perturbation reussit plus vite",
        "PASS" if ok_f else "ECHEC", None if ok_f else "majeure",
        "Chronometrage reel (perf_counter) de l'injection au premier succes ; comptage des essais ; 2e presentation avec l'experience dopamine conservee.",
        {"essais_p1": m.get("format_essais_p1"), "essais_p2": m.get("format_essais_p2"), "duree_ms_p1": m.get("format_duree_ms_p1"), "duree_ms_p2": m.get("format_duree_ms_p2"), "presentation_1": e1, "presentation_2": (res.get("format_inverse") or {}).get("presentation_2")},
    ))
    # B2-regle : perturbation regle changee, exemple demande, regle inferee
    ok_r = bool(m.get("regle_essais_p1") == 5 and m.get("regle_exemples_demandes") == 1 and m.get("regle_inferee") == "contient_a" and m.get("regle_essais_p2", 99) < m.get("regle_essais_p1", 0))
    controles.append(C.controle(
        "B2-regle", "perturbation regle du jeu changee : echecs -> variante -> demande d'un exemple -> regle inferee (contient_a) ; adaptation chiffree",
        "PASS" if ok_r else "ECHEC", None if ok_r else "majeure",
        "Espace de versions sur 6 regles candidates ; exemple fourni par la tache ; mesure du nombre d'essais et de la duree ; 2e presentation.",
        {"essais_p1": m.get("regle_essais_p1"), "essais_p2": m.get("regle_essais_p2"), "exemples": m.get("regle_exemples_demandes"), "regle_inferee": m.get("regle_inferee"), "duree_ms_p1": m.get("regle_duree_ms_p1"), "duree_ms_p2": m.get("regle_duree_ms_p2"), "presentation_1": e2},
    ))
    # B2-sans-greffe : aucun changement S62/LoRA
    sg = res.get("sans_greffe") or {}
    ok_sg = bool(sg.get("ok") and (sg.get("avant") == sg.get("apres")))
    controles.append(C.controle(
        "B2-sans-greffe", "adaptation sans session ni greffe : journal S62, dossier greffe et registre LoRA inchanges pendant toute l'experience",
        "PASS" if ok_sg else "ECHEC", None if ok_sg else "majeure",
        "Empreintes SHA-256 du journal S62 et du registre LoRA + inventaire des fichiers de greffe avant/apres experience.",
        sg,
    ))
    # B2-dopamine : echecs marques cout eleve, succes renforce
    etat = D.charger(lab)
    st = etat.get("strategies", {})
    ok_dop = any(s.get("marque") == "cout_eleve" and s.get("cout_eleve", 0) > 0 for s in st.values()) and any(s.get("marque") == "recompense" and s.get("poids_acces", 1) > 1 for s in st.values())
    controles.append(C.controle(
        "B2-dopamine", "l'adaptation s'appuie sur la dopamine : echecs marques cout eleve (conservee), reussite renforcee (poids > 1)",
        "PASS" if ok_dop else "ECHEC", None if ok_dop else "majeure",
        "Lecture du magasin de strategies partage apres experiences : cout_eleve > 0 sur les perdantes, poids > 1 sur les gagnantes, aucune suppression.",
        {"strategies": {k: {kk: v.get(kk) for kk in ("poids_acces", "cout_eleve", "succes", "echecs", "marque")} for k, v in st.items()}},
    ))
    ok = all(c["statut"] == "PASS" for c in controles)
    return {"ok": ok, "n_pass": sum(1 for c in controles if c["statut"] == "PASS"), "n_echec": sum(1 for c in controles if c["statut"] == "ECHEC"), "n_dette": 0, "controles": controles}


def main() -> int:
    ap = argparse.ArgumentParser(description="S67 B2 — adaptation rapide (echec -> analyse -> variation).")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.mesurer:
        res = mesurer()
        C.write_json(LAB / "partie_b2_adaptation.json", res)
        C.journaliser(
            "S67-adaptation-rapide-mesure",
            f"adaptation rapide mesuree : format inverse {res['metrique']['format_essais_p1']} -> {res['metrique']['format_essais_p2']} essais ; "
            f"regle changee {res['metrique']['regle_essais_p1']} -> {res['metrique']['regle_essais_p2']} essais (1 exemple, regle inferee {res['metrique']['regle_inferee']}) ; "
            f"sans greffe={res['metrique']['sans_greffe']}",
            [DIR / "etat.json", JOURNAL_PATH],
            {"metrique": res["metrique"]},
        )
        print(json.dumps({"metrique": res["metrique"], "sans_greffe": res["sans_greffe"]["ok"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        brut = C.load_json(LAB / "partie_b2_adaptation.json", {}) or {}
        mesure = brut.get("mesure") if isinstance(brut.get("mesure"), dict) else brut
        part = C.partie("B2", "L'adaptation rapide (echec -> analyse -> variation)", "Deux perturbations injectees (format inverse, regle changee), chronometrage reel, 2e presentation, preuve d'absence de greffe.", v["controles"], notes=["Duree mesuree en millisecondes reelles ; l'adaptation est bien plus rapide qu'une session ou une greffe."])
        part["mesure"] = mesure
        C.write_json(LAB / "partie_b2_adaptation.json", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "controles": v["controles"]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.mesurer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
