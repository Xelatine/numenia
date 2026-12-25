#!/usr/bin/env python3
"""S67 Partie C — le compteur d'apprentissage (apprendre vite = mesure).

Metrique centrale du projet :
  * critere ANNONCE AVANT le test (data/lab/s67/compteur/critere.json) :
    maitrise = 10/10 predictions correctes sur 10 sondes tenues a l'ecart
    (vote majoritaire du version space), evalue apres chaque exemple ;
    plafond 60 exemples ; compteur = nombre d'exemples necessaires ;
  * une NOUVELLE regle est tiree a chaque session (jamais vue) : regle =
    predicat sur un mot (parite, longueur, voyelle, double...) ou combinaison
    ET/XOU de deux predicats ; signature + empreinte des mots interdites si
    deja presentes dans l'historique -> jamais deux fois le meme test ;
  * le compteur est publie a chaque session ; s'il ne baisse pas par rapport a
    la session precedente, la stagnation est PUBLIEE (jamais cachee) ;
  * S67 publie le PREMIER compteur (baseline) : aucune session precedente.
"""

from __future__ import annotations

import argparse
import collections
import itertools
import json
import random
import secrets
import sys
import time
from pathlib import Path

V = "aeiouy"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as C  # noqa: E402

LAB = C.LAB
DIR = LAB / "compteur"
CRITERE_PATH = DIR / "critere.json"
BASELINE_PATH = DIR / "baseline.json"
HISTORIQUE_PATH = DIR / "historique.jsonl"

SCHEMA = "numenia.s67.compteur/1"
MAX_EXEMPLES = 60
N_SONDES = 10
SEUIL_MAITRISE = 10  # 10/10

CRITERE = {
    "schema": "numenia.s67.compteur.critere/1",
    "session": C.SESSION,
    "annonce_avant_test": True,
    "tache": "classifier des mots inedits OUI/NON selon une regle jamais vue (predicat simple ou combinaison ET/XOU de deux predicats)",
    "maitrise": f"{SEUIL_MAITRISE}/{N_SONDES} predictions correctes sur {N_SONDES} sondes tenues a l'ecart (jamais montrees comme exemples), vote majoritaire des hypotheses du version space encore consistantes, evalue apres chaque exemple",
    "compteur": "nombre d'exemples necessaires pour atteindre la maitrise (plus petit = apprentissage plus rapide)",
    "plafond": MAX_EXEMPLES,
    "en_cas_de_plafond": f"compteur = {MAX_EXEMPLES}, statut non_maitrise publie tel quel (jamais masque)",
    "nouveaute": "regle tiree avec entropie OS (secrets) ; signature et empreinte des mots interdites si deja dans l'historique (jamais le meme test deux fois)",
    "stagnation": "si compteur >= compteur de la session precedente, stagnation_publiee=true et message explicite",
    "poids_priors": "vote pondere par les acquis d'experience S67 si presents ; baseline = poids neutres 1.0 (aucun acquis sur cette famille)",
    "espace_hypotheses": 36,
}


def _gen_word(rng: random.Random) -> str:
    # 35 % des mots commencent par une voyelle (sinon le predicat commence_voyelle serait toujours faux).
    n = rng.randint(3, 9)
    consonnes = "bcdfghjklmnprstvwxz"
    chars: list[str] = []
    if rng.random() < 0.35:
        chars.append(rng.choice(V))
    while len(chars) < n:
        chars.append(rng.choice(consonnes))
        if len(chars) < n:
            chars.append(rng.choice(V))
    s = "".join(chars)
    if rng.random() < 0.25:
        i = rng.randrange(1, len(s))
        s = s[:i] + s[i] + s[i:]
    return s[:max(3, n)]


def _predicats() -> dict:
    return {
        "paire": lambda m: len(m) % 2 == 0,
        "longueur_ge_6": lambda m: len(m) >= 6,
        "commence_voyelle": lambda m: m[0] in V,
        "finit_voyelle": lambda m: m[-1] in V,
        "lettre_doublee": lambda m: any(m[i] == m[i + 1] for i in range(len(m) - 1)),
        "voyelles_ge_3": lambda m: sum(c in V for c in m) >= 3,
    }


