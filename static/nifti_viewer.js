/**
 * Pure JavaScript NIfTI-1 binary parser & clinical multi-planar CT/Atlas viewer
 * Features:
 *  - Axial (Transverse), Coronal (Dorsal), and Sagittal synchronized 3-plane rendering
 *  - Automatic per-organ 3D centroid computation for instant "Jump CT to Organ"
 *  - Live IMAIOS-style anatomical leader-line callout labels drawn directly on slices
 *  - Clinical CT Window presets (Default, Soft Tissue, Bone, Lung, High Contrast)
 *  - Cine auto-scroll playback, single-plane maximize, and hover/click organ sync
 */

async function maybeGunzip(arrayBuffer) {
  const bytes = new Uint8Array(arrayBuffer);
  if (bytes.length >= 2 && bytes[0] === 0x1f && bytes[1] === 0x8b) {
    if (typeof DecompressionStream === 'undefined') {
      throw new Error('Browser does not support DecompressionStream for .nii.gz');
    }
    const ds = new DecompressionStream('gzip');
    const stream = new Blob([arrayBuffer]).stream().pipeThrough(ds);
    return await new Response(stream).arrayBuffer();
  }
  return arrayBuffer;
}

export async function parseNiftiBuffer(rawBuffer) {
  const buffer = await maybeGunzip(rawBuffer);
  const view = new DataView(buffer);

  let littleEndian = true;
  if (view.getInt32(0, true) === 348) {
    littleEndian = true;
  } else if (view.getInt32(0, false) === 348) {
    littleEndian = false;
  } else {
    throw new Error('Invalid NIfTI-1 header (sizeof_hdr != 348)');
  }

  const ndim = view.getInt16(40, littleEndian);
  const nx = Math.max(1, view.getInt16(42, littleEndian));
  const ny = Math.max(1, view.getInt16(44, littleEndian));
  const nz = Math.max(1, view.getInt16(46, littleEndian));

  const datatype = view.getInt16(70, littleEndian);
  const bitpix = view.getInt16(72, littleEndian);

  const px = Math.abs(view.getFloat32(80, littleEndian)) || 1;
  const py = Math.abs(view.getFloat32(84, littleEndian)) || 1;
  const pz = Math.abs(view.getFloat32(88, littleEndian)) || 1;

  let voxOffset = Math.floor(view.getFloat32(108, littleEndian));
  if (voxOffset < 348) voxOffset = 352;

  let sclSlope = view.getFloat32(112, littleEndian);
  let sclInter = view.getFloat32(116, littleEndian);
  if (!Number.isFinite(sclSlope) || sclSlope === 0) sclSlope = 1;
  if (!Number.isFinite(sclInter)) sclInter = 0;

  const count = nx * ny * nz;
  let data;

  if (littleEndian) {
    switch (datatype) {
      case 2: data = new Uint8Array(buffer, voxOffset, count); break;
      case 4: data = new Int16Array(buffer, voxOffset, count); break;
      case 8: data = new Int32Array(buffer, voxOffset, count); break;
      case 16: data = new Float32Array(buffer, voxOffset, count); break;
      case 64: data = new Float64Array(buffer, voxOffset, count); break;
      case 256: data = new Int8Array(buffer, voxOffset, count); break;
      case 512: data = new Uint16Array(buffer, voxOffset, count); break;
      case 768: data = new Uint32Array(buffer, voxOffset, count); break;
      default: throw new Error(`Unsupported NIfTI datatype code: ${datatype}`);
    }
  } else {
    data = new Float32Array(count);
    const bytesPerVoxel = Math.max(1, bitpix / 8);
    for (let i = 0; i < count; i++) {
      const off = voxOffset + i * bytesPerVoxel;
      if (datatype === 2) data[i] = view.getUint8(off);
      else if (datatype === 4) data[i] = view.getInt16(off, false);
      else if (datatype === 512) data[i] = view.getUint16(off, false);
      else if (datatype === 8) data[i] = view.getInt32(off, false);
      else if (datatype === 16) data[i] = view.getFloat32(off, false);
      else if (datatype === 64) data[i] = view.getFloat64(off, false);
      else data[i] = view.getUint8(off);
    }
  }

  const sampleStep = Math.max(1, Math.floor(count / 80000));
  const samples = [];
  let minVal = Infinity;
  let maxVal = -Infinity;
  for (let i = 0; i < count; i += sampleStep) {
    const v = data[i];
    if (v < minVal) minVal = v;
    if (v > maxVal) maxVal = v;
    if (v !== 0) samples.push(v);
  }
  samples.sort((a, b) => a - b);
  const pLow = samples.length > 20 ? samples[Math.floor(samples.length * 0.01)] : minVal;
  const pHigh = samples.length > 20 ? samples[Math.floor(samples.length * 0.995)] : maxVal;

  return {
    ndim,
    nx,
    ny,
    nz,
    datatype,
    pixdim: [px, py, pz],
    sclSlope,
    sclInter,
    data,
    minVal: Number.isFinite(minVal) ? minVal : 0,
    maxVal: Number.isFinite(maxVal) ? maxVal : 255,
    winMin: Number.isFinite(pLow) ? pLow : 0,
    winMax: Number.isFinite(pHigh) && pHigh > pLow ? pHigh : Math.max(1, maxVal),
  };
}

