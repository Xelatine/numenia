#!/usr/bin/env python3
"""S54 — suite de verification du systeme unique.

Lancement : .venv/Scripts/python.exe data/lab/s54/tests/suite_s54.py
Ecrit data/lab/s54/tests/resultats.json. Sort 0 si tous les tests passent.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
LAB = ROOT / "data" / "lab" / "s54"
SCRIPT_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import s54_system as systeme  # noqa: E402

CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_META = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt.meta.json"
RESULTATS = LAB / "tests" / "resultats.json"
STATUTS = {"actif", "organe_non_execute", "enseignant", "reserve"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def test_registre_96():
    registre = load(LAB / "registre.json")
    entrees = registre["entrees"]
    assert registre["n"] == 96, f"n={registre['n']}"
    assert len(entrees) == 96, f"entrees={len(entrees)}"
    ids = [e["id"] for e in entrees]
    assert len(set(ids)) == 96, "identifiants non uniques"
    compte = {statut: 0 for statut in STATUTS}
    for e in entrees:
        assert e["statut"] in STATUTS, f"statut invalide: {e['id']} {e['statut']}"
        compte[e["statut"]] += 1
        assert e["role"] in {"ORGANE", "ENSEIGNANT", "RESERVE"}, e["id"]
        if e["statut"] == "actif":
            assert e["role"] == "ORGANE" and e["capacite"] in systeme.CAPACITES and e["runtime"], e["id"]
        elif e["statut"] == "organe_non_execute":
            assert e["role"] == "ORGANE" and e["motif"], e["id"]
        elif e["statut"] == "enseignant":
            assert e["role"] == "ENSEIGNANT" and e["motif"], e["id"]
        elif e["statut"] == "reserve":
            assert e["role"] == "RESERVE" and e["motif"], e["id"]
        assert e["declare"] is True and e["manifeste"]["valide"] is True, f"manifeste: {e['id']}"
        assert e["manifeste"]["fichiers"] >= 1 and e["manifeste"]["octets"] > 0, e["id"]
        loi = e["law9"]
        assert loi["code"] == 20 and loi["origine"] == "externe-declaree", e["id"]
        assert re.fullmatch(r"organe-[a-z0-9._-]+-[0-9a-f]{8}", loi["etiquette"]), f"etiquette: {loi['etiquette']}"
        assert loi["etiquette"] == f"organe-{e['slug']}-{str(e['manifeste']['revision'])[:8]}", e["id"]
    assert compte == registre["compte_statuts"], f"{compte} != {registre['compte_statuts']}"
    assert sum(compte.values()) == 96
    assert compte["actif"] == 26, f"actifs={compte['actif']}"
    assert compte["organe_non_execute"] == 24
    assert compte["enseignant"] == 26
    assert compte["reserve"] == 20
    assert registre["compte_roles"] == {"ORGANE": 50, "ENSEIGNANT": 26, "RESERVE": 20}
    return f"96 declarations uniques, statuts {compte}"


def test_portes_et_coeur():
    budget = load(LAB / "budget.json")
    systeme_doc = load(LAB / "systeme.json")
    meta = load(CORE_META)
    hash_courant = sha256(CORE_FILE)
    assert hash_courant == meta["sha256"], "le coeur S40 a change depuis S40"
    assert budget["coeur_s40"]["sha256_avant"] == hash_courant, "hash avant different du fichier actuel"
    assert budget["coeur_s40"]["sha256_apres"] == hash_courant, "hash apres different du fichier actuel"
    assert budget["coeur_s40"]["inchange"] is True
    assert budget["coeur_s40"]["hash_matiere_s40"] == systeme.CORE_HASH_S40
    assert budget["coeur_s40"]["sha256_attendu_meta"] == meta["sha256"]
    assert budget["n_actifs"] == 26 and budget["n_non_executes"] == 24
    assert budget["n_enseignants"] == 26 and budget["n_reserves"] == 20
    assert budget["fusion_poids"] == 0 and budget["greffe_poids"] == 0 and budget["entrainement"] == 0
    assert systeme_doc["fusion_poids"] is False and "5.4" in systeme_doc["interdiction"]
    assert systeme_doc["isolation"]["coeur_s40_jamais_modifie"] is True
    assert systeme_doc.get("desactives") == [], f"desactives non vide: {systeme_doc.get('desactives')}"
    assert systeme_doc["runtime_transformers_onnxruntime"].startswith("transformers ")
    assert isinstance(systeme_doc["runtime_gguf"], dict) and "disponible" in systeme_doc["runtime_gguf"]
    return f"coeur S40 inchange {hash_courant[:16]}..., 0 fusion, 0 greffe, 0 entrainement, table desactives vide"


def test_preuves_et_ablation():
    registre = load(LAB / "registre.json")
    actifs = [e for e in registre["entrees"] if e["statut"] == "actif"]
    preuves = systeme.charger_preuves()
    meta = load(CORE_META)
    manquants = [e["id"] for e in actifs if e["id"] not in preuves]
    assert not manquants, f"preuves manquantes: {manquants}"
    assert len(preuves) == len(actifs), f"preuves={len(preuves)} actifs={len(actifs)}"
    sensibles = 0
    ablations = 0
    for e in actifs:
        p = preuves[e["id"]]
        assert p.get("schema") == "numenia.s54.preuve/1", e["id"]
        assert p.get("ok") is True, f"{e['id']} non ok: {p.get('erreur')}"
        assert p["types"] == {"entree": systeme.CAPACITES[e["capacite"]]["entree"], "sortie": systeme.CAPACITES[e["capacite"]]["sortie"]}, e["id"]
        sorties = p["sorties"]
        assert "principal" in sorties and "perturbe" in sorties, e["id"]
        assert sorties["principal"] != sorties["perturbe"], f"sorties identiques: {e['id']}"
        assert "difference_observee" in p["dependance"], e["id"]
        sensibles += bool(p["dependance"]["difference_observee"])
        ablation = p["ablation_service"]
        assert "ablation de routage" in ablation["mode"], e["id"]
        assert ablation["organe_retire_du_routage"] == e["id"], e["id"]
        assert ablation["refus_direct"]["ok"] is False, e["id"]
        assert ablation["refus_direct"]["erreur"]["code"] == "organe_desactive", e["id"]
        assert ablation["refus_observe"] is True, e["id"]
        route_sans = ablation["route_sans_organe"]
        assert e["id"] in route_sans["candidats_avant"], e["id"]
        if route_sans["ok"]:
            assert route_sans["choix"] and route_sans["choix"] != e["id"], e["id"]
            assert e["id"] not in (route_sans["candidats"] or []), e["id"]
        else:
            assert route_sans["erreur"]["code"] == "organe_desactive", e["id"]
            assert route_sans["candidats"] in (None, []), e["id"]
        ablations += 1
        iso = p["isolation"]
        assert iso["processus_separe"] is True and iso["hors_ligne"] is True, e["id"]
        assert iso["coeur_avant"] == meta["sha256"], e["id"]
        assert iso["coeur_apres"] == meta["sha256"], e["id"]
        assert iso["coeur_inchange"] is True, e["id"]
        assert isinstance(p.get("duree_worker_s"), (int, float)) and p["duree_worker_s"] > 0, e["id"]
    assert sensibles == len(actifs), f"sensibilite {sensibles}/{len(actifs)}"
    assert ablations == len(actifs), f"ablations {ablations}/{len(actifs)}"
    return f"{len(actifs)} preuves ok, sensibilite {sensibles}/{len(actifs)}, ablation de routage {ablations}/{len(actifs)}"


def test_routes_et_types():
    systeme_doc = load(LAB / "systeme.json")
    registre = load(LAB / "registre.json")
    actifs = {e["id"]: e for e in registre["entrees"] if e["statut"] == "actif"}
    routes = systeme_doc["routes"]
    assert set(routes) == set(systeme.CAPACITES), "tables de capacites differentes"
    vus = []
    for capacite, ids in routes.items():
        assert ids, f"capacite non couverte: {capacite}"
        for id_ in ids:
            assert id_ in actifs, f"route vers un organe non actif: {capacite} -> {id_}"
            assert actifs[id_]["capacite"] == capacite
            vus.append(id_)
        assert systeme_doc["types_capacites"][capacite]["entree"]
        assert systeme_doc["types_capacites"][capacite]["sortie"]
        decision = systeme.decision_route(capacite)
        assert decision["ok"] is True and decision["candidats"] == ids and decision["choix"] == ids[0], capacite
    assert sorted(vus) == sorted(actifs), "un organe actif n'est route nulle part ou plusieurs fois"
    assert systeme_doc["capacites_non_couvertes"] == []
    assert systeme_doc["n_actifs"] == len(actifs) == 26
    assert systeme_doc["n_declarees"] == 96
    assert routes["texte.generer"][0] == "s50/qwen3-4b"
    assert routes["code.generer"][0] == "s50/qwen2.5-coder-7b"
    assert routes["securite.filtrer"][0] == "s50/granite-guardian-3.2-5b"
    assert routes["vecteur.texte"][0] == "s50/qwen3-embedding-0.6b"
    assert routes["vecteur.image"][0] == "s50/dinov2-small"
    assert routes["audio.vad"][0] == "s51/silero-vad"
    assert routes["audio.transcription"][0] == "s50/parakeet-tdt-0.6b-v3"
    return f"{len(routes)} capacites couvertes, {len(vus)} organes routes une fois, ordre de priorite verifie"


def test_isolation_statique():
    source_sys = (SCRIPT_DIR / "s54_system.py").read_text(encoding="utf-8")
    source_worker = (SCRIPT_DIR / "s54_worker.py").read_text(encoding="utf-8")
    interdits_sys = re.compile(r"^\s*(?:import|from)\s+(torch|transformers|llama_cpp|onnxruntime|numpy|PIL)\b", re.M)
    assert not interdits_sys.search(source_sys), "l'orchestrateur importe un moteur de modele"
    assert "import torch" not in source_sys and "from transformers" not in source_sys
    assert not re.search(r"^\s*(?:import|from)\s+s54_system\b", source_worker, re.M), "le worker importe l'orchestrateur"
    for motif in ("production.pt", "s40/core", "data/lab/s40", "write_text", "write_bytes", ".write("):
        assert motif not in source_worker, f"motif interdit dans le worker: {motif}"
    assert "run_audio_whisper" not in source_worker, "handler whisper mort encore present"
    assert "audio_whisper" not in source_sys
    assert "HF_HUB_OFFLINE" in source_worker and "TRANSFORMERS_OFFLINE" in source_worker
    assert "local_files_only=True" in source_worker
    for option in ("--all", "--route", "--appel", "--desactiver", "--reactiver"):
        assert option in source_sys, f"option CLI absente: {option}"
    return "orchestrateur sans moteur, worker sans ecriture ni coeur, offline forke, code mort whisper retire"


def test_appels_reels_orchestrateur():
    # 1. appel direct d'un organe leger : silero-vad (audio.vad)
    rep = systeme.appel_organe("s51/silero-vad", {"audio": "parole"})
    assert rep["ok"] is True, rep
    assert rep["schema"] == "numenia.s54.appel/1"
    assert rep["organe"]["capacite"] == "audio.vad"
    assert rep["entree"]["type"] == "audio.wav/1" and rep["sortie"]["type"] == "probabilite/1"
    assert rep["sortie"]["valeur"]["prob_max"] > 0.5, rep["sortie"]
    assert rep["isolation"]["processus_separe"] is True and rep["isolation"]["hors_ligne"] is True
    assert rep["isolation"]["coeur_inchange"] is True
    assert "S54_RESULT" not in json.dumps(rep)
    # 2. ablation de routage sans charger de modele
    rep_off = systeme.appel_organe("s51/silero-vad", {"audio": "parole"}, desactives={"s51/silero-vad"})
    assert rep_off["ok"] is False and rep_off["erreur"]["code"] == "organe_desactive", rep_off
    rep_route_off = systeme.route("audio.vad", {"audio": "silence"}, desactives={"s51/silero-vad"})
    assert rep_route_off["ok"] is False and rep_route_off["erreur"]["code"] == "organe_desactive", rep_route_off
    # 3. route audio.vad -> silero-vad
    rep2 = systeme.route("audio.vad", {"audio": "silence"})
    assert rep2["ok"] is True and rep2["route"]["choix"] == "s51/silero-vad", rep2
    assert rep2["sortie"]["valeur"]["prob_max"] < 0.5, rep2["sortie"]
    # 4. route texte.generer -> qwen3-4b (vrai appel GGUF)
    rep3 = systeme.route("texte.generer", "Quelle est la capitale de la France ? Reponds en un seul mot.")
    assert rep3["ok"] is True, rep3
    assert rep3["route"]["choix"] == "s50/qwen3-4b", rep3.get("route")
    texte = rep3["sortie"]["valeur"]["texte"]
    assert isinstance(texte, str) and len(texte.strip()) > 0
    assert rep3["isolation"]["coeur_inchange"] is True
    # 5. refus types
    r_inc = systeme.appel_organe("s50/inexistant")
    assert r_inc["ok"] is False and r_inc["erreur"]["code"] == "organe_inconnu"
    registre = load(LAB / "registre.json")
    enseignant = next(e["id"] for e in registre["entrees"] if e["statut"] == "enseignant")
    r_non = systeme.appel_organe(enseignant)
    assert r_non["ok"] is False and r_non["erreur"]["code"] == "organe_non_actif"
    non_exec = next(e["id"] for e in registre["entrees"] if e["statut"] == "organe_non_execute")
    r_non2 = systeme.appel_organe(non_exec)
    assert r_non2["ok"] is False and r_non2["erreur"]["code"] == "organe_non_actif"
    r_cap = systeme.route("capacite.inexistante", "x")
    assert r_cap["ok"] is False and r_cap["erreur"]["code"] == "capacite_inconnue"
    # 6. entrees invalides : refus avant tout worker
    entrees_invalides = [
        ("s51/silero-vad", {}),
        ("s51/silero-vad", {"audio": 5}),
        ("s50/qwen3-embedding-0.6b", {"textes": 5}),
        ("s50/qwen3-embedding-0.6b", {"textes": []}),
        ("s50/qwen3-4b", {"prompt": "   "}),
        ("s50/qwen3-4b", {"prompt": "ok", "max_tokens": 0}),
        ("s50/clap-htsat", {"audio": "parole", "labels": "pas une liste"}),
        ("s50/siglip2-so400m", {"image": "synthetic:formes", "textes": []}),
    ]
    for id_, entree in entrees_invalides:
        refus = systeme.appel_organe(id_, entree)
        assert refus["ok"] is False and refus["erreur"]["code"] == "entree_invalide", (id_, entree, refus.get("erreur"))
    return (
        f"silero parole {rep['sortie']['valeur']['prob_max']} / silence {rep2['sortie']['valeur']['prob_max']} ; "
        f"qwen3-4b -> {texte[:60]!r} ; refus types et 8 entrees invalides verifies"
    )


def test_cli():
    cmd = [sys.executable, str(SCRIPT_DIR / "s54_system.py")]

    def run(*args):
        return subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT), timeout=60)

    liste = run("--liste")
    assert liste.returncode == 0 and "actifs 26" in liste.stdout, liste.stdout[:200] + liste.stderr[:200]
    refus = run("--appel", "s50/inexistant", "--json")
    assert refus.returncode == 1, refus.returncode
    blob = json.loads(refus.stdout)
    assert blob["ok"] is False and blob["erreur"]["code"] == "organe_inconnu"
    # Ablation persistante reelle via CLI : organe seul sur sa capacite -> refus type.
    try:
        off = run("--desactiver", "s51/silero-vad")
        assert off.returncode == 0 and "organe_desactive" in off.stdout, off.stdout + off.stderr
        route_off = run("--route", "audio.vad", "--entree", "silence", "--json")
        assert route_off.returncode == 1, route_off.stdout[:200]
        blob_off = json.loads(route_off.stdout)
        assert blob_off["ok"] is False and blob_off["erreur"]["code"] == "organe_desactive", blob_off
        appel_off = run("--appel", "s51/silero-vad", "--json")
        assert appel_off.returncode == 1 and json.loads(appel_off.stdout)["erreur"]["code"] == "organe_desactive"
        # Organe avec repli : le routage passe au suivant.
        off2 = run("--desactiver", "s50/qwen3-4b")
        assert off2.returncode == 0 and "s51/phi-4-mini" in off2.stdout, off2.stdout + off2.stderr
        assert systeme.decision_route("texte.generer")["choix"] == "s51/phi-4-mini"
        assert systeme.decision_route("texte.generer", desactives={"s51/phi-4-mini"})["choix"] == "s50/gemma-4-12b"
    finally:
        run("--reactiver", "s50/qwen3-4b")
        run("--reactiver", "s51/silero-vad")
    doc = load(LAB / "systeme.json")
    assert doc.get("desactives") == [], f"desactives non vide apres reactivation: {doc.get('desactives')}"
    assert systeme.decision_route("audio.vad")["choix"] == "s51/silero-vad"
    assert systeme.decision_route("texte.generer")["choix"] == "s50/qwen3-4b"
    return "CLI --liste, refus inconnu, --desactiver/--reactiver persistants (refus seul ou repli) verifies"


def test_documents_source():
    attendus = ["registre.json", "registre.md", "systeme.json", "plan.md", "rapport.md", "verdicts.md", "budget.json"]
    for nom in attendus:
        path = LAB / nom
        assert path.exists() and path.stat().st_size > 200, f"absent ou vide: {nom}"
    registre = load(LAB / "registre.json")
    actifs = [e["id"] for e in registre["entrees"] if e["statut"] == "actif"]
    preuves = list((LAB / "preuves").glob("*.json"))
    assert len(preuves) == len(actifs) == 26, f"preuves={len(preuves)} actifs={len(actifs)}"
    echecs = list((LAB / "preuves" / "echecs").glob("*.json"))
    assert len(echecs) == 1 and echecs[0].name == "s52-qwen2.5-7b-abliterated.json", f"echecs={echecs}"
    echec = load(echecs[0])
    assert echec.get("ok") is False and "Q4_0_4_4" in json.dumps(echec.get("erreur")) or "Failed to load" in json.dumps(echec.get("erreur"))
    md = (LAB / "registre.md").read_text(encoding="utf-8")
    assert "Organes declares non executes (24)" in md, "titre non executes faux dans registre.md"
    assert "Enseignants (26)" in md and "Reserves (20)" in md
    assert md.count("| oui | oui |") == 26, f"lignes actives oui|oui = {md.count('| oui | oui |')} au lieu de 26"
    for id_ in actifs:
        assert f"`{id_}`" in md, f"organe actif absent de registre.md: {id_}"
    return f"{len(attendus)} fichiers, registre.md avec 26 lignes actives oui|oui, 26 preuves + 1 echec conserve"


def test_non_fusion_documentee():
    verdicts = (LAB / "verdicts.md").read_text(encoding="utf-8")
    rapport = (LAB / "rapport.md").read_text(encoding="utf-8")
    plan = (LAB / "plan.md").read_text(encoding="utf-8")
    for texte in (verdicts, rapport, plan):
        assert "fusion" in texte.lower()
        assert "aucune fusion de poids" in texte.lower() or "n'est pas une fusion de poids" in texte.lower()
    assert "section 5.4" in rapport and "section 5.4" in verdicts
    assert "26 organes" in verdicts and "24 organes" in verdicts and "26 enseignants" in verdicts and "20 reserves" in verdicts
    assert "26 organes actifs" in rapport and "24 organes" in rapport and "26/26" in rapport
    assert "Inchange : True" in rapport
    assert "24 organes non executes" in plan
    assert "ablation de routage" in rapport
    readme = ROOT / "Model" / "README.md"
    if readme.exists():
        contenu = readme.read_text(encoding="utf-8")
        assert "S54" in contenu and "26 organes" in contenu, "ligne S54 absente ou incomplete dans Model/README.md"
    return "rapport, verdicts, plan, registre.md et README : 96 declarations, 26 actifs, 24 bloques, 0 fusion, section 5.4"


def test_runtime_absent_et_nettoyage():
    original_python_pour = systeme._python_pour

    def boom(spec):
        raise RuntimeError("runtime de test absent")

    systeme._python_pour = boom
    try:
        worker = systeme.executer_worker(systeme.SPECS_BY_ID["s50/qwen3-4b"], {})
    finally:
        systeme._python_pour = original_python_pour
    assert worker["ok"] is False and worker["erreur"]["type"] == "RuntimeAbsent", worker
    cache_avant = dict(systeme._RUNTIME_CACHE)
    systeme._RUNTIME_CACHE.clear()
    systeme._RUNTIME_CACHE.update({"disponible": False, "python": None, "llama_cpp": None, "source": "test"})
    try:
        rep = systeme.appel_organe("s50/qwen3-4b", {"prompt": "Que dit Paris ?"})
        assert rep["ok"] is False and rep["erreur"]["code"] == "runtime_absent", rep
    finally:
        systeme._RUNTIME_CACHE.clear()
        systeme._RUNTIME_CACHE.update(cache_avant)
    assert "s52/qwen2.5-7b-abliterated" not in systeme.SPECS_BY_ID
    registre = load(LAB / "registre.json")
    entree = next(e for e in registre["entrees"] if e["id"] == "s52/qwen2.5-7b-abliterated")
    assert entree["statut"] == "organe_non_execute" and "Q4_0_4_4" in entree["motif"]
    return "runtime GGUF absent -> refus runtime_absent sans traceback ; worker -> RuntimeAbsent ; qwen2.5-7b non execute"


def main() -> int:
    tests = [
        ("T54-1", "Registre unique des 96 declarations", test_registre_96),
        ("T54-2", "Portes, manifestes, loi 9 et coeur S40 inchange", test_portes_et_coeur),
        ("T54-3", "Preuves d'appel, ablation de routage, isolation", test_preuves_et_ablation),
        ("T54-4", "Routes, capacites, ordre de priorite et types", test_routes_et_types),
        ("T54-5", "Isolation statique orchestrateur / worker", test_isolation_statique),
        ("T54-6", "Appels reels via l'orchestrateur, refus types et entrees invalides", test_appels_reels_orchestrateur),
        ("T54-7", "CLI : liste, refus, desactivation et reactivation persistantes", test_cli),
        ("T54-8", "Fichiers, registre.md coherent, preuves et echec conserve", test_documents_source),
        ("T54-9", "Documents, plan et non-fusion", test_non_fusion_documentee),
        ("T54-10", "Runtime absent et classement de l'echec Q4_0_4_4", test_runtime_absent_et_nettoyage),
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
        "schema": "numenia.s54.tests/1",
        "date": datetime.now(timezone.utc).date().isoformat(),
        "total": len(resultats),
        "passed": passed,
        "failed": len(resultats) - passed,
        "tests": resultats,
    }
    RESULTATS.parent.mkdir(parents=True, exist_ok=True)
    RESULTATS.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"suite S54 : {passed}/{len(resultats)} tests passes")
    return 0 if passed == len(resultats) else 1


if __name__ == "__main__":
    raise SystemExit(main())
