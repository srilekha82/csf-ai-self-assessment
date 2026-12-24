# Prefilling the questionnaire

Covers: `.claude/commands/prefill.md`, `scripts/prefill.py`, `data/common/prefill_rules.json` (`columns`, `documents`,
`shading`, `csf`, `prefill_note`)

After people fill the workbook: [Checking the answers](Checking-the-answers.md).

Stage 2, before people fill the workbook. Run on the run folder `runs/<Org>_<date>`, from the repo root.

## What is prefilled
| What | Rows | When |
|---|---|---|
| Suggested team: who usually answers the row, lead team first | every row of every sheet | always; written with the questionnaire (`suggested_teams.json`), not by the prefill |
| From the client's ISO 27001 SoA: the row's Annex A controls in the Note, their owners in Who does it, the documents it names as evidence on the Documents sheet (Y01, Y02…: Have it? Yes, Kind left blank for the person to pick) and their IDs in Evidence | CSF full rows, and category rows (the controls of all their quick lines), through NIST's crosswalk ([CSF track](CSF-track.md), "The SoA"); quick lines and short rows get nothing | only when an SoA was read (`read_soa.py`) |
| The AI usage sheet's starter rows: Area only, one per area from the intake's AI usage answer | AI usage sheet | written with the questionnaire, not by the prefill: the one thing taken from the client's answers |

Nothing else: without an SoA, `prefill.py` fills nothing and says so in `prefill_note.md`.

The Note lists the row's controls gaps first, one line each: unclear status, Not implemented, Planned, Partial
("A.5.15 (Partial): how it is implemented"), then the Implemented ones together on one line ("A.5.1, A.8.2
(Implemented)"), then not applicable ones with the SoA's reason. A row mapped only to clauses 4 to 10 says it is
covered by the certification. Wording: `prefill_rules.json` `csf`.

Controls the [local model](Local-model.md) read stand in number order, each with the SoA's own words under its own column
names ("A.5.15 (Status: rolling out): by role"): nothing is translated.

Only blank Note, Who does it and Evidence cells (and new rows of the Documents sheet) are written, shaded light blue, to check; Status and every
other column never (a data check fails if `prefill_rules.json` names any other column). The Read me says so.
`prefill_note.md` lists every row, column and source for a person to check before the workbook goes out.
`prefill_cells.json` records what was written, `{sheet: {row id: {column header: text}}}`: scoring reads it, so
evidence that is only what the prefill put there does not count for level 3 ([Scoring](Scoring.md#the-level)). A
prefilled owner left unchanged counts as named.

The prefill writes only blank cells, so running it again changes nothing. To prefill again (a new SoA), rewrite the
CSF sheet first (`/csf-questionnaire`).

## Run it
With Claude: `/prefill runs/<Org>_<date>`. It asks for the SoA file, then prefills.

With Python, with an SoA (which files it reads without a [local model](Local-model.md): `read_soa.py --help`):

```bash
.venv/bin/python ./scripts/run.py read-soa runs/<Org>_<date> <soa file>
```
Then:

```bash
.venv/bin/python ./scripts/prefill.py runs/<Org>_<date>
```
