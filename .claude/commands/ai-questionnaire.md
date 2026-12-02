# /ai-questionnaire

Picks the AI questions for one organisation and writes the two AI sheets of its questionnaire: AI RMF (how the
organisation uses AI) and External AI (what AI outside it changes; every organisation gets it).

Argument: the run folder (`runs/<Org>_<date>`). Normally run by `/generate-questions`; run it alone only to redo
the AI sheets of an existing run folder.

Scripts decide everything here; there is no agent judgement in this command.

Tools: Bash, Read. Working directory: repo root. Say little: the script's summary line, and anything you need from the
user.

## 1 — Run folder
If no run folder was given: `ls runs/` and ask which one. It must contain `ai_intake_<org>.json`; if not, tell the user to run
`/generate-questions` (or `scripts/intake.py`) first and stop.

## 2 — Scope and questions
`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework ai`

Picks the client's questions from the banks by their role, producer details and AI areas (policy in
`data/ai/scope_rules.json`: do not read it or re-apply it by hand) and writes `ai_scope.json`,
`ai_questions_draft_<bank>.json` and a snapshot `ai_question_bank_used_<bank>.json`. A question shared by several of
the client's areas carries a note naming them. Subcategories with no question for this client are left out (they do
not apply). Every AI question is full discovery: they ask what is done for AI, so certifications change nothing
here. Exit 1 lists what is wrong with `ai_intake_<org>.json`: tell the user, fix it with them
(re-run `scripts/intake.py` for a new intake) and run again.

## 3 — Write the AI RMF sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/ai_questions_draft_foundation.json <run_dir>/ai_questions_draft_areas.json <run_dir>/questionnaire_<org>.xlsx --framework ai`

It fills only the AI RMF sheet, and shows the AI systems sheet with the client's own AI areas when the inventory
question is asked (it stays hidden otherwise).

## 4 — External AI questions
`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework external`

Every client gets every reviewed question of the External AI bank (no intake filter), with NIST's implementation
examples as the evidence. It writes `external_questions_draft.json` and a snapshot `external_question_bank_used.json`.

## 5 — Write the External AI sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/external_questions_draft.json <run_dir>/questionnaire_<org>.xlsx --framework external`

## Done
Tell the user: the run folder and the counts per bank (subcategories, questions), including how many External AI
subcategories were not asked (no reviewed questions yet).
