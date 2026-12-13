import { AnatomyViewer3D } from './viewer3d.js?v=27';
import { NiftiSliceViewer, parseNiftiBuffer } from './nifti_viewer.js?v=27';

// Surface any unexpected runtime error cleanly on screen instead of failing silently
window.addEventListener('error', (ev) => {
  const b = document.getElementById('viewer3dBanner');
  if (b) {
    b.textContent = `UI Notice: ${ev.message || 'Script error'}`;
    b.classList.remove('hidden');
  }
});

const state = {
  catalog: null,
  activeUuid: null,
  manifest: null,
  isAssemblyMode: false,
  mode: '3d', // 'hub' | '3d' | 'split' | 'histology' | 'genes' | 'global'
  sideTab: 'anatomy', // 'anatomy' | 'catalog'
  anatomyFilterCat: 'all',
  anatomyFilterRegion: 'all',
  anatomySearch: '',
  catalogFilterCol: 'all',
  catalogFilterStage: null,
  catalogSearch: '',
  niftiLoadedForUuid: null,
  niftiLoading: false,
  selectedPartId: null,
  autoRotate: false,
  genesLoadedOnce: false,
  zenodoLoadedOnce: false,
};

const SUPER_MOUSE_UUID = '00000000-0000-4000-8000-000000000147';
const DIGIMOUSE_UUID = '00000000-0000-4000-8000-000000000001';
const ALLEN_BRAIN_UUID = '00000000-0000-4000-8000-000000000002';
const NERVOUS_ATLAS_UUID = '00000000-0000-4000-8000-000000000003';
const LYMPH_ATLAS_UUID = '00000000-0000-4000-8000-000000000004';
const CARDIO_ATLAS_UUID = '00000000-0000-4000-8000-000000000005';
const MUSCULO_ATLAS_UUID = '00000000-0000-4000-8000-000000000006';
const VISCERAL_ATLAS_UUID = '00000000-0000-4000-8000-000000000007';

// Curated key mouse UUIDs (matched dynamically from catalog when possible)
const KEY_EMA_IDS = {
  wholeLate: 'EMA147',
  wholeNimr1: 'EMA106',
  wholeNimr2: 'EMA107',
  wholeMid: 'EMA49',
  wholeEarly: 'EMA7',
  forelimb: 'EMA108',
  hindlimb: 'EMA109',
};

const CATEGORY_LABELS = {
  all: 'All',
  skeletal: 'Skeletal',
  muscular: 'Muscular',
  nervous: 'Nervous',
  cardiovascular: 'Cardiovascular',
  lymphatic: 'Lymphatic',
  visceral: 'Visceral',
  embryonic: 'Embryonic',
  other: 'Other',
  outer_shell: 'Shell',
};

const CATEGORY_ORDER = [
  'skeletal',
  'muscular',
  'nervous',
  'cardiovascular',
  'lymphatic',
  'visceral',
  'embryonic',
  'other',
  'outer_shell',
];

// DOM Elements
const el = {
  activeModelSubtitle: document.getElementById('activeModelSubtitle'),
  btnFullMouseNow: document.getElementById('btnFullMouseNow'),
  btnAdultMouseNow: document.getElementById('btnAdultMouseNow'),
  btnOpenDataShare: document.getElementById('btnOpenDataShare'),
  btnRefreshCatalog: document.getElementById('btnRefreshCatalog'),
  btnOpenImport: document.getElementById('btnOpenImport'),
  regionFilterLabel: document.getElementById('regionFilterLabel'),
  anatomyCountBadge: document.getElementById('anatomyCountBadge'),
  catalogCountBadge: document.getElementById('catalogCountBadge'),
  panelAnatomy: document.getElementById('panelAnatomy'),
  panelCatalog: document.getElementById('panelCatalog'),
  anatomySearch: document.getElementById('anatomySearch'),
  anatomyList: document.getElementById('anatomyList'),
  catalogSearch: document.getElementById('catalogSearch'),
  catalogList: document.getElementById('catalogList'),
  stagePills: document.getElementById('stagePills'),
  stageFilterLabel: document.getElementById('stageFilterLabel'),
  stageArea: document.getElementById('stageArea'),
  hubContainer: document.getElementById('hubContainer'),
  histologyContainer: document.getElementById('histologyContainer'),
  threeContainer: document.getElementById('threeContainer'),
  hoverTooltip: document.getElementById('hoverTooltip'),
  selectedCard: document.getElementById('selectedCard'),
  selSwatch: document.getElementById('selSwatch'),
  selName: document.getElementById('selName'),
  selMeta: document.getElementById('selMeta'),
  selClose: document.getElementById('selClose'),
  selDissectBtn: document.getElementById('selDissectBtn'),
  selSoloBtn: document.getElementById('selSoloBtn'),
  selHideBtn: document.getElementById('selHideBtn'),
  selFocusBtn: document.getElementById('selFocusBtn'),
  selOpacity: document.getElementById('selOpacity'),
  selOpacityVal: document.getElementById('selOpacityVal'),
  selGlobalInfo: document.getElementById('selGlobalInfo'),
  shellOpacitySlider: document.getElementById('shellOpacitySlider'),
  explodeSlider: document.getElementById('explodeSlider'),
  clipAxisSelect: document.getElementById('clipAxisSelect'),
  clipSlider: document.getElementById('clipSlider'),
  btnDissectOpen: document.getElementById('btnDissectOpen'),
  btnClipFlip: document.getElementById('btnClipFlip'),
  btnPeelLayer: document.getElementById('btnPeelLayer'),
  shadingSelect: document.getElementById('shadingSelect'),
  btnAutoRotate: document.getElementById('btnAutoRotate'),
  btnToggle3DLabels: document.getElementById('btnToggle3DLabels'),
  btnSexToggle: document.getElementById('btnSexToggle'),
  btnExportGLB: document.getElementById('btnExportGLB'),
  btnSnapshot: document.getElementById('btnSnapshot'),
  viewer3dBanner: document.getElementById('viewer3dBanner'),
  btnShowAll: document.getElementById('btnShowAll'),
  btnHideAll: document.getElementById('btnHideAll'),
  btnResetSolo: document.getElementById('btnResetSolo'),
  // NIfTI & Clinical CT Atlas
  niftiDimsBadge: document.getElementById('niftiDimsBadge'),
  btnLoadNiftiNow: document.getElementById('btnLoadNiftiNow'),
  btnOverlayLoadNifti: document.getElementById('btnOverlayLoadNifti'),
  niftiEmptyOverlay: document.getElementById('niftiEmptyOverlay'),
  niftiOverlayTitle: document.getElementById('niftiOverlayTitle'),
  niftiOverlayMsg: document.getElementById('niftiOverlayMsg'),
  ctWindowSelect: document.getElementById('ctWindowSelect'),
  btnCinePlay: document.getElementById('btnCinePlay'),
  btnQuizMode: document.getElementById('btnQuizMode'),
  chkSliceLabels: document.getElementById('chkSliceLabels'),
  chkAnatomyOverlay: document.getElementById('chkAnatomyOverlay'),
  overlayOpacitySlider: document.getElementById('overlayOpacitySlider'),
  niftiBrightness: document.getElementById('niftiBrightness'),
  niftiContrast: document.getElementById('niftiContrast'),
  sliceReadout: document.getElementById('sliceReadout'),
  sliceGrid: document.getElementById('sliceGrid'),
  quizBar: document.getElementById('quizBar'),
  quizScoreBadge: document.getElementById('quizScoreBadge'),
  quizChoices: document.getElementById('quizChoices'),
  quizFeedback: document.getElementById('quizFeedback'),
  btnQuizNext: document.getElementById('btnQuizNext'),
  btnQuizClose: document.getElementById('btnQuizClose'),
  canvasAxial: document.getElementById('canvasAxial'),
  canvasCoronal: document.getElementById('canvasCoronal'),
  canvasSagittal: document.getElementById('canvasSagittal'),
  sliderAxial: document.getElementById('sliderAxial'),
  sliderCoronal: document.getElementById('sliderCoronal'),
  sliderSagittal: document.getElementById('sliderSagittal'),
  axialIdx: document.getElementById('axialIdx'),
  coronalIdx: document.getElementById('coronalIdx'),
  sagittalIdx: document.getElementById('sagittalIdx'),
  // Genes & Global
  geneSearchInput: document.getElementById('geneSearchInput'),
  btnSearchGene: document.getElementById('btnSearchGene'),
  anatomyGeneInput: document.getElementById('anatomyGeneInput'),
  btnSearchAnatomyGenes: document.getElementById('btnSearchAnatomyGenes'),
  geneResultsArea: document.getElementById('geneResultsArea'),
  zenodoSearchInput: document.getElementById('zenodoSearchInput'),
  btnSearchZenodo: document.getElementById('btnSearchZenodo'),
  zenodoResultsArea: document.getElementById('zenodoResultsArea'),
  infoContainer: document.getElementById('infoContainer'),
  // Loading overlay
  loadingOverlay: document.getElementById('loadingOverlay'),
  loadingTitle: document.getElementById('loadingTitle'),
  loadingMsg: document.getElementById('loadingMsg'),
  loadingBar: document.getElementById('loadingBar'),
  loadingPct: document.getElementById('loadingPct'),
  // Import modal
  importModal: document.getElementById('importModal'),
  importBackdrop: document.getElementById('importBackdrop'),
  importClose: document.getElementById('importClose'),
  importCancel: document.getElementById('importCancel'),
  importSubmit: document.getElementById('importSubmit'),
  importUrlInput: document.getElementById('importUrlInput'),
  importIncludeNifti: document.getElementById('importIncludeNifti'),
  importError: document.getElementById('importError'),
};

// Instantiate Viewers (safe WebGL guard so CT Atlas/Catalog still load if WebGL resets)
let viewer3d;
try {
  viewer3d = new AnatomyViewer3D(el.threeContainer, {
    onHover(meta, x, y) {
      if (!meta) {
        el.hoverTooltip.classList.add('hidden');
        return;
      }
      el.hoverTooltip.innerHTML = `
        <div style="display:flex;align-items:center;gap:6px;">
          <span class="swatch" style="background:${meta.hex}"></span>
          <strong>${escapeHtml(meta.name)}</strong>
        </div>
        <div class="tt-id">${escapeHtml(meta.emapaId || 'Domain #' + meta.index)} • ${escapeHtml(meta.category)}</div>
      `;
      el.hoverTooltip.style.left = `${Math.min(x + 14, el.threeContainer.clientWidth - 240)}px`;
      el.hoverTooltip.style.top = `${Math.max(8, y - 42)}px`;
      el.hoverTooltip.classList.remove('hidden');
    },
    onSelect(meta, entry) {
      updateSelectedCard(meta, entry);
    },
  });
} catch (webglErr) {
  console.error('WebGL init warning:', webglErr);
  el.threeContainer.innerHTML = `<div class="empty-state" style="padding-top:120px;">WebGL 3D context could not start (close extra 3D tabs and reload).<br/>You can still use <strong>Full CT Atlas</strong>, <strong>Histology</strong>, and <strong>Genes</strong>!</div>`;
  const noop = () => ({ loaded: 0, points: 0 });
  viewer3d = {
    partMap: new Map(), partList: [], soloId: null, clipAxis: 'none', shellOpacity: 0.22,
    resize: noop, clearModel: noop, loadManifestMeshes: async () => ({ loaded: 0 }),
    loadMultiModelAssembly: async () => ({ loaded: 0 }), loadVolumePointCloud: noop,
    selectPart: noop, selectByDomainIndex: () => null, setPartVisible: noop, setPartOpacity: noop,
    setShellOpacity: noop, setSolo: noop, setAllVisible: noop, filterByCategory: noop,
    setExplode: noop, setClipping: noop, flipClipping: noop, dissectOpen: () => ({ axis: 'none', normVal: 0 }),
    peelOuterLayer: () => null, restorePeeledLayers: noop, applyShadingMode: noop,
    hasSexParts: () => false, setSexMode: () => 'male', setShow3DLabels: noop, setLabelMode: () => 'off', labelMode: 'off',
    focusPart: noop, setCameraPreset: noop, setAutoRotate: noop, exportGLB: async () => {}, capturePNG: () => '',
  };
}

const sliceViewer = new NiftiSliceViewer(
  {
    canvasAxial: el.canvasAxial,
    canvasCoronal: el.canvasCoronal,
    canvasSagittal: el.canvasSagittal,
    sliderAxial: el.sliderAxial,
    sliderCoronal: el.sliderCoronal,
    sliderSagittal: el.sliderSagittal,
    axialIdx: el.axialIdx,
    coronalIdx: el.coronalIdx,
    sagittalIdx: el.sagittalIdx,
    dimsBadge: el.niftiDimsBadge,
    readout: el.sliceReadout,
  },
  {
    onDomainClick(domainIndex) {
      const matched = viewer3d.selectByDomainIndex(domainIndex, true);
      if (matched) sliceViewer.setHighlightDomain(domainIndex);
    },
  }
);

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  let idx = 0;
  let val = bytes;
  while (val >= 1024 && idx < units.length - 1) {
    val /= 1024;
    idx++;
  }
  return `${val.toFixed(val >= 100 || idx === 0 ? 0 : 1)} ${units[idx]}`;
}

function showLoading(title, msg, pct) {
  el.loadingOverlay.classList.remove('hidden');
  el.loadingTitle.textContent = title;
  el.loadingMsg.textContent = msg;
  const clamped = Math.max(0, Math.min(100, Math.round(pct || 0)));
  el.loadingBar.style.width = `${clamped}%`;
  el.loadingPct.textContent = `${clamped}%`;
}

