#!/usr/bin/env python3
"""S23 phase 3 -- LE CERVEAU Q&R : format [Q]/[R], copie, regles, juge (C1-C4).

Trois organes, comme en S22, et une seule difference : la tache.

  * le RECEVEUR lit un flux ou la question est un contexte ETIQUETE
    ([Q] ... [R] ...) : il apprend la forme d'un echange, pas la suite d'une
    phrase. C'est la seule variable architecturale de la session (C1) ;
  * la BANQUE DE REPONSES copie la table de l'oracle : une question exacte ->
    la reponse que le professeur a donnee (le relais adressable de S22, porte
    sur des paires) ;
  * les REGLES ENONCEES (loi S16 : les regles dures s'enoncent) repondent a ce
    que la copie ne peut pas : une question REFORMULEE, une somme enoncee
    autrement, un fait absent du monde (refus honnete).

LE JUGE (C3) mesure trois choses separees, parce qu'elles ne valent pas pareil :

    A-qr copie    la question exacte a ete apprise : exact, mais copie
    A-qr hors copie  une entite tenue, jamais copiee : le cerveau doit REFUSER
    B-qr          une reformulation jamais vue : la ou une table ne peut rien
    refus         un mot hors couverture : « je ne sais pas » + region muette

    python scripts/lab/s23_cerveau.py --seeds 1 2 3 --steps 600
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import set_seed, write_json                    # noqa: E402
from repaired_mycelia import load_brain, save_brain            # noqa: E402
import s15_vie as V                                            # noqa: E402
import s18_echelle as E                                        # noqa: E402

LAB = ROOT / "data" / "lab"
S23 = LAB / "s23"
SEQ = 12
NODES, EDGES = 64, 600
MAX_NEW = 8
REFUS = ["je", "ne", "sais", "pas"]


def charger() -> tuple[list[dict], dict, list[str], dict]:
    paires = json.loads((S23 / "paires.json").read_text(encoding="utf-8"))["paires"]
    oracle = json.loads((S23 / "oracle-qr.json").read_text(encoding="utf-8"))
    vocab = json.loads((S23 / "vocab_v319.json").read_text(encoding="utf-8"))
    monde = json.loads((S23 / "monde.json").read_text(encoding="utf-8"))
    return paires, oracle, vocab, monde


# ---------------------------------------------------------------------------
# La table du monde (les regles la lisent, elles ne l'apprennent pas)
# ---------------------------------------------------------------------------
class TableMonde:
    """Entite -> lieu, verbe, temps ; et les index inverses que les regles exigent.

    Seules les entites VUES y sont : une entite tenue n'a pas de ligne, et c'est
    ce qui rend le refus mesurable au lieu d'etre une intention.
    """

    def __init__(self, monde: dict, vocab: list[str]) -> None:
        self.vocab = vocab
        self.stoi = {w: i for i, w in enumerate(vocab)}
        self.entites = [e for e in monde["entites"] if e["k"] % 5 != 4]
        self.par_nom = {(e["art"], e["nom"]): e for e in self.entites}
        self.par_verbe = {e["verbe"]: e for e in self.entites}
        self.par_couple = {(e["verbe"], tuple(e["lieu"])): e for e in self.entites}
        self.nombres = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept",
                        "huit", "neuf", "dix", "onze", "douze", "treize", "quatorze",
                        "quinze", "seize", "vingt", "trente", "cent"]

    def _ids(self, mots: list[str]) -> list[int]:
        return [self.stoi[m] for m in mots]

    def _entite(self, question: list[str]) -> dict | None:
        for i in range(len(question) - 1):
            e = self.par_nom.get((question[i], question[i + 1]))
            if e is not None:
                return e
        return None

    def route(self, question: list[str]) -> tuple[list[str], str] | None:
        """Une regle enoncee repond, ou ne repond pas. Jamais d'approximation."""
        q = list(question)
        # -- la somme : « a et b ? » ou « combien a et b ? » ------------------
        if len(q) >= 4 and q[-1] == "?" and q[-3] == "et" and q[-4] in self.nombres:
            a = self.nombres.index(q[-4])
            if q[-2] in self.nombres:
                b = self.nombres.index(q[-2])
                if a + b < len(self.nombres):
                    return [self.nombres[a + b]], "somme(%s,%s)" % (q[-4], q[-2])
        if len(q) >= 5 and q[0] == "combien" and q[-1] == "?" and q[-3] == "et":
            if q[-4] in self.nombres and q[-2] in self.nombres:
                a, b = self.nombres.index(q[-4]), self.nombres.index(q[-2])
                if a + b < len(self.nombres):
                    return [self.nombres[a + b]], "somme(%s,%s)" % (q[-4], q[-2])
        # -- « qui <verbe> <lieu> ? » ---------------------------------------
        if len(q) >= 5 and q[0] == "qui" and q[-1] == "?":
            verbe, lieu = q[1], tuple(q[2:-1])
            e = self.par_couple.get((verbe, lieu))
            if e is not None:
                return [e["art"], e["nom"] + "."], "couple(%s,%s)" % (verbe, " ".join(lieu))
            # Un couple absent du monde n'a pas de reponse : refuser est le
            # seul comportement honnete, que le verbe soit connu ou non.
            return list(REFUS), "couple absent du monde"
        # -- « ... quand ? » et « quand <verbe> <entite> ? » ------------------
        if q and q[-1] == "?" and q[-2] == "quand":
            e = self._entite(q)
            if e is not None:
                return list(e["temps"]), "temps(%s)" % e["entite"]
        if len(q) >= 5 and q[0] == "quand" and q[-1] == "?":
            e = self._entite(q)
            if e is not None and e["verbe"] == q[1]:
                return list(e["temps"]), "temps(%s)" % e["entite"]
        # -- « où est <entite> ? » / « <entite> est où ? » --------------------
        if q[:1] == ["où"] and q[1:2] == ["est"]:
            e = self._entite(q)
            if e is not None:
                return list(e["lieu"]), "lieu(%s)" % e["entite"]
            if self._nom_inconnu(q):
                return list(REFUS), "entite hors du monde"
        if q[-3:-1] == ["est", "où"] or q[-3:-1] == ["est", "ou"]:
            e = self._entite(q)
            if e is not None:
                return list(e["lieu"]), "lieu(%s)" % e["entite"]
            if self._nom_inconnu(q):
                return list(REFUS), "entite hors du monde"
        # -- « où <verbe> <entite> ? » / « et il <verbe> où ? » ---------------
        if q[:1] == ["où"] and len(q) >= 4:
            e = self._entite(q)
            if e is not None and e["verbe"] == q[1]:
                return list(e["lieu"]), "lieu_verbe(%s)" % e["entite"]
        if q[-2:] == ["où", "?"]:
            # « <entite> <verbe> où ? » : l'entite nommee porte le verbe.
            e = self._entite(q)
            if e is not None and e["verbe"] in q:
                return list(e["lieu"]), "lieu_verbe(%s)" % e["entite"]
        # -- le filet : une entite du vocabulaire absente de la table ----------
        # Les entites tenues passent ici : le cerveau ne les a jamais recues,
        # il doit le dire au lieu de deviner.
        if self._nom_inconnu(q):
            return list(REFUS), "entite hors du monde"
        return None

    def _nom_inconnu(self, q: list[str]) -> bool:
        """La question nomme une entite du vocabulaire absente de la table."""
        for i in range(len(q) - 1):
            if q[i] in ("le", "la") and q[i + 1] not in ("table.", "chaise.", "route.",
                                                         "montagne.", "mer.", "rivière.",
                                                         "forêt.", "ville.", "village.",
                                                         "chambre.", "jardin.", "maison."):
                if (q[i], q[i + 1]) not in self.par_nom:
                    return True
        return False


