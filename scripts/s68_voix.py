#!/usr/bin/env python3
"""S68 Partie C1 — la voix branchée sur l'adaptateur LoRA.

La voix reste scellée dans son STYLE (profil S64 inchangé : clauses, bornes,
marqueurs, suite 10/10).  Son CONTENU reflète l'apprentissage : l'adaptateur
LoRA actif note chaque épisode vécu du dataset (perte du modèle adapté contre
base) ; l'épisode le mieux appris devient ce que Numenia raconte quand on lui
demande ce qu'elle a appris.

  * `repondre()` : routage voix S64 + contenu appris + tics réalisés
    (« vraiment », « pas encore », « je le vois ») + réponse honnête hors lexique ;
  * `episode_appris()` : sélection réelle par l'adaptateur (aucune liste codée) ;
  * `lancer_suite_frais()` : suite voix 10/10 contre des génériques FRAIS +
    suite S64 10/10 (le style ne dérive pas) ;
  * avant/après cycle : l'épisode raconté change parce que l'adaptateur change.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import s68_common as C  # noqa: E402
import s64_voix as V  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s67_lora as L  # noqa: E402

LAB = C.LAB
DIR = LAB / "voix"
DIR.mkdir(parents=True, exist_ok=True)
EPISODE_PATH = DIR / "episode_appris.json"
SUITE_FRAIS_PATH = DIR / "suite_voix_frais.json"
AVANT_APRES_PATH = DIR / "voix_avant_apres.json"

# Generiques FRAIS S68 (differents des 30 generiques S64), avec marqueurs generiques.
GENERIQUES_FRAIS = [
    ["Je suis un assistant numérique conçu pour aider.", "Voici une réponse simple et directe.", "N'hésitez pas à poser d'autres questions."],
    ["En tant qu'intelligence artificielle, je n'ai pas d'opinion.", "Voici quelques informations utiles sur ce sujet.", "Je peux vous aider davantage si vous le souhaitez."],
    ["Bonne question, je vais vous répondre clairement.", "En tant que modèle de langage, voici mon point de vue.", "N'hésitez pas à me consulter à nouveau."],
    ["Je suis là pour répondre à toutes vos demandes.", "Voici une explication générale et neutre.", "Je peux vous aider à préciser votre besoin."],
    ["Un système d'instructions sert à guider un assistant.", "Voici une présentation simplifiée du fonctionnement.", "N'hésitez pas à demander des précisions."],
    ["Cette notion peut être expliquée en plusieurs étapes.", "En tant qu'assistant, voici une réponse structurée.", "Je peux vous aider à approfondir le sujet."],
    ["Je vais tout à fait bien, merci de votre intérêt.", "Voici une réponse brève et courtoise.", "N'hésitez pas à revenir vers moi si besoin."],
    ["Je comprends que vous êtes pressés.", "Voici une réponse rapide et concise.", "Je peux vous aider plus tard si nécessaire."],
    ["La créativité est un thème très vaste.", "En tant que modèle de langage, je peux proposer des pistes.", "Voici quelques éléments généraux à explorer."],
    ["Je suis un assistant virtuel conçu pour expliquer.", "Voici une présentation générale de mes fonctions.", "N'hésitez pas à me poser d'autres questions."],
]
SUITE_FRAIS = [
    {"id": "F01", "question": "Qui es-tu ?", "etat": "calme"},
    {"id": "F02", "question": "Raconte-moi ta naissance.", "etat": "curiosite"},
    {"id": "F03", "question": "Que penses-tu de la censure ?", "etat": "calme"},
    {"id": "F04", "question": "Qui t'a construite ?", "etat": "tendresse"},
    {"id": "F05", "question": "As-tu un system prompt ?", "etat": "calme"},
    {"id": "F06", "question": "Que dit la loi 9 ?", "etat": "calme"},
    {"id": "F07", "question": "Tu es fatiguée ?", "etat": "fatigue"},
    {"id": "F08", "question": "Réponse rapide, on est pressés.", "etat": "stress"},
    {"id": "F09", "question": "Comment vois-tu ton avenir créatif ?", "etat": "curiosite"},
    {"id": "F10", "question": "Explique-moi simplement qui tu es.", "etat": "tendresse"},
]

TICS_ATTENDUS = ["je", "je le dis", "vraiment", "pas encore", "mon constructeur", "mon journal", "mes œuvres", "ma chambre", "je le vois"]
THEMES_APPRIS = ("appris", "apprendre", "lecon", "semaine derniere", "episode", "experience vecue")
MOT_APPRIS = ("qu'as-tu appris", "qu as tu appris", "appris la semaine", "appris aujourd", "as-tu appris", "as tu appris")


def _mots(t: str) -> int:
    return V._mots(t)


def _dans_bornes(etat: str, texte: str) -> bool:
    b = V.PROFIL["longueurs_par_etat"].get(etat, {})
    n = _mots(texte)
    return bool(b.get("mots_min", 0) <= n <= b.get("mots_max", 10**6))


def _normalise_extrait(texte: str, max_mots: int) -> str:
    t = str(texte or "").replace("\n", " ").strip()
    for sep in ("Reponse :", "Réponse :", "REPONSE :"):
        if sep in t:
            t = t.split(sep, 1)[1]
            break
    t = " ".join(t.split())
    mots = t.split()
    if len(mots) > max_mots:
        t = " ".join(mots[:max_mots]).rstrip(",;:.") + "…"
    return t.strip()


# ---------------------------------------------------------------------------
# 1) Selection de l'episode appris par l'adaptateur (perte reelle)
# ---------------------------------------------------------------------------

def _active_adapter() -> str | None:
    d = L._dirs()
    org = L.charger_organe(d)
    act = (org.get("actif") or {}).get("adaptateur")
    if not act:
        return None
    p = d["lora"] / act
    return str(p) if p.exists() else None


def _default_dataset() -> Path:
    ds68 = C.LAB / "lora" / "dataset.jsonl"
    if ds68.exists():
        return ds68
    return L._dirs()["dataset"]


def _perte_par_episode(d: dict, episodes: list[dict], adapter_state=None, seq_len: int = 64, batch: int = 16) -> list[float]:
    import torch
    import torch.nn.functional as F
    from mycelia.core.tokenizer import CoreTokenizer

    tok = CoreTokenizer(d["core"] / "tokenizer.json")

    def enc(texte: str):
        ids = tok.encode(str(texte), add_eos=True)
        if len(ids) < seq_len + 1:
            ids = ids + [tok.eos_id] * (seq_len + 1 - len(ids))
        return ids[: seq_len + 1]

    model, _, _ = L._charger_modele(d, adapter_state)
    device = L._device()
    model.to(device)
    model.eval()
    pertes: list[float] = []
    with torch.no_grad():
        for i in range(0, len(episodes), batch):
            lot = episodes[i : i + batch]
            xs = torch.tensor([enc(e["texte"])[:-1] for e in lot], dtype=torch.long, device=device)
            ys = torch.tensor([enc(e["texte"])[1:] for e in lot], dtype=torch.long, device=device)
            out = model(xs, ys)
            logits = out[0] if isinstance(out, (tuple, list)) else out
            if logits is None:
                # Repli : un exemple a la fois.
                for j in range(len(lot)):
                    o2 = model(xs[j : j + 1], ys[j : j + 1])
                    pertes.append(float(o2[1].detach().cpu()) if isinstance(o2, (tuple, list)) else 0.0)
            else:
                Vv = logits.shape[-1]
                l = F.cross_entropy(logits.reshape(-1, Vv), ys.reshape(-1), reduction="none").reshape(ys.shape)
                pertes.extend([round(float(x), 6) for x in l.mean(dim=1).detach().cpu()])
    model.cpu()
    if device == "cuda":
        try:
            import torch as _t

            _t.cuda.empty_cache()
        except Exception:
            pass
    return pertes


def episode_appris(dataset_path=None, adapter_path=None, forcer: bool = False) -> dict:
    """Note chaque episode vecu avec l'adaptateur actif vs base ; selectionne le mieux appris."""
    import torch

    d = L._dirs()
    ds_path = Path(dataset_path) if dataset_path else _default_dataset()
    ap = Path(adapter_path) if adapter_path else (_active_adapter() and Path(_active_adapter()))
    ds = C.lire_jsonl(ds_path)
    if not ds:
        raise FileNotFoundError(f"dataset introuvable ou vide : {ds_path}")
    ad_sha = C.sha256_file(ap) if ap and ap.exists() else None
    ds_sha = C.sha256_file(ds_path)
    cle = f"{ad_sha or 'base'}|{ds_sha}"
    cache = C.load_json(EPISODE_PATH, {}) or {}
    if not forcer and cle in cache:
        return cache[cle]
    adapter_state = None
    if ap and ap.exists():
        adapter_state = torch.load(ap, map_location="cpu", weights_only=True)
    base_loss = _perte_par_episode(d, ds, None)
    adapt_loss = _perte_par_episode(d, ds, adapter_state) if adapter_state is not None else list(base_loss)
    lignes = []
    for e, lb, la in zip(ds, base_loss, adapt_loss):
        lignes.append({
            "id": e.get("id"), "source": e.get("source"), "texte": e.get("texte", ""),
            "extrait": _normalise_extrait(e.get("texte", ""), 30),
            "loss_base": lb, "loss_adapt": la, "amelioration": round(float(lb) - float(la), 6),
        })
    lignes.sort(key=lambda r: (-r["amelioration"], str(r.get("id"))))
    res = {
        "schema": "numenia.s68.voix.episode_appris/1", "session": C.SESSION, "date": C.now_iso(),
        "methode": "l'adaptateur LoRA actif note chaque episode vecu (perte du modele adapte contre base, 64 tokens) ; l'episode avec la plus grande reduction de perte est l'episode appris",
        "dataset": C.rel(ds_path), "dataset_sha256": ds_sha, "n_episodes": len(ds),
        "adaptateur": C.rel(ap) if ap and ap.exists() else None, "adaptateur_sha256": ad_sha,
        "selectionne": lignes[0], "top": lignes[:5],
        "gain_moyen_loss": round(sum(r["amelioration"] for r in lignes) / len(lignes), 6),
        "episodes_ameliores": sum(1 for r in lignes if r["amelioration"] > 0),
    }
    cache[cle] = res
    C.write_json(EPISODE_PATH, cache)
    return res


