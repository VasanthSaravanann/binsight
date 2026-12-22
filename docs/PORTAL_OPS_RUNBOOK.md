# BinSight Operations Runbook

**For the project team and account managers.** You do not need to write code to use this.
Time to read: ~6 minutes.

---

## 1. What BinSight is

A one-page website with three tabs and one data file behind it:

| Tab | What it answers |
|---|---|
| **Data & QA** | Did the data pass QA? How many records were flagged, why, and how good is the QA itself? |
| **Survey** | Who responded, through which collector, what are the top resident barriers, how clear is the signage? |
| **Reporting** | Headline diversion and contamination rates, Melbourne vs Sydney, building league table, trust grades. |

Everything on screen is read from one file: `outputs/metrics.json` (a copy sits in
`portal/data/metrics.json`). The Excel workbooks and the one-page PDF are generated from the same
file, so numbers can never drift between the workbook, the PDF and the website.
The short code in the top-right corner (`sha …`) is the fingerprint of that file — if two surfaces
show the same `sha` and date, they are the same snapshot.

- **Live URL:** <https://portal-psi-weld.vercel.app>
- **What is in the repo:** `outputs/` (workbooks, metrics, PDF), `portal/` (the website), `data/`
  (inputs and clean tables), `docs/` (this runbook and guides), `scripts/` (the pipeline).

---

## 2. The one command

From the project folder:

```bash
cd ~/Desktop/binsight           # or the local clone folder
./.venv/bin/python scripts/run_all.py
```

This rebuilds, in order: the fixture files → the QA pipeline → `metrics.json` → both Excel workbooks
→ the portal and the 1-page Council Brief → the copy of the workbooks that the website serves. It
prints a summary and stops with an error if the QA gate fails.

To reproduce the **maintenance simulation** state (the current outputs, 62 buildings):

```bash
./.venv/bin/python scripts/run_all.py --batch2
```

The two runs produce two fixed fingerprints (batch 1: `b89f7dbfeb96`; batch 2: `1e37f33f565e`).
The same input always gives the same fingerprint — that is how you know a refresh worked.

Then publish the website (only if the summary says **"gates passed"**):

```bash
vercel deploy portal --prod --yes
```

---

## 3. Monthly refresh (the routine)

Use this when a new field sync and survey export arrive.

1. **Get the audit export from Fulcrum.** Open the app *Apartment Waste Audit* → Export → CSV. Save
   the parent file and the repeatable `bin_records` file into `data/`.
2. **Get the survey export from SurveyMonkey.** Survey → *Resident Recycling & Barriers Survey —
   Melbourne & Sydney* → Responses → Export. Save as JSON into `data/` (the pipeline expects the
   documented `responses/bulk` shape).
3. **Put the new files in `data/`** and, if it is a whole new batch, add them the way
   `data/batch2/` is organised (see §4).
4. **Run the one command** (§2). Read the last lines:
   ```
   QA          : caught 46/46 (audit 16/16, survey 30/30) | rows 49 | FP 0 | precision 1.0
   headline    : diversion 74.2% | contamination 19.3% | recycling contamination 34.4%
   run_all: gates passed
   ```
5. **Check the QA gate before anything else** — see §5.
6. **Deploy** (`vercel deploy portal --prod --yes`) and open the live URL. Check the top-right stamp
   shows today's date and the new `sha`.
7. **Log the change** in `CHANGELOG.md`: date, what arrived, before → after counts, the new `sha`.

> This is a local pipeline: the "monthly refresh" reads files on your computer; it is not a scheduled
> sync. In production the same pipeline would run on a schedule against the Fulcrum and SurveyMonkey
> exports.

---

## 4. Onboarding a new building (e.g. building #63)

The pipeline knows the register of buildings and the expected streams for each state:

- **Melbourne (VIC)** — 4 streams: Landfill, Recycling, FOGO, Glass
- **Sydney (NSW)** — 3 streams: Landfill, Recycling, FOGO

To add **MEL-032** (or any new site):

1. Add a parent row to the parent CSV:
   `building_id` (`MEL-032`), `audit_date`, `city` (Melbourne), `suburb`, `council`, `gps_coords`,
   `auditor_name`, `notes`.
2. Add one row per expected stream to the child CSV: `row_id` (e.g. `MEL-032-LAN`), `building_id`,
   `audit_date`, `stream`, `bin_size_L`, `fullness_pct`, `weight_kg`, `contamination_flag`,
   `contamination_category`, `photo_url`.
