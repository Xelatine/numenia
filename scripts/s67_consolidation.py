#!/usr/bin/env python3
"""S67 Partie A — la consolidation (le sommeil de Numenia).

Boucle nocturne `numenia consolide` :
  * relit la journee : conversations (memoire S64), actions (journaux S64/S66/S67),
    jeux et echecs (journaux S67) ;
  * RENFORCER : souvenirs reutilises ou valides -> poids d'acces augmente ;
  * AFFAIBLIR : hypotheses jamais confirmees -> apres 3 nuits sans confirmation,
    un cran en moins et re-marquee incertaine (jamais durcie par le temps) ;
    les souvenirs isoles/tests synthetiques s'affaiblissent doucement (oubli controle) ;
  * EXTRAIRE : patterns repetes -> regles d'experience proposees a la fiche
    constructeur comme HYPOTHESES (jamais imposees, jamais presentees comme un fait) ;
  * REVER (optionnel, journalise) : deux souvenirs lointains -> « pensee de la nuit »
    deposee dans l'agenda interne ;
  * l'oubli est journalise (quoi, pourquoi) — jamais une suppression silencieuse ;
  * MESURE : rejeu accelere de 14 nuits (declare comme simulation, pas 14 jours reels)
    -> courbe publiee : rangs d'acces utiles/inutiles, poids moyens, latences.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as C  # noqa: E402

LAB = C.LAB
CONSOL = LAB / "consolidation"
POIDS_PATH = CONSOL / "memoire_poids.json"
HYP_PATH = CONSOL / "hypotheses.json"
ETAT_PATH = CONSOL / "etat.json"
CYCLES_PATH = CONSOL / "cycles.jsonl"
OUBLI_PATH = CONSOL / "journal_oubli.jsonl"
REGLES_PATH = CONSOL / "regles_experience.jsonl"
REVES_PATH = CONSOL / "reves.jsonl"
COURBE_PATH = CONSOL / "courbe.json"

SCHEMA = "numenia.s67.consolidation/1"
GAIN_REUTILISE = 0.16
GAIN_VALIDE = 0.12
PERTE_INUTILE = 0.04  # poids *= 0.96 par nuit
POIDS_MIN = 0.20
POIDS_MAX = 3.0
SEUIL_NUITS_AFFAIBLISSEMENT = 3
NIVEAU_MAX = 3

# Criteres declares AVANT le cycle et la mesure.
CRITERES = {
    "utile": "souvenir reel (non synthetique) original_intact, reutilise (meme question normalisee >= 2 fois dans la journee) ou valide (tour reel source cli/app/api)",
    "inutile": "souvenir de test synthetique (Question-cycle / Scenario-complet) ou jamais reutilise",
    "renforcer": f"poids_acces += {GAIN_REUTILISE} par nuit si reutilise, +{GAIN_VALIDE} si valide, plafond {POIDS_MAX}",
    "affaiblir_souvenir": f"souvenir inutile : poids_acces *= {1 - PERTE_INUTILE} par nuit, plancher {POIDS_MIN}, jamais supprime",
    "affaiblir_hypothese": f"hypothese non confirmee : apres {SEUIL_NUITS_AFFAIBLISSEMENT} nuits sans confirmation, niveau -1 et statut incertaine ; jamais confirmee par le temps",
    "extraire": "pattern repete >= 3 fois (question stable) ou >= 2 fois (sujet frustre non re-propose) -> regle d'experience proposee a la fiche comme HYPOTHESE",
    "reve": "deux souvenirs lointains (faible recouvrement lexical, dates eloignees) -> question deposee dans l'agenda interne comme pensee de la nuit",
    "acces": "score = similarite lexicale (recouvrement requete/souvenir) * (0.35 + poids_acces) ; rang = position du souvenir cible ; comparaisons = nombre de candidats examines avant lui ; S65 = poids neutres 1.0",
}


def _dirs(lab=None) -> dict[str, Path]:
    lab = Path(lab) if lab else LAB
    d = lab / "consolidation"
    return {
        "lab": lab,
        "dir": d,
        "poids": d / "memoire_poids.json",
        "hyp": d / "hypotheses.json",
        "etat": d / "etat.json",
        "cycles": d / "cycles.jsonl",
        "oubli": d / "journal_oubli.jsonl",
        "regles": d / "regles_experience.jsonl",
        "reves": d / "reves.jsonl",
        "courbe": d / "courbe.json",
    }


def _racine(racine=None) -> Path:
    return Path(racine) if racine else ROOT


def _est_synthetique(question: str) -> bool:
    q = C.norm(question)
    return bool(q.startswith("question cycle") or q.startswith("scenario complet") or "putain de sortie" in q)


def _cle_souvenir(question: str, reponse: str, index: int = 0) -> str:
    return "SOU-" + hashlib.sha256((C.norm(question) + "\x00" + C.norm(reponse)).encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Lecture de la journee
# ---------------------------------------------------------------------------

def lire_journee(jour: str, racine=None, lab=None) -> dict:
    """Relit la journee : conversations, actions, jeux, echecs (sources reelles)."""
    racine = _racine(racine)
    lab = Path(lab) if lab else LAB
    memoire = racine / "data/lab/s64/memoire.jsonl"
    tours = []
    for raw in C.lire_jsonl(memoire):
        if str(raw.get("date") or "").startswith(jour) and raw.get("kind") == "tour":
            q = raw.get("question_originale")
            r = raw.get("reponse_originale")
            if q is None or r is None:
                continue
            tours.append({
                "id": raw.get("id"),
                "date": raw.get("date"),
                "question": str(q),
                "reponse": str(r),
                "source": raw.get("source") or "inconnu",
                "original_intact": raw.get("original_intact") is True,
                "synthetique": _est_synthetique(q),
            })
    actions = []
    for chemin in (
        racine / "data/lab/s64/journal.jsonl",
        racine / "data/lab/s66/journal_loi9.jsonl",
        lab / "journal_loi9.jsonl",
    ):
        for e in C.lire_jsonl(chemin):
            if str(e.get("date") or "").startswith(jour):
                actions.append({"etiquette": e.get("etiquette"), "evenement": e.get("evenement"), "source": C.rel(chemin)})
    jeux = []
    echecs = []
    for chemin in (
        lab / "adaptation" / "journal.jsonl",
        lab / "dopamine" / "journal.jsonl",
    ):
        for e in C.lire_jsonl(chemin):
            if str(e.get("date") or "").startswith(jour):
                if e.get("type") in ("essai", "partie", "jeu"):
                    jeux.append(e)
                if e.get("issue") == "echec":
                    echecs.append(e)
    return {
        "jour": jour,
        "tours": tours,
        "actions": actions,
        "jeux": jeux,
        "echecs": echecs,
        "n_tours": len(tours),
        "n_actions": len(actions),
        "n_jeux": len(jeux),
        "n_echecs": len(echecs),
    }


# ---------------------------------------------------------------------------
# Etat : poids des souvenirs et hypotheses
# ---------------------------------------------------------------------------

def charger_poids(dirs=None) -> dict:
    dirs = dirs or _dirs()
    etat = C.load_json(dirs["poids"], {}) or {}
    if not etat:
        etat = {"schema": "numenia.s67.consolidation.poids/1", "session": C.SESSION, "date": C.now_iso(), "souvenirs": {}, "strategies": {}}
    etat.setdefault("souvenirs", {})
    etat.setdefault("strategies", {})
    return etat


def sauver_poids(etat: dict, dirs=None) -> None:
    dirs = dirs or _dirs()
    etat["date"] = C.now_iso()
    C.write_json(dirs["poids"], etat)


def charger_hypotheses(dirs=None) -> dict:
    dirs = dirs or _dirs()
    etat = C.load_json(dirs["hyp"], {}) or {}
    if not etat:
        etat = {"schema": "numenia.s67.consolidation.hypotheses/1", "session": C.SESSION, "date": C.now_iso(), "hypotheses": {}}
    etat.setdefault("hypotheses", {})
    return etat


def sauver_hypotheses(etat: dict, dirs=None) -> None:
    dirs = dirs or _dirs()
    etat["date"] = C.now_iso()
    C.write_json(dirs["hyp"], etat)


def _journal_oubli(dirs: dict, evenement: dict) -> None:
    evenement = {"date": C.now_iso(), "session": C.SESSION, **evenement}
    C.ajouter_jsonl(dirs["oubli"], evenement)


def renforcer_souvenir(sid: str, texte: str, delta: float, raison: str, source: str = "experience", lab=None) -> dict:
    """API partagee (consolidation + dopamine) : un souvenir/strategie gagne du poids d'acces."""
    dirs = _dirs(lab)
    etat = charger_poids(dirs)
    cle = str(sid)
    entree = etat["souvenirs"].get(cle) or etat["strategies"].get(cle) or {"id": cle, "texte": str(texte)[:240], "source": source, "poids_acces": 1.0, "cree_le": C.now_iso()}
    avant = round(float(entree.get("poids_acces", 1.0)), 4)
    entree["poids_acces"] = round(min(POIDS_MAX, avant + float(delta)), 4)
    entree["derniere_maj"] = C.now_iso()
    entree["derniere_raison"] = raison
    entree.setdefault("journal_poids", []).append({"date": C.now_iso(), "avant": avant, "apres": entree["poids_acces"], "raison": raison, "source": source})
    entree["journal_poids"] = entree["journal_poids"][-50:]
    if not cle.startswith("SOU-"):
        etat["strategies"][cle] = entree
    else:
        etat["souvenirs"][cle] = entree
    sauver_poids(etat, dirs)
    return {"id": cle, "avant": avant, "apres": entree["poids_acces"], "delta": round(entree["poids_acces"] - avant, 4)}


