#!/usr/bin/env python3
"""S15 P1 -- LE CORPUS CONVERSATIONNEL DETERMINISTE (et sa barriere).

S14 a prouve le TRADUCTEUR (barriere, chirurgie, injection gagnante) ; il restait
le SAVOIR A TRANSMETTRE. Ce module fabrique ce savoir sous la forme qui rend la
mesure possible : des CONVERSATIONS ou chaque question n'a qu'UNE reponse.

Trois couches, toutes deterministes (une question, une reponse exacte) :

* ``salutation`` : les formules d'ouverture et ce qu'elles appellent
  (« bonjour » -> « bonjour ca va bien », « comment va le chat » -> « le chat est
  calme »). Une formule n'est pas un hasard : elle a UN successeur.
* ``logique``    : les paires question -> reponse de S14 (le curriculum y avait
  mesure 90,8 % sur sa cible), remises en conversation : « trois pomme. une part.
  combien ? » -> « deux ». Le nombre doit etre lu 5 tokens en arriere.
* ``enchaine``   : la conversation continue. « ou est le chat ? » -> « sous la
  table. » puis « et il dort ou ? » -> « sous la table. » : la deuxieme reponse
  n'est pas dans la question, elle est dans le tour precedent. C'est la que la
  memoire 8/8 devient UTILE au lieu d'absente.

Deux familles d'``enchaine`` portent le meme gabarit avec des reponses
differentes (« le pere part quand ? » -> « demain. », « la mere part quand ? » ->
« maintenant. ») : la queue de la question est identique, seule la memoire de la
fenetre peut trancher. Sans elle, le plafond bigramme est ecrit noir sur blanc.

LE MATERIAU EST JUGE AVANT TOUTE DEPENSE (C2/C3) :

* ``plafond_question`` = 1,0 exige (chaque question a exactement une reponse
  legitime) -- sinon le corpus est REFUSE par la barriere ;
* les quatre portes du professeur synthetique de S14 (masse, H, CE, couverture) ;
* les plafonds publies : ``plafond_fenetre`` (ce qu'une fenetre de 8 tokens peut
  atteindre) et ``plafond_bigramme`` (ce qu'un comptage de deux mots atteindrait).
  Le second est le chiffre qui condamne la voie rapide, et il est connu AVANT.

VOCABULAIRE : les 312 mots de ``data/lab/vocab.json`` + les quatre mots que la
mission nomme et que le vocabulaire n'avait pas (``bonjour``, ``salut``, ``ca``,
``va``) = 316. Ce n'est pas un palier de scalabilite (S14 a mesure que les
paliers v1000/v5000 n'apportaient rien au-dela des ancrages uniques) : c'est le
materiau lexical MINIMUM de la couche salutation demandee. ``vocab.json`` n'est
pas modifie : le vocabulaire S15 vit dans ``data/lab/s15/vocab_v316.json``.

Usage :

    python s15_corpus.py                       # construit + juge + ecrit
    python s15_corpus.py --chat "bonjour"       # le test final (T4)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import torch

from lab_common import LAB, read_json, write_json  # noqa: E402

SEQ = 8
CTX_MAX = 7          # ce que la fenetre de 8 tokens peut porter avant la reponse
TOP_K = 8
OUT = LAB / "s15"

# Les quatre mots de la mission absents des 312. Ajoutes APRES les 312 existants :
# aucun identifiant ne bouge, le vocabulaire de base reste intact.
EXTRA = ("bonjour", "salut", "ça", "va")


# ---------------------------------------------------------------------------
# Les echanges : une question (sans le « ? »), une reponse exacte
# ---------------------------------------------------------------------------
def _e(ident: str, typ: str, question, reponse) -> dict:
    return {"id": ident, "type": typ, "question": list(question), "reponse": list(reponse)}


EXCHANGES = [
    # -- couche 1 : salutations -------------------------------------------
    _e("s1", "salutation", ["bonjour"], ["bonjour", "ça", "va", "bien."]),
    _e("s2", "salutation", ["salut"], ["salut", "comment", "va", "le", "chat."]),
    _e("s3", "salutation", ["ça", "va"], ["ça", "va", "bien."]),
    _e("s4", "salutation", ["comment", "va", "le", "chat"], ["le", "chat", "est", "calme."]),
    _e("s5", "salutation", ["comment", "va", "tu"], ["je", "suis", "bien."]),
    _e("s6", "salutation", ["qui", "est", "là."], ["je", "suis", "ici."]),

    # -- couche 2 : logique (les paires de S14, en conversation) -----------
    _e("b1", "logique", ["deux", "pomme.", "une", "part.", "combien"], ["une"]),
    _e("b2", "logique", ["trois", "pomme.", "une", "part.", "combien"], ["deux"]),
    _e("b3", "logique", ["quatre", "pomme.", "une", "part.", "combien"], ["trois"]),
    _e("b4", "logique", ["cinq", "pomme.", "une", "part.", "combien"], ["quatre"]),
    _e("b5", "logique", ["six", "pomme.", "une", "part.", "combien"], ["cinq"]),
    _e("b6", "logique", ["sept", "pomme.", "une", "part.", "combien"], ["six"]),
    _e("b7", "logique", ["huit", "pomme.", "une", "part.", "combien"], ["sept"]),
    _e("b8", "logique", ["neuf", "pomme.", "une", "part.", "combien"], ["huit"]),
    _e("b9", "logique", ["dix", "pomme.", "une", "part.", "combien"], ["neuf"]),
    _e("b10", "logique", ["deux", "et", "deux"], ["quatre"]),
    _e("b11", "logique", ["trois", "et", "trois"], ["six"]),
    _e("b12", "logique", ["quatre", "et", "quatre"], ["huit"]),
    _e("b13", "logique", ["cinq", "et", "cinq"], ["dix"]),
    _e("b14", "logique", ["deux", "et", "trois"], ["cinq"]),
    _e("b15", "logique", ["trois", "et", "quatre"], ["sept"]),

    # -- couche 3a : le gabarit a queue identique (la memoire tranche) ------
    _e("q1", "enchaine", ["le", "père", "part", "quand"], ["demain."]),
    _e("q2", "enchaine", ["le", "père", "arrive", "quand"], ["maintenant."]),
    _e("q3", "enchaine", ["la", "mère", "part", "quand"], ["maintenant."]),
    _e("q4", "enchaine", ["la", "mère", "arrive", "quand"], ["demain."]),
    _e("q5", "enchaine", ["le", "chat", "part", "quand"], ["jamais."]),
    _e("q6", "enchaine", ["le", "chat", "arrive", "quand"], ["maintenant."]),
    _e("q7", "enchaine", ["la", "fille", "part", "quand"], ["hier."]),
    _e("q8", "enchaine", ["la", "fille", "arrive", "quand"], ["demain."]),

    # -- couche 3b : la conversation continuee -----------------------------
    _e("c1", "enchaine", ["où", "est", "le", "chat"], ["sous", "la", "table."]),
    _e("c2", "enchaine", ["et", "il", "dort", "où"], ["sous", "la", "table."]),
    _e("c3", "enchaine", ["qui", "dort", "sous", "la", "table."], ["le", "chat."]),
    _e("c4", "enchaine", ["où", "est", "le", "chien"], ["dans", "le", "jardin."]),
    _e("c5", "enchaine", ["et", "il", "court", "où"], ["dans", "le", "jardin."]),
    _e("c6", "enchaine", ["qui", "court", "dans", "le", "jardin."], ["le", "chien."]),
    _e("c7", "enchaine", ["où", "est", "la", "fille"], ["dans", "la", "chambre."]),
    _e("c8", "enchaine", ["la", "fille", "lit", "où"], ["dans", "la", "chambre."]),
    _e("c9", "enchaine", ["qui", "lit", "dans", "la", "chambre."], ["la", "fille."]),
    _e("c10", "enchaine", ["où", "est", "le", "garçon"], ["dans", "le", "village."]),
    _e("c11", "enchaine", ["et", "il", "mange", "où"], ["dans", "le", "village."]),
    _e("c12", "enchaine", ["qui", "mange", "dans", "le", "village."], ["le", "garçon."]),
]

# Les conversations : une famille = un tour de parole continu. Le partage
# train/val est PAR FAMILLE (comme S14) : une famille de validation n'est vue
# par aucun pas. Les questions d'une famille de validation sont donc des
# questions JAMAIS posees au cerveau -- c'est la mesure de generalisation.
FAMILLES = [
    ("f01", ["s1", "s2", "s3"]),
    ("f02", ["s4", "s5", "s6"]),
    ("f03", ["q1", "q2", "q3"]),
    ("f04", ["q4", "q5", "q6", "q7"]),          # val
    ("f05", ["q8"]),
    ("f06", ["b1", "b2", "b3"]),
    ("f07", ["b4", "b5", "b6"]),
    ("f08", ["b7", "b8", "b9", "b10"]),         # val
    ("f09", ["b11", "b12", "b13"]),
    ("f10", ["b14", "b15"]),
    ("f11", ["c1", "c2", "c3"]),
    ("f12", ["c4", "c5", "c6", "c7", "c8", "c9"]),  # val
    ("f13", ["c10", "c11", "c12"]),
]


def vocabulaire() -> list[str]:
    """312 mots de base + les quatre mots de la mission (316 au total)."""
    base = list(read_json(LAB / "vocab.json")["vocab"])
    return base + [mot for mot in EXTRA if mot not in base]


def _succ(lignes: list[list[str]], stoi: dict[str, int]) -> dict[tuple, Counter]:
    """Successeurs attestes par prefixe (longueur 1..SEQ), sur tout le corpus."""
    succ: dict[tuple, Counter] = defaultdict(Counter)
    for tokens in lignes:
        for i in range(len(tokens) - 1):
            for longueur in range(1, SEQ + 1):
                debut = i + 1 - longueur
                if debut < 0:
                    continue
                succ[tuple(tokens[debut : i + 1])][tokens[i + 1]] += 1
    return succ


def construire() -> dict:
    """Le corpus + le professeur + les paires + les plafonds, sans aucun modele."""
    vocab = vocabulaire()
    stoi = {mot: i for i, mot in enumerate(vocab)}
    par_id = {e["id"]: e for e in EXCHANGES}

    familles = []
    for fid, ids in FAMILLES:
        echanges = [par_id[i] for i in ids]
        tokens: list[str] = []
        bornes = []  # (debut_question, debut_reponse, echange)
        for e in echanges:
            debut_q = len(tokens)
            tokens.extend(e["question"])
            tokens.append("?")
            debut_r = len(tokens)
            tokens.extend(e["reponse"])
            bornes.append({"debut_question": debut_q, "debut_reponse": debut_r, "echange": e})
        familles.append(
            {"id": fid, "type": echanges[0]["type"], "tokens": tokens, "bornes": bornes,
             "exchanges": ids}
        )

    # Aucun mot hors vocabulaire : le corpus ne peut pas contenir un inconnu.
    for f in familles:
        manquants = [t for t in f["tokens"] if t not in stoi]
        if manquants:
            raise SystemExit("famille %s : mots hors vocabulaire %s" % (f["id"], manquants[:4]))

    lignes = [f["tokens"] for f in familles]
    succ = _succ(lignes, stoi)

    ids_familles = [f["id"] for f in familles]
    val_familles = {fid for k, fid in enumerate(ids_familles) if k % 4 == 3}

    fenetres = []
    contextes = []
    for f in familles:
        tokens = f["tokens"]
        split = "val" if f["id"] in val_familles else "train"
        for debut in range(0, len(tokens) - SEQ):
            ids = [stoi[t] for t in tokens[debut : debut + SEQ]]
            steps, entropies = [], []
            for i in range(SEQ):
                prefixe = tuple(tokens[debut : debut + i + 1])
                compte = succ.get(prefixe) or Counter()
                if not compte:
                    compte = Counter({tokens[debut + i]: 1})
                total = float(sum(compte.values()))
                paires = sorted(compte.items(), key=lambda kv: -kv[1])[:TOP_K]
                steps.append([[stoi[t], round(v / total, 6)] for t, v in paires])
                entropies.append(
                    round(-sum((v / total) * math.log(v / total) for _, v in paires), 4)
                )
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

    # -- les paires question -> reponse (la mesure de S15) ------------------
    paires = []
    for f in familles:
        tokens = f["tokens"]
        split = "val" if f["id"] in val_familles else "train"
        for borne in f["bornes"]:
            e = borne["echange"]
            fin_question = borne["debut_reponse"] - 1  # l'indice du « ? »
            contexte = tokens[max(0, borne["debut_reponse"] - CTX_MAX) : borne["debut_reponse"]]
            paires.append(
                {
                    "id": e["id"],
                    "type": e["type"],
                    "famille": f["id"],
                    "split": split,
                    "question": tokens[borne["debut_question"] : fin_question + 1],
                    "contexte": contexte,
                    "reponse": list(e["reponse"]),
                    "question_texte": " ".join(tokens[borne["debut_question"] : fin_question + 1]),
                    "reponse_texte": " ".join(e["reponse"]),
                }
            )
    for p in paires:
        p["ids_contexte"] = [stoi[t] for t in p["contexte"]]
        p["ids_reponse"] = [stoi[t] for t in p["reponse"]]
        p["ids_question"] = [stoi[t] for t in p["question"]]

    # -- les plafonds, calcules AVANT tout entrainement ---------------------
    def _plafond(cle):
        """Part des paires ou cette cle de contexte ne mene qu'a une reponse."""
        table: dict[tuple, set] = defaultdict(set)
        for p in paires:
            table[cle(p)].add(tuple(p["reponse"]))
        uniques = sum(1 for p in paires if len(table[cle(p)]) == 1)
        return round(uniques / max(1, len(paires)), 4), {tuple(k): len(v) for k, v in table.items()}

    plafond_question, _ = _plafond(lambda p: tuple(p["question"]))
    plafond_fenetre, _ = _plafond(lambda p: tuple(p["contexte"]))
    plafond_bigramme, _ = _plafond(lambda p: tuple(p["contexte"][-2:]))

    pas = [e for f in fenetres for e in f["entropie"]]
    uniques = [c for c in contextes if c["unique"]]
    plafond_val = [c["p_consequent"] for c in contextes if c["split"] == "val" and c["consequent"]]
    mesures = {
        "vocabulaire": len(vocab),
        "mots_ajoutes": list(EXTRA),
        "familles": len(familles),
        "familles_val": len(val_familles),
        "echanges": len(EXCHANGES),
        "paires": len(paires),
        "paires_val": sum(1 for p in paires if p["split"] == "val"),
        "paires_train": sum(1 for p in paires if p["split"] == "train"),
        "fenetres": len(fenetres),
        "classes_actives": len({t for toks in lignes for t in toks}),
        "tokens": sum(len(t) for t in lignes),
        "contexte_total": len(contextes),
        "contexte_unique": len(uniques),
        "taux_unique": round(len(uniques) / max(1, len(contextes)), 4),
        "entropie_professeur": round(sum(pas) / max(1, len(pas)), 4),
        "masse_couverte": 1.0,
        "plafond_ambiguite_val": round(sum(plafond_val) / max(1, len(plafond_val)), 4),
        # -- les trois plafonds du materiau conversationnel ----------------
        "plafond_question": plafond_question,
        "plafond_fenetre": plafond_fenetre,
        "plafond_bigramme": plafond_bigramme,
        "longueur_question_max": max(len(p["question"]) for p in paires),
        "longueur_contexte_max": max(len(p["contexte"]) for p in paires),
        "types": dict(Counter(e["type"] for e in EXCHANGES)),
        "regles": [
            {"antecedent": c["prefixe"], "consequent": c["consequent"], "type": c["type"]}
            for c in uniques
            if c["consequent"] and c["split"] == "train"
        ],
    }
    return {"vocab": vocab, "familles": familles, "lignes": lignes, "fenetres": fenetres,
            "paires": paires, "mesures": mesures, "contextes": contextes}


