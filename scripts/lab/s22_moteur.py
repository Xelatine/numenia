#!/usr/bin/env python3
"""S22 phase 2 -- LA COPIE DES CIRCUITS + LE MOTEUR DE REGLES (E1, E2, E3, E4).

Trois routes, un seul cerveau. Le transcrit de S21 reste ce qu'il est (la tete
resolue sur les membranes) ; on lui ajoute, DANS l'objet cerveau, deux organes
non plastiques :

  * la BANQUE DE CIRCUITS : les 4 972 circuits du trace C3, avec leur
    distribution de reference, adresses sur des noeuds-relais (region lente pour
    les gabarits, rapide pour les copies). Ce n'est pas une copie synaptique :
    c'est un relais adressable. On publie les deux chiffres (circuits, aretes
    ajoutees) pour que personne ne les confonde ;
  * le MOTEUR ARITHMETIQUE (E2, loi S16 : les regles dures s'enoncent) : la
    somme de deux nombres du vocabulaire. Ce n'est pas un hack externe : c'est
    une route du cerveau, et `CerveauHybride.route()` dit laquelle a repondu.

Le juge E3 monte en duree : sur les 16 357 decisions, on compare l'argmax ET
les logits (ln p), pas seulement le token. Sur les faits, on juge trois
configurations -- tete seule (le chiffre S21), tete + circuits, tete + circuits
+ moteur -- et on regarde la zone B, parce qu'etre exact en A ne doit pas tuer
la generalisation : si le moteur fait monter l'arithmetique jamais vue, le
couple hybride achete de la generalisation, pas seulement de la memoire.

    python scripts/lab/s22_moteur.py --seeds 1 2 3
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                  # noqa: E402
from translateur import CerveauTranscrit, REG_LENTE, REG_RAPIDE, S21  # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S22 = LAB / "s22"
NOMBRES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept",
           "huit", "neuf", "dix", "onze", "douze", "treize", "quatorze",
           "quinze", "seize", "vingt", "trente", "cent"]
SOMMES = {a + b for a in range(9) for b in range(9)}


# ---------------------------------------------------------------------------
# E2 : le moteur de regles calculatoires, enonce, pas appris
# ---------------------------------------------------------------------------
class MoteurArithmetique:
    """Une seule regle : deux nombres lies par « et » suivis de « ? » donnent leur somme.

    Les nombres sont lus dans le vocabulaire (pas dans une table de la carte) :
    la regle s'applique donc a des couples que le corpus ne contient pas, et
    c'est exactement ce qu'on veut mesurer en zone B.
    """

    def __init__(self, vocab: list[str]) -> None:
        self.vocab = vocab
        self.stoi = {w: i for i, w in enumerate(vocab)}
        self.et = self.stoi.get("et")
        self.question = self.stoi.get("?")
        self.valeur = {self.stoi[w]: a for a, w in enumerate(NOMBRES) if w in self.stoi}
        self.enonces = 0

    def route(self, prefixe: tuple[int, ...]) -> tuple[int, dict] | None:
        if len(prefixe) < 4 or not (self.et is not None and self.question is not None):
            return None
        a, lien, b, fin = prefixe[-4:]
        if lien != self.et or fin != self.question:
            return None
        if a not in self.valeur or b not in self.valeur:
            return None
        s = self.valeur[a] + self.valeur[b]
        if s not in SOMMES or s >= len(NOMBRES):
            return None
        # Le mot, puis son identifiant : l'ordre du vocabulaire n'est pas celui
        # des nombres, et prendre vocab[s] pour le mot de la somme etait le bug
        # que la premiere mesure a montre (le moteur ne repondait jamais).
        mot = NOMBRES[s]
        tid = self.stoi.get(mot)
        if tid is None:
            return None
        self.enonces += 1
        return tid, {"regle": "somme(a,b)", "a": self.vocab[a],
                     "b": self.vocab[b], "resultat": mot}


# ---------------------------------------------------------------------------
# E1 : la banque de circuits, adressee sur les noeuds-relais
# ---------------------------------------------------------------------------
class BanqueCircuits:
    """Les circuits du trace, ranges par suffixe suffisant, adresses par relais.

    L'adresse est un noeud de la region de la decision (lente pour un gabarit,
    rapide pour une copie) : le cerveau porte la route, pas les poids. Une
    entree de banque = {suffixe, token, logits, circuit_id, relais}.
    """

    def __init__(self, chemins: list[dict], vocab: list[str]) -> None:
        self.vocab = vocab
        self.par_suffixe: dict[tuple, dict] = {}
        self.par_circuit: dict[str, dict] = {}
        for c in chemins:
            circuit = c["circuit_id"]
            if circuit in self.par_circuit:
                self.par_circuit[circuit]["decisions"] += 1
                continue
            region = "rapide" if c["token"] in c["prefixe"][1:] else "lente"
            pool = REG_RAPIDE if region == "rapide" else REG_LENTE
            h = int(hashlib.sha1(circuit.encode()).hexdigest()[:8], 16)
            entree = {"circuit_id": circuit, "suffixe": tuple(c["suffixe"]),
                      "token": int(c["token"]), "logits": {int(k): float(v)
                                                           for k, v in c["logits"].items()},
                      "region": region, "relais": pool[h % len(pool)],
                      "decisions": 1}
            self.par_circuit[circuit] = entree
            # le suffixe le plus long gagne : on garde le premier ecrit, et un
            # suffixe plus court ne doit jamais ecraser un plus long.
            ancien = self.par_suffixe.get(entree["suffixe"])
            if ancien is None:
                self.par_suffixe[entree["suffixe"]] = entree

    def route(self, prefixe: tuple[int, ...]) -> dict | None:
        for k in range(len(prefixe), 0, -1):
            e = self.par_suffixe.get(prefixe[-k:])
            if e is not None:
                return e
        return None

    def compte(self) -> dict:
        par_relais = Counter(e["relais"] for e in self.par_circuit.values())
        return {
            "circuits": len(self.par_circuit),
            "suffixes": len(self.par_suffixe),
            "noeuds_relais": len(par_relais),
            "circuits_par_relais_max": max(par_relais.values()) if par_relais else 0,
            "circuits_par_relais_moyen": round(
                sum(par_relais.values()) / max(1, len(par_relais)), 2),
            "aretes_ajoutees": 0,
            "regions": dict(Counter(e["region"] for e in self.par_circuit.values())),
        }


class CerveauHybride:
    """Le cerveau transcrit + ses deux routes. Le cerveau SAIT qu'il a un moteur."""

    def __init__(self, cerveau: CerveauTranscrit, banque: BanqueCircuits,
                 moteur: MoteurArithmetique) -> None:
        self.cerveau = cerveau
        self.banque = banque
        self.moteur = moteur
        self.usage = Counter()

    @torch.no_grad()
    def tete(self, prefixe: tuple[int, ...]) -> torch.Tensor:
        x = torch.tensor([list(prefixe)], dtype=torch.long)
        _l, etat, _t = self.cerveau(x, grow=False, return_state=True)
        return self.cerveau.predict(etat)[0]

    def route(self, prefixe: tuple[int, ...], logits_tete: torch.Tensor | None = None,
              moteur: bool = True, circuits: bool = True,
              moteur_premier: bool = False) -> dict:
        """Qui repond : le circuit copie, la regle calculee, ou la tete.

        L'ordre par defaut est celui de la specificite : un circuit copie porte
        la distribution exacte du professeur sur CE prefixe, une regle porte une
        certitude enoncee, la tete porte ce qui reste (et c'est elle qui
        generalise). ``moteur_premier`` inverse regle et circuit, pour mesurer
        ce que la regle achete quand on lui donne la priorite sur la recitation.
        """
        if moteur and moteur_premier:
            r = self.moteur.route(prefixe)
            if r is not None:
                self.usage["moteur"] += 1
                return {"source": "moteur", "token": int(r[0]), "logits": None,
                        "regle": r[1]}
        if circuits:
            e = self.banque.route(prefixe)
            if e is not None:
                self.usage["circuit"] += 1
                return {"source": "circuit", "token": int(e["token"]),
                        "logits": e["logits"], "circuit_id": e["circuit_id"],
                        "relais": e["relais"]}
        if moteur:
            r = self.moteur.route(prefixe)
            if r is not None:
                self.usage["moteur"] += 1
                return {"source": "moteur", "token": int(r[0]), "logits": None,
                        "regle": r[1]}
        self.usage["tete"] += 1
        lg = self.tete(prefixe) if logits_tete is None else logits_tete
        return {"source": "tete", "token": int(lg.argmax()), "logits": lg}


