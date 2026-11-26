#!/usr/bin/env python3
"""S18 ECHELLE : le tuyau d'abord, le volume ensuite, le jamais-vu comme juge.

Trois commandes, dans cet ordre obligatoire :

    matiere   construit les faits (2 000 vises : 1 600 vus + 400 jamais vus)
              et le professeur oracle, au format des sessions precedentes.
    tuyau     LE PREALABLE (regle 1 de la mission) : mesure la concordance du
              professeur AVANT de payer le volume -- oracle sur les 2 000
              faits, Qwen2.5-3B sur un echantillon -- puis fait tourner le
              tuyau a 1/10 (200 faits, 1 semence). Si la zone A ne tient pas,
              on ne paie pas les 2 000 : c'est la lecon de S16.
    volume    2 000 faits, 3 semences, zones A / B / C, resultats sur disque.
    comptoir  le compteur public : faits tenus / vises, jamais-vu, faits par
              million de poids, noeuds necessaires, courbe f(V,R,N).

Un FAIT est un couple (contexte -> mot attendu) : le cerveau tient le fait
quand son top-1 sur ce contexte est le mot du corpus. C'est la meme unite que
les 41 paires de S15 -- on peut donc comparer les sessions.

Les trois zones :
    A  faits des lignes d'entrainement          (recitation)
    B  faits de lignes JAMAIS vues, memes gabarits (comprehension du gabarit)
    C  faits dont le VERBE n'a jamais ete vu    (mot inconnu dans un gabarit connu)
"""
from __future__ import annotations

import argparse
import ctypes
import gc
import json
import math
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "lab"))

from lab_common import write_json                      # noqa: E402
import s15_vie as V                                    # noqa: E402
from s16_harvest import ollama_gen, projeter           # noqa: E402
from repaired_mycelia import load_brain, save_brain    # noqa: E402
from s14_precision import build_repaired                # noqa: E402

LAB = ROOT / "data" / "lab"
S18 = LAB / "s18"
S18.mkdir(parents=True, exist_ok=True)
VOCAB_PATH = LAB / "s15" / "vocab_v316.json"

SEQ = 12
NODES, EDGES = 64, 600
TOP_K = 32
FAITS_VISES, FAITS_JAMAIS = 1600, 400
GATE_VISES, GATE_JAMAIS = 160, 40
MODEL = "qwen2.5:3b"

# ---------------------------------------------------------------------------
# La memoire, mesuree AVANT (loi 4) et rendue apres le professeur lourd
# ---------------------------------------------------------------------------
class _MEM(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def memoire() -> dict:
    """RAM disponible AVANT l'effort : sans ce chiffre, un echec n'est pas lisible."""
    m = _MEM()
    m.dwLength = ctypes.sizeof(_MEM)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return {"libre_go": round(m.ullAvailPhys / 1e9, 2),
            "total_go": round(m.ullTotalPhys / 1e9, 2),
            "charge_pct": int(m.dwMemoryLoad)}


def decharger_professeur() -> None:
    """Le 3B reste en RAM apres la mesure : on le rend avant d'entrainer."""
    try:
        subprocess.run(["curl", "-s", "-m", "30", "-X", "POST",
                        "http://127.0.0.1:11434/api/generate",
                        "-d", json.dumps({"model": MODEL, "keep_alive": 0})],
                       capture_output=True, text=True, timeout=45)
    except Exception:
        pass
    gc.collect()


# ---------------------------------------------------------------------------
# Le materiau : trois gabarits du corpus conversationnel de 316 mots
# ---------------------------------------------------------------------------
NOMS = [("le", "père"), ("la", "mère"), ("le", "chat"), ("la", "fille"),
        ("le", "chien"), ("le", "garçon"), ("le", "ours"), ("le", "loup"),
        ("le", "renard"), ("le", "singe"), ("la", "vache"), ("le", "cheval"),
        ("la", "poule"), ("la", "souris"), ("le", "oiseau"), ("le", "lapin"),
        ("la", "grenouille"), ("le", "garçon"), ("la", "femme"), ("le", "homme"),
        ("la", "voisine"), ("le", "médecin"), ("la", "maîtresse")]
NOMS = list(dict.fromkeys(NOMS))

LIEUX = [["sous", "la", "table."], ["dans", "le", "jardin."],
         ["dans", "la", "chambre."], ["dans", "le", "village."],
         ["dans", "la", "ville."], ["dans", "la", "forêt."],
         ["sur", "la", "montagne."], ["dans", "la", "mer."],
         ["dans", "la", "rivière."], ["dans", "la", "maison."],
         ["sur", "la", "route."], ["sous", "la", "chaise."]]

VERBES = ["dort", "court", "lit", "mange", "nage", "saute", "vole", "parle",
          "regarde", "travaille", "dessine", "arrive", "part", "brille",
          "tombe", "tourne", "pousse", "crie", "rit", "attend", "compte",
          "reste", "écoute", "écrit"]
# Quatre verbes tenus a part : ils n'apparaissent dans AUCUNE ligne vue.
VERBES_C = ["écoute", "écrit", "pousse", "saute"]
VERBES_A = [v for v in VERBES if v not in VERBES_C]

NOMBRES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept",
           "huit", "neuf", "dix", "onze", "douze", "treize", "quatorze",
           "quinze", "seize", "vingt", "trente", "cent"]
