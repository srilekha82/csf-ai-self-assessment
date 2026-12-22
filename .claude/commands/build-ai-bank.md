# /build-ai-bank

Builds or refreshes the two AI RMF question banks and the External AI bank, from an accepted mapping.
No argument. How it works: `wiki/Building-the-AI-banks.md` (read only if the user asks).

Tools: Bash, Read, Write, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- Agents hand every result in through `scripts/record_bank.py`; never parse, validate or store anything inline.
- Pass subagents paths, not content. Every writer and evaluator is a fresh subagent; an evaluator never sees the
  writer's prompt.
- `<model id>` in record commands: the model id of the agent that produced the file.
- Temporary files go in `data/ai/bank_build/work/`; delete that folder at the end.
- **Review sheets** (`data/ai/authoring/*.xlsx`): when the user says a sheet is saved, run
  `.venv/bin/python ./scripts/sheet_io.py import <sheet>` and show what it reports. Never edit a review sheet or the
  JSON behind it yourself.

Regression check only (the user asks for it): `.venv/bin/python ./scripts/record_bank.py ai-check`, report, stop.

## Step 1 — Freshness gate
`.venv/bin/python ./scripts/check_freshness.py --ai-bank` (one line per stage: current, missing, stale, incomplete).
- Exit 0: `.venv/bin/python ./scripts/record_bank.py ai-confirm-current`, tell the user, stop (unless they ask to
  force a rebuild).
- `sources: missing ...`: point to `data/ai/source/README.md` and stop.
- Otherwise: tell the user which stages you will run, then do only those, in the order below (a stale stage makes
  the ones after it stale too).

## Step 2 — Mapping
The gate's `mapping` line:
- `accepted`: go on.
- `to recheck` and nothing else: `.venv/bin/python ./scripts/record_bank.py ai-revalidate`. No problems: go on;
  otherwise stop as below.
- Anything else: **stop.** Tell the user to run `/ai-mapping <the areas the line names>`, review and accept it, then
  `/build-ai-bank` again.

## Step 3 — Parse the sources
`.venv/bin/python ./scripts/parse_ai_rmf_sources.py` (`--force` only to read the Playbook again, e.g. after its `record_count` in `data/metadata.json` was edited).

## Step 4 — Questions (only when a bank line is `missing` or `incomplete`)
Follow `/harness ai_rmf_questions` with `--missing` (new subcategories, and those whose mapping rows changed), or the
subcategories the user names. Drafts that pass are stored; list for the user what was dropped or changed in meaning. What
still fails waits in `data/ai/authoring/review_ai_rmf_questions.xlsx`. After their decisions are imported:
1. `.venv/bin/python ./scripts/sheet_io.py export area_questions` and `... export foundation_questions` (the sheets for
   changes the user makes directly). If one refuses, ask whether it is finished, import it, then export.
2. The questionnaire rows built from changed questions: the review sheet names them. Offer
   `/harness questionnaire_rows <ids>`; they are the user's, so it needs their OK (`--replace-human`).
3. `.venv/bin/python ./scripts/check_freshness.py --ai-bank`: `bank foundation` and `bank areas` must be `current`;
   `incomplete` names what is left.

## Step 5 — External AI questions (only when the `bank external` line is not current)
Threats are the user's (`questions_external.xlsx`); agents write only questions. If the gate names subcategories,
use the `--ids` it names (or `--all`); otherwise `--missing`.
1. `.venv/bin/python ./scripts/prepare_ai_bank.py external (--missing | --ids ... | --all)` → `work/batch_external.json`.
2. **Generator:** `prompts/ai_external_question_generator.md` with the batch → `work/external_gen1.json`.
3. **Evaluator:** `prompts/ai_external_question_evaluator.md` with the batch and gen1 → `work/external_eval1.json`.
4. Only if eval1 fails anything: revise and check once more (→ `external_gen2.json`, `external_eval2.json`).
5. Record (if a command lists problems, send them back: evaluator file problems to the evaluator, question problems to the
   generator, and record again):
   ```bash
   .venv/bin/python ./scripts/record_bank.py ai-assemble --gen1 data/ai/bank_build/work/external_gen1.json \
       --eval1 data/ai/bank_build/work/external_eval1.json [--gen2 ... --eval2 ...] --out data/ai/bank_build/work/external_record.json
   .venv/bin/python ./scripts/record_bank.py ai-external data/ai/bank_build/work/external_record.json \
       --model <generator model id> --session "evaluator=<evaluator model id>"
   ```
   A subcategory the user decided is refused: leave it out, or `--replace-human` only if the user agreed.
6. `.venv/bin/python ./scripts/sheet_io.py export external_questions`; point the user to
   `data/ai/authoring/questions_external.xlsx` for what needs review.

## Step 6 — Report
What was rebuilt or skipped, the counts (passed, needs human review), and what is left. List each subcategory that
needs human review with its reason (read the bank file only for those).
