#!/usr/bin/env python3
"""
Edinburgh DataShare API client, catalog indexer, and on-demand dataset loader
for the e-Mouse Atlas 3D Studio.
Zero third-party dependencies (Python 3.9+ standard library only).
"""

import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATASHARE_API = "https://datashare.ed.ac.uk/server/api"
DATASHARE_WEB = "https://datashare.ed.ac.uk"

# Default featured item (user's link: EMA108 E14.5 forelimb)
FEATURED_UUID = "431e48dd-d970-47e0-ac82-ea799dc90bf3"

# Known e-Mouse Atlas collections on Edinburgh DataShare
EMOUSEATLAS_COLLECTIONS = [
    {
        "uuid": "e15f7311-c8dc-4e71-bf2a-f1bfc21f2299",
        "key": "early",
        "label": "Early Gestation (E5.5–E8.5)",
        "category": "3D Models",
        "stageRange": "TS07–TS13",
    },
    {
        "uuid": "4ffd0c03-5daa-4557-978d-90821c5aeedd",
        "key": "mid",
        "label": "Mid Gestation (E8.5–E13.0)",
        "category": "3D Models",
        "stageRange": "TS14–TS21",
    },
    {
        "uuid": "3944db8e-cf10-4043-b903-91735aea8e4f",
        "key": "late",
        "label": "Late Gestation (E13.5–E18.5)",
        "category": "3D Models",
        "stageRange": "TS22–TS27",
    },
]

# Also discover subcollections from High-Resolution Histology, eHistology Kaufman Plates, and EMAGE Wnt 3D OPT
EXTRA_COMMUNITIES = [
    {
        "uuid": "6cd38919-9fa9-4d95-bac1-4ab7e33e177a",
        "key": "histology",
        "label": "High-Res Histology Sections",
        "category": "Histology",
    },
    {
        "uuid": "44ff7975-8de7-4581-a2e7-456b507c4203",
        "key": "ehistology",
        "label": "Kaufman eHistology Atlas Plates",
        "category": "Histology",
    },
    {
        "uuid": "0f725f71-4d0c-41d8-989d-2db3827aeb5b",
        "key": "emage_opt",
        "label": "EMAGE 3D Gene Expression (Wnt OPT)",
        "category": "Gene Expression",
    },
]

USER_AGENT = "eMouseAtlas-3D-Studio/1.0 (https://datashare.ed.ac.uk)"


def http_get_json(url: str, timeout: int = 30) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_download_file(
    url: str,
    dest_path: Path,
    progress_cb=None,
    timeout: int = 120,
) -> int:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    downloaded = 0
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        with open(tmp_path, "wb") as f:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if progress_cb:
                    progress_cb(downloaded, total)
    tmp_path.replace(dest_path)
    return downloaded


def get_meta(metadata: Dict[str, Any], key: str, default: str = "") -> str:
    vals = metadata.get(key) or []
    if not vals:
        return default
    return str(vals[0].get("value") or default).strip()


def get_meta_list(metadata: Dict[str, Any], key: str) -> List[str]:
    vals = metadata.get(key) or []
    return [str(v.get("value")).strip() for v in vals if v.get("value")]


