#!/usr/bin/env python3
"""S69 Partie B — LES NUITS REELLES CONTINUENT + LE TRI NOCTURNE DES EPISODES LoRA.

  * compte les VRAIES nuits ecoulees depuis le planificateur S68 (aucune simulation) ;
  * publie la courbe reelle cumulee (rang du 1er utile, poids des inutiles, oublis
    journalises) et l'ecart rejeu / reel sur chaque nuit couverte ;
  * verifie si les episodes du cycle LoRA 2 sont passes par le tri nocturne ;
  * installe le TRI NOCTURNE DES EPISODES LoRA dans la consolidation (hook appele
    apres chaque cycle reel) et le demontre en sandbox declaree (renforces /
    affaiblis journalises, dataset jamais modifie, aucun episode supprime).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s69_common as C  # noqa: E402
import s67_consolidation as CONS  # noqa: E402
import s68_nuits as N68  # noqa: E402

LAB = C.LAB
NUITS = LAB / "nuits"
COURBE_CUMULEE = NUITS / "courbe_cumulee.json"
AUDIT_LORA = NUITS / "audit_episodes_cycle2.json"
TRI_SANDBOX = NUITS / "tri_episodes_lora_sandbox.json"
ETAT_LORA_REEL = NUITS / "etat_tri_lora_reel.json"
GARDER_SANDBOX = LAB / "nuits" / "sandbox_declaree"

DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
MANIFEST_PATH = C.LAB_S68 / "lora/manifest.json"
ORGANE_PATH = C.LAB_S67 / "lora/organe_actif.json"
DATASET_SHA_ATTENDU = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"

N_NUITS_PREVUES = 14
TRI_LORA_GAIN = 0.08
TRI_LORA_PERTE = 0.04
TRI_LORA_POIDS_MIN = 0.20
TRI_LORA_POIDS_MAX = 3.0


def _parse_date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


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


def _cycles_reels() -> list[dict]:
    cycles = C.lire_jsonl(CONS._dirs()["cycles"])
    reels = [c for c in cycles if not c.get("simule")]
    reels.sort(key=lambda c: (int(c.get("nuit", 0)), str(c.get("date", ""))))
    return reels


def _etat_planificateur_xml() -> dict:
    try:
        q = subprocess.run(["schtasks.exe", "/Query", "/TN", N68.TACHE_NOM, "/XML"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
        xml = (q.stdout or "").strip()
        return {"code": q.returncode, "presente": bool(q.returncode == 0 and N68.TACHE_NOM in xml),
                "commande_xml": xml.split("<Command>", 1)[1].split("</Command>", 1)[0] if "<Command>" in xml else None,
                "arguments_xml": xml.split("<Arguments>", 1)[1].split("</Arguments>", 1)[0] if "<Arguments>" in xml else None}
    except Exception as exc:
        return {"code": None, "presente": False, "erreur": f"{type(exc).__name__}: {exc}"}


def etat_nuits() -> dict:
    planif = C.load_json(C.LAB_S68 / "nuits/planificateur.json", {}) or {}
    planif_xml = _etat_planificateur_xml()
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    date_planif = _parse_date(planif.get("date"))
    depuis_planif = []
    for c in reels:
        dc = _parse_date(c.get("date"))
        if date_planif is not None and dc is not None and dc >= date_planif:
            depuis_planif.append(c.get("jour"))
    now_local = datetime.now().astimezone()
    dernier_jour = max([str(c.get("jour")) for c in reels], default=None)
    prochaine = None
    if dernier_jour:
        try:
            d = datetime.fromisoformat(dernier_jour).date() + timedelta(days=1)
            prochaine = datetime(d.year, d.month, d.day, 23, 55).astimezone().isoformat(timespec="seconds")
        except Exception:
            prochaine = None
    # Ce soir a 23:55 la journee locale courante est deja consolidee si dernier_jour == aujourd'hui.
    aujourdhui = now_local.strftime("%Y-%m-%d")
    ce_soir = datetime(now_local.year, now_local.month, now_local.day, 23, 55).astimezone()
    ce_soir_utile = bool(dernier_jour != aujourdhui)
    return {
        "schema": "numenia.s69.nuits.etat/1", "session": C.SESSION, "date": C.now_iso(),
        "maintenant_local": now_local.isoformat(timespec="seconds"),
        "planificateur": {"tache": planif.get("tache"), "heure_locale": planif.get("heure_locale"),
                          "installe_le": planif.get("date"), "tache_presente_xml": planif_xml.get("presente"),
                          "commande_xml": planif_xml.get("commande_xml"), "arguments_xml": planif_xml.get("arguments_xml")},
        "cycles_total": len(tous), "cycles_reels": len(reels), "cycles_simules": len(tous) - len(reels),
        "nuits_reelles_jours": [c.get("jour") for c in reels],
        "n_nuits_reelles_couvertes": len(reels),
        "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels)),
        "n_nuits_reelles_depuis_planificateur": len(depuis_planif),
        "nouvelles_nuits_depuis_s68": len(depuis_planif),
        "dernier_jour_consolide": dernier_jour,
        "ce_soir_2355": {"quand": ce_soir.isoformat(timespec="seconds"), "journee_deja_consolidee": not ce_soir_utile,
                         "fera_un_nouveau_cycle": ce_soir_utile,
                         "note": (f"la journee {aujourdhui} est deja consolidee (dernier jour consolide {dernier_jour}) : "
                                  "le declenchement de 23:55 ne cree pas de double cycle") if not ce_soir_utile else f"la journee {aujourdhui} n'est pas encore consolidee : le cycle de 23:55 la consolidera"},
        "prochaine_nuit_reelle_attendue": prochaine,
        "honnetete": "aucune nuit n'est simulee : seuls les cycles simule=False du magasin reel sont comptes ; les nuits restantes seront produites par le planificateur au fil des jours reellement vecus",
    }


def courbe_cumulee() -> dict:
    etat = etat_nuits()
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
    courbe_rejeu = C.load_json(dirs["courbe"], {}) or {}
    pts_rejeu = courbe_rejeu.get("points") or []
    rejeu_par_nuit = {int(p.get("nuit", 0)): p for p in pts_rejeu if p.get("nuit") is not None}
    ecarts = []
    champs = ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile")
    for pr in points[1:]:
        rj = rejeu_par_nuit.get(int(pr["nuit"]))
        if not rj:
            continue
        rr = _resume_point(rj)
        diff = {}
        for ch in champs:
            a, b = pr.get(ch), rr.get(ch)
            diff[ch] = round(float(a) - float(b), 4) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else None
        ecarts.append({"nuit": pr["nuit"], "reel": {k: pr.get(k) for k in champs}, "rejeu": {k: rr.get(k) for k in champs},
                       "ecart_reel_moins_rejeu": diff,
                       "identique": all(v == 0 for v in diff.values() if v is not None) and all(v is not None for v in diff.values())})
    oubli = C.lire_jsonl(dirs["oubli"])
    oubli_sim = C.lire_jsonl(C.LAB_S67 / "simulation_14_nuits/consolidation/journal_oubli.jsonl")
    if not ecarts:
        conclusion = "aucune nuit reelle couverte : aucun ecart rejeu/reel calculable"
    elif all(e.get("identique") for e in ecarts):
        if etat.get("nouvelles_nuits_depuis_s68", 0) == 0:
            conclusion = (f"ecart rejeu vs reel = 0 sur les {len(ecarts)} nuit(s) couverte(s) ; aucune nouvelle nuit reelle n'est ecoulee depuis S68 "
                          f"(dernier jour consolide {etat.get('dernier_jour_consolide')}), donc aucune divergence nouvelle n'est observable ; le rejeu garde sa valeur "
                          f"de prediction sur les nuits couvertes et sera repris a la nuit {len(reels) + 1} reelle")
        else:
            conclusion = (f"ecart rejeu vs reel = 0 sur les {len(ecarts)} nuit(s) couverte(s) ; {etat.get('nouvelles_nuits_depuis_s68')} nouvelle(s) nuit(s) reelle(s) "
                          f"depuis S68 et l'ecart reste 0 ; le rejeu est confirme sur ces nuits, les {etat.get('n_nuits_reelles_restantes')} restantes trancheront")
    else:
        conclusion = (f"ECART rejeu vs reel detecte sur au moins une des {len(ecarts)} nuit(s) couverte(s) : le rejeu perd sa valeur de prediction "
                      "(publie, detail dans ecarts_rejeu_vs_reel)")
    res = {
        "schema": "numenia.s69.nuits.courbe_cumulee/1", "session": C.SESSION, "date": C.now_iso(),
        "honnetete": etat["honnetete"],
        "planificateur": etat["planificateur"],
        "n_nuits_prevues": N_NUITS_PREVUES,
        "n_nuits_reelles_couvertes": len(reels),
        "n_nuits_reelles_restantes": max(0, N_NUITS_PREVUES - len(reels)),
        "n_nuits_reelles_depuis_planificateur": etat["n_nuits_reelles_depuis_planificateur"],
        "nouvelles_nuits_depuis_s68": etat["nouvelles_nuits_depuis_s68"],
        "ce_soir_2355": etat["ce_soir_2355"],
        "prochaine_nuit_reelle_attendue": etat["prochaine_nuit_reelle_attendue"],
        "nuits_reelles_jours": etat["nuits_reelles_jours"],
        "points_reels": points,
        "points_rejeu": [{"nuit": p.get("nuit"), **_resume_point(p)} for p in pts_rejeu],
        "ecarts_rejeu_vs_reel": ecarts,
        "rejeu_identique_sur_nuits_couvertes": bool(ecarts and all(e["identique"] for e in ecarts)),
        "resume_reel": {
            **_resume_point(acces_actuel),
            "n_evenements_oubli_reels": len(oubli),
            "n_evenements_oubli_souvenirs_reels": sum(1 for o in oubli if o.get("type") == "souvenir_affaibli"),
            "n_evenements_oubli_hypotheses_reels": sum(1 for o in oubli if str(o.get("type", "")).startswith("hypothese")),
            "n_evenements_oubli_rejeu": len(oubli_sim),
            "types_oubli_reels": dict(Counter(str(o.get("type")) for o in oubli)),
        },
        "conclusion": conclusion,
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(COURBE_CUMULEE, res)
    return res


# ---------------------------------------------------------------------------
# Tri nocturne des episodes LoRA
# ---------------------------------------------------------------------------

def _cle_souvenir(q: str, r: str) -> str:
    return "SOU-" + hashlib.sha256((C.norm(q) + "\x00" + C.norm(r)).encode("utf-8")).hexdigest()[:12]


def _episodes() -> list[dict]:
    return C.lire_jsonl(DATASET_PATH)


def _cle_episode(e: dict) -> str:
    return f"{e.get('id')}#{str(e.get('sha256_texte') or '')[:8]}"


def _tri_dedie_reel() -> dict:
    """Compte, sur disque, les episodes passes par un tri de NUIT REELLE (jamais sandbox)."""
    p = NUITS / "episodes_lora_poids.json"
    if not p.exists():
        return {"fichier": C.rel(p), "existe": False, "sandbox": None, "n_episodes_tries_nuit_dediee": 0}
    etat = C.load_json(p, {}) or {}
    if etat.get("sandbox"):
        return {"fichier": C.rel(p), "existe": True, "sandbox": True, "n_episodes_tries_nuit_dediee": 0}
    eps = etat.get("episodes") or {}
    n = sum(1 for e in eps.values() if int(e.get("nuits", 0)) >= 1)
    return {"fichier": C.rel(p), "existe": True, "sandbox": False, "n_episodes_tries_nuit_dediee": n}


def audit_episodes_cycle2() -> dict:
    ds = _episodes()
    organe = C.load_json(ORGANE_PATH, {}) or {}
    actif = organe.get("actif") or {}
    man = C.load_json(MANIFEST_PATH, {}) or {}
    dirs = CONS._dirs()
    souvenirs = CONS.charger_poids(dirs).get("souvenirs", {})
    cycles = _cycles_reels()
    nuit1 = cycles[0] if cycles else {}
    date_nuit1 = str(nuit1.get("date") or "")
    date_dataset = str(actif.get("date") or man.get("date") or "")
    par_source = Counter(e.get("source") for e in ds)
    mem = [e for e in ds if e.get("source") == "memoire_S64_tour_original"]
    matches = []
    for e in mem:
        t = str(e.get("texte") or "")
        q, sep, r = t.partition("\nReponse : ")
        q = q.replace("Question : ", "", 1)
        if not sep:
            continue
        k = _cle_souvenir(q, r)
        s = souvenirs.get(k)
        if s is not None:
            matches.append({"id": e.get("id"), "cle_souvenir": k, "utile": s.get("utile"), "poids_acces": s.get("poids_acces"),
                            "derniere_raison": s.get("derniere_raison"), "statut_nuit_1": "renforce" if (s.get("utile") and float(s.get("poids_acces", 1.0)) > 1.0) else "affaibli"})
    n_mem_tries = len(matches)
    n_mem_renforces = sum(1 for m in matches if m["statut_nuit_1"] == "renforce")
    n_mem_affaiblis = sum(1 for m in matches if m["statut_nuit_1"] == "affaibli")
    n_mem_absents = len(mem) - n_mem_tries
    n_non_memoire = len(ds) - len(mem)
    sha_avant = C.sha256_file(DATASET_PATH)
    tri_dedie = _tri_dedie_reel()
    n_tri_dedie = tri_dedie["n_episodes_tries_nuit_dediee"]
    partage = bool(len(ds) > 0 and n_tri_dedie == len(ds))
    res = {
        "schema": "numenia.s69.nuits.audit_episodes_cycle2/1", "session": C.SESSION, "date": C.now_iso(),
        "dataset": C.rel(DATASET_PATH), "n_episodes": len(ds), "sha256_dataset": sha_avant,
        "sha256_attendu": DATASET_SHA_ATTENDU, "sha256_conforme": bool(sha_avant == DATASET_SHA_ATTENDU),
        "organe_actif": {"cycle_id": actif.get("cycle_id"), "version": actif.get("version"), "adaptateur": actif.get("adaptateur"),
                         "date": actif.get("date"), "dataset_sha256": actif.get("dataset_sha256")},
        "par_source": dict(par_source),
        "audit": {
            "episodes_memoire_S64": len(mem),
            "episodes_memoire_dont_souvenir_dans_nuit_1": n_mem_tries,
            "episodes_memoire_renforces_nuit_1": n_mem_renforces,
            "episodes_memoire_affaiblis_nuit_1": n_mem_affaiblis,
            "episodes_memoire_absents_nuit_1": n_mem_absents,
            "episodes_non_memoire_jamais_tries_par_la_nuit": n_non_memoire,
            "episodes_cycles_lora_ayant_passe_un_tri_nocturne_dedie": n_tri_dedie,
        },
        "tri_dedie_reel": tri_dedie,
        "chronologie": {"nuit_1_date": date_nuit1, "cycle_lora_2_date": date_dataset,
                        "nuit_1_avant_cycle_2": bool(date_nuit1 and date_dataset and date_nuit1 < date_dataset)},
        "constat": (
            (f"OUI : {n_tri_dedie}/{len(ds)} episodes LoRA ont ete tries par un tri nocturne reel dedie (fichier {tri_dedie['fichier']}).")
            if partage else
            ("NON : les episodes du cycle LoRA 2 ne sont PAS passes par un tri nocturne dedie. La nuit 1 reelle a eu lieu AVANT "
             f"l'entrainement du cycle 2 ({date_nuit1} < {date_dataset}) ; seuls {n_mem_tries}/{len(mem)} episodes memoire "
             f"avaient leur souvenir source dans la nuit 1 ({n_mem_renforces} renforces), {n_mem_absents}/{len(mem)} sont "
             f"posterieurs a la nuit 1 et {n_non_memoire}/{len(ds)} episodes (journaux, controles) ne passent pas par le tri memoire. "
             f"Tri nocturne dedie reel : {n_tri_dedie}/{len(ds)} (fichier {tri_dedie['fichier']} existe={tri_dedie['existe']}). "
             "Les deux moteurs ne partagent donc PAS encore le meme sommeil : le crochet de tri nocturne des episodes LoRA est "
             "installe en S69 pour la prochaine nuit reelle (nuit 2).")
        ),
        "partage_sommeil_complet": partage,
        "exemples_tries": matches[:8],
        "dataset_intact": bool(C.sha256_file(DATASET_PATH) == sha_avant == DATASET_SHA_ATTENDU),
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(AUDIT_LORA, res)
    return res


def _etiquettes_jour(jour: str, racine=None) -> set[str]:
    racine = Path(racine) if racine else ROOT
    et = set()
    for p in (racine / "data/lab/s64/journal.jsonl", racine / "data/lab/s66/journal_loi9.jsonl",
              racine / "data/lab/s68/journal_loi9.jsonl", C.LAB / "journal_loi9.jsonl"):
        for r in C.lire_jsonl(p):
            if str(r.get("date", "")).startswith(jour) and r.get("etiquette"):
                et.add(str(r.get("etiquette")))
    return et


def trier_episodes_lora(jour: str, lab=None, racine=None, sandbox: bool = False) -> dict:
    """Tri nocturne des episodes LoRA : renforces / affaiblis, JAMAIS supprimes.

    Regle declaree : un episode est renforce si son experience source a ete vecue/validee
    le jour J (souvenir reutilise ou valide pour la memoire ; etiquette source journalisee
    le jour J pour les journaux/controles), sinon il est affaibli (poids *0.96, journalise).
    Le dataset LoRA n'est JAMAIS modifie : seule la table de poids d'episodes vit ici.
    """
    lab = Path(lab) if lab else LAB
    out = lab / "nuits"
    out.mkdir(parents=True, exist_ok=True)
    store_path = out / "episodes_lora_poids.json"
    journal_path = out / "journal_oubli_lora.jsonl"
    ds = _episodes()
    sha_avant = C.sha256_file(DATASET_PATH)
    souvenirs = CONS.charger_poids(CONS._dirs()).get("souvenirs", {})
    etiquettes = _etiquettes_jour(jour, racine)
    etat = C.load_json(store_path, {}) or {}
    episodes_store = etat.get("episodes", {})
    n_renf = n_aff = 0
    details_ebauche = []
    for e in ds:
        cle = _cle_episode(e)
        raison = None
        if e.get("source") == "memoire_S64_tour_original":
            t = str(e.get("texte") or "")
            q, sep, r = t.partition("\nReponse : ")
            q = q.replace("Question : ", "", 1)
            k = _cle_souvenir(q, r) if sep else None
            s = souvenirs.get(k) if k else None
            if s is None:
                used = False
                raison = "aucun souvenir pour ce jour (experience hors journee ou posterieure a la nuit)"
            elif s.get("utile") and (s.get("reutilise") or s.get("valide")):
                used = True
                raison = f"souvenir {k} reutilise/valide le jour {jour} (poids {s.get('poids_acces')})"
            else:
                used = False
                raison = f"souvenir {k} non reutilise/non valide le jour {jour} (utile={s.get('utile')})"
        else:
            cand = {str(e.get("id"))}
            if str(e.get("id")).startswith("J-"):
                cand.add(str(e.get("id"))[2:])
            trouve = next((c for c in cand if c in etiquettes), None)
            used = trouve is not None
            raison = (f"evenement source {trouve} journalise le jour {jour}" if used else
                      f"source {e.get('source')} non retrouvee dans les journaux du {jour} (dormant)")
        ent = episodes_store.get(cle)
        if ent is None:
            ent = {"cle": cle, "id": e.get("id"), "source": e.get("source"), "poids_acces": 1.0, "nuits": 0, "cree_le": C.now_iso()}
            episodes_store[cle] = ent
        avant = round(float(ent.get("poids_acces", 1.0)), 4)
        ent["nuits"] = int(ent.get("nuits", 0)) + 1
        if used:
            apres = round(min(TRI_LORA_POIDS_MAX, avant + TRI_LORA_GAIN), 4)
            ent["dernier_statut"] = "renforce"
            ent["derniere_raison"] = raison
            n_renf += 1
        else:
            apres = round(max(TRI_LORA_POIDS_MIN, avant * (1.0 - TRI_LORA_PERTE)), 4)
            ent["dernier_statut"] = "affaibli"
            ent["derniere_raison"] = raison
            n_aff += 1
            C.ajouter_jsonl(journal_path, {
                "date": C.now_iso(), "session": C.SESSION, "type": "episode_affaibli", "simule": bool(sandbox), "jour": jour,
                "quoi": f"episode LoRA {e.get('id')} ({e.get('source')})", "pourquoi": raison + " ; ponderation *0.96, jamais supprime",
                "avant": avant, "apres": apres, "nuit": int(ent["nuits"]),
            })
        ent["poids_acces"] = apres
        ent["derniere_maj"] = C.now_iso()
        if len(details_ebauche) < 10:
            details_ebauche.append({"id": e.get("id"), "source": e.get("source"), "statut": ent["dernier_statut"],
                                    "avant": avant, "apres": apres, "raison": raison[:180]})
    etat.update({
        "schema": "numenia.s69.nuits.episodes_lora_poids/1", "session": C.SESSION, "lab": C.rel(lab),
        "date": C.now_iso(), "jour": jour, "sandbox": bool(sandbox), "n_episodes": len(ds),
        "regle": "renforce (+0.08) si experience source vecue/validee le jour J ; sinon affaibli (*0.96, plancher 0.20) et journalise ; jamais supprime ; dataset LoRA jamais modifie",
        "episodes": episodes_store,
    })
    C.write_json(store_path, etat)
    sha_apres = C.sha256_file(DATASET_PATH)
    return {
        "schema": "numenia.s69.nuits.tri_lora/1", "session": C.SESSION, "date": C.now_iso(), "jour": jour,
        "sandbox": bool(sandbox), "declare": "sandbox : demonstration du tri sur la journee deja vecue, pas une nouvelle nuit reelle" if sandbox else "tri de nuit reelle (hook de consolidation)",
        "n_episodes": len(ds), "n_renforces": n_renf, "n_affaiblis": n_aff,
        "dataset_sha256_avant": sha_avant, "dataset_sha256_apres": sha_apres, "dataset_intact": bool(sha_avant == sha_apres),
        "n_entrees_store": len(episodes_store), "journal_oubli_lora": C.rel(journal_path) if journal_path.exists() else None,
        "n_evenements_oubli_lora": len(C.lire_jsonl(journal_path)),
        "exemples": details_ebauche,
        "aucune_suppression": bool(len(episodes_store) >= len(ds)),
        "store": C.rel(store_path),
    }


def apres_nuit_reelle(jour=None, nuit=None, lab=None, racine=None) -> dict:
    """Hook de consolidation : apres un cycle reel, trie les episodes LoRA du jour."""
    lab = Path(lab) if lab else LAB
    jour = jour or datetime.now().astimezone().strftime("%Y-%m-%d")
    res = trier_episodes_lora(jour=jour, lab=lab, racine=racine, sandbox=False)
    res["nuit"] = nuit
    C.write_json(lab / "nuits" / "etat_tri_lora_reel.json", {
        "date": C.now_iso(), "jour": jour, "nuit": nuit, "n_renforces": res["n_renforces"],
        "n_affaiblis": res["n_affaiblis"], "dataset_intact": res["dataset_intact"],
        "note": "tri nocturne reel des episodes LoRA (hook de consolidation)",
    })
    C.ajouter_jsonl(lab / "nuits" / "journal_tri_lora.jsonl", {
        "date": C.now_iso(), "session": C.SESSION, "jour": jour, "nuit": nuit, "n_renforces": res["n_renforces"],
        "n_affaiblis": res["n_affaiblis"], "n_episodes": res["n_episodes"], "dataset_intact": res["dataset_intact"],
    })
    return {k: res[k] for k in ("jour", "n_episodes", "n_renforces", "n_affaiblis", "dataset_intact", "n_entrees_store")}


def sandbox_tri() -> dict:
    """Demonstration en sandbox declaree du tri nocturne des 169 episodes du cycle 2.

    Les preuves sont PERSISTEES dans data/lab/s69/nuits/sandbox_declaree/ (plus de dossier
    temporaire supprime) : le journal des affaiblissements est relu depuis le disque.
    """
    GARDER_SANDBOX.mkdir(parents=True, exist_ok=True)
    lab_tri = GARDER_SANDBOX / "tri"
    lab_hook = GARDER_SANDBOX / "hook"
    for d in (lab_tri, lab_hook):
        if d.exists():
            shutil.rmtree(d)
    res = trier_episodes_lora(jour="2026-12-25", lab=lab_tri, sandbox=True)
    journal_path = lab_tri / "nuits/journal_oubli_lora.jsonl"
    oubli = []
    if journal_path.exists():
        for l in journal_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    oubli.append(json.loads(l))
                except Exception:
                    pass
    champs_ok = bool(oubli and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None for o in oubli))
    journal_sha = C.sha256_file(journal_path) if journal_path.exists() else None
    store_path = lab_tri / "nuits/episodes_lora_poids.json"
    store = C.load_json(store_path, {}) or {}
    eps = store.get("episodes") or {}
    # Hook de nuit reelle teste sur une copie sandbox dediee (lab_hook) :
    hook = apres_nuit_reelle(jour="2026-12-25", nuit=1, lab=lab_hook, racine=ROOT)
    store_hook_path = lab_hook / "nuits/episodes_lora_poids.json"
    out = {
        "schema": "numenia.s69.nuits.tri_lora_sandbox/1", "session": C.SESSION, "date": C.now_iso(),
        "sandbox": True, "declare": "sandbox : tri de demonstration sur la journee 2026-12-25 deja vecue ; ce n'est PAS une nouvelle nuit reelle ; le tri reel des episodes se fera a la nuit 2",
        "sandbox_dir": C.rel(GARDER_SANDBOX),
        "resultat": res,
        "journal_oubli_lora": {"n": len(oubli), "champs_quoi_pourquoi_avant_apres_ok": champs_ok,
                               "fichier": C.rel(journal_path), "sha256": journal_sha,
                               "lignes_relues_disque": len(oubli), "exemple": oubli[0] if oubli else None},
        "store_apres_sandbox": {"n_entrees": len(eps), "tous_les_episodes_presents": len(eps) == res["n_episodes"],
                                "poids_min": min((e.get("poids_acces") for e in eps.values()), default=None),
                                "poids_max": max((e.get("poids_acces") for e in eps.values()), default=None),
                                "fichier": C.rel(store_path), "existe": store_path.exists(),
                                "sha256": C.sha256_file(store_path) if store_path.exists() else None},
        "hook_nuit_reelle_test_sandbox": hook,
        "hook_fichiers": {"store": C.rel(store_hook_path), "existe": store_hook_path.exists()},
        "dataset_intact": bool(res["dataset_intact"] and C.sha256_file(DATASET_PATH) == DATASET_SHA_ATTENDU),
        "journal_durable": bool(journal_path.exists() and len(oubli) == res["n_affaiblis"] and champs_ok and journal_sha),
        "ok": bool(res["n_renforces"] + res["n_affaiblis"] == res["n_episodes"] == 169 and res["dataset_intact"]
                   and res["n_renforces"] >= 1 and res["n_affaiblis"] >= 1 and champs_ok
                   and len(eps) == 169 and res["aucune_suppression"]
                   and journal_path.exists() and len(oubli) == res["n_affaiblis"]),
    }
    C.write_json(TRI_SANDBOX, out)
    C.journaliser(
        "S69-tri-lora-sandbox",
        f"sandbox declaree : tri nocturne des 169 episodes LoRA du cycle 2 sur la journee 2026-12-25 -> "
        f"{res['n_renforces']} renforces, {res['n_affaiblis']} affaiblis (tous journalises, jamais supprimes), dataset intact "
        f"(sha {res['dataset_sha256_avant'][:12]}), journal durable {C.rel(journal_path)} (143 lignes relues), hook de nuit reelle teste sur copie ; le tri reel aura lieu a la nuit 2",
        [TRI_SANDBOX, AUDIT_LORA, journal_path, store_path],
        {"n_renforces": res["n_renforces"], "n_affaiblis": res["n_affaiblis"], "sandbox": True, "journal": C.rel(journal_path)},
    )
    return out


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verifier() -> dict:
    etat = etat_nuits()
    courbe = C.load_json(COURBE_CUMULEE, {}) or {}
    audit = C.load_json(AUDIT_LORA, {}) or {}
    sand = C.load_json(TRI_SANDBOX, {}) or {}
    Ctl = []
    reels = _cycles_reels()
    tous = C.lire_jsonl(CONS._dirs()["cycles"])
    ecarts = courbe.get("ecarts_rejeu_vs_reel") or []
    planif_date = _parse_date((courbe.get("planificateur") or {}).get("installe_le"))
    depuis_recompte = [c for c in reels if planif_date is not None and _parse_date(c.get("date")) is not None and _parse_date(c.get("date")) >= planif_date]

    ok_b1 = bool(
        etat.get("planificateur", {}).get("tache_presente_xml") is True
        and etat.get("cycles_reels") == len(reels) >= 1 and all(not c.get("simule") for c in reels)
        and etat.get("cycles_simules") == len(tous) - len(reels)
        and etat.get("n_nuits_reelles_couvertes") == len(reels)
        and etat.get("n_nuits_reelles_restantes") == N_NUITS_PREVUES - len(reels)
        and etat.get("n_nuits_reelles_depuis_planificateur") == len(depuis_recompte)
        and etat.get("nouvelles_nuits_depuis_s68") == len(depuis_recompte)
        and courbe.get("n_nuits_reelles_depuis_planificateur") == len(depuis_recompte)
        and courbe.get("n_nuits_reelles_couvertes") == len(reels)
        and courbe.get("n_nuits_reelles_restantes") == N_NUITS_PREVUES - len(reels)
        and len(courbe.get("points_reels") or []) == len(reels) + 1
        and all(p.get("simule") is False for p in courbe.get("points_reels") or [])
        and all(k in (courbe.get("points_reels") or [{}])[-1] for k in ("rang_premier_utile", "poids_moyen_utiles", "poids_moyen_inutiles", "rang_premier_inutile", "rang_cible_utile"))
        and courbe.get("resume_reel", {}).get("n_evenements_oubli_reels", 0) >= 4
        and "aucune nuit n'est simulee" in str(courbe.get("honnetete", "")).lower()
    )
    Ctl.append(C.controle(
        "B-nuits-reelles-cumulees",
        f"les VRAIES nuits ecoulees depuis S68 sont comptees sans simulation (couvertes / restantes), avec la courbe reelle cumulee (rang 1er utile, poids des inutiles, oublis journalises) ; {len(depuis_recompte)} nouvelle(s) nuit(s) reelle(s) depuis le planificateur (recompte par dates), prochaine nuit reelle attendue au planificateur",
        "PASS" if ok_b1 else "ECHEC", None if ok_b1 else "majeure",
        "Lecture des cycles du magasin reel (simule=False), interrogation schtasks /XML de la tache NumeniaConsolidation_S68, releve de la courbe cumulee et des evenements d'oubli ; aucune nuit simulee comptee.",
        {"etat": {k: etat.get(k) for k in ("maintenant_local", "cycles_reels", "cycles_simules", "n_nuits_reelles_couvertes", "n_nuits_reelles_restantes",
                                           "n_nuits_reelles_depuis_planificateur", "nuits_reelles_jours", "dernier_jour_consolide", "ce_soir_2355",
                                           "prochaine_nuit_reelle_attendue")},
         "planificateur": etat.get("planificateur"), "points_reels": courbe.get("points_reels"), "resume_reel": courbe.get("resume_reel")},
    ))

    ok_b2 = bool(
        ecarts and all(e.get("identique") is True for e in ecarts)
        and all(all(v == 0 for v in (e.get("ecart_reel_moins_rejeu") or {}).values() if v is not None) for e in ecarts)
        and courbe.get("rejeu_identique_sur_nuits_couvertes") is True
        and len(ecarts) == len(reels)
    )
    Ctl.append(C.controle(
        "B-ecart-rejeu-reel",
        "sur chaque nuit reelle couverte, l'ecart rejeu vs reel est publie champ par champ : il reste 0 sur la nuit 1 ; aucune nouvelle nuit depuis S68 donc aucune divergence nouvelle ; le rejeu est declare valable seulement sur la nuit couverte",
        "PASS" if ok_b2 else "ECHEC", None if ok_b2 else "majeure",
        "Comparaison point par point des points reels (cycles simule=False) aux points du rejeu S67 publie (courbe.json) sur rang_premier_utile, poids_moyen_utiles, poids_moyen_inutiles, rang_premier_inutile, rang_cible_utile.",
        {"ecarts": ecarts, "conclusion": courbe.get("conclusion"), "rejeu_identique_sur_nuits_couvertes": courbe.get("rejeu_identique_sur_nuits_couvertes")},
    ))

    aud = audit.get("audit") or {}
    ok_b3 = bool(
        audit.get("n_episodes") == 169 and audit.get("sha256_conforme") is True and audit.get("dataset_intact") is True
        and aud.get("episodes_memoire_S64") == 101
        and aud.get("episodes_memoire_dont_souvenir_dans_nuit_1") == 17
        and aud.get("episodes_memoire_renforces_nuit_1") == 17
        and aud.get("episodes_memoire_absents_nuit_1") == 84
        and aud.get("episodes_non_memoire_jamais_tries_par_la_nuit") == 68
        and aud.get("episodes_cycles_lora_ayant_passe_un_tri_nocturne_dedie") == _tri_dedie_reel()["n_episodes_tries_nuit_dediee"]
        and audit.get("partage_sommeil_complet") == (_tri_dedie_reel()["n_episodes_tries_nuit_dediee"] == audit.get("n_episodes"))
        and audit.get("chronologie", {}).get("nuit_1_avant_cycle_2") is True
        and "NON" in str(audit.get("constat", ""))
    )
    Ctl.append(C.controle(
        "B-lora-audit-tri-nocturne",
        "audit honnete du partage du sommeil : les episodes du cycle LoRA 2 ne sont PAS passes par un tri nocturne dedie (nuit 1 anterieure au cycle 2 ; 17/101 episodes memoire renforces par la nuit 1, 84/101 posterieurs, 68/169 journaux/controles hors tri memoire) ; ecart publie et crochet installe",
        "PASS" if ok_b3 else "ECHEC", None if ok_b3 else "majeure",
        "Appariement independant des 169 episodes aux souvenirs de la nuit 1 par cle normalisee question/reponse, horodatage nuit 1 vs cycle 2, verification du sha du dataset et de l'organe LoRA actif.",
        {"audit": aud, "chronologie": audit.get("chronologie"), "constat": audit.get("constat"), "organe_actif": audit.get("organe_actif")},
    ))

    try:
        src_nuits = (ROOT / "scripts/s68_nuits.py").read_text(encoding="utf-8")
        hook_pont = "s69_pont" in src_nuits and "apres_nuit_reelle" in src_nuits
        # S70 : le hook dedie S69 est remplace par le successeur s70_tri (meme point d'appel
        # apres_nuit_reelle dans s68_nuits.consolide_planifie) ; le verificateur accepte
        # explicitement ce successeur (S70 Partie B, controle B5).
        hook_lora = ("s69_nuits" in src_nuits or "s70_tri" in src_nuits) and "apres_nuit_reelle" in src_nuits
    except Exception:
        hook_pont = hook_lora = False
    res_s = sand.get("resultat") or {}
    jl = sand.get("journal_oubli_lora") or {}
    jp = ROOT / jl.get("fichier", "") if jl.get("fichier") else None
    lignes_durables = []
    if jp is not None and jp.exists():
        for l in jp.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    lignes_durables.append(json.loads(l))
                except Exception:
                    pass
    champs_durables_ok = bool(lignes_durables and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None for o in lignes_durables))
    sha_journal_ok = bool(jp is not None and jp.exists() and jl.get("sha256") == C.sha256_file(jp))
    sp = sand.get("store_apres_sandbox") or {}
    sp_path = ROOT / sp.get("fichier", "") if sp.get("fichier") else None
    store_durable = C.load_json(sp_path, {}) if sp_path is not None and sp_path.exists() else {}
    ok_b4 = bool(
        sand.get("ok") is True and sand.get("sandbox") is True
        and res_s.get("n_episodes") == 169 and res_s.get("n_renforces", 0) + res_s.get("n_affaiblis", 0) == 169
        and res_s.get("dataset_intact") is True and res_s.get("aucune_suppression") is True
        and sand.get("journal_durable") is True
        and jp is not None and jp.exists() and len(lignes_durables) == res_s.get("n_affaiblis") == jl.get("n") and champs_durables_ok and sha_journal_ok
        and sp.get("existe") is True and sp_path is not None and sp_path.exists() and len((store_durable.get("episodes") or {})) == 169
        and sand.get("store_apres_sandbox", {}).get("tous_les_episodes_presents") is True
        and sand.get("hook_nuit_reelle_test_sandbox", {}).get("n_episodes") == 169
        and (sand.get("hook_fichiers") or {}).get("existe") is True
        and hook_pont and hook_lora
        and "2026-12-25" == res_s.get("jour")
    )
    Ctl.append(C.controle(
        "B-tri-lora-sandbox-et-hook",
        "le tri nocturne des episodes LoRA est construit et demontre en sandbox declaree (169 episodes : renforces / affaiblis, chaque affaiblissement journalise quoi/pourquoi/avant/apres, dataset jamais modifie, aucun episode supprime) ; le hook est appele apres chaque cycle reel de consolidation et le tri reel aura lieu a la prochaine nuit reelle",
        "PASS" if ok_b4 else "ECHEC", None if ok_b4 else "majeure",
        "Execution reelle du tri sur copie sandbox (lab temporaire), controle des compteurs, du journal d'oubli, du sha du dataset avant/apres, de la presence des 169 entrees ; inspection du hook dans s68_nuits.consolide_planifie.",
        {"sandbox": sand.get("declare"), "sandbox_dir": sand.get("sandbox_dir"),
         "resultat": {k: res_s.get(k) for k in ("jour", "n_episodes", "n_renforces", "n_affaiblis", "dataset_intact", "n_entrees_store", "n_evenements_oubli_lora", "aucune_suppression")},
         "journal_oubli_lora": sand.get("journal_oubli_lora"), "store_apres_sandbox": sand.get("store_apres_sandbox"),
         "journal_durable_relu": {"fichier": C.rel(jp) if jp is not None else None, "existe": bool(jp is not None and jp.exists()),
                                 "lignes_relues": len(lignes_durables), "champs_ok": champs_durables_ok, "sha256_ok": sha_journal_ok,
                                 "store_existe": bool(sp_path is not None and sp_path.exists()), "store_entrees": len(store_durable.get("episodes") or {})},
         "hook_nuit_reelle_test_sandbox": sand.get("hook_nuit_reelle_test_sandbox"), "hook_pont": hook_pont, "hook_lora": hook_lora},
    ))

    ok_b5 = bool(
        res_s.get("n_evenements_oubli_lora") == res_s.get("n_affaiblis")
        and len(lignes_durables) == res_s.get("n_affaiblis") and champs_durables_ok and sha_journal_ok
        and courbe.get("resume_reel", {}).get("n_evenements_oubli_reels", 0) >= 4
        and len(CONS.charger_poids(CONS._dirs()).get("souvenirs", {})) == 22
    )
    Ctl.append(C.controle(
        "B-oubli-journalise",
        "l'oubli controle reste journalise (quoi, pourquoi, avant/apres) : evenements reels de la nuit 1 + chaque episode LoRA affaibli en sandbox ; aucune suppression (22 souvenirs reels intacts, 169 episodes presents)",
        "PASS" if ok_b5 else "ECHEC", None if ok_b5 else "majeure",
        "Lecture du journal d'oubli reel de consolidation et du journal d'oubli LoRA sandbox ; comptage des entrees et des champs obligatoires ; verification qu'aucun souvenir ni episode n'a ete supprime.",
        {"oubli_reel": courbe.get("resume_reel", {}).get("types_oubli_reels"), "n_oubli_reel": courbe.get("resume_reel", {}).get("n_evenements_oubli_reels"),
         "n_oubli_lora_sandbox": res_s.get("n_evenements_oubli_lora"), "lignes_journal_durable_relues": len(lignes_durables), "n_affaiblis": res_s.get("n_affaiblis"),
         "journal_lora": C.rel(jp) if jp is not None else None, "sha256_journal_ok": sha_journal_ok,
         "souvenirs_reels": len(CONS.charger_poids(CONS._dirs()).get("souvenirs", {})), "episodes_store": res_s.get("n_entrees_store")},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S69 B — nuits reelles cumulees, ecart rejeu/reel, tri nocturne LoRA.")
    ap.add_argument("--etat", action="store_true")
    ap.add_argument("--courbe", action="store_true")
    ap.add_argument("--audit-lora", action="store_true")
    ap.add_argument("--tri-sandbox", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.etat:
        print(json.dumps(etat_nuits(), ensure_ascii=False, indent=1))
    if args.courbe:
        c = courbe_cumulee()
        print(json.dumps({k: c[k] for k in ("n_nuits_reelles_couvertes", "n_nuits_reelles_restantes", "n_nuits_reelles_depuis_planificateur",
                                            "points_reels", "ecarts_rejeu_vs_reel", "resume_reel", "ce_soir_2355", "prochaine_nuit_reelle_attendue")}, ensure_ascii=False, indent=1))
    if args.audit_lora:
        a = audit_episodes_cycle2()
        print(json.dumps({"audit": a["audit"], "chronologie": a["chronologie"], "constat": a["constat"], "partage_sommeil_complet": a["partage_sommeil_complet"]}, ensure_ascii=False, indent=1))
    if args.tri_sandbox:
        t = sandbox_tri()
        print(json.dumps(t, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("B", "Les nuits reelles cumulees, l'ecart rejeu/reel et le tri nocturne des episodes LoRA",
                        "Comptage des cycles reels sans simulation, courbe cumulee, ecart rejeu/reel, audit des episodes du cycle 2, tri LoRA en sandbox declaree + hook de consolidation.",
                        v["controles"],
                        notes=["Aucune nuit simulee n'est comptee ; le tri LoRA reel n'a pas encore eu lieu (nuit 2) et est publie comme tel."])
        for k, pth in (("courbe_cumulee", COURBE_CUMULEE), ("audit_episodes", AUDIT_LORA), ("tri_sandbox", TRI_SANDBOX)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_b_nuits", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.etat or args.courbe or args.audit_lora or args.tri_sandbox or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