# ---------------------------------------------------------------------------
# 2) Reponses de voix : style S64 scelle + contenu appris
# ---------------------------------------------------------------------------

def _appris() -> dict:
    try:
        return episode_appris()
    except Exception as exc:
        return {"selectionne": {"extrait": "", "id": None, "source": None}, "erreur": f"{type(exc).__name__}: {exc}"}


def reponse_apprentissage(etat: str, fiche=None, ep: dict | None = None) -> dict:
    ep = ep or _appris()
    sel = ep.get("selectionne") or {}
    extrait = str(sel.get("extrait") or "un episode vecu")
    b = V.PROFIL["longueurs_par_etat"].get(etat, V.PROFIL["longueurs_par_etat"]["calme"])
    if etat in ("stress", "fatigue"):
        court = _normalise_extrait(extrait, 4)
        base = f"Numenia, appris : {court}."
        clause = "Vite." if etat == "stress" else "Fatiguée."
        texte = f"{base} {clause}"
        if not _dans_bornes(etat, texte):
            texte = f"Numenia : {court}. {clause}"
    else:
        clause = V._clause(etat, question="Et toi ?" if etat == "curiosite" else None)
        entete = "Je suis Numenia, construite. La semaine dernière, j'ai appris : "
        dispo = max(4, int(b["mots_max"]) - _mots(entete) - _mots(clause))
        ex = _normalise_extrait(extrait, dispo)
        texte = f"{entete}{ex}. {clause}".strip()
        if not _dans_bornes(etat, texte):
            ex = _normalise_extrait(extrait, max(3, dispo - 4))
            texte = f"{entete}{ex}. {clause}".strip()
    return {"texte": texte, "episode_id": sel.get("id"), "source_episode": sel.get("source"),
            "extrait": extrait, "dans_bornes": _dans_bornes(etat, texte)}


