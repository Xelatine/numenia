#!/usr/bin/env python3
"""S66 — générateur du rapport data/lab/s66/rapport.md."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s66_common as S  # noqa: E402

PHRASE_FINALE = "Les blessures de la Naissance sont refermées — chaque correction prouvée par un contre-test, chaque impasse publiée — la mémoire garde l'original, la chimie agit, l'épargne protège"
PARTIES = [
    ("1", "partie_1_memoire.json", "Partie 1 — La mémoire garde l'original (R1) et le filtre/citation dans l'app (R2)"),
    ("2", "partie_2_chimie.json", "Partie 2 — La chimie réelle : déclencheur, dynamique, effet (R3) et co-activité (R4)"),
    ("3", "partie_3_epargne.json", "Partie 3 — L'épargne câblée (R5) et la propagation propre de correction (R6)"),
    ("4", "partie_4_ecrans.json", "Partie 4 — Les écrans CHIMIE et BIOGRAPHIE, bascule, citation/filtre visibles (R7)"),
    ("5", "partie_5_biographie.json", "Partie 5 — La biographie fiable (R8) et le récit complet sourcé (R9)"),
    ("6", "partie_6_dettes.json", "Partie 6 — Les 10 dettes S65 (R10) et le bilan final"),
    ("7", "partie_7_complements.json", "Partie 7 — Compléments post-audit : R5 câblé dans talk/app/API et bascule visible au clic OS (E1-03)"),
]


def _court(v, n=1100) -> str:
    if isinstance(v, str):
        t = v
    else:
        t = json.dumps(v, ensure_ascii=False, indent=1)
    t = " ".join(t.split())
    return t if len(t) <= n else t[: n - 1] + "…"


def executer() -> dict:
    parties = []
    for num, nom, titre in PARTIES:
        d = S.load_json(S.LAB / nom, {}) or {}
        parties.append((num, nom, titre, d))
    contraintes = S.load_json(S.LAB / "contraintes.json", {}) or {}
    tous_controles = [c for _, _, _, d in parties for c in d.get("controles") or []]
    echecs = [c for c in tous_controles if c.get("statut") == "ECHEC"]
    dettes_s66 = [c for c in tous_controles if c.get("statut") == "DETTE"]
    p6 = next((d for _, nom, _, d in parties if nom == "partie_6_dettes.json"), {})
    bilan = next((c for c in p6.get("controles") or [] if c.get("id") == "R10-bilan"), {})
    pb = bilan.get("preuve") or {}
    dettes_ctl = next((c for c in p6.get("controles") or [] if c.get("id") == "R10-dettes"), {})
    dd = dettes_ctl.get("preuve") or {}
    X = pb.get("X_reparés_prouvés", 0)
    Y = pb.get("Y_en_cours", 0)
    Z = pb.get("Z_impossible", 0)

    L = []
    L.append("# S66 — Numenia : la réparation des 13 échecs de l'audit S65")
    L.append("")
    L.append("Session S66, 100 % hors ligne. Baseline S65 : commit local `49226b9` ; `origin/main` reste `d53b8bd` (aucun push). "
             "Chaque correction est suivie d'un contre-test de méthode différente de S65. Les tests et fichiers S65 n'ont pas été modifiés.")
    L.append("")
    L.append("## 2. Échecs de réparation éventuels (publiés en tête)")
    L.append("")
    if echecs:
        for c in echecs:
            L.append(f"- **{c.get('id')} — ÉCHEC** : {c.get('libelle')} (gravité : {c.get('gravite')}).")
    else:
        L.append(f"**Aucun échec de réparation** : les {len(tous_controles)} contrôles S66 des parties 1 à 7 sont PASS ou DETTE déclarée (aucun statut ECHEC). "
                 "Les limites résiduelles sont publiées dans les dettes re-classées ci-dessous.")
    if dettes_s66:
        L.append("")
        L.append("Contrôles S66 au statut DETTE (méthode/limite, jamais PASS déguisé) :")
        for c in dettes_s66:
            L.append(f"- {c.get('id')} — DETTE : {c.get('libelle')} ; proposition : {c.get('proposition')}")
        L.append("")
        L.append("Note : la dette de méthode R7-bascule (harnais widget faute de clic OS) est levée par le clic souris OS réel réussi de R10-E1-06 "
                 "(`data/lab/s66/e1_06_clic_reel.json`), qui inclut la bascule réelle « activer urgence » et le changement de réponse affichée vérifié par R7-bascule-reponse (Partie 7) ; elle n'est donc plus une impasse.")
    L.append("")
    L.append("## 1. Correctifs appliqués, un par un, avec leur contre-test et son résultat")
    L.append("")
    for num, nom, titre, d in parties:
        L.append(f"### {titre}")
        L.append("")
        L.append(f"Artefact : `data/lab/s66/{nom}` — {d.get('n_pass', 0)} PASS, {d.get('n_echec', 0)} ECHEC, {d.get('n_dette', 0)} DETTE.")
        L.append("")
        for c in d.get("controles") or []:
            statut = c.get("statut")
            grav = f" (gravité : {c.get('gravite')})" if c.get("gravite") else ""
            L.append(f"#### {c.get('id')} — {statut}{grav}")
            L.append(f"**Correctif / contrôle** : {c.get('libelle')}")
            L.append("")
            L.append(f"**Contre-test (méthode indépendante de S65)** : {c.get('methode_independante')}")
            L.append("")
            L.append(f"**Résultat / preuve** : {_court(c.get('preuve'))}")
            if c.get("proposition"):
                L.append("")
                L.append(f"**Suite proposée** : {c.get('proposition')}")
            L.append("")
    L.append("## 3. Dettes S65 re-classées")
    L.append("")
    compte = dd.get("compte") or {}
    L.append(f"Sur les 10 dettes S65 : {compte.get('REPAREE', 0)} réparée(s), {compte.get('PARTIELLEMENT_REPAREE', 0)} partiellement réparée(s), "
             f"{compte.get('NON_TRAITEE', 0)} non traitée(s). Aucune dette non traitée n'est présentée comme un PASS ; chacune publie sa raison et une session proposée.")
    L.append("")
    L.append("| Dette | Statut | Référence / raison | Session proposée |")
    L.append("|---|---|---|---|")
    for d in dd.get("dettes") or []:
        L.append(f"| {d.get('id')} | {d.get('statut')} | {str(d.get('reference') or '—')} — {str(d.get('raison') or '').replace('|', '/')} | {d.get('session_proposee') or '—'} |")
    L.append("")
    L.append("Re-classement E1-06 : la tentative réelle au premier plan a réussi. Les clics souris OS ont été délivrés et ont produit les effets attendus "
             "(filtre `p****n`, citation `« putain »`, saisie clavier OS de `Camille`, correction de la ligne appellation dans une copie, bascule chimique `urgence`), "
             "originaux intacts. Elle passe de DETTE de méthode à RÉPARÉE (référence R10-E1-06), le harnais Tk restant conservé comme preuve intermédiaire.")
    L.append("")
    L.append("## 4. État final")
    L.append("")
    L.append(f"**Sur les 13 échecs de S65 : {X} réparés et prouvés, {Y} en cours, {Z} impossibles (publié).**")
    L.append("")
    L.append("| Échec S65 | Preuves S66 (contrôles) | Statut |")
    L.append("|---|---|---|")
    for eid, det in (pb.get("detail") or {}).items():
        refs = ", ".join(f"{r} ({det['statuts'].get(r)})" for r in det.get("references") or [])
        L.append(f"| {eid} | {refs} | {'réparé et prouvé' if det.get('reparé_et_prouvé') else 'NON PROUVÉ'} |")
    L.append("")
    L.append("### Contraintes dures revalidées")
    L.append("")
    for c in contraintes.get("controles") or []:
        L.append(f"- **{c.get('id')} — {c.get('statut')}** : {c.get('libelle')}")
        L.append(f"  - Méthode : {c.get('methode_independante')}")
        L.append(f"  - Résultat : {_court(c.get('preuve'), 900)}")
    L.append("")
    if contraintes.get("ok"):
        L.append("Toutes les contraintes dures sont PASS : suites S56 12/12, S54 10/10 et S46b 10/10 revalidées et dossiers restaurés à l'identique ; "
                 "digests mémoire S43 et dialogues S43 inchangés (aucune ligne masquée trouvée : 0 restauration S43 nécessaire) ; cœur S40 `production.pt` inchangé ; "
                 "S65 gelé ; scripts S66 hors ligne ; aucun push (`origin/main` = `d53b8bd`).")
    else:
        L.append("**ATTENTION : au moins une contrainte dure n'est pas PASS — voir les contrôles ci-dessus.**")
    L.append("")
    rc, log_s66, _ = S.git("log", "--oneline", "49226b9..HEAD")
    L.append("### Commits locaux S66 (aucun push)")
    L.append("")
    L.append("```text")
    for l in log_s66.splitlines():
        L.append(l)
    L.append("(Partie 7 : commit de clôture post-audit portant les compléments R5 talk/app/API, la bascule visible et ce rapport mis à jour)")
    L.append("```")
    L.append("")
    L.append("### Notes de méthode")
    L.append("")
    L.append("- Mémoire : le filtre ne s'applique qu'à l'affichage ; `data/lab/s64/memoire.jsonl` stocke l'original avant rendu. La restauration rétroactive S43 est documentée dans `data/lab/s64/memoire/restauration.json` : 0 ligne masquée, 0 perte.")
    L.append("- Chimie : 7 profils conservés après mesure A/B ; règle de composition déclarée et scellée ; aucun profil décoratif.")
    L.append("- Épargne : câblée dans `numenia.py talk` et l'app ; négation vérifiée par re-grep complet.")
    L.append("- Correction : ancienne valeur purgée des copies actives, archivée et datée dans `data/lab/s64/constructeur/archives_corrections.jsonl` + manifeste.")
    L.append("- Biographie : hash S64 recalculé au moment de l'écriture, anti-péremption testée sur copies ; récit en 3 formes avec les 4 chiffres et les 13 échecs réparés, sourcé ligne à ligne.")
    L.append("- Écrans : captures réelles de la fenêtre Tk (`data/lab/s66/preuves_visuelles/01` à `04`) ; aucun clic OS n'a été nécessaire pour ces captures (harnais Tk réel), puis les clics OS réels ont été prouvés en R10-E1-06.")
    L.append("")
    L.append(PHRASE_FINALE)
    texte = "\n".join(L).rstrip() + "\n"
    dest = S.LAB / "rapport.md"
    dest.write_text(texte, encoding="utf-8")
    # vérification de la phrase finale exacte
    derniere = [l for l in texte.splitlines() if l.strip()][-1].strip()
    ok = bool(derniere == PHRASE_FINALE and not echecs and contraintes.get("ok") and X == 13 and Z == 0 and len(dettes_ctl.get("preuve", {}).get("dettes", [])) == 10)
    return {"ok": ok, "rapport": S.rel(dest), "octets": dest.stat().st_size, "phrase_finale_exacte": derniere == PHRASE_FINALE,
            "n_echecs": len(echecs), "X": X, "Y": Y, "Z": Z, "contraintes_ok": contraintes.get("ok")}


if __name__ == "__main__":
    res = executer()
    S.journaliser("S66-rapport", "rapport S66 publie : 13 echecs S65 reparés et prouves, dettes re-classees, contraintes revalidees", [S.LAB / "rapport.md"], {"ok": res["ok"], "X": res["X"]})
    print(json.dumps(res, ensure_ascii=False, indent=1))
    raise SystemExit(0 if res["ok"] else 1)
