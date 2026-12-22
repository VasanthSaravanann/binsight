---
name: binsight-waste-audit-prototype
description: >-
  BinSight — a QA-first multi-unit waste audit and portal prototype (Fulcrum + SurveyMonkey +
  Python/Excel + static 3-tab portal) for 62 apartment buildings in Melbourne and Sydney. Load this
  whenever a task touches BinSight, the waste-audit prototype, the QA defect ledger, the Fulcrum
  form, the SurveyMonkey survey, the workbooks, the portal, or its deployment.
---

# BinSight — complete project context

Last updated: 2026-12-22 · Phase: ship

## 1. Current state

BinSight is complete, published and guarded. End-to-end pipeline runs from generated fixtures through a
scored QA gate to Excel workbooks (incl. a native PivotTable+slicer workbook), a one-page PDF, a real-data
QA strand and a 3-tab static portal; CI verifies every push.

- **Repo (public):** https://github.com/VasanthSaravanann/binsight (branch `main`; evidence branch
  `drill/break-count`)
- **Live portal:** https://portal-psi-weld.vercel.app
- **Batch-2 state (current outputs):** 62 buildings (31/31) · 64 audit submissions · 223 clean bin rows ·
  274 responses (261 linked) · **46/46 caught** (16/16, 30/30) · **49 exception rows** · **0 FP** ·
  diversion 74.2% · contamination 19.3% · recycling 34.4% · linkage ρ −0.249 (n=62, p 0.047, 4.0×) ·
  grades A37/B14/C6/D5 · metrics sha256
  `1e37f33f565e072e862580956f8631af858bbb74f7ed6c85e0f30fbfbe737d4`.
- **Batch-1 archive (`outputs/batch1/`):** 60 buildings · 44/44 · 47 rows · sha `b89f7dbfeb96`.
- **Pivot workbook:** `outputs/BinSight_Executive_Dashboard_Pivot.xlsx` — 3 native PivotTables + 2 slicers
  built via excel-mcp-server 2.5.8 (`scripts/make_pivot_workbook.py`, `docs/EXCEL_GUIDE.md`), totals
  reconcile with metrics.
- **Real-data strand:** `outputs/real_council_QA.xlsx` + `docs/REAL_DATA_QA.md` — City of Melbourne
  customer service requests (waste subset 20,598 rows, CC BY 4.0): RD-01 BOM · RD-02 missing suburb
  11,031 · RD-03 228 open tickets with SLA days · RD-04 12,687 rows in 4,359 same-day repeat groups
  (review flags) · RD-05 no ticket id; manual verification 18/18 verifiable confirmed; trap (1,932
  same-day=1 days) documented not flagged. Kept out of metrics/sha/recall.
- **CI:** `.github/workflows/guardrail.yml` runs `run_all --batch2` → `verify_outputs.py --live` →
  banned-token check; drill branch shows red (51009184660) → revert → green (51009398847).
- **Docs:** runbook §8 access/incidents (collector-spam procedure written, **not executed**), Excel
  guide, real-data QA, stakeholders, open questions, resident summary, screenshots incl. ci_red/green.
- **Known limits:** dataset calibration above design ranges; N2 designed; collector drill not
  executed; real-data strand is one 2014–2016 council extract (not representative).

## 2. What this is

An independent, reproducible prototype of the data function for multi-unit (apartment) waste audits.
Problem: field-audit and resident-survey data arrives messy, and dashboards are only as good as the
QA behind them. BinSight takes a relational field app (Fulcrum) plus a multi-site survey
(SurveyMonkey), applies 11 QA rules, scores itself against a planted-defect ledger, and publishes
trustworthy rates through Excel, a PDF and a web portal.

Scope: 62 buildings in Melbourne (VIC 4-stream) and Sydney (NSW 3-stream); 274 survey responses;
one `metrics.json` as the single source of truth. Non-goals: not a production multi-user portal, no
real resident PII, no real audit records, no claim of PivotTables (openpyxl cannot author them).

## 3. How it works

Pipeline: `scripts/run_all.py [--batch2]` → `build_fixtures.py` (deterministic seed 20261222) →
optional `build_batch2.py` (seed 20261223) → `sm_link_collectors.py` → `qa_pipeline.py`
(R-01…R-11 + scoring + clean tables + `metrics.json`) → `make_workbooks.py` → `make_portal.py`
(portal + `Council_Brief.pdf` via Chrome headless). The metrics sha256 excludes `generated_at`, so
re-runs are hash-stable.

