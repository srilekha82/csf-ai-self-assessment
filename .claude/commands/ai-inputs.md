# /ai-inputs

Asks one client's AI inputs (policy, accountability, risk, data exposure, security) and saves them in the run folder.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary line, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Ask
`.venv/bin/python ./scripts/ai_inputs.py menu <run_dir>` prints each numbered question, worded for the run. If it says
there are no AI inputs to answer, tell the user and stop. Otherwise ask each question one at a time, in order, and take
the number typed.

## 3 — Save
`.venv/bin/python ./scripts/ai_inputs.py write <run_dir> --policy N --accountability N --risk N --data-exposure N --security N`
- Exit 1: ask again only the questions it names. If the run already has AI inputs, ask whether to replace them and add
  `--replace`.

## Done
Tell the user the summary line and where the file is.
