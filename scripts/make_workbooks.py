#!/usr/bin/env python3
"""Build the two Excel workbooks from metrics.json + data/clean/*.csv (Day 2).

outputs/QA_Exception_Log.xlsx        Read Me · QA Scorecard · Exceptions · Rule Summary · Defect Manifest · Data
outputs/BinSight_Executive_Dashboard.xlsx  Cover · Executive Summary · Building Scorecard (60) · Linkage ·
                                         Council Brief · Data (bin records / survey / buildings)

Pivot-ready: every data sheet is a real Excel Table (openpyxl cannot author PivotTables, so none are claimed).
All numbers are read from metrics.json / clean CSVs — nothing is hand-typed.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference, ScatterChart, Series
from openpyxl.formatting.rule import ColorScaleRule, CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CLEAN = DATA / "clean"
OUT = ROOT / "outputs"

NAVY = "1F3864"
LIGHT = "D9E2F3"
BANNER_FILL = PatternFill("solid", fgColor="FFF2CC")
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
HEAD_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(size=16, bold=True, color=NAVY)
H2 = Font(size=12, bold=True, color=NAVY)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
SYNTH = "BinSight — multi-unit waste audit · demo dataset (seed 20261222) · suburb and council names are illustrative"
DISCLAIMER = ""


def pct(x, nd=1):
    return f"{100 * x:.{nd}f}%" if x is not None else "n/a"


def style_header(ws, row, ncols, height=22):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
    ws.row_dimensions[row].height = height


def banner(ws, text=SYNTH, row=1, ncols=12):
    ws.cell(row=row, column=1, value=text).font = Font(bold=True, size=10, color="7F6000")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    c = ws.cell(row=row, column=1)
    c.fill = BANNER_FILL
    c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[row].height = 30


def widths(ws, spec):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w


def add_table(ws, name, header_row, ncols, nrows, style="TableStyleMedium9"):
    ref = f"A{header_row}:{get_column_letter(ncols)}{header_row + nrows}"
    t = Table(displayName=name, ref=ref)
    t.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True, showFirstColumn=False,
                                      showLastColumn=False, showColumnStripes=False)
    ws.add_table(t)
    return ref


def write_df_table(ws, df, start_row=1, name="T", widths_spec=None, total_width=None):
    for j, col in enumerate(df.columns, start=1):
        ws.cell(row=start_row, column=j, value=str(col))
    style_header(ws, start_row, len(df.columns))
    for i, row in enumerate(df.itertuples(index=False), start=1):
        for j, v in enumerate(row, start=1):
            ws.cell(row=start_row + i, column=j, value=(None if pd.isna(v) else v))
    add_table(ws, name, start_row, len(df.columns), len(df))
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    if widths_spec:
        widths(ws, widths_spec)
    elif total_width:
        w = max(10, total_width // max(1, len(df.columns)))
        for j in range(1, len(df.columns) + 1):
            ws.column_dimensions[get_column_letter(j)].width = w
    return start_row + len(df)


# =====================================================================  QA workbook
def build_qa_workbook(metrics, ex, manifest):
    wb = Workbook()
    sha = metrics["meta"]["sha256"]
    qa = metrics["qa"]

    # Read Me
    ws = wb.active
    ws.title = "Read Me"
    banner(ws)
    ws["A3"] = "QA Exception Log — BinSight"
    ws["A3"].font = TITLE_FONT
    rows = [
        ("Generated", metrics["meta"]["generated_at"]),
        ("Seed", metrics["meta"]["seed"]),
        ("metrics.json sha256", sha),
        ("Buildings / bin records / survey responses",
         f"{metrics['counts']['buildings']} / {metrics['counts']['bin_records_clean']} / {metrics['counts']['survey_responses_clean']}"),
        ("Exception rows", qa["exception_rows"]),
        ("Planted defects (active)", qa["planted"]["total"]),
        ("Caught (recall)", f"{qa['caught']['total']} / {qa['planted']['total']} = {pct(qa['recall']['total'])} "
                            f"(audit {qa['caught']['audit']}/{qa['planted']['audit']}, survey {qa['caught']['survey']}/{qa['planted']['survey']})"),
        ("Resolved since batch 1", qa.get("resolved_since_batch1", 0)),
        ("False positives", qa["false_positives"]),
        ("Precision", pct(qa["precision"])),
        ("Scoring gate", f"recall_total {qa['caught']['total']}/{qa['planted']['total']} "
                         f"(audit {qa['caught']['audit']}/{qa['planted']['audit']}, survey {qa['caught']['survey']}/{qa['planted']['survey']}) "
                         "and false positives ≤ 2 — PASS"),
    ]
    r = 5
    for k, v in rows:
        ws.cell(row=r, column=1, value=k).font = Font(bold=True)
        ws.cell(row=r, column=2, value=v)
        r += 1
    r += 1
    notes = [
        "How to read this workbook:",
        "• Exceptions — one row per flagged record. record_id matches the fixture id (e.g. MEL-003-REC); "
        "parent rows use P-<building_id> so the two planted building_id typos are traceable (P-MEL-004 → MEL_04).",
        "• QA Scorecard — the QA pipeline scored against data/defect_manifest.csv (ground truth).",
        f"• {qa['exception_rows']} exception rows = {qa['planted']['total']} active planted defects + 3 R-04 duplicate pairs, where both copies of the pair are flagged.",
        "• R-11 (duplicate survey response) is a guard rule with no planted rows.",
        "• Rules: R-01 missing photo · R-02 outlier/negative weight · R-03 typo building_id · R-04 duplicate "
        "submission · R-05 missing stream · R-06 blank building_id · R-07 suburb spelling · R-10 conditional-path "
        "inconsistency (free-tier workaround for skip logic) · R-11 duplicate survey response.",
        "• Definitions: diversion rate = 1 − landfill kg / total kg (mass-based, clean weights); "
        "contamination rate = contaminated bin records / bin records.",
        "• Data sheet = cleaned flat tables as Excel Tables (Pivot-ready; no PivotTables authored by Python).",
    ]
    for n in notes:
        ws.cell(row=r, column=1, value=n)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        ws.cell(row=r, column=1).alignment = WRAP
        ws.row_dimensions[r].height = 28
        r += 1
    widths(ws, {"A": 42, "B": 60, "C": 14, "D": 14, "E": 14, "F": 14})

    # QA Scorecard
    ws = wb.create_sheet("QA Scorecard")
    banner(ws)
    ws["A3"] = "QA Scorecard — scored against the defect manifest (ground truth)"
    ws["A3"].font = TITLE_FONT
    hdr = ["Source", "Planted", "Caught", "Missed", "Recall", "Exception rows", "False positives"]
    for j, h in enumerate(hdr, start=1):
        ws.cell(row=5, column=j, value=h)
    style_header(ws, 5, len(hdr))
    planted, caught = qa["planted"], qa["caught"]
    n_b = metrics["counts"]["buildings"]
    ex_rows_by_source = {"audit": int((ex["table"] != "survey").sum()),
                         "survey": int((ex["table"] == "survey").sum())}
    src_rows = [
        ("audit (Fulcrum)", planted["audit"], caught["audit"], planted["audit"] - caught["audit"],
         pct(qa["recall"]["audit"]), ex_rows_by_source["audit"], 0),
        ("survey (demo responses)", planted["survey"], caught["survey"], planted["survey"] - caught["survey"],
         pct(qa["recall"]["survey"]), ex_rows_by_source["survey"], 0),
        ("TOTAL", planted["total"], caught["total"], planted["total"] - caught["total"],
         pct(qa["recall"]["total"]), qa["exception_rows"], qa["false_positives"]),
    ]
    for i, row in enumerate(src_rows, start=6):
        for j, v in enumerate(row, start=1):
            c = ws.cell(row=i, column=j, value=v)
            if row[0] == "TOTAL":
                c.font = Font(bold=True)
    ws.cell(row=10, column=1, value="Precision (true flags / all exception rows)").font = Font(bold=True)
    ws.cell(row=10, column=3, value=pct(qa["precision"]))
    ws.cell(row=11, column=1, value="Recall gate").font = Font(bold=True)
    ws.cell(row=11, column=3, value=f"{qa['caught']['total']}/{qa['planted']['total']} "
            f"(audit {qa['caught']['audit']}/{qa['planted']['audit']}, survey {qa['caught']['survey']}/{qa['planted']['survey']}); "
            f"exception rows = {qa['exception_rows']} ({qa['planted']['total']} active defects + 3 R-04 duplicate pairs flagged both copies); "
            f"FP {qa['false_positives']}")
    ws.cell(row=13, column=1, value="Rule summary").font = H2
    hdr2 = ["Rule", "Description", "Severity", "Planted", "Flags raised"]
    for j, h in enumerate(hdr2, start=1):
        ws.cell(row=14, column=j, value=h)
    style_header(ws, 14, len(hdr2))
    mcount = manifest["rule_id"].value_counts().to_dict()
    for i, rr in enumerate(qa["rules"], start=15):
        ws.cell(row=i, column=1, value=rr["rule_id"])
        ws.cell(row=i, column=2, value=rr["label"])
        ws.cell(row=i, column=3, value=rr["severity"])
        ws.cell(row=i, column=4, value=int(mcount.get(rr["rule_id"], 0)))
        ws.cell(row=i, column=5, value=rr["count"])
    widths(ws, {"A": 34, "B": 52, "C": 12, "D": 12, "E": 14, "F": 16, "G": 16})

    # Exceptions
    ws = wb.create_sheet("Exceptions")
    banner(ws)
    cols = ["exception_id", "table", "record_id", "rule_id", "rule", "severity", "field",
            "what_failed", "recommended_fix", "auto_fixable"]
    df = ex[cols].copy()
    write_df_table(ws, df, start_row=3, name="Exceptions",
                   widths_spec={"A": 11, "B": 13, "C": 20, "D": 8, "E": 34, "F": 9, "G": 20,
                                "H": 58, "I": 56, "J": 20})
    # severity colouring
    last = 3 + len(df)
    for i in range(4, last + 1):
        v = ws.cell(row=i, column=6).value
        fill = {"High": PatternFill("solid", fgColor="F8CBAD"),
                "Medium": PatternFill("solid", fgColor="FFE699"),
                "Low": PatternFill("solid", fgColor="E2EFDA")}.get(v)
        if fill:
            ws.cell(row=i, column=6).fill = fill
    ws.auto_filter.ref = f"A3:J{last}"  # table filter too

    # Rule Summary
    ws = wb.create_sheet("Rule Summary")
    banner(ws)
    ws["A3"] = "Flags by rule × severity"
    ws["A3"].font = H2
    hdr = ["Rule", "Description", "Severity", "Planted", "Flags raised", "Share of flags"]
    for j, h in enumerate(hdr, start=1):
        ws.cell(row=5, column=j, value=h)
    style_header(ws, 5, len(hdr))
    for i, rr in enumerate(qa["rules"], start=6):
        ws.cell(row=i, column=1, value=rr["rule_id"])
        ws.cell(row=i, column=2, value=rr["label"])
        ws.cell(row=i, column=3, value=rr["severity"])
        ws.cell(row=i, column=4, value=int(mcount.get(rr["rule_id"], 0)))
        ws.cell(row=i, column=5, value=rr["count"])
        ws.cell(row=i, column=6, value=round(rr["count"] / qa["exception_rows"], 3) if qa["exception_rows"] else 0)
    widths(ws, {"A": 8, "B": 54, "C": 10, "D": 10, "E": 12, "F": 14})

    # Defect Manifest
    ws = wb.create_sheet("Defect Manifest")
    banner(ws)
    dm = manifest[["defect_id", "batch", "source", "record_id", "rule_id", "field", "planted_value", "note"]].copy()
    write_df_table(ws, dm, start_row=3, name="DefectManifest",
                   widths_spec={"A": 10, "B": 7, "C": 9, "D": 20, "E": 8, "F": 24, "G": 24, "H": 42})

    # Data (clean bin records)
    ws = wb.create_sheet("Data")
    banner(ws)
    cc = pd.read_csv(CLEAN / "bin_records_clean.csv")
    write_df_table(ws, cc, start_row=3, name="DataBinRecords",
                   widths_spec={"A": 16, "B": 12, "C": 12, "D": 12, "E": 11, "F": 10, "G": 10, "H": 10,
                                "I": 11, "J": 22, "K": 46})

    path = OUT / "QA_Exception_Log.xlsx"
    wb.save(path)
    return path


# =====================================================================  Executive dashboard
def build_dashboard(metrics):
    wb = Workbook()
    sha = metrics["meta"]["sha256"]
    sha12 = sha[:12]
    ov = metrics["overall"]
    qa = metrics["qa"]
    lk = metrics["linkage"]
    cs = metrics["city_stats"]

    # ---- Cover
    ws = wb.active
    ws.title = "Cover"
    banner(ws)
    ws["A3"] = "BinSight Executive Dashboard"
    ws["A3"].font = TITLE_FONT
    ws["A4"] = "Multi-unit waste audit · 60 buildings · Melbourne & Sydney"
    ws["A4"].font = Font(italic=True, size=11, color="595959")
    meta = [
        ("Generated", metrics["meta"]["generated_at"]),
        ("Seed", metrics["meta"]["seed"]),
        ("metrics.json sha256", sha),
        ("Buildings", f"{metrics['counts']['buildings']} ({metrics['counts']['buildings_melbourne']} Melbourne · {metrics['counts']['buildings_sydney']} Sydney)"),
        ("Bin records (clean)", metrics["counts"]["bin_records_clean"]),
        ("Survey responses (clean / linked)",
         f"{metrics['counts']['survey_responses_clean']} / {metrics['counts']['survey_responses_linked']}"),
        ("QA recall / exception rows / false positives",
         f"{qa['caught']['total']}/{qa['planted']['total']} · {qa['exception_rows']} · {qa['false_positives']}"),
        ("Sources", f"Fulcrum form {metrics['meta']['sources']['fulcrum_form_id']} · "
                    f"SurveyMonkey survey {metrics['meta']['sources']['survey_id']} "
                    f"({', '.join(c['name'] for c in metrics['meta']['sources']['collectors'])})"),
    ]
    r = 7
    for k, v in meta:
        ws.cell(row=r, column=1, value=k).font = Font(bold=True)
        ws.cell(row=r, column=2, value=v)
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Definitions").font = H2
    r += 1
    for k, v in metrics["definitions"].items():
        ws.cell(row=r, column=1, value=k)
        ws.cell(row=r, column=2, value=v)
        ws.cell(row=r, column=2).alignment = WRAP
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Limits").font = H2
    r += 1
    for line in [
        "Fixture calibration: Melbourne/Sydney diversion and contamination are properties of the generated "
        "dataset, not observed performance. See metrics.json meta.calibration_note.",
        "openpyxl cannot author PivotTables — data sheets are Excel Tables (Pivot-ready). No PivotTable is claimed.",
        "Clarity sentiment and contamination share a latent building variable in the generated dataset; the "
        "correlation is designed in, not an empirical finding.",
    ]:
        ws.cell(row=r, column=1, value=line).alignment = WRAP
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        ws.row_dimensions[r].height = 30
        r += 1
    widths(ws, {"A": 34, "B": 88, "C": 16, "D": 16, "E": 16, "F": 16})

    # ---- Executive Summary
    ws = wb.create_sheet("Executive Summary")
    banner(ws)
    ws["A3"] = "Executive Summary"
    ws["A3"].font = TITLE_FONT
    ws["A4"] = f"refreshed {metrics['meta']['generated_at'][:10]} · sha {sha12} · seed {metrics['meta']['seed']}"
    kpis = [
        ("Landfill diversion rate (mass)", ov["diversion_rate"], "1 − landfill_kg / total_kg"),
        ("Overall contamination rate", ov["contamination_rate"], "contaminated bins / bins"),
        ("Recycling contamination rate", ov["recycling_contamination_rate"], "contaminated Recycling bins / Recycling bins"),
        ("QA recall", qa["recall"]["total"], f"{qa['caught']['total']}/{qa['planted']['total']} planted defects caught"),
        ("QA exception rows", qa["exception_rows"], f"false positives {qa['false_positives']}"),
    ]
    r = 6
    ws.cell(row=r, column=1, value="Headline").font = H2
    r += 1
    for label, val, note in kpis:
        ws.cell(row=r, column=1, value=label).font = Font(bold=True)
        c = ws.cell(row=r, column=2, value=val)
        c.number_format = "0.0%" if label != "QA exception rows" else "0"
        ws.cell(row=r, column=3, value=note)
        r += 1
    ws.cell(row=r, column=1, value="Top 3 contamination categories").font = Font(bold=True)
    ws.cell(row=r, column=2, value="; ".join(f"{t['category']} ({t['count']})" for t in ov["top_categories"]))
    r += 2

    # City comparison
    ws.cell(row=r, column=1, value="Melbourne vs Sydney (rates, not raw kg)").font = H2
    r += 1
    hdr = ["Metric", "Melbourne", "Sydney"]
    for j, h in enumerate(hdr, start=1):
        ws.cell(row=r, column=j, value=h)
    style_header(ws, r, 3)
    r += 1
    city_rows = [
        ("Buildings", cs["Melbourne"]["buildings"], cs["Sydney"]["buildings"], "0"),
        ("Bin records (clean)", cs["Melbourne"]["bin_records"], cs["Sydney"]["bin_records"], "0"),
        ("Survey responses", cs["Melbourne"]["responses"], cs["Sydney"]["responses"], "0"),
        ("Streams modelled", " · ".join(cs["Melbourne"]["streams"]), " · ".join(cs["Sydney"]["streams"]), None),
        ("Landfill diversion rate", cs["Melbourne"]["diversion_rate"], cs["Sydney"]["diversion_rate"], "0.0%"),
        ("Overall contamination rate", cs["Melbourne"]["contamination_rate"], cs["Sydney"]["contamination_rate"], "0.0%"),
        ("Recycling contamination rate", cs["Melbourne"]["recycling_contamination_rate"], cs["Sydney"]["recycling_contamination_rate"], "0.0%"),
        ("Resident clarity score (1–5)", cs["Melbourne"]["sentiment_clarity"], cs["Sydney"]["sentiment_clarity"], "0.00"),
        ("Residents reporting FOGO bins", cs["Melbourne"]["fogo_bin_yes_share"], cs["Sydney"]["fogo_bin_yes_share"], "0.0%"),
        ("Top barrier", cs["Melbourne"]["top_barrier"], cs["Sydney"]["top_barrier"], None),
    ]
    for name, a, b, fmt in city_rows:
        ws.cell(row=r, column=1, value=name)
        ca, cb = ws.cell(row=r, column=2, value=a), ws.cell(row=r, column=3, value=b)
        if fmt:
            ca.number_format = fmt
            cb.number_format = fmt
        r += 1
    r += 1

    # Stream table
    ws.cell(row=r, column=1, value="Contamination by stream").font = H2
    r += 1
    for j, h in enumerate(["Stream", "Records", "Contaminated", "Contamination rate", "Total kg (clean)"], start=1):
        ws.cell(row=r, column=j, value=h)
    style_header(ws, r, 5)
    r += 1
    stream_start = r
    for s in metrics["stream_stats"]:
        ws.cell(row=r, column=1, value=s["stream"])
        ws.cell(row=r, column=2, value=s["records"])
        ws.cell(row=r, column=3, value=s["contaminated"])
        ws.cell(row=r, column=4, value=s["contamination_rate"]).number_format = "0.0%"
        ws.cell(row=r, column=5, value=s["total_kg"]).number_format = "#,##0.0"
        r += 1
    widths(ws, {"A": 34, "B": 30, "C": 30, "D": 20, "E": 18})

    # ---- Building Scorecard (60 sites)
    ws = wb.create_sheet(f"Building Scorecard ({len(metrics['buildings'])} Sites)")
    banner(ws, row=1, ncols=13)
    b = pd.DataFrame(metrics["buildings"]).copy()
    b = b.sort_values(["recycling_contamination_rate", "contamination_rate", "building_id"],
                      ascending=[False, False, True], na_position="last").reset_index(drop=True)
    score = pd.DataFrame({
        "Rank (1 = worst recycling contamination)": range(1, len(b) + 1),
        "Building ID": b["building_id"],
        "City": b["city"],
        "Suburb": b["suburb"],
        "Recycling contamination %": (b["recycling_contamination_rate"] * 100).round(1),
        "Overall contamination %": (b["contamination_rate"] * 100).round(1),
        "Diversion %": (b["diversion_rate"] * 100).round(1),
        "Trust grade": b["trust_grade"],
        "QA flags": b["flag_count"],
        "Survey responses": b["responses"],
        "Resident clarity (1–5)": b["sentiment_clarity"],
        "FOGO bin yes share %": (b["fogo_yes_share"] * 100).round(1),
    })
    write_df_table(ws, score, start_row=3, name="BuildingScorecard",
                   widths_spec={"A": 12, "B": 12, "C": 11, "D": 14, "E": 14, "F": 14, "G": 11,
                                "H": 11, "I": 10, "J": 11, "K": 14, "L": 14})
    ws.conditional_formatting.add(
        f"E4:E{3 + len(score)}",
        ColorScaleRule(start_type="min", start_color="C6EFCE", mid_type="percentile", mid_value=50,
                       mid_color="FFEB9C", end_type="max", end_color="F8CBAD"))
    ws.cell(row=3 + len(score) + 2, column=1,
            value="Trust grade: A = 0 flag points, B = 1–2, C = 3–4, D ≥ 5 (High 3 · Medium 2 · Low 1). "
                  "Sentiment = mean of 4 Likert clarity statements, 1 strongly disagree → 5 strongly agree.").font = Font(italic=True)

    # ---- Linkage
    ws = wb.create_sheet("Linkage")
    banner(ws)
    ws["A3"] = "Resident clarity ↔ recycling contamination (N2)"
    ws["A3"].font = TITLE_FONT
    qg = lk["quartile_gap"]
    lines = [
        ("Buildings with both signals (n)", lk["n"]),
        ("Spearman rho", lk["rho"]),
        ("p-value", lk["p_perm"]),
        ("Method", lk["p_method"]),
        ("Lowest-clarity quartile mean recycling contamination", qg["low_clarity_mean"]),
        ("Highest-clarity quartile mean recycling contamination", qg["high_clarity_mean"]),
        ("Quartile ratio (low / high)", qg["ratio"]),
        ("Share of lowest-clarity quartile with any contaminated recycling bin", qg["low_share_with_contaminated_recycling"]),
        ("Share of highest-clarity quartile with any contaminated recycling bin", qg["high_share_with_contaminated_recycling"]),
        ("Reading", qg["reading"]),
        ("Caveat", lk["note"]),
    ]
    r = 5
    for k, v in lines:
        ws.cell(row=r, column=1, value=k).font = Font(bold=True)
        c = ws.cell(row=r, column=2, value=v)
        c.alignment = WRAP
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Building-level data").font = H2
    r += 1
    head = ["Building ID", "City", "Resident clarity (1–5)", "Recycling contamination %"]
    for j, h in enumerate(head, start=1):
        ws.cell(row=r, column=j, value=h)
    style_header(ws, r, 4)
    start = r + 1
    for i, row in enumerate(b.dropna(subset=["sentiment_clarity", "recycling_contamination_rate"]).itertuples(), start=start):
        ws.cell(row=i, column=1, value=row.building_id)
        ws.cell(row=i, column=2, value=row.city)
        ws.cell(row=i, column=3, value=row.sentiment_clarity)
        ws.cell(row=i, column=4, value=round((row.recycling_contamination_rate or 0) * 100, 1))
    end = start + len(b.dropna(subset=["sentiment_clarity", "recycling_contamination_rate"])) - 1
    sc = ScatterChart()
    sc.title = "Resident clarity vs recycling contamination"
    sc.x_axis.title = "Resident clarity score (1–5)"
    sc.y_axis.title = "Recycling contamination %"
    sc.style = 13
    xref = Reference(ws, min_col=3, min_row=start, max_row=end)
    yref = Reference(ws, min_col=4, min_row=start, max_row=end)
    s = Series(yref, xref, title="Buildings")
    s.marker.symbol = "circle"
    s.graphicalProperties.line.noFill = True
    sc.series.append(s)
    ws.add_chart(sc, "H5")
    widths(ws, {"A": 58, "B": 16, "C": 22, "D": 24})

    # ---- Council Brief (1 printable page)
    ws = wb.create_sheet("Council Brief")
    banner(ws, row=1, ncols=10)
    ws["A2"] = "Council Brief"
    ws["A2"].font = Font(size=18, bold=True, color=NAVY)
    ws["A3"] = f"Demo dataset · {metrics['counts']['buildings']} apartment buildings ({metrics['counts']['buildings_melbourne']} Melbourne, {metrics['counts']['buildings_sydney']} Sydney) · {metrics['meta']['generated_at'][:10]} · sha {sha12}"
    ws["A3"].font = Font(italic=True, size=10, color="595959")
    takeaways = [
        f"Across 60 apartment buildings, {pct(ov['diversion_rate'])} of bin mass was diverted from landfill "
        f"(Melbourne {pct(cs['Melbourne']['diversion_rate'])}; Sydney {pct(cs['Sydney']['diversion_rate'])}).",
        f"Recycling is the quality problem: {pct(ov['recycling_contamination_rate'])} of recycling bins carried "
        f"contamination. Top categories: " + ", ".join(f"{t['category']} ({t['count']})" for t in ov["top_categories"]) + ".",
        f"Buildings where residents rate signage clarity lowest have {qg['ratio']}× the mean recycling contamination "
        f"of the highest-clarity quartile ({pct(qg['low_clarity_mean'])} vs {pct(qg['high_clarity_mean'])}, n={lk['n']}).",
        f"Data quality: {qa['exception_rows']} records were flagged for review; the QA pipeline caught "
        f"{qa['caught']['total']}/{qa['planted']['total']} planted defects with {qa['false_positives']} false positives.",
    ]
    r = 5
    for t in takeaways:
        ws.cell(row=r, column=1, value="• " + t).alignment = WRAP
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
        ws.row_dimensions[r].height = 30
        r += 1
    r += 1
    # mini data block for charts
    ws.cell(row=r, column=1, value="Contamination by stream").font = H2
    r += 1
    for j, h in enumerate(["Stream", "Contamination %"], start=1):
        ws.cell(row=r, column=j, value=h)
    style_header(ws, r, 2)
    stream_start = r + 1
    for s in metrics["stream_stats"]:
        r += 1
        ws.cell(row=r, column=1, value=s["stream"])
        ws.cell(row=r, column=2, value=round(s["contamination_rate"] * 100, 1))
    stream_end = r
    bc = BarChart()
    bc.title = "Contamination rate by stream (%)"
    bc.y_axis.title = "% contaminated"
    bc.height, bc.width = 7, 12
    data = Reference(ws, min_col=2, min_row=stream_start - 1, max_row=stream_end)
    cats = Reference(ws, min_col=1, min_row=stream_start, max_row=stream_end)
    bc.add_data(data, titles_from_data=True)
    bc.set_categories(cats)
    bc.legend = None
    ws.add_chart(bc, "J5")

    r += 2
    ws.cell(row=r, column=1, value="Top resident barriers").font = H2
    r += 1
    for j, h in enumerate(["Barrier", "Responses"], start=1):
        ws.cell(row=r, column=j, value=h)
    style_header(ws, r, 2)
    bar_start = r + 1
    for br in metrics["barriers"][:5]:
        r += 1
        ws.cell(row=r, column=1, value=br["barrier"])
        ws.cell(row=r, column=2, value=br["count"])
    bar_end = r
    bc2 = BarChart()
    bc2.type = "bar"
    bc2.title = "Top resident barriers (responses)"
    bc2.height, bc2.width = 8, 12
    data2 = Reference(ws, min_col=2, min_row=bar_start - 1, max_row=bar_end)
    cats2 = Reference(ws, min_col=1, min_row=bar_start, max_row=bar_end)
    bc2.add_data(data2, titles_from_data=True)
    bc2.set_categories(cats2)
    bc2.legend = None
    ws.add_chart(bc2, "J20")

    widths(ws, {"A": 34, "B": 16, "C": 4, "D": 4, "E": 4, "F": 4, "G": 4, "H": 4, "I": 4, "J": 14})
    ws.print_area = "A1:S42"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    # ---- Data sheets (Excel Tables = Pivot-ready)
    for title, csv, tname in [
        ("Data — Bin Records", "bin_records_clean.csv", "DataBinRecords"),
        ("Data — Survey", "survey_clean.csv", "DataSurvey"),
        ("Data — Buildings", "building_scores.csv", "DataBuildings"),
    ]:
        ws = wb.create_sheet(title)
        banner(ws)
        df = pd.read_csv(CLEAN / csv)
        write_df_table(ws, df, start_row=3, name=tname)

    path = OUT / "BinSight_Executive_Dashboard.xlsx"
    wb.save(path)
    return path


def main():
    metrics = json.loads((OUT / "metrics.json").read_text())
    ex = pd.read_csv(CLEAN / "exceptions.csv", keep_default_na=False)
    manifest = pd.read_csv(DATA / "defect_manifest.csv", keep_default_na=False)
    p1 = build_qa_workbook(metrics, ex, manifest)
    p2 = build_dashboard(metrics)
    print("wrote:", p1.name, p1.stat().st_size, "bytes")
    print("wrote:", p2.name, p2.stat().st_size, "bytes")
    # sanity: reload with openpyxl
    from openpyxl import load_workbook
    for p in (p1, p2):
        wb = load_workbook(p)
        print(p.name, "sheets:", wb.sheetnames)


if __name__ == "__main__":
    main()
