"""La table corps.json — chaque entrée est nommée, bornée et hachable.

The table is the protocol between the human and the body.  It is generated
from the body geometry, not typed by hand:

* 640 motor entries per body (20 joints x 32 named channels);
* 20 000 touch taxels, grouped into named surface zones;
* 4 audio channels, 20 video patches, 1 024 text slots, 1 smell channel and
  10 balance channels.

The table is read by the human and by the protocol.  Numenia does not read the
``segment``/``axe`` fields during the anatomy exploration: ``anatomy.py`` only
receives the simulation and discovers which segment moves.
"""

from __future__ import annotations

import hashlib
import json
import math
import zlib
from pathlib import Path
from typing import Any

from .spec import BodySpec

SCHEMA = "numenia.s46.corps/1"
ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
BODIES_DIR = LAB / "bodies"

TOUCH_TARGET = 20_000
MOTOR_JOINTS = 20
MOTOR_CHANNELS = (
    ("cible", "commande", "rad", -1.0, 1.0),
    ("position_mesuree", "lecture", "rad", -6.5, 6.5),
    ("vitesse", "lecture", "rad/s", -30.0, 30.0),
    ("acceleration", "lecture", "rad/s2", -300.0, 300.0),
    ("couple", "lecture", "N.m", -250.0, 250.0),
    ("couple_cible", "lecture", "N.m", -250.0, 250.0),
    ("courant", "lecture", "A", -30.0, 30.0),
    ("tension", "lecture", "V", 0.0, 60.0),
    ("temperature", "lecture", "degC", -20.0, 120.0),
    ("encodeur", "lecture", "ticks", -2_000_000.0, 2_000_000.0),
    ("erreur", "lecture", "rad", -1.0, 1.0),
    ("saturation", "lecture", "bool", 0.0, 1.0),
    ("raideur", "lecture", "N.m/rad", 0.0, 2000.0),
    ("amortissement", "lecture", "N.m.s/rad", 0.0, 200.0),
    ("limite_basse", "lecture", "rad", -6.5, 0.0),
    ("limite_haute", "lecture", "rad", 0.0, 6.5),
    ("vitesse_cible", "lecture", "rad/s", -30.0, 30.0),
    ("puissance", "lecture", "W", -500.0, 500.0),
    ("friction", "lecture", "N.m", 0.0, 80.0),
    ("usure", "lecture", "0..1", 0.0, 1.0),
    ("duree_vie", "lecture", "h", 0.0, 100_000.0),
    ("cycles", "lecture", "count", 0.0, 1_000_000_000.0),
    ("code_defaut", "lecture", "code", 0.0, 255.0),
    ("mode", "lecture", "mode", 0.0, 8.0),
    ("priorite", "lecture", "0..9", 0.0, 9.0),
    ("butee_basse", "lecture", "rad", -6.5, 0.0),
    ("butee_haute", "lecture", "rad", 0.0, 6.5),
    ("calibration_zero", "lecture", "rad", -6.5, 6.5),
    ("gain_p", "lecture", "N.m/rad", 0.0, 2000.0),
    ("gain_i", "lecture", "N.m/rad.s", 0.0, 500.0),
    ("gain_d", "lecture", "N.m.s/rad", 0.0, 200.0),
    ("couple_max", "lecture", "N.m", 0.0, 250.0),
)
assert len(MOTOR_CHANNELS) == 32

AUDIO_NAMES = (
    ("audio_gauche", "canal audio gauche"),
    ("audio_droite", "canal audio droit"),
    ("audio_avant", "canal audio frontal"),
    ("audio_ambiance", "canal audio d'ambiance"),
)
BALANCE_NAMES = (
    ("balance_roulis_deg", "roulis du bassin", "deg", -90.0, 90.0),
    ("balance_tangage_deg", "tangage du bassin", "deg", -90.0, 90.0),
    ("balance_lacet_deg", "lacet du bassin", "deg", -180.0, 180.0),
    ("balance_hauteur_m", "hauteur du bassin", "m", 0.0, 2.0),
    ("balance_vitesse_x", "vitesse avant", "m/s", -5.0, 5.0),
    ("balance_vitesse_y", "vitesse laterale", "m/s", -5.0, 5.0),
    ("balance_appui_gauche", "appui pied gauche", "0..1", 0.0, 1.0),
    ("balance_appui_droit", "appui pied droit", "0..1", 0.0, 1.0),
    ("balance_centre_pression_x", "centre de pression avant", "m", -1.0, 1.0),
    ("balance_marge_m", "marge de stabilite", "m", -1.0, 1.0),
)
TEXT_SLOTS = 1024
FACES = (("avant", (1.0, 0.0, 0.0)), ("arriere", (-1.0, 0.0, 0.0)),
         ("gauche", (0.0, 1.0, 0.0)), ("droite", (0.0, -1.0, 0.0)))


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha(value: Any) -> str:
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value)).hexdigest()


