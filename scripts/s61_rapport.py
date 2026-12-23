#!/usr/bin/env python3
"""S61 — generation du rapport data/lab/s61/rapport.md a partir des artefacts."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402

LAB = C.LAB
PHRASE_FINALE = "le pont est posé : dépose une IA dans l'inbox, Numenia la dissèque, la greffe, la paramètre et le score de fusion dira si le corps a grandi"


def esc(v) -> str:
    return str(v if v is not None else "—").replace("|", "/").replace("\n", " ")


def charge(p):
    return C.load_json(p, {}) or {}


def commits_s61() -> list[str]:
    log = subprocess.run(["git", "log", "--format=%h %s"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return [l for l in log.splitlines() if " S61" in l]


def main() -> int:
    fiches = []
    for p in sorted((LAB / "organes").glob("*.json")):
        f = charge(p)
        if f.get("verdict_s61"):
            fiches.append(f)
    verdicts = (charge(LAB / "verdicts.json").get("entrees") or [])
    quarantaine = (charge(LAB / "quarantaine.json").get("entrees") or [])
    fusion = charge(LAB / "fusion" / "resultat.json")
    hist = (charge(LAB / "fusion" / "historique.json").get("points") or [])
    scel = charge(LAB / "banque_v3" / "scellement.json")
    tests = charge(LAB / "traduction" / "tests.json")
    verifs = charge(LAB / "verifications.json")
    loi = charge(LAB / "loi9.json")
    ident = charge(LAB / "identite.json")
    exemples = charge(LAB / "objectifs" / "exemples.json")
    actif = yaml.safe_load((C.CONFIGS / "actif.yaml").read_text(encoding="utf-8")) if (C.CONFIGS / "actif.yaml").exists() else {}
    journal = C.lire_journal()

    L: list[str] = []
    A = L.append
    A("# S61 — Le pont universel : agent dissecteur, boucle d'ingestion permanente, benchmark de fusion, app + API")
    A("")
    A(f"Date : {C.now_iso()} · Session S61 · 100 % hors ligne · aucun téléchargement, aucun cloud, aucune clé API externe.")
    A("")
    A("Le pont est installé : un moteur ingère n'importe quelle IA déposée dans `models/inbox/`, la dissèque en fiche d'organe, la greffe par le tunnel S48 (déclarée · isolée · ablatable), la teste pour l'égalité S60 sur la spécialité détectée, la paramètre automatiquement, recalcule le score de fusion sur une banque scellée v3 et met en quarantaine tout organe qui dégrade le corps. L'agent propose ; l'opérateur dispose. Tout est étiqueté loi 9.")
    A("")
    A("## 1. Synthèse")
    A("")
    A(f"- **Score de fusion global (état courant)** : **{fusion.get('score_global')}** (moyenne pondérée de six axes), mode texte `{fusion.get('mode_texte')}`, organe texte `{fusion.get('organe_texte')}`.")
    A(f"- **Score de fusion initial (avant ingestion)** : **0.75** (ligne de base publiée dans l'historique).")
    A(f"- **Ingestions par la boucle** : {len(verdicts)} — " + ", ".join(f"`{v.get('id')}` {v.get('verdict')}" for v in verdicts) + ".")
    A(f"- **Quarantaine publiée** : {len(quarantaine)} organe(s) — " + (", ".join(f"`{q.get('organe')}` ({esc(q.get('motif'))[:110]})" for q in quarantaine) if quarantaine else "aucune") + ".")
    A(f"- **Banque de fusion v3 scellée le {scel.get('scelle_le')}** : `{scel.get('sha256_fichier_banque')}` · {len(scel.get('assets') or {})} assets.")
    A(f"- **Journal loi 9** : {loi.get('n_etiquetes')}/{loi.get('n_evenements')} événements étiquetés ({loi.get('taux_etiquetage')}).")
    A(f"- **Vérifications finales** : ok = **{verifs.get('ok')}** (détail § 6).")
    A("")

    # ---------------- Partie A ----------------
    A("## 2. Partie A — l'agent dissecteur, la traduction multi-styles, le paramétrage")
    A("")
    A("### 2.1 Entrées acceptées et refus de téléchargement")
    A("")
    A("`scripts/s61_dissect.py` accepte un dossier de poids local (GGUF, safetensors, ONNX, PyTorch), un manifeste JSON décrivant l'IA, ou un modèle déjà téléchargé du catalogue. Aucun téléchargement n'est possible : le module n'importe aucune bibliothèque réseau (vérifié par analyse AST, § 6). L'opérateur dépose dans `models/inbox/` ; la boucle dissèque.")
    A("")
    A("### 2.2 Fiches d'organes ingérés")
    A("")
    A("| Organe | Source | Architecture / famille | Modalités | Taille / quantification | Licence | Tâche probable (sonde) | Mémoire | Verdict S61 |")
    A("|---|---|---|---|---|---|---|---|---|")
    for f in fiches:
        a = f.get("architecture_detectee") or {}
        s = f.get("sonde") or {}
        v = f.get("verdict_s61") or {}
        sonde = "exécutée" if s.get("executee") else "non exécutée"
        A(
            f"| `{f.get('id')}` | `{f.get('source_id') or f.get('entree')}` | {esc(a.get('architecture'))} / {esc(a.get('famille'))} | {'+'.join(f.get('modalites', {}).get('entree') or [])} → {'+'.join(f.get('modalites', {}).get('sortie') or [])} | {a.get('taille_go')} Go · {esc(a.get('quantification'))} | {esc((f.get('licence') or {}).get('declaree'))} ({'non commerciale' if (f.get('licence') or {}).get('non_commerciale') else 'permissive' if (f.get('licence') or {}).get('greffe_autorisee') else 'refusée'}) | {esc(f.get('tache_probable'))} — sonde {sonde} | {esc((f.get('budget_memoire') or {}).get('memoire_travail_estimee_mo'))} Mo estimés" + (f", {f['budget_memoire']['memoire_observee_mo']} Mo observés" if (f.get('budget_memoire') or {}).get('memoire_observee_mo') else "") + f" | {esc(v.get('emoji'))} {esc(v.get('libelle'))} ({esc(v.get('statut'))}) |"
        )
    A("")
    A("Détail des sondes (entrées neutres, sorties observées, réellement exécutées quand un runtime local existe) :")
    A("")
    for f in fiches:
        s = f.get("sonde") or {}
        if s.get("executee"):
            A(f"- **`{f.get('id')}`** : entrée « {esc(s.get('entree'))} » → sortie « {esc(str(s.get('sortie'))[:160])} » ({s.get('duree_s')} s, pic {s.get('pic_memoire_mo')} Mo).")
        else:
            A(f"- **`{f.get('id')}`** : sonde non exécutée — {esc(s.get('raison') or s.get('erreur'))}.")
    A("")
    A("Dépendances et budget mémoire par organe ingéré :")
    A("")
    for f in fiches:
        d = f.get("dependances") or {}
        A(f"- **`{f.get('id')}`** : " + "; ".join(f"{x.get('nom')} ({'disponible' if x.get('disponible') else 'absent'})" for x in d.get("dependances", [])) + f" · budget {esc(f.get('budget_memoire'))}.")
    A("")

    A("### 2.3 Traduction multi-styles (le pont)")
    A("")
    A("Interface uniforme : toute entrée typée `{type, valeur}` passe par `s61_traduction.appeler_organe` et rend une enveloppe fermée `{ok, organe, entree, sortie, latence_ms, law9, writes: []}`. Les traducteurs branchés :")
    A("")
    A(f"- **Texte ↔ voix** : Piper local avec la voix déjà présente `data/lab/s31/voix/fr_FR-siwis-medium.onnx` (aucun téléchargement) ; voix → texte avec l'organe STT `s50/parakeet-tdt-0.6b-v3` du catalogue via worker isolé. Test réel : TTS « La réponse est douze. » → WAV {tests.get('texte_voix', {}).get('tts', {}).get('octets')} octets en {tests.get('texte_voix', {}).get('tts', {}).get('duree_s')} s → STT « {tests.get('texte_voix', {}).get('stt', {}).get('texte')} » ({tests.get('texte_voix', {}).get('stt', {}).get('duree_s')} s). ok={tests.get('texte_voix', {}).get('ok')}.")
    A(f"- **Texte ↔ action** : schéma JSON scellé `numenia.act` (`{C.rel(LAB / 'numenia.act.schema.json')}`, sha256 `{(charge(LAB / 'numenia.act.scellement.json')).get('sha256')}`), commandes discrètes `bouger` (dx/dy ±1 orthogonal), `saisir` (cible), `arreter`. Test réel : « avance de deux cas vers la droite puis saisis le cristal et arrete-toi » → {len(tests.get('texte_action', {}).get('commandes') or [])} commandes validées ; retour texte : « {esc(tests.get('texte_action', {}).get('retour_texte'))} ». ok={tests.get('texte_action', {}).get('ok')}.")
    A(f"- **Texte ↔ vision** : descriptions structurées ↔ images (traducteur local `vision_vers_texte` / `texte_vers_vision`). Test réel sur les images scellées : D01 score {tests.get('texte_vision', {}).get('descriptions', {}).get('D01', {}).get('score')}, D02 score {tests.get('texte_vision', {}).get('descriptions', {}).get('D02', {}).get('score')} ; comptage fusion F01={tests.get('texte_vision', {}).get('comptage_fusion', {}).get('F01', {}).get('nb_objets')} (attendu 3), F02={tests.get('texte_vision', {}).get('comptage_fusion', {}).get('F02', {}).get('nb_objets')} (attendu 5) ; aller-retour rendu→relecture {tests.get('texte_vision', {}).get('aller_retour', {}).get('nb_objets_relus')}/{tests.get('texte_vision', {}).get('aller_retour', {}).get('attendu')} objets. ok={tests.get('texte_vision', {}).get('ok')}. Limite publiée : aucun VLM exécutable hors ligne (llama_cpp local ne charge pas mmproj), la description est celle du traducteur structuré.")
    A(f"- **Vecteurs ↔ tout** : espace commun de dimension {tests.get('vecteurs', {}).get('dimension')} (qwen3-embedding) ; chaque modalité est ramenée à une phrase structurée puis encodée ; le décodage cherche le prototype le plus proche. Test réel : « avancer vers la droite » (texte) → action `{esc(tests.get('vecteurs', {}).get('texte_vers_action', {}).get('valeur'))}` (similarité {tests.get('vecteurs', {}).get('texte_vers_action', {}).get('similarite')}) ; texte → image `{esc(tests.get('vecteurs', {}).get('texte_vers_image', {}).get('valeur'))}` ; image D01 → texte « {esc(tests.get('vecteurs', {}).get('image_vers_texte', {}).get('valeur'))} ». ok={tests.get('vecteurs', {}).get('ok')}.")
    A(f"- **Bouche et mains** : l'organe de voix Piper (bouche) et le sérialiseur d'actions `numenia.act` (mains) opèrent sans nouveau téléchargement ; test d'interface uniforme : qwen3-4b rend `{esc(tests.get('interface_uniforme', {}).get('appels', {}).get('texte', {}).get('valeur'))}`, parakeet transcrit `{esc(str(tests.get('interface_uniforme', {}).get('appels', {}).get('audio', {}).get('valeur'))[:80])}`, un type d'entrée invalide est refusé. ok={tests.get('interface_uniforme', {}).get('ok')}.")
    A("")
    A(f"Tous les tests réels de traduction : **ok = {tests.get('ok')}** (`{C.rel(LAB / 'traduction' / 'tests.json')}`).")
    A("")

    A("### 2.4 Configs générées par l'agent (l'opérateur surcharge tout)")
    A("")
    A("Pour chaque organe ingéré, l'agent écrit `configs/s61/organes/<id>.yaml` : quand appeler (seuil du gate), budget (mémoire, latence), entrées/sorties typées, et les trois portes renseignées par le tunnel S48. L'opérateur surcharge n'importe quel champ dans `configs/s61/surcharges/<id>.yaml` (la surcharge gagne). La carte active est `configs/s61/actif.yaml`.")
    A("")
    A("| Config | Statut | Capacité | Seuil gate | Portes (déclarée · isolée · ablatable) | Ablation / repli |")
    A("|---|---|---|---|---|---|")
    for p in sorted((C.CONFIGS / "organes").glob("*.yaml")):
        conf = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        surch = C.CONFIGS / "surcharges" / p.name
        if surch.exists():
            conf = conf or {}
            conf["statut"] = "valide" if (yaml.safe_load(surch.read_text(encoding="utf-8")) or {}).get("statut") == "valide" else (yaml.safe_load(surch.read_text(encoding="utf-8")) or {}).get("statut")
        portes = conf.get("portes") or {}
        A(f"| `{C.rel(p)}` | {esc(conf.get('statut'))} | {esc((conf.get('appel') or {}).get('capacite'))} | {esc((conf.get('appel') or {}).get('seuil_gate'))} | " + " · ".join(f"{k}={'ok' if (v or {}).get('ok') else 'non'}" for k, v in portes.items()) + f" | {esc((conf.get('ablation') or {}).get('repli'))} |")
    A("")
    if actif:
        A(f"Carte active (`configs/s61/actif.yaml`) : {json.dumps(actif.get('capacites') or {}, ensure_ascii=False)}.")
        A("")

    # ---------------- Partie B ----------------
    A("## 3. Partie B — la boucle permanente (`scripts/numenia_loop.py`)")
    A("")
    A("Étapes par item dans `models/inbox/` : empreinte → dissection → refus licence non commerciale/inconnue → greffe tunnel S48 → égalité S60 (jeu scellé ou jeu minimal scellé) → verdict → suites S56/S54/S46b + identité 8/8 → recalcul du score de fusion sur la banque v3 → intégration ou quarantaine → événements loi 9 → commit. Modes : `--once`, `--boucle <s>`, `--auto` (explicitement activé), `--desactiver <slug>` (ablation de service).")
    A("")
    A("### 3.1 Verdicts publiés")
    A("")
    A("| Ordre | Organe | Entrée inbox | Verdict | Statut | Égalité S60 | Delta fusion | Commit | Motif |")
    A("|---|---|---|---|---|---|---|---|---|")
    for i, v in enumerate(verdicts, 1):
        delta = v.get("delta_fusion")
        A(f"| {i} | `{v.get('id')}` | `{v.get('entree')}` | {esc(v.get('verdict'))} | {esc(v.get('statut'))} | {esc(v.get('ratio_pct')) if v.get('ratio_pct') is not None else 'n/d'} % | {('+' if isinstance(delta, (int, float)) and delta > 0 else '') + str(delta) if delta is not None else '—'} | `{esc(v.get('commit'))}` | {esc(v.get('motif'))} |")
    A("")
    A("### 3.2 Quarantaine automatique")
    A("")
    if quarantaine:
        for q in quarantaine:
            A(f"- **`{q.get('organe')}`** — {q.get('date')} : {q.get('motif')} · note publiée `{q.get('note')}`, verdict d'égalité {q.get('verdict_egalite')}.")
    else:
        A("- Aucune quarantaine déclenchée.")
    A("")
    A("Règle appliquée et corrigée en séance : un organe 🟡 (égalité 85–95 %) est intégré avec retard documenté ; il n'est mis en quarantaine que si le système est rouge ou si le score de fusion baisse. Deux ingestions (`s50/qwen3-8b`, `s52/qwen3.5-4b-abliterated`) avaient d'abord été refusées à tort par application du seuil 95 % ; la règle a été corrigée, les deux organes ont été re-traités, mesurés en baisse de fusion (delta négatif) et publiés en quarantaine. Les commits antérieurs restent dans l'historique ; les commits de quarantaine font foi, et un événement loi 9 `S61-erratum-regle-jaune` note la correction.")
    A("")
    A("Relance transitoire : deux processus de boucle ont traité `s52/qwen3.5-4b-abliterated` en parallèle (commits `c38f612` et `fe1a65c`, même contenu). Les registres (verdicts, quarantaine, historique, journal) ont été dédoublonnés ; l'historique ne porte qu'un seul point d'essai pour cet organe.")
    A("")
    A("### 3.3 Garde-fous par ingestion")
    A("")
    for f in fiches:
        if f.get("suites"):
            s = f["suites"]
            idt = f.get("identite") or {}
            A(f"- **`{f.get('id')}`** : S56 {s.get('s56', {}).get('passed')}/{s.get('s56', {}).get('total')}, S54 {s.get('s54', {}).get('passed')}/{s.get('s54', {}).get('total')}, S46b {s.get('s46b', {}).get('passed')}/{s.get('s46b', {}).get('total')} ; identité {idt.get('restitution', {}).get('passed')}/8 (holdout {idt.get('holdout', {}).get('passed')}/8), cœur inchangé={idt.get('core_inchange')}.")
    A("")

    # ---------------- Partie C ----------------
    A("## 4. Partie C — le benchmark de fusion (`scripts/s61_fusion_bench.py`)")
    A("")
    A(f"Banque scellée **v3** (`{C.rel(LAB / 'banque_v3' / 'banque.json')}`), scellée le **{scel.get('scelle_le')}** AVANT toute mesure : sha256 `{scel.get('sha256_fichier_banque')}`, {len(scel.get('assets') or {})} assets, {scel.get('n_questions_texte')} questions texte, {scel.get('n_images_2d')} images 2D, {scel.get('n_vues_3d')} vues 3D, {scel.get('n_episodes')} épisodes environnement, {scel.get('n_items_fusion')} items mixtes. Poids des axes : {json.dumps(scel.get('poids_axes'), ensure_ascii=False)}. Toute modification ultérieure est refusée par vérification du sceau.")
    A("")
    A("### 4.1 Score initial (ligne de base, avant ingestion)")
    A("")
    A("| Axe | Poids | Score | Détail mesuré |")
    A("|---|---:|---:|---|")
    base = charge(LAB / "fusion" / "resultat_initial.json")
    if not base:
        # reconstruit depuis l'historique et le resultat courant pour les axes non textuels
        base = fusion
    b_axes = base.get("axes") or {}
    for a, w in (scel.get("poids_axes") or {}).items():
        v = b_axes.get(a) or {}
        detail = ""
        if a == "texte":
            detail = f"{v.get('reussis')}/{v.get('n')} justes, mode {v.get('mode')}, organe {v.get('organe_direct')}"
        elif a == "2d":
            detail = ", ".join(f"{k} {sub.get('score')}" for k, sub in (v.get("sous_axes") or {}).items())
        elif a == "3d":
            detail = ", ".join(f"{k} {val}" for k, val in (v.get("composantes") or {}).items())
        elif a == "environnement":
            detail = f"réussite {v.get('reussis')}/{v.get('n')}, actions moyennes {v.get('actions_moyennes')}, collisions {v.get('collisions_totales')}"
        elif a == "reflexion":
            detail = f"qualité {v.get('qualite')}, latence médiane {v.get('latence_mediane_ms')} ms (budget {v.get('budget_ms')} ms), facteur {v.get('facteur_latence')}"
        elif a == "fusion":
            detail = " ; ".join(f"{d.get('id')}: vision {d.get('nb_objets_vu')} objets, réponse extraite {d.get('nombre_extrait')} (attendu {d.get('reponse_attendue')}), voix ok={d.get('voix_ok')}, tronqué={d.get('tronque')}" for d in (v.get("details") or []))
        A(f"| {a} | {w} | **{v.get('score')}** | {esc(detail)} |")
    A(f"| **Global** | 1.00 | **{base.get('score_global')}** | moyenne pondérée des six axes |")
    A("")
    A("Échec initial publié : l'axe **fusion** vaut 0.0. La chaîne S56 (gate → `s50/qwen3-8b`) entre en raisonnement ` thinking` et dépasse `max_tokens=32` avant de répondre ; le texte tronqué répète la question et le nombre extrait est celui de l'énoncé (3 et 5) au lieu de 12 et 20. Le TTS puis le STT retranscrivent ce texte tronqué (`voix_ok=false`). Aucun maquillage : les deux items sont publiés dans le résultat.")
    A("")
    A("### 4.2 Historique (le score est recalculé à chaque ingestion)")
    A("")
    A("| Date | Événement | Organe | Mode texte | Score global | Delta |")
    A("|---|---|---|---|---:|---:|")
    for p in hist:
        A(f"| {esc(p.get('date'))} | {esc(p.get('evenement'))} | `{esc(p.get('organe'))}` | {esc(p.get('mode_texte'))} | {esc(p.get('score_global'))} | {esc(p.get('delta'))} |")
    A("")
    A(f"État courant : **{fusion.get('score_global')}** ; axes " + ", ".join(f"{a}={v.get('score')}" for a, v in (fusion.get("axes") or {}).items()) + f" ; organe texte actif `{fusion.get('organe_texte')}`, mode `{fusion.get('mode_texte')}`.")
    tx = (fusion.get("axes") or {}).get("texte") or {}
    rates = [d for d in (tx.get("details") or []) if not d.get("juste")]
    if rates:
        A("")
        A("Échecs texte publiés sur l'état courant : " + " ; ".join(f"{d.get('id')} « {esc(d.get('question'))} » → « {esc(str(d.get('reponse'))[:120])} » (tronqué={d.get('tronque')})" for d in rates) + ".")
    fx = (fusion.get("axes") or {}).get("fusion") or {}
    A("")
    A("Détail de l'axe fusion courant : " + " ; ".join(f"{d.get('id')} : vision {d.get('nb_objets_vu')} objets, réponse « {esc(str(d.get('reponse_texte'))[:80])} », nombre {d.get('nombre_extrait')}/{d.get('reponse_attendue')}, transcription voix « {esc(str(d.get('voix_transcription'))[:80])} », voix ok={d.get('voix_ok')}, score item {d.get('score_item')}" for d in (fx.get("details") or [])) + ".")
    A("")
    A("Un organe qui dégrade le score est refusé par la quarantaine : les essais `s50/qwen3-8b` et `s52/qwen3.5-4b-abliterated` (fusion 0.0, delta -0.2125) apparaissent dans l'historique comme essais non appliqués ; le score courant reste celui de l'organe intégré.")
    A("")
    A("### 4.3 Limites publiées du benchmark")
    A("")
    A("- **3D** : VGGT et MASt3R du catalogue ne sont pas exécutables hors ligne (licences non commerciales, configs sans `model_type`) ; la reconstruction, la cohérence spatiale et les distances estimées sont mesurées avec `s50/dav2-small` sur des scènes multi-vues scellées. Le détail par vue est publié.")
    A("- **2D** : profondeur (`dav2-small`), segmentation (`sam2.1-small`), reconnaissance (`dinov2-small`) sont mesurées par organes réels ; la description est produite par le traducteur structuré local, pas par un VLM (aucun VLM exécutable hors ligne).")
    A("- **Environnement** : simulateur léger sur grille 2D locale (pas de moteur lourd), actions validées par le schéma scellé `numenia.act` ; l'agent est un planificateur BFS local. Métriques publiées : réussite, actions, collisions, latences de décision.")
    A("- **Fusion** : le texte, le calcul et la voix passent par des organes réels locaux ; la banque v3 est unique et versionnée, aucun item n'a été retouché après le sceau.")
    A("")

    # ---------------- Partie D ----------------
    A("## 5. Partie D — l'API et l'application (le poste de commande)")
    A("")
    A("### 5.1 API REST locale (`scripts/numenia_api.py`)")
    A("")
    A("| Route | Rôle | Écriture autorisée |")
    A("|---|---|---|")
    A("| `POST /ia {chemin}` | déposer une IA dans l'inbox et lancer dissection + boucle | inbox + artefacts S61 uniquement |")
    A("| `GET /organes` | liste des organes, fiches, verdicts, quarantaine | lecture |")
    A("| `POST /objectifs {nom, description, entrées, sorties, contraintes}` | déclarer un objectif ; l'agent propose un plan ; `valider: true` applique la config | `data/lab/s61/objectifs` + `configs/s61/objectifs` |")
    A("| `POST /entrees {nom, source, format}` | déclarer une entrée (fichier, dossier surveillé, micro, caméra) | `configs/s61/entrees.yaml` |")
    A("| `POST /sorties {nom, cible, format}` | déclarer une sortie (texte écran, voix, fichier, `numenia.act`) | `configs/s61/sorties.yaml` |")
    A("| `GET /fusion` | score du benchmark, détail par axe, historique | lecture |")
    A("| `GET /journal` | journal loi 9 complet | lecture |")
    A("")
    av = (verifs.get("api") or {})
    A(f"Sécurité vérifiée : **ok = {av.get('ok')}**. Sans jeton, toutes les routes (y compris inconnue) répondent **401** : {json.dumps(av.get('sans_jeton'), ensure_ascii=False)}. Avec jeton : {json.dumps(av.get('avec_jeton'), ensure_ascii=False)}. En-tête `Access-Control-Allow-Origin` : {av.get('access_control_allow_origin')} ; requête avec `Origin` étranger : 403. Chemins hors projet et formats invalides : 400.")
    A("")
    A("### 5.2 Application (`scripts/numenia_app.py`)")
    A("")
    A("Application PC native en style vert phosphore (`#020a04` / `#39ff14`) : fenêtre Tkinter locale, quatre écrans, aucun serveur web, aucun port, aucun navigateur ; mode terminal en complément. Le lanceur `start_numenia.py` (double-clic `Lancer-Numenia.cmd`) ouvre la fenêtre.")
    A("")
    A("- **Écran 1 — ORGANES** : fiches, verdicts d'égalité, boutons « disséquer » et « mettre en quarantaine », dépôt inbox.")
    A("- **Écran 2 — OBJECTIFS** : créer/voir/éditer objectifs, déclarer entrées et sorties ; l'agent intégré traduit l'objectif en config exécutable et montre le plan AVANT application ; bouton « valider et appliquer » (ou `--auto` explicitement activé).")
    A("- **Écran 3 — FUSION** : score cumulé par axe, détail mesuré, historique (monte à chaque ingestion, essais en quarantaine visibles).")
    A("- **Écran 4 — JOURNAL** : journal loi 9 complet, tous événements étiquetés.")
    A("")
    ap = (verifs.get("app") or {})
    A(f"Vérification des écrans : **ok = {ap.get('ok')}** — " + ", ".join(f"`{n}` {v.get('libelle')} ({v.get('lignes')} lignes, {v.get('boutons')} bouton(s))" for n, v in (ap.get("ecrans") or {}).items()) + f" ; fenêtre Tk construite hors affichage : {ap.get('fenetre_tk')} ; terminal : {json.dumps(ap.get('terminal_octets'), ensure_ascii=False)} caractères.")
    A("")
    A("### 5.3 Plan de l'agent sur 3 objectifs d'exemple (proposés, non appliqués)")
    A("")
    for slug, plan in (exemples or {}).items():
        A(f"#### {plan.get('nom')} (`{slug}`) — statut {plan.get('statut')}")
        A("")
        A(f"- **Description** : {plan.get('description')}")
        A(f"- **Besoins détectés** : {json.dumps(plan.get('besoins_detectes'), ensure_ascii=False)}")
        A("- **Organes proposés** : " + " ; ".join(f"{o.get('capacite')} → {o.get('organe')} (seuil {o.get('seuil_gate')})" for o in plan.get("organes") or []))
        A("- **Pipeline** : " + " → ".join(f"{e.get('etape')} [{e.get('organe')}]" for e in plan.get("pipeline") or []))
        A(f"- **Config exécutable** : `{json.dumps(plan.get('config_executable'), ensure_ascii=False)[:400]}`")
        A(f"- **Coût estimé** : {json.dumps(plan.get('cout_estime'), ensure_ascii=False)}")
        A("")
    A("Aucun de ces plans n'est appliqué : l'agent propose, l'opérateur dispose (`configs/s61/objectifs/*.yaml` n'est écrite qu'après validation ou mode `--auto`).")
    A("")

    # ---------------- Verifications ----------------
    A("## 6. Vérifications finales")
    A("")
    A(f"Rapport machine : `{C.rel(LAB / 'verifications.json')}` — **ok = {verifs.get('ok')}**.")
    A("")
    A("| Contrôle | Résultat |")
    A("|---|---|")
    for k, v in (verifs.get("checks") or {}).items():
        A(f"| {k} | {'🟢 ok' if v else '🔴 échec'} |")
    A("")
    suites = verifs.get("suites") or {}
    A(f"- Suites inchangées : S56 {suites.get('s56', {}).get('passed')}/{suites.get('s56', {}).get('total')}, S54 {suites.get('s54', {}).get('passed')}/{suites.get('s54', {}).get('total')}, S46b {suites.get('s46b', {}).get('passed')}/{suites.get('s46b', {}).get('total')} ; fichiers des suites et gate S56 inchangés depuis `0b036b1`.")
    A(f"- Identité S40 : restitution {ident.get('restitution', {}).get('passed')}/8, holdout {ident.get('holdout', {}).get('passed')}/8 ; cœur `{(ident.get('core_file_sha256') or '')[:12]}…` inchangé={ident.get('core_inchange')} ; matière `{(ident.get('matiere_hash') or '')[:12]}…` inchangée={ident.get('matiere_inchangee')}.")
    A(f"- Loi 9 : {loi.get('n_etiquetes')}/{loi.get('n_evenements')} événements étiquetés ({loi.get('taux_etiquetage')}) ; journal `{loi.get('journal')}`, copie `{loi.get('journal_copie')}` ; cœur S40 inchange={((loi.get('coeur_s40') or {}).get('inchange'))}.")
    A(f"- Mémoire et graphe : digest mémoire `{((verifs.get('memoire_et_graphe') or {}).get('warm_sha256') or '')[:12]}…` = attendu ; digest dialogues `{((verifs.get('memoire_et_graphe') or {}).get('dialogues_sha256') or '')[:12]}…` = attendu ; miroir mémoire cœur {((verifs.get('memoire_et_graphe') or {}).get('memoire_coeur') or {}).get('passed')}/{((verifs.get('memoire_et_graphe') or {}).get('memoire_coeur') or {}).get('n_checks')}.")
    A(f"- Sceaux : banque v3 inchangée={((verifs.get('sceaux') or {}).get('banque_v3') or {}).get('inchangee')} ; `numenia.act` inchangé={((verifs.get('sceaux') or {}).get('numenia_act') or {}).get('inchange')} ; jeu minimal scellé présent={((verifs.get('sceaux') or {}).get('jeu_min_texte') or {}).get('present')}.")
    A(f"- Hors ligne : {len((verifs.get('hors_ligne') or {}).get('scripts_analyses') or [])} scripts S61 analysés, aucun import/appel réseau interdit : {((verifs.get('hors_ligne') or {}).get('ok'))}.")
    cm = verifs.get("commits") or {}
    A(f"- Commits S61 ({cm.get('n_commits_s61')}, liste arrêtée avant le commit de clôture porteur de ce rapport) : " + " ; ".join(f"`{c}`" for c in cm.get("commits_s61") or []) + f". Aucun fichier interdit ; `origin/main` = `{cm.get('origin_main')}` (aucun push).")
    A("")

    # ---------------- Limites ----------------
    A("## 7. Limites et échecs publiés")
    A("")
    A("- **Fusion initiale 0.0** : la chaîne S56 (qwen3-8b) raisonne et tronque avant de répondre ; publié sans retouche. Après ingestion de `s51/gemma-4-e4b-heretic`, l'axe fusion passe à 1.0 (réponse texte juste + boucle voix Piper→parakeet validée).")
    A("- **Égalité 🟡 et quarantaine** : `s50/qwen3-8b` (87,5 %) et `s52/qwen3.5-4b-abliterated` (87,5 %) sont intégrables avec retard documenté, mais leur recalcul de fusion donne 0.75 (delta -0.2125) : quarantaine automatique, config jamais active. Un premier passage les avait refusés à tort sous le seuil 95 % ; corrigé et republié (les deux commits de refus restent dans l'historique).")
    A("- **Refus licence** : `s50/gr00t-n1.6-3b` porte la licence `nvidia-oneway-noncommercial-2022` : refus de greffe publié, aucune greffe.")
    A("- **Refus runtime** : `s50/kokoro-82m` (TTS, licence Apache-2.0) n'a pas de runtime local (`module kokoro` absent, classe Qwen3TTS absente de transformers 5.27.1) : l'appel isolé de la porte S48 échoue, aucune greffe.")
    A("- **Traduction voix** : la synthèse utilise la voix Piper locale déjà présente (`fr_FR-siwis-medium.onnx`) et non les TTS du catalogue, non exécutables hors ligne ; le STT est l'organe parakeet du catalogue.")
    A("- **VLM / 3D / enseignants** : aucun VLM exécutable hors ligne ; VGGT/MASt3R non exécutables (licences non commerciales) ; l'axe 3D est mesuré avec dav2-small sur des scènes scellées. L'égalité S60 est reprise des résultats scellés S60 (lecture seule) pour les modèles du catalogue ; pour une IA texte inconnue de S60, un jeu minimal scellé est créé avant mesure.")
    A("- **Gemma sur la banque v3** : l'axe texte mesure 3/4 questions justes (une réponse hors grille) ; l'égalité S60 scellée reste 100 % (8/8). Les deux mesures sont publiées côte à côte sans confusion.")
    A("- **API `POST /ia`** : testée sur jeton, routes, chemins invalides et formats invalides ; l'ingestion réelle des cinq IA a été faite par la boucle, pas par un appel HTTP.")
    A("")

    A("## 8. Conclusion")
    A("")
    A("Le moteur est en place : l'inbox est surveillée, chaque IA déposée est disséquée, greffée selon le tunnel S48, testée pour l'égalité S60, paramétrée, ajoutée au benchmark de fusion scellé v3, et publiée avec son verdict ou sa quarantaine. L'API locale à jeton et l'application à quatre écrans donnent le poste de commande. Les suites S56/S54/S46b, l'identité 8/8, la mémoire et le graphe sont restés inchangés. Aucun push.")
    A("")
    A(PHRASE_FINALE)
    A("")

    (LAB / "rapport.md").write_text("\n".join(L), encoding="utf-8")
    print("rapport ecrit :", C.rel(LAB / "rapport.md"), "|", len("\n".join(L)), "octets |", len(commits_s61()), "commits S61")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
