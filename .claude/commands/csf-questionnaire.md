# /csf-questionnaire

Picks the CSF 2.0 questions for one organisation and writes the CSF sheet of its questionnaire.

Argument: the run folder (`runs/<Org>_<date>`). Normally run by `/generate-questions`; run it alone only to redo
the CSF sheet of an existing run folder.

Tools: Bash, Read. Working directory: repo root. Say little: the script's summary line, and anything you need
from the user.

## 1 — Run folder
If no run folder was given: `ls runs/` and ask which one. It must contain `csf_intake_<org>.json`; if not, tell the user to run
`/generate-questions` (or `scripts/intake.py`) first and stop.

## 2 — Scope
`.venv/bin/python ./scripts/compute_scope.py <run_dir>`

It writes `csf_scope.json` and prints the count per question type. The policy is in `data/csf/scope_rules.json`: do not
read it or re-apply it by hand. Every subcategory is one row whatever its type: the type and confidence are hidden
columns for the assessor. The ISO 27001 SoA is not asked for here; it is evidence, read in Stage 2.

## 3 — Questions from the bank
`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework csf`

Takes the questions of `data/csf/banks/question_bank_<sector>.json` per subcategory and writes `csf_questions_draft.json`,
`csf_rows.json` (one row per subcategory: CSET's CSF 2.0 question, the sector's other CSET questions as bullets) and a
snapshot `csf_question_bank_used.json`.

## 4 — Write the CSF sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/csf_rows.json <run_dir>/questionnaire_<org>.xlsx`

It writes or replaces only the CSF sheet, and rewrites the Read me.

## Done
Tell the user: the run folder, the counts by type and how many subcategories used the generic fallback question (no bank
candidate).
