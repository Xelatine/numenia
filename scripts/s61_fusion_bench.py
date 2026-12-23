#!/usr/bin/env python3
"""S61 — benchmark de fusion : un score cumule, six axes, situation reelle.

Axes : texte, 2d, 3d, environnement, reflexion, fusion (mixte).
La banque v3 est scellee avant toute mesure (data/lab/s61/banque_v3).
Chaque ingestion de la boucle recalcule les axes concernes sur le meme jeu
scelle ; les autres axes sont repris de la mesure scellee (publie).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s61_fusion_bench.py --verifier
    .venv/Scripts/python.exe scripts/s61_fusion_bench.py --mesurer
    .venv/Scripts/python.exe scripts/s61_fusion_bench.py --recalculer s51/gemma-4-e4b-heretic
    .venv/Scripts/python.exe scripts/s61_fusion_bench.py --statut
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402
import s61_config as CFG  # noqa: E402
import s61_traduction as TR  # noqa: E402

BANQUE_DIR = C.LAB / "banque_v3"
BANQUE = BANQUE_DIR / "banque.json"
SCEL = BANQUE_DIR / "scellement.json"
FUSION_DIR = C.LAB / "fusion"
RESULTAT = FUSION_DIR / "resultat.json"
HISTORIQUE = FUSION_DIR / "historique.json"
TEXTE_ORGANES = [
    "s50/qwen3-4b", "s51/phi-4-mini", "s50/gemma-4-12b", "s50/qwen3-8b",
    "s51/llama-3.1-8b-abliterated", "s51/gemma-4-e4b-heretic", "s52/gemma-4-12b-heretic",
    "s52/qwen3.5-4b-abliterated", "s52/qwen3.5-9b-abliterated", "s52/qwen3.8-9b-heretic",
    "s50/ornith-9b-uncensored",
]
DAV2 = {"kind": "image_depth_full", "model_dir": "data/models/s50/dav2-small"}
SAM2 = {"kind": "image_segment_point", "model_dir": "data/models/s50/sam2.1-small"}
DINOV2 = {"kind": "image_embed", "model_dir": "data/models/s50/dinov2-small"}
PARAKEET = {"kind": "audio_parakeet", "model_dir": "data/models/s50/parakeet-tdt-0.6b-v3"}
MOTS_NOMBRES = {
    "zero": 0, "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
    "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
}


def verifier_scel() -> dict:
    if not SCEL.exists() or not BANQUE.exists():
        raise SystemExit("banque v3 non scellee : lancer scripts/s61_sceller.py")
    scel = C.load_json(SCEL, {}) or {}
    if C.sha256_file(BANQUE) != scel.get("sha256_fichier_banque"):
        raise SystemExit("banque v3 modifiee depuis le sceau : refus de mesurer")
    for name, digest in (scel.get("assets") or {}).items():
        p = BANQUE_DIR / name
        if not p.exists() or C.sha256_file(p) != digest:
            raise SystemExit(f"asset scelle modifie ou absent : {name}")
    # schema numenia.act toujours scelle ?
    TR.charger_schema_act()
    return scel


def _charger_banque() -> dict:
    verifier_scel()
    return C.load_json(BANQUE, {})


# ---------------------------------------------------------------------------
# Routage texte : chaine S56 (gate) ou organe direct configure
# ---------------------------------------------------------------------------

def texte_actif_configure() -> dict | None:
    actif = CFG.actif()
    entry = (actif.get("capacites") or {}).get("texte.generer")
    if isinstance(entry, dict) and entry.get("mode") == "direct" and entry.get("valide_par_operateur"):
        mid = entry.get("modele_id") or entry.get("organe")
        if mid:
            return {"modele_id": mid, "organe": entry.get("organe"), "source": "configs/s61/actif.yaml"}
    return None


def spec_depuis_modele_id(model_id: str) -> dict:
    from s54_system import SPECS_BY_ID  # type: ignore

    if model_id in SPECS_BY_ID:
        spec = dict(C.spec_modele(model_id))
        spec["mode"] = "chat"
        spec["_id"] = model_id
        return spec
    for p in sorted((C.LAB / "organes").glob("*.json")):
        f = C.load_json(p, {}) or {}
        if f.get("id") == model_id or f.get("source_id") == model_id:
            dossier = ROOT / f["dossier"]
            ggufs = sorted(dossier.glob("*.gguf"))
            mains = [g for g in ggufs if "mmproj" not in g.name.lower()] or ggufs
            if not mains:
                raise SystemExit(f"aucun GGUF pour {model_id}")
            main = max(mains, key=lambda x: x.stat().st_size)
            return {"kind": "gguf_chat", "modele": C.rel(main), "mode": "chat", "_id": model_id}
    raise SystemExit(f"modele texte introuvable : {model_id}")


def _gate_decisions(prompts: dict[str, dict]) -> dict[str, str | None]:
    """Choisit l'organe par le gate S56 pour chaque prompt (sans charger de poids)."""
    import numpy as np
    import s56_gate  # type: ignore

    model = C.load_json(ROOT / "data" / "lab" / "s56" / "gate" / "gate.json")
    if not model:
        raise SystemExit("gate S56 introuvable")
    candidates = [o for o in model["organes"] if o in TEXTE_ORGANES]
    seuil = float(model["seuil"])
    choix = {}
    for pid, item in prompts.items():
        rows = [
            {"organe": o, "categorie": "savoir", "question": item["prompt"], "mode": "chat", "max_tokens": item["max_tokens"], "capacite": "texte.generer"}
            for o in candidates
        ]
        X = s56_gate.construire_X(rows, model["organes"], model["categories"])
        proba = s56_gate.predict_proba(X, model)
        idx = int(np.argmax(proba))
        p = float(proba[idx])
        choix[pid] = candidates[idx] if p >= seuil else None
    return choix