Invariants:
- One `metrics.json` feeds Excel, PDF and portal; the same `sha256[0:12]` is printed on every surface.
- The QA gate refuses to publish if recall < 100% or false positives > 2.
- Every planted defect is a row in `data/defect_manifest.csv` (source audit/survey, status active or
  resolved_b2); expected exception rows = active planted + 3 (three R-04 duplicate pairs flag both copies).
- Diversion rate = `1 − landfill_kg / total_kg` (mass, clean weights); contamination = contaminated
  bins / bins.
- Clean weights stay inside per-stream, per-size ranges (glass denser); only planted R-02 rows go outside.
- No hand-typed numbers on any output surface.
- Free-tier respect: SurveyMonkey API ≤ 40 calls/day budget (quota 500/day, 120/min, UTC reset),
  0.6 s spacing, hard stop at 400/day; no skip logic (paid feature).

## 4. Project log

### S-001 · 2026-12-22 · Scope captured — [STEP]
- Did: Defined the prototype: 60 apartment buildings across Melbourne & Sydney, Fulcrum relational audit form, SurveyMonkey resident survey, Python QA → Excel workbooks + `metrics.json` + 3-tab static portal.
- Result: Written scope with explicit non-goals and a single-source-of-truth design.
- Evidence: README; plan documents (removed in S-026 as external context).
- Effect: Work anchored.
- Next: verify tool capabilities before building.

### S-002 · 2026-12-22 · Fulcrum MCP write capability — [FAILURE]
- Did: Enumerated all 56 `mcp__fulcrum__*` tools; checked for record/media write tools; listed projects and forms.
- Result: Auth works, org empty. Records are **read-only** through MCP (`query_records`, `changesets_list`); no record create, no media upload. Forms/projects/choice lists/webhooks/reports CRUD exist.
- Evidence: tool inventory; `projects_list` → total_count 0; `form_summaries` → [].
- Effect: Records must enter via CSV import in the UI (or REST API token). Prevention: enumerate tool surface before planning around it.
- Next: build the form via MCP; seed via UI CSV import.

### S-003 · 2026-12-22 · SurveyMonkey API token had no scopes — [FAILURE]
- Did: Inspected `~/.pi/agent/bin/sm`; called `/v3/users/me`, `/v3/surveys`, `/v3/groups`.
- Result: HTTP 403 "scopes not granted" on all three; token valid but unscoped. `/v3/survey_categories` (public) worked.
- Evidence: 403 bodies; wrapper source.
- Effect: Re-consent/re-mint required. Prevention: "credential present" ≠ "permission granted"; probe one read call per service before planning.
- Next: replace the token.

### S-004 · 2026-12-22 · Local toolchain check — [STEP]
- Did: Probed Python, LibreOffice, CLIs, clock, git state.
- Result: python3 3.15.2; no openpyxl/pandas/xlsxwriter; `soffice`, `vercel`, `gh`, node 23 available; date 2026-12-22; not a git repo.
- Evidence: import error; `which soffice`.
- Effect: Install deps and note openpyxl cannot author PivotTables → "Pivot-ready" wording.
- Next: lock Excel approach.

### S-005 · 2026-12-22 · Created canonical project brain — [STEP]
- Did: Wrote this `SKILL.md`.
- Result: Project readable cold.
- Evidence: this file.
- Effect: Every step now logged.
- Next: resolve tool blockers.

### S-006 · 2026-12-22 · Re-checked SurveyMonkey scopes after user fix — [FAILURE]
- Did: Re-probed endpoints and checked keychain mtime/env/files for a newer token.
- Result: Still 403; keychain token unchanged; no newer token anywhere.
- Evidence: 403 bodies + keychain metadata.
- Effect: Scopes are fixed at token mint time. **Correction:** the reply claimed an S-006 entry existed but the file was not edited — fixed here.
- Next: re-mint token.

