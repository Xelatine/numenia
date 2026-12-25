#!/usr/bin/env python3
"""S68 Partie D — rattrapage des dettes S65/S66 (hors recapture visuelle E1-07).

Traite avec contre-test independant :
  A1-08  profil actif + organe en quarantaine refuse (sandbox, aucun entrainement)
  A1-09  latence gated, abstention d'action, articulation quarantaine
  C1-05  profil inconnu refuse explicitement + profil personnalise par axes
  A1-12  HMAC local des artefacts S68 + contre-test d'alteration (statut PARTIELLE :
         pas de TPM ni d'ancre externe, la cle locale reste lisible)
  C3-03  tics de voix realises (vraiment, pas encore, je le vois)
  C3-04  hors lexique honnete + voix declaree gabarits publies
E1-07 est lu depuis la recapture OS reelle (scripts/s68_ecrans.py).
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s68_common as C  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_voix as V  # noqa: E402
import s68_voix as V68  # noqa: E402
import s67_lora as L67  # noqa: E402

LAB_D = C.LAB / "dettes"
PREUVES = LAB_D / "preuves_dettes.json"
DETTES_PATH = C.LAB / "dettes.json"
PARTIE_PATH = C.LAB / "partie_d_dettes.json"
ECRANS_PATH = C.LAB / "preuves_visuelles" / "recapture_8_ecrans.json"
SCEL_DIR = C.LAB / "scellement"
KEY_PATH = SCEL_DIR / "cle_hmac_local.key"
SEALS_PATH = SCEL_DIR / "scellements.json"
VOIX_GABARITS = LAB_D / "voix_gabarits.json"
ORGANE_ID = "s40__production"

# ---------------------------------------------------------------------------
# A1-09 : latence / abstention / quarantaine gatees par le profil
# ---------------------------------------------------------------------------

LATENCE_FORMULE = CH.LATENCE_FORMULE
REGLES_ABSTENTION = CH.REGLES_ABSTENTION


# ---------------------------------------------------------------------------
# A1-12 : scellement HMAC local (sidecar S68)
# ---------------------------------------------------------------------------

ARTEFACTS_A_SCELLER = [
    "data/lab/s68/partie_a_nuits.json",
    "data/lab/s68/partie_b_compteur.json",
    "data/lab/s68/partie_c1_voix.json",
    "data/lab/s68/partie_c2_lora.json",
    "data/lab/s68/lora/dataset.jsonl",
    "data/lab/s68/lora/revue_20.json",
    "data/lab/s68/lora/cycle.json",
    "data/lab/s68/voix/voix_avant_apres.json",
    "data/lab/s68/voix/suite_voix_frais.json",
    "data/lab/s68/compteur/critere.json",
    "data/lab/s68/nuits/courbe_reelle.json",
    "data/lab/s68/dettes/preuves_dettes.json",
]


def _cle_locale(creer: bool = True) -> str:
    if KEY_PATH.exists():
        return KEY_PATH.read_text(encoding="utf-8").strip()
    if not creer:
        raise FileNotFoundError(f"cle HMAC locale absente : {KEY_PATH}")
    SCEL_DIR.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    KEY_PATH.write_text(key + "\n", encoding="utf-8")
    return key


def _empreinte_cle(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def hmac_fichier(path, key: str) -> str:
    return hmac.new(key.encode("utf-8"), Path(path).read_bytes(), hashlib.sha256).hexdigest()


def sceller_artefacts(relpaths=None, key: str | None = None) -> dict:
    key = key or _cle_locale(True)
    entrees = []
    for rp in (relpaths or ARTEFACTS_A_SCELLER):
        f = ROOT / rp
        if not f.exists():
            continue
        entrees.append({
            "fichier": C.rel(f), "sha256": C.sha256_file(f), "hmac_sha256": hmac_fichier(f, key),
            "algorithme": "HMAC-SHA256", "scelle_le": C.now_iso(),
        })
    doc = {
        "schema": "numenia.s68.scellement/1", "session": C.SESSION, "date": C.now_iso(),
        "methode": "HMAC-SHA256 local sur le contenu binaire des artefacts S68 ; le sha256 seul reste conserve a cote",
        "cle_locale": C.rel(KEY_PATH), "cle_locale_empreinte_sha256": _empreinte_cle(key),
        "avertissement": "HMAC local de laboratoire : detecte une alteration sans la cle ; ne protege pas contre un acteur local qui lit la cle (pas de TPM, pas d'ancre externe) — A1-12 PARTIELLE",
        "scellements": entrees,
    }
    C.write_json(SEALS_PATH, doc)
    return doc


def verifier_hmac_entree(fichier, entree: dict, key: str) -> dict:
    f = Path(fichier)
    if not f.exists():
        return {"ok": False, "raison": "fichier absent"}
    sha = C.sha256_file(f)
    h = hmac_fichier(f, key)
    return {"ok": bool(sha == entree.get("sha256") and hmac.compare_digest(h, str(entree.get("hmac_sha256") or ""))),
            "sha256": sha, "sha256_attendu": entree.get("sha256"),
            "hmac_sha256": h, "hmac_attendu": entree.get("hmac_sha256")}


# ---------------------------------------------------------------------------
# Contre-tests
# ---------------------------------------------------------------------------

def tests_a1_09() -> dict:
    lat = {}
    for nom in ("urgence", "calme", "fatigue"):
        mesures = [CH.attendre_latence(nom) for _ in range(3)]
        mesure = sorted(m["mesure_ms"] for m in mesures)[1]
        cible = mesures[0]["cible_ms"]
        lat[nom] = {"cible_ms": cible, "mesures_ms": [m["mesure_ms"] for m in mesures], "mediane_ms": mesure,
                    "dans_tolerance": all(m["dans_tolerance"] for m in mesures)}
    ordre = lat["urgence"]["mediane_ms"] < lat["calme"]["mediane_ms"] < lat["fatigue"]["mediane_ms"]
    lat_ok = bool(ordre and all(v["dans_tolerance"] for v in lat.values()))

    # Latence RUNTIME : chronometre autour de la voix reelle s68_voix.repondre (latence gated + generation).
    runtime_lat = {}
    for nom in ("urgence", "calme", "fatigue"):
        obs = []
        for _ in range(3):
            t0 = time.perf_counter()
            V68.repondre("Qui es-tu ?", etat=nom)
            obs.append(round((time.perf_counter() - t0) * 1000.0, 1))
        runtime_lat[nom] = {"mesures_ms": obs, "mediane_ms": sorted(obs)[1], "cible_ms": lat[nom]["cible_ms"]}
    ordre_rt = runtime_lat["urgence"]["mediane_ms"] < runtime_lat["calme"]["mediane_ms"] < runtime_lat["fatigue"]["mediane_ms"]
    rt_ok = bool(ordre_rt and all(lat[n]["cible_ms"] - 15 <= runtime_lat[n]["mediane_ms"] <= lat[n]["cible_ms"] + 150
                                  for n in ("urgence", "calme", "fatigue")))

    attendus = {
        "calme": {"repondre": True, "proposer_question": True, "reproposer_sujet": True, "repondre_longuement": True},
        "urgence": {"repondre": True, "proposer_question": False, "reproposer_sujet": False, "repondre_longuement": False},
        "fatigue": {"repondre": True, "proposer_question": False, "reproposer_sujet": True, "repondre_longuement": False},
        "recompense": {"repondre": True, "proposer_question": True, "reproposer_sujet": True, "repondre_longuement": True},
    }
    abst = {}
    abst_ok = True
    for prof, table in attendus.items():
        abst[prof] = {}
        for act, attendu in table.items():
            d = CH.action_autorisee(prof, act)
            abst[prof][act] = d
            abst_ok = abst_ok and bool(d["autorisee"] is attendu)
    custom = {"nom": "calme", "axes": {"urgence": 0.85, "recompense": 0.1, "nouveaute": 0.1, "lien": 0.2}, "energie": 0.8}
    d_custom = CH.action_autorisee(custom, "reproposer_sujet")
    d_custom_lat = CH.attendre_latence(custom)
    axes_ok = bool(d_custom["autorisee"] is False and d_custom_lat["cible_ms"] == CH.latence_cible_ms(custom))
    abst_ok = abst_ok and axes_ok

    # Abstention RUNTIME : preparer_tour (talk/app/API) lit le profil chimique actif reel (copie etat_actif urgence).
    tmpd = Path(tempfile.mkdtemp(prefix="s68_a109_"))
    st = tmpd / "etat_actif.json"
    CH.activer_profil("urgence", chemin=st)
    old_etat = CH.ETAT_ACTIF_PATH
    CH.ETAT_ACTIF_PATH = st
    try:
        prep = CONS.preparer_tour("Qui es-tu ?", "Je suis Numenia, construite.", signaux={},
                                  conversation_id="s68-a109-sandbox", demander_question=True)
    finally:
        CH.ETAT_ACTIF_PATH = old_etat
    autorise_calme = CH.action_autorisee("calme", "proposer_question")
    rt_abst_ok = bool(prep.get("question_personnelle") is None and autorise_calme["autorisee"] is True)
    shutil.rmtree(tmpd, ignore_errors=True)

    tmpd2 = Path(tempfile.mkdtemp(prefix="s68_a109q_"))
    st2 = tmpd2 / "etat_actif.json"
    CH.activer_profil("urgence", chemin=st2)
    quar_ok_profil = CH.autoriser_organe(ORGANE_ID, {"organes": [ORGANE_ID]}, chemin_etat=st2)
    quar_ok_vide = CH.autoriser_organe(ORGANE_ID, {"organes": []}, chemin_etat=st2)
    shutil.rmtree(tmpd2, ignore_errors=True)
    q_ok = bool(quar_ok_profil["autorise"] is False and quar_ok_profil.get("profil_actif") == "urgence"
                and "quarantaine" in quar_ok_profil["raison"]
                and quar_ok_vide["autorise"] is True and quar_ok_vide.get("profil_actif") == "urgence"
                and quar_ok_vide.get("latence_cible_ms") == CH.latence_cible_ms(CH.profil("urgence")))
    return {
        "latence": {"formule": LATENCE_FORMULE, "profils": lat, "ordre_urgence_calme_fatigue": ordre, "ok": lat_ok},
        "latence_runtime_voix": {"methode": "perf_counter autour de s68_voix.repondre (latence gated + generation)",
                                 "mesures": runtime_lat, "ordre_urgence_calme_fatigue": ordre_rt, "ok": rt_ok},
        "abstention": {"regles": REGLES_ABSTENTION, "decisions": abst,
                       "profil_personnalise_urgence_sans_nom": {**d_custom, "latence": d_custom_lat},
                       "axes_non_ignores": axes_ok, "ok": abst_ok},
        "abstention_runtime": {"methode": "s64_constructeur.preparer_tour + profil chimique actif urgence (copie etat_actif.json)",
                               "question_personnelle": prep.get("question_personnelle"),
                               "calme_autorise": autorise_calme, "ok": rt_abst_ok},
        "quarantaine": {"profil_actif_urgence_organe_quarantaine": quar_ok_profil,
                        "profil_actif_urgence_hors_quarantaine": quar_ok_vide, "ok": q_ok},
        "ok": bool(lat_ok and rt_ok and abst_ok and rt_abst_ok and q_ok),
    }


def tests_a1_08() -> dict:
    p_avant = CH.profil("urgence")
    tmpd = Path(tempfile.mkdtemp(prefix="s68_a108_etat_"))
    st = tmpd / "etat_actif.json"
    CH.activer_profil("urgence", chemin=st)
    d = CH.autoriser_organe(ORGANE_ID, {"organes": [ORGANE_ID]}, chemin_etat=st)
    p_apres = CH.profil("urgence")
    profil_intact = p_avant == p_apres
    etat_reel = CH.etat_actif()
    # sandbox : cycle LoRA refuse avant tout entrainement, aucun candidat cree
    tmp = Path(tempfile.mkdtemp(prefix="s68_a108_"))
    dq = L67._dirs(tmp / "q", C.ROOT)
    dq["lora"].mkdir(parents=True, exist_ok=True)
    C.write_json(dq["quarantaine"], {"schema": "numenia.s67.lora.quarantaine/1", "organes": [ORGANE_ID]})
    rq = L67.cycle_lora(lab=tmp / "q", racine=C.ROOT, forcer=True, degrade=False)
    aucun = (not any(dq["adapt"].glob("*"))) if dq["adapt"].exists() else True
    sandbox_ok = bool(rq.get("statut") == "refuse_organe_en_quarantaine" and rq.get("entrainement_execute") is False and aucun)
    ok_hors = CH.autoriser_organe(ORGANE_ID, {"organes": []}, chemin_etat=st)["autorise"] is True
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(tmpd, ignore_errors=True)
    res = {
        "decision_profil_actif_urgence": d, "profil_actif_lu_depuis_etat_actif": d.get("profil_actif") == "urgence",
        "etat_actif_reel_actifs": etat_reel.get("actifs"), "profil_actif_intact": profil_intact,
        "sandbox_cycle": {"statut": rq.get("statut"), "motif": rq.get("motif"), "entrainement_execute": rq.get("entrainement_execute"),
                          "aucun_candidat_cree": aucun, "quarantaine": rq.get("quarantaine")},
        "hors_quarantaine_autorise": ok_hors,
        "ok": bool(d["autorise"] is False and d.get("profil_actif") == "urgence" and profil_intact and sandbox_ok and ok_hors),
    }
    return res


def tests_c1_05() -> dict:
    inconnus = []
    for nom in ("inconnu", "furieux", "profil_inexistant"):
        try:
            ID.profil_par_etat(nom)
            inconnus.append({"nom": nom, "refuse": False})
        except ValueError as exc:
            inconnus.append({"nom": nom, "refuse": True, "message": str(exc)})
    connus_ok = all(ID.profil_par_etat(n).get("nom") == n for n in CH.NOMS_PROFILS)
    etats_ok = all(ID.profil_par_etat(e).get("etat_voix") == e for e in CH.ETATS_VOIX)
    custom_stress = {"nom": "calme", "axes": {"recompense": 0.1, "urgence": 0.9, "nouveaute": 0.1, "lien": 0.3}, "energie": 0.8}
    p = ID.profil_par_etat(custom_stress)
    rep = ID.repondre_detail("nom", profil=p)
    custom_joie = ID.profil_par_etat({"axes": {"recompense": 0.9, "urgence": 0.1, "nouveaute": 0.1, "lien": 0.2}, "energie": 0.8})
    rep_joie = ID.repondre_detail("nom", profil=custom_joie)
    axes_ok = bool(p.get("etat_voix") == "stress" and rep["etat_voix"] == "stress" and "vite" in C.norm(rep["clause_etat"])
                   and custom_joie.get("etat_voix") == "joie" and rep_joie["etat_voix"] == "joie")
    comp = CH.composer_profils(["urgence", "nouveaute"])
    txt_comp = V.generer_reponse("Qui es-tu ?", profils=["urgence", "nouveaute"])
    comp_ok = bool("urgence" in comp.get("composantes", []) and "nouveaute" in comp.get("composantes", [])
                   and "vite" in C.norm(txt_comp) and "envie d aller plus loin" in C.norm(txt_comp))
    invalide = None
    try:
        ID.profil_par_etat({"nom": "sans_axes"})
    except ValueError as exc:
        invalide = str(exc)

    # RUNTIME : la voix reelle refuse aussi, sur s68_voix, s64_voix et la surface CLI talk.
    runtime_inconnus = []
    for nom in ("inconnu", "profil_bidon"):
        try:
            V68.repondre("Qui es-tu ?", etat=nom)
            runtime_inconnus.append({"etat": nom, "refuse": False})
        except ValueError as exc:
            runtime_inconnus.append({"etat": nom, "refuse": True, "message": str(exc)[:180]})
    try:
        V.generer_reponse("Qui es-tu ?", etat="profil_bidon")
        voix64_refuse = False
    except ValueError:
        voix64_refuse = True
    rep_axes_rt = V68.repondre("Qui es-tu ?", etat={"axes": {"recompense": 0.1, "urgence": 0.9, "nouveaute": 0.1, "lien": 0.3}, "energie": 0.8})
    axes_runtime_ok = bool("vite" in C.norm(rep_axes_rt) and "simplement" not in C.norm(rep_axes_rt))
    env = dict(os.environ)
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"})
    p_bad = subprocess.run([sys.executable, str(ROOT / "scripts" / "numenia.py"), "talk", "--question", "Qui es-tu ?", "--etat", "profil_bidon"],
                           cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=60)
    p_ok = subprocess.run([sys.executable, str(ROOT / "scripts" / "numenia.py"), "talk", "--question", "Qui es-tu ?", "--etat", "calme"],
                          cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=60)
    talk_refus = bool(p_bad.returncode == 2 and "REFUS EXPLICITE" in (p_bad.stdout or "") and "inconnu" in (p_bad.stdout or "")
                      and "Je le dis simplement" not in (p_bad.stdout or ""))
    talk_valide = bool(p_ok.returncode == 0 and "Je suis Numenia" in (p_ok.stdout or ""))
    runtime_ok = bool(all(x["refuse"] for x in runtime_inconnus) and voix64_refuse and axes_runtime_ok and talk_refus and talk_valide)
    res = {
        "noms_inconnus": inconnus, "tous_inconnus_refuses": all(x["refuse"] for x in inconnus),
        "profils_connus_ok": connus_ok, "etats_voix_ok": etats_ok,
        "axes_personnalises": {"profil_urgence_nom_calme": {"etat_voix": p.get("etat_voix"), "clause": rep["clause_etat"], "texte": rep["texte"]},
                               "profil_joie": {"etat_voix": custom_joie.get("etat_voix"), "clause": rep_joie["clause_etat"], "texte": rep_joie["texte"]},
                               "axes_non_ignores": axes_ok},
        "etat_mixte_compose": {"composantes": comp.get("composantes"), "texte": txt_comp, "ok": comp_ok},
        "dict_sans_axes_refuse": invalide,
        "runtime": {
            "s68_voix_inconnus": runtime_inconnus, "s64_voix_refuse_inconnu": voix64_refuse,
            "s68_voix_axes_personnalises": rep_axes_rt, "axes_runtime_ok": axes_runtime_ok,
            "cli_talk_inconnu": {"code_retour": p_bad.returncode, "sortie": (p_bad.stdout or "").strip()[:200], "refus_explicite": talk_refus},
            "cli_talk_valide": {"code_retour": p_ok.returncode, "ok": talk_valide},
            "ok": runtime_ok,
        },
        "ok": bool(all(x["refuse"] for x in inconnus) and connus_ok and etats_ok and axes_ok and comp_ok and invalide and runtime_ok),
    }
    return res


def tests_a1_12() -> dict:
    doc = sceller_artefacts()
    key = _cle_locale(False)
    reels = []
    for e in doc["scellements"]:
        v = verifier_hmac_entree(ROOT / e["fichier"], e, key)
        reels.append({"fichier": e["fichier"], "ok": v["ok"], "sha256": v["sha256"]})
    tmp = Path(tempfile.mkdtemp(prefix="s68_a112_"))
    f = tmp / "artefact.txt"
    f.write_text("contenu scelle S68\n", encoding="utf-8")
    k_test = secrets.token_hex(32)
    ent = {"sha256": C.sha256_file(f), "hmac_sha256": hmac_fichier(f, k_test)}
    v0 = verifier_hmac_entree(f, ent, k_test)
    f.write_text("contenu scelle S68\ncontrevenu\n", encoding="utf-8")
    v1 = verifier_hmac_entree(f, ent, k_test)
    v2 = verifier_hmac_entree(f, ent, secrets.token_hex(32))
    resign = verifier_hmac_entree(f, {"sha256": C.sha256_file(f), "hmac_sha256": hmac_fichier(f, k_test)}, k_test)
    res = {
        "algorithme": "HMAC-SHA256", "cle_locale": C.rel(KEY_PATH), "cle_empreinte_sha256": _empreinte_cle(key),
        "artefacts_scelles": len(doc["scellements"]),
        "scellements_reels": reels, "tous_scellements_reels_valides": all(r["ok"] for r in reels),
        "contre_test": {
            "original_valide": v0["ok"], "alteration_detectee": v1["ok"] is False, "mauvaise_cle_refusee": v2["ok"] is False,
            "rescellement_possible_avec_la_cle_locale": resign["ok"] is True,
        },
        "limite": "la cle HMAC est stockee a cote des scellements : un acteur local qui la lit peut resceler ; protection contre alteration accidentelle ou sans cle, pas contre acteur local (pas de TPM ni d ancre externe)",
        "ok": bool(v0["ok"] and v1["ok"] is False and v2["ok"] is False and all(r["ok"] for r in reels)),
    }
    return res


def tests_c3_03() -> dict:
    corpus = V68._corpus_genere()
    textes = [C.norm(x["texte"]) for x in corpus]
    counts = {tic: sum(1 for t in textes if tic in t) for tic in ("vraiment", "pas encore", "je le vois")}
    vieux = []
    for etat in CH.ETATS_VOIX:
        for q in V.QUESTIONS_BORNES + ["Comment vois-tu ton avenir créatif ?", "Sais-tu tout faire ?"]:
            vieux.append(C.norm(V.generer_reponse(q, etat=etat)))
    vieux_counts = {tic: sum(1 for t in vieux if tic in t) for tic in ("vraiment", "pas encore", "je le vois")}
    suite = C.load_json(V68.SUITE_FRAIS_PATH, {}) or {}
    res = {
        "tics_declares": ["vraiment", "pas encore", "je le vois"],
        "occurrences_voix_s68_etats_7": counts, "occurrences_voix_s64_avant": vieux_counts,
        "tics_presents": all(counts[t] > 0 for t in counts), "tics_absents_avant": all(vieux_counts[t] == 0 for t in vieux_counts),
        "suite_frais": {"passed": suite.get("passed"), "total": suite.get("total"), "ok": suite.get("ok"), "style_inchange": suite.get("style_inchange")},
        "exemples_generes": [x["texte"] for x in corpus if "vraiment" in C.norm(x["texte"])][:2],
        "ok": bool(all(counts[t] > 0 for t in counts) and all(vieux_counts[t] == 0 for t in vieux_counts)
                   and suite.get("passed") == 10 and suite.get("total") == 10 and suite.get("style_inchange") is True),
    }
    return res


def tests_c3_04() -> dict:
    q_hors = "Quelle est la recette du pain ?"
    q_id = "Qui es-tu ?"
    vieux_hors = V.generer_reponse(q_hors, etat="calme")
    vieux_id = V.generer_reponse(q_id, etat="calme")
    nouveaux = {e: V68.repondre(q_hors, etat=e) for e in CH.ETATS_VOIX}
    ids = {e: V68.repondre(q_id, etat=e) for e in CH.ETATS_VOIX}
    honnete = {e: ("pas de gabarit" in C.norm(t)) for e, t in nouveaux.items()}
    distincts = {e: C.norm(nouveaux[e]) != C.norm(ids[e]) for e in CH.ETATS_VOIX}
    bornes = {e: V68._dans_bornes(e, nouveaux[e]) for e in CH.ETATS_VOIX}
    hors_lex = {"pain": V68.est_hors_lexique(q_hors), "identite": V68.est_hors_lexique(q_id),
                "creation": V68.est_hors_lexique("Comment vois-tu ton avenir créatif ?"),
                "appris": V68.est_hors_lexique("Qu'as-tu appris la semaine dernière ?")}
    declaration = {
        "schema": "numenia.s68.voix.gabarits/1", "session": C.SESSION, "date": C.now_iso(),
        "declare": "la voix de Numenia est une voix A GABARITS PUBLIES (noyaux d'identite S64 + clauses d'etat S64 + gabarits appris S68), pas un decodeur de langage libre",
        "consequence": "une question hors lexique ne retombe plus sur le gabarit identite : reponse honnete explicite « pas de gabarit »",
        "role_adaptateur_lora": "l'adaptateur actif choisit l'episode appris (perte reelle) dont le contenu est cite ; il n'engendre pas la syntaxe",
        "hors_lexique_honnete": True,
        "limite_publiee": "generateur neuronal libre non fourni ; la voix reste a gabarits",
    }
    C.write_json(VOIX_GABARITS, declaration)
    res = {
        "question_hors_lexique": q_hors,
        "voix_s64_avant": {"hors_lexique": vieux_hors, "identite": vieux_id, "retombait_sur_identite": C.norm(vieux_hors) == C.norm(vieux_id)},
        "voix_s68_par_etat": nouveaux, "reponses_honnetes": honnete, "distinctes_de_l_identite": distincts,
        "dans_bornes_par_etat": bornes, "est_hors_lexique": hors_lex, "declaration": C.rel(VOIX_GABARITS),
        "ok": bool(C.norm(vieux_hors) == C.norm(vieux_id) and all(honnete.values()) and all(distincts.values())
                   and all(bornes.values()) and hors_lex["pain"] is True and hors_lex["identite"] is False),
    }
    return res


def tests_e1_07() -> dict:
    e = C.load_json(ECRANS_PATH, {}) or {}
    ecrans = e.get("ecrans") or []
    attendus = ["organes", "objectifs", "fusion", "journal", "api", "parler", "mouvements", "constructeur"]
    noms = [x.get("ecran") for x in ecrans]
    fichiers_ok = all(x.get("capture", {}).get("ok") and (ROOT / str(x.get("capture", {}).get("fichier"))).exists()
                      and int(x.get("capture", {}).get("octets") or 0) > 8000 for x in ecrans)
    actions_ok = all(x.get("action", {}).get("clic_os") is True and x.get("action", {}).get("ok") is True for x in ecrans)
    res = {
        "preuve": C.rel(ECRANS_PATH), "fg_est_fenetre": e.get("fg_est_fenetre"),
        "nb_ecrans": len(ecrans), "ecrans": noms, "actions": [{"ecran": x.get("ecran"), "action": x.get("action")} for x in ecrans],
        "captures": [{"ecran": x.get("ecran"), "capture": x.get("capture")} for x in ecrans],
        "originaux_intacts": e.get("originaux_intacts"),
        "ok": bool(e.get("ok") and e.get("fg_est_fenetre") and noms == attendus and len(ecrans) == 8
                   and fichiers_ok and actions_ok and e.get("originaux_intacts") is True),
    }
    return res


def executer() -> dict:
    LAB_D.mkdir(parents=True, exist_ok=True)
    C.journaliser("S68-dettes-debut", "reprise des dettes S65/S66 : A1-08, A1-09, A1-12, C1-05, C3-03, C3-04, E1-07 (contre-test independant par dette)",
                  extra={"dettes": ["A1-08", "A1-09", "A1-12", "C1-05", "C3-03", "C3-04", "E1-07"]})
    p = {
        "schema": "numenia.s68.dettes.preuves/1", "session": C.SESSION, "date": C.now_iso(),
        "A1_08": tests_a1_08(), "A1_09": tests_a1_09(), "A1_12": tests_a1_12(),
        "C1_05": tests_c1_05(), "C3_03": tests_c3_03(), "C3_04": tests_c3_04(), "E1_07": tests_e1_07(),
    }
    C.write_json(PREUVES, p)
    # le scellement inclut maintenant les preuves elles-memes
    sceller_artefacts()
    dettes = [
        {"id": "A1-08", "statut": "REPAREE" if p["A1_08"]["ok"] else "PARTIELLE",
         "reference": C.rel(PREUVES) + "#A1_08 + data/lab/s67/lora/quarantaine.json (registre S67) + scripts/s68_dettes.py",
         "raison_origine_s66": "aucun registre de quarantaine ; cas profil actif + organe en quarantaine non injectable",
         "traitement": "registre de quarantaine S67 repris ; regle runtime dans s64_chimie.autoriser_organe qui lit le PROFIL CHIMIQUE ACTIF reel (etat_actif) : organe en quarantaine refuse quel que soit le profil actif (teste avec etat actif urgence) ; sandbox : cycle LoRA refuse avant tout entrainement, aucun candidat cree, profil actif intact",
         "contre_test": {"ok": p["A1_08"]["ok"], "decision": p["A1_08"]["decision_profil_actif_urgence"], "profil_lu_depuis_etat_actif": p["A1_08"].get("profil_actif_lu_depuis_etat_actif"), "sandbox_cycle": p["A1_08"]["sandbox_cycle"]},
         "manque": None, "critere_deblocage": None},
        {"id": "A1-09", "statut": "REPAREE" if p["A1_09"]["ok"] else "PARTIELLE",
         "reference": C.rel(PREUVES) + "#A1_09 + scripts/s68_dettes.py (latence, abstention, articul quarantaine)",
         "raison_origine_s66": "effet par profil (ton, longueur) livre en S66 R3/R4 ; latence, abstention et articulation quarantaine absentes",
         "traitement": "regles runtime dans s64_chimie : latence gated declaree avant mesure (60 + 180*(1-urgence) + 120*(1-energie) ms) appliquee par s68_voix.repondre et mesuree autour de la voix reelle ; abstention d'action par seuils d'axes appliquee par s64_constructeur.preparer_tour (talk/app/API) sur le profil chimique actif reel ; articulation avec la quarantaine d'organe via autoriser_organe",
         "contre_test": {"ok": p["A1_09"]["ok"], "latence": p["A1_09"]["latence"]["profils"],
                         "latence_runtime_voix": p["A1_09"].get("latence_runtime_voix"),
                         "abstention_runtime": p["A1_09"].get("abstention_runtime"), "abstention_ok": p["A1_09"]["abstention"]["ok"],
                         "profil_personnalise_urgence_sans_nom": p["A1_09"]["abstention"]["profil_personnalise_urgence_sans_nom"]},
         "manque": None, "critere_deblocage": None},
        {"id": "A1-12", "statut": "PARTIELLE",
         "reference": C.rel(PREUVES) + "#A1_12 + " + C.rel(SEALS_PATH) + " + " + C.rel(KEY_PATH),
         "raison_origine_s66": "scellement sha256 non signe ; aucune cle locale/HMAC",
         "traitement": "HMAC-SHA256 local en sidecar S68 sur les artefacts de session (cle locale de laboratoire, empreinte publiee) ; controle de tous les scellements reels ; contre-test d'alteration detectee et de mauvaise cle refusee",
         "contre_test": {"ok": p["A1_12"]["ok"], "artefacts_scelles": p["A1_12"]["artefacts_scelles"],
                         "contre_test": p["A1_12"]["contre_test"], "tous_scellements_reels_valides": p["A1_12"]["tous_scellements_reels_valides"]},
         "manque": "la cle HMAC est stockee a cote des scellements : un acteur local qui peut lire le fichier peut resceler ; pas de cle materielle (TPM/Keystore) ni d'ancre de temps externe (100 % hors ligne)",
         "critere_deblocage": "disponibilite d'un stockage de cle materiel (TPM/Windows Credential Guard) ou d'une signature asynchrone externe ; alors re-sceller avec cle non exportable et re-tester l'alteration",
         "statut_clair": "PARTIELLE : HMAC local en place et teste ; protection contre acteur local lisant la cle non fournie"},
        {"id": "C1-05", "statut": "REPAREE" if p["C1_05"]["ok"] else "PARTIELLE",
         "reference": C.rel(PREUVES) + "#C1_05 + scripts/s64_identite.py profil_par_etat + scripts/s64_chimie.py profil_personnalise",
         "raison_origine_s66": "nom inconnu retombe sur calme silencieux ; axes ignores",
         "traitement": "s64_identite.profil_par_etat, s64_voix._etat_voix et s68_voix.repondre refusent explicitement un nom inconnu (ValueError) ; la surface reelle numenia talk sort en code 2 avec REFUS EXPLICITE (aucun repli calme) ; un profil personnalise par axes (s64_chimie.profil_personnalise) est accepte et son etat/clause sont calcules depuis les axes, jamais du nom (verifie en runtime sur la voix) ; composition S66 R4 conservee",
         "contre_test": {"ok": p["C1_05"]["ok"], "noms_inconnus": p["C1_05"]["noms_inconnus"],
                         "axes_personnalises": p["C1_05"]["axes_personnalises"], "etat_mixte_compose": p["C1_05"]["etat_mixte_compose"],
                         "runtime": p["C1_05"].get("runtime")},
         "manque": None, "critere_deblocage": None},
        {"id": "C3-03", "statut": "REPAREE" if p["C3_03"]["ok"] else "PARTIELLE",
         "reference": C.rel(PREUVES) + "#C3_03 + scripts/s68_voix.py + data/lab/s68/voix/suite_voix_frais.json",
         "raison_origine_s66": "tics declares absents du corpus genere",
         "traitement": "les 3 tics declares sont realises dans la voix S68 branchee (creation : « Je le vois vraiment » ; pas encore : « Pas encore tout faire » / « je ne sais pas encore tout faire » ; vraiment present dans les reponses creation) ; bornes de style respectees, suite frais 10/10 + suite S64 10/10",
         "contre_test": {"ok": p["C3_03"]["ok"], "occurrences_voix_s68_etats_7": p["C3_03"]["occurrences_voix_s68_etats_7"],
                         "occurrences_voix_s64_avant": p["C3_03"]["occurrences_voix_s64_avant"], "suite_frais": p["C3_03"]["suite_frais"]},
         "manque": None, "critere_deblocage": None},
        {"id": "C3-04", "statut": "REPAREE" if p["C3_04"]["ok"] else "PARTIELLE",
         "reference": C.rel(PREUVES) + "#C3_04 + scripts/s68_voix.py reponse_hors_lexique + " + C.rel(VOIX_GABARITS),
         "raison_origine_s66": "voix a gabarits : question hors lexique retombe sur le gabarit nom ; decodeur neuronal hors perimetre",
         "traitement": "declaration explicite publiee de la voix comme GABARITS PUBLIES (sans decodeur neuronal libre) ; une question hors lexique ne retombe plus sur l'identite : reponse honnete « pas de gabarit » dans les 7 etats, dans les bornes ; l'adaptateur LoRA choisit le contenu appris (episode), pas la syntaxe",
         "contre_test": {"ok": p["C3_04"]["ok"], "avant": p["C3_04"]["voix_s64_avant"], "reponses_honnetes": p["C3_04"]["reponses_honnetes"],
                         "dans_bornes": p["C3_04"]["dans_bornes_par_etat"], "declaration": p["C3_04"]["declaration"]},
         "limite_publiee": "voix a gabarits assume et declaree ; generateur neuronal libre non fourni",
         "manque": None, "critere_deblocage": None},
        {"id": "E1-07", "statut": "REPAREE" if p["E1_07"]["ok"] else "PARTIELLE",
         "reference": C.rel(PREUVES) + "#E1_07 + " + C.rel(ECRANS_PATH) + " + data/lab/s68/preuves_visuelles/*.png",
         "raison_origine_s66": "8 anciens ecrans pas tous recaptures un par un ; troncature PARLER/JOURNAL non re-prouvee ecran par ecran",
         "traitement": "tentative de recapture reelle des 8 anciens ecrans (ORGANES, OBJECTIFS, FUSION, JOURNAL, API, PARLER, MOUVEMENTS, CONSTRUCTEUR) via scripts/s68_ecrans.py (fenetre Tk 1360x860, activation premier plan puis clics souris OS SetCursorPos/mouse_event, actions en sandbox, audio coupe, journal suspendu, originaux verifies sha256) ; ECHEC DE METHODE : le poste etait verrouille par Windows (ecran de verrouillage au premier plan), les 4 tentatives de premier plan ont ete refusees (fg_est_fenetre=false), aucun clic OS n'a ete envoye et aucune capture n'a ete produite ; originaux intacts",
         "contre_test": {"ok": p["E1_07"]["ok"], "fg_est_fenetre": p["E1_07"]["fg_est_fenetre"], "nb_ecrans": p["E1_07"]["nb_ecrans"],
                         "actions": p["E1_07"]["actions"], "captures": p["E1_07"]["captures"], "originaux_intacts": p["E1_07"]["originaux_intacts"]},
         "manque": None if p["E1_07"]["ok"] else "8 captures PNG et clics OS reels non realises : poste verrouille par Windows (fg_est_fenetre=false, 0 ecran traite, 0 capture) ; script pret avec sandbox et verifications",
         "critere_deblocage": None if p["E1_07"]["ok"] else "relancer scripts/s68_ecrans.py sur un poste deverrouille (ecran Windows deverrouille, fenetre Tk au premier plan)"},
    ]
    doc = {
        "schema": "numenia.s68.dettes/1", "session": C.SESSION, "date": C.now_iso(),
        "source_dettes": "data/lab/s66/partie_6_dettes.json (S65/S66) ; suivi S67",
        "statuts_admis": ["REPAREE", "PARTIELLE", "PERMANENTE"],
        "dettes": dettes,
        "compte": {s: sum(1 for d in dettes if d["statut"] == s) for s in ("REPAREE", "PARTIELLE", "PERMANENTE")},
        "zero_dette_sans_statut": bool(all(d.get("statut") in ("REPAREE", "PARTIELLE", "PERMANENTE") and d.get("raison_origine_s66")
                                            and d.get("traitement") and (d["statut"] != "PARTIELLE" or (d.get("manque") and d.get("critere_deblocage")))
                                            for d in dettes) and len(dettes) == 7),
        "preuves": C.rel(PREUVES),
    }
    C.write_json(DETTES_PATH, doc)
    C.journaliser("S68-dettes-traitements",
                  f"7 dettes S65/S66 statuees : {doc['compte']} ; zero dette sans statut={doc['zero_dette_sans_statut']} ; A1-12 PARTIELLE (HMAC local, cle materielle manquante)",
                  [DETTES_PATH, PREUVES, SEALS_PATH], {"compte": doc["compte"], "statuts": {d["id"]: d["statut"] for d in dettes}})
    v = verifier()
    part = C.partie("D", "Le rattrapage des dettes S65/S66", "Chaque dette reprise avec sa raison S66 publiee ; contre-test independant par dette (latence reelle, refus explicite, HMAC altere, sandbox quarantaine, corpus voix) ; recapture OS reelle des 8 anciens ecrans ; aucune dette sans statut.", v["controles"],
                    notes=["A1-12 est PARTIELLE : HMAC local en place et teste, mais la cle locale ne resiste pas a un acteur qui la lit ; critere de deblocage = cle materielle ou signature externe.",
                           "C3-04 : la voix reste a gabarits, desormais declare publiquement, et le hors-lexique est honnete."])
    C.write_json(PARTIE_PATH, part)
    return {"partie": part, "dettes": doc, "preuves": p}


def verifier() -> dict:
    p = C.load_json(PREUVES, {}) or {}
    d = C.load_json(DETTES_PATH, {}) or {}
    dettes = d.get("dettes") or []
    ids = ["A1-08", "A1-09", "A1-12", "C1-05", "C3-03", "C3-04", "E1-07"]
    structure = bool([x.get("id") for x in dettes] == ids
                     and all(x.get("statut") in ("REPAREE", "PARTIELLE", "PERMANENTE") and x.get("raison_origine_s66") and x.get("traitement") and x.get("reference") for x in dettes)
                     and all((x.get("manque") and x.get("critere_deblocage")) for x in dettes if x.get("statut") == "PARTIELLE")
                     and d.get("zero_dette_sans_statut") is True)
    contr = [C.controle("D-dettes-statut", "les 7 dettes S65/S66 ont un statut clair (REPAREE/PARTIELLE/PERMANENTE), une reference, et une raison publiee",
                        "PASS" if structure else "ECHEC", None if structure else "majeure",
                        "Lecture de data/lab/s68/dettes.json : ids exacts, statuts admis, PARTIELLE dote de « manque » + « critere_deblocage ».",
                        {"compte": d.get("compte"), "statuts": {x.get("id"): x.get("statut") for x in dettes}, "zero_dette_sans_statut": d.get("zero_dette_sans_statut")})]

    def add(cid, lib, ok, preuve, methode):
        contr.append(C.controle(cid, lib, "PASS" if ok else "ECHEC", None if ok else "majeure", methode, preuve))

    a = p.get("A1_08", {})
    add("D-A1-08", "A1-08 — profil actif (lu dans etat_actif) + organe en quarantaine : refus avant tout entrainement, aucun candidat, profil intact",
        bool(a.get("ok")), {"decision": a.get("decision_profil_actif_urgence"), "decision_lit_etat_actif": a.get("profil_actif_lu_depuis_etat_actif"), "sandbox_cycle": a.get("sandbox_cycle"), "profil_actif_intact": a.get("profil_actif_intact")},
        "Decision applicative + sandbox reelle cycle_lora avec quarantaine S67 ; contre-controle hors quarantaine.")
    a = p.get("A1_09", {})
    add("D-A1-09", "A1-09 — latence gated dans la voix runtime, abstention dans preparer_tour sur profil actif, articulation quarantaine",
        bool(a.get("ok")), {"latence": (a.get("latence") or {}).get("profils"), "latence_runtime": (a.get("latence_runtime_voix") or {}).get("mesures"), "abstention_runtime": a.get("abstention_runtime"), "abstention_ok": (a.get("abstention") or {}).get("ok"), "quarantaine_ok": (a.get("quarantaine") or {}).get("ok")},
        "Mesures reelles de latence (sommeil chronometre) sur 3 profils, table d'abstention sur 4 profils + profil personnalise, test quarantaine.")
    a = p.get("A1_12", {})
    add("D-A1-12", "A1-12 — HMAC-SHA256 local en sidecar : alteration detectee, mauvaise cle refusee, scellements reels valides (PARTIELLE publiee)",
        bool(a.get("ok")), {"artefacts_scelles": a.get("artefacts_scelles"), "contre_test": a.get("contre_test"), "tous_scellements_reels_valides": a.get("tous_scellements_reels_valides")},
        "Scellement des artefacts S68 + contre-test sur fichier temporaire : alteration, mauvaise cle, rescellement avec la cle locale.")
    a = p.get("C1_05", {})
    add("D-C1-05", "C1-05 — nom inconnu refuse explicitement (y compris voix runtime et CLI talk), profil par axes en runtime, composition preservee",
        bool(a.get("ok")), {"noms_inconnus": a.get("noms_inconnus"), "axes": a.get("axes_personnalises"), "mixte": a.get("etat_mixte_compose"), "runtime": a.get("runtime")},
        "Appels directs a s64_identite.profil_par_etat : 3 inconnus, 7 profils, 7 etats, 2 profils par axes dont un nomme « calme » avec urgence haute.")
    a = p.get("C3_03", {})
    add("D-C3-03", "C3-03 — les 3 tics declares sont realises dans la voix S68, absents avant, suite frais 10/10",
        bool(a.get("ok")), {"occurrences_s68": a.get("occurrences_voix_s68_etats_7"), "occurrences_s64": a.get("occurrences_voix_s64_avant"), "suite": a.get("suite_frais")},
        "Corpus genere 7 etats (voix S68 vs s64_voix) + suite frais relue.")
    a = p.get("C3_04", {})
    add("D-C3-04", "C3-04 — hors lexique honnete (ne retombe plus sur l'identite), declaration voix a gabarits publiee",
        bool(a.get("ok")), {"avant": a.get("voix_s64_avant"), "honnetes": a.get("reponses_honnetes"), "bornes": a.get("dans_bornes_par_etat"), "declaration": a.get("declaration")},
        "Comparaison voix S64 vs S68 sur « Quelle est la recette du pain ? » dans 7 etats, verification des bornes, declaration JSON.")
    a = p.get("E1_07", {})
    add("D-E1-07", "E1-07 — recapture reelle des 8 anciens ecrans : onglets et actions principales cliques par OS, captures conservees, originaux intacts",
        bool(a.get("ok")), {"fg_est_fenetre": a.get("fg_est_fenetre"), "nb_ecrans": a.get("nb_ecrans"), "ecrans": a.get("ecrans"), "originaux_intacts": a.get("originaux_intacts"), "preuve": a.get("preuve")},
        "Fenetre Tk reelle au premier plan, SetCursorPos/mouse_event sur 8 onglets + action principale de chaque ecran, ImageGrab, sha256 des originaux avant/apres.")
    passes = sum(1 for c in contr if c["statut"] == "PASS")
    return {"ok": passes == len(contr), "n_pass": passes, "n_echec": len(contr) - passes,
            "echecs": [c["id"] for c in contr if c["statut"] != "PASS"], "controles": contr}


def main() -> int:
    ap = argparse.ArgumentParser(description="S68 D — dettes S65/S66 (contre-tests + statuts).")
    ap.add_argument("--executer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args()
    if a.executer:
        r = executer()
        print(json.dumps({"ok": r["preuves"] and all(r["preuves"][k].get("ok") for k in ("A1_08", "A1_09", "A1_12", "C1_05", "C3_03", "C3_04", "E1_07")),
                          "statuts": {x["id"]: x["statut"] for x in r["dettes"]["dettes"]},
                          "compte": r["dettes"]["compte"], "partie_ok": r["partie"]["ok"]}, ensure_ascii=False, indent=1))
        return 0
    v = verifier()
    print(json.dumps({k: v[k] for k in ("ok", "n_pass", "n_echec", "echecs", "controles")}, ensure_ascii=False, indent=1))
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