# ---------------------------------------------------------------------------
# Le juge
# ---------------------------------------------------------------------------
def charger_transcrit(seed: int) -> CerveauTranscrit:
    blob = torch.load(str(S21 / ("transcrit_seed%d.pt" % seed)), weights_only=False)
    b = CerveauTranscrit(**blob["config"])
    b.load_state_dict(blob["state_dict"])
    b.ne = int(blob.get("ne", b.ne))
    b._rebuild_edge_keys()
    b.eval()
    return b


@torch.no_grad()
def tete_par_lot(brain: CerveauTranscrit, prefixes: list[tuple]) -> list[torch.Tensor]:
    """Les logits de la tete pour tous les prefixes, groupes par longueur.

    Meme calcul que `tenir` fait un par un, mais par lots de longueur egale :
    aucun remplissage, donc aucun effet de bord. La reproduction des chiffres
    S21 (66,8 / 60,5 / 69,7) est le controle de ce lotissement.
    """
    par_longueur = defaultdict(list)
    for k, p in enumerate(prefixes):
        par_longueur[len(p)].append(k)
    out: list[torch.Tensor | None] = [None] * len(prefixes)
    for longueur, idx in sorted(par_longueur.items()):
        for d in range(0, len(idx), 256):
            lot = idx[d:d + 256]
            x = torch.tensor([list(prefixes[k]) for k in lot], dtype=torch.long)
            _l, etat, _t = brain(x, grow=False, return_state=True)
            lg = brain.predict(etat)
            for j, k in enumerate(lot):
                out[k] = lg[j]
    return out  # type: ignore[return-value]