def _surface_box(part) -> tuple[float, float, float]:
    """Bounding box extents of a part, used to place named surface taxels."""
    kind, size = part.kind, part.size
    if kind == "box":
        return (float(size[0]), float(size[1]), float(size[2]))
    if kind == "sphere":
        r = float(size[0])
        return (r, r, r)
    if kind == "cylinder":
        return (float(size[0]), float(size[0]), float(size[1]))
    # capsule: radius + half-length along local z
    r, half = float(size[0]), float(size[1])
    return (r, r, half + r)


def _surface_area(part) -> float:
    dx, dy, dz = _surface_box(part)
    return 8.0 * (dx * dy + dy * dz + dz * dx)  # full box area (half extents)


def _allocate(total: int, weights: list[float], minimum: int = 32) -> list[int]:
    """Largest-remainder allocation with a floor, exactly ``total``."""
    count = len(weights)
    weight_sum = sum(weights) or 1.0
    shares = [total * weight / weight_sum for weight in weights]
    out = [max(minimum, int(math.floor(share))) for share in shares]
    while sum(out) > total:
        index = max(range(count), key=lambda i: out[i])
        if out[index] <= minimum:
            break
        out[index] -= 1
    while sum(out) < total:
        remainders = sorted(range(count), key=lambda i: (shares[i] - math.floor(shares[i])), reverse=True)
        out[remainders[sum(out) % count]] += 1
    return out


def _face_areas(part) -> list[float]:
    dx, dy, dz = _surface_box(part)
    return [4.0 * dy * dz, 4.0 * dy * dz, 4.0 * dx * dz, 4.0 * dx * dz]


def _taxels_for_part(part, count: int, start_index: int) -> tuple[list[dict], list[tuple[int, int]]]:
    """Place exactly ``count`` named taxels on the four faces of one part."""
    face_counts = _allocate(count, _face_areas(part), minimum=8)
    dx, dy, dz = _surface_box(part)
    ox, oy, oz = part.geom_local
    rows: list[dict] = []
    ranges: list[tuple[int, int]] = []
    index = start_index
    for (face, normal), face_count in zip(FACES, face_counts):
        if face_count <= 0:
            ranges.append((index, 0))
            continue
        if face in ("avant", "arriere"):
            width, height = 2.0 * dy, 2.0 * dz
            base = (dx if face == "avant" else -dx, 0.0, 0.0)
        else:
            width, height = 2.0 * dx, 2.0 * dz
            base = (0.0, dy if face == "gauche" else -dy, 0.0)
        nu = max(1, int(round(math.sqrt(face_count * max(width, 1e-6) / max(height, 1e-6)))))
        nv = max(1, int(math.ceil(face_count / nu)))
        zone = f"{part.name}_{face}"
        first = index
        for cell in range(face_count):
            u = cell % nu
            v = cell // nu
            fu = (u + 0.5) / nu
            fv = (v + 0.5) / nv
            px = ox + base[0] + (-width / 2.0 + fu * width if base[0] == 0.0 else 0.0)
            py = oy + base[1] + (-width / 2.0 + fu * width if base[1] == 0.0 else 0.0)
            pz = oz + base[2] + (-height / 2.0 + fv * height)
            rows.append(
                {
                    "id": f"t{index:05d}",
                    "nom": f"toucher.{part.name}.{face}.{u}_{v}",
                    "type": "toucher",
                    "segment": part.name,
                    "axe_ou_zone": zone,
                    "zone": zone,
                    "face": face,
                    "min": 0.0,
                    "max": 1.0,
                    "unite": "pression",
                    "position": [round(px, 6), round(py, 6), round(pz, 6)],
                    "normale": list(normal),
                }
            )
            index += 1
        ranges.append((first, index - first))
    return rows, ranges