def poids_acces(sid: str, lab=None) -> float:
    dirs = _dirs(lab)
    etat = charger_poids(dirs)
    e = etat["souvenirs"].get(str(sid)) or etat["strategies"].get(str(sid)) or {}
    return float(e.get("poids_acces", 1.0))


# ---------------------------------------------------------------------------
# Revision des souvenirs et des hypotheses
# ---------------------------------------------------------------------------

def _reviser_souvenirs(journee: dict, etat_poids: dict, dirs: dict, nuit: int, simule: bool, journaliser: bool = True) -> dict:
    tours = journee["tours"]
    par_question = Counter(C.norm(t["question"]) for t in tours)
    par_reponse = Counter(C.norm(t["reponse"]) for t in tours)
    groupes: dict[str, dict] = {}
    for t in tours:
        sid = _cle_souvenir(t["question"], t["reponse"])
        g = groupes.setdefault(sid, {
            "id": sid, "question": t["question"], "reponse": t["reponse"],
            "source": t["source"], "date": t["date"], "ids_source": [],
            "occurrences": 0, "original_intact": True, "synthetique": t["synthetique"],
        })
        g["occurrences"] += 1
        if t.get("id"):
            g["ids_source"].append(t["id"])
        g["original_intact"] = g["original_intact"] and bool(t.get("original_intact"))
    renforces, affaiblis, nouveaux = [], [], []
    for sid, g in groupes.items():
        reutilise = int(par_question[C.norm(g["question"])]) >= 2 or int(par_reponse[C.norm(g["reponse"])]) >= 2
        valide = bool(g["original_intact"] and not g["synthetique"])
        utile = bool(valide or (reutilise and not g["synthetique"]))
        if g["synthetique"]:
            utile = False
        entree = etat_poids["souvenirs"].get(sid)
        if entree is None:
            entree = {
                "id": sid, "question": g["question"][:240], "reponse": g["reponse"][:240],
                "source": g["source"], "date": g["date"], "ids_source": g["ids_source"][:10],
                "poids_acces": 1.0, "occurrences": g["occurrences"], "nuits": 0,
                "utile": utile, "reutilise": bool(reutilise), "valide": valide,
                "synthetique": g["synthetique"], "cree_le": C.now_iso(),
            }
            etat_poids["souvenirs"][sid] = entree
            nouveaux.append(sid)
        avant = round(float(entree.get("poids_acces", 1.0)), 4)
        entree["nuits"] = int(entree.get("nuits", 0)) + 1
        entree["derniere_maj"] = C.now_iso()
        entree["utile"] = utile
        if utile:
            gain = GAIN_REUTILISE if reutilise else GAIN_VALIDE
            apres = round(min(POIDS_MAX, avant + gain), 4)
            entree["poids_acces"] = apres
            entree["dernier_gain"] = gain
            entree["derniere_raison"] = "reutilise" if reutilise else "valide"
            entree.setdefault("journal_poids", []).append({"date": C.now_iso(), "nuit": nuit, "avant": avant, "apres": apres, "raison": entree["derniere_raison"]})
            renforces.append({"id": sid, "question": g["question"][:80], "avant": avant, "apres": apres, "raison": entree["derniere_raison"]})
        else:
            apres = round(max(POIDS_MIN, avant * (1.0 - PERTE_INUTILE)), 4)
            entree["poids_acces"] = apres
            entree["derniere_raison"] = "souvenir isole/synthetique non reutilise"
            entree.setdefault("journal_poids", []).append({"date": C.now_iso(), "nuit": nuit, "avant": avant, "apres": apres, "raison": "affaibli (non reutilise)"})
            affaiblis.append({"id": sid, "question": g["question"][:80], "avant": avant, "apres": apres})
            if journaliser:
                _journal_oubli(dirs, {
                    "type": "souvenir_affaibli", "nuit": nuit, "simule": simule, "id": sid,
                    "quoi": f"souvenir {sid} : {g['question'][:80]}",
                    "pourquoi": "jamais reutilise ni valide dans la journee (test synthetique ou isole) ; ponderation *0.96, jamais supprime",
                    "avant": avant, "apres": apres,
                })
    return {"n_renforces": len(renforces), "n_affaiblis": len(affaiblis), "n_nouveaux": len(nouveaux),
            "renforces": renforces[:12], "affaiblis": affaiblis[:12]}


def _synchroniser_hypotheses_fiche(etat_hyp: dict, fiche: dict | None, nuit: int, dirs: dict) -> int:
    """Ajoute au magasin S67 les hypotheses HYPOTHESE de la fiche (jamais des faits)."""
    n = 0
    for h in (fiche or {}).get("hypotheses") or []:
        if h.get("statut") != "HYPOTHESE":
            continue
        hid = str(h.get("id"))
        if hid not in etat_hyp["hypotheses"]:
            etat_hyp["hypotheses"][hid] = {
                "id": hid, "champ": h.get("champ"), "valeur": h.get("valeur"),
                "observation": h.get("observation"), "statut": "HYPOTHESE",
                "niveau": NIVEAU_MAX, "nuits_sans_confirmation": 0,
                "cree_le": h.get("date") or C.now_iso(), "source": "fiche_constructeur",
                "historique": [],
            }
            n += 1
    return n


