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
Four levels: Critical, High, Medium, Low (`scoring_rules.json` `priority`).
- **Impacts:** the client's Yes marks if it marked any of the four impact columns Yes or No; all four blank, the row's
  default impact.
- **Each impact's level, from the intake:** data from the most sensitive data held (regulated High, confidential
  Medium, else Low); operations and systems from the shortest recovery time (minutes or hours High, a day to 3 days
  Medium, a week or more Low, none set Medium); people High in healthcare, manufacturing / OT and finance, else
  Medium. The highest wins; a row with no impact is Medium.
- **The sector's key impact, CSF rows only:** High there becomes Critical (healthcare and OT: people; finance and
  SaaS: data). AI RMF rows are not raised this way: the sector floor sets their minimum, and Critical comes from an
  AI usage (`priority.key_impact_frameworks`).
- **AI RMF rows of a client using AI:** the higher of this and the AI usage priority (`ai_priority.py`, from the AI
  usage sheet, a row whose name starts with "Example" skipped; [AI RMF model](AI-RMF-model.md), Priority). With no AI
  usage listed, the rows keep this priority and GOVERN 1.6 is lowered to 1 ("no AI usage listed in the AI usage
  sheet").
- **External AI threats:** the higher of the CSF outcome's priority and the threat's own: its impacts (the client's
  Yes marks on the External AI row, else the bank's) through the same intake rules. A threat can rank above its CSF
  outcome; its target follows its own priority.
  The higher level always wins; nothing lowers a level another rule gave.
- **The AI sector floor** (`data/common/scoring_rules.json` `priority.ai_systems.floor`): in the sectors where
  `priority.impacts.people` sets a level (healthcare, manufacturing / OT and finance), an AI RMF subcategory that one
  of the client's AI areas reaches with a people impact (in the AI mapping),
  and MEASURE 2.6, is at least High. It reads the mapping, not the row's impact marks, so it applies even when the
  client marked People impact No: they may not know the AI can affect people. When it does, the Notes say so: "People
  impact was marked No, but the AI areas behind this outcome can affect people, so in this sector it is kept at
  High." (`texts` `floor_overruled`).
- **Target:** Critical 4, High 3, Medium 3, Low 2 (`targets`). Target Policies (CSF) and the first line of Target
  State (AI RMF) are what that level requires (`target_levels`).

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
`ai_rmf_profile_<Org>_self_rated.xlsx` and `profile_data.json`; it refuses if the filled workbook changed after the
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
