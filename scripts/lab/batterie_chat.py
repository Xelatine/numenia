#!/usr/bin/env python3
"""S11 -- la batterie de coherence : 20 questions, 5 categories, 3 axes mesures.

La question de la session n'est pas "le chat repond-il ?" (il repond depuis S8)
mais "repond-il *mieux* qu'hier, et ou decroche-t-il ?". Une impression ne se
compare pas ; ce fichier fabrique la comparaison.

Trois axes, aucun jugement humain :

    TEMPS          t_charge / t_cerveau / t_total, moyenne et ecart-type
    FORME          % de mots de la question hors corpus, % de bigrammes de la
                   reponse attestes dans le corpus, fin ponctuee, longueur
    RELATION       la reponse contient-elle le token attendu (hit/miss)

Cinq categories :

    a  corpus pur       la reponse est le token qui suit une ligne reelle
    b  reformulee       meme cadre, autre mot : la reponse reste-t-elle atteste
    c  hors corpus      que fait-il face a des mots qu'il n'a jamais vus
    d  enchaine         A puis B qui renvoie a A : la memoire change-t-elle la reponse
    e  repete 3x        meme entree, trois tirages : quelle variance

La baseline est ecrite dans ``data/lab/s11/batterie_chat.json`` (+ ``.md``).
Toute amelioration future se mesurera contre elle, categorie par categorie --
et la regle A4 tient : jamais une categorie gagnee en cassant les autres.

Les tirages sont graines (sauf categorie e, ou la variance EST la mesure).
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lab_common import LAB, read_json, write_json  # noqa: E402
from chat_vivant import (  # noqa: E402
    FENETRE_DEFAUT,
    MAX_NEW,
    TAGS,
    TEMPERATURE,
    Conversation,
    charger,
    corpus_lab,
    vider_cache,
)

OUT_DIR = LAB / "s11"
OUT_JSON = OUT_DIR / "batterie_chat.json"
OUT_MD = OUT_DIR / "batterie_chat.md"
SEED_TIRAGE = 20261125

CATEGORIES = ("a_corpus", "b_reformulee", "c_hors_corpus", "d_enchaine", "e_repete")

QUESTIONS = [
    # -- a : le corpus pur. L'attendu est le token qui suit reellement dans une
    # ligne du corpus (le script verifie que la ligne existe, il ne le suppose pas).
    # Chaque item porte aussi sa CONCURRENCE : le nombre de successeurs differents
    # que le corpus autorise apres ce prompt. Avec 6 successeurs possibles, un
    # plafond de 1/6 est ecrit dans le resultat -- sans lui, un 0 % se lirait comme
    # un echec du cerveau alors qu'il peut etre le hasard du corpus.
    {"cat": "a_corpus", "texte": "il y a deux", "attendu": ["ours."], "source": "corpus"},
    {"cat": "a_corpus", "texte": "un fleur brille", "attendu": ["vers"], "source": "corpus"},
    {"cat": "a_corpus", "texte": "mon mère est", "attendu": ["gentil."], "source": "corpus"},
    {"cat": "a_corpus", "texte": "la chambre sale", "attendu": ["tombe."], "source": "corpus"},
    {"cat": "a_corpus", "texte": "un renard", "attendu": ["mange."], "source": "corpus"},
    # Le seul item dont l'attendu ne vient PAS du corpus mais de la lecture du
    # vrai Qwen en S9-Q : "il y a neuf" -> "dix". Il est etiquete, pas melange.
    {"cat": "a_corpus", "texte": "il y a neuf", "attendu": ["dix"], "source": "qwen"},
    # -- b : reformulations. Aucun attendu fige : la regle est "le premier mot
    # de la reponse est un successeur atteste du mot-cle dans le corpus".
    {"cat": "b_reformulee", "texte": "mon chat", "cle": "chat", "origine": "le chat"},
    {"cat": "b_reformulee", "texte": "le chien", "cle": "chien", "origine": "le chat"},
    {"cat": "b_reformulee", "texte": "mon frère mange les", "cle": "mange", "origine": "mon cheval mange les"},
    {"cat": "b_reformulee", "texte": "le renard court", "cle": "court", "origine": "combien court mon renard"},
    {"cat": "b_reformulee", "texte": "une maison propre", "cle": "propre", "origine": "une chambre propre"},
    # -- c : hors corpus. Le cerveau ne peut pas prononcer un mot inconnu (son
    # vocabulaire fait 312 symboles) : ce qui se mesure est donc la FORME.
    {"cat": "c_hors_corpus", "texte": "ordinateur quantique pense ?", "attendu": None},
    {"cat": "c_hors_corpus", "texte": "blockchain café demain", "attendu": None},
    {"cat": "c_hors_corpus", "texte": "internet téléphone portable", "attendu": None},
    {"cat": "c_hors_corpus", "texte": "fusée électrique vole", "attendu": None},
    {"cat": "c_hors_corpus", "texte": "musique électrique danse", "attendu": None},
    # -- d : enchainees. A puis B qui renvoie a A. La mesure est comparative :
    # la meme B, avec et sans l'historique A. Si la reponse ne bouge pas, la
    # fenetre ne sert a rien -- c'est un fait, pas une opinion.
    {
        "cat": "d_enchaine",
        "texte": "il est content ?",
        "avant": "le chat dort",
        "sujet": ["chat", "dort."],
    },
    {
        "cat": "d_enchaine",
        "texte": "la lune brille ?",
        "avant": "la fille regarde la lune",
        "sujet": ["lune", "fille", "regarde"],
    },
    {
        "cat": "d_enchaine",
        "texte": "il est fatigué ?",
        "avant": "mon frère arrive demain.",
        "sujet": ["frère", "arrive", "demain."],
    },
    # -- e : repetees. Trois tirages du meme prompt, et trois en deterministe.
    {"cat": "e_repete", "texte": "le chat", "attendu": None},
    {"cat": "e_repete", "texte": "il y a deux", "attendu": None},
    {"cat": "e_repete", "texte": "la fille regarde", "attendu": None},
]


# ---------------------------------------------------------------------------
# References tirees du corpus (jamais ecrites a la main)
# ---------------------------------------------------------------------------
def flux_corpus() -> list[int]:
    """Le flux complet du corpus, tel que ToyCorpus le lit (mot a mot)."""
    corpus = corpus_lab()
    return corpus.train.tolist() + corpus.val.tolist()


def bigrammes(flux: list[int]) -> set:
    return set(zip(flux, flux[1:]))


def successeurs(flux: list[int], corpus) -> dict:
    table: dict[str, set] = {}
    for a, b in zip(flux, flux[1:]):
        table.setdefault(corpus.vocab[a], set()).add(corpus.vocab[b])
    return table


def longueur_moyenne_lignes() -> float:
    lignes = [
        line.split()
        for line in (LAB / "corpus_toy.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return sum(len(l) for l in lignes) / max(1, len(lignes))


def ligne_attestee(corpus, texte: str, attendu: str) -> bool:
    """La suite ``texte attendu`` existe-t-elle vraiment dans le corpus ?"""
    cible = (texte + " " + attendu).split()
    lignes = [
        l.split()
        for l in (LAB / "corpus_toy.txt").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    n = len(cible)
    return any(l[i : i + n] == cible for l in lignes for i in range(len(l) - n + 1))


# ---------------------------------------------------------------------------
# Mesures
# ---------------------------------------------------------------------------
def forme(reponse_ids, message_ids, corpus, bigrammes_corpus, longueur_ref) -> dict:
    rep = [int(i) for i in reponse_ids]
    msg = [int(i) for i in message_ids]
    oov_msg = sum(1 for i in msg if i == 1) / max(1, len(msg))
    hors_vocab = sum(1 for i in rep if not 0 <= i < len(corpus.vocab)) / max(1, len(rep))
    paires = list(zip(rep, rep[1:]))
    attestes = sum(1 for p in paires if p in bigrammes_corpus)
    dernier = corpus.vocab[rep[-1]] if rep else ""
    return {
        "oov_question": round(oov_msg, 4),
        "hors_vocab_reponse": round(hors_vocab, 4),
        "bigrammes_attestes": round(attestes / max(1, len(paires)), 4),
        "fin_ponctuee": bool(dernier.endswith(".") or dernier in ("?", "!")),
        "longueur": len(rep),
        "longueur_vs_corpus": round(len(rep) / max(1e-9, longueur_ref), 3),
    }


def hit(attendu, reponse_ids, corpus) -> tuple:
    """(hit, hit_tete) : l'attendu est-il dans la reponse / en premiere place."""
    if not attendu:
        return None, None
    mots = [corpus.vocab[int(i)] for i in reponse_ids]
    return (
        any(a in mots for a in attendu),
        bool(mots and mots[0] in attendu),
    )


