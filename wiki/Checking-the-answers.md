# Checking the answers

Covers: `.claude/commands/score.md` (steps 2 and 3), `scripts/check_answers.py`,
`data/common/questionnaire_text.json` (`follow_up`)

Stage 2, after people fill the workbook: a script lists the rows that cannot be scored yet, per team, for one more
round. It never changes the workbook. People fill one shared workbook (Excel online). If teams filled separate
copies, a person combines them into one workbook by hand before the check, the AI usage sheet included; no script merges copies.

## What it checks
The CSF, AI RMF and External AI sheets, each row:

| Problem | When |
|---|---|
| Not answered | Status blank |
| Invalid value | Status not a drop-down value |
| No process | Status 2, 3 or 4 and How you do it blank |
| No evidence | Status 2, 3 or 4 and Evidence blank (for 2, the written policy, procedure or plan, named by its title; the Status note and the sheet's instructions say so) |
| No reason | Not applicable and How you do it blank |

A How you do it cell that holds only a grey prompt ("In brief: ...", from a prefill before 2026-12-11) counts as blank; an answer written
below the prompt counts. Which levels need a process or evidence, and each problem's text: `questionnaire_text.json`
`follow_up`.

The **AI usage sheet**, for a client with AI (`scoring_rules.json` `ai_usage_limits.when_ai_in_use`), under its own heading
in `follow_up.md`: no AI usage listed; areas ticked in the intake with no usage in them (AI used without approval
reads "list any you know of": it often cannot be listed, so an empty list there needs no fixing,
`questionnaire_text.json` `usage.unapproved_areas`); a usage with no Area, an
impact left blank (it sets no limit) or a typed value. These never stop scoring: the AI RMF priorities are only less
exact until they are fixed (`follow_up` `usage`; decided by the user 2026-12-14).

`follow_up.md` in the run folder has a section per team (the first team in Suggested team), each row's id and its
problems, never the answers. When every Status is filled and valid, the checked workbook is saved as
`filled_questionnaire_<Org>.xlsx`, the only workbook scoring reads; while any Status is blank or invalid, that file is not written, and an earlier one is removed. Other problems (no evidence, no reason) do not stop
it. The script stops, writing nothing, if the workbook's hidden Run sheet names another run.

## Run it
With Claude: part of `/score runs/<Org>_<date>`: it asks for the filled workbook, checks it, and scores only when every
Status is valid; otherwise it stops at `follow_up.md`.

With Python (`--xlsx` if the workbook is not the run folder's questionnaire):

```bash
.venv/bin/python ./scripts/check_answers.py runs/<Org>_<date> [--xlsx <path>]
```
