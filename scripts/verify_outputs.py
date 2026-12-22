#!/usr/bin/env python3
"""Guardrail: verify the published artifacts before anything ships.

Checks (exit 1 on any failure):
  • outputs/metrics.json has the required keys and expected values (62 buildings, 46/46 caught,
    49 exception rows, FP ≤ 2, recall 100%)
  • outputs/metrics.json and portal/data/metrics.json are byte-identical
  • every portal/downloads/* matches its source in outputs/ or data/clean/
  • all headline artifacts exist (workbooks, pivot workbook, brief PDF, portal, docs, screenshots)
  • real-data strand workbook exists with its 4 sheets
  • pivot workbook really contains 3 pivot tables + 2 slicers (OOXML parts)
  • with --live: the deployed portal's /data/metrics.json sha256 equals the local one
  • with --live: the deployed portal returns 200 for index, metrics and the three download links

Run:  ./verify_outputs.py [--live]      (alias: python scripts/verify_outputs.py --live)
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
PORTAL = ROOT / "portal"
CLEAN = ROOT / "data" / "clean"
LIVE = "https://portal-psi-weld.vercel.app"

EXPECT = {
    "buildings": 62, "buildings_melbourne": 31, "buildings_sydney": 31,
    "bin_records_clean": 223, "survey_responses_clean": 274, "survey_responses_linked": 261,
    "planted_total": 46, "planted_audit": 16, "planted_survey": 30,
    "caught_total": 46, "caught_audit": 16, "caught_survey": 30,
    "exception_rows": 49, "max_false_positives": 2,
}

DOWNLOAD_MAP = {
    "QA_Exception_Log.xlsx": OUT / "QA_Exception_Log.xlsx",
    "BinSight_Executive_Dashboard.xlsx": OUT / "BinSight_Executive_Dashboard.xlsx",
    "BinSight_Executive_Dashboard_Pivot.xlsx": OUT / "BinSight_Executive_Dashboard_Pivot.xlsx",
    "Council_Brief.pdf": OUT / "Council_Brief.pdf",
    "bin_records_clean.csv": CLEAN / "bin_records_clean.csv",
    "survey_clean.csv": CLEAN / "survey_clean.csv",
    "exceptions.csv": CLEAN / "exceptions.csv",
    "building_scores.csv": CLEAN / "building_scores.csv",
}

REQUIRED_FILES = [
    "outputs/metrics.json", "outputs/QA_Exception_Log.xlsx", "outputs/BinSight_Executive_Dashboard.xlsx",
    "outputs/BinSight_Executive_Dashboard_Pivot.xlsx", "outputs/Council_Brief.pdf",
    "outputs/real_council_QA.xlsx",
    "portal/index.html", "portal/app.js", "portal/styles.css", "portal/data/metrics.json",
    "docs/PORTAL_OPS_RUNBOOK.md", "docs/STAKEHOLDERS.md", "docs/OPEN_QUESTIONS.md",
    "docs/RESIDENT_FEEDBACK_SUMMARY.md", "docs/EXCEL_GUIDE.md", "docs/REAL_DATA_QA.md",
    "docs/SCREENSHOTS/portal_data.png", "docs/SCREENSHOTS/portal_survey.png", "docs/SCREENSHOTS/portal_reporting.png",
    "data/defect_manifest.csv", "data/sm_snapshot.json", "data/real_council/ATTRIBUTION.md",
]


def main() -> int:
    live = "--live" in sys.argv
    fails: list[str] = []

    def check(cond: bool, msg: str) -> None:
        if not cond:
            fails.append(msg)

    # ---- files exist
    for f in REQUIRED_FILES:
        check((ROOT / f).exists(), f"missing artifact: {f}")

    # ---- metrics schema + values
    m = json.loads((OUT / "metrics.json").read_text())
    for k in ("meta", "definitions", "counts", "qa", "overall", "city_stats", "linkage", "buildings", "stream_stats"):
        check(k in m, f"metrics.json missing top-level key '{k}'")
    meta, qa, counts = m["meta"], m["qa"], m["counts"]
    check(isinstance(meta.get("sha256"), str) and len(meta["sha256"]) == 64, "metrics.meta.sha256 missing/invalid")
    for k in ("buildings", "buildings_melbourne", "buildings_sydney", "bin_records_clean",
              "survey_responses_clean", "survey_responses_linked"):
        check(counts.get(k) == EXPECT[k], f"counts.{k} = {counts.get(k)} expected {EXPECT[k]}")
    check(qa["planted"]["total"] == EXPECT["planted_total"], f"planted.total {qa['planted']['total']}")
    check(qa["planted"]["audit"] == EXPECT["planted_audit"], f"planted.audit {qa['planted']['audit']}")
    check(qa["planted"]["survey"] == EXPECT["planted_survey"], f"planted.survey {qa['planted']['survey']}")
    check(qa["caught"]["total"] == EXPECT["caught_total"], f"caught.total {qa['caught']['total']}")
    check(qa["caught"]["audit"] == EXPECT["caught_audit"], f"caught.audit {qa['caught']['audit']}")
    check(qa["caught"]["survey"] == EXPECT["caught_survey"], f"caught.survey {qa['caught']['survey']}")
    check(qa["exception_rows"] == EXPECT["exception_rows"], f"exception_rows {qa['exception_rows']}")
    check(qa["false_positives"] <= EXPECT["max_false_positives"], f"false_positives {qa['false_positives']}")
    check(qa["recall"]["audit"] == 1.0 and qa["recall"]["survey"] == 1.0 and qa["recall"]["total"] == 1.0,
          f"recall not 100%: {qa['recall']}")
    check(len(m["buildings"]) == EXPECT["buildings"], f"buildings list length {len(m['buildings'])}")
    check(len({b["building_id"] for b in m["buildings"]}) == EXPECT["buildings"], "duplicate building ids")

    # ---- single source of truth (byte-identical) + report sha
    a = (OUT / "metrics.json").read_bytes()
    b = (PORTAL / "data" / "metrics.json").read_bytes()
    check(a == b, "outputs/metrics.json and portal/data/metrics.json differ")
    sha = meta["sha256"]
    sha_check = hashlib.sha256()

    # ---- downloads match their sources
    for name, src in DOWNLOAD_MAP.items():
        dst = PORTAL / "downloads" / name
        check(dst.exists(), f"download missing: {name}")
        check(src.exists(), f"download source missing: {src}")
        if dst.exists() and src.exists():
            check(dst.read_bytes() == src.read_bytes(), f"download copy is stale: {name}")

    # ---- pivot workbook really has native pivots + slicers
    try:
        z = zipfile.ZipFile(OUT / "BinSight_Executive_Dashboard_Pivot.xlsx")
        names = z.namelist()
        n_piv = len([n for n in names if "pivotTables/pivotTable" in n and n.endswith(".xml")])
        n_sli = len([n for n in names if "slicers/slicer" in n and n.endswith(".xml")])
        check(n_piv >= 3, f"pivot workbook has {n_piv} pivot tables (need 3)")
        check(n_sli >= 2, f"pivot workbook has {n_sli} slicers (need 2)")
    except Exception as e:
        fails.append(f"pivot workbook unreadable: {e}")

    # ---- real-data strand workbook sheets
    try:
        from openpyxl import load_workbook
        wb = load_workbook(OUT / "real_council_QA.xlsx", read_only=True)
        for s in ("Summary", "Exceptions", "Rule Summary", "Manual Verification"):
            check(s in wb.sheetnames, f"real_council_QA.xlsx missing sheet {s}")
    except Exception as e:
        fails.append(f"real_council_QA.xlsx unreadable: {e}")

    # ---- live checks (optional)
    if live:
        def fetch(url: str, timeout=25):
            req = urllib.request.Request(url, headers={"User-Agent": "binsight-verify/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        try:
            st, body = fetch(f"{LIVE}/data/metrics.json")
            check(st == 200, f"live metrics HTTP {st}")
            lm = json.loads(body)
            check(lm["meta"]["sha256"] == sha, f"live sha {lm['meta']['sha256'][:12]} != local {sha[:12]}")
            for path in ("/", "/downloads/QA_Exception_Log.xlsx",
                         "/downloads/BinSight_Executive_Dashboard_Pivot.xlsx", "/downloads/Council_Brief.pdf"):
                st2, _ = fetch(f"{LIVE}{path}")
                check(st2 == 200, f"live {path} HTTP {st2}")
        except Exception as e:
            fails.append(f"live check failed: {e}")

    if fails:
        print("FAIL — verify_outputs:")
        for f in fails:
            print("  ✗", f)
        return 1
    print("PASS — verify_outputs")
    print(f"  buildings {counts['buildings']} | QA {qa['caught']['total']}/{qa['planted']['total']} | "
          f"rows {qa['exception_rows']} | FP {qa['false_positives']} | sha {sha[:12]}")
    print(f"  downloads checked: {len(DOWNLOAD_MAP)} | pivot tables/slicers verified | real-data workbook verified"
          + (" | live portal verified" if live else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
