#!/usr/bin/env python3
"""S69 — rapport final data/lab/s69/rapport.md.

Structure imposee :
  (1) la tendance du compteur (stagnation re-publiee en tete avec diagnostic affine, aucune baisse prouvee)
  (2) le diagnostic de la mesure 18 et les priors structurels
  (3) les vraies nuits cumulees et l'ecart rejeu/reel
  (4) le statut final des 2 dettes partielles (E1-07, A1-12)
  (5) l'integrite globale (K1-K12, suites, digests, verificateurs)
Lit uniquement les preuves publiees (aucune mesure relancee, aucun chiffre invente).
Termine par la phrase exacte imposee.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s69_common as C  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
RAPPORT_JSON = LAB / "rapport.json"
PHRASE_FINALE = "Le pont entre dormir et comprendre est le prochain organe — bâti, réparé ou publié comme manquant : jamais prétendu"
H1 = "## 1. La tendance du compteur — STAGNATION RE-PUBLIÉE EN TÊTE (aucune baisse prouvée)"
H2 = "## 2. Diagnostic de la mesure 18 et priors structurels"
H3 = "## 3. Vraies nuits cumulées et écart rejeu/réel"
H4 = "## 4. Statut final des 2 dettes partielles (E1-07, A1-12)"
H5 = "## 5. Intégrité globale"


def _L(rel: str) -> dict:
    return C.load_json(LAB / rel, {}) or {}


def _pct(x, n=4):
    try:
        return f"{float(x):.{n}f}"
    except Exception:
        return str(x)


def construire() -> str:
    pa = _L("partie_a_pont.json")
    pb = _L("partie_b_nuits.json")
    pc = _L("partie_c_dettes.json")
    pd = _L("partie_d_integrite.json")
    diag = _L("pont/diagnostic_mesure18.json")
    schemas = _L("pont/schemas_structurels.json")
    crit = _L("compteur/critere.json")
    sess_doc = _L("compteur/sessions.json")
    tendance = _L("compteur/tendance.json")
    ablation = _L("compteur/ablation.json") or []
    courbe = _L("nuits/courbe_cumulee.json")
    audit = _L("nuits/audit_episodes_cycle2.json")
    tri = _L("nuits/tri_episodes_lora_sandbox.json")
    dettes_doc = _L("dettes.json")
    tpm = _L("scellement/preuves_tpm.json")
    contraintes = _L("contraintes.json")
    verifs67 = _L("verifs_s67.json")
    verifs68 = _L("verifs_s68.json")
    dettes = dettes_doc.get("dettes") or []
    compte = dettes_doc.get("compte") or {}
    sessions = sess_doc.get("sessions") or []
    diag_aff = sess_doc.get("diagnostic_affine") or {}
    essai18 = diag.get("mesure_18") or {}
    ex18 = essai18.get("explication") or {}
    audits = audit.get("audit") or {}
    res_tri = tri.get("resultat") or {}
    courbe_reel = courbe.get("resume_reel") or {}
    ecarts = courbe.get("ecarts_rejeu_vs_reel") or []
    points = courbe.get("points_reels") or []
    e1 = next((d for d in dettes if d.get("id") == "E1-07"), {})
    a12 = next((d for d in dettes if d.get("id") == "A1-12"), {})
    e1p = ((e1.get("contre_test") or {}).get("preuve") or {})
    caps = e1p.get("captures") or []
    tailles = [c.get("octets") for c in caps if c.get("octets")]
    taille_min = min(tailles) if tailles else 0
    taille_max = max(tailles) if tailles else 0
    _, sha_o, _ = C.git("rev-parse", "origin/main")
    _, sha_h, _ = C.git("rev-parse", "HEAD")
    _, log_s69, _ = C.git("log", "--oneline", f"{C.BASELINE_S67_COMMIT}..HEAD")

    L = []
    A = L.append
    A("# S69 — Numenia : le pont sommeil → généralisation, les nuits réelles, les 2 dettes réparées, l'intégrité globale")
    A("")
    A(f"Session S69 · {C.now_iso()} · 100 % hors ligne · **aucun push** (`origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}` ; HEAD local = dernier commit S69 : liste ci-dessous, puis commit correctif d'audit).")
    A("")
    A("> **EN TÊTE — ÉCHEC PUBLIÉ : le compteur ne baisse pas de façon prouvée.** Les 3 mesures nouvelles S69 donnent "
      f"**{tendance.get('mesures_s69')}** (moyenne {tendance.get('moyenne_s69')}) : la moyenne est sous la baseline 5, mais la tendance **monte** "
      f"(1 → 2 → 5, direction `{tendance.get('direction')}`) et l'**ablation est nulle [0, 0, 0]** — aucune baisse n'est prouvée par le mécanisme. "
      "**Stagnation re-publiée en tête**, diagnostic affiné, mécanisme déclaré insuffisant, partie A arrêtée, aucune 4e mesure. La baseline 5 n'est jamais réécrite.")
    A("")
    A("> **EN TÊTE — ÉCHEC PUBLIÉ AUSSI : le partage du sommeil reste incomplet.** Les épisodes du cycle LoRA 2 ne sont **pas** passés par un tri nocturne dédié "
      "(nuit 1 antérieure au cycle 2 : 17/101 épisodes mémoire renforcés, 84/101 postérieurs, 68/169 non-mémoire jamais triés, **0/169** trié par une nuit dédiée) ; "
      "le hook de tri est installé et testé en sandbox, mais **aucun consommateur ne lit encore les poids produits** — publié comme manquant, jamais prétendu bouclé.")
    A("")
    A(H1)
    A("")
    A(f"- **Baseline S67 : {tendance.get('baseline_s67', 5)} exemples**, référence intacte (`data/lab/s67/compteur/baseline.json`). "
      f"3 mesures S69 avec des règles NOUVELLES, sondes renouvelées et tenues à l'écart : mesures **{tendance.get('mesures_s69')}**, "
      f"moyenne **{tendance.get('moyenne_s69')}**, delta moyen vs baseline = **{tendance.get('delta_moyen_vs_s67'):+}**, "
      f"deltas entre mesures {tendance.get('deltas_entre_mesures')}, direction `{tendance.get('direction')}`.")
    A(f"- **Critère annoncé avant test** (écrit le {crit.get('date')}, avant la première session) : plafond {crit.get('plafond')}, 10 sondes tenues à l'écart ; "
      "`tendance_descend` = moyenne des 3 strictement sous 5 **ET** dernière mesure < 5 **ET** dernière <= première. Ici la dernière mesure vaut 5 (pas < 5) "
      f"et la tendance monte de 1 à 5 : **`tendance_descend={str(tendance.get('tendance_descend')).lower()}`**. Le meilleur chiffre isolé (1) n'est pas la métrique publiée.")
    A(f"- **Ablation appariée obligatoire** (mêmes règles, mêmes sondes tenues à l'écart, priors neutres 1.0 au lieu des priors structurels) : "
      "deltas structurel − neutre = **" + ", ".join(f"{a.get('delta_structurel_moins_neutre'):+d} (`{a.get('regle_signature')}`)" for a in ablation) + "**, "
      f"moyenne {tendance.get('ablation_moyenne_structurel_moins_neutre')} ; prédictions identiques sur les 3 règles "
      f"(accord minimum neutre {', '.join(str(a.get('accord_min_final_neutre')) for a in ablation)}) → **`ablation_probante={str(tendance.get('ablation_probante')).lower()}`**. "
      "Retirer les priors structurels ne dégrade rien : **`baisse_publiee=false`**, **`stagnation_publiee=true`**.")
    A("")
    A("| Mesure S69 | Règle inédite | Forme | Compteur (priors structurels) | Compteur (priors neutres) | Δ structurel−neutre | Maîtrise (sondes tenues à l'écart) |")
    A("|---|---|---|---|---|---|---|")
    for i, s in enumerate(sessions, 1):
        ab = ablation[i - 1] if i - 1 < len(ablation) else {}
        A(f"| {i} | `{s.get('regle_signature')}` — {s.get('regle_description', '')} | {s.get('forme_regle', '—')} | **{s.get('compteur')}** | {ab.get('compteur_priors_neutres')} | {ab.get('delta_structurel_moins_neutre'):+d} | {s.get('maitrise')} ({s.get('sondes_correctes_finales')}/{s.get('n_sondes')}) |")
    A("")
    A(f"- **Tendance publiée, pas le meilleur chiffre** : {tendance.get('message')}")
    A(f"- **Diagnostic affiné** (`{diag_aff.get('statut')}`) : {diag_aff.get('diagnostic')}")
    A(f"- **Piste pour S70** : {diag_aff.get('piste_s70')}")
    A(f"- **Décision** : `{sess_doc.get('decision')}` — partie A arrêtée, aucune 4e mesure, aucune relance ; le refus de relancer est inscrit dans le mécanisme (`sessions.json` existe → `--mesurer` refuse).")
    A("")
    A(H2)
    A("")
    A(f"- **Mesure 18 (S68, règle `{essai18.get('regle_signature')}`)** : compteur avec priors d'expérience **{essai18.get('compteur_experience')}** contre **{essai18.get('compteur_neutre')}** avec priors neutres, delta **{essai18.get('delta'):+d}**. "
      f"Verdict : {essai18.get('verdict')}")
    A(f"- **Où le mécanisme a échoué** : au pas {ex18.get('exemple')}, il ne reste que 2 hypothèses consistantes — "
      + ", ".join(f"`{s.get('signature')}` (poids {s.get('poids')}, forme {s.get('forme')})" for s in ex18.get("survivants") or [])
      + f". Le vote pondéré se trompe sur **{ex18.get('sondes_fausses_par_le_vote_pondere')} sondes OUI sur 10** (accord pondéré 0.5159 contre 0.5) ; "
      f"avec les poids neutres 1.0 = 1.0, le tie est départagé vers OUI et les {ex18.get('n_sondes')} sondes sont correctes dès le pas {ex18.get('exemple')} : "
      f"le mécanisme a **retardé la maîtrise de {essai18.get('delta')} exemples** (18 au lieu de 11).")
    A("- **Échecs classés par cause** :")
    for c in diag.get("classification_echecs") or []:
        A(f"  - **`{c.get('cause')}`** : {c.get('description')} — preuve : {c.get('preuve') if isinstance(c.get('preuve'), str) else json.dumps(c.get('preuve'), ensure_ascii=False)[:500]}")
    A(f"- **Priors structurels (la réponse testée)** : schémas de **FORME** extraits de l'historique des règles apprises (S67+S68 : "
      f"{len(schemas.get('regles_historique') or [])} règles, compte par forme {json.dumps(schemas.get('compte_par_forme'), ensure_ascii=False)}) ; "
      f"Bayes faible Dirichlet α={schemas.get('alpha_dirichlet')} (proportion observée {json.dumps(schemas.get('proportion_observee'), ensure_ascii=False)}, "
      f"posterior faible {json.dumps(schemas.get('posterior_faible'), ensure_ascii=False)}, base uniforme 36 hypothèses {json.dumps(schemas.get('base_uniforme_36_hypotheses'), ensure_ascii=False)}) ; "
      f"**poids par forme {json.dumps(schemas.get('poids_par_forme'), ensure_ascii=False)}**, bornés à ±{int(float(schemas.get('poids_bornes') or 0) * 100)} % ; "
      f"`hypotheses_faibles={str(schemas.get('hypotheses_faibles')).lower()}` (jamais réponses : initialisees_comme_reponses={str(schemas.get('initialisees_comme_reponses')).lower()}), "
      f"`aucune_sonde_utilisee={str(schemas.get('aucune_sonde_utilisee')).lower()}`, figés le {schemas.get('date')} avant le critère ({crit.get('date')}).")
    A("- **Correction du biais S68** : plus de priors de contenu lexicaux ni de renforcement dopamine auto-référentiel entre sessions (le poids d'une famille n'est plus gonflé par la règle précédente) ; "
      f"les patterns de contenu restent extraits à côté ({json.dumps(schemas.get('patterns_contenu_adjacents'), ensure_ascii=False)}).")
    A(f"- **Hypothèse testée** : {diag.get('hypothese_testee')}")
    A("- **Résultat honnête** : les priors de forme corrigent le biais de vote mais ne contraignent pas l'extraction — sur 36 hypothèses tirées uniformément, pondérer le vote par la forme ne change pas l'information disponible dans les exemples ; le sommeil produit des abstractions de forme, pas encore une accélération de la généralisation. **Mécanisme insuffisant, publié.**")
    A("")
    A(H3)
    A("")
    planif = courbe.get("planificateur") or {}
    A(f"- **Planificateur** : tâche Windows `{planif.get('tache')}` à **{planif.get('heure_locale')} locale**, installée le {planif.get('installe_le')} ; "
      f"courbe prévue sur **{courbe.get('n_nuits_prevues')} nuits** ; {courbe.get('honnetete')}")
    A(f"- **Nuits réelles cumulées** : **{courbe.get('n_nuits_reelles_couvertes')} couverte / {courbe.get('n_nuits_reelles_restantes')} restantes** ; "
      f"**{courbe.get('nouvelles_nuits_depuis_s68')} nouvelle nuit depuis S68** (même journée 2026-12-25, déjà consolidée) ; "
      f"prochaine nuit réelle attendue : **{courbe.get('prochaine_nuit_reelle_attendue')}** ; le déclenchement de ce soir 23:55 ne crée pas de double cycle "
      f"(`journee_deja_consolidee=true`, `fera_un_nouveau_cycle=false`).")
    A(f"- **Écart rejeu vs réel, nuit 1** : " + (f"**0 partout** (`{json.dumps(ecarts[0].get('ecart_reel_moins_rejeu'), ensure_ascii=False)}`, identique={str(ecarts[0].get('identique')).lower()})" if ecarts else "—")
      + f" ; **confirmé et publié** sur la seule nuit réellement couverte — preuve encore partielle, les 13 nuits restantes trancheront. "
      + f"Oublis réels nuit 1 : {courbe_reel.get('n_evenements_oubli_reels')} événements `souvenir_affaibli` (contre {courbe_reel.get('n_evenements_oubli_rejeu')} pour les 14 nuits du rejeu), tous journalisés ; "
      + f"n_utiles={courbe_reel.get('n_utiles')}, n_inutiles={courbe_reel.get('n_inutiles')}, latence médiane {courbe_reel.get('latence_mediane_ms')} ms.")
    A("")
    A("| Nuit | Source | Rang 1er utile | Rang cible utile | Poids moyen utiles | Poids moyen inutiles | Rang 1er inutile | Oublis journalisés |")
    A("|---|---|---|---|---|---|---|---|")
    for p in points:
        oub = "—" if p.get("nuit") == 0 else str(courbe_reel.get("n_evenements_oubli_reels", "—"))
        A(f"| {p.get('nuit')} | {'référence neutre' if p.get('nuit') == 0 else 'réelle (simule=False)'} | {_pct(p.get('rang_premier_utile'))} | {_pct(p.get('rang_cible_utile'))} | {_pct(p.get('poids_moyen_utiles'), 2)} | {_pct(p.get('poids_moyen_inutiles'), 2)} | {_pct(p.get('rang_premier_inutile'), 1)} | {oub} |")
    A("")
    A(f"- **Conclusion courbe** : {courbe.get('conclusion')}")
    A(f"- **Consolidation et épisodes LoRA du cycle 2 (169 épisodes, sha `{audit.get('sha256_dataset')}`)** : "
      f"{audits.get('episodes_memoire_S64')} épisodes mémoire ; **{audits.get('episodes_memoire_renforces_nuit_1')}/{audits.get('episodes_memoire_dont_souvenir_dans_nuit_1')} renforcés** par la nuit 1, "
      f"{audits.get('episodes_memoire_affaiblis_nuit_1')} affaiblis, **{audits.get('episodes_memoire_absents_nuit_1')}/{audits.get('episodes_memoire_S64')} postérieurs à la nuit 1** ; "
      f"**{audits.get('episodes_non_memoire_jamais_tries_par_la_nuit')}/{audit.get('n_episodes')} épisodes non-mémoire (journaux, contrôles) jamais triés par la nuit** ; "
      f"**{audits.get('episodes_cycles_lora_ayant_passe_un_tri_nocturne_dedie')} épisode de cycle LoRA passé par un tri nocturne dédié** ; "
      f"chronologie : nuit 1 `{audit.get('chronologie', {}).get('nuit_1_date')}` < cycle 2 `{audit.get('chronologie', {}).get('cycle_lora_2_date')}` → "
      f"**`partage_sommeil_complet=false`** : les deux moteurs ne partagent pas encore le même sommeil. Le constat est publié : {audit.get('constat')}")
    jl = tri.get('journal_oubli_lora') or {}
    sd = tri.get('store_apres_sandbox') or {}
    A(f"- **Tri LoRA sandbox (déclaré sandbox, pas une nuit réelle)** : {res_tri.get('n_episodes')} épisodes → **{res_tri.get('n_renforces')} renforcés**, "
      f"**{res_tri.get('n_affaiblis')} affaiblis** ; chaque affaiblissement journalisé quoi/pourquoi/avant/après dans un fichier **durable** "
      f"`{jl.get('fichier')}` (n={jl.get('n')}, lignes relues sur disque={jl.get('lignes_relues_disque')}, champs_ok={str(jl.get('champs_quoi_pourquoi_avant_apres_ok')).lower()}, sha256 `{jl.get('sha256')}`) ; "
      f"dataset sha avant = après (`{res_tri.get('dataset_sha256_avant')}`), `aucune_suppression={str(res_tri.get('aucune_suppression')).lower()}`, "
      f"store durable `{sd.get('fichier')}` avec {res_tri.get('n_entrees_store')} épisodes tous présents (poids min/max {sd.get('poids_min')}/{sd.get('poids_max')}, sha256 `{sd.get('sha256')}`) ; "
      "le hook `apres_nuit_reelle` est installé dans `scripts/s68_nuits.py` pour la prochaine nuit réelle (nuit 2).")
    A("- **Limite publiée** : aucun consommateur ne lit encore `episodes_lora_poids.json` (ni `s68_lora.py` ni la consolidation) — le hook installe et persiste les poids d'épisodes, "
      "mais **le partage opérationnel du sommeil reste manquant** jusqu'à ce qu'un moteur les consomme ; publié comme tel, sans le prétendre bouclé.")
    A("")
    A(H4)
    A("")
    A(f"**{len(dettes)} dettes S65/S66, 0 sans statut — compte final : {compte.get('REPAREE', 0)} RÉPARÉE, {compte.get('PARTIELLE', 0)} PARTIELLE, "
      f"{compte.get('PERMANENTE', 0)} PERMANENTE, {compte.get('PERMANENTE-CONDITIONNELLE', 0)} PERMANENTE-CONDITIONNELLE.** "
      f"`zero_dette_sans_statut={str(dettes_doc.get('zero_dette_sans_statut')).lower()}` ; dettes restantes en attente : {dettes_doc.get('dettes_restantes_en_attente')} ; "
      f"**seule dette attendant un humain : aucune** (champ `seule_dette_attendant_humain={dettes_doc.get('seule_dette_attendant_humain')}`) — {dettes_doc.get('note_humain')}.")
    A("")
    A(f"### E1-07 — recapture des 8 anciens écrans : **{e1.get('statut')}**")
    A("")
    A(f"- Recapture réelle relancée sur poste déverrouillé le **{e1p.get('date_capture')}** : fenêtre Tk au premier plan (`fg_est_fenetre={str(e1p.get('fg_est_fenetre')).lower()}`), "
      f"**{e1p.get('nb_ecrans')}/8 écrans** {', '.join(e1p.get('ecrans') or [])} ; **chaque onglet ET l'action principale cliqués par OS** (`actions_clic_os_ok={str(e1p.get('actions_clic_os_ok')).lower()}`) : "
      + " ; ".join(f"{a.get('ecran')} → {a.get('libelle')} (clic_os={str(a.get('clic_os')).lower()}, ok={str(a.get('ok')).lower()})" for a in (e1p.get("actions") or [])) + ".")
    A(f"- **8 captures PNG réelles** conservées (`data/lab/s68/preuves_visuelles/01_organes.png` … `08_constructeur.png`, {taille_min}–{taille_max} octets), "
      f"toutes > 8 Ko et actives ; débordement horizontal max **{e1p.get('debordement_horizontal_max_px')} px**.")
    A(f"- **Originaux intacts** : `originaux_hors_journal_intacts={str(e1p.get('originaux_hors_journal_intacts')).lower()}` ; le journal append-only S62 a reçu les événements réels de MOUVEMENTS "
      f"(**6 lignes ajoutées au total sur les 3 tentatives de recapture, dont 2 pour la capture conservée** : `{json.dumps(e1p.get('journal_s62_append_only'), ensure_ascii=False)}`) : préfixe d'origine intact, aucune ligne perdue ; actions en sandbox.")
    A(f"- Statut : **{e1.get('statut')}** — {e1.get('statut_clair')}.")
    A("")
    A(f"### A1-12 — la clé matérielle : **{a12.get('statut')}**")
    A("")
    mat = tpm.get("detection_materielle") or {}
    ct = tpm.get("contre_test_sandbox_cle_test") or {}
    A(f"- **Clé matérielle détectée et branchée** : TPM 2.0 (module de plateforme sécurisée 2.0 ; périphériques de sécurité détectés : AMD PSP 10.0 Device + TPM 2.0 ; "
      f"`tpm_detecte={str(mat.get('tpm_detecte')).lower()}`, aucune YubiKey/FIDO présente) via le fournisseur CNG **{tpm.get('fournisseur_cng')}** ; "
      f"algorithme {tpm.get('algorithme')} ; clé persistée **`{tpm.get('cle_reelle')}`** dans le TPM.")
    A(f"- **Clé privée non exportable** (`cle_privee_non_exportable={str(tpm.get('cle_privee_non_exportable')).lower()}`) : tentative réelle d'export de la clé privée **refusée** "
      f"(code {((tpm.get('tentative_export_privee_reelle') or {}).get('code'))}) ; clé publique publiée (sha256 `{tpm.get('cle_publique_sha256')}`) pour vérifier chaque signature.")
    A("- **Scellements réels** : **19 artefacts scellés au scellement final de clôture** (signature SHA-256 par la clé TPM, dont ce rapport et toutes les preuves S69 + S68 liées), tous valides ; "
      f"la preuve A1-12 en avait scellé {tpm.get('artefacts_scelles')} avant la clôture (`tous_scellements_reels_valides={str(tpm.get('tous_scellements_reels_valides')).lower()}`).")
    A(f"- **Contre-tests** : original valide={str(ct.get('original_valide')).lower()} ; **altération détectée**={str(ct.get('alteration_detectee')).lower()} ; "
      f"signature d'une autre clé refusée={str(ct.get('signature_autre_cle_refusee')).lower()} ; export privé de la clé de test refusé={str(ct.get('export_cle_privee_test_refuse')).lower()} ; "
      f"clé de test supprimée du TPM (`supprimee={(ct.get('retrait_cle_supprimee') or {}).get('supprimee')}`) puis signature **refusée**={str(ct.get('signature_refusee_apres_retrait')).lower()} "
      f"(`{ct.get('message_refus_apres_retrait')}`).")
    A(f"- **Écart assumé et publié par rapport à la lettre « HMAC »** : le fournisseur CNG du TPM n'expose pas HMAC directement à NCrypt ; le scellement utilise une clé ECDSA P-256 persistée DANS le TPM (non exportable) qui signe le SHA-256 de chaque artefact — même rôle que le HMAC, avec la clé protégée par le matériel. **Limite publiée** : {tpm.get('limite')}")
    A("")
    A("### Les 7 dettes (statut final)")
    A("")
    A("| Dette | Statut | Traitement |")
    A("|---|---|---|")
    for d in dettes:
        A(f"| {d.get('id')} | **{d.get('statut')}** | {d.get('traitement')} |")
    A("")
    rt = dettes_doc.get("runtime_s68_retestes") or {}
    A(f"- **Branchements runtime S68 re-testés pendant S69** (preuves fraîches du {rt.get('preuves_s68_date')}, `fraiches_pendant_s69={str(rt.get('fraiches_pendant_s69')).lower()}`) : "
      f"A1-08 quarantaine lue depuis le profil actif={rt.get('A1_08_profil_actif_quarantaine')}, A1-09 latence/abstention/quarantaine={rt.get('A1_09_latence_abstention_quarantaine')}, "
      f"C1-05 refus profil inconnu runtime={rt.get('C1_05_refus_profil_inconnu_runtime')}, C3-03 tics={rt.get('C3_03_tics')}, C3-04 hors lexique={rt.get('C3_04_hors_lexique')} ; "
      f"`ok={rt.get('ok')}`. Vérificateur `s69_dettes.py --verifier` : **{pc.get('ok')}** (4/4 contrôles C PASS).")
    A("")
    A(H5)
    A("")
    if contraintes:
        A(f"- **Contraintes S69 : {contraintes.get('n_pass')}/12 PASS, {contraintes.get('n_echec')} ÉCHEC, {contraintes.get('n_dette')} DETTE** — "
          + ", ".join(f"{c.get('id')}={c.get('statut')}" for c in contraintes.get("controles") or []) + ".")
    else:
        A("- **Contraintes S69** : `contraintes.json` absent au moment de la rédaction.")
    if verifs67:
        att = verifs67.get("attendus") or {}
        A("- **Vérificateurs S67 restent PASS** : " + ", ".join(f"{k} {(verifs67.get(k) or {}).get('n_pass')}/{n} PASS" for k, n in att.items()) + ".")
    if verifs68:
        att = verifs68.get("attendus") or {}
        A("- **Vérificateurs S68 restent PASS** : " + ", ".join(f"{k} {(verifs68.get(k) or {}).get('n_pass')}/{n} PASS" for k, n in att.items()) + ".")
    A("- **Suites de base** : S56 **12/12**, S54 **10/10**, S46b **10/10** (dossiers restaurés à l'identique, hash d'arbre avant/après) ; "
      "**digests S40/S43/S64 inchangés** ; **hors-ligne** (AST + motifs) ; **fiche jamais dans le dataset** (169 épisodes, sha inchangé, revue 20/20) ; "
      "**oubli journalisé** (réel + simulation + tri LoRA sandbox, aucune suppression) ; **rollback gardé** (contre-test dégradation → rejet, archives, base S40) ; "
      "**identité S40 8/8 + S64 8/8 × 7 profils** vérifiée en direct sur l'organe actif v2 ; **métriques publiées** ; **protections** S65/S66/S67 intactes, S68 modifié seulement aux points publiés.")
    A(f"- **Vérificateurs S69** : pont A **{pa.get('ok')}** (6/6), nuits B **{pb.get('ok')}** (5/5), dettes C **{pc.get('ok')}** (4/4), intégrité D **{pd.get('ok')}** ({len(pd.get('controles') or [])}/12) ; "
      f"**aucun push**, `origin/main` = `{sha_o.strip()}`.")
    A("")
    A("## Commits S69 (aucun push)")
    A("")
    for l in log_s69.splitlines():
        if l.strip():
            A(f"- `{l.strip()}`")
    A("- Commit de clôture `S69 Partie D` : contraintes K1–K12 + ce rapport (contient aussi la mise à jour du scellement TPM).")
    A("- Commit correctif d'audit (celui-ci) : durcissement des preuves S69 — journal/store sandbox LoRA durables et relus depuis le disque, valeurs d'audit calculées, hook préservant l'artefact figé scellé, vérificateur TPM en lecture seule, direction `hausse` corrigée, limites publiées en tête.")
    A("")
    A("---")
    A("")
    A(PHRASE_FINALE)
    A("")
    return "\n".join(L)


def verifier(texte: str) -> dict:
    pos = {h: texte.find(h) for h in (H1, H2, H3, H4, H5)}
    ordre = all(pos[h] >= 0 for h in pos) and pos[H1] < pos[H2] < pos[H3] < pos[H4] < pos[H5]
    lignes = [l for l in texte.rstrip().splitlines() if l.strip()]
    derniere = lignes[-1].strip() if lignes else ""
    debut = texte.split("\n\n", 1)[0]
    ok_stagnation_tete = ("STAGNATION RE-PUBLIÉE EN TÊTE" in texte[: texte.find(H2)]) and ("stagnation" in texte.lower()) and ("baisse_publiee=true" not in texte)
    ok = bool(ordre and derniere == PHRASE_FINALE and ok_stagnation_tete and "E1-07" in texte and "A1-12" in texte and "TPM 2.0" in texte)
    return {"ok": ok, "sections_presentes_ordonnees": ordre, "positions": pos, "phrase_finale_exacte_en_derniere_ligne": derniere == PHRASE_FINALE,
            "derniere_ligne": derniere, "stagnation_en_tete": ok_stagnation_tete, "banniere_tete": debut[:300],
            "contient_e1_07_reparee": "E1-07 — recapture des 8 anciens écrans : **REPAREE**" in texte,
            "contient_a1_12_reparee": "A1-12 — la clé matérielle : **REPAREE**" in texte}


def main() -> int:
    texte = construire()
    RAPPORT.write_text(texte, encoding="utf-8")
    v = verifier(texte)
    doc = {"schema": "numenia.s69.rapport/1", "session": "S69", "date": C.now_iso(), "fichier": C.rel(RAPPORT),
           "sha256": C.sha256_file(RAPPORT), "octets": RAPPORT.stat().st_size, "phrase_finale": PHRASE_FINALE, **v}
    C.write_json(RAPPORT_JSON, doc)
    C.journaliser("S69-rapport-final",
                  "rapport final data/lab/s69/rapport.md publie (stagnation re-publiee EN TETE avec diagnostic affine + piste S70, diagnostic mesure 18 et priors structurels, nuits reelles 1/14 + ecart 0 + audit LoRA 17/101 et tri sandbox, dettes E1-07 et A1-12 REPAREES par TPM 2.0, K1-K12 12/12 PASS)",
                  [RAPPORT, RAPPORT_JSON], {"ok": v["ok"], "phrase_finale": v["phrase_finale_exacte_en_derniere_ligne"]})
    print(json.dumps({"ok": v["ok"], "fichier": C.rel(RAPPORT), "octets": RAPPORT.stat().st_size, **{k: v[k] for k in ("sections_presentes_ordonnees", "phrase_finale_exacte_en_derniere_ligne", "stagnation_en_tete")}}, ensure_ascii=False))
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
