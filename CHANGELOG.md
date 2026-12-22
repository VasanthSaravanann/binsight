# Changelog

All changes to **BinSight**, in order. Every entry carries the `metrics.json` sha256 prefix so a
reader can confirm which artifact set came from which snapshot. Dates are local (AEDT).

---

## 2026-12-22 — Real-data QA strand · CI guardrail + rollback drill · access/incident runbook

**metrics sha256 unchanged `1e37f33f565e`** (the labelled fixture pipeline is untouched)

### Block A — Real-data QA strand (unplanted defects)
- Source: City of Melbourne Open Data — *Customer service requests, with resolution time* (CC BY 4.0,
  46,479 rows, 2014–2016). Subset: category `Waste, Street Cleaning and Litter` — **20,598 rows**.
- Added `scripts/qa_real_council.py` → `outputs/real_council_QA.xlsx` (`Summary`, `Exceptions` —
  23,948 rows, `Rule Summary`, `Manual Verification` 30-record sample), `docs/REAL_DATA_QA.md`,
  `data/real_council/ATTRIBUTION.md`. Raw CSV stays local (QA outputs only; not committed).
- Unplanted defects: **RD-01** UTF-8 BOM header (1 file) · **RD-02** missing suburb 11,031 (53.6%) ·
  **RD-03** open ticket (WIP/NEW) with `days_to_complete` but blank `date_completed` 228 ·
  **RD-04** same-day repeat groups 12,687 rows in 4,359 groups (review flags, unverifiable) ·
  **RD-05** no unique ticket id (schema).
- Trap documented, not flagged: naive `days_to_complete ≠ date_completed − date_received` flags
  1,932 rows — all same-day completions counted as 1 day (inclusive rule), a definition not an error.
- Manual verification sample: **18/18 verifiable rows confirmed** (10 RD-02 + 8 RD-03); 12 RD-04
  sample rows from 5 groups classified "unverifiable" (no ticket id).
- Kept separate from `metrics.json` / the recall gate (real data has no ground truth; no sha change).

### Block B — CI guardrail + rollback drill
- Added `scripts/verify_outputs.py`: metrics keys + expected values (62 buildings, 46/46, 49 rows,
  FP ≤ 2, recall 100%), byte-identical `outputs/metrics.json` ↔ `portal/data/metrics.json`, all 8
  `portal/downloads/*` copies match sources, required artifacts exist, pivot workbook has 3 pivot
  tables + 2 slicers (OOXML parts), real-data workbook has its 4 sheets, optional `--live` check of
  deployed sha + download links.
- Added `.github/workflows/guardrail.yml` (push/PR: install → `run_all.py --batch2` →
  `verify_outputs.py --live` → banned-token check).
- Patched `scripts/make_portal.py` to find Chrome cross-platform (`CHROME_BIN`, macOS path,
  `google-chrome`/`chromium`) so the brief PDF renders on the Linux runner.
- First Action run failed only because the banned-token grep matched its own workflow file
  (self-match) → excluded the workflow file → green on rerun (`51008950421`).
- **Rollback drill** on branch `drill/break-count` (kept for evidence): injected
  `counts.buildings = 61` → run **`51009184660` failed** at *Verify artifacts* with
  `✗ counts.buildings = 61 expected 62` → `git revert ad69447` → run **`51009398847` green**.
  Screenshots: `docs/SCREENSHOTS/ci_red.png`, `docs/SCREENSHOTS/ci_green.png`.

### Block D — Access and incident hygiene
- Added `docs/PORTAL_OPS_RUNBOOK.md` **§8 Access, secrets and incidents**: access role model
  (Fulcrum / SurveyMonkey / GitHub / Vercel), token rotation and leak steps, **collector-spam
  procedure** (close → new UI collector → `sm_setup.py` → `sm_link_collectors.py` → `run_all --batch2`
  → deploy → CHANGELOG), deploy rollback.
- Collector-spam drill: **procedure written, not executed** (needs UI clicks; the free plan blocks
  collector creation via API — honest state).

## 2026-12-22 — Native Excel PivotTable workbook via excel-mcp-server

**metrics sha256 unchanged: `1e37f33f565e`** (no metrics touched)