def parse_item_summary(raw_item: Dict[str, Any], collection_info: Dict[str, str]) -> Dict[str, Any]:
    uuid = raw_item.get("uuid") or raw_item.get("id")
    md = raw_item.get("metadata") or {}
    title = raw_item.get("name") or get_meta(md, "dc.title", "Untitled Model")

    ema_match = re.search(r"\b(EMA\d+[a-zA-Z]?)\b", title, re.IGNORECASE)
    ts_match = re.search(r"\bTS\s*(\d{1,2})\b", title, re.IGNORECASE)
    age_match = re.search(r"\bE\s*(\d{1,2}(?:\.\d+)?)\b", title, re.IGNORECASE)

    ema_id = ema_match.group(1).upper() if ema_match else ""
    ts_num = int(ts_match.group(1)) if ts_match else None
    ts_label = f"TS{ts_num:02d}" if ts_num is not None else ""
    age_label = f"E{age_match.group(1)}" if age_match else ""

    # Determine specimen type from title
    t_lower = title.lower()
    if "forelimb" in t_lower or "hindlimb" in t_lower or "limb" in t_lower:
        specimen_type = "Limb"
    elif "kidney" in t_lower or "urogenital" in t_lower:
        specimen_type = "Kidney / Organ"
    elif "histology" in t_lower or "section" in t_lower or collection_info.get("category") == "Histology":
        specimen_type = "Histology"
    elif "brain" in t_lower or "head" in t_lower:
        specimen_type = "Head / Brain"
    elif "heart" in t_lower:
        specimen_type = "Heart"
    else:
        specimen_type = "Whole Embryo"

    uris = get_meta_list(md, "dc.identifier.uri")
    doi = next((u for u in uris if "doi.org" in u), "")
    handle_url = next((u for u in uris if "hdl.handle.net" in u), "")

    thumb_href = ((raw_item.get("_links") or {}).get("thumbnail") or {}).get("href") or ""

    return {
        "uuid": uuid,
        "title": title,
        "emaId": ema_id,
        "theilerStage": ts_label,
        "theilerNum": ts_num,
        "age": age_label,
        "specimenType": specimen_type,
        "collectionKey": collection_info.get("key", "other"),
        "collectionLabel": collection_info.get("label", "eMouseAtlas"),
        "category": collection_info.get("category", "3D Models"),
        "handle": raw_item.get("handle") or "",
        "handleUrl": handle_url,
        "doi": doi,
        "datashareUrl": f"{DATASHARE_WEB}/items/{uuid}",
        "citation": get_meta(md, "dc.identifier.citation"),
        "abstract": get_meta(md, "dc.description.abstract"),
        "tableOfContents": get_meta(md, "dc.description.tableofcontents"),
        "subjects": get_meta_list(md, "dc.subject"),
        "creators": get_meta_list(md, "dc.creator"),
        "rights": get_meta(md, "dc.rights"),
        "thumbnailApiUrl": thumb_href,
        "featured": uuid == FEATURED_UUID,
    }


def fetch_collection_items(collection_uuid: str, collection_info: Dict[str, str]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    page = 0
    size = 100
    while True:
        url = (
            f"{DATASHARE_API}/discover/search/objects"
            f"?scope={urllib.parse.quote(collection_uuid)}&dsoType=ITEM&page={page}&size={size}"
        )
        data = http_get_json(url, timeout=45)
        search_res = (data.get("_embedded") or {}).get("searchResult") or {}
        objects = (search_res.get("_embedded") or {}).get("objects") or []
        for obj in objects:
            idx_obj = (obj.get("_embedded") or {}).get("indexableObject")
            if idx_obj and idx_obj.get("type") == "item":
                items.append(parse_item_summary(idx_obj, collection_info))
        page_info = search_res.get("page") or {}
        total_pages = int(page_info.get("totalPages") or 1)
        page += 1
        if page >= total_pages or not objects:
            break
    return items


def build_catalog(data_dir: Path) -> Dict[str, Any]:
    all_items: List[Dict[str, Any]] = []
    seen_uuids = set()
    collections_meta = []

    for col in EMOUSEATLAS_COLLECTIONS:
        try:
            col_items = fetch_collection_items(col["uuid"], col)
            for it in col_items:
                if it["uuid"] not in seen_uuids:
                    seen_uuids.add(it["uuid"])
                    all_items.append(it)
            collections_meta.append({**col, "count": len(col_items)})
        except Exception as exc:
            collections_meta.append({**col, "count": 0, "error": str(exc)})

    # Also index High-Res Histology subcollections
    for comm in EXTRA_COMMUNITIES:
        try:
            sub_data = http_get_json(f"{DATASHARE_API}/core/communities/{comm['uuid']}/collections")
            sub_cols = (sub_data.get("_embedded") or {}).get("collections") or []
            comm_count = 0
            for sc in sub_cols:
                sc_info = {
                    "uuid": sc["uuid"],
                    "key": comm["key"],
                    "label": sc.get("name") or comm["label"],
                    "category": comm["category"],
                }
                sc_items = fetch_collection_items(sc["uuid"], sc_info)
                for it in sc_items:
                    if it["uuid"] not in seen_uuids:
                        seen_uuids.add(it["uuid"])
                        all_items.append(it)
                        comm_count += 1
            collections_meta.append({**comm, "count": comm_count})
        except Exception as exc:
            collections_meta.append({**comm, "count": 0, "error": str(exc)})

    # Sort: 3D Models first by Theiler stage, then Gene Expression, then Histology
    def sort_key(it: Dict[str, Any]):
        cat_map = {"3D Models": 0, "Gene Expression": 1, "Histology": 2}
        cat_order = cat_map.get(it["category"], 3)
        ts = it["theilerNum"] if it["theilerNum"] is not None else 999
        ema_num_m = re.search(r"(\d+)", it["emaId"] or "")
        ema_num = int(ema_num_m.group(1)) if ema_num_m else 99999
        return (cat_order, ts, ema_num, it["title"])

    all_items.sort(key=sort_key)

    catalog = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "featuredUuid": FEATURED_UUID,
        "totalItems": len(all_items),
        "collections": collections_meta,
        "items": all_items,
    }

    data_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = data_dir / "catalog.json"
    with open(catalog_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)
    return catalog


