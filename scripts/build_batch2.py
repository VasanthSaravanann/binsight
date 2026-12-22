#!/usr/bin/env python3
"""Day-3 maintenance simulation — apply batch 2 on top of batch 1 (seed 20261223).

Batch 2 arrivals (demo "new field sync + new survey responses"):
  • 2 new buildings: MEL-031, SYD-031  → register 60 → 62
  • 4 new audit submissions: MEL-031, SYD-031 (new) + MEL-005, SYD-012 (re-audits)
  • 14 new bin records (4 + 3 + 4 + 3 streams)
  • 24 new survey responses → 250 → 274
  • 3 new planted defects: R-01 ×1 · R-03 ×1 · R-06 ×1
  • 1 resolved defect: batch-1 typo MEL_04 corrected → MEL-004 (status resolved_b2)
Expected: planted 44 → 46, exception rows 47 → 49, recall 46/46, buildings 60 → 62.

Reads batch-1 fixtures (freshly built by build_fixtures.py), writes:
  data/batch2/batch2_building_audit.csv, batch2_bin_records.csv, batch2_responses.json,
  batch2_manifest.csv, README.md
and updates in place: defect_manifest.csv (status column + 3 rows), parent fixture + parent export
(MEL_04 → MEL-004), data/fulcrum_bin_records.csv NOT touched (pipeline combines batches).
"""
from __future__ import annotations

import copy
import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
B2 = DATA / "batch2"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_fixtures import RANGE, STREAMS, STREAM_CODE, CONTAM_CATS, CONTAM_PROB  # noqa: E402

SEED2 = 20261223
rng = random.Random(SEED2)

NEW_BUILDINGS = [
    # canon, city, suburb, council, lat, lng, audit_date, size, latent, planted_typo
    ("MEL-031", "Melbourne", "Prahran", "Stonnington", -37.851, 144.993, "2026-12-10", 240, 0.35, "MEL_031"),
    ("SYD-031", "Sydney", "Marrickville", "Inner West", -33.910, 151.155, "2026-12-10", 660, 0.70, None),
]
REAUDITS = [
    # canon, city, suburb, council, lat, lng, audit_date, size, latent
    ("MEL-005", "Melbourne", "Fitzroy", "Yarra", -37.798, 144.978, "2026-12-08", 240, 0.50),
    ("SYD-012", "Sydney", "Bondi Junction", "Waverley", -33.892, 151.250, "2026-12-08", 660, 0.45),
]
R01_NEW_ROW = "SYD-031-REC"       # planted: contamination Yes + blank photo
R06_NEW_RESPONSE = "R0260"        # planted: blank building_id (set below as R0251+9)
NEW_BLANK_IDX = 9                 # 10th of the 24 new responses → R0260


def q_rng(*key):
    return random.Random(f"{SEED2}:{'/'.join(map(str, key))}")


def make_children():
    rows = []
    for canon, city, suburb, council, lat, lng, adate, size, latent, typo in NEW_BUILDINGS:
        for stream in STREAMS[city]:
            rid = f"{canon}-{STREAM_CODE[stream]}"
            r = q_rng("b2-bin", rid)
            lo, hi = RANGE[stream][size]
            weight = round(r.uniform(lo, hi), 1)
            flag, cat = "No", "None"
            if CONTAM_PROB[stream] > 0:
                prob = (1 - latent) * CONTAM_PROB[stream] + 0.05
                if r.random() < prob:
                    flag, cat = "Yes", r.choice(CONTAM_CATS[stream])
            photo = f"https://synth.invalid/photos/{canon.lower()}-{stream.lower()}.jpg"
            if rid == R01_NEW_ROW:
                flag, cat, photo = "Yes", "Soft Plastics", ""
            rows.append({"row_id": rid, "building_id": canon, "audit_date": adate, "stream": stream,
                         "bin_size_L": size, "fullness_pct": r.randint(20, 95), "weight_kg": weight,
                         "contamination_flag": flag, "contamination_category": cat, "photo_url": photo})
    for canon, city, suburb, council, lat, lng, adate, size, latent in REAUDITS:
        for stream in STREAMS[city]:
            rid = f"{canon}-{STREAM_CODE[stream]}-R2"
            r = q_rng("b2-bin", rid)
            lo, hi = RANGE[stream][size]
            weight = round(r.uniform(lo, hi), 1)
            flag, cat = "No", "None"
            if CONTAM_PROB[stream] > 0:
                prob = (1 - latent) * CONTAM_PROB[stream] + 0.05
                if r.random() < prob:
                    flag, cat = "Yes", r.choice(CONTAM_CATS[stream])
            rows.append({"row_id": rid, "building_id": canon, "audit_date": adate, "stream": stream,
                         "bin_size_L": size, "fullness_pct": r.randint(20, 95), "weight_kg": weight,
                         "contamination_flag": flag, "contamination_category": cat,
                         "photo_url": f"https://synth.invalid/photos/{canon.lower()}-{stream.lower()}-r2.jpg"})
    return rows


