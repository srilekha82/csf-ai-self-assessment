# Checking the answers

Covers: `.claude/commands/check-answers.md`, `scripts/check_answers.py`, `scripts/merge_answers.py`, `data/common/questionnaire_text.json`
(`follow_up`)

Stage 2, after people fill the workbook: a script lists the rows that cannot be scored yet, per team, for one more
round. It reads the workbook and never changes it. People fill one shared workbook (Excel online), or copies sent to
teams, merged first.

## Merging copies
`merge_answers.py` compares each returned copy with the questionnaire as sent (the run folder's, never changed), cell
by cell in the columns people fill (`questionnaire_text.json` `client_columns`), rows matched by sheet and
Subcategory. A cell one copy changed is taken; a cell copies changed to different values keeps the original's and is
listed in `merge_note.md` (row, column, files; never the answers) to settle in `questionnaire_<Org>_merged.xlsx`. A
Status left blank by a conflict shows in the check as not answered. The AI systems sheet is not merged. A copy from
another run (its hidden Run sheet) stops the merge, writing nothing.

## What it checks
The CSF, AI RMF and External AI sheets (the AI systems sheet is not checked), each row:

| Problem | When |
|---|---|
| Not answered | Status blank |
| Invalid value | Status, or an impact cell, not a drop-down value |
| No process | Status 2, 3 or 4 and How you do it blank |
| No evidence | Status 3 or 4 and Evidence blank |
| No reason | Not applicable and How you do it blank |

A How you do it cell that holds only the prefill's grey prompts ("In brief: ...") counts as blank; an answer written
below the prompt counts. Which levels need a process or evidence, and each problem's text: `questionnaire_text.json`
`follow_up`.

`follow_up.md` in the run folder has a section per team (the first team in Suggested team), each row's id and its
problems, never the answers. The script stops, writing nothing, if the workbook's hidden Run sheet names another run.

## Run it
With Claude: `/check-answers runs/<Org>_<date>`.

With Python, copies first, if any:

```bash
.venv/bin/python ./scripts/merge_answers.py runs/<Org>_<date> <copy.xlsx> [<copy.xlsx> ...]
```
Then the check (`--xlsx runs/<Org>_<date>/questionnaire_<Org>_merged.xlsx` after a merge, or if the filled workbook is not the run folder's questionnaire):

```bash
.venv/bin/python ./scripts/check_answers.py runs/<Org>_<date> [--xlsx <path>]
```
