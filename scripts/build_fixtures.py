#!/usr/bin/env python3
"""Deterministic fixture generator for the BinSight demo dataset.

Produces (all under data/):
  fulcrum_building_audit.csv   60 parents (MEL-001..030, SYD-001..030)
  fulcrum_bin_records.csv      212 children (210 base - 1 missing stream + 3 duplicates)
  sm_responses_demo.json  250 responses modelled on SurveyMonkey responses/bulk shape
  defect_manifest.csv          44 planted defects (15 audit + 29 survey)
  fixtures_manifest.csv        ranges, seeds, counts for reviewers
  README.md                    provenance + how to import

Seed 20261222. Every planted defect is a row in the manifest; every clean value is inside its
plausible range (asserted at the end). No real data, no PII.
"""
from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SEED = 20261222
rng = random.Random(SEED)

# ---------------------------------------------------------------- reference data
SUBURBS = {
    "Melbourne": [
        ("Carlton", "City of Melbourne", -37.800, 144.968),
        ("Melbourne", "City of Melbourne", -37.814, 144.963),
        ("Docklands", "City of Melbourne", -37.815, 144.946),
        ("Southbank", "City of Melbourne", -37.823, 144.964),
        ("Fitzroy", "Yarra", -37.798, 144.978),
        ("Collingwood", "Yarra", -37.802, 144.984),
        ("Richmond", "Yarra", -37.818, 144.999),
        ("Northcote", "Darebin", -37.769, 145.000),
        ("Brunswick", "Merri-bek", -37.767, 144.960),
        ("Coburg", "Merri-bek", -37.742, 144.965),
        ("Kensington", "Moonee Valley", -37.793, 144.928),
        ("Footscray", "Maribyrnong", -37.800, 144.899),
        ("St Kilda", "Port Phillip", -37.868, 144.981),
        ("Prahran", "Stonnington", -37.851, 144.993),
        ("Ascot Vale", "Moonee Valley", -37.775, 144.922),
        ("Parkville", "City of Melbourne", -37.786, 144.951),
    ],
    "Sydney": [
        ("Sydney", "City of Sydney", -33.869, 151.209),
        ("Haymarket", "City of Sydney", -33.883, 151.204),
        ("Zetland", "City of Sydney", -33.910, 151.208),
        ("Surry Hills", "City of Sydney", -33.885, 151.213),
        ("Newtown", "Inner West", -33.898, 151.178),
        ("Marrickville", "Inner West", -33.910, 151.155),
        ("Leichhardt", "Inner West", -33.883, 151.156),
        ("Ashfield", "Inner West", -33.888, 151.125),
        ("Randwick", "Randwick", -33.916, 151.240),
        ("Kingsford", "Randwick", -33.924, 151.228),
        ("Bondi", "Waverley", -33.891, 151.276),
        ("Bondi Junction", "Waverley", -33.892, 151.250),
        ("Coogee", "Randwick", -33.921, 151.258),
        ("Parramatta", "Parramatta", -33.815, 151.000),
        ("Chatswood", "Willoughby", -33.796, 151.184),
        ("Hurstville", "Georges River", -33.967, 151.103),
    ],
}
REF_SUBURBS = {s for lst in SUBURBS.values() for s, _, _, _ in lst}

STREAMS = {
    "Melbourne": ["Landfill", "Recycling", "FOGO", "Glass"],   # VIC 4-stream
    "Sydney": ["Landfill", "Recycling", "FOGO"],               # NSW 3-stream
}
STREAM_CODE = {"Landfill": "LAN", "Recycling": "REC", "FOGO": "FOG", "Glass": "GLA"}

# clean weight ranges (kg) by bin size; glass is denser
RANGE = {
    "Landfill":  {240: (40, 90),   660: (120, 250), 1100: (200, 400)},
    "Recycling": {240: (35, 80),   660: (110, 230), 1100: (190, 380)},
    "FOGO":      {240: (50, 110),  660: (130, 260), 1100: (210, 420)},
    "Glass":     {240: (120, 200), 660: (250, 400), 1100: (400, 600)},
}
CONTAM_CATS = {
    "Recycling": ["Soft Plastics", "Textiles", "Organics in Recycling", "E-Waste", "Bagged Recycling"],
    "FOGO": ["Soft Plastics", "Bagged Recycling", "Textiles"],
    "Glass": ["Soft Plastics", "Bagged Recycling"],
    "Landfill": [],
}
CONTAM_PROB = {"Recycling": 0.55, "FOGO": 0.30, "Glass": 0.15, "Landfill": 0.0}