function hideLoading() {
  el.loadingOverlay.classList.add('hidden');
}

function showBanner(msg) {
  if (!msg) {
    el.viewer3dBanner.classList.add('hidden');
    return;
  }
  el.viewer3dBanner.textContent = msg;
  el.viewer3dBanner.classList.remove('hidden');
}

function findItemByEma(emaId) {
  const items = state.catalog?.items || [];
  return items.find((i) => (i.emaId || '').toUpperCase() === emaId.toUpperCase() && i.category === '3D Models');
}

// =========================================================================
// Mode & Sidebar Switching
// =========================================================================
function setMode(mode) {
  state.mode = mode;
  document.querySelectorAll('.mode-tab').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.mode === mode);
  });
  el.stageArea.className = `stage mode-${mode}`;
  requestAnimationFrame(() => viewer3d.resize());

  if (mode === 'hub') {
    renderWholeMouseHub();
  } else if (mode === 'histology') {
    renderHistologyPane();
  } else if (mode === 'genes' && !state.genesLoadedOnce) {
    state.genesLoadedOnce = true;
    runGlobalGeneSearch(el.geneSearchInput.value || 'Shh');
  } else if (mode === 'global' && !state.zenodoLoadedOnce) {
    state.zenodoLoadedOnce = true;
    runZenodoSearch(el.zenodoSearchInput.value || 'mouse embryo 3D');
  }

  if ((mode === 'split' || mode === 'slices') && state.manifest && !state.isAssemblyMode && state.niftiLoadedForUuid !== state.activeUuid) {
    if (state.manifest.nifti?.reference && !state.niftiLoading) {
      loadNiftiForCurrentModel(false);
    }
  }
  if (mode === 'split' || mode === 'slices') {
    requestAnimationFrame(() => sliceViewer.renderAll());
  }
}

function setSideTab(tab) {
  state.sideTab = tab;
  document.querySelectorAll('.sidebar-tab').forEach((b) => {
    b.classList.toggle('active', b.dataset.side === tab);
  });
  el.panelAnatomy.classList.toggle('active', tab === 'anatomy');
  el.panelCatalog.classList.toggle('active', tab === 'catalog');
}

// =========================================================================
// Catalog Management
// =========================================================================
async function fetchCatalog() {
  const resp = await fetch('/api/catalog');
  state.catalog = await resp.json();
  el.catalogCountBadge.textContent = String(state.catalog.totalItems || 0);
  renderStagePills();
  renderCatalogList();
  if (state.mode === 'hub') renderWholeMouseHub();
  if (state.mode === 'histology') renderHistologyPane();
  return state.catalog;
}

function renderStagePills() {
  const items = state.catalog?.items || [];
  const stages = Array.from(
    new Set(items.map((it) => it.theilerNum).filter((n) => n !== null && n !== undefined))
  ).sort((a, b) => a - b);

  let html = `<button class="stage-pill ${state.catalogFilterStage === null ? 'active' : ''}" data-stage="all">All</button>`;
  for (const s of stages) {
    const label = `TS${String(s).padStart(2, '0')}`;
    const active = state.catalogFilterStage === s ? 'active' : '';
    html += `<button class="stage-pill ${active}" data-stage="${s}">${label}</button>`;
  }
  el.stagePills.innerHTML = html;

  el.stagePills.querySelectorAll('.stage-pill').forEach((btn) => {
    btn.addEventListener('click', () => {
      const val = btn.dataset.stage;
      state.catalogFilterStage = val === 'all' ? null : parseInt(val, 10);
      el.stageFilterLabel.textContent = state.catalogFilterStage === null
        ? 'All Stages'
        : `TS${String(state.catalogFilterStage).padStart(2, '0')}`;
      renderStagePills();
      renderCatalogList();
    });
  });
}

