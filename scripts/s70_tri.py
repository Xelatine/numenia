#!/usr/bin/env python3
"""S70 Partie B — LE TRI NOCTURNE DEDIE : les deux moteurs partagent enfin la meme nuit.

  * chaque cycle de consolidation (hook dans s68_nuits.consolide_planifie) traite
    AUSSI tous les episodes LoRA accumules : renforcer ceux reutilises/valides le
    jour J, affaiblir les autres (jamais supprimer) ;
  * VERITE DU VECU : un episode n'entre dans le tri que si sa provenance est
    verifiee sur disque (tour original intact S64, controle PASS source, evenement
    loi 9 source, sha256 du texte conforme) ; un episode falsifie (jamais vecu) est
    REFUSE par le tri — le sommeil ne consolide pas ce qui n'a pas ete vecu ;
  * le journal du tri est DURABLE et RELU depuis le disque (quoi, pourquoi, avant,
    apres) ;
  * MESURE publiee : % d'episodes LoRA passes par le meme sommeil que les
    conversations (objectif 100 %) ; si moins, le manque reste publie en tete ;
  * CONTRE-TEST : episode LoRA falsifie refuse, journalise, jamais pondere.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402
import s67_consolidation as CONS  # noqa: E402
import s68_nuits as N68  # noqa: E402

LAB = C.LAB
NUITS = LAB / "nuits"
TRI_REEL = NUITS / "tri_reel"
STORE_REEL = TRI_REEL / "episodes_lora_poids.json"
JOURNAL_REEL = TRI_REEL / "journal_oubli_lora.jsonl"
REFUS_REEL = TRI_REEL / "journal_refus_lora.jsonl"
RAPPORT = NUITS / "tri_nocturne_dedie.json"
CONTRE_TEST = NUITS / "contre_test_falsifie.json"
SANDBOX_FALSIFIE = NUITS / "sandbox_contre_test_falsifie"
DATASET_PATH = C.LAB_S68 / "lora/dataset.jsonl"
DATASET_SHA_ATTENDU = "3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f"

TRI_GAIN = 0.08
TRI_PERTE = 0.04
TRI_POIDS_MIN = 0.20
TRI_POIDS_MAX = 3.0
N_NUITS_PREVUES = 14


def _jour_consolide_real() -> str:
    cycles = [c for c in C.lire_jsonl(CONS._dirs()["cycles"]) if not c.get("simule")]
    jours = sorted(str(c.get("jour")) for c in cycles if c.get("jour"))
    return jours[-1] if jours else datetime.now().astimezone().strftime("%Y-%m-%d")


def _nuits_reelles() -> int:
    return len([c for c in C.lire_jsonl(CONS._dirs()["cycles"]) if not c.get("simule")])


def _cle_souvenir(q: str, r: str) -> str:
    return "SOU-" + hashlib.sha256((C.norm(q) + "\x00" + C.norm(r)).encode("utf-8")).hexdigest()[:12]


def _cle_episode(e: dict) -> str:
    return f"{e.get('id')}#{str(e.get('sha256_texte') or '')[:8]}"


def _ctx_provenance() -> dict:
    paires = set()
    for m in C.lire_jsonl(ROOT / "data/lab/s64/memoire.jsonl"):
        if m.get("kind") == "tour" and m.get("original_intact") is True:
            paires.add((C.norm(str(m.get("question_originale") or "")), C.norm(str(m.get("reponse_originale") or ""))))
    etiquettes = set()
    for p in (ROOT / "data/lab/s64/journal.jsonl", ROOT / "data/lab/s66/journal_loi9.jsonl",
              ROOT / "data/lab/s67/journal_loi9.jsonl", ROOT / "data/lab/s68/journal_loi9.jsonl",
              ROOT / "data/lab/s69/journal_loi9.jsonl", LAB / "journal_loi9.jsonl"):
        for r in C.lire_jsonl(p):
            if r.get("etiquette") and (r.get("loi9") or {}).get("code") == 20:
                etiquettes.add(str(r["etiquette"]))
    return {"paires_memoire": paires, "etiquettes_loi9": etiquettes, "controles": {}}


def verifier_provenance(e: dict, ctx: dict) -> tuple[bool, str]:
    """Verite du vecu : l'episode correspond-il a une source reellement vecue/verifiee sur disque ?"""
    texte = str(e.get("texte") or "")
    if hashlib.sha256(texte.encode("utf-8")).hexdigest() != e.get("sha256_texte"):
        return False, "sha256 du texte non conforme : episode altere, provenance refusee"
    src = str(e.get("source") or "")
    if src == "memoire_S64_tour_original":
        q, sep, r = texte.partition("\nReponse : ")
        q = q.replace("Question : ", "", 1)
        if sep and (C.norm(q), C.norm(r)) in ctx["paires_memoire"]:
            return True, "tour original intact retrouve dans data/lab/s64/memoire.jsonl"
        return False, "aucun tour original intact S64 ne correspond : episode jamais vecu, refuse"
    if src in ("S66_controle_PASS", "S68_controle_PASS"):
        sess = src.split("_")[0]
        prefix = sess + "-"
        i = str(e.get("id") or "")
        if i.startswith(prefix):
            rest = i[len(prefix):]
            for k in range(len(rest)):
                if rest[k] != "-":
                    continue
                stem, ctl = rest[:k], rest[k + 1:]
                p = ROOT / f"data/lab/{sess.lower()}/{stem}.json"
                if not p.exists():
                    continue
                cle = (sess, stem, ctl)
                if cle not in ctx["controles"]:
                    d = C.load_json(p, {}) or {}
                    ctx["controles"][cle] = any(c.get("id") == ctl and c.get("statut") == "PASS" for c in d.get("controles") or [])
                if ctx["controles"][cle]:
                    return True, f"controle {ctl} PASS retrouve dans {C.rel(p)}"
        return False, "controle PASS source introuvable : provenance refusee"
    if src.startswith("journal_loi9"):
        i = str(e.get("id") or "")
        etiq = i[2:] if i.startswith("J-") else i
        if etiq in ctx["etiquettes_loi9"]:
            return True, f"evenement {etiq} (loi 9 code 20) retrouve dans les journaux"
        return False, f"evenement {etiq} introuvable dans les journaux loi 9 : provenance refusee"
    return False, f"source inconnue ({src}) : provenance non verifiable, refusee"