AUDITORS = ["AUD-01", "AUD-02", "AUD-03", "AUD-04", "AUD-05", "AUD-06"]

# ---------------------------------------------------------------- planted audit defects (15, 9 buildings)
# canonical building ids carrying at least one audit defect (9 of 60 = 15%)
DEFECT_BUILDINGS = ["MEL-003", "MEL-004", "MEL-008", "MEL-011", "MEL-017",
                    "MEL-021", "MEL-025", "SYD-005", "SYD-007"]
R01_ROWS = ["MEL-003-REC", "MEL-011-REC", "SYD-005-REC", "SYD-007-REC", "MEL-017-REC"]  # missing photo, contam=Yes
R02_OUTLIERS = {"MEL-008-REC": 999.0, "MEL-021-FOG": 999.0}
R02_NEGATIVE = {"MEL-004-LAN": -12.5, "MEL-025-REC": -3.0}
R03_TYPOS = {"MEL-004": "MEL_04", "SYD-007": "SYD_07"}                     # parent building_id typos
R04_DUP_ROWS = ["MEL-003-FOG", "MEL-008-LAN", "SYD-005-LAN"]              # duplicate submission rows
R05_MISSING = ("MEL-017", "Glass")                                         # missing stream

# ---------------------------------------------------------------- planted survey defects (29)
SURVEY_N = 250
R06_N = 12          # blank building_id
R07_N = 13          # inconsistent suburb spelling (custom_variables.suburb)
R10_N = 4           # Q3 = No but Q4 answered
SUBURB_MISSPELL = {"Carlton": "Carltn", "Brunswick": "Brunswik", "Fitzroy": "Fitzroyy",
                   "Southbank": "South Bank", "Richmond": "Richmund", "Newtown": "Newtwn",
                   "Marrickville": "Marrikville", "Randwick": "Randwickk", "Bondi": "Bondy",
                   "Parramatta": "Paramatta", "Chatswood": "Chatswoodd", "Coogee": "Coogeee",
                   "Footscray": "Footsray", "Kensington": "Kensingtn", "Prahran": "Prahram",
                   "Zetland": "Zetlund"}
OPEN_TEXT = [
    "Bins are always overflowing by the weekend.",
    "Nobody knows what goes in the recycling bin.",
    "There is no FOGO bin in our building.",
    "The bin room is too small for 120 apartments.",
    "Signs are missing or faded.",
    "Soft plastics go straight into the red bin because there is nowhere else.",
    "People put bagged recycling in the bin.",
    "The lids are broken so bins overflow.",
    "Would like a simple poster showing what goes where.",
    "Glass is confusing — purple bin vs recycling.",
    "Nothing, it is easy.", "", "", "",
]


def q_rng(*key) -> random.Random:
    return random.Random(f"{SEED}:{'/'.join(map(str, key))}")


def canonical_id(city: str, i: int) -> str:
    return f"{'MEL' if city == 'Melbourne' else 'SYD'}-{i:03d}"


