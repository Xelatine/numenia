#!/usr/bin/env python3
"""S25 phase 2 (N1) -- LE NOUVEAU CORPUS : un monde plus grand, sans ambiguite.

Le corpus S23 avait 22 entites, trois attributs (lieu, verbe, temps), 298
questions et 319 mots. Le nouveau maitre en sait plus : le monde s'etend donc
dans les deux directions qui manquaient.

CE QUI S'AJOUTE, ET CE QUI NE BOUGE PAS
----------------------------------------
    entites      22 -> 30 (huit noms neufs : boulanger, facteur, jardinier, ...)
    relations    lieu, verbe, temps -> + `porte` (l'objet de l'entite)
    questions    298 -> 372, dont 71 a DEUX faits (chaine, comparaison,
                 explication, croisement) : le maitre ne doit pas seulement
                 copier, il doit enchainer deux faits du monde ;
    vocabulaire  319 -> v-N, un fichier NEUF ; `vocab.json`, `vocab_v316.json`
                 et `vocab_v319.json` restent intacts (loi du projet : on
                 n'etend pas un vocabulaire sous les pieds d'un cerveau deja
                 entraine).

LES QUESTIONS A DEUX FAITS, ET LEUR REPONSE EXACTE
--------------------------------------------------
    chaine        « qui <verbe1> la ou est <e> ? »   -> l'entite du lieu de e
                  qui porte verbe1 (deux lectures : le lieu de e, puis l'entite)
    comparaison   « <a> et <b> sont-ils au meme endroit ? » -> oui / non
    explication   « pourquoi est-ce que <e> est <lieu> ? » -> parce que <e>
                  <verbe> <lieu>
    croisement    « que fait <e> dans <lieu> ? » -> son verbe

Le monde est construit pour qu'aucune question n'ait deux reponses :
(verbe, lieu) reste unique (indices premiers entre eux sur 30 entites), et la
table est verifiee avant d'etre ecrite -- une question ambigue arrete tout.

    python scripts/lab/s25_corpus.py
"""
from __future__ import annotations

import json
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
S25 = LAB / "s25"
S25.mkdir(parents=True, exist_ok=True)

MARQ_Q, MARQ_R = "[Q]", "[R]"
REFUS = ["je", "ne", "sais", "pas"]
SEQ, TOP_K = 12, 32

NOMS_NEUFS = [("le", "boulanger"), ("le", "facteur"), ("le", "jardinier"),
              ("le", "pêcheur"), ("le", "berger"), ("le", "musicien"),
              ("le", "peintre"), ("la", "fleuriste")]
OBJETS = [["le", "chapeau"], ["la", "clé"], ["le", "livre"], ["le", "sac"],
          ["la", "montre"], ["le", "foulard"]]
NOMBRES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit",
           "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize",
           "vingt", "trente", "cent"]
REFUS_HORS = (("R-licorne", ["où", "est", "la", "licorne", "?"], "licorne"),
              ("R-dragon", ["où", "est", "le", "dragon", "?"], "dragon"),
              ("R-danse", ["qui", "danse", "sous", "la", "table.", "?"], "danse"),
              ("R-fusee", ["où", "est", "la", "fusee", "?"], "fusee"),
              ("R-sirene", ["où", "est", "la", "sirene", "?"], "sirene"),
              ("R-robot", ["que", "porte", "le", "robot", "?"], "robot"))


def monde() -> list[dict]:
    """30 entites, quatre attributs, aucun couple (verbe, lieu) repete."""
    noms = list(dict.fromkeys(list(E.NOMS) + NOMS_NEUFS))
    lieux, verbes, temps = E.LIEUX, E.VERBES_A, E.TEMPS
    out = []
    for k, (art, nom) in enumerate(noms):
        out.append({"k": k, "art": art, "nom": nom,
                    "entite": "%s %s" % (art, nom),
                    "lieu": list(lieux[k % len(lieux)]),
                    "verbe": verbes[k % len(verbes)],
                    "temps": [temps[k % len(temps)]],
                    "porte": list(OBJETS[k % len(OBJETS)]),
                    "split": "tenue" if k % 5 == 4 else "vue"})
    couples = Counter((e["verbe"], tuple(e["lieu"])) for e in out)
    if max(couples.values()) > 1:
        raise SystemExit("monde ambigu : deux entites partagent (verbe, lieu)")
    return out


def _p(pid, zone, typ, famille, split, question, reponse, entite=None,
       inconnus=None, faits=None) -> dict:
    return {"id": pid, "zone": zone, "type": typ, "famille": famille, "split": split,
            "question": list(question), "reponse": list(reponse),
            "question_texte": " ".join(question), "reponse_texte": " ".join(reponse),
            "entite": entite, "inconnus": inconnus or [], "faits": list(faits or [])}


