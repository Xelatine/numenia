#!/usr/bin/env python3
"""S73 Partie C — VIVANT vs INSTANTANE : 25/27 -> explique ou restaure (contrats de divergence).

Pour CHACUN des 2 fichiers scelles S70 divergents :
  * identifier la cause exacte (ecriture de nuit ? correction du compteur ?) ;
  * si divergence LEGITIME (correction/evolution documentee) -> CONTRAT DE DIVERGENCE
    publie : fichier, pourquoi, quelles lignes, lien vers l'erratum ; le vivant
    redevient la reference documentee (aucune restauration, aucun sceau reecrit) ;
  * si divergence ILLEGITIME -> restauration depuis l'instantane scelle + faute en
    tete + porte d'entree.

Ici : les 2 fichiers ont diverge par une ECRITURE DE NUIT LEGITIME et TRACEE —
la nuit 2 reelle (rattrapage 2026-12-26, executee 2026-12-27 00:26 locale) a
execute le hook tri LoRA (journal_tri_lora.jsonl : 1 entree, nuit 2, 17 renforces,
152 affaiblis, 0 refuses, 169 episodes, dataset intact ; rattrapages.jsonl :
1 entree jour 2026-12-26).  Rien a voir avec la correction du compteur S72.
  - journal_oubli_lora.jsonl : 137 -> 289 lignes ; prefixe 137 identique ;
    152 lignes ajoutees (138-289), toutes date 2026-12-26T23:26:43+00:00,
    jour 2026-12-26, nuit 2, type episode_affaibli, simule false ;
  - episodes_lora_poids.json : 169/169 episodes modifies par la nuit 2
    (nuits 1->2 ; poids 137 x 0.96->0.9216, 15 x 1.08->1.0368, 17 x 1.08->1.16 ;
    statuts 137 affaibli + 32 renforce -> 152 affaibli + 17 renforce ;
    date/jour top-level mis a jour).
Les deux fichiers vivants sont identiques a l'instantane S72 publie (commit
15780f8) modulo CRLF : la divergence etait deja publiee par l'erratum S72.
Aucune restauration : le vivant est la reference documentee par contrat.

A partir de S73 : TOUTE divergence vivant/instantane declenche un contrat ou une
restauration a la session SUIVANTE — jamais plus de 25/27 silencieux (seuil 0).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s73_common as C  # noqa: E402

LAB = C.LAB
DIR = LAB / "divergence"
AUDIT_PATH = DIR / "audit_divergence.json"
CONTRAT_J = DIR / "contrat_journal_oubli_lora.json"
CONTRAT_E = DIR / "contrat_episodes_lora_poids.json"
PARTIE_PATH = LAB / "partie_c_divergence.json"

REF_S70 = "5dfbe3f"
REF_S72 = "15780f8"
J_REL = "data/lab/s70/nuits/tri_reel/journal_oubli_lora.jsonl"
E_REL = "data/lab/s70/nuits/tri_reel/episodes_lora_poids.json"
SCEAU_S70 = "data/lab/s70/scellement/scellements_tpm.json"
TIERS = {
    "S69": "data/lab/s69/scellement/scellements_tpm.json",
    "S70": SCEAU_S70,
    "S71": "data/lab/s71/scellement/scellements_tpm.json",
    "S72": "data/lab/s72/scellement/scellements_tpm.json",
}
HOOK = "data/lab/s70/nuits/tri_reel/journal_tri_lora.jsonl"
RATTRAPAGE = "data/lab/s68/nuits/rattrapages.jsonl"
ERRATA = ["data/lab/s72/lora/audit_cycle3_s72.json", "data/lab/s72/rapport.md", HOOK, RATTRAPAGE]


def _git_show(ref: str, path: str) -> bytes:
    p = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=str(ROOT), capture_output=True)
    return p.stdout if p.returncode == 0 else b""


def _lf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def _lignes(b: bytes) -> list[str]:
    return [x for x in _lf(b).decode("utf-8").splitlines() if x.strip()]


def _sha(b: bytes) -> str:
    import hashlib
    return hashlib.sha256(b).hexdigest()


def _seuil_sha(rel: str) -> str | None:
    doc = C.load_json(ROOT / SCEAU_S70, {}) or {}
    for e in doc.get("scellements") or []:
        if e.get("fichier") == rel:
            return e.get("sha256")
    return None


def contrat_journal() -> dict:
    live_b = (ROOT / J_REL).read_bytes()
    snap_b = _git_show(REF_S70, J_REL)
    s72_b = _git_show(REF_S72, J_REL)
    live_l = _lignes(live_b)
    snap_l = _lignes(snap_b)
    n_snap = len(snap_l)
    prefixe_identique = bool(live_l[:n_snap] == snap_l)
    ajoutees = [json.loads(x) for x in live_l[n_snap:]]
    dates = Counter(str(a.get("date")) for a in ajoutees)
    types = Counter(str(a.get("type")) for a in ajoutees)
    simules = Counter(a.get("simule") is True for a in ajoutees)
    jours = Counter(str(a.get("jour")) for a in ajoutees)
    nuits = Counter(a.get("nuit") for a in ajoutees)
    prov = all(a.get("provenance_verifiee") is True for a in ajoutees)
    hook = [x for x in C.lire_jsonl(ROOT / HOOK) if x.get("nuit") == 2 and x.get("jour") == "2026-12-26"]
    rat = [x for x in C.lire_jsonl(ROOT / RATTRAPAGE) if x.get("jour_manque") == "2026-12-26"]
    sha_scelle = _seuil_sha(J_REL)
    doc = {
        "schema": "numenia.s73.divergence.contrat/1", "session": C.SESSION, "date": C.now_iso(),
        "fichier": J_REL,
        "type_divergence": "croissance_par_nuit_reelle (hook tri LoRA, nuit 2 en rattrapage)",
        "divergence_legitime": True,
        "cause_exacte": ("ecriture de la nuit 2 reelle : le hook tri LoRA (s70_tri.apres_nuit_reelle), execute par le cycle de nuit en rattrapage "
                         "(jour 2026-12-26, run du 2026-12-27 00:26 locale), a ajoute 152 lignes d'oubli LoRA (type episode_affaibli) ; "
                         "ce n'est PAS la correction du compteur S72 (60/non-maitrise) qui a touche code et artefacts S72, pas ce journal."),
        "pas_la_correction_compteur_s72": True,
        "sha256_scelle_s70": sha_scelle,
        "sha256_vivant": C.sha256_file(ROOT / J_REL),
        "sha256_instantane_5dfbe3f_lf": _sha(_lf(snap_b)),
        "sha256_vivant_lf": _sha(_lf(live_b)),
        "sha256_instantane_s72_15780f8_lf": _sha(_lf(s72_b)),
        "identique_instantane_s72_modulo_crlf": bool(_lf(live_b) == _lf(s72_b)),
        "lignes_scellees": n_snap, "lignes_vivantes": len(live_l), "lignes_ajoutees": len(ajoutees),
        "plage_lignes_ajoutees": f"{n_snap + 1}-{len(live_l)}" if ajoutees else None,
        "prefixe_identique": prefixe_identique,
        "ajout": {
            "n": len(ajoutees),
            "dates": dict(dates), "jour": dict(jours), "nuit": dict(nuits), "type": dict(types),
            "simule_false": simules.get(False) == len(ajoutees) and simules.get(True, 0) == 0,
            "tous_provenance_verifiee": prov,
            "exemple": ajoutees[0] if ajoutees else None,
        },
        "porte_entree": ("hook nocturne trace : journal_tri_lora.jsonl entree nuit 2 (17 renforces, 152 affaiblis, 0 refuses, 169 episodes, dataset intact) "
                         "+ rattrapages.jsonl entree jour_manque 2026-12-26 ; aucune ecriture hors journal"),
        "preuve_hook": {"entrees_nuit2": len(hook), "entree": hook[0] if hook else None,
                        "entrees_rattrapage": len(rat), "rattrapage": rat[0] if rat else None},
        "lignes_concernees": f"{n_snap + 1}-{len(live_l)} (152 lignes episode_affaibli ajoutees, aucune ligne scellee modifiee ou supprimee)",
        "lien_erratum": ERRATA,
        "decision": "CONTRAT_DE_DIVERGENCE_PUBLIE — le vivant est la reference documentee ; aucune restauration, aucun sceau S70 reecrit",
        "restauration": False,
        "vivant_reference_documentee": True,
        "critere_ok": bool(
            len(snap_l) == 137 and len(live_l) == 289 and prefixe_identique and len(ajoutees) == 152
            and dict(dates) == {"2026-12-26T23:26:43+00:00": 152} and dict(types) == {"episode_affaibli": 152}
            and dict(jours) == {"2026-12-26": 152} and dict(nuits) == {2: 152}
            and simules.get(False) == 152 and simules.get(True, 0) == 0 and prov
            and sha_scelle == "3ad8467837cfd1717c2e8f059a2de5ec461a9cf4aa4837fbbe4e49ffb30eafc8"
            and C.sha256_file(ROOT / J_REL) != sha_scelle
            and _lf(live_b) == _lf(s72_b)
            and len(hook) == 1 and hook[0].get("n_affaiblis") == 152 and hook[0].get("n_renforces") == 17
            and hook[0].get("n_refuses") == 0 and hook[0].get("dataset_intact") is True and hook[0].get("n_episodes") == 169
            and len(rat) == 1 and rat[0].get("nuit") == 2
        ),
    }
    DIR.mkdir(parents=True, exist_ok=True)
    C.write_json(CONTRAT_J, doc)
    return doc


def contrat_episodes() -> dict:
    live_b = (ROOT / E_REL).read_bytes()
    snap_b = _git_show(REF_S70, E_REL)
    s72_b = _git_show(REF_S72, E_REL)
    a = json.loads(snap_b.decode("utf-8"))
    b = json.loads(live_b.decode("utf-8"))
    ea, eb = a.get("episodes") or {}, b.get("episodes") or {}
    champs = Counter()
    mod = 0
    trans_p = Counter()
    trans_s = Counter()
    nuits_trans = Counter()
    for k in ea:
        if ea[k] != eb.get(k):
            mod += 1
            for f in sorted(set(ea[k]) | set(eb.get(k, {}))):
                if ea[k].get(f) != eb.get(k, {}).get(f):
                    champs[f] += 1
                    if f == "poids_acces":
                        trans_p[f"{round(float(ea[k][f]), 4)}->{round(float(eb[k][f]), 4)}"] += 1
                    if f == "dernier_statut":
                        trans_s[f"{ea[k][f]}->{eb[k][f]}"] += 1
                    if f == "nuits":
                        nuits_trans[f"{ea[k][f]}->{eb[k][f]}"] += 1
    avant_statuts = Counter(str(e.get("dernier_statut")) for e in ea.values())
    apres_statuts = Counter(str(e.get("dernier_statut")) for e in eb.values())
    hook = [x for x in C.lire_jsonl(ROOT / HOOK) if x.get("nuit") == 2 and x.get("jour") == "2026-12-26"]
    sha_scelle = _seuil_sha(E_REL)
    doc = {
        "schema": "numenia.s73.divergence.contrat/1", "session": C.SESSION, "date": C.now_iso(),
        "fichier": E_REL,
        "type_divergence": "poids d'episodes mis a jour par la nuit reelle 2 (hook tri LoRA en rattrapage)",
        "divergence_legitime": True,
        "cause_exacte": ("la nuit 2 reelle (hook tri LoRA, rattrapage jour 2026-12-26 execute le 2026-12-27 00:26 locale) a revise les 169 episodes du store : "
                         "17 renforces (poids 1.08 -> 1.16) et 152 affaiblis (137 x 0.96 -> 0.9216, 15 x 1.08 -> 1.0368), tous passes de nuits=1 a nuits=2 ; "
                         "coherent avec journal_tri_lora.jsonl (nuit 2 : 17 renforces, 152 affaiblis, 0 refuses, 169 episodes). "
                         "Ce n'est PAS la correction du compteur S72 (60/non-maitrise) qui n'ecrit pas ce store."),
        "pas_la_correction_compteur_s72": True,
        "sha256_scelle_s70": sha_scelle,
        "sha256_vivant": C.sha256_file(ROOT / E_REL),
        "sha256_instantane_5dfbe3f_lf": _sha(_lf(snap_b)),
        "sha256_vivant_lf": _sha(_lf(live_b)),
        "sha256_instantane_s72_15780f8_lf": _sha(_lf(s72_b)),
        "identique_instantane_s72_modulo_crlf": bool(_lf(live_b) == _lf(s72_b)),
        "n_episodes_avant": len(ea), "n_episodes_apres": len(eb), "memes_ids": bool(set(ea) == set(eb)),
        "episodes_modifies": mod,
        "champs_modifies": dict(champs),
        "transitions_poids_acces": dict(trans_p),
        "transitions_dernier_statut": dict(trans_s),
        "transitions_nuits": dict(nuits_trans),
        "statuts_avant": dict(avant_statuts), "statuts_apres": dict(apres_statuts),
        "top_level_avant": {"date": a.get("date"), "jour": a.get("jour")},
        "top_level_apres": {"date": b.get("date"), "jour": b.get("jour")},
        "porte_entree": ("hook nocturne trace : journal_tri_lora.jsonl entree nuit 2 + rattrapages.jsonl entree jour_manque 2026-12-26 ; aucune ecriture hors journal"),
        "preuve_hook": {"entrees_nuit2": len(hook), "entree": hook[0] if hook else None},
        "lignes_concernees": "169/169 entrees episodes modifiees (champs nuits, poids_acces, derniere_maj, dernier_raison, dernier_statut) + date/jour top-level ; aucune entree ajoutee ou supprimee",
        "lien_erratum": ERRATA,
        "decision": "CONTRAT_DE_DIVERGENCE_PUBLIE — le vivant est la reference documentee ; aucune restauration, aucun sceau S70 reecrit",
        "restauration": False,
        "vivant_reference_documentee": True,
        "critere_ok": bool(
            len(ea) == 169 and len(eb) == 169 and set(ea) == set(eb) and mod == 169
            and dict(champs) == {"derniere_maj": 169, "derniere_raison": 85, "dernier_statut": 15, "nuits": 169, "poids_acces": 169}
            and dict(nuits_trans) == {"1->2": 169}
            and dict(trans_p) == {"0.96->0.9216": 137, "1.08->1.16": 17, "1.08->1.0368": 15}
            and dict(trans_s) == {"renforce->affaibli": 15}
            and dict(avant_statuts) == {"affaibli": 137, "renforce": 32}
            and dict(apres_statuts) == {"affaibli": 152, "renforce": 17}
            and a.get("date") == "2026-12-25T22:57:05+00:00" and a.get("jour") == "2026-12-25"
            and b.get("date") == "2026-12-26T23:26:43+00:00" and b.get("jour") == "2026-12-26"
            and sha_scelle == "46ecffbefab21aef7055ea4ef253ae6fc6d04f73e69bc379377188e5b37028e3"
            and C.sha256_file(ROOT / E_REL) != sha_scelle
            and _lf(live_b) == _lf(s72_b)
            and len(hook) == 1 and hook[0].get("n_renforces") == 17 and hook[0].get("n_affaiblis") == 152
            and hook[0].get("n_refuses") == 0 and hook[0].get("n_episodes") == 169 and hook[0].get("dataset_intact") is True
        ),
    }
    DIR.mkdir(parents=True, exist_ok=True)
    C.write_json(CONTRAT_E, doc)
    return doc


def scanner_et_auditer(contrats: dict) -> dict:
    """Scanne vivant vs instantane scelle pour S69, S70, S71, S72 ; 0 divergence non expliquee."""
    chemins = {J_REL: C.rel(CONTRAT_J), E_REL: C.rel(CONTRAT_E)}
    expliques = {}
    for rel, c in contrats.items():
        expliques[rel] = {"contrat": chemins.get(rel), "legitime": bool(c.get("divergence_legitime")),
                           "sha_scelle": c.get("sha256_scelle_s70"), "sha_vivant": c.get("sha256_vivant")}
    scan = {}
    shas_av = {t: C.sha256_file(ROOT / p) for t, p in TIERS.items()}
    toutes_div = []
    for tier, p in TIERS.items():
        doc = C.load_json(ROOT / p, {}) or {}
        entrees = doc.get("scellements") or []
        div = []
        valides = 0
        for e in entrees:
            f = ROOT / str(e.get("fichier"))
            sha = C.sha256_file(f) if f.exists() else None
            if sha == e.get("sha256"):
                valides += 1
            else:
                div.append({"fichier": e.get("fichier"), "sha256_scelle": e.get("sha256"), "sha256_vivant": sha,
                            "explique_par_contrat": e.get("fichier") in expliques,
                            "contrat": (expliques.get(e.get("fichier")) or {}).get("contrat"),
                            "legitime": (expliques.get(e.get("fichier")) or {}).get("legitime", False)})
                toutes_div.append({"tier": tier, **div[-1]})
        scan[tier] = {"n": len(entrees), "n_valides": valides, "n_divergents": len(div), "divergents": div}
    shas_ap = {t: C.sha256_file(ROOT / p) for t, p in TIERS.items()}
    non_expliquees = [d for d in toutes_div if not d["explique_par_contrat"]]
    illegitimes = [d for d in toutes_div if d["explique_par_contrat"] and not d["legitime"]]
    # Corroboration de l'instantane S70 scelle (lecture seule)
    try:
        import s72_tpm as T
        inst = T.verifier_s70_instantane_scelle()
        viv = T.verifier_s70_vivant()
        s70_inst = {"ok": inst.get("ok"), "n": inst.get("n"), "n_valides": inst.get("n_valides"), "ref": inst.get("ref")}
        s70_viv = {"ok": viv.get("ok"), "n": viv.get("n"), "n_valides": viv.get("n_valides"),
                   "fichiers_non_valides": viv.get("fichiers_non_valides")}
    except Exception as exc:  # pragma: no cover
        s70_inst = {"erreur": str(exc)}
        s70_viv = {"erreur": str(exc)}
    regle = {
        "enonce": ("A partir de S73, TOUTE divergence vivant/instantane detectee declenche, a la session SUIVANTE, soit un CONTRAT DE DIVERGENCE publie "
                   "(cause exacte, lignes concernees, lien erratum, si legitime) soit une RESTAURATION depuis l'instantane scelle + faute publiee en tete "
                   "+ recherche de la porte d'entree (si illegitime). Aucune divergence silencieuse toleree : seuil 0, jamais plus de 25/27."),
        "seuil_divergences_silencieuses": 0,
        "delai": "session suivante",
        "session_suivante_doit_scanner": True,
    }
    doc = {
        "schema": "numenia.s73.divergence.audit/1", "session": C.SESSION, "date": C.now_iso(),
        "objet": "fin de la regle : 25/27 -> explique par 2 contrats de divergence, 0 divergence non expliquee, aucune restauration ; toute divergence future = contrat ou restauration a la session suivante",
        "scan_vivant_vs_instantane": scan,
        "total_sceaux_scannes": sum(v["n"] for v in scan.values()),
        "total_valides_vivant": sum(v["n_valides"] for v in scan.values()),
        "total_divergents": len(toutes_div),
        "divergences_expliquees_par_contrat": sum(1 for d in toutes_div if d["explique_par_contrat"]),
        "divergences_non_expliquees": len(non_expliquees),
        "divergences_illegitimes": len(illegitimes),
        "restauration_requise": bool(non_expliquees or illegitimes),
        "restauration_effectuee": False,
        "raison_sans_restauration": "les 2 divergences sont legitimes et tracees (nuit 2 reelle, hook tri LoRA) : contrats publies, le vivant devient la reference documentee ; aucun fichier vivant modifie",
        "s70_instantane_scelle": s70_inst,
        "s70_vivant": s70_viv,
        "scellements_inchanges": bool(shas_av == shas_ap),
        "scellements_sha256": shas_av,
        "contrats": {rel: {"chemin": chemins.get(rel), "decision": c.get("decision"), "restauration": c.get("restauration"),
                           "critere_ok": c.get("critere_ok")} for rel, c in contrats.items()},
        "regle_fin_divergence": regle,
        "ok": bool(len(toutes_div) == 2 and not non_expliquees and not illegitimes and shas_av == shas_ap
                   and all(c.get("critere_ok") and c.get("divergence_legitime") and not c.get("restauration") for c in contrats.values())
                   and scan["S70"]["n_divergents"] == 2 and scan["S70"]["n_valides"] == 25
                   and all(scan[t]["n_divergents"] == 0 for t in ("S69", "S71", "S72"))
                   and s70_inst.get("ok") is True and s70_inst.get("n_valides") == 27
                   and s70_viv.get("n_valides") == 25),
    }
    C.write_json(AUDIT_PATH, doc)
    return doc


def construire() -> dict:
    cj = contrat_journal()
    ce = contrat_episodes()
    audit = scanner_et_auditer({J_REL: cj, E_REL: ce})
    C.journaliser("S73-C-divergence-contrats",
                  "vivant vs instantane S70 : les 2 fichiers divergents (journal_oubli_lora.jsonl 137->289 lignes, episodes_lora_poids.json 169/169 modifies) ont diverge par la nuit 2 reelle (hook tri LoRA en rattrapage, trace) et non par la correction du compteur S72 ; divergence LEGITIME -> 2 contrats de divergence publies (vivant = reference documentee), 0 restauration, sceaux S70 non reecrits ; scan S69/S70/S71/S72 = 94/96 valides + 2 expliques, 0 non expliquee ; regle S73 : toute divergence declenche contrat ou restauration a la session suivante (seuil 0)",
                  [CONTRAT_J, CONTRAT_E, AUDIT_PATH],
                  {"contrats": 2, "s70_valides": 25, "s70_divergents": 2, "non_expliquees": 0, "ok": audit.get("ok")})
    return {"journal": cj, "episodes": ce, "audit": audit}


def verifier() -> dict:
    cj = C.load_json(CONTRAT_J, {}) or {}
    ce = C.load_json(CONTRAT_E, {}) or {}
    au = C.load_json(AUDIT_PATH, {}) or {}
    ctl = []
    ok_c1 = bool(cj.get("critere_ok") is True and cj.get("divergence_legitime") is True and cj.get("restauration") is False
                 and cj.get("lignes_scellees") == 137 and cj.get("lignes_vivantes") == 289 and cj.get("prefixe_identique") is True
                 and (cj.get("ajout") or {}).get("n") == 152 and (cj.get("ajout") or {}).get("simule_false") is True
                 and (cj.get("ajout") or {}).get("tous_provenance_verifiee") is True
                 and (cj.get("ajout") or {}).get("jour") == {"2026-12-26": 152}
                 and (cj.get("ajout") or {}).get("nuit") in ({"2": 152}, {2: 152})
                 and cj.get("pas_la_correction_compteur_s72") is True
                 and cj.get("identique_instantane_s72_modulo_crlf") is True
                 and cj.get("vivant_reference_documentee") is True
                 and len(cj.get("lien_erratum") or []) >= 2
                 and cj.get("sha256_vivant") == C.sha256_file(ROOT / J_REL)
                 and cj.get("sha256_vivant") != cj.get("sha256_scelle_s70"))
    ctl.append(C.controle(
        "C1-contrat-journal-oubli-lora",
        "C1 — journal_oubli_lora.jsonl : cause exacte identifiee = ecriture de la nuit 2 reelle (hook tri LoRA en rattrapage, trace journal_tri_lora.jsonl + rattrapages.jsonl), PAS la correction du compteur S72 ; divergence LEGITIME -> contrat de divergence publie (137 lignes scellees conservees a l'identique, lignes 138-289 ajoutees le 2026-12-26T23:26:43+00:00, jour 2026-12-26, nuit 2, type episode_affaibli, simule false, provenance verifiee) ; vivant = reference documentee, aucune restauration, aucun sceau reecrit",
        "PASS" if ok_c1 else "ECHEC", None if ok_c1 else "majeure",
        "Lecture du fichier vivant, des blobs git scelles 5dfbe3f et de l'instantane S72 15780f8 (normalisation CRLF->LF), comparaison ligne a ligne du prefixe et analyse des 152 lignes ajoutees ; recoupement avec journal_tri_lora.jsonl et rattrapages.jsonl ; verification du sha256 vivant contre le contrat.",
        {"lignes_scellees": cj.get("lignes_scellees"), "lignes_vivantes": cj.get("lignes_vivantes"),
         "prefixe_identique": cj.get("prefixe_identique"), "ajout": cj.get("ajout"),
         "identique_s72": cj.get("identique_instantane_s72_modulo_crlf"), "sha256_scelle": cj.get("sha256_scelle_s70"),
         "sha256_vivant": cj.get("sha256_vivant"), "lien_erratum": cj.get("lien_erratum"),
         "preuve_hook": cj.get("preuve_hook"), "decision": cj.get("decision")},
    ))
    ok_c2 = bool(ce.get("critere_ok") is True and ce.get("divergence_legitime") is True and ce.get("restauration") is False
                 and ce.get("n_episodes_avant") == 169 and ce.get("episodes_modifies") == 169
                 and ce.get("champs_modifies") == {"derniere_maj": 169, "derniere_raison": 85, "dernier_statut": 15, "nuits": 169, "poids_acces": 169}
                 and ce.get("transitions_poids_acces") == {"0.96->0.9216": 137, "1.08->1.16": 17, "1.08->1.0368": 15}
                 and ce.get("statuts_avant") == {"affaibli": 137, "renforce": 32}
                 and ce.get("statuts_apres") == {"affaibli": 152, "renforce": 17}
                 and ce.get("pas_la_correction_compteur_s72") is True
                 and ce.get("identique_instantane_s72_modulo_crlf") is True
                 and ce.get("vivant_reference_documentee") is True
                 and len(ce.get("lien_erratum") or []) >= 2
                 and ce.get("sha256_vivant") == C.sha256_file(ROOT / E_REL)
                 and ce.get("sha256_vivant") != ce.get("sha256_scelle_s70"))
    ctl.append(C.controle(
        "C2-contrat-episodes-lora-poids",
        "C2 — episodes_lora_poids.json : cause exacte = revision par la nuit 2 reelle (hook tri LoRA) ; divergence LEGITIME -> contrat de divergence publie : 169/169 episodes modifies (nuits 1->2 ; poids 137 x 0.96->0.9216, 15 x 1.08->1.0368, 17 x 1.08->1.16 ; statuts 137 affaibli + 32 renforce -> 152 affaibli + 17 renforce ; date/jour top-level 2026-12-25 -> 2026-12-26), coherent avec le hook (17 renforces, 152 affaiblis, 0 refuses, 169 episodes, dataset intact) ; vivant = reference documentee, aucune restauration",
        "PASS" if ok_c2 else "ECHEC", None if ok_c2 else "majeure",
        "Comparaison structuree JSON entre l'instantane scelle 5dfbe3f, l'instantane S72 15780f8 et le vivant ; comptage des champs modifies, transitions de poids et de statuts ; recoupement avec journal_tri_lora.jsonl ; controle du sha256 vivant.",
        {"n_episodes": ce.get("n_episodes_apres"), "episodes_modifies": ce.get("episodes_modifies"),
         "champs_modifies": ce.get("champs_modifies"), "transitions_poids": ce.get("transitions_poids_acces"),
         "statuts_avant": ce.get("statuts_avant"), "statuts_apres": ce.get("statuts_apres"),
         "top_level_avant": ce.get("top_level_avant"), "top_level_apres": ce.get("top_level_apres"),
         "identique_s72": ce.get("identique_instantane_s72_modulo_crlf"), "preuve_hook": ce.get("preuve_hook"),
         "decision": ce.get("decision")},
    ))
    scan = au.get("scan_vivant_vs_instantane") or {}
    regle = au.get("regle_fin_divergence") or {}
    ok_c3 = bool(
        au.get("ok") is True and au.get("total_divergents") == 2 and au.get("divergences_expliquees_par_contrat") == 2
        and au.get("divergences_non_expliquees") == 0 and au.get("divergences_illegitimes") == 0
        and au.get("restauration_requise") is False and au.get("restauration_effectuee") is False
        and au.get("scellements_inchanges") is True
        and (scan.get("S70") or {}).get("n_valides") == 25 and (scan.get("S70") or {}).get("n_divergents") == 2
        and all((scan.get(t) or {}).get("n_divergents") == 0 for t in ("S69", "S71", "S72"))
        and (scan.get("S69") or {}).get("n_valides") == 19 and (scan.get("S71") or {}).get("n_valides") == 21
        and (scan.get("S72") or {}).get("n_valides") == 29
        and (au.get("s70_instantane_scelle") or {}).get("n_valides") == 27
        and (au.get("s70_vivant") or {}).get("n_valides") == 25
        and regle.get("seuil_divergences_silencieuses") == 0 and regle.get("session_suivante_doit_scanner") is True
        and "CONTRAT DE DIVERGENCE" in str(regle.get("enonce")) and "RESTAURATION" in str(regle.get("enonce"))
        and len(au.get("contrats") or {}) == 2
        and all((au.get("contrats") or {}).get(k, {}).get("restauration") is False for k in (J_REL, E_REL))
    )
    ctl.append(C.controle(
        "C3-audit-divergence-0-non-expliquee",
        "C3 — audit vivant/instantane S69+S70+S71+S72 : 94/96 sceaux valides en vivant, 2 divergents S70 couverts par 2 contrats de divergence legitimes, 0 divergence non expliquee, 0 illegitime, 0 restauration, sceaux inchanges (instantane S70 27/27, vivant 25/27 explique) ; regle de fin publiee : a partir de S73 toute divergence declenche un contrat ou une restauration a la session SUIVANTE, seuil silencieux 0 (jamais plus de 25/27)",
        "PASS" if ok_c3 else "ECHEC", None if ok_c3 else "majeure",
        "Scan independant des 96 sceaux S69/S70/S71/S72 contre les fichiers vivants (sha256), rapprochement avec les 2 contrats, verification TPM de l'instantane S70 scelle 5dfbe3f et du vivant, controle de l'invariance des fichiers de scellement et de la publication de la regle de fin.",
        {"scan": {t: {"n": (scan.get(t) or {}).get("n"), "n_valides": (scan.get(t) or {}).get("n_valides"),
                      "n_divergents": (scan.get(t) or {}).get("n_divergents")} for t in ("S69", "S70", "S71", "S72")},
         "total_divergents": au.get("total_divergents"), "non_expliquees": au.get("divergences_non_expliquees"),
         "restauration_requise": au.get("restauration_requise"), "scellements_inchanges": au.get("scellements_inchanges"),
         "s70_instantane": au.get("s70_instantane_scelle"), "s70_vivant": au.get("s70_vivant"),
         "regle_fin_divergence": regle, "contrats": au.get("contrats")},
    ))
    ok = all(c["statut"] == "PASS" for c in ctl)
    return {"ok": ok, "n_pass": sum(1 for c in ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S73 C — divergence vivant/instantane : contrats de divergence ou restauration.")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args()
    if a.construire:
        r = construire()
        print(json.dumps({"ok": r["audit"].get("ok"), "contrats": 2,
                          "scan": {t: {"n": v.get("n"), "valides": v.get("n_valides"), "divergents": v.get("n_divergents")} for t, v in (r["audit"].get("scan_vivant_vs_instantane") or {}).items()},
                          "non_expliquees": r["audit"].get("divergences_non_expliquees"),
                          "restauration_requise": r["audit"].get("restauration_requise")}, ensure_ascii=False, indent=1))
        return 0 if r["audit"].get("ok") else 1
    if a.verifier:
        v = verifier()
        part = C.partie("C", "Vivant vs instantane : 25/27 explique par 2 contrats de divergence, 0 divergence silencieuse",
                        "Contrats de divergence pour les 2 fichiers S70 divergents (cause = nuit 2 reelle tracee, pas la correction du compteur S72), audit des 96 sceaux S69-S72, regle de fin publiee (contrat ou restauration a la session suivante).",
                        v["controles"], notes=["Les sceaux S70 ne sont pas reecrits ; aucun fichier vivant n'est restaure ; le vivant est la reference documentee par contrat ; seuil de divergence silencieuse = 0."])
        C.sauver("partie_c_divergence", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (a.construire or a.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
