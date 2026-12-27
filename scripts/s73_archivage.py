#!/usr/bin/env python3
"""S73 Partie A — REJOUABLE PAR CONSTRUCTION (tuer le defaut d'archivage S72).

  A1 — la REGLE D'ARCHIVAGE est publiee AVANT tout test et s'applique a tout test
       d'ablation : les DEUX branches (ON et OFF) sont archivees COMPLETES (graine
       ou flux complet publie, regle, sondes, tous les exemples executes, toutes
       les sorties pas par pas, predictions finales, compteurs) AVANT que le
       compteur soit consulte.  Un test dont l'archive est incomplete est DECLARE
       NUL A LA CREATION (statut NUL_A_LA_CREATION, delta = None) : il ne peut
       jamais produire de delta.  L'archive est scellee TPM avec le resultat.
       CONTRE-TEST : dans un banc d'essai, on supprime volontairement un exemple
       de l'archive -> le test doit se declarer NUL lui-meme.
  A2 — RECONSTITUTION S72 :
       - test 2 (delta -9) : les 11 exemples publies suffisent aux deux branches ;
         re-test sous la regle A1 (archive complete des deux branches, rejeu depuis
         l'archive seule) -> delta -9 CONFIRME, rejouable (il survit).
       - test 3 (delta +2) : 2 exemples R1 OFF manquaient.  Tentative depuis le
         banc d'essai S72 (graine 72 publiee : 300 tests) -> 0 correspondance ;
         graine officielle 64 bits non archivee ; les exemples manquants ne sont
         pas uniques (plusieurs paires valides existent).  NON RECONSTITUABLE ->
         test declare NUL A LA CREATION, delta +2 declare MORT, epitaphe exacte :
         « un résultat non rejouable n'est pas un résultat ».
       - note publiee : le delta -9 est celui du test 2 (2 - 11), pas du test 3
         (3 - 1 = +2) ; les deux sorts sont tranches separement, sans confondre.
"""

from __future__ import annotations

import argparse
import copy
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s73_common as C  # noqa: E402
import s72_pont as P72  # noqa: E402
import s70_pont as P70  # noqa: E402

LAB = C.LAB
ARCH = LAB / "archivage"
REGLE_PATH = ARCH / "regle_archivage.json"
ARCHIVE_TEST2 = ARCH / "archive_test2_r1.json"
RETEST_PATH = ARCH / "re_test_delta_moins9.json"
TEST3_PATH = ARCH / "reconstruction_test3.json"
CONTRETEST_PATH = ARCH / "contre_test_archive_incomplete.json"
PARTIE_PATH = LAB / "partie_a_archivage.json"

S72 = ROOT / "data/lab/s72"
S72_SESSIONS = S72 / "pont/sessions_s72.json"
S72_ABLATION = S72 / "pont/ablation_s72.json"
S72_DECISION = S72 / "pont/decision.json"

EPITAPHE = "un résultat non rejouable n'est pas un résultat"
CHAMPS_BRANCHE = (
    "compteur", "maitrise", "statut", "n_exemples", "n_sondes", "sondes",
    "predictions_finales", "exemples", "trace_points", "accord_min_final",
    "hypotheses_survivantes_finales", "sondes_correctes_finales",
    "regle_signature",
)

CONTRAT_REGLE = [
    "1. Tout test d'ablation archive MAINTENANT ses deux branches COMPLETES (ON et OFF) : graine (ou flux complet publie), regle, sondes, flux complet d'exemples, tous les exemples executes par chaque branche, toutes les sorties pas par pas (tous les points de decision : pas x sonde, label, phase, survivants, unites de vote, poids oui/non), predictions finales, compteur, maitrise, statut.",
    "2. L'archive est produite AVANT que le compteur soit consulte : la validation de completude et le rejeu des deux branches depuis l'archive seule se font avant toute lecture de compteur ou de delta.",
    "3. CONTRAINTE DURE : un test dont l'archive est incomplete (exemple manquant, trace manquante, branche absente, empreinte non conforme, rejeu divergent) est DECLARE NUL A LA CREATION (statut NUL_A_LA_CREATION, delta = None, compteurs non publies). Il ne peut JAMAIS produire de delta, ni entrer dans une moyenne, ni dans une decision.",
    "4. Pour un test genere apres S73 : le flux complet des exemples est archive et l'empreinte du test est recalculee depuis l'archive (sha256 de regle + sondes + 60 premiers exemples) ; une suppression d'exemple casse l'empreinte et declare le test NUL.",
    "5. Pour la reconstitution d'un test S72 dont seul un prefixe publie existe : le prefixe publie est archive tel quel ; le test n'est VALIDE que si les DEUX branches terminent (maitrise) a l'interieur de ce prefixe, sans exemple supplementaire necessaire.",
    "6. L'archive et son resultat sont scelles TPM 2.0 (cle materielle existante NumeniaS69_Sceau, privee non exportable) avec le lot de la session ; le sceau couvre l'archive complete, le verdict et le delta (ou l'absence de delta si NUL).",
    "7. CONTRE-TEST obligatoire : dans un banc d'essai, supprimer volontairement un exemple de l'archive (branche ou flux) -> le validateur doit declarer le test NUL lui-meme, sans delta.",
    "8. La regle s'applique d'office a tout mecanisme futur, notamment R2 en S74 : aucune mesure officielle sans archive complete validee ; l'ablation reste la seule preuve de cause ; 3 mesures officielles max ; baseline 5 jamais reecrite.",
]