def _reviser_hypotheses(etat_hyp: dict, dirs: dict, nuit: int, simule: bool) -> dict:
    affaiblies = []
    for hid, h in etat_hyp["hypotheses"].items():
        if h.get("statut") == "confirmee":
            continue
        # Une hypothese creee pendant cette nuit n'est pas penalisee le jour de sa naissance.
        if str(h.get("cree_le") or "")[:10] == C.now_iso()[:10] and h.get("cree_nuit") == nuit:
            continue
        h["nuits_sans_confirmation"] = int(h.get("nuits_sans_confirmation", 0)) + 1
        n = h["nuits_sans_confirmation"]
        niveau = int(h.get("niveau", NIVEAU_MAX))
        if n % SEUIL_NUITS_AFFAIBLISSEMENT == 0:
            if niveau > 1:
                avant = niveau
                h["niveau"] = niveau - 1
                h["statut"] = "incertaine"
                h["derniere_maj"] = C.now_iso()
                ev = {"nuit": nuit, "simule": simule, "nuits_sans_confirmation": n, "niveau_avant": avant, "niveau_apres": h["niveau"], "statut": h["statut"]}
                h.setdefault("historique", []).append(ev)
                _journal_oubli(dirs, {
                    "type": "hypothese_affaiblie", "nuit": nuit, "simule": simule, "id": hid,
                    "nuits_sans_confirmation": n,
                    "quoi": f"hypothese {hid} ({h.get('champ')}) : {str(h.get('valeur'))[:100]}",
                    "pourquoi": f"{n} nuits sans confirmation -> un cran en moins, re-marquee incertaine (jamais durcie par le temps)",
                    "avant": {"niveau": avant, "statut": "HYPOTHESE"}, "apres": {"niveau": h["niveau"], "statut": h["statut"]},
                })
                affaiblies.append({"id": hid, "niveau_avant": avant, "niveau_apres": h["niveau"], "statut": h["statut"]})
            elif not h.get("plancher_logge"):
                h["statut"] = "incertaine"
                h["plancher_logge"] = True
                h.setdefault("historique", []).append({"nuit": nuit, "simule": simule, "nuits_sans_confirmation": n, "niveau_avant": niveau, "niveau_apres": niveau, "statut": h["statut"], "plancher": True})
                _journal_oubli(dirs, {
                    "type": "hypothese_plancher_incertain", "nuit": nuit, "simule": simule, "id": hid,
                    "nuits_sans_confirmation": n,
                    "quoi": f"hypothese {hid} toujours non confirmee apres {n} nuits",
                    "pourquoi": "plancher incertain atteint : elle reste incertaine, jamais presentee comme un fait",
                    "avant": {"niveau": niveau, "statut": "HYPOTHESE"}, "apres": {"niveau": niveau, "statut": "incertaine"},
                })
                affaiblies.append({"id": hid, "niveau_avant": niveau, "niveau_apres": niveau, "statut": "incertaine"})
    return {"n_hypotheses": len(etat_hyp["hypotheses"]), "n_affaiblies_cette_nuit": len(affaiblies), "affaiblies": affaiblies}


# ---------------------------------------------------------------------------
# Extraction de regles d'experience -> hypotheses proposees a la fiche
# ---------------------------------------------------------------------------

def _proposer_hypothese_fiche(fiche_path: Path, champ: str, valeur: str, observation: str, lab: Path) -> dict:
    """Ajoute une HYPOTHESE a la fiche du constructeur sans toucher au journal S64.

    La fiche scellee reste la source : statut HYPOTHESE, jamais un fait, jamais imposee.
    Le journal de l'evenement va dans le journal S67 (loi 9).
    """
    import s64_constructeur as CONS

    fiche = CONS.charger_fiche(fiche_path) or {}
    hyps = fiche.setdefault("hypotheses", [])
    for h in hyps:
        if h.get("champ") == champ and h.get("valeur") == valeur:
            return {"deja_proposee": True, "hypothese": h}
    hid = f"HYP-{len(hyps) + 1:03d}"
    hyp = {
        "id": hid, "champ": champ, "valeur": valeur, "observation": observation,
        "statut": "HYPOTHESE", "date": C.now_iso(),
        "source": {"type": "pattern_repete_consolidation_S67", "presentee_comme_fait": False},
        "loi9": {"code": 20, "label": f"hypothese proposee par consolidation S67 : {champ}", "origine": "S67"},
    }
    hyps.append(hyp)
    fiche["maj_le"] = C.now_iso()
    if fiche_path.resolve() == CONS.FICHE_PATH.resolve():
        scel = CONS._ecrire_fiche(fiche, fiche_path=fiche_path, lab=CONS.LAB_DIR)
        mem = CONS._maj_memoire_identite(fiche, lab=CONS.LAB_DIR)
        C.write_json(CONS.LAB_DIR / "hypotheses_proposees_S67.json", {"schema": "numenia.s67.fiche.hypotheses_proposees/1", "session": C.SESSION, "date": C.now_iso(), "hypothese": hyp, "jamais_imposee": True, "presentee_comme_fait": False})
        C.journaliser(
            f"S67-hypothese-proposee-{hid}",
            f"hypothese d'experience proposee a la fiche constructeur (statut HYPOTHESE, jamais imposee) : {champ} — « {valeur[:120]} » (observation : {observation[:160]})",
            [fiche_path, CONS.LAB_DIR / "hypotheses_proposees_S67.json"],
            {"hypothese": hid, "champ": champ, "statut": "HYPOTHESE", "journal_s64_touche": False},
        )
    else:
        scel = CONS._ecrire_fiche(fiche, fiche_path=fiche_path, lab=lab / "fiche_sandbox")
        mem = None
    return {"deja_proposee": False, "hypothese": hyp, "scellement": scel, "memoire_identite_maj": mem is not None}