def _video_patches() -> list[dict]:
    """Twenty named patches of the 24x24 head view (5 columns x 4 rows)."""
    rows = []
    for row in range(4):
        for col in range(5):
            x0 = int(round(col * 24 / 5))
            x1 = int(round((col + 1) * 24 / 5))
            y0 = int(round(row * 24 / 4))
            y1 = int(round((row + 1) * 24 / 4))
            rows.append(
                {
                    "id": f"v{row * 5 + col:03d}",
                    "nom": f"video.{['haut', 'mi_haut', 'mi_bas', 'bas'][row]}.{['gauche', 'centre_gauche', 'centre', 'centre_droit', 'droite'][col]}",
                    "type": "video",
                    "segment": "camera_tete",
                    "axe_ou_zone": f"x{x0}-{x1}_y{y0}-{y1}",
                    "min": 0.0,
                    "max": 255.0,
                    "unite": "niveau_gris",
                    "patch": [x0, y0, x1, y1],
                }
            )
    return rows


def build_table(spec: BodySpec, text_tokens: list[str] | None = None) -> dict[str, Any]:
    """Build one deterministic table.  No timestamp enters the hash."""
    entries: dict[str, dict[str, Any]] = {}
    motor_rows: list[dict] = []
    index = 0
    for joint_index, joint in enumerate(spec.joints):
        for channel, mode, unit, low, high in MOTOR_CHANNELS:
            index += 1
            row = {
                "id": f"e{index:05d}",
                "nom": f"moteur.{joint.name}.{channel}",
                "type": "moteur",
                "segment": joint.part,
                "articulation": joint.name,
                "axe_ou_zone": joint.axis,
                "canal": channel,
                "mode": mode,
                "commande": bool(channel == "cible"),
                "min": round(float(low if channel != "cible" else max(joint.low, -1.0)), 6),
                "max": round(float(high if channel != "cible" else min(joint.high, 1.0)), 6),
                "unite": unit,
                "index_articulation": joint_index,
            }
            entries[row["id"]] = row
            motor_rows.append(row)
    touch_rows: list[dict] = []
    zone_meta: dict[str, dict[str, Any]] = {}
    touch_index = 0
    weights = [max(1.0, _surface_area(part)) for part in spec.parts]
    allocation = _allocate(TOUCH_TARGET, weights, minimum=64)
    for part, count in zip(spec.parts, allocation):
        rows, ranges = _taxels_for_part(part, count, touch_index)
        touch_index += count
        touch_rows.extend(rows)
        for row in rows:
            entries[row["id"]] = row
            zone = row["zone"]
            if zone not in zone_meta:
                zone_meta[zone] = {"zone": zone, "segment": part.name, "face": row["face"], "first": int(row["id"][1:]), "count": 0}
            zone_meta[zone]["count"] += 1
    if len(touch_rows) != TOUCH_TARGET:
        raise RuntimeError(f"toucher : {len(touch_rows)} au lieu de {TOUCH_TARGET}")
    audio = []
    for index, (name, label) in enumerate(AUDIO_NAMES):
        row = {"id": f"a{index:03d}", "nom": f"audio.{name}", "type": "audio", "segment": "oreilles",
               "axe_ou_zone": name, "min": 0.0, "max": 1.0, "unite": "amplitude", "label": label}
        entries[row["id"]] = row
        audio.append(row)
    video = _video_patches()
    for row in video:
        entries[row["id"]] = row
    text = []
    tokens = list(text_tokens or [])
    for index in range(TEXT_SLOTS):
        token = tokens[index] if index < len(tokens) else ""
        row = {
            "id": f"x{index:04d}",
            "nom": f"texte.{index:04d}",
            "type": "texte",
            "segment": "langage",
            "axe_ou_zone": f"jeton_{index}",
            "min": 0.0,
            "max": 4096.0,
            "unite": "occurrences",
            "jeton": token,
        }
        entries[row["id"]] = row
        text.append(row)
    smell = {"id": "o000", "nom": "odorat.air", "type": "odorat", "segment": "nez",
             "axe_ou_zone": "air", "min": 0.0, "max": 1.0, "unite": "concentration"}
    entries[smell["id"]] = smell
    balance = []
    for index, (name, label, unit, low, high) in enumerate(BALANCE_NAMES):
        row = {"id": f"b{index:03d}", "nom": f"balance.{name}", "type": "equilibre",
               "segment": "bassin", "axe_ou_zone": name, "min": low, "max": high,
               "unite": unit, "label": label}
        entries[row["id"]] = row
        balance.append(row)
    table = {
        "schema": SCHEMA,
        "body": spec.key,
        "label": spec.label,
        "family": spec.family,
        "source": spec.notes,
        "counts": {
            "moteur": sum(1 for row in entries.values() if row["type"] == "moteur"),
            "toucher": sum(1 for row in entries.values() if row["type"] == "toucher"),
            "audio": len(audio),
            "video": len(video),
            "texte": len(text),
            "odorat": 1,
            "equilibre": len(balance),
            "total": len(entries),
        },
        "targets": {"moteur": 600, "toucher": 20_000, "audio": 4, "video": 20,
                    "texte": 1_000, "odorat": 1, "equilibre": 10},
        "joints": [
            {"name": joint.name, "mujoco": joint.mujoco, "part": joint.part, "axis": joint.axis,
             "min": joint.low, "max": joint.high, "home": joint.home}
            for joint in spec.joints
        ],
        "parts": [
            {"name": part.name, "mujoco": part.mujoco, "parent": part.parent, "kind": part.kind,
             "size": list(part.size), "local": list(part.local), "geom_local": list(part.geom_local),
             "geom_euler": list(part.geom_euler), "mass": part.mass}
            for part in spec.parts
        ],
        "zones": zone_meta,
        "entries": entries,
        "hash": "",
    }
    table["hash"] = sha({key: value for key, value in table.items() if key != "hash"})
    return table


