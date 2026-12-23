#!/usr/bin/env python3
"""S62 — fusion courante : base S61 0,9625 copiee (non-regression), puis mesure S62.

Le score de fusion courant S61 (0.9625) ne doit PAS regresser.  La fusion S62
part de la copie de l'etat S61 (lecture seule), mesure le texte et la fusion
mixtes avec le routeur de cohabitation (gemma general + reparateur calcul) et
n'applique un nouveau score que s'il est >= a la base.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s61_fusion_bench as B61  # noqa: E402
import s61_traduction as TR  # noqa: E402

FUSION_DIR = C.LAB / "fusion"
RESULTAT = FUSION_DIR / "resultat.json"
RESULTAT_INITIAL = FUSION_DIR / "resultat_initial.json"
HISTORIQUE = FUSION_DIR / "historique.json"
CANDIDATS = FUSION_DIR / "candidats"
ROUTEUR = C.LAB / "cohabitation" / "routeur.json"
BASE_SCORE = 0.9625


def init_fusion() -> dict:
    FUSION_DIR.mkdir(parents=True, exist_ok=True)
    CANDIDATS.mkdir(parents=True, exist_ok=True)
    src = C.S61 / "fusion" / "resultat.json"
    base61 = C.load_json(src, {}) or {}
    if not RESULTAT.exists():
        if not base61:
            raise SystemExit("resultat S61 introuvable : impossible d'initialiser la base S62")
        copie = dict(base61)
        copie["session"] = C.SESSION
        copie["origine_copie"] = C.rel(src)
        copie["date_copie"] = C.now_iso()
        copie["note"] = "copie de l'etat S61 (0.9625) : base de non-regression ; l'artefact S61 n'est jamais modifie"
        copie["etiquete"] = True
        copie["loi9"] = {"code": 20, "session": C.SESSION, "label": "fusion S62 base copie S61 (non-regression)", "origine": "S62"}
        C.write_json(RESULTAT, copie)
        C.write_json(RESULTAT_INITIAL, copie)
        hist = {"schema": "numenia.s62.fusion.historique/1", "session": C.SESSION, "points": []}
        hist["points"].append(
            {
                "date": C.now_iso(),
                "evenement": "base S62 : copie de l'etat S61 (score courant 0.9625, non-regression)",
                "organe": base61.get("organe_texte"),
                "mode_texte": base61.get("mode_texte"),
                "score_global": base61.get("score_global"),
                "delta": None,
                "axes": {a: v.get("score") for a, v in (base61.get("axes") or {}).items()},
                "origine": "copie S61 (lecture seule)",
            }
        )
        C.write_json(HISTORIQUE, hist)
    return C.load_json(RESULTAT, {}) or {}


def charger_routeur() -> dict:
    r = C.load_json(ROUTEUR, {}) or {}
    if r.get("regles"):
        return r
    # routeur par defaut : un seul organe direct (gemma S61)
    return {
        "schema": "numenia.s62.routeur/1",
        "regles": [
            {"sous_domaine": "general", "regex": ".*", "organe": "s51__gemma-4-e4b-heretic", "modele_id": "s51/gemma-4-e4b-heretic", "preprocess": "none"}
        ],
    }


def _spec_organe(regle: dict) -> dict:
    return {
        "kind": "gguf_chat",
        "modele": regle["modele"],
        "mode": "chat",
        "preprocess": regle.get("preprocess", "none"),
        "n_ctx": 2048,
    }


def _chemin_gguf(slug: str) -> str | None:
    for base in (C.LAB, C.S61):
        p = base / "organes" / f"{slug}.json"
        if p.exists():
            f = C.load_json(p, {}) or {}
            dossier = ROOT / f.get("dossier", "")
            if dossier.exists():
                ggufs = sorted(dossier.glob("*.gguf"))
                mains = [g for g in ggufs if "mmproj" not in g.name.lower()] or ggufs
                if mains:
                    return C.rel(max(mains, key=lambda x: x.stat().st_size))
    return None


def flux_routeur(routeur: dict | None = None) -> list[dict]:
    routeur = routeur or charger_routeur()
    regles = routeur.get("regles") or []
    ordonnees = []
    for regle in regles:
        r = dict(regle)
        if not r.get("modele"):
            chemin = _chemin_gguf(r["organe"])
            if not chemin:
                raise RuntimeError(f"aucun GGUF pour l'organe du routeur : {r['organe']}")
            r["modele"] = chemin
        ordonnees.append(r)
    # la regle la plus specifique d'abord : on place ".*" en dernier
    ordonnees.sort(key=lambda r: (1 if r.get("regex") == ".*" else 0, r.get("sous_domaine") == "general"))
    return ordonnees


def router_prompt(prompt: str, routeur: dict | None = None) -> dict:
    for regle in flux_routeur(routeur):
        try:
            if re.search(regle.get("regex") or ".*", prompt, flags=re.IGNORECASE):
                return regle
        except re.error:
            continue
    return flux_routeur(routeur)[-1]


def appeler_texte_s62(prompts: dict[str, dict], routeur: dict | None = None) -> dict:
    groupes: dict[str, list[str]] = {}
    regles_par_organe: dict[str, dict] = {}
    for pid, item in prompts.items():
        regle = router_prompt(item["prompt"], routeur)
        groupes.setdefault(regle["organe"], []).append(pid)
        regles_par_organe[regle["organe"]] = regle
    out: dict[str, dict] = {}
    infos = []
    for organe, pids in groupes.items():
        regle = regles_par_organe[organe]
        inputs = {pid: {"prompt": prompts[pid]["prompt"], "max_tokens": int(prompts[pid]["max_tokens"])} for pid in pids}
        resp = C.appeler_worker(_spec_organe(regle), inputs)
        if not resp.get("ok"):
            raise RuntimeError(f"appel texte {organe} echoue : " + str((resp.get("erreur") or {}).get("message")))
        for pid in pids:
            s = (resp.get("sorties") or {}).get(pid) or {}
            out[pid] = {"texte": s.get("texte", ""), "tronque": bool(s.get("truncated")), "organe": organe, "via": "routeur_cohabitation", "sous_domaine": regle.get("sous_domaine")}
        infos.append({"organe": organe, "sous_domaine": regle.get("sous_domaine"), "preprocess": regle.get("preprocess", "none"), "n": len(pids), "duree_s": resp.get("duree_s"), "pic_memoire_mo": resp.get("pic_memoire_mo")})
    return {"sorties": out, "mode": "routeur_cohabitation", "organe": None, "appels": infos}


def mesurer_texte_et_fusion_s62(banque: dict, routeur: dict | None = None) -> tuple[dict, dict]:
    t = banque["texte"]
    prompts = {}
    for q in t["questions"]:
        prompts[q["id"]] = {"prompt": t["prompt_template"].format(question=q["question"]), "max_tokens": int(t["max_tokens"])}
    vus = {}
    f = banque["fusion"]
    for fid, item in f["items"].items():
        desc = TR.vision_vers_texte(B61.BANQUE_DIR / item["image"])
        n = desc["nb_objets"]
        vus[fid] = {"nb_objets_vu": n, "description": desc["phrase"]}
        prompts[fid] = {"prompt": f["prompt_template"].format(n=n), "max_tokens": int(f["max_tokens"])}
    appel = appeler_texte_s62(prompts, routeur)
    sorties = appel["sorties"]
    det_t = []
    justes = 0
    for q in t["questions"]:
        s = sorties.get(q["id"], {})
        juste = B61._score_regex(s.get("texte", ""), q["regex"])
        justes += 1 if juste else 0
        det_t.append({"id": q["id"], "question": q["question"], "reponse": s.get("texte", "")[:300], "juste": juste, "tronque": bool(s.get("tronque")), "organe": s.get("organe"), "sous_domaine": s.get("sous_domaine"), "via": s.get("via")})
    score_t = justes / len(t["questions"])
    texte = {"score": round(score_t, 4), "n": len(t["questions"]), "reussis": justes, "mode": appel.get("mode"), "appels": appel.get("appels"), "details": det_t}
    det_f = []
    wavs = {}
    audio_dir = FUSION_DIR / "audio_s62"
    audio_dir.mkdir(parents=True, exist_ok=True)
    for fid, item in f["items"].items():
        s = sorties.get(fid, {})
        reponse = s.get("texte", "")
        nombre = B61.extraire_nombre(reponse)
        correct = nombre == int(item["reponse_attendue"])
        wav_path = audio_dir / f"{fid}.wav"
        tts = C.tts_piper(reponse.strip() or "Je ne sais pas.", wav_path)
        wavs[fid] = wav_path
        det_f.append({"id": fid, "nb_objets_vu": vus[fid]["nb_objets_vu"], "description_vision": vus[fid]["description"], "reponse_texte": reponse[:300], "nombre_extrait": nombre, "reponse_attendue": item["reponse_attendue"], "correct_texte": correct, "tronque": bool(s.get("tronque")), "organe": s.get("organe"), "sous_domaine": s.get("sous_domaine"), "tts_ok": tts.get("ok"), "wav": tts.get("fichier")})
    stt = C.stt_parakeet_batch(wavs)
    stt_ok = bool(stt.get("ok"))
    justes_f = 0.0
    for d in det_f:
        item = f["items"][d["id"]]
        txt = (stt.get("sorties") or {}).get(d["id"], "") if stt_ok else ""
        voix_ok = bool(txt) and C.nombre_audio_ok(int(item["reponse_attendue"]), txt)
        d["voix_transcription"] = txt[:300]
        d["voix_ok"] = voix_ok
        d["score_item"] = round(0.5 * (1.0 if d["correct_texte"] else 0.0) + 0.5 * (1.0 if voix_ok else 0.0), 4)
        justes_f += d["score_item"]
    fusion = {"score": round(justes_f / len(det_f), 4), "n": len(det_f), "stt": {"ok": stt_ok, "duree_s": stt.get("duree_s"), "erreur": stt.get("erreur")}, "details": det_f}
    return texte, fusion


def recalculer_s62(evenement: str = "reprise S62 des qwen") -> dict:
    base = init_fusion()
    routeur = charger_routeur()
    B61.verifier_scel()
    banque = C.load_json(B61.BANQUE, {})
    poids = {a: float(w) for a, w in banque["poids_axes"].items()}
    texte, fusion = mesurer_texte_et_fusion_s62(banque, routeur)
    axes = {
        "texte": texte,
        "2d": base["axes"]["2d"],
        "3d": base["axes"]["3d"],
        "environnement": base["axes"]["environnement"],
        "reflexion": base["axes"]["reflexion"],
        "fusion": fusion,
    }
    score = round(sum(poids[a] * float(axes[a]["score"]) for a in poids), 4)
    avant = float(base.get("score_global") or 0.0)
    delta = round(score - avant, 4)
    res = {
        "schema": "numenia.s62.fusion.resultat/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "banque": base.get("banque"),
        "scellement": base.get("scellement"),
        "poids_axes": poids,
        "score_global": score,
        "score_global_avant": avant,
        "delta": delta,
        "axes": axes,
        "mode_texte": texte.get("mode"),
        "organe_texte": "routeur_cohabitation:gemma+qwen3-8b_repare" if any("qwen3-8b" in (a.get("organe") or "") for a in texte.get("appels", [])) else base.get("organe_texte"),
        "routeur": routeur,
        "axes_remesures": ["texte", "fusion"],
        "axes_reutilises": ["2d", "3d", "environnement", "reflexion"],
        "evenement": evenement,
        "pret_a_appliquer": bool(delta >= 0),
        "non_regression": bool(delta >= 0),
        "base_s61_inchangee": True,
    }
    CANDIDATS.mkdir(parents=True, exist_ok=True)
    slug_ev = re.sub(r"[^a-z0-9]+", "_", evenement.lower())[:40]
    C.publier(CANDIDATS / f"{slug_ev}.json", res, f"candidat fusion S62 : {evenement}")
    if delta >= 0:
        res_applique = {k: v for k, v in res.items() if k not in ("score_global_avant", "delta", "pret_a_appliquer")}
        C.publier(RESULTAT, res_applique, f"fusion S62 appliquee : {evenement} (score {score}, delta {delta})")
        hist = C.load_json(HISTORIQUE, {"schema": "numenia.s62.fusion.historique/1", "session": C.SESSION, "points": []}) or {"points": []}
        hist.setdefault("points", []).append({"date": C.now_iso(), "evenement": evenement, "organe": res.get("organe_texte"), "mode_texte": res.get("mode_texte"), "score_global": score, "delta": delta, "score_avant": avant, "axes": {a: v.get("score") for a, v in axes.items()}, "axes_remesures": ["texte", "fusion"], "applique": True})
        C.write_json(HISTORIQUE, hist)
        C.journaliser(f"S62-fusion-{slug_ev}", f"fusion S62 appliquee : score {score} (avant {avant}, delta +{delta}) ; base S61 0.9625 inchangee", [RESULTAT, HISTORIQUE, CANDIDATS / f"{slug_ev}.json"], {"score_global": score, "delta": delta, "mode_texte": res.get("mode_texte")})
    else:
        hist = C.load_json(HISTORIQUE, {"schema": "numenia.s62.fusion.historique/1", "session": C.SESSION, "points": []}) or {"points": []}
        hist.setdefault("points", []).append({"date": C.now_iso(), "evenement": evenement + " (essai rejete : non-regression)", "organe": res.get("organe_texte"), "mode_texte": res.get("mode_texte"), "score_global": score, "delta": delta, "score_avant": avant, "axes": {a: v.get("score") for a, v in axes.items()}, "applique": False})
        C.write_json(HISTORIQUE, hist)
        C.journaliser(f"S62-fusion-{slug_ev}", f"fusion S62 non appliquee (delta {delta} < 0) : le score courant {avant} ne regresse pas", [RESULTAT, CANDIDATS / f"{slug_ev}.json"], {"score_global": score, "delta": delta, "applique": False})
    return res


def statut_s62() -> dict:
    res = C.load_json(RESULTAT, {}) or {}
    hist = C.load_json(HISTORIQUE, {}) or {}
    return {
        "score_global": res.get("score_global"),
        "score_base": BASE_SCORE,
        "mode_texte": res.get("mode_texte"),
        "organe_texte": res.get("organe_texte"),
        "axes": {a: v.get("score") for a, v in (res.get("axes") or {}).items()},
        "points_historique": len(hist.get("points") or []),
        "non_regression": bool((res.get("score_global") or 0) >= BASE_SCORE),
        "s61_inchange": (C.load_json(C.S61 / "fusion" / "resultat.json", {}) or {}).get("score_global"),
    }
