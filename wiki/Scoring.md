# Scoring

Covers: `.claude/commands/score.md`, `scripts/score.py`, `data/common/scoring_rules.json`,
`data/common/report_style.json` (`review_fills`), `templates/csf_org_profile_template.xlsx`,
`templates/ai_rmf_profile_template.xlsx`

Stage 2, once the check of the answers (the first step of `/score`, [Checking the answers](Checking-the-answers.md)) saved `filled_questionnaire_<Org>.xlsx`: a script turns the answers into the two
self-rated profiles, NIST's CSF 2.0 Organizational Profile and the AI RMF profile, as drafts. A person reviews them;
on their OK the script copies them to their final names, the only files the reports (Stage 3) read. Fixed rules, no
agent: every rule and text is in `scoring_rules.json`, and changing one changes the results.

## The level
Each row's level is its Status as a number (1 to 4), lowered where the answer does not support it
(`scoring_rules.json` `lowering`):

| Status | Needs | Else |
|---|---|---|
| 2 and up | How you do it (a grey prompt from a prefill before 2026-12-11 does not count) | 1 |
| 3 and up | Evidence that is not only the text the prefill took from the SoA (`prefill_cells.json`), and Who does it | 2 |

A level 4 that passes stands, marked for review. In the profile, the Current Status cell of a lowered level is filled
`lowered` and of a level 4 claim `level_4_review` (`report_style.json` `review_fills`); the row's Notes say why.
Not applicable: Included No, How you do it as the Rationale, the rest blank. A joined row (GOVERN 1.3 + 4.2) gives both
outcomes the same values, and each one's Notes name the other.

## Priority and target
Four levels, each with a test you can check (`scoring_rules.json` `priority`; decided by the user 2026-12-15):
- **Critical: no return.** Loss of life or serious harm; IP lost; only a rebuild brings it back, or the business stops.
- **High: it crosses a line outside the organisation.** Customers or the public harmed; confidential or regulated
  data reaches outsiders and must be reported; down longer than the committed recovery time, or customers cannot be
  served; a loss over 500k; it can change customer-facing or production systems; a regulator could act; public
  reputational damage.
- **Medium: it stays inside.** Staff affected; data seen by the wrong people inside; back within the committed
  recovery time; a loss of 100k to 500k; it reads systems or changes only internal ones; a complaint or a contract
  dispute; local reputational damage.
- **Low:** nobody notices.

There is no raise or escalation step: how many and how long are part of the tests above.

