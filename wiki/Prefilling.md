# Prefilling the questionnaire

Covers: `.claude/commands/prefill.md`, `scripts/prefill.py`, `data/common/prefill_rules.json` (`columns`, `shading`,
`csf`)

After people fill the workbook: [Checking the answers](Checking-the-answers.md).

Stage 2, before people fill the workbook. Run on the run folder `runs/<Org>_<date>`, from the repo root.

## What is prefilled
| What | Rows | When |
|---|---|---|
| Suggested team: who usually answers the row, lead team first | every row of every sheet | always; written with the questionnaire (`suggested_teams.json`), not by the prefill |
| From the client's ISO 27001 SoA: the row's Annex A controls in How you do it, their owners in Who does it, their evidence in Evidence | CSF rows, through NIST's crosswalk ([CSF track](CSF-track.md), "The SoA") | only when an SoA was read (`read_soa.py`) |

Nothing else: without an SoA, `prefill.py` fills nothing and says so in `prefill_note.md`.

How you do it lists the row's controls gaps first, one line each: unclear status, Not implemented, Planned, Partial
("A.5.15 (Partial): how it is implemented"), then the Implemented ones together on one line ("A.5.1, A.8.2
(Implemented)"), then not applicable ones with the SoA's reason. A row mapped only to clauses 4 to 10 says it is
covered by the certification. Wording: `prefill_rules.json` `csf`.

Only blank How you do it, Who does it and Evidence cells are written, shaded light blue, to check; Status and every
other column never (a data check fails if `prefill_rules.json` names any other column). The Read me says so.
`prefill_note.md` lists every row, column and source for a person to check before the workbook goes out.
`prefill_cells.json` records what was written, `{sheet: {row id: {column header: text}}}`: scoring reads it, so
evidence that is only the SoA's text the prefill put there does not count for level 3 ([Scoring](Scoring.md)).

The prefill writes only blank cells, so running it again changes nothing. To prefill again (a new SoA), rewrite the
CSF sheet first (`/csf-questionnaire`).

Questionnaires prefilled before 2026-12-11 also hold grey italic prompts from the client's answers ("In brief: ...");
checking and scoring still count a How you do it holding only a prompt as blank (`prefill_rules.json`
`shading.prompt_starts`).

## Run it
With Claude: `/prefill runs/<Org>_<date>`. It asks for the SoA file, then prefills.

With Python, with an SoA (which files it reads: `read_soa.py --help`):

```bash
.venv/bin/python ./scripts/read_soa.py runs/<Org>_<date> <soa file>
```
Then:

```bash
.venv/bin/python ./scripts/prefill.py runs/<Org>_<date>
```