def table_path(key: str) -> Path:
    return BODIES_DIR / key / "corps.json"


def summary(table: dict[str, Any]) -> dict[str, Any]:
    return {
        "body": table["body"],
        "label": table["label"],
        "hash": table["hash"],
        "counts": table["counts"],
        "targets": table["targets"],
        "zones": len(table["zones"]),
        "motor_commandable": sum(1 for row in table["entries"].values() if row.get("commande")),
    }


def save_table(table: dict[str, Any], *, path: Path | None = None) -> dict[str, Any]:
    path = path or table_path(table["body"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(table, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    compressed = path.with_suffix(".json.zlib")
    compressed.write_bytes(zlib.compress(path.read_bytes(), 6))
    return {"path": str(path), "bytes": path.stat().st_size, "compressed_bytes": compressed.stat().st_size,
            "hash": table["hash"]}


def load_table(key: str) -> dict[str, Any]:
    path = table_path(key)
    if not path.exists():
        raise FileNotFoundError(f"table absente : {path}")
    table = json.loads(path.read_text(encoding="utf-8"))
    if table.get("schema") != SCHEMA:
        raise ValueError(f"schéma de table inconnu : {table.get('schema')}")
    actual = sha({name: value for name, value in table.items() if name != "hash"})
    if actual != table.get("hash"):
        raise ValueError(f"hash de table invalide pour {key} : un octet a changé")
    return table


def token(table: dict[str, Any], entry_id: str, value: float) -> list:
    """A2: every value is one addressable [type, id, value] token."""
    row = table["entries"].get(entry_id)
    if row is None:
        raise KeyError(f"entrée inconnue : {entry_id}")
    return [row["type"], entry_id, round(float(value), 6)]


def encode(table: dict[str, Any], values: dict[str, float]) -> list[list]:
    return [token(table, entry_id, value) for entry_id, value in values.items()]


class TouchReader:
    """A3: read the 20 000 taxels hierarchically.

    The brain first receives one value per named zone (72 zones on the biped).
    It descends to the individual taxels only for zones above ``threshold``.
    The cost before/after is measured, not guessed.
    """

    def __init__(self, table: dict[str, Any], threshold: float = 0.05) -> None:
        self.table = table
        self.threshold = float(threshold)
        self.rows = [row for row in table["entries"].values() if row["type"] == "toucher"]
        self.ids = [row["id"] for row in self.rows]
        self.types = [row["type"] for row in self.rows]
        self.zones = table["zones"]
        self.zone_names = list(self.zones)
        self.zone_slice = {name: (int(meta["first"]), int(meta["count"])) for name, meta in self.zones.items()}
        self.zone_first = [int(meta["first"]) for meta in self.zones.values()]
        self.zone_count = [int(meta["count"]) for meta in self.zones.values()]
        self.position = [row["position"] for row in self.rows]
        self.segment = [row["segment"] for row in self.rows]
        self.before_bytes = len(json.dumps([["toucher", entry_id, 0.0] for entry_id in self.ids], separators=(",", ":")))

    def zone_values(self, touch: list[float] | Any) -> list[float]:
        values = []
        for first, count in zip(self.zone_first, self.zone_count):
            window = touch[first:first + count]
            values.append(float(max(window)) if window else 0.0)
        return values

    def read(self, touch: list[float] | Any) -> dict[str, Any]:
        zones = self.zone_values(touch)
        active = [name for name, value in zip(self.zone_names, zones) if value >= self.threshold]
        taxels: list[list] = []
        for name in active:
            first, count = self.zone_slice[name]
            for index in range(first, first + count):
                value = float(touch[index])
                if value > 0.0:
                    taxels.append([self.types[index], self.ids[index], round(value, 6)])
        zone_tokens = [["toucher_zone", name, round(value, 6)] for name, value in zip(self.zone_names, zones)]
        return {
            "zones": zone_tokens,
            "active_zones": active,
            "taxels": taxels,
            "tokens": len(zone_tokens) + len(taxels),
            "zone_tokens": len(zone_tokens),
            "taxel_tokens": len(taxels),
            "full_tokens": len(self.ids),
        }

    def cost(self, touch: list[float] | Any) -> dict[str, Any]:
        result = self.read(touch)
        after_bytes = len(json.dumps(result["zones"] + result["taxels"], separators=(",", ":")))
        return {
            **{key: result[key] for key in ("tokens", "zone_tokens", "taxel_tokens", "full_tokens", "active_zones")},
            "before_tokens": result["full_tokens"],
            "before_bytes_estimate": self.before_bytes,
            "after_bytes": after_bytes,
            "saved_ratio": round(1.0 - result["tokens"] / result["full_tokens"], 6),
        }

    def discriminate(self, touch: list[float] | Any) -> dict[str, Any]:
        """Which zone owns the strongest taxel, and is that the true zone?"""
        values = list(touch)
        if not values:
            return {"ok": False, "reason": "toucher vide"}
        index = max(range(len(values)), key=lambda i: values[i])
        value = float(values[index])
        expected = self.rows[index]["zone"]
        found = None
        best = -1.0
        for name, (first, count) in self.zone_slice.items():
            peak = float(max(values[first:first + count])) if count else 0.0
            if peak > best:
                best, found = peak, name
        return {"ok": value > 0.0 and found == expected, "expected": expected, "found": found,
                "peak": round(value, 6), "zone_peak": round(best, 6)}


def video_values(table: dict[str, Any], frame: list[int] | Any, size: int = 24) -> dict[str, float]:
    """Twenty named means over the real 24x24 head frame."""
    values = {}
    for row in table["entries"].values():
        if row["type"] != "video":
            continue
        x0, y0, x1, y1 = row["patch"]
        total = 0.0
        count = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                index = y * size + x
                if 0 <= index < len(frame):
                    total += float(frame[index])
                    count += 1
        values[row["id"]] = total / max(1, count)
    return values


def touch_geometry(table: dict[str, Any]) -> dict[str, Any]:
    """Per-part taxel positions, aligned with the table row order."""
    geometry: dict[str, Any] = {"parts": {}, "ids": [], "zones": table["zones"]}
    for row in table["entries"].values():
        if row["type"] != "toucher":
            continue
        segment = row["segment"]
        geometry["parts"].setdefault(segment, {"first": len(geometry["ids"]), "positions": [], "ids": []})
        geometry["parts"][segment]["positions"].append(row["position"])
        geometry["parts"][segment]["ids"].append(row["id"])
        geometry["ids"].append(row["id"])
    return geometry
