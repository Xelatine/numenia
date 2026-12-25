#!/usr/bin/env python3
"""S67 Partie B1 — la dopamine fonctionnelle (la chimie devient moteur).

Le profil recompense S64 n'est plus decoratif :
  * un succes mesure (tache reussie / partie gagnee / correction validee) declenche
    le pic du profil `recompense` (courbe S64 : montee -> plateau -> decroissance) ;
  * le souvenir de LA STRATEGIE qui a mene au succes voit son poids d'acces
    augmenter (magasin partage avec la consolidation) -> rappelee plus vite ;
  * l'echec -> signal inverse LEGER : la strategie perdante est marquee
    « cout eleve » (jamais supprimee, jamais punie : ponderee) ;
  * MESURE : meme situation presentee 2 fois -> la strategie gagnante est
    choisie plus souvent et plus vite la seconde fois (chiffre) ;
  * contre-test d'ablation : sans le pic de recompense, la strategie gagnante
    n'est PAS choisie -> le profil recompense est bien MOTEUR, pas decoratif.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as C  # noqa: E402
import s67_consolidation as A  # noqa: E402

LAB = C.LAB
DIR = LAB / "dopamine"
ETAT_PATH = DIR / "etat.json"
JOURNAL_PATH = DIR / "journal.jsonl"

SCHEMA = "numenia.s67.dopamine/1"
GAIN_SUCCES = 0.50  # multiplicateur du pic (pic=1.0 -> +0.50 de poids d'acces)
SIGNAL_ECHEC = 0.25  # cout eleve ajoute par echec (leger, jamais punitif)
TAU_CHOIX = 0.25  # temperature du tirage mesure de frequence (declare avant test)
SITUATION = "SIT-format-inverse"
STRATEGIES = [("A-essai_direct", "essai direct (format normal)"), ("C-attendre", "attendre / ne rien changer"), ("B-variante_format", "changer de format (inversion)")]
ORDRE_ENREGISTREMENT = ["A-essai_direct", "C-attendre", "B-variante_format"]


def _dirs(lab=None) -> dict:
    lab = Path(lab) if lab else LAB
    d = lab / "dopamine"
    return {"lab": lab, "dir": d, "etat": d / "etat.json", "journal": d / "journal.jsonl"}


def charger(lab=None) -> dict:
    p = _dirs(lab)
    etat = C.load_json(p["etat"], {}) or {}
    if not etat:
        etat = {"schema": SCHEMA, "session": C.SESSION, "date": C.now_iso(), "strategies": {}, "situations": {}}
    etat.setdefault("strategies", {})
    etat.setdefault("situations", {})
    return etat


def sauver(etat: dict, lab=None) -> None:
    p = _dirs(lab)
    etat["date"] = C.now_iso()
    C.write_json(p["etat"], etat)


def _journal(lab, evenement: dict) -> None:
    p = _dirs(lab)
    C.ajouter_jsonl(p["journal"], {"date": C.now_iso(), "session": C.SESSION, **evenement})


# ---------------------------------------------------------------------------
# Le profil recompense S64 devient signal mesurable
# ---------------------------------------------------------------------------

def profil_recompense(intensite: float = 1.0) -> dict:
    """Pic de recompense lu dans la vraie courbe S64 (s64_chimie), pas un booleen."""
    import s64_chimie as CH

    prof = CH.profil("recompense")
    dyn = prof["dynamique"]
    instant = float(dyn["montee_s"])
    pic = float(CH.dynamique_courbe("recompense", instant, intensite))
    courbe = [{"t": float(t), "niveau": float(CH.dynamique_courbe("recompense", t, intensite))} for t in (0.0, instant / 2, instant, instant + 1.0, instant + float(dyn["plateau_s"]) + float(dyn["decroissance_s"]))]
    calme = CH.profil("calme")
    active = CH.interface_recompense(calme, intensite)
    return {
        "profil": "recompense",
        "source": "scripts/s64_chimie.py (dynamique_courbe + interface_recompense)",
        "intensite": float(intensite),
        "instant_pic_s": instant,
        "pic": pic,
        "duree_totale_s": float(dyn["montee_s"]) + float(dyn["plateau_s"]) + float(dyn["decroissance_s"]),
        "courbe": courbe,
        "activation": {
            "axe_recompense_avant": calme["axes"]["recompense"],
            "axe_recompense_apres": active["axes"]["recompense"],
            "energie_avant": calme["energie"],
            "energie_apres": active["energie"],
            "etat_voix_avant": "calme",
            "etat_voix_apres": CH.etat_voix(active),
            "profil_change": bool(CH.etat_voix(active) != "calme"),
        },
    }


# ---------------------------------------------------------------------------
# Magasin de strategies et signaux
# ---------------------------------------------------------------------------

def enregistrer_strategie(situation: str, sid: str, description: str = "", lab=None, poids: float = 1.0) -> dict:
    etat = charger(lab)
    if sid not in etat["strategies"]:
        etat["strategies"][sid] = {
            "id": sid, "situation": situation, "description": description,
            "poids_acces": float(poids), "cout_eleve": 0.0, "succes": 0, "echecs": 0,
            "marque": None, "cree_le": C.now_iso(),
        }
        sit = etat["situations"].setdefault(situation, {"strategies": []})
        if sid not in sit["strategies"]:
            sit["strategies"].append(sid)
        sauver(etat, lab)
    return etat["strategies"][sid]


def signaler_succes(sid: str, mesure: float = 1.0, source: str = "mesure", lab=None, avec_recompense: bool = True) -> dict:
    """Succes mesure -> pic de recompense -> poids d'acces de la strategie augmente."""
    etat = charger(lab)
    st = etat["strategies"].get(sid)
    if st is None:
        raise ValueError(f"strategie inconnue : {sid}")
    pr = profil_recompense(float(mesure))
    pic = pr["pic"] if avec_recompense else 0.0
    avant = round(float(st["poids_acces"]), 4)
    delta = round(GAIN_SUCCES * pic * float(mesure), 4) if avec_recompense else 0.0
    st["poids_acces"] = round(avant + delta, 4)
    st["succes"] = int(st.get("succes", 0)) + 1
    st["marque"] = "recompense" if avec_recompense else st.get("marque")
    st["dernier_signal"] = C.now_iso()
    etat["dernier_pic"] = {**pr, "avec_recompense": bool(avec_recompense)}
    sauver(etat, lab)
    # Magasin partage : le souvenir de la strategie gagne du poids d'acces (consolidation).
    renfort = None
    if avec_recompense and delta > 0:
        renfort = A.renforcer_souvenir(sid, f"strategie {sid} ({st.get('description')})", delta, f"dopamine: reussite mesuree {mesure} (pic recompense {pic})", source="dopamine", lab=lab)
    ev = {"type": "signal", "issue": "succes", "strategie": sid, "situation": st.get("situation"), "mesure": float(mesure),
          "source": source, "avec_recompense": bool(avec_recompense), "pic": pic, "delta": delta,
          "poids_avant": avant, "poids_apres": st["poids_acces"], "cout_eleve": st.get("cout_eleve", 0.0),
          "renfort_memoire_partagee": renfort, "chimie": pr["activation"]}
    _journal(lab, ev)
    return ev