def espace_hypotheses() -> list[dict]:
    """36 hypotheses : 6 predicats simples + 15 ET + 15 XOU."""
    P = _predicats()
    out = []
    for nom, fn in P.items():
        out.append({"nom": nom, "signature": nom, "fn": fn})
    for (a, fa), (b, fb) in itertools.combinations(P.items(), 2):
        out.append({"nom": f"{a} ET {b}", "signature": f"{a}_ET_{b}", "fn": (lambda m, fa=fa, fb=fb: bool(fa(m) and fb(m)))})
        out.append({"nom": f"{a} XOU {b}", "signature": f"{a}_XOU_{b}", "fn": (lambda m, fa=fa, fb=fb: bool(fa(m) != fb(m)))})
    return out


def poids_priors() -> dict:
    """Acquis d'experience S67 (dopamine) -> poids des familles ; baseline = neutres."""
    etat = C.load_json(LAB / "dopamine" / "etat.json", {}) or {}
    priors = {"source": "aucun acquis sur les familles d'hypotheses du compteur : poids neutres 1.0",
              "poids": {}, "neutre": True}
    for sid, st in (etat.get("strategies") or {}).items():
        if str(sid).startswith("COMPTEUR|"):
            priors["poids"][str(sid).split("|", 1)[1]] = float(st.get("poids_acces", 1.0))
    if priors["poids"]:
        priors["neutre"] = False
        priors["source"] = "poids d'acces appris par la dopamine S67 sur les familles du compteur"
    return priors


def _pred(h: dict, mot: str) -> str:
    return "OUI" if h["fn"](mot) else "NON"


def generer_test(rng: random.Random | None = None, signatures_interdites=None, empreintes_interdites=None) -> dict:
    """Tire une regle et un jeu de mots inedits ; refuse toute signature/empreinte deja vue."""
    rng = rng or random.Random(secrets.randbits(64))
    signatures_interdites = set(signatures_interdites or ())
    empreintes_interdites = set(empreintes_interdites or ())
    H = espace_hypotheses()
    regle = None
    for _ in range(200):
        cand = rng.choice(H)
        if cand["signature"] not in signatures_interdites:
            regle = cand
            break
    if regle is None:
        raise RuntimeError("espace de regles epuise pour les signatures interdites")
    pool: list[str] = []
    while len(pool) < 200:
        w = _gen_word(rng)
        if w not in pool:
            pool.append(w)
    probes = pool[:N_SONDES]
    exemple_stream = pool[N_SONDES:]
    empreinte = C.sha256_objet({"regle": regle["signature"], "sondes": probes, "exemples": exemple_stream[:MAX_EXEMPLES]})
    if empreinte in empreintes_interdites:
        # Deja vue : on retire les mots et on recommence (jamais deux fois le meme test).
        return generer_test(rng=rng, signatures_interdites=signatures_interdites | {regle["signature"]}, empreintes_interdites=empreintes_interdites)
    return {"regle": regle, "sondes": probes, "exemples": exemple_stream, "empreinte": empreinte}


def _predire(survivants: list[dict], mot: str, priors: dict) -> tuple[str, float]:
    poids_par_label = {"OUI": 0.0, "NON": 0.0}
    for h in survivants:
        w = float((priors.get("poids") or {}).get(h["signature"], 1.0))
        poids_par_label[_pred(h, mot)] += w
    total = poids_par_label["OUI"] + poids_par_label["NON"]
    pred = "OUI" if poids_par_label["OUI"] >= poids_par_label["NON"] else "NON"
    accord = round(poids_par_label[pred] / total, 4) if total else 0.0
    return pred, accord


