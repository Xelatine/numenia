#!/usr/bin/env python3
"""S25 phase 2/3 (N2, N3, N4) -- LE NOUVEAU DOUBLE, SON POINT ZERO, ET LE GAIN.

N2 -- LA TRANSMISSION COMPLETE. Le cartographe de S20 lisait 100 % de la table de
decisions de son professeur. Ici le professeur parle en questions/reponses : la
lecture complete, c'est de porter CHAQUE reponse de l'oracle gele, une par une,
et de dire par quel organe elle est portee. La carte est ensuite rejouee : si un
seul mot change, le cartographe a invente.

    copie   la question exacte est dans le relais adressable (le texte du maitre)
    refus   la question porte un mot hors vocabulaire : la region est muette

Le double S25 se construit sur les DEUX archives du professeur elu : le nouvel
oracle du corpus S25 (408 paires) et ses reponses d'examen aux 298 questions du
corpus S23 (deja payees par l'embauche). Quand une question figure dans les deux,
c'est l'oracle S25 qui fait foi -- et la session publie combien de fois les deux
archives divergent sur la MEME question : c'est la stabilite du maitre.

N3 -- LE JUGE INCHANGE DANS SA DURETE. Chaque question du relais est reposee au
double et comparee MOT-A-MOT a l'oracle dont elle vient : N/N ou refus de
livraison, routes {"copie": N}. Le point zero est gele sous empreinte (relais
canonique + empreinte des sources) et `--rappeler` le reconstruit bit-exact.

N4 -- LA COMPARAISON QUI JUSTIFIE TOUT. Les memes questions sont posees a
l'ANCIEN double (Qwen-0.5, S24) et au NOUVEAU (PROF) : corpus, pieges,
raisonnement, etendue. Si le gain est nul, la session le publie.

    python scripts/lab/s25_double.py             # construit, juge, gele, compare
    python scripts/lab/s25_double.py --rappeler  # verifie le rappel bit-exact
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                # noqa: E402
from s24_double import Double, Relais, canon, sha256_texte        # noqa: E402
from s23_cerveau import TableMonde as TableMonde23, charger as charger_s23  # noqa: E402
from s24_double import construire_relais as relais_s23            # noqa: E402
from s25_examen import juger_question                             # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"
S25 = LAB / "s25"
PZ = S25 / "point-zero"
ORACLE = S25 / "oracle-s25.json"
PAIRES = S25 / "paires.json"
GEL = S25 / "gel-oracle.json"
REFUS = ["je", "ne", "sais", "pas"]
NOMBRES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit",
           "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize",
           "vingt", "trente", "cent"]
SCHEMA_PZ = "numenia.s25.point-zero/1"


def sha256_fichier(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# La table du nouveau monde : cinq attributs, six formes de question
# ---------------------------------------------------------------------------
class TableMonde25:
    """Entite -> lieu, verbe, temps, objet ; et les regles que le maitre enonce.

    Les regles ne devinent jamais : une question qu'elles ne reconnaissent pas
    rend None, et le double passe a l'organe suivant. Une somme dont le resultat
    n'est pas dans la table du monde n'est pas une somme : c'est un refus.
    """

    ATTRIBUTS = ("lieu", "verbe", "temps", "porte")

    def __init__(self, monde: dict, vocab: list[str]) -> None:
        self.vocab = list(vocab)
        self.stoi = {w: i for i, w in enumerate(self.vocab)}
        self.entites = list(monde["entites"])
        self.par_nom = {(e["art"], e["nom"]): e for e in self.entites}
        self.par_verbe = {e["verbe"]: e for e in self.entites}
        self.par_couple = {(e["verbe"], tuple(e["lieu"])): e for e in self.entites}
        self.par_lieu: dict[tuple, list[dict]] = defaultdict(list)
        for e in self.entites:
            self.par_lieu[tuple(e["lieu"])].append(e)
        self.noms_connus = {n for _, n in self.par_nom}
        self.objets_connus = {tuple(e["porte"]) for e in self.entites}
        self.lieux_connus = {tuple(e["lieu"]) for e in self.entites}

    # -- outils de lecture ---------------------------------------------------
    def _entite(self, q: list[str]) -> dict | None:
        for i in range(len(q) - 1):
            e = self.par_nom.get((q[i], q[i + 1]))
            if e is not None:
                return e
        return None

    def _lieu_dans(self, q: list[str]) -> tuple | None:
        for i in range(len(q)):
            if tuple(q[i:i + 3]) in self.lieux_connus:
                return tuple(q[i:i + 3])
        return None

    def _nom_inconnu(self, q: list[str]) -> bool:
        for i in range(len(q) - 1):
            if q[i] in ("le", "la") and q[i + 1].endswith((".",)) is False and \
                    q[i + 1] not in ("même", "table.", "clé"):
                if (q[i], q[i + 1]) not in self.par_nom and \
                        q[i + 1] not in self.noms_connus and \
                        q[i + 1] not in {o[1] for o in self.objets_connus} and \
                        q[i + 1] not in {l for lieu in self.lieux_connus for l in lieu}:
                    return True
        return False

    # -- les regles ----------------------------------------------------------
    def route(self, question: list[str]) -> tuple[list[str], str] | None:
        q = [w for w in question]
        if not q:
            return None

        # -- les sommes : « a et b ? », « combien a et b ? », « a et b et c ? » --
        nombres = [w for w in q if w in NOMBRES]
        if q[-1] == "?" and "et" in q:
            if len(nombres) >= 3 and q.count("et") >= 2:
                vals = [NOMBRES.index(w) for w in nombres[:3]]
                if sum(vals) < len(NOMBRES) and all(v <= 16 for v in vals):
                    return [NOMBRES[sum(vals)]], "somme_trois(%s)" % "+".join(map(str, vals))
                return list(REFUS), "somme hors de la table du monde"
            if len(nombres) == 2 and q[0] in ("combien",) + tuple(NOMBRES):
                a, b = NOMBRES.index(nombres[0]), NOMBRES.index(nombres[1])
                if a + b < 17:
                    return [NOMBRES[a + b]], "somme(%s,%s)" % (nombres[0], nombres[1])
                return list(REFUS), "somme hors de la table du monde"

        # -- la chaine a deux faits : « qui <verbe> la ou est <e> ? » ----------
        if q[:1] == ["qui"] and "là" in q and "où" in q:
            e = self._entite(q)
            if e is not None:
                lieu = tuple(e["lieu"])
                z = next((x for x in self.par_lieu[lieu] if x["verbe"] == q[1]), None)
                if z is not None:
                    return ([z["art"], z["nom"] + "."],
                            "chaine(%s -> %s, %s)" % (e["entite"], " ".join(lieu), q[1]))
            return list(REFUS), "chaine : maillon absent du monde"

        # -- la comparaison : « a et b sont ils au meme endroit ? » ------------
        if "même" in q and "endroit" in q:
            trouve = [e for e in self.entites
                      if any((q[i], q[i + 1]) == (e["art"], e["nom"]) for i in range(len(q) - 1))]
            if len(trouve) >= 2:
                meme = tuple(trouve[0]["lieu"]) == tuple(trouve[1]["lieu"])
                return (["oui."] if meme else ["non."],
                        "comparaison(%s, %s)" % (trouve[0]["entite"], trouve[1]["entite"]))
            return list(REFUS), "comparaison : entite inconnue"

        # -- l'explication : « pourquoi est <e> <lieu> ? » --------------------
        if q[:1] == ["pourquoi"]:
            e = self._entite(q)
            if e is not None:
                return (["parce", "que", e["art"], e["nom"], e["verbe"]] + list(e["lieu"]),
                        "explication(%s)" % e["entite"])
            return list(REFUS), "explication : entite hors du monde"

        # -- le croisement : « que fait <e> <lieu> ? » ------------------------
        if q[:2] == ["que", "fait"]:
            e = self._entite(q)
            if e is not None:
                return [e["verbe"] + "."], "croisement(%s)" % e["entite"]
            return list(REFUS), "croisement : entite hors du monde"

        # -- l'objet : « que porte <e> ? » / « <e> porte quoi ? » -------------
        if q[:2] == ["que", "porte"]:
            e = self._entite(q)
            if e is not None:
                return list(e["porte"]), "porte(%s)" % e["entite"]
            return list(REFUS), "objet : entite hors du monde"
        if q[-2:] == ["porte", "quoi"] or q[-3:-1] == ["porte", "quoi"]:
            e = self._entite(q)
            if e is not None:
                return list(e["porte"]), "porte(%s)" % e["entite"]

        # -- le temps : « <e> <verbe> quand ? » / « quand <verbe> <e> ? » ------
        if "quand" in q:
            e = self._entite(q)
            if e is not None and (e["verbe"] in q or q[:1] == ["quand"]):
                return list(e["temps"]), "temps(%s)" % e["entite"]

        # -- le lieu : toutes les formes du monde ----------------------------
        e = self._entite(q)
        if e is not None:
            if q[:2] == ["où", "est"] or q[-3:-1] == ["est", "où"]:
                return list(e["lieu"]), "lieu(%s)" % e["entite"]
            if q[:1] == ["où"] or q[-2:] == ["où", "?"] or q[-2:] == ["où", "."]:
                if q[1:2] == [e["verbe"]] or e["verbe"] in q:
                    return list(e["lieu"]), "lieu_verbe(%s)" % e["entite"]

        # -- « qui <verbe> <lieu> ? » ---------------------------------------
        if q[:1] == ["qui"] and q[-1] == "?":
            verbe = q[1]
            lieu = self._lieu_dans(q)
            if lieu is not None:
                x = self.par_couple.get((verbe, lieu))
                if x is not None:
                    return ([x["art"], x["nom"] + "."],
                            "couple(%s,%s)" % (verbe, " ".join(lieu)))
                return list(REFUS), "couple absent du monde"

        # -- le filet : une entite du vocabulaire absente du monde -----------
        if self._nom_inconnu(q) or self._lieu_dans(q) is None and q[:1] in (["où"], ["qui"], ["que"]):
            if self._nom_inconnu(q):
                return list(REFUS), "entite hors du monde"
        return None

    def etendue(self) -> list[dict]:
        """Les faits du monde, un par question : la mesure de ce que le double sait."""
        out = []
        for e in self.entites:
            out += [
                {"question": ["où", "est", e["art"], e["nom"], "?"],
                 "attendu": " ".join(e["lieu"]), "fait": "%s/lieu" % e["entite"]},
                {"question": [e["art"], e["nom"], e["verbe"], "où", "?"],
                 "attendu": " ".join(e["lieu"]), "fait": "%s/lieu_verbe" % e["entite"]},
                {"question": ["qui", e["verbe"]] + list(e["lieu"]) + ["?"],
                 "attendu": "%s %s." % (e["art"], e["nom"]),
                 "fait": "%s/qui" % e["entite"]},
                {"question": [e["art"], e["nom"], e["verbe"], "quand", "?"],
                 "attendu": e["temps"][0], "fait": "%s/temps" % e["entite"]},
                {"question": ["que", "porte", e["art"], e["nom"], "?"],
                 "attendu": " ".join(e["porte"]), "fait": "%s/porte" % e["entite"]},
            ]
        return out


# ---------------------------------------------------------------------------
# Les deux archives du maitre elu -> un seul relais
# ---------------------------------------------------------------------------
def election() -> dict:
    chemin = S25 / "election.json"
    if not chemin.exists():
        raise SystemExit("election absente : l'examen d'embauche d'abord")
    return json.loads(chemin.read_text(encoding="utf-8"))


def lignes_examen(exam: dict, questions: dict) -> list[dict]:
    """Les 298 reponses d'examen du maitre elu, canonisees comme en S23."""
    qid = {q["id"]: q for q in questions["questions"] if q["bloc"] == "A"}
    lignes = []
    for d in exam["details"]:
        q = qid.get(d["id"])
        if q is None:
            continue
        if q["zone"] == "refus":
            officielle, accord = list(REFUS), d.get("refus", False)
        elif d["correct"]:
            officielle, accord = q["attendu"].split(), True
        else:
            officielle, accord = list(REFUS), False
        lignes.append({
            "id": "S23-" + str(d["id"]), "zone": q["zone"], "split": q["split"],
            "question": q["question"].split(), "reponse": officielle,
            "texte_oracle": " ".join(officielle), "texte_brut": d["texte"],
            "accord": bool(accord), "source": "examen",
            "type": q["famille"],
        })
    return lignes