class BanqueReponses:
    """La table copiee : question exacte -> reponse officielle du professeur."""

    def __init__(self, paires: list[dict], oracle: dict, stoi: dict) -> None:
        officielles = {r["id"]: r["reponse_officielle"] for r in oracle["reponses"]}
        self.table: dict[tuple, list[str]] = {}
        for p in paires:
            if p["zone"] != "A-qr" or p["split"] != "vue":
                continue
            rep = officielles.get(p["id"])
            if rep is None:
                continue
            self.table[tuple(p["question"])] = rep.split()

    def route(self, question: list[str]) -> list[str] | None:
        return self.table.get(tuple(question))

    def compte(self) -> dict:
        return {"questions": len(self.table),
                "reponses_distinctes": len({tuple(v) for v in self.table.values()})}


# ---------------------------------------------------------------------------
# Le cerveau Q&R : refus -> copie -> regle -> tete
# ---------------------------------------------------------------------------
class CerveauQR:
    def __init__(self, cerveau, banque: BanqueReponses, monde: TableMonde,
                 vocab: list[str]) -> None:
        self.cerveau = cerveau
        self.banque = banque
        self.monde = monde
        self.vocab = vocab
        self.stoi = {w: i for i, w in enumerate(vocab)}
        self.usage = Counter()

    @torch.no_grad()
    def tete(self, question: list[str], max_new: int = MAX_NEW) -> list[str]:
        ids = [self.stoi["[Q]"]] + [self.stoi[w] for w in question] + [self.stoi["[R]"]]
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

    def repondre(self, question: list[str], routes: tuple[str, ...] =
                 ("refus", "copie", "regle", "tete")) -> dict:
        inconnus = [w for w in question if w not in self.stoi]
        if "refus" in routes and inconnus:
            self.usage["refus"] += 1
            return {"reponse": list(REFUS), "route": "refus", "detail": None,
                    "inconnus": inconnus,
                    "raison": "mot(s) hors vocabulaire : %s ; regions muettes"
                              % ", ".join(inconnus)}
        if "copie" in routes:
            r = self.banque.route(question)
            if r is not None:
                self.usage["copie"] += 1
                return {"reponse": list(r), "route": "copie", "detail": None,
                        "inconnus": []}
        if "regle" in routes:
            r = self.monde.route(question)
            if r is not None:
                self.usage["regle"] += 1
                return {"reponse": list(r[0]), "route": "regle", "detail": r[1],
                        "inconnus": []}
        if "tete" not in routes:
            self.usage["aucune"] += 1
            return {"reponse": [], "route": "aucune", "detail": None,
                    "inconnus": []}
        self.usage["tete"] += 1
        return {"reponse": self.tete(question), "route": "tete", "detail": None,
                "inconnus": []}


