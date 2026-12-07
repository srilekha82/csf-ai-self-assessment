# Review sheets

Covers: `scripts/sheet_io.py`, `data/common/sheet_specs.json`, `data/ai/authoring/`

For the maintainer: reviewing and editing the AI areas, the mapping and the AI banks in Excel instead of JSON.

## The sheets
All in `data/ai/authoring/`. Columns and allowed values: `data/common/sheet_specs.json`.

| Sheet | File | One line per | Notes |
|---|---|---|---|
| `ai_areas` | `ai_areas.xlsx` | AI area (Usage and Components tabs) | The spreadsheet is the decision; `ai_areas.json` is made from it |
| `mapping` | `mapping.xlsx` | Mapping row, plus each subcategory the evaluator says is missing | Status `needs_human_review` flags what the evaluator failed, with its note; a Coverage sheet shows every subcategory against every area |
| `foundation_questions` | `questions_foundation.xlsx` | Foundation question | Asked of, producer flag, needs AI areas, evidence prompt, status |
| `area_questions` | `questions_areas.xlsx` | Area question | Areas covered, asked of, producer flag, evidence prompt, status |
| `external_questions` | `questions_external.xlsx` | External AI question | Threat and impact (your decision), question, evidence prompt, CIS safeguards, status |

## Export, edit, import
```bash
.venv/bin/python ./scripts/sheet_io.py export <sheet>
# edit and save in Excel
.venv/bin/python ./scripts/sheet_io.py import <sheet>
```
- **Import checks the whole sheet** with the same checks as agent output; anything wrong is listed and nothing
  changes.
- **Export refuses** to overwrite a sheet with edits never imported (and, for `ai_areas`, at all) unless `--force`.
- Scripts never read the spreadsheets, only the JSON. The freshness check shows a sheet edited but not imported.
- In a build, Claude runs import after you say the sheet is saved; it never edits a review sheet itself.

## Decided by a person
A line you change is stored as `decided_by: human`. A later agent run does not overwrite it unless you agree
(`--replace-human`). After the mapping changes it must be accepted again (`record_bank.py ai-accept-mapping`).
