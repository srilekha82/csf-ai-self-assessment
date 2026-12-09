# /report

Writes the reports of one client run: the hub page, the CSF 2.0 report and the AI RMF 1.0 report, from the two final
profiles. Argument: the run folder (`runs/<Org>_<date>`).

Tools: Bash. Working directory: repo root. Say little: the script summary line, and anything you need from the user.

## 1 — Run folder
No folder given: `ls runs/` and ask which.

## 2 — Reports
`.venv/bin/python ./scripts/report.py <run_dir>`
- Exit 1 "accept the profiles first": the final profiles are missing; tell the user to review the drafts and accept
  them (`/score <run_dir>`), and stop.

## Done
Tell the user the summary line and where the pages are: `<run_dir>/report/`, starting from
`hub_<Org>_self_rated.html` (it links to both reports and both Excel profiles).
