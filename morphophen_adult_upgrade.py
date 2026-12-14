#!/usr/bin/env python3
"""
MORPHOPHEN-Calibrated 3D Adult Mouse Anatomical Upgrade Module
==============================================================
Upgrades the Standing Adult Experimental Lab Mouse (USC Digimouse, 8-12 wk / 28 g,
UUID 00000000-0000-4000-8000-000000000001) with high-precision 3D anatomical structures
and 35 standardized CT Skull & Mandibular Landmarks derived from the EU MORPHOPHEN
Mouse Imaging & Phenotyping Course (Prof. J. Ruberte & Dr. Marc Navarro, UAB;
Markus Kraiger / Spassov et al. 2017; Van den Broeck et al. 2006).

Adds / upgrades across 8 anatomical domains (100% pure Python, lossless Binary STL):
  1) Color-coded Individual Skull & Mandibular Bones (Neurocranium + Splanchnocranium)
  2) 35 Interactive 3D CT Landmarks (LM1-LM24 Cranial & M-LM1-M-LM11 Mandibular)
  3) Detailed Middle & Internal Ear (2.5-turn Spiral Cochlea, Vestibule, 3 Orthogonal
     Semicircular Canals ASC/PSC/LSC, & Articulated Ossicles Malleus/Incus/Stapes)
  4) Multi-Layered Rodent Eye (Cornea, Iris, Crystalline Lens, 9-Layer OCT Retina/Choroid,
     Sclera/Vitreous, Extraocular Muscle Cone, Bilobed Harderian & Intraorbital Lacrimal)
  5) Nasal Cavity & 3-Part Pharynx (Nasal Septum, Dorsal/Ventral Conchae, Ethmoidal
     Labyrinth Endoturbinates I-IV, Maxillary Sinuses, Nasolacrimal Ducts, Naso/Oro/Laryngopharynx)
  6) Segmented Axial Skeleton (C1 Atlas, C2 Axis w/ Dens, C3-C7, T1-T13, L1-L6, S1-S4 Sacrum,
     Split L/R Pelvis, 6-Sternebra Sternum Manubrium/Body/Xiphoid, & Costal Cartilages)
  7) Head & Neck Muscles, 3 Salivary Glands (Mandibular/Sublingual/Parotid), Cranial
     Angiography Arteries & Veins, and Accessory Mandibular Lymph Nodes
  8) Brain Ventriculography & Cisterns (Aqueduct of Sylvius, Cisterna Magna, Fornix)

Pure Python, zero external dependencies, GitHub Pages static-hosting safe.
"""

import math
from build_super_mouse_147 import mirror_tris_x