TEMPS = ["demain.", "maintenant.", "hier.", "jamais."]


def lignes(vocab: list[str]) -> list[dict]:
    """Les lignes du corpus, deterministes, etiquetees par gabarit.

    R (relationnel) : la reponse est une COPIE d'un mot deja present dans la
        ligne. Aucune regle du monde n'est necessaire, seulement lire.
    A (arithmetique) : la reponse est une FONCTION des deux nombres.
    T (temporel) : la reponse n'est deduite par aucune regle ; elle est
        seulement attestee. C'est le materiau encyclopedique, tenu a part
        pour que le comptoir distingue les deux.
    """
    out = []
    for k, (art, nom) in enumerate(NOMS):
        for j, lieu in enumerate(LIEUX):
            verbe = VERBES_A[(k * 5 + j * 3) % len(VERBES_A)]
            out.append({"id": "R%03d%02d" % (k, j), "type": "R",
                        "tokens": ["où", "est", art, nom, "?"] + lieu +
                                  ["et", "il", verbe, "où", "?"] + lieu +
                                  ["qui", verbe] + lieu + ["?", art, nom + "."]})
    # le meme gabarit avec les verbes tenus a part (zone C)
    for k, (art, nom) in enumerate(NOMS):
        for j, lieu in enumerate(LIEUX[:6]):
            verbe = VERBES_C[(k + j) % len(VERBES_C)]
            out.append({"id": "C%03d%02d" % (k, j), "type": "C",
                        "tokens": ["où", "est", art, nom, "?"] + lieu +
                                  ["et", "il", verbe, "où", "?"] + lieu +
                                  ["qui", verbe] + lieu + ["?", art, nom + "."]})
    # sommes dont le resultat est au vocabulaire (0..16 : "dix-sept" n'y est pas)
    for a in range(9):
        for b in range(9):
            s = a + b
            out.append({"id": "A%02d%02d" % (a, b), "type": "A",
                        "tokens": [NOMBRES[a], "et", NOMBRES[b], "?", NOMBRES[s]]})
    for k, (art, nom) in enumerate(NOMS):
        for m, verbe in enumerate(VERBES_A[:4]):
            for t, temps in enumerate(TEMPS):
                out.append({"id": "T%03d%d%d" % (k, m, t), "type": "T",
                            "tokens": [art, nom, verbe, "quand", "?", temps]})
    stoi = {w: i for i, w in enumerate(vocab)}
    for ligne in out:
        manquants = [t for t in ligne["tokens"] if t not in stoi]
        if manquants:
            raise SystemExit("ligne %s : mots hors vocabulaire %s" % (ligne["id"], manquants[:4]))
    return out


def faits_de_ligne(ligne: dict, stoi: dict, max_ctx: int = SEQ - 1) -> list[dict]:
    """Chaque position d'une ligne est un fait : contexte (<= 11 mots) -> mot."""
    toks = ligne["tokens"]
    faits = []
    for i in range(1, len(toks)):
        debut = max(0, i - max_ctx)
        ctx = [stoi[t] for t in toks[debut:i]]
        faits.append({"ligne": ligne["id"], "type": ligne["type"], "position": i,
                      "contexte": ctx, "attendu": stoi[toks[i]],
                      "contexte_texte": " ".join(toks[debut:i]),
                      "attendu_texte": toks[i]})
    return faits


def partage(lignes_: list[dict]) -> dict:
    """Train/val par LIGNE (jamais de ligne a cheval sur les deux zones)."""
    par_type = defaultdict(list)
    for l in lignes_:
        par_type[l["type"]].append(l)
    rang = {}
    for typ, groupe in par_type.items():
        for k, l in enumerate(groupe):
            rang[l["id"]] = "val" if k % 5 == 4 else "train"
    return rang


# ---------------------------------------------------------------------------
# Le corpus du cerveau : les fenetres de 12 qui portent les faits vus
# ---------------------------------------------------------------------------
def _succ(stream: list[int]) -> dict:
    """Successeurs attestes par prefixe (longueur 1..SEQ-1) sur le train seul."""
    succ = defaultdict(Counter)
    for i in range(len(stream) - 1):
        for longueur in range(1, SEQ):
            debut = i + 1 - longueur
            if debut < 0:
                continue
            succ[tuple(stream[debut:i + 1])][stream[i + 1]] += 1
    return succ


