# TODO

| # | Item | What | Days |
|---|---|---|---|
| 1 | Report: priority and heatmap | Split exposure (sets target) from priority (exposure adjusted by gap); AI foundation rows not set by one system; a warning when one priority dominates. Heatmap shades in NIST's colours: CSF has NIST's function colours. As far as I know NIST doesn't publish an AI RMF palette, so pick one and say it's yours. *Done: heatmap and spider charts in the function colours; key points CSF first. The AI usage sheet (10 columns), decided 2026-12-14. Priority as impact x severity, decided 2026-12-15: a measurable test per level (Critical no return; High crosses a line outside; Medium stays inside; Low nobody notices); a blank row takes its own impacts plus its sector's (the sector's weight); AI outcomes take the worst usage reaching them on their own impacts; an asset holding IP is Critical; governance borrows through the dependency tree; no sector raise or floor; blank answer Medium; no usage listed keeps the intake priority; area threats in the window; External AI at its own priority. Priority sets the target and the roadmap orders by it, then gap (no separate exposure). The hub warns when one priority holds more than 60% of a framework's outcomes. Merging the AI usage sheet from team copies: left as it is (decided 2026-12-15). Still open: the AI RMF palette (`report_style.json` says "as in NIST AI 100-1").* | 1 |
| 2 | Bank check and rebuild steps | Run check_freshness with the sources on your machine after the CIS removal and clean-ups; re-accept the pilot if asked. Write down the step after a rebuild: update questionnaire_rows.json for changed questions (or have an agent draft it, checked by check_data.py). Check whether the evidence-writer stage still feeds anything; if not, remove it. *Evidence-writer stage removed (it fed nothing the client sees).* | 0.5–1 |
| 3 | Eval set and harness review aid | 20–30 items from the pilot with an agreement score; a "Changed" column on review sheets since the last accepted version | 1–1.5 |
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
