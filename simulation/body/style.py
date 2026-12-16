"""C2/C3/C6 — local glTF 2.0 style, built from geometry only.

The body .glb is a node tree that mirrors the MJCF segments (one bone node per
named segment, zero orphan).  The decor .glb is a richer open scene: ground,
trees, rocks, columns and lanterns, plus a sky and a sun.  Both are generated
here, from boxes, spheres and capsules; no downloaded asset, no texture, no
learned model.

A style change only changes material colours and the decor palette.  The body
geometry, the table, the joints and every matter hash stay identical.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

from .spec import BodySpec, STYLES, styled_palette

ROOT = Path(__file__).resolve().parents[2]
STYLE_DIR = ROOT / "simulation" / "robot3d" / "assets" / "styles"


def _hex(value: str) -> tuple[float, float, float]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _rotation(euler: tuple[float, float, float]) -> np.ndarray:
    x, y, z = (float(v) for v in euler)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rz @ ry @ rx


@dataclass
class Mesh:
    positions: np.ndarray
    normals: np.ndarray
    indices: np.ndarray

    def __post_init__(self) -> None:
        self.positions = np.asarray(self.positions, dtype=np.float64).reshape(-1, 3)
        self.normals = np.asarray(self.normals, dtype=np.float64).reshape(-1, 3)
        self.indices = np.asarray(self.indices, dtype=np.uint32).reshape(-1)

    def transformed(self, rotation: np.ndarray, centre: tuple[float, float, float]) -> "Mesh":
        positions = self.positions @ rotation.T + np.asarray(centre)
        normals = self.normals @ rotation.T
        return Mesh(positions, normals, self.indices)


def box_mesh(half: tuple[float, float, float]) -> Mesh:
    x, y, z = half
    faces = [
        ((1, 0, 0), [(x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)]),
        ((-1, 0, 0), [(-x, y, -z), (-x, -y, -z), (-x, -y, z), (-x, y, z)]),
        ((0, 1, 0), [(x, y, -z), (-x, y, -z), (-x, y, z), (x, y, z)]),
        ((0, -1, 0), [(-x, -y, -z), (x, -y, -z), (x, -y, z), (-x, -y, z)]),
        ((0, 0, 1), [(-x, y, z), (x, y, z), (x, -y, z), (-x, -y, z)]),
        ((0, 0, -1), [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z)]),
    ]
    positions, normals, indices = [], [], []
    for normal, corners in faces:
        base = len(positions)
        positions.extend(corners)
        normals.extend([normal] * 4)
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return Mesh(np.asarray(positions, dtype=np.float64), np.asarray(normals, dtype=np.float64),
                np.asarray(indices, dtype=np.uint32))


def sphere_mesh(radius: float, rings: int = 8, segments: int = 14) -> Mesh:
    positions, normals, indices = [0.0, 0.0, radius], [0.0, 0.0, 1.0], []
    for ring in range(1, rings):
        phi = math.pi * ring / rings
        z = radius * math.cos(phi)
        r = radius * math.sin(phi)
        for segment in range(segments):
            theta = 2.0 * math.pi * segment / segments
            positions.extend([r * math.cos(theta), r * math.sin(theta), z])
            normals.extend([math.cos(theta) * math.sin(phi), math.sin(theta) * math.sin(phi), math.cos(phi)])
    bottom = len(positions) // 3
    positions.extend([0.0, 0.0, -radius])
    normals.extend([0.0, 0.0, -1.0])
    for segment in range(segments):
        nxt = (segment + 1) % segments
        indices.extend([0, 1 + segment, 1 + nxt])
    for ring in range(rings - 2):
        first = 1 + ring * segments
        second = first + segments
        for segment in range(segments):
            nxt = (segment + 1) % segments
            indices.extend([first + segment, second + segment, second + nxt,
                            first + segment, second + nxt, first + nxt])
    last = 1 + (rings - 2) * segments
    for segment in range(segments):
        nxt = (segment + 1) % segments
        indices.extend([last + segment, bottom, last + nxt])
    return Mesh(np.asarray(positions, dtype=np.float64), np.asarray(normals, dtype=np.float64),
                np.asarray(indices, dtype=np.uint32))


def capsule_mesh(radius: float, half: float, rings: int = 7, segments: int = 14) -> Mesh:
    """Capsule along local Z, cylindrical part of length 2*half."""
    positions, normals = [], []
    ring_rows = []
    # bottom hemisphere: phi -pi/2 .. 0
    for ring in range(rings):
        phi = -math.pi / 2.0 + (math.pi / 2.0) * ring / max(1, rings - 1)
        z = -half + radius * math.sin(phi)
        r = radius * math.cos(phi)
        row = []
        for segment in range(segments):
            theta = 2.0 * math.pi * segment / segments
            row.append(len(positions) // 3)
            positions.extend([r * math.cos(theta), r * math.sin(theta), z])
            normals.extend([math.cos(theta) * math.cos(phi), math.sin(theta) * math.cos(phi), math.sin(phi)])
        ring_rows.append(row)
    # top hemisphere: phi 0 .. pi/2
    for ring in range(rings):
        phi = (math.pi / 2.0) * ring / max(1, rings - 1)
        z = half + radius * math.sin(phi)
        r = radius * math.cos(phi)
        row = []
        for segment in range(segments):
            theta = 2.0 * math.pi * segment / segments
            row.append(len(positions) // 3)
            positions.extend([r * math.cos(theta), r * math.sin(theta), z])
            normals.extend([math.cos(theta) * math.cos(phi), math.sin(theta) * math.cos(phi), math.sin(phi)])
        ring_rows.append(row)
    indices = []
    for a, b in zip(ring_rows, ring_rows[1:]):
        for segment in range(segments):
            nxt = (segment + 1) % segments
            indices.extend([a[segment], b[segment], b[nxt], a[segment], b[nxt], a[nxt]])
    return Mesh(np.asarray(positions, dtype=np.float64), np.asarray(normals, dtype=np.float64),
                np.asarray(indices, dtype=np.uint32))


def cylinder_mesh(radius: float, half: float, segments: int = 18) -> Mesh:
    positions, normals, indices = [], [], []
    for z, nz in ((-half, -0.0), (half, 0.0)):
        for segment in range(segments):
            theta = 2.0 * math.pi * segment / segments
            positions.extend([radius * math.cos(theta), radius * math.sin(theta), z])
            normals.extend([math.cos(theta), math.sin(theta), nz])
    for segment in range(segments):
        nxt = (segment + 1) % segments
        indices.extend([segment, segments + segment, segments + nxt,
                        segment, segments + nxt, nxt])
    for z, normal, flip in ((-half, (0, 0, -1), True), (half, (0, 0, 1), False)):
        centre = len(positions) // 3
        positions.extend([0.0, 0.0, z])
        normals.extend(normal)
        ring = []
        for segment in range(segments):
            theta = 2.0 * math.pi * segment / segments
            ring.append(len(positions) // 3)
            positions.extend([radius * math.cos(theta), radius * math.sin(theta), z])
            normals.extend(normal)
        for segment in range(segments):
            nxt = (segment + 1) % segments
            indices.extend([centre, ring[segment], ring[nxt]] if not flip else [centre, ring[nxt], ring[segment]])
    return Mesh(np.asarray(positions, dtype=np.float64), np.asarray(normals, dtype=np.float64),
                np.asarray(indices, dtype=np.uint32))


class GLB:
    def __init__(self) -> None:
        self.binary = bytearray()
        self.buffer_views: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []
        self.meshes: list[dict[str, Any]] = []
        self.materials: list[dict[str, Any]] = []
        self.nodes: list[dict[str, Any]] = []
        self.extensions_used: set[str] = set()
        self.extensions: dict[str, Any] = {}

    def material(self, colour: str, *, emissive: bool = False, unlit: bool = False) -> int:
        rgb = _hex(colour)
        material: dict[str, Any] = {
            "name": f"mat_{len(self.materials)}",
            "pbrMetallicRoughness": {
                "baseColorFactor": [rgb[0], rgb[1], rgb[2], 1.0],
                "metallicFactor": 0.05,
                "roughnessFactor": 0.62,
            },
            "doubleSided": True,
        }
        if emissive:
            material["emissiveFactor"] = [rgb[0], rgb[1], rgb[2]]
        if unlit:
            material["extensions"] = {"KHR_materials_unlit": {}}
            self.extensions_used.add("KHR_materials_unlit")
        self.materials.append(material)
        return len(self.materials) - 1

    def _view(self, data: bytes, target: int) -> int:
        while len(self.binary) % 4:
            self.binary.append(0)
        offset = len(self.binary)
        self.binary.extend(data)
        self.buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        return len(self.buffer_views) - 1

    def mesh(self, name: str, mesh: Mesh, material: int) -> int:
        positions = np.asarray(mesh.positions, dtype=np.float32).reshape(-1)
        normals = np.asarray(mesh.normals, dtype=np.float32).reshape(-1)
        indices = np.asarray(mesh.indices, dtype=np.uint32).reshape(-1)
        view_p = self._view(positions.tobytes(), 34962)
        view_n = self._view(normals.tobytes(), 34962)
        view_i = self._view(indices.tobytes(), 34963)
        self.accessors.append({"bufferView": view_p, "componentType": 5126, "count": len(positions) // 3,
                               "type": "VEC3", "min": [float(np.min(mesh.positions[:, i])) for i in range(3)],
                               "max": [float(np.max(mesh.positions[:, i])) for i in range(3)]})
        accessor_p = len(self.accessors) - 1
        self.accessors.append({"bufferView": view_n, "componentType": 5126, "count": len(normals) // 3, "type": "VEC3"})
        accessor_n = len(self.accessors) - 1
        self.accessors.append({"bufferView": view_i, "componentType": 5125, "count": len(indices), "type": "SCALAR"})
        accessor_i = len(self.accessors) - 1
        self.meshes.append({"name": name, "primitives": [{
            "attributes": {"POSITION": accessor_p, "NORMAL": accessor_n},
            "indices": accessor_i, "material": material, "mode": 4,
        }]})
        return len(self.meshes) - 1

    def node(self, name: str, *, translation=(0, 0, 0), rotation=(0, 0, 0, 1), mesh=None,
             children=None, extras=None, light=None) -> int:
        node: dict[str, Any] = {"name": name, "translation": [round(float(v), 6) for v in translation],
                                "rotation": [round(float(v), 6) for v in rotation]}
        if mesh is not None:
            node["mesh"] = int(mesh)
        if children:
            node["children"] = [int(v) for v in children]
        if extras:
            node["extras"] = extras
        if light is not None:
            node["extensions"] = {"KHR_lights_punctual": {"light": int(light)}}
        self.nodes.append(node)
        return len(self.nodes) - 1

    def build(self, scene_nodes: list[int], *, name: str, extras: dict[str, Any] | None = None) -> bytes:
        if self.extensions_used:
            self.extensions["KHR_lights_punctual"] = self.extensions.get("KHR_lights_punctual", {})
        payload = {
            "asset": {"version": "2.0", "generator": "Numenia S46 local geometry (0 asset téléchargé)"},
            "scene": 0,
            "scenes": [{"name": name, "nodes": scene_nodes}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "materials": self.materials,
            "accessors": self.accessors,
            "bufferViews": self.buffer_views,
            "buffers": [{"byteLength": len(self.binary)}],
        }
        if extras:
            payload["extras"] = extras
        if self.extensions_used:
            payload["extensionsUsed"] = sorted(self.extensions_used)
            payload["extensions"] = self.extensions
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        while len(body) % 4:
            body += b" "
        binary = bytes(self.binary)
        while len(binary) % 4:
            binary += b"\x00"
        total = 12 + 8 + len(body) + 8 + len(binary)
        return b"".join([
            struct.pack("<III", 0x46546C67, 2, total),
            struct.pack("<II", len(body), 0x4E4F534A), body,
            struct.pack("<II", len(binary), 0x004E4942), binary,
        ])


def _part_mesh(part) -> Mesh:
    if part.kind == "box":
        mesh = box_mesh(tuple(float(v) for v in part.size))
    elif part.kind == "sphere":
        mesh = sphere_mesh(float(part.size[0]))
    elif part.kind == "cylinder":
        mesh = cylinder_mesh(float(part.size[0]), float(part.size[1]))
    elif part.kind == "capsule":
        mesh = capsule_mesh(float(part.size[0]), float(part.size[1]))
    else:
        raise ValueError(f"forme inconnue : {part.kind}")
    return mesh.transformed(_rotation(part.geom_euler), part.geom_local)


def build_body_glb(spec: BodySpec, style: str = "ambre") -> tuple[bytes, dict[str, Any]]:
    palette = styled_palette(spec, style)
    model = mujoco.MjModel.from_xml_string(spec.xml("flat"))
    glb = GLB()
    materials = {part.name: glb.material(palette.get(part.name, "#b08a46")) for part in spec.parts}
    node_id: dict[str, int] = {}
    children: dict[str, list[str]] = {part.name: [] for part in spec.parts}
    for part in spec.parts:
        if part.parent:
            children[part.parent].append(part.name)
    for part in spec.parts:
        body_id = model.body(part.mujoco).id
        translation = [float(v) for v in model.body_pos[body_id]]
        quat = [float(v) for v in model.body_quat[body_id]]
        rotation = [quat[1], quat[2], quat[3], quat[0]]
        mesh_index = glb.mesh(f"mesh_{part.name}", _part_mesh(part), materials[part.name])
        node_id[part.name] = glb.node(
            part.name, translation=translation, rotation=rotation, mesh=mesh_index,
            extras={"role": "bone", "part": part.name, "mjcf": part.mujoco, "body": spec.key},
        )
    for part in spec.parts:
        index = node_id[part.name]
        if children[part.name]:
            glb.nodes[index]["children"] = [node_id[child] for child in children[part.name]]
    roots = [node_id[part.name] for part in spec.parts if part.parent is None]
    if len(roots) != 1:
        raise RuntimeError(f"le corps {spec.key} doit avoir un seul segment racine, trouvé {roots}")
    data = glb.build(roots, name=f"numenia_{spec.key}_{style}",
                     extras={"body": spec.key, "style": style, "segments": [part.name for part in spec.parts],
                             "source": "géométrie locale S46, aucun maillage importé"})
    mapping = {
        "schema": "numenia.s46.mapping/1",
        "body": spec.key,
        "style": style,
        "root": spec.root,
        "segments": {
            part.name: {
                "node": node_id[part.name],
                "node_name": part.name,
                "parent": part.parent,
                "mjcf": part.mujoco,
                "children": children[part.name],
                "mesh": f"mesh_{part.name}",
            }
            for part in spec.parts
        },
        "node_count": len(glb.nodes),
        "bone_nodes": len(node_id),
        "orphans": [],
        "missing": [],
    }
    mapping["hash"] = hashlib.sha256(json.dumps({key: value for key, value in mapping.items() if key != "hash"},
                                                sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return data, mapping


def check_mapping(spec: BodySpec, mapping: dict[str, Any], glb_json: dict[str, Any]) -> dict[str, Any]:
    nodes = glb_json.get("nodes", [])
    bone_nodes = {index: node for index, node in enumerate(nodes) if (node.get("extras") or {}).get("role") == "bone"}
    declared = mapping.get("segments", {})
    missing = [part.name for part in spec.parts if part.name not in declared]
    orphan_nodes = [node.get("name") for index, node in bone_nodes.items() if (node.get("extras") or {}).get("part") not in declared]
    bad_parent = []
    for name, row in declared.items():
        part = spec.part(name)
        if row.get("parent") != part.parent:
            bad_parent.append(name)
        if row.get("node") not in bone_nodes:
            missing.append(name)
    return {
        "ok": bool(not missing and not orphan_nodes and not bad_parent and len(declared) == len(spec.parts)),
        "segments": len(declared),
        "bone_nodes": len(bone_nodes),
        "missing": sorted(set(missing)),
        "orphan_nodes": orphan_nodes,
        "bad_parent": bad_parent,
        "zero_orphan": bool(not orphan_nodes),
    }


def build_decor_glb(style: str = "ambre") -> bytes:
    theme = STYLES[style]
    glb = GLB()
    ground = glb.material(theme["ground"])
    bark = glb.material("#5b4026" if style == "ambre" else "#3d4a58")
    leaf = glb.material("#3f7a4c" if style == "ambre" else "#4d6f8a")
    rock = glb.material("#767468" if style == "ambre" else "#67707c")
    stone = glb.material("#9b8f78" if style == "ambre" else "#87919e")
    sky = glb.material(theme["sky"], unlit=True)
    sun_mat = glb.material("#fff0c8" if style == "ambre" else "#e8f4ff", emissive=True, unlit=True)
    lantern = glb.material("#ffcf7a" if style == "ambre" else "#bfe0ff", emissive=True, unlit=True)
    mesh_ground = glb.mesh("mesh_sol", box_mesh((30.0, 30.0, 0.05)), ground)
    glb.node("decor.sol", translation=(0, 0, -0.05), mesh=mesh_ground, extras={"role": "decor", "part": "sol"})
    mesh_trunk = glb.mesh("mesh_tronc", cylinder_mesh(0.12, 0.75), bark)
    mesh_leaf = glb.mesh("mesh_feuillage", sphere_mesh(0.95, rings=7, segments=12), leaf)
    mesh_rock = glb.mesh("mesh_rocher", sphere_mesh(0.55, rings=5, segments=8), rock)
    mesh_stone = glb.mesh("mesh_colonne", cylinder_mesh(0.26, 1.25), stone)
    mesh_lantern = glb.mesh("mesh_lanterne", sphere_mesh(0.13, rings=5, segments=8), lantern)
    mesh_pole = glb.mesh("mesh_matelot", cylinder_mesh(0.035, 1.0), bark)
    for index in range(10):
        angle = 2.0 * math.pi * index / 10.0 + 0.21
        radius = 5.6 + 0.7 * (index % 3)
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        glb.node(f"decor.arbre.{index}", translation=(x, y, 0.0), mesh=mesh_trunk, extras={"role": "decor", "part": "arbre"})
        glb.node(f"decor.feuillage.{index}", translation=(x, y, 1.55 + 0.15 * (index % 2)), mesh=mesh_leaf, extras={"role": "decor", "part": "feuillage"})
    for index in range(8):
        angle = 2.0 * math.pi * (index + 0.5) / 8.0
        radius = 4.2 + 0.5 * (index % 2)
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        glb.node(f"decor.rocher.{index}", translation=(x, y, 0.38), mesh=mesh_rock, extras={"role": "decor", "part": "rocher"})
    for index, (x, y) in enumerate(((-4.2, 3.2), (4.2, 3.2), (-4.2, -3.2), (4.2, -3.2))):
        glb.node(f"decor.colonne.{index}", translation=(x, y, 1.25), mesh=mesh_stone, extras={"role": "decor", "part": "colonne"})
    for index in range(6):
        angle = 2.0 * math.pi * index / 6.0 + 0.4
        x, y = 3.6 * math.cos(angle), 3.6 * math.sin(angle)
        glb.node(f"decor.matelot.{index}", translation=(x, y, 1.0), mesh=mesh_pole, extras={"role": "decor", "part": "mat"})
        glb.node(f"decor.lanterne.{index}", translation=(x, y, 2.05), mesh=mesh_lantern, extras={"role": "decor", "part": "lanterne"})
    sky_mesh = glb.mesh("mesh_ciel", sphere_mesh(38.0, rings=8, segments=20), sky)
    glb.node("decor.ciel", translation=(0, 0, 0), mesh=sky_mesh, extras={"role": "decor", "part": "ciel"})
    sun_mesh = glb.mesh("mesh_soleil", sphere_mesh(1.1, rings=5, segments=10), sun_mat)
    glb.node("decor.soleil", translation=(20, -24, 18), mesh=sun_mesh, extras={"role": "decor", "part": "soleil"})
    glb.extensions_used.add("KHR_lights_punctual")
    glb.extensions["KHR_lights_punctual"] = {"lights": [{
        "name": "soleil", "type": "directional", "color": [1.0, 0.93, 0.78] if style == "ambre" else [0.80, 0.90, 1.0],
        "intensity": 3.2,
    }]}
    glb.node("decor.lumiere", translation=(12, -16, 20), extras={"role": "decor", "part": "lumiere"}, light=None)
    # A directional light points along the node's -Z; identity points down.
    glb.nodes[-1]["extensions"] = {"KHR_lights_punctual": {"light": 0}}
    return glb.build(list(range(len(glb.nodes))), name=f"numenia_decor_{style}",
                     extras={"style": style, "open_world": True, "walls": False,
                             "objects": 10 + 10 + 8 + 4 + 6 + 6 + 2, "source": "géométrie locale S46"})


def read_glb_json(path: str | Path) -> dict[str, Any]:
    data = Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError("ce fichier n'est pas un GLB")
    length, kind = struct.unpack("<II", data[12:20])
    if kind != 0x4E4F534A:
        raise ValueError("chunk JSON absent")
    return json.loads(data[20:20 + length].decode("utf-8").rstrip(" \x00"))


def write_style(spec: BodySpec, style: str = "ambre") -> dict[str, Any]:
    directory = STYLE_DIR / spec.key / style
    directory.mkdir(parents=True, exist_ok=True)
    body, mapping = build_body_glb(spec, style)
    decor = build_decor_glb(style)
    (directory / "body.glb").write_bytes(body)
    (directory / "decor.glb").write_bytes(decor)
    mapping_path = directory / "mapping.json"
    mapping_path.write_text(json.dumps(mapping, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
    glb_json = read_glb_json(directory / "body.glb")
    check = check_mapping(spec, mapping, glb_json)
    style_hash = hashlib.sha256(body + decor + mapping_path.read_bytes()).hexdigest()
    return {
        "body": spec.key, "style": style, "directory": str(directory.relative_to(ROOT)),
        "body_glb": {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()},
        "decor_glb": {"bytes": len(decor), "sha256": hashlib.sha256(decor).hexdigest()},
        "mapping": {"path": str(mapping_path.relative_to(ROOT)), "bytes": mapping_path.stat().st_size,
                    "sha256": hashlib.sha256(mapping_path.read_bytes()).hexdigest(), "hash": mapping["hash"]},
        "mapping_check": check,
        "style_hash": style_hash,
        "bones": len(mapping["segments"]),
        "nodes": mapping["node_count"],
    }


def style_paths(key: str, style: str) -> dict[str, Path]:
    directory = STYLE_DIR / key / style
    return {"body": directory / "body.glb", "decor": directory / "decor.glb", "mapping": directory / "mapping.json"}
