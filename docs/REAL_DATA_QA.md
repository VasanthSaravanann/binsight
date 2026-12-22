# Real-data QA strand — City of Melbourne customer service requests (waste)

A second, **additive** QA strand on a real operational council dataset: the unplanted, real-world
mess this project's rules were designed for. It is deliberately kept **separate** from the labelled
fixture (`outputs/metrics.json`, the defect ledger and the 46/46 recall gate are untouched).

| | |
|---|---|
| Dataset | **Customer service requests, with resolution time** |
| Publisher | City of Melbourne Open Data — <https://data.melbourne.vic.gov.au/explore/dataset/customer-service-requests-with-resolution-time/> |
| Licence | **CC BY 4.0** — <https://creativecommons.org/licenses/by/4.0/legalcode> (attribution: City of Melbourne Open Data) |
| Retrieved | 2026-12-22 |
| Full extract | 46,479 rows (2014–2016), 7 columns: `request_status, date_received, date_completed, suburb, category, service_desc, days_to_complete` |
| Subset analysed | category **"Waste, Street Cleaning and Litter"** — **20,598 rows** (44% of the extract) |
| Raw file | `data/real_council/raw_full.csv` — **not committed** (QA outputs only); download from the dataset URL (CSV export) to reproduce |
| Outputs | `outputs/real_council_QA.xlsx` (`Summary`, `Exceptions`, `Rule Summary`, `Manual Verification`) · `scripts/qa_real_council.py` |

Re-run: `./.venv/bin/python scripts/qa_real_council.py` (expects `data/real_council/raw_full.csv`).

## Unplanted defects found — nobody planted these

| Rule | What it is | Severity | Rows | Example |
|---|---|---|---|---|
| **RD-01** | UTF-8 **BOM in the header** — a naive `csv.DictReader` without `utf-8-sig` raises `KeyError: 'request_status'` | Medium | 1 (file) | first bytes `EF BB BF` before `request_status` |
| **RD-02** | **Missing suburb** — 53.6% of waste requests cannot be located | Medium | **11,031** | idx 15194 (2015-09-11, Dumped Rubbish, blank suburb) |
| **RD-03** | **Status/date contradiction** — ticket is WIP/NEW/REASSIGNED, `date_completed` is blank, yet `days_to_complete` is populated (1–100+ days) | High | **228** | idx 7288 (WIP, 13 days), idx 5275 (WIP, 100 days), idx 15633 (NEW, 2 days) |
| **RD-04** | **Same-day repeat groups** — 2+ tickets share (date_received, suburb, service_desc, status) | Low (review flag) | **12,687 rows in 4,359 groups** | 2015-07-27, blank suburb, Syringe pick-up, CLOSED, group of 2 (idx 9413, 19536) |
| **RD-05** | **No unique ticket id column** — duplicates cannot be proven, merged or audited | Medium | 1 (schema) | columns list has no id/reference field |

Total exception rows in the workbook: **23,948** (excludes the file-level rows which are recorded in
`Summary`/`Rule Summary`).

### The trap that was not a defect (worth as much as the defects)
A naive check `days_to_complete != (date_completed − date_received).days` flags **1,932 rows**.
Inspecting them shows **all 1,932** are same-day completions with `days_to_complete = 1` — the
publisher counts a same-day completion as **1 day** (inclusive day count), not 0. That is a
definition, not an error: the rule must follow the publisher's convention before anyone calls those
rows wrong. Documented as a business-rule note, not an exception.

## Manual verification sample (30 records — see the workbook's `Manual Verification` sheet)

| Rule | Sampled | Verdict | Result |
|---|---|---|---|
| RD-02 missing suburb | 10 | confirmed | 10/10 blank on inspection; no location recoverable |
| RD-03 status/date contradiction | 8 | confirmed | 8/8 hold (WIP/NEW, blank date_completed, days populated) |
| RD-04 repeat groups | 12 rows from 5 groups | **unverifiable** | members share date/suburb/service/status but differ in `date_completed` / `days_to_complete` → look like separate tickets; cannot prove duplicate without a ticket id (RD-05) |

**Precision on verifiable rules: 18/18 confirmed (100%)** over the 30-record sample. RD-04 is kept
as a *review flag* (never counted as a confirmed error) — the honest treatment when the dataset
lacks an identifier.

## What the real data taught that the generated fixture could not

1. **Missingness dominates, not impossible values.** 54% of waste requests have no suburb; the
   biggest QA lever is a required location field at lodgement, not outlier detection.
2. **Business definitions beat naive validation.** The 1,932-row "mismatch" was an inclusive
   day-count convention. Check the publisher's definition before calling a number wrong.
3. **No primary key is the worst defect.** Without a ticket id, the 4,359 same-day repeat groups can
   never be merged or proven — the workbook marks them review-only instead of guessing.
4. **Encoding still bites.** A UTF-8 BOM in a council CSV breaks naive pipelines on row one.
5. **Real signal is uneven**: 43% of waste rows sit in same-day repeat groups, and 11% are
   "Missed Bin Collection" vs 5% "Damaged Bins" — the extract is dominated by a few high-volume
   service types, which changes how you'd stratify any audit.

## Scope and limits

- **Not fed into** `outputs/metrics.json`, the defect ledger, the recall gate or the sha stamps —
  those remain the labelled fixture. Real data has no ground truth, so recall (caught/planted) is
  not meaningful here; confidence comes from the manual verification sample instead.
- **Raw rows are not published** in the repo (QA outputs only). Attribution to City of Melbourne
  Open Data (CC BY 4.0) is given here and in `data/real_council/ATTRIBUTION.md`.
- Dataset vintage is **2014–2016**, City of Melbourne only; findings are about this extract, not
  current council performance.
- The 30-record sample is a hand-check of flagged rows (not a random audit of all 20,598 rows).
- The fix suggestions are data-quality recommendations for this dataset, not claims about the
  council's actual operations.
