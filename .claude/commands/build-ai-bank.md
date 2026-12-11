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
**Pilot or full.** The gate's `pilot` line not `accepted`: pilot. Propose about 6 subcategories and wait for the user's
yes: GOVERN 1.2 and GOVERN 1.6 (foundation); one area subcategory with many areas (e.g. MEASURE 2.8); one with a
producer detail; one MAP subcategory on usage areas. Otherwise full: one batch per AI RMF function with `--missing`, or
`--ids` for the subcategories the gate lists as changed.

Per batch (`<b>` = `foundation` or `areas`, `<t>` = batch tag):
1. `.venv/bin/python ./scripts/prepare_ai_bank.py batch <b> (--ids ... | --function <F> --missing) --tag <t>`
   → `work/batch_<b>_<t>.json`.
2. **Generator:** `prompts/ai_rmf_question_generator.md` with the batch → `work/<t>_gen1.json`.
3. **Evaluator:** `prompts/ai_rmf_question_evaluator.md` with the batch and gen1 → `work/<t>_eval1.json`.
4. Only if eval1 fails anything: a generator revises the failing subcategories (batch, gen1, eval1 → `gen2`), an
   evaluator checks it (batch, gen1, eval1, gen2 → `eval2`). Two turns at most.
5. Record; if a command lists problems, send them back (evaluator file problems to the evaluator, question problems to
   the generator) and record again:
   ```bash
   .venv/bin/python ./scripts/record_bank.py ai-assemble --gen1 data/ai/bank_build/work/<t>_gen1.json \
       --eval1 data/ai/bank_build/work/<t>_eval1.json [--gen2 ... --eval2 ...] --out data/ai/bank_build/work/<t>_record.json
   .venv/bin/python ./scripts/record_bank.py ai-questions <b> data/ai/bank_build/work/<t>_record.json \
       --model <generator model id> --session "evaluator=<evaluator model id>"
   ```
   A subcategory the user decided in the review sheet is refused: leave it out, or add `--replace-human` only if the
   user agreed.
6. `.venv/bin/python ./scripts/sheet_io.py export area_questions` (or `foundation_questions`). If it refuses, ask the
   user whether the sheet is finished, import it, then export.

**After a pilot: stop.** Report turn 1 and turn 2 passes and what needs human review; show 2 or 3 passing questions
(one shared) and the failures. Point the user to `data/ai/authoring/questions_areas.xlsx` and
`questions_foundation.xlsx`. When the user says the pilot is good:
`.venv/bin/python ./scripts/record_bank.py ai-accept-pilot --note "<what the user said>"`.

**After a full run:** show the user 5 random passing subcategories to spot-check.

## Step 5 — Complete?
`.venv/bin/python ./scripts/check_freshness.py --ai-bank`: `bank foundation` and `bank areas` must be `current`;
`incomplete` names what is left: back to Step 4 for those.

### Step 5b — Evidence lines (only questions without one)
Per bank (`foundation`, then `areas`):
1. `.venv/bin/python ./scripts/prepare_ai_bank.py evidence <b>` → `work/evidence_input_<b>.json` (0: nothing to do).
2. **Writer:** `prompts/ai_rmf_evidence_writer.md` with the input → `work/evidence_<b>.json` (split the area bank by
   function if the input is large).
3. **Evaluator:** `prompts/ai_rmf_evidence_evaluator.md` with the input and the writer's file →
   `work/evidence_<b>_eval.json`.
4. `.venv/bin/python ./scripts/record_bank.py ai-evidence <b> data/ai/bank_build/work/evidence_<b>.json \
   --review data/ai/bank_build/work/evidence_<b>_eval.json --model <writer model id> --session "evaluator=<model id>"`.
   One pass, no revision. Then export the bank's review sheet.

## Step 6 — External AI questions (only when the `bank external` line is not current)
Threats are the user's (`questions_external.xlsx`); agents write only questions. If the gate names subcategories,
use the `--ids` it names (or `--all`); otherwise `--missing`.
1. `.venv/bin/python ./scripts/prepare_ai_bank.py external (--missing | --ids ... | --all)` → `work/batch_external.json`.
2. **Generator:** `prompts/ai_external_question_generator.md` with the batch → `work/external_gen1.json`.
3. **Evaluator:** `prompts/ai_external_question_evaluator.md` with the batch and gen1 → `work/external_eval1.json`.
4. Only if eval1 fails anything: revise and check once more (→ `external_gen2.json`, `external_eval2.json`).
5. Record (send problems back as in Step 4):
   ```bash
   .venv/bin/python ./scripts/record_bank.py ai-assemble --kind external --gen1 data/ai/bank_build/work/external_gen1.json \
       --eval1 data/ai/bank_build/work/external_eval1.json [--gen2 ... --eval2 ...] --out data/ai/bank_build/work/external_record.json
   .venv/bin/python ./scripts/record_bank.py ai-external data/ai/bank_build/work/external_record.json \
       --model <generator model id> --session "evaluator=<evaluator model id>"
   ```
   A subcategory the user decided is refused: leave it out, or `--replace-human` only if the user agreed.
6. `.venv/bin/python ./scripts/sheet_io.py export external_questions`; point the user to
   `data/ai/authoring/questions_external.xlsx` for what needs review.

## Step 7 — Report
What was rebuilt or skipped, the counts (passed, needs human review), and what is left. List each subcategory that
needs human review with its reason (read the bank file only for those).