export class NiftiSliceViewer {
  constructor(elements, callbacks = {}) {
    this.els = elements;
    this.callbacks = callbacks;

    this.refVol = null;
    this.anatVol = null;
    this.domainMap = new Map();       // index -> domain meta
    this.domainCentroids = new Map(); // index -> { x, y, z, count }

    this.x = 0;
    this.y = 0;
    this.z = 0;

    this.showAnatomy = true;
    this.showLabels = true;
    this.showCrosshair = true;
    this.quizMaskLabels = false; // Hide text names during Quiz Mode
    this.overlayOpacity = 0.45;
    this.brightness = 0;
    this.contrast = 1.2;
    this.windowPreset = 'default';
    this.highlightIndex = null;
    this.hoverDomainIndex = null;

    this._cineTimer = null;
    this._cinePlane = 'coronal';

    // Offscreen pixel buffers so crisp HiDPI leader-line labels can be drawn cleanly on top
    this._offscreens = {
      axial: document.createElement('canvas'),
      coronal: document.createElement('canvas'),
      sagittal: document.createElement('canvas'),
    };

    this._bindEvents();
  }

  _bindEvents() {
    const bindPlane = (canvas, slider, plane) => {
      slider.addEventListener('input', () => {
        const val = parseInt(slider.value, 10);
        if (plane === 'axial') this.z = val;
        else if (plane === 'coronal') this.y = val;
        else if (plane === 'sagittal') this.x = val;
        this.renderAll();
      });

      canvas.addEventListener('wheel', (e) => {
        if (!this.refVol) return;
        e.preventDefault();
        const delta = e.deltaY > 0 ? 1 : -1;
        if (plane === 'axial') this.z = this._clamp(this.z + delta, 0, this.refVol.nz - 1);
        else if (plane === 'coronal') this.y = this._clamp(this.y + delta, 0, this.refVol.ny - 1);
        else if (plane === 'sagittal') this.x = this._clamp(this.x + delta, 0, this.refVol.nx - 1);
        this._syncSliders();
        this.renderAll();
      }, { passive: false });

      let dragging = false;
      const updateFromPointer = (e, isClick = false) => {
        if (!this.refVol) return;
        const rect = canvas.getBoundingClientRect();
        const padInfo = canvas._imgRect || { x: 0, y: 0, w: rect.width, h: rect.height, vw: 1, vh: 1 };
        const mx = (e.clientX - rect.left) * (canvas.width / Math.max(1, rect.width));
        const my = (e.clientY - rect.top) * (canvas.height / Math.max(1, rect.height));
        const u = Math.max(0, Math.min(1, (mx - padInfo.x) / Math.max(1, padInfo.w)));
        const v = Math.max(0, Math.min(1, (my - padInfo.y) / Math.max(1, padInfo.h)));
        const px = Math.min(padInfo.vw - 1, Math.floor(u * padInfo.vw));
        const py = Math.min(padInfo.vh - 1, Math.floor(v * padInfo.vh));

        let vx = this.x;
        let vy = this.y;
        let vz = this.z;

        if (plane === 'axial') {
          vx = px;
          vy = this.refVol.ny - 1 - py;
        } else if (plane === 'coronal') {
          vx = px;
          vz = this.refVol.nz - 1 - py;
        } else if (plane === 'sagittal') {
          vy = px;
          vz = this.refVol.nz - 1 - py;
        }

        this._reportVoxel(vx, vy, vz);

        if (this.anatVol) {
          const idx = vx + vy * this.anatVol.nx + vz * this.anatVol.nx * this.anatVol.ny;
          const lbl = this.anatVol.data[idx] || 0;
          if (lbl !== this.hoverDomainIndex) {
            this.hoverDomainIndex = lbl > 0 ? lbl : null;
            if (!dragging) this.renderAll();
          }
        }

        if (dragging || isClick) {
          this.x = this._clamp(vx, 0, this.refVol.nx - 1);
          this.y = this._clamp(vy, 0, this.refVol.ny - 1);
          this.z = this._clamp(vz, 0, this.refVol.nz - 1);
          this._syncSliders();
          this.renderAll();

          if (isClick && this.anatVol && this.callbacks.onDomainClick) {
            const idx = this.x + this.y * this.anatVol.nx + this.z * this.anatVol.nx * this.anatVol.ny;
            const domIdx = this.anatVol.data[idx];
            if (domIdx > 0) {
              this.callbacks.onDomainClick(domIdx);
            }
          }
        }
      };

      canvas.addEventListener('pointerdown', (e) => {
        dragging = true;
        updateFromPointer(e, true);
      });
      window.addEventListener('pointerup', () => {
        dragging = false;
      });
      canvas.addEventListener('pointermove', (e) => updateFromPointer(e, false));
      canvas.addEventListener('pointerleave', () => {
        if (this.hoverDomainIndex !== null) {
          this.hoverDomainIndex = null;
          this.renderAll();
        }
      });
    };

    bindPlane(this.els.canvasAxial, this.els.sliderAxial, 'axial');
    bindPlane(this.els.canvasCoronal, this.els.sliderCoronal, 'coronal');
    bindPlane(this.els.canvasSagittal, this.els.sliderSagittal, 'sagittal');

    window.addEventListener('resize', () => {
      if (this.refVol) this.renderAll();
    });
  }