def faits_de(e: dict) -> list[dict]:
    """Les faits d'une entite, sous la forme que le professeur recoit."""
    return [
        {"q": "où est %s %s ?" % (e["art"], e["nom"]), "r": " ".join(e["lieu"])},
        {"q": "où %s %s %s ?" % (e["verbe"], e["art"], e["nom"]), "r": " ".join(e["lieu"])},
        {"q": "qui %s %s ?" % (e["verbe"], " ".join(e["lieu"])),
         "r": "%s %s." % (e["art"], e["nom"])},
        {"q": "%s %s %s quand ?" % (e["art"], e["nom"], e["verbe"]),
         "r": e["temps"][0]},
        {"q": "que porte %s %s ?" % (e["art"], e["nom"]), "r": " ".join(e["porte"])},
    ]


def paires(entites: list[dict]) -> list[dict]:
    out: list[dict] = []
    par_lieu: dict[tuple, list[dict]] = defaultdict(list)
    for e in entites:
        par_lieu[tuple(e["lieu"])].append(e)

    for e in entites:
        f = faits_de(e)
        base = [("lieu", ["où", "est", e["art"], e["nom"], "?"], e["lieu"]),
                ("verbe_lieu", ["où", e["verbe"], e["art"], e["nom"], "?"], e["lieu"]),
                ("qui", ["qui", e["verbe"]] + e["lieu"] + ["?"],
                 [e["art"], e["nom"] + "."]),
                ("quand", [e["art"], e["nom"], e["verbe"], "quand", "?"], e["temps"]),
                ("porte", ["que", "porte", e["art"], e["nom"], "?"], e["porte"])]
        for typ, q, r in base:
            out.append(_p("M%02d-%s" % (e["k"], typ), "A-qr", typ, "E%02d" % e["k"],
                          e["split"], q, r, e["entite"], faits=f))
            if e["split"] != "vue":
                continue
            rephr = {"lieu": [e["art"], e["nom"], "est", "où", "?"],
                     "verbe_lieu": [e["art"], e["nom"], e["verbe"], "où", "?"],
                     "quand": ["quand", e["verbe"], e["art"], e["nom"], "?"],
                     "porte": [e["art"], e["nom"], "porte", "quoi", "?"]}.get(typ)
            if rephr:
                out.append(_p("M%02d-%s-r" % (e["k"], typ), "B-qr", typ,
                              "E%02d" % e["k"], "vue", rephr, r, e["entite"], faits=f))

    # -- N1 : les questions a deux faits -----------------------------------
    chaines = 0
    for e in entites:
        if chaines >= 20:
            break
        autres = [z for z in par_lieu[tuple(e["lieu"])] if z["k"] != e["k"]]
        if not autres:
            continue
        z = autres[0]
        f = faits_de(e) + [x for x in faits_de(z) if x not in faits_de(e)]
        out.append(_p("CH%02d" % chaines, "A-qr", "chaine", "CH", "vue",
                      ["qui", z["verbe"], "là", "où", "est", e["art"], e["nom"], "?"],
                      [z["art"], z["nom"] + "."], z["entite"], faits=f))
        chaines += 1

    meme, diff = [], []
    for i in range(len(entites)):
        for j in range(i + 1, len(entites)):
            (meme if entites[i]["lieu"] == entites[j]["lieu"] else diff).append(
                (entites[i], entites[j]))
    choix = [(p, "oui.") for p in meme[:8]] + [(p, "non.") for p in diff[:7]]
    for i, ((x, y), rep) in enumerate(choix):
        f = faits_de(x) + [q for q in faits_de(y) if q not in faits_de(x)]
        out.append(_p("CP%02d" % i, "A-qr", "comparaison", "CP", "vue",
                      [x["art"], x["nom"], "et", y["art"], y["nom"], "sont", "ils",
                       "au", "même", "endroit", "?"], [rep], None, faits=f))

    # Le lieu porte deja sa preposition (« dans le jardin. ») : la question
    # reprend le groupe tel quel, elle n'ajoute pas un second « dans ».
    for i in range(12):
        e = entites[i]
        f = faits_de(e)
        lieu_question = e["lieu"][:-1] + [e["lieu"][-1].rstrip(".")]
        out.append(_p("EX%02d" % i, "A-qr", "explication", "EX", "vue",
                      ["pourquoi", "est", e["art"], e["nom"]] + lieu_question + ["?"],
                      ["parce", "que", e["art"], e["nom"], e["verbe"]] + e["lieu"],
                      e["entite"], faits=f))
        out.append(_p("CR%02d" % i, "A-qr", "croisement", "CR", "vue",
                      ["que", "fait", e["art"], e["nom"]] + lieu_question + ["?"],
                      [e["verbe"] + "."], e["entite"], faits=f))

    # -- l'arithmetique : le monde ENONCE ses sommes -----------------------
    # Mesure du premier passage : avec trois exemples seulement, le maitre a
    # refuse 36 sommes sur 91 -- non par ignorance, mais parce que sa consigne
    # (« reponds uniquement avec les mots des connaissances ») lui interdit de
    # calculer. Le monde enonce donc ses sommes, il ne les fait pas deviner :
    # la table entiere est donnee en connaissance, et la question est une
    # lecture. C'est la regle de S23, portee au nouveau monde.
    exemples = ([{"q": "%s et %s ?" % (NOMBRES[a], NOMBRES[b]),
                  "r": "%s." % NOMBRES[a + b]}
                 for a in range(9) for b in range(9) if a + b <= 8]
                + [{"q": "%s et %s et %s ?" % (NOMBRES[a], NOMBRES[b], NOMBRES[c]),
                    "r": "%s." % NOMBRES[a + b + c]}
                   for a, b, c in ((1, 1, 1), (2, 2, 2), (1, 2, 3), (2, 3, 1), (3, 3, 2),
                                   (1, 1, 4), (2, 2, 4), (1, 3, 3), (4, 2, 1), (1, 2, 5))])
    for a in range(9):
        for b in range(9):
            if a + b > 8:
                continue
            q = [NOMBRES[a], "et", NOMBRES[b], "?"]
            out.append(_p("A%02d%02d" % (a, b), "A-qr", "somme", "A%02d" % a,
                          "tenue" if (a * 9 + b) % 5 == 4 else "vue", q,
                          [NOMBRES[a + b]], faits=exemples))
            if (a * 9 + b) % 5 != 4:
                out.append(_p("A%02d%02d-r" % (a, b), "B-qr", "somme", "A%02d" % a,
                              "vue", ["combien"] + q, [NOMBRES[a + b]], faits=exemples))
    for i, (a, b, c) in enumerate([(1, 1, 1), (2, 2, 2), (1, 2, 3), (2, 3, 1), (3, 3, 2),
                                   (1, 1, 4), (2, 2, 4), (1, 3, 3), (4, 2, 1), (1, 2, 5)]):
        q = [NOMBRES[a], "et", NOMBRES[b], "et", NOMBRES[c], "?"]
        out.append(_p("T%02d" % i, "A-qr", "somme_trois", "T", "vue", q,
                      [NOMBRES[a + b + c]], faits=exemples))

    for e in S15.EXCHANGES:
        if e["type"] != "salutation":
            continue
        q = list(e["question"]) + ([] if e["question"][-1] == "?" else ["?"])
        out.append(_p("S%s" % e["id"], "A-qr", "salutation", "S", "vue", q,
                      list(e["reponse"]), faits=[{"q": " ".join(q),
                                                 "r": " ".join(e["reponse"])}]))

    for pid, q, mot in REFUS_HORS:
        out.append(_p(pid, "refus", "hors_savoir", "X", "refus", q, REFUS,
                      inconnus=[mot]))

    table: dict[tuple, set] = defaultdict(set)
    for p in out:
        if p["zone"] == "A-qr":
            table[tuple(p["question"])].add(tuple(p["reponse"]))
    ambigues = {" ".join(k): [" ".join(v) for v in vals]
                for k, vals in table.items() if len(vals) > 1}
    if ambigues:
        raise SystemExit("questions ambigues : %s" % list(ambigues.items())[:3])
    if len({tuple(p["question"]) for p in out}) != len(out):
        doublons = [k for k, v in Counter(tuple(p["question"]) for p in out).items() if v > 1]
        raise SystemExit("questions en double : %s" % [" ".join(d) for d in doublons[:3]])
    return out


