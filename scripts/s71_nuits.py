#!/usr/bin/env python3
"""S71 Partie C — LA PREMIERE NUIT COMMUNE : verifier, publier, ne pas feindre.

  * etat frais du planificateur et du magasin reel (cycles simule=False seulement) ;
  * la nuit du 2026-12-26 23:55 a-t-elle eu lieu ?
      - NON : publier « EN ATTENTE » avec la date exacte 2026-12-26T23:55:00+01:00,
        0 simulation, 0 acceleration ; nuits reelles X/14 (13 restantes) ;
      - OUI : publier la PREMIERE courbe ou les deux moteurs ont dormi ensemble
        (tri conversations + tri episodes LoRA dans le meme cycle, hook
        s70_tri.apres_nuit_reelle execute, journal du hook) + ecart rejeu/reel.
  * recompter les nuits reelles totales (X/14) ;
  * courbe reelle cumulee (rang 1er utile, poids des inutiles, oublis journalises)
    et ecart rejeu vs reel recalcule depuis le magasin reel ;
  * aucun fichier S70 n'est modifie : tout est ecrit dans data/lab/s71/.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s71_common as C  # noqa: E402
import s67_consolidation as CONS  # noqa: E402
import s68_nuits as N68  # noqa: E402

LAB = C.LAB
NUITS_DIR = LAB / "nuits"
ETAT_PATH = NUITS_DIR / "etat_nuits_s71.json"
COURBE_PATH = NUITS_DIR / "courbe_reelle_s71.json"
N_NUITS_PREVUES = 14
NUIT_2_JOUR = "2026-12-26"
NUIT_2_ATTENDUE = "2026-12-26T23:55:00+01:00"
TRI_REEL_S70 = C.LAB_S70 / "nuits/tri_reel"
JOURNAL_HOOK = TRI_REEL_S70 / "journal_tri_lora.jsonl"
STORE_TRI_S70 = TRI_REEL_S70 / "episodes_lora_poids.json"
DATASET_SHA_ATTENDU = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"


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


def _planif_xml() -> dict:
    try:
        q = N68.etat_planificateur()
        return {"tache": q.get("tache"), "presente": bool(q.get("presente")),
                "commande_xml": q.get("commande_xml"), "arguments_xml": q.get("arguments_xml")}
    except Exception as exc:
        return {"presente": False, "erreur": f"{type(exc).__name__}: {exc}"}


def etat() -> dict:
    planif = C.load_json(C.LAB_S68 / "nuits/planificateur.json", {}) or {}
    xml = _planif_xml()
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    jours_reels = sorted(str(c.get("jour")) for c in reels if c.get("jour"))
    dernier_jour = jours_reels[-1] if jours_reels else None
    now_local = datetime.now().astimezone()
    aujourdhui = now_local.strftime("%Y-%m-%d")
    ce_soir = datetime(now_local.year, now_local.month, now_local.day, 23, 55).astimezone()
    ce_soir_utile = bool(dernier_jour != aujourdhui)
    prochaine = None
    if dernier_jour:
        d = datetime.fromisoformat(dernier_jour).date() + timedelta(days=1)
        prochaine = datetime(d.year, d.month, d.day, 23, 55).astimezone().isoformat(timespec="seconds")
    nuit2_eue = NUIT_2_JOUR in jours_reels
    prochaine_dt = _parse_date(prochaine)
    pas_encore = bool(not nuit2_eue and prochaine_dt is not None and now_local < prochaine_dt)
    en_retard_horaire = bool(not nuit2_eue and prochaine_dt is not None and now_local >= prochaine_dt)
    rattrapages = C.lire_jsonl(C.LAB_S67 / "nuits/rattrapages.jsonl")
    tri_journal = C.lire_jsonl(JOURNAL_HOOK)
    tri_store = C.load_json(STORE_TRI_S70, {}) or {}
    entrees_hook_nuit2 = [e for e in tri_journal if str(e.get("jour")) == NUIT_2_JOUR]
    serie_hook = [{"date": e.get("date"), "jour": e.get("jour"), "nuit": e.get("nuit"),
                   "n_renforces": e.get("n_renforces"), "n_affaiblis": e.get("n_affaiblis"),
                   "n_refuses": e.get("n_refuses"), "n_episodes": e.get("n_episodes"),
                   "dataset_intact": e.get("dataset_intact")} for e in tri_journal]
    if nuit2_eue:
        constat2 = (f"la nuit du {NUIT_2_JOUR} 23:55 A EU LIEU : cycle reel present (jour {NUIT_2_JOUR}), "
                    f"{len(entrees_hook_nuit2)} entree(s) du hook tri LoRA dans le journal")
        commune = {
            "a_eu_lieu": True, "en_attente": False,
            "constat": ("PREMIERE NUIT OU LES DEUX MOTEURS ONT DORMI ENSEMBLE : cycle reel du " + NUIT_2_JOUR +
                        " consolide, hook s70_tri.apres_nuit_reelle execute" if entrees_hook_nuit2 else
                        "cycle reel du " + NUIT_2_JOUR + " present mais hook tri LoRA non journalise (a publier tel quel)"),
            "n_entrees_hook_journal": len(entrees_hook_nuit2), "journal_hook": C.rel(JOURNAL_HOOK),
            "entrees_hook": serie_hook,
        }
    elif pas_encore:
        constat2 = (f"EN ATTENTE — la nuit du {NUIT_2_JOUR} 23:55 n'a PAS encore eu lieu "
                    f"(maintenant local {now_local.isoformat(timespec='seconds')} < {prochaine}) : "
                    f"0 simulation, 0 acceleration ; nuits reelles = {len(reels)}/{N_NUITS_PREVUES}, prochaine attendue {prochaine}")
        commune = {
            "a_eu_lieu": False, "en_attente": True, "date_attendue": prochaine,
            "constat": "EN ATTENTE — la nuit du 2026-12-26 23:55 n'a pas encore eu lieu ; aucune nuit n'est simulee ni comptee en plus",
            "ce_qui_sera_publie": "courbe reelle de la nuit 2 + ecart rejeu/reel + journal du hook s70_tri (premiere nuit ou les deux moteurs dorment ensemble)",
            "n_entrees_hook_journal": 0, "journal_hook": C.rel(JOURNAL_HOOK), "entrees_hook": serie_hook,
        }
    else:
        constat2 = (f"ANOMALIE PUBLIEE : l'heure de la nuit du {NUIT_2_JOUR} 23:55 est passee (maintenant local "
                    f"{now_local.isoformat(timespec='seconds')}) mais aucun cycle reel du {NUIT_2_JOUR} n'est present — rien n'est invente")
        commune = {"a_eu_lieu": False, "en_attente": False, "date_attendue": prochaine, "constat": constat2,
                   "n_entrees_hook_journal": 0, "journal_hook": C.rel(JOURNAL_HOOK), "entrees_hook": serie_hook}
    res = {
        "schema": "numenia.s71.nuits.etat/1", "session": C.SESSION, "date": C.now_iso(),
        "maintenant_local": now_local.isoformat(timespec="seconds"),
        "planificateur": {"tache": planif.get("tache"), "heure_locale": planif.get("heure_locale"),
                          "installe_le": planif.get("date"), "tache_presente_xml": xml.get("presente"),
                          "commande_xml": xml.get("commande_xml"), "arguments_xml": xml.get("arguments_xml")},
        "cycles_total": len(tous), "cycles_reels": len(reels), "cycles_simules": len(tous) - len(reels),
        "nuits_reelles_jours": jours_reels,
        "n_nuits_reelles_couvertes": len(reels),
        "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels)),
        "dernier_jour_consolide": dernier_jour,
        "nuit_2026_12_26_23_55": {"jour_attendu": NUIT_2_JOUR, "date_attendue": NUIT_2_ATTENDUE,
                                  "a_eu_lieu": nuit2_eue, "en_attente": bool(pas_encore),
                                  "pas_encore_echue": bool(pas_encore), "retard_horaire_sans_cycle": bool(en_retard_horaire),
                                  "prochaine_nuit_reelle_attendue": prochaine, "constat": constat2},
        "premiere_nuit_commune": commune,
        "ce_soir_2355": {"quand": ce_soir.isoformat(timespec="seconds"), "journee_deja_consolidee": not ce_soir_utile,
                         "fera_un_nouveau_cycle": ce_soir_utile,
                         "note": (f"la journee {aujourdhui} est deja consolidee (dernier jour {dernier_jour}) : le declenchement de 23:55 ne cree pas de double cycle")
                                 if not ce_soir_utile else f"la journee {aujourdhui} n'est pas encore consolidee : le cycle de 23:55 la consolidera (nuit 2, deux moteurs ensemble)"},
        "rattrapage": {"n_evenements_rattrapage_reels": len(rattrapages), "rattrapage_publie": bool(rattrapages),
                       "constat": "aucune machine eteinte, aucune journee manquee : aucun rattrapage « consolidation en retard » a publier" if not rattrapages
                                  else f"{len(rattrapages)} rattrapage(s) reels publies"},
        "tri_lora_dans_nuit_reelle": {
            "n_nuits_reelles_avec_tri_lora": len(tri_journal),
            "n_entrees_store_tri_reel": len(tri_store.get("episodes") or {}),
            "journal_hook": C.rel(JOURNAL_HOOK),
            "constat": ("aucune nuit reelle n'a encore trie d'episodes LoRA : le tri reel S70 a ete execute hors nouveau cycle sur la journee deja consolidee "
                        f"({dernier_jour}) ; la nuit 2 ({prochaine}) sera la premiere nuit ou les deux moteurs dormiront ensemble (hook arme, verifie)"
                        if not tri_journal else f"{len(tri_journal)} nuit(s) reelle(s) avec tri LoRA journalise"),
        },
        "honnetete": "aucune nuit n'est simulee : seuls les cycles simule=False du magasin reel sont comptes ; les nuits restantes seront produites par le planificateur au fil des jours reellement vecus ; 0 acceleration",
    }
    NUITS_DIR.mkdir(parents=True, exist_ok=True)
    C.write_json(ETAT_PATH, res)
    return res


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
        diff = {ch: (round(float(pr.get(ch)) - float(rr.get(ch)), 4) if isinstance(pr.get(ch), (int, float)) and isinstance(rr.get(ch), (int, float)) else None) for ch in champs}
        ecarts.append({"nuit": pr["nuit"], "jour": pr.get("jour"), "reel": {k: pr.get(k) for k in champs}, "rejeu": {k: rr.get(k) for k in champs},
                       "ecart_reel_moins_rejeu": diff,
                       "identique": all(v == 0 for v in diff.values() if v is not None) and all(v is not None for v in diff.values())})
    oubli = C.lire_jsonl(dirs["oubli"])
    oubli_sim = C.lire_jsonl(C.LAB_S67 / "simulation_14_nuits/consolidation/journal_oubli.jsonl")
    if not ecarts:
        concl = "aucune nuit reelle couverte : aucun ecart rejeu/reel calculable"
    elif all(x.get("identique") for x in ecarts):
        concl = (f"ecart rejeu vs reel = 0 sur les {len(ecarts)} nuit(s) couverte(s) ; rejeu identique sur nuits couvertes ; "
                 f"dernier jour consolide {e.get('dernier_jour_consolide')}, prochaine nuit {e['nuit_2026_12_26_23_55'].get('prochaine_nuit_reelle_attendue')}"
                 + (" ; PREMIERE NUIT COMMUNE PUBLIEE (deux moteurs ensemble)" if (e.get("premiere_nuit_commune") or {}).get("a_eu_lieu") else " ; nuit 2 EN ATTENTE"))
    else:
        concl = f"ECART rejeu vs reel detecte sur au moins une des {len(ecarts)} nuit(s) couverte(s) : le rejeu perd sa valeur de prediction"
    res = {
        "schema": "numenia.s71.nuits.courbe/1", "session": C.SESSION, "date": C.now_iso(),
        "honnetete": e["honnetete"], "planificateur": e["planificateur"],
        "n_nuits_prevues": N_NUITS_PREVUES,
        "n_nuits_reelles_couvertes": len(reels), "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels)),
        "nouvelles_nuits_depuis_s70": max(0, len(reels) - 1),
        "nuits_reelles_jours": e["nuits_reelles_jours"],
        "nuit_2026_12_26_23_55": e["nuit_2026_12_26_23_55"],
        "premiere_nuit_commune": e["premiere_nuit_commune"],
        "ce_soir_2355": e["ce_soir_2355"],
        "points_reels": points,
        "points_rejeu": [{"nuit": p.get("nuit"), **_resume_point(p)} for p in rejeu.get("points") or []],
        "ecarts_rejeu_vs_reel": ecarts,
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
    NUITS_DIR.mkdir(parents=True, exist_ok=True)
    C.write_json(COURBE_PATH, res)
    C.journaliser(
        "S71-nuits-etat",
        f"nuits reelles : {len(reels)}/{N_NUITS_PREVUES} couvertes ({max(0, N_NUITS_PREVUES - len(reels))} restantes), 0 simulation ; "
        f"nuit 2026-12-26 23:55 {'EUE' if e['nuit_2026_12_26_23_55']['a_eu_lieu'] else 'EN ATTENTE'} ; "
        f"ecart rejeu/reel identique={res['rejeu_identique_sur_nuits_couvertes']} ; premiere nuit commune={e['premiere_nuit_commune']['a_eu_lieu']}",
        [ETAT_PATH, COURBE_PATH], {"n_nuits_reelles_couvertes": len(reels), "nuit2_eue": e["nuit_2026_12_26_23_55"]["a_eu_lieu"]},
    )
    return res


def verifier() -> dict:
    e = C.load_json(ETAT_PATH, {}) or {}
    cb = C.load_json(COURBE_PATH, {}) or {}
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    jours = sorted(str(c.get("jour")) for c in reels)
    nuit2_eue = NUIT_2_JOUR in jours
    Ctl = []

    n2 = e.get("nuit_2026_12_26_23_55") or {}
    pc = e.get("premiere_nuit_commune") or {}
    ok_c1 = bool(
        (e.get("planificateur") or {}).get("tache_presente_xml") is True
        and e.get("cycles_reels") == len(reels) and all(not c.get("simule") for c in reels)
        and e.get("cycles_simules") == len(tous) - len(reels)
        and e.get("n_nuits_reelles_couvertes") == len(reels)
        and e.get("n_nuits_reelles_restantes") == N_NUITS_PREVUES - len(reels)
        and e.get("nuits_reelles_jours") == jours
        and jours and jours[0] == "2026-12-25"
        and n2.get("a_eu_lieu") is nuit2_eue
        and pc.get("a_eu_lieu") is nuit2_eue
        and (n2.get("a_eu_lieu") is True or (n2.get("en_attente") is True and n2.get("pas_encore_echue") is True
                                              and str(n2.get("prochaine_nuit_reelle_attendue", "")).startswith("2026-12-26T23:55")
                                              and "EN ATTENTE" in str(n2.get("constat"))))
        and (pc.get("a_eu_lieu") is True or (pc.get("en_attente") is True and "EN ATTENTE" in str(pc.get("constat"))))
        and e.get("planificateur", {}).get("arguments_xml") and "consolide" in str(e.get("planificateur", {}).get("arguments_xml"))
    )
    Ctl.append(C.controle(
        "C1-etat-nuits-reelles",
        "C1 — etat frais du sommeil reel : nuits reelles = 1/14 couverte, 13 restantes, 0 simulation, 0 acceleration ; la nuit du 2026-12-26 23:55 est publiee EN ATTENTE avec sa date exacte 2026-12-26T23:55:00+01:00 (ou EUE avec sa courbe si elle a eu lieu) ; tache planifiee presente",
        "PASS" if ok_c1 else "ECHEC", None if ok_c1 else "majeure",
        "Lecture directe des cycles reels (simule=False) du magasin S67, interrogation schtasks /XML de la tache NumeniaConsolidation_S68, horloge locale et fichiers d'etat S71 ; aucune nuit simulee comptee.",
        {"etat": {k: e.get(k) for k in ("maintenant_local", "cycles_total", "cycles_reels", "cycles_simules", "n_nuits_reelles_couvertes",
                                        "n_nuits_reelles_restantes", "nuits_reelles_jours", "dernier_jour_consolide", "planificateur")},
         "nuit_2026_12_26_23_55": n2, "premiere_nuit_commune": pc},
    ))

    # C2 — courbe et ecart rejeu/reel
    champs = ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile")
    ecarts = cb.get("ecarts_rejeu_vs_reel") or []
    ok_c2 = bool(
        cb.get("n_nuits_reelles_couvertes") == len(reels) and cb.get("n_nuits_reelles_restantes") == N_NUITS_PREVUES - len(reels)
        and len(ecarts) == len(reels)
        and all(x.get("identique") is True for x in ecarts)
        and all(all((x.get("ecart_reel_moins_rejeu") or {}).get(ch) == 0 for ch in champs) for x in ecarts)
        and cb.get("rejeu_identique_sur_nuits_couvertes") is True
        and (cb.get("resume_reel") or {}).get("n_evenements_oubli_reels") == len(C.lire_jsonl(CONS._dirs()["oubli"]))
        and (cb.get("nuit_2026_12_26_23_55") or {}).get("a_eu_lieu") is nuit2_eue
    )
    Ctl.append(C.controle(
        "C2-courbe-et-ecart",
        "C2 — la courbe reelle cumulee est recalculee depuis le magasin reel (rang 1er utile, poids des inutiles, oublis journalises) ; ecart rejeu vs reel = 0 sur la/les nuit(s) couverte(s) ; le rejeu garde sa valeur de prediction sur les nuits couvertes",
        "PASS" if ok_c2 else "ECHEC", None if ok_c2 else "majeure",
        "Recalcul independant de la reference neutre (poids 1.0) et des points reels depuis memoire_poids.json ; comparaison point par point au rejeu S67 publie (courbe.json) ; comptage des evenements d'oubli reels.",
        {"n_nuits_reelles_couvertes": cb.get("n_nuits_reelles_couvertes"), "ecarts_rejeu_vs_reel": ecarts,
         "rejeu_identique_sur_nuits_couvertes": cb.get("rejeu_identique_sur_nuits_couvertes"),
         "resume_reel": cb.get("resume_reel"), "conclusion": cb.get("conclusion")},
    ))

    # C3 — rattrapage
    rat = e.get("rattrapage") or {}
    ok_c3 = bool(rat.get("n_evenements_rattrapage_reels") == len(C.lire_jsonl(C.LAB_S67 / "nuits/rattrapages.jsonl"))
                 and (rat.get("rattrapage_publie") is False or rat.get("n_evenements_rattrapage_reels") > 0))
    Ctl.append(C.controle(
        "C3-rattrapage",
        "C3 — etat du rattrapage : aucun evenement « consolidation en retard » publie (machine allumee, aucune journee manquee) ; si la nuit 2 a eu lieu normalement, aucun rattrapage n'est cree non plus",
        "PASS" if ok_c3 else "ECHEC", None if ok_c3 else "majeure",
        "Lecture du journal reel des rattrapages S67 et de l'etat S71 ; comptage.",
        {"rattrapage": rat},
    ))

    # C4 — tri LoRA dans une nuit reelle (premiere nuit commune)
    journal = C.lire_jsonl(JOURNAL_HOOK)
    entrees_n2 = [x for x in journal if str(x.get("jour")) == NUIT_2_JOUR]
    store = C.load_json(STORE_TRI_S70, {}) or {}
    dataset_sha = C.sha256_file(ROOT / "data/lab/s68/lora/dataset.jsonl")
    tlr = e.get("tri_lora_dans_nuit_reelle") or {}
    if nuit2_eue:
        ok_c4 = bool(entrees_n2 and all(x.get("dataset_intact") is True and x.get("n_refuses") == 0 for x in entrees_n2)
                     and len((store.get("episodes") or {})) >= 169 and dataset_sha == DATASET_SHA_ATTENDU
                     and pc.get("a_eu_lieu") is True and pc.get("n_entrees_hook_journal") == len(entrees_n2)
                     and tlr.get("n_nuits_reelles_avec_tri_lora") == len(journal))
    else:
        ok_c4 = bool(len(journal) == 0 and len(entrees_n2) == 0 and pc.get("a_eu_lieu") is False
                     and "aucune nuit reelle n'a encore trie" in str(tlr.get("constat"))
                     and len((store.get("episodes") or {})) == 169 and dataset_sha == DATASET_SHA_ATTENDU
                     and tlr.get("n_nuits_reelles_avec_tri_lora") == 0)
    Ctl.append(C.controle(
        "C4-tri-lora-nuit-reelle",
        "C4 — etat du tri LoRA dans une nuit reelle : si la nuit 2 n'a pas eu lieu, 0 nuit reelle avec tri LoRA (le tri S70 etait hors nouveau cycle, hook arme pour la nuit 2) ; si elle a eu lieu, le journal du hook s70_tri porte la nuit 2 et le store 169 episodes est intact — publie tel quel, aucune nuit inventee",
        "PASS" if ok_c4 else "ECHEC", None if ok_c4 else "majeure",
        "Lecture du journal du hook data/lab/s70/nuits/tri_reel/journal_tri_lora.jsonl, du store 169 episodes et du sha du dataset ; coherence avec l'etat des cycles reels.",
        {"nuit2_eue": nuit2_eue, "n_entrees_journal_hook": len(journal), "entrees_nuit2": entrees_n2,
         "n_entrees_store": len(store.get("episodes") or {}), "dataset_sha256": dataset_sha,
         "dataset_sha_attendu": DATASET_SHA_ATTENDU, "tri_lora_dans_nuit_reelle": tlr},
    ))

    # C5 — en attente avec date (ou premiere nuit commune publiee)
    if not nuit2_eue:
        ok_c5 = bool(n2.get("en_attente") is True and n2.get("date_attendue") == NUIT_2_ATTENDUE
                     and "PAS encore eu lieu" in str(n2.get("constat"))
                     and (pc.get("date_attendue") or "").startswith("2026-12-26T23:55")
                     and "aucune nuit n'est simulee" in str(pc.get("constat")).lower()
                     and e.get("cycles_simules") == 0
                     and "0 acceleration" in str(e.get("honnetete")))
    else:
        ok_c5 = bool(n2.get("a_eu_lieu") is True and "A EU LIEU" in str(n2.get("constat"))
                     and pc.get("a_eu_lieu") is True and "PREMIERE NUIT" in str(pc.get("constat")).upper()
                     and len((cb.get("ecarts_rejeu_vs_reel") or [])) == len(reels))
    Ctl.append(C.controle(
        "C5-en-attente-date-publiee",
        "C5 — si la nuit du 2026-12-26 23:55 n'a pas encore eu lieu, l'attente est publiee AVEC SA DATE exacte (2026-12-26T23:55:00+01:00), 0 simulation, 0 acceleration ; si elle a eu lieu, la premiere nuit commune est publiee (deux moteurs ensemble) avec sa courbe et son ecart rejeu/reel — jamais feint",
        "PASS" if ok_c5 else "ECHEC", None if ok_c5 else "majeure",
        "Lecture des champs date_attendue / en_attente / constat de l'etat et de la courbe S71 ; coherence avec l'horloge et les cycles reels.",
        {"nuit2_eue": nuit2_eue, "nuit_2026_12_26_23_55": n2, "premiere_nuit_commune": pc,
         "honnetete": e.get("honnetete"), "cycles_simules": e.get("cycles_simules")},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S71 C — les nuits reelles : premiere nuit commune ou attente datee.")
    ap.add_argument("--etat", action="store_true")
    ap.add_argument("--courbe", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.etat:
        e = etat()
        print(json.dumps({k: e[k] for k in ("maintenant_local", "n_nuits_reelles_couvertes", "n_nuits_reelles_restantes",
                                             "nuits_reelles_jours", "nuit_2026_12_26_23_55", "premiere_nuit_commune")}, ensure_ascii=False, indent=1))
    if args.courbe:
        c = courbe()
        print(json.dumps({"n_nuits_reelles_couvertes": c["n_nuits_reelles_couvertes"], "n_nuits_reelles_restantes": c["n_nuits_reelles_restantes"],
                          "ecarts_rejeu_vs_reel": c["ecarts_rejeu_vs_reel"], "rejeu_identique_sur_nuits_couvertes": c["rejeu_identique_sur_nuits_couvertes"],
                          "resume_reel": c["resume_reel"], "conclusion": c["conclusion"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("C", "La premiere nuit commune : le calendrier decide",
                        "Etat frais des cycles reels, courbe reelle et ecart rejeu/reel, rattrapage, tri LoRA dans une nuit reelle, attente datee ou publication de la nuit commune.",
                        v["controles"], notes=["0 simulation, 0 acceleration : si la nuit du 2026-12-26 23:55 n'a pas eu lieu, l'attente est publiee avec sa date ; si elle a eu lieu, la premiere nuit commune est publiee avec son ecart."])
        for k, pth in (("etat_nuits", ETAT_PATH), ("courbe_reelle", COURBE_PATH)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_c_nuits", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.etat or args.courbe or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
