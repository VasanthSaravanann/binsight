# BinSight — a QA-first multi-unit waste audit & portal prototype

**Repo:** <https://github.com/VasanthSaravanann/binsight> · **Live portal:** <https://portal-psi-weld.vercel.app>
**Snapshot:** batch 2 · metrics sha256 `1e37f33f565e` · seed `20261222` · 2026-12-22

BinSight turns messy apartment-building waste-audit records and resident survey responses into
figures you can trust. It joins a relational **Fulcrum** field app and a multi-site **SurveyMonkey**
survey through a Python quality-assurance pipeline that scores itself against a planted-defect
ledger, and publishes the result as **Excel** workbooks, a one-page PDF brief and a 3-tab static web
portal — modelled across **62 apartment buildings in Melbourne (VIC) and Sydney (NSW)**
(60 baseline + 2 added by the maintenance simulation).

The dataset is generated to be reproducible (seed `20261222`); suburb and council names are
illustrative context. Every headline number is regenerated from one `metrics.json` and stamped with
its sha256 across the portal, the workbook cover and the PDF footer.

---

## Headline results (batch 2, from `outputs/metrics.json`)

| | |
|---|---|
| Buildings audited | **62** (31 Melbourne · 31 Sydney) · 64 audit submissions · 223 clean bin records |
| Survey responses | **274** (137 Melbourne · 137 Sydney), 261 linked to a building |
| Defect-ledger QA | **46 / 46 planted defects caught** (audit 16/16, survey 30/30), **49 exception rows**, **0 false positives** |
| Landfill diversion rate | **74.2%** by mass (Melbourne 79.6% · Sydney 66.8%) |
| Contamination | **19.3%** overall · **34.4%** of recycling bins |
| Resident clarity ↔ recycling contamination | ρ = −0.249 (n=62, permutation p=0.047); lowest-clarity quartile **53.3%** vs highest **13.3%** (4.0×) |
| Trust grades (A→D) | A 37 · B 14 · C 6 · D 5 |

Reproducible: re-running the pipeline yields the same `metrics.json` sha256. The batch-1 baseline is
archived at `outputs/batch1/` (sha `b89f7dbfeb96`; 60 buildings, 44/44 caught, 47 rows).

---

## Screenshots

| Data & QA | Survey | Reporting |
|---|---|---|
| ![Data & QA tab](docs/SCREENSHOTS/portal_data.png) | ![Survey tab](docs/SCREENSHOTS/portal_survey.png) | ![Reporting tab](docs/SCREENSHOTS/portal_reporting.png) |

Workbooks and PDF: `outputs/QA_Exception_Log.xlsx`, `outputs/BinSight_Executive_Dashboard.xlsx`,
`outputs/Council_Brief.pdf`.

---

## Architecture & single source of truth

```text
Fulcrum (cloud, via MCP)                 SurveyMonkey (cloud, free Basic plan)
  building_audit (parent)                  10-question survey (created via API)
  bin_records  (repeatable)                2 weblink collectors — created in UI
  imported via CSV zip (UI)                collector ids/urls read via API
  60 parents + 212 children                no skip logic (paid-plan feature)
            \                                          /
             \      Local demo fixtures (data/)       /
              \  274 responses linked to real         /
               \ collector_ids; batch 2 sync         /
                \                                    /
                 v                                  v
        Automated Python QA & harmonisation pipeline
        rules R-01…R-11 → scored against data/defect_manifest.csv
                         |
                         v
                  metrics.json  (sha256 = 1e37f33f565e…)
          /              |                  \
         v               v                   v
QA_Exception_Log.xlsx   BinSight_Executive_Dashboard.xlsx   3-Tab static portal
                         Council_Brief.pdf                    (Data & QA · Survey · Reporting)
```

Every output — QA log, workbook, PDF, portal — reads the same `metrics.json`, so numbers cannot
drift. The `sha256` prefix is printed on the portal header, the workbook cover, the PDF footer and
this README.

---

## Design highlights

