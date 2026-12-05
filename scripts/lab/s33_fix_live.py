#!/usr/bin/env python3
"""S33-FIX -- LE TEST DU COMMANDITAIRE SUR LE CANAL VIVANT (port 8768).

Refait exactement le scenario demande :

    1. « quand je dis chien, dis chat »  -> règle de session, 0 appel
    2. « chien » DIX fois dans la même session -> « chat », RÈGLE-SESSION,
       0 appel, jamais un « Tu es Nyra »
    3. « Qui es-tu ? » -> « Numenia » (TRIPLET)
    4. une ancienne fuite (« Cite une autre couleur ? ») dans une session neuve
       -> le filtre d'écho doit l'attraper ou l'archive doit être propre

Le script lit les événements SSE du canal, comme le navigateur ; il ne remplace
aucune mesure, il publie le compte avant/après de la barriere.

    python scripts/lab/s33_fix_live.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]
# La console Windows est en cp1252 : « Règle retenue : « chien » → « chat » »
# tue le print avant le verdict. On ecrit en UTF-8, jamais en silence.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                       # noqa: BLE001
    pass

from s29_flux import SYSTEME_CANAL                                  # noqa: E402
from s33_echo import verifier_independant                           # noqa: E402

BASE = "http://127.0.0.1:8768"
BARRIERE = ROOT / "data" / "lab" / "s25" / "barriere.json"
PHASE = "nyra_chat"


def _budget() -> dict:
    d = json.loads(BARRIERE.read_text(encoding="utf-8"))
    return dict(d["budget"][PHASE])


def flux(question: str, sid: str) -> list[dict]:
    url = (BASE + "/api/flux?q=" + urllib.parse.quote(question)
           + "&sid=" + urllib.parse.quote(sid))
    evs: list[dict] = []
    with urllib.request.urlopen(url, timeout=180) as r:
        for brute in r:
            ligne = brute.decode("utf-8").strip()
            if not ligne.startswith("data: "):
                continue
            ev = json.loads(ligne[6:])
            evs.append(ev)
            if ev.get("type") in ("fin", "erreur"):
                break
    return evs


def fin(evs: list[dict]) -> dict:
    for ev in reversed(evs):
        if ev.get("type") in ("fin", "erreur"):
            return ev
    return {}


def origine(evs: list[dict]) -> str | None:
    """L'etiquette vit sur l'evenement local/voix, pas sur le fin."""
    for ev in evs:
        if ev.get("origine"):
            return ev["origine"]
    return None


def main() -> None:
    b0 = _budget()
    sid = "commanditaire-" + time.strftime("%H%M%S")
    print("[budget] %s avant : %d/%d" % (PHASE, b0["consomme"], b0["appels"]))

    # 1. la consigne
    ev = flux("quand je dis chien, dis chat", sid)
    f = fin(ev)
    print("[consigne] %r | origine %s | appel %s"
          % (f.get("reponse"), origine(ev), f.get("appel")))

    # 2. dix fois « chien » dans la même session
    lignes = []
    for i in range(10):
        ev = flux("chien", sid)
        f = fin(ev)
        f["origine_lue"] = origine(ev)
        lignes.append(f)
        print("[chien %2d] %r | %s | appel %s"
              % (i + 1, f.get("reponse"), f.get("origine_lue"), f.get("appel")))
    dix_ok = all(l.get("reponse") == "chat"
                 and l.get("origine_lue") == "RÈGLE-SESSION"
                 and not l.get("appel") for l in lignes)
    fuites = [l for l in lignes
              if "nyra" in (l.get("reponse") or "").lower()
              or "tu es" in (l.get("reponse") or "").lower()]
    print("[scenario] 10/10 « chat », RÈGLE-SESSION, 0 appel : %s | fuites Nyra : %d"
          % (dix_ok, len(fuites)))

    # 3. l'identité
    ev_i = flux("Qui es-tu ?", sid)
    fi = fin(ev_i)
    print("[identite] %r | %s | appel %s"
          % (fi.get("reponse"), origine(ev_i), fi.get("appel")))

    # 4. une ancienne fuite, session neuve : le filtre et/ou l'archive propre
    sid2 = sid + "-neuve"
    ev = flux("Cite une autre couleur ?", sid2)
    fo = fin(ev)
    echos = [e for e in ev if e.get("type") == "echo"]
    print("[ancienne fuite] %r | origine %s | appel %s | echo %s | appels %s"
          % (fo.get("reponse"), origine(ev), fo.get("appel"),
             bool(echos), fo.get("appels")))
    for e in echos:
        print("   echo t%d : %s" % (e.get("tentative"), e.get("motifs")))
    mauvais = verifier_independant(fo.get("reponse") or "", SYSTEME_CANAL)

    b1 = _budget()
    print("[budget] %s après : %d/%d (+%d)"
          % (PHASE, b1["consomme"], b1["appels"], b1["consomme"] - b0["consomme"]))
    tenu = (dix_ok and not fuites and fi.get("reponse") == "Numenia"
            and origine(ev_i) == "TRIPLET" and not mauvais)
    print("[verdict] %s" % ("scenario du commanditaire tenu" if tenu
                            else "ECHEC : dix_ok=%s fuites=%d identite=%r mauvais=%s"
                                 % (dix_ok, len(fuites), fi.get("reponse"), mauvais)))
    if not tenu:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