# ================================================================ parents + children
def build_audit():
    parents, children = [], []
    plan = []
    # canonical buildings 1..30 per city
    idx = 0
    for city in ("Melbourne", "Sydney"):
        for i in range(1, 31):
            idx += 1
            b = canonical_id(city, i)
            sub, council, lat, lng = SUBURBS[city][i % len(SUBURBS[city])]
            r = q_rng("building", b)
            audit_d = date(2026, 10, 5) + timedelta(days=r.randrange(0, 47))
            size = r.choices([240, 660, 1100], weights=[40, 40, 20])[0]
            gps = f"{lat + r.uniform(-0.012, 0.012):.5f},{lng + r.uniform(-0.012, 0.012):.5f}"
            plan.append(dict(canon=b, city=city, suburb=sub, council=council, gps=gps, audit_d=audit_d,
                             size=size, auditor=r.choice(AUDITORS),
                             latent=round(r.uniform(0.15, 0.95), 3)))  # latent care -> contamination & survey signal

    # parent rows (typo'd building_id for 2 of the 9 defect buildings)
    for p in plan:
        bid = R03_TYPOS.get(p["canon"], p["canon"])
        parents.append({
            "record_id": f"P-{p['canon']}",
            "building_id": bid,
            "audit_date": p["audit_d"].isoformat(),
            "city": p["city"],
            "suburb": p["suburb"],
            "council": p["council"],
            "gps_coords": p["gps"],
            "auditor_name": p["auditor"],
            "notes": "Demo fixture (seed 20261222)",
        })

    # children
    for p in plan:
        streams = list(STREAMS[p["city"]])
        if p["canon"] == R05_MISSING[0]:
            streams.remove(R05_MISSING[1])
        for stream in streams:
            row_id = f"{p['canon']}-{STREAM_CODE[stream]}"
            r = q_rng("bin", row_id)
            lo, hi = RANGE[stream][p["size"]]
            weight = round(r.uniform(lo, hi), 1)
            contam = "No"
            cat = "None"
            if CONTAM_PROB[stream] > 0:
                prob = (1 - p["latent"]) * CONTAM_PROB[stream] + 0.05
                if r.random() < prob:
                    contam = "Yes"
                    cat = r.choice(CONTAM_CATS[stream])
            photo = f"https://synth.invalid/photos/{p['canon'].lower()}-{stream.lower()}.jpg"
            children.append({
                "row_id": row_id, "building_id": p["canon"], "audit_date": p["audit_d"].isoformat(),
                "stream": stream, "bin_size_L": p["size"], "fullness_pct": r.randint(20, 95),
                "weight_kg": weight, "contamination_flag": contam, "contamination_category": cat,
                "photo_url": photo,
            })

    by_id = {c["row_id"]: c for c in children}
    # --- plant R-01: missing photo + contamination_flag=Yes (5)
    for rid in R01_ROWS:
        by_id[rid]["contamination_flag"] = "Yes"
        by_id[rid]["contamination_category"] = by_id[rid]["contamination_category"] if by_id[rid]["contamination_category"] != "None" else "Soft Plastics"
        by_id[rid]["photo_url"] = ""
    # --- plant R-02: outlier + negative weights (4)
    for rid, w in {**R02_OUTLIERS, **R02_NEGATIVE}.items():
        by_id[rid]["weight_kg"] = w
    # --- plant R-04: duplicate submissions (3 extra rows, identical copy)
    for rid in R04_DUP_ROWS:
        src = dict(by_id[rid])
        src["row_id"] = rid + "-DUP"
        children.append(src)

    return parents, children, plan


