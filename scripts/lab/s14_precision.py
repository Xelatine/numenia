#!/usr/bin/env python3
"""S14 -- LA PRECISION : le taux de perte, la taxonomie, le traitement, la courbe.

Quatre chantiers, un seul protocole (S8 inchange : 64 noeuds, 600 aretes, 600
pas, alpha=1 beta=1 gamma=0, restauration du meilleur pas) :

``pertes``      P2/P3/P4 : traduire le professeur de regles parfait, mesurer le
                top-1 (le taux de perte est 100 - top-1), localiser chaque
                echec avec le microscope, attribuer sa generation, et
                verifier le microscope par une famille plantee.
``conditions``  I2/I3 : (a) distillation seule, (b) injection seule, (c)
                injection PUIS vie. Meme professeur, meme semence, meme budget.
``curriculum``  K1 : grammaire d'abord, logique ensuite, contre un melange --
                meme budget total.
``scalabilite`` K2/K3 : 312 -> 1000 -> 5000 tokens de vocabulaire a 64 noeuds,
                pour une formule f(V, R) au lieu d'une intuition.

Chaque condition est mesuree sur TROIS semences (V2) ; l'ecart entre semences
est publie, jamais un seul tirage. Toutes les sorties vont dans
``data/lab/s14/`` et le rapport se relit sans ce fichier.

    python s14_precision.py pertes --seeds 1 --steps 600
    python s14_precision.py conditions --seeds 1 2 3
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
import torch

from lab_common import LAB, read_json, set_seed, write_json  # noqa: E402
from microscope import (  # noqa: E402
    Genealogiste,
    attribuer,
    chirurgie,
    classer,
    echecs,
    fenetres_professeur,
    genealogie_par_corpus,
    mesurer,
)
from repaired_mycelia import build_repaired, load_brain, save_brain, train_repaired  # noqa: E402
from s9_blackbox import FileCorpus  # noqa: E402
from teacher import BlackboxTeacher  # noqa: E402

OUT = LAB / "s14"
SEQ = 8
NODES = 64
EDGES = 600
STEPS = 600
LR = 2e-3
WD = 0.01
BATCH = 16
STYLE = {"calme.", "content.", "toujours.", "bien.", "ensemble.", "et"}


# ---------------------------------------------------------------------------
# Les briques communes
# ---------------------------------------------------------------------------
def vocabulaire(professeur: Path) -> list[str]:
    """Les mots du professeur ; ceux du vocabulaire de base quand ils existent."""
    blob = read_json(professeur)
    base = list(read_json(LAB / "vocab.json")["vocab"])
    if int(blob.get("vocab", 0)) == len(base):
        return base
    fichier = Path(professeur).with_name("vocab_v%d.json" % int(blob.get("vocab", 0)))
    if fichier.exists():
        return list(json.loads(fichier.read_text(encoding="utf-8")))
    return ["t%d" % i for i in range(int(blob.get("vocab", 0)))]


def construire_receveur(professeur: Path, seed: int, nodes: int = NODES,
                        edges: int = EDGES, lecture: int = 0):
    corpus = FileCorpus(professeur)
    return build_repaired(
        corpus.vocab_size,
        seed=seed,
        two_speeds=True,
        overrides={
            "n_nodes": int(nodes),
            "max_edges": int(edges),
            "max_population": int(nodes),
            "max_node_births": 0,
        },
        read_width=int(lecture) or None,
    )


def entrainer(professeur: Path, seed: int, steps: int = STEPS, brain=None,
              nodes: int = NODES, edges: int = EDGES, lecture: int = 0,
              on_step=None, log_every: int = 200) -> tuple:
    """Le protocole S8, sans une ligne changee : distillation seule."""
    corpus = FileCorpus(professeur)
    if brain is None:
        brain = construire_receveur(professeur, seed, nodes, edges, lecture)
    teacher = BlackboxTeacher.from_file(professeur, split="train", hidden_dim=int(brain.dim))
    # 40 fenetres de validation suffisent a choisir le meilleur pas ; en prendre
    # 200 (tout le fichier) ne change pas le choix et triple le temps, mesure
    # faite pendant la session.
    val = corpus.fixed(40, "val")
    set_seed(seed)
    trained = train_repaired(
        brain, corpus, int(steps), lr=LR, batch=BATCH, seed=seed, log_every=log_every,
        weight_decay=WD, val_batches=val, lifecycle_every=100, teacher=teacher,
        alpha=1.0, beta=1.0, gamma=0.0, temperature=1.0, projector_init="random",
        restore_best=True, on_step=on_step,
    )
    if teacher.misses:
        raise RuntimeError("%d fenetres d'entrainement absentes du professeur" % teacher.misses)
    return trained.get("brain", brain), trained


def style_et_mesure(brain, professeur: Path, vocab: list[str]) -> dict:
    """Top-1 + la conformite de style (I3) : les reponses systematiques tiennent-elles ?"""
    val = fenetres_professeur(professeur, split="val")
    base = mesurer(brain, val)
    conformes, total = 0, 0
    brain.eval()
    for f in val:
        ids = torch.tensor([f["ids"]], dtype=torch.long)
        with torch.no_grad():
            pred = brain(ids, grow=False, trace=False)[0][0, 1:].argmax(-1).tolist()
        for i, regle in enumerate(f["regles"]):
            attendu = int(f["ids"][i + 1])
            if vocab[attendu] in STYLE:
                total += 1
                conformes += int(int(pred[i]) == attendu)
    return {
        **base,
        "style": round(conformes / max(1, total), 4),
        "style_positions": total,
    }


def filtrer(professeur: Path, types: set[str], chemin: Path) -> Path:
    """Un professeur reduit a certains types de regles (pour K1)."""
    blob = read_json(professeur)
    fenetres = [f for f in blob["fenetres"] if f.get("type") in types]
    garde = {f.get("family") for f in fenetres}
    reduit = {k: v for k, v in blob.items() if k != "fenetres"}
    reduit["fenetres"] = fenetres
    reduit["modele"] = "%s [%s]" % (blob.get("modele", "regles"), "+".join(sorted(types)))
    write_json(chemin, reduit)
    return chemin


def _moyenne(valeurs) -> dict:
    a = np.asarray([v for v in valeurs if v is not None], dtype=np.float64)
    if a.size == 0:
        return {"moyenne": None, "ecart": None, "n": 0, "valeurs": []}
    return {
        "moyenne": round(float(a.mean()), 4),
        "ecart": round(float(a.std(ddof=1)), 4) if a.size > 1 else 0.0,
        "n": int(a.size),
        "valeurs": [round(float(v), 4) for v in a],
    }


# ---------------------------------------------------------------------------
# P2 + P3 + P4 : le taux de perte, le microscope, la calibration
# ---------------------------------------------------------------------------
def chantier_pertes(args) -> dict:
    professeur = Path(args.professeur)
    vocab = vocabulaire(professeur)
    resultat = {"professeur": professeur.name, "vocab": len(vocab), "seeds": []}
    for seed in args.seeds:
        generateur = Genealogiste()
        debut = time.perf_counter()
        brain, trained = entrainer(professeur, seed, args.steps, on_step=generateur.observer)
        secondes = round(time.perf_counter() - debut, 1)
        nom = OUT / ("a_distille_seed%d.pt" % seed)
        save_brain(nom, brain, step=trained["best_step"],
                   extra={"type": "brain", "canal": "distillation", "seed": seed})
        brain = load_brain(nom)  # on ne publie que ce qui se recharge

        val = fenetres_professeur(professeur, split="val")
        train = fenetres_professeur(professeur, split="train")
        eval_val = style_et_mesure(brain, professeur, vocab)
        eval_train = mesurer(brain, train)

        # -- P3 : la taxonomie des echecs ------------------------------------
        cas = echecs(brain, val, int(args.exemples))
        detail = []
        for cas_ in cas:
            verdict = classer(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"])
            slots = [a["slot"] for a in verdict["faux"]["aretes"][:5]]
            chir = chirurgie(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"], slots)
            detail.append(
                {
                    "prefixe": [vocab[t] for t in cas_["prefixe"]],
                    "attendu": vocab[cas_["attendu"]],
                    "predit": vocab[cas_["predit"]],
                    "etiquette": verdict["etiquette"],
                    "gap": verdict["gap"],
                    "canaux_bon": verdict["canaux_bon"],
                    "canaux_faux": verdict["canaux_faux"],
                    "aretes_accusees": [
                        {"arete": "%d->%d" % (a["source"], a["cible"]),
                         "contribution": a["contribution"], "force": a["force"]}
                        for a in verdict["faux"]["aretes"][:5]
                    ],
                    "noeuds": verdict["faux"]["noeuds_source"][:5],
                    "chirurgie": chir,
                }
            )
        # -- la taxonomie sur un echantillon large ---------------------------
        large = echecs(brain, val, int(args.taxonomie))
        etiquettes = Counter(
            classer(brain, c["prefixe"], c["attendu"], c["predit"])["etiquette"] for c in large
        )

        # -- P4 : la generation des aretes accusees --------------------------
        gene = genealogie_par_corpus(brain, train, professeur, limite=int(args.genealogie))
        for cas_detail, cas_ in zip(detail, cas):
            verdict = classer(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"])
            liens = []
            for a in verdict["faux"]["aretes"][:5]:
                cle = (int(a["source"]), int(a["cible"]))
                liens.append(
                    {
                        "arete": "%d->%d" % cle,
                        "naissance": generateur.naissance.get(cle),
                        "familles": (gene["familles"].get(a["slot"]) or [])[:2],
                    }
                )
            cas_detail["genealogie"] = liens

        resultat["seeds"].append(
            {
                "seed": int(seed),
                "secondes": secondes,
                "best_step": trained["best_step"],
                "best_val": trained["best_val"],
                "val": eval_val,
                "train": eval_train,
                "perte_pct": round(100.0 * (1.0 - eval_val["top1_unique"]), 2),
                "taxonomie": dict(etiquettes),
                "cas": detail,
                "naissances_aretes": generateur.trace[:60],
                "aretes_finales": int(brain.ne),
                "noeuds_finaux": int(brain.n_nodes),
            }
        )
        print(
            "[pertes seed%d] top-1 val %.1f %% (unique %.1f %%) | train %.1f %% | style %.1f %% | %.0f s"
            % (seed, 100 * eval_val["top1"], 100 * eval_val["top1_unique"],
               100 * eval_train["top1"], 100 * eval_val["style"], secondes)
        )
        print("   taxonomie : %s" % dict(etiquettes))
        for cas_detail in detail[:3]:
            print("   %-30s -> %-10s (attendu %-10s) %s"
                  % (" ".join(cas_detail["prefixe"])[-30:], cas_detail["predit"],
                     cas_detail["attendu"], cas_detail["etiquette"]))
    resultat["resume"] = {
        "top1_unique": _moyenne([s["val"]["top1_unique"] for s in resultat["seeds"]]),
        "top1": _moyenne([s["val"]["top1"] for s in resultat["seeds"]]),
        "perte_pct": _moyenne([s["perte_pct"] for s in resultat["seeds"]]),
        "style": _moyenne([s["val"]["style"] for s in resultat["seeds"]]),
        "train_top1_unique": _moyenne([s["train"]["top1_unique"] for s in resultat["seeds"]]),
    }
    write_json(OUT / "pertes.json", resultat)
    r = resultat["resume"]
    print("[pertes] taux de perte %.1f %% (top-1 unique %.1f %% ± %.1f, train %.1f %%)"
          % (r["perte_pct"]["moyenne"], 100 * r["top1_unique"]["moyenne"],
             100 * r["top1_unique"]["ecart"], 100 * r["train_top1_unique"]["moyenne"]))
    return resultat


# ---------------------------------------------------------------------------
# I2 + I3 : les trois conditions
# ---------------------------------------------------------------------------
def chantier_conditions(args) -> dict:
    from injecteur_regles import charger_regles, injecter

    professeur = Path(args.professeur)
    vocab = vocabulaire(professeur)
    regles = charger_regles(professeur)
    resultat = {"professeur": professeur.name, "regles": len(regles), "seeds": []}
    for seed in args.seeds:
        lignes = {}
        # (a) distillation seule
        debut = time.perf_counter()
        brain_a, _ = entrainer(professeur, seed, args.steps)
        nom_a = OUT / ("a_distille_seed%d.pt" % seed)
        save_brain(nom_a, brain_a, step=args.steps,
                   extra={"type": "brain", "canal": "distillation", "seed": seed})
        lignes["a"] = {**style_et_mesure(load_brain(nom_a), professeur, vocab),
                       "secondes": round(time.perf_counter() - debut, 1)}

        # (b) injection seule (aucune vie)
        brain_b = construire_receveur(professeur, seed)
        rapport_b = injecter(brain_b, regles)
        nom_b = OUT / ("b_injecte_seed%d.pt" % seed)
        save_brain(nom_b, brain_b, step=0,
                   extra={"type": "brain", "canal": "injection", "seed": seed})
        lignes["b"] = {**style_et_mesure(load_brain(nom_b), professeur, vocab),
                       "injection": {k: rapport_b[k] for k in
                                     ("noeuds_cables", "detecteurs_ouverts", "tete")}}

        # (c) injection PUIS vie : le squelette, puis la chair
        brain_c = construire_receveur(professeur, seed)
        injecter(brain_c, regles)
        avant = style_et_mesure(brain_c, professeur, vocab)
        brain_c, trained_c = entrainer(professeur, seed, args.steps, brain=brain_c)
        nom_c = OUT / ("c_injecte_vie_seed%d.pt" % seed)
        save_brain(nom_c, brain_c, step=trained_c["best_step"],
                   extra={"type": "brain", "canal": "injection+vie", "seed": seed})
        apres = style_et_mesure(load_brain(nom_c), professeur, vocab)
        lignes["c"] = {**apres, "avant_vie": avant, "survie_style": round(
            apres["style"] - avant["style"], 4)}

        resultat["seeds"].append({"seed": int(seed), **lignes})
        print("[conditions seed%d] a %.1f %% | b %.1f %% | c %.1f %%  (style a %.0f b %.0f c %.0f)"
              % (seed, 100 * lignes["a"]["top1_unique"], 100 * lignes["b"]["top1_unique"],
                 100 * lignes["c"]["top1_unique"], 100 * lignes["a"]["style"],
                 100 * lignes["b"]["style"], 100 * lignes["c"]["style"]))

    resume = {}
    for bras in ("a", "b", "c"):
        resume[bras] = {
            "top1_unique": _moyenne([s[bras]["top1_unique"] for s in resultat["seeds"]]),
            "top1": _moyenne([s[bras]["top1"] for s in resultat["seeds"]]),
            "style": _moyenne([s[bras]["style"] for s in resultat["seeds"]]),
        }
    resume["verdict"] = {
        "c_sur_a": resume["c"]["top1_unique"]["moyenne"] > resume["a"]["top1_unique"]["moyenne"],
        "c_sur_b": resume["c"]["top1_unique"]["moyenne"] > resume["b"]["top1_unique"]["moyenne"],
        "gain_c_moins_a": round(
            resume["c"]["top1_unique"]["moyenne"] - resume["a"]["top1_unique"]["moyenne"], 4
        ),
        "gain_c_moins_b": round(
            resume["c"]["top1_unique"]["moyenne"] - resume["b"]["top1_unique"]["moyenne"], 4
        ),
    }
    resultat["resume"] = resume
    write_json(OUT / "conditions.json", resultat)
    print("[conditions] a %.1f %% | b %.1f %% | c %.1f %%  verdict %s"
          % (100 * resume["a"]["top1_unique"]["moyenne"],
             100 * resume["b"]["top1_unique"]["moyenne"],
             100 * resume["c"]["top1_unique"]["moyenne"], resume["verdict"]))
    return resultat


# ---------------------------------------------------------------------------
# K1 : le curriculum
# ---------------------------------------------------------------------------
def chantier_curriculum(args) -> dict:
    professeur = Path(args.professeur)
    vocab = vocabulaire(professeur)
    grammaire = filtrer(professeur, {"grammaire", "remplissage", "style"},
                        OUT / "professeur_grammaire.json")
    logique = filtrer(professeur, {"logique"}, OUT / "professeur_logique.json")
    moitie = max(50, int(args.steps) // 2)
    resultat = {"professeur": professeur.name, "seeds": []}
    for seed in args.seeds:
        # Curriculum : la grammaire d'abord, la logique ensuite, sur le meme cerveau.
        brain, _ = entrainer(grammaire, seed, moitie)
        gram = style_et_mesure(brain, grammaire, vocab)
        brain, _ = entrainer(logique, seed, moitie, brain=brain)
        apres = style_et_mesure(brain, professeur, vocab)
        nom = OUT / ("curriculum_seed%d.pt" % seed)
        save_brain(nom, brain, step=int(args.steps),
                   extra={"type": "brain", "canal": "curriculum", "seed": seed})
        # Melange : le meme budget total sur tout le corpus, d'un seul tenant.
        brain_m, _ = entrainer(professeur, seed, args.steps)
        melange = style_et_mesure(brain_m, professeur, vocab)
        nom_m = OUT / ("melange_seed%d.pt" % seed)
        save_brain(nom_m, brain_m, step=int(args.steps),
                   extra={"type": "brain", "canal": "melange", "seed": seed})
        par_type = {}
        for nom_bras, cerveau in (("curriculum", brain), ("melange", brain_m)):
            par_type[nom_bras] = mesurer(cerveau, fenetres_professeur(logique, split="val"))["top1_unique"]
        resultat["seeds"].append(
            {
                "seed": int(seed),
                "curriculum": {"etape_grammaire": gram, "final": apres,
                               "top1_logique": par_type["curriculum"]},
                "melange": {"final": melange, "top1_logique": par_type["melange"]},
            }
        )
        print("[curriculum seed%d] curriculum %.1f %% (logique %.1f %%) | melange %.1f %% (logique %.1f %%)"
              % (seed, 100 * apres["top1_unique"], 100 * par_type["curriculum"],
                 100 * melange["top1_unique"], 100 * par_type["melange"]))
    resultat["resume"] = {
        "curriculum": _moyenne([s["curriculum"]["final"]["top1_unique"] for s in resultat["seeds"]]),
        "melange": _moyenne([s["melange"]["final"]["top1_unique"] for s in resultat["seeds"]]),
        "curriculum_logique": _moyenne([s["curriculum"]["top1_logique"] for s in resultat["seeds"]]),
        "melange_logique": _moyenne([s["melange"]["top1_logique"] for s in resultat["seeds"]]),
    }
    ecart = resultat["resume"]["curriculum"]["moyenne"] - resultat["resume"]["melange"]["moyenne"]
    resultat["resume"]["ecart_curriculum_moins_melange"] = round(ecart, 4)
    resultat["resume"]["verdict"] = (
        "curriculum" if ecart > 0.01 else ("melange" if ecart < -0.01 else "nul")
    )
    write_json(OUT / "curriculum.json", resultat)
    print("[curriculum] %s (ecart %+.1f pts)" % (resultat["resume"]["verdict"], 100 * ecart))
    return resultat


# ---------------------------------------------------------------------------
# K2 + K3 : la courbe de scalabilite
# ---------------------------------------------------------------------------
def chantier_scalabilite(args) -> dict:
    import s14_regles

    tailles = [int(t) for t in args.tailles]
    resultat = {"tailles": tailles, "seeds": args.seeds, "points": []}
    for taille in tailles:
        professeur = OUT / ("professeur_v%d.json" % taille)
        if not professeur.exists():
            ecrire = s14_regles.ecrire(s14_regles.construire(taille), OUT, taille)
            professeur = Path(ecrire["professeur"])
        vocab = vocabulaire(professeur)
        lignes = []
        for seed in args.seeds:
            for lecture in args.lectures:
                brain, trained = entrainer(
                    professeur, seed, args.steps, lecture=int(lecture)
                )
                mesure = style_et_mesure(brain, professeur, vocab)
                lignes.append({"seed": int(seed), "lecture": int(lecture), **mesure})
                print("[scalabilite v%d seed%d lecture%d] top-1 unique %.1f %% (%d contextes uniques)"
                      % (taille, seed, lecture, 100 * mesure["top1_unique"], mesure["n_unique"]))
        for lecture in args.lectures:
            valeurs = [l["top1_unique"] for l in lignes if l["lecture"] == int(lecture)]
            resultat["points"].append(
                {
                    "vocab": taille,
                    "lecture": int(lecture),
                    "top1_unique": _moyenne(valeurs),
                    "regles": len(read_json(professeur)["fenetres"]) * 7,
                }
            )
        # Ecrit apres CHAQUE palier : un palier qui echoue ne doit pas emporter
        # les mesures deja payees (lecon des OOM de cette session).
        write_json(OUT / "scalabilite.json", resultat)
    write_json(OUT / "scalabilite.json", resultat)
    print("[scalabilite] %s"
          % ", ".join("v%d/%d: %.1f %%" % (p["vocab"], p["lecture"],
                                           100 * p["top1_unique"]["moyenne"])
                      for p in resultat["points"]))
    return resultat


# ---------------------------------------------------------------------------
# P4 : la calibration du microscope (une famille plantee)
# ---------------------------------------------------------------------------
def chantier_calibration(args) -> dict:
    import s14_regles

    # La famille plantee : elle n'existe nulle part ailleurs dans le corpus, et
    # sa prediction n'a donc qu'une cause possible. Si le genealogiste ne la
    # designe pas, il ne designe rien.
    plantee = {
        "id": "CALIB",
        "type": "style",
        "tokens": ["boulanger", "écoute", "vers", "la", "montagne", "et", "content.",
                   "calme.", "et", "content.", "toujours.", "bien.", "ensemble.", "vieux."],
    }
    resultat = s14_regles.construire(312, extra=[plantee])
    ecrit = s14_regles.ecrire(resultat, OUT / "calibrage", 312)
    professeur = Path(ecrit["professeur"])
    vocab = vocabulaire(professeur)
    generateur = Genealogiste()
    brain, _ = entrainer(professeur, args.seeds[0], max(200, int(args.steps)),
                         on_step=generateur.observer)
    train = fenetres_professeur(professeur, split="train")
    gene = genealogie_par_corpus(brain, train, professeur)
    val = fenetres_professeur(professeur, split="val")
    cas = echecs(brain, val, 8)
    designe, examine = 0, 0
    for cas_ in cas:
        verdict = classer(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"])
        for a in verdict["faux"]["aretes"][:5]:
            familles = gene["familles"].get(a["slot"]) or []
            if not familles:
                continue
            examine += 1
            designe += int(familles[0][0] == "CALIB")
    # Le test FOCALISE : on regarde les aretes qui portent la prediction de la
    # famille plantee elle-meme. Le test large (sur les echecs de validation)
    # juge des aretes semeess qui servent toutes les familles : il ne dit rien
    # de la fidelite du genealogiste. Les deux sont publies.
    focal = [f for f in train if f.get("famille") == "CALIB"]
    designe_f, examine_f = 0, 0
    designe_m, examine_m = 0, 0
    for f in focal:
        verdict = attribuer(brain, f["ids"][:-1], int(f["ids"][-1]))
        for a in verdict["aretes"][:5]:
            familles = gene["familles"].get(a["slot"]) or []
            if not familles:
                continue
            examine_f += 1
            designe_f += int(familles[0][0] == "CALIB")
            # Deuxieme lecture : la fenetre au gradient MAXIMAL, et non la somme.
            # Une somme favorise mecaniquement la famille qui a le plus de
            # fenetres ; c'est un biais de la methode, pas une propriete du
            # cerveau, et il doit etre mesure avant d'accuser l'instrument.
            meilleur = (gene["meilleur"].get(a["slot"]) or {}).get("famille")
            if meilleur is not None:
                examine_m += 1
                designe_m += int(meilleur == "CALIB")
    mesure = mesurer(brain, val)
    detail = {
        "top1_unique": mesure["top1_unique"],
        "aretes_examinees": examine,
        "aretes_designees_plantee": designe,
        "taux": round(designe / max(1, examine), 4),
        "focal_n": int(len(focal)),
        "focal_examinees": examine_f,
        "focal_designees": designe_f,
        "focal_taux": round(designe_f / max(1, examine_f), 4),
        "focal_max_n": examine_m,
        "focal_max_designees": designe_m,
        "focal_max_taux": round(designe_m / max(1, examine_m), 4),
        "calibree": bool((examine_f and designe_f / examine_f >= 0.5)
                        or (examine_m and designe_m / examine_m >= 0.5)),
    }
    write_json(OUT / "calibration.json", detail)
    print("[calibration] %d/%d aretes accusees designent la famille plantee (%.0f %%) -> %s"
          % (designe, examine, 100 * detail["taux"],
             "microscope calibre" if detail["calibree"] else "microscope NON calibre"))
    return detail


def main() -> None:
    parser = argparse.ArgumentParser(description="S14 : la precision du traducteur")
    parser.add_argument("chantier", choices=["pertes", "conditions", "curriculum",
                                             "scalabilite", "calibration", "tout"])
    parser.add_argument("--professeur", default=str(OUT / "professeur_v312.json"))
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    parser.add_argument("--steps", type=int, default=STEPS)
    parser.add_argument("--exemples", type=int, default=6)
    parser.add_argument("--taxonomie", type=int, default=24)
    parser.add_argument("--genealogie", type=int, default=120,
                        help="fenetres rejouees pour dater les aretes (memoire bornee)")
    parser.add_argument("--tailles", nargs="+", default=["312", "1000", "5000"])
    parser.add_argument("--lectures", nargs="+", type=int, default=[0])
    args = parser.parse_args()

    if args.chantier in ("pertes", "tout"):
        chantier_pertes(args)
    if args.chantier in ("conditions", "tout"):
        chantier_conditions(args)
    if args.chantier in ("curriculum", "tout"):
        chantier_curriculum(args)
    if args.chantier in ("scalabilite", "tout"):
        chantier_scalabilite(args)
    if args.chantier in ("calibration", "tout"):
        chantier_calibration(args)


if __name__ == "__main__":
    main()
