#!/usr/bin/env python3
"""S14 P1 -- le PROFESSEUR DE REGLES PARFAIT, et la barriere qui le juge.

Le diagnostic S11 a conclu que la relevance du traduit etait un probleme de
*materiau* : le corpus jouet est un flux de phrases tirees au hasard, et le
professeur Qwen est flou (masse couverte 13 %, H 5,65). Impossible, dans ces
conditions, de dire si la perte vient du traducteur ou du materiau.

Ce module fabrique l'autre extreme : un corpus dont chaque transition est une
REGLE EXPLICITE et DETERMINISTE sur les 312 mots du vocabulaire, et le
professeur dense synthetique qui en est la copie exacte. Par construction :

* la masse couverte vaut 1,0 (le professeur ne parle que de nos symboles) ;
* l'entropie par pas est basse (0 nat si le contexte n'a qu'un successeur) ;
* la cross-entropy du vrai token est ~0 ;
* les contextes ambigus sont COMPTES, pas caches (``plafond_ambiguite``).

C'est ce qui donne un chiffre de perte qui veut dire quelque chose : si un
professeur deterministe n'est pas recopie, la perte est celle du TRADUCTEUR,
pas celle du hasard du corpus.

Trois familles de regles, comme la mission les demande :

* ``grammaire``    : structure det/nom/adj/verbe, place fixe, un successeur
                     par position. (L'<< accord >> n'est pas representable :
                     les 312 mots n'ont ni pluriel ni forme verbale flechie ;
                     c'est la POSITION et le style qui portent la regle. Dit
                     ici plutot que pretendu.)
* ``logique``      : paires question -> reponse exactes (<< deux et deux >> ->
                     << quatre >>), une table, pas une statistique.
* ``style``        : la personnalite, c'est-a-dire un successeur systematique
                     par type de phrase (queue de chaine differente par type).

Le corpus est une liste de chaines de 14 a 18 tokens : la tete identifie la
famille (son premier mot est unique), la queue est commune a un type. Les
fenetres sont prises DANS une chaine, jamais a cheval sur deux : un corpus de
regles ne doit pas apprendre des transitions que personne n'a ecrites.

Usage :

    python s14_regles.py --vocab 312 --out data/lab/s14
    python s14_regles.py --vocab 1000 --out data/lab/s14

Sorties : ``corpus_v<V>.txt``, ``professeur_v<V>.json`` (format boite noire de
S9 : ids/steps/entropie, probabilites BRUTES, loi L1), ``materiau_v<V>.json``.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lab_common import LAB, read_json, write_json  # noqa: E402

SEQ = 8
TOP_K = 8  # une regle est quasi one-hot : 8 suffit, et le fichier reste petit
OUT = LAB / "s14"

# ---------------------------------------------------------------------------
# Le vocabulaire, classe par classe. Une seule source : data/lab/vocab.json.
# ---------------------------------------------------------------------------
MASC = [
    "ami", "arbre", "ballon", "boulanger", "canard", "chat", "cheval", "chien",
    "enfant", "facteur", "frère", "garçon", "gâteau", "homme", "jardin", "lapin",
    "livre", "loup", "médecin", "oiseau", "ours", "pain", "père", "poisson",
    "renard", "singe", "soleil", "vent", "vélo", "village",
]
FEM = [
    "chaise", "chambre", "femme", "fenêtre", "fille", "fleur", "forêt",
    "grenouille", "lune", "maison", "maîtresse", "mer", "montagne", "mère",
    "neige", "pluie", "pomme", "poule", "porte", "rivière", "route", "souris",
    "sœur", "table", "vache", "ville", "voisine", "voiture", "école", "étoile",
]
VERBES = [
    "arrive", "attend", "brille", "compte", "coule", "court", "crie", "dessine",
    "dort", "ferme", "lit", "mange", "nage", "parle", "part", "pousse",
    "regarde", "reste", "rit", "saute", "s'ouvre", "tombe", "tourne",
    "travaille", "vole", "écrit", "écoute",
]
ADJS = [
    "beau", "blanc", "bon", "calme", "chaud", "curieux", "doux", "fatigué",
    "fort", "froid", "gentil", "grand", "heureux", "inquiet", "jeune", "joli",
    "lent", "lourd", "léger", "méchant", "petit", "propre", "rapide", "sale",
    "triste", "vert", "vide", "vieux",
]
ADVS = [
    "assez.", "aussi.", "beaucoup.", "bien.", "encore.", "ensemble.", "hier.",
    "ici.", "jamais.", "lentement.", "maintenant.", "mal.", "peu.", "presque.",
    "souvent.", "toujours.", "trop.", "vite.",
]
DETS = ["le", "la", "les", "un", "une", "ce", "cette", "mon", "ma", "son", "sa"]
NOMBRES = [
    "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
    "onze", "douze", "treize", "quatorze", "quinze", "seize", "vingt", "trente",
    "cent", "mille",
]
QUESTIONS = ["pourquoi", "comment", "quand", "où", "combien", "qui", "quel", "quelle"]

# La personnalite : une queue par TYPE de phrase, identique pour toutes les
# familles du meme type. C'est une regle de style, pas un hasard : la vie peut
# l'effacer, et c'est justement ce que I3 mesure.
QUEUES = {
    "grammaire": ["calme.", "et", "content.", "toujours.", "bien.", "ensemble."],
    "logique": ["content.", "et", "bien.", "toujours.", "calme.", "ensemble."],
    "style": ["bien.", "et", "calme.", "toujours.", "content.", "ensemble."],
    "remplissage": ["toujours.", "et", "bien.", "ensemble.", "calme.", "content."],
}

# La table logique, ecrite a la main : ce sont des paires, pas des comptages.
TABLES = [
    (("deux", "deux"), "quatre"),
    (("deux", "trois"), "cinq"),
    (("trois", "trois"), "six"),
    (("un", "un"), "deux"),
    (("cinq", "cinq"), "dix"),
    (("trois", "quatre"), "sept"),
    (("quatre", "quatre"), "huit"),
    (("sept", "trois"), "dix"),
    (("six", "quatre"), "dix"),
    (("deux", "quatre"), "six"),
    (("huit", "deux"), "dix"),
    (("neuf", "neuf"), "dix"),
]


def _stoi(vocab: list[str]) -> dict[str, int]:
    return {mot: i for i, mot in enumerate(vocab)}


def _vocabulaire(taille: int) -> list[str]:
    """Le vocabulaire de base, etendu par des mots synthetiques au-dela de 312.

    L'extension sert K2 (la courbe de scalabilite) : meme grammaire, plus de
    vocabulaire et plus de regles. Elle est GENERE deterministiquement, donc un
    meme ``--vocab`` redonne le meme corpus et le meme professeur.
    """
    base = list(read_json(LAB / "vocab.json")["vocab"])
    if taille <= len(base):
        return base
    vocab = list(base)
    concept = 0
    while len(vocab) < int(taille):
        stem = "m%04d" % concept
        for mot in (stem, stem + "."):
            if len(vocab) < int(taille):
                vocab.append(mot)
        concept += 1
    return vocab


def _familles(vocab: list[str]) -> list[dict]:
    """Les chaines du corpus, dans l'ordre : tete identifiante + queue de type."""
    stoi = _stoi(vocab)
    n_mots = len(vocab)
    scale = max(1.0, n_mots / 312.0)

    def present(mot: str) -> bool:
        return mot in stoi

    familles: list[dict] = []
    masc = [m for m in MASC if present(m)]
    fem = [f for f in FEM if present(f)]
    verbes = [v for v in VERBES if present(v)]
    adjs = [a for a in ADJS if present(a)]
    advs = [a for a in ADVS if present(a)]
    dets = [d for d in DETS if present(d)]

    # -- grammaire : [nom, adj, verbe, vers, det, nom2, adj2, et] + queue -----
    n_gram = max(6, int(round(12 * scale)))
    for k in range(n_gram):
        nom = masc[k % len(masc)] if k % 2 == 0 else fem[k % len(fem)]
        nom2 = fem[(k * 3) % len(fem)] if k % 2 == 0 else masc[(k * 3) % len(masc)]
        det = dets[k % len(dets)]
        tete = [
            nom, adjs[k % len(adjs)], verbes[k % len(verbes)], "vers",
            det, nom2, adjs[(k * 2) % len(adjs)], "et",
        ]
        familles.append({"id": "g%02d" % k, "type": "grammaire", "tokens": tete + QUEUES["grammaire"]})

    # -- logique : la table, une chaine par paire ---------------------------
    for k, ((n1, n2), res) in enumerate(TABLES):
        if not (present(n1) and present(n2) and present(res)):
            continue
        tete = [n1, "et", n2, res, "content.", "combien", "je", "compte"]
        familles.append({"id": "l%02d" % k, "type": "logique", "tokens": tete + QUEUES["logique"]})

    # -- style : une question, une reponse systematique ---------------------
    n_style = max(4, int(round(4 * scale)))
    for k in range(n_style):
        nom = fem[(k * 5) % len(fem)]
        nom2 = masc[(k * 7) % len(masc)]
        tete = [
            QUESTIONS[k % len(QUESTIONS)], nom, verbes[(k * 2) % len(verbes)],
            advs[k % len(advs)], dets[(k * 3) % len(dets)], nom2, "et",
            adjs[(k * 4) % len(adjs)],
        ]
        familles.append({"id": "s%02d" % k, "type": "style", "tokens": tete + QUEUES["style"]})

    # -- remplissage : couvrir tout le vocabulaire (>= 250 classes actives) --
    # Un corpus de regles qui n'emploie que 80 mots ne prouve rien sur un
    # vocabulaire de 312 : la barriere exige un vocabulaire rempli, et c'est
    # legitime. Ces chaines sont des regles comme les autres (un successeur par
    # position) ; elles servent a ce qu'aucun mot ne soit un inconnu.
    utilise = {t for f in familles for t in f["tokens"]}
    reste_masc = [m for m in masc if m not in utilise]
    reste_fem = [f for f in fem if f not in utilise]
    reste_verbes = [v for v in verbes if v not in utilise]
    reste_adjs = [a for a in adjs if a not in utilise]
    reste_advs = [a for a in advs if a not in utilise]
    reste_dets = [d for d in dets if d not in utilise]
    k = 0
    while reste_masc or reste_fem or reste_verbes or reste_adjs:
        nom = (reste_masc or reste_fem).pop(0)
        nom2 = (reste_fem or reste_masc).pop(0)
        verbe = (reste_verbes or [verbes[k % len(verbes)]]).pop(0)
        adj = (reste_adjs or [adjs[k % len(adjs)]]).pop(0)
        adv = (reste_advs or [advs[k % len(advs)]]).pop(0)
        det = (reste_dets or [dets[k % len(dets)]]).pop(0)
        tete = [nom, adj, verbe, "vers", det, nom2, adv, "et"]
        familles.append(
            {"id": "r%02d" % k, "type": "remplissage", "tokens": tete + QUEUES["remplissage"]}
        )
        k += 1
        if k > 4 * len(vocab):  # garde-fou : ne jamais boucler
            break

    # -- vocabulaire synthetique : un concept = un nom + un verbe ------------
    if n_mots > 312:
        concept = 0
        start = len(familles)
        while concept < (n_mots - 312) // 2:
            nom = "m%04d" % concept
            nom2 = "m%04d" % (concept + 1)
            verbe = "m%04d" % concept
            if not (present(nom) and present(verbe)):
                concept += 1
                continue
            tete = [nom, "et", nom2, verbe, "content.", "je", "compte", "bien."]
            familles.append(
                {
                    "id": "x%04d" % (start + concept),
                    "type": "logique",
                    "tokens": tete + QUEUES["logique"],
                }
            )
            concept += 2
    return familles