function renderCatalogList() {
  const items = state.catalog?.items || [];
  const q = state.catalogSearch.trim().toLowerCase();

  const filtered = items.filter((it) => {
    if (state.catalogFilterCol === 'cached' && !it.cached) return false;
    if (
      state.catalogFilterCol !== 'all' &&
      state.catalogFilterCol !== 'cached' &&
      it.collectionKey !== state.catalogFilterCol
    ) {
      return false;
    }
    if (state.catalogFilterStage !== null && it.theilerNum !== state.catalogFilterStage) {
      return false;
    }
    if (q) {
      const hay = `${it.title} ${it.emaId} ${it.theilerStage} ${it.age} ${it.specimenType} ${it.collectionLabel} ${(it.subjects || []).join(' ')}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (filtered.length === 0) {
    el.catalogList.innerHTML = `<div class="empty-state">No matching datasets found.<br/>Try clearing filters or click <strong>+ Load URL</strong>.</div>`;
    return;
  }

  const displayList = filtered.slice(0, 120);
  const moreNotice = filtered.length > 120
    ? `<div style="text-align:center;padding:8px;font-size:11px;color:var(--text-2);">Showing 120 of ${filtered.length.toLocaleString()} items — use search or chips to filter.</div>`
    : '';

  el.catalogList.innerHTML = displayList
    .map((it) => {
      const isActive = !state.isAssemblyMode && it.uuid === state.activeUuid;
      const tags = [];
      if (it.featured) tags.push(`<span class="tag tag-featured">★ Link</span>`);
      if (it.cached) tags.push(`<span class="tag tag-ready">● Cached</span>`);
      if (it.theilerStage) tags.push(`<span class="tag tag-stage">${escapeHtml(it.theilerStage)}</span>`);
      if (it.age) tags.push(`<span class="tag">${escapeHtml(it.age)}</span>`);
      if (it.emaId) tags.push(`<span class="tag">${escapeHtml(it.emaId)}</span>`);
      tags.push(`<span class="tag">${escapeHtml(it.category === 'Gene Expression' ? '3D Gene OPT' : it.specimenType)}</span>`);

      return `
        <div class="catalog-card ${isActive ? 'active-model' : ''}" data-uuid="${escapeHtml(it.uuid)}">
          <div class="card-thumb">
            <img src="/api/thumb/${escapeHtml(it.uuid)}" alt="" loading="lazy" onerror="this.remove()" />
            <span>${escapeHtml(it.theilerStage || '3D')}</span>
          </div>
          <div class="card-body">
            <div class="card-title">${escapeHtml(it.title)}</div>
            <div class="card-tags">${tags.join('')}</div>
          </div>
        </div>
      `;
    })
    .join('') + moreNotice;

  el.catalogList.querySelectorAll('.catalog-card').forEach((card) => {
    card.addEventListener('click', () => {
      openModel(card.dataset.uuid);
    });
  });
}

// =========================================================================
// Whole Mouse Hub & 3D Full-Mouse Assembly
// =========================================================================
function renderWholeMouseHub() {
  const items = state.catalog?.items || [];
  const models3d = items.filter((i) => i.category === '3D Models');
  const histItems = items.filter((i) => i.category === 'Histology');
  const wntItems = items.filter((i) => i.category === 'Gene Expression');
  const cachedCount = items.filter((i) => i.cached).length;

  const pick = (ema) => findItemByEma(ema);
  const superMouse = items.find((i) => i.uuid === SUPER_MOUSE_UUID) || pick('FULL-MOUSE');
  const digimouse = items.find((i) => i.uuid === DIGIMOUSE_UUID) || pick('DIGIMOUSE');
  const allenBrain = items.find((i) => i.uuid === ALLEN_BRAIN_UUID) || pick('ADULT-BRAIN');
  const nervousAtlas = items.find((i) => i.uuid === NERVOUS_ATLAS_UUID) || pick('NERVOUS-ATLAS');
  const lymphAtlas = items.find((i) => i.uuid === LYMPH_ATLAS_UUID) || pick('LYMPH-ATLAS');
  const cardioAtlas = items.find((i) => i.uuid === CARDIO_ATLAS_UUID) || pick('CARDIO-ATLAS');
  const musculoAtlas = items.find((i) => i.uuid === MUSCULO_ATLAS_UUID) || pick('MUSCULO-ATLAS');
  const visceralAtlas = items.find((i) => i.uuid === VISCERAL_ATLAS_UUID) || pick('VISCERAL-ATLAS');
  const kidney3d = pick('EMA103') || models3d.find((i) => i.title.toLowerCase().includes('kidney'));

  const devStages = [
    { item: pick('EMA7'), step: 'Stage 1', title: 'Early Embryo', sub: 'E5.0 • TS7', icon: '🧫' },
    { item: pick('EMA49'), step: 'Stage 2', title: 'Mid Embryo', sub: 'E10.5 • 37 Parts', icon: '🧬' },
    { item: pick('EMA146'), step: 'Stage 3', title: 'Mid-Late Mouse', sub: 'E13.0 • 98 Parts', icon: '🔬' },
    { item: superMouse, step: 'Stage 4 ★', title: 'Full Smooth Mouse (EMA147+)', sub: 'E15 • 340 Smooth Parts', icon: '🐭', highlight: true },
    { item: digimouse, step: 'Adult Lab ★', title: 'Adult Lab Mouse (8–12 wk)', sub: '573 Parts + Live CT', icon: '🐀', highlight: true, openSplit: true },
    { item: nervousAtlas, step: 'System ★', title: 'Nervous (12/12 CN)', sub: '85 Brain & Nerve Parts', icon: '⚡' },
    { item: lymphAtlas, step: 'System ★', title: 'Lymphatic & Nodes', sub: '32 Nodes & Ducts', icon: '🟢' },
    { item: cardioAtlas, step: 'System ★', title: 'Cardiovascular', sub: '30 Heart & Vessels', icon: '❤️' },
    { item: musculoAtlas, step: 'System ★', title: 'Skeleton & Muscles', sub: '312 Bones & Muscles', icon: '🦴' },
    { item: visceralAtlas, step: 'System ★', title: 'Organs & ♂/♀ Sex', sub: '120 Visceral Parts', icon: '🫁' },
  ].filter((s) => s.item);

  const featuredCards = [
    { item: digimouse, badge: '★ Complete Standing Adult Lab Mouse (8–12 wk, 28 g • 573 Smooth Parts + CT)', desc: 'Standing REAL adult lab mouse whole-body CT + 573 individually clickable smooth 3D parts with 1-click ♂ Male / ♀ Female toggle & 🏷️ 3D Labels: ALL 12/12 Cranial Nerves + 25 Allen Brain regions + Cord + Autonomic/Plexuses, All 13 Mouse Lymph Node Groups + Ducts, Heart + 4 Valves + Circle of Willis + Systemic Vessels, Complete Skeleton + 13 Rib Pairs + Tail + Ears + Whiskers + Trunk & 4 Limb Muscles, 58 Individual Kidney Parts, GI/Airway/Dentition & Full Male + Female Reproductive Systems!', openSplit: true },
    { item: superMouse, badge: '★ Complete Smooth Fetal Mouse (EMA147+ • E15 • 340 Smooth Parts)', desc: '100% smooth, gap-free unified mouse body built on EMA147: 77 core organs + 43 blood vessels, airways & glands + Full Nervous System (12/12 Cranial Nerves) + All 13 Lymph Node Groups + 54 Forelimb & 64 Hindlimb muscles/bones + 29 kidney tubules + 8 Heart Chambers & all 4 Valves!' },
    { item: nervousAtlas, badge: '★ Full Mouse Nervous System 3D Atlas (85 Smooth Parts)', desc: 'Dedicated Adult Nervous System: ALL 25 Allen P56 Brain regions, Pineal, Pituitary, Spinal Cord, ALL 12/12 Cranial Nerves (CN I–XII), Eyes, Inner Ears, Vomeronasal Organ, DRG Chains, Sympathetic Trunks, Celiac Plexus, Phrenic, Intercostal, Brachial & Lumbosacral Plexuses, Limb & Tail Nerves!' },
    { item: lymphAtlas, badge: '★ Full Mouse Lymphatic & Lymph Nodes 3D Atlas (32 Smooth Parts)', desc: 'Dedicated Adult Lymphatic & Immune Atlas: Spleen, Thymus, Peyer\'s Patches, Thoracic Duct, Cisterna Chyli, Right Lymphatic Duct & ALL 13 classical mouse lymph node groups!' },
    { item: cardioAtlas, badge: '★ Full Mouse Cardiovascular & Heart Valves 3D Atlas (30 Smooth Parts)', desc: 'Dedicated Adult Cardiovascular Atlas: Translucent Heart with ALL 8 Chambers & 4 Valves (Aortic, Mitral, Pulmonary, Tricuspid), Aorta, Vena Cava, Pulmonary, Carotid, Subclavian, Jugular, Renal, Iliac, Hepatic Portal Vein, Circle of Willis & Dural Venous Sinuses!' },
    { item: musculoAtlas, badge: '★ Full Adult Mouse Skeleton & Muscles 3D Atlas (312 Smooth Parts)', desc: 'Dedicated Adult Musculoskeletal Atlas: Split Skull, Spine, Pelvis, 13 Rib Pairs, Sternum, Clavicles, Patellae, Rodent Incisors/Molars, Tail, Major Trunk Muscles (Pectoralis, Trapezius, Latissimus, Erector Spinae, Rectus Abdominis, Obliques, Intercostals, Diaphragm) + Individual Left & Right Forelimbs & Hindlimbs!' },
    { item: visceralAtlas, badge: '★ Full Adult Visceral, Organ & ♂/♀ Reproductive 3D Atlas (120 Smooth Parts)', desc: 'Dedicated Internal Organs Atlas with 1-click ♂ Male / ♀ Female toggle: Nasal/Larynx/Trachea/Bronchial Trees/Lungs, Esophagus/Stomach/Liver/Gallbladder/Bile Duct/Intestines/Cecum/Colon/Pancreas, Thyroid/Parathyroids/Adrenals/Harderian/Lacrimal Glands, 58 Individual Kidney Tubules + Full Male & Female Reproductive Systems!' },
    { item: allenBrain, badge: '★ Adult Mouse Brain 3D Atlas (Allen P56, 26 Parts)', desc: 'Official Allen Institute Adult C57BL/6J Mouse Brain (CCFv3): 26 high-res 3D regions (Hippocampus, Cerebellum, Isocortex, Thalamus, Hypothalamus, Striatum, Amygdala, Ventricles, Substantia Nigra, VTA, Visual/Motor/Sensory Cortex) + 100µm 3D brain volume!', openSplit: true },
    { item: pick('EMA147'), badge: 'Smooth Whole Mouse Core (TS23 — 77 Organs)', desc: 'Original 100% smooth continuous 3D whole mouse (E15.0) with Heart, Lungs, Liver, Stomach, Kidney, Brain, Eyes, Skeleton & Muscles.' },
    { item: pick('EMA146'), badge: 'Smooth Mid-Late Mouse (TS21 — 98 Organs)', desc: '100% smooth continuous 3D whole mouse embryo (E13.0) with 98 internal organs, vessels, ribs & vertebrae.' },
    { item: pick('EMA108'), badge: 'Forelimb Close-Up (59 Smooth Parts)', desc: 'High-detail E14.5 forelimb with every carpal bone, radius, ulna, humerus, scapula & 39 muscles.' },
    { item: pick('EMA109'), badge: 'Hindlimb Close-Up (69 Smooth Parts)', desc: 'High-detail E14.5 hindlimb with calcaneus, talus, femur, patella, gluteus, gastrocnemius & 49 muscles.' },
    { item: kidney3d, badge: '3D Kidney Detail (29 Smooth Parts)', desc: 'Standalone microscopic 3D mouse kidney (EMA103 TS25) with glomeruli, tubules, collecting ducts & Bowman\'s capsules.' },
    { item: pick('EMA49'), badge: 'Mid Embryo (TS17 — 37 Parts)', desc: 'Organogenesis stage (E10.5) showing developing brain vesicles, dorsal aorta, heart, gut & mesonephros.' },
    { item: pick('EMA7'), badge: 'Early Embryo (TS7 — E5.0)', desc: 'Implantation stage showing epiblast, primitive endoderm & trophectoderm.' },
  ].filter((c) => c.item);

  el.hubContainer.innerHTML = `
    <div class="hub-hero">
      <h2>Unified Whole-Mouse 3D Atlas &amp; Global Data Hub</h2>
      <p>
        All archived <strong>eMouseAtlas</strong> resources in one workspace: <strong>${models3d.length} 3D embryo &amp; organ models</strong>,
        <strong>${histItems.length} Kaufman eHistology &amp; section collections</strong>, <strong>${wntItems.length} 3D Wnt OPT gene datasets</strong>,
        <strong>~32,600 EMAGE gene assays</strong>, plus live connections to <strong>EMBL-EBI</strong>, <strong>Allen Brain Atlas</strong>, <strong>IMPC</strong>, and <strong>Zenodo</strong>.
        Currently <strong>${cachedCount}</strong> models cached locally for instant offline 3D loading.
      </p>
      <div class="hero-actions">
        <button id="btnOpenAdultCT" class="btn btn-accent">🐀 Standing Adult Lab Mouse (8–12 wk • 573 Parts + Live CT)</button>
        <button id="btnOpenSuperMouse" class="btn btn-accent">🐭 Full Smooth Fetal Mouse (EMA147+ • E15 • 340 Parts)</button>
        <button id="btnOpenNervousAtlas" class="btn btn-ghost">⚡ Nervous (85)</button>
        <button id="btnOpenLymphAtlas" class="btn btn-ghost">🟢 Lymphatic (32)</button>
        <button id="btnOpenCardioAtlas" class="btn btn-ghost">❤️ Cardio (30)</button>
        <button id="btnOpenMusculoAtlas" class="btn btn-ghost">🦴 Skeleton &amp; Muscles (312)</button>
        <button id="btnOpenVisceralAtlas" class="btn btn-ghost">🫁 Organs &amp; ♂/♀ (120)</button>
        <button id="btnHubOpenGenes" class="btn btn-ghost">🧪 32,679 Mouse Genes + Allen Brain + IMPC</button>
        <button id="btnHubOpenHistology" class="btn btn-ghost">🔬 Kaufman eHistology</button>
      </div>
      <div id="batchProgressBox" class="batch-bar hidden" style="margin-top:12px;"></div>
    </div>

    <div>
      <div class="hub-section-title">
        <span>Mouse Developmental Progression — Early Embryo → Full Smooth Mouse → Adult CT &amp; Brain</span>
        <span style="color:var(--text-2);font-weight:400;text-transform:none;">Click any stage to open in 3D</span>
      </div>
      <div class="dev-timeline">
        ${devStages
          .map(
            (s) => `
          <div class="dev-stage-card ${s.highlight ? 'highlight' : ''}" data-open-uuid="${escapeHtml(s.item.uuid)}" ${s.openSplit ? 'data-open-split="1"' : ''}>
            <div class="dev-stage-step">${escapeHtml(s.step)}</div>
            <div class="dev-stage-icon">${s.icon}</div>
            <div class="dev-stage-title">${escapeHtml(s.title)}</div>
            <div class="dev-stage-sub">${escapeHtml(s.sub)}</div>
          </div>`
          )
          .join('')}
      </div>
    </div>

    <div>
      <div class="hub-section-title">
        <span>Mouse Body Regions &amp; Organ Close-Ups</span>
        <span style="color:var(--text-2);font-weight:400;text-transform:none;">Click any card to open centered in 3D</span>
      </div>
      <div class="hub-grid">
        ${featuredCards
          .map(
            ({ item, badge, desc, openSplit }) => `
          <div class="hub-card" data-open-uuid="${escapeHtml(item.uuid)}" ${openSplit ? 'data-open-split="1"' : ''}>
            <div class="hub-card-top">
              <div class="hub-card-thumb">
                <img src="/api/thumb/${escapeHtml(item.uuid)}" alt="" onerror="this.remove()" />
                ${item.uuid === SUPER_MOUSE_UUID ? '<span>🐭</span>' : (item.uuid === DIGIMOUSE_UUID ? '<span>🐀</span>' : (item.uuid === NERVOUS_ATLAS_UUID ? '<span>⚡</span>' : (item.uuid === LYMPH_ATLAS_UUID ? '<span>🟢</span>' : (item.uuid === CARDIO_ATLAS_UUID ? '<span>❤️</span>' : (item.uuid === MUSCULO_ATLAS_UUID ? '<span>🦴</span>' : (item.uuid === VISCERAL_ATLAS_UUID ? '<span>🫁</span>' : (item.uuid === ALLEN_BRAIN_UUID ? '<span>🧠</span>' : '')))))))}
              </div>
              <div>
                <h4>${escapeHtml(item.emaId || item.theilerStage)} — ${escapeHtml(badge)}</h4>
                <div class="card-tags" style="margin-top:4px;">
                  ${item.cached ? `<span class="tag tag-ready">● Ready</span>` : `<span class="tag">Click to Download</span>`}
                  ${item.theilerStage ? `<span class="tag tag-stage">${escapeHtml(item.theilerStage)}</span>` : ''}
                  ${item.age ? `<span class="tag">${escapeHtml(item.age)}</span>` : ''}
                </div>
              </div>
            </div>
            <p>${escapeHtml(desc)}</p>
          </div>`
          )
          .join('')}
      </div>
    </div>

    ${wntItems.length ? `
    <div>
      <div class="hub-section-title">
        <span>EMAGE 3D OPT Gene Expression — Wnt Signalling Pathway (${wntItems.length} Datasets)</span>
      </div>
      <div class="hub-grid">
        ${wntItems
          .slice(0, 8)
          .map(
            (it) => `
          <div class="hub-card" data-open-uuid="${escapeHtml(it.uuid)}">
            <div class="hub-card-top">
              <div class="hub-card-thumb">🧪</div>
              <div>
                <h4>${escapeHtml(it.title)}</h4>
                <div class="card-tags" style="margin-top:4px;">
                  ${it.cached ? `<span class="tag tag-ready">● Cached</span>` : `<span class="tag">3D Gene OPT</span>`}
                </div>
              </div>
            </div>
          </div>`
          )
          .join('')}
      </div>
    </div>` : ''}
  `;

  el.hubContainer.querySelectorAll('[data-open-uuid]').forEach((card) => {
    card.addEventListener('click', () => {
      if (card.dataset.openSplit === '1') setMode('split');
      openModel(card.dataset.openUuid);
    });
  });

  document.getElementById('btnOpenSuperMouse')?.addEventListener('click', () => {
    setMode('3d');
    openModel(SUPER_MOUSE_UUID);
  });
  document.getElementById('btnOpenNervousAtlas')?.addEventListener('click', () => {
    setMode('3d');
    openModel(NERVOUS_ATLAS_UUID);
  });
  document.getElementById('btnOpenLymphAtlas')?.addEventListener('click', () => {
    setMode('3d');
    openModel(LYMPH_ATLAS_UUID);
  });
  document.getElementById('btnOpenCardioAtlas')?.addEventListener('click', () => {
    setMode('3d');
    openModel(CARDIO_ATLAS_UUID);
  });
  document.getElementById('btnOpenMusculoAtlas')?.addEventListener('click', () => {
    setMode('3d');
    openModel(MUSCULO_ATLAS_UUID);
  });
  document.getElementById('btnOpenVisceralAtlas')?.addEventListener('click', () => {
    setMode('3d');
    openModel(VISCERAL_ATLAS_UUID);
  });
  document.getElementById('btnOpenAdultCT')?.addEventListener('click', () => {
    setMode('split');
    openModel(DIGIMOUSE_UUID);
  });
  document.getElementById('btnOpenAdultBrain')?.addEventListener('click', () => {
    setMode('split');
    openModel(ALLEN_BRAIN_UUID);
  });
  document.getElementById('btnHubOpenGenes')?.addEventListener('click', () => setMode('genes'));
  document.getElementById('btnHubOpenHistology')?.addEventListener('click', () => setMode('histology'));
}

async function ensureModelCached(uuid, label) {
  let mResp = await fetch(`/api/models/${uuid}/manifest`);
  if (mResp.ok) return await mResp.json();

  showLoading(`Preparing ${label}...`, 'Downloading 3D surfaces from Edinburgh DataShare...', 5);
  await fetch(`/api/models/${uuid}/load`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ includeNifti: false }),
  });

  while (true) {
    const sResp = await fetch(`/api/models/${uuid}/status`);
    const st = await sResp.json();
    if (st.state === 'ready') break;
    if (st.state === 'error') throw new Error(st.error || st.message);
    showLoading(`Preparing ${label}...`, st.message || 'Downloading...', st.progress || 15);
    await new Promise((r) => setTimeout(r, 600));
  }

  mResp = await fetch(`/api/models/${uuid}/manifest`);
  if (!mResp.ok) throw new Error(`Manifest missing for ${label}`);
  return await mResp.json();
}

async function launchFullMouseAssembly() {
  const whole = findItemByEma('EMA147');
  const fore = findItemByEma('EMA108');
  const hind = findItemByEma('EMA109');
  const kidney = findItemByEma('EMA103');
  if (!whole || !fore || !hind) {
    alert('Could not locate EMA147, EMA108, or EMA109 in catalog. Try clicking Sync first.');
    return;
  }

  try {
    const mWhole = await ensureModelCached(whole.uuid, 'Whole Mouse Embryo (EMA147)');
    const mFore = await ensureModelCached(fore.uuid, 'Forelimb (EMA108)');
    const mHind = await ensureModelCached(hind.uuid, 'Hindlimb (EMA109)');
    const mKidney = kidney ? await ensureModelCached(kidney.uuid, '3D Kidney (EMA103)') : null;

    state.isAssemblyMode = true;
    state.activeUuid = whole.uuid;
    setMode('3d');
    setSideTab('anatomy');

    const specs = [
      { uuid: mWhole.uuid, label: 'Whole Mouse EMA147', meshes: mWhole.meshes, offsetX: -9.0, offsetY: 0, scaleTarget: 8.6 },
      { uuid: mFore.uuid, label: 'Forelimb EMA108 (Zoom)', meshes: mFore.meshes, offsetX: -0.6, offsetY: 0, scaleTarget: 5.0 },
      { uuid: mHind.uuid, label: 'Hindlimb EMA109 (Zoom)', meshes: mHind.meshes, offsetX: 5.4, offsetY: 0, scaleTarget: 5.0 },
    ];
    if (mKidney && mKidney.meshes?.length) {
      specs.push({ uuid: mKidney.uuid, label: 'Kidney EMA103 (Zoom)', meshes: mKidney.meshes, offsetX: 11.4, offsetY: 0, scaleTarget: 4.8 });
    }

    showLoading('Building Side-by-Side Comparison', 'Arranging Whole Mouse | Forelimb | Hindlimb | Kidney side-by-side...', 10);
    const res = await viewer3d.loadMultiModelAssembly(specs, (done, total, name) => {
      showLoading(`Building Side-by-Side Comparison (${done}/${total})`, name, Math.round((done / total) * 100));
    });
    hideLoading();

    // Build virtual combined manifest for Anatomy sidebar
    const combinedMeshes = viewer3d.partList.map((e) => e.meta);
    state.manifest = {
      uuid: whole.uuid,
      item: {
        title: 'Side-by-Side 3D Comparison: Whole Mouse (EMA147) | Forelimb (EMA108) | Hindlimb (EMA109) | Kidney (EMA103)',
        emaId: 'COMPARE-3D',
        theilerStage: 'TS23–TS25',
        age: 'E14.5–E17.0',
        datashareUrl: 'https://datashare.ed.ac.uk/handle/10283/821',
      },
      meshes: combinedMeshes,
      meshCount: combinedMeshes.length,
      domains: [...(mWhole.domains || []), ...(mFore.domains || []), ...(mHind.domains || []), ...(mKidney?.domains || [])],
      nifti: mWhole.nifti,
      availableNifti: mWhole.availableNifti,
      texts: mWhole.texts,
      allBitstreams: mWhole.allBitstreams,
    };

    state.anatomyFilterCat = 'all';
    state.anatomySearch = '';
    el.anatomySearch.value = '';
    el.activeModelSubtitle.textContent = 'Side-by-Side Comparison (Whole Mouse | Forelimb | Hindlimb | Kidney)';
    renderAnatomyCategoryChips();
    renderAnatomyList();
    renderInfoPane(state.manifest);
    showBanner(`Side-by-Side Comparison (${res.loaded} structures): Whole Mouse (left) + Zoomed Forelimb, Hindlimb & 29-Part Kidney`);
  } catch (err) {
    hideLoading();
    alert(`Assembly failed: ${err.message}`);
  }
}

async function startBatchPreload(uuids) {
  const box = document.getElementById('batchProgressBox');
  if (box) {
    box.classList.remove('hidden');
    box.innerHTML = `<strong>Starting batch download for ${uuids.length} key mouse models...</strong>`;
  }
  await fetch('/api/batch-preload', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ uuids }),
  });

  const poll = async () => {
    const r = await fetch('/api/batch-preload/status');
    const st = await r.json();
    const pct = st.total ? Math.round((st.done / st.total) * 100) : 100;
    const b = document.getElementById('batchProgressBox');
    if (b) {
      b.classList.remove('hidden');
      b.innerHTML = `
        <div style="display:flex;justify-content:space-between;">
          <strong>${st.running ? 'Caching Core Mouse 3D Kit...' : 'Core Mouse 3D Kit Ready!'}</strong>
          <span>${st.done} / ${st.total} (${pct}%)</span>
        </div>
        <div style="font-size:11px;color:var(--text-2);">${escapeHtml(st.current || '')}</div>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
      `;
    }
    if (st.running) {
      setTimeout(poll, 1200);
    } else {
      await fetchCatalog();
    }
  };
  poll();
}

// =========================================================================
// Load & Display Single Model
// =========================================================================
async function openModel(uuid) {
  state.isAssemblyMode = false;
  state.activeUuid = uuid;
  state.niftiLoadedForUuid = null;
  state.selectedPartId = null;
  updateSelectedCard(null, null);
  renderCatalogList();

  let mResp = await fetch(`/api/models/${uuid}/manifest`);
  if (mResp.ok) {
    const manifest = await mResp.json();
    await activateManifest(manifest);
    return;
  }

  showLoading('Downloading from Edinburgh DataShare...', 'Fetching 3D surfaces & metadata...', 3);
  await fetch(`/api/models/${uuid}/load`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ includeNifti: false }),
  });

  while (true) {
    const sResp = await fetch(`/api/models/${uuid}/status`);
    const st = await sResp.json();
    if (st.state === 'ready') break;
    if (st.state === 'error') {
      hideLoading();
      alert(`Failed to load model: ${st.error || st.message}`);
      return;
    }
    showLoading('Downloading dataset from Edinburgh DataShare...', st.message || 'Downloading...', st.progress || 10);
    await new Promise((r) => setTimeout(r, 600));
  }

  await fetchCatalog();
  mResp = await fetch(`/api/models/${uuid}/manifest`);
  if (mResp.ok) {
    const manifest = await mResp.json();
    await activateManifest(manifest);
  } else {
    hideLoading();
  }
}

async function activateManifest(manifest) {
  state.manifest = manifest;
  const item = manifest.item || {};
  el.activeModelSubtitle.textContent = item.title || manifest.uuid;
  if (item.datashareUrl && el.btnOpenDataShare) el.btnOpenDataShare.href = item.datashareUrl;

  // Reset controls & anatomy filters for the new model
  state.anatomyFilterCat = 'all';
  state.anatomyFilterRegion = 'all';
  state.anatomySearch = '';
  el.anatomySearch.value = '';
  if (el.regionFilterLabel) el.regionFilterLabel.textContent = 'Full Body';
  document.querySelectorAll('#bodyRegionChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.region === 'all'));
  el.explodeSlider.value = '0';
  el.shellOpacitySlider.value = '0.22';
  el.clipAxisSelect.value = 'none';
  el.clipSlider.disabled = true;
  viewer3d.shellOpacity = 0.22;

  renderAnatomyCategoryChips();
  renderAnatomyList();
  renderInfoPane(manifest);
  sliceViewer.clear();
  updateNiftiEmptyOverlay(manifest);

  if (manifest.meshes && manifest.meshes.length > 0) {
    if (state.mode !== '3d' && state.mode !== 'split') setMode('3d');
    showLoading(
      `Building 3D Model (${item.emaId || item.theilerStage || 'eMouseAtlas'})`,
      `Loading ${manifest.meshes.length} anatomical 3D surfaces...`,
      5
    );
    showBanner(`Loading ${manifest.meshes.length} 3D surfaces...`);
    const res = await viewer3d.loadManifestMeshes(manifest.uuid, manifest.meshes, (done, total, name) => {
      const pct = Math.round((done / total) * 100);
      showLoading(`Building 3D Anatomy (${done}/${total})`, name, pct);
    }, manifest.displayRotation || null);
    if (res?.cancelled) return;
    hideLoading();
    if (el.btnSexToggle) {
      const hasSex = viewer3d.hasSexParts();
      el.btnSexToggle.classList.toggle('hidden', !hasSex);
      if (hasSex) {
        viewer3d.setSexMode('male');
        el.btnSexToggle.textContent = '♂ Male';
        el.btnSexToggle.classList.remove('active');
      }
    }
    renderAnatomyList();
    requestAnimationFrame(() => {
      viewer3d.resize();
      viewer3d.setCameraPreset('iso');
    });
    showBanner(`${res.loaded} 3D anatomical structures • Drag to orbit • Click any part for EMBL-EBI ontology & EMAGE genes`);
    setTimeout(() => showBanner(''), 6000);
  } else if (manifest.nifti?.reference) {
    if (state.mode !== '3d' && state.mode !== 'split') setMode('3d');
    showBanner('No STL surfaces in this dataset — building 3D volumetric reconstruction from NIfTI...');
    await loadNiftiForCurrentModel(true);
  } else if ((manifest.availableNifti || []).length > 0) {
    viewer3d.clearModel();
    hideLoading();
    const totalNifti = manifest.availableNifti.reduce((s, f) => s + (f.sizeBytes || 0), 0);
    setMode('split');
    updateNiftiEmptyOverlay(manifest);
    showBanner(`This model has no STL meshes — only a ${formatBytes(totalNifti)} raw NIfTI scan. Click "Download & Open NIfTI Volume" on the right (or try EMA103 for the 3D Kidney meshes!).`);
  } else if (item.category === 'Histology' || (manifest.images && manifest.images.length > 0)) {
    viewer3d.clearModel();
    hideLoading();
    setMode('histology');
    renderHistologyPane();
  } else {
    viewer3d.clearModel();
    hideLoading();
    setMode('global');
  }

  if ((state.mode === 'split' || state.mode === 'slices') && manifest.nifti?.reference && state.niftiLoadedForUuid !== manifest.uuid) {
    loadNiftiForCurrentModel(false);
  }
}

// =========================================================================
// NIfTI Multi-Planar Volume Loader
// =========================================================================
function updateNiftiEmptyOverlay(manifest) {
  const hasCachedRef = Boolean(manifest?.nifti?.reference);
  const hasRemoteNifti = (manifest?.availableNifti || []).length > 0;
  if (!hasCachedRef && !hasRemoteNifti) {
    el.niftiEmptyOverlay.classList.remove('hidden');
    el.niftiOverlayTitle.textContent = 'No NIfTI Volume Available';
    el.niftiOverlayMsg.textContent = 'This DataShare item does not contain a .nii volumetric scan.';
    el.btnOverlayLoadNifti.classList.add('hidden');
    el.btnLoadNiftiNow.classList.add('hidden');
  } else if (state.niftiLoadedForUuid === manifest.uuid) {
    el.niftiEmptyOverlay.classList.add('hidden');
    el.btnLoadNiftiNow.classList.add('hidden');
  } else if (hasCachedRef) {
    const sizeText = formatBytes(manifest.nifti.reference.sizeBytes);
    el.niftiEmptyOverlay.classList.remove('hidden');
    el.niftiOverlayTitle.textContent = 'Load 3D NIfTI Scan & Anatomy Volume';
    el.niftiOverlayMsg.textContent = `${manifest.nifti.reference.file} (${sizeText}) is cached locally and ready for multi-planar slicing.`;
    el.btnOverlayLoadNifti.textContent = 'Open NIfTI Slices Now';
    el.btnOverlayLoadNifti.classList.remove('hidden');
    el.btnLoadNiftiNow.classList.remove('hidden');
  } else {
    const totalNiftiBytes = (manifest.availableNifti || []).reduce((s, f) => s + (f.sizeBytes || 0), 0);
    el.niftiEmptyOverlay.classList.remove('hidden');
    el.niftiOverlayTitle.textContent = 'Download 3D NIfTI Volume from DataShare';
    el.niftiOverlayMsg.textContent = `${manifest.availableNifti.length} NIfTI volume(s) (${formatBytes(totalNiftiBytes)}) are available on Edinburgh DataShare for 3-plane Axial/Coronal/Sagittal slicing.`;
    el.btnOverlayLoadNifti.textContent = 'Download & Open NIfTI Volume';
    el.btnOverlayLoadNifti.classList.remove('hidden');
    el.btnLoadNiftiNow.classList.remove('hidden');
  }
}

async function loadNiftiForCurrentModel(buildPointCloudFallback = false) {
  let manifest = state.manifest;
  if (!manifest || state.niftiLoading) return;

  const hasCachedRef = Boolean(manifest?.nifti?.reference);
  const hasRemoteNifti = (manifest?.availableNifti || []).length > 0;
  if (!hasCachedRef && !hasRemoteNifti) return;

  state.niftiLoading = true;
  el.btnOverlayLoadNifti.disabled = true;

  try {
    if (!hasCachedRef && hasRemoteNifti) {
      showLoading('Downloading NIfTI 3D Volumes...', 'Connecting to Edinburgh DataShare...', 5);
      await fetch(`/api/models/${manifest.uuid}/load`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ includeNifti: true }),
      });
      while (true) {
        const sResp = await fetch(`/api/models/${manifest.uuid}/status`);
        const st = await sResp.json();
        if (st.state === 'ready') break;
        if (st.state === 'error') throw new Error(st.error || st.message);
        showLoading('Downloading NIfTI 3D Volumes...', st.message || 'Downloading...', st.progress || 15);
        await new Promise((r) => setTimeout(r, 600));
      }
      const mResp = await fetch(`/api/models/${manifest.uuid}/manifest`);
      if (mResp.ok) {
        manifest = await mResp.json();
        state.manifest = manifest;
      }
    }

    if (!manifest?.nifti?.reference) throw new Error('NIfTI volume not found after download.');

    showLoading('Parsing 3D NIfTI Volume', `Loading ${manifest.nifti.reference.file}...`, 25);
    const refUrl = `/api/models/${manifest.uuid}/files/${encodeURI(manifest.nifti.reference.file)}`;
    const refBuf = await (await fetch(refUrl)).arrayBuffer();
    showLoading('Parsing 3D NIfTI Volume', 'Decoding volumetric voxels...', 55);
    const refVol = await parseNiftiBuffer(refBuf);

    let anatVol = null;
    if (manifest.nifti.anatomy) {
      showLoading('Parsing 3D NIfTI Volume', `Loading ${manifest.nifti.anatomy.file}...`, 78);
      const anatUrl = `/api/models/${manifest.uuid}/files/${encodeURI(manifest.nifti.anatomy.file)}`;
      const anatBuf = await (await fetch(anatUrl)).arrayBuffer();
      anatVol = await parseNiftiBuffer(anatBuf);
    }

    sliceViewer.setVolumes(refVol, anatVol, manifest.domains || []);
    state.niftiLoadedForUuid = manifest.uuid;
    updateNiftiEmptyOverlay(manifest);

    if (buildPointCloudFallback && (!manifest.meshes || manifest.meshes.length === 0)) {
      const pc = viewer3d.loadVolumePointCloud(refVol, anatVol, manifest.domains || []);
      showBanner(`3D Volumetric Point Cloud (${Math.round(pc.points).toLocaleString()} voxels) • Switch to 3D + Slices for full cross-sections`);
    }
  } catch (err) {
    console.error('NIfTI parse error:', err);
    el.niftiOverlayMsg.textContent = `Could not load NIfTI volume: ${err.message}`;
  } finally {
    state.niftiLoading = false;
    el.btnOverlayLoadNifti.disabled = false;
    hideLoading();
  }
}

// =========================================================================
// Anatomy Explorer & Live EMBL-EBI Ontology + EMAGE Gene Integration
// =========================================================================
function renderAnatomyCategoryChips() {
  const container = document.getElementById('anatomyCategoryChips');
  if (!container) return;
  const items = (state.manifest?.meshes?.length ? state.manifest.meshes : state.manifest?.domains) || [];
  const counts = {};
  for (const it of items) {
    const c = it.category || 'other';
    counts[c] = (counts[c] || 0) + 1;
  }

  const chips = [{ key: 'all', label: `All (${items.length})` }];
  for (const key of CATEGORY_ORDER) {
    if (counts[key] > 0) {
      chips.push({ key, label: `${CATEGORY_LABELS[key] || key} (${counts[key]})` });
    }
  }

  container.innerHTML = chips
    .map(
      (c) =>
        `<button class="chip ${state.anatomyFilterCat === c.key ? 'active' : ''}" data-cat="${c.key}">${escapeHtml(c.label)}</button>`
    )
    .join('');

  container.querySelectorAll('.chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      container.querySelectorAll('.chip').forEach((c) => c.classList.remove('active'));
      chip.classList.add('active');
      state.anatomyFilterCat = chip.dataset.cat;
      viewer3d.filterByCategory(state.anatomyFilterCat);
      renderAnatomyList();
    });
  });
}

function matchBodyRegion(meta, region) {
  if (meta.defaultHidden) return false;
  if (region === 'all') return true;
  const n = (meta.name || '').toLowerCase();
  if (region === 'head') {
    return /brain|skull|crani|cerebr|cerebell|medulla|pons|midbrain|diencephal|thalam|hippocamp|striat|pallid|amygdala|olfactory|optic|chiasm|oculomotor|eye|lens|cornea|retina|ear|cochlea|semicircular|vestibulocochlear|nasal|maxilla|mandib|meckel|tooth|incisor|molar|tongue|masseter|salivary|parotid|pituitary|pineal|adenohypophysis|trigeminal|facial nerve|glossopharyngeal|hypoglossal|deep cervical|occipital|sphenoid|frontal|temporal|hyoid|oral|pharynx|larynx|ventricle.*(3rd|4th|lateral)|subarachnoid|choroid|head|lachrymal/.test(n);
  }
  if (region === 'thorax') {
    return /heart|atrium|ventricle(?!.*(3rd|4th|lateral))|aort|mitral|tricuspid|pulmonary|coronary|pericardi|lung|bronch|trachea|pleural|rib|sternum|clavicle|diaphragm|thymus|thyroid|esophagus|oesophagus|thoracic|intercostal|azygos|vena cava|phrenic|mediastinal|axillary|brachial lymph|right lymphatic|vagus/.test(n);
  }
  if (region === 'abdomen') {
    return /liver|hepatic|gallbladder|stomach|pancreas|pancreatic|spleen|gut|intestin|duoden|jejun|ileum|cecum|caecum|colon|rectum|kidney|metanephros|mesonephros|renal|calyx|ureter|bladder|urothel|adrenal|periton|ovary|testis|gonad|penile|bulbourethral|mullerian|abdomin|umbilical|mesentery|mesenteric|greater sac|portal vein|celiac|cisterna chyli|peyer|inguinal|lumbar.*lymph/.test(n);
  }
  if (region === 'forelimb') {
    return /forelimb|scapula|clavicle|humerus|radius|ulna|carpal|metacarpal|capitate|centrale|falciform|hamate|scapholunate|trapezium|trapezoid|triquetrum|biceps brachii|triceps|deltoid|brachialis|pronator|supinator|palmaris|subscapularis|supraspinatus|infraspinatus|teres|anconeus|hand|flexor.*(carpi|digitorum|digiti|pollicis)|extensor.*(carpi|digitorum|indicis|pollicis)|abductor|adductor pollicis|lumbrical|interosseus|brachial plexus|radial nerve|median & ulnar|axillary|brachial \(proper/.test(n);
  }
  if (region === 'hindlimb') {
    return /hindlimb|pelv|ilium|ischium|pubis|femur|femoral|patella|tibia|tibial|fibula|calcane|talus|cuboid|cuneiform|navicular|tarsal|metatarsal|foot|glute|gastrocnemius|soleus|plantaris|peroneus|peroneal|gracilis|psoas|iliacus|piriformis|obturator|pectineus|popliteus|popliteal|quadratus|semimembranosus|semitendinosus|vastus|adductor muscle of leg|sartorius|tibialis|sciatic|iliac|lumbosacral/.test(n);
  }
  if (region === 'tail_spine') {
    return /tail|vertebra|spine|spinal|notochord|sacr|lumbar|cervical|dorsal root|sympathetic|cauda equina|caudal|axial skeleton/.test(n);
  }
  return true;
}

function renderAnatomyList() {
  const meshes = state.manifest?.meshes || [];
  el.anatomyCountBadge.textContent = String(meshes.length);

  if (meshes.length === 0) {
    el.anatomyList.innerHTML = `<div class="empty-state">No segmented 3D meshes in this item.<br/>Click <strong>🐭 Full Mouse</strong> in the top bar for the complete 389-part mouse!</div>`;
    return;
  }

  const q = state.anatomySearch.trim().toLowerCase();
  const filtered = meshes.filter((m) => {
    if (state.anatomyFilterRegion !== 'all' && !matchBodyRegion(m, state.anatomyFilterRegion)) return false;
    if (state.anatomyFilterCat !== 'all' && m.category !== state.anatomyFilterCat) return false;
    if (q) {
      const hay = `${m.name} ${m.emapaId} ${m.category} ${m.index}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (filtered.length === 0) {
    el.anatomyList.innerHTML = `<div class="empty-state">No structures match your search.</div>`;
    return;
  }

  el.anatomyList.innerHTML = filtered
    .map((m) => {
      const entry = viewer3d.partMap.get(m.id);
      const isVis = entry ? entry.visible : true;
      const isSel = state.selectedPartId === m.id;
      const isSolo = viewer3d.soloId === m.id;
      return `
        <div class="anatomy-row ${isSel ? 'selected' : ''} ${!isVis ? 'hidden-part' : ''}" data-part-id="${escapeHtml(m.id)}">
          <span class="swatch" style="background:${m.hex}"></span>
          <div class="anat-info">
            <div class="anat-name" title="${escapeHtml(m.name)}">${escapeHtml(m.name)}</div>
            <div class="anat-sub">${escapeHtml(m.emapaId || '#' + m.index)} • ${escapeHtml(m.category.replace('_', ' '))}</div>
          </div>
          <div class="anat-btns">
            <button class="anat-btn btn-eye ${isVis ? '' : 'active'}" data-action="eye" title="Toggle visibility">${isVis ? '👁' : '✕'}</button>
            <button class="anat-btn btn-solo ${isSolo ? 'active' : ''}" data-action="solo" title="Isolate part">Solo</button>
          </div>
        </div>
      `;
    })
    .join('');

  el.anatomyList.querySelectorAll('.anatomy-row').forEach((row) => {
    const partId = row.dataset.partId;
    row.addEventListener('click', (e) => {
      const btn = e.target.closest('button');
      if (btn) {
        e.stopPropagation();
        const action = btn.dataset.action;
        if (action === 'eye') {
          const entry = viewer3d.partMap.get(partId);
          if (entry) {
            viewer3d.setPartVisible(partId, !entry.visible);
            renderAnatomyList();
          }
        } else if (action === 'solo') {
          viewer3d.setSolo(viewer3d.soloId === partId ? null : partId);
          if (viewer3d.soloId === partId) viewer3d.focusPart(partId);
          renderAnatomyList();
        }
        return;
      }
      viewer3d.selectPart(partId, true);
    });
  });
}

async function updateSelectedCard(meta, entry) {
  state.selectedPartId = meta ? meta.id : null;
  if (!meta) {
    el.selectedCard.classList.add('hidden');
    sliceViewer.setHighlightDomain(null);
    renderAnatomyList();
    return;
  }

  const cleanTermName = meta.name.replace(/\s*\[[^\]]+\]\s*$/, '').trim();
  el.selSwatch.style.background = meta.hex;
  el.selName.textContent = meta.name;
  el.selMeta.textContent = `${meta.emapaId || 'Domain #' + meta.index} • ${meta.category.replace('_', ' ')}`;
  const op = entry ? entry.userOpacity : 1;
  el.selOpacity.value = String(op);
  el.selOpacityVal.textContent = `${Math.round(op * 100)}%`;
  el.selSoloBtn.textContent = viewer3d.soloId === meta.id ? 'Show All' : 'Isolate';
  el.selGlobalInfo.innerHTML = `<span style="color:var(--text-2)">Querying EMBL-EBI Ontology &amp; EMAGE genes...</span>`;
  el.selectedCard.classList.remove('hidden');

  sliceViewer.jumpToDomain(meta.index) || sliceViewer.setHighlightDomain(meta.index);
  renderAnatomyList();

  const row = el.anatomyList.querySelector(`[data-part-id="${CSS.escape(meta.id)}"]`);
  if (row) row.scrollIntoView({ block: 'nearest', behavior: 'smooth' });

  // Live EMBL-EBI OLS4 + EMAGE gene lookup for the clicked 3D part!
  try {
    const qs = new URLSearchParams({ id: meta.emapaId || '', name: cleanTermName });
    const data = await (await fetch(`/api/global/ontology?${qs}`)).json();
    if (state.selectedPartId !== meta.id) return;

    const onto = data.ontology || {};
    const emage = data.emage || {};
    const topGenes = (emage.topGenes || []).slice(0, 6);
    const stageStr = onto.startsAt || onto.endsAt ? `Active: ${onto.startsAt || '?'} – ${onto.endsAt || '?'}` : '';

    el.selGlobalInfo.innerHTML = `
      ${stageStr ? `<div style="color:var(--cyan);font-family:var(--mono);font-size:10.5px;">${escapeHtml(stageStr)}</div>` : ''}
      ${onto.description ? `<div style="color:var(--text-1);line-height:1.35;">${escapeHtml(onto.description.slice(0, 140))}</div>` : ''}
      <div>
        <strong>EMAGE Genes here:</strong> ${emage.totalMatched || 0} assays
        ${topGenes.length ? `<div class="chip-row" style="margin-top:4px;">${topGenes.map((g) => `<button class="chip" data-jump-gene="${escapeHtml(g.gene)}">${escapeHtml(g.gene)} (${g.count})</button>`).join('')}</div>` : ''}
      </div>
      <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:4px;">
        <button class="btn-mini" id="btnSelExploreGenes">🧪 All Genes in ${escapeHtml(cleanTermName.slice(0, 18))}</button>
        ${onto.olsUrl ? `<a class="btn-mini" href="${escapeHtml(onto.olsUrl)}" target="_blank" rel="noopener">EMBL-EBI ↗</a>` : ''}
        ${onto.mgiGxdUrl ? `<a class="btn-mini" href="${escapeHtml(onto.mgiGxdUrl)}" target="_blank" rel="noopener">MGI GXD ↗</a>` : ''}
      </div>
    `;

    el.selGlobalInfo.querySelectorAll('[data-jump-gene]').forEach((btn) => {
      btn.addEventListener('click', () => {
        el.geneSearchInput.value = btn.dataset.jumpGene;
        setMode('genes');
        runGlobalGeneSearch(btn.dataset.jumpGene);
      });
    });
    document.getElementById('btnSelExploreGenes')?.addEventListener('click', () => {
      el.anatomyGeneInput.value = cleanTermName;
      setMode('genes');
      runAnatomyGeneSearch(cleanTermName);
    });
  } catch (err) {
    el.selGlobalInfo.innerHTML = `<span style="color:var(--text-2)">Global lookup unavailable offline.</span>`;
  }
}

// =========================================================================
// Histology & Kaufman eHistology Pane
// =========================================================================
function renderHistologyPane() {
  const items = (state.catalog?.items || []).filter((i) => i.category === 'Histology');
  const kaufman = items.filter((i) => i.collectionKey === 'ehistology');
  const sections = items.filter((i) => i.collectionKey === 'histology');
  const curImgs = (state.manifest?.images || []).map((im) => ({
    name: im,
    url: `/api/models/${state.manifest.uuid}/files/${encodeURI(im)}`,
  }));

  el.histologyContainer.innerHTML = `
    <div class="hub-hero">
      <h2>Kaufman eHistology Atlas &amp; High-Resolution Mouse Sections</h2>
      <p>
        Explore digitized H&amp;E and toluidine-blue histological plates from the <strong>Kaufman Atlas of Mouse Development</strong>
        (archived on Edinburgh DataShare) plus live interactive deep-zoom plates hosted by <strong>HDBR Atlas</strong>.
      </p>
      <div class="hero-actions">
        <a class="btn btn-accent" href="https://hdbratlas.org/mouse/kaufman-atlas.html" target="_blank" rel="noopener">🔬 Open Interactive Kaufman eHistology (HDBR) ↗</a>
        <a class="btn btn-ghost" href="https://hdbratlas.org/mouse/kaufman-supplement.html" target="_blank" rel="noopener">Coronal Supplement S1–S6 (HDBR) ↗</a>
        <a class="btn btn-ghost" href="https://hdbratlas.org/mouse/mouse-placenta.html" target="_blank" rel="noopener">DMDD Mouse Placenta Histology ↗</a>
      </div>
    </div>

    ${curImgs.length ? `
    <div>
      <div class="hub-section-title"><span>Images in Active Dataset (${escapeHtml(state.manifest?.item?.title || '')})</span></div>
      <div class="histology-gallery">
        ${curImgs.map((im) => `
          <div class="hist-img-card">
            <a href="${im.url}" target="_blank" rel="noopener"><img src="${im.url}" alt="${escapeHtml(im.name)}" loading="lazy" /></a>
            <div class="hist-img-cap">${escapeHtml(im.name)}</div>
          </div>`).join('')}
      </div>
    </div>` : ''}

    <div>
      <div class="hub-section-title"><span>Kaufman eHistology Atlas Plates on DataShare (${kaufman.length} items)</span></div>
      <div class="hub-grid">
        ${kaufman.slice(0, 24).map((it) => `
          <div class="hub-card" data-hist-uuid="${escapeHtml(it.uuid)}">
            <div class="hub-card-top">
              <div class="hub-card-thumb"><img src="/api/thumb/${escapeHtml(it.uuid)}" alt="" loading="lazy" onerror="this.remove()" /></div>
              <div>
                <h4>${escapeHtml(it.title)}</h4>
                <div class="card-tags" style="margin-top:4px;">
                  ${it.cached ? `<span class="tag tag-ready">● Cached</span>` : `<span class="tag">Click to Load</span>`}
                  <span class="tag">${escapeHtml(it.collectionLabel.slice(0, 22))}</span>
                </div>
              </div>
            </div>
          </div>`).join('')}
      </div>
    </div>

    <div>
      <div class="hub-section-title"><span>High-Resolution Serial Histology Sections (${sections.length} items)</span></div>
      <div class="hub-grid">
        ${sections.slice(0, 24).map((it) => `
          <div class="hub-card" data-hist-uuid="${escapeHtml(it.uuid)}">
            <div class="hub-card-top">
              <div class="hub-card-thumb"><img src="/api/thumb/${escapeHtml(it.uuid)}" alt="" loading="lazy" onerror="this.remove()" /></div>
              <div>
                <h4>${escapeHtml(it.title)}</h4>
                <div class="card-tags" style="margin-top:4px;">
                  ${it.theilerStage ? `<span class="tag tag-stage">${escapeHtml(it.theilerStage)}</span>` : ''}
                  ${it.emaId ? `<span class="tag">${escapeHtml(it.emaId)}</span>` : ''}
                  ${it.cached ? `<span class="tag tag-ready">● Cached</span>` : ''}
                </div>
              </div>
            </div>
          </div>`).join('')}
      </div>
    </div>
  `;

  el.histologyContainer.querySelectorAll('[data-hist-uuid]').forEach((card) => {
    card.addEventListener('click', () => openModel(card.dataset.histUuid));
  });
}

// =========================================================================
// Global Mouse Gene Expression Hub (EMAGE + Allen Brain Atlas + IMPC)
// =========================================================================
async function runGlobalGeneSearch(symbol) {
  const sym = (symbol || '').trim();
  if (!sym) return;
  el.geneResultsArea.innerHTML = `<div class="empty-state">Querying EMAGE (Edinburgh UK), Allen Brain Atlas (Seattle USA), and IMPC (Global Consortium) for <strong>${escapeHtml(sym)}</strong>...</div>`;

  try {
    const data = await (await fetch(`/api/global/gene?symbol=${encodeURIComponent(sym)}`)).json();
    const emage = data.emage || {};
    const allen = data.allen || {};
    const impc = data.impc || {};

    el.geneResultsArea.innerHTML = `
      <div class="banks-grid">
        <!-- BANK 1: EMAGE (Edinburgh, UK) -->
        <div class="bank-panel">
          <div class="bank-panel-head">
            <h3>1. EMAGE Gene Expression</h3>
            <span class="bank-origin">Edinburgh, UK • ${emage.totalMatched || 0} assays</span>
          </div>
          ${(emage.results || []).length === 0
            ? `<div class="empty-state">No EMAGE assays matched "${escapeHtml(sym)}".</div>`
            : `<div style="display:flex;flex-direction:column;gap:7px;max-height:460px;overflow-y:auto;">
                ${(emage.results || []).slice(0, 25).map((r) => `
                  <div class="assay-row">
                    <div class="assay-row-head">
                      <strong>${escapeHtml(r.gene)} <span style="color:var(--text-2);font-weight:400;">(${escapeHtml(r.assayId)})</span></strong>
                      <div>
                        <span class="tag tag-stage">${escapeHtml(r.stage || '—')}</span>
                        <span class="tag">${escapeHtml(r.specimenType || r.assayType)}</span>
                      </div>
                    </div>
                    <div class="assay-anatomy">${escapeHtml(r.anatomy || 'Spatially mapped pattern')}</div>
                    <div class="assay-cite">${escapeHtml(r.citation || r.geneName)}</div>
                  </div>`).join('')}
              </div>`}
        </div>

        <!-- BANK 2: Allen Developing Mouse Brain Atlas (Seattle, USA) -->
        <div class="bank-panel">
          <div class="bank-panel-head">
            <h3>2. Allen Developing Mouse Brain</h3>
            <span class="bank-origin">Seattle, USA • ${allen.count || 0} ISH experiments</span>
          </div>
          ${(allen.datasets || []).length === 0
            ? `<div class="empty-state">No Allen Developing Mouse ISH datasets for "${escapeHtml(sym)}".</div>`
            : `<div class="allen-grid">
                ${(allen.datasets || []).map((ds) => `
                  <a class="allen-card" href="${escapeHtml(ds.allenUrl)}" target="_blank" rel="noopener">
                    ${ds.thumbUrl ? `<img src="${escapeHtml(ds.thumbUrl)}" alt="${escapeHtml(ds.geneSymbol)} ${escapeHtml(ds.age)}" loading="lazy" />` : ''}
                    <div class="allen-card-meta">
                      <strong>${escapeHtml(ds.geneSymbol)} • ${escapeHtml(ds.age || 'Embryo')}</strong>
                      <div style="color:var(--text-2);font-size:10px;">${escapeHtml(ds.plane)} (${ds.sectionCount} slices) ↗</div>
                    </div>
                  </a>`).join('')}
              </div>`}
        </div>

        <!-- BANK 3: IMPC Global Phenotyping Consortium -->
        <div class="bank-panel">
          <div class="bank-panel-head">
            <h3>3. IMPC Knockout Phenotypes</h3>
            <span class="bank-origin">Global 21-Lab Network</span>
          </div>
          ${!impc.found
            ? `<div class="empty-state">No IMPC gene record found for "${escapeHtml(sym)}".</div>`
            : `
              <div>
                <h4 style="font-size:14px;">${escapeHtml(impc.gene)} — ${escapeHtml(impc.geneName)}</h4>
                <div class="card-tags" style="margin-top:6px;">
                  ${impc.mgiId ? `<span class="tag tag-featured">${escapeHtml(impc.mgiId)}</span>` : ''}
                  ${impc.phenotypingStatus ? `<span class="tag tag-ready">${escapeHtml(impc.phenotypingStatus)}</span>` : ''}
                  ${impc.viability ? `<span class="tag tag-stage">3D Embryo Data Available</span>` : ''}
                </div>
                ${(impc.humanOrthologs || []).length ? `<p style="margin-top:8px;font-size:11.5px;color:var(--text-2);">Human Ortholog: <strong style="color:var(--text-0);">${escapeHtml(impc.humanOrthologs.join(', '))}</strong></p>` : ''}
                ${(impc.embryoModalities || []).length ? `<p style="margin-top:4px;font-size:11.5px;color:var(--cyan);">Embryo 3D Modalities: ${escapeHtml(impc.embryoModalities.join(', '))}</p>` : ''}
              </div>
              ${(impc.significantTopSystems || []).length ? `
                <div>
                  <strong style="font-size:11px;color:var(--text-2);">Affected Organ Systems:</strong>
                  <div class="chip-row" style="margin-top:5px;">
                    ${impc.significantTopSystems.map((s) => `<span class="tag tag-stage">${escapeHtml(s)}</span>`).join('')}
                  </div>
                </div>` : ''}
              ${(impc.significantPhenotypes || []).length ? `
                <div>
                  <strong style="font-size:11px;color:var(--text-2);">Key Phenotypes:</strong>
                  <div class="chip-row" style="margin-top:5px;">
                    ${impc.significantPhenotypes.map((p) => `<span class="tag">${escapeHtml(p)}</span>`).join('')}
                  </div>
                </div>` : ''}
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px;">
                <a class="btn btn-accent btn-sm" href="${escapeHtml(impc.impcUrl)}" target="_blank" rel="noopener">Open IMPC 3D Embryo &amp; Phenotype Page ↗</a>
                ${impc.mgiUrl ? `<a class="btn btn-ghost btn-sm" href="${escapeHtml(impc.mgiUrl)}" target="_blank" rel="noopener">MGI Jackson Lab ↗</a>` : ''}
              </div>
            `}
        </div>
      </div>
    `;
  } catch (err) {
    el.geneResultsArea.innerHTML = `<div class="empty-state">Error querying global gene banks: ${escapeHtml(err.message)}</div>`;
  }
}

async function runAnatomyGeneSearch(anatomyTerm) {
  const term = (anatomyTerm || '').trim();
  if (!term) return;
  el.geneResultsArea.innerHTML = `<div class="empty-state">Searching ~32,600 EMAGE assays for genes expressed in <strong>${escapeHtml(term)}</strong>...</div>`;
  try {
    const data = await (await fetch(`/api/emage/search?anatomy=${encodeURIComponent(term)}&limit=60`)).json();
    el.geneResultsArea.innerHTML = `
      <div class="bank-panel">
        <div class="bank-panel-head">
          <h3>Genes Expressed in "${escapeHtml(term)}" (EMAGE Database)</h3>
          <span class="bank-origin">${data.totalMatched || 0} matching assays out of ${(data.totalDatabaseRows || 0).toLocaleString()}</span>
        </div>
        ${(data.topGenes || []).length ? `
          <div>
            <strong style="font-size:11px;color:var(--text-2);">Top Expressed Genes (click any gene to query Allen Brain Atlas + IMPC):</strong>
            <div class="chip-row" style="margin-top:6px;">
              ${data.topGenes.map((g) => `<button class="chip" data-click-gene="${escapeHtml(g.gene)}">${escapeHtml(g.gene)} (${g.count})</button>`).join('')}
            </div>
          </div>` : ''}
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px;margin-top:6px;">
          ${(data.results || []).slice(0, 36).map((r) => `
            <div class="assay-row">
              <div class="assay-row-head">
                <strong style="cursor:pointer;color:var(--cyan);" data-click-gene="${escapeHtml(r.gene)}">${escapeHtml(r.gene)}</strong>
                <span class="tag tag-stage">${escapeHtml(r.stage)}</span>
              </div>
              <div class="assay-anatomy">${escapeHtml(r.anatomy)}</div>
              <div class="assay-cite">${escapeHtml(r.assayId)} • ${escapeHtml(r.citation)}</div>
            </div>`).join('')}
        </div>
      </div>
    `;
    el.geneResultsArea.querySelectorAll('[data-click-gene]').forEach((b) => {
      b.addEventListener('click', () => {
        el.geneSearchInput.value = b.dataset.clickGene;
        runGlobalGeneSearch(b.dataset.clickGene);
      });
    });
  } catch (err) {
    el.geneResultsArea.innerHTML = `<div class="empty-state">Error: ${escapeHtml(err.message)}</div>`;
  }
}

// =========================================================================
// Global Data Banks (Zenodo CERN + World Directory)
// =========================================================================
async function runZenodoSearch(query) {
  const q = (query || '').trim() || 'mouse embryo 3D';
  el.zenodoResultsArea.innerHTML = `<div class="empty-state">Searching Zenodo global repository (CERN) for <strong>${escapeHtml(q)}</strong>...</div>`;
  try {
    const data = await (await fetch(`/api/global/zenodo?q=${encodeURIComponent(q)}`)).json();
    const records = data.records || [];
    el.zenodoResultsArea.innerHTML = `
      <div class="hub-section-title">
        <span>Zenodo Open Science Repository (CERN, Switzerland) — ${data.total || records.length} matches</span>
      </div>
      <div class="hub-grid">
        ${records.map((rec) => `
          <div class="hub-card" style="cursor:default;">
            <h4>${escapeHtml(rec.title)}</h4>
            <div class="card-tags">
              <span class="tag tag-stage">${escapeHtml(rec.resourceType || 'Dataset')}</span>
              <span class="tag">${escapeHtml(rec.publicationDate)}</span>
              <span class="tag tag-ready">${rec.fileCount} files</span>
            </div>
            <p>${escapeHtml((rec.creators || []).join(', '))}</p>
            ${(rec.files || []).length ? `
              <div style="font-size:10.5px;color:var(--text-2);font-family:var(--mono);">
                ${rec.files.slice(0, 3).map((f) => `<div>• <a href="${escapeHtml(f.downloadUrl)}" target="_blank" rel="noopener" style="color:var(--cyan);text-decoration:none;">${escapeHtml(f.name)}</a> (${formatBytes(f.sizeBytes)})</div>`).join('')}
              </div>` : ''}
            <div style="margin-top:auto;padding-top:6px;">
              <a class="btn btn-ghost btn-sm" href="${escapeHtml(rec.doiUrl)}" target="_blank" rel="noopener">Open Zenodo Record ↗</a>
            </div>
          </div>`).join('')}
      </div>
    `;
  } catch (err) {
    el.zenodoResultsArea.innerHTML = `<div class="empty-state">Zenodo search failed: ${escapeHtml(err.message)}</div>`;
  }
}

// =========================================================================
// Info & Files Pane
// =========================================================================
function renderInfoPane(manifest) {
  if (!manifest) return;
  const item = manifest.item || {};
  const texts = manifest.texts || {};
  const thumbUrl = manifest.thumbnail
    ? `/api/models/${manifest.uuid}/files/${encodeURI(manifest.thumbnail)}`
    : `/api/thumb/${manifest.uuid}`;

  const filesRows = (manifest.allBitstreams || [])
    .map(
      (b) => `
      <tr>
        <td><code>${escapeHtml(b.name)}</code></td>
        <td>${formatBytes(b.sizeBytes)}</td>
        <td><a href="${escapeHtml(b.url)}" target="_blank" rel="noopener">Download from DataShare ↗</a></td>
      </tr>`
    )
    .join('');

  el.infoContainer.innerHTML = `
    <div class="hub-section-title"><span>Active Dataset Metadata &amp; Files</span></div>
    <div class="info-hero">
      <img src="${thumbUrl}" alt="" onerror="this.style.display='none'" />
      <div>
        <h2>${escapeHtml(item.title || manifest.uuid)}</h2>
        <div class="card-tags" style="margin-bottom:8px;">
          ${item.emaId ? `<span class="tag tag-featured">${escapeHtml(item.emaId)}</span>` : ''}
          ${item.theilerStage ? `<span class="tag tag-stage">${escapeHtml(item.theilerStage)}</span>` : ''}
          ${item.age ? `<span class="tag">${escapeHtml(item.age)}</span>` : ''}
          <span class="tag tag-ready">${manifest.meshCount || 0} 3D Meshes</span>
        </div>
        <p style="color:var(--text-1);line-height:1.5;margin-bottom:8px;">${escapeHtml(item.abstract || '')}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${item.datashareUrl ? `<a class="btn btn-accent btn-sm" href="${escapeHtml(item.datashareUrl)}" target="_blank" rel="noopener">Edinburgh DataShare ↗</a>` : ''}
          ${item.doi ? `<a class="btn btn-ghost btn-sm" href="${escapeHtml(item.doi)}" target="_blank" rel="noopener">DOI ↗</a>` : ''}
        </div>
      </div>
    </div>
    ${texts.modelInfo ? `<div class="info-box"><h3>Model Description</h3><pre class="info-pre">${escapeHtml(texts.modelInfo)}</pre></div>` : ''}
    ${texts.citation ? `<div class="info-box"><h3>Citation (${escapeHtml(item.rights || 'CC BY 4.0')})</h3><pre class="info-pre">${escapeHtml(texts.citation)}</pre></div>` : ''}
    ${(manifest.allBitstreams || []).length ? `
      <div class="info-box">
        <h3>Archive Files (${manifest.allBitstreams.length})</h3>
        <table class="file-table">
          <thead><tr><th>Filename</th><th>Size</th><th>Source</th></tr></thead>
          <tbody>${filesRows}</tbody>
        </table>
      </div>` : ''}
  `;
}

// =========================================================================
// Event Listeners
// =========================================================================
document.querySelectorAll('.mode-tab').forEach((btn) => {
  btn.addEventListener('click', () => setMode(btn.dataset.mode));
});
document.querySelectorAll('.sidebar-tab').forEach((btn) => {
  btn.addEventListener('click', () => setSideTab(btn.dataset.side));
});

el.anatomySearch.addEventListener('input', (e) => {
  state.anatomySearch = e.target.value;
  renderAnatomyList();
});

// Top-bar one-click "Adult Mouse" button -> loads standing 198-part Adult Lab Mouse (8-12 wk) + live CT!
el.btnAdultMouseNow?.addEventListener('click', async () => {
  setMode('split');
  setSideTab('anatomy');
  if (state.activeUuid !== DIGIMOUSE_UUID) {
    await openModel(DIGIMOUSE_UUID);
  } else {
    state.anatomyFilterRegion = 'all';
    state.anatomyFilterCat = 'all';
    state.anatomySearch = '';
    el.anatomySearch.value = '';
    if (el.regionFilterLabel) el.regionFilterLabel.textContent = 'Full Body';
    document.querySelectorAll('#bodyRegionChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.region === 'all'));
    document.querySelectorAll('#anatomyCategoryChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.cat === 'all'));
    viewer3d.restorePeeledLayers();
    viewer3d.setAllVisible(true);
    viewer3d.setClipping('none', 0, false);
    el.clipAxisSelect.value = 'none';
    el.clipSlider.disabled = true;
    el.btnDissectOpen.classList.remove('active');
    viewer3d.setCameraPreset('iso');
    renderAnatomyList();
  }
});

// Top-bar one-click "Full Mouse" button -> loads smooth 275-part EMA147+ unified mouse body!
el.btnFullMouseNow?.addEventListener('click', async () => {
  setMode('3d');
  setSideTab('anatomy');
  if (state.activeUuid !== SUPER_MOUSE_UUID) {
    await openModel(SUPER_MOUSE_UUID);
  } else {
    state.anatomyFilterRegion = 'all';
    state.anatomyFilterCat = 'all';
    state.anatomySearch = '';
    el.anatomySearch.value = '';
    if (el.regionFilterLabel) el.regionFilterLabel.textContent = 'Full Body';
    document.querySelectorAll('#bodyRegionChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.region === 'all'));
    document.querySelectorAll('#anatomyCategoryChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.cat === 'all'));
    viewer3d.restorePeeledLayers();
    viewer3d.setAllVisible(true);
    viewer3d.setClipping('none', 0, false);
    el.clipAxisSelect.value = 'none';
    el.clipSlider.disabled = true;
    el.btnDissectOpen.classList.remove('active');
    viewer3d.setCameraPreset('iso');
    renderAnatomyList();
  }
});

// Body Region Navigator chips (Full Body | Head | Thorax | Abdomen | Forelimb | Hindlimb | Tail & Spine)
document.querySelectorAll('#bodyRegionChips .chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    document.querySelectorAll('#bodyRegionChips .chip').forEach((c) => c.classList.remove('active'));
    chip.classList.add('active');
    const region = chip.dataset.region;
    state.anatomyFilterRegion = region;
    state.anatomyFilterCat = 'all';
    document.querySelectorAll('#anatomyCategoryChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.cat === 'all'));
    if (el.regionFilterLabel) el.regionFilterLabel.textContent = chip.textContent;

    if (region === 'all') {
      viewer3d.setAllVisible(true);
      viewer3d.setCameraPreset('iso');
    } else {
      const count = viewer3d.filterByPredicate((meta) => matchBodyRegion(meta, region), true, true);
      showBanner(`${chip.textContent}: showing ${count} anatomical structures (click Full Body to restore all)`);
      setTimeout(() => showBanner(''), 4000);
    }
    renderAnatomyList();
  });
});

el.btnShowAll.addEventListener('click', () => {
  state.anatomyFilterRegion = 'all';
  state.anatomyFilterCat = 'all';
  if (el.regionFilterLabel) el.regionFilterLabel.textContent = 'Full Body';
  document.querySelectorAll('#bodyRegionChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.region === 'all'));
  document.querySelectorAll('#anatomyCategoryChips .chip').forEach((c) => c.classList.toggle('active', c.dataset.cat === 'all'));
  viewer3d.restorePeeledLayers();
  viewer3d.setAllVisible(true);
  el.clipAxisSelect.value = 'none';
  el.clipSlider.disabled = true;
  viewer3d.setClipping('none', 0, false);
  el.btnDissectOpen.classList.remove('active');
  viewer3d.setCameraPreset('iso');
  renderAnatomyList();
});
el.btnHideAll.addEventListener('click', () => {
  viewer3d.setAllVisible(false);
  renderAnatomyList();
});
el.btnResetSolo.addEventListener('click', () => {
  viewer3d.setSolo(null);
  renderAnatomyList();
});

document.querySelectorAll('#catalogCollectionChips .chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    document.querySelectorAll('#catalogCollectionChips .chip').forEach((c) => c.classList.remove('active'));
    chip.classList.add('active');
    state.catalogFilterCol = chip.dataset.col;
    renderCatalogList();
  });
});

el.catalogSearch.addEventListener('input', (e) => {
  state.catalogSearch = e.target.value;
  renderCatalogList();
});

// Selected Part Card controls
el.selClose.addEventListener('click', () => viewer3d.selectPart(null, true));
el.selDissectBtn.addEventListener('click', () => {
  if (!state.selectedPartId) return;
  const res = viewer3d.dissectOpen(state.selectedPartId);
  el.clipAxisSelect.value = res.axis;
  el.clipSlider.disabled = false;
  el.clipSlider.value = String(res.normVal.toFixed(2));
  el.btnDissectOpen.classList.add('active');
  showBanner('Cut open through center of organ — drag the Cut slider to slice deeper or click ⇄ Flip!');
  setTimeout(() => showBanner(''), 5000);
});
el.selSoloBtn.addEventListener('click', () => {
  if (!state.selectedPartId) return;
  const nextSolo = viewer3d.soloId === state.selectedPartId ? null : state.selectedPartId;
  viewer3d.setSolo(nextSolo);
  el.selSoloBtn.textContent = nextSolo ? 'Show All' : 'Isolate';
  renderAnatomyList();
});
el.selHideBtn.addEventListener('click', () => {
  if (!state.selectedPartId) return;
  viewer3d.setPartVisible(state.selectedPartId, false);
  viewer3d.selectPart(null, true);
});
el.selFocusBtn.addEventListener('click', () => {
  if (state.selectedPartId) viewer3d.focusPart(state.selectedPartId);
});
el.selOpacity.addEventListener('input', (e) => {
  const val = parseFloat(e.target.value);
  el.selOpacityVal.textContent = `${Math.round(val * 100)}%`;
  if (state.selectedPartId) viewer3d.setPartOpacity(state.selectedPartId, val);
});

// 3D HUD Controls
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => viewer3d.setCameraPreset(btn.dataset.cam));
});
el.btnAutoRotate.addEventListener('click', () => {
  state.autoRotate = !state.autoRotate;
  el.btnAutoRotate.classList.toggle('active', state.autoRotate);
  viewer3d.setAutoRotate(state.autoRotate);
});
el.btnToggle3DLabels?.addEventListener('click', () => {
  const cur = viewer3d.labelMode || 'off';
  const next = cur === 'off' ? 'smart' : (cur === 'smart' ? 'all' : 'off');
  viewer3d.setLabelMode(next);
  el.btnToggle3DLabels.classList.toggle('active', next !== 'off');
  el.btnToggle3DLabels.textContent = next === 'all' ? '🏷️ Labels: ALL' : (next === 'smart' ? '🏷️ Labels: 360°' : '🏷️ Labels');
});
el.btnSexToggle?.addEventListener('click', () => {
  const nextSex = viewer3d.activeSex === 'male' ? 'female' : 'male';
  viewer3d.setSexMode(nextSex);
  el.btnSexToggle.textContent = nextSex === 'female' ? '♀ Female' : '♂ Male';
  el.btnSexToggle.classList.toggle('active', nextSex === 'female');
  showBanner(nextSex === 'female'
    ? '♀ Adult Female Mouse active: Ovaries, Oviducts, Bicornuate Uterus, Cervix & 5-Pair Mammary Glands'
    : '♂ Adult Male Mouse active: Testes, Epididymis, Vas Deferens, Seminal Vesicles & Prostate');
  setTimeout(() => showBanner(''), 4500);
  renderAnatomyList();
});
el.shellOpacitySlider.addEventListener('input', (e) => {
  viewer3d.setShellOpacity(parseFloat(e.target.value));
  renderAnatomyList();
});
el.explodeSlider.addEventListener('input', (e) => {
  viewer3d.setExplode(parseFloat(e.target.value));
});
el.clipAxisSelect.addEventListener('change', (e) => {
  const axis = e.target.value;
  el.clipSlider.disabled = axis === 'none';
  el.btnDissectOpen.classList.toggle('active', axis !== 'none');
  if (axis !== 'none') el.clipSlider.value = '0';
  viewer3d.setClipping(axis, parseFloat(el.clipSlider.value));
});
el.clipSlider.addEventListener('input', (e) => {
  viewer3d.setClipping(el.clipAxisSelect.value, parseFloat(e.target.value));
});
el.btnDissectOpen.addEventListener('click', () => {
  if (viewer3d.clipAxis !== 'none' && !state.selectedPartId) {
    el.clipAxisSelect.value = 'none';
    el.clipSlider.disabled = true;
    el.btnDissectOpen.classList.remove('active');
    viewer3d.setClipping('none', 0, false);
    showBanner('Dissection cut closed — showing full exterior.');
    setTimeout(() => showBanner(''), 3000);
    return;
  }
  const res = viewer3d.dissectOpen(state.selectedPartId);
  el.clipAxisSelect.value = res.axis;
  el.clipSlider.disabled = false;
  el.clipSlider.value = String(res.normVal.toFixed(2));
  el.btnDissectOpen.classList.add('active');
  showBanner('Opened inside! Drag the Cut slider to move the slice plane, or click ⇄ Flip to see the other half.');
  setTimeout(() => showBanner(''), 5500);
});
el.btnClipFlip.addEventListener('click', () => {
  if (viewer3d.clipAxis === 'none') {
    const res = viewer3d.dissectOpen(state.selectedPartId);
    el.clipAxisSelect.value = res.axis;
    el.clipSlider.disabled = false;
    el.clipSlider.value = String(res.normVal.toFixed(2));
    el.btnDissectOpen.classList.add('active');
  }
  viewer3d.flipClipping();
});
el.btnPeelLayer.addEventListener('click', () => {
  const peeled = viewer3d.peelOuterLayer();
  if (peeled) {
    renderAnatomyList();
    showBanner(`Peeled outer layer: "${peeled.name}" — click 🧅 Peel again to go deeper, or Show All to restore.`);
    setTimeout(() => showBanner(''), 4500);
  }
});
el.shadingSelect.addEventListener('change', (e) => {
  viewer3d.applyShadingMode(e.target.value);
});
el.btnExportGLB.addEventListener('click', async () => {
  const name = `${state.manifest?.item?.emaId || 'emouseatlas'}_3d.glb`;
  showBanner(`Exporting ${name}...`);
  try {
    await viewer3d.exportGLB(name);
    showBanner(`Exported ${name} successfully!`);
    setTimeout(() => showBanner(''), 3500);
  } catch (err) {
    showBanner(`Export error: ${err.message}`);
  }
});
el.btnSnapshot.addEventListener('click', () => {
  const a = document.createElement('a');
  a.href = viewer3d.capturePNG();
  a.download = `${state.manifest?.item?.emaId || 'emouseatlas'}_3d.png`;
  a.click();
});

