# /csf-questionnaire

Picks one client's CSF 2.0 questions and writes the CSF sheet of its questionnaire.
Argument: the run folder (`runs/<Org>_<date>`). Normally run by `/generate-questions`; alone only to redo the CSF sheet.

Tools: Bash, Read. Working directory: repo root. Say little: the script summary lines, and anything you need from the
user. Scripts decide everything here: do not read or re-apply the rules by hand. Do not ask for the ISO 27001 SoA
(Stage 2 evidence).

## 1 — Run folder
No folder given: `ls runs/` and ask which. It must contain `csf_intake_<org>.json`; if not, tell the user to run
`/generate-questions` first and stop.

## 2 — Priority and scope
`.venv/bin/python ./scripts/priority_intake.py <run_dir>`

`.venv/bin/python ./scripts/compute_scope.py <run_dir>`

## 3 — Questions
`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework csf`

## 4 — Write the CSF sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/csf_rows.json <run_dir>/questionnaire_<org>.xlsx`

## Done
Tell the user: the run folder, the counts by question type, and how many subcategories used the fallback question.
