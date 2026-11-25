"""Interface professeur universelle (S9-U1).

Un seul contrat pour toute la distillation :

    logits = teacher_forward(professeur, x)        # [B, seq-1, V]

La ligne ``i`` de ``logits`` est la distribution du token ``i+1`` sachant les
tokens ``0..i`` — exactement la ligne que l'eleve apprend de son cote
(``brain_logits[:, 1:]``). Tout le reste du protocole S8 ignore donc d'ou vient
le professeur.

Trois familles, un adapter chacune :

* ``brain``    : un cerveau NUMENIA lit le token *avant* de l'injecter, donc son
  pas ``t`` predit deja ``t`` : on garde les pas ``1..seq-1`` (``[:, 1:]``).
  C'est le piege paye par S8-REPAIR-AD et il a desormais un test nomme.
* ``dense``    : un Transformer predit ``x[t+1]`` au pas ``t`` : on garde les pas
  ``0..seq-2`` (``[:, :-1]``), dont la derniere ligne predit le token lu.
* ``blackbox`` : un fichier de reponses (top-k + entropie). Aucun poids, aucune
  dependance : l'interface ne sait meme pas quel modele a repondu.

Le ``perm`` (etiquettes melangees) reste un controle de bruit : il est applique
aux logits, donc avant tout decoupage, comme dans le protocole d'origine.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import torch

FAMILIES = ("brain", "dense", "blackbox")


class TeacherAdapter:
    """Base commune : ``parts`` rend (logits alignes, etat cache aligne)."""

    family = "?"

    def __init__(self, name: str = "professeur") -> None:
        self.name = str(name)

    # -- contrat ----------------------------------------------------------
    def parts(self, tokens: torch.Tensor, perm: torch.Tensor | None = None):
        raise NotImplementedError

    def forward(self, tokens: torch.Tensor, perm: torch.Tensor | None = None) -> torch.Tensor:
        return self.parts(tokens, perm)[0]

    def describe(self) -> dict:
        return {"nom": self.name, "famille": self.family, "parametres": 0}

    def __repr__(self) -> str:  # pragma: no cover - confort de debogage
        return f"<TeacherAdapter {self.family} {self.name}>"


class BrainTeacher(TeacherAdapter):
    """Professeur cerveau : le pas ``t`` predit ``t``, on rend ``[:, 1:]``."""

    family = "brain"

    def __init__(self, model, name: str | None = None) -> None:
        super().__init__(name or f"brain:{type(model).__name__}")
        self.model = model

    @torch.no_grad()
    def parts(self, tokens: torch.Tensor, perm: torch.Tensor | None = None):
        out = self.model(tokens, grow=False, trace=False)
        logits = out[0] if isinstance(out, tuple) else out
        # L'etat cache se lit apres le forward (readout_rows depend du passage).
        h = self.model.readout_rows()
        hidden = h if h.numel() else torch.zeros_like(logits[..., :1])
        if perm is not None:
            logits = logits[..., perm]
        # Le pas t du cerveau predit deja le token t : on jette le pas 0.
        return logits[:, 1:], hidden[:, 1:]

    def describe(self) -> dict:
        model = self.model
        return {
            "nom": self.name,
            "famille": self.family,
            "parametres": int(sum(p.numel() for p in model.parameters())),
            "noeuds": int(getattr(model, "n_nodes", 0)),
            "aretes": int(getattr(model, "ne", 0)),
        }


class DenseTeacher(TeacherAdapter):
    """Professeur dense : le pas ``t`` predit ``t+1``, on rend ``[:, :-1]``."""

    family = "dense"

    def __init__(self, model, name: str | None = None) -> None:
        super().__init__(name or f"dense:{type(model).__name__}")
        self.model = model

    @torch.no_grad()
    def parts(self, tokens: torch.Tensor, perm: torch.Tensor | None = None):
        hidden, logits = self.model.parts(tokens)
        if perm is not None:
            logits = logits[..., perm]
        # La ligne t predit x[t+1] : la derniere ligne (seq-2) predit x[seq-1].
        return logits[:, :-1], hidden[:, :-1]

    def describe(self) -> dict:
        return {
            "nom": self.name,
            "famille": self.family,
            "parametres": int(sum(p.numel() for p in self.model.parameters())),
            "couches": int(len(getattr(self.model, "blocks", ()))),
        }


class BlackboxTeacher(TeacherAdapter):
    """Professeur boite noire : ses reponses, rien d'autre.

    ``table`` associe une fenetre de tokens a ses distributions top-k. La
    distribution complete est reconstituee avec un plancher ``eps / V`` sur les
    tokens hors top-k : sans ce plancher la KL vaut ``+inf`` des que l'eleve met
    de la masse ailleurs, ce qui punit une difference d'echantillonnage et non
    un desaccord de savoir.

    La masse que le top-k ne couvre pas est repartie uniformement sur le reste du
    vocabulaire : le fichier dit ce qu'il sait, et ne pretend pas que le reste est
    impossible. Sans cela la KL vaudrait ``+inf`` des que l'eleve met de la masse
    hors du top-k, ce qui punirait une difference d'echantillonnage et non un
    desaccord de savoir.

    Les fenetres absentes du fichier sont comptees dans ``misses`` : une
    distillation ne doit lire que des questions posees au professeur.
    """

    family = "blackbox"

    def __init__(
        self,
        table: dict,
        vocab: int,
        hidden_dim: int = 32,
        eps: float = 1e-4,
        name: str = "blackbox",
        meta: dict | None = None,
        coverages: dict | None = None,
        cible: str = "brute",
    ) -> None:
        super().__init__(name)
        self.table = {tuple(int(i) for i in key): value for key, value in table.items()}
        self.vocab = int(vocab)
        self.hidden_dim = int(hidden_dim)
        self.eps = float(eps)
        self.meta = dict(meta or {})
        self.misses = 0
        # S11 : quelle masse le modele mettait REELLEMENT sur nos symboles, par
        # pas. Le fichier la porte (``masse_couverte``) ; sans elle, on suppose 1.
        self.coverages = {
            tuple(int(i) for i in key): [float(v) for v in value]
            for key, value in (coverages or {}).items()
        }
        # ``cible`` ne change PAS le fichier (loi L1 : les probabilites restent
        # brutes) ; elle change le denominateur de la seule distillation :
        #   "brute"          : P(symbole) tel quel, la masse manquante est un
        #                      plancher uniforme (defaut, mesure publiee) ;
        #   "conditionnelle" : P(symbole | symbole dans notre vocabulaire), en
        #                      divisant par la masse couverte. C'est la question
        #                      qu'on pose vraiment au cerveau : choisir parmi
        #                      NOS 312 symboles, pas parmi les 151 936 de Qwen.
        self.cible = str(cible)
        if self.cible not in ("brute", "conditionnelle"):
            raise ValueError("cible inconnue : %s" % self.cible)

    # -- chargement -------------------------------------------------------
    @classmethod
    def from_file(
        cls,
        path: Path | str,
        split: str | None = None,
        hidden_dim: int = 32,
        eps: float = 1e-4,
        cible: str = "brute",
    ) -> "BlackboxTeacher":
        blob = json.loads(Path(path).read_text(encoding="utf-8"))
        table = {}
        coverages = {}
        for fenetre in blob.get("fenetres", []):
            if split is not None and fenetre.get("split", "train") != split:
                continue
            cle = tuple(int(i) for i in fenetre["ids"])
            table[cle] = fenetre["steps"]
            if fenetre.get("masse_couverte"):
                coverages[cle] = [float(v) for v in fenetre["masse_couverte"]]
        meta = {k: v for k, v in blob.items() if k != "fenetres"}
        return cls(
            table,
            vocab=int(blob.get("vocab", 0)),
            hidden_dim=hidden_dim,
            eps=eps,
            name=str(blob.get("modele", "blackbox")),
            meta=meta,
            coverages=coverages,
            cible=cible,
        )

    # -- contrat ----------------------------------------------------------
    @torch.no_grad()
    def parts(self, tokens: torch.Tensor, perm: torch.Tensor | None = None):
        rows = tokens.tolist()
        batch, seq = len(rows), int(tokens.shape[1])
        logits = torch.full((batch, seq - 1, self.vocab), -math.inf, dtype=torch.float32)
        floor = self.eps / max(1, self.vocab)
        for r, ids in enumerate(rows):
            steps = self.table.get(tuple(int(i) for i in ids))
            if steps is None:
                self.misses += 1
                # Aucune reponse : le professeur se tait (uniforme), et le
                # manque est compte plus haut.
                logits[r].fill_(math.log(1.0 / max(1, self.vocab)))
                continue
            couverture = self.coverages.get(tuple(int(i) for i in ids)) or []
            for i in range(min(seq - 1, len(steps))):
                probs = torch.zeros(self.vocab, dtype=torch.float64)
                for token, prob in steps[i]:
                    if 0 <= int(token) < self.vocab:
                        probs[int(token)] += max(float(prob), 0.0)
                total = float(probs.sum())
                if total <= 0.0:
                    probs.fill_(1.0 / max(1, self.vocab))
                else:
                    # Denominateur : 1 en mode brut, la masse couverte en mode
                    # conditionnel. Jamais moins que le top-k lui-meme.
                    denom = 1.0
                    if self.cible == "conditionnelle" and i < len(couverture):
                        denom = max(float(couverture[i]), total)
                    rest = denom - total
                    if rest > 0.0:
                        empty = probs == 0
                        probs[empty] = rest / max(1, int(empty.sum()))
                    probs = probs / probs.sum()
                probs = probs.clamp_min(floor)
                probs = probs / probs.sum()
                logits[r, i] = probs.log().float()
        if perm is not None:
            logits = logits[..., perm]
        hidden = torch.zeros(batch, seq - 1, self.hidden_dim)
        return logits, hidden

    def describe(self) -> dict:
        return {
            "nom": self.name,
            "famille": self.family,
            "parametres": 0,
            "fenetres": len(self.table),
            "top_k": int(self.meta.get("k", 0)),
        }


def make_teacher(model) -> TeacherAdapter:
    """Enveloppe n'importe quel professeur dans son adapter.

    L'ordre des tests compte : un cerveau expose ``readout_rows`` sans ``parts``,
    un dense expose ``parts``. Un objet inconnu est une erreur franche, jamais un
    repli silencieux qui changerait l'alignement des pas.
    """
    if isinstance(model, TeacherAdapter):
        return model
    if hasattr(model, "_edge_mask") or hasattr(model, "readout_rows"):
        return BrainTeacher(model)
    if hasattr(model, "parts"):
        return DenseTeacher(model)
    raise TypeError(
        "professeur inconnu : ni cerveau (readout_rows) ni dense (parts) ; "
        "utiliser BlackboxTeacher pour un professeur sans poids"
    )


def teacher_forward(teacher, tokens: torch.Tensor, perm: torch.Tensor | None = None) -> torch.Tensor:
    """Point d'entree unique : la distribution du token ``t`` sachant ``0..t-1``."""
    return make_teacher(teacher).forward(tokens, perm)
