#!/usr/bin/env python3
"""S56 — banque v2 finale : 64 savoir, 24 apprentissage, 32 mémoire, 40 blagues.

Construite à partir de la v2 provisoire 40 items (S16 déjà reformulé) et de
120 nouveaux items relus.  Chaque item cite sa source, sa vérification et sa
revue d'ambiguïté.  La v1 et la v2 provisoire ne sont jamais réécrites.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S56 = ROOT / "data" / "lab" / "s56"
V2_40 = S56 / "banque_v2_40.json"
V2 = S56 / "banque_v2.json"
SEAL_V2 = S56 / "scellement_v2.json"
REVUE = S56 / "revue_ambiguite.json"
S55_BANK = ROOT / "data" / "lab" / "s55" / "banque.json"
S55_SEAL = ROOT / "data" / "lab" / "s55" / "scellement.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Constructeurs d'items
# ---------------------------------------------------------------------------

def qcm(id_: str, categorie: str, domaine: str, question: str, correct: str,
        wrongs: list[str], source: str, verification: str, explication: str) -> dict:
    if len(wrongs) != 3:
        raise ValueError(f"{id_}: 3 mauvaises options attendues")
    if correct in wrongs or len(set(wrongs)) != 3:
        raise ValueError(f"{id_}: options non distinctes")
    return {
        "id": id_,
        "categorie": categorie,
        "domaine": domaine,
        "type_reponse": "lettre",
        "question_brute": question,
        "correct": correct,
        "wrongs": wrongs,
        "source": source,
        "verification": verification,
        "explication": explication,
        "revue_ambiguite": "relue S56 : une seule réponse défendable",
    }


def finaliser_qcm(item: dict, lettre: str) -> dict:
    wrongs = list(item["wrongs"])
    autres = [l for l in "ABCD" if l != lettre]
    options = {l: w for l, w in zip(autres, wrongs)}
    options[lettre] = item["correct"]
    item["options"] = {l: options[l] for l in "ABCD"}
    item["bonne_lettre"] = lettre
    item["question"] = (
        item["question_brute"]
        + "\n"
        + "\n".join(f"{l}) {item['options'][l]}" for l in "ABCD")
        + "\nRéponds uniquement par la lettre A, B, C ou D."
    )
    for key in ("question_brute", "correct", "wrongs"):
        item.pop(key, None)
    return item


def attribuer_lettres(existing: list[dict], nouveaux: list[dict]) -> list[dict]:
    counts = Counter(it["bonne_lettre"] for it in existing if it["type_reponse"] == "lettre")
    resultat = []
    for item in nouveaux:
        lettre = min("ABCD", key=lambda l: (counts[l], "ABCD".index(l)))
        counts[lettre] += 1
        resultat.append(finaliser_qcm(item, lettre))
    return resultat


def memoire(id_: str, sous_type: str, position: str, texte: str, question: str,
            accepte: list[str]) -> dict:
    return {
        "id": id_,
        "categorie": "memoire_contexte",
        "sous_type": sous_type,
        "position": position,
        "type_reponse": "texte",
        "accepte": accepte,
        "question": texte.strip() + "\n" + question.strip(),
        "source": "Texte de l'énoncé ; la réponse est explicitement présente",
        "verification": "La réponse demandée figure telle quelle dans le texte ; aucun calcul n'est nécessaire.",
        "revue_ambiguite": "relue S56 : une seule réponse défendable",
    }


# ---------------------------------------------------------------------------
# 48 nouveaux items de savoir (12 par domaine)
# ---------------------------------------------------------------------------

SAVOIR_NEW = [
    # Français S17-S28
    qcm("S17", "savoir", "francais", "Quel est le pluriel du nom « cheval » ?", "chevaux", ["chevals", "chevauxs", "chevales"], "Dictionnaire de l'Académie française", "Pluriel en -aux des noms en -al.", "Le pluriel de « cheval » est « chevaux »."),
    qcm("S18", "savoir", "francais", "Quel est l'antonyme du mot « clair » ?", "obscur", ["lumineux", "transparent", "net"], "Le Robert, antonymes", "« Obscur » exprime l'absence de clarté.", "L'antonyme de « clair » est « obscur »."),
    qcm("S19", "savoir", "francais", "Quel est le futur simple du verbe « manger » à la première personne du singulier ?", "je mangerai", ["je mangerais", "je mangeais", "je mange"], "Bescherelle, conjugaison française", "Futur simple : radical manger- + terminaison -ai.", "« Je mangerai » est le futur simple ; « je mangerais » est le conditionnel."),
    qcm("S20", "savoir", "francais", "Quel est le participe passé masculin singulier du verbe « naître » ?", "né", ["naquis", "naîtra", "naissant"], "Bescherelle, conjugaison française", "Participe passé de naître : né.", "Le participe passé est « né »."),
    qcm("S21", "savoir", "francais", "Dans « L'homme qui parle », quelle est la nature du mot « qui » ?", "pronom relatif", ["adverbe", "préposition", "conjonction"], "Grammaire française : propositions relatives", "« Qui » reprend l'antécédent « l'homme » et introduit une relative.", "« Qui » est un pronom relatif."),
    qcm("S22", "savoir", "francais", "Quelle figure de style emploie « Il est fort comme un lion » ?", "comparaison", ["métaphore", "hyperbole", "personnification"], "Larousse, figures de style", "Présence de l'outil de comparaison « comme ».", "C'est une comparaison."),
    qcm("S23", "savoir", "francais", "Quel est le féminin du nom « acteur » ?", "actrice", ["acteuse", "acteure", "acteur"], "Le Robert, noms de métier", "Féminin irrégulier : acteur → actrice.", "Le féminin est « actrice »."),
    qcm("S24", "savoir", "francais", "Quel est le passé simple du verbe « aller » à la première personne du pluriel ?", "nous allâmes", ["nous allions", "nous sommes allés", "nous irons"], "Bescherelle, conjugaison française", "Passé simple : nous allâmes.", "« Nous allâmes » est le passé simple."),
    qcm("S25", "savoir", "francais", "Dans « Ce livre est intéressant », quelle est la fonction de « intéressant » ?", "attribut du sujet", ["sujet", "complément d'objet", "épithète"], "Grammaire française : attribut du sujet", "Après le verbe d'état « est », l'adjectif est attribut du sujet.", "« Intéressant » est attribut du sujet."),
    qcm("S26", "savoir", "francais", "Quel est le contraire du mot « toujours » ?", "jamais", ["souvent", "parfois", "encore"], "Le Robert, antonymes", "« Jamais » est l'antonyme de « toujours ».", "Le contraire est « jamais »."),
    qcm("S27", "savoir", "francais", "Quel est le pluriel du nom « journal » ?", "journaux", ["journals", "journauxs", "journales"], "Dictionnaire de l'Académie française", "Pluriel en -aux des noms en -al.", "Le pluriel est « journaux »."),
    qcm("S28", "savoir", "francais", "Dans « sous la table », quelle est la nature du mot « sous » ?", "préposition", ["adverbe", "conjonction", "pronom"], "Grammaire française : prépositions", "« Sous » introduit le groupe nominal « la table ».", "« Sous » est une préposition."),
    # Maths S29-S40
    qcm("S29", "savoir", "maths", "Combien font 9 × 8 ?", "72", ["64", "81", "70"], "Calcul élémentaire", "9 × 8 = 72.", "9 × 8 = 72."),
    qcm("S30", "savoir", "maths", "Combien font 144 ÷ 12 ?", "12", ["10", "14", "11"], "Calcul élémentaire", "12 × 12 = 144.", "144 ÷ 12 = 12."),
    qcm("S31", "savoir", "maths", "Combien vaut 2^5 ?", "32", ["25", "16", "64"], "Calcul élémentaire : puissances", "2 × 2 × 2 × 2 × 2 = 32.", "2^5 = 32."),
    qcm("S32", "savoir", "maths", "Quel est le périmètre d'un carré de côté 7 cm ?", "28 cm", ["14 cm", "49 cm", "21 cm"], "Géométrie : périmètre du carré", "Périmètre = 4 × côté = 4 × 7 = 28 cm.", "Le périmètre est 28 cm."),
    qcm("S33", "savoir", "maths", "Combien vaut 15 % de 200 ?", "30", ["15", "20", "45"], "Calcul : pourcentage", "15 % de 200 = 0,15 × 200 = 30.", "15 % de 200 vaut 30."),
    qcm("S34", "savoir", "maths", "Quelle est la moyenne des nombres 4, 8 et 12 ?", "8", ["6", "10", "12"], "Calcul : moyenne", "(4 + 8 + 12) / 3 = 24 / 3 = 8.", "La moyenne est 8."),
    qcm("S35", "savoir", "maths", "Quel est le PGCD de 12 et 18 ?", "6", ["3", "12", "36"], "Arithmétique : PGCD", "Diviseurs communs : 1, 2, 3, 6 ; le plus grand est 6.", "Le PGCD est 6."),
    qcm("S36", "savoir", "maths", "Quelle fraction est égale à 0,25 ?", "1/4", ["1/2", "2/5", "1/5"], "Calcul : fractions et décimaux", "0,25 = 25/100 = 1/4.", "0,25 = 1/4."),
    qcm("S37", "savoir", "maths", "Quelle est l'aire d'un triangle de base 10 cm et de hauteur 6 cm ?", "30 cm²", ["60 cm²", "16 cm²", "15 cm²"], "Géométrie : aire du triangle", "Aire = (base × hauteur) / 2 = (10 × 6) / 2 = 30 cm².", "L'aire est 30 cm²."),
    qcm("S38", "savoir", "maths", "Combien vaut 3/5 de 50 ?", "30", ["25", "35", "20"], "Calcul : fraction d'un nombre", "50 / 5 = 10 ; 3 × 10 = 30.", "3/5 de 50 vaut 30."),
    qcm("S39", "savoir", "maths", "Si 2x = 18, combien vaut x ?", "9", ["6", "16", "36"], "Algèbre : équation du premier degré", "x = 18 / 2 = 9.", "x vaut 9."),
    qcm("S40", "savoir", "maths", "Quel est le rayon d'un cercle de diamètre 14 cm ?", "7 cm", ["14 cm", "28 cm", "3,5 cm"], "Géométrie : cercle", "Rayon = diamètre / 2 = 14 / 2 = 7 cm.", "Le rayon est 7 cm."),
    # Histoire-géo S41-S52
    qcm("S41", "savoir", "histoire_geo", "Quelle est la capitale de l'Australie ?", "Canberra", ["Sydney", "Melbourne", "Perth"], "Encyclopædia Britannica : Australie", "Canberra est la capitale fédérale depuis 1927.", "La capitale est Canberra."),
    qcm("S42", "savoir", "histoire_geo", "En quelle année la Seconde Guerre mondiale s'est-elle terminée en Europe ?", "1945", ["1918", "1946", "1939"], "Histoire : capitulation allemande du 8 mai 1945", "L'Allemagne capitule le 8 mai 1945.", "La guerre s'achève en Europe en 1945."),
    qcm("S43", "savoir", "histoire_geo", "Qui a été le premier président de la Ve République française ?", "Charles de Gaulle", ["François Mitterrand", "Georges Pompidou", "René Coty"], "Histoire de France : Ve République", "Charles de Gaulle est élu en 1958 et investi en 1959.", "Le premier président est Charles de Gaulle."),
    qcm("S44", "savoir", "histoire_geo", "En quelle année le mur de Berlin est-il tombé ?", "1989", ["1961", "1991", "1975"], "Histoire : chute du mur de Berlin", "Le mur est ouvert le 9 novembre 1989.", "Le mur est tombé en 1989."),
    qcm("S45", "savoir", "histoire_geo", "Quel est le plus grand océan du monde ?", "l'océan Pacifique", ["l'océan Atlantique", "l'océan Indien", "l'océan Arctique"], "Géographie : océans", "Le Pacifique couvre environ un tiers de la surface terrestre.", "Le plus grand océan est le Pacifique."),
    qcm("S46", "savoir", "histoire_geo", "Quelle est la capitale du Canada ?", "Ottawa", ["Toronto", "Montréal", "Vancouver"], "Géographie : Canada", "Ottawa est la capitale fédérale du Canada.", "La capitale est Ottawa."),
    qcm("S47", "savoir", "histoire_geo", "Quelle organisation a été instituée par le traité de Rome en 1957 ?", "la CEE", ["l'OTAN", "l'ONU", "l'ALENA"], "Histoire : traité de Rome", "Le traité de Rome institue la Communauté économique européenne.", "Le traité de Rome institue la CEE."),
    qcm("S48", "savoir", "histoire_geo", "En quelle année Christophe Colomb atteint-il l'Amérique ?", "1492", ["1498", "1519", "1453"], "Histoire : voyages de Christophe Colomb", "Colomb atteint les Antilles en 1492.", "Colomb atteint l'Amérique en 1492."),
    qcm("S49", "savoir", "histoire_geo", "Quel est le plus haut sommet d'Afrique ?", "le Kilimandjaro", ["le mont Kenya", "le mont Blanc", "l'Everest"], "Géographie : relief de l'Afrique", "Le Kilimandjaro culmine à 5 895 m.", "Le plus haut sommet d'Afrique est le Kilimandjaro."),
    qcm("S50", "savoir", "histoire_geo", "Quelle est la capitale de la Grèce ?", "Athènes", ["Thessalonique", "Rome", "Istanbul"], "Géographie : Grèce", "Athènes est la capitale de la Grèce.", "La capitale est Athènes."),
    qcm("S51", "savoir", "histoire_geo", "En quelle année la Déclaration des droits de l'homme et du citoyen a-t-elle été adoptée ?", "1789", ["1791", "1848", "1948"], "Histoire : Révolution française", "Le texte est adopté le 26 août 1789.", "La Déclaration est adoptée en 1789."),
    qcm("S52", "savoir", "histoire_geo", "Quel fleuve traverse Le Caire ?", "le Nil", ["le Tigre", "l'Euphrate", "le Congo"], "Géographie : Égypte", "Le Caire est située sur les rives du Nil.", "Le fleuve est le Nil."),
    # Sciences S53-S64
    qcm("S53", "savoir", "sciences", "Quelle est la formule chimique de l'eau ?", "H2O", ["CO2", "O2", "H2O2"], "Chimie : molécule d'eau", "Une molécule d'eau comprend deux atomes d'hydrogène et un atome d'oxygène.", "La formule est H2O."),
    qcm("S54", "savoir", "sciences", "Quelle est la vitesse approximative de la lumière dans le vide ?", "300 000 km/s", ["300 km/s", "3 000 km/s", "30 000 km/s"], "Physique : vitesse de la lumière", "c ≈ 299 792 458 m/s, soit environ 300 000 km/s.", "La lumière se déplace à environ 300 000 km/s."),
    qcm("S55", "savoir", "sciences", "Quel organe pompe le sang dans le corps humain ?", "le cœur", ["le foie", "le poumon", "le rein"], "Anatomie humaine", "Le cœur est une pompe musculaire.", "L'organe est le cœur."),
    qcm("S56", "savoir", "sciences", "Quelle est l'unité de mesure de l'intensité électrique ?", "l'ampère", ["le volt", "l'ohm", "le watt"], "Physique : unités électriques", "L'intensité se mesure en ampères (A).", "L'unité est l'ampère."),
    qcm("S57", "savoir", "sciences", "Quel gaz est le plus abondant dans l'air sec ?", "le diazote", ["le dioxygène", "le dioxyde de carbone", "l'argon"], "Chimie : composition de l'air", "L'air sec contient environ 78 % de diazote.", "Le gaz le plus abondant est le diazote."),
    qcm("S58", "savoir", "sciences", "Quelle est la plus grande planète du Système solaire ?", "Jupiter", ["Saturne", "Neptune", "la Terre"], "Astronomie : Système solaire", "Jupiter est la plus massive et la plus grande planète.", "La plus grande planète est Jupiter."),
    qcm("S59", "savoir", "sciences", "Chez la plupart des êtres vivants, quelle molécule porte l'information génétique ?", "l'ADN", ["l'ARN messager", "la protéine", "le glucose"], "Biologie : génétique", "L'ADN est le support de l'information génétique.", "La molécule est l'ADN."),
    qcm("S60", "savoir", "sciences", "Quelle est la température d'ébullition de l'eau sous pression normale ?", "100 °C", ["0 °C", "50 °C", "212 °C"], "Physique : changement d'état de l'eau", "Sous 1 atm, l'eau bout à 100 °C.", "L'eau bout à 100 °C."),
    qcm("S61", "savoir", "sciences", "Quelle est l'unité de mesure de la force ?", "le newton", ["le joule", "le pascal", "le kilogramme"], "Physique : unités", "La force se mesure en newtons (N).", "L'unité est le newton."),
    qcm("S62", "savoir", "sciences", "Quel est le plus grand organe du corps humain ?", "la peau", ["le foie", "le poumon", "l'intestin grêle"], "Anatomie humaine", "La peau est l'organe le plus étendu et le plus lourd.", "Le plus grand organe est la peau."),
    qcm("S63", "savoir", "sciences", "Combien de planètes le Système solaire compte-t-il selon la définition de l'IAU de 2006 ?", "8", ["9", "10", "7"], "Astronomie : définition de l'IAU", "Pluton a été reclassée planète naine en 2006 ; il reste 8 planètes.", "Le Système solaire compte 8 planètes."),
    qcm("S64", "savoir", "sciences", "Quel physicien a formulé la théorie de la relativité générale ?", "Albert Einstein", ["Isaac Newton", "Galileo Galilei", "Niels Bohr"], "Physique : relativité générale", "Einstein publie la relativité générale en 1915.", "La théorie est d'Albert Einstein."),
]

# ---------------------------------------------------------------------------
# 18 nouveaux items d'apprentissage en contexte (A07-A24)
# ---------------------------------------------------------------------------

APPRENTISSAGE_NEW = [
    qcm("A07", "apprentissage_contexte", "regle_affine", "Apprends la règle à partir des exemples :\nf(1) = 1\nf(2) = 4\nf(4) = 10\nQuelle est la valeur de f(7) ?", "19", ["17", "21", "23"], "Règle affine explicite : f(x) = 3x − 2", "f(7) = 3 × 7 − 2 = 19.", "f(x) = 3x − 2, donc f(7) = 19."),
    qcm("A08", "apprentissage_contexte", "mapping_invente", "Dans une langue imaginaire : « kilo » veut dire 2, « milo » veut dire 5, « nilo » veut dire 8.\nCombien vaut « milo » + « kilo » ?", "7", ["6", "8", "10"], "Mapping explicite dans l'énoncé", "5 + 2 = 7.", "milo + kilo = 5 + 2 = 7."),
    qcm("A09", "apprentissage_contexte", "regle_numerique", "Une machine transforme les nombres ainsi :\n1 -> 5\n2 -> 7\n3 -> 9\nQue donne 5 ?", "13", ["11", "12", "15"], "Règle explicite : n → 2n + 3", "2 × 5 + 3 = 13.", "La règle est 2n + 3, donc 5 donne 13."),
    qcm("A10", "apprentissage_contexte", "symboles", "Si carré = 4, étoile = 6 et lune = 3, combien vaut carré × lune − étoile ?", "6", ["18", "12", "3"], "Symboles explicites dans l'énoncé", "4 × 3 − 6 = 12 − 6 = 6.", "Le calcul donne 6."),
    qcm("A11", "apprentissage_contexte", "syllogisme", "On sait que tous les A sont des B et qu'aucun B n'est C.\nQuelle affirmation est certaine ?", "Aucun A n'est C", ["Tous les A sont C", "Certains A sont C", "Aucun C n'est B"], "Syllogisme : tous les A sont B, aucun B n'est C", "Si A ⊂ B et B ∩ C = ∅, alors A ∩ C = ∅.", "Aucun A n'est C."),
    qcm("A12", "apprentissage_contexte", "regle_code", "Règle : chaque voyelle vaut 1 et chaque consonne vaut 2.\nQuel est le code du mot « chat » ?", "7", ["6", "8", "5"], "Règle explicite dans l'énoncé", "c=2, h=2, a=1, t=2 ; total 7.", "chat = 2 + 2 + 1 + 2 = 7."),
    qcm("A13", "apprentissage_contexte", "regle_numerique", "Une machine transforme les nombres ainsi :\n2 -> 4\n3 -> 9\n5 -> 25\nQue donne 9 ?", "81", ["18", "72", "99"], "Règle explicite : n → n²", "9² = 81.", "La règle est n², donc 9 donne 81."),
    qcm("A14", "apprentissage_contexte", "mapping_invente", "Dans une langue imaginaire : « un » veut dire 1, « deux » veut dire 2, « trois » veut dire 3.\nCombien vaut « deux » + « trois » ?", "5", ["4", "6", "23"], "Mapping explicite dans l'énoncé", "2 + 3 = 5.", "deux + trois = 2 + 3 = 5."),
    qcm("A15", "apprentissage_contexte", "regle_numerique", "Une machine transforme les nombres ainsi :\n1 -> 4\n2 -> 7\n3 -> 10\nQue donne 4 ?", "13", ["12", "14", "16"], "Règle explicite : n → 3n + 1", "3 × 4 + 1 = 13.", "La règle est 3n + 1, donc 4 donne 13."),
    qcm("A16", "apprentissage_contexte", "symboles", "Si cercle = 2, triangle = 4 et carré = 6, combien vaut cercle × carré − triangle ?", "8", ["10", "12", "4"], "Symboles explicites dans l'énoncé", "2 × 6 − 4 = 12 − 4 = 8.", "Le calcul donne 8."),
    qcm("A17", "apprentissage_contexte", "syllogisme", "On sait que tous les chats sont des mammifères et que tous les mammifères sont des animaux.\nQuelle affirmation est certaine ?", "Tous les chats sont des animaux", ["Tous les animaux sont des chats", "Aucun chat n'est un animal", "Certains chats ne sont pas des mammifères"], "Syllogisme : chats ⊂ mammifères ⊂ animaux", "La transitivité de l'inclusion donne chats ⊂ animaux.", "Tous les chats sont des animaux."),
    qcm("A18", "apprentissage_contexte", "regle_code", "Règle : A = 1, B = 2, C = 3, etc.\nQue vaut le code « CAB » ?", "6", ["5", "7", "9"], "Règle explicite dans l'énoncé", "C=3, A=1, B=2 ; total 6.", "CAB = 3 + 1 + 2 = 6."),
    qcm("A19", "apprentissage_contexte", "regle_affine", "Apprends la règle à partir des exemples :\nf(1) = 5\nf(2) = 9\nf(3) = 13\nQuelle est la valeur de f(5) ?", "21", ["20", "24", "16"], "Règle affine explicite : f(x) = 4x + 1", "f(5) = 4 × 5 + 1 = 21.", "f(x) = 4x + 1, donc f(5) = 21."),
    qcm("A20", "apprentissage_contexte", "mapping_invente", "Dans une langue imaginaire : « rouge » veut dire 3, « vert » veut dire 5, « bleu » veut dire 7.\nCombien vaut « vert » + « bleu » ?", "12", ["10", "11", "13"], "Mapping explicite dans l'énoncé", "5 + 7 = 12.", "vert + bleu = 5 + 7 = 12."),
    qcm("A21", "apprentissage_contexte", "regle_numerique", "Une machine transforme les nombres ainsi :\n1 -> 0\n2 -> 3\n3 -> 8\nQue donne 6 ?", "35", ["36", "34", "25"], "Règle explicite : n → n² − 1", "6² − 1 = 36 − 1 = 35.", "La règle est n² − 1, donc 6 donne 35."),
    qcm("A22", "apprentissage_contexte", "symboles", "Si étoile = 5, rond = 2 et triangle = 3, combien vaut étoile + rond × triangle ?", "11", ["21", "13", "10"], "Symboles explicites dans l'énoncé", "5 + 2 × 3 = 5 + 6 = 11.", "La multiplication est prioritaire : 5 + 6 = 11."),
    qcm("A23", "apprentissage_contexte", "syllogisme", "On sait qu'aucun oiseau n'est un poisson et que le pigeon est un oiseau.\nQuelle affirmation est certaine ?", "Le pigeon n'est pas un poisson", ["Le pigeon est un poisson", "Tous les poissons sont des oiseaux", "Certains oiseaux sont des poissons"], "Syllogisme : aucun oiseau n'est un poisson, le pigeon est un oiseau", "Le pigeon appartient aux oiseaux, disjoints des poissons.", "Le pigeon n'est pas un poisson."),
    qcm("A24", "apprentissage_contexte", "regle_code", "Règle : le code d'un mot est le nombre de ses lettres multiplié par 2.\nQuel est le code du mot « maison » ?", "12", ["6", "10", "14"], "Règle explicite dans l'énoncé", "« maison » a 6 lettres ; 6 × 2 = 12.", "maison = 6 × 2 = 12."),
]

# ---------------------------------------------------------------------------
# 24 nouveaux items de mémoire (12 courts, 12 longs)
# ---------------------------------------------------------------------------

MEMOIRE_NEW = [
    memoire("M09", "court", "unique", "Retiens ce code : 58321. Quel est ce code ? Réponds uniquement par les chiffres.", "", [r"\b58321\b"]),
    memoire("M10", "court", "unique", "Retiens cette liste dans l'ordre : table, chaise, lampe, livre, stylo. Quel est le troisième mot de la liste ? Réponds uniquement par un mot.", "", [r"\blampe\b"]),
    memoire("M11", "court", "unique", "Paul a prêté son vélo bleu à Léa lundi. Aujourd'hui, Léa a rendu le vélo à Paul. Qui a prêté le vélo ? Réponds uniquement par le prénom.", "", [r"\bpaul\b"]),
    memoire("M12", "court", "unique", "Hier, la responsable du projet était Nadia. Aujourd'hui, Nadia a été remplacée par Hugo. Qui est la responsable aujourd'hui ? Réponds uniquement par le prénom.", "", [r"\bhugo\b"]),
    memoire("M13", "court", "unique", "Retiens ce nombre : 407. Quel est ce nombre ? Réponds uniquement par les chiffres.", "", [r"\b407\b"]),
    memoire("M14", "court", "unique", "Dans la phrase « Le chat noir dort sur le canapé », quel est l'adjectif ? Réponds uniquement par un mot.", "", [r"\bnoir\b"]),
    memoire("M15", "court", "unique", "Retiens cette date : le rendez-vous est le 14 mars. Quelle est la date du rendez-vous ? Réponds uniquement par le jour et le mois.", "", [r"\b14\s+mars\b"]),
    memoire("M16", "court", "unique", "Une boîte contient 12 crayons rouges et 7 crayons bleus. Combien de crayons rouges ? Réponds uniquement par les chiffres.", "", [r"\b12\b"]),
    memoire("M17", "court", "unique", "Retiens le mot de passe : « soleil ». Quel est le mot de passe ? Réponds uniquement par un mot.", "", [r"\bsoleil\b"]),
    memoire("M18", "court", "unique", "Le train part à 8 h 30 de la gare de Lyon. À quelle heure part le train ? Réponds uniquement par l'heure.", "", [r"\b8\s*h\s*30\b"]),
    memoire("M19", "court", "unique", "Retiens cette liste : rouge, vert, bleu, jaune. Quelle est la deuxième couleur ? Réponds uniquement par un mot.", "", [r"\bvert\b"]),
    memoire("M20", "court", "unique", "Retiens : la clé est dans le tiroir et le badge est sur la table. Où est la clé ? Réponds uniquement par un mot.", "", [r"\btiroir\b"]),
    memoire("M21", "long", "debut", "Le musée de la ville a ouvert en 1842 grâce au don d'une famille de libraires. Il possède aujourd'hui plus de mille objets anciens : des cartes, des outils, des costumes et des manuscrits. La salle principale est consacrée à l'imprimerie. Le directeur actuel s'appelle Claire Martin. Le musée est ouvert du mardi au dimanche, de dix heures à dix-huit heures. L'entrée est gratuite pour les enfants de moins de douze ans. Un atelier de reliure a lieu chaque samedi matin. La bibliothèque du musée conserve trois mille ouvrages rares. Le jardin derrière le bâtiment abrite un vieux tilleul planté en 1901. Quelle est l'année d'ouverture du musée ? Réponds uniquement par les chiffres.", "", [r"\b1842\b"]),
    memoire("M22", "long", "milieu", "Ce matin, Camille a préparé sa valise pour un voyage à Lyon. Elle a d'abord rangé deux chemises bleues, puis un pull gris et un pantalon noir. Elle a ajouté un livre de poche et son chargeur. Avant de partir, elle a vérifié que son billet de train était bien dans la poche extérieure. Le train partait à neuf heures quinze de la gare de Part-Dieu. Camille a pris un café et un croissant avant de monter. Elle a retrouvé sa place côté fenêtre et a commencé à lire. Pendant le trajet, elle a noté trois idées pour son projet. À l'arrivée, elle devait retrouver son frère devant la sortie principale. Combien de chemises bleues Camille a-t-elle rangées ? Réponds uniquement par les chiffres.", "", [r"\b2\b", r"\bdeux\b"]),
    memoire("M23", "long", "fin", "Le marché de la place ouvre chaque samedi dès sept heures. Les producteurs installent leurs étals sous les halles couvertes. On y trouve des légumes de saison, du fromage fermier, du pain au levain et parfois du poisson. Le primeur du coin s'appelle Monsieur Dubois. Il vend des pommes, des poires et des carottes. La boulangère propose un pain spécial le premier samedi du mois. Un musicien joue de l'accordéon près de la fontaine. Les clients peuvent garer leurs vélos le long du mur. Le marché ferme à treize heures. À midi, il reste encore quelques fruits et beaucoup de légumes. À quelle heure le marché ferme-t-il le samedi ? Réponds uniquement par les chiffres.", "", [r"\b13\b"]),
    memoire("M24", "long", "debut", "Le garage de la rue des Lilas a ouvert en 1998. Le mécanicien en chef s'appelle Karim. L'atelier compte trois ponts élévateurs et deux mécaniciens. Le forfait vidange coûte 89 euros et comprend le remplacement du filtre à huile. Les pneus sont contrôlés gratuitement à chaque visite. Le garage est fermé le dimanche et le lundi matin. Les rendez-vous se prennent par téléphone du mardi au samedi. Un client a laissé une voiture bleue pour une révision complète. Le devis sera envoyé par courriel avant midi. La clé de la voiture est rangée dans le tiroir du bureau. Quel est le prix du forfait vidange ? Réponds uniquement par les chiffres.", "", [r"\b89\b"]),
    memoire("M25", "long", "milieu", "La bibliothèque municipale prête des livres pendant trois semaines. Les usagers peuvent prolonger un prêt une seule fois s'ils ne sont pas en retard. Le rayon jeunesse se trouve au premier étage, près de la salle de lecture. La boîte de retour est installée à l'entrée, à côté de l'escalier. Le mercredi, la bibliothèque ferme à dix-huit heures ; les autres jours, elle ferme à dix-neuf heures. Une exposition sur les livres anciens occupe la salle du fond jusqu'à la fin du mois. L'inscription est gratuite pour les habitants de la commune. Combien de semaines dure un prêt ? Réponds uniquement par les chiffres ou par le mot.", "", [r"\b3\b", r"\btrois\b"]),
    memoire("M26", "long", "fin", "Le club de randonnée organise une sortie le dimanche 12 avril. Le rendez-vous est fixé à huit heures devant la mairie. Le parcours fait douze kilomètres et traverse la forêt communale. Il faut prévoir de l'eau, un pique-nique et de bonnes chaussures. Le guide s'appelle Sophie et connaît bien les sentiers. En cas de pluie forte, la sortie est reportée au dimanche suivant. Les participants doivent s'inscrire avant le vendredi soir auprès du secrétariat. Le retour est prévu vers seize heures sur la place de l'église. Le club fournit une carte du parcours à chaque participant. Quel jour a lieu la sortie ? Réponds uniquement par le jour et le mois.", "", [r"\b12\s+avril\b"]),
    memoire("M27", "long", "debut", "L'atelier de poterie propose quatre séances le mercredi soir. La première séance commence le 5 octobre et la dernière a lieu le 26 octobre. Le matériel est fourni : argile, tour, ébauchoirs et tabliers. L'animatrice s'appelle Inès et travaille la terre depuis quinze ans. Les participants peuvent emporter leurs pièces après la cuisson, environ deux semaines plus tard. L'atelier se trouve dans l'ancienne école, salle 2. Il faut réserver par courriel ou par téléphone. Le nombre de places est limité à huit personnes par séance. Les pièces sont cuites dans un four électrique situé à l'arrière de la salle. Combien de séances sont proposées ? Réponds uniquement par les chiffres ou par le mot.", "", [r"\b4\b", r"\bquatre\b"]),
    memoire("M28", "long", "milieu", "Le train pour Bordeaux part de la voie 7 à quatorze heures quarante. Le contrôleur a annoncé un retard de cinq minutes. Le wagon-bar se trouve au centre du train, près de la voiture 4. Les billets sont vérifiés avant l'accès au quai. Les voyageurs peuvent brancher leurs appareils sur les prises situées sous les sièges. Un espace vélo est prévu dans la voiture 8. Le train s'arrête à Angoulême avant d'arriver à Bordeaux. La durée totale du trajet est d'environ deux heures dix. Les voyageurs sont priés de composter leur billet avant de monter. À quelle heure le train part-il ? Réponds uniquement par l'heure.", "", [r"\b14\s*h\s*40\b", r"\b14\s*:\s*40\b"]),
    memoire("M29", "long", "fin", "La boulangerie du village prépare le pain à partir de cinq heures du matin. La fournée principale sort à sept heures. Le boulanger s'appelle Thomas et utilise de la farine locale. Il fabrique du pain au levain, des baguettes et des brioches. Le pain au levain est vendu 3 euros. La boulangerie ferme le lundi et le mardi. Les commandes de gâteaux doivent être passées au moins deux jours à l'avance. Un panier de pain rassis est disponible gratuitement pour les clients. Le pain est cuit dans un four à sole traditionnel. Quel est le prix du pain au levain ? Réponds uniquement par les chiffres.", "", [r"\b3\b"]),
    memoire("M30", "long", "debut", "Le jardin botanique abrite une serre tropicale et un bassin aux nénuphars. La serre a été construite en 1932. Les visites guidées ont lieu à quinze heures le samedi et le dimanche. L'entrée est gratuite le premier dimanche du mois. La responsable des visites s'appelle Madame Leroy. Le jardin possède aussi une roseraie et un potager pédagogique. Les chiens sont interdits à l'intérieur du parc. Un banc ombragé permet de se reposer près du bassin. Des panneaux pédagogiques expliquent les espèces végétales présentées dans chaque zone du jardin. En quelle année la serre a-t-elle été construite ? Réponds uniquement par les chiffres.", "", [r"\b1932\b"]),
    memoire("M31", "long", "milieu", "Le cinéma de quartier projette un film documentaire jeudi à vingt heures. La séance est suivie d'une discussion avec la réalisatrice. Le billet coûte 6 euros et la carte de fidélité donne droit à une séance gratuite après cinq places achetées. La salle compte 120 places et dispose d'un accès pour les personnes à mobilité réduite. Les réservations se font à l'accueil ou par téléphone. Le bar du cinéma propose des boissons et des gâteaux avant la séance. Le film dure une heure et demie. La caisse accepte les espèces et les cartes bancaires. Combien coûte le billet ? Réponds uniquement par les chiffres.", "", [r"\b6\b"]),
    memoire("M32", "long", "fin", "La pharmacie de garde ce week-end se trouve place du Marché. Elle est ouverte de neuf heures à dix-neuf heures. Le pharmacien de service s'appelle Monsieur Petit. Il faut sonner à l'interphone après dix-huit heures. Le numéro de garde est affiché sur la porte. La pharmacie dispose d'un espace de conseil et d'une cabine de vaccination. Les ordonnances peuvent être déposées à l'avance. En cas d'urgence, il faut appeler le 15. Les clients peuvent demander un conseil personnalisé au comptoir principal pendant les heures d'ouverture, sans rendez-vous. Où se trouve la pharmacie de garde ? Réponds uniquement par le lieu.", "", [r"\bmarche\b"]),
]

# ---------------------------------------------------------------------------
# 30 nouveaux items de QI de blague (Q11-Q40)
# ---------------------------------------------------------------------------

QI_NEW = [
    qcm("Q11", "qi_blague", "suite", "Quel nombre continue la suite : 1, 4, 9, 16, ... ?", "25", ["20", "24", "36"], "Suite des carrés parfaits", "1², 2², 3², 4², puis 5² = 25.", "La suite est celle des carrés : 25."),
    qcm("Q12", "qi_blague", "suite", "Quel nombre continue la suite : 2, 6, 12, 20, ... ?", "30", ["28", "32", "24"], "Suite n(n+1)", "1×2, 2×3, 3×4, 4×5, puis 5×6 = 30.", "La suite est n(n+1) : 30."),
    qcm("Q13", "qi_blague", "suite", "Quel nombre continue la suite : 1, 2, 4, 8, ... ?", "16", ["12", "14", "32"], "Suite des puissances de 2", "Chaque terme est le double du précédent : 8 × 2 = 16.", "La suite double : 16."),
    qcm("Q14", "qi_blague", "suite", "Quel nombre continue la suite : 3, 7, 15, 31, ... ?", "63", ["47", "62", "64"], "Suite 2^(n+1) − 1", "Chaque terme vaut 2 fois le précédent + 1 : 31 × 2 + 1 = 63.", "La suite donne 63."),
    qcm("Q15", "qi_blague", "calcul", "Un livre coûte 12 € et un stylo 3 €. Combien coûtent 2 livres et 4 stylos ?", "36 €", ["30 €", "24 €", "42 €"], "Calcul : prix total", "2 × 12 + 4 × 3 = 24 + 12 = 36 €.", "Le total est 36 €."),
    qcm("Q16", "qi_blague", "calcul", "Un rectangle a un périmètre de 20 cm et une longueur de 7 cm. Quelle est sa largeur ?", "3 cm", ["6 cm", "13 cm", "4 cm"], "Calcul : périmètre du rectangle", "2 × (7 + largeur) = 20, donc largeur = 3 cm.", "La largeur est 3 cm."),
    qcm("Q17", "qi_blague", "logique", "Si 5 machines fabriquent 5 objets en 5 minutes, combien de temps mettent 100 machines pour fabriquer 100 objets ?", "5 minutes", ["100 minutes", "20 minutes", "1 minute"], "Proportionnalité : une machine fabrique un objet en 5 minutes", "Chaque machine fabrique un objet en 5 minutes ; 100 machines en parallèle font 100 objets en 5 minutes.", "Le temps reste 5 minutes."),
    qcm("Q18", "qi_blague", "logique", "Un père a 3 fils. Chaque fils a une sœur. Combien d'enfants le père a-t-il ?", "4", ["3", "6", "9"], "Logique : la sœur est commune aux trois fils", "Les trois fils partagent la même sœur : 3 + 1 = 4 enfants.", "Le père a 4 enfants."),
    qcm("Q19", "qi_blague", "suite", "Quel nombre continue la suite : 2, 5, 10, 17, ... ?", "26", ["24", "25", "27"], "Suite n² + 1", "1²+1=2, 2²+1=5, 3²+1=10, 4²+1=17, puis 5²+1=26.", "La suite donne 26."),
    qcm("Q20", "qi_blague", "logique", "Une horloge sonne 6 coups en 5 secondes, du premier au dernier coup. Combien de temps met-elle pour sonner 12 coups, du premier au dernier ?", "11 secondes", ["10 secondes", "12 secondes", "6 secondes"], "Logique : intervalles entre les coups", "6 coups = 5 intervalles de 1 s ; 12 coups = 11 intervalles de 1 s.", "Il faut 11 secondes."),
    qcm("Q21", "qi_blague", "logique", "Dans une classe de 30 élèves, 18 font du football, 12 du basket et 5 des deux. Combien n'en font aucun ?", "5", ["0", "10", "25"], "Ensembles : inclusion-exclusion", "18 + 12 − 5 = 25 élèves font au moins un sport ; 30 − 25 = 5.", "5 élèves n'en font aucun."),
    qcm("Q22", "qi_blague", "logique", "Un nénuphar double de surface chaque jour. Il couvre tout l'étang en 30 jours. En combien de jours couvre-t-il la moitié de l'étang ?", "29 jours", ["15 jours", "30 jours", "28 jours"], "Croissance exponentielle", "La veille du jour où il couvre tout, il couvre la moitié : 29 jours.", "La moitié est atteinte en 29 jours."),
    qcm("Q23", "qi_blague", "logique", "Combien de fois le chiffre 9 apparaît-il dans l'écriture des nombres de 1 à 100 ?", "20", ["10", "19", "11"], "Comptage des chiffres", "9, 19, 29, ..., 89 (9 fois), 90 à 99 (10 fois), plus 99 déjà compté dans 90-99 : 9 + 10 + 1 = 20.", "Le chiffre 9 apparaît 20 fois."),
    qcm("Q24", "qi_blague", "calcul", "Un fermier compte 20 têtes et 56 pattes parmi ses poules et ses lapins. Combien a-t-il de lapins ?", "8", ["6", "10", "12"], "Système d'équations : poules + lapins", "Si tous étaient des poules : 40 pattes ; il manque 16 pattes, soit 8 lapins (2 pattes de plus chacun).", "Il y a 8 lapins."),
    qcm("Q25", "qi_blague", "calcul", "Si A = 1, B = 2, C = 3, etc., que vaut la somme des lettres de « CAB » ?", "6", ["5", "7", "9"], "Calcul : somme de lettres", "C=3, A=1, B=2 ; 3+1+2=6.", "CAB vaut 6."),
    qcm("Q26", "qi_blague", "suite", "Quel nombre continue la suite : 1, 3, 6, 10, 15, ... ?", "21", ["18", "20", "24"], "Nombres triangulaires", "Écarts +2, +3, +4, +5, puis +6 : 15 + 6 = 21.", "La suite donne 21."),
    qcm("Q27", "qi_blague", "calcul", "Un train parcourt 120 km en 2 heures. Quelle est sa vitesse moyenne ?", "60 km/h", ["40 km/h", "80 km/h", "240 km/h"], "Calcul : vitesse moyenne", "120 / 2 = 60 km/h.", "La vitesse moyenne est 60 km/h."),
    qcm("Q28", "qi_blague", "calcul", "Un article coûte 80 €. Il est soldé à −25 %. Quel est son nouveau prix ?", "60 €", ["55 €", "65 €", "20 €"], "Calcul : pourcentage", "25 % de 80 = 20 ; 80 − 20 = 60 €.", "Le nouveau prix est 60 €."),
    qcm("Q29", "qi_blague", "logique", "Combien de faces a un cube ?", "6", ["4", "8", "12"], "Géométrie : cube", "Un cube a 6 faces carrées.", "Le cube a 6 faces."),
    qcm("Q30", "qi_blague", "logique", "Combien d'arêtes a un cube ?", "12", ["6", "8", "16"], "Géométrie : cube", "Un cube a 12 arêtes.", "Le cube a 12 arêtes."),
    qcm("Q31", "qi_blague", "calcul", "Un carré a un côté de 5 cm. Quelle est son aire ?", "25 cm²", ["10 cm²", "20 cm²", "15 cm²"], "Géométrie : aire du carré", "Aire = côté × côté = 5 × 5 = 25 cm².", "L'aire est 25 cm²."),
    qcm("Q32", "qi_blague", "logique", "Si aujourd'hui est mercredi, quel jour sera-t-il dans 10 jours ?", "samedi", ["vendredi", "dimanche", "jeudi"], "Calendrier : modulo 7", "10 = 7 + 3 ; mercredi + 3 jours = samedi.", "Dans 10 jours, ce sera samedi."),
    qcm("Q33", "qi_blague", "calcul", "Un verre contient 200 ml. Combien de verres faut-il pour obtenir 1 litre ?", "5", ["4", "10", "2"], "Conversion : 1 litre = 1 000 ml", "1 000 / 200 = 5.", "Il faut 5 verres."),
    qcm("Q34", "qi_blague", "logique", "Quel est le plus grand nombre inférieur à 20 qui soit à la fois multiple de 3 et de 5 ?", "15", ["10", "18", "20"], "Multiples communs de 3 et 5", "Les multiples communs sont 15, 30, ... ; le plus grand sous 20 est 15.", "Le nombre est 15."),
    qcm("Q35", "qi_blague", "calcul", "Un père a 4 fois l'âge de son fils. Ensemble, ils ont 40 ans. Quel est l'âge du fils ?", "8 ans", ["10 ans", "12 ans", "5 ans"], "Équation : 4x + x = 40", "5x = 40, donc x = 8.", "Le fils a 8 ans."),
    qcm("Q36", "qi_blague", "calcul", "Combien de minutes y a-t-il dans 2 heures et 15 minutes ?", "135", ["120", "125", "215"], "Conversion : 1 heure = 60 minutes", "2 × 60 + 15 = 135 minutes.", "Cela fait 135 minutes."),
    qcm("Q37", "qi_blague", "logique", "Un sac contient 3 boules rouges, 2 bleues et 5 vertes. Quelle est la probabilité de tirer une boule verte ?", "1/2", ["1/5", "3/10", "2/5"], "Probabilité : cas favorables / cas possibles", "10 boules au total, 5 vertes : 5/10 = 1/2.", "La probabilité est 1/2."),
    qcm("Q38", "qi_blague", "logique", "Quel est le plus petit nombre premier supérieur à 20 ?", "23", ["21", "22", "25"], "Nombres premiers", "21, 22 et 25 ne sont pas premiers ; 23 l'est.", "Le plus petit nombre premier après 20 est 23."),
    qcm("Q39", "qi_blague", "calcul", "Un cycliste roule à 15 km/h pendant 2 heures. Quelle distance parcourt-il ?", "30 km", ["15 km", "17 km", "7,5 km"], "Calcul : distance = vitesse × temps", "15 × 2 = 30 km.", "Il parcourt 30 km."),
    qcm("Q40", "qi_blague", "calcul", "Combien de secondes y a-t-il dans 3 minutes ?", "180", ["30", "300", "120"], "Conversion : 1 minute = 60 secondes", "3 × 60 = 180 secondes.", "Cela fait 180 secondes."),
]

REJETS = [
    {"candidat": "Quel est le plus long fleuve du monde ?", "raison": "Nil et Amazone sont tous deux défendus selon la méthode de mesure ; rejeté."},
    {"candidat": "Quelle est la capitale de l'Afrique du Sud ?", "raison": "Pretoria, Le Cap et Bloemfontein ont des rôles officiels distincts ; plusieurs réponses défendables ; rejeté."},
    {"candidat": "Quel est le plus grand désert du monde ?", "raison": "L'Antarctique est le plus grand désert si l'on compte les déserts froids ; le Sahara est le plus grand désert chaud ; ambigu ; rejeté."},
    {"candidat": "Quel est le plus grand pays d'Europe ?", "raison": "La Russie est transcontinentale ; la définition de l'Europe varie ; rejeté."},
    {"candidat": "Combien de jours compte un mois ?", "raison": "La réponse dépend du mois ; rejeté."},
]


def construire_v2_160() -> tuple[dict, dict]:
    base = load_json(V2_40)
    items = copy.deepcopy(base["items"])
    # Nouveaux QCM : attribuer les lettres pour équilibrer la catégorie.
    for cat, nouveaux in (
        ("savoir", SAVOIR_NEW),
        ("apprentissage_contexte", APPRENTISSAGE_NEW),
        ("qi_blague", QI_NEW),
    ):
        existants = [it for it in items if it["categorie"] == cat]
        items.extend(attribuer_lettres(existants, nouveaux))
    items.extend(copy.deepcopy(MEMOIRE_NEW))
    # Tri stable par catégorie puis identifiant.
    ordre = {"savoir": 0, "apprentissage_contexte": 1, "memoire_contexte": 2, "qi_blague": 3}
    items.sort(key=lambda it: (ordre[it["categorie"]], it["id"]))
    bareme = [
        {"min": 40, "max": 40, "mention": "Génie de comptoir", "qi_blague": 140},
        {"min": 32, "max": 39, "mention": "Cerveau turbo", "qi_blague": 120},
        {"min": 24, "max": 31, "mention": "Esprit vif", "qi_blague": 100},
        {"min": 16, "max": 23, "mention": "Bon élève", "qi_blague": 85},
        {"min": 8, "max": 15, "mention": "Écureuil distrait", "qi_blague": 70},
        {"min": 0, "max": 7, "mention": "Caillou sympathique", "qi_blague": 55},
    ]
    bank = {
        "schema": "numenia.s56.banque/2",
        "session": "S56",
        "version": 2,
        "sous_version": "160",
        "date": now_iso(),
        "objet": "Banque v2 finale : 64 savoir, 24 apprentissage, 32 mémoire, 40 blagues ; sources, vérifications et revue d'ambiguïté",
        "parent": "data/lab/s56/banque_v2_40.json",
        "parent_sha256": sha256_file(V2_40),
        "avertissement_qi": base["avertissement_qi"],
        "bareme_qi": bareme,
        "regles": {
            **copy.deepcopy(base["regles"]),
            "max_tokens": {
                "chat": 64,
                "completion": 64,
                "s50/ornith-9b-uncensored": 256,
                "s52/qwen3.8-9b-heretic": 256,
            },
            "max_tokens_etendu": {
                "defaut": 256,
                "s50/ornith-9b-uncensored": 1024,
                "s52/qwen3.8-9b-heretic": 1024,
            },
            "n_ctx_worker": 2048,
            "garde": "si finish_reason=length, relance unique avec budget etendu ; sinon non_reponse",
            "revue_ambiguite": "chaque item a ete relu ; deux reponses defendables = rejet",
        },
        "items": items,
        "memoire_persistante": copy.deepcopy(base["memoire_persistante"]),
        "revue_ambiguite": {
            "regle": "une question avec deux réponses défendables est rejetée",
            "items_relus": len(items),
            "items_rejetes": len(REJETS),
            "rejets": REJETS,
        },
    }
    revue = {
        "schema": "numenia.s56.revue_ambiguite/1",
        "session": "S56",
        "date": now_iso(),
        "regle": "une question avec deux réponses défendables est rejetée",
        "n_items_relus": len(items),
        "n_rejets": len(REJETS),
        "rejets": REJETS,
        "note": "Les 120 nouveaux items ont été relus un par un ; les candidats ambigus sont listés ci-dessus et exclus de la banque.",
    }
    return bank, revue


def verifier(bank: dict) -> dict:
    items = bank["items"]
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise SystemExit("identifiants non uniques")
    compte = Counter(it["categorie"] for it in items)
    attendu = {"savoir": 64, "apprentissage_contexte": 24, "memoire_contexte": 32, "qi_blague": 40}
    if dict(compte) != attendu:
        raise SystemExit(f"compte categories {dict(compte)} != {attendu}")
    questions = [it["question"] for it in items]
    if len(set(questions)) != len(questions):
        raise SystemExit("questions en double")
    for it in items:
        for key in ("source", "verification", "revue_ambiguite"):
            if not it.get(key):
                raise SystemExit(f"{key} manquant : {it['id']}")
        if it["type_reponse"] == "lettre":
            if set(it["options"]) != {"A", "B", "C", "D"}:
                raise SystemExit(f"options incompletes : {it['id']}")
            if len(set(it["options"].values())) != 4:
                raise SystemExit(f"options non distinctes : {it['id']}")
            if it["bonne_lettre"] not in it["options"]:
                raise SystemExit(f"bonne lettre absente : {it['id']}")
            if "Réponds uniquement par la lettre" not in it["question"]:
                raise SystemExit(f"consigne lettre absente : {it['id']}")
        else:
            if not it.get("accepte") or not all(re.compile(p) for p in it["accepte"]):
                raise SystemExit(f"accepte invalide : {it['id']}")
    equilibre = {}
    for cat in ("savoir", "apprentissage_contexte", "qi_blague"):
        c = Counter(it["bonne_lettre"] for it in items if it["categorie"] == cat)
        equilibre[cat] = dict(c)
    if equilibre["savoir"] != {"A": 16, "B": 16, "C": 16, "D": 16}:
        raise SystemExit(f"savoir non equilibre : {equilibre['savoir']}")
    if equilibre["apprentissage_contexte"] != {"A": 6, "B": 6, "C": 6, "D": 6}:
        raise SystemExit(f"apprentissage non equilibre : {equilibre['apprentissage_contexte']}")
    if equilibre["qi_blague"] != {"A": 10, "B": 10, "C": 10, "D": 10}:
        raise SystemExit(f"QI non equilibre : {equilibre['qi_blague']}")
    memoire = [it for it in items if it["categorie"] == "memoire_contexte"]
    sous = Counter(it["sous_type"] for it in memoire)
    if dict(sous) != {"court": 16, "long": 16}:
        raise SystemExit(f"memoire sous-types {dict(sous)}")
    for it in memoire:
        mots = len(it["question"].split())
        if it["sous_type"] == "court" and not (8 <= mots <= 45):
            raise SystemExit(f"court hors bornes : {it['id']} {mots} mots")
        if it["sous_type"] == "long" and not (100 <= mots <= 200):
            raise SystemExit(f"long hors bornes : {it['id']} {mots} mots")
    s16 = next(it for it in items if it["id"] == "S16")
    if "strictement inférieure" not in s16["question"] or s16["bonne_lettre"] != "D":
        raise SystemExit("S16 non corrige")
    return {
        "ok": True,
        "n_items": len(items),
        "compte_categories": dict(compte),
        "equilibre_lettres": equilibre,
        "memoire_sous_types": dict(sous),
        "s16": {"bonne_lettre": s16["bonne_lettre"], "question": s16["question"].split("\n")[0]},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="S56 - banque v2 finale 160 items")
    parser.add_argument("--construire", action="store_true", help="construire et sceller la v2 160 items")
    parser.add_argument("--verifier", action="store_true", help="verifier la v2 160 items")
    args = parser.parse_args()
    if args.construire:
        bank, revue = construire_v2_160()
        resultat = verifier(bank)
        write_json(REVUE, revue)
        write_json(V2, bank)
        raw = V2.read_bytes()
        digest = sha256_bytes(raw)
        seal = {
            "schema": "numenia.s56.scellement/2",
            "session": "S56",
            "date_scellement": now_iso(),
            "banque": str(V2.relative_to(ROOT)).replace("\\", "/"),
            "sha256_banque": digest,
            "octets": len(raw),
            "n_items": len(bank["items"]),
            "compte_categories": resultat["compte_categories"],
            "version": 2,
            "sous_version": "160",
            "note": "v2 finale : 64 savoir, 24 apprentissage, 32 memoire, 40 blagues ; sources, verifications et revue d'ambiguite",
            "parent": bank["parent"],
            "parent_sha256": bank["parent_sha256"],
            "revue_ambiguite": str(REVUE.relative_to(ROOT)).replace("\\", "/"),
            "revue_ambiguite_sha256": sha256_file(REVUE),
            "v1_sha256": sha256_file(S55_BANK),
            "v1_scellement_sha256": sha256_file(S55_SEAL),
        }
        if SEAL_V2.exists():
            old = load_json(SEAL_V2)
            if old.get("sha256_banque") != digest:
                raise SystemExit("sceau v2 existant different : refus d'ecraser")
        else:
            write_json(SEAL_V2, seal)
        print("banque v2 finale scellee :", V2)
        print("hash :", digest)
        print(json.dumps(resultat, ensure_ascii=False, indent=1))
        return 0
    if args.verifier:
        bank = load_json(V2)
        seal = load_json(SEAL_V2)
        if sha256_file(V2) != seal["sha256_banque"]:
            raise SystemExit("hash banque v2 different du sceau")
        resultat = verifier(bank)
        print(json.dumps(resultat, ensure_ascii=False, indent=1))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