def make_parents():
    rows = []
    for i, (canon, city, suburb, council, lat, lng, adate, size, latent, typo) in enumerate(NEW_BUILDINGS):
        r = q_rng("b2-parent", canon)
        rows.append({"record_id": f"P-{canon}", "building_id": typo or canon, "audit_date": adate,
                     "city": city, "suburb": suburb, "council": council,
                     "gps_coords": f"{lat + r.uniform(-.01, .01):.5f},{lng + r.uniform(-.01, .01):.5f}",
                     "auditor_name": ["AUD-02", "AUD-05"][i], "notes": "Demo fixture batch 2 (seed 20261223)"})
    for canon, city, suburb, council, lat, lng, adate, size, latent in REAUDITS:
        r = q_rng("b2-parent", canon + "R2")
        rows.append({"record_id": f"P-{canon}-R2", "building_id": canon, "audit_date": adate,
                     "city": city, "suburb": suburb, "council": council,
                     "gps_coords": f"{lat + r.uniform(-.01, .01):.5f},{lng + r.uniform(-.01, .01):.5f}",
                     "auditor_name": "AUD-03", "notes": "Demo fixture batch 2 re-audit (seed 20261223)"})
    return rows


def canon(bid: str) -> str:
    import re
    s = (bid or "").strip().upper().replace("_", "-").replace(" ", "-")
    m = re.match(r"^([A-Z]{3})-?0*(\d+)$", s)
    return f"{m.group(1)}-{int(m.group(2)):03d}" if m else s


def make_responses(snap):
    qs = snap["details"]["pages"][0]["questions"]
    q = {x["position"]: x for x in qs}
    ch = lambda pos: {c["text"]: c["id"] for c in q[pos].get("answers", {}).get("choices", [])}
    rows_m = {r["text"]: r["id"] for r in q[6].get("answers", {}).get("rows", [])}
    collectors = {c["name"]: c["id"] for c in snap.get("collectors", [])}
    buildings = ([canon(b) for b in ("MEL-031", "SYD-031", "MEL-005", "SYD-012")] * 2 +
                 [f"{'MEL' if i % 2 else 'SYD'}-{rng.randint(1, 30):03d}" for i in range(16)])
    rng.shuffle(buildings)
    out = []
    for i in range(24):
        rid = f"R{251 + i:04d}"
        b = buildings[i]
        city = "Melbourne" if b.startswith("MEL") else "Sydney"
        r = q_rng("b2-resp", rid)
        q6 = {c: i + 1 for i, c in enumerate(["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"])}
        ans = []
        # Q1 building id (blank for the planted R-06)
        if rid != R06_NEW_RESPONSE:
            ans.append({"id": q[1]["id"], "answers": [{"text": b}]})
        def pick(pos, options, weights=None):
            c = ch(pos)
            label = r.choices(options, weights=weights)[0] if weights else r.choice(options)
            ans.append({"id": q[pos]["id"], "answers": [{"choice_id": c[label], "text": label}]})
        pick(2, [city])
        q3 = r.choices(["Yes", "No", "Not sure"], weights=[65, 15, 20])[0]
        pick(3, [q3])
        if q3 == "Yes":
            pick(4, ["Every time", "Sometimes", "Never"], [45, 40, 15])
        pick(5, ["Signage unclear", "Bins overflow", "No space in the bin room",
                 "Don't know what goes where", "No FOGO bins"])
        m = []
        care = r.uniform(0.2, 0.9)
        for stmt, rid_row in rows_m.items():
            s = care + r.uniform(-0.22, 0.22)
            lab = ("Strongly disagree" if s < .2 else "Disagree" if s < .4 else "Neutral" if s < .6
                   else "Agree" if s < .8 else "Strongly agree")
            m.append({"row_id": rid_row, "choice_id": ch(6)[lab], "text": lab})
        ans.append({"id": q[6]["id"], "answers": m})
        pick(7, ["Landfill", "Recycling", "FOGO", "Glass"])
        pick(8, ["Yes", "No", "Not sure"], [30, 50, 20])
        pick(9, ["Very unconfident", "Unconfident", "Neutral", "Confident", "Very confident"])
        txt = r.choice(["Bins overflow on weekends.", "Signage is unclear.", "", "", ""])
        if txt:
            ans.append({"id": q[10]["id"], "answers": [{"text": txt}]})
        out.append({"id": rid, "recipient_id": "", "collector_id": collectors.get(city, "PENDING"),
                    "survey_id": snap["survey_id"],
                    "created_at": (date(2026, 12, 11) + timedelta(days=r.randrange(0, 10))).isoformat()
                                  + f"T{r.randint(8, 20):02d}:{r.randint(0, 59):02d}:00",
                    "custom_variables": {"suburb": ""},
                    "questions": ans})
    # give each response a plausible suburb from the clean register (except blank-id one, which stays unknown)
    subs = ["Prahran", "Marrickville", "Fitzroy", "Bondi Junction", "Carlton", "Newtown", "Brunswick", "Randwick"]
    for resp in out:
        resp["custom_variables"]["suburb"] = subs[int(resp["id"][2:]) % len(subs)]
    return out