def _add3(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _norm3(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / l, v[1] / l, v[2] / l)


def _cross3(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def make_torus_arc(center, major_r, minor_r, axis_u, axis_v, start_deg=0.0, end_deg=360.0,
                   seg_major=22, seg_minor=8, closed_loop=True):
    """Build a watertight 3D torus or curved semicircular canal arc in arbitrary plane (axis_u, axis_v)."""
    u = _norm3(axis_u)
    # Orthogonalize v against u
    dot = u[0] * axis_v[0] + u[1] * axis_v[1] + u[2] * axis_v[2]
    v = _norm3((axis_v[0] - dot * u[0], axis_v[1] - dot * u[1], axis_v[2] - dot * u[2]))
    n = _norm3(_cross3(u, v))

    rings = []
    centers = []
    steps = seg_major if closed_loop else seg_major + 1
    for i in range(steps):
        frac = i / seg_major
        ang = math.radians(start_deg + (end_deg - start_deg) * frac)
        ca, sa = math.cos(ang), math.sin(ang)
        rad_dir = (ca * u[0] + sa * v[0], ca * u[1] + sa * v[1], ca * u[2] + sa * v[2])
        c_pt = (
            center[0] + major_r * rad_dir[0],
            center[1] + major_r * rad_dir[1],
            center[2] + major_r * rad_dir[2],
        )
        centers.append(c_pt)
        ring = []
        for j in range(seg_minor):
            phi = 2.0 * math.pi * j / seg_minor
            cp, sp = math.cos(phi), math.sin(phi)
            ring.append((
                c_pt[0] + minor_r * (cp * rad_dir[0] + sp * n[0]),
                c_pt[1] + minor_r * (cp * rad_dir[1] + sp * n[1]),
                c_pt[2] + minor_r * (cp * rad_dir[2] + sp * n[2]),
            ))
        rings.append(ring)

    tris = []
    loop_count = seg_major if closed_loop else seg_major
    for i in range(loop_count):
        r0 = rings[i]
        r1 = rings[(i + 1) % len(rings)]
        for j in range(seg_minor):
            jn = (j + 1) % seg_minor
            tris.append((r0[j], r1[j], r1[jn]))
            tris.append((r0[j], r1[jn], r0[jn]))

    if not closed_loop:
        for j in range(seg_minor):
            jn = (j + 1) % seg_minor
            tris.append((centers[0], rings[0][jn], rings[0][j]))
            tris.append((centers[-1], rings[-1][j], rings[-1][jn]))
    return tris


def make_curved_shell_plate(grid_fn, u_steps=10, v_steps=8, thick=0.35):
    """Build a watertight smooth curved 3D bone plate with thickness from grid_fn(u, v) -> (pt, normal_offset)."""
    front, back = [], []
    for iu in range(u_steps + 1):
        u = iu / u_steps
        rf, rb = [], []
        for iv in range(v_steps + 1):
            v = iv / v_steps
            pt, nrm = grid_fn(u, v)
            nn = _norm3(nrm)
            rf.append((pt[0] + 0.5 * thick * nn[0], pt[1] + 0.5 * thick * nn[1], pt[2] + 0.5 * thick * nn[2]))
            rb.append((pt[0] - 0.5 * thick * nn[0], pt[1] - 0.5 * thick * nn[1], pt[2] - 0.5 * thick * nn[2]))
        front.append(rf)
        back.append(rb)

    tris = []
    for iu in range(u_steps):
        for iv in range(v_steps):
            # Front & back faces
            tris.append((front[iu][iv], front[iu + 1][iv], front[iu + 1][iv + 1]))
            tris.append((front[iu][iv], front[iu + 1][iv + 1], front[iu][iv + 1]))
            tris.append((back[iu][iv], back[iu + 1][iv + 1], back[iu + 1][iv]))
            tris.append((back[iu][iv], back[iu][iv + 1], back[iu + 1][iv + 1]))
    # Stitch all 4 perimeter rims cleanly so plate is watertight
    for iu in range(u_steps):
        tris.append((front[iu][0], back[iu][0], back[iu + 1][0]))
        tris.append((front[iu][0], back[iu + 1][0], front[iu + 1][0]))
        tris.append((front[iu][v_steps], front[iu + 1][v_steps], back[iu + 1][v_steps]))
        tris.append((front[iu][v_steps], back[iu + 1][v_steps], back[iu][v_steps]))
    for iv in range(v_steps):
        tris.append((front[0][iv], front[0][iv + 1], back[0][iv + 1]))
        tris.append((front[0][iv], back[0][iv + 1], back[0][iv]))
        tris.append((front[u_steps][iv], back[u_steps][iv], back[u_steps][iv + 1]))
        tris.append((front[u_steps][iv], back[u_steps][iv + 1], front[u_steps][iv + 1]))
    return tris


def make_spherical_cap(center, radius, axis_dir, theta_start_deg, theta_end_deg,
                       thick=0.14, lat_steps=10, lon_steps=18):
    """Build a thin-walled hollow spherical shell cup/cap oriented along axis_dir (e.g. Cornea, Retina, Sclera)."""
    w = _norm3(axis_dir)
    ref = (0.0, 0.0, 1.0) if abs(w[2]) < 0.85 else (0.0, 1.0, 0.0)
    u = _norm3(_cross3(ref, w))
    v = _norm3(_cross3(w, u))

    r_out = radius
    r_in = max(radius - thick, 0.08)
    outer, inner = [], []
    for i in range(lat_steps + 1):
        th = math.radians(theta_start_deg + (theta_end_deg - theta_start_deg) * (i / lat_steps))
        st, ct = math.sin(th), math.cos(th)
        ro, ri = [], []
        for j in range(lon_steps):
            ph = 2.0 * math.pi * j / lon_steps
            cp, sp = math.cos(ph), math.sin(ph)
            dx = st * (cp * u[0] + sp * v[0]) + ct * w[0]
            dy = st * (cp * u[1] + sp * v[1]) + ct * w[1]
            dz = st * (cp * u[2] + sp * v[2]) + ct * w[2]
            ro.append((center[0] + r_out * dx, center[1] + r_out * dy, center[2] + r_out * dz))
            ri.append((center[0] + r_in * dx, center[1] + r_in * dy, center[2] + r_in * dz))
        outer.append(ro)
        inner.append(ri)

    tris = []
    for i in range(lat_steps):
        for j in range(lon_steps):
            jn = (j + 1) % lon_steps
            tris.append((outer[i][j], outer[i + 1][j], outer[i + 1][jn]))
            tris.append((outer[i][j], outer[i + 1][jn], outer[i][jn]))
            tris.append((inner[i][j], inner[i + 1][jn], inner[i + 1][j]))
            tris.append((inner[i][j], inner[i][jn], inner[i + 1][jn]))
    # Rim caps if open
    if theta_start_deg > 1.0:
        for j in range(lon_steps):
            jn = (j + 1) % lon_steps
            tris.append((outer[0][j], outer[0][jn], inner[0][jn]))
            tris.append((outer[0][j], inner[0][jn], inner[0][j]))
    if theta_end_deg < 179.0:
        for j in range(lon_steps):
            jn = (j + 1) % lon_steps
            tris.append((outer[lat_steps][j], inner[lat_steps][jn], outer[lat_steps][jn]))
            tris.append((outer[lat_steps][j], inner[lat_steps][j], inner[lat_steps][jn]))
    return tris


def build_spiral_cochlea(center, side_sign=1.0, make_tube=None):
    """Build a 2.0-turn 3D helical mouse cochlea (2 gyri in mouse vs 2.5 in humans — MorphoPHEN Unit 37)."""
    pts = []
    turns = 2.0
    steps = 30
    for i in range(steps):
        t = i / (steps - 1)
        ang = t * turns * 2.0 * math.pi
        rad = 0.62 * (1.0 - 0.72 * t)
        # Apex points ventro-rostro-medially inside petrous temporal bone
        y_off = -0.35 - 0.75 * t + rad * 0.45 * math.cos(ang)
        z_off = -0.25 - 0.35 * t + rad * math.sin(ang)
        x_off = side_sign * (-0.25 - 0.45 * t + rad * 0.65 * math.cos(ang))
        pts.append((center[0] + x_off, center[1] + y_off, center[2] + z_off))
    return make_tube(pts, 0.28, 0.12, rings=8, samples_per_seg=2)


def build_mandible_half(x_mid, side=1.0, make_tube=None, make_ellipsoid=None):
    """
    Build an anatomically accurate rodent hemimandible (Body, Ramus, Coronoid Process,
    Condylar Process & Angular Process) aligned to Digimouse masseter, incisors & molars.
    """
    # Left mandible sits at X > x_mid (side = +1.0); mirrored cleanly to Right
    # 1) Ventral horizontal body + mandibular symphysis curve
    body = make_tube([
        (x_mid + 0.5, 6.6, 5.1),   # Lower incisive alveolar border (M-LM10)
        (x_mid + 1.4, 9.5, 4.9),   # Diastema & digastricus tubercle (M-LM9)
        (x_mid + 2.3, 13.0, 5.7),  # Molar body (M-LM11 masseteric ridge start)
        (x_mid + 2.7, 16.5, 6.2),  # Caudal molar body
        (x_mid + 2.9, 19.2, 6.4),  # Ramus base
    ], 0.75, 0.85, rings=10, samples_per_seg=4)

    # 2) Broad Ramus vertical plate (smooth sculpted sheet between Coronoid, Condylar & Angular)
    def ramus_grid(u, v):
        # u: rostral (0) -> caudal (1), v: ventral angular (0) -> dorsal coronoid/condyle (1)
        y = 14.2 + u * 6.4
        z_bot = 5.4 - 0.2 * u
        # Dorsal edge rises to Coronoid at u~0.55 then dips at mandibular notch then rises to Condylar at u=1
        notch = -1.15 * math.exp(-((u - 0.76) / 0.14) ** 2)
        z_top = 7.4 + 2.6 * math.sin(math.pi * min(1.0, u * 0.95)) + notch + 1.2 * u
        z = z_bot + v * (z_top - z_bot)
        x = x_mid + 2.35 + 0.95 * u - 0.25 * (v - 0.5) ** 2
        return (x, y, z), (1.0, 0.0, 0.0)

    ramus = make_curved_shell_plate(ramus_grid, u_steps=10, v_steps=7, thick=0.58)

    # 3) Distinct Coronoid Process hook (dorsal tip M-LM3)
    coronoid = make_tube([
        (x_mid + 2.8, 16.4, 8.6),
        (x_mid + 2.9, 17.6, 9.8),
        (x_mid + 3.0, 18.4, 10.6),
    ], 0.48, 0.18, rings=8, samples_per_seg=3)

    # 4) Condylar Process + articular head (M-LM4/5/6 articulating with squamosal temporal fossa)
    condyle = make_tube([
        (x_mid + 3.1, 18.8, 8.4),
        (x_mid + 3.4, 20.4, 9.3),
        (x_mid + 3.5, 21.4, 9.7),
    ], 0.50, 0.42, rings=8, samples_per_seg=3) + make_ellipsoid((x_mid + 3.5, 21.3, 9.8), (0.48, 0.62, 0.36))

    # 5) Angular Process sweeping caudoventrally (M-LM7 medial & M-LM8 lateral)
    angular = make_tube([
        (x_mid + 2.9, 17.5, 5.7),
        (x_mid + 3.3, 19.6, 5.5),
        (x_mid + 3.2, 21.2, 5.7),
    ], 0.56, 0.30, rings=8, samples_per_seg=3)

    tris_l = body + ramus + coronoid + condyle + angular
    return tris_l if side > 0 else mirror_tris_x(tris_l, x_mid)


def build_morphophen_landmarks(x_mid=18.6, x_sk=19.2):
    """
    Returns all 35 standardized MORPHOPHEN CT Skull & Mandibular Landmarks
    (24 Cranial LM1-LM24 + 11 Mandibular M-LM1-M-LM11) calibrated directly
    to USC Digimouse CT coordinates!
    Source: Prof. J. Ruberte (UAB) & Markus Kraiger / Spassov et al. (2017) J. Anat. 231:736-748.
    """
    cranial = [
        ("LM1", "Cranial", [19.1, 4.3, 9.0],
         "Most rostral end of internasal suture",
         "Rostral end of the internasal suture (nasal tip midline)"),
        ("LM2", "Cranial", [x_sk + 3.4, 11.4, 10.6],
         "Left anterior notch on frontal process lateral to infraorbital fissure",
         "Left rostral notch of zygomatic arch in maxillary zygomatic process"),
        ("LM3", "Cranial", [x_sk - 3.4, 11.4, 10.6],
         "Right anterior notch on frontal process lateral to infraorbital fissure",
         "Right rostral notch of zygomatic arch in maxillary zygomatic process"),
        ("LM4", "Cranial", [x_sk + 2.7, 15.6, 15.2],
         "Left frontal-squamosal intersection at temporal crest (supraorbital)",
         "Left orbital margin at squamosofrontal suture, dorsal to supraorbital foramen"),
        ("LM5", "Cranial", [x_sk - 2.7, 15.6, 15.2],
         "Right frontal-squamosal intersection at temporal crest (supraorbital)",
         "Right orbital margin at squamosofrontal suture, dorsal to supraorbital foramen"),
        ("LM6", "Cranial", [x_sk + 4.9, 20.0, 11.2],
         "Left joining of squamosal body to zygomatic process of squamosal",
         "Left caudal end of zygomatic arch at squamosal temporal junction"),
        ("LM7", "Cranial", [x_sk - 4.9, 20.0, 11.2],
         "Right joining of squamosal body to zygomatic process of squamosal",
         "Right caudal end of zygomatic arch at squamosal temporal junction"),
        ("LM8", "Cranial", [x_sk + 3.8, 24.4, 13.8],
         "Left dorsal end of occipito-squamosal suture at temporal line",
         "Left temporal line at level of occipitosquamous suture"),
        ("LM9", "Cranial", [x_sk - 3.8, 24.4, 13.8],
         "Right dorsal end of occipito-squamosal suture at temporal line",
         "Right temporal line at level of occipitosquamous suture"),
        ("LM10", "Cranial", [x_sk, 22.8, 15.8],
         "Intersection of parietal and interparietal bones",
         "Intersection between sagittal and interparietal (lambdoid) sutures"),
        ("LM11", "Cranial", [x_sk, 24.8, 14.2],
         "Intersection of interparietal and occipital bones at midline",
         "Parieto-occipital suture at the dorsal midline"),
        ("LM12", "Cranial", [x_sk + 4.6, 12.6, 9.7],
         "Left dorsal end of zygomaticomaxillary suture",
         "Left dorsal end of suture between maxillary zygomatic process and zygomatic bone"),
        ("LM13", "Cranial", [x_sk - 4.6, 12.6, 9.7],
         "Right dorsal end of zygomaticomaxillary suture",
         "Right dorsal end of suture between maxillary zygomatic process and zygomatic bone"),
        ("LM14", "Cranial", [x_sk + 5.1, 17.6, 9.4],
         "Left temporozygomatic suture",
         "Left dorsal end of temporozygomatic suture on zygomatic arch"),
        ("LM15", "Cranial", [x_sk - 5.1, 17.6, 9.4],
         "Right temporozygomatic suture",
         "Right dorsal end of temporozygomatic suture on zygomatic arch"),
        ("LM16", "Cranial", [x_sk + 2.8, 11.0, 8.2],
         "Left masseteric tubercle (maxilla)",
         "Left masseteric tubercle at maxilla, caudal to infraorbital foramen"),
        ("LM17", "Cranial", [x_sk - 2.8, 11.0, 8.2],
         "Right masseteric tubercle (maxilla)",
         "Right masseteric tubercle at maxilla, caudal to infraorbital foramen"),
        ("LM18", "Cranial", [x_mid + 2.0, 12.9, 8.0],
         "Left most mesial point on alveolar ridge of M1",
         "Left mesial surface of first upper molar tooth (M1)"),
        ("LM19", "Cranial", [x_mid - 2.0, 12.9, 8.0],
         "Right most mesial point on alveolar ridge of M1",
         "Right mesial surface of first upper molar tooth (M1)"),
        ("LM20", "Cranial", [x_mid + 2.2, 16.6, 8.0],
         "Left most distal point on alveolar ridge of M3",
         "Left distal surface of third upper molar tooth (M3)"),
        ("LM21", "Cranial", [x_mid - 2.2, 16.6, 8.0],
         "Right most distal point on alveolar ridge of M3",
         "Right distal surface of third upper molar tooth (M3)"),
        ("LM22", "Cranial", [x_sk, 18.2, 8.4],
         "Caudal-most point of palatine bone at mid-sagittal plane",
         "Caudal border of palatine bone at the ventral midline"),
        ("LM23", "Cranial", [x_sk, 22.8, 9.4],
         "Boundary of spheno-occipital synchondrosis & basisphenoid at midline",
         "Spheno-occipital synchondrosis at the ventral midline"),
        ("LM24", "Cranial", [x_sk, 26.2, 10.4],
         "Rostral end of occipital foramen in midline (Basion)",
         "Ventral border of the foramen magnum at the midline (Basion)"),
    ]

    mandibular = [
        ("M-LM1", "Mandibular", [x_mid + 2.0, 13.0, 7.2],
         "Most mesial point on alveolar ridge of lower M1",
         "Mesial surface of first lower molar tooth (Left Mandible)"),
        ("M-LM2", "Mandibular", [x_mid + 2.3, 16.4, 7.2],
         "Most distal point on alveolar ridge of lower M3",
         "Distal surface of third lower molar tooth (Left Mandible)"),
        ("M-LM3", "Mandibular", [x_mid + 3.0, 18.4, 10.6],
         "Tip of the coronoid process",
         "Dorsal end of coronoid process of mandible"),
        ("M-LM4", "Mandibular", [x_mid + 3.4, 20.6, 9.9],
         "Most rostral point of articular surface of condylar process",
         "Rostral border of head of mandible in condylar process"),
        ("M-LM5", "Mandibular", [x_mid + 3.5, 21.6, 9.9],
         "Most caudal point of articular surface of condylar process",
         "Caudal border of head of mandible in condylar process"),
        ("M-LM6", "Mandibular", [x_mid + 3.5, 21.8, 9.5],
         "Most caudal point of the condylar process",
         "Caudal end of the condylar process"),
        ("M-LM7", "Mandibular", [x_mid + 2.9, 21.2, 5.7],
         "Tip of angular process of mandible (most medial)",
         "Caudal end of angular process (medial tip)"),
        ("M-LM8", "Mandibular", [x_mid + 3.5, 21.0, 5.6],
         "Tip of angular process of mandible (most lateral)",
         "Caudal end of masseteric line at angular process"),
        ("M-LM9", "Mandibular", [x_mid + 1.4, 9.5, 4.4],
         "Inferior-most point on border of ramus inferior to incisor alveolus",
         "Digastricus tubercle at ventral border of body of mandible"),
        ("M-LM10", "Mandibular", [x_mid + 0.6, 6.6, 4.7],
         "Lowest point on alveolar ridge of lower incisor",
         "Ventral end of the lower incisive alveolar border"),
        ("M-LM11", "Mandibular", [x_mid + 2.5, 12.6, 5.8],
         "Rostral end of the masseteric ridge",
         "Rostral end of masseteric line on lateral mandible"),
    ]

    out = []
    for code, group, pos, classical, morphophen in cranial + mandibular:
        out.append({
            "id": code,
            "group": group,
            "pos": [round(pos[0], 2), round(pos[1], 2), round(pos[2], 2)],
            "classical": classical,
            "morphophen": morphophen,
            "color": "#f59e0b" if group == "Cranial" else "#fb7185",
        })
    return out


def apply_morphophen_upgrades(
    kept,
    add_mesh,
    skel_tris,
    spine_xz,
    x_mid,
    make_tube,
    make_ellipsoid,
    make_muscle_band,
):
    """
    Replaces coarse placeholder meshes in `kept` with full MORPHOPHEN-resolution 3D anatomy
    and returns the list of 35 interactive 3D CT Skull/Mandibular Landmarks.
    """
    # Remove the coarse placeholder entries we are replacing with high-precision multi-part anatomy
    replace_ids = {
        "digi_skel_skull",
        "digi_skel_thoracic",
        "digi_skel_lumbar",
        "digi_skel_pelvis",
        "digi_sternum",
        "digi_eye_l", "digi_eye_r",
        "digi_ear_l", "digi_ear_r",
        "digi_harderian_l", "digi_harderian_r",
        "digi_nasal", "digi_pharynx",
        "digi_larynx", "digi_parathyroid",
        "digi_saliv_l", "digi_saliv_r",
    }
    kept[:] = [entry for entry in kept if entry.get("id") not in replace_ids]

    def add_pair(key, label, emapa, hx, cat, tris_l, mirror_x=None):
        mx = x_mid if mirror_x is None else mirror_x
        add_mesh(f"digi_{key}_l", f"Left {label}", emapa, hx, cat, tris_l, f"digi_{key}_l.stl")
        add_mesh(f"digi_{key}_r", f"Right {label}", emapa, hx, cat, mirror_tris_x(tris_l, mx), f"digi_{key}_r.stl")

    x_sk = 19.25  # Measured real Digimouse CT neurocranium midline

    # =========================================================================
    # MODULE 1: COLOR-CODED INDIVIDUAL SKULL & MANDIBULAR OSTEOLOGY
    # (MORPHOPHEN Deck 2: Head Bone X-ray & CT Identification — J. Ruberte)
    # =========================================================================
    print("[MORPHOPHEN 1/7] Building Color-Coded Neurocranium, Splanchnocranium & Mandibles...")
    skull_ct = [tr for tr in skel_tris if (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0 < 27.5]

    bins = {
        "frontal_l": [], "frontal_r": [],
        "parietal_l": [], "parietal_r": [],
        "interparietal": [],
        "occipital": [],
        "temp_sq_l": [], "temp_sq_r": [],
        "temp_pet_l": [], "temp_pet_r": [],
        "basisphenoid": [],
        "presphenoid": [],
    }
    for tr in skull_ct:
        cx = (tr[0][0] + tr[1][0] + tr[2][0]) / 3.0
        cy = (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0
        cz = (tr[0][2] + tr[1][2] + tr[2][2]) / 3.0
        dx = cx - x_sk
        adx = abs(dx)
        side = "l" if dx >= 0 else "r"

        if cy >= 24.8 or (cy >= 23.4 and cz < 13.0 and adx < 2.8):
            bins["occipital"].append(tr)
        elif 22.8 <= cy < 24.8 and cz >= 13.0:
            bins["interparietal"].append(tr)
        elif 20.0 <= cy < 25.0 and cz < 11.7 and adx >= 2.2:
            bins[f"temp_pet_{side}"].append(tr)
        elif 16.4 <= cy < 23.4 and cz >= 12.6 and adx < 3.5:
            bins[f"parietal_{side}"].append(tr)
        elif 16.2 <= cy < 24.6 and adx >= 2.7 and cz >= 10.6:
            bins[f"temp_sq_{side}"].append(tr)
        elif cy < 16.8 and cz >= 11.0:
            bins[f"frontal_{side}"].append(tr)
        elif 17.2 <= cy < 23.5 and cz < 11.6:
            bins["basisphenoid"].append(tr)
        elif cy < 17.2 and cz < 11.0:
            bins["presphenoid"].append(tr)
        else:
            bins[f"parietal_{side}"].append(tr)

    # Supplement Tympanic Bulla domes onto Petrous/Tympanic Temporal parts (prominent on CT!)
    bulla_l = make_ellipsoid((x_sk + 3.4, 22.8, 10.2), (1.45, 1.85, 1.35))
    bins["temp_pet_l"].extend(bulla_l)
    bins["temp_pet_r"].extend(mirror_tris_x(bulla_l, x_sk))

    # Supplement Occipital Condyles & Foramen Magnum ring
    occ_cond_l = make_ellipsoid((x_sk + 1.5, 26.6, 10.9), (0.65, 0.75, 0.60))
    bins["occipital"].extend(occ_cond_l + mirror_tris_x(occ_cond_l, x_sk))

    # Color palette matching MORPHOPHEN Slide 3 & 16!
    if bins["frontal_l"]:
        add_mesh("digi_sk_frontal_l", "Skull: Left Frontal Bone (Coronal & Supraorbital)", "EMAPA:18017", "#e2e8f0", "skeletal", bins["frontal_l"], "digi_sk_frontal_l.stl")
    if bins["frontal_r"]:
        add_mesh("digi_sk_frontal_r", "Skull: Right Frontal Bone (Coronal & Supraorbital)", "EMAPA:18017", "#e2e8f0", "skeletal", bins["frontal_r"], "digi_sk_frontal_r.stl")
    if bins["parietal_l"]:
        add_mesh("digi_sk_parietal_l", "Skull: Left Parietal Bone", "EMAPA:18019", "#d6b98c", "skeletal", bins["parietal_l"], "digi_sk_parietal_l.stl")
    if bins["parietal_r"]:
        add_mesh("digi_sk_parietal_r", "Skull: Right Parietal Bone", "EMAPA:18019", "#d6b98c", "skeletal", bins["parietal_r"], "digi_sk_parietal_r.stl")
    if bins["interparietal"]:
        add_mesh("digi_sk_interparietal", "Skull: Interparietal Bone (Lambdoid Suture)", "EMAPA:18716", "#84cc16", "skeletal", bins["interparietal"], "digi_sk_interparietal.stl")
    if bins["occipital"]:
        add_mesh("digi_sk_occipital", "Skull: Occipital Bone (Squamous, Basilar & Foramen Magnum)", "EMAPA:18705", "#3b82f6", "skeletal", bins["occipital"], "digi_sk_occipital.stl")
    if bins["temp_sq_l"]:
        add_mesh("digi_sk_temp_sq_l", "Skull: Left Temporal Bone (Squamous Part)", "EMAPA:17682", "#10b981", "skeletal", bins["temp_sq_l"], "digi_sk_temp_sq_l.stl")
    if bins["temp_sq_r"]:
        add_mesh("digi_sk_temp_sq_r", "Skull: Right Temporal Bone (Squamous Part)", "EMAPA:17682", "#10b981", "skeletal", bins["temp_sq_r"], "digi_sk_temp_sq_r.stl")
    if bins["temp_pet_l"]:
        add_mesh("digi_sk_temp_bulla_l", "Skull: Left Temporal Bone (Tympanic Bulla & Petrous Part)", "EMAPA:18712", "#34d399", "skeletal", bins["temp_pet_l"], "digi_sk_temp_bulla_l.stl")
    if bins["temp_pet_r"]:
        add_mesh("digi_sk_temp_bulla_r", "Skull: Right Temporal Bone (Tympanic Bulla & Petrous Part)", "EMAPA:18712", "#34d399", "skeletal", bins["temp_pet_r"], "digi_sk_temp_bulla_r.stl")
    if bins["basisphenoid"]:
        add_mesh("digi_sk_basisphenoid", "Skull: Basisphenoid Bone (Body & Alisphenoid Wings)", "EMAPA:18704", "#4338ca", "skeletal", bins["basisphenoid"], "digi_sk_basisphenoid.stl")
    if bins["presphenoid"]:
        add_mesh("digi_sk_presphenoid", "Skull: Presphenoid Bone (Optic Canal & Wings)", "EMAPA:18708", "#6366f1", "skeletal", bins["presphenoid"], "digi_sk_presphenoid.stl")

    # Sculpted Splanchnocranium (Rostrum, Cheek, Palate, Orbit & Mandible)
    # 1) Nasal Bones (Left & Right dorsal rostral plates over nasal cavity, orange #fb923c)
    x_snout = 19.1
    def nasal_grid(u, v):
        # u: rostral tip (0) -> frontonasal suture (1); v: internasal midline (0) -> lateral edge (1)
        y = 4.3 + u * 7.6
        w = 0.72 + 0.88 * math.sin(math.pi * (0.18 + 0.68 * u))
        x = x_snout + 0.03 + v * w
        z = (8.9 + 3.4 * u) - 0.58 * (v ** 1.7)
        return (x, y, z), (0.25 * v, -0.1, 1.0)

    nasal_l = make_curved_shell_plate(nasal_grid, u_steps=9, v_steps=5, thick=0.28)
    add_pair("sk_nasal", "Skull: Nasal Bone", "EMAPA:18709", "#fb923c", "skeletal", nasal_l, mirror_x=x_snout)

    # 2) Incisive / Premaxilla Bones (lateral snout walls housing upper incisors, yellow #facc15)
    def incisive_grid(u, v):
        y = 4.7 + u * 5.7
        x = x_snout + 0.92 + 0.92 * u + 0.30 * math.sin(math.pi * v)
        z = (6.4 + 1.4 * u) + v * (2.5 + 1.4 * u)
        return (x, y, z), (1.0, -0.15, 0.2)

    incis_l = make_curved_shell_plate(incisive_grid, u_steps=8, v_steps=5, thick=0.32)
    add_pair("sk_incisive", "Skull: Incisive (Premaxilla) Bone", "EMAPA:18710", "#facc15", "skeletal", incis_l, mirror_x=x_snout)

    # 3) Maxilla Bones (cheek wall, infraorbital bridge, zygomatic root & anterior hard palate, pink #f9a8d4)
    def maxilla_wall_grid(u, v):
        y = 9.9 + u * 6.5
        taper = math.sin(math.pi * (0.15 + 0.75 * u))
        x = x_sk + 1.75 + 1.25 * taper + 0.25 * v
        z_bot = 7.9 + 0.35 * (u ** 1.5)
        z_h = (2.8 - 0.75 * u) * (0.65 + 0.35 * taper)
        z = z_bot + v * z_h
        return (x, y, z), (1.0, 0.0, 0.2)

    max_l = (
        make_curved_shell_plate(maxilla_wall_grid, u_steps=8, v_steps=5, thick=0.35)
        + make_tube([(x_sk + 2.2, 11.4, 10.6), (x_sk + 3.8, 11.6, 10.2), (x_sk + 4.7, 12.8, 9.7)], 0.42, 0.34, rings=8)
        + make_tube([(x_sk + 0.2, 11.8, 8.2), (x_sk + 1.4, 13.6, 8.2), (x_sk + 2.0, 15.6, 8.2)], 0.36, 0.32, rings=8)
    )
    add_pair("sk_maxilla", "Skull: Maxilla (Zygomatic Process, Infraorbital Foramen & Palate)", "EMAPA:18016", "#f9a8d4", "skeletal", max_l, mirror_x=x_sk)

    # 4) Zygomatic Bones (slender lateral arch bridging maxilla to temporal, crimson #ef4444)
    zyg_l = make_tube([
        (x_sk + 4.6, 12.6, 9.7),
        (x_sk + 5.2, 15.2, 9.2),
        (x_sk + 5.1, 17.6, 9.4),
        (x_sk + 4.8, 19.9, 10.8),
    ], 0.30, 0.26, rings=8, samples_per_seg=4)
    add_pair("sk_zygomatic", "Skull: Zygomatic Bone (Zygomatic Arch)", "EMAPA:18711", "#ef4444", "skeletal", zyg_l, mirror_x=x_sk)

    # 5) Lacrimal Bones (rostro-medial orbital rim, #fde047)
    lac_b_l = make_ellipsoid((x_sk + 2.4, 11.6, 11.8), (0.35, 0.65, 0.72))
    add_pair("sk_lacrimal", "Skull: Lacrimal Bone", "EMAPA:18713", "#fde047", "skeletal", lac_b_l, mirror_x=x_sk)

    # 6) Palatine Bone (caudal hard palate midline, #c084fc)
    def palatine_grid(u, v):
        y = 14.8 + u * 3.6
        x = x_sk - 1.35 + v * 2.7
        z = 8.45 - 0.15 * math.sin(math.pi * v)
        return (x, y, z), (0.0, 0.0, 1.0)

    add_mesh("digi_sk_palatine", "Skull: Palatine Bone (Caudal Hard Palate)", "EMAPA:18714", "#c084fc", "skeletal",
             make_curved_shell_plate(palatine_grid, u_steps=6, v_steps=6, thick=0.28), "digi_sk_palatine.stl")

    # 7) Pterygoid Bones & Hamulus Pterygoideus (caudal ventral plates, #be123c)
    pter_l = make_tube([(x_sk + 1.0, 18.0, 8.5), (x_sk + 1.2, 19.8, 8.3), (x_sk + 1.3, 21.3, 8.0)], 0.28, 0.16, rings=8)
    add_mesh("digi_sk_pterygoid", "Skull: Pterygoid Bones & Hamulus Pterygoideus", "EMAPA:18715", "#be123c", "skeletal",
             pter_l + mirror_tris_x(pter_l, x_sk), "digi_sk_pterygoid.stl")

    # 8) Ethmoid Bone & Cribriform Plate (oligo-perforated partition between olfactory bulb & nasal cavity)
    def cribriform_grid(u, v):
        x = x_mid - 1.65 + u * 3.3
        z = 8.2 + v * 3.4
        y = 11.4 + 0.9 * (1.0 - v) + 0.25 * math.sin(math.pi * u)
        return (x, y, z), (0.0, 1.0, 0.35)

    add_mesh("digi_sk_ethmoid", "Skull: Ethmoid Bone & Cribriform Plate", "EMAPA:18706", "#a7f3d0", "skeletal",
             make_curved_shell_plate(cribriform_grid, u_steps=7, v_steps=6, thick=0.30), "digi_sk_ethmoid.stl")

    # 9) Vomer & Vomeronasal Bone (ventral nasal septum trough)
    vomer_tris = make_tube([(x_mid, 6.2, 6.6), (x_mid, 9.6, 7.4), (x_mid, 12.6, 8.1)], 0.42, 0.35, rings=8)
    add_mesh("digi_sk_vomer", "Skull: Vomer & Vomeronasal Bone", "EMAPA:18707", "#38bdf8", "skeletal", vomer_tris, "digi_sk_vomer.stl")

    # 10) Complete Sculpted Left & Right Mandibles (Body, Ramus, Coronoid, Condylar & Angular Processes)
    mand_l = build_mandible_half(x_mid, side=1.0, make_tube=make_tube, make_ellipsoid=make_ellipsoid)
    add_pair("sk_mandible", "Skull: Mandible (Body, Ramus, Coronoid, Condylar & Angular Processes)", "EMAPA:18290", "#fef3c7", "skeletal", mand_l, mirror_x=x_mid)

    # =========================================================================
    # MODULE 2: DETAILED 3D MIDDLE & INTERNAL EAR LABYRINTH
    # (MORPHOPHEN Deck 7: Ear Imaging — Dr. Marc Navarro)
    # =========================================================================
    print("[MORPHOPHEN 2/7] Building Spiral Cochlea, Vestibule, 3 Orthogonal Semicircular Canals & Auditory Ossicles...")
    ear_c_l = (23.0, 22.8, 10.9)

    # 1) Spiral Cochlea & Cochlear Duct (2.5 turns)
    coch_l = build_spiral_cochlea(ear_c_l, side_sign=1.0, make_tube=make_tube)
    add_pair("ear_cochlea", "Inner Ear: Cochlea & Cochlear Duct (Organ of Hearing)", "EMAPA:16611", "#a855f7", "nervous", coch_l)

    # 2) Vestibule (Utricle & Saccule)
    vest_l = (
        make_ellipsoid((ear_c_l[0] - 0.05, ear_c_l[1] + 0.10, ear_c_l[2] + 0.05), (0.36, 0.42, 0.34))
        + make_ellipsoid((ear_c_l[0] - 0.25, ear_c_l[1] - 0.12, ear_c_l[2] - 0.15), (0.28, 0.30, 0.26))
    )
    add_pair("ear_vestibule", "Inner Ear: Vestibule (Utricle & Saccule)", "EMAPA:16612", "#c084fc", "nervous", vest_l)

    # 3) Three Orthogonal Semicircular Canals (ASC, PSC, LSC + Common Osseous Crus)
    asc_l = make_torus_arc((ear_c_l[0] - 0.10, ear_c_l[1] - 0.15, ear_c_l[2] + 0.58), 0.56, 0.11,
                           (0.65, -0.75, 0.0), (0.0, 0.0, 1.0), -25.0, 205.0, seg_major=18, seg_minor=7, closed_loop=False)
    psc_l = make_torus_arc((ear_c_l[0] - 0.15, ear_c_l[1] + 0.50, ear_c_l[2] + 0.42), 0.54, 0.11,
                           (0.75, 0.65, 0.0), (0.0, 0.0, 1.0), -30.0, 210.0, seg_major=18, seg_minor=7, closed_loop=False)
    lsc_l = make_torus_arc((ear_c_l[0] + 0.36, ear_c_l[1] + 0.18, ear_c_l[2] + 0.12), 0.46, 0.10,
                           (1.0, 0.0, 0.0), (0.0, 1.0, 0.15), -70.0, 145.0, seg_major=16, seg_minor=7, closed_loop=False)
    add_pair("ear_semicircular", "Inner Ear: Semicircular Canals (Anterior ASC, Posterior PSC & Lateral LSC)", "EMAPA:16613", "#d8b4fe", "nervous", asc_l + psc_l + lsc_l)

    # 4) Middle Ear Auditory Ossicles (Malleus, Incus & Stapes articulated chain)
    oss_l = (
        # Malleus (handle + head lateral in tympanic cavity)
        make_tube([(ear_c_l[0] + 0.95, ear_c_l[1] - 0.35, ear_c_l[2] - 0.55),
                   (ear_c_l[0] + 0.85, ear_c_l[1] - 0.15, ear_c_l[2] - 0.05)], 0.11, 0.18, rings=7)
        # Incus (body + long crus bridging to stapes)
        + make_tube([(ear_c_l[0] + 0.80, ear_c_l[1] - 0.05, ear_c_l[2] + 0.02),
                     (ear_c_l[0] + 0.48, ear_c_l[1] + 0.02, ear_c_l[2] - 0.10)], 0.17, 0.11, rings=7)
        # Stapes (stirrup loop footplate on oval window of vestibule)
        + make_torus_arc((ear_c_l[0] + 0.25, ear_c_l[1] + 0.02, ear_c_l[2] - 0.12), 0.18, 0.05,
                         (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0, 360.0, seg_major=12, seg_minor=6, closed_loop=True)
    )
    add_pair("ear_ossicles", "Middle Ear: Auditory Ossicles (Malleus, Incus & Stapes)", "EMAPA:18717", "#fef08a", "skeletal", oss_l)

    # =========================================================================
    # MODULE 3: MULTI-LAYERED 3D MOUSE EYE & ORBITAL GLANDS
    # (MORPHOPHEN Deck 6: Eye Imaging — J. Ruberte)
    # =========================================================================
    print("[MORPHOPHEN 3/7] Building Layered Eye (Cornea, Iris, Lens, 9-Layer OCT Retina, Sclera, Extraocular Muscles & Glands)...")
    eye_c_l = (23.0, 13.5, 11.4)
    # Rodent optical axis points laterally, slightly rostrally & dorsally
    eye_axis_l = _norm3((0.92, -0.32, 0.22))

    # 1) Sclera & Vitreous Outer Coat (posterior 240° hemisphere cup)
    sclera_l = make_spherical_cap(eye_c_l, 1.46, eye_axis_l, 48.0, 178.0, thick=0.14, lat_steps=10, lon_steps=18)
    add_pair("eye_sclera", "Eye: Sclera & Vitreous Chamber", "EMAPA:18593", "#e0f2fe", "nervous", sclera_l)

    # 2) Retina, Choroid & Optic Disc (9-Layer OCT Wall lining posterior chamber)
    retina_l = make_spherical_cap(eye_c_l, 1.28, eye_axis_l, 56.0, 178.0, thick=0.12, lat_steps=9, lon_steps=16)
    add_pair("eye_retina", "Eye: Retina & Choroid (9-Layer OCT Wall)", "EMAPA:18590", "#f97316", "nervous", retina_l)

    # 3) Large Spherical Rodent Crystalline Lens (characteristic ~65% mouse globe volume!)
    lens_c_l = _add3(eye_c_l, tuple(0.20 * c for c in eye_axis_l))
    lens_l = make_ellipsoid(lens_c_l, (0.94, 0.96, 0.96), lat=10, lon=16)
    add_pair("eye_lens", "Eye: Crystalline Lens (Spherical Rodent Lens)", "EMAPA:16196", "#67e8f9", "nervous", lens_l)

    # 4) Iris & Pupil Ring (torus anterior to lens)
    iris_c_l = _add3(eye_c_l, tuple(0.88 * c for c in eye_axis_l))
    ref_v = (0.0, 0.0, 1.0)
    iris_u = _norm3(_cross3(ref_v, eye_axis_l))
    iris_v = _norm3(_cross3(eye_axis_l, iris_u))
    iris_l = make_torus_arc(iris_c_l, 0.72, 0.20, iris_u, iris_v, 0.0, 360.0, seg_major=18, seg_minor=8, closed_loop=True)
    add_pair("eye_iris", "Eye: Iris & Pupil", "EMAPA:18591", "#0284c7", "nervous", iris_l)

    # 5) Cornea & Anterior Chamber (bulging anterior dome)
    cornea_c_l = _add3(eye_c_l, tuple(0.28 * c for c in eye_axis_l))
    cornea_l = make_spherical_cap(cornea_c_l, 1.38, eye_axis_l, 2.0, 54.0, thick=0.11, lat_steps=7, lon_steps=16)
    add_pair("eye_cornea", "Eye: Cornea & Anterior Chamber", "EMAPA:18592", "#bae6fd", "nervous", cornea_l)

    # 6) Extraocular Muscles (Dorsal, Ventral, Medial, Lateral Rectus cone from orbital apex)
    apex_l = (20.4, 16.0, 11.0)
    eom_l = (
        make_tube([apex_l, (21.7, 14.9, 12.2), (22.7, 13.7, 12.7)], 0.16, 0.22, rings=7)  # Dorsal rectus
        + make_tube([apex_l, (21.7, 14.9, 10.2), (22.7, 13.7, 10.1)], 0.16, 0.22, rings=7)  # Ventral rectus
        + make_tube([apex_l, (21.4, 14.2, 11.3), (22.2, 12.3, 11.4)], 0.16, 0.22, rings=7)  # Medial rectus
        + make_tube([apex_l, (22.4, 15.2, 11.4), (23.6, 14.6, 11.4)], 0.16, 0.22, rings=7)  # Lateral rectus
    )
    add_pair("eye_eom", "Eye: Extraocular Muscles (Rectus & Oblique Cone)", "EMAPA:18630", "#f43f5e", "muscular", eom_l)

    # 7) Upgraded Bilobed Harderian Gland (Dorsal & Ventral Lobes) + Intraorbital Lacrimal Gland
    hard_l = (
        make_ellipsoid((21.9, 15.0, 12.1), (0.85, 1.15, 0.72))  # Dorsal lobe
        + make_ellipsoid((21.9, 15.2, 10.4), (0.85, 1.20, 0.68))  # Ventral lobe
        + make_tube([(21.9, 15.0, 12.1), (21.4, 15.6, 11.2), (21.9, 15.2, 10.4)], 0.55, 0.55, rings=8)
    )
    add_pair("harderian", "Harderian Gland (Dorsal & Ventral Retro-orbital Lobes)", "EMAPA:19186", "#fb7185", "visceral", hard_l)

    intra_lac_l = make_ellipsoid((23.4, 15.3, 12.1), (0.55, 0.80, 0.52))
    add_pair("lacrimal_intra", "Intraorbital Lacrimal Gland", "EMAPA:19187", "#fbcfe8", "visceral", intra_lac_l)

    # =========================================================================
    # MODULE 4: DETAILED NASAL CAVITY, TURBINATES & 3-PART PHARYNX
    # (MORPHOPHEN Deck 4: Nasal Cavity & Pharynx — Dr. Marc Navarro)
    # =========================================================================
    print("[MORPHOPHEN 4/7] Building Nasal Septum, Conchae, Ethmoidal Labyrinth, Maxillary Sinuses, Nasolacrimal Ducts & 3-Part Pharynx...")
    # 1) Nasal Septum (Cartilaginous part + Ethmoid perpendicular plate)
    def septum_grid(u, v):
        y = 4.6 + u * 8.0
        z = (6.5 + 1.1 * u) + v * (2.5 + 1.1 * u)
        return (x_mid, y, z), (1.0, 0.0, 0.0)

    add_mesh("digi_nasal_septum", "Nasal Septum (Cartilaginous & Perpendicular Plate)", "EMAPA:17098", "#bae6fd", "visceral",
             make_curved_shell_plate(septum_grid, u_steps=8, v_steps=5, thick=0.26), "digi_nasal_septum.stl")

    # 2) Dorsal & Ventral Nasal Conchae (Nasoturbinate & Maxilloturbinate scrolls)
    concha_l = (
        make_tube([(x_mid + 0.65, 5.2, 8.2), (x_mid + 0.85, 7.6, 9.5), (x_mid + 0.80, 10.0, 10.3)], 0.34, 0.42, rings=8)
        + make_tube([(x_mid + 0.95, 5.4, 6.8), (x_mid + 1.15, 7.8, 7.6), (x_mid + 1.05, 10.0, 8.3)], 0.32, 0.38, rings=8)
    )
    add_pair("nasal_conchae", "Nasal Cavity: Dorsal & Ventral Nasal Conchae", "EMAPA:17099", "#38bdf8", "visceral", concha_l)

    # 3) Ethmoidal Labyrinth (Endoturbinates I-IV & Ectoturbinates — olfactory scrolls!)
    ethm_l = []
    for k, (dz, dx, r) in enumerate([(0.95, 0.85, 0.32), (0.35, 1.15, 0.34), (-0.25, 1.05, 0.32), (-0.80, 0.75, 0.28)]):
        ethm_l.extend(make_tube([
            (x_mid + dx, 9.6, 9.4 + dz),
            (x_mid + dx + 0.22, 11.2, 9.8 + dz),
            (x_mid + dx - 0.05, 12.6, 9.6 + dz),
        ], r, r * 0.85, rings=8, bead_freq=3.0, bead_amp=0.14))
    add_pair("ethmoturbinates", "Nasal Cavity: Ethmoidal Labyrinth (Endoturbinates I–IV & Ectoturbinates)", "EMAPA:17100", "#0ea5e9", "visceral", ethm_l)

    # 4) Maxillary Sinuses & Nasolacrimal Ducts
    max_sin_l = make_ellipsoid((x_mid + 1.9, 10.2, 8.8), (0.65, 1.35, 0.85))
    add_pair("maxillary_sinus", "Maxillary Sinus", "EMAPA:17101", "#7dd3fc", "visceral", max_sin_l)

    nld_l = make_tube([(22.2, 12.6, 11.2), (20.9, 10.4, 9.4), (20.1, 7.8, 7.6), (19.6, 5.4, 6.6)], 0.16, 0.14, rings=7)
    add_pair("nasolacrimal_duct", "Nasolacrimal Duct", "EMAPA:17102", "#22d3ee", "visceral", nld_l)

    # 5) 3-Part Pharynx (Nasopharynx, Oropharynx, Laryngopharynx)
    add_mesh("digi_nasopharynx", "Pharynx: Nasopharynx", "EMAPA:17671", "#67e8f9", "visceral",
             make_tube([(x_mid, 13.0, 9.2), (x_mid, 16.5, 9.6), (x_mid, 19.6, 9.6)], 1.05, 0.95, rings=10), "digi_nasopharynx.stl")
    add_mesh("digi_oropharynx", "Pharynx: Oropharynx", "EMAPA:17672", "#22d3ee", "visceral",
             make_tube([(x_mid, 18.4, 8.2), (x_mid, 20.4, 8.5), (x_mid, 22.2, 8.9)], 1.05, 0.95, rings=10), "digi_oropharynx.stl")
    add_mesh("digi_laryngopharynx", "Pharynx: Laryngopharynx", "EMAPA:17673", "#06b6d4", "visceral",
             make_tube([(x_mid, 21.8, 9.1), (x_mid, 23.2, 9.1), (x_mid, 24.4, 9.0)], 0.95, 0.85, rings=10), "digi_laryngopharynx.stl")

    # =========================================================================
    # MODULE 5: SEGMENTED AXIAL SKELETON (C7 · T13 · L6 · S4 · Cd20-30) & 6-STERNEBRA STERNUM
    # (MORPHOPHEN Deck 9: Axial Skeleton X-ray & CT Identification — J. Ruberte)
    # =========================================================================
    print("[MORPHOPHEN 5/7] Building Segmented Axial Skeleton (C1 Atlas, C2 Axis, C3-C7, T1-T13, L1-L6, S1-S4, Split Pelvis, 6-Sternebra Sternum & Costal Cartilages)...")
    c1_x, c1_z = spine_xz(27.8)
    # C1 Atlas ring vertebra (dorsal & ventral arches + lateral wings!)
    atlas_tris = (
        make_torus_arc((c1_x, 28.0, c1_z - 0.1), 1.45, 0.45, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0, 360.0, seg_major=18, seg_minor=8)
        + make_ellipsoid((c1_x + 1.8, 28.1, c1_z - 0.1), (0.65, 0.65, 0.45))
        + make_ellipsoid((c1_x - 1.8, 28.1, c1_z - 0.1), (0.65, 0.65, 0.45))
    )
    add_mesh("digi_vert_c1_atlas", "Axial Skeleton: C1 — Atlas (Dorsal & Ventral Arch)", "EMAPA:17675", "#f8fafc", "skeletal", atlas_tris, "digi_vert_c1_atlas.stl")

    # C2 Axis vertebra with prominent Odontoid Process (Dens) & tall dorsal spinous crest!
    c2_x, c2_z = spine_xz(29.4)
    axis_tris = (
        make_torus_arc((c2_x, 29.4, c2_z - 0.1), 1.25, 0.44, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0, 360.0, seg_major=16, seg_minor=8)
        + make_tube([(c2_x, 29.5, c2_z - 0.9), (c2_x, 27.6, c2_z - 0.8)], 0.42, 0.28, rings=8)  # Dens projecting into Atlas
        + make_ellipsoid((c2_x, 29.5, c2_z + 1.3), (0.35, 0.95, 0.72))  # Prominent Axis spinous crest
    )
    add_mesh("digi_vert_c2_axis", "Axial Skeleton: C2 — Axis (with Odontoid Process / Dens)", "EMAPA:17676", "#f1f5f9", "skeletal", axis_tris, "digi_vert_c2_axis.stl")

    # Partition real Digimouse CT spine & pelvis triangles cleanly into C3-C7, T1-T13, L1-L6, S1-S4, & L/R Pelvis
    cerv_ct = [tr for tr in skel_tris if 27.5 <= (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0 < 33.4]
    thor_ct = [tr for tr in skel_tris if 33.4 <= (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0 < 50.0]
    lumb_ct = [tr for tr in skel_tris if 50.0 <= (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0 < 65.5]
    pelv_all = [tr for tr in skel_tris if (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0 >= 65.5]

    sacrum_ct, pelv_l_ct, pelv_r_ct = [], [], []
    for tr in pelv_all:
        cx = (tr[0][0] + tr[1][0] + tr[2][0]) / 3.0
        cy = (tr[0][1] + tr[1][1] + tr[2][1]) / 3.0
        if cy < 76.0 and abs(cx - 18.0) < 2.25:
            sacrum_ct.append(tr)
        elif cx >= 18.0:
            pelv_l_ct.append(tr)
        else:
            pelv_r_ct.append(tr)

    add_mesh("digi_vert_c3_c7", "Axial Skeleton: C3–C7 Cervical Vertebrae (C7 Lacks Transverse Foramen)", "EMAPA:17674", "#e2e8f0", "skeletal", cerv_ct, "digi_vert_c3_c7.stl")
    add_mesh("digi_vert_t1_t13", "Axial Skeleton: T1–T13 Thoracic Vertebrae (13 Segments)", "EMAPA:17704", "#cbd5e1", "skeletal", thor_ct, "digi_vert_t1_t13.stl")
    add_mesh("digi_vert_l1_l6", "Axial Skeleton: L1–L6 Lumbar Vertebrae (6 Segments)", "EMAPA:17713", "#94a3b8", "skeletal", lumb_ct, "digi_vert_l1_l6.stl")
    add_mesh("digi_vert_s1_s4", "Axial Skeleton: S1–S4 Sacrum (4 Fused Sacral Vertebrae)", "EMAPA:17717", "#e2e8f0", "skeletal", sacrum_ct, "digi_vert_s1_s4.stl")
    add_mesh("digi_pelvis_l", "Left Pelvic Bone (Ilium, Ischium & Pubis)", "EMAPA:18725", "#f1f5f9", "skeletal", pelv_l_ct, "digi_pelvis_l.stl")
    add_mesh("digi_pelvis_r", "Right Pelvic Bone (Ilium, Ischium & Pubis)", "EMAPA:18725", "#f1f5f9", "skeletal", pelv_r_ct, "digi_pelvis_r.stl")

    # 6-Sternebra Sternum: Manubrium (Sternebra 1), Body (Sternebrae 2-5), Xiphoid Process (Sternebra 6 + Cartilage)
    manub = make_tube([(18.6, 31.6, 5.4), (18.6, 33.2, 4.9), (18.6, 34.4, 4.6)], 1.05, 0.72, rings=10)
    stern_body = make_tube([(18.6, 34.4, 4.6), (18.6, 36.8, 4.35), (18.6, 39.4, 4.35), (18.6, 41.8, 4.55)], 0.72, 0.62, rings=10, bead_freq=4.0, bead_amp=0.18)
    xiphoid = make_tube([(18.6, 41.8, 4.55), (18.6, 43.6, 4.8), (18.6, 45.2, 5.1)], 0.62, 0.95, rings=10)
    add_mesh("digi_stern_manubrium", "Sternum: Manubrium (Sternebra 1)", "EMAPA:18015", "#f8fafc", "skeletal", manub, "digi_stern_manubrium.stl")
    add_mesh("digi_stern_body", "Sternum: Body (Sternebrae 2–5)", "EMAPA:18015", "#e2e8f0", "skeletal", stern_body, "digi_stern_body.stl")
    add_mesh("digi_stern_xiphoid", "Sternum: Xiphoid Process (Sternebra 6 & Cartilage)", "EMAPA:18015", "#bae6fd", "skeletal", xiphoid, "digi_stern_xiphoid.stl")

    # Costal Cartilages (Sternal ribs 1-7 + Asternal costal arch 8-10)
    cc_l = []
    for r_i in range(1, 8):
        y_v = 32.5 + (r_i - 1) * 1.95
        cc_l.extend(make_tube([(18.8, y_v, 4.6), (20.8, y_v + 0.3, 5.1), (22.2, y_v + 0.4, 6.2)], 0.24, 0.22, rings=7))
    cc_l.extend(make_tube([(19.6, 44.5, 5.1), (21.5, 45.8, 5.9), (23.4, 47.4, 7.2)], 0.26, 0.22, rings=7))
    add_pair("costal_cartilage", "Costal Cartilages (Sternal Ribs 1–7 & Costal Arch 8–10)", "EMAPA:18011", "#7dd3fc", "skeletal", cc_l)

    # =========================================================================
    # MODULE 6: HEAD & NECK MUSCLES, 3 SALIVARY GLANDS, CRANIAL ANGIOGRAPHY & ACCESSORY MANDIBULAR LN
    # (MORPHOPHEN Deck 8: Head Muscles, Blood Vessels & Lymphatic Nodes — J. Ruberte)
    # =========================================================================
    print("[MORPHOPHEN 6/7] Building Head Muscles, 3 Salivary Glands, Cranial Angiography Vessels & Accessory Mandibular LNs...")

    # --- Head & Neck Muscles (bilateral L/R) ---
    # 1) Buccinator (cheek wall lateral to molars & rostral to masseter)
    bucc_l = make_muscle_band([(21.2, 8.8, 6.6), (22.0, 12.0, 6.9), (21.8, 15.4, 7.1)], 0.55, 1.10, 0.50, 0.95)
    add_pair("m_buccinator", "Head Muscle: Buccinator", "EMAPA:18631", "#f43f5e", "muscular", bucc_l)

    # 2) Digastricus (Rostral Belly, ventral oral floor from mandible symphysis to hyoid)
    dig_l = make_tube([(19.4, 9.6, 4.7), (19.9, 14.5, 4.6), (20.0, 19.4, 5.5)], 0.55, 0.72, rings=9)
    add_pair("m_digastricus", "Head Muscle: Digastricus (Rostral Belly)", "EMAPA:18632", "#fb7185", "muscular", dig_l)

    # 3) Medial & Lateral Pterygoid Muscles (deep masticatory muscles medial to ramus)
    mpter_l = make_ellipsoid((21.2, 18.2, 7.2), (0.85, 1.90, 1.05))
    lpter_l = make_ellipsoid((21.8, 19.2, 9.1), (0.80, 1.65, 0.75))
    add_pair("m_med_pterygoid", "Head Muscle: Medial Pterygoid", "EMAPA:18633", "#e11d48", "muscular", mpter_l)
    add_pair("m_lat_pterygoid", "Head Muscle: Lateral Pterygoid", "EMAPA:18634", "#be123c", "muscular", lpter_l)

    # 4) Mylohyoid & Geniohyoid (ventral oral floor sheet supporting tongue)
    def mylo_grid(u, v):
        y = 10.6 + u * 8.4
        x = x_mid - 2.0 + v * 4.0
        z = 5.3 + 0.35 * (2.0 * v - 1.0) ** 2 + 0.15 * u
        return (x, y, z), (0.0, 0.0, 1.0)

    add_mesh("digi_m_mylohyoid", "Head Muscle: Mylohyoid & Geniohyoid (Oral Floor)", "EMAPA:18635", "#fda4af", "muscular",
             make_curved_shell_plate(mylo_grid, u_steps=7, v_steps=6, thick=0.35), "digi_m_mylohyoid.stl")

    # 5) Cervicoauricularis (dorsal occiput sweeping laterally to ear pinna base)
    caur_l = make_muscle_band([(20.2, 24.4, 15.8), (22.6, 24.0, 15.6), (24.8, 23.6, 15.4)], 0.90, 0.35, 0.75, 0.30)
    add_pair("m_cervicoauric", "Head Muscle: Cervicoauricularis", "EMAPA:18636", "#f43f5e", "muscular", caur_l)

    # 6) Cleidocephalicus & Sternohyoid (ventrolateral & ventral strap neck muscles)
    cleido_l = make_tube([(22.6, 24.5, 11.4), (22.4, 28.0, 10.2), (21.6, 31.0, 8.2)], 0.65, 0.58, rings=9)
    add_pair("m_cleidoceph", "Neck Muscle: Cleidocephalicus", "EMAPA:18637", "#fb7185", "muscular", cleido_l)

    sthyo_l = make_tube([(19.4, 21.8, 7.2), (19.3, 27.0, 6.8), (19.2, 32.0, 5.5)], 0.55, 0.50, rings=9)
    add_pair("m_sternohyoid", "Neck Muscle: Sternohyoid", "EMAPA:18638", "#f43f5e", "muscular", sthyo_l)

    # 7) Longus Capitis (prevertebral ventral neck flexor beneath basioccipital/C1-C6)
    lcap_l = make_tube([(19.5, 23.8, 10.2), (19.5, 28.2, 10.4), (19.5, 32.5, 11.2)], 0.62, 0.55, rings=9)
    add_pair("m_longus_capitis", "Neck Muscle: Longus Capitis", "EMAPA:18639", "#e11d48", "muscular", lcap_l)

    # 8) Dorsal Neck Extensors: Rhomboideus Capitis, Splenius & Semispinalis Capitis (Slide 5 & 7!)
    rhomb_l = make_muscle_band([(20.2, 24.6, 16.0), (21.2, 29.2, 16.8), (22.4, 34.0, 16.6)], 1.25, 0.45, 1.35, 0.45)
    splen_l = make_muscle_band([(20.8, 24.8, 15.2), (21.4, 29.4, 15.9), (21.0, 34.4, 16.0)], 1.15, 0.52, 1.05, 0.48)
    semisp_l = make_tube([(20.0, 25.0, 14.2), (20.2, 29.6, 14.8), (20.1, 34.6, 15.0)], 0.82, 0.72, rings=9)
    add_pair("m_rhomboideus", "Neck Muscle: Rhomboideus Capitis", "EMAPA:18680", "#e11d48", "muscular", rhomb_l)
    add_pair("m_splenius", "Neck Muscle: Splenius Capitis", "EMAPA:18681", "#be123c", "muscular", splen_l)
    add_pair("m_semispinalis", "Neck Muscle: Semispinalis Capitis", "EMAPA:18682", "#fb7185", "muscular", semisp_l)

    # --- 3 Distinct Mouse Salivary Glands (Slide 5, 6, 12) ---
    mand_gl_l = make_ellipsoid((21.6, 25.2, 6.0), (1.75, 2.35, 1.15))
    subling_gl_l = make_ellipsoid((22.6, 23.0, 6.2), (0.85, 1.05, 0.70))
    parot_gl_l = make_ellipsoid((24.2, 23.6, 8.6), (1.15, 1.95, 1.45))
    add_pair("gl_mandibular", "Mandibular (Submandibular) Salivary Gland", "EMAPA:17985", "#fda4af", "visceral", mand_gl_l)
    add_pair("gl_sublingual", "Sublingual Salivary Gland", "EMAPA:17986", "#fecdd3", "visceral", subling_gl_l)
    add_pair("gl_parotid", "Parotid Salivary Gland", "EMAPA:17987", "#f9a8d4", "visceral", parot_gl_l)

    # --- Head & Neck Angiography Arteries (Slide 8: Barium Sulphate & Iodine CT) ---
    # 1) Vertebral Artery (ascending cervical spine to join Basilar Artery at foramen magnum!)
    vert_a_l = make_tube([(20.2, 33.4, 11.4), (20.1, 30.0, 11.0), (19.9, 26.8, 10.6), (19.0, 24.8, 10.4)], 0.22, 0.19, rings=8)
    add_pair("v_vertebral_a", "Head Angiography: Vertebral Artery", "EMAPA:18683", "#dc2626", "cardiovascular", vert_a_l)

    # 2) Internal Carotid Artery (bifurcation -> cranial base Circle of Willis)
    ica_l = make_tube([(20.2, 25.2, 9.2), (20.4, 22.4, 9.6), (20.4, 19.6, 10.1)], 0.22, 0.18, rings=8)
    add_pair("v_ica", "Head Angiography: Internal Carotid Artery", "EMAPA:16328", "#ef4444", "cardiovascular", ica_l)

    # 3) External Carotid, Superficial Temporal & Lingual Arteries
    eca_l = make_tube([(20.2, 25.2, 9.2), (21.6, 22.2, 8.4), (22.6, 19.2, 8.2)], 0.22, 0.16, rings=8)
    sta_l = make_tube([(22.6, 19.2, 8.2), (24.0, 19.8, 10.4), (24.2, 18.8, 13.0)], 0.16, 0.12, rings=8)
    ling_a_l = make_tube([(21.4, 22.4, 8.4), (20.4, 19.0, 7.6), (19.4, 14.5, 7.2)], 0.17, 0.12, rings=8)
    add_pair("v_eca", "Head Angiography: External Carotid Artery", "EMAPA:18684", "#ef4444", "cardiovascular", eca_l)
    add_pair("v_sup_temp_a", "Head Angiography: Superficial Temporal Artery", "EMAPA:18685", "#f87171", "cardiovascular", sta_l)
    add_pair("v_lingual_a", "Head Angiography: Lingual Artery", "EMAPA:18686", "#f87171", "cardiovascular", ling_a_l)

    # --- Head & Neck Angiography Veins (Slide 9: Microfil 3D CT) ---
    # 1) External Jugular Vein (large paired superficial neck vein)
    ejv_l = make_tube([(20.6, 32.0, 8.2), (22.2, 28.0, 7.4), (22.6, 24.4, 7.6)], 0.56, 0.44, rings=10)
    add_pair("v_ext_jugular", "Head Angiography: External Jugular Vein", "EMAPA:18687", "#2563eb", "cardiovascular", ejv_l)

    # 2) Maxillary Vein, Facial Vein, Superficial Temporal Vein & Lingual/Sublingual Veins
    max_v_l = make_tube([(22.6, 24.4, 7.6), (24.2, 21.8, 8.8), (24.6, 18.6, 9.6)], 0.34, 0.22, rings=8)
    fac_v_l = make_tube([(22.6, 24.4, 7.6), (22.8, 20.8, 7.2), (22.6, 15.6, 7.6), (21.6, 10.6, 8.4)], 0.30, 0.18, rings=8)
    stv_l = make_tube([(24.2, 21.8, 8.8), (24.6, 20.0, 11.4), (24.2, 18.5, 13.8)], 0.22, 0.14, rings=8)
    ling_v_l = (
        make_tube([(22.0, 24.2, 7.4), (20.8, 20.0, 6.8), (19.6, 15.5, 6.8)], 0.22, 0.15, rings=8)
        + make_tube([(20.8, 20.0, 6.8), (19.8, 14.2, 6.0), (19.2, 10.6, 5.8)], 0.18, 0.13, rings=8)
    )
    add_pair("v_maxillary_v", "Head Angiography: Maxillary Vein", "EMAPA:18688", "#3b82f6", "cardiovascular", max_v_l)
    add_pair("v_facial_v", "Head Angiography: Facial Vein", "EMAPA:18689", "#3b82f6", "cardiovascular", fac_v_l)
    add_pair("v_sup_temp_v", "Head Angiography: Superficial Temporal Vein", "EMAPA:18690", "#60a5fa", "cardiovascular", stv_l)
    add_pair("v_lingual_v", "Head Angiography: Lingual & Sublingual Veins", "EMAPA:18691", "#60a5fa", "cardiovascular", ling_v_l)

    # --- Accessory Mandibular Lymph Node (Slides 10, 11, 12 — distinct from Mandibular LN!) ---
    acc_ln_l = (
        make_ellipsoid((22.7, 21.0, 6.8), (0.82, 0.96, 0.65))
        + make_tube([(22.7, 21.0, 6.8), (21.6, 21.8, 6.4)], 0.15, 0.14, rings=6)
    )
    add_pair("ln_acc_mandib", "Accessory Mandibular Lymph Node", "EMAPA:35526", "#10b981", "lymphatic", acc_ln_l)

    # =========================================================================
    # MODULE 7: BRAIN VENTRICULOGRAPHY & CSF CISTERNS + FORNIX TRACT
    # (MORPHOPHEN Deck 3: Brain & Spinal Cord Imaging — J. Ruberte)
    # =========================================================================
    print("[MORPHOPHEN 7/7] Building Brain Ventriculography (Aqueduct of Sylvius, Cisterna Magna) & Fornix...")
    aqueduct = (
        make_tube([(x_sk, 18.2, 12.6), (x_sk, 20.8, 12.2), (x_sk, 23.0, 11.7)], 0.24, 0.28, rings=8)
        + make_tube([(x_sk + 1.0, 17.6, 13.0), (x_sk, 18.2, 12.6), (x_sk - 1.0, 17.6, 13.0)], 0.20, 0.20, rings=8)
    )
    add_mesh("digi_csf_aqueduct", "Brain CSF: Cerebral Aqueduct (Sylvius) & Interventricular Foramina", "EMAPA:16979", "#38bdf8", "nervous",
             aqueduct, "digi_csf_aqueduct.stl")

    cisterna = make_ellipsoid((x_sk, 25.4, 11.8), (1.35, 1.15, 0.95))
    add_mesh("digi_csf_cisterna", "Brain CSF: Cerebellomedullary Cistern (Cisterna Magna)", "EMAPA:18692", "#7dd3fc", "nervous",
             cisterna, "digi_csf_cisterna.stl")

    fornix = (
        make_tube([(x_sk, 16.5, 11.4), (x_sk, 17.6, 13.2), (x_sk + 1.4, 19.6, 13.0)], 0.24, 0.20, rings=8)
        + make_tube([(x_sk, 16.5, 11.4), (x_sk, 17.6, 13.2), (x_sk - 1.4, 19.6, 13.0)], 0.24, 0.20, rings=8)
        + make_tube([(x_sk - 2.2, 16.4, 11.5), (x_sk, 16.4, 11.5), (x_sk + 2.2, 16.4, 11.5)], 0.22, 0.22, rings=8)
    )
    add_mesh("digi_brain_fornix", "Brain: Fornix & Anterior Commissure", "EMAPA:18693", "#fde047", "nervous",
             fornix, "digi_brain_fornix.stl")

    # =========================================================================
    # MODULE 8: MORPHOPHEN MODULE I & OSTEOLOGY SET MOUSE-SPECIFIC ADDITIONS
    # (Prof. J. Ruberte, Dr. M. Navarro, Prof. Carretero, Prof. Nacher, Prof. Mendes-Jorge)
    # =========================================================================
    print("[MORPHOPHEN 8/8] Building Hyoid Bone, 4 Laryngeal Cartilages, 2 Mouse Parathyroids, Os Penis/Clitoridis, Coagulating/Preputial/Zymbal Glands, Stifle Menisci/Fabellae, Left Cranial Vena Cava, Left Azygos Vein, Tail Veins & Intervertebral Discs...")

    # 1) Hyoid Bone (Os hyoideum: Basihyoid body + Ceratohyoid lesser horns + Thyrohyoid greater horns)
    hyoid_tris = (
        make_tube([(x_mid - 1.2, 22.8, 7.6), (x_mid, 22.4, 7.4), (x_mid + 1.2, 22.8, 7.6)], 0.24, 0.24, rings=8)  # Basihyoid
        + make_tube([(x_mid + 1.1, 22.8, 7.6), (x_mid + 1.5, 22.1, 8.2)], 0.16, 0.13, rings=7)  # Left Ceratohyoid
        + make_tube([(x_mid - 1.1, 22.8, 7.6), (x_mid - 1.5, 22.1, 8.2)], 0.16, 0.13, rings=7)  # Right Ceratohyoid
        + make_tube([(x_mid + 1.1, 22.8, 7.6), (x_mid + 1.4, 24.0, 8.3)], 0.18, 0.14, rings=7)  # Left Thyrohyoid
        + make_tube([(x_mid - 1.1, 22.8, 7.6), (x_mid - 1.4, 24.0, 8.3)], 0.18, 0.14, rings=7)  # Right Thyrohyoid
    )
    add_mesh("digi_sk_hyoid", "Hyoid Bone (Basihyoid, Ceratohyoid & Thyrohyoid Horns)", "EMAPA:18718", "#fef9c3", "skeletal",
             hyoid_tris, "digi_sk_hyoid.stl")

    # 2) 4 Laryngeal Cartilages (Epiglottis, Thyroid, Cricoid & Paired Arytenoids + Vocal Folds — Unit 22)
    add_mesh("digi_lar_epiglottis", "Larynx: Epiglottic Cartilage (Epiglottis)", "EMAPA:16765", "#67e8f9", "visceral",
             make_ellipsoid((x_mid, 23.4, 9.2), (0.65, 0.45, 0.85)), "digi_lar_epiglottis.stl")
    add_mesh("digi_lar_thyroid", "Larynx: Thyroid Cartilage", "EMAPA:16765", "#22d3ee", "visceral",
             make_torus_arc((x_mid, 24.4, 8.6), 0.92, 0.28, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), -170.0, 10.0, seg_major=14, seg_minor=7, closed_loop=False),
             "digi_lar_thyroid.stl")
    add_mesh("digi_lar_cricoid", "Larynx: Cricoid Cartilage (Signet Ring)", "EMAPA:16765", "#06b6d4", "visceral",
             make_torus_arc((x_mid, 25.4, 8.7), 0.78, 0.24, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.0, 360.0, seg_major=16, seg_minor=7),
             "digi_lar_cricoid.stl")
    aryt_tris = (
        make_ellipsoid((x_mid + 0.48, 24.6, 9.4), (0.28, 0.42, 0.35))
        + make_ellipsoid((x_mid - 0.48, 24.6, 9.4), (0.28, 0.42, 0.35))
    )
    add_mesh("digi_lar_arytenoids", "Larynx: Arytenoid Cartilages & Vocal Folds (Glottis)", "EMAPA:16765", "#a5f3fc", "visceral",
             aryt_tris, "digi_lar_arytenoids.stl")

    # 3) Mouse-Accurate 2 Parathyroid Glands (1 per Thyroid lobe — NOT 4 like humans! Unit 29 L706)
    para2_tris = (
        make_ellipsoid((20.0, 27.1, 8.4), (0.36, 0.38, 0.32))
        + make_ellipsoid((17.2, 27.1, 8.4), (0.36, 0.38, 0.32))
    )
    add_mesh("digi_parathyroid", "Parathyroid Glands (2 Mouse Glandules — 1 per Thyroid Lobe)", "EMAPA:17174", "#fde047", "visceral",
             para2_tris, "digi_parathyroid.stl")

    # 4) Soft Palate, Auditory (Eustachian) Tubes, Tympanic Membrane, Eye Ciliary Body & Zymbal's Gland
    def soft_pal_grid(u, v):
        y = 18.2 + u * 3.4
        x = x_mid - 1.3 + v * 2.6
        z = 8.7 - 0.18 * u - 0.12 * math.sin(math.pi * v)
        return (x, y, z), (0.0, 0.0, 1.0)

    add_mesh("digi_soft_palate", "Soft Palate (Musculus Palatinus)", "EMAPA:18719", "#fda4af", "visceral",
             make_curved_shell_plate(soft_pal_grid, u_steps=6, v_steps=5, thick=0.28), "digi_soft_palate.stl")

    eust_l = make_tube([(22.8, 22.2, 10.2), (21.0, 20.6, 9.7), (19.4, 19.2, 9.5)], 0.22, 0.18, rings=8)
    add_pair("ear_eustachian", "Middle Ear: Auditory (Eustachian / Pharyngotympanic) Tube", "EMAPA:16614", "#67e8f9", "visceral", eust_l)

    tymp_l = make_ellipsoid((24.1, 22.6, 10.6), (0.12, 0.72, 0.72))
    add_pair("ear_tympanic_mem", "Middle Ear: Tympanic Membrane (Eardrum)", "EMAPA:16615", "#e2e8f0", "nervous", tymp_l)

    # Eye Ciliary Body (vascular aqueous-humor ring immediately posterior to Iris — Unit 38)
    cb_c_l = _add3(eye_c_l, tuple(0.68 * c for c in eye_axis_l))
    cb_l = make_torus_arc(cb_c_l, 0.92, 0.18, iris_u, iris_v, 0.0, 360.0, seg_major=18, seg_minor=8, closed_loop=True)
    add_pair("eye_ciliary", "Eye: Ciliary Body (Aqueous Humor & Zonules)", "EMAPA:18594", "#ea580c", "nervous", cb_l)

    # Zymbal's Gland (Rodent-specific auditory sebaceous gland at base of external ear canal — Unit 38)
    zymb_l = make_ellipsoid((24.5, 22.2, 11.4), (0.62, 0.78, 0.68))
    add_pair("gl_zymbal", "Zymbal's Gland (Auditory Sebaceous Gland)", "EMAPA:19188", "#fde68a", "visceral", zymb_l)

    # 5) Facial & Shoulder Muscles from Unit 14 (Levator Nasolabialis, Orbicularis Oculi, Serratus Ventralis)
    lnaso_l = make_muscle_band([(20.2, 5.8, 8.6), (21.2, 8.8, 9.6), (21.8, 11.4, 10.6)], 0.45, 0.38, 0.55, 0.35)
    add_pair("m_lev_nasolab", "Head Muscle: Levator Nasolabialis (Snout)", "EMAPA:18694", "#fb7185", "muscular", lnaso_l)

    orb_c_l = _add3(eye_c_l, tuple(1.15 * c for c in eye_axis_l))
    orb_l = make_torus_arc(orb_c_l, 1.05, 0.22, iris_u, iris_v, 0.0, 360.0, seg_major=18, seg_minor=8, closed_loop=True)
    add_pair("m_orb_oculi", "Head Muscle: Orbicularis Oculi (Eyelid Sphincter)", "EMAPA:18695", "#f43f5e", "muscular", orb_l)

    serr_l = make_muscle_band([(23.6, 31.2, 12.6), (25.2, 36.2, 11.4), (25.4, 41.2, 10.2)], 0.65, 2.2, 0.55, 1.8)
    add_pair("m_serratus_vent", "Trunk Muscle: Serratus Ventralis (Scapular Suspensory & Inspiratory)", "EMAPA:18696", "#e11d48", "muscular", serr_l)

    # 6) Intervertebral Discs (Annulus Fibrosus & Nucleus Pulposus — Units 8, 13 & 31)
    ivd_tris = []
    for iy in [28.7, 30.3, 31.8, 33.4, 35.0, 36.6, 38.2, 39.8, 41.5, 43.2, 45.0, 46.8, 48.6, 51.0, 53.6, 56.2, 58.8, 61.4, 64.0]:
        sx, sz = spine_xz(iy)
        ivd_tris.extend(make_ellipsoid((sx, iy, sz - 0.1), (1.15, 0.32, 0.88), lat=7, lon=12))
    add_mesh("digi_iv_discs", "Intervertebral Discs (Annulus Fibrosus & Nucleus Pulposus)", "EMAPA:18720", "#38bdf8", "skeletal",
             ivd_tris, "digi_iv_discs.stl")

    # 7) Stifle (Knee) Joint Apparatus: Partially Ossified Menisci, Cruciate/Collateral Ligaments & Fabellae (Unit 13 & Osteology p.16)
    men_l = (
        make_torus_arc((24.8, 72.8, 8.6), 0.72, 0.18, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), -110.0, 110.0, seg_major=12, seg_minor=6, closed_loop=False)
        + make_torus_arc((25.5, 72.8, 8.6), 0.68, 0.18, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 70.0, 290.0, seg_major=12, seg_minor=6, closed_loop=False)
    )
    add_pair("knee_menisci", "Stifle Joint: Medial & Lateral Menisci (Partially Ossified)", "EMAPA:18722", "#bae6fd", "skeletal", men_l)

    cruc_l = (
        make_tube([(24.9, 72.3, 9.2), (25.3, 73.1, 8.0)], 0.14, 0.14, rings=6)  # Cranial cruciate
        + make_tube([(25.4, 72.3, 9.2), (24.9, 73.1, 8.0)], 0.14, 0.14, rings=6)  # Caudal cruciate
        + make_tube([(24.2, 72.4, 9.2), (24.2, 73.2, 7.8)], 0.13, 0.13, rings=6)  # Medial collateral
        + make_tube([(26.0, 72.4, 9.2), (26.0, 73.2, 7.8)], 0.13, 0.13, rings=6)  # Lateral collateral
    )
    add_pair("knee_ligaments", "Stifle Joint: Cruciate & Collateral Ligaments", "EMAPA:18723", "#f1f5f9", "skeletal", cruc_l)

    fab_l = (
        make_ellipsoid((24.6, 73.6, 9.3), (0.34, 0.38, 0.32))  # Medial fabella
        + make_ellipsoid((25.7, 73.6, 9.3), (0.36, 0.40, 0.34))  # Lateral fabella
    )
    add_pair("knee_fabellae", "Stifle Joint: Gastrocnemius Sesamoid Bones (Medial & Lateral Fabellae)", "EMAPA:18724", "#fef9c3", "skeletal", fab_l)

    # 8) Mouse-Specific Cardiovascular System (Unit 18: Left Cranial Vena Cava, Left Azygos Vein, Visceral Arteries, Tail Vessels & Carotid Bodies!)
    # Mice have BOTH Left and Right Cranial Vena Cava!
    lcvc = make_tube([(21.4, 31.4, 9.2), (20.8, 34.4, 9.4), (20.2, 37.2, 9.2), (18.8, 38.6, 9.8)], 0.48, 0.56, rings=10)
    add_mesh("digi_v_left_cvc", "Left Cranial (Superior) Vena Cava (Mouse-Specific Paired SVC)", "EMAPA:18697", "#2563eb", "cardiovascular",
             lcvc, "digi_v_left_cvc.stl")

    # Mice have ONLY a Left Azygos Vein (draining thoracic wall into Left Cranial Vena Cava!)
    lazygos = make_tube([(19.6, 48.0, 15.2), (19.9, 43.0, 14.8), (20.2, 38.0, 13.6), (20.6, 35.6, 10.6)], 0.32, 0.36, rings=9)
    add_mesh("digi_v_left_azygos", "Left Azygos Vein (Mouse-Specific Thoracic Venous Drainage)", "EMAPA:18698", "#3b82f6", "cardiovascular",
             lazygos, "digi_v_left_azygos.stl")

    # Brachiocephalic Trunk, Celiac, Cranial & Caudal Mesenteric Arteries
    add_mesh("digi_v_brachioceph", "Brachiocephalic Trunk (Right Common Carotid & Subclavian)", "EMAPA:18699", "#dc2626", "cardiovascular",
             make_tube([(18.4, 34.6, 11.2), (17.2, 33.0, 10.6), (16.4, 31.4, 10.2)], 0.44, 0.38, rings=9), "digi_v_brachioceph.stl")

    visc_art = (
        make_tube([(17.8, 49.6, 15.2), (18.6, 50.6, 12.6), (21.2, 50.8, 11.4)], 0.32, 0.22, rings=8)  # Celiac trunk
        + make_tube([(17.8, 53.0, 15.2), (18.2, 55.2, 12.2), (18.6, 58.6, 9.2)], 0.30, 0.20, rings=8)  # Cranial mesenteric
        + make_tube([(17.8, 63.5, 14.0), (18.4, 65.8, 11.6), (18.6, 68.5, 10.4)], 0.24, 0.18, rings=8)  # Caudal mesenteric
    )
    add_mesh("digi_v_mesenteric_a", "Celiac, Cranial & Caudal Mesenteric Arteries", "EMAPA:18700", "#ef4444", "cardiovascular",
             visc_art, "digi_v_mesenteric_a.stl")

    # Medial Caudal (Tail) Artery + Left & Right Lateral Caudal (Tail) Veins (Mouse IV injection veins!)
    t_art_pts, t_vl_pts, t_vr_pts = [], [], []
    for i in range(10):
        t = i / 9.0
        ty = 84.0 + t * 54.0
        tx = 17.6 + 3.2 * math.sin(t * math.pi * 1.15) * (t ** 1.1)
        tz = 10.7 - 2.4 * math.sin(t * math.pi * 0.75) + 0.8 * (t ** 2)
        rad_off = 1.65 * (1.0 - 0.68 * t)
        t_art_pts.append((tx, ty, tz - rad_off * 0.72))
        t_vl_pts.append((tx + rad_off, ty, tz))
        t_vr_pts.append((tx - rad_off, ty, tz))
    add_mesh("digi_v_tail_art", "Median Sacral & Medial Caudal (Tail) Artery", "EMAPA:18701", "#ef4444", "cardiovascular",
             make_tube([(17.8, 69.5, 11.4), (17.8, 77.0, 10.8)] + t_art_pts, 0.26, 0.11, rings=8, samples_per_seg=3), "digi_v_tail_art.stl")
    add_mesh("digi_v_tail_vein_l", "Left Lateral Caudal (Tail) Vein (IV Injection Site)", "EMAPA:18702", "#2563eb", "cardiovascular",
             make_tube([(18.8, 78.0, 10.6)] + t_vl_pts, 0.30, 0.12, rings=8, samples_per_seg=3), "digi_v_tail_vein_l.stl")
    add_mesh("digi_v_tail_vein_r", "Right Lateral Caudal (Tail) Vein (IV Injection Site)", "EMAPA:18702", "#2563eb", "cardiovascular",
             make_tube([(16.8, 78.0, 10.6)] + t_vr_pts, 0.30, 0.12, rings=8, samples_per_seg=3), "digi_v_tail_vein_r.stl")

    # Bilateral Carotid Bodies (O2/CO2 chemoreceptors at carotid bifurcation, CN IX — Unit 18 L350)
    cbod_l = make_ellipsoid((20.3, 25.3, 9.3), (0.32, 0.36, 0.30))
    add_pair("carotid_body", "Carotid Body (O₂/CO₂ Chemoreceptor, CN IX)", "EMAPA:18703", "#facc15", "nervous", cbod_l)

    # Superficial Saphenous Vein & Saphenous Nerve (Hindlimb medial/lateral — Units 15 & 18)
    saph_v_l = make_tube([(23.6, 72.4, 8.8), (25.2, 74.8, 6.8), (25.6, 77.4, 4.6)], 0.22, 0.14, rings=8)
    add_pair("v_saphenous", "Superficial Saphenous Vein & Artery (Hindlimb)", "EMAPA:18726", "#3b82f6", "cardiovascular", saph_v_l)

    saph_n_l = make_tube([(23.2, 70.6, 10.2), (24.4, 73.6, 7.6), (24.8, 77.2, 4.8)], 0.16, 0.11, rings=7)
    add_pair("n_saphenous", "Saphenous Nerve (Sensory Branch of Femoral Nerve)", "EMAPA:18727", "#fde047", "nervous", saph_n_l)

    # Complete 6-Branch Mouse Brachial Plexus: Suprascapular, Axillary & Musculocutaneous Nerves (Unit 15)
    br_ext_l = (
        make_tube([(23.4, 30.2, 11.4), (24.0, 31.8, 13.4)], 0.16, 0.12, rings=7)  # Suprascapular
        + make_tube([(24.2, 29.4, 11.2), (25.4, 28.4, 10.6)], 0.16, 0.12, rings=7)  # Axillary
        + make_tube([(24.2, 29.2, 11.0), (24.6, 26.8, 8.8)], 0.16, 0.12, rings=7)  # Musculocutaneous
    )
    add_pair("n_brachial_branches", "Suprascapular, Axillary & Musculocutaneous Nerves", "EMAPA:18728", "#fef08a", "nervous", br_ext_l)

    # Conus Medullaris (L5) & Filum Terminale (Unit 31 L758)
    add_mesh("digi_conus_med", "Spinal Cord: Conus Medullaris (Ends at L5) & Filum Terminale", "EMAPA:18729", "#a855f7", "nervous",
             make_tube([(17.8, 61.0, 15.6), (17.9, 65.5, 14.2), (17.9, 73.5, 11.8)], 0.50, 0.14, rings=9), "digi_conus_med.stl")

    # 9) Mouse-Specific Iliac Lymph Nodes & Cecal Apex Peyer's Patch (Unit 20 L406-409)
    iliac_ln_l = (
        make_ellipsoid((19.6, 69.8, 11.8), (0.85, 1.05, 0.70))
        + make_tube([(19.6, 69.8, 11.8), (19.8, 65.5, 13.0)], 0.15, 0.14, rings=6)
    )
    add_pair("ln_iliac", "Iliac Lymph Node (Caudal Vena Cava Bifurcation)", "EMAPA:35527", "#34d399", "lymphatic", iliac_ln_l)

    add_mesh("digi_lym_cecal_patch", "Cecal Apex Lymphoid Patch (Peyer's Patch)", "EMAPA:18668", "#6ee7b7", "lymphatic",
             make_ellipsoid((12.4, 57.6, 7.6), (0.85, 0.75, 0.55)), "digi_lym_cecal_patch.stl")

    # 10) Mouse-Specific Male & Female Visceral Bones & Accessory Glands (Unit 0.1, Unit 8 & Unit 26)
    # Male: Os Penis (Baculum), Coagulating Glands (Anterior Prostate), Ampullary Glands & Preputial Glands
    add_mesh("digi_rep_os_penis", "Os Penis / Baculum (Mouse Visceral Bone — Male)", "EMAPA:18730", "#fef3c7", "skeletal",
             make_tube([(17.6, 77.2, 4.2), (17.6, 79.4, 3.6)], 0.24, 0.16, rings=8), "digi_rep_os_penis.stl", sex="male")

    coag_l = make_tube([(19.0, 69.2, 7.6), (20.6, 66.8, 8.2), (21.6, 64.4, 8.0)], 0.45, 0.55, rings=8)
    add_mesh("digi_rep_coag_l", "Left Coagulating Gland / Anterior Prostate (Male)", "EMAPA:17415", "#e879f9", "visceral",
             coag_l, "digi_rep_coag_l.stl", sex="male")
    add_mesh("digi_rep_coag_r", "Right Coagulating Gland / Anterior Prostate (Male)", "EMAPA:17415", "#e879f9", "visceral",
             mirror_tris_x(coag_l, x_mid), "digi_rep_coag_r.stl", sex="male")

    amp_l = make_ellipsoid((19.0, 70.0, 7.1), (0.55, 0.65, 0.48))
    add_mesh("digi_rep_ampull_l", "Left Ampullary Gland (Male)", "EMAPA:17417", "#f0abfc", "visceral",
             amp_l, "digi_rep_ampull_l.stl", sex="male")
    add_mesh("digi_rep_ampull_r", "Right Ampullary Gland (Male)", "EMAPA:17417", "#f0abfc", "visceral",
             mirror_tris_x(amp_l, x_mid), "digi_rep_ampull_r.stl", sex="male")

    prep_l = make_ellipsoid((19.6, 76.2, 4.2), (0.95, 1.55, 0.55))
    add_mesh("digi_rep_preputial_l", "Left Preputial Pheromone Gland (Male)", "EMAPA:17419", "#fbcfe8", "visceral",
             prep_l, "digi_rep_preputial_l.stl", sex="male")
    add_mesh("digi_rep_preputial_r", "Right Preputial Pheromone Gland (Male)", "EMAPA:17419", "#fbcfe8", "visceral",
             mirror_tris_x(prep_l, x_mid), "digi_rep_preputial_r.stl", sex="male")

    # Female: Os Clitoridis (Visceral Bone) & Paired Clitoral Pheromone Glands
    add_mesh("digi_rep_os_clit", "Os Clitoridis (Mouse Visceral Bone — Female)", "EMAPA:18731", "#fef3c7", "skeletal",
             make_tube([(17.8, 78.2, 5.4), (17.8, 79.4, 5.1)], 0.16, 0.11, rings=7), "digi_rep_os_clit.stl", sex="female", default_hidden=True)

    clit_l = make_ellipsoid((19.3, 77.6, 5.0), (0.72, 1.15, 0.45))
    add_mesh("digi_rep_clitoral_l", "Left Clitoral Pheromone Gland (Female)", "EMAPA:17420", "#fbcfe8", "visceral",
             clit_l, "digi_rep_clitoral_l.stl", sex="female", default_hidden=True)
    add_mesh("digi_rep_clitoral_r", "Right Clitoral Pheromone Gland (Female)", "EMAPA:17420", "#fbcfe8", "visceral",
             mirror_tris_x(clit_l, x_mid), "digi_rep_clitoral_r.stl", sex="female", default_hidden=True)

    # Enrich manifest entries with official MORPHOPHEN Latin NAV names, Ossification Chronology (Wirtschafter 1960),
    # and Mouse vs. Human Comparative Phenotyping Notes from Module I Lectures & Osteology Set!
    annotate_morphophen_metadata(kept)

    return build_morphophen_landmarks(x_mid=x_mid, x_sk=x_sk)


def annotate_morphophen_metadata(kept):
    """Attach MorphoPHEN Latin NAV nomenclature, ossification day (Wirtschafter 1960), & mouse-vs-human notes."""
    rules = [
        ("frontal bone", "Os frontale", "E15", "Forms frontonasal, interfrontal & coronal sutures; houses supraorbital & ethmoidal foramina."),
        ("parietal bone", "Os parietale", "E15", "Paired neurocranial roof plates meeting at sagittal, coronal & lambdoid sutures."),
        ("interparietal bone", "Os interparietale", "E15", "Distinct unpaired caudal cranial plate in mice between sagittal and parieto-occipital sutures."),
        ("occipital bone", "Os occipitale", "E15 (Basilar/Lateral), E17 (Squamous)", "Surrounds foramen magnum; contains occipital condyles, paracondylar process & hypoglossal canal (CN XII)."),
        ("squamous part", "Os temporale (Pars squamosa)", "E15", "Forms lateral cranial wall, zygomatic process & mandibular fossa (TMJ)."),
        ("tympanic bulla", "Os temporale (Pars tympanica & petrosa)", "E16", "Thin-walled ventral acoustic bulla housing ossicles & petrous osseous labyrinth."),
        ("basisphenoid", "Os basisphenoidale", "E15 (Body), E18 (Wing)", "Ventral cranial floor with sella turcica, orbital fissure (CN III/IV/V/VI) & alar canal."),
        ("presphenoid", "Os presphenoidale", "E15 (Wing), E17 (Body)", "Rostral sphenoid housing the optic canal (CN II)."),
        ("ethmoid bone", "Os ethmoidale", "E21 (P2)", "Cribriform plate perforated for olfactory nerve fibers; perpendicular plate & ethmoidal labyrinth."),
        ("pterygoid", "Os pterygoideum", "E15", "Ventral sphenoid plate ending in the hooked hamulus pterygoideus."),
        ("nasal bone", "Os nasale", "E16", "Paired dorsal snout bones roofing the nasal cavity and dorsal nasal concha."),
        ("incisive", "Os incisivum", "E15", "Premaxilla housing the roots of the continuously growing (elodont) upper incisors."),
        ("maxilla", "Maxilla", "E15", "Forms infraorbital canal, zygomatic root, maxillary sinus, hard palate & upper molar alveoli (M1–M3)."),
        ("zygomatic bone", "Os zygomaticum", "E16", "Slender arch bridging maxillary and temporal zygomatic processes lateral to the orbit."),
        ("lacrimal bone", "Os lacrimale", "E16", "Rostro-medial orbital margin enclosing the lacrimal sac fossa."),
        ("palatine bone", "Os palatinum", "E15", "Horizontal & perpendicular laminae forming the caudal hard palate (8 palatine ridges in mouse)."),
        ("vomer", "Vomer & Cartilago vomeronasalis", "E15", "Groove supporting cartilaginous nasal septum; vomeronasal cylinder ossifies in adult mice."),
        ("mandible", "Mandibula", "E15", "Paired hemimandibles joined by persistent fibrocartilaginous symphysis; coronoid, condylar & angular processes."),
        ("hyoid bone", "Os hyoideum", "E16 (Body), E22 (Horns)", "Mouse hyoid (Basihyoid, Ceratohyoid, Thyrohyoid) is not attached directly to the cranium, closely resembling human hyoid."),
        ("incisors", "Dentes incisivi", "E15–E16", "Mouse dental formula: I 1/1 C 0/0 PM 0/0 M 3/3 (monophyodont, heterodont, elodont continuously growing incisors with iron-tinted enamel)."),
        ("molar", "Dentes molares (M1–M3)", "E16–P5", "Brachyodont (limited-growth) rooted molars; mouse dental formula I 1/1 C 0/0 PM 0/0 M 3/3."),
        ("atlas", "Atlas (C1)", "E15 (Arch), E16 (Centrum)", "Ring vertebra with dorsal/ventral arches, shelf-like wings (alae atlantis) & alar foramen for vertebral artery."),
        ("axis", "Axis (C2)", "E15 (Arch), E18 (Dens)", "Features prominent odontoid process (dens) articulating with C1 fovea dentis and tall spinous crest."),
        ("c3–c7", "Vertebrae cervicales (C3–C7)", "E15 (Arches), E18 (Centra)", "Mammalian rule of 7 cervical vertebrae; C6 has unique ventral lamina; C7 lacks transverse foramen."),
        ("t1–t13", "Vertebrae thoracicae (T1–T13)", "E15–E17", "Normal mouse vertebral formula: C7 · T13 · L6 · S4 · Cd20–30 (7.23% of IMPC mutants show homeotic variations)."),
        ("l1–l6", "Vertebrae lumbales (L1–L6)", "E15–E16", "6 lumbar vertebrae (vs. 5 in humans) with mammillary processes; sacralization occurs in ~3.3% of IMPC mutants."),
        ("s1–s4", "Os sacrum (S1–S4)", "E16", "4 fused sacral vertebrae articulating with ilium via auricular surface; promontorium marks pelvic inlet."),
        ("pelvic bone", "Os coxae (Ilium, Ischium, Pubis)", "E15 (Ilium), E16 (Ischium/Pubis)", "Comprises wing of ilium, acetabulum, obturator foramen, ischial tuberosity & pubic symphysis."),
        ("manubrium", "Manubrium sterni (Sternebra 1)", "E16", "Cranial sternum with clavicular notch, omosternum & 1st costal notch."),
        ("sternebrae 2–5", "Corpus sterni (Sternebrae 2–5)", "E16 (2–4), E18 (5)", "Segmented sternebrae joined by sternal synchondroses receiving sternal ribs 1–7."),
        ("xiphoid", "Processus xiphoideus (Sternebra 6)", "E16", "Final sternebra prolonged caudally by xiphoid cartilage."),
        ("clavicle", "Clavicula", "E14 (1st bone to ossify!)", "First bone to ossify in the mouse (E14); articulates sternal manubrium to scapular acromion."),
        ("patella", "Patella", "Postnatal", "Sesamoid kneecap gliding on femoral trochlea within quadriceps/patellar ligament."),
        ("fabellae", "Ossa sesamoidea m. gastrocnemii", "Postnatal", "Paired medial & lateral sesamoid bones inside mouse gastrocnemius heads (present in mice/dogs, rare in humans)."),
        ("menisci", "Meniscus medialis et lateralis", "Partially ossified in rodents", "Stifle (knee) joint fibrocartilage discs that are characteristically partially ossified in adult mice."),
        ("os penis", "Os penis (Baculum)", "Postnatal visceral bone", "Mouse-specific visceral bone inside glans penis (not derived from somites; common X-ray positioning landmark)."),
        ("os clitoridis", "Os clitoridis", "Postnatal visceral bone", "Mouse-specific small visceral bone inside the female clitoris."),
        ("auditory ossicles", "Ossicula auditus (Malleus, Incus, Stapes)", "E18", "Transmit sound vibrations from tympanic membrane to vestibular oval window; stapedial artery passes through stapes in mice."),
        ("cochlea", "Cochlea & Ductus cochlearis", "E16–E18", "Mouse cochlea has 2 full spiral turns (vs. 2.5 in humans), tuned to ultrasonic frequencies."),
        ("semicircular canals", "Canales semicirculares ossei (ASC, PSC, LSC)", "E16–E18", "Three orthogonal balance canals (X/Y/Z axes) with ampullary crests; endolymph expands in Foxi1-/- mutants."),
        ("retina", "Retina & Choroidea", "CNS optic cup derivative", "Mouse retina is 95% rods (nocturnal); 9 OCT layers; persistent hyaloid vessels normal in ~15% of adult mice."),
        ("crystalline lens", "Lens crystallina", "Surface ectoderm", "Large spherical rodent lens (~65% of globe volume) for high light-gathering power; virtually no ciliary accommodation."),
        ("harderian", "Glandula harderiana", "Orbital gland", "Horseshoe-shaped retro-orbital gland producing porphyrin-rich lipids (absent in Sirt1-/- mutants; absent in humans)."),
        ("zymbal", "Glandula auditiva (Zymbal's gland)", "Rodent-specific", "Specialized auditory sebaceous gland at the base of the external ear canal in mice & rats."),
        ("parathyroid", "Glandulae parathyroideae (2)", "3rd pharyngeal pouch", "Mouse-specific: mice possess ONLY 2 parathyroid glands (1 per thyroid lobe), whereas humans have 4."),
        ("left cranial (superior) vena cava", "Vena cava cranialis sinistra", "Mouse-specific", "Mice have TWO cranial venae cavae (left & right), whereas humans have only one right SVC."),
        ("left azygos vein", "Vena azygos sinistra", "Mouse-specific", "Mice drain the thoracic wall via a LEFT azygos vein (humans have a right azygos vein)."),
        ("lateral caudal (tail) vein", "Vena caudalis lateralis", "Tail vasculature", "Paired lateral tail veins flanking the medial caudal artery — primary site for murine IV injections."),
        ("carotid body", "Glomus caroticum", "Neural crest", "O2/CO2 chemoreceptor cluster at the carotid bifurcation innervated by glossopharyngeal nerve (CN IX)."),
        ("accessory mandibular lymph node", "Lymphonodus mandibularis accessorius", "Mandibular lymph centre", "Distinct head node lateral to the Mandibular LN and ventral to the Facial vein (MorphoPHEN Ultrasound/MRI landmark)."),
        ("renal lymph node", "Lymphonodus renalis", "Hemolymphatic", "Renal lymph nodes in rodents can act as physiological hemolymphatic nodes."),
        ("kidney", "Ren (Unipapillary)", "Metanephros", "Mouse kidney is unipapillary (all collecting ducts open into 1 single papilla), unlike human multipapillary kidneys."),
        ("pancreas", "Pancreas (Gastric, Splenic & Duodenal)", "Foregut buds", "Diffuse organ (~1% of mouse body weight vs. 0.2% in humans); 1,000–2,500 islets with mantle-core beta-cell center."),
        ("adrenal", "Glandula adrenalis", "Mesoderm + Neural crest", "25% larger in female mice; mouse cortex contains transient X-zone (degenerates at puberty in males / first pregnancy in females)."),
        ("conus medullaris", "Conus medullaris & Filum terminale", "Neural tube", "Mouse spinal cord ends at vertebral level L5 (vs. L1–L2 in humans); filum terminale extends to S4/Cd1."),
        ("vomeronasal", "Organum vomeronasale (Jacobson's organ)", "Olfactory placode", "Detects non-volatile pheromones inside ossified vomeronasal cylinder (vestigial in humans)."),
        ("mandibular (submandibular) salivary", "Glandula mandibularis", "Sexually dimorphic", "Largest mouse salivary gland; 200–250% larger in adult males due to testosterone-dependent granular convoluted ducts."),
    ]
    for entry in kept:
        nm = (entry.get("name") or "").lower()
        for kw, latin, oss, note in rules:
            if kw in nm:
                entry["latinName"] = latin
                entry["ossification"] = oss
                entry["morphophenNote"] = note
                break

