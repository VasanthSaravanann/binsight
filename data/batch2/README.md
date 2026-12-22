# batch 2 — Day-3 maintenance simulation (seed 20261223)

Demo second field sync + new survey responses layered on batch 1.

| item | count |
|---|---|
| new buildings | 2 — MEL-031 (Prahran), SYD-031 (Marrickville) → 62 total |
| new audit submissions | 4 — MEL-031, SYD-031 (new) + MEL-005, SYD-012 (re-audits, 2026-12-08) |
| new bin records | 14 |
| new survey responses | 24 (250 → 274) |
| new planted defects | 3 — D045 R-01 (SYD-031-REC) · D046 R-03 (MEL_031) · D047 R-06 (R0260) |
| resolved defect | D010 — batch-1 typo MEL_04 corrected to MEL-004 |

Expected after applying: planted 44 → 46, exception rows 47 → 49, recall 46/46, buildings 60 → 62,
responses 250 → 274.

Fulcrum note: batch-1 is imported in the app (60 parents, 212 children). Batch 2 is a local sync
fixture — to load it into Fulcrum, import `batch2_building_audit.csv` as Create New Records, export
the app, then map the child rows with parent ids using `scripts/prepare_import.py` (same procedure
as Gate 1 in `data/ui_steps.md`). Optional for the simulation.