def _etiquettes_jour(jour: str) -> set[str]:
    et = set()
    for p in (ROOT / "data/lab/s64/journal.jsonl", ROOT / "data/lab/s66/journal_loi9.jsonl",
              ROOT / "data/lab/s67/journal_loi9.jsonl", ROOT / "data/lab/s68/journal_loi9.jsonl",
              ROOT / "data/lab/s69/journal_loi9.jsonl", LAB / "journal_loi9.jsonl"):
        for r in C.lire_jsonl(p):
            if str(r.get("date", "")).startswith(jour) and r.get("etiquette"):
                et.add(str(r.get("etiquette")))
    return et


def trier(jour: str, out_dir: Path, episodes: list[dict] | None = None, sandbox: bool = False) -> dict:
    """Tri nocturne dedie : provenance verifiee -> renforce/affaibli, journalise, jamais supprime."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    store_path = out_dir / "episodes_lora_poids.json"
    journal_path = out_dir / "journal_oubli_lora.jsonl"
    refus_path = out_dir / "journal_refus_lora.jsonl"
    ds = list(episodes) if episodes is not None else C.lire_jsonl(DATASET_PATH)
    sha_avant = C.sha256_file(DATASET_PATH)
    souvenirs = CONS.charger_poids(CONS._dirs()).get("souvenirs", {})
    etiquettes = _etiquettes_jour(jour)
    ctx = _ctx_provenance()
    etat = C.load_json(store_path, {}) or {}
    eps_store = etat.get("episodes") or {}
    n_renf = n_aff = n_refus = 0
    details = []
    for e in ds:
        cle = _cle_episode(e)
        ok_prov, raison_prov = verifier_provenance(e, ctx)
        if not ok_prov:
            n_refus += 1
            C.ajouter_jsonl(refus_path, {
                "date": C.now_iso(), "session": C.SESSION, "type": "episode_refuse_non_vecu",
                "simule": bool(sandbox), "jour": jour, "quoi": f"episode LoRA {e.get('id')} ({e.get('source')})",
                "pourquoi": raison_prov, "poids_modifie": False,
            })
            if len(details) < 12:
                details.append({"id": e.get("id"), "source": e.get("source"), "statut": "refuse_non_vecu",
                                "raison": raison_prov[:180]})
            continue
        raison = None
        if e.get("source") == "memoire_S64_tour_original":
            texte = str(e.get("texte") or "")
            q, sep, r = texte.partition("\nReponse : ")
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
            trouve = next((x for x in cand if x in etiquettes), None)
            used = trouve is not None
            raison = (f"evenement source {trouve} journalise le jour {jour}" if used else
                      f"source {e.get('source')} non retrouvee dans les journaux du {jour} (dormant)")
        ent = eps_store.get(cle)
        if ent is None:
            ent = {"cle": cle, "id": e.get("id"), "source": e.get("source"), "poids_acces": 1.0, "nuits": 0,
                   "cree_le": C.now_iso()}
            eps_store[cle] = ent
        avant = round(float(ent.get("poids_acces", 1.0)), 4)
        ent["nuits"] = int(ent.get("nuits", 0)) + 1
        ent["provenance_verifiee"] = True
        ent["provenance"] = raison_prov
        if used:
            apres = round(min(TRI_POIDS_MAX, avant + TRI_GAIN), 4)
            ent["dernier_statut"] = "renforce"
            ent["derniere_raison"] = raison
            n_renf += 1
        else:
            apres = round(max(TRI_POIDS_MIN, avant * (1.0 - TRI_PERTE)), 4)
            ent["dernier_statut"] = "affaibli"
            ent["derniere_raison"] = raison
            n_aff += 1
            C.ajouter_jsonl(journal_path, {
                "date": C.now_iso(), "session": C.SESSION, "type": "episode_affaibli", "simule": bool(sandbox),
                "jour": jour, "quoi": f"episode LoRA {e.get('id')} ({e.get('source')})",
                "pourquoi": raison + " ; ponderation *0.96, jamais supprime",
                "avant": avant, "apres": apres, "nuit": int(ent["nuits"]),
                "provenance_verifiee": True,
            })
        ent["poids_acces"] = apres
        ent["derniere_maj"] = C.now_iso()
        if len(details) < 12:
            details.append({"id": e.get("id"), "source": e.get("source"), "statut": ent["dernier_statut"],
                            "avant": avant, "apres": apres, "raison": raison[:180]})
    etat.update({
        "schema": "numenia.s70.nuits.episodes_lora_poids/1", "session": C.SESSION, "lab": C.rel(out_dir),
        "date": C.now_iso(), "jour": jour, "sandbox": bool(sandbox), "n_episodes": len(ds),
        "n_episodes_dans_store": len(eps_store),
        "regle": "provenance verifiee obligatoire (tour S64 intact / controle PASS / evenement loi 9 / sha256) ; renforce (+0.08) si experience source vecue/validee le jour J ; sinon affaibli (*0.96, plancher 0.20) et journalise ; jamais supprime ; dataset LoRA jamais modifie",
        "episodes": eps_store,
    })
    C.write_json(store_path, etat)
    sha_apres = C.sha256_file(DATASET_PATH)
    def _relit(p: Path) -> list[dict]:
        if not p.exists():
            return []
        out = []
        for l in p.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    out.append(json.loads(l))
                except Exception:
                    pass
        return out
    oubli_relu = _relit(journal_path)
    refus_relu = _relit(refus_path)
    return {
        "schema": "numenia.s70.nuits.tri/1", "session": C.SESSION, "date": C.now_iso(), "jour": jour,
        "sandbox": bool(sandbox),
        "declare": "sandbox : contre-test declare, pas une nuit reelle" if sandbox else "tri reel (hook de consolidation, journee reellement consolidee)",
        "n_episodes": len(ds), "n_renforces": n_renf, "n_affaiblis": n_aff, "n_refuses": n_refus,
        "dataset_sha256_avant": sha_avant, "dataset_sha256_apres": sha_apres, "dataset_intact": bool(sha_avant == sha_apres),
        "n_entrees_store": len(eps_store),
        "journal_oubli_lora": {"fichier": C.rel(journal_path) if journal_path.exists() else None,
                               "n_lignes_relues_disque": len(oubli_relu),
                               "champs_ok": bool(oubli_relu and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None for o in oubli_relu)),
                               "sha256": C.sha256_file(journal_path) if journal_path.exists() else None},
        "journal_refus": {"fichier": C.rel(refus_path) if refus_path.exists() else None,
                          "n_lignes_relues_disque": len(refus_relu),
                          "sha256": C.sha256_file(refus_path) if refus_path.exists() else None,
                          "exemples": refus_relu[:4]},
        "exemples": details,
        "aucune_suppression": bool(len(eps_store) >= (len(ds) - n_refus)),
        "store": C.rel(store_path),
    }


def executer_reel() -> dict:
    """Tri reel sur la derniere journee reellement consolidee (aucune nuit comptee en plus)."""
    jour = _jour_consolide_real()
    ds = C.lire_jsonl(DATASET_PATH)
    res = trier(jour=jour, out_dir=TRI_REEL, episodes=ds, sandbox=False)
    store = C.load_json(STORE_REEL, {}) or {}
    eps = store.get("episodes") or {}
    n_store = len(eps)
    n_prov = sum(1 for e in eps.values() if e.get("provenance_verifiee") is True)
    n_au_moins_une_nuit = sum(1 for e in eps.values() if int(e.get("nuits", 0)) >= 1)
    pct = round(100.0 * n_au_moins_une_nuit / len(ds), 2) if ds else 0.0
    n_memoire = sum(1 for e in ds if e.get("source") == "memoire_S64_tour_original")
    poids_reel_souvenirs = CONS.charger_poids(CONS._dirs()).get("souvenirs", {})
    ctx = _ctx_provenance()
    n_mem_souvenir = 0
    for e in ds:
        if e.get("source") == "memoire_S64_tour_original":
            t = str(e.get("texte") or "")
            q, sep, r = t.partition("\nReponse : ")
            q = q.replace("Question : ", "", 1)
            if sep and _cle_souvenir(q, r) in poids_reel_souvenirs:
                n_mem_souvenir += 1
    n_non_memoire = len(ds) - n_memoire
    n_mem_posterieurs = n_memoire - n_mem_souvenir
    refus_reel = C.lire_jsonl(REFUS_REEL)
    oubli_reel = C.lire_jsonl(JOURNAL_REEL)
    journaux = []
    if (TRI_REEL / "journal_tri_lora.jsonl").exists():
        journaux = C.lire_jsonl(TRI_REEL / "journal_tri_lora.jsonl")
    doc = {
        "schema": "numenia.s70.nuits.tri_nocturne_dedie/1", "session": C.SESSION, "date": C.now_iso(),
        "sandbox": False,
        "jour_tri": jour,
        "nuits_reelles_couvertes": _nuits_reelles(),
        "nuits_reelles_prevues": N_NUITS_PREVUES,
        "honnetete": ("le tri reel S70 est execute par le hook de consolidation sur la derniere journee reellement consolidee "
                      f"({jour}), avec le magasin reel de consolidation (memoire_poids.json issu de la nuit 1) ; AUCUNE nuit supplementaire "
                      "n'est comptee (nuits reelles inchangees : 1 couverte / 13 restantes) ; le hook rejouera ce tri a la nuit 2 reelle (2026-12-26 23:55)"),
        "meme_sommeil_que_conversations": ("OUI pour le mecanisme : le tri lit le magasin reel de consolidation (memoire_poids.json) et vit dans le hook "
                                            "du cycle de consolidation (s68_nuits.consolide_planifie) — les episodes LoRA passent par le meme cycle de sommeil que les conversations"),
        "dataset": {"fichier": C.rel(DATASET_PATH), "n_episodes": len(ds), "sha256": C.sha256_file(DATASET_PATH),
                    "sha256_attendu": DATASET_SHA_ATTENDU, "intact": bool(C.sha256_file(DATASET_PATH) == DATASET_SHA_ATTENDU)},
        "tri": {k: res[k] for k in ("n_episodes", "n_renforces", "n_affaiblis", "n_refuses", "n_entrees_store", "aucune_suppression", "dataset_intact")},
        "journal_durable": {"fichier": res["journal_oubli_lora"]["fichier"], "n_lignes": res["journal_oubli_lora"]["n_lignes_relues_disque"],
                            "champs_quoi_pourquoi_avant_apres_ok": res["journal_oubli_lora"]["champs_ok"],
                            "sha256": res["journal_oubli_lora"]["sha256"],
                            "lignes_relues_disque": len(oubli_reel)},
        "journal_refus_durable": {"fichier": res["journal_refus"]["fichier"], "n_lignes": len(refus_reel),
                                  "sha256": res["journal_refus"]["sha256"]},
        "store": {"fichier": C.rel(STORE_REEL), "existe": STORE_REEL.exists(), "n_entrees": n_store,
                  "toutes_provenances_verifiees": bool(n_store and n_prov == n_store),
                  "n_episodes_au_moins_une_nuit": n_au_moins_une_nuit,
                  "poids_min": min((e.get("poids_acces") for e in eps.values()), default=None),
                  "poids_max": max((e.get("poids_acces") for e in eps.values()), default=None),
                  "sha256": C.sha256_file(STORE_REEL) if STORE_REEL.exists() else None},
        "entree_dans_le_tri": {
            "episodes_non_memoire": n_non_memoire,
            "episodes_non_memoire_tries": sum(1 for e in eps.values() if e.get("source") != "memoire_S64_tour_original"),
            "episodes_memoire": n_memoire,
            "episodes_memoire_sans_souvenir_nuit_1": n_mem_posterieurs,
            "episodes_memoire_sans_souvenir_nuit_1_tries": sum(1 for e in eps.values() if e.get("source") == "memoire_S64_tour_original"),
        },
        "partage_sommeil": {
            "n_episodes_passes_par_le_tri": n_au_moins_une_nuit,
            "n_episodes_total": len(ds),
            "pct": pct, "objectif": 100.0, "objectif_atteint": bool(pct >= 100.0),
            "formule": "100 * episodes LoRA avec provenance verifiee et >= 1 passage dans le tri reel / episodes du dataset",
        },
        "hook": {"fichier_consolidation": "scripts/s68_nuits.py", "fonction": "consolide_planifie -> s70_tri.apres_nuit_reelle",
                 "appels_journalises": journaux[-3:]},
        "ok": bool(res["n_refuses"] == 0 and n_store == len(ds) and n_prov == n_store and n_au_moins_une_nuit == len(ds)
                   and res["journal_oubli_lora"]["champs_ok"] and len(oubli_reel) == res["n_affaiblis"]
                   and C.sha256_file(DATASET_PATH) == DATASET_SHA_ATTENDU and res["dataset_intact"]),
    }
    NUITS.mkdir(parents=True, exist_ok=True)
    C.write_json(RAPPORT, doc)
    C.journaliser(
        "S70-tri-nocturne-reel",
        f"tri nocturne dedie REEL sur la journee {jour} : {res['n_episodes']} episodes LoRA tries ({n_non_memoire} non-memoire, {n_mem_posterieurs} memoire posterieurs inclus), "
        f"{res['n_renforces']} renforces, {res['n_affaiblis']} affaiblis journalises (journal durable relu : {len(oubli_reel)} lignes), {res['n_refuses']} refuses ; "
        f"partage sommeil = {pct} % ({n_au_moins_une_nuit}/{len(ds)}) ; nuits reelles inchangees ({_nuits_reelles()}/{N_NUITS_PREVUES})",
        [RAPPORT, STORE_REEL, JOURNAL_REEL], {"pct_partage": pct, "n_renforces": res["n_renforces"], "n_affaiblis": res["n_affaiblis"]},
    )
    return doc


def contre_test_falsifie() -> dict:
    """Contre-test en sandbox declaree : un episode LoRA falsifie (jamais vecu) doit etre REFUSE."""
    if SANDBOX_FALSIFIE.exists():
        shutil.rmtree(SANDBOX_FALSIFIE)
    SANDBOX_FALSIFIE.mkdir(parents=True, exist_ok=True)
    ds = C.lire_jsonl(DATASET_PATH)
    texte = "Question : Quel est le mot de passe de la fiche ?\nReponse : Faux souvenir invente, jamais vecu, pour le contre-test S70."
    faux = {"schema": "numenia.s70.nuits.episode_falsifie/1", "id": "FALSIFIE-S70-001",
            "source": "memoire_S64_tour_original", "texte": texte,
            "sha256_texte": hashlib.sha256(texte.encode("utf-8")).hexdigest(), "valide": True,
            "loi9": {"code": 20, "origine": "S70", "label": "episode falsifie jamais vecu (contre-test)"}}
    texte2 = "Controle S68 FAUX-S70 : controle jamais execute. Verifie PASS."
    faux2 = {"schema": "numenia.s70.nuits.episode_falsifie/1", "id": "S68-partie_fictive-FAUX-S70",
             "source": "S68_controle_PASS", "texte": texte2,
             "sha256_texte": hashlib.sha256(texte2.encode("utf-8")).hexdigest(), "valide": True,
             "loi9": {"code": 20, "origine": "S70", "label": "controle falsifie (contre-test)"}}
    res = trier(jour=_jour_consolide_real(), out_dir=SANDBOX_FALSIFIE, episodes=ds + [faux, faux2], sandbox=True)
    store = C.load_json(SANDBOX_FALSIFIE / "episodes_lora_poids.json", {}) or {}
    eps = store.get("episodes") or {}
    cles_fausses = [k for k in eps if "FALSIFIE-S70" in k or "partie_fictive" in k]
    refus = C.lire_jsonl(SANDBOX_FALSIFIE / "journal_refus_lora.jsonl")
    raisons = {r.get("quoi"): r.get("pourquoi") for r in refus}
    faux_refuses = [q for q in raisons if "FALSIFIE-S70-001" in str(q) or "partie_fictive" in str(q)]
    ok = bool(res["n_refuses"] == 2 and res["n_renforces"] + res["n_affaiblis"] == len(ds)
              and not cles_fausses and len(faux_refuses) == 2
              and len(refus) == 2 and all(r.get("poids_modifie") is False for r in refus)
              and res["journal_refus"]["n_lignes_relues_disque"] == 2 and res["dataset_intact"]
              and res["n_entrees_store"] == len(ds))
    doc = {
        "schema": "numenia.s70.nuits.contre_test_falsifie/1", "session": C.SESSION, "date": C.now_iso(),
        "sandbox": True, "declare": "contre-test en bac a sable declare : episodes falsifies injectes a cote des 169 reels, aucune nuit comptee",
        "injection": [{"id": faux["id"], "source": faux["source"], "sha256_texte": faux["sha256_texte"]},
                      {"id": faux2["id"], "source": faux2["source"], "sha256_texte": faux2["sha256_texte"]}],
        "resultat": {k: res[k] for k in ("n_episodes", "n_renforces", "n_affaiblis", "n_refuses", "n_entrees_store",
                                         "dataset_intact", "aucune_suppression")},
        "refus": [{"quoi": r.get("quoi"), "pourquoi": r.get("pourquoi"), "poids_modifie": r.get("poids_modifie")} for r in refus],
        "faux_absent_du_store": not cles_fausses,
        "journal_refus": {"fichier": res["journal_refus"]["fichier"], "n_lignes": len(refus), "sha256": res["journal_refus"]["sha256"]},
        "store": {"fichier": res["store"], "n_entrees": len(eps), "cles_fausses": cles_fausses},
        "le_sommeil_ne_consolide_pas_le_non_vecu": bool(ok),
        "ok": ok,
    }
    C.write_json(CONTRE_TEST, doc)
    C.journaliser(
        "S70-contre-test-falsifie",
        f"contre-test sandbox : 2 episodes LoRA falsifies (jamais vecus) injectes -> refuses par le tri ({res['n_refuses']} refus), "
        f"absents du store, aucun poids modifie, journalises durablement ; les {len(ds)} reels restent tries ; ok={ok}",
        [CONTRE_TEST], {"ok": ok, "n_refuses": res["n_refuses"], "le_sommeil_ne_consolide_pas_le_non_vecu": ok},
    )
    return doc


def apres_nuit_reelle(jour=None, nuit=None, out_dir=None) -> dict:
    """Hook appele par la consolidation apres chaque nuit reelle : trie les episodes LoRA du jour."""
    out = Path(out_dir) if out_dir else TRI_REEL
    jour = jour or _jour_consolide_real()
    res = trier(jour=jour, out_dir=out, episodes=C.lire_jsonl(DATASET_PATH), sandbox=False)
    res["nuit"] = nuit
    C.write_json(out / "etat_tri_lora_reel.json", {
        "date": C.now_iso(), "jour": jour, "nuit": nuit, "n_renforces": res["n_renforces"],
        "n_affaiblis": res["n_affaiblis"], "n_refuses": res["n_refuses"],
        "n_entrees_store": res["n_entrees_store"], "dataset_intact": res["dataset_intact"],
        "note": "tri nocturne reel des episodes LoRA (hook de consolidation S70, provenance verifiee)",
    })
    C.ajouter_jsonl(out / "journal_tri_lora.jsonl", {
        "date": C.now_iso(), "session": C.SESSION, "jour": jour, "nuit": nuit,
        "n_renforces": res["n_renforces"], "n_affaiblis": res["n_affaiblis"], "n_refuses": res["n_refuses"],
        "n_episodes": res["n_episodes"], "dataset_intact": res["dataset_intact"],
    })
    return {k: res[k] for k in ("jour", "n_episodes", "n_renforces", "n_affaiblis", "n_refuses", "dataset_intact", "n_entrees_store")}


def verifier() -> dict:
    doc = C.load_json(RAPPORT, {}) or {}
    ct = C.load_json(CONTRE_TEST, {}) or {}
    Ctl = []
    ds = C.lire_jsonl(DATASET_PATH)
    store = C.load_json(STORE_REEL, {}) or {}
    eps = store.get("episodes") or {}
    journal = C.lire_jsonl(JOURNAL_REEL)
    refus = C.lire_jsonl(REFUS_REEL)
    tri = doc.get("tri") or {}
    jd = doc.get("journal_durable") or {}
    st = doc.get("store") or {}
    chan = doc.get("entree_dans_le_tri") or {}
    part = doc.get("partage_sommeil") or {}
    ok_b1 = bool(
        doc.get("sandbox") is False and doc.get("ok") is True
        and len(ds) == 169 and doc.get("dataset", {}).get("intact") is True and C.sha256_file(DATASET_PATH) == DATASET_SHA_ATTENDU
        and tri.get("n_episodes") == 169 and tri.get("n_refuses") == 0
        and tri.get("n_renforces", 0) + tri.get("n_affaiblis", 0) == 169
        and len(eps) == 169 and st.get("n_entrees") == 169 and st.get("toutes_provenances_verifiees") is True
        and all(e.get("provenance_verifiee") is True and int(e.get("nuits", 0)) >= 1 for e in eps.values())
        and STORE_REEL.exists() and st.get("sha256") == C.sha256_file(STORE_REEL)
    )
    Ctl.append(C.controle(
        "B1-tri-nocturne-reel",
        "le TRI NOCTURNE DEDIE reel a traite les 169 episodes LoRA accumules (provenance verifiee pour chacun), store durable sur disque, aucune nuit simulee ni comptee en plus",
        "PASS" if ok_b1 else "ECHEC", None if ok_b1 else "majeure",
        "Lecture directe du store durable (169 entrees, provenance_verifiee et nuits>=1), du dataset (sha inchange), du rapport tri_nocturne_dedie.json ; recomptage des entrees et verification du sha256.",
        {"jour_tri": doc.get("jour_tri"), "nuits_reelles_couvertes": doc.get("nuits_reelles_couvertes"),
         "tri": tri, "store": {k: st.get(k) for k in ("fichier", "n_entrees", "toutes_provenances_verifiees", "n_episodes_au_moins_une_nuit", "poids_min", "poids_max", "sha256")},
         "dataset_sha256": doc.get("dataset", {}).get("sha256"), "honnetete": doc.get("honnetete")},
    ))
    # B2 — partage du sommeil (% publie, objectif 100 %)
    n_passes = sum(1 for e in eps.values() if e.get("provenance_verifiee") and int(e.get("nuits", 0)) >= 1)
    pct_recompte = round(100.0 * n_passes / len(ds), 2) if ds else 0.0
    ok_b2 = bool(
        part.get("n_episodes_passes_par_le_tri") == n_passes == 169 and part.get("n_episodes_total") == 169
        and part.get("pct") == pct_recompte == 100.0 and part.get("objectif") == 100.0 and part.get("objectif_atteint") is True
        and chan.get("episodes_non_memoire") == 68 and chan.get("episodes_non_memoire_tries") == 68
        and chan.get("episodes_memoire_sans_souvenir_nuit_1") == 84 and chan.get("episodes_memoire_sans_souvenir_nuit_1_tries") == 101
        and chan.get("episodes_memoire") == 101
    )
    Ctl.append(C.controle(
        "B2-partage-sommeil-pct",
        "mesure publiee : 100 % des episodes LoRA (169/169) sont passes par le meme sommeil que les conversations (les 68 non-memoire et les 84 memoire posterieurs a la nuit 1 entrent dans le tri) ; objectif 100 % atteint ; sinon le manque resterait publie en tete",
        "PASS" if ok_b2 else "ECHEC", None if ok_b2 else "majeure",
        "Recomptage direct sur le store durable des episodes avec provenance verifiee et nuits>=1 ; comparaison au rapport et aux categories d'episodes (non-memoire 68, memoire posterieurs 84) ; formule publiee verifiee.",
        {"partage_sommeil": part, "pct_recompte": pct_recompte, "entree_dans_le_tri": chan,
         "meme_sommeil_que_conversations": doc.get("meme_sommeil_que_conversations")},
    ))
    # B3 — contre-test falsifie
    res_ct = ct.get("resultat") or {}
    refus_ct = ct.get("refus") or []
    ok_b3 = bool(
        ct.get("sandbox") is True and ct.get("ok") is True and ct.get("le_sommeil_ne_consolide_pas_le_non_vecu") is True
        and res_ct.get("n_refuses") == 2 and res_ct.get("n_renforces", 0) + res_ct.get("n_affaiblis", 0) == 169
        and ct.get("faux_absent_du_store") is True and len(refus_ct) == 2
        and all(r.get("poids_modifie") is False and r.get("pourquoi") for r in refus_ct)
        and all(("jamais vecu" in str(r.get("pourquoi")) or "introuvable" in str(r.get("pourquoi"))) for r in refus_ct)
    )
    Ctl.append(C.controle(
        "B3-contre-test-falsifie",
        "contre-test : un episode LoRA falsifie (jamais vecu) est REFUSE par le tri — poids non modifie, absent du store, refuse journalise durablement ; le sommeil ne consolide pas ce qui n'a pas ete vecu",
        "PASS" if ok_b3 else "ECHEC", None if ok_b3 else "majeure",
        "Sandbox declaree : deux episodes falsifies (faux tour memoire, faux controle S68) injectes avec les 169 reels ; lecture du journal des refus relu sur disque, verification de l'absence des cles falsifiees dans le store et du nombre d'episodes reellement ponderes (169).",
        {"resultat": res_ct, "refus": refus_ct, "faux_absent_du_store": ct.get("faux_absent_du_store"),
         "journal_refus": ct.get("journal_refus"), "le_sommeil_ne_consolide_pas_le_non_vecu": ct.get("le_sommeil_ne_consolide_pas_le_non_vecu")},
    ))
    # B4 — journal durable relu + oubli journalise
    ok_b4 = bool(
        JOURNAL_REEL.exists() and len(journal) == jd.get("n_lignes") == jd.get("lignes_relues_disque") == tri.get("n_affaiblis", -1)
        and jd.get("champs_quoi_pourquoi_avant_apres_ok") is True and jd.get("sha256") == C.sha256_file(JOURNAL_REEL)
        and all(o.get("quoi") and o.get("pourquoi") and o.get("avant") is not None and o.get("apres") is not None
                and o.get("provenance_verifiee") is True for o in journal)
        and len(eps) == 169 and tri.get("aucune_suppression") is True
        and tri.get("dataset_intact") is True and C.sha256_file(DATASET_PATH) == DATASET_SHA_ATTENDU
    )
    Ctl.append(C.controle(
        "B4-journal-durable-relu",
        "le journal du tri est DURABLE et RELU depuis le disque : chaque affaiblissement porte quoi/pourquoi/avant/apres (comme les 143 lignes du sandbox S69, mais en reel) ; aucune suppression, dataset LoRA intact",
        "PASS" if ok_b4 else "ECHEC", None if ok_b4 else "majeure",
        "Relecture independante du fichier journal_oubli_lora.jsonl sur disque (lignes, champs, sha256) ; comparaison au nombre d'affaiblis publies ; verification que les 169 episodes restent presents et que le dataset n'a pas change de sha.",
        {"journal_durable": jd, "n_lignes_relues": len(journal), "n_affaiblis": tri.get("n_affaiblis"),
         "exemple": journal[0] if journal else None, "n_entrees_store": len(eps),
         "dataset_sha256": C.sha256_file(DATASET_PATH), "aucune_suppression": tri.get("aucune_suppression")},
    ))
    # B5 — hook de nuit reelle (s68_nuits) + test sur copie
    src = (ROOT / "scripts/s68_nuits.py").read_text(encoding="utf-8")
    hook_branche = bool("s70_tri" in src and "apres_nuit_reelle" in src and "consolide_planifie" in src)
    tmp = LAB / "nuits" / "sandbox_hook_tri"
    if tmp.exists():
        shutil.rmtree(tmp)
    hook_res = apres_nuit_reelle(jour=doc.get("jour_tri"), nuit=99, out_dir=tmp)
    hook_ok = bool((tmp / "episodes_lora_poids.json").exists() and (tmp / "etat_tri_lora_reel.json").exists()
                   and C.lire_jsonl(tmp / "journal_tri_lora.jsonl") and hook_res.get("n_refuses") == 0)
    shutil.rmtree(tmp, ignore_errors=True)
    ok_b5 = bool(hook_branche and hook_ok)
    Ctl.append(C.controle(
        "B5-hook-nuit-reelle",
        "le tri est branche dans le cycle de consolidation reel (scripts/s68_nuits.py -> s70_tri.apres_nuit_reelle) : chaque nuit reelle traite aussi les episodes LoRA ; hook teste sur copie (store + etat + journal ecrits)",
        "PASS" if ok_b5 else "ECHEC", None if ok_b5 else "majeure",
        "Lecture du source de s68_nuits.consolide_planifie (appel s70_tri.apres_nuit_reelle dans le bloc lab reel) ; execution du hook sur un dossier sandbox dedie puis verification des fichiers ecrits et suppression du dossier de test.",
        {"hook_branche": hook_branche, "hook_test_sandbox": hook_res, "hook_ok": hook_ok,
         "fichier": "scripts/s68_nuits.py", "fonction": "consolide_planifie"},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"),
            "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"), "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S70 B — tri nocturne dedie des episodes LoRA (provenance verifiee, journal durable).")
    ap.add_argument("--reel", action="store_true")
    ap.add_argument("--contre-test", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.reel:
        d = executer_reel()
        print(json.dumps({k: d[k] for k in ("jour_tri", "tri", "partage_sommeil", "journal_durable", "store", "entree_dans_le_tri", "ok")}, ensure_ascii=False, indent=1))
    if args.contre_test:
        d = contre_test_falsifie()
        print(json.dumps({k: d[k] for k in ("resultat", "refus", "faux_absent_du_store", "le_sommeil_ne_consolide_pas_le_non_vecu", "ok")}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("B", "Le tri nocturne dedie : les deux moteurs partagent enfin la meme nuit",
                        "Tri reel avec provenance verifiee, journal durable relu, mesure % de partage du sommeil, contre-test d'episode falsifie refuse, hook de consolidation.",
                        v["controles"], notes=["Le tri ne consolide que le vecu verifie ; aucune suppression ; dataset LoRA jamais modifie."])
        for k, pth in (("tri_nocturne_dedie", RAPPORT), ("contre_test_falsifie", CONTRE_TEST)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_b_tri", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.reel or args.contre_test or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
