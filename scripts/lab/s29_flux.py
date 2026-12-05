#!/usr/bin/env python3
"""S29-FLUX -- PENSER DES LE PREMIER MOT, PARLER CARACTERE PAR CARACTERE.

Trois chantiers, un seul canal :

    F1  la recherche incrementale O(1) par mot (S29) devient le MOTEUR de la
        reflexion precoce : chaque mot nouveau ajoute ses listes inversees au
        score courant, rien n'est recalcule depuis le debut ;
    F2  le robinet maitre : l'appel relais passe en `stream=True` (ollama NDJSON),
        chaque token est rendu des qu'il sort, le front l'ecrit a 30-60 car/s ;
        l'archivage attend la fin -- le scribe ne retarde pas le porte-voix ;
    F3  la reflexion precoce DEVINE : des le premier mot, le `Devineur` publie
        la suite probable (bigrammes et trigrammes des 2 218 questions) et la
        question archivee qui commence comme la votre. Il ne dit AUCUNE reponse :
        repondre a ce qui est deja tape, c'est repondre trop tot -- et ce que
        l'on doit deviner, c'est la phrase qui vient, pas celle qui est dite.
    F5  la reponse finale n'arrive qu'a la FIN : la phrase terminee (? ! . ou
        Entree) ouvre le robinet. La frappe ne declenche jamais d'envoi, meme
        apres une pause : tant que la phrase n'est pas finie, Nyra devine.

Le canal ne se tait jamais : une ligne d'etat (ecoute / recherche / le maitre
reflechit avec le temps ecoule / ecrit) est emise au moins toutes les 250 ms
pendant un flux, et les caracteres sortent en continu.

Temoin : `?temoin=1` rejoue la reponse d'un bloc (le defaut n°9 : premier
caractere = temps total).

    python scripts/lab/s29_flux.py --port 8768
    python scripts/lab/s29_flux.py --port 8768 --temoin-seul
    python scripts/lab/s29_flux.py --port 8768 --phase s30_demo
"""
from __future__ import annotations

import argparse
import gc
import json
import math
import queue
import re
import sys
import threading
import time
import unicodedata
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import Prof                                      # noqa: E402
from s27_double import archiver_relais                              # noqa: E402
from s27_oracle import STOP, SYN, SYSTEME_LIBRE, S27, charger, norm  # noqa: E402
from s28_tete import charger as charger_tete                        # noqa: E402
from s30_double import DoubleV4                                    # noqa: E402
from s30_tete2 import charger as charger_tete_sous                   # noqa: E402
from s29_recherche import RetrouveurRapide                          # noqa: E402
# S33 P1 : chaque echange ecrit une trace (origine + verdict du monde).
from s33_traces import (contradiction as noter_contradiction,         # noqa: E402
                        derniere_question, derniere_session,
                        enregistrer as tracer, reponse_session)
# S33-FIX F1/F2 : les regles de session ; G1/G2 : le filtre d'echo et la
# verite sur l'identite (une archive publiee, rendue en TRIPLET).
from s33_echo import (Analyseur as AnalyseurEcho,                    # noqa: E402
                      noter as noter_echo, reformuler as reformuler_echo)
from s33_identite import reponse as identite_triplet                  # noqa: E402
from s33_session import (ETIQUETTE as ETIQUETTE_SESSION,             # noqa: E402
                         compter as compter_regles,
                         consigner as consigner_session,
                         executer as executer_session)
from s31_voix import (SERVICE as VOIX_SERVICE, VOIX as VOIX_ORGANE,  # noqa: E402
                      VoixEnDirect, evenements_voix)

S28 = ROOT / "data" / "lab" / "s28"
PHASE = "s29_flux"
# S33-FIX G2 : le 4 decembre, le commanditaire a tranche -- NUMENIA est
# l'identite ; « Nyra » reste la coquille du relais, jamais une identite. La
# consigne du canal ne nomme donc plus personne : une consigne qui dit « Tu es
# Nyra » fabrique le persona que le 0,5B recitera (defaut n°14 mesure : « Chien.
# Je suis Nyra - Numenia »). Le relais repond, il ne se raconte pas.
SYSTEME_CANAL = (
    "Réponds à la question d'Alex en français, brièvement et concrètement. "
    "Donne le fait demandé, pas de présentation ni de commentaire. "
    "Si tu ne sais pas, réponds : je ne sais pas."
)

# L'identite n'est plus un dictionnaire code ici (S31) : c'est l'archive
# publiee data/lab/s33/identite.json, lue par s33_identite.reponse(cle) et
# rendue en TRIPLET. Une reponse locale ne dit plus « Nyra » comme identite.
RE_RENOMMAGE = re.compile(
    r"\b(tu t appelleras|un nom te vas|appelle toi|je t appel|"
    r"ton nom (est|sera|devient)|change[rz]? ton nom|"
    # pas de \b final : « je t appel » doit couvrir appelle, appelais,
    # appellerai -- c'est la forme conditionnelle (« si je t'appelais Nyra ? »)
    # qui passait au relais (1 appel, 6 054 ms, archivee le 2 decembre).
    r"choisis? ton nom|nouveau nom)")
RE_IDENTITE = re.compile(
    r"\b(qui es tu|qui est tu|ton nom|comment tu t appelles|"
    r"comment t appelles tu|quel est ton nom|quelle est ton nom|ton prenom)\b")
RE_PROJET = re.compile(
    r"\b(c est quoi numenia|qu est ce que (le projet )?numenia|"
    r"numenia (c est|est) quoi|parle moi (de|du) (projet|numenia)|"
    r"le projet numenia|c est quoi (le|ton) projet|"
    r"quel est (le|ton) projet|ton projet)\b")
# Le createur : une question sur le projet, pas sur celle qui parle. Alex est
# le nom donne par le commanditaire le 3 decembre.
RE_CREATEUR = re.compile(
    r"\b(ton createur|ton auteur|ton concepteur|ton developpeur|"
    r"qui t a cree|qui t a concu|qui t a fabrique|qui t a fait|"
    r"qui t a developpe|qui est derriere (toi|le projet)|c est qui ton createur)\b")
# Le 3 decembre, une salutation nommee partait au relais : le 0,5B repondait
# « je m'appelle Numenia et je suis un ingenieur developpeur web » (1 appel,
# puis une correction). Une regle courte repond en 0 appel, et seulement quand
# la phrase EST une salutation : une salutation suivie d'une vraie question
# part au relais, elle n'est pas avalee par la regle.
RE_SALUT = re.compile(
    r"^(salut|bonjour|bonsoir|coucou|hello|hey|yo)\b"
    r"(\s+(nyra|numenia))?"
    r"(\s*,?\s*(ca va|comment (vas tu|ca va|tu vas|va tu)|tu vas bien|"
    r"quoi de neuf))?[\s!?.]*$")
# Sans la salutation, la question d'etat partait au relais : « Comment
# vas-tu ? » a recu une histoire de jeu video (1 appel). Une regle courte
# repond, 0 appel.
RE_ETAT = re.compile(
    r"^(comment (vas tu|ca va|tu vas|va tu)|tu vas bien|ca va)[\s!?.]*$")
# S34 I2 : « finalement c'est X » est un changement d'avis DANS la session.
# Il ne part pas au relais : la derniere question de la conversation est
# re-ecrite (trace SESSION, contradiction=true), et la session rend X jusqu'a
# la fin, meme si le savoir consolide dit autre chose.
RE_FINALEMENT = re.compile(
    r"^\s*finalement\s*,?\s*(?:c\s*['’]?\s*est|plutot|plutôt)\s+(.+?)\s*[.!]?\s*$",
    re.IGNORECASE)
# Une reponse d'archive longue qui finit sur un mot de liaison est COUPEE
# (54 des 186 lignes de data/lab/s27/relais.json n'ont pas de ponctuation
# finale). Le canal ne la sert pas comme une reponse finie : il relaie.
MOTS_LIAISON = frozenset("""
    et ou de du des le la les un une au aux a pour avec mais car donc ni dans
    sur par comme quand si lorsque dont en y sans chez vers entre qui que quoi
    c est d l j m n s t
""".split())


def _coupee(reponse: str) -> bool:
    """Vraie si la reponse s'arrete en pleine phrase."""
    texte = (reponse or "").strip()
    if len(texte) < 120:
        return False
    if texte[-1] in ".!?\u2026\"\u00bb)":
        return False
    mots = _sans_accent(texte.lower()).replace("'", " ").split()
    return bool(mots) and mots[-1] in MOTS_LIAISON


def _sans_accent(texte: str) -> str:
    """« créé », « conçu » : `norm` garde les accents, les motifs non.

    Sans ce dépliage, « Qui t'a créé ? » tombait au relais (1 appel, 2 760 ms)
    alors que « Qui est ton createur ? » répondait par la règle.
    """
    return "".join(c for c in unicodedata.normalize("NFD", texte)
                   if not unicodedata.combining(c))


def identite(question: str) -> str | None:
    """La regle d'identite : laquelle des quatre reponses, ou aucune.

    `norm` garde l'apostrophe (« comment tu t'appelles ») et les accents ;
    les motifs sont ecrits sans, donc les deux sont depliés AVANT de chercher.
    """
    n = _sans_accent(norm(question).replace("'", " "))
    # « tu t'appelles X » est une PHRASE qui donne un nom (« comment tu
    # t'appelles » est une question : elle ne commence pas par là).
    if n.startswith("tu t appelle"):
        return "renommage"
    if RE_RENOMMAGE.search(n):
        return "renommage"
    if RE_CREATEUR.search(n):
        return "createur"
    if RE_PROJET.search(n):
        return "projet"
    if RE_IDENTITE.search(n):
        return "identite"
    if RE_SALUT.search(n):
        return "salut"
    if RE_ETAT.search(n):
        return "etat"
    return None
# S30 H1 : le plafond du maitre etait de 160 tokens, et la capture 3 s'arretait
# au milieu d'une phrase. Il passe a 512, publie a la barriere (phase s30_plafond) :
# 512 tokens a ~5,5 tok/s = ~93 s par appel au pire.
PLAFOND = 512
# S33-FIX : le meme echantillonnage pour le flux ET le temoin. Le glouton du
# temoin refaisait la boucle du 0,5B (S25) ; la reponse doit rester la meme
# quelle que soit la porte, et le plafond publie (512) reste seul maitre.
OPTIONS_RELAIS = {"temperature": 0.7, "top_p": 0.9, "top_k": 40,
                  "repeat_penalty": 1.3}
ETAT: dict = {"requetes": 0, "appels": 0, "recules": 0, "recules_visibles": 0,
              "geles": 0, "temoin": 0,
              # S33-FIX : les regles de session et les echos du persona sont
              # des faits publies, pas des compteurs caches.
              "regles_session": 0, "echos": 0, "contradictions": 0,
              # S31 : l'organe vocal compte comme les autres organes
              "voix_segments": 0, "voix_appels": 0, "voix_premier_ms": None,
              "voix_coupees": 0, "voix_phrase_ms": None}


def _voix(ev: dict) -> None:
    """Le compteur de l'organe : chaque segment prononce est un fait publie."""
    with VERROU:
        if ev.get("type") == "voix":
            ETAT["voix_segments"] += 1
            if ETAT["voix_premier_ms"] is None:
                ETAT["voix_premier_ms"] = ev.get("premier_ms")