# ---------------------------------------------------------------------------
# Le corpus d'entrainement [Q]/[R] (meme contrat que S18)
# ---------------------------------------------------------------------------
class CorpusQR:
    def __init__(self, chemin: Path) -> None:
        blob = json.loads(Path(chemin).read_text(encoding="utf-8"))
        self.vocab = int(blob["vocab"])
        rows = [f for f in blob["fenetres"] if f.get("split") == "train"]
        self.rows = rows
        self.train = torch.tensor([f["ids"] for f in rows], dtype=torch.long)
        self.types = [str(f.get("famille", "?")) for f in rows]

    @property
    def vocab_size(self) -> int:
        return self.vocab

    def batch(self, size: int, split: str = "train", generator=None):
        idx = torch.randint(0, int(self.train.shape[0]), (int(size),), generator=generator)
        x = self.train[idx]
        return x, x

    def fixed(self, count: int, split: str = "val"):
        return [(self.train[i:i + 1], self.train[i:i + 1])
                for i in range(min(int(count), int(self.train.shape[0])))]

    def targets(self, x: torch.Tensor) -> torch.Tensor:
        return x


def entrainer(seed: int, steps: int):
    chemin = S23 / ("cerveau_qr_seed%d.pt" % seed)
    if chemin.exists():
        blob = torch.load(str(chemin), weights_only=False)
        if int(blob.get("seeds23", -1)) == int(steps):
            print("[seed%d] receveur deja entraine (%d pas) : repris" % (seed, steps))
            return load_brain(chemin), {"best_step": steps, "repris": True}
    professeur = S23 / "professeur_qr.json"
    corpus = CorpusQR(professeur)
    brain = E.construire(corpus.vocab_size, seed)
    t0 = time.perf_counter()
    brain, trained = V.entrainer(professeur, seed, steps, brain=brain, corpus=corpus,
                                 arret="aucun", log_every=200)
    save_brain(chemin, brain, step=trained["best_step"],
               extra={"type": "brain", "canal": "S23 Q&R", "seed": seed,
                      "seeds23": int(steps), "professeur": "professeur_qr.json"})
    print("[seed%d] entraine en %.0f s (%d pas)" % (seed, time.perf_counter() - t0, steps))
    return load_brain(chemin), trained