### S-007 · 2026-12-22 · Installed Python deps into the right venv — [STEP]
- Did: Created project-root `.venv` with python 3.15.2; installed openpyxl, pandas, xlsxwriter.
- Result: `import openpyxl, pandas, xlsxwriter` → 3.1.5, 3.1.2, 3.3.7.
- Evidence: command above.
- Effect: Dependency gap closed. (Deps had first been installed into an unrelated project's venv — corrected by creating this project's own venv.)
- Next: use `.venv/bin/python` for all pipeline code.

### S-008 · 2026-12-22 · New SurveyMonkey token rejected (401) — [FAILURE]
- Did: Stored supplied token in keychain; probed both US and EU bases.
- Result: 401 "authorization token provided was invalid" on both.
- Evidence: 401 bodies.
- Effect: Blocked pending a valid access token; most likely a truncated/wrong-field value.
- Next: refresh app token.

### S-009 · 2026-12-22 · Valid token + write-path probe — [VICTORY]
- Did: Stored refreshed token; probed `/v3/users/me`, `/v3/surveys`; created a throwaway survey, added open_ended / multiple_choice / matrix questions, attempted collector create + single_choice + skip_logic; deleted the probe survey.
- Result: 200 on `users/me`; account on the `basic` (free) plan; write scopes granted. `POST /v3/surveys` 201. `POST …/collectors` **403 id 1015 (plan required)**. Free caps: `num_free_responses: 10`, `create_question_limit: 10`, `collector_create_limit: 3`. `single_choice` schema rejected; matrix needs both `answers.rows` + `answers.choices`. Skip logic absent from API docs (paid-plan feature in UI). API quota confirmed: 120/min, 500/day, reset 00:00 UTC.
- Evidence: probe responses; survey list empty after cleanup; API docs + pricing page.
- Effect: Survey instrument buildable via API; collectors UI-only; responses local; branch resolved in analysis (R-10).
- Next: build form (S-014) + survey.

### S-010 · 2026-12-22 · Reviewed draft README — [STEP]
- Did: Cross-checked claims against verified state.
- Result: Found past-tense claims before artifacts existed, missing disclaimers, diagram contradiction, Quick Start using system python, overclaim on bulk schema.
- Effect: README revised later (and rewritten standalone in S-026).
- Evidence: `README.md`.

### S-011 · 2026-12-22 · Reviewed prototype plan — [STEP]
- Did: Re-read the plan vs verified state; checked Fulcrum help centre for repeatable-section join keys.
- Result: Confirmed Exporter uses `fulcrum_id`/`fulcrum_parent_id` (Downloader `_record_id`/`_parent_id`); plan's three tool assumptions were false as written.
- Effect: Led to plan v2 (free-tier constrained, with novelty) — plan files removed in S-026.
- Evidence: help.fulcrumapp.com article 93346.

### S-012 · 2026-12-22 · Plan v2 written within free tier + novelty — [STEP]
- Did: Confirmed quotas & plan tiers via docs/pricing; rewrote plan with 5 design highlights (N1–N5), defect ledger, 10-question survey spec, response spec, quota discipline, gates.
- Result: Single free-tier-feasible plan.
- Evidence: api.surveymonkey.com/v3/docs limits; pricing page (skip logic = paid plan).
- Effect: Build could start without paid features.

### S-013 · 2026-12-22 · Reconciled recall math — [FIX]
- Did: Fixed recall denominators: **44 planted (15 audit + 29 survey) → 47 exception rows** (3 R-04 pairs flagged twice); split recall per source and total; added scored-QA gate 44/44 & FP ≤ 2.
- Result: Coherent ledger across plan/README/workbooks.
- Evidence: `data/defect_manifest.csv`, `outputs/metrics.json` → `qa`.
- Effect: Scorecard can't be misread; survey defects count in the denominator.

### S-014 · 2026-12-22 · Fulcrum form created via MCP — [VICTORY]
- Did: `schema_field_types` → `schema_build_form` (9 parent fields + repeatable `bin_records` with 7 fields) → `forms_validate` (`valid:true`) → `projects_create` → `forms_create`.
- Result: project `BinSight` `b32a2d53-3b99-42f5-b0d5-a36919b8899e`; form *Apartment Waste Audit* `96cc8c3d-6232-4670-88ce-16cda67c70de`.
- Evidence: MCP outputs; form listed with record_count 0.
- Effect: Gate passed; records still to be imported via UI CSV (records read-only in MCP).
- Next: build CSVs.

