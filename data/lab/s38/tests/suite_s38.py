#!/usr/bin/env python3
"""S38 — suite de tests des juges pré-enregistrés.

Chaque test construit un cerveau neuf dans un dossier temporaire (mémoire
fusionnée, journal et défauts isolés), mesure, puis écrit son JSON et son
budget.  Aucun test ne réutilise une fusion précédente.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import torch  # noqa: E402

from mycelia.assembly import (  # noqa: E402
    AssembledNumenia,
    LabeledEdge,
    MemoryStore,
)
from mycelia.b4 import GraftSpec, OrganOrigin  # noqa: E402
from mycelia.brain import Brain  # noqa: E402

LAB = ROOT / "data" / "lab" / "s38"
TESTS = LAB / "tests"
BUDGET = LAB / "budget.json"
BIRTH = LAB / "memoire-naissance.json"
SEED = 42


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def save_json(path: Path, blob) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def record_budget(test_id: str, measure: dict) -> None:
    blob = json.loads(BUDGET.read_text(encoding="utf-8"))
    for item in blob["tests"]:
        if item["id"] == test_id:
            item["mesure"] = measure
            item["statut"] = "execute" if measure.get("ok") else "ecarte"
            break
    blob["etat"] = "execution_en_cours"
    save_json(BUDGET, blob)


def core_signature(brain) -> str:
    digest = hashlib.sha256()
    for name, tensor in sorted(brain.state_dict().items()):
        digest.update(name.encode("utf-8"))
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def build_engine(tmp: Path) -> AssembledNumenia:
    fused = tmp / "memoire-fusionnee.json"
    fused.write_text('{"schema": "test", "edges": []}\n', encoding="utf-8")
    return AssembledNumenia.from_artifacts(
        fused_path=fused,
        journal_path=tmp / "journal.json",
        defects_path=tmp / "defauts.json",
        brain_nodes=64,
    )


def base_result(test: str, title: str, judge: str, floor: dict, **extra) -> dict:
    blob = {
        "schema": "numenia.s38.test/1",
        "test": test,
        "titre": title,
        "juge": judge,
        "quand": now(),
        "graine": SEED,
        "plancher_1418": floor,
    }
    blob.update(extra)
    return blob


def finish(test: str, title: str, judge: str, floor: dict, *, verdict: str, raison: str,
           started: float, params: int, **extra) -> dict:
    elapsed = time.perf_counter() - started
    blob = base_result(test, title, judge, floor, **extra)
    blob.update(
        {
            "verdict": verdict,
            "raison": raison,
            "budget_mesure": {
                "secondes": round(elapsed, 3),
                "pas": 0,
                "parametres": int(params),
                "telecharges_octets": 0,
            },
        }
    )
    save_json(TESTS / f"{test.lower().replace('-', '_')}.json", blob)
    record_budget(
        test,
        {
            "ok": verdict != "ÉCARTÉE",
            "secondes": round(elapsed, 3),
            "pas": 0,
            "parametres": int(params),
            "telecharges_octets": 0,
        },
    )
    print(test, verdict, raison)
    return blob


def facts() -> list[tuple[str, str, str, str]]:
    return [
        ("je m'appelle Alex", "comment je m'appelle ?", "Alex", "nom"),
        ("mon chat s'appelle Fermion", "comment s'appelle mon chat ?", "Fermion", "chat"),
        ("ma couleur préférée est le bleu", "quelle est ma couleur préférée ?", "le bleu", "couleur"),
    ]


def learn_three(sandbox) -> list[dict]:
    out = []
    for text, _question, _value, _label in facts():
        out.append(sandbox.learn(text))
    return out


def original_answers(engine: AssembledNumenia) -> list[str]:
    return [engine.ask_original(question)["answer"] for _text, question, _value, _label in facts()]


def test_0_assembly() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        records = engine.installations
        for record in records:
            if record.get("etat") != "installée_et_plancher_tenu":
                raise AssertionError(f"greffe non verte : {record}")
            if record.get("plancher", {}).get("justes") != 1418:
                raise AssertionError(f"plancher de greffe cassé : {record}")
        signatures = {}
        before = core_signature(engine.brain)
        for name in list(engine.registry.installed):
            spec = engine.registry.installed[name]
            engine.registry.uninstall(engine.brain, name)
            signatures[name] = core_signature(engine.brain) == before
            engine.registry.install(
                engine.brain,
                GraftSpec(name, spec.graft, spec.origin),
                floor_check=engine.floor,
            )
        b4 = engine.brain.b4_status()
        after = core_signature(engine.brain)
        class _BoomFloor:
            def __call__(self):
                raise RuntimeError("plancher boom")

        class _NoneFloor:
            def __call__(self):
                return None

        fail_closed = False
        try:
            engine.registry.install(
                engine.brain,
                GraftSpec("test-fail-closed", object(), OrganOrigin("test", "test")),
                floor_check=_BoomFloor(),
            )
        except RuntimeError:
            fail_closed = (
                "test-fail-closed" not in engine.registry.installed
                and all(row["nom"] != "test-fail-closed" for row in engine.brain.b4_status())
                and engine.registry.history[-1]["etat"] == "retirée"
            )
        none_closed = False
        try:
            engine.registry.install(
                engine.brain,
                GraftSpec("test-none-floor", object(), OrganOrigin("test", "test")),
                floor_check=_NoneFloor(),
            )
        except TypeError:
            none_closed = (
                "test-none-floor" not in engine.registry.installed
                and all(row["nom"] != "test-none-floor" for row in engine.brain.b4_status())
                and engine.registry.history[-1]["etat"] == "retirée"
            )
        from scripts.s38_server import startup_gate

        gate_bad_floor = startup_gate({"floor": {"justes": 1417, "tenu": False}}, records)
        gate_bad_grafts = startup_gate({"floor": {"justes": 1418, "tenu": True}}, records[:4])
        gate_good = startup_gate({"floor": {"justes": 1418, "tenu": True}}, records)
        gate_refuses = (
            gate_bad_floor[0] is False
            and gate_bad_grafts[0] is False
            and gate_good[0] is True
        )
        ok = (
            len(records) == 5
            and floor["justes"] == 1418
            and len(b4) == 5
            and all(signatures.values())
            and after == before
            and isinstance(engine, Brain)
            and fail_closed
            and none_closed
            and gate_refuses
        )
        result = finish(
            "T38-0",
            "Assemblage B4 — cinq greffes, plancher après chacune",
            "5 planchers 1418, 5 greffes réversibles, state_dict du noyau inchangé",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="5/5 greffes et 5/5 planchers ; retrait sans modification du noyau"
            if ok else "une greffe ou un retrait a échoué",
            started=started,
            params=engine.cortex.n_parameters + sum(p.numel() for p in engine.brain.parameters()),
            greffes=records,
            b4=b4,
            reversibilite=signatures,
            noyau_signature_avant=before,
            noyau_signature_apres=after,
            assemblage_est_brain=isinstance(engine, Brain),
            fail_closed=fail_closed,
            none_floor_fail_closed=none_closed,
            gate_refuses=gate_refuses,
        )
        # Le budget de l'assemblage inclut l'entraînement réel du cortex, pas
        # seulement les cinq greffes.  Le temps de greffes reste séparé.
        report = json.loads((LAB / "assembly-report.json").read_text(encoding="utf-8"))
        train = float(report["budget_mesure"]["secondes"])
        result["budget_mesure"] = {
            "secondes": round(result["budget_mesure"]["secondes"] + train, 3),
            "assemblage_greffes_secondes": result["budget_mesure"]["secondes"],
            "entrainement_cortex_secondes": round(train, 3),
            "pas": int(report["cortex"]["pas"]),
            "parametres": result["budget_mesure"]["parametres"],
            "telecharges_octets": 0,
            "note": "inclut l'entraînement du cortex ; temps de greffes conservé séparément",
        }
        save_json(TESTS / "t38_0.json", result)
        record_budget(
            "T38-0",
            {
                "ok": result["verdict"] != "ÉCARTÉE",
                "secondes": result["budget_mesure"]["secondes"],
                "pas": int(report["cortex"]["pas"]),
                "parametres": result["budget_mesure"]["parametres"],
                "telecharges_octets": 0,
            },
        )
        return result


def test_1_floor() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        ok = floor["justes"] == 1418 and floor["n"] == 1418 and floor["tenu"]
        return finish(
            "T38-1",
            "Plancher d'identité 1 418",
            "1418 réponses exactement, aucune perte tolérée",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="1418/1418 réponses intactes" if ok else f"{floor['justes']}/1418",
            started=started,
            params=0,
            vocabulaire=engine.tokenizer.vocab_size,
            fusions=len(engine.tokenizer.merges),
        )


def test_2_native() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        sandbox = engine.open_session()
        response = sandbox.ask("qui es-tu ?")
        status = engine.status()
        ok = (
            engine.identity.name in response["answer"]
            and response["origin"] == "identité (self.json, aucun system prompt)"
            and status["no_system_prompt"] is True
            and status["external_weights"] == 0
        )
        return finish(
            "T38-2",
            "Nativité sans system prompt",
            "nom de self.json dans la réponse, origine identité, aucun system prompt",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="réponse native, origine identité, aucun system prompt"
            if ok else "nativité ou origine non conforme",
            started=started,
            params=0,
            reponse=response,
            statut=status,
        )


def test_3_local_write() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        sandbox = engine.open_session()
        latencies = []
        for text, _question, _value, _label in facts():
            before = time.perf_counter()
            sandbox.learn(text)
            latencies.append((time.perf_counter() - before) * 1000.0)
        hits = [sandbox.ask(question) for _text, question, _value, _label in facts()]
        expected = [value for _text, _question, value, _label in facts()]
        copy_ok = all(hit["answer"] == value for hit, value in zip(hits, expected))
        before_original = original_answers(engine)
        original_zero = all(answer != value for answer, value in zip(before_original, expected))
        median = statistics.median(latencies)
        ok = (
            len(sandbox.new_edges) == 3
            and copy_ok
            and original_zero
            and len(sandbox.new_edges) <= 64
            and median <= 5.0
        )
        verdict = "FERME" if ok else ("RÉSERVE" if copy_ok and median > 5.0 else "ÉLIMINÉ")
        return finish(
            "T38-3",
            "Écriture locale B3",
            "copie 3/3, original 0/3, <=64 connexions, latence médiane <=5 ms",
            floor,
            verdict=verdict,
            raison=f"3/3 copie, original 0/3, {median:.3f} ms, {len(sandbox.new_edges)} connexions"
            if ok else "écriture locale non conforme",
            started=started,
            params=0,
            latences_ms=latencies,
            mediane_ms=median,
            connexions=[edge.to_dict() for edge in sandbox.new_edges],
            reponses_copie=hits,
            reponses_original_avant=before_original,
            original_zero=original_zero,
        )


def test_4_origin() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        sandbox = engine.open_session()
        learn_three(sandbox)
        base_questions = [("où est le père ?", "monde S27"), ("le père dort quand ?", "monde S27"), ("que porte le père ?", "monde S27")]
        local_questions = [(question, "conversation du") for _text, question, _value, _label in facts()]
        checks = []
        for question, expected_origin in base_questions + local_questions:
            answer = sandbox.ask(question)
            checks.append(
                {
                    "question": question,
                    "origin": answer["origin"],
                    "attendu": expected_origin,
                    "ok": expected_origin in answer["origin"],
                }
            )
        birth = sandbox.ask("quel est ton génome ?")
        unknown = sandbox.ask("quel est le numéro de la porte de Xylos ?")
        typo_session = engine.open_session()
        typo_learn = typo_session.learn("je m’appelle Alex")
        typo_answer = typo_session.ask("comment je m'appelle ?")
        checks.append({"question": "génome", "origin": birth["origin"], "attendu": "PLANTÉ", "ok": "PLANTÉ" in birth["origin"]})
        checks.append(
            {
                "question": "inconnu",
                "origin": unknown["origin"],
                "attendu": "aucune mémoire inventée",
                "ok": unknown["memory"] is False,
            }
        )
        checks.append(
            {
                "question": "apostrophe typographique",
                "origin": typo_answer["origin"],
                "attendu": "Alex appris avec ’",
                "ok": typo_learn["appris"] == 1
                and typo_answer["answer"] == "Alex"
                and "conversation du" in typo_answer["origin"],
            }
        )
        ok = all(check["ok"] for check in checks)
        return finish(
            "T38-4",
            "Réponse d'origine",
            "6/6 origines correctes, aucune mémoire inventée",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison=f"{sum(check['ok'] for check in checks)}/{len(checks)} origines correctes"
            if ok else "une origine est vide ou inventée",
            started=started,
            params=0,
            verifications=checks,
            naissance=birth,
            inconnu=unknown,
            apostrophe_typographique={"learn": typo_learn, "answer": typo_answer},
        )


def test_5_fusion() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        sandbox = engine.open_session()
        learn_three(sandbox)
        before_count = len(engine.base_store)
        before_core = core_signature(engine.brain)
        before_identity = engine.identity_hash()
        proposal = sandbox.propose()
        entry = sandbox.commit("oui")
        expected = [value for _text, _question, value, _label in facts()]
        after = [engine.ask_original(question) for _text, question, _value, _label in facts()]
        labels_ok = all(
            hit["origin"].startswith("conversation du") for hit in after
        )
        ok = (
            proposal["delta"] == 3
            and proposal["tests"]["tenu"]
            and entry["statut"] == "fusionnee"
            and entry["nb_connexions_transferees"] == 3
            and [hit["answer"] for hit in after] == expected
            and labels_ok
            and len(engine.base_store) == before_count + 3
            and core_signature(engine.brain) == before_core
            and engine.identity_hash() == before_identity
            and sandbox._destroyed
            and sandbox.local is None
            and len(engine.journal.read()["entries"]) == 1
        )
        return finish(
            "T38-5",
            "Cycle complet de fusion",
            "delta 3, verdict oui, original 3/3, étiquettes, copie détruite",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="3/3 rappel original, 3 transférées, noyau et identité intacts"
            if ok else "le cycle de fusion n'a pas tenu",
            started=started,
            params=0,
            proposition=proposal,
            entree=entry,
            original_apres=after,
            base_avant=before_count,
            base_apres=len(engine.base_store),
            noyau_signature_avant=before_core,
            noyau_signature_apres=core_signature(engine.brain),
        )


def test_6_refusal() -> dict:
    started = time.perf_counter()
    def refusal_case(kind: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp2:
            engine2 = build_engine(Path(tmp2))
            sandbox2 = engine2.open_session()
            if kind != "vide":
                learn_three(sandbox2)
            before = engine2.base_store.hash()
            if kind == "vide":
                pass
            elif kind == "rappel":
                # La copie perd ses connexions : le rappel ne peut plus prouver
                # le delta, le prétest doit refuser, l'original rester intact.
                sandbox2.local.edges.clear()
            elif kind == "ecriture":
                def _boom(path=None):
                    raise OSError("disque simulé")

                engine2.save_fused = _boom
            else:
                # Plancher simulé à 1 417 : le refus doit être aussi net qu'un
                # plancher réellement cassé, sans toucher le noyau.
                engine2.floor = lambda: {
                    "n": 1418,
                    "justes": 1417,
                    "tenu": False,
                    "pertes": ["plancher simulé"],
                }
            entry2 = sandbox2.commit("oui")
            defects2 = json.loads(
                engine2.journal.defects_path.read_text(encoding="utf-8")
            )["defauts"]
            return {
                "branche": kind,
                "statut": entry2["statut"],
                "transferees": entry2["nb_connexions_transferees"],
                "original_intact": engine2.base_store.hash() == before,
                "copie_detruite": sandbox2._destroyed and sandbox2.local is None,
                "defaut_note": len(defects2) == 1,
            }

    branches = [
        refusal_case("rappel"),
        refusal_case("plancher"),
        refusal_case("ecriture"),
        refusal_case("vide"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        sandbox = engine.open_session()
        learn_three(sandbox)
        before_base = engine.base_store.hash()
        before_identity = engine.identity_hash()
        sandbox.new_edges[0].label = "poids anonyme sans origine"
        entry = sandbox.commit("oui")
        expected = [value for _text, _question, value, _label in facts()]
        after = original_answers(engine)
        journal = engine.journal.read()["entries"]
        defects = json.loads(engine.journal.defects_path.read_text(encoding="utf-8"))["defauts"]
        ok = (
            entry["statut"] == "refusee_automatiquement"
            and entry["nb_connexions_transferees"] == 0
            and all(answer != value for answer, value in zip(after, expected))
            and engine.base_store.hash() == before_base
            and engine.identity_hash() == before_identity
            and len(journal) == 1
            and journal[0]["statut"] == "refusee_automatiquement"
            and len(defects) == 1
            and sandbox._destroyed
            and all(
                row["statut"] == "refusee_automatiquement"
                and row["transferees"] == 0
                and row["original_intact"]
                and row["copie_detruite"]
                and row["defaut_note"]
                for row in branches
            )
        )
        return finish(
            "T38-6",
            "Refus automatique, original intact",
            "étiquette corrompue, 0 transfert, base et identité inchangées, défaut noté",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="0 transfert, hashes inchangés, défaut et journal présents"
            if ok else "le refus n'a pas laissé l'original intact",
            started=started,
            params=0,
            entree=entry,
            original_apres=after,
            base_hash_avant=before_base,
            base_hash_apres=engine.base_store.hash(),
            journal=journal,
            defauts=defects,
            branches=branches,
        )


def test_7_no_verdict() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        sandbox = engine.open_session()
        learn_three(sandbox)
        before_base = engine.base_store.hash()
        proposal = sandbox.propose()
        no_verdict = original_answers(engine)
        invalid_raised = False
        try:
            sandbox.commit("peut-être")
        except ValueError:
            invalid_raised = True
        after_invalid = engine.base_store.hash()
        entry = sandbox.commit("non")
        after_non = original_answers(engine)
        journal = engine.journal.read()["entries"]
        ok = (
            proposal["fusion_effectuee"] is False
            and invalid_raised
            and after_invalid == before_base
            and entry["statut"] == "refusee_par_commanditaire"
            and entry["nb_connexions_transferees"] == 0
            and after_non == no_verdict
            and engine.base_store.hash() == before_base
            and not any(item["statut"] == "fusionnee" for item in journal)
            and sandbox._destroyed
        )
        return finish(
            "T38-7",
            "Jamais de fusion sans verdict",
            "proposition sans verdict, verdict invalide refusé, verdict non -> 0 transfert",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="aucune fusion sans oui explicite ; verdict invalide refusé"
            if ok else "un chemin a fusionné sans verdict",
            started=started,
            params=0,
            proposition=proposal,
            reponses_sans_verdict=no_verdict,
            verdict_invalide_leve=invalid_raised,
            entree_non=entry,
            journal=journal,
        )


def test_9_birth() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_engine(Path(tmp))
        floor = engine.floor()
        birth = [edge for edge in engine.base_store.edges if edge.kind == "birth"]
        labels = [edge.label for edge in birth]
        answer = engine.open_session().ask("quel est ton génome ?")
        ok = len(birth) == 10 and labels == ["PLANTÉ"] * 10 and "PLANTÉ" in answer["origin"]
        return finish(
            "T38-9",
            "Dix souvenirs de naissance",
            "10 connexions birth, label PLANTÉ, présentes avant conversation",
            floor,
            verdict="FERME" if ok else "ÉCARTÉE",
            raison="10/10 souvenirs PLANTÉ" if ok else f"{len(birth)} souvenirs, labels {set(labels)}",
            started=started,
            params=0,
            naissance=[edge.to_dict() for edge in birth],
            reponse=answer,
        )


def main() -> int:
    TESTS.mkdir(parents=True, exist_ok=True)
    for function in (
        test_0_assembly,
        test_1_floor,
        test_2_native,
        test_3_local_write,
        test_4_origin,
        test_5_fusion,
        test_6_refusal,
        test_7_no_verdict,
        test_9_birth,
    ):
        try:
            function()
        except Exception as exc:  # noqa: BLE001 - un test qui casse est un résultat
            test = function.__name__.split("_")[1]
            save_json(
                TESTS / f"t38_{test}.json",
                {
                    "schema": "numenia.s38.test/1",
                    "test": f"T38-{test}",
                    "verdict": "ÉCARTÉE",
                    "raison": f"{type(exc).__name__}: {exc}",
                    "quand": now(),
                    "limites": ["le test a levé avant de mesurer ; rien n'est maquillé"],
                },
            )
            print("T38-" + test, "ÉCARTÉE", type(exc).__name__, exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
