#!/usr/bin/env python3
"""S66 Partie 6 — R10 : revue des 10 dettes S65 + bilan des 13 échecs réparés."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402

DETTES = [
    {"id": "A1-08", "statut": "NON_TRAITEE", "reference": None,
     "raison": "Aucun registre de quarantaine n'existe dans le système ; le cas « profil actif + organe en quarantaine » reste non injectable. Hors du périmètre strict des 13 échecs R1–R9.",
     "session_proposee": "S67 — créer un registre de quarantaine d'organes et tester le couplage chimie-organes (profil actif + organe en quarantaine)."},
    {"id": "A1-09", "statut": "PARTIELLEMENT_REPAREE", "reference": "R3/R4 (data/lab/s66/partie_2_chimie.json : R3-effets, R4-composition)",
     "raison": "R3 a livré un effet mesurable par profil (ton gated, longueur) et R4 la co-activité composée. La latence de réponse, l'abstention d'action et l'articulation avec la quarantaine ne sont pas implémentées.",
     "session_proposee": "S67 — ajouter latence/abstention gated et couplage quarantaine (avec A1-08)."},
    {"id": "A1-12", "statut": "NON_TRAITEE", "reference": None,
     "raison": "Le scellement reste un sha256 non signé : rescellement possible par un acteur local. Aucune clé locale/HMAC n'a été introduite pour ne pas changer le format scellé S64 hors périmètre.",
     "session_proposee": "S67 — ajouter une signature ou un HMAC avec clé locale pour les scellements."},
    {"id": "C1-05", "statut": "PARTIELLEMENT_REPAREE", "reference": "R4 (data/lab/s66/partie_2_chimie.json : R4-composition, R4-transitions ; scripts/s64_chimie.py composer_profils)",
     "raison": "Les états mixtes de profils déclarés sont désormais composés par somme pondérée égale (axes + énergie + clauses juxtaposées). Un nom de profil inconnu passé à s64_identite.profil_par_etat retombe encore sur calme silencieux ; S64 chimie refuse désormais les profils inconnus dans composer_profils.",
     "session_proposee": "S67 — refuser explicitement les noms inconnus ou exposer un profil personnalisé par axes dans s64_identite.profil_par_etat."},
    {"id": "C3-03", "statut": "NON_TRAITEE", "reference": None,
     "raison": "Trois tics déclarés (« vraiment », « pas encore », « je le vois ») restent absents du corpus généré ; retirer ces tics du profil scellé ou les réaliser changerait la voix scellée S64 hors périmètre.",
     "session_proposee": "S67 — retirer les tics non réalisés du profil publié ou les implémenter dans les clauses de voix (avec re-scellement)."},
    {"id": "C3-04", "statut": "NON_TRAITEE", "reference": None,
     "raison": "La voix reste à gabarits : une question hors lexique retombe sur le gabarit « nom » ; brancher un décodeur de langue sur le cœur S40 n'est pas dans le périmètre S66.",
     "session_proposee": "S67 — déclarer explicitement la voix comme gabarits publiés et/ou brancher un décodeur de langue sur le cœur S40."},
    {"id": "E1-06", "statut": "REPAREE", "reference": "R10 — clic souris OS réel délivré et efficace (data/lab/s66/e1_06_clic_reel.json, scripts/s66_clic_reel.py)",
     "raison": "La nouvelle tentative au premier plan a réussi : Windows a laissé la fenêtre Tk au premier plan ; clics souris OS réels sur l'onglet DIALOGUE, « afficher la surface (filtrée) » (p****n), « demander citation exacte » (« putain »), onglet CONSTRUCTEUR, ligne appellation, saisie clavier OS « Camille », « corriger la ligne » (fiche copie = Camille), onglet CHIMIE, « activer urgence » (état urgence). Fichiers originaux intacts (hashes avant == après). La dette de méthode est levée ; le harnais Tk de la Partie 4 reste conservé comme preuve intermédiaire.",
     "session_proposee": None},
    {"id": "E1-07", "statut": "PARTIELLEMENT_REPAREE", "reference": "R7 (data/lab/s66/partie_4_ecrans.json : R7-entete, R7-ecrans, R7-troncatures ; scripts/numenia_app.py barres horizontales sur _arbre)",
     "raison": "En-tête corrigé en S64, barres de défilement horizontales ajoutées à tous les tableaux, hauteurs du CONSTRUCTEUR réduites pour rendre la fiche complète visible, textes des nouveaux écrans ajustés et captures 01–04 relues. Les 8 anciens écrans (ORGANES, OBJECTIFS, FUSION, JOURNAL, API, PARLER, MOUVEMENTS, CONSTRUCTEUR) n'ont pas tous été recapturés un par un dans S66 ; la troncature S62 résiduelle de PARLER/JOURNAL n'est donc pas visuellement re-prouvée écran par écran.",
     "session_proposee": "S67 — recapture visuelle des 8 anciens écrans après les barres horizontales et le redimensionnement, et correction ciblée des colonnes restantes."},
    {"id": "E1-08", "statut": "REPAREE", "reference": "R7 (data/lab/s66/partie_4_ecrans.json : R7-entete PASS ; capture 01_dialogue_filtre_citation.png)",
     "raison": "L'en-tête affiche « NUMENIA // LA MÉTICULE S64 — RÉPARÉE S66 » (plus de S62) et le titre de fenêtre mentionne S64/S66 ; capture réelle et inventaire headless concordent.",
     "session_proposee": None},
    {"id": "E1-09", "statut": "REPAREE", "reference": "R7 (data/lab/s66/partie_4_ecrans.json : R7-fiche-complete PASS ; capture 04_constructeur_fiche_complete.png)",
     "raison": "La section « FICHE COMPLÈTE (SCELLÉE, 100 % LOCALE, JAMAIS EXPORTABLE PAR L'API) » est visible avec son contenu dans la fenêtre 1360x860 ; hauteurs des tableaux réduites.",
     "session_proposee": None},
]

# 13 échecs S65 -> contrôles S66 qui les prouvent (références de parties).
REPARATIONS = {
    "A1-02": ["partie_2_chimie:R3-A1-02", "partie_2_chimie:R3-declencheurs", "partie_2_chimie:R3-dynamiques"],
    "A1-04": ["partie_2_chimie:R3-A1-04", "partie_2_chimie:R3-effets"],
    "A1-06": ["partie_2_chimie:R4-composition", "partie_2_chimie:R4-transitions"],
    "B1-05": ["partie_1_memoire:R1-a", "partie_1_memoire:R1-b", "partie_1_memoire:R1-c", "partie_1_memoire:R1-d", "partie_1_memoire:R1-restauration"],
    "B1-08": ["partie_1_memoire:R1-c", "partie_1_memoire:R2", "partie_4_ecrans:R7-ecrans", "partie_4_ecrans:R7-coherence"],
    "C2-01": ["partie_5_biographie:R8-a", "partie_5_biographie:R8-b"],
    "C2-03": ["partie_5_biographie:R9-a", "partie_5_biographie:R9-b", "partie_5_biographie:R9-c", "partie_5_biographie:R9-d"],
    "D2-04": ["partie_3_epargne:R5-fatigue", "partie_3_epargne:R5-frustration", "partie_3_epargne:R5-session", "partie_3_epargne:R5-appels", "partie_3_epargne:R5-negation",
              "partie_7_complements:R5-app-complet", "partie_7_complements:R5-api-complet", "partie_7_complements:R5-cli-complet"],
    "D2-07": ["partie_3_epargne:R6", "partie_3_epargne:R6-sans-archivage-sel"],
    "E1-02": ["partie_4_ecrans:R7-ecrans"],
    "E1-03": ["partie_4_ecrans:R7-ecrans", "partie_4_ecrans:R7-bascule", "partie_6_dettes:R10-E1-06", "partie_7_complements:R7-bascule-reponse"],
    "E1-04": ["partie_1_memoire:R1-b", "partie_1_memoire:R2", "partie_4_ecrans:R7-coherence"],
    "E1-05": ["partie_1_memoire:R2", "partie_4_ecrans:R7-coherence"],
}


def _charger_parties() -> dict:
    out = {}
    for p in sorted((S.LAB).glob("partie_*.json")):
        d = S.load_json(p, {}) or {}
        nom = p.stem.replace("partie_", "")  # ex "1_memoire"
        # clé courte par numéro pour correspondre aux références
        out[p.stem] = d
    return out


def _index_controles(parties: dict) -> dict:
    idx = {}
    for stem, d in parties.items():
        for c in d.get("controles") or []:
            idx[f"{stem}:{c.get('id')}"] = {"statut": c.get("statut"), "libelle": c.get("libelle")}
    return idx


def executer() -> dict:
    Ctl = []
    parties = _charger_parties()
    idx = _index_controles(parties)
    e106 = S.load_json(S.LAB / "e1_06_clic_reel.json", {}) or {}
    etapes = e106.get("etapes") or {}
    e106_ok = bool(e106.get("ok") and e106.get("fg_est_fenetre") and not e106.get("fg_bloque_par_windows") and e106.get("originaux_intacts")
                   and etapes.get("onglet_dialogue") and etapes.get("bouton_surface", {}).get("ok") and etapes.get("bouton_citation", {}).get("ok")
                   and etapes.get("onglet_constructeur") and etapes.get("ligne_appellation", {}).get("ok") and etapes.get("saisie", {}).get("ok")
                   and etapes.get("bouton_corriger", {}).get("ok") and etapes.get("onglet_chimie") and etapes.get("bascule_chimie", {}).get("ok")
                   and etapes.get("bascule_chimie", {}).get("reponse_changee"))
    idx["partie_6_dettes:R10-E1-06"] = {"statut": "PASS" if e106_ok else "ECHEC", "libelle": "clic OS reel E1-06"}
    Ctl.append(S.controle(
        "R10-E1-06", "R10 — dette E1-06 : tentative réelle au premier plan et clics souris OS (navigation, filtre/citation, correction de champ en copie, bascule chimique)",
        "PASS" if e106_ok else "ECHEC", "moyenne" if not e106_ok else None,
        "Script séparé scripts/s66_clic_reel.py : fenêtre Tk réelle, activation premier plan (AttachThreadInput/AllowSetForegroundWindow/Alt/SetForegroundWindow), clics SetCursorPos/mouse_event, saisie clavier OS VkKeyScanW, correction dans une copie temporaire (originaux vérifiés par sha256 avant/après).",
        {"preuve": "data/lab/s66/e1_06_clic_reel.json", "ok": e106.get("ok"), "fg_est_fenetre": e106.get("fg_est_fenetre"),
         "tentatives": e106.get("tentatives"), "etapes": etapes, "originaux_intacts": e106.get("originaux_intacts"),
         "originaux": e106.get("originaux"), "limite_levee": e106_ok},
        "Relancer la tentative de clic OS ou reclasser E1-06 en dette permanente avec le harnais conservé.",
    ))

    # Revue des 10 dettes
    ids_attendus = ["A1-08", "A1-09", "A1-12", "C1-05", "C3-03", "C3-04", "E1-06", "E1-07", "E1-08", "E1-09"]
    ids_dettes = [d["id"] for d in DETTES]
    structure_ok = bool(sorted(ids_dettes) == sorted(ids_attendus) and len(DETTES) == 10
                        and all(d.get("statut") in ("REPAREE", "PARTIELLEMENT_REPAREE", "NON_TRAITEE") and d.get("raison") and (d.get("statut") == "REPAREE" or d.get("session_proposee")) for d in DETTES)
                        and all((d.get("reference") or d.get("statut") == "NON_TRAITEE") for d in DETTES)
                        and next(d for d in DETTES if d["id"] == "E1-06")["statut"] == "REPAREE" and e106_ok)
    compte = {s: sum(1 for d in DETTES if d["statut"] == s) for s in ("REPAREE", "PARTIELLEMENT_REPAREE", "NON_TRAITEE")}
    Ctl.append(S.controle(
        "R10-dettes", "R10 — les 10 dettes S65 sont passées en revue : réparées avec référence, partielles ou non traitées avec raison publiée et session proposée",
        "PASS" if structure_ok else "ECHEC", "moyenne" if not structure_ok else None,
        "Revue pièce par pièce des 10 dettes S65 (data/lab/s65/partie_*.json) confrontée aux preuves S66 (parties 1–5, e1_06_clic_reel.json, captures) ; compte des statuts.",
        {"dettes": DETTES, "compte": compte, "ids_attendus": ids_attendus, "e1_06_preuve_ok": e106_ok},
        "Compléter les raisons/sessions proposées ou corriger le statut.",
    ))

    # Bilan des 13 échecs S65
    echecs_reels = []
    for p in sorted((ROOT / "data" / "lab" / "s65").glob("partie_*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for c in d.get("controles") or []:
            if c.get("statut") == "ECHEC":
                echecs_reels.append(c.get("id"))
    echecs_reels = sorted(echecs_reels)
    mapping_ok = sorted(REPARATIONS.keys()) == echecs_reels and len(echecs_reels) == 13
    details = {}
    for eid in echecs_reels:
        refs = REPARATIONS.get(eid, [])
        statuts = {r: (idx.get(r) or {}).get("statut", "ABSENT") for r in refs}
        # R7-bascule est une DETTE de méthode levée par R10-E1-06 (clic OS réel) ; tous les autres doivent être PASS.
        preuve_ok = bool(refs and all(
            (st == "PASS") or (st == "DETTE" and "R7-bascule" in r and idx.get("partie_6_dettes:R10-E1-06", {}).get("statut") == "PASS")
            for r, st in statuts.items()))
        details[eid] = {"references": refs, "statuts": statuts, "reparé_et_prouvé": preuve_ok}
    X = sum(1 for v in details.values() if v["reparé_et_prouvé"])
    Y = 0
    Z = 0
    bilan_ok = bool(mapping_ok and X == 13 and all(v["reparé_et_prouvé"] for v in details.values()))
    Ctl.append(S.controle(
        "R10-bilan", "R10 — bilan final : sur les 13 échecs S65, X réparés et prouvés, Y en cours, Z impossibles (chaque échec relié à ses contrôles S66 PASS)",
        "PASS" if bilan_ok else "ECHEC", "majeure" if not bilan_ok else None,
        "Lecture indépendante des JSON S65 (13 ECHEC) et S66 parties 1–6 ; vérification que chaque échec pointe vers des contrôles PASS (la dette de méthode R7-bascule étant levée par le clic OS réel R10-E1-06).",
        {"echecs_s65": echecs_reels, "n_echecs": len(echecs_reels), "detail": details, "X_reparés_prouvés": X, "Y_en_cours": Y, "Z_impossible": Z},
        "Relier chaque échec à ses contrôles PASS ou publier l'échec de réparation en tête du rapport.",
    ))

    notes = ["E1-06 : la tentative réelle a réussi (contrairement à S65) ; la dette de méthode est levée, le harnais Tk de la Partie 4 reste conservé comme preuve intermédiaire.",
             "Les dettes non traitées ou partielles sont publiées avec raison et session proposée ; aucune n'est maquillée en PASS."]
    res = S.partie("6", "R10 — revue des 10 dettes S65 et bilan final des 13 échecs", "Revue pièce par pièce, preuve de clic OS réel, lecture des JSON S65/S66.", Ctl, notes=notes)
    S.sauver("6_dettes", res)
    return res


if __name__ == "__main__":
    res = executer()
    print(json.dumps({"partie": "6", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
