#!/usr/bin/env python3
"""
e-Mouse Atlas 3D Studio — Local Web Server & DataShare Proxy/Cache
Pure Python 3 standard library (no external packages required).
Run: python3 server.py [--port 8765]
"""

import argparse
import json
import mimetypes
import os
import re
import socket
import threading
import urllib.parse
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

from concurrent.futures import ThreadPoolExecutor

from global_banks import (
    EmageDatabase,
    query_allen_devmouse,
    query_ebi_emapa,
    query_impc_gene,
    query_zenodo_mouse_3d,
)
from indexer import (
    DATASHARE_API,
    FEATURED_UUID,
    USER_AGENT,
    ModelDownloadManager,
    build_catalog,
    fetch_single_item_metadata,
    http_get_json,
)

BASE_DIR = Path(__file__).parent.resolve()
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = BASE_DIR / "data"
THUMBS_DIR = DATA_DIR / "thumbs"

UUID_RE = re.compile(
    r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)

mimetypes.add_type("model/stl", ".stl")
mimetypes.add_type("application/octet-stream", ".nii")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")


class AppState:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        THUMBS_DIR.mkdir(parents=True, exist_ok=True)
        self.manager = ModelDownloadManager(DATA_DIR)
        self.emage = EmageDatabase(DATA_DIR)
        self.catalog_lock = threading.Lock()
        self.catalog: Optional[Dict[str, Any]] = None
        self.batch_lock = threading.Lock()
        self.batch_state: Dict[str, Any] = {"running": False, "done": 0, "total": 0, "current": "", "errors": []}
        self._load_catalog_from_disk()

    def _load_catalog_from_disk(self):
        cp = DATA_DIR / "catalog.json"
        if cp.exists():
            try:
                with open(cp, "r", encoding="utf-8") as f:
                    self.catalog = json.load(f)
            except Exception:
                self.catalog = None

    def get_catalog(self) -> Dict[str, Any]:
        with self.catalog_lock:
            if self.catalog is None:
                self._load_catalog_from_disk()
            cat = self.catalog
        if cat is None:
            cat = {
                "generatedAt": "",
                "featuredUuid": FEATURED_UUID,
                "totalItems": 0,
                "collections": [],
                "items": [],
            }
        # Annotate items with live cache/download state
        items_out = []
        seen = set()
        for it in cat.get("items", []):
            u = it["uuid"]
            seen.add(u)
            st = self.manager.get_status(u)
            items_out.append({
                **it,
                "cached": self.manager.is_cached(u),
                "loadState": st.get("state", "not_loaded"),
                "loadProgress": st.get("progress", 0),
            })
        # Include any cached custom models not yet in catalog.json
        for mdir in self.manager.models_dir.iterdir():
            if mdir.is_dir() and mdir.name not in seen and (mdir / "manifest.json").exists():
                manifest = self.manager.get_manifest(mdir.name)
                if manifest and manifest.get("item"):
                    it = manifest["item"]
                    items_out.insert(0, {
                        **it,
                        "cached": True,
                        "loadState": "ready",
                        "loadProgress": 100,
                    })
                    seen.add(mdir.name)

        return {
            **cat,
            "totalItems": len(items_out),
            "cachedCount": sum(1 for x in items_out if x["cached"]),
            "items": items_out,
        }

    def refresh_catalog(self) -> Dict[str, Any]:
        cat = build_catalog(DATA_DIR)
        with self.catalog_lock:
            self.catalog = cat
        return self.get_catalog()

    def find_item_summary(self, uuid: str) -> Optional[Dict[str, Any]]:
        with self.catalog_lock:
            if self.catalog:
                for it in self.catalog.get("items", []):
                    if it.get("uuid") == uuid:
                        return it
        return None

    def get_or_fetch_thumb(self, uuid: str) -> Optional[Path]:
        # 1) Check if model already has a downloaded thumb.jpg
        local_thumb = self.manager.model_dir(uuid) / "thumb.jpg"
        if local_thumb.exists() and local_thumb.stat().st_size > 100:
            return local_thumb

        # 2) Check global thumbs cache
        cached = THUMBS_DIR / f"{uuid}.jpg"
        if cached.exists() and cached.stat().st_size > 100:
            return cached
        miss_marker = THUMBS_DIR / f"{uuid}.none"
        if miss_marker.exists():
            return None

        # 3) Fetch from Edinburgh DataShare thumbnail endpoint or ORIGINAL thumb.jpg
        try:
            thumb_meta = http_get_json(f"{DATASHARE_API}/core/items/{uuid}/thumbnail", timeout=15)
            content_url = ((thumb_meta.get("_links") or {}).get("content") or {}).get("href")
            if content_url:
                req = urllib.request.Request(content_url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = resp.read()
                if data and len(data) > 100:
                    cached.write_bytes(data)
                    return cached
        except Exception:
            pass

        try:
            miss_marker.write_text("none", encoding="utf-8")
        except Exception:
            pass
        return None


STATE = AppState()


class StudioHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args):
        # Clean concise server logs
        if os.environ.get("QUIET_LOGS") != "1":
            print(f"[eMA-3D] {self.address_string()} - {format % args}")

    def send_json(self, obj: Any, status: int = HTTPStatus.OK):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path, cache_max_age: int = 3600):
        if not path.exists() or not path.is_file():
            self.send_json({"error": "File not found"}, HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(path))
        if not ctype:
            ctype = "application/octet-stream"
        size = path.stat().st_size
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", f"public, max-age={cache_max_age}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(256 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)

        # API routes
        if path == "/api/health":
            return self.send_json({
                "status": "ok",
                "featuredUuid": FEATURED_UUID,
                "featuredCached": STATE.manager.is_cached(FEATURED_UUID),
                "emage": STATE.emage.stats(),
            })

        if path == "/api/catalog":
            return self.send_json(STATE.get_catalog())

        if path == "/api/emage/stats":
            return self.send_json(STATE.emage.stats())

        if path == "/api/emage/search":
            qs = urllib.parse.parse_qs(parsed.query)
            res = STATE.emage.search(
                query=(qs.get("q") or [""])[0],
                gene=(qs.get("gene") or [""])[0],
                anatomy=(qs.get("anatomy") or [""])[0],
                stage=(qs.get("stage") or [""])[0],
                limit=min(200, int((qs.get("limit") or ["60"])[0] or 60)),
            )
            return self.send_json(res)

        if path == "/api/global/ontology":
            qs = urllib.parse.parse_qs(parsed.query)
            emapa_id = (qs.get("id") or [""])[0].strip()
            term_name = (qs.get("name") or [""])[0].strip()
            onto = {}
            if emapa_id:
                try:
                    onto = query_ebi_emapa(emapa_id)
                except Exception as exc:
                    onto = {"found": False, "oboId": emapa_id, "error": str(exc)}
            emage_hits = {"totalMatched": 0, "topGenes": [], "results": []}
            lookup_name = term_name or onto.get("label") or ""
            if lookup_name:
                try:
                    emage_hits = STATE.emage.search(anatomy=lookup_name, limit=25)
                except Exception:
                    pass
            return self.send_json({"ontology": onto, "emage": emage_hits})

        if path == "/api/global/gene":
            qs = urllib.parse.parse_qs(parsed.query)
            symbol = (qs.get("symbol") or [""])[0].strip()
            if not symbol:
                return self.send_json({"error": "Missing symbol"}, HTTPStatus.BAD_REQUEST)
            out: Dict[str, Any] = {"symbol": symbol}
            with ThreadPoolExecutor(max_workers=3) as pool:
                f_emage = pool.submit(STATE.emage.search, gene=symbol, limit=40)
                f_allen = pool.submit(query_allen_devmouse, symbol)
                f_impc = pool.submit(query_impc_gene, symbol)
                try:
                    out["emage"] = f_emage.result(timeout=25)
                except Exception as exc:
                    out["emage"] = {"error": str(exc), "totalMatched": 0, "results": []}
                try:
                    out["allen"] = f_allen.result(timeout=25)
                except Exception as exc:
                    out["allen"] = {"error": str(exc), "count": 0, "datasets": []}
                try:
                    out["impc"] = f_impc.result(timeout=25)
                except Exception as exc:
                    out["impc"] = {"error": str(exc), "found": False}
            return self.send_json(out)

        if path == "/api/global/zenodo":
            qs = urllib.parse.parse_qs(parsed.query)
            q = (qs.get("q") or ["mouse embryo 3D"])[0]
            try:
                return self.send_json(query_zenodo_mouse_3d(q, size=18))
            except Exception as exc:
                return self.send_json({"error": str(exc), "records": []}, HTTPStatus.BAD_GATEWAY)

        if path == "/api/batch-preload/status":
            with STATE.batch_lock:
                return self.send_json(dict(STATE.batch_state))

        m_thumb = re.match(r"^/api/thumb/([0-9a-fA-F-]{36})$", path)
        if m_thumb:
            uuid = m_thumb.group(1)
            tp = STATE.get_or_fetch_thumb(uuid)
            if tp:
                return self.send_file(tp, cache_max_age=86400)
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            return

        m_status = re.match(r"^/api/models/([0-9a-fA-F-]{36})/status$", path)
        if m_status:
            return self.send_json(STATE.manager.get_status(m_status.group(1)))

        m_manifest = re.match(r"^/api/models/([0-9a-fA-F-]{36})/manifest$", path)
        if m_manifest:
            manifest = STATE.manager.get_manifest(m_manifest.group(1))
            if not manifest:
                return self.send_json({"error": "Model not loaded yet"}, HTTPStatus.NOT_FOUND)
            return self.send_json(manifest)

        m_file = re.match(r"^/api/models/([0-9a-fA-F-]{36})/files/(.+)$", path)
        if m_file:
            uuid, rel = m_file.group(1), m_file.group(2)
            root = STATE.manager.model_dir(uuid).resolve()
            target = (root / rel).resolve()
            if not str(target).startswith(str(root)):
                return self.send_json({"error": "Forbidden"}, HTTPStatus.FORBIDDEN)
            return self.send_file(target, cache_max_age=86400)

        # Static frontend files
        if path == "/" or path == "":
            return self.send_file(STATIC_DIR / "index.html", cache_max_age=0)

        rel_static = path.lstrip("/")
        target = (STATIC_DIR / rel_static).resolve()
        if str(target).startswith(str(STATIC_DIR.resolve())) and target.is_file():
            return self.send_file(target, cache_max_age=0)

        self.send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path == "/api/batch-preload":
            body = self.read_json_body()
            uuids = [str(u).strip() for u in (body.get("uuids") or []) if UUID_RE.match(str(u).strip())]
            if not uuids:
                return self.send_json({"error": "Provide a list of UUIDs"}, HTTPStatus.BAD_REQUEST)
            with STATE.batch_lock:
                if STATE.batch_state.get("running"):
                    return self.send_json(dict(STATE.batch_state))
                STATE.batch_state = {"running": True, "done": 0, "total": len(uuids), "current": "", "errors": []}

            def worker():
                import time
                for u in uuids:
                    item = STATE.find_item_summary(u)
                    title = (item or {}).get("title") or u
                    with STATE.batch_lock:
                        STATE.batch_state["current"] = title
                    if not STATE.manager.is_cached(u):
                        STATE.manager.start_load(u, include_nifti=False, item_summary=item)
                        while True:
                            st = STATE.manager.get_status(u)
                            if st.get("state") in ("ready", "error"):
                                if st.get("state") == "error":
                                    with STATE.batch_lock:
                                        STATE.batch_state["errors"].append(f"{title}: {st.get('error')}")
                                break
                            time.sleep(0.5)
                    with STATE.batch_lock:
                        STATE.batch_state["done"] += 1
                with STATE.batch_lock:
                    STATE.batch_state["running"] = False
                    STATE.batch_state["current"] = "Complete"

            threading.Thread(target=worker, daemon=True).start()
            with STATE.batch_lock:
                return self.send_json(dict(STATE.batch_state))

        if path == "/api/catalog/refresh":
            try:
                cat = STATE.refresh_catalog()
                return self.send_json(cat)
            except Exception as exc:
                return self.send_json({"error": str(exc)}, HTTPStatus.BAD_GATEWAY)

        if path == "/api/import":
            body = self.read_json_body()
            raw_input = str(body.get("url") or body.get("uuid") or "").strip()
            m = UUID_RE.search(raw_input)
            if not m:
                return self.send_json(
                    {"error": "Please provide a valid Edinburgh DataShare item URL or UUID."},
                    HTTPStatus.BAD_REQUEST,
                )
            uuid = m.group(1).lower()
            try:
                summary = STATE.find_item_summary(uuid) or fetch_single_item_metadata(uuid)
            except Exception as exc:
                return self.send_json({"error": f"Failed to fetch item metadata: {exc}"}, HTTPStatus.BAD_GATEWAY)
            status = STATE.manager.start_load(uuid, include_nifti=bool(body.get("includeNifti", True)), item_summary=summary)
            return self.send_json({"uuid": uuid, "item": summary, "status": status})

        m_load = re.match(r"^/api/models/([0-9a-fA-F-]{36})/load$", path)
        if m_load:
            uuid = m_load.group(1)
            body = self.read_json_body()
            include_nifti = bool(body.get("includeNifti", True))
            summary = STATE.find_item_summary(uuid)
            status = STATE.manager.start_load(uuid, include_nifti=include_nifti, item_summary=summary)
            return self.send_json(status)

        self.send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def run_server(host: str, port: int):
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((host, port), StudioHandler)
    print(f"=======================================================")
    print(f"  eMouseAtlas 3D Studio running at http://{host}:{port}")
    print(f"  Data cache directory: {DATA_DIR}")
    print(f"=======================================================")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down eMouseAtlas 3D Studio...")
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="eMouseAtlas 3D Studio Web Server")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    args = parser.parse_args()
    run_server(args.host, args.port)