// NIfTI & Clinical CT Atlas Controls
el.btnLoadNiftiNow.addEventListener('click', () => loadNiftiForCurrentModel(false));
el.btnOverlayLoadNifti.addEventListener('click', () => loadNiftiForCurrentModel(false));
el.chkSliceLabels.addEventListener('change', (e) => sliceViewer.setDisplayOptions({ showLabels: e.target.checked }));
el.chkAnatomyOverlay.addEventListener('change', (e) => sliceViewer.setDisplayOptions({ showAnatomy: e.target.checked }));
el.overlayOpacitySlider.addEventListener('input', (e) => sliceViewer.setDisplayOptions({ overlayOpacity: parseFloat(e.target.value) }));
el.niftiBrightness.addEventListener('input', (e) => sliceViewer.setDisplayOptions({ brightness: parseFloat(e.target.value) }));
el.niftiContrast.addEventListener('input', (e) => sliceViewer.setDisplayOptions({ contrast: parseFloat(e.target.value) }));

el.ctWindowSelect.addEventListener('change', (e) => {
  const vals = sliceViewer.setWindowPreset(e.target.value);
  el.niftiBrightness.value = String(vals.brightness);
  el.niftiContrast.value = String(vals.contrast);
});

el.btnCinePlay.addEventListener('click', () => {
  const running = sliceViewer.toggleCine('coronal');
  el.btnCinePlay.textContent = running ? '⏸ Stop' : '▶ Cine';
  el.btnCinePlay.classList.toggle('active', running);
});