Two kinds of outcome:
- **Impact outcomes** (CSF outside GV; AI RMF MAP, MEASURE and MANAGE; External AI threats): impact x severity.
  - **Which impacts:** the client's Yes marks if it marked any of the four impact columns Yes or No; all four blank,
    its own impacts (what the outcome is about: the bank's; an AI RMF row's, its AI areas') plus its sector's
    (`blank_impacts`: finance, SaaS, consulting and other: data and operations; healthcare: people and operations;
    manufacturing / OT: operations and people). This is the sector's weight, and its only role: it adds impacts to a
    blank row, never replaces what the outcome is about, and never changes a level by itself.
  - **How severe, from the intake:** data from the most sensitive data held (IP Critical; regulated or confidential
    High; internal Medium; public Low); operations from the committed recovery time (minutes or hours High, else
    Medium); people and systems Medium. The highest of the outcome's impacts wins; no impact is Medium.
  - **AI RMF outcomes an AI usage reaches:** severity comes from the usages instead: the worst usage that reaches it,
    on the outcome's own impacts (`ai_priority.py`; [AI RMF model](AI-RMF-model.md), Priority). With no AI usage
    listed, the outcomes keep the intake's severity, and GOVERN 1.6 is lowered to 1 ("no AI usage listed in the AI
    usage sheet").
  - **External AI threats:** the higher of the CSF outcome's priority and the threat's own (its impacts through the
    same intake rules). A threat can rank above its CSF outcome; its target follows its own priority.
- **Governance outcomes** (CSF GV, AI RMF GOVERN) are what the other work stands on, so they are not scored on
  impacts: they borrow the level of the outcomes they support in the accepted dependency tree
  (`data/common/dependencies.json`, its dependency links; [Roadmap dependencies](Roadmap-dependencies.md)). One it **blocks** (order or move):
  the highest of those. One it runs **in parallel** with: the level most of those have (a tie: the higher). No link:
  the level most outcomes outside governance in its framework have. Not applicable outcomes do not count. The Notes
  say which: "Priority High (governance: supports PR.DS-11); target 3."
- **Target:** Critical 4, High 3, Medium 3, Low 2 (`targets`). Target Policies (CSF) and the first line of Target
  State (AI RMF) are what that level requires (`target_levels`). The roadmap orders by priority, then by gap.

The Notes start with the priority and why: "Priority High (data impact, regulated data); target 3."

## What goes where
Function and category rows stay headings, as the templates have them; there is no roll-up. Rows outside the client's
scope keep the template's values.

Both templates carry each subcategory's outcome text exactly as `data/csf/csf2_core.json` and
`data/ai/ai_rmf_core.json` have it, the one wording the questions, the banks and the dependency tree also read. NIST's
own AI RMF template reworded most outcomes and its CSF template dropped "external" from GV.OC-04; both were corrected
to the core JSON, and a data check keeps them in step.

| CSF profile | From |
|---|---|
| Included, Rationale | Yes, "Assessed for every organisation" (`csf_scope.json`) |
| Current and Target Priority | the priority |
| Current Status | the level |
| Current Policies, Current Internal Practices | How you do it (without the prompts) |
| Current Roles | Who does it |
| Current References | the ISO 27001 controls the crosswalk maps to the row that the SoA lists, else "Not available" |
| Current Evidence | Evidence |
| Target CSF Tier, Target Policies | the target and what it requires |
| Target Practices | the row's bullets, else NIST's examples |
| Target Roles | Suggested team |
| Target References | ISO 27001 Annex A controls of the crosswalk; PCI DSS if held |
| Notes | priority and why, the level lowered or for review, the joined row |
| Considerations | the External AI answer for the same outcome: "External AI (threat): level n." |

| AI RMF profile | From |
|---|---|
| Included, Rationale | from `ai_scope.json`: asked, Yes, "Asked because you use AI" (with the AI areas the stored reason names); not asked, No, the stored reason; the template's own Included values are cleared first, so a row scoring does not fill stays blank |
| Priority | the priority |
| Applicability Layer | from the role: User, Developer, or Shared for both; blank when no role was asked (no AI in use, or not sure) (`applicability`) |
| Current and Target Maturity | the level and the target |
| Current State | How you do it, and "Who does it: ..." |
| Target State | what the target requires, the bullets, "Evidence: ..." (the row's Show line) |
| Current Evidence | Evidence |
| Notes | as on the CSF profile |

## Files
In the run folder: `csf_profile_<Org>_self_rated_draft.xlsx`, `ai_rmf_profile_<Org>_self_rated_draft.xlsx`,
`profile_data_draft.json` (for each outcome what the reports show: the owner, the client's Who does it or else the
Suggested team; what to do; the proof; the references; the priority as its Notes line, its reasons and the AI
usages behind it (the answer that set each one's level, its area and the area's AI threat), for the report's
window; for a client with AI, how many AI usages were listed; and the External AI answers, kept even when the CSF row is Not
applicable) and `score_note.md` (counts, the rows lowered and the level 4 claims for review; row ids, never the answers). A rerun
replaces only these. `--accept` copies the drafts to `csf_profile_<Org>_self_rated.xlsx`,
`ai_rmf_profile_<Org>_self_rated.xlsx` and `profile_data.json` (each written under a temporary name, then all
renamed into place, so a failure part-way leaves no half-written file); it refuses if the filled workbook changed after the
drafts were made (score again and review the new drafts). The script stops, writing nothing, without the filled workbook ("check
the answers first"), with one from another run, or with a row without a valid Status.
The file names, the profile templates and their sheets are in `scripts/config.py` (`RUN_FILES`, `PROFILE_TEMPLATES`,
`PROFILE_SHEETS`), like every other path.

## Tests
`tests/test_score.py` runs the script on the sample run (`tests/fixtures/sample_run/`), accepts it and compares both
profiles with `expected/` cell for cell, values and fills, against the frozen rules in `rules/`.

## Run it
With Claude: `/score runs/<Org>_<date>` (it scores, asks you to review the drafts, then accepts them).

With Python:

```bash
.venv/bin/python ./scripts/score.py runs/<Org>_<date>
.venv/bin/python ./scripts/score.py runs/<Org>_<date> --accept
```