def ecrire(resultat: dict, dossier: Path) -> dict:
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    vocab = resultat["vocab"]
    taille = len(vocab)
    corpus = dossier / ("corpus_v%d.txt" % taille)
    corpus.write_text("\n".join(" ".join(t) for t in resultat["lignes"]) + "\n", encoding="utf-8")
    payload = {
        "modele": "professeur conversationnel deterministe (v%d)" % taille,
        "role": "professeur synthetique : chaque question a exactement une reponse",
        "canal": "fichier de reponses : top-k + entropie, aucun poids",
        "vocab": taille,
        "seq_len": SEQ,
        "k": TOP_K,
        "fenetres_train": sum(1 for f in resultat["fenetres"] if f["split"] == "train"),
        "fenetres_val": sum(1 for f in resultat["fenetres"] if f["split"] == "val"),
        "fenetres": resultat["fenetres"],
    }
    professeur = dossier / ("professeur_v%d.json" % taille)
    write_json(professeur, payload)
    (dossier / ("vocab_v%d.json" % taille)).write_text(
        json.dumps(vocab, ensure_ascii=False), encoding="utf-8"
    )
    write_json(dossier / ("paires_v%d.json" % taille), resultat["paires"])
    write_json(dossier / ("materiau_v%d.json" % taille), resultat["mesures"])
    return {"corpus": str(corpus), "professeur": str(professeur),
            "paires": str(dossier / ("paires_v%d.json" % taille)),
            "mesures": str(dossier / ("materiau_v%d.json" % taille))}