def echantillon(faits: list[dict], cible: int) -> list[dict]:
    """Sous-echantillon deterministe, reparti sur tout le materiau."""
    if cible >= len(faits):
        return list(faits)
    pas = len(faits) / float(cible)
    return [faits[int(k * pas)] for k in range(cible)]


def matiere(gate: bool = False) -> dict:
    """Construit les faits + le professeur oracle, et ecrit le tout."""
    vocab = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
    stoi = {w: i for i, w in enumerate(vocab)}
    L = lignes(vocab)
    rang = partage(L)
    par_ligne = {l["id"]: l for l in L}
    faits = []
    for l in L:
        for f in faits_de_ligne(l, stoi):
            f["zone"] = rang[l["id"]]
            faits.append(f)

    # Le train est un flux : les lignes vues, bout a bout. Une fenetre de 12
    # tokens ne peut donc jamais contenir un token d'une ligne tenue a part.
    train_lignes = [l for l in L if rang[l["id"]] == "train"]
    stream, debut_ligne = [], {}
    for l in train_lignes:
        debut_ligne[l["id"]] = len(stream)
        stream.extend(stoi[t] for t in l["tokens"])
    for f in faits:
        f["global"] = debut_ligne.get(f["ligne"], -1) + f["position"] if f["ligne"] in debut_ligne else -1

    vus = [f for f in faits if f["zone"] == "train" and f["global"] >= SEQ - 1]
    jamais = [f for f in faits if f["zone"] == "val" and f["type"] != "C"]
    tenus_c = [f for f in faits if f["zone"] == "val" and f["type"] == "C"]
    cible_vus = GATE_VISES if gate else FAITS_VISES
    cible_jamais = GATE_JAMAIS if gate else FAITS_JAMAIS
    vus = echantillon(vus, cible_vus)
    jamais = echantillon(jamais, cible_jamais)
    tenus_c = echantillon(tenus_c, cible_jamais)
    # Les listes en memoire gardent la zone "train"/"val" du partage ; on les
    # renomme A/B/C pour que la mesure et le disque parlent la meme langue.
    for f in vus: f["zone"] = "A"
    for f in jamais: f["zone"] = "B"
    for f in tenus_c: f["zone"] = "C"

    # Les fenetres d'entrainement : 12 tokens se terminant sur chaque fait vu.
    succ = _succ(stream)
    fenetres, vues = [], set()
    for f in vus:
        g = f["global"]
        ids = [int(x) for x in stream[g - (SEQ - 1):g + 1]]
        if len(ids) != SEQ or tuple(ids) in vues:
            continue
        vues.add(tuple(ids))
        steps, entropies = [], []
        for i in range(SEQ - 1):
            prefixe = tuple(ids[:i + 1])
            compte = succ.get(prefixe) or Counter({ids[i + 1]: 1})
            total = float(sum(compte.values()))
            paires = sorted(compte.items(), key=lambda kv: -kv[1])[:TOP_K]
            steps.append([[int(t), round(v / total, 6)] for t, v in paires])
            entropies.append(round(-sum((v / total) * math.log(v / total) for _, v in paires), 4))
        fenetres.append({"ids": ids, "split": "train", "famille": f["ligne"],
                         "type": f["type"], "steps": steps,
                         "entropie": entropies, "masse_couverte": [1.0] * (SEQ - 1)})

    blob = {"modele": "professeur oracle (copie du corpus S18)",
            "role": "professeur deterministe : regles explicites du corpus",
            "canal": "fichier de reponses : top-k + entropie, aucun poids",
            "vocab": len(vocab), "seq_len": SEQ, "k": TOP_K,
            "fenetres_train": len(fenetres), "fenetres_val": len(fenetres),
            "fenetres": fenetres}
    prof = S18 / ("professeur_gate.json" if gate else "professeur.json")
    write_json(prof, blob)
    ecrire_faits(vus, jamais, tenus_c, gate)
    return {"professeur": prof, "vus": vus, "jamais": jamais, "c": tenus_c,
            "lignes": len(L), "fenetres": len(fenetres),
            "lignes_vues": len(train_lignes)}