def executer_test(test: dict, priors: dict | None = None) -> dict:
    """Compte les exemples jusqu'a maitrise (critere annonce avant le test)."""
    priors = priors or poids_priors()
    regle = test["regle"]
    survivants = espace_hypotheses()
    t0 = time.perf_counter()
    exemples_vus = []
    maitrise = False
    predictions_finales = []
    accord_final = 0.0
    n = 0
    for i in range(MAX_EXEMPLES):
        mot = test["exemples"][i]
        etiquette = _pred(regle, mot)
        n += 1
        avant = len(survivants)
        survivants = [h for h in survivants if _pred(h, mot) == etiquette]
        # Evaluation sur les 10 sondes tenues a l'ecart.
        preds = []
        accords = []
        corrects = 0
        for p in test["sondes"]:
            pred, accord = _predire(survivants, p, priors)
            preds.append({"mot": p, "predit": pred, "attendu": _pred(regle, p)})
            accords.append(accord)
            if pred == _pred(regle, p):
                corrects += 1
        exemples_vus.append({
            "n": n, "mot": mot, "etiquette": etiquette, "hypotheses_avant": avant,
            "hypotheses_apres": len(survivants), "sondes_correctes": corrects,
            "accord_min": round(min(accords), 4) if accords else 0.0,
        })
        if corrects == SEUIL_MAITRISE:
            maitrise = True
            predictions_finales = preds
            accord_final = round(min(accords), 4) if accords else 0.0
            break
    if not predictions_finales:
        predictions_finales = []
        for p in test["sondes"]:
            pred, _ = _predire(survivants, p, priors)
            predictions_finales.append({"mot": p, "predit": pred, "attendu": _pred(regle, p)})
        accord_final = round(min(_predire(survivants, p, priors)[1] for p in test["sondes"]), 4) if survivants else 0.0
    duree_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "compteur": n, "maitrise": maitrise, "statut": "maitrise" if maitrise else "non_maitrise_plafond",
        "n_exemples": n, "n_sondes": len(test["sondes"]),
        "sondes_correctes_finales": sum(1 for p in predictions_finales if p["predit"] == p["attendu"]),
        "accord_min_final": accord_final,
        "hypotheses_survivantes_finales": len(survivants),
        "regle_signature": test["regle"]["signature"], "regle_description": test["regle"]["nom"],
        "empreinte_test": test["empreinte"],
        "sondes": test["sondes"], "predictions_finales": predictions_finales,
        "exemples": exemples_vus, "duree_ms": duree_ms,
        "poids_priors": priors,
    }


def _lire_historique() -> list[dict]:
    return C.lire_jsonl(HISTORIQUE_PATH)


def _comparer(compteur: int, historique: list[dict]) -> dict:
    if not historique:
        return {"precedent": None, "delta": None, "stagne": None, "stagnation_publiee": False,
                "message": "PREMIER compteur (baseline) : aucune session precedente — la stagnation sera publiee si le compteur ne baisse pas a la session suivante."}
    prec = historique[-1]
    delta = int(compteur) - int(prec.get("compteur", compteur))
    stagne = delta >= 0
    return {
        "precedent": {"session": prec.get("session"), "date": prec.get("date"), "compteur": prec.get("compteur"), "test_id": prec.get("test_id")},
        "delta": delta, "stagne": stagne, "stagnation_publiee": stagne,
        "message": (f"STAGNATION PUBLIEE : compteur {compteur} >= precedent {prec.get('compteur')} (delta {delta:+d}) — le moteur ne progresse pas, c'est dit."
                    if stagne else
                    f"PROGRES : compteur {compteur} < precedent {prec.get('compteur')} (delta {delta:+d})."),
    }


