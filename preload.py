#!/usr/bin/env python3
"""
CLI helper to index the e-Mouse Atlas catalog from Edinburgh DataShare
and pre-download the featured EMA108 dataset (or any specified UUID).
"""
import argparse
import time
from pathlib import Path
from indexer import FEATURED_UUID, ModelDownloadManager, build_catalog


def main():
    parser = argparse.ArgumentParser(description="Index eMouseAtlas catalog and preload datasets")
    parser.add_argument("--skip-catalog", action="store_true", help="Skip refreshing catalog.json")
    parser.add_argument("--uuid", default=FEATURED_UUID, help="Item UUID to preload")
    parser.add_argument("--no-nifti", action="store_true", help="Skip downloading NIfTI volumes")
    args = parser.parse_args()

    data_dir = Path(__file__).parent / "data"

    if not args.skip_catalog:
        print("[1/2] Indexing e-Mouse Atlas collections on Edinburgh DataShare...")
        cat = build_catalog(data_dir)
        print(f"      Indexed {cat['totalItems']} total items:")
        for c in cat["collections"]:
            print(f"      - {c['label']}: {c['count']} items")

    print(f"\n[2/2] Pre-loading dataset {args.uuid} ...")
    mgr = ModelDownloadManager(data_dir)
    mgr.start_load(args.uuid, include_nifti=not args.no_nifti)
    last_msg = ""
    while True:
        st = mgr.get_status(args.uuid)
        msg = f"      [{st.get('progress', 0):3d}%] {st.get('message', '')}"
        if msg != last_msg:
            print(msg, flush=True)
            last_msg = msg
        if st.get("state") in ("ready", "error"):
            break
        time.sleep(0.5)

    if st.get("state") == "error":
        raise SystemExit(f"Failed: {st.get('error')}")

    manifest = mgr.get_manifest(args.uuid)
    print("\nLoaded Manifest Summary:")
    print(f"  Title:    {manifest['item']['title']}")
    print(f"  Meshes:   {manifest['meshCount']} STL surfaces")
    print(f"  Domains:  {len(manifest['domains'])} anatomy labels")
    print(f"  Ref NII:  {(manifest['nifti']['reference'] or {}).get('file')}")
    print(f"  Anat NII: {(manifest['nifti']['anatomy'] or {}).get('file')}")
    if manifest["meshes"]:
        print("  Sample matched meshes:")
        for m in manifest["meshes"][:8]:
            print(f"    - #{m['index']:2d} {m['hex']} {m['emapaId']:12s} {m['name']}  <- {m['filename']}")


if __name__ == "__main__":
    main()