| | | Where to see it |
|---|---|---|
| **N1** | **Defect ledger → scored QA.** Every planted defect is keyed to a record and a rule; the QA log is scored against the ledger: *"44 planted → 44 caught, 0 false positives"* (batch 2: 46/46, with 1 resolved). | `data/defect_manifest.csv` · QA Scorecard sheet · portal Data & QA |
| **N2** | **Barrier ↔ contamination linkage.** Resident clarity sentiment joined to building recycling contamination: Spearman ρ (permutation p), quartile gap. | `outputs/metrics.json` → `linkage` · Linkage sheet + scatter · portal Reporting |
| **N3** | **Trust grade A–D per building** so a contaminated building with no QA'd data cannot masquerade as the worst site. | Building Scorecard · portal Reporting |
| **N4** | **Branching without the paid skip-logic feature.** The FOGO follow-up is asked unconditionally; inconsistent paths are flagged `R-10` and excluded from FOGO metrics. | Exception rule R-10 · `data/README.md` |
| **N5** | **Reproducibility stamp.** The same `sha256` on portal, workbook cover and PDF; re-running the pipeline reproduces it. | `outputs/metrics.json` · portal footer |

---

## Domain logic

- **VIC 4-stream vs NSW 3-stream** modelled explicitly: Melbourne = Landfill, Recycling, FOGO, Glass;
  Sydney = Landfill, Recycling, FOGO (organics). City comparisons use **rates**, never raw kilograms
  across states.
- **Plausible clean weights** (kg) by stream and bin size: 240L 40–90 (glass 120–200) · 660L 120–250
  (glass 250–400) · 1100L 200–400 (glass 400–600). Every clean value sits inside its range; only
  planted R-02 rows fall outside. Full table in `data/README.md`.
- **Diversion rate** = `1 − landfill_kg / total_kg` (mass-based, clean weights) — stated in the
  workbook cover, portal and PDF.
- **Planted audit defects (15 → 16 after batch 2):** missing photo where contamination flagged,
  outlier (`999 kg`) and negative weights, typo `building_id` (`MEL_04`, `SYD_07`, `MEL_031`),
  duplicate same-date submissions, missing stream.
- **Planted survey defects (29 → 30):** blank `building_id`, inconsistent suburb spelling, and
  conditional-path inconsistency (Q3 = "No" but Q4 answered).
- **Batch 2 maintenance simulation:** 2 new buildings (MEL-031, SYD-031), 2 re-audits, 24 new survey
  responses, 3 new defects, 1 resolved (`MEL_04` → `MEL-004`). Before → after: planted 44 → 46,
  exception rows 47 → 49, recall 46/46, buildings 60 → 62. Details in `CHANGELOG.md`.

---

## Repository outputs

