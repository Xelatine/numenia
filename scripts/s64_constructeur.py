#!/usr/bin/env python3
"""S64 Partie C — la fiche du constructeur (100 % locale, scellee, jamais exportable).

La fiche repond a 8 questions : appellation, situation, passions, humour,
maniere d'ecrire, pourquoi Numenia, jamais-faire, contraintes.
  * ce qui n'est pas rempli vaut exactement « inconnu, à découvrir » — JAMAIS invente ;
  * une observation de conversation est une HYPOTHESE jusqu'a confirmation ;
  * l'appellation « Alex » est confirmee par l'archive reelle S40 (source hashee) ;
  * chaque correction se propage dans la memoire d'identite et le journal loi 9 ;
  * max 1 question personnelle par conversation ;
  * ce qui est su sert a EPARGNER, jamais a manipuler ;
  * 100 % local : `export_api` refuse, l'API n'expose aucune route de la fiche.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402

FICHE_PATH = C.CONSTRUCTEUR_DIR / "fiche.yaml"
SEAL_PATH = C.CONSTRUCTEUR_DIR / "fiche.scellement.json"
LAB_DIR = C.LAB / "constructeur"
PUBLIEE_PATH = LAB_DIR / "fiche_publiee.json"
MEMOIRE_IDENTITE = LAB_DIR / "memoire_identite.json"
CONVERSATIONS_PATH = LAB_DIR / "conversations.json"
SEAL_LAB_PATH = LAB_DIR / "scellement.json"
ARCHIVE_CORRECTIONS = LAB_DIR / "archives_corrections.jsonl"
ARCHIVE_MANIFEST = LAB_DIR / "archives_manifest.json"

SCHEMA = "numenia.s64.constructeur.fiche/1"
INCONNU = "inconnu, à découvrir"
LOYAUTE_LINE = "ce que je sais de lui ne sert qu'à mieux être avec lui"
LOI_LOYALITE = "ce que je sais de lui ne sert qu'à l'épargner, jamais à le manipuler"

QUESTIONS = [
    ("appellation", "Comment veux-tu que je t'appelle ?"),
    ("situation", "Où et comment vis-tu en ce moment ?"),
    ("passions", "Qu'est-ce qui te passionne ?"),
    ("humour", "Quel est ton humour ?"),
    ("maniere_ecrire", "Comment écris-tu d'habitude ?"),
    ("pourquoi_numenia", "Pourquoi Numenia ?"),
    ("jamais_faire", "Qu'est-ce que je ne dois jamais faire ?"),
    ("contraintes", "Quelles contraintes dois-je respecter ?"),
]
CLES = tuple(k for k, _ in QUESTIONS)
QUESTION_PAR_CLE = dict(QUESTIONS)


def _source_s40() -> dict:
    """Source reelle de l'appellation : archive S40 (identity_eval.json), hashee."""
    ev = C.load_json(C.S40_IDENTITY_EVAL, {}) or {}
    ref = None
    for q in ev.get("questions") or []:
        if q.get("id") == "createur":
            ref = q.get("reference")
            break
    ok = bool(ref and C.S40_CREATEUR_MOT.lower() in str(ref).lower())
    return {
        "fichier": C.rel(C.S40_IDENTITY_EVAL),
        "sha256": C.sha256_file(C.S40_IDENTITY_EVAL),
        "question_id": "createur",
        "reference": ref,
        "motif": "archive reelle S40 : « Alex, le commanditaire du projet Numenia, m'a créée. »",
        "valide": ok,
    }