def charger_paires(chemin=None) -> list[dict]:
    chemin = Path(chemin) if chemin else OUT / "paires_v316.json"
    return read_json(chemin)


# ---------------------------------------------------------------------------
# C2 : la porte S15 -- chaque question a EXACTEMENT une reponse legitime
# ---------------------------------------------------------------------------
def verdict_questions(paires: list[dict]) -> dict:
    """Le critere neuf de S15, mesure sur le materiau, pas sur une intention."""
    table: dict[tuple, set] = defaultdict(set)
    for p in paires:
        table[tuple(p["question"])].add(tuple(p["reponse"]))
    ambigues = {
        " ".join(k): sorted(" ".join(v) for v in vals)
        for k, vals in table.items()
        if len(vals) > 1
    }
    vides = [p["id"] for p in paires if not p["reponse"]]
    trop_longues = [p["id"] for p in paires if len(p["question"]) > CTX_MAX]
    return {
        "questions_distinctes": len(table),
        "paires": len(paires),
        "ambigues": ambigues,
        "reponses_vides": vides,
        "questions_trop_longues": trop_longues,
        "une_seule_reponse": 1.0 if not ambigues and not vides else 0.0,
        "passe": bool(not ambigues and not vides and not trop_longues),
    }


def barriere(resultat: dict, professeur: Path) -> dict:
    """La porte : le materiau est juge AVANT le premier pas d'entrainement.

    Deux etages, dans cet ordre :

    1. ``verdict_questions`` -- chaque question a une seule reponse, aucune
       reponse vide, aucune question plus longue que la fenetre (sinon l'evidence
       necessaire ne tient pas dans les 8 tokens que le cerveau lira) ;
    2. ``barriere_professeur`` de S10/S14 -- le professeur dense est PLEIN, BAS,
       EXACT et COUVRANT.

    Une porte fermee leve ``SystemExit`` : le corpus refuse ne va pas au
    traducteur, il ne peut pas y aller par distraction.
    """
    from verificateur_materiau import barriere_professeur, mesurer_professeur

    questions = verdict_questions(resultat["paires"])
    if not questions["passe"]:
        print("[S15] REFUSE : le materiau n'est pas deterministe")
        if questions["ambigues"]:
            for q, a in list(questions["ambigues"].items())[:5]:
                print("  - %-40s -> %s" % (q, a))
        if questions["questions_trop_longues"]:
            print("  - questions plus longues que %d tokens : %s"
                  % (CTX_MAX, questions["questions_trop_longues"][:6]))
        if questions["reponses_vides"]:
            print("  - reponses vides : %s" % questions["reponses_vides"][:6])
        raise SystemExit("corpus conversationnel refuse : reponse non unique")

    mesures = mesurer_professeur(professeur)
    verdict = barriere_professeur(mesures)
    print("[S15] ACCEPTE : %d questions distinctes, une seule reponse chacune | H %.3f | CE %.3f"
          % (questions["questions_distinctes"], mesures["entropie_professeur"],
             mesures["cross_entropy"]))
    return {"questions": questions, "professeur": mesures, "verdict_professeur": verdict}


