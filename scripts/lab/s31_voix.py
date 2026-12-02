#!/usr/bin/env python3
"""S31 V1 -- LA VOIX : UN ORGANE LOCAL, AU MEME RANG QUE LA TABLE ET LA TETE.

La voix n'est pas un ornement du canal : c'est un organe. Elle a son etiquette
(`VOIX`), son cout publie (0 appel), son etat et ses compteurs. Elle ne lit que
le texte que le monde vient de rendre -- elle ne parle jamais avant lui, et elle
se tait des que ce texte est efface.

    V1.1  decoupage en segments : le premier court (le son doit sortir vite),
          les suivants plus longs (le debit commande)
    V1.2  synthese dans un fil : le generateur du flux ne bloque jamais sur
          elle, et un segment part des qu'il est pret -- pas d'attente de la
          reponse complete
    V1.3  file d'attente : Piper synthetise ~30x le temps reel (mesure), la
          file ne peut pas manquer ; chaque evenement porte sa duree, donc le
          front sait a quelle seconde le segment suivant doit commencer
    V4    generation : `ServiceVoix.couper()` incremente la generation. Un
          segment d'une generation morte n'est plus synthetise ni envoye, et le
          front coupe le son deja planifie. Aucun son ne survit a son texte.

    python scripts/lab/s31_voix.py            # etat de l'organe + preuve
    python scripts/lab/s31_voix.py --dire "bonjour"
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import queue
import re
import sys
import threading
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

S31 = ROOT / "data" / "lab" / "s31"
VOIX_DIR = S31 / "voix"
MODELE = VOIX_DIR / "fr_FR-siwis-medium.onnx"

# L'etiquette de l'organe : meme rang que REGLE / TRIPLET / TETE. Elle n'est pas
# une origine de savoir (elle ne repond jamais) : c'est l'organe qui PRONONCE
# l'origine du savoir. `origine_parlee` accompagne chaque segment.
ETIQUETTE = {
    "organe": "VOIX",
    "rang": "organe",
    "modele": "piper",
    "voix": "fr_FR-siwis-medium",
    "langue": "fr_FR",
    "appels": 0,
    "lieu": "local (onnxruntime, CPU)",
    "role": ("prononcer le texte rendu par le monde ; ne repond jamais, "
             "ne lit jamais une question, ne parle jamais sur un texte efface"),
    "rang_dans_le_monde": ("meme rang que la table et la tete : un organe "
                           "interchangeable, pas une dependance cachee"),
}


# ---------------------------------------------------------------------------
# V1.1 -- le decoupage : le premier segment court, les suivants au debit
# ---------------------------------------------------------------------------
def _morceaux(phrase: str, maxi: int) -> list[str]:
    """Coupe une phrase trop longue, de preference sur une ponctuation faible."""
    out, reste = [], phrase
    while len(reste) > maxi:
        coupe, choisi = maxi, " "
        for sep in (", ", "; ", ": ", " "):
            i = reste.rfind(sep, 0, maxi + 1)
            if i >= max(12, int(maxi * 0.5)):
                coupe, choisi = i + len(sep), sep
                break
        morceau = reste[:coupe].strip()
        if not morceau:
            break
        out.append(morceau)
        reste = reste[coupe:].strip()
        if choisi == " " and out:
            pass
    if reste:
        out.append(reste)
    return out


def decouper(texte: str, premier_max: int = 46, suite_max: int = 150) -> list[str]:
    """Le texte en segments prononcables.

    Le PREMIER segment est court : c'est lui qui fixe la latence du premier son
    (juge < 600 ms). Les suivants sont longs : ils remplissent la file pendant
    que le premier joue, donc aucun silence entre eux.
    """
    t = " ".join(str(texte or "").split())
    if not t:
        return []
    phrases = [p for p in re.split(r"(?<=[.!?…])\s+", t) if p.strip()]
    out: list[str] = []
    for ph in phrases:
        maxi = premier_max if not out else suite_max
        out.extend(_morceaux(ph, maxi))
    return out


def wav(octets: bytes, sr: int, largeur: int = 2, canaux: int = 1) -> bytes:
    """Le PCM brut de Piper, emballe : le front le decode sans bibliotheque."""
    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as w:
        w.setnchannels(canaux)
        w.setsampwidth(largeur)
        w.setframerate(sr)
        w.writeframes(octets)
    return tampon.getvalue()


# ---------------------------------------------------------------------------
# V1.2 -- la synthese : Piper, local, un verrou, zero appel
# ---------------------------------------------------------------------------
class Voix:
    """L'organe. Il charge une fois, se chauffe une fois, puis repond en ~100 ms."""

    def __init__(self, modele: Path = MODELE) -> None:
        self.modele = Path(modele)
        self._voix = None
        self._verrou = threading.Lock()
        self.charge_ms: float | None = None
        self.chauffe_ms: float | None = None
        self.syntheses = 0
        self.synth_ms_total = 0.0
        self.son_ms_total = 0.0

    @property
    def present(self) -> bool:
        return self.modele.exists()

    def charger(self) -> None:
        if self._voix is not None:
            return
        from piper.voice import PiperVoice
        t0 = time.perf_counter()
        self._voix = PiperVoice.load(str(self.modele))
        self.charge_ms = round((time.perf_counter() - t0) * 1000, 1)
        # La PREMIERE synthese paie l'initialisation du graphe onnx (2 528 ms
        # mesurees) : elle est faite ici, au demarrage du canal, pas sur la
        # premiere question du commanditaire.
        self.chauffe_ms = round(self.synthetiser("Oui.")["synth_ms"], 1)

    def synthetiser(self, texte: str) -> dict:
        """Un segment -> {wav, ms, duree_ms}. Aucun fichier ecrit sur le disque."""
        self.charger()
        from piper import SynthesisConfig
        t0 = time.perf_counter()
        with self._verrou:
            chunks = list(self._voix.synthesize(texte, SynthesisConfig()))
        ms = (time.perf_counter() - t0) * 1000
        c = chunks[0]
        pcm = b"".join(ch.audio_int16_bytes for ch in chunks)
        octets_par_ms = c.sample_width * c.sample_channels * c.sample_rate / 1000.0
        duree = len(pcm) / octets_par_ms if octets_par_ms else 0.0
        self.syntheses += 1
        self.synth_ms_total += ms
        self.son_ms_total += duree
        return {"wav": wav(pcm, c.sample_rate, c.sample_width, c.sample_channels),
                "synth_ms": round(ms, 1), "duree_ms": round(duree, 1),
                "sr": c.sample_rate, "octets": len(pcm)}

    def etat(self) -> dict:
        return {**ETIQUETTE, "present": self.present,
                "charge_ms": self.charge_ms, "chauffe_ms": self.chauffe_ms,
                "syntheses": self.syntheses,
                "synth_ms_moyen": round(self.synth_ms_total / max(1, self.syntheses), 1),
                "facteur_temps_reel": round(self.son_ms_total / max(1e-6, self.synth_ms_total), 2)}


