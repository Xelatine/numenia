#!/usr/bin/env python3
"""S24 phase 2 -- LA VIE SUR LA COPIE : la courbe de derive contre le point zero.

Le point zero ne vit pas : il est le miroir du maitre (phase 1). La version
vivante est une COPIE de ses poids, qui continue de vivre sur le corpus Q&R, et
la question de V2 est mesuree trois fois par pas :

    identique   la tete redit la reponse du point zero (celle de l'oracle)
    corrige     elle change ET tombe sur la reponse du monde -- le cas ou le
                maitre s'etait trompe : la vie repare ce que la copie figeait
    faux        elle change et se trompe

Ce que « la version vivante » interroge, et pourquoi : la copie du maitre est
un organe GELE (le relais) ; les regles sont du code gele aussi. Le seul organe
qui vit, ce sont les POIDS -- la tete. C'est donc la tete qui est reposee sur
les 298 questions a chaque pas ; mesurer la version complete avec sa copie
donnerait 298/298 identiques a chaque pas, par construction, et ne mesurerait
rien (ce chiffre-la est publie a part, il est le « double eternel » de V4).

Quatre instantanes par semence (pas 100/300/600/900, plus le pas 0 qui EST le
point zero), puis le retour au point zero : les poids du premier jour sont
recharges et la tete doit redire EXACTEMENT ce qu'elle disait au pas 0 --
sha256 des 298 reponses a l'appui (V4, rollback bit-exact).

    python scripts/lab/s24_vie.py --seeds 1 2 3 --steps 900
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import set_seed, write_json                      # noqa: E402
from repaired_mycelia import load_brain, save_brain               # noqa: E402
from s23_cerveau import CorpusQR, TableMonde, charger as charger_s23   # noqa: E402
import s15_vie as V                                               # noqa: E402
from s24_double import (Double, Relais, construire_relais,        # noqa: E402
                        sha256_texte, ROUTES)

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"
INST = S24 / "instantanes"
PAS = (0, 100, 300, 600, 900)


# ---------------------------------------------------------------------------
# La mesure de derive
# ---------------------------------------------------------------------------
def classer(reponse: list[str], attendu: list[str], monde: list[str]) -> str:
    """Les trois categories de V2, et elles seules."""
    if reponse == attendu:
        return "identique"
    if reponse == monde:
        return "corrige"
    return "faux"


def mesurer(brain, relais: Relais, monde: TableMonde, vocab: list[str],
            paires: list[dict], officielles: dict, mondes: dict,
            routes: tuple[str, ...] = ("tete",)) -> dict:
    double = Double(relais, monde, vocab, cerveau=brain)
    comptes = Counter()
    detail = []
    for p in paires:
        r = double.repondre(p["question"], routes=routes)
        cat = classer(r["reponse"], officielles[p["id"]], mondes[p["id"]])
        comptes[cat] += 1
        detail.append({"id": p["id"], "zone": p["zone"], "split": p["split"],
                       "categorie": cat, "reponse": r["reponse"],
                       "route": r["route"],
                       "hors_vocabulaire": bool(r["inconnus"])})
    n = len(paires)
    return {
        "n": n,
        "identique": comptes["identique"], "corrige": comptes["corrige"],
        "faux": comptes["faux"],
        "taux": {k: round(comptes[k] / max(1, n), 4)
                 for k in ("identique", "corrige", "faux")},
        "routes": dict(Counter(d["route"] for d in detail)),
        "detail": detail,
    }


def empreinte_reponses(detail: list[dict]) -> str:
    """L'empreinte des 298 reponses, dans l'ordre du corpus."""
    texte = "\n".join("%s|%s" % (d["id"], " ".join(d["reponse"])) for d in detail)
    return sha256_texte(texte)


# ---------------------------------------------------------------------------
# La vie
# ---------------------------------------------------------------------------
def vivre(seed: int, steps: int, corpus, professeur: Path) -> list[Path]:
    """Entraine une copie du point zero et date les instantanes."""
    INST.mkdir(parents=True, exist_ok=True)
    brain = load_brain(S23 / ("cerveau_qr_seed%d.pt" % seed))
    cibles = {p for p in PAS if 0 < p <= steps}
    ecrits: list[Path] = []

    def on_step(br, pas, _x) -> None:
        pas = int(pas)
        if pas not in cibles:
            return
        chemin = INST / ("vivant_seed%d_pas%d.pt" % (seed, pas))
        save_brain(chemin, br, step=pas,
                   extra={"type": "brain", "canal": "S24 vie sur copie",
                          "seed": seed, "pas_de_vie": pas})
        ecrits.append(chemin)

    print("[vie seed%d] %d pas depuis le point zero" % (seed, steps), flush=True)
    V.entrainer(professeur, seed, steps, brain=brain, corpus=corpus,
                arret="aucun", log_every=max(100, steps // 3), on_step=on_step)
    for pas in sorted(cibles):
        chemin = INST / ("vivant_seed%d_pas%d.pt" % (seed, pas))
        if not chemin.exists():
            raise SystemExit("instantane manquant : %s" % chemin)
    return ecrits


def main() -> None:
    ap = argparse.ArgumentParser(description="S24 : la vie sur la copie et sa derive")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=900)
    ap.add_argument("--recalculer", action="store_true",
                    help="reagrege derive.json depuis les mesures deja faites")
    a = ap.parse_args()
    torch.set_num_threads(1)
    torch.backends.cudnn.deterministic = True
    t0 = time.perf_counter()
    if a.recalculer:
        chemin = S24 / "derive.json"
        if not chemin.exists():
            raise SystemExit("derive.json absent : lancer s24_vie.py d'abord")
        res = json.loads(chemin.read_text(encoding="utf-8"))
        agreger(res)
        write_json(chemin, res)
        tableau(res)
        print("[V2] derive.json reagrege : %d pas, %d semences"
              % (len(res["resume"]), len(res["seeds"])))
        return

    paires, oracle, vocab, monde_ = charger_s23()
    monde = TableMonde(monde_, vocab)
    relais = construire_relais(paires, oracle)
    officielles = {r["id"]: r["reponse_officielle"].split() for r in oracle["reponses"]}
    mondes = {p["id"]: p["reponse"] for p in paires}
    maitre_faux = [p["id"] for p in paires if p["reponse"] != officielles[p["id"]]]
    print("[V2] %d questions | %d reponses du maitre s'ecartent du monde"
          % (len(paires), len(maitre_faux)), flush=True)

    professeur = S23 / "professeur_qr.json"
    corpus = CorpusQR(professeur)
    res = {
        "schema": "numenia.s24.derive/1",
        "point_zero": {"empreinte_fichier": "data/lab/s24/point-zero/empreinte.txt",
                       "poids": "data/lab/s23/cerveau_qr_seed{1,2,3}.pt"},
        "pas": list(PAS), "vie_pas": int(a.steps),
        "definition": ("identique = la tete redit la reponse du point zero (l'oracle) ; "
                       "corrige = elle change et donne la reponse du monde (le maitre "
                       "s'etait trompe) ; faux = elle change et se trompe"),
        "n": len(paires),
        "maitre_erreurs": len(maitre_faux),
        "seeds": [], "double": [], "rollback": {},
    }

    for seed in a.seeds:
        set_seed(seed)
        vivre(seed, a.steps, corpus, professeur)
        points = []
        # pas 0 : le point zero lui-meme
        brain0 = load_brain(S23 / ("cerveau_qr_seed%d.pt" % seed))
        m0 = mesurer(brain0, relais, monde, vocab, paires, officielles, mondes)
        pile0 = empreinte_reponses(m0["detail"])
        points.append({"pas": 0, "fichier": "s23/cerveau_qr_seed%d.pt" % seed,
                       **{k: m0[k] for k in ("n", "identique", "corrige", "faux",
                                             "taux", "routes")},
                       "empreinte_reponses": pile0,
                       "maitre_corriges": sum(1 for d in m0["detail"]
                                              if d["id"] in maitre_faux
                                              and d["categorie"] == "corrige"),
                       "detail": m0["detail"]})
        for pas in PAS[1:]:
            if pas > a.steps:
                continue
            chemin = INST / ("vivant_seed%d_pas%d.pt" % (seed, pas))
            m = mesurer(load_brain(chemin), relais, monde, vocab, paires,
                        officielles, mondes)
            points.append({"pas": pas, "fichier": str(chemin.relative_to(LAB.parent.parent)),
                           **{k: m[k] for k in ("n", "identique", "corrige", "faux",
                                                "taux", "routes")},
                           "empreinte_reponses": empreinte_reponses(m["detail"]),
                           "maitre_corriges": sum(1 for d in m["detail"]
                                                  if d["id"] in maitre_faux
                                                  and d["categorie"] == "corrige"),
                           "detail": m["detail"]})
            # le double complet, copie en tete : il ne derive pas, il est le gel
            mf = mesurer(load_brain(chemin), relais, monde, vocab, paires,
                         officielles, mondes, routes=ROUTES)
            res["double"].append({"pas": pas, "seed": seed,
                                  "identique": mf["identique"], "n": mf["n"],
                                  "routes": mf["routes"]})
        for pt in points:
            print("[seed%d pas%3d] identique %3d/%d | corrige %2d | faux %3d | maitre corrige %d/%d"
                  % (seed, pt["pas"], pt["identique"], pt["n"], pt["corrige"],
                     pt["faux"], pt["maitre_corriges"], len(maitre_faux)), flush=True)
        # V4 : le retour au point zero, verifie au bit pres
        brain_rb = load_brain(S23 / ("cerveau_qr_seed%d.pt" % seed))
        mr = mesurer(brain_rb, relais, monde, vocab, paires, officielles, mondes)
        pile = empreinte_reponses(mr["detail"])
        correspond = [d["reponse"] for d in mr["detail"]] == \
                     [d["reponse"] for d in points[0]["detail"]]
        res["rollback"][str(seed)] = {
            "empreinte_apres": pile, "empreinte_avant": pile0,
            "bit_exact": bool(correspond and pile == pile0),
            "n": mr["n"], "identique": mr["identique"],
        }
        print("[seed%d] rollback au point zero : %s (%s)"
              % (seed, "bit-exact" if res["rollback"][str(seed)]["bit_exact"] else "DIFFERENT",
                 pile[:12]), flush=True)
        res["seeds"].append({"seed": seed, "points": points})

    agreger(res)
    res["secondes"] = round(time.perf_counter() - t0, 1)
    write_json(S24 / "derive.json", res)

    # F2 : le tableau a trois colonnes (Qwen, point zero, vivant a 900 pas)
    tableau(res)
    print("[V2] ecrit data/lab/s24/derive.json et tableau.md (%.0f s)"
          % (time.perf_counter() - t0))
    for bloc in resume:
        print("  pas %3d : identique %.1f %% | corrige %.1f %% | faux %.1f %%"
              % (bloc["pas"], 100 * bloc["taux"]["identique"],
                 100 * bloc["taux"]["corrige"], 100 * bloc["taux"]["faux"]))


def agreger(res: dict) -> dict:
    """Les trois chiffres par pas, et le denominateur des corrections du maitre.

    `maitre_corriges` additionne les semences : le denominateur est donc
    `25 erreurs x nombre de semences`, jamais 25 (loi 7 : un chiffre porte son
    effectif). `maitre_corriges_par_semence` donne les trois chiffres separes.
    """
    semences = len(res["seeds"])
    resume = []
    for pas in PAS:
        blocs = [p for s in res["seeds"] for p in s["points"] if p["pas"] == pas]
        if not blocs:
            continue
        n = sum(b["n"] for b in blocs)
        tot = {k: sum(b[k] for b in blocs) for k in ("identique", "corrige", "faux")}
        resume.append({
            "pas": pas, "n": n, **tot,
            "taux": {k: round(tot[k] / max(1, n), 4) for k in tot},
            "maitre_corriges": sum(b["maitre_corriges"] for b in blocs),
            "maitre_occasions": res["maitre_erreurs"] * semences,
            "maitre_corriges_par_semence": {
                str(s["seed"]): next((p["maitre_corriges"] for p in s["points"]
                                       if p["pas"] == pas), 0)
                for s in res["seeds"]},
        })
    res["resume"] = resume
    res["stabilite"] = {
        "double": ("la version complete (copie en tete) redit le point zero a chaque "
                   "pas : %s" % ("oui" if all(d["identique"] == d["n"]
                                              for d in res["double"]) else "NON")),
        "rollback_bit_exact": all(v["bit_exact"] for v in res["rollback"].values()),
        "semences_concordent": len({p["identique"] for s in res["seeds"]
                                    for p in s["points"] if p["pas"] == PAS[-1]}) <= 3,
    }
    return res


def tableau(res: dict) -> None:
    """F2 : 298 lignes, question -> Qwen -> point zero -> vivant a 900 pas."""
    paires, oracle, vocab, monde_ = charger_s23()
    officielles = {r["id"]: r["reponse_officielle"] for r in oracle["reponses"]}
    dernier = PAS[-1]
    vivants = {}
    for s in res["seeds"]:
        point = next((p for p in s["points"] if p["pas"] == dernier), None)
        if point is None:
            point = s["points"][-1]
        vivants[s["seed"]] = {d["id"]: " ".join(d["reponse"]) for d in point["detail"]}
    vivants = {k: v for k, v in vivants.items() if v}
    lignes = [{"id": p["id"], "zone": p["zone"], "split": p["split"],
               "question": p["question_texte"],
               "qwen": officielles[p["id"]], "point_zero": officielles[p["id"]],
               "monde": p["reponse_texte"],
               "vivant": {str(seed): vivants[seed][p["id"]] for seed in sorted(vivants)},
               "identique_au_point_zero": {str(seed): vivants[seed][p["id"]] == officielles[p["id"]]
                                           for seed in sorted(vivants)}}
              for p in paires]
    seeds = sorted(vivants)
    entete = ["id", "question", "Qwen (oracle)", "point zero"] + \
             ["vivant s%d" % s for s in seeds] + ["monde"]
    table = ["| " + " | ".join(entete) + " |",
             "|" + "---|" * len(entete)]
    for l in lignes:
        cellules = ([l["id"], l["question"], l["qwen"], l["point_zero"]]
                    + [l["vivant"][str(s)] for s in seeds] + [l["monde"]])
        table.append("| " + " | ".join(cellules) + " |")
    write_json(S24 / "tableau.json", {
        "schema": "numenia.s24.tableau/1",
        "colonnes": ["question", "qwen", "point_zero"] + ["vivant_s%d" % s for s in seeds]
                    + ["monde"],
        "vivant_pas": dernier, "n": len(lignes), "lignes": lignes,
    })
    (S24 / "tableau.md").write_text(
        "\n".join([
            "# S24 — TABLEAU A TROIS COLONNES (F2)",
            "",
            "Question -> reponse de Qwen (l'oracle) -> reponse du point zero -> "
            "reponse du vivant a %d pas. %d lignes." % (dernier, len(lignes)),
            "",
            "Le point zero redit l'oracle par construction (copie) ; le vivant est "
            "la tete seule, apres %d pas de vie sur la copie." % dernier,
            "",
        ] + table) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