# ---------------------------------------------------------------------------
# T3/T4 : mesurer les paires, et parler
# ---------------------------------------------------------------------------
@torch.no_grad()
def mesurer_paires(brain, paires: list[dict], details: bool = True,
                   vocab: list[str] | None = None) -> dict:
    """Top-1 sur la PREMIERE reponse, entropie, et reponse complete exacte.

    Le contexte est la fin de la conversation avant la reponse (au plus 7
    tokens, ce que la fenetre peut porter) : pour « et il dort ou ? » il contient
    le tour precedent, et c'est voulu. La reponse complete est verifiee en
    decodage glouton, pas supposee.
    """
    brain.eval()
    tous, par_type = [], defaultdict(list)
    hs, exacts = [], []
    echecs_detail = []
    for p in paires:
        ctx = p["ids_contexte"]
        _logits, etat, _ = brain(
            torch.tensor([ctx], dtype=torch.long), grow=False, return_state=True
        )
        logits = brain.predict(etat)[0].float()
        probs = torch.softmax(logits, -1)
        bon = int(logits.argmax())
        attendu = p["ids_reponse"]
        ok = bon == attendu[0]
        h = float(-(probs * probs.clamp_min(1e-12).log()).sum())
        tous.append(ok)
        par_type[p["type"]].append(ok)
        hs.append(h)
        # -- la reponse complete, en glouton --------------------------------
        sortie, etat2 = [], etat
        for _ in range(len(attendu)):
            lg = brain.predict(etat2)[0].float()
            tok = int(lg.argmax())
            sortie.append(tok)
            _l, etat2, _ = brain(
                torch.tensor([[tok]], dtype=torch.long), state=etat2, grow=False,
                return_state=True,
            )
        exact = sortie == attendu
        exacts.append(exact)
        if details and (not ok or not exact):
            echecs_detail.append(
                {
                    "id": p["id"],
                    "type": p["type"],
                    "question": p["question_texte"],
                    "attendu": p["reponse_texte"],
                    "predit_tete": (vocab[int(bon)] if vocab and 0 <= int(bon) < len(vocab)
                                    else str(int(bon))),
                    "ok_tete": bool(ok),
                    "ok_complet": bool(exact),
                    "H": round(h, 4),
                }
            )
    return {
        "top1": round(sum(tous) / max(1, len(tous)), 4),
        "exact": round(sum(exacts) / max(1, len(exacts)), 4),
        "H": round(sum(hs) / max(1, len(hs)), 4),
        "n": len(paires),
        "par_type": {k: round(sum(v) / max(1, len(v)), 4) for k, v in par_type.items()},
        "n_par_type": {k: len(v) for k, v in par_type.items()},
        "echecs": echecs_detail[:12],
    }