3. If the suburb is new, add it to the suburb list in `scripts/build_fixtures.py` (`SUBURBS`) —
   otherwise the survey's suburb will be flagged as `R-07`.
4. Raise the building count in `scripts/qa_pipeline.py` (`N_BLD`, currently 31) by one, or add the
   new building through a new batch file (the `data/batch2/` pattern).
5. Run `run_all.py` and confirm: the new building appears in **Building Scorecard** on the Reporting
   tab; no new `R-03` (unmapped building) or `R-05` (missing stream) flags; the QA headline still
   shows the planned recall.
6. Deploy and note the new `sha` in `CHANGELOG.md`.

**What "done" looks like:** the new building has its 3 or 4 stream rows, its trust grade appears, and
the QA Scorecard still shows **no missed planted defects**.

---

## 5. Interpreting the QA flags

The QA tab lists one row per flagged record. Each row has a **rule**, a **severity**, what failed,
a **recommended fix**, and whether it can be auto-fixed.

| Rule | Severity | Plain meaning | What you do |
|---|---|---|---|
| **R-01** | High | Contamination was flagged but there is no photo | Ask the auditor to re-capture the photo; do not publish a photo-dependent claim |
| **R-02** | High | Weight is impossible (≤ 0, or 999 kg) | Re-weigh or correct the entry; leave the weight out of totals until fixed |
| **R-03** | High | `building_id` does not match the building list (e.g. `MEL_04`) | Normalise to `MEL-004`; confirm with the field team; the join uses `fulcrum_id` |
| **R-04** | Medium | Same building + date + stream submitted twice | Keep the latest copy and void the other |
| **R-05** | Medium | A building is missing an expected stream for its state | Request the missing stream record or confirm the stream is not serviced |
| **R-06** | Medium | Survey response has a blank or unknown `building_id` | Cannot be linked to a building — report the count, do not guess |
| **R-07** | Low | Suburb spelling not in the reference list | Auto-correct to the nearest reference suburb and log it |
| **R-10** | Low | Survey: "no FOGO bin" but then answered the FOGO usage question | Excluded from FOGO usage metrics — the survey branch is resolved here, not by skip logic |
| **R-11** | Medium | Duplicate survey response | De-duplicate and log it |

**The QA Scorecard is the line you rely on.** It compares the exception log with the planted-defect
ledger (`data/defect_manifest.csv`, the ground truth of the generated dataset):

- **Recall 100%** = every planted problem was caught. If it drops below 100% the gate fails and the
  pipeline stops — do not publish, look at the **Missed** row in the QA Scorecard first.
- **False positives 0** = nothing flagged that was not a real planted problem (target ≤ 2).
- **49 exception rows = 46 active planted defects + 3 duplicate pairs**, where both copies of a
  duplicate are flagged. This is expected, not an error.
- **Resolved since batch 1: 1** = the `MEL_04` typo was corrected; it stays in the manifest with
  status `resolved_b2` so history is kept.

---

## 6. Publishing the monthly report

1. Run the one command (§2) and confirm `gates passed`.
2. Deploy (`vercel deploy portal --prod --yes`).
3. Download the current files from **Data & QA → downloads**:
   - `QA_Exception_Log.xlsx` — send to the project team for review before trusting any audit data
   - `BinSight_Executive_Dashboard.xlsx` — for account managers and the project team
   - `Council_Brief.pdf` — the one-page brief for councils and external stakeholders
4. For a council pack: attach `Council_Brief.pdf`, name the `sha` and date from its footer, and add
   the Resident Feedback Summary (`docs/RESIDENT_FEEDBACK_SUMMARY.md`) for the resident-facing page.
5. Record the release in `CHANGELOG.md`.

**Three rules that must not be broken:**
- Never type a number by hand into a workbook, slide or email — take it from the generated file.
- Never publish without the data-sharing approval for the dataset in use.
- Never describe something as "done through the API" if it was done in the UI (or vice versa).
  This build: survey + questions via API; collectors, CSV imports and skip logic decisions in the UI.

---

## 7. When something goes wrong