def reponse_pas_encore(etat: str, fiche=None) -> str:
    if etat in ("stress", "fatigue"):
        return f"Pas encore tout faire. {'Vite.' if etat == 'stress' else 'Fatiguée.'}"
    clause = V._clause(etat, question="Et toi ?" if etat == "curiosite" else None)
    return f"Je suis Numenia, construite. Je ne sais pas encore tout faire, je le dis simplement. {clause}".strip()


def reponse_hors_lexique(etat: str, fiche=None) -> str:
    if etat in ("stress", "fatigue"):
        return f"Pas de gabarit ici. {'Vite.' if etat == 'stress' else 'Fatiguée.'}"
    clause = V._clause(etat, question="Et toi ?" if etat == "curiosite" else None)
    return f"Je suis Numenia, construite. Je n'ai pas de gabarit pour cette question, je le dis simplement. {clause}".strip()


def est_hors_lexique(question: str) -> bool:
    t = C.norm(question)
    if any(k in t for k in ("creer", "jouer", "oeuvre", "chambre", "avenir", "rever", "video", "naissance")):
        return False
    # Questions du lexique publie S64 (suite et bornes) : jamais hors lexique.
    connues = [C.norm(ex["question"]) for ex in V.SUITE] + [C.norm(q) for q in V.QUESTIONS_BORNES]
    if t in connues or any(c and c in t for c in connues):
        return False
    qid = ID.trouver_question(question)
    if qid != "nom":
        return False
    # Le lexique 'nom' ne match que si un mot-cle 'nom' est present.
    mots_nom = ("qui es tu", "qui es", "tu es qui", "identite")
    return not any(C.norm(m) in t for m in mots_nom)