### S-015 · 2026-12-22 · SurveyMonkey survey + 10 questions created via API — [VICTORY]
- Did: Wrote `scripts/sm_setup.py` (0.6 s spacing, UTC quota counter, hard stop 400, snapshot cache, idempotent); fixed two payload errors (choice `other` shape; matrix choices must not carry `visible`).
- Result: survey `424374311`, 10 questions (q1/q10 open_ended; q2,q3,q4,q5,q7,q8,q9 multiple_choice; q6 matrix 4×5); collectors 0 (UI step); 27 API calls that day.
- Evidence: `data/sm_snapshot.json`; quota counter.
- Effect: Instrument ready; no skip logic on free plan → R-10 handles branch.

### S-016 · 2026-12-22 · Fixtures + 44-row defect manifest — [VICTORY]
- Did: Wrote `scripts/build_fixtures.py` (seed 20261222) and ran it.
- Result: 60 parents (typos MEL_04, SYD_07), 212 bin rows (209 base incl. MEL-017 missing Glass + 3 duplicates), 250 responses, 44 manifest rows (15 audit + 29 survey), `fixtures_manifest.csv`, `data/README.md`. Ranges and counts asserted in script.
- Evidence: script output `OK: 60 parents | 212 children | 250 responses | 44 manifest rows`.
- Effect: Fixture + ground truth ready.

### S-017 · 2026-12-22 · Import helpers, UI steps, git baseline — [STEP]
- Did: `prepare_import.py` (parent export → child CSV with `fulcrum_parent_id` + zip + export_header), `sm_link_collectors.py`, `data/ui_steps.md`, `requirements.txt`, `.gitignore`; git init + first commit.
- Effect: Day 1 blocked only on browser steps.

### S-018 · 2026-12-22 · Built parent+child Fulcrum import zip from real parent export — [VICTORY]
- Did: User imported 60 parents and exported them; extended `prepare_import.py` with out-dir; built child file (212 rows, `fulcrum_parent_id` + 7 fields) and zip; wrote `data/export_header.txt`.
- Result: 60 parents, 212 children, 0 orphans; streams L62/R60/FOGO61/Glass29; defect counts verified.
- Evidence: zip listing + verification script.

### S-019 · 2026-12-22 · Gates closed: collectors linked, duplicate survey cleaned — [VICTORY]
- Did: User imported 60 parents + 212 children and created two UI collectors. An earlier `sm_setup.py` run created a duplicate survey because the survey had been renamed (title match failed) and a collector left as "Web Link 1"; deleted duplicate (200), restored title, renamed collector to Melbourne, refreshed snapshot, read collector URLs, ran `sm_link_collectors.py` → 250 responses linked.
- Result: Fulcrum Query MCP confirms 60 parents / 212 children; snapshot has 2 collectors with urls; quota counter 50.
- Effect: Day 1 complete. Prevention logged: match by survey id once known, not only title.

### S-020 · 2026-12-22 · QA pipeline: 44/44, 47 rows, 0 FP — [VICTORY]
- Did: Wrote `scripts/qa_pipeline.py` (R-01…R-11, scoring, clean tables, metrics). Fixed two issues: per-building recycling contamination is 0/1 (one Recycling bin) → quartile means + share-with-contamination (46.7% vs 6.7%, 7.0×, ρ −0.261, p 0.044, n 60); added stream_stats, collector urls, calibration_note.
- Result: planted 44 → caught 44 (15/15, 29/29), recall 1.0, rows 47, FP 0; diversion 74.3%, contamination 18.2%, recycling 31.7%; grades A37/B14/C3/D6; sha `8f024a14b8f1`.
- Evidence: `outputs/metrics.json`, `data/clean/*.csv`.
- Effect: QA gate passed; calibration deviation recorded (diversion & MEL recycling contamination above design targets; kept for Fulcrum consistency).