// Single-plane Maximize / Restore (IMAIOS full-plane clinical focus)
let expandedPlane = null;
document.querySelectorAll('.btn-expand-plane').forEach((btn) => {
  btn.addEventListener('click', () => {
    const plane = btn.dataset.expand;
    if (expandedPlane === plane) {
      expandedPlane = null;
      el.sliceGrid.classList.remove('expanded-plane');
      document.querySelectorAll('.slice-card').forEach((c) => c.classList.remove('is-expanded'));
    } else {
      expandedPlane = plane;
      el.sliceGrid.classList.add('expanded-plane');
      document.querySelectorAll('.slice-card').forEach((c) => {
        c.classList.toggle('is-expanded', c.dataset.planeCard === plane);
      });
    }
    requestAnimationFrame(() => sliceViewer.renderAll());
  });
});

// Interactive Anatomy Quiz Mode (great for demonstrating to Professor!)
const quizState = { active: false, score: 0, total: 0, target: null, answered: false };

function startQuizQuestion() {
  const pool = sliceViewer.getAvailableDomains();
  if (pool.length < 4) {
    el.quizFeedback.textContent = 'Load a segmented CT atlas (like Adult Whole-Body Mouse CT) to run the Anatomy Quiz!';
    el.quizChoices.innerHTML = '';
    return;
  }
  const target = pool[Math.floor(Math.random() * pool.length)];
  const distractors = pool.filter((d) => d.index !== target.index).sort(() => Math.random() - 0.5).slice(0, 3);
  const choices = [target, ...distractors].sort(() => Math.random() - 0.5);

  quizState.target = target;
  quizState.answered = false;
  el.quizFeedback.textContent = 'Look at the highlighted organ on the CT slices and 3D model, then pick the matching anatomical structure:';
  el.quizFeedback.style.color = 'var(--text-1)';

  // Snap CT slices & 3D selection straight to the mystery organ (with labels hidden!)
  sliceViewer.setDisplayOptions({ quizMaskLabels: true, showAnatomy: true });
  sliceViewer.jumpToDomain(target.index);
  viewer3d.selectByDomainIndex(target.index, false);

  el.quizChoices.innerHTML = choices
    .map((c) => `<button class="quiz-choice-btn" data-qidx="${c.index}">${escapeHtml(c.name)}</button>`)
    .join('');

  el.quizChoices.querySelectorAll('.quiz-choice-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (quizState.answered) return;
      quizState.answered = true;
      quizState.total += 1;
      const chosen = parseInt(btn.dataset.qidx, 10);
      const isRight = chosen === target.index;
      if (isRight) {
        quizState.score += 1;
        btn.classList.add('correct');
        el.quizFeedback.textContent = `✓ Correct! That is ${target.name} (${target.emapaId || '#' + target.index}).`;
        el.quizFeedback.style.color = 'var(--emerald)';
      } else {
        btn.classList.add('wrong');
        el.quizChoices.querySelector(`[data-qidx="${target.index}"]`)?.classList.add('correct');
        el.quizFeedback.textContent = `✕ Not quite — the highlighted organ is ${target.name}.`;
        el.quizFeedback.style.color = 'var(--rose)';
      }
      el.quizScoreBadge.textContent = `Score: ${quizState.score} / ${quizState.total}`;
      sliceViewer.setDisplayOptions({ quizMaskLabels: false });
    });
  });
}

