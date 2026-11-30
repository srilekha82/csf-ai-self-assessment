# /generate-questions

Makes one questionnaire (`questionnaire.xlsx`: a CSF sheet, an AI RMF sheet and an External AI sheet) for one
organisation.

Steps: intake → check the banks are recent enough (stops and names the bank to rebuild if not) → `/csf-questionnaire`
(CSF sheet) → `/ai-questionnaire` (AI RMF and External AI sheets). It never builds a bank: that is `/build-csf-bank` and `/build-ai-bank`.

Tools: Bash, Read, Skill. Working directory: repo root. Say little: the script summary lines, and anything you need
from the user.

## 1 — Intake (numbers, asked once)
`.venv/bin/python ./scripts/intake.py menu` prints every numbered menu. Ask the user the organisation name (free text),
then each menu one at a time, in order, and take the number(s) typed. Ask "Do you build AI, use AI, or both?", "How do
you use AI?" and "What does your AI include?" only if AI in use is option 2, and the two producer follow-ups only if the
role is Build or Both (the menu says so); the two "How / What" menus may be left blank. If the user asks what an option means, answer from `data/ai/ai_areas.json`
(each AI area's name, scope and AI threat) and `data/ai/question_rules.json` (roles, and `producer_flags` for the two producer details). Then:

```bash
.venv/bin/python ./scripts/intake.py write --org "<name>" --sector N --certs "N N" --data-sensitivity N --ai-in-use N \
    [--role N [--built-on-existing-model N --given-to-others N] --ai-usage "N N" --ai-components "N N"] --ai-energy N
```

It maps the numbers to values, rejects anything not on a menu (exit 1: ask the user again for those questions only; if it
says the run folder already has an intake, ask whether to replace it and add `--replace`, knowing the old drafts are then
stale) and
prints the run folder (`runs/<Org>_<date>`) with `csf_intake.json` and `ai_intake.json` in it. Use that folder for every
later step; nothing else needs the answers repeated.

## 2 — Check the banks are recent enough
`.venv/bin/python ./scripts/check_bank_age.py --run <run_dir>`

It checks only the build date of the banks this run uses (the CSF bank of the sector, the two AI RMF banks and the
External AI bank) against
the limits in `data/metadata.json` (`question_banks`). It needs no source files.

- Exit 0: go on.
- Exit 1: a bank is missing or too old. **Stop.** Show the user its lines and tell them to run the command each line
  names (`/build-csf-bank`, `/build-ai-bank`) first, then run `/generate-questions` again. Never build or
  rebuild a bank yourself here.

## 3 — CSF questions
Run `/csf-questionnaire <run_dir>` (Skill tool). It has its own STOP for the SoA question when ISO 27001 is held: wait for
the user's answer.

## 4 — AI questions
Run `/ai-questionnaire <run_dir>` (AI RMF and External AI sheets).

## Done
Tell the user: the run folder, the counts each step printed, and that `questionnaire.xlsx` (CSF, AI RMF and External
AI sheets) is ready to send to the control owners. The answers filled into it go to Stage 2.
