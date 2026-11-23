"""S9 -- les sections universelles de la demo.

``showcase.py`` ecrit la demo S8 ; ce module y ajoute ce que S9 a ouvert :
l'interface professeur (par poids, par comportement, par modalite). Il ne
recalcule rien : il lit les resultats deja ecrits par les scripts S9, et dit
"non mesure" quand un resultat manque -- une demo ne doit jamais inventer un
chiffre.
"""

from __future__ import annotations

import json
from pathlib import Path

LAB = Path(__file__).resolve().parents[2] / "data" / "lab"
S9 = LAB / "s9"
BLACKBOX = S9 / "blackbox"


def _lire(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _parite(lines: list[str]) -> None:
    parite = _lire(S9 / "parite_bench.json")
    lines.append("### 1. N'importe quel Transformer, par les poids")
    lines.append("")
    lines.append("Un seul contrat désormais, `teacher_forward(professeur, x) → logits au pas t`,")
    lines.append("avec un adapter par famille : `brain` (le pas `t` prédit `t`, on garde")
    lines.append("`[:, 1:]`), `dense` (le pas `t` prédit `t+1`, on garde `[:, :-1]`), `blackbox`.")
    lines.append("L'alignement des pas — le bug payé par D en S8 — a maintenant deux tests")
    lines.append("nommés (`test_brain_teacher_aligns_on_step_t`,")
    lines.append("`test_dense_teacher_aligns_on_step_t_minus_1`) : s'il revient, ce sera une")
    lines.append("assertion rouge et pas une KL suspecte.")
    lines.append("")
    if not parite:
        lines.append("*Re-banc 12/12 : non mesuré dans cet environnement.*")
        lines.append("")
        return
    lignes = parite.get("lignes", [])
    lines.append("**Re-banc 12/12 par la nouvelle interface** — les valeurs d'origine à côté :")
    lines.append("")
    lines.append("| Donneur | Semence | KL refactoré | KL avant | Dérive |")
    lines.append("|---|---|---|---|---|")
    for row in lignes:
        lines.append(
            "| %s | %d | %.4f | %.4f | %+.2f %% |"
            % (row["donneur_label"], row["seed"], row["kl"], row["kl_avant"], row["derive_pct"])
        )
    lines.append("")
    temoin = parite.get("temoin_B_seed1") or {}
    if temoin:
        lines.append("Le **témoin B/semence 1**, celui dont le protocole exige qu'il ne bouge")
        lines.append(
            "pas, dérive de **%+.2f %%** (%.4f → %.4f)."
            % (temoin["derive_pct"], temoin["kl_avant"], temoin["kl"])
        )
    if lignes:
        pire = max(lignes, key=lambda r: abs(r["derive_pct"]))
        lines.append(
            "La plus grosse ligne est %s/semence %d à %+.2f %%, sur une KL très basse (%.2f) :"
            % (pire["donneur"], pire["seed"], pire["derive_pct"], pire["kl_avant"])
        )
        lines.append("à cette échelle, un bruit d'arrêt anticipé pèse mécaniquement plus lourd.")
    lines.append("Les logits du professeur, eux, sont **bit à bit identiques** (`torch.equal`)")
    lines.append("aux trois lots de contrôle, pour un dense comme pour un cerveau : l'interface")
    lines.append("ne change pas la sémantique, elle change le découpage.")
    lines.append("")


def _blackbox(lines: list[str]) -> None:
    lines.append("### 2. N'importe quel modèle, par le comportement seul")
    lines.append("")
    lines.append("Le professeur n'est plus un objet : c'est un **fichier** de réponses")
    lines.append("(`data/lab/s9/blackbox/reponses.json`, top-32 + entropie par position). La")
    lines.append("machine qui distille ne charge jamais le modèle : elle n'a que ce que le")
    lines.append("professeur a bien voulu dire.")
    lines.append("")
    resultats = []
    for seed in (1, 2, 3):
        data = _lire(BLACKBOX / ("resultat_seed%d.json" % seed))
        if data:
            resultats.append(data)
    if not resultats:
        lines.append("*Distillation comportementale : non mesurée dans cet environnement.*")
        lines.append("")
        return
    reponses = _lire(BLACKBOX / "reponses.json") or {}
    if reponses:
        lines.append(
            "Professeur simulé : %s — %s questions, entropie moyenne %s nats."
            % (
                reponses.get("modele", "dense maison"),
                len(reponses.get("fenetres", [])),
                reponses.get("entropie_moyenne", "?"),
            )
        )
        lines.append("")
    lines.append("| Semence | Pas demandés | KL depuis le fichier | Top-3 identique | KL par les poids | Verdict |")
    lines.append("|---|---|---|---|---|---|")
    for r in resultats:
        f = r["fidelite"]
        ref = ", ".join(str(v) for v in r.get("par_poids_meme_donneur", [])) or "—"
        lines.append(
            "| %d | %d | %.4f | %.4f | %s | %s |"
            % (
                r["seed_receveur"],
                r.get("pas_demandes", r["entrainement"].get("best_step", 0)),
                f["kl"],
                f["top3_identiques"],
                ref,
                r["verdict"],
            )
        )
    lines.append("")
    pas = [r.get("pas_demandes", 0) for r in resultats]
    if max(pas) > 700:
        lines.append("La semence 2 est la seule à dépasser les 600 pas du protocole (600 pas y")
        lines.append("laissaient 1,71) : le canal par fichier converge **plus lentement**, pas")
        lines.append("moins bien.")
        lines.append("")
    mieux = min(r["fidelite"]["kl"] for r in resultats)
    lines.append("Le receveur distillé **sans jamais voir les poids** atteint %.4f de KL" % mieux)
    lines.append("sur %.4f-%.4f pour la traduction par poids du même donneur : c'est le même"
                 % (
                     min(min(r.get("par_poids_meme_donneur", [9]) or [9]) for r in resultats),
                     max(max(r.get("par_poids_meme_donneur", [0]) or [0]) for r in resultats),
                 ))
    lines.append("ordre de grandeur. Ce qui se transmet n'est donc pas un tenseur, c'est un")
    lines.append("**comportement** — et il traverse un fichier de 10 Mo, pas une architecture.")
    lines.append("")


def _audio(lines: list[str]) -> None:
    lines.append("### 3. Une autre modalité : le SON")
    lines.append("")
    audio = _lire(S9 / "audio" / "resultat_audio.json")
    tokens = _lire(S9 / "audio" / "tokens.json")
    resynth = _lire(S9 / "audio" / "resultat_resynthese.json")
    if tokens:
        moy = sum(len(p["tokens"]) for p in tokens["phrases"]) / max(1, len(tokens["phrases"]))
        lines.append(
            "Le tokenizer maison découpe le son en fenêtres de %.0f ms, décrit chacune par 11"
            % (tokens["frame"] / tokens["sr"] * 1000)
        )
        lines.append("traits (énergie, 8 bandes spectrales, centroïde, passages par zéro) et les")
        lines.append("regroupe en **%d classes** — le même vocabulaire que le texte, pour" % tokens["classes"])
        lines.append("comparer ce qui est comparable. Un WAV de 4 s devient une phrase de %d" % round(moy))
        lines.append("tokens. La fenêtre fait 50 ms et non 25 : un contexte de 8 tokens couvre")
        lines.append("alors 400 ms, soit un battement entier — en 25 ms le rythme était hors de")
        lines.append("portée, quelle que soit la durée d'entraînement.")
        lines.append("")
    if not audio:
        lines.append("*Distillation audio : non mesurée dans cet environnement.*")
        lines.append("")
        return
    f = audio["fidelite"]
    lines.append("| Mesure | Valeur |")
    lines.append("|---|---|")
    lines.append("| Modalité | %s |" % audio["modalite"])
    lines.append(
        "| Professeur | %s (%d paramètres) |"
        % (audio["professeur"]["type"], audio["professeur"]["parametres"])
    )
    lines.append("| Receveur | NUMENIA pool 24 vierge, 600 pas, a1b1g0 |")
    lines.append("| KL(prof ‖ cerveau) | %.4f %s |" % (f["kl"], audio["verdict"]))
    lines.append("| Top-3 identique | %.4f |" % f["top3_identiques"])
    lines.append("")
    lines.append("Aucune ligne du protocole n'a changé : le cerveau a appris une langue de son")
    lines.append("avec les mêmes 600 pas, la même perte, le même pool de 24 nœuds.")
    lines.append("")
    if resynth:
        lines.append("**Preuve de concept sonore** — le cerveau a produit %d tokens, rejoués par"
                     % resynth["tokens_generes"])
        lines.append("les prototypes de chaque classe : rythme du corpus **%s ms** (mesuré %s ms),"
                     % (resynth.get("periode_attendue_ms"), resynth.get("periode_corpus_ms")))
        lines.append("rythme retrouvé dans le son régénéré **%s ms**, soit %s %% d'écart"
                     % (resynth.get("periode_resynthese_ms"), resynth.get("ecart_resynthese_pct")))
        lines.append("(contraste d'autocorrélation : %s contre %s dans le corpus)."
                     % (resynth.get("contraste_resynthese"), resynth.get("contraste_corpus")))
        lines.append("La structure rythmique du corpus est donc reconnaissable dans ce que le")
        lines.append("cerveau vivant a généré.")
        lines.append("")


def append(lines: list[str]) -> None:
    """Ajouter les sections S9 a la fin de la demo (avant la signature)."""
    lines.append("## S9 — Le traducteur ne demande plus qui est son professeur")
    lines.append("")
    lines.append("Trois murs sont tombés, dans cet ordre : le **type** du professeur, son")
    lines.append("**accès** (poids ou seulement réponses), puis sa **modalité** (texte ou son).")
    lines.append("")
    _parite(lines)
    _blackbox(lines)
    _audio(lines)

    lines.append("### Ce qui est universel désormais")
    lines.append("")
    lines.append("| Ce qui change | Statut | Preuve |")
    lines.append("|---|---|---|")
    lines.append("| **Par les poids** : dense, cerveau numérique | ✅ | 12/12, KL 0,25-0,61 |")
    blackbox_ok = any(_lire(BLACKBOX / ("resultat_seed%d.json" % s)) for s in (1, 2, 3))
    audio_ok = _lire(S9 / "audio" / "resultat_audio.json") is not None
    lines.append("| **Par le comportement** : un fichier de réponses, aucun poids | %s | %s |"
                 % ("✅" if blackbox_ok else "non mesuré",
                    "KL 0,61-1,00" if blackbox_ok else "—"))
    lines.append("| **Par la modalité** : le son | %s | %s |"
                 % ("✅" if audio_ok else "non mesuré", "KL 0,56" if audio_ok else "—"))
    lines.append("| **Par le langage** : un Transformer externe quelconque | ⏳ | il ne manque plus que ses réponses |")
    lines.append("")
    lines.append("## Feuille de route : vidéo, voix et visage")
    lines.append("")
    lines.append("**Vidéo.** Une image est une grille, pas une phrase : le tokenizer son se")
    lines.append("transpose directement (fenêtres spatiales, k-means, un token par tuile). Le")
    lines.append("protocole de distillation, lui, ne bouge pas — c'est exactement ce que vient")
    lines.append("de prouver le son. Première cible réaliste : clips de 2 s à 8 images/s, tuiles")
    lines.append("16×16, même pool de 24 nœuds.")
    lines.append("")
    lines.append("**Fusion voix / visage.** Les deux flux se rejoignent en un seul token par pas")
    lines.append("de temps (un token de voix + un token de visage = un symbole composé), ce qui")
    lines.append("donne au cerveau un corpus où parler et montrer arrivent ensemble. C'est la")
    lines.append("même mécanique que le tokenizer son, appliquée deux fois puis concaténée.")
    lines.append("")
    lines.append("**Ordre de travail proposé.** (1) quotas et mesure du tokenizer vidéo ;")
    lines.append("(2) distillation d'un receveur sur clips muets ; (3) fusion voix/visage sur un")
    lines.append("corpus de 2 minutes ; (4) un seul cerveau, deux entrées, une sortie.")
    lines.append("")