el.btnQuizMode.addEventListener('click', () => {
  quizState.active = !quizState.active;
  el.btnQuizMode.classList.toggle('active', quizState.active);
  el.quizBar.classList.toggle('hidden', !quizState.active);
  if (quizState.active) {
    quizState.score = 0;
    quizState.total = 0;
    el.quizScoreBadge.textContent = 'Score: 0 / 0';
    startQuizQuestion();
  } else {
    sliceViewer.setDisplayOptions({ quizMaskLabels: false });
  }
});
el.btnQuizNext.addEventListener('click', startQuizQuestion);
el.btnQuizClose.addEventListener('click', () => {
  quizState.active = false;
  el.btnQuizMode.classList.remove('active');
  el.quizBar.classList.add('hidden');
  sliceViewer.setDisplayOptions({ quizMaskLabels: false });
});

// Gene Expression Controls
el.btnSearchGene.addEventListener('click', () => runGlobalGeneSearch(el.geneSearchInput.value));
el.geneSearchInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') runGlobalGeneSearch(el.geneSearchInput.value);
});
el.btnSearchAnatomyGenes.addEventListener('click', () => runAnatomyGeneSearch(el.anatomyGeneInput.value));
el.anatomyGeneInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') runAnatomyGeneSearch(el.anatomyGeneInput.value);
});
document.querySelectorAll('#quickGeneChips .chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    el.geneSearchInput.value = chip.dataset.gene;
    runGlobalGeneSearch(chip.dataset.gene);
  });
});

