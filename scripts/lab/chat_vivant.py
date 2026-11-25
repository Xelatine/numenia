#!/usr/bin/env python3
"""S11 -- le chat vivant : parler a un cerveau traduit, et chronometrer chaque etage.

S8 savait *predire* : on donnait un prefixe, le traduit rendait son top-3.
Ce module fait le pas suivant, sans toucher une ligne du cerveau : il **parle**.
Le cerveau a deja tout ce qu'il faut (``Brain.generate`` / ``predict``) ; ce qui
manquait, c'etait de porter la conversation d'un tour a l'autre et de dire ou
passe le temps.

Trois etages mesures, dans l'ordre ou ils coutent :

    t_charge  : lecture du fichier du traduit (272 Ko) + reconstruction du cerveau
    t_cerveau : lecture du prompt + N pas de prediction (CPU)
    t_total   : de l'appel a la reponse, colle Python inclus

Et le compteur de contexte (I2) : ``fenetre`` est la capacite demandee,
``tokens_retenus`` ce qui reste vraiment de la conversation au moment de parler.
Sans ce chiffre, juger la coherence longue serait juger une memoire qu'on n'a pas
mesuree -- c'est la lecon de la video S10.

Ce module n'ecrit rien : il rend des dictionnaires. ``batterie_chat.py`` en fait
la baseline, ``conversation_reelle.py`` la conversation, ``webchat.py`` l'API.

Aucune renormalisation, aucun ``strict=False``, aucun modele externe.
"""

from __future__ import annotations

import sys
import time
from collections import OrderedDict
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lab_common import LAB, ToyCorpus  # noqa: E402
from mycelia.brain import apply_repetition_penalty, nucleus_probabilities  # noqa: E402

CORPUS_PATH = LAB / "corpus_toy.txt"

# La fenetre d'entrainement du corpus : les cerveaux n'ont jamais vu plus long.
# On peut nourrir plus (l'etat est recurrent), mais ce n'est plus la distribution
# apprise -- c'est pourquoi la valeur par defaut est 8 et non 32.
SEQ = 8
FENETRE_DEFAUT = SEQ
MAX_NEW = 10
TEMPERATURE = 0.8
TOP_P = 0.9

# A1 : un seul traduit en memoire (les 952 Mo d'un cerveau complet ne sont pas un
# probleme ; relire 272 Ko a chaque message en est un).
CACHE_MAX = 1

# Les quatre interlocuteurs mesures. trad_Q n'est pas traduit par poids : c'est le
# receveur distille des reponses du vrai Qwen (S9-Q), KL 0,80.
TAGS = ("trad_D", "trad_A", "trad_B", "trad_Q", "trad_Q64", "trad_S15")

# Un interlocuteur de S15 a une reponse FINIE : il s'arrete a la ponctuation au
# lieu de continuer a parler (les autres continuent un texte, ils n'y touchent pas).
ARRET_PAR_TAG = {"trad_S15": (".", "?")}

# Attendu par l'enonce de mission (< 100 ms pour 272 Ko). Sert au diagnostic, pas
# a un echec : on rapporte, on ne masque pas.
ATTENDU_CHARGE_MS = 100.0
ATTENDU_TOTAL_MS = 1000.0

_CACHE: "OrderedDict[tuple, object]" = OrderedDict()
_ETIQUETTES: dict = {}
_CORPUS = None


def corpus_lab() -> ToyCorpus:
    """Le corpus du banc S8 (312 symboles), charge une fois."""
    global _CORPUS
    if _CORPUS is None:
        _CORPUS = ToyCorpus(seq_len=SEQ, path=CORPUS_PATH)
    return _CORPUS


def corpus_pour(tag: str):
    """Le vocabulaire de l'interlocuteur : les 312 mots du banc, ou 316 pour S15.

    Le cerveau S15 a ete entraine sur un vocabulaire de 316 symboles (312 + les
    quatre mots de la couche salutation) : lui donner le vocabulaire du banc
    decalerait toutes ses lectures d'un cran. Le choix se fait par tag, jamais
    par une globale implicite.
    """
    if str(tag) == "trad_S15":
        from s15_corpus import corpus_chat

        return corpus_chat()
    return corpus_lab()


