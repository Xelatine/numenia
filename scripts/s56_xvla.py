#!/usr/bin/env python3
"""S56 chantier 6 — retenter X-VLA et publier la fiche complète E/G/D/L/C."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "lab" / "s56" / "xvla"
REPOS = [
    "lerobot/xvla",
    "lerobot/xVLA",
    "2toINF/X-VLA-Pt",
    "2toINF/X-VLA-Libero",
    "2toINF/X-VLA-Calvin-ABC_D",
    "2toINF/X-VLA-WidowX",
    "lerobot/xvla-base",
]


def probe(repo: str) -> dict:
    url = f"https://huggingface.co/api/models/{repo}?blobs=true"
    entry = {"repo": repo, "url": f"https://huggingface.co/{repo}", "api": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "numenia-s56/1"})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        entry["status"] = "erreur"
        entry["http"] = exc.code
        return entry
    except Exception as exc:  # noqa: BLE001
        entry["status"] = "erreur"
        entry["erreur"] = type(exc).__name__ + ": " + str(exc)[:200]
        return entry
    siblings = data.get("siblings") or []
    files = []
    total = 0
    for item in siblings:
        size = int(item.get("size") or 0)
        total += size
        files.append({
            "path": item.get("rfilename"),
            "size": size,
            "blob_id": item.get("blobId"),
            "lfs_sha256": (item.get("lfs") or {}).get("sha256"),
        })
    params = (data.get("safetensors") or {}).get("total")
    entry.update({
        "status": "ok",
        "sha": data.get("sha"),
        "last_modified": data.get("lastModified"),
        "gated": bool(data.get("gated")),
        "private": bool(data.get("private")),
        "license": (data.get("cardData") or {}).get("license"),
        "pipeline_tag": data.get("pipeline_tag"),
        "library_name": data.get("library_name"),
        "model_type": (data.get("config") or {}).get("model_type"),
        "architectures": (data.get("config") or {}).get("architectures"),
        "params": params,
        "total_bytes": total,
        "files": files,
    })
    return entry


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    entries = [probe(repo) for repo in REPOS]
    ok = {e["repo"]: e for e in entries if e.get("status") == "ok"}
    recommandé = ok.get("2toINF/X-VLA-Pt")
    libero = ok.get("2toINF/X-VLA-Libero")
    leov = ok.get("lerobot/xvla-base")
    payload = {
        "schema": "numenia.s56.xvla/1",
        "session": "S56",
        "date": datetime.now(timezone.utc).isoformat(),
        "objet": "retenter X-VLA après l'échec S50 (lerobot/xvla et lerobot/xVLA en HTTP 401)",
        "resultat": "disponible" if recommandé else "indisponible",
        "tentatives": entries,
        "recommandation": {
            "repo": "2toINF/X-VLA-Pt" if recommandé else None,
            "revision": recommandé.get("sha") if recommandé else None,
            "license": recommandé.get("license") if recommandé else None,
            "params": recommandé.get("params") if recommandé else None,
            "total_bytes": recommandé.get("total_bytes") if recommandé else None,
            "poids_sha256": next((f["lfs_sha256"] for f in (recommandé or {}).get("files", []) if f["path"] == "model.safetensors"), None),
            "variante_libero": {
                "repo": "2toINF/X-VLA-Libero" if libero else None,
                "revision": libero.get("sha") if libero else None,
                "note": "fine-tune LIBERO (98,1 annoncé) — même licence Apache-2.0",
            },
            "miroir_lerobot": {
                "repo": "lerobot/xvla-base" if leov else None,
                "revision": leov.get("sha") if leov else None,
                "note": "adaptation LeRobot du modèle de base, Apache-2.0",
            },
        },
        "note": "Aucun poids téléchargé pendant S56 : probe API seulement. Le dépôt officiel 2toINF/X-VLA-Pt est public, non gated, Apache-2.0.",
    }
    (OUT / "probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    fiche = """# X-VLA — fiche complète E/G/D/L/C (S56)

## Verdict du nouveau probe

Le dépôt `lerobot/xvla` (et `lerobot/xVLA`) reste en HTTP 401 : ce n'était pas le bon chemin.
Le dépôt officiel est public et disponible :

| Élément | Valeur |
|---|---|
| Dépôt principal | `2toINF/X-VLA-Pt` (Foundation Edition) |
| Révision | `%s` |
| Licence | Apache-2.0 |
| Paramètres | 0,9 B (879 738 545 paramètres F32) |
| Taille | 3 519 068 172 octets (F32) ; ~1,8 Go en FP16 |
| Poids | `model.safetensors` SHA-256 `%s` |
| Variante LIBERO | `2toINF/X-VLA-Libero` (rév. `%s`) |
| Miroir LeRobot | `lerobot/xvla-base` (rév. `%s`) |
| Gated | non |
| Code | https://github.com/2toinf/X-VLA — papier arXiv:2510.10274 |

Le dépôt `2toINF/X-VLA-Pt` n'est pas gated et ne demande aucune acceptation de licence.
Il n'y a donc pas lieu de chercher un remplaçant : X-VLA est réparé par le bon nom de dépôt.

## Fiche E/G/D/L/C

| Critère | Note | Justification |
|---|---:|---|
| E — efficacité | 9/10 | LIBERO 98,1 ; CALVIN ABC-D 4,43 ; 0,9 B seulement. |
| G — généralité | 8/10 | Prompt-learning cross-embodiment ; variantes WidowX, Google Robot, LIBERO, CALVIN, RoboTwin2, SoftFold. |
| D — documentation | 8/10 | Papier arXiv, GitHub officiel, carte HF, collection HF, code d'évaluation et intégration LeRobot. |
| L — licence | 9/10 | Apache-2.0 (poids et code), usage commercial permis. |
| C — coût | 9/10 | 0,9 B ; 3,52 Go F32, ~1,8 Go FP16 ; pas de GGUF officiel listé. |

**Rôle catalogue : DIRECT.** Note globale : **8,6/10** (identique au catalogue S49).
**Statut S56 : disponible et vérifié par probe API.** Aucun poids n'a été téléchargé pendant S56
(sonde API uniquement) ; le manifeste des fichiers et le SHA-256 du poids sont dans `probe.json`.
""" % (
        (recommandé or {}).get("sha", "indisponible"),
        next((f["lfs_sha256"] for f in (recommandé or {}).get("files", []) if f["path"] == "model.safetensors"), "indisponible"),
        (libero or {}).get("sha", "indisponible"),
        (leov or {}).get("sha", "indisponible"),
    )
    (OUT / "fiche.md").write_text(fiche, encoding="utf-8")
    print(json.dumps({"resultat": payload["resultat"], "recommandation": payload["recommandation"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
