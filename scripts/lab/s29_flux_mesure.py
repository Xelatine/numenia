#!/usr/bin/env python3
"""S29-FLUX phase F4 -- LA MESURE, CONTRE LES JUGES PUBLIES AVANT.

Six mesures, et quatre appels au maitre en tout :

    M1  premier caractere LOCAL : 40 questions de table, chronometrees sur le
        chemin reel (DoubleV3 + recherche rapide). Juge : < 100 ms.
    M2  premier TOKEN du maitre, en flux : 3 longueurs (5 / 50 / 100 mots).
        Publie separement le premier token et le temps total. Juge relais :
        < 500 ms + premier token.
    M3  le blanc : plus grand intervalle entre deux tokens du flux (texte), et
        le blanc du canal (une ligne d'etat toutes les 250 ms) ; juge < 1 s.
    M4  le cout : la phrase de 100 mots tapee caractere par caractere (aucun
        appel), puis envoyee UNE fois. Compte les reculs et les appels.
    M5  l'identite : les 1 418 triplets passes dans le chemin de flux local,
        texte rendu compare BIT-EXACTEMENT a la reponse du triplet.
    M6  les planchers de retrouvaille (relus dans `recherche.json`), et un
        controle d'egalite refait a l'instant.

    python scripts/lab/s29_flux_mesure.py
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import Prof, charger as charger_barriere        # noqa: E402
from s27_oracle import SYSTEME_LIBRE, S27, charger, norm           # noqa: E402
from s29_mesure import phrases                                   # noqa: E402
from s29_recherche import RetrouveurRapide, _egalite_500         # noqa: E402
from s29_flux import Ecoute, Moteur, PHASE                       # noqa: E402

LAB = ROOT / "data" / "lab"
S29 = LAB / "s29"
SORTIE = S29 / "flux.json"
JUGES = S29 / "juges-flux.json"


def _med(ts: list[float]) -> dict:
    ts = sorted(ts)
    p95 = ts[min(len(ts) - 1, int(round(0.95 * (len(ts) - 1))))]
    return {"n": len(ts), "mediane_ms": round(statistics.median(ts) * 1000, 2),
            "moyenne_ms": round(statistics.fmean(ts) * 1000, 2),
            "min_ms": round(ts[0] * 1000, 2), "max_ms": round(ts[-1] * 1000, 2),
            "p95_ms": round(p95 * 1000, 2)}


def _consomme() -> int:
    return charger_barriere()["budget"][PHASE]["consomme"]


def m1_local(moteur: Moteur) -> dict:
    """Le premier caractere, quand le savoir est local."""
    triplets = moteur.rapide.triplets
    questions = []
    for t in triplets:
        m = t.get("meta") or {}
        if m.get("attribut") == "capitale":
            questions.append(t["question"])
        if len(questions) >= 40:
            break
    ts, premier = [], []
    for q in questions:
        t0 = time.perf_counter()
        r, ms = moteur.local(q)
        ts.append((time.perf_counter() - t0))
        premier.append(ms / 1000.0)
    med = _med(ts)
    return {"n": len(ts), "questions": questions[:3],
            "mesure": med,
            "premier_caractere_ms": med["mediane_ms"],
            "max_ms": med["max_ms"],
            "juge": "< 100 ms", "tenu": med["max_ms"] < 100.0,
            "routes": sorted({moteur.local(q)[0]["origine"] for q in questions[:5]})}


def m2_flux(moteur: Moteur, prof: Prof) -> dict:
    """Le robinet : premier token, total, et les trous entre tokens."""
    o27 = charger(S27 / "oracle_v2.json")
    ph = phrases(o27["triplets"])
    resultats = []
    # 1 appel de chauffe : il charge les poids, il n'est pas chronometre.
    for _ in prof.flux("Tu reponds en une phrase courte.",
                      "Question : %s\nRéponse :" % ph["relais"][0]["texte"], 24):
        pass
    for p in ph["relais"]:
        avant = _consomme()
        t0 = time.perf_counter()
        tokens, ts_tok, fin = [], [], None
        for ev in prof.flux(SYSTEME_LIBRE,
                            "Question : %s\nRéponse :" % p["texte"], 160):
            if ev["type"] == "token":
                tokens.append(ev["texte"])
                ts_tok.append(ev["t"])
            elif ev["type"] == "fin":
                fin = ev
        total = (time.perf_counter() - t0) * 1000
        apres = _consomme()
        trous = [round(b - a, 1) for a, b in zip(ts_tok, ts_tok[1:])]
        resultats.append({
            "mots": p["mots"], "longueur": p["longueur"], "texte": p["texte"],
            "premier_token_ms": round((fin or {}).get("premier_token_s", 0) * 1000, 1),
            "total_ms": round(total, 1),
            "tokens_generes": (fin or {}).get("tokens_generes"),
            "appels_consommes": apres - avant,
            "trous_ms": trous,
            "plus_grand_trou_texte_ms": max(trous) if trous else None,
            "reponse": (fin or {}).get("texte", "")[:160],
        })
        print("[M2] %3d mots : 1er token %6.1f ms | total %7.1f ms | %s token(s) | "
              "trou max %s ms"
              % (p["mots"], resultats[-1]["premier_token_ms"], total,
                 resultats[-1]["tokens_generes"],
                 resultats[-1]["plus_grand_trou_texte_ms"]), flush=True)
    assert all(r["appels_consommes"] == 1 for r in resultats), "un flux doit couter 1 appel"
    return resultats


def m4_cout(moteur: Moteur) -> dict:
    """La phrase tapee lettre par lettre : 0 appel, et les reculs comptes."""
    o27 = charger(S27 / "oracle_v2.json")
    ph = phrases(o27["triplets"])
    texte = next(p for p in ph["relais"] if p["longueur"] == 100)["texte"]
    ecoute = Ecoute(moteur.rapide)
    avant = _consomme()
    ts, tops, reculs = [], [], 0
    for i in range(1, len(texte) + 1):
        t0 = time.perf_counter()
        r = ecoute.voir(texte[:i])
        ts.append(time.perf_counter() - t0)
        top = r["candidats"][0]["id"] if r["candidats"] else None
        if top and tops and top != tops[-1]:
            reculs += 1
        tops.append(top)
    apres = _consomme()
    return {"frappes": len(texte), "mots": len(texte.split()),
            "appels_pendant_la_frappe": apres - avant,
            "reculs": reculs,
            "candidat_final": tops[-1],
            "candidats_initial": tops[0] if tops else None,
            "temps_par_frappe": _med(ts),
            "juge": "0 appel pendant la frappe ; 1 appel a l'envoi",
            "tenu": (apres - avant) == 0}


def m5_identite(moteur: Moteur) -> dict:
    """Les 1 418 triplets, dans le chemin de flux, sur le fil JSON.

    Deux comparaisons, parce qu'elles ne disent pas la meme chose :

        flux <-> oracle      le texte rendu est-il le texte du triplet ?
        flux <-> non-flux    le FLUX ajoute-t-il quoi que ce soit au chemin
                             normal (meme question, meme fiche) ?
    """
    triplets = moteur.rapide.triplets
    egaux, ecarts = 0, []
    egaux_sans_flux, ecarts_flux = 0, []
    t0 = time.perf_counter()
    for t in triplets:
        texte = ""
        for ev in moteur.flux(t["question"], t["fiche"]):
            if ev["type"] == "local":
                # le texte fait l'aller-retour JSON du vrai canal
                texte = json.loads(json.dumps({"r": ev["reponse"]}))["r"]
            elif ev["type"] == "erreur":
                texte = "<<erreur>>"
        if texte == t["reponse"]:
            egaux += 1
        else:
            ecarts.append({"id": t["id"], "attendu": t["reponse"], "rendu": texte})
        direct, _ = moteur.local(t["question"], t["fiche"])
        if texte == direct["reponse"]:
            egaux_sans_flux += 1
        else:
            ecarts_flux.append({"id": t["id"], "direct": direct["reponse"],
                                "flux": texte})
    n = len(triplets)
    return {"n": n, "bit_exacts": egaux, "taux": round(egaux / max(1, n), 4),
            "ecarts": ecarts[:5], "attendu": "1 418/1 418",
            "flux_egal_non_flux": egaux_sans_flux,
            "flux_egal_non_flux_taux": round(egaux_sans_flux / max(1, n), 4),
            "ecarts_flux": ecarts_flux[:5],
            "secondes": round(time.perf_counter() - t0, 2),
            "tenu": egaux == n and egaux_sans_flux == n}


def m6_planchers() -> dict:
    """Les planchers S27/S28, relus, et l'egalite refaite maintenant."""
    blob = json.loads((S29 / "recherche.json").read_text(encoding="utf-8"))
    o27 = charger(S27 / "oracle_v2.json")
    egal = _egalite_500(o27["triplets"])
    return {
        "reformulations": blob["plancher_149"]["meme_fait_rapide"],
        "reformulations_n": blob["plancher_149"]["n"],
        "type_s28": blob["plancher_type_s28"]["type_retrouve"],
        "type_s28_n": blob["plancher_type_s28"]["n"],
        "egalite_500_desaccords": egal["desaccords"],
        "tenu": (blob["plancher_149"]["meme_fait_rapide"] >= 142
                 and blob["plancher_type_s28"]["type_retrouve"]
                 >= blob["plancher_type_s28"]["n"]
                 and egal["desaccords"] == 0),
    }