def vocabulaire(ps: list[dict]) -> list[str]:
    """v-N : l'ancien vocabulaire, PLUS les mots que le nouveau monde exige.

    Aucun ancien fichier n'est reecrit : `vocab_v319.json` reste tel quel, et le
    nouveau fichier ne contient que l'union -- un vocabulaire recopie a la main
    divergerait.
    """
    base = list(json.loads((S23 / "vocab_v319.json").read_text(encoding="utf-8")))
    vus = {w for p in ps for w in p["question"] + p["reponse"]}
    ajouts = sorted(w for w in vus if w not in base)
    return base + ajouts


def main() -> None:
    entites = monde()
    ps = paires(entites)
    vocab = vocabulaire(ps)
    stoi = {w: i for i, w in enumerate(vocab)}
    for p in ps:
        for tok in p["question"] + p["reponse"]:
            if tok not in stoi:
                raise SystemExit("paire %s : mot hors vocabulaire %r" % (p["id"], tok))

    zones = Counter(p["zone"] for p in ps)
    types = Counter(p["type"] for p in ps)
    splits = Counter((p["zone"], p["split"]) for p in ps)
    nb = len(vocab) - 319
    nom_vocab = "vocab_v%d.json" % len(vocab)

    write_json(S25 / nom_vocab, vocab)
    write_json(S25 / "monde.json", {
        "schema": "numenia.s25.monde/1",
        "definition": ("30 entites -> lieu, verbe, temps, objet porte ; "
                       "(verbe, lieu) unique, aucune question ambigue"),
        "entites": entites,
        "tenues": [e["entite"] for e in entites if e["split"] == "tenue"],
        "objets": OBJETS,
        "regles_du_monde": [
            {"si": "« où est <entite> ? » / « <entite> est où ? »", "alors": "son lieu"},
            {"si": "« où <verbe> <entite> ? » / « <entite> <verbe> où ? »",
             "alors": "le lieu de l'entite qui a ce verbe"},
            {"si": "« qui <verbe> <lieu> ? »", "alors": "l'entite du couple (verbe, lieu)"},
            {"si": "« <entite> <verbe> quand ? »", "alors": "son temps"},
            {"si": "« que porte <entite> ? »", "alors": "son objet"},
            {"si": "« qui <verbe1> là où est <e> ? »",
             "alors": "deux faits : le lieu de e, puis l'entite (verbe1, ce lieu)"},
            {"si": "« <a> et <b> sont-ils au même endroit ? »",
             "alors": "oui si même lieu, non sinon"},
            {"si": "« pourquoi est-ce que <e> est <lieu> ? »",
             "alors": "« parce que <e> <verbe> <lieu> »"},
            {"si": "« que fait <e> dans <lieu> ? »", "alors": "son verbe"},
            {"si": "« <a> et <b> ? »", "alors": "la somme, si elle est dans la table"},
        ],
    })
    write_json(S25 / "paires.json", {
        "schema": "numenia.s25.paires/1",
        "definition": "question -> une reponse ; zones A-qr / B-qr / refus ; 30 entites, 4 attributs",
        "vocab": len(vocab), "vocab_fichier": nom_vocab, "seq_len": SEQ,
        "paires": ps,
    })
    write_json(S25 / "questions_oracle.json", {
        "schema": "numenia.questions/1",
        "usage": "S25 : le professeur elu repond au nouveau corpus",
        "vocab": vocab, "seq_len": SEQ,
        "paires": [{k: p[k] for k in ("id", "zone", "type", "question_texte", "faits")}
                   for p in ps],
    })
    write_json(S25 / "volume.json", {
        "schema": "numenia.s25.volume/1",
        "entites": len(entites), "entites_tenues": sum(1 for e in entites if e["split"] == "tenue"),
        "paires": len(ps), "par_zone": dict(zones),
        "par_type": dict(sorted(types.items())),
        "par_split": {"%s/%s" % k: v for k, v in sorted(splits.items())},
        "vocabulaire": len(vocab), "vocab_ajoute": nb, "vocab_fichier": nom_vocab,
        "anciens_vocabulaires_intacts": ["vocab.json", "vocab_v316.json", "vocab_v319.json"],
        "lecture": ("%d paires (%d A-qr, %d B-qr, %d refus), %d entites, vocabulaire "
                    "v%d (+%d mots sur v319), %d questions a deux faits"
                    % (len(ps), zones.get("A-qr", 0), zones.get("B-qr", 0),
                       zones.get("refus", 0), len(entites), len(vocab), nb,
                       sum(1 for p in ps if p["type"] in ("chaine", "comparaison",
                                                          "explication", "croisement")))),
        "appels_professeur_externe": len(ps),
    })
    print("[N1] monde %d entites (%d tenues) | %s"
          % (len(entites), sum(1 for e in entites if e["split"] == "tenue"),
             dict(zones)))
    print("[N1] vocabulaire v%d : %d mots (+%d sur v319), fichier %s"
          % (len(vocab), len(vocab), nb, nom_vocab))
    print("[N1] types : %s" % dict(sorted(types.items())))
    print("[N1] %d paires a interroger au professeur" % len(ps))


if __name__ == "__main__":
    main()