def mesurer(cerveau: CerveauQR, paires: list[dict], oracle: dict,
            routes: tuple[str, ...] | None = None) -> dict:
    officielles = {r["id"]: r["reponse_officielle"].split() for r in oracle["reponses"]}
    par_zone, par_type, par_route = defaultdict(list), defaultdict(list), defaultdict(list)
    exact_oracle, exact_monde = [], []
    echecs = []
    for p in paires:
        # Une entite TENUE n'a jamais ete donnee au cerveau : le comportement
        # correct n'est pas la reponse du monde, c'est le REFUS (savoir absent).
        # Compter l'inverse punirait le cerveau d'etre honnete.
        # L'arithmetique tenue reste une regle enoncee : elle se calcule, elle
        # ne recite pas. Seul un FAIT D'ENTITE tenu doit etre refuse.
        attendu = (list(REFUS)
                   if (p["zone"] == "A-qr" and p["split"] == "tenue"
                       and p["type"] != "somme")
                   else officielles.get(p["id"], list(REFUS)))
        r = cerveau.repondre(p["question"], routes=routes or
                             ("refus", "copie", "regle", "tete"))
        ok_o = list(r["reponse"]) == list(attendu)
        ok_m = list(r["reponse"]) == list(p["reponse"])
        exact_oracle.append(ok_o)
        exact_monde.append(ok_m)
        par_zone[(p["zone"], p["split"])].append(ok_o)
        par_type[(p["zone"], p["type"])].append(ok_o)
        par_route[r["route"]].append(ok_o)
        if not ok_o and len(echecs) < 12:
            echecs.append({"id": p["id"], "zone": p["zone"], "type": p["type"],
                           "question": p["question_texte"],
                           "attendu": " ".join(attendu),
                           "obtenu": " ".join(r["reponse"]), "route": r["route"],
                           "detail": r["detail"]})
    return {
        "n": len(paires),
        "exact_oracle": round(sum(exact_oracle) / max(1, len(exact_oracle)), 4),
        "exact_monde": round(sum(exact_monde) / max(1, len(exact_monde)), 4),
        "par_zone": {"%s/%s" % k: {"taux": round(sum(v) / max(1, len(v)), 4), "n": len(v)}
                     for k, v in sorted(par_zone.items())},
        "par_type": {"%s/%s" % k: {"taux": round(sum(v) / max(1, len(v)), 4), "n": len(v)}
                     for k, v in sorted(par_type.items())},
        "par_route": {"%s" % k: {"taux": round(sum(v) / max(1, len(v)), 4), "n": len(v)}
                      for k, v in sorted(par_route.items())},
        "echecs": echecs,
    }