// Zenodo Global Search Controls
el.btnSearchZenodo.addEventListener('click', () => runZenodoSearch(el.zenodoSearchInput.value));
el.zenodoSearchInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') runZenodoSearch(el.zenodoSearchInput.value);
});
document.querySelectorAll('#quickZenodoChips .chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    el.zenodoSearchInput.value = chip.dataset.zq;
    runZenodoSearch(chip.dataset.zq);
  });
});

// Refresh Catalog
el.btnRefreshCatalog.addEventListener('click', async () => {
  el.btnRefreshCatalog.disabled = true;
  el.btnRefreshCatalog.textContent = '↻ Syncing...';
  try {
    const resp = await fetch('/api/catalog/refresh', { method: 'POST' });
    if (resp.ok) {
      state.catalog = await resp.json();
      el.catalogCountBadge.textContent = String(state.catalog.totalItems || 0);
      renderStagePills();
      renderCatalogList();
      if (state.mode === 'hub') renderWholeMouseHub();
    }
  } finally {
    el.btnRefreshCatalog.disabled = false;
    el.btnRefreshCatalog.textContent = '↻ Sync';
  }
});

// Import Modal
function openImportModal() {
  el.importError.classList.add('hidden');
  el.importModal.classList.remove('hidden');
  el.importUrlInput.focus();
}
function closeImportModal() {
  el.importModal.classList.add('hidden');
}
el.btnOpenImport.addEventListener('click', openImportModal);
el.importBackdrop.addEventListener('click', closeImportModal);
el.importClose.addEventListener('click', closeImportModal);
el.importCancel.addEventListener('click', closeImportModal);
el.importSubmit.addEventListener('click', async () => {
  const url = el.importUrlInput.value.trim();
  if (!url) {
    el.importError.textContent = 'Please paste a DataShare URL or UUID.';
    el.importError.classList.remove('hidden');
    return;
  }
  el.importSubmit.disabled = true;
  el.importError.classList.add('hidden');
  try {
    const resp = await fetch('/api/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, includeNifti: el.importIncludeNifti.checked }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      el.importError.textContent = data.error || 'Import failed';
      el.importError.classList.remove('hidden');
      return;
    }
    closeImportModal();
    await openModel(data.uuid);
  } catch (err) {
    el.importError.textContent = err.message;
    el.importError.classList.remove('hidden');
  } finally {
    el.importSubmit.disabled = false;
  }
});