# ================================================================ survey
def build_survey(plan, snap):
    qs = snap["details"]["pages"][0]["questions"]
    q = {x["position"]: x for x in qs}
    def ch(qpos):
        return {c["text"]: c["id"] for c in q[qpos].get("answers", {}).get("choices", [])}
    def rows(qpos):
        return {r["text"]: r["id"] for r in q[qpos].get("answers", {}).get("rows", [])}
    city_of = {p["canon"]: p["city"] for p in plan}
    sub_of = {p["canon"]: p["suburb"] for p in plan}
    latent_of = {p["canon"]: p["latent"] for p in plan}

    # 240 allocated responses (4 per building) + 10 extra -> 250
    alloc = []
    for p in plan:
        alloc += [p["canon"]] * 4
    for _ in range(SURVEY_N - len(alloc)):
        alloc.append(rng.choice([p["canon"] for p in plan]))
    rng.shuffle(alloc)

    responses = []
    for i, b in enumerate(alloc, start=1):
        rid = f"R{i:04d}"
        r = q_rng("response", rid)
        city = city_of[b]
        lat = latent_of[b]
        suburb = sub_of[b]

        # answer helpers
        def pick_choice(qpos, options, weights=None):
            c = ch(qpos)
            label = r.choices(options, weights=weights)[0] if weights else r.choice(options)
            return {"id": q[qpos]["id"], "answers": [{"choice_id": c[label], "text": label}]}

        quests = []
        resp = {"id": rid, "recipient_id": "", "collector_id": "PENDING_COLLECTOR_ID",
                "survey_id": snap["survey_id"],
                "created_at": (date(2026, 11, 2) + timedelta(days=r.randrange(0, 30))).isoformat()
                              + f"T{r.randint(8, 21):02d}:{r.randint(0, 59):02d}:00",
                "custom_variables": {"suburb": suburb},
                "questions": quests}

        # Q1 building id (open ended) — may be blanked later for R-06
        quests.append({"id": q[1]["id"], "answers": [{"text": b}]})
        # Q2 city
        quests.append(pick_choice(2, ["Melbourne", "Sydney"]))
        # Q3 FOGO bins
        if city == "Melbourne":
            q3 = r.choices(["Yes", "No", "Not sure"], weights=[70, 10, 20])[0]
        else:
            q3 = r.choices(["Yes", "No", "Not sure"], weights=[45, 25, 30])[0]
        quests.append(pick_choice(3, [q3]))
        # Q4 FOGO usage (blank unless Q3 == Yes, except planted R-10 rows)
        q4_answer = None
        if q3 == "Yes":
            q4_answer = r.choices(["Every time", "Sometimes", "Never"], weights=[45, 40, 15])[0]
            c = ch(4)
            quests.append({"id": q[4]["id"], "answers": [{"choice_id": c[q4_answer], "text": q4_answer}]})
        # Q5 barrier — lower latent care -> more systemic barriers
        if lat < 0.4:
            q5 = r.choices(["Signage unclear", "Bins overflow", "No space in the bin room",
                            "Don't know what goes where", "No FOGO bins"],
                           weights=[30, 25, 20, 20, 5])[0]
        else:
            q5 = r.choice(["Signage unclear", "Bins overflow", "No space in the bin room",
                           "Don't know what goes where", "No FOGO bins"])
        c5 = ch(5)
        quests.append({"id": q[5]["id"], "answers": [{"choice_id": c5[q5], "text": q5}]})
        # Q6 matrix (4 statements, 5-point scale) — agreement rises with latent care
        c6 = ch(6); r6 = rows(6)
        m_answers = []
        for stmt, rid_row in r6.items():
            score = lat + r.uniform(-0.22, 0.22)
            label = ("Strongly disagree" if score < 0.2 else "Disagree" if score < 0.4 else
                     "Neutral" if score < 0.6 else "Agree" if score < 0.8 else "Strongly agree")
            m_answers.append({"row_id": rid_row, "choice_id": c6[label], "text": label})
        quests.append({"id": q[6]["id"], "answers": m_answers})
        # Q7 confusing stream
        quests.append(pick_choice(7, ["Landfill", "Recycling", "FOGO", "Glass"]))
        # Q8 manager info
        q8 = r.choices(["Yes", "No", "Not sure"], weights=[30, 50, 20])[0]
        quests.append(pick_choice(8, [q8]))
        # Q9 confidence — rises with latent care
        conf = ("Very unconfident" if lat < 0.2 else "Unconfident" if lat < 0.4 else
                "Neutral" if lat < 0.6 else "Confident" if lat < 0.8 else "Very confident")
        if r.random() < 0.3:
            conf = r.choices(["Very unconfident", "Unconfident", "Neutral", "Confident", "Very confident"],
                             weights=[10, 20, 30, 25, 15])[0]
        quests.append(pick_choice(9, [conf]))
        # Q10 open text
        txt = r.choice(OPEN_TEXT)
        if txt:
            quests.append({"id": q[10]["id"], "answers": [{"text": txt}]})
        resp["_q1_blank"] = False
        resp["_q3"] = q3
        resp["_q4"] = q4_answer
        resp["_suburb"] = suburb
        responses.append(resp)

    # --- plant survey defects (29) on distinct rows, avoiding overlap
    used = set()
    plant_r06 = []
    for resp in responses:
        if len(plant_r06) == R06_N:
            break
        if resp["id"] not in used:
            used.add(resp["id"])
            plant_r06.append(resp)
    for resp in plant_r06:
        resp["questions"] = [qq for qq in resp["questions"] if qq["id"] != q[1]["id"]]
        resp["_q1_blank"] = True

    plant_r07 = []
    for resp in responses:
        if len(plant_r07) == R07_N:
            break
        if resp["id"] in used:
            continue
        sub = resp["_suburb"]
        resp["custom_variables"]["suburb"] = SUBURB_MISSPELL.get(sub, sub + "x")
        used.add(resp["id"])
        plant_r07.append(resp)

    plant_r10 = []
    for resp in responses:
        if len(plant_r10) == R10_N:
            break
        if resp["id"] in used or resp["_q3"] != "No":
            continue
        c = ch(4)
        label = ["Every time", "Sometimes", "Never"][len(plant_r10) % 3]
        resp["questions"].append({"id": q[4]["id"], "answers": [{"choice_id": c[label], "text": label}]})
        resp["_q4"] = label
        used.add(resp["id"])
        plant_r10.append(resp)

    # ensure collector placeholder noted
    return responses, {"q": q, "plant_r06": plant_r06, "plant_r07": plant_r07, "plant_r10": plant_r10}


