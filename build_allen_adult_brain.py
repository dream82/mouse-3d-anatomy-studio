#!/usr/bin/env python3
"""
Downloads and converts the official Allen Institute for Brain Science
Adult Mouse Brain Common Coordinate Framework v3 (CCFv3 — P56 Adult C57BL/6J)
into a standalone 3D STL + 3-Plane NIfTI Slice Atlas in eMouseAtlas 3D Studio,
AND embeds the major adult brain regions directly inside USC Digimouse's Adult Whole-Body Brain!

Zero external dependencies (Python 3.9+ standard library only).
"""

import gzip
import json
import struct
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

from convert_digimouse import write_nifti1_uint8
from embed_kidney_inside_mouse import box_of_tris, transform_tris
from optimize_ema102 import decimate_vertex_cluster, read_stl_triangles, write_binary_stl

ALLEN_BRAIN_UUID = "00000000-0000-4000-8000-000000000002"
DIGIMOUSE_UUID = "00000000-0000-4000-8000-000000000001"
BASE_URL = "https://download.alleninstitute.org/informatics-archive/current-release/mouse_ccf"
USER_AGENT = "eMouseAtlas-3D-Studio/2.0"

# (allen_structure_id, short_atlas_index, name, category, hex, rgb, is_shell, embed_in_body)
ALLEN_STRUCTURES = [
    (997,  1,  "Adult Whole Brain Shell (CCFv3)",     "outer_shell", "#cbd5e1", [203, 213, 225], True,  False),
    (315,  2,  "Isocortex (Neocortex)",               "nervous",     "#38bdf8", [56, 189, 248],  False, True),
    (1089, 3,  "Hippocampal Formation (Hippocampus)", "nervous",     "#34d399", [52, 211, 153],  False, True),
    (512,  4,  "Cerebellum",                          "nervous",     "#f472b6", [244, 114, 182], False, True),
    (549,  5,  "Thalamus",                            "nervous",     "#fb923c", [251, 146, 60],  False, True),
    (1097, 6,  "Hypothalamus",                        "nervous",     "#facc15", [250, 204, 21],  False, True),
    (672,  7,  "Caudoputamen (Striatum)",             "nervous",     "#a78bfa", [167, 139, 250], False, True),
    (56,   8,  "Nucleus Accumbens",                   "nervous",     "#c084fc", [192, 132, 252], False, True),
    (803,  9,  "Pallidum",                            "nervous",     "#818cf8", [129, 140, 248], False, True),
    (313,  10, "Midbrain",                            "nervous",     "#fb7185", [251, 113, 133], False, True),
    (771,  11, "Pons",                                "nervous",     "#f97316", [249, 115, 22],  False, True),
    (354,  12, "Medulla Oblongata",                   "nervous",     "#ec4899", [236, 72, 153],  False, True),
    (507,  13, "Main Olfactory Bulb",                 "nervous",     "#2dd4bf", [45, 212, 191],  False, True),
    (703,  14, "Cortical Subplate (Amygdala)",        "nervous",     "#e879f9", [232, 121, 249], False, True),
    (73,   15, "Ventricular Systems (Brain Ventricles)", "nervous",  "#22d3ee", [34, 211, 238],  False, True),
    (1009, 16, "Fiber Tracts (Corpus Callosum)",      "nervous",     "#e2e8f0", [226, 232, 240], False, True),
    (302,  17, "Superior Colliculus",                 "nervous",     "#f59e0b", [245, 158, 11],  False, False),
    (4,    18, "Inferior Colliculus",                 "nervous",     "#ef4444", [239, 68, 68],   False, False),
    (381,  19, "Substantia Nigra",                    "nervous",     "#6366f1", [99, 102, 241],  False, False),
    (749,  20, "Ventral Tegmental Area (VTA)",        "nervous",     "#14b8a6", [20, 184, 166],  False, False),
    (961,  21, "Piriform Cortex",                     "nervous",     "#84cc16", [132, 204, 22],  False, False),
    (453,  22, "Somatosensory Cortex",                "nervous",     "#0ea5e9", [14, 165, 233],  False, False),
    (500,  23, "Somatomotor Cortex",                  "nervous",     "#06b6d4", [6, 182, 212],   False, False),
    (669,  24, "Visual Cortex",                       "nervous",     "#10b981", [16, 185, 129],  False, False),
    (247,  25, "Auditory Cortex",                     "nervous",     "#eab308", [234, 179, 8],   False, False),
    (31,   26, "Anterior Cingulate Cortex",           "nervous",     "#f43f5e", [244, 63, 94],   False, False),
]