  _clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  stopCine() {
    if (this._cineTimer) {
      clearInterval(this._cineTimer);
      this._cineTimer = null;
    }
  }

  toggleCine(plane = 'coronal') {
    if (this._cineTimer) {
      this.stopCine();
      return false;
    }
    if (!this.refVol) return false;
    this._cinePlane = plane;
    this._cineTimer = setInterval(() => {
      if (!this.refVol) return this.stopCine();
      if (this._cinePlane === 'axial') {
        this.z = (this.z + 1) % this.refVol.nz;
      } else if (this._cinePlane === 'coronal') {
        this.y = (this.y + 2) % this.refVol.ny;
      } else {
        this.x = (this.x + 1) % this.refVol.nx;
      }
      this._syncSliders();
      this.renderAll();
    }, 65);
    return true;
  }

  clear() {
    this.stopCine();
    this.refVol = null;
    this.anatVol = null;
    this.domainMap.clear();
    this.domainCentroids.clear();
    this.highlightIndex = null;
    this.hoverDomainIndex = null;
    for (const c of [this.els.canvasAxial, this.els.canvasCoronal, this.els.canvasSagittal]) {
      const ctx = c.getContext('2d');
      ctx.clearRect(0, 0, c.width, c.height);
    }
    this.els.dimsBadge.textContent = 'Not loaded';
    this.els.readout.textContent = 'No NIfTI volume loaded.';
  }

  setVolumes(refVol, anatVol, domains = []) {
    this.stopCine();
    this.refVol = refVol;
    this.anatVol = anatVol;
    this.domainMap.clear();
    this.domainCentroids.clear();
    for (const d of domains) {
      this.domainMap.set(d.index, d);
    }

    if (!refVol) {
      this.clear();
      return;
    }

    this._computeDomainCentroids();

    this.x = Math.floor(refVol.nx / 2);
    this.y = Math.floor(refVol.ny / 2);
    this.z = Math.floor(refVol.nz / 2);

    this.els.sliderSagittal.max = Math.max(0, refVol.nx - 1);
    this.els.sliderCoronal.max = Math.max(0, refVol.ny - 1);
    this.els.sliderAxial.max = Math.max(0, refVol.nz - 1);
    this._syncSliders();

    this.els.dimsBadge.textContent = `${refVol.nx} × ${refVol.ny} × ${refVol.nz} CT`;
    this.renderAll();
    this._reportVoxel(this.x, this.y, this.z);
  }