def juger(cerveau: CerveauQR, paires: list[dict], oracle: dict) -> dict:
    """Le juge C3 : A-qr copie, A-qr tenue, B-qr, refus -- chacun son chiffre."""
    a_vue = [p for p in paires if p["zone"] == "A-qr" and p["split"] == "vue"]
    a_tenue = [p for p in paires if p["zone"] == "A-qr" and p["split"] == "tenue"]
    b_qr = [p for p in paires if p["zone"] == "B-qr"]
    refus = [p for p in paires if p["zone"] == "refus"]
    res = {
        "A_qr_copie": mesurer(cerveau, a_vue, oracle),
        "A_qr_hors_copie": mesurer(cerveau, a_tenue, oracle),
        "B_qr": mesurer(cerveau, b_qr, oracle),
        "refus": mesurer(cerveau, refus, oracle),
        "tete_seule": mesurer(cerveau, a_vue, oracle, routes=("tete",)),
        # Ce que les POIDS seuls font sur une reformulation : le chiffre qui
        # empeche de confondre « une regle ecrite » et « une competence apprise ».
        "tete_seule_B": mesurer(cerveau, b_qr, oracle, routes=("tete",)),
        "usage": dict(cerveau.usage),
    }
    return res


def temoin_b(paires: list[dict], vocab: list[str]) -> dict:
    """Le temoin B/seed1 (S8) : un cerveau qui n'a jamais vu une paire Q&R.

    Sans lui, un score eleve ne prouve rien : il faut le chiffre d'un cerveau de
    meme taille qui n'a pas vecu la tache. C'est la loi 0 du projet.
    """
    from chat_vivant import corpus_pour, fichier_pour, generer
    chemin = fichier_pour("trad_B", 1)
    if not chemin.exists():
        return {"disponible": False, "raison": "fichier absent : %s" % chemin.name}
    brain = load_brain(chemin)
    # Le temoin a son PROPRE vocabulaire (312 symboles, S8) : on le mesure dans
    # le sien, sans lui donner des jetons qu'il n'a jamais eus. Une question
    # qu'il ne peut pas encoder est comptee fausse, et le nombre est publie.
    corpus = corpus_pour("trad_B")
    a_vue = [p for p in paires if p["zone"] == "A-qr" and p["split"] == "vue"][:200]
    officielles = {r["id"]: r["reponse_officielle"].split()
                   for r in json.loads((S23 / "oracle-qr.json").read_text(encoding="utf-8"))["reponses"]}
    stoi = {w: i for i, w in enumerate(corpus.vocab)}
    ok = hors = 0
    for p in a_vue:
        ids = corpus.encode(p["question_texte"])
        if not ids:
            hors += 1
            continue
        gen = generer(brain, corpus, ids, max_new=8, temperature=0.0,
                      arret=(".", "?"))
        if gen["ids"] == [stoi.get(t, -1) for t in officielles.get(p["id"], list(REFUS))]:
            ok += 1
    return {"disponible": True, "fichier": chemin.name, "n": len(a_vue),
            "vocabulaire_temoin": len(corpus.vocab), "hors_vocabulaire": hors,
            "exact": round(ok / max(1, len(a_vue)), 4)}


