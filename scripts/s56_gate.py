#!/usr/bin/env python3
"""S56 — gate appris de l'orchestrateur, entraîné sur les traces S55.

Le gate prédit, pour un couple (organe, question), la probabilité que l'appel
soit utile (réponse juste).  L'orchestrateur choisit le meilleur candidat de la
capacité ; si sa probabilité dépasse le seuil, il appelle, sinon il s'abstient.

Protocole :
  1. le jeu de test est découpé et scellé AVANT tout entraînement ;
  2. le modèle est choisi (lambda) et le seuil est réglé sur un jeu de
     calibration pris DANS l'entraînement ;
  3. le modèle final est réentraîné sur tout l'entraînement ;
  4. le test scellé est évalué une seule fois.

Aucun poids d'organe n'est modifié.  Aucun appel réseau.  Aucune fusion.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
S55 = ROOT / "data" / "lab" / "s55"
S56 = ROOT / "data" / "lab" / "s56"
GATE_DIR = S56 / "gate"
BANK = S55 / "banque.json"
PREUVES = S55 / "preuves"
SYSTEME = ROOT / "data" / "lab" / "s54" / "systeme.json"
TEST_FILE = GATE_DIR / "test_scelle.json"
SEAL_FILE = GATE_DIR / "scellement.json"
MODEL_FILE = GATE_DIR / "gate.json"
EVAL_FILE = GATE_DIR / "evaluation.json"
REPORT_FILE = GATE_DIR / "rapport.md"

SEED_SPLIT = 56001
SEED_CAL = 56002
TEST_PER_CATEGORY = {
    "savoir": 4,
    "apprentissage_contexte": 2,
    "memoire_contexte": 2,
    "qi_blague": 2,
}
CAL_PER_CATEGORY = {
    "savoir": 2,
    "apprentissage_contexte": 1,
    "memoire_contexte": 1,
    "qi_blague": 2,
}
CATEGORIES = [
    "savoir",
    "apprentissage_contexte",
    "memoire_contexte",
    "qi_blague",
    "memoire_persistante",
]
LAMBDAS = [0.01, 0.1, 1.0, 10.0]
SEUIL_CIBLE = 0.90


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Traces S55
# ---------------------------------------------------------------------------

def charger_traces() -> list[dict]:
    bank = load_json(BANK)
    items = bank["items"]
    preuves = {}
    for path in sorted(PREUVES.glob("*.json")):
        preuve = load_json(path)
        preuves[preuve["id"]] = preuve
    if len(preuves) != 13:
        raise SystemExit(f"13 preuves S55 attendues, {len(preuves)} trouvees")
    traces: list[dict] = []
    for organe in sorted(preuves):
        preuve = preuves[organe]
        mode = preuve.get("mode", "chat")
        max_tokens = int((preuve.get("prompt") or {}).get("max_tokens", 32))
        for item in items:
            verdict = preuve["verdicts"][item["id"]]["verdict"]
            traces.append(
                {
                    "trace_id": f"{organe}|{item['id']}",
                    "organe": organe,
                    "capacite": preuve["capacite"],
                    "mode": mode,
                    "max_tokens": max_tokens,
                    "item_id": item["id"],
                    "categorie": item["categorie"],
                    "sous_type": item.get("sous_type"),
                    "question": item["question"],
                    "verdict": verdict,
                    "gain": 1 if verdict == "juste" else 0,
                    "role": "item",
                }
            )
        perso = preuve.get("memoire_persistante") or {}
        appel1 = perso.get("appel1") or {}
        appel2 = perso.get("appel2") or {}
        traces.append(
            {
                "trace_id": f"{organe}|PERSIST_APPRENTISSAGE",
                "organe": organe,
                "capacite": preuve["capacite"],
                "mode": mode,
                "max_tokens": max_tokens,
                "item_id": "PERSIST_APPRENTISSAGE",
                "categorie": "memoire_persistante",
                "sous_type": "apprentissage",
                "question": str(appel1.get("prompt", "")),
                "verdict": "non_evalue",
                "gain": 0,
                "role": "apprentissage_persistant",
            }
        )
        traces.append(
            {
                "trace_id": f"{organe}|PERSIST_RAPPEL",
                "organe": organe,
                "capacite": preuve["capacite"],
                "mode": mode,
                "max_tokens": max_tokens,
                "item_id": "PERSIST_RAPPEL",
                "categorie": "memoire_persistante",
                "sous_type": "rappel",
                "question": str(appel2.get("prompt", "")),
                "verdict": perso.get("verdict", "non_reponse"),
                "gain": 1 if perso.get("verdict") == "juste" else 0,
                "role": "rappel_persistant",
            }
        )
    if len(traces) != 546:
        raise SystemExit(f"546 traces S55 attendues, {len(traces)} trouvees")
    return traces


def decouper_test(traces: list[dict]) -> tuple[list[dict], list[dict], list[str]]:
    bank = load_json(BANK)
    rng = random.Random(SEED_SPLIT)
    test_ids: list[str] = []
    for categorie, n in TEST_PER_CATEGORY.items():
        ids = [it["id"] for it in bank["items"] if it["categorie"] == categorie]
        test_ids.extend(rng.sample(ids, n))
    test_ids = sorted(test_ids)
    test_set = set(test_ids)
    test_rows = [row for row in traces if row["item_id"] in test_set]
    train_rows = [row for row in traces if row["item_id"] not in test_set]
    return train_rows, test_rows, test_ids


def sceller() -> dict:
    traces = charger_traces()
    train_rows, test_rows, test_ids = decouper_test(traces)
    payload = {
        "schema": "numenia.s56.gate.test/1",
        "session": "S56",
        "objet": "jeu de test scelle du gate, decoupe avant tout entrainement",
        "source": "data/lab/s55/preuves/*.json + data/lab/s55/banque.json",
        "banque_sha256": sha256_file(BANK),
        "seed": SEED_SPLIT,
        "regle": "tirage stratifie par categorie : savoir 4, apprentissage 2, memoire 2, qi 2",
        "test_items": test_ids,
        "n_test_items": len(test_ids),
        "n_test_traces": len(test_rows),
        "n_train_traces": len(train_rows),
        "n_total_traces": len(traces),
        "lignes": test_rows,
    }
    raw = (json.dumps(payload, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    digest = sha256_bytes(raw)
    seal = {
        "schema": "numenia.s56.gate.scellement/1",
        "session": "S56",
        "date_scellement": now_iso(),
        "fichier": str(TEST_FILE.relative_to(ROOT)).replace("\\", "/"),
        "sha256_test": digest,
        "octets": len(raw),
        "n_test_items": len(test_ids),
        "n_test_traces": len(test_rows),
        "n_train_traces": len(train_rows),
        "n_total_traces": len(traces),
        "test_items": test_ids,
        "banque_sha256": sha256_file(BANK),
        "regle": payload["regle"],
        "seed": SEED_SPLIT,
    }
    if SEAL_FILE.exists():
        old = load_json(SEAL_FILE)
        if old.get("sha256_test") != digest:
            raise SystemExit("un sceau different existe deja : refus d'ecraser le test scelle")
        print("test deja scelle :", digest)
        return old
    GATE_DIR.mkdir(parents=True, exist_ok=True)
    TEST_FILE.write_bytes(raw)
    write_json(SEAL_FILE, seal)
    print("test scelle :", digest)
    print("items test :", ", ".join(test_ids))
    print(f"traces test {len(test_rows)} / entrainement {len(train_rows)} / total {len(traces)}")
    return seal


def charger_test_scelle() -> list[dict]:
    if not SEAL_FILE.exists() or not TEST_FILE.exists():
        raise SystemExit("test scelle absent : lancer d'abord --sceller")
    seal = load_json(SEAL_FILE)
    digest = sha256_file(TEST_FILE)
    if digest != seal.get("sha256_test"):
        raise SystemExit("le test scelle a change depuis le sceau : refus d'evaluer")
    payload = load_json(TEST_FILE)
    return payload["lignes"]


# ---------------------------------------------------------------------------
# Features et modele
# ---------------------------------------------------------------------------

def noms_features(organes: list[str], categories: list[str]) -> list[str]:
    names = [f"organe={o}" for o in organes]
    names += [f"categorie={c}" for c in categories]
    names += [f"organe={o}|categorie={c}" for o in organes for c in categories]
    names += [
        "mots/100",
        "caracteres/1000",
        "lignes/10",
        "options_qcm",
        "consigne_lettre",
        "contient_chiffre",
        "mot_code",
        "mot_regle",
        "mot_retiens",
        "point_interrogation",
        "nombres/10",
        "mode_completion",
        "max_tokens/160",
        "capacite_code",
    ]
    return names


def features(trace: dict, organes: list[str], categories: list[str]) -> list[float]:
    question = str(trace.get("question") or "")
    organe = trace["organe"]
    categorie = trace["categorie"]
    vecteur: list[float] = []
    vecteur += [1.0 if organe == o else 0.0 for o in organes]
    vecteur += [1.0 if categorie == c else 0.0 for c in categories]
    vecteur += [
        1.0 if (organe == o and categorie == c) else 0.0
        for o in organes
        for c in categories
    ]
    vecteur += [
        len(question.split()) / 100.0,
        len(question) / 1000.0,
        len(question.splitlines()) / 10.0,
        1.0 if re.search(r"(?m)^[A-D]\)", question) else 0.0,
        1.0 if "Réponds uniquement par la lettre" in question else 0.0,
        1.0 if re.search(r"\d", question) else 0.0,
        1.0 if re.search(r"\bcode\b", question, re.I) else 0.0,
        1.0 if re.search(r"\b(règle|regle|apprends)\b", question, re.I) else 0.0,
        1.0 if re.search(r"\bretiens\b", question, re.I) else 0.0,
        1.0 if "?" in question else 0.0,
        len(re.findall(r"\d+", question)) / 10.0,
        1.0 if trace.get("mode") == "completion" else 0.0,
        float(trace.get("max_tokens", 32)) / 160.0,
        1.0 if trace.get("capacite") == "code.generer" else 0.0,
    ]
    return vecteur


def construire_X(rows: list[dict], organes: list[str], categories: list[str]) -> np.ndarray:
    return np.asarray([features(row, organes, categories) for row in rows], dtype=np.float64)


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def fit_logistic(X: np.ndarray, y: np.ndarray, lam: float) -> dict:
    mean = X.mean(axis=0)
    scale = X.std(axis=0)
    scale[scale < 1e-9] = 1.0
    Z = (X - mean) / scale
    Z = np.concatenate([np.ones((len(Z), 1)), Z], axis=1)
    w = np.zeros(Z.shape[1], dtype=np.float64)
    for _ in range(60):
        p = sigmoid(Z @ w)
        W = np.maximum(p * (1.0 - p), 1e-9)
        grad = Z.T @ (p - y) / len(y)
        grad[1:] += lam * w[1:]
        H = (Z.T * W) @ Z / len(y)
        H[1:, 1:] += lam * np.eye(Z.shape[1] - 1)
        H += 1e-6 * np.eye(Z.shape[1])
        step = np.linalg.solve(H, grad)
        w -= step
        if float(np.max(np.abs(step))) < 1e-9:
            break
    return {
        "weights": [float(v) for v in w],
        "mean": [float(v) for v in mean],
        "scale": [float(v) for v in scale],
        "lambda": float(lam),
    }


def predict_proba(X: np.ndarray, model: dict) -> np.ndarray:
    mean = np.asarray(model["mean"], dtype=np.float64)
    scale = np.asarray(model["scale"], dtype=np.float64)
    w = np.asarray(model["weights"], dtype=np.float64)
    Z = (X - mean) / scale
    Z = np.concatenate([np.ones((len(Z), 1)), Z], axis=1)
    return sigmoid(Z @ w)


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-9, 1.0 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


# ---------------------------------------------------------------------------
# Calibration et evaluation
# ---------------------------------------------------------------------------

def decouper_calibration(train_rows: list[dict]) -> tuple[list[dict], list[dict], list[str]]:
    items = sorted({row["item_id"] for row in train_rows if row["role"] == "item"})
    bank = load_json(BANK)
    by_cat = {cat: [it["id"] for it in bank["items"] if it["categorie"] == cat and it["id"] in items] for cat in TEST_PER_CATEGORY}
    rng = random.Random(SEED_CAL)
    cal_ids: list[str] = []
    for categorie, n in CAL_PER_CATEGORY.items():
        cal_ids.extend(rng.sample(by_cat[categorie], n))
    cal_set = set(cal_ids)
    cal_rows = [row for row in train_rows if row["item_id"] in cal_set]
    fit_rows = [row for row in train_rows if row["item_id"] not in cal_set]
    return fit_rows, cal_rows, sorted(cal_ids)


def candidats_pour(trace: dict, organes: list[str], mode: str) -> list[str]:
    if mode == "texte":
        return [o for o in organes if trace["capacites"][o] == "texte.generer"]
    return list(organes)


def choisir_seuil(rows: list[dict], probas: dict[str, float], organes: list[str], mode: str) -> tuple[float, dict]:
    par_item: dict[str, list[tuple[str, float]]] = {}
    for row in rows:
        if row["role"] != "item":
            continue
        par_item.setdefault(row["item_id"], []).append((row["organe"], probas[row["trace_id"]]))
    items = []
    for item_id, values in sorted(par_item.items()):
        candidats = [o for o in organes if o in {v[0] for v in values}]
        if mode == "texte":
            candidats = [o for o in candidats if rows[0]["capacites"][o] == "texte.generer"]
        best_organ, best_p = max(((o, p) for o, p in values if o in candidats), key=lambda x: x[1])
        verdict = next(r["verdict"] for r in rows if r["item_id"] == item_id and r["organe"] == best_organ)
        items.append({"item_id": item_id, "organe": best_organ, "p": best_p, "verdict": verdict})
    items.sort(key=lambda x: -x["p"])
    best = None
    for k in range(1, len(items) + 1):
        seuil = items[k - 1]["p"] - 1e-9
        appels = [x for x in items if x["p"] >= seuil]
        utiles = sum(1 for x in appels if x["verdict"] == "juste")
        precision = utiles / len(appels) if appels else 0.0
        if precision >= SEUIL_CIBLE:
            if best is None or len(appels) > best["appels"] or (len(appels) == best["appels"] and precision > best["precision"]):
                best = {"seuil": seuil, "appels": len(appels), "utiles": utiles, "precision": precision}
    if best is None:
        # Aucun seuil n'atteint 90 % : on garde le seuil qui maximise la precision,
        # puis la couverture.  L'echec sera publie.
        for k in range(1, len(items) + 1):
            seuil = items[k - 1]["p"] - 1e-9
            appels = [x for x in items if x["p"] >= seuil]
            utiles = sum(1 for x in appels if x["verdict"] == "juste")
            precision = utiles / len(appels) if appels else 0.0
            if best is None or precision > best["precision"] or (precision == best["precision"] and len(appels) > best["appels"]):
                best = {"seuil": seuil, "appels": len(appels), "utiles": utiles, "precision": precision}
    return best["seuil"], best


def evaluer(rows: list[dict], model: dict, seuil: float, organes: list[str], categories: list[str], mode: str) -> dict:
    X = construire_X(rows, organes, categories)
    p = predict_proba(X, model)
    probas = {row["trace_id"]: float(p[i]) for i, row in enumerate(rows)}
    par_item: dict[str, list[dict]] = {}
    for row in rows:
        if row["role"] == "item":
            par_item.setdefault(row["item_id"], []).append(row)
    systeme = load_json(SYSTEME)
    default = systeme["routes"]["texte.generer"][0]
    details = []
    for item_id, item_rows in sorted(par_item.items()):
        candidats = [r for r in item_rows if mode == "tous" or r["capacite"] == "texte.generer"]
        best = max(candidats, key=lambda r: probas[r["trace_id"]])
        call = bool(probas[best["trace_id"]] >= seuil)
        utile = bool(call and best["verdict"] == "juste")
        erreur = 0 if utile else 1
        baseline_row = next(r for r in item_rows if r["organe"] == default)
        baseline_utile = baseline_row["verdict"] == "juste"
        baseline_erreur = 0 if baseline_utile else 1
        details.append(
            {
                "item_id": item_id,
                "categorie": best["categorie"],
                "organe_choisi": best["organe"],
                "probabilite": round(probas[best["trace_id"]], 6),
                "appel": call,
                "verdict": best["verdict"],
                "utile": utile,
                "erreur": erreur,
                "baseline_organe": default,
                "baseline_verdict": baseline_row["verdict"],
                "baseline_utile": baseline_utile,
                "baseline_erreur": baseline_erreur,
            }
        )
    appels = [d for d in details if d["appel"]]
    utiles = [d for d in appels if d["utile"]]
    precision = len(utiles) / len(appels) if appels else 0.0
    couverture = len(appels) / len(details) if details else 0.0
    erreur_moyenne = float(np.mean([d["erreur"] for d in details])) if details else 1.0
    baseline_erreur = float(np.mean([d["baseline_erreur"] for d in details])) if details else 1.0
    reduction = baseline_erreur - erreur_moyenne
    return {
        "mode_candidats": mode,
        "n_items": len(details),
        "appels": len(appels),
        "appels_utiles": len(utiles),
        "taux_appels_utiles": round(precision, 4),
        "couverture": round(couverture, 4),
        "erreur_moyenne": round(erreur_moyenne, 4),
        "baseline_organe": default,
        "baseline_erreur_moyenne": round(baseline_erreur, 4),
        "reduction_erreur": round(reduction, 4),
        "succes": bool(len(appels) > 0 and precision >= SEUIL_CIBLE and reduction > 0),
        "details": details,
    }


def entrainer() -> dict:
    traces = charger_traces()
    train_rows, test_rows, test_ids = decouper_test(traces)
    if not SEAL_FILE.exists():
        raise SystemExit("test non scelle : lancer d'abord --sceller")
    seal = load_json(SEAL_FILE)
    if sha256_file(TEST_FILE) != seal.get("sha256_test"):
        raise SystemExit("test scelle modifie : refus d'entrainer")
    if sorted(test_ids) != sorted(seal.get("test_items", [])):
        raise SystemExit("items test differents du sceau")
    organes = sorted({row["organe"] for row in traces})
    categories = list(CATEGORIES)
    capacites = {row["organe"]: row["capacite"] for row in traces}
    for row in traces:
        row["capacites"] = capacites
    fit_rows, cal_rows, cal_ids = decouper_calibration(train_rows)
    X_fit = construire_X(fit_rows, organes, categories)
    y_fit = np.asarray([row["gain"] for row in fit_rows], dtype=np.float64)
    X_cal = construire_X(cal_rows, organes, categories)
    y_cal = np.asarray([row["gain"] for row in cal_rows], dtype=np.float64)
    resultats_lambda = []
    meilleur = None
    for lam in LAMBDAS:
        model = fit_logistic(X_fit, y_fit, lam)
        p_cal = predict_proba(X_cal, model)
        loss = log_loss(y_cal, p_cal)
        resultats_lambda.append({"lambda": lam, "log_loss_calibration": round(loss, 6)})
        if meilleur is None or loss < meilleur[0]:
            meilleur = (loss, lam, model)
    loss, lam, model_cal = meilleur
    probas_cal = {row["trace_id"]: float(predict_proba(construire_X([row], organes, categories), model_cal)[0]) for row in cal_rows}
    seuil, cal_metrics = choisir_seuil(cal_rows, probas_cal, organes, "texte")
    # Modele final : tout l'entrainement, meme lambda, meme seuil.
    X_train = construire_X(train_rows, organes, categories)
    y_train = np.asarray([row["gain"] for row in train_rows], dtype=np.float64)
    model = fit_logistic(X_train, y_train, lam)
    model.update(
        {
            "schema": "numenia.s56.gate.modele/1",
            "session": "S56",
            "date": now_iso(),
            "organes": organes,
            "categories": categories,
            "noms_features": noms_features(organes, categories),
            "seuil": float(seuil),
            "seuil_cible": SEUIL_CIBLE,
            "lambda_choisi": float(lam),
            "calibration": {
                "items": cal_ids,
                "log_loss": round(loss, 6),
                "resultats_lambda": resultats_lambda,
                "seuil": round(float(seuil), 6),
                "appels": cal_metrics["appels"],
                "utiles": cal_metrics["utiles"],
                "precision": round(cal_metrics["precision"], 4),
            },
            "entrainement": {
                "n_traces": len(train_rows),
                "n_items": len({row["item_id"] for row in train_rows if row["role"] == "item"}),
                "n_persistantes": sum(1 for row in train_rows if row["role"] != "item"),
                "n_positifs": int(y_train.sum()),
                "n_negatifs": int(len(y_train) - y_train.sum()),
                "test_scelle_sha256": seal["sha256_test"],
                "test_items": test_ids,
            },
            "role": "predire si un appel d'organe apporte un gain ; ne modifie aucun poids",
        }
    )
    write_json(MODEL_FILE, model)
    eval_texte = evaluer(test_rows, model, seuil, organes, categories, "texte")
    eval_tous = evaluer(test_rows, model, seuil, organes, categories, "tous")
    evaluation = {
        "schema": "numenia.s56.gate.evaluation/1",
        "session": "S56",
        "date": now_iso(),
        "test_scelle_sha256": seal["sha256_test"],
        "test_items": test_ids,
        "seuil": round(float(seuil), 6),
        "lambda": float(lam),
        "calibration": model["calibration"],
        "primaire_texte_11_organes": eval_texte,
        "secondaire_tous_13_organes": eval_tous,
        "succes_primaire": eval_texte["succes"],
        "succes_secondaire": eval_tous["succes"],
    }
    write_json(EVAL_FILE, evaluation)
    ecrire_rapport(model, evaluation)
    print("modele gate sauve :", MODEL_FILE)
    print(f"lambda {lam} ; seuil {seuil:.6f} ; calibration {cal_metrics['utiles']}/{cal_metrics['appels']} utiles")
    print(
        "test primaire (11 texte) : "
        f"{eval_texte['appels_utiles']}/{eval_texte['appels']} appels utiles "
        f"({eval_texte['taux_appels_utiles']:.1%}), erreur {eval_texte['erreur_moyenne']:.3f} "
        f"vs baseline {eval_texte['baseline_erreur_moyenne']:.3f}, "
        f"reduction {eval_texte['reduction_erreur']:+.3f}, succes={eval_texte['succes']}"
    )
    print(
        "test secondaire (13 organes) : "
        f"{eval_tous['appels_utiles']}/{eval_tous['appels']} appels utiles "
        f"({eval_tous['taux_appels_utiles']:.1%}), erreur {eval_tous['erreur_moyenne']:.3f} "
        f"vs baseline {eval_tous['baseline_erreur_moyenne']:.3f}, "
        f"reduction {eval_tous['reduction_erreur']:+.3f}, succes={eval_tous['succes']}"
    )
    return evaluation


def ecrire_rapport(model: dict, evaluation: dict) -> None:
    prim = evaluation["primaire_texte_11_organes"]
    sec = evaluation["secondaire_tous_13_organes"]
    lignes = [
        "# S56 — Gate de l'orchestrateur",
        "",
        f"Date : {evaluation['date']}. Session S56.",
        "",
        "## Protocole",
        "",
        "- Source : 546 traces S55 (`data/lab/s55/preuves/*.json`), 13 organes × 40 items + 26 appels persistants.",
        f"- Test scellé AVANT entraînement : {evaluation['test_items']} "
        f"({evaluation['test_scelle_sha256'][:16]}…), 10 items × 13 organes = 130 traces.",
        f"- Entraînement : {model['entrainement']['n_traces']} traces "
        f"({model['entrainement']['n_items']} items + {model['entrainement']['n_persistantes']} persistantes).",
        f"- Modèle : régression logistique locale (lambda {evaluation['lambda']}), "
        f"seuil {evaluation['seuil']:.6f} réglé sur calibration interne.",
        "- Aucun poids d'organe modifié, aucun appel réseau, aucune fusion.",
        "",
        "## Résultat sur le test scellé",
        "",
        "| Périmètre | Appels | Appels utiles | Taux utile | Erreur moyenne | Baseline | Réduction | Succès |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
        f"| Primaire : 11 organes `texte.generer` | {prim['appels']}/{prim['n_items']} | {prim['appels_utiles']} | {prim['taux_appels_utiles']:.1%} | {prim['erreur_moyenne']:.3f} | {prim['baseline_erreur_moyenne']:.3f} | {prim['reduction_erreur']:+.3f} | {'oui' if prim['succes'] else 'non'} |",
        f"| Secondaire : 13 organes mesurés | {sec['appels']}/{sec['n_items']} | {sec['appels_utiles']} | {sec['taux_appels_utiles']:.1%} | {sec['erreur_moyenne']:.3f} | {sec['baseline_erreur_moyenne']:.3f} | {sec['reduction_erreur']:+.3f} | {'oui' if sec['succes'] else 'non'} |",
        "",
        "Critère de succès : taux d'appels utiles ≥ 90 % ET réduction d'erreur moyenne > 0.",
        "",
        (
            "Conclusion : échec publié non maquillé — le gate n'atteint pas son critère "
            f"(primaire {prim['appels_utiles']}/10 appels utiles, réduction {prim['reduction_erreur']:+.3f})."
            if not prim["succes"]
            else f"Conclusion : succès — primaire {prim['appels_utiles']}/10 utiles, réduction {prim['reduction_erreur']:+.3f}."
        ),
        "",
        "## Détail par item (primaire)",
        "",
        "| Item | Catégorie | Organe choisi | P(utile) | Appel | Verdict | Baseline |",
        "|---|---|---|---:|---|---|---|",
    ]
    for d in prim["details"]:
        lignes.append(
            f"| {d['item_id']} | {d['categorie']} | `{d['organe_choisi']}` | {d['probabilite']:.3f} | "
            f"{'oui' if d['appel'] else 'non'} | {d['verdict']} | {d['baseline_verdict']} |"
        )
    lignes += [
        "",
        "## Limites",
        "",
        "- 10 items de test seulement : une précision de 90 % correspond à 9 appels justes sur 10 ; l'intervalle de confiance est large.",
        "- Le gate apprend sur des traces d'organes figés ; il ne prouve pas une généralisation à d'autres questions ou d'autres organes.",
        "- Les 2 organes `code.generer` sont dans l'entraînement (546 traces) mais ne sont pas candidats pour les items texte du périmètre primaire.",
        "- Le gate ne modifie aucun poids et n'écrit aucune réponse : il choisit seulement d'appeler ou de s'abstenir.",
        "",
    ]
    REPORT_FILE.write_text("\n".join(lignes), encoding="utf-8")


# ---------------------------------------------------------------------------
# Orchestrateur : routage avec gate
# ---------------------------------------------------------------------------

def charger_modele() -> dict:
    if not MODEL_FILE.exists():
        raise SystemExit("modele gate absent : lancer --entrainer")
    return load_json(MODEL_FILE)


def choisir_organe(capacite: str, question: str, model: dict | None = None) -> dict:
    """Choisit un organe pour une question, ou s'abstient, sans appeler de modele."""
    model = model or charger_modele()
    organes = list(model["organes"])
    categories = list(model["categories"])
    # Trace fictive : la categorie est deduite de la question par mots-cles simples.
    q = question.lower()
    if "code secret" in q or "retiens" in q:
        categorie = "memoire_persistante"
    elif "apprends" in q or "règle" in q or "regle" in q or "langue imaginaire" in q:
        categorie = "apprentissage_contexte"
    elif "suite" in q or "escargot" in q or "combien" in q and "?" in q and "x" in q:
        categorie = "qi_blague"
    elif "retiens" in q or "code" in q:
        categorie = "memoire_contexte"
    else:
        categorie = "savoir"
    # Les candidats sont les organes de la capacite, dans l'ordre de la route S54.
    systeme = load_json(SYSTEME)
    candidats = list(systeme["routes"].get(capacite, []))
    if not candidats:
        return {"ok": False, "abstention": True, "raison": "capacite_non_couverte", "capacite": capacite}
    rows = []
    for organe in candidats:
        if organe not in organes:
            continue
        rows.append(
            {
                "trace_id": f"{organe}|question",
                "organe": organe,
                "capacite": capacite,
                "mode": "chat",
                "max_tokens": 32,
                "item_id": "question",
                "categorie": categorie,
                "question": question,
                "verdict": "inconnu",
                "gain": 0,
                "role": "item",
            }
        )
    if not rows:
        return {"ok": False, "abstention": True, "raison": "aucun_candidat", "capacite": capacite}
    X = construire_X(rows, organes, categories)
    p = predict_proba(X, model)
    best_i = int(np.argmax(p))
    best = rows[best_i]
    seuil = float(model["seuil"])
    call = bool(p[best_i] >= seuil)
    return {
        "ok": True,
        "capacite": capacite,
        "categorie_estimee": categorie,
        "choix": best["organe"],
        "probabilite": round(float(p[best_i]), 6),
        "seuil": seuil,
        "appel": call,
        "abstention": not call,
        "candidats": [r["organe"] for r in rows],
        "probabilites": {r["organe"]: round(float(p[i]), 6) for i, r in enumerate(rows)},
    }