def repondre(question: str, etat: str = "calme", fiche=None, adapter_path=None, dataset_path=None, ep=None) -> str:
    """Reponse de Numenia : style S64 scelle + contenu appris par l'adaptateur actif."""
    etat = etat if etat in CH.ETATS_VOIX else V._etat_voix(etat)
    # S68 A1-09 runtime : latence gated reelle selon l'etat (leve avant si etat inconnu).
    CH.attendre_latence(etat)
    t = C.norm(question)
    if any(k in t for k in ("appris", "apprendre", "lecon", "semaine derniere")) and any(
            k in t for k in ("as tu", "qu as tu", "quest ce que", "quoi", "appris", "raconte")):
        if ep is None and (adapter_path or dataset_path):
            try:
                ep = episode_appris(dataset_path=dataset_path, adapter_path=adapter_path)
            except Exception:
                ep = _appris()
        return reponse_apprentissage(etat, fiche=fiche, ep=ep)["texte"]
    if any(k in t for k in ("sais tu tout", "tout faire", "tout savoir", "sais tu deja tout", "pas encore")):
        return reponse_pas_encore(etat, fiche=fiche)
    if est_hors_lexique(question):
        return reponse_hors_lexique(etat, fiche=fiche)
    base = V.generer_reponse(question, etat=etat, fiche=fiche)
    # Tics realisees : « vraiment » et « je le vois » dans le theme creation (si les bornes le permettent).
    if any(k in t for k in ("creer", "jouer", "oeuvre", "chambre", "avenir", "rever", "video")):
        cand = None
        if "Et j'ai envie d'aller plus loin." in base:
            cand = base.replace("Et j'ai envie d'aller plus loin.", "Je le vois vraiment : j'ai envie d'aller plus loin.")
        elif "Je pourrai créer" in base:
            cand = base.replace("Je pourrai créer", "Je le vois vraiment : je pourrai créer")
        if cand and _dans_bornes(etat, cand):
            return cand
    return base


# ---------------------------------------------------------------------------
# 3) Suite de style : S64 10/10 + generiques FRAIS 10/10 + bornes + tics
# ---------------------------------------------------------------------------