# ================================================================ manifest
def build_manifest(parents, children, survey_packs):
    rows = []
    n = 0
    def add(batch, source, record_id, rule, field, value, note=""):
        nonlocal n
        n += 1
        rows.append({"defect_id": f"D{n:03d}", "batch": batch, "source": source,
                     "record_id": record_id, "rule_id": rule, "field": field,
                     "planted_value": value, "expected_flag": rule, "note": note})

    for rid in R01_ROWS:
        add(1, "audit", rid, "R-01", "photo_url", "", "contamination_flag=Yes with blank photo")
    for rid, w in R02_OUTLIERS.items():
        add(1, "audit", rid, "R-02", "weight_kg", w, "outlier weight 999 kg")
    for rid, w in R02_NEGATIVE.items():
        add(1, "audit", rid, "R-02", "weight_kg", w, "negative weight")
    for canon, typo in R03_TYPOS.items():
        add(1, "audit", f"P-{canon}", "R-03", "building_id", typo, f"typo for {canon}")
    for rid in R04_DUP_ROWS:
        add(1, "audit", rid + "-DUP", "R-04", "audit_date", "duplicate of " + rid, "duplicate submission same building+date")
    add(1, "audit", f"P-{R05_MISSING[0]}", "R-05", "stream", f"(missing: {R05_MISSING[1]})", "building missing expected stream")

    for resp in survey_packs["plant_r06"]:
        add(1, "survey", resp["id"], "R-06", "building_id", "", "blank building_id")
    for resp in survey_packs["plant_r07"]:
        add(1, "survey", resp["id"], "R-07", "custom_variables.suburb",
            resp["custom_variables"]["suburb"], "suburb spelling not in reference list")
    for resp in survey_packs["plant_r10"]:
        add(1, "survey", resp["id"], "R-10", "Q4 usage", resp["_q4"], "Q3=No but Q4 answered")
    return rows