### S-021 · 2026-12-22 · Workbooks, 3-tab portal, brief, deployed, deterministic — [VICTORY]
- Did: `make_workbooks.py` (QA workbook 6 sheets; dashboard 8/9 sheets incl. printable brief + Excel Tables); `make_portal.py` (portal + downloads + Chrome-printed `Council_Brief.pdf`); `run_all.py`; fixed 2 portal bugs via screenshot (QA-flags KPI wrong field → 23; scatter legend missing Sydney label); screenshots to `docs/SCREENSHOTS/`; ran twice → identical sha; deployed to Vercel.
- Result: live URL 200, matching sha, xlsx download 200; both workbooks open/convert via soffice.
- Evidence: `outputs/*`, `portal/*`, git log.

### S-022 · 2026-12-22 · Batch-2 maintenance simulation passes — [VICTORY]
- Did: Archived batch-1 outputs; wrote `build_batch2.py` (2 new buildings, 2 re-audits, 14 bin rows, 24 responses, 3 defects, 1 resolved); added batch state (`data/.batch_state` 1|2; REF 31/city; manifest `status`); `run_all.py --batch2`. Fixed 5 issues found during simulation (duplicate parent export append → 5× R-03; unknown-suburb FP; missing state write; missing fulcrum_id fallback; hard-coded sheet title).
- Result: planted 46 (16/30) → caught 46/46, rows 49, FP 0, resolved 1; 62 buildings, 223 clean bin rows, 274 responses (261 linked); diversion 74.2%, contamination 19.3%, recycling 34.4%; linkage n 62, ρ −0.249, p 0.047, ratio 4.0×; grades A37/B14/C6/D5; sha `f7c9dba5d11f` (pre-rename).
- Evidence: `CHANGELOG.md`; `outputs/metrics.json`.

### S-023 · 2026-12-22 · Docs, runbook, README, redeploy — [VICTORY]
- Did: Wrote `CHANGELOG.md`, `docs/PORTAL_OPS_RUNBOOK.md`, `docs/STAKEHOLDERS.md`, `docs/OPEN_QUESTIONS.md`, `docs/RESIDENT_FEEDBACK_SUMMARY.md`, `data/batch2/README.md`; rewrote README with screenshots + headline table; redeployed.
- Result: all docs exist; live sha matched; claims checked.

### S-024 · 2026-12-22 · Renamed project to BinSight; redacted email; rebuilt outputs — [DECISION]
- Did: Renamed the project to **BinSight** across README, SKILL, docs, portal, scripts, outputs; workbook renamed `BinSight_Executive_Dashboard.xlsx`; scrubbed a personal email from a SKILL log line and from `created_by`/`updated_by` columns of the parent exports (now `demo-fixture@example.invalid`); re-ran `run_all.py --batch2`.
- Result: new sha `bbb5ea4f95c4` (only meta.project changed; numbers identical); no email in working tree.
- Evidence: `grep` checks; CHANGELOG.
- Effect: publication-ready under a distinct name; history rewrite (S-025) removed the email from all commits.

### S-025 · 2026-12-22 · Published as public GitHub `binsight` — [VICTORY]
- Did: `git filter-branch` (tree-filter + env-filter) scrubbed the email from every commit and attributed commits to the GitHub identity; deleted `refs/original`, expired reflog, gc; verified 0 email hits in all reachable history; created public repo `VasanthSaravanann/binsight` and pushed `main`; README gained the repo link.
- Result: repo PUBLIC (92 paths), live portal serving the renamed payload.
- Evidence: `gh repo view`; remote README fetch; `git log --all -p | grep -c` → 0.

### S-026 · 2026-12-22 · Standalone scrub: removed disclaimers and all external references — [DECISION]
- Did: Removed the prototype banner text from portal, PDF, workbooks and docs; deleted leftover working notes that were not part of the shipped project; rewrote README, SKILL, CHANGELOG and the four `docs/` files in a standalone BinSight voice; renamed the workbook sheet to **Council Brief**; renamed the Fulcrum project/form (now `BinSight` / *Apartment Waste Audit*) and the SurveyMonkey survey title (now *Resident Recycling & Barriers Survey — Melbourne & Sydney*, nickname "BinSight resident survey") via MCP/API; renamed the data directory and survey fixture to neutral names; standardised the wording on "demo dataset"; fixed `run_all.py` to restore the pre-correction batch-1 export in batch-1 mode so both baselines pass after the batch-2 correction.
- Result: batch-1 rebuild passes (44/44, 47 rows, sha `b89f7dbfeb96`); batch-2 rebuild passes (46/46, 49 rows, sha `1e37f33f565e`); no external-project names or disclaimers remain in any tracked file; cloud objects renamed.
- Evidence: `git grep` for retired naming and banner strings → 0 outside history; two `run_all` runs green.
- Effect: standalone project. Public git history will be squashed to a single clean commit (no old external-context commits reachable).
- Next: commit, redeploy, force-push squashed `main`, verify.