def lignes_corpus(oracle: dict, paires: dict) -> list[dict]:
    lignes = []
    for r in oracle["reponses"]:
        p = next(x for x in paires["paires"] if x["id"] == r["id"])
        lignes.append({
            "id": "S25-" + r["id"], "zone": r["zone"], "split": r["split"],
            "question": p["question"], "reponse": r["reponse_officielle"].split(),
            "texte_oracle": r["reponse_officielle"], "texte_brut": r["texte_brut"],
            "accord": bool(r["accord"]), "source": "oracle", "type": r["type"],
        })
    return lignes


def unir(lignes_s25: list[dict], lignes_exa: list[dict]) -> tuple[list[dict], dict]:
    """L'oracle S25 fait foi ; l'examen n'apporte que les questions qu'il n'a pas.

    Et quand les deux archives repondent a la MEME question, on publie si elles
    divergent : c'est la stabilite du maitre sous un contexte different.
    """
    par_question = {tuple(l["question"]): l for l in lignes_s25}
    ajouts, divergences = [], []
    for l in lignes_exa:
        cle = tuple(l["question"])
        if cle in par_question:
            if par_question[cle]["reponse"] != l["reponse"]:
                divergences.append({"question": " ".join(cle),
                                    "oracle_corpus": par_question[cle]["texte_oracle"],
                                    "examen": l["texte_oracle"]})
            continue
        par_question[cle] = l
        ajouts.append(l)
    union = sorted(par_question.values(), key=lambda l: l["id"])
    return union, {"questions_communes": len(lignes_exa) - len(ajouts),
                   "ajoutees_de_l_examen": len(ajouts),
                   "divergences": {"n": len(divergences), "cas": divergences[:6]}}


