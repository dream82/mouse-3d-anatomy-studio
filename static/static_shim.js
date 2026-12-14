/* ==========================================================================
   Static Hosting Adapter (GitHub Pages / Static CDN)
   Transparently maps /api/* calls to static bundled files & live CORS APIs
   when served without server.py (e.g. https://dream82.github.io/mouse-3d-anatomy-studio/).
   On local server.py (http://127.0.0.1:8765/), this shim stays completely inactive.
   ========================================================================== */
(function () {
  const isStatic =
    location.pathname.includes('/static/') ||
    location.hostname.endsWith('.github.io') ||
    location.protocol === 'file:';

  if (!isStatic) return;
  window.__STATIC_HOST__ = true;

  const DATA_ROOT = '../data';
  const origFetch = window.fetch.bind(window);

  // Direct URL helpers used by app.js so <img> elements never 404 before MutationObserver
  window.apiThumbUrl = function (uuid, qs = '') {
    return `${DATA_ROOT}/thumbs/${uuid}.jpg${qs}`;
  };
  window.apiModelFileUrl = function (uuid, filePath) {
    return `${DATA_ROOT}/models/${uuid}/${encodeURI(filePath)}`;
  };

  function stripQuotes(s) {
    if (!s) return '';
    const t = s.trim();
    if (t.length >= 2 && t.startsWith('"') && t.endsWith('"')) {
      return t.slice(1, -1).replace(/""/g, '"');
    }
    return t;
  }

  // Lazy in-browser EMAGE 32,679-assay index (decompresses emage_assays.tsv.gz via native DecompressionStream)
  let emageRowsPromise = null;
  async function loadEmageRows() {
    if (emageRowsPromise) return emageRowsPromise;
    emageRowsPromise = (async () => {
      try {
        const resp = await origFetch(`${DATA_ROOT}/emage_assays.tsv.gz`);
        if (!resp.ok || typeof DecompressionStream === 'undefined') return [];
        const ds = new DecompressionStream('gzip');
        const text = await new Response(resp.body.pipeThrough(ds)).text();
        const lines = text.split(/\r?\n/);
        if (lines.length < 2) return [];
        const rows = [];
        for (let i = 1; i < lines.length; i++) {
          const line = lines[i];
          if (!line) continue;
          const cols = line.split('\t');
          if (cols.length < 11) continue;
          rows.push({
            assayId: stripQuotes(cols[0]),
            gene: stripQuotes(cols[1]),
            geneName: stripQuotes(cols[2]),
            geneId: stripQuotes(cols[3]),
            assayType: stripQuotes(cols[5]),
            stage: stripQuotes(cols[6]) || stripQuotes(cols[7]),
            specimenType: stripQuotes(cols[9]),
            anatomy: stripQuotes(cols[10]),
            citation: stripQuotes(cols[11] || ''),
          });
        }
        return rows;
      } catch (e) {
        console.warn('Static EMAGE load note:', e);
        return [];
      }
    })();
    return emageRowsPromise;
  }

  function searchEmageByAnatomy(rows, term, limit = 60) {
    const t = (term || '').trim().toLowerCase();
    if (!t) return { totalMatched: 0, totalDatabaseRows: rows.length, topGenes: [], results: [] };
    const matched = [];
    const geneCounts = new Map();
    for (const r of rows) {
      if (r.anatomy.toLowerCase().includes(t)) {
        matched.push(r);
        if (r.gene) geneCounts.set(r.gene, (geneCounts.get(r.gene) || 0) + 1);
      }
    }
    const topGenes = Array.from(geneCounts.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 20)
      .map(([gene, count]) => ({ gene, count }));
    return {
      totalMatched: matched.length,
      totalDatabaseRows: rows.length,
      topGenes,
      results: matched.slice(0, limit),
    };
  }

  function jsonResp(obj, status = 200) {
    return new Response(JSON.stringify(obj), {
      status,
      headers: { 'Content-Type': 'application/json' },
    });
  }

  window.fetch = async function (input, init) {
    const rawUrl = typeof input === 'string' ? input : (input && input.url) || '';
    let path = rawUrl;
    let search = '';
    if (rawUrl.startsWith('/api/')) {
      const idx = rawUrl.indexOf('?');
      if (idx >= 0) {
        path = rawUrl.slice(0, idx);
        search = rawUrl.slice(idx + 1);
      }
    } else if (rawUrl.startsWith(location.origin + '/api/')) {
      const rel = rawUrl.slice(location.origin.length);
      const idx = rel.indexOf('?');
      path = idx >= 0 ? rel.slice(0, idx) : rel;
      search = idx >= 0 ? rel.slice(idx + 1) : '';
    } else {
      return origFetch(input, init);
    }

    const params = new URLSearchParams(search);

    if (path === '/api/health') {
      return jsonResp({ ok: true, mode: 'static-github-pages' });
    }
    if (path === '/api/catalog') {
      return origFetch(`${DATA_ROOT}/catalog_static.json`);
    }

    const mMan = path.match(/^\/api\/models\/([0-9a-fA-F-]{36})\/manifest$/);
    if (mMan) {
      return origFetch(`${DATA_ROOT}/models/${mMan[1]}/manifest.json`);
    }

    const mFile = path.match(/^\/api\/models\/([0-9a-fA-F-]{36})\/files\/(.+)$/);
    if (mFile) {
      return origFetch(`${DATA_ROOT}/models/${mFile[1]}/${mFile[2]}`);
    }

    const mThumb = path.match(/^\/api\/thumb\/([0-9a-fA-F-]{36})$/);
    if (mThumb) {
      return origFetch(`${DATA_ROOT}/thumbs/${mThumb[1]}.jpg`);
    }

    const mLoad = path.match(/^\/api\/models\/([0-9a-fA-F-]{36})\/(load|status)$/);
    if (mLoad) {
      return jsonResp({
        uuid: mLoad[1],
        state: 'error',
        error: 'This external Edinburgh DataShare archive item is not pre-bundled in the static web edition. All 15 curated 3D specimens on Overview (Adult 573-part + CT, Fetal E15 340-part + CT, Allen Brain, Nervous, Lymphatic, Cardio, Musculo, Visceral, Early/Mid/Mid-Late Embryos, Forelimb, Hindlimb & Kidney) are ready immediately; run locally via server.py to download any of the remaining 1,100+ DataShare items on demand.',
      }, 200);
    }

    if (path === '/api/global/ontology') {
      const emapaId = (params.get('id') || params.get('emapa') || '').trim();
      const name = (params.get('name') || params.get('q') || '').trim();
      const query = emapaId || name;
      let ontology = {};
      try {
        const olsUrl = `https://www.ebi.ac.uk/ols4/api/search?q=${encodeURIComponent(query)}&ontology=emapa&rows=3`;
        const r = await origFetch(olsUrl);
        if (r.ok) {
          const d = await r.json();
          const doc = (d?.response?.docs || [])[0];
          if (doc) {
            const oboId = doc.obo_id || emapaId || '';
            ontology = {
              id: oboId,
              label: doc.label || name,
              description: Array.isArray(doc.description) ? doc.description[0] : (doc.description || ''),
              olsUrl: doc.iri ? `https://www.ebi.ac.uk/ols4/ontologies/emapa/classes?iri=${encodeURIComponent(doc.iri)}` : '',
              mgiGxdUrl: oboId ? `https://www.informatics.jax.org/vocab/gxd/anatomy/${encodeURIComponent(oboId)}` : '',
            };
          }
        }
      } catch (_) {}

      const rows = await loadEmageRows();
      const emage = searchEmageByAnatomy(rows, name || ontology.label || '', 15);
      return jsonResp({ ontology, emage });
    }

    if (path === '/api/emage/search') {
      const anatomy = (params.get('anatomy') || '').trim();
      const gene = (params.get('gene') || '').trim().toLowerCase();
      const limit = parseInt(params.get('limit') || '60', 10) || 60;
      const rows = await loadEmageRows();
      if (anatomy) {
        return jsonResp(searchEmageByAnatomy(rows, anatomy, limit));
      }
      const matched = rows.filter((r) => !gene || r.gene.toLowerCase().includes(gene));
      return jsonResp({
        totalMatched: matched.length,
        totalDatabaseRows: rows.length,
        topGenes: [],
        results: matched.slice(0, limit),
      });
    }

    if (path === '/api/global/gene') {
      const sym = (params.get('symbol') || params.get('gene') || '').trim();
      const sl = sym.toLowerCase();
      const rows = await loadEmageRows();
      const exact = rows.filter((r) => r.gene.toLowerCase() === sl);
      const partial = exact.length ? exact : rows.filter((r) => r.gene.toLowerCase().startsWith(sl));

      // Try live CORS IMPC Solr lookup (EMBL-EBI supports CORS!)
      let impc = { found: false };
      try {
        const ir = await origFetch(
          `https://www.ebi.ac.uk/mi/impc/solr/gene/select?q=marker_symbol:${encodeURIComponent(sym)}&wt=json&rows=1`
        );
        if (ir.ok) {
          const idata = await ir.json();
          const doc = (idata?.response?.docs || [])[0];
          if (doc) {
            const mgi = doc.mgi_accession_id || '';
            impc = {
              found: true,
              gene: doc.marker_symbol || sym,
              geneName: doc.marker_name || '',
              mgiId: mgi,
              phenotypingStatus: doc.phenotyping_status || '',
              viability: Boolean(doc.embryo_data_available),
              humanOrthologs: doc.human_gene_symbol || [],
              embryoModalities: doc.embryo_modalities || [],
              significantTopSystems: doc.significant_top_level_mp_term_name || [],
              significantPhenotypes: (doc.significant_mp_term_name || []).slice(0, 12),
              impcUrl: mgi ? `https://www.mousephenotype.org/data/genes/${mgi}` : 'https://www.mousephenotype.org/',
              mgiUrl: mgi ? `https://www.informatics.jax.org/marker/${mgi}` : '',
            };
          }
        }
      } catch (_) {}

      return jsonResp({
        emage: {
          totalMatched: partial.length,
          totalDatabaseRows: rows.length,
          results: partial.slice(0, 50),
        },
        allen: { count: 0, datasets: [] },
        impc,
      });
    }

    if (path === '/api/global/zenodo') {
      const q = (params.get('q') || 'mouse embryo 3D').trim();
      try {
        const r = await origFetch(`https://zenodo.org/api/records?q=${encodeURIComponent(q)}&size=12`);
        const d = await r.json();
        const records = (d?.hits?.hits || []).map((h) => ({
          id: h.id,
          title: h.metadata?.title || 'Untitled',
          resourceType: h.metadata?.resource_type?.title || 'Dataset',
          publicationDate: h.metadata?.publication_date || '',
          fileCount: (h.files || []).length,
          creators: (h.metadata?.creators || []).slice(0, 4).map((c) => c.name),
          files: (h.files || []).slice(0, 5).map((f) => ({
            name: f.key || '',
            downloadUrl: f.links?.self || '',
            sizeBytes: f.size || 0,
          })),
          doiUrl: h.doi_url || h.links?.self_html || `https://zenodo.org/records/${h.id}`,
        }));
        return jsonResp({ total: d?.hits?.total || records.length, records });
      } catch (e) {
        return jsonResp({ total: 0, records: [], error: String(e) });
      }
    }

    return origFetch(input, init);
  };

  // Backup DOM observer for any dynamically injected /api/thumb/ or /api/models/.../files/ images
  function fixImg(img) {
    const src = img.getAttribute && img.getAttribute('src');
    if (!src) return;
    if (src.startsWith('/api/thumb/')) {
      const uid = src.slice('/api/thumb/'.length).split('?')[0];
      img.setAttribute('src', `${DATA_ROOT}/thumbs/${uid}.jpg`);
    } else {
      const m = src.match(/^\/api\/models\/([0-9a-fA-F-]{36})\/files\/(.+)$/);
      if (m) img.setAttribute('src', `${DATA_ROOT}/models/${m[1]}/${m[2]}`);
    }
  }
  const obs = new MutationObserver((muts) => {
    for (const m of muts) {
      if (m.type === 'attributes' && m.target.tagName === 'IMG') {
        fixImg(m.target);
      } else if (m.addedNodes) {
        for (const node of m.addedNodes) {
          if (node.nodeType !== 1) continue;
          if (node.tagName === 'IMG') fixImg(node);
          else if (node.querySelectorAll) node.querySelectorAll('img[src^="/api/"]').forEach(fixImg);
        }
      }
    }
  });
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('img[src^="/api/"]').forEach(fixImg);
    obs.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['src'] });
  });
})();
