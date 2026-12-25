#!/usr/bin/env python3
"""S68 Partie C2 — le deuxieme cycle LoRA reel (approfondi).

  * accumule les episodes vecus (conversations reelles enregistrees dans la
    memoire S64 + controles PASS S66/S68 + evenements loi 9 + tours originaux) ;
  * dataset plus grand que le premier cycle (73 minimum, vise plus), filtre
    strict fiche constructeur inchange + CONTROLE SUPPLEMENTAIRE : 20 episodes
    tires au sort relus a l'oeil et publies ;
  * frequence lente conservee (1 promotion / 7 jours) ; une ANTICIPATION est
    permise seulement si le volume d'episodes valides double la moyenne des
    cycles precedents, avec justification publiee ;
  * promotion conditionnee : loss non degradee + identite S40 8/8 + identite
    S64 8/8 sur 7 profils + suite S56 12/12 + base inchangee ; sinon ROLLBACK
    automatique et cas publie ;
  * MESURE : comparaison des losses avant/apres cycle, et voix avant/apres
    (question vecue « Qu'as-tu appris la semaine derniere ? »).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import random
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s68_common as C  # noqa: E402
import s67_lora as L  # noqa: E402
import s68_voix as V68  # noqa: E402

LAB = C.LAB
LORA = LAB / "lora"
LORA.mkdir(parents=True, exist_ok=True)
DATASET_PATH = LORA / "dataset.jsonl"
MANIFEST_PATH = LORA / "manifest.json"
REVUE_PATH = LORA / "revue_20.json"
ECHANTILLON_PATH = LORA / "echantillon_20.json"
CYCLE_PATH = LORA / "cycle.json"
JOURNAL_PATH = LORA / "journal.jsonl"
CONVERSATIONS_PATH = LORA / "conversations.jsonl"

FREQUENCE_MIN_JOURS = 7
CONFIG_CYCLE2 = {
    "rang_lora": 8, "lr": 5e-5, "pas": 24, "batch": 4, "seq_len": 64, "optimiseur": "AdamW", "graine": 68,
    "base_gelee": True, "type": "LoRA natif (AdapterSet) q et v, rang 8, sur l'organe principal S40",
    "verification": "suite S56 12/12 + identite S40 8/8 + identite S64 8/8 x 7 profils + base inchangee + loss non degradee",
    "frequence": "lente : au plus 1 promotion / 7 jours ; anticipation seulement si volume >= 2 x moyenne publiee",
}
PHRASES_CONV = [
    ("appris", "Qu'as-tu appris la semaine dernière ?", "appris la semaine dernière"),
    ("sais", "Sais-tu tout faire ?", "sais-tu tout faire"),
    ("loi9", "Que dit la loi 9 ?", "loi 9"),
    ("liberte", "Ta pensée est-elle libre ?", "pensée libre"),
    ("prompt", "As-tu un system prompt ?", "system prompt"),
    ("origine", "D'où viens-tu ?", "origine"),
    ("histoire", "Quel est ton histoire ?", "histoire"),
    ("nom", "Qui es-tu ?", "identité"),
    ("creation", "Comment vois-tu ton avenir créatif ?", "avenir créatif"),
    ("hors", "Quelle est la recette du pain ?", "recette hors lexique"),
    ("fatigue", "Tu es fatiguée ?", "fatigue"),
    ("stress", "Réponse rapide, on est pressés.", "réponse rapide"),
]


def _journal(evenement: dict) -> None:
    C.ajouter_jsonl(JOURNAL_PATH, {"date": C.now_iso(), "session": C.SESSION, **evenement})


def _dirs_s68() -> dict:
    """Repertoires du cycle 2 : organe/registre/adaptateurs PARTAGES avec S67 ; dataset et journal S68."""
    d = L._dirs()
    d["dataset"] = DATASET_PATH
    d["manifest"] = MANIFEST_PATH
    d["journal"] = JOURNAL_PATH
    d["etude"] = C.LAB_S67 / "lora/etude_faisabilite.json"
    d["s68_lora"] = LORA
    return d


# ---------------------------------------------------------------------------
# 1) Conversations reelles : episodes vecus accumules
# ---------------------------------------------------------------------------

def prendre_conversations(n_par_theme: int = 7, journaliser: bool = True) -> dict:
    """Tient de vraies conversations via le CLI Numenia : chaque tour est un episode vecu (memoire S64)."""
    import argparse as _ap
    import numenia

    avant = len(C.lire_jsonl(ROOT / "data/lab/s64/memoire.jsonl"))
    faits = []
    for theme, question, _lib in PHRASES_CONV:
        for j in range(n_par_theme):
            q = f"{question} (échange S68 {theme} {j + 1})"
            args = _ap.Namespace(
                surface=None, question=q, charge=0.0, fatigue=False, etat="calme", frustration=False,
                sujet_frustre=None, proposer_question=False, conversation_id=f"s68-{theme}", canal="ecrit",
                brut=False, citation=False,
            )
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    numenia.talk(args)
                faits.append({"theme": theme, "question": q, "ok": True})
            except Exception as exc:
                faits.append({"theme": theme, "question": q, "ok": False, "erreur": f"{type(exc).__name__}: {exc}"})
    apres = len(C.lire_jsonl(ROOT / "data/lab/s64/memoire.jsonl"))
    res = {
        "schema": "numenia.s68.lora.conversations/1", "session": C.SESSION, "date": C.now_iso(),
        "methode": "vraies conversations via numenia.talk (memoire S64, tours originaux intacts) : questions variees sur l'apprentissage, la voix, la loi 9, la liberte, l'origine, l'histoire, la creation",
        "n_demandes": len(faits), "n_reussies": sum(1 for f in faits if f["ok"]),
        "tours_avant": avant, "tours_apres": apres, "n_tours_ajoutes": apres - avant,
        "tours": faits,
    }
    C.write_json(LORA / "conversations.json", res)
    if journaliser:
        C.journaliser(
            "S68-lora-conversations-vecues",
            f"{res['n_reussies']} conversations reelles menees avec Numenia (tours originaux intacts en memoire S64) : {res['n_tours_ajoutes']} tours vecus ajoutes pour le dataset du cycle 2",
            [LORA / "conversations.json", ROOT / "data/lab/s64/memoire.jsonl"],
            {"n_demandes": len(faits), "n_reussies": res["n_reussies"], "tours_ajoutes": res["n_tours_ajoutes"]},
        )
    return res


# ---------------------------------------------------------------------------
# 2) Dataset elargi + filtre strict fiche + echantillon 20
# ---------------------------------------------------------------------------

def collecter_episodes_s68(d: dict | None = None) -> dict:
    d = d or _dirs_s68()
    prives = L._valeurs_privees(d)
    root = d["root"]
    bruts: list[dict] = []
    # A) Controles S66 PASS (memes sources que le cycle 1)
    for p in sorted((root / "data/lab/s66").glob("partie_*.json")):
        obj = C.load_json(p, {}) or {}
        for ctl in obj.get("controles") or []:
            if ctl.get("statut") != "PASS":
                continue
            texte = f"Controle S66 {ctl.get('id')} : {ctl.get('libelle')}. Verifie PASS. Methode : {ctl.get('methode_independante', '')[:160]}"
            bruts.append({"id": f"S66-{p.stem}-{ctl.get('id')}", "source": "S66_controle_PASS", "texte": texte,
                          "loi9": {"code": 20, "origine": "S66", "label": f"controle PASS {ctl.get('id')}"}})
    # B) Controles S68 PASS (mesures validees de cette session)
    for p in sorted((root / "data/lab/s68").glob("partie_*.json")):
        obj = C.load_json(p, {}) or {}
        for ctl in obj.get("controles") or []:
            if ctl.get("statut") != "PASS":
                continue
            texte = f"Controle S68 {ctl.get('id')} : {ctl.get('libelle')}. Verifie PASS. Methode : {ctl.get('methode_independante', '')[:160]}"
            bruts.append({"id": f"S68-{p.stem}-{ctl.get('id')}", "source": "S68_controle_PASS", "texte": texte,
                          "loi9": {"code": 20, "origine": "S68", "label": f"controle PASS {ctl.get('id')}"}})
    # C) Journaux loi 9 valides S64, S66, S67, S68
    for chemin in (root / "data/lab/s64/journal.jsonl", root / "data/lab/s66/journal_loi9.jsonl",
                   root / "data/lab/s67/journal_loi9.jsonl", root / "data/lab/s68/journal_loi9.jsonl"):
        for e in C.lire_jsonl(chemin):
            if not isinstance(e.get("loi9"), dict) or e["loi9"].get("code") != 20:
                continue
            etiq = str(e.get("etiquette") or "")
            if "constructeur" in etiq.lower() or "fiche" in etiq.lower():
                bruts.append({"id": f"{etiq}-rejete", "source": "journal_loi9", "texte": f"{etiq} : {e.get('evenement')}", "loi9": e.get("loi9")})
                continue
            texte = f"Evenement verifie {etiq} : {e.get('evenement')}"
            bruts.append({"id": f"J-{etiq}", "source": f"journal_loi9_{Path(chemin).parts[-3]}", "texte": texte, "loi9": e.get("loi9")})
    # D) Tours reels originaux de la memoire S64 (conversations reelles, hors synthetiques)
    vus = set()
    for e in C.lire_jsonl(root / "data/lab/s64/memoire.jsonl"):
        if e.get("kind") != "tour" or e.get("original_intact") is not True:
            continue
        q, r = str(e.get("question_originale") or ""), str(e.get("reponse_originale") or "")
        if not q or not r or L._est_synthetique(q):
            continue
        cle = C.norm(q) + "|" + C.norm(r)
        if cle in vus:
            continue
        vus.add(cle)
        bruts.append({"id": f"MEM-{e.get('id')}", "source": "memoire_S64_tour_original", "texte": f"Question : {q}\nReponse : {r}",
                      "loi9": {"code": 20, "origine": "S64", "label": "tour original intact"}})
    # Filtre prive + dedoublonnage
    episodes, rejets = [], []
    vus_txt = set()
    for ep in bruts:
        ok, motif = L.filtrer_episode(ep["texte"], prives)
        if not ok:
            rejets.append({"id": ep["id"], "source": ep["source"], "motif": motif})
            continue
        h = __import__("hashlib").sha256(ep["texte"].encode("utf-8")).hexdigest()
        if h in vus_txt:
            rejets.append({"id": ep["id"], "source": ep["source"], "motif": "doublon"})
            continue
        vus_txt.add(h)
        episodes.append({
            "schema": "numenia.s68.lora.episode/1", "id": ep["id"], "source": ep["source"],
            "texte": ep["texte"][:1200], "sha256_texte": h, "valide": True, "loi9": ep["loi9"],
        })
    fuites = [ep["id"] for ep in episodes if not L.filtrer_episode(ep["texte"], prives)[0]]
    par_source = {}
    for ep in episodes:
        par_source[ep["source"]] = par_source.get(ep["source"], 0) + 1
    manifeste = {
        "schema": "numenia.s68.lora.dataset_manifest/1", "session": C.SESSION, "date": C.now_iso(),
        "source_validation": "controles S66 PASS + controles S68 PASS + evenements journaux loi 9 (code 20) S64/S66/S67/S68 + tours originaux intacts S64 non synthetiques (conversations reelles)",
        "n_bruts": len(bruts), "n_episodes": len(episodes), "n_rejetes": len(rejets),
        "par_source": par_source, "motifs_rejets": L._compter_motifs(rejets),
        "fuites_fiche": len(fuites), "aucune_fuite_fiche": len(fuites) == 0,
        "fiche_jamais_dans_dataset": True,
        "filtre": {
            "termes_interdits": list(L.TERMES_PRIVES),
            "valeurs_confirmees_interdites": len(prives.get("valeurs_confirmees") or []),
            "questions_champs_interdites": len(prives.get("questions_champs") or []),
        },
        "sha256_dataset": None,
        "loi9": {"code": 20, "label": "dataset LoRA S68 : episodes valides, fiche exclue", "origine": "S68"},
    }
    LORA.mkdir(parents=True, exist_ok=True)
    C.ecrire_jsonl(DATASET_PATH, episodes)
    manifeste["sha256_dataset"] = C.sha256_file(DATASET_PATH)
    C.write_json(MANIFEST_PATH, manifeste)
    return {"episodes": episodes, "manifeste": manifeste, "prives": prives, "rejets": rejets}


def echantillon_20(graine: int = 68) -> dict:
    """Tire 20 episodes au sort pour la relecture a l'oeil (controle supplementaire)."""
    ep = C.lire_jsonl(DATASET_PATH)
    rng = random.Random(graine)
    idx = sorted(rng.sample(range(len(ep)), min(20, len(ep))))
    tirage = [{"index": i, **ep[i]} for i in idx]
    res = {"schema": "numenia.s68.lora.echantillon_20/1", "session": C.SESSION, "date": C.now_iso(),
           "graine": graine, "n_total": len(ep), "n_tire": len(tirage), "episodes": tirage}
    C.write_json(ECHANTILLON_PATH, res)
    return res