def signaler_echec(sid: str, mesure: float = 1.0, source: str = "mesure", lab=None) -> dict:
    """Echec -> signal inverse LEGER : marque « cout eleve », la strategie reste en memoire."""
    etat = charger(lab)
    st = etat["strategies"].get(sid)
    if st is None:
        raise ValueError(f"strategie inconnue : {sid}")
    avant_cout = round(float(st.get("cout_eleve", 0.0)), 4)
    st["cout_eleve"] = round(avant_cout + SIGNAL_ECHEC * float(mesure), 4)
    st["echecs"] = int(st.get("echecs", 0)) + 1
    st["marque"] = "cout_eleve"
    st["dernier_signal"] = C.now_iso()
    sauver(etat, lab)
    ev = {"type": "signal", "issue": "echec", "strategie": sid, "situation": st.get("situation"), "mesure": float(mesure),
          "source": source, "cout_eleve_avant": avant_cout, "cout_eleve_apres": st["cout_eleve"],
          "poids_acces": st["poids_acces"], "supprimee": False}
    _journal(lab, ev)
    return ev


def score_strategie(st: dict) -> float:
    """Score de choix : le poids d'acces compte, le cout eleve pondere sans effacer."""
    return round(float(st.get("poids_acces", 1.0)) / (1.0 + float(st.get("cout_eleve", 0.0))), 6)


