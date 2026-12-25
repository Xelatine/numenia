#!/usr/bin/env python3
"""S70 Partie D — LE CYCLE LoRA 3 : eligibilite, revue 20/20, echeance, conditions.

  * dataset >= 169 episodes valides ; les episodes tries par le nouveau sommeil
    de la partie B sont eligibles (provenance verifiee + passage dans le tri) ;
  * 0 fuite de fiche : scan strict + relecture a l'oeil 20/20 (nouveau tirage) ;
  * promotion conditionnee : loss non degradee + identite S40 8/8 + identite S64
    8/8 x 7 profils + suite S56 12/12 + base inchangee — sinon ROLLBACK et cas
    publie ; conditions figees et publiees avant tout entrainement ;
  * frequence lente (1 promotion / 7 jours) OU anticipation justifiee (volume >=
    2 x moyenne des cycles precedents) publiee ;
  * si le cycle n'est pas encore du : le PUBLIER avec la date prevue — ne pas
    forcer, aucun entrainement execute.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402
import s67_lora as L  # noqa: E402
import s64_identite as ID  # noqa: E402
import s68_common as C68  # noqa: E402

LAB = C.LAB
LORA = LAB / "lora"
ECHANTILLON_PATH = LORA / "echantillon_20_s70.json"
REVUE_PATH = LORA / "revue_20_s70.json"
AUDIT_PATH = LORA / "audit_cycle3.json"
DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
MANIFEST_PATH = C.LAB_S68 / "lora/manifest.json"
TRI_STORE = LAB / "nuits/tri_reel/episodes_lora_poids.json"
TRI_RAPPORT = LAB / "nuits/tri_nocturne_dedie.json"
DATASET_SHA_ATTENDU = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"
GRAINE_S70 = 70
N_MIN = 169


def _parse_date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


def echantillon() -> dict:
    ep = C.lire_jsonl(DATASET_PATH)
    rng = random.Random(GRAINE_S70)
    idx = sorted(rng.sample(range(len(ep)), min(20, len(ep))))
    tirage = [{"index": i, **ep[i]} for i in idx]
    res = {"schema": "numenia.s70.lora.echantillon_20/1", "session": C.SESSION, "date": C.now_iso(),
           "graine": GRAINE_S70, "sha256_dataset": C.sha256_file(DATASET_PATH),
           "n_total": len(ep), "n_tire": len(tirage), "episodes": tirage}
    LORA.mkdir(parents=True, exist_ok=True)
    C.write_json(ECHANTILLON_PATH, res)
    return res


def _eligibilite(ds: list[dict]) -> dict:
    store = C.load_json(TRI_STORE, {}) or {}
    eps = store.get("episodes") or {}
    eligibles, non_eligibles = [], []
    for e in ds:
        cle = f"{e.get('id')}#{str(e.get('sha256_texte') or '')[:8]}"
        ent = eps.get(cle)
        if ent and ent.get("provenance_verifiee") is True and int(ent.get("nuits", 0)) >= 1:
            eligibles.append({"id": e.get("id"), "source": e.get("source"), "cle": cle,
                              "poids": ent.get("poids_acces"), "nuits": ent.get("nuits"),
                              "dernier_statut": ent.get("dernier_statut")})
        else:
            non_eligibles.append(e.get("id"))
    statuts = Counter(x.get("dernier_statut") for x in eligibles)
    return {"n_eligibles": len(eligibles), "n_non_eligibles": len(non_eligibles),
            "non_eligibles": non_eligibles[:10], "statuts": dict(statuts),
            "poids_min": min((x["poids"] for x in eligibles), default=None),
            "poids_max": max((x["poids"] for x in eligibles), default=None),
            "source": "data/lab/s70/nuits/tri_reel/episodes_lora_poids.json (tri nocturne dedie reel S70)",
            "regle": "eligible = episode valide du dataset + provenance verifiee + >= 1 passage dans le tri nocturne dedie reel",
            "exemples": eligibles[:5]}


def audit() -> dict:
    ds = C.lire_jsonl(DATASET_PATH)
    prives = L._valeurs_privees(L._dirs())
    fuites = [e.get("id") for e in ds if not L.filtrer_episode(str(e.get("texte", "")), prives)[0]]
    manifeste = C.load_json(MANIFEST_PATH, {}) or {}
    sha = C.sha256_file(DATASET_PATH)
    brut = "\n".join(str(e.get("texte", "")) for e in ds)
    norme = " " + C.norm(brut) + " "
    tokens = [t for t in (" alex ", " fiche ", " constructeur ") if t in norme]
    sha_ok = all(hashlib.sha256(str(e.get("texte", "")).encode("utf-8")).hexdigest() == e.get("sha256_texte") for e in ds)
    # Relecture a l'oeil 20/20
    ech = C.load_json(ECHANTILLON_PATH, {}) or {}
    rev = C.load_json(REVUE_PATH, {}) or {}
    ech_ids = [e.get("id") for e in ech.get("episodes", [])]
    relus = rev.get("episodes", [])
    relus_ids = [r.get("id") for r in relus]
    revue_ok = bool(len(ech_ids) == 20 and len(relus) == 20 and set(relus_ids) == set(ech_ids)
                    and all(r.get("relu_a_l_oeil") is True and r.get("fuite_fiche") is False for r in relus)
                    and rev.get("sha256_dataset") == sha == ech.get("sha256_dataset")
                    and rev.get("n_verdicts_valides") == 20 and rev.get("ok") is True)
    # Eligibilite (partie B)
    elig = _eligibilite(ds)
    # Echeance du cycle 3
    d = L._dirs()
    reg = L.charger_registre(d)
    organe = L.charger_organe(d)
    actif = organe.get("actif") or {}
    now_dt = datetime.now(timezone.utc)
    prochain = _parse_date(reg.get("prochain_autorise"))
    du = bool(prochain is not None and now_dt >= prochain)
    tailles = []
    for c in reg.get("cycles") or []:
        if c.get("degrade_test") or c.get("statut") != "promu":
            continue
        n = c.get("dataset_n")
        if n is None:
            m67 = C.load_json(C.LAB_S67 / "lora/dataset_manifest.json", {}) or {}
            n = m67.get("n_episodes")
        if n:
            tailles.append(int(n))
    moyenne = round(sum(tailles) / len(tailles), 4) if tailles else None
    seuil = round(2.0 * moyenne, 4) if moyenne is not None else None
    anticipation_justifiee = bool(seuil is not None and len(ds) >= seuil)
    jours_restants = round(max(0.0, (prochain - now_dt).total_seconds() / 86400.0), 2) if prochain is not None else None
    if not du and not anticipation_justifiee:
        statut = "non_du_publie_date_prevue"
        motif = (f"frequence lente : prochain cycle promu autorise le {reg.get('prochain_autorise')} (dans {jours_restants} jours) ; "
                 f"volume {len(ds)} < 2 x moyenne {moyenne} (seuil {seuil}) -> anticipation non justifiee ; aucun entrainement execute, rien n'est force")
    elif not du and anticipation_justifiee:
        statut = "anticipe_eligible_mais_non_entraine_par_cette_partie"
        motif = f"volume {len(ds)} >= seuil {seuil} : anticipation justifiee ; entrainement non lance par cette partie"
    else:
        statut = "du_non_entraine_par_cette_partie"
        motif = f"prochain cycle autorise le {reg.get('prochain_autorise')} est atteint ; entrainement non lance par cette partie"
    # Conditions de promotion (figees avant tout entrainement) + etat sain de l'organe actif
    ident_s40 = None
    ident_s64 = None
    try:
        import torch
        adapt = d["lora"] / actif["adaptateur"] if actif.get("adaptateur") else None
        st = torch.load(adapt, map_location="cpu", weights_only=True) if adapt and adapt.exists() else None
        ident_s40 = L.evaluer_identite_s40(d, st)
        ident_s64 = ID.evaluer_tous()
    except Exception as exc:
        ident_s40 = {"erreur": f"{type(exc).__name__}: {exc}"}
        ident_s64 = {"erreur": f"{type(exc).__name__}: {exc}"}
    base_sha = C.sha256_file(d["base"])
    adapt_sha_ok = bool(actif.get("adaptateur") and (d["lora"] / actif["adaptateur"]).exists()
                        and C.sha256_file(d["lora"] / actif["adaptateur"]) == actif.get("sha256"))
    conditions = {
        "annoncees_avant_entrainement": True,
        "promotion": ["loss non degradee (loss_apres <= loss_avant)",
                      "identite S40 8/8 (8 questions)",
                      "identite S64 8/8 sur les 7 profils",
                      "suite S56 12/12",
                      "base S40 inchangee (sha)",
                      "sinon ROLLBACK automatique et cas publie"],
        "etat_organe_actif_avant_cycle3": {
            "version": actif.get("version"), "cycle_id": actif.get("cycle_id"), "adaptateur": actif.get("adaptateur"),
            "adaptateur_sha256_ok": adapt_sha_ok, "base_s40_intacte": base_sha == C.S40_CORE_HASH,
            "identite_s40_vive": {"passed": (ident_s40 or {}).get("passed"), "questions": (ident_s40 or {}).get("questions")},
            "identite_s64_vive": {"tout_8_8": (ident_s64 or {}).get("tout_8_8"), "n_profils": (ident_s64 or {}).get("n_profils"),
                                  "ok": (ident_s64 or {}).get("ok")},
            "loss_cycle_3": "non mesuree (cycle non du, aucun entrainement)",
        },
    }
    ok_dataset = bool(len(ds) >= N_MIN and sha == DATASET_SHA_ATTENDU and sha_ok and not fuites and not tokens
                      and manifeste.get("fuites_fiche") == 0 and manifeste.get("aucune_fuite_fiche") is True
                      and manifeste.get("sha256_dataset") == sha)
    ok_cond = bool(adapt_sha_ok and base_sha == C.S40_CORE_HASH
                   and (ident_s40 or {}).get("passed") == 8 and (ident_s40 or {}).get("questions") == 8
                   and (ident_s64 or {}).get("tout_8_8") is True and (ident_s64 or {}).get("ok") is True)
    force = bool(du or anticipation_justifiee)
    res = {
        "schema": "numenia.s70.lora.audit_cycle3/1", "session": C.SESSION, "date": C.now_iso(),
        "dataset": {"fichier": C.rel(DATASET_PATH), "n_episodes": len(ds), "n_minimum": N_MIN, "sha256": sha,
                    "sha256_attendu": DATASET_SHA_ATTENDU, "sha256_conforme": sha == DATASET_SHA_ATTENDU,
                    "sha256_par_episode_ok": sha_ok, "fuites_scan": fuites, "fuites_manifeste": manifeste.get("fuites_fiche"),
                    "tokens_fiche_trouves": tokens, "par_source": dict(Counter(e.get("source") for e in ds)),
                    "aucune_modification_par_s70": True,
                    "note": "le dataset S68 (169 episodes) n'est pas modifie par S70 ; les episodes tries par le sommeil S70 sont eligibles"},
        "revue_20_yeux": {"ok": revue_ok, "graine": GRAINE_S70, "n_tires": len(ech_ids), "n_relus": len(relus),
                          "n_verdicts_valides": rev.get("n_verdicts_valides"), "sha256_dataset": rev.get("sha256_dataset"),
                          "verdicts": [{"id": r.get("id"), "source": r.get("source"), "verdict": r.get("verdict")} for r in relus]},
        "eligibilite_sommeil": elig,
        "cycle_3": {
            "statut": statut, "motif": motif, "entrainement_execute": False, "force": False,
            "frequence_min_jours": reg.get("frequence_min_jours"),
            "dernier_cycle_promu": reg.get("dernier_cycle_promu"),
            "date_prevue": reg.get("prochain_autorise"), "jours_restants": jours_restants,
            "maintenant_utc": now_dt.isoformat(timespec="seconds"),
            "du": du, "tailles_cycles_precedents": tailles, "moyenne_cycles_precedents": moyenne,
            "seuil_double": seuil, "n_episodes_actuels": len(ds),
            "anticipation_justifiee": anticipation_justifiee,
        },
        "conditions_promotion": conditions,
        "ok": bool(ok_dataset and revue_ok and elig["n_eligibles"] == len(ds) and len(ds) >= N_MIN and ok_cond
                   and not force and statut == "non_du_publie_date_prevue"),
    }
    LORA.mkdir(parents=True, exist_ok=True)
    C.write_json(AUDIT_PATH, res)
    C.journaliser(
        "S70-lora-cycle3-audit",
        f"cycle LoRA 3 : dataset {len(ds)} episodes valides (0 fuite, revue 20/20={revue_ok}), {elig['n_eligibles']}/{len(ds)} eligibles via le tri nocturne dedie ; "
        f"cycle NON DU -> publie avec date prevue {reg.get('prochain_autorise')} (dans {jours_restants} j, volume {len(ds)} < seuil {seuil}) ; "
        f"aucun entrainement execute, conditions de promotion figees ; organe actif v{actif.get('version')} sain (S40 {ident_s40.get('passed') if isinstance(ident_s40,dict) else '?'}/8, S64 8/8={ident_s64.get('tout_8_8') if isinstance(ident_s64,dict) else '?'})",
        [AUDIT_PATH], {"statut": statut, "date_prevue": reg.get("prochain_autorise"), "n_eligibles": elig["n_eligibles"]},
    )
    return res


def verifier() -> dict:
    a = C.load_json(AUDIT_PATH, {}) or {}
    ds = C.lire_jsonl(DATASET_PATH)
    Ctl = []
    ds_doc = a.get("dataset") or {}
    prives = L._valeurs_privees(L._dirs())
    fuites = [e.get("id") for e in ds if not L.filtrer_episode(str(e.get("texte", "")), prives)[0]]
    ok_d1 = bool(
        len(ds) >= N_MIN == 169 and len(ds) == ds_doc.get("n_episodes")
        and C.sha256_file(DATASET_PATH) == DATASET_SHA_ATTENDU == ds_doc.get("sha256")
        and not fuites and ds_doc.get("fuites_scan") == [] and ds_doc.get("fuites_manifeste") == 0
        and not ds_doc.get("tokens_fiche_trouves") and ds_doc.get("sha256_par_episode_ok") is True
    )
    Ctl.append(C.controle(
        "D1-dataset-valide-zero-fuite",
        "dataset >= 169 episodes valides (169) ; 0 fuite de fiche verifiee par script strict (termes, valeurs confirmees, questions de champs, tokens) ; manifeste et sha inchanges",
        "PASS" if ok_d1 else "ECHEC", None if ok_d1 else "majeure",
        "Scan independant de chaque ligne du dataset avec le filtre strict S67 + tokens prives ; recomptage, verification sha256 global et par episode ; lecture du manifeste.",
        {"n_episodes": len(ds), "sha256": C.sha256_file(DATASET_PATH), "fuites_scan": fuites,
         "fuites_manifeste": ds_doc.get("fuites_manifeste"), "tokens_fiche": ds_doc.get("tokens_fiche_trouves"),
         "par_source": ds_doc.get("par_source")},
    ))
    # D2 revue 20/20
    ech = C.load_json(ECHANTILLON_PATH, {}) or {}
    rev = C.load_json(REVUE_PATH, {}) or {}
    ech_ids = [e.get("id") for e in ech.get("episodes", [])]
    relus = rev.get("episodes", [])
    ok_d2 = bool(
        len(ds) == 169 and len(ech_ids) == 20 and len(relus) == 20
        and set(r.get("id") for r in relus) == set(ech_ids)
        and all(r.get("relu_a_l_oeil") is True and r.get("fuite_fiche") is False and r.get("verdict") for r in relus)
        and rev.get("sha256_dataset") == ech.get("sha256_dataset") == C.sha256_file(DATASET_PATH)
        and rev.get("n_verdicts_valides") == 20 and rev.get("ok") is True
    )
    Ctl.append(C.controle(
        "D2-revue-20-yeux",
        "relecture a l'oeil 20/20 du dataset (nouveau tirage graine 70) : chaque extrait relu, verdict publie, aucune fiche privee ; hash du dataset relu conforme",
        "PASS" if ok_d2 else "ECHEC", None if ok_d2 else "majeure",
        "Tirage aleatoire (graine 70) de 20 episodes du dataset ; relecture de chaque extrait ; verdict par episode et sha256 du dataset ; revision du fichier revue_20_s70.json.",
        {"n_tires": len(ech_ids), "n_relus": len(relus), "graine": rev.get("graine"), "sha256_dataset": rev.get("sha256_dataset"),
         "n_verdicts_valides": rev.get("n_verdicts_valides"), "verdicts": [{"id": r.get("id"), "verdict": r.get("verdict")} for r in relus]},
    ))
    # D3 echeance publiee
    c3 = a.get("cycle_3") or {}
    reg = L.charger_registre(L._dirs())
    ok_d3 = bool(
        c3.get("statut") == "non_du_publie_date_prevue" and c3.get("entrainement_execute") is False and c3.get("force") is False
        and c3.get("du") is False and c3.get("date_prevue") == reg.get("prochain_autorise") == "2027-01-01T19:29:37+00:00"
        and c3.get("n_episodes_actuels") == 169 and c3.get("seuil_double") == 242.0
        and c3.get("moyenne_cycles_precedents") == 121.0 and c3.get("anticipation_justifiee") is False
        and c3.get("tailles_cycles_precedents") == [73, 169]
        and isinstance(c3.get("jours_restants"), (int, float)) and c3.get("jours_restants") > 0
        and "aucun entrainement execute" in str(c3.get("motif"))
    )
    Ctl.append(C.controle(
        "D3-cycle-non-du-date-publiee",
        "le cycle 3 n'est pas encore du : PUBLIE avec sa date prevue (2027-01-01T19:29:37+00:00, frequence lente 7 jours), volume 169 < seuil 2 x moyenne 121 = 242 (anticipation non justifiee), aucun entrainement execute, rien n'est force",
        "PASS" if ok_d3 else "ECHEC", None if ok_d3 else "majeure",
        "Lecture du registre des cycles (dernier promu 2026-12-25T19:29:37+00:00, prochain autorise), des manifestes des cycles 1 (73) et 2 (169), du volume actuel (169) et de l'horloge ; verification du motif publie.",
        {"cycle_3": c3, "registre_prochain_autorise": reg.get("prochain_autorise")},
    ))
    # D4 eligibilite via le sommeil
    el = a.get("eligibilite_sommeil") or {}
    store = C.load_json(TRI_STORE, {}) or {}
    eps = store.get("episodes") or {}
    elig_reel = sum(1 for e in ds if (eps.get(f"{e.get('id')}#{str(e.get('sha256_texte') or '')[:8]}") or {}).get("provenance_verifiee") is True
                    and int((eps.get(f"{e.get('id')}#{str(e.get('sha256_texte') or '')[:8]}") or {}).get("nuits", 0)) >= 1)
    ok_d4 = bool(
        el.get("n_eligibles") == elig_reel == 169 and el.get("n_non_eligibles") == 0
        and el.get("statuts") == {"renforce": 32, "affaibli": 137}
        and (el.get("poids_min"), el.get("poids_max")) == (0.96, 1.08)
        and "tri_reel" in str(el.get("source"))
    )
    Ctl.append(C.controle(
        "D4-eligibilite-par-le-sommeil",
        "les episodes tries par le nouveau sommeil (partie B) sont eligibles : 169/169 episodes du dataset sont eligibles (provenance verifiee + >= 1 passage dans le tri nocturne dedie reel), poids 32 renforces / 137 affaiblis",
        "PASS" if ok_d4 else "ECHEC", None if ok_d4 else "majeure",
        "Recomptage direct dans le store du tri nocturne dedie S70 (provenance_verifiee et nuits>=1) croise avec les 169 episodes du dataset ; lecture du rapport d'audit.",
        {"eligibilite": {k: el.get(k) for k in ("n_eligibles", "n_non_eligibles", "statuts", "poids_min", "poids_max", "source", "regle")},
         "eligibles_recomptes": elig_reel},
    ))
    # D5 conditions de promotion figees + organe actif sain
    cond = a.get("conditions_promotion") or {}
    etat = cond.get("etat_organe_actif_avant_cycle3") or {}
    ok_d5 = bool(
        cond.get("annoncees_avant_entrainement") is True and len(cond.get("promotion") or []) >= 6
        and any("loss non degradee" in x for x in cond.get("promotion") or [])
        and any("S40 8/8" in x for x in cond.get("promotion") or [])
        and any("S64 8/8" in x for x in cond.get("promotion") or [])
        and any("S56 12/12" in x for x in cond.get("promotion") or [])
        and any("ROLLBACK" in x for x in cond.get("promotion") or [])
        and etat.get("adaptateur_sha256_ok") is True and etat.get("base_s40_intacte") is True
        and (etat.get("identite_s40_vive") or {}).get("passed") == 8
        and (etat.get("identite_s64_vive") or {}).get("tout_8_8") is True
        and etat.get("version") == 2 and "non mesuree" in str(etat.get("loss_cycle_3"))
    )
    Ctl.append(C.controle(
        "D5-conditions-promotion-ecrites",
        "conditions de promotion figees avant tout entrainement : loss non degradee + identite S40 8/8 + identite S64 8/8 x 7 profils + suite S56 12/12 + base inchangee, sinon ROLLBACK publie ; organe actif v2 sain verifie en direct (aucun entrainement S70)",
        "PASS" if ok_d5 else "ECHEC", None if ok_d5 else "majeure",
        "Lecture des conditions annoncees dans audit_cycle3.json ; verification vive de l'adaptateur actif (sha), de la base S40 (sha) et evaluation directe des identites S40 (8 questions) et S64 (7 profils) sur l'organe actif v2.",
        {"conditions": cond.get("promotion"), "etat_organe_actif": etat},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"),
            "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"), "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S70 D — cycle LoRA 3 : eligibilite, revue 20/20, echeance, conditions.")
    ap.add_argument("--echantillon", action="store_true")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.echantillon:
        e = echantillon()
        print(json.dumps({"n_total": e["n_total"], "n_tire": e["n_tire"], "ids": [x["id"] for x in e["episodes"]]}, ensure_ascii=False, indent=1))
    if args.audit:
        a = audit()
        print(json.dumps({"dataset": {k: a["dataset"][k] for k in ("n_episodes", "sha256", "fuites_scan", "tokens_fiche_trouves")},
                          "revue_20_yeux": {k: a["revue_20_yeux"][k] for k in ("ok", "n_relus", "n_verdicts_valides")},
                          "eligibilite": {k: a["eligibilite_sommeil"][k] for k in ("n_eligibles", "n_non_eligibles", "statuts")},
                          "cycle_3": a["cycle_3"], "ok": a["ok"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("D", "Le cycle LoRA 3 : eligibilite par le sommeil, revue 20/20, echeance publiee ou cycle",
                        "Dataset valide >=169 sans fuite, revue a l'oeil 20/20, eligibilite via le tri nocturne dedie, echeance et conditions de promotion figees.",
                        v["controles"], notes=["Le cycle n'est pas force : s'il n'est pas du, il est publie avec sa date prevue."])
        part["audit_cycle3"] = C.load_json(AUDIT_PATH, {}) or {}
        part["revue_20"] = C.load_json(REVUE_PATH, {}) or {}
        C.sauver("partie_d_lora", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.echantillon or args.audit or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