def route_gate(capacite: str, entree, *, desactives=None) -> dict:
    """Route S54 + gate S56 : appelle l'organe choisi si le gate l'accepte."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import s54_system as s54  # noqa: E402

    if isinstance(entree, str):
        question = entree
    elif isinstance(entree, dict):
        question = str(entree.get("prompt", ""))
    else:
        question = str(entree)
    decision = choisir_organe(capacite, question)
    if not decision.get("ok") or decision.get("abstention"):
        return {
            "ok": False,
            "abstention": True,
            "capacite": capacite,
            "gate": decision,
            "erreur": {"code": "gate_abstention", "message": "le gate s'abstient : aucun appel utile attendu"},
        }
    reponse = s54.appel_organe(decision["choix"], entree, desactives=desactives)
    reponse["gate"] = decision
    return reponse


def main() -> int:
    parser = argparse.ArgumentParser(description="S56 - gate de l'orchestrateur")
    parser.add_argument("--sceller", action="store_true", help="sceller le test avant entrainement")
    parser.add_argument("--entrainer", action="store_true", help="entrainer, calibrer et evaluer sur le test scelle")
    parser.add_argument("--evaluer", action="store_true", help="reevaluer le modele sur le test scelle")
    parser.add_argument("--tout", action="store_true", help="sceller puis entrainer et evaluer")
    parser.add_argument("--choisir", help="choisir un organe pour une question (sans appel)")
    args = parser.parse_args()
    if args.sceller:
        sceller()
        return 0
    if args.choisir:
        print(json.dumps(choisir_organe("texte.generer", args.choisir), ensure_ascii=False, indent=1))
        return 0
    if args.tout:
        sceller()
        entrainer()
        return 0
    if args.entrainer:
        entrainer()
        return 0
    if args.evaluer:
        model = charger_modele()
        test_rows = charger_test_scelle()
        organes = list(model["organes"])
        categories = list(model["categories"])
        for row in test_rows:
            row["capacites"] = {o: ("code.generer" if o in ("s50/qwen2.5-coder-7b", "s50/seed-coder-8b") else "texte.generer") for o in organes}
        eval_texte = evaluer(test_rows, model, float(model["seuil"]), organes, categories, "texte")
        eval_tous = evaluer(test_rows, model, float(model["seuil"]), organes, categories, "tous")
        print(json.dumps({"primaire": {k: v for k, v in eval_texte.items() if k != "details"}, "secondaire": {k: v for k, v in eval_tous.items() if k != "details"}}, ensure_ascii=False, indent=1))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