| Artifact | Purpose |
|---|---|
| `outputs/metrics.json` | Single validated payload feeding every surface (sha256) |
| `outputs/QA_Exception_Log.xlsx` | Read Me · QA Scorecard (recall split by source) · 49 Exceptions · Rule Summary · Defect Manifest · clean Data table |
| `outputs/BinSight_Executive_Dashboard.xlsx` | Cover · Executive Summary · Building Scorecard (62 Sites) · Linkage · printable Council Brief · 3 Pivot-ready Data Tables |
| `outputs/Council_Brief.pdf` | One-page plain-language brief generated from the same metrics |
| `outputs/real_council_QA.xlsx` | **Real-data QA strand** — QA of City of Melbourne open waste-service-request data (CC BY 4.0): 23,948 exception rows across 4 unplanted defect types + 30-record manual verification sample |
| `docs/REAL_DATA_QA.md` | What the real dataset broke, precision of the manual sample, and the trap that was not a defect |
| `outputs/BinSight_Executive_Dashboard_Pivot.xlsx` | **Native Excel PivotTables + slicers** (3 pivots, 2 slicers; worked example built with `excel-mcp-server`; totals reconcile with `metrics.json`) |
| `docs/EXCEL_GUIDE.md` | How the pivot workbook is built, refreshed and verified |
| `docs/PORTAL_OPS_RUNBOOK.md` §8 | Access model, token rotation, collector-spam and deploy-rollback procedures |
| `portal/` | Static 3-tab portal: **Data & QA**, **Survey**, **Reporting** (+ downloads) |
| `docs/PORTAL_OPS_RUNBOOK.md` | Non-technical operations guide (monthly refresh, onboarding building #63, reading flags, publishing) |
| `docs/STAKEHOLDERS.md` | Stakeholder needs map and working agreements |
| `docs/OPEN_QUESTIONS.md` | Questions to settle with a client/operations team in week 1 |
| `docs/RESIDENT_FEEDBACK_SUMMARY.md` | Resident-facing feedback summary in plain language |
| `CHANGELOG.md` | Batch 1 and batch 2 changes, before/after numbers, fixes kept for the record |
| `data/README.md` | Dataset provenance, defect ledger schema, clean ranges, join keys |
| `data/batch2/README.md` | The maintenance-simulation batch and how to push it to Fulcrum |

---

## Repository structure

```text
binsight/
├── README.md
├── SKILL.md                     # project brain (decisions, history, open questions)
├── CHANGELOG.md
├── requirements.txt
├── data/                        # fixtures, defect ledger, snapshot, clean/ tables, batch1/, batch2/, real_council/
│   └── apartment_waste_audit/   # parent export, child import csv, import zip
├── scripts/                     # build_fixtures · build_batch2 · sm_setup · sm_link_collectors ·
│                                # qa_pipeline · make_workbooks · make_pivot_workbook · make_portal ·
│                                # prepare_import · run_all · verify_outputs · qa_real_council
├── .github/workflows/           # guardrail.yml — rebuild + verify on every push/PR
├── outputs/                     # metrics.json, workbooks, Council_Brief.pdf (+ batch1/ archive)
├── portal/                      # index.html, app.js, styles.css, data/metrics.json, downloads/
├── docs/                        # runbook, stakeholders, open questions, resident summary, EXCEL_GUIDE, SCREENSHOTS/
└── .venv/                       # python 3.15 · openpyxl 3.1.5 · pandas 3.1.2 · xlsxwriter 3.3.7
```

---

## Quick start

```bash
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt

# batch 1 baseline (writes outputs/metrics.json sha b89f7dbfeb96)
./.venv/bin/python scripts/run_all.py

# batch 2 maintenance simulation (current outputs, sha 1e37f33f565e)
./.venv/bin/python scripts/run_all.py --batch2

# verify the QA gate
./.venv/bin/python -c "import json;m=json.load(open('outputs/metrics.json'));q=m['qa'];print(q['caught']['total'],'/',q['planted']['total'],'rows',q['exception_rows'],'FP',q['false_positives'],'sha',m['meta']['sha256'][:12])"

# guardrail: verify all artifacts + the live portal (CI runs this on every push)
./.venv/bin/python scripts/verify_outputs.py --live

# real-data strand (needs the raw CSV in data/real_council/raw_full.csv, not committed)
./.venv/bin/python scripts/qa_real_council.py

# optional: rebuild the native PivotTable workbook (needs excel-mcp-server)
./.venv/bin/pip install excel-mcp-server && ./.venv/bin/python scripts/make_pivot_workbook.py

# serve the portal locally
./.venv/bin/python -m http.server 8000 --directory portal

# deploy (optional)
vercel deploy portal --prod --yes
```

---

## The two cloud tools (what was actually done where)

### Fulcrum (trial org)
- Form created **via MCP** (`schema_build_form` → `forms_validate` → `forms_create`): *Apartment
  Waste Audit* `96cc8c3d-6232-4670-88ce-16cda67c70de` — 9 parent fields + repeatable `bin_records`
  (7 fields). Records are **read-only through MCP** (`query_records`).
- Records entered via **CSV import in the UI** as a parent+child zip: **60 parents, 212 children**
  (verified by `SELECT COUNT(*)` via Query MCP). Join header: parent `fulcrum_id`, child
  `fulcrum_parent_id` (`data/export_header.txt`).
- Batch 2 (2 new buildings + 2 re-audits) is a local sync fixture under `data/batch2/`; the exact
  import procedure is in `data/batch2/README.md`.

### SurveyMonkey (Basic / free plan)
- Survey `424374311` — *Resident Recycling & Barriers Survey — Melbourne & Sydney* — **10 questions
  created via API** (open text, choice, 5-point Likert matrix).
- **2 weblink collectors created in the UI** because `POST /v3/surveys/{id}/collectors` returns 403
  on the free plan: Melbourne <https://www.surveymonkey.com/r/92QTV5Q> (`441763801`), Sydney
  <https://www.surveymonkey.com/r/92W9KP5> (`441763805`).
- **Skip logic is a paid-plan feature** — not available on the free plan in the UI or API. The
  conditional FOGO follow-up is asked of everyone; branching is resolved in analysis (`R-10`).
- Free caps: 10 questions/survey · 10 visible responses/survey · 3 collectors. The **274 responses
  live locally**, modelled on the documented `responses/bulk` shape and linked to the real collector
  IDs.
- API quota (draft/private app): **120 requests/minute · 500 requests/day**, resets 00:00 UTC. The
  client spaces calls 0.6 s, counts calls per UTC day (`data/.sm_quota.json`) and hard-stops at 400.

---

## Real-data QA strand (unplanted defects)

Alongside the labelled fixture, the same QA discipline was run over a **real** council dataset:
**City of Melbourne Open Data — Customer service requests, with resolution time** (CC BY 4.0;
46,479 rows, waste category subset 20,598 rows). Nobody planted these defects:

| Rule | Defect | Rows |
|---|---|---|
| RD-01 | UTF-8 BOM in the header (naive CSV reader fails on column 1) | 1 file |
| RD-02 | Missing suburb | 11,031 (53.6%) |
| RD-03 | Open ticket (WIP/NEW) carries `days_to_complete` while `date_completed` is blank | 228 |
| RD-04 | Same-day repeat groups (same date, suburb, service, status) — review flags only | 12,687 in 4,359 groups |
| RD-05 | No unique ticket id column (duplicate cannot be proven) | schema |

A naive `days_to_complete ≠ date_completed − date_received` check flags 1,932 rows — inspection shows
**all 1,932** are same-day completions counted as 1 day: a definition, not an error. Manual
verification sample: 30 records, **18/18 verifiable rows confirmed**, RD-04 rows classified
"unverifiable" (no ticket id). Raw rows are not published — QA outputs only
(`outputs/real_council_QA.xlsx`, `docs/REAL_DATA_QA.md`, `data/real_council/ATTRIBUTION.md`).
This strand is **not** fed into `metrics.json` or the labelled recall gate.

---

## Limitations and what changes with real data

- **PivotTables:** the pipeline-generated `BinSight_Executive_Dashboard.xlsx` is **Pivot-ready**
  (clean Excel Tables + summary sheets) because openpyxl cannot author PivotTables. A separate
  worked example, `outputs/BinSight_Executive_Dashboard_Pivot.xlsx`, carries **3 native PivotTables
  and 2 slicers** built through the `excel-mcp-server` (`scripts/make_pivot_workbook.py`,
  `docs/EXCEL_GUIDE.md`); its cached totals reconcile with `metrics.json` (diversion 74.2%,
  contamination 19.3%, trust grades 37/14/6/5).
- **Dataset calibration:** diversion (74.2%) is above the 40–60% design range and Melbourne recycling
  contamination (43.8%) is above 15–25% — properties of the generated dataset, retained for
  consistency with the 60+212 rows already imported into Fulcrum. Recorded in
  `metrics.meta.calibration_note`.
- **N2 is designed, not discovered:** clarity sentiment and contamination share a latent building
  variable in the generator; the correlation is a demonstration of the analysis, not an empirical
  finding.
- **With real data:** replace fixtures with scheduled Fulcrum/SurveyMonkey exports; add ethics/PII
  handling, suppression thresholds and council/cultural review; move the portal to managed hosting
  with authentication; upgrade SurveyMonkey to unlock skip logic and response export.
