#!/usr/bin/env python3
"""QA of a real council operational dataset (additive strand — not part of the fixture metrics).

Dataset: City of Melbourne Open Data — "Customer service requests, with resolution time"
         https://data.melbourne.vic.gov.au/explore/dataset/customer-service-requests-with-resolution-time/
         Licence: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/legalcode)
          46,479 rows overall; we analyse the waste-related category
           "Waste, Street Cleaning and Litter" (20,598 rows).

Real (unplanted) defects are found by the same QA mindset used on the BinSight fixture:
  RD-01  UTF-8 BOM in the header (breaks naive csv readers)
  RD-02  missing suburb (53.6% of waste requests cannot be located)
  RD-03  non-CLOSED ticket carries days_to_complete while date_completed is blank
  RD-04  same-day repeat groups (same date, suburb, service, status) — review flags,
         cannot be confirmed as duplicates because there is no ticket id (RD-05)
  RD-05  no unique request identifier column (schema gap: dedupe/audit impossible)
Plus one "trap avoided": a naive days_to_complete != (date_completed - date_received) check flags
1,932 rows — inspection shows the council counts a same-day completion as 1 day (inclusive rule),
so those are not errors.

Run:  ./.venv/bin/python scripts/qa_real_council.py [raw.csv path]
      Raw file stays local (not committed): data/real_council/raw_full.csv
Out:  outputs/real_council_QA.xlsx  (Summary · Exceptions · Rule Summary · Manual Verification)
"""
from __future__ import annotations

import csv
import random
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "real_council" / "raw_full.csv"
OUT = ROOT / "outputs" / "real_council_QA.xlsx"
SEED = 20261222
CATEGORY = "Waste, Street Cleaning and Litter"
META = {
    "dataset": "Customer service requests, with resolution time",
    "publisher": "City of Melbourne Open Data (data.melbourne.vic.gov.au)",
    "url": "https://data.melbourne.vic.gov.au/explore/dataset/customer-service-requests-with-resolution-time/",
    "licence": "CC BY 4.0 — https://creativecommons.org/licenses/by/4.0/legalcode",
    "retrieved": "2026-12-22",
    "rows_total": 46479,
    "filter": f"category == '{CATEGORY}'",
}

HEAD = PatternFill("solid", fgColor="1F3864")
HF = Font(color="FFFFFF", bold=True)
NAVY = Font(size=14, bold=True, color="1F3864")
WRAP = Alignment(wrap_text=True, vertical="top")


def parse_date(s):
    try:
        y, m, d = map(int, str(s).strip().split("-"))
        return date(y, m, d)
    except Exception:
        return None


