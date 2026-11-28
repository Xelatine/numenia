#!/usr/bin/env python3
"""S24 phase 1 -- LE DOUBLE EXACT (298/298 au pas zero) ET SON POINT ZERO.

S23 avait trois organes et un ordre : refus -> copie -> regle -> tete. S24
change l'ORDRE, et c'est toute la session (D1) :

    copie -> refus -> regle -> tete

Chaque question du corpus recoit SA reponse d'oracle, copiee litteralement dans
le relais adressable, AVANT toute regle. Une regle ne s'applique que si aucune
reponse copiee n'existe : au pas zero, les 298 en ont une, donc aucune regle ne
parle sur le corpus. Le relais ne sert pas seulement aux 143 questions vues de
S23 : il porte les 298 -- les 32 entites tenues (le cerveau ne les a jamais
apprises) et les 4 questions hors vocabulaire comprises.

D2 -- L'INTERDICTION DE LA CORRECTION. Le relais copie la reponse officielle du
professeur, y compris quand il s'est trompe : 25 reponses du maitre s'ecartent
du monde (12 A-qr vues, 11 B-qr, 2 tenues) et sont copiees telles quelles.
« Fidele au maitre » prime sur « exact au monde » POUR CETTE VERSION.

D3 -- LE JUGE EST BINAIRE. Les 298 questions sont reposees au double et chaque
reponse est comparee MOT-A-MOT a l'oracle : 298/298 ou refus de livraison, avec
la liste des ecarts. Aucun pourcentage semantique, aucune ponderation.

D4 -- LE SNAPSHOT. L'etat complet du double (relais canonique + empreintes des
trois cerveaux, du vocabulaire, du monde et des paires) est gele dans
data/lab/s24/point-zero/, avec une empreinte sha256 unique. `--rappeler`
reconstruit le double DEPUIS CE FICHIER SEUL, verifie les empreintes et rejoue
le juge : le cerveau du premier jour reste interrogeable, bit-exact.

    python scripts/lab/s24_double.py             # construit, juge, gele
    python scripts/lab/s24_double.py --rappeler  # verifie le rappel bit-exact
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

from lab_common import write_json                                # noqa: E402
from repaired_mycelia import load_brain                          # noqa: E402
from s23_cerveau import TableMonde, charger as charger_s23       # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
S24 = LAB / "s24"
PZ = S24 / "point-zero"
REFUS = ["je", "ne", "sais", "pas"]
MAX_NEW = 8
SCHEMA_PZ = "numenia.s24.point-zero/1"
ROUTES = ("copie", "refus", "regle", "tete")


# ---------------------------------------------------------------------------
# Les empreintes (D4)
# ---------------------------------------------------------------------------
def sha256_fichier(chemin: Path) -> str:
    h = hashlib.sha256()
    h.update(Path(chemin).read_bytes())
    return h.hexdigest()


def canon(lignes: list[dict]) -> str:
    """La forme canonique du relais : une ligne par question, triee par id."""
    return "\n".join(
        "%s|%s|%s|%s|%s" % (l["id"], l["zone"], l["split"],
                            " ".join(l["question"]), " ".join(l["reponse"]))
        for l in lignes
    )


def sha256_texte(texte: str) -> str:
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Le relais adressable : la copie du maitre, avant toute regle
# ---------------------------------------------------------------------------
class Relais:
    """Question exacte -> reponse officielle du professeur, mot pour mot.

    L'ordre de lecture n'est pas un detail : ce dictionnaire est interroge
    AVANT les regles, et il porte les 298 paires (pas seulement celles que le
    cerveau a vues).
    """

    def __init__(self, lignes: list[dict]) -> None:
        self.lignes = sorted(lignes, key=lambda l: l["id"])
        self.table = {tuple(l["question"]): l for l in self.lignes}

    def route(self, question: list[str]) -> dict | None:
        return self.table.get(tuple(question))

    def compte(self) -> dict:
        zones = Counter((l["zone"], l["split"]) for l in self.lignes)
        return {
            "questions": len(self.lignes),
            "reponses_distinctes": len({tuple(l["reponse"]) for l in self.lignes}),
            "par_zone": {"%s/%s" % k: v for k, v in sorted(zones.items())},
            "ecarts_au_monde": sum(1 for l in self.lignes if not l["accord"]),
        }


def construire_relais(paires: list[dict], oracle: dict) -> Relais:
    officielles = {r["id"]: r for r in oracle["reponses"]}
    lignes = []
    for p in paires:
        r = officielles.get(p["id"])
        if r is None:
            raise SystemExit("oracle incomplet : aucune reponse pour %s" % p["id"])
        if r["question"] != p["question_texte"]:
            raise SystemExit("question incoherente pour %s : %r != %r"
                             % (p["id"], r["question"], p["question_texte"]))
        reponse = r["reponse_officielle"].split()
        if not reponse:
            raise SystemExit("reponse officielle vide pour %s" % p["id"])
        lignes.append({
            "id": p["id"], "zone": p["zone"], "split": p["split"],
            "question": list(p["question"]), "reponse": reponse,
            "texte_oracle": r["reponse_officielle"],
            "texte_brut": r["texte_brut"], "accord": bool(r["accord"]),
        })
    if len(lignes) != len(paires):
        raise SystemExit("relais incomplet : %d lignes pour %d paires"
                         % (len(lignes), len(paires)))
    if len({tuple(l["question"]) for l in lignes}) != len(lignes):
        raise SystemExit("deux questions identiques : le relais serait ambigu")
    return Relais(lignes)


# ---------------------------------------------------------------------------
# Le double : copie -> refus -> regle -> tete
# ---------------------------------------------------------------------------
class Double:
    """La version gelee : le relais parle en premier, les regles ensuite.

    La tete n'est la que pour les questions HORS corpus sans reponse copiee :
    elle ne peut jamais remplacer une reponse du maitre (D1).
    """

    def __init__(self, relais: Relais, monde: TableMonde, vocab: list[str],
                 cerveau=None) -> None:
        self.relais = relais
        self.monde = monde
        self.vocab = list(vocab)
        self.stoi = {w: i for i, w in enumerate(self.vocab)}
        self.cerveau = cerveau
        self.usage = Counter()

    @torch.no_grad()
    def tete(self, question: list[str], max_new: int = MAX_NEW) -> list[str]:
        if self.cerveau is None:
            return []
        if any(w not in self.stoi for w in question):
            # La question porte un mot que les poids n'ont jamais eu : la tete
            # ne peut pas l'encoder. On le dit par une reponse vide, jamais par
            # un mot invente.
            return []
        ids = ([self.stoi["[Q]"]] + [self.stoi[w] for w in question]
               + [self.stoi["[R]"]])
        x = torch.tensor([ids[-11:]], dtype=torch.long)
        _l, etat, _t = self.cerveau(x, grow=False, return_state=True)
        sortie: list[str] = []
        for _ in range(int(max_new)):
            logits = self.cerveau.predict(etat)[0].float()
            tok = int(logits.argmax())
            mot = self.vocab[tok]
            sortie.append(mot)
            if mot.endswith((".", "?")):
                break
            _l, etat, _t = self.cerveau(torch.tensor([[tok]], dtype=torch.long),
                                        state=etat, grow=False, return_state=True)
        return sortie

    def repondre(self, question: list[str], routes: tuple[str, ...] = ROUTES) -> dict:
        inconnus = [w for w in question if w not in self.stoi]
        if "copie" in routes:
            ligne = self.relais.route(question)
            if ligne is not None:
                self.usage["copie"] += 1
                return {"reponse": list(ligne["reponse"]), "route": "copie",
                        "detail": "%s (%s/%s)" % (ligne["id"], ligne["zone"],
                                                  ligne["split"]),
                        "ligne": ligne, "inconnus": inconnus, "raison": None}
        if "refus" in routes and inconnus:
            self.usage["refus"] += 1
            return {"reponse": list(REFUS), "route": "refus", "detail": None,
                    "ligne": None, "inconnus": inconnus,
                    "raison": ("mot(s) hors vocabulaire : %s ; regions muettes"
                               % ", ".join(inconnus))}
        if "regle" in routes:
            r = self.monde.route(question)
            if r is not None:
                self.usage["regle"] += 1
                return {"reponse": list(r[0]), "route": "regle", "detail": r[1],
                        "ligne": None, "inconnus": [], "raison": None}
        if "tete" in routes:
            self.usage["tete"] += 1
            return {"reponse": self.tete(question), "route": "tete", "detail": None,
                    "ligne": None, "inconnus": inconnus, "raison": None}
        self.usage["aucune"] += 1
        return {"reponse": [], "route": "aucune", "detail": None, "ligne": None,
                "inconnus": inconnus, "raison": None}


# ---------------------------------------------------------------------------
# Le juge D3 : binaire, mot-a-mot, sur les 298
# ---------------------------------------------------------------------------
def juger(double: Double, paires: list[dict], oracle: dict,
          routes: tuple[str, ...] | None = None) -> dict:
    officielles = {r["id"]: r["reponse_officielle"].split() for r in oracle["reponses"]}
    ecarts, identiques = [], 0
    par_zone = Counter()
    par_zone_ok = Counter()
    par_route = Counter()
    for p in paires:
        attendu = officielles[p["id"]]
        r = double.repondre(p["question"], routes=routes or ROUTES)
        par_route[r["route"]] += 1
        par_zone[(p["zone"], p["split"])] += 1
        if r["reponse"] == attendu:
            identiques += 1
            par_zone_ok[(p["zone"], p["split"])] += 1
        else:
            ecarts.append({"id": p["id"], "zone": p["zone"], "split": p["split"],
                           "question": p["question_texte"],
                           "attendu": " ".join(attendu),
                           "obtenu": " ".join(r["reponse"]),
                           "route": r["route"], "detail": r["detail"]})
    n = len(paires)
    return {
        "n": n, "identiques": identiques, "ecarts": ecarts,
        "taux": round(identiques / max(1, n), 4),
        "par_zone": {"%s/%s" % k: {"n": par_zone[k],
                                   "identiques": par_zone_ok[k],
                                   "taux": round(par_zone_ok[k] / max(1, par_zone[k]), 4)}
                     for k in sorted(par_zone)},
        "routes": dict(par_route),
        "verdict": "livre" if identiques == n else "refus de livraison",
    }


# ---------------------------------------------------------------------------
# Le point zero (D4)
# ---------------------------------------------------------------------------
SOURCES = ("paires.json", "oracle-qr.json", "vocab_v319.json", "monde.json",
           "cerveau_qr_seed1.pt", "cerveau_qr_seed2.pt", "cerveau_qr_seed3.pt")


def empreintes_sources() -> dict:
    sortie = {}
    for nom in SOURCES:
        chemin = S23 / nom
        if not chemin.exists():
            raise SystemExit("source absente : %s" % chemin)
        sortie[nom] = {"sha256": sha256_fichier(chemin), "octets": chemin.stat().st_size}
    return sortie


def empreinte_globale(empreinte_relais: str, sources: dict) -> str:
    """L'empreinte de l'etat complet : le relais + les fichiers du point zero."""
    bloc = "|".join([empreinte_relais] + ["%s:%s" % (nom, sources[nom]["sha256"])
                                          for nom in sorted(sources)])
    return sha256_texte(bloc)


def ecrire_point_zero(relais: Relais, juge: dict, vocab: list[str],
                      sources: dict) -> dict:
    empreinte_relais = sha256_texte(canon(relais.lignes))
    empreinte = empreinte_globale(empreinte_relais, sources)
    etat = {
        "schema": SCHEMA_PZ,
        "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("copie du maitre avant toute regle (D1) ; la correction est "
                   "interdite a ce pas (D2)"),
        "n": len(relais.lignes),
        "vocabulaire": len(vocab),
        "sources": sources,
        "relais": [dict(l) for l in relais.lignes],
        "empreinte_relais": empreinte_relais,
        "empreinte": empreinte,
        "juge": {"n": juge["n"], "identiques": juge["identiques"],
                 "taux": juge["taux"], "verdict": juge["verdict"],
                 "routes": juge["routes"]},
        "compte": relais.compte(),
        "rappel": ("`python scripts/lab/s24_double.py --rappeler` reconstruit le "
                   "double depuis ce fichier seul et rejoue le juge"),
    }
    write_json(PZ / "etat.json", etat)
    (PZ / "empreinte.txt").write_text(empreinte + "\n", encoding="utf-8")
    return etat


def rappeler() -> dict:
    """Reconstruit le double depuis le snapshot SEUL et verifie le bit-exact."""
    chemin = PZ / "etat.json"
    if not chemin.exists():
        raise SystemExit("point zero absent : lancer s24_double.py d'abord")
    etat = json.loads(chemin.read_text(encoding="utf-8"))
    if etat.get("schema") != SCHEMA_PZ:
        raise SystemExit("snapshot d'un autre schema : %r" % etat.get("schema"))
    ecarts = []
    for nom, vu in sorted(etat["sources"].items()):
        fichier = S23 / nom
        if not fichier.exists():
            ecarts.append("%s : fichier absent" % nom)
            continue
        actuel = sha256_fichier(fichier)
        if actuel != vu["sha256"]:
            ecarts.append("%s : %s != %s" % (nom, actuel[:12], vu["sha256"][:12]))
    if ecarts:
        raise SystemExit("point zero altere :\n  " + "\n  ".join(ecarts))
    relais = Relais(etat["relais"])
    empreinte_relais = sha256_texte(canon(relais.lignes))
    empreinte = empreinte_globale(empreinte_relais, etat["sources"])
    if empreinte != etat["empreinte"]:
        raise SystemExit("empreinte du relais differente : %s != %s"
                         % (empreinte[:16], etat["empreinte"][:16]))
    paires, oracle, vocab, monde_ = charger_s23()
    monde = TableMonde(monde_, vocab)
    double = Double(relais, monde, vocab, cerveau=None)
    j = juger(double, paires, oracle)
    print("[rappel] sources intactes (%d fichiers), empreinte %s"
          % (len(etat["sources"]), empreinte[:16]))
    print("[rappel] juge : %d/%d mot-a-mot, routes %s"
          % (j["identiques"], j["n"], j["routes"]))
    if j["identiques"] != j["n"]:
        raise SystemExit("le rappel ne redonne pas 298/298 : point zero non bit-exact")
    return {"empreinte": empreinte, "juge": j}


def main() -> None:
    ap = argparse.ArgumentParser(description="S24 : le double exact et son point zero")
    ap.add_argument("--rappeler", action="store_true",
                    help="verifie le snapshot sans rien reecrire")
    a = ap.parse_args()
    torch.set_num_threads(1)
    torch.backends.cudnn.deterministic = True
    if a.rappeler:
        rappeler()
        return

    t0 = time.perf_counter()
    paires, oracle, vocab, monde_ = charger_s23()
    monde = TableMonde(monde_, vocab)
    relais = construire_relais(paires, oracle)
    print("[D1] relais : %d questions copiees | %d reponses distinctes | ecarts au monde %d"
          % (relais.compte()["questions"], relais.compte()["reponses_distinctes"],
             relais.compte()["ecarts_au_monde"]), flush=True)

    double = Double(relais, monde, vocab, cerveau=None)
    juge = juger(double, paires, oracle)
    print("[D3] juge du pas zero : %d/%d (%s) | routes %s"
          % (juge["identiques"], juge["n"], juge["verdict"], juge["routes"]), flush=True)
    for zone, bloc in juge["par_zone"].items():
        print("       %-16s %3d/%-3d  %s" % (zone, bloc["identiques"], bloc["n"],
                                             "exact" if bloc["taux"] == 1.0 else "ECART"))
    if juge["ecarts"]:
        for e in juge["ecarts"][:20]:
            print("  ECART %s : attendu %r, obtenu %r (%s)"
                  % (e["id"], e["attendu"], e["obtenu"], e["route"]))
        write_json(S24 / "echecs_point_zero.json", juge)
        raise SystemExit("D3 : %d ecarts -- le double n'est pas livre"
                         % len(juge["ecarts"]))
    if juge["routes"].get("copie") != juge["n"]:
        raise SystemExit("D1 : %d reponses seulement viennent de la copie (%s)"
                         % (juge["routes"].get("copie", 0), juge["routes"]))

    sources = empreintes_sources()
    etat = ecrire_point_zero(relais, juge, vocab, sources)
    write_json(S24 / "juge_point_zero.json", {
        "schema": "numenia.s24.juge/1",
        "definition": ("identite stricte mot-a-mot avec l'oracle sur les 298 "
                       "questions ; binaire par question"),
        "n": juge["n"], "identiques": juge["identiques"], "taux": juge["taux"],
        "ecarts": juge["ecarts"], "par_zone": juge["par_zone"],
        "routes": juge["routes"], "verdict": juge["verdict"],
        "relais": relais.compte(), "empreinte": etat["empreinte"],
        "empreinte_relais": etat["empreinte_relais"],
        "secondes": round(time.perf_counter() - t0, 2),
    })
    print("[D4] point zero gele : data/lab/s24/point-zero/etat.json")
    print("     empreinte %s" % etat["empreinte"])
    print("[S24] 298/298 mot-a-mot (%.2f s)" % (time.perf_counter() - t0))


if __name__ == "__main__":
    main()