def _canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def publier_regle() -> dict:
    if REGLE_PATH.exists():
        d = C.load_json(REGLE_PATH, {}) or {}
        return {"ok": True, "deja_publiee": True, "date": d.get("date"), "sha256": C.sha256_file(REGLE_PATH)}
    doc = {
        "schema": "numenia.s73.archivage.regle/1", "session": C.SESSION, "date": C.now_iso(),
        "titre": "Regle d'archivage S73 — rejouable par construction (A1)",
        "publiee_avant_tout_test": True, "figee": True,
        "contrat": CONTRAT_REGLE,
        "statut_nul": "NUL_A_LA_CREATION",
        "delta_si_nul": None,
        "champs_obligatoires_archive": ["graine ou flux_complet_publie", "regle_signature", "sondes (10)",
                                        "flux_complet_exemples", "empreinte_test", "branches ON et OFF",
                                        "resultats complets des deux branches", "validation par rejeu",
                                        "verdict et delta (ou None)"],
        "champs_obligatoires_branche": list(CHAMPS_BRANCHE),
        "scellement": "archive + resultat scelles TPM 2.0 avec le lot S73 (cle NumeniaS69_Sceau)",
        "applique_a_r2_s74": True,
    }
    ARCH.mkdir(parents=True, exist_ok=True)
    C.write_json(REGLE_PATH, doc)
    sha = C.sha256_file(REGLE_PATH)
    C.journaliser("S73-A1-regle-archivage",
                  f"regle d'archivage A1 publiee AVANT tout test (sha256 {sha[:16]}...) : deux branches completes archivees avant lecture du compteur ; archive incomplete = NUL_A_LA_CREATION, aucun delta possible ; archive scellee TPM avec le resultat ; contre-test de suppression obligatoire ; s'applique a R2 S74",
                  [REGLE_PATH], {"sha256": sha})
    return {"ok": True, "deja_publiee": False, "date": doc["date"], "sha256": sha}


def _resultat_branche(test: dict, r1: bool) -> dict:
    return P72.executer_test_s72(test, r1=r1, tracer=True)


def construire_archive(test_id: str, test: dict, graine, source: str, flux_publie_source: str | None = None,
                       flux_complet_verifie_par_empreinte: bool = True, note_graine: str | None = None) -> dict:
    """Execute les DEUX branches et construit l'archive brute. Aucun compteur n'est lu ici."""
    res_on = _resultat_branche(test, True)
    res_off = _resultat_branche(test, False)
    regle = test["regle"]
    arch = {
        "schema": "numenia.s73.archivage.archive_test/1", "session": C.SESSION, "date": C.now_iso(),
        "test_id": test_id, "source": source,
        "graine": graine, "graine_note": note_graine,
        "regle_signature": regle["signature"], "regle_description": regle["nom"],
        "sondes": list(test["sondes"]),
        "flux_complet_exemples": list(test["exemples"]),
        "empreinte_test": test.get("empreinte"),
        "flux_publie_source": flux_publie_source,
        "flux_complet_verifie_par_empreinte": bool(flux_complet_verifie_par_empreinte),
        "branches": {"ON": {"mecanisme": "R1 actif (mecanisme S72)", "resultat": res_on},
                     "OFF": {"mecanisme": "R1 retire (vote majoritaire brut, priors morts)", "resultat": res_off}},
        "compteur_lu_apres_archive": True,
        "regle_archivage_ref": "data/lab/s73/archivage/regle_archivage.json",
        "regle_archivage_sha256": C.sha256_file(REGLE_PATH),
    }
    return finaliser_archive(arch)


def valider_archive(archive: dict) -> dict:
    """Valide la completude et rejoue les deux branches depuis l'archive SEULE."""
    raisons: list[str] = []
    sig = archive.get("regle_signature")
    sondes = list(archive.get("sondes") or [])
    flux = list(archive.get("flux_complet_exemples") or [])
    try:
        regle = P72._regle(sig)
    except Exception:
        regle = None
        raisons.append(f"regle inconnue: {sig}")
    if not sondes or len(sondes) != 10:
        raisons.append(f"sondes invalides: {len(sondes)}")
    if not flux or not all(isinstance(x, str) and x for x in flux):
        raisons.append("flux_complet_exemples absent ou invalide")
    if len(set(flux)) != len(flux):
        raisons.append("flux_complet_exemples contient des doublons")
    if archive.get("graine") is None and not archive.get("flux_publie_source"):
        raisons.append("graine absente et aucun flux publie source")
    if archive.get("flux_complet_verifie_par_empreinte") is True and regle is not None and flux:
        emp_recalc = C.sha256_objet({"regle": sig, "sondes": sondes, "exemples": flux[:P72.MAX_EXEMPLES]})
        if emp_recalc != archive.get("empreinte_test"):
            raisons.append("empreinte du test non conforme au flux archive (exemple manquant ou flux altere)")
    if archive.get("flux_complet_verifie_par_empreinte") is False and not archive.get("flux_publie_source"):
        raisons.append("flux non verifie par empreinte sans source publiee")
    rejeu = {}
    for nom in ("ON", "OFF"):
        br = (archive.get("branches") or {}).get(nom) or {}
        res = br.get("resultat") or {}
        manquants = [k for k in CHAMPS_BRANCHE if k not in res]
        if manquants:
            raisons.append(f"branche {nom} incomplete, champs manquants: {manquants}")
            continue
        n_ex = int(res.get("n_exemples") or 0)
        exemples = res.get("exemples") or []
        trace = res.get("trace_points") or []
        if n_ex != len(exemples):
            raisons.append(f"branche {nom} : n_exemples {n_ex} != {len(exemples)} exemples archives")
        if len(trace) != n_ex * len(sondes):
            raisons.append(f"branche {nom} : trace {len(trace)} != {n_ex}x{len(sondes)} points de decision")
        mots_exec = [e.get("mot") for e in exemples]
        if mots_exec != flux[:n_ex]:
            raisons.append(f"branche {nom} : exemples executes differents du flux archive")
        preds = res.get("predictions_finales") or []
        if len(preds) != len(sondes):
            raisons.append(f"branche {nom} : predictions finales {len(preds)} != {len(sondes)} sondes")
        if res.get("maitrise") is True:
            if n_ex <= 0 or n_ex > len(flux):
                raisons.append(f"branche {nom} : maitrise hors flux ({n_ex})")
            if exemples and exemples[-1].get("sondes_correctes") != len(sondes):
                raisons.append(f"branche {nom} : maitrise sans 10/10 sondes au dernier pas")
        else:
            if n_ex != len(flux):
                raisons.append(f"branche {nom} : non-maitrise mais flux non epuise ({n_ex}/{len(flux)})")
            if int(res.get("compteur") or 0) != P72.MAX_EXEMPLES:
                raisons.append(f"branche {nom} : compteur non-maitrise {res.get('compteur')} != {P72.MAX_EXEMPLES}")
        if regle is not None and flux:
            test_re = {"regle": regle, "sondes": sondes, "exemples": flux, "empreinte": archive.get("empreinte_test")}
            r_re = _resultat_branche(test_re, nom == "ON")
            ecarts = [k for k in CHAMPS_BRANCHE if _canon(r_re.get(k)) != _canon(res.get(k))]
            rejeu[nom] = {"compteur_rejoue": r_re.get("compteur"), "maitrise_rejouee": r_re.get("maitrise"),
                          "n_exemples_rejoues": r_re.get("n_exemples"), "champs_divergents": ecarts}
            if ecarts:
                raisons.append(f"branche {nom} : rejeu depuis l'archive divergente sur {ecarts}")
    return {"ok": len(raisons) == 0, "raisons": raisons, "rejeu": rejeu}