### S-027 · 2026-12-22 · Block E removed; Block C built via excel-mcp-server — [VICTORY]
- Did: Removed the research-basis block from the plans; installed `excel-mcp-server` 2.5.8 in `~/.local/share/excel-mcp/venv`, registered it in `~/.pi/agent/mcp.json` (stdio, `--allow-dir <repo root>`, 46 tools incl. `create_pivot_table`, `add_slicer`); wrote `scripts/make_pivot_workbook.py` (stdio JSON-RPC) → `outputs/BinSight_Executive_Dashboard_Pivot.xlsx` (2 Excel Tables, 3 PivotTables `PT_Contam`/`PT_Diversion` with calculated field/`PT_Trust`, 2 slicers City & Trust grade); wrote `docs/EXCEL_GUIDE.md`; added portal download link.
- Result: OOXML parts verified (3 pivotTables, 3 caches, 2 slicers); cached totals reconcile with metrics (diversion 74.2% MEL 79.6%/SYD 66.8%, contam 19.3%, recycling 34.4%, grades 37/14/6/5); LibreOffice opens it; sha unchanged.
- Evidence: `outputs/BinSight_Executive_Dashboard_Pivot.xlsx`, workbook reads via MCP, `docs/EXCEL_GUIDE.md`.

### S-028 · 2026-12-22 · Block A real-data QA strand — [VICTORY]
- Did: Found City of Melbourne Open Data "Customer service requests, with resolution time" (46,479 rows, CC BY 4.0) via ODS API; downloaded to `data/real_council/raw_full.csv` (kept local, excluded); analysed category "Waste, Street Cleaning and Litter" (20,598 rows); wrote `scripts/qa_real_council.py` → `outputs/real_council_QA.xlsx` (Summary, Exceptions 23,948, Rule Summary, Manual Verification 30) + `docs/REAL_DATA_QA.md` + `ATTRIBUTION.md`.
- Result: real unplanted defects RD-01 BOM header; RD-02 blank suburb 11,031 (53.6%); RD-03 228 open tickets with days_to_complete & blank date_completed; RD-04 12,687 rows in 4,359 same-day repeat groups (review only, unverifiable); RD-05 no ticket id. Trap: naive days diff flags 1,932 — all same-day=1 inclusive convention (documented not flagged). Sample: 18/18 verifiable confirmed.
- Evidence: script run output, workbook, doc.

### S-029 · 2026-12-22 · Block B CI guardrail + red→green rollback drill — [VICTORY]
- Did: Wrote `scripts/verify_outputs.py`; patched `make_portal.py` Chrome detection cross-platform; added `.github/workflows/guardrail.yml`; first run failed on banned-token step because the grep matched its own workflow file (self-match) → excluded file → green `51008950421`. Rollback drill on branch `drill/break-count`: injected counts.buildings 61 → run `51009184660` failed `✗ counts.buildings = 61 expected 62` → revert commit → run `51009398847` green; screenshots `docs/SCREENSHOTS/ci_red.png` / `ci_green.png`.
- Result: guardrail catches a real regression; branch kept for evidence.
- Evidence: GitHub Actions runs, screenshots, CHANGELOG.

### S-030 · 2026-12-22 · Block D access/incidents runbook — [STEP]
- Did: Appended runbook §8: access role model, token rotation/leak steps, collector-spam procedure, deploy rollback. Drill: procedure only (not executed — needs UI clicks; free plan blocks API collector create).
- Evidence: `docs/PORTAL_OPS_RUNBOOK.md` §8, CHANGELOG.

### S-031 · 2026-12-22 · Block G ship/verify — [VICTORY]
- Did: run_all --batch2 gates pass (46/46, 49 rows, 0 FP, sha 1e37f33f565e); verify_outputs --live passes (metrics schema, single-source-of-truth, 8 downloads, 3 pivots + 2 slicers, real-data workbook, live sha + links); pushed main (single clean commit), Action green; redeployed portal; banned-token grep 0 (excluding workflow self-pattern).
- Evidence: `verify_outputs.py --live` output; Actions run; live metrics sha.

