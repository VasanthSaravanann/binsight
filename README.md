# BinSight

**A friendly, quality-first look at what really happens in apartment waste and recycling.**

BinSight is a small open-source project that takes messy waste-audit records from apartment
buildings and resident survey answers, cleans them up with a clear set of quality checks, and turns
them into numbers people can actually trust — in Excel, a one-page brief, and a simple website.

Think of it as a demonstration of good data hygiene for a real-world problem: 62 apartment
buildings across Melbourne and Sydney, 223 bin records, and 274 resident survey responses, all
wired into one reproducible pipeline.

- **See it live:** <https://portal-psi-weld.vercel.app>
- **Read the code:** <https://github.com/VasanthSaravanann/binsight>

---

## What you can do with it

- **Explore the Data & QA tab** — see how many records passed QA, how many were flagged, and why.
- **Look at the Survey tab** — resident responses by city, the top barriers to recycling, and how
  clear people find bin-room signage.
- **Open the Reporting tab** — headline diversion and contamination rates, Melbourne vs Sydney, a
  sortable building scorecard with confidence grades, and a scatter plot linking resident clarity
  to recycling contamination.
- **Download the workbooks** — a full QA exception log, an executive dashboard, a native PivotTable
  workbook, and a printable one-page council brief.
- **Run it yourself** — one command regenerates everything from scratch.

---

## A quick look

| Data & QA | Survey | Reporting |
|---|---|---|
| ![Data & QA tab](docs/SCREENSHOTS/portal_data.png) | ![Survey tab](docs/SCREENSHOTS/portal_survey.png) | ![Reporting tab](docs/SCREENSHOTS/portal_reporting.png) |

---

## The numbers at a glance

| | |
|---|---|
| Apartment buildings | **62** — 31 Melbourne, 31 Sydney |
| Bin records (clean) | **223** across 4 waste streams (Glass in Melbourne only) |
| Resident survey responses | **274** (261 linked to a building) |
| Quality checks | **46 of 46** seeded problems caught — 0 false alarms |
| Landfill diversion rate | **74.2%** by mass (Melbourne 79.6%, Sydney 66.8%) |
| Contamination | **19.3%** overall; **34.4%** of recycling bins |
| Building trust grades | A 37 · B 14 · C 6 · D 5 |

---

## How it works

```text
      Fulcrum                          SurveyMonkey
  (field audit form)               (resident survey)
       |                                 |
       v                                 v
  building + bin records         274 survey responses
       \                               /
        \                             /
         v                           v
     BinSight QA pipeline — 11 quality rules
     scores itself against a list of seeded problems
                    |
                    v
              one metrics.json  (single source of truth)
          /            |                 \
         v             v                  v
  QA workbook     Executive dashboard   3-tab web portal
                  + one-page brief
```

Everything you see — the website, the workbooks and the PDF — is generated from the same
`metrics.json`, so the numbers always agree. The short code in the corner of the site (e.g.
`1e37f33f565e`) is a fingerprint of that file, letting you confirm two outputs came from the same run.

The audit side uses a **Fulcrum** form (a parent building record with a repeatable bin-records
section), and the survey side uses **SurveyMonkey** with two web-link collectors (Melbourne and
Sydney). A thin Python layer connects them to a QA pipeline that produces everything else.

---

## What makes it trustworthy

- **It grades its own work.** Before the data is generated, every seeded problem (a missing photo, an
  impossible weight, a typo in a building ID, a duplicate submission) is written into a defect
  ledger. The QA run then shows exactly how many were caught — and how many false alarms it raised.
- **Nothing is flagged silently.** The exception log lists each flagged record, the rule it broke,
  how serious it is, and a recommended fix.
- **Confidence is visible.** Each building gets a trust grade (A–D) based on its data quality, so a
  poorly audited building can't masquerade as the worst (or best) performer.
- **Audit and survey are linked.** Building-level recycling contamination is compared with how
  clearly residents understand the bin room — with a correlation, a p-value and a quartile
  comparison, and a plain note about what it does and doesn't mean.
- **The pipeline is guarded.** Every push runs the full rebuild and a verification suite in GitHub
  Actions, checking counts, the shared fingerprint, downloads, PivotTables and the live site.

---

## Try it yourself

```bash
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt

# rebuild everything (fixtures -> QA -> workbooks -> portal -> brief)
./.venv/bin/python scripts/run_all.py --batch2

# check the results
./.venv/bin/python scripts/verify_outputs.py

# look at the portal locally
./.venv/bin/python -m http.server 8000 --directory portal
```

---

## What's in the box

| Path | What it is |
|---|---|
| `outputs/metrics.json` | The single data file everything else is built from |
| `outputs/QA_Exception_Log.xlsx` | QA scorecard, exception log, rule summary and the defect ledger |
| `outputs/BinSight_Executive_Dashboard.xlsx` | Executive summary, building scorecard, linkage, printable council brief |
| `outputs/BinSight_Executive_Dashboard_Pivot.xlsx` | Native Excel PivotTables with slicers |
| `outputs/Council_Brief.pdf` | One-page plain-language brief |
| `outputs/real_council_QA.xlsx` | Quality check of a **real** council dataset (unplanted problems) |
| `portal/` | The 3-tab static website (Data & QA · Survey · Reporting) |
| `data/` | The generated dataset, the defect ledger, clean tables and metadata |
| `scripts/` | Fixture builder, QA pipeline, workbook and portal builders, verification, helpers |
| `docs/` | Runbook, Excel guide, real-data notes, resident feedback summary, screenshots |

**Guides worth a read:**
[operations runbook](docs/PORTAL_OPS_RUNBOOK.md) ·
[how the Excel PivotTables are built](docs/EXCEL_GUIDE.md) ·
[what a real council dataset taught us](docs/REAL_DATA_QA.md) ·
[resident feedback summary](docs/RESIDENT_FEEDBACK_SUMMARY.md) ·
[changelog](CHANGELOG.md)

---

## Good to know

- **This is a demonstration dataset.** The buildings, bin weights and survey responses are
  generated (with fixed random seeds) so anyone can reproduce the results exactly. Suburb and
  council names are illustrative — it is not a report on real sites.
- **Clean, repeatable, checked.** Running the pipeline twice gives the same fingerprint; a
  verification script (and CI) refuses to ship if the QA gate, counts, files or live site disagree.
- **A real-data sanity check.** The same QA mindset was also applied to a genuine public dataset from
  the City of Melbourne (waste-related customer service requests, CC BY 4.0). Nobody planted those
  problems — missing suburbs, open tickets with completion days, duplicate-looking same-day requests
  — and the findings, including a definition trap worth avoiding, are written up in
  [`docs/REAL_DATA_QA.md`](docs/REAL_DATA_QA.md). That dataset's raw rows stay local; only the QA
  output is published, with attribution in `data/real_council/ATTRIBUTION.md`.
- **Free tools only.** Everything here runs on the free tiers of Fulcrum and SurveyMonkey plus
  ordinary Python; no paid features are required.

---

*BinSight — small project, clear numbers, fewer surprises.*