| Symptom | Likely cause | Do this |
|---|---|---|
| `run_all` stops with "AssertionError" | QA gate failed (recall below 100% or false positives > 2) | Open `QA Scorecard`; check the **Missed** defects; confirm the manifest matches the batch |
| `No collectors in data/sm_snapshot.json` | SurveyMonkey collector not created or snapshot not refreshed | Create the web link collector in the SurveyMonkey UI, then run `scripts/sm_setup.py` (read-only) |
| SurveyMonkey returns 429 / quota | API budget (120 requests/minute, 500 requests/day, resets 00:00 UTC) | Stop calling; the client already spaces calls 0.6 s and hard-stops at 400/day; wait for the reset |
| Website shows an old `sha` | Deploy skipped or pipeline not re-run | Re-run `run_all.py`, then deploy; check the stamp |
| Building appears with grade D and flags | Data issue on that building (missing photo/stream/typo) | Fix the field record, re-import, re-run — the grade updates |
| New suburb flagged R-07 on every response | Suburb missing from the reference list | Add it to `SUBURBS` in `scripts/build_fixtures.py`, re-run |

**Monthly checklist (tick before publishing)**
- [ ] `run_all.py` prints `gates passed`
- [ ] QA headline shows recall 100%, false positives ≤ 2
- [ ] Live portal stamp shows today's date + the new `sha`
- [ ] Workbooks and PDF open; the same `sha` is on the workbook cover and the PDF footer
- [ ] `CHANGELOG.md` has an entry for this release
- [ ] Nothing published makes a claim the data does not support

---

## 8. Access, secrets and incidents

### 8.1 Access model (roles × system)

| System | Owner (full control) | Editor (data / content) | Viewer (read-only) |
|---|---|---|---|
| Fulcrum (form + records) | project lead | field auditor (entry), data specialist (form/imports) | research team (read/export) |
| SurveyMonkey (survey + collectors) | data specialist | survey author | research team (responses read) |
| GitHub (`binsight`) | data specialist | contributor via PR | public viewer (repo is public) |
| Vercel (portal) | data specialist | deployer | public viewer (live site) |

Current holder: the data specialist across all four systems — the table is the target model for a
team handover (give editors the minimum they need; never share the owner seat).

### 8.2 Secrets and rotation

- **SurveyMonkey token** lives in the macOS keychain (service `SurveyMonkey API`, account
  `surveymonkey`); the wrapper `~/.pi/agent/bin/sm` reads it. It is never written to the repo, docs or
  chat, and no CI secret is required (the pipeline reads the committed snapshot, never calls the API).
- **Rotation:** SurveyMonkey → your app → regenerate access token → store it with
  `security add-generic-password -U -s 'SurveyMonkey API' -a 'surveymonkey' -w '<new>'` →
  `scripts/sm_setup.py` (read-only checks) → confirm `/v3/users/me` 200.
- **If leaked:** revoke/regenerate in SurveyMonkey → replace in the keychain → `git grep -n 'token'`
  to confirm nothing committed → re-run the read check.
- **Fulcrum** uses MCP OAuth (no static key in the repo). **GitHub** uses `gh` keyring; **Vercel**
  uses CLI login.

### 8.3 Collector-spam incident — procedure (written 2026-12-22; **not executed** — needs UI clicks)

Symptom: a web-link collector is spammed/leaked and responses are no longer meaningful.

1. SurveyMonkey → survey → Collectors → select the affected collector → **Close collector**.
2. Create a new **Web link** collector with the same city name. (Free plan blocks API creation:
   `POST /v3/surveys/{id}/collectors` returns 403 — this step is UI-only.)
3. Refresh the snapshot: `./.venv/bin/python scripts/sm_setup.py` (5–8 API calls; UTC quota counter
   in `data/.sm_quota.json`; hard stop 400/day).
4. Re-link the synthetic responses to the new collector ids:
   `./.venv/bin/python scripts/sm_link_collectors.py`.
5. Rebuild: `./.venv/bin/python scripts/run_all.py --batch2` (the collector ids are part of
   `metrics.meta.sources.collectors`, so the sha changes; update the sha references in docs).
6. Deploy: `vercel deploy portal --prod --yes`; confirm with
   `./.venv/bin/python scripts/verify_outputs.py --live`.
7. Log in `CHANGELOG.md`: date, old collector id (keep for rollback), new id, new sha.

**Rollback:** re-open the old collector in the SurveyMonkey UI and point the snapshot back at its id
(`sm_link_collectors.py` then `run_all.py --batch2`).

### 8.4 Deploy rollback

Bad deploy live → Vercel → project **portal** → Deployments → previous production deployment →
**Promote to Production** (or `vercel rollback`) → `scripts/verify_outputs.py --live` → log in
`CHANGELOG.md`.
