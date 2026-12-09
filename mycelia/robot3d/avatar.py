"""The human avatar from G:/avatarnyra/models, driven by the S44 joints.

The VRM file is a skinned human.  MuJoCo cannot skin a mesh, so the avatar is
split once into rigid body parts (one part per S44 body and material), posed in
a human stance with the arms down, and attached to kinematic mocap bodies.
Each frame the twenty measured joint angles drive those bodies; the physics
stays the S44 humanoid, the visible body is the real avatar.  No animation is
played: the pose is the measured simulation.
"""

from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

DEFAULT_VRM = Path("G:/avatarnyra/models/avatar.vrm")
CACHE_VERSION = 5
CACHE_ROOT = Path(tempfile.gettempdir()) / "numenia_avatar_v1"
PELVIS_HEIGHT = 0.82

# visual bone, parent, VRM humanoid bone
VISUAL_BONES = (
    ("pelvis", None, "hips"),
    ("abdomen", "pelvis", "spine"),
    ("torso", "abdomen", "chest"),
    ("chest", "torso", "upperChest"),
    ("neck", "chest", "neck"),
    ("head", "neck", "head"),
    ("upper_arm_l", "chest", "leftUpperArm"),
    ("forearm_l", "upper_arm_l", "leftLowerArm"),
    ("hand_l", "forearm_l", "leftHand"),
    ("upper_arm_r", "chest", "rightUpperArm"),
    ("forearm_r", "upper_arm_r", "rightLowerArm"),
    ("hand_r", "forearm_r", "rightHand"),
    ("thigh_l", "pelvis", "leftUpperLeg"),
    ("shin_l", "thigh_l", "leftLowerLeg"),
    ("foot_l", "shin_l", "leftFoot"),
    ("thigh_r", "pelvis", "rightUpperLeg"),
    ("shin_r", "thigh_r", "rightLowerLeg"),
    ("foot_r", "shin_r", "rightFoot"),
)

BONE_JOINTS = {
    "abdomen": (("waist_pitch", (0, 1, 0)), ("waist_yaw", (0, 0, 1))),
    "neck": (("neck_pitch", (0, 1, 0)), ("neck_yaw", (0, 0, 1))),
    "upper_arm_l": (("shoulder_pitch_l", (0, 1, 0)), ("shoulder_roll_l", (1, 0, 0))),
    "forearm_l": (("elbow_pitch_l", (0, 1, 0)),),
    "upper_arm_r": (("shoulder_pitch_r", (0, 1, 0)), ("shoulder_roll_r", (1, 0, 0))),
    "forearm_r": (("elbow_pitch_r", (0, 1, 0)),),
    "thigh_l": (("hip_yaw_l", (0, 0, 1)), ("hip_roll_l", (1, 0, 0)), ("hip_pitch_l", (0, 1, 0))),
    "shin_l": (("knee_pitch_l", (0, 1, 0)),),
    "foot_l": (("ankle_pitch_l", (0, 1, 0)),),
    "thigh_r": (("hip_yaw_r", (0, 0, 1)), ("hip_roll_r", (1, 0, 0)), ("hip_pitch_r", (0, 1, 0))),
    "shin_r": (("knee_pitch_r", (0, 1, 0)),),
    "foot_r": (("ankle_pitch_r", (0, 1, 0)),),
}

def _axis_rotation(axis, angle: float) -> np.ndarray:
    x, y, z = (float(v) for v in axis)
    c, s = math.cos(angle), math.sin(angle)
    k = 1.0 - c
    return np.array(
        [
            [c + x * x * k, x * y * k - z * s, x * z * k + y * s],
            [y * x * k + z * s, c + y * y * k, y * z * k - x * s],
            [z * x * k - y * s, z * y * k + x * s, c + z * z * k],
        ],
        dtype=np.float64,
    )


def _quat_matrix(q) -> np.ndarray:
    w, x, y, z = (float(v) for v in q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ],
        dtype=np.float64,
    )


