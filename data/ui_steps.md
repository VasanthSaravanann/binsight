# UI steps — the two things that need a browser

Everything else is done by the agent/pipeline (Fulcrum form via MCP, fixtures, SurveyMonkey survey
and 10 questions via API). These two steps cannot be done through MCP/API on the free plan.

---

## Gate 1 — Fulcrum: import parents + children

**Done for you:** project `BinSight`, form *Apartment Waste Audit*
(`96cc8c3d-6232-4670-88ce-16cda67c70de`) with 9 parent fields and the repeatable `bin_records`
section (7 fields).

1. Open <https://web.fulcrumapp.com> → the app *Apartment Waste Audit*.
2. **Import** → upload `data/fulcrum_building_audit.csv` → **Create New Records** → check the
   mapping (headers equal the field `data_name`s) → Import. Expect **60 records**.
3. **Export** the app's records to CSV (Export → CSV, "Exporter") and save it as
   `data/apartment_waste_audit/apartment_waste_audit.csv`.
4. In the terminal:
   ```bash
   cd ~/Desktop/binsight          # or the local clone folder
   ./.venv/bin/python scripts/prepare_import.py data/apartment_waste_audit/apartment_waste_audit.csv data/apartment_waste_audit
   ```
   This writes the child import CSV (`fulcrum_parent_id` + child fields), `data/export_header.txt`
   and the import zip. It normalises the two planted typos (`MEL_04`, `SYD_07`) so children still
   match their parents.
5. **Import** the zip → **Update Existing Records** → map the parent CSV to the main app and the
   child CSV to the repeatable **Bin records** section → Import. Expect **212 child rows**.
6. Screenshot the record counts into `docs/SCREENSHOTS/`.

Batch-2 rows live in `data/batch2/`; the same import procedure applies (import the parents, export
the app, map children with parent ids).

---

## Gate 2 — SurveyMonkey: create 2 weblink collectors

**Done for you:** survey `424374311` — *Resident Recycling & Barriers Survey — Melbourne & Sydney*,
with **10 questions** (open text, choice, and one 5-point Likert matrix). Question ids are cached in
`data/sm_snapshot.json`.

1. Open <https://www.surveymonkey.com> → the survey above.
2. **Create Collector → Web link**, name it **Melbourne**.
3. Create a second web link collector named **Sydney**.
   - Free-tier collector count is unverified (API flag says 3). If the UI blocks the second one,
     stop at one and note it — the pipeline will split by the Q2 city answer instead.
4. Screenshots of both collector URLs into `docs/SCREENSHOTS/`.
5. Refresh the read-only snapshot and link collectors:
   ```bash
   ./.venv/bin/python scripts/sm_setup.py       # read-only: 6 API calls
   ./.venv/bin/python scripts/sm_link_collectors.py
   ```

**Skip logic is not available on the free plan** — it is a paid-plan feature, in the UI and via API.
The conditional FOGO branch is resolved in the QA pipeline (`R-10`).