def construire(taille_vocab: int = 312, repetitions: int = 1,
               extra: list[dict] | None = None) -> dict:
    """Le corpus + le professeur, sans aucune dependance a un modele.

    Le professeur est la copie exacte du corpus : pour chaque prefixe observe,
    la distribution des successeurs REELLEMENT attestes (masse 1,0). La ou le
    corpus est ambigu (deux successeurs pour le meme prefixe), le professeur
    l'est aussi : on ne pretend pas qu'une regle existe quand le materiau n'en
    porte pas.
    """
    vocab = _vocabulaire(taille_vocab)
    stoi = _stoi(vocab)
    familles = _familles(vocab)
    # ``extra`` : une famille PLANTEE (calibration du microscope). Elle entre par
    # la meme porte que les autres -- vocabulaire verifie, fenetres, professeur --
    # sinon elle ne serait pas une famille du corpus, seulement une intention.
    if extra:
        familles = familles + [dict(f) for f in extra]
    for f in familles:
        manquants = [t for t in f["tokens"] if t not in stoi]
        if manquants:
            raise SystemExit("famille %s : mots hors vocabulaire %s" % (f["id"], manquants[:4]))

    lignes = [f["tokens"] for f in familles for _ in range(max(1, int(repetitions)))]
    # Successeurs attestes par prefixe (longueur 1..SEQ), sur tout le corpus.
    succ: dict[tuple, Counter] = defaultdict(Counter)
    for tokens in lignes:
        for i in range(len(tokens) - 1):
            for longueur in range(1, SEQ + 1):
                debut = i + 1 - longueur
                if debut < 0:
                    continue
                succ[tuple(tokens[debut : i + 1])][tokens[i + 1]] += 1

    # Le partage train/val est par FAMILLE : une regle de validation n'est pas
    # vue a l'entrainement. C'est la seule facon de distinguer << recopier >>
    # de << generaliser >>.
    ids_familles = [f["id"] for f in familles]
    val_familles = {fid for k, fid in enumerate(ids_familles) if k % 4 == 3}
    fenetres = []
    contextes = []  # (prefixe, successeur) pour la mesure et pour les regles
    for f in familles:
        tokens = f["tokens"]
        split = "val" if f["id"] in val_familles else "train"
        for debut in range(0, len(tokens) - SEQ):
            ids = [stoi[t] for t in tokens[debut : debut + SEQ]]
            steps = []
            entropies = []
            for i in range(SEQ):
                prefixe = tuple(tokens[debut : debut + i + 1])
                compte = succ.get(prefixe) or Counter()
                if not compte:
                    # Derniere position d'une chaine : le corpus s'arrete, le
                    # professeur se tait (aucun successeur invente).
                    compte = Counter({tokens[debut + i]: 1})
                total = float(sum(compte.values()))
                paires = sorted(compte.items(), key=lambda kv: -kv[1])[:TOP_K]
                steps.append([[stoi[t], round(v / total, 6)] for t, v in paires])
                entropies.append(round(-sum((v / total) * __import__("math").log(v / total) for _, v in paires), 4))
                contextes.append(
                    {
                        "famille": f["id"],
                        "type": f["type"],
                        "split": split,
                        "prefixe": list(prefixe),
                        "consequent": tokens[debut + i + 1] if debut + i + 1 < len(tokens) else None,
                        "p_consequent": round(compte.get(tokens[debut + i + 1], 0) / total, 6),
                        "unique": len(compte) == 1,
                    }
                )
            fenetres.append(
                {
                    "ids": ids,
                    "split": split,
                    "famille": f["id"],
                    "type": f["type"],
                    "steps": steps,
                    "entropie": entropies,
                    "masse_couverte": [1.0] * SEQ,
                }
            )

    # -- les chiffres du materiau (avant tout entrainement) ------------------
    pas = [e for f in fenetres for e in f["entropie"]]
    uniques = [c for c in contextes if c["unique"]]
    plafond_val = [
        c["p_consequent"] for c in contextes if c["split"] == "val" and c["consequent"]
    ]
    mesures = {
        "vocabulaire": len(vocab),
        "familles": len(familles),
        "familles_val": len(val_familles),
        "lignes": len(lignes),
        "fenetres": len(fenetres),
        "classes_actives": len({t for toks in lignes for t in toks}),
        "contexte_total": len(contextes),
        "contexte_unique": len(uniques),
        "taux_unique": round(len(uniques) / max(1, len(contextes)), 4),
        "entropie_professeur": round(sum(pas) / max(1, len(pas)), 4),
        "masse_couverte": 1.0,
        "plafond_ambiguite_val": round(sum(plafond_val) / max(1, len(plafond_val)), 4),
        "regles": [
            {"antecedent": c["prefixe"], "consequent": c["consequent"], "type": c["type"]}
            for c in uniques
            if c["consequent"] and c["split"] == "train"
        ],
    }
    return {"vocab": vocab, "familles": familles, "lignes": lignes, "fenetres": fenetres,
            "mesures": mesures, "contextes": contextes}


