---
title: Mouse 3D Anatomy & Micro-CT Studio
emoji: 🐭
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: true
license: mit
short_description: 744-part Adult & Fetal 3D Mouse Atlas, 35 CT Landmarks & Micro-CT
---

# Murine Anatomy Atlas — 3D Structural, Micro-CT & Gene Expression Studio

**Live Interactive 3D Web Portal:** **[https://dream82.github.io/mouse-3d-anatomy-studio/](https://dream82.github.io/mouse-3d-anatomy-studio/)**  
*(Runs 100% in your browser — explore all flagship 3D atlases, 744-part Adult Mouse + 35 Interactive MORPHOPHEN CT Landmarks + 160 Latin NAV/Ossification Notes + Live 3-Plane Micro-CT, 340-part Fetal E15 Mouse, 360° Dynamic Labels, ♂/♀ Reproductive Switcher, and 32,679 EMAGE Gene Assays with zero installation.)*

An interactive, **100% offline-capable**, zero-dependency **3D WebGL & Multi-Planar Micro-CT Web Studio** for laboratory mouse (*Mus musculus*) anatomy, developmental stages, histology, and gene expression.

Built with pure **Python 3 (standard library only)** + locally vendored **Three.js / WebGL** + a custom **NIfTI-1 3-plane CT slice engine**.

![Standing Adult Lab Mouse — 573 Smooth 3D Parts + Live 3-Plane CT](docs/adult_mouse_573.png)

---

## ✨ Key Capabilities

- **🐀 Standing Adult Experimental Lab Mouse (`8–12 wk / 28 g` — 744 Smooth 3D Parts + 35 CT Landmarks + Live Micro-CT)**:
  - **MORPHOPHEN Color-Coded Skull & Mandibular Osteology**: individually clickable Neurocranium (`Frontal`, `Parietal`, `Interparietal`, `Occipital`, `Temporal Squamous`, `Tympanic Bulla & Petrous`, `Basisphenoid`, `Presphenoid`, `Ethmoid & Cribriform Plate`, `Pterygoid`) and Splanchnocranium (`Nasal`, `Incisive/Premaxilla`, `Maxilla`, `Zygomatic Arch`, `Lacrimal`, `Palatine`, `Vomer` & complete `Mandibles` with Coronoid, Condylar & Angular processes).
  - **35 Interactive 3D CT Skull & Mandibular Landmarks** (*Kraiger / Ruberte / Spassov et al., 2017*): toggleable gold Cranial (`LM1–LM24`) and coral Mandibular (`M-LM1–M-LM11`) 3D pins with clickable classical & MORPHOPHEN anatomical definitions.
  - **Segmented Axial Skeleton (`C7 · T13 · L6 · S4 · Cd20–30`)**: `C1 Atlas`, `C2 Axis (with Odontoid Dens)`, `C3–C7 Cervical`, `T1–T13 Thoracic`, `L1–L6 Lumbar`, `S1–S4 Sacrum`, Split L/R Pelvis, 13 Rib Pairs, Costal Cartilages, **6-Sternebra Sternum** (`Manubrium`, `Body Sternebrae 2–5`, `Xiphoid Process`), Clavicles, Patellae & Smooth Tail.
  - **Detailed Middle & Internal Ear Labyrinth**: 2.5-turn **Spiral Cochlea**, **Vestibule (Utricle & Saccule)**, **3 Orthogonal Semicircular Canals (ASC, PSC, LSC)**, and articulated **Auditory Ossicles (Malleus, Incus & Stapes)**.
  - **Multi-Layered Rodent Eye & Orbit**: `Cornea`, `Iris & Pupil`, spherical `Crystalline Lens`, `9-Layer OCT Retina & Choroid`, `Sclera`, `Extraocular Muscle Cone`, bilobed `Harderian Gland`, plus `Intraorbital` & `Exorbital Lacrimal Glands`.
  - **Nasal Cavity & 3-Part Pharynx**: `Nasal Septum`, `Dorsal & Ventral Conchae`, `Ethmoidal Labyrinth (Endoturbinates I–IV & Ectoturbinates)`, `Maxillary Sinuses`, `Nasolacrimal Ducts`, `Vomeronasal Organ`, `Nasopharynx`, `Oropharynx` & `Laryngopharynx`.
  - **Head Muscles, 3 Salivary Glands, Cranial Angiography & 14 Lymph Node Groups**: `Buccinator`, `Digastricus`, `Medial/Lateral Pterygoids`, `Mylohyoid`, `Cervicoauricularis`, `Cleidocephalicus`, `Sternohyoid`, `Longus Capitis`, `Rhomboideus`, `Splenius`, `Semispinalis Capitis`; `Mandibular`, `Sublingual` & `Parotid` glands; `Vertebral`, `ICA/ECA`, `Superficial Temporal`, `Lingual` arteries & `External Jugular`, `Maxillary`, `Facial`, `Lingual/Sublingual` veins; plus **Accessory Mandibular Lymph Nodes** alongside all 13 classical mouse lymph node groups (*Van den Broeck et al., 2006*).
  - **ALL 25 Official Allen Institute Adult Brain CCFv3 (P56) regions** + CSF Ventriculography (`Aqueduct of Sylvius`, `Cisterna Magna`, `Fornix`) + **All 12/12 Cranial Nerves (CN I–XII)**, Spinal Cord, DRGs, Sympathetic Trunks & Limb Plexuses.
  - **Translucent Adult Heart** with **8 smooth Chambers & all 4 Heart Valves** (`Aortic`, `Mitral`, `Pulmonary`, `Tricuspid`), **58 Individual Left & Right Microscopic Kidney structures**, **Forelimb (116) & Hindlimb (132)** bones/muscles, **1-Click `♂ Male / ♀ Female` Reproductive Switcher**, and **Synchronized 3-Plane Micro-CT Atlas**.

- **🐭 Smooth Unified Fetal Mouse (`EMA147+`, TS23 E14.5–15.0 — 340 Smooth 3D Parts)**:
  - 100% continuous, gap-free whole-body developmental mouse built by 4-bone Kabsch/Umeyama 3D registration (`RMS = 1.69–2.51 vx`) combining `EMA147` core organs, `EMA108` bilateral forelimbs, `EMA109` bilateral hindlimbs, `EMA103` bilateral kidneys, `EMA146` vessels/airways/cranial nerves, smooth heart valves, and peripheral/lymphatic systems.

- **🔬 5 Dedicated Standalone 3D System Atlas Modules**:
  - **⚡ Nervous System Atlas (`111` parts)** — 25 Brain Regions + CSF Cisterns + 12/12 Cranial Nerves + 5-Layer Eye + Ciliary Body + 2-Turn Spiral Ear Labyrinth + Conus Medullaris (L5) + Saphenous & Brachial Branches
  - **🟢 Lymphatic & Lymph Nodes Atlas (`37` parts)** — Spleen, Thymus, Ducts, Cecal Apex Patch & All 15 Node Groups (incl. Accessory Mandibular & Iliac LNs)
  - **❤️ Cardiovascular & Heart Valves Atlas (`59` parts)** — Heart + 4 Valves + Paired Left/Right Cranial Venae Cavae + Left Azygos Vein + Celiac/Mesenteric/Tail Vessels + Cranial Angiography + Circle of Willis
  - **🦴 Musculoskeletal Atlas (`391` parts + 35 CT Landmarks)** — Color-Coded Skull, Mandible & Hyoid + Segmented Axial Skeleton + Intervertebral Discs + Stifle Menisci/Fabellae + Os Penis/Clitoridis + Head, Trunk & 4-Limb Muscles
  - **🫁 Visceral & ♂/♀ Reproductive Atlas (`152` parts)** — 4 Laryngeal Cartilages, 2 Mouse Parathyroids, Nasal Conchae & Ethmoturbinates, Soft Palate, Eustachian Tubes, Zymbal & 3 Salivary Glands, Coagulating/Ampullary/Preputial/Clitoral Glands, 58 Kidney Parts & Sex Switcher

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
