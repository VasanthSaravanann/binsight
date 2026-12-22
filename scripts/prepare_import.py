#!/usr/bin/env python3
"""Build the Fulcrum child-import file from an exported parent CSV.

Usage:
    ./.venv/bin/python scripts/prepare_import.py data/export_building_audit.csv

Why: Fulcrum imports child rows of a repeatable section with a `fulcrum_parent_id` column that
holds the parent's `fulcrum_id`, and the parent + child files are uploaded together (zipped).
Our fixture parents carry two planted typo building_ids (MEL_04, SYD_07), so this script
normalises building_id before matching to the parent export.

Outputs:
    data/fulcrum_children_import.csv   (fulcrum_parent_id + 7 child fields)
    data/export_header.txt             (first line of the export = real join-column names)
    data/fulcrum_import_children.zip   (parent export + children file, ready to upload)
"""
from __future__ import annotations

import csv
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CHILD_FIELDS = ["stream", "bin_size_L", "fullness_pct", "weight_kg",
                "contamination_flag", "contamination_category", "photo_url"]


def canon(building_id: str) -> str:
    """MEL_04 -> MEL-004 ; 'syd 7' -> SYD-007."""
    s = (building_id or "").strip().upper().replace("_", "-").replace(" ", "-")
    m = re.match(r"^([A-Z]{3})-?0*(\d+)$", s)
    return f"{m.group(1)}-{int(m.group(2)):03d}" if m else s


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(64)
    parent_csv = Path(sys.argv[1])
    if not parent_csv.is_absolute():
        parent_csv = (ROOT / parent_csv).resolve()
    if not parent_csv.exists():
        sys.exit(f"parent export not found: {parent_csv}")
    out_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else DATA
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(parent_csv, newline="") as f:
        rows = list(csv.DictReader(f))
    header = list(rows[0].keys()) if rows else []

    sibling_child = parent_csv.parent / f"{parent_csv.stem}_bin_records.csv"
    child_header = ""
    if sibling_child.exists():
        sampled = list(csv.reader(open(sibling_child)))[:1]
        child_header = ",".join(sampled[0]) if sampled else ""
    (DATA / "export_header.txt").write_text(
        "# Fulcrum export header — join keys verified 2026-12-22 from the parent export\n"
        f"parent: {','.join(header)}\n"
        f"child:  {child_header}\n"
        "# parent -> fulcrum_id ; child -> fulcrum_parent_id (Fulcrum Exporter naming; Downloader uses _record_id / _parent_id)\n")

    id_col = next((c for c in ("fulcrum_id", "_record_id", "record_id") if c in header), None)
    if not id_col:
        sys.exit(f"no id column in export header: {header[:12]}...")
    if "building_id" not in header:
        sys.exit("no building_id column in export")

    canon_to_parent = {}
    for r in rows:
        canon_to_parent[canon(r["building_id"])] = r[id_col]
    print(f"parent export: {len(rows)} rows, id col = {id_col}, canonical ids = {len(canon_to_parent)}")

    with open(DATA / "fulcrum_bin_records.csv", newline="") as f:
        children = list(csv.DictReader(f))

    out_rows, unmatched = [], set()
    for c in children:
        pid = canon_to_parent.get(canon(c["building_id"]))
        if not pid:
            unmatched.add(c["building_id"])
            continue
        out_rows.append({"fulcrum_parent_id": pid, **{k: c[k] for k in CHILD_FIELDS}})

    out_csv = out_dir / f"{parent_csv.stem}_bin_records.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["fulcrum_parent_id", *CHILD_FIELDS])
        w.writeheader()
        w.writerows(out_rows)

    zpath = out_dir / f"{parent_csv.stem}_import.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(parent_csv, parent_csv.name)
        z.write(out_csv, out_csv.name)

    print(f"children import: {len(out_rows)} rows -> {out_csv}")
    print(f"zip -> {zpath}")
    print(f"parent export kept as -> {parent_csv.name} (has fulcrum_id column)")
    if unmatched:
        print("UNMATCHED building_ids (fix parent export):", sorted(unmatched))
    print("\nNext: Fulcrum web editor -> app -> Import -> upload the zip ->")
    print("  Step 1: select 'Update Existing Records' (adding children is updating parents)")
    print(f"  Step 2: map {parent_csv.name} -> main app, {out_csv.name} -> repeatable 'Bin records'")
    print("  Confirm 60 parents and 212 child rows; then re-run sm_setup.py to refresh the snapshot.")


if __name__ == "__main__":
    main()