def lancer_baseline(graine: int | None = None) -> dict:
    """Annonce le critere AVANT le test, tire un test inedit, execute, publie le baseline."""
    DIR.mkdir(parents=True, exist_ok=True)
    # 1) Critere annonce et ecrit AVANT le test.
    critere = {**CRITERE, "date": C.now_iso()}
    C.write_json(CRITERE_PATH, critere)

    # 2) Test inedit : exclusion de tout ce qui est deja dans l'historique.
    hist = _lire_historique()
    signatures = {h.get("regle_signature") for h in hist}
    empreintes = {h.get("empreinte_test") for h in hist}
    rng = random.Random(graine) if graine is not None else random.Random(secrets.randbits(64))
    test = generer_test(rng=rng, signatures_interdites=signatures, empreintes_interdites=empreintes)
    test_id = "CPT-" + C.now_iso().replace("-", "").replace(":", "").replace("+0000", "")[:15] + "-" + test["regle"]["signature"][:8]
    id_unique = test_id
    k = 1
    while any(h.get("test_id") == id_unique for h in hist):
        k += 1
        id_unique = f"{test_id}-{k}"
    # 3) Test execute ; compteur mesure.
    res = executer_test(test)
    baseline = {
        "schema": SCHEMA, "session": C.SESSION, "date": C.now_iso(), "test_id": id_unique,
        "baseline": True, "critere": critere, "critere_annonce_avant_test": True,
        "regle_signature": test["regle"]["signature"], "regle_description": test["regle"]["nom"],
        "empreinte_test": test["empreinte"], "test_inedit": True,
        "n_hypotheses_initiales": 36,
        **res,
        "historique_comparaison": _comparer(res["compteur"], hist),
        "stagnation_publiee": False if not hist else bool(res["compteur"] >= hist[-1].get("compteur", res["compteur"])),
        "loi9": {"code": 20, "label": "compteur d'apprentissage S67 (baseline)", "origine": "S67"},
    }
    baseline["historique_comparaison"] = _comparer(res["compteur"], hist)
    baseline["stagnation_publiee"] = baseline["historique_comparaison"].get("stagnation_publiee") is True
    C.write_json(BASELINE_PATH, baseline)
    C.ajouter_jsonl(HISTORIQUE_PATH, {
        "schema": SCHEMA, "session": C.SESSION, "date": baseline["date"], "test_id": id_unique,
        "baseline": True, "regle_signature": baseline["regle_signature"], "regle_description": baseline["regle_description"],
        "empreinte_test": baseline["empreinte_test"], "compteur": baseline["compteur"], "maitrise": baseline["maitrise"],
        "statut": baseline["statut"], "sondes_correctes_finales": baseline["sondes_correctes_finales"],
        "stagnation_publiee": baseline["stagnation_publiee"], "message": baseline["historique_comparaison"].get("message"),
    })
    C.journaliser(
        "S67-compteur-apprentissage-baseline",
        f"premier compteur d'apprentissage (baseline) : regle inedite « {baseline['regle_description']} », maitrise en {baseline['compteur']} exemples "
        f"({baseline['sondes_correctes_finales']}/{baseline['n_sondes']} sondes, statut {baseline['statut']}) ; critere annonce avant le test ; "
        f"stagnation={baseline['stagnation_publiee']} (baseline, aucune session precedente)",
        [CRITERE_PATH, BASELINE_PATH, HISTORIQUE_PATH],
        {"compteur": baseline["compteur"], "maitrise": baseline["maitrise"], "regle": baseline["regle_signature"], "test_id": id_unique},
    )
    return baseline


def lancer_session(graine: int | None = None) -> dict:
    """Session suivante (ou baseline si historique vide) : critere reecrit avant, test inedit, stagnation publiee."""
    hist = _lire_historique()
    if not hist:
        return lancer_baseline(graine=graine)
    DIR.mkdir(parents=True, exist_ok=True)
    critere = {**CRITERE, "date": C.now_iso()}
    C.write_json(CRITERE_PATH, critere)
    signatures = {h.get("regle_signature") for h in hist}
    empreintes = {h.get("empreinte_test") for h in hist}
    rng = random.Random(graine) if graine is not None else random.Random(secrets.randbits(64))
    test = generer_test(rng=rng, signatures_interdites=signatures, empreintes_interdites=empreintes)
    test_id = "CPT-" + C.now_iso().replace("-", "").replace(":", "").replace("+0000", "")[:15] + "-" + test["regle"]["signature"][:8]
    id_unique, k = test_id, 1
    while any(h.get("test_id") == id_unique for h in hist):
        k += 1
        id_unique = f"{test_id}-{k}"
    res = executer_test(test)
    comp = _comparer(res["compteur"], hist)
    session = {
        "schema": SCHEMA, "session": C.SESSION, "date": C.now_iso(), "test_id": id_unique,
        "baseline": False, "critere": critere, "critere_annonce_avant_test": True,
        "regle_signature": test["regle"]["signature"], "regle_description": test["regle"]["nom"],
        "empreinte_test": test["empreinte"], "test_inedit": True, "n_hypotheses_initiales": 36,
        **res, "historique_comparaison": comp, "stagnation_publiee": comp.get("stagnation_publiee") is True,
        "loi9": {"code": 20, "label": "compteur d'apprentissage S67 (session)", "origine": "S67"},
    }
    C.write_json(DIR / "dernier.json", session)
    C.ajouter_jsonl(HISTORIQUE_PATH, {
        "schema": SCHEMA, "session": C.SESSION, "date": session["date"], "test_id": id_unique,
        "baseline": False, "regle_signature": session["regle_signature"], "regle_description": session["regle_description"],
        "empreinte_test": session["empreinte_test"], "compteur": session["compteur"], "maitrise": session["maitrise"],
        "statut": session["statut"], "sondes_correctes_finales": session["sondes_correctes_finales"],
        "stagnation_publiee": session["stagnation_publiee"], "message": comp.get("message"),
    })
    C.journaliser(
        "S67-compteur-apprentissage-session",
        f"compteur d'apprentissage : regle inedite « {session['regle_description']} », maitrise en {session['compteur']} exemples "
        f"({session['sondes_correctes_finales']}/{session['n_sondes']} sondes) ; {comp.get('message')}",
        [CRITERE_PATH, DIR / "dernier.json", HISTORIQUE_PATH],
        {"compteur": session["compteur"], "maitrise": session["maitrise"], "stagnation_publiee": session["stagnation_publiee"], "test_id": id_unique},
    )
    return session


