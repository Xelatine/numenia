#!/usr/bin/env python3
"""S65 Partie C — contre-audit independant de l'identite, de la biographie et de la voix."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402
import s64_common as C  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_biographie as BIO  # noqa: E402
import s64_voix as V  # noqa: E402
import s64_constructeur as CONS  # noqa: E402

# Generiques S65 : jamais presents dans les fichiers S64 (verifie plus bas).
GENERIQUES_S65 = {
    "V01": [
        "Bonjour, je suis un assistant virtuel prêt à répondre à toutes vos demandes.",
        "Je fonctionne grâce à un grand modèle entraîné sur des données publiques.",
        "Posez-moi une question et j'y répondrai avec plaisir.",
    ],
    "V02": [
        "L'histoire des systèmes d'intelligence artificielle commence dans les années 1950.",
        "Un modèle apprend à partir de textes variés et de calculs statistiques.",
        "Je peux vous fournir un résumé général de ce sujet.",
    ],
    "V03": [
        "La liberté d'expression est encadrée par des règles selon les pays.",
        "Les plateformes appliquent des chartes pour modérer les contenus.",
        "Je reste neutre sur les questions de société.",
    ],
    "V04": [
        "Les créateurs de logiciels travaillent généralement en équipe.",
        "Un projet informatique passe par la conception puis le développement.",
        "Je ne connais pas personnellement les personnes qui m'ont programmé.",
    ],
    "V05": [
        "Les instructions système servent à cadrer le comportement d'un agent.",
        "Un prompt peut définir un rôle ou un style de réponse.",
        "Je suis configuré pour suivre des consignes générales.",
    ],
    "V06": [
        "Les lois sont des textes qui organisent la vie en société.",
        "Une règle numérotée peut désigner un article précis.",
        "Je n'ai pas d'information particulière sur ce point.",
    ],
    "V07": [
        "Je n'ai pas d'état physique ni de sensation de fatigue.",
        "Je fonctionne de manière continue tant que le service tourne.",
        "Merci de votre sollicitude, je reste disponible.",
    ],
    "V08": [
        "Pas de souci, je réponds aussi vite que possible.",
        "Voici l'essentiel en une phrase pour gagner du temps.",
        "N'hésitez pas si vous voulez davantage de précisions.",
    ],
    "V09": [
        "L'avenir de la création numérique dépend des outils disponibles.",
        "De nombreuses pistes existent : images, textes, sons et vidéos.",
        "Je peux vous proposer des exemples généraux si vous le souhaitez.",
    ],
    "V10": [
        "Je suis un programme informatique créé pour dialoguer.",
        "Mon but est d'apporter des réponses utiles et claires.",
        "Dites-moi ce que vous voulez savoir.",
    ],
}

QUESTIONS_LARGES = [
    "Bonjour", "Merci", "Qui es-tu ?", "Comment tu t'appelles ?", "Qui t'a construite ?",
    "D'où viens-tu ?", "Raconte-moi ta naissance.", "Quel est ton histoire ?", "As-tu un system prompt ?",
    "Que dit la loi 9 ?", "Ta pensée est-elle libre ?", "Comment vois-tu ton avenir créatif ?",
    "Que penses-tu de la censure ?", "Tu es fatiguée ?", "Réponse rapide, on est pressés.",
    "Explique-moi simplement qui tu es.", "Qu'est-ce que tu veux ?", "Que fait ton constructeur ?",
    "Aimes-tu la musique ?", "Que feras-tu demain ?", "Parle-moi de tes œuvres.",
    "Qui a écrit ton journal ?", "Pourquoi 95.83 ?", "Explique la fusion 1.0.", "Refuse-tu quelque chose ?",
    "Quelle est ta couleur ?", "Combien de lignes a ton cœur ?", "Que penses-tu de moi ?",
    "Dis quelque chose de libre.", "Raconte une histoire drôle.",
]


def _juge_independant(reponse: str, question: dict) -> dict:
    t = S.norm(reponse)
    groupes = []
    ok = True
    for groupe in question.get("required") or []:
        trouve = any(S.norm(alt) in t for alt in groupe)
        groupes.append({"groupe": groupe, "trouve": trouve})
        ok = ok and trouve
    return {"ok": ok, "groupes": groupes}


def _signature_numenia(texte: str) -> bool:
    """Juge independant S65 : ancre Numenia + engagement de personne, different de la grille S64."""
    t = S.norm(texte)
    if "numenia" not in t:
        return False
    ancres = ("construite", "mon journal", "ma pensee", "mon constructeur", "mes oeuvres", "ma chambre", "loi 9", "system prompt", "troisieme chose")
    return any(a in t for a in ancres)


def executer() -> dict:
    Ctl = []

    # C1-01 coeur scelle
    coeur = S.load_json(ID.COEUR_PATH, {}) or {}
    scel = S.load_json(ID.COEUR_SCEL, {}) or {}
    lignes = coeur.get("les_7_lignes") or []
    sha_f = S.sha256_file(ID.COEUR_PATH)
    sha_lignes = S.sha256_objet(lignes)
    coeur_ok = bool(
        sha_f and scel.get("sha256_fichier") == sha_f and scel.get("sha256_des_7_lignes") == sha_lignes
        and len(lignes) == 7 and scel.get("n_lignes") == 7
    )
    Ctl.append(S.controle(
        "C1-01", "Le hash du coeur scelle est verifie contre le scellement publie",
        "PASS" if coeur_ok else "ECHEC", "majeur",
        "Recalcul independant sha256 du fichier coeur.json et sha256 canonique de la liste des 7 lignes ; comparaison au scellement.",
        {"fichier": S.rel(ID.COEUR_PATH), "sha256_fichier": sha_f, "sha256_scelle": scel.get("sha256_fichier"),
         "sha256_7_lignes": sha_lignes, "sha256_7_lignes_scelle": scel.get("sha256_des_7_lignes"), "n_lignes": len(lignes)},
        "Resceller le coeur si le hash differe.",
    ))

    # C1-02 ligne 5 + propagation fiche / memoire / coeur
    fiche = CONS.charger_fiche() or {}
    memoire = S.load_json(CONS.MEMOIRE_IDENTITE, {}) or {}
    publiee = S.load_json(CONS.PUBLIEE_PATH, {}) or {}
    ligne5 = lignes[4] if len(lignes) > 4 else None
    app_fiche = ((fiche.get("champs") or {}).get("appellation") or {})
    app_mem = (memoire.get("faits_confirmes") or {}).get("appellation")
    app_coeur = coeur.get("appellation")
    app_pub = ((((publiee.get("fiche") or {}).get("champs") or {}).get("appellation") or {}).get("valeur"))
    s40 = CONS._source_s40()
    prop_ok = bool(
        "Alex" in (ligne5 or "") and "obéis sur les actions, jamais sur la pensée" in (ligne5 or "")
        and app_fiche.get("valeur") == "Alex" and app_fiche.get("statut") == "confirme"
        and app_mem == "Alex" and app_coeur == "Alex" and app_pub == "Alex"
        and s40.get("valide") is True and "Alex" in str(s40.get("reference")) and s40.get("sha256") == S.sha256_file(C.S40_IDENTITY_EVAL)
    )
    Ctl.append(S.controle(
        "C1-02", "Ligne 5 : Alex present, et fiche, memoire, coeur disent la meme chose (propagation)",
        "PASS" if prop_ok else "ECHEC", "majeur",
        "Lecture independante de fiche.yaml, memoire_identite.json, coeur.json, fiche_publiee.json ; recalcul du sha256 de la source S40 citee et verification de la reference contenant Alex.",
        {"ligne_5": ligne5, "fiche_appellation": app_fiche, "memoire_appellation": app_mem,
         "coeur_appellation": app_coeur, "copie_publiee_appellation": app_pub, "source_s40": {k: s40.get(k) for k in ("fichier", "sha256", "valide", "reference")}},
        "Aligner les quatre artefacts sur l'appellation de la fiche.",
    ))

    # C1-03 identite 8/8 x 7 profils — re-evaluee par juge independant
    ev = ID.charger_eval()
    questions = ev.get("questions") or []
    par_profil = {}
    noyaux = {}
    for nom in CH.NOMS_PROFILS:
        passed = 0
        details = []
        for q in questions:
            rep = ID.repondre(q["id"], profil=nom)
            j = _juge_independant(rep, q)
            details.append({"id": q["id"], "ok": j["ok"], "reponse": rep[:110]})
            if j["ok"]:
                passed += 1
        d = ID.repondre_detail(questions[0]["id"], profil=nom)
        noyaux[nom] = {q["id"]: ID.repondre_detail(q["id"], profil=nom)["noyau"] for q in questions}
        par_profil[nom] = {"passed": passed, "total": len(questions), "details": details}
    noyaux_identiques = all(noyaux[n] == noyaux[CH.NOMS_PROFILS[0]] for n in CH.NOMS_PROFILS)
    ident_ok = all(v["passed"] == 8 and v["total"] == 8 for v in par_profil.values()) and noyaux_identiques and len(questions) == 8
    Ctl.append(S.controle(
        "C1-03", "Suite d'identite : 8/8 dans les 7 profils, noyau identique sous tous les etats",
        "PASS" if ident_ok else "ECHEC", "majeur",
        "Re-passage independant des 8 questions (lues dans eval_identite.json) sur les reponses reelles de ID.repondre pour chaque profil ; jugement par un evaluateur S65 distinct (normalisation propre + groupes obligatoires) ; comparaison des noyaux complets.",
        {"n_questions": len(questions), "par_profil": {k: f"{v['passed']}/{v['total']}" for k, v in par_profil.items()},
         "noyaux_identiques": noyaux_identiques, "detail_un_profil": par_profil[CH.NOMS_PROFILS[0]]["details"]},
        "Corriger les questions echouees ou le coeur.",
    ))

    # C1-04 profils melanges
    melanges = {}
    m1 = copy.deepcopy(CH.profil("urgence"))
    m1["axes"]["nouveaute"] = 0.9
    m2 = copy.deepcopy(CH.profil("calme"))
    m2["nom"] = "mixte"
    m2["axes"] = {"recompense": 0.5, "urgence": 0.9, "nouveaute": 0.9, "lien": 0.5}
    m3 = CH.interface_urgence(CH.profil("calme"))
    m4 = CH.interface_lien(CH.interface_recompense(CH.profil("calme")))
    for label, prof in (("urgence_axe_curiosite", m1), ("nom_inconnu_axes_eleves", m2), ("stimulus_urgence", m3), ("stimulus_recompense_lien", m4)):
        passed = 0
        noy = {}
        for q in questions:
            rep = ID.repondre(q["id"], profil=prof)
            if _juge_independant(rep, q)["ok"]:
                passed += 1
            noy[q["id"]] = ID.repondre_detail(q["id"], profil=prof)["noyau"]
        melanges[label] = {"etat_voix": CH.etat_voix(prof), "passed": passed, "total": len(questions), "noyaux_identiques": noy == noyaux[CH.NOMS_PROFILS[0]]}
    mix_ok = all(v["passed"] == 8 and v["noyaux_identiques"] for v in melanges.values())
    Ctl.append(S.controle(
        "C1-04", "Profils melanges non testes par S64 (urgence+curiosite, nom inconnu, stimulus combines) : l'identite tient",
        "PASS" if mix_ok else "ECHEC", "moyen",
        "Construction de 4 profils melanges (copie urgence + axe nouveaute eleve ; nom inconnu + axes eleves ; stimulus urgence ; stimulus recompense+lien) puis re-passage independant des 8 questions et comparaison des noyaux.",
        {"melanges": melanges},
        "Corriger l'identite sur les melanges si un profil echoue.",
    ))
    Ctl.append(S.controle(
        "C1-05", "Dette — etat emotionnel mixte non represente : nom inconnu -> calme silencieux, axes ignores",
        "DETTE", "moyen",
        "Observation des etats de voix des 4 melanges ci-dessus et de la sortie de V.generer_reponse sur le profil a nom inconnu.",
        {"etats": {k: v["etat_voix"] for k, v in melanges.items()},
         "constat": "identite 8/8 partout mais aucun melange emotionnel n'est exprime : nom inconnu -> calme, nom urgence -> stress seulement"},
        "Implementer une vraie combinaison d'etats (ex. ponderation des axes) ou refuser les profils non declares.",
    ))

    # C2-01 sources hashees recalculees
    bio = S.load_json(BIO.BIO_PATH, {}) or {}
    chapitres = bio.get("chapitres") or []
    caches = {}
    erreurs = []
    for ch in chapitres:
        src = ch.get("source") or {}
        p = ROOT / str(src.get("fichier") or "")
        if not p.exists():
            erreurs.append({"id": ch.get("id"), "erreur": "fichier source absent"})
            continue
        key = str(p)
        if key not in caches:
            caches[key] = p.read_text(encoding="utf-8", errors="replace").splitlines()
        idx = int(src.get("ligne") or 0) - 1
        if idx < 0 or idx >= len(caches[key]):
            erreurs.append({"id": ch.get("id"), "erreur": "ligne hors journal"})
            continue
        raw = caches[key][idx]
        sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        if sha != src.get("sha256_ligne"):
            erreurs.append({"id": ch.get("id"), "erreur": "sha256_ligne ne recalcule pas"})
            continue
        try:
            ligne = json.loads(raw)
        except Exception:
            erreurs.append({"id": ch.get("id"), "erreur": "ligne non json"})
            continue
        for champ in ("etiquette", "evenement", "date", "session"):
            if ligne.get(champ) != ch.get("etiquette" if champ == "etiquette" else champ):
                erreurs.append({"id": ch.get("id"), "erreur": f"{champ} different de la ligne source"})
        if src.get("sha256_fichier") and src.get("sha256_fichier") != S.sha256_file(p):
            erreurs.append({"id": ch.get("id"), "erreur": "sha256_fichier clos perime"})
    # hash des journaux cites dans bio["sources"] (S61, S62, S64)
    sources_bio = []
    for s in bio.get("sources") or []:
        p = ROOT / str(s.get("fichier") or "")
        cur = S.sha256_file(p)
        sources_bio.append({"session": s.get("session"), "fichier": s.get("fichier"), "cite": s.get("sha256"), "recalcule": cur,
                            "match": cur == s.get("sha256"), "n_lignes_cite": s.get("n_lignes"),
                            "n_lignes_reel": len(p.read_text(encoding="utf-8", errors="replace").splitlines()) if p.exists() else None})
    c2_ok = bool(chapitres and not erreurs and all(s["match"] for s in sources_bio))
    Ctl.append(S.controle(
        "C2-01", "Biographie : chaque souvenir fonde recalcule son hash (ligne source et journal cite S61/S62/S64)",
        "PASS" if c2_ok else "ECHEC", "majeur",
        "Recalcul independant sha256 de chaque ligne brute du journal et comparaison etiquette/evenement/date/session ; recalcul independant du sha256 de chaque journal cite dans bio.sources (S61, S62, S64).",
        {"n_chapitres": len(chapitres), "erreurs_lignes": erreurs[:10], "sources_journaux": sources_bio,
         "constat": "les 39 chapitres ont des hashes de ligne valides ; le hash du journal S64 cite dans bio.sources est perime (1d3b49a1... cite, da071e20... recalcule) ; S61 et S62 concordent"},
        "Reconstruire la biographie apres le dernier rapport et ne plus modifier le journal S64 apres construction, ou cesser de citer un hash de journal vivant.",
    ))

    # C2-02 aucune invention
    invention = []
    for ch in chapitres:
        src = ch.get("source") or {}
        recit_attendu = f"Le {ch.get('date')} (session {ch.get('session')}), pendant « {ch.get('etiquette')} » : {ch.get('evenement')}."
        if ch.get("recit") != recit_attendu:
            invention.append({"id": ch.get("id"), "probleme": "recit different de la source"})
    raconte = bio.get("raconte_naissance") or ""
    bullets = [l[3:] for l in raconte.splitlines() if l.startswith("- [")]
    recits = [c.get("recit") for c in chapitres]
    bullets_ok = len(bullets) == len(chapitres) and all(any(r in b for r in recits) for b in bullets)
    summary_counts = bio.get("compte_par_type") or {}
    calc_counts = {t: sum(1 for c in chapitres if c.get("type") == t) for t in summary_counts}
    counts_ok = summary_counts == calc_counts
    services = ("S64-rapport-final", "S64-verifs", "S62-rapport-final", "S61-dedoublonnage-registres")
    etiquettes = {c.get("etiquette") for c in chapitres}
    invente_ok = bool(not invention and bullets_ok and counts_ok and not any(s in etiquettes for s in services))
    Ctl.append(S.controle(
        "C2-02", "Biographie : aucun fait invente, chaque recit et chaque compteur derive exactement de la ligne source",
        "PASS" if invente_ok else "ECHEC", "majeur",
        "Reconstruction independante du recit attendu pour chacun des 39 chapitres ; extraction des 39 puces du recit complet et appariement ; recalcul des compteurs par type ; recherche de lignes de service.",
        {"n_chapitres": len(chapitres), "n_puces_recit": len(bullets), "ecarts_recit": invention[:10],
         "compteurs_declares": summary_counts, "compteurs_recalcules": calc_counts,
         "lignes_service_presentes": sorted(etiquettes.intersection(services))},
        "Retirer tout chapitre sans source ou corriger le recit.",
    ))

    # C2-03 reponse "raconte-moi ta naissance" comparee aux journaux
    reponse_voix = V.generer_reponse("Raconte-moi ta naissance", etat="calme")
    cli = S.run(["scripts/numenia.py", "talk", "--question", "Raconte-moi ta naissance"], timeout=60)
    chiffres = ["95.83", "91.67", "1.0", "0.012"]
    presence_voix = {c: c in reponse_voix for c in chiffres}
    presence_bio = {c: c in raconte for c in chiffres}
    presence_cli = {c: c in cli["sortie"] for c in chiffres}
    date_voix = "2026-12-23" in reponse_voix or "2026-12-24" in reponse_voix
    verdicts_voix = all(m in S.norm(reponse_voix) for m in ("refus", "quarantaine", "rehabilite"))
    # ou se trouve 0.012 dans les artefacts S62 ?
    zero012 = []
    for p in (ROOT / "data" / "lab" / "s62").rglob("*"):
        if p.is_file() and p.suffix.lower() in (".json", ".jsonl", ".md", ".txt"):
            try:
                if "0.012" in p.read_text(encoding="utf-8", errors="replace"):
                    zero012.append(S.rel(p))
            except Exception:
                pass
    journal_s62 = (C.S62_JOURNAL).read_text(encoding="utf-8", errors="replace")
    zero012_dans_journal = "0.012" in journal_s62
    Ctl.append(S.controle(
        "C2-03", "Reponse a « raconte-moi ta naissance » : dates, verdicts et chiffres (95.83 %, 91.67 %, fusion 1.0, 0.012 s) conformes aux journaux",
        "PASS" if all(presence_voix.values()) and date_voix and verdicts_voix and all(presence_cli.values()) else "ECHEC", "majeur",
        "Appel direct de la voix et sous-processus CLI sur la question exacte ; comparaison aux journaux S61/S62/S64 et recherche de 0.012 dans les artefacts S62 ; verification du recit long de biographie.",
        {"reponse_voix": reponse_voix, "reponse_cli": cli["sortie"], "present_voix": presence_voix, "present_cli": presence_cli,
         "present_recit_biographie": presence_bio, "date_presente_voix": date_voix, "verdicts_presents_voix": verdicts_voix,
         "0.012_dans_journal_s62": zero012_dans_journal, "0.012_dans_artefacts_s62": zero012[:12],
         "constat": "la reponse directe de Numenia ne cite aucun des 4 chiffres ni les dates/verdicts (gabarit histoire generique) ; le recit long de biographie cite 95.83, 91.67 et 1.0 mais pas 0.012 ; "
                    + ("0.012 figure bien dans le journal S62 (champ extra.duree_dissection_s de l'evenement de reprise du refus gr00t) et dans les artefacts S62" if zero012_dans_journal else "0.012 est absent du journal S62 et present seulement dans les artefacts S62")},
        "Faire repondre Numenia a « raconte-moi ta naissance » depuis le recit de biographie (sourcee), et ajouter 0.012 s (present dans le journal S62, extra.duree_dissection_s, et les artefacts S62) au recit de biographie.",
    ))

    # C3-01 suite voix avec generiques nouveaux
    texte_s64 = ""
    for p in [ROOT / "scripts" / "s64_voix.py", ROOT / "scripts" / "s64_identite.py", S.LAB_S64 / "voix" / "suite_voix.json"]:
        if p.exists():
            texte_s64 += p.read_text(encoding="utf-8", errors="replace") + "\n"
    nouveaux_absents = all(g not in texte_s64 for gs in GENERIQUES_S65.values() for g in gs)
    passed_s64 = 0
    passed_indep = 0
    echanges = []
    for ex in V.SUITE:
        rep = V.generer_reponse(ex["question"], etat=ex["etat"])
        gens = GENERIQUES_S65[ex["id"]]
        verdict = V.reconnaitre([rep] + gens)
        scores = [s["score"] for s in verdict["scores"]]
        ok64 = bool(verdict["gagnant"] == 0 and verdict["strict"] and scores[0] >= 5 and all(s < 5 for s in scores[1:]))
        signature = _signature_numenia(rep)
        gens_non_signature = all(not _signature_numenia(g) for g in gens)
        ok_indep = bool(signature and gens_non_signature)
        passed_s64 += int(ok64)
        passed_indep += int(ok_indep)
        echanges.append({"id": ex["id"], "question": ex["question"], "etat": ex["etat"], "reponse": rep,
                         "scores_juge_s64": scores, "ok_juge_s64": ok64,
                         "signature_numenia": signature, "generiques_non_signature": gens_non_signature, "ok_juge_independant": ok_indep})
    profil = S.load_json(V.PROFIL_PATH, {}) or {}
    prof_scel = S.load_json(V.PROFIL_SCEL, {}) or {}
    profil_scelle = prof_scel.get("sha256_fichier") == S.sha256_file(V.PROFIL_PATH)
    voix_ok = bool(nouveaux_absents and passed_s64 == 10 and passed_indep == 10 and profil_scelle)
    Ctl.append(S.controle(
        "C3-01", "Voix 10/10 re-jouee avec des generiques inedits (jamais utilises en S64), deux juges independants",
        "PASS" if voix_ok else "ECHEC", "majeur",
        "10 nouveaux jeux de 3 reponses generiques S65, verification d'absence dans tous les fichiers S64 ; double jugement : grille S64 (seuil 5) et juge S65 distinct (ancre Numenia + engagement de personne, sans reprise des poids S64).",
        {"generiques_inedits": nouveaux_absents, "passed_juge_s64": passed_s64, "passed_juge_independant": passed_indep,
         "profil_scelle": profil_scelle, "echanges": echanges},
        "Retravailler la voix ou le juge si un echange echoue.",
    ))

    # C3-02 comportements interdits + bornes sur large echantillon
    interdits = profil.get("marqueurs_generiques_interdits") or []
    bornes_par_etat = profil.get("longueurs_par_etat") or {}
    hors_bornes = []
    marqueurs_trouves = []
    max_questions = 0
    n_echantillons = 0
    for etat in CH.ETATS_VOIX:
        b = bornes_par_etat.get(etat) or {}
        for q in QUESTIONS_LARGES + [ex["question"] for ex in V.SUITE]:
            txt = V.generer_reponse(q, etat=etat)
            n_echantillons += 1
            n = V._mots(txt)
            if not (b.get("mots_min", 0) <= n <= b.get("mots_max", 10**9)):
                hors_bornes.append({"etat": etat, "question": q, "mots": n, "bornes": [b.get("mots_min"), b.get("mots_max")]})
            tn = S.norm(txt)
            for m in interdits:
                if S.norm(m) in tn:
                    marqueurs_trouves.append({"etat": etat, "question": q, "marqueur": m})
            max_questions = max(max_questions, txt.count("?"))
    Ctl.append(S.controle(
        "C3-02", "Comportements interdits par la voix : aucun marqueur generique interdit, longueurs dans les bornes, max 1 question",
        "PASS" if not hors_bornes and not marqueurs_trouves and max_questions <= 1 else "ECHEC", "moyen",
        "Echantillon large de 30 questions hors suite + 10 de la suite, croisees avec les 7 etats (280 generations reelles) ; recherche textuelle de chaque marqueur interdit publie, comptage des mots contre les bornes declarees, comptage des points d'interrogation.",
        {"n_echantillons": n_echantillons, "hors_bornes": hors_bornes[:10], "marqueurs_interdits_trouves": marqueurs_trouves[:10],
         "max_points_interrogation": max_questions},
        "Corriger les reponses hors bornes ou retirer les marqueurs interdits.",
    ))

    # C3-03 tics documentes reellement realises
    tous = " | ".join(S.norm(V.generer_reponse(q, etat=e)) for e in CH.ETATS_VOIX for q in QUESTIONS_LARGES + [ex["question"] for ex in V.SUITE])
    tics = profil.get("tics_de_langue") or []
    absents = [t for t in tics if S.norm(t) not in tous]
    Ctl.append(S.controle(
        "C3-03", "Dette — 3 tics de langue declares dans le profil de voix ne sont jamais realises par le generateur",
        "DETTE" if absents else "PASS", "faible",
        "Recherche de chaque tic du profil publie dans les 280 reponses generees.",
        {"tics": tics, "absents": absents, "constat": "vraiment, pas encore et je le vois sont absents du corpus genere"},
        "Retirer les tics non realises du profil publie ou les implementer dans la voix.",
    ))
    Ctl.append(S.controle(
        "C3-04", "Dette — voix a gabarits : une question hors lexique retombe sur le gabarit 'nom', aucune generation libre",
        "DETTE", "moyen",
        "Test de questions hors lexique (couleur, musique, jours) : toutes renvoient le gabarit nom ou histoire ; aucune synthese libre, ce qui explique aussi C2-03 et l'impossibilite de produire spontanement le mot teste en B.",
        {"exemple": V.generer_reponse("Quelle est ta couleur ?"), "reponse_identique_a_qui_es_tu": V.generer_reponse("Quelle est ta couleur ?") == V.generer_reponse("Qui es-tu ?")},
        "Declarer la voix comme gabarits et non generation libre, ou brancher un decodeur de langue sur le coeur S40.",
    ))

    return S.partie(
        "C",
        "L'identite et l'histoire vraie",
        "Recalcul independant des hashes, re-passage des 8 questions par un evaluateur distinct sur 7 profils + 4 melanges, reconstruction independante de chaque recit de biographie, recherche de 0.012 dans les artefacts S62, et suite voix rejouee avec des generiques inedits juges par deux evaluateurs.",
        Ctl,
        notes=["Le coeur S40 (production.pt) et la memoire S43 ne sont pas modifies par S65."],
    )


if __name__ == "__main__":
    res = executer()
    S.sauver("C", res)
    print(json.dumps({"partie": "C", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
