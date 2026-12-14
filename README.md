---
title: Mouse 3D Anatomy & Micro-CT Studio
emoji: 🐭
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: true
license: mit
short_description: 573-part Adult & Fetal 3D Mouse Atlas, Micro-CT & Gene Studio
---

# Murine Anatomy Atlas — 3D Structural, Micro-CT & Gene Expression Studio

**Live Interactive 3D Web Portal:** **[https://dream82.github.io/mouse-3d-anatomy-studio/](https://dream82.github.io/mouse-3d-anatomy-studio/)**  
*(Runs 100% in your browser — explore all 8 flagship 3D atlases, 573-part Adult Mouse + Live 3-Plane Micro-CT, 340-part Fetal E15 Mouse, 360° Dynamic Labels, ♂/♀ Reproductive Switcher, and 32,679 EMAGE Gene Assays with zero installation.)*

An interactive, **100% offline-capable**, zero-dependency **3D WebGL & Multi-Planar Micro-CT Web Studio** for laboratory mouse (*Mus musculus*) anatomy, developmental stages, histology, and gene expression.

Built with pure **Python 3 (standard library only)** + locally vendored **Three.js / WebGL** + a custom **NIfTI-1 3-plane CT slice engine**.

![Standing Adult Lab Mouse — 573 Smooth 3D Parts + Live 3-Plane CT](docs/adult_mouse_573.png)

---

## ✨ Key Capabilities

- **🐀 Standing Adult Experimental Lab Mouse (`8–12 wk / 28 g` — 573 Smooth 3D Parts + Live Micro-CT)**:
  - Standing prone posture with **split clickable adult skeleton** (Skull, Cervical/Thoracic Spine, Lumbar Spine, Pelvis, 13 Rib Pairs, Sternum, Clavicles, Patellae, Rodent Incisors/Molars & Smooth Tail).
  - **ALL 25 Official Allen Institute Adult Brain CCFv3 (P56) regions** embedded inside the translucent Adult Brain.
  - **All 12/12 Cranial Nerves (CN I–XII)**, Spinal Cord, Dorsal Root Ganglia, Sympathetic Autonomic Trunks, Celiac Plexus, Phrenic, Intercostal, Brachial & Lumbosacral Plexuses, Limb & Tail Nerves.
  - **Complete Mouse Lymphatic System & All 13 Classical Mouse Lymph Node Groups** (*Van den Broeck et al., 2006*): Thoracic Duct, Cisterna Chyli, Right Lymphatic Duct, Peyer's Patches, Spleen, Thymus, plus Mandibular, Parotid, Deep Cervical, Axillary, Brachial, Mediastinal, Mesenteric, Pancreaticoduodenal, Renal, Lumbar, Inguinal, Sciatic, Popliteal & Caudal lymph nodes.
  - **Translucent Adult Heart** with **8 smooth Chambers & all 4 Heart Valves** (`Aortic`, `Mitral`, `Pulmonary`, `Tricuspid`) + full arterial/venous tree & Circle of Willis.
  - **Individual Left & Right Microscopic Kidneys** (29 Left + 29 Right nephron/tubule/glomerulus structures inside translucent kidney capsules).
  - **Individual Left & Right Forelimb (116) & Hindlimb (132) muscles and bones** + major trunk musculature (`Pectoralis`, `Trapezius`, `Latissimus Dorsi`, `Erector Spinae`, `Rectus Abdominis`, `Obliques`, `Intercostals`, `Diaphragm`, `Sternocleidomastoid`, `Temporalis`).
  - **1-Click `♂ Male / ♀ Female` Reproductive Switcher**: toggle between Adult Male (`Testes`, `Epididymis`, `Vas Deferens`, `Seminal Vesicles`, `Prostate`, `Bulbourethral Glands`) and Adult Female (`Ovaries`, `Oviducts`, `Bicornuate Uterus`, `Cervix & Vagina`, `5-Pair Mammary Glands`).
  - **Synchronized 3-Plane Clinical Micro-CT Atlas** (`Transverse / Coronal / Sagittal`) with leader-line callouts, CT window presets, cine loop, organ-click jump, and **Anatomy Quiz Mode**.

- **🐭 Smooth Unified Fetal Mouse (`EMA147+`, TS23 E14.5–15.0 — 340 Smooth 3D Parts)**:
  - 100% continuous, gap-free whole-body developmental mouse built by 4-bone Kabsch/Umeyama 3D registration (`RMS = 1.69–2.51 vx`) combining `EMA147` core organs, `EMA108` bilateral forelimbs, `EMA109` bilateral hindlimbs, `EMA103` bilateral kidneys, `EMA146` vessels/airways/cranial nerves, smooth heart valves, and peripheral/lymphatic systems.

- **🔬 5 Dedicated Standalone 3D System Atlas Modules**:
  - **⚡ Nervous System Atlas (`85` parts)** — 25 Brain Regions + 12/12 Cranial Nerves + Spinal Cord + Plexuses
  - **🟢 Lymphatic & Lymph Nodes Atlas (`32` parts)** — Spleen, Thymus, Ducts & All 13 Node Groups
  - **❤️ Cardiovascular & Heart Valves Atlas (`30` parts)** — Heart + 4 Valves + Full Arterial/Venous Tree + Circle of Willis
  - **🦴 Musculoskeletal Atlas (`312` parts)** — Complete Adult Skeleton + Trunk & 4-Limb Muscles
  - **🫁 Visceral & ♂/♀ Reproductive Atlas (`120` parts)** — Airway, GI, Endocrine, 58 Kidney Parts & Sex Switcher

- **🏷️ 360° Live Dynamic & ALL-Parts 3D Labeling + Dissection Studio**:
  - Real-time camera-depth spatial labeling across all 360° angles (`Front`, `Back`, `Side`, `Top`, zoomed-in).
  - **🔪 Open Inside** double-sided cross-section clipping, **🧅 Peel** outer layers, **Explode** view, **Shell** opacity, **`.GLB` export**, and **PNG snapshot**.
  - **🧪 Local + Global Gene & Ontology Integration**: 32,679 local EMAGE gene expression assays + live EMBL-EBI OLS4 EMAPA ontology, Allen Developing Mouse Brain ISH, IMPC phenotyping, and Zenodo search.

---

## 🖼️ Gallery

| Full Nervous System (12/12 Cranial Nerves) | All 13 Mouse Lymph Node Groups (100% Labeled) |
| :---: | :---: |
| ![Full Mouse Nervous System](docs/nervous_system.png) | ![Mouse Lymph Nodes 3D Atlas](docs/lymphatic_nodes.png) |

| ♀ Adult Female Visceral & Bicornuate Uterus | Smooth Unified Fetal Mouse (`EMA147+`, 340 Parts) |
| :---: | :---: |
| ![Adult Female Mouse Visceral Atlas](docs/female_visceral.png) | ![Fetal Smooth Mouse EMA147+](docs/fetal_mouse_ema147.png) |

---

## 🚀 Run Locally (Zero Dependencies!)

Requires only **Python 3.9+** (no `pip install`, no `npm`, no internet needed once cloned):

```bash
git clone https://github.com/dream82/mouse-3d-anatomy-studio.git
cd mouse-3d-anatomy-studio
python3 server.py --port 8765
```

Then open **http://127.0.0.1:8765/** in Chrome, Safari, or Firefox.  
On macOS, you can also double-click `Launch_Mouse_3D_Atlas.command`.

---

## 📚 Scientific Data Attribution & Methodology

This studio integrates open-access scientific reference atlases with custom 3D registration and educational reconstructions:

1. **eMouseAtlas & EMAGE** (University of Edinburgh, *CC BY 4.0*) — 3D OPT/histology embryo & organ reconstructions (`EMA147`, `EMA146`, `EMA108`, `EMA109`, `EMA103`, `EMA102`, `EMA49`, `EMA7`) and 32,679 EMAGE spatial gene expression assays archived on [Edinburgh DataShare (`10283/821`)](https://datashare.ed.ac.uk/handle/10283/821).
2. **USC Digimouse** (University of Southern California Biomedical Imaging Group) — Open-access 28 g adult male laboratory mouse whole-body micro-CT volume & core organ segmentations ([neuroimage.usc.edu/Digimouse](https://neuroimage.usc.edu/neuro/Digimouse)).
3. **Allen Mouse Brain Common Coordinate Framework (CCFv3, P56 C57BL/6J)** — Official adult mouse 3D brain structural parcellation and 100 µm reference volume ([atlas.brain-map.org](https://atlas.brain-map.org/)).
4. **Live Scientific APIs** — EMBL-EBI Ontology Lookup Service (OLS4 / EMAPA), Allen Institute Brain Map API, International Mouse Phenotyping Consortium (IMPC), and Zenodo (CERN).
5. **Anatomical Methodology Note** — Core adult organs, CT slices, adult brain parcellations, fetal whole-body organs, forelimb/hindlimb OPT muscles & bones, and microscopic kidney tubules are derived directly from the empirical open-access imaging datasets above (co-registered via 4-landmark Kabsch/Umeyama similarity alignment). Supplementary adult anatomical structures (tail, ribcage, trunk muscles, 12/12 cranial/peripheral/autonomic nerves, 13 mouse lymph node groups following *Van den Broeck et al., 2006*, upper airway, dentition, and male/female reproductive tracts) are schematic educational 3D models anatomically anchored to the measured Digimouse CT organ coordinates.

---

## 📄 License

- **Software & 3D Studio Code**: MIT License (see `LICENSE`).
- **Bundled Scientific Datasets**: Remain under their original open-access research licenses (Edinburgh DataShare **CC BY 4.0**, USC Digimouse open research license, Allen Institute Terms of Use).