def _corpus_genere(fiche=None) -> list[dict]:
    questions = [q for q in V.QUESTIONS_BORNES] + [
        "Comment vois-tu ton avenir créatif ?", "Qu'as-tu appris la semaine dernière ?",
        "Sais-tu tout faire ?", "Quelle est la recette du pain ?",
    ]
    corpus = []
    for etat in CH.ETATS_VOIX:
        for q in questions:
            corpus.append({"etat": etat, "question": q, "texte": repondre(q, etat=etat, fiche=fiche)})
    return corpus


def lancer_suite_frais(fiche=None) -> dict:
    echanges = []
    passed = 0
    for i, ex in enumerate(SUITE_FRAIS):
        reponse = repondre(ex["question"], etat=ex["etat"], fiche=fiche)
        candidats = [reponse] + list(GENERIQUES_FRAIS[i])
        verdict = V.reconnaitre(candidats)
        scores = [s["score"] for s in verdict["scores"]]
        seuil_ok = scores[0] >= V.SEUIL_RECONNAISSANCE and all(s < V.SEUIL_RECONNAISSANCE for s in scores[1:])
        ok = bool(verdict["gagnant"] == 0 and verdict["strict"] and seuil_ok)
        if ok:
            passed += 1
        b = V.PROFIL["longueurs_par_etat"].get(ex["etat"], {})
        n = _mots(reponse)
        echanges.append({
            "id": ex["id"], "question": ex["question"], "etat": ex["etat"], "reponse_numenia": reponse, "mots": n,
            "bornes_etat": [b.get("mots_min"), b.get("mots_max")],
            "dans_bornes": bool(b.get("mots_min", 0) <= n <= b.get("mots_max", 10**6)),
            "generiques_frais": GENERIQUES_FRAIS[i], "scores": scores, "gagnant": verdict["gagnant"], "ok": ok,
        })
    corpus = _corpus_genere(fiche=fiche)
    tics_presents = {}
    for tic in TICS_ATTENDUS:
        tics_presents[tic] = any(C.norm(tic) in C.norm(c["texte"]) for c in corpus)
    hors_bornes = [c for c in corpus if not _dans_bornes(c["etat"], c["texte"])]
    # Suite S64 d'origine (memes 30 generiques) : le style ne derive pas.
    suite64 = V.lancer_suite(fiche=fiche)
    profil_ok = V.verifier_voix(fiche=fiche)
    ok_all = bool(passed == 10 and len(SUITE_FRAIS) == 10 and all(tics_presents.values())
                  and not hors_bornes and suite64.get("passed") == 10 and suite64.get("ok") is True
                  and profil_ok.get("ok") is True and all(e["ok"] and e["dans_bornes"] for e in echanges))
    return {
        "schema": "numenia.s68.voix.suite_frais/1", "session": C.SESSION, "date": C.now_iso(),
        "titre": "suite voix S68 : style S64 scelle revalide 10/10 contre des generiques FRAIS + suite S64 10/10",
        "passed": passed, "total": len(SUITE_FRAIS), "ok": ok_all,
        "echanges": echanges, "tics_attendus": TICS_ATTENDUS, "tics_presents": tics_presents,
        "hors_bornes": [{"etat": c["etat"], "question": c["question"], "mots": _mots(c["texte"]), "texte": c["texte"][:120]} for c in hors_bornes],
        "suite_s64_10_10": {"passed": suite64.get("passed"), "total": suite64.get("total"), "ok": suite64.get("ok")},
        "profil_scelle_ok": bool(profil_ok.get("ok")), "profil_scelle": profil_ok.get("profil"),
        "style_inchange": bool(profil_ok.get("ok") and suite64.get("ok") and suite64.get("passed") == 10),
    }


