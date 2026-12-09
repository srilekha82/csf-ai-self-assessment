# Checking the answers

Covers: `.claude/commands/check-answers.md`, `scripts/check_answers.py`, `data/common/questionnaire_text.json`
(`follow_up`)

Stage 2, after people fill the workbook: a script lists the rows that cannot be scored yet, per team, for one more
round. It reads the workbook and never changes it. Use one shared workbook (Excel online, several people editing); a
merge of copies sent to teams is not built yet.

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

With Python (`--xlsx` if the filled workbook is not the run folder's questionnaire):

```bash
.venv/bin/python ./scripts/check_answers.py runs/<Org>_<date> [--xlsx <path>]
```