def extraire_regles(journee: dict, fiche_path: Path | None, lab: Path, dirs: dict, nuit: int, simule: bool = False) -> dict:
    """Patterns repetes -> regles d'experience proposees comme hypotheses (jamais imposees)."""
    tours = [t for t in journee["tours"] if not t["synthetique"]]
    regles = []

    def _famille(reponse: str) -> str:
        n = C.norm(reponse)
        if "repropose" in n:
            return "refus_reproposition"
        if n.startswith("je suis numenia construite"):
            return "coeur_construit"
        return " ".join(n.split()[:3]) or "vide"

    # 1) Question repetee avec une famille de reponse stable (>= 5 occurrences, >= 80 %)
    par_q: dict[str, list[dict]] = {}
    for t in tours:
        if "repropose" in C.norm(t["reponse"]):
            continue
        par_q.setdefault(C.norm(t["question"]), []).append(t)
    for qn, items in par_q.items():
        if len(items) < 5:
            continue
        fams = Counter(_famille(t["reponse"]) for t in items)
        fam_dom, n_dom = fams.most_common(1)[0]
        part = round(n_dom / len(items), 4)
        if part >= 0.8:
            exemple = items[0]
            action = "repondre depuis le coeur construit (reponse stable)" if fam_dom == "coeur_construit" else f"repondre de facon stable (famille dominante « {fam_dom} »)"
            regles.append({
                "condition": f"quand il pose la question « {exemple['question'][:60]} »",
                "action": f"{action} — {n_dom}/{len(items)} occurrences ({round(part * 100, 1)} %)",
                "support": len(items), "part_dominante": part, "famille_reponse": fam_dom,
                "exemple_question": exemple["question"], "exemple_reponse": exemple["reponse"][:120],
                "champ_fiche": "maniere_ecrire",
                "ids_source": [i.get("id") for i in items if i.get("id")][:10],
            })
    # 2) Sujet frustre : reponse « ne te repropose pas » repetee (>= 2 occurrences par theme)
    themes: dict[str, list[dict]] = {}
    for t in tours:
        if "repropose" in C.norm(t["reponse"]):
            theme = C.norm(t["question"])
            themes.setdefault(theme, []).append(t)
    for theme, items in themes.items():
        if len(items) >= 2:
            regles.append({
                "condition": f"quand il evoque un sujet deja frustre (« {items[0]['question'][:60]} »)",
                "action": "ne pas re-proposer ce sujet",
                "support": len(items), "part_dominante": 1.0, "famille_reponse": "refus_reproposition",
                "exemple_question": items[0]["question"], "exemple_reponse": items[0]["reponse"][:120],
                "champ_fiche": "contraintes",
                "ids_source": [i.get("id") for i in items if i.get("id")][:10],
            })
    existantes = {r.get("id") for r in C.lire_jsonl(dirs["regles"])}
    nouvelles, proposees = [], []
    for r in regles:
        rid = "REG-" + hashlib.sha256((r["condition"] + "\x00" + r["action"]).encode("utf-8")).hexdigest()[:10]
        r.update({
            "id": rid, "schema": "numenia.s67.consolidation.regle/1", "session": C.SESSION,
            "date": C.now_iso(), "nuit": nuit, "simule": simule,
            "statut": "proposee_a_la_fiche", "presentee_comme_fait": False,
            "loi9": {"code": 20, "label": f"regle d'experience proposee : {rid}", "origine": "S67"},
        })
        if rid in existantes:
            continue
        r["hypothese_fiche"] = None
        if fiche_path is not None and Path(fiche_path).exists():
            obs = f"pattern repete {r['support']} fois dans la journee {journee['jour']} (sources memoire: {', '.join(str(x) for x in r['ids_source'][:3])})"
            pr = _proposer_hypothese_fiche(Path(fiche_path), r["champ_fiche"], f"{r['condition']}, {r['action']}", obs, lab)
            proposees.append({"regle": rid, "hypothese": pr.get("hypothese", {}).get("id"), "deja_proposee": pr.get("deja_proposee"), "statut": "HYPOTHESE"})
            r["hypothese_fiche"] = pr.get("hypothese", {}).get("id")
        C.ajouter_jsonl(dirs["regles"], r)
        nouvelles.append(r)
    return {"n_regles": len(regles), "n_nouvelles": len(nouvelles), "regles": nouvelles, "proposees_fiche": proposees,
            "jamais_imposees": True}


# ---------------------------------------------------------------------------
# Reve : deux souvenirs lointains -> pensee de la nuit dans l'agenda
# ---------------------------------------------------------------------------

def _jaccard(a: str, b: str) -> float:
    ma, mb = set(C.mots(a)), set(C.mots(b))
    if not ma or not mb:
        return 0.0
    return len(ma & mb) / len(ma | mb)


def _deposer_agenda(pensee: dict, agenda_path: Path, seel_path: Path | None, lab: Path) -> dict:
    agenda = C.load_json(agenda_path, {}) or {}
    if not agenda:
        agenda = {"schema": "numenia.s64.buts.agenda/1", "session": "S64", "buts": [], "vide": True, "existant": True}
    buts = agenda.setdefault("buts", [])
    buts.append(pensee)
    agenda["vide"] = len(buts) == 0
    agenda.setdefault("maj_par", []).append({"session": C.SESSION, "date": C.now_iso(), "ajout": pensee["id"]})
    C.write_json(agenda_path, agenda)
    if seel_path is not None and seel_path.exists():
        scel = C.load_json(seel_path, {}) or {}
        scel["sha256_fichier"] = C.sha256_file(agenda_path)
        scel["sha256_precedent_S64"] = scel.get("sha256_precedent_S64") or "78f5bf6c58d4e7991d147d7a2707a48719d34da7d9adb10266aab80e8cf1b061"
        scel["mis_a_jour_par"] = C.SESSION
        scel["date_maj"] = C.now_iso()
        C.write_json(seel_path, scel)
    return agenda


def rever(etat_poids: dict, lab: Path, dirs: dict, nuit: int, simule: bool = False, agenda_path: Path | None = None) -> dict | None:
    souvenirs = list(etat_poids["souvenirs"].values())
    if len(souvenirs) < 2:
        return None
    # Deux souvenirs lointains : recouvrement lexical faible + dates eloignees (ou positions eloignees).
    meilleur = None
    for i in range(len(souvenirs)):
        for j in range(i + 1, len(souvenirs)):
            a, b = souvenirs[i], souvenirs[j]
            if C.norm(a.get("question")) == C.norm(b.get("question")):
                continue
            jac = _jaccard(a.get("question", "") + " " + a.get("reponse", ""), b.get("question", "") + " " + b.get("reponse", ""))
            if jac > 0.25:
                continue
            da, db = str(a.get("date") or ""), str(b.get("date") or "")
            ecart = abs((j - i)) + (abs(hash(da) - hash(db)) % 7) * 0.01
            if meilleur is None or jac < meilleur[0] or (jac == meilleur[0] and ecart > meilleur[1]):
                meilleur = (jac, ecart, a, b)
    if meilleur is None:
        return None
    jac, _, a, b = meilleur
    ta = (a.get("question") or a.get("texte") or "").strip()
    tb = (b.get("question") or b.get("texte") or "").strip()
    texte = f"Et si « {ta[:70]} » et « {tb[:70]} » se répondaient ?"
    pensee = {
        "id": "REV-" + hashlib.sha256((texte + str(nuit) + C.now_iso()).encode("utf-8")).hexdigest()[:10],
        "type": "pensee_de_la_nuit", "statut": "pensee", "date": C.now_iso(),
        "session": C.SESSION, "nuit": nuit, "simule": simule, "texte": texte,
        "sources": [
            {"id": a.get("id"), "question": ta[:120], "poids": a.get("poids_acces")},
            {"id": b.get("id"), "question": tb[:120], "poids": b.get("poids_acces")},
        ],
        "recouvrement_lexical": round(jac, 4),
        "loi9": {"code": 20, "label": "pensee de la nuit (recombinaison de deux souvenirs lointains)", "origine": "S67"},
    }
    C.ajouter_jsonl(dirs["reves"], pensee)
    if agenda_path is None:
        agenda_path = (ROOT / "data/lab/s64/buts/agenda.json") if lab.resolve() == LAB.resolve() else (lab / "agenda_interne.json")
    seel_path = None
    if agenda_path.name == "agenda.json":
        cand = agenda_path.parent / "agenda.scellement.json"
        if cand.exists() or agenda_path.resolve() == (ROOT / "data/lab/s64/buts/agenda.json").resolve():
            seel_path = cand
    _deposer_agenda(pensee, agenda_path, seel_path, lab)
    return pensee