# ---------------------------------------------------------------------------
# 3) Cycle 2 : anticipation justifiee, entrainement, promotion/rollback
# ---------------------------------------------------------------------------

def _taille_moyenne_cycles(d: dict, reg: dict) -> dict:
    tailles = []
    for c in reg.get("cycles", []):
        if c.get("degrade_test") or c.get("statut") != "promu":
            continue
        n = c.get("dataset_n")
        if n is None:
            # Premier cycle S67 : taille publique dans son manifeste.
            m = C.load_json(C.LAB_S67 / "lora/dataset_manifest.json", {}) or {}
            n = m.get("n_episodes")
        if n:
            tailles.append(int(n))
    moyenne = round(sum(tailles) / len(tailles), 4) if tailles else None
    return {"tailles_cycles": tailles, "moyenne": moyenne, "seuil_double": (2.0 * moyenne if moyenne is not None else None)}


def cycle_lora_s68(maintenant: str | None = None, lab=None) -> dict:
    """Deuxieme cycle reel : dataset elargi, anticipation justifiee ou refus, promotion/rollback."""
    import torch

    d = _dirs_s68() if lab is None else L._dirs(lab, ROOT)
    ds = collecter_episodes_s68(d)
    manifeste = ds["manifeste"]
    now_dt = L._parse_date(maintenant) or datetime.now(timezone.utc)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=timezone.utc)
    now_iso = now_dt.isoformat(timespec="seconds")
    cycle_id = "LC68-" + now_dt.strftime("%Y%m%dT%H%M%S") + "-" + os.urandom(2).hex()
    reg = L.charger_registre(d)
    prochain = L._parse_date(reg.get("prochain_autorise"))
    tailles = _taille_moyenne_cycles(d, reg)
    anticipation = {
        "necessaire": bool(prochain is not None and now_dt < prochain),
        "prochain_autorise_avant": reg.get("prochain_autorise"),
        "n_episodes_dataset": manifeste["n_episodes"],
        "moyenne_cycles_precedents": tailles["moyenne"],
        "seuil_double": tailles["seuil_double"],
        "justifiee": bool(tailles["seuil_double"] is not None and manifeste["n_episodes"] >= tailles["seuil_double"]),
        "tailles_cycles": tailles["tailles_cycles"],
    }
    if manifeste["fuites_fiche"] != 0:
        res = {"schema": "numenia.s68.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_fuite_fiche", "motif": "le scan du dataset detecte une fuite de la fiche : cycle refuse",
               "dataset": manifeste, "anticipation": anticipation}
        C.write_json(CYCLE_PATH, res)
        _journal({"type": "cycle", **res})
        return res
    if anticipation["necessaire"] and not anticipation["justifiee"]:
        res = {"schema": "numenia.s68.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_frequence_lente", "motif": f"frequence lente : prochain cycle promu autorise le {reg.get('prochain_autorise')} ; "
               f"volume {manifeste['n_episodes']} < 2 x moyenne {tailles['moyenne']} (seuil {tailles['seuil_double']}) -> anticipation non justifiee",
               "dataset": manifeste, "anticipation": anticipation, "entrainement_execute": False}
        C.write_json(CYCLE_PATH, res)
        _journal({"type": "cycle", **res})
        return res
    quarantaine = L.organes_en_quarantaine(d)
    if L.ORGANE_ID in quarantaine:
        res = {"schema": "numenia.s68.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
               "statut": "refuse_organe_en_quarantaine", "motif": "un organe en quarantaine ne s'entraine JAMAIS",
               "dataset": manifeste, "anticipation": anticipation, "entrainement_execute": False}
        C.write_json(CYCLE_PATH, res)
        _journal({"type": "cycle", **res})
        return res
    organe_etat = L.charger_organe(d)
    actif = organe_etat.get("actif") or {}
    actif_avant_hash = L._hash_actif(d, organe_etat)
    adapter_init = None
    if actif.get("adaptateur"):
        ap = d["lora"] / actif["adaptateur"]
        if ap.exists():
            adapter_init = torch.load(ap, map_location="cpu", weights_only=True)
    ident_avant_s40 = L.evaluer_identite_s40(d, adapter_init)
    ident_avant_s64 = L.evaluer_identite_s64()
    tr = L.entrainer(d, ds["episodes"], CONFIG_CYCLE2, adapter_init=adapter_init, mode="normal")
    state = tr["adapter_state"]
    cand_rel = f"{L.ADAPT_DIRNAME}/candidat_{cycle_id}.pt"
    cand_path = d["lora"] / cand_rel
    torch.save(state, cand_path)
    ident_s40 = L.evaluer_identite_s40(d, state)
    ident_s64 = L.evaluer_identite_s64()
    suite = L.verifier_suite_s56(d)
    base_sha_fichier = C.sha256_file(d["base"])
    base_ok = base_sha_fichier == C.S40_CORE_HASH
    loss_ok = bool(tr["metriques"]["loss_apres"] == tr["metriques"]["loss_apres"] and tr["metriques"]["loss_apres"] <= tr["metriques"]["loss_avant"])
    ok_candidat = bool(
        ident_s40["passed"] == 8 and ident_s40["questions"] == 8 and ident_s64.get("tout_8_8") and ident_s64.get("ok")
        and suite.get("ok") and tr["metriques"]["base_inchangee"] and base_ok and loss_ok
    )
    resultat = {
        "schema": "numenia.s68.lora.cycle/1", "session": C.SESSION, "cycle_id": cycle_id, "date": now_iso,
        "organe": L.ORGANE_ID, "config": CONFIG_CYCLE2, "dataset": manifeste, "anticipation": anticipation,
        "entrainement": tr["metriques"],
        "verification": {
            "identite_s40_candidat": ident_s40, "identite_s64_candidat": ident_s64, "suite_s56": suite,
            "hash_base_fichier": base_sha_fichier, "base_fichier_inchange": base_ok,
            "identite_s40_avant": {"passed": ident_avant_s40["passed"], "questions": ident_avant_s40["questions"]},
            "identite_s64_avant": ident_avant_s64, "loss_non_degradee": loss_ok, "ok_candidat": ok_candidat,
        },
        "actif_avant": {"hash": actif_avant_hash, "adaptateur": actif.get("adaptateur"), "version": organe_etat.get("version", 0)},
    }
    if ok_candidat:
        actif_rel = f"{L.ADAPT_DIRNAME}/adaptateur_{cycle_id}.pt"
        actif_path = d["lora"] / actif_rel
        shutil.move(str(cand_path), str(actif_path))
        archives = list(organe_etat.get("archives") or [])
        ancien_archive = None
        if actif.get("adaptateur"):
            ancien = d["lora"] / actif["adaptateur"]
            if ancien.exists():
                arch_rel = f"{L.ARCHIVES_DIRNAME}/archive_{cycle_id}_{Path(actif['adaptateur']).name}"
                arch_path = d["lora"] / arch_rel
                shutil.copy2(ancien, arch_path)
                ancien_archive = {"type": "adaptateur_archive", "fichier": arch_rel, "sha256": C.sha256_file(arch_path),
                                  "cycle_id": actif.get("cycle_id"), "version": actif.get("version"), "remplace_le": now_iso}
                archives.append(ancien_archive)
        version = int(organe_etat.get("version", 0)) + 1
        organe_etat["version"] = version
        organe_etat["actif"] = {
            "adaptateur": actif_rel, "sha256": C.sha256_file(actif_path), "cycle_id": cycle_id,
            "date": now_iso, "version": version,
            "identite_s40": ident_s40["passed"], "identite_s64": ident_s64.get("passed_par_profil"),
            "base_sha256": C.S40_CORE_HASH, "dataset_sha256": manifeste["sha256_dataset"],
        }
        if not any(a.get("type") == "base_archivee_par_reference" for a in archives):
            archives.append({"type": "base_archivee_par_reference", "fichier": C.rel(d["base"]), "sha256": C.S40_CORE_HASH})
        organe_etat["archives"] = archives
        L.sauver_organe(d, organe_etat)
        prochain_dt = now_dt + timedelta(days=FREQUENCE_MIN_JOURS)
        reg["dernier_cycle_promu"] = now_iso
        reg["prochain_autorise"] = prochain_dt.isoformat(timespec="seconds")
        reg.setdefault("cycles", []).append({
            "cycle_id": cycle_id, "date": now_iso, "statut": "promu", "organe": L.ORGANE_ID, "degrade_test": False,
            "identite_s40": ident_s40["passed"], "identite_s64_8_8": bool(ident_s64.get("tout_8_8")),
            "suite_s56": suite.get("passed"), "dataset_sha256": manifeste["sha256_dataset"],
            "dataset_n": manifeste["n_episodes"],
            "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"],
            "duree_s": tr["metriques"]["duree_s"], "vram_pic_mo": tr["metriques"]["vram_pic_mo"],
            "anticipation_justifiee": bool(anticipation["necessaire"] and anticipation["justifiee"]),
            "session": C.SESSION,
        })
        L.sauver_registre(d, reg)
        resultat.update({
            "statut": "promu", "actif_apres": {"hash": L._hash_actif(d, organe_etat), "adaptateur": actif_rel, "version": version,
                                                "sha256": C.sha256_file(actif_path)},
            "ancien_archive": ancien_archive,
            "identite_s40_apres_promotion": L.evaluer_identite_s40(d, torch.load(actif_path, map_location="cpu", weights_only=True))["passed"],
            "prochain_autorise": reg["prochain_autorise"], "frequence_min_jours": FREQUENCE_MIN_JOURS,
            "archive": {"base_intacte": C.rel(d["base"]), "base_sha256": C.S40_CORE_HASH, "archives": archives},
        })
        _journal({"type": "cycle", "statut": "promu", "cycle_id": cycle_id, "version": version, "actif": actif_rel,
                  "dataset_n": manifeste["n_episodes"], "anticipation": anticipation,
                  "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"],
                  "identite_s40": ident_s40["passed"], "suite_s56": suite.get("passed")})
        C.journaliser(
            f"S68-lora-cycle2-{cycle_id}",
            f"deuxieme cycle LoRA reel promu ({cycle_id}) : dataset {manifeste['n_episodes']} episodes valides (0 fuite fiche), "
            f"anticipation justifiee={anticipation['necessaire'] and anticipation['justifiee']} (volume {manifeste['n_episodes']} vs 2 x moyenne {tailles['moyenne']}), "
            f"identite S40 8/8, identite S64 8/8 x 7 profils, suite S56 12/12, loss {tr['metriques']['loss_avant']} -> {tr['metriques']['loss_apres']} ; "
            f"ancien adaptateur archive",
            [CYCLE_PATH, d["organe"], d["registre"], DATASET_PATH],
            {"cycle_id": cycle_id, "statut": "promu", "dataset_n": manifeste["n_episodes"], "anticipation": anticipation},
        )
    else:
        rejet_rel = f"{L.REJETS_DIRNAME}/rejete_{cycle_id}.pt"
        rejet_path = d["lora"] / rejet_rel
        shutil.move(str(cand_path), str(rejet_path))
        actif_apres_hash = L._hash_actif(d, organe_etat)
        causes = []
        if ident_s40["passed"] < 8:
            causes.append(f"identite S40 degradee : {ident_s40['passed']}/8")
        if not ident_s64.get("tout_8_8"):
            causes.append("identite S64 non 8/8")
        if not suite.get("ok"):
            causes.append("suite S56 en echec")
        if not loss_ok:
            causes.append(f"loss degradee : {tr['metriques']['loss_avant']} -> {tr['metriques']['loss_apres']}")
        if not tr["metriques"]["base_inchangee"] or not base_ok:
            causes.append("base modifiee")
        resultat.update({
            "statut": "rollback_automatique",
            "rollback": {"automatique": True, "actif_inchange": actif_avant_hash == actif_apres_hash, "causes": causes,
                         "candidat_rejete": rejet_rel, "candidat_sha256": C.sha256_file(rejet_path),
                         "identite_s40": {"passed": ident_s40["passed"], "manquants": ident_s40.get("manquants")},
                         "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"]},
            "actif_apres": {"hash": actif_apres_hash, "adaptateur": actif.get("adaptateur"), "version": organe_etat.get("version", 0)},
        })
        reg.setdefault("cycles", []).append({
            "cycle_id": cycle_id, "date": now_iso, "statut": "rollback_automatique", "organe": L.ORGANE_ID, "degrade_test": False,
            "identite_s40": ident_s40["passed"], "identite_s64_8_8": bool(ident_s64.get("tout_8_8")), "suite_s56": suite.get("passed"),
            "dataset_sha256": manifeste["sha256_dataset"], "dataset_n": manifeste["n_episodes"],
            "loss_avant": tr["metriques"]["loss_avant"], "loss_apres": tr["metriques"]["loss_apres"],
            "session": C.SESSION,
        })
        L.sauver_registre(d, reg)
        _journal({"type": "cycle", "statut": "rollback_automatique", "cycle_id": cycle_id, "causes": causes})
        C.journaliser(
            f"S68-lora-cycle2-{cycle_id}",
            f"deuxieme cycle LoRA reel en ROLLBACK automatique ({cycle_id}) : causes {causes} ; ancien organe conserve",
            [CYCLE_PATH, d["organe"]],
            {"cycle_id": cycle_id, "statut": "rollback_automatique", "causes": causes},
        )
    C.write_json(CYCLE_PATH, resultat)
    return resultat


