# /prefill-questions

Asks one client the six prefill questions (policy, accountability, risk, protection, incidents, data into AI) and
saves the answers in the run folder. Every organisation is asked, AI in use or not.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary line, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Ask
`.venv/bin/python ./scripts/prefill_questions.py menu <run_dir>` prints each numbered question, worded for the
organisation. Ask each question one at a time, in order, as printed, and take the number typed.

## 3 — Save
`.venv/bin/python ./scripts/prefill_questions.py write <run_dir> --policy N --accountability N --risk N --protection N --incidents N --data-into-ai N`
- Exit 1: ask again only the questions it names. If the run already has answers, ask whether to replace them and add
  `--replace`.

## Done
Tell the user the summary line and where the file is.
