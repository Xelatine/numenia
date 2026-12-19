#!/usr/bin/env python3
"""S56 — suite de vérification des 8 chantiers et des vérifications finales.

Lancement : .venv/Scripts/python.exe data/lab/s56/tests/suite_s56.py
Écrit data/lab/s56/tests/resultats.json. Sort 0 si tous les tests passent.
Aucun appel de modèle n'est fait ici : les artefacts mesurés et scellés sont contrôlés.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
S56 = ROOT / "data" / "lab" / "s56"
S55 = ROOT / "data" / "lab" / "s55"
S55V2 = S55 / "v2"
CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
CORE_MATTER = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
V1_BANQUE_SHA = "5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1"
V2_BANQUE_SHA = "e84b6302876a21d51a52c7fd70ab073867b359b002e40ff7e59bc2d6f97382c6"
WARM_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
DIALOGUES_DIGEST = "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"
NON_TEXTE_KEYS = {
    "audio.texte",
    "audio.vad",
    "audio.transcription",
    "vecteur.image:s50/dinov2-small",
    "vecteur.image:s50/dinov2-base",
    "image.detection:s50/rf-detr-base",
    "image.detection:s50/rf-detr-large",
    "image.segmentation:s50/sam2.1-small",
    "image.segmentation:s50/sam2.1-large",
    "image.texte",
    "image.profondeur",
    "vecteur.texte",
    "securite.filtrer",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def test_gate():
    seal = load(S56 / "gate" / "scellement.json")
    test = load(S56 / "gate" / "test_scelle.json")
    gate = load(S56 / "gate" / "gate.json")
    ev = load(S56 / "gate" / "evaluation.json")
    assert sha256(S56 / "gate" / "test_scelle.json") == seal["sha256_test"], "test scellé modifié"
    assert seal["sha256_test"] == ev["test_scelle_sha256"], "évaluation hors du test scellé"
    assert seal["sha256_test"] == gate["entrainement"]["test_scelle_sha256"], "entraînement hors sceau"
    assert seal["n_test_traces"] == 130 and seal["n_train_traces"] == 416 and seal["n_total_traces"] == 546
    assert len(seal["test_items"]) == 10 and len(set(seal["test_items"])) == 10
    assert test["test_items"] == seal["test_items"], "items de test différents du sceau"
    assert ev["test_items"] == seal["test_items"]
    assert gate["entrainement"]["n_traces"] == 416 and gate["entrainement"]["n_items"] == 30
    prim = ev["primaire_texte_11_organes"]
    sec = ev["secondaire_tous_13_organes"]
    for section in (prim, sec):
        assert section["n_items"] == 10, section
        assert section["taux_appels_utiles"] == round(section["appels_utiles"] / section["n_items"], 4)
        assert section["succes"] == bool(
            section["taux_appels_utiles"] >= 0.9 and section["reduction_erreur"] > 0
        ), "règle de succès du gate contredite"
    assert ev["succes_primaire"] is False and ev["succes_secondaire"] is False
    assert prim["appels_utiles"] == 7 and prim["erreur_moyenne"] == 0.3
    assert prim["baseline_erreur_moyenne"] == 0.2 and prim["reduction_erreur"] == -0.1
    rapport = (S56 / "gate" / "rapport.md").read_text(encoding="utf-8")
    assert "échec" in rapport.lower() and "non maquill" in rapport.lower()
    return (
        f"test scellé {seal['sha256_test'][:16]}… avant entraînement ; 416 traces train, 130 test ; "
        f"primaire {prim['appels_utiles']}/10 utiles (70 %), réduction {prim['reduction_erreur']} -> échec publié"
    )


def test_s55_v2():
    seal_v1 = load(S55 / "scellement.json")
    assert sha256(S55 / "banque.json") == V1_BANQUE_SHA == seal_v1["sha256_banque"], "banque v1 modifiée"
    v1 = load(S55 / "resultats.json")
    assert v1["schema"].startswith("numenia.s55.") and v1["session"] == "S55", "résultats v1 écrasés"
    assert len(v1["modeles"]) == 13
    v2 = load(S55V2 / "resultats.json")
    assert v2["schema"] == "numenia.s56.s55v2.resultats/1" and v2["session"] == "S56"
    assert v2["banque"]["sha256"] == V1_BANQUE_SHA and v2["banque"]["n_items"] == 40
    assert len(v2["modeles"]) == 13
    ok_models = [m for m in v2["modeles"] if m.get("ok")]
    assert len(ok_models) == 13, f"v2 : {len(ok_models)}/13 modèles mesurés"
    assert v2["perimetre"]["n_cibles"] == 13 and v2["perimetre"]["n_mesures"] == 13
    assert v2["perimetre"]["appels_par_organe"] == 42
    assert v2["perimetre"]["appels_mesures"] == 13 * 42
    assert v2["memoire_persistante"]["rappel_reussi"] == 0 and v2["memoire_persistante"]["total"] == 13
    assert v2["core_s40"]["coeur_inchange"] is True
    assert v2["non_fusion"] == {"entrainement": 0, "fusion_poids": 0, "greffe_poids": 0, "installation": 0}
    preuves = sorted((S55V2 / "preuves").glob("*.json"))
    assert len(preuves) == 13, f"{len(preuves)} preuves v2"
    total_relances = 0
    for path in preuves:
        p = load(path)
        assert p["schema"] == "numenia.s56.s55v2.preuve/1" and p["ok"] is True, path.name
        assert p["banque_sha256"] == V1_BANQUE_SHA, path.name
        assert p["budget"]["n_ctx"] == 2048, path.name
        assert p["budget"]["garde"].startswith("relance unique"), path.name
        assert p["appels"] == 42, path.name
        assert len(p["troncatures"]) == 42, path.name
        relances = sum(int(g.get("relances", 0)) for g in p["garde"].values())
        assert p["relances"] == relances, path.name
        assert p["appels_effectifs"] == 42 + relances, path.name
        for g in p["garde"].values():
            assert g["relances"] == sum(1 for t in g["tentatives"].values() if "relance" in t)
            assert g["relances"] == len(g.get("tronques_relances", [])), path.name
            assert "critere" in g, path.name
        total_relances += relances
        critiques = p.get("troncatures_critiques")
        assert isinstance(critiques, list), path.name
        for item_id in critiques:
            if item_id in p["verdicts"]:
                assert p["troncatures"].get(item_id) is True, (path.name, item_id)
                assert p["verdicts"][item_id]["verdict"] == "non_reponse", (path.name, item_id)
            elif item_id == "PERSIST_RAPPEL":
                assert p["memoire_persistante"]["verdict"] == "non_reponse", path.name
            elif item_id == "PERSIST_APPRENTISSAGE":
                assert p["troncatures"].get("PERSIST_APPRENTISSAGE") is True, path.name
        assert p["isolation"]["coeur_inchange"] is True, path.name
    assert v2["perimetre"]["relances"] == total_relances
    assert (S55V2 / "rapport.md").exists() and (S55V2 / "comparaison.md").exists()
    comp = (S55V2 / "comparaison.md").read_text(encoding="utf-8")
    assert "v1" in comp.lower() and "v2" in comp.lower()
    return (
        f"13/13 preuves v2 sur banque v1 intacte {V1_BANQUE_SHA[:16]}… ; 42 appels/organe, "
        f"{total_relances} relance(s) unique(s) journalisée(s), 0/13 mémoire persistante, coeur inchangé"
    )


def test_banque_v2():
    seal = load(S56 / "scellement_v2.json")
    bank = load(S56 / "banque_v2.json")
    assert sha256(S56 / "banque_v2.json") == V2_BANQUE_SHA == seal["sha256_banque"], "banque v2 modifiée"
    assert seal["version"] == 2 and seal["n_items"] == 160
    items = bank["items"]
    assert len(items) == 160
    assert len({it["id"] for it in items}) == 160
    counts = Counter(it["categorie"] for it in items)
    assert counts == {"savoir": 64, "apprentissage_contexte": 24, "memoire_contexte": 32, "qi_blague": 40}, counts
    assert seal["compte_categories"] == dict(counts)
    lettres = Counter(it["bonne_lettre"] for it in items if it["categorie"] == "savoir")
    assert lettres == {"A": 16, "B": 16, "C": 16, "D": 16}, lettres
    app = Counter(it.get("bonne_lettre") for it in items if it["categorie"] == "apprentissage_contexte")
    assert app == {"A": 6, "B": 6, "C": 6, "D": 6}, app
    qi = Counter(it.get("bonne_lettre") for it in items if it["categorie"] == "qi_blague")
    assert qi == {"A": 10, "B": 10, "C": 10, "D": 10}, qi
    mem = [it for it in items if it["categorie"] == "memoire_contexte"]
    assert Counter(it.get("sous_type") for it in mem) == {"court": 16, "long": 16}
    for it in items:
        assert it.get("source") and it.get("verification") and it.get("revue_ambiguite"), it["id"]
        assert "prompt" not in it, f"champ prompt interdit : {it['id']}"
        if it["type_reponse"] == "lettre":
            assert set(it["options"]) == {"A", "B", "C", "D"}, it["id"]
            assert it["bonne_lettre"] in it["options"], it["id"]
            assert "Réponds uniquement par la lettre" in it["question"], it["id"]
        else:
            assert it["type_reponse"] == "texte" and it.get("accepte"), it["id"]
            assert all(re.compile(p) for p in it["accepte"]), it["id"]
    s16 = next(it for it in items if it["id"] == "S16")
    assert "strictement inférieure" in s16["question"] and s16["bonne_lettre"] == "D", s16
    revue = load(S56 / "revue_ambiguite.json")
    assert revue["n_items_relus"] == 160 and revue["n_rejets"] == 5 and len(revue["rejets"]) == 5
    assert sha256(S56 / "revue_ambiguite.json") == seal["revue_ambiguite_sha256"]
    assert sha256(S56 / "banque_v2_40.json") == seal["parent_sha256"] == "991e3bc7f8f2a940f71ac64efe1eaf8ae5c22ca1866c0bc1c14bd4ee31a1e07a"
    assert sha256(S55 / "banque.json") == V1_BANQUE_SHA, "banque v1 archivée modifiée"
    return (
        f"160 items scellés {V2_BANQUE_SHA[:16]}… : savoir 64 (16/16/16/16), apprentissage 24 (6/6/6/6), "
        f"mémoire 32 (16 court/16 long), QI 40 (10/10/10/10) ; S16 corrigé ; 5 rejets ; v1 intacte"
    )


def test_non_texte():
    seal = load(S56 / "non_texte" / "scellement.json")
    assert seal["schema"] == "numenia.s56.non_texte.scellement/1"
    assert len(seal["manifests"]) == 5 and len(seal["assets"]) == 38
    for info in seal["manifests"].values():
        path = ROOT / info["path"]
        assert path.exists() and sha256(path) == info["sha256"], f"manifeste modifié : {info['path']}"
    for rel, expected in seal["assets"].items():
        path = ROOT / rel
        assert path.exists() and sha256(path) == expected, f"asset modifié : {rel}"
    res = load(S56 / "non_texte" / "resultats.json")
    assert res["schema"] == "numenia.s56.non_texte.resultats/1" and res["session"] == "S56"
    assert res["n_organes"] == 13 and len(res["resultats"]) == 13
    assert set(res["resultats"]) == NON_TEXTE_KEYS, set(res["resultats"]) ^ NON_TEXTE_KEYS
    assert res["succes"] + res["echecs"] == 13
    assert res["echecs"] == sum(1 for r in res["resultats"].values() if not r.get("succes"))
    assert res["scellement"]["sha256"] == sha256(S56 / "non_texte" / "scellement.json")
    assert res["duree_s"] > 0
    for key, r in res["resultats"].items():
        assert isinstance(r.get("succes"), bool), key
        assert r.get("organe"), key
        assert r.get("capacite", key.split(":")[0]) == key.split(":")[0], key
        if r.get("ok") is False:
            assert r.get("erreur") and r["succes"] is False, key
    return (
        f"5 manifestes + 38 assets scellés intacts ; 13/13 organes évalués : {res['succes']} au seuil, "
        f"{res['echecs']} échec(s) publié(s) ; durée {res['duree_s']} s"
    )


def test_xvla():
    probe = load(S56 / "xvla" / "probe.json")
    assert probe["resultat"] == "disponible"
    rec = probe["recommandation"]
    assert rec["repo"] == "2toINF/X-VLA-Pt"
    assert rec["revision"] == "c1c4a64a7e03ac5b95c468bf1578f3d03651b53b"
    assert rec["license"] == "apache-2.0"
    assert rec["params"] == 879738545
    assert rec["poids_sha256"] == "433acffc992f457b1737d35ae20f81a895521f38eadaf03c736b6c0b0af1c93e"
    assert rec["variante_libero"]["revision"].startswith("129e7146")
    assert rec["miroir_lerobot"]["revision"].startswith("cdb7964e")
    fiche = (S56 / "xvla" / "fiche.md").read_text(encoding="utf-8")
    for marker in ("E —", "G —", "D —", "L —", "C —", "Apache-2.0", "disponible"):
        assert marker in fiche, marker
    cat = (ROOT / "data" / "lab" / "s49" / "catalogue.md").read_text(encoding="utf-8")
    assert "2toINF/X-VLA-Pt" in cat and "X-VLA" in cat
    return "X-VLA disponible : 2toINF/X-VLA-Pt rév. c1c4a64a, Apache-2.0, 0,9 B, poids SHA-256 433acffc… ; fiche E/G/D/L/C publiée"


def test_licences():
    for name in ("VGGT", "MASt3R", "UniDepth", "GR00T"):
        path = S56 / "licences" / f"fiche_{name}.md"
        assert path.exists() and path.stat().st_size > 200, name
        text = path.read_text(encoding="utf-8")
        assert "recherche" in text.lower(), name
    remp = load(S56 / "licences" / "remplacants.json")
    assert set(remp) == {"VGGT", "MASt3R", "UniDepth", "GR00T_N1.6", "GR00T_N1.7"}
    for key in ("VGGT", "MASt3R", "UniDepth", "GR00T_N1.6"):
        assert remp[key]["statut"] == "RÉSERVÉ RECHERCHE", key
        assert remp[key]["licence_remplacant"] == "apache-2.0", key
    assert remp["GR00T_N1.7"]["statut"] == "COMMERCIAL OK SOUS CONDITIONS"
    assert remp["GR00T_N1.7"]["licence_remplacant"] == "apache-2.0"
    marq = load(S56 / "licences" / "catalogue_marquage.json")
    slugs = marq["s50_catalog_slugs"]
    for slug in ("vggt-1b", "mast3r", "unidepth-vits14", "unidepth-vitb14", "gr00t-n1.6-3b"):
        assert slugs.get(slug) == "RÉSERVÉ RECHERCHE", slug
    cat = (ROOT / "data" / "lab" / "s49" / "catalogue.md").read_text(encoding="utf-8")
    assert cat.count("RÉSERVÉ RECHERCHE") >= 4
    assert "COMMERCIAL OK SOUS CONDITIONS" in cat and "GR00T N1.7" in cat
    gr00t = (S56 / "licences" / "fiche_GR00T.md").read_text(encoding="utf-8")
    assert "N1.6" in gr00t and "N1.7" in gr00t and "NVIDIA Open Model License" in gr00t
    return "4 fiches juridiques ; VGGT/MASt3R/UniDepth/GR00T N1.6 marqués RÉSERVÉ RECHERCHE ; GR00T N1.7 = commercial OK sous conditions ; remplaçants Apache-2.0"


def test_memoire_coeur():
    seal = load(S56 / "memoire_coeur" / "scellement.json")
    assert sha256(S56 / "memoire_coeur" / "test_scelle.json") == seal["test"]["sha256"]
    res = load(S56 / "memoire_coeur" / "resultats.json")
    assert res["n_checks"] == 17 and res["passed"] == 17 and res["taux"] == 1.0 and res["succes"] is True
    assert res["reel_inchange_avant_apres"] is True
    assert res["test_sha256"] == seal["test"]["sha256"]
    for name, check in res["checks"].items():
        assert check["ok"] is True, name
    assert res["checks"]["warm_real_digest"]["detail"]["sha256"] == WARM_DIGEST
    assert res["checks"]["dialogues_real_digest"]["detail"]["sha256"] == DIALOGUES_DIGEST
    assert res["checks"]["core_s40_hash"]["detail"]["sha256"] == CORE_HASH
    assert res["checks"]["organes_0_sur_13_securite"]["detail"]["rappel_reussi"] == 0
    assert res["checks"]["organes_0_sur_13_securite"]["detail"]["total"] == 13
    assert sha256(ROOT / "data" / "lab" / "s43" / "memoire.jsonl") == WARM_DIGEST
    assert sha256(ROOT / "data" / "lab" / "s43" / "dialogues.jsonl") == DIALOGUES_DIGEST
    v1 = load(S55 / "resultats.json")
    assert v1["memoire_persistante"]["rappel_reussi"] == 0 and v1["memoire_persistante"]["total"] == 13
    return "miroir coeur 17/17 (100 %) ; digest mémoire f2af0ab3… inchangé ; test sécurité 0/13 conservé ; réel inchangé"


def test_identite():
    ident = load(S56 / "identite.json")
    assert ident["ok"] is True
    assert ident["core_inchange"] is True and ident["core_file_sha256"] == CORE_HASH
    assert ident["core_hash_attendu"] == CORE_HASH and ident["model_all_state_hash"] == CORE_MATTER
    assert ident["restitution"]["passed"] == 8 and ident["restitution"]["questions"] == 8
    assert ident["holdout"]["passed"] == 6 and ident["holdout"]["questions"] == 8
    assert ident["holdout"]["seal_ok"] is True and ident["holdout"]["stale"] is False
    seal = load(ROOT / "data" / "lab" / "s40" / "core" / "holdout_seal.json")
    assert ident["holdout"]["file_sha256"] == seal["sha256"]
    assert sha256(ROOT / "data" / "lab" / "s40" / "core" / "identity_eval_holdout_s40.json") == seal["sha256"]
    assert sha256(CORE_FILE) == CORE_HASH
    return "identité S40 8/8 ; holdout scellé 6/8 (seal OK) ; coeur hash 9bf75c77… et matière c90959d1… inchangés"


def test_loi9():
    path = S56 / "loi9.jsonl"
    summary = load(S56 / "loi9.json")
    assert summary["ok"] is True
    assert summary["journal"]["taux_etiquetage"] == 1.0
    assert summary["journal"]["n_evenements"] == summary["journal"]["n_etiquetes"]
    assert summary["journal"]["n_evenements"] >= 10
    assert sha256(path) == summary["journal"]["sha256"]
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == summary["journal"]["n_evenements"]
    for line in lines:
        assert line["etiquete"] is True, line.get("etiquette")
        for key in ("date", "session", "etiquette", "evenement", "origine", "loi9", "artefact"):
            assert line.get(key), (line.get("etiquette"), key)
        assert line["loi9"].get("label") and line["loi9"].get("origine") == "S56"
    coeur = summary["coeur_s40"]
    assert coeur["ok"] is True and coeur["hash_inchange"] is True
    assert coeur["sha256"] == CORE_HASH
    assert coeur["validate_avant"]["ok"] is True
    assert coeur["validate_apres_rechargement_strict"]["ok"] is True
    assert coeur["origin_hash_stable"] is True and coeur["all_state_hash_stable"] is True
    assert coeur["events_stables"] is True
    return (
        f"{summary['journal']['n_evenements']}/{summary['journal']['n_evenements']} événements étiquetés "
        f"(100 %) ; coeur S40 rechargement strict OK, hash d'origine stable, 0 poids modifié"
    )


def test_zero_triche():
    assert sha256(S55 / "banque.json") == V1_BANQUE_SHA
    v1_seal = load(S55 / "scellement.json")
    assert v1_seal["sha256_banque"] == V1_BANQUE_SHA
    bank = load(S56 / "banque_v2.json")
    assert all("prompt" not in it for it in bank["items"]), "prompt par question détecté dans la banque"
    source = (ROOT / "scripts" / "s56_bench_v2.py").read_text(encoding="utf-8")
    assert "prompt_par_question" not in source and "reponses_injectees" not in source
    assert "def construire_prompt" in source and "PREFIXE_NO_THINK" in source
    # Le prompt générique ne dépend que du mode et de l'organe, jamais de l'item.
    sys.path.insert(0, str(ROOT / "scripts"))
    import s56_bench_v2 as bench

    q = "Question test ?"
    assert bench.construire_prompt(q, "chat", "s50/qwen3-4b") == q
    assert bench.construire_prompt(q, "completion", "s50/qwen3-4b") == "Question : " + q + "\nRéponse :"
    v2 = load(S55V2 / "resultats.json")
    assert v2["non_fusion"] == {"entrainement": 0, "fusion_poids": 0, "greffe_poids": 0, "installation": 0}
    assert v2["core_s40"]["coeur_inchange"] is True
    mani = load(ROOT / "data" / "lab" / "s56" / "non_texte" / "scellement.json")
    assert len(mani["manifests"]) == 5
    return "banque v1 archivée inchangée ; banque v2 sans prompt par question ; prompt générique unique ; 0 fusion/greffe/entraînement ; coeur inchangé"


def test_coeur_non_touche_par_commits():
    proc = subprocess.run(
        ["git", "log", "--name-only", "--pretty=format:", "--grep=S56"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    interdits = [
        f for f in files
        if f.startswith("mycelia/core/") or f.startswith("data/lab/s40/core/checkpoints/")
        or f.startswith("data/lab/s46/anatomie/") or f.startswith("data/lab/s43/memoire.jsonl")
    ]
    assert not interdits, f"fichier coeur/memoire touche par un commit S56 : {sorted(set(interdits))[:5]}"
    assert sha256(CORE_FILE) == CORE_HASH
    assert load(S56 / "identite.json").get("core_inchange") is True
    assert load(S56 / "identite.json").get("ok") is True
    return f"{len(set(files))} fichiers S56 verifies : aucun ne touche mycelia/core, le checkpoint coeur, l'anatomie ou la memoire reelle ; identite 8/8"


def test_verifications_finales():
    finales = load(S56 / "verifications" / "finales.json")
    assert finales["ok"] is True
    for key in ("suite_s55", "suite_s54", "suite_s46b", "identite", "loi9", "memoire"):
        assert finales[key]["ok"] is True, key
    assert finales["core_hash"] == CORE_HASH
    assert finales["zero_triche"] is True
    assert (S56 / "rapport.md").exists() and (S56 / "rapport.md").stat().st_size > 2000
    rapport = (S56 / "rapport.md").read_text(encoding="utf-8")
    assert "Définition du succès" in rapport and "LIMITES" in rapport
    assert "les faiblesses publiées sont réparées ou publiées comme irréparables" in rapport.lower()
    import s56_status

    html = s56_status.render_status()
    assert "S56" in html and "Métriques du gate en direct" in html
    srv = (ROOT / "scripts" / "s40_server.py").read_text(encoding="utf-8")
    assert '@APP.get("/status")' in srv and "from s56_status import render_status" in srv
    return "S55, S54, S46b, identité, loi 9, mémoire au vert ; rapport avec définition et LIMITES ; page /status câblée"


TESTS = [
    ("T56-1", "Gate appris : test scellé avant entraînement, échec publié sans maquillage", test_gate),
    ("T56-2", "Benchmark S55 v2 : 13 organes, garde de troncature, notes à côté de la v1", test_s55_v2),
    ("T56-3", "Banque v2 160 items scellée, S16 corrigé, v1 archivée intacte", test_banque_v2),
    ("T56-4", "13 organes non-texte : jeux scellés avant, métriques et échecs publiés", test_non_texte),
    ("T56-5", "X-VLA retrouvé et fiche E/G/D/L/C publiée", test_xvla),
    ("T56-6", "Licences non commerciales : fiches, marquage et remplaçants permissifs", test_licences),
    ("T56-7", "Mémoire cœur : test miroir 3 couches 17/17 et sécurité 0/13 conservée", test_memoire_coeur),
    ("T56-8", "Identité S40 8/8 et holdout scellé 6/8, coeur inchangé", test_identite),
    ("T56-9", "Loi 9 : 100 % des nouveaux événements étiquetés, coeur rechargé strictement", test_loi9),
    ("T56-10", "Zéro triche : banque v1 intacte, aucun prompt par question, aucune fusion", test_zero_triche),
    ("T56-11", "Vérifications finales, rapport et page /status", test_verifications_finales),
    ("T56-12", "Cœur S40 non touché par les commits S56 (identité valable à chaque étape)", test_coeur_non_touche_par_commits),
]


def main() -> int:
    resultats = []
    for code, nom, fonction in TESTS:
        try:
            detail = fonction()
            ok = True
        except Exception as exc:  # noqa: BLE001
            detail = f"{type(exc).__name__}: {exc}"
            ok = False
        resultats.append({"id": code, "nom": nom, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + code + " " + nom + " : " + str(detail))
    passed = sum(1 for r in resultats if r["ok"])
    payload = {
        "schema": "numenia.s56.tests/1",
        "session": "S56",
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total": len(resultats),
        "passed": passed,
        "taux": round(passed / len(resultats), 4),
        "ok": passed == len(resultats),
        "resultats": resultats,
        "note": "passe/fail publié tel quel ; aucun échec masqué",
    }
    out = S56 / "tests" / "resultats.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": payload["ok"], "passed": passed, "total": len(resultats), "resultat": str(out)}, ensure_ascii=False))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