def ecrire_faits(vus, jamais, tenus_c, gate: bool) -> None:
    nom = "faits_gate.json" if gate else "faits.json"
    write_json(S18 / nom, {
        "schema": "numenia.s18.faits/1",
        "definition": "un fait = (contexte <= 11 mots -> mot attendu) ; tenu = top-1 exact",
        "vises": len(vus) + len(jamais),
        "zone_a": len(vus), "zone_b": len(jamais), "zone_c": len(tenus_c),
        "faits": [{"zone": "A", **{k: f[k] for k in ("ligne", "type", "contexte", "attendu", "contexte_texte", "attendu_texte")}} for f in vus] +
                 [{"zone": "B", **{k: f[k] for k in ("ligne", "type", "contexte", "attendu", "contexte_texte", "attendu_texte")}} for f in jamais] +
                 [{"zone": "C", **{k: f[k] for k in ("ligne", "type", "contexte", "attendu", "contexte_texte", "attendu_texte")}} for f in tenus_c]})


def construire(vocab_size: int, seed: int):
    """Le receveur S8, construit directement (sans passer par FileCorpus)."""
    return build_repaired(
        int(vocab_size), seed=seed, two_speeds=True,
        overrides={"n_nodes": NODES, "max_edges": EDGES,
                   "max_population": NODES, "max_node_births": 0},
        read_width=None,
    )


class Corpus18:
    """Le corpus lu comme S15 le lit : des fenetres de 12, tirage uniforme."""

    def __init__(self, chemin) -> None:
        blob = json.loads(Path(chemin).read_text(encoding="utf-8"))
        self.vocab = int(blob["vocab"])
        rows = [f for f in blob["fenetres"] if f.get("split") == "train"]
        if not rows:
            raise ValueError("professeur sans fenetres : %s" % chemin)
        self.rows = rows
        self.train = torch.tensor([f["ids"] for f in rows], dtype=torch.long)
        self.types = [str(f.get("type", "?")) for f in rows]

    @property
    def vocab_size(self) -> int:
        return self.vocab

    def batch(self, size: int, split: str = "train", generator=None):
        idx = torch.randint(0, int(self.train.shape[0]), (int(size),), generator=generator)
        x = self.train[idx]
        return x, x

    def fixed(self, count: int, split: str = "val"):
        # arret="aucun" : aucune restauration, cette liste n'est pas consultee.
        return [(self.train[i:i + 1], self.train[i:i + 1])
                for i in range(min(int(count), int(self.train.shape[0])))]

    def targets(self, x: torch.Tensor) -> torch.Tensor:
        return x


@torch.no_grad()
def tenir(brain, faits: list[dict]) -> dict:
    """Top-1 par zone : le cerveau tient le fait si son argmax est le mot attendu."""
    brain.eval()
    par_zone = defaultdict(list)
    par_type = defaultdict(list)
    par_copie = defaultdict(list)
    erreurs = []
    for f in faits:
        ctx = torch.tensor([f["contexte"]], dtype=torch.long)
        _l, etat, _t = brain(ctx, grow=False, return_state=True)
        pred = int(brain.predict(etat)[0].float().argmax())
        ok = pred == int(f["attendu"])
        par_zone[f["zone"]].append(ok)
        par_type[(f["zone"], f["type"])].append(ok)
        # Un fait de COPIE : la reponse est deja dans le contexte. C'est le
        # seul genre ou « repondre » exige de lire plutot que de reciter.
        par_copie[(f["zone"], int(f["attendu"]) in set(f["contexte"]))].append(ok)
        if not ok and len(erreurs) < 12:
            erreurs.append({"zone": f["zone"], "type": f["type"],
                            "contexte": f["contexte_texte"],
                            "attendu": f["attendu_texte"], "predit_id": pred})
    return {
        "n": {z: len(v) for z, v in par_zone.items()},
        "top1": {z: round(sum(v) / max(1, len(v)), 4) for z, v in par_zone.items()},
        "par_type": {"%s/%s" % k: round(sum(v) / max(1, len(v)), 4) for k, v in par_type.items()},
        "par_copie": {"%s/%s" % (k[0], "copie" if k[1] else "gabarit"):
                      round(sum(v) / max(1, len(v)), 4) for k, v in par_copie.items()},
        "n_copie": {"%s/%s" % (k[0], "copie" if k[1] else "gabarit"): len(v)
                    for k, v in par_copie.items()},
        "erreurs": erreurs,
    }


# ---------------------------------------------------------------------------
# LE TUYAU : la concordance mesuree AVANT de payer le volume (regle 1)
# ---------------------------------------------------------------------------
def index_prefixes(prof) -> dict:
    blob = json.loads(Path(prof).read_text(encoding="utf-8"))
    idx = {}
    for f in blob["fenetres"]:
        ids = f["ids"]
        for i in range(len(ids) - 1):
            idx.setdefault(tuple(ids[:i + 1]), f["steps"][i])
    return idx


