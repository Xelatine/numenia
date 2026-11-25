#!/usr/bin/env python3
"""S15 P2/P3/P4 -- DONNER LA VIE : injection, curriculum cyclique, poids des regles.

Trois chantiers, un seul protocole (S8 inchange : 64 noeuds, 600 aretes, 600 pas,
alpha=1 beta=1 gamma=0, restauration du meilleur pas), chaque condition mesuree
sur TROIS semences :

``vie``         T2/T3 : le receveur de 64 noeuds recoit l'injection des regles de
                conversation AVANT sa vie (protocole S14 condition c, la seule qui
                avait gagne : 52,30 % contre 47,06 %), puis 600 pas. Mesure sur
                les PAIRES question -> reponse : top-1 de la premiere reponse,
                entropie H (la certitude), et reponse complete en glouton.
``curriculum``  K1 : salutations -> structure -> logique, en LINEAIRE (3 blocs de
                200 pas) contre CYCLIQUE (6 blocs de 100 : on repasse). Meme
                budget, meme cerveau, seule la forme du programme change.
``poids``       F1 : pendant la vie, les fenetres qui portent une regle (une
                question et sa reponse) sont presentees plus souvent que les
                bigrammes libres. Une seule variable : la distribution de tirage.
                La taxonomie de S14 (canal_rapide, regle_absente, ...) est mesuree
                avant et apres.

    python s15_vie.py vie --seeds 1 2 3
    python s15_vie.py curriculum --seeds 1 2 3
    python s15_vie.py poids --seeds 1 2 3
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

import torch

from lab_common import LAB, read_json, set_seed, write_json  # noqa: E402
from microscope import classer, echecs, fenetres_professeur, mesurer  # noqa: E402
from repaired_mycelia import load_brain, save_brain, train_repaired  # noqa: E402
from s14_precision import _moyenne, construire_receveur  # noqa: E402
from teacher import BlackboxTeacher  # noqa: E402

import s15_corpus  # noqa: E402

OUT = LAB / "s15"
SEQ = 8
NODES = 64
EDGES = 600
STEPS = 600
LR = 2e-3
WD = 0.01
BATCH = 16
ORDRE = ("salutation", "enchaine", "logique")


# ---------------------------------------------------------------------------
# Le corpus, avec les trois regimes de tirage (une seule variable a la fois)
# ---------------------------------------------------------------------------
class CorpusS15:
    """Le professeur lu comme un corpus, avec trois regimes de tirage.

    ``complet`` : tirage uniforme des fenetres d'entrainement (protocole S8/S14).
    ``cycle``   : tirage restreint aux types actifs (``actif``), change par
                  l'appelant a chaque bloc -- c'est le curriculum cyclique.
    ``poids``   : les fenetres qui portent une regle (un « ? » suivi de sa
                  reponse DANS la fenetre) sont tirees ``poids`` fois plus
                  souvent que les autres. Rien d'autre ne bouge : ni la perte,
                  ni le professeur, ni les pas.
    """

    def __init__(self, chemin, regime: str = "complet", poids: float = 3.0) -> None:
        blob = read_json(chemin)
        self.vocab = int(blob["vocab"])
        self.seq_len = int(blob.get("seq_len", SEQ))
        fen = blob.get("fenetres", [])
        self.train_rows = [f for f in fen if f.get("split") == "train"]
        self.val_rows = [f for f in fen if f.get("split") == "val"]
        if not self.train_rows or not self.val_rows:
            raise ValueError("professeur sans train ou sans val : %s" % chemin)
        self.train = torch.tensor([f["ids"] for f in self.train_rows], dtype=torch.long)
        self.val = torch.tensor([f["ids"] for f in self.val_rows], dtype=torch.long)
        self.types = [str(f.get("type", "?")) for f in self.train_rows]
        # L'identifiant du « ? » (et non la chaine "?" : les ids sont des entiers,
        # comparer une chaine a un entier rend un detecteur toujours faux -- bug
        # paye une fois, mesure : 0 fenetre porteuse sur 103, deux bras
        # strictement identiques).
        mots = json.loads((OUT / ("vocab_v%d.json" % self.vocab)).read_text(encoding="utf-8"))
        self.qid = int(mots.index("?")) if "?" in mots else -1
        self.regime = str(regime)
        self.poids = float(poids)
        self.actif: set[str] | None = None
        self.index = {t: [i for i, u in enumerate(self.types) if u == t] for t in set(self.types)}
        porteuses = set()
        for i, row in enumerate(self.train_rows):
            ids = [int(x) for x in row["ids"]]
            if self.qid >= 0 and self.qid in ids[:-1]:
                porteuses.add(i)
        self.regles = sorted(porteuses)
        self.libres = [i for i in range(len(self.train_rows)) if i not in porteuses]

    @property
    def vocab_size(self) -> int:
        return self.vocab

    def _tirage(self, size: int, generator) -> torch.Tensor:
        if self.regime == "poids" and self.regles and self.libres:
            n_r, n_l = len(self.regles), len(self.libres)
            seuil = (self.poids * n_r) / (self.poids * n_r + n_l)
            picks = []
            for u in torch.rand(int(size), generator=generator).tolist():
                if u < seuil:
                    picks.append(self.regles[int(torch.randint(0, n_r, (1,), generator=generator))])
                else:
                    picks.append(self.libres[int(torch.randint(0, n_l, (1,), generator=generator))])
            return self.train[picks]
        piscine = self.train
        if self.regime == "cycle" and self.actif:
            ids = [i for t in sorted(self.actif) for i in self.index.get(t, [])]
            if ids:
                piscine = self.train[ids]
        idx = torch.randint(0, int(piscine.shape[0]), (int(size),), generator=generator)
        return piscine[idx]

    def batch(self, size: int, split: str = "train", generator=None):
        piscine = self.train if split == "train" else self.val
        if split != "train":
            idx = torch.randint(0, int(piscine.shape[0]), (int(size),), generator=generator)
            x = piscine[idx]
            return x, x
        x = self._tirage(size, generator)
        return x, x

    def fixed(self, count: int, split: str = "val"):
        piscine = self.train if split == "train" else self.val
        out = []
        for row in range(min(int(count), int(piscine.shape[0]))):
            x = piscine[row : row + 1]
            out.append((x, x))
        return out

    def targets(self, x: torch.Tensor) -> torch.Tensor:
        return x


def _fusion(nom: str) -> list[dict]:
    """Les semences deja payees, relues sur le disque (une par fichier).

    Lecon des OOM de cette session : un run qui meurt a la troisieme semence ne
    doit pas emporter les deux premieres. Chaque semence est ecrite des qu'elle
    est mesuree, et le resume se recalcule sur ce qui existe.
    """
    fichiers = sorted(OUT.glob(nom + "_seed*.json"))
    return [read_json(p) for p in fichiers]


def entrainer(professeur: Path, seed: int, steps: int = STEPS, brain=None,
              corpus=None, on_step=None, log_every: int = 200,
              arret: str = "val") -> tuple:
    """Le protocole S8, et le choix du pas d'arret (une variable de plus, S15).

    ``arret`` decide ce qui choisit le cerveau publie :

    * ``val``   (defaut, protocole S8/S14) : la perte sur 40 fenetres de
      VALIDATION, c'est-a-dire des familles jamais vues. C'est le bon critere
      pour une regle generalisable (S14 : antecedent de 2 tokens) ;
    * ``train`` : la perte sur 40 fenetres d'entrainement (selection en
      echantillon) ;
    * ``aucun`` : pas de restauration, le dernier pas est publie.

    Pourquoi la question se pose en S15 : les reponses d'une famille tenue a
    part ne se DEDUISENT pas du materiau (il n'y a pas de regle generale
    « quelle est la reponse a une question jamais posee ») : la validation est
    donc dominee par une perte irreductible, et le « meilleur pas » y est
    choisi par le bruit. Mesure : il tombe au pas 200/600, et le cerveau
    restaure est sous-entraine. C'est un fait a publier, pas a cacher.
    """
    import gc

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    corpus = corpus if corpus is not None else CorpusS15(professeur)
    if brain is None:
        brain = construire_receveur(professeur, seed, NODES, EDGES, 0)
    teacher = BlackboxTeacher.from_file(professeur, split="train", hidden_dim=int(brain.dim))
    val = corpus.fixed(40, "train" if str(arret) == "train" else "val")
    set_seed(seed)
    trained = train_repaired(
        brain, corpus, int(steps), lr=LR, batch=BATCH, seed=seed, log_every=log_every,
        weight_decay=WD, val_batches=val, lifecycle_every=100, teacher=teacher,
        alpha=1.0, beta=1.0, gamma=0.0, temperature=1.0, projector_init="random",
        restore_best=(str(arret) != "aucun"), on_step=on_step,
    )
    if str(arret) == "aucun":
        # Pas de restauration : le cerveau publie est celui du dernier pas, et
        # le dire dans les metadonnees (sinon le fichier annoncerait un pas
        # qu'il n'a pas).
        trained["best_step"] = int(steps)
    if teacher.misses:
        raise RuntimeError("%d fenetres d'entrainement absentes du professeur" % teacher.misses)
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return trained.get("brain", brain), trained


# ---------------------------------------------------------------------------
# La mesure
# ---------------------------------------------------------------------------
def bilan(brain, professeur: Path, paires: list[dict]) -> dict:
    """Les paires (train, val, par type) + la mesure de fenetres comparable a S14."""
    sortie = {"fenetres": mesurer(brain, fenetres_professeur(professeur, split="val"))}
    for nom, selection in (
        ("corpus", paires),
        ("train", [p for p in paires if p["split"] == "train"]),
        ("val", [p for p in paires if p["split"] == "val"]),
        ("logique", [p for p in paires if p["type"] == "logique"]),
        ("salutation", [p for p in paires if p["type"] == "salutation"]),
        ("enchaine", [p for p in paires if p["type"] == "enchaine"]),
    ):
        if selection:
            sortie[nom] = s15_corpus.mesurer_paires(brain, selection)
    return sortie


def _ligne(nom: str, b: dict) -> str:
    return ("%-12s top-1 %5.1f %% | exact %5.1f %% | H %.2f | fenetres %5.1f %%"
            % (nom, 100 * b["corpus"]["top1"], 100 * b["corpus"]["exact"],
               b["corpus"]["H"], 100 * b["fenetres"]["top1_unique"]))


def empreinte(brain, professeur: Path, paires: list[dict], limite: int = 24) -> dict:
    """La taxonomie de S14 sur les echecs de validation (avant/apres F1)."""
    val = fenetres_professeur(professeur, split="val")
    cas = echecs(brain, val, int(limite))
    etiquettes = Counter()
    for cas_ in cas:
        etiquettes[classer(brain, cas_["prefixe"], cas_["attendu"], cas_["predit"])["etiquette"]] += 1
    return {"echecs": len(cas), "taxonomie": dict(etiquettes)}


# ---------------------------------------------------------------------------
# T2 + T3 : l'injection puis la vie
# ---------------------------------------------------------------------------
def chantier_vie(args) -> dict:
    from injecteur_regles import charger_regles, injecter

    professeur = Path(args.professeur)
    paires = s15_corpus.charger_paires(args.paires)
    regles = charger_regles(professeur, longueur=2)
    resultat = {"professeur": professeur.name, "vocab": len(s15_corpus.vocabulaire()),
                "regles": len(regles), "critere_top1": 0.60, "critere_H": 2.0, "seeds": []}
    for seed in args.seeds:
        # (a) distillation seule : le temoin de S14 (47,06 %)
        debut = time.perf_counter()
        brain_a, t_a = entrainer(professeur, seed, args.steps)
        nom_a = OUT / ("a_distille_seed%d.pt" % seed)
        save_brain(nom_a, brain_a, step=t_a["best_step"],
                   extra={"type": "brain", "canal": "distillation", "seed": seed, "s15": True})
        bilan_a = bilan(load_brain(nom_a), professeur, paires)

        # (c) injection AVANT vie : le squelette, puis la chair
        brain_c = construire_receveur(professeur, seed, NODES, EDGES, 0)
        rapport = injecter(brain_c, regles)
        avant = bilan(brain_c, professeur, paires)
        brain_c, t_c = entrainer(professeur, seed, args.steps, brain=brain_c)
        nom_c = OUT / ("cerveau_s15_seed%d.pt" % seed)
        save_brain(nom_c, brain_c, step=t_c["best_step"],
                   extra={"type": "brain", "canal": "injection+vie", "seed": seed, "s15": True,
                          "regles": len(regles)})
        brain_c = load_brain(nom_c)
        bilan_c = bilan(brain_c, professeur, paires)
        resultat["seeds"].append(
            {
                "seed": int(seed),
                "secondes": round(time.perf_counter() - debut, 1),
                "a": {"bilan": bilan_a, "best_step": t_a["best_step"]},
                "c": {"bilan": bilan_c, "avant_vie": avant, "best_step": t_c["best_step"],
                      "injection": {k: rapport[k] for k in
                                    ("noeuds_cables", "detecteurs_ouverts", "tete")}},
            }
        )
        write_json(OUT / ("vie_seed%d.json" % seed), resultat["seeds"][-1])
        print("[vie seed%d] %s" % (seed, _ligne("a temoin", bilan_a)))
        print("            %s" % _ligne("c injection", bilan_c))
        print("            avant vie (injection seule) : top-1 %.1f %% / H %.2f"
              % (100 * avant["corpus"]["top1"], avant["corpus"]["H"]))

    fusion = _fusion("vie")
    if fusion:
        resultat["seeds"] = fusion
    resume = {}
    for bras in ("a", "c"):
        resume[bras] = {
            "top1": _moyenne([s[bras]["bilan"]["corpus"]["top1"] for s in resultat["seeds"]]),
            "exact": _moyenne([s[bras]["bilan"]["corpus"]["exact"] for s in resultat["seeds"]]),
            "H": _moyenne([s[bras]["bilan"]["corpus"]["H"] for s in resultat["seeds"]]),
            "top1_val": _moyenne([s[bras]["bilan"]["val"]["top1"] for s in resultat["seeds"]]),
            "top1_train": _moyenne([s[bras]["bilan"]["train"]["top1"] for s in resultat["seeds"]]),
            "top1_logique": _moyenne([s[bras]["bilan"]["logique"]["top1"] for s in resultat["seeds"]]),
            "fenetres_unique": _moyenne(
                [s[bras]["bilan"]["fenetres"]["top1_unique"] for s in resultat["seeds"]]),
        }
    resume["verdict"] = {
        "c_sur_a": resume["c"]["top1"]["moyenne"] > resume["a"]["top1"]["moyenne"],
        "gain_c_moins_a": round(resume["c"]["top1"]["moyenne"] - resume["a"]["top1"]["moyenne"], 4),
        "top1_atteint": bool(resume["c"]["top1"]["moyenne"] >= 0.60),
        "H_atteint": bool(resume["c"]["H"]["moyenne"] <= 2.0),
    }
    resultat["resume"] = resume
    write_json(OUT / "vie.json", resultat)
    print("[vie] a %.1f %% (H %.2f) | c %.1f %% (H %.2f) | criteres top-1 %.0f %% %s, H<=2.0 %s"
          % (100 * resume["a"]["top1"]["moyenne"], resume["a"]["H"]["moyenne"],
             100 * resume["c"]["top1"]["moyenne"], resume["c"]["H"]["moyenne"],
             100 * resultat["critere_top1"], "OK" if resume["verdict"]["top1_atteint"] else "NON",
             "OK" if resume["verdict"]["H_atteint"] else "NON"))
    return resultat


# ---------------------------------------------------------------------------
# K1 : lineaire contre cyclique
# ---------------------------------------------------------------------------
def _plan(nom: str, steps: int) -> list[tuple[str, int, int]]:
    """(type, premier pas, dernier pas) -- le meme budget pour les deux bras."""
    if nom == "cyclique":
        bloc = max(1, int(steps) // 6)
        plan = []
        for k in range(6):
            plan.append((ORDRE[k % 3], k * bloc + 1, (k + 1) * bloc))
        if plan[-1][2] < int(steps):
            plan[-1] = (plan[-1][0], plan[-1][1], int(steps))
        return plan
    bloc = max(1, int(steps) // 3)
    plan = []
    for k, typ in enumerate(ORDRE):
        plan.append((typ, k * bloc + 1, (k + 1) * bloc))
    if plan[-1][2] < int(steps):
        plan[-1] = (plan[-1][0], plan[-1][1], int(steps))
    return plan


def chantier_curriculum(args) -> dict:
    professeur = Path(args.professeur)
    paires = s15_corpus.charger_paires(args.paires)
    resultat = {"professeur": professeur.name, "seeds": [], "plans": {}}
    for nom in ("lineaire", "cyclique"):
        resultat["plans"][nom] = _plan(nom, args.steps)
    for seed in args.seeds:
        lignes = {}
        for nom in ("lineaire", "cyclique"):
            plan = _plan(nom, args.steps)
            corpus = CorpusS15(professeur, regime="cycle")
            corpus.actif = {plan[0][0]}

            def bascule(_brain, step, _x, plan=plan, corpus=corpus):
                for typ, debut, fin in plan:
                    if debut <= int(step) <= fin:
                        corpus.actif = {typ}
                        return

            brain, trained = entrainer(professeur, seed, args.steps, corpus=corpus,
                                       on_step=bascule, arret=args.arret)
            nom_pt = OUT / ("%s_seed%d.pt" % (nom, seed))
            save_brain(nom_pt, brain, step=trained["best_step"],
                       extra={"type": "brain", "canal": nom, "seed": seed, "s15": True})
            mesure = bilan(load_brain(nom_pt), professeur, paires)
            lignes[nom] = mesure
        resultat["seeds"].append({"seed": int(seed), **lignes})
        write_json(OUT / ("curriculum_seed%d.json" % seed), resultat["seeds"][-1])
        print("[curriculum seed%d] lineaire %.1f %% (logique %.1f %%) | cyclique %.1f %% "
              "(logique %.1f %%)"
              % (seed, 100 * lignes["lineaire"]["corpus"]["top1"],
                 100 * lignes["lineaire"]["logique"]["top1"],
                 100 * lignes["cyclique"]["corpus"]["top1"],
                 100 * lignes["cyclique"]["logique"]["top1"]))

    fusion = _fusion("curriculum")
    if fusion:
        resultat["seeds"] = fusion
    resume = {}
    for nom in ("lineaire", "cyclique"):
        resume[nom] = {
            "top1": _moyenne([s[nom]["corpus"]["top1"] for s in resultat["seeds"]]),
            "logique": _moyenne([s[nom]["logique"]["top1"] for s in resultat["seeds"]]),
            "enchaine": _moyenne([s[nom]["enchaine"]["top1"] for s in resultat["seeds"]]),
            "salutation": _moyenne([s[nom]["salutation"]["top1"] for s in resultat["seeds"]]),
            "H": _moyenne([s[nom]["corpus"]["H"] for s in resultat["seeds"]]),
        }
    resume["verdict"] = {
        "cyclique_sur_lineaire": resume["cyclique"]["top1"]["moyenne"]
        > resume["lineaire"]["top1"]["moyenne"],
        "ecart": round(resume["cyclique"]["top1"]["moyenne"] - resume["lineaire"]["top1"]["moyenne"], 4),
        "global_tenu": bool(resume["cyclique"]["top1"]["moyenne"] >= 0.40),
        "specialisation_tenue": bool(resume["cyclique"]["logique"]["moyenne"] >= 0.80),
    }
    resultat["resume"] = resume
    write_json(OUT / "curriculum.json", resultat)
    print("[curriculum] lineaire %.1f %% | cyclique %.1f %% -> %s (global>=40 %% %s, logique>=80 %% %s)"
          % (100 * resume["lineaire"]["top1"]["moyenne"], 100 * resume["cyclique"]["top1"]["moyenne"],
             "cyclique" if resume["verdict"]["cyclique_sur_lineaire"] else "lineaire",
             "OK" if resume["verdict"]["global_tenu"] else "NON",
             "OK" if resume["verdict"]["specialisation_tenue"] else "NON"))
    return resultat


# ---------------------------------------------------------------------------
# F1 : le poids des regles pendant la vie
# ---------------------------------------------------------------------------
def chantier_poids(args) -> dict:
    from injecteur_regles import charger_regles, injecter

    professeur = Path(args.professeur)
    paires = s15_corpus.charger_paires(args.paires)
    regles = charger_regles(professeur, longueur=2)
    resultat = {"professeur": professeur.name, "poids": float(args.poids), "seeds": []}
    for seed in args.seeds:
        lignes = {}
        for nom, regime in (("sans", "complet"), ("poids", "poids")):
            if getattr(args, "bras", "tous") not in ("tous", nom):
                continue
            brain = construire_receveur(professeur, seed, NODES, EDGES, 0)
            injecter(brain, regles)
            corpus = CorpusS15(professeur, regime=regime, poids=float(args.poids))
            brain, trained = entrainer(professeur, seed, args.steps, brain=brain, corpus=corpus,
                                       arret=args.arret)
            nom_pt = OUT / ("poids_%s_seed%d.pt" % (nom, seed))
            save_brain(nom_pt, brain, step=trained["best_step"],
                       extra={"type": "brain", "canal": "poids:" + regime, "seed": seed, "s15": True})
            brain = load_brain(nom_pt)
            lignes[nom] = {"bilan": bilan(brain, professeur, paires),
                           "taxonomie": empreinte(brain, professeur, paires)}
        if "sans" not in lignes:
            # Le bras "sans" est exactement la recette du bras sans arret de T3
            # (injection + corpus complet + 600 pas, aucune restauration) : on le
            # reprend de la, semence par semence, au lieu de le repayer. La
            # semence 1 a ete mesuree par les deux chemins et donne le meme
            # chiffre au chiffre pres (53,7 % / H 1,33), ce qui verifie
            # l'identite des recettes.
            reference = OUT / ("arret_seed%d.json" % seed)
            if reference.exists():
                blob = read_json(reference)
                cerveau = load_brain(OUT / ("arret_aucun_seed%d.pt" % seed))
                lignes["sans"] = {
                    "bilan": blob["aucun"]["bilan"],
                    "taxonomie": empreinte(cerveau, professeur, paires),
                    "repris_de": "arret_seed%d (bras sans arret)" % seed,
                }
        resultat["seeds"].append({"seed": int(seed), **lignes})
        write_json(OUT / ("poids_seed%d.json" % seed), resultat["seeds"][-1])
        print("[poids seed%d] sans %.1f %% (H %.2f) | poids %.1f %% (H %.2f) | canal_rapide %s -> %s"
              % (seed, 100 * lignes["sans"]["bilan"]["corpus"]["top1"],
                 lignes["sans"]["bilan"]["corpus"]["H"],
                 100 * lignes["poids"]["bilan"]["corpus"]["top1"],
                 lignes["poids"]["bilan"]["corpus"]["H"],
                 lignes["sans"]["taxonomie"]["taxonomie"].get("canal_rapide", 0),
                 lignes["poids"]["taxonomie"]["taxonomie"].get("canal_rapide", 0)))

    fusion = _fusion("poids")
    if fusion:
        resultat["seeds"] = fusion
    sans = {k: _moyenne([s["sans"]["bilan"]["corpus"][k] for s in resultat["seeds"]])
            for k in ("top1", "exact", "H")}
    avec = {k: _moyenne([s["poids"]["bilan"]["corpus"][k] for s in resultat["seeds"]])
            for k in ("top1", "exact", "H")}
    cr_sans = sum(s["sans"]["taxonomie"]["taxonomie"].get("canal_rapide", 0) for s in resultat["seeds"])
    cr_poids = sum(s["poids"]["taxonomie"]["taxonomie"].get("canal_rapide", 0) for s in resultat["seeds"])
    resultat["resume"] = {
        "sans": sans,
        "poids": avec,
        "ecart_top1": round(avec["top1"]["moyenne"] - sans["top1"]["moyenne"], 4),
        "canal_rapide_sans": int(cr_sans),
        "canal_rapide_poids": int(cr_poids),
        "verdict": ("poids" if avec["top1"]["moyenne"] > sans["top1"]["moyenne"] + 0.01
                    else ("sans" if avec["top1"]["moyenne"] < sans["top1"]["moyenne"] - 0.01
                          else "nul")),
        "taxonomie_sans": dict(Counter(
            k for s in resultat["seeds"] for k, v in s["sans"]["taxonomie"]["taxonomie"].items()
            for _ in range(int(v)))),
        "taxonomie_poids": dict(Counter(
            k for s in resultat["seeds"] for k, v in s["poids"]["taxonomie"]["taxonomie"].items()
            for _ in range(int(v)))),
    }
    write_json(OUT / "poids.json", resultat)
    print("[poids] sans %.1f %% | avec poids %.1f %% (%+.1f pts) | canal_rapide %d -> %d -> %s"
          % (100 * sans["top1"]["moyenne"], 100 * avec["top1"]["moyenne"],
             100 * resultat["resume"]["ecart_top1"], cr_sans, cr_poids,
             resultat["resume"]["verdict"]))
    return resultat


def chantier_arret(args) -> dict:
    """D2 : qui choisit le cerveau publie -- et combien de pas il a vraiment eus."""
    from injecteur_regles import charger_regles, injecter

    professeur = Path(args.professeur)
    paires = s15_corpus.charger_paires(args.paires)
    regles = charger_regles(professeur, longueur=2)
    resultat = {"professeur": professeur.name, "seeds": []}
    for seed in args.seeds:
        lignes = {}
        for nom in ("val", "aucun"):
            brain = construire_receveur(professeur, seed, NODES, EDGES, 0)
            injecter(brain, regles)
            brain, trained = entrainer(professeur, seed, args.steps, brain=brain, arret=nom)
            chemin = OUT / ("arret_%s_seed%d.pt" % (nom, seed))
            save_brain(chemin, brain, step=trained["best_step"],
                       extra={"type": "brain", "canal": "injection+vie", "arret": nom,
                              "seed": seed, "s15": True})
            lignes[nom] = {"bilan": bilan(load_brain(chemin), professeur, paires),
                           "best_step": trained["best_step"]}
        resultat["seeds"].append({"seed": int(seed), **lignes})
        write_json(OUT / ("arret_seed%d.json" % seed), resultat["seeds"][-1])
        print("[arret seed%d] val : pas %s, top-1 %.1f %% (train %.1f, H %.2f) | sans arret : "
              "pas %s, top-1 %.1f %% (train %.1f, H %.2f)"
              % (seed, lignes["val"]["best_step"], 100 * lignes["val"]["bilan"]["corpus"]["top1"],
                 100 * lignes["val"]["bilan"]["train"]["top1"], lignes["val"]["bilan"]["corpus"]["H"],
                 lignes["aucun"]["best_step"],
                 100 * lignes["aucun"]["bilan"]["corpus"]["top1"],
                 100 * lignes["aucun"]["bilan"]["train"]["top1"],
                 lignes["aucun"]["bilan"]["corpus"]["H"]))
    fusion = _fusion("arret")
    if fusion:
        resultat["seeds"] = fusion
    resume = {}
    for nom in ("val", "aucun"):
        resume[nom] = {
            "top1": _moyenne([s[nom]["bilan"]["corpus"]["top1"] for s in resultat["seeds"]]),
            "top1_train": _moyenne([s[nom]["bilan"]["train"]["top1"] for s in resultat["seeds"]]),
            "exact": _moyenne([s[nom]["bilan"]["corpus"]["exact"] for s in resultat["seeds"]]),
            "H": _moyenne([s[nom]["bilan"]["corpus"]["H"] for s in resultat["seeds"]]),
            "best_step": _moyenne([float(s[nom]["best_step"]) for s in resultat["seeds"]]),
        }
    resume["ecart"] = round(resume["aucun"]["top1"]["moyenne"] - resume["val"]["top1"]["moyenne"], 4)
    resultat["resume"] = resume
    write_json(OUT / "arret.json", resultat)
    print("[arret] avec arret val %.1f %% (pas %s) | sans arret %.1f %% (pas 600) | ecart %+.1f pts"
          % (100 * resume["val"]["top1"]["moyenne"], resume["val"]["best_step"]["moyenne"],
             100 * resume["aucun"]["top1"]["moyenne"], 100 * resume["ecart"]))
    return resultat


def main() -> None:
    parser = argparse.ArgumentParser(description="S15 : la vie du cerveau conversationnel")
    parser.add_argument("chantier", choices=["vie", "curriculum", "poids", "arret", "tout"])
    parser.add_argument("--professeur", default=str(OUT / "professeur_v316.json"))
    parser.add_argument("--paires", default=str(OUT / "paires_v316.json"))
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    parser.add_argument("--steps", type=int, default=STEPS)
    parser.add_argument("--poids", type=float, default=3.0)
    parser.add_argument("--bras", default="tous", choices=["tous", "sans", "poids"])
    parser.add_argument(
        "--arret", default="aucun", choices=["val", "train", "aucun"],
        help="qui choisit le pas publie (voir entrainer) ; mesure S15 : la validation "
             "par familles tenues a part restaure le pas 200 et sous-entraine (19,5 %% "
             "contre 53,7 %% sans arret)",
    )
    args = parser.parse_args()

    if args.chantier in ("vie", "tout"):
        chantier_vie(args)
    if args.chantier in ("curriculum", "tout"):
        chantier_curriculum(args)
    if args.chantier in ("poids", "tout"):
        chantier_poids(args)
    if args.chantier in ("arret", "tout"):
        chantier_arret(args)


if __name__ == "__main__":
    main()
