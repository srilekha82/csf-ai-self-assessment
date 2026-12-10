# Prefilling the questionnaire

Covers: `.claude/commands/prefill.md`, `.claude/commands/prefill-questions.md`, `scripts/prefill.py`,
`scripts/prefill_questions.py`, `data/common/prefill_rules.json` (`columns`, `shading`, `nudges`, `questions`)

After people fill the workbook: [Checking the answers](Checking-the-answers.md).

Stage 2, before people fill the workbook: a script puts what the client has already written or said on the rows it is
about, so each team starts from it. Run on the run folder `runs/<Org>_<date>`, from the repo root.

## What is prefilled
Only blank How you do it, Who does it and Evidence cells; Status and every other column never (a data check fails if
`prefill_rules.json` names any other column). Two looks, and the Read me says both: what is taken from the SoA or an
answer (the SoA's lines, owners and evidence; Who does it from accountability) is shaded light blue, to check; a nudge
is a prompt in grey italic, no fill, to replace with the answer. `prefill_note.md` in the run folder lists every row,
column and source ("How (prompt)" for a prompt), for a person to check before the workbook goes out.
`prefill_cells.json` records what was written, `{sheet: {row id: {column header: text}}}`: scoring reads it, so
evidence that is only the SoA's text the prefill put there does not count for level 3 ([Scoring](Scoring.md)).

| From | Rows | Goes in |
|---|---|---|
| The ISO 27001 SoA, if one was read | CSF rows, through NIST's crosswalk ([CSF track](CSF-track.md), "The SoA") | How you do it, Who does it, Evidence |
| The prefill questions (below), every organisation | The CSF, AI RMF and External AI rows each answer is about | A prompt in How you do it; accountability also fills Who does it on GV.RR-01 and 02 (IT or Security owner) and GOVERN 2.1 and 2.3 (IT, Security owner, or AI owner or AI committee) |
| Business criticality (intake) | CSF recovery and resilience rows | A prompt in How you do it |

What a nudge is: [Glossary](Glossary.md). The rows and texts are the `nudges` list in `prefill_rules.json`: a row or
a wording is changed there, not in code ([Making changes](Making-changes.md), "Changing the prefill"). Every prefilled cell is a starting point: people keep, change or replace it. A document wins: where the SoA
fills a cell, no nudge is added to it; a nudge fills only a cell no document filled.

The prefill writes only blank cells, so running it again changes nothing. To prefill again (a new SoA, other
answers), rewrite the sheets first (`/csf-questionnaire`, `/ai-questionnaire`).

## The prefill questions
Six numbered questions, asked of every organisation after the intake (`prefill_rules.json` `questions`). Each asks
about security and adds the AI part: AI is CSF plus a wider attack surface, more speed and more analysis of data, so one
small set serves an organisation with AI in use, none or unsure. They are about practice the workbook then asks for in
detail, so a nudge is not a statement about the client: it is an instruction for what to write, chosen by the answer
("In brief: how your incident plan covers this, and how often the plan is reviewed."). Every text starts with "In
brief:" (a data check).

| Question | About |
|---|---|
| Policy | Written security rules, and whether they cover AI |
| Accountability | Someone accountable for security and for AI |
| Risk | Risk assessed before a system is used, AI included |
| Protection | Systems protected, monitored and tested, AI included |
| Incidents | A plan to respond and recover, exercised, backups restore-tested |
| Data into AI | The most sensitive data that goes into AI, or that staff could put into AI tools |

The wording follows the organisation: use, build (role build or both) or none or unsure (staff use of AI tools). The
prompts and choices: `prefill_questions.py menu`.

## Run it
With Claude: `/prefill runs/<Org>_<date>`. It asks the prefill questions (`/prefill-questions`, also run alone to redo them) and
for the SoA file, then prefills.

With Python:

```bash
.venv/bin/python ./scripts/prefill_questions.py menu runs/<Org>_<date>
```
It prints the six numbered questions, worded for the organisation, and the line to run with your numbers:

```bash
.venv/bin/python ./scripts/prefill_questions.py write runs/<Org>_<date> --policy N --accountability N --risk N \
    --protection N --incidents N --data-into-ai N
```
Then, with an SoA (which files it reads:
`read_soa.py --help`):

```bash
.venv/bin/python ./scripts/read_soa.py runs/<Org>_<date> <soa file>
```
And last:

```bash
.venv/bin/python ./scripts/prefill.py runs/<Org>_<date>
```
