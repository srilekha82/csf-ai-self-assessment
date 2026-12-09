# /check-answers

Merges the copies teams filled, if any, then checks the questionnaire and lists, per team, the rows to follow up.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary lines, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Files to merge
Ask whether people filled copies sent to teams; if so, ask for their paths. If they filled one workbook and it is not
the run folder's `questionnaire_<Org>.xlsx`, ask for its path.

## 3 — Merge and check
Copies: `.venv/bin/python ./scripts/check_answers.py <run_dir> <copy> [<copy> ...]`
One workbook: `.venv/bin/python ./scripts/check_answers.py <run_dir> [--xlsx <path>]`
- Exit 1: say the error line and stop.

## Done
Tell the user the summary lines and where the files are: `merge_note.md` (cells to settle in the merged workbook,
after a merge) and `follow_up.md` (send each team its section, then run this again). "Ready to score" means
`filled_questionnaire_<Org>.xlsx` was saved for scoring.