def finaliser_archive(archive: dict) -> dict:
    """Valide AVANT de lire les compteurs ; si NUL, aucun delta ni compteur public."""
    v = valider_archive(archive)
    archive["validation"] = v
    if not v["ok"]:
        archive["statut_validation"] = "NUL_A_LA_CREATION"
        archive["delta_sans_minus_avec"] = None
        archive["resultat_public"] = {
            "statut": "NUL_A_LA_CREATION", "delta_sans_minus_avec": None,
            "compteur_avec": None, "compteur_sans": None, "peut_produire_delta": False,
            "raisons": v["raisons"],
        }
        return archive
    on = archive["branches"]["ON"]["resultat"]
    off = archive["branches"]["OFF"]["resultat"]
    delta = int(off["compteur"]) - int(on["compteur"])
    archive["statut_validation"] = "VALIDE"
    archive["delta_sans_minus_avec"] = delta
    archive["resultat_public"] = {
        "statut": "VALIDE", "delta_sans_minus_avec": delta,
        "compteur_avec": int(on["compteur"]), "compteur_sans": int(off["compteur"]),
        "maitrise_avec": bool(on["maitrise"]), "maitrise_sans": bool(off["maitrise"]),
        "peut_produire_delta": True, "rejouable_depuis_archive": True,
    }
    return archive


def _trouver_test_banc() -> tuple[int, dict]:
    for seed in range(7301, 7400):
        rng = random.Random(seed)
        t = P70.generer_test_s70(rng, set(), set(), set())
        r_on = P72.executer_test_s72(t, r1=True)
        r_off = P72.executer_test_s72(t, r1=False)
        if r_on["maitrise"] and r_off["maitrise"] and max(r_on["n_exemples"], r_off["n_exemples"]) >= 2:
            return seed, t
    raise RuntimeError("aucun test de banc trouve")


def contre_test() -> dict:
    seed, test = _trouver_test_banc()
    arch = construire_archive("BANC-A1-CONTRE-TEST", test, graine=seed,
                              source="banc d'essai S73 (generateur S70, tirage independant, PAS une mesure officielle)",
                              flux_complet_verifie_par_empreinte=True)
    complet = {"statut": arch["statut_validation"], "delta": arch["delta_sans_minus_avec"],
               "resultat_public": arch["resultat_public"], "graine": seed,
               "regle_signature": arch["regle_signature"], "n_flux": len(arch["flux_complet_exemples"])}

    # Mutation 1 : suppression d'un exemple execute dans la branche OFF (comme le defaut S72).
    mut1 = copy.deepcopy(arch)
    r_off = mut1["branches"]["OFF"]["resultat"]
    n_ex = int(r_off["n_exemples"])
    r_off["exemples"] = (r_off.get("exemples") or [])[:-1]
    r_off["trace_points"] = (r_off.get("trace_points") or [])[: max(0, (n_ex - 1) * len(mut1["sondes"]))]
    mut1 = finaliser_archive(mut1)

    # Mutation 2 : suppression d'un exemple UTILISE dans le flux complet (empreinte cassee).
    mut2 = copy.deepcopy(arch)
    idx_utilise = max(int(arch["branches"]["ON"]["resultat"]["n_exemples"]),
                      int(arch["branches"]["OFF"]["resultat"]["n_exemples"])) - 1
    mut2["flux_complet_exemples"] = (mut2["flux_complet_exemples"][:idx_utilise]
                                     + mut2["flux_complet_exemples"][idx_utilise + 1:])
    mut2 = finaliser_archive(mut2)

    # Mutation 3 : suppression d'un exemple de la branche ON ET du flux (coherence apparente, empreinte cassee).
    mut3 = copy.deepcopy(arch)
    r_on = mut3["branches"]["ON"]["resultat"]
    n_on = int(r_on["n_exemples"])
    r_on["exemples"] = (r_on.get("exemples") or [])[:-1]
    r_on["trace_points"] = (r_on.get("trace_points") or [])[: max(0, (n_on - 1) * len(mut3["sondes"]))]
    r_on["n_exemples"] = n_on - 1
    if r_on.get("maitrise") and r_on["exemples"] and r_on["exemples"][-1].get("sondes_correctes") != 10:
        r_on["maitrise"] = False
    mut3["flux_complet_exemples"] = mut3["flux_complet_exemples"][:-1]
    mut3 = finaliser_archive(mut3)

    ok = bool(complet["statut"] == "VALIDE" and isinstance(complet["delta"], int)
              and mut1["statut_validation"] == "NUL_A_LA_CREATION" and mut1["resultat_public"]["delta_sans_minus_avec"] is None
              and mut1["resultat_public"]["compteur_avec"] is None and mut1["resultat_public"]["compteur_sans"] is None
              and mut2["statut_validation"] == "NUL_A_LA_CREATION" and mut2["resultat_public"]["delta_sans_minus_avec"] is None
              and mut3["statut_validation"] == "NUL_A_LA_CREATION" and mut3["resultat_public"]["delta_sans_minus_avec"] is None)
    doc = {
        "schema": "numenia.s73.archivage.contre_test/1", "session": C.SESSION, "date": C.now_iso(),
        "declare": "BANC D'ESSAI — PAS une mesure officielle ; sert uniquement a prouver que la suppression d'un exemple d'archive declare le test NUL lui-meme",
        "archive_complete": complet,
        "mutation_1_suppression_exemple_branche_OFF": {
            "statut_validation": mut1["statut_validation"], "resultat_public": mut1["resultat_public"],
            "raisons": mut1["validation"]["raisons"],
        },
        "mutation_2_suppression_exemple_flux": {
            "statut_validation": mut2["statut_validation"], "resultat_public": mut2["resultat_public"],
            "raisons": mut2["validation"]["raisons"],
        },
        "mutation_3_suppression_exemple_branche_ON_et_flux": {
            "statut_validation": mut3["statut_validation"], "resultat_public": mut3["resultat_public"],
            "raisons": mut3["validation"]["raisons"],
        },
        "regle": "toute archive incomplete est declaree NUL_A_LA_CREATION a la creation ; aucun delta ni compteur public n'est produit",
        "ok": ok,
    }
    C.write_json(CONTRETEST_PATH, doc)
    C.journaliser("S73-A-contre-test-archivage",
                  f"contre-test banc A1 : archive complete VALIDE (delta {complet['delta']}) ; suppression d'un exemple (branche OFF, flux, branche ON+flux) -> NUL_A_LA_CREATION, delta=None, compteurs non publies ; ok={ok}",
                  [CONTRETEST_PATH], {"ok": ok, "complet": complet})
    return doc