def fetch_single_item_metadata(uuid: str) -> Dict[str, Any]:
    raw = http_get_json(f"{DATASHARE_API}/core/items/{uuid}")
    col_info = {"key": "custom", "label": "Edinburgh DataShare Item", "category": "3D Models"}
    try:
        col = http_get_json(f"{DATASHARE_API}/core/items/{uuid}/owningCollection")
        col_name = col.get("name") or ""
        col_info["label"] = col_name
        if "Early" in col_name:
            col_info["key"] = "early"
        elif "Mid" in col_name:
            col_info["key"] = "mid"
        elif "Late" in col_name:
            col_info["key"] = "late"
        elif "Histology" in col_name or "Section" in col_name:
            col_info["key"] = "histology"
            col_info["category"] = "Histology"
    except Exception:
        pass
    return parse_item_summary(raw, col_info)


def fetch_item_bitstreams(uuid: str) -> List[Dict[str, Any]]:
    bundles_resp = http_get_json(f"{DATASHARE_API}/core/items/{uuid}/bundles?size=50")
    bundles = (bundles_resp.get("_embedded") or {}).get("bundles") or []
    original_bundle = next((b for b in bundles if b.get("name") == "ORIGINAL"), None)
    if not original_bundle:
        return []
    bs_href = original_bundle["_links"]["bitstreams"]["href"]
    bitstreams: List[Dict[str, Any]] = []
    page = 0
    while True:
        sep = "&" if "?" in bs_href else "?"
        resp = http_get_json(f"{bs_href}{sep}page={page}&size=100")
        batch = (resp.get("_embedded") or {}).get("bitstreams") or []
        for bs in batch:
            bitstreams.append({
                "uuid": bs.get("uuid") or bs.get("id"),
                "name": bs.get("name") or "",
                "sizeBytes": int(bs.get("sizeBytes") or 0),
                "contentUrl": ((bs.get("_links") or {}).get("content") or {}).get("href") or "",
            })
        page_info = resp.get("page") or {}
        total_pages = int(page_info.get("totalPages") or 1)
        page += 1
        if page >= total_pages or not batch:
            break
    return bitstreams


def parse_anatomy_txt(text: str) -> List[Dict[str, Any]]:
    """
    Parse ITK-SNAP label description file (*_anatomy.txt).
    Format: IDX R G B A VIS MSH "LABEL"
    """
    domains: List[Dict[str, Any]] = []
    pattern = re.compile(
        r'^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([0-9.]+)\s+(\d+)\s+(\d+)\s+"(.*)"\s*$'
    )
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = pattern.match(line)
        if not m:
            continue
        idx = int(m.group(1))
        if idx == 0:
            continue
        r, g, b = int(m.group(2)), int(m.group(3)), int(m.group(4))
        alpha = float(m.group(5))
        raw_label = m.group(8).strip()

        emapa_match = re.match(r"^(EMAPA:\d+)\s+(.*)$", raw_label)
        if emapa_match:
            emapa_id = emapa_match.group(1)
            name = emapa_match.group(2).strip()
        else:
            emapa_id = ""
            name = raw_label

        domains.append({
            "index": idx,
            "emapaId": emapa_id,
            "name": name,
            "rawLabel": raw_label,
            "color": [r, g, b],
            "hex": f"#{r:02x}{g:02x}{b:02x}",
            "alpha": alpha,
            "category": classify_anatomy_term(name, idx),
        })
    return domains