## 5. Failures and corrections

1. **Fulcrum record seeding via MCP (S-002).** Root cause: MCP is form-builder + read-only query. Fix: UI CSV import with parent `fulcrum_id` / child `fulcrum_parent_id` zip. Prevention: enumerate tool surface first.
2. **SurveyMonkey credential present but unscoped (S-003).** Fix: re-mint token with write scopes; replaced once more after a 401 (S-008). Prevention: probe `/v3/users/me` right after storing.
3. **Python deps installed into the wrong project's venv (S-007).** Fix: project-local `.venv`. Prevention: one venv per project.
4. **Claimed a log entry that wasn't written (S-006).** Prevention: write the file before saying it's written.
5. **Excel "PivotTable-driven" (S-004).** openpyxl can't author PivotTables → Excel Tables + summary sheets; wording says Pivot-ready. Prevention: verify library capability before promising an artifact.
6. **Fulcrum/SM plan limits (S-009).** Free SM plan: 10 questions, 10 visible responses, 3 collectors; API collector create 403; skip logic paid-plan only; `single_choice` schema rejected. Fix: UI collectors, local responses, analysis-side branch (R-10), multiple_choice/matrix. Prevention: probe account `features` first.
7. **Duplicate survey created by title-keyed idempotency (S-019).** A rename broke the match; deleted duplicate, restored title. Prevention: match by stored survey id.
8. **Recall denominator inconsistency (S-013).** 15 audit vs 44 total vs 47 rows. Fix: per-source + total recall, expected rows = planted + 3.
9. **Degenerate per-building contamination quartiles (S-020).** One Recycling bin per building → 0/1 rates → medians 0. Fix: quartile means + share-with-contamination.
10. **Batch-2 simulation bugs (S-022).** Duplicate export append (5× R-03), unknown-suburb FP, missing state write, missing `fulcrum_id`, hard-coded sheet title — all fixed and recorded in CHANGELOG.
11. **Batch-1 archive export overwritten with the corrected version (S-026).** Batch-1 rebuild missed the planted `MEL_04` typo (recall 43/44). Fix: restored the archive export from git and made `run_all.py` copy the archived export into the live path in batch-1 mode. Prevention: archive inputs are read-only; never overwrite them during a simulation.

## 6. Victories and evidence

1. QA gate is enforced in code: 44/44 (batch 1) and 46/46 (batch 2), 0 false positives; re-runs reproduce the same sha256 (`b89f7dbfeb96`, `1e37f33f565e`).
2. Deterministic fixtures + manifest: every planted defect maps to an exception row; every clean weight stays inside its range (asserted).
3. Two workbooks, a 1-page PDF and a 3-tab portal all read one `metrics.json` and print the same hash.
4. Live public repo + live portal; history scrubbed of personal data.
5. Free-tier discipline held: no paid features used; API usage counted and capped.

## 7. Decisions and open questions

Settled:
- D-001 (2026-12-22): dataset is described as a **generated/demo dataset** in technical docs; project presented standalone under the name BinSight.
- D-002 (2026-12-22): defect injection stays — it is the QA story; fixtures documented in `data/defect_manifest.csv`.
- D-003 (2026-12-22): build inside the SurveyMonkey free tier: UI collectors, local responses, branch resolved in analysis (R-10).
- D-004 (2026-12-22): SurveyMonkey API use ≤ 40 calls/day, 0.6 s spacing, UTC-day counter, hard stop 400, snapshot cache.
- D-005 (2026-12-22): Shell/tooling stays out of `docs/`; runbook written for non-technical operators.
- D-006 (2026-12-22): Project renamed **BinSight**; no external-project names or disclaimers in any tracked file; workbook sheet "Council Brief".

Open:
- Q-001 Fulcrum seeding route for real deployments (REST API token vs CSV import) — currently CSV zip; API route untested.
- Q-002 Fixture calibration: diversion 74.2% and Melbourne recycling 43.8% are above the 40–60% / 15–25% design range; recalibration would need a regeneration + re-import of children.
- Q-003 PivotTable template (LibreOffice template + headless refresh) — stretch item, untested; not claimed.
- Q-004 SurveyMonkey real collection: free plan caps responses at 10/survey; a paid plan would unlock skip logic and exports.
- Q-005 Batch-2 records are local-only (not imported into Fulcrum); the import procedure is documented in `data/batch2/README.md`.