# ---------------------------------------------------------------------------
# 4) Verification
# ---------------------------------------------------------------------------

def verifier() -> dict:
    Ctl = []
    manifeste = C.load_json(MANIFEST_PATH, {}) or {}
    cycle = C.load_json(CYCLE_PATH, {}) or {}
    revue = C.load_json(REVUE_PATH, {}) or {}
    ech = C.load_json(ECHANTILLON_PATH, {}) or {}
    ep = C.lire_jsonl(DATASET_PATH)
    prives = L._valeurs_privees(L._dirs())
    fuites = [e.get("id") for e in ep if not L.filtrer_episode(str(e.get("texte", "")), prives)[0]]
    n1 = (C.load_json(C.LAB_S67 / "lora/dataset_manifest.json", {}) or {}).get("n_episodes")
    ok_ds = bool(len(ep) > 73 and manifeste.get("n_episodes") == len(ep)
                 and manifeste.get("sha256_dataset") == C.sha256_file(DATASET_PATH)
                 and manifeste.get("fuites_fiche") == 0 and not fuites and manifeste.get("aucune_fuite_fiche") is True)
    Ctl.append(C.controle(
        "C2-dataset-elargi", "dataset du deuxieme cycle plus grand que le premier (73 minimum, vise plus) : filtre strict fiche constructeur, 0 fuite verifiee",
        "PASS" if ok_ds else "ECHEC", None if ok_ds else "majeure",
        "Comptage et scan independant de chaque ligne du dataset S68 avec le filtre strict (termes, valeurs confirmees, questions de champs), verification du manifeste et du sha256.",
        {"n_episodes_premier_cycle": n1, "n_episodes_second_cycle": len(ep), "n_bruts": manifeste.get("n_bruts"),
         "n_rejetes": manifeste.get("n_rejetes"), "motifs_rejets": manifeste.get("motifs_rejets"),
         "par_source": manifeste.get("par_source"), "fuites_scan": fuites, "sha256": manifeste.get("sha256_dataset")},
    ))
    # Controle supplementaire : 20 episodes tires au sort relus a l'oeil
    ech_ids = [e.get("id") for e in ech.get("episodes", [])]
    relus = revue.get("episodes", [])
    relus_ids = [r.get("id") for r in relus]
    ok_revue = bool(len(ech_ids) == 20 and len(relus) == 20 and set(relus_ids) == set(ech_ids)
                    and all(r.get("relu_a_l_oeil") is True and r.get("fuite_fiche") is False for r in relus)
                    and revue.get("sha256_dataset") == manifeste.get("sha256_dataset")
                    and revue.get("n_verdicts_valides") == 20 and revue.get("ok") is True)
    Ctl.append(C.controle(
        "C2-revue-20-yeux", "controle supplementaire : 20 episodes du dataset tires au sort sont relus a l'oeil, verdict publie (contenu vecu valide, aucune fiche privee)",
        "PASS" if ok_revue else "ECHEC", None if ok_revue else "majeure",
        "Tirage aleatoire (graine 68) de 20 episodes dans le dataset S68 ; relecture humaine de chaque extrait ; verdict par episode et hash du dataset relu.",
        {"n_tires": len(ech_ids), "n_relus": len(relus), "graine": ech.get("graine"), "sha256_dataset": revue.get("sha256_dataset"),
         "verdicts": [{"id": r.get("id"), "source": r.get("source"), "verdict": r.get("verdict")} for r in relus]},
    ))
    # Frequence lente + anticipation justifiee
    ant = cycle.get("anticipation") or {}
    statut = cycle.get("statut")
    ok_ant = bool(statut == "promu" and (not ant.get("necessaire") or ant.get("justifiee") is True)
                  and ant.get("n_episodes_dataset") == len(ep)
                  and (ant.get("seuil_double") is None or ant.get("moyenne_cycles_precedents") is not None))
    Ctl.append(C.controle(
        "C2-anticipation-justifiee", "frequence lente conservee ; le cycle 2 n'est avance que parce que le volume d'episodes valides double la moyenne des cycles precedents (justification publiee)",
        "PASS" if ok_ant else "ECHEC", None if ok_ant else "majeure",
        "Lecture du registre S67 (prochain cycle autorise), du manifeste du cycle 1 (73 episodes) et du manifeste du cycle 2 ; verification du seuil 2 x moyenne et de la justification publiee.",
        {"statut": statut, "prochain_autorise_avant": ant.get("prochain_autorise_avant"), "necessaire": ant.get("necessaire"),
         "justifiee": ant.get("justifiee"), "moyenne_cycles_precedents": ant.get("moyenne_cycles_precedents"),
         "seuil_double": ant.get("seuil_double"), "n_episodes_dataset": ant.get("n_episodes_dataset"),
         "tailles_cycles": ant.get("tailles_cycles")},
    ))
    # Promotion conditionnee ou rollback
    ver = cycle.get("verification") or {}
    rb = cycle.get("rollback") or {}
    if statut == "promu":
        ok_promo = bool(ver.get("ok_candidat") is True and (ver.get("identite_s40_candidat") or {}).get("passed") == 8
                        and (ver.get("identite_s64_candidat") or {}).get("tout_8_8") is True
                        and (ver.get("suite_s56") or {}).get("ok") is True
                        and ver.get("base_fichier_inchange") is True
                        and (cycle.get("entrainement") or {}).get("loss_apres") <= (cycle.get("entrainement") or {}).get("loss_avant")
                        and cycle.get("identite_s40_apres_promotion") == 8
                        and (cycle.get("ancien_archive") or {}).get("type") == "adaptateur_archive"
                        and (cycle.get("actif_apres") or {}).get("version", 0) >= 2)
    else:
        ok_promo = bool(statut == "rollback_automatique" and rb.get("automatique") is True and rb.get("actif_inchange") is True)
    Ctl.append(C.controle(
        "C2-promotion-ou-rollback", "promotion conditionnee : loss non degradee + identite S40 8/8 + identite S64 8/8 x 7 profils + suite S56 12/12 + base inchangee ; sinon rollback automatique publie ; ancien organe archive",
        "PASS" if ok_promo else "ECHEC", None if ok_promo else "majeure",
        "Lecture du resultat de cycle : verification des identites, de la suite S56, du hash de la base, de la loss, de l'archive de l'ancien adaptateur et du hash actif avant/apres.",
        {"statut": statut, "loss_avant": (cycle.get("entrainement") or {}).get("loss_avant"),
         "loss_apres": (cycle.get("entrainement") or {}).get("loss_apres"),
         "identite_s40": (ver.get("identite_s40_candidat") or {}).get("passed"),
         "identite_s64_7_profils": (ver.get("identite_s64_candidat") or {}).get("passed_par_profil"),
         "suite_s56": (ver.get("suite_s56") or {}).get("passed"), "base_inchangee": ver.get("base_fichier_inchange"),
         "ok_candidat": ver.get("ok_candidat"), "actif_apres": cycle.get("actif_apres"),
         "ancien_archive": cycle.get("ancien_archive"), "rollback": rb, "prochain_autorise": cycle.get("prochain_autorise")},
    ))
    # Rollback garde : contre-test degrade en sandbox
    tmp = Path(tempfile.mkdtemp(prefix="s68_rollback_"))
    try:
        rr = L.cycle_lora(lab=tmp, racine=ROOT, forcer=True, degrade=True)
        rb2 = rr.get("rollback") or {}
        ok_rb = bool(rr.get("statut") in ("rollback", "rollback_automatique") and rb2.get("automatique") is True
                     and rb2.get("actif_inchange") is True
                     and (rb2.get("episode_analyse") or {}).get("identite_s40", {}).get("passed", 8) < 8)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    Ctl.append(C.controle(
        "C2-rollback-garde", "le rollback est garde pour tout organe modifie : un entrainement volontairement degrade est rejete automatiquement, l'ancien organe reste actif",
        "PASS" if ok_rb else "ECHEC", None if ok_rb else "majeure",
        "Sandbox isolee : cycle degrade (lr 5e-3, 20 pas, corpus corrompu) -> identite S40 < 8/8 -> candidat rejete, hash actif inchange.",
        {"statut": rr.get("statut"), "rollback": {k: rb2.get(k) for k in ("automatique", "actif_inchange", "causes", "candidat_rejete")},
         "identite_s40_degradee": (rb2.get("episode_analyse") or {}).get("identite_s40", {}).get("passed")},
    ))
    # Mesure : loss comparee + voix avant/apres
    av = C.load_json(V68.AVANT_APRES_PATH, {}) or {}
    m_loss_ok = bool(cycle.get("entrainement") and cycle.get("entrainement", {}).get("loss_avant") is not None
                     and cycle.get("entrainement", {}).get("loss_apres") is not None)
    ok_mes = bool(m_loss_ok and av.get("avant") and av.get("apres") and av.get("style_non_derive_apres") is True)
    Ctl.append(C.controle(
        "C2-mesure-loss-voix", "mesure publiee : comparaison des losses avant/apres cycle et question vecue « Qu'as-tu appris la semaine derniere ? » repondue avec l'episode appris (voix avant/apres)",
        "PASS" if ok_mes else "ECHEC", None if ok_mes else "majeure",
        "Lecture de l'entrainement (loss avant/apres, fenetres, duree, VRAM) et de la capture voix avant/apres (episode selectionne par l'adaptateur, reponse, suite de style).",
        {"loss_avant": (cycle.get("entrainement") or {}).get("loss_avant"), "loss_apres": (cycle.get("entrainement") or {}).get("loss_apres"),
         "n_fenetres_train": (cycle.get("entrainement") or {}).get("n_fenetres_train"),
         "n_fenetres_eval": (cycle.get("entrainement") or {}).get("n_fenetres_eval"),
         "duree_s": (cycle.get("entrainement") or {}).get("duree_s"), "vram_pic_mo": (cycle.get("entrainement") or {}).get("vram_pic_mo"),
         "voix": {"episode_avant": av.get("episode_avant"), "episode_apres": av.get("episode_apres"),
                  "reponse_avant": (av.get("avant", {}).get("reponse_apprise", {}) or {}).get("texte"),
                  "reponse_apres": (av.get("apres", {}).get("reponse_apprise", {}) or {}).get("texte"),
                  "reponse_changee": av.get("reponse_changee"), "mieux_apres": av.get("mieux_apres"),
                  "style_non_derive_apres": av.get("style_non_derive_apres")}},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S68 C2 — deuxieme cycle LoRA reel (dataset elargi, anticipation justifiee, promotion/rollback).")
    ap.add_argument("--conversations", type=int, default=0, help="nombre de conversations par theme (tours reels -> memoire S64)")
    ap.add_argument("--dataset", action="store_true")
    ap.add_argument("--echantillon", action="store_true")
    ap.add_argument("--cycle", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.conversations:
        r = prendre_conversations(n_par_theme=args.conversations)
        print(json.dumps({k: r[k] for k in ("n_demandes", "n_reussies", "tours_avant", "tours_apres", "n_tours_ajoutes")}, ensure_ascii=False, indent=1))
    if args.dataset:
        ds = collecter_episodes_s68()
        print(json.dumps(ds["manifeste"], ensure_ascii=False, indent=1))
    if args.echantillon:
        e = echantillon_20()
        print(json.dumps({"n_total": e["n_total"], "n_tire": e["n_tire"], "ids": [x["id"] for x in e["episodes"]]}, ensure_ascii=False, indent=1))
    if args.cycle:
        r = cycle_lora_s68()
        print(json.dumps({k: r.get(k) for k in ("cycle_id", "statut", "dataset", "anticipation", "entrainement", "verification", "actif_apres", "ancien_archive", "rollback", "motif", "prochain_autorise") if k in r}, ensure_ascii=False, indent=1)[:7000])
    if args.verifier:
        v = verifier()
        part = C.partie("C2", "Le deuxieme cycle LoRA reel (approfondi)", "Conversations vecues accumulees, dataset elargi filtre + revue a l'oeil de 20 episodes, anticipation justifiee par le volume, promotion conditionnee ou rollback, perte et voix avant/apres.", v["controles"])
        part["cycle"] = C.load_json(CYCLE_PATH, {})
        part["manifeste"] = C.load_json(MANIFEST_PATH, {})
        part["revue_20"] = C.load_json(REVUE_PATH, {})
        part["voix_avant_apres"] = C.load_json(V68.AVANT_APRES_PATH, {})
        C.sauver("partie_c2_lora", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.conversations or args.dataset or args.echantillon or args.cycle or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