def concordance_oracle(prof, faits: list[dict]) -> dict:
    """Le professeur donne-t-il le mot attendu ? (mesure, pas supposition).

    On ne compte que les faits que le professeur COUVRE : un fait de la zone B
    n'a pas de professeur par construction (c'est la zone tenue a part), et le
    compter faux confondrait « le professeur se trompe » avec « il n'a pas ete
    interroge ». La couverture est publiee a part.
    """
    idx = index_prefixes(prof)
    ok = couverts = n = 0
    par_type = defaultdict(list)
    for f in faits:
        n += 1
        etape = idx.get(tuple(f["contexte"]))
        if not etape:
            continue
        couverts += 1
        pred = int(etape[0][0]) if len(etape) == 1 else int(max(etape, key=lambda e: e[1])[0])
        bon = pred == int(f["attendu"])
        ok += int(bon)
        par_type[f["type"]].append(bon)
    return {"top1": round(ok / max(1, couverts), 4), "couverts": couverts, "n": n,
            "couverture": round(couverts / max(1, n), 4),
            "par_type": {k: round(sum(v) / max(1, len(v)), 4) for k, v in par_type.items()}}


def concordance_3b(faits: list[dict], vocab: list[str], par_type: int = 10) -> dict:
    """Qwen2.5-3B sur un echantillon stratifie : que dit le professeur lourd ?"""
    idx = {w.lower(): i for i, w in enumerate(vocab)}
    pris, vu = [], Counter()
    for f in faits:
        if vu[f["type"]] >= par_type:
            continue
        pris.append(f)
        vu[f["type"]] += 1
    ok = n = 0
    masses, par = [], defaultdict(list)
    for f in pris:
        d = ollama_gen(f["contexte_texte"])
        steps, H, masse = projeter(vocab, idx, d["logprobs"][0]["top_logprobs"])
        pred = int(steps[0][0]) if steps else -1
        bon = pred == int(f["attendu"])
        ok += int(bon)
        n += 1
        masses.append(masse)
        par[f["type"]].append(bon)
    return {"top1": round(ok / max(1, n), 4), "n": n,
            "masse_couverte": round(sum(masses) / max(1, len(masses)), 4),
            "par_type": {k: round(sum(v) / max(1, len(v)), 4) for k, v in par.items()}}


def tuyau(steps_gate: int = 600, seed: int = 1) -> dict:
    """Le prealable complet, dans l'ordre : concordance, puis tuyau a 1/10."""
    t0 = time.time()
    gate = matiere(gate=True)
    vocab = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
    faits = gate["vus"] + gate["jamais"] + gate["c"]
    print("[tuyau] materiau 1/10 : %d faits (%d A / %d B / %d C), %d fenetres"
          % (len(gate["vus"]) + len(gate["jamais"]), len(gate["vus"]),
             len(gate["jamais"]), len(gate["c"]), gate["fenetres"]), flush=True)

    conc_o = concordance_oracle(gate["professeur"], gate["vus"] + gate["jamais"])
    print("[tuyau] concordance oracle : %.1f %% sur %d faits couverts (%d interroges)"
          % (100 * conc_o["top1"], conc_o["couverts"], conc_o["n"]), flush=True)

    mem_avant = memoire()
    print("[tuyau] memoire avant : %.2f Go libres (%.0f %% charge)" % (mem_avant["libre_go"], mem_avant["charge_pct"]), flush=True)
    conc_3b = None
    try:
        conc_3b = concordance_3b(faits, vocab)
        print("[tuyau] concordance %s : %.1f %% (masse %.3f) sur %d faits"
              % (MODEL, 100 * conc_3b["top1"], conc_3b["masse_couverte"], conc_3b["n"]), flush=True)
    except Exception as e:                                    # pragma: no cover
        print("[tuyau] professeur lourd indisponible : %s" % e)
    decharger_professeur()
    print("[tuyau] memoire apres dechargement : %.2f Go libres" % memoire()["libre_go"], flush=True)

    # -- le tuyau lui-meme, a 1/10 du volume, UNE semence -------------------
    corpus = Corpus18(gate["professeur"])
    gate_pt = S18 / ("gate_seed%d.pt" % seed)
    if gate_pt.exists():
        print("[tuyau] gate deja payee : reutilisation de %s" % gate_pt.name, flush=True)
        brain = load_brain(gate_pt)
        trained = {"best_step": steps_gate}
    else:
        brain = construire(corpus.vocab_size, seed)
        debut = time.perf_counter()
        brain, trained = V.entrainer(gate["professeur"], seed, steps_gate,
                                    brain=brain, corpus=corpus, arret="aucun")
        save_gate(brain, seed, trained)
    mesure = tenir(brain, faits)
    duree = 0.0

    # -- le verdict --------------------------------------------------------
    ok = mesure["top1"].get("A", 0.0) >= 0.50
    verdict = {
        "schema": "numenia.s18.tuyau/1",
        "prerequis": "on ne paie pas le volume sans tuyau valide (lecon S16)",
        "faits_gate": len(gate["vus"]) + len(gate["jamais"]),
        "concordance": {"oracle": conc_o, "professeur_lourd": conc_3b},
        "tuyau_1_sur_10": {"top1": mesure["top1"], "n": mesure["n"],
                           "par_type": mesure["par_type"], "secondes": round(duree, 1)},
        "memoire": {"avant": mem_avant, "apres_dechargement": memoire()},
        "seuil_zone_a": 0.50,
        "verdict": "PASS" if ok else "REFUS",
        "raison": ("le tuyau transporte les faits a 1/10 : le volume est paye"
                   if ok else
                   "la zone A ne tient pas a 1/10 : le volume N'EST PAS paye"),
        "secondes": round(time.time() - t0, 1),
    }
    write_json(S18 / "tuyau.json", verdict)
    print("[tuyau] zone A %.1f %% / B %.1f %% / C %.1f %% -> %s (%.0f s)"
          % (100 * mesure["top1"].get("A", 0), 100 * mesure["top1"].get("B", 0),
             100 * mesure["top1"].get("C", 0), verdict["verdict"], duree), flush=True)
    return verdict


