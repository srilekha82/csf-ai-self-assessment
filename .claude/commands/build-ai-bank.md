# /build-ai-bank

Builds or refreshes the two AI RMF question banks and the External AI bank, from an accepted mapping.
No argument. How it works: `wiki/Building-the-AI-banks.md` (read only if the user asks).

Tools: Bash, Read, Write, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- Agents hand every result in through their harness (`/harness`); never parse, validate or store anything inline.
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
2. The questionnaire rows built from changed questions: the data checks name them. Offer
   `/harness questionnaire_rows` with `--missing`; they are the user's, so it needs their OK (`--replace-human`).
3. `.venv/bin/python ./scripts/check_freshness.py --ai-bank`: `bank foundation` and `bank areas` must be `current`;
   `incomplete` names what is left.

## Step 5 — External AI questions (only when the `bank external` line is not current)
Threats are the user's (`questions_external.xlsx`); agents write only questions. Follow `/harness external_ai_questions` with
`--missing`, or the subcategories the user names. Every draft waits for the user in
`data/ai/authoring/review_external_ai_questions.xlsx`. After their decisions are imported:
1. `.venv/bin/python ./scripts/sheet_io.py export external_questions` (if it refuses, ask whether the sheet is finished, import
   it, then export).
2. The points the client ticks (`data/ai/questionnaire_rows.json` `external`) are written from these questions: propose the
   changed ones to the user, and store only what they approve, each with the `written_from` the data check prints.

## Step 6 — Report
What was rebuilt or skipped, the counts (passed, needs human review), and what is left. List each subcategory that
needs human review with its reason (read the bank file only for those).