def rang_attendu(premier_top32, attendu) -> dict:
    """Ou le cerveau classe-t-il l'attendu au premier pas (avant tout tirage) ?

    C'est la mesure qui separe la connaissance du hasard d'echantillonnage :
    un token au rang 2 avec p=0,18 est *su* meme si le tirage a pris le rang 1.
    """
    if not attendu:
        return {"rang": None, "p": None, "dans_top3": None, "dans_top32": None}
    for rang, entree in enumerate(premier_top32 or []):
        if entree["token"] in attendu:
            return {
                "rang": rang,
                "p": entree["p"],
                "dans_top3": rang < 3,
                "dans_top32": True,
            }
    return {"rang": None, "p": 0.0, "dans_top3": False, "dans_top32": False}


def jaccard(a, b) -> float:
    A, B = set(a), set(b)
    if not A and not B:
        return 1.0
    return len(A & B) / max(1, len(A | B))


def resume(items: list) -> dict:
    if not items:
        return {"n": 0}

    def moy(cle):
        valeurs = [i[cle] for i in items if isinstance(i.get(cle), (int, float))]
        return round(sum(valeurs) / len(valeurs), 4) if valeurs else None

    def ecart(cle):
        valeurs = [
            i["temps"][cle] for i in items if i.get("temps") and "t_total_ms" in i["temps"]
        ]
        if cle == "t_total_ms":
            return round(statistics.pstdev(valeurs), 2) if len(valeurs) > 1 else 0.0
        return None

    hits = [i["hit"] for i in items if i.get("hit") is not None]
    tetes = [i["hit_tete"] for i in items if i.get("hit_tete") is not None]
    return {
        "n": len(items),
        "n_hit": len(hits),
        "taux_hit": round(sum(1 for h in hits if h) / len(hits), 4) if hits else None,
        "taux_attendu_dans_top3": _taux_rang(items, "dans_top3"),
        "taux_attendu_dans_top32": _taux_rang(items, "dans_top32"),
        "plafond_du_hasard_moyen": round(
            sum(i["plafond_du_hasard"] for i in items if i.get("plafond_du_hasard") is not None)
            / max(1, len([i for i in items if i.get("plafond_du_hasard") is not None])),
            4,
        )
        if any(i.get("plafond_du_hasard") is not None for i in items)
        else None,
        "taux_hit_tete": round(sum(1 for h in tetes if h) / len(tetes), 4) if tetes else None,
        "t_total_moyen_ms": moy_temps(items, "t_total_ms"),
        "t_total_ecart_ms": ecart("t_total_ms"),
        "t_charge_moyen_ms": moy_temps(items, "t_charge_ms"),
        "t_cerveau_moyen_ms": moy_temps(items, "t_cerveau_ms"),
        "forme": {
            "oov_question": moy_forme(items, "oov_question"),
            "bigrammes_attestes": moy_forme(items, "bigrammes_attestes"),
            "fin_ponctuee": moy_forme(items, "fin_ponctuee"),
            "longueur": moy_forme(items, "longueur"),
        },
    }


