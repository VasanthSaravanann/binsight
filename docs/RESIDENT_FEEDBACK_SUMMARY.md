# Resident Feedback Summary — what residents told us about recycling

**Plain-language summary for councils, building managers and residents.**
BinSight demo dataset · 274 responses across 62 apartment buildings (137 Melbourne, 137 Sydney) ·
batch 2 snapshot sha `1e37f33f565e` · 2026-12-22.

---

## What residents told us

**The biggest barrier is not attitude — it is clarity and space.** When asked to choose the single
biggest barrier to recycling properly:

| Barrier | Responses | Share |
|---|---|---|
| Signage is unclear | 74 | 27.0% |
| There is no space in the bin room | 59 | 21.5% |
| Bins overflow | 57 | 20.8% |
| I don't know what goes where | 54 | 19.7% |
| There are no FOGO bins | 30 | 10.9% |

**Two in three stated barriers are about the bin room, not motivation.** "Signage unclear" and
"don't know what goes where" together account for **46.7%** of responses. Only 10.9% point to a
missing service (FOGO bins).

**FOGO is familiar, but not everywhere.** 58% of respondents said their building has FOGO bins,
16% said it does not, and 26% were **not sure** — a sizeable group that needs a simple
"does my building have FOGO?" answer as much as a new bin.

**Bin-room clarity sits in neutral.** On four statements (instructions clear, bin labels clear, bin
room clean, enough space), average agreement was **3.15–3.20 out of 5** — neither satisfied nor
dissatisfied.

**In their own words** (written responses, most common themes):

1. **Bagged recycling** — "people put bagged recycling in the bin" (25 responses)
2. **Broken lids / overflow** — "the lids are broken so bins overflow" (23)
3. **Signage is missing or faded** — (21)
4. **Nobody knows what goes in the recycling bin** — (22)
5. **No FOGO bin in the building** — (20)
6. **A positive minority** — "nothing, it is easy" (22) — worth keeping visible: for some
   residents the system does work.

---

## Recommendations (and who owns each action)

| Recommendation | Addresses | Owner |
|---|---|---|
| **One consistent set of signs in every bin room** — A3 posters with pictures of the 10 most common items, plus a "what goes where" strip on each bin; plain language and community languages where needed | "Signage unclear" (27%) · "don't know what goes where" (20%) · "signs missing or faded" | Building manager / council waste team |
| **Fix lids and the overflow pattern** — check broken lids, lock lids where they exist, review collection frequency on the worst buildings | "Bins overflow" (21%) · broken-lid comments | Building manager + waste contractor |
| **Make room in the bin room** — de-clutter, add directional labels, and where space is impossible, tell residents what to do instead of leaving them to guess | "No space in the bin room" (21%) | Building manager |
| **Answer the FOGO question** — a short note to every resident in buildings without FOGO (and to the 26% "not sure" in buildings that have it): does my building have FOGO, what goes in it, and where | "No FOGO bins" (11%) · FOGO "not sure" (26%) | Council + building manager |
| **Show residents the result** — a one-page "what you told us, what changed" notice next quarter, using the same three themes | Feedback loop | The project team |

---

## How to talk about this respectfully

- **Do not frame this as "residents don't care."** 47% of barrier responses point at clarity of
  information, not at motivation.
- **Do not name a building as "the problem building" on the basis of a handful of responses.** In
  this dataset each building has roughly 4 responses — far below the minimum needed to speak for a
  building. Report at city or group level; use the audit data (bins, not opinions) for site-level
  claims.
- **Quote themes, not individuals.** The open-text themes above are paraphrased; no free text is
  attributed to a person, unit or building.
- **Say "what we will do" not just "thank you".** Residents who took the time to write "the lids
  are broken" are owed the fix or an explanation.

---

## Method and caveats (for the reporting appendix)

- **Survey:** Resident Recycling & Barriers Survey — 10 questions (open text, choice, 5-point Likert
  matrix); two SurveyMonkey weblink collectors (Melbourne / Sydney). The survey runs on the free
  tier, so there is no skip logic; the FOGO-usage question was asked of everyone and inconsistent
  paths are resolved in the QA pipeline (rule R-10).
- **Responses:** 274 responses in the generated demo dataset; 261 linked to a building, **13 with a
  blank building_id** (reported as a count, not guessed); 2 planted suburbs corrected by spelling
  rule R-07.
- **What this summary is not:** a statistically representative study. It demonstrates the reporting
  shape for a council pack, with the same caveats any real resident summary must carry.
- **Numbers source:** `outputs/metrics.json` (sha `1e37f33f565e`), tab **Survey** on the portal.