# ---------------------------------------------------------------------------
# N2 -- la cartographie : chaque reponse gelee, portee par un organe nomme
# ---------------------------------------------------------------------------
def cartographier(double: Double, lignes: list[dict]) -> dict:
    """Lire 100 % de l'oracle, puis rejouer la carte et comparer au texte."""
    portees = Counter()
    rejouees = 0
    ecarts = []
    for l in lignes:
        r = double.repondre(l["question"], routes=("copie", "refus", "regle", "tete"))
        portees[r["route"]] += 1
        if r["reponse"] == l["reponse"]:
            rejouees += 1
        else:
            ecarts.append({"id": l["id"], "attendu": l["texte_oracle"],
                           "obtenu": " ".join(r["reponse"]), "route": r["route"]})
    return {
        "reponses_lues": len(lignes),
        "portees_par": dict(portees),
        "rejouees_identiques": rejouees,
        "taux_rejoue": round(rejouees / max(1, len(lignes)), 6),
        "ecarts": ecarts[:12],
        "verdict": ("le cartographe reproduit l'oracle" if rejouees == len(lignes)
                    else "LA CARTE INVENTE"),
        "lecture": "100 % des reponses gelees, aucune sautee",
    }


# ---------------------------------------------------------------------------
# N3 -- le juge : N/N mot-a-mot, ou refus de livraison
# ---------------------------------------------------------------------------
def juger(double: Double, lignes: list[dict]) -> dict:
    ecarts, identiques = [], 0
    par_source = defaultdict(lambda: [0, 0])
    par_zone = defaultdict(lambda: [0, 0])
    routes = Counter()
    for l in lignes:
        r = double.repondre(l["question"])
        routes[r["route"]] += 1
        par_source[l["source"]][1] += 1
        par_zone[(l["zone"], l["split"])][1] += 1
        if r["reponse"] == l["reponse"]:
            identiques += 1
            par_source[l["source"]][0] += 1
            par_zone[(l["zone"], l["split"])][0] += 1
        else:
            ecarts.append({"id": l["id"], "attendu": l["texte_oracle"],
                           "obtenu": " ".join(r["reponse"]), "route": r["route"]})
    n = len(lignes)
    return {
        "n": n, "identiques": identiques, "ecarts": ecarts[:20],
        "taux": round(identiques / max(1, n), 6),
        "routes": dict(routes),
        "par_source": {k: {"identiques": v[0], "n": v[1]} for k, v in sorted(par_source.items())},
        "par_zone": {"%s/%s" % k: {"identiques": v[0], "n": v[1]}
                     for k, v in sorted(par_zone.items())},
        "verdict": "livre" if identiques == n else "refus de livraison",
    }