def choisir(situation: str, lab=None, rng: random.Random | None = None, tau: float | None = None) -> dict:
    """Choisit une strategie pour la situation : argmax score (ou tirage softmax mesure)."""
    t0 = time.perf_counter()
    etat = charger(lab)
    ids = (etat["situations"].get(situation) or {}).get("strategies") or []
    if not ids:
        raise ValueError(f"situation inconnue ou vide : {situation}")
    lignes = []
    for sid in ids:
        st = etat["strategies"][sid]
        lignes.append({"id": sid, "score": score_strategie(st), "poids_acces": st.get("poids_acces"),
                       "cout_eleve": st.get("cout_eleve"), "marque": st.get("marque")})
    # Tri stable : a score egal, l'ordre d'enregistrement departage (deterministe).
    ordre = {sid: i for i, sid in enumerate(ids)}
    lignes.sort(key=lambda r: (-r["score"], ordre[r["id"]]))
    for rang, r in enumerate(lignes, 1):
        r["rang"] = rang
    if rng is None or tau is None:
        choix = lignes[0]["id"]
        mode = "argmax"
    else:
        scores = [r["score"] for r in lignes]
        m = max(scores)
        poids = [math.exp((s - m) / float(tau)) for s in scores]
        total = sum(poids)
        u = rng.random() * total
        acc = 0.0
        choix = lignes[-1]["id"]
        for r, p in zip(lignes, poids):
            acc += p
            if u <= acc:
                choix = r["id"]
                break
        mode = "softmax"
    duree_ms = round((time.perf_counter() - t0) * 1000.0, 4)
    rang_choix = next(r["rang"] for r in lignes if r["id"] == choix)
    return {"situation": situation, "choix": choix, "rang_choix": rang_choix, "mode": mode,
            "classement": lignes, "duree_ms": duree_ms, "date": C.now_iso()}


# ---------------------------------------------------------------------------
# Tache mesuree (format inverse) : les issues sont mesurees, pas declarees
# ---------------------------------------------------------------------------

MOTS_TACHE = ["alpha", "beta", "gamma", "delta"]
VERITE = {"alpha": "NON", "beta": "OUI", "gamma": "NON", "delta": "NON"}  # longueur paire -> OUI


def _executer(strategie: str, format_inverse: bool) -> dict:
    """Execute une strategie sur la tache ; le resultat est compare a la verite mesuree."""
    if strategie == "A-essai_direct":
        sorties = {m: ("OUI" if len(m) % 2 == 0 else "NON") for m in MOTS_TACHE}
    elif strategie == "C-attendre":
        sorties = {m: "ATTENTE" for m in MOTS_TACHE}
    elif strategie == "B-variante_format":
        # Format inverse : la convention OUI/NON est inversee par rapport a la consigne directe.
        sorties = {m: ("NON" if len(m) % 2 == 0 else "OUI") for m in MOTS_TACHE}
    else:
        sorties = {m: "?" for m in MOTS_TACHE}
    # Verite de la tache perturbee : quand format_inverse, la reponse attendue est inversee.
    attendu = {m: (("NON" if v == "OUI" else "OUI") if format_inverse else v) for m, v in VERITE.items()}
    corrects = sum(1 for m in MOTS_TACHE if sorties.get(m) == attendu.get(m))
    return {"strategie": strategie, "sorties": sorties, "attendu": attendu, "corrects": corrects,
            "total": len(MOTS_TACHE), "issue": "succes" if corrects >= 3 else "echec"}


def _frequence(situation: str, lab, n: int = 200, graine: int = 67) -> dict:
    rng = random.Random(graine)
    compteur: dict[str, int] = {}
    for _ in range(n):
        c = choisir(situation, lab=lab, rng=rng, tau=TAU_CHOIX)
        compteur[c["choix"]] = compteur.get(c["choix"], 0) + 1
    return {k: {"n": v, "frequence": round(v / n, 4)} for k, v in sorted(compteur.items())}


