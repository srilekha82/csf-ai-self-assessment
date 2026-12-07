# Making a questionnaire

Covers: `.claude/commands/generate-questions.md`, `.claude/commands/csf-questionnaire.md`,
`.claude/commands/ai-questionnaire.md`, `scripts/intake.py`, `scripts/check_bank_age.py`, `scripts/compute_scope.py`,
`scripts/pick_questions.py`, `scripts/write_questionnaire.py`

How one client run goes, from intake to `questionnaire_<org>.xlsx`. What the file contains: [The questionnaire](The-questionnaire.md).

## The flow
_To fill: Mermaid diagram (intake → bank age check → CSF sheet, AI RMF sheet, External AI sheet → one workbook).
Colour key: [Architecture](Architecture.md)._

## The steps
_To fill: one line per step → its command or script header. No detail repeated here._

## Redoing one sheet
_To fill: `/csf-questionnaire`, `/ai-questionnaire` on an existing run folder._

## What lands in the run folder
_To fill: one line per file group (intake, scope, drafts, rows, bank snapshots, workbook, audit.jsonl)._