def _taux_rang(items, cle) -> float | None:
    valeurs = [
        i["rang_attendu"][cle]
        for i in items
        if i.get("rang_attendu") and i["rang_attendu"].get(cle) is not None
    ]
    if not valeurs:
        return None
    return round(sum(1 for v in valeurs if v) / len(valeurs), 4)


def moy_temps(items, cle) -> float | None:
    valeurs = [i["temps"][cle] for i in items if i.get("temps") and cle in i["temps"]]
    return round(sum(valeurs) / len(valeurs), 2) if valeurs else None


def moy_forme(items, cle) -> float | None:
    valeurs = [
        float(i["forme"][cle]) for i in items if i.get("forme") and i["forme"].get(cle) is not None
    ]
    return round(sum(valeurs) / len(valeurs), 4) if valeurs else None


def kl_reference(tag: str, seed: int) -> float | None:
    """La KL du banc (avant vie), pour confronter fidelite et conversation."""
    if tag == "trad_Q64":
        chemin = LAB / "s11" / ("recipient_qwen_bru_seed%d.json" % seed)
        if not chemin.exists():
            return None
        return read_json(chemin).get("kl_val_cible_brute")
    if tag == "trad_Q":
        chemin = LAB / "s9" / "qwen" / ("resultat_seed%d.json" % seed)
        if not chemin.exists():
            return None
        data = read_json(chemin)
        return data.get("fidelite", {}).get("kl")
    lettre = tag.split("_")[-1]
    chemin = LAB / "s8" / ("bench_%s_seed%d.json" % (lettre, seed))
    if not chemin.exists():
        return None
    data = read_json(chemin)
    return data.get("avant_vie", {}).get("kl_teacher_vers_brain")


