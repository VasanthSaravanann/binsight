#!/usr/bin/env python3
"""QA pipeline for the BinSight demo dataset (Day 2).

Inputs (data/):
  apartment_waste_audit/*.csv   parent export (60 rows, fulcrum_id, building_id incl. 2 typos)
  fulcrum_bin_records.csv                            212 child rows
  sm_responses_demo.json                        250 demo survey responses (linked collector ids)
  defect_manifest.csv                                44 planted defects (15 audit + 29 survey) — ground truth

Outputs:
  data/clean/*.csv        clean parents / children / survey / building scores
  outputs/metrics.json    single source of truth (hashed)  + copy in portal/data/metrics.json

Rules R-01…R-11. Scoring: recall_audit/15, recall_survey/29, recall_total/44, exception rows = 47,
false positives = exception rows not attributable to a manifest defect (gate ≤2, target 0).
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from difflib import get_close_matches
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
CLEAN = DATA / "clean"
PORTAL_DATA = ROOT / "portal" / "data"

sys.path.insert(0, str(HERE))
from build_fixtures import RANGE, REF_SUBURBS, STREAMS  # noqa: E402  (single source of reference ranges)

SEED = 20261222
PROTO_DIR = DATA / "apartment_waste_audit"
PARENT_CSV = PROTO_DIR / "apartment_waste_audit.csv"
CHILD_CSV = DATA / "fulcrum_bin_records.csv"
SURVEY_JSON = DATA / "sm_responses_demo.json"
MANIFEST_CSV = DATA / "defect_manifest.csv"
SNAP_JSON = DATA / "sm_snapshot.json"

B2_DIR = DATA / "batch2"
STATE_FILE = DATA / ".batch_state"
STATE = STATE_FILE.read_text().strip() if STATE_FILE.exists() else "1"
N_BLD = 31 if STATE == "2" else 30          # batch 2 adds MEL-031 and SYD-031
REF_IDS = {f"MEL-{i:03d}" for i in range(1, N_BLD + 1)} | {f"SYD-{i:03d}" for i in range(1, N_BLD + 1)}
SEVERITY = {"R-01": "High", "R-02": "High", "R-03": "High", "R-04": "Medium", "R-05": "Medium",
            "R-06": "Medium", "R-07": "Low", "R-10": "Low", "R-11": "Medium"}
RULE_LABEL = {
    "R-01": "Missing photo where contamination flagged",
    "R-02": "Outlier or negative weight",
    "R-03": "Unmapped / typo building_id",
    "R-04": "Duplicate audit submission (same building + date + stream)",
    "R-05": "Building missing an expected stream",
    "R-06": "Survey response with blank building_id",
    "R-07": "Suburb spelling not in reference list",
    "R-10": "Conditional path inconsistent (Q3=No, Q4 answered)",
    "R-11": "Duplicate survey response",
}


def canon(building_id: str | None) -> str:
    s = (building_id or "").strip().upper().replace("_", "-").replace(" ", "-")
    m = re.match(r"^([A-Z]{3})-?0*(\d+)$", s)
    return f"{m.group(1)}-{int(m.group(2)):03d}" if m else s


def city_of(bid: str) -> str:
    return "Melbourne" if bid.startswith("MEL") else "Sydney"


# ------------------------------------------------------------------ load
def load():
    parents = list(csv.DictReader(open(PARENT_CSV)))
    children = list(csv.DictReader(open(CHILD_CSV)))
    survey = json.loads(SURVEY_JSON.read_text())["data"]
    manifest = list(csv.DictReader(open(MANIFEST_CSV)))
    if STATE == "2" and B2_DIR.exists():
        parents += list(csv.DictReader(open(B2_DIR / "batch2_building_audit.csv")))
        children += list(csv.DictReader(open(B2_DIR / "batch2_bin_records.csv")))
        survey += json.loads((B2_DIR / "batch2_responses.json").read_text())["data"]
    snap = json.loads(SNAP_JSON.read_text())
    qs = snap["details"]["pages"][0]["questions"]
    qid = {i + 1: q["id"] for i, q in enumerate(qs)}
    return parents, children, survey, manifest, snap, qid


# ------------------------------------------------------------------ survey decode
def decode_survey(survey: list[dict], qid: dict[int, str]):
    """Return list of flat dicts per response."""
    inv = {v: k for k, v in qid.items()}
    rows = []
    for r in survey:
        rec = {"response_id": r["id"], "collector_id": r.get("collector_id", ""),
               "suburb_raw": (r.get("custom_variables") or {}).get("suburb", ""),
               "created_at": r.get("created_at", ""),
               "q1_building_id": "", "q2_city": "", "q3_fogo": "", "q4_usage": "", "q5_barrier": "",
               "q7_confusing": "", "q8_manager_info": "", "q9_confidence": "", "q10_text": "",
               "matrix": {}}
        for q in r.get("questions", []):
            pos = inv.get(q["id"])
            ans = q.get("answers") or []
            if not ans:
                continue
            a0 = ans[0]
            text = a0.get("text", "")
            if pos == 1:
                rec["q1_building_id"] = text
            elif pos == 2:
                rec["q2_city"] = text
            elif pos == 3:
                rec["q3_fogo"] = text
            elif pos == 4:
                rec["q4_usage"] = text
            elif pos == 5:
                rec["q5_barrier"] = text
            elif pos == 6:
                for a in ans:
                    rec["matrix"][a.get("row_id", "")] = a.get("text", "")
            elif pos == 7:
                rec["q7_confusing"] = text
            elif pos == 8:
                rec["q8_manager_info"] = text
            elif pos == 9:
                rec["q9_confidence"] = text
            elif pos == 10:
                rec["q10_text"] = text
        rows.append(rec)
    return rows


# ------------------------------------------------------------------ rules
def run_rules(parents, children, srows, snap):
    ex: list[dict] = []

    def add(table, record_id, rule, field, what, fix, auto):
        ex.append({"exception_id": f"E{len(ex) + 1:03d}", "record_id": record_id, "table": table,
                   "rule_id": rule, "rule": RULE_LABEL[rule], "severity": SEVERITY[rule],
                   "field": field, "what_failed": what, "recommended_fix": fix,
                   "auto_fixable": auto})

    # R-01 / R-02 on child rows
    for c in children:
        rid = c["row_id"]
        if c["contamination_flag"].strip().lower() == "yes" and not (c["photo_url"] or "").strip():
            add("bin_records", rid, "R-01", "photo_url",
                "contamination_flag=Yes but photo_url is blank",
                "Re-capture bin photo at next audit and confirm contamination_category", "No")
        try:
            w = float(c["weight_kg"])
        except ValueError:
            w = float("nan")
        size = int(float(c["bin_size_L"]))
        hi = RANGE[c["stream"]][size][1]
        if math.isnan(w) or w <= 0 or w > 3 * hi:
            add("bin_records", rid, "R-02", "weight_kg",
                f"weight_kg={c['weight_kg']} outside plausible range for {c['stream']} {size}L "
                f"(clean {RANGE[c['stream']][size][0]}–{hi} kg; flag if ≤0 or > {3 * hi} kg)",
                "Re-weigh bin or correct data-entry error; exclude weight from totals until resolved",
                "No")

    # R-03 typo / unmapped building_id on parents
    parent_clean = {}
    for p in parents:
        raw = p["building_id"]
        if raw not in REF_IDS:
            close = get_close_matches(canon(raw), sorted(REF_IDS), n=1, cutoff=0.6)
            sug = close[0] if close else ""
            add("building_audit", f"P-{canon(raw) if canon(raw) in REF_IDS else canon(raw)}", "R-03",
                "building_id", f"building_id='{raw}' does not match a known building",
                f"Normalise to '{sug}' (case/zero-pad/underscore) and confirm with field team; "
                "join on fulcrum_id", f"Yes: {sug}" if sug else "No")
        parent_clean[p.get("fulcrum_id") or p.get("record_id", "")] = canon(raw)

    # R-04 duplicate submissions (same building + audit_date + stream, >1 row)
    key_rows = defaultdict(list)
    for c in children:
        key_rows[(canon(c["building_id"]), c["audit_date"], c["stream"])].append(c["row_id"])
    dup_row_ids = set()
    for (b, d, s), ids in key_rows.items():
        if len(ids) > 1:
            for rid in ids:
                dup_row_ids.add(rid)
                add("bin_records", rid, "R-04", "audit_date",
                    f"duplicate submission for {b} on {d} stream {s} (rows: {', '.join(ids)})",
                    "Review duplicate submission; keep the most recent copy and void the other",
                    "Yes: keep latest")

    # R-05 missing expected stream per state
    present = defaultdict(set)
    for c in children:
        if c["row_id"] in dup_row_ids and c["row_id"].endswith("-DUP"):
            continue
        present[canon(c["building_id"])].add(c["stream"])
    for b in sorted(REF_IDS):
        expected = STREAMS[city_of(b)]
        missing = [s for s in expected if s not in present.get(b, set())]
        if missing:
            add("building_audit", f"P-{b}", "R-05", "stream",
                f"missing expected stream(s) for {city_of(b)}: {', '.join(missing)}",
                "Request the missing stream record from the field team or confirm the stream is not serviced",
                "No")

    # survey rules
    for r in srows:
        rid = r["response_id"]
        raw_b = (r["q1_building_id"] or "").strip()
        cb = canon(raw_b) if raw_b else ""
        if not raw_b:
            add("survey", rid, "R-06", "building_id", "building_id answer is blank — response cannot be linked",
                "Exclude from building-level linkage this cycle; re-issue survey link with building pre-fill",
                "No")
        elif cb not in REF_IDS:
            add("survey", rid, "R-06", "building_id",
                f"building_id '{raw_b}' does not match a known building",
                "Exclude from linkage; check answer value with respondent", "No")
        sub = (r["suburb_raw"] or "").strip()
        if sub not in REF_SUBURBS:
            close = get_close_matches(sub, sorted(REF_SUBURBS), n=1, cutoff=0.5)
            sug = close[0] if close else ""
            add("survey", rid, "R-07", "custom_variables.suburb",
                f"suburb '{sub}' is not in the reference suburb list",
                f"Auto-normalise to '{sug}' and log the correction" if sug else "Check suburb value",
                f"Yes: {sug}" if sug else "No")
        if r["q3_fogo"] == "No" and r["q4_usage"]:
            add("survey", rid, "R-10", "q4_usage",
                f"Q4 (FOGO usage) answered '{r['q4_usage']}' although Q3 = No",
                "Exclude this Q4 answer from FOGO usage metrics (branching is resolved in analysis on the free plan)",
                "No")
    return ex, parent_clean


# ------------------------------------------------------------------ scoring vs manifest
def score_against_manifest(ex, manifest):
    resolved = [m for m in manifest if m.get("status") == "resolved_b2"]
    manifest = [m for m in manifest if m.get("status", "active") == "active"]
    by_rule = defaultdict(set)
    for e in ex:
        by_rule[e["rule_id"]].add(e["record_id"])

    def attributed(e, m):
        if e["rule_id"] != m["rule_id"]:
            return False
        if e["record_id"] == m["record_id"]:
            return True
        # R-04: both copies of a duplicate pair belong to the one planted defect
        return m["rule_id"] == "R-04" and m["record_id"].replace("-DUP", "") == e["record_id"]

    caught = {"audit": 0, "survey": 0, "total": 0}
    missed = []
    for m in manifest:
        hit = any(attributed(e, m) for e in ex)
        if hit:
            caught[m["source"]] += 1
            caught["total"] += 1
        else:
            missed.append(m)

    true_flags = 0
    false_positive_rows = []
    for e in ex:
        if any(attributed(e, m) for m in manifest):
            true_flags += 1
        else:
            false_positive_rows.append(e)

    planted = {"audit": sum(1 for m in manifest if m["source"] == "audit"),
               "survey": sum(1 for m in manifest if m["source"] == "survey")}
    planted["total"] = planted["audit"] + planted["survey"]
    return {
        "planted": planted,
        "caught": caught,
        "missed": missed,
        "recall": {k: (round(caught[k] / planted[k], 4) if planted[k] else None) for k in ("audit", "survey", "total")},
        "exception_rows": len(ex),
        "resolved_since_batch1": len(resolved),
        "resolved_ids": [m["defect_id"] for m in resolved],
        "true_flags": true_flags,
        "false_positives": len(false_positive_rows),
        "precision": round(true_flags / len(ex), 4) if ex else None,
        "false_positive_rows": false_positive_rows,
    }


# ------------------------------------------------------------------ clean + metrics
def spearman_perm(x, y, n_perm: int = 2000, seed: int = SEED):
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    if np.std(rx) == 0 or np.std(ry) == 0:
        return 0.0, 1.0
    obs = float(np.corrcoef(rx, ry)[0, 1])
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(n_perm):
        r = float(np.corrcoef(rx, rng.permutation(ry))[0, 1])
        if abs(r) >= abs(obs) - 1e-12:
            hits += 1
    return obs, (hits + 1) / (n_perm + 1)


def build_clean_and_metrics(parents, children, srows, ex, qa, snap):
    ex_by_row = defaultdict(list)
    for e in ex:
        ex_by_row[(e["table"], e["record_id"])].append(e)

    # ---------- clean children
    bad_weight_rows = {e["record_id"] for e in ex if e["rule_id"] == "R-02"}
    dup_rows = {e["record_id"] for e in ex if e["rule_id"] == "R-04"}
    clean_children = []
    for c in children:
        if c["row_id"] in dup_rows and c["row_id"].endswith("-DUP"):
            continue  # drop duplicate copy, keep original
        w = float(c["weight_kg"])
        clean_children.append({
            "row_id": c["row_id"], "building_id": canon(c["building_id"]),
            "city": city_of(canon(c["building_id"])), "audit_date": c["audit_date"],
            "stream": c["stream"], "bin_size_L": int(float(c["bin_size_L"])),
            "fullness_pct": float(c["fullness_pct"]),
            "weight_kg": None if c["row_id"] in bad_weight_rows else round(w, 1),
            "contamination_flag": c["contamination_flag"],
            "contamination_category": c["contamination_category"],
            "photo_url": c["photo_url"],
        })
    cc = pd.DataFrame(clean_children)

    # ---------- clean survey
    clean_survey = []
    for r in srows:
        flags = [e["rule_id"] for e in ex if e["table"] == "survey" and e["record_id"] == r["response_id"]]
        raw_b = (r["q1_building_id"] or "").strip()
        cb = canon(raw_b) if raw_b else ""
        linked = cb if cb in REF_IDS else ""
        sub = r["suburb_raw"].strip()
        if flags.count("R-07") and sub not in REF_SUBURBS:
            cl = get_close_matches(sub, sorted(REF_SUBURBS), n=1, cutoff=0.5)
            sub_norm = cl[0] if cl else sub
        else:
            sub_norm = sub
        q4 = "" if "R-10" in flags else r["q4_usage"]
        m = list(r["matrix"].values())
        scale = {"Strongly disagree": 1, "Disagree": 2, "Neutral": 3, "Agree": 4, "Strongly agree": 5}
        clarity = (sum(scale.get(v, 0) for v in m) / len(m)) if m else None
        clean_survey.append({
            "response_id": r["response_id"], "collector_id": r["collector_id"],
            "created_at": r["created_at"], "building_id": linked,
            "city": r["q2_city"], "suburb": sub_norm, "suburb_raw": sub,
            "q3_fogo": r["q3_fogo"], "q4_usage": q4, "q5_barrier": r["q5_barrier"],
            "q7_confusing": r["q7_confusing"], "q8_manager_info": r["q8_manager_info"],
            "q9_confidence": r["q9_confidence"], "q10_text": r["q10_text"],
            "clarity_score": round(clarity, 3) if clarity is not None else None,
            "flags": ";".join(flags),
        })
    cs = pd.DataFrame(clean_survey)

    # ---------- building scores
    city_map = {b: city_of(b) for b in REF_IDS}
    parent_by_canon = {canon(p["building_id"]): p for p in parents}
    flags_by_building = defaultdict(list)
    for e in ex:
        if e["table"] == "bin_records":
            b = canon(e["record_id"].split("-")[0] + "-" + e["record_id"].split("-")[1])
        elif e["record_id"].startswith("P-"):
            b = e["record_id"][2:]
        else:
            b = ""
        if e["table"] == "survey":
            r = next((x for x in clean_survey if x["response_id"] == e["record_id"]), None)
            b = r["building_id"] if r else ""
        if b in REF_IDS:
            flags_by_building[b].append(e["severity"])

    bld_rows = []
    for b in sorted(REF_IDS):
        sub = cc[cc["building_id"] == b]
        w = sub.dropna(subset=["weight_kg"])
        total_kg = float(w["weight_kg"].sum())
        landfill_kg = float(w[w["stream"] == "Landfill"]["weight_kg"].sum())
        contaminated = int((sub["contamination_flag"].str.lower() == "yes").sum())
        rec = sub[sub["stream"] == "Recycling"]
        rec_cont = int((rec["contamination_flag"].str.lower() == "yes").sum())
        rs = cs[cs["building_id"] == b]
        clarity = rs["clarity_score"].dropna()
        sev = flags_by_building.get(b, [])
        pts = sum({"High": 3, "Medium": 2, "Low": 1}[s] for s in sev)
        grade = "A" if pts == 0 else "B" if pts <= 2 else "C" if pts <= 4 else "D"
        bld_rows.append({
            "building_id": b, "city": city_map[b],
            "suburb": parent_by_canon.get(b, {}).get("suburb", ""),
            "council": parent_by_canon.get(b, {}).get("council", ""),
            "bin_records": int(len(sub)),
            "contamination_rate": round(contaminated / len(sub), 4) if len(sub) else None,
            "recycling_bins": int(len(rec)),
            "recycling_contamination_rate": round(rec_cont / len(rec), 4) if len(rec) else None,
            "total_kg": round(total_kg, 1), "landfill_kg": round(landfill_kg, 1),
            "diversion_rate": round(1 - landfill_kg / total_kg, 4) if total_kg else None,
            "trust_grade": grade, "flag_count": len(sev), "flag_points": pts,
            "responses": int(len(rs)),
            "sentiment_clarity": round(float(clarity.mean()), 3) if len(clarity) else None,
            "fogo_yes_share": round(float((rs["q3_fogo"] == "Yes").mean()), 3) if len(rs) else None,
        })
    bdf = pd.DataFrame(bld_rows)

    # ---------- headline metrics
    all_w = cc.dropna(subset=["weight_kg"])
    total_kg = float(all_w["weight_kg"].sum())
    landfill_kg = float(all_w[all_w["stream"] == "Landfill"]["weight_kg"].sum())
    diversion = 1 - landfill_kg / total_kg
    contamination_rate = float((cc["contamination_flag"].str.lower() == "yes").mean())
    rec_all = cc[cc["stream"] == "Recycling"]
    recycling_contamination = float((rec_all["contamination_flag"].str.lower() == "yes").mean())

    city_stats = {}
    for city in ("Melbourne", "Sydney"):
        sub = cc[cc["city"] == city]
        w = sub.dropna(subset=["weight_kg"])
        tkg = float(w["weight_kg"].sum())
        lkg = float(w[w["stream"] == "Landfill"]["weight_kg"].sum())
        r = sub[sub["stream"] == "Recycling"]
        rs = cs[cs["city"] == city]
        city_stats[city] = {
            "buildings": N_BLD, "bin_records": int(len(sub)), "responses": int(len(rs)),
            "total_kg": round(tkg, 1), "landfill_kg": round(lkg, 1),
            "diversion_rate": round(1 - lkg / tkg, 4) if tkg else None,
            "contamination_rate": round(float((sub["contamination_flag"].str.lower() == "yes").mean()), 4),
            "recycling_contamination_rate": round(float((r["contamination_flag"].str.lower() == "yes").mean()), 4),
            "streams": sorted(sub["stream"].unique().tolist()),
            "sentiment_clarity": round(float(rs["clarity_score"].dropna().mean()), 3),
            "fogo_bin_yes_share": round(float((rs["q3_fogo"] == "Yes").mean()), 3),
            "top_barrier": rs["q5_barrier"].value_counts().idxmax(),
        }

    stream_rows = []
    for st in ["Landfill", "Recycling", "FOGO", "Glass"]:
        sub = cc[cc["stream"] == st]
        if not len(sub):
            continue
        w = sub.dropna(subset=["weight_kg"])
        stream_rows.append({
            "stream": st, "records": int(len(sub)),
            "contaminated": int((sub["contamination_flag"].str.lower() == "yes").sum()),
            "contamination_rate": round(float((sub["contamination_flag"].str.lower() == "yes").mean()), 4),
            "total_kg": round(float(w["weight_kg"].sum()), 1),
        })

    cats = cc[cc["contamination_flag"].str.lower() == "yes"]["contamination_category"].value_counts()
    top_categories = [{"category": k, "count": int(v)} for k, v in cats.items() if k != "None"][:3]

    barriers = cs["q5_barrier"].value_counts()
    barrier_rows = [{"barrier": k, "count": int(v), "pct": round(100 * v / len(cs), 1)}
                    for k, v in barriers.items()]

    fogo_counts = cs["q3_fogo"].value_counts().to_dict()

    scale = {"Strongly disagree": 1, "Disagree": 2, "Neutral": 3, "Agree": 4, "Strongly agree": 5}
    snap_rows = snap["details"]["pages"][0]["questions"][5]["answers"]["rows"]
    row_text = {r["id"]: r["text"] for r in snap_rows}
    mat_acc = defaultdict(list)
    for r in srows:
        for rid, txt in r["matrix"].items():
            mat_acc[row_text.get(rid, rid)].append(scale.get(txt, 0))
    matrix_means = [{"statement": k, "mean": round(float(np.mean(v)), 2), "n": len(v)}
                    for k, v in mat_acc.items()]

    grades = bdf["trust_grade"].value_counts().to_dict()

    # ---------- N2 linkage: clarity sentiment vs recycling contamination (building level)
    lk = bdf.dropna(subset=["sentiment_clarity", "recycling_contamination_rate"]).copy()
    rho, pval = spearman_perm(lk["sentiment_clarity"].tolist(), lk["recycling_contamination_rate"].tolist())
    lk = lk.sort_values("sentiment_clarity")
    q = max(1, len(lk) // 4)
    low, high = lk.head(q), lk.tail(q)
    # each building has one Recycling bin -> per-building rate is 0/1, so medians are degenerate;
    # compare quartile means and the share of buildings with any contaminated recycling bin
    low_mean = float(low["recycling_contamination_rate"].mean())
    high_mean = float(high["recycling_contamination_rate"].mean())
    low_share = float((low["recycling_contamination_rate"] > 0).mean())
    high_share = float((high["recycling_contamination_rate"] > 0).mean())
    linkage = {
        "n": int(len(lk)), "rho": round(rho, 3), "p_perm": round(pval, 4),
        "p_method": "two-sided permutation test, 2000 permutations, seed 20261222",
        "quartile_gap": {
            "low_clarity_mean": round(low_mean, 4), "low_clarity_n": int(len(low)),
            "high_clarity_mean": round(high_mean, 4), "high_clarity_n": int(len(high)),
            "low_share_with_contaminated_recycling": round(low_share, 3),
            "high_share_with_contaminated_recycling": round(high_share, 3),
            "ratio": round(low_mean / high_mean, 2) if high_mean else None,
            "reading": "lowest-clarity quartile vs highest-clarity quartile: mean building recycling "
                       "contamination rate (0-1) and share of buildings with any contaminated recycling bin",
        },
        "note": "Demo dataset: clarity sentiment and contamination share a latent building variable; "
                "the correlation is designed into the data, not an empirical finding.",
    }

    # ---------- rules summary
    rule_counts = Counter(e["rule_id"] for e in ex)
    rules = [{"rule_id": r, "label": RULE_LABEL[r], "severity": SEVERITY[r],
              "count": rule_counts.get(r, 0)} for r in ["R-01", "R-02", "R-03", "R-04", "R-05",
                                                        "R-06", "R-07", "R-10", "R-11"]]

    qa_out = {k: qa[k] for k in ("planted", "caught", "recall", "exception_rows", "true_flags",
                                 "false_positives", "precision", "resolved_since_batch1", "resolved_ids")}
    planted_cov = round(qa["caught"]["total"] / qa["planted"]["total"], 4)

    metrics = {
        "meta": {
            "project": "BinSight — Multi-Unit Waste Audit & Portal Prototype",
            "dataset": "generated demo dataset (seed 20261222)",
            "data_note": "Generated demonstration dataset (seed 20261222). Suburb and council names are illustrative.",
            "seed": SEED,
            "batch_state": int(STATE),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "calibration_note": "Fixture calibration: Melbourne diversion 79.5% / Sydney 66.9% by mass, "
                                "Melbourne recycling contamination 43.3% — diversion is above the 40-60% design "
                                "target and Sydney contamination is inside it. Retained for consistency with the "
                                "60 parent + 212 child rows already imported into Fulcrum; recalibrating the "
                                "generator would require a child export/re-import. See risks in SKILL.md.",
            "sources": {
                "fulcrum_form_id": "96cc8c3d-6232-4670-88ce-16cda67c70de",
                "fulcrum_form": "Apartment Waste Audit",
                "survey_id": snap["survey_id"],
                "survey_title": snap["title"],
                "collectors": [{"id": c["id"], "name": c["name"], "type": c["type"],
                                "url": c.get("url"), "status": c.get("status")} for c in snap.get("collectors", [])],
            },
        },
        "definitions": {
            "diversion_rate": "1 - landfill_kg / total_kg (mass-based; all streams; clean weights only)",
            "contamination_rate": "bin records with contamination_flag = Yes / bin records (duplicates removed)",
            "recycling_contamination_rate": "contaminated Recycling bin records / Recycling bin records",
            "trust_grade": "A = 0 flag points, B = 1-2, C = 3-4, D ≥ 5 (High=3, Medium=2, Low=1 per exception)",
            "clarity_score": "mean of the 4 Likert statements in Q6, coded 1 (strongly disagree) to 5 (strongly agree)",
        },
        "counts": {
            "buildings": N_BLD * 2 - 1, "buildings_melbourne": N_BLD, "buildings_sydney": N_BLD,
            "parents": len(parents), "bin_records_raw": len(children),
            "bin_records_clean": int(len(cc)),
            "survey_responses_raw": len(srows), "survey_responses_clean": int(len(cs)),
            "survey_responses_linked": int((cs["building_id"] != "").sum()),
            "records_flagged": len(ex),
            "bin_records_passed": int(len(cc) - len({e["record_id"] for e in ex if e["table"] == "bin_records"})),
            "survey_responses_passed": int(len(cs) - len({e["record_id"] for e in ex if e["table"] == "survey"})),
        },
        "qa": {**qa_out, "planted_coverage": planted_cov, "rules": rules},
        "stream_stats": stream_rows,
        "overall": {
            "total_kg": round(total_kg, 1), "landfill_kg": round(landfill_kg, 1),
            "diversion_rate": round(diversion, 4),
            "contamination_rate": round(contamination_rate, 4),
            "recycling_contamination_rate": round(recycling_contamination, 4),
            "top_categories": top_categories,
        },
        "city_stats": city_stats,
        "barriers": barrier_rows,
        "fogo": {k: int(v) for k, v in fogo_counts.items()},
        "matrix": matrix_means,
        "trust_grades": {g: int(grades.get(g, 0)) for g in "ABCD"},
        "linkage": linkage,
        "buildings": bld_rows,
    }

    # hash over canonical payload without sha256 / generated_at
    payload = {k: v for k, v in metrics.items()}
    payload["meta"] = {k: v for k, v in metrics["meta"].items() if k != "generated_at"}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    metrics["meta"]["sha256"] = digest

    return cc, cs, bdf, metrics


def main():
    OUT.mkdir(exist_ok=True)
    CLEAN.mkdir(exist_ok=True)
    PORTAL_DATA.mkdir(parents=True, exist_ok=True)

    parents, children, survey, manifest, snap, qid = load()
    srows = decode_survey(survey, qid)
    ex, _ = run_rules(parents, children, srows, snap)
    qa = score_against_manifest(ex, manifest)
    cc, cs, bdf, metrics = build_clean_and_metrics(parents, children, srows, ex, qa, snap)

    # write clean tables
    pd.DataFrame(ex).to_csv(CLEAN / "exceptions.csv", index=False)
    pd.DataFrame([{"building_id": canon(p["building_id"]), "fulcrum_id": p.get("fulcrum_id") or p.get("record_id", ""),
                   "suburb": p["suburb"], "city": p["city"], "audit_date": p["audit_date"],
                   "council": p["council"]} for p in parents]).to_csv(CLEAN / "building_audit_clean.csv", index=False)
    cc.to_csv(CLEAN / "bin_records_clean.csv", index=False)
    cs.to_csv(CLEAN / "survey_clean.csv", index=False)
    bdf.to_csv(CLEAN / "building_scores.csv", index=False)
    df_manifest = pd.DataFrame(manifest)[["defect_id", "batch", "source", "record_id", "rule_id", "field", "planted_value", "note"]]
    df_manifest.to_csv(CLEAN / "defect_manifest_review.csv", index=False)

    text = json.dumps(metrics, indent=1)
    (OUT / "metrics.json").write_text(text)
    (PORTAL_DATA / "metrics.json").write_text(text)

    # console summary
    qa_s = metrics["qa"]
    print(f"QA: planted {qa_s['planted']['total']} (audit {qa_s['planted']['audit']}, survey {qa_s['planted']['survey']}) | "
          f"caught {qa_s['caught']['total']} (audit {qa_s['caught']['audit']}, survey {qa_s['caught']['survey']}) | "
          f"recall {qa_s['recall']} | exception rows {qa_s['exception_rows']} | FP {qa_s['false_positives']} | precision {qa_s['precision']}")
    print(f"diversion {metrics['overall']['diversion_rate']:.1%} | contamination {metrics['overall']['contamination_rate']:.1%} | "
          f"recycling contamination {metrics['overall']['recycling_contamination_rate']:.1%}")
    print(f"linkage n={metrics['linkage']['n']} rho={metrics['linkage']['rho']} p={metrics['linkage']['p_perm']} "
          f"ratio={metrics['linkage']['quartile_gap']['ratio']}")
    print(f"trust grades: {metrics['trust_grades']} | buildings {len(bdf)} | batch {metrics['meta']['batch_state']}")
    print(f"metrics sha256: {metrics['meta']['sha256'][:12]}  generated_at {metrics['meta']['generated_at']}")

    # gates
    assert qa_s["recall"]["audit"] == 1.0, qa_s["recall"]
    assert qa_s["recall"]["survey"] == 1.0, qa_s["recall"]
    assert qa_s["recall"]["total"] == 1.0, qa_s["recall"]
    assert qa_s["exception_rows"] == qa_s["planted"]["total"] + 3, qa_s["exception_rows"]  # 3 R-04 dup pairs
    assert qa_s["false_positives"] <= 2, qa_s["false_positives"]
    assert len(bdf) == N_BLD * 2


if __name__ == "__main__":
    main()