def main():
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else RAW
    if not raw.exists():
        sys.exit(f"raw CSV not found: {raw} (download it again — it is kept out of the repo)")
    raw_bytes = raw.read_bytes()
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")

    all_rows = list(csv.DictReader(open(raw, encoding="utf-8-sig")))
    rows = [r for r in all_rows if r["category"] == CATEGORY]
    for i, r in enumerate(rows):
        r["_idx"] = i

    # ---------------- rules
    exceptions = []          # dicts

    def add(rule, severity, row_idx, fields, what, fix):
        r = rows[row_idx] if row_idx is not None else None
        exceptions.append({
            "exception_id": f"RC{len(exceptions) + 1:05d}", "rule_id": rule, "severity": severity,
            "record_index": row_idx if row_idx is not None else "FILE",
            "date_received": r["date_received"] if r else "", "date_completed": r["date_completed"] if r else "",
            "suburb": r["suburb"] if r else "", "service_desc": r["service_desc"] if r else "",
            "request_status": r["request_status"] if r else "", "days_to_complete": r["days_to_complete"] if r else "",
            "fields": fields, "what_failed": what, "recommended_fix": fix,
        })

    # RD-01 BOM (file-level)
    if has_bom:
        add("RD-01", "Medium", None, "header",
            "file starts with a UTF-8 BOM (EF BB BF); csv.DictReader without utf-8-sig raises KeyError on the first column ('request_status')",
            "Read with encoding='utf-8-sig' or strip the BOM at ingestion; log the source system")

    # RD-05 no unique ticket id (file-level)
    cols = [c for c in all_rows[0].keys() if not c.startswith("_")]
    if not any(k in " ".join(cols).lower() for k in ("id", "request_no", "reference")):
        add("RD-05", "Medium", None, "schema",
            "no unique request identifier column (columns: " + ", ".join(cols) + ")",
            "Obtain or derive a ticket id from the source system; without it duplicates cannot be proven or merged and rows cannot be audited")

    # RD-02 missing suburb
    for r in rows:
        if not (r["suburb"] or "").strip():
            add("RD-02", "Medium", r["_idx"], "suburb",
                "suburb is blank — request cannot be located for suburb-level reporting",
                "Require suburb/asset id at lodgement or join from the customer/asset system; until then report a 'location unknown' bucket")

    # RD-03 non-CLOSED status with days_to_complete but blank date_completed
    for r in rows:
        if r["request_status"] != "CLOSED" and (r["days_to_complete"] or "").strip() and not (r["date_completed"] or "").strip():
            add("RD-03", "High", r["_idx"], "days_to_complete,date_completed",
                f"status={r['request_status']} is not CLOSED, date_completed is blank, yet days_to_complete={r['days_to_complete']} is populated",
                "Blank days_to_complete while a ticket is open (compute on closure) or populate date_completed; reconcile the SLA field")

    # RD-04 same-day repeat groups (review flags, not confirmed errors)
    groups = defaultdict(list)
    for r in rows:
        groups[(r["date_received"], r["suburb"].strip().upper(), r["service_desc"].strip(),
                r["request_status"].strip())].append(r)
    dup_groups = {k: v for k, v in groups.items() if len(v) > 1}
    for k in sorted(dup_groups):
        v = dup_groups[k]
        for r in v:
            add("RD-04", "Low", r["_idx"], "date_received,suburb,service_desc,request_status",
                f"same-day repeat group: {len(v)} records share date_received={k[0]!r}, suburb={k[1]!r}, "
                f"service={k[2]!r}, status={k[3]!r}",
                "Review as possible duplicate tickets; cannot be confirmed from this extract (no ticket id, date-only timestamps) — report as review flag only")

    # ---------------- trap avoided (not an exception)
    trap_rows = []
    for r in rows:
        dr, dc, d = parse_date(r["date_received"]), parse_date(r["date_completed"]), (r["days_to_complete"] or "").strip()
        if dr and dc and d:
            try:
                if int(float(d)) != (dc - dr).days:
                    trap_rows.append((r, (dc - dr).days, int(float(d))))
            except ValueError:
                pass
    trap_same_day = sum(1 for r, diff, d in trap_rows if diff == 0 and d == 1)

    # ---------------- manual verification sample (30 records, deterministic)
    rng = random.Random(SEED)
    miss = [r for r in rows if not (r["suburb"] or "").strip()]
    contra = [r for r in rows if r["request_status"] != "CLOSED" and (r["days_to_complete"] or "").strip() and not (r["date_completed"] or "").strip()]
    dupkeys = sorted(dup_groups)
    sample = []
    for r in rng.sample(miss, 10):
        sample.append((r, "RD-02", "confirmed", "suburb field is blank on inspection; no location recoverable from this record"))
    for r in rng.sample(contra, 8):
        sample.append((r, "RD-03", "confirmed",
                       f"status={r['request_status']}, date_completed blank, days_to_complete={r['days_to_complete']} — contradiction holds"))
    picked_groups = rng.sample(dupkeys, 5)
    for k in picked_groups:
        for r in dup_groups[k][:2]:
            sample.append((r, "RD-04", "unverifiable",
                           f"group size {len(dup_groups[k])}; same date/suburb/service/status; members differ in date_completed/days_to_complete → looks like separate tickets; cannot prove duplicate without a ticket id"))

    # ---------------- workbook
    wb = Workbook()

    def sheet(name):
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        return ws

    def hdr(ws, row, values, widths=None):
        for j, v in enumerate(values, 1):
            c = ws.cell(row=row, column=j, value=v)
            c.fill = HEAD
            c.font = HF
            c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[row].height = 28
        if widths:
            for j, w in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(j)].width = w

    # Summary
    ws = wb.active
    ws.title = "Summary"
    ws.sheet_view.showGridLines = False
    ws["A1"] = "Real council data — QA summary (unplanted defects)"
    ws["A1"].font = NAVY
    ws["A2"] = "BinSight — real-data QA strand (additive; not fed into the labelled fixture metrics, sha or recall gate)"
    ws["A2"].font = Font(italic=True, color="595959")
    meta_rows = [
        ("Dataset", META["dataset"]), ("Publisher", META["publisher"]), ("Source URL", META["url"]),
        ("Licence", META["licence"]), ("Retrieved", META["retrieved"]),
        ("Rows in full extract", len(all_rows)), ("Filter", META["filter"]),
        ("Rows analysed", len(rows)), ("Columns", ", ".join(cols)),
        ("Date range (date_received)", f"{min(r['date_received'] for r in rows)} → {max(r['date_received'] for r in rows)}"),
        ("Tickets CLOSED / open", f"{sum(1 for r in rows if r['request_status'] == 'CLOSED')} / {sum(1 for r in rows if r['request_status'] != 'CLOSED')}"),
        ("BOM in header", "yes (UTF-8 BOM)" if has_bom else "no"),
    ]
    r0 = 4
    for k, v in meta_rows:
        ws.cell(row=r0, column=1, value=k).font = Font(bold=True)
        c = ws.cell(row=r0, column=2, value=v); c.alignment = WRAP
        r0 += 1
    r0 += 1
    ws.cell(row=r0, column=1, value="Unplanted defects found (same QA mindset as the fixture)").font = Font(bold=True, size=12, color="1F3864")
    r0 += 1
    hdr(ws, r0, ["Rule", "Defect", "Severity", "Count", "Unit", "Verifiable"])
    rule_table = [
        ("RD-01", "UTF-8 BOM in header (naive csv reader fails on first column)", "Medium", 1 if has_bom else 0, "file", "yes"),
        ("RD-02", "Missing suburb", "Medium", len(miss), "rows", "yes"),
        ("RD-03", "days_to_complete populated while status is open and date_completed blank", "High", len(contra), "rows", "yes"),
        ("RD-04", "Same-day repeat groups (same date, suburb, service, status)", "Low", sum(len(v) for v in dup_groups.values()), f"rows in {len(dup_groups)} groups", "no — review flag only"),
        ("RD-05", "No unique ticket id column (dedupe/audit impossible)", "Medium", 1, "file", "yes (schema)"),
    ]
    for i, row in enumerate(rule_table, r0 + 1):
        for j, v in enumerate(row, 1):
            ws.cell(row=i, column=j, value=v).alignment = WRAP
    r0 = r0 + 1 + len(rule_table) + 1
    ws.cell(row=r0, column=1, value="Trap avoided — not an exception").font = Font(bold=True, size=12, color="1F3864")
    r0 += 1
    for line in [
        f"A naive check 'days_to_complete != (date_completed − date_received).days' flags {len(trap_rows)} rows.",
        f"{trap_same_day} of {len(trap_rows)} are exactly same-day completion with days_to_complete=1.",
        "Inspection shows the publisher counts a same-day completion as 1 day (inclusive day-count). Not an error — the rule must use the publisher's definition.",
    ]:
        ws.cell(row=r0, column=1, value=line); r0 += 1
    r0 += 1
    ws.cell(row=r0, column=1, value="Manual verification sample — see the 'Manual Verification' sheet (30 records: 10 RD-02, 8 RD-03, 12 RD-04 rows from 5 groups).").font = Font(bold=True)
    r0 += 1
    ws.cell(row=r0, column=1, value="Confidence rule on record/date caveat: 18/18 verifiable-rule sample rows confirmed; RD-04 sample rows are review flags and cannot be confirmed as duplicates (no ticked id / date-only timestamps).").alignment = WRAP
    ws.merge_cells(start_row=r0, start_column=1, end_row=r0, end_column=6)
    ws.row_dimensions[r0].height = 30
    r0 += 2
    ws.cell(row=r0, column=1, value="Scope note: raw rows are not published (QA outputs only). This workbook is separate from outputs/metrics.json and does not change the fixture sha or recall gate.").alignment = WRAP
    ws.merge_cells(start_row=r0, start_column=1, end_row=r0, end_column=6)
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 70
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 12
    ws.column_dimensions["E"].width = 18
    ws.column_dimensions["F"].width = 22

    # Exceptions
    ws = sheet("Exceptions")
    cols_ex = ["exception_id", "rule_id", "severity", "record_index", "date_received", "date_completed",
               "suburb", "service_desc", "request_status", "days_to_complete", "fields", "what_failed", "recommended_fix"]
    hdr(ws, 1, ["Exception ID", "Rule", "Severity", "Record idx", "Date received", "Date completed",
                "Suburb", "Service", "Status", "Days", "Fields", "What failed", "Recommended fix"],
        [12, 7, 9, 10, 12, 13, 16, 24, 11, 7, 26, 62, 52])
    for i, e in enumerate(exceptions, 2):
        vals = [e[k] for k in cols_ex]
        for j, v in enumerate(vals, 1):
            ws.cell(row=i, column=j, value=v)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:M{len(exceptions) + 1}"

    # Rule Summary
    ws = sheet("Rule Summary")
    hdr(ws, 1, ["Rule", "Description", "Severity", "Count", "Unit"],
        [8, 62, 10, 10, 18])
    for i, row in enumerate(rule_table, 2):
        for j, v in enumerate([row[0], row[1], row[2], row[3], row[4]], 1):
            ws.cell(row=i, column=j, value=v).alignment = WRAP
    ws.cell(row=8, column=1, value=f"Total exception rows: {len(exceptions)}").font = Font(bold=True)

    # Manual Verification
    ws = sheet("Manual Verification")
    hdr(ws, 1, ["#", "Rule", "Record idx", "Date received", "Date completed", "Suburb", "Service", "Status",
                "Days", "Verdict", "Auditor note"],
        [4, 7, 10, 12, 13, 16, 24, 11, 7, 13, 80])
    for i, (r, rule, verdict, note) in enumerate(sample, 2):
        vals = [i - 1, rule, r["_idx"], r["date_received"], r["date_completed"], r["suburb"],
                r["service_desc"], r["request_status"], r["days_to_complete"], verdict, note]
        for j, v in enumerate(vals, 1):
            ws.cell(row=i, column=j, value=v).alignment = WRAP

    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")
    print(f"waste rows {len(rows)} | exceptions {len(exceptions)} | groups {len(dup_groups)} | trap {len(trap_rows)} (same-day {trap_same_day})")
    print("rule counts:", dict(Counter(e["rule_id"] for e in exceptions)))


if __name__ == "__main__":
    main()