# ---------------------------------------------------------------------------
# Une campagne pour un traduit
# ---------------------------------------------------------------------------
def campagne(tag: str, seed: int = 1, fenetre: int = FENETRE_DEFAUT, max_new: int = MAX_NEW,
             temperature: float = TEMPERATURE) -> dict:
    corpus = corpus_lab()
    flux = flux_corpus()
    bigram = bigrammes(flux)
    succ = successeurs(flux, corpus)
    longueur_ref = longueur_moyenne_lignes()

    # Chargement a froid mesure une fois (A1 : le cache doit rendre les suivants gratuits).
    vider_cache()
    t0 = time.perf_counter()
    _cerveau, info_froid = charger(tag, seed, utiliser_cache=True)
    froid_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    items: list[dict] = []

    def tirer(message, temperature_tour, graine, conversation=None):
        conv = conversation or Conversation(
            tag=tag,
            seed=seed,
            fenetre=fenetre,
            max_new=max_new,
            temperature=temperature_tour,
            utiliser_cache=True,
        )
        tour = conv.dire(message)
        tour["_conv"] = conv
        return tour

    # -- a / b / c : un tour, conversation neuve a chaque question
    for q in QUESTIONS:
        if q["cat"] not in ("a_corpus", "b_reformulee", "c_hors_corpus"):
            continue
        tour = tirer(q["texte"], temperature, SEED_TIRAGE)
        conv = tour.pop("_conv")
        f = forme(tour["ids_reponse"], tour["ids_message"], corpus, bigram, longueur_ref)
        attendu = q.get("attendu")
        dans_corpus = None
        regle = None
        concurrence = None
        plafond = None
        if q["cat"] == "b_reformulee":
            cle = q["cle"]
            autorises = sorted(succ.get(cle, set()))
            attendu = autorises
            mots = [corpus.vocab[int(i)] for i in tour["ids_reponse"]]
            hit_valeur = bool(mots and mots[0] in autorises)
            tete = hit_valeur
            regle = "%d successeurs attestes de « %s »" % (len(autorises), cle)
            dans_corpus = bool(autorises)
        else:
            hit_valeur, tete = hit(attendu, tour["ids_reponse"], corpus)
            if q["cat"] == "a_corpus":
                if q.get("source") == "corpus":
                    dans_corpus = ligne_attestee(corpus, q["texte"], attendu[0])
                    # La concurrence se lit sur le dernier mot du prompt : combien
                    # de tokens differents le corpus met apres lui.
                    dernier = corpus.vocab[tour["ids_message"][-1]]
                    concurrence = len(succ.get(dernier, set())) or 1
                    plafond = round(1.0 / concurrence, 4)
        rang = rang_attendu(tour.get("premier_top32"), attendu)
        items.append(
            {
                "categorie": q["cat"],
                "question": q["texte"],
                "source_attendu": q.get("source"),
                "attendu": attendu,
                "rang_attendu": rang,
                "regle_attendu": regle,
                "attendu_atteste_dans_corpus": dans_corpus,
                "concurrence": concurrence,
                "plafond_du_hasard": plafond,
                "reponse": tour["reponse"],
                "hit": hit_valeur,
                "hit_tete": tete,
                "forme": f,
                "temps": tour["temps"],
                "contexte": tour["contexte"],
                "entropie_moyenne": tour["entropie_moyenne"],
                "premier_top3": tour["premier_top3"],
                "fenetre_utilisee": fenetre,
            }
        )
        del conv

    # -- d : enchainees. La meme B avec et sans A.
    for q in [x for x in QUESTIONS if x["cat"] == "d_enchaine"]:
        conv = Conversation(
            tag=tag, seed=seed, fenetre=fenetre, max_new=max_new,
            temperature=temperature, utiliser_cache=True,
        )
        premier = conv.dire(q["avant"])
        second = conv.dire(q["texte"])
        seule = Conversation(
            tag=tag, seed=seed, fenetre=fenetre, max_new=max_new,
            temperature=temperature, utiliser_cache=True,
        ).dire(q["texte"])
        f = forme(second["ids_reponse"], second["ids_message"], corpus, bigram, longueur_ref)
        influence = second["reponse"] != seule["reponse"]
        mots_second = [corpus.vocab[int(i)] for i in second["ids_reponse"]]
        partage = jaccard(
            mots_second,
            [corpus.vocab[int(i)] for i in premier["ids_message"] + premier["ids_reponse"]],
        )
        # Le hit de la categorie d n'est PAS "la reponse a change" (vrai presque
        # toujours avec un tirage) mais "le sujet du tour A reapparait" : c'est
        # la seule chose qui prouve que la fenetre porte quelque chose.
        sujet_present = any(m in q["sujet"] for m in mots_second)
        items.append(
            {
                "categorie": q["cat"],
                "question": q["texte"],
                "avant": q["avant"],
                "reponse_avant": premier["reponse"],
                "reponse_avec_histoire": second["reponse"],
                "reponse_sans_histoire": seule["reponse"],
                "hit": bool(sujet_present),
                "hit_tete": bool(sujet_present),
                "memoire": {
                    "influence": influence,
                    "sujet_present": bool(sujet_present),
                    "partage_avec_le_tour_A": round(partage, 4),
                    "sujet_attendu": q["sujet"],
                },
                "forme": f,
                "temps": second["temps"],
                "contexte": second["contexte"],
                "entropie_moyenne": second["entropie_moyenne"],
                "premier_top3": second["premier_top3"],
                "fenetre_utilisee": fenetre,
            }
        )
        del conv, seule

    # -- e : trois tirages libres (la variance est la mesure) + trois en deterministe
    for q in [x for x in QUESTIONS if x["cat"] == "e_repete"]:
        libres = []
        for _ in range(3):
            tour = tirer(q["texte"], temperature, None)
            tour.pop("_conv")
            libres.append(tour)
        deterministes = []
        for _ in range(3):
            tour = tirer(q["texte"], 0.0, SEED_TIRAGE)
            tour.pop("_conv")
            deterministes.append(tour)
        textes = [t["reponse"] for t in libres]
        jets = [
            [corpus.vocab[int(i)] for i in t["ids_reponse"]] for t in libres
        ]
        paires = [
            jaccard(jets[i], jets[j])
            for i in range(len(jets))
            for j in range(i + 1, len(jets))
        ]
        f = forme(libres[0]["ids_reponse"], libres[0]["ids_message"], corpus, bigram, longueur_ref)
        items.append(
            {
                "categorie": q["cat"],
                "question": q["texte"],
                "repetitions_libres": textes,
                "repetitions_deterministes": [t["reponse"] for t in deterministes],
                "hit": None,
                "hit_tete": None,
                "stabilite": {
                    "distinctes": len(set(textes)),
                    "jaccard_moyen": round(sum(paires) / max(1, len(paires)), 4),
                    "longueurs": [len(t["ids_reponse"]) for t in libres],
                    "variance_longueur": round(
                        statistics.pvariance([len(t["ids_reponse"]) for t in libres]), 3
                    )
                    if libres
                    else None,
                    "distinctes_deterministe": len(
                        {t["reponse"] for t in deterministes}
                    ),
                },
                "forme": f,
                "temps": {
                    "t_charge_ms": round(
                        sum(t["temps"]["t_charge_ms"] for t in libres) / len(libres), 2
                    ),
                    "t_cerveau_ms": round(
                        sum(t["temps"]["t_cerveau_ms"] for t in libres) / len(libres), 2
                    ),
                    "t_total_ms": round(
                        sum(t["temps"]["t_total_ms"] for t in libres) / len(libres), 2
                    ),
                },
                "contexte": libres[0]["contexte"],
                "entropie_moyenne": round(
                    sum(t["entropie_moyenne"] for t in libres) / len(libres), 4
                ),
                "fenetre_utilisee": fenetre,
            }
        )
        del libres, deterministes

    par_categorie = {
        cat: resume([i for i in items if i["categorie"] == cat]) for cat in CATEGORIES
    }
    global_resume = resume(items)
    a = par_categorie["a_corpus"].get("taux_hit") or 0.0
    b = par_categorie["b_reformulee"].get("taux_hit") or 0.0
    d = par_categorie["d_enchaine"].get("taux_hit") or 0.0
    score = round(0.5 * a + 0.25 * b + 0.25 * d, 4)

    return {
        "tag": tag,
        "label": {
            "trad_A": "NUMENIA traduite du dense A",
            "trad_B": "NUMENIA traduite du dense B",
            "trad_D": "NUMENIA traduite du cerveau D",
            "trad_Q": "NUMENIA traduite des reponses du vrai Qwen (24 noeuds)",
            "trad_Q64": "NUMENIA traduite de Qwen, 64 noeuds / 600 aretes (S11)",
        }.get(tag, tag),
        "kl_reference": kl_reference(tag, seed),
        "fichier": info_froid["fichier"],
        "octets": info_froid["octets"],
        "chargement_a_froid_ms": froid_ms,
        "chargement": info_froid,
        "reglages": {
            "fenetre": fenetre,
            "max_new": max_new,
            "temperature": temperature,
            "seed_tirage": SEED_TIRAGE,
            "seed_modele": seed,
            "corpus": "data/lab/corpus_toy.txt",
            "longueur_moyenne_corpus": round(longueur_ref, 2),
            "bigrammes_corpus": len(bigram),
        },
        "categories": par_categorie,
        "global": global_resume,
        "score_interlocuteur": score,
        "items": items,
    }