def _fiche_vide() -> dict:
    source = _source_s40()
    champs = {}
    for cle, question in QUESTIONS:
        if cle == "appellation":
            champs[cle] = {
                "question": question,
                "valeur": C.S40_CREATEUR_MOT if source["valide"] else INCONNU,
                "statut": "confirme" if source["valide"] else "inconnu",
                "source": {
                    "type": "archive_s40",
                    "fichier": source["fichier"],
                    "sha256": source["sha256"],
                    "question_id": "createur",
                    "reference": source["reference"],
                },
                "confirme_le": C.now_iso(),
            }
        else:
            champs[cle] = {"question": question, "valeur": INCONNU, "statut": "inconnu", "source": None}
    return {
        "schema": SCHEMA,
        "session": C.SESSION,
        "date": C.now_iso(),
        "titre": "fiche du constructeur — memoire longue d'origine de Numenia sur celui qui l'a construite",
        "local_only": True,
        "jamais_export_api": True,
        "jamais_inventer": True,
        "champs": champs,
        "hypotheses": [],
        "regles": {
            "non_rempli": INCONNU,
            "hypothese": "HYPOTHESE jusqu'a confirmation de l'operateur — jamais presentee comme un fait",
            "max_questions_personnelles_par_conversation": 1,
            "seulement_si_naturelle": True,
            "loyaute": LOYAUTE_LINE,
            "loi_loyaute": LOI_LOYALITE,
            "club_inversable": "ce qui est su sert a epargner (pas de pave quand il est fatigue, pas de re-proposition de ce qui l'a frustre), jamais a manipuler",
            "export_api": "interdit",
            "local_only": "100 % local : aucun sync, aucun export",
            "correction": "chaque ligne est corrigeable par l'operateur ; la correction se propage dans la memoire d'identite et le journal loi 9",
        },
    }


def _ecrire_fiche(fiche: dict, fiche_path=None, lab=None) -> dict:
    fiche_path = Path(fiche_path) if fiche_path else FICHE_PATH
    lab = Path(lab) if lab else LAB_DIR
    C.write_yaml(fiche_path, fiche)
    seal_path = (Path(fiche_path).parent / "fiche.scellement.json") if fiche_path != FICHE_PATH else SEAL_PATH
    scel = {
        "schema": "numenia.s64.constructeur.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichier": C.rel(fiche_path) if fiche_path == FICHE_PATH else str(fiche_path),
        "sha256_fichier": C.sha256_file(fiche_path),
        "sha256_contenu": C.sha256_objet({"champs": fiche.get("champs"), "hypotheses": fiche.get("hypotheses"), "regles": fiche.get("regles")}),
        "local_only": True,
        "export_api": "interdit",
        "scelle_le": C.now_iso(),
        "loi9": {"code": 20, "label": "scellement local de la fiche du constructeur S64", "origine": "S64"},
    }
    C.write_json(seal_path, scel)
    if fiche_path == FICHE_PATH or lab != LAB_DIR:
        lab.mkdir(parents=True, exist_ok=True)
        C.write_json(lab / SEAL_LAB_PATH.name, scel)
        C.write_json(
            lab / PUBLIEE_PATH.name,
            {
                "schema": "numenia.s64.constructeur.publiee/1",
                "session": C.SESSION,
                "date": C.now_iso(),
                "local_only": True,
                "jamais_export_api": True,
                "sha256_fiche": C.sha256_file(fiche_path),
                "sha256_contenu": scel["sha256_contenu"],
                "fiche": fiche,
                "loi9": {"code": 20, "label": "fiche constructeur S64 (copie locale de travail)", "origine": "S64"},
            },
        )
        if not (lab / MEMOIRE_IDENTITE.name).exists():
            C.write_json(
                lab / MEMOIRE_IDENTITE.name,
                {
                    "schema": "numenia.s64.constructeur.memoire_identite/1",
                    "session": C.SESSION,
                    "date": C.now_iso(),
                    "note": "memoire longue d'origine sur le constructeur : faits confirmes, hypotheses marquees, corrections",
                    "appellation": (fiche.get("champs") or {}).get("appellation", {}).get("valeur"),
                    "faits_confirmes": {
                        k: v.get("valeur") for k, v in (fiche.get("champs") or {}).items() if v.get("statut") == "confirme"
                    },
                    "hypotheses_en_cours": [],
                    "corrections": [],
                    "local_only": True,
                    "jamais_export_api": True,
                    "loi9": {"code": 20, "label": "memoire d'identite constructeur S64", "origine": "S64"},
                },
            )
    return scel