def http_get_bytes(url: str, timeout: int = 45) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def parse_obj_triangles(obj_text: str):
    verts = []
    tris = []
    for line in obj_text.splitlines():
        if line.startswith("v "):
            parts = line.split()
            if len(parts) >= 4:
                verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif line.startswith("f "):
            parts = line.split()[1:]
            idxs = []
            for p in parts:
                tok = p.split("/")[0]
                if tok:
                    idx = int(tok)
                    idxs.append(idx - 1 if idx > 0 else len(verts) + idx)
            for i in range(1, len(idxs) - 1):
                tris.append((verts[idxs[0]], verts[idxs[i]], verts[idxs[i + 1]]))
    return tris


def parse_nrrd(raw_bytes: bytes) -> Tuple[Dict[str, str], bytes]:
    sep = raw_bytes.find(b"\n\n")
    if sep == -1:
        sep = raw_bytes.find(b"\r\n\r\n")
        header_bytes = raw_bytes[:sep]
        body = raw_bytes[sep + 4 :]
    else:
        header_bytes = raw_bytes[:sep]
        body = raw_bytes[sep + 2 :]
    hdr = {}
    for line in header_bytes.decode("ascii", errors="ignore").splitlines():
        if ":" in line and not line.startswith("#"):
            k, v = line.split(":", 1)
            hdr[k.strip().lower()] = v.strip()
    if hdr.get("encoding", "").lower() in ("gzip", "gz"):
        body = gzip.decompress(body)
    return hdr, body