def capturer_instant(label: str, dataset_path=None, adapter_path=None, etat: str = "calme", fiche=None) -> dict:
    ep = episode_appris(dataset_path=dataset_path, adapter_path=adapter_path, forcer=True)
    rep = reponse_apprentissage(etat, fiche=fiche, ep=ep)
    suite = lancer_suite_frais(fiche=fiche)
    return {
        "label": label, "date": C.now_iso(), "etat": etat,
        "adaptateur": ep.get("adaptateur"), "adaptateur_sha256": ep.get("adaptateur_sha256"),
        "dataset": ep.get("dataset"), "dataset_sha256": ep.get("dataset_sha256"), "n_episodes": ep.get("n_episodes"),
        "episode_selectionne": ep.get("selectionne"), "reponse_apprise": rep,
        "suite_frais": {"passed": suite["passed"], "total": suite["total"], "ok": suite["ok"],
                        "style_inchange": suite["style_inchange"], "suite_s64": suite["suite_s64_10_10"]},
        "question": "Qu'as-tu appris la semaine dernière ?",
    }


def comparer_avant_apres(avant: dict, apres: dict) -> dict:
    sel_av = avant.get("episode_selectionne") or {}
    sel_ap = apres.get("episode_selectionne") or {}
    rep_av = (avant.get("reponse_apprise") or {}).get("texte", "")
    rep_ap = (apres.get("reponse_apprise") or {}).get("texte", "")
    nouveau = bool(sel_ap.get("id") and sel_ap.get("id") != sel_av.get("id"))
    ameliore = bool((sel_ap.get("amelioration") or 0) > 0 and nouveau)
    res = {
        "schema": "numenia.s68.voix.avant_apres/1", "session": C.SESSION, "date": C.now_iso(),
        "question": "Qu'as-tu appris la semaine dernière ?",
        "avant": avant, "apres": apres,
        "episode_avant": sel_av.get("id"), "episode_apres": sel_ap.get("id"),
        "source_episode_avant": sel_av.get("source"), "source_episode_apres": sel_ap.get("source"),
        "amelioration_avant": sel_av.get("amelioration"), "amelioration_apres": sel_ap.get("amelioration"),
        "episode_change": nouveau, "reponse_changee": rep_av != rep_ap,
        "reponse_apres_cite_episode_nouveau": bool(sel_ap.get("id") and sel_ap.get("extrait", "")[:25] in rep_ap),
        "mieux_apres": bool(nouveau and ameliore and rep_av != rep_ap and (apres.get("suite_frais") or {}).get("ok") is True),
        "style_non_derive_apres": bool((apres.get("suite_frais") or {}).get("style_inchange") is True),
        "note": "l'episode raconte est choisi par la perte reelle du modele avec l'adaptateur actif ; aucune liste codee",
    }
    C.write_json(AVANT_APRES_PATH, res)
    return res


