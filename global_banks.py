#!/usr/bin/env python3
"""
Global Mouse Biology & 3D Data Bank Connectors (Zero external dependencies).
Integrates:
  1. EMAGE Master Database (~32,600 mouse gene expression assays from emouseatlas.org)
  2. EMBL-EBI OLS4 API (EMAPA Mouse Developmental Anatomy Ontology)
  3. Allen Institute for Brain Science (Developing Mouse Brain ISH & images)
  4. IMPC (International Mouse Phenotyping Consortium - EMBL-EBI Solr)
  5. Zenodo (CERN open-access global 3D mouse models repository)
"""

import csv
import gzip
import json
import threading
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

USER_AGENT = "eMouseAtlas-3D-Studio/2.0 (Global Mouse Atlas)"
EMAGE_TSV_URL = "https://emouseatlas.org/resources/AssaysAllStages.tsv"


def fetch_json(url: str, timeout: int = 20) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class EmageDatabase:
    """In-memory fast searchable index of all ~32,600 EMAGE gene expression assays."""

    def __init__(self, data_dir: Path):
        self.tsv_path = data_dir / "emage_assays.tsv"
        self.gz_path = data_dir / "emage_assays.tsv.gz"
        self._lock = threading.Lock()
        self._rows: List[Dict[str, str]] = []
        self._loaded = False
        self._loading = False
        self._error: Optional[str] = None
        if (self.gz_path.exists() and self.gz_path.stat().st_size > 10000) or (
            self.tsv_path.exists() and self.tsv_path.stat().st_size > 10000
        ):
            self._load_from_disk()

    def ensure_loaded(self) -> Dict[str, Any]:
        with self._lock:
            if self._loaded:
                return {"loaded": True, "count": len(self._rows)}
            if self._loading:
                return {"loaded": False, "loading": True, "count": 0}
            self._loading = True

        try:
            has_local = (self.gz_path.exists() and self.gz_path.stat().st_size > 10000) or (
                self.tsv_path.exists() and self.tsv_path.stat().st_size > 10000
            )
            if not has_local:
                self.tsv_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.tsv_path.with_suffix(".tsv.part")
                req = urllib.request.Request(EMAGE_TSV_URL, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=90) as resp, open(tmp, "wb") as f:
                    while True:
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                tmp.replace(self.tsv_path)
            self._load_from_disk()
            return {"loaded": True, "count": len(self._rows)}
        except Exception as exc:
            with self._lock:
                self._error = str(exc)
                self._loading = False
            return {"loaded": False, "error": str(exc), "count": 0}

    def _load_from_disk(self):
        rows: List[Dict[str, str]] = []
        opener = (
            (lambda: gzip.open(self.gz_path, "rt", encoding="utf-8", errors="replace", newline=""))
            if (self.gz_path.exists() and self.gz_path.stat().st_size > 10000)
            else (lambda: open(self.tsv_path, "r", encoding="utf-8", errors="replace", newline=""))
        )
        with opener() as f:
            reader = csv.reader(f, delimiter="\t")
            header = next(reader, None)
            if not header:
                return
            for parts in reader:
                if len(parts) < 11:
                    continue
                rows.append({
                    "assayId": parts[0].strip(),
                    "gene": parts[1].strip(),
                    "geneName": parts[2].strip(),
                    "geneId": parts[3].strip(),
                    "probeId": parts[4].strip(),
                    "assayType": parts[5].strip(),
                    "stage": parts[6].strip(),
                    "otherStage": parts[7].strip(),
                    "strain": parts[8].strip(),
                    "specimenType": parts[9].strip(),
                    "anatomy": parts[10].strip(),
                    "citation": parts[11].strip() if len(parts) > 11 else "",
                })
        with self._lock:
            self._rows = rows
            self._loaded = True
            self._loading = False
            self._error = None

    def stats(self) -> Dict[str, Any]:
        return {
            "loaded": self._loaded,
            "loading": self._loading,
            "count": len(self._rows),
            "error": self._error,
        }

    def search(
        self,
        query: str = "",
        gene: str = "",
        anatomy: str = "",
        stage: str = "",
        limit: int = 80,
    ) -> Dict[str, Any]:
        if not self._loaded:
            self.ensure_loaded()
        q = query.strip().lower()
        g = gene.strip().lower()
        a = anatomy.strip().lower()
        st = stage.strip().upper()

        matches: List[Dict[str, str]] = []
        gene_counts: Counter = Counter()
        stage_counts: Counter = Counter()
        total_matched = 0

        for r in self._rows:
            if g and r["gene"].lower() != g and g not in r["gene"].lower():
                continue
            if st and st != "ALL" and r["stage"].upper() != st:
                continue
            if a and a not in r["anatomy"].lower():
                continue
            if q:
                if (
                    q not in r["gene"].lower()
                    and q not in r["geneName"].lower()
                    and q not in r["anatomy"].lower()
                    and q not in r["assayId"].lower()
                    and q not in r["stage"].lower()
                ):
                    continue
            total_matched += 1
            if r["gene"]:
                gene_counts[r["gene"]] += 1
            if r["stage"]:
                stage_counts[r["stage"]] += 1
            if len(matches) < limit:
                matches.append(r)

        return {
            "totalDatabaseRows": len(self._rows),
            "totalMatched": total_matched,
            "topGenes": [{"gene": k, "count": v} for k, v in gene_counts.most_common(16)],
            "stageBreakdown": dict(sorted(stage_counts.items())),
            "results": matches,
        }


