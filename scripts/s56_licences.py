#!/usr/bin/env python3
"""S56 chantier 7 — fiches juridiques VGGT, MASt3R, UniDepth, GR00T et remplaçants permissifs."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "lab" / "s56" / "licences"

SOURCES = {
    "VGGT": {
        "repo": "facebook/VGGT-1B",
        "revision": "860abec7937da0a4c03c41d3c269c366e82abdf9",
        "hf_license": "cc-by-nc-4.0",
        "license_url": "https://raw.githubusercontent.com/facebookresearch/vggt/main/LICENSE.txt",
        "license_name": "VGGT License v1 (Research Materials) + étiquette HF CC BY-NC 4.0",
        "gated": False,
        "notes": "Le fichier LICENSE.txt de Meta est un accord de recherche (Research Materials, Acceptable Use Policy) ; la carte HF porte cc-by-nc-4.0. Aucune concession commerciale.",
    },
    "MASt3R": {
        "repo": "naver/MASt3R_ViTLarge_BaseDecoder_512_catmlpdpt_metric",
        "revision": "06e7259f34c3060f322df5cb0c7b9094f57e41fc",
        "hf_license": "cc-by-nc-sa-4.0 (déduit du LICENSE GitHub ; champ HF vide)",
        "license_url": "https://raw.githubusercontent.com/naver/mast3r/main/LICENSE",
        "license_name": "CC BY-NC-SA 4.0",
        "gated": False,
        "notes": "Le LICENSE GitHub est explicite : Creative Commons Attribution-NonCommercial-ShareAlike 4.0.",
    },
    "UniDepth": {
        "repo": "lpiccinelli/unidepth-v2-vits14",
        "revision": "038c238f06c87b6c2f5b3749fd51fbf442b1f218",
        "hf_license": "cc-by-nc-4.0 (déduit du LICENSE GitHub ; champ HF vide)",
        "license_url": "https://raw.githubusercontent.com/lpiccinelli-eth/UniDepth/main/LICENSE",
        "license_name": "CC BY-NC 4.0",
        "gated": False,
        "notes": "Le LICENSE GitHub est le texte CC BY-NC 4.0 (Attribution-NonCommercial 4.0 International).",
    },
    "GR00T_N1.6": {
        "repo": "nvidia/GR00T-N1.6-3B",
        "revision": "d0814e7ecb19202e7c8468b46098b0b7ef3a6d61",
        "hf_license": "nvidia-oneway-noncommercial-2022 (catalogue S50)",
        "license_url": "https://developer.download.nvidia.com/licenses/NVIDIA-OneWay-Noncommercial-License-22Mar2022.pdf",
        "license_name": "NVIDIA OneWay Noncommercial License (22 Mar 2022)",
        "gated": False,
        "notes": "Le poids S50 est N1.6 : licence non commerciale. Le code est Apache-2.0 mais les poids priment.",
    },
    "GR00T_N1.7": {
        "repo": "nvidia/GR00T-N1.7-3B",
        "revision": "373d34e2723d928870157d07dc216a19a624b5bb",
        "hf_license": "nvidia-open-model-license",
        "license_url": "https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/",
        "license_name": "NVIDIA Open Model License",
        "gated": False,
        "notes": "N1.7 est commercial OK sous conditions (attribution, notice 'Built on NVIDIA Cosmos', clause de garde-fou). Le fichier LICENSE du dépôt HF a été corrigé le 10 nov. 2026 (issue GitHub #803).",
    },
}


def fetch_text(url: str) -> tuple[str | None, str | None]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "numenia-s56/1"})
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.read().decode("utf-8", errors="replace"), None
    except Exception as exc:  # noqa: BLE001
        return None, type(exc).__name__ + ": " + str(exc)[:200]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    evidence = {}
    for key, info in SOURCES.items():
        text, error = fetch_text(info["license_url"])
        entry = dict(info)
        entry["fetched_at"] = datetime.now(timezone.utc).isoformat()
        if text is not None:
            entry["license_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            entry["license_bytes"] = len(text.encode("utf-8"))
            entry["excerpt"] = text[:700].replace("\r", "")
            entry["fetch_error"] = None
        else:
            entry["fetch_error"] = error
        evidence[key] = entry

    fiches = {
        "VGGT": """# Fiche juridique — VGGT (facebook/VGGT-1B)