class CorpusS15:
    """Le vocabulaire S15 avec l'interface que ``chat_vivant.generer`` attend.

    ``encode`` ajoute le « ? » que le corpus attend : chaque message est une
    question, et la reponse du corpus commence apres ce point. Le faire ici (et
    pas dans la page) garde la page generique et rend la convention visible.
    """

    def __init__(self, chemin=None) -> None:
        chemin = Path(chemin) if chemin else OUT / "vocab_v316.json"
        self.vocab = list(json.loads(chemin.read_text(encoding="utf-8")))
        self.stoi = {mot: i for i, mot in enumerate(self.vocab)}
        self.seq_len = SEQ

    @property
    def vocab_size(self) -> int:
        return len(self.vocab)

    def encode(self, texte: str) -> list[int]:
        mots = str(texte).split()
        if not mots:
            return [1]
        if not mots[-1].endswith(("?", ".")):
            mots.append("?")
        return [self.stoi.get(mot, 1) for mot in mots]

    def decode(self, ids) -> str:
        return " ".join(
            self.vocab[int(i)] if 0 <= int(i) < len(self.vocab) else "<unk>" for i in ids
        )


_CORPUS_CHAT = None


def corpus_chat() -> CorpusS15:
    """Le vocabulaire du chat S15, charge une fois (316 symboles)."""
    global _CORPUS_CHAT
    if _CORPUS_CHAT is None:
        _CORPUS_CHAT = CorpusS15()
    return _CORPUS_CHAT


