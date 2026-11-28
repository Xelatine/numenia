#!/usr/bin/env python3
"""S23 phase 1 -- LE CORPUS Q&R : la matiere premiere du correspondant.

S22 a livre un cerveau qui transcrit la CONTINUATION. S23 change la tache, pas
le modele : une question n'est plus un prefixe a continuer, c'est un CONTEXTE
ETIQUETE dont la suite est une REPONSE. Ce module fabrique la matiere de cette
tache, et rien d'autre.

LE MONDE (pourquoi il change de forme)
--------------------------------------
Les lignes de S18 repetaient la meme question avec douze lieux differents
(« ou est le chat ? » y avait douze reponses) : c'est un flux a continuer, pas
un monde a interroger. Une question Q&R doit avoir UNE reponse (loi du materiau,
S15 : `plafond_question` = 1,0). Le monde S23 est donc une fonction :
chaque entite a UN lieu, UN verbe, UN temps, et la table est construite pour
qu'aucune question ne soit ambigue.

ZONES (la structure trois zones, portee sur le dialogue)
--------------------------------------------------------
    A-qr   la question canonique d'un fait du monde ; sa reponse est au corpus
    B-qr   la MEME question posee autrement (reformulation jamais vue) ou
           l'arithmetique enoncee autrement -- la ou une table de questions ne
           peut pas repondre et ou une regle le peut
    refus  la question porte un mot hors couverture (« licorne », « dragon ») :
           la region est muette et le cerveau doit dire « je ne sais pas »

Le partage vue/tenue se fait par ENTITE (k % 5 == 4) et par somme
((a*9+b) % 5 == 4) : une entite tenue n'est ni dans la table de copie ni dans
les fenetres du receveur. Elle sert a mesurer le REFUS HONNETE (savoir absent),
pas la recitation.

CE QUI EST ECRIT
----------------
    data/lab/s23/vocab_v319.json   vocabulaire NEUF et fige (316 + [Q] [R] sais)
    data/lab/s23/monde.json        la table du monde (entites vues / tenues)
    data/lab/s23/paires.json       toutes les paires, avec zone et partage
    data/lab/s23/professeur_qr.json  les fenetres [Q]...[R]... et leurs steps

Les anciens vocabulaires ne sont jamais modifies : `vocab.json` et
`vocab_v316.json` restent intacts (loi 1 : on n'etend pas un fichier existant
sous les pieds d'un cerveau deja entraine).

    python scripts/lab/s23_corpus.py
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                     # noqa: E402
import s18_echelle as E                               # noqa: E402
import s15_corpus as S15                              # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S23.mkdir(parents=True, exist_ok=True)

SEQ = 12
TOP_K = 32
MARQ_Q, MARQ_R = "[Q]", "[R]"
REFUS = ["je", "ne", "sais", "pas"]
AJOUTS = (MARQ_Q, MARQ_R, "sais")

NOMS = list(dict.fromkeys(E.NOMS))
LIEUX = E.LIEUX
VERBES = E.VERBES_A
NOMBRES = E.NOMBRES
TEMPS = E.TEMPS


# ---------------------------------------------------------------------------
# 1. Le monde : une entite, un lieu, un verbe, un temps -- et rien d'ambigu
# ---------------------------------------------------------------------------
def monde() -> list[dict]:
    """La fonction entite -> (lieu, verbe, temps), deterministe.

    Les trois indices sont premiers entre eux assez longtemps (12, 20, 4) pour
    qu'aucun couple (verbe, lieu) ne se repete sur les 22 entites : la question
    « qui <verbe> <lieu> ? » a donc une seule reponse possible.
    """
    out = []
    for k, (art, nom) in enumerate(NOMS):
        out.append({
            "k": k, "art": art, "nom": nom, "entite": "%s %s" % (art, nom),
            "lieu": list(LIEUX[k % len(LIEUX)]),
            "verbe": VERBES[k % len(VERBES)],
            "temps": [TEMPS[k % len(TEMPS)]],
        })
    couples = Counter((e["verbe"], tuple(e["lieu"])) for e in out)
    if max(couples.values()) > 1:
        raise SystemExit("monde ambigu : un couple (verbe, lieu) se repete")
    return out


def vocabulaire() -> list[str]:
    base = list(json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8")))
    return base + [m for m in AJOUTS if m not in base]


def _p(pid: str, zone: str, typ: str, famille: str, split: str,
       question: list[str], reponse: list[str], monde_texte: str,
       entite: str | None = None, inconnus: list[str] | None = None,
       faits: list[dict] | None = None) -> dict:
    return {
        "id": pid, "zone": zone, "type": typ, "famille": famille, "split": split,
        "question": list(question), "reponse": list(reponse),
        "question_texte": " ".join(question), "reponse_texte": " ".join(reponse),
        "monde": monde_texte, "entite": entite, "inconnus": inconnus or [],
        # Les faits STRUCTURES donnes au professeur : « question -> reponse ».
        # Un fait ecrit « Q ? A . » etait recopie comme une question ; la forme
        # explicite ne laisse pas d'ambiguite sur ce qu'est une reponse.
        "faits": list(faits or []),
    }


def paires(vocab: list[str]) -> tuple[list[dict], list[dict]]:
    """Les paires canoniques (A-qr), leurs reformulations (B-qr) et les refus."""
    monde_ = monde()
    stoi = {w: i for i, w in enumerate(vocab)}
    out: list[dict] = []

    for e in monde_:
        split = "tenue" if e["k"] % 5 == 4 else "vue"
        # la ligne du monde : ce que le professeur recoit comme faits
        ligne = (["où", "est", e["art"], e["nom"], "?"] + e["lieu"] +
                 ["et", "il", e["verbe"], "où", "?"] + e["lieu"] +
                 ["qui", e["verbe"]] + e["lieu"] + ["?", e["art"], e["nom"] + "."] +
                 [e["art"], e["nom"], e["verbe"], "quand", "?", e["temps"][0]])
        texte = " ".join(ligne)
        questions = [
            ("lieu", ["où", "est", e["art"], e["nom"], "?"], e["lieu"]),
            # La question doit NOMMER l'entite : « et il dort où ? » a deux
            # reponses possibles (le pere et le medecin partagent « dort »),
            # et une question a deux reponses n'est pas du materiau Q&R.
            ("verbe_lieu", ["où", e["verbe"], e["art"], e["nom"], "?"], e["lieu"]),
            ("qui", ["qui", e["verbe"]] + e["lieu"] + ["?"],
             [e["art"], e["nom"] + "."]),
            ("quand", [e["art"], e["nom"], e["verbe"], "quand", "?"], e["temps"]),
        ]
        faits = [{"q": " ".join(qq), "r": " ".join(rr)} for _, qq, rr in questions]
        for j, (typ, q, r) in enumerate(questions):
            out.append(_p("M%02d-%s" % (e["k"], typ), "A-qr", typ,
                          "E%02d" % e["k"], split, q, r, texte, e["entite"],
                          faits=faits))
            if split != "vue":
                continue
            # -- la reformulation : meme fait, mots jamais vus dans cet ordre --
            rephr = {
                "lieu": [e["art"], e["nom"], "est", "où", "?"],
                "verbe_lieu": [e["art"], e["nom"], e["verbe"], "où", "?"],
                "quand": ["quand", e["verbe"], e["art"], e["nom"], "?"],
            }.get(typ)
            if rephr:
                out.append(_p("M%02d-%s-r" % (e["k"], typ), "B-qr", typ,
                              "E%02d" % e["k"], "vue", rephr, r, texte, e["entite"],
                              faits=faits))

    # -- l'arithmetique : somme enoncee, puis la meme en question ouverte -----
    for a in range(9):
        for b in range(9):
            split = "tenue" if (a * 9 + b) % 5 == 4 else "vue"
            q = [NOMBRES[a], "et", NOMBRES[b], "?"]
            r = [NOMBRES[a + b]]
            texte = " ".join(q + r + ["."])
            faits = [{"q": " ".join(q), "r": " ".join(r)}]
            out.append(_p("A%02d%02d" % (a, b), "A-qr", "somme", "A%02d" % a,
                          split, q, r, texte, faits=faits))
            if split == "vue":
                out.append(_p("A%02d%02d-r" % (a, b), "B-qr", "somme", "A%02d" % a,
                              "vue", ["combien"] + q, r, texte, faits=faits))

    # -- les salutations de S15 : le tour social, deja en paires --------------
    for e in S15.EXCHANGES:
        if e["type"] != "salutation":
            continue
        q = list(e["question"]) + ([] if e["question"][-1] == "?" else ["?"])
        out.append(_p("S%s" % e["id"], "A-qr", "salutation", "S", "vue",
                      q, list(e["reponse"]), " ".join(e["question"] + ["?"] + e["reponse"]),
                      faits=[{"q": " ".join(q), "r": " ".join(e["reponse"])}]))

    # -- le hors-savoir : un mot hors couverture, donc une region muette ------
    for pid, q, mot in (
        ("R-licorne", ["où", "est", "la", "licorne", "?"], "licorne"),
        ("R-dragon", ["où", "est", "le", "dragon", "?"], "dragon"),
        ("R-danse", ["qui", "danse", "sous", "la", "table.", "?"], "danse"),
        ("R-fusee", ["où", "est", "la", "fusee", "?"], "fusee"),
    ):
        out.append(_p(pid, "refus", "hors_savoir", "X", "refus", q, REFUS, "",
                      inconnus=[mot]))

    # -- le critere du materiau (S15) : une question, UNE reponse -----------
    table: dict[tuple, set] = defaultdict(set)
    for p in out:
        if p["zone"] == "A-qr":
            table[tuple(p["question"])].add(tuple(p["reponse"]))
    ambigues = {" ".join(k): [" ".join(v) for v in vals]
                for k, vals in table.items() if len(vals) > 1}
    if ambigues:
        raise SystemExit("questions ambigues : %s" % list(ambigues.items())[:3])

    # -- la couverture lexicale : aucune paire canonique hors vocabulaire ----
    for p in out:
        for tok in p["question"] + p["reponse"]:
            if tok in stoi:
                continue
            if p["zone"] == "refus" and tok in p["inconnus"]:
                continue
            raise SystemExit("paire %s : mot hors vocabulaire %r" % (p["id"], tok))
    return out, monde_


# ---------------------------------------------------------------------------
# 2. Le flux Q&R et son professeur (fenetres [Q]...[R]..., steps comptes)
# ---------------------------------------------------------------------------
def dialogues(vues: list[dict], monde_: list[dict]) -> list[dict]:
    """Un flux par famille : les quatre tours d'une entite, bout a bout.

    C'est le format [Q] ... [R] ... : la question est un contexte ETIQUETE, pas
    un prefixe. Le cerveau lit donc, dans la meme fenetre, la fin d'une reponse
    et le debut de la question suivante -- exactement ce qu'un chat fait.
    """
    famille: dict[str, list[str]] = defaultdict(list)
    for p in vues:
        if p["zone"] != "A-qr" or p["split"] != "vue":
            continue
        famille[p["famille"]].extend([MARQ_Q] + p["question"] + [MARQ_R] + p["reponse"])
    return [{"famille": f, "tokens": t} for f, t in sorted(famille.items())]


def professeur(dialogues_: list[dict], vocab: list[str]) -> tuple[dict, dict]:
    """Les fenetres de SEQ tokens et leurs distributions (comptage, 0 poids)."""
    succ: dict[tuple, Counter] = defaultdict(Counter)
    for d in dialogues_:
        t = d["tokens"]
        for i in range(len(t) - 1):
            for longueur in range(1, SEQ):
                debut = i + 1 - longueur
                if debut < 0:
                    continue
                succ[tuple(t[debut:i + 1])][t[i + 1]] += 1

    fenetres, vues = [], set()
    for d in dialogues_:
        t = d["tokens"]
        for debut in range(0, max(1, len(t) - SEQ + 1)):
            ids = t[debut:debut + SEQ]
            if len(ids) < SEQ or tuple(ids) in vues:
                continue
            vues.add(tuple(ids))
            steps, entropies = [], []
            for i in range(SEQ - 1):
                compte = succ.get(tuple(ids[:i + 1])) or Counter({ids[i + 1]: 1})
                total = float(sum(compte.values()))
                paires = sorted(compte.items(), key=lambda kv: -kv[1])[:TOP_K]
                steps.append([[vocab.index(x), round(v / total, 6)] for x, v in paires])
                entropies.append(round(-sum((v / total) * math.log(v / total)
                                            for _, v in paires), 4))
            fenetres.append({"ids": [vocab.index(x) for x in ids], "split": "train",
                             "famille": d["famille"], "steps": steps,
                             "entropie": entropies,
                             "masse_couverte": [1.0] * (SEQ - 1)})
    blob = {
        "modele": "professeur Q&R deterministe (le monde parle)",
        "role": "professeur de reponses : une question, une reponse",
        "canal": "fichier de reponses : top-k + entropie, aucun poids",
        "vocab": len(vocab), "seq_len": SEQ, "k": TOP_K,
        "marqueurs": {"question": MARQ_Q, "reponse": MARQ_R},
        "fenetres_train": len(fenetres), "fenetres_val": 0,
        "fenetres": fenetres,
    }
    pas = [e for f in fenetres for e in f["entropie"]]
    return blob, {"fenetres": len(fenetres),
                  "tokens": sum(len(d["tokens"]) for d in dialogues_),
                  "entropie_moyenne": round(sum(pas) / max(1, len(pas)), 4)}


def main() -> None:
    ap = argparse.ArgumentParser(description="S23 : fabrique du corpus Q&R")
    ap.parse_args()

    vocab = vocabulaire()
    ps, monde_ = paires(vocab)
    par_zone = Counter(p["zone"] for p in ps)
    par_type = Counter((p["zone"], p["type"]) for p in ps)
    par_split = Counter((p["zone"], p["split"]) for p in ps)

    vues = [p for p in ps if p["zone"] == "A-qr" and p["split"] == "vue"]
    dlg = dialogues(vues, monde_)
    prof, info = professeur(dlg, vocab)

    write_json(S23 / "vocab_v319.json", vocab)
    write_json(S23 / "monde.json", {
        "schema": "numenia.s23.monde/1",
        "definition": "une entite -> un lieu, un verbe, un temps ; aucune question ambigue",
        "entites": monde_,
        "tenues": [e["entite"] for e in monde_ if e["k"] % 5 == 4],
        "regles_du_monde": [
            {"si": "question « ou est <entite> ? » ou « <entite> est ou ? »",
             "alors": "le lieu de l'entite"},
            {"si": "question « et il <verbe> ou ? » ou « ou <verbe> <entite> ? »",
             "alors": "le lieu de l'entite qui a ce verbe"},
            {"si": "question « qui <verbe> <lieu> ? »",
             "alors": "l'entite dont le couple (verbe, lieu) est celui-la"},
            {"si": "question « ... quand ? »", "alors": "le temps de l'entite"},
            {"si": "question « <a> et <b> ? » ou « combien <a> et <b> ? »",
             "alors": "la somme des deux nombres"},
        ],
    })
    write_json(S23 / "paires.json", {
        "schema": "numenia.s23.paires/1",
        "definition": "question -> une reponse ; zones A-qr / B-qr / refus",
        "vocab": len(vocab), "seq_len": SEQ,
        "paires": ps,
    })
    # Le contrat du generateur portable : le vocabulaire COMPLET (liste), puis
    # les questions avec leur monde. Un entier a la place de la liste ferait
    # echouer la projection -- le fichier de questions est donc separe.
    write_json(S23 / "questions_qr.json", {
        "schema": "numenia.questions/1",
        "usage": "S23 : repondre (mode reponse), pas generer (continuation)",
        "vocab": vocab, "seq_len": SEQ,
        "paires": [{k: p[k] for k in ("id", "zone", "type", "question_texte",
                                     "monde", "faits")}
                   for p in ps],
    })
    write_json(S23 / "professeur_qr.json", prof)
    write_json(S23 / "volume.json", {
        "schema": "numenia.s23.volume/1",
        "paires": len(ps),
        "par_zone": dict(par_zone),
        "par_type": {"%s/%s" % k: v for k, v in sorted(par_type.items())},
        "par_split": {"%s/%s" % k: v for k, v in sorted(par_split.items())},
        "fenetres": info["fenetres"], "tokens": info["tokens"],
        "entropie_professeur": info["entropie_moyenne"],
        "appels_professeur_externe": len(ps),
        "lecture": ("%d questions -> %d reponses ; %d A-qr, %d B-qr, %d refus ; "
                    "%d fenetres [Q]/[R], H(professeur) %.3f nat"
                    % (len(ps), len(ps), par_zone.get("A-qr", 0),
                       par_zone.get("B-qr", 0), par_zone.get("refus", 0),
                       info["fenetres"], info["entropie_moyenne"])),
    })
    print("[S23] vocabulaire %d (neuf, fige) | monde %d entites (%d tenues)"
          % (len(vocab), len(monde_), sum(1 for e in monde_ if e["k"] % 5 == 4)))
    print("[S23] paires %d : %s" % (len(ps), dict(par_zone)))
    print("[S23] fenetres %d, %d tokens, H %.3f nat"
          % (info["fenetres"], info["tokens"], info["entropie_moyenne"]))
    print("[S23] lecture : %s" % json.loads((S23 / "volume.json").read_text(encoding="utf-8"))["lecture"])


if __name__ == "__main__":
    main()