  _computeDomainCentroids() {
    if (!this.anatVol) return;
    const { nx, ny, nz, data } = this.anatVol;
    const sums = new Map();
    const stride = 2; // Fast 2-voxel stride centroid computation
    const sliceStride = nx * ny;
    for (let z = 0; z < nz; z += stride) {
      const zOff = z * sliceStride;
      for (let y = 0; y < ny; y += stride) {
        const yOff = zOff + y * nx;
        for (let x = 0; x < nx; x += stride) {
          const lbl = data[yOff + x];
          if (lbl > 0) {
            let acc = sums.get(lbl);
            if (!acc) {
              acc = [0, 0, 0, 0];
              sums.set(lbl, acc);
            }
            acc[0] += x;
            acc[1] += y;
            acc[2] += z;
            acc[3] += 1;
          }
        }
      }
    }
    for (const [lbl, acc] of sums.entries()) {
      this.domainCentroids.set(lbl, {
        x: Math.round(acc[0] / acc[3]),
        y: Math.round(acc[1] / acc[3]),
        z: Math.round(acc[2] / acc[3]),
        count: acc[3],
      });
    }
  }

  jumpToDomain(domainIndex) {
    if (!this.refVol) return false;
    const c = this.domainCentroids.get(domainIndex);
    if (!c) return false;
    this.x = this._clamp(c.x, 0, this.refVol.nx - 1);
    this.y = this._clamp(c.y, 0, this.refVol.ny - 1);
    this.z = this._clamp(c.z, 0, this.refVol.nz - 1);
    this.highlightIndex = domainIndex;
    this._syncSliders();
    this.renderAll();
    this._reportVoxel(this.x, this.y, this.z);
    return true;
  }

  getAvailableDomains() {
    const out = [];
    for (const [idx, c] of this.domainCentroids.entries()) {
      const dom = this.domainMap.get(idx);
      if (dom && idx > 1 && c.count > 12) {
        out.push({ ...dom, centroid: c });
      }
    }
    return out;
  }

  setHighlightDomain(domainIndex) {
    this.highlightIndex = domainIndex || null;
    if (this.refVol) this.renderAll();
  }

  setWindowPreset(preset) {
    this.windowPreset = preset;
    if (preset === 'soft') {
      this.brightness = 0.04;
      this.contrast = 1.65;
    } else if (preset === 'bone') {
      this.brightness = -0.22;
      this.contrast = 2.4;
    } else if (preset === 'lung') {
      this.brightness = 0.24;
      this.contrast = 1.5;
    } else if (preset === 'contrast') {
      this.brightness = 0.0;
      this.contrast = 2.1;
    } else {
      this.brightness = 0.0;
      this.contrast = 1.2;
    }
    if (this.refVol) this.renderAll();
    return { brightness: this.brightness, contrast: this.contrast };
  }

  setDisplayOptions({ showAnatomy, showLabels, showCrosshair, quizMaskLabels, overlayOpacity, brightness, contrast }) {
    if (typeof showAnatomy === 'boolean') this.showAnatomy = showAnatomy;
    if (typeof showLabels === 'boolean') this.showLabels = showLabels;
    if (typeof showCrosshair === 'boolean') this.showCrosshair = showCrosshair;
    if (typeof quizMaskLabels === 'boolean') this.quizMaskLabels = quizMaskLabels;
    if (typeof overlayOpacity === 'number') this.overlayOpacity = overlayOpacity;
    if (typeof brightness === 'number') this.brightness = brightness;
    if (typeof contrast === 'number') this.contrast = contrast;
    if (this.refVol) this.renderAll();
  }

  _syncSliders() {
    this.els.sliderSagittal.value = String(this.x);
    this.els.sliderCoronal.value = String(this.y);
    this.els.sliderAxial.value = String(this.z);
    this.els.sagittalIdx.textContent = `${this.x + 1} / ${this.refVol.nx}`;
    this.els.coronalIdx.textContent = `${this.y + 1} / ${this.refVol.ny}`;
    this.els.axialIdx.textContent = `${this.z + 1} / ${this.refVol.nz}`;
  }