def repondre(message: str, seed: int = 1, histoire=None, max_new: int = 6,
             temperature: float = 0.0) -> dict:
    """Un tour de chat S15 : passe par ``chat_vivant`` (aucune ligne du cerveau)."""
    from chat_vivant import repondre as _repondre

    return _repondre(
        "trad_S15", message, seed=seed, histoire=histoire, max_new=max_new,
        temperature=temperature,
    )


# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="S15 : corpus conversationnel deterministe")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--chat", default="", help="un message a poser au cerveau S15")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--histoire", nargs="*", default=[])
    args = parser.parse_args()

    if args.chat:
        tour = repondre(args.chat, seed=args.seed, histoire=args.histoire or None)
        print("moi  > %s" % tour["message"])
        print("lui  < %s" % tour["reponse"])
        print("H %.2f nats | top3 %s | %s ms"
              % (tour.get("entropie_premier", tour["entropie_moyenne"]),
                 " · ".join("%s(%.2f)" % (t["token"], t["p"]) for t in tour["premier_top3"]),
                 tour["temps"]["t_total_ms"]))
        return

    resultat = construire()
    ecrit = ecrire(resultat, Path(args.out))
    print("[S15] %d familles, %d echanges, %d paires (%d train / %d val), %d fenetres"
          % (resultat["mesures"]["familles"], resultat["mesures"]["echanges"],
             resultat["mesures"]["paires"], resultat["mesures"]["paires_train"],
             resultat["mesures"]["paires_val"], resultat["mesures"]["fenetres"]))
    print("      classes actives %d / %d | H professeur %.3f | contextes uniques %.1f %%"
          % (resultat["mesures"]["classes_actives"], resultat["mesures"]["vocabulaire"],
             resultat["mesures"]["entropie_professeur"], 100 * resultat["mesures"]["taux_unique"]))
    print("      PLAFONDS : question %.3f | fenetre %.3f | bigramme %.3f (connus AVANT)"
          % (resultat["mesures"]["plafond_question"], resultat["mesures"]["plafond_fenetre"],
             resultat["mesures"]["plafond_bigramme"]))
    barriere(resultat, Path(ecrit["professeur"]))
    print("  corpus     : %s" % ecrit["corpus"])
    print("  professeur : %s" % ecrit["professeur"])
    print("  paires     : %s" % ecrit["paires"])


if __name__ == "__main__":
    main()