def query_ebi_emapa(emapa_id: str) -> Dict[str, Any]:
    """Query EMBL-EBI OLS4 for official EMAPA mouse developmental anatomy ontology details."""
    clean_id = emapa_id.strip().upper()
    if not clean_id.startswith("EMAPA:"):
        clean_id = f"EMAPA:{clean_id}"
    url = f"https://www.ebi.ac.uk/ols4/api/ontologies/emapa/terms?obo_id={urllib.parse.quote(clean_id)}"
    data = fetch_json(url, timeout=6)
    terms = ((data.get("_embedded") or {}).get("terms")) or []
    if not terms:
        return {"found": False, "oboId": clean_id}
    t = terms[0]
    ann = t.get("annotation") or {}
    return {
        "found": True,
        "oboId": t.get("obo_id") or clean_id,
        "label": t.get("label") or "",
        "description": " ".join(t.get("description") or []),
        "synonyms": t.get("synonyms") or [],
        "startsAt": (ann.get("starts_at") or [""])[0],
        "endsAt": (ann.get("ends_at") or [""])[0],
        "iri": t.get("iri") or "",
        "olsUrl": f"https://www.ebi.ac.uk/ols4/ontologies/emapa/classes?obo_id={urllib.parse.quote(clean_id)}",
        "mgiGxdUrl": f"https://www.informatics.jax.org/gxd/structure/{urllib.parse.quote(clean_id)}",
    }


