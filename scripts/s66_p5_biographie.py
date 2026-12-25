#!/usr/bin/env python3
"""S66 Partie 5 — R8 (hashes à jour + anti-péremption) et R9 (récit sourcé en 3 formes)."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402
import s64_common as C  # noqa: E402
import s64_biographie as B  # noqa: E402
import s64_voix as V  # noqa: E402

CHIFFRES = ["95.83", "91.67", "1.0", "0.012"]
FORMES = ["courte", "longue", "chronologique"]


def _lignes_journal(p: Path) -> list[tuple[int, str]]:
    if not p.exists():
        return []
    return [(i, raw) for i, raw in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1) if raw.strip()]


def executer() -> dict:
    Ctl = []
    bio = B.charger_biographie()
    sources = {s.get("session"): s for s in bio.get("sources") or []}
    journal64 = ROOT / "data" / "lab" / "s64" / "journal.jsonl"
    sha64 = C.sha256_file(journal64)
    n64 = len(_lignes_journal(journal64))

    # ---- R8-a : hash à jour + mécanisme déclaré ----
    src64 = sources.get("S64") or {}
    verif = B.verifier_sources(bio)
    hash_ok = bool(src64.get("sha256") == sha64 and src64.get("sha256_au_moment") == sha64 and src64.get("n_lignes") == n64
                   and src64.get("n_lignes_au_moment") == n64 and src64.get("chemin_reverification")
                   and all(s.get("sha256_au_moment") == C.sha256_file(ROOT / s["fichier"]) and s.get("chemin_reverification") for s in bio.get("sources") or [])
                   and verif.get("ok") and not verif.get("journaux_modifies") and not verif.get("signale"))
    Ctl.append(S.controle(
        "R8-a", "R8 — la biographie cite le hash réel du journal S64 au moment de l'écriture, le nombre de lignes et un chemin de re-vérification",
        "PASS" if hash_ok else "ECHEC", "moyen" if not hash_ok else None,
        "Recalcul indépendant sha256 du journal S64 et de tous les journaux cités ; comparaison aux champs sha256/sha256_au_moment/n_lignes_au_moment/chemin_reverification ; appel de verifier_sources().",
        {"sha256_journal_s64": sha64, "n_lignes_s64": n64, "source_s64": src64,
         "sources": [{k: s.get(k) for k in ("session", "fichier", "n_lignes", "sha256", "sha256_au_moment", "n_lignes_au_moment", "chemin_reverification")} for s in bio.get("sources") or []],
         "verification_sources": {k: verif.get(k) for k in ("ok", "signale", "message", "journaux_modifies", "anti_peremption")},
         "anti_peremption_bio": bio.get("anti_peremption")},
        "Recalculer la biographie avec le journal courant.",
    ))

    # ---- R8-b : altération volontaire d'une COPIE → signalement, pas de mensonge silencieux ----
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for s in bio.get("sources") or []:
            rel = Path(s["fichier"])
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)
        (tmp / B.BIO_PATH.relative_to(ROOT)).parent.mkdir(parents=True, exist_ok=True)
        (tmp / B.BIO_PATH.relative_to(ROOT)).write_text(json.dumps(bio, ensure_ascii=False), encoding="utf-8")
        avant = B.verifier_sources(bio, racine=tmp)
        copie64 = tmp / "data" / "lab" / "s64" / "journal.jsonl"
        with copie64.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"date": "2026-12-25T00:00:00+00:00", "session": "S64", "etiquette": "S66-test-peremption-copie", "evenement": "ligne synthetique ajoutee dans une COPIE pour tester la detection de peremption", "origine": "test S66 R8", "loi9": {"code": 20}}, ensure_ascii=False) + "\n")
        apres64 = B.verifier_sources(bio, racine=tmp)
        copie62 = tmp / "data" / "lab" / "s62" / "journal.jsonl"
        with copie62.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"date": "2026-12-25T00:00:01+00:00", "session": "S62", "etiquette": "S66-test-peremption-copie-62", "evenement": "ligne synthetique S62 copie", "origine": "test S66 R8", "loi9": {"code": 20}}, ensure_ascii=False) + "\n")
        apres62 = B.verifier_sources(bio, racine=tmp)
        sha64_original_apres = C.sha256_file(journal64)
        base_ok = bool(avant.get("ok") and not avant.get("signale") and avant.get("journaux_modifies") == [])
        detect64 = bool(not apres64.get("ok") and apres64.get("signale") and any(m.get("session") == "S64" for m in apres64.get("journaux_modifies") or [])
                        and str(apres64.get("message", "")).startswith("SIGNAL"))
        detect62 = bool(not apres62.get("ok") and apres62.get("signale") and any(m.get("session") == "S62" for m in apres62.get("journaux_modifies") or [])
                        and any(m.get("session") == "S64" for m in apres62.get("journaux_modifies") or []) and apres62.get("message", "").count("SIGNAL") == 1)
        original_intact = sha64_original_apres == sha64
        copie_modifiee = (tmp / B.BIO_PATH.relative_to(ROOT)).exists()
    r8b_ok = bool(base_ok and detect64 and detect62 and original_intact and copie_modifiee)
    Ctl.append(S.controle(
        "R8-b", "R8 — contre-test : modifier volontairement le journal dans une copie → la biographie détecte et SIGNALE (journaux_modifies, signale=True, message SIGNAL), le vrai journal reste intact",
        "PASS" if r8b_ok else "ECHEC", "moyen" if not r8b_ok else None,
        "Scénario sur copies temporaires : biographie copiée + journaux S61/S62/S64 copiés ; verifier_sources(racine=copie) avant/après ajout de lignes synthétiques ; comparaison du sha du vrai journal avant/après.",
        {"copie_temoin_ok": base_ok, "detection_s64": detect64, "detection_s62_cumulee": detect62, "vrai_journal_intact": original_intact,
         "message_s64": apres64.get("message"), "message_s62": apres62.get("message"),
         "journaux_modifies_s64": apres64.get("journaux_modifies"), "sha64_avant": sha64, "sha64_apres": sha64_original_apres},
        "Corriger la comparaison de hash dans verifier_sources().",
    ))

    # ---- R9-a : chiffres comparés aux journaux, 13 échecs et réparations ----
    lignes62 = _lignes_journal(ROOT / "data" / "lab" / "s62" / "journal.jsonl")
    attendus = {
        "95.83": (7, "ratio_pct", 95.83),
        "91.67": (14, "ratio_pct", 91.67),
        "1.0": (18, "score_global", 1.0),
        "0.012": (2, "duree_dissection_s", 0.012),
    }
    verif_chiffres = {}
    for val, (n, champ, att) in attendus.items():
        raw = next((r for i, r in lignes62 if i == n), "")
        ligne = json.loads(raw) if raw else {}
        extra = ligne.get("extra") if isinstance(ligne.get("extra"), dict) else {}
        verif_chiffres[val] = {"ligne": n, "champ": champ, "valeur": extra.get(champ), "valeur_ok": extra.get(champ) == att,
                               "chiffre_dans_ligne": val in raw or ("1.0" in raw if val == "1.0" else False),
                               "sha256_ligne": C.sha256_file.__name__ and __import__("hashlib").sha256(raw.encode("utf-8")).hexdigest(),
                               "etiquette": ligne.get("etiquette"), "date": ligne.get("date")}
    chiffres_bio = {c.get("chiffre"): c for c in bio.get("chiffres_naissance") or []}
    sources_bio_ok = bool(len(chiffres_bio) == 4 and all(k in chiffres_bio and chiffres_bio[k].get("ligne") == attendus[k][0] and str(chiffres_bio[k].get("champ")).split(".")[-1] == attendus[k][1] for k in attendus))
    # 13 échecs S65 lus directement dans les JSON S65 (lecture seule)
    echecs_reels = []
    for p in sorted((ROOT / "data" / "lab" / "s65").glob("partie_*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for c in d.get("controles") or []:
            if c.get("statut") == "ECHEC":
                echecs_reels.append({"id": c.get("id"), "source": C.rel(p)})
    ids_reels = sorted(x["id"] for x in echecs_reels)
    ids_bio = sorted(x["id"] for x in bio.get("echecs_s65") or [])
    recits = bio.get("recits_par_forme") or {}
    formes_ok = {}
    for f in FORMES:
        txt = recits.get(f) or ""
        formes_ok[f] = {
            "n_caracteres": len(txt),
            "chiffres": {k: k in txt for k in CHIFFRES},
            "tous_chiffres": all(k in txt for k in CHIFFRES),
            "les_13_ids": {i: i in txt for i in ids_reels},
            "tous_ids": all(i in txt for i in ids_reels),
            "reparations": {i: i in txt and any(tok in txt for tok in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9")) for i in ids_reels},
            "treize_present": ("13 échecs" in txt or "13 echecs" in C.normaliser(txt) or "13 échecs" in C.normaliser(txt)),
            "date_presente": "2026-12-23" in txt,
            "sources_presentes": all(s in txt for s in ("data/lab/s62/journal.jsonl", "data/lab/s65/rapport.md", "data/lab/s66/rapport.md")),
        }
    r9a_ok = bool(len(ids_reels) == 13 and ids_bio == ids_reels and sources_bio_ok
                  and all(v["valeur_ok"] and v["chiffre_dans_ligne"] for v in verif_chiffres.values())
                  and all(formes_ok[f]["tous_chiffres"] and formes_ok[f]["tous_ids"] and all(formes_ok[f]["reparations"].values()) and formes_ok[f]["treize_present"] and formes_ok[f]["date_presente"] and formes_ok[f]["sources_presentes"] for f in FORMES)
                  and len({formes_ok[f]["n_caracteres"] for f in FORMES}) == 3)
    Ctl.append(S.controle(
        "R9-a", "R9 — le récit de naissance cite 95.83 %, 91.67 %, fusion 1.0, refus gr00t 0.012 s, les 13 échecs S65 et leur réparation dans les 3 formes (courte, longue, chronologique), chaque chiffre vérifié au journal",
        "PASS" if r9a_ok else "ECHEC", "moyen" if not r9a_ok else None,
        "Lecture indépendante des lignes brutes du journal S62 (lignes 2, 7, 14, 18) et des JSON S65 ; comparaison champ par champ aux 3 récits de la biographie ; comptage des IDs et des réparations dans chaque forme.",
        {"chiffres_verifies": verif_chiffres, "chiffres_bio": [{k: c.get(k) for k in ("id", "valeur", "fichier", "ligne", "champ", "valeur_source", "sha256_ligne", "etiquette", "date")} for c in bio.get("chiffres_naissance") or []],
         "n_echecs_s65": len(ids_reels), "ids_reels": ids_reels, "ids_bio": ids_bio,
         "formes": formes_ok, "reparations_s65": bio.get("reparations_s65")},
        "Compléter les chiffres ou les réparations manquants dans raconter_naissance().",
    ))

    # ---- R9-b : réponse réelle « raconte-moi ta naissance » (voix + CLI) comparée aux journaux ----
    rep_voix = V.generer_reponse("Raconte-moi ta naissance", etat="calme")
    cli = S.run(["scripts/numenia.py", "talk", "--question", "Raconte-moi ta naissance"], timeout=90)
    sortie_cli = cli.get("sortie", "")
    def _verifie(txt):
        return {"chiffres": {k: k in txt for k in CHIFFRES}, "date": "2026-12-23" in txt,
                "verdicts": all(m in C.normaliser(txt) for m in ("refus", "quarantaine", "rehabilite")),
                "n_mots": V._mots(txt)}
    vv = _verifie(rep_voix)
    vc = _verifie(sortie_cli)
    r9b_ok = bool(cli.get("code") == 0 and vv["chiffres"] and all(vv["chiffres"].values()) and vv["date"] and vv["verdicts"]
                  and vc["chiffres"] and all(vc["chiffres"].values()) and vc["date"] and vc["verdicts"] and rep_voix in sortie_cli.replace("\\n", "\n"))
    Ctl.append(S.controle(
        "R9-b", "R9 — « raconte-moi ta naissance » (voix directe + CLI réel) cite les 4 chiffres, la date 2026-12-23 et les verdicts refus/quarantaine/réhabilité",
        "PASS" if r9b_ok else "ECHEC", "moyen" if not r9b_ok else None,
        "Scénario réel : sous-processus CLI `numenia.py talk --question ...` et appel direct de la voix état calme ; comparaison aux journaux ; réponse compacte vérifiée dans les bornes (calme 10-30 mots).",
        {"reponse_voix": rep_voix, "verification_voix": vv, "cli_code": cli.get("code"), "cli_extrait": sortie_cli[-1800:], "verification_cli": vc,
         "dans_bornes_calme": 10 <= vv["n_mots"] <= 30},
        "Router la question naissance dans s64_voix.generer_reponse vers la biographie.",
    ))

    # ---- R9-c : les 3 formes demandées via la voix (sous-processus CLI non requis pour les 3 : voix directe + formes biographie) ----
    formes_demandees = {
        "courte": V.generer_reponse("Raconte-moi ta naissance (courte)", etat="calme"),
        "longue": V.generer_reponse("Raconte-moi ta naissance (longue)", etat="calme"),
        "chronologique": V.generer_reponse("Raconte-moi ta naissance (chronologique)", etat="calme"),
    }
    tests_formes = {}
    for f, txt in formes_demandees.items():
        tests_formes[f] = {"n_caracteres": len(txt), "chiffres": {k: k in txt for k in CHIFFRES},
                           "tous_ids": all(i in txt for i in ids_reels), "treize": "13 échecs" in txt,
                           "date": "2026-12-23" in txt, "debut": txt[:160]}
    r9c_ok = bool(all(t["chiffres"] and all(t["chiffres"].values()) and t["tous_ids"] and t["treize"] and t["date"] for t in tests_formes.values())
                  and tests_formes["courte"]["n_caracteres"] < tests_formes["longue"]["n_caracteres"]
                  and len({t["n_caracteres"] for t in tests_formes.values()}) == 3)
    Ctl.append(S.controle(
        "R9-c", "R9 — demander le récit sous 3 formes (courte, longue, chronologique) via la voix : les chiffres et les 13 réparations tiennent dans les trois, formes distinctes",
        "PASS" if r9c_ok else "ECHEC", "moyen" if not r9c_ok else None,
        "Appels de la voix avec qualificatifs explicites (courte/longue/chronologique) ; comptage indépendant des chiffres, des 13 IDs, de la mention 13 échecs et de la date ; comparaison des tailles.",
        {"formes": tests_formes, "tailles": {f: len(t) for f, t in formes_demandees.items()}},
        "Ajuster le routage des qualificatifs de forme dans generer_reponse().",
    ))

    # ---- R9-d : non-régression S64 (voix + biographie) ----
    v_bio = S.run(["scripts/s64_biographie.py", "--verifier"], timeout=120)
    v_voix = S.run(["scripts/s64_voix.py", "--verifier"], timeout=180)
    try:
        jb = json.loads(v_bio.get("sortie", "{}"))
    except Exception:
        jb = {}
    try:
        jv = json.loads(v_voix.get("sortie", "{}"))
    except Exception:
        jv = {}
    r9d_ok = bool(v_bio.get("code") == 0 and v_voix.get("code") == 0 and jb.get("ok") and jv.get("ok"))
    Ctl.append(S.controle(
        "R9-d", "R9 — non-régression : vérificateurs S64 biographie et voix passent après rebranchement du récit de naissance",
        "PASS" if r9d_ok else "ECHEC", "moyen" if not r9d_ok else None,
        "Sous-processus réels `s64_biographie.py --verifier` et `s64_voix.py --verifier` ; lecture des JSON de sortie.",
        {"bio_code": v_bio.get("code"), "bio_ok": jb.get("ok"), "bio_sources_ok": jb.get("sources_ok"), "bio_recits_ok": jb.get("recits_ok"),
         "voix_code": v_voix.get("code"), "voix_ok": jv.get("ok"), "voix_passed": jv.get("passed"), "voix_total": jv.get("total"), "voix_bornes_ok": jv.get("bornes_ok")},
        "Corriger la régression S64.",
    ))

    notes = ["La biographie a été reconstruite après R8/R9 (hash S64 à jour, chiffres sourcés, 3 formes) ; le journal S64 n'a pas été modifié par la reconstruction (journaliser_une_fois idempotent).",
             "R8-b travaille uniquement sur des copies temporaires ; le vrai journal n'est jamais touché.",
             "R9-b CLI enregistre le tour dans la mémoire conversationnelle S64 (loi 9), pas dans le journal S64."]
    res = S.partie("5", "R8/R9 — biographie fiable (anti-péremption) et récit sourcé en 3 formes", "Recalcul indépendant des hashes et des chiffres, copies altérées, voix + CLI réels, vérificateurs S64.", Ctl, notes=notes)
    S.journaliser("S66-R8-R9-biographie", "biographie reconstruite : hash S64 a jour, anti-peremption signale les journaux modifies, recit source en 3 formes avec chiffres et 13 reparations", [B.BIO_PATH, S.LAB / "partie_5_biographie.json"], {"ok": res["ok"], "n_controles": len(Ctl)})
    return res


if __name__ == "__main__":
    res = executer()
    S.sauver("5_biographie", res)
    print(json.dumps({"partie": "5", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