def ecrire(resultat: dict, dossier: Path, taille: int) -> dict:
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    vocab = resultat["vocab"]
    corpus = dossier / ("corpus_v%d.txt" % taille)
    corpus.write_text("\n".join(" ".join(t) for t in resultat["lignes"]) + "\n", encoding="utf-8")
    payload = {
        "modele": "professeur de regles parfait (v%d)" % taille,
        "role": "professeur synthetique deterministe : regles explicites du corpus",
        "canal": "fichier de reponses : top-k + entropie, aucun poids",
        "vocab": len(vocab),
        "seq_len": SEQ,
        "k": TOP_K,
        "regles_explicites": len(resultat["mesures"]["regles"]),
        "fenetres_train": sum(1 for f in resultat["fenetres"] if f["split"] == "train"),
        "fenetres_val": sum(1 for f in resultat["fenetres"] if f["split"] == "val"),
        "fenetres": resultat["fenetres"],
    }
    chemin = dossier / ("professeur_v%d.json" % taille)
    write_json(chemin, payload)
    (dossier / ("vocab_v%d.json" % taille)).write_text(
        __import__("json").dumps(vocab, ensure_ascii=False), encoding="utf-8"
    )
    return {"corpus": str(corpus), "professeur": str(chemin), "mesures": resultat["mesures"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="S14 P1 : corpus de regles + professeur parfait")
    parser.add_argument("--vocab", type=int, default=312)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args()

    resultat = construire(args.vocab, args.repetitions)
    ecrit = ecrire(resultat, Path(args.out), args.vocab)
    m = ecrit["mesures"]
    print(
        "v%-5d %4d familles  %5d fenetres  %3d classes  H=%.3f  uniques %.1f %%  plafond val %.3f"
        % (
            m["vocabulaire"], m["familles"], m["fenetres"], m["classes_actives"],
            m["entropie_professeur"], 100.0 * m["taux_unique"], m["plafond_ambiguite_val"],
        )
    )
    print("  corpus      : %s" % ecrit["corpus"])
    print("  professeur  : %s" % ecrit["professeur"])
    print("  regles      : %d (antecedent -> consequent, contexte unique)" % len(m["regles"]))


if __name__ == "__main__":
    main()