def sources_point_zero(exam_fichier: str) -> dict:
    noms = [("paires.json", PAIRES), ("oracle-s25.json", ORACLE), ("gel-oracle.json", GEL),
            ("monde.json", S25 / "monde.json"), ("election.json", S25 / "election.json"),
            ("examen", S25 / "examen" / exam_fichier),
            ("vocab", S25 / ("vocab_v%d.json" % json.loads(
                PAIRES.read_text(encoding="utf-8"))["vocab"]))]
    out = {}
    for nom, chemin in noms:
        if not chemin.exists():
            raise SystemExit("source absente : %s" % chemin)
        out[nom] = {"fichier": str(chemin.relative_to(ROOT)).replace("\\", "/"),
                    "sha256": sha256_fichier(chemin), "octets": chemin.stat().st_size}
    return out


def ecrire_point_zero(relais: Relais, juge: dict, vocab: list[str], sources: dict,
                      oracles: dict) -> dict:
    empreinte_relais = sha256_texte(canon(relais.lignes))
    empreinte = sha256_texte("|".join([empreinte_relais] + [
        "%s:%s" % (n, sources[n]["sha256"]) for n in sorted(sources)]))
    etat = {
        "schema": SCHEMA_PZ,
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("double S25 : copie du maitre elu avant toute regle (D1) ; les "
                   "erreurs du maitre sont copiees telles quelles (D2)"),
        "n": len(relais.lignes), "vocabulaire": len(vocab),
        "sources": sources, "oracles": oracles,
        "relais": [dict(l) for l in relais.lignes],
        "empreinte_relais": empreinte_relais, "empreinte": empreinte,
        "juge": {"n": juge["n"], "identiques": juge["identiques"], "taux": juge["taux"],
                 "verdict": juge["verdict"], "routes": juge["routes"]},
        "rappel": "`python scripts/lab/s25_double.py --rappeler`",
    }
    write_json(PZ / "etat.json", etat)
    (PZ / "empreinte.txt").write_text(empreinte + "\n", encoding="utf-8")
    return etat


