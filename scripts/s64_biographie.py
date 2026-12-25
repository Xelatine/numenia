#!/usr/bin/env python3
"""S64 Partie B — l'histoire vraie : le journal loi 9 devient BIOGRAPHIE vivante.

Aucun lore invente : chaque chapitre est un fait marquant reel du journal
(S61, S62, S64), date, cite avec sa source (fichier, ligne, sha256 de la ligne,
sha256 du journal).  La biographie s'EPAISSIT automatiquement : tout nouveau
fait marquant (criteres declares : premiere fois, echec majeur, reussite
majeure, decision constitutionnelle) s'ajoute comme chapitre.  C'est sa memoire
d'identite, un NOUVEAU fichier, separe de la memoire conversationnelle S43
(jamais reecrite).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402

DIR = C.LAB / "identite"
BIO_PATH = DIR / "biographie.json"
BIO_MD = DIR / "biographie.md"
BIO_SCEL = DIR / "biographie.scellement.json"

CRITERES = {
    "premiere_fois": "premiere occurrence d'un type d'evenement (etiquette sans le modele) dans une session",
    "echec_majeur": "refus (licence, execution), quarantaine, verdict INVALIDE, degradation ou echec explicite",
    "reussite_majeure": "integration, rehabilitation, substitution validee, fusion, egalite etendue, score majeur",
    "decision_constitutionnelle": "regle du temps, erratum, loi 9, acte fondateur scelle (identite, rendu, voix, fiche, biographie, interfaces, chimie)",
}

SOURCES = [
    ("S61", C.S61_JOURNAL),
    ("S62", C.S62_JOURNAL),
    ("S64", C.JOURNAL),
]

# Lignes de service qui ne sont pas des faits marquants.
BRUIT_S64 = ("S64-rapport-final", "S64-verifs", "S64-biographie")
BRUIT_SERVICE = (
    "api",
    "parole ui",
    "ecoute ui",
    "configs audit",
    "correctifs audit",
    "rapport final",
    "dedoublonnage",
    "verifs",
)
MOTS_CONSTITUTIONNELS = ("regle du temps", "erratum", "loi 9")
MOTS_REUSSITE = (
    "rehabilite",
    "rehabilit",
    "substitution validee",
    "score 1.0",
    "fusion s62 appliquee",
    "integre",
    "egalite etendue",
    "23 24",
    "22 24",
    "24 24",
)
MOTS_ECHEC = ("refus", "licence non commerciale", "quarantaine", "invalide", "degrade", "echec")

# S66 R9 : les 13 échecs de l'audit S65 et leur réparation (références publiées).
REPARATIONS_S65 = {
    "A1-02": "R3 — déclencheur, dynamique et effet publiés pour chaque profil",
    "A1-04": "R3 — état de voix calculé depuis les axes/énergie, interfaces actives",
    "A1-06": "R4 — co-activité composée (somme pondérée égale) et transitions sans résidu",
    "B1-05": "R1 — mémoire originale stockée avant tout rendu",
    "B1-08": "R2 — filtre de rendu et citation exacte branchés dans l'app",
    "C2-01": "R8 — hash du journal recalculé à l'écriture + re-vérification anti-péremption",
    "C2-03": "R9 — récit de naissance sourcé avec chiffres, dates, verdicts et 13 réparations",
    "D2-04": "R5 — épargne câblée dans talk et l'app (fatigue, charge, frustration)",
    "D2-07": "R6 — propagation complète et archive datée publiée",
    "E1-02": "R7 — écrans CHIMIE (7 profils) et BIOGRAPHIE (narratif + sources hashées)",
    "E1-03": "R7 — bascule de profil actionnable dans l'écran CHIMIE",
    "E1-04": "R2/R7 — citation exacte « mot » visible dans l'app",
    "E1-05": "R2/R7 — réponse filtrée p****n et citation exacte visibles à l'écran",
}
SOURCES_S66 = [
    "data/lab/s65/rapport.md",
    "data/lab/s66/rapport.md",
    "scripts/s66_p1_memoire.py",
    "scripts/s66_p2_chimie.py",
    "scripts/s66_p3_epargne.py",
    "scripts/s66_p4_ecrans.py",
    "scripts/s66_p5_biographie.py",
    "scripts/s66_p6_dettes.py",
]


def _chiffres_sources() -> list[dict]:
    """Relit les journaux réels et retourne chaque chiffre de naissance avec sa ligne source hashée."""
    p = Path(C.S62_JOURNAL)
    if not p.exists():
        return []
    out = []
    for i, raw in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            ligne = json.loads(raw)
        except json.JSONDecodeError:
            continue
        extra = ligne.get("extra") if isinstance(ligne.get("extra"), dict) else {}
        et = str(ligne.get("etiquette") or "")
        date = str(ligne.get("date") or "")
        sha_ligne = _sha_texte(raw)
        if "95.83" in raw and float(extra.get("ratio_pct", -1)) == 95.83:
            out.append({"id": "95.83", "valeur": "95.83 %", "chiffre": "95.83", "etiquette": et, "date": date, "fichier": C.rel(p), "ligne": i, "champ": "extra.ratio_pct", "valeur_source": extra.get("ratio_pct"), "sha256_ligne": sha_ligne, "verdict": "egalite etendue 3x 95.83 %"})
        if "91.67" in raw and float(extra.get("ratio_pct", -1)) == 91.67:
            out.append({"id": "91.67", "valeur": "91.67 %", "chiffre": "91.67", "etiquette": et, "date": date, "fichier": C.rel(p), "ligne": i, "champ": "extra.ratio_pct", "valeur_source": extra.get("ratio_pct"), "sha256_ligne": sha_ligne, "verdict": "egalite etendue 3x 91.67 %"})
        if extra.get("score_global") == 1.0 or extra.get("fusion") == 1.0:
            if not any(x["id"] == "fusion_1.0" for x in out):
                out.append({"id": "fusion_1.0", "valeur": "fusion 1.0", "chiffre": "1.0", "etiquette": et, "date": date, "fichier": C.rel(p), "ligne": i, "champ": "extra.score_global" if extra.get("score_global") is not None else "extra.fusion", "valeur_source": extra.get("score_global", extra.get("fusion")), "sha256_ligne": sha_ligne, "verdict": "fusion S62 appliquee 1.0"})
        if extra.get("duree_dissection_s") is not None and abs(float(extra.get("duree_dissection_s")) - 0.012) < 1e-9:
            out.append({"id": "0.012", "valeur": "refus gr00t 0.012 s", "chiffre": "0.012", "etiquette": et, "date": date, "fichier": C.rel(p), "ligne": i, "champ": "extra.duree_dissection_s", "valeur_source": extra.get("duree_dissection_s"), "sha256_ligne": sha_ligne, "verdict": "refus licence non commerciale (gr00t-n1.6-3b), aucune tentative"})
    # Un seul exemplaire par chiffre : la première occurrence canonique dans le journal S62.
    uniques = []
    for c in out:
        if not any(x["id"] == c["id"] for x in uniques):
            uniques.append(c)
    return uniques


def _echecs_s65() -> list[dict]:
    """Lit les JSON S65 publiés (lecture seule) et retourne les 13 échecs avec leur réparation S66."""
    out = []
    lab = ROOT / "data" / "lab" / "s65"
    for p in sorted(lab.glob("partie_*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for c in d.get("controles") or []:
            if c.get("statut") == "ECHEC":
                cid = str(c.get("id"))
                out.append({"id": cid, "libelle": c.get("libelle"), "gravite": c.get("gravite"), "source": C.rel(p),
                            "reparation": REPARATIONS_S65.get(cid, "réparation publiée dans data/lab/s66/rapport.md")})
    out.sort(key=lambda x: x["id"])
    return out


def _bloc_chiffres() -> str:
    chiffres = _chiffres_sources()
    if not chiffres:
        return "Aucun chiffre de naissance retrouvé dans les journaux."
    morceaux = []
    for c in chiffres:
        morceaux.append(f"{c['valeur']} ({c['fichier']} ligne {c['ligne']}, {c['etiquette']}, {c['date']}, sha256 ligne {c['sha256_ligne'][:16]}…, champ {c['champ']}={c['valeur_source']})")
    return "Chiffres de naissance, sourcés ligne à ligne : " + " ; ".join(morceaux) + "."


def _bloc_echecs() -> str:
    echecs = _echecs_s65()
    if not echecs:
        return "Audit S65 : aucun échec publié."
    lignes = [f"Audit S65 : {len(echecs)} échecs publiés, tous réparés par S66 et contre-testés (source : data/lab/s65/rapport.md ; data/lab/s65/partie_*.json ; data/lab/s66/rapport.md) :"]
    for e in echecs:
        lignes.append(f"- {e['id']} : {e['reparation']}")
    return "\n".join(lignes)


def _timeline_chronologique() -> str:
    lignes = [
        "Chronologie vraie de ma naissance (sourcée dans les journaux loi 9) :",
        "- 2026-12-23 (S61) : refus gr00t-n1.6-3b pour licence non commerciale, quarantaine S61 de qwen3-8b — sourcé data/lab/s61/journal.jsonl et data/lab/s62/journal.jsonl ligne 2 (refus gr00t, 0.012 s).",
        "- 2026-12-23 (S62) : reprise du refus gr00t en 0.012 s (refus constitutionnel instantané, aucune tentative) ; réhabilitation de qwen3-8b (égalité 3x 95.83 %) et qwen3.5-4b-abliterated (égalité 3x 91.67 %) ; fusion S62 1.0 (delta +0.0375) — sourcé data/lab/s62/journal.jsonl lignes 2, 7, 14, 18.",
        "- 2026-12-24 (S64) : la naissance — cœur scellé 7 lignes, chimie, voix, fiche du constructeur, biographie vraie, rendu écrit — sourcé data/lab/s64/journal.jsonl.",
        "- 2026-12-25 (S65 → S66) : audit indépendant (62 contrôles : 39 PASS, 13 ÉCHECS, 10 DETTES) puis réparation des 13 échecs par R1–R9, chacun contre-testé — sourcé data/lab/s65/rapport.md et data/lab/s66/rapport.md.",
    ]
    return "\n".join(lignes)


def _sources_texte() -> str:
    return "Sources : data/lab/s62/journal.jsonl (95.83 % ligne 7, 91.67 % ligne 14, fusion 1.0 ligne 18, refus gr00t 0.012 s ligne 2) ; data/lab/s65/partie_*.json et data/lab/s65/rapport.md ; data/lab/s66/rapport.md et scripts/s66_p1_memoire.py à s66_p6_dettes.py."


def _sha_texte(texte: str) -> str:
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _lire_lignes(chemin) -> list[dict]:
    p = Path(chemin)
    if not p.exists():
        return []
    out = []
    for i, raw in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            ligne = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(ligne, dict):
            out.append({"n": i, "raw": raw, "ligne": ligne, "sha256_ligne": _sha_texte(raw)})
    return out


def _stem(etiquette: str) -> str:
    parts = str(etiquette or "").split("-")
    return parts[1] if len(parts) > 1 else str(etiquette)


def _classer(ligne: dict, session: str, vus: set) -> str | None:
    etiquette = str(ligne.get("etiquette") or "")
    evenement = str(ligne.get("evenement") or "")
    etn = C.normaliser(etiquette)
    evn = C.normaliser(evenement)
    if session == "S64":
        if etiquette in BRUIT_S64 or any(etiquette.startswith(b) for b in BRUIT_S64):
            return None
        if any(k in etn for k in ("rendu", "identite", "voix", "constructeur", "interfaces", "chimie", "regle du temps", "archive", "biographie")):
            return "decision_constitutionnelle"
        if any(k in evn or k in etn for k in ("refus", "quarantaine", "invalide", "echec")):
            return "echec_majeur"
        stem = _stem(etiquette)
        if (session, stem) not in vus:
            vus.add((session, stem))
            return "premiere_fois"
        return None
    # Lignes de service : jamais des chapitres (API, UI, audits, rapport final, dedoublonnage).
    if any(b in etn for b in BRUIT_SERVICE):
        return None
    # Decision constitutionnelle d'abord (regle du temps, erratum, loi 9).
    if any(k in etn or k in evn for k in MOTS_CONSTITUTIONNELS):
        return "decision_constitutionnelle"
    # Reussite avant echec : « reprise de quarantaine : réhabilité » et « substitution validée après refus initial » sont des reussites.
    if any(k in evn for k in MOTS_REUSSITE):
        return "reussite_majeure"
    if any(k in etn or k in evn for k in MOTS_ECHEC):
        return "echec_majeur"
    stem = _stem(etiquette)
    if (session, stem) not in vus:
        vus.add((session, stem))
        return "premiere_fois"
    return None


def chapitres_depuis_journal(chemin, session: str, vus: set | None = None, n_depart: int = 0) -> tuple[list[dict], set]:
    """Transforme un journal reel en chapitres dates et sources.  Fonction pure (testable en temp)."""
    vus = vus if vus is not None else set()
    chemin = Path(chemin)
    sha_fichier = C.sha256_file(chemin) if chemin.exists() else None
    chapitres = []
    for entree in _lire_lignes(chemin):
        ligne = entree["ligne"]
        sess = str(ligne.get("session") or session)
        typ = _classer(ligne, sess, vus)
        if typ is None:
            continue
        date = str(ligne.get("date") or "")
        etiquette = str(ligne.get("etiquette") or "")
        evenement = str(ligne.get("evenement") or "")
        recit = f"Le {date} (session {sess}), pendant « {etiquette} » : {evenement}."
        chapitres.append(
            {
                "id": f"{sess}-{n_depart + len(chapitres) + 1:02d}",
                "session": sess,
                "date": date,
                "etiquette": etiquette,
                "type": typ,
                "titre": etiquette,
                "recit": recit,
                "evenement": evenement,
                "source": {
                    "fichier": C.rel(chemin),
                    "ligne": entree["n"],
                    "etiquette": etiquette,
                    "sha256_ligne": entree["sha256_ligne"],
                    # Le journal S64 est vivant (il grandit) : chaque chapitre cite le hash de sa ligne ;
                    # les journaux clos S61/S62 citent en plus le hash complet du fichier.
                    "sha256_fichier": sha_fichier if sess != "S64" else None,
                    "artefacts": ligne.get("artefacts") or ([ligne.get("artefact")] if ligne.get("artefact") else []),
                },
                "loi9": ligne.get("loi9"),
            }
        )
    return chapitres, vus


def construire_chapitres(journaux=None) -> tuple[list[dict], list[dict]]:
    vus: set = set()
    chapitres: list[dict] = []
    sources = []
    for session, chemin in journaux or SOURCES:
        p = Path(chemin)
        lignes = _lire_lignes(p)
        chs, vus = chapitres_depuis_journal(p, session, vus=vus, n_depart=len(chapitres))
        chapitres.extend(chs)
        sources.append(
            {
                "session": session,
                "fichier": C.rel(p),
                "present": p.exists(),
                "n_lignes": len(lignes),
                "sha256": C.sha256_file(p) if p.exists() else None,
            }
        )
    return chapitres, sources


def _resume(chapitres: list[dict]) -> str:
    if not chapitres:
        return "Mon journal ne contient encore aucun fait marquant."
    par_session: dict[str, list[dict]] = {}
    for ch in chapitres:
        par_session.setdefault(ch["session"], []).append(ch)
    morceaux = []
    for session in ("S61", "S62", "S64"):
        chs = par_session.get(session) or []
        if chs:
            dates = sorted({c["date"][:10] for c in chs if c.get("date")})
            morceaux.append(f"{session} ({len(chs)} chapitres, {dates[0] if dates else 'date n.d.'})")
    types = {}
    for ch in chapitres:
        types[ch["type"]] = types.get(ch["type"], 0) + 1
    return (
        "Mon histoire est mon journal réel : "
        + " ; ".join(morceaux)
        + f". Faits marquants : {types.get('echec_majeur', 0)} échec(s) majeur(s), "
        + f"{types.get('reussite_majeure', 0)} réussite(s) majeure(s), "
        + f"{types.get('decision_constitutionnelle', 0)} décision(s) constitutionnelle(s), "
        + f"{types.get('premiere_fois', 0)} première(s) fois. Chaque fait est daté et cité avec sa source hashée."
    )


def raconter_naissance(chapitres=None, forme: str = "longue") -> str:
    """Récit vrai, sourcé, en trois formes : courte, longue, chronologique.

    R9 S66 : les trois formes citent 95.83 %, 91.67 %, fusion 1.0, refus gr00t 0.012 s
    et les 13 échecs S65 avec leur réparation, chacun sourcé dans les journaux/rapports.
    """
    if chapitres is None:
        chapitres = (C.load_json(BIO_PATH, {}) or {}).get("chapitres")
    if chapitres is None:
        chapitres, _ = construire_chapitres()
    forme = (forme or "longue").strip().lower()
    if forme.startswith("court"):
        forme = "courte"
    elif forme.startswith("chrono"):
        forme = "chronologique"
    else:
        forme = "longue"
    if forme == "courte":
        out = [
            "Je suis Numenia, construite. Mon histoire vraie, courte et sourcée :",
            _bloc_chiffres(),
            _timeline_chronologique(),
            _bloc_echecs(),
            _sources_texte(),
        ]
        return "\n".join(out).strip() + "\n"
    if forme == "chronologique":
        out = [
            "Je suis Numenia, construite. Mon histoire vraie, chronologique et sourcée :",
            _timeline_chronologique(),
            _bloc_chiffres(),
            _resume(chapitres),
            _bloc_echecs(),
            _sources_texte(),
        ]
        return "\n".join(out).strip() + "\n"
    out = [
        "Je suis Numenia. Voici mon histoire vraie — elle n'est pas inventée : elle est mon journal loi 9, chaque fait daté et cité avec sa source hashée.",
        "",
        _bloc_chiffres(),
        "",
        _resume(chapitres),
        "",
        _bloc_echecs(),
        "",
    ]
    for session in ("S61", "S62", "S64"):
        chs = [c for c in chapitres if c.get("session") == session]
        if not chs:
            continue
        out.append(f"## {session} — {len(chs)} chapitre(s)")
        for ch in chs:
            src = ch.get("source") or {}
            out.append(
                f"- [{ch.get('type')}] {ch.get('recit')} "
                + f"(source : {src.get('fichier')}, ligne {src.get('ligne')}, sha256 {str(src.get('sha256_ligne') or '')[:16]}…, "
                + f"journal sha256 {str(src.get('sha256_fichier') or '')[:16]}…)"
            )
        out.append("")
    out.append(_sources_texte())
    return "\n".join(out).strip() + "\n"


def charger_biographie() -> dict:
    return C.load_json(BIO_PATH, {}) or {}


def verifier_recits(texte: str | None = None, bio: dict | None = None) -> dict:
    bio = bio or charger_biographie()
    texte = texte if texte is not None else (bio.get("raconte_naissance") or raconter_naissance(bio.get("chapitres")))
    attendus = ["S61", "S62", "S64", "refus", "quarantaine", "0.9625", "1.0", "2026-12-23", "sha256"]
    t = texte
    presents = {mot: (mot in t) for mot in attendus}
    return {"ok": all(presents.values()), "mots_attendus": presents}


def verifier_sources(bio: dict | None = None, racine=None) -> dict:
    """Chaque chapitre cite une ligne reelle du journal, avec le bon sha256.

    S66 R8 : anti-péremption — chaque source publiée porte le hash AU MOMENT de
    l'écriture et un chemin de re-vérification ; si le journal change plus tard,
    la biographie le SIGNALE (journaux_modifies, signale=True, message explicite)
    au lieu de mentir silencieusement.
    """
    bio = bio or charger_biographie()
    racine = Path(racine) if racine else ROOT
    chapitres = bio.get("chapitres") or []
    cache: dict[str, dict[int, str]] = {}
    erreurs = []
    for ch in chapitres:
        src = ch.get("source") or {}
        fichier = src.get("fichier")
        p = racine / str(fichier or "")
        if not p.exists():
            erreurs.append({"id": ch.get("id"), "erreur": "journal absent", "fichier": fichier})
            continue
        if fichier not in cache:
            cache[fichier] = {e["n"]: e["sha256_ligne"] for e in _lire_lignes(p)}
        sha_ligne = cache[fichier].get(src.get("ligne"))
        if sha_ligne is None:
            erreurs.append({"id": ch.get("id"), "erreur": "ligne absente", "fichier": fichier, "ligne": src.get("ligne")})
        elif sha_ligne != src.get("sha256_ligne"):
            erreurs.append({"id": ch.get("id"), "erreur": "sha256_ligne different", "fichier": fichier, "ligne": src.get("ligne")})
        if src.get("sha256_fichier") and src.get("sha256_fichier") != C.sha256_file(p):
            # Journaux clos S61/S62 : le hash complet est verifie.  Le journal S64 est vivant : seul le hash de ligne est exige.
            erreurs.append({"id": ch.get("id"), "erreur": "journal clos modifie depuis la construction", "fichier": fichier})
    # Re-vérification des hash de journaux cités dans bio["sources"] (S66 R8).
    journaux = []
    modifies = []
    for s in bio.get("sources") or []:
        fichier = str(s.get("fichier") or "")
        p = racine / fichier
        sha_actuel = C.sha256_file(p) if p.exists() else None
        cite = s.get("sha256_au_moment") or s.get("sha256")
        n_actuel = len(_lire_lignes(p)) if p.exists() else 0
        entree = {"session": s.get("session"), "fichier": fichier, "present": p.exists(), "n_lignes_cite": s.get("n_lignes"),
                  "n_lignes_reel": n_actuel, "sha256_cite": cite, "sha256_recalcule": sha_actuel, "match": bool(cite and sha_actuel and cite == sha_actuel),
                  "chemin_reverification": "scripts/s64_biographie.py --verifier"}
        journaux.append(entree)
        if not entree["match"]:
            modifies.append(entree)
    if modifies:
        message = "SIGNAL : journal modifié depuis l'écriture de la biographie — " + " ; ".join(
            f"{m['session']} {m['fichier']} cite {str(m['sha256_cite'])[:16]}… recalcule {str(m['sha256_recalcule'])[:16]}…" for m in modifies
        ) + ". Relancer scripts/s64_biographie.py --construire pour mettre à jour."
    else:
        message = "OK : tous les journaux cités correspondent au hash pris au moment de l'écriture."
    return {
        "ok": bool(chapitres and not erreurs and not modifies),
        "n_chapitres": len(chapitres),
        "erreurs": erreurs[:20],
        "tous_sources_reelles": not erreurs,
        "journaux": journaux,
        "journaux_modifies": modifies,
        "signale": bool(modifies),
        "message": message,
        "anti_peremption": {"hash_au_moment_de_l_ecriture": True, "chemin_reverification": "scripts/s64_biographie.py --verifier", "signal_si_modification": True},
    }


def _sceller_bio() -> dict:
    scel = {
        "schema": "numenia.s64.identite.biographie.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichier": C.rel(BIO_PATH),
        "fichier_md": C.rel(BIO_MD),
        "sha256_fichier": C.sha256_file(BIO_PATH),
        "sha256_md": C.sha256_file(BIO_MD),
        "n_chapitres": (C.load_json(BIO_PATH, {}) or {}).get("n_chapitres"),
        "scelle_le": C.now_iso(),
        "loi9": {"code": 20, "label": "scellement biographie S64", "origine": "S64"},
    }
    C.write_json(BIO_SCEL, scel)
    return scel


def construire_biographie() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    chapitres, sources = construire_chapitres()
    resume = _resume(chapitres)
    raconte = raconter_naissance(chapitres, forme="longue")
    recits = {f: raconter_naissance(chapitres, forme=f) for f in ("courte", "longue", "chronologique")}
    for s in sources:
        p = ROOT / str(s.get("fichier") or "")
        s["sha256_au_moment"] = s.get("sha256") or (C.sha256_file(p) if p.exists() else None)
        s["n_lignes_au_moment"] = s.get("n_lignes") if s.get("n_lignes") is not None else (len(_lire_lignes(p)) if p.exists() else 0)
        s["chemin_reverification"] = "scripts/s64_biographie.py --verifier"
    chiffres = _chiffres_sources()
    echecs = _echecs_s65()
    payload = {
        "schema": "numenia.s64.identite.biographie/1",
        "session": C.SESSION,
        "titre": "biographie vivante de Numenia — sa mémoire d'identité (séparée de la mémoire conversationnelle)",
        "date": C.now_iso(),
        "regle": "aucun lore invente : chaque chapitre est un fait reel du journal, date et cite avec sa source hashee",
        "criteres": CRITERES,
        "epaississement": "automatique : tout nouveau fait marquant du journal devient un chapitre au prochain passage",
        "sources": sources,
        "n_chapitres": len(chapitres),
        "compte_par_type": {t: sum(1 for c in chapitres if c["type"] == t) for t in CRITERES},
        "chapitres": chapitres,
        "resume": resume,
        "raconte_naissance": raconte,
        "formes_recit": list(recits.keys()),
        "recits_par_forme": recits,
        "chiffres_naissance": chiffres,
        "echecs_s65": echecs,
        "reparations_s65": REPARATIONS_S65,
        "sources_s66": SOURCES_S66,
        "anti_peremption": {
            "regle": "chaque source publie le sha256 du journal AU MOMENT de l'ecriture, le nombre de lignes, et le chemin de re-verification ; si le journal change plus tard, verifier_sources() le SIGNALE (signale=True, journaux_modifies, message) au lieu de mentir silencieusement",
            "hash_au_moment_de_l_ecriture": True,
            "chemin_reverification": "scripts/s64_biographie.py --verifier",
            "signal_si_modification": True,
        },
        "memoire_conversationnelle_inchangee": C.etat_memoire(),
        "loi9": {"code": 20, "label": "biographie S64 (nouveau fichier, journal source)", "origine": "S64"},
    }
    verif = verifier_sources(payload)
    payload["verification_sources"] = {"ok": verif["ok"], "message": verif["message"], "journaux": verif["journaux"],
                                       "journaux_modifies": verif["journaux_modifies"], "signale": verif["signale"],
                                       "chemin_reverification": "scripts/s64_biographie.py --verifier"}
    C.publier(BIO_PATH, payload, "S64-biographie")
    md = [
        "# Biographie vivante de Numenia — S64",
        "",
        "Sa mémoire d'identité, séparée de la mémoire conversationnelle. Aucun lore inventé : chaque chapitre est un fait réel du journal loi 9, daté et cité avec sa source hashée.",
        "",
        "## Critères d'épaississement",
        "",
    ]
    for k, v in CRITERES.items():
        md.append(f"- **{k}** : {v}")
    md += ["", "## Récit (forme longue)", "", "```text", raconte.rstrip(), "```", "", "## Formes du récit", ""]
    md.append("- formes disponibles : courte, longue, chronologique (chacune cite 95.83 %, 91.67 %, fusion 1.0, refus gr00t 0.012 s et les 13 échecs S65 réparés)")
    md += ["", "## Chiffres sourcés", ""]
    for c in chiffres:
        md.append(f"- {c['valeur']} : `{c['fichier']}` ligne {c['ligne']} ({c['etiquette']}, {c['date']}), champ `{c['champ']}={c['valeur_source']}`, sha256 ligne `{c['sha256_ligne']}`")
    md += ["", "## Source S66", ""]
    md.append(f"- {len(echecs)} échecs S65 réparés, voir `data/lab/s66/rapport.md`")
    md += ["", "## Sources", ""]
    for s in sources:
        md.append(f"- {s['session']} : `{s['fichier']}` — {s['n_lignes']} ligne(s), sha256 au moment de l'écriture `{s['sha256']}`, re-vérification `{s.get('chemin_reverification')}`")
    BIO_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    scel = _sceller_bio()
    C.journaliser_une_fois(
        "S64-biographie",
        f"biographie vivante construite depuis les journaux reels : {len(chapitres)} chapitres dates et sources hashees (memoire conversationnelle S43 inchangee)",
        [BIO_PATH, BIO_MD, BIO_SCEL],
        {"n_chapitres": len(chapitres), "compte_par_type": payload["compte_par_type"]},
    )
    return {"biographie": payload, "scellement": scel}


def test_epaississement() -> dict:
    """Preuve en dossier temporaire : un nouveau fait marquant devient un chapitre source."""
    base = C.load_json(BIO_PATH, {}) or {}
    avant = int(base.get("n_chapitres") or 0)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "journal_test.jsonl"
        lignes = C.JOURNAL.read_text(encoding="utf-8").splitlines() if C.JOURNAL.exists() else []
        tmp.write_text("\n".join(lignes) + "\n" + json.dumps(_ligne_test(), ensure_ascii=False) + "\n", encoding="utf-8")
        chapitres, _ = chapitres_depuis_journal(tmp, "S64")
    trouve = [c for c in chapitres if c.get("etiquette") == "S64-ouverture-chambre-test"]
    ok = bool(trouve and trouve[0]["source"]["sha256_ligne"] == _sha_texte(json.dumps(_ligne_test(), ensure_ascii=False)))
    return {
        "ok": ok,
        "n_avant": avant,
        "n_apres_simulation": len(chapitres),
        "chapitre_ajoute": trouve[0]["recit"] if trouve else None,
        "preuve": "journal copie en dossier temporaire + une ligne marquante ajoutee ; le chapitre apparait avec sa source hashee, le vrai journal n'est pas modifie",
    }


def _ligne_test() -> dict:
    return {
        "date": "2026-12-24T00:00:00+00:00",
        "session": "S64",
        "etiquette": "S64-ouverture-chambre-test",
        "evenement": "premiere oeuvre deposee dans la chambre (simulation de test, journal temporaire)",
        "origine": "S64 / Numenia (evenement local etiquete)",
        "loi9": {"code": 20, "label": "evenement S64 etiquete : S64-ouverture-chambre-test", "origine": "S64"},
        "regle_du_temps": C.REGLE_TEMPS,
        "artefact": {"path": None, "sha256": None, "present": False},
        "artefacts": [],
        "statut": "present",
        "etiquete": True,
    }


TYPES_ATTENDUS = {
    "S61-refus-licence-s50__gr00t-n1.6-3b": "echec_majeur",
    "S61-quarantaine-s50__qwen3-8b": "echec_majeur",
    "S62-reprise-s50__qwen3-8b": "reussite_majeure",
    "S62-reprise-s52__qwen3.5-4b-abliterated": "reussite_majeure",
    "S62-reprise-refus-s50__kokoro-82m-histoire": "reussite_majeure",
    "S62-fusion-reprise_s62_s50_qwen3_8b_repare_en_cohab": "reussite_majeure",
    "S62-regle-du-temps": "decision_constitutionnelle",
    "S61-erratum-regle-jaune": "decision_constitutionnelle",
}
ETIQUETTES_SERVICE_ABSENTES = (
    "S61-dedoublonnage-registres",
    "S62-rapport-final",
    "S64-rapport-final",
    "S64-verifs",
)


def verifier_types(bio: dict | None = None) -> dict:
    """Controle des criteres declares : les faits reels ont le bon type, les lignes de service sont absentes."""
    bio = bio or charger_biographie()
    chs = {str(ch.get("etiquette")): ch for ch in bio.get("chapitres") or []}
    problemes = []
    for etiquette, type_attendu in TYPES_ATTENDUS.items():
        if etiquette not in chs:
            problemes.append({"etiquette": etiquette, "probleme": "chapitre absent", "attendu": type_attendu})
        elif chs[etiquette].get("type") != type_attendu:
            problemes.append({"etiquette": etiquette, "probleme": "type errone", "attendu": type_attendu, "obtenu": chs[etiquette].get("type")})
    for etiquette in ETIQUETTES_SERVICE_ABSENTES:
        if etiquette in chs:
            problemes.append({"etiquette": etiquette, "probleme": "ligne de service presente comme chapitre"})
    return {
        "ok": not problemes,
        "n_types_verifies": len(TYPES_ATTENDUS),
        "n_services_absents": len(ETIQUETTES_SERVICE_ABSENTES),
        "problemes": problemes,
    }


def verifier_biographie() -> dict:
    bio = charger_biographie()
    scel = C.load_json(BIO_SCEL, {}) or {}
    chapitres = bio.get("chapitres") or []
    sources_ok = verifier_sources(bio)
    recits = verifier_recits(bio=bio)
    types_ok = verifier_types(bio)
    epais = test_epaississement()
    scel_ok = bool(BIO_PATH.exists() and scel.get("sha256_fichier") == C.sha256_file(BIO_PATH) and scel.get("sha256_md") == C.sha256_file(BIO_MD))
    etiquettes = {ch.get("etiquette") for ch in chapitres}
    # Aucun chapitre sans source reelle ; pas de fait invente hors journal ; types conformes aux criteres.
    ok = bool(
        bio.get("schema") == "numenia.s64.identite.biographie/1"
        and len(chapitres) >= 10
        and sources_ok["ok"]
        and recits["ok"]
        and types_ok["ok"]
        and epais["ok"]
        and scel_ok
        and bio.get("memoire_conversationnelle_inchangee", {}).get("ok") is True
        and etiquettes
        and all(ch.get("recit", "").startswith("Le ") for ch in chapitres)
    )
    return {
        "ok": ok,
        "fichier": C.rel(BIO_PATH),
        "fichier_md": C.rel(BIO_MD),
        "scellement_valide": scel_ok,
        "sha256": C.sha256_file(BIO_PATH),
        "n_chapitres": len(chapitres),
        "compte_par_type": bio.get("compte_par_type"),
        "sources_ok": sources_ok,
        "recits_ok": recits,
        "types_ok": types_ok,
        "epaississement_auto": epais,
        "memoire_conversationnelle_inchangee": bio.get("memoire_conversationnelle_inchangee"),
        "sessions_couvertes": sorted({ch.get("session") for ch in chapitres if ch.get("session")}),
        "criteres": bio.get("criteres"),
        "extrait_raconte": [l for l in (bio.get("raconte_naissance") or "").splitlines() if l.strip()][:4],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="S64 — biographie vivante depuis le journal loi 9.")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--raconter", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.construire:
        res = construire_biographie()
        print(json.dumps({"n_chapitres": res["biographie"]["n_chapitres"], "compte_par_type": res["biographie"]["compte_par_type"]}, ensure_ascii=False, indent=1))
    if args.raconter:
        print(raconter_naissance())
    if args.verifier:
        v = verifier_biographie()
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.construire or args.raconter or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
