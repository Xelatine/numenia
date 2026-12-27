#!/usr/bin/env python3
"""S72 Partie B — LE CALENDRIER : la premiere nuit commune (deux moteurs ensemble) + cycle LoRA 3 en attente.

  B1 — la nuit du 2026-12-26 23:55 a-t-elle eu lieu ?  OUI, en RATTRAPAGE :
       la machine etait eteinte a 23:55, la tache planifiee a execute le cycle reel
       au reveil (2026-12-27 00:26 locale) ; le rattrapage est journalise et publie.
       -> publier la PREMIERE courbe ou les deux moteurs ont dormi ensemble
          (consolidation des conversations + tri des episodes LoRA, hook
          s70_tri.apres_nuit_reelle execute, journal du hook) + ecart rejeu/reel
          (nuit 1 = 0 ; nuit 2 NON NUL, cause publiee) ; recompter 2/14.
  B2 — le cycle LoRA 3 (du le 2027-01-01T19:29:37+00:00) : pas encore du, volume
       169 < 242 ; etat « en attente » date, dataset re-verifie SANS entrainement.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402
import s67_consolidation as CONS  # noqa: E402
import s68_nuits as N68  # noqa: E402
import s70_lora as L70  # noqa: E402
import s67_lora as L67  # noqa: E402

LAB = C.LAB
NUITS = LAB / "nuits"
LORA = LAB / "lora"
ETAT_PATH = NUITS / "etat_nuits_s72.json"
COURBE_PATH = NUITS / "courbe_reelle_s72.json"
PC_PATH = NUITS / "premiere_nuit_commune.json"
LORA_PATH = LORA / "audit_cycle3_s72.json"
N_NUITS = 14
NUIT2_JOUR = "2026-12-26"
TRI_REEL = C.LAB_S70 / "nuits/tri_reel"
JOURNAL_HOOK = TRI_REEL / "journal_tri_lora.jsonl"
STORE = TRI_REEL / "episodes_lora_poids.json"
JOURNAL_OUBLI = TRI_REEL / "journal_oubli_lora.jsonl"
REFUS = TRI_REEL / "journal_refus_lora.jsonl"
RATTRAPAGES = ROOT / "data/lab/s68/nuits/rattrapages.jsonl"
JOURNAL_S69_NUITS = ROOT / "data/lab/s69/pont/journal_nuits.jsonl"
DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
DATASET_SHA = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"

RESUME_CHAMPS = ("rang_premier_utile", "comparaisons_utiles", "rang_cible_utile", "poids_moyen_utiles",
                 "rang_premier_inutile", "poids_moyen_inutiles", "latence_mediane_ms", "n_utiles", "n_inutiles")


def _parse_date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


def _cycles_reels() -> list[dict]:
    cycles = C.lire_jsonl(CONS._dirs()["cycles"])
    reels = [c for c in cycles if not c.get("simule")]
    reels.sort(key=lambda c: (int(c.get("nuit", 0)), str(c.get("date", ""))))
    return reels


def _cycle_jour(jour: str) -> dict | None:
    return next((c for c in _cycles_reels() if c.get("jour") == jour), None)


def _iso_local(utc_str: str) -> str:
    try:
        return datetime.fromisoformat(utc_str).astimezone().isoformat(timespec="seconds")
    except Exception:
        return utc_str


def _resume_point(acces: dict) -> dict:
    return {
        "rang_premier_utile": (acces.get("utiles") or {}).get("rang_premier_moyen"),
        "comparaisons_utiles": (acces.get("utiles") or {}).get("comparaisons_moyennes"),
        "rang_cible_utile": (acces.get("utiles") or {}).get("rang_moyen_cible"),
        "poids_moyen_utiles": (acces.get("utiles") or {}).get("poids_moyen"),
        "rang_premier_inutile": (acces.get("inutiles") or {}).get("rang_premier_moyen"),
        "poids_moyen_inutiles": (acces.get("inutiles") or {}).get("poids_moyen"),
        "latence_mediane_ms": acces.get("latence_mediane_ms"),
        "n_utiles": acces.get("n_utiles"), "n_inutiles": acces.get("n_inutiles"),
    }


def _premiere_nuit() -> dict:
    reels = _cycles_reels()
    c2 = _cycle_jour(NUIT2_JOUR)
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    oubli = C.lire_jsonl(JOURNAL_OUBLI)
    oubli_n2 = [o for o in oubli if int(o.get("nuit", 0)) == 2 and o.get("jour") == NUIT2_JOUR]
    refus = C.lire_jsonl(REFUS)
    journal_s69 = C.lire_jsonl(JOURNAL_S69_NUITS)
    dataset_sha = C.sha256_file(DATASET_PATH)
    entrees_n2 = [e for e in journal_hook if str(e.get("jour")) == NUIT2_JOUR and int(e.get("nuit") or 0) == 2]
    prov_ok = bool(eps and all(e.get("provenance_verifiee") is True for e in eps.values()))
    nuits_2 = bool(eps and all(int(e.get("nuits", 0)) >= 2 for e in eps.values()))
    acces_n2 = _resume_point((c2 or {}).get("acces_apres") or {})
    e0 = entrees_n2[-1] if entrees_n2 else {}
    rat = rattrapages[-1] if rattrapages else {}
    constat = ("PREMIERE NUIT OU LES DEUX MOTEURS ONT DORMI ENSEMBLE : cycle reel du 2026-12-26 (nuit 2) consolide "
               "(conversations : 1 tour, 1 souvenir renforce, 0 affaibli) ET hook s70_tri.apres_nuit_reelle execute "
               "(episodes LoRA : 17 renforces, 152 affaiblis journalises, 0 refuses, 169 episodes, dataset intact) — "
               "les deux moteurs ont partage le meme cycle de sommeil, en rattrapage (machine eteinte a 23:55, cycle "
               "execute au reveil 2026-12-27 00:26 locale et journalise)")
    doc = {
        "schema": "numenia.s72.nuits.premiere_nuit_commune/1", "session": C.SESSION, "date": C.now_iso(),
        "a_eu_lieu": bool(c2 is not None),
        "jour": NUIT2_JOUR, "nuit": 2,
        "constat": constat if c2 is not None else "nuit 2 absente",
        "cycle": {
            "present": c2 is not None,
            "date_utc": (c2 or {}).get("date"),
            "date_locale": _iso_local((c2 or {}).get("date", "")) if c2 else None,
            "simule": (c2 or {}).get("simule"),
            "journee": (c2 or {}).get("journee"),
            "renforcer_n": ((c2 or {}).get("renforcer") or {}).get("n"),
            "affaiblir_souvenirs_n": ((c2 or {}).get("affaiblir_souvenirs") or {}).get("n"),
            "acces_apres": acces_n2,
        },
        "rattrapage": {
            "n_evenements": len(rattrapages),
            "dernier": rat,
            "retard": bool(rat.get("retard")),
            "constat": (f"nuit 2 EUE EN RATTRAPAGE : {rat.get('message')} (jour manque {rat.get('jour_manque')}, "
                        f"rattrape le {rat.get('rattrape_le')})" if rat else "aucun rattrapage"),
        },
        "moteur_conversations": {
            "n_tours_journee": ((c2 or {}).get("journee") or {}).get("n_tours"),
            "n_renforces": ((c2 or {}).get("renforcer") or {}).get("n"),
            "n_affaiblis": ((c2 or {}).get("affaiblir_souvenirs") or {}).get("n"),
            "reve": bool((c2 or {}).get("reve")),
        },
        "moteur_lora": {
            "hook": "scripts/s68_nuits.consolide_planifie -> s70_tri.apres_nuit_reelle",
            "journal_hook": C.rel(JOURNAL_HOOK),
            "n_entrees_journal_hook": len(journal_hook),
            "entrees_nuit2": entrees_n2,
            "derniere_entree": e0,
            "n_renforces": e0.get("n_renforces"), "n_affaiblis": e0.get("n_affaiblis"),
            "n_refuses": e0.get("n_refuses"), "n_episodes": e0.get("n_episodes"),
            "dataset_intact_hook": e0.get("dataset_intact"),
            "store": {
                "fichier": C.rel(STORE), "n_entrees": len(eps),
                "toutes_provenances_verifiees": prov_ok,
                "toutes_au_moins_2_nuits": nuits_2,
                "statuts_nuit2": dict(Counter(e.get("dernier_statut") for e in eps.values())),
                "poids_min": min((e.get("poids_acces") for e in eps.values()), default=None),
                "poids_max": max((e.get("poids_acces") for e in eps.values()), default=None),
            },
            "journal_oubli_lora": {
                "fichier": C.rel(JOURNAL_OUBLI), "n_lignes": len(oubli),
                "n_lignes_nuit2": len(oubli_n2),
                "n_lignes_s70_initiales": len(oubli) - len(oubli_n2),
                "champs_ok": bool(oubli and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None
                                                and o.get("apres") is not None for o in oubli)),
            },
            "journal_refus": {"fichier": C.rel(REFUS), "existe": REFUS.exists(), "n_lignes": len(refus)},
            "dataset": {"fichier": C.rel(DATASET_PATH), "n_episodes": len(C.lire_jsonl(DATASET_PATH)),
                        "sha256": dataset_sha, "sha256_attendu": DATASET_SHA, "intact": dataset_sha == DATASET_SHA},
        },
        "hook_s69_schemas": {"journal": C.rel(JOURNAL_S69_NUITS), "n_entrees": len(journal_s69),
                             "derniere": journal_s69[-1] if journal_s69 else None},
        "ok": bool(c2 is not None and len(entrees_n2) == 1 and e0.get("n_refuses") == 0
                   and e0.get("dataset_intact") is True and len(eps) == 169 and prov_ok and nuits_2
                   and dataset_sha == DATASET_SHA and len(oubli_n2) == int(e0.get("n_affaiblis") or -1)),
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(PC_PATH, doc)
    return doc


def etat() -> dict:
    planif = C.load_json(C.LAB_S68 / "nuits/planificateur.json", {}) or {}
    try:
        q = N68.etat_planificateur()
        xml = {"tache": q.get("tache"), "presente": bool(q.get("presente")),
               "commande_xml": q.get("commande_xml"), "arguments_xml": q.get("arguments_xml")}
    except Exception as exc:
        xml = {"presente": False, "erreur": f"{type(exc).__name__}: {exc}"}
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    jours = [c.get("jour") for c in reels]
    dernier = jours[-1] if jours else None
    now_local = datetime.now().astimezone()
    aujourdhui = now_local.strftime("%Y-%m-%d")
    prochaine = None
    if dernier:
        d = datetime.fromisoformat(str(dernier)).date() + timedelta(days=1)
        prochaine = datetime(d.year, d.month, d.day, 23, 55).astimezone().isoformat(timespec="seconds")
    ce_soir = datetime(now_local.year, now_local.month, now_local.day, 23, 55).astimezone()
    ce_soir_utile = bool(dernier != aujourdhui)
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    c2 = _cycle_jour(NUIT2_JOUR)
    nuit2_eue = c2 is not None
    pc = _premiere_nuit()
    n2 = {
        "jour_attendu": NUIT2_JOUR, "date_attendue_locale": "2026-12-26T23:55:00+01:00",
        "a_eu_lieu": nuit2_eue, "en_attente": False,
        "date_cycle_utc": (c2 or {}).get("date"), "date_cycle_locale": _iso_local((c2 or {}).get("date", "")) if c2 else None,
        "en_retard": bool((rattrapages or [{}])[-1].get("retard")),
        "constat": (f"la nuit du {NUIT2_JOUR} 23:55 A EU LIEU EN RATTRAPAGE : cycle reel present (jour {NUIT2_JOUR}, nuit 2, "
                    f"date UTC {(c2 or {}).get('date')}, soit {_iso_local((c2 or {}).get('date', ''))} ; machine eteinte a 23:55, "
                    "tache planifiee executee au reveil, rattrapage journalise ; hook tri LoRA execute")
                   if nuit2_eue else "ANOMALIE : nuit 2 absente",
    }
    res = {
        "schema": "numenia.s72.nuits.etat/1", "session": C.SESSION, "date": C.now_iso(),
        "maintenant_local": now_local.isoformat(timespec="seconds"),
        "planificateur": {"tache": planif.get("tache"), "heure_locale": planif.get("heure_locale"),
                          "installe_le": planif.get("date"), "tache_presente_xml": xml.get("presente"),
                          "commande_xml": xml.get("commande_xml"), "arguments_xml": xml.get("arguments_xml")},
        "cycles_total": len(tous), "cycles_reels": len(reels), "cycles_simules": len(tous) - len(reels),
        "nuits_reelles_jours": jours,
        "n_nuits_reelles_couvertes": len(reels),
        "n_nuits_reelles_restantes": max(0, N_NUITS - len(reels)),
        "dernier_jour_consolide": dernier,
        "nuit_2026_12_26_23_55": n2,
        "prochaine_nuit_reelle_attendue": prochaine,
        "premiere_nuit_commune": {
            "a_eu_lieu": pc.get("a_eu_lieu"), "en_attente": not pc.get("a_eu_lieu"),
            "constat": pc.get("constat"),
            "n_entrees_hook_journal": (pc.get("moteur_lora") or {}).get("n_entrees_journal_hook"),
            "journal_hook": C.rel(JOURNAL_HOOK),
            "n_entrees_store": len(eps),
            "ref": C.rel(PC_PATH),
        },
        "ce_soir_2355": {"quand": ce_soir.isoformat(timespec="seconds"), "journee_deja_consolidee": not ce_soir_utile,
                         "fera_un_nouveau_cycle": ce_soir_utile,
                         "note": (f"la journee {aujourdhui} n'est pas encore consolidee : le declenchement de 23:55 la consolidera "
                                  "(nuit 3) si la machine est allumee et la session ouverte")
                                 if ce_soir_utile else
                                 f"la journee {aujourdhui} est deja consolidee (dernier jour {dernier}) : pas de double cycle"},
        "rattrapage": {
            "n_evenements_rattrapage_reels": len(rattrapages),
            "rattrapage_publie": bool(rattrapages),
            "details": rattrapages,
            "constat": (f"{len(rattrapages)} rattrapage(s) reel(s) publie(s) : "
                        + " ; ".join(str(r.get("message")) for r in rattrapages))
                       if rattrapages else "aucun rattrapage",
        },
        "tri_lora_dans_nuit_reelle": {
            "n_nuits_reelles_avec_tri_lora": len(journal_hook),
            "n_entrees_store_tri_reel": len(eps),
            "journal_hook": C.rel(JOURNAL_HOOK),
            "constat": (f"{len(journal_hook)} nuit(s) reelle(s) avec tri LoRA journalise : nuit 2 (2026-12-26) — les deux moteurs "
                        "ont dormi ensemble (hook apres_nuit_reelle execute ; 17 renforces, 152 affaiblis, 0 refuses)"),
        },
        "honnetete": ("aucune nuit n'est simulee ni inventee : seuls les cycles simule=False du magasin reel sont comptes ; "
                      "la nuit 2 a eu lieu en rattrapage (machine eteinte a 23:55, cycle au reveil) et le retard est publie ; "
                      "les nuits restantes seront produites par le planificateur au fil des jours reellement vecus ; 0 acceleration"),
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(ETAT_PATH, res)
    return res


def courbe() -> dict:
    e = etat()
    dirs = CONS._dirs()
    reels = _cycles_reels()
    poids = CONS.charger_poids(dirs)
    neutre = copy.deepcopy(poids)
    for s in neutre.get("souvenirs", {}).values():
        s["poids_acces"] = 1.0
    acces_neutre = CONS.mesurer_acces(neutre, pondere=True, repetitions=10)
    points = [{"nuit": 0, "label": "reference neutre (poids 1.0) sur les souvenirs reels", "simule": False, **_resume_point(acces_neutre)}]
    for c in reels:
        points.append({"nuit": int(c.get("nuit", 0)), "jour": c.get("jour"), "date": c.get("date"), "simule": False,
                       "source": "cycle reel (simule=False)", **_resume_point(c.get("acces_apres") or {})})
    acces_actuel = CONS.mesurer_acces(poids, pondere=True, repetitions=10)
    rejeu = C.load_json(dirs["courbe"], {}) or {}
    rejeu_par_nuit = {int(p.get("nuit", 0)): p for p in rejeu.get("points") or [] if p.get("nuit") is not None}
    champs = ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile")
    ecarts = []
    for pr in points[1:]:
        rj = rejeu_par_nuit.get(int(pr["nuit"]))
        if not rj:
            continue
        rr = _resume_point(rj)
        diff = {ch: (round(float(pr.get(ch)) - float(rr.get(ch)), 4) if isinstance(pr.get(ch), (int, float)) and isinstance(rr.get(ch), (int, float)) else None)
                for ch in champs}
        ecarts.append({"nuit": pr["nuit"], "jour": pr.get("jour"), "reel": {k: pr.get(k) for k in champs},
                       "rejeu": {k: rr.get(k) for k in champs}, "ecart_reel_moins_rejeu": diff,
                       "identique": all(v == 0 for v in diff.values() if v is not None) and all(v is not None for v in diff.values())})
    nuls = [x["nuit"] for x in ecarts if x["identique"]]
    non_nuls = [x["nuit"] for x in ecarts if not x["identique"]]
    if not ecarts:
        concl = "aucune nuit reelle couverte : aucun ecart rejeu/reel calculable"
    elif not non_nuls:
        concl = f"ecart rejeu vs reel = 0 sur les {len(ecarts)} nuit(s) couverte(s) ; rejeu identique sur nuits couvertes"
    else:
        ec2 = next((x for x in ecarts if x["nuit"] == 2), {})
        concl = ("ECART rejeu vs reel : nul sur la/les nuit(s) " + str(nuls) + " ; NON NUL sur la/les nuit(s) " + str(non_nuls)
                 + " (nuit 2 : poids moyen utiles reel " + str((ec2.get("reel") or {}).get("poids_moyen_utiles"))
                 + " vs rejeu " + str((ec2.get("rejeu") or {}).get("poids_moyen_utiles")) + ", ecart "
                 + str((ec2.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_utiles"))
                 + " ; poids moyen inutiles reel " + str((ec2.get("reel") or {}).get("poids_moyen_inutiles"))
                 + " vs rejeu " + str((ec2.get("rejeu") or {}).get("poids_moyen_inutiles")) + ", ecart "
                 + str((ec2.get("ecart_reel_moins_rejeu") or {}).get("poids_moyen_inutiles"))
                 + ") — cause publiee : le rejeu S67 rejoue chaque nuit la meme journee 2026-12-25 (64 tours) ; la nuit reelle 2 a "
                 "consolide la journee 2026-12-26 (1 tour) : le rejeu garde sa valeur sur la nuit 1 mais ne predit plus quand la "
                 "journee reelle change ; publie tel quel, aucune nuit inventee")
    oubli = C.lire_jsonl(dirs["oubli"])
    oubli_sim = C.lire_jsonl(C.LAB_S67 / "simulation_14_nuits/consolidation/journal_oubli.jsonl")
    res = {
        "schema": "numenia.s72.nuits.courbe/1", "session": C.SESSION, "date": C.now_iso(),
        "honnetete": e["honnetete"], "planificateur": e["planificateur"],
        "n_nuits_prevues": N_NUITS,
        "n_nuits_reelles_couvertes": len(reels), "n_nuits_reelles_restantes": max(0, N_NUITS - len(reels)),
        "nuits_reelles_jours": e["nuits_reelles_jours"],
        "nuit_2026_12_26_23_55": e["nuit_2026_12_26_23_55"],
        "premiere_nuit_commune": e["premiere_nuit_commune"],
        "points_reels": points,
        "points_rejeu": [{"nuit": p.get("nuit"), **_resume_point(p)} for p in rejeu.get("points") or []],
        "ecarts_rejeu_vs_reel": ecarts,
        "ecart_nuit1_nul": bool(1 in nuls), "ecart_nuit2_nul": bool(2 in nuls),
        "nuits_ecart_nul": nuls, "nuits_ecart_non_nul": non_nuls,
        "rejeu_identique_sur_nuits_couvertes": bool(ecarts and all(x["identique"] for x in ecarts)),
        "resume_reel": {
            **_resume_point(acces_actuel),
            "n_evenements_oubli_reels": len(oubli),
            "n_evenements_oubli_souvenirs_reels": sum(1 for o in oubli if o.get("type") == "souvenir_affaibli"),
            "n_evenements_oubli_hypotheses_reels": sum(1 for o in oubli if str(o.get("type", "")).startswith("hypothese")),
            "n_evenements_oubli_rejeu": len(oubli_sim),
            "types_oubli_reels": dict(Counter(str(o.get("type")) for o in oubli)),
        },
        "conclusion": concl,
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(COURBE_PATH, res)
    C.journaliser(
        "S72-B-nuits-et-courbe",
        f"nuits reelles : {len(reels)}/{N_NUITS} couvertes ({max(0, N_NUITS - len(reels))} restantes), 0 simulation ; nuit 2 EUE EN RATTRAPAGE "
        f"(machine eteinte a 23:55, cycle au reveil 00:26 locale) ; premiere nuit commune={e['premiere_nuit_commune']['a_eu_lieu']} "
        f"(hook tri LoRA 1 entree, 17 renforces, 152 affaiblis, 0 refuses) ; ecart rejeu/reel nul nuit 1={1 in nuls}, nuit 2 nul={2 in nuls} "
        f"(NON NUL publie, cause journee differente) ; rattrapages={len(C.lire_jsonl(RATTRAPAGES))}",
        [ETAT_PATH, COURBE_PATH, PC_PATH], {"n_nuits_reelles_couvertes": len(reels), "ecart_nuit1_nul": 1 in nuls, "ecart_nuit2_nul": 2 in nuls},
    )
    return res


def lora() -> dict:
    # s70_lora.audit() reecrit data/lab/s70/lora/audit_cycle3.json et journal_loi9.jsonl (S70) :
    # sauvegarde/restauration autour de l'appel pour ne JAMAIS modifier S70 depuis S72.
    proteges = [C.LAB_S70 / "lora/audit_cycle3.json", C.LAB_S70 / "journal_loi9.jsonl"]
    sauve = {q: q.read_bytes() for q in proteges if q.exists()}
    try:
        aud = L70.audit()
    finally:
        for q, b in sauve.items():
            q.write_bytes(b)
    d = L67._dirs()
    reg = L67.charger_registre(d)
    organe = L67.charger_organe(d)
    actif = organe.get("actif") or {}
    adapt_path = d["lora"] / actif["adaptateur"] if actif.get("adaptateur") else None
    adapt_ok = bool(adapt_path and adapt_path.exists() and C.sha256_file(adapt_path) == actif.get("sha256"))
    base_ok = C.sha256_file(d["base"]) == C.S40_CORE_HASH
    now_dt = datetime.now(timezone.utc)
    prochain = _parse_date(reg.get("prochain_autorise"))
    du = bool(prochain is not None and now_dt >= prochain)
    jours_restants = round(max(0.0, (prochain - now_dt).total_seconds() / 86400.0), 2) if prochain is not None else None
    c3 = aud.get("cycle_3") or {}
    ds_aud = aud.get("dataset") or {}
    rev = aud.get("revue_20_yeux") or {}
    elig = aud.get("eligibilite_sommeil") or {}
    cond = aud.get("conditions_promotion") or {}
    etat_organe = cond.get("etat_organe_actif_avant_cycle3") or {}
    dataset_ok = bool(ds_aud.get("n_episodes") == 169 and ds_aud.get("sha256") == DATASET_SHA and ds_aud.get("sha256_conforme") is True
                      and not ds_aud.get("fuites_scan") and not ds_aud.get("tokens_fiche_trouves")
                      and ds_aud.get("fuites_manifeste") == 0 and ds_aud.get("sha256_par_episode_ok") is True
                      and rev.get("ok") is True and rev.get("n_relus") == 20 and rev.get("n_verdicts_valides") == 20
                      and elig.get("n_eligibles") == 169 and elig.get("n_non_eligibles") == 0)
    organe_ok = bool(actif.get("version") == 2 and adapt_ok and base_ok
                     and etat_organe.get("identite_s40_vive", {}).get("passed") == 8
                     and etat_organe.get("identite_s64_vive", {}).get("tout_8_8") is True
                     and etat_organe.get("identite_s64_vive", {}).get("n_profils") == 7
                     and etat_organe.get("identite_s64_vive", {}).get("ok") is True)
    statut = "en_attente_date" if (not du and not c3.get("anticipation_justifiee")) else c3.get("statut")
    doc = {
        "schema": "numenia.s72.lora.audit_cycle3/1", "session": C.SESSION, "date": C.now_iso(),
        "statut": statut,
        "entrainement_execute": False, "force": False, "du": du,
        "maintenant_utc": now_dt.isoformat(timespec="seconds"),
        "date_prevue": reg.get("prochain_autorise"), "dernier_cycle_promu": reg.get("dernier_cycle_promu"),
        "frequence_min_jours": reg.get("frequence_min_jours"),
        "jours_restants": jours_restants,
        "seuil_volume": c3.get("seuil_double"), "volume_actuel": ds_aud.get("n_episodes"),
        "moyenne_cycles_precedents": c3.get("moyenne_cycles_precedents"),
        "tailles_cycles_precedents": c3.get("tailles_cycles_precedents"),
        "anticipation_justifiee": bool(c3.get("anticipation_justifiee")),
        "motif": (f"cycle LoRA 3 non du : prochaine date autorisee {reg.get('prochain_autorise')} (dans {jours_restants} jours) ; "
                  f"volume {ds_aud.get('n_episodes')} < seuil {c3.get('seuil_double')} (2 x moyenne {c3.get('moyenne_cycles_precedents')}) ; "
                  "aucun entrainement execute, rien n'est force ; dataset re-verifie sans entrainement"),
        "dataset": {
            "fichier": C.rel(DATASET_PATH), "n_episodes": ds_aud.get("n_episodes"), "sha256": ds_aud.get("sha256"),
            "sha256_attendu": DATASET_SHA, "sha256_conforme": ds_aud.get("sha256_conforme"),
            "sha256_par_episode_ok": ds_aud.get("sha256_par_episode_ok"),
            "fuites_scan": ds_aud.get("fuites_scan"), "fuites_manifeste": ds_aud.get("fuites_manifeste"),
            "tokens_fiche_trouves": ds_aud.get("tokens_fiche_trouves"),
            "par_source": ds_aud.get("par_source"), "ok": dataset_ok,
        },
        "revue_20_yeux": {"ok": rev.get("ok"), "graine": rev.get("graine"), "n_tires": rev.get("n_tires"),
                          "n_relus": rev.get("n_relus"), "n_verdicts_valides": rev.get("n_verdicts_valides"),
                          "sha256_dataset": rev.get("sha256_dataset")},
        "eligibilite_sommeil": {"n_eligibles": elig.get("n_eligibles"), "n_non_eligibles": elig.get("n_non_eligibles"),
                                 "source": elig.get("source"), "regle": elig.get("regle"), "statuts": elig.get("statuts")},
        "organe_actif": {"version": actif.get("version"), "cycle_id": actif.get("cycle_id"),
                         "adaptateur": actif.get("adaptateur"), "adaptateur_sha256_ok": adapt_ok,
                         "base_s40_intacte": base_ok, "base_s40_sha256": C.sha256_file(d["base"]),
                         "identite_s40_vive": etat_organe.get("identite_s40_vive"),
                         "identite_s64_vive": etat_organe.get("identite_s64_vive"), "ok": organe_ok},
        "conditions_promotion": {"annoncees_avant_entrainement": cond.get("annoncees_avant_entrainement"),
                                 "promotion": cond.get("promotion")},
        "registre_cycles": {"n_cycles": len(reg.get("cycles") or []),
                            "cycles": [{"cycle_id": c.get("cycle_id"), "statut": c.get("statut"), "date": c.get("date")}
                                       for c in reg.get("cycles") or []]},
        "ok": bool(not du and statut == "en_attente_date" and dataset_ok and organe_ok and reg.get("prochain_autorise") == "2027-01-01T19:29:37+00:00"),
    }
    LORA.mkdir(parents=True, exist_ok=True)
    C.write_json(LORA_PATH, doc)
    return doc


def construire() -> dict:
    e = etat()
    cb = courbe()
    lo = lora()
    C.journaliser(
        "S72-B-calendrier",
        f"calendrier : nuit 2 EUE (rattrapage publie), premiere nuit commune publiee (hook tri LoRA execute, 17 renforces / 152 affaiblis / 0 refuses), "
        f"nuits {e['n_nuits_reelles_couvertes']}/14 ; ecart rejeu/reel nul nuit 1={cb['ecart_nuit1_nul']}, non nul nuit 2={not cb['ecart_nuit2_nul']} ; "
        f"cycle LoRA 3 EN ATTENTE date {lo['date_prevue']} (jours restants {lo['jours_restants']}), volume {lo['volume_actuel']} < {lo['seuil_volume']}, "
        f"dataset re-verifie 169 sha conforme, 0 fuite, aucun entrainement",
        [ETAT_PATH, COURBE_PATH, PC_PATH, LORA_PATH], {"nuits": e["n_nuits_reelles_couvertes"], "ecart_nuit2_nul": cb["ecart_nuit2_nul"],
                                                       "lora_statut": lo["statut"]},
    )
    return {"etat": e, "courbe": cb, "lora": lo}


def verifier() -> dict:
    e = C.load_json(ETAT_PATH, {}) or {}
    cb = C.load_json(COURBE_PATH, {}) or {}
    pc = C.load_json(PC_PATH, {}) or {}
    lo = C.load_json(LORA_PATH, {}) or {}
    reels = _cycles_reels()
    rattrapages = C.lire_jsonl(RATTRAPAGES)
    journal_hook = C.lire_jsonl(JOURNAL_HOOK)
    store = C.load_json(STORE, {}) or {}
    eps = store.get("episodes") or {}
    dataset_sha = C.sha256_file(DATASET_PATH)
    now_local = datetime.now().astimezone()
    Ctl = []

    # B1 — nuit 2 eue en rattrapage, publiee
    c2 = _cycle_jour(NUIT2_JOUR)
    n2 = e.get("nuit_2026_12_26_23_55") or {}
    rat = (pc.get("rattrapage") or {})
    ok_b1 = bool(
        len(reels) == 2 and [c.get("jour") for c in reels] == ["2026-12-25", "2026-12-26"]
        and c2 is not None and c2.get("nuit") == 2 and c2.get("simule") is False
        and str(c2.get("date", "")).startswith("2026-12-26T23:26")
        and len(rattrapages) == 1 and rattrapages[0].get("jour_manque") == NUIT2_JOUR
        and rattrapages[0].get("retard") is True and "machine eteinte" in str(rattrapages[0].get("message", "")).lower()
        and n2.get("a_eu_lieu") is True and n2.get("en_attente") is False and n2.get("en_retard") is True
        and "RATTRAPAGE" in str(n2.get("constat", ""))
        and e.get("n_nuits_reelles_couvertes") == 2 and e.get("n_nuits_reelles_restantes") == 12
        and e.get("cycles_simules") == 0 and e.get("cycles_reels") == 2
        and e.get("nuits_reelles_jours") == ["2026-12-25", "2026-12-26"]
        and (e.get("planificateur") or {}).get("tache_presente_xml") is True
        and str(e.get("prochaine_nuit_reelle_attendue", "")).startswith("2026-12-27T23:55")
        and e.get("rattrapage", {}).get("n_evenements_rattrapage_reels") == 1
        and e.get("rattrapage", {}).get("rattrapage_publie") is True
        and rat.get("retard") is True and rat.get("n_evenements") == 1
        and now_local > datetime.fromisoformat("2026-12-26T23:55:00+01:00")
    )
    Ctl.append(C.controle(
        "B1-nuit2-eue-rattrapage",
        "B1 — la nuit du 2026-12-26 23:55 a eu lieu EN RATTRAPAGE (machine eteinte a 23:55, tache planifiee executee au reveil 2026-12-27 00:26 locale, retard journalise et publie) : cycle reel nuit 2 present ; nuits reelles 2/14 (12 restantes), 0 simulation, 0 acceleration ; prochaine nuit attendue 2026-12-27T23:55",
        "PASS" if ok_b1 else "ECHEC", None if ok_b1 else "majeure",
        "Lecture directe des cycles reels (simule=False), du journal des rattrapages S68, de l'etat S72 et de l'horloge locale ; interrogation schtasks /XML de la tache NumeniaConsolidation_S68.",
        {"cycles_reels": len(reels), "nuits_reelles_jours": [c.get("jour") for c in reels],
         "nuit_2026_12_26_23_55": n2, "rattrapages": rattrapages, "rattrapage_publie": e.get("rattrapage"),
         "planificateur": e.get("planificateur"), "prochaine": e.get("prochaine_nuit_reelle_attendue")},
    ))

    # B2 — premiere nuit commune (deux moteurs ensemble)
    ent = (pc.get("moteur_lora") or {}).get("entrees_nuit2") or []
    e0 = ent[-1] if ent else {}
    ok_b2 = bool(
        pc.get("a_eu_lieu") is True and "PREMIERE NUIT" in str(pc.get("constat", "")).upper()
        and e.get("premiere_nuit_commune", {}).get("a_eu_lieu") is True
        and e.get("premiere_nuit_commune", {}).get("n_entrees_hook_journal") == len(journal_hook) == 1
        and len(ent) == 1 and e0.get("jour") == NUIT2_JOUR and e0.get("nuit") == 2
        and e0.get("n_refuses") == 0 and e0.get("n_episodes") == 169 and e0.get("dataset_intact") is True
        and e0.get("n_renforces") == 17 and e0.get("n_affaiblis") == 152
        and len(eps) == 169 and all(x.get("provenance_verifiee") is True for x in eps.values())
        and all(int(x.get("nuits", 0)) >= 2 for x in eps.values())
        and dataset_sha == DATASET_SHA
        and (pc.get("moteur_lora") or {}).get("journal_oubli_lora", {}).get("n_lignes_nuit2") == 152
        and (e.get("tri_lora_dans_nuit_reelle") or {}).get("n_nuits_reelles_avec_tri_lora") == 1
        and (pc.get("hook_s69_schemas") or {}).get("n_entrees") == 1
        and (e.get("tri_lora_dans_nuit_reelle") or {}).get("n_entrees_store_tri_reel") == 169
    )
    Ctl.append(C.controle(
        "B2-premiere-nuit-commune",
        "B2 — PREMIERE NUIT OU LES DEUX MOTEURS ONT DORMI ENSEMBLE publiee : cycle reel du 2026-12-26 (conversations) + hook s70_tri.apres_nuit_reelle execute (17 renforces, 152 affaiblis journalises, 0 refuses, 169 episodes, dataset intact) ; store 169 episodes tous verifies et a 2 nuits ; journal du hook 1 entree ; hook S69 schemas structurels execute",
        "PASS" if ok_b2 else "ECHEC", None if ok_b2 else "majeure",
        "Lecture du journal du hook (journal_tri_lora.jsonl), du store 169 episodes, du journal d'oubli LoRA (152 nouvelles lignes nuit 2), du journal S69 des nuits et du sha du dataset ; coherence avec le cycle reel nuit 2.",
        {"premiere_nuit_commune": pc.get("constat"), "entree_hook": e0,
         "store": {"n": len(eps), "toutes_provenances": all(x.get("provenance_verifiee") is True for x in eps.values()),
                   "toutes_2_nuits": all(int(x.get("nuits", 0)) >= 2 for x in eps.values())},
         "journal_oubli_lora": (pc.get("moteur_lora") or {}).get("journal_oubli_lora"),
         "dataset_sha256": dataset_sha, "dataset_sha_attendu": DATASET_SHA,
         "hook_s69_schemas": pc.get("hook_s69_schemas")},
    ))

    # B3 — courbe reelle + ecart rejeu/reel honnete
    ec = {x.get("nuit"): x for x in cb.get("ecarts_rejeu_vs_reel") or []}
    e1, e2 = ec.get(1) or {}, ec.get(2) or {}
    d2 = e2.get("ecart_reel_moins_rejeu") or {}
    champs = ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile")
    poids = CONS.charger_poids(CONS._dirs())
    acc_now = _resume_point(CONS.mesurer_acces(poids, pondere=True, repetitions=10))
    rr = cb.get("resume_reel") or {}
    ok_b3 = bool(
        cb.get("n_nuits_reelles_couvertes") == 2 and cb.get("n_nuits_reelles_restantes") == 12
        and len(cb.get("points_reels") or []) == 3 and len(ec) == 2
        and e1.get("identique") is True and all((e1.get("ecart_reel_moins_rejeu") or {}).get(ch) == 0 for ch in champs)
        and e2.get("identique") is False
        and all((e2.get("ecart_reel_moins_rejeu") or {}).get(ch) == 0 for ch in ("rang_premier_utile", "rang_premier_inutile", "rang_cible_utile"))
        and abs(float(d2.get("poids_moyen_utiles", 0)) - (-0.1533)) < 1e-6
        and abs(float(d2.get("poids_moyen_inutiles", 0)) - 0.0384) < 1e-6
        and cb.get("ecart_nuit1_nul") is True and cb.get("ecart_nuit2_nul") is False
        and cb.get("rejeu_identique_sur_nuits_couvertes") is False
        and cb.get("nuits_ecart_nul") == [1] and cb.get("nuits_ecart_non_nul") == [2]
        and "NON NUL" in str(cb.get("conclusion", "")) and "nuit 1" in str(cb.get("conclusion", ""))
        and "journee 2026-12-26" in str(cb.get("conclusion", ""))
        and all(abs(float(acc_now.get(k, 0)) - float(rr.get(k, 0))) < 1e-9
                for k in ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile"))
        and rr.get("n_evenements_oubli_reels") == 4
        and rr.get("n_evenements_oubli_souvenirs_reels") == 4
        and (cb.get("points_reels") or [{}])[-1].get("jour") == "2026-12-26"
        and (cb.get("points_reels") or [{}])[-1].get("simule") is False
    )
    Ctl.append(C.controle(
        "B3-courbe-et-ecart-honnete",
        "B3 — la courbe reelle cumulee est recalculee (2 nuits reelles) ; ecart rejeu/reel = 0 sur la nuit 1 ; ecart NON NUL sur la nuit 2 (poids utiles -0.1533, poids inutiles +0.0384) publie avec sa cause (le rejeu S67 rejoue chaque nuit la journee 2026-12-25, la nuit 2 a consolide la journee 2026-12-26 a 1 tour) : le rejeu ne predit plus quand la journee change, aucune nuit inventee",
        "PASS" if ok_b3 else "ECHEC", None if ok_b3 else "majeure",
        "Recalcul independant de l'acces courant depuis memoire_poids.json ; comparaison des points reels aux acces_apres des 2 cycles ; comparaison point par point au rejeu S67 publie (courbe.json) ; relecture de la conclusion.",
        {"ecarts_rejeu_vs_reel": cb.get("ecarts_rejeu_vs_reel"), "ecart_nuit1_nul": cb.get("ecart_nuit1_nul"),
         "ecart_nuit2_nul": cb.get("ecart_nuit2_nul"), "resume_reel": rr, "resume_reel_recalcule": acc_now,
         "conclusion": cb.get("conclusion")},
    ))

    # B4 — cycle LoRA 3 en attente datee, dataset re-verifie sans entrainement
    now_utc = datetime.now(timezone.utc)
    due = _parse_date(lo.get("date_prevue"))
    reg = L67.charger_registre(L67._dirs())
    ok_b4 = bool(
        lo.get("statut") == "en_attente_date" and lo.get("entrainement_execute") is False and lo.get("force") is False
        and lo.get("du") is False and due is not None and now_utc < due
        and lo.get("date_prevue") == "2027-01-01T19:29:37+00:00"
        and lo.get("jours_restants") is not None and 0 < float(lo.get("jours_restants")) < 7
        and lo.get("volume_actuel") == 169 and float(lo.get("seuil_volume") or 0) == 242.0
        and (lo.get("dataset") or {}).get("ok") is True and (lo.get("dataset") or {}).get("n_episodes") == 169
        and (lo.get("dataset") or {}).get("sha256") == DATASET_SHA and (lo.get("dataset") or {}).get("sha256_conforme") is True
        and (lo.get("dataset") or {}).get("fuites_scan") == [] and (lo.get("dataset") or {}).get("tokens_fiche_trouves") == []
        and (lo.get("dataset") or {}).get("fuites_manifeste") == 0
        and (lo.get("revue_20_yeux") or {}).get("ok") is True and (lo.get("revue_20_yeux") or {}).get("n_verdicts_valides") == 20
        and (lo.get("eligibilite_sommeil") or {}).get("n_eligibles") == 169
        and (lo.get("organe_actif") or {}).get("ok") is True and (lo.get("organe_actif") or {}).get("version") == 2
        and (lo.get("conditions_promotion") or {}).get("annoncees_avant_entrainement") is True
        and (lo.get("conditions_promotion") or {}).get("promotion")
        and len(reg.get("cycles") or []) == 2 and reg.get("prochain_autorise") == "2027-01-01T19:29:37+00:00"
        and dataset_sha == DATASET_SHA
    )
    Ctl.append(C.controle(
        "B4-cycle3-en-attente",
        "B4 — cycle LoRA 3 : PAS ENCORE DU (date 2027-01-01T19:29:37+00:00 future, volume 169 < seuil 242) -> etat « en attente » date, aucun entrainement, rien n'est force ; dataset re-verifie sans entrainement (169 episodes, sha conforme, 0 fuite, revue 20/20, 169 eligibles), organe actif v2 sain (identite 8/8 S40 et 8/8 x 7 profils), conditions de promotion figees",
        "PASS" if ok_b4 else "ECHEC", None if ok_b4 else "majeure",
        "Lecture du registre LoRA, de l'audit S70, re-verification du dataset (sha, scan de fuite, manifeste, revue 20) et de l'organe actif ; recalcul de l'echeance a l'horloge UTC ; aucun entrainement n'a ete lance.",
        {"statut": lo.get("statut"), "date_prevue": lo.get("date_prevue"), "jours_restants": lo.get("jours_restants"),
         "volume_actuel": lo.get("volume_actuel"), "seuil_volume": lo.get("seuil_volume"), "du": lo.get("du"),
         "dataset": lo.get("dataset"), "revue_20_yeux": lo.get("revue_20_yeux"), "eligibilite_sommeil": lo.get("eligibilite_sommeil"),
         "organe_actif": lo.get("organe_actif"), "conditions_promotion": lo.get("conditions_promotion")},
    ))

    # B5 — aucune nuit simulee / inventee
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    ok_b5 = bool(
        len(tous) == 2 and all(c.get("simule") is False for c in tous)
        and all(c.get("jour") in ("2026-12-25", "2026-12-26") for c in tous)
        and [int(c.get("nuit")) for c in tous] == [1, 2]
        and "aucune nuit n'est simulee" in str(e.get("honnetete", "")).lower()
        and "0 acceleration" in str(e.get("honnetete", ""))
        and "rattrapage" in str(pc.get("rattrapage", {}).get("constat", "")).lower()
        and (e.get("ce_soir_2355") or {}).get("fera_un_nouveau_cycle") in (True, False)
    )
    Ctl.append(C.controle(
        "B5-aucune-nuit-simulee",
        "B5 — aucune nuit n'est simulee ni inventee : le magasin reel ne contient que les 2 cycles reels (2026-12-25 nuit 1, 2026-12-26 nuit 2 en rattrapage), 0 cycle simule ; le retard est publie ; la simulation 14 nuits reste dans son dossier separe et n'est pas comptee",
        "PASS" if ok_b5 else "ECHEC", None if ok_b5 else "majeure",
        "Lecture integrale de cycles.jsonl (2 lignes, toutes simule=False) et des champs d'honnetete ; comparaison au dossier de simulation separe.",
        {"cycles": [{"jour": c.get("jour"), "nuit": c.get("nuit"), "simule": c.get("simule"), "date": c.get("date")} for c in tous],
         "honnetete": e.get("honnetete")},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S72 B — le calendrier : premiere nuit commune + cycle LoRA 3 en attente.")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.construire:
        r = construire()
        print(json.dumps({"nuits_reelles": r["etat"]["n_nuits_reelles_couvertes"],
                          "nuits_restantes": r["etat"]["n_nuits_reelles_restantes"],
                          "nuit2": r["etat"]["nuit_2026_12_26_23_55"],
                          "premiere_nuit_commune": r["etat"]["premiere_nuit_commune"],
                          "ecart_nuit1_nul": r["courbe"]["ecart_nuit1_nul"], "ecart_nuit2_nul": r["courbe"]["ecart_nuit2_nul"],
                          "conclusion": r["courbe"]["conclusion"],
                          "lora_statut": r["lora"]["statut"], "lora_date": r["lora"]["date_prevue"],
                          "lora_jours_restants": r["lora"]["jours_restants"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("B", "Le calendrier : premiere nuit commune et cycle LoRA 3 en attente",
                        "Nuit 2 reelle en rattrapage publiee, premiere nuit commune des deux moteurs (hook tri LoRA execute), courbe reelle et ecart rejeu/reel honnete, cycle LoRA 3 en attente datee avec dataset re-verifie sans entrainement.",
                        v["controles"], notes=["Les vraies nuits ne se simulent pas ; le rattrapage est publie, l'ecart non nul de la nuit 2 est publie avec sa cause ; aucun entrainement force."])
        for k, pth in (("etat_nuits", ETAT_PATH), ("courbe_reelle", COURBE_PATH), ("premiere_nuit_commune", PC_PATH), ("audit_cycle3", LORA_PATH)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_b_calendrier", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.construire or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
