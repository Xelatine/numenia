#!/usr/bin/env python3
"""S20 phase 0 -- l'export d'etat pour le moteur Rust (bits exacts).

Le moteur Rust ne lit pas ``.pt`` : le format est une archive ZIP + pickle, et
``rustc`` + ``std`` n'ont ni inflate ni pickle. Ce n'est pas un contournement
discret, c'est une limite publiee : l'echange se fait par un fichier texte dont
chaque flottant est ecrit en HEXADECIMAL de ses 32 bits (aucun arrondi
decimal). Le genome n'est donc ni modifie ni reinterprete -- il est *transcrit*.

Format (lignes, UTF-8) :

    S20 1
    C dim 16
    C nodes 64
    C edges 600
    C hops 4
    C nodes_read 64
    C vocab 316
    C decay 0.9950000047683716
    C dissip 0.8999999761581421
    C affinity 1
    T <nom> <lignes> <colonnes>
    3f800000 3f800000 ...          (lignes x colonnes hex, 8 caracteres)

    P <n>                          (contexte : n ids entiers)
    ...
    FIN
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

import torch  # noqa: E402

LAB = ROOT / "data" / "lab"
S20 = LAB / "s20"

NOMS = ("_edge_mask", "edge_index", "node_alive",
        "bank.gate_w", "bank.gate_b", "bank.b1_w", "bank.b1_b", "bank.b2_w", "bank.b2_b",
        "bank.ln_w", "bank.ln_b", "bank.q_w", "bank.q_b", "bank.k_w", "bank.k_b",
        "embedding.weight", "output_head.weight",
        "output_head.bias", "readout_norm.weight", "readout_norm.bias", "read_in_norm.weight",
        "read_in_norm.bias", "read_slow.weight", "read_slow.bias", "read_node1_norm.weight",
        "read_node1_norm.bias", "read_fast_norm.weight", "read_fast_norm.bias",
        "fast_embed.weight", "read_mix.weight", "read_mix.bias")


def _hex(t: torch.Tensor) -> str:
    """Les 32 bits de chaque element, sans passer par une ecriture decimale."""
    t = t.detach().float().cpu().contiguous()
    octets = t.numpy().astype("<f4", copy=False).tobytes()
    return " ".join("%08x" % b for b in struct.unpack("<%dI" % t.numel(), octets))


def exporter(cerveau: Path, contextes: list[list[int]], sortie: Path) -> dict:
    blob = torch.load(str(cerveau), map_location="cpu", weights_only=False)
    sd = blob["state_dict"]
    cfg = blob.get("config", {})
    dim = int(cfg.get("dim", 16))
    nodes = int(cfg.get("n_nodes", 64))
    vocab = int(cfg.get("vocab", 316))
    hops = int(cfg.get("max_hops", 4))
    decay = float(cfg.get("state_decay", 0.995))
    dissip = float(cfg.get("dissipation", 0.9))
    # ``route_affinity`` n'apparait pas dans config() : le cerveau S18 l'a au
    # defaut (True). On le lit sur l'objet reconstruit, pas sur une supposition.
    from repaired_mycelia import load_brain
    b = load_brain(cerveau)
    affinity = int(bool(getattr(b, "route_affinity", True)))
    nodes_read = int(getattr(b, "nodes_read", nodes))
    ne = int(b.ne) if hasattr(b, "ne") else int(sd["_edge_mask"].numel())

    lignes = ["S20 1",
              "C dim %d" % dim, "C nodes %d" % nodes, "C edges %d" % ne,
              "C hops %d" % hops, "C nodes_read %d" % nodes_read,
              "C vocab %d" % vocab,
              "C decay %.17g" % struct.unpack("<f", struct.pack("<f", decay))[0],
              "C dissip %.17g" % struct.unpack("<f", struct.pack("<f", dissip))[0],
              "C affinity %d" % affinity]
    for nom in NOMS:
        t = sd[nom]
        if nom == "edge_index":
            t = t[:, :ne]
        if nom == "_edge_mask":
            t = t[:ne]
        # Trois dimensions aplaties en (lignes, colonnes) : b1_w est (64, 32, 16)
        # et doit arriver en (64, 512), sinon le moteur lit la mauvaise ligne.
        cols = 1
        for d in t.shape[1:]:
            cols *= int(d)
        lignes.append("T %s %d %d" % (nom, t.shape[0], cols))
        lignes.append(_hex(t))
    for ctx in contextes:
        lignes.append("P %d %s" % (len(ctx), " ".join(str(int(i)) for i in ctx)))
    lignes.append("FIN")
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return {"fichier": str(sortie), "octets": sortie.stat().st_size, "contextes": len(contextes),
            "edges": ne, "dim": dim, "nodes": nodes, "hops": hops, "affinity": affinity}


def contextes_de(faits: Path, n: int, zone: str = "A") -> list[list[int]]:
    """Contexte -> ids, dedoublonnes, dans l'ordre du fichier (deterministe)."""
    blob = json.loads(Path(faits).read_text(encoding="utf-8"))
    vus, out = set(), []
    for f in blob["faits"]:
        if f["zone"] != zone:
            continue
        cle = tuple(f["contexte"])
        if cle in vus:
            continue
        vus.add(cle)
        out.append([int(x) for x in f["contexte"]])
        if len(out) >= n:
            break
    return out


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="export d'etat S20 pour le moteur Rust")
    ap.add_argument("cerveau")
    ap.add_argument("faits")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--zone", default="A")
    ap.add_argument("-o", "--sortie", default=str(S20 / "state.txt"))
    a = ap.parse_args()
    info = exporter(Path(a.cerveau), contextes_de(Path(a.faits), a.n, a.zone), Path(a.sortie))
    print(json.dumps(info, ensure_ascii=False))