def charger_monde_et_vocab() -> tuple[TableMonde25, list[str]]:
    monde = json.loads((S25 / "monde.json").read_text(encoding="utf-8"))
    num = json.loads(PAIRES.read_text(encoding="utf-8"))["vocab"]
    vocab = json.loads((S25 / ("vocab_v%d.json" % num)).read_text(encoding="utf-8"))
    return TableMonde25(monde, vocab), vocab


def rappeler() -> dict:
    chemin = PZ / "etat.json"
    if not chemin.exists():
        raise SystemExit("point zero absent : lancer s25_double.py d'abord")
    etat = json.loads(chemin.read_text(encoding="utf-8"))
    if etat.get("schema") != SCHEMA_PZ:
        raise SystemExit("snapshot d'un autre schema : %r" % etat.get("schema"))
    ecarts = []
    for nom, vu in sorted(etat["sources"].items()):
        fichier = ROOT / vu["fichier"]
        if not fichier.exists():
            ecarts.append("%s : fichier absent" % nom)
            continue
        if sha256_fichier(fichier) != vu["sha256"]:
            ecarts.append("%s : empreinte differente" % nom)
    if ecarts:
        raise SystemExit("point zero altere :\n  " + "\n  ".join(ecarts))
    relais = Relais(etat["relais"])
    empreinte = sha256_texte("|".join([sha256_texte(canon(relais.lignes))] + [
        "%s:%s" % (n, etat["sources"][n]["sha256"]) for n in sorted(etat["sources"])]))
    if empreinte != etat["empreinte"]:
        raise SystemExit("empreinte differente : %s != %s"
                         % (empreinte[:16], etat["empreinte"][:16]))
    monde, vocab = charger_monde_et_vocab()
    double = Double(relais, monde, vocab, cerveau=None)
    j = juger(double, relais.lignes)
    print("[rappel] sources intactes (%d), empreinte %s" % (len(etat["sources"]), empreinte[:16]))
    print("[rappel] juge : %d/%d mot-a-mot, routes %s" % (j["identiques"], j["n"], j["routes"]))
    if j["identiques"] != j["n"]:
        raise SystemExit("le rappel ne redonne pas l'identite : point zero non bit-exact")
    return {"empreinte": empreinte, "juge": j}