  _reportVoxel(x, y, z) {
    if (!this.refVol) return;
    const idx = x + y * this.refVol.nx + z * this.refVol.nx * this.refVol.ny;
    const intensity = this.refVol.data[idx];
    let html = `<span>XYZ: <strong>(${x}, ${y}, ${z})</strong></span><span>CT Val: <strong>${Math.round(intensity)}</strong></span>`;
    if (this.anatVol && idx < this.anatVol.data.length) {
      const lbl = this.anatVol.data[idx];
      if (lbl > 0) {
        const dom = this.domainMap.get(lbl);
        if (dom) {
          const shownName = this.quizMaskLabels ? '??? (Quiz Mode Active)' : dom.name;
          html += `<span><span class="readout-swatch" style="background:${dom.hex}"></span><strong>${shownName}</strong>${this.quizMaskLabels ? '' : ` (${dom.emapaId || '#' + lbl})`}</span>`;
        } else {
          html += `<span>Domain #${lbl}</span>`;
        }
      } else {
        html += `<span style="color:#64748b">Background</span>`;
      }
    }
    this.els.readout.innerHTML = html;
  }

  renderAll() {
    if (!this.refVol) return;
    this._syncSliders();
    this._renderPlane('axial', this.els.canvasAxial);
    this._renderPlane('coronal', this.els.canvasCoronal);
    this._renderPlane('sagittal', this.els.canvasSagittal);
  }

  _renderPlane(plane, canvas) {
    const vol = this.refVol;
    const anat =
      this.anatVol &&
      this.anatVol.nx === vol.nx &&
      this.anatVol.ny === vol.ny &&
      this.anatVol.nz === vol.nz
        ? this.anatVol
        : null;

    let vw, vh, crossX, crossY;
    if (plane === 'axial') {
      vw = vol.nx;
      vh = vol.ny;
      crossX = this.x;
      crossY = vol.ny - 1 - this.y;
    } else if (plane === 'coronal') {
      vw = vol.nx;
      vh = vol.nz;
      crossX = this.x;
      crossY = vol.nz - 1 - this.z;
    } else {
      vw = vol.ny;
      vh = vol.nz;
      crossX = this.y;
      crossY = vol.nz - 1 - this.z;
    }

    // 1) Render voxel slice into offscreen buffer at native voxel resolution
    const off = this._offscreens[plane];
    if (off.width !== vw || off.height !== vh) {
      off.width = vw;
      off.height = vh;
    }
    const offCtx = off.getContext('2d');
    const img = offCtx.createImageData(vw, vh);
    const out = img.data;

    const span = Math.max(1e-5, vol.winMax - vol.winMin);
    const bright = this.brightness;
    const contrast = this.contrast;
    const useAnat = this.showAnatomy && anat !== null;
    const alpha = this.overlayOpacity;
    const invAlpha = 1 - alpha;
    const hl = this.highlightIndex;
    const hov = this.hoverDomainIndex;

    const nx = vol.nx;
    const ny = vol.ny;
    const nz = vol.nz;
    const sliceStride = nx * ny;

    // Track 2D centroids of every visible organ on THIS exact slice for IMAIOS callout labels!
    const sliceOrganSums = new Map();

    for (let row = 0; row < vh; row++) {
      for (let col = 0; col < vw; col++) {
        let idx;
        if (plane === 'axial') {
          const vy = ny - 1 - row;
          idx = col + vy * nx + this.z * sliceStride;
        } else if (plane === 'coronal') {
          const vz = nz - 1 - row;
          idx = col + this.y * nx + vz * sliceStride;
        } else {
          const vz = nz - 1 - row;
          idx = this.x + col * nx + vz * sliceStride;
        }

        let norm = (vol.data[idx] - vol.winMin) / span;
        norm = (norm - 0.5) * contrast + 0.5 + bright;
        const g = norm <= 0 ? 0 : norm >= 1 ? 255 : (norm * 255) | 0;

        let r = g;
        let gr = g;
        let b = g;

        if (anat !== null) {
          const lbl = anat.data[idx];
          if (lbl > 0) {
            // Collect centroid for visible organs (skip outer skin #1 for cleaner organ labels)
            if (lbl > 1) {
              let acc = sliceOrganSums.get(lbl);
              if (!acc) {
                acc = [0, 0, 0];
                sliceOrganSums.set(lbl, acc);
              }
              acc[0] += col;
              acc[1] += row;
              acc[2] += 1;
            }

            if (useAnat || hl === lbl || hov === lbl) {
              const dom = this.domainMap.get(lbl);
              if (dom) {
                const isEmph = hl === lbl || hov === lbl;
                // Keep outer skin subtle in CT overlay so internal organs shine
                const baseA = lbl === 1 ? Math.min(0.12, alpha * 0.25) : alpha;
                const a = isEmph ? Math.min(0.88, baseA + 0.42) : (useAnat ? baseA : 0);
                if (a > 0) {
                  const ia = 1 - a;
                  r = (g * ia + dom.color[0] * a) | 0;
                  gr = (g * ia + dom.color[1] * a) | 0;
                  b = (g * ia + dom.color[2] * a) | 0;
                }
              } else if (useAnat) {
                r = (g * invAlpha + 56 * alpha) | 0;
                gr = (g * invAlpha + 189 * alpha) | 0;
                b = (g * invAlpha + 248 * alpha) | 0;
              }
            }
          }
        }

        const p = (row * vw + col) * 4;
        out[p] = r;
        out[p + 1] = gr;
        out[p + 2] = b;
        out[p + 3] = 255;
      }
    }
    offCtx.putImageData(img, 0, 0);

    // 2) Draw scaled crisp CT image into high-res display canvas with room for callout pins
    const parent = canvas.parentElement;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const dispW = Math.max(240, Math.floor((parent?.clientWidth || 360) * dpr));
    const dispH = Math.max(180, Math.floor((parent?.clientHeight || 240) * dpr));
    if (canvas.width !== dispW || canvas.height !== dispH) {
      canvas.width = dispW;
      canvas.height = dispH;
    }

    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#03060c';
    ctx.fillRect(0, 0, dispW, dispH);

    // Reserve subtle side margins when callout labels are ON so IMAIOS-style labels sit neatly outside the mouse body
    const marginX = (this.showLabels && !this.quizMaskLabels && dispW > 380) ? Math.min(dispW * 0.22, 130 * dpr) : 8 * dpr;
    const marginY = 10 * dpr;
    const availW = Math.max(60, dispW - marginX * 2);
    const availH = Math.max(60, dispH - marginY * 2);
    const scale = Math.min(availW / vw, availH / vh);
    const drawW = vw * scale;
    const drawH = vh * scale;
    const offsetX = (dispW - drawW) * 0.5;
    const offsetY = (dispH - drawH) * 0.5;

    canvas._imgRect = { x: offsetX, y: offsetY, w: drawW, h: drawH, vw, vh };

    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(off, offsetX, offsetY, drawW, drawH);

    // 3) Draw synchronized crosshair
    if (this.showCrosshair) {
      const cx = offsetX + (crossX + 0.5) * scale;
      const cy = offsetY + (crossY + 0.5) * scale;
      ctx.save();
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.55)';
      ctx.setLineDash([4 * dpr, 4 * dpr]);
      ctx.lineWidth = Math.max(1, 1 * dpr);
      ctx.beginPath();
      ctx.moveTo(cx, offsetY);
      ctx.lineTo(cx, offsetY + drawH);
      ctx.moveTo(offsetX, cy);
      ctx.lineTo(offsetX + drawW, cy);
      ctx.stroke();
      ctx.restore();
    }

