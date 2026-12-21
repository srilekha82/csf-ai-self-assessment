# TODO

| # | Item | What | Days |
|---|---|---|---|
| 1 | Report: priority and heatmap | *Done.* Heatmap and spider charts in the function colours (the AI RMF palette marked as our own); key points CSF first; the hub warns when one priority holds more than 60% of a framework's outcomes. Priority replaced by the scoring redesign (2026-12-18, [Scoring](wiki/Scoring.md)): the intake's worst case per impact, category profiles, exposure rules and the AI usage sheet's limits; no impact columns; justified Critical, no cap. Left: the scoring eval set (fictitious companies, each with a whole `truth.json`), then the ABCC sample regenerated end to end (with item 4). | 0 |
| 2 | Bank check and rebuild steps | Run check_freshness with the sources on your machine after the CIS removal and clean-ups; re-accept the pilot if asked. After a rebuild, rows for new or changed questions: `/harness questionnaire_rows` (item 3). Check whether the evidence-writer stage still feeds anything; if not, remove it. *Evidence-writer stage removed (it fed nothing the client sees).* | 0.5–1 |
| 3 | Harnesses and eval sets | *Started.* One process for every harness (`scripts/harness.py`, [Harnesses](wiki/Harnesses.md)): the questionnaire rows harness and its eval set (24 accepted rows, 24 with a planted mistake). Next: a full baseline eval run and calibrating the rows evaluator; then move the mapping, AI questions, External AI questions and the dependency tree onto it, each with its eval set from its judgement logs; then category profiles and exposure rules as new harnesses. The drafter's eval grows from the review decisions. | 3–5 |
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