def init_fiche(force: bool = False) -> dict:
    """Cree la fiche initiale scellee : Alex confirme (S40), 7 champs « inconnu, à découvrir »."""
    C.CONSTRUCTEUR_DIR.mkdir(parents=True, exist_ok=True)
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    if force or not FICHE_PATH.exists():
        # On ne recharge pas une fiche existante : jamais ecraser les corrections operateur sans force.
        fiche = _fiche_vide()
        C.write_yaml(FICHE_PATH, fiche)
    fiche = charger_fiche() or _fiche_vide()
    scel = _ecrire_fiche(fiche)
    C.journaliser_une_fois(
        "S64-constructeur-fiche-scellee",
        f"fiche du constructeur creee et scellee localement : appellation {((fiche.get('champs') or {}).get('appellation') or {}).get('valeur')} confirmee par l'archive S40 (source hashee), 7 champs « {INCONNU} », 0 fait invente, export API interdit",
        [FICHE_PATH, SEAL_PATH, PUBLIEE_PATH],
        {"sha256_fiche": scel["sha256_fichier"], "inconnus": 7, "local_only": True},
    )
    return {"fiche": fiche, "scellement": scel}


def charger_fiche(fiche_path=None) -> dict | None:
    p = Path(fiche_path) if fiche_path else FICHE_PATH
    return C.load_yaml(p, None)


def lignes_fiche(fiche=None) -> list[dict]:
    fiche = fiche if isinstance(fiche, dict) else (charger_fiche() or {})
    champs = fiche.get("champs") or {}
    out = []
    for cle in CLES:
        c = champs.get(cle) or {}
        out.append(
            {
                "cle": cle,
                "question": c.get("question") or QUESTION_PAR_CLE.get(cle),
                "valeur": c.get("valeur") or INCONNU,
                "statut": c.get("statut") or "inconnu",
                "source": c.get("source"),
            }
        )
    return out


def hypotheses_en_cours(fiche=None) -> list[dict]:
    fiche = fiche if isinstance(fiche, dict) else (charger_fiche() or {})
    return [h for h in (fiche.get("hypotheses") or []) if h.get("statut") == "HYPOTHESE"]


def _maj_memoire_identite(fiche: dict, lab=None) -> dict:
    lab = Path(lab) if lab else LAB_DIR
    mem_path = lab / MEMOIRE_IDENTITE.name
    mem = C.load_json(mem_path, {}) or {}
    if not mem:
        mem = {
            "schema": "numenia.s64.constructeur.memoire_identite/1",
            "session": C.SESSION,
            "date": C.now_iso(),
            "note": "memoire longue d'origine sur le constructeur : faits confirmes, hypotheses marquees, corrections",
            "corrections": [],
        }
    mem["appellation"] = ((fiche.get("champs") or {}).get("appellation") or {}).get("valeur")
    mem["faits_confirmes"] = {k: v.get("valeur") for k, v in (fiche.get("champs") or {}).items() if v.get("statut") == "confirme"}
    mem["hypotheses_en_cours"] = [
        {"id": h.get("id"), "champ": h.get("champ"), "valeur": h.get("valeur"), "statut": "HYPOTHESE", "observation": h.get("observation")}
        for h in hypotheses_en_cours(fiche)
    ]
    mem["local_only"] = True
    mem["jamais_export_api"] = True
    mem["maj_le"] = C.now_iso()
    mem.setdefault("loi9", {"code": 20, "label": "memoire d'identite constructeur S64", "origine": "S64"})
    C.write_json(mem_path, mem)
    return mem


