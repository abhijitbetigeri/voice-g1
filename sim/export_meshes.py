"""Export one G1's visual meshes for the browser viewer, decimated.

Writes web/assets/robot.json (per shape: body index within a robot, colour, byte
offsets) and web/assets/robot.bin (float32 positions + uint32 indices). Meshes are
in body frame. The viewer instantiates the set once per robot and moves each part
with the body poses the server streams.

Decimation is vertex clustering: snap vertices to a GRID-metre lattice, merge the
ones that land in one cell, drop triangles that collapse. Crude, but the G1's
shells are smooth and it keeps their silhouette.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from newton import ShapeFlags

from .world import World

GRID = 0.007
OUT = Path(__file__).resolve().parent.parent / "web" / "assets"


def cluster(v: np.ndarray, f: np.ndarray, grid: float):
    key = np.floor(v / grid).astype(np.int64)
    _, inv, counts = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    nv = counts.shape[0]
    sums = np.zeros((nv, 3))
    np.add.at(sums, inv, v)
    nv_pos = (sums / counts[:, None]).astype(np.float32)
    nf = inv[f]
    keep = (nf[:, 0] != nf[:, 1]) & (nf[:, 1] != nf[:, 2]) & (nf[:, 0] != nf[:, 2])
    nf = nf[keep]
    nf = np.unique(np.sort(nf, axis=1), axis=0, return_index=True)[1]
    nf = inv[f][keep][np.sort(nf)]
    return nv_pos, nf.astype(np.uint32)


def main():
    w = World()
    m = w.sim.model
    bpr = w.sim.bodies_per_robot
    types, flags, body = m.shape_type.numpy(), m.shape_flags.numpy(), m.shape_body.numpy()
    xf, scale, colors = m.shape_transform.numpy(), m.shape_scale.numpy(), m.shape_color.numpy()
    OUT.mkdir(parents=True, exist_ok=True)
    blob = bytearray()
    shapes = []
    total_v = 0
    head = None
    for i in range(m.shape_count):
        if not (flags[i] & int(ShapeFlags.VISIBLE)) or not (0 <= body[i] < bpr):
            continue
        src = m.shape_source[i]
        if src is None or not hasattr(src, "vertices"):
            continue
        v = np.asarray(src.vertices, dtype=np.float64) * scale[i]
        f = np.asarray(src.indices, dtype=np.int64).reshape(-1, 3)
        v, f = cluster(v, f, GRID)
        total_v += len(v)
        off_v = len(blob)
        blob += v.astype(np.float32).tobytes()
        off_i = len(blob)
        blob += f.astype(np.uint32).tobytes()
        is_head = "head_link" in m.shape_label[i]
        if is_head:
            # Where the face goes: the head's box in its body's frame (x forward, y left, z up).
            raw = np.asarray(src.vertices, dtype=np.float64) * scale[i]
            head = {"body": int(body[i]), "min": [float(x) for x in raw.min(0)], "max": [float(x) for x in raw.max(0)]}
        shapes.append({
            "part": "head" if is_head else "",
            "body": int(body[i]),
            "xform": [float(x) for x in xf[i]],
            "color": [float(c) for c in colors[i]],
            "v_off": off_v, "v_n": int(len(v)),
            "i_off": off_i, "i_n": int(f.size),
        })  # fmt: skip
    (OUT / "robot.bin").write_bytes(bytes(blob))
    meta = {
        "bodies_per_robot": bpr,
        "n_robots": w.sim.n,
        "shapes": shapes,
        "head": head,
        "ice": {"x": float(w.sim.patches[0].x), "y": float(w.sim.patches[0].y), "hx": float(w.sim.patches[0].hx), "hy": float(w.sim.patches[0].hy)},
    }
    (OUT / "robot.json").write_text(json.dumps(meta))
    print(f"{len(shapes)} shapes, {total_v} vertices, {len(blob) / 1e6:.1f} MB", file=sys.stderr)


if __name__ == "__main__":
    main()