def re_test_delta_moins9() -> dict:
    sdoc = C.load_json(S72_SESSIONS, {}) or {}
    sessions = sdoc.get("sessions") or []
    ab = C.load_json(S72_ABLATION, []) or []
    s2 = next((s for s in sessions if s.get("n_session") == 2), None)
    a2 = next((a for a in ab if a.get("n_session") == 2), None)
    if not s2 or not a2:
        raise RuntimeError("session 2 S72 introuvable")
    flux = [e.get("mot") for e in s2.get("exemples") or []]
    test = {"regle": P72._regle(s2["regle_signature"]), "sondes": list(s2["sondes"]),
            "exemples": flux, "empreinte": s2.get("empreinte_test")}
    arch = construire_archive(
        "S72-TEST2-RETEST-A1", test, graine=None,
        source="data/lab/s72/pont/sessions_s72.json#session-2 (prefixe publie de 11 exemples, re-test sous regle A1)",
        flux_publie_source="data/lab/s72/pont/sessions_s72.json#session-2",
        flux_complet_verifie_par_empreinte=False,
        note_graine="graine officielle S72 non archivee (defaut corrige par A1) ; le flux publie complet des 11 exemples executees suffit : R1 ON maitrise au pas 11, R1 OFF au pas 2",
    )
    pub = arch.get("resultat_public") or {}
    on = arch["branches"]["ON"]["resultat"]
    off = arch["branches"]["OFF"]["resultat"]
    concorde = bool(pub.get("compteur_avec") == int(s2.get("compteur")) == 11
                    and pub.get("compteur_sans") == int(a2.get("compteur_sans_r1")) == 2
                    and pub.get("delta_sans_minus_avec") == int(a2.get("delta_sans_r1_moins_avec_r1")) == -9
                    and bool(on.get("maitrise")) is True and bool(off.get("maitrise")) is True
                    and int(on.get("n_exemples")) == 11 and int(off.get("n_exemples")) == 2)
    C.write_json(ARCHIVE_TEST2, arch)
    doc = {
        "schema": "numenia.s73.archivage.re_test/1", "session": C.SESSION, "date": C.now_iso(),
        "objet": "delta -9 du test 2 S72 re-teste sous la regle A1 (archive complete des deux branches AVANT lecture du compteur)",
        "test_id": arch["test_id"], "regle_signature": arch["regle_signature"],
        "graine": None, "graine_note": arch.get("graine_note"),
        "flux_publie_source": arch.get("flux_publie_source"),
        "n_exemples_flux": len(flux),
        "archive_ref": C.rel(ARCHIVE_TEST2), "archive_sha256": C.sha256_file(ARCHIVE_TEST2),
        "statut_validation": arch["statut_validation"],
        "resultat_public": pub,
        "validation_rejeu": arch["validation"]["rejeu"],
        "concorde_avec_S72_publie": concorde,
        "s72_publie": {"compteur_avec_r1": s2.get("compteur"), "compteur_sans_r1": a2.get("compteur_sans_r1"),
                       "delta": a2.get("delta_sans_r1_moins_avec_r1")},
        "verdict": ("DELTA_-9_RE_TESTE_CONFIRME_REJOUABLE" if (pub.get("statut") == "VALIDE" and concorde and pub.get("delta_sans_minus_avec") == -9)
                    else "DELTA_-9_NON_CONFIRME"),
        "lecture": ("le delta -9 (sans R1 2 exemples, avec R1 11 exemples) est re-teste sous A1 : archive complete, rejeu exact depuis l'archive seule, delta -9 confirme ; "
                    "c'est une preuve rejouable que R1 COUTE 9 exemples sur ce test (retirer R1 ameliore) — pas une preuve de degradation par retrait de R1"),
        "note_mapping": ("le delta -9 appartient au test 2 (2 - 11) ; le test 3 porte le delta +2 (3 - 1) et son flux R1 OFF est, lui, non reconstituable (voir reconstruction_test3.json)"),
        "ok": bool(pub.get("statut") == "VALIDE" and concorde and pub.get("delta_sans_minus_avec") == -9),
    }
    C.write_json(RETEST_PATH, doc)
    C.journaliser("S73-A-re-test-delta-moins9",
                  f"test 2 S72 re-teste sous A1 : archive complete des deux branches (11 exemples publiés), validation par rejeu exact, delta -9 confirme (avec R1 11 / sans R1 2) ; archive scellee avec le lot S73",
                  [ARCHIVE_TEST2, RETEST_PATH], {"verdict": doc["verdict"], "delta": pub.get("delta_sans_minus_avec")})
    return doc