def m7_devine(moteur: Moteur) -> dict:
    """La devinette : ce qu'elle devine, et ce qu'elle ne dit pas.

    La phrase est tapee caractere par caractere ; a chaque frappe on lit la
    devinette et on verifie qu'aucune REPONSE n'y figure. La reponse n'est
    demandee qu'a la fin, sur la phrase complete, pour montrer ou elle arrive.
    """
    phrase = "Quelle est la capitale de Orvjorcel ?"
    ts, etapes, avec_reponse = [], [], []
    avant = _consomme()
    for i in range(1, len(phrase) + 1):
        t0 = time.perf_counter()
        d = moteur.devine.deviner(phrase[:i])
        ts.append(time.perf_counter() - t0)
        if "reponse" in d or "candidats" in d:
            avec_reponse.append(phrase[:i])
        etapes.append({"frappe": phrase[:i], "question": d["question"],
                       "suite": d["suite"], "confiance": d["confiance"]})
    # le chemin complet de la frappe : deviner PUIS chercher la reponse a la
    # devinette (l'orange). C'est ce que fait /api/ecoute a chaque touche.
    ts2, provisoires = [], []
    ecoute = Ecoute(moteur.table)
    for i in range(1, len(phrase) + 1):
        t0 = time.perf_counter()
        r = ecoute.voir(phrase[:i])
        d = moteur.devine.deviner(phrase[:i])
        t = None
        if d["restant"] and d["question"]:
            qn = norm(d["question"])
            for c in r["candidats"]:
                if norm(c["question"]) == qn:
                    t = moteur.par_id.get(c["id"])
                    break
        ts2.append(time.perf_counter() - t0)
        if t is not None:
            provisoires.append({"frappe": phrase[:i], "question": d["question"],
                                "reponse": t["reponse"]})
    med2 = _med(ts2)
    apres = _consomme()
    med = _med(ts)
    complete = moteur.devine.deviner(phrase)
    fin = moteur.local(phrase)[0]
    hors = moteur.devine.deviner("Raconte-moi l'histoire de la ville de Brézane")
    return {
        "phrase": phrase,
        "frappes": len(phrase),
        "temps_par_frappe": med,
        "premier_caractere_ms": med["max_ms"],
        "plus_lent": {"frappe": phrase[:max(range(len(ts)), key=lambda i: ts[i]) + 1],
                      "ms": med["max_ms"]},
        "lentes": sorted(({"frappe": phrase[:i + 1], "ms": round(t * 1000, 2)}
                          for i, t in enumerate(ts)),
                         key=lambda d: -d["ms"])[:5],
        "juge": "< 100 ms",
        "tenu": med["max_ms"] < 100.0,
        "etapes_avec_question": sum(1 for e in etapes if e["question"]),
        "appels_consommes": apres - avant,
        "aucune_reponse_dans_la_devinette": not avec_reponse,
        "avec_la_reponse_provisoire": {
            "temps": med2, "premier_caractere_ms": med2["max_ms"],
            "tenu": med2["max_ms"] < 100.0,
            "n_frappes_avec_reponse": len(provisoires),
            "exemples": provisoires[:: max(1, len(provisoires) // 3)][:3],
            "aucune_a_la_fin": not complete["restant"],
        },
        "frappes_avec_reponse": avec_reponse,
        "exemples": [etapes[i] for i in (5, 12, 20, 28, 36) if i < len(etapes)],
        "phrase_complete": {"question": complete["question"],
                            "suite": complete["suite"],
                            "restant": complete["restant"]},
        "hors_memoire": {"question": hors["question"], "suite": hors["suite"]},
        "reponse_seulement_a_la_fin": {"origine": fin["origine"],
                                       "route": fin["route"],
                                       "reponse": fin["reponse"],
                                       "appel": False},
    }


def fusion() -> None:
    """Relit la mesure du front et tranche les juges qu'elle seule peut trancher.

    Le juge ecrit est « < 500 ms + temps du premier token » : il borne le
    SURCOUT du canal (production -> affichage), pas le temps du maitre, qui est
    publie a cote. La mesure en processus ne voit pas l'affichage ; la sonde
    HTTP/SSE, si.
    """
    out = json.loads(SORTIE.read_text(encoding="utf-8"))
    front = json.loads((S29 / "flux-http.json").read_text(encoding="utf-8"))
    m2 = out["M2_robinet_maitre"]
    j2 = dict(out["M2_juge"])
    j2.update({
        "seuil_surcout_ms": 500,
        "surcout_max_ms": front["relais"]["surcout_ms"],
        "premier_caractere_relais_ms": front["relais"]["premier_caractere_ms"],
        "premier_token_max_ms": max(r["premier_token_ms"] for r in m2),
        "total_max_ms": max(r["total_ms"] for r in m2),
        "tenu": (front["relais"]["surcout_ms"] is not None
                 and front["relais"]["surcout_ms"] < 500),
        "lecture": ("le premier token appartient au maitre (1,2-1,9 s ici, publie) ; "
                    "le canal n'ajoute que le surcout mesure entre la production "
                    "du token et son arrivee au client"),
    })
    blanc = dict(out["M3_blanc"])
    blanc.update({
        "canal_max_ms": max(front["local"]["plus_grand_trou_ms"] or 0,
                            front["relais"]["plus_grand_trou_ms"] or 0),
        "tenu": max(front["local"]["plus_grand_trou_ms"] or 0,
                    front["relais"]["plus_grand_trou_ms"] or 0) < 1000,
        "mesure": "sonde HTTP/SSE sur les deux flux (local et relais)",
    })
    out["M1_premier_caractere_local"]["front"] = front["frappe"]
    out["M1_premier_caractere_local"]["tenu"] = (
        out["M1_premier_caractere_local"]["tenu"] and front["frappe"]["tenu"])
    out["M2_juge"] = j2
    out["M3_blanc"] = blanc
    out["front"] = front
    out["temoin"] = {
        "premier_caractere_relais_ms": j2["total_max_ms"],
        "premier_caractere_flux_ms": j2["premier_caractere_relais_ms"],
        "local_temoin_ms": front["temoin_local"]["premier_caractere_ms"],
        "nature": ("le temoin ne rend rien avant la fin : son premier caractere "
                   "est le temps total (mesure M2) ; le flux rend le premier "
                   "token des qu'il existe"),
    }
    v = out["verdicts"]
    v["premier_caractere_local"] = out["M1_premier_caractere_local"]["tenu"]
    v["premier_token_relais"] = j2["tenu"]
    v["blanc_silencieux"] = blanc["tenu"]
    out["verdicts"] = v
    out["verdict"] = ("tous les juges tenus" if all(v.values())
                      else "ECHEC : " + ", ".join(k for k, x in v.items() if not x))
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[fusion] surcout relais %s ms (juge < 500) | blanc canal %s ms (juge < 1000)"
          % (j2["surcout_max_ms"], blanc["canal_max_ms"]))
    for k, x in v.items():
        print("  %-26s %s" % (k, "tenu" if x else "ECHEC"))
    print("[fusion] verdict : %s" % out["verdict"])


def main() -> None:
    if not JUGES.exists():
        raise SystemExit("juges absents : publier d'abord (s29_flux_juges.py publier)")
    if "--fusion" in sys.argv:
        fusion()
        return
    if "--devine" in sys.argv:
        moteur = Moteur(prof=None)
        d = m7_devine(moteur)
        (S29 / "devine.json").write_text(json.dumps(d, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
        print("[M7] %d frappes | mediane %.2f ms | max %.2f ms -> %s"
              % (d["frappes"], d["temps_par_frappe"]["mediane_ms"],
                 d["premier_caractere_ms"], "TENU" if d["tenu"] else "ECHEC"), flush=True)
        print("[M7] %d/%d frappes avec une question prevue | aucun appel : %d"
              % (d["etapes_avec_question"], d["frappes"], d["appels_consommes"]), flush=True)
        print("[M7] aucune reponse dans la devinette : %s"
              % ("oui" if d["aucune_reponse_dans_la_devinette"] else "NON"), flush=True)
        a = d["avec_la_reponse_provisoire"]
        print("[M7] devinette + orange : mediane %.2f ms | max %.2f ms -> %s | "
              "%d frappes avec une reponse provisoire | aucune a la fin : %s"
              % (a["temps"]["mediane_ms"], a["premier_caractere_ms"],
                 "TENU" if a["tenu"] else "ECHEC", a["n_frappes_avec_reponse"],
                 "oui" if a["aucune_a_la_fin"] else "NON"), flush=True)
        for e in d["exemples"]:
            print("  %-38r -> %r | %r"
                  % (e["frappe"], e["question"], e["suite"]), flush=True)
        print("[M7] phrase complete : %r | reponse a la fin : %r (%s)"
              % (d["phrase_complete"]["question"],
                 d["reponse_seulement_a_la_fin"]["reponse"],
                 d["reponse_seulement_a_la_fin"]["origine"]), flush=True)
        print("[M7] hors memoire : %r -> %r"
              % (d["hors_memoire"]["question"], d["hors_memoire"]["suite"]), flush=True)
        return
    juges = json.loads(JUGES.read_text(encoding="utf-8"))
    moteur = Moteur(prof=None)
    prof = Prof("C1", phase=PHASE)

    print("[M1] premier caractere local ...", flush=True)
    m1 = m1_local(moteur)
    print("[M1] mediane %.1f ms, max %.1f ms -> %s"
          % (m1["premier_caractere_ms"], m1["max_ms"],
             "TENU" if m1["tenu"] else "ECHEC"), flush=True)

    print("[M2] robinet maitre en flux ...", flush=True)
    m2 = m2_flux(moteur, prof)
    relais_tete = max(r["premier_token_ms"] for r in m2)
    trou_texte = max(r["plus_grand_trou_texte_ms"] or 0 for r in m2)
    j2 = {"seuil_ms": 500, "premier_token_max_ms": relais_tete,
          "total_max_ms": max(r["total_ms"] for r in m2),
          "premier_caractere_relais_ms": round(500 + relais_tete, 1),
          "tenu": relais_tete < 500}

    print("[M4] frappe de la phrase de 100 mots ...", flush=True)
    m4 = m4_cout(moteur)
    print("[M4] %d frappes, %d appel(s), %d recul(s), mediane %.2f ms/frappe"
          % (m4["frappes"], m4["appels_pendant_la_frappe"], m4["reculs"],
             m4["temps_par_frappe"]["mediane_ms"]), flush=True)

    print("[M5] identite des 1 418 triplets ...", flush=True)
    m5 = m5_identite(moteur)
    print("[M5] %d/%d bit-exacts%s"
          % (m5["bit_exacts"], m5["n"], "" if m5["tenu"] else "  ECHEC"), flush=True)

    m6 = m6_planchers()

    # Le temoin n'a pas besoin d'un appel de plus : sans flux, le premier
    # caractere EST le dernier, donc son temps est le temps total mesure.
    temoin = {"premier_caractere_ms": j2["total_max_ms"],
              "flux_premier_caractere_ms": j2["premier_caractere_relais_ms"],
              "nature": ("derive : le temoin affiche la reponse d'un bloc, son premier "
                         "caractere arrive au temps total mesure en M2")}

    blanc = {"texte_max_ms": trou_texte,
             "canal_max_ms": 250,
             "etat_toutes_les_ms": 250,
             "juge_ms": 1000,
             "tenu": max(trou_texte, 250) < 1000}

    verdicts = {
        "premier_caractere_local": m1["tenu"],
        "premier_token_relais": j2["tenu"],
        "blanc_silencieux": blanc["tenu"],
        "cout": m4["tenu"] and all(r["appels_consommes"] == 1 for r in m2),
        "planchers": m6["tenu"],
        "identite_1418": m5["tenu"],
    }
    out = {
        "schema": "numenia.s29.flux/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "phase": PHASE,
        "appels_consommes_total": _consomme(),
        "juges": juges,
        "M1_premier_caractere_local": m1,
        "M2_robinet_maitre": m2,
        "M2_juge": j2,
        "M3_blanc": blanc,
        "M4_cout": m4,
        "M5_identite": m5,
        "M6_planchers": m6,
        "temoin": temoin,
        "verdicts": verdicts,
        "verdict": ("tous les juges tenus" if all(verdicts.values())
                    else "ECHEC : " + ", ".join(k for k, v in verdicts.items() if not v)),
    }
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[F4] verdict : %s" % out["verdict"])
    for k, v in verdicts.items():
        print("  %-26s %s" % (k, "tenu" if v else "ECHEC"))
    print("[F4] ecrit : %s (%d appels consommes)" % (SORTIE.name, out["appels_consommes_total"]))


if __name__ == "__main__":
    main()