def query_allen_devmouse(gene_symbol: str) -> Dict[str, Any]:
    """Query Allen Institute Developing Mouse Brain Atlas (USA) for gene expression & live ISH images."""
    sym = gene_symbol.strip()
    if not sym:
        return {"source": "Allen Developing Mouse Brain Atlas", "count": 0, "datasets": []}

    # Exact case-insensitive match via Allen RMA query (try capitalized Mouse convention e.g. Shh)
    mouse_sym = sym[0].upper() + sym[1:].lower() if len(sym) > 1 else sym.upper()
    criteria = (
        f"model::SectionDataSet,"
        f"rma::criteria,products[abbreviation$eq'DevMouse'],genes[acronym$eq'{mouse_sym}'],"
        f"rma::include,genes,specimen(donor(age)),plane_of_section,section_images&num_rows=12"
    )
    safe_chars = ",::[]()$='&"
    url = f"https://api.brain-map.org/api/v2/data/query.json?criteria={urllib.parse.quote(criteria, safe=safe_chars)}"
    data = fetch_json(url, timeout=7)
    rows = data.get("msg") or []

    datasets = []
    for ds in rows:
        ds_id = ds.get("id")
        genes = ds.get("genes") or []
        g0 = genes[0] if genes else {}
        age = (((ds.get("specimen") or {}).get("donor") or {}).get("age") or {}).get("name") or ""
        plane = (ds.get("plane_of_section") or {}).get("name") or ""
        sec_imgs = ds.get("section_images") or []
        mid_img = sec_imgs[len(sec_imgs) // 2] if sec_imgs else None
        thumb_url = (
            f"https://api.brain-map.org/api/v2/section_image_download/{mid_img['id']}?downsample=4"
            if mid_img and mid_img.get("id")
            else ""
        )
        expr_url = (
            f"https://api.brain-map.org/api/v2/section_image_download/{mid_img['id']}?downsample=4&view=expression"
            if mid_img and mid_img.get("id")
            else ""
        )
        datasets.append({
            "id": ds_id,
            "geneSymbol": g0.get("acronym") or mouse_sym,
            "geneName": g0.get("name") or "",
            "age": age,
            "plane": plane,
            "sectionCount": len(sec_imgs),
            "thumbUrl": thumb_url,
            "expressionThumbUrl": expr_url,
            "allenUrl": f"https://developingmouse.brain-map.org/experiment/show/{ds_id}",
        })

    return {
        "source": "Allen Institute for Brain Science (USA)",
        "gene": mouse_sym,
        "count": data.get("total_rows", len(datasets)),
        "datasets": datasets,
    }


def query_impc_gene(gene_symbol: str) -> Dict[str, Any]:
    """Query IMPC (International Mouse Phenotyping Consortium — EMBL-EBI) for knockout phenotypes & embryo viability."""
    sym = gene_symbol.strip()
    if not sym:
        return {"source": "IMPC", "found": False}
    mouse_sym = sym[0].upper() + sym[1:].lower() if len(sym) > 1 else sym.upper()
    url = (
        "https://www.ebi.ac.uk/mi/impc/solr/gene/select"
        f"?q=marker_symbol:{urllib.parse.quote(mouse_sym)}&wt=json&rows=1"
    )
    data = fetch_json(url, timeout=6)
    docs = (data.get("response") or {}).get("docs") or []
    if not docs:
        return {"source": "IMPC (Global Consortium)", "found": False, "gene": mouse_sym}
    doc = docs[0]
    mgi = doc.get("mgi_accession_id") or ""
    return {
        "source": "IMPC — International Mouse Phenotyping Consortium (Global)",
        "found": True,
        "gene": doc.get("marker_symbol") or mouse_sym,
        "geneName": doc.get("marker_name") or "",
        "mgiId": mgi,
        "humanOrthologs": (doc.get("human_gene_symbol") or [])[:5],
        "viability": doc.get("embryo_data_available"),
        "embryoModalities": doc.get("embryo_modalities") or [],
        "phenotypingStatus": doc.get("phenotyping_status") or "",
        "significantTopSystems": doc.get("significant_top_level_mp_term_name") or [],
        "significantPhenotypes": (doc.get("mp_term_name") or [])[:18],
        "impcUrl": f"https://www.mousephenotype.org/data/genes/{urllib.parse.quote(mgi)}" if mgi else "https://www.mousephenotype.org/",
        "mgiUrl": f"https://www.informatics.jax.org/marker/{urllib.parse.quote(mgi)}" if mgi else "",
    }


def query_zenodo_mouse_3d(query: str = "mouse embryo 3D", size: int = 18) -> Dict[str, Any]:
    """Query Zenodo (CERN, Switzerland) for global open-access 3D mouse models, STL, micro-CT, and MRI datasets."""
    q = query.strip() or "mouse embryo 3D"
    url = f"https://zenodo.org/api/records?q={urllib.parse.quote(q)}&size={min(size, 30)}&sort=bestmatch"
    data = fetch_json(url, timeout=7)
    hits = ((data.get("hits") or {}).get("hits")) or []
    records = []
    for h in hits:
        md = h.get("metadata") or {}
        files = h.get("files") or []
        parsed_files = []
        for f in files[:8]:
            parsed_files.append({
                "name": f.get("key") or "",
                "sizeBytes": int(f.get("size") or 0),
                "downloadUrl": ((f.get("links") or {}).get("self")) or "",
            })
        records.append({
            "id": h.get("id"),
            "title": md.get("title") or "Untitled Record",
            "doi": md.get("doi") or "",
            "doiUrl": h.get("doi_url") or ((h.get("links") or {}).get("self_html")) or "",
            "publicationDate": md.get("publication_date") or "",
            "creators": [c.get("name", "") for c in (md.get("creators") or [])[:4]],
            "keywords": (md.get("keywords") or [])[:6],
            "resourceType": (md.get("resource_type") or {}).get("title") or "",
            "accessRight": md.get("access_right") or "",
            "fileCount": len(files),
            "files": parsed_files,
        })
    return {
        "source": "Zenodo Open Repository (CERN, Switzerland)",
        "query": q,
        "total": (data.get("hits") or {}).get("total", len(records)),
        "records": records,
    }
