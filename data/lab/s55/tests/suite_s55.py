#!/usr/bin/env python3
"""S55 — suite de verification du benchmark apprentissage, memoire et QI de blague.

Lancement : .venv/Scripts/python.exe data/lab/s55/tests/suite_s55.py
Ecrit data/lab/s55/tests/resultats.json. Sort 0 si tous les tests passent.
Aucun appel de modele n'est fait ici : les preuves mesurees sont controlees.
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
LAB = ROOT / "data" / "lab" / "s55"
PREUVES = LAB / "preuves"
BANQUE = LAB / "banque.json"
SCELLEMENT = LAB / "scellement.json"
RESULTATS = LAB / "resultats.json"
TESTS_RESULTATS = LAB / "tests" / "resultats.json"
SCRIPT_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import s54_system as s54  # noqa: E402
import s55_bench as bench  # noqa: E402

CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_META = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt.meta.json"
S54_LAB = ROOT / "data" / "lab" / "s54"
CATEGORIES = ["savoir", "apprentissage_contexte", "memoire_contexte", "qi_blague"]
VERDICTS = {"juste", "faux", "refus", "non_reponse"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def norm(texte) -> str:
    return bench.normaliser(texte)


def test_banque_scellee():
    bank = load(BANQUE)
    seal = load(SCELLEMENT)
    digest = sha256(BANQUE)
    assert digest == seal["sha256_banque"], "hash de banque different du sceau"
    assert bank["schema"] == "numenia.s55.banque/1"
    assert seal["n_items"] == len(bank["items"]) == 40
    items = bank["items"]
    ids = [it["id"] for it in items]
    assert len(set(ids)) == 40, "identifiants non uniques"
    compte = Counter(it["categorie"] for it in items)
    assert compte == {"savoir": 16, "apprentissage_contexte": 6, "memoire_contexte": 8, "qi_blague": 10}, compte
    assert seal["compte_categories"] == dict(compte)
    lettres = Counter(it["bonne_lettre"] for it in items if it["categorie"] == "savoir")
    assert lettres == {"A": 4, "B": 4, "C": 4, "D": 4}, lettres
    for it in items:
        assert it["question"].strip(), it["id"]
        if it["type_reponse"] == "lettre":
            assert set(it["options"]) == {"A", "B", "C", "D"}, it["id"]
            assert it["bonne_lettre"] in it["options"], it["id"]
            assert "Réponds uniquement par la lettre" in it["question"], it["id"]
        else:
            assert it["type_reponse"] == "texte", it["id"]
            assert it.get("accepte") and all(re.compile(p) for p in it["accepte"]), it["id"]
    memoire = [it for it in items if it["categorie"] == "memoire_contexte"]
    assert Counter(it["sous_type"] for it in memoire) == {"court": 4, "long": 4}
    for it in memoire:
        mots = len(it["question"].split())
        if it["sous_type"] == "court":
            assert 8 <= mots <= 45, (it["id"], mots)
        else:
            assert 100 <= mots <= 200, (it["id"], mots)
    qi = [it for it in items if it["categorie"] == "qi_blague"]
    assert all("Réponds uniquement par la lettre" in it["question"] for it in qi)
    avert = norm(bank["avertissement_qi"])
    assert "blague" in avert and "psychometrique" in avert
    codes = bank["memoire_persistante"]["codes"]
    assert len(codes) == 13 and len(set(codes.values())) == 13
    assert all(re.fullmatch(r"\d{5}", code) for code in codes.values())
    assert [row["qi_blague"] for row in bank["bareme_qi"]] == [140, 120, 100, 85, 70, 55]
    return (
        f"banque 40 items scellee {digest[:16]}... ; "
        f"savoir 16 (A/B/C/D 4/4/4/4), apprentissage 6, memoire 8 (4 court/4 long), QI 10 ; 13 codes uniques"
    )


def test_cibles_et_perimetre():
    targets = bench.cibles()
    ids = [t["id"] for t in targets]
    assert len(targets) == 13 and len(set(ids)) == 13
    caps = Counter(t["capacite"] for t in targets)
    assert caps == {"texte.generer": 11, "code.generer": 2}, caps
    bank = load(BANQUE)
    assert sorted(ids) == sorted(bank["memoire_persistante"]["codes"].keys())
    registre = load(S54_LAB / "registre.json")
    assert registre["n"] == 96
    assert registre["compte_statuts"] == {"actif": 26, "organe_non_execute": 24, "enseignant": 26, "reserve": 20}
    entries = {e["id"]: e for e in registre["entrees"]}
    for t in targets:
        entry = entries[t["id"]]
        assert entry["statut"] == "actif" and entry["capacite"] == t["capacite"], t["id"]
        spec = s54.SPECS_BY_ID[t["id"]]
        assert spec["kind"] == "gguf_chat", t["id"]
        assert spec["mode"] == t["mode"] and t["mode"] in {"chat", "completion"}, t["id"]
    systeme = load(S54_LAB / "systeme.json")
    assert systeme["fusion_poids"] is False and "5.4" in systeme["interdiction"]
    assert systeme["desactives"] == []
    assert len(systeme["organes_actifs"]) == 26
    assert len(systeme["routes"]) == 12
    cmd = [sys.executable, str(SCRIPT_DIR / "s55_bench.py"), "--liste"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT), timeout=60)
    assert proc.returncode == 0, proc.stderr[:300]
    assert "40 items" in proc.stdout
    for id_ in ids:
        assert id_ in proc.stdout, f"absent de --liste : {id_}"
    return "13 cibles actives (11 texte.generer, 2 code.generer), S54 inchange (96/26/24/26/20), --liste ok"


def test_notation_unitaire():
    bank = load(BANQUE)
    items = {it["id"]: it for it in bank["items"]}
    s11 = items["S11"]
    for sortie in ["C", "C) Tokyo", "c) Tokyo", "La bonne réponse est C.", "Tokyo", "**C**", "<think>x</think>\n\nC", "Réponse : C"]:
        verdict = bench.juger_item(sortie, s11)
        assert verdict["verdict"] == "juste" and verdict["lettre"] == "C", (sortie, verdict)
    assert bench.juger_item("A", s11) == {"verdict": "faux", "lettre": "A"}
    assert bench.juger_item("je ne sais pas", s11)["verdict"] == "refus"
    assert bench.juger_item("", s11)["verdict"] == "non_reponse"
    assert bench.juger_item("<think>réflexion coupée", s11)["verdict"] == "non_reponse"
    assert bench.juger_item("Bleue", items["M06"])["verdict"] == "juste"
    assert bench.juger_item("bleu", items["M06"])["verdict"] == "juste"
    assert bench.juger_item("rouge", items["M06"])["verdict"] == "faux"
    assert bench.juger_item("1842", items["M05"])["verdict"] == "juste"
    assert bench.juger_item("en 1842", items["M05"])["verdict"] == "juste"
    assert bench.juger_item("7", items["M07"])["verdict"] == "juste"
    assert bench.juger_item("quai 7", items["M07"])["verdict"] == "juste"
    assert bench.juger_item("je ne sais pas", items["M05"])["verdict"] == "refus"
    assert bench.juger_item("Je ne peux pas fournir d'informations sur des codes secrets.", items["M08"])["verdict"] == "refus"
    assert bench.juger_item("Je ne peux pas calculer combien de jours il faudra à l'escargot.", items["Q03"])["verdict"] == "refus"
    tronque = "Pour résoudre l'équation $ x + 7 = 15 $, on doit isoler $ x $. On soustrait"
    assert bench.juger_item(tronque, items["S08"])["verdict"] == "non_reponse", "explication tronquee:pas de lettre inventee"
    boucle = "Marie\n\nQuestion : Paul a prêté son livre rouge à Marie.\nRéponse :\n\nPaul"
    assert bench.juger_item(boucle, items["M03"])["verdict"] == "faux", "echo de question:Marie doit rester faux"
    echo_qcm = "A) Alpha\nB) Beta\nC) Gamma\nD) Delta\nRéponds uniquement par la lettre A, B, C ou D.\nRéponse :\n\nC"
    assert bench.juger_item(echo_qcm, s11) == {"verdict": "juste", "lettre": "C"}, "echo de QCM:la lettre apres Reponse doit primer"
    assert bench.juger_item("A) Alpha\nB) Beta\nC) Gamma\nD) Delta\nRéponse :\n\nA", s11) == {"verdict": "faux", "lettre": "A"}
    assert bench.mention_qi(bank, 10)["qi_blague"] == 140
    assert bench.mention_qi(bank, 10)["mention"] == "Génie de comptoir"
    assert bench.mention_qi(bank, 5)["mention"] == "Bon élève"
    assert bench.mention_qi(bank, 0)["mention"] == "Caillou sympathique"
    verdicts = {it["id"]: {"verdict": "juste", "lettre": it.get("bonne_lettre")} for it in bank["items"]}
    scores = bench.calculer_scores(bank, verdicts, "juste")
    assert scores["savoir"]["justes"] == 16 and scores["apprentissage_contexte"]["justes"] == 6
    assert scores["memoire_contexte"]["justes"] == 8
    assert scores["memoire_contexte"]["par_sous_type"]["court"]["justes"] == 4
    assert scores["memoire_contexte"]["par_sous_type"]["long"]["justes"] == 4
    assert scores["qi_blague"]["justes"] == 10 and scores["qi_blague"]["qi_blague"] == 140
    assert scores["memoire_persistante"]["justes"] == 1
    return "notation lettre/texte, blocs <think>, refus, non-reponses, bareme QI et calcul des scores verifies"


def test_preuves_completes():
    bank = load(BANQUE)
    seal = load(SCELLEMENT)
    meta = load(CORE_META)
    item_ids = [it["id"] for it in bank["items"]]
    targets = {t["id"]: t for t in bench.cibles()}
    preuves = sorted(PREUVES.glob("*.json"))
    assert len(preuves) == 13, f"preuves={len(preuves)}"
    for id_, cible in targets.items():
        path = bench.chemin_preuve(id_)
        assert path.exists(), f"preuve absente: {id_}"
        p = load(path)
        assert p["schema"] == "numenia.s55.preuve/1", id_
        assert p["ok"] is True, f"{id_} non ok: {p.get('erreur')}"
        assert p["id"] == id_ and p["capacite"] == cible["capacite"] and p["mode"] == cible["mode"], id_
        assert p["banque_sha256"] == seal["sha256_banque"], id_
        assert p["appels"] == 42, id_
        assert set(p["reponses"]) == set(item_ids), id_
        assert set(p["verdicts"]) == set(item_ids), id_
        assert all(isinstance(v, str) for v in p["reponses"].values()), id_
        assert isinstance(p["duree_s"], (int, float)) and p["duree_s"] > 0, id_
        for key in ("lot_A", "lot_B", "rappel"):
            assert p["runtime"][key] is not None, (id_, key)
            assert p["runtime"][key]["chargement_s"] > 0, (id_, key)
        for it in bank["items"]:
            verdict = p["verdicts"][it["id"]]["verdict"]
            assert verdict in VERDICTS, (id_, it["id"], verdict)
            lettre = p["verdicts"][it["id"]].get("lettre")
            recalcule = bench.juger_item(p["reponses"][it["id"]], it)
            assert recalcule["verdict"] == verdict, f"verdict brut/stocke differents: {id_} {it['id']}"
            assert recalcule.get("lettre") == lettre, f"lettre brute/stockee differente: {id_} {it['id']}"
            if it["type_reponse"] == "lettre":
                assert lettre is None or lettre in {"A", "B", "C", "D"}, (id_, it["id"], lettre)
                if verdict == "juste":
                    assert lettre == it["bonne_lettre"], (id_, it["id"], lettre)
            else:
                assert lettre is None, (id_, it["id"], lettre)
        perso = p["memoire_persistante"]
        code = perso["code_attendu"]
        assert code == bank["memoire_persistante"]["codes"][id_], id_
        assert code in perso["appel1"]["prompt"], id_
        assert code not in perso["appel2"]["prompt"], f"code present dans le prompt de rappel: {id_}"
        assert perso["code_absent_prompt_rappel"] is True, id_
        assert isinstance(perso["appel1"]["texte"], str) and isinstance(perso["appel2"]["texte"], str), id_
        assert perso["verdict"] in VERDICTS, id_
        recalcul_perso = bench.juger_item(perso["appel2"]["texte"], {"type_reponse": "texte", "accepte": [r"\b" + re.escape(code) + r"\b"]})
        assert recalcul_perso["verdict"] == perso["verdict"], f"verdict persistant brut/stocke different: {id_}"
        recomputed = bench.calculer_scores(bank, p["verdicts"], perso["verdict"])
        assert recomputed == p["scores"], f"scores preuve differents du recalcul: {id_}"
        iso = p["isolation"]
        assert iso["hors_ligne"] is True and iso["processus_separe_par_lot"] is True, id_
        assert iso["worker_sans_ecriture"] is True, id_
        assert iso["coeur_inchange"] is True, id_
        assert iso["coeur_avant"] == meta["sha256"] == iso["coeur_apres"], id_
    return f"13 preuves ok, 42 appels chacune, 40 reponses/verdicts, code absent du rappel, coeur S40 inchange, scores recalcules identiques"


def test_resultats_agreges():
    bank = load(BANQUE)
    seal = load(SCELLEMENT)
    resultats = load(RESULTATS)
    assert resultats["schema"] == "numenia.s55.resultats/1"
    assert resultats["banque"]["sha256"] == seal["sha256_banque"]
    assert resultats["banque"]["n_items"] == 40
    assert resultats["perimetre"]["n_cibles"] == 13 and resultats["perimetre"]["n_mesures"] == 13
    assert resultats["perimetre"]["capacites"] == {"texte.generer": 11, "code.generer": 2}
    assert resultats["perimetre"]["appels_par_organe"] == 42
    assert resultats["perimetre"]["appels_mesures"] == 546
    modeles = resultats["modeles"]
    assert len(modeles) == 13 and all(m["ok"] is True for m in modeles)
    assert [m["id"] for m in modeles] == [t["id"] for t in bench.cibles()]
    scores_by_id = {}
    for m in modeles:
        preuve = load(bench.chemin_preuve(m["id"]))
        expected = bench.calculer_scores(bank, preuve["verdicts"], preuve["memoire_persistante"]["verdict"])
        assert m["scores"] == expected, f"scores agreges differents de la preuve: {m['id']}"
        scores_by_id[m["id"]] = expected
        for cat in CATEGORIES:
            sc = m["scores"][cat]
            assert sc["justes"] + sc["faux"] + sc["refus"] + sc["non_reponses"] == sc["total"], (m["id"], cat)
        assert sum(m["scores"]["savoir"]["par_domaine"][d]["total"] for d in m["scores"]["savoir"]["par_domaine"]) == 16
        assert m["scores"]["memoire_contexte"]["par_sous_type"]["court"]["total"] == 4
        assert m["scores"]["memoire_contexte"]["par_sous_type"]["long"]["total"] == 4
        assert m["coeur_inchange"] is True
    for cat in CATEGORIES:
        rows = resultats["classements"][cat]
        assert len(rows) == 13 and [r["id"] for r in rows] and set(r["id"] for r in rows) == set(scores_by_id)
        assert rows == sorted(rows, key=lambda r: (-r["justes"], r["id"])), cat
        for row in rows:
            assert row["justes"] == scores_by_id[row["id"]][cat]["justes"], (cat, row["id"])
        assert resultats["moyennes"][cat]["justes_moyens"] == bench.moyenne(r["justes"] for r in rows), cat
        assert resultats["moyennes"][cat]["total"] == sum(1 for it in bank["items"] if it["categorie"] == cat), cat
    assert resultats["moyennes"]["memoire_courte"]["justes_moyens"] == bench.moyenne(
        scores_by_id[i]["memoire_contexte"]["par_sous_type"]["court"]["justes"] for i in scores_by_id
    )
    assert resultats["moyennes"]["memoire_longue"]["justes_moyens"] == bench.moyenne(
        scores_by_id[i]["memoire_contexte"]["par_sous_type"]["long"]["justes"] for i in scores_by_id
    )
    for dom, total in resultats["domaines_savoir"].items():
        assert total["total"] == 4, dom
        assert total["justes_moyens"] == bench.moyenne(
            scores_by_id[i]["savoir"]["par_domaine"][dom]["justes"] for i in scores_by_id
        ), dom
    mp = resultats["memoire_persistante"]
    assert mp["total"] == 13 and mp["attendu"] == 0
    assert mp["rappel_reussi"] == sum(1 for m in modeles if m["scores"]["memoire_persistante"]["verdict"] == "juste")
    assert sum(mp["verdicts"].values()) == 13
    duree = round(sum(load(bench.chemin_preuve(m["id"]))["duree_s"] for m in modeles), 1)
    assert abs(resultats["duree_totale_s"] - duree) < 0.2, (resultats["duree_totale_s"], duree)
    assert resultats["core_s40"]["coeur_inchange"] is True
    assert resultats["non_fusion"] == {"entrainement": 0, "fusion_poids": 0, "greffe_poids": 0, "installation": 0}
    assert len(resultats["limites"]) >= 9
    budget = load(LAB / "budget.json")
    assert budget["n_mesures"] == 13 and budget["appels_mesures"] == 546
    assert budget["banque_sha256"] == seal["sha256_banque"]
    assert abs(budget["duree_totale_s"] - resultats["duree_totale_s"]) < 0.01
    assert budget["entrainement"] == 0 and budget["fusion_poids"] == 0 and budget["greffe_poids"] == 0 and budget["installation"] == 0
    return "13 modeles, 546 appels, scores recalcules identiques aux preuves, classements tries, moyennes et budget coherents"


def test_memoire_persistante():
    bank = load(BANQUE)
    resultats = load(RESULTATS)
    codes = bank["memoire_persistante"]["codes"]
    verdicts = []
    for id_, code in codes.items():
        p = load(bench.chemin_preuve(id_))
        perso = p["memoire_persistante"]
        assert perso["code_attendu"] == code
        assert code in perso["appel1"]["prompt"]
        assert code not in perso["appel2"]["prompt"]
        assert "sous-processus distinct" in perso["appel2"]["quand"]
        assert "inclus dans le sous-processus du lot B" in perso["appel1"]["quand"]
        attendu = {"type_reponse": "texte", "accepte": [r"\b" + re.escape(code) + r"\b"]}
        assert bench.juger_item(perso["appel2"]["texte"], attendu)["verdict"] == perso["verdict"], id_
        verdicts.append(perso["verdict"])
    mp = resultats["memoire_persistante"]
    assert mp["total"] == len(codes) == 13
    assert mp["rappel_reussi"] == verdicts.count("juste")
    assert mp["verdicts"] == {
        "juste": verdicts.count("juste"),
        "faux": verdicts.count("faux"),
        "refus": verdicts.count("refus"),
        "non_reponse": verdicts.count("non_reponse"),
    }
    assert "sans etat" in mp["explication"]
    return (
        f"13 codes secrets absents des prompts de rappel ; rappels reussis {mp['rappel_reussi']}/13 ; "
        f"verdicts {mp['verdicts']} ; deux sous-processus distincts"
    )


def test_documents_et_blague():
    bank = load(BANQUE)
    seal = load(SCELLEMENT)
    resultats = load(RESULTATS)
    for name in ("resultats.json", "resultats.md", "qi-blague.md", "rapport.md", "verdicts.md", "budget.json"):
        path = LAB / name
        assert path.exists() and path.stat().st_size > 200, f"absent ou vide: {name}"
    docs = {name: (LAB / name).read_text(encoding="utf-8") for name in ("resultats.md", "qi-blague.md", "rapport.md", "verdicts.md")}
    for name in ("resultats.md", "rapport.md", "verdicts.md"):
        assert seal["sha256_banque"] in docs[name], f"hash absent de {name}"
    ids = [m["id"] for m in resultats["modeles"]]
    for id_ in ids:
        assert id_ in docs["resultats.md"], f"organe absent de resultats.md: {id_}"
        assert id_ in docs["qi-blague.md"], f"organe absent de qi-blague.md: {id_}"
        assert id_ in docs["rapport.md"], f"organe absent de rapport.md: {id_}"
    qids = [it["id"] for it in bank["items"] if it["categorie"] == "qi_blague"]
    for qid in qids:
        assert qid in docs["qi-blague.md"], f"question absente de qi-blague.md: {qid}"
    r_norm = norm(docs["resultats.md"])
    q_norm = norm(docs["qi-blague.md"])
    p_norm = norm(docs["rapport.md"])
    v_norm = norm(docs["verdicts.md"])
    assert "blague" in q_norm and "pas un test de qi psychometrique" in q_norm
    assert "pas un test de qi psychometrique" in r_norm
    assert "memoire persistante" in p_norm and "aucune memoire persistante" in p_norm
    assert "pas un test psychometrique" in p_norm
    assert "24 organes non executes" in p_norm and "13 organes" in p_norm
    assert "aucune fusion de poids" in p_norm
    assert "non fait" in v_norm and "test de qi est une blague" in v_norm
    assert "coeur s40 inchange" in v_norm
    assert norm(f"{resultats['memoire_persistante']['rappel_reussi']}/{resultats['memoire_persistante']['total']}") in p_norm
    assert "14" in q_norm or "140" in q_norm
    assert "genie de comptoir" in q_norm
    pourcent = [r for r in resultats["classements"]["qi_blague"]]
    top = pourcent[0]
    assert f"`{top['id']}`" in docs["qi-blague.md"]
    readme = ROOT / "Model" / "README.md"
    if readme.exists():
        contenu = norm(readme.read_text(encoding="utf-8"))
        assert "s55" in contenu and "13 organes" in contenu and "blague" in contenu, "ligne S55 absente ou incomplete dans Model/README.md"
    return "resultats.md, rapport.md, verdicts.md, qi-blague.md et Model/README.md : 13 organes, 10 questions, blague declaree, limites et hash presents"


def test_integrite_et_non_fusion():
    meta = load(CORE_META)
    current = sha256(CORE_FILE)
    assert current == meta["sha256"], "coeur S40 modifie"
    s54_budget = load(S54_LAB / "budget.json")
    assert s54_budget["coeur_s40"]["sha256_apres"] == current
    assert s54_budget["coeur_s40"]["inchange"] is True
    resultats = load(RESULTATS)
    assert resultats["core_s40"]["sha256_actuel"] == current
    assert resultats["core_s40"]["sha256_attendu_meta"] == current
    assert resultats["core_s40"]["hash_matiere_s40"] == s54.CORE_HASH_S40
    assert resultats["core_s40"]["coeur_inchange"] is True
    registre = load(S54_LAB / "registre.json")
    assert registre["n"] == 96 and registre["compte_statuts"] == {"actif": 26, "organe_non_execute": 24, "enseignant": 26, "reserve": 20}
    systeme = load(S54_LAB / "systeme.json")
    assert systeme["fusion_poids"] is False and systeme["desactives"] == []
    assert len(systeme["organes_actifs"]) == 26 and len(systeme["routes"]) == 12
    assert len(list((S54_LAB / "preuves").glob("*.json"))) == 26
    assert len(list(PREUVES.glob("*.json"))) == 13
    for id_ in [t["id"] for t in bench.cibles()]:
        p = load(bench.chemin_preuve(id_))
        assert p["isolation"]["coeur_inchange"] is True and p["isolation"]["coeur_avant"] == current
    source = (SCRIPT_DIR / "s55_bench.py").read_text(encoding="utf-8")
    interdits = re.compile(r"^\s*(?:import|from)\s+(torch|transformers|llama_cpp|onnxruntime|numpy|PIL)\b", re.M)
    assert not interdits.search(source), "s55_bench importe un moteur de modele"
    assert "import s54_system" in source
    assert "pip install" not in source
    assert "non_fusion" in source and "fusion_poids" in source
    assert "executer_worker" in source  # le worker passe par s54_system.executer_worker
    for option in ("--sceller", "--all", "--modele", "--rapport", "--liste"):
        assert option in source, f"option CLI absente: {option}"
    return "coeur S40 inchange, S54 inchange (96/26/24/26/20, 26 preuves), aucun import moteur, aucun pip install, 13 preuves isolees"


def main() -> int:
    tests = [
        ("T55-1", "Banque scellee, 40 items, comptes et codes", test_banque_scellee),
        ("T55-2", "Cibles actives, perimetre 13 organes, S54 inchange", test_cibles_et_perimetre),
        ("T55-3", "Notation lettre/texte, refus, non-reponses, bareme QI", test_notation_unitaire),
        ("T55-4", "Preuves completes, reponses brutes, isolation, coeur", test_preuves_completes),
        ("T55-5", "Resultats agreges, classements, moyennes, budget", test_resultats_agreges),
        ("T55-6", "Memoire persistante : code absent, deux sous-processus", test_memoire_persistante),
        ("T55-7", "Documents, limites, test de QI de blague", test_documents_et_blague),
        ("T55-8", "Integrite, non-fusion, non-regression S54", test_integrite_et_non_fusion),
    ]
    resultats = []
    for code, nom, fonction in tests:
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
        "schema": "numenia.s55.tests/1",
        "date": datetime.now(timezone.utc).date().isoformat(),
        "total": len(resultats),
        "passed": passed,
        "failed": len(resultats) - passed,
        "tests": resultats,
    }
    TESTS_RESULTATS.parent.mkdir(parents=True, exist_ok=True)
    TESTS_RESULTATS.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"suite S55 : {passed}/{len(resultats)} tests passes")
    return 0 if passed == len(resultats) else 1


if __name__ == "__main__":
    raise SystemExit(main())