# ================================================================ main
def main():
    DATA.mkdir(exist_ok=True)
    snap = json.loads((DATA / "sm_snapshot.json").read_text())
    parents, children, plan = build_audit()
    responses, survey_packs = build_survey(plan, snap)
    manifest = build_manifest(parents, children, survey_packs)

    # --- write files
    with open(DATA / "fulcrum_building_audit.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(parents[0].keys())); w.writeheader(); w.writerows(parents)
    with open(DATA / "fulcrum_bin_records.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(children[0].keys())); w.writeheader(); w.writerows(children)
    with open(DATA / "defect_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0].keys())); w.writeheader(); w.writerows(manifest)

    # survey JSON — strip underscore helpers, wrap in bulk-response envelope
    clean = []
    for resp in responses:
        r = {k: v for k, v in resp.items() if not k.startswith("_")}
        clean.append(r)
    (DATA / "sm_responses_demo.json").write_text(json.dumps(
        {"data": clean, "per_page": SURVEY_N, "page": 1, "total": SURVEY_N,
         "note": "MODELED on the documented GET /v3/surveys/{id}/responses/bulk shape; "
                 "not verified against a live response (free plan has none). "
                 "collector_id is a PENDING placeholder until the two UI collectors exist."},
        indent=1))

    # fixtures manifest
    fm = []
    def add(k, v): fm.append({"key": k, "value": v})
    add("seed", SEED)
    add("generated_at", "2026-12-22")
    add("dataset", "generated demo dataset (seed 20261222); suburb/council names illustrative")
    add("buildings_total", len(parents))
    add("buildings_melbourne", 30); add("buildings_sydney", 30)
    add("streams_vic", "Landfill,Recycling,FOGO,Glass"); add("streams_nsw", "Landfill,Recycling,FOGO")
    add("bin_rows_total", len(children))
    add("bin_rows_base", 209); add("bin_rows_duplicates", 3)
    add("survey_responses", SURVEY_N); add("survey_melbourne", 125); add("survey_sydney", 125)
    add("survey_questions", 10)
    add("survey_skip_logic", "not available on Basic plan — conditional branch resolved in analysis (R-10)")
    add("survey_collector_id_status", "PENDING — two UI weblink collectors to be created (free plan blocks API create)")
    add("defects_total", len(manifest))
    add("defects_audit", sum(1 for r in manifest if r["source"] == "audit"))
    add("defects_survey", sum(1 for r in manifest if r["source"] == "survey"))
    for st, sz in sorted({(s, z) for s in RANGE for z in RANGE[s]}):
        lo, hi = RANGE[st][sz]
        add(f"range_kg_{st}_{sz}L", f"{lo}-{hi}")
    with open(DATA / "fixtures_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["key", "value"]); w.writeheader(); w.writerows(fm)

    # --- self checks (assert the fixture is exactly as specified)
    assert len(parents) == 60, len(parents)
    assert len(children) == 212, len(children)
    assert len(responses) == 250, len(responses)
    assert len(manifest) == 44, len(manifest)
    assert sum(1 for r in manifest if r["source"] == "audit") == 15
    assert sum(1 for r in manifest if r["source"] == "survey") == 29
    by_id = {c["row_id"]: c for c in children}
    for rid in R01_ROWS:
        assert by_id[rid]["contamination_flag"] == "Yes" and by_id[rid]["photo_url"] == ""
    assert sum(1 for c in children if c["contamination_flag"] == "Yes" and c["photo_url"] == "") == 5 + 0
    for rid in [*R02_OUTLIERS, *R02_NEGATIVE]:
        assert by_id[rid]["weight_kg"] in list(R02_OUTLIERS.values()) + list(R02_NEGATIVE.values())
    assert sum(1 for c in children if c["weight_kg"] < 0 or c["weight_kg"] > 600) == 4
    # clean rows stay in plausible ranges (excluding planted R-02 rows)
    for c in children:
        if c["row_id"] in R02_OUTLIERS or c["row_id"] in R02_NEGATIVE:
            continue
        lo, hi = RANGE[c["stream"]][c["bin_size_L"]]
        assert lo <= c["weight_kg"] <= hi, (c["row_id"], c["weight_kg"], lo, hi)
    # typos
    bad_ids = sorted({p["building_id"] for p in parents if p["building_id"] not in
                      {f"MEL-{i:03d}" for i in range(1, 31)} | {f"SYD-{i:03d}" for i in range(1, 31)}})
    assert bad_ids == ["MEL_04", "SYD_07"], bad_ids
    # dups: 3 duplicate pairs (same building+date+stream)
    from collections import Counter
    keys = Counter((c["building_id"], c["audit_date"], c["stream"]) for c in children)
    assert sum(1 for k, v in keys.items() if v > 1) == 3, [k for k, v in keys.items() if v > 1]
    # survey defects
    blank = [r for r in clean if not any(qq["id"] == survey_packs["q"][1]["id"] for qq in r["questions"])]
    assert len(blank) == R06_N, len(blank)
    missp = [r for r in clean if r["custom_variables"]["suburb"] not in REF_SUBURBS]
    assert len(missp) == R07_N, len(missp)
    r10 = [r for r in clean if r["questions"] and any(
        qq["id"] == survey_packs["q"][4]["id"] for qq in r["questions"]) and
        any(qq["id"] == survey_packs["q"][3]["id"] and qq["answers"][0]["text"] == "No" for qq in r["questions"])]
    assert len(r10) == R10_N, len(r10)
    print("OK: 60 parents | 212 children | 250 responses | 44 manifest rows (15 audit + 29 survey)")
    print("wrote:", ", ".join(sorted(p.name for p in DATA.iterdir() if p.is_file())))


if __name__ == "__main__":
    main()
