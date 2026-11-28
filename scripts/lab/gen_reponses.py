#!/usr/bin/env python3
"""gen_reponses.py -- generateur PORTABLE de reponses de professeur (S9-Q).

Ce script est la **frontiere entre les deux mondes**. Il ne connait ni NUMENIA, ni
le cerveau, ni le protocole de distillation : il pose des questions a un modele et
ecrit ce que ce modele repond. La machine qui distille n'a ensuite besoin que du
fichier produit -- ni du modele, ni de son framework, ni de ses poids.

Deux sous-commandes, et un seul schema documente (le CONTRAT, plus bas) :

    python gen_reponses.py questions --corpus corpus.txt --vocab vocab.json \\
        --train 600 --val 100 --out questions.json

    python gen_reponses.py generate --questions questions.json \\
        --backend qwen --gguf modele.gguf --out reponses.json

    python gen_reponses.py generate --questions questions.json \\
        --backend dense --donor B.pt --out reponses_simulees.json

Dependances : la bibliotheque standard et numpy. Le backend ``qwen`` demande
``llama-cpp-python`` sur la machine qui interroge le modele (ici il est deja
installe ; ailleurs : ``pip install llama-cpp-python`` -- c'est le SEUL paquet
que ce script suppose, et il ne tourne jamais sur la machine du traducteur).
Le backend ``dense`` lit un petit modele maison (torch) pour les tests locaux.

---------------------------------------------------------------------------
LE CONTRAT -- schema ``numenia.questions/1``
---------------------------------------------------------------------------
{
  "schema": "numenia.questions/1",
  "vocab":  ["<pad>", "<unk>", "?", ...],      # les V symboles du corpus
  "seq_len": 8,
  "source":  "data/lab/corpus_toy.txt",
  "fenetres": [
    {"ids": [12, 5, 7, 300, 9, 41, 2, 88],     # seq_len entiers dans [0, V)
     "texte": "il y a neuf porte .",           # memes mots, pour l'humain
     "split": "train"}                          # "train" ou "val"
  ]
}

---------------------------------------------------------------------------
LE CONTRAT -- schema ``numenia.reponses/1``
---------------------------------------------------------------------------
{
  "schema": "numenia.reponses/1",
  "modele": "Qwen2.5-0.5B-Instruct Q8_0",
  "role":   "professeur boite noire",
  "canal":  "fichier de reponses : top-k + entropie, aucun poids",
  "vocab": 312, "seq_len": 8, "k": 32,
  "projection": {...},           # comment les logits du modele ont ete ramenes
                                 # sur les V symboles (voir plus bas)
  "fenetres_train": 600, "fenetres_val": 100,
  "entropie_moyenne": 2.31,
  "fenetres": [
    {"ids": [12, 5, 7, 300, 9, 41, 2, 88],
     "split": "train",
     # steps[i] = distribution du symbole i+1 sachant 0..i  (seq_len-1 pas)
     "steps": [ [[symbole, probabilite_brute] x 32], ... ],
     "entropie": [2.1, ...],       # sur la distribution projetee (par pas)
     "masse_couverte": [0.62, ...]} # part de la probabilite du modele qui
                                    # tombait sur les V symboles (par pas)
  ]
}

Regles du schema, apprises a la duree en S9 : ``steps`` porte des probabilites
**brutes** et ``k = 32``. Un top-8 renormalise effacait la moitie de la masse et
faisait mentir le fichier (KL 4,11 mesure contre 0,15). Le traducteur complete ce
qui manque avec un plancher uniforme, il ne renormalise jamais en douce.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

SCHEMA_QUESTIONS = "numenia.questions/1"
SCHEMA_REPONSES = "numenia.reponses/1"
SEQ_LEN = 8
TOP_K = 32
N_TRAIN = 600
N_VAL = 100


# ---------------------------------------------------------------------------
# 1. Le corpus -> des questions
# ---------------------------------------------------------------------------
def ecrire_questions(args) -> None:
    """Decouper un corpus de mots en fenetres contigues, sans recouvrement."""
    vocab = json.loads(Path(args.vocab).read_text(encoding="utf-8"))["vocab"]
    stoi = {word: i for i, word in enumerate(vocab)}
    lines = [
        line.strip()
        for line in Path(args.corpus).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    stream: list[int] = []
    for line in lines:
        stream.extend(stoi.get(word, 1) for word in line.split())
    seq_len = int(args.seq_len)
    cut = max(seq_len + 1, int(len(stream) * (1.0 - float(args.val_fraction))))
    train, val = stream[:cut], stream[cut - seq_len - 1 :]

    def fenetres(source, count):
        out = []
        for start in range(0, max(0, len(source) - seq_len), seq_len):
            if len(out) >= count:
                break
            ids = source[start : start + seq_len]
            out.append(
                {
                    "ids": [int(i) for i in ids],
                    "texte": " ".join(vocab[int(i)] for i in ids),
                    "split": "train" if source is train else "val",
                }
            )
        return out

    payload = {
        "schema": SCHEMA_QUESTIONS,
        "vocab": list(vocab),
        "seq_len": seq_len,
        "source": str(args.corpus),
        "fenetres": fenetres(train, int(args.train)) + fenetres(val, int(args.val)),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    n_train = sum(1 for f in payload["fenetres"] if f["split"] == "train")
    print(
        "[questions] %d fenetres (%d train, %d val), vocabulaire %d -> %s"
        % (len(payload["fenetres"]), n_train, len(payload["fenetres"]) - n_train,
           len(vocab), out)
    )


# ---------------------------------------------------------------------------
# 2. La projection des logits du modele sur les V symboles
# ---------------------------------------------------------------------------
class Projection:
    """Un symbole du corpus = le premier sous-mot que le modele lui donne.

    Un mot du corpus peut s'ecrire en plusieurs sous-mots chez un modele
    exterieur (``porte.`` -> ``porte`` + ``.``). On retient comme adresse du
    symbole le **premier** sous-mot, avec et sans espace initial : c'est la
    position ou le modele choisit ce mot-la, pas la suite de sa graphie.

    Ce que cela coute est mesure et ecrit dans le fichier (``masse_couverte``) :
    la part de la probabilite du modele qui tombait sur les V symboles, pas sur
    le reste de son vocabulaire (ponctuation, espaces, mots hors corpus).
    """

    def __init__(self, vocab: list[str], tokenize) -> None:
        self.vocab = list(vocab)
        self.tokenize = tokenize
        self.adresses: list[list[int]] = []
        self.exemples: dict[str, list[int]] = {}
        # Un sous-mot peut etre revendique par plusieurs symboles -- le cas
        # courant est la paire "ami" / "ami.", dont le PREMIER sous-mot est le
        # meme (" ami") : la difference n'apparait qu'au token suivant.
        # Premiere tentative : donner le token au premier arrive. Mesure : 125
        # symboles sur 312 restaient sans adresse, donc declares impossibles par
        # le professeur, alors que le corpus les emploie (KL 2,27). On partage
        # donc la masse du token entre ses proprietaires : la partition reste
        # exacte (somme <= 1), plus aucun symbole n'est muet.
        claims: dict[int, list[int]] = {}
        for index, word in enumerate(self.vocab):
            for variant in (" " + word, word):
                piece = self.tokenize(variant)
                if piece:
                    owners = claims.setdefault(int(piece[0]), [])
                    if index not in owners:
                        owners.append(index)
        for index, word in enumerate(self.vocab):
            ids: list[int] = []
            for variant in (" " + word, word):
                piece = self.tokenize(variant)
                if piece and int(piece[0]) not in ids:
                    ids.append(int(piece[0]))
            self.adresses.append(ids)
            self.exemples[word] = ids
        self.mappes = sum(1 for ids in self.adresses if ids)
        flat_ids, flat_owner, flat_weight = [], [], []
        for index, ids in enumerate(self.adresses):
            for token_id in ids:
                flat_ids.append(token_id)
                flat_owner.append(index)
                flat_weight.append(1.0 / max(1, len(claims.get(token_id, [index]))))
        self.flat_ids = np.asarray(flat_ids, dtype=np.int64)
        self.flat_owner = np.asarray(flat_owner, dtype=np.int64)
        self.flat_weight = np.asarray(flat_weight, dtype=np.float64)
        self.unique_ids = np.unique(self.flat_ids)

    def projeter(self, logits: np.ndarray) -> tuple[np.ndarray, float]:
        """Logits du modele -> (distribution sur les V symboles, masse couverte)."""
        row = np.asarray(logits, dtype=np.float64)
        row = row - row.max()
        np.exp(row, out=row)
        row /= row.sum()
        picked = row[self.flat_ids] * self.flat_weight
        probs = np.bincount(self.flat_owner, weights=picked, minlength=len(self.vocab))
        # Masse reellement couverte : sur les tokens DISTINCTS (un token partage
        # ne compte qu'une fois), sinon la somme depassait 1 (mesure 1,37).
        coverage = float(row[self.unique_ids].sum())
        if coverage <= 0.0:  # aucun sous-mot lu : le modele ne dit rien d'utile ici
            probs = np.full(len(self.vocab), 1.0 / len(self.vocab))
        # Les probabilites sont ecrites BRUTES : la part de masse hors vocabulaire
        # (71 % pour Qwen) reste visible, et l'adapter la repartit uniformement
        # sur les symboles hors top-k, comme le prevoit le fichier S9. Diviser par
        # la couverture ici durcissait la distribution d'un facteur 3,4 et
        # faisait echouer la traduction (KL 2,15 mesuree, contre 0,81 en brut).
        return probs, coverage

    def describe(self, coverages: list[float]) -> dict:
        return {
            "methode": "premier sous-mot de chaque symbole (avec puis sans espace "
                       "initial) ; un sous-mot partage entre plusieurs symboles "
                       "distribue sa masse a parts egales ; probabilites BRUTES "
                       "restreintes aux V symboles (la masse hors vocabulaire est "
                       "conservee et chiffree)",
            "symboles": len(self.vocab),
            "symboles_mappes": self.mappes,
            "masse_couverte_moyenne": round(float(np.mean(coverages or [0.0])), 4),
            "masse_couverte_min": round(float(np.min(coverages or [0.0])), 4),
            "exemples": {
                word: self.exemples[word]
                for word in list(self.vocab)[:8]
            },
        }


def top_k_steps(probs: np.ndarray) -> list[list[list[float]]]:
    """Les TOP_K premiers (symbole, probabilite BRUTE), tries par probabilite."""
    order = np.argsort(-probs)[:TOP_K]
    return [[int(i), round(float(probs[i]), 6)] for i in order]


def entropie(probs: np.ndarray) -> float:
    """Entropie de la distribution RESTREINTE, ramenee a 1 pour la mesure seule.

    La lecture garde ses probabilites brutes ; l'entropie, elle, doit decrire la
    forme du choix "quel mot du corpus ?" -- donc sur la restriction renormalisee,
    et la masse couverte est ecrite a cote, jamais cachee dedans.
    """
    p = np.asarray(probs, dtype=np.float64)
    total = float(p.sum())
    if total <= 0.0:
        return 0.0
    p = p / total
    p = p[p > 0.0]
    return round(float(-(p * np.log(p)).sum()), 4)


# ---------------------------------------------------------------------------
# 3. Les backends
# ---------------------------------------------------------------------------
class QwenBackend:
    """Un VRAI modele, charge par llama.cpp : logits sur tout son vocabulaire."""

    nom = "qwen"

    def __init__(self, gguf: str, threads: int = 4, ctx: int = 128) -> None:
        from llama_cpp import Llama  # import paresseux : seule machine a l'avoir

        self.llm = Llama(
            model_path=str(gguf),
            n_ctx=int(ctx),
            n_threads=int(threads),
            logits_all=True,
            verbose=False,
        )
        self.vocab_size = int(self.llm.n_vocab())
        self.ctx = int(ctx)
        self.name = Path(gguf).name

    def tokenize(self, text: str) -> list[int]:
        return list(self.llm.tokenize(text.encode("utf-8"), add_bos=False, special=False))

    def distributions(self, texte: str, seq_len: int) -> list[np.ndarray]:
        """Une ligne de logits par pas : la distribution du symbole i+1 sachant 0..i."""
        tokens = self.llm.tokenize(texte.encode("utf-8"), add_bos=True, special=False)
        if len(tokens) >= self.ctx:
            tokens = tokens[: self.ctx - 1]
        self.llm.reset()
        self.llm.eval(tokens)
        scores = self.llm.scores[: len(tokens)]
        # Frontiere de chaque prefixe : le dernier token du prefixe predit le
        # premier token du mot suivant.
        # Frontiere de chaque prefixe : le BOS occupe l'indice 0, les mots se
        # suivent, donc le dernier token du mot k est a l'indice
        # (1 + somme des longueurs des mots 0..k) - 1. C'est cette ligne de
        # logits qui predit le mot suivant.
        mots = texte.split()
        rows = []
        cumul = 1
        for k in range(min(seq_len - 1, len(mots) - 1)):
            cumul += max(1, len(self.tokenize(" " + mots[k])))
            cut = min(cumul - 1, len(tokens) - 1)
            rows.append(np.asarray(scores[cut], dtype=np.float32))
        return rows


class DenseBackend:
    """Le dense maison B : un modele jouet pour tester la chaine sans Qwen."""

    nom = "dense"

    def __init__(self, donor: str, vocab_size: int) -> None:
        import torch  # import paresseux

        sys.path.insert(0, str(Path(__file__).parent))
        from dense_model import load_dense_donor

        self.torch = torch
        self.model = load_dense_donor(donor)
        self.model.eval()
        self.vocab_size = int(vocab_size)
        self.name = Path(donor).stem

    def distributions(self, ids: list[int], seq_len: int) -> list[np.ndarray]:
        torch = self.torch
        x = torch.tensor([list(ids[:seq_len])], dtype=torch.long)
        with torch.no_grad():
            logits = self.model.parts(x)[1][0]
        return [np.asarray(logits[i].numpy(), dtype=np.float32)
                for i in range(min(seq_len - 1, logits.shape[0]))]


# ---------------------------------------------------------------------------
# 4. Generer le fichier
# ---------------------------------------------------------------------------
def generer(args) -> None:
    blob = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    vocab = list(blob["vocab"])
    seq_len = int(blob.get("seq_len", SEQ_LEN))
    fenetres = blob["fenetres"][: int(args.limit)] if args.limit else blob["fenetres"]

    if args.backend == "qwen":
        backend = QwenBackend(args.gguf, threads=args.threads, ctx=args.ctx)
        projection = Projection(vocab, backend.tokenize)
        entree = "texte"
        modele = "Qwen2.5-0.5B-Instruct Q8_0 (GGUF, llama.cpp, sans transformers)"
    elif args.backend == "dense":
        backend = DenseBackend(args.donor, len(vocab))
        # Le dense maison parle deja le vocabulaire du corpus : adresse = le
        # symbole lui-meme (identite), pas un sous-mot.
        # Le dense maison parle deja le vocabulaire du corpus : l'adresse d'un
        # symbole est le symbole lui-meme (projection identite). La variante
        # " espace + mot" est ramenee au mot avant l'indice.
        projection = Projection(vocab, lambda mot: [vocab.index(mot.strip())])
        entree = "ids"
        modele = "dense maison B (simule un Transformer exterieur)"
    else:
        raise SystemExit("backend inconnu : %s" % args.backend)
    if args.label:
        modele = args.label

    sorties, coverages = [], []
    for index, fenetre in enumerate(fenetres):
        source = fenetre["texte"] if entree == "texte" else fenetre["ids"]
        rows = backend.distributions(source, seq_len)
        steps, entropies, masses = [], [], []
        for row in rows:
            probs, coverage = projection.projeter(row)
            steps.append(top_k_steps(probs))
            entropies.append(entropie(probs))
            masses.append(round(float(coverage), 4))
            coverages.append(float(coverage))
        sorties.append(
            {
                "ids": [int(i) for i in fenetre["ids"]],
                "split": fenetre.get("split", "train"),
                "steps": steps,
                "entropie": entropies,
                "masse_couverte": masses,
            }
        )
        if (index + 1) % 50 == 0:
            print("  [%d/%d] fenetres" % (index + 1, len(sorties)), flush=True)

    payload = {
        "schema": SCHEMA_REPONSES,
        "modele": modele,
        "role": "professeur boite noire",
        "canal": "fichier de reponses : top-k + entropie, aucun poids",
        "vocab": len(vocab),
        "seq_len": seq_len,
        "k": TOP_K,
        "entree": entree,
        "projection": projection.describe(coverages),
        "source_questions": str(args.questions),
        "fenetres_train": sum(1 for f in sorties if f["split"] == "train"),
        "fenetres_val": sum(1 for f in sorties if f["split"] != "train"),
        "entropie_moyenne": round(
            float(np.mean([e for f in sorties for e in f["entropie"]])), 4
        ),
        "fenetres": sorties,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(
        "[generate] %s | %d fenetres | entropie %.4f | masse couverte %.4f | %.0f Ko -> %s"
        % (modele, len(sorties), payload["entropie_moyenne"],
           payload["projection"]["masse_couverte_moyenne"],
           out.stat().st_size / 1024, out)
    )


# ---------------------------------------------------------------------------
# 5. LE MODE REPONSE (S23) -- le professeur repond, il ne continue plus
# ---------------------------------------------------------------------------
SYSTEME_REPONSE = (
    "Tu es un professeur. On te donne des CONNAISSANCES sous la forme "
    "« question -> reponse », puis une question. Reponds uniquement par la "
    "reponse associee a la question, en recopiant son groupe de mots, preposition "
    "et point final compris. Aucune phrase, aucun commentaire. Si la question "
    "n'est pas dans les connaissances, dis que tu ne sais pas."
)
# Le template de chat de Qwen2.5, ecrit ici pour ne pas dependre de jinja2 :
# c'est la seule chose qui distingue une REPONSE d'une CONTINUATION.
TEMPLATE_REPONSE = (
    "<|im_start|>system\n{systeme}<|im_end|>\n"
    "<|im_start|>user\n{user}<|im_end|>\n"
    "<|im_start|>assistant\n"
)


class Repondeur:
    """Qwen interroge en mode reponse : logits complets, generation dans le vocabulaire.

    La difference avec ``QwenBackend`` n'est pas technique, elle est de tache :
    l'entree est un template de chat qui pose une QUESTION, la sortie est generee
    pas a pas dans les V symboles du receveur. Chaque pas publie son top-k BRUT,
    son entropie et sa masse couverte -- jamais une distribution renormalisee.
    """

    def __init__(self, gguf: str, vocab: list[str], threads: int = 1,
                 ctx: int = 512, systeme: str = SYSTEME_REPONSE) -> None:
        from llama_cpp import Llama  # import paresseux

        self.llm = Llama(model_path=str(gguf), n_ctx=int(ctx), n_threads=int(threads),
                         logits_all=True, verbose=False)
        self.vocab = list(vocab)
        self.projection = Projection(self.vocab, self._tokenize)
        self.ctx = int(ctx)
        self.systeme = str(systeme)
        self.nom = Path(gguf).name

    def _tokenize(self, text: str) -> list[int]:
        return list(self.llm.tokenize(text.encode("utf-8"), add_bos=False, special=True))

    def prompt(self, monde: str, question: str,
               faits: list[dict] | None = None) -> str:
        """Les faits sont une CONNAISSANCE, pas un dialogue : pas de continuation.

        Forme « question -> reponse » : mesure faite, un fait ecrit « Q ? A . »
        etait recopie comme une question par le petit modele, et le texte rendu
        pouvait contenir le mot attendu par simple echo. La forme explicite
        supprime l'echo.
        """
        lignes = ["- « %s » -> « %s »" % (f.get("q", ""), f.get("r", ""))
                  for f in (faits or []) if f.get("q")]
        if not lignes and monde.strip():
            lignes = ["- " + l.strip() for l in monde.split("\n") if l.strip()]
        contexte = ("Connaissances (les seuls faits que tu connais) :\n%s\n\n" % "\n".join(lignes)
                    if lignes else "Connaissances : aucune.\n\n")
        return contexte + "Question : %s\nReponse :" % question.strip()

    def _messages(self, monde: str, question: str,
                  faits: list[dict] | None = None) -> list[dict]:
        return [{"role": "system", "content": self.systeme},
                {"role": "user", "content": self.prompt(monde, question, faits)}]

    def repondre(self, monde: str, question: str, max_tokens: int = 16,
                 faits: list[dict] | None = None) -> dict:
        """Le professeur REPOND (chat completion), puis on MESURE sa distribution.

        Deux etages separes, comme en S9 : la generation est celle du modele
        (arret a la ligne, temperature 0), la projection est notre lecture.
        Generer directement dans les V symboles forcait le modele a continuer
        le dialogue des qu'un mot n'avait pas son point -- mesure faite, et
        refusee : on ne deforme pas la reponse pour la rendre mesurable.
        """
        sortie = self.llm.create_chat_completion(
            messages=self._messages(monde, question, faits), max_tokens=int(max_tokens),
            temperature=0.0, top_k=1, stop=["\n"])
        texte = str(sortie["choices"][0]["message"]["content"] or "").strip()
        brut = self.llm.tokenize(texte.encode("utf-8"), add_bos=False, special=False)
        prompt_ids = self._tokenize(TEMPLATE_REPONSE.format(
            systeme=self.systeme, user=self.prompt(monde, question, faits)))
        if len(prompt_ids) + len(brut) >= self.ctx:
            prompt_ids = prompt_ids[-(self.ctx - len(brut) - 1):]
        self.llm.reset()
        self.llm.eval(prompt_ids + brut)
        steps, entropies, masses, symboles = [], [], [], []
        for i in range(len(brut)):
            row = np.asarray(self.llm.scores[len(prompt_ids) + i - 1], dtype=np.float64)
            probs, coverage = self.projection.projeter(row)
            steps.append(top_k_steps(probs))
            entropies.append(entropie(probs))
            masses.append(round(float(coverage), 4))
            symboles.append(self.vocab[int(np.argmax(probs))])
        return {"texte": texte, "tokens_modele": len(brut),
                "lecture_vocab": symboles,
                "steps": steps, "entropie": entropies, "masse_couverte": masses}


def repondre(args) -> None:
    """questions -> oracle de reponses (schéma ``numenia.s23.oracle/1``)."""
    blob = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    vocab = list(blob["vocab"] if "vocab" in blob else blob["symboles"])
    items = blob.get("paires") or blob.get("questions") or []
    if args.limit:
        items = items[: int(args.limit)]
    modele = Repondeur(args.gguf, vocab, threads=args.threads, ctx=args.ctx,
                       systeme=args.system)
    sorties, coverages = [], []
    for index, item in enumerate(items):
        r = modele.repondre(item.get("monde", ""), item.get("question_texte")
                            or item.get("question", ""), args.max_tokens,
                            faits=item.get("faits"))
        coverages.extend(r["masse_couverte"])
        sorties.append({"id": item.get("id"), "question": item.get("question_texte"),
                        "monde": item.get("monde", ""), **r})
        if (index + 1) % 25 == 0:
            print("  [%d/%d] reponses" % (index + 1, len(items)), flush=True)
    payload = {
        "schema": "numenia.s23.oracle/1",
        "modele": args.label or "Qwen2.5-0.5B-Instruct Q8_0 (GGUF, llama.cpp)",
        "mode": "reponse",
        "role": "professeur de reponses (la question est une consigne, pas un prefixe)",
        "canal": "fichier de reponses : top-k brut + entropie + masse couverte",
        "template": TEMPLATE_REPONSE, "systeme": args.system,
        "vocab": len(vocab), "k": TOP_K, "max_tokens": int(args.max_tokens),
        "entree": "monde + question",
        "projection": modele.projection.describe(coverages),
        "source_questions": str(args.questions),
        "entropie_moyenne": round(float(np.mean(
            [e for s in sorties for e in s["entropie"]] or [0.0])), 4),
        "reponses": sorties,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print("[repondre] %s | %d questions | entropie %.4f | masse couverte %.4f | %.0f Ko -> %s"
          % (payload["modele"], len(sorties), payload["entropie_moyenne"],
             payload["projection"]["masse_couverte_moyenne"],
             out.stat().st_size / 1024, out))


def main() -> None:
    parser = argparse.ArgumentParser(description="generateur portable de reponses")
    sub = parser.add_subparsers(dest="cmd", required=True)

    q = sub.add_parser("questions", help="corpus -> questions.json")
    q.add_argument("--corpus", required=True)
    q.add_argument("--vocab", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--seq-len", type=int, default=SEQ_LEN)
    q.add_argument("--train", type=int, default=N_TRAIN)
    q.add_argument("--val", type=int, default=N_VAL)
    q.add_argument("--val-fraction", type=float, default=0.1)

    g = sub.add_parser("generate", help="questions.json -> reponses.json")
    g.add_argument("--questions", required=True)
    g.add_argument("--backend", choices=("qwen", "dense"), default="qwen")
    g.add_argument("--gguf", default="")
    g.add_argument("--donor", default="")
    g.add_argument("--out", required=True)
    g.add_argument("--label", default="")
    g.add_argument("--threads", type=int, default=4)
    g.add_argument("--ctx", type=int, default=128)
    g.add_argument("--limit", type=int, default=0)

    r = sub.add_parser("repondre", help="questions Q&R -> reponses en mode reponse")
    r.add_argument("--questions", required=True)
    r.add_argument("--gguf", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--threads", type=int, default=1)
    r.add_argument("--ctx", type=int, default=512)
    r.add_argument("--max-tokens", type=int, default=16)
    r.add_argument("--system", default=SYSTEME_REPONSE)
    r.add_argument("--label", default="")
    r.add_argument("--limit", type=int, default=0)

    args = parser.parse_args()
    {"questions": ecrire_questions, "generate": generer,
     "repondre": repondre}[args.cmd](args)


if __name__ == "__main__":
    main()
