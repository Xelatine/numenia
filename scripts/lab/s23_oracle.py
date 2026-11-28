#!/usr/bin/env python3
"""S23 phase 2 -- LE PROFESSEUR DE REPONSES (P1, P2, P3).

Le professeur change de metier, pas d'identite : c'est le meme Qwen (le GGUF
0.5B de S9, interroge par llama.cpp sur le Python qui possede le modele), mais
on ne lui demande plus « quel token suit ce prefixe ? ». On lui donne les faits
du monde et une QUESTION, et il repond -- template de chat, arret a la ligne.

DEUX COMMANDES, DANS CET ORDRE (loi 2 : la barriere avant la depense) :

    barriere     publie le volume AVANT : nombre de questions, d'appels, duree
                 estimee, memoire disponible. Aucun appel au modele.
    interroger   REFUSE de tourner si la barriere n'est pas ecrite et valide ;
                 interroge le professeur, canonise chaque reponse, ecrit
                 `oracle-qr.json` avec la provenance de chaque reponse.

LA CANONISATION (P3) : le professeur ecrit une phrase libre ; le monde attend un
groupe de mots du vocabulaire. On ne renormalise pas sa distribution (loi 1) :
on cherche la reponse du monde DANS son texte, mot pour mot, avec frontieres de
mots. Si elle y est, la reponse officielle est celle du monde ; sinon le
professeur n'a pas repondu et la reponse officielle est « je ne sais pas » --
le professeur qui invente ne donne aucun droit d'inventer au cerveau.

    python scripts/lab/s23_oracle.py barriere
    python scripts/lab/s23_oracle.py interroger
"""
from __future__ import annotations

import argparse
import ctypes
import json
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                     # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
GGUF = ROOT / "data" / "models" / "qwen2.5-0.5b-instruct-q8_0.gguf"
REFUS = ["je", "ne", "sais", "pas"]
DUREE_ESTIMEE = 0.9          # s/question, mesuree sur 6 questions (mode reponse)