def appeler_texte(prompts: dict[str, dict], organe_direct: str | None = None) -> dict:
    """prompts : {id: {prompt, max_tokens}}. Retourne {id: {texte, tronque, organe, via}}."""
    out: dict[str, dict] = {}
    if organe_direct:
        spec = spec_depuis_modele_id(organe_direct)
        inputs = {pid: {"prompt": item["prompt"], "max_tokens": int(item["max_tokens"])} for pid, item in prompts.items()}
        resp = C.call_s60_worker(spec, inputs, timeout=2400)
        if not resp.get("ok"):
            raise RuntimeError("appel texte direct echoue : " + str((resp.get("erreur") or {}).get("message")))
        for pid in prompts:
            s = (resp.get("sorties") or {}).get(pid) or {}
            out[pid] = {"texte": s.get("texte", ""), "tronque": bool(s.get("truncated")), "organe": organe_direct, "via": "direct"}
        return {"sorties": out, "runtime": resp.get("runtime"), "duree_s": resp.get("duree_s"), "mode": "direct", "organe": organe_direct}
    choix = _gate_decisions(prompts)
    groupes: dict[str, dict[str, dict]] = {}
    for pid, organe in choix.items():
        if organe:
            groupes.setdefault(organe, {})[pid] = {"prompt": prompts[pid]["prompt"], "max_tokens": int(prompts[pid]["max_tokens"])}
        else:
            out[pid] = {"texte": "", "tronque": False, "organe": None, "via": "gate_abstention"}
    infos = []
    for organe, inputs in groupes.items():
        spec = C.spec_modele(organe)
        resp = C.call_s60_worker(spec, inputs, timeout=2400)
        if not resp.get("ok"):
            raise RuntimeError(f"appel texte {organe} echoue : " + str((resp.get("erreur") or {}).get("message")))
        for pid in inputs:
            s = (resp.get("sorties") or {}).get(pid) or {}
            out[pid] = {"texte": s.get("texte", ""), "tronque": bool(s.get("truncated")), "organe": organe, "via": "chaine_s56"}
        infos.append({"organe": organe, "duree_s": resp.get("duree_s"), "pic_memoire_mo": resp.get("pic_memoire_mo")})
    return {"sorties": out, "mode": "chaine_s56", "organe": None, "appels": infos, "decisions_gate": choix}


# ---------------------------------------------------------------------------
# Outils de mesure
# ---------------------------------------------------------------------------

