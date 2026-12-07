# /ai-mapping

Maps AI areas to the AI RMF subcategories that check them, for you to review and accept (rarely redone).
Argument: an AI area id, or none (the areas the gate names). How it works: `wiki/Building-the-AI-banks.md` (read only if
the user asks).

Tools: Bash, Read, Write, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- Agents hand every result in through `scripts/record_bank.py ai-mapping`; never parse, validate or store anything
  inline.
- Pass subagents paths, not content. Every drafter and evaluator is a fresh subagent; the evaluator never sees the
  drafter's prompt.
- `<model id>`: the model id of the agent that produced the file.
- Temporary files go in `data/ai/bank_build/work/`; delete that folder at the end.
- **Review sheets** (`data/ai/authoring/*.xlsx`): when the user says a sheet is saved, run
  `.venv/bin/python ./scripts/sheet_io.py import <sheet>` and show what it reports. Never edit a review sheet or the
  JSON behind it yourself.

## 1 — What needs doing
`.venv/bin/python ./scripts/check_freshness.py --ai-bank`: read its `parse`, `ai areas` and `mapping` lines.
- `parse` not current: `.venv/bin/python ./scripts/parse_ai_rmf_sources.py` (`sources: missing`: point to
  `data/ai/source/README.md` and stop).
- `ai areas` edited but not imported: ask the user whether `ai_areas.xlsx` is finished, then
  `.venv/bin/python ./scripts/sheet_io.py import ai_areas`.
- Rules or another area's row changed: `.venv/bin/python ./scripts/record_bank.py ai-revalidate`; it names the areas to
  re-draft.

## 2 — Draft each area
One at a time: the areas the gate names, or for a new mapping a pilot on the area the user names first. Area `<a>`:
1. `.venv/bin/python ./scripts/prepare_ai_bank.py mapping --area <a>` → `work/mapping_input_<a>.json`.
2. **Drafter:** `prompts/ai_rmf_mapping_drafter.md` with the input → `work/mapping_<a>_draft1.json`.
3. **Evaluator:** `prompts/ai_rmf_mapping_evaluator.md` with the input and the draft → `work/mapping_<a>_eval1.json`.
4. Only if it has `row` or `missing` findings: a drafter revises (input, draft1, eval1 → complete `draft2`), an
   evaluator checks it (→ `eval2`). Two turns at most.
5. Record the last pair; if it lists problems, send them back to the drafter and record again:
   ```bash
   .venv/bin/python ./scripts/record_bank.py ai-mapping data/ai/bank_build/work/mapping_<a>_draft<N>.json \
       --review data/ai/bank_build/work/mapping_<a>_eval<N>.json --model <drafter model id> --session "evaluator=<model id>"
   ```
6. `.venv/bin/python ./scripts/sheet_io.py export mapping`. If it refuses, ask the user whether the sheet is finished,
   import it, then export.

Then **stop** (after the pilot area, or the areas the gate named). Show the recorded rows, what the evaluator failed,
missing rows, notes and unreached subcategories, and point the user to `data/ai/authoring/mapping.xlsx`.

## 3 — Accept
When every area is recorded and reviewed and the user says the mapping is good:
`.venv/bin/python ./scripts/record_bank.py ai-accept-mapping --note "<what the user said>"` (it refuses while anything
needs a person).
