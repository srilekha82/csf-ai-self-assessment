# Prefilling the questionnaire

Covers: `.claude/commands/ai-inputs.md`, `scripts/ai_inputs.py`

Stage 2, before people fill the workbook: the client's answers that let a script prefill parts of it. What the AI
inputs are: [AI RMF model](AI-RMF-model.md), "The AI inputs". Each step is run with a Claude command or as Python
steps, from the repo root, on the run folder `runs/<Org>_<date>`.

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