def main():
    base_dir = Path(__file__).parent / "data" / "models"
    out_dir = base_dir / ALLEN_BRAIN_UUID
    surf_dir = out_dir / "surfaces"
    surf_dir.mkdir(parents=True, exist_ok=True)

    print("[1/3] Downloading 26 Adult Mouse Brain 3D meshes from Allen Institute CCFv3...")

    def fetch_and_convert(spec):
        aid, sidx, name, cat, hex_c, rgb, is_shell, embed = spec
        url = f"{BASE_URL}/annotation/ccf_2017/structure_meshes/{aid}.obj"
        try:
            obj_bytes = http_get_bytes(url, timeout=45)
            tris = parse_obj_triangles(obj_bytes.decode("ascii", errors="ignore"))
            if not tris:
                return None
            opt = decimate_vertex_cluster(tris, 8000 if is_shell else 3000)
            slug = name.lower().replace("(", "").replace(")", "").replace("/", "_").replace(" ", "_")
            fname = f"allen_{aid}_{slug}.stl"
            out_path = surf_dir / fname
            write_binary_stl(out_path, opt)
            return (spec, fname, out_path.stat().st_size, len(opt), opt)
        except Exception as exc:
            print(f"      Skip {aid} ({name}): {exc}")
            return None

    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for res in pool.map(fetch_and_convert, ALLEN_STRUCTURES):
            if res is not None:
                results.append(res)
                spec, fname, sz, ntris, _ = res
                print(f"      ✓ {spec[2]:42s} -> {ntris:5,d} tris ({sz/1024:.0f} KB)")

    meshes_manifest = []
    domains_manifest = []
    embed_parts = []
    all_embed_tris = []

    for spec, fname, sz, _ntris, opt_tris in results:
        aid, sidx, name, cat, hex_c, rgb, is_shell, embed = spec
        meshes_manifest.append({
            "id": f"allen_{aid}",
            "index": sidx,
            "emapaId": f"ABA:{aid}",
            "name": name,
            "color": rgb,
            "hex": hex_c,
            "category": cat,
            "file": f"surfaces/{fname}",
            "filename": fname,
            "sizeBytes": sz,
            "isOuterShell": is_shell,
        })
        domains_manifest.append({
            "index": sidx,
            "emapaId": f"ABA:{aid}",
            "name": name,
            "rawLabel": f"ABA:{aid} {name}",
            "color": rgb,
            "hex": hex_c,
            "alpha": 1.0,
            "category": cat,
        })
        if embed:
            embed_parts.append((spec, fname, opt_tris))
            all_embed_tris.extend(opt_tris)

    # 2) Download & convert Allen CCFv3 100um Adult Mouse Brain Template Volume (average_template_100.nrrd)
    print("[2/3] Downloading Allen CCFv3 Adult Mouse Brain 100µm 3D Tomography Volume...")
    tpl_raw = http_get_bytes(f"{BASE_URL}/average_template/average_template_100.nrrd", timeout=45)
    tpl_hdr, tpl_body = parse_nrrd(tpl_raw)
    sizes = [int(x) for x in tpl_hdr["sizes"].split()]
    nx, ny, nz = sizes[0], sizes[1], sizes[2]
    dtype_str = tpl_hdr.get("type", "").lower()
    endian = "<" if tpl_hdr.get("endian", "little").lower() == "little" else ">"
    print(f"      average_template_100.nrrd: dims={nx}x{ny}x{nz}, type={dtype_str}")

    count = nx * ny * nz
    if "short" in dtype_str or "int16" in dtype_str:
        fmt = f"{endian}{count}H" if "unsigned" in dtype_str or "uint" in dtype_str else f"{endian}{count}h"
        vals = struct.unpack(fmt, tpl_body[: count * 2])
        mx = max(vals) or 1
        u8 = bytes(min(255, max(0, int((v / mx) * 255))) for v in vals)
    elif "float" in dtype_str:
        vals = struct.unpack(f"{endian}{count}f", tpl_body[: count * 4])
        mx = max(vals) or 1.0
        u8 = bytes(min(255, max(0, int((v / mx) * 255))) for v in vals)
    else:
        u8 = tpl_body[:count]

    tpl_nii = out_dir / "allen_adult_brain_100um_reference.nii"
    write_nifti1_uint8(tpl_nii, nx, ny, nz, (0.1, 0.1, 0.1), u8)
    print(f"      Wrote {tpl_nii.name} ({tpl_nii.stat().st_size / 1e6:.2f} MB)")

    # Write standalone Allen Adult Mouse Brain manifest
    item_summary = {
        "uuid": ALLEN_BRAIN_UUID,
        "title": "Adult Mouse Brain 3D & Slice Atlas (Allen Institute CCFv3, P56 C57BL/6J)",
        "emaId": "ADULT-BRAIN",
        "theilerStage": "ADULT",
        "theilerNum": 28,
        "age": "Adult P56",
        "specimenType": "Adult Mouse Brain",
        "collectionKey": "adult_ct",
        "collectionLabel": "Allen Institute Adult Mouse Brain CCFv3",
        "category": "3D Models",
        "handle": "",
        "handleUrl": "",
        "doi": "https://doi.org/10.1016/j.cell.2020.04.007",
        "datashareUrl": "https://portal.brain-map.org/",
        "citation": "Wang, Q., Ding, S. L., Li, Y., Royall, J., Feng, D., Lesnar, P., ... & Ng, L. (2020). The Allen Mouse Brain Common Coordinate Framework: a 3D reference atlas. Cell, 181(4), 936-953.",
        "abstract": "Official P56 Adult C57BL/6J Mouse Brain 3D Reference Atlas (Allen Institute for Brain Science CCFv3) featuring 26 segmented 3D brain structures (Isocortex, Hippocampus, Cerebellum, Thalamus, Hypothalamus, Striatum, Amygdala, Ventricles, Fiber Tracts, Midbrain, Pons, Medulla, Olfactory Bulb, Substantia Nigra, VTA, Motor/Sensory/Visual/Auditory Cortex) plus a real 100µm 3D two-photon serial tomography brain volume.",
        "subjects": ["Adult Mouse", "CCFv3", "Brain Atlas", "3D Anatomy", "Allen Institute"],
        "creators": ["Allen Institute for Brain Science (Seattle, USA)"],
        "rights": "Allen Institute Open Access Terms of Use",
        "featured": True,
    }

    manifest = {
        "uuid": ALLEN_BRAIN_UUID,
        "loadedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "item": item_summary,
        "domains": domains_manifest,
        "meshes": meshes_manifest,
        "meshCount": len(meshes_manifest),
        "nifti": {
            "reference": {"file": tpl_nii.name, "sizeBytes": tpl_nii.stat().st_size},
            "anatomy": None,
            "others": [],
        },
        "availableNifti": [
            {"name": tpl_nii.name, "sizeBytes": tpl_nii.stat().st_size, "url": f"{BASE_URL}/average_template/average_template_100.nrrd"}
        ],
        "texts": {
            "modelInfo": "Allen Institute Adult Mouse Brain Common Coordinate Framework v3 (P56 C57BL/6J Adult Mouse)\n\nContains 26 major segmented adult brain structures in 3D plus the 100µm 3D serial two-photon tomography brain volume.",
            "citation": item_summary["citation"],
            "readme": "Downloaded directly from Allen Institute open-access S3 archive (download.alleninstitute.org).",
            "url": "https://portal.brain-map.org/",
        },
        "thumbnail": "",
        "images": [],
        "pdfs": [],
        "allBitstreams": [
            {"name": "average_template_100.nrrd (Adult Mouse Brain 3D Volume)", "sizeBytes": len(tpl_raw), "url": f"{BASE_URL}/average_template/average_template_100.nrrd"},
            {"name": "CCFv3 Structure Meshes (26 3D Brain Regions)", "sizeBytes": sum(m["sizeBytes"] for m in meshes_manifest), "url": f"{BASE_URL}/annotation/ccf_2017/structure_meshes/"},
        ],
        "skippedFiles": [],
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # 3) Embed the 15 core Adult Brain regions snugly INSIDE USC Digimouse's Adult Whole-Body Brain!
    print("[3/3] Embedding 15 Allen CCFv3 Adult Brain regions INSIDE USC Digimouse's Adult Whole-Body Brain...")
    digi_dir = base_dir / DIGIMOUSE_UUID
    digi_mpath = digi_dir / "manifest.json"
    digi_manifest = json.loads(digi_mpath.read_text(encoding="utf-8"))
    digi_manifest["meshes"] = [x for x in digi_manifest["meshes"] if not str(x.get("id", "")).startswith("bdetaildigi")]

    digi_brain_tris = read_stl_triangles(digi_dir / "surfaces" / "digimouse_02_brain_adult_mouse.stl")
    _, _, dst_c, dst_s = box_of_tris(digi_brain_tris)
    _, _, src_c, src_s = box_of_tris(all_embed_tris)
    # Allen CCFv3 axes: X=anterior-posterior (13200), Y=dorsal-ventral (8000), Z=left-right (11400)
    # Digimouse axes:   X=left-right (9.2), Y=anterior-posterior (16.8), Z=ventral-dorsal (6.8)
    # Map Allen (Z, X, -Y) -> Digimouse (X, Y, Z) via perm=(2, 0, 1) with mirror_axis=2
    digi_surf = digi_dir / "surfaces"
    added_brain = 0
    for idx, (spec, orig_fname, opt_tris) in enumerate(embed_parts):
        aid, sidx, name, cat, hex_c, rgb, _, _ = spec
        fitted = transform_tris(
            decimate_vertex_cluster(opt_tris, 1200),
            src_c,
            src_s,
            dst_c,
            dst_s,
            perm=(2, 0, 1),
            mirror_axis=2,
            fill_ratio=0.82,
        )
        fname = f"bdetaildigi_{idx:02d}_{orig_fname}"
        out_p = digi_surf / fname
        write_binary_stl(out_p, fitted)
        added_brain += 1
        digi_manifest["meshes"].append({
            "id": f"bdetaildigi_{idx}",
            "index": 7,
            "emapaId": f"ABA:{aid}",
            "name": f"Brain: {name}",
            "color": rgb,
            "hex": hex_c,
            "category": "nervous",
            "file": f"surfaces/{fname}",
            "filename": fname,
            "sizeBytes": out_p.stat().st_size,
            "isOuterShell": False,
        })

    digi_manifest["meshCount"] = len(digi_manifest["meshes"])
    digi_mpath.write_text(json.dumps(digi_manifest, indent=2), encoding="utf-8")

    print(f"\nSUCCESS!")
    print(f"  1) Standalone Adult Mouse Brain 3D Atlas (Allen CCFv3): {len(meshes_manifest)} brain structures + 100µm 3D volume")
    print(f"  2) Adult Whole-Body Mouse (USC Digimouse): now {digi_manifest['meshCount']} structures (17 organs + 29 embedded Kidney parts + {added_brain} embedded Adult Brain regions)!")


if __name__ == "__main__":
    main()
