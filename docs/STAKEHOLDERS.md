# Stakeholders — needs map and working agreements

Purpose: map what each stakeholder needs from the BinSight data and reporting function, where the
prototype serves that need, and the questions to settle before locking a schema.

---

## 1. Stakeholder needs map

| Stakeholder | What they need from the data function | Where BinSight serves it | The trap to avoid |
|---|---|---|---|
| **Project lead** | Confidence that the multi-building audit data can be trusted before it feeds analysis; a fast "is it safe to publish?" signal | QA Scorecard: planted vs caught, recall 46/46, 0 false positives, 49 exception rows with recommended fixes (`outputs/QA_Exception_Log.xlsx`) | Reporting a finding built on a record that failed QA; burying the exception log instead of surfacing the confidence level |
| **Research / analysis team** | A clean, comparable, documented dataset across two states; definitions that survive review; reproducible outputs | `data/clean/*.csv` (bin records, survey, building scores), `outputs/metrics.json` with explicit definitions + `sha256`, `data/README.md` (ranges, defect ledger), `docs/OPEN_QUESTIONS.md` | Flattening VIC 4-stream and NSW 3-stream into one schema; comparing raw kilograms across states instead of rates; undefined "diversion rate" |
| **Partner organisations** | A plain-language snapshot of diversion and contamination outcomes, and what to target | `outputs/Council_Brief.pdf` (one page, 4 takeaways, 2 charts); portal **Reporting** tab | Jargon, code words, or a dashboard that needs training to read |
| **Councils / building managers** | Site-level picture, who fixes what, and resident feedback written in a way that can go to residents | Building Scorecard (trust grade per site); `docs/RESIDENT_FEEDBACK_SUMMARY.md`; `docs/PORTAL_OPS_RUNBOOK.md` §5 (what each flag means and who acts) | Naming a real council on generated numbers; blaming residents for infrastructure problems |
| **Residents** | Plain, respectful feedback: "what you told us, what we will change" | Resident Feedback Summary (barriers, signage, open-text themes, recommendations) | Percentages without context; identifying a building from a small number of responses |
| **Field auditors** | A short list of exactly what to fix and why it mattered | Exception log with `what_failed`, `recommended_fix`, `auto_fixable`; a feedback loop via re-audit (batch 2 re-audits MEL-005 / SYD-012) | Vague "data quality issues" with no record-level action |
| **Survey / tool administrators** | Who has access, which collectors exist, how much API budget is left | `data/sm_snapshot.json` (survey id, question ids, collector ids + URLs), `data/.sm_quota.json` (UTC-day counter), `docs/PORTAL_OPS_RUNBOOK.md` §7 | Treating the free tier as unlimited (500 req/day, 120/min); losing collector or survey ids |
| **Data specialist (the glue role)** | A repeatable operating rhythm: receive → QA → publish → log | `scripts/run_all.py` (one command), `CHANGELOG.md`, the runbook checklist | Manual edits that make the workbook, PDF and portal disagree |

---

## 2. How this shapes the reporting

- **One data file, three surfaces.** The project team needs the audit trail; account managers and
  councils need the one-pager; residents need the feedback summary. All three read
  `outputs/metrics.json` — they change *shape*, never *numbers*.
- **A confidence column next to every ranking.** The Building Scorecard ranks recycling
  contamination **with** a trust grade (A–D) so a building with no QA'd data cannot masquerade as
  the worst site. That is what a project lead needs to trust a league table.
- **A QA gate, not a QA appendix.** The pipeline refuses to report a recall below 100% or false
  positives above 2. Quality is enforced, not documented after the fact.
- **Language register** — the runbook and the resident summary are written for people who never
  open Excel formulas; `data/README.md` is written for a reviewer who wants the definitions.

---

## 3. Working agreements to propose in week 1

1. **Definition first.** Agree the diversion formula (mass-based `1 − landfill/total` or a
   contamination-adjusted recovery rate) before anyone builds a dashboard on top of it.
2. **Field data has a fixed vocabulary.** One list of streams per state, one list of contamination
   categories, one `building_id` format (`MEL-001`). Additions go through the reference file, not a
   free-text field.
3. **QA before insight.** Every analysis cycle passes the QA gate; the QA Scorecard ships with the
   dataset.
4. **One owner per export.** The data specialist owns Fulcrum export + SurveyMonkey export →
   clean tables → published reports; researchers request changes rather than editing the source.
5. **Feedback loop to the field.** Exception log goes back to auditors each cycle with what to fix.

---

## 4. Questions to settle before finalising the schema

(kept also in `docs/OPEN_QUESTIONS.md` for the meeting)

- Which councils and building types are in scope, and what service mix do they actually have
  (FOGO, glass, shared chute vs bin room)? → blocks the stream schema.
- What is the agreed diversion definition, and do contaminated recycling kilograms count as
  "diverted" or only as "collected"? → blocks every headline number.
- Is contamination recorded per bin or as a percentage per stream? Who judges it, and what is the
  threshold? → blocks the QA rule R-01/R-02 meanings.
- What photo evidence is required (one per bin, per stream, per building) and where do photos live?
- What does the ethics approval allow at building level — minimum n before suppression?
- Which tools are on paid tiers (SurveyMonkey skip logic / exports)? Who owns the API token, and
  what happens when a trial expires?
- What is the reporting cadence and sign-off path for a council brief?
- How should a "trust grade" or confidence flag be used in the analysis — exclude low-confidence
  buildings or report them with a caveat?
