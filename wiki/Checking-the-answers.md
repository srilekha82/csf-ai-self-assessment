# Checking the answers

Covers: `.claude/commands/score.md` (steps 2 and 3), `scripts/check_answers.py`, `scripts/merge_answers.py`,
`data/common/questionnaire_text.json` (`follow_up`)

Stage 2, after people fill the workbook: a script lists the rows that cannot be scored yet, per team, for one more
round. It never changes the workbook. People fill one shared workbook (Excel online), or copies sent to
teams, merged first.

## Merging copies
Given the copies, `check_answers.py` merges them first (`merge_answers.py`) and checks the merged workbook. Each copy is
compared with the questionnaire as sent (the run folder's, never changed), cell by cell in the columns people fill
(`questionnaire_text.json` `client_columns`), rows matched by sheet and Subcategory. A cell one copy changed is taken; a
cell copies changed to different values keeps the original's and is listed in `merge_note.md` (row, column, files;
never the answers) to settle in `questionnaire_<Org>_merged.xlsx`. A Status left blank by a conflict shows in the check
as not answered. The AI usage sheet is not merged. A copy from another run (its hidden Run sheet) stops it, writing
nothing.

## What it checks
The CSF, AI RMF and External AI sheets, each row:

| Problem | When |
|---|---|
| Not answered | Status blank |
| Invalid value | Status, or an impact cell, not a drop-down value |
| No process | Status 2, 3 or 4 and How you do it blank |
| No evidence | Status 3 or 4 and Evidence blank |
| No reason | Not applicable and How you do it blank |

A How you do it cell that holds only a grey prompt ("In brief: ...", from a prefill before 2026-12-11) counts as blank; an answer written
below the prompt counts. Which levels need a process or evidence, and each problem's text: `questionnaire_text.json`
`follow_up`.

The **AI usage sheet**, for a client with AI (`scoring_rules.json` `priority.ai_systems_when`), under its own heading
in `follow_up.md`: no AI usage listed; areas ticked in the intake with no usage in them; a usage with no Area, an
impact left blank (scored as Medium) or a typed value. These never stop scoring: the AI RMF priorities are only less
exact until they are fixed (`follow_up` `usage`; decided by the user 2026-12-14). A workbook with the older AI systems
sheet is checked only for being empty.

`follow_up.md` in the run folder has a section per team (the first team in Suggested team), each row's id and its
problems, never the answers. When every Status is filled and valid, the checked workbook (the merged one, after a
merge) is saved as `filled_questionnaire_<Org>.xlsx`, the only workbook scoring reads; while any Status is blank or
invalid, that file is not written, and an earlier one is removed. Other problems (no evidence, no reason) do not stop
it. The script stops, writing nothing, if the workbook's hidden Run sheet names another run.

## Run it
With Claude: part of `/score runs/<Org>_<date>`: it asks whether teams filled copies, merges and checks them, and
scores only when every Status is valid; otherwise it stops at `follow_up.md`.

With Python, copies teams filled (merged, then checked):

```bash
.venv/bin/python ./scripts/check_answers.py runs/<Org>_<date> <copy.xlsx> [<copy.xlsx> ...]
```
One workbook (`--xlsx` if it is not the run folder's questionnaire):

```bash
.venv/bin/python ./scripts/check_answers.py runs/<Org>_<date> [--xlsx <path>]
```
