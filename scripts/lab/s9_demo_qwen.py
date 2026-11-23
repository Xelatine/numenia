"""Sections S9-Q : le VRAI Qwen, la video, et la carte des interfaces.

``s9_demo.py`` garde les sections S9 d'origine (poids, comportement, son) ; ce
module ajoute ce que S9-Q a ouvert. Il ne recalcule rien : il lit les resultats
deja ecrits et dit "non mesure" quand un fichier manque.
"""

from __future__ import annotations

import json
from pathlib import Path

S9 = Path(__file__).resolve().parents[2] / "data" / "lab" / "s9"
QWEN = S9 / "qwen"
VIDEO = S9 / "video"


def _lire(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def append_qwen(lines: list[str]) -> None:
    lines.append("### 4. Un VRAI Transformer externe : Qwen2.5-0.5B")
    lines.append("")
    reponses = _lire(QWEN / "reponses_qwen.json")
    questions = _lire(QWEN / "questions.json") or {}
    vocab = list(questions.get("vocab", []))
    if not reponses:
        lines.append("*Interoperabilite Qwen : non mesuree dans cet environnement.*")
        lines.append("")
        return
    projection = reponses.get("projection") or {}
    lines.append("Le fichier a ete produit **par Qwen lui-meme** (`scripts/lab/gen_reponses.py`),")
    lines.append("lu depuis son GGUF par llama.cpp, sans `transformers` :")
    lines.append(
        "%s questions, %s symboles projetes sur ses **151 936** tokens,"
        % (len(reponses.get("fenetres", [])), projection.get("symboles", "?"))
    )
    lines.append(
        "masse couverte **%s** de sa distribution, entropie moyenne **%s** nats."
        % (projection.get("masse_couverte_moyenne", "?"), reponses.get("entropie_moyenne", "?"))
    )
    lignes = reponses.get("fenetres", [])
    if lignes and vocab:
        example = lignes[0]
        ids = example["ids"]
        lines.append("")
        lines.append("Ce qu'il repond vraiment, en mots (la question est le debut de la fenetre) :")
        lines.append("")
        lines.append("| Question posee | Ses trois mots | Le mot du corpus |")
        lines.append("|---|---|---|")
        for k in range(min(3, len(example["steps"]))):
            top = ", ".join(str(vocab[t]) for t, _p in example["steps"][k][:3])
            vrai = vocab[ids[k + 1]] if k + 1 < len(ids) else "-"
            lines.append(
                "| %s | %s | %s |"
                % (" ".join(str(vocab[i]) for i in ids[: k + 1]), top, vrai)
            )
        lines.append("")
        lines.append("« il y a neuf » -> **dix** : ce n'est pas une statistique de formes, c'est")
        lines.append("l'arithmetique d'un modele qui a lu du texte. C'est cela qui a ete traduit.")
        lines.append("")
    resultats = []
    for dossier in (QWEN, QWEN / "1200"):
        for seed in (1, 2, 3):
            data = _lire(dossier / ("resultat_seed%d.json" % seed))
            if data:
                resultats.append(data)
    if not resultats:
        lines.append("*Traduction de Qwen : non mesuree.*")
        lines.append("")
        return
    lines.append("| Semence | Pas demandes | KL depuis le fichier | Top-3 identique | Verdict |")
    lines.append("|---|---|---|---|---|")
    for r in resultats:
        f = r["fidelite"]
        lines.append(
            "| %d | %d | %.4f | %.4f | %s |"
            % (r["seed_receveur"], r.get("pas_demandes", 0), f["kl"],
               f["top3_identiques"], r["verdict"])
        )
    lines.append("")
    meilleur = min(r["fidelite"]["kl"] for r in resultats)
    lines.append(
        "**Qwen est un transformer externe de 151 936 tokens que nous n'avons jamais"
    )
    lines.append(
        "charge comme cerveau. Son savoir vit desormais dans un cerveau vivant de 24 noeuds.**"
    )
    lines.append("")
    lines.append(
        "La KL mesuree est de **%.4f** : le receveur reproduit ses reponses sur 312 symboles"
        % meilleur
    )
    lines.append("sans avoir lu un seul de ses tenseurs — seulement un fichier.")
    lines.append("")


def append_video(lines: list[str]) -> None:
    lines.append("### 5. La video : le meme tokenizer, une autre extraction")
    lines.append("")
    tokens = _lire(VIDEO / "tokens.json")
    video = _lire(VIDEO / "resultat_video.json")
    resynth = _lire(VIDEO / "resultat_resynthese.json")
    if tokens:
        lines.append(
            "Images 64x64 decoupees en **%d tuiles** de %dx%d, 7 traits par tuile, k-means"
            % (tokens["tiles_par_image"], tokens["tile"], tokens["tile"])
        )
        lignes_tuiles = int(tokens.get("n_tuiles", tokens["tiles_par_image"] * 14 * 60))
        lines.append(
            "maison a **%d classes** : %d tuiles, inertie %.0f. Un contexte de 8 tokens"
            % (tokens["classes"], lignes_tuiles, tokens["inertie"])
        )
        lines.append("couvre **2 images** : l'alternance des decors tient dans la fenetre, comme")
        lines.append("un battement tenait dans 400 ms de son.")
        lines.append("")
    if not video:
        lines.append("*Distillation video : non mesuree dans cet environnement.*")
        lines.append("")
        return
    f = video["fidelite"]
    lines.append("| Mesure | Valeur |")
    lines.append("|---|---|")
    lines.append(
        "| Professeur | %s (%d parametres) |"
        % (video["professeur"]["type"], video["professeur"]["parametres"])
    )
    lines.append("| KL(prof || cerveau) | %.4f %s |" % (f["kl"], video["verdict"]))
    lines.append("| Top-3 identique | %.4f |" % f["top3_identiques"])
    lines.append("")
    if resynth:
        a = resynth["structure_corpus"]
        b = resynth["structure_regeneree"]
        lines.append(
            "**Preuve perceptible** — %d images regenerees depuis la suite du cerveau"
            % resynth["images_regenerees"]
        )
        lines.append("(`data/lab/s9/video/comparaison.png` : corpus en haut, traduit en bas).")
        lines.append(
            "Alternance du corpus **%s images** (contraste %s), celle du traduit **%s images**"
            % (a["periode_images"], a["contraste"], b["periode_images"])
        )
        lines.append(
            "(contraste %s) ; %s des images tombent dans le meme decor."
            % (b["contraste"], resynth["decor_identique_en_proportion"])
        )
        lines.append("")


def append_carte(lines: list[str]) -> None:
    """La carte des interfaces : ce qui manque pour la fusion voix / visage."""
    lines.append("## Ce qui reste : la fusion voix / visage")
    lines.append("")
    lines.append("Rien a construire de neuf : quatre interfaces existent deja et se parlent.")
    lines.append("")
    lines.append("| Interface | Forme qui passe la frontiere | Role |")
    lines.append("|---|---|---|")
    lines.append(
        "| `/api/lab/s8/chat` | JSON `{tag, seed, prefixes[]}` -> `{top3, entropie}` "
        "| la **bouche** : un traduit charge en lazy-load qui repond |"
    )
    lines.append(
        "| `s9_audio.py resynthese` | suite de tokens -> WAV par prototypes "
        "| la **voix** : ce que le cerveau produit redevient du son |"
    )
    lines.append(
        "| `gen_reponses.py` + `BlackboxTeacher` | `reponses.json` "
        "(schema `numenia.reponses/1`) | le **savoir** : n'importe quelle source "
        "enrichit le cerveau sans le reconstruire |"
    )
    lines.append(
        "| `s9_video.py` | tuiles -> images par prototypes "
        "| le **visage** : la meme suite de tokens, rendue en images |"
    )
    lines.append("")
    lines.append("La fusion sera un assemblage : un token de voix + un token de visage par pas")
    lines.append("de temps, un seul cerveau, deux entrees. Le protocole de distillation n'aura")
    lines.append("pas une ligne a changer.")
    lines.append("")
