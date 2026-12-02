#!/usr/bin/env python3
"""S29 phase F1/F5 -- LA LATENCE, MESUREE AVANT PUIS APRES.

Le commanditaire rapporte que la latence grandit avec la longueur de la phrase.
On ne discute pas : on chronometre.

    chemin SYSTEME   regle + table inversee + tete, sans professeur : 30 mesures
                     par longueur (5 / 20 / 50 / 100 mots), mediane et p95.
    chemin RELAIS    le maitre vivant, 3 mesures par longueur, comptees a la
                     barriere ; son temps est celui du maitre, publie a cote.

Les phrases sont construites avec un remplissage dont AUCUN mot n'appartient au
vocabulaire de l'index : la longueur change, pas le sens, et la reponse doit
rester identique d'un bout a l'autre de l'echelle. Les appels de mesure ne sont
pas archives : la seconde mesure doit repasser par le maitre, sinon elle lirait
l'archive et ne mesurerait plus rien.

    python scripts/lab/s29_mesure.py avant --moteur ancien
    python scripts/lab/s29_mesure.py avant --moteur ancien --sans-relais
    python scripts/lab/s29_mesure.py apres --moteur rapide
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import Prof                                     # noqa: E402
from s27_oracle import S27, Index, charger                        # noqa: E402
from s27_double import COMPLEXITE                                 # noqa: E402
from s28_double import DoubleV3                                   # noqa: E402
from s29_recherche import RetrouveurRapide                        # noqa: E402

LAB = ROOT / "data" / "lab"
S28 = LAB / "s28"
S29 = LAB / "s29"
S29.mkdir(parents=True, exist_ok=True)
LONGUEURS = (5, 20, 50, 100)
REPETITIONS = 30
REPETITIONS_RELAIS = 3

# Un remplissage neutre : des mots de tous les jours, et aucun mot du vocabulaire
# de l'index (verifie a la construction). La phrase reste une phrase.
AMORCE = ("bonjour je voudrais savoir sans vouloir te presser ni te deranger dans "
          "ce contexte un peu particulier ou nous parlons de lieux et de choses "
          "anciennes que personne ici ne connait encore vraiment mais que je "
          "voudrais comprendre tranquillement et completement avant de continuer "
          "plus loin dans cette conversation que nous avons commencee ce soir la "
          "semaine derniere et que je reprends maintenant avec plaisir parce que "
          "j aime bien discuter longuement de tout cela avec toi quand le temps "
          "le permet et que rien ne nous presse particulierement aujourd hui")
SECOURS = ("precisement", "vraiment", "simplement", "autrement", "generalement",
           "ordinairement", "volontiers", "apparemment", "effectivement",
           "exactement", "seulement", "cependant", "neanmoins", "pourtant",
           "toutefois", "ensuite", "enfin", "bref", "alors", "ensuite")


def _vocabulaire(triplets: list[dict]) -> set[str]:
    return set(Index(triplets).table)


def _remplissage(n: int, vocab: set[str]) -> list[str]:
    # Deux exclusions, et la seconde est un fait mesure : un mot de COMPLEXITE
    # (« et » compris) fait sauter la table au double. Un remplissage qui
    # contient « et » ne mesurerait donc pas la recherche du tout.
    mots = [m for m in AMORCE.split()
            if m not in vocab and m not in COMPLEXITE and len(m) >= 3]
    i = 0
    while len(mots) < n:
        m = SECOURS[i % len(SECOURS)]
        if m not in vocab and m not in COMPLEXITE:
            mots.append(m)
        i += 1
        if i > 10 * n:                                  # garde-fou, jamais atteint
            raise SystemExit("remplissage impossible : vocabulaire trop proche")
    return mots[:n]


def phrases(triplets: list[dict]) -> dict:
    """4 longueurs, deux familles : la table (systeme) et le relais (maitre)."""
    vocab = _vocabulaire(triplets)
    entite, attribut = None, None
    for t in triplets:
        m = t.get("meta") or {}
        if m.get("entite") and m.get("attribut") == "capitale":
            entite, attribut = m["entite"], t["reponse"]
            break
    if not entite:
        raise SystemExit("aucune capitale dans l'oracle : phrases impossibles")
    out = {"entite": entite, "reponse_attendue": attribut, "systeme": [], "relais": []}
    for n in LONGUEURS:
        # systeme : « quelle capitale pour <entite> ? » precede d'un remplissage
        # dont la longueur complete exactement n mots.
        coeur = ["quelle", "capitale", "pour", entite]
        pre = _remplissage(max(0, n - len(coeur)), vocab)
        texte = " ".join(pre + coeur) + " ?"
        out["systeme"].append({"longueur": n, "texte": texte,
                               "mots": len(texte.split())})
        # relais : « pourquoi la capitale de <entite> ? » -> mot de complexite,
        # la table est sautee, le maitre est appele.
        coeur_r = ["pourquoi", "la", "capitale", "de", entite]
        pre_r = _remplissage(max(0, n - len(coeur_r)), vocab)
        texte_r = " ".join(pre_r + coeur_r) + " ?"
        out["relais"].append({"longueur": n, "texte": texte_r,
                              "mots": len(texte_r.split())})
    return out


class ProfNote:
    """Enveloppe le professeur pour garder la trace de son dernier appel."""

    def __init__(self, prof) -> None:
        self.prof = prof
        self.dernier: dict | None = None

    def generer(self, *a, **k) -> dict:
        r = self.prof.generer(*a, **k)
        self.dernier = r
        return r


def _med(ts: list[float]) -> dict:
    ts = sorted(ts)
    if not ts:
        return {}
    p95 = ts[min(len(ts) - 1, int(round(0.95 * (len(ts) - 1))))]
    return {"n": len(ts), "mediane_ms": round(statistics.median(ts) * 1000, 1),
            "moyenne_ms": round(statistics.fmean(ts) * 1000, 1),
            "min_ms": round(ts[0] * 1000, 1), "max_ms": round(ts[-1] * 1000, 1),
            "p95_ms": round(p95 * 1000, 1)}


def mesurer(moteur: str, avec_relais: bool, phase: str) -> dict:
    o27 = charger(S27 / "oracle_v2.json")
    triplets = o27["triplets"]
    t28 = charger(S28 / "triplets.json")
    if moteur == "rapide":
        chercheur = RetrouveurRapide(triplets).retrouver
    else:
        chercheur = None
    ph = phrases(triplets)

    double = DoubleV3(o27, t28, tete=None, prof=None, live=False, chercheur=chercheur)
    mesures = {"systeme": [], "relais": []}
    for p in ph["systeme"]:
        for _ in range(3):                              # chauffe, non chronometree
            double.repondre(p["texte"], "", max_tokens=24)
        ts, routes, reponses = [], set(), set()
        for _ in range(REPETITIONS):
            t0 = time.perf_counter()
            r = double.repondre(p["texte"], "", max_tokens=24)
            ts.append(time.perf_counter() - t0)
            routes.add(r["route"])
            reponses.add(r["reponse"])
        mesures["systeme"].append({**p, **_med(ts), "routes": sorted(routes),
                                   "reponses": sorted(reponses)})
        print("[F1] systeme %3d mots : mediane %6.1f ms (n=%d)"
              % (p["longueur"], mesures["systeme"][-1]["mediane_ms"], REPETITIONS),
              flush=True)

    if avec_relais:
        prof = ProfNote(Prof("C1", phase=phase))
        live = DoubleV3(o27, t28, tete=None, prof=prof, live=True, chercheur=chercheur)
        # 1 appel de chauffe, compte : il charge les poids du maitre.
        live.repondre("explique moi pourquoi le ciel est bleu ?", "", max_tokens=16)
        for p in ph["relais"]:
            ts, infos = [], []
            for _ in range(REPETITIONS_RELAIS):
                t0 = time.perf_counter()
                r = live.repondre(p["texte"], "", max_tokens=24)
                ts.append(time.perf_counter() - t0)
                infos.append({"route": r["route"],
                              "prompt_tokens": (prof.dernier or {}).get("prompt_tokens"),
                              "tokens_generes": (prof.dernier or {}).get("tokens_generes"),
                              "secondes_prof": (prof.dernier or {}).get("secondes")})
            mesures["relais"].append({**p, **_med(ts), "appels": infos})
            print("[F1] relais  %3d mots : mediane %6.1f ms (n=%d, prompt %s tokens)"
                  % (p["longueur"], mesures["relais"][-1]["mediane_ms"], REPETITIONS_RELAIS,
                     infos[-1]["prompt_tokens"]), flush=True)

    s5 = next((m for m in mesures["systeme"] if m["longueur"] == 5), {})
    s100 = next((m for m in mesures["systeme"] if m["longueur"] == 100), {})
    ratio = (s100.get("mediane_ms", 0) / s5["mediane_ms"]) if s5.get("mediane_ms") else None
    juge = {
        "mediane_5_ms": s5.get("mediane_ms"),
        "mediane_100_ms": s100.get("mediane_ms"),
        "ratio_100_sur_5": round(ratio, 3) if ratio else None,
        "seuil_haut": 1.20, "seuil_bas": 0.80,
        "constant": bool(ratio is not None and 0.80 <= ratio <= 1.20),
    }
    if mesures["relais"]:
        r5 = next(m for m in mesures["relais"] if m["longueur"] == 5)
        r100 = next(m for m in mesures["relais"] if m["longueur"] == 100)
        juge["relais_mediane_5_ms"] = r5["mediane_ms"]
        juge["relais_mediane_100_ms"] = r100["mediane_ms"]
        juge["relais_ratio_100_sur_5"] = round(r100["mediane_ms"] / r5["mediane_ms"], 3)
    out = {
        "schema": "numenia.s29.latence/1",
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "moteur": moteur,
        "phase": phase if avec_relais else None,
        "protocole": {
            "longueurs": list(LONGUEURS), "repetitions_systeme": REPETITIONS,
            "repetitions_relais": REPETITIONS_RELAIS if avec_relais else 0,
            "remplissage": "aucun mot du vocabulaire de l'index ; longueur exacte",
            "appels_non_archives": "les mesures ne s'archivent pas : la seconde passe doit rappeler le maitre",
        },
        "phrases": ph,
        "mesures": mesures,
        "juge_f4": juge,
    }
    nom = S29 / ("%s-%s.json" % ("avant" if moteur == "ancien" else "apres", phase))
    nom.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[F1] juge : 5 mots %.1f ms, 100 mots %.1f ms, ratio %.2f -> %s"
          % (juge["mediane_5_ms"], juge["mediane_100_ms"], juge["ratio_100_sur_5"],
             "CONSTANT" if juge["constant"] else "CROISSANT"))
    print("[F1] ecrit : %s" % nom)
    return out


def courbe_recherche(rep: int = 200) -> dict:
    """F3 : la recherche SEULE, sur les memes phrases, 200 fois par longueur.

    Le chemin du systeme mesure aussi le prix de LIRE la question (regex du type,
    jetons, phrase exacte) : a 500 µs, cette lecture domine. Ici on isole la
    fonction que F3 remplace, et elle seule.
    """
    o27 = charger(S27 / "oracle_v2.json")
    triplets = o27["triplets"]
    ph = phrases(triplets)
    vieux = Index(triplets)
    rapide = RetrouveurRapide(triplets)
    lignes = []
    for p in ph["systeme"]:
        ts = []
        for _ in range(rep):
            t0 = time.perf_counter()
            vieux.chercher(p["texte"])
            ts.append(time.perf_counter() - t0)
        vieux_ms = statistics.median(ts) * 1000
        ts = []
        for _ in range(rep):
            t0 = time.perf_counter()
            rapide.retrouver(p["texte"])
            ts.append(time.perf_counter() - t0)
        rapide_ms = statistics.median(ts) * 1000
        lignes.append({"longueur": p["longueur"], "mots": p["mots"],
                       "ms_vieux": round(vieux_ms, 3), "ms_rapide": round(rapide_ms, 3),
                       "facteur": round(vieux_ms / max(1e-9, rapide_ms), 1)})
        print("[F3] recherche %3d mots : %.2f ms -> %.3f ms (x%s)"
              % (p["longueur"], vieux_ms, rapide_ms, lignes[-1]["facteur"]), flush=True)
    r5 = next(x for x in lignes if x["longueur"] == 5)
    r100 = next(x for x in lignes if x["longueur"] == 100)
    out = {"schema": "numenia.s29.courbe-recherche/1",
           "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repetitions": rep, "lignes": lignes,
           "ratio_vieux_100_sur_5": round(r100["ms_vieux"] / r5["ms_vieux"], 3),
           "ratio_rapide_100_sur_5": round(r100["ms_rapide"] / r5["ms_rapide"], 3)}
    (S29 / "recherche-courbe.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[F3] ratio 100/5 : ancienne x%.2f, rapide x%.2f"
          % (out["ratio_vieux_100_sur_5"], out["ratio_rapide_100_sur_5"]))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="S29 : la latence mesuree")
    ap.add_argument("quand", choices=["avant", "apres", "courbe"])
    ap.add_argument("--moteur", choices=["ancien", "rapide"], default="ancien")
    ap.add_argument("--sans-relais", action="store_true")
    ap.add_argument("--phase", default=None)
    a = ap.parse_args()
    if a.quand == "courbe":
        courbe_recherche()
        return
    if a.quand == "avant" and a.moteur != "ancien":
        raise SystemExit("la mesure AVANT se fait sur l'ancien moteur")
    if a.quand == "apres" and a.moteur != "rapide":
        raise SystemExit("la mesure APRES se fait sur la recherche rapide")
    phase = a.phase or ("s29_latence" if a.quand == "avant" else "s29_latence_apres")
    mesurer(a.moteur, not a.sans_relais, phase)


if __name__ == "__main__":
    main()