- Dépôt : `facebook/VGGT-1B`, révision `860abec7937da0a4c03c41d3c269c366e82abdf9`, non gated.
- Licence : étiquette Hugging Face **CC BY-NC 4.0** ; fichier `LICENSE.txt` GitHub **VGGT License v1** (Research Materials, Acceptable Use Policy, dernière mise à jour 29 juillet 2025).
- Source : https://github.com/facebookresearch/vggt/blob/main/LICENSE.txt — https://huggingface.co/facebook/VGGT-1B

## Ce qui est permis en recherche

- Utiliser, reproduire, distribuer, copier, créer des œuvres dérivées et modifier les Research Materials.
- Publier des résultats de recherche à condition de mentionner l'utilisation de VGGT.
- Distribuer le code et les poids à des tiers à des fins de recherche, en joignant une copie de l'accord.

## Ce qui est interdit en production

- Toute exploitation commerciale : vente, service payant, produit dérivé monétisé, usage pour un avantage commercial.
- Toute utilisation contraire à l'Acceptable Use Policy (contenus illégaux, tromperie, dommages, etc.).
- Redistribuer les poids ou dérivés sans l'accord et sans la notice d'attribution.

## Verdict

**RÉSERVÉ RECHERCHE.** Pour une offre commerciale, il faut une licence commerciale séparée de Meta.
**Remplaçant open permissif : Depth Anything 3 Small** (`depth-anything/DA3-SMALL`, Apache-2.0, déjà au catalogue #34), qui couvre profondeur et pose multi-vues ; pour la profondeur relative légère, `depth-anything/Depth-Anything-V2-Small-hf` (Apache-2.0).
""",
        "MASt3R": """# Fiche juridique — MASt3R (naver/MASt3R_ViTLarge_BaseDecoder_512_catmlpdpt_metric)

- Dépôt : `naver/MASt3R_ViTLarge_BaseDecoder_512_catmlpdpt_metric`, révision `06e7259f34c3060f322df5cb0c7b9094f57e41fc`, non gated.
- Licence : **CC BY-NC-SA 4.0** (fichier LICENSE GitHub explicite ; le champ licence Hugging Face est vide).
- Source : https://github.com/naver/mast3r/blob/main/LICENSE

## Ce qui est permis en recherche

- Utiliser, reproduire, modifier et distribuer le modèle et les dérivés à des fins non commerciales.
- Créer des œuvres dérivées à condition de conserver la même licence CC BY-NC-SA 4.0 (partage à l'identique).
- Attribution obligatoire à Naver Corporation.

## Ce qui est interdit en production

- Toute utilisation principalement destinée à un avantage commercial ou à une rémunération.
- Intégrer MASt3R ou un dérivé dans un produit ou service commercial.
- Changer la licence d'un dérivé ou retirer l'attribution / le partage à l'identique.

## Verdict

**RÉSERVÉ RECHERCHE.** La clause NC interdit la production commerciale ; la clause SA contamine les dérivés.
**Remplaçant open permissif : Depth Anything 3 Small** (`depth-anything/DA3-SMALL`, Apache-2.0) pour la reconstruction et la pose ; **DINOv2 Small/Base** (`facebook/dinov2-small`, `facebook/dinov2-base`, Apache-2.0) pour les features visuelles, et **SAM 2.1** (`facebook/sam2.1-hiera-small`, Apache-2.0) pour la segmentation.
""",
        "UniDepth": """# Fiche juridique — UniDepth V2 (lpiccinelli/unidepth-v2-vits14 / vitb14)

- Dépôts : `lpiccinelli/unidepth-v2-vits14` (rév. `038c238f06c87b6c2f5b3749fd51fbf442b1f218`) et `lpiccinelli/unidepth-v2-vitb14` (rév. `6830c15e415da7f94babbe0e83b46e1a04bc28ea`), non gated.
- Licence : **CC BY-NC 4.0** (fichier LICENSE GitHub ; le champ licence Hugging Face est vide).
- Source : https://github.com/lpiccinelli-eth/UniDepth/blob/main/LICENSE

## Ce qui est permis en recherche

- Utiliser, reproduire, modifier et distribuer le modèle à des fins non commerciales.
- Attribution obligatoire (BY) : créditer les auteurs et conserver l'indication de licence.
- Diffuser des résultats de recherche et des dérivés non commerciaux.

## Ce qui est interdit en production

- Toute utilisation commerciale, y compris un service payant ou un produit intégrant UniDepth.
- Retirer l'attribution ou les mentions de licence.
- Utiliser le modèle pour un avantage commercial ou une rémunération.

## Verdict

**RÉSERVÉ RECHERCHE.** Pas de clause SA, mais la clause NC interdit la production commerciale.
**Remplaçant open permissif : Depth Anything 3 Small** (`depth-anything/DA3-SMALL`, Apache-2.0) pour la géométrie et la profondeur, et **Depth Anything V2 Small** (`depth-anything/Depth-Anything-V2-Small-hf`, Apache-2.0) pour la profondeur relative. Pour une profondeur métrique en production, ajouter une calibration ou un capteur de profondeur ; ne pas embarquer UniDepth sans licence commerciale.
""",
        "GR00T": """# Fiche juridique — GR00T (N1.6 et N1.7)

## Deux versions, deux régimes

| Version | Dépôt | Révision | Licence des poids | Production commerciale |
|---|---|---|---|---|
| GR00T N1.6 (poids téléchargé en S50) | `nvidia/GR00T-N1.6-3B` | `d0814e7ecb19202e7c8468b46098b0b7ef3a6d61` | NVIDIA OneWay Noncommercial License (22 mars 2022) | **INTERDITE** |
| GR00T N1.7 (catalogue S49 #43) | `nvidia/GR00T-N1.7-3B` | `373d34e2723d928870157d07dc216a19a624b5bb` | NVIDIA Open Model License | **AUTORISÉE sous conditions** |

Le code du dépôt `NVIDIA/Isaac-GR00T` est Apache-2.0, mais la licence des poids gouverne l'usage du modèle.

## GR00T N1.6 — réservé recherche

### Ce qui est permis en recherche
- Utiliser, reproduire et modifier les poids pour la recherche et l'évaluation.
- Publier des résultats de recherche avec attribution.

### Ce qui est interdit en production
- Toute utilisation non commerciale au sens strict : « non-commercially » = recherche ou évaluation seulement.
- Vente, service payant, produit commercial, avantage commercial.
- Redistribution ou dérivé commercial sans licence NVIDIA séparée.

## GR00T N1.7 — commercial OK sous conditions

### Ce qui est permis
- Utiliser, modifier, créer des dérivés, vendre et distribuer les poids, y compris en production commerciale.
- NVIDIA ne revendique pas la propriété des sorties générées.

### Conditions à respecter
- Joindre la notice « Licensed by NVIDIA Corporation under the NVIDIA Open Model License » à toute redistribution.
- Mentionner « Built on NVIDIA Cosmos » pour tout produit utilisant le backbone Cosmos-Reason2-2B.
- Ne pas contourner ou affaiblir les garde-fous du modèle sans remplacement équivalent.
- Les droits s'éteignent en cas de procès en contrefaçon contre NVIDIA ou de violation des conditions.

## Verdict

**GR00T N1.6 (le poids S50) : RÉSERVÉ RECHERCHE.** **GR00T N1.7 : commercial OK sous conditions** (NVIDIA Open Model License, confirmation GitHub issue #803 du 10 nov. 2026).
**Remplaçants open permissifs : X-VLA** (`2toINF/X-VLA-Pt`, Apache-2.0, disponible et vérifié en S56) et **SmolVLA** (`lerobot/smolvla_base`, Apache-2.0).
""",
    }

    for name, content in fiches.items():
        (OUT / f"fiche_{name}.md").write_text(content, encoding="utf-8")

    remplacants = {
        "VGGT": {
            "statut": "RÉSERVÉ RECHERCHE",
            "licence": "CC BY-NC 4.0 (HF) + VGGT License v1 (code)",
            "remplacant": "depth-anything/DA3-SMALL",
            "licence_remplacant": "apache-2.0",
            "remplacant_secondaire": "depth-anything/Depth-Anything-V2-Small-hf",
            "licence_remplacant_secondaire": "apache-2.0",
        },
        "MASt3R": {
            "statut": "RÉSERVÉ RECHERCHE",
            "licence": "CC BY-NC-SA 4.0",
            "remplacant": "depth-anything/DA3-SMALL",
            "licence_remplacant": "apache-2.0",
            "remplacant_secondaire": "facebook/dinov2-base + facebook/sam2.1-hiera-small",
            "licence_remplacant_secondaire": "apache-2.0",
        },
        "UniDepth": {
            "statut": "RÉSERVÉ RECHERCHE",
            "licence": "CC BY-NC 4.0",
            "remplacant": "depth-anything/DA3-SMALL",
            "licence_remplacant": "apache-2.0",
            "remplacant_secondaire": "depth-anything/Depth-Anything-V2-Small-hf",
            "licence_remplacant_secondaire": "apache-2.0",
        },
        "GR00T_N1.6": {
            "statut": "RÉSERVÉ RECHERCHE",
            "licence": "NVIDIA OneWay Noncommercial License (22 Mar 2022)",
            "remplacant": "2toINF/X-VLA-Pt",
            "licence_remplacant": "apache-2.0",
            "remplacant_secondaire": "lerobot/smolvla_base",
            "licence_remplacant_secondaire": "apache-2.0",
        },
        "GR00T_N1.7": {
            "statut": "COMMERCIAL OK SOUS CONDITIONS",
            "licence": "NVIDIA Open Model License",
            "remplacant": "2toINF/X-VLA-Pt",
            "licence_remplacant": "apache-2.0",
            "remplacant_secondaire": "lerobot/smolvla_base",
            "licence_remplacant_secondaire": "apache-2.0",
        },
    }
    (OUT / "remplacants.json").write_text(json.dumps(remplacants, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "probe.json").write_text(json.dumps({
        "schema": "numenia.s56.licences/1",
        "session": "S56",
        "date": datetime.now(timezone.utc).isoformat(),
        "sources": evidence,
        "remplacants": remplacants,
        "note": "GR00T N1.7 est commercial OK sous conditions ; GR00T N1.6 (poids S50) est non commercial. VGGT, MASt3R et UniDepth sont réservés recherche.",
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rapport = """# S56 chantier 7 — licences non commerciales

| Modèle | Licence | Statut production | Remplaçant permissif |
|---|---|---|---|
| VGGT | CC BY-NC 4.0 (HF) + VGGT License v1 (code) | **RÉSERVÉ RECHERCHE** | Depth Anything 3 Small (Apache-2.0) |
| MASt3R | CC BY-NC-SA 4.0 | **RÉSERVÉ RECHERCHE** | DA3-Small + DINOv2 + SAM 2.1 (Apache-2.0) |
| UniDepth V2 | CC BY-NC 4.0 | **RÉSERVÉ RECHERCHE** | DA3-Small / Depth Anything V2 Small (Apache-2.0) |
| GR00T N1.6 (poids S50) | NVIDIA OneWay Noncommercial | **RÉSERVÉ RECHERCHE** | X-VLA / SmolVLA (Apache-2.0) |
| GR00T N1.7 (catalogue S49) | NVIDIA Open Model License | **COMMERCIAL OK sous conditions** | X-VLA / SmolVLA (Apache-2.0) |

Correction importante : GR00T N1.7 n'est pas non commercial ; c'est N1.6 (le poids téléchargé en S50) qui l'est.
La confusion vient du fichier LICENSE du dépôt HF N1.7, corrigé le 10 novembre 2026 (issue GitHub #803).
Détails et extraits : `fiche_VGGT.md`, `fiche_MASt3R.md`, `fiche_UniDepth.md`, `fiche_GR00T.md`, `probe.json`.
"""
    (OUT / "rapport.md").write_text(rapport, encoding="utf-8")
    marquage = {
        "s49_catalogue": {
            "VGGT": {"ligne": 36, "statut": "RÉSERVÉ RECHERCHE", "remplacant": "Depth Anything 3 Small (Apache-2.0)"},
            "MASt3R": {"ligne": 37, "statut": "RÉSERVÉ RECHERCHE", "remplacant": "DA3-Small + DINOv2 + SAM 2.1 (Apache-2.0)"},
            "UniDepth": {"ligne": 41, "statut": "RÉSERVÉ RECHERCHE", "remplacant": "DA3-Small / DA V2 Small (Apache-2.0)"},
            "GR00T_N1.7": {"ligne": 43, "statut": "COMMERCIAL OK SOUS CONDITIONS", "remplacant": "X-VLA / SmolVLA (Apache-2.0)"},
            "GR00T_N1.6": {"statut": "RÉSERVÉ RECHERCHE", "remplacant": "X-VLA / SmolVLA (Apache-2.0)", "note": "poids S50 nvidia/GR00T-N1.6-3B"},
        },
        "s50_catalog_slugs": {
            "vggt-1b": "RÉSERVÉ RECHERCHE",
            "mast3r": "RÉSERVÉ RECHERCHE",
            "unidepth-vits14": "RÉSERVÉ RECHERCHE",
            "unidepth-vitb14": "RÉSERVÉ RECHERCHE",
            "gr00t-n1.6-3b": "RÉSERVÉ RECHERCHE",
        },
    }
    (OUT / "catalogue_marquage.json").write_text(json.dumps(marquage, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "fiches": list(fiches.keys()), "remplacants": list(remplacants.keys())}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
