# Prefilling the questionnaire

Covers: `.claude/commands/ai-inputs.md`, `scripts/ai_inputs.py`, `.claude/commands/prefill.md`, `scripts/prefill.py`

Stage 2, before people fill the workbook: the client's SoA and answers that let a script prefill parts of it. What the
AI inputs are: [AI RMF model](AI-RMF-model.md), "The AI inputs"; how the SoA is read and what lands on a CSF row:
[CSF track](CSF-track.md), "The SoA". Each step is run with a Claude command or as Python steps, from the repo root,
on the run folder `runs/<Org>_<date>`.

## The AI inputs
With Claude: `/ai-inputs runs/<Org>_<date>`.

With Python:

```bash
.venv/bin/python ./scripts/ai_inputs.py menu runs/<Org>_<date>
```
It prints the numbered questions, worded for the organisation, and the line to run with your numbers:

```bash
.venv/bin/python ./scripts/ai_inputs.py write runs/<Org>_<date> --policy N --accountability N --risk N --data-exposure N --security N
```
It saves `ai_inputs_<org>.json` in the run folder. With AI in use none or unsure there is nothing to answer.

## The SoA and the prefill
With Claude: `/prefill runs/<Org>_<date>` (it asks for the SoA file).

With Python:

```bash
.venv/bin/python ./scripts/read_soa.py runs/<Org>_<date> <soa file>
.venv/bin/python ./scripts/prefill.py runs/<Org>_<date>
```
The first reads the SoA (skip it with no SoA); the second fills the blank How you do it, Who does it and Evidence cells
of the CSF rows in `questionnaire_<org>.xlsx`, light blue, and writes `prefill_note.md`: check both before the
workbook goes to people. Status is never filled. To prefill again from a new SoA, rewrite the CSF sheet first
(`/csf-questionnaire`), as the prefill writes only blank cells.
