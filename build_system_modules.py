#!/usr/bin/env python3
"""
Builds ALL 5 Dedicated Standalone Adult Mouse 3D System Atlas Modules from our
Complete Standing Adult Experimental Lab Mouse (USC Digimouse 8-12 wk / 28 g):

  1) `NERVOUS-ATLAS`  (00000000-0000-4000-8000-000000000003) — Complete CNS, 12/12 Cranial Nerves, Autonomic & Plexuses
  2) `LYMPH-ATLAS`    (00000000-0000-4000-8000-000000000004) — Complete Lymphatic System, Ducts, Spleen, Thymus & All 13 Lymph Node Groups
  3) `CARDIO-ATLAS`   (00000000-0000-4000-8000-000000000005) — Complete Cardiovascular System, Heart + 4 Valves, Aorta, Vena Cava & Circle of Willis
  4) `MUSCULO-ATLAS`  (00000000-0000-4000-8000-000000000006) — Complete Adult Musculoskeletal Atlas (Skeleton, 13 Rib Pairs, Tail, Trunk & All 4 Limb Muscles)
  5) `VISCERAL-ATLAS` (00000000-0000-4000-8000-000000000007) — Complete Respiratory, Digestive, Endocrine, Urinary (58 Kidney Parts) & Male/Female Reproductive Atlas

Zero third-party dependencies. Automatically discovered in All Models & featured in Whole Mouse Hub.
"""

import json
import shutil
import time
from pathlib import Path

BASE = Path(__file__).parent / "data" / "models"
DIGI_DIR = BASE / "00000000-0000-4000-8000-000000000001"

NERVOUS_UUID = "00000000-0000-4000-8000-000000000003"
LYMPH_UUID   = "00000000-0000-4000-8000-000000000004"
CARDIO_UUID  = "00000000-0000-4000-8000-000000000005"
MUSCULO_UUID = "00000000-0000-4000-8000-000000000006"
VISCERAL_UUID = "00000000-0000-4000-8000-000000000007"


def build_module(target_uuid, ema_id, title, short_type, abstract, model_info, predicate):
    src_m = json.loads((DIGI_DIR / "manifest.json").read_text(encoding="utf-8"))
    out_dir = BASE / target_uuid
    surf_dir = out_dir / "surfaces"
    surf_dir.mkdir(parents=True, exist_ok=True)

    selected = []
    keep_names = set()
    for x in src_m["meshes"]:
        if predicate(x):
            src_f = DIGI_DIR / x["file"]
            if not src_f.exists():
                continue
            dst_f = surf_dir / x["filename"]
            shutil.copy2(src_f, dst_f)
            keep_names.add(x["filename"])
            selected.append(dict(x))

    # Remove stale replaced STLs in system module surfaces directory
    for existing in surf_dir.glob("*.stl"):
        if existing.name not in keep_names:
            existing.unlink()

    item_summary = {
        "uuid": target_uuid,
        "title": title,
        "emaId": ema_id,
        "theilerStage": "Adult",
        "theilerNum": 28,
        "age": "Adult (P56–P84, 8–12 wk, 28 g)",
        "specimenType": short_type,
        "collectionKey": "late",
        "collectionLabel": "Adult Mouse System 3D Atlases",
        "category": "3D Models",
        "handle": "",
        "handleUrl": "https://atlas.brain-map.org/",
        "doi": "",
        "datashareUrl": "https://neuroimage.usc.edu/neuro/Digimouse",
        "citation": src_m.get("item", {}).get("citation", "Built from open-access USC Digimouse Adult Whole-Body CT, Allen Institute Adult Mouse Brain CCFv3 (P56), Edinburgh eMouseAtlas (CC BY 4.0), and EU MORPHOPHEN mouse anatomical references."),
        "abstract": abstract.format(n=len(selected)),
        "subjects": ["Adult Mouse", short_type, "3D Anatomy"],
        "creators": ["USC Digimouse + Allen Brain Institute + eMouseAtlas 3D Studio"],
        "rights": "Open Access Scientific Research Data",
        "featured": True,
    }

    # Share Adult Digimouse Micro-CT volume via niftiSourceUuid (0 extra bytes on GitHub Pages!)
    manifest = {
        "uuid": target_uuid,
        "loadedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "displayRotation": src_m.get("displayRotation", [-1.57079632679, 0.0, 0.0]),
        "item": item_summary,
        "domains": src_m.get("domains", []),
        "meshes": selected,
        "meshCount": len(selected),
        "niftiSourceUuid": "00000000-0000-4000-8000-000000000001",
        "nifti": src_m.get("nifti", {"reference": None, "anatomy": None, "others": []}),
        "availableNifti": src_m.get("availableNifti", []),
        "texts": {
            "modelInfo": model_info.format(n=len(selected)),
            "citation": item_summary["citation"],
            "readme": "Standalone focused 3D system atlas inside the translucent Standing Adult Mouse outline.",
            "url": "https://neuroimage.usc.edu/neuro/Digimouse",
        },
        "thumbnail": "",
        "images": [],
        "pdfs": [],
        "allBitstreams": [],
        "skippedFiles": [],
    }
    if target_uuid == MUSCULO_UUID and src_m.get("landmarks"):
        manifest["landmarks"] = src_m["landmarks"]

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    mb = sum(x.get("sizeBytes", 0) for x in selected) / 1e6
    print(f"Built {ema_id:14s} ({target_uuid}): {len(selected):3d} smooth 3D parts ({mb:4.1f} MB)")


