# Running a client end to end

Covers: the order of a client run (each step's detail is on its own page)

One client, from intake to reports. Every step is a script; the Claude command runs the same script, so use either
column. `<run>` is `runs/<Org>_<date>`, printed by the intake. The run folder holds client data: never commit it.

| # | Step | With Claude | With Python (`P=.venv/bin/python`, from the repo root) | Detail |
|---|---|---|---|---|
| 1 | Intake and questionnaire | `/generate-questions` | `$P ./scripts/intake.py menu`, then `intake.py write …`, then the sheet steps | [Making a questionnaire](Making-a-questionnaire.md#with-python) |
| 2 | Prefill questions, SoA, prefill | `/prefill <run>` | `prefill_questions.py menu/write <run> …`, `read_soa.py <run> <soa file>`, `prefill.py <run>` | [Prefilling](Prefilling.md) |
| 3 | Send to the teams | | Each team filters on "Suggested team"; the Read me explains every column | [The questionnaire](The-questionnaire.md) |
| 4 | Merge the copies, check, list what is missing | `/check-answers <run>` | `check_answers.py <run> [<copy.xlsx> …]` | [Checking the answers](Checking-the-answers.md) |
| 5 | Follow up | | Send each team its part of `follow_up.md`; repeat step 4 until every Status is valid | [Checking the answers](Checking-the-answers.md) |
| 6 | Score into two draft profiles | `/score <run>` | `score.py <run>` | [Scoring](Scoring.md) |
| 7 | Review the drafts, then accept | (asks you) | `score.py <run> --accept` | [Scoring](Scoring.md) |
| 8 | Reports: hub, heatmaps, roadmap | `/report <run>` | `report.py <run>` | [Reports](Reports.md) |

**Redoing a step.** Re-run it; a later step refuses input that changed after it was made (accept refuses drafts
whose answers changed; the report refuses profiles changed after accept). A new intake on the same folder
(`intake.py write --replace`) moves every later file into `superseded_<time>/`.

**What you get:** in `<run>`, the filled questionnaire, `csf_profile_<Org>_self_rated.xlsx` and
`ai_rmf_profile_<Org>_self_rated.xlsx`, and `report/` (open `hub_<Org>_self_rated.html`). Every step appends to the
run's `audit.jsonl` ([Audit and traceability](Audit-and-traceability.md)).