def classify_anatomy_term(name: str, idx: int) -> str:
    n = name.lower().strip()
    if n in ("reference", "reference surface", "reference surface (outer shell)", "ref", "embryo surface", "outer surface") or "outer shell" in n:
        return "outer_shell"
    if idx == 1 and any(k in n for k in ["forelimb", "hindlimb", "embryo", "whole", "body", "skin", "surface"]):
        return "outer_shell"
    # Check cardiovascular BEFORE nervous so "heart" doesn't match "ear" or "ventricle"
    if any(k in n for k in [
        "heart", "aorta", "aortic", "artery", "arterial", "vein", "vena cava",
        "vessel", "cardio", "pericardi", "atrium", "blood", "vascular", "carotid",
        "jugular", "azygos", "celiac trunk", "myocardium", "endocardium"
    ]):
        return "cardiovascular"
    if any(k in n for k in [
        "bone", "radius", "ulna", "humerus", "scapula", "metacarpal", "carpal",
        "capitate", "centrale", "falciform", "hamate", "scapholunate", "trapezium",
        "trapezoid", "triquetrum", "femur", "tibia", "fibula", "rib", "vertebra",
        "skull", "cranium", "cartilage", "skeleton", "ossification", "ossicle",
        "phalanx", "clavicle", "pelvis", "calcaneus", "calcaneum", "cuboid", "cuneiform",
        "navicular", "talus", "patella", "ligamentum", "metatarsal", "tarsal",
        "mandible", "maxilla", "sternum", "nasal capsule", "nasal septum",
        "notochord", "somite", "hyoid", "sacrum", "ilium", "ischium", "pubis",
        "tooth", "incisor", "molar", "occipital", "sphenoid"
    ]):
        return "skeletal"
    if any(k in n for k in [
        "muscle", "flexor", "extensor", "abductor", "adductor", "biceps", "triceps",
        "deltoid", "brachialis", "pronator", "supinator", "palmaris", "scapularis",
        "spinatus", "teres", "latissimus", "anconeus", "opponens", "lumbrical",
        "interosseus", "tensor", "pectoralis", "myotome", "masseter", "diaphragm",
        "tongue", "gastrocnemius", "peroneus", "fibularis", "plantaris", "soleus",
        "caudofemoralis", "gemellus", "gluteus", "gracilis", "iliacus", "obturator",
        "pectineus", "piriformis", "popliteus", "psoas", "quadratus", "semimembranosus",
        "semitendinosus", "vastus", "rectus", "sartorius", "tibialis", "trapezius"
    ]):
        return "muscular"
    if any(k in n for k in [
        "brain", "neural", "nerve", "nervous", "spinal", "ganglion", "ventricle",
        "telencephal", "mesencephal", "rhombencephal", "diencephalon", "epithalamus",
        "thalamus", "cerebr", "cerebell", "medulla", "pons", "pituitary", "pineal",
        "adenohypophysis", "rathke", "eye", "optic", "lens", "cornea", "retina",
        "hyaloid", "aqueous humour", "otocyst", "cochlea", "semicircular", "olfactory",
        "aqueduct", "trigeminal", "vagus", "cranial", "commissure", "choroid plexus",
        "subarachnoid"
    ]) or re.search(r"\bear\b", n):
        return "nervous"
    if any(k in n for k in [
        "lung", "bronchus", "bronchiole", "trachea", "larynx", "epiglottis",
        "liver", "gallbladder", "kidney", "renal", "nephron", "glomerul", "tubule",
        "collecting duct", "calyx", "metanephros", "mesonephros", "gut", "stomach",
        "pancreas", "intestine", "spleen", "bladder", "urothelium", "oesophagus",
        "esophagus", "pharynx", "nasopharynx", "oral", "ureter", "gonad", "ovary",
        "testis", "mullerian", "adrenal", "thymus", "thyroid", "salivary", "gland",
        "peritoneum", "cloaca", "brown fat", "duodenum", "colon", "rectum", "papilla"
    ]):
        return "visceral"
    if any(k in n for k in [
        "epiblast", "ectoderm", "endoderm", "mesoderm", "trophectoderm", "trophoblast",
        "primitive streak", "reichert", "proamniotic", "amnion", "amniotic", "chorion",
        "extraembryonic", "mesenchyme", "allantois", "yolk", "skin", "placenta"
    ]):
        return "embryonic"
    return "other"


