#!/usr/bin/env python3
"""
Pure-Python converter for USC Digimouse Adult Whole-Body Mouse CT & 3D Atlas.
Zero external dependencies (Python 3.9+ stdlib only).

Outputs a complete studio-ready model under:
  data/models/00000000-0000-4000-8000-000000000001/
    - surfaces/*.stl (17 watertight 3D adult mouse organ surface meshes!)
    - digimouse_ct_reference.nii (190 x 496 x 104 adult whole-body CT scan)
    - digimouse_atlas_anatomy.nii (190 x 496 x 104 21-organ atlas overlay)
    - manifest.json
"""

import json
import math
import struct
import time
import zipfile
import zlib
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

DIGIMOUSE_UUID = "00000000-0000-4000-8000-000000000001"

# MATLAB v5 data type sizes & struct format codes
MI_TYPES = {
    1: ("b", 1),   # miINT8
    2: ("B", 1),   # miUINT8
    3: ("h", 2),   # miINT16
    4: ("H", 2),   # miUINT16
    5: ("i", 4),   # miINT32
    6: ("I", 4),   # miUINT32
    7: ("f", 4),   # miSINGLE
    9: ("d", 8),   # miDOUBLE
    12: ("q", 8),  # miINT64
    13: ("Q", 8),  # miUINT64
}


def read_mat5_element(buf: bytes, offset: int) -> Tuple[int, bytes, int]:
    """Read one MATLAB v5 data element (handles small data element format too)."""
    tag_a, tag_b = struct.unpack_from("<II", buf, offset)
    if (tag_a >> 16) != 0:
        # Small data element format: upper 2 bytes = nbytes, lower 2 bytes = dtype
        nbytes = tag_a >> 16
        dtype = tag_a & 0xFFFF
        payload = buf[offset + 4 : offset + 4 + nbytes]
        return dtype, payload, offset + 8
    dtype = tag_a
    nbytes = tag_b
    start = offset + 8
    payload = buf[start : start + nbytes]
    # MATLAB v5 spec: miCOMPRESSED (15) is NOT 8-byte padded
    pad = 0 if dtype == 15 else ((8 - (nbytes % 8)) % 8)
    return dtype, payload, start + nbytes + pad


def parse_mat5_matrix(payload: bytes) -> Tuple[str, Tuple[int, ...], List[Any]]:
    """Parse an miMATRIX payload into (name, dims, flat_column_major_values)."""
    pos = 0
    # 1) Array flags
    _, flags_bytes, pos = read_mat5_element(payload, pos)
    # 2) Dimensions
    _, dims_bytes, pos = read_mat5_element(payload, pos)
    ndims = len(dims_bytes) // 4
    dims = struct.unpack(f"<{ndims}i", dims_bytes)
    # 3) Array name
    _, name_bytes, pos = read_mat5_element(payload, pos)
    name = name_bytes.decode("ascii", errors="ignore").strip("\x00")
    # 4) Real part data
    val_dtype, val_bytes, pos = read_mat5_element(payload, pos)
    if val_dtype not in MI_TYPES:
        return name, dims, []
    fmt_char, item_size = MI_TYPES[val_dtype]
    count = len(val_bytes) // item_size
    vals = list(struct.unpack(f"<{count}{fmt_char}", val_bytes))
    return name, dims, vals


def load_mat5(data: bytes) -> Dict[str, Tuple[Tuple[int, ...], List[Any]]]:
    """Parse all top-level numeric arrays from a MATLAB 5.0 MAT-file."""
    pos = 128  # Skip 116-byte text header + 8-byte subsys + 2-byte ver + 2-byte endian
    arrays: Dict[str, Tuple[Tuple[int, ...], List[Any]]] = {}
    while pos + 8 <= len(data):
        dtype, payload, pos = read_mat5_element(data, pos)
        if dtype == 15:  # miCOMPRESSED
            decomp = zlib.decompress(payload)
            inner_dtype, inner_payload, _ = read_mat5_element(decomp, 0)
            if inner_dtype == 14:  # miMATRIX
                name, dims, vals = parse_mat5_matrix(inner_payload)
                arrays[name] = (dims, vals)
        elif dtype == 14:  # miMATRIX
            name, dims, vals = parse_mat5_matrix(payload)
            arrays[name] = (dims, vals)
    return arrays


