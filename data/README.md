# data/ — BinSight dataset (seed 20261222)

BinSight runs on a generated dataset so every number is reproducible. Suburb and council names are
illustrative context. `scripts/build_fixtures.py` (batch 1) and `scripts/build_batch2.py` (batch 2)
regenerate everything deterministically.

| File | What it is |
|---|---|
| `fulcrum_building_audit.csv` | 60 parent rows (`MEL-001`…`MEL-030`, `SYD-001`…`SYD-030`), 8 form fields + `record_id` |
| `fulcrum_bin_records.csv` | 212 child rows = 209 base (30 VIC × 4 + 30 NSW × 3 − 1 missing `Glass` stream) + 3 duplicates |
| `apartment_waste_audit/` | Fulcrum parent export (`apartment_waste_audit.csv`, 60 rows with `fulcrum_id`), child import CSV and the import zip |
| `sm_responses_demo.json` | 250 responses (125 MEL / 125 SYD), **modelled** on `GET /v3/surveys/{id}/responses/bulk`; not verified against a live response (the free plan holds none) |
| `sm_snapshot.json` | SurveyMonkey survey `424374311` (10 questions), question + choice + matrix row ids, collectors, quota counter |
| `defect_manifest.csv` | Planted defects — the ground truth for the QA Scorecard. Batch 1: 44 (15 audit + 29 survey); after `run_all.py --batch2`: 47 rows incl. `status` (46 active + 1 `resolved_b2`) |
| `fixtures_manifest.csv` | seed, counts, clean weight ranges per stream × bin size |
| `export_header.txt` | exact Fulcrum export header — parent `fulcrum_id`, child `fulcrum_parent_id` |
| `.sm_quota.json` | UTC-day API call counter for the 500/day quota (hard stop at 400) |
| `clean/` | pipeline outputs: cleaned bin records, survey, building scores, exceptions |
| `batch1/`, `batch1_clean/` | archived batch-1 snapshot (manifest, parent export, metrics, workbooks) |
| `batch2/` | the maintenance-simulation batch (see `batch2/README.md`) |
| `ui_steps.md` | the two browser steps (Fulcrum CSV import, SurveyMonkey collectors) |

**Batch note.** After `scripts/run_all.py --batch2`, the batch-2 sync adds 2 buildings, 14 bin
records, 24 responses and 3 defects (and resolves 1) — see `batch2/README.md`. The QA pipeline
combines the batch-2 files with the batch-1 files when `data/.batch_state` is `2`.

## Defect manifest schema

`defect_id, batch, source, record_id, rule_id, field, planted_value, expected_flag, note, status`

| source | rules | batch-1 planted | expected exception rows |
|---|---|---|---|
| audit | R-01 ×5 · R-02 ×4 · R-03 ×2 · R-04 ×3 · R-05 ×1 | **15** | 18 (R-04 flags both copies of 3 duplicates) |
| survey | R-06 ×12 · R-07 ×13 · R-10 ×4 | **29** | 29 |
| **total** | | **44** | **47** |

Batch 2 adds 3 defects (R-01, R-03, R-06) and resolves D010 (`MEL_04` → `MEL-004`): active 46,
expected exception rows 49. R-11 (duplicate survey response) is a guard rule with no planted rows.

### Audit defects (9 of 60 buildings = 15%)
- **R-01** missing photo, `contamination_flag=Yes`: `MEL-003-REC`, `MEL-011-REC`, `SYD-005-REC`, `SYD-007-REC`, `MEL-017-REC`
- **R-02** outlier 999 kg: `MEL-008-REC`, `MEL-021-FOG`; negative: `MEL-004-LAN` (−12.5), `MEL-025-REC` (−3.0)
- **R-03** parent `building_id` typos: `P-MEL-004` → `MEL_04`, `P-SYD-007` → `SYD_07`
- **R-04** duplicate submission (extra copy): `MEL-003-FOG`, `MEL-008-LAN`, `SYD-005-LAN`
- **R-05** missing stream: `MEL-017` has no `Glass` row

### Survey defects (29 rows)
- **R-06** blank `building_id` — 12 responses (Q1 unanswered)
- **R-07** suburb not in reference list — 13 responses (`custom_variables.suburb` misspelled; collectors
  pass suburb as a URL custom variable, so it belongs to the response metadata, not to a question)
- **R-10** conditional path inconsistent — 4 responses: Q3 = "No" but Q4 (FOGO usage) answered.
  This is the free-tier workaround for skip logic: the branch is resolved in the QA pipeline, not the
  instrument.

## Clean ranges (kg) — only planted R-02 rows fall outside these
| stream | 240 L | 660 L | 1100 L |
|---|---|---|---|
| Landfill | 40–90 | 120–250 | 200–400 |
| Recycling | 35–80 | 110–230 | 190–380 |
| FOGO | 50–110 | 130–260 | 210–420 |
| Glass (VIC only) | 120–200 | 250–400 | 400–600 |

Target population rates baked into the latent "care" generation: landfill diversion 40–60% by mass,
recycling contamination roughly 15–30%; survey sentiment is linked to the same building latent
variable so the N2 linkage (barrier ↔ contamination) has a real, measurable signal in the fixture.

## Join keys and survey linkage
- Fulcrum repeatable-section join: parent `fulcrum_id` → child `fulcrum_parent_id` (Exporter naming;
  Downloader uses `_record_id` / `_parent_id`). Recorded in `export_header.txt`.
- Survey: responses link by Q1 `building_id` text → the 62-building reference register
  (`MEL-001`…`MEL-031`, `SYD-001`…`SYD-031`).
- `collector_id` in `sm_responses_demo.json` comes from the two real weblink collectors
  (Melbourne `441763801`, Sydney `441763805`), written by `scripts/sm_link_collectors.py`.

## Regenerate
```bash
./.venv/bin/python scripts/run_all.py            # batch 1 baseline
./.venv/bin/python scripts/run_all.py --batch2   # batch 2 maintenance simulation
```
Asserts run at the end of the fixture and pipeline scripts: counts, typos, duplicate pairs, blank
photo rows, R-02 rows, blank IDs, misspelled suburbs, R-10 rows, and every clean weight inside range.
