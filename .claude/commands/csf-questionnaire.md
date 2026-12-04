# /csf-questionnaire

Picks the CSF 2.0 questions for one organisation and writes the CSF sheet of its questionnaire.

Argument: the run folder (`runs/<Org>_<date>`). Normally run by `/generate-questions`; run it alone only to redo
the CSF sheet of an existing run folder.

Tools: Bash, Read, Agent (to read the SoA). Working directory: repo root. Say little: the script's summary line, and anything you need
from the user.

## 1 — Run folder
If no run folder was given: `ls runs/` and ask which one. It must contain `csf_intake_<org>.json`; if not, tell the user to run
`/generate-questions` (or `scripts/intake.py`) first and stop. Read `csf_intake_<org>.json` (a few lines) for the certifications.

## 2 — SoA (only when `certs` contains `iso27001`)
**STOP and ask, then wait for the answer; never assume it:** "Do you have your ISO 27001 Statement of Applicability
(SoA)? (yes / no)"

- yes: ask for the file path (any format: PDF, Excel, Word, CSV). Then:
  1. **Read it** with a fresh subagent (Agent tool): give it `prompts/soa_reader.md`, the SoA's path and the output
     path `<run_dir>/inputs/soa_draft.json` (create `<run_dir>/inputs/` first). Pass paths, not content. If it reports
     the SoA is on ISO 27001:2013, tell the user it needs the 2022 version (or go on without it) and skip the rest.
  2. **Check and store it:**
     `.venv/bin/python ./scripts/record_soa.py <run_dir> /path/to/soa <run_dir>/inputs/soa_draft.json --model <the subagent's model id>`
     It rejects the whole draft if any entry is wrong (not an ISO 27001:2022 control, a control twice, an unknown
     applicability without the SoA's words ...): send the problems back to the same subagent to fix its file, and run it
     again. On success it writes `soa_parsed.json` and prints the counts and the Annex A controls the SoA does not list.
  3. **STOP and show the user** that summary line and the entries the subagent set to unknown (null), with why; ask
     whether it is right. If not, tell the subagent what to correct and repeat from step 2. Never correct an entry
     yourself. A control left unknown is asked in full; where none of a subcategory's controls is listed, it is asked for
     evidence and marked LOW, as without an SoA.
- no: tell the user that the subcategories ISO 27001 relates to will be asked for evidence, marked LOW in the
  questionnaire, and that running it again with an SoA later gives a more precise scope.

## 3 — Scope
`.venv/bin/python ./scripts/compute_scope.py <run_dir>`

It writes `csf_scope.json` and prints the count per question type. The policy is in `data/csf/scope_rules.json`: do not
read it or re-apply it by hand. Every subcategory is one row whatever its type; the SoA adds a line to the row: a
control it says is implemented ("confirm it and name the evidence"), or one it excludes or whose entry cannot be read
("answer Not applicable with the reason").

## 4 — Questions from the bank
`.venv/bin/python ./scripts/pick_questions.py <run_dir> --framework csf`

Takes the questions of `data/csf/banks/question_bank_<sector>.json` per subcategory and writes `csf_questions_draft.json`,
`csf_rows.json` (one row per subcategory: CSET's CSF 2.0 question, the sector's other CSET questions as bullets) and a
snapshot `csf_question_bank_used.json`.

## 5 — Write the CSF sheet
`.venv/bin/python ./scripts/write_questionnaire.py <run_dir>/csf_rows.json <run_dir>/questionnaire_<org>.xlsx`

It writes or replaces only the CSF sheet, and rewrites the Read me.

## Done
Tell the user: the run folder, the counts by type and how many subcategories used the generic fallback question (no bank
candidate).
