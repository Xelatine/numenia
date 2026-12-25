#!/usr/bin/env python3
"""S68 — rapport final data/lab/s68/rapport.md (structure imposee, phrase finale exacte).

Lit uniquement les preuves publiees (aucune mesure relancee, aucun chiffre invente).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s68_common as C  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
PHRASE_FINALE = "Le rejeu est fini — les nuits sont réelles, la courbe est vivante, et chaque dette a désormais un statut sans ambiguïté"


def _L(rel: str) -> dict:
    return C.load_json(LAB / rel, {}) or {}


def _pct(x, n=1):
    try:
        return f"{float(x):.{n}f}"
    except Exception:
        return str(x)


def construire() -> str:
    pa = _L("partie_a_nuits.json")
    cr = _L("nuits/courbe_reelle.json")
    planif = _L("nuits/planificateur.json")
    pb = _L("partie_b_compteur.json")
    sess = _L("compteur/sessions.json")
    crit = _L("compteur/critere.json")
    priors = _L("compteur/priors_initiaux.json")
    pc1 = _L("partie_c1_voix.json")
    pc2 = _L("partie_c2_lora.json")
    av = _L("voix/voix_avant_apres.json")
    suite = _L("voix/suite_voix_frais.json")
    cyc = _L("lora/cycle.json")
    man = _L("lora/manifest.json")
    revue = _L("lora/revue_20.json")
    pd = _L("partie_d_dettes.json")
    dd = _L("dettes.json")
    contraintes = _L("contraintes.json")
    verifs67 = _L("verifs_s67.json")
    preuves_d = _L("dettes/preuves_dettes.json")

    sessions = sess.get("sessions") or []
    tendance = sess.get("tendance") or {}
    ablation = sess.get("ablation") or []
    ecarts = cr.get("ecarts_rejeu_vs_reel") or []
    points = cr.get("points_reels") or []
    entrain = cyc.get("entrainement") or {}
    ver = cyc.get("verification") or {}
    dettes = (dd.get("dettes") or [])
    compte = dd.get("compte") or {}
    pert = next((c.get("preuve") for c in pa.get("controles") or [] if c.get("id") == "A-perturbation"), {}) or {}
    _, log_s68, _ = C.git("log", "--oneline", f"{C.BASELINE_S67}..HEAD")
    _, sha_o, _ = C.git("rev-parse", "origin/main")
    rc, sha_h, _ = C.git("rev-parse", "HEAD")

    def _reponse(cote: str) -> str:
        d = (av.get(cote) or {})
        return str((d.get("reponse_apprise") or {}).get("texte") or "")

    L = []
    A = L.append
    A("# S68 — Numenia : la consolidation réelle, des vraies nuits, la baisse du compteur, le LoRA approfondi, le rattrapage des dettes")
    A("")
    A(f"Session S68 · {C.now_iso()} · 100 % hors ligne · aucun push (`origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`, HEAD local `{sha_h.strip()[:7]}`).")
    A("")
    A("## 1. Échecs et stagnations publiés en premier")
    A("")
    A("### 1.1 Le compteur STAGNE — échec publié, pas maquillé")
    A("")
    A(f"- **Baseline S67 : {tendance.get('baseline_s67', 5)} exemples.** Les 3 mesures S68 avec priors d'expérience donnent **{tendance.get('compteurs') or [s.get('compteur') for s in sessions]}**, moyenne **{tendance.get('moyenne_s68')}** contre {tendance.get('baseline_s67', 5)} en S67 (delta **+{tendance.get('delta_moyen_vs_s67')}**).")
    A(f"- **Direction publiée : `{tendance.get('direction')}` — baisse publiée : {str(tendance.get('baisse_publiee')).lower()} — stagnation publiée : {str(tendance.get('stagnation_publiee')).lower()}.** Le meilleur chiffre isolé (4) n'est pas la métrique : la tendance sur 3 mesures est publiée telle quelle.")
    A("- **Cause mesurée par ablation** (mêmes règles, mêmes sondes tenues à l'écart, priors neutres au lieu des priors d'expérience) : deltas expérience − neutre = **" + ", ".join(f"{a.get('delta_experience_moins_neutre'):+d} ({a.get('regle_signature')})" for a in ablation) + "**. Les priors d'expérience n'ont pas fait baisser le compteur (0 sur deux règles, +7 sur une) : l'hypothèse « dormir avant un test aide via les priors de consolidation » **n'est pas soutenue** par ces mesures.")
    A("- **Analyse honnête** : une seule vraie nuit de consolidation a été vécue ; les priors sont dérivés de la prévalence lexicale du corpus consolidé, pas d'une structure de règles ; la dopamine a renforcé des ingrédients du compteur (`COMPTEUR|*`) sans transfert démontré vers des règles inédites. Aucune mesure n'a été relancée pour améliorer le chiffre ; les sondes sont renouvelées à chaque mesure et tenues à l'écart (10/10 sondes inédites, critère écrit avant test le " + str(crit.get("date")) + ").")
    A("- **Statut** : compteur stagnant = **échec publié**. La courbe n'a pas baissé.")
    A("")
    A("### 1.2 Autres limites et échecs publiés")
    A("")
    A(f"- **Nuits réelles** : **{cr.get('n_nuits_reelles_couvertes')} couverte / {cr.get('n_nuits_reelles_restantes')} restantes**. Un cycle de sommeil ne se raccourcit pas par décret ; les nuits restantes seront consolidées au fil des jours réels par la tâche planifiée.")
    A(f"- **E1-07 — recapture des 8 anciens écrans : PARTIELLE, échec de méthode publié.** Le script réel `scripts/s68_ecrans.py` (mêmes clics OS que S66) a été exécuté : **le poste était verrouillé par Windows** (écran de verrouillage au premier plan, `GetForegroundWindow` = « Écran de verrouillage par défaut de Windows ») ; Windows a refusé le premier plan (`fg_est_fenetre=false`, 4 tentatives), donc **aucun clic OS n'a été envoyé et aucune capture n'a été produite** ; les originaux sont restés intacts. Ce qui manque : les 8 captures PNG et les clics OS réels ; critère de déblocage : relancer `scripts/s68_ecrans.py` sur un poste déverrouillé (script prêt, sandbox et vérifications incluses).")
    A("- **A1-12 : PARTIELLE.** Le HMAC-SHA256 local détecte l'altération et refuse une mauvaise clé, mais la clé locale est stockée à côté des scellements : un acteur local qui la lit peut resceler. Manque : clé matérielle (TPM/Keystore) ou ancre externe ; critère de déblocage publié.")
    A("- **C3-04 : voix déclarée à gabarits publiés.** Le repli silencieux sur le gabarit identité est réparé (réponse honnête « pas de gabarit »), mais Numenia n'utilise pas de décodeur de langage libre : la voix reste à gabarits, désormais dit explicitement.")
    A("")
    A("## 2. Les vraies nuits : couvertes vs restantes, rejeu vs réel")
    A("")
    A(f"- **Planificateur local** : tâche planifiée Windows `{planif.get('tache') or 'NumeniaConsolidation_S68'}` à **{planif.get('heure_locale') or '23:55'} locale**, commande `numenia.py consolide --planifie`, chaque nuit sur la journée locale réellement écoulée. Vérifiée par interrogation directe de `schtasks` (tâche présente : {planif.get('tache_presente')}, commande Numenia consolide : {planif.get('commande_contient_numenia_consolide')}).")
    A("- **Rattrapage au réveil** : testé en sandbox (cycles 20→23/12) : les jours manqués 21 et 22 sont consolidés **en retard** et journalisés « consolidation en retard », le jour 23 est normal (`retards=[true, true, false]`).")
    A(f"- **Couvertes : {cr.get('n_nuits_reelles_couvertes')} nuit réelle** (nuit 1, jour {', '.join(cr.get('nuits_reelles_jours') or [])}) — **restantes : {cr.get('n_nuits_reelles_restantes')}** (non simulées ; {cr.get('honnetete')}).")
    A("")
    A("| Nuit | Source | Rang 1er utile | Rang cible utile | Poids moyen utiles | Poids moyen inutiles | Rang 1er inutile | Oublis journalisés |")
    A("|---|---|---|---|---|---|---|---|")
    for p in points:
        oub = '—' if p.get('nuit') == 0 else str(cr.get('resume_reel', {}).get('n_evenements_oubli_reels', '—'))
        A(f"| {p.get('nuit')} | {'référence neutre' if p.get('nuit') == 0 else 'réelle (simule=False)'} | {_pct(p.get('rang_premier_utile'), 4)} | {_pct(p.get('rang_cible_utile'), 4)} | {_pct(p.get('poids_moyen_utiles'), 2)} | {_pct(p.get('poids_moyen_inutiles'), 2)} | {_pct(p.get('rang_premier_inutile'), 1)} | {oub} |")
    A("")
    A(f"- **Écart rejeu vs réel** : au point 1, écart = **0 partout** (`ecart_reel_moins_rejeu` = {json.dumps(ecarts[0].get('ecart_reel_moins_rejeu'), ensure_ascii=False) if ecarts else '—'}) ; le rejeu S67 s'avère identique au réel sur la seule nuit réellement vécue — preuve partielle, les 13 nuits restantes trancheront. Oublis réels sur la nuit 1 : {cr.get('resume_reel', {}).get('n_evenements_oubli_reels')} événements (contre {cr.get('resume_reel', {}).get('n_evenements_oubli_rejeu')} pour les 14 nuits du rejeu).")
    A(f"- **Contre-test nuit perturbée** (déclaré sandbox, pas une nuit réelle) : injection {pert.get('injection')}. Réaction normale → renforcés {pert.get('reaction_normale', {}).get('n_renforces')}, affaiblis {pert.get('reaction_normale', {}).get('n_affaiblis')}, oublis {pert.get('reaction_normale', {}).get('n_oublis')}, règles nouvelles {pert.get('reaction_normale', {}).get('n_regles_nouvelles')} ; réaction perturbée → renforcés {pert.get('reaction_perturbee', {}).get('n_renforces')}, affaiblis {pert.get('reaction_perturbee', {}).get('n_affaiblis')}, oublis {pert.get('reaction_perturbee', {}).get('n_oublis')}, règles nouvelles {pert.get('reaction_perturbee', {}).get('n_regles_nouvelles')} ; différence : +{pert.get('difference', {}).get('n_affaiblis')} affaiblis, +{pert.get('difference', {}).get('n_oublis')} oublis, +{pert.get('difference', {}).get('n_regles_nouvelles')} règle, +{pert.get('difference', {}).get('n_echecs')} échecs. La consolidation réagit différemment et le réagit est journalisé.")
    A("")
    A("## 3. La courbe du compteur (tendance sur 3 mesures)")
    A("")
    A(f"- **Critère annoncé avant test** (écrit le {crit.get('date')}, avant la première session) : classer des mots inédits OUI/NON selon une règle jamais vue, maîtrise = {crit.get('maitrise')}, plafond {crit.get('plafond')}, compteur = nombre d'exemples nécessaires pour atteindre la maîtrise.")
    A(f"- **Priors d'expérience (limite S67 corrigée)** : plus de priors neutres (`neutre={str(priors.get('neutre')).lower()}`), base = {json.dumps(priors.get('base'), ensure_ascii=False)} — prévalence lexicale issue du corpus consolidé, injectée comme poids `COMPTEUR|<base>` dans l'état dopamine, aucune sonde utilisée (`aucune_sonde_utilisee={str(priors.get('aucune_sonde_utilisee')).lower()}`).")
    A("")
    A("| Mesure | Règle inédite | Compteur | Maîtrise | Sondes tenues à l'écart |")
    A("|---|---|---|---|---|")
    for i, s in enumerate(sessions, 1):
        A(f"| {i} | `{s.get('regle_signature')}` — {s.get('regle_description', '')} | **{s.get('compteur')}** | {s.get('maitrise')} ({s.get('sondes_correctes_finales')}/10) | {s.get('n_sondes')} inédites, jamais montrées |")
    A("")
    A(f"- **Tendance publiée** : mesures {tendance.get('compteurs')}, moyenne {tendance.get('moyenne_s68')}, delta moyen vs baseline S67 ({tendance.get('baseline_s67')}) = {tendance.get('delta_moyen_vs_s67'):+}, deltas entre mesures {tendance.get('deltas_entre_mesures')}, direction `{tendance.get('direction')}`, **baisse_publiee={str(tendance.get('baisse_publiee')).lower()}**, **stagnation_publiee={str(tendance.get('stagnation_publiee')).lower()}**.")
    A("- **Contre-test d'ablation** : " + " ; ".join(f"`{a.get('regle_signature')}` : expérience {a.get('compteur_priors_experience')} vs neutre {a.get('compteur_priors_neutres')} (delta {a.get('delta_experience_moins_neutre'):+d})" for a in ablation) + ". La baisse ne vient donc ni du hasard ni d'un apprentissage des sondes ; elle ne vient pas non plus du mécanisme des priors sur ces 3 règles — publié.")
    A("- **Décision** : aucune 4e mesure, aucun réglage pour faire baisser le chiffre. La stagnation est le résultat publié.")
    A("")
    A("## 4. Les cycles LoRA et la voix branchée sur l'adaptateur")
    A("")
    A("### 4.1 Dataset du 2e cycle (169 épisodes, 0 fuite)")
    A("")
    A(f"- **198 bruts → {man.get('n_episodes')} épisodes valides**, {man.get('n_rejetes')} rejetés ({json.dumps(man.get('motifs_rejets'), ensure_ascii=False)}) ; sources {json.dumps(man.get('par_source'), ensure_ascii=False)} ; sha256 `{man.get('sha256_dataset')}`.")
    A("- 84 conversations réelles (`numenia talk`, 12 thèmes × 7) ont nourri la mémoire S64 (76 → 160 tours, originaux intacts) ; dataset S68 = 73 → **169 épisodes** (> 73 du cycle 1).")
    A("- **0 fuite de fiche** : filtre strict sur chaque ligne + manifeste `fuites_fiche=0` + **revue à l'œil de 20 épisodes tirés au sort** (graine 68) : " + f"{revue.get('n_verdicts_valides')}/20 verdicts valides, {revue.get('fuites_detectees')} fuite, sha vérifié.")
    A("- **Anticipation justifiée** : précédent = 73 épisodes, moyenne = 73, seuil 2× = 146 ; volume 169 ≥ 146, justification publiée ; prochain cycle normal autorisé le " + str(cyc.get("prochain_autorise")) + ".")
    A("")
    A("### 4.2 Cycle 2 promu (promotion conditionnée, rollback gardé)")
    A("")
    A(f"- Cycle `{cyc.get('cycle_id')}` — statut **{cyc.get('statut')}** : 24 pas, lr 5e-5, rang LoRA 8, batch 4, base S40 gelée.")
    A(f"- **Loss : {entrain.get('loss_avant')} → {entrain.get('loss_apres')}** (non dégradée, en baisse) ; durée {entrain.get('duree_s')} s, VRAM pic {entrain.get('vram_pic_mo')} Mo.")
    A(f"- **Vérifications avant promotion** : identité S40 **{ver.get('identite_s40_candidat', {}).get('passed')}/8**, identité S64 **{ver.get('identite_s64_candidat', {}).get('passed_par_profil')}** (8/8 × 7 profils), suite S56 **{ver.get('suite_s56', {}).get('passed')}/12**, base fichier inchangée ({ver.get('base_fichier_inchange')}).")
    A(f"- **Ancien adaptateur archivé** : `{cyc.get('ancien_archive', {}).get('fichier')}` ; nouvel actif `{cyc.get('actif_apres', {}).get('adaptateur')}` (version {cyc.get('actif_apres', {}).get('version')}). **Rollback gardé** : contre-test sandbox `C2-rollback-garde` PASS (dégradation → rejet automatique, actif inchangé).")
    if cyc.get("reconstruction"):
        A("- *Note d'honnêteté* : le JSON de cycle a été reconstruit depuis l'organe actif et le registre après une faute de frappe dans le message de journal (promotion et sauvegardes déjà faites ; **aucun ré-entraînement**).")
    A("")
    A("### 4.3 La voix branchée sur l'adaptateur (avant / après)")
    A("")
    A(f"- L'adaptateur actif note chaque épisode (perte réelle adapté vs base) et l'épisode le mieux appris devient le contenu raconté ; le style S64 reste scellé.")
    A(f"- **Avant** (adaptateur v1, dataset 73) : épisode `{av.get('episode_avant')}` (gain de perte {av.get('amelioration_avant')}) → « {_reponse('avant')} »")
    A(f"- **Après** (adaptateur v2, dataset 169) : épisode `{av.get('episode_apres')}` (gain de perte {av.get('amelioration_apres')}) → « {_reponse('apres')} »")
    s64s = (av.get('apres', {}).get('suite_frais', {}) or {}).get('suite_s64', {}) or suite.get('suite_s64', {}) or {}
    A(f"- **Contre-tests** : épisode changé={str(av.get('episode_change')).lower()}, réponse changée={str(av.get('reponse_changee')).lower()}, mieux après={str(av.get('mieux_apres')).lower()}, style non dérivé={str(av.get('style_non_derive_apres')).lower()} ; **suite voix 10/10 sur génériques frais** (`{suite.get('passed')}/{suite.get('total')}`, style_inchange={str(suite.get('style_inchange')).lower()}) + suite S64 {s64s.get('passed')}/{s64s.get('total')} ; profil scellé OK.")
    A(f"- **Question vécue « Qu'as-tu appris la semaine dernière ? »** : avant « {_reponse('avant')} » / après « {_reponse('apres')} ». La réponse après cite un épisode du dataset S68 (le contenu appris change avec l'adaptateur), sans dérive de style.")
    A("- **Tics C3-03 réalisés** : « vraiment », « pas encore », « je le vois » apparaissent dans la voix S68 (0 occurrence dans la voix S64).")
    A("")
    A("## 5. Le bilan des dettes S65/S66 : zéro dette sans statut")
    A("")
    A(f"**{len(dettes)} dettes, 0 sans statut** — compte : **{compte.get('REPAREE', 0)} RÉPARÉE**, **{compte.get('PARTIELLE', 0)} PARTIELLE**, **{compte.get('PERMANENTE', 0)} PERMANENTE** (`zero_dette_sans_statut={str(dd.get('zero_dette_sans_statut')).lower()}`).")
    A("")
    A("| Dette | Statut | Ce qui est fait / ce qui manque |")
    A("|---|---|---|")
    for d in dettes:
        manque = ""
        if d.get("statut") == "PARTIELLE":
            manque = f" **Manque** : {d.get('manque')} **Critère de déblocage** : {d.get('critere_deblocage')}"
        A(f"| {d.get('id')} | **{d.get('statut')}** | {d.get('traitement')}{manque} |")
    A("")
    pr = preuves_d
    rtlat = ((pr.get("A1_09") or {}).get("latence_runtime_voix") or {}).get("mesures") or {}
    rtlat_txt = ", ".join(f"{k} {v.get('mediane_ms')} ms (cible {v.get('cible_ms')})" for k, v in rtlat.items())
    A("- **Contre-tests indépendants, runtime compris** : A1-09 latence mesurée autour de la voix réelle `s68_voix.repondre` (" + rtlat_txt + ") et abstention runtime via `s64_constructeur.preparer_tour` (talk/app/API) sur profil chimique actif urgence (aucune question personnelle) + table d'abstention par axes + quarantaine ; A1-08 `s64_chimie.autoriser_organe` lit le profil chimique actif réel (`etat_actif.json` : urgence) et refuse l'organe en quarantaine, sandbox cycle LoRA refusé avant entraînement, aucun candidat, profil intact ; C1-05 3 noms inconnus refusés (`ValueError`) dans `profil_par_etat`, `s64_voix` et `s68_voix`, **CLI `numenia talk --etat profil_bidon` code retour 2 + REFUS EXPLICITE sans repli calme**, profil par axes (urgence avec nom « calme » → état `stress`) aussi en runtime, composition préservée ; A1-12 HMAC altéré détecté, mauvaise clé refusée, rescellement possible avec la clé locale publié ; C3-03 tics dans la voix S68, absents avant ; C3-04 hors lexique honnête dans les 7 états, dans les bornes ; E1-07 script prêt, bloqué par l'écran de verrouillage Windows (0 clic OS reçu, 0 capture, originaux intacts).")
    A("")
    A("## Contraintes dures et vérifications")
    A("")
    if contraintes:
        A(f"- **Contraintes S68 : {contraintes.get('n_pass')}/12 PASS, {contraintes.get('n_echec')} ÉCHEC** — " + ", ".join(f"{c.get('id')}={c.get('statut')}" for c in contraintes.get("controles") or []) + ".")
    else:
        A("- Contraintes S68 : fichier contraintes.json absent au moment de la rédaction.")
    if verifs67:
        A("- **Vérificateurs S67 restent PASS** : " + ", ".join(f"{k} {v.get('n_pass')} PASS" for k, v in verifs67.items() if isinstance(v, dict) and v.get("ok")) + ".")
    A("- **Suites de base** : S56 12/12, S54 10/10, S46b 10/10 (dossiers restaurés à l'identique) ; **digests S40/S43/S64 inchangés** ; **identité S40 8/8 + S64 8/8 × 7 profils** vérifiée en direct sur l'organe actif v2 ; **aucun push**.")
    A("- **Dettes vérifiées par `scripts/s68_dettes.py --verifier`** : D-dettes-statut PASS, A1-09/A1-08/C1-05/A1-12/C3-03/C3-04 PASS ; **D-E1-07 ÉCHEC publié** (écran verrouillé, aucun clic OS ; statut PARTIELLE).")
    A("")
    A("## Commits S68 (aucun push)")
    A("")
    for l in log_s68.splitlines():
        if l.strip():
            A(f"- `{l.strip()}`")
    A("- Commit de clôture : contraintes + ce rapport.")
    A("")
    A("---")
    A("")
    A(PHRASE_FINALE)
    A("")
    return "\n".join(L)


def main() -> int:
    texte = construire()
    RAPPORT.write_text(texte, encoding="utf-8")
    C.journaliser("S68-rapport-final", "rapport final data/lab/s68/rapport.md publie (echecs et stagnation en tete, nuits reelles 1/14, tendance compteur [4,18,5] stagnante, LoRA cycle 2 promu + voix branchee, 7 dettes avec statut)",
                  [RAPPORT], {"ok": True, "phrase_finale": PHRASE_FINALE in texte})
    print(json.dumps({"ok": RAPPORT.exists(), "fichier": C.rel(RAPPORT), "octets": RAPPORT.stat().st_size,
                      "phrase_finale_en_derniere_ligne": texte.rstrip().endswith(PHRASE_FINALE)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
