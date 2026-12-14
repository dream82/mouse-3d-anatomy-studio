import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

export class AnatomyViewer3D {
  constructor(container, callbacks = {}) {
    this.container = container;
    this.callbacks = callbacks;

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(42, 1, 0.05, 500);
    this.camera.position.set(11, 8, 13);

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      preserveDrawingBuffer: true,
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.localClippingEnabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;
    this.container.appendChild(this.renderer.domElement);

    // 2D Retina Overlay Canvas for 3D Floating Anatomical Pin Labels
    this.labelCanvas = document.createElement('canvas');
    this.labelCanvas.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:4;';
    this.container.appendChild(this.labelCanvas);
    this.labelCtx = this.labelCanvas.getContext('2d');
    this.labelMode = 'off'; // 'off' | 'smart' | 'all'
    this.show3DLabels = false;
    this.activeSex = 'male';
    this.landmarks = [];
    this.landmarkMeshes = [];
    this.landmarkGroup = null;
    this.showLandmarks = false;
    this.selectedLandmarkId = null;
    this._normTransform = null;

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.07;
    this.controls.minDistance = 1.2;
    this.controls.maxDistance = 80;
    this.controls.autoRotate = false;
    this.controls.autoRotateSpeed = 1.6;

    // Neutral clinical studio lighting (zero blue neon tint)
    const hemi = new THREE.HemisphereLight(0xf8fafc, 0x262a32, 0.98);
    this.scene.add(hemi);

    const key = new THREE.DirectionalLight(0xffffff, 1.32);
    key.position.set(14, 18, 16);
    this.scene.add(key);

    const rim = new THREE.DirectionalLight(0xe2e8f0, 0.65);
    rim.position.set(-16, 10, -14);
    this.scene.add(rim);

    const fill = new THREE.DirectionalLight(0xfef9f0, 0.42);
    fill.position.set(0, -14, 10);
    this.scene.add(fill);

    // Subtle neutral charcoal architectural scale grid
    this.grid = new THREE.GridHelper(14, 14, 0x2e3440, 0x1e222a);
    this.grid.position.y = -4.8;
    this.scene.add(this.grid);

    // Root group for the currently loaded model
    this.modelRoot = new THREE.Group();
    this.scene.add(this.modelRoot);

    this.partMap = new Map(); // id -> { meta, mesh, baseColor, basePos, explodeDir, userOpacity, visible }
    this.partList = [];
    this.pointCloud = null;
    this._loadToken = 0;

    this.selectedId = null;
    this.hoveredId = null;
    this.soloId = null;
    this.shellOpacity = 0.22;
    this.explodeAmount = 0;
    this.shadingMode = 'pbr';

    // Clipping / Dissection state
    this.clipAxis = 'none';
    this.clipFlip = false;
    this.clipValue = 0;
    this.clipPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 100);
    this.peeledIds = [];
    this.modelRadius = 5.0;

    // Picking
    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this.pointerDownPos = { x: 0, y: 0 };

