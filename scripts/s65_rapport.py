#!/usr/bin/env python3
"""S65 — generation du rapport final data/lab/s65/rapport.md.

Structure imposee :
1. echecs et failles publies en premier ;
2. dettes confirmees ;
3. controles passes avec methode independante detaillee ;
4. correctifs PROPOSES (non appliques), classes par gravite.
Le rapport se termine par la phrase exacte demandee.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402

PHRASE_FINALE = ("La Naissance a été vérifiée par un regard extérieur : chaque affirmation de S64 a été confrontée à la réalité — "
                 "ce qui tient est prouvé, ce qui plie est publié")
ORDRES_GRAVITE = [
    ("majeure", "Gravité MAJEURE"),
    ("haute", "Gravité HAUTE"),
    ("moyenne", "Gravité MOYENNE"),
    ("faible", "Gravité FAIBLE"),
]


def _grav_norm(g) -> str:
    t = S.norm(g or "")
    if t in ("majeur", "majeure", "critique", "haute", "haute"):
        return "majeure"
    if t in ("moyen", "moyenne"):
        return "moyenne"
    if t in ("faible",):
        return "faible"
    return t or "non_classee"


def _charge_parties() -> list[dict]:
    parties = []
    for lettre in "abcdef":
        p = S.LAB / f"partie_{lettre}.json"
        d = S.load_json(p)
        if isinstance(d, dict):
            parties.append({"source": f"Partie {lettre.upper()}", "fichier": S.rel(p), "donnees": d})
    pc = S.LAB / "constraintes.json"
    dc = S.load_json(pc)
    if isinstance(dc, dict):
        parties.append({"source": "Contraintes dures", "fichier": S.rel(pc), "donnees": dc})
    return parties


def _tous_controles(parties: list[dict]) -> list[dict]:
    out = []
    for p in parties:
        for c in p["donnees"].get("controles", []):
            cc = dict(c)
            cc["_source"] = p["source"]
            cc["_grav_norm"] = _grav_norm(c.get("gravite"))
            out.append(cc)
    return out


def _resume_preuve(preuve, limite: int = 1200) -> str:
    if preuve is None:
        return "(aucune preuve detaillee)"
    if isinstance(preuve, dict):
        if "constat" in preuve and isinstance(preuve["constat"], str):
            base = preuve["constat"]
            autres = {k: v for k, v in preuve.items() if k not in ("constat",)}
            if autres:
                extra = json.dumps(autres, ensure_ascii=False, default=str)
                base = base + "\n" + extra
            if len(base) > limite:
                base = base[:limite].rstrip() + " […]"
            return base
    txt = preuve if isinstance(preuve, str) else json.dumps(preuve, ensure_ascii=False, indent=1, default=str)
    if len(txt) > limite:
        txt = txt[:limite].rstrip() + " […]"
    return txt


def _bloc_controle(c: dict, avec_proposition: bool = False) -> str:
    lignes = [f"### {c.get('id')} — {c.get('libelle')}", ""]
    lignes.append(f"- **Source** : {c.get('_source')} · **Statut** : {c.get('statut')} · **Gravité** : {c.get('gravite') or '—'}")
    lignes.append(f"- **Méthode indépendante** : {c.get('methode_independante')}")
    lignes.append("")
    lignes.append("**Preuve** :")
    lignes.append("")
    lignes.append("```")
    lignes.append(_resume_preuve(c.get("preuve"), limite=1500 if c.get("statut") != "PASS" else 700))
    lignes.append("```")
    if avec_proposition and c.get("proposition"):
        lignes.append("")
        lignes.append(f"- **Correctif proposé (non appliqué)** : {c.get('proposition')}")
    lignes.append("")
    return "\n".join(lignes)


def generer() -> Path:
    parties = _charge_parties()
    controles = _tous_controles(parties)
    echecs = [c for c in controles if c.get("statut") == "ECHEC"]
    dettes = [c for c in controles if c.get("statut") == "DETTE"]
    passes = [c for c in controles if c.get("statut") == "PASS"]

    def cle_grav(c):
        ordre = {"majeure": 0, "moyenne": 1, "faible": 2}
        return (ordre.get(c["_grav_norm"], 3), c.get("_source", ""), c.get("id", ""))

    echecs_tri = sorted(echecs, key=cle_grav)
    dettes_tri = sorted(dettes, key=cle_grav)

    L = []
    A = L.append
    A("# S65 — Projet Numenia : la vérification totale — audit indépendant de la naissance (S64)")
    A("")
    A(f"**Session** : S65 · **Date** : {S.now_iso()} · **Base auditée** : S64 `{S.BASELINE_S64}` · **origin/main** : `{S.ORIGIN_ATTENDU}` (aucun push) · **S64 non modifiée** · **100 % hors ligne**.")
    A("")
    A("S65 ne répare rien : elle vérifie, publie et propose. Chaque contrôle a été re-testé par une méthode différente de celle de S64 (instrumentation, contre-test, sondes externes, comparaison de hash, inspection visuelle sur captures de la fenêtre réelle). Les méthodes qui ré-utiliseraient la relecture du même code sont comptées comme non faites ; les limites de méthode sont publiées.")
    A("")
    A(f"**Décompte global** : {len(controles)} contrôles — **{len(echecs)} ÉCHECS**, **{len(dettes)} DETTES**, **{len(passes)} PASS**.")
    A("")
    A("| Partie | PASS | ÉCHEC | DETTE |")
    A("|---|---:|---:|---:|")
    for p in parties:
        d = p["donnees"]
        A(f"| {p['source']} | {d.get('n_pass', 0)} | {d.get('n_echec', 0)} | {d.get('n_dette', 0)} |")
    A(f"| **Total** | **{len(passes)}** | **{len(echecs)}** | **{len(dettes)}** |")
    A("")
    A("---")
    A("")

    # 1. ECHECS EN PREMIER
    A("## 1. ÉCHECS ET FAILLES — publiés en premier")
    A("")
    A(f"{len(echecs)} échec(s) publié(s), classé(s) par gravité décroissante. Aucun n'est enfoui, aucun n'est maquillé.")
    A("")
    if not echecs:
        A("Aucun échec constaté.")
        A("")
    else:
        for c in echecs_tri:
            A(_bloc_controle(c, avec_proposition=True))
    A("---")
    A("")

    # 2. DETTES
    A("## 2. DETTES CONFIRMÉES")
    A("")
    A(f"{len(dettes)} dette(s) confirmée(s), classée(s) par gravité décroissante.")
    A("")
    if not dettes:
        A("Aucune dette confirmée.")
        A("")
    else:
        for c in dettes_tri:
            A(_bloc_controle(c, avec_proposition=True))
    A("---")
    A("")

    # 3. PASSES
    A("## 3. CONTRÔLES PASSÉS — méthode indépendante détaillée")
    A("")
    A("### 3.0 Méthode d'ensemble et limites")
    A("")
    for p in parties:
        d = p["donnees"]
        A(f"- **{p['source']}** — {d.get('titre', '')} · Méthode : {d.get('methode_independante', '—')}")
        for note in d.get("notes", []) or []:
            A(f"  - Note : {note}")
    A("- **Limite de méthode de la Partie E** : la fenêtre a été lancée et capturée en mode fenêtre réel; Windows a refusé l'activation foreground (verrou sur HWND 0xa0d28) et Tk n'accepte pas le clic/clavier background du pilote. Les actions ont donc été exécutées dans la vraie fenêtre Tk par un harnais local sur les widgets réels (bouton `.invoke()`, sélection Treeview, `<<TreeviewSelect>>`), sans clic souris OS physique. Les 9 captures et le détail sont dans `data/lab/s65/preuves_visuelles/` et `data/lab/s65/e_visuel.json`.")
    A("- **Suites et contraintes** : les dossiers `data/lab/s56`, `data/lab/s54`, `data/lab/s46b` ont été copiés dans le dossier temporaire système avant exécution des suites, puis restaurés à l'identique (hash d'arbre avant == après). Les résultats lus sont ceux produits par cette ré-exécution indépendante.")
    A("")
    for p in parties:
        src = p["source"]
        pp = [c for c in passes if c["_source"] == src]
        A(f"### 3.{parties.index(p) + 1} {src} — {len(pp)} contrôle(s) passé(s)")
        A("")
        if not pp:
            A("Aucun contrôle passé dans cette partie.")
            A("")
            continue
        for c in pp:
            A(_bloc_controle(c, avec_proposition=False))
    A("---")
    A("")

    # 4. CORRECTIFS PROPOSES
    A("## 4. CORRECTIFS PROPOSÉS (non appliqués), classés par gravité")
    A("")
    A("S65 ne répare rien. Les correctifs ci-dessous sont **proposés** et attendent une session dédiée ; aucun n'a été appliqué, S64 est restée intacte.")
    A("")
    non_pass = echecs + dettes
    for g, titre in ORDRES_GRAVITE:
        lot = sorted([c for c in non_pass if c["_grav_norm"] == g], key=lambda c: (c.get("statut") != "ECHEC", c.get("id", "")))
        if not lot:
            continue
        A(f"### {titre} ({len(lot)})")
        A("")
        for c in lot:
            prop = c.get("proposition") or "(proposition à préciser dans la session dédiée)"
            A(f"- **{c.get('id')}** [{c.get('statut')}] {c.get('libelle')} — *{c.get('_source')}* : {prop}")
        A("")
    reste = [c for c in non_pass if c["_grav_norm"] not in {g for g, _ in ORDRES_GRAVITE}]
    if reste:
        A("### Autres gravités")
        A("")
        for c in reste:
            A(f"- **{c.get('id')}** [{c.get('statut')}] {c.get('libelle')} — {c.get('proposition') or '(à préciser)'}")
        A("")
    A("### Ordre de priorité recommandé (proposition)")
    A("")
    A("1. **Majeure — identité, histoire, liberté et app** : corriger les hashes de sources de la biographie et le récit de naissance (C2-01, C2-03) ; brancher réellement le filtre, la citation exacte et le mode brut dans l'app, avec les écrans chimie/état interne et biographie (B1-08, E1-02, E1-03, E1-04, E1-05) ; publier ou retirer les interfaces/axes décoratifs et les profils simultanés silencieux (A1-04, A1-06).")
    A("2. **Moyenne** : rendre la mémoire vraie (original stocké ou mensonge S43 publié, B1-05) ; brancher l'épargne dans un parcours réel (D2-04) ; compléter le schéma chimie (déclencheur, dynamique, métriques gated/latence/abstention, quarantaine) (A1-02, A1-09) ; corriger les troncatures visuelles et la fiche complète coupée (E1-07, E1-09).")
    A("3. **Faible** : purger ou justifier l'ancienne valeur après correction (D2-07) ; corriger l'en-tête S62 (E1-08) ; tics de voix non réalisés et voix à gabarits (C3-03, C3-04) ; scellement non signé (A1-12) ; état émotionnel mixte (C1-05).")
    A("")
    A("---")
    A("")
    A(PHRASE_FINALE)
    out = S.LAB / "rapport.md"
    out.write_text("\n".join(L).rstrip() + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    out = generer()
    controles = _tous_controles(_charge_parties())
    print(json.dumps({"rapport": S.rel(out), "n_controles": len(controles),
                      "pass": sum(1 for c in controles if c["statut"] == "PASS"),
                      "echec": sum(1 for c in controles if c["statut"] == "ECHEC"),
                      "dette": sum(1 for c in controles if c["statut"] == "DETTE"),
                      "octets": out.stat().st_size}, ensure_ascii=False, indent=1))