    // 4) Draw IMAIOS-style Anatomical Leader-Line Callout Labels!
    if (this.showLabels && !this.quizMaskLabels && anat !== null && sliceOrganSums.size > 0) {
      this._drawCalloutLabels(ctx, sliceOrganSums, offsetX, offsetY, drawW, drawH, scale, dispW, dispH, dpr);
    }
  }

  _drawCalloutLabels(ctx, sliceOrganSums, ox, oy, dw, dh, scale, dispW, dispH, dpr) {
    // Filter organs with at least 18 visible pixels on this slice (prioritize highlighted + largest)
    const entries = [];
    for (const [lbl, acc] of sliceOrganSums.entries()) {
      if (acc[2] < 18 && lbl !== this.highlightIndex) continue;
      const dom = this.domainMap.get(lbl);
      if (!dom) continue;
      const px = ox + (acc[0] / acc[2]) * scale;
      const py = oy + (acc[1] / acc[2]) * scale;
      entries.push({
        lbl,
        name: dom.name,
        hex: dom.hex,
        px,
        py,
        area: acc[2],
        isEmph: lbl === this.highlightIndex || lbl === this.hoverDomainIndex,
      });
    }

    entries.sort((a, b) => (b.isEmph ? 1 : 0) - (a.isEmph ? 1 : 0) || b.area - a.area);
    const maxLabels = dispH > 380 ? 12 : 7;
    const picked = entries.slice(0, maxLabels);

    const midX = ox + dw * 0.5;
    const leftSide = picked.filter((e) => e.px <= midX).sort((a, b) => a.py - b.py);
    const rightSide = picked.filter((e) => e.px > midX).sort((a, b) => a.py - b.py);

    const fontSize = Math.round((dispW > 520 ? 11 : 9.5) * dpr);
    const minGap = fontSize + 7 * dpr;

    const layoutColumn = (list) => {
      let lastY = 14 * dpr;
      for (const item of list) {
        item.ly = Math.max(lastY, Math.min(dispH - 14 * dpr, item.py));
        lastY = item.ly + minGap;
      }
      // Pull up if bottom overflowed
      if (list.length > 0 && list[list.length - 1].ly > dispH - 12 * dpr) {
        let curY = dispH - 12 * dpr;
        for (let i = list.length - 1; i >= 0; i--) {
          list[i].ly = Math.min(list[i].ly, curY);
          curY = list[i].ly - minGap;
        }
      }
    };

    layoutColumn(leftSide);
    layoutColumn(rightSide);

    ctx.save();
    ctx.font = `600 ${fontSize}px -apple-system, BlinkMacSystemFont, Inter, sans-serif`;
    ctx.textBaseline = 'middle';

    const drawSide = (list, isLeft) => {
      for (const item of list) {
        const text = item.name.length > 18 ? item.name.slice(0, 17) + '…' : item.name;
        const tw = ctx.measureText(text).width;
        const padX = 5 * dpr;
        const boxH = fontSize + 6 * dpr;
        const boxW = tw + padX * 2 + 8 * dpr;
        const bx = isLeft ? 6 * dpr : dispW - boxW - 6 * dpr;
        const by = item.ly - boxH * 0.5;
        const anchorX = isLeft ? bx + boxW : bx;

        // Leader line from label pill to exact organ centroid
        ctx.strokeStyle = item.isEmph ? '#38bdf8' : 'rgba(226, 232, 240, 0.72)';
        ctx.lineWidth = (item.isEmph ? 1.8 : 1.1) * dpr;
        ctx.beginPath();
        ctx.moveTo(anchorX, item.ly);
        ctx.lineTo(item.px, item.py);
        ctx.stroke();

        // Target dot on the organ
        ctx.fillStyle = item.hex;
        ctx.beginPath();
        ctx.arc(item.px, item.py, (item.isEmph ? 3.8 : 2.6) * dpr, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#03060c';
        ctx.lineWidth = 1 * dpr;
        ctx.stroke();

        // Label pill background (universal rounded rect — works in all Safari/Chrome/Firefox versions)
        ctx.fillStyle = item.isEmph ? 'rgba(14, 116, 144, 0.95)' : 'rgba(7, 11, 20, 0.88)';
        ctx.strokeStyle = item.isEmph ? '#38bdf8' : 'rgba(148, 163, 184, 0.35)';
        ctx.lineWidth = 1 * dpr;
        const rad = Math.min(4 * dpr, boxW * 0.5, boxH * 0.5);
        ctx.beginPath();
        ctx.moveTo(bx + rad, by);
        ctx.lineTo(bx + boxW - rad, by);
        ctx.quadraticCurveTo(bx + boxW, by, bx + boxW, by + rad);
        ctx.lineTo(bx + boxW, by + boxH - rad);
        ctx.quadraticCurveTo(bx + boxW, by + boxH, bx + boxW - rad, by + boxH);
        ctx.lineTo(bx + rad, by + boxH);
        ctx.quadraticCurveTo(bx, by + boxH, bx, by + boxH - rad);
        ctx.lineTo(bx, by + rad);
        ctx.quadraticCurveTo(bx, by, bx + rad, by);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();

        // Color swatch dot inside pill
        ctx.fillStyle = item.hex;
        ctx.beginPath();
        ctx.arc(bx + 6 * dpr, item.ly, 3 * dpr, 0, Math.PI * 2);
        ctx.fill();

        // Text
        ctx.fillStyle = '#f8fafc';
        ctx.textAlign = 'left';
        ctx.fillText(text, bx + 12 * dpr, item.ly + 0.5 * dpr);
      }
    };

    drawSide(leftSide, true);
    drawSide(rightSide, false);
    ctx.restore();
  }
}
