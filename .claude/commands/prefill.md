# /prefill

Prefills one client's questionnaire from its ISO 27001 SoA, before people fill it.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary lines, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — SoA
Ask whether the organisation has an ISO 27001 SoA, and if so for the file's path. With a file:
`.venv/bin/python ./scripts/read_soa.py <run_dir> <soa file>`

## 3 — Prefill
`.venv/bin/python ./scripts/prefill.py <run_dir>`
- Exit 1: the run folder has no questionnaire; tell the user to make it first (`/generate-questions`) and stop.

## Done
Tell the user the summary lines and where the questionnaire and `prefill_note.md` are: they check the light blue
cells, then people fill the workbook.