    this._bindEvents();
    this.resize();
    this._animate();
  }

  _bindEvents() {
    const dom = this.renderer.domElement;

    this._resizeObserver = new ResizeObserver(() => this.resize());
    this._resizeObserver.observe(this.container);

    dom.addEventListener('pointermove', (e) => {
      const rect = dom.getBoundingClientRect();
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this._handleHover(e.clientX - rect.left, e.clientY - rect.top);
    });

    dom.addEventListener('pointerleave', () => {
      this._setHovered(null);
      if (this.callbacks.onHover) this.callbacks.onHover(null, 0, 0);
    });

    dom.addEventListener('pointerdown', (e) => {
      this.pointerDownPos = { x: e.clientX, y: e.clientY };
    });

    dom.addEventListener('pointerup', (e) => {
      const dx = e.clientX - this.pointerDownPos.x;
      const dy = e.clientY - this.pointerDownPos.y;
      if (Math.hypot(dx, dy) < 5 && e.button === 0) {
        const lmHit = this._pickLandmark();
        if (lmHit) {
          this.selectedLandmarkId = lmHit.id;
          if (this.callbacks.onLandmarkSelect) this.callbacks.onLandmarkSelect(lmHit);
          return;
        }
        const hit = this._pickPart();
        if (hit) {
          this.selectedLandmarkId = null;
          this.selectPart(hit.meta.id, true);
        }
      }
    });
  }

  resize() {
    const w = this.container.clientWidth || 640;
    const h = this.container.clientHeight || 480;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h, true);
    if (this.labelCanvas) {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.labelCanvas.width = Math.round(w * dpr);
      this.labelCanvas.height = Math.round(h * dpr);
      this.labelCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
  }

  _animate() {
    requestAnimationFrame(() => this._animate());
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    const hasLabels = this.labelMode !== 'off';
    const hasLms = this.showLandmarks && this.landmarkMeshes.length > 0;
    if (hasLabels || hasLms) {
      if (this.labelCtx) {
        const w = this.container.clientWidth || 640;
        const h = this.container.clientHeight || 480;
        this.labelCtx.clearRect(0, 0, w, h);
      }
      if (hasLabels) this._render3DLabels(true);
      if (hasLms) this._renderLandmarkLabels();
    }
  }

  hasLandmarks() {
    return this.landmarkMeshes.length > 0;
  }

  setShowLandmarks(enabled, focusSkull = false) {
    this.showLandmarks = Boolean(enabled) && this.landmarkMeshes.length > 0;
    if (this.landmarkGroup) {
      this.landmarkGroup.visible = this.showLandmarks;
    }
    if (!this.showLandmarks && !this.show3DLabels && this.labelCtx && this.labelCanvas) {
      this.labelCtx.clearRect(0, 0, this.labelCanvas.width, this.labelCanvas.height);
    }
    if (this.showLandmarks && focusSkull && this.landmarkMeshes.length > 0) {
      const box = new THREE.Box3();
      for (const m of this.landmarkMeshes) box.expandByPoint(m.position);
      const c = new THREE.Vector3();
      box.getCenter(c);
      this.controls.target.copy(c);
      this.camera.position.set(c.x + 2.4, c.y + 1.5, c.z - 2.3);
      this.controls.update();
    }
    return this.showLandmarks;
  }

  setLandmarks(landmarks) {
    if (this.landmarkGroup) {
      for (const m of this.landmarkMeshes) {
        m.geometry.dispose();
        m.material.dispose();
      }
      this.modelRoot.remove(this.landmarkGroup);
    }
    this.landmarks = Array.isArray(landmarks) ? landmarks : [];
    this.landmarkMeshes = [];
    this.landmarkGroup = new THREE.Group();
    this.landmarkGroup.visible = false;
    this.showLandmarks = false;
    this.selectedLandmarkId = null;

    if (!this.landmarks.length || !this._normTransform) return;
    const { displayRotation, center, scale } = this._normTransform;
    const xAxis = new THREE.Vector3(1, 0, 0);
    const yAxis = new THREE.Vector3(0, 1, 0);
    const zAxis = new THREE.Vector3(0, 0, 1);

    for (const lm of this.landmarks) {
      const p = new THREE.Vector3(lm.pos[0], lm.pos[1], lm.pos[2]);
      if (Array.isArray(displayRotation) && displayRotation.length === 3) {
        if (displayRotation[0]) p.applyAxisAngle(xAxis, displayRotation[0]);
        if (displayRotation[1]) p.applyAxisAngle(yAxis, displayRotation[1]);
        if (displayRotation[2]) p.applyAxisAngle(zAxis, displayRotation[2]);
      }
      p.sub(center).multiplyScalar(scale);

      const geom = new THREE.SphereGeometry(0.055, 12, 10);
      const col = new THREE.Color(lm.color || (lm.group === 'Mandibular' ? '#fb7185' : '#f59e0b'));
      const mat = new THREE.MeshStandardMaterial({
        color: col,
        emissive: col,
        emissiveIntensity: 0.65,
        roughness: 0.25,
        metalness: 0.1,
      });
      const sphere = new THREE.Mesh(geom, mat);
      sphere.position.copy(p);
      sphere.userData.landmark = lm;
      this.landmarkGroup.add(sphere);
      this.landmarkMeshes.push(sphere);
    }
    this.modelRoot.add(this.landmarkGroup);
  }

  _renderLandmarkLabels() {
    const ctx = this.labelCtx;
    if (!ctx || !this.landmarkMeshes.length) return;
    const w = this.container.clientWidth || 640;
    const h = this.container.clientHeight || 480;
    this.modelRoot.updateMatrixWorld();

    const wp = new THREE.Vector3();
    const proj = new THREE.Vector3();
    const drawn = [];
    ctx.font = '700 9.5px ui-monospace, SFMono-Regular, Menlo, monospace';
    ctx.textBaseline = 'middle';

    // Sort closest to camera first so front landmarks get priority
    const items = [];
    for (const mesh of this.landmarkMeshes) {
      mesh.getWorldPosition(wp);
      proj.copy(wp).project(this.camera);
      if (proj.z < -1 || proj.z > 1) continue;
      const sx = (proj.x * 0.5 + 0.5) * w;
      const sy = (-proj.y * 0.5 + 0.5) * h;
      if (sx < 8 || sx > w - 8 || sy < 8 || sy > h - 8) continue;
      items.push({ lm: mesh.userData.landmark, sx, sy, dist: wp.distanceTo(this.camera.position) });
    }
    items.sort((a, b) => a.dist - b.dist);

    for (const it of items) {
      const isSel = it.lm.id === this.selectedLandmarkId;
      const tag = it.lm.id;
      const tw = ctx.measureText(tag).width + 8;
      const bh = 14;
      const bx = it.sx + 6;
      const by = it.sy - bh / 2;
      // Avoid severe overlap unless selected
      if (!isSel && drawn.some((r) => !(bx + tw < r.x || bx > r.x + r.w || by + bh < r.y || by > r.y + r.h))) {
        // Still draw subtle pinpoint dot
        ctx.beginPath();
        ctx.arc(it.sx, it.sy, 3, 0, Math.PI * 2);
        ctx.fillStyle = it.lm.color || '#f59e0b';
        ctx.fill();
        continue;
      }
      drawn.push({ x: bx - 1, y: by - 1, w: tw + 2, h: bh + 2 });
      ctx.beginPath();
      ctx.arc(it.sx, it.sy, isSel ? 4.5 : 3.2, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? '#ffffff' : (it.lm.color || '#f59e0b');
      ctx.fill();

      ctx.fillStyle = isSel ? 'rgba(15,23,42,0.96)' : 'rgba(15,20,28,0.84)';
      ctx.strokeStyle = isSel ? '#ffffff' : (it.lm.color || '#f59e0b');
      ctx.lineWidth = isSel ? 1.4 : 0.9;
      this._drawRoundedRect(ctx, bx, by, tw, bh, 3);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = isSel ? '#ffffff' : (it.lm.group === 'Mandibular' ? '#fda4af' : '#fcd34d');
      ctx.fillText(tag, bx + 4, it.sy + 0.5);
    }

    // Compact legend banner at top
    const legend = `MORPHOPHEN CT Landmarks · 24 Cranial (LM1–LM24, Gold) · 11 Mandibular (M-LM1–M-LM11, Coral) · Click any pin to inspect`;
    ctx.font = '500 10.5px -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif';
    const lw = ctx.measureText(legend).width + 20;
    const lx = (w - lw) / 2;
    const ly = this.labelMode !== 'off' ? 38 : 12;
    ctx.fillStyle = 'rgba(20,23,29,0.90)';
    ctx.strokeStyle = 'rgba(245,158,11,0.45)';
    ctx.lineWidth = 1;
    this._drawRoundedRect(ctx, lx, ly, lw, 22, 3);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fef3c7';
    ctx.fillText(legend, lx + 10, ly + 11.5);
  }

  setLabelMode(mode) {
    this.labelMode = mode === 'all' ? 'all' : (mode === 'smart' ? 'smart' : 'off');
    this.show3DLabels = this.labelMode !== 'off';
    if (!this.show3DLabels && this.labelCtx && this.labelCanvas) {
      this.labelCtx.clearRect(0, 0, this.labelCanvas.width, this.labelCanvas.height);
    }
    return this.labelMode;
  }

  setShow3DLabels(enabled) {
    return this.setLabelMode(enabled ? 'smart' : 'off');
  }

  hasSexParts() {
    return this.partList.some((e) => e.meta.sex === 'male' || e.meta.sex === 'female');
  }

  setSexMode(sex) {
    this.activeSex = sex === 'female' ? 'female' : 'male';
    for (const entry of this.partList) {
      if (entry.meta.sex === 'male' || entry.meta.sex === 'female') {
        const match = entry.meta.sex === this.activeSex;
        entry.meta.defaultHidden = !match;
        entry.visible = match;
        entry.mesh.visible = match;
      }
    }
    return this.activeSex;
  }

  _drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
  }

  _render3DLabels(skipClear = false) {
    const ctx = this.labelCtx;
    if (!ctx) return;
    const w = this.container.clientWidth || 640;
    const h = this.container.clientHeight || 480;
    if (!skipClear) ctx.clearRect(0, 0, w, h);

    // Project EVERY visible non-shell part in O(1) using precomputed geometry boundingBox + world matrix
    this.modelRoot.updateMatrixWorld();
    const worldCenter = new THREE.Vector3();
    const proj = new THREE.Vector3();
    const camPos = this.camera.position;
    const onScreen = [];

    for (const entry of this.partList) {
      if (!entry.visible || entry.meta.isOuterShell) continue;
      const bb = entry.mesh.geometry.boundingBox;
      if (!bb || bb.isEmpty()) continue;
      bb.getCenter(worldCenter);
      worldCenter.applyMatrix4(entry.mesh.matrixWorld);
      const dist = camPos.distanceTo(worldCenter);
      proj.copy(worldCenter).project(this.camera);
      if (proj.z < -1 || proj.z > 1) continue;
      const sx = (proj.x * 0.5 + 0.5) * w;
      const sy = (-proj.y * 0.5 + 0.5) * h;
      if (sx < 8 || sx > w - 8 || sy < 16 || sy > h - 16) continue;
      onScreen.push({
        id: entry.meta.id,
        name: entry.meta.name || 'Structure',
        hex: entry.meta.hex || '#38bdf8',
        sx,
        sy,
        dist,
        selected: entry.meta.id === this.selectedId,
        hovered: entry.meta.id === this.hoveredId,
      });
    }
    if (!onScreen.length) return;

    // Sort dynamically by 3D distance to the camera (facing-you parts FIRST from ANY 360-degree angle!)
    onScreen.sort((a, b) => {
      if (a.selected !== b.selected) return a.selected ? -1 : 1;
      if (a.hovered !== b.hovered) return a.hovered ? -1 : 1;
      return a.dist - b.dist;
    });

    const isAllMode = this.labelMode === 'all';
    const marginTop = 44;
    const marginBot = h - 118;
    const availH = Math.max(120, marginBot - marginTop);
    const rowStep = isAllMode ? 17 : 20;
    const maxPerSide = Math.max(8, Math.floor(availH / rowStep));
    const maxMarginTotal = maxPerSide * 2;

    // Choose spatially well-distributed camera-facing parts across the ENTIRE visible mouse!
    // Multi-pass spatial grid sampling ensures head, chest, back, abdomen, forelimbs, hindlimbs & tail ALL get labeled from every 360° angle!
    const marginChosen = [];
    const chosenIds = new Set();

    // Always pin selected & hovered first
    for (const item of onScreen) {
      if ((item.selected || item.hovered) && !chosenIds.has(item.id)) {
        marginChosen.push(item);
        chosenIds.add(item.id);
      }
    }

    // Group remaining on-screen parts into an 8x6 screen grid over the visible mouse bounds
    let minSx = Infinity, maxSx = -Infinity, minSy = Infinity, maxSy = -Infinity;
    for (const it of onScreen) {
      if (it.sx < minSx) minSx = it.sx;
      if (it.sx > maxSx) maxSx = it.sx;
      if (it.sy < minSy) minSy = it.sy;
      if (it.sy > maxSy) maxSy = it.sy;
    }
    const spanX = Math.max(maxSx - minSx, 1);
    const spanY = Math.max(maxSy - minSy, 1);
    const gxN = 8, gyN = 6;
    const buckets = new Map();
    for (const item of onScreen) {
      if (chosenIds.has(item.id)) continue;
      const gx = Math.min(gxN - 1, Math.floor(((item.sx - minSx) / spanX) * gxN));
      const gy = Math.min(gyN - 1, Math.floor(((item.sy - minSy) / spanY) * gyN));
      const key = `${gx}_${gy}`;
      if (!buckets.has(key)) buckets.set(key, []);
      buckets.get(key).push(item); // Already sorted closest-to-camera first!
    }

    // Round-robin across ALL spatial buckets so every region of the visible mouse (front, back, limbs, tail) gets closest camera-facing labels!
    const bucketLists = Array.from(buckets.values());
    let round = 0;
    while (marginChosen.length < maxMarginTotal) {
      let addedAny = false;
      for (const bl of bucketLists) {
        if (marginChosen.length >= maxMarginTotal) break;
        if (round < bl.length) {
          const cand = bl[round];
          if (!chosenIds.has(cand.id)) {
            marginChosen.push(cand);
            chosenIds.add(cand.id);
            addedAny = true;
          }
        }
      }
      if (!addedAny) break;
      round++;
    }

    // Split chosen pins 50/50 symmetrically around the ACTUAL median X of visible parts
    const sortedByX = [...marginChosen].sort((a, b) => a.sx - b.sx);
    const half = Math.ceil(sortedByX.length / 2);
    const leftPins = sortedByX.slice(0, half);
    const rightPins = sortedByX.slice(half);

    let totalDrawn = marginChosen.length;

    // In 'all' mode, ALSO draw compact direct-on-organ floating tags for remaining visible parts!
    if (isAllMode && onScreen.length > marginChosen.length) {
      const remaining = onScreen.filter((it) => !chosenIds.has(it.id));
      const directCap = Math.min(remaining.length, 160);
      const placedBoxes = [];
      ctx.font = '600 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
      for (let i = 0; i < directCap; i++) {
        const p = remaining[i];
        const shortName = p.name.replace(/^(Left |Right )?(Forelimb|Hindlimb|Kidney|Brain|Heart): /i, (m, side) => (side ? side[0] + '.' : ''));
        const txt = shortName.length > 18 ? shortName.slice(0, 17) + '…' : shortName;
        const tw = ctx.measureText(txt).width;
        const bw = tw + 12;
        const bh = 14;
        // Keep clear of Left/Right margin columns & HUD dock
        if (p.sx < 165 || p.sx > w - 165 || p.sy < marginTop || p.sy > marginBot) continue;

        let bx = p.sx - bw / 2;
        let by = p.sy - bh - 4;
        // Try small vertical offsets if colliding with another direct tag
        let ok = false;
        for (const dy of [0, 16, -16, 30, -30]) {
          const ty = by + dy;
          if (ty < marginTop || ty + bh > marginBot) continue;
          let hit = false;
          for (const rb of placedBoxes) {
            if (bx < rb.x + rb.w + 2 && bx + bw + 2 > rb.x && ty < rb.y + rb.h + 1 && ty + bh + 1 > rb.y) {
              hit = true;
              break;
            }
          }
          if (!hit) {
            by = ty;
            ok = true;
            break;
          }
        }
        if (!ok) continue;
        placedBoxes.push({ x: bx, y: by, w: bw, h: bh });
        totalDrawn++;

        // Tiny pin dot + connector
        ctx.strokeStyle = 'rgba(148,163,184,0.5)';
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(p.sx, p.sy);
        ctx.lineTo(bx + bw / 2, by + bh / 2);
        ctx.stroke();

        ctx.fillStyle = p.hex;
        ctx.beginPath();
        ctx.arc(p.sx, p.sy, 2.2, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = 'rgba(15,23,42,0.82)';
        ctx.strokeStyle = 'rgba(148,163,184,0.35)';
        ctx.lineWidth = 0.8;
        this._drawRoundedRect(ctx, bx, by, bw, bh, 3.5);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = p.hex;
        ctx.beginPath();
        ctx.arc(bx + 5, by + bh / 2, 2.2, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = '#e2e8f0';
        ctx.textBaseline = 'middle';
        ctx.fillText(txt, bx + 10, by + bh / 2 + 0.5);
      }
    }

    // Draw Left & Right clean leader-line margin columns
    const bh = isAllMode ? 16 : 19;
    const fontSize = isAllMode ? 10 : 10.8;
    const drawSide = (pins, isLeft) => {
      pins.sort((a, b) => a.sy - b.sy);
      const placedY = [];
      for (let i = 0; i < pins.length; i++) {
        let py = Math.max(marginTop, Math.min(marginBot, pins[i].sy));
        if (i > 0 && py < placedY[i - 1] + rowStep) py = placedY[i - 1] + rowStep;
        placedY.push(py);
      }
      for (let i = pins.length - 1; i >= 0; i--) {
        if (placedY[i] > marginBot) placedY[i] = marginBot;
        if (i < pins.length - 1 && placedY[i] > placedY[i + 1] - rowStep) placedY[i] = placedY[i + 1] - rowStep;
      }

      ctx.font = `600 ${fontSize}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
      const maxChars = w < 780 ? 20 : 26;
      for (let i = 0; i < pins.length; i++) {
        const p = pins[i];
        const py = placedY[i];
        const label = p.name.length > maxChars ? p.name.slice(0, maxChars - 1) + '…' : p.name;
        const tw = ctx.measureText(label).width;
        const bw = tw + 20;
        const bx = isLeft ? 10 : w - 10 - bw;
        const by = py - bh / 2;
        const anchorX = isLeft ? bx + bw : bx;

        // Leader line (crisp architectural drafting style)
        ctx.strokeStyle = p.selected ? '#ffffff' : 'rgba(203,213,225,0.48)';
        ctx.lineWidth = p.selected ? 1.4 : 0.8;
        ctx.beginPath();
        ctx.moveTo(anchorX, py);
        ctx.lineTo(p.sx, p.sy);
        ctx.stroke();

        // Anchor dot on organ
        ctx.fillStyle = p.hex;
        ctx.beginPath();
        ctx.arc(p.sx, p.sy, 2.6, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#111418';
        ctx.lineWidth = 0.85;
        ctx.stroke();

        // Crisp rectangular drafting plate
        ctx.fillStyle = p.selected ? '#002147' : 'rgba(20,23,29,0.90)';
        ctx.strokeStyle = p.selected ? '#cbd5e1' : 'rgba(255,255,255,0.20)';
        ctx.lineWidth = 0.9;
        this._drawRoundedRect(ctx, bx, by, bw, bh, 2.5);
        ctx.fill();
        ctx.stroke();

        // Color dot inside pill
        ctx.fillStyle = p.hex;
        ctx.beginPath();
        ctx.arc(bx + 7.5, py, 2.6, 0, Math.PI * 2);
        ctx.fill();

        // Text
        ctx.fillStyle = '#f1f5f9';
        ctx.textBaseline = 'middle';
        ctx.fillText(label, bx + 14.5, py + 0.5);
      }
    };
    drawSide(leftPins, true);
    drawSide(rightPins, false);

    // Subtle scholarly status plate at top-center (zero emojis, zero neon)
    const statusText = isAllMode
      ? `Annotation Overlay · ${totalDrawn} of ${onScreen.length} visible structures labeled`
      : `360° Dynamic Labels · ${totalDrawn} of ${onScreen.length} facing camera`;
    ctx.font = '500 10.5px -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif';
    const stw = ctx.measureText(statusText).width + 20;
    const stx = (w - stw) / 2;
    ctx.fillStyle = 'rgba(20,23,29,0.88)';
    ctx.strokeStyle = 'rgba(255,255,255,0.18)';
    ctx.lineWidth = 0.9;
    this._drawRoundedRect(ctx, stx, 12, stw, 22, 3);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#e2e8f0';
    ctx.textBaseline = 'middle';
    ctx.fillText(statusText, stx + 10, 23.5);
  }

  clearModel() {
    this._loadToken += 1;
    for (const entry of this.partList) {
      entry.mesh.geometry.dispose();
      if (Array.isArray(entry.mesh.material)) {
        entry.mesh.material.forEach((m) => m.dispose());
      } else {
        entry.mesh.material.dispose();
      }
    }
    if (this.pointCloud) {
      this.pointCloud.geometry.dispose();
      this.pointCloud.material.dispose();
      this.pointCloud = null;
    }
    if (this.landmarkGroup) {
      for (const m of this.landmarkMeshes) {
        m.geometry.dispose();
        m.material.dispose();
      }
      this.landmarkGroup = null;
      this.landmarkMeshes = [];
      this.landmarks = [];
      this.showLandmarks = false;
      this.selectedLandmarkId = null;
    }
    this._normTransform = null;
    while (this.modelRoot.children.length > 0) {
      this.modelRoot.remove(this.modelRoot.children[0]);
    }
    this.partMap.clear();
    this.partList = [];
    this.selectedId = null;
    this.hoveredId = null;
    this.soloId = null;
    this.explodeAmount = 0;
    this.peeledIds = [];
    this.clipAxis = 'none';
    this.clipFlip = false;
  }

  async loadManifestMeshes(uuid, meshesMeta, onProgress, displayRotation = null, landmarks = null) {
    this.clearModel();
    const token = this._loadToken;
    if (!meshesMeta || meshesMeta.length === 0) {
      return { loaded: 0 };
    }

    const loader = new STLLoader();
    const total = meshesMeta.length;
    let completed = 0;

    // Load STL meshes in controlled batches for smooth UI (cancellable on model switch)
    const batchSize = 24;
    const loadedGeoms = new Array(total);

    for (let i = 0; i < total; i += batchSize) {
      if (token !== this._loadToken) return { loaded: 0, cancelled: true };
      const slice = meshesMeta.slice(i, i + batchSize);
      await Promise.all(
        slice.map(async (meta, offset) => {
          const url = `/api/models/${uuid}/files/${encodeURI(meta.file)}?v=29`;
          try {
            const geom = await loader.loadAsync(url);
            if (token !== this._loadToken) {
              geom.dispose();
              return;
            }
            if (Array.isArray(displayRotation) && displayRotation.length === 3) {
              const [rx, ry, rz] = displayRotation;
              if (rx) geom.rotateX(rx);
              if (ry) geom.rotateY(ry);
              if (rz) geom.rotateZ(rz);
            }
            geom.computeVertexNormals();
            geom.computeBoundingBox();
            loadedGeoms[i + offset] = geom;
          } catch (err) {
            console.warn('Failed to load STL:', meta.file, err);
            loadedGeoms[i + offset] = null;
          } finally {
            completed++;
            if (token === this._loadToken && onProgress) onProgress(completed, total, meta.name);
          }
        })
      );
    }
    if (token !== this._loadToken) {
      for (const g of loadedGeoms) if (g) g.dispose();
      return { loaded: 0, cancelled: true };
    }

    // Compute unified bounding box across all valid meshes
    const overallBox = new THREE.Box3();
    for (const g of loadedGeoms) {
      if (g && g.boundingBox && !g.boundingBox.isEmpty()) {
        overallBox.union(g.boundingBox);
      }
    }

    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    overallBox.getCenter(center);
    overallBox.getSize(size);
    const maxDim = Math.max(size.x, size.y, size.z, 1e-5);
    const scale = 8.5 / maxDim;
    this._normTransform = { displayRotation, center: center.clone(), scale };

    // Build Three.js meshes
    for (let i = 0; i < total; i++) {
      const geom = loadedGeoms[i];
      if (!geom) continue;
      const meta = meshesMeta[i];

      // Shift & scale geometry into unified normalized space
      geom.translate(-center.x, -center.y, -center.z);
      geom.scale(scale, scale, scale);
      geom.computeBoundingBox();
      geom.computeBoundingSphere();

      const partCenter = new THREE.Vector3();
      geom.boundingBox.getCenter(partCenter);
      const explodeDir = partCenter.clone();
      if (explodeDir.lengthSq() < 1e-4) {
        explodeDir.set(0, 1, 0);
      } else {
        explodeDir.normalize().multiplyScalar(Math.max(0.6, partCenter.length() * 0.85));
      }

      const color = new THREE.Color(meta.hex || '#38bdf8');
      const isShell = Boolean(meta.isOuterShell);
      const isKidneyCapsule = /^(left kidney|right kidney|metanephros)$/i.test((meta.name || '').trim())
        && meshesMeta.some((m) => /^(left |right )?kidney: /i.test(m.name || ''));
      const isBrainCapsule = /^brain \(adult mouse\)$/i.test((meta.name || '').trim())
        && meshesMeta.some((m) => (m.name || '').startsWith('Brain: '));
      const isHeartCapsule = /^heart$/i.test((meta.name || '').trim())
        && meshesMeta.some((m) => (m.name || '').startsWith('Heart: '));
      const isEyeOuter = /^((left|right) )?eye: (sclera|cornea)/i.test((meta.name || '').trim());
      const isTympanicBulla = /tympanic bulla & petrous/i.test((meta.name || '').trim());
      const isTranslucentOrgan = isKidneyCapsule || isBrainCapsule || isHeartCapsule || isEyeOuter || isTympanicBulla;
      const initOpacity = isShell ? this.shellOpacity : (isEyeOuter ? 0.36 : (isTympanicBulla ? 0.48 : (isTranslucentOrgan ? 0.28 : 1.0)));

      const mat = new THREE.MeshPhysicalMaterial({
        color,
        roughness: isShell ? 0.35 : 0.42,
        metalness: 0.04,
        clearcoat: isShell ? 0.25 : 0.15,
        transparent: initOpacity < 0.99,
        opacity: initOpacity,
        depthWrite: initOpacity >= 0.99,
        side: (isShell || isTranslucentOrgan) ? THREE.DoubleSide : THREE.FrontSide,
        clippingPlanes: [],
        clipShadows: true,
      });

      const mesh = new THREE.Mesh(geom, mat);
      mesh.userData.partId = meta.id;
      mesh.renderOrder = isShell ? 10 : (isTranslucentOrgan ? 5 : 1);
      const startVisible = !meta.defaultHidden;
      mesh.visible = startVisible;
      this.modelRoot.add(mesh);

      const entry = {
        meta,
        mesh,
        baseColor: color.clone(),
        explodeDir,
        userOpacity: initOpacity,
        visible: startVisible,
      };
      this.partMap.set(meta.id, entry);
      this.partList.push(entry);
    }

    // Position reference grid right below model & compute exact bounding sphere
    const finalBox = new THREE.Box3().setFromObject(this.modelRoot);
    const finalSphere = new THREE.Sphere();
    finalBox.getBoundingSphere(finalSphere);
    this.modelRadius = Math.max(finalSphere.radius, 2.5);
    this.grid.position.y = finalBox.min.y - 0.5;

    this.setLandmarks(landmarks || []);
    this.applyShadingMode(this.shadingMode);
    this.applyClipping();
    this.resize();
    this.setCameraPreset('iso');

    return { loaded: this.partList.length };
  }

  /**
   * 3D Volumetric Point-Cloud Builder for datasets that have NIfTI volumes
   * without pre-extracted STL meshes.
   */
  loadVolumePointCloud(refVol, anatVol, domains = []) {
    this.clearModel();
    if (!refVol) return { points: 0 };

    const { nx, ny, nz, data, minVal, maxVal, pixdim } = refVol;
    const anatData = anatVol ? anatVol.data : null;
    const domainColor = new Map();
    for (const d of domains) {
      domainColor.set(d.index, [d.color[0] / 255, d.color[1] / 255, d.color[2] / 255]);
    }

    // Stride to keep point count ~80k-140k for silky-smooth 60fps interaction
    const totalVoxels = nx * ny * nz;
    const stride = Math.max(1, Math.round(Math.cbrt(totalVoxels / 140000)));
    const threshold = minVal + (maxVal - minVal) * 0.14;

    const px = pixdim[0] || 1;
    const py = pixdim[1] || 1;
    const pz = pixdim[2] || 1;
    const maxExtent = Math.max(nx * px, ny * py, nz * pz, 1);
    const scale = 8.2 / maxExtent;

    const positions = [];
    const colors = [];

    for (let z = 0; z < nz; z += stride) {
      for (let y = 0; y < ny; y += stride) {
        for (let x = 0; x < nx; x += stride) {
          const idx = x + y * nx + z * nx * ny;
          const v = data[idx];
          const lbl = anatData ? anatData[idx] : 0;

          // Keep surface/high-intensity voxels or labeled anatomy voxels
          if (lbl > 0 || v > threshold) {
            // Simple surface thinning for dense regions: skip deep interior when neighbors are also filled
            if (x >= stride && x + stride < nx && y >= stride && y + stride < ny && z >= stride && z + stride < nz) {
              const n1 = data[(x - stride) + y * nx + z * nx * ny] > threshold;
              const n2 = data[(x + stride) + y * nx + z * nx * ny] > threshold;
              const n3 = data[x + (y - stride) * nx + z * nx * ny] > threshold;
              const n4 = data[x + (y + stride) * nx + z * nx * ny] > threshold;
              const n5 = data[x + y * nx + (z - stride) * nx * ny] > threshold;
              const n6 = data[x + y * nx + (z + stride) * nx * ny] > threshold;
              if (n1 && n2 && n3 && n4 && n5 && n6 && lbl === 0) continue;
            }

            positions.push(
              (x - nx * 0.5) * px * scale,
              (y - ny * 0.5) * py * scale,
              (z - nz * 0.5) * pz * scale
            );

            if (lbl > 0 && domainColor.has(lbl)) {
              const c = domainColor.get(lbl);
              colors.push(c[0], c[1], c[2]);
            } else {
              const norm = Math.min(1, Math.max(0, (v - minVal) / Math.max(1e-5, maxVal - minVal)));
              colors.push(0.25 + norm * 0.65, 0.55 + norm * 0.4, 0.85 + norm * 0.15);
            }
          }
        }
      }
    }

    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geom.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    geom.computeBoundingBox();

    const mat = new THREE.PointsMaterial({
      size: 0.085,
      vertexColors: true,
      transparent: true,
      opacity: 0.85,
      clippingPlanes: [],
    });

    this.pointCloud = new THREE.Points(geom, mat);
    this.modelRoot.add(this.pointCloud);
    if (geom.boundingBox && !geom.boundingBox.isEmpty()) {
      this.grid.position.y = geom.boundingBox.min.y - 0.5;
    }
    this.modelRadius = 5.0;
    this.applyClipping();
    this.setCameraPreset('iso');
    return { points: positions.length / 3 };
  }

  _pickPart() {
    const visibleMeshes = [];
    for (const entry of this.partList) {
      if (entry.mesh.visible && entry.mesh.material.opacity > 0.02) {
        visibleMeshes.push(entry.mesh);
      }
    }
    if (visibleMeshes.length === 0) return null;

    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObjects(visibleMeshes, false);
    if (hits.length === 0) return null;

    // Prefer picking internal structures over translucent outer shell when ray hits both
    for (const h of hits) {
      const entry = this.partMap.get(h.object.userData.partId);
      if (entry && (!entry.meta.isOuterShell || entry.userOpacity > 0.8)) {
        return entry;
      }
    }
    return this.partMap.get(hits[0].object.userData.partId) || null;
  }

  _pickLandmark() {
    if (!this.showLandmarks || !this.landmarkMeshes.length) return null;
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hits = this.raycaster.intersectObjects(this.landmarkMeshes, false);
    if (hits.length === 0) return null;
    return hits[0].object.userData.landmark || null;
  }

  _handleHover(clientX, clientY) {
    const lmHit = this._pickLandmark();
    if (lmHit) {
      this._setHovered(null);
      if (this.callbacks.onHover) {
        this.callbacks.onHover({
          name: `${lmHit.id} (${lmHit.group} CT Landmark)`,
          emapaId: lmHit.morphophen,
          category: 'skeletal',
          hex: lmHit.color,
        }, clientX, clientY);
      }
      return;
    }
    const hit = this._pickPart();
    const id = hit ? hit.meta.id : null;
    if (id !== this.hoveredId) {
      this._setHovered(id);
    }
    if (this.callbacks.onHover) {
      this.callbacks.onHover(hit ? hit.meta : null, clientX, clientY);
    }
  }

  _setHovered(id) {
    if (this.hoveredId && this.partMap.has(this.hoveredId)) {
      const prev = this.partMap.get(this.hoveredId);
      if (this.hoveredId !== this.selectedId) {
        prev.mesh.material.emissive.setHex(0x000000);
        prev.mesh.material.emissiveIntensity = 0;
      }
    }
    this.hoveredId = id;
    if (id && this.partMap.has(id)) {
      const cur = this.partMap.get(id);
      if (id !== this.selectedId) {
        cur.mesh.material.emissive.setHex(0x38bdf8);
        cur.mesh.material.emissiveIntensity = 0.28;
      }
    }
  }

  selectPart(id, notify = true) {
    if (this.selectedId && this.partMap.has(this.selectedId)) {
      const prev = this.partMap.get(this.selectedId);
      prev.mesh.material.emissive.setHex(0x000000);
      prev.mesh.material.emissiveIntensity = 0;
    }
    this.selectedId = id;
    let selectedMeta = null;
    if (id && this.partMap.has(id)) {
      const cur = this.partMap.get(id);
      cur.mesh.material.emissive.setHex(0x38bdf8);
      cur.mesh.material.emissiveIntensity = 0.55;
      selectedMeta = cur.meta;
    }
    if (notify && this.callbacks.onSelect) {
      this.callbacks.onSelect(selectedMeta, this.partMap.get(id) || null);
    }
  }

  selectByDomainIndex(domainIndex, notify = true) {
    for (const entry of this.partList) {
      if (entry.meta.index === domainIndex) {
        this.selectPart(entry.meta.id, notify);
        return entry.meta;
      }
    }
    return null;
  }

  setPartVisible(id, visible) {
    const entry = this.partMap.get(id);
    if (!entry) return;
    entry.visible = visible;
    entry.mesh.visible = visible;
  }

  setPartOpacity(id, opacity) {
    const entry = this.partMap.get(id);
    if (!entry) return;
    entry.userOpacity = opacity;
    this._applyEntryMaterial(entry);
  }

  setShellOpacity(opacity) {
    this.shellOpacity = opacity;
    for (const entry of this.partList) {
      if (entry.meta.isOuterShell && !entry.meta.defaultHidden) {
        entry.userOpacity = opacity;
        entry.visible = opacity > 0.005;
        entry.mesh.visible = entry.visible;
        this._applyEntryMaterial(entry);
      }
    }
  }

  setSolo(id) {
    this.soloId = id;
    for (const entry of this.partList) {
      if (!id) {
        if (entry.meta.defaultHidden) {
          entry.visible = false;
        } else {
          entry.visible = entry.meta.isOuterShell ? this.shellOpacity > 0.005 : true;
        }
      } else {
        entry.visible = entry.meta.id === id;
      }
      entry.mesh.visible = entry.visible;
    }
  }

  setAllVisible(visible) {
    this.soloId = null;
    for (const entry of this.partList) {
      const show = visible ? !entry.meta.defaultHidden : false;
      entry.visible = show;
      entry.mesh.visible = show;
    }
  }

  filterByCategory(category) {
    this.soloId = null;
    for (const entry of this.partList) {
      let show;
      if (category === 'all') {
        show = !entry.meta.defaultHidden;
      } else {
        const isMainShell = entry.meta.isOuterShell && !entry.meta.defaultHidden;
        show = entry.meta.category === category || (isMainShell && this.shellOpacity > 0.005);
      }
      entry.visible = show;
      entry.mesh.visible = show;
    }
  }

  filterByPredicate(predicateFn, keepOuterShell = true, autoZoom = true) {
    this.soloId = null;
    const matchedBox = new THREE.Box3();
    let matchedCount = 0;
    for (const entry of this.partList) {
      const isMainShell = entry.meta.isOuterShell && !entry.meta.defaultHidden;
      const matched = predicateFn(entry.meta);
      const show = matched || (keepOuterShell && isMainShell && this.shellOpacity > 0.005);
      entry.visible = show;
      entry.mesh.visible = show;
      if (matched && !entry.meta.isOuterShell) {
        matchedBox.union(new THREE.Box3().setFromObject(entry.mesh));
        matchedCount++;
      }
    }
    if (autoZoom && matchedCount > 0 && !matchedBox.isEmpty()) {
      const c = new THREE.Vector3();
      const s = new THREE.Vector3();
      matchedBox.getCenter(c);
      matchedBox.getSize(s);
      const dist = Math.max(s.length() * 1.45, 2.8);
      this.controls.target.copy(c);
      const dir = this.camera.position.clone().sub(c).normalize();
      if (dir.lengthSq() < 0.01) dir.set(0.68, 0.42, 0.62).normalize();
      this.camera.position.copy(c).add(dir.multiplyScalar(dist));
      this.controls.update();
    }
    return matchedCount;
  }

  setExplode(amount) {
    this.explodeAmount = amount;
    for (const entry of this.partList) {
      if (entry.meta.isOuterShell) {
        entry.mesh.position.set(0, 0, 0);
      } else {
        entry.mesh.position.copy(entry.explodeDir).multiplyScalar(amount * 2.4);
      }
    }
  }

  setClipping(axis, normValue, flip = this.clipFlip) {
    this.clipAxis = axis;
    this.clipFlip = Boolean(flip);
    this.clipValue = normValue;
    const sign = this.clipFlip ? 1 : -1;
    const dist = normValue * (this.modelRadius * 1.15);
    if (axis === 'x') this.clipPlane.set(new THREE.Vector3(sign, 0, 0), -sign * dist);
    else if (axis === 'y') this.clipPlane.set(new THREE.Vector3(0, sign, 0), -sign * dist);
    else if (axis === 'z') this.clipPlane.set(new THREE.Vector3(0, 0, sign), -sign * dist);
    this.applyClipping();
  }

  flipClipping() {
    this.clipFlip = !this.clipFlip;
    if (this.clipAxis !== 'none') {
      this.setClipping(this.clipAxis, this.clipValue, this.clipFlip);
    }
    return this.clipFlip;
  }

  /**
   * Slice right through the center of a selected organ (or the whole model) and zoom inside.
   */
  dissectOpen(partId = null) {
    let center = new THREE.Vector3(0, 0, 0);
    let span = this.modelRadius * 2;

    if (partId && this.partMap.has(partId)) {
      const entry = this.partMap.get(partId);
      const box = new THREE.Box3().setFromObject(entry.mesh);
      box.getCenter(center);
      const sz = new THREE.Vector3();
      box.getSize(sz);
      span = Math.max(sz.length(), 1.2);
    }

    // Cut along Z right through the organ's center so front half opens cleanly toward camera
    this.clipAxis = 'z';
    this.clipFlip = false;
    const normVal = Math.max(-1, Math.min(1, center.z / Math.max(0.01, this.modelRadius * 1.15)));
    this.setClipping('z', normVal, false);

    // Position camera looking straight into the freshly cut open interior
    this.controls.target.copy(center);
    const camDist = Math.max(span * 1.65, 2.6);
    this.camera.position.set(center.x + camDist * 0.22, center.y + camDist * 0.16, center.z + camDist);
    this.camera.lookAt(center);
    this.controls.update();

    return { axis: 'z', normVal };
  }

  /**
   * Peel away the largest currently visible outer mesh one layer at a time so you can look inside.
   */
  peelOuterLayer() {
    let largest = null;
    let maxVol = -1;
    for (const entry of this.partList) {
      if (!entry.visible) continue;
      const box = new THREE.Box3().setFromObject(entry.mesh);
      const sz = new THREE.Vector3();
      box.getSize(sz);
      const vol = sz.x * sz.y * sz.z;
      // Strongly prefer outer shell first, then largest enclosing volume
      const score = entry.meta.isOuterShell ? vol * 1000 + 1e9 : vol;
      if (score > maxVol) {
        maxVol = score;
        largest = entry;
      }
    }
    if (!largest) return null;
    largest.visible = false;
    largest.mesh.visible = false;
    this.peeledIds.push(largest.meta.id);
    return largest.meta;
  }

  restorePeeledLayers() {
    while (this.peeledIds.length > 0) {
      const id = this.peeledIds.pop();
      const entry = this.partMap.get(id);
      if (entry) {
        entry.visible = true;
        entry.mesh.visible = true;
      }
    }
  }

  applyClipping() {
    const isClipping = this.clipAxis !== 'none';
    const planes = isClipping ? [this.clipPlane] : [];
    for (const entry of this.partList) {
      entry.mesh.material.clippingPlanes = planes;
      // Render interior walls double-sided whenever slicing open an organ!
      if (this.shadingMode === 'pbr') {
        entry.mesh.material.side = (isClipping || entry.meta.isOuterShell) ? THREE.DoubleSide : THREE.FrontSide;
      }
      entry.mesh.material.needsUpdate = true;
    }
    if (this.pointCloud) {
      this.pointCloud.material.clippingPlanes = planes;
      this.pointCloud.material.needsUpdate = true;
    }
  }

  applyShadingMode(mode) {
    this.shadingMode = mode;
    for (const entry of this.partList) {
      this._applyEntryMaterial(entry);
    }
  }

  _applyEntryMaterial(entry) {
    const mat = entry.mesh.material;
    if (this.shadingMode === 'wireframe') {
      mat.wireframe = true;
      mat.opacity = Math.max(0.35, entry.userOpacity);
      mat.transparent = mat.opacity < 0.99;
      mat.depthWrite = true;
    } else if (this.shadingMode === 'xray') {
      mat.wireframe = false;
      mat.opacity = entry.meta.isOuterShell ? 0.1 : Math.min(0.45, entry.userOpacity);
      mat.transparent = true;
      mat.depthWrite = false;
      mat.side = THREE.DoubleSide;
    } else {
      mat.wireframe = false;
      mat.opacity = entry.userOpacity;
      mat.transparent = entry.userOpacity < 0.99;
      mat.depthWrite = entry.userOpacity >= 0.99;
      mat.side = (entry.meta.isOuterShell || this.clipAxis !== 'none') ? THREE.DoubleSide : THREE.FrontSide;
    }
    mat.needsUpdate = true;
  }

  focusPart(id) {
    const entry = this.partMap.get(id);
    if (!entry) return;
    const box = new THREE.Box3().setFromObject(entry.mesh);
    const c = new THREE.Vector3();
    const s = new THREE.Vector3();
    box.getCenter(c);
    box.getSize(s);
    const dist = Math.max(s.length() * 2.2, 2.2);
    this.controls.target.copy(c);
    const dir = this.camera.position.clone().sub(c).normalize();
    if (dir.lengthSq() < 0.01) dir.set(1, 0.7, 1).normalize();
    this.camera.position.copy(c).add(dir.multiplyScalar(dist));
    this.controls.update();
  }

  setCameraPreset(preset) {
    const fovRad = THREE.MathUtils.degToRad(this.camera.fov);
    const fitDist = (this.modelRadius / Math.sin(fovRad / 2)) * 1.08;
    const d = Math.max(fitDist, 6.0);
    this.controls.target.set(0, 0, 0);
    if (preset === 'front') this.camera.position.set(0, 0, d);
    else if (preset === 'back') this.camera.position.set(-d * 0.68, d * 0.45, -d * 0.62);
    else if (preset === 'side') this.camera.position.set(d, 0, 0);
    else if (preset === 'top') this.camera.position.set(0, d, 0.01);
    else if (preset === 'bottom') this.camera.position.set(0, -d, 0.01);
    else this.camera.position.set(d * 0.68, d * 0.42, d * 0.62);
    this.camera.lookAt(0, 0, 0);
    this.controls.update();
  }

  setAutoRotate(enabled) {
    this.controls.autoRotate = enabled;
  }

  /**
   * Load multiple models together onto a single unified 3D stage (e.g., Whole Mouse + Forelimb + Hindlimb).
   * Each item in `specs`: { uuid, label, meshes, offsetX, scaleTarget }
   */
  async loadMultiModelAssembly(specs, onProgress) {
    this.clearModel();
    const loader = new STLLoader();
    const totalMeshes = specs.reduce((acc, s) => acc + (s.meshes?.length || 0), 0);
    if (totalMeshes === 0) return { loaded: 0 };

    let completed = 0;

    for (let sIdx = 0; sIdx < specs.length; sIdx++) {
      const spec = specs[sIdx];
      const meshesMeta = spec.meshes || [];
      if (meshesMeta.length === 0) continue;

      const loadedGeoms = new Array(meshesMeta.length);
      const batchSize = 8;

      for (let i = 0; i < meshesMeta.length; i += batchSize) {
        const slice = meshesMeta.slice(i, i + batchSize);
        await Promise.all(
          slice.map(async (meta, offset) => {
            const url = `/api/models/${spec.uuid}/files/${encodeURI(meta.file)}`;
            try {
              const geom = await loader.loadAsync(url);
              geom.computeVertexNormals();
              geom.computeBoundingBox();
              loadedGeoms[i + offset] = geom;
            } catch (err) {
              loadedGeoms[i + offset] = null;
            } finally {
              completed++;
              if (onProgress) onProgress(completed, totalMeshes, `${spec.label}: ${meta.name}`);
            }
          })
        );
      }

      const overallBox = new THREE.Box3();
      for (const g of loadedGeoms) {
        if (g && g.boundingBox && !g.boundingBox.isEmpty()) overallBox.union(g.boundingBox);
      }
      const center = new THREE.Vector3();
      const size = new THREE.Vector3();
      overallBox.getCenter(center);
      overallBox.getSize(size);
      const maxDim = Math.max(size.x, size.y, size.z, 1e-5);
      const scale = (spec.scaleTarget || 6.5) / maxDim;

      const subGroup = new THREE.Group();
      subGroup.position.set(spec.offsetX || 0, spec.offsetY || 0, spec.offsetZ || 0);
      this.modelRoot.add(subGroup);

      for (let i = 0; i < meshesMeta.length; i++) {
        const geom = loadedGeoms[i];
        if (!geom) continue;
        const origMeta = meshesMeta[i];
        const partId = `${spec.uuid.slice(0, 6)}_${origMeta.id}`;
        const meta = {
          ...origMeta,
          id: partId,
          assemblyGroup: spec.label,
          name: `${origMeta.name} [${spec.label}]`,
        };

        geom.translate(-center.x, -center.y, -center.z);
        geom.scale(scale, scale, scale);
        geom.computeBoundingBox();
        geom.computeBoundingSphere();

        const partCenter = new THREE.Vector3();
        geom.boundingBox.getCenter(partCenter);
        const explodeDir = partCenter.clone();
        if (explodeDir.lengthSq() < 1e-4) explodeDir.set(0, 1, 0);
        else explodeDir.normalize().multiplyScalar(Math.max(0.5, partCenter.length() * 0.8));

        const color = new THREE.Color(meta.hex || '#38bdf8');
        const isShell = Boolean(meta.isOuterShell);
        const initOpacity = isShell ? this.shellOpacity : 1.0;

        const mat = new THREE.MeshPhysicalMaterial({
          color,
          roughness: isShell ? 0.35 : 0.42,
          metalness: 0.04,
          clearcoat: isShell ? 0.25 : 0.15,
          transparent: initOpacity < 0.99,
          opacity: initOpacity,
          depthWrite: initOpacity >= 0.99,
          side: isShell ? THREE.DoubleSide : THREE.FrontSide,
          clippingPlanes: [],
          clipShadows: true,
        });

        const mesh = new THREE.Mesh(geom, mat);
        mesh.userData.partId = partId;
        mesh.renderOrder = isShell ? 10 : 1;
        subGroup.add(mesh);

        const entry = {
          meta,
          mesh,
          baseColor: color.clone(),
          explodeDir,
          userOpacity: initOpacity,
          visible: true,
        };
        this.partMap.set(partId, entry);
        this.partList.push(entry);
      }
    }

    const finalBox = new THREE.Box3().setFromObject(this.modelRoot);
    const finalCenter = new THREE.Vector3();
    finalBox.getCenter(finalCenter);
    // Re-center whole assembly around (0,0,0)
    this.modelRoot.children.forEach((child) => {
      child.position.sub(finalCenter);
    });
    const centeredBox = new THREE.Box3().setFromObject(this.modelRoot);
    const finalSphere = new THREE.Sphere();
    centeredBox.getBoundingSphere(finalSphere);
    this.modelRadius = Math.max(finalSphere.radius, 4.5);
    this.grid.position.y = centeredBox.min.y - 0.5;

    this.setLandmarks(landmarks || []);
    this.applyShadingMode(this.shadingMode);
    this.applyClipping();
    this.resize();
    this.setCameraPreset('front');
    return { loaded: this.partList.length };
  }

  exportGLB(filename = 'emouseatlas_3d.glb') {
    return new Promise((resolve, reject) => {
      const exporter = new GLTFExporter();
      exporter.parse(
        this.modelRoot,
        (result) => {
          const blob = new Blob([result], { type: 'model/gltf-binary' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = filename;
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 4000);
          resolve(true);
        },
        (err) => reject(err),
        { binary: true }
      );
    });
  }

  capturePNG() {
    this.renderer.render(this.scene, this.camera);
    return this.renderer.domElement.toDataURL('image/png');
  }
}