def main():
    B2.mkdir(exist_ok=True)
    snap = json.loads((DATA / "sm_snapshot.json").read_text())

    # ---------- 1. resolve the batch-1 typo MEL_04 -> MEL-004 (defect D010)
    pf = DATA / "fulcrum_building_audit.csv"
    rows = list(csv.DictReader(open(pf)))
    fixed = 0
    for r in rows:
        if r["building_id"] == "MEL_04":
            r["building_id"] = "MEL-004"
            fixed += 1
    with open(pf, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    pe = DATA / "apartment_waste_audit" / "apartment_waste_audit.csv"
    arch = DATA / "batch1" / "parent_export_batch1.csv"
    if arch.exists():
        import shutil
        shutil.copy2(arch, pe)          # start from the pristine batch-1 export every run
    prows = list(csv.DictReader(open(pe)))
    for r in prows:
        if r["building_id"] == "MEL_04":
            r["building_id"] = "MEL-004"; fixed += 1
    # the parent export stays the batch-1 Fulcrum export (60 rows, typo corrected). Batch-2 parent
    # submissions live only in data/batch2/ so the pipeline does not double-count them.
    pfields = list(prows[0].keys())
    with open(pe, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=pfields); w.writeheader(); w.writerows(prows)

    b2_parents = make_parents()

    # ---------- 2. batch-2 files
    children = make_children()
    with open(B2 / "batch2_building_audit.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(b2_parents[0].keys())); w.writeheader(); w.writerows(b2_parents)
    with open(B2 / "batch2_bin_records.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(children[0].keys())); w.writeheader(); w.writerows(children)

    responses = make_responses(snap)
    (B2 / "batch2_responses.json").write_text(json.dumps(
        {"data": responses, "per_page": len(responses), "page": 1, "total": len(responses),
         "note": "Batch 2 demo responses (maintenance simulation, seed 20261223). collector_id from snapshot."},
        indent=1))

    # ---------- 3. manifest: add status column, mark D010 resolved, append 3 defects
    man = list(csv.DictReader(open(DATA / "defect_manifest.csv")))
    for m in man:
        m["status"] = "resolved_b2" if m["defect_id"] == "D010" else "active"
    new_defects = [
        {"defect_id": "D045", "batch": "2", "source": "audit", "record_id": R01_NEW_ROW, "rule_id": "R-01",
         "field": "photo_url", "planted_value": "", "expected_flag": "R-01",
         "note": "contamination_flag=Yes with blank photo (new building SYD-031)", "status": "active"},
        {"defect_id": "D046", "batch": "2", "source": "audit", "record_id": "P-MEL-031", "rule_id": "R-03",
         "field": "building_id", "planted_value": "MEL_031", "expected_flag": "R-03",
         "note": "typo for MEL-031 (new building)", "status": "active"},
        {"defect_id": "D047", "batch": "2", "source": "survey", "record_id": R06_NEW_RESPONSE, "rule_id": "R-06",
         "field": "building_id", "planted_value": "", "expected_flag": "R-06",
         "note": "blank building_id (batch 2 survey)", "status": "active"},
    ]
    fields = ["defect_id", "batch", "source", "record_id", "rule_id", "field", "planted_value",
              "expected_flag", "note", "status"]
    for m in man:
        m.setdefault("expected_flag", m["rule_id"])
    with open(DATA / "defect_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        w.writerows(man + new_defects)
    with open(B2 / "batch2_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(new_defects)

    (B2 / "README.md").write_text(
        "# batch 2 — Day-3 maintenance simulation (seed 20261223)\n\n"
        "Demo second field sync + new survey responses layered on batch 1.\n\n"
        "| item | count |\n|---|---|\n"
        "| new buildings | 2 — MEL-031 (Prahran), SYD-031 (Marrickville) → 62 total |\n"
        "| new audit submissions | 4 — MEL-031, SYD-031 (new) + MEL-005, SYD-012 (re-audits, 2026-12-08) |\n"
        f"| new bin records | {len(children)} |\n"
        f"| new survey responses | {len(responses)} (250 → 274) |\n"
        "| new planted defects | 3 — D045 R-01 (SYD-031-REC) · D046 R-03 (MEL_031) · D047 R-06 (R0260) |\n"
        "| resolved defect | D010 — batch-1 typo MEL_04 corrected to MEL-004 |\n\n"
        "Expected after applying: planted 44 → 46, exception rows 47 → 49, recall 46/46, buildings 60 → 62,\n"
        "responses 250 → 274.\n\n"
        "Fulcrum note: batch-1 is imported in the app (60 parents, 212 children). Batch 2 is a local sync\n"
        "fixture — to load it into Fulcrum, import `batch2_building_audit.csv` as Create New Records, export\n"
        "the app, then map the child rows with parent ids using `scripts/prepare_import.py` (same procedure\n"
        "as Gate 1 in `data/ui_steps.md`). Optional for the simulation.\n")
    (DATA / ".batch_state").write_text("2\n")
    print(f"batch2: fixed {fixed} typo(s) | parents {len(b2_parents)} | children {len(children)} | "
          f"responses {len(responses)} | new defects {len(new_defects)} | manifest rows {len(man) + len(new_defects)}")


if __name__ == "__main__":
    main()
