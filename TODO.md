# TODO

| # | Item | What | Days |
|---|---|---|---|
| 1 | Scoring eval set | Fictitious companies, each with a whole `truth.json`; then the ABCC sample regenerated end to end (with item 4). | – |
| 2 | Bank check and rebuild steps | Run check_freshness with the sources on your machine. After a rebuild, rows for new or changed questions: `/harness questionnaire_rows`. | 0.5–1 |
| 3 | Harnesses and eval sets | Move the dependency tree onto the shared process ([Harnesses](wiki/Harnesses.md)), with its rules file and eval set. AI RMF questions and questionnaire rows: take what `prompts/question_writing_rules.md` holds out of their rules files, trim them, and run their exams; until then a change to a shared rule is made in all three. With it: "Why it matters" of RS.CO, RC.RP and RC.CO names neither AI nor automated attacks (the category profiles harness); the report's External AI steps show the bank's `matters_more`. AI RMF questions: rebuild the eval set and run the exam again before the next prompt change (rule A16 changed after its last exam). AI RMF mapping: the evaluator has not passed its exam; run it again only with new cases. Planted cases still missing: check 7 of the category profiles, check 4 of the exposure rules. | 2–3 |
| 4 | Standalone local run and CI sample | No traceback without a terminal (--soa/--no-soa on new); a fresh-clone run on your machine; the sample company committed with expected outputs, rerun in CI | 1 |
| 5 | Documentation | Written after 1–4: the client run; which steps need no Claude; rebuilding the banks (the customisable/fixed table); scripts listed as client run vs bank building; known limitations | 1–1.5 |
| 6 | Hand-over basics and BOM | Pinned versions and Python version; bom.json (sources, banks, models, rule hashes) and an SBOM; v0.1 tag and changelog; issue templates; NOTICE after CIS; secret scanning and Dependabot | 0.5–1 |
| 7 | User-friendly client run | Keep Python only. Simplest: run.py as a guided wizard (asks each step, shows status, opens the files). Heavier: a small local web form; not needed yet. | 0.5–1 |
| 8 | Model-independent bank building | The driver: calls a model API with the existing prompts; provider and model as settings; pilot or eval set before trusting a new model | 1–2 |
| 9 | Health report (optional) | One page: sources, bank status, open review items, tests, changes since release | 1 |
| 10 | GitHub Pages | Exec cut using the sample, then share | 1–2 |

Before hand-over: 1–6, about 5–7 days. Nice to have: 7–9. Sharing: 10.

## Notes for item 10 (GitHub Pages)
For a lay reader, served from main, light to maintain. Ideas: why security matters more now (speed and scale;
preventing and managing loss, balanced against doing business); what AI changes (faster attacks and analysis, always-on
security); CSF as the foundation and how AI shifts priorities; what the tool is and is not (a self-check, not an
official assessment); the stages; a worked example (kept in the wiki's AI RMF model page until then).

## Parked
- Test data: a generator of fictitious companies (`tests/generator/`), with outputs and their `truth.json` under
  `tests/fixtures/companies/<name>/`. The pipeline never imports it.
- Proposed, not decided: reviewer overrides, a small overrides file in the run folder for priorities set by hand, kept
  across reruns.
- Unit tests for each `compute_scope.py` state (today tested end to end through `tests/check_picks.py`).
- Store review reasons in the AI banks as a list per question instead of one joined text.
- A small local model that reads free-text Evidence, advisory only: it flags a line for a person (for example "sounds
  like a record: add it to the Documents sheet") and never changes a level. Scoring counts only Document IDs.
