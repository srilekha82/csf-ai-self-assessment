# /prefill

Prefills one client's questionnaire from its ISO 27001 SoA, before people fill it. Without an SoA there is nothing to
prefill (the Suggested team column is already on every row).
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary lines, and anything you need from the
user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — SoA
Run `.venv/bin/python ./scripts/read_soa.py --help` and ask whether the organisation has an ISO 27001 SoA it will
share; in the same message, tell the user its "What it reads" and "Not read" lines. If so, ask for the file's path.
If `.venv/bin/python ./scripts/local_model.py status` says a model is set, it reads other layouts and PDFs with text too;
say so. With a file:
`.venv/bin/python ./scripts/run.py read-soa <run_dir> <soa file>`

## 3 — Prefill
`.venv/bin/python ./scripts/prefill.py <run_dir>`
- Exit 1: the run folder has no questionnaire; tell the user to make it first (`/generate-questions`) and stop.

## Done
Tell the user the summary lines and where the questionnaire and `prefill_note.md` are: they check the light blue
cells on the CSF sheet, then send the workbook to the teams (each can filter on Suggested team, or get its own copy).
Once the teams have filled it (copies combined into one workbook by hand), they run `/score <run_dir>`: it checks the
answers and scores them.
