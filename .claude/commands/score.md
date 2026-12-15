# /score

After people filled the questionnaire: checks the answers, and when they are ready scores them into the self-rated
CSF and AI RMF profiles (drafts to review, then the final files), then offers the reports. The check is a step of this
command, never a command the user runs.
Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash, Skill. Working directory: repo root. Say little: the script summary lines, and anything you need from the
user. Do not read the client's answers, the drafts or the notes yourself unless the user asks.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Which workbook
Ask, in one message, for the filled workbook's path, unless it is the run folder's own `questionnaire_<Org>.xlsx`.
If the teams filled separate copies, the user combines them into one workbook by hand first; nothing here merges
copies.

## 3 — Check
`.venv/bin/python ./scripts/check_answers.py <run_dir> [--xlsx <path>]`
- Exit 1: say the error line and stop.
- **Not ready to score** (some rows without a valid Status): tell the user the summary line and that `follow_up.md`
  lists, per team, the rows to complete; they send each team its section, and run `/score <run_dir>` again when the
  answers are back. Stop.
- **Ready to score** (`filled_questionnaire_<Org>.xlsx` saved): go on.

## 4 — Score
`.venv/bin/python ./scripts/score.py <run_dir>`
- Exit 1: say the error line and stop.

## 5 — Review
Tell the user the summary line and the files: the two `*_self_rated_draft.xlsx` profiles and `score_note.md` (the
rows lowered and the level 4 claims to review). Ask them to review the drafts (they may edit them) and say when they
are OK.

## 6 — Accept
On their OK: `.venv/bin/python ./scripts/score.py <run_dir> --accept`
- Exit 1: say the error line and stop.

## 7 — Reports
Tell the user the summary line (the final profiles are saved) and ask whether to write the reports now. On yes:
`/report <run_dir>` (Skill tool). On no: end with one line, that `/report <run_dir>` writes them later.