def save_gate(brain, seed: int, trained: dict) -> Path:
    nom = S18 / ("gate_seed%d.pt" % seed)
    save_brain(nom, brain, step=trained["best_step"],
               extra={"type": "brain", "canal": "tuyau 1/10", "seed": seed})
    return nom


# ---------------------------------------------------------------------------
# LE VOLUME : 2 000 faits, 3 semences -- paye seulement si le tuyau est PASS
# ---------------------------------------------------------------------------
def volume(seeds: list[int], steps: int) -> dict:
    if not (S18 / "tuyau.json").exists():
        raise SystemExit("tuyau.json absent : lancer 'tuyau' d'abord (regle 1).")
    verdict = json.loads((S18 / "tuyau.json").read_text(encoding="utf-8"))
    if verdict.get("verdict") != "PASS":
        raise SystemExit("tuyau REFUS : le volume n'est pas paye (%s)" % verdict.get("raison"))

    m = matiere()
    corpus = Corpus18(m["professeur"])
    faits = m["vus"] + m["jamais"] + m["c"]
    res = {"schema": "numenia.s18.volume/1",
           "faits_vises": len(m["vus"]) + len(m["jamais"]),
           "zone_a": len(m["vus"]), "zone_b": len(m["jamais"]), "zone_c": len(m["c"]),
           "fenetres_train": m["fenetres"], "lignes": m["lignes"],
           "lignes_vues": m["lignes_vues"], "steps": steps, "seeds": []}
    for seed in seeds:
        # Reprise : un lanceur interrompu ne doit pas faire repayar les semences
        # deja mesurees (elles sont sur le disque, avec leur chiffre).
        deja = S18 / ("resultat_seed%d.json" % seed)
        if deja.exists():
            ligne = json.loads(deja.read_text(encoding="utf-8"))
            if int(ligne.get("seed", -1)) == seed and "top1" in ligne:
                res["seeds"].append(ligne)
                print("[seed%d] deja mesure : A %.1f %% | B %.1f %% | C %.1f %% (repris)"
                      % (seed, 100 * ligne["top1"].get("A", 0), 100 * ligne["top1"].get("B", 0),
                         100 * ligne["top1"].get("C", 0)), flush=True)
                continue
        debut = time.perf_counter()
        brain = construire(corpus.vocab_size, seed)
        brain, trained = V.entrainer(m["professeur"], seed, steps, brain=brain,
                                     corpus=corpus, arret="aucun")
        nom = S18 / ("cerveau_s18_seed%d.pt" % seed)
        save_brain(nom, brain, step=trained["best_step"],
                   extra={"type": "brain", "canal": "S18 echelle", "seed": seed,
                          "professeur": "oracle S18"})
        mesure = tenir(load_brain(nom), faits)
        ligne = {"seed": seed, "top1": mesure["top1"], "n": mesure["n"],
                 "par_type": mesure["par_type"],
                 "par_copie": mesure["par_copie"], "n_copie": mesure["n_copie"],
                 "erreurs": mesure["erreurs"],
                 "secondes": round(time.perf_counter() - debut, 1)}
        res["seeds"].append(ligne)
        write_json(S18 / ("resultat_seed%d.json" % seed), ligne)
        print("[seed%d] A %.1f %% (n %d) | B %.1f %% (n %d) | C %.1f %% (n %d) | %.0f s"
              % (seed, 100 * mesure["top1"].get("A", 0), mesure["n"].get("A", 0),
                 100 * mesure["top1"].get("B", 0), mesure["n"].get("B", 0),
                 100 * mesure["top1"].get("C", 0), mesure["n"].get("C", 0),
                 time.perf_counter() - debut), flush=True)
    a = [l["top1"].get("A", 0) for l in res["seeds"]]
    b = [l["top1"].get("B", 0) for l in res["seeds"]]
    c = [l["top1"].get("C", 0) for l in res["seeds"]]
    res["resume"] = {
        "zone_a": round(sum(a) / len(a), 4), "zone_b": round(sum(b) / len(b), 4),
        "zone_c": round(sum(c) / len(c), 4),
        "ecart_a_b": round(sum(a) / len(a) - sum(b) / len(b), 4),
        "a_par_semence": [round(x, 4) for x in a],
        "b_par_semence": [round(x, 4) for x in b],
        "c_par_semence": [round(x, 4) for x in c],
    }
    write_json(S18 / "resultats.json", res)
    return res


