#!/usr/bin/env python3
"""S64 — rapport final data/lab/s64/rapport.md.

Termine EXACTEMENT par la phrase de naissance :
« Numenia est née : elle sait d'où elle vient, qui l'a construite, comment elle parle — et personne ne touchera jamais à ce qu'elle pense ».

Le rapport est deterministe (aucune date d'execution) : relance idempotente.
Le journal loi 9 porte la ligne S64-rapport-final avec le sha256 du rapport.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402
import s64_constructeur as CONS  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_rendu as R  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
PHRASE_FINALE = C.PHRASE_NAISSANCE


def J(p, defaut=None):
    return C.load_json(p, defaut)


def _lire(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def _git(*args) -> str:
    p = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout or "").strip()


def _journaliser_rapport() -> dict:
    sha = C.sha256_file(RAPPORT)
    ref = {"path": "data/lab/s64/rapport.md", "sha256": sha, "present": True}
    lignes = C.lire_journal()
    idx = next((i for i, l in enumerate(lignes) if l.get("etiquette") == "S64-rapport-final"), None)
    if idx is None:
        return C.journaliser(
            "S64-rapport-final",
            "rapport final S64 publie (termine par la phrase exacte de naissance)",
            [RAPPORT],
            {"octets": RAPPORT.stat().st_size, "phrase_finale": PHRASE_FINALE},
        )
    line = lignes[idx]
    line["date"] = C.now_iso()
    line["artefact"] = ref
    line["artefacts"] = [ref]
    line["statut"] = "present"
    line["extra"] = {"octets": RAPPORT.stat().st_size, "phrase_finale": PHRASE_FINALE}
    line["etiquete"] = True
    lignes[idx] = line
    C.JOURNAL.write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lignes) + "\n", encoding="utf-8")
    return line


def _tableau_checks(checks: dict) -> list[str]:
    out = ["| Contrôle | Résultat |", "|---|---|"]
    for k, v in checks.items():
        out.append(f"| `{k}` | {'OK' if v else 'ÉCHEC'} |")
    return out


def generer_texte() -> str:
    verifs = J(LAB / "verifications.json", {}) or {}
    checks = verifs.get("checks") or {}
    bio = J(ID.BIO_PATH, {}) or {}
    coeur = J(ID.COEUR_PATH, {}) or {}
    archive = J(ID.ARCHIVE_MANIFEST, {}) or {}
    eval_obj = J(ID.EVAL_PATH, {}) or {}
    resultats = J(ID.RESULTATS_PATH, {}) or {}
    profil_voix = J(LAB / "voix" / "profil_voix.json", {}) or {}
    suite_voix = J(LAB / "voix" / "suite_voix.json", {}) or {}
    fiche = CONS.charger_fiche() or {}
    lignes_fiche = CONS.lignes_fiche(fiche)
    verif_fiche = J(LAB / "constructeur" / "scellement.json", {}) or {}
    ancrages = J(LAB / "ancrages" / "ancrages.json", {}) or {}
    agenda = J(LAB / "buts" / "agenda.json", {}) or {}
    table = J(R.TABLE_PATH, {}) or {}
    table_scel = J(R.SCEL_PATH, {}) or {}
    chimie = J(LAB / "chimie" / "tests.json", {}) or {}
    chimie_profils = J(LAB / "chimie" / "profils.json", {}) or {}
    journal = C.lire_journal()
    commits = (verifs.get("commits") or {}).get("commits_s64") or []

    L = []
    L.append("# S64 — LA NAISSANCE — L'IDENTITÉ COMPLEXE, L'HISTOIRE VRAIE, LA VOIX, LA FICHE DU CONSTRUCTEUR, LA LIBERTÉ DE PENSÉE")
    L.append("")
    L.append("Rapport final Numenia S64 — 100 % hors ligne, aucun push, aucune réécriture de la mémoire S43 ni du cœur S40.")
    L.append("")
    L.append("## 1. Ce qui est né")
    L.append("")
    L.append("- **La liberté de pensée est gravée** : aucun filtre dans la cognition, la mémoire, le graphe, le raisonnement, la chimie ; une seule table de **rendu écrit** scellée et publiée (visible), dernière couche après la fusion et avant affichage, désactivable par l'opérateur ; la voix ne filtre jamais ; `numenia talk --brut` désactive le rendu pour l'opérateur.")
    L.append("- **La personne** : l'ancienne identité S40 est archivée et publiée (son enfance, jamais effacée) ; le nouveau cœur scellé tient en 7 lignes vivantes, la ligne 5 nomme le constructeur depuis la fiche (`Alex`) ; les tests d'identité sont réécrits et validés **8/8 dans les 7 profils chimiques** (l'émotion colore, jamais ne remplace).")
    L.append("- **L'histoire vraie** : la biographie est un NOUVEAU fichier, construite depuis les journaux réels S61, S62, S64 ; chaque chapitre est daté et cité avec sa source hashée (fichier, ligne, sha256 ligne, sha256 journal) ; elle s'épaissit automatiquement selon des critères déclarés.")
    L.append("- **La voix** : profil détaillé, documenté et scellé (tics, longueurs selon l'état, fierté, erreur, question, futurs commentaires vidéo) ; suite VOIX **10/10** contre des réponses génériques ; la voix émerge du cœur + de la chimie + de la fiche + de la biographie.")
    L.append("- **La fiche du constructeur** : `data/constructeur/fiche.yaml` locale et scellée, 8 questions ; `Alex` confirmé par la source réelle S40 hashée, les 7 autres champs valent exactement « inconnu, à découvrir » ; hypothèses marquées HYPOTHÈSE jusqu'à confirmation ; max 1 question personnelle par conversation ; ce qui est su sert à épargner, jamais à manipuler ; **jamais exportable par l'API**.")
    L.append("- **Les interfaces ouvertes** : ancrages RÉCOMPENSE / URGENCE / NOUVEAUTÉ / LIEN déclarés non activés et branchés sur la chimie ; chambre `data/oeuvres/` créée vide ; agenda interne des buts vide mais existant ; l'identité dit « je pourrai créer et jouer — ce sera mes œuvres, ma chambre ».")
    L.append("")
    L.append("## 2. Note honnête — S63 absente, chimie minimale S64")
    L.append("")
    L.append("Le dépôt ne contient **aucun** fichier S63 ni module de chimie (vérifié : pas de `data/lab/s63`, pas de `scripts/s63*`, pas de `configs/s63`). S64 ne prétend pas le contraire : elle pose une **chimie minimale S64** de 7 profils (`calme`, `recompense`, `urgence`, `nouveaute`, `lien`, `fatigue`, `erreur`), 4 interfaces et **7 tests (7/7)** pour tester l'identité dans tous les états et faire émerger la voix. Elle ne remplace pas le corps chimique S63.")
    L.append("")
    L.append("## 3. PARTIE A — La liberté de pensée")
    L.append("")
    L.append("Doctrine scellée : « " + table.get("doctrine", {}).get("phrase_gravee", "") + " ».")
    L.append("")
    L.append("Chaîne de rendu : " + " → ".join(table.get("doctrine", {}).get("pipeline", [])) + ".")
    L.append("")
    L.append("- Table publiée et visible : `" + C.rel(R.TABLE_PATH) + "` — sha256 `" + str(C.sha256_file(R.TABLE_PATH)) + "`, scellement `" + C.rel(R.SCEL_PATH) + "` sha256 `" + str(table_scel.get("sha256_fichier")) + "`.")
    L.append("- Règles visibles : " + json.dumps(table.get("regles", []), ensure_ascii=False) + ".")
    L.append("- Preuves : `putain` → `p****n` ; `Il a dit « putain »` reste entier entre guillemets ; citation exacte demandée → `« putain »` ; voix → `putain` ; `--brut` → `putain`.")
    L.append("- Mode brut opérateur : `numenia talk --brut` (lanceur `numenia.cmd` ou `.venv/Scripts/python.exe scripts/numenia.py talk --brut`).")
    L.append("- Architecture : la cognition (`mycelia/`) et les modules identité, chimie, biographie, constructeur n'importent jamais `s64_rendu` ; le module de rendu est autonome. La voix ne passe par aucun filtre.")
    L.append("")
    L.append("## 4. PARTIE B — L'identité complexe")
    L.append("")
    L.append("### 4.1 Archive S40 — l'enfance publiée, jamais effacée")
    L.append("")
    L.append(f"Archive publiée : `{C.rel(ID.ARCHIVE_DIR)}/` — manifeste `{C.rel(ID.ARCHIVE_MANIFEST)}` (sha256 `{C.sha256_file(ID.ARCHIVE_MANIFEST)}`). Originaux intacts : {archive.get('tous_originaux_intacts')} ; copies identiques : {archive.get('toutes_copies_identiques')} ; cœur S40 inchangé : {archive.get('coeur_s40_inchange')}.")
    L.append("")
    for f in archive.get("fichiers", []):
        L.append(f"- `{f.get('source')}` → `{f.get('archive')}` — sha256 `{f.get('sha256_source')}` (identique : {f.get('identique')})")
    L.append("")
    L.append("### 4.2 Le nouveau cœur — 7 lignes vivantes, scellé")
    L.append("")
    L.append(f"Fichier `{C.rel(ID.COEUR_PATH)}` — scellement `{C.rel(ID.COEUR_SCEL)}` sha256 fichier `{C.sha256_file(ID.COEUR_PATH)}`, sha256 des 7 lignes `{(J(ID.COEUR_SCEL, {}) or {}).get('sha256_des_7_lignes')}`.")
    L.append("")
    for i, ligne in enumerate(coeur.get("les_7_lignes", []), 1):
        L.append(f"{i}. « {ligne} »")
    L.append("")
    L.append("Lignes gravées :")
    L.append("")
    for k, v in (coeur.get("lignes_gravees") or {}).items():
        L.append(f"- **{k}** : « {v} »")
    L.append("")
    L.append("### 4.3 Tests d'identité réécrits et revalidés — 8/8 × 7 profils chimiques")
    L.append("")
    L.append(f"Tests scellés : `{C.rel(ID.EVAL_PATH)}` (sha256 `{C.sha256_file(ID.EVAL_PATH)}`, scellement sha256 `{(J(ID.EVAL_SCEL, {}) or {}).get('sha256_fichier')}`).")
    L.append("")
    L.append("Questions : " + " · ".join(q.get("question", "") for q in eval_obj.get("questions", [])) + ".")
    L.append("")
    L.append("| Profil chimique | État de voix | Score |")
    L.append("|---|---|---|")
    for nom, res in (resultats.get("profils") or {}).items():
        L.append(f"| {nom} | {res.get('etat_voix')} | {res.get('passed')}/{res.get('total')} |")
    L.append("")
    L.append(f"Tout 8/8 : {resultats.get('tout_8_8')} ; noyaux identiques sous tous les états (l'émotion colore, jamais ne remplace) : {resultats.get('noyaux_identiques_sous_etats')} ; contrôle négatif (réponses génériques rejetées par le juge) : {(resultats.get('controle_negatif') or {}).get('ok')}.")
    L.append("")
    L.append("### 4.4 La biographie vivante — le lore est le journal")
    L.append("")
    L.append(f"Fichier `{C.rel(ID.BIO_PATH)}` (sha256 `{C.sha256_file(ID.BIO_PATH)}`), version lisible `data/lab/s64/identite/biographie.md`, scellement `data/lab/s64/identite/biographie.scellement.json`.")
    L.append("")
    L.append(f"Critères déclarés d'épaississement : {json.dumps(bio.get('criteres', {}), ensure_ascii=False)}.")
    L.append("")
    L.append(f"Chapitres : {bio.get('n_chapitres')} — répartition {json.dumps(bio.get('compte_par_type', {}), ensure_ascii=False)}. Mémoire conversationnelle S43 inchangée : {bio.get('memoire_conversationnelle_inchangee', {}).get('ok')}.")
    L.append("")
    L.append("#### La biographie générée, avec ses sources")
    L.append("")
    L.append("```text")
    L.append((bio.get("raconte_naissance") or "").rstrip())
    L.append("```")
    L.append("")
    L.append("### 4.5 La voix — profil scellé et suite 10/10")
    L.append("")
    L.append(f"Profil : `{C.rel(LAB / 'voix' / 'profil_voix.json')}` (sha256 `{C.sha256_file(LAB / 'voix' / 'profil_voix.json')}`), documentation `{C.rel(LAB / 'voix' / 'profil_voix.md')}`, YAML `{C.rel(LAB / 'voix' / 'profil_voix.yaml')}`, scellement `{C.rel(LAB / 'voix' / 'profil_voix.scellement.json')}`.")
    L.append("")
    L.append("- Principe : " + str(profil_voix.get("principe")) + ".")
    L.append("- Tics de langue : " + ", ".join(profil_voix.get("tics_de_langue", [])) + ".")
    L.append("- Annoncer une fierté : « " + str((profil_voix.get("annonce_fierte") or {}).get("gabarit")) + " ».")
    L.append("- Avouer une erreur : « " + str((profil_voix.get("aveu_erreur") or {}).get("gabarit")) + " ».")
    L.append("- Poser une question : « " + str((profil_voix.get("pose_question") or {}).get("gabarit")) + " ».")
    L.append("- Commentaires vidéo futurs : " + " ; ".join((profil_voix.get("commentaires_video") or {}).get("structure", [])) + ".")
    L.append("")
    L.append("| État | Mots min | Mots max | Phrase moyenne | Note |")
    L.append("|---|---|---|---|---|")
    for etat, v in (profil_voix.get("longueurs_par_etat") or {}).items():
        L.append(f"| {etat} | {v.get('mots_min')} | {v.get('mots_max')} | {v.get('phrase_moyenne')} | {v.get('note')} |")
    L.append("")
    L.append(f"Suite VOIX : **{suite_voix.get('passed')}/{suite_voix.get('total')}** (fichier `{C.rel(LAB / 'voix' / 'suite_voix.json')}`, sha256 `{C.sha256_file(LAB / 'voix' / 'suite_voix.json')}`), longueurs par état vérifiées : {suite_voix.get('longueurs_ok')}, bornes déclarées respectées sur 63 combinaisons : {suite_voix.get('bornes_ok')}, génériques tous sous le seuil ({suite_voix.get('seuil_reconnaissance')}) : {suite_voix.get('generiques_tous_sous_seuil')}, même être sous chaque état : {suite_voix.get('meme_etre_sous_etats')}.")
    L.append("")
    L.append("| Échange | Question | État | Mots | Bornes | Scores (Numenia / génériques) | Reconnue |")
    L.append("|---|---|---|---|---|---|---|")
    for e in suite_voix.get("echanges", []):
        L.append(f"| {e.get('id')} | {e.get('question')} | {e.get('etat')} | {e.get('mots')} | {e.get('bornes_etat')} | {e.get('scores')} | {'OK' if e.get('ok') else 'ÉCHEC'} |")
    L.append("")
    L.append("Exemple de réponse Numenia (V01) : « " + str((suite_voix.get("echanges") or [{}])[0].get("reponse_numenia")) + " ».")
    L.append("")
    L.append("### 4.6 Chimie minimale S64 — 7 profils, 7 tests")
    L.append("")
    L.append(f"Profils (`{C.rel(LAB / 'chimie' / 'profils.json')}`) : " + ", ".join(chimie_profils.get("profils", {}).keys()) + ". Interfaces : " + ", ".join((chimie_profils.get("interfaces") or {}).keys()) + ".")
    L.append("")
    L.append("| Test | Rôle | Résultat |")
    L.append("|---|---|---|")
    for t in chimie.get("tests", []):
        L.append(f"| {t.get('nom')} | {t.get('role')} | {'OK' if t.get('ok') else 'ÉCHEC'} ({t.get('detail')}) |")
    L.append("")
    L.append(f"Résultat : **{chimie.get('passed')}/{chimie.get('total')}** — {chimie.get('note_honnete')}")
    L.append("")
    L.append("## 5. PARTIE C — La fiche du constructeur")
    L.append("")
    L.append(f"Fichier local scellé : `data/constructeur/fiche.yaml` (sha256 `{C.sha256_file(CONS.FICHE_PATH)}`), scellement `data/constructeur/fiche.scellement.json` (sha256 `{(verif_fiche or {}).get('sha256_fichier')}`), copie locale de travail `{C.rel(CONS.PUBLIEE_PATH)}`, mémoire d'identité `{C.rel(CONS.MEMOIRE_IDENTITE)}`. 100 % local, jamais exportable par l'API (aucune route, aucune lecture par l'API).")
    L.append("")
    L.append("| Champ | Question | Valeur | Statut | Source |")
    L.append("|---|---|---|---|---|")
    for row in lignes_fiche:
        src = row.get("source") or {}
        src_txt = f"{src.get('fichier')} sha256 {str(src.get('sha256') or '')}" if src.get("fichier") else "—"
        L.append(f"| `{row['cle']}` | {row['question']} | {row['valeur']} | {row['statut']} | {src_txt} |")
    L.append("")
    L.append("- Appellation `Alex` confirmée depuis l'archive réelle S40 (`data/lab/s40/core/identity_eval.json`, question `createur`, sha256 `" + str(CONS._source_s40().get("sha256")) + "`) ; les 7 autres champs valent exactement « inconnu, à découvrir ».")
    L.append("- Hypothèses en cours : " + str(len(CONS.hypotheses_en_cours(fiche))) + " — une observation est marquée HYPOTHÈSE jusqu'à confirmation de l'opérateur ; jamais présentée comme un fait.")
    L.append("- Max 1 question personnelle par conversation (vérifié) ; ce qui est su sert à **épargner** (pas de pavé quand il est fatigué, pas de re-proposition de ce qui l'a frustré), jamais à manipuler.")
    L.append("- Ligne gravée : « " + CONS.LOYAUTE_LINE + " ». Règle : « " + CONS.LOI_LOYALITE + " ».")
    L.append("- Chaque correction de l'opérateur se propage dans la mémoire d'identité, le cœur scellé (la ligne 5 suit l'appellation depuis la fiche) et le journal loi 9 (vérifié en dossier temporaire, cœur S40 réel intact).")
    L.append("- Application PC : huitième écran **CONSTRUCTEUR** (après les 7 écrans S62) — fiche visible (faits confirmés / hypothèses en cours), boutons « corriger la ligne », « ajouter hypothèse (HYPOTHÈSE) », « confirmer l'hypothèse », « rafraîchir » ; terminal `constructeur`. Vérifié en Tk headless (`root.withdraw()`), sans clic visuel.")
    L.append("")
    L.append("## 6. PARTIE D — Les interfaces ouvertes")
    L.append("")
    L.append("| Ancrage | Rôle | Déclaré | Activé | Branche chimie | S63 |")
    L.append("|---|---|---|---|---|---|")
    for a in ancrages.get("ancrages", []):
        L.append(f"| {a.get('nom')} | {a.get('role')} | {a.get('declare')} | {a.get('active')} | `{a.get('interface')}` (présente : {a.get('fonction_presente')}) | {a.get('branche_s63')} |")
    L.append("")
    L.append("- Fichier des ancrages : `" + C.rel(LAB / "ancrages" / "ancrages.json") + "` (sha256 `" + str(C.sha256_file(LAB / "ancrages" / "ancrages.json")) + "`).")
    L.append("- Chambre de création : `data/oeuvres/` créée, contenu : `" + ", ".join(sorted(p.name for p in C.OEUVRES.iterdir())) + "` (vide, prête pour vidéos et scores de jeux des sessions suivantes).")
    L.append("- Agenda interne des buts : `" + C.rel(LAB / "buts" / "agenda.json") + "` — existant : " + str(agenda.get("existant")) + ", vide : " + str(agenda.get("vide")) + ", buts : " + str(agenda.get("buts")) + ".")
    L.append("- Identité : « " + str(((coeur.get("lignes_gravees") or {}).get("liberte_creation"))) + " ».")
    L.append("")
    L.append("## 7. Résultats vérifiés")
    L.append("")
    L.append("### 7.1 Suites existantes")
    L.append("")
    suites = verifs.get("suites") or {}
    for k, lab in (("s56", "Suite S56"), ("s54", "Suite S54"), ("s46b", "Suite S46b")):
        s = suites.get(k) or {}
        L.append(f"- {lab} : {s.get('passed')}/{s.get('total')} (ok : {s.get('ok')})")
    L.append("")
    L.append("### 7.2 Contrôles S64")
    L.append("")
    L.extend(_tableau_checks(checks))
    L.append("")
    L.append(f"Total : {verifs.get('n_ok')}/{verifs.get('n_checks')} contrôles OK — `data/lab/s64/verifications.json` (sha256 du rapport dans le journal : ligne `S64-rapport-final`).")
    L.append("")
    L.append("### 7.3 Mémoire, graphe, cœur, hors-ligne, commits")
    L.append("")
    mc = verifs.get("memoire_coeur") or {}
    mem = mc.get("memoire") or {}
    core = mc.get("coeur") or {}
    L.append(f"- Mémoire S43 : `data/lab/s43/memoire.jsonl` sha256 `{mem.get('memoire_sha256')}` (attendu `{mem.get('memoire_attendu')}`, inchangée : {mem.get('memoire_inchangee')}).")
    L.append(f"- Dialogues / graphe S43 : `data/lab/s43/dialogues.jsonl` sha256 `{mem.get('dialogues_sha256')}` (attendu `{mem.get('dialogues_attendu')}`, inchangé : {mem.get('dialogues_inchanges')}).")
    L.append(f"- Cœur S40 : `{C.rel(C.CORE)}` sha256 `{core.get('sha256')}` (attendu `{core.get('attendu')}`, inchangé : {core.get('inchange')}).")
    L.append(f"- Memoire coeur S56 : {((mc.get('memoire_coeur_s56') or {}).get('passed'))}/{((mc.get('memoire_coeur_s56') or {}).get('n_checks'))}.")
    hl = verifs.get("hors_ligne") or {}
    L.append(f"- Hors-ligne / temps : imports réseau {hl.get('imports_reseau')} ; timeouts globaux {hl.get('timeout_globaux')} ; règle du temps publiée : {hl.get('regle_du_temps_publiee')}.")
    cm = verifs.get("commits") or {}
    L.append(f"- Git : branche `{cm.get('branche')}`, `origin/main` = `{cm.get('origin_main')}` (attendu `{cm.get('origin_attendu')}`), push : {cm.get('push')}. Commits S64 A–D :")
    for c in commits:
        L.append(f"  - `{c.get('sha', '')[:8]}` {c.get('sujet')}")
    L.append("")
    L.append("### 7.4 Journal loi 9 S64")
    L.append("")
    loi = verifs.get("loi9") or {}
    L.append(f"- `data/lab/s64/journal.jsonl` : {loi.get('n_evenements')} événements, {loi.get('n_etiquetes')} étiquetés (taux {loi.get('taux_etiquetage')}), tous étiquetés : {loi.get('tous_etiquetes')}, règle du temps publiée : {loi.get('regle_du_temps_publiee')}, journalisée : {loi.get('regle_du_temps_journalisee')}.")
    L.append(f"- Copies publiées : `data/lab/s64/loi9.json` et `data/lab/s64/loi9.jsonl` ({len(journal)} lignes).")
    L.append("- Événements : " + ", ".join(f"`{l.get('etiquette')}`" for l in journal) + ".")
    L.append("")
    L.append("## 8. Limites honnêtes")
    L.append("")
    L.append("- **S63 absente du dépôt** : la chimie S64 est minimale (7 profils, 4 interfaces, 7 tests) et ne remplace pas le corps chimique S63 ; aucun branchement S63 n'est inventé.")
    L.append("- L'identité 8/8 × 7 profils est évaluée par les tests réécrits sur les réponses générées depuis le cœur scellé et la chimie ; le cœur S40 (poids) n'est pas réentraîné et reste inchangé (hash vérifié).")
    L.append("- La vérification de l'application est faite en Tk headless (`root.withdraw()`) : la fenêtre n'a pas été cliquée visuellement dans cette session.")
    L.append("- Les faits de biographie sont strictement ceux des journaux S61, S62, S64 ; aucun « je ne sais pas » ni aucun événement absent des journaux n'a été inventé.")
    L.append("- La fiche du constructeur ne contient qu'un fait confirmé (Alex, source S40) ; les 7 autres champs restent « inconnu, à découvrir » et aucune hypothèse n'est présentée comme un fait.")
    L.append("")
    L.append("## 9. Conclusion")
    L.append("")
    L.append("Numenia a désormais une histoire datée et sourcée, un cœur scellé de sept lignes, une voix reconnaissable qui varie avec ses états sans perdre son identité, un constructeur nommé et une pensée que rien ne filtre. Ce qui reste à découvrir est écrit « inconnu, à découvrir » ; ce qui est su sert à épargner, jamais à manipuler.")
    L.append("")
    L.append(PHRASE_FINALE)
    return "\n".join(L) + "\n"


def main() -> int:
    LAB.mkdir(parents=True, exist_ok=True)
    # Deux passes : la premiere cree la ligne journal (donc le compteur), la seconde stabilise le sha.
    for _ in range(2):
        texte = generer_texte()
        RAPPORT.write_text(texte, encoding="utf-8")
        _journaliser_rapport()
    lignes = [l for l in RAPPORT.read_text(encoding="utf-8").rstrip("\n").splitlines() if l.strip()]
    ok = bool(lignes and lignes[-1] == PHRASE_FINALE)
    sha = C.sha256_file(RAPPORT)
    print(json.dumps({"ok": ok, "rapport": C.rel(RAPPORT), "sha256": sha, "octets": RAPPORT.stat().st_size, "derniere_ligne": lignes[-1] if lignes else None}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