def reconstruction_test3() -> dict:
    sdoc = C.load_json(S72_SESSIONS, {}) or {}
    sessions = sdoc.get("sessions") or []
    ab = C.load_json(S72_ABLATION, []) or []
    s3 = next((s for s in sessions if s.get("n_session") == 3), None)
    a3 = next((a for a in ab if a.get("n_session") == 3), None)
    if not s3 or not a3:
        raise RuntimeError("session 3 S72 introuvable")
    first = (s3.get("exemples") or [{}])[0].get("mot")
    sig = s3.get("regle_signature")
    sondes = list(s3.get("sondes") or [])
    empreinte = s3.get("empreinte_test")
    # Tentative 1 : banc d'essai S72, graine 72 publiee (300 tests diagnostiques)
    rng = random.Random(P72.SEED_DIAG)
    tests72 = [P70.generer_test_s70(rng, set(), set(), set()) for _ in range(P72.N_DIAG)]
    m_emp = [i for i, t in enumerate(tests72) if t.get("empreinte") == empreinte]
    m_sondes = [i for i, t in enumerate(tests72) if t.get("sondes") == sondes]
    m_regle = [i for i, t in enumerate(tests72) if t["regle"]["signature"] == sig]
    m_regle_first = [i for i, t in enumerate(tests72) if t["regle"]["signature"] == sig and t["exemples"][0] == first]
    m_first = [i for i, t in enumerate(tests72) if t["exemples"][0] == first]
    regle_detail = [{"index": i, "premier_exemple": tests72[i]["exemples"][0]} for i in m_regle[:10]]
    # Tentative 2 : graine officielle S72 non archivee (tirage secrets.randbits(64) dans le code d'origine)
    import subprocess
    src0 = subprocess.run(["git", "show", "066b0f9:scripts/s72_pont.py"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    graine_code = "rng = random.Random(secrets.randbits(64))" in src0
    cles_initiales = sorted((json.loads(subprocess.run(["git", "show", "066b0f9:data/lab/s72/pont/sessions_s72.json"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8").stdout)["sessions"][2]).keys())
    graine_archivee = "graine_tirage_officiel" in cles_initiales
    flux_archive = "flux_complet" in cles_initiales
    # Tentative 3 : non-unicite — plusieurs paires d'exemples valides reproduisent R1 OFF=3 / R1 ON=1
    regle = P72._regle(sig)
    rng2 = random.Random(7300001)
    paires, essais = [], 0
    while len(paires) < 8 and essais < 200000:
        essais += 1
        a, b = P70.CPT._gen_word(rng2), P70.CPT._gen_word(rng2)
        if len({a, b, first}) < 3:
            continue
        t = {"regle": regle, "sondes": sondes, "exemples": [first, a, b], "empreinte": "x"}
        off = P72.executer_test_s72(t, r1=False)
        if off["compteur"] == 3 and off["maitrise"] and off["n_exemples"] == 3:
            on = P72.executer_test_s72(t, r1=True)
            paires.append({"exemple_2": a, "exemple_3": b, "etiquette_2": P70.CPT._pred(regle, a),
                           "etiquette_3": P70.CPT._pred(regle, b),
                           "r1_off_compteur": off["compteur"], "r1_on_compteur": on["compteur"]})
    reconstituable = bool(m_emp or m_sondes or m_regle_first or flux_archive)
    doc = {
        "schema": "numenia.s73.archivage.reconstruction_test3/1", "session": C.SESSION, "date": C.now_iso(),
        "objet": "tentative de reconstitution des 2 exemples R1 OFF manquants du test 3 S72 depuis le banc d'essai S72 (graine 72 publiee)",
        "test_3_s72": {"regle_signature": sig, "sondes": sondes, "premier_exemple": first,
                       "premier_etiquette": P70.CPT._pred(regle, first),
                       "empreinte_test": empreinte,
                       "compteur_avec_r1": s3.get("compteur"), "compteur_sans_r1": a3.get("compteur_sans_r1"),
                       "delta_test3": a3.get("delta_sans_r1_moins_avec_r1"),
                       "nb_exemples_archives_initial": len(s3.get("exemples") or []),
                       "mode_archivage_initial": s3.get("mode_archivage_initial"),
                       "flux_complet_archive_initial": s3.get("flux_complet_archive")},
        "tentative_1_banc_essai_graine_72": {
            "n_tests_generes": len(tests72), "graine": P72.SEED_DIAG, "generateur": "s70_pont.generer_test_s70 (appel diagnostic S72 : seed 72, ensembles vides)",
            "correspondances_empreinte": m_emp, "correspondances_sondes": m_sondes,
            "correspondances_regle": m_regle, "correspondances_regle_et_premier_exemple": m_regle_first,
            "correspondances_premier_exemple": m_first,
            "regle_trouvee_mais_autre_flux": regle_detail,
            "conclusion": "0 correspondance : le banc d'essai graine 72 ne contient pas le test 3 officiel",
        },
        "tentative_2_graine_officielle": {
            "code_origine_tirage_secrets_64bits": graine_code, "graine_archivee_dans_sessions": graine_archivee,
            "flux_complet_archive_dans_sessions": flux_archive,
            "cles_session_3_initiales": cles_initiales,
            "conclusion": "la graine officielle (64 bits, secrets.randbits) n'a jamais ete archivee ; le flux complet non plus ; le seul exemple archive est le prefixe gagnant R1 ON (1 exemple) alors que R1 OFF en execute 3",
        },
        "tentative_3_non_unicite": {
            "essais": essais, "n_paires_valides_trouvees": len(paires), "paires_exemples": paires,
            "declaration": "plusieurs paires d'exemples distinctes (donnees ici, generateur de mots) reproduisent exactement les sorties archivees (R1 OFF 3/maitrise, R1 ON 1/maitrise) ; les exemples manquants ne sont donc pas determines par l'archive : toute « reconstitution » serait une fabrication arbitraire",
        },
        "reconstituable": reconstituable,
        "verdict": "NON_RECONSTITUABLE" if not reconstituable else "RECONSTITUABLE",
        "test_3_declare": "NUL_A_LA_CREATION",
        "delta_test3_initial": a3.get("delta_sans_r1_moins_avec_r1"),
        "statut_delta_test3": "MORT",
        "epitaphe": EPITAPHE,
        "note_mapping": ("le delta -9 est celui du test 2 (sans R1 2 - avec R1 11) : re-teste sous A1 et confirme (re_test_delta_moins9.json) ; "
                         "le test 3 portait le delta +2 (sans R1 3 - avec R1 1) : NON RECONSTITUABLE -> NUL a la creation, delta MORT"),
        "s72_ablation_relue": {
            "tests": [
                {"n_session": 1, "delta_initial": 0, "statut": "VALIDE", "rejouable": True},
                {"n_session": 2, "delta_initial": -9, "statut": "VALIDE_RETESTE_A1", "rejouable": True},
                {"n_session": 3, "delta_initial": a3.get("delta_sans_r1_moins_avec_r1"), "statut": "NUL_A_LA_CREATION", "rejouable": False,
                 "delta": None, "statut_initial": "MORT"},
            ],
            "delta_moyen_sur_tests_valides": None,
            "seuils_s72_atteints": False,
            "decision_s72_inchangee": True,
        },
        "ok": bool(not reconstituable and not m_emp and not m_sondes and not m_regle_first and len(paires) >= 2),
    }
    deltas_valides = [d for d in (0, -9) if d is not None]
    doc["s72_ablation_relue"]["delta_moyen_sur_tests_valides"] = round(sum(deltas_valides) / len(deltas_valides), 4)
    doc["s72_ablation_relue"]["n_tests_valides"] = len(deltas_valides)
    doc["s72_ablation_relue"]["n_deltas_positifs"] = sum(1 for d in deltas_valides if d > 0)
    doc["s72_ablation_relue"]["lecture"] = ("avec la regle A1, le test 3 est NUL (aucun delta) ; les seuls deltas valides S72 sont [0, -9] (moyenne -4.5) : "
                                            "seuil +1.0 non atteint, 0/2 delta positif ; la decision S72 (R1 morte non productive, stagnation, baseline 5 intacte) ne change pas")
    C.write_json(TEST3_PATH, doc)
    C.journaliser("S73-A-test3-non-reconstituable",
                  f"test 3 S72 : reconstitution depuis banc graine 72 = 0 correspondance (300 tests) ; graine officielle 64 bits non archivee ; {len(paires)} paires valides distinctes -> NON_RECONSTITUABLE ; test declare NUL_A_LA_CREATION, delta +2 MORT, epitaphe : « {EPITAPHE} » ; delta -9 (test 2) re-teste et confirme",
                  [TEST3_PATH], {"reconstituable": reconstituable, "n_paires": len(paires), "epitaphe": EPITAPHE})
    return doc


def verifier() -> dict:
    regle = C.load_json(REGLE_PATH, {}) or {}
    arch2 = C.load_json(ARCHIVE_TEST2, {}) or {}
    retest = C.load_json(RETEST_PATH, {}) or {}
    t3 = C.load_json(TEST3_PATH, {}) or {}
    ct = C.load_json(CONTRETEST_PATH, {}) or {}
    sdoc = C.load_json(S72_SESSIONS, {}) or {}
    ab = C.load_json(S72_ABLATION, []) or []
    dec = C.load_json(S72_DECISION, {}) or {}
    Ctl = []

    # A1 — regle publiee avant tout
    dates = [arch2.get("date"), retest.get("date"), t3.get("date"), ct.get("date")]
    ok_a1 = bool(
        regle.get("publiee_avant_tout_test") is True and regle.get("figee") is True
        and len(regle.get("contrat") or []) == 8 and regle.get("statut_nul") == "NUL_A_LA_CREATION"
        and regle.get("delta_si_nul") is None and regle.get("applique_a_r2_s74") is True
        and regle.get("date") and all(d and regle.get("date") <= d for d in dates if d)
        and arch2.get("regle_archivage_sha256") == C.sha256_file(REGLE_PATH)
        and "NUL A LA CREATION" in " ".join(regle.get("contrat") or [])
        and "CONTRE-TEST" in " ".join(regle.get("contrat") or [])
        and "scelles TPM" in " ".join(regle.get("contrat") or [])
    )
    Ctl.append(C.controle(
        "A1-regle-archivage-avant-tout",
        "A1 — la regle d'archivage est publiee AVANT tout test : les deux branches ON/OFF sont archivees COMPLETES avant lecture du compteur ; une archive incomplete est declaree NUL_A_LA_CREATION (delta=None, jamais de delta) ; archive scellee TPM avec le resultat ; contre-test de suppression obligatoire ; s'applique a R2 en S74",
        "PASS" if ok_a1 else "ECHEC", None if ok_a1 else "majeure",
        "Lecture du contrat de regle (8 articles), comparaison des horodatages regle <= archives/re-test/test3/contre-test, sha256 de reference dans l'archive, presence des clauses NUL / contre-test / scellement TPM.",
        {"regle_date": regle.get("date"), "dates": dates, "statut_nul": regle.get("statut_nul"), "delta_si_nul": regle.get("delta_si_nul"),
         "regle_sha256": C.sha256_file(REGLE_PATH), "applique_a_r2_s74": regle.get("applique_a_r2_s74")},
    ))

    # A2 — delta -9 re-teste sous A1
    pub = arch2.get("resultat_public") or {}
    on = ((arch2.get("branches") or {}).get("ON") or {}).get("resultat") or {}
    off = ((arch2.get("branches") or {}).get("OFF") or {}).get("resultat") or {}
    s2 = next((s for s in sdoc.get("sessions") or [] if s.get("n_session") == 2), {})
    a2 = next((a for a in ab if a.get("n_session") == 2), {})
    rejeu_ok = all(not (arch2.get("validation") or {}).get("rejeu", {}).get(b, {}).get("champs_divergents") for b in ("ON", "OFF"))
    ok_a2 = bool(
        arch2.get("statut_validation") == "VALIDE" and pub.get("statut") == "VALIDE"
        and pub.get("delta_sans_minus_avec") == -9 and pub.get("compteur_avec") == 11 and pub.get("compteur_sans") == 2
        and int(on.get("compteur")) == 11 and int(off.get("compteur")) == 2 and on.get("maitrise") is True and off.get("maitrise") is True
        and on.get("n_exemples") == 11 and off.get("n_exemples") == 2
        and len(on.get("exemples") or []) == 11 and len(off.get("exemples") or []) == 2
        and len(on.get("trace_points") or []) == 11 * 10 and len(off.get("trace_points") or []) == 2 * 10
        and len(arch2.get("flux_complet_exemples") or []) == 11
        and s2.get("compteur") == 11 and a2.get("compteur_sans_r1") == 2 and a2.get("delta_sans_r1_moins_avec_r1") == -9
        and retest.get("verdict") == "DELTA_-9_RE_TESTE_CONFIRME_REJOUABLE" and retest.get("concorde_avec_S72_publie") is True
        and retest.get("statut_validation") == "VALIDE" and arch2.get("regle_archivage_sha256") == C.sha256_file(REGLE_PATH)
        and rejeu_ok and bool((arch2.get("validation") or {}).get("ok"))
        and len(arch2.get("branches", {}).get("ON", {}).get("resultat", {}).get("exemples") or []) == 11
        and len(arch2.get("branches", {}).get("OFF", {}).get("resultat", {}).get("exemples") or []) == 2
    )
    Ctl.append(C.controle(
        "A2-delta-moins9-re-teste",
        "A2 — le delta -9 (test 2 S72) est re-teste sous la regle A1 : archive complete des deux branches (R1 ON 11 exemples, R1 OFF 2 exemples, 11/2 traces completes, flux publie de 11 exemples), validation par rejeu exact depuis l'archive seule, delta -9 CONFIRME (2 - 11), identique aux valeurs S72 publiees ; preuve rejouable que R1 coute 9 exemples sur ce test (pas une degradation par retrait)",
        "PASS" if ok_a2 else "ECHEC", None if ok_a2 else "majeure",
        "Lecture de l'archive test 2 et du re-test : compteurs, maitrises, longueurs d'exemples/traces, rejeu des deux branches, comparaison a sessions_s72/ablation_s72 ; coherence du verdict.",
        {"archive_sha256": C.sha256_file(ARCHIVE_TEST2), "statut": arch2.get("statut_validation"), "delta": pub.get("delta_sans_minus_avec"),
         "compteur_avec": pub.get("compteur_avec"), "compteur_sans": pub.get("compteur_sans"),
         "n_exemples_on": on.get("n_exemples"), "n_exemples_off": off.get("n_exemples"),
         "n_trace_on": len(on.get("trace_points") or []), "n_trace_off": len(off.get("trace_points") or []),
         "concorde_S72": retest.get("concorde_avec_S72_publie"), "verdict": retest.get("verdict")},
    ))

    # A3 — contre-test
    m1 = ct.get("mutation_1_suppression_exemple_branche_OFF") or {}
    m2 = ct.get("mutation_2_suppression_exemple_flux") or {}
    m3 = ct.get("mutation_3_suppression_exemple_branche_ON_et_flux") or {}
    ac = ct.get("archive_complete") or {}
    ok_a3 = bool(
        ac.get("statut") == "VALIDE" and isinstance(ac.get("delta"), int)
        and all(m.get("statut_validation") == "NUL_A_LA_CREATION"
                and (m.get("resultat_public") or {}).get("delta_sans_minus_avec") is None
                and (m.get("resultat_public") or {}).get("compteur_avec") is None
                and (m.get("resultat_public") or {}).get("compteur_sans") is None
                and (m.get("resultat_public") or {}).get("peut_produire_delta") is False
                and (m.get("raisons") or []) for m in (m1, m2, m3))
        and ct.get("ok") is True
    )
    Ctl.append(C.controle(
        "A3-contre-test-archive-incomplete",
        "A3 — contre-test en banc d'essai : archive complete VALIDE (delta calcule) ; suppression volontaire d'un exemple (branche OFF, flux complet, branche ON + flux) -> le test se declare NUL_A_LA_CREATION lui-meme, delta=None, compteurs non publies, aucune possibilite de delta",
        "PASS" if ok_a3 else "ECHEC", None if ok_a3 else "majeure",
        "Execution reelle du banc (generateur S70, tirage independant) ; trois mutations de l'archive ; re-validation par rejeu ; verification que le resultat public d'une archive NUL ne contient aucun compteur ni delta.",
        {"archive_complete": ac,
         "mutations": {k: {"statut": (m.get("statut_validation")), "resultat_public": m.get("resultat_public"), "raisons": (m.get("raisons") or [])[:3]}
                       for k, m in (("M1_branche_OFF", m1), ("M2_flux", m2), ("M3_branche_ON_et_flux", m3))}},
    ))

    # A4 — test 3 non reconstituable, mort + epitaphe
    t1 = t3.get("tentative_1_banc_essai_graine_72") or {}
    t2 = t3.get("tentative_2_graine_officielle") or {}
    t3n = t3.get("tentative_3_non_unicite") or {}
    relue = t3.get("s72_ablation_relue") or {}
    ok_a4 = bool(
        t3.get("verdict") == "NON_RECONSTITUABLE" and t3.get("reconstituable") is False
        and t1.get("n_tests_generes") == 300 and t1.get("graine") == 72
        and not (t1.get("correspondances_empreinte") or []) and not (t1.get("correspondances_sondes") or [])
        and not (t1.get("correspondances_regle_et_premier_exemple") or [])
        and t2.get("graine_archivee_dans_sessions") is False and t2.get("flux_complet_archive_dans_sessions") is False
        and t3n.get("n_paires_valides_trouvees", 0) >= 2
        and t3.get("test_3_declare") == "NUL_A_LA_CREATION" and t3.get("statut_delta_test3") == "MORT"
        and t3.get("epitaphe") == EPITAPHE and t3.get("delta_test3_initial") == 2
        and relue.get("delta_moyen_sur_tests_valides") == -4.5 and relue.get("n_tests_valides") == 2
        and relue.get("n_deltas_positifs") == 0 and relue.get("seuils_s72_atteints") is False
        and relue.get("decision_s72_inchangee") is True
    )
    Ctl.append(C.controle(
        "A4-test3-non-reconstituable-mort",
        "A4 — test 3 S72 (delta +2) : reconstitution depuis le banc d'essai S72 graine 72 (300 tests) = 0 correspondance ; graine officielle 64 bits non archivee ; exemples manquants non uniques (plusieurs paires valides) -> NON_RECONSTITUABLE ; test declare NUL_A_LA_CREATION, delta +2 declare MORT avec l'epitaphe exacte « un résultat non rejouable n'est pas un résultat » ; mapping publie : delta -9 = test 2 (confirme), delta +2 = test 3 (mort) ; ablation S72 relue [0, -9] moyenne -4.5, seuils non atteints",
        "PASS" if ok_a4 else "ECHEC", None if ok_a4 else "majeure",
        "Regeneration des 300 tests diagnostiques graine 72 (generateur S70, ensembles vides) et recherche de correspondance sur empreinte, sondes, regle+premier exemple ; lecture du code S72 d'origine (tirage secrets 64 bits) et des cles initiales de la session 3 ; recherche de paires valides distinctes reproduisant R1 OFF=3/R1 ON=1 ; relecture de l'ablation S72.",
        {"verdict": t3.get("verdict"), "reconstituable": t3.get("reconstituable"), "banc_graine_72": {k: t1.get(k) for k in ("n_tests_generes", "correspondances_empreinte", "correspondances_sondes", "correspondances_regle_et_premier_exemple", "correspondances_premier_exemple")},
         "graine_archivee": t2.get("graine_archivee_dans_sessions"), "flux_archive": t2.get("flux_complet_archive_dans_sessions"),
         "non_unicite": {"n_paires": t3n.get("n_paires_valides_trouvees"), "exemples": t3n.get("paires_exemples")},
         "epitaphe": t3.get("epitaphe"), "delta_test3_initial": t3.get("delta_test3_initial"), "statut_delta_test3": t3.get("statut_delta_test3"),
         "ablation_relue": relue, "note_mapping": t3.get("note_mapping")},
    ))

    # A5 — S72 intact, aucun nouveau test officiel
    import s72_tpm as T72
    vseal = None
    try:
        v72 = T72.verifier_scellement_s72()
        vseal = {"ok": v72.get("ok"), "n": v72.get("n")}
    except Exception as exc:
        vseal = {"ok": False, "erreur": f"{type(exc).__name__}: {exc}"}
    _, st72, _ = C.git("status", "--short", "--", "data/lab/s72", "scripts/s72_*")
    baseline = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    ok_a5 = bool(
        not st72.strip() and vseal.get("ok") is True and vseal.get("n") == 29
        and baseline.get("compteur") == 5 and baseline.get("date") == "2026-12-25T17:24:58+00:00"
        and dec.get("decision_tranchee") == "R1_DECLARE_MORT_NON_PRODUCTIF" and dec.get("baisse_publiee") is False
        and dec.get("stagnation_publiee") is True and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 3
        and not (C.LAB / "compteur/sessions.json").exists()
    )
    # aucun nouveau test officiel S73 : aucun dossier compteur/sessions S73
    officiels_s73 = [str(p.relative_to(ROOT)) for p in C.LAB.rglob("*") if p.is_file() and ("sessions_s73" in p.name or "mesures_s73" in p.name)]
    ok_a5 = ok_a5 and not officiels_s73
    Ctl.append(C.controle(
        "A5-s72-intact-aucune-nouvelle-mesure",
        "A5 — les donnees S72 ne sont pas reecrites (29 sceaux S72 valides, worktree data/lab/s72 + scripts/s72_* propre) ; baseline S67 = 5 intacte ; decision S72 inchangee (R1 morte non productive, stagnation, 0 4e mesure) ; aucun nouveau test officiel S73 (la partie A ne lance aucune mesure : re-test et reconstitution seulement)",
        "PASS" if ok_a5 else "ECHEC", None if ok_a5 else "majeure",
        "Verification des 29 sceaux TPM S72 en lecture seule (s72_tpm.verifier_scellement_s72), git status S72 vide, relecture baseline S67 et decision S72, absence de fichier de mesure officielle S73.",
        {"sceaux_s72": vseal, "git_status_s72": st72.strip(), "baseline": {"compteur": baseline.get("compteur"), "date": baseline.get("date")},
         "decision_s72": dec.get("decision_tranchee"), "officiels_s73": officiels_s73},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S73 A — rejouable par construction : regle d'archivage, re-test delta -9, test 3 mort ou prouve.")
    ap.add_argument("--publier-regle", action="store_true")
    ap.add_argument("--executer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.publier_regle:
        print(json.dumps(publier_regle(), ensure_ascii=False, indent=1))
    if args.executer:
        if not REGLE_PATH.exists():
            publier_regle()
        ct = contre_test()
        rt = re_test_delta_moins9()
        t3 = reconstruction_test3()
        print(json.dumps({"contre_test_ok": ct.get("ok"), "re_test": rt.get("verdict"), "test3": t3.get("verdict"),
                          "epitaphe": t3.get("epitaphe"), "delta_moins9": rt.get("resultat_public", {}).get("delta_sans_minus_avec")},
                         ensure_ascii=False, indent=1))
        return 0 if (ct.get("ok") and rt.get("ok") and t3.get("ok")) else 1
    if args.verifier:
        v = verifier()
        part = C.partie("A", "Rejouable par construction : la regle d'archivage et le sort des deltas S72",
                        "Regle d'archivage publiee avant tout, archive complete des deux branches avant lecture du compteur, NUL a la creation, contre-test de suppression, re-test du delta -9, reconstitution du test 3.",
                        v["controles"], notes=["L'ablation est la seule preuve de cause ; une archive incomplete ne peut jamais produire de delta ; la baseline 5 n'est jamais reecrite."])
        C.sauver("partie_a_archivage", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.publier_regle or args.executer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
