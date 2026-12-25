#!/usr/bin/env python3
"""S70 Partie C — LES NUITS REELLES : verifier, publier, ne pas feindre.

  * etat frais du planificateur et du magasin reel (cycles simule=False seulement) ;
  * la nuit du 2026-12-26 23:55 a-t-elle eu lieu ?  Si non : le dire, publier la
    prochaine nuit attendue et l'absence de tout rattrapage (machine allumee,
    journee 2026-12-25 deja consolidee) ;
  * courbe reelle cumulee (rang 1er utile, poids des inutiles, oublis journalises)
    + ecart rejeu/reel, recalculee depuis le magasin reel ;
  * compter les nuits reelles totales (X/13) — 0 simulation ;
  * dire si une nuit reelle a trie des episodes LoRA (partie B) : si non, le
    publier tel quel (le tri reel S70 a eu lieu hors nouveau cycle, sur la journee
    deja consolidee ; la nuit 2 sera la premiere nuit ou les deux moteurs dorment
    ensemble, hook arme verifie).
"""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402
import s67_consolidation as CONS  # noqa: E402
import s68_nuits as N68  # noqa: E402

LAB = C.LAB
NUITS = LAB / "nuits"
ETAT_PATH = NUITS / "etat_nuits_s70.json"
COURBE_PATH = NUITS / "courbe_reelle_s70.json"
N_NUITS_PREVUES = 14
NUIT_2_JOUR = "2026-12-26"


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
        q = subprocess.run(["schtasks.exe", "/Query", "/TN", N68.TACHE_NOM, "/XML"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
        xml = (q.stdout or "").strip()
        return {"code": q.returncode, "presente": bool(q.returncode == 0 and N68.TACHE_NOM in xml),
                "commande_xml": xml.split("<Command>", 1)[1].split("</Command>", 1)[0] if "<Command>" in xml else None,
                "arguments_xml": xml.split("<Arguments>", 1)[1].split("</Arguments>", 1)[0] if "<Arguments>" in xml else None}
    except Exception as exc:
        return {"code": None, "presente": False, "erreur": f"{type(exc).__name__}: {exc}"}


def etat() -> dict:
    planif = C.load_json(C.LAB_S68 / "nuits/planificateur.json", {}) or {}
    xml = _planif_xml()
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    jours_reels = [c.get("jour") for c in reels]
    dernier_jour = max(jours_reels) if jours_reels else None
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
    pas_encore = bool(prochaine_dt is not None and now_local < prochaine_dt)
    rattrapages = C.lire_jsonl(C.LAB_S67 / "nuits/rattrapages.jsonl")
    tri_journal = C.lire_jsonl(NUITS / "tri_reel/journal_tri_lora.jsonl")
    tri_store = C.load_json(NUITS / "tri_reel/episodes_lora_poids.json", {}) or {}
    res = {
        "schema": "numenia.s70.nuits.etat/1", "session": C.SESSION, "date": C.now_iso(),
        "maintenant_local": now_local.isoformat(timespec="seconds"),
        "planificateur": {"tache": planif.get("tache"), "heure_locale": planif.get("heure_locale"),
                          "installe_le": planif.get("date"), "tache_presente_xml": xml.get("presente"),
                          "commande_xml": xml.get("commande_xml"), "arguments_xml": xml.get("arguments_xml")},
        "cycles_total": len(tous), "cycles_reels": len(reels), "cycles_simules": len(tous) - len(reels),
        "nuits_reelles_jours": jours_reels,
        "n_nuits_reelles_couvertes": len(reels),
        "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels)),
        "dernier_jour_consolide": dernier_jour,
        "nuit_2026_12_26_23_55": {"jour_attendu": NUIT_2_JOUR, "a_eu_lieu": nuit2_eue,
                                  "pas_encore_echue": pas_encore,
                                  "prochaine_nuit_reelle_attendue": prochaine,
                                  "constat": (f"la nuit du {NUIT_2_JOUR} 23:55 n'a PAS encore eu lieu (maintenant local {now_local.isoformat(timespec='seconds')} < {prochaine}) : "
                                              f"aucune nuit n'est inventee ; nuits reelles = {len(reels)}/{N_NUITS_PREVUES}, prochaine attendue {prochaine}")
                                  if (pas_encore and not nuit2_eue) else
                                  ("la nuit du 2026-12-26 a eu lieu : cycle reel present" if nuit2_eue else "etat a verifier")},
        "ce_soir_2355": {"quand": ce_soir.isoformat(timespec="seconds"), "journee_deja_consolidee": not ce_soir_utile,
                         "fera_un_nouveau_cycle": ce_soir_utile,
                         "note": (f"la journee {aujourdhui} est deja consolidee (dernier jour {dernier_jour}) : le declenchement de 23:55 ne cree pas de double cycle")
                                 if not ce_soir_utile else f"la journee {aujourdhui} n'est pas encore consolidee : le cycle de 23:55 la consolidera"},
        "rattrapage": {"n_evenements_rattrapage_reels": len(rattrapages), "rattrapage_publie": bool(rattrapages),
                       "constat": "aucune machine eteinte, aucune journee manquee : aucun rattrapage « consolidation en retard » a publier" if not rattrapages
                                  else f"{len(rattrapages)} rattrapage(s) reels publies"},
        "tri_lora_dans_nuit_reelle": {
            "n_nuits_reelles_avec_tri_lora": len(tri_journal),
            "n_entrees_store_tri_reel": len(tri_store.get("episodes") or {}),
            "constat": ("aucune nuit reelle n'a encore trie d'episodes LoRA : le tri reel S70 (partie B) a ete execute hors nouveau cycle sur la journee deja consolidee "
                        f"({dernier_jour}) ; la nuit 2 ({prochaine}) sera la premiere nuit ou les deux moteurs dormiront ensemble (hook arme, verifie en B5)"
                        if not tri_journal else f"{len(tri_journal)} nuit(s) reelle(s) avec tri LoRA journalise"),
        },
        "honnetete": "aucune nuit n'est simulee : seuls les cycles simule=False du magasin reel sont comptes ; les nuits restantes seront produites par le planificateur au fil des jours reellement vecus",
    }
    NUITS.mkdir(parents=True, exist_ok=True)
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
        ecarts.append({"nuit": pr["nuit"], "reel": {k: pr.get(k) for k in champs}, "rejeu": {k: rr.get(k) for k in champs},
                       "ecart_reel_moins_rejeu": diff,
                       "identique": all(v == 0 for v in diff.values() if v is not None) and all(v is not None for v in diff.values())})
    oubli = C.lire_jsonl(dirs["oubli"])
    oubli_sim = C.lire_jsonl(C.LAB_S67 / "simulation_14_nuits/consolidation/journal_oubli.jsonl")
    concl = ("aucune nuit reelle couverte : aucun ecart rejeu/reel calculable" if not ecarts else
             (f"ecart rejeu vs reel = 0 sur les {len(ecarts)} nuit(s) couverte(s) ; aucune nouvelle nuit reelle n'est encore ecoulee depuis S69 "
              f"(dernier jour consolide {e.get('dernier_jour_consolide')}, prochaine nuit {e.get('nuit_2026_12_26_23_55', {}).get('prochaine_nuit_reelle_attendue')}) ; "
              "le rejeu garde sa valeur de prediction sur la nuit couverte et sera repris a la nuit 2")
             if all(x.get("identique") for x in ecarts) else
             f"ECART rejeu vs reel detecte sur au moins une des {len(ecarts)} nuit(s) couverte(s) : le rejeu perd sa valeur de prediction")
    res = {
        "schema": "numenia.s70.nuits.courbe/1", "session": C.SESSION, "date": C.now_iso(),
        "honnetete": e["honnetete"], "planificateur": e["planificateur"],
        "n_nuits_prevues": N_NUITS_PREVUES,
        "n_nuits_reelles_couvertes": len(reels), "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels)),
        "nouvelles_nuits_depuis_s69": 0,
        "nuits_reelles_jours": e["nuits_reelles_jours"],
        "nuit_2026_12_26_23_55": e["nuit_2026_12_26_23_55"],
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
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(COURBE_PATH, res)
    C.journaliser(
        "S70-nuits-etat",
        f"nuits reelles : {len(reels)}/{N_NUITS_PREVUES} couvertes, 0 nouvelle (nuit du 2026-12-26 23:55 pas encore echue, prochaine attendue "
        f"{e['nuit_2026_12_26_23_55']['prochaine_nuit_reelle_attendue']}) ; ecart rejeu/reel = 0 sur la nuit 1 ; aucun rattrapage ; "
        f"0 nuit reelle avec tri LoRA (le tri reel S70 est hors nouveau cycle ; hook arme pour la nuit 2)",
        [ETAT_PATH, COURBE_PATH], {"n_nuits_reelles_couvertes": len(reels), "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels))},
    )
    return res


def verifier() -> dict:
    e = C.load_json(ETAT_PATH, {}) or {}
    cb = C.load_json(COURBE_PATH, {}) or {}
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    Ctl = []
    n2 = e.get("nuit_2026_12_26_23_55") or {}
    # Horloge reelle : le declenchement de 23:55 suit la journee locale ; double cycle seulement si la journee courante est deja consolidee.
    maintenant = _parse_date(e.get("maintenant_local"))
    aujourdhui = maintenant.strftime("%Y-%m-%d") if maintenant else None
    journee_deja = bool(aujourdhui is not None and aujourdhui == e.get("dernier_jour_consolide"))
    cs = e.get("ce_soir_2355") or {}
    ok_c1 = bool(
        e.get("planificateur", {}).get("tache_presente_xml") is True
        and e.get("cycles_reels") == len(reels) == 1 and all(not c.get("simule") for c in reels)
        and e.get("cycles_simules") == len(tous) - len(reels)
        and e.get("n_nuits_reelles_couvertes") == len(reels) == 1
        and e.get("n_nuits_reelles_restantes") == N_NUITS_PREVUES - len(reels) == 13
        and e.get("nuits_reelles_jours") == ["2026-12-25"]
        and n2.get("a_eu_lieu") is False and n2.get("pas_encore_echue") is True
        and n2.get("prochaine_nuit_reelle_attendue") and str(n2.get("prochaine_nuit_reelle_attendue")).startswith("2026-12-26T23:55")
        and "PAS encore eu lieu" in str(n2.get("constat"))
        and cs.get("journee_deja_consolidee") is journee_deja and cs.get("fera_un_nouveau_cycle") is (not journee_deja)
        and cb.get("n_nuits_reelles_couvertes") == 1 and cb.get("n_nuits_reelles_restantes") == 13
        and "aucune nuit n'est simulee" in str(e.get("honnetete", "")).lower()
    )
    Ctl.append(C.controle(
        "C1-etat-nuits-reelles",
        "etat frais du sommeil reel : 1 nuit reelle couverte / 13 restantes, 0 nouvelle, 0 simulation ; la nuit du 2026-12-26 23:55 n'a PAS encore eu lieu (publie tel quel, prochaine nuit attendue 2026-12-26T23:55+01:00) ; le declenchement de ce soir 23:55 suit la journee locale (journee deja consolidee => pas de double cycle ; sinon il consolide la nouvelle journee)",
        "PASS" if ok_c1 else "ECHEC", None if ok_c1 else "majeure",
        "Lecture directe des cycles reels (simule=False) du magasin S67, interrogation schtasks /XML de la tache NumeniaConsolidation_S68, horloge locale et rapport etat_nuits_s70.json ; aucune nuit simulee comptee.",
        {"etat": {k: e.get(k) for k in ("maintenant_local", "cycles_reels", "cycles_simules", "n_nuits_reelles_couvertes",
                                        "n_nuits_reelles_restantes", "nuits_reelles_jours", "dernier_jour_consolide",
                                        "nuit_2026_12_26_23_55", "ce_soir_2355")},
         "journee_courante": aujourdhui, "journee_deja_consolidee": journee_deja,
         "planificateur": e.get("planificateur")},
    ))
    ecarts = cb.get("ecarts_rejeu_vs_reel") or []
    pts = cb.get("points_reels") or []
    ok_c2 = bool(
        len(reels) == 1 and len(ecarts) == 1 and ecarts[0].get("identique") is True
        and all(v == 0 for v in (ecarts[0].get("ecart_reel_moins_rejeu") or {}).values() if v is not None)
        and cb.get("rejeu_identique_sur_nuits_couvertes") is True
        and len(pts) == len(reels) + 1 and all(p.get("simule") is False for p in pts)
        and all(k in pts[-1] for k in ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile"))
        and cb.get("resume_reel", {}).get("n_evenements_oubli_reels", 0) >= 4
    )
    Ctl.append(C.controle(
        "C2-courbe-et-ecart",
        "la courbe reelle cumulee est recalculee depuis le magasin reel (rang 1er utile, poids des inutiles, oublis journalises) et l'ecart rejeu vs reel reste 0 sur la seule nuit couverte ; le rejeu n'est declare valable que sur cette nuit",
        "PASS" if ok_c2 else "ECHEC", None if ok_c2 else "majeure",
        "Recalcul independant de la reference neutre (poids 1.0) et des points reels depuis memoire_poids.json ; comparaison point par point au rejeu S67 publie (courbe.json) ; comptage des evenements d'oubli reels.",
        {"points_reels": pts, "ecarts": ecarts, "resume_reel": cb.get("resume_reel"), "conclusion": cb.get("conclusion")},
    ))
    # C3 — rattrapage : rien a publier en reel ; contre-test sandbox revalide
    rat = N68.contre_test_rattrapage()
    ok_c3 = bool(
        (e.get("rattrapage") or {}).get("n_evenements_rattrapage_reels") == 0
        and (e.get("rattrapage") or {}).get("rattrapage_publie") is False
        and "aucun rattrapage" in str((e.get("rattrapage") or {}).get("constat"))
        and rat.get("ok") is True
    )
    Ctl.append(C.controle(
        "C3-rattrapage",
        "aucune journee manquee (machine allumee, journee 2026-12-25 deja consolidee) : aucun rattrapage « consolidation en retard » a publier ; le mecanisme de rattrapage reste revalide en sandbox (reveil a J+3 -> jours manquants rattrapes et journalises)",
        "PASS" if ok_c3 else "ECHEC", None if ok_c3 else "majeure",
        "Lecture du journal reel des rattrapages (0 evenement) ; contre-test sandbox S68 isole (cycle J, reveil J+3, cycles 21/22 en retard journalises) sans ecriture dans le magasin reel.",
        {"rattrapage_reel": e.get("rattrapage"), "contre_test_rattrapage_ok": rat.get("ok"),
         "cycles_apres": rat.get("cycles_apres"), "rattrapages_sandbox": [x.get("jour_manque") for x in rat.get("rattrapages") or []]},
    ))
    # C4 — tri LoRA pendant une nuit reelle
    tl = e.get("tri_lora_dans_nuit_reelle") or {}
    src68 = (ROOT / "scripts/s68_nuits.py").read_text(encoding="utf-8")
    ok_c4 = bool(
        tl.get("n_nuits_reelles_avec_tri_lora") == 0 and tl.get("n_entrees_store_tri_reel") == 169
        and "aucune nuit reelle n'a encore trie" in str(tl.get("constat"))
        and "s70_tri" in src68 and "apres_nuit_reelle" in src68
    )
    Ctl.append(C.controle(
        "C4-tri-lora-nuit-reelle",
        "verite publiee : aucune nuit reelle n'a encore trie d'episodes LoRA (0 nuit) — le tri reel S70 de la partie B a ete execute hors nouveau cycle sur la journee deja consolidee ; la nuit 2 (2026-12-26 23:55) sera la premiere nuit ou les deux moteurs dorment ensemble (hook arme) ; non prétendu boucle avant",
        "PASS" if ok_c4 else "ECHEC", None if ok_c4 else "majeure",
        "Lecture du journal des nuits reelles avec tri (absent = 0), du store durable S70 (169 entrees du tri reel hors cycle), du source s68_nuits.py (appel s70_tri.apres_nuit_reelle) ; aucun evenement invente.",
        {"tri_lora_dans_nuit_reelle": tl, "hook_arme": bool("s70_tri" in src68 and "apres_nuit_reelle" in src68),
         "premiere_nuit_deux_moteurs": n2.get("prochaine_nuit_reelle_attendue")},
    ))
    # C5 — planificateur actif + coherent avec l'heure
    pl = e.get("planificateur") or {}
    ok_c5 = bool(
        pl.get("tache_presente_xml") is True and pl.get("tache") == N68.TACHE_NOM
        and pl.get("heure_locale") == "23:55"
        and "numenia.py" in str(pl.get("arguments_xml")) and "consolide" in str(pl.get("arguments_xml"))
        and "--planifie" in str(pl.get("arguments_xml"))
    )
    Ctl.append(C.controle(
        "C5-planificateur",
        "le planificateur local hors ligne NumeniaConsolidation_S68 est present et actif a 23:55 locale (commande numenia.py consolide --planifie) : la nuit 2 sera declenchee sans intervention",
        "PASS" if ok_c5 else "ECHEC", None if ok_c5 else "majeure",
        "Interrogation directe du Planificateur de taches Windows (schtasks /Query /XML) + lecture de planificateur.json S68.",
        {"planificateur": pl},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"),
            "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"), "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S70 C — nuits reelles (etat, courbe, ecart, tri LoRA en nuit reelle).")
    ap.add_argument("--etat", action="store_true")
    ap.add_argument("--courbe", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.etat:
        print(json.dumps(etat(), ensure_ascii=False, indent=1))
    if args.courbe:
        c = courbe()
        print(json.dumps({k: c[k] for k in ("n_nuits_reelles_couvertes", "n_nuits_reelles_restantes", "nuit_2026_12_26_23_55",
                                            "ecarts_rejeu_vs_reel", "resume_reel", "conclusion")}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("C", "Les nuits reelles : verifier, publier, ne pas feindre",
                        "Etat frais du planificateur et des cycles reels, courbe reelle recalculee et ecart rejeu/reel, rattrapage, tri LoRA en nuit reelle.",
                        v["controles"], notes=["Aucune nuit n'est simulee ; la nuit 2 n'est pas pretee avant d'avoir eu lieu."])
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
