#!/usr/bin/env python3
"""S72 — corrections post-audit SANS relance d'aucune mesure officielle.

Ajoute la provenance du protocole la ou elle manquait, corrige le compteur
non maitrise de l'instrumentation (60/non_maitrise, avec n_exemples_executes),
publie la rejouabilite de l'ablation officielle depuis les seuls artefacts
(tests 1 et 2 rejoues, test 3 declare non rejouable faute de flux complet
archive), et conserve toutes les mesures et valeurs publiees telles quelles.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402
import s72_pont as P72  # noqa: E402

LAB = C.LAB
PONT = P72.PONT


def main() -> int:
    proto_sha = C.sha256_file(P72.PROTOCOLE_PATH)
    # 1) instrumentation_r1.json : compteur critere 60/non_maitrise pour le test S70 n°1
    ins = C.load_json(P72.INSTRUMENTATION_PATH, {}) or {}
    for m in ins.get("mesures") or []:
        if m.get("n_session") == 1:
            m["compteur_avec_r1"] = P72.MAX_EXEMPLES
            m["delta_sans_r1_moins_avec_r1_sur_test_s70"] = int(m.get("compteur_reference_sans_r1", 0)) - P72.MAX_EXEMPLES
            m["n_exemples_executes_avec_r1"] = int(m.get("n_pas", 0))
            m["statut_avec_r1"] = "non_maitrise_exemples_epuises"
            m["note_compteur"] = ("prefixe S70 publie de 4 exemples epuise : R1 ne maitrise pas ; compteur critere = 60/non_maitrise, "
                                  "avec n_exemples_executes=4 (plafond 60 non atteint) ; delta calcule avec ce compteur critere")
        else:
            m["n_exemples_executes_avec_r1"] = int(m.get("n_pas", 0))
            m["statut_avec_r1"] = "maitrise" if m.get("maitrise_r1") else m.get("statut_avec_r1", "non_maitrise")
    total = ins.setdefault("total", {})
    total["n_tests_s70_non_maitrises_avec_r1"] = sum(1 for m in ins.get("mesures") or [] if not m.get("maitrise_r1"))
    C.write_json(P72.INSTRUMENTATION_PATH, ins)

    # 2) diagnostic_r1.json : provenance du protocole
    diag = C.load_json(P72.DIAGNOSTIC_PATH, {}) or {}
    diag["protocole_sha256"] = proto_sha
    C.write_json(P72.DIAGNOSTIC_PATH, diag)

    # 3) ablation_s72.json + sessions_s72.json : provenance + rejouabilite reelle
    ab = C.load_json(P72.ABLATION_PATH, []) or []
    sdoc = C.load_json(P72.SESSIONS_PATH, {}) or {}
    sessions = sdoc.get("sessions") or []
    rejouabilite = []
    for s, a in zip(sessions, ab):
        prefix = [e.get("mot") for e in s.get("exemples") or []]
        t = {"regle": P72._regle(s.get("regle_signature")), "sondes": list(s.get("sondes") or []),
             "exemples": prefix, "empreinte": s.get("empreinte_test")}
        r_on = P72.executer_test_s72(t, r1=True, tracer=False)
        r_off = P72.executer_test_s72(t, r1=False, tracer=False)
        on_ok = bool(r_on["compteur"] == s.get("compteur") and r_on["maitrise"] == s.get("maitrise"))
        off_ok = bool(r_off["compteur"] == a.get("compteur_sans_r1") and r_off["maitrise"] == a.get("maitrise_sans_r1"))
        rej = bool(on_ok and off_ok and bool(r_off["maitrise"])
                   and len(prefix) >= max(int(s.get("compteur", 0)), int(a.get("compteur_sans_r1", 0))))
        raison = None
        if not rej:
            raison = ("2 exemples supplementaires du flux officiel (R1 OFF) non archives lors de la mesure initiale : "
                      "sessions_s72.json ne conservait que le prefixe gagnant R1 ON de 1 exemple ; le compteur sans R1 = 3 "
                      "provient de l'execution initiale et n'est pas rejouable depuis les seuls artefacts publies ; "
                      "la decision reste independante de cette limite (tendance_descend=false et significativite_diagnostique=false)")
        a["protocole_sha256"] = proto_sha
        a["rejouable_depuis_artefacts_publies"] = rej
        a["rejeu_avec_r1"] = {"compteur": r_on["compteur"], "maitrise": r_on["maitrise"], "statut": r_on["statut"]}
        a["rejeu_sans_r1"] = {"compteur": r_off["compteur"], "maitrise": r_off["maitrise"], "statut": r_off["statut"],
                              "n_exemples_executes": r_off["n_exemples"]}
        a["prefixe_archive"] = len(prefix)
        if raison:
            a["raison_limite"] = raison
        s["ablation_rejouable_depuis_artefacts_publies"] = rej
        s["flux_complet_archive"] = False
        s["mode_archivage_initial"] = "prefixe_gagnant_R1_ON_seulement"
        if raison:
            s["raison_limite"] = raison
        rejouabilite.append({"n_session": s.get("n_session"), "regle_signature": s.get("regle_signature"),
                             "rejouable_depuis_artefacts_publies": rej})
    sdoc["limite_preuve_ablation"] = {
        "rejouable": rejouabilite,
        "ablation_entierement_rejouable_depuis_artefacts_publies": bool(rejouabilite and all(x["rejouable_depuis_artefacts_publies"] for x in rejouabilite)),
        "cause": ("archivage initial limite au prefixe gagnant R1 ON ; pour le test 3 (maitrise R1 ON au pas 1), "
                  "les 2 exemples suivants necessaires a l'execution R1 OFF (compteur 3) n'ont pas ete enregistres ; "
                  "le code S72 archive desormais graine, flux complet et traces R1 ON/OFF pour toute execution future ; "
                  "aucune 4e mesure et aucune regeneration n'ont ete faites"),
        "portee_decision": ("la baisse exige tendance_descend ET ablation probante ET significativite ET coherence ; "
                            "tendance_descend=false (moyenne 7.0 > baseline 5) et significativite=false (p=0.858414) "
                            "suffisent a imposer stagnation et R1 morte, quelle que soit l'ablation du test 3"),
    }
    C.write_json(P72.ABLATION_PATH, ab)
    C.write_json(P72.SESSIONS_PATH, sdoc)

    # 4) decision.json : rendre la limite visible dans la decision elle-meme
    dec = C.load_json(P72.DECISION_PATH, {}) or {}
    dec["limite_preuve"] = sdoc["limite_preuve_ablation"]
    dec.setdefault("instrumentation", {})["n_tests_s70_non_maitrises_avec_r1"] = 1
    C.write_json(P72.DECISION_PATH, dec)

    C.journaliser(
        "S72-D-correction-audit",
        "correction post-audit sans relance de mesure : protocole_sha256 ajoute a diagnostic_r1 et ablation_s72 ; "
        "compteur instrumentation test S70 n°1 = 60/non_maitrise (n_exemples_executes=4, R1 ne maitrise pas) ; "
        "rejouabilite ablation publiee : tests 1 et 2 rejoues exactement, test 3 declare non rejouable (flux complet non archive) ; "
        "decision inchangee et robuste (tendance et significativite non atteintes)",
        [P72.INSTRUMENTATION_PATH, P72.DIAGNOSTIC_PATH, P72.ABLATION_PATH, P72.SESSIONS_PATH, P72.DECISION_PATH],
        {"protocole_sha256": proto_sha, "rejouabilite": rejouabilite},
    )
    print(json.dumps({"ok": True, "protocole_sha256": proto_sha, "rejouabilite": rejouabilite,
                        "instrumentation_non_maitrises_r1": total["n_tests_s70_non_maitrises_avec_r1"]},
                       ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