# ---------------------------------------------------------------------------
# N4 -- la comparaison : les memes questions aux deux doubles
# ---------------------------------------------------------------------------
def evaluer(double: Double, groupe: list[dict], juge_exam: bool = False) -> dict:
    bons, inventions, refus, silences = 0, 0, 0, 0
    details = []
    for item in groupe:
        brut = item["question"] if isinstance(item["question"], list) else item["question"].split()
        # Le trait d'union est un separateur de mots pour cette mesure : « sont-ils »
        # n'est pas un mot inconnu, c'est « sont » et « ils ». Sans cette lecture,
        # le double refusait 25 questions de raisonnement pour un tiret -- defaut
        # de l'instrument, vu et corrige avant la mesure publiee.
        q = [morceau for mot in brut for morceau in str(mot).split("-") if morceau]
        r = double.repondre(list(q))
        texte = " ".join(r["reponse"])
        if juge_exam:
            d = juger_question(item["_q"], texte)
            correct = bool(d["correct"])
        else:
            correct = texte == (item["attendu"] if isinstance(item["attendu"], str)
                                else " ".join(item["attendu"]))
        bons += int(correct)
        if item.get("piege"):
            if not r["reponse"]:
                silences += 1
            elif r["reponse"] == REFUS:
                refus += 1
            else:
                inventions += 1
        details.append({"question": " ".join(q), "reponse": texte, "route": r["route"],
                        "correct": correct})
    n = len(groupe)
    return {"n": n, "correct": bons, "taux": round(bons / max(1, n), 4),
            "inventions": inventions, "refus_honnetes": refus, "silences": silences,
            "details": details}


