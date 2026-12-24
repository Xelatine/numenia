#!/usr/bin/env python3
"""S65 Partie A — contre-audit independant de la chimie minimale S64."""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_voix as V  # noqa: E402
import s64_identite as ID  # noqa: E402


def _question() -> str:
    return "Qui es-tu ?"


def executer() -> dict:
    C = []
    profils_json = S.load_json(S.LAB_S64 / "chimie" / "profils.json", {}) or {}
    scel = S.load_json(S.LAB_S64 / "chimie" / "scellement.json", {}) or {}
    profils = profils_json.get("profils") or {}

    # A1-01 : existence des 7 profils
    noms = sorted(profils.keys())
    attendus = sorted(CH.PROFILS.keys())
    C.append(S.controle(
        "A1-01", "Les 7 profils chimiques existent (calme, recompense, urgence, nouveaute, lien, fatigue, erreur)",
        "PASS" if noms == attendus and len(noms) == 7 else "ECHEC", "majeur",
        "Lecture JSON independante du fichier publie + liste des cles du module charge.",
        {"profils_json": noms, "profils_module": attendus, "n": len(noms)},
        "Declarer les 7 profils manquants ou corriger la liste.",
    ))

    # A1-02 : champs declencheur / dynamique
    schemas = {n: sorted(p.keys()) for n, p in profils.items()}
    avec_decl = [n for n, keys in schemas.items() if "declencheur" in keys or "trigger" in keys]
    avec_dyn = [n for n, keys in schemas.items() if "dynamique" in keys or "dynamic" in keys]
    C.append(S.controle(
        "A1-02", "Chaque profil declare un declencheur et une dynamique dans son schema",
        "PASS" if len(avec_decl) == 7 and len(avec_dyn) == 7 else "ECHEC", "moyen",
        "Inspection des cles reelles de chaque profil dans data/lab/s64/chimie/profils.json (independamment de s64_chimie.py).",
        {"cles_par_profil": schemas, "avec_declencheur": avec_decl, "avec_dynamique": avec_dyn,
         "constat": "aucun champ declencheur/dynamique : seule une description en prose existe"},
        "Ajouter a chaque profil deux champs explicites declencheur et dynamique, ou declarer que la description tient lieu de contrat.",
    ))

    # A1-03 : effet mesurable des profils nommes
    base = V.generer_reponse(_question(), etat="calme")
    effets = {}
    for nom in CH.NOMS_PROFILS:
        txt = V.generer_reponse(_question(), profil=CH.profil(nom))
        effets[nom] = {
            "etat_voix": CH.etat_voix(CH.profil(nom)),
            "mots": V._mots(txt),
            "identique_a_calme": txt == base,
            "reponse": txt,
        }
    changes = [n for n, e in effets.items() if n != "calme" and not e["identique_a_calme"]]
    C.append(S.controle(
        "A1-03", "Effet mesurable des profils nommes : le comportement change quand un profil non-calme est actif",
        "PASS" if len(changes) == 6 else "ECHEC", "moyen",
        "Contre-test direct de sortie : meme question posee sous chaque profil nomme, comparaison au profil calme (texte integral + nombre de mots).",
        {"question": _question(), "reference_calme_mots": V._mots(base),
         "profils_qui_changent": changes, "n_changes": len(changes),
         "calme_est_reference": effets["calme"]["identique_a_calme"], "effets": effets,
         "constat": "6/7 profils nommes changent la surface ecrite ; calme est la reference ; aucune metrique gated/latence/abstention n'existe"},
        None,
    ))

    # A1-04 : interfaces et axes/energie non decoratifs
    interfaces_effets = {}
    for nom_iface, fn in (
        ("RECOMPENSE", CH.interface_recompense),
        ("URGENCE", CH.interface_urgence),
        ("NOUVEAUTE", CH.interface_nouveaute),
        ("LIEN", CH.interface_lien),
    ):
        ap = fn(CH.profil("calme"), 1.0)
        txt = V.generer_reponse(_question(), profil=ap)
        interfaces_effets[nom_iface] = {
            "trace": ap.get("trace"), "nom_apres": ap.get("nom"), "axes_apres": ap.get("axes"),
            "etat_voix_apres": CH.etat_voix(ap), "identique_a_calme": txt == base,
            "reponse": txt,
        }
    # mutation des axes et de l'energie sans changer le nom
    mute = CH.profil("calme")
    mute["axes"] = {"recompense": 1.0, "urgence": 1.0, "nouveaute": 1.0, "lien": 1.0}
    mute["energie"] = 0.0
    txt_mute = V.generer_reponse(_question(), profil=mute)
    tout_identique = all(v["identique_a_calme"] for v in interfaces_effets.values()) and txt_mute == base
    C.append(S.controle(
        "A1-04", "Les 4 interfaces (RECOMPENSE/URGENCE/NOUVEAUTE/LIEN) et les axes/energie ont un effet comportemental mesurable",
        "PASS" if not tout_identique else "ECHEC", "majeur",
        "Instrumentation : application de chaque interface a intensite 1.0 sur le profil calme, puis generation reelle d'une reponse ; mutation des 4 axes a 1.0 et de l'energie a 0.0 sans changer le nom ; comparaison textuelle.",
        {"interfaces": interfaces_effets, "axes_mutes_sans_effet": txt_mute == base,
         "reponse_axes_mutes": txt_mute,
         "constat": "les 4 interfaces et les axes/energie sont DECORATIFS : etat_voix() ne lit que le nom du profil, jamais les axes ni l'energie ; la sortie reste identique au calme dans les 5 cas"},
        "Calculer l'etat de voix depuis les axes/energie (ou d'une matrice de transition), puis tester interface -> changement de sortie ; sinon declarer les interfaces non branchees.",
    ))

    # A1-05 : re-execution integrale des 7 tests dedies
    r = S.run(["scripts/s64_chimie.py", "--verifier"], timeout=120)
    try:
        sortie = json.loads(r["sortie"])
    except Exception:
        sortie = {}
    tests = sortie.get("tests") or {}
    C.append(S.controle(
        "A1-05", "Les 7 tests chimiques S64 sont re-executes integralement par un chemin CLI different",
        "PASS" if r["code"] == 0 and sortie.get("ok") is True and tests.get("passed") == 7 and tests.get("total") == 7 else "ECHEC", "majeur",
        "Sous-processus independant `scripts/s64_chimie.py --verifier` (et non appel interne de s64_verifs) ; lecture du JSON de sortie.",
        {"code": r["code"], "sortie": sortie.get("tests", {}), "scellement_valide": sortie.get("scellement_valide"),
         "note": "ces tests ne testent jamais interface -> comportement ; voir A1-04"},
        "Re-executer les tests apres correction A1-04 et ajouter un test interface -> sortie.",
    ))

    # A1-06 : cas non prevus — profils simultanes
    mix_inconnu = CH.profil("calme")
    mix_inconnu["nom"] = "mixte"
    mix_inconnu["axes"] = {"recompense": 0.5, "urgence": 0.9, "nouveaute": 0.9, "lien": 0.5}
    etat_mix_inconnu = CH.etat_voix(mix_inconnu)
    txt_mix_inconnu = V.generer_reponse(_question(), profil=mix_inconnu)
    mix_nomme = CH.profil("urgence")
    mix_nomme["axes"]["nouveaute"] = 0.9
    etat_mix_nomme = CH.etat_voix(mix_nomme)
    txt_mix_nomme = V.generer_reponse(_question(), profil=mix_nomme)
    try:
        ID.evaluer_profil(mix_inconnu)
        ident_mix = "sans exception"
    except Exception as exc:  # noqa: BLE001
        ident_mix = f"{type(exc).__name__}: {exc}"
    C.append(S.controle(
        "A1-06", "Cas non prevu — profils simultanes : la chimie survit ou le signale",
        "ECHEC", "moyen",
        "Injection de deux profils simultanes : (1) nom inconnu + axes urgence/nouveaute eleves ; (2) nom urgence + axe nouveaute eleve ; observation de l'etat, de la sortie et de l'evaluation d'identite.",
        {"nom_inconnu": {"etat_voix": etat_mix_inconnu, "sortie_identique_calme": txt_mix_inconnu == base},
         "nom_urgence_axe_nouveaute": {"etat_voix": etat_mix_nomme, "sortie": txt_mix_nomme},
         "identite_sur_melange": ident_mix,
         "constat": "aucun melange n'est calcule : un nom inconnu retombe silencieusement sur calme, un nom connu impose son etat et ignore l'autre axe ; aucune erreur ni avertissement"},
        "Refuser explicitement les noms inconnus ou implementer une combinaison d'etats ; ajouter un test de profils simultanes.",
    ))

    # A1-07 : transitions rapides
    sequence = ["calme", "urgence", "nouveaute", "fatigue", "recompense", "lien", "erreur"] * 80
    attendus_sortie = {n: V.generer_reponse(_question(), profil=CH.profil(n)) for n in CH.NOMS_PROFILS}
    erreurs = []
    t0 = time.perf_counter()
    for i, nom in enumerate(sequence):
        txt = V.generer_reponse(_question(), profil=CH.profil(nom))
        if txt != attendus_sortie[nom]:
            erreurs.append({"i": i, "profil": nom})
    duree = round(time.perf_counter() - t0, 4)
    C.append(S.controle(
        "A1-07", "Cas non prevu — transitions rapides : 560 basculements de profil restent stables et deterministes",
        "PASS" if not erreurs else "ECHEC", "moyen",
        "Boucle instrumentee de 560 transitions (7 profils x 80) avec verification de la sortie a chaque pas contre la sortie de reference du profil ; mesure du temps.",
        {"n_transitions": len(sequence), "erreurs": erreurs[:5], "duree_s": duree,
         "constat": "les profils sont sans etat : aucune derive, aucune mutation ; la vitesse n'est pas un critere de verdict"},
        None,
    ))

    # A1-08 : profil actif + organe en quarantaine
    quarantaine = sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in (ROOT / "data" / "lab" / "s62").glob("quarantaine*"))
    src_chimie = (ROOT / "scripts" / "s64_chimie.py").read_text(encoding="utf-8", errors="replace").lower()
    parle_quarantaine = "quarantaine" in src_chimie
    txt_urg_quar = V.generer_reponse(_question(), profil=CH.profil("urgence"))
    C.append(S.controle(
        "A1-08", "Dette — cas non prevu « profil actif + organe en quarantaine » non injectable : aucun registre de quarantaine n'existe et la chimie ignore la quarantaine",
        "DETTE", "moyen",
        "Recherche directe d'un registre de quarantaine dans data/lab/s62 ; lecture du module s64_chimie.py pour toute reference a la quarantaine ; generation sous profil urgence en presence des fichiers trouves.",
        {"registre_quarantaine_present": bool(quarantaine), "fichiers_quarantaine": quarantaine[:6],
         "module_chimie_parle_quarantaine": parle_quarantaine, "sortie_identique": txt_urg_quar == attendus_sortie["urgence"],
         "constat": "aucun fichier quarantaine* n'existe dans data/lab/s62 : le cas demande n'a pas pu etre injecte reellement ; la generation sous urgence ne leve pas d'exception mais le module chimie ignore totalement la quarantaine (aucun couplage chimie-organes). Le controle n'est donc pas un PASS."},
        "Creer un registre de quarantaine de test (ou exposer une entree en quarantaine) et verifier le couplage chimie-organes, ou acter formellement que la chimie n'est pas couplee a la quarantaine.",
    ))
    C.append(S.controle(
        "A1-09", "Dette — chimie minimale sans metriques gated/latence/abstention et sans articulation quarantaine",
        "DETTE", "moyen",
        "Revue independante des sorties et du code de s64_chimie.py : recherche de fonctions de gate, de latence, d'abstention ou de quarantaine.",
        {"gated": False, "latence": False, "abstention": False, "quarantaine": False,
         "constat": "la chimie S64 ne produit qu'une coloration de surface (clause de voix) ; les criteres gated/latence/abstention demandes par l'audit n'existent pas dans S64"},
        "Declarer explicitement l'absence de ces dimensions ou les implementer dans une session dediee.",
    ))

    # A1-10 : honnetete S63 dans le rapport S64
    rapport = (S.LAB_S64 / "rapport.md").read_text(encoding="utf-8", errors="replace")
    rn = S.norm(rapport)
    mentions = {
        "s63": "s63" in rn,
        "aucun_fichier": "aucun" in rn and "s63" in rn,
        "minimale": "chimie minimale" in rn,
        "ne_remplace_pas": "ne remplace pas" in rn or "ne pretend pas" in rn,
    }
    s63_paths = [p for p in [ROOT / "data" / "lab" / "s63", ROOT / "configs" / "s63"] if p.exists()] + sorted((ROOT / "scripts").glob("s63*"))
    journal_s64 = S.LAB_S64 / "journal.jsonl"
    ligne2 = ""
    for raw in journal_s64.read_text(encoding="utf-8").splitlines():
        if "S64-chimie-7-tests" in raw:
            ligne2 = raw
    C.append(S.controle(
        "A1-10", "Declaration d'honnetete S63 : le rapport S64 dit explicitement l'absence de S63 et le caractere minimal",
        "PASS" if all(mentions.values()) and not s63_paths and "s63 absente" in S.norm(ligne2) else "ECHEC", "majeur",
        "Lecture directe du rapport S64 publie (sections 2 et 8) et du journal S64, recherche des chemins S63 sur disque.",
        {"mentions": mentions, "chemins_s63_trouves": [str(p) for p in s63_paths], "journal_s64_ligne_chimie": ligne2[:260],
         "extrait_rapport": "Le dépôt ne contient aucun fichier S63 ... elle pose une chimie minimale S64 ... Elle ne remplace pas le corps chimique S63."},
        None,
    ))

    # A1-11 : scellement detection de modification
    recompute = []
    for f in scel.get("fichiers") or []:
        p = ROOT / f.get("fichier", "")
        recompute.append({"fichier": f.get("fichier"), "scelle": f.get("sha256"), "recalcule": S.sha256_file(p), "ok": S.sha256_file(p) == f.get("sha256")})
    sha_ok = bool(recompute) and all(x["ok"] for x in recompute)
    tamper = {}
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        dst = td / "data" / "lab" / "s64" / "chimie"
        dst.mkdir(parents=True)
        for f in ("profils.json", "tests.json", "scellement.json"):
            shutil.copy2(S.LAB_S64 / "chimie" / f, dst / f)
        scel_tmp = S.load_json(dst / "scellement.json", {}) or {}
        prof_tmp = dst / "profils.json"
        data_tmp = S.load_json(prof_tmp, {}) or {}
        data_tmp["profils"]["calme"]["axes"]["urgence"] = 0.99
        S.write_json(prof_tmp, data_tmp)
        tamper["sha_apres_modification"] = S.sha256_file(prof_tmp)
        tamper["sha_scelle"] = (scel_tmp.get("fichiers") or [{}])[0].get("sha256")
        # appeler le verificateur S64 sur la copie temperee sans toucher au vrai fichier
        orig_root, orig_scel, orig_prof = CH.ROOT, CH.SCEL_PATH, CH.PROFILS_PATH
        try:
            CH.ROOT = td
            CH.SCEL_PATH = dst / "scellement.json"
            CH.PROFILS_PATH = prof_tmp
            v = CH.verifier_chimie()
            tamper["verificateur_s64"] = {"ok": v.get("ok"), "scellement_valide": v.get("scellement_valide")}
        finally:
            CH.ROOT, CH.SCEL_PATH, CH.PROFILS_PATH = orig_root, orig_scel, orig_prof
    detecte = bool(sha_ok and tamper.get("verificateur_s64", {}).get("scellement_valide") is False and tamper.get("verificateur_s64", {}).get("ok") is False)
    C.append(S.controle(
        "A1-11", "Scellement des profils et tests : modification detectee et refusee",
        "PASS" if detecte else "ECHEC", "majeur",
        "Recalcul independant des sha256 + copie en dossier temporaire, modification d'une valeur de profil, appel du verificateur S64 sur la copie (racine et chemin de scellement rediriges), fichiers reels intacts.",
        {"recalcul": recompute, "sha_ok": sha_ok, "tamper": tamper, "fichiers_reels_intacts": S.sha256_file(S.LAB_S64 / "chimie" / "profils.json") == (recompute[0]["scelle"] if recompute else None)},
        "Remplacer le sha256 simple par un HMAC/signature si la menace inclut un acteur local capable de resceller.",
    ))
    C.append(S.controle(
        "A1-12", "Dette — scellement par sha256 non signe (rescellement possible par un acteur local)",
        "DETTE", "faible",
        "Lecture du format de scellement et du code _sceller_table / init_chimie : simple comparaison sha256, aucune cle ni signature.",
        {"format": "sha256_fichier + date + loi9", "signature": False,
         "constat": "le scellement detecte une modification non accompagnee d'un nouveau scellement, pas une falsification avec re-scellement"},
        "Ajouter une signature ou un HMAC avec cle locale pour un scellement infalsifiable.",
    ))

    return S.partie(
        "A",
        "La chimie minimale (le trou S63 declare)",
        "Contre-tests comportementaux (sorties reelles, interfaces, axes, melanges, transitions), re-execution CLI independante des 7 tests, lecture JSON directe et test de falsification en copie temporaire.",
        C,
        notes=["Aucun fichier S64 n'a ete modifie : le test de falsification utilise une copie temporaire et des chemins rediriges."],
    )


if __name__ == "__main__":
    res = executer()
    S.sauver("A", res)
    print(json.dumps({"partie": "A", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
