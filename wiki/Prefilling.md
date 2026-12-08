# Prefilling the questionnaire

Covers: `.claude/commands/prefill.md`, `.claude/commands/ai-inputs.md`, `scripts/prefill.py`, `scripts/ai_inputs.py`,
`data/common/prefill_rules.json` (`columns`, `shading`, `nudges`)

Stage 2, before people fill the workbook: a script puts what the client has already written or said on the rows it is
about, so each team starts from it. Run on the run folder `runs/<Org>_<date>`, from the repo root.

## What is prefilled
Only blank How you do it, Who does it and Evidence cells; Status and every other column never (a data check fails if
`prefill_rules.json` names any other column). Each cell written is shaded light blue, and the Read me tells the client
to check them and to replace a nudge with their answer; `prefill_note.md` in the run folder lists every row, column
and source, for a person to check before the workbook goes out.

| From | Rows | Goes in |
|---|---|---|
| The ISO 27001 SoA, if one was read | CSF rows, through NIST's crosswalk ([CSF track](CSF-track.md), "The SoA") | How you do it, Who does it, Evidence |
| The AI inputs (AI in use only; [AI RMF model](AI-RMF-model.md), "The AI inputs") | The AI RMF and External AI rows each answer is about | A short nudge in How you do it; accountability also fills Who does it on GOVERN 2.1 and 2.3 (IT or security, or AI owner or AI committee) |
| Business criticality (intake) | CSF recovery and resilience rows | A nudge in How you do it |
| Data sensitivity (intake), AI in use none or unsure | Four shadow-AI rows of the AI RMF sheet | A nudge in How you do it |

What a nudge is: [Glossary](Glossary.md). The rows and texts are the `nudges` list in `prefill_rules.json`: a row or
a wording is changed there, not in code ([Making changes](Making-changes.md), "Changing the prefill"). Every prefilled cell is a starting point: people keep, change or replace it. A document wins: where the SoA
fills a cell, no nudge is added to it; a nudge fills only a cell no document filled.

The prefill writes only blank cells, so running it again changes nothing. To prefill again (a new SoA, other
answers), rewrite the sheets first (`/csf-questionnaire`, `/ai-questionnaire`).

## Run it
With Claude: `/prefill runs/<Org>_<date>`. It asks the AI inputs (`/ai-inputs`, also run alone to redo them) and
for the SoA file, then prefills.

With Python:

```bash
.venv/bin/python ./scripts/ai_inputs.py menu runs/<Org>_<date>
```
It prints the numbered AI questions, worded for the organisation, and the line to run with your numbers:

```bash
.venv/bin/python ./scripts/ai_inputs.py write runs/<Org>_<date> --policy N --accountability N --risk N \
    --data-exposure N --security N
```
With AI in use none or unsure there is nothing to answer. Then, with an SoA (which files it reads:
`read_soa.py --help`):

```bash
.venv/bin/python ./scripts/read_soa.py runs/<Org>_<date> <soa file>
```
And last:

```bash
.venv/bin/python ./scripts/prefill.py runs/<Org>_<date>
```