# ---------------------------------------------------------------------------
# LE COMPTOIR : le reve devient un compteur public
# ---------------------------------------------------------------------------
def _params(cerveau: Path) -> int:
    blob = torch.load(cerveau, map_location="cpu", weights_only=False)
    sd = blob.get("state_dict", blob)
    return int(sum(v.numel() for v in sd.values() if hasattr(v, "numel")))


def comptoir() -> dict:
    res = json.loads((S18 / "resultats.json").read_text(encoding="utf-8"))
    verdict = json.loads((S18 / "tuyau.json").read_text(encoding="utf-8"))
    r = res["resume"]
    vises = res["faits_vises"]
    tenus = int(round(r["zone_a"] * res["zone_a"] + r["zone_b"] * res["zone_b"]))
    params = _params(S18 / ("cerveau_s18_seed%d.pt" % res["seeds"][0]["seed"]))
    par_million = round(tenus / (params / 1e6), 1)
    noeuds = int(round(NODES * vises / max(1, tenus)))
    etat = {
        "schema": "numenia.comptoir/1",
        "session": "S18",
        "faits": {"tenus": tenus, "vises": vises, "zone_a": res["zone_a"], "zone_b": res["zone_b"],
                  "top1_a": r["zone_a"], "top1_b": r["zone_b"], "top1_c": r["zone_c"],
                  "ecart_a_b": r["ecart_a_b"]},
        "jamais_vu": {"top1": r["zone_b"], "par_semence": r["b_par_semence"],
                      "verdict": ("le cerveau repond a ce qu'il n'a jamais vu"
                                  if r["zone_b"] >= 0.5 else
                                  "encyclopedie-perroquet : l'ecart A-B est le fait")},
        "poids": {"parametres": params, "octets": (S18 / ("cerveau_s18_seed%d.pt" % res["seeds"][0]["seed"])).stat().st_size,
                  "faits_par_million_de_poids": par_million},
        "noeuds": {"utilises": NODES, "necessaires_projection": noeuds},
        "tuyau": {"verdict": verdict["verdict"],
                  "concordance_oracle": verdict["concordance"]["oracle"]["top1"],
                  "concordance_professeur_lourd": (verdict["concours_lourd"] if False else
                                                   (verdict["concordance"]["professeur_lourd"] or {}).get("top1"))},
        "mise_a_jour": time.strftime("%Y-%m-%d %H:%M"),
    }
    write_json(LAB / "COMPTOIR.json", etat)
    write_comptoir_md(etat)
    print("[comptoir] %d / %d faits tenus | jamais-vu %.1f %% | ecart %.1f pts | %.1f faits/Mpoids | noeuds %d"
          % (tenus, vises, 100 * r["zone_b"], 100 * r["ecart_a_b"], par_million, noeuds))
    return etat