def fichier_pour(tag: str, seed: int = 1) -> Path:
    """Le fichier .pt d'un tag, sans jamais ouvrir un donneur pour un traduit."""
    tag = str(tag)
    if tag == "trad_S15":
        # S15 : le cerveau publie est celui du 600e pas (sans arret precoce) ;
        # le nom est distinct de cerveau_s15_seed*.pt pour que les fichiers
        # d'experience (arret val contre sans arret) ne se melangent pas.
        return LAB / "s15" / ("chat_s15_seed%d.pt" % int(seed))
    if tag == "trad_Q":
        return LAB / "s9" / "qwen" / ("recipient_blackbox_seed%d.pt" % int(seed))
    if tag == "trad_Q64":
        # S11 : le meme professeur Qwen, mais un receveur de 64 noeuds / 600
        # aretes. Top-3 passe de 6 % a 40 % : la capacite etait le mur.
        return LAB / "s11" / ("recipient_qwen_bru_seed%d.pt" % int(seed))
    if tag.startswith("trad_"):
        return LAB / "s8" / ("recipient_%s_seed%d.pt" % (tag[len("trad_"):], int(seed)))
    return LAB / "s8" / "donors" / (tag + ".pt")


def vider_cache() -> None:
    _CACHE.clear()
    _ETIQUETTES.clear()


def etat_cache() -> dict:
    return {
        "max": int(CACHE_MAX),
        "entrees": [{"tag": k[0], "seed": k[1]} for k in _CACHE.keys()],
        "charge_ms": {
            "%s/seed%d" % (k[0], k[1]): _ETIQUETTES[k]["t_charge_ms"] for k in _CACHE.keys()
        },
    }


def charger(tag: str, seed: int = 1, utiliser_cache: bool = True):
    """Rend (cerveau, info) ; ``info`` porte le temps de chargement et sa source.

    Le cache est un LRU de ``CACHE_MAX`` entrees : le dernier traduit utilise
    reste en memoire. Un chargement servi par le cache coute 0 ms et le dit
    (``depuis_cache``), pour qu'aucune moyenne ne melange les deux.
    """
    cle = (str(tag), int(seed))
    if utiliser_cache and cle in _CACHE:
        _CACHE.move_to_end(cle)
        info = dict(_ETIQUETTES[cle])
        info["depuis_cache"] = True
        info["t_charge_ms"] = 0.0
        return _CACHE[cle], info

    chemin = fichier_pour(tag, seed)
    if not chemin.exists():
        raise FileNotFoundError("fichier absent : %s" % chemin.name)
    if not chemin.is_file():
        raise FileNotFoundError("chemin invalide : %s" % chemin.name)

    from repaired_mycelia import load_brain

    t0 = time.perf_counter()
    cerveau = load_brain(chemin)
    ms = (time.perf_counter() - t0) * 1000.0
    info = {
        "tag": str(tag),
        "seed": int(seed),
        "fichier": chemin.name,
        "octets": int(chemin.stat().st_size),
        "t_charge_ms": round(ms, 2),
        "depuis_cache": False,
        "attendu_ms": ATTENDU_CHARGE_MS,
        "au_dessus_de_l_attendu": bool(ms > ATTENDU_CHARGE_MS),
    }
    if utiliser_cache:
        _CACHE[cle] = cerveau
        _ETIQUETTES[cle] = dict(info)
        while len(_CACHE) > CACHE_MAX:
            vieux, _ = _CACHE.popitem(last=False)
            _ETIQUETTES.pop(vieux, None)
    return cerveau, info


def _top(corpus: ToyCorpus, logits: torch.Tensor, k: int = 32) -> list:
    """Les k premiers tokens du premier pas, avec leur probabilite.

    On garde 32 et pas 3 : c'est ce qui permet de dire *ou* se trouve le token
    attendu (rang 2 ? rang 19 ? absent ?) au lieu d'un hit/miss qui melange
    "le cerveau ne sait pas" et "le tirage est passe a cote".
    """
    probs = torch.softmax(logits, dim=-1)
    valeurs, indices = torch.topk(probs, min(int(k), probs.numel()))
    return [
        {"token": corpus.vocab[int(i)], "p": round(float(v), 6)}
        for v, i in zip(valeurs, indices)
    ]


