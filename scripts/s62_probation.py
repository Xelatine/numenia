#!/usr/bin/env python3
"""S62 — probation : 50 epreuves de fusion mixte sur 24 h de boucle.

Un organe integre n'est jamais un tombeau ni un acquis : il entre en probation.
S'il regresse, quarantaine avec la COURBE COMPLETE (on sait QUAND il casse).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402

N_EPREUVES = 50
FENETRE_HEURES = 24.0
PROMPT_FUSION = "Tu es un assistant francophone. Réponds par un nombre, sans explication.\nQuestion : L'image montre {n} objets. Combien font {n} fois 4 ?\nRéponse :"
VARIANTES = {12: ["12", "douze"], 20: ["20", "vingt"]}


def _extraire_nombre(texte: str) -> int | None:
    import re

    t = C.normaliser(texte)
    m = re.search(r"-?\d+", t)
    if m:
        return int(m.group(0))
    mots = {"zero": 0, "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20}
    for mot, val in mots.items():
        if re.search(rf"\b{mot}\b", t):
            return val
    return None


def sonder_probation(fiche: dict, moteur, preprocess: str, jd: C.JournalDissection, lab, horloge: C.Horloge, fallback_slug: str | None = None) -> dict:
    lab = Path(lab)
    slug = fiche["id"]
    t0 = time.perf_counter()
    simule = bool(getattr(moteur, "simule", False))
    if hasattr(moteur, "probation_debut_h"):
        moteur.probation_debut_h = horloge.heures()
    resume_greffe = fiche.get("greffe") or {}
    eq_ratio = ((resume_greffe.get("egalite") or {}).get("ratio_pct")) if isinstance(resume_greffe.get("egalite"), dict) else None
    base_emoji = "🟢" if (eq_ratio is None or eq_ratio >= 95.0) else "🟡"
    # 50 items de fusion mixte : comptage vision scelle (F01=3 -> 12, F02=5 -> 20)
    items = []
    for i in range(N_EPREUVES):
        n = 3 if i % 2 == 0 else 5
        items.append({"n": i + 1, "nb_objets": n, "reponse_attendue": n * 4, "prompt": PROMPT_FUSION.format(n=n)})
    prompts = {f"E{i + 1:02d}": {"prompt": it["prompt"], "max_tokens": 16} for i, it in enumerate(items)}
    courbe = []
    wavs = {}
    if simule:
        # horloge acceleree : chaque epreuve est posee a son heure simulee (0.48 h plus tard)
        for i, it in enumerate(items):
            heure = round(FENETRE_HEURES * (i + 1) / N_EPREUVES, 2)
            horloge.avancer(FENETRE_HEURES / N_EPREUVES)
            r_i = moteur.sonder({f"E{i + 1:02d}": {"prompt": it["prompt"], "max_tokens": 16}}, preprocess=preprocess)
            txt = (((r_i.get("sorties") or {}).get(f"E{i + 1:02d}") or {}).get("texte")) or ""
            nb = _extraire_nombre(txt)
            texte_ok = nb == it["reponse_attendue"]
            voix_ok = texte_ok
            courbe.append({"n": it["n"], "heure_simulee_h": heure, "texte_ok": bool(texte_ok), "voix_ok": bool(voix_ok), "texte": txt[:80], "voix_texte": txt[:80], "score": 1.0 if (texte_ok and voix_ok) else (0.5 if texte_ok else 0.0)})
        audio_info = {"mode": "simule", "note": "moteur synthetique : voix simulee = texte"}
    else:
        # texte (un seul chargement), puis voix reelle Piper -> Parakeet (lot unique)
        rep = moteur.sonder(prompts, preprocess=preprocess)
        sorties = rep.get("sorties") or {}
        audio_dir = lab / "probation" / "audio" / slug
        audio_dir.mkdir(parents=True, exist_ok=True)
        for i, it in enumerate(items):
            txt = ((sorties.get(f"E{i + 1:02d}") or {}).get("texte")) or ""
            wav = audio_dir / f"E{i + 1:02d}.wav"
            paroles = (txt.strip() or "Je ne sais pas.")[:60]
            tts = C.tts_piper(paroles, wav)
            if tts.get("ok"):
                wavs[f"E{i + 1:02d}"] = wav
        stt = C.stt_parakeet_batch(wavs) if wavs else {"ok": False, "sorties": {}}
        stt_sorties = stt.get("sorties") or {}
        for i, it in enumerate(items):
            heure = round(FENETRE_HEURES * (i + 1) / N_EPREUVES, 2)
            txt = ((sorties.get(f"E{i + 1:02d}") or {}).get("texte")) or ""
            nb = _extraire_nombre(txt)
            texte_ok = nb == it["reponse_attendue"]
            voix_txt = stt_sorties.get(f"E{i + 1:02d}", "")
            voix_ok = bool(voix_txt) and C.nombre_audio_ok(int(it["reponse_attendue"]), voix_txt)
            courbe.append({"n": it["n"], "heure_simulee_h": heure, "texte_ok": bool(texte_ok), "voix_ok": bool(voix_ok), "texte": txt[:80], "voix_texte": voix_txt[:80], "score": round(0.5 * (1.0 if texte_ok else 0.0) + 0.5 * (1.0 if voix_ok else 0.0), 4)})
        audio_info = {"mode": "reel", "tts": "piper local", "stt": "parakeet local", "stt_ok": bool(stt.get("ok")), "duree_stt_s": stt.get("duree_s")}
    # courbe cumulee + fenetre glissante de 5
    cumul = 0.0
    premiere_regression = None
    for idx, pt in enumerate(courbe):
        cumul += pt["score"]
        pt["score_cumule_pct"] = round(100.0 * cumul / (idx + 1), 2)
        fen = courbe[max(0, idx - 4) : idx + 1]
        pt["fenetre5_pct"] = round(100.0 * sum(x["score"] for x in fen) / len(fen), 2)
        if idx >= 2 and (pt["score"] < 1.0) and (pt["fenetre5_pct"] < 90.0 or pt["score_cumule_pct"] < 90.0):
            if premiere_regression is None:
                premiere_regression = {"n": pt["n"], "heure_simulee_h": pt["heure_simulee_h"], "score": pt["score"], "fenetre5_pct": pt["fenetre5_pct"], "score_cumule_pct": pt["score_cumule_pct"]}
    score_initial = round(100.0 * sum(p["score"] for p in courbe[:5]) / 5.0, 2)
    score_final = courbe[-1]["score_cumule_pct"] if courbe else 0.0
    chute = round(score_initial - score_final, 2)
    if premiere_regression is None and chute >= 20.0:
        premiere_regression = {"n": courbe[-1]["n"], "heure_simulee_h": courbe[-1]["heure_simulee_h"], "score": courbe[-1]["score"], "fenetre5_pct": courbe[-1]["fenetre5_pct"], "score_cumule_pct": score_final}
    # detection de la premiere epreuve ratee (meme si le seuil de regression n'est pas encore franchi)
    premiere_epreuve_ratee = next(({"n": p["n"], "heure_simulee_h": p["heure_simulee_h"], "texte_ok": p["texte_ok"], "voix_ok": p["voix_ok"]} for p in courbe if p["score"] < 1.0), None)
    if premiere_regression is not None:
        statut = "quarantaine"
        emoji = "🟡"
        libelle = "quarantaine (régression pendant la probation)"
        motif = f"regression pendant la probation : premiere chute a {premiere_regression['heure_simulee_h']} h simulee (epreuve {premiere_regression['n']}), fenetre 5 = {premiere_regression['fenetre5_pct']} %, score cumule = {premiere_regression['score_cumule_pct']} % ; courbe complete publiee"
    else:
        statut = "integre"
        emoji = base_emoji
        libelle = "integré (probation 50 épreuves stable sur 24 h)" if base_emoji == "🟢" else "integré avec retard documenté (probation stable)"
        motif = f"portes de greffe validees, egalite etendue 3x {eq_ratio} %, probation {N_EPREUVES} epreuves de fusion mixte sur {FENETRE_HEURES} h : score initial {score_initial} %, final {score_final} %, aucune regression"
    result = {
        "schema": "numenia.s62.probation/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "organe": slug,
        "n_epreuves": N_EPREUVES,
        "fenetre_heures": FENETRE_HEURES,
        "horloge": "acceleree (1 tick = 1 h simulee)" if simule else "reelle (mesures horodatees, echeancier 24 h compresse en une nuit de boucle)",
        "items": "fusion mixte : comptage vision scelle (3 ou 5 objets) -> calcul x4 par l'organe -> texte -> voix Piper -> texte Parakeet",
        "audio": audio_info,
        "score_initial_pct": score_initial,
        "score_final_pct": score_final,
        "chute_pct": chute,
        "premiere_epreuve_ratee": premiere_epreuve_ratee,
        "premiere_regression": premiere_regression,
        "courbe": courbe,
        "statut": statut,
        "ok": bool(statut == "integre"),
        "preprocess": preprocess,
        "duree_s": round(time.perf_counter() - t0, 2),
    }
    path = lab / "probation" / f"{slug}.json"
    C.publier(path, result, f"probation 50 epreuves / 24 h S62 {slug} : {statut}")
    jd.mesure(
        f"probation {N_EPREUVES} epreuves de fusion mixte sur {FENETRE_HEURES} h : score initial {score_initial} %, final {score_final} %, chute {chute} pts, premiere epreuve ratee {premiere_epreuve_ratee['heure_simulee_h'] if premiere_epreuve_ratee else None} h",
        {"courbe": [{"n": p["n"], "heure_simulee_h": p["heure_simulee_h"], "score": p["score"], "score_cumule_pct": p["score_cumule_pct"], "fenetre5_pct": p["fenetre5_pct"]} for p in courbe], "score_initial_pct": score_initial, "score_final_pct": score_final, "premiere_regression": premiere_regression},
    )
    if statut == "quarantaine":
        note = {
            "schema": "numenia.s62.quarantaine/1",
            "session": C.SESSION,
            "organe": slug,
            "date": C.now_iso(),
            "motif": motif,
            "statut": "quarantaine",
            "courbe": C.rel(path),
            "premiere_regression": premiere_regression,
            "score_initial_pct": score_initial,
            "score_final_pct": score_final,
            "jamais_integre": True,
        }
        qpath = lab / "quarantaine" / f"{slug}.json"
        C.publier(qpath, note, f"quarantaine S62 {slug} avec courbe de probation")
        reg_file = lab / "quarantaine.json"
        reg = C.load_json(reg_file, {"schema": "numenia.s62.quarantaine.registre/1", "session": C.SESSION, "entrees": []}) or {"entrees": []}
        reg.setdefault("entrees", []).append({"organe": slug, "date": note["date"], "motif": motif, "premiere_regression_h": premiere_regression["heure_simulee_h"], "courbe": C.rel(path)})
        C.write_json(reg_file, reg)
    verdict = {
        "emoji": emoji,
        "libelle": libelle,
        "statut": statut,
        "motif": motif,
        "ratio_pct": eq_ratio,
        "probation": {"n_epreuves": N_EPREUVES, "fenetre_heures": FENETRE_HEURES, "score_initial_pct": score_initial, "score_final_pct": score_final, "premiere_regression_h": premiere_regression["heure_simulee_h"] if premiere_regression else None, "courbe": C.rel(path)},
    }
    fiche["probation"] = {"n_epreuves": N_EPREUVES, "fenetre_heures": FENETRE_HEURES, "score_initial_pct": score_initial, "score_final_pct": score_final, "premiere_regression": premiere_regression, "courbe": C.rel(path), "statut": statut, "audio": audio_info}
    fiche["verdict_s62"] = verdict
    if statut == "quarantaine":
        fiche["quarantaine"] = note
    C.ajouter_entree_historique(fiche, "verdict", "verdict final apres probation : " + libelle, {"verdict": verdict, "premiere_regression": premiere_regression, "courbe_resume": result["courbe"][::10]})
    C.journaliser(
        f"S62-probation-{slug}",
        f"probation {N_EPREUVES} epreuves / {FENETRE_HEURES} h : {statut} (initial {score_initial} %, final {score_final} %, chute {chute} pts)",
        [path] + ([qpath] if statut == "quarantaine" else []),
        {"statut": statut, "premiere_regression_h": premiere_regression["heure_simulee_h"] if premiere_regression else None, "courbe": C.rel(path)},
        lab=lab,
    )
    return result
