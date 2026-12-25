# csf-ai-self-assessment

The assessment pipeline for a client: Stage 1, one questionnaire (CSF 2.0, AI RMF 1.0 and External AI sheets); Stage
2, the answers scored into two self-rated profiles; Stage 3, the reports. The wiki
(`wiki/`, published to the GitHub wiki) has the design, flows and file layout. **Before changing a script, prompt, command or data file, or adding a stage, read
`DESIGN_RULES.md`.** You do not need it to run the flows below. A new agent step hands its output to a record
script that uses `audit.record_agent_output` (it keeps the latest judgement record); a new script uses `audit.begin`/`finish`.

A client run is scripts only, never an agent (`DESIGN_RULES.md`, Two kinds of use); the one exception is the packaged
local model, which only `scripts/local_model.py` may start (`wiki/Local-model.md`). When you run a client step for a
user, report the scripts' summary lines; do not read the client's intake, SoA or answers unless the user asks.

## Running
- Always use the venv: `.venv/bin/python ./scripts/<script>.py` (create: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`). Run from the repo root.
- Unit tests (every change; they must pass): `.venv/bin/python -m unittest discover -s tests` (`test_*.py`; their own
  inputs, stores redirected to a temp dir; keep it that way). They read frozen copies of the rule files, so changing
  the real data does not break them: every rule and decision file, in `tests/fixtures/rules/` (laid out like
  `data/`; every test module imports `tests/frozen_rules.py` first; it covers the scripts the tests start too).
- Data checks (the committed banks and data files; at the end-to-end run, after a rebuild):
  `.venv/bin/python -m unittest discover -s tests -p "check_*.py"`.

## What to run
A client run is four commands, in order; the user runs only these, and the checking of answers is a step inside
`/score`, never something to ask the user to run:
- **Generate questions (Stage 1):** `/generate-questions` (one numbered intake, CSF + AI RMF + External AI, one
  `questionnaire_<org>.xlsx`). Its parts, `/csf-questionnaire` (CSF sheet) and `/ai-questionnaire` (AI RMF and
  External AI sheets), also redo one part on an existing run folder.
- **Before people fill it (Stage 2):** `/prefill <run_dir>` (the ISO 27001 SoA, if held, then the prefill; it ends by
  telling the user to run `/score` once the teams have filled it).
- **After people fill it (Stage 2):** `/score <run_dir>` (asks for the filled workbook; copies teams filled are
  combined into one by hand first; checks the answers: rows to complete, per team, in `follow_up.md`; when ready, the
  two self-rated profiles as drafts to review; on the user's OK, `--accept`; then offers `/report`).
- **Reports (Stage 3):** `/report <run_dir>` (from the accepted profiles: the hub page, one report per framework with
  heatmap and roadmap, in `<run_dir>/report/`).

Maintainer and other commands:
- **Build or refresh the AI banks (AI RMF and External AI):** `/build-ai-bank` (it needs the AI mapping accepted:
  `/ai-mapping` drafts it and you review and accept it, rarely redone). CSF banks: `/build-csf-bank`.
- **A whole client run, step by step:** `wiki/Running-a-client.md`; as one command, `scripts/run.py` (`new`, `status`, `next`,
  `accept`).
- **Questions about how something works or what a term means:** `/how-to` (the "I want to…" table of `wiki/Home.md`, then
  only the one page that answers; never the whole wiki). `/how-to` alone lists what you can do.
- **Has the wiki drifted from the code?** `/docs-check` (reports only).
- **The same client run as Python steps:** `wiki/Making-a-questionnaire.md`, "With Python".
- **Choose or test the local model:** `scripts/model_exam.py` (`wiki/Local-model.md`). **Build the package for people who
  only run the tool:** `scripts/build_package.py` (`wiki/Package.md`).
- **An agent harness (draft, check, review what fails), e.g. the AI RMF rows:** `/harness <name> [items]`
  (`scripts/harness.py list`); measure its evaluator on the eval set: `/harness-eval <name>` (`wiki/Harnesses.md`).
  With any model, from the shell: `scripts/harness_driver.py` (`wiki/Harnesses.md`, With any model).
- **The roadmap's dependency tree (what comes first):** `/dependencies <items>` has links redrafted by their
  harness for you to review (rarely redone).

## Never
- Commit `runs/` or copy it into `data/`: it holds client data.
- Commit a source, or text parsed from it, whose licence does not allow sharing it. The committed sources are NIST's
  (US government works) and CSET's (MIT and Apache 2.0).