@torch.no_grad()
def generer(
    cerveau,
    corpus: ToyCorpus,
    ids_prompt,
    max_new: int = MAX_NEW,
    temperature: float = TEMPERATURE,
    top_p: float = TOP_P,
    seed=None,
    fenetre: int = FENETRE_DEFAUT,
    arret=None,
):
    """Parle depuis un prompt deja encode : N tokens, un pas a la fois.

    C'est la boucle de ``Brain.generate``, recopiee ici pour une seule raison :
    on veut le temps par token et l'entropie de chaque pas, que la methode du
    cerveau ne rend pas. Aucune ligne de ``mycelia/brain.py`` n'est modifiee.

    ``temperature <= 0`` rend le mode deterministe (argmax) : c'est le controle
    de stabilite de la categorie e.
    """
    ids = [int(t) for t in ids_prompt]
    if not ids:
        ids = [1]
    generateur = None
    if seed is not None:
        generateur = torch.Generator(device="cpu").manual_seed(int(seed))

    etat = None
    entropies: list[float] = []
    pas_ms: list[float] = []
    sortie: list[int] = []
    premier = None
    entropie_premier = None

    t0 = time.perf_counter()
    _logits, etat, _trace = cerveau(
        torch.tensor([ids], dtype=torch.long), grow=False, return_state=True
    )
    for _ in range(int(max_new)):
        t_pas = time.perf_counter()
        logits = cerveau.predict(etat)[0].float().cpu()
        if premier is None:
            premier = _top(corpus, logits, 32)
            # L'entropie du PREMIER pas, avant toute penalite : c'est la
            # certitude du cerveau au moment ou il choisit sa reponse. C'est le
            # chiffre que S15 publie sous la bulle.
            p0 = torch.softmax(logits, dim=-1)
            entropie_premier = float(-(p0 * p0.clamp_min(1e-12).log()).sum())
        penalise = apply_repetition_penalty(logits.clone(), ids + sortie)
        if temperature and temperature > 0:
            echelle = penalise / float(temperature)
            probs = torch.softmax(echelle, dim=-1)
            entropies.append(float(-(probs * probs.clamp_min(1e-12).log()).sum()))
            tirage = nucleus_probabilities(echelle, top_p)
            suivant = int(torch.multinomial(tirage, 1, generator=generateur))
        else:
            probs = torch.softmax(penalise, dim=-1)
            entropies.append(float(-(probs * probs.clamp_min(1e-12).log()).sum()))
            suivant = int(torch.argmax(penalise))
        if not 0 <= suivant < len(corpus.vocab):
            suivant = 0
        sortie.append(suivant)
        pas_ms.append(round((time.perf_counter() - t_pas) * 1000.0, 2))
        # Arret a la ponctuation : un interlocuteur S15 repond par une phrase
        # finie. Sans cela il continue a parler apres sa reponse, et le chat
        # afficherait du remplissage a cote du savoir.
        if arret and 0 <= suivant < len(corpus.vocab) and str(corpus.vocab[suivant]).endswith(arret):
            break
        _logits, etat, _trace = cerveau(
            torch.tensor([[suivant]], dtype=torch.long), state=etat, grow=False, return_state=True
        )
        # La fenetre glisse aussi pendant la reponse : sans cela un cerveau qui
        # parle longtemps sort de sa distribution d'entrainement sans le dire.
        if len(ids) + len(sortie) > int(fenetre):
            fenetre_ids = (ids + sortie)[-int(fenetre):]
            _logits, etat, _trace = cerveau(
                torch.tensor([fenetre_ids], dtype=torch.long), grow=False, return_state=True
            )
    t_total = (time.perf_counter() - t0) * 1000.0

    return {
        "ids": sortie,
        "texte": corpus.decode(sortie),
        "entropie_moyenne": round(sum(entropies) / max(1, len(entropies)), 4),
        "entropie_premier": (None if entropie_premier is None
                             else round(float(entropie_premier), 4)),
        "t_cerveau_ms": round(t_total, 2),
        "ms_par_token": pas_ms,
        "premier_top32": premier or [],
        "premier_top3": (premier or [])[:3],
        "temperature": float(temperature),
    }