def normalize_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def match_stl_files_to_domains(
    stl_files: List[Path],
    surfaces_root: Path,
    domains: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Match extracted STL files to ITK-SNAP anatomy domains by index, EMAPA ID, or name.
    Returns enriched structure entries ready for the 3D viewer.
    """
    domain_by_idx = {d["index"]: d for d in domains}
    domain_by_emapa = {d["emapaId"].lower(): d for d in domains if d.get("emapaId")}
    domain_by_norm = {normalize_name(d["name"]): d for d in domains}

    # Palette fallback if no anatomy.txt exists
    fallback_palette = [
        "#60a5fa", "#f472b6", "#34d399", "#fbbf24", "#a78bfa",
        "#fb7185", "#2dd4bf", "#f97316", "#818cf8", "#4ade80",
    ]

    meshes: List[Dict[str, Any]] = []
    used_indices = set()

    for pos, stl_path in enumerate(sorted(stl_files, key=lambda p: p.name.lower())):
        rel = stl_path.relative_to(surfaces_root).as_posix()
        stem = stl_path.stem
        size_bytes = stl_path.stat().st_size

        matched = None

        # 1) Try EMAPA ID in filename (e.g. EMAPA_19103_radius.stl or 19103.stl)
        emapa_m = re.search(r"emapa[_:-]?(\d+)", stem, re.IGNORECASE)
        if emapa_m:
            matched = domain_by_emapa.get(f"emapa:{emapa_m.group(1)}")

        # 2) Try leading or trailing domain index (e.g. label_012.stl, 12_radius.stl, d12.stl, domain_12.stl)
        if not matched:
            idx_patterns = [
                r"^(?:label|domain|dom|idx|id|d|s)?[_-]?0*(\d+)(?:[_-].*)?$",
                r".*[_-](?:label|domain|dom|idx|id|d)?0*(\d+)$",
            ]
            for pat in idx_patterns:
                m = re.match(pat, stem, re.IGNORECASE)
                if m:
                    cand = int(m.group(1))
                    if cand in domain_by_idx:
                        matched = domain_by_idx[cand]
                        break

        # 3) Try exact or substring normalized name match
        if not matched:
            norm_stem = normalize_name(stem)
            if norm_stem in domain_by_norm:
                matched = domain_by_norm[norm_stem]
            else:
                # Try longest matching domain name inside stem
                best = None
                best_len = 0
                for norm_name, dom in domain_by_norm.items():
                    if len(norm_name) >= 4 and (norm_name in norm_stem or norm_stem in norm_name):
                        if len(norm_name) > best_len:
                            best = dom
                            best_len = len(norm_name)
                matched = best

        if matched:
            used_indices.add(matched["index"])
            meshes.append({
                "id": f"dom_{matched['index']}_{pos}",
                "index": matched["index"],
                "emapaId": matched["emapaId"],
                "name": matched["name"],
                "color": matched["color"],
                "hex": matched["hex"],
                "category": matched["category"],
                "file": f"surfaces/{rel}",
                "filename": stl_path.name,
                "sizeBytes": size_bytes,
                "isOuterShell": matched["category"] == "outer_shell",
            })
        else:
            raw_clean = re.sub(r"[_-]+", " ", stem).strip()
            emapa_prefix = re.match(r"^EMAPA[:\s]?(\d+)\s+(.*)$", raw_clean, re.IGNORECASE)
            if emapa_prefix:
                fb_emapa = f"EMAPA:{emapa_prefix.group(1)}"
                clean_name = emapa_prefix.group(2).strip()
            else:
                fb_emapa = ""
                clean_name = raw_clean
            cat = classify_anatomy_term(clean_name, 1 if pos == 0 else pos + 100)
            if cat == "outer_shell":
                hex_c = "#cbd5e1"
                r, g, b = 203, 213, 225
                if clean_name.lower() == "reference":
                    clean_name = "Reference Surface (Outer Shell)"
            else:
                hex_c = fallback_palette[pos % len(fallback_palette)]
                r = int(hex_c[1:3], 16)
                g = int(hex_c[3:5], 16)
                b = int(hex_c[5:7], 16)
            meshes.append({
                "id": f"mesh_{pos}",
                "index": 0 if cat == "outer_shell" else pos + 1000,
                "emapaId": fb_emapa,
                "name": clean_name,
                "color": [r, g, b],
                "hex": hex_c,
                "category": cat,
                "file": f"surfaces/{rel}",
                "filename": stl_path.name,
                "sizeBytes": size_bytes,
                "isOuterShell": cat == "outer_shell",
            })

    meshes.sort(key=lambda m: (0 if m["isOuterShell"] else 1, m["index"], m["name"].lower()))
    return meshes


class ModelDownloadManager:
    """Thread-safe on-demand downloader and processor for DataShare datasets."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.models_dir = data_dir / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def model_dir(self, uuid: str) -> Path:
        return self.models_dir / uuid

    def manifest_path(self, uuid: str) -> Path:
        return self.model_dir(uuid) / "manifest.json"

    def is_cached(self, uuid: str) -> bool:
        return self.manifest_path(uuid).exists()

    def get_manifest(self, uuid: str) -> Optional[Dict[str, Any]]:
        mp = self.manifest_path(uuid)
        if not mp.exists():
            return None
        with open(mp, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_status(self, uuid: str) -> Dict[str, Any]:
        with self._lock:
            job = self._jobs.get(uuid)
            if job:
                return dict(job)
        if self.is_cached(uuid):
            return {
                "uuid": uuid,
                "state": "ready",
                "progress": 100,
                "message": "Cached locally and ready",
            }
        return {
            "uuid": uuid,
            "state": "not_loaded",
            "progress": 0,
            "message": "Not downloaded yet",
        }

    def start_load(self, uuid: str, include_nifti: bool = True, item_summary: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._lock:
            cur = self._jobs.get(uuid)
            if cur and cur.get("state") in ("queued", "downloading", "extracting"):
                return dict(cur)
            if self.is_cached(uuid):
                manifest = self.get_manifest(uuid)
                # If already cached with nifti (or nifti not requested), return ready
                if not include_nifti or (manifest and (manifest.get("nifti", {}).get("reference") or not manifest.get("availableNifti"))):
                    return {
                        "uuid": uuid,
                        "state": "ready",
                        "progress": 100,
                        "message": "Already cached",
                    }
            self._jobs[uuid] = {
                "uuid": uuid,
                "state": "queued",
                "progress": 2,
                "message": "Connecting to Edinburgh DataShare...",
                "currentFile": "",
                "error": None,
            }

        t = threading.Thread(
            target=self._run_load,
            args=(uuid, include_nifti, item_summary),
            daemon=True,
        )
        t.start()
        return self.get_status(uuid)

    def _update_job(self, uuid: str, **kwargs):
        with self._lock:
            if uuid in self._jobs:
                self._jobs[uuid].update(kwargs)

    def _run_load(self, uuid: str, include_nifti: bool, item_summary: Optional[Dict[str, Any]]):
        try:
            self._update_job(uuid, state="downloading", progress=5, message="Fetching dataset metadata...")
            if not item_summary:
                item_summary = fetch_single_item_metadata(uuid)

            bitstreams = fetch_item_bitstreams(uuid)
            if not bitstreams:
                raise RuntimeError("No downloadable files found in this DataShare item.")

            mdir = self.model_dir(uuid)
            mdir.mkdir(parents=True, exist_ok=True)

            # Classify files to download (skip huge .wlz Woolz files since NIfTI + STL cover everything)
            to_download: List[Dict[str, Any]] = []
            available_nifti = []
            skipped_files = []

            for bs in bitstreams:
                name = bs["name"]
                low = name.lower()
                if low.endswith(".wlz") or low.endswith(".wlz.gz"):
                    skipped_files.append({"name": name, "sizeBytes": bs["sizeBytes"], "url": bs["contentUrl"]})
                    continue
                if low.endswith(".nii") or low.endswith(".nii.gz"):
                    available_nifti.append(bs)
                    if include_nifti and bs["sizeBytes"] <= 850 * 1024 * 1024:
                        to_download.append(bs)
                    else:
                        skipped_files.append({"name": name, "sizeBytes": bs["sizeBytes"], "url": bs["contentUrl"]})
                    continue
                # Download Surfaces.zip, anatomy.txt, thumb.jpg, notes, pdfs, text metadata, and histology previews
                if (
                    low.endswith(".zip")
                    or low.endswith(".txt")
                    or low.endswith(".jpg")
                    or low.endswith(".jpeg")
                    or low.endswith(".png")
                    or low.endswith(".pdf")
                    or low.endswith(".stl")
                ):
                    # Guard against massive >500MB zip archives in one-click mode
                    if low.endswith(".zip") and bs["sizeBytes"] > 500 * 1024 * 1024:
                        skipped_files.append({"name": name, "sizeBytes": bs["sizeBytes"], "url": bs["contentUrl"]})
                    else:
                        to_download.append(bs)
                else:
                    skipped_files.append({"name": name, "sizeBytes": bs["sizeBytes"], "url": bs["contentUrl"]})

            total_bytes = sum(max(b["sizeBytes"], 1) for b in to_download) or 1
            completed_bytes = 0

            for idx, bs in enumerate(to_download):
                fname = os.path.basename(bs["name"])
                dest = mdir / fname
                size_mb = bs["sizeBytes"] / (1024 * 1024)
                self._update_job(
                    uuid,
                    state="downloading",
                    currentFile=fname,
                    message=f"Downloading {fname} ({size_mb:.1f} MB) [{idx + 1}/{len(to_download)}]...",
                )
                if not dest.exists() or dest.stat().st_size != bs["sizeBytes"]:
                    def cb(dl, _tot, base=completed_bytes, all_tot=total_bytes, fn=fname):
                        pct = min(85, 8 + int(((base + dl) / all_tot) * 77))
                        self._update_job(uuid, progress=pct, currentFile=fn)

                    http_download_file(bs["contentUrl"], dest, progress_cb=cb)
                completed_bytes += max(bs["sizeBytes"], 1)
                pct = min(85, 8 + int((completed_bytes / total_bytes) * 77))
                self._update_job(uuid, progress=pct)

            # Extract Surfaces.zip or any zip containing STL or preview images
            self._update_job(uuid, state="extracting", progress=88, message="Extracting 3D surface meshes & images...")
            surfaces_dir = mdir / "surfaces"
            surfaces_dir.mkdir(exist_ok=True)
            gallery_dir = mdir / "gallery"
            gallery_dir.mkdir(exist_ok=True)

            for zpath in mdir.glob("*.zip"):
                try:
                    with zipfile.ZipFile(zpath, "r") as zf:
                        img_extracted = 0
                        for member in zf.infolist():
                            if member.is_dir():
                                continue
                            mname = member.filename
                            if "__MACOSX" in mname or os.path.basename(mname).startswith("."):
                                continue
                            low_m = mname.lower()
                            if low_m.endswith(".stl"):
                                safe_name = os.path.basename(mname)
                                out_file = surfaces_dir / safe_name
                                with zf.open(member) as src, open(out_file, "wb") as dst:
                                    shutil.copyfileobj(src, dst)
                            elif low_m.endswith((".jpg", ".jpeg", ".png")) and img_extracted < 48:
                                safe_name = os.path.basename(mname)
                                out_file = gallery_dir / safe_name
                                with zf.open(member) as src, open(out_file, "wb") as dst:
                                    shutil.copyfileobj(src, dst)
                                img_extracted += 1
                except zipfile.BadZipFile:
                    pass

            # Also copy any top-level .stl files into surfaces_dir
            for stl in mdir.glob("*.stl"):
                shutil.copy2(stl, surfaces_dir / stl.name)

            # Parse anatomy label file
            domains: List[Dict[str, Any]] = []
            anatomy_txt_file = next(iter(sorted(mdir.glob("*anatomy*.txt"))), None)
            if anatomy_txt_file:
                domains = parse_anatomy_txt(anatomy_txt_file.read_text(encoding="utf-8", errors="replace"))

            stl_files = list(surfaces_dir.rglob("*.stl")) + list(surfaces_dir.rglob("*.STL"))
            # Deduplicate case-insensitively
            unique_stls = list({p.resolve(): p for p in stl_files}.values())
            meshes = match_stl_files_to_domains(unique_stls, surfaces_dir, domains)

            # Identify NIfTI files
            nifti_ref = None
            nifti_anat = None
            other_nifti = []
            for p in sorted(mdir.glob("*.nii*")):
                if p.name.endswith(".part"):
                    continue
                low = p.name.lower()
                entry = {"file": p.name, "sizeBytes": p.stat().st_size}
                if "reference" in low or "grey" in low or "gray" in low:
                    nifti_ref = entry
                elif "anatomy" in low or "label" in low or "domain" in low:
                    nifti_anat = entry
                else:
                    other_nifti.append(entry)
            if not nifti_ref and other_nifti:
                nifti_ref = other_nifti.pop(0)

            # Read text metadata files
            def read_opt(name: str) -> str:
                p = mdir / name
                return p.read_text(encoding="utf-8", errors="replace").strip() if p.exists() else ""

            images = [
                p.name
                for p in sorted(mdir.iterdir())
                if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")
            ]
            gallery_images = [
                f"gallery/{p.name}"
                for p in sorted(gallery_dir.iterdir())
                if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")
            ]
            images.extend(gallery_images)
            pdfs = [
                p.name
                for p in sorted(mdir.iterdir())
                if p.is_file() and p.suffix.lower() == ".pdf"
            ]

            manifest = {
                "uuid": uuid,
                "loadedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "item": item_summary,
                "domains": domains,
                "meshes": meshes,
                "meshCount": len(meshes),
                "nifti": {
                    "reference": nifti_ref,
                    "anatomy": nifti_anat,
                    "others": other_nifti,
                },
                "availableNifti": [
                    {"name": b["name"], "sizeBytes": b["sizeBytes"], "url": b["contentUrl"]}
                    for b in available_nifti
                ],
                "texts": {
                    "modelInfo": read_opt("model_info.txt"),
                    "citation": read_opt("citation.txt") or item_summary.get("citation", ""),
                    "readme": read_opt("README.txt"),
                    "url": read_opt("url.txt"),
                },
                "thumbnail": "thumb.jpg" if (mdir / "thumb.jpg").exists() else (images[0] if images else ""),
                "images": images,
                "pdfs": pdfs,
                "allBitstreams": [
                    {"name": b["name"], "sizeBytes": b["sizeBytes"], "url": b["contentUrl"]}
                    for b in bitstreams
                ],
                "skippedFiles": skipped_files,
            }

            with open(self.manifest_path(uuid), "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)

            self._update_job(
                uuid,
                state="ready",
                progress=100,
                currentFile="",
                message=f"Ready ({len(meshes)} 3D meshes, {len(domains)} anatomical domains)",
            )
        except Exception as exc:
            self._update_job(
                uuid,
                state="error",
                message=f"Error: {exc}",
                error=str(exc),
            )


if __name__ == "__main__":
    base = Path(__file__).parent / "data"
    print("Indexing e-Mouse Atlas collections on Edinburgh DataShare...")
    cat = build_catalog(base)
    print(f"Indexed {cat['totalItems']} items into {base / 'catalog.json'}")
    for c in cat["collections"]:
        print(f"  - {c['label']}: {c['count']} items")