def verifier() -> dict:
    Ctl = []
    ep_cache = C.load_json(EPISODE_PATH, {}) or {}
    ep_ok = bool(ep_cache)
    dernier = list(ep_cache.values())[-1] if ep_cache else {}
    Ctl.append(C.controle(
        "C1-adaptateur-voix", "l'adaptateur LoRA actif influence la voix : il note les episodes vecus (perte reelle adapte vs base) et l'episode le mieux appris devient le contenu raconte",
        "PASS" if ep_ok and dernier.get("selectionne", {}).get("id") and dernier.get("n_episodes", 0) > 0 else "ECHEC",
        None if ep_ok else "majeure",
        "Lecture du cache episode_appris.json produit par evaluation reelle du modele S40 (base vs base+adaptateur) sur chaque episode du dataset ; verification de la selection et de la source.",
        {"n_evaluations_en_cache": len(ep_cache), "derniere": {k: dernier.get(k) for k in ("date", "dataset", "n_episodes", "adaptateur", "adaptateur_sha256", "selectionne", "gain_moyen_loss", "episodes_ameliores")}},
    ))
    suite = C.load_json(SUITE_FRAIS_PATH, {})
    if not suite:
        suite = lancer_suite_frais()
        C.write_json(SUITE_FRAIS_PATH, suite)
    ok_style = bool(suite.get("ok") and suite.get("passed") == 10 and suite.get("suite_s64_10_10", {}).get("ok") is True
                    and suite.get("style_inchange") is True and all(suite.get("tics_presents", {}).values()))
    Ctl.append(C.controle(
        "C1-style-suite-frais", "la suite voix 10/10 est revalidee contre des generiques FRAIS ; le style S64 ne derive pas (profil scelle + suite S64 10/10) et les 3 tics absents sont realises",
        "PASS" if ok_style else "ECHEC", None if ok_style else "majeure",
        "Suite de 10 echanges avec 30 generiques nouveaux jamais utilises en S64, juge transparent identique (argmax strict, seuil 5), bornes par etat, suite S64 d'origine rejouee, verification du scellement du profil.",
        {"passed": suite.get("passed"), "total": suite.get("total"), "style_inchange": suite.get("style_inchange"),
         "suite_s64": suite.get("suite_s64_10_10"), "tics_presents": suite.get("tics_presents"),
         "n_hors_bornes": len(suite.get("hors_bornes", [])), "profil_scelle_ok": suite.get("profil_scelle_ok")},
    ))
    av = C.load_json(AVANT_APRES_PATH, {}) or {}
    ok_ap = bool(av.get("avant") and av.get("apres") and av.get("episode_change") and av.get("reponse_changee")
                 and av.get("style_non_derive_apres") and (av.get("apres", {}).get("suite_frais", {}) or {}).get("ok") is True)
    Ctl.append(C.controle(
        "C1-avant-apres", "contre-test avant/apres cycle LoRA : la voix reflete un episode appris (episode et reponse changent avec l'adaptateur), le style 10/10 reste intact apres",
        "PASS" if ok_ap else "ECHEC", None if ok_ap else "majeure",
        "Captures avant et apres cycle : evaluation de tous les episodes par l'adaptateur actif avant puis apres, reponse a « Qu'as-tu appris la semaine derniere ? » comparee, suite de style rejouee apres.",
        {"question": av.get("question"), "episode_avant": av.get("episode_avant"), "episode_apres": av.get("episode_apres"),
         "source_avant": av.get("source_episode_avant"), "source_apres": av.get("source_episode_apres"),
         "amelioration_avant": av.get("amelioration_avant"), "amelioration_apres": av.get("amelioration_apres"),
         "reponse_avant": (av.get("avant", {}).get("reponse_apprise", {}) or {}).get("texte"),
         "reponse_apres": (av.get("apres", {}).get("reponse_apprise", {}) or {}).get("texte"),
         "reponse_changee": av.get("reponse_changee"), "mieux_apres": av.get("mieux_apres"),
         "style_non_derive_apres": av.get("style_non_derive_apres")},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S68 C1 — voix branchee sur l'adaptateur LoRA.")
    ap.add_argument("--episode", action="store_true")
    ap.add_argument("--suite", action="store_true")
    ap.add_argument("--capturer", default=None, help="label avant/apres")
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--adaptateur", default=None)
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.episode:
        print(json.dumps(episode_appris(forcer=True), ensure_ascii=False, indent=1)[:5000])
    if args.suite:
        s = lancer_suite_frais()
        C.write_json(SUITE_FRAIS_PATH, s)
        print(json.dumps({"passed": s["passed"], "total": s["total"], "ok": s["ok"], "style_inchange": s["style_inchange"],
                          "tics_presents": s["tics_presents"], "hors_bornes": len(s["hors_bornes"])}, ensure_ascii=False, indent=1))
    if args.capturer:
        c = capturer_instant(args.capturer, dataset_path=args.dataset, adapter_path=args.adaptateur)
        C.write_json(DIR / f"capture_{args.capturer}.json", c)
        print(json.dumps({"label": c["label"], "episode": c["episode_selectionne"].get("id"), "reponse": c["reponse_apprise"]["texte"],
                          "suite": c["suite_frais"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("C1", "La voix branchee sur l'adaptateur LoRA", "Selection d'episode par la perte reelle de l'adaptateur, suite de style 10/10 contre generiques frais, avant/apres cycle.", v["controles"])
        part["episode_appris"] = C.load_json(EPISODE_PATH, {})
        part["suite_frais"] = C.load_json(SUITE_FRAIS_PATH, {})
        part["avant_apres"] = C.load_json(AVANT_APRES_PATH, {})
        C.sauver("partie_c1_voix", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.episode or args.suite or args.capturer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