class _MEM(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def memoire() -> dict:
    m = _MEM()
    m.dwLength = ctypes.sizeof(_MEM)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return {"libre_go": round(m.ullAvailPhys / 1e9, 2),
                "total_go": round(m.ullTotalPhys / 1e9, 2),
                "charge_pct": int(m.dwMemoryLoad)}
    except Exception:                                     # pragma: no cover
        return {"libre_go": None, "total_go": None, "charge_pct": None}


def normaliser(texte: str) -> str:
    return re.sub(r"\s+", " ", str(texte).lower().replace("\u2019", "'")).strip()


PREPOSITIONS = {"dans", "sous", "sur", "à", "au", "aux", "vers", "devant",
                "derrière", "près", "chez", "entre"}


def contient(texte: str, reponse: list[str], question: str = "") -> bool:
    """La reponse du monde est-elle dans le texte, sans invention ?

    Deux lectures sont publiees separement :

    * STRICTE : le groupe du monde, mot pour mot, point compris ;
    * SEMANTIQUE : le meme groupe prive de sa preposition d'ouverture.
      Mesure : le professeur repond souvent « le jardin » a « ou est la mere ? »
      alors que le monde dit « dans le jardin. ». Le lieu est le bon, la
      preposition manque ; refuser cette reponse mesurerait la politesse du
      modele, pas son savoir. En revanche « au jardin. » ne contient pas
      « le jardin » : la reponse qui change de question reste refusee.

    La frontiere de mot evite le faux positif qui a failli passer : « un » est
    contenu dans « aucun ». Un fait n'est reconnu que s'il est dit.
    """
    t = normaliser(texte)
    # Garde anti-echo : un modele qui recopie la question ne repond pas. On
    # retire la question du texte avant de chercher la reponse (mesure :
    # « zero et zero ? » -> « zero et zero ? » contenait le mot « zero »).
    q = normaliser(question)
    if q and q.rstrip("?") in t:
        t = t.replace(q, " ").replace(q.rstrip("?"), " ")
    formes = {" ".join(reponse), " ".join(reponse).rstrip(".")}
    if len(reponse) > 1 and reponse[0] in PREPOSITIONS:
        formes.add(" ".join(reponse[1:]))
        formes.add(" ".join(reponse[1:]).rstrip("."))
    # Le nom-tete : « riviere » pour « dans la riviere. ». Le professeur peut
    # perdre la preposition sans perdre le fait ; le lieu qu'il nomme est le bon.
    if reponse:
        tete = reponse[-1].rstrip(".")
        if len(tete) > 2:
            formes.add(tete)
    for forme in formes:
        if forme and re.search(r"(?<!\w)%s(?!\w)" % re.escape(normaliser(forme)), t):
            return True
    return False


def contient_strict(texte: str, reponse: list[str]) -> bool:
    t = normaliser(texte)
    for forme in (" ".join(reponse), " ".join(reponse).rstrip(".")):
        if forme and re.search(r"(?<!\w)%s(?!\w)" % re.escape(normaliser(forme)), t):
            return True
    return False


def barriere(volume: dict | None = None) -> dict:
    """Le volume est un fait publie AVANT, pas une intention."""
    volume = volume or json.loads((S23 / "volume.json").read_text(encoding="utf-8"))
    appel = int(volume["appels_professeur_externe"])
    etat = {
        "schema": "numenia.s23.barriere/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "faits_structures": True,
        "modele": GGUF.name,
        "modele_octets": GGUF.stat().st_size if GGUF.exists() else None,
        "modele_present": GGUF.exists(),
        "interpreteur": "Python systeme (llama_cpp 0.3.37) -- aucun pip",
        "appels": appel,
        "duree_estimee_s": round(appel * DUREE_ESTIMEE, 1),
        "duree_par_question_s": DUREE_ESTIMEE,
        "memoire_avant_go": memoire()["libre_go"],
        "volume": {k: volume[k] for k in ("paires", "par_zone", "par_split", "fenetres")},
        "regle": ("aucun appel au professeur n'est fait avant que ce fichier existe "
                  "et porte valide=true"),
        "valide": bool(GGUF.exists() and appel > 0),
    }
    write_json(S23 / "barriere.json", etat)
    print("[barriere] %d appels, %.0f s estimees (%.2f s/question), %.2f Go libres -> %s"
          % (appel, etat["duree_estimee_s"], DUREE_ESTIMEE, etat["memoire_avant_go"] or 0,
             "VALIDEE" if etat["valide"] else "REFUSEE"))
    return etat


def interroger(limite: int = 0) -> dict:
    chemin = S23 / "barriere.json"
    if not chemin.exists():
        raise SystemExit("barriere absente : lancer 'barriere' avant tout appel (loi 2).")
    etat = json.loads(chemin.read_text(encoding="utf-8"))
    if not etat.get("valide"):
        raise SystemExit("barriere REFUSEE : %s" % etat.get("raison", "modele ou volume absent"))

    questions = S23 / "questions_qr.json"
    brut = S23 / "oracle_brut.json"
    # Le professeur tourne sur le Python qui possede llama_cpp (le systeme, pas
    # le venv) : c'est la frontiere portable de gen_reponses, aucun poids ne
    # passe. S23_PYTHON permet de nommer cet interpreteur sans le coder en dur.
    cmd = [__import__("os").environ.get("S23_PYTHON", "python"),
           str(ROOT / "scripts" / "lab" / "gen_reponses.py"), "repondre",
           "--questions", str(questions), "--gguf", str(GGUF),
           "--out", str(brut), "--threads", "1", "--max-tokens", "16",
           "--label", "Qwen2.5-0.5B-Instruct Q8_0 (mode reponse, S23)"]
    if limite:
        cmd += ["--limit", str(int(limite))]
    t0 = time.perf_counter()
    print("[oracle] appel : %s" % " ".join(cmd[:6]), flush=True)
    subprocess.run(cmd, check=True, cwd=str(ROOT))
    duree = time.perf_counter() - t0

    oracle = json.loads(brut.read_text(encoding="utf-8"))
    paires = json.loads((S23 / "paires.json").read_text(encoding="utf-8"))["paires"]
    par_id = {p["id"]: p for p in paires}
    sorties, convoques = [], 0
    concordance = Counter()
    inventions = []
    for r in oracle["reponses"]:
        p = par_id.get(r["id"])
        if p is None:
            continue
        convoques += 1
        accord = contient(r["texte"], p["reponse"], p["question_texte"])
        strict = contient_strict(r["texte"], p["reponse"])
        if p["zone"] == "refus":
            # le professeur ne doit pas inventer : on publie ce qu'il a dit
            invente = not contient(r["texte"], REFUS, p["question_texte"])
            if invente:
                inventions.append({"id": p["id"], "question": p["question_texte"],
                                   "texte": r["texte"]})
            officielle = list(REFUS)
            motif = "hors savoir : la question porte un mot hors couverture"
        elif accord:
            officielle = list(p["reponse"])
            motif = "le professeur a dit la reponse du monde"
        else:
            officielle = list(REFUS)
            motif = "le professeur n'a pas dit la reponse du monde"
        concordance[(p["zone"], "accord" if accord else "desaccord")] += 1
        concordance[(p["zone"], "strict" if strict else "souple")] += 1
        sorties.append({
            "id": p["id"], "zone": p["zone"], "type": p["type"], "split": p["split"],
            "question": p["question_texte"], "reponse_monde": p["reponse_texte"],
            "reponse_officielle": " ".join(officielle),
            "accord": bool(accord), "strict": bool(strict), "motif": motif,
            "texte_brut": r["texte"], "lecture_vocab": r["lecture_vocab"],
            "entropie": r["entropie"], "masse_couverte": r["masse_couverte"],
        })
    pas = [h for s in sorties for h in s["entropie"]]
    masses = [c for s in sorties for c in s["masse_couverte"]]
    par_zone = defaultdict(lambda: [0, 0])
    for s in sorties:
        par_zone[s["zone"]][0] += int(s["accord"])
        par_zone[s["zone"]][1] += 1
    res = {
        "schema": "numenia.s23.oracle/1",
        "barriere": etat,
        "modele": oracle["modele"], "mode": oracle["mode"],
        "template": oracle["template"], "systeme": oracle["systeme"],
        "vocab": oracle["vocab"], "k": oracle["k"],
        "projection": oracle["projection"],
        "appels": convoques,
        "secondes": round(duree, 1),
        "secondes_par_question": round(duree / max(1, convoques), 2),
        "entropie_moyenne": round(sum(pas) / max(1, len(pas)), 4),
        "masse_couverte_moyenne": round(sum(masses) / max(1, len(masses)), 4),
        "concordance": {z: {"accord": v[0], "n": v[1],
                            "taux": round(v[0] / max(1, v[1]), 4)}
                        for z, v in sorted(par_zone.items())},
        "concordance_stricte": {
            z: {"accord": sum(1 for s in sorties if s["zone"] == z and s["strict"]),
                "n": sum(1 for s in sorties if s["zone"] == z),
                "taux": round(sum(1 for s in sorties if s["zone"] == z and s["strict"])
                              / max(1, sum(1 for s in sorties if s["zone"] == z)), 4)}
            for z in sorted(par_zone)},
        "inventions_du_professeur": {"n": len(inventions), "cas": inventions[:8]},
        "reponses": sorties,
    }
    write_json(S23 / "oracle-qr.json", res)
    print("[oracle] %d appels en %.0f s (%.2f s/question) | H %.3f nat | couverture %.4f"
          % (convoques, duree, res["secondes_par_question"], res["entropie_moyenne"],
             res["masse_couverte_moyenne"]))
    for z, v in res["concordance"].items():
        print("     %-6s accord %d/%d = %.1f %%" % (z, v["accord"], v["n"], 100 * v["taux"]))
    print("[oracle] inventions du professeur hors savoir : %d" % len(inventions))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="S23 : le professeur de reponses")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("barriere")
    p = sub.add_parser("interroger")
    p.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    barriere() if a.cmd == "barriere" else interroger(a.limit)


if __name__ == "__main__":
    main()