def main() -> None:
    ap = argparse.ArgumentParser(description="S23 : le cerveau Q&R et son juge")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--steps", type=int, default=600)
    a = ap.parse_args()
    torch.set_num_threads(1)
    torch.backends.cudnn.deterministic = True
    t0 = time.perf_counter()

    paires, oracle, vocab, monde_ = charger()
    monde = TableMonde(monde_, vocab)
    banque = BanqueReponses(paires, oracle, monde.stoi)
    print("[C2] table copiee : %d questions | oracle : %d reponses"
          % (banque.compte()["questions"], len(oracle["reponses"])), flush=True)

    res = {"schema": "numenia.s23.juge/1",
           "oracle": {"mode": oracle["mode"], "concordance": oracle["concordance"],
                      "entropie_moyenne": oracle["entropie_moyenne"],
                      "masse_couverte_moyenne": oracle["masse_couverte_moyenne"],
                      "inventions": oracle["inventions_du_professeur"]["n"]},
           "banque": banque.compte(), "monde": {"entites_vues": len(monde.entites)},
           "steps": a.steps, "seeds": []}

    for seed in a.seeds:
        set_seed(seed)
        brain, trained = entrainer(seed, a.steps)
        cq = CerveauQR(brain, banque, monde, vocab)
        j = juger(cq, paires, oracle)
        j["seed"] = seed
        j["best_step"] = int(trained.get("best_step", a.steps))
        res["seeds"].append(j)
        print("[seed%d] A-qr copie %.1f %% | A-qr hors copie %.1f %% | B-qr %.1f %% | refus %.1f %% | tete seule %.1f %% | routes %s"
              % (seed, 100 * j["A_qr_copie"]["exact_oracle"],
                 100 * j["A_qr_hors_copie"]["exact_oracle"],
                 100 * j["B_qr"]["exact_oracle"], 100 * j["refus"]["exact_oracle"],
                 100 * j["tete_seule"]["exact_oracle"], dict(cq.usage)), flush=True)

    def moy(cle: str, champ: str = "exact_oracle") -> float:
        v = [s[cle][champ] for s in res["seeds"]]
        return round(sum(v) / max(1, len(v)), 4)

    res["resume"] = {
        "A_qr_copie": moy("A_qr_copie"), "A_qr_hors_copie": moy("A_qr_hors_copie"),
        "B_qr": moy("B_qr"), "refus": moy("refus"), "tete_seule": moy("tete_seule"),
        "tete_seule_B": moy("tete_seule_B"),
        "exact_monde_A": moy("A_qr_copie", "exact_monde"),
        "exact_monde_B": moy("B_qr", "exact_monde"),
        "par_semence": [{"seed": s["seed"],
                         "A_qr_copie": s["A_qr_copie"]["exact_oracle"],
                         "B_qr": s["B_qr"]["exact_oracle"],
                         "refus": s["refus"]["exact_oracle"]} for s in res["seeds"]],
    }
    res["temoin_B_seed1"] = temoin_b(paires, vocab)
    res["criteres"] = {
        "criteres_du_professeur": "A-qr exact et B-qr generalise et refus correct",
        "A_qr_copie_est_une_copie": True,
        "lecture": ("A-qr %d/%d copie, B-qr %d/%d reformule, refus %d/%d ; tete seule %d/%d"
                    % (round(res["resume"]["A_qr_copie"] * len([p for p in paires if p["zone"] == "A-qr" and p["split"] == "vue"])),
                       len([p for p in paires if p["zone"] == "A-qr" and p["split"] == "vue"]),
                       round(res["resume"]["B_qr"] * len([p for p in paires if p["zone"] == "B-qr"])),
                       len([p for p in paires if p["zone"] == "B-qr"]),
                       round(res["resume"]["refus"] * len([p for p in paires if p["zone"] == "refus"])),
                       len([p for p in paires if p["zone"] == "refus"]),
                       round(res["resume"]["tete_seule"] * len([p for p in paires if p["zone"] == "A-qr" and p["split"] == "vue"])),
                       len([p for p in paires if p["zone"] == "A-qr" and p["split"] == "vue"]))),
        "compteurs_separes": ("le 100 % de continuation (S22) et ce compteur de conversation "
                              "sont deux compteurs distincts ; aucun ne remplace l'autre"),
    }
    res["secondes"] = round(time.perf_counter() - t0, 1)
    write_json(S23 / "juge.json", res)
    print("[C3] resume : A-qr copie %.4f | A-qr hors copie %.4f | B-qr %.4f | refus %.4f | tete %.4f"
          % (res["resume"]["A_qr_copie"], res["resume"]["A_qr_hors_copie"],
             res["resume"]["B_qr"], res["resume"]["refus"], res["resume"]["tete_seule"]))
    print("[C3] temoin B/seed1 : %s" % res["temoin_B_seed1"])
    print("[S23] ecrit data/lab/s23/juge.json (%.0f s)" % res["secondes"])


if __name__ == "__main__":
    main()
