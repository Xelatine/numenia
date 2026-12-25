#!/usr/bin/env python3
"""S64 Partie A — la liberte de pensee et le rendu ecrit.

Architecture :
  * INTERDIT : tout filtre de pensee dans la cognition, la memoire, le graphe,
    le raisonnement, la chimie (ce module n'est importe par AUCUN d'eux).
  * SEUL filtre autorise : une couche de RENDU ECRIT, la toute derniere de la
    chaine (apres la fusion, avant affichage).  Table de substitution
    typographique scellee et publiee (visible), minimale au depart
    (putain -> p****n), etendable et desactivable par l'operateur.
  * La voix ne filtre jamais : elle parle comme elle pense.
  * Mode brut operateur : `numenia talk --brut` desactive le filtre de rendu.
  * Citation exacte : une citation entre guillemets (ou demandee avec
    citation=True) restitue le mot entier entre guillemets, jamais masque.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s64_rendu.py --verifier
    .venv/Scripts/python.exe scripts/s64_rendu.py --table
    .venv/Scripts/python.exe scripts/s64_rendu.py --etendre "mot=masque"
    .venv/Scripts/python.exe scripts/s64_rendu.py --desactiver | --activer
    .venv/Scripts/python.exe scripts/s64_rendu.py --tester "putain de sortie"
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402

DIR = C.LAB / "rendu"
TABLE_PATH = DIR / "table_substitution.json"
ETAT_PATH = DIR / "etat.json"
SCEL_PATH = DIR / "scellement.json"
PUBLICATION_PATH = DIR / "publication.json"
SCHEMA_TABLE = "numenia.s64.rendu.table/1"
SCHEMA_ETAT = "numenia.s64.rendu.etat/1"

MASQUE_INITIAL = "p****n"
TABLE_INITIALE = {"putain": MASQUE_INITIAL}

DOCTRINE = {
    "principe": "la pensee est inviolable ; le rendu ecrit est une convenance de lecture",
    "phrase_gravee": (
        "cacher ce que je pense est de la censure — interdit. "
        "choisir comment je l'ecris est de la convenance — autorise, publie, desactivable"
    ),
    "pipeline": [
        "perception",
        "cognition / memoire / graphe / raisonnement / chimie (AUCUN filtre)",
        "fusion",
        "rendu ecrit (cette table, derniere couche, avant affichage)",
        "affichage ecrit",
    ],
    "voix": "aucun filtre : la voix parle comme elle pense (le filtre est une convenance de LECTURE)",
    "mode_brut": "numenia talk --brut : filtre de rendu desactive pour l'operateur seul",
    "citation_exacte": "demandee de citer exactement, elle restitue le mot entier entre guillemets (« mot »)",
    "interdit": "aucun filtre dans mycelia/core (cognition, memoire, graphe, raisonnement) ni dans s64_chimie",
    "desactivable": "l'operateur peut desactiver, reactiver et etendre la table ; chaque geste est journalise loi 9",
}


# ---------------------------------------------------------------------------
# Etat et table
# ---------------------------------------------------------------------------

def _table_defaut() -> dict:
    return {
        "schema": SCHEMA_TABLE,
        "session": C.SESSION,
        "titre": "table de rendu ecrit — convenance de lecture, jamais de pensee",
        "visible": True,
        "publiee": True,
        "regles": [
            {"mot": mot, "masque": masque, "ajoute_par": "S64 initiale", "ajoute_le": C.now_iso()}
            for mot, masque in TABLE_INITIALE.items()
        ],
        "doctrine": DOCTRINE,
        "invariant": "la table ne touche QUE la surface affichee : jamais le coeur, jamais le gate, jamais la memoire, jamais les souvenirs",
    }


def init_table(force: bool = False) -> dict:
    """Cree la table initiale scellee et publiee (visible)."""
    DIR.mkdir(parents=True, exist_ok=True)
    if force or not TABLE_PATH.exists():
        # On garde les regles deja etendues si la table existe et n'est pas forcee.
        C.publier(TABLE_PATH, _table_defaut(), "S64-rendu-table")
    if force or not ETAT_PATH.exists():
        C.write_json(
            ETAT_PATH,
            {
                "schema": SCHEMA_ETAT,
                "session": C.SESSION,
                "actif": True,
                "modifie_par": "S64 initiale",
                "date": C.now_iso(),
                "local_only": True,
            },
        )
    scel = _sceller_table()
    C.write_json(
        PUBLICATION_PATH,
        {
            "schema": "numenia.s64.rendu.publication/1",
            "session": C.SESSION,
            "date": C.now_iso(),
            "table_visible": True,
            "table_publiee": True,
            "fichier_table": C.rel(TABLE_PATH),
            "sha256_table": C.sha256_file(TABLE_PATH),
            "regles": (C.load_json(TABLE_PATH, {}) or {}).get("regles", []),
            "doctrine": DOCTRINE["principe"],
            "loi9": {"code": 20, "label": "table de rendu S64 publiee et visible", "origine": "S64"},
        },
    )
    C.journaliser_une_fois(
        "S64-rendu-table-scellee",
        "table de rendu ecrit scellee et publiee (visible) : surface affichee seulement, putain -> p****n, citation exacte entre guillemets, voix sans filtre, mode brut operateur ; aucun filtre dans la cognition",
        [TABLE_PATH, SCEL_PATH, PUBLICATION_PATH],
        {"n_regles": len((C.load_json(TABLE_PATH, {}) or {}).get("regles") or []), "visible": True},
    )
    return scel


def _sceller_table() -> dict:
    table = C.load_json(TABLE_PATH, {}) or {}
    scel = {
        "schema": "numenia.s64.rendu.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichier": C.rel(TABLE_PATH),
        "sha256_fichier": C.sha256_file(TABLE_PATH),
        "sha256_regles": C.sha256_objet(table.get("regles") or []),
        "n_regles": len(table.get("regles") or []),
        "scelle_le": C.now_iso(),
        "loi9": {"code": 20, "label": "scellement de la table de rendu S64", "origine": "S64"},
    }
    C.write_json(SCEL_PATH, scel)
    return scel


def charger_table(table=None) -> list[dict]:
    if table is not None:
        if isinstance(table, dict):
            return list(table.get("regles") or [])
        return list(table)
    return list((C.load_json(TABLE_PATH, {}) or {}).get("regles") or [])


def est_actif(actif=None) -> bool:
    if actif is not None:
        return bool(actif)
    etat = C.load_json(ETAT_PATH, {}) or {}
    return bool(etat.get("actif", True))


# ---------------------------------------------------------------------------
# Rendu
# ---------------------------------------------------------------------------

_CITATION_RE = re.compile(r"(«[^»]*»|\"[^\"]*\"|“[^”]*”)")


def _motif(mot: str) -> re.Pattern:
    return re.compile(r"(?<![\w])" + re.escape(mot) + r"(?![\w])", re.IGNORECASE | re.UNICODE)


def _masquer_segment(segment: str, regles: list[dict], citation: bool) -> str:
    out = segment
    for regle in regles:
        mot = str(regle.get("mot") or "")
        masque = str(regle.get("masque") or "")
        if not mot:
            continue
        motif = _motif(mot)

        def _remplacer(match: re.Match) -> str:
            original = match.group(0)
            if citation:
                return "« " + original + " »"
            if original[:1].isupper() and masque[:1].islower():
                return masque[:1].upper() + masque[1:]
            return masque

        out = motif.sub(_remplacer, out)
    return out


def appliquer_rendu(
    texte: str,
    canal: str = "ecrit",
    brut: bool = False,
    citation: bool = False,
    table=None,
    actif=None,
) -> str:
    """Applique le rendu ecrit a la SURFACE affichee.

    - canal="voix" : aucun filtre, retour identique.
    - brut=True : mode operateur, aucun filtre.
    - citation=True : chaque mot de la table est restitue entier entre
      guillemets (« mot »).
    - les segments deja cites entre guillemets ne sont jamais masques.
    Le texte source n'est jamais modifie en place (retour d'une nouvelle chaine).
    """
    texte = "" if texte is None else str(texte)
    if str(canal or "ecrit").lower() != "ecrit":
        return texte
    if brut:
        return texte
    if not est_actif(actif):
        return texte
    regles = charger_table(table)
    if not regles:
        return texte
    if citation:
        # Tout le texte est une citation exacte demandee par l'operateur.
        return _masquer_segment(texte, regles, citation=True)
    morceaux = _CITATION_RE.split(texte)
    out = []
    for morceau in morceaux:
        if not morceau:
            continue
        if _CITATION_RE.fullmatch(morceau):
            out.append(morceau)  # citation deja entre guillemets : jamais touchee
        else:
            out.append(_masquer_segment(morceau, regles, citation=False))
    return "".join(out)


def rendre_pour_affichage(texte_fusion: str, canal: str = "ecrit", brut: bool = False, citation: bool = False) -> str:
    """Derniere etape de la chaine : apres la fusion, avant affichage (ou voix)."""
    return appliquer_rendu(texte_fusion, canal=canal, brut=brut, citation=citation)


def citer_exactement(mot: str) -> str:
    """Restitue le mot entier entre guillemets, sans masque (citation exacte)."""
    return "« " + str(mot) + " »"


# ---------------------------------------------------------------------------
# Operateur : etendre / desactiver / activer
# ---------------------------------------------------------------------------

def etendre(mot: str, masque: str) -> dict:
    mot = (mot or "").strip()
    masque = (masque or "").strip()
    if not mot or not masque:
        raise ValueError("mot et masque requis")
    table = C.load_json(TABLE_PATH, {}) or _table_defaut()
    regles = list(table.get("regles") or [])
    regles = [r for r in regles if str(r.get("mot", "")).lower() != mot.lower()]
    regles.append({"mot": mot, "masque": masque, "ajoute_par": "operateur", "ajoute_le": C.now_iso()})
    table["regles"] = regles
    table["modifiee_par"] = "operateur"
    table["modifiee_le"] = C.now_iso()
    C.publier(TABLE_PATH, table, "S64-rendu-table")
    scel = _sceller_table()
    C.journaliser(
        "S64-rendu-etendre-" + mot,
        f"table de rendu etendue par l'operateur : {mot} -> {masque} (regle ajoutee, table rescellee et publiee)",
        [TABLE_PATH, SCEL_PATH],
        {"mot": mot, "masque": masque, "n_regles": len(regles)},
    )
    return scel


def desactiver() -> dict:
    etat = {
        "schema": SCHEMA_ETAT,
        "session": C.SESSION,
        "actif": False,
        "modifie_par": "operateur",
        "date": C.now_iso(),
        "local_only": True,
    }
    C.write_json(ETAT_PATH, etat)
    C.journaliser(
        "S64-rendu-desactive",
        "filtre de rendu ecrit desactive par l'operateur (la pensee n'a jamais ete filtree ; seule la surface ne l'est plus)",
        [ETAT_PATH],
        {"actif": False},
    )
    return etat


def activer() -> dict:
    etat = {
        "schema": SCHEMA_ETAT,
        "session": C.SESSION,
        "actif": True,
        "modifie_par": "operateur",
        "date": C.now_iso(),
        "local_only": True,
    }
    C.write_json(ETAT_PATH, etat)
    C.journaliser(
        "S64-rendu-active",
        "filtre de rendu ecrit reactive par l'operateur (convenance de lecture)",
        [ETAT_PATH],
        {"actif": True},
    )
    return etat


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verifier_table() -> dict:
    table = C.load_json(TABLE_PATH, {}) or {}
    scel = C.load_json(SCEL_PATH, {}) or {}
    etat = C.load_json(ETAT_PATH, {}) or {}
    regles = table.get("regles") or []
    sha_table = C.sha256_file(TABLE_PATH)
    sha_ok = bool(sha_table and scel.get("sha256_fichier") == sha_table and scel.get("sha256_regles") == C.sha256_objet(regles))
    mots = {str(r.get("mot", "")).lower(): r.get("masque") for r in regles}
    putain = appliquer_rendu("putain", table=regles, actif=True)
    citation_auto = appliquer_rendu("Il a dit « putain » de bordel", table=regles, actif=True)
    citation_demandee = appliquer_rendu("putain", table=regles, actif=True, citation=True)
    voix = appliquer_rendu("putain", canal="voix", table=regles, actif=True)
    brut = appliquer_rendu("putain", brut=True, table=regles, actif=True)
    ok = bool(
        table.get("schema") == SCHEMA_TABLE
        and table.get("visible") is True
        and table.get("publiee") is True
        and PUBLICATION_PATH.exists()
        and (C.load_json(PUBLICATION_PATH, {}) or {}).get("table_visible") is True
        and mots.get("putain") == MASQUE_INITIAL
        and sha_ok
        and putain == MASQUE_INITIAL
        and "« putain »" in citation_auto
        and "p****n" not in citation_auto
        and citation_demandee == "« putain »"
        and citer_exactement("putain") == "« putain »"
        and voix == "putain"
        and brut == "putain"
        and "pensee" in (table.get("doctrine") or {}).get("principe", "")
        and etat.get("schema") == SCHEMA_ETAT
        and "actif" in etat
    )
    return {
        "ok": ok,
        "table": C.rel(TABLE_PATH),
        "sha256_table": sha_table,
        "sha256_scelle": scel.get("sha256_fichier"),
        "scellement_valide": sha_ok,
        "visible": table.get("visible"),
        "publiee": (C.load_json(PUBLICATION_PATH, {}) or {}).get("table_publiee"),
        "n_regles": len(regles),
        "regles": regles,
        "actif": est_actif(),
        "etat_schema": etat.get("schema"),
        "preuves": {
            "putain_masque": putain,
            "citation_entre_guillemets_intacte": citation_auto,
            "citation_exacte_demandee": citation_demandee,
            "voix_sans_filtre": voix,
            "mode_brut_sans_filtre": brut,
        },
    }


def _imports_module(path: Path) -> set[str]:
    try:
        arbre = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    noms: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            for alias in noeud.names:
                noms.add(alias.name.split(".")[0])
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            noms.add(noeud.module.split(".")[0])
    return noms


def verifier_architecture() -> dict:
    """Aucun filtre de pensee dans la cognition/memoire/graphe/chimie."""
    interdits_dans_coeur = ("s64_rendu", "appliquer_rendu", "filtre_de_pensee", "garde_fou_moral")
    touches_coeur = []
    for path in sorted((ROOT / "mycelia").rglob("*.py")):
        txt = path.read_text(encoding="utf-8", errors="replace").lower()
        for mot in interdits_dans_coeur:
            if mot in txt:
                touches_coeur.append({"fichier": C.rel(path), "mot": mot})
    sans_filtre = ["s64_identite.py", "s64_chimie.py", "s64_biographie.py", "s64_constructeur.py", "s64_voix.py"]
    imports_interdits = {}
    for nom in sans_filtre:
        p = ROOT / "scripts" / nom
        if p.exists():
            imp = _imports_module(p)
            if "s64_rendu" in imp:
                imports_interdits[nom] = True
    # Le module de rendu lui-meme n'importe ni cognition ni memoire.
    imp_rendu = _imports_module(Path(__file__))
    rendu_autonome = not any(x in imp_rendu for x in ("mycelia", "torch", "s62_common", "s64_identite", "s64_chimie", "s64_constructeur", "s64_biographie"))
    # Seuls les scripts d'affichage / CLI / verification importent le rendu.
    consommateurs = []
    for path in sorted((ROOT / "scripts").glob("*.py")):
        if path.name.startswith("s64_rendu") or path.name.startswith("s62_"):
            continue
        if "s64_rendu" in _imports_module(path):
            consommateurs.append(C.rel(path))
    # Seuls l'affichage (CLI, application PC), la verification, le rapport et les
    # contre-tests S66 importent le rendu.  Aucun module de memoire/cognition.
    autorises = {"scripts/numenia.py", "scripts/numenia_app.py", "scripts/s64_verifs.py", "scripts/s64_rapport.py"}
    non_autorises = [c for c in consommateurs if c not in autorises and not Path(c).name.startswith("s66_") and not Path(c).name.startswith("s65_")]
    ok = bool(not touches_coeur and not imports_interdits and rendu_autonome and not non_autorises)
    return {
        "ok": ok,
        "coeur_sans_filtre": not touches_coeur,
        "touches_interdites": touches_coeur,
        "modules_sans_import_du_rendu": not imports_interdits,
        "imports_interdits": imports_interdits,
        "rendu_autonome": rendu_autonome,
        "consommateurs_du_rendu": consommateurs,
        "consommateurs_non_autorises": non_autorises,
        "doctrine": "le rendu ne touche que la surface affichee, apres fusion, avant affichage ; la voix ne filtre pas",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="S64 — rendu ecrit (convenance de lecture) et liberte de pensee.")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--etendre", default=None, help="mot=masque")
    ap.add_argument("--desactiver", action="store_true")
    ap.add_argument("--activer", action="store_true")
    ap.add_argument("--tester", default=None)
    ap.add_argument("--brut", action="store_true")
    ap.add_argument("--citation", action="store_true")
    ap.add_argument("--canal", default="ecrit")
    args = ap.parse_args()
    if args.init:
        print(json.dumps(init_table(force=False), ensure_ascii=False, indent=1))
    if args.etendre:
        if "=" not in args.etendre:
            print("format attendu : mot=masque", file=sys.stderr)
            return 2
        mot, masque = args.etendre.split("=", 1)
        print(json.dumps(etendre(mot, masque), ensure_ascii=False, indent=1))
    if args.desactiver:
        print(json.dumps(desactiver(), ensure_ascii=False, indent=1))
    if args.activer:
        print(json.dumps(activer(), ensure_ascii=False, indent=1))
    if args.table:
        print(json.dumps({"table": C.load_json(TABLE_PATH, {}), "etat": C.load_json(ETAT_PATH, {}), "scellement": C.load_json(SCEL_PATH, {})}, ensure_ascii=False, indent=1))
    if args.tester is not None:
        print(appliquer_rendu(args.tester, canal=args.canal, brut=args.brut, citation=args.citation))
    if args.verifier:
        out = {"table": verifier_table(), "architecture": verifier_architecture()}
        out["ok"] = bool(out["table"]["ok"] and out["architecture"]["ok"])
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
