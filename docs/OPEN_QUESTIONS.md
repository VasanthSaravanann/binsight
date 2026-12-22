# Open questions — to settle with the team in week 1

Written as a data specialist would arrive: what to settle before locking the schema and the
reporting. Each row says what it blocks, how to close it, and what it costs.

| # | Question | Blocks | How to close | Cost |
|---|---|---|---|---|
| Q1 | Which buildings / councils are in scope, and what service mix does each have (FOGO, glass, chute vs bin room, shared bins)? | The stream schema and the VIC-4 / NSW-3 assumption | One call with the project lead + a list from the site operators; confirm service type per site | 1–2 h |
| Q2 | What is the agreed definition of the **landfill diversion rate** — mass `1 − landfill/total`, or a contamination-adjusted recovery rate? | Every headline number on the dashboard, portal and council brief | Agree and write the formula into `metrics.json` definitions + this repo | 30 min |
| Q3 | Is contamination recorded per bin, per stream, or as a percentage? Who decides "contaminated", against what threshold, and are there photo requirements? | QA rules R-01/R-02 thresholds and what counts as a valid audit record | Draft a one-page contamination rubric; pilot on 5 buildings | 2–3 h |
| Q4 | What does ethics approval allow at building level — minimum response count before suppression, allowed language about a specific site? | Building Scorecard visibility and the Resident Feedback Summary wording | Read the approved protocol; set a suppression threshold (e.g. n ≥ 5) | 1 h |
| Q5 | Where do photos and GPS of actual bin rooms live, who can see them, and for how long? | The Fulcrum photo field design and privacy rules | Agree retention/permission with the project lead; document in the data register | 45 min |
| Q6 | Which tool tiers will the deployment run on — SurveyMonkey plan (skip logic, exports, response cap), Fulcrum trial expiry and record cap? Who owns the API tokens? | Survey design (skip logic), collector strategy, export automation | Check the two admin consoles with whoever owns them; document in the runbook | 30 min |
| Q7 | What is the reporting cadence, audience and sign-off path for the council brief? | Template, chart choices, month-end routine | Ask the project lead / account managers; one example of last cycle's report | 45 min |
| Q8 | How should a confidence or "trust grade" marker be treated in the analysis — exclude low-confidence buildings, or report them with a caveat? | Building Scorecard ranking and linkage statistics | Agree a rule (e.g. exclude grade D from correlations, flag on the scorecard) | 30 min |
| Q9 | How is workshop data captured and linked to the audit data (form, notes, register)? | Any future join between workshop themes and building outcomes | Ask the workshop lead; one hour of their time; not needed for the current QA scope | 1 h |
| Q10 | Where will the portal be hosted, and what authentication is required? | Deploy target, access control, data-sharing | Ask the project lead; not needed for a static build | 30 min |

## Questions not worth asking
- "What tool should I use?" — the toolchain (Fulcrum, SurveyMonkey, Excel) is already decided.
- "Can I see the data?" — the point of week 1 is to make the data trustworthy first.

## How to close them in week 1
- **Day 1:** Q2 and Q3 (definitions and contamination rubric) — they gate everything downstream.
- **Day 2:** Q1 and Q6 (building list + service mix, tool tiers/tokens) — one call each.
- **Day 3:** Q4, Q5, Q7 (ethics/privacy, reporting cadence) — read + agree.
- **Week 2:** Q8, Q9, Q10 once the first clean read of the data is in front of the team.