def verifier() -> dict:
    critere = C.load_json(CRITERE_PATH, {}) or {}
    baseline = C.load_json(BASELINE_PATH, {}) or {}
    hist = _lire_historique()
    controles = []
    # C-critere : annonce avant le test
    ok_crit = bool(critere.get("annonce_avant_test") and critere.get("date") and baseline.get("critere") and baseline.get("critere", {}).get("date") == critere.get("date") and critere.get("date") <= baseline.get("date", ""))
    controles.append(C.controle(
        "C-critere", "le critere de maitrise (10/10 sondes tenues a l'ecart, plafond 60) est annonce et ecrit AVANT le test",
        "PASS" if ok_crit else "ECHEC", None if ok_crit else "majeure",
        "Comparaison des horodatages et du contenu de critere.json (ecrit avant) et baseline.json ; critere identique dans les deux fichiers.",
        {"critere": critere, "date_baseline": baseline.get("date"), "critere_dans_baseline": bool(baseline.get("critere"))},
    ))
    # C-nouveaute : jamais le meme test deux fois (exclusion effective)
    signatures = {h.get("regle_signature") for h in hist}
    ok_unique = bool(hist) and len(signatures) == len(hist) and all(h.get("regle_signature") != baseline.get("regle_signature") for h in hist[:-1])
    # Contre-test : on interdit toutes les signatures sauf une -> le tirage doit choisir celle-la.
    toutes = [h["signature"] for h in espace_hypotheses()]
    cible = toutes[-1]
    force = generer_test(rng=random.Random(1), signatures_interdites=set(toutes) - {cible})
    ok_exclusion = force["regle"]["signature"] == cible
    controles.append(C.controle(
        "C-nouveaute", "le test est renouvele a chaque session : aucune signature ni empreinte deja vue ; le tirage refuse les signatures interdites",
        "PASS" if ok_unique and ok_exclusion else "ECHEC", None if ok_unique and ok_exclusion else "majeure",
        "Historique : signatures toutes distinctes ; contre-test : 35 signatures interdites sur 36, le tirage doit retourner l'unique signature autorisee.",
        {"n_tests_historique": len(hist), "signatures_uniques": len(signatures), "contre_test_signature": force["regle"]["signature"], "cible": cible, "exclusion_ok": ok_exclusion},
    ))
    # C-apprentissage : compteur mesure, sondes separees des exemples
    ex_mots = {e["mot"] for e in baseline.get("exemples", [])}
    sonde_mots = set(baseline.get("sondes", []))
    disjoint = not (ex_mots & sonde_mots)
    ok_app = bool(baseline.get("compteur", 0) >= 1 and baseline.get("compteur", 999) <= MAX_EXEMPLES and baseline.get("maitrise") is True and baseline.get("sondes_correctes_finales") == SEUIL_MAITRISE and disjoint)
    controles.append(C.controle(
        "C-apprentissage", "le compteur mesure les exemples necessaires jusqu'a la maitrise reelle sur 10 sondes tenues a l'ecart (jamais vues comme exemples)",
        "PASS" if ok_app else "ECHEC", None if ok_app else "majeure",
        "Lecture de la trajectoire : compteur = nombre d'exemples au moment ou 10/10 sondes sont correctes par vote majoritaire du version space ; verification d'absence de recouvrement exemples/sondes.",
        {"compteur": baseline.get("compteur"), "maitrise": baseline.get("maitrise"), "statut": baseline.get("statut"), "sondes_correctes": baseline.get("sondes_correctes_finales"), "exemples_et_sondes_disjoints": disjoint, "regle": baseline.get("regle_description"), "trajectoire": [(e["n"], e["sondes_correctes"], e["hypotheses_apres"]) for e in baseline.get("exemples", [])[:12]]},
    ))
    # C-publie : compteur publie avec comparaison/stagnation
    ok_pub = bool(baseline.get("compteur") is not None and hist and hist[-1].get("test_id") == baseline.get("test_id") and "stagnation_publiee" in baseline and baseline.get("historique_comparaison", {}).get("message"))
    controles.append(C.controle(
        "C-publie", "le compteur est publie (baseline.json + historique.jsonl) avec la regle de stagnation explicite : une stagnation sera publiee, jamais cachee",
        "PASS" if ok_pub else "ECHEC", None if ok_pub else "majeure",
        "Lecture du baseline, de l'historique et du message de comparaison ; baseline marque comme premier compteur sans session precedente.",
        {"compteur": baseline.get("compteur"), "message": baseline.get("historique_comparaison", {}).get("message"), "stagnation_publiee": baseline.get("stagnation_publiee"), "n_historique": len(hist)},
    ))
    ok = all(c["statut"] == "PASS" for c in controles)
    return {"ok": ok, "n_pass": sum(1 for c in controles if c["statut"] == "PASS"), "n_echec": sum(1 for c in controles if c["statut"] == "ECHEC"), "n_dette": 0, "controles": controles}


