# Running a client end to end

Covers: the order of a client run (each step's detail is on its own page), `scripts/run.py`, `data/common/run_steps.json`

One client, from intake to reports. With Claude you run four commands, in order: `/generate-questions`, `/prefill`,
`/score` and `/report`; the checking of answers is a step inside `/score`. If teams fill separate copies, combine them into one workbook by hand before `/score`. Every step is a script that the
command runs, so the Python column does the same. `<run>` is `runs/<Org>_<date>`, printed by the intake. The run folder holds client data: never commit it.

| # | Step | With Claude | With Python (`P=.venv/bin/python`, from the repo root) | Detail |
|---|---|---|---|---|
| 1 | Intake and questionnaire | `/generate-questions` | `$P ./scripts/intake.py menu`, then `intake.py write …`, then the sheet steps | [Making a questionnaire](Making-a-questionnaire.md#with-python) |
| 2 | SoA, prefill | `/prefill <run>` | `run.py read-soa <run> <soa file>`, `prefill.py <run>` | [Prefilling](Prefilling.md) |
| 3 | Send to the teams | | Each team filters on "Suggested team"; the Read me explains every column | [The questionnaire](The-questionnaire.md) |
| 4 | Check, list what is missing | `/score <run>` (asks for the filled workbook) | `run.py check <run> [--xlsx <path>]` | [Checking the answers](Checking-the-answers.md) |
| 5 | Follow up | | Send each team its part of `follow_up.md`; run `/score` again (step 4) until every Status is valid | [Checking the answers](Checking-the-answers.md) |
| 6 | Score into two draft profiles | (`/score`, once the check passes) | `score.py <run>` | [Scoring](Scoring.md) |
| 7 | Review the drafts, then accept | (`/score` asks you) | `score.py <run> --accept` | [Scoring](Scoring.md) |
| 8 | Reports: hub, heatmaps, roadmap | (`/score` offers it) or `/report <run>` | `report.py <run>` | [Reports](Reports.md) |

## With run.py
One command walks the same steps, runs each script in order and stops where a person acts (filling, follow-up,
review). It asks the intake questions one at a time, then for the SoA; the step list and its wording are in
`data/common/run_steps.json`.

```bash
.venv/bin/python ./scripts/run.py new
```
```bash
.venv/bin/python ./scripts/run.py status runs/<Org>_<date>
```
```bash
.venv/bin/python ./scripts/run.py next runs/<Org>_<date> --answered
```
```bash
.venv/bin/python ./scripts/run.py accept runs/<Org>_<date>
```
```bash
.venv/bin/python ./scripts/run.py check-update
```

- `new` takes the `intake.py write` options too (no questions then; `--org X` or `--org=X`), `--runs-dir`, and
  `--soa FILE` or `--no-soa`.
- **Without a terminal** (a script, CI): give `new` the intake answers as options (it refuses without them) and
  `--soa FILE` or `--no-soa`; with neither it stops at the SoA step and names both.
- Making the questionnaire prints the version and the questions' build date; the report's hub shows them too. When the
  questions are past their age limit, the run stops, or warns and asks whether to check for a newer version or carry on
  (without a terminal it carries on): [Making a questionnaire](Making-a-questionnaire.md#how-old-the-questions-may-be).
- `status` shows each step: done, next, waiting for you, out of date (an input changed after it: redo), skipped
  (no SoA). "Changed" is by hash, from the run's `audit.jsonl`, so copying a run folder does not mark its steps out of
  date; a step with no audit line is compared by file time.
- A step's script that fails stops `run.py` with the script's own message; `run.py`'s audit line records the stop as
  an error.
- `next` runs from the first open step: `--soa FILE` or `--no-soa`; `--answered` (the run folder's questionnaire is
  filled; copies combined into it by hand) lets it check the answers and score. It never accepts.
- `read-soa <run> <soa file>` and `check <run> [--xlsx FILE]` do only that step, with the [local model](Local-model.md)
  when one is set, else (or when it fails) with the scripts alone.
- `accept` runs only once the drafts are the next step: it accepts them and writes the reports.
- `check-update` asks GitHub for the latest version number and says whether it is newer; offline it shows the releases
  page's address. It sends nothing about you or a run, and is the only command that uses the network.

**Redoing a step.** Re-run it; a later step refuses input that changed after it was made (accept refuses drafts
whose answers changed; the report refuses profiles changed after accept). A new intake on the same folder
(`intake.py write --replace`) moves every later file into `superseded_<time>/`.

**What you get:** in `<run>`, the filled questionnaire, `csf_profile_<Org>_self_rated.xlsx` and
`ai_rmf_profile_<Org>_self_rated.xlsx`, and `report/` (open `hub_<Org>_self_rated.html`). Every step appends to the
run's `audit.jsonl` ([Audit and traceability](Audit-and-traceability.md)).