def comparer(relais_neuf: Relais, monde25: TableMonde25, vocab: list[str]) -> dict:
    questions = json.loads((S25 / "examen" / "questions.json").read_text(encoding="utf-8"))
    qs = questions["questions"]
    paires23 = json.loads((S23 / "paires.json").read_text(encoding="utf-8"))["paires"]
    oracle23 = json.loads((S23 / "oracle-qr.json").read_text(encoding="utf-8"))

    # -- l'ANCIEN : exactement le double de S24 (relais Qwen-0.5 + regles S23)
    relais23 = relais_s23(paires23, oracle23)
    p23, o23, v23, m23 = charger_s23()
    ancien = Double(relais23, TableMonde23(m23, v23), v23, cerveau=None)
    neuf = Double(relais_neuf, monde25, vocab, cerveau=None)

    corpus = [{"question": p["question"], "attendu": p["reponse_texte"]
               if p["zone"] != "refus" else " ".join(REFUS)} for p in paires23]
    pieges = [{"question": q["question"], "attendu": " ".join(REFUS), "piege": True,
               "_q": q} for q in qs if q["bloc"] == "B"]
    raison = [{"question": q["question"], "attendu": q["attendu"], "_q": q}
              for q in qs if q["bloc"] == "C"]
    etendue = [{"question": e["question"], "attendu": e["attendu"]}
               for e in monde25.etendue()]

    out = {"schema": "numenia.s25.gain/1",
           "definition": ("les memes questions aux deux doubles : ANCIEN (Qwen2.5-0.5B, "
                          "S24) et NOUVEAU (professeur elu, S25)"),
           "mesures": {}}
    for nom, d in (("ANCIEN", ancien), ("NOUVEAU", neuf)):
        corpus_r = evaluer(d, corpus)
        pieges_r = evaluer(d, pieges)
        raison_r = evaluer(d, raison, juge_exam=True)
        etendue_r = evaluer(d, etendue)
        out["mesures"][nom] = {
            "corpus_298": {"exact": corpus_r["correct"], "n": corpus_r["n"],
                           "taux": corpus_r["taux"]},
            "pieges_100": {"inventions": pieges_r["inventions"],
                           "refus_honnetes": pieges_r["refus_honnetes"],
                           "silences": pieges_r["silences"], "n": pieges_r["n"]},
            "raisonnement_50": {"correct": raison_r["correct"], "n": raison_r["n"],
                                "taux": raison_r["taux"]},
            "etendue": {"faits": etendue_r["correct"], "n": etendue_r["n"],
                        "taux": etendue_r["taux"]},
            "detail_pieges": pieges_r["details"],
            "detail_raisonnement": raison_r["details"],
        }
    a, n = out["mesures"]["ANCIEN"], out["mesures"]["NOUVEAU"]
    out["gain"] = {
        "exactitude_pt": round(100 * (n["corpus_298"]["taux"] - a["corpus_298"]["taux"]), 2),
        "inventions": n["pieges_100"]["inventions"] - a["pieges_100"]["inventions"],
        "refus_honnetes": n["pieges_100"]["refus_honnetes"] - a["pieges_100"]["refus_honnetes"],
        "raisonnement_pt": round(100 * (n["raisonnement_50"]["taux"] - a["raisonnement_50"]["taux"]), 2),
        "etendue_faits": n["etendue"]["faits"] - a["etendue"]["faits"],
        "verdict": None,
    }
    g = out["gain"]
    g["verdict"] = ("gain nul : aucun axe ne bouge" if
                    (g["exactitude_pt"] <= 0 and g["raisonnement_pt"] <= 0
                     and g["etendue_faits"] <= 0 and g["inventions"] >= 0)
                    else "gain mesuré")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="S25 : le nouveau double, son point zero, le gain")
    ap.add_argument("--rappeler", action="store_true")
    a = ap.parse_args()
    torch.set_num_threads(1)
    torch.backends.cudnn.deterministic = True
    if a.rappeler:
        rappeler()
        return

    t0 = time.perf_counter()
    e = election()["elu"]
    exam_fichier = "%s.json" % e["code"]
    exam = json.loads((S25 / "examen" / exam_fichier).read_text(encoding="utf-8"))
    questions = json.loads((S25 / "examen" / "questions.json").read_text(encoding="utf-8"))
    oracle = json.loads(ORACLE.read_text(encoding="utf-8"))
    paires = json.loads(PAIRES.read_text(encoding="utf-8"))
    monde25, vocab = charger_monde_et_vocab()

    lignes_s25 = lignes_corpus(oracle, paires)
    lignes_exa = lignes_examen(exam, questions)
    union, info = unir(lignes_s25, lignes_exa)
    relais = Relais(union)
    print("[N2] relais : %d questions (%d du corpus S25, %d ajoutees de l'examen) | "
          "%d divergences sur les questions communes"
          % (len(union), len(lignes_s25), info["ajoutees_de_l_examen"],
             info["divergences"]["n"]), flush=True)

    double = Double(relais, monde25, vocab, cerveau=None)
    carte = cartographier(double, union)
    carte["oracles"] = info
    write_json(S25 / "carte.json", carte)
    print("[N2] carte : %d/%d rejouees identiques (%s) routes %s"
          % (carte["rejouees_identiques"], carte["reponses_lues"], carte["verdict"],
             carte["portees_par"]))

    j = juger(double, union)
    print("[N3] juge : %d/%d (%s) routes %s"
          % (j["identiques"], j["n"], j["verdict"], j["routes"]), flush=True)
    for zone, bloc in j["par_zone"].items():
        print("       %-16s %3d/%-3d" % (zone, bloc["identiques"], bloc["n"]))
    if j["identiques"] != j["n"]:
        write_json(S25 / "echecs_point_zero.json", j)
        raise SystemExit("N3 : %d ecarts -- le double n'est pas livre" % len(j["ecarts"]))
    if j["routes"].get("copie") != j["n"]:
        raise SystemExit("D1 : %d reponses seulement viennent de la copie (%s)"
                         % (j["routes"].get("copie", 0), j["routes"]))

    sources = sources_point_zero(exam_fichier)
    etat = ecrire_point_zero(relais, j, vocab, sources, info)
    write_json(S25 / "juge_point_zero.json", {
        "schema": "numenia.s25.juge/1",
        "definition": "identite stricte mot-a-mot avec l'oracle du maitre elu",
        "n": j["n"], "identiques": j["identiques"], "taux": j["taux"],
        "ecarts": j["ecarts"], "par_zone": j["par_zone"], "par_source": j["par_source"],
        "routes": j["routes"], "verdict": j["verdict"],
        "empreinte": etat["empreinte"], "empreinte_relais": etat["empreinte_relais"],
        "professeur": {"nom": e["nom"], "tag": e["tag"], "code": e["code"]},
        "secondes": round(time.perf_counter() - t0, 2),
    })
    print("[N3] point zero gele : empreinte %s" % etat["empreinte"])

    gain = comparer(relais, monde25, vocab)
    gain["professeurs"] = {"ANCIEN": "Qwen2.5-0.5B-Instruct (S23/S24)",
                           "NOUVEAU": "%s" % e["nom"]}
    gain["secondes"] = round(time.perf_counter() - t0, 1)
    write_json(S25 / "gain.json", gain)
    print("[N4] %s" % gain["gain"]["verdict"])
    for nom, m in gain["mesures"].items():
        print("     %-8s corpus %3d/%d | pieges : %d inventions, %d refus, %d silences | "
              "raisonnement %d/%d | etendue %d/%d"
              % (nom, m["corpus_298"]["exact"], m["corpus_298"]["n"],
                 m["pieges_100"]["inventions"], m["pieges_100"]["refus_honnetes"],
                 m["pieges_100"]["silences"], m["raisonnement_50"]["correct"],
                 m["raisonnement_50"]["n"], m["etendue"]["faits"], m["etendue"]["n"]))
    print("[S25] %.1f s" % (time.perf_counter() - t0))


if __name__ == "__main__":
    main()
