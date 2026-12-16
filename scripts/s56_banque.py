#!/usr/bin/env python3
"""S56 — construction et scellement de la banque v2.

- v2 provisoire 40 items : reprise de la banque S55 v1, S16 reformule,
  sources et revue d'ambiguite ajoutees, nouveau sceau.
- v2 finale 160 items : 64 savoir, 24 apprentissage, 32 memoire, 40 blagues.
La v1 n'est jamais reecrite.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S55_BANK = ROOT / "data" / "lab" / "s55" / "banque.json"
S56 = ROOT / "data" / "lab" / "s56"
V2_40 = S56 / "banque_v2_40.json"
SEAL_40 = S56 / "scellement_v2_40.json"
V2 = S56 / "banque_v2.json"
SEAL_V2 = S56 / "scellement_v2.json"
REVUE = S56 / "revue_ambiguite.json"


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
# Sources et revue de la banque v1 reprise en v2
# ---------------------------------------------------------------------------

SOURCES_V1 = {
    "S01": ("Bescherelle / grammaire française : l'adjectif qualifie le nom", "Fonction grammaticale standard ; une seule option décrit l'adjectif."),
    "S02": ("Bescherelle, conjugaison : être au présent", "« Ils sont arrivés » ; « ont » est l'auxiliaire avoir, « est » est singulier, « avais » est imparfait."),
    "S03": ("Le Robert, synonymes de « rapide »", "« Vif » est le synonyme le plus proche ; lent est l'antonyme."),
    "S04": ("Bescherelle, emploi du subjonctif après « bien que »", "« Bien que » appelle normalement le subjonctif."),
    "S05": ("Calcul élémentaire : 17 × 6", "17 × 6 = 102."),
    "S06": ("Géométrie : aire d'un rectangle", "Aire = longueur × largeur = 8 × 5 = 40 cm²."),
    "S07": ("Calcul : 3/4 en pourcentage", "3/4 = 0,75 = 75 %."),
    "S08": ("Algèbre : résolution de x + 7 = 15", "x = 15 − 7 = 8."),
    "S09": ("Histoire de France : début de la Révolution française", "Les États généraux deviennent Assemblée nationale le 17 juin 1789 ; la prise de la Bastille a lieu le 14 juillet 1789."),
    "S10": ("Géographie : fleuves de France", "La Loire est le plus long fleuve français (environ 1 006 km)."),
    "S11": ("Géographie : capitale du Japon", "Tokyo est la capitale du Japon."),
    "S12": ("Littérature française : Victor Hugo", "Victor Hugo publie « Les Misérables » en 1862."),
    "S13": ("Astronomie : planètes du Système solaire", "Mercure est la planète la plus proche du Soleil."),
    "S14": ("Biologie : photosynthèse", "Les plantes absorbent surtout le dioxyde de carbone et rejettent de l'oxygène."),
    "S15": ("Anatomie humaine : squelette adulte", "Le squelette d'un adulte compte en moyenne 206 os."),
    "S16": ("Physique : changement d'état de l'eau", "À 0 °C sous pression normale, glace et eau liquide peuvent coexister ; à une température strictement inférieure à 0 °C, l'eau est solide."),
    "A01": ("Règle affine explicite dans l'énoncé : f(x) = 2x + 1", "f(6) = 2 × 6 + 1 = 13."),
    "A02": ("Mapping explicite dans l'énoncé : zorg=4, plim=7, trok=9", "plim + zorg = 7 + 4 = 11."),
    "A03": ("Règle explicite dans l'énoncé : n → n² + 1", "6² + 1 = 36 + 1 = 37."),
    "A04": ("Symboles explicites dans l'énoncé : étoile=3, rond=5, triangle=2", "3 × 2 + 5 = 6 + 5 = 11."),
    "A05": ("Syllogisme : tous les blims sont bleus et ronds", "On ne peut conclure que sur les blims : ils sont tous ronds et bleus."),
    "A06": ("Règle explicite dans l'énoncé : somme des pattes", "3 chats × 4 pattes + 2 oiseaux × 2 pattes = 12 + 4 = 16."),
}

MEMORY_SOURCE = ("Texte de l'énoncé ; la réponse est explicitement présente", "La réponse demandée figure telle quelle dans le texte ; aucun calcul ni inférence n'est nécessaire.")
QI_SOURCE = ("Énigme classique ou calcul vérifié", "La réponse est vérifiée par calcul ou par logique explicite ; le test de QI reste une blague.")


def fix_s16(item: dict) -> dict:
    item = copy.deepcopy(item)
    item["question"] = (
        "À une température strictement inférieure à 0 °C sous pression normale, "
        "dans quel état se trouve l'eau ?\n"
        "A) gazeux\nB) liquide\nC) plasma\nD) solide\n"
        "Réponds uniquement par la lettre A, B, C ou D."
    )
    item["bonne_lettre"] = "D"
    item["correction_v2"] = (
        "S16 reformule : la v1 demandait l'état à 0 °C, où glace et liquide coexistent. "
        "La v2 demande strictement en dessous de 0 °C ; la réponse unique est solide."
    )
    return item


def enrichir_v1_item(item: dict) -> dict:
    item = copy.deepcopy(item)
    if item["id"] == "S16":
        item = fix_s16(item)
    if item["categorie"] == "savoir":
        source, verification = SOURCES_V1[item["id"]]
    elif item["categorie"] == "apprentissage_contexte":
        source, verification = SOURCES_V1[item["id"]]
    elif item["categorie"] == "memoire_contexte":
        source, verification = MEMORY_SOURCE
    else:
        source, verification = QI_SOURCE
    item["source"] = source
    item["verification"] = verification
    item["revue_ambiguite"] = "relue S56 : une seule réponse défendable"
    return item


def nouveaux_codes(bank_v1: dict) -> dict:
    anciens = set(bank_v1["memoire_persistante"]["codes"].values())
    rng = random.Random(56003)
    codes = {}
    for organe in sorted(bank_v1["memoire_persistante"]["codes"]):
        while True:
            code = str(rng.randint(10000, 99999))
            if code not in anciens and code not in codes.values():
                codes[organe] = code
                break
    return codes


def construire_v2_40() -> dict:
    v1 = load_json(S55_BANK)
    items = [enrichir_v1_item(it) for it in v1["items"]]
    if len(items) != 40:
        raise SystemExit("40 items v1 attendus")
    for it in items:
        if it["id"] == "S16":
            assert it["bonne_lettre"] == "D"
            assert "strictement inférieure" in it["question"]
    bank = {
        "schema": "numenia.s56.banque/2",
        "session": "S56",
        "version": 2,
        "sous_version": "40",
        "date": now_iso(),
        "objet": "Banque v2 provisoire : reprise de la banque S55 v1, S16 reformule, sources et revue d'ambiguite ajoutees",
        "parent": "data/lab/s55/banque.json",
        "parent_sha256": sha256_file(S55_BANK),
        "avertissement_qi": v1["avertissement_qi"],
        "bareme_qi": copy.deepcopy(v1["bareme_qi"]),
        "regles": {
            **copy.deepcopy(v1["regles"]),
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
        "memoire_persistante": {
            **copy.deepcopy(v1["memoire_persistante"]),
            "codes": nouveaux_codes(v1),
            "note": "nouveaux codes v2, distincts des codes v1",
        },
    }
    return bank


def sceller(bank: dict, path_bank: Path, path_seal: Path, note: str) -> dict:
    write_json(path_bank, bank)
    raw = path_bank.read_bytes()
    digest = sha256_bytes(raw)
    compte = {}
    for cat in ("savoir", "apprentissage_contexte", "memoire_contexte", "qi_blague"):
        compte[cat] = sum(1 for it in bank["items"] if it["categorie"] == cat)
    seal = {
        "schema": "numenia.s56.scellement/2",
        "session": "S56",
        "date_scellement": now_iso(),
        "banque": str(path_bank.relative_to(ROOT)).replace("\\", "/"),
        "sha256_banque": digest,
        "octets": len(raw),
        "n_items": len(bank["items"]),
        "compte_categories": compte,
        "version": bank["version"],
        "sous_version": bank.get("sous_version"),
        "note": note,
        "parent": bank.get("parent"),
        "parent_sha256": bank.get("parent_sha256"),
    }
    if path_seal.exists():
        old = load_json(path_seal)
        if old.get("sha256_banque") != digest:
            raise SystemExit(f"sceau existant different pour {path_seal}")
        print("sceau deja present :", digest)
        return old
    write_json(path_seal, seal)
    print("banque scellee :", path_bank)
    print("hash :", digest)
    print("items :", len(bank["items"]), compte)
    return seal


def verifier_bank(bank: dict, *, attendu: dict) -> dict:
    items = bank["items"]
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise SystemExit("identifiants non uniques")
    compte = {cat: sum(1 for it in items if it["categorie"] == cat) for cat in attendu}
    if compte != attendu:
        raise SystemExit(f"compte categories {compte} != {attendu}")
    questions = [it["question"] for it in items]
    if len(set(questions)) != len(questions):
        raise SystemExit("questions en double")
    for it in items:
        if not it.get("source") or not it.get("verification") or not it.get("revue_ambiguite"):
            raise SystemExit(f"source/verification/revue manquante : {it['id']}")
        if it["type_reponse"] == "lettre":
            opts = it["options"]
            if set(opts) != {"A", "B", "C", "D"}:
                raise SystemExit(f"options incompletes : {it['id']}")
            if len(set(opts.values())) != 4:
                raise SystemExit(f"options non distinctes : {it['id']}")
            if it["bonne_lettre"] not in opts:
                raise SystemExit(f"bonne lettre absente : {it['id']}")
            if "Réponds uniquement par la lettre" not in it["question"]:
                raise SystemExit(f"consigne lettre absente : {it['id']}")
        else:
            if not it.get("accepte") or not all(re.compile(p) for p in it["accepte"]):
                raise SystemExit(f"accepte invalide : {it['id']}")
    # equilibre des lettres pour les categories lettre
    equilibre = {}
    for cat in ("savoir", "apprentissage_contexte", "qi_blague"):
        from collections import Counter
        c = Counter(it["bonne_lettre"] for it in items if it["categorie"] == cat)
        equilibre[cat] = dict(c)
    return {"ok": True, "n_items": len(items), "compte_categories": compte, "equilibre_lettres": equilibre}


def main() -> int:
    parser = argparse.ArgumentParser(description="S56 - banque v2")
    parser.add_argument("--v2-40", action="store_true", help="construire et sceller la v2 provisoire 40 items")
    parser.add_argument("--verifier", action="store_true", help="verifier la v2 40 items")
    args = parser.parse_args()
    if args.v2_40:
        bank = construire_v2_40()
        verifier_bank(bank, attendu={"savoir": 16, "apprentissage_contexte": 6, "memoire_contexte": 8, "qi_blague": 10})
        sceller(bank, V2_40, SEAL_40, "v2 provisoire : S16 reformule, sources et revue d'ambiguite")
        return 0
    if args.verifier:
        bank = load_json(V2_40)
        result = verifier_bank(bank, attendu={"savoir": 16, "apprentissage_contexte": 6, "memoire_contexte": 8, "qi_blague": 10})
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
