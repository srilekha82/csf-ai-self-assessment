# /ai-mapping

Says what the AI RMF mapping needs, has it drafted and checked by its harness, and records that you accept it (rarely
redone). Argument: an AI area id, or none. How it works: `wiki/Harnesses.md`, "The AI RMF mapping harness" (read only if
the user asks).

Tools: Bash, Read, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- **Review sheets** (`data/ai/authoring/*.xlsx`): when the user says a sheet is saved, import it (step 2 names how) and
  show what it reports. Never edit a review sheet or the JSON behind it yourself.

## 1 — What needs doing
`.venv/bin/python ./scripts/check_freshness.py --ai-bank`: read its `parse`, `ai areas` and `mapping` lines.
- `parse` not current: `.venv/bin/python ./scripts/parse_ai_rmf_sources.py` (`sources: missing`: point to
  `data/ai/source/README.md` and stop).
- `ai areas` edited but not imported: ask the user whether `ai_areas.xlsx` is finished, then
  `.venv/bin/python ./scripts/sheet_io.py import ai_areas`.
- Rules or another area's row changed: `.venv/bin/python ./scripts/record_bank.py ai-revalidate`; it names the areas to
  re-draft.

## 2 — Draft and review
- **Areas to draft:** follow `/harness ai_rmf_mapping`, with `--missing` (a new area, or one whose own row changed) or
  the items the user names (`--ids "agent MAP" "agent MEASURE" "agent MANAGE"`: one item is one area in one function).
  Every change waits for the user in `data/ai/authoring/review_ai_rmf_mapping.xlsx`.
  The evaluator only advises (its exam has not passed): give its findings as advice, never as a decision.
- **When their decisions are imported** and an area's own row had changed:
  `.venv/bin/python ./scripts/record_bank.py ai-revalidate --checked <area> ...`.
- **A change the user makes directly** goes in `data/ai/authoring/mapping.xlsx` (every row of every area):
  `.venv/bin/python ./scripts/sheet_io.py export mapping`, they edit and save, then `import mapping`.

## 3 — Accept
When nothing waits for review and the user says the mapping is good:
`.venv/bin/python ./scripts/record_bank.py ai-accept-mapping --note "<what the user said>"` (it refuses while anything
needs a person), then `.venv/bin/python ./scripts/sheet_io.py export mapping`.