## 8. Next actions

1. Commit S-026 + rebuilt outputs; redeploy the portal; squash `main` to one clean commit and force-push; verify remote.
2. Confirm `run_all.py` and `run_all.py --batch2` both pass after a fresh clone (`pip install -r requirements.txt`).
3. Optional: import batch-2 records into Fulcrum (import `data/batch2/batch2_building_audit.csv` as new records → export → map children with parent ids).
4. Optional: recalibrate the generator (Q-002) and regenerate both baselines + archive.
5. Optional: add a `docs/DECISIONS.md` extract if the repo grows.

## 9. Kill criteria

- If a change breaks reproducible hashes or drops recall below 100%, stop and revert — the QA gate is the point of the project.
- If the work drifts into claiming paid features (skip logic, PivotTables, API collectors) that the build does not use, rewrite the claim.
- If the dataset no longer passes the range assertions, do not publish until fixed.

## 10. File map and verification

- `README.md` — public overview, headline table, screenshots, quick start, limitations.
- `SKILL.md` — this file. `CHANGELOG.md` — batch 1 / batch 2 history + before/after.
- `docs/PORTAL_OPS_RUNBOOK.md`, `docs/STAKEHOLDERS.md`, `docs/OPEN_QUESTIONS.md`,
  `docs/RESIDENT_FEEDBACK_SUMMARY.md`, `docs/SCREENSHOTS/*.png`.
- `scripts/` — `build_fixtures.py`, `build_batch2.py`, `sm_setup.py`, `sm_link_collectors.py`,
  `qa_pipeline.py`, `make_workbooks.py`, `make_portal.py`, `prepare_import.py`, `run_all.py`.
- `data/` — fixtures, `defect_manifest.csv`, `sm_responses_demo.json`, `sm_snapshot.json`,
  `clean/`, `batch1/`, `batch1_clean/`, `batch2/`, `apartment_waste_audit/`, `README.md`, `ui_steps.md`.
- `outputs/` — `metrics.json`, `QA_Exception_Log.xlsx`, `BinSight_Executive_Dashboard.xlsx`,
  `Council_Brief.pdf`, `council_brief.html`, `batch1/`.
- `portal/` — `index.html`, `app.js`, `styles.css`, `data/metrics.json`, `downloads/`.
- Verification:
  - `./.venv/bin/python scripts/run_all.py` → gates pass, sha `b89f7dbfeb96` (batch 1).
  - `./.venv/bin/python scripts/run_all.py --batch2` → gates pass, sha `1e37f33f565e` (batch 2).
  - `./.venv/bin/python -c "import json;m=json.load(open('outputs/metrics.json'));print(m['qa'])"`.
  - `curl -s https://portal-psi-weld.vercel.app/data/metrics.json | grep -o '"sha256": "[a-f0-9]*'`.
  - `soffice --headless --convert-to pdf --outdir /tmp outputs/BinSight_Executive_Dashboard.xlsx` (open check).

## 11. Risks and unverified claims

- **Calibration deviation (recorded):** diversion 74.2% / 79.6% MEL / 66.8% SYD; MEL recycling
  contamination 43.8% vs design targets 40–60% / 15–25%. Not fixed (would require re-import).
- **N2 is designed into the data:** clarity sentiment and contamination share a latent building
  variable; it demonstrates the analysis, not an empirical finding.
- **Fulcrum trial expiry & record cap:** unverified; 60 parents + 212 children fit. Batch-2 records
  not in the cloud app.
- **SurveyMonkey free-tier behaviour:** 10-question cap (survey uses exactly 10); 10 visible
  responses; collector count 2 (UI allowed); API quota measured, not contractually verified.
- **`soffice` PivotTable refresh:** untested, stretch only.
- **Model/analysis choices:** trust-grade point bands (High 3 / Medium 2 / Low 1; A≤0, B≤2, C≤4,
  D≥5) are a design choice, not validated; diversion excludes contaminated kg (mass basis).
