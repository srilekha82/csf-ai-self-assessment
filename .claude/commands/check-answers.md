# /check-answers

Checks a filled questionnaire and lists, per team, the rows to follow up.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary line, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Workbook
Ask whether the filled workbook is the run folder's `questionnaire_<Org>.xlsx`; if not, ask for its path.

## 3 — Check
`.venv/bin/python ./scripts/check_answers.py <run_dir> [--xlsx <path>]`
- Exit 1: say the error line and stop.

## Done
Tell the user the summary line and where `follow_up.md` is: send each team its section, then run this again.