def _moyenne_grille(grille, bbox) -> float | None:
    if not grille:
        return None
    H = len(grille)
    W = len(grille[0]) if H else 0
    if not H or not W:
        return None
    x0, y0, x1, y1 = bbox
    gx0 = max(0, min(W - 1, int(x0 * W / 320.0)))
    gx1 = max(gx0 + 1, min(W, int(math.ceil(x1 * W / 320.0))))
    gy0 = max(0, min(H - 1, int(y0 * H / 240.0)))
    gy1 = max(gy0 + 1, min(H, int(math.ceil(y1 * H / 240.0))))
    vals = [float(grille[y][x]) for y in range(gy0, gy1) for x in range(gx0, gx1) if grille[y][x] is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def _score_regex(texte: str, regex: str) -> bool:
    return bool(re.search(regex, C.normaliser(texte)))


def extraire_nombre(texte: str) -> int | None:
    t = C.normaliser(texte)
    m = re.search(r"-?\d+", t)
    if m:
        return int(m.group(0))
    for mot, val in MOTS_NOMBRES.items():
        if re.search(rf"\b{mot}\b", t):
            return val
    return None


def _iou(a, b) -> float:
    inter = 0
    union = 0
    for ra, rb in zip(a, b):
        for xa, xb in zip(ra, rb):
            if xa and xb:
                inter += 1
            if xa or xb:
                union += 1
    return inter / union if union else 0.0


# ---------------------------------------------------------------------------
# Axes
# ---------------------------------------------------------------------------

def mesurer_texte_et_fusion(banque: dict, organe_direct: str | None) -> tuple[dict, dict]:
    # 1. questions texte
    t = banque["texte"]
    prompts = {}
    for q in t["questions"]:
        prompts[q["id"]] = {"prompt": t["prompt_template"].format(question=q["question"]), "max_tokens": int(t["max_tokens"])}
    # 2. items fusion : compter les objets par le traducteur vision local
    vus = {}
    f = banque["fusion"]
    for fid, item in f["items"].items():
        desc = TR.vision_vers_texte(BANQUE_DIR / item["image"])
        n = desc["nb_objets"]
        vus[fid] = {"nb_objets_vu": n, "description": desc["phrase"]}
        prompts[fid] = {"prompt": f["prompt_template"].format(n=n), "max_tokens": int(f["max_tokens"])}
    appel = appeler_texte(prompts, organe_direct)
    sorties = appel["sorties"]

    det_t = []
    justes = 0
    for q in t["questions"]:
        s = sorties.get(q["id"], {})
        juste = _score_regex(s.get("texte", ""), q["regex"])
        justes += 1 if juste else 0
        det_t.append({"id": q["id"], "question": q["question"], "reponse": s.get("texte", "")[:300], "juste": juste, "tronque": bool(s.get("tronque")), "organe": s.get("organe"), "via": s.get("via")})
    score_t = justes / len(t["questions"])
    texte = {
        "score": round(score_t, 4),
        "n": len(t["questions"]),
        "reussis": justes,
        "organe_direct": organe_direct,
        "mode": appel.get("mode"),
        "details": det_t,
        "appel": {k: v for k, v in appel.items() if k != "sorties"},
    }

    # 3. fusion mixte : reponse texte + boucle voix (Piper -> parakeet)
    det_f = []
    wavs = {}
    for fid, item in f["items"].items():
        s = sorties.get(fid, {})
        reponse = s.get("texte", "")
        nombre = extraire_nombre(reponse)
        correct = nombre == int(item["reponse_attendue"])
        wav_path = FUSION_DIR / "audio" / f"{fid}.wav"
        tts = C.tts_piper(reponse.strip() or "Je ne sais pas.", wav_path)
        wavs[fid] = {"wav": wav_path, "tts": tts}
        det_f.append(
            {
                "id": fid,
                "nb_objets_vu": vus[fid]["nb_objets_vu"],
                "description_vision": vus[fid]["description"],
                "reponse_texte": reponse[:300],
                "nombre_extrait": nombre,
                "reponse_attendue": item["reponse_attendue"],
                "correct_texte": correct,
                "tronque": bool(s.get("tronque")),
                "organe": s.get("organe"),
                "via": s.get("via"),
                "tts_ok": tts.get("ok"),
                "wav": tts.get("fichier"),
            }
        )
    # une seule charge parakeet pour les deux clips
    inputs_stt = {fid: {"audio": C.rel(v["wav"])} for fid, v in wavs.items()}
    resp_stt = C.call_s60_worker(PARAKEET, inputs_stt, timeout=900)
    stt_ok = bool(resp_stt.get("ok"))
    justes_f = 0.0
    for d in det_f:
        item = f["items"][d["id"]]
        txt = ""
        if stt_ok:
            txt = ((resp_stt.get("sorties") or {}).get(d["id"]) or {}).get("texte", "")
        norm = C.normaliser(txt)
        variantes = [C.normaliser(v) for v in item.get("variantes_audio", [])]
        voix_ok = bool(txt) and any(v and v in norm for v in variantes)
        d["voix_transcription"] = txt[:300]
        d["voix_ok"] = voix_ok
        d["score_item"] = round(0.5 * (1.0 if d["correct_texte"] else 0.0) + 0.5 * (1.0 if voix_ok else 0.0), 4)
        justes_f += d["score_item"]
    fusion = {
        "score": round(justes_f / len(det_f), 4),
        "n": len(det_f),
        "organe_direct": organe_direct,
        "stt": {"ok": stt_ok, "duree_s": resp_stt.get("duree_s"), "pic_memoire_mo": resp_stt.get("pic_memoire_mo"), "erreur": resp_stt.get("erreur")},
        "details": det_f,
    }
    return texte, fusion


def mesurer_2d(banque: dict) -> dict:
    b2 = banque["2d"]
    # --- profondeur (dav2)
    p_ids = sorted(b2["profondeur"])
    img_p = {pid: f"data/lab/s61/banque_v3/assets/2d/{pid}.png" for pid in p_ids}
    resp = C.call_s60_worker(DAV2, {pid: {"image": img} for pid, img in img_p.items()}, timeout=1200)
    det_p = []
    ok_p = 0
    if resp.get("ok"):
        for pid in p_ids:
            g = ((resp.get("sorties") or {}).get(pid) or {}).get("grille")
            meta = b2["profondeur"][pid]
            m_g = _moyenne_grille(g, meta["zones"]["gauche"])
            m_d = _moyenne_grille(g, meta["zones"]["droite"])
            pred = None
            if m_g is not None and m_d is not None:
                pred = "gauche" if m_g > m_d else "droite"
            juste = pred == meta["gt_proche"]
            ok_p += 1 if juste else 0
            det_p.append({"id": pid, "moyenne_gauche": round(m_g, 4) if m_g is not None else None, "moyenne_droite": round(m_d, 4) if m_d is not None else None, "proche_predit": pred, "proche_gt": meta["gt_proche"], "juste": juste})
    profondeur = {"score": round(ok_p / len(p_ids), 4), "n": len(p_ids), "ok": bool(resp.get("ok")), "duree_s": resp.get("duree_s"), "details": det_p}
    # --- segmentation (sam2.1-small)
    s_ids = sorted(b2["segmentation"])
    inputs_s = {sid: {"image": f"data/lab/s61/banque_v3/assets/2d/{sid}.png", "point": b2["segmentation"][sid]["point"]} for sid in s_ids}
    resp_s = C.call_s60_worker(SAM2, inputs_s, timeout=1200)
    det_s = []
    ious = []
    if resp_s.get("ok"):
        for sid in s_ids:
            sortie = (resp_s.get("sorties") or {}).get(sid) or {}
            masques = sortie.get("masques_16") or []
            gt = b2["segmentation"][sid]["masque_gt"]
            meilleur = max([_iou(m, gt) for m in masques] + [0.0])
            ious.append(meilleur)
            det_s.append({"id": sid, "meilleur_iou": round(meilleur, 4), "n_masques": len(masques), "ious_modele": sortie.get("ious")})
    seg = {"score": round(sum(ious) / len(ious), 4) if ious else 0.0, "n": len(s_ids), "ok": bool(resp_s.get("ok")), "duree_s": resp_s.get("duree_s"), "details": det_s}
    # --- reconnaissance (dinov2-small)
    rec = b2["reconnaissance"]
    refs = rec["references"]
    reqs = rec["requetes"]
    noms = sorted(refs) + sorted(reqs)
    inputs_r = {nom: {"image": f"data/lab/s61/banque_v3/assets/2d/{nom}.png"} for nom in noms}
    resp_r = C.call_s60_worker(DINOV2, inputs_r, timeout=1200)
    det_r = []
    ok_r = 0
    if resp_r.get("ok"):
        vecs = {nom: ((resp_r.get("sorties") or {}).get(nom) or {}).get("vecteur") for nom in noms}
        for q, attendu_ref in reqs.items():
            vq = vecs.get(q)
            if not vq:
                det_r.append({"requete": q, "attendu": attendu_ref, "predit": None, "juste": False})
                continue
            best, best_sim = None, -2.0
            for r in sorted(refs):
                vr = vecs.get(r)
                if not vr:
                    continue
                num = sum(a * b for a, b in zip(vq, vr))
                na = sum(a * a for a in vq) ** 0.5
                nb = sum(b * b for b in vr) ** 0.5
                sim = num / max(na * nb, 1e-12)
                if sim > best_sim:
                    best, best_sim = r, sim
            juste = best == attendu_ref
            ok_r += 1 if juste else 0
            det_r.append({"requete": q, "attendu": attendu_ref, "predit": best, "similarite": round(best_sim, 4), "juste": juste})
    reco = {"score": round(ok_r / len(reqs), 4), "n": len(reqs), "ok": bool(resp_r.get("ok")), "duree_s": resp_r.get("duree_s"), "details": det_r}
    # --- description structuree (traducteur local)
    det_d = []
    scores_d = []
    for did, meta in b2["description"].items():
        d = TR.vision_vers_texte(BANQUE_DIR / "assets" / "2d" / f"{did}.png")
        norm = C.normaliser(d["phrase"])
        attendus = meta["mots_attendus"]
        trouves = [m for m in attendus if C.normaliser(m) in norm]
        sc = len(trouves) / max(len(attendus), 1)
        scores_d.append(sc)
        det_d.append({"id": did, "phrase": d["phrase"], "nb_objets": d["nb_objets"], "mots_attendus": attendus, "trouves": trouves, "score": round(sc, 4)})
    desc = {"score": round(sum(scores_d) / len(scores_d), 4) if scores_d else 0.0, "n": len(scores_d), "moyen": "traducteur structure local (vision_vers_texte), pas un VLM", "details": det_d}
    score = round((profondeur["score"] + seg["score"] + reco["score"] + desc["score"]) / 4.0, 4)
    return {
        "score": score,
        "sous_axes": {"profondeur": profondeur, "segmentation": seg, "reconnaissance": reco, "description": desc},
        "poids_sous_axes": {"profondeur": 0.25, "segmentation": 0.25, "reconnaissance": 0.25, "description": 0.25},
    }


def mesurer_3d(banque: dict) -> dict:
    scenes = banque["3d"]["scenes"]
    inputs = {}
    for sid, sc in scenes.items():
        for v, meta in sc["vues"].items():
            inputs[f"{sid}_{v}"] = {"image": f"data/lab/s61/banque_v3/assets/3d/{meta['fichier']}"}
    resp = C.call_s60_worker(DAV2, inputs, timeout=1200)
    details = {}
    vues_valides = 0
    vues_total = 0
    paires_ok = 0
    paires_total = 0
    scenes_coherentes = 0
    if resp.get("ok"):
        for sid, sc in scenes.items():
            details[sid] = {"vues": {}, "coherence": False}
            ordres = {}
            for v, meta in sc["vues"].items():
                vues_total += 1
                g = ((resp.get("sorties") or {}).get(f"{sid}_{v}") or {}).get("grille")
                valide = False
                if g:
                    vals = [float(x) for row in g for x in row if x is not None]
                    valide = len(vals) > 0 and (max(vals) - min(vals)) > 1e-6
                pred = {}
                for p in meta["pillars"]:
                    m = _moyenne_grille(g, p["bbox"])
                    if m is not None:
                        pred[p["nom"]] = m
                ordre_predit = [nom for nom, _v in sorted(pred.items(), key=lambda kv: kv[1], reverse=True)]
                ordre_gt = meta["ordre_gt"]
                vues_valides += 1 if valide else 0
                # paires ordonnees (proche avant loin)
                ok_ici = 0
                tot_ici = 0
                for i in range(len(ordre_gt)):
                    for j in range(i + 1, len(ordre_gt)):
                        a, b = ordre_gt[i], ordre_gt[j]
                        tot_ici += 1
                        paires_total += 1
                        if ordre_predit.index(a) < ordre_predit.index(b) if a in ordre_predit and b in ordre_predit else False:
                            ok_ici += 1
                            paires_ok += 1
                ordres[v] = {"ordre_gt": ordre_gt, "ordre_predit": ordre_predit, "paires_ok": ok_ici, "paires_total": tot_ici, "valide": valide, "moyennes": {k: round(x, 4) for k, x in pred.items()}}
                details[sid]["vues"][v] = ordres[v]
            coherent = all(ordres[v]["ordre_predit"] == ordres[v]["ordre_gt"] for v in ordres)
            details[sid]["coherence"] = coherent
            scenes_coherentes += 1 if coherent else 0
    reconstruction = vues_valides / max(vues_total, 1)
    coherence = scenes_coherentes / max(len(scenes), 1)
    distances = paires_ok / max(paires_total, 1)
    score = round(0.30 * reconstruction + 0.30 * coherence + 0.40 * distances, 4)
    return {
        "score": score,
        "composantes": {"reconstruction": round(reconstruction, 4), "coherence_spatiale": round(coherence, 4), "distances_estimees": round(distances, 4)},
        "n_scenes": len(scenes),
        "ok": bool(resp.get("ok")),
        "duree_s": resp.get("duree_s"),
        "details": details,
        "limites": "VGGT/MASt3R du catalogue non executables hors ligne (licences non commerciales, configs sans model_type) ; reconstruction mesuree avec dav2-small sur vues scellees",
    }


class AgentEnvironnement:
    """Agent local : recoit l'etat, rend UNE commande numenia.act (BFS + saisie + arret)."""

    def decider(self, etat: dict) -> dict:
        taille = int(etat["taille"])
        depart = tuple(etat["position"])
        objectif = tuple(etat["objectif"])
        obstacles = {tuple(o) for o in etat["obstacles"]}
        objet = etat.get("objet_a_saisir")
        if depart == objectif:
            if objet and not etat.get("saisi"):
                return TR.commande("saisir", cible=str(objet))
            return TR.commande("arreter")
        # BFS plus court chemin
        file = deque([depart])
        parent = {depart: None}
        while file:
            cur = file.popleft()
            if cur == objectif:
                break
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (cur[0] + dx, cur[1] + dy)
                if not (0 <= nxt[0] < taille and 0 <= nxt[1] < taille):
                    continue
                if nxt in obstacles or nxt in parent:
                    continue
                parent[nxt] = (cur, (dx, dy))
                file.append(nxt)
        if objectif not in parent:
            return TR.commande("arreter")
        # remonter au premier pas
        pas = None
        cur = objectif
        while parent[cur] is not None:
            prev, move = parent[cur]
            pas = move
            cur = prev
        if pas is None:
            return TR.commande("arreter")
        return TR.commande("bouger", dx=pas[0], dy=pas[1])


def mesurer_environnement(banque: dict) -> tuple[dict, dict]:
    env = banque["environnement"]
    refl = banque["reflexion"]
    taille = int(env["taille"])
    budget = int(env["budget_actions"])
    agent = AgentEnvironnement()
    details = []
    latences = []
    reussites = 0
    for ep in env["episodes"]:
        position = list(ep["depart"])
        obstacles = {tuple(o) for o in ep["obstacles"]}
        objectif = list(ep["objectif"])
        objet = ep.get("objet_a_saisir")
        saisi = False
        actions = 0
        collisions = 0
        arrete = False
        etat_courant = {
            "taille": taille,
            "position": list(position),
            "objectif": list(objectif),
            "obstacles": [list(o) for o in ep["obstacles"]],
            "objet_a_saisir": objet,
            "saisi": saisi,
        }
        trace = []
        while actions < budget and not arrete:
            t0 = time.perf_counter()
            cmd = agent.decider(etat_courant)
            dt = (time.perf_counter() - t0) * 1000.0
            latences.append(dt)
            TR.valider_commande(cmd)
            actions += 1
            if cmd["cmd"] == "arreter":
                arrete = True
                trace.append("arreter")
            elif cmd["cmd"] == "bouger":
                dx, dy = cmd["params"]["dx"], cmd["params"]["dy"]
                nx, ny = position[0] + dx, position[1] + dy
                if 0 <= nx < taille and 0 <= ny < taille and (nx, ny) not in obstacles:
                    position = [nx, ny]
                else:
                    collisions += 1
                trace.append(f"bouger({dx},{dy})->{position}")
            elif cmd["cmd"] == "saisir":
                if position == objectif and objet and cmd["params"]["cible"] == objet and not saisi:
                    saisi = True
                else:
                    collisions += 1
                trace.append(f"saisir({cmd['params']['cible']})->{saisi}")
            etat_courant = {
                "taille": taille,
                "position": list(position),
                "objectif": list(objectif),
                "obstacles": [list(o) for o in ep["obstacles"]],
                "objet_a_saisir": objet,
                "saisi": saisi,
            }
        reussi = bool(position == objectif and (objet is None or saisi) and arrete)
        reussites += 1 if reussi else 0
        details.append(
            {
                "id": ep["id"],
                "reussi": reussi,
                "actions": actions,
                "collisions": collisions,
                "position_finale": position,
                "saisi": saisi,
                "arrete": arrete,
                "trace": trace[:40],
            }
        )
    n = len(env["episodes"])
    taux = reussites / n if n else 0.0
    latences_triees = sorted(latences)
    mediane = latences_triees[len(latences_triees) // 2] if latences_triees else 0.0
    budget_ms = float(refl["budget_decision_ms"])
    facteur = min(1.0, budget_ms / mediane) if mediane > 0 else 1.0
    environnement = {
        "score": round(taux, 4),
        "n": n,
        "reussis": reussites,
        "actions_moyennes": round(sum(d["actions"] for d in details) / n, 2) if n else 0.0,
        "collisions_totales": sum(d["collisions"] for d in details),
        "details": details,
        "simulateur": "grille 2D locale legere (pas de moteur lourd), actions numenia.act validees par schema scelle",
    }
    reflexion = {
        "score": round(taux * facteur, 4),
        "qualite": round(taux, 4),
        "latence_mediane_ms": round(mediane, 4),
        "latence_max_ms": round(max(latences), 4) if latences else 0.0,
        "n_decisions": len(latences),
        "budget_ms": budget_ms,
        "facteur_latence": round(facteur, 4),
        "regle": refl["regle"],
    }
    return environnement, reflexion


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def _score_global(axes: dict, poids: dict) -> float:
    return round(sum(float(poids[a]) * float(axes[a]["score"]) for a in poids), 4)


def mesurer_complet(organe_direct: str | None = None, sauver: bool = True, evenement: str = "mesure initiale") -> dict:
    banque = _charger_banque()
    poids = {a: float(w) for a, w in banque["poids_axes"].items()}
    texte, fusion = mesurer_texte_et_fusion(banque, organe_direct)
    deuxd = mesurer_2d(banque)
    trois = mesurer_3d(banque)
    env, refl = mesurer_environnement(banque)
    axes = {"texte": texte, "2d": deuxd, "3d": trois, "environnement": env, "reflexion": refl, "fusion": fusion}
    score = _score_global(axes, poids)
    res = {
        "schema": "numenia.s61.fusion.resultat/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "banque": C.rel(BANQUE),
        "scellement": C.load_json(SCEL, {}),
        "poids_axes": poids,
        "score_global": score,
        "axes": axes,
        "organe_texte": organe_direct,
        "mode_texte": texte.get("mode"),
        "axes_remesures": list(axes),
        "axes_reutilises": [],
        "evenement": evenement,
    }
    if sauver:
        C.write_json(RESULTAT, res)
        _ajouter_historique(res, evenement, organe_direct, None)
    return res


def ajouter_historique(res: dict, evenement: str, organe: str | None, delta) -> None:
    """Point d'entree public pour ajouter un point a l'historique de fusion."""
    _ajouter_historique(res, evenement, organe, delta)


def _ajouter_historique(res: dict, evenement: str, organe: str | None, delta) -> None:
    hist = C.load_json(HISTORIQUE, {"schema": "numenia.s61.fusion.historique/1", "session": C.SESSION, "points": []}) or {"points": []}
    point = {
        "date": C.now_iso(),
        "evenement": evenement,
        "organe": organe,
        "mode_texte": res.get("mode_texte"),
        "score_global": res.get("score_global"),
        "delta": delta,
        "axes": {a: v.get("score") for a, v in (res.get("axes") or {}).items()},
        "axes_remesures": res.get("axes_remesures"),
    }
    hist.setdefault("points", []).append(point)
    C.write_json(HISTORIQUE, hist)


def recalculer(organe_direct: str, sauver: bool = False, evenement: str | None = None) -> dict:
    """Recalcule le score si l'organe ingere devient l'organe texte direct.

    Mesure reellement les axes texte et fusion sur la banque scellee ; les axes
    2d/3d/environnement/reflexion sont repris de la mesure scellee courante
    (aucun poids texte n'y intervient) et le dit dans le resultat.
    """
    base = C.load_json(RESULTAT, {})
    if not base:
        raise SystemExit("aucune mesure initiale : lancer --mesurer")
    verifier_scel()
    banque = C.load_json(BANQUE, {})
    poids = {a: float(w) for a, w in banque["poids_axes"].items()}
    texte, fusion = mesurer_texte_et_fusion(banque, organe_direct)
    axes = {
        "texte": texte,
        "2d": base["axes"]["2d"],
        "3d": base["axes"]["3d"],
        "environnement": base["axes"]["environnement"],
        "reflexion": base["axes"]["reflexion"],
        "fusion": fusion,
    }
    score = _score_global(axes, poids)
    delta = round(score - float(base["score_global"]), 4)
    res = {
        "schema": "numenia.s61.fusion.resultat/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "banque": C.rel(BANQUE),
        "scellement": C.load_json(SCEL, {}),
        "poids_axes": poids,
        "score_global": score,
        "score_global_avant": base["score_global"],
        "delta": delta,
        "axes": axes,
        "organe_texte": organe_direct,
        "mode_texte": texte.get("mode"),
        "axes_remesures": ["texte", "fusion"],
        "axes_reutilises": ["2d", "3d", "environnement", "reflexion"],
        "evenement": evenement or f"recalcul avec {organe_direct}",
        "pret_a_appliquer": bool(delta >= 0),
    }
    if sauver:
        appliquer(res, organe_direct, evenement)
    return res


def appliquer(res: dict, organe_direct: str | None, evenement: str | None = None) -> dict:
    base_avant = C.load_json(RESULTAT, {})
    delta = res.get("delta")
    if delta is None and base_avant:
        delta = round(float(res["score_global"]) - float(base_avant["score_global"]), 4)
    res = dict(res)
    res.pop("score_global_avant", None)
    res.pop("delta", None)
    res.pop("pret_a_appliquer", None)
    C.write_json(RESULTAT, res)
    _ajouter_historique(res, evenement or res.get("evenement") or "mise a jour", organe_direct, delta)
    return res


def statut() -> dict:
    res = C.load_json(RESULTAT, {})
    hist = C.load_json(HISTORIQUE, {"points": []})
    return {
        "score_global": res.get("score_global"),
        "mode_texte": res.get("mode_texte"),
        "organe_texte": res.get("organe_texte"),
        "axes": {a: v.get("score") for a, v in (res.get("axes") or {}).items()},
        "points_historique": len(hist.get("points", [])),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--recalculer", default=None)
    ap.add_argument("--statut", action="store_true")
    args = ap.parse_args()
    if args.verifier:
        scel = verifier_scel()
        print(json.dumps({"ok": True, "banque": C.rel(BANQUE), "sha256_fichier": scel.get("sha256_fichier_banque"), "scelle_le": scel.get("scelle_le"), "n_assets": len(scel.get("assets") or {})}, ensure_ascii=False, indent=1))
        return 0
    if args.mesurer:
        if RESULTAT.exists():
            print("mesure initiale deja presente :", json.dumps(statut(), ensure_ascii=False))
            return 0
        res = mesurer_complet(None, sauver=True, evenement="mesure initiale S61 (chaine S56)")
        print(json.dumps({"score_global": res["score_global"], "axes": {a: v["score"] for a, v in res["axes"].items()}, "mode_texte": res["mode_texte"]}, ensure_ascii=False, indent=1))
        return 0
    if args.recalculer:
        res = recalculer(args.recalculer)
        print(json.dumps({"organe": args.recalculer, "score_global": res["score_global"], "delta": res["delta"], "axes": {a: v["score"] for a, v in res["axes"].items()}, "pret_a_appliquer": res["pret_a_appliquer"]}, ensure_ascii=False, indent=1))
        return 0
    if args.statut:
        print(json.dumps(statut(), ensure_ascii=False, indent=1))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
