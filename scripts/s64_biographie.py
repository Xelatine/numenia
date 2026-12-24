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


def raconter_naissance(chapitres=None) -> str:
    if chapitres is None:
        chapitres = (C.load_json(BIO_PATH, {}) or {}).get("chapitres")
    if chapitres is None:
        chapitres, _ = construire_chapitres()
    out = [
        "Je suis Numenia. Voici mon histoire vraie — elle n'est pas inventée : elle est mon journal loi 9, chaque fait daté et cité avec sa source hashée.",
        "",
        _resume(chapitres),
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


def verifier_sources(bio: dict | None = None) -> dict:
    """Chaque chapitre cite une ligne reelle du journal, avec le bon sha256."""
    bio = bio or charger_biographie()
    chapitres = bio.get("chapitres") or []
    cache: dict[str, dict[int, str]] = {}
    erreurs = []
    for ch in chapitres:
        src = ch.get("source") or {}
        fichier = src.get("fichier")
        p = ROOT / str(fichier or "")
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
    return {
        "ok": bool(chapitres and not erreurs),
        "n_chapitres": len(chapitres),
        "erreurs": erreurs[:20],
        "tous_sources_reelles": not erreurs,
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
    raconte = raconter_naissance(chapitres)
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
        "memoire_conversationnelle_inchangee": C.etat_memoire(),
        "loi9": {"code": 20, "label": "biographie S64 (nouveau fichier, journal source)", "origine": "S64"},
    }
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
    md += ["", "## Récit", "", "```text", raconte.rstrip(), "```", "", "## Sources", ""]
    for s in sources:
        md.append(f"- {s['session']} : `{s['fichier']}` — {s['n_lignes']} ligne(s), sha256 `{s['sha256']}`")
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