- Installed [`excel-mcp-server`](https://github.com/haris-musa/excel-mcp-server) 2.5.8 locally
  (`~/.local/share/excel-mcp/venv`, registered in `~/.pi/agent/mcp.json` as stdio with
  `--allow-dir <repo root>`) — 46 tools incl. `create_pivot_table`, `add_slicer`, `set_table`.
- Added `scripts/make_pivot_workbook.py` (drives the server over stdio JSON-RPC) →
  `outputs/BinSight_Executive_Dashboard_Pivot.xlsx`: 2 Excel Tables, **3 native PivotTables**
  (`PT_Contam` City × Stream; `PT_Diversion` by City with calculated field `1 − Landfill kg/Total kg`;
  `PT_Trust` Trust grade × City) and **2 slicers** (City, Trust grade).
- Cached totals reconcile with `metrics.json`: diversion 74.2% (MEL 79.6% / SYD 66.8%), overall
  contamination 19.3%, recycling contamination 34.4%, trust grades 37/14/6/5, 31/31 buildings.
- Added `docs/EXCEL_GUIDE.md`; README outputs/limitations updated; portal Reporting downloads now
  include the pivot workbook.
- The pipeline-generated `BinSight_Executive_Dashboard.xlsx` is unchanged and remains Pivot-ready
  (openpyxl cannot author PivotTables; `run_all.py` would overwrite/slicer-drop it).

## 2026-12-22 — Standalone release · BinSight

**metrics sha256 `1e37f33f565e`** (batch 2) · **batch-1 baseline `b89f7dbfeb96`**

- Project published as **BinSight** — a standalone, QA-first multi-unit waste audit & portal
  prototype: public repo `binsight`, live portal <https://portal-psi-weld.vercel.app>.
- Removed the prototype banner/disclaimer text from the portal, PDF, workbooks and docs; the
  dataset is described neutrally as a generated demo dataset (seed `20261222`) in technical docs.
- Removed all external-context documents and references; rewrote README, SKILL, CHANGELOG and
  `docs/` in a standalone voice. Workbook sheet renamed to **Council Brief**.
- Cloud objects renamed: Fulcrum project → `BinSight`, form → *Apartment Waste Audit*;
  SurveyMonkey survey → *Resident Recycling & Barriers Survey — Melbourne & Sydney* (nickname
  "BinSight resident survey").
- Paths renamed to neutral names: the data directory → `data/apartment_waste_audit/`, the survey
  fixture → `sm_responses_demo.json`, the workbook → `outputs/BinSight_Executive_Dashboard.xlsx`.
- Fixed `run_all.py` so batch-1 mode restores the pre-correction parent export (with the planted
  `MEL_04` typo) before running; batch-1 recall is 44/44 again after the batch-2 correction.
- Public git history squashed to a single clean commit (no earlier context reachable).
- Numbers unchanged: 62 buildings · 46/46 caught · 49 exception rows · 0 FP (batch 2);
  batch 1: 60 buildings · 44/44 · 47 rows · 0 FP.
- UI polish: "Flags by rule" Rule column set `white-space: nowrap`; scatter legend moved above the plot
  area; header subtitle is now data-driven and reads **62 apartment buildings** on every tab.
- **Privacy:** a personal email was removed from a SKILL log line and from the `created_by` /
  `updated_by` columns of the two Fulcrum parent-export CSVs (now
  `demo-fixture@example.invalid`); no credentials in the repo (SurveyMonkey token stays in
  the macOS keychain).

---

## 2026-12-22 — Batch 2 · maintenance simulation

**Seed 20261223 · metrics sha256 `1e37f33f565e` · run:** `./.venv/bin/python scripts/run_all.py --batch2`

A second field batch and a new survey sync arrive on top of batch 1. The pipeline is re-run once;
nothing is hand-edited.

### Added
- **2 new buildings:** `MEL-031` (Prahran, Stonnington) and `SYD-031` (Marrickville, Inner West) →
  register 60 → **62** buildings.
- **4 new audit submissions:** MEL-031 and SYD-031 (new, audit date 2026-12-10) plus re-audits of
  `MEL-005` and `SYD-012` (2026-12-08). **14 new bin records** (raw 212 → 226, clean 209 → 223).
- **24 new survey responses** (ids `R0251`–`R0274`) → **274** responses; 261 now link to a building.
- **3 new planted defects** (batch = 2): `D045` R-01 missing photo (`SYD-031-REC`), `D046` R-03 typo
  `MEL_031` for `MEL-031`, `D047` R-06 blank `building_id` (`R0260`).
- `data/batch2/` — the new sync files (`batch2_building_audit.csv`, `batch2_bin_records.csv`,
  `batch2_responses.json`, `batch2_manifest.csv`, `README.md`).
- `scripts/build_batch2.py`, `scripts/run_all.py --batch2`, `outputs/batch1/` + `data/batch1_clean/`
  (the batch-1 snapshot, kept for the before/after comparison).

### Changed
- **1 defect resolved:** batch-1 typo `MEL_04` corrected to `MEL-004` (`D010`, status
  `resolved_b2`). Manifest gains a `status` column; the QA pipeline scores only active defects and
  reports `resolved_since_batch1`.
- `qa_pipeline.py` reads `data/.batch_state` (`1` or `2`) and, for batch 2, combines the batch-2
  files with the batch-1 fixtures and extends the reference register to 31 buildings per city.
- Workbooks and portal derive building counts, sheet titles and QA totals from `metrics.json`
  (no hard-coded 60s / 47s left in the output surfaces).

### Before → after

| Metric | Batch 1 (`b89f7dbfeb96`) | Batch 2 (`1e37f33f565e`) |
|---|---|---|
| Buildings | 60 (30 / 30) | **62** (31 / 31) |
| Bin records raw / clean | 212 / 209 | 226 / 223 |
| Survey responses raw / clean / linked | 250 / 250 / 238 | 274 / 274 / 261 |
| Planted active defects (audit / survey) | 44 (15 / 29) | **46** (16 / 30) |
| Caught (recall) | 44 / 44 | **46 / 46** (audit 16/16, survey 30/30) |
| Exception rows | 47 | **49** |
| False positives | 0 | 0 |
| Resolved since batch 1 | — | 1 (`D010`) |
| Landfill diversion rate | 74.3% | 74.2% |
| Overall contamination rate | 18.2% | 19.3% |
| Recycling contamination rate | 31.7% | 34.4% |
| Clarity ↔ recycling contamination | ρ −0.261, n 60, p 0.044 | ρ −0.249, n 62, p 0.047 |
| Quartile gap (low / high clarity) | 7.0× | 4.0× (53.3% vs 13.3%) |
| Trust grades A / B / C / D | 37 / 14 / 3 / 6 | 37 / 14 / 6 / 5 |
| Flags by rule | 5·4·2·6·1·12·13·4·0 | 6·4·2·6·1·13·13·4·0 |

Exception rows 47 → 49 = 46 active defects + 3 R-04 duplicate pairs (both copies flagged): 44 − 1
resolved + 3 new = 46, plus the 3 duplicate pair rows from batch 1.

### Fixes found while running the simulation (kept for the record)
1. `build_batch2.py` re-appended the four batch-2 parents to the parent export on every run → parent
   rows doubled and R-03 flagged `P-MEL-031` five times (exception rows 54, recall 0.96). Fix: reset
   the export copy from `data/batch1/parent_export_batch1.csv` each run and keep batch-2 parents only
   in `data/batch2/`.
2. The planted blank-ID survey response carried an invalid suburb → an unintended R-07 flag (1 false
   positive). Fix: give it a valid suburb so only R-06 fires.
3. `build_batch2.py` did not write `data/.batch_state = 2`, so the pipeline ran in batch-1 mode and
   reported 60 buildings. Fix: write the state file at the end of the batch script.
4. Batch-2 parent rows have no `fulcrum_id` column (they are not in the Fulcrum app yet) → `KeyError`
   in two places. Fix: fall back to `record_id`.
5. `Building Scorecard (60 Sites)` sheet title was hard-coded → now `Building Scorecard ({n} Sites)`.

### Reproduce

```bash
# batch 1 baseline (archived in outputs/batch1/)
./.venv/bin/python scripts/run_all.py
# batch 2 maintenance simulation (current outputs/)
./.venv/bin/python scripts/run_all.py --batch2
```

Fulcrum note: batch 1 is loaded in the app (60 parents, 212 children). Batch 2 is a local sync
fixture; to push it to Fulcrum, import `data/batch2/batch2_building_audit.csv` as Create New Records,
export the app, then map the children with the parent ids via `scripts/prepare_import.py` (same
procedure as in `data/ui_steps.md`). Optional for the simulation.

---

## 2026-12-22 — Batch 1 · initial build

**Seed 20261222 · metrics sha256 `b89f7dbfeb96`**

### Added
- **Fulcrum** (via MCP): project `BinSight`, form *Apartment Waste Audit*
  `96cc8c3d-6232-4670-88ce-16cda67c70de` — 9 parent fields + repeatable `bin_records` (7 fields).
  Records imported through the UI: **60 parents, 212 children** (verified via Query MCP:
  `SELECT COUNT(*)` → 60 and 212).
- **SurveyMonkey** (via API + UI): survey `424374311` *Resident Recycling & Barriers Survey —
  Melbourne & Sydney*, 10 questions (open text, choice, 5-point Likert matrix); 2 weblink collectors
  created in the UI — Melbourne `/r/92QTV5Q` (`441763801`), Sydney `/r/92W9KP5` (`441763805`).
  Free-tier: no skip logic (paid-plan feature), API quota 120/min · 500/day observed.
- **Fixtures** (`scripts/build_fixtures.py`): 60 buildings, 212 bin records, 250 survey responses,
  `data/defect_manifest.csv` with **44 planted defects** (15 audit + 29 survey).
- **QA pipeline** (`scripts/qa_pipeline.py`): rules R-01…R-11; scored against the manifest —
  **44/44 caught (audit 15/15, survey 29/29), 47 exception rows, 0 false positives**.
- **Outputs**: `outputs/QA_Exception_Log.xlsx`, `outputs/BinSight_Executive_Dashboard.xlsx`,
  `outputs/metrics.json`, `outputs/Council_Brief.pdf`; static 3-tab portal in `portal/`, deployed at
  <https://portal-psi-weld.vercel.app>.

### Notes
- openpyxl cannot author PivotTables — data sheets are Excel Tables (Pivot-ready); no PivotTable claimed.
- Dataset calibration: diversion 74.3% and Melbourne recycling contamination 43.3% are above the
  40–60% / 15–25% design ranges (recorded in `metrics.meta.calibration_note`).
- SurveyMonkey incident: a rename of the survey to "Melbourne" caused the title-keyed setup to
  create a duplicate survey `424374440`; deleted, title restored, collector (`441763803`/`441763801`)
  renamed from "Web Link 1" to Melbourne.