SESSIONS: dict[str, dict] = {}
VERROU = threading.Lock()


# ---------------------------------------------------------------------------
# F1/F3 -- l'ecoute incrementale : chaque mot nouveau coute ses seules listes
# ---------------------------------------------------------------------------
class Ecoute:
    """Le score d'une question en cours de frappe, accumule mot par mot.

    Aucun balayage : un mot deja vu ne coute rien, un mot nouveau ajoute
    `poids[mot]` a ses seuls triplets. Le classement lit les candidats, pas la
    phrase. Un mot encore incomplet est expanse par prefixe (2 lettres minimum)
    pour que « Fen » trouve deja « Fenzelgal ».
    """

    def __init__(self, rapide: RetrouveurRapide, k: int = 3) -> None:
        self.r = rapide
        self.k = k
        self.vocab = list(rapide.postings)
        self._prefixes: dict[str, list[str]] = {}
        self.vus: set[str] = set()
        self.scores: dict[int, float] = defaultdict(float)
        self.dernier = ""          # une question neuve repart de zero

    def _prefixe(self, p: str) -> list[str]:
        if p not in self._prefixes:
            self._prefixes[p] = [m for m in self.vocab if m.startswith(p)][:8]
        return self._prefixes[p]

    def voir(self, texte: str) -> dict:
        t0 = time.perf_counter()
        if self.dernier and not texte.startswith(self.dernier):
            # l'utilisateur a efface ou change de question : rien de l'ancienne ne reste
            self.vus.clear()
            self.scores.clear()
        self.dernier = texte
        nq = norm(texte)
        parts = [p for tok in nq.split() for p in tok.split("'") if p]
        mots: list[str] = []
        for p in parts:
            if len(p) < 3 or p in STOP:
                continue
            mots.append(SYN.get(p, p))
        neufs = 0
        for m in mots:
            if m in self.vus:
                continue
            self.vus.add(m)
            p = self.r.postings.get(m)
            if not p:
                continue
            w = self.r.poids[m]
            for i in p:
                self.scores[i] += w
            neufs += 1
        # Le dernier mot PEUT etre incomplet : son expansion par prefixe est
        # PROVISOIRE. Elle n'entre pas dans le score accumule ; on la recalcule
        # a chaque frappe, sinon « orv » laisserait huit pays dans le score
        # meme apres « orvjorcel ». C'est ce qui fait qu'un changement d'avis
        # est possible : la candidate d'hier ne pese pas sur celle d'aujourd'hui.
        provisoire: dict[int, float] = defaultdict(float)
        if texte and parts and texte[-1] not in " ?!.,;:" and not texte.endswith(" "):
            dernier = parts[-1]
            if 2 <= len(dernier) < 24:
                for m in self._prefixe(dernier):
                    p = self.r.postings.get(SYN.get(m, m))
                    if not p:
                        continue
                    w = self.r.poids[SYN.get(m, m)]
                    for i in p:
                        provisoire[i] += w
        total = dict(self.scores)
        for i, w in provisoire.items():
            total[i] = total.get(i, 0.0) + w
        top = sorted(total.items(), key=lambda kv: (-kv[1], kv[0]))[: self.k]
        cands = []
        for i, s in top:
            t = self.r.triplets[i]
            cands.append({"id": t["id"], "question": t["question"],
                          "reponse": t["reponse"], "score": round(s, 3),
                          "attribut": (t.get("meta") or {}).get("attribut"),
                          "entite": (t.get("meta") or {}).get("entite")})
        return {"mots": len(parts), "mots_neufs": neufs, "declenche": bool(cands),
                "candidats": cands, "ms": round((time.perf_counter() - t0) * 1000, 3)}


# ---------------------------------------------------------------------------
# F3 -- deviner : ce que vous allez dire, jamais la reponse a ce qui est dit
# ---------------------------------------------------------------------------
class Devineur:
    """Devine la suite de la phrase en cours -- et ne rend jamais de reponse.

    Deux lectures, publiees separement parce qu'elles ne disent pas la meme
    chose :

        memoire   la question archivee qui commence exactement comme la votre ;
                  son `restant` est la fin qu'il vous reste a taper ;
        mots      bigrammes et trigrammes tires des memes questions : la suite
                  la plus probable, mot par mot, en faisceau de trois.

    Aucune reponse n'entre ici : les triplets ne fournissent que des QUESTIONS.
    """

    LONGUEUR_MAX = 12
    LARGEUR = 3
    PREFIXE_MAX = 40

    def __init__(self, questions: list[str]) -> None:
        self.questions: list[tuple[str, ...]] = []
        self.ng: dict[tuple[str, ...], dict[str, int]] = defaultdict(dict)
        self.freq: dict[str, int] = defaultdict(int)
        for q in questions:
            toks = tuple(norm(q).split())
            if len(toks) < 2:
                continue
            self.questions.append(toks)
            hist: list[str] = []
            for w in toks:
                for n in (1, 2):
                    if len(hist) >= n:
                        d = self.ng[tuple(hist[-n:])]
                        d[w] = d.get(w, 0) + 1
                hist.append(w)
                self.freq[w] += 1
            # La fin d'une question est un mot comme un autre. Sans elle, le
            # faisceau tourne en boucle (« ... la langue de ... la langue de ») :
            # il n'a aucun moyen de s'arreter.
            for n in (1, 2):
                if len(hist) >= n:
                    d = self.ng[tuple(hist[-n:])]
                    d[""] = d.get("", 0) + 1
        self.vocab_trie = sorted(self.freq)
        # La vraisemblance d'une question entiere, calculee une fois : elle
        # classe les questions qui commencent comme la votre (les tours de
        # phrase frequents d'abord) et ne bouge pas d'une frappe a l'autre.
        # moyenne par mot : sans elle, la plus longue question perd toujours
        # contre la plus courte, et « Quelle » devine « quelle est ma ville ».
        self.lp_q = [self._lp(q) / len(q) for q in self.questions]
        # frappes de chauffe : la premiere devinette payait la page froide
        # (98 ms mesurees) ; les suivantes coutent ~1 ms. On chauffe les deux
        # chemins (memoire des questions, faisceau hors memoire).
        for _ in ("q", "quelle est la capital", "brézane"):
            self.deviner(_)

    def _lp(self, toks: tuple[str, ...]) -> float:
        total, hist = 0.0, []
        for w in toks:
            for n in (2, 1):
                if len(hist) >= n:
                    d = self.ng.get(tuple(hist[-n:]))
                    if d:
                        z = float(sum(d.values()))
                        total += math.log(max(d.get(w, 0), 0.5) / z)
                        break
            hist.append(w)
        return total

    def _suivants(self, ctx: tuple[str, ...]) -> list[tuple[str, int]]:
        for n in (2, 1):
            if len(ctx) >= n:
                d = self.ng.get(ctx[-n:])
                if d:
                    return sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:12]
        return []

    def _apres_partiel(self, partiel: str) -> list[tuple[str, int]]:
        """Les mots qui commencent par ce qui est en train d'etre tape."""
        vus = [m for m in self.vocab_trie if m.startswith(partiel)][: self.PREFIXE_MAX]
        return sorted(((m, self.freq[m]) for m in vus),
                      key=lambda kv: (-kv[1], kv[0]))

    def deviner(self, texte: str) -> dict:
        t0 = time.perf_counter()
        nq = norm(texte)
        toks = nq.split()
        partiel = ""
        if texte and toks and not texte.endswith(" ") and texte[-1] not in "?!.,;:":
            partiel = toks[-1]
            toks = toks[:-1]
        base = texte[:-len(partiel)] if partiel else texte
        if not toks and not partiel:
            return {"base": "", "partiel": "", "restant": [], "question": None,
                    "suite": "", "confiance": 0.0, "hypotheses": [], "mots": 0,
                    "ms": round((time.perf_counter() - t0) * 1000, 3)}

        # 1. la memoire : les questions qui commencent comme la votre, classees
        #    par vraisemblance du tour de phrase, puis par proximite.
        prefixe = tuple(toks)
        trouvees = []
        for i, q in enumerate(self.questions):
            if len(q) < len(toks) or q[:len(toks)] != prefixe:
                continue
            if partiel and (len(q) <= len(toks)
                            or not q[len(toks)].startswith(partiel)):
                continue
            reste = len(q) - len(toks)
            # le plus court reste d'abord (la fin qu'il vous reste a dire),
            # puis le tour de phrase le plus vraisemblable, puis le mot.
            cle = (reste, -round(self.lp_q[i], 3),
                   -self.freq.get(q[len(toks)], 0) if reste else 0)
            trouvees.append((cle, i))
        trouvees.sort()
        # deja dite en entier : plus rien a deviner, on rend la question telle
        exacte = None
        for _, i in trouvees:
            if len(self.questions[i]) == len(toks):
                exacte = " ".join(self.questions[i])
                break

        hypotheses = []
        for _, i in trouvees[:3]:
            q = self.questions[i]
            reste = list(q[len(toks):])
            if reste:
                hypotheses.append({"suite": " ".join(reste),
                                   "question": " ".join(q), "confiance": None})

        # 2. hors memoire : le faisceau de mots, mot de la fin compris
        if not hypotheses and exacte is None:
            faisceau: list[tuple[float, tuple[str, ...], bool]] = [(0.0, tuple(toks), False)]
            for pas in range(self.LONGUEUR_MAX):
                etats: list[tuple[float, tuple[str, ...], bool]] = []
                for sc, seq, fini in faisceau:
                    if fini:
                        etats.append((sc, seq, True))
                        continue
                    cands = (self._apres_partiel(partiel) if pas == 0 and partiel
                             else self._suivants(seq))
                    if not cands:
                        etats.append((sc, seq, True))
                        continue
                    z = float(sum(c for _, c in cands))
                    for m, c in cands:
                        if m:
                            etats.append((sc + math.log(c / z), seq + (m,), False))
                        else:
                            etats.append((sc + math.log(c / z), seq, True))
                if not etats:
                    break
                faisceau = sorted(etats, key=lambda kv: (-kv[0], kv[1]))[: self.LARGEUR]
                if all(f for _, _, f in faisceau):
                    break
            vues = set()
            for sc, seq, _ in faisceau:
                reste = list(seq[len(toks):])
                if not reste:
                    continue
                cle = " ".join(reste)
                if cle in vues:
                    continue
                vues.add(cle)
                hypotheses.append({"suite": cle, "question": None,
                                   "confiance": round(math.exp(sc / len(reste)), 4)})

        return {"base": base, "partiel": partiel,
                "restant": hypotheses[0]["suite"].split() if hypotheses else [],
                "question": (hypotheses[0]["question"] if hypotheses else exacte),
                "suite": hypotheses[0]["suite"] if hypotheses else "",
                "confiance": hypotheses[0]["confiance"] if hypotheses else 0.0,
                "hypotheses": hypotheses[1:3],
                "mots": len(toks),
                "ms": round((time.perf_counter() - t0) * 1000, 3)}


