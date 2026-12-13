#!/usr/bin/env python3
"""
3D Slice-to-Solid Surface Reconstructor for EMA102 (360 organs).
Fixes Edinburgh eMouseAtlas's sparse histological section gaps (15-25 voxel gaps between
painted slices) by bridging empty Z-gaps in 3D voxel space and applying non-shrinking
Taubin Laplacian surface smoothing to produce 100% solid, smooth, organic 3D organs!

Zero third-party dependencies (Python 3.9+ stdlib only).
"""

import json
import math
import os
import struct
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from optimize_ema102 import write_binary_stl
from rebuild_ema102_smooth import fine_decimate, parse_stl_bytes

EMA102_DIR = Path(__file__).parent / "data" / "models" / "e7d5cc57-7df5-4d1c-bb46-48d58d679238"
ZIP_PATH = EMA102_DIR / "Surfaces.zip"
OUT_DIR = EMA102_DIR / "surfaces_opt"


def measure_z_gap(tris):
    zs = set()
    step = max(1, len(tris) // 2500)
    for i in range(0, len(tris), step):
        v0, v1, v2 = tris[i]
        zs.add(round(v0[2]))
        zs.add(round(v1[2]))
        zs.add(round(v2[2]))
    if len(zs) < 2:
        return 0
    u = sorted(zs)
    return max(u[i + 1] - u[i] for i in range(len(u) - 1))


def solidify_sliced_mesh(tris, max_grid_dim: int = 58):
    """
    Reconstruct a continuous, solid, smooth 3D mesh from a sparsely-sliced STL organ.
    """
    mnx = mny = mnz = 1e30
    mxx = mxy = mxz = -1e30
    for v0, v1, v2 in tris:
        for x, y, z in (v0, v1, v2):
            if x < mnx: mnx = x
            if y < mny: mny = y
            if z < mnz: mnz = z
            if x > mxx: mxx = x
            if y > mxy: mxy = y
            if z > mxz: mxz = z

    sx = max(mxx - mnx, 1.0)
    sy = max(mxy - mny, 1.0)
    sz = max(mxz - mnz, 1.0)
    max_s = max(sx, sy, sz)

    # Choose proportional 3D grid resolution with 2-voxel border padding
    voxel_size = max_s / max_grid_dim
    nx = max(8, min(max_grid_dim, int(math.ceil(sx / voxel_size)))) + 4
    ny = max(8, min(max_grid_dim, int(math.ceil(sy / voxel_size)))) + 4
    nz = max(8, min(max_grid_dim, int(math.ceil(sz / voxel_size)))) + 4

    ox = mnx - 2.0 * voxel_size
    oy = mny - 2.0 * voxel_size
    oz = mnz - 2.0 * voxel_size
    inv_v = 1.0 / voxel_size

    # Flat bytearray occupancy grid: idx = (x * ny + y) * nz + z
    grid = bytearray(nx * ny * nz)
    ny_nz = ny * nz

    def mark(x, y, z):
        ix = int((x - ox) * inv_v)
        iy = int((y - oy) * inv_v)
        iz = int((z - oz) * inv_v)
        if 1 <= ix < nx - 1 and 1 <= iy < ny - 1 and 1 <= iz < nz - 1:
            grid[ix * ny_nz + iy * nz + iz] = 1

    # 1) Rasterize triangles densely onto the 3D grid
    for v0, v1, v2 in tris:
        mark(v0[0], v0[1], v0[2])
        mark(v1[0], v1[1], v1[2])
        mark(v2[0], v2[1], v2[2])
        # Midpoints & centroid to prevent tiny triangle pinholes
        m01 = ((v0[0] + v1[0]) * 0.5, (v0[1] + v1[1]) * 0.5, (v0[2] + v1[2]) * 0.5)
        m12 = ((v1[0] + v2[0]) * 0.5, (v1[1] + v2[1]) * 0.5, (v1[2] + v2[2]) * 0.5)
        m20 = ((v2[0] + v0[0]) * 0.5, (v2[1] + v0[1]) * 0.5, (v2[2] + v0[2]) * 0.5)
        mark(*m01); mark(*m12); mark(*m20)
        mark((v0[0] + v1[0] + v2[0]) / 3.0, (v0[1] + v1[1] + v2[1]) / 3.0, (v0[2] + v1[2] + v2[2]) / 3.0)

    # 2) Bridge empty Z-gaps between consecutive painted slices in every (x, y) column!
    #    Allow bridging up to ~32 world units (~25-voxel histology gap + margin)
    max_bridge = max(4, min(nz - 2, int(math.ceil(34.0 / voxel_size)) + 2))
    for x in range(1, nx - 1):
        x_off = x * ny_nz
        for y in range(1, ny - 1):
            col_off = x_off + y * nz
            last_z = -1
            for z in range(1, nz - 1):
                if grid[col_off + z]:
                    if last_z != -1 and 1 < (z - last_z) <= max_bridge:
                        for fill_z in range(last_z + 1, z):
                            grid[col_off + fill_z] = 1
                    last_z = z

    # 3) Also fill tiny 1-2 voxel interior holes along X and Y so slices fuse solidly
    for z in range(1, nz - 1):
        for y in range(1, ny - 1):
            last_x = -1
            for x in range(1, nx - 1):
                if grid[x * ny_nz + y * nz + z]:
                    if last_x != -1 and 1 < (x - last_x) <= 3:
                        for fx in range(last_x + 1, x):
                            grid[fx * ny_nz + y * nz + z] = 1
                    last_x = x
        for x in range(1, nx - 1):
            x_off = x * ny_nz
            last_y = -1
            for y in range(1, ny - 1):
                if grid[x_off + y * nz + z]:
                    if last_y != -1 and 1 < (y - last_y) <= 3:
                        for fy in range(last_y + 1, y):
                            grid[x_off + fy * nz + z] = 1
                    last_y = y

    # 4) Extract outward-facing boundary surface quads -> indexed triangle mesh
    vert_map = {}
    verts = []

    def get_v(gx, gy, gz):
        key = (gx, gy, gz)
        idx = vert_map.get(key)
        if idx is None:
            idx = len(verts)
            vert_map[key] = idx
            verts.append([ox + gx * voxel_size, oy + gy * voxel_size, oz + gz * voxel_size])
        return idx

    tri_indices = []
    # 6 neighbor directions with outward-oriented quad corners
    DIRS = (
        (1, 0, 0,  ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
        (-1, 0, 0, ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
        (0, 1, 0,  ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
        (0, -1, 0, ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
        (0, 0, 1,  ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
        (0, 0, -1, ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0))),
    )

    for x in range(1, nx - 1):
        x_off = x * ny_nz
        for y in range(1, ny - 1):
            col_off = x_off + y * nz
            for z in range(1, nz - 1):
                if not grid[col_off + z]:
                    continue
                for dx, dy, dz, quad in DIRS:
                    if not grid[(x + dx) * ny_nz + (y + dy) * nz + (z + dz)]:
                        i0 = get_v(x + quad[0][0], y + quad[0][1], z + quad[0][2])
                        i1 = get_v(x + quad[1][0], y + quad[1][1], z + quad[1][2])
                        i2 = get_v(x + quad[2][0], y + quad[2][1], z + quad[2][2])
                        i3 = get_v(x + quad[3][0], y + quad[3][1], z + quad[3][2])
                        tri_indices.append((i0, i1, i2))
                        tri_indices.append((i0, i2, i3))

    if not tri_indices:
        return tris

    # 5) 4-iteration non-shrinking Taubin smoothing (melts voxel steps into smooth organic surface!)
    adj = [set() for _ in range(len(verts))]
    for a, b, c in tri_indices:
        adj[a].add(b); adj[a].add(c)
        adj[b].add(a); adj[b].add(c)
        adj[c].add(a); adj[c].add(b)
    adj_lists = [list(s) for s in adj]

    for _ in range(4):
        for lam in (0.50, -0.49):
            new_verts = [None] * len(verts)
            for i, nbrs in enumerate(adj_lists):
                vx, vy, vz = verts[i]
                cnt = len(nbrs)
                if cnt == 0:
                    new_verts[i] = [vx, vy, vz]
                    continue
                ax = ay = az = 0.0
                for nb in nbrs:
                    nv = verts[nb]
                    ax += nv[0]; ay += nv[1]; az += nv[2]
                inv_c = 1.0 / cnt
                new_verts[i] = [
                    vx + lam * (ax * inv_c - vx),
                    vy + lam * (ay * inv_c - vy),
                    vz + lam * (az * inv_c - vz),
                ]
            verts = new_verts

    return [(tuple(verts[a]), tuple(verts[b]), tuple(verts[c])) for (a, b, c) in tri_indices]


def worker(member_name: str):
    fname = os.path.basename(member_name)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        raw = zf.read(member_name)
    tris = parse_stl_bytes(raw)
    if not tris:
        return fname, 0, 0, False, 0

    gap = measure_z_gap(tris)
    is_shell = fname.lower() == "reference.stl"

    if not is_shell and gap > 3:
        # Solidify sparse histological slices into a smooth, continuous 3D organ!
        out_tris = solidify_sliced_mesh(tris, max_grid_dim=56)
        was_solidified = True
    else:
        # Already continuous 3D mesh — compact cleanly without artifacts
        out_tris = fine_decimate(tris, 12000 if is_shell else 5000)
        was_solidified = False

    out_p = OUT_DIR / fname
    write_binary_stl(out_p, out_tris)
    return fname, len(tris), len(out_tris), was_solidified, out_p.stat().st_size


def main():
    OUT_DIR.mkdir(exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        members = [
            m.filename
            for m in zf.infolist()
            if not m.is_dir() and m.filename.lower().endswith(".stl") and "__MACOSX" not in m.filename
        ]

    print(f"Solidifying & smoothing {len(members)} organs in EMA102 in parallel...")
    solid_count = 0
    total_bytes = 0
    size_map = {}

    with ProcessPoolExecutor() as pool:
        for fname, nin, nout, was_s, sz in pool.map(worker, members):
            if was_s:
                solid_count += 1
            total_bytes += sz
            size_map[fname] = sz

    mpath = EMA102_DIR / "manifest.json"
    m = json.loads(mpath.read_text(encoding="utf-8"))
    for x in m["meshes"]:
        if x["filename"] in size_map:
            x["sizeBytes"] = size_map[x["filename"]]
    mpath.write_text(json.dumps(m, indent=2), encoding="utf-8")

    print(f"DONE! Solidified {solid_count}/{len(members)} sliced organs into smooth continuous 3D meshes!")
    print(f"Total EMA102 size: {total_bytes / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