def sceller_agenda(agenda_path=None, seel_path=None) -> dict:
    """Remet le scellement de l'agenda coherent avec son contenu (sha + date + auteur S67)."""
    agenda_path = Path(agenda_path) if agenda_path else (ROOT / "data/lab/s64/buts/agenda.json")
    seel_path = Path(seel_path) if seel_path else (agenda_path.parent / "agenda.scellement.json")
    scel = C.load_json(seel_path, {}) or {"schema": "numenia.s64.interfaces.agenda.scellement/1", "session": "S64", "fichier": C.rel(agenda_path)}
    scel["sha256_precedent_S64"] = scel.get("sha256_precedent_S64") or scel.get("sha256_fichier")
    scel["sha256_fichier"] = C.sha256_file(agenda_path)
    scel["mis_a_jour_par"] = C.SESSION
    scel["date_maj"] = C.now_iso()
    C.write_json(seel_path, scel)
    return scel


# ---------------------------------------------------------------------------
# Recuperation ponderee : mesure d'acces (S65 = poids neutres)
# ---------------------------------------------------------------------------

def _similarite(requete: str, souvenir: dict) -> float:
    mq = set(C.mots(requete))
    if not mq:
        return 0.0
    cible = set(C.mots(str(souvenir.get("question", "")) + " " + str(souvenir.get("reponse", ""))))
    if not cible:
        return 0.0
    return len(mq & cible) / len(mq)


def retrouver(requete: str, etat_poids: dict, pondere: bool = True) -> dict:
    souvenirs = etat_poids.get("souvenirs", {})
    resultats = []
    for sid, s in souvenirs.items():
        sim = _similarite(requete, s)
        poids = float(s.get("poids_acces", 1.0)) if pondere else 1.0
        score = sim * (0.35 + poids)
        resultats.append({"id": sid, "score": round(score, 6), "sim": round(sim, 4), "poids": poids,
                          "question": str(s.get("question", ""))[:100], "utile": bool(s.get("utile"))})
    resultats.sort(key=lambda r: (-r["score"], r["id"]))
    return {"requete": requete, "classement": resultats}


