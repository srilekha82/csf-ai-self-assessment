# Checking the answers

Covers: `.claude/commands/score.md` (steps 2 and 3), `scripts/check_answers.py`, `scripts/answers.py`,
`data/common/answer_check.json`

With a [local model](Local-model.md) set, the words people typed are read too.

Stage 2, after people fill the workbook: a script lists the rows that cannot be scored yet, per team, for one more
round. It never changes the workbook. People fill one shared workbook (Excel online). If teams filled separate
copies, a person combines them into one workbook by hand before the check, the AI usage sheet included; no script merges copies.

## What it checks
The CSF, AI RMF and External AI sheets. Every line is checked on the cells it is rated on (`answers.py`, shared with
scoring): a quick line left blank is valid and takes its category row's answer; one set the same or lower borrows the
category row's cells for its blanks; one set higher is checked on its own cells only. A quick line's category row is the one with
its category id (`questionnaire_layout.json` `row_kinds` `category_of`), wherever it is: sorting the sheet changes nothing.

| Problem | When |
|---|---|
| Row kind | The hidden Row kind blank or not one of the labels: stops scoring |
| No category row | A quick line whose category row is not on the sheet: stops scoring |
| Not answered | Status blank on a required line (full, category, short or External AI row) |
| Invalid value | Status, Done by or How often not a drop-down value |
| No process | From 2: Done by or How often blank, or, on a row with numbered points, What you do blank |
| What you do | A number that is not one of the row's points |
| No document | From 2: no written document in Evidence (an ID of a policy, procedure or plan, held on the Documents sheet; typed text counts only when a local model read a name in it) |
| No record | From 3: no record in Evidence |
| No team | From 3: Who does it blank |
| No set schedule | At 3 or 4 with How often "No set schedule": scored as 2 |
| Unknown document | An ID in Evidence that is not on the Documents sheet |
| Document not held | An ID marked No, or left blank, in Have it? (it does not count; Yes and Partly do) |
| No Kind | A level lacks a document or record and a cited Y… document has no Kind on the Documents sheet |
| Text does not count | A level lacks a document or record and Evidence has text besides IDs: add it to the Documents sheet as the client's own (Y…) and cite its ID |
| Columns disagree | Only with a local model: the row's own words disagree with its Status ("planned for next year" at 3) |
| No reason | Not applicable and the Note blank |
| Marked higher than its category | A quick line set above its category row without its own cells |
| Rose to High or Critical | A quick line whose priority with the AI usage sheet (as scoring will set it) is High or Critical, though it was asked with its category: answer it on its own line. Comparing `priority_intake.json` with the priority worked out now, in memory |

Each problem's text: `answer_check.json` `problems`; which levels need what: `scoring_rules.json` `evidence_lowering`.
Quick lines go to follow-up only when they were raised, rose, or hold an invalid value.
Scoring waits only for a blank or invalid Status on a required line, an invalid one on a quick line, a blank or
changed Row kind, or a quick line with no category row.

The **AI usage sheet**, for a client with AI (`scoring_rules.json` `ai_usage_limits.when_ai_in_use`), under its own heading
in `follow_up.md`: no AI usage listed; areas ticked in the intake with no usage in them (AI used without approval
reads "list any you know of": it often cannot be listed, so an empty list there needs no fixing,
`questionnaire_text.json` `usage.unapproved_areas`); a usage with no Area, an
impact left blank (it sets no limit) or a typed value. These never stop scoring: the AI RMF priorities are only less
exact until they are fixed (`answer_check.json` `usage`).

`follow_up.md` in the run folder has a section per team (the first team in Suggested team), each row's id and its
problems, never the answers. When every Status is filled and valid, the checked workbook is saved as
`filled_questionnaire_<Org>.xlsx`, the only workbook scoring reads; while any Status is blank or invalid, that file is not written, and an earlier one is removed. Other problems (no document, no reason, …) do not
stop it: scoring lowers the level instead ([Scoring](Scoring.md#the-level)). The script stops, writing nothing, if the workbook's hidden Run sheet names another run.

## Run it
With Claude: part of `/score runs/<Org>_<date>`: it asks for the filled workbook, checks it, and scores only when every
Status is valid; otherwise it stops at `follow_up.md`.

With Python (`--xlsx` if the workbook is not the run folder's questionnaire):

```bash
.venv/bin/python ./scripts/run.py check runs/<Org>_<date> [--xlsx <path>]
```