def main():
    # 1) Full Nervous System 3D Atlas (12/12 Cranial Nerves + 25 Allen Brain Regions + Cord + Autonomic + Plexuses)
    build_module(
        NERVOUS_UUID,
        "NERVOUS-ATLAS",
        "Full Mouse Nervous System 3D Atlas (25 Brain Regions, 12/12 Cranial Nerves, Spinal Cord & Plexuses)",
        "Full Nervous System 3D Atlas",
        "Dedicated Adult Mouse Nervous System Atlas ({n} smooth structures): ALL 25 Allen CCFv3 Adult Brain regions, Pineal & Pituitary, Spinal Cord, ALL 12/12 Cranial Nerves (CN I–XII), Eyes, Inner Ears, Vomeronasal Organ, DRG Chains, Sympathetic Trunks, Celiac Plexus, Phrenic, Intercostal, Brachial & Lumbosacral Plexuses, Limb & Tail Nerves.",
        "Full Mouse Nervous System 3D Atlas ({n} smooth 3D parts)\n\n"
        "- CNS: Translucent Brain + ALL 25 Allen CCFv3 Adult Brain regions + Pineal & Pituitary + Spinal Cord + Cauda Equina\n"
        "- 12/12 Cranial Nerves: CN I (Olfactory), CN II (Optic + Chiasm), CN III (Oculomotor), CN IV (Trochlear), CN V (Trigeminal), CN VI (Abducens), CN VII (Facial), CN VIII (Vestibulocochlear), CN IX (Glossopharyngeal), CN X (Vagus), CN XI (Accessory), CN XII (Hypoglossal)\n"
        "- Autonomic & Peripheral: Sympathetic Trunks, DRGs, Celiac Plexus, Phrenic, Intercostal, Brachial/Lumbosacral Plexuses, Limb & Tail Nerves",
        lambda x: x.get("category") in {"nervous", "outer_shell"},
    )

    # 2) Full Lymphatic System & Lymph Nodes 3D Atlas
    build_module(
        LYMPH_UUID,
        "LYMPH-ATLAS",
        "Full Mouse Lymphatic System & Lymph Nodes 3D Atlas (All 13 Node Groups, Ducts, Spleen & Thymus)",
        "Lymphatic & Lymph Nodes 3D Atlas",
        "Dedicated Adult Mouse Lymphatic & Immune System Atlas ({n} smooth structures): Thoracic Duct, Cisterna Chyli, Right Lymphatic Duct, Peyer's Patches, Spleen & Thymus, plus ALL 13 classical mouse lymph node groups (Mandibular, Parotid, Deep Cervical, Axillary, Brachial, Mediastinal, Mesenteric, Pancreaticoduodenal, Renal, Lumbar, Inguinal, Sciatic, Popliteal & Caudal).",
        "Full Mouse Lymphatic System & Lymph Nodes 3D Atlas ({n} smooth 3D parts)\n\n"
        "- Lymphoid Organs: Thymus Gland, Spleen, Peyer's Patches\n"
        "- Main Trunks: Thoracic Duct, Cisterna Chyli, Right Lymphatic Duct\n"
        "- All 13 Mouse Lymph Node Groups: Mandibular, Parotid, Deep Cervical, Axillary, Brachial, Mediastinal, Mesenteric Chain, Pancreaticoduodenal, Renal, Lumbar, Inguinal, Sciatic, Popliteal & Caudal",
        lambda x: x.get("category") in {"lymphatic", "outer_shell"} or x.get("name", "").lower().strip() in {"spleen", "thymus gland"},
    )

    # 3) Full Cardiovascular & Heart Valves 3D Atlas
    build_module(
        CARDIO_UUID,
        "CARDIO-ATLAS",
        "Full Mouse Cardiovascular & Heart Valves 3D Atlas (Heart Chambers, 4 Valves, Aorta, Vena Cava & Circle of Willis)",
        "Cardiovascular & Heart 3D Atlas",
        "Dedicated Adult Mouse Cardiovascular System Atlas ({n} smooth structures): Translucent Adult Heart containing ALL 8 smooth Chambers & 4 Heart Valves (Aortic, Mitral, Pulmonary, Tricuspid), Aortic Arch, Thoracic & Abdominal Aorta, Superior & Inferior Vena Cava, Pulmonary/Carotid/Subclavian/Jugular/Renal/Iliac/Portal Vessels, Circle of Willis & Dural Venous Sinuses.",
        "Full Mouse Cardiovascular & Heart Valves 3D Atlas ({n} smooth 3D parts)\n\n"
        "- Heart & All 4 Valves: Translucent Heart wall + Left/Right Ventricle Lumens, Atrium, Aortic, Mitral, Pulmonary & Tricuspid Valves, Coronary Artery\n"
        "- Systemic & Cerebral Circulation: Aorta, Vena Cava, Pulmonary, Carotid, Subclavian, Jugular, Renal, Iliac, Hepatic Portal Vein, Circle of Willis & Dural Venous Sinuses",
        lambda x: x.get("category") in {"cardiovascular", "outer_shell"},
    )

    # 4) Full Adult Musculoskeletal 3D Atlas
    build_module(
        MUSCULO_UUID,
        "MUSCULO-ATLAS",
        "Full Adult Mouse Skeleton & Muscles 3D Atlas (Skull, Spine, 13 Rib Pairs, Tail, Trunk & All 4 Limbs)",
        "Musculoskeletal 3D Atlas",
        "Dedicated Adult Mouse Musculoskeletal Atlas ({n} smooth structures): Split Skull, Spine, Pelvis, 13 Rib Pairs, Sternum, Clavicles, Patellae, Rodent Incisors & Molars, Smooth Tail, Major Trunk Muscles (Pectoralis, Trapezius, Latissimus Dorsi, Erector Spinae, Rectus Abdominis, Obliques, Intercostals, Diaphragm, Sternocleidomastoid, Temporalis, Masseter) plus individual Left & Right Forelimb and Hindlimb bones & muscles.",
        "Full Adult Mouse Musculoskeletal 3D Atlas ({n} smooth 3D parts)\n\n"
        "- Complete Skeleton: Skull, Cervical/Thoracic/Lumbar Spine, Pelvis, 13 Rib Pairs, Sternum, Clavicles, Patellae, Incisors, Molars & Tail\n"
        "- Complete Muscular System: Trunk/Back/Chest/Abdominal/Neck/Jaw muscles + Diaphragm + Individual Left & Right Forelimb & Hindlimb muscles",
        lambda x: x.get("category") in {"skeletal", "muscular", "outer_shell"},
    )

    # 5) Full Visceral, Respiratory, Digestive, Urinary & Male/Female Reproductive 3D Atlas
    build_module(
        VISCERAL_UUID,
        "VISCERAL-ATLAS",
        "Full Adult Mouse Visceral, Organ & Male/Female Reproductive 3D Atlas (Lungs, GI, 58 Kidney Parts & Sex Toggle)",
        "Visceral & Reproductive 3D Atlas",
        "Dedicated Adult Mouse Internal Organs Atlas ({n} smooth structures) with 1-click Male/Female switcher: Upper Airway (Nasal Cavity, Pharynx, Larynx, Trachea, Bronchial Trees, Lungs), Full GI (Esophagus, Stomach, Liver, Gallbladder, Bile/Pancreatic Ducts, Duodenum, Jejunum/Ileum, Cecum, Colon/Rectum, Pancreas, Spleen), Endocrine (Thyroid, Parathyroids, Adrenals, Thymus, Harderian/Lacrimal/Salivary Glands), Urinary (58 individual Left/Right Kidney tubules + Ureters, Bladder, Urethra) & Male + Female Reproductive Systems!",
        "Full Adult Mouse Visceral & Reproductive 3D Atlas ({n} smooth 3D parts)\n\n"
        "- Respiratory: Nasal Cavity, Pharynx, Larynx, Trachea, Bronchi, Intrapulmonary Trees & Lungs\n"
        "- Digestive & Endocrine: Esophagus, Stomach, Liver, Gallbladder, Bile Ducts, Small & Large Intestine, Pancreas, Thyroid, Parathyroids, Adrenals\n"
        "- Urinary: Left & Right Kidneys (58 individual microscopic nephron/tubule parts), Ureters, Bladder & Urethra\n"
        "- Male & Female Reproductive (1-click Sex Toggle): Testes, Epididymis, Vas Deferens, Seminal Vesicles, Prostate OR Ovaries, Oviducts, Bicornuate Uterus, Cervix & 5-Pair Mammary Glands",
        lambda x: x.get("category") in {"visceral", "outer_shell"},
    )


if __name__ == "__main__":
    main()