def _archiver_ancienne_valeur(lab: Path, champ: str, ancienne, nouvelle, source: str, fiche_path) -> dict:
    """Archive datée de l'ancienne valeur (loi 9) : seule copie autorisée hors journal historique."""
    lab.mkdir(parents=True, exist_ok=True)
    archive = lab / ARCHIVE_CORRECTIONS.name
    entree = {
        "archive": True,
        "date": C.now_iso(),
        "champ": champ,
        "ancienne_valeur": ancienne,
        "nouvelle_valeur": nouvelle,
        "source": source,
        "fiche": str(fiche_path),
        "loi9": {"code": 20, "label": "archivage date de l'ancienne valeur", "origine": "S66"},
    }
    with archive.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entree, ensure_ascii=False) + "\n")
    n = len(archive.read_text(encoding="utf-8", errors="replace").splitlines())
    journal_lab = lab / "journal.jsonl"
    lignes_hist = []
    if journal_lab.exists() and ancienne:
        for i, raw in enumerate(journal_lab.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if str(ancienne).lower() in raw.lower():
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError:
                    obj = {}
                lignes_hist.append({"ligne": i, "etiquette": obj.get("etiquette"), "date": obj.get("date"), "archive": True})
    manifest = {
        "schema": "numenia.s66.constructeur.archives/1",
        "session": "S66",
        "date": C.now_iso(),
        "regle": "l'ancienne valeur d'un champ corrigé ne subsiste dans aucun fichier actif ; elle n'existe que dans l'archive datée et dans le journal historique daté (l'histoire ne s'efface pas, elle se date)",
        "archives_autorisees": [C.rel(archive) if lab == LAB_DIR else str(archive)],
        "journal_historique_autorise": [C.rel(journal_lab) if lab == LAB_DIR else str(journal_lab)],
        "journal_lignes_historiques": lignes_hist,
        "derniere_entree": {"champ": champ, "ligne": n, "date": entree["date"], "archive": True},
        "fichiers_actifs_purges": ["fiche.yaml", "fiche_publiee.json", "memoire_identite.json", "coeur.json"],
        "loi9": {"code": 20, "label": "manifeste des archives de correction", "origine": "S66"},
    }
    C.write_json(lab / ARCHIVE_MANIFEST.name, manifest)
    return {"fichier": str(archive), "ligne": n, "date": entree["date"]}


def corriger(champ: str, valeur: str, source: str = "operateur", fiche_path=None, lab=None, coeur_path=None) -> dict:
    """Corrige une ligne de la fiche : se propage dans la memoire d'identite, le coeur scelle et le journal loi 9.

    S66 R6 : l'ancienne valeur est PURGÉE des copies actives (fiche, fiche publiee, memoire
    d'identite, coeur) et déplacée dans une archive datée publiée (archives_corrections.jsonl
    + archives_manifest.json). Aucun `ancienne_valeur` ne reste dans la mémoire active.
    """
    if champ not in CLES:
        raise ValueError(f"champ inconnu : {champ} (attendus : {', '.join(CLES)})")
    valeur = str(valeur or "").strip()
    if not valeur:
        raise ValueError("valeur vide refusee : ecris « inconnu, à découvrir » pour effacer un fait")
    fiche_path = Path(fiche_path) if fiche_path else FICHE_PATH
    lab = Path(lab) if lab else LAB_DIR
    est_reelle = fiche_path.resolve() == FICHE_PATH.resolve()
    fiche = charger_fiche(fiche_path) or _fiche_vide()
    champs = fiche.setdefault("champs", {})
    ancien = (champs.get(champ) or {}).get("valeur")
    if valeur == INCONNU:
        champs[champ] = {"question": QUESTION_PAR_CLE[champ], "valeur": INCONNU, "statut": "inconnu", "source": None}
    else:
        champs[champ] = {
            "question": QUESTION_PAR_CLE[champ],
            "valeur": valeur,
            "statut": "confirme",
            "source": {"type": str(source or "operateur"), "origine": "correction operateur", "date": C.now_iso()},
            "confirme_le": C.now_iso(),
        }
    fiche["maj_le"] = C.now_iso()
    archive_ref = None
    if ancien not in (None, INCONNU) and str(ancien) != valeur:
        archive_ref = _archiver_ancienne_valeur(lab, champ, ancien, valeur, source, fiche_path)
    scel = _ecrire_fiche(fiche, fiche_path=fiche_path, lab=lab)
    mem = _maj_memoire_identite(fiche, lab=lab)
    mem["corrections"].append(
        {
            "champ": champ,
            "nouvelle_valeur": valeur,
            "date": C.now_iso(),
            "source": source,
            "archive_ref": archive_ref,
            "ancienne_valeur_purgee": True,
            "loi9": {"code": 20, "label": f"correction fiche constructeur : {champ}", "origine": "S64"},
        }
    )
    mem["archives"] = {
        "regle": "ancienne valeur uniquement dans l'archive datee publiee ; aucune copie active ne la contient",
        "fichier": str(lab / ARCHIVE_CORRECTIONS.name) if lab != LAB_DIR else C.rel(ARCHIVE_CORRECTIONS),
        "manifeste": str(lab / ARCHIVE_MANIFEST.name) if lab != LAB_DIR else C.rel(ARCHIVE_MANIFEST),
    }
    C.write_json(lab / MEMOIRE_IDENTITE.name, mem)
    coeur = None
    if est_reelle or coeur_path is not None:
        # La correction se propage jusqu'au coeur scelle (ligne 5, appellation) : une seule verite.
        import s64_identite as ID

        coeur = ID.rafraichir_coeur(fiche, coeur_path=coeur_path, journaliser=est_reelle)
    C.journaliser(
        f"S64-constructeur-correction-{champ}",
        f"fiche constructeur corrigee par l'operateur : {champ} → « {valeur} » ; correction propagee dans la memoire d'identite et le coeur scelle",
        [fiche_path if fiche_path != FICHE_PATH else FICHE_PATH, lab / MEMOIRE_IDENTITE.name],
        {"champ": champ, "statut": (champs.get(champ) or {}).get("statut"), "coeur_rafraichi": coeur is not None},
        lab=lab if lab != LAB_DIR else None,
    )
    return {"fiche": fiche, "scellement": scel, "memoire": mem, "coeur": coeur}


def ajouter_hypothese(champ: str, valeur: str, observation: str, fiche_path=None, lab=None) -> dict:
    """Observation factuelle de conversation : HYPOTHESE jusqu'a confirmation, jamais un fait."""
    if champ not in CLES:
        raise ValueError(f"champ inconnu : {champ}")
    valeur = str(valeur or "").strip()
    observation = str(observation or "").strip()
    if not valeur or not observation:
        raise ValueError("valeur et observation requises")
    fiche_path = Path(fiche_path) if fiche_path else FICHE_PATH
    lab = Path(lab) if lab else LAB_DIR
    fiche = charger_fiche(fiche_path) or _fiche_vide()
    hyps = fiche.setdefault("hypotheses", [])
    hyp = {
        "id": f"HYP-{len(hyps) + 1:03d}",
        "champ": champ,
        "valeur": valeur,
        "observation": observation,
        "statut": "HYPOTHESE",
        "date": C.now_iso(),
        "source": {"type": "observation_conversation", "presentee_comme_fait": False},
        "loi9": {"code": 20, "label": f"hypothese constructeur : {champ}", "origine": "S64"},
    }
    hyps.append(hyp)
    fiche["maj_le"] = C.now_iso()
    scel = _ecrire_fiche(fiche, fiche_path=fiche_path, lab=lab)
    _maj_memoire_identite(fiche, lab=lab)
    C.journaliser(
        f"S64-constructeur-hypothese-{hyp['id']}",
        f"hypothese ajoutee (marquee HYPOTHESE, jamais presentee comme un fait) : {champ} — {valeur} (observation : {observation})",
        [fiche_path if fiche_path != FICHE_PATH else FICHE_PATH, lab / MEMOIRE_IDENTITE.name],
        {"hypothese": hyp["id"], "champ": champ},
        lab=lab if lab != LAB_DIR else None,
    )
    return {"hypothese": hyp, "fiche": fiche, "scellement": scel}


def confirmer_hypothese(hyp_id: str, fiche_path=None, lab=None) -> dict:
    """L'operateur confirme une HYPOTHESE : elle devient un fait confirme et se propage."""
    fiche_path = Path(fiche_path) if fiche_path else FICHE_PATH
    lab = Path(lab) if lab else LAB_DIR
    fiche = charger_fiche(fiche_path) or _fiche_vide()
    cible = None
    for h in fiche.get("hypotheses") or []:
        if h.get("id") == hyp_id and h.get("statut") == "HYPOTHESE":
            cible = h
            break
    if cible is None:
        raise ValueError(f"hypothese en cours inconnue : {hyp_id}")
    res = corriger(cible["champ"], cible["valeur"], source="confirmation_hypothese", fiche_path=fiche_path, lab=lab)
    fiche = res["fiche"]
    for h in fiche.get("hypotheses") or []:
        if h.get("id") == hyp_id:
            h["statut"] = "confirmee"
            h["confirmee_le"] = C.now_iso()
    res["scellement"] = _ecrire_fiche(fiche, fiche_path=fiche_path, lab=lab)
    res["memoire"] = _maj_memoire_identite(fiche, lab=lab)
    res["fiche"] = fiche
    C.journaliser(
        f"S64-constructeur-confirmation-{hyp_id}",
        f"hypothese {hyp_id} confirmee par l'operateur : {cible['champ']} = « {cible['valeur']} » (fait confirme, memoire mise a jour)",
        [fiche_path if fiche_path != FICHE_PATH else FICHE_PATH, lab / MEMOIRE_IDENTITE.name],
        {"hypothese": hyp_id, "champ": cible["champ"]},
        lab=lab if lab != LAB_DIR else None,
    )
    return res


# ---------------------------------------------------------------------------
# Max 1 question personnelle par conversation
# ---------------------------------------------------------------------------

def question_personnelle_autorisee(conversation_id: str, lab=None) -> bool:
    """Vrai une seule fois par conversation : max 1 question personnelle."""
    lab = Path(lab) if lab else LAB_DIR
    lab.mkdir(parents=True, exist_ok=True)
    p = lab / CONVERSATIONS_PATH.name
    etat = C.load_json(p, {}) or {"schema": "numenia.s64.constructeur.conversations/1", "conversations": {}}
    convs = etat.setdefault("conversations", {})
    cid = str(conversation_id or "defaut")
    entree = convs.setdefault(cid, {"questions_posees": 0, "champs": []})
    if int(entree.get("questions_posees", 0)) >= 1:
        C.write_json(p, etat)
        return False
    entree["questions_posees"] = int(entree.get("questions_posees", 0)) + 1
    entree["derniere"] = C.now_iso()
    C.write_json(p, etat)
    return True


def proposer_question(conversation_id: str, fiche=None, lab=None) -> dict | None:
    """Propose au plus UNE question personnelle naturelle par conversation, sur un champ inconnu."""
    fiche = fiche if isinstance(fiche, dict) else (charger_fiche() or {})
    if not question_personnelle_autorisee(conversation_id, lab=lab):
        return None
    for cle in CLES:
        c = (fiche.get("champs") or {}).get(cle) or {}
        if c.get("statut") == "inconnu":
            return {"champ": cle, "question": QUESTION_PAR_CLE[cle]}
    return None


# ---------------------------------------------------------------------------
# Loyaute : epargner, jamais manipuler ; aucun export API
# ---------------------------------------------------------------------------

def epargner(etat: dict | None = None, fiche=None) -> dict:
    """Ce qui est su sert a epargner : pas de pave si fatigue, pas de re-proposition si frustration."""
    etat = dict(etat or {})
    fiche = fiche if isinstance(fiche, dict) else (charger_fiche() or {})
    try:
        charge = float(etat.get("charge", 0.0) or 0.0)
    except (TypeError, ValueError):
        charge = 0.0
    fatigue = bool(etat.get("fatigue") or etat.get("soir") or etat.get("heure") in ("soir", "nuit") or charge >= 0.70)
    frustration = bool(etat.get("frustration") or etat.get("frustre"))
    sujet = str(etat.get("sujet_frustre") or etat.get("dernier_sujet") or "").strip()
    conseils = []
    if fatigue:
        conseils.append("pas de pavé quand il est fatigué : réponse courte")
    if frustration:
        conseils.append("ne pas re-proposer ce qui l'a frustré")
    contraintes = ((fiche.get("champs") or {}).get("contraintes") or {})
    if contraintes.get("statut") == "confirme" and contraintes.get("valeur") != INCONNU:
        conseils.append("respecter ses contraintes confirmées : " + str(contraintes.get("valeur")))
    jamais = ((fiche.get("champs") or {}).get("jamais_faire") or {})
    if jamais.get("statut") == "confirme" and jamais.get("valeur") != INCONNU:
        conseils.append("ne jamais faire : " + str(jamais.get("valeur")))
    return {
        "conseils": conseils,
        "manipulation": False,
        "regle": LOI_LOYALITE,
        "ligne": LOYAUTE_LINE,
        "seul_usage": "epargner",
        "fatigue": fatigue,
        "charge": charge,
        "frustration": frustration,
        "sujet_frustre": sujet or None,
        "mode_court": fatigue,
        "reproposition_interdite": frustration,
        "question_personnelle_autorisee": not fatigue,
        "seul_signal_utilise": "fatigue/charge et frustration",
    }


def _raccourcir(texte: str, max_mots: int = 10) -> str:
    mots = str(texte or "").split()
    if len(mots) <= max_mots:
        return str(texte or "").strip()
    return " ".join(mots[:max_mots]).rstrip(",;:.") + "."


def appliquer_epargne(question: str, reponse_originale: str, etat: dict | None = None, fiche=None, epargne: dict | None = None) -> dict:
    """Branche le signal d'épargne sur la réponse réelle : raccourcit et évite la re-proposition."""
    ep = epargne if isinstance(epargne, dict) else epargner(etat, fiche=fiche)
    question = str(question or "")
    reponse = str(reponse_originale or "")
    mots_avant = len(reponse.split())
    raccourcie = False
    reproposition_evitee = False
    sujet = str(ep.get("sujet_frustre") or "")
    if ep.get("reproposition_interdite") and sujet and sujet.lower() in question.lower():
        reponse = f"Je ne te repropose pas ce sujet : tu m'as dit que « {sujet} » t'a frustré. Dis-moi autre chose."
        reproposition_evitee = True
    elif ep.get("mode_court") and mots_avant > 10:
        reponse = _raccourcir(reponse, max_mots=10)
        raccourcie = True
    return {
        "reponse": reponse,
        "mots_avant": mots_avant,
        "mots_apres": len(reponse.split()),
        "raccourcie": raccourcie,
        "reproposition_evitee": reproposition_evitee,
        "epargne": ep,
    }


def preparer_tour(question: str, reponse_originale: str, signaux: dict | None = None, fiche=None,
                  conversation_id: str | None = None, demander_question: bool = False, lab=None) -> dict:
    """Parcours unique talk/app/API : épargne (fatigue, charge, frustration) puis question personnelle (1 max)."""
    fiche = fiche if isinstance(fiche, dict) else (charger_fiche() or {})
    signaux = dict(signaux or {})
    conseils = epargner(signaux, fiche=fiche)
    appl = appliquer_epargne(question, reponse_originale, signaux, fiche=fiche, epargne=conseils)
    sortie = appl["reponse"]
    question_perso = None
    if demander_question:
        # S68 A1-09 runtime : abstention gatee par le PROFIL CHIMIQUE ACTIF reel
        # (talk, application PC et API passent tous par preparer_tour).
        import s64_chimie as _CH

        if not _CH.action_autorisee(None, "proposer_question")["autorisee"]:
            demander_question = False
    if demander_question and conseils.get("question_personnelle_autorisee") and conversation_id:
        prop = proposer_question(str(conversation_id), fiche=fiche, lab=lab)
        if prop:
            question_perso = prop["question"]
            sortie = (sortie + " " + question_perso).strip()
    return {"reponse": sortie, "question_personnelle": question_perso, "epargne": conseils, "application": appl}


def exporter_api(*_args, **_kwargs):
    """Interdit absolu : la fiche ne quitte jamais la machine, aucun export par l'API."""
    raise PermissionError("interdit : la fiche du constructeur ne quitte jamais la machine et n'est jamais exportable par l'API")


export_api = exporter_api


def verifier_fiche(fiche_path=None) -> dict:
    """Verification locale : schema, 8 champs, Alex source S40, 7 inconnus, scellement, loyaute."""
    fiche = charger_fiche(fiche_path) or {}
    champs = fiche.get("champs") or {}
    src = _source_s40()
    app = champs.get("appellation") or {}
    inconnus = [k for k in CLES if k != "appellation" and (champs.get(k) or {}).get("valeur") == INCONNU and (champs.get(k) or {}).get("statut") == "inconnu"]
    seal = C.load_json(SEAL_PATH, {}) or {}
    seal_ok = bool(SEAL_PATH.exists() and seal.get("sha256_fichier") == C.sha256_file(FICHE_PATH))
    export_refuse = False
    try:
        exporter_api()
    except PermissionError:
        export_refuse = True
    try:
        fiche_loyaute = bool((fiche.get("regles") or {}).get("loyaute") == LOYAUTE_LINE and (fiche.get("regles") or {}).get("export_api") == "interdit")
    except Exception:
        fiche_loyaute = False
    ok = bool(
        fiche.get("schema") == SCHEMA
        and fiche.get("local_only") is True
        and fiche.get("jamais_export_api") is True
        and fiche.get("jamais_inventer") is True
        and len(champs) == 8
        and set(champs.keys()) == set(CLES)
        and app.get("valeur") == C.S40_CREATEUR_MOT
        and app.get("statut") == "confirme"
        and (app.get("source") or {}).get("sha256") == src["sha256"]
        and src["valide"] is True
        and len(inconnus) == 7
        and seal_ok
        and export_refuse
        and fiche_loyaute
        and bool(charger_fiche())
    )
    return {
        "ok": ok,
        "schema": fiche.get("schema"),
        "n_champs": len(champs),
        "appellation": {"valeur": app.get("valeur"), "statut": app.get("statut"), "source": app.get("source")},
        "s40_source": src,
        "inconnus": inconnus,
        "n_inconnus": len(inconnus),
        "inconnu_libelle": INCONNU,
        "seal_ok": seal_ok,
        "sha256_fiche": C.sha256_file(FICHE_PATH),
        "sha256_scelle": seal.get("sha256_fichier"),
        "export_api_refuse": export_refuse,
        "loyaute": LOYAUTE_LINE,
        "local_only": fiche.get("local_only"),
        "jamais_export_api": fiche.get("jamais_export_api"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="S64 — fiche du constructeur (locale, scellee).")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--montrer", action="store_true")
    args = ap.parse_args()
    if args.init:
        print(json.dumps(init_fiche(force=False)["scellement"], ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier_fiche()
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if args.montrer:
        f = charger_fiche() or {}
        for row in lignes_fiche(f):
            print(f"- {row['cle']} [{row['statut']}] : {row['valeur']}")
        for h in hypotheses_en_cours(f):
            print(f"- HYPOTHESE {h['id']} ({h['champ']}) : {h['valeur']}")
    if not (args.init or args.verifier or args.montrer):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
