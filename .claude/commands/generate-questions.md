# /generate-questions

Makes one client's questionnaire (`questionnaire_<org>.xlsx`: CSF, AI RMF and External AI sheets).
No argument. Steps: intake → bank age check → `/csf-questionnaire` → `/ai-questionnaire`. Never builds a bank.
Every step is a script: the same run is also done as Python steps (`wiki/Making-a-questionnaire.md`, "With Python").
Do not read the client's intake files or the workbook: report the scripts' summary lines.

Tools: Bash, Read, Skill. Working directory: repo root. Say little: the script summary lines, and anything you need
from the user.

## 1 — Intake (numbers, asked once)
`.venv/bin/python ./scripts/intake.py menu` prints every numbered menu. Ask the organisation name (free text), then
each menu one at a time, in order, and take the number(s) typed. Ask "Do you build AI, use AI, or both?", "How do you
use AI?" and "What does your AI include?" only if AI in use is option 2, and the two producer follow-ups only if the
role is Build or Both (the menu says so); the two "How / What" menus may be left blank. If the user asks what an option
means, answer from `data/ai/ai_areas.json` (each area's name, scope and AI threat) and `data/ai/question_rules.json`
(roles, and `producer_flags` for the producer details). Then:

```bash
.venv/bin/python ./scripts/intake.py write --org "<name>" --sector N --certs "N N" --data-sensitivity N --ai-in-use N \
    [--role N [--built-on-existing-model N --given-to-others N] --ai-usage "N N" --ai-components "N N"] --ai-energy N
```

- Exit 1: ask the user again for the questions it names only. If it says the run folder already has an intake, ask
  whether to replace it and add `--replace` (the old drafts are then stale).
- It prints the run folder (`runs/<Org>_<date>`): use it for every later step. `<org>` in file names is the folder
  name without its date.

## 2 — Bank age check
`.venv/bin/python ./scripts/check_bank_age.py --run <run_dir>`
- Exit 0: go on.
- Exit 1: **stop.** Show its lines and tell the user to run the command each names (`/build-csf-bank`,
  `/build-ai-bank`), then `/generate-questions` again. Never build a bank here.

## 3 — CSF sheet
`/csf-questionnaire <run_dir>` (Skill tool).

## 4 — AI sheets
`/ai-questionnaire <run_dir>` (Skill tool).

## Done
Close in a friendly way, short, numbers from the summary lines:
1. **What is ready:** `runs/<Org>_<date>/questionnaire_<org>.xlsx`, the rows on the CSF, AI RMF and External AI sheets,
   and whether the AI systems sheet is included.
2. **Next steps,** numbered for the user to pick:
   1. Open and review the questionnaire (offer to explain any sheet, column or question).
   2. Send it to the control owners: they can filter on "Who does it (team)"; the Read me explains every column.
   3. Generate a questionnaire for another organisation.
   4. Exit.
3. **When the answers come back:** keep the filled-in file in the run folder, with the ISO 27001 SoA if held (Stage 2
   reads it as evidence). Stage 2 (answers → maturity profiles) is not built yet: say so plainly.

Then ask which option. On exit, end with one line: where the questionnaire is.