VOIX = Voix()


# ---------------------------------------------------------------------------
# V4 -- les generations : couper, c'est empecher tout son orphelin
# ---------------------------------------------------------------------------
class ServiceVoix:
    """Qui a le droit de parler, a quelle generation, et ce qui a ete coupe."""

    def __init__(self) -> None:
        self._v = threading.Lock()
        self.gen = 0
        self.segments = 0
        self.coupees = 0
        self.dernier_premier_ms: float | None = None
        self.appels = 0

    def nouvelle(self) -> int:
        with self._v:
            self.gen += 1
            return self.gen

    def couper(self) -> int:
        with self._v:
            self.gen += 1
            self.coupees += 1
            return self.gen

    def morte(self, gen: int) -> bool:
        with self._v:
            return gen != self.gen

    def compter(self, gen: int) -> None:
        with self._v:
            self.segments += 1

    def etat(self) -> dict:
        with self._v:
            return {"gen": self.gen, "segments": self.segments,
                    "coupees": self.coupees, "appels": self.appels,
                    "dernier_premier_ms": self.dernier_premier_ms}


SERVICE = ServiceVoix()


PONCT = ".!?…;:"


class VoixEnDirect:
    """La file en direct : on POUSSE du texte, les segments sortent prets.

    Le fil producteur synthetise en serie (l'ordre des segments est l'ordre des
    mots), pendant que le canal continue de rendre les tokens du maitre. Un
    segment est coupe des qu'il est complet -- ponctuation forte, ou mot de la
    fin quand la phrase s'etire -- jamais au milieu d'un mot.

    V4 : `service.morte(gen)` arrete le producteur. Un segment d'une generation
    coupee n'est ni synthetise ni envoye : le son ne survit pas a son texte.
    """

    def __init__(self, origine: str, gen: int, t0: float,
                 service: ServiceVoix | None = None,
                 premier_max: int = 46, suite_max: int = 150) -> None:
        self.origine = origine
        self.gen = gen
        self.t0 = t0
        self.service = service or SERVICE
        self.premier_max = premier_max
        self.suite_max = suite_max
        self.buf = ""
        self.envoyes = 0
        self.premier_ms: float | None = None
        self._entree: queue.Queue = queue.Queue()
        self._sortie: queue.Queue = queue.Queue()
        threading.Thread(target=self._produire, daemon=True).start()

    # -- le producteur -------------------------------------------------------
    def _produire(self) -> None:
        while True:
            item = self._entree.get()
            if item is None:
                self._sortie.put(None)
                return
            if self.service.morte(self.gen):
                self._sortie.put(None)
                return
            i, seg = item
            try:
                r = VOIX.synthetiser(seg)
            except Exception as exc:                       # noqa: BLE001
                self._sortie.put({"type": "voix_erreur", "gen": self.gen,
                                  "erreur": str(exc)})
                self._sortie.put(None)
                return
            self._sortie.put((i, seg, r))

    # -- le decoupage en direct ---------------------------------------------
    def _extraire(self) -> list[str]:
        out: list[str] = []
        while True:
            b = self.buf
            if len(b) < 12:
                break
            maxi = self.premier_max if (self.envoyes + len(out)) == 0 else self.suite_max
            i = -1
            for k, ch in enumerate(b):
                if ch in PONCT and k >= 11:
                    i = k
                    break
            if i >= 0 and (i + 1) <= max(self.suite_max, 60):
                out.append(b[: i + 1].strip())
                self.buf = b[i + 1:].lstrip()
                continue
            if len(b) > maxi:
                j = b.rfind(" ", 0, maxi + 1)
                if j < 12:
                    j = b.find(" ", maxi)
                if j < 0:
                    break
                out.append(b[:j].strip())
                self.buf = b[j + 1:].lstrip()
                continue
            break
        return [s for s in out if s.strip()]

    def _envoyer(self, seg: str) -> None:
        i = self.envoyes
        self.envoyes += 1
        self._entree.put((i, seg))

    # -- l'API du flux -------------------------------------------------------
    def pousser(self, texte: str) -> None:
        if not texte:
            return
        self.buf += texte
        for seg in self._extraire():
            self._envoyer(seg)

    def _ev(self, i: int, seg: str, r: dict) -> dict:
        if self.premier_ms is None:
            self.premier_ms = round((time.perf_counter() - self.t0) * 1000, 1)
            self.service.dernier_premier_ms = self.premier_ms
        self.service.compter(self.gen)
        return {"type": "voix", "gen": self.gen, "i": i,
                "n": self.envoyes, "texte": seg, "origine": self.origine,
                "etiquette": ETIQUETTE["organe"],
                "wav": base64.b64encode(r["wav"]).decode("ascii"),
                "sr": r["sr"], "duree_ms": r["duree_ms"],
                "synth_ms": r["synth_ms"],
                "segment_ms": round((time.perf_counter() - self.t0) * 1000, 1),
                "premier_ms": self.premier_ms, "appel": False}

    def prets(self) -> list[dict]:
        """Ce qui est pret MAINTENANT, sans attendre."""
        out = []
        while True:
            try:
                item = self._sortie.get_nowait()
            except queue.Empty:
                return out
            if item is None:
                return out
            if isinstance(item, dict):
                out.append(item)
                return out
            if self.service.morte(self.gen):
                return out
            i, seg, r = item
            out.append(self._ev(i, seg, r))

    def terminer(self):
        """Le reste du texte, puis tout ce qui est encore en synthese."""
        if self.buf.strip():
            self._envoyer(self.buf.strip())
            self.buf = ""
        self._entree.put(None)
        while True:
            item = self._sortie.get()
            if item is None:
                return
            if isinstance(item, dict):
                yield item
                return
            if self.service.morte(self.gen):
                return
            i, seg, r = item
            yield self._ev(i, seg, r)

    def fin(self) -> dict:
        return {"type": "voix_fin", "gen": self.gen, "segments": self.envoyes,
                "origine": self.origine, "appels": 0,
                "premier_ms": self.premier_ms}


