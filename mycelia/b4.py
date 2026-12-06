"""B4 — greffes réversibles, sans toucher le noyau.

Le noyau ``Brain`` garde son graphe, sa frontale et ses lois.  Une greffe B4 est
un objet **extérieur** qui est attaché par un point d'extension explicite ; elle
n'est jamais fondue dans les paramètres du noyau, et elle peut être retirée.

Trois règles, vérifiées par :class:`B4Registry` :

1. une greffe porte son **origine** (source, mesure, version) ;
2. son installation passe un **plancher** fourni par l'appelant ; si le plancher
   échoue, elle est retirée immédiatement et l'échec est journalisé ;
3. le retrait restaure exactement l'état antérieur — aucun paramètre du noyau
   n'a été modifié pour l'installer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class OrganOrigin:
    """Provenance d'un organe, telle qu'elle doit apparaître dans un statut."""

    source: str
    measure: str
    version: str = "S38"

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "measure": self.measure,
            "version": self.version,
        }


@dataclass
class GraftSpec:
    """Une greffe et sa provenance.  Aucun poids du noyau n'est copié ici."""

    name: str
    graft: Any
    origin: OrganOrigin
    reversible: bool = True

    def to_dict(self) -> dict:
        return {
            "nom": self.name,
            "origine": self.origin.to_dict(),
            "reversible": self.reversible,
            "type": type(self.graft).__name__,
        }


@dataclass
class B4Registry:
    """Registre local d'un cerveau ; il ne remplace pas l'état du noyau."""

    installed: dict[str, GraftSpec] = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)

    def install(
        self,
        brain: Any,
        spec: GraftSpec,
        floor_check: Callable[[], dict] | None = None,
    ) -> dict:
        if spec.name in self.installed:
            raise ValueError(f"greffe déjà installée : {spec.name}")
        if not spec.reversible:
            raise ValueError(f"greffe non réversible refusée : {spec.name}")
        # Le point d'extension du noyau est volontairement minimal : il ne
        # connaît que ce protocole, jamais le cortex ni ses paramètres.
        brain.install_b4(spec.name, spec.graft, origin=spec.origin.to_dict())
        self.installed[spec.name] = spec
        record = {"nom": spec.name, "etat": "installée", "origine": spec.origin.to_dict()}
        if floor_check is not None:
            # B4 est fail-closed : un plancher qui lève doit retirer la greffe
            # exactement comme un plancher qui retourne tenu=False.  Sans ce
            # try/except, une exception laissait l'organe installé sans preuve.
            try:
                floor = floor_check()
            except BaseException as exc:
                brain.uninstall_b4(spec.name)
                self.installed.pop(spec.name, None)
                record["etat"] = "retirée"
                record["raison"] = f"plancher a levé : {type(exc).__name__}"
                self.history.append(record)
                raise
            if not isinstance(floor, dict):
                brain.uninstall_b4(spec.name)
                self.installed.pop(spec.name, None)
                record["etat"] = "retirée"
                record["raison"] = f"plancher invalide : {type(floor).__name__}"
                self.history.append(record)
                raise TypeError(
                    f"plancher invalide après greffe {spec.name}: {type(floor).__name__}"
                )
            record["plancher"] = floor
            if not floor.get("tenu", False):
                brain.uninstall_b4(spec.name)
                self.installed.pop(spec.name, None)
                record["etat"] = "retirée"
                record["raison"] = "plancher non tenu"
                self.history.append(record)
                raise ValueError(f"plancher non tenu après greffe {spec.name}: {floor}")
        record["etat"] = "installée_et_plancher_tenu"
        self.history.append(record)
        return record

    def uninstall(self, brain: Any, name: str) -> dict:
        if name not in self.installed:
            raise KeyError(f"greffe absente : {name}")
        brain.uninstall_b4(name)
        spec = self.installed.pop(name)
        record = {"nom": name, "etat": "retirée", "origine": spec.origin.to_dict()}
        self.history.append(record)
        return record

    def status(self) -> list[dict]:
        return [spec.to_dict() for spec in self.installed.values()]

    def clear(self, brain: Any) -> None:
        for name in list(self.installed):
            self.uninstall(brain, name)