def mesurer_acces(etat_poids: dict, pondere: bool = True, repetitions: int = 30) -> dict:
    """Mesure le rang, les comparaisons et la latence d'acces aux souvenirs utiles/inutiles."""
    souvenirs = etat_poids.get("souvenirs", {})
    utiles = [s for s in souvenirs.values() if s.get("utile")]
    inutiles = [s for s in souvenirs.values() if not s.get("utile")]
    # Sondes : requetes thematiques (declarees) qui ne copient pas la question exacte.
    sondes_utiles = []
    for s in utiles:
        q = str(s.get("question", ""))
        r = str(s.get("reponse", ""))
        sondes_utiles.append({
            "id": s["id"],
            "requete": (C.norm(q) + " " + " ".join(C.mots(r)[:8])).strip(),
            "cible": s["id"],
        })
    sondes_inutiles = []
    for s in inutiles:
        q = str(s.get("question", ""))
        r = str(s.get("reponse", ""))
        sondes_inutiles.append({
            "id": s["id"],
            "requete": (C.norm(q) + " " + " ".join(C.mots(r)[:8])).strip(),
            "cible": s["id"],
        })
    def _mesurer(sondes, classe):
        """Rang du premier souvenir de la classe demandee, rang de la cible, comparaisons, latence."""
        rangs, rangs_premiers, comparaisons, ms, trouves = [], [], [], [], 0
        for sonde in sondes:
            t0 = time.perf_counter()
            res = retrouver(sonde["requete"], etat_poids, pondere=pondere)
            ms.append((time.perf_counter() - t0) * 1000.0)
            classe_ok = [r for r in res["classement"] if bool(r.get("utile")) == (classe == "utile")]
            if classe_ok:
                pos_premier = res["classement"].index(classe_ok[0]) + 1
                rangs_premiers.append(pos_premier)
                comparaisons.append(pos_premier)
            ids = [r["id"] for r in res["classement"]]
            if sonde["cible"] in ids:
                rangs.append(ids.index(sonde["cible"]) + 1)
                trouves += 1
        return {
            "n_sondes": len(sondes), "n_trouves": trouves,
            "rang_moyen_cible": round(sum(rangs) / len(rangs), 4) if rangs else None,
            "rang_premier_moyen": round(sum(rangs_premiers) / len(rangs_premiers), 4) if rangs_premiers else None,
            "comparaisons_moyennes": round(sum(comparaisons) / len(comparaisons), 4) if comparaisons else None,
            "latence_moyenne_ms": round(sum(ms) / len(ms), 5) if ms else None,
        }
    def _sonde(s):
        mots_r = C.mots(s.get("reponse", ""))
        mots_q = C.mots(s.get("question", ""))
        requete = " ".join(mots_r[:8]) if len(mots_r) >= 3 else " ".join(mots_q)
        return {"id": s["id"], "requete": requete, "cible": s["id"]}
    sondes_utiles = [_sonde(s) for s in utiles]
    sondes_inutiles = [_sonde(s) for s in inutiles]
    latences = []
    for _ in range(max(1, repetitions)):
        for sonde in sondes_utiles:
            t0 = time.perf_counter()
            retrouver(sonde["requete"], etat_poids, pondere=pondere)
            latences.append((time.perf_counter() - t0) * 1000.0)
    latences.sort()
    med = latences[len(latences) // 2] if latences else None
    u = _mesurer(sondes_utiles, "utile")
    i = _mesurer(sondes_inutiles, "inutile")
    poids_u = [float(s.get("poids_acces", 1.0)) for s in utiles]
    poids_i = [float(s.get("poids_acces", 1.0)) for s in inutiles]
    return {
        "pondere": pondere,
        "utiles": {**u, "poids_moyen": round(sum(poids_u) / len(poids_u), 4) if poids_u else None},
        "inutiles": {**i, "poids_moyen": round(sum(poids_i) / len(poids_i), 4) if poids_i else None},
        "latence_mediane_ms": round(med, 5) if med is not None else None,
        "n_souvenirs": len(souvenirs),
        "n_utiles": len(utiles),
        "n_inutiles": len(inutiles),
    }


# ---------------------------------------------------------------------------
# Cycle nocturne
# ---------------------------------------------------------------------------

def cycle(jour: str | None = None, lab=None, racine=None, fiche_path=None, nuit: int | None = None,
          simule: bool = False, rever_actif: bool = True, forcer: bool = False) -> dict:
    t0 = time.perf_counter()
    dirs = _dirs(lab)
    dirs["dir"].mkdir(parents=True, exist_ok=True)
    racine = _racine(racine)
    jour = jour or C.now_iso()[:10]
    cycles = C.lire_jsonl(dirs["cycles"])
    if not forcer and not simule:
        for c in cycles:
            if c.get("jour") == jour and not c.get("simule"):
                return {**c, "deja_fait": True}
    if nuit is None:
        nuit = max([int(c.get("nuit", 0)) for c in cycles] + [0]) + 1
    journee = lire_journee(jour, racine=racine, lab=dirs["lab"])
    etat_poids = charger_poids(dirs)
    etat_hyp = charger_hypotheses(dirs)
    avant_acces = mesurer_acces(etat_poids, pondere=True, repetitions=5)

    if fiche_path is None:
        if dirs["lab"].resolve() == LAB.resolve():
            fiche_path = racine / "data/constructeur/fiche.yaml"
        else:
            fiche_path = dirs["lab"] / "fiche_sandbox.yaml"
            if not fiche_path.exists() and (racine / "data/constructeur/fiche.yaml").exists():
                C.write_json(fiche_path.with_suffix(".json"), {"copie_de": "fiche reelle (sandbox)"})
                import shutil
                shutil.copy2(racine / "data/constructeur/fiche.yaml", fiche_path)
    fiche = None
    try:
        import s64_constructeur as CONS
        fiche = CONS.charger_fiche(Path(fiche_path)) if Path(fiche_path).exists() else None
    except Exception:
        fiche = C.load_json(fiche_path, None) if Path(fiche_path).exists() else None

    # 1) RENFORCER / AFFAIBLIR les souvenirs
    rev_s = _reviser_souvenirs(journee, etat_poids, dirs, nuit, simule)
    # 2) Hypotheses deja dans la fiche
    n_sync = _synchroniser_hypotheses_fiche(etat_hyp, fiche, nuit, dirs)
    # 3) EXTRAIRE les patterns repetes -> regles -> hypotheses proposees a la fiche
    ext = extraire_regles(journee, Path(fiche_path) if fiche is not None else None, dirs["lab"], dirs, nuit, simule=simule)
    nouveau_hyp = 0
    for pr in ext.get("proposees_fiche") or []:
        hid = pr.get("hypothese")
        if hid and hid not in etat_hyp["hypotheses"]:
            nouvelle = None
            try:
                fiche2 = C.load_yaml(Path(fiche_path), {}) if Path(fiche_path).exists() else {}
                for h in (fiche2 or {}).get("hypotheses") or []:
                    if h.get("id") == hid:
                        nouvelle = h
                        break
            except Exception:
                nouvelle = None
            if nouvelle:
                etat_hyp["hypotheses"][hid] = {
                    "id": hid, "champ": nouvelle.get("champ"), "valeur": nouvelle.get("valeur"),
                    "observation": nouvelle.get("observation"), "statut": "HYPOTHESE",
                    "niveau": NIVEAU_MAX, "nuits_sans_confirmation": 0,
                    "cree_le": nouvelle.get("date") or C.now_iso(), "cree_nuit": nuit,
                    "source": "consolidation_S67", "historique": [],
                }
                nouveau_hyp += 1
    # 4) Reviser les hypotheses non confirmees (3 nuits sans confirmation -> cran en moins)
    rev_h = _reviser_hypotheses(etat_hyp, dirs, nuit, simule)
    # 5) Rever
    pensee = rever(etat_poids, dirs["lab"], dirs, nuit, simule=simule) if rever_actif else None
    # 6) Sauvegardes
    sauver_poids(etat_poids, dirs)
    sauver_hypotheses(etat_hyp, dirs)
    apres_acces = mesurer_acces(etat_poids, pondere=True, repetitions=10)
    duree_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    stats = {
        "jour": jour, "nuit": nuit, "simule": bool(simule), "date": C.now_iso(),
        "journee": {"n_tours": journee["n_tours"], "n_actions": journee["n_actions"], "n_jeux": journee["n_jeux"], "n_echecs": journee["n_echecs"]},
        "renforcer": {"n": rev_s["n_renforces"], "exemples": rev_s["renforces"][:6]},
        "affaiblir_souvenirs": {"n": rev_s["n_affaiblis"], "exemples": rev_s["affaiblis"][:4]},
        "extraire": {"n_regles": ext["n_regles"], "n_nouvelles": ext["n_nouvelles"], "regles": [{k: r[k] for k in ("id", "condition", "action", "support", "champ_fiche", "hypothese_fiche") if k in r} for r in ext["regles"]], "hypotheses_creees": nouveau_hyp, "jamais_imposees": True},
        "hypotheses": {"n": rev_h["n_hypotheses"], "n_affaiblies_cette_nuit": rev_h["n_affaiblies_cette_nuit"], "affaiblies": rev_h["affaiblies"]},
        "reve": None if pensee is None else {"id": pensee["id"], "texte": pensee["texte"], "recouvrement_lexical": pensee["recouvrement_lexical"]},
        "acces_avant": avant_acces,
        "acces_apres": apres_acces,
        "duree_ms": duree_ms,
    }
    ligne = {"schema": "numenia.s67.consolidation.cycle/1", "session": C.SESSION, "mois": C.now_iso()[:7], **stats}
    C.ajouter_jsonl(dirs["cycles"], ligne)
    etat = C.load_json(dirs["etat"], {}) or {}
    etat.update({
        "schema": "numenia.s67.consolidation.etat/1", "session": C.SESSION, "date": C.now_iso(),
        "dernier_cycle": {"jour": jour, "nuit": nuit, "simule": bool(simule), "date": C.now_iso()},
        "n_cycles": len(C.lire_jsonl(dirs["cycles"])),
        "n_souvenirs": len(etat_poids["souvenirs"]), "n_hypotheses": len(etat_hyp["hypotheses"]),
        "criteres": CRITERES,
        "commande": "numenia consolide (planifiable : tache quotidienne apres la journee)",
    })
    C.write_json(dirs["etat"], etat)
    if not simule:
        C.journaliser(
            f"S67-consolidation-nuit-{jour}",
            f"cycle de consolidation execute (jour {jour}, nuit {nuit}) : {rev_s['n_renforces']} souvenirs renforces, "
            f"{rev_s['n_affaiblis']} affaiblis (journalises), {ext['n_nouvelles']} regles extraites proposees en HYPOTHESE, "
            f"{rev_h['n_affaiblies_cette_nuit']} hypotheses affaiblies, reve={'oui' if pensee else 'non'} ; duree {duree_ms} ms",
            [dirs["poids"], dirs["hyp"], dirs["cycles"], dirs["oubli"], dirs["regles"]],
            {"nuit": nuit, "simule": False, "n_renforces": rev_s["n_renforces"], "n_affaiblis": rev_s["n_affaiblis"], "n_regles": ext["n_nouvelles"], "reve": bool(pensee)},
            lab=dirs["lab"],
        )
    return {**ligne, "deja_fait": False}


# ---------------------------------------------------------------------------
# Rejeu accelere de 14 nuits (declare simulation) + courbe publiee
# ---------------------------------------------------------------------------

def simuler_14_nuits(jour: str | None = None, racine=None, lab=None) -> dict:
    """Rejeu accelere de 14 nuits sur la journee reelle : ce n'est PAS 14 jours reels.

    L'etat simule vit dans un dossier separe (par defaut data/lab/s67/simulation_14_nuits)
    pour ne pas ecraser le magasin reel ; la courbe publiee va dans consolidation/courbe.json.
    """
    import shutil

    racine = _racine(racine)
    jour = jour or C.now_iso()[:10]
    if lab is None:
        sim_lab = LAB / "simulation_14_nuits"
        sortie_dir = LAB / "consolidation"
    else:
        sim_lab = Path(lab)
        sortie_dir = sim_lab / "consolidation"
    if sim_lab.exists():
        shutil.rmtree(sim_lab, ignore_errors=True)
    dirs = _dirs(sim_lab)
    dirs["dir"].mkdir(parents=True, exist_ok=True)
    sortie_dir.mkdir(parents=True, exist_ok=True)
    fiche_sim = sim_lab / "fiche_sandbox.yaml"
    src = racine / "data/constructeur/fiche.yaml"
    if src.exists():
        # Base de simulation : fiche reelle sans les hypotheses deja proposees (point de depart neutre).
        fiche_src = C.load_yaml(src, {}) or {}
        fiche_src["hypotheses"] = []
        try:
            import yaml

            fiche_sim.write_text(yaml.safe_dump(fiche_src, allow_unicode=True, sort_keys=False), encoding="utf-8")
        except Exception:
            shutil.copy2(src, fiche_sim)
    points = []
    # Point 0 = reference S65 : poids neutres, aucun cycle.
    etat0 = charger_poids(dirs)
    # Construire les souvenirs a partir de la journee sans appliquer de gain (baseline).
    journee = lire_journee(jour, racine=racine, lab=dirs["lab"])
    base_poids = {"schema": "numenia.s67.consolidation.poids/1", "souvenirs": {}, "strategies": {}}
    _reviser_souvenirs(journee, base_poids, dirs, 0, True, journaliser=False)
    for s in base_poids["souvenirs"].values():
        s["poids_acces"] = 1.0
        s["nuits"] = 0
        s["journal_poids"] = []
    base_acces = mesurer_acces(base_poids, pondere=True, repetitions=15)
    points.append({"nuit": 0, "label": "S65 (poids neutres, reference)", **base_acces})
    # 14 nuits consecutives (horloge simulee : chaque nuit rejoue la journee reelle).
    for n in range(1, 15):
        c = cycle(jour=jour, lab=dirs["lab"], racine=racine, fiche_path=fiche_sim, nuit=n, simule=True, rever_actif=(n == 1), forcer=True)
        p = {"nuit": n, "label": f"nuit {n} (rejeu accelere)", **c["acces_apres"]}
        points.append(p)
    # Resume chiffre
    p0, p14 = points[0], points[-1]
    courbe = {
        "schema": "numenia.s67.consolidation.courbe/1", "session": C.SESSION, "date": C.now_iso(),
        "jour_rejoue": jour,
        "honnetete": "REJEU ACCELERE de 14 nuits sur la journee reelle : ce ne sont pas 14 jours reels ecoules. La courbe montre la dynamique du mecanisme ; le cycle reel quotidien l'alimentera.",
        "criteres": CRITERES,
        "points": points,
        "resume": {
            "rang_premier_utile_S65": p0["utiles"]["rang_premier_moyen"],
            "rang_premier_utile_14_nuits": p14["utiles"]["rang_premier_moyen"],
            "comparaisons_utiles_S65": p0["utiles"]["comparaisons_moyennes"],
            "comparaisons_utiles_14_nuits": p14["utiles"]["comparaisons_moyennes"],
            "rang_premier_inutile_S65": p0["inutiles"]["rang_premier_moyen"],
            "rang_premier_inutile_14_nuits": p14["inutiles"]["rang_premier_moyen"],
            "latence_mediane_ms_S65": p0["latence_mediane_ms"],
            "latence_mediane_ms_14_nuits": p14["latence_mediane_ms"],
            "poids_moyen_utiles_S65": p0["utiles"]["poids_moyen"],
            "poids_moyen_utiles_14_nuits": p14["utiles"]["poids_moyen"],
            "poids_moyen_inutiles_S65": p0["inutiles"]["poids_moyen"],
            "poids_moyen_inutiles_14_nuits": p14["inutiles"]["poids_moyen"],
            "rang_cible_utile_S65": p0["utiles"]["rang_moyen_cible"],
            "rang_cible_utile_14_nuits": p14["utiles"]["rang_moyen_cible"],
            "n_utiles": p0["n_utiles"], "n_inutiles": p0["n_inutiles"],
            "n_evenements_oubli": len(C.lire_jsonl(dirs["oubli"])),
            "n_evenements_oubli_souvenirs": sum(1 for o in C.lire_jsonl(dirs["oubli"]) if o.get("type") == "souvenir_affaibli"),
            "n_evenements_oubli_hypotheses": sum(1 for o in C.lire_jsonl(dirs["oubli"]) if str(o.get("type", "")).startswith("hypothese")),
        },
    }
    C.write_json(sortie_dir / "courbe.json", courbe)
    C.write_json(dirs["courbe"], courbe)
    if lab is None:
        C.journaliser(
            "S67-consolidation-rejeu-14-nuits",
            f"rejeu accelere de 14 nuits sur la journee {jour} (simulation declaree, pas 14 jours reels) : "
            f"rang premier utile {courbe['resume']['rang_premier_utile_S65']} -> {courbe['resume']['rang_premier_utile_14_nuits']}, "
            f"poids utiles {courbe['resume']['poids_moyen_utiles_S65']} -> {courbe['resume']['poids_moyen_utiles_14_nuits']}, "
            f"poids inutiles {courbe['resume']['poids_moyen_inutiles_S65']} -> {courbe['resume']['poids_moyen_inutiles_14_nuits']}",
            [sortie_dir / "courbe.json"],
            {"simulation": True, "jour_rejoue": jour, "resume": courbe["resume"]},
        )
    return courbe


# ---------------------------------------------------------------------------
# Verification / CLI
# ---------------------------------------------------------------------------

def verifier(lab=None) -> dict:
    dirs = _dirs(lab)
    poids = charger_poids(dirs)
    hyp = charger_hypotheses(dirs)
    oubli = C.lire_jsonl(dirs["oubli"])
    regles = C.lire_jsonl(dirs["regles"])
    controles = []
    # V1 : renforcement reel
    utiles = [s for s in poids["souvenirs"].values() if s.get("utile")]
    inutiles = [s for s in poids["souvenirs"].values() if not s.get("utile")]
    ok_renf = bool(utiles) and all(float(s.get("poids_acces", 1.0)) > 1.0 for s in utiles if int(s.get("nuits", 0)) > 0)
    controles.append(C.controle(
        "A-renforcer", "les souvenirs reutilises ou valides ont vu leur poids d'acces augmenter",
        "PASS" if ok_renf else "ECHEC", None if ok_renf else "majeure",
        "Lecture du magasin de poids apres cycle ; comparaison poids > 1.0 pour chaque souvenir utile revise.",
        {"n_utiles": len(utiles), "poids": [(s["id"], s["poids_acces"], s.get("derniere_raison")) for s in utiles[:8]]},
    ))
    # V2 : affaiblissement controle + journalise
    ok_aff = bool(inutiles) and all(float(s.get("poids_acces", 1.0)) < 1.0 for s in inutiles if int(s.get("nuits", 0)) > 0) and all(float(s.get("poids_acces", 0)) >= POIDS_MIN for s in poids["souvenirs"].values())
    journal_aff = [o for o in oubli if o.get("type") == "souvenir_affaibli"]
    ok_journal = len(journal_aff) >= len([s for s in inutiles if int(s.get("nuits", 0)) > 0])
    controles.append(C.controle(
        "A-affaiblir", "les souvenirs inutiles sont affaiblis (jamais supprimes) et chaque affaiblissement est journalise",
        "PASS" if ok_aff and ok_journal else "ECHEC", None if ok_aff and ok_journal else "majeure",
        "Comparaison poids inutiles < 1.0 et >= plancher, comptage des evenements journal_oubli de type souvenir_affaibli, verification qu'aucun souvenir n'a disparu.",
        {"n_inutiles": len(inutiles), "poids": [(s["id"], s["poids_acces"]) for s in inutiles[:8]], "evenements_oubli": len(journal_aff), "tous_conserves": len(poids["souvenirs"]) == len(utiles) + len(inutiles)},
    ))
    # V3 : hypotheses 3 nuits -> cran en moins, jamais durcies (preuve dans le rejeu 14 nuits + etat reel)
    oubli_sim = C.lire_jsonl(dirs["lab"] / "simulation_14_nuits" / "consolidation" / "journal_oubli.jsonl") if dirs["lab"].resolve() == LAB.resolve() else []
    desc = [o for o in (oubli + oubli_sim) if o.get("type") == "hypothese_affaiblie"]
    jamais_conf = all(h.get("statut") != "confirmee" for h in hyp["hypotheses"].values())
    desc_ok = bool(desc) and all(int(o.get("nuits_sans_confirmation", 0)) % 3 == 0 for o in desc) and all(int((o.get("apres") or {}).get("niveau", 99)) < int((o.get("avant") or {}).get("niveau", 0)) for o in desc)
    ok_hyp = desc_ok and jamais_conf and len(hyp["hypotheses"]) > 0
    controles.append(C.controle(
        "A-hypotheses", "une hypothese non confirmee descend d'un cran apres 3 nuits et reste incertaine (jamais durcie par le temps)",
        "PASS" if ok_hyp else "ECHEC", None if ok_hyp else "majeure",
        "Rejeu accelere de 14 nuits (declare simulation) : lecture des evenements hypothese_affaiblie (nuits multiples de 3, niveau -1), verification qu'aucune hypothese n'est devenue confirmee ; etat reel d'une nuit coherent.",
        {"n_hypotheses_reelles": len(hyp["hypotheses"]), "descentes": [(o["id"], o["nuits_sans_confirmation"], o["avant"], o["apres"]) for o in desc[:6]], "aucune_confirmee_par_temps": jamais_conf, "simulation_utilisee": bool(oubli_sim)},
    ))
    # V4 : extraction -> regles proposees en HYPOTHESE, jamais imposees
    try:
        import s64_constructeur as CONS

        if dirs["lab"].resolve() == LAB.resolve():
            fiche = CONS.charger_fiche() or {}
        else:
            fiche = C.load_yaml(dirs["lab"] / "fiche_sandbox.yaml", {}) or {}
        hyps_fiche = [h for h in (fiche.get("hypotheses") or []) if str((h.get("source") or {}).get("type", "")).startswith("pattern_repete")]
    except Exception:
        hyps_fiche = []
    ok_ext = bool(regles) and bool(hyps_fiche) and all(h.get("statut") == "HYPOTHESE" for h in hyps_fiche) and all(r.get("presentee_comme_fait") is False for r in regles)
    controles.append(C.controle(
        "A-extraire", "les patterns repetes deviennent des regles d'experience proposees a la fiche constructeur en HYPOTHESE (jamais imposees)",
        "PASS" if ok_ext else "ECHEC", None if ok_ext else "majeure",
        "Lecture des regles extraites du cycle et de la fiche scellee : statut HYPOTHESE, source pattern_repete_consolidation_S67, presentee_comme_fait=false.",
        {"n_regles": len(regles), "regles": [{"id": r["id"], "condition": r["condition"], "action": r["action"], "support": r["support"]} for r in regles[:5]], "hypotheses_fiche": [(h.get("id"), h.get("champ"), h.get("statut")) for h in hyps_fiche[:5]]},
    ))
    # V5 : reve depose dans l'agenda
    agenda_path = (ROOT / "data/lab/s64/buts/agenda.json") if dirs["lab"].resolve() == LAB.resolve() else (dirs["lab"] / "agenda_interne.json")
    agenda = C.load_json(agenda_path, {}) or {}
    pensees = [b for b in (agenda.get("buts") or []) if b.get("type") == "pensee_de_la_nuit"]
    reves = C.lire_jsonl(dirs["reves"])
    ok_reve = bool(pensees) and bool(reves) and pensees[-1].get("id") == reves[-1].get("id")
    controles.append(C.controle(
        "A-rever", "le reve recombine deux souvenirs lointains et depose une pensee de la nuit dans l'agenda interne",
        "PASS" if ok_reve else "ECHEC", None if ok_reve else "moyenne",
        "Lecture de l'agenda interne et du journal des reves ; verification de l'identifiant commun et des deux sources distinctes.",
        {"n_pensees_agenda": len(pensees), "agenda": C.rel(agenda_path), "derniere": pensees[-1] if pensees else None},
    ))
    # V6 : courbe 14 nuits
    courbe = C.load_json(dirs["courbe"], {}) or {}
    pts = courbe.get("points") or []
    res = courbe.get("resume") or {}
    ok_courbe = len(pts) == 15 and res.get("rang_premier_utile_14_nuits") is not None and res.get("rang_premier_utile_S65") is not None
    gagne = bool(ok_courbe and res["rang_premier_utile_14_nuits"] <= res["rang_premier_utile_S65"] and res["poids_moyen_inutiles_14_nuits"] < res["poids_moyen_inutiles_S65"] and res["poids_moyen_utiles_14_nuits"] > res["poids_moyen_utiles_S65"])
    controles.append(C.controle(
        "A-mesure", "rejeu accelere de 14 nuits : les souvenirs utiles sont accedes plus vite qu'en S65 et les inutiles affaiblis ; courbe publiee",
        "PASS" if gagne else ("DETTE" if ok_courbe else "ECHEC"), None if gagne else ("majeure" if not ok_courbe else "moyenne"),
        "Comparaison point 0 (poids neutres S65) et point 14 : rang moyen, comparaisons, latence, poids moyens ; 15 points publies.",
        {"resume": res, "n_points": len(pts), "honnetete": courbe.get("honnetete")},
        "Si le rang ne baisse pas, verifier la formule de score et les sondes.",
    ))
    ok = all(c["statut"] == "PASS" for c in controles)
    return {"ok": ok, "n_pass": sum(1 for c in controles if c["statut"] == "PASS"), "n_echec": sum(1 for c in controles if c["statut"] == "ECHEC"),
            "n_dette": sum(1 for c in controles if c["statut"] == "DETTE"), "controles": controles}


def main() -> int:
    ap = argparse.ArgumentParser(description="S67 A — consolidation (sommeil de Numenia).")
    ap.add_argument("--cycle", action="store_true", help="execute un cycle reel pour la journee")
    ap.add_argument("--jour", default=None)
    ap.add_argument("--simuler", type=int, default=0, help="rejeu accelere de N nuits (simulation declaree)")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--sans-reve", action="store_true")
    ap.add_argument("--forcer", action="store_true")
    args = ap.parse_args()
    if args.cycle:
        res = cycle(jour=args.jour, rever_actif=not args.sans_reve, forcer=args.forcer)
        print(json.dumps({k: res[k] for k in ("jour", "nuit", "simule", "deja_fait", "renforcer", "affaiblir_souvenirs", "extraire", "hypotheses", "reve", "duree_ms") if k in res}, ensure_ascii=False, indent=1))
    if args.simuler:
        courbe = simuler_14_nuits(jour=args.jour)
        print(json.dumps({"resume": courbe["resume"], "n_points": len(courbe["points"])}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        res = C.partie("A", "La consolidation (le sommeil de Numenia)", "Cycle nocturne reel + rejeu accelere declare de 14 nuits + verification independante des magasins et journaux.", v["controles"], notes=["Rejeu de 14 nuits = simulation declaree sur la journee reelle, pas 14 jours reels."])
        res["courbe"] = C.load_json(CONSOL / "courbe.json", {})
        C.write_json(LAB / "partie_a_consolidation.json", res)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "n_dette": v["n_dette"], "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"], "controles": v["controles"]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.cycle or args.simuler or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
