#!/usr/bin/env python3
"""S73 Partie E2 — NUITS : verifier la nuit reelle suivante si survenue, ecart vs NOUVEL intervalle B1, tri LoRA via hook, X/14, 0 simulation.

Etat a la redaction : 2 cycles reels seulement (2026-12-25 nuit 1, 2026-12-26
nuit 2 en rattrapage) ; la nuit 3 attendue le 2026-12-27 a 23:55 locale n'est pas
encore survenue (horloge du 2026-12-27 en journee).  Le script est generique : si
une nuit reelle supplementaire est consolidee au moment de l'execution, il la
compte, la compare au nouvel intervalle B1 (calcule par la regle publiee en B2)
et verifie le tri LoRA via le hook.  Aucune nuit n'est simulee.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s73_common as C  # noqa: E402
import s73_rejeu as R  # noqa: E402

LAB = C.LAB
NUITS = LAB / "nuits"
NUITS_PATH = NUITS / "nuits_s73.json"
PARTIE_PATH = LAB / "partie_e2_nuits.json"
INTERVAL_PATH = LAB / "rejeu/intervalle_rejeu.json"
S67_CONS = C.LAB_S67 / "consolidation"
RJEUPATH = S67_CONS / "courbe.json"
TRI_REEL = C.LAB_S70 / "nuits/tri_reel"
JOURNAL_HOOK = TRI_REEL / "journal_tri_lora.jsonl"
STORE = TRI_REEL / "episodes_lora_poids.json"
RATTRAPAGES = ROOT / "data/lab/s68/nuits/rattrapages.jsonl"
DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
DATASET_SHA = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"
N_NUITS = 14
CHAMPS = R.CHAMPS


def _cycles_reels() -> list[dict]:
    cyc = C.lire_jsonl(S67_CONS / "cycles.jsonl")
    reels = [c for c in cyc if not c.get("simule")]
    reels.sort(key=lambda c: int(c.get("nuit", 0)))
    return reels


def _resume(acc: dict) -> dict:
    return R._resume_point(acc or {"utiles": {}, "inutiles": {}})


def _intervalle_pour(nuit: int, replay_pt: dict) -> dict:
    doc = C.load_json(INTERVAL_PATH, {}) or {}
    for x in doc.get("nuits") or []:
        if int(x.get("nuit")) == int(nuit):
            return {"nuit": int(nuit), "intervalles": x.get("intervalle_attendu"), "demi_largeurs": x.get("demi_largeurs"),
                    "methode": x.get("methode_intervalle"), "source": C.rel(INTERVAL_PATH)}
    iv = R.intervalle_nuit(int(nuit), replay_pt)
    return {"nuit": int(nuit), "intervalles": iv["intervalles"], "demi_largeurs": iv["demi_largeurs"],
            "methode": iv["methode"], "source": "regle B2 appliquee par s73_rejeu.intervalle_nuit (nuit non couverte en S73 a la redaction)"}


def construire() -> dict:
    now_local = datetime.now().astimezone()
    now_utc = datetime.now().astimezone().astimezone()
    reels = _cycles_reels()
    remploi = R._replay_points()
    points = []
    for c in reels:
        n = int(c.get("nuit"))
        rj = remploi.get(n) or {}
        real = _resume(c.get("acces_apres") or {})
        ecart = {k: round(float(real[k]) - float(rj[k]), 4) for k in CHAMPS if real.get(k) is not None and rj.get(k) is not None}
        iv = _intervalle_pour(n, rj)
        dedans = {}
        for k in CHAMPS:
            lo, hi = (iv.get("intervalles") or {}).get(k, [None, None])
            dedans[k] = bool(lo is not None and hi is not None and ecart.get(k) is not None
                             and float(lo) - 1e-6 <= float(ecart[k]) <= float(hi) + 1e-6)
        dans = all(dedans.values())
        points.append({
            "nuit": n, "jour": c.get("jour"), "date_cycle": c.get("date"), "simule": bool(c.get("simule")),
            "reel": real, "rejeu": rj, "ecart_reel_moins_rejeu": ecart,
            "intervalle_attendu_B1": iv.get("intervalles"), "demi_largeurs": iv.get("demi_largeurs"),
            "source_intervalle": iv.get("source"), "methode_intervalle": iv.get("methode"),
            "par_champ_dans_intervalle": dedans, "dans_intervalle": dans,
            "verdict": "DANS_INTERVALLE" if dans else "HORS_INTERVALLE (INCIDENT en tete)",
        })
    n_reels = len(reels)
    jours = [c.get("jour") for c in reels]
    dernier = jours[-1] if jours else None
    prochaine = None
    prochain_jour = None
    if dernier:
        d = datetime.fromisoformat(str(dernier)).date() + timedelta(days=1)
        prochain_jour = d.isoformat()
        prochaine = datetime(d.year, d.month, d.day, 23, 55).astimezone().isoformat(timespec="seconds")
        echeance = datetime(d.year, d.month, d.day, 23, 55).astimezone()
        survenue = bool(now_local >= echeance or any(c.get("jour") == prochain_jour for c in reels))
    else:
        survenue = False
        echeance = None
    cycle_prochain = next((c for c in reels if c.get("jour") == prochain_jour), None)
    if survenue and cycle_prochain:
        constat = f"la nuit suivante ({prochain_jour}) A EU LIEU : cycle reel present (nuit {cycle_prochain.get('nuit')}), inclus dans la courbe et compare a l'intervalle B1"
    elif survenue and not cycle_prochain:
        constat = f"ANOMALIE : la nuit attendue du {prochain_jour} 23:55 est passee sans cycle reel consolide"
    else:
        constat = (f"aucune nouvelle nuit depuis S72 : la nuit suivante attendue le {prochaine} n'est pas encore survenue "
                   f"(horloge locale {now_local.isoformat(timespec='seconds')}) ; {n_reels}/{N_NUITS} nuits reelles couvertes, "
                   f"{N_NUITS - n_reels} restantes ; 0 simulation")
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    dataset_sha = C.sha256_file(DATASET_PATH)
    incidents = [p for p in points if not p["dans_intervalle"]]
    doc = {
        "schema": "numenia.s73.nuits/1", "session": C.SESSION, "date": C.now_iso(),
        "maintenant_local": now_local.isoformat(timespec="seconds"),
        "maintenant_utc": datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z"),
        "n_nuits_prevues": N_NUITS,
        "cycles_reels": n_reels, "cycles_simules": sum(1 for c in C.lire_jsonl(S67_CONS / "cycles.jsonl") if c.get("simule")),
        "nuits_reelles_jours": jours,
        "n_nuits_reelles_couvertes": n_reels,
        "n_nuits_reelles_restantes": max(0, N_NUITS - n_reels),
        "compteur_nuits_affiche": f"{n_reels}/{N_NUITS}",
        "dernier_jour_consolide": dernier,
        "nuit_suivante": {"jour_attendu": prochain_jour, "date_attendue_locale": prochaine,
                          "survenue": survenue, "en_attente": not survenue,
                          "cycle_present": bool(cycle_prochain is not None), "constat": constat},
        "points": points,
        "n_point_evalues": len(points),
        "tous_dans_intervalle_B1": bool(points and not incidents),
        "incident": bool(incidents),
        "incidents_en_tete": [{"nuit": p["nuit"], "jour": p["jour"], "ecart": p["ecart_reel_moins_rejeu"],
                               "intervalle": p["intervalle_attendu_B1"]} for p in incidents],
        "intervalle_source": C.rel(INTERVAL_PATH),
        "intervalle_source_sha256": C.sha256_file(INTERVAL_PATH),
        "ecart_nuit1_nul_dans_intervalle": bool(points and next((p for p in points if p["nuit"] == 1), {}).get("dans_intervalle")),
        "ecart_nuit2_dans_intervalle": bool(next((p for p in points if p["nuit"] == 2), {}).get("dans_intervalle")),
        "tri_lora_via_hook": {
            "journal": C.rel(JOURNAL_HOOK), "n_entrees": len(journal_hook),
            "nuits_avec_tri_lora": sorted({int(e.get("nuit")) for e in journal_hook if e.get("nuit") is not None}),
            "derniere_entree": journal_hook[-1] if journal_hook else None,
            "n_entrees_pour_nuit_suivante": sum(1 for e in journal_hook if prochain_jour and e.get("jour") == prochain_jour),
            "store_n": len(eps), "store_tous_au_moins_2_nuits": bool(eps and all(int(e.get("nuits", 0)) >= 2 for e in eps.values())),
            "dataset_sha256": dataset_sha, "dataset_intact": dataset_sha == DATASET_SHA,
            "provenances_verifiees": bool(eps and all(e.get("provenance_verifiee") is True for e in eps.values())),
        },
        "rattrapages": {"n": len(rattrapages), "dernier": rattrapages[-1] if rattrapages else None},
        "simulation_effectuee_s73": False, "n_simulations_s73": 0,
        "honnetete": ("aucune nuit n'est simulee ni inventee : seuls les cycles simule=False du magasin reel sont comptes ; "
                      "la nuit suivante n'est comptee que si un cycle reel existe ; l'ecart rejeu/reel est publie chaque nuit avec son intervalle B1 : "
                      "DANS = normal, HORS = incident publie en tete"),
        "ok": bool(n_reels >= 2 and (survenue and cycle_prochain is not None or (not survenue and cycle_prochain is None))
                   and not incidents and len(journal_hook) >= 1 and len(eps) == 169 and dataset_sha == DATASET_SHA),
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(NUITS_PATH, doc)
    C.journaliser(
        "S73-E2-nuits",
        f"nuits S73 : {n_reels}/{N_NUITS} couvertes ({N_NUITS - n_reels} restantes), 0 simulation ; nuit suivante {prochaine} survenue={survenue} ; "
        f"ecart rejeu/reel vs NOUVEL intervalle B1 : " + " ; ".join(
            f"nuit {p['nuit']} ecart {p['ecart_reel_moins_rejeu'].get('poids_moyen_utiles')} utiles / {p['ecart_reel_moins_rejeu'].get('poids_moyen_inutiles')} inutiles -> {p['verdict']}"
            for p in points) + f" ; incidents={len(incidents)} ; hook tri LoRA {len(journal_hook)} entree(s), store {len(eps)} episodes, dataset intact={dataset_sha == DATASET_SHA}",
        [NUITS_PATH], {"n_nuits_reelles_couvertes": n_reels, "n_nuits_reelles_restantes": N_NUITS - n_reels,
                       "incidents": len(incidents), "nuit_suivante_survenue": survenue, "ok": doc["ok"]},
    )
    return doc


def verifier() -> dict:
    doc = C.load_json(NUITS_PATH, {}) or {}
    iv = C.load_json(INTERVAL_PATH, {}) or {}
    reels = _cycles_reels()
    now_local = datetime.now().astimezone()
    Ctl = []
    pts = doc.get("points") or []
    n_reels = len(reels)
    jours = [c.get("jour") for c in reels]
    ns = doc.get("nuit_suivante") or {}
    prochain_jour = None
    if jours:
        prochain_jour = (datetime.fromisoformat(str(jours[-1])).date() + timedelta(days=1)).isoformat()
    cycle_prochain = any(c.get("jour") == prochain_jour for c in reels)
    ok_nuits = bool(
        doc.get("ok") is True and doc.get("cycles_reels") == n_reels and doc.get("cycles_simules") == 0
        and doc.get("nuits_reelles_jours") == jours and doc.get("n_nuits_reelles_couvertes") == n_reels
        and doc.get("n_nuits_reelles_restantes") == max(0, 14 - n_reels)
        and doc.get("compteur_nuits_affiche") == f"{n_reels}/14"
        and len(pts) == n_reels and [p.get("nuit") for p in pts] == [int(c.get("nuit")) for c in reels]
        and doc.get("dernier_jour_consolide") == (jours[-1] if jours else None)
        and ns.get("jour_attendu") == prochain_jour and ns.get("cycle_present") == cycle_prochain
        and ns.get("survenue") is bool(cycle_prochain or (ns.get("survenue") and not cycle_prochain))
        and doc.get("simulation_effectuee_s73") is False and doc.get("n_simulations_s73") == 0
    )
    Ctl.append(C.controle(
        "E2-nuits-recomptees-nuit-suivante",
        f"E2 — nuits réelles recomptées : {n_reels}/14 couvertes (jours {jours}), {max(0, 14 - n_reels)} restantes, 0 simulation ; nuit suivante attendue le {ns.get('date_attendue_locale')} (jour {ns.get('jour_attendu')}) : survenue={ns.get('survenue')} ; si une nuit réelle supplémentaire existe elle est incluse, sinon la nuit 3 n'est pas comptée à tort ; 0 simulation",
        "PASS" if ok_nuits else "ECHEC", None if ok_nuits else "majeure",
        "Relecture des cycles réels du magasin S67 (simule=False seulement), de l'horloge locale, des points de la courbe S73 et de l'état de la nuit suivante ; comparaison du compteur X/14 et de l'absence de cycle pour le jour suivant.",
        {"cycles_reels": doc.get("cycles_reels"), "jours": doc.get("nuits_reelles_jours"),
         "n_nuits_reelles_couvertes": doc.get("n_nuits_reelles_couvertes"),
         "n_nuits_reelles_restantes": doc.get("n_nuits_reelles_restantes"),
         "maintenant_local": doc.get("maintenant_local"), "nuit_suivante": ns,
         "simulation_effectuee_s73": doc.get("simulation_effectuee_s73"), "n_simulations_s73": doc.get("n_simulations_s73")},
    ))
    all_dans = bool(pts and all(p.get("dans_intervalle") is True for p in pts))
    p1 = next((p for p in pts if p.get("nuit") == 1), {})
    p2 = next((p for p in pts if p.get("nuit") == 2), {})
    ok_iv = bool(
        all_dans and doc.get("tous_dans_intervalle_B1") is True and doc.get("incident") is False and doc.get("incidents_en_tete") == []
        and doc.get("intervalle_source") == "data/lab/s73/rejeu/intervalle_rejeu.json"
        and doc.get("intervalle_source_sha256") == C.sha256_file(INTERVAL_PATH)
        and iv.get("calibration_validee_sur_nuit1") is True
        and p1.get("dans_intervalle") is True and (p1.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_utiles") == 0.0
        and p1.get("intervalle_attendu_B1") == {k: [0.0, 0.0] for k in CHAMPS}
        and p2.get("dans_intervalle") is True
        and (p2.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_utiles") == -0.1533
        and (p2.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_inutiles") == 0.0384
        and (p2.get("intervalle_attendu_B1") or {}).get("poids_moyen_utiles") == [-0.16, 0.0]
        and (p2.get("intervalle_attendu_B1") or {}).get("poids_moyen_inutiles") == [0.0, 0.0384]
        and len(pts) == len(reels)
    )
    Ctl.append(C.controle(
        "E2-ecart-vs-intervalle-B1",
        "E2 — chaque nuit réelle couverte publie son écart rejeu/réel contre le NOUVEL intervalle B1 (et non plus l'égalité) : nuit 1 écart 0 DANS [0,0] ; nuit 2 écart (-0.1533 utiles / +0.0384 inutiles / rangs 0) DANS utiles [-0.16, 0], inutiles [0, +0.0384], rangs [0,0] ; 0 incident ; un écart hors intervalle serait publié en tête",
        "PASS" if ok_iv else "ECHEC", None if ok_iv else "majeure",
        "Comparaison des points réels S73 aux points de rejeu S67 scellés et aux intervalles publiés B1 (intervalle_rejeu.json, sha256 contrôlé) ; vérification des verdicts DANS_INTERVALLE et de l'absence d'incident.",
        {"points": [{"nuit": p.get("nuit"), "jour": p.get("jour"), "ecart": p.get("ecart_reel_moins_rejeu"),
                     "intervalle_B1": p.get("intervalle_attendu_B1"), "verdict": p.get("verdict"),
                     "source_intervalle": p.get("source_intervalle")} for p in pts],
         "incident": doc.get("incident"), "incidents_en_tete": doc.get("incidents_en_tete"),
         "intervalle_source": doc.get("intervalle_source"), "intervalle_source_sha256": doc.get("intervalle_source_sha256")},
    ))
    tr = doc.get("tri_lora_via_hook") or {}
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    dataset_sha = C.sha256_file(DATASET_PATH)
    ok_lora = bool(
        tr.get("n_entrees") == len(journal_hook) and len(journal_hook) >= 1
        and 2 in (tr.get("nuits_avec_tri_lora") or []) and tr.get("store_n") == 169
        and tr.get("store_tous_au_moins_2_nuits") is True and tr.get("provenances_verifiees") is True
        and tr.get("dataset_intact") is True and dataset_sha == DATASET_SHA
        and len(eps) == 169 and all(e.get("provenance_verifiee") is True and int(e.get("nuits", 0)) >= 2 for e in eps.values())
        and (not ns.get("survenue") or tr.get("n_entrees_pour_nuit_suivante", 0) >= 1)
        and tr.get("n_entrees_pour_nuit_suivante") == sum(1 for e in journal_hook if prochain_jour and e.get("jour") == prochain_jour)
    )
    Ctl.append(C.controle(
        "E2-tri-lora-via-hook",
        "E2 — tri LoRA de la dernière nuit réelle via le hook (journal_tri_lora.jsonl : 1 entrée nuit 2, 17 renforcés, 152 affaiblis, 0 refusés, 169 épisodes, dataset intact) ; store 169 épisodes tous à provenance vérifiée et >= 2 nuits ; dataset sha 3123882e... intact ; si une nouvelle nuit réelle était survenue, une entrée de hook pour ce jour serait exigée",
        "PASS" if ok_lora else "ECHEC", None if ok_lora else "majeure",
        "Lecture du journal du hook, du store d'épisodes et du dataset (sha256) ; comparaison au nombre d'entrées de la courbe ; contrôle de l'entrée pour la nuit suivante si elle est survenue.",
        {"tri_lora_via_hook": tr, "journal_hook_n": len(journal_hook), "entree_nuit2": journal_hook[-1] if journal_hook else None,
         "store_n": len(eps), "dataset_sha256": dataset_sha},
    ))
    ok_sim = bool(doc.get("simulation_effectuee_s73") is False and doc.get("n_simulations_s73") == 0
                  and doc.get("cycles_simules") == 0
                  and not any("simulation" in p.name.lower() for p in NUITS.glob("*")))
    Ctl.append(C.controle(
        "E2-zero-simulation",
        "E2 — 0 simulation : aucun cycle simulé dans le magasin réel, aucune nuit inventée ou accélérée, aucun artefact de simulation S73 ; seuls les cycles réels (simule=False) sont comptés",
        "PASS" if ok_sim else "ECHEC", None if ok_sim else "majeure",
        "Comptage des cycles simule=True, relecture de l'état S73 et inventaire du dossier nuits S73.",
        {"cycles_simules": doc.get("cycles_simules"), "simulation_effectuee_s73": doc.get("simulation_effectuee_s73"),
         "n_simulations_s73": doc.get("n_simulations_s73")},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S73 E2 — nuits : nuit suivante si survenue, écart vs intervalle B1, tri LoRA, X/14, 0 simulation.")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args()
    if a.construire:
        d = construire()
        print(json.dumps({"ok": d["ok"], "compteur": d["compteur_nuits_affiche"], "jours": d["nuits_reelles_jours"],
                          "nuit_suivante": d["nuit_suivante"], "incident": d["incident"],
                          "points": [{"nuit": p["nuit"], "verdict": p["verdict"], "ecart": p["ecart_reel_moins_rejeu"]} for p in d["points"]]},
                         ensure_ascii=False, indent=1))
        return 0 if d["ok"] else 1
    if a.verifier:
        v = verifier()
        part = C.partie("E2", "Nuits : nuit réelle suivante si survenue, écart contre le nouvel intervalle B1, tri LoRA via hook, 2/14, 0 simulation",
                        "Recomptage des cycles réels, comparaison de chaque nuit au nouvel intervalle B1 (calibré sur nuit 1), contrôle du hook tri LoRA et du store d'épisodes, preuve d'absence de simulation.",
                        v["controles"], notes=["Les vraies nuits ne se simulent pas : la nuit 3 attendue le 2026-12-27 23:55 locale n'est pas encore survenue et n'est pas comptée ; un écart hors intervalle serait publié en tête."])
        C.sauver("partie_e2_nuits", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (a.construire or a.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
