#!/usr/bin/env python3
"""S29-FLUX -- LE FRONT REEL, MESURE AU FIL DU CANAL (SSE).

Les mesures en processus disent ce que coute le moteur ; elles ne disent pas ce
que voit le commanditaire. Ce fichier parle au serveur qui tourne, sans torch :

    * `/api/ecoute` : 30 frappes, l'aller-retour complet (HTTP + JSON + recherche
      incrementale), pour le juge « premier caractere local < 100 ms » ;
    * `/api/flux` sur une question LOCALE : le premier evenement, le premier
      caractere, et le plus grand trou entre deux evenements du canal ;
    * `/api/flux` sur une question RELAIS (1 appel, publie) : heure d'arrivee de
      chaque evenement, `t` du premier token cote serveur, donc le SURCOUT du
      canal (arrivee - production du token) -- le juge est « < 500 ms + temps du
      premier token », et c'est ce surcout qu'il borne ;
    * `/api/bloc` sur la meme question locale : le temoin (premier caractere =
      dernier), qui ne coute aucun appel.

    python scripts/lab/s29_flux_http.py --port 8768
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

S29 = ROOT / "data" / "lab" / "s29"
SORTIE = S29 / "flux-http.json"


def _get(base: str, chemin: str) -> tuple[bytes, float]:
    t0 = time.perf_counter()
    with urllib.request.urlopen(base + chemin, timeout=300) as r:
        corps = r.read()
    return corps, (time.perf_counter() - t0) * 1000


def _sse(base: str, question: str) -> dict:
    t0 = time.perf_counter()
    arrivees, evs = [], []
    with urllib.request.urlopen(base + "/api/flux?q=" + urllib.parse.quote(question),
                                timeout=300) as r:
        for brute in r:
            ligne = brute.decode("utf-8").strip()
            if not ligne.startswith("data: "):
                continue
            arrivees.append((time.perf_counter() - t0) * 1000)
            evs.append(json.loads(ligne[6:]))
    ecarts = [round(b - a, 1) for a, b in zip(arrivees, arrivees[1:])]
    premier = next((a for a, e in zip(arrivees, evs) if e["type"] in ("local", "token")), None)
    premier_token = next((e for e in evs if e["type"] == "token"), None)
    local = next((e for e in evs if e["type"] == "local"), None)
    fin = next((e for e in evs if e["type"] == "fin"), None)
    return {
        "question": question, "evenements": len(evs),
        "premier_evenement_ms": round(arrivees[0], 1) if arrivees else None,
        "premier_caractere_ms": round(premier, 1) if premier is not None else None,
        "token_serveur_t_ms": premier_token["t"] if premier_token else None,
        "surcout_ms": (round(premier - premier_token["t"], 1)
                       if premier_token and premier is not None else None),
        "local": local["reponse"] if local else None,
        "total_ms": round(arrivees[-1], 1) if arrivees else None,
        "fin_total_ms": fin["total_ms"] if fin else None,
        "gaps_ms": ecarts,
        "plus_grand_trou_ms": max(ecarts) if ecarts else None,
        "appel": bool(fin and fin.get("appel")),
        "archive": bool(fin and fin.get("archive")),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="S29-FLUX : le front mesure")
    ap.add_argument("--port", type=int, default=8768)
    a = ap.parse_args()
    base = "http://127.0.0.1:%d" % a.port

    question_locale = "Quelle est la capitale de Orvjorcel ?"
    question_relais = ("Explique-moi pourquoi un double à triplets ne peut pas "
                       "raisonner seul, et pourquoi le maître reste nécessaire "
                       "quand la table ne trouve rien.")

    # 1. la frappe : 30 prefixes, l'aller-retour complet
    ts, reculs = [], 0
    for i in range(4, len(question_locale) + 1):
        corps, ms = _get(base, "/api/ecoute?sid=front&q=" + urllib.parse.quote(
            question_locale[:i]))
        ts.append(ms)
        d = json.loads(corps)
        reculs = d.get("recules", 0)
    ts = ts[:30]
    frappe = {"n": len(ts), "mediane_ms": round(statistics.median(ts), 2),
              "max_ms": round(max(ts), 2), "reculs": reculs,
              "juge_ms": 100, "tenu": max(ts) < 100.0}

    # 2. le flux local : premier caractere, trou du canal
    local = _sse(base, question_locale)

    # 3. le flux relais : 1 appel, surcout et trous mesures
    relais = _sse(base, question_relais)

    # 4. le temoin, sur la question locale (0 appel) : premier caractere = dernier
    corps, ms = _get(base, "/api/bloc?q=" + urllib.parse.quote(question_locale))
    bloc = json.loads(corps)
    temoin = {"premier_caractere_ms": round(ms, 2), "reponse": bloc.get("reponse"),
              "appel": bloc.get("appel"),
              "nature": "sans flux, le premier caractere arrive au temps total"}

    out = {
        "schema": "numenia.s29.flux.http/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "port": a.port,
        "frappe": frappe,
        "local": local,
        "relais": relais,
        "temoin_local": temoin,
        "juges": {
            "premier_caractere_local_ms": 100,
            "surcout_relais_ms": 500,
            "blanc_ms": 1000,
        },
    }
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[front] frappe : mediane %.2f ms, max %.2f ms, %d recul(s) -> %s"
          % (frappe["mediane_ms"], frappe["max_ms"], frappe["reculs"],
             "TENU" if frappe["tenu"] else "ECHEC"))
    print("[front] local : 1er caractere %.1f ms, trou max %s ms"
          % (local["premier_caractere_ms"] or 0, local["plus_grand_trou_ms"]))
    print("[front] relais : 1er token serveur %s ms, 1er caractere %.1f ms, "
          "surcout %s ms, trou max %s ms, %d evenement(s)"
          % (relais["token_serveur_t_ms"], relais["premier_caractere_ms"] or 0,
             relais["surcout_ms"], relais["plus_grand_trou_ms"], relais["evenements"]))
    print("[front] ecrit : %s" % SORTIE.name)


if __name__ == "__main__":
    main()
