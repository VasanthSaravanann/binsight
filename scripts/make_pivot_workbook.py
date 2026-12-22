#!/usr/bin/env python3
"""Build the native Excel PivotTable + slicer workbook via the local excel-mcp-server.

Why this exists: openpyxl cannot author PivotTables/slicers (the main pipeline workbook is therefore
"Pivot-ready" with Excel Tables). The excel-mcp-server (haris-musa/excel-mcp-server) can, through
direct OOXML parts. This script drives that server over stdio JSON-RPC so the pivot workbook is
reproducible from the clean CSVs.

Run:
    ./.venv/bin/python scripts/make_pivot_workbook.py

Requires the excel-mcp-server binary; resolution order:
  1. $EXCEL_MCP_BIN
  2. ./.venv/bin/excel-mcp-server
  3. ~/.local/share/excel-mcp/venv/bin/excel-mcp-server
Install (if missing):  ./.venv/bin/pip install excel-mcp-server
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "outputs"
TARGET = OUT / "BinSight_Executive_Dashboard_Pivot.xlsx"

SHEETS = ["Cover", "Data_BinRecords", "Data_Buildings",
          "Contam City x Stream", "Diversion by City", "Buildings by Trust Grade"]


def find_bin() -> str:
    cands = [os.environ.get("EXCEL_MCP_BIN", ""),
             str(ROOT / ".venv" / "bin" / "excel-mcp-server"),
             str(Path.home() / ".local/share/excel-mcp/venv/bin/excel-mcp-server")]
    for c in cands:
        if c and Path(c).exists():
            return c
    sys.exit("excel-mcp-server not found. Install with: ./.venv/bin/pip install excel-mcp-server "
             "or set EXCEL_MCP_BIN.")


class MCP:
    def __init__(self, binary: str):
        self.p = subprocess.Popen([binary, "stdio", "--allow-dir", str(ROOT)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, bufsize=1)
        self.id = 0
        self.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                 "clientInfo": {"name": "binsight", "version": "0"}})
        self.notify("notifications/initialized")

    def send(self, method, params=None):
        self.id += 1
        mid = self.id
        msg = {"jsonrpc": "2.0", "id": mid, "method": method}
        if params is not None:
            msg["params"] = params
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("excel-mcp-server closed: " + self.p.stderr.read()[:400])
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("id") == mid:
                return r

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()

    def call(self, name, arguments):
        r = self.send("tools/call", {"name": name, "arguments": arguments})
        if "error" in r:
            raise RuntimeError(f"{name}: {r['error']}")
        res = r.get("result", {})
        text = " ".join(c.get("text", "") for c in res.get("content", []) if isinstance(c, dict))
        if res.get("isError"):
            raise RuntimeError(f"{name} failed: {text[:500]}")
        return text

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


def num(v, cast=float):
    if v is None or v == "":
        return None
    try:
        return cast(float(v))
    except (TypeError, ValueError):
        return None


def load_data():
    bins = list(csv.DictReader(open(CLEAN / "bin_records_clean.csv")))
    blds = list(csv.DictReader(open(CLEAN / "building_scores.csv")))

    bin_header = ["Row ID", "Building ID", "City", "Audit date", "Stream", "Bin size (L)",
                  "Fullness (%)", "Weight (kg)", "Contaminated (1/0)", "Landfill kg", "Total kg",
                  "Contamination category"]
    bin_rows = []
    for r in bins:
        w = num(r["weight_kg"])
        contam = 1 if (r["contamination_flag"] or "").strip().lower() == "yes" else 0
        bin_rows.append([
            r["row_id"], r["building_id"], r["city"], r["audit_date"], r["stream"],
            num(r["bin_size_L"], int), num(r["fullness_pct"]), w, contam,
            (w if r["stream"] == "Landfill" else 0) if w is not None else None,
            w, r["contamination_category"],
        ])

    bld_header = ["Building ID", "City", "Suburb", "Council", "Trust grade", "QA flags",
                  "Responses", "Clarity (1-5)", "Recycling contam.", "Overall contam.",
                  "Diversion", "Landfill kg", "Total kg"]
    bld_rows = []
    for r in blds:
        bld_rows.append([
            r["building_id"], r["city"], r["suburb"], r["council"], r["trust_grade"],
            num(r["flag_count"], int), num(r["responses"], int), num(r["sentiment_clarity"]),
            num(r["recycling_contamination_rate"]), num(r["contamination_rate"]),
            num(r["diversion_rate"]), num(r["landfill_kg"]), num(r["total_kg"]),
        ])
    return bin_header, bin_rows, bld_header, bld_rows


def main():
    if not (CLEAN / "bin_records_clean.csv").exists():
        sys.exit("clean tables missing — run `./.venv/bin/python scripts/run_all.py --batch2` first")
    metrics = json.loads((OUT / "metrics.json").read_text())
    sha = metrics["meta"]["sha256"]
    bh, brows, dh, drows = load_data()

    mcp = MCP(find_bin())
    try:
        path = str(TARGET)
        mcp.call("create_workbook", {"path": path, "sheets": SHEETS, "overwrite": True})

        # Cover
        cover = [
            ["BinSight — Excel PivotTable & slicer workbook"],
            [],
            ["Source", "BinSight clean tables (metrics.json sha256 " + sha + ")"],
            ["Generated", datetime.now(timezone.utc).isoformat(timespec="seconds")],
            ["Built with", "excel-mcp-server (haris-musa/excel-mcp-server) — native PivotTables + slicers, no desktop Excel needed"],
            ["Sheets", "Data_BinRecords (223 rows) · Data_Buildings (62 rows) · 3 pivot sheets"],
            ["Refresh", "Excel → Data → Refresh All after editing the Data sheets"],
            ["Rebuild", "./.venv/bin/python scripts/make_pivot_workbook.py"],
            [],
            ["Note", "This is the worked PivotTable example; the generated BinSight_Executive_Dashboard.xlsx remains the canonical pipeline workbook (Excel Tables, Pivot-ready)."],
        ]
        mcp.call("write_range", {"path": path, "sheet": "Cover", "at": "A1", "rows": cover})

        # Data sheets
        mcp.call("write_range", {"path": path, "sheet": "Data_BinRecords", "at": "A1",
                                 "rows": [bh] + brows})
        mcp.call("write_range", {"path": path, "sheet": "Data_Buildings", "at": "A1",
                                 "rows": [dh] + drows})
        mcp.call("set_table", {"path": path, "sheet": "Data_BinRecords", "range": f"A1:l{1 + len(brows)}",
                               "name": "BinRecords"})
        mcp.call("set_table", {"path": path, "sheet": "Data_Buildings", "range": f"A1:m{1 + len(drows)}",
                               "name": "Buildings"})

        # Pivot 1 — contamination rate by City × Stream
        mcp.call("create_pivot_table", {
            "path": path, "sheet": "Contam City x Stream", "at": "A3",
            "source": f"Data_BinRecords!A1:L{1 + len(brows)}",
            "name": "PT_Contam",
            "row_fields": ["City"], "column_fields": ["Stream"],
            "value_fields": [
                {"field": "Contaminated (1/0)", "function": "average", "number_format": "0.0%"},
                {"field": "Total kg", "function": "sum", "number_format": "#,##0"},
            ],
            "layout": "tabular",
        })

        # Pivot 2 — diversion rate by City (calculated field: 1 - landfill/total)
        mcp.call("create_pivot_table", {
            "path": path, "sheet": "Diversion by City", "at": "A3",
            "source": f"Data_BinRecords!A1:L{1 + len(brows)}",
            "name": "PT_Diversion",
            "row_fields": ["City"],
            "value_fields": [
                {"field": "Total kg", "function": "sum", "number_format": "#,##0"},
                {"field": "Landfill kg", "function": "sum", "number_format": "#,##0"},
                {"field": "Diversion rate", "function": "sum", "number_format": "0.0%"},
            ],
            "calculated_fields": [{"name": "Diversion rate", "formula": "1 - 'Landfill kg'/'Total kg'"}],
            "layout": "tabular",
        })

        # Pivot 3 — buildings by Trust grade × City
        mcp.call("create_pivot_table", {
            "path": path, "sheet": "Buildings by Trust Grade", "at": "A3",
            "source": f"Data_Buildings!A1:M{1 + len(drows)}",
            "name": "PT_Trust",
            "row_fields": ["Trust grade"], "column_fields": ["City"],
            "value_fields": [
                {"field": "Building ID", "function": "count"},
                {"field": "Recycling contam.", "function": "average", "number_format": "0.0%"},
            ],
            "layout": "tabular",
        })

        # Slicers
        mcp.call("add_slicer", {"path": path, "sheet": "Contam City x Stream",
                                "target": {"sheet": "Contam City x Stream", "name": "PT_Contam"},
                                "field": "City", "at": "H3", "caption": "City", "name": "slicer_city",
                                "style": "SlicerStyleLight2", "columns": 1})
        mcp.call("add_slicer", {"path": path, "sheet": "Buildings by Trust Grade",
                                "target": {"sheet": "Buildings by Trust Grade", "name": "PT_Trust"},
                                "field": "Trust grade", "at": "H3", "caption": "Trust grade",
                                "name": "slicer_trust", "style": "SlicerStyleLight2", "columns": 1})

        info = mcp.call("describe_workbook", {"path": path})
        print(info[:1500])
        print(f"\nwrote {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size:,} bytes)")
    finally:
        mcp.close()


if __name__ == "__main__":
    main()