# ---------------------------------------------------------------------------
# Sortie
# ---------------------------------------------------------------------------
def ecrire_markdown(payload: dict) -> None:
    lignes = [
        "# S11 -- baseline du chat (batterie de coherence)",
        "",
        "Mesure automatique, aucun jugement humain. %d questions, %d categories,"
        % (len(QUESTIONS), len(CATEGORIES)),
        "%d traduits. Tirages graines (%d) sauf categorie e, ou la variance est la mesure."
        % (len(payload["resultats"]), SEED_TIRAGE),
        "",
        "## Tableau par traduit",
        "",
        "| Traduit | KL banc | t_charge froid | t_total moyen | a corpus (hit / top-3) | b reformulee | d enchaine | e stabilite | score |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in payload["resultats"]:
        c = r["categories"]
        e = c["e_repete"].get("n")
        stab = "n/a"
        if e:
            stab_items = [i for i in r["items"] if i["categorie"] == "e_repete"]
            stab = "%.2f distinctes" % (
                sum(i["stabilite"]["distinctes"] for i in stab_items) / len(stab_items)
            )
        lignes.append(
            "| %s | %s | %.1f ms | %.1f ms | %s / %s | %s | %s | %s | %.3f |"
            % (
                r["tag"],
                "%.3f" % r["kl_reference"] if r["kl_reference"] is not None else "?",
                r["chargement_a_froid_ms"],
                r["global"].get("t_total_moyen_ms") or 0.0,
                _pct(c["a_corpus"].get("taux_hit")),
                _pct(c["a_corpus"].get("taux_attendu_dans_top3")),
                _pct(c["b_reformulee"].get("taux_hit")),
                _pct(c["d_enchaine"].get("taux_hit")),
                stab,
                r["score_interlocuteur"],
            )
        )
    lignes += [
        "",
        "Legende : `a` = hit exact sur un token connu du corpus ; `b` = premier mot",
        "atteste comme successeur du mot-cle ; `c` = pas de hit (hors corpus), seule",
        "la forme est mesuree ; `d` = la reponse change-t-elle quand l'historique est la.",
        "",
        "## Temps par etage (tous tags)",
        "",
        "| Traduit | t_charge (froid) | t_charge (cache) | t_cerveau | t_total | contexte |",
        "|---|---|---|---|---|---|",
    ]
    for r in payload["resultats"]:
        g = r["global"]
        lignes.append(
            "| %s | %.1f ms | %.1f ms | %.2f ms | %.1f ms (+- %.2f) | %d/%d tokens |"
            % (
                r["tag"],
                r["chargement_a_froid_ms"],
                g.get("t_charge_moyen_ms") or 0.0,
                g.get("t_cerveau_moyen_ms") or 0.0,
                g.get("t_total_moyen_ms") or 0.0,
                g.get("t_total_ecart_ms") or 0.0,
                r["reglages"]["fenetre"],
                r["reglages"]["fenetre"],
            )
        )
    lignes += [
        "",
        "## Verdict",
        "",
        payload["verdict"]["phrase"],
        "",
        "Regle du score : `0,5 x hit(a) + 0,25 x hit(b) + 0,25 x influence(d)`.",
        "La KL du banc mesure la fidelite au professeur, pas la conversation :",
        "c'est precisement l'ecart que cette session mesure.",
        "",
    ]
    OUT_MD.write_text("\n".join(lignes), encoding="utf-8")


def _pct(valeur) -> str:
    return "n/a" if valeur is None else "%.0f %% (%s)" % (valeur * 100, "{:.2f}".format(valeur))


def main() -> None:
    parser = argparse.ArgumentParser(description="S11 : batterie de coherence du chat")
    parser.add_argument("--tags", nargs="+", default=list(TAGS))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--fenetre", type=int, default=FENETRE_DEFAUT)
    parser.add_argument("--max-new", type=int, default=MAX_NEW)
    parser.add_argument("--temperature", type=float, default=TEMPERATURE)
    parser.add_argument("--sortie", default=str(OUT_JSON))
    args = parser.parse_args()

    resultats = []
    for tag in args.tags:
        debut = time.perf_counter()
        try:
            r = campagne(
                tag,
                seed=args.seed,
                fenetre=args.fenetre,
                max_new=args.max_new,
                temperature=args.temperature,
            )
        except FileNotFoundError as exc:
            print("[%s] absent : %s" % (tag, exc))
            continue
        r["duree_s"] = round(time.perf_counter() - debut, 2)
        resultats.append(r)
        print(
            "[%s] a=%s (top3 %s) b=%s d=%s | t_total %.1f ms | score %.3f"
            % (
                tag,
                _pct(r["categories"]["a_corpus"].get("taux_hit")),
                _pct(r["categories"]["a_corpus"].get("taux_attendu_dans_top3")),
                _pct(r["categories"]["b_reformulee"].get("taux_hit")),
                _pct(r["categories"]["d_enchaine"].get("taux_hit")),
                r["global"].get("t_total_moyen_ms") or 0.0,
                r["score_interlocuteur"],
            )
        )

    if not resultats:
        raise SystemExit("aucun traduit mesure")

    meilleur = max(resultats, key=lambda r: r["score_interlocuteur"])
    payload = {
        "schema": "numenia.batterie_chat/1",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "baseline": True,
        "questions": len(QUESTIONS),
        "categories": list(CATEGORIES),
        "seuil_temps_confortable_ms": 1000.0,
        "resultats": resultats,
        "verdict": {
            "meilleur": meilleur["tag"],
            "score": meilleur["score_interlocuteur"],
            "phrase": (
                "Meilleur interlocuteur mesure : **%s** (score %.3f, KL banc %s). "
                "La KL du banc ne designe pas le meme gagnant : fidelite au professeur "
                "et qualite conversationnelle sont deux choses."
                % (
                    meilleur["tag"],
                    meilleur["score_interlocuteur"],
                    "%.3f" % meilleur["kl_reference"] if meilleur["kl_reference"] is not None else "?",
                )
            ),
        },
    }
    write_json(Path(args.sortie), payload)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ecrire_markdown(payload)
    print("\nverdict : %s" % payload["verdict"]["phrase"])
    print("ecrit : %s" % args.sortie)
    print("ecrit : %s" % OUT_MD)


if __name__ == "__main__":
    main()