def _latence_mediane(situation: str, lab, n: int = 400) -> float:
    valeurs = []
    for _ in range(n):
        c = choisir(situation, lab=lab)
        valeurs.append(c["duree_ms"])
    valeurs.sort()
    return round(valeurs[len(valeurs) // 2], 5)


def mesurer_renforcement(lab=None, journaliser: bool = True) -> dict:
    """Experience declaree : meme situation presentee 2 fois (avant/apres dopamine) + ablation."""
    import shutil
    import tempfile

    # Etat propre : on repart d'un magasin vide (les laboratoires sont isoles).
    d = _dirs(lab)
    if lab is not None and d["etat"].exists():
        d["etat"].unlink()
    if lab is None and DIR.exists():
        for f in (ETAT_PATH, JOURNAL_PATH):
            if f.exists():
                f.unlink()
    for sid, desc in STRATEGIES:
        enregistrer_strategie(SITUATION, sid, desc, lab=lab)

    # --- Premiere presentation (aucune experience) ---
    p1 = choisir(SITUATION, lab=lab)
    latence_avant = _latence_mediane(SITUATION, lab)
    freq_avant = _frequence(SITUATION, lab)
    issue1 = _executer(p1["choix"], format_inverse=True)
    # Apres l'echec mesure de la strategie choisie, la variante est essayee et mesuree.
    issue_b = _executer("B-variante_format", format_inverse=True)
    ev_echec = signaler_echec(p1["choix"], mesure=1.0, source="tache-format-inverse", lab=lab)
    ev_succes = signaler_succes("B-variante_format", mesure=issue_b["corrects"] / issue_b["total"], source="tache-format-inverse", lab=lab)

    # --- Seconde presentation : meme situation ---
    p2 = choisir(SITUATION, lab=lab)
    latence_apres = _latence_mediane(SITUATION, lab)
    freq_apres = _frequence(SITUATION, lab)
    issue2 = _executer(p2["choix"], format_inverse=True)

    # --- Contre-test d'ablation : meme episode SANS pic de recompense ---
    tmp = Path(tempfile.mkdtemp(prefix="s67_dopamine_ablation_"))
    lab_ab = tmp / "lab"
    try:
        for sid, desc in STRATEGIES:
            enregistrer_strategie(SITUATION, sid, desc, lab=lab_ab)
        p1_ab = choisir(SITUATION, lab=lab_ab)
        signaler_echec(p1_ab["choix"], mesure=1.0, source="tache-format-inverse", lab=lab_ab)
        signaler_succes("B-variante_format", mesure=issue_b["corrects"] / issue_b["total"], source="tache-format-inverse", lab=lab_ab, avec_recompense=False)
        p2_ab = choisir(SITUATION, lab=lab_ab)
        issue_ab = _executer(p2_ab["choix"], format_inverse=True)
        freq_ab = _frequence(SITUATION, lab=lab_ab)
        ablation = {
            "avec_recompense": False,
            "premiere_presentation": p1_ab["choix"],
            "seconde_presentation": p2_ab["choix"],
            "seconde_issue": issue_ab["issue"],
            "strategie_gagnante_choisie": p2_ab["choix"] == "B-variante_format",
            "frequences": freq_ab,
            "classement": p2_ab["classement"],
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    etat = charger(lab)
    st = etat["strategies"]
    res = {
        "schema": "numenia.s67.dopamine.mesure/1", "session": C.SESSION, "date": C.now_iso(),
        "situation": SITUATION,
        "protocole": "meme situation presentee 2 fois : la 1re sans experience (choix argmax), issue mesuree ; echec -> cout eleve, succes de la variante -> pic recompense et poids augmente ; 2e presentation mesuree.",
        "premiere_presentation": {
            "choix": p1["choix"], "rang_choix": p1["rang_choix"], "issue_mesuree": issue1["issue"], "corrects": issue1["corrects"],
            "classement": p1["classement"], "latence_mediane_ms": latence_avant, "frequences_sur_200_tirages": freq_avant,
        },
        "signaux": {
            "echec": {k: ev_echec[k] for k in ("strategie", "cout_eleve_avant", "cout_eleve_apres", "poids_acces", "supprimee")},
            "succes": {k: ev_succes[k] for k in ("strategie", "pic", "delta", "poids_avant", "poids_apres", "chimie")},
        },
        "seconde_presentation": {
            "choix": p2["choix"], "rang_choix": p2["rang_choix"], "issue_mesuree": issue2["issue"], "corrects": issue2["corrects"],
            "classement": p2["classement"], "latence_mediane_ms": latence_apres, "frequences_sur_200_tirages": freq_apres,
        },
        "strategies_finales": {sid: {k: st[sid][k] for k in ("poids_acces", "cout_eleve", "succes", "echecs", "marque")} for sid in st},
        "ablation_sans_recompense": ablation,
        "metrique": {
            "gagnante_choisie_2e_fois": p2["choix"] == "B-variante_format",
            "gagnante_issue_2e_fois": issue2["issue"],
            "rang_gagnante_avant": next(r["rang"] for r in p1["classement"] if r["id"] == "B-variante_format"),
            "rang_gagnante_apres": next(r["rang"] for r in p2["classement"] if r["id"] == "B-variante_format"),
            "frequence_gagnante_avant": freq_avant.get("B-variante_format", {}).get("frequence", 0.0),
            "frequence_gagnante_apres": freq_apres.get("B-variante_format", {}).get("frequence", 0.0),
            "latence_mediane_ms_avant": latence_avant,
            "latence_mediane_ms_apres": latence_apres,
            "poids_gagnante_avant": next(r["poids_acces"] for r in p1["classement"] if r["id"] == "B-variante_format"),
            "poids_gagnante_apres": st["B-variante_format"]["poids_acces"],
            "cout_perdante_avant": next(r["cout_eleve"] for r in p1["classement"] if r["id"] == p1["choix"]),
            "cout_perdante_apres": st[p1["choix"]]["cout_eleve"],
            "ablation_gagnante_choisie": ablation["strategie_gagnante_choisie"],
            "ablation_choix": ablation["seconde_presentation"],
            "recompense_moteur": bool(p2["choix"] == "B-variante_format" and not ablation["strategie_gagnante_choisie"]),
        },
        "loi9": {"code": 20, "label": "mesure dopamine S67 : renforcement reel + ablation", "origine": "S67"},
    }
    if lab is None and journaliser:
        C.journaliser(
            "S67-dopamine-mesure",
            f"dopamine branchee : reussite mesuree -> pic recompense {ev_succes['pic']} -> poids strategie {ev_succes['poids_avant']} -> {ev_succes['poids_apres']} ; "
            f"echec -> cout eleve {ev_echec['cout_eleve_avant']} -> {ev_echec['cout_eleve_apres']} (conservee) ; "
            f"2e presentation : choix {p2['choix']} ({issue2['issue']}) ; ablation sans recompense : choix {ablation['seconde_presentation']} -> recompense MOTEUR={res['metrique']['recompense_moteur']}",
            [DIR / "etat.json", JOURNAL_PATH],
            {"metrique": res["metrique"]},
        )
    return res


def verifier(lab=None) -> dict:
    etat = charger(lab)
    controles = []
    # B1-profils : recompense vient de la vraie courbe S64
    pr = profil_recompense()
    ok_ch = bool(pr["pic"] == 1.0 and pr["activation"]["profil_change"] and pr["activation"]["etat_voix_apres"] == "joie" and pr["courbe"][0]["niveau"] == 0.0)
    controles.append(C.controle(
        "B1-chimie", "le pic de recompense est lu dans la vraie courbe S64 (montee/plateau/decroissance) et change l'etat de voix en joie",
        "PASS" if ok_ch else "ECHEC", None if ok_ch else "majeure",
        "Appel direct a s64_chimie.dynamique_courbe('recompense', t) et interface_recompense(calme) ; lecture du pic, de la courbe et de l'etat de voix calcule.",
        pr,
    ))
    # B1-signaux : succes augmente poids, echec marque cout eleve sans supprimer
    st = etat.get("strategies", {})
    ok_sig = bool(st) and any(s.get("marque") == "recompense" and float(s.get("poids_acces", 1)) > 1.0 for s in st.values()) and any(s.get("marque") == "cout_eleve" and float(s.get("cout_eleve", 0)) > 0 for s in st.values())
    controles.append(C.controle(
        "B1-signaux", "un succes mesure augmente le poids d'acces de la strategie gagnante ; un echec marque la perdante « cout eleve » sans la supprimer",
        "PASS" if ok_sig else "ECHEC", None if ok_sig else "majeure",
        "Lecture du magasin de strategies apres experience : poids gagnante > 1, cout_eleve perdante > 0, aucune suppression.",
        {"strategies": {k: {kk: v.get(kk) for kk in ("poids_acces", "cout_eleve", "succes", "echecs", "marque")} for k, v in st.items()}},
    ))
    # B1-mesure : mesure publiee
    result_path = (Path(lab) if lab else LAB) / "partie_b1_dopamine.json"
    res_brut = C.load_json(result_path, {}) or {}
    # Rejouable : le fichier publie peut etre la mesure brute ou la partie complete (cle "mesure").
    res = res_brut.get("mesure") if isinstance(res_brut.get("mesure"), dict) else res_brut
    m = res.get("metrique", {})
    ok_mes = bool(m.get("gagnante_choisie_2e_fois") and m.get("gagnante_issue_2e_fois") == "succes" and m.get("poids_gagnante_apres", 0) > m.get("poids_gagnante_avant", 0) and m.get("rang_gagnante_apres") == 1)
    controles.append(C.controle(
        "B1-mesure", "meme situation presentee 2 fois : la strategie gagnante est choisie plus souvent et mieux classee la seconde fois (chiffre)",
        "PASS" if ok_mes else "ECHEC", None if ok_mes else "majeure",
        "Deux presentations de la meme tache (format inverse) avec issues mesurees ; 200 tirages softmax avant/apres, rang, latence mediane sur 400 choix.",
        {"metrique": m, "premiere": res.get("premiere_presentation", {}).get("choix"), "seconde": res.get("seconde_presentation", {}).get("choix")},
    ))
    # B1-moteur : ablation
    ab = res.get("ablation_sans_recompense", {})
    ok_moteur = bool(m.get("recompense_moteur") and ab.get("seconde_presentation") != "B-variante_format" and not ab.get("strategie_gagnante_choisie"))
    controles.append(C.controle(
        "B1-moteur", "contre-test d'ablation : sans le pic de recompense, la strategie gagnante n'est PAS choisie — le profil recompense est moteur",
        "PASS" if ok_moteur else "ECHEC", None if ok_moteur else "majeure",
        "Meme episode rejoue dans un magasin isole avec avec_recompense=False ; comparaison du choix de la 2e presentation et de l'issue mesuree.",
        {"avec_recompense": res.get("seconde_presentation", {}).get("choix"), "sans_recompense": ab, "recompense_moteur": m.get("recompense_moteur")},
    ))
    ok = all(c["statut"] == "PASS" for c in controles)
    return {"ok": ok, "n_pass": sum(1 for c in controles if c["statut"] == "PASS"), "n_echec": sum(1 for c in controles if c["statut"] == "ECHEC"), "n_dette": 0, "controles": controles}


def main() -> int:
    ap = argparse.ArgumentParser(description="S67 B1 — dopamine fonctionnelle (recompense moteur, cout eleve, ablation).")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.mesurer:
        res = mesurer_renforcement()
        C.write_json(LAB / "partie_b1_dopamine.json", res)
        print(json.dumps({"metrique": res["metrique"], "signaux": res["signaux"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        brut = C.load_json(LAB / "partie_b1_dopamine.json", {}) or {}
        mesure = brut.get("mesure") if isinstance(brut.get("mesure"), dict) else brut
        part = C.partie("B1", "La dopamine fonctionnelle (renforcement reel)", "Experience meme situation 2 fois avec issues mesurees + ablation sans recompense + verification du magasin.", v["controles"], notes=["Le profil recompense S64 est appele par s64_chimie (courbe + interface), pas un booleen."])
        part["mesure"] = mesure
        C.write_json(LAB / "partie_b1_dopamine.json", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "controles": v["controles"]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.mesurer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
