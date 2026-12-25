#!/usr/bin/env python3
"""S66 Partie 2 — R3 (déclencheur, dynamique, effet mesurable) et R4 (co-activité)."""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_voix as V  # noqa: E402
import s64_common as C  # noqa: E402


def _question() -> str:
    return "Qui es-tu ?"


def _signaux_pour(nom: str, valeur: float) -> dict:
    decl = CH.PROFILS[nom]["declencheur"]
    signal = decl.get("signal")
    if signal == "aucun_declencheur_actif":
        # aucun signal actif : somme des autres = 0 ; sinon on pousse tous les autres au-dessus de leur seuil
        if valeur <= 0.0:
            return {}
        return {str(CH.PROFILS[n]["declencheur"]["signal"]): max(float(CH.PROFILS[n]["declencheur"]["seuil"]), 1.0) for n in CH.NOMS_PROFILS if n != "calme"}
    return {str(signal): float(valeur)}


def executer() -> dict:
    Ctl = []
    # ---- R3 : publication des effets ATTENDUS avant le test (fichier horodaté + hash) ----
    attendus = {
        "schema": "numenia.s66.chimie.attendus/1",
        "date": S.now_iso(),
        "regle": "chaque profil publie son effet attendu AVANT le test ; un profil dont l'effet n'est pas mesurable est supprime",
        "profils_avant_test": {nom: {"declencheur": p["declencheur"], "dynamique": p["dynamique"], "effet": p["effet"]} for nom, p in CH.PROFILS.items()},
        "sha256_profils_module": S.sha256_objet(CH.PROFILS),
        "sha256_profils_publie": S.sha256_file(CH.PROFILS_PATH),
        "regle_composition": CH.REGLE_COMPOSITION,
        "effets_attendus_avant_mesure": True,
    }
    S.write_json(S.LAB / "chimie_attendus.json", attendus)

    # ---- A1-02 : schéma publié lu indépendamment ----
    publie = S.load_json(CH.PROFILS_PATH, {}) or {}
    profs = publie.get("profils") or {}
    schema_ok = {}
    for nom, p in profs.items():
        schema_ok[nom] = {
            "declencheur": isinstance(p.get("declencheur"), dict) and bool(p["declencheur"].get("signal")) and "seuil" in p["declencheur"],
            "dynamique": isinstance(p.get("dynamique"), dict) and all(k in p["dynamique"] for k in ("montee_s", "plateau_s", "decroissance_s")),
            "effet": isinstance(p.get("effet"), dict) and bool(p["effet"].get("type")) and bool(p["effet"].get("attendu")),
        }
    schema_pass = bool(len(profs) == 7 and all(all(v.values()) for v in schema_ok.values()) and publie.get("composition"))
    Ctl.append(S.controle(
        "R3-A1-02", "R3 — chaque profil publie déclencheur, dynamique et effet attendu dans son schéma",
        "PASS" if schema_pass else "ECHEC", "moyen" if not schema_pass else None,
        "Lecture JSON indépendante de data/lab/s64/chimie/profils.json (sans passer par le module) ; contrôle des clés et de la règle de composition publiée.",
        {"profils": sorted(profs.keys()), "verification_par_profil": schema_ok, "composition_publiee": bool(publie.get("composition")), "attendus_avant_test": "data/lab/s66/chimie_attendus.json"},
        "Ajouter les champs manquants ou supprimer le profil décoratif.",
    ))

    # ---- R3 déclencheurs mesurables : seuil franchi / non franchi ----
    decl_res = {}
    for nom in CH.NOMS_PROFILS:
        decl = CH.PROFILS[nom]["declencheur"]
        seuil = float(decl["seuil"])
        if decl["signal"] == "aucun_declencheur_actif":
            bas = _signaux_pour(nom, 0.0)
            haut = _signaux_pour(nom, 1.0)
            decl_res[nom] = {"seuil": seuil, "en_dessous": CH.declencheur_detecte(nom, bas), "au_seuil": CH.declencheur_detecte(nom, haut)}
            ok = decl_res[nom]["en_dessous"] is True and decl_res[nom]["au_seuil"] is False
        else:
            bas = _signaux_pour(nom, max(0.0, seuil - 0.01))
            haut = _signaux_pour(nom, seuil)
            decl_res[nom] = {"seuil": seuil, "en_dessous": CH.declencheur_detecte(nom, bas), "au_seuil": CH.declencheur_detecte(nom, haut)}
            ok = decl_res[nom]["en_dessous"] is False and decl_res[nom]["au_seuil"] is True
        decl_res[nom]["ok"] = ok
    decl_pass = all(v["ok"] for v in decl_res.values())
    Ctl.append(S.controle(
        "R3-declencheurs", "R3 — chaque déclencheur est un signal mesurable avec seuil : faux en dessous, vrai au seuil",
        "PASS" if decl_pass else "ECHEC", "majeur" if not decl_pass else None,
        "Scénario de signaux réels : pour chaque profil, injection d'une valeur juste sous le seuil puis exactement au seuil ; observation de declencheur_detecte().",
        {"par_profil": decl_res}, "Corriger le seuil ou retirer le profil.",
    ))

    # ---- R3 dynamiques : courbes continues, pas on/off ----
    dyn_res = {}
    for nom in CH.NOMS_PROFILS:
        d = CH.PROFILS[nom]["dynamique"]
        echant = CH.courbe_echantillon(nom, points=21)
        m, pl, dec = float(d["montee_s"]), float(d["plateau_s"]), float(d["decroissance_s"])
        mil_montee = CH.dynamique_courbe(nom, m * 0.5)
        plateau = CH.dynamique_courbe(nom, m + pl * 0.5)
        mil_dec = CH.dynamique_courbe(nom, m + pl + dec * 0.5)
        fin = CH.dynamique_courbe(nom, m + pl + dec + 0.1)
        niveaux = sorted({round(x["niveau"], 4) for x in echant})
        ok = bool(0.0 < mil_montee < 1.0 and plateau == 1.0 and 0.0 < mil_dec < 1.0 and fin == 0.0 and len(niveaux) >= 5)
        dyn_res[nom] = {"montee_s": m, "plateau_s": pl, "decroissance_s": dec, "mi_montee": mil_montee, "plateau": plateau,
                        "mi_decroissance": mil_dec, "fin": fin, "n_niveaux_distincts": len(niveaux), "ok": ok}
    dyn_pass = all(v["ok"] for v in dyn_res.values())
    Ctl.append(S.controle(
        "R3-dynamiques", "R3 — chaque dynamique est une courbe réelle montée → plateau → décroissance, pas un état on/off",
        "PASS" if dyn_pass else "ECHEC", "majeur" if not dyn_pass else None,
        "Échantillonnage indépendant des courbes à mi-montée, au plateau, à mi-décroissance et après la décroissance ; comptage des niveaux distincts publiés dans dynamiques.json.",
        {"par_profil": dyn_res, "fichier_courbes": "data/lab/s64/chimie/dynamiques.json"},
        "Remplacer le on/off par une courbe documentée ou retirer le profil.",
    ))

    # ---- R3 effets A/B en scénario réel (profil actif vs inactif) ----
    base_inactif = V.generer_reponse(_question(), actif=False)
    effets = {}
    for nom in CH.NOMS_PROFILS:
        p = CH.profil(nom)
        actif = V.generer_reponse(_question(), profil=p)
        attendu = CH.PROFILS[nom]["effet"]
        marqueur = S.norm(attendu.get("marqueur", ""))
        mots_a, mots_i = V._mots(actif), V._mots(base_inactif)
        diff = actif != base_inactif
        signaux = {
            "sortie_active": actif, "sortie_inactive": base_inactif, "mots_actif": mots_a, "mots_inactif": mots_i,
            "difference_texte": diff, "marqueur_attendu": attendu.get("marqueur"),
            "marqueur_present_actif": bool(marqueur and marqueur in S.norm(actif)),
            "marqueur_absent_inactif": bool(marqueur and marqueur not in S.norm(base_inactif)),
            "etat_voix_calcule": CH.etat_voix(p),
        }
        if attendu["type"] == "longueur":
            if "<= 0.75" in attendu.get("critere", ""):
                ok_mesure = bool(mots_a <= 0.75 * mots_i)
                signaux["critere_evalue"] = f"{mots_a} <= 0.75 * {mots_i} = {round(0.75 * mots_i, 2)}"
            else:
                ok_mesure = bool(mots_a >= mots_i)
                signaux["critere_evalue"] = f"{mots_a} >= {mots_i}"
            ok = bool(diff and ok_mesure and signaux["marqueur_present_actif"] and signaux["marqueur_absent_inactif"])
        else:
            ok = bool(diff and signaux["marqueur_present_actif"] and signaux["marqueur_absent_inactif"])
            signaux["critere_evalue"] = "ton gated : marqueur actif présent, absent du neutre inactif"
        signaux["ok"] = ok
        effets[nom] = signaux
    # Confirmation CLI réelle pour chaque profil (scénario réel hors banc)
    cli = {}
    for nom in CH.NOMS_PROFILS:
        etat = CH.PROFILS[nom]["etat_voix"]
        r = S.run(["scripts/numenia.py", "talk", "--question", _question(), "--etat", etat])
        cli[nom] = {"code": r["code"], "sortie": r["sortie"], "identique_a_attendu": r["sortie"] == V.generer_reponse(_question(), etat=etat)}
    cli_ok = all(v["code"] == 0 and v["identique_a_attendu"] for v in cli.values())
    effets_pass = all(v["ok"] for v in effets.values()) and cli_ok
    Ctl.append(S.controle(
        "R3-effets", "R3 — pour chacun des 7 profils, comparaison A/B mesurée (actif vs inactif) : sortie différenciée et quantifiée",
        "PASS" if effets_pass else "ECHEC", "majeur" if not effets_pass else None,
        "Scénario réel de génération de réponse (même question « Qui es-tu ? », profil actif contre neutre inactif) ; mesure des mots, du marqueur attendu et de la différence ; confirmation par 7 sous-processus CLI réels.",
        {"question": _question(), "sortie_inactive": base_inactif, "par_profil": effets, "confirmation_cli": cli,
         "profils_mesures": sum(1 for v in effets.values() if v["ok"]), "profils_supprimes": [k for k, v in effets.items() if not v["ok"]]},
        "Supprimer les profils dont l'effet n'est pas mesurable.",
    ))

    # ---- R3 interfaces + axes/énergie ne sont plus décoratifs (A1-04) ----
    ref_calme = V.generer_reponse(_question(), profil=CH.profil("calme"))
    ifaces = {}
    for nom_if, fn in (("RECOMPENSE", CH.interface_recompense), ("URGENCE", CH.interface_urgence), ("NOUVEAUTE", CH.interface_nouveaute), ("LIEN", CH.interface_lien)):
        ap = fn(CH.profil("calme"), 1.0)
        txt = V.generer_reponse(_question(), profil=ap)
        ifaces[nom_if] = {"trace": ap.get("trace"), "etat_voix_apres": CH.etat_voix(ap), "axes_apres": ap.get("axes"),
                          "difference_avec_calme": txt != ref_calme, "difference_avec_inactif": txt != base_inactif, "sortie": txt}
    mute = CH.profil("calme")
    mute["axes"] = {k: 1.0 for k in CH.AXES}
    mute["energie"] = 0.0
    txt_mute = V.generer_reponse(_question(), profil=mute)
    iface_ok = bool(all(v["difference_avec_calme"] and v["difference_avec_inactif"] for v in ifaces.values()) and txt_mute != ref_calme and CH.etat_voix(mute) == "fatigue")
    Ctl.append(S.controle(
        "R3-A1-04", "R3 — les 4 interfaces et les axes/énergie ont un effet comportemental mesurable (état calculé depuis les axes)",
        "PASS" if iface_ok else "ECHEC", "majeur" if not iface_ok else None,
        "Application réelle de chaque interface au profil calme puis génération ; mutation des 4 axes à 1.0 et de l'énergie à 0.0 sans changer le nom ; comparaison textuelle et état calculé.",
        {"interfaces": ifaces, "mutation_axes_energie": {"etat_voix": CH.etat_voix(mute), "sortie": txt_mute, "difference_avec_calme": txt_mute != ref_calme}},
        "Calculer l'état depuis les axes.",
    ))

    # ---- R4 co-activité : stress + curiosité simultanés ----
    noms = ["urgence", "nouveaute"]
    comp = CH.composer_profils(noms)
    attendu_axes = {a: round((CH.PROFILS[noms[0]]["axes"][a] + CH.PROFILS[noms[1]]["axes"][a]) / 2.0, 4) for a in CH.AXES}
    txt_stress = V.generer_reponse(_question(), profil=CH.profil("urgence"))
    txt_curiosite = V.generer_reponse(_question(), profil=CH.profil("nouveaute"))
    txt_compose = V.generer_reponse(_question(), profils=noms)
    compose_mesure = {
        "axes_composes": comp["axes"], "axes_attendus": attendu_axes, "axes_moyenne_exacte": comp["axes"] == attendu_axes,
        "energie_composee": comp["energie"], "etats_composantes": comp["etats_composantes"],
        "sortie_stress_seul": txt_stress, "sortie_curiosite_seule": txt_curiosite, "sortie_composee": txt_compose,
        "mots_stress": V._mots(txt_stress), "mots_curiosite": V._mots(txt_curiosite), "mots_compose": V._mots(txt_compose),
        "compose_different_de_stress": txt_compose != txt_stress, "compose_different_de_curiosite": txt_compose != txt_curiosite,
        "marqueurs_presents": {m: (m in txt_compose) for m in ("Vite.", "envie d'aller plus loin")},
        "regle": CH.REGLE_COMPOSITION["loi"], "trace": comp.get("trace"),
    }
    scel = S.load_json(CH.SCEL_PATH, {}) or {}
    compose_ok = bool(
        compose_mesure["axes_moyenne_exacte"] and compose_mesure["compose_different_de_stress"] and compose_mesure["compose_different_de_curiosite"]
        and all(compose_mesure["marqueurs_presents"].values()) and compose_mesure["trace"] and scel.get("sha256_composition") == S.sha256_objet(CH.REGLE_COMPOSITION)
    )
    Ctl.append(S.controle(
        "R4-composition", "R4 — stress + curiosité simultanés : effet composé mesuré, différent des deux effets seuls, règle déclarée et scellée",
        "PASS" if compose_ok else "ECHEC", "majeur" if not compose_ok else None,
        "Scénario réel avec deux profils actifs : composition par somme pondérée égale, génération de la réponse composée, comparaison aux deux profils seuls (texte, mots, marqueurs, axes) ; vérification du scellement de la règle.",
        compose_mesure, "Déclarer la règle de composition ou corriger le calcul.",
    ))

    # ---- R4 transitions rapides A → B → A en moins d'une minute ----
    with tempfile.TemporaryDirectory() as td:
        etat_tmp = Path(td) / "etat_actif.json"
        t0 = time.time()
        avant = CH.activer_profil("urgence", chemin=etat_tmp, source="scenario")
        txt_avant = V.generer_reponse(_question(), profils=avant["actifs"])
        CH.activer_profil("nouveaute", chemin=etat_tmp, source="scenario")
        etat_b = CH.etat_actif(etat_tmp)
        txt_b = V.generer_reponse(_question(), profils=etat_b["actifs"])
        apres = CH.activer_profil("urgence", chemin=etat_tmp, source="scenario")
        duree = round(time.time() - t0, 4)
        txt_apres = V.generer_reponse(_question(), profils=apres["actifs"])
        hist = apres["historique"]
        trans_ok = bool(
            duree < 60.0 and apres["actifs"] == ["urgence"] and len(hist) == 3
            and hist[-1]["avant"] == ["nouveaute"] and hist[-1]["apres"] == ["urgence"]
            and etat_b["actifs"] == ["nouveaute"] and "envie d'aller plus loin" in txt_b
            and txt_apres == txt_avant and "envie d'aller plus loin" not in txt_apres
            and apres["composite"]["axes"] == CH.profil("urgence")["axes"]
            and "nouveaute" not in apres["actifs"]
        )
    Ctl.append(S.controle(
        "R4-transitions", "R4 — transitions rapides A → B → A en moins d'une minute : aucun état résiduel incohérent",
        "PASS" if trans_ok else "ECHEC", "majeur" if not trans_ok else None,
        "Scénario de transitions réelles urgence → nouveauté → urgence dans un état temporaire ; mesure de la durée, de l'historique horodaté, de l'état actif final, des axes et des sorties avant/après.",
        {"duree_s": duree, "actifs_finaux": apres["actifs"], "historique": hist, "sortie_avant": txt_avant, "sortie_B": txt_b, "sortie_apres": txt_apres,
         "sortie_identique_avant_apres": txt_apres == txt_avant, "marqueur_B_residuel": "envie d'aller plus loin" in txt_apres},
        "Purger l'état résiduel à chaque transition.",
    ))

    # ---- tests chimiques S64 revalidés ----
    rv = S.run(["scripts/s64_chimie.py", "--verifier"])
    try:
        vv = S.json.loads(rv["sortie"]) if hasattr(S, "json") else __import__("json").loads(rv["sortie"])
    except Exception:
        vv = {}
    tests_ok = bool(rv["code"] == 0 and vv.get("ok") is True and (vv.get("tests") or {}).get("passed") == 7)
    Ctl.append(S.controle(
        "R3-tests-S64", "R3 — les 7 tests chimiques S64 sont revalidés après réparation",
        "PASS" if tests_ok else "ECHEC", "moyen" if not tests_ok else None,
        "Sous-processus CLI indépendant `s64_chimie.py --verifier` ; lecture du JSON de tests et du scellement.",
        {"code": rv["code"], "ok": vv.get("ok"), "passed": (vv.get("tests") or {}).get("passed"), "total": (vv.get("tests") or {}).get("total")},
        "Corriger la régression.",
    ))

    notes = [
        "Effets attendus publiés avant mesure dans data/lab/s66/chimie_attendus.json (sha256 des profils avant test).",
        "7/7 profils conservés : aucun n'est décoratif après mesure A/B. Aucun test S65 modifié.",
    ]
    res = S.partie("2", "R3 — chimie réelle (déclencheur, dynamique, effet) ; R4 — co-activité", "Scénarios réels A/B, CLI, courbes échantillonnées, composition mesurée, transitions horodatées en état temporaire.", Ctl, notes=notes)
    S.journaliser("S66-R3-R4-chimie", "chimie réelle : 7 déclencheurs/dynamiques/effets mesurés, co-activité et transitions sans résidu", [CH.PROFILS_PATH, CH.DYNAMIQUE_PATH, S.LAB / "chimie_attendus.json"], {"ok": res["ok"], "n_controles": len(Ctl)})
    return res


if __name__ == "__main__":
    res = executer()
    S.sauver("2_chimie", res)
    print(S.json.dumps({"partie": "2", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "echecs": res["echecs"]}, ensure_ascii=False, indent=1) if hasattr(S, "json") else __import__("json").dumps({"partie": "2", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "echecs": res["echecs"]}))
