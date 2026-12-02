#!/usr/bin/env python3
"""S31 -- LES MESURES, PRISES SUR LE CANAL REEL (HTTP/SSE), PAS EN PROCESSUS.

Le juge V1 ne dit pas « le moteur synthetise vite » : il dit « le son arrive
moins de 600 ms apres le premier caractere ». Ce fichier parle donc au serveur
qui tourne, horodate chaque evenement a son arrivee, et publie les 20 lignes.

    V1  latence vocale    1er caractere -> 1er segment audio, 20 questions
    V1  file audio        l'arrivee de chaque segment contre la fin du precedent
    V2  corps             presence et role des couches dans le front servi
    V3  origine           chaque segment porte qui parle (donnee + couleur)
    V4  recul             generation coupee : le son ne survit pas au texte
    V5  cout              0 appel sur toute la chaine
    V5  blanc             aucun silence > 1 000 ms au milieu d'une reponse
    V5  planchers S30     relus dans les fichiers de S30, pas reecrits

    python scripts/lab/s31_mesure.py --port 8768
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

S31 = ROOT / "data" / "lab" / "s31"
SORTIE = S31 / "mesure.json"


def _get(base: str, chemin: str, timeout: float = 120.0) -> bytes:
    with urllib.request.urlopen(base + chemin, timeout=timeout) as r:
        return r.read()


def _sse(base: str, chemin: str) -> dict:
    """Chaque evenement avec son heure d'arrivee reelle (ms depuis l'envoi)."""
    t0 = time.perf_counter()
    evs, arrivees = [], []
    with urllib.request.urlopen(base + chemin, timeout=300) as r:
        for brute in r:
            ligne = brute.decode("utf-8").strip()
            if not ligne.startswith("data: "):
                continue
            arrivees.append((time.perf_counter() - t0) * 1000)
            evs.append(json.loads(ligne[6:]))
    return {"evenements": evs, "arrivees": arrivees}


def questions(n: int) -> list[str]:
    """Les questions qui repondent localement par une VRAIE phrase longue.

    Un refus (« je ne sais pas ») n'est pas une reponse : le mesurer donnerait
    une latence sur 14 caracteres. Et une reponse d'un seul mot ne dit rien de
    la file audio : il faut plusieurs segments pour juger le silence entre eux.
    """
    o = json.loads((ROOT / "data" / "lab" / "s27" / "oracle_v2.json").read_text(encoding="utf-8"))
    cands = [t for t in o["triplets"]
             if len(t.get("reponse", "")) >= 120
             and t["reponse"].strip().lower() != "je ne sais pas"]
    vues, out = set(), []
    pas = max(1, len(cands) // max(1, n))
    for i in range(0, len(cands), pas):
        q = cands[i]["question"]
        if q in vues:
            continue
        vues.add(q)
        out.append(q)
        if len(out) >= n + 10:
            break
    return out


def trois_origines(base: str) -> list[dict]:
    """V3 : trois lectures qui ne viennent pas du meme organe."""
    qs = ["Quelle est la capitale de Orvjorcel ?",
          "Quelle est le fleuve du pays dont la langue est le lceljorgalien ?",
          "Quel est le résultat de la soustraction de 318 moins 169 ?"]
    out = []
    for q in qs:
        r = _sse(base, "/api/flux?q=" + urllib.parse.quote(q))
        evs = r["evenements"]
        local = next((e for e in evs if e["type"] == "local"), None)
        voix = [e for e in evs if e["type"] == "voix"]
        out.append({"question": q, "origine": (local or {}).get("origine"),
                    "reponse": (local or {}).get("reponse"),
                    "voix_origine": voix[0]["origine"] if voix else None,
                    "segments": len(voix)})
    return out


def une_question(base: str, question: str) -> dict:
    r = _sse(base, "/api/flux?q=" + urllib.parse.quote(question))
    evs, arr = r["evenements"], r["arrivees"]
    local = next(((a, e) for a, e in zip(arr, evs) if e["type"] == "local"), None)
    voix = [(a, e) for a, e in zip(arr, evs) if e["type"] == "voix"]
    fin = next((e for e in evs if e["type"] == "fin"), None)
    if local is None:
        return {"question": question, "local": False, "refus": True,
                "appel": bool(fin and fin.get("appel"))}
    t_local, e_local = local
    latence = round(voix[0][0] - t_local, 1) if voix else None
    # la file : le segment i doit arriver avant la fin du segment i-1
    file, fin_prec = [], None
    for a, e in voix:
        file.append({"i": e["i"], "arrivee_ms": round(a, 1), "duree_ms": e["duree_ms"],
                     "marge_ms": None if fin_prec is None else round(fin_prec - a, 1)})
        fin_prec = max(a, fin_prec or 0) + e["duree_ms"]
    trous = [round(b - a, 1) for a, b in zip(arr, arr[1:])]
    return {
        "question": question, "local": True, "refus": False,
        "reponse": e_local.get("reponse"), "origine": e_local.get("origine"),
        "appel": bool(fin and fin.get("appel")),
        "premier_caractere_ms": round(t_local, 1),
        "premier_son_ms": round(voix[0][0], 1) if voix else None,
        "latence_ms": latence,
        "segments": len(voix), "duree_son_ms": round(sum(e["duree_ms"] for _, e in voix), 1),
        "file": file,
        "marge_min_ms": min((f["marge_ms"] for f in file if f["marge_ms"] is not None),
                            default=None),
        "plus_grand_trou_evenements_ms": max(trous) if trous else None,
        "origines": sorted({e.get("origine") for _, e in voix}),
        "total_ms": round(arr[-1], 1) if arr else None,
    }


def corps(page: str) -> dict:
    """Le front servi contient-il le corps, la bouche prioritaire, le liseré ?"""
    besoin = {
        "couches": [r'id="corps"', r'id="balancement"', r'class="lueur"',
                    r'class="liseré"', r'class="iris"', r'class="paupiere"',
                    r'id="bouche"'],
        "bouche_rms": [r"getByteTimeDomainData", r"createAnalyser", r"--bouche"],
        "vrm": [r'/corps/avatar\.vrm', r"VRMLoaderPlugin", r"expressionManager",
                r"setValue\('aa'", r"getNormalizedBoneNode"],
        "clignement": [r"2000 \+ Math\.random\(\) \* 4000", r"setBlink"],
        "balancement": [r"getNormalizedBoneNode\('neck'\)", r"Math\.sin"],
        "origine_couleur": [r"COULEURS = \{REGLE:", r"setOrigine"],
        "badge_texte": [r'id="orig"', r"tag\(tags, ev\.origine\)"],
        "voix_front": [r"decodeAudioData", r"jouerSegment", r"couperVoix"],
    }
    out = {}
    for k, motifs in besoin.items():
        manquants = [m for m in motifs if not re.search(m, page)]
        out[k] = {"present": not manquants, "manquants": manquants}
    return out


def recul(base: str) -> dict:
    """V4 : une generation neuve coupe le son de la precedente, cote serveur."""
    texte = ("Le monde verifie avant que la copie n'entre, et la voix obeit a la "
             "meme loi que les mots : toujours dire qui parle, jamais parler sur "
             "un texte efface.")
    r = _sse(base, "/api/voix?texte=" + urllib.parse.quote(texte) + "&origine=REGLE")
    etat0 = json.loads(_get(base, "/api/etat"))
    r2 = _sse(base, "/api/voix?texte="
              + urllib.parse.quote("Cette autre phrase coupe la precedente.") + "&origine=TETE")
    etat1 = json.loads(_get(base, "/api/etat"))
    gen1 = next((e["gen"] for e in r["evenements"] if e["type"] == "voix"), None)
    gen2 = next((e["gen"] for e in r2["evenements"] if e["type"] == "voix"), None)
    return {"segments_coupes": len([e for e in r["evenements"] if e["type"] == "voix"]),
            "gen_avant": gen1, "gen_apres": gen2,
            "generation_incrementee": bool(gen1 and gen2 and gen2 > gen1),
            "coupees_serveur": etat1["voix"]["coupees"] - etat0["voix"]["coupees"],
            "regle": ("le front coupe toutes les sources et remet la bouche a zero ; "
                      "rien n'est rejoue hors generation")}


def planchers() -> dict:
    """Les planchers de S30 : relus, jamais reecrits par S31."""
    idn = json.loads((ROOT / "data" / "lab" / "s30" / "identite.json").read_text(encoding="utf-8"))
    acq = json.loads((ROOT / "data" / "lab" / "s30" / "acquisition.json").read_text(encoding="utf-8"))
    return {"identite": {"atteints": idn["atteints"], "n": idn["n"], "ecarts": idn["ecarts"],
                         "verdict": idn["verdict"]},
            "b3": {"ratio_min_e1_e4": acq["b3"]["ratio_min_e1_e4"],
                   "seuil": acq["b3"]["seuil"], "verdict": acq["verdict"]},
            "intacts": idn["atteints"] == idn["n"] == 1418
                       and idn["ecarts"] == 0 and acq["b3"]["ratio_min_e1_e4"] >= 0.95}


def main() -> None:
    ap = argparse.ArgumentParser(description="S31 : la voix et le corps mesures")
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    base = "http://127.0.0.1:%d" % a.port

    etat0 = json.loads(_get(base, "/api/etat"))
    lignes, refusees = [], 0
    for q in questions(a.n + 8):
        if len(lignes) >= a.n:
            break
        r = une_question(base, q)
        if r.get("refus"):
            refusees += 1
            continue
        lignes.append(r)
    trois = trois_origines(base)
    page = _get(base, "/").decode("utf-8")
    etat1 = json.loads(_get(base, "/api/etat"))

    lat = [l["latence_ms"] for l in lignes if l["latence_ms"] is not None]
    marges = [l["marge_min_ms"] for l in lignes if l.get("marge_min_ms") is not None]
    couts = [l["appel"] for l in lignes]
    trous = [l["plus_grand_trou_evenements_ms"] for l in lignes
             if l["plus_grand_trou_evenements_ms"] is not None]
    c = corps(page)
    out = {
        "schema": "numenia.s31.mesure/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "port": a.port,
        "nature": ("les juges de S31 mesures sur le canal reel (HTTP/SSE) : la voix "
                   "est un organe local, le corps vit dans le front, l'origine se "
                   "voit et se lit"),
        "V1": {
            "n": len(lignes), "refusees": refusees,
            "latence_ms": {"min": min(lat) if lat else None,
                           "mediane": round(sorted(lat)[len(lat) // 2], 1) if lat else None,
                           "max": max(lat) if lat else None, "seuil": 600,
                           "tenu": bool(lat) and max(lat) < 600},
            "file": {"marge_min_ms": min(marges) if marges else None,
                     "silence_max_ms": 500,
                     "tenu": bool(marges) and min(marges) > -500},
            "lignes": lignes,
        },
        "V2": c,
        "V3": {"origines_vues": sorted({o for l in lignes for o in l["origines"]}
                                      | {t["origine"] for t in trois if t["origine"]}),
               "chaque_segment_porte_origine": all(l["origines"] for l in lignes)
                                                and all(t["voix_origine"] for t in trois),
               "trois": trois,
               "badge_texte": c["badge_texte"]["present"],
               "couleur": c["origine_couleur"]["present"]},
        "V4": recul(base),
        "V5": {
            "cout": {"appels": sum(1 for x in couts if x),
                     "etat_appels_avant": etat0["appels"], "etat_appels_apres": etat1["appels"],
                     "attendu": 0,
                     "tenu": not any(couts) and etat1["appels"] == etat0["appels"]},
            "blanc": {"plus_grand_trou_ms": max(trous) if trous else None,
                      "seuil": 1000, "tenu": bool(trous) and max(trous) < 1000},
            "planchers_s30": planchers(),
            "organe": etat1["organe_voix"],
        },
    }
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    v1 = out["V1"]
    print("[V1] %d questions | latence 1er son : min %.1f, mediane %.1f, max %.1f ms -> %s"
          % (v1["n"], v1["latence_ms"]["min"] or 0, v1["latence_ms"]["mediane"] or 0,
             v1["latence_ms"]["max"] or 0, "TENU" if v1["latence_ms"]["tenu"] else "ECHEC"))
    print("[V1] file : marge min %s ms (negatif = en avance) -> %s"
          % (v1["file"]["marge_min_ms"], "TENU" if v1["file"]["tenu"] else "ECHEC"))
    print("[V2] corps :", {k: v["present"] for k, v in out["V2"].items()})
    print("[V3] origines vues :", out["V3"]["origines_vues"],
          "| couleur", out["V3"]["couleur"], "| badge", out["V3"]["badge_texte"])
    print("[V4] recul : generation %s -> %s, coupees serveur %d"
          % (out["V4"]["gen_avant"], out["V4"]["gen_apres"], out["V4"]["coupees_serveur"]))
    print("[V5] cout %d appel (etat %d -> %d) | blanc max %s ms | planchers S30 %s"
          % (out["V5"]["cout"]["appels"], out["V5"]["cout"]["etat_appels_avant"],
             out["V5"]["cout"]["etat_appels_apres"], out["V5"]["blanc"]["plus_grand_trou_ms"],
             "INTACTS" if out["V5"]["planchers_s30"]["intacts"] else "ROMPUS"))
    print("[mesure] ecrit %s" % SORTIE.relative_to(ROOT))


if __name__ == "__main__":
    main()
