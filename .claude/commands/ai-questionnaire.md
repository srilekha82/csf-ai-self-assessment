# /ai-questionnaire

Picks one client's AI questions and writes the AI RMF, AI usage and External AI sheets of its questionnaire.
Argument: the run folder (`runs/<Org>_<date>`). Normally run by `/generate-questions`; alone only to redo the AI sheets.

Tools: Bash, Read. Working directory: repo root. Say little: the script summary lines, and anything you need from the
user. Scripts decide everything here: do not read or re-apply the rules by hand.

## 1 — Run folder
No folder given: `ls runs/` and ask which. It must contain `ai_intake_<org>.json`; if not, tell the user to run
`/generate-questions` first and stop.

## 2 — AI RMF questions
`.venv/bin/python ./scripts/priority_intake.py <run_dir>`

`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework ai`

Exit 1 lists what is wrong with `ai_intake_<org>.json`: tell the user, fix it with them (a new intake with
`scripts/intake.py`) and run again.

## 3 — Write the AI RMF sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/ai_rows.json <run_dir>/questionnaire_<org>.xlsx --framework ai`

## 4 — External AI questions
`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework external`

## 5 — Write the External AI sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/external_rows.json <run_dir>/questionnaire_<org>.xlsx --framework external`

## Done
Tell the user: the run folder, the AI RMF and External AI rows and the bank questions behind them, and how many
External AI subcategories were not asked (no reviewed questions yet).