// =========================================================================
// Boot
// =========================================================================
async function boot() {
  try {
    const cat = await fetchCatalog();
    const urlParams = new URLSearchParams(window.location.search);
    const urlModel = urlParams.get('model');
    const urlCat = urlParams.get('cat');
    const urlSex = urlParams.get('sex');
    const urlLabels = urlParams.get('labels');
    if (urlModel) {
      const matched = (cat.items || []).find(
        (i) => i.uuid === urlModel || (i.emaId || '').toLowerCase() === urlModel.toLowerCase()
      );
      if (matched) {
        setMode(matched.uuid === DIGIMOUSE_UUID || matched.uuid === ALLEN_BRAIN_UUID ? 'split' : '3d');
        await openModel(matched.uuid);
        if (urlSex === 'female' && viewer3d.hasSexParts()) {
          viewer3d.setSexMode('female');
          if (el.btnSexToggle) {
            el.btnSexToggle.textContent = '♀ Female';
            el.btnSexToggle.classList.add('active');
          }
          renderAnatomyList();
        }
        if (urlCat) {
          state.anatomyFilterCat = urlCat;
          viewer3d.filterByCategory(urlCat);
          renderAnatomyCategoryChips();
          renderAnatomyList();
        }
        if (urlLabels === '1' || urlLabels === 'smart' || urlLabels === 'all') {
          const lm = urlLabels === 'all' ? 'all' : 'smart';
          viewer3d.setLabelMode(lm);
          if (el.btnToggle3DLabels) {
            el.btnToggle3DLabels.classList.add('active');
            el.btnToggle3DLabels.textContent = lm === 'all' ? '🏷️ Labels: ALL' : '🏷️ Labels: 360°';
          }
        }
        const urlCam = urlParams.get('cam');
        if (urlCam) {
          requestAnimationFrame(() => requestAnimationFrame(() => viewer3d.setCameraPreset(urlCam)));
        }
        return;
      }
    }
    // Open the 100% Smooth Unified Full-Body Mouse (EMA147+ — 232 smooth 3D parts) by default!
    const superM = (cat.items || []).find((i) => i.uuid === SUPER_MOUSE_UUID && i.cached);
    const digi = (cat.items || []).find((i) => i.uuid === DIGIMOUSE_UUID && i.cached);
    const whole146 = findItemByEma('EMA146');
    const whole147 = findItemByEma('EMA147');
    const featured = cat.featuredUuid || '431e48dd-d970-47e0-ac82-ea799dc90bf3';
    const initialUuid = (superM ? superM.uuid : null)
      || (digi ? digi.uuid : null)
      || (whole146 && whole146.cached ? whole146.uuid : null)
      || (whole147 && whole147.cached ? whole147.uuid : null)
      || (cat.items || []).find((i) => i.uuid === featured)?.uuid
      || (cat.items || []).find((i) => i.cached)?.uuid
      || cat.items?.[0]?.uuid;

    if (initialUuid === DIGIMOUSE_UUID || initialUuid === ALLEN_BRAIN_UUID) {
      setMode('split');
    } else {
      setMode('3d');
    }
    if (initialUuid) {
      await openModel(initialUuid);
    } else {
      setMode('hub');
    }
  } catch (err) {
    console.error('Boot error:', err);
    el.activeModelSubtitle.textContent = 'Connection error — check local server';
  }
}

boot();