# ---------------------------------------------------------------------------
# F2 -- le moteur : local d'abord, robinet maitre ensuite, archive a la fin
# ---------------------------------------------------------------------------
class Moteur:
    def __init__(self, prof: Prof | None = None) -> None:
        o27 = charger(S27 / "oracle_v2.json")
        t28 = charger(S28 / "triplets.json")
        self.rapide = RetrouveurRapide(o27["triplets"])
        # L'ecoute precoce lit TOUT le savoir a attribut (S27 + les 6 400 faits
        # S28) : une question de fait commence a s'ecrire des le premier mot
        # discriminant. Les 10 000 additions S28 n'y sont pas : un calcul ne se
        # devine pas, il se compile (REGLE) a la fin de la phrase.
        monde = o27["triplets"] + [t for t in t28["triplets"]
                                   if (t.get("meta") or {}).get("attribut")]
        self.table = RetrouveurRapide(monde)
        # La devinette ne lit que les QUESTIONS de ce meme monde : elle devine
        # la phrase qui vient, elle ne repond jamais a celle qui est dite.
        self.devine = Devineur([t["question"] for t in monde])
        self.par_id = {t["id"]: t for t in monde}
        # S30 : les regles du monde (fiche, chaine, calcul, texte) passent avant
        # la copie ; la tete 2 ne sert QUE sur une soustraction, et elle est
        # etiquetee TETE -- jamais confondue avec une regle.
        self.double = DoubleV4(o27, t28, tete=charger_tete(), prof=None, live=False,
                               chercheur=self.rapide.retrouver)
        self.tete_sous = charger_tete_sous()
        self.prof = prof
        self.plafond = PLAFOND
        # S33 : la session du canal. La consolidation est lancee apres une
        # session ; c'est cette etiquette qui decide ce qui est travaille et ce
        # qui, jamais revenu, sera oublie.
        self.session = "canal-" + time.strftime("%Y%m%d-%H%M%S")
        # S31 V1 : la voix est un organe, charge et chauffe AVANT la premiere
        # question. Sa premiere synthese paie l'initialisation onnx (2 528 ms
        # mesurees) ; la deuxieme coute 95-120 ms. Ce prix est paye ici.
        self.voix = False
        try:
            VOIX_ORGANE.charger()
            self.voix = VOIX_ORGANE.present
        except Exception as exc:                            # noqa: BLE001
            sys.stderr.write("[voix31] organe indisponible : %s\n" % exc)
        # Le demarrage laisse un gros tas de dechets (10 800 triplets, poids,
        # index). Sans ce ramassage, la PREMIERE frappe de l'utilisateur paie
        # le GC : 94 ms mesurees contre 1 ms ensuite. On le paie ici.
        gc.collect()

    def local(self, question: str, fiche: str = "",
              session: str | None = None,
              forcer_relais: bool = False) -> tuple[dict, float]:
        """La reponse locale ET sa trace : 0 appel, un verdict, une ligne au buffer.

        Une reponse REFUS n'est pas tracee ici : c'est au canal (bloc / flux) de
        dire s'il a ensuite relaye (RELAIS) ou s'il s'est arrete (REFUS). Une
        seule trace par echange, jamais deux pour la meme question. La session
        est celle de la CONVERSATION (le sid du navigateur) : une regle de
        session ne sort pas de sa conversation.
        """
        session = session or self.session
        r, ms = self._local(question, fiche, session,
                            forcer_relais=forcer_relais)
        if r.get("origine") != "REFUS" and not r.get("deja_trace"):
            try:
                tracer(question, r.get("reponse") or "", r.get("origine") or "?",
                       r.get("route") or "", fiche=fiche, appel=False, ms=ms,
                       session=session, canal="s29_flux")
            except Exception as exc:                        # noqa: BLE001
                sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
        return r, ms

    def _local(self, question: str, fiche: str = "",
               session: str | None = None,
               forcer_relais: bool = False) -> tuple[dict, float]:
        """Le savoir local : regle de session, identite, copie exacte, table.

        La table etendue (2 218 triplets : l'oracle + les 800 faits a attribut
        de S28) garde les DEUX regles dures de S29 -- classe d'attribut et
        entite nommee -- et le meme seuil. Elle ne remplace pas le double :
        elle prend le relais quand il refuse, et elle rend le triplet tel quel.
        """
        t0 = time.perf_counter()
        session = session or self.session
        # Le juge G3 frais force le relais : les 30 questions ne sont pas
        # servies par une copie de l'archive. C'est la seule facon de prouver
        # le persona sur une reponse NEUVE apres la quarantaine.
        if forcer_relais:
            return ({"reponse": "", "origine": "REFUS", "route": "relais-force",
                     "triplet_id": None, "score": None, "fiche_utilisee": False},
                    (time.perf_counter() - t0) * 1000)
        # S33-FIX F1/F2 : la regle de session passe AVANT TOUT. Une consigne
        # explicite devient une transformation locale, et son declencheur ne
        # part ni a la table, ni a la tete, ni au maitre -- dans SA conversation.
        if not fiche:
            try:
                regle = consigner_session(question, session)
                if regle is not None:
                    with VERROU:
                        ETAT["regles_session"] += 1
                    return ({"reponse": "Règle retenue : « %s » → « %s »."
                             % (regle["declencheur"], regle["reponse"]),
                             "origine": ETIQUETTE_SESSION,
                             "route": "regle-session-consigne",
                             "triplet_id": regle["id"], "score": None,
                             "fiche_utilisee": False},
                            (time.perf_counter() - t0) * 1000)
                regle = executer_session(question, session)
                if regle is not None:
                    with VERROU:
                        ETAT["regles_session"] += 1
                    return ({"reponse": regle["reponse"],
                             "origine": ETIQUETTE_SESSION,
                             "route": "regle-session",
                             "triplet_id": regle["id"], "score": None,
                             "fiche_utilisee": False},
                            (time.perf_counter() - t0) * 1000)
            except Exception as exc:                        # noqa: BLE001
                sys.stderr.write("[s33] regle de session : %s\n" % exc)
        # S34 I2 : le dernier dit gagne DANS la session. « finalement c'est X »
        # reecrit la derniere question de la conversation (une trace SESSION,
        # contradiction=true) ; les tours suivants rendent X, sans appel et
        # sans toucher au triplet consolide. Le triplet ne sera corrige qu'a la
        # consolidation, et seulement si le monde valide X.
        if not fiche:
            m = RE_FINALEMENT.match(question or "")
            if m:
                dernier = derniere_question(session)
                if dernier is not None:
                    valeur = m.group(1).strip()
                    noter_contradiction(dernier["question"], valeur, session,
                                        fiche=dernier.get("fiche") or "")
                    with VERROU:
                        ETAT["contradictions"] += 1
                    return ({"reponse": "Noté : « %s » → « %s » pour cette conversation."
                             % (dernier["question"], valeur),
                             "origine": "SESSION", "route": "contradiction-session",
                             "triplet_id": None, "score": None,
                             "fiche_utilisee": False, "deja_trace": True},
                            (time.perf_counter() - t0) * 1000)
            d = derniere_session(question, fiche, session)
            if d is not None and (d.get("contradiction") or
                                  (d.get("origine") == "SESSION"
                                   and d.get("verdict") != "verifie_juste")):
                return ({"reponse": d["reponse"], "origine": "SESSION",
                         "route": "contradiction-session", "triplet_id": d["id"],
                         "score": None, "fiche_utilisee": False},
                        (time.perf_counter() - t0) * 1000)
        # S33-FIX G2 : l'identite est une archive publiee, rendue en TRIPLET.
        # Elle passe avant la table et avant le maitre, et ne coute aucun appel.
        quoi = identite(question)
        if quoi is not None and not fiche:
            t = identite_triplet(quoi)
            if t is not None:
                return ({"reponse": t["reponse"], "origine": "TRIPLET",
                         "route": "triplet-identite", "triplet_id": t["id"],
                         "score": None, "fiche_utilisee": False},
                        (time.perf_counter() - t0) * 1000)
        if fiche:
            # Un triplet archive EST le texte : dans le flux, la copie exacte
            # passe avant tout recalcul, sinon streamer reecrirait l'archive.
            c = (norm(question), norm(fiche))
            t = self.double.cles28.get(c) or self.double.cles27.get(c)
            if t is not None:
                return ({"reponse": t["reponse"], "origine": "TRIPLET",
                         "route": "copie-exacte", "triplet_id": t["id"],
                         "score": None, "fiche_utilisee": True},
                        (time.perf_counter() - t0) * 1000)
        r = self.double.repondre(question, fiche, max_tokens=self.plafond)
        if r["origine"] == "REFUS" and not fiche and self.tete_sous is not None:
            from s28_triplets import type_de
            if type_de(question) == "soustraction":
                v = self.tete_sous.calculer(question)
                if v is not None:
                    r = {"reponse": v, "origine": "TETE", "route": "tete-poids",
                         "triplet_id": None, "score": None, "fiche_utilisee": False}
        if r["origine"] == "REFUS" and not fiche:
            t, score = self.table.retrouver(question)
            if t is not None:
                r = {"reponse": t["reponse"], "origine": "TRIPLET",
                     "route": "copie-sens-etendu", "triplet_id": t["id"],
                     "score": score, "fiche_utilisee": False}
        # S33 : la memoire de SESSION. Une reponse VERIFIEE deja dite dans cette
        # conversation repond sans appel -- la trace se souvient. Elle passe
        # apres le savoir consolide (un TRIPLET est plus fort qu'une trace) et
        # avant le maitre. Une trace non verifiee ne se rejoue jamais.
        if r["origine"] == "REFUS" and not fiche:
            t = reponse_session(question, fiche, session)
            if t is not None:
                r = {"reponse": t["reponse"], "origine": "SESSION",
                     "route": "trace-session", "triplet_id": t["id"],
                     "score": None, "fiche_utilisee": False}
        # Le 3 decembre : « Raconte-moi une histoire courte . » a recu une
        # reponse d'archive coupee (« ... un bruit et »). Une reponse coupee
        # n'est pas une reponse finie : le canal relaie, l'archive n'est pas
        # reecrite, et le compteur ne cache rien.
        if _coupee(r.get("reponse") or ""):
            r = {"reponse": "", "origine": "REFUS", "route": "archive-coupee",
                 "triplet_id": None, "score": None, "fiche_utilisee": False}
        return r, (time.perf_counter() - t0) * 1000

    # -- le flux, tel que le navigateur le recoit -----------------------------
    def flux(self, question: str, fiche: str = "", session: str | None = None):
        t0 = time.perf_counter()
        session = session or self.session
        # S31 V4 : une reponse neuve tue la voix de la precedente. La generation
        # est prise AVANT la recherche, donc aucun son ancien ne peut se glisser
        # sous le texte nouveau.
        gen = VOIX_SERVICE.nouvelle()
        yield {"type": "etat", "etat": "recherche", "depuis": 0}
        r, ms = self.local(question, fiche, session)
        if r["origine"] != "REFUS":
            with VERROU:
                ETAT["geles"] += 1
            yield {"type": "local", "reponse": r["reponse"], "origine": r["origine"],
                   "route": r["route"], "triplet_id": r["triplet_id"],
                   "ms": round(ms, 1), "t": round(ms, 1), "appel": False}
            yield {"type": "voix_debut", "gen": gen, "origine": r["origine"],
                   "organe": "VOIX", "appels": 0,
                   "premier_caractere_ms": round((time.perf_counter() - t0) * 1000, 1)}
            if self.voix:
                vd = VoixEnDirect(r["origine"], gen, t0)
                vd.pousser(r["reponse"])
                for ev in vd.terminer():
                    _voix(ev)
                    yield ev
                yield vd.fin()
            yield {"type": "fin", "reponse": r["reponse"], "appel": False,
                   "premier_ms": round(ms, 1),
                   "total_ms": round((time.perf_counter() - t0) * 1000, 1),
                   "archive": False, "appels": 0, "echo": False}
            return
        if self.prof is None:
            try:
                tracer(question, "", "REFUS", "refus-sans-professeur", fiche=fiche,
                       session=session, canal="s29_flux",
                       ms=(time.perf_counter() - t0) * 1000)
            except Exception as exc:                        # noqa: BLE001
                sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
            yield {"type": "erreur", "erreur": "aucun professeur dans ce mode"}
            return
        # le maitre : un fil produit, ce generateur ecoute et bat l'etat
        q: queue.Queue = queue.Queue()
        debut = time.perf_counter()

        def travail() -> None:
            try:
                for ev in self.prof.flux(SYSTEME_CANAL,
                                         "Question : %s\nRéponse :" % question,
                                         self.plafond,
                                         # S31 : le canal parle, il ne recite pas.
                                         # Le glouton (temp 0, top_k 1, mesure S25)
                                         # bouclait sur le 0,5B ; le chat echantillonne
                                         # et coupe la repetition. La barriere compte
                                         # toujours UN appel.
                                         # pas de num_predict : le plafond
                                         # publie (PLAFOND, 512) reste seul
                                         # maitre -- couper a 160 tokens
                                         # refaisait le defaut S30 H1
                                         # (phrase coupee au milieu).
                                         options=OPTIONS_RELAIS):
                    q.put(ev)
            except BaseException as exc:                    # noqa: BLE001
                # la barriere leve SystemExit quand le budget est epuise : le
                # fil doit le rapporter, sinon le canal tourne sans fin sur
                # « le maitre reflechit » et le chat parait casse.
                q.put({"type": "erreur", "erreur": str(exc) or exc.__class__.__name__})

        threading.Thread(target=travail, daemon=True).start()
        analyseur = AnalyseurEcho(SYSTEME_CANAL)
        premier_ms = None
        vd = VoixEnDirect("RELAIS", gen, t0) if self.voix else None
        yield {"type": "voix_debut", "gen": gen, "origine": "RELAIS",
               "organe": "VOIX", "appels": 0}
        texte = ""
        echo = None
        while True:
            try:
                ev = q.get(timeout=0.25)
            except queue.Empty:
                yield {"type": "etat", "etat": "maitre",
                       "depuis": round((time.perf_counter() - debut) * 1000)}
                if premier_ms is None and time.perf_counter() - debut > 90.0:
                    yield {"type": "erreur",
                           "erreur": "le maitre ne repond pas (90 s)"}
                    return
                if vd is not None:
                    for ve in vd.prets():
                        _voix(ve)
                        yield ve
                continue
            if ev["type"] == "token":
                if premier_ms is None:
                    premier_ms = ev["t"]
                texte += ev["texte"]
                if echo is not None:
                    # l'echo est detecte : ses tokens ne sortent plus, sa voix
                    # est coupee, et la reponse sera re-questionnee UNE fois.
                    continue
                a = analyseur.analyser(texte)
                if a["echo"]:
                    echo = a
                    with VERROU:
                        ETAT["echos"] += 1
                    yield {"type": "echo", "tentative": 1,
                           "motifs": a["motifs"]}
                    if vd is not None:
                        yield {"type": "voix_coupe", "gen": gen, "motif": "écho"}
                        vd = None
                    continue
                yield ev
                if vd is not None:
                    # le maitre ecrit encore : la voix part des que la premiere
                    # phrase est complete, elle n'attend pas la fin du flux.
                    vd.pousser(ev["texte"])
                    for ve in vd.prets():
                        _voix(ve)
                        yield ve
            elif ev["type"] == "erreur":
                if echo is not None:
                    with VERROU:
                        ETAT["appels"] += 1
                    noter_echo(question, texte, echo, session, 1, "flux-interrompu")
                yield ev
                return
            elif ev["type"] == "fin":
                if echo is None:
                    if vd is not None:
                        vd.pousser(" ")
                        for ve in vd.terminer():
                            _voix(ve)
                            yield ve
                        yield vd.fin()
                    # le scribe attend la fin : l'archive ne retarde aucun caractere
                    archiver_relais(question, "", ev["texte"], "relais-vivant",
                                    "chat-s29-flux")
                    try:
                        tracer(question, ev["texte"], "RELAIS", "relais-vivant",
                               fiche=fiche, appel=True,
                               ms=(time.perf_counter() - t0) * 1000,
                               session=session, canal="s29_flux")
                    except Exception as exc:                # noqa: BLE001
                        sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
                    with VERROU:
                        ETAT["appels"] += 1
                        ETAT["geles"] += 1
                    yield {"type": "fin", "reponse": ev["texte"], "appel": True,
                           "premier_ms": premier_ms,
                           "premier_token_ms": round(ev["premier_token_s"] * 1000, 1),
                           "total_ms": round((time.perf_counter() - t0) * 1000, 1),
                           "archive": True, "tokens_generes": ev["tokens_generes"],
                           "appels": 1, "echo": False}
                    return
                # G1 : la reponse est un echo. Elle n'est NI archivee NI comptee
                # comme savoir ; le relais est re-questionne UNE fois (budgete).
                with VERROU:
                    ETAT["appels"] += 1
                noter_echo(question, ev["texte"], echo, session, 1, "re-questionne")
                yield {"type": "etat",
                       "etat": "écho détecté · le maître est re-questionné",
                       "depuis": round((time.perf_counter() - t0) * 1000)}
                try:
                    re2 = self.prof.generer(SYSTEME_CANAL,
                                            reformuler_echo(question),
                                            self.plafond,
                                            options=OPTIONS_RELAIS)
                except BaseException as exc:                # noqa: BLE001
                    yield {"type": "erreur",
                           "erreur": "re-question impossible : %s" % exc}
                    return
                with VERROU:
                    ETAT["appels"] += 1
                a2 = analyseur.analyser(re2.get("texte") or "")
                if a2["echo"]:
                    with VERROU:
                        ETAT["echos"] += 1
                    noter_echo(question, re2["texte"], a2, session, 2, "refus")
                    yield {"type": "echo", "tentative": 2, "refus": True,
                           "motifs": a2["motifs"]}
                    yield {"type": "fin", "reponse": "Je ne sais pas.",
                           "appel": True, "archive": False, "echo": True,
                           "appels": 2, "refus_echo": True,
                           "premier_ms": premier_ms,
                           "total_ms": round((time.perf_counter() - t0) * 1000, 1)}
                    return
                # le re-questionnement est propre : il remplace l'echo et s'archive.
                archiver_relais(question, "", re2["texte"], "relais-apres-echo",
                                "chat-s29-flux")
                try:
                    tracer(question, re2["texte"], "RELAIS", "relais-apres-echo",
                           fiche=fiche, appel=True,
                           ms=(time.perf_counter() - t0) * 1000,
                           session=session, canal="s29_flux")
                except Exception as exc:                    # noqa: BLE001
                    sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
                with VERROU:
                    ETAT["geles"] += 1
                yield {"type": "token", "texte": re2["texte"],
                       "t": round((time.perf_counter() - t0) * 1000, 1),
                       "retry": True}
                yield {"type": "fin", "reponse": re2["texte"], "appel": True,
                       "archive": True, "echo": True, "appels": 2,
                       "premier_ms": premier_ms,
                       "total_ms": round((time.perf_counter() - t0) * 1000, 1)}
                return
            else:
                yield ev
                return

    # -- le temoin : la meme reponse, d'un bloc (defaut n°9) -------------------
    def bloc(self, question: str, fiche: str = "",
             session: str | None = None,
             forcer_relais: bool = False) -> dict:
        t0 = time.perf_counter()
        session = session or self.session
        r, ms = self.local(question, fiche, session,
                           forcer_relais=forcer_relais)
        if r["origine"] != "REFUS":
            return {"reponse": r["reponse"], "origine": r["origine"],
                    "route": r["route"], "appel": False, "archive": False,
                    "total_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "appels": 0, "echo": False}
        if self.prof is None:
            try:
                tracer(question, "", "REFUS", "refus-sans-professeur", fiche=fiche,
                       session=session, canal="s29_flux",
                       ms=(time.perf_counter() - t0) * 1000)
            except Exception as exc:                        # noqa: BLE001
                sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
            return {"erreur": "aucun professeur dans ce mode"}
        analyseur = AnalyseurEcho(SYSTEME_CANAL)
        res = self.prof.generer(SYSTEME_CANAL, "Question : %s\nRéponse :" % question,
                                self.plafond, options=OPTIONS_RELAIS)
        with VERROU:
            ETAT["appels"] += 1
        echo = analyseur.analyser(res["texte"])
        if echo["echo"]:
            # G1 : marque, non archive, re-question UNE fois (budgete).
            with VERROU:
                ETAT["echos"] += 1
            noter_echo(question, res["texte"], echo, session, 1, "re-questionne")
            try:
                res2 = self.prof.generer(SYSTEME_CANAL, reformuler_echo(question),
                                         self.plafond, options=OPTIONS_RELAIS)
            except BaseException:                           # noqa: BLE001
                return {"reponse": "Je ne sais pas.", "origine": "REFUS",
                        "route": "echo-erreur", "appel": True, "archive": False,
                        "echo": True, "appels": 1,
                        "total_ms": round((time.perf_counter() - t0) * 1000, 1)}
            with VERROU:
                ETAT["appels"] += 1
            echo2 = analyseur.analyser(res2.get("texte") or "")
            if echo2["echo"]:
                with VERROU:
                    ETAT["echos"] += 1
                noter_echo(question, res2["texte"], echo2, session, 2, "refus")
                return {"reponse": "Je ne sais pas.", "origine": "REFUS",
                        "route": "echo-refus", "appel": True, "archive": False,
                        "echo": True, "appels": 2, "refus_echo": True,
                        "total_ms": round((time.perf_counter() - t0) * 1000, 1)}
            archiver_relais(question, "", res2["texte"], "relais-apres-echo",
                            "chat-s29-flux")
            try:
                tracer(question, res2["texte"], "RELAIS", "relais-apres-echo",
                       fiche=fiche, appel=True,
                       ms=(time.perf_counter() - t0) * 1000,
                       session=session, canal="s29_flux")
            except Exception as exc:                        # noqa: BLE001
                sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
            with VERROU:
                ETAT["geles"] += 1
            return {"reponse": res2["texte"], "origine": "RELAIS",
                    "route": "relais-apres-echo", "appel": True, "archive": True,
                    "echo": True, "appels": 2,
                    "total_ms": round((time.perf_counter() - t0) * 1000, 1)}
        archiver_relais(question, "", res["texte"], "relais-vivant", "chat-s29-flux")
        try:
            tracer(question, res["texte"], "RELAIS", "relais-vivant", fiche=fiche,
                   appel=True, ms=(time.perf_counter() - t0) * 1000,
                   session=session, canal="s29_flux")
        except Exception as exc:                            # noqa: BLE001
            sys.stderr.write("[s33] trace non ecrite : %s\n" % exc)
        with VERROU:
            ETAT["geles"] += 1
        return {"reponse": res["texte"], "origine": "RELAIS", "route": "relais-vivant",
                "appel": True, "archive": True, "echo": False, "appels": 1,
                "total_ms": round((time.perf_counter() - t0) * 1000, 1)}


MOTEUR: Moteur | None = None

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S29-FLUX — penser dès le premier mot</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--regle:#58a6ff;
       --triplet:#3fb950;--tete:#bc8cff;--relais:#d29922;--refus:#8b949e;
       --precoce:#2dd4bf;--recul:#ff7b72;
       /* S33-FIX : la regle de session est locale (bleu clair) ; l'echo est un defaut (rouge) */
       --reglesession:#79c0ff;--echo:#ff7b72;
       /* le code couleur : vert = devinette, orange = reponse a la devinette */
       --devinette:#2ea043;--avance:#e3a008}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:26px 28px 14px}
 h1{margin:0;font-size:16px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px;max-width:760px}
 main{padding:22px 28px;max-width:960px}
 .chips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
 .chip{border:1px solid var(--ligne);border-radius:999px;padding:5px 11px;
       color:var(--dim);font-size:11.5px;cursor:pointer;background:none}
 .chip:hover{color:var(--fg);border-color:var(--dim)}
 .barre{display:flex;gap:8px;align-items:stretch}
 input[type=text]{flex:1;background:#0f1620;border:1px solid var(--ligne);color:var(--fg);
       padding:11px 13px;border-radius:6px;font:inherit;outline:none}
 input[type=text]:focus{border-color:var(--regle)}
 button{background:#1b2532;border:1px solid var(--ligne);color:var(--fg);
        padding:11px 16px;border-radius:6px;font:inherit;cursor:pointer}
 button:active{background:#243040}
 .reglages{display:flex;gap:16px;align-items:center;margin-top:10px;color:var(--dim);
           font-size:11.5px;flex-wrap:wrap}
 .reglages input[type=range]{width:130px;vertical-align:middle}
 .etat{display:flex;gap:14px;flex-wrap:wrap;color:var(--dim);font-size:11.5px;
       margin-top:6px;min-height:18px}
 .etat b{color:var(--fg);font-weight:500}
 #vivant{color:var(--precoce)}
 .precoce{margin-top:16px;border:1px dashed #164e4a;border-radius:8px;
          padding:12px 14px;background:#0a1514}
 .precoce .titre{display:flex;gap:10px;align-items:center;color:var(--precoce);
                 font-size:11px;letter-spacing:.1em;text-transform:uppercase;
                 margin-bottom:6px}
 .precoce .texte{white-space:pre-wrap;font-size:14px;min-height:22px;color:#c9f5ef}
 .recul{color:var(--recul);font-size:11px}
 .suite{font-size:12.5px;color:var(--dim);margin-top:6px;min-height:18px}
 .suite b{color:#8fe3d8;font-weight:500}
 .devine{color:var(--devinette);font-style:italic}
 .avance{font-size:13px;margin-top:6px;color:var(--avance);min-height:0}
 .avance b{font-weight:500}
 .note{font-size:11px;color:#5d6b78;margin-top:4px}
 .note .v{color:var(--devinette)}.note .o{color:var(--avance)}.note .c{color:var(--fg)}
 .carte{margin-top:18px;border:1px solid var(--ligne);border-radius:8px;
        padding:16px 18px;background:#0e141b}
 .etiquettes{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
 .tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;
      border-radius:4px;padding:3px 8px;border:1px solid}
 .tag.REGLE{color:var(--regle);border-color:var(--regle)}
 .tag.TRIPLET{color:var(--triplet);border-color:var(--triplet)}
 .tag.TETE{color:var(--tete);border-color:var(--tete)}
 .tag.RELAIS{color:var(--relais);border-color:var(--relais)}
 .tag.REFUS{color:var(--refus);border-color:var(--refus)}
 .tag.REGLE-SESSION{color:var(--reglesession);border-color:var(--reglesession)}
 .tag.ECHO{color:var(--echo);border-color:var(--echo)}
 .tag.route{color:var(--dim);border-color:var(--ligne);text-transform:none;letter-spacing:0}
 .envoyee{color:var(--dim);font-size:11.5px;border-left:2px solid var(--ligne);
          padding-left:10px;margin-bottom:10px}
 .envoyee b{color:var(--fg);font-weight:500;display:block;font-size:13px;
            margin-top:3px;white-space:pre-wrap}
 .reponse{font-size:15px;white-space:pre-wrap;min-height:24px}
 .reponse::after{content:"▌";color:var(--precoce);animation:clignote 1s steps(2) infinite}
 .reponse.fini::after{content:""}
 @keyframes clignote{50%{opacity:0}}
 .pied{color:var(--dim);font-size:11.5px;margin-top:12px;border-top:1px solid var(--ligne);
       padding-top:8px}
 /* ---- S31 : le corps et la voix ---- */
 main{display:flex;gap:22px;align-items:flex-start;max-width:1180px}
 .pupitre{flex:1;min-width:0}
 aside.scene{width:286px;flex:0 0 286px;position:sticky;top:18px}
 .corps{--origine:#8b949e;--bouche:.10;--hoche:0px;border:1px solid var(--ligne);
        border-radius:12px;background:radial-gradient(120% 90% at 50% 0%,#101a24 0%,#0a0e13 70%);
        padding:8px 8px 2px;overflow:hidden}
 .corps svg{display:block;width:100%;height:auto}
 #balancement{animation:flotte 6.5s ease-in-out infinite;
              transform-box:fill-box;transform-origin:50% 100%}
 @keyframes flotte{0%{transform:translateY(calc(-1 * var(--hoche))) rotate(-1.1deg)}
                   50%{transform:translateY(calc(-1 * var(--hoche) - 3px)) rotate(1.1deg)}
                   100%{transform:translateY(calc(-1 * var(--hoche))) rotate(-1.1deg)}}
 .lueur{fill:var(--origine);opacity:.22;transition:fill .4s}
 .liseré{fill:none;stroke:var(--origine);transition:stroke .4s}
 .iris{fill:var(--origine);transition:fill .4s}
 .paupiere{fill:#e8c8b8;transform-box:fill-box;transform-origin:50% 0;
           transform:scaleY(0);transition:transform .05s linear}
 #bouche{transform-box:fill-box;transform-origin:50% 50%;transform:scaleY(var(--bouche))}
 .quoiparle{margin:6px 4px 10px;font-size:11px;color:var(--dim);display:flex;gap:8px;
            align-items:center;flex-wrap:wrap}
 .quoiparle b{color:var(--origine);letter-spacing:.1em;text-transform:uppercase;
              font-weight:600;transition:color .4s}
 /* S31 : le corps VRM (le modele fourni par le commanditaire, G:\avatarnyra) */
 .corps{position:relative;aspect-ratio:260/300}
 #vrm{position:absolute;inset:0;width:100%;height:100%;display:none
      ;box-shadow:inset 0 0 34px -6px var(--origine);border-radius:12px}
 .corps.vrm #vrm{display:block}
 .corps.vrm svg{display:none}
 .corps .notevrm{position:absolute;left:8px;top:6px;font-size:10px;color:var(--dim);
                 letter-spacing:.08em;text-transform:uppercase;opacity:.55;
                 pointer-events:none}
 @media (max-width:900px){main{flex-direction:column}
   aside.scene{position:static;width:100%;flex:1 1 auto;max-width:340px}}
</style>
<script type="importmap">
{"imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/",
  "@pixiv/three-vrm": "https://cdn.jsdelivr.net/npm/@pixiv/three-vrm@3.4.2/lib/three-vrm.module.js"
}}
</script>
</head><body>
<header><h1>NUMENIA <span>· S29-S31 · penser dès le premier mot · la voix et le corps</span></h1>
<div class="sous">pendant la frappe, Numenia devine la suite de votre phrase (locale, 0 appel,
aucune réponse) ; la phrase terminée (? ! . ou Entrée) ouvre le robinet du maître (stream,
1er token mesuré) ; les caractères sortent à la cadence choisie et le canal ne se tait jamais.
La voix est un organe local (Piper, 0 appel) : les segments partent dès qu'ils sont prêts,
la bouche suit le RMS du son réel, et la couleur des yeux dit qui parle.</div></header>
<main>
<aside class="scene">
 <div class="corps" id="corps">
  <canvas id="vrm" width="520" height="600"></canvas>
  <span class="notevrm">corps VRM · avatar.vrm</span>
  <svg viewBox="0 0 260 300" role="img" aria-label="corps de Numenia : yeux, bouche, liseré">
   <defs>
    <radialGradient id="peau" cx="42%" cy="32%" r="75%">
     <stop offset="0" stop-color="#f8e4d8"/><stop offset="1" stop-color="#e3bfae"/></radialGradient>
    <linearGradient id="cheveux" x1="0" y1="0" x2="0" y2="1">
     <stop offset="0" stop-color="#33283f"/><stop offset="1" stop-color="#171320"/></linearGradient>
    <filter id="flou"><feGaussianBlur stdDeviation="9"/></filter>
   </defs>
   <g id="balancement">
    <ellipse class="lueur" cx="130" cy="150" rx="100" ry="118" filter="url(#flou)"/>
    <path class="liseré" d="M52 300c2-46 34-72 78-72s76 26 78 72" stroke-width="2.4"/>
    <path d="M52 300c2-46 34-72 78-72s76 26 78 72z" fill="#131c26"/>
    <path d="M118 214h24v26h-24z" fill="#e3bfae"/>
    <ellipse cx="130" cy="140" rx="62" ry="70" fill="url(#peau)"/>
    <path d="M68 140c-6-58 26-84 62-84s68 26 62 84c-6-34-28-48-62-48s-56 14-62 48z" fill="url(#cheveux)"/>
    <path d="M66 128c-10 30-4 62 6 86-22-16-30-52-24-84z" fill="url(#cheveux)"/>
    <path d="M194 128c10 30 4 62-6 86 22-16 30-52 24-84z" fill="url(#cheveux)"/>
    <ellipse cx="104" cy="142" rx="16" ry="13" fill="#fbf7f4"/>
    <ellipse cx="156" cy="142" rx="16" ry="13" fill="#fbf7f4"/>
    <circle class="iris" cx="104" cy="142" r="10.5"/>
    <circle class="iris" cx="156" cy="142" r="10.5"/>
    <circle cx="104" cy="142" r="4.6" fill="#0a0f14"/>
    <circle cx="156" cy="142" r="4.6" fill="#0a0f14"/>
    <circle cx="107" cy="138.5" r="2.1" fill="#ffffff" opacity=".85"/>
    <circle cx="159" cy="138.5" r="2.1" fill="#ffffff" opacity=".85"/>
    <path d="M88 122q16-8 32 0" stroke="#33283f" stroke-width="2.6" fill="none" stroke-linecap="round"/>
    <path d="M140 122q16-8 32 0" stroke="#33283f" stroke-width="2.6" fill="none" stroke-linecap="round"/>
    <rect class="paupiere" x="86" y="128" width="36" height="30" rx="13"/>
    <rect class="paupiere" x="138" y="128" width="36" height="30" rx="13"/>
    <path d="M126 158q4 6 8 0" stroke="#cfa593" stroke-width="2" fill="none" stroke-linecap="round"/>
    <g id="bouche">
     <ellipse cx="130" cy="184" rx="21" ry="13" fill="#5c1f28"/>
     <ellipse cx="130" cy="190" rx="12" ry="6" fill="#d9646f" opacity=".85"/>
     <path d="M112 180q18 5 36 0" stroke="#f4dcd2" stroke-width="2.4" fill="none"/>
    </g>
    <path class="liseré" d="M68 140c-4-58 28-84 62-84s66 26 62 84" stroke-width="2.2"/>
   </g>
  </svg>
 </div>
 <div class="quoiparle"><b id="orig">—</b><span class="v" id="voixetat">voix prête · 0 appel</span></div>
</aside>
<div class="pupitre">
 <div class="chips">
  <button class="chip">Quelle est la capitale de Orvjorcel ?</button>
  <button class="chip">Quel est le résultat de l'addition de 345 et 678 ?</button>
  <button class="chip">Explique-moi pourquoi un double à triplets ne peut pas raisonner seul, et pourquoi le maître reste nécessaire quand la table ne trouve rien.</button>
 </div>
 <div class="barre">
  <input type="text" id="q" placeholder="Tapez : je devine la suite, la réponse arrive à la fin…" autocomplete="off">
  <button id="force" title="envoyer maintenant, même sans ponctuation">Forcer</button>
  <button id="consolide" title="relancer le métabolisme : traces → savoir vérifié">Consolider</button>
  <span class="recul" style="align-self:center;color:var(--dim)">Entrée envoie</span>
 </div>
 <div class="reglages">
  <span>cadence d'écriture <input type="range" id="cad" min="30" max="60" step="5" value="45">
   <b id="cadv">45</b> car/s</span>
  <span>témoin <a href="?temoin=1" style="color:inherit">?temoin=1</a> (réponse d'un bloc, défaut n°9)</span>
  <span>démo <a href="?tenir=1" style="color:inherit">?tenir=1</a> (même une phrase terminée attend Forcer)</span>
 </div>
 <div class="etat">
  <span>canal : <b id="vivant">écoute</b></span>
  <span>lus : <b id="lus">0 mot</b></span>
  <span>requêtes : <b id="req">0</b></span>
  <span>appels maître : <b id="app">0</b></span>
  <span>reculés : <b id="rec">0</b></span>
  <span>gelés : <b id="gel">0</b></span>
  <span>règles : <b id="regles">0</b></span>
  <span>échos : <b id="echo">0</b></span>
  <span>savoir : <b id="sav">—</b></span>
  <span id="mode"></span>
 </div>
 <div class="precoce" id="precoce">
  <div class="titre"><span>je devine ce que vous allez dire · locale · 0 appel</span></div>
  <div class="texte" id="ptexte"></div>
  <div class="suite" id="psuite"></div>
  <div class="avance" id="pavance"></div>
  <div class="note"><span class="v">vert</span> : la suite devinée ·
   <span class="o">orange</span> : la réponse à cette devinette, provisoire ·
   <span class="c">blanc</span> : la réponse officielle, à la fin seulement.</div>
 </div>
 <div id="sortie"></div>
</div>
</main>
<script>
const params = new URLSearchParams(location.search);
const temoin = params.get('temoin') === '1';
const tenir = params.get('tenir') === '1';   // demo : même une phrase finie attend Forcer
const SID = Math.random().toString(36).slice(2);
const q = document.getElementById('q');
const sortie = document.getElementById('sortie');
const vivant = document.getElementById('vivant');
const ptexte = document.getElementById('ptexte');
const psuite = document.getElementById('psuite');
let timerEcoute = null, seq = 0, dernierTexte = '';

document.getElementById('mode').textContent = temoin
  ? 'mode témoin : la réponse arrive d\\'un bloc' : '';
const cad = document.getElementById('cad');
cad.oninput = () => { document.getElementById('cadv').textContent = cad.value; };
const cadence = () => Number(cad.value);

function machine(el, getCadence) {
  let tampon = '', i = 0, timer = null, attente = [];
  function fini() { const f = attente; attente = []; f.forEach(cb => cb()); }
  function tick() {
    if (i >= tampon.length) { timer = null; fini(); return; }
    el.textContent += tampon[i++];
    if (i >= tampon.length) { timer = null; fini(); return; }
    timer = setTimeout(tick, 1000 / getCadence());
  }
  return {
    pousser(t) { if (!t) return; tampon += t; if (!timer) tick(); },
    vider() { tampon = ''; i = 0; attente = []; if (timer) { clearTimeout(timer); timer = null; }
              el.textContent = ''; },
    quandVide(cb) { if (i >= tampon.length && !timer) cb(); else attente.push(cb); },
    reste() { return tampon.length - i; }
  };
}

function tag(parent, texte, classe) {
  if (!texte) return;
  const s = document.createElement('span');
  s.className = 'tag ' + (classe || '');
  s.textContent = texte;
  parent.appendChild(s);
}
function setEtat(t) { vivant.textContent = t; }

function planifierEcoute() {
  if (temoin) return;
  clearTimeout(timerEcoute);
  timerEcoute = setTimeout(ecouter, 60);
}

async function ecouter() {
  const texte = q.value;
  if (!texte.trim()) {
    ptexte.textContent = ''; psuite.textContent = '';
    document.getElementById('pavance').textContent = '';
    document.getElementById('lus').textContent = '0 mot';
    setEtat('écoute');
    return;
  }
  const moi = ++seq;
  setEtat('je devine');
  let d;
  try {
    const r = await fetch('/api/ecoute?sid=' + SID + '&q=' + encodeURIComponent(texte));
    d = await r.json();
  } catch (e) { return; }
  if (moi !== seq) return;                       // une frappe plus récente a gagné
  // S31 V4 : le texte confirmé a changé (recul S29) -> le son en cours est coupé
  if (d.voix_gen && d.voix_gen > genVoix) couperVoix(d.voix_gen, 'recul · son coupé');
  document.getElementById('lus').textContent = d.mots + ' mot' + (d.mots > 1 ? 's' : '');
  document.getElementById('rec').textContent = d.recules;
  const g = d.dev;
  ptexte.textContent = '';
  if (!g) { setEtat('écoute'); return; }
  // S30 : rien ne s'écrit avant confirmation (frontière de mot). Entre deux
  // confirmations l'écran ne bouge pas : plus de remplissage neutre reculé.
  if (!g.confirme) { setEtat('je devine'); return; }
  const base = document.createElement('span');
  base.textContent = g.base;
  const fin = document.createElement('span');
  fin.className = 'devine';
  const reste = (g.restant && g.restant.length) ? g.restant.join(' ') : (g.suite || '');
  fin.textContent = (reste && base.textContent && !/[ ]$/.test(base.textContent))
    ? ' ' + reste : reste;
  ptexte.append(base, fin);
  psuite.textContent = '';
  const b = document.createElement('b');
  if (g.question) {
    b.textContent = 'question prévue : ';
    psuite.append(b, document.createTextNode(g.question));
  } else if (g.suite) {
    b.textContent = 'suite devinée : ';
    psuite.append(b, document.createTextNode(g.suite));
  }
  if (g.hypotheses && g.hypotheses.length) {
    const alt = document.createElement('div');
    alt.textContent = 'autres suites : ' +
      g.hypotheses.map(h => '« ' + h.suite + ' »').join('  ');
    psuite.append(alt);
  }
  const paw = document.getElementById('pavance');
  paw.textContent = '';
  if (g.avance && g.restant && g.restant.length) {
    const lab = document.createElement('b');
    lab.textContent = 'réponse à la devinette · provisoire : ';
    paw.append(lab, document.createTextNode('« ' + g.avance.reponse + ' »'));
  }
  setEtat((g.suite || reste) ? 'je devine' : 'écoute');
}

q.addEventListener('input', () => {
  planifierEcoute();
  if (temoin || tenir) return;
  // la frappe ne declenche aucun envoi : seule une PHRASE TERMINEE le fait
  if ('?!.'.includes(q.value.slice(-1))) envoyer();
});

q.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') { clearTimeout(timerEcoute); envoyer(); }
});

document.getElementById('force').onclick = () => { envoyer(); };
// S33 : relancer la consolidation sans quitter la conversation.
document.getElementById('consolide').onclick = async () => {
  const b = document.getElementById('consolide');
  b.disabled = true; b.textContent = 'consolide…';
  try {
    const d = await (await fetch('/api/consolider')).json();
    const c = d.compte || {};
    document.getElementById('sav').textContent =
      'promotions ' + (c.promotions || 0) + ' · renforcements ' + (c.renforcements || 0) +
      ' · corrections ' + (c.corrections || 0) + ' · gardes ' + (c.gardes || 0) +
      ' · oublis ' + (c.oublis || 0);
  } catch (e) {
    document.getElementById('sav').textContent = 'échec : ' + e;
  }
  b.disabled = false; b.textContent = 'Consolider';
  rafraichir();
};
document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
  q.value = c.textContent.trim(); q.focus(); planifierEcoute();
});

async function envoyer() {
  const texte = q.value.trim();
  if (!texte || texte === dernierTexte) return;
  dernierTexte = texte;
  couperVoix(genVoix, 'nouvelle phrase');            // aucun son ne survit à son texte
  psuite.textContent = 'phrase terminée · le devineur se tait · la réponse arrive ci-dessous';
  document.getElementById('pavance').textContent = '';   // l'orange s'efface : la vraie réponse prend sa place
  const carte = document.createElement('div');
  carte.className = 'carte';
  carte.innerHTML = '<div class="etiquettes"></div>' +
    '<div class="envoyee">phrase envoyée, entière (' + texte.split(/\\s+/).length + ' mots)<b></b></div>' +
    '<div class="reponse"></div><div class="pied"></div>';
  carte.querySelector('.envoyee b').textContent = texte;
  sortie.prepend(carte);
  const tags = carte.querySelector('.etiquettes');
  const zone = carte.querySelector('.reponse');
  const m = machine(zone, cadence);
  const t0 = performance.now();

  if (temoin) {
    setEtat('témoin : le bloc entier');
    const d = await (await fetch('/api/bloc?q=' + encodeURIComponent(texte) + '&sid=' + SID)).json();
    zone.textContent = d.reponse || d.erreur || ''; zone.classList.add('fini');
    tag(tags, d.origine || 'REFUS'); tag(tags, 'route · ' + (d.route || '—'), 'route');
    tag(tags, 'témoin · bloc', 'route');
    tag(tags, '1er caractère · ' + Math.round(d.total_ms) + ' ms', 'route');
    carte.querySelector('.pied').textContent =
      'gelé à ' + Math.round(d.total_ms) + ' ms · le premier caractère est le dernier';
    setEtat('écoute');
    rafraichir();
    return;
  }

  setEtat('recherche');
  const r = await fetch('/api/flux?q=' + encodeURIComponent(texte) + '&sid=' + SID);
  const lecteur = r.body.getReader();
  const dec = new TextDecoder();
  let tampon = '';
  while (true) {
    const {value, done} = await lecteur.read();
    if (done) break;
    tampon += dec.decode(value, {stream: true});
    let i;
    while ((i = tampon.indexOf('\\n\\n')) >= 0) {
      const bloc = tampon.slice(0, i); tampon = tampon.slice(i + 2);
      if (bloc.indexOf('data: ') !== 0) continue;
      const ev = JSON.parse(bloc.slice(6));
      if (ev.type === 'etat') {
        setEtat(ev.etat === 'maitre'
          ? 'le maître réfléchit · ' + (ev.depuis / 1000).toFixed(1) + ' s'
          : ev.etat);
      } else if (ev.type === 'voix_debut') {
        setOrigine(ev.origine);
        tag(tags, 'VOIX · organe local · 0 appel', 'route');
      } else if (ev.type === 'voix') {
        if (ev.origine) setOrigine(ev.origine);
        jouerSegment(ev);
      } else if (ev.type === 'voix_fin') {
        const v = document.getElementById('voixetat');
        if (v) v.textContent = 'voix · ' + ev.segments + ' segment(s) · 0 appel';
      } else if (ev.type === 'local') {
        tag(tags, ev.origine); tag(tags, 'route · ' + ev.route, 'route');
        setOrigine(ev.origine);
        tag(tags, 'local · 0 appel', 'route');
        tag(tags, '1er caractère · ' + Math.round(ev.ms) + ' ms', 'route');
        setEtat('écrit');
        m.pousser(ev.reponse);
      } else if (ev.type === 'token') {
        if (!carte.dataset.premier) {
          carte.dataset.premier = '1';
          tag(tags, 'RELAIS');
          tag(tags, 'route · relais-vivant', 'route');
          tag(tags, '1er token maître · ' + Math.round(ev.t) + ' ms', 'route');
          tag(tags, '1er caractère · ' + Math.round(performance.now() - t0) + ' ms', 'route');
        }
        setEtat('écrit');
        m.pousser(ev.texte);
      } else if (ev.type === 'echo') {
        // S33-FIX G1 : la reponse est un echo du persona -> elle disparait de
        // l'ecran, n'est pas archivee, et le maitre est re-questionne une fois.
        m.vider(); zone.textContent = ''; carte.dataset.premier = '1';
        tag(tags, 'ÉCHO-DÉFAUT', 'ECHO');
        tag(tags, 'non archivé · ' + (ev.tentative === 2 ? 'refus' : 're-question'), 'route');
        couperVoix(genVoix, 'écho · son coupé');
        setEtat(ev.tentative === 2 ? 'écho refusé · rien n’entre'
                                   : 'écho détecté · le maître est re-questionné');
      } else if (ev.type === 'fin') {
        m.quandVide(() => {
          zone.classList.add('fini');
          if (ev.refus_echo) zone.textContent = ev.reponse;   // le refus remplace l'echo
          tag(tags, ev.echo
            ? (ev.archive ? 'gelé · archivé après écho' : 'écho refusé · non archivé')
            : (ev.archive ? 'gelé · archivé' : 'gelé · local'), 'route');
          carte.querySelector('.pied').textContent = 'gelé à ' + Math.round(ev.total_ms) +
            ' ms · ' + (ev.appels != null ? ev.appels : (ev.appel ? 1 : 0)) +
            ' appel(s) au maître' +
            (ev.echo ? ' · écho filtré' : '') +
            (ev.archive ? ' · scribe : archivage après la fin' : ' · rien à archiver');
          setEtat('écoute');
          rafraichir();
        });
      } else if (ev.type === 'erreur') {
        zone.textContent = 'erreur : ' + ev.erreur; zone.classList.add('fini');
        setEtat('écoute');
      }
    }
  }
}

async function rafraichir() {
  const d = await (await fetch('/api/etat')).json();
  document.getElementById('req').textContent = d.requetes;
  document.getElementById('app').textContent = d.appels;
  document.getElementById('rec').textContent = d.recules;
  document.getElementById('gel').textContent = d.geles;
  document.getElementById('regles').textContent = d.regles_actives || 0;
  document.getElementById('echo').textContent = d.echos || 0;
}
/* ---- S31 : la voix (organe local) et le corps (VTuber en couches) ----
   L'ordre des couches est celui du dessin : lueur, corps, visage, cheveux,
   yeux, paupières, bouche, liseré. Seule la bouche est PRIORITAIRE : elle suit
   le RMS du son réellement joué, et elle s'arrête au dernier mot. */
const COULEURS = {REGLE: '#58a6ff', TRIPLET: '#3fb950', TETE: '#bc8cff',
                  RELAIS: '#d29922', REFUS: '#8b949e',
                  'REGLE-SESSION': '#79c0ff', ECHO: '#ff7b72'};
const corps = document.getElementById('corps');
let AC = null, gain = null, ana = null, tamponRMS = null;
let genVoix = 0, finPrevue = 0, parle = false, bouche = 0.0, chaine = Promise.resolve();
const sources = [];
const SYN = [];            // la trace de synchro : [ms, rms, joue, bouche]
const SYN_MAX = 9000;

function audio() {
  if (!AC) {
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return null;
    AC = new C();
    gain = AC.createGain(); gain.gain.value = 1.0;
    ana = AC.createAnalyser(); ana.fftSize = 1024; ana.smoothingTimeConstant = 0;
    gain.connect(AC.destination); gain.connect(ana);
    tamponRMS = new Uint8Array(ana.fftSize);
  }
  if (AC.state === 'suspended') AC.resume();
  return AC;
}
document.addEventListener('pointerdown', () => audio(), {once: true});

function b64(g) {
  const s = atob(g), u = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  return u.buffer;
}
function setOrigine(o) {
  corps.style.setProperty('--origine', COULEURS[o] || COULEURS.REFUS);
  const e = document.getElementById('orig');
  if (e) e.textContent = o || '—';
}
function couperVoix(g, motif) {
  genVoix = Math.max(genVoix, g | 0);
  sources.splice(0).forEach(s => { try { s.stop(); } catch (e) {} });
  finPrevue = 0; parle = false; bouche = 0;
  corps.style.setProperty('--bouche', '0.10');
  const v = document.getElementById('voixetat');
  if (v) v.textContent = motif || 'coupé';
}
async function pousserSegment(ev) {
  const ac = audio(); if (!ac) return;
  if (ev.gen > genVoix) couperVoix(ev.gen, 'recul · son coupé, re-synthèse');
  if (ev.gen < genVoix) return;
  let ab;
  try { ab = await ac.decodeAudioData(b64(ev.wav)); } catch (e) { return; }
  if (ev.gen < genVoix) return;
  if (ev.origine) setOrigine(ev.origine);
  const src = ac.createBufferSource(); src.buffer = ab; src.connect(gain);
  const t = Math.max(ac.currentTime + 0.05, finPrevue);
  src.start(t); finPrevue = t + ab.duration;
  sources.push(src); parle = true;
  const v = document.getElementById('voixetat');
  if (v) v.textContent = 'parle · ' + (ev.i + 1) + '/' + ev.n + ' · ' + ev.origine;
  src.onended = () => {
    const i = sources.indexOf(src);
    if (i >= 0) sources.splice(i, 1);
    if (!sources.length) {
      parle = false; finPrevue = 0;
      if (v) v.textContent = 'silence · bouche fermée';
    }
  };
}
function jouerSegment(ev) {
  chaine = chaine.then(() => pousserSegment(ev)).catch(() => {});
  return chaine;
}

/* la boucle a ~60 Hz : le RMS du son REELLEMENT joue pilote la bouche */
function boucleBouche() {
  requestAnimationFrame(boucleBouche);
  let rms = 0;
  if (ana && parle) {
    ana.getByteTimeDomainData(tamponRMS);
    let s = 0;
    for (let i = 0; i < tamponRMS.length; i++) {
      const v = (tamponRMS[i] - 128) / 128; s += v * v;
    }
    rms = Math.sqrt(s / tamponRMS.length);
  }
  const cible = parle ? Math.min(1, Math.max(0, (rms - 0.012) * 7.0)) : 0;
  bouche += (cible - bouche) * (cible > bouche ? 0.6 : 0.25);
  if (!parle && bouche < 0.02) bouche = 0;         // ⛔ jamais de bouche qui mâche
  corps.style.setProperty('--bouche', (0.10 + bouche).toFixed(3));
  corps.style.setProperty('--hoche', (bouche * 2.6).toFixed(2) + 'px');
  if (SYN.length < SYN_MAX) {
    SYN.push([Math.round(performance.now()), rms, parle ? 1 : 0, bouche]);
  }
}
requestAnimationFrame(boucleBouche);

/* le clignement : 2 à 6 s, au hasard */
function cligner() {
  const p = document.querySelectorAll('.paupiere');
  p.forEach(x => x.style.transform = 'scaleY(1)');
  if (window.__vrm && window.__vrm.pret) window.__vrm.setBlink(1);
  setTimeout(() => {
    p.forEach(x => x.style.transform = 'scaleY(0)');
    if (window.__vrm && window.__vrm.pret) window.__vrm.setBlink(0);
    setTimeout(cligner, 2000 + Math.random() * 4000);
  }, 95);
}
setTimeout(cligner, 1800);

window.__s31 = {
  SYN, segment: jouerSegment, reset() { SYN.length = 0; },
  gen() { return genVoix; },
  joues() { return sources.length; }, bouche() { return bouche; },
  parle() { return parle; }, couper() { couperVoix(genVoix, 'test'); },
  origine() { return corps.style.getPropertyValue('--origine'); }, id: SID
};

setInterval(rafraichir, 2000);
</script>
<script type="module">
/* ---- S31 V2 : LE CORPS VRM (modele fourni : G:/avatarnyra/models/avatar.vrm) ----
   Le modele est le corps ; la bouche est le parametre PRIORITAIRE (expression
   `aa` pilotee par le RMS du son joue), le clignement et le balancement suivent.
   Si le CDN ou le WebGL manque, le SVG en couches reste visible : le corps ne
   casse jamais le canal. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';

const boite = document.getElementById('corps');
const canvas = document.getElementById('vrm');
const rendu = new THREE.WebGLRenderer({canvas, alpha: true, antialias: true});
rendu.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
rendu.outputColorSpace = THREE.SRGBColorSpace;
const scene = new THREE.Scene();
const cam = new THREE.PerspectiveCamera(28, 260 / 300, 0.1, 30);
cam.position.set(0, 1.47, 1.65);
cam.lookAt(0, 1.42, 0);
window.__cam = cam;   // pour regler le cadrage sans relancer le canal
scene.add(new THREE.AmbientLight(0xffffff, 1.6));
const face = new THREE.DirectionalLight(0xffffff, 1.9);
face.position.set(0.5, 2.0, 1.6); scene.add(face);
const bord = new THREE.DirectionalLight(0x8fb6ff, 0.8);
bord.position.set(-1.4, 1.2, -0.8); scene.add(bord);

const chargeur = new GLTFLoader();
chargeur.register(p => new VRMLoaderPlugin(p));
chargeur.load('/corps/avatar.vrm', (gltf) => {
  const vrm = gltf.userData.vrm;
  try { VRMUtils.removeUnnecessaryVertices(gltf.scene); } catch (e) {}
  try { VRMUtils.combineSkeletons(gltf.scene); } catch (e) {}
  VRMUtils.rotateVRM0(vrm);
  vrm.scene.traverse(o => { o.frustumCulled = false; });
  scene.add(vrm.scene);
  // pose de repos : les bras le long du corps (le modele arrive en T-pose)
  const h = vrm.humanoid, os = k => h && h.getNormalizedBoneNode(k);
  if (os('leftUpperArm')) os('leftUpperArm').rotation.z = 1.12;
  if (os('rightUpperArm')) os('rightUpperArm').rotation.z = -1.12;
  if (os('leftLowerArm')) os('leftLowerArm').rotation.z = 0.18;
  if (os('rightLowerArm')) os('rightLowerArm').rotation.z = -0.18;
  boite.classList.add('vrm');
  const em = vrm.expressionManager;
  window.__vrm = {
    pret: true, vrm,
    setBlink(v) { if (em) em.setValue('blink', v); },
    setBouche(v) { if (em) { em.setValue('aa', Math.min(1, v * 1.5));
                             em.setValue('ih', Math.min(0.5, v * 0.3)); } },
    expressions() { return em ? em.expressions.map(e => e.expressionName) : []; }
  };
  console.log('S31 corps VRM prêt · expressions', window.__vrm.expressions().join(','));
}, undefined, (e) => {
  window.__vrmErreur = String(e && e.message || e);
  console.warn('S31 corps VRM échec, le SVG reste :', window.__vrmErreur);
});

let dernier = performance.now(), t = 0;
function boucleCorps() {
  requestAnimationFrame(boucleCorps);
  const maintenant = performance.now();
  const dt = Math.min(0.05, (maintenant - dernier) / 1000);
  dernier = maintenant; t += dt;
  const corps = window.__vrm;
  if (corps && corps.pret) {
    const b = window.__s31 ? window.__s31.bouche() : 0;
    corps.setBouche(b);
    const h = corps.vrm.humanoid;
    const hanches = h && h.getNormalizedBoneNode('hips');
    const poitrine = h && h.getNormalizedBoneNode('upperChest');
    const cou = h && h.getNormalizedBoneNode('neck');
    if (hanches) { hanches.position.x = Math.sin(t * 0.9) * 0.008;
                   hanches.rotation.z = Math.sin(t * 0.9) * 0.012; }
    if (poitrine) poitrine.rotation.z = Math.sin(t * 0.9 + 0.4) * 0.02;
    if (cou) { cou.rotation.y = Math.sin(t * 0.42) * 0.07;
               cou.rotation.x = Math.sin(t * 1.1) * 0.02 - b * 0.03; }
    corps.vrm.update(dt);
  }
  const l = boite.clientWidth || 286;
  const hauteur = boite.clientHeight || 330;
  if (canvas.width !== Math.round(l * rendu.getPixelRatio())
      || canvas.height !== Math.round(hauteur * rendu.getPixelRatio())) {
    rendu.setSize(l, hauteur, false);
    cam.aspect = l / hauteur; cam.updateProjectionMatrix();
  }
  rendu.render(scene, cam);
}
boucleCorps();
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _corps(self, code: int, corps: bytes, type_: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, obj: dict) -> None:
        self._corps(200, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                    "application/json; charset=utf-8")

    def _sse(self, obj: dict) -> None:
        self.wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n")
                         .encode("utf-8"))
        self.wfile.flush()

    def do_GET(self) -> None:                                   # noqa: N802
        u = urlparse(self.path)
        p = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            self._corps(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif u.path == "/corps/avatar.vrm":
            f = ROOT / "data" / "lab" / "s31" / "corps" / "avatar.vrm"
            if not f.exists():
                self._corps(404, b"absent", "text/plain; charset=utf-8")
                return
            self._corps(200, f.read_bytes(), "model/gltf-binary")
        elif u.path == "/api/traces":
            # S33 P1 : le buffer de traces, tel qu'il est -- compte seulement.
            from s33_traces import charger as charger_traces
            self._json(charger_traces()["compte"])
        elif u.path == "/api/consolider":
            # S33 P2 : le metabolisme, lance apres la session (ou celle demandee).
            # Les appels d'acquisition restent bornes par la phase publiee.
            from s33_consolidation import consolider
            from s33_traces import actives
            session = (p.get("session") or [None])[0]
            if session is None:
                act = actives()
                session = act[-1].get("session") if act else MOTEUR.session
            rapport = consolider(session, MOTEUR.prof if MOTEUR is not None else None)
            self._json(rapport)
        elif u.path == "/api/etat":
            with VERROU:
                d = dict(ETAT)
                d["sessions"] = len(SESSIONS)
            d["regles_actives"] = compter_regles()["regles"]
            d["voix"] = VOIX_SERVICE.etat()
            d["organe_voix"] = VOIX_ORGANE.etat()
            self._json(d)
        elif u.path == "/api/voix":
            # L'organe rend du son pour un texte DONNE. Il ne repond a rien : il
            # prononce ce qu'on lui donne, et chaque segment dit qui parle.
            texte = (p.get("texte") or [""])[0].strip()
            origine = (p.get("origine") or ["TRIPLET"])[0]
            if not texte:
                self._json({"erreur": "vide"})
                return
            gen = VOIX_SERVICE.nouvelle()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            t0 = time.perf_counter()
            try:
                for ev in evenements_voix(texte, origine, gen, t0):
                    _voix(ev)
                    self._sse(ev)
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif u.path == "/api/ecoute":
            q = (p.get("q") or [""])[0]
            sid = (p.get("sid") or ["-"])[0]
            if MOTEUR is None:
                self._json({"mots": 0, "candidats": [], "declenche": False,
                            "recul": False, "recules": 0, "ms": 0.0, "dev": None})
                return
            with VERROU:
                s = SESSIONS.setdefault(sid, {"ecoute": Ecoute(MOTEUR.table),
                                              "top": None, "recules": 0})
            res = s["ecoute"].voir(q)
            # pendant la frappe, le canal ne transporte aucune reponse :
            # les candidates ne sortent que par leur identite et leur score.
            for c in res["candidats"]:
                c.pop("reponse", None)
            res["dev"] = MOTEUR.devine.deviner(q)
            # S30 : la devinette ne s'ecrit qu'a une frontiere de mot. Avant, la
            # frappe au milieu d'un mot ne change rien a l'ecran -- c'est le recul
            # apaise : le remplissage neutre n'est plus ecrit avant confirmation.
            if res["dev"] is not None:
                res["dev"]["confirme"] = bool(q) and q[-1] in " ?!.\u00a0\n"
            # La reponse A LA DEVINETTE : orange et provisoire. Elle ne repond
            # pas a ce qui est deja tape, elle repond a la question que la
            # devinette propose ; des que la phrase est finie (plus rien a
            # deviner), elle disparait -- la reponse officielle prend le relais.
            av = None
            d = res["dev"]
            if d and d["restant"] and d["question"]:
                # Seulement un triplet CANDIDAT (deja passe par la classe
                # d'attribut et l'entite) dont la question est exactement
                # celle qu'on devine. Un score brut rendait des listes de
                # reformulations : ce n'est pas une reponse, c'est du bruit.
                qn = norm(d["question"])
                for c in res["candidats"]:
                    if norm(c["question"]) == qn:
                        t = MOTEUR.par_id.get(c["id"])
                        if t is not None:
                            av = {"reponse": t["reponse"], "triplet_id": t["id"],
                                  "score": c["score"], "provisoire": True}
                        break
            d["avance"] = av
            top = res["candidats"][0]["id"] if res["candidats"] else None
            recul = bool(top and s["top"] and top != s["top"])
            if recul:
                s["recules"] += 1
                with VERROU:
                    ETAT["recules"] += 1
            if res["dev"] and res["dev"].get("confirme"):
                if s.get("top_confirme") and top and top != s["top_confirme"]:
                    s["recules_visibles"] = s.get("recules_visibles", 0) + 1
                    with VERROU:
                        ETAT["recules_visibles"] += 1
                    # S31 V4 : le texte confirme change -> le son en cours est
                    # coupe et repartira d'une synthese neuve. La generation
                    # saute, le front compare et se tait.
                    VOIX_SERVICE.couper()
                    with VERROU:
                        ETAT["voix_coupees"] += 1
                s["top_confirme"] = top
            s["top"] = top
            res["recul"] = recul
            res["recules"] = s["recules"]
            res["recules_visibles"] = s.get("recules_visibles", 0)
            res["voix_gen"] = VOIX_SERVICE.etat()["gen"]
            self._json(res)
        elif u.path == "/api/flux":
            q = (p.get("q") or [""])[0].strip()
            if not q:
                self._json({"erreur": "vide"})
                return
            with VERROU:
                ETAT["requetes"] += 1
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            if MOTEUR is None:
                self._sse({"type": "erreur", "erreur": "moteur absent"})
                return
            sid = (p.get("sid") or [""])[0].strip() or None
            try:
                for ev in MOTEUR.flux(q, session=sid):
                    self._sse(ev)
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif u.path == "/api/bloc":
            q = (p.get("q") or [""])[0].strip()
            if not q or MOTEUR is None:
                self._json({"erreur": "vide"})
                return
            with VERROU:
                ETAT["requetes"] += 1
                ETAT["temoin"] += 1
            sid = (p.get("sid") or [""])[0].strip() or None
            self._json(MOTEUR.bloc(q, session=sid))
        else:
            self._corps(404, b"absent", "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[flux29] " + (fmt % args) + "\n")


def main() -> None:
    global MOTEUR
    ap = argparse.ArgumentParser(description="S29-FLUX : le canal vivant")
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--temoin-seul", action="store_true",
                    help="aucun professeur : le local repond, le reste est refuse")
    ap.add_argument("--phase", default=PHASE,
                    help="phase de la barriere pour le professeur (defaut %s)" % PHASE)
    ap.add_argument("--candidat", default=None,
                    help="candidat du relais (defaut : le maitre sortant "
                         "publie dans data/lab/s25/barriere.json)")
    a = ap.parse_args()
    if a.temoin_seul:
        MOTEUR = Moteur(prof=None)
        print("[flux29] http://127.0.0.1:%d  (local seul, aucun appel possible)" % a.port,
              flush=True)
    else:
        code = a.candidat
        if code is None:
            # le maitre sortant publie dans la barriere est le defaut : un
            # redemarrage sans flag redonne le meme canal, jamais un autre.
            try:
                etat_ = json.loads((ROOT / "data" / "lab" / "s25" / "barriere.json")
                                   .read_text(encoding="utf-8"))
                code = etat_["maitre_sortant"]["code"]
            except Exception:                            # noqa: BLE001
                code = "C1"
        MOTEUR = Moteur(prof=Prof(code, phase=a.phase))
        print("[flux29] http://127.0.0.1:%d  (triplets %d, phase %s, candidat %s)"
              % (a.port, len(MOTEUR.rapide.triplets), a.phase, code), flush=True)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    main()