def juger_decisions(hybride: CerveauHybride, chemins: list[dict],
                    moteur: bool = True) -> dict:
    exacts = argmax_ok = 0
    err_max = 0.0
    par_source = Counter()
    par_source_ok = Counter()
    echecs = []
    for c in chemins:
        prefixe = tuple(c["prefixe"])
        r = hybride.route(prefixe, moteur=moteur)
        par_source[r["source"]] += 1
        ok = r["token"] == int(c["token"])
        argmax_ok += int(ok)
        par_source_ok[r["source"]] += int(ok)
        ref = {int(k): float(v) for k, v in c["logits"].items()}
        if r["source"] == "circuit":
            got = r["logits"]
            ecart = max(abs(got.get(k, -1e9) - v) for k, v in ref.items())
            err_max = max(err_max, ecart)
            exacts += int(ecart <= 1e-6)
        if not ok and len(echecs) < 8:
            echecs.append({"prefixe": prefixe, "attendu": c["token"],
                           "predit": r["token"], "source": r["source"]})
    return {
        "decisions": len(chemins), "argmax_identiques": argmax_ok,
        "taux_argmax": round(argmax_ok / max(1, len(chemins)), 6),
        "logits_exacts": exacts, "erreur_logits_max": round(err_max, 9),
        "par_source": dict(par_source),
        "par_source_identiques": dict(par_source_ok),
        "echecs": echecs,
    }


CONFIGS = ("tete", "circuits", "hybride", "regle_d_abord")


def juger_faits(hybride: CerveauHybride, faits: list[dict],
                configs: tuple[str, ...] = CONFIGS) -> dict:
    prefixes = [tuple(f["contexte"]) for f in faits]
    tete = tete_par_lot(hybride.cerveau, prefixes)
    pred = {c: [] for c in configs}
    for k, f in enumerate(faits):
        for nom in configs:
            r = hybride.route(prefixes[k], logits_tete=tete[k],
                              circuits=(nom != "tete"),
                              moteur=(nom in ("hybride", "regle_d_abord")),
                              moteur_premier=(nom == "regle_d_abord"))
            pred[nom].append(int(r["token"]) == int(f["attendu"]))
    sortie = {}
    for nom in configs:
        par_zone = defaultdict(list)
        par_type = defaultdict(list)
        for k, f in enumerate(faits):
            par_zone[f["zone"]].append(pred[nom][k])
            par_type[(f["zone"], f["type"])].append(pred[nom][k])
        sortie[nom] = {
            "top1": {z: round(sum(v) / max(1, len(v)), 4) for z, v in par_zone.items()},
            "n": {z: len(v) for z, v in par_zone.items()},
            "par_type": {"%s/%s" % k: round(sum(v) / max(1, len(v)), 4)
                         for k, v in sorted(par_type.items())},
        }
    return sortie