def write_binary_stl(out_path: Path, vertices: List[Tuple[float, float, float]], triangles: List[Tuple[int, int, int]]):
    """Write a compact binary STL file from 0-based vertex list and triangle index tuples."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = b"USC Digimouse Adult Whole-Body Mouse 3D Organ Mesh".ljust(80, b" ")[:80]
    with open(out_path, "wb") as f:
        f.write(header)
        f.write(struct.pack("<I", len(triangles)))
        pack_tri = struct.Struct("<12fH").pack
        for i0, i1, i2 in triangles:
            x0, y0, z0 = vertices[i0]
            x1, y1, z1 = vertices[i1]
            x2, y2, z2 = vertices[i2]
            ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
            vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length > 1e-12:
                nx /= length
                ny /= length
                nz /= length
            else:
                nx = ny = nz = 0.0
            f.write(pack_tri(nx, ny, nz, x0, y0, z0, x1, y1, z1, x2, y2, z2, 0))


def write_nifti1_uint8(out_path: Path, nx: int, ny: int, nz: int, pixdim: Tuple[float, float, float], voxel_bytes: bytes):
    """Write a valid NIfTI-1 (.nii) UINT8 volume."""
    hdr = bytearray(352)
    struct.pack_into("<i", hdr, 0, 348)            # sizeof_hdr
    struct.pack_into("<8h", hdr, 40, 3, nx, ny, nz, 1, 1, 1, 1)  # dim
    struct.pack_into("<h", hdr, 70, 2)             # datatype = DT_UINT8
    struct.pack_into("<h", hdr, 72, 8)             # bitpix = 8
    struct.pack_into("<8f", hdr, 76, 1.0, pixdim[0], pixdim[1], pixdim[2], 1.0, 1.0, 1.0, 1.0)
    struct.pack_into("<f", hdr, 108, 352.0)        # vox_offset
    struct.pack_into("<f", hdr, 112, 1.0)          # scl_slope
    struct.pack_into("<f", hdr, 116, 0.0)          # scl_inter
    hdr[344:348] = b"n+1\x00"                      # magic
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(hdr)
        f.write(voxel_bytes)


def downsample_uint8_2x(raw_img: bytes, nx: int, ny: int, nz: int) -> Tuple[int, int, int, bytes]:
    """Fast 2x stride downsample along X, Y, Z for crisp, fast browser CT rendering."""
    nx2, ny2, nz2 = nx // 2, ny // 2, nz // 2
    out = bytearray(nx2 * ny2 * nz2)
    stride_z = nx * ny
    mv = memoryview(raw_img)
    dst = 0
    for z in range(0, nz2 * 2, 2):
        z_off = z * stride_z
        for y in range(0, ny2 * 2, 2):
            row_start = z_off + y * nx
            row_slice = mv[row_start : row_start + nx2 * 2 : 2]
            out[dst : dst + nx2] = row_slice
            dst += nx2
    return nx2, ny2, nz2, bytes(out)


# Organ metadata for Digimouse tetrahedral mesh labels (1..17)
TET_ORGANS = {
    1:  ("Body Shell / Skin (Adult Mouse)", "outer_shell", "#cbd5e1", [203, 213, 225], "EMAPA:17525"),
    2:  ("Brain (Adult Mouse)",             "nervous",     "#f472b6", [244, 114, 182], "EMAPA:16894"),
    3:  ("Heart",                           "cardiovascular", "#ef4444", [239, 68, 68], "EMAPA:16105"),
    4:  ("Urinary Bladder",                 "visceral",    "#facc15", [250, 204, 21],  "EMAPA:18321"),
    5:  ("Stomach",                         "visceral",    "#fb923c", [251, 146, 60],  "EMAPA:17021"),
    6:  ("Spleen",                          "visceral",    "#a855f7", [168, 85, 247],  "EMAPA:18765"),
    7:  ("Left Kidney",                     "visceral",    "#b45309", [180, 83, 9],    "EMAPA:17373"),
    8:  ("Right Kidney",                    "visceral",    "#d97706", [217, 119, 6],   "EMAPA:17373"),
    9:  ("Left Lung",                       "visceral",    "#38bdf8", [56, 189, 248],  "EMAPA:16728"),
    10: ("Right Lung",                      "visceral",    "#0ea5e9", [14, 165, 233],  "EMAPA:16728"),
    11: ("Pancreas",                        "visceral",    "#eab308", [234, 179, 8],   "EMAPA:17368"),
    12: ("Liver",                           "visceral",    "#991b1b", [153, 27, 27],   "EMAPA:16846"),
    13: ("Full Adult Skeleton",             "skeletal",    "#e2e8f0", [226, 232, 240], "EMAPA:35931"),
    14: ("Left Masseter Muscle",            "muscular",    "#f97316", [249, 115, 22],  "EMAPA:25135"),
    15: ("Right Masseter Muscle",           "muscular",    "#ea580c", [234, 88, 12],   "EMAPA:25135"),
    16: ("Left Testis",                     "visceral",    "#34d399", [52, 211, 153],  "EMAPA:17976"),
    17: ("Right Testis",                    "visceral",    "#10b981", [16, 185, 129],  "EMAPA:17976"),
}

# Organ metadata for Digimouse 21-organ voxel CT atlas (atlas_380x992x208.img)
ATLAS_DOMAINS = [
    (1,  "Skin / Whole Body",  "outer_shell",    "#cbd5e1", [203, 213, 225], "EMAPA:17525"),
    (2,  "Skeleton",           "skeletal",       "#f8fafc", [248, 250, 252], "EMAPA:35931"),
    (3,  "Eyes",               "nervous",        "#22d3ee", [34, 211, 238],  "EMAPA:16193"),
    (4,  "Medulla",            "nervous",        "#e879f9", [232, 121, 249], "EMAPA:17565"),
    (5,  "Cerebellum",         "nervous",        "#c084fc", [192, 132, 252], "EMAPA:17787"),
    (6,  "Olfactory Bulbs",    "nervous",        "#f472b6", [244, 114, 182], "EMAPA:18669"),
    (7,  "External Cerebrum",  "nervous",        "#ec4899", [236, 72, 153],  "EMAPA:16894"),
    (8,  "Striatum",           "nervous",        "#a78bfa", [167, 139, 250], "EMAPA:17761"),
    (9,  "Heart",              "cardiovascular", "#ef4444", [239, 68, 68],   "EMAPA:16105"),
    (10, "Rest of Brain",      "nervous",        "#db2777", [219, 39, 119],  "EMAPA:16894"),
    (11, "Masseter Muscles",   "muscular",       "#f97316", [249, 115, 22],  "EMAPA:25135"),
    (12, "Lachrymal Glands",   "visceral",       "#67e8f9", [103, 232, 249], "EMAPA:18275"),
    (13, "Urinary Bladder",    "visceral",       "#facc15", [250, 204, 21],  "EMAPA:18321"),
    (14, "Testes",             "visceral",       "#34d399", [52, 211, 153],  "EMAPA:17976"),
    (15, "Stomach",            "visceral",       "#fb923c", [251, 146, 60],  "EMAPA:17021"),
    (16, "Spleen",             "visceral",       "#a855f7", [168, 85, 247],  "EMAPA:18765"),
    (17, "Pancreas",           "visceral",       "#eab308", [234, 179, 8],   "EMAPA:17368"),
    (18, "Liver",              "visceral",       "#dc2626", [220, 38, 38],   "EMAPA:16846"),
    (19, "Kidneys (Left & Right)", "visceral",   "#d97706", [217, 119, 6],   "EMAPA:17373"),
    (20, "Adrenal Glands",     "visceral",       "#fbbf24", [251, 191, 36],  "EMAPA:18426"),
    (21, "Lungs (Left & Right)", "visceral",     "#38bdf8", [56, 189, 248],  "EMAPA:16728"),
]


def main():
    base_dir = Path(__file__).parent
    raw_dir = base_dir / "data" / "digimouse_raw"
    out_dir = base_dir / "data" / "models" / DIGIMOUSE_UUID
    surfaces_dir = out_dir / "surfaces"
    surfaces_dir.mkdir(parents=True, exist_ok=True)

    # 1) Parse Tesselated_Atlas.mat and extract watertight 3D STL for each organ
    print("[1/3] Parsing Digimouse Tesselated_Atlas.mat...")
    with zipfile.ZipFile(raw_dir / "tesselated_atlas.zip") as zf:
        mat_bytes = zf.read("tesselated_atlas/Tesselated_Atlas.mat")

    arrays = load_mat5(mat_bytes)
    print("      MAT variables:", {k: v[0] for k, v in arrays.items()})

    # Identify vertex array (N x 3), tetrahedron array (M x 4), and label array (M x 1)
    p_key = next(k for k, (d, _) in arrays.items() if (d[0] > 10000 and d[1] == 3) or (d[1] > 10000 and d[0] == 3))
    t_key = next(k for k, (d, _) in arrays.items() if (d[0] > 50000 and d[1] == 4) or (d[1] > 50000 and d[0] == 4))
    l_key = next(k for k, (d, _) in arrays.items() if k not in (p_key, t_key) and max(d) > 50000)

    p_dims, p_vals = arrays[p_key]
    t_dims, t_vals = arrays[t_key]
    l_dims, l_vals = arrays[l_key]

    # MATLAB stores arrays in column-major order
    if p_dims[1] == 3:
        n_verts = p_dims[0]
        vertices = [(float(p_vals[i]), float(p_vals[i + n_verts]), float(p_vals[i + 2 * n_verts])) for i in range(n_verts)]
    else:
        n_verts = p_dims[1]
        vertices = [(float(p_vals[3 * i]), float(p_vals[3 * i + 1]), float(p_vals[3 * i + 2])) for i in range(n_verts)]

    if t_dims[1] == 4:
        n_tets = t_dims[0]
        tets = [
            (
                int(t_vals[i]) - 1,
                int(t_vals[i + n_tets]) - 1,
                int(t_vals[i + 2 * n_tets]) - 1,
                int(t_vals[i + 3 * n_tets]) - 1,
            )
            for i in range(n_tets)
        ]
    else:
        n_tets = t_dims[1]
        tets = [
            (
                int(t_vals[4 * i]) - 1,
                int(t_vals[4 * i + 1]) - 1,
                int(t_vals[4 * i + 2]) - 1,
                int(t_vals[4 * i + 3]) - 1,
            )
            for i in range(n_tets)
        ]

    labels = [int(round(v)) for v in l_vals[:n_tets]]
    print(f"      Vertices: {len(vertices):,} | Tetrahedra: {len(tets):,} | Unique labels: {sorted(set(labels))}")

    # Extract boundary surface triangles per organ label (faces shared by 1 tet only!)
    print("[2/3] Extracting watertight 3D STL surface meshes per adult mouse organ...")
    organ_faces: Dict[int, Dict[Tuple[int, int, int], Tuple[int, int, int]]] = defaultdict(dict)
    organ_face_counts: Dict[int, Dict[Tuple[int, int, int], int]] = defaultdict(lambda: defaultdict(int))

    # For outward winding, orient each tet face consistently away from the opposite vertex
    for tet_idx, (a, b, c, d) in enumerate(tets):
        lbl = labels[tet_idx]
        if lbl not in TET_ORGANS:
            continue
        counts = organ_face_counts[lbl]
        faces_map = organ_faces[lbl]
        # 4 faces of tetrahedron (a,b,c,d)
        for f0, f1, f2, opp in ((a, b, c, d), (a, b, d, c), (a, c, d, b), (b, c, d, a)):
            key = tuple(sorted((f0, f1, f2)))
            counts[key] += 1
            if counts[key] == 1:
                faces_map[key] = (f0, f1, f2, opp)

    # Extract clean outer skin hull directly from S_hull / r_hull if available!
    hull_verts = None
    hull_tris = None
    if "S_hull" in arrays and "r_hull" in arrays:
        rh_dims, rh_vals = arrays["r_hull"]
        sh_dims, sh_vals = arrays["S_hull"]
        nhv = rh_dims[0]
        hull_verts = [(float(rh_vals[i]), float(rh_vals[i + nhv]), float(rh_vals[i + 2 * nhv])) for i in range(nhv)]
        nht = sh_dims[0]
        hull_tris = [(int(sh_vals[i]) - 1, int(sh_vals[i + nht]) - 1, int(sh_vals[i + 2 * nht]) - 1) for i in range(nht)]

    meshes_manifest = []
    for lbl in sorted(TET_ORGANS.keys()):
        name, cat, hex_c, rgb, emapa = TET_ORGANS[lbl]
        if lbl == 1 and hull_verts and hull_tris:
            safe_slug = "body_shell_skin_adult_mouse"
            stl_name = f"digimouse_01_{safe_slug}.stl"
            stl_path = surfaces_dir / stl_name
            write_binary_stl(stl_path, hull_verts, hull_tris)
            print(f"      Organ # 1 {name:34s} -> {len(hull_tris):6,d} triangles (clean outer hull, {stl_path.stat().st_size/1024:.0f} KB)")
            meshes_manifest.append({
                "id": "digi_1",
                "index": 1,
                "emapaId": emapa,
                "name": name,
                "color": rgb,
                "hex": hex_c,
                "category": cat,
                "file": f"surfaces/{stl_name}",
                "filename": stl_name,
                "sizeBytes": stl_path.stat().st_size,
                "isOuterShell": True,
            })
            continue
        counts = organ_face_counts.get(lbl, {})
        faces_map = organ_faces.get(lbl, {})
        tris: List[Tuple[int, int, int]] = []
        for key, cnt in counts.items():
            if cnt == 1:
                f0, f1, f2, opp = faces_map[key]
                # Ensure normal points OUTWARD (away from opposite vertex opp)
                v0, v1, v2, vo = vertices[f0], vertices[f1], vertices[f2], vertices[opp]
                ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
                vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                dot = nx * (vo[0] - v0[0]) + ny * (vo[1] - v0[1]) + nz * (vo[2] - v0[2])
                if dot > 0:
                    tris.append((f0, f2, f1))
                else:
                    tris.append((f0, f1, f2))

        if not tris:
            continue
        safe_slug = name.lower().replace("/", "").replace("(", "").replace(")", "").replace(" ", "_")
        stl_name = f"digimouse_{lbl:02d}_{safe_slug}.stl"
        stl_path = surfaces_dir / stl_name
        write_binary_stl(stl_path, vertices, tris)
        print(f"      Organ #{lbl:2d} {name:34s} -> {len(tris):6,d} triangles ({stl_path.stat().st_size/1024:.0f} KB)")

        # Map mesh index to voxel atlas domain index for 2D/3D click highlighting
        atlas_idx_map = {1: 1, 2: 7, 3: 9, 4: 13, 5: 15, 6: 16, 7: 19, 8: 19, 9: 21, 10: 21, 11: 17, 12: 18, 13: 2, 14: 11, 15: 11, 16: 14, 17: 14}
        meshes_manifest.append({
            "id": f"digi_{lbl}",
            "index": atlas_idx_map.get(lbl, lbl),
            "emapaId": emapa,
            "name": name,
            "color": rgb,
            "hex": hex_c,
            "category": cat,
            "file": f"surfaces/{stl_name}",
            "filename": stl_name,
            "sizeBytes": stl_path.stat().st_size,
            "isOuterShell": cat == "outer_shell",
        })

    # 3) Convert CT scan & 21-organ voxel atlas from ANALYZE (.img) -> standard NIfTI-1 (.nii)
    print("[3/3] Converting Adult Whole-Body Mouse CT & 21-Organ Atlas to NIfTI (.nii)...")
    with zipfile.ZipFile(raw_dir / "ct_data.zip") as zf:
        ct_raw = zf.read("ct_data/ct_380x992x208.img")
    nx2, ny2, nz2, ct_ds = downsample_uint8_2x(ct_raw, 380, 992, 208)
    ct_nii_path = out_dir / "digimouse_ct_reference.nii"
    write_nifti1_uint8(ct_nii_path, nx2, ny2, nz2, (0.2, 0.2, 0.2), ct_ds)
    print(f"      Wrote {ct_nii_path.name}: {nx2}x{ny2}x{nz2} ({ct_nii_path.stat().st_size/1e6:.2f} MB)")

    with zipfile.ZipFile(raw_dir / "atlas.zip") as zf:
        atlas_raw = zf.read("atlas/atlas_380x992x208.img")
    nx2, ny2, nz2, atlas_ds = downsample_uint8_2x(atlas_raw, 380, 992, 208)
    atlas_nii_path = out_dir / "digimouse_atlas_anatomy.nii"
    write_nifti1_uint8(atlas_nii_path, nx2, ny2, nz2, (0.2, 0.2, 0.2), atlas_ds)
    print(f"      Wrote {atlas_nii_path.name}: {nx2}x{ny2}x{nz2} ({atlas_nii_path.stat().st_size/1e6:.2f} MB)")

    domains_manifest = [
        {
            "index": idx,
            "emapaId": emapa,
            "name": name,
            "rawLabel": f"{emapa} {name}",
            "color": rgb,
            "hex": hex_c,
            "alpha": 1.0,
            "category": cat,
        }
        for (idx, name, cat, hex_c, rgb, emapa) in ATLAS_DOMAINS
    ]

    item_summary = {
        "uuid": DIGIMOUSE_UUID,
        "title": "Adult Whole-Body Mouse CT & 3D Organ Atlas (USC Digimouse)",
        "emaId": "DIGIMOUSE",
        "theilerStage": "ADULT",
        "theilerNum": 28,
        "age": "Adult 28g",
        "specimenType": "Adult Whole Mouse CT",
        "collectionKey": "adult_ct",
        "collectionLabel": "USC Digimouse Adult Whole-Body CT Atlas",
        "category": "3D Models",
        "handle": "",
        "handleUrl": "",
        "doi": "https://doi.org/10.1088/0031-9155/52/2/014",
        "datashareUrl": "https://neuroimage.usc.edu/neuro/Digimouse_Download",
        "citation": "Dogdas, B., Stout, D., Chatziioannou, A. F., & Leahy, R. M. (2007). Digimouse: a 3D whole body mouse atlas from CT and cryosection data. Physics in Medicine & Biology, 52(2), 577–587.",
        "abstract": "Real whole-body adult male nude mouse micro-CT scan (0.1 mm native / 0.2 mm interactive slices) coregistered with 21 segmented organs and 17 watertight 3D STL organ meshes including Left & Right Kidneys, Left & Right Lungs, Heart, Liver, Stomach, Spleen, Pancreas, Bladder, Brain, Masseter Muscles, Testes, Full Adult Skeleton, and Skin.",
        "subjects": ["Micro-CT", "Adult Mouse", "Whole Body", "3D Anatomy", "Digimouse", "USC"],
        "creators": ["Dogdas, B.", "Stout, D.", "Chatziioannou, A. F.", "Leahy, R. M. (USC)"],
        "rights": "Open Academic Research License (USC Biomedical Imaging Group)",
        "featured": True,
    }

    manifest = {
        "uuid": DIGIMOUSE_UUID,
        "loadedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "item": item_summary,
        "domains": domains_manifest,
        "meshes": meshes_manifest,
        "meshCount": len(meshes_manifest),
        "nifti": {
            "reference": {"file": ct_nii_path.name, "sizeBytes": ct_nii_path.stat().st_size},
            "anatomy": {"file": atlas_nii_path.name, "sizeBytes": atlas_nii_path.stat().st_size},
            "others": [],
        },
        "availableNifti": [
            {"name": ct_nii_path.name, "sizeBytes": ct_nii_path.stat().st_size, "url": "https://neuroimage.usc.edu/mouse_atlas/ct_data.zip"},
            {"name": atlas_nii_path.name, "sizeBytes": atlas_nii_path.stat().st_size, "url": "https://neuroimage.usc.edu/mouse_atlas/atlas.zip"},
        ],
        "texts": {
            "modelInfo": "USC Digimouse Adult Whole-Body Mouse CT & 3D Organ Atlas\n\nIncludes:\n- Full Adult Whole-Body CT scan (Axial / Coronal / Sagittal NIfTI slices)\n- 21 segmented organ domains overlaid on CT slices\n- 17 watertight 3D STL surface meshes: Left Kidney, Right Kidney, Left Lung, Right Lung, Heart, Liver, Stomach, Spleen, Pancreas, Bladder, Brain, Full Adult Skeleton, Left/Right Masseter Muscles, Left/Right Testes, and Body Shell.",
            "citation": item_summary["citation"],
            "readme": "Converted directly from USC Biomedical Imaging Group Digimouse open-access archive (neuroimage.usc.edu/neuro/Digimouse_Download).",
            "url": "https://neuroimage.usc.edu/neuro/Digimouse_Download",
        },
        "thumbnail": "",
        "images": [],
        "pdfs": [],
        "allBitstreams": [
            {"name": "ct_data.zip (USC Digimouse CT)", "sizeBytes": (raw_dir / "ct_data.zip").stat().st_size, "url": "https://neuroimage.usc.edu/mouse_atlas/ct_data.zip"},
            {"name": "atlas.zip (21-Organ Segmented Atlas)", "sizeBytes": (raw_dir / "atlas.zip").stat().st_size, "url": "https://neuroimage.usc.edu/mouse_atlas/atlas.zip"},
            {"name": "tesselated_atlas.zip (3D Mesh)", "sizeBytes": (raw_dir / "tesselated_atlas.zip").stat().st_size, "url": "https://neuroimage.usc.edu/mouse_atlas/tesselated_atlas.zip"},
        ],
        "skippedFiles": [],
    }

    with open(out_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"\nSUCCESS! USC Digimouse Adult Whole-Body Mouse CT + {len(meshes_manifest)} 3D STL organs built at:\n  {out_dir}")


if __name__ == "__main__":
    main()
