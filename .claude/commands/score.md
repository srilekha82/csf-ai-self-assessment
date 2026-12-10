# /score

Scores the filled questionnaire into the self-rated CSF and AI RMF profiles: drafts to review, then the final files.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary lines, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Score
`.venv/bin/python ./scripts/score.py <run_dir>`
- Exit 1: say the error line and stop (no filled workbook: run `/check-answers <run_dir>` first).

## 3 — Review
Tell the user the summary line and the files: the two `*_self_rated_draft.xlsx` profiles and `score_note.md` (the
rows lowered and the level 4 claims to review). Ask them to review the drafts and say when they are OK. Do not read
the drafts or the note yourself unless they ask.

## 4 — Accept
On their OK: `.venv/bin/python ./scripts/score.py <run_dir> --accept`
- Exit 1: say the error line and stop.

## Done
Tell the user the summary line: the final profiles are the files the reports read.