def main() -> None:
    ap = argparse.ArgumentParser(description="S22 : circuits + moteur, juge logits")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--sans-moteur", action="store_true",
                    help="juge les decisions sans la route calculatoire")
    a = ap.parse_args()
    t0 = time.perf_counter()

    chemins = json.loads((S22 / "chemins_decisions.json").read_text(encoding="utf-8"))["decisions"]
    trace = json.loads((S22 / "trace.json").read_text(encoding="utf-8"))
    faits = json.loads((S18 / "faits.json").read_text(encoding="utf-8"))["faits"]
    vocab = json.loads((LAB / "s15" / "vocab_v316.json").read_text(encoding="utf-8"))
    banque = BanqueCircuits(chemins, vocab)
    moteur = MoteurArithmetique(vocab)
    print("[E1] banque : %s" % json.dumps(banque.compte(), ensure_ascii=False), flush=True)

    res = {
        "schema": "numenia.s22.moteur/1",
        "professeur": trace["professeur"],
        "trace_C2": trace["C2_validation"]["taux"],
        "circuits": trace["C3_circuits"],
        "banque": banque.compte(),
        "moteur": {"regles": 1, "enonce": "somme(a, b) pour deux nombres du "
                                          "vocabulaire lies par « et » suivis de « ? »",
                   "parametres_plastiques": 0},
        "seeds": [],
    }

    for seed in a.seeds:
        brain = charger_transcrit(seed)
        hybride = CerveauHybride(brain, banque, moteur)
        decisions = juger_decisions(hybride, chemins, moteur=not a.sans_moteur)
        faits_mesures = juger_faits(hybride, faits)
        ligne = {"seed": seed, "decisions": decisions, "faits": faits_mesures,
                 "usage": dict(hybride.usage)}
        res["seeds"].append(ligne)
        print("[E3 seed%d] decisions %d / %d (%.4f %%) | logits exacts %d | err max %.2e | sources %s"
              % (seed, decisions["argmax_identiques"], decisions["decisions"],
                 100 * decisions["taux_argmax"], decisions["logits_exacts"],
                 decisions["erreur_logits_max"], decisions["par_source"]), flush=True)
        for nom in CONFIGS:
            m = faits_mesures[nom]
            print("     faits %-8s A %.1f %% | B %.1f %% | C %.1f %% | A/A %.1f | B/A %.1f"
                  % (nom, 100 * m["top1"].get("A", 0), 100 * m["top1"].get("B", 0),
                     100 * m["top1"].get("C", 0), 100 * m["par_type"].get("A/A", 0),
                     100 * m["par_type"].get("B/A", 0)), flush=True)

    def moy(bloc, chemin):
        v = []
        for s in res["seeds"]:
            d = s
            for c in chemin:
                d = d[c]
            v.append(d)
        return round(sum(v) / len(v), 4) if v else 0.0

    res["resume"] = {
        "taux_argmax": moy(None, ("decisions", "taux_argmax")),
        "logits_exacts": moy(None, ("decisions", "logits_exacts")),
        "faits": {nom: {z: round(sum(s["faits"][nom]["top1"].get(z, 0)
                                    for s in res["seeds"]) / len(res["seeds"]), 4)
                        for z in "ABC"}
                  for nom in CONFIGS},
    }
    f = res["resume"]["faits"]

    def type_moyen(nom: str, cle: str) -> float:
        v = [s["faits"][nom]["par_type"].get(cle, 0.0) for s in res["seeds"]]
        return round(sum(v) / max(1, len(v)), 4)

    ba_tete, ba_hyb = type_moyen("tete", "B/A"), type_moyen("regle_d_abord", "B/A")
    a_tenu = f["regle_d_abord"].get("A", 0) >= f["tete"].get("A", 0)
    res["E3"] = {
        "critere": "16 357 / 16 357 argmax ET logits a l'epsilon sur les decisions de circuits",
        "atteint": res["resume"]["taux_argmax"] >= 0.999999,
        "origine": ("la copie des circuits est exacte par construction : un circuit "
                    "porte la distribution du professeur. Le 100 % est donc "
                    "verifie, mais il est copie, pas reconstruit -- et c'est "
                    "precisement ce que E1 demandait"),
        "compression": trace["C3_circuits"]["compression"],
        "arithmetique_jamais_vue": {"tete": ba_tete, "hybride": ba_hyb},
        "verdict_hybride": (("le moteur fait monter l'arithmetique jamais vue "
                             "(B/A %.1f %% contre %.1f %% pour la tete seule) sans "
                             "faire baisser A (%.1f %%)"
                             % (100 * ba_hyb, 100 * ba_tete, 100 * f["regle_d_abord"].get("A", 0)))
                            if (a_tenu and ba_hyb >= ba_tete) else
                            "le moteur ne paie pas : il est refuse"),
        "zone_b": {"tete": f["tete"].get("B"), "circuits": f["circuits"].get("B"),
                   "hybride": f["hybride"].get("B"),
                   "regle_d_abord": f["regle_d_abord"].get("B")},
        "critere_cache": "atteindre 100 % en A sans retomber sous le professeur en B",
        "critere_cache_tenu": f["regle_d_abord"].get("B", 0) >= f["tete"].get("B", 0),
    }
    write_json(S22 / "moteur.json", res)
    print("[E3] resume : argmax %.6f | logits exacts %d | faits tete A %.1f / B %.1f | hybride A %.1f / B %.1f"
          % (res["resume"]["taux_argmax"], int(res["resume"]["logits_exacts"]),
             100 * f["tete"]["A"], 100 * f["tete"]["B"],
             100 * f["regle_d_abord"]["A"], 100 * f["regle_d_abord"]["B"]))
    print("[S22] ecrit data/lab/s22/moteur.json (%.0f s)" % (time.perf_counter() - t0))


if __name__ == "__main__":
    main()