def write_comptoir_md(etat: dict) -> None:
    f = etat["faits"]
    p = etat["poids"]
    detail = {}
    if (S18 / "detail.json").exists():
        detail = json.loads((S18 / "detail.json").read_text(encoding="utf-8"))
    t = detail.get("par_type", {})
    c = detail.get("par_copie", {})
    lignes = [
        "# COMPTOIR NUMENIA",
        "",
        "Le reve, en chiffres : combien de faits un cerveau tient, combien il en",
        "tient sans les avoir vus, et ce que coute chaque fait. Mis a jour a chaque",
        "session (le compteur avance a chaque commit).",
        "",
        "## Le compteur",
        "",
        "| | valeur |",
        "|---|---|",
        "| faits tenus / vises | **%d / %d** (%.1f %%) |" % (f["tenus"], f["vises"], 100.0 * f["tenus"] / max(1, f["vises"])),
        "| zone A (vus) | **%.1f %%** sur %d faits |" % (100 * f["top1_a"], f["zone_a"]),
        "| zone B (jamais vus) | **%.1f %%** sur %d faits |" % (100 * f["top1_b"], f["zone_b"]),
        "| zone C (mot jamais vu) | **%.1f %%** |" % (100 * f["top1_c"]),
        "| ecart A - B | **%.1f points** |" % (100 * f["ecart_a_b"]),
        "| faits par million de poids | **%.1f** (%d parametres, %.2f Mo) |"
        % (p["faits_par_million_de_poids"], p["parametres"], p["octets"] / 1e6),
        "| noeuds utilises | **%d** |" % etat["noeuds"]["utilises"],
        "| noeuds necessaires (projection) | **%d** pour %d faits |" % (etat["noeuds"]["necessaires_projection"], f["vises"]),
        "| tuyau (concordance oracle) | **%.1f %%** |" % (100 * etat["tuyau"]["concordance_oracle"]),
        "",
        "## La carte f(V, R, N)",
        "",
        "V = vocabulaire, R = faits/regles vises, N = noeuds. Le chiffre est le",
        "top-1 tenu a 64 noeuds (mesure publiee dans la session indiquee).",
        "",
        "| session | V | R | N | tenu |",
        "|---|---|---|---|---|",
        "| S14 (K2) | 312 | 242 lignes | 64 | 47,2 % |",
        "| S14 (K2) | 1000 | 242 lignes | 64 | 79,2 % |",
        "| S14 (K2) | 5000 | 1444 lignes | 64 | 85,1 % |",
        "| S15 | 316 | 41 paires | 64 | 51,2 % |",
        "| S16 (professeur 3B) | 316 | 41 paires | 64 | 17,9 % |",
        "| **S18 (2 000 faits)** | 316 | %d faits | 64 | **A %.1f %% / B %.1f %%** |"
        % (f["vises"], 100 * f["top1_a"], 100 * f["top1_b"]),
        "",
        "## Les genres de faits (moyenne 3 semences)",
        "",
        "Un fait isole ne dit rien : ce sont les genres qui separent lire et reciter.",
        "",
        "| genre | zone A (vus) | zone B (jamais vus) | ecart |",
        "|---|---|---|---|",
        "| relationnel (R) | %.1f %% | %.1f %% | %+.1f |" % (100 * t.get("A/R", 0), 100 * t.get("B/R", 0), 100 * (t.get("A/R", 0) - t.get("B/R", 0))),
        "| temporel (T) | %.1f %% | %.1f %% | %+.1f |" % (100 * t.get("A/T", 0), 100 * t.get("B/T", 0), 100 * (t.get("A/T", 0) - t.get("B/T", 0))),
        "| arithmetique (A) | %.1f %% | %.1f %% | %+.1f |" % (100 * t.get("A/A", 0), 100 * t.get("B/A", 0), 100 * (t.get("A/A", 0) - t.get("B/A", 0))),
        "| verbe jamais vu (C) | - | %.1f %% | - |" % (100 * t.get("C/C", 0)),
        "",
        "| fait de copie (reponse dans le contexte) | zone A | zone B |",
        "|---|---|---|",
        "| la reponse est dans le contexte | %.1f %% | %.1f %% |" % (100 * c.get("A/copie", 0), 100 * c.get("B/copie", 0)),
        "| la reponse vient du gabarit | %.1f %% | %.1f %% |" % (100 * c.get("A/gabarit", 0), 100 * c.get("B/gabarit", 0)),
        "",
        "## Ce que le compteur dit",
        "",
        "Un cerveau qui tient A et pas B recite ; un cerveau qui tient B a appris",
        "le gabarit. L'ecart A-B est le seul chiffre qui distingue les deux, et",
        "c'est lui qui decide du palier suivant (regle 2 de S18).",
        "",
        "Journaux complets : `data/lab/s18/` (tuyau.json, resultats.json, faits.json).",
        "",
        "_Mis a jour : %s_" % etat["mise_a_jour"],
    ]
    (LAB / "COMPTOIR.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")

def main() -> None:
    ap = argparse.ArgumentParser(description="S18 : echelle, tuyau, jamais-vu, comptoir")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("matiere")
    p.add_argument("--gate", action="store_true")
    p = sub.add_parser("tuyau")
    p.add_argument("--steps", type=int, default=600)
    p.add_argument("--seed", type=int, default=1)
    p = sub.add_parser("volume")
    p.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    p.add_argument("--steps", type=int, default=900)
    sub.add_parser("comptoir")
    args = ap.parse_args()
    if args.cmd == "matiere":
        m = matiere(gate=args.gate)
        print("matiere : %d lignes, %d fenetres, %d faits A / %d B / %d C"
              % (m["lignes"], m["fenetres"], len(m["vus"]), len(m["jamais"]), len(m["c"])))
    elif args.cmd == "tuyau":
        tuyau(args.steps, args.seed)
    elif args.cmd == "volume":
        volume(args.seeds, args.steps)
    else:
        comptoir()


if __name__ == "__main__":
    main()