def main() -> int:
    ap = argparse.ArgumentParser(description="S67 C — compteur d'apprentissage (baseline + historique).")
    ap.add_argument("--baseline", action="store_true", help="lance le premier compteur (critere annonce avant, regle inedite)")
    ap.add_argument("--session", action="store_true", help="lance la session suivante : nouveau test inedit, historique, stagnation publiee")
    ap.add_argument("--forcer", action="store_true", help="autorise --baseline meme si un historique existe (contre-test seulement)")
    ap.add_argument("--graine", type=int, default=None, help="graine deterministe (tests seulement)")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--historique", action="store_true")
    args = ap.parse_args()
    if args.baseline:
        if _lire_historique() and not args.forcer:
            print(json.dumps({"erreur": "historique deja present : --baseline ecraserait le premier compteur ; utiliser --session (nouveau test inedit) ou --forcer pour un contre-test"}, ensure_ascii=False, indent=1))
            return 1
        b = lancer_baseline(graine=args.graine)
        print(json.dumps({k: b[k] for k in ("test_id", "regle_description", "compteur", "maitrise", "statut", "sondes_correctes_finales", "duree_ms", "stagnation_publiee")} | {"message": b["historique_comparaison"].get("message")}, ensure_ascii=False, indent=1))
    if args.session:
        s = lancer_session(graine=args.graine)
        print(json.dumps({k: s[k] for k in ("test_id", "regle_description", "compteur", "maitrise", "statut", "sondes_correctes_finales", "duree_ms", "stagnation_publiee")} | {"message": s["historique_comparaison"].get("message")}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        baseline = C.load_json(BASELINE_PATH, {})
        part = C.partie("C", "Le compteur d'apprentissage (baseline)", "Critere annonce avant test + regle inedite tiree par entropie OS + version space + comptage jusqu'a maitrise ; historique et stagnation.", v["controles"], notes=["S67 publie le PREMIER compteur (baseline) ; les sessions suivantes le feront baisser ou la stagnation sera publiee."])
        part["baseline"] = baseline
        C.write_json(LAB / "partie_c_compteur.json", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "controles": v["controles"]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if args.historique:
        print(json.dumps(_lire_historique(), ensure_ascii=False, indent=1))
    if not (args.baseline or args.verifier or args.historique):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