class Glb:
    """Minimal GLB reader: JSON document, binary chunk and accessors."""

    COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

    def __init__(self, path: Path) -> None:
        raw = path.read_bytes()
        magic, version, length = struct.unpack_from("<III", raw, 0)
        if magic != 0x46546C67 or version != 2:
            raise ValueError(f"GLB invalide: {path}")
        offset = 12
        chunks = []
        while offset < length:
            size, kind = struct.unpack_from("<II", raw, offset)
            chunks.append((kind, offset + 8, size))
            offset += 8 + size
        if not chunks or chunks[0][0] != 0x4E4F534A:
            raise ValueError("chunk JSON absent")
        self.doc = json.loads(raw[chunks[0][1] : chunks[0][1] + chunks[0][2]].decode("utf-8"))
        self.bin = raw[chunks[1][1] : chunks[1][1] + chunks[1][2]] if len(chunks) > 1 else b""

    def accessor(self, index: int) -> np.ndarray:
        acc = self.doc["accessors"][index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        fmt, size = self.COMPONENT[acc["componentType"]]
        width = self.WIDTH[acc["type"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", size * width)
        count = acc["count"]
        dtype = np.dtype("<" + fmt)
        if stride == size * width:
            return np.frombuffer(self.bin, dtype=dtype, count=count * width, offset=start).reshape(count, width)
        out = np.empty((count, width), dtype=dtype)
        for i in range(count):
            out[i] = np.frombuffer(self.bin, dtype=dtype, count=width, offset=start + i * stride)
        return out

    def node_world(self) -> list[np.ndarray]:
        nodes = self.doc["nodes"]
        world: list[np.ndarray | None] = [None] * len(nodes)

        def visit(index: int, parent: np.ndarray) -> None:
            node = nodes[index]
            if "matrix" in node:
                local = np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
            else:
                t = np.array(node.get("translation", [0, 0, 0]), dtype=np.float64)
                q = node.get("rotation", [0, 0, 0, 1])
                s = np.array(node.get("scale", [1, 1, 1]), dtype=np.float64)
                local = np.eye(4)
                local[:3, :3] = _quat_matrix((q[3], q[0], q[1], q[2])) @ np.diag(s)
                local[:3, 3] = t
            world[index] = parent @ local
            for child in node.get("children", []):
                visit(child, world[index])

        for root in self.doc["scenes"][self.doc.get("scene", 0)]["nodes"]:
            visit(root, np.eye(4))
        return [w if w is not None else np.eye(4) for w in world]


def _visual_for_node(node: int, names: list[str], parent_of: dict[int, int], humanoid: dict[str, int], humanoid_visual: dict[str, str]) -> str:
    name = names[node]
    side = "l" if "_L_" in name or name.endswith("_L") else "r" if "_R_" in name or name.endswith("_R") else ""
    if "Hair" in name:
        return "head"
    if "Bust" in name:
        return "chest"
    if "Shoulder" in name:
        return "chest"
    if "UpperArm" in name:
        return f"upper_arm_{side}"
    if "LowerArm" in name:
        return f"forearm_{side}"
    if "Hand" in name or any(k in name for k in ("Thumb", "Index", "Middle", "Ring", "Little")):
        return f"hand_{side}"
    if "UpperLeg" in name:
        return f"thigh_{side}"
    if "LowerLeg" in name:
        return f"shin_{side}"
    if "Foot" in name or "Toe" in name:
        return f"foot_{side}"
    if "Hips" in name:
        return "pelvis"
    if "Spine" in name:
        return "abdomen"
    if "UpperChest" in name:
        return "chest"
    if "Chest" in name:
        return "torso"
    if "Neck" in name:
        return "neck"
    if "Head" in name or "Eye" in name or "Jaw" in name:
        return "head"
    ancestor = parent_of.get(node)
    while ancestor is not None:
        for bone, bone_node in humanoid.items():
            if bone_node == ancestor:
                return humanoid_visual[bone]
        ancestor = parent_of.get(ancestor)
    return "pelvis"


def _write_obj(path: Path, positions: np.ndarray, uvs: np.ndarray, normals: np.ndarray, faces: np.ndarray) -> None:
    with path.open("w", encoding="ascii", newline="\n") as handle:
        for p in positions:
            handle.write(f"v {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
        for uv in uvs:
            handle.write(f"vt {uv[0]:.6f} {uv[1]:.6f}\n")
        for n in normals:
            handle.write(f"vn {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n")
        for face in faces:
            handle.write("f " + " ".join(f"{int(i) + 1}/{int(i) + 1}/{int(i) + 1}" for i in face) + "\n")


def _generate(path: Path, cache: Path) -> dict[str, Any]:
    cache.mkdir(parents=True, exist_ok=True)
    glb = Glb(path)
    doc = glb.doc
    nodes = doc["nodes"]
    names = [str(node.get("name", "")) for node in nodes]
    world = glb.node_world()
    parent_of: dict[int, int] = {}
    for index, node in enumerate(nodes):
        for child in node.get("children", []):
            parent_of[child] = index

    vrm = doc["extensions"]["VRM"]
    humanoid_list = vrm["humanoid"]["humanBones"]
    humanoid = {item["bone"]: int(item["node"]) for item in humanoid_list}
    humanoid_visual = {bone: visual for visual, _parent, bone in VISUAL_BONES}

    # Base pose: the VRM is a T-pose.  Rotate each arm subtree around its
    # shoulder so the arms hang down; this is the pose the S44 body has at
    # qpos = 0.  The mesh is skinned once in this pose.
    base = {index: world[index].copy() for index in range(len(nodes))}
    children = {index: nodes[index].get("children", []) for index in range(len(nodes))}

    def subtree(index: int):
        yield index
        for child in children[index]:
            yield from subtree(child)

    for side, angle in (("left", math.pi / 2.0), ("right", -math.pi / 2.0)):
        shoulder = humanoid[f"{side}UpperArm"]
        p = world[shoulder][:3, 3]
        rotation = _axis_rotation((0, 0, 1), angle)
        transform = np.eye(4)
        transform[:3, :3] = rotation
        transform[:3, 3] = p - rotation @ p
        for node in subtree(shoulder):
            base[node] = transform @ base[node]

    # Split the skinned mesh by dominant joint and material.
    base_positions: list[np.ndarray] = []
    uvs_all: list[np.ndarray] = []
    visual_all: list[np.ndarray] = []
    triangles: list[tuple[np.ndarray, int]] = []
    offset = 0
    for node in nodes:
        if "mesh" not in node:
            continue
        skin = doc["skins"][int(node.get("skin", 0))]
        joint_nodes = [int(v) for v in skin["joints"]]
        ibm = glb.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        skin_mats = np.stack([base[joint_nodes[i]] @ ibm[i] for i in range(len(joint_nodes))])
        visual_of_joint = np.array(
            [_visual_for_node(joint_nodes[i], names, parent_of, humanoid, humanoid_visual) for i in range(len(joint_nodes))]
        )
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            pos = glb.accessor(primitive["attributes"]["POSITION"]).astype(np.float64)
            uv = glb.accessor(primitive["attributes"]["TEXCOORD_0"]).astype(np.float64)
            joints = glb.accessor(primitive["attributes"]["JOINTS_0"]).astype(np.int32)
            weights = glb.accessor(primitive["attributes"]["WEIGHTS_0"]).astype(np.float64)
            indices = glb.accessor(primitive["indices"]).astype(np.int64).reshape(-1)
            homogeneous = np.concatenate([pos, np.ones((len(pos), 1))], axis=1)
            posed = np.zeros((len(pos), 3), dtype=np.float64)
            for joint in range(len(joint_nodes)):
                mask = joints == joint
                weight = np.where(mask, weights, 0.0).sum(axis=1)
                if not np.any(weight):
                    continue
                posed += (homogeneous @ skin_mats[joint][:3, :].T) * weight[:, None]
            dominant = joints[np.arange(len(joints)), np.argmax(weights, axis=1)]
            base_positions.append(posed)
            uvs_all.append(uv)
            visual_all.append(visual_of_joint[dominant])
            triangles.append((indices.reshape(-1, 3) + offset, int(primitive.get("material", 0))))
            offset += len(pos)

    positions = np.concatenate(base_positions)
    uvs = np.concatenate(uvs_all)
    visuals = np.concatenate(visual_all)
    hips = world[humanoid["hips"]][:3, 3]
    hips_muj = np.array([-hips[2], -hips[0], hips[1]], dtype=np.float64)
    muj = np.column_stack((-positions[:, 2], -positions[:, 0], positions[:, 1]))
    root_positions = muj - hips_muj
    min_z = float(root_positions[:, 2].min())
    offset_z = -min_z - PELVIS_HEIGHT

    bone_positions: dict[str, np.ndarray] = {}
    for visual, _parent, bone in VISUAL_BONES:
        p = base[humanoid[bone]][:3, 3]
        bone_positions[visual] = np.array([-p[2], -p[0], p[1]], dtype=np.float64) - hips_muj

    # Group triangles by (visual bone, material) and write one OBJ per group.
    groups: dict[tuple[str, int], list[np.ndarray]] = {}
    for tri, material in triangles:
        bones = visuals[tri]
        b0, b1, b2 = bones[:, 0], bones[:, 1], bones[:, 2]
        major = np.where((b0 == b1) | (b0 == b2), b0, np.where(b1 == b2, b1, b0))
        for index in range(len(tri)):
            groups.setdefault((str(major[index]), material), []).append(tri[index])

    parts: list[dict[str, Any]] = []
    for (bone, material), faces_list in groups.items():
        tris = np.asarray(faces_list, dtype=np.int64)
        unique = np.unique(tris.reshape(-1))
        if len(unique) < 4:
            continue
        local = {int(g): i for i, g in enumerate(unique)}
        local_positions = root_positions[unique] - bone_positions[bone]
        local_uvs = uvs[unique]
        local_faces = np.array([[local[int(g)] for g in face] for face in tris], dtype=np.int64)
        normals = np.zeros_like(local_positions)
        for face in local_faces:
            p0, p1, p2 = local_positions[face]
            normal = np.cross(p1 - p0, p2 - p0)
            normals[face] += normal
        length = np.linalg.norm(normals, axis=1)
        length[length == 0] = 1.0
        normals /= length[:, None]
        part_id = len(parts)
        filename = f"part_{part_id}.obj"
        _write_obj(cache / filename, local_positions, local_uvs, normals, local_faces)
        parts.append({"id": part_id, "bone": bone, "material": material, "file": filename})

    # Base-colour textures, one per material.
    textures: list[dict[str, Any]] = []
    for material_index, material in enumerate(doc["materials"]):
        pbr = material.get("pbrMetallicRoughness", {})
        factor = [float(v) for v in pbr.get("baseColorFactor", [1, 1, 1, 1])]
        texture = pbr.get("baseColorTexture")
        filename = None
        if texture is not None:
            image_index = doc["textures"][int(texture["index"])].get("source")
            if image_index is not None:
                image = doc["images"][int(image_index)]
                view = doc["bufferViews"][int(image["bufferView"])]
                start = int(view.get("byteOffset", 0))
                data = glb.bin[start : start + int(view["byteLength"])]
                extension = ".png" if image.get("mimeType") == "image/png" else ".jpg"
                filename = f"mat_{material_index}{extension}"
                (cache / filename).write_bytes(data)
        textures.append({"material": material_index, "file": filename, "rgba": factor})

    meta = {
        "version": CACHE_VERSION,
        "vrm": str(path),
        "vrm_size": path.stat().st_size,
        "vrm_mtime": path.stat().st_mtime,
        "name": path.name,
        "scale": 1.0,
        "offset": offset_z,
        "bones": [
            {
                "name": visual,
                "parent": parent,
                "pos": [float(v) for v in bone_positions[visual]],
                "joints": [[name, list(axis)] for name, axis in BONE_JOINTS.get(visual, ())],
            }
            for visual, parent, _bone in VISUAL_BONES
        ],
        "parts": parts,
        "textures": textures,
    }
    (cache / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


class AvatarRig:
    """The visible avatar: 18 kinematic bodies, one per S44 body part."""

    def __init__(self, meta: dict[str, Any], cache: Path) -> None:
        self.meta = meta
        self.cache = cache
        self.bones = meta["bones"]
        self.parts = meta["parts"]
        self.textures = meta["textures"]
        self.offset = float(meta["offset"])
        self.name = str(meta["name"])
        self.bone_by_name = {bone["name"]: bone for bone in self.bones}
        self.mocap_ids: dict[str, int] = {}
        # The S44 policy uses the waist/neck/hip yaw to balance.  On a human
        # body those twists read as a sideways walk, so the default view keeps
        # the sagittal component; Y shows the full AI pose.
        self.sagittal = True

    @property
    def meshdir(self) -> str:
        return self.cache.as_posix()

    @property
    def texturedir(self) -> str:
        return self.cache.as_posix()

    @classmethod
    def load(cls, vrm_path: str | Path | None = None, cache_root: Path | None = None) -> "AvatarRig | None":
        path = Path(vrm_path) if vrm_path else DEFAULT_VRM
        if not path.exists():
            return None
        cache = Path(cache_root) if cache_root else CACHE_ROOT
        meta_path = cache / "meta.json"
        stat = path.stat()
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if (
                    meta.get("version") == CACHE_VERSION
                    and meta.get("vrm_size") == stat.st_size
                    and abs(float(meta.get("vrm_mtime", 0.0)) - stat.st_mtime) < 1e-6
                ):
                    return cls(meta, cache)
            except Exception:
                pass
        try:
            return cls(_generate(path, cache), cache)
        except Exception as error:
            print(f"avatar: {type(error).__name__}: {error}", file=sys.stderr)
            return None

    def xml_assets(self) -> str:
        lines: list[str] = []
        for texture in self.textures:
            material = int(texture["material"])
            rgba = " ".join(f"{float(v):.3f}" for v in texture["rgba"])
            if texture["file"]:
                lines.append(f'<texture name="av_tex_{material}" type="2d" file="{texture["file"]}"/>')
                lines.append(f'<material name="av_mat_{material}" texture="av_tex_{material}" rgba="{rgba}"/>')
            else:
                lines.append(f'<material name="av_mat_{material}" rgba="{rgba}"/>')
        for part in self.parts:
            lines.append(f'<mesh name="av_mesh_{part["id"]}" file="{part["file"]}"/>')
        return "\n    ".join(lines)

    def xml_bodies(self) -> str:
        root_z = PELVIS_HEIGHT + self.offset
        by_bone: dict[str, list[dict[str, Any]]] = {}
        for part in self.parts:
            by_bone.setdefault(part["bone"], []).append(part)
        lines: list[str] = []
        for bone in self.bones:
            name = bone["name"]
            x, y, z = (float(v) for v in bone["pos"])
            lines.append(
                f'<body name="av_{name}" mocap="true" pos="{x:.4f} {y:.4f} {root_z + z:.4f}" quat="1 0 0 0">'
            )
            for part in by_bone.get(name, []):
                lines.append(
                    f'  <geom name="av_geom_{part["id"]}" type="mesh" mesh="av_mesh_{part["id"]}" '
                    f'material="av_mat_{part["material"]}" contype="0" conaffinity="0" rgba="1 1 1 1"/>'
                )
            lines.append("</body>")
        return "\n    ".join(lines)

    def bind(self, model) -> None:
        for bone in self.bones:
            body_id = model.body(f"av_{bone['name']}").id
            self.mocap_ids[bone["name"]] = int(model.body_mocapid[body_id])

    def pose(self, model, data) -> None:
        angles: dict[str, float] = {}
        for bone in self.bones:
            for joint_name, _axis in bone["joints"]:
                address = int(model.joint(joint_name).qposadr[0])
                angles[joint_name] = float(data.qpos[address])
        pelvis = data.body("pelvis")
        root = np.eye(4)
        root[:3, :3] = _quat_matrix(pelvis.xquat)
        root[:3, 3] = np.asarray(pelvis.xpos, dtype=np.float64) + np.array([0.0, 0.0, self.offset])
        world: dict[str, np.ndarray] = {}
        for bone in self.bones:
            name = bone["name"]
            parent = bone["parent"]
            if parent is None:
                parent_world = root
                translation = np.zeros(3)
            else:
                parent_world = world[parent]
                translation = np.asarray(bone["pos"]) - np.asarray(self.bone_by_name[parent]["pos"])
            rotation = np.eye(3)
            for joint_name, axis in bone["joints"]:
                angle = angles[joint_name]
                if self.sagittal and joint_name in ("waist_yaw", "neck_yaw", "hip_yaw_l", "hip_yaw_r"):
                    angle = 0.0
                rotation = rotation @ _axis_rotation(axis, angle)
            local = np.eye(4)
            local[:3, :3] = rotation
            local[:3, 3] = translation
            world[name] = parent_world @ local
        for name, mocap_id in self.mocap_ids.items():
            matrix = world[name]
            data.mocap_pos[mocap_id] = matrix[:3, 3]
            quat = np.zeros(4)
            mujoco.mju_mat2Quat(quat, matrix[:3, :3].reshape(-1))
            data.mocap_quat[mocap_id] = quat
