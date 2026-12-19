#!/usr/bin/env python3
"""S56 — relance supplementaire UNIQUE de la troncature critique Q03 d'ornith.

Etape 3 de la session : la preuve v2 de s50/ornith-9b-uncensored garde une
troncature critique Q03 apres la relance unique de campagne (budget etendu
1024 deja utilise). Ce script refait UN appel Q03, meme prompt, meme mode,
budget etendu 1024, et journalise le resultat dans la preuve. Si la sortie
reste sans reponse exploitable, le verdict reste non_reponse et il est publie.
Aucun autre item, aucune autre preuve, aucune note n'est modifiee.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s56_relance_q03.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s54_system as s54  # noqa: E402
import s56_bench_v2 as bench  # noqa: E402

ID = "s50/ornith-9b-uncensored"
QID = "Q03"
PREUVE = ROOT / "data" / "lab" / "s55" / "v2" / "preuves" / "s50-ornith-9b-uncensored.json"


def sha256_texte(texte: str) -> str:
    return hashlib.sha256(str(texte).encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Relance supplementaire unique Q03 ornith")
    parser.add_argument("--timeout", type=int, default=1800, help="timeout du worker en secondes")
    args = parser.parse_args()
    timeout_worker = int(args.timeout)
    bank, seal = bench.charger_banque_scellee()
    preuve = json.loads(PREUVE.read_text(encoding="utf-8"))
    assert preuve.get("ok") is True and preuve.get("id") == ID
    assert preuve.get("banque_sha256") == seal["sha256_banque"]
    assert QID in (preuve.get("troncatures_critiques") or [])
    assert preuve["verdicts"][QID]["verdict"] == "non_reponse"

    item = next(it for it in bank["items"] if it["id"] == QID)
    prompt = bench.construire_prompt(item["question"], preuve["mode"], ID)
    max_tokens = bench.max_tokens_etendu(ID)
    entree = bench.entree_worker(prompt, preuve["mode"], max_tokens)
    spec = s54.SPECS_BY_ID[ID]
    avant = s54.core_state()
    t0 = time.time()
    rep = s54.executer_worker(spec, {QID: entree}, timeout=timeout_worker)
    duree = round(time.time() - t0, 1)
    apres = s54.core_state()
    if not rep.get("ok"):
        date_echec = datetime.now(timezone.utc).isoformat(timespec="seconds")
        echec = {
            "date": date_echec,
            "motif": "etape 3 : relance unique supplementaire a budget etendu apres troncature critique persistante",
            "max_tokens": max_tokens,
            "n_ctx": preuve["budget"]["n_ctx"],
            "timeout_worker_s": timeout_worker,
            "ok_worker": False,
            "erreur": rep.get("erreur"),
            "duree_s": duree,
            "appels": 0,
            "exploitable": False,
            "verdict": {"verdict": "non_reponse", "lettre": None},
            "hors_comptage_campagne": True,
        }
        preuve["relance_supplementaire_q03"] = echec
        preuve["garde"]["lot_A"]["relance_supplementaire_q03"] = {
            "date": date_echec,
            "max_tokens": max_tokens,
            "finish_reason": None,
            "truncated": False,
            "exploitable": False,
            "critique": True,
            "ok_worker": False,
            "timeout_worker_s": timeout_worker,
            "hors_comptage_campagne": True,
        }
        PREUVE.write_text(json.dumps(preuve, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"ok": False, "erreur": rep.get("erreur"), "duree_s": duree}, ensure_ascii=False))
        return 1

    out = rep["sorties"][QID]
    texte = out.get("texte", "")
    exploitable = bench.sortie_exploitable(QID, texte, bank, ID)
    verdict = bench.juger_item(texte, item)
    texte_precedent = preuve["reponses"].get(QID, "")
    enregistrement = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "motif": "etape 3 : relance unique supplementaire a budget etendu apres troncature critique persistante",
        "max_tokens": max_tokens,
        "n_ctx": preuve["budget"]["n_ctx"],
        "timeout_worker_s": timeout_worker,
        "ok_worker": True,
        "finish_reason": out.get("finish_reason"),
        "truncated": bool(out.get("truncated")),
        "exploitable": bool(exploitable),
        "verdict": verdict,
        "duree_s": duree,
        "appels": 1,
        "texte": texte,
        "texte_sha256": sha256_texte(texte),
        "identique_a_la_relance_de_campagne": sha256_texte(texte) == sha256_texte(texte_precedent),
        "coeur_inchange": avant.get("sha256_fichier") == apres.get("sha256_fichier") == avant.get("sha256_attendu_meta"),
    }
    preuve["relance_supplementaire_q03"] = enregistrement
    preuve["garde"]["lot_A"]["relance_supplementaire_q03"] = {
        "date": enregistrement["date"],
        "max_tokens": max_tokens,
        "finish_reason": enregistrement["finish_reason"],
        "truncated": enregistrement["truncated"],
        "exploitable": enregistrement["exploitable"],
        "critique": bool(enregistrement["truncated"] and not exploitable),
        "hors_comptage_campagne": True,
    }
    resultat = "toujours_non_reponse"
    if exploitable:
        resultat = "exploitable"
        preuve["reponses"][QID] = texte
        preuve["verdicts"][QID] = {"verdict": verdict["verdict"], "lettre": verdict.get("lettre")}
        preuve["troncatures"][QID] = bool(out.get("truncated"))
        preuve["troncatures_critiques"] = [x for x in preuve["troncatures_critiques"] if x != QID]
        verdicts_complets = {}
        for it in bank["items"]:
            v = preuve["verdicts"][it["id"]]
            verdicts_complets[it["id"]] = {"verdict": v["verdict"], "lettre": v.get("lettre")}
        perso = preuve["memoire_persistante"]["verdict"]
        preuve["scores"] = bench.calculer_scores(bank, verdicts_complets, perso)
        enregistrement["verdict_avant"] = "non_reponse"
        enregistrement["verdict_apres"] = verdict["verdict"]
        print("ATTENTION : la relance supplementaire a donne une reponse exploitable ; preuve mise a jour.")
    PREUVE.write_text(json.dumps(preuve, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "resultat": resultat,
        "max_tokens": max_tokens,
        "finish_reason": enregistrement["finish_reason"],
        "truncated": enregistrement["truncated"],
        "exploitable": enregistrement["exploitable"],
        "verdict": verdict,
        "duree_s": duree,
        "identique_a_la_relance_de_campagne": enregistrement["identique_a_la_relance_de_campagne"],
        "coeur_inchange": enregistrement["coeur_inchange"],
        "troncatures_critiques": preuve["troncatures_critiques"],
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