class Conversation:
    """Une conversation avec un traduit : un flux de tokens, une fenetre, des temps.

    Le flux contient tout ce qui a ete dit (utilisateur et cerveau). A chaque
    tour on ne nourrit que les ``fenetre`` derniers tokens : c'est la memoire
    reelle, et elle est chiffree a chaque reponse.
    """

    def __init__(
        self,
        tag: str = "trad_D",
        seed: int = 1,
        fenetre: int = FENETRE_DEFAUT,
        max_new: int = MAX_NEW,
        temperature: float = TEMPERATURE,
        top_p: float = TOP_P,
        utiliser_cache: bool = True,
    ) -> None:
        self.tag = str(tag)
        self.seed = int(seed)
        self.fenetre = max(1, int(fenetre))
        self.max_new = max(1, int(max_new))
        self.temperature = float(temperature)
        self.top_p = float(top_p)
        self.utiliser_cache = bool(utiliser_cache)
        self.flux: list[int] = []
        self.tours: list[dict] = []

    def nourrir(self, texte: str) -> int:
        """Ajoute un texte au flux sans repondre (l'historique d'un chat web)."""
        ids = corpus_pour(self.tag).encode(str(texte))
        self.flux.extend(ids)
        return len(ids)

    def dire(self, message: str, max_new: int | None = None) -> dict:
        t0 = time.perf_counter()
        corpus = corpus_pour(self.tag)
        cerveau, info = charger(self.tag, self.seed, self.utiliser_cache)

        ids_message = corpus.encode(str(message))
        self.flux.extend(ids_message)
        prompt = self.flux[-self.fenetre:]
        gen = generer(
            cerveau,
            corpus,
            prompt,
            max_new=self.max_new if max_new is None else int(max_new),
            temperature=self.temperature,
            top_p=self.top_p,
            fenetre=self.fenetre,
            arret=ARRET_PAR_TAG.get(self.tag),
        )
        self.flux.extend(gen["ids"])
        t_total = (time.perf_counter() - t0) * 1000.0

        tour = {
            "message": str(message),
            "ids_message": ids_message,
            "reponse": gen["texte"],
            "ids_reponse": gen["ids"],
            "entropie_moyenne": gen["entropie_moyenne"],
            "entropie_premier": gen.get("entropie_premier"),
            "premier_top3": gen["premier_top3"],
            "premier_top32": gen["premier_top32"],
            "temperature": gen["temperature"],
            "temps": {
                "t_charge_ms": info["t_charge_ms"],
                "t_cerveau_ms": gen["t_cerveau_ms"],
                "t_total_ms": round(t_total, 2),
            },
            "contexte": {
                "fenetre": self.fenetre,
                "tokens_conversation": len(self.flux),
                "tokens_prompt": len(prompt),
                "tokens_retenus": len(prompt),
                "tronque": bool(len(self.flux) > self.fenetre),
            },
            "charge": info,
        }
        self.tours.append(tour)
        return tour


def repondre(
    tag: str = "trad_D",
    message: str = "",
    seed: int = 1,
    histoire=None,
    fenetre: int = FENETRE_DEFAUT,
    max_new: int = MAX_NEW,
    temperature: float = TEMPERATURE,
    top_p: float = TOP_P,
    utiliser_cache: bool = True,
) -> dict:
    """Un tour, sans etat cote serveur : l'historique est repasse par l'appelant.

    ``histoire`` est une liste de tours ``{"role": ..., "texte": ...}`` (ou
    ``{"reponse": ...}``) : on la remet dans le flux avant de parler, ce qui rend
    l'API du chat sans memoire serveur mais fidèle a la fenetre annoncee.
    """
    conversation = Conversation(
        tag=tag,
        seed=seed,
        fenetre=fenetre,
        max_new=max_new,
        temperature=temperature,
        top_p=top_p,
        utiliser_cache=utiliser_cache,
    )
    for tour in histoire or []:
        if isinstance(tour, str):
            conversation.nourrir(tour)
        elif isinstance(tour, dict):
            texte = tour.get("texte") or tour.get("reponse") or ""
            if texte:
                conversation.nourrir(str(texte))
    return conversation.dire(message)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="S11 : parler a un traduit")
    parser.add_argument("--tag", default="trad_D", choices=list(TAGS))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--fenetre", type=int, default=FENETRE_DEFAUT)
    parser.add_argument("--max-new", type=int, default=MAX_NEW)
    parser.add_argument("--temperature", type=float, default=TEMPERATURE)
    parser.add_argument("message", nargs="?", default="le chat dort")
    args = parser.parse_args()
    tour = repondre(
        args.tag,
        args.message,
        seed=args.seed,
        fenetre=args.fenetre,
        max_new=args.max_new,
        temperature=args.temperature,
    )
    print("%s > %s" % (args.tag, tour["message"]))
    print("%s < %s" % (args.tag, tour["reponse"]))
    print(
        "t_charge %.1f ms | t_cerveau %.1f ms | t_total %.1f ms | contexte %d/%d tokens"
        % (
            tour["temps"]["t_charge_ms"],
            tour["temps"]["t_cerveau_ms"],
            tour["temps"]["t_total_ms"],
            tour["contexte"]["tokens_retenus"],
            tour["contexte"]["fenetre"],
        )
    )
    print("entropie %.3f nats | top3 %s" % (
        tour["entropie_moyenne"],
        " · ".join(t["token"] for t in tour["premier_top3"]),
    ))


if __name__ == "__main__":
    main()