def evenements_voix(texte: str, origine: str, gen: int, t0: float,
                    service: ServiceVoix | None = None):
    """La reponse deja complete : tous ses segments, des qu'ils sont prets."""
    vd = VoixEnDirect(origine, gen, t0, service)
    vd.pousser(texte)
    yield from vd.terminer()
    yield vd.fin()


HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium"


def installer() -> None:
    """Le modele de voix ne se versionne pas (63 Mo) : il se telecharge une fois.

    Rien d'autre n'est installe : piper-tts doit deja etre dans le venv
    (`pip install piper-tts`). Cette fonction ne fait aucun appel a un modele
    de langage -- c'est un telechargement de poids, une fois, annonce.
    """
    import urllib.request
    VOIX_DIR.mkdir(parents=True, exist_ok=True)
    for nom in (MODELE.name, MODELE.name + ".json"):
        cible = VOIX_DIR / nom
        if cible.exists():
            print("  deja la : %s (%d octets)" % (nom, cible.stat().st_size))
            continue
        print("  telechargement : %s" % nom)
        urllib.request.urlretrieve(HF + "/" + nom, cible)
        print("  ecrit %s (%d octets)" % (nom, cible.stat().st_size))


def main() -> None:
    ap = argparse.ArgumentParser(description="S31 V1 : l'organe vocal local")
    ap.add_argument("--dire", default="")
    ap.add_argument("--installer", action="store_true",
                    help="telecharge la voix fr_FR-siwis-medium (une fois, 63 Mo)")
    a = ap.parse_args()
    if a.installer:
        installer()
    VOIX.charger()
    if a.dire:
        segs = decouper(a.dire)
        print("segments :", segs)
        t0 = time.perf_counter()
        for i, s in enumerate(segs):
            r = VOIX.synthetiser(s)
            print("  %d/%d  %-5.1f ms synth  %6.1f ms de son  %3d octets  %r  (t+%.1f ms)"
                  % (i + 1, len(segs), r["synth_ms"], r["duree_ms"], len(r["wav"]), s,
                     (time.perf_counter() - t0) * 1000))
        print(json.dumps(VOIX.etat(), ensure_ascii=False, indent=1))
        return
    print(json.dumps(VOIX.etat(), ensure_ascii=False, indent=1))
    print(json.dumps(SERVICE.etat(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
