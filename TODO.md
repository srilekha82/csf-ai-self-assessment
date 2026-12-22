# TODO

| # | Item | What | Days |
|---|---|---|---|
| 1 | Report: priority and heatmap | *Done.* Heatmap and spider charts in the function colours (the AI RMF palette marked as our own); key points CSF first; the hub warns when one priority holds more than 60% of a framework's outcomes. Priority replaced by the scoring redesign (2026-12-18, [Scoring](wiki/Scoring.md)): the intake's worst case per impact, category profiles, exposure rules and the AI usage sheet's limits; no impact columns; justified Critical, no cap. Left: the scoring eval set (fictitious companies, each with a whole `truth.json`), then the ABCC sample regenerated end to end (with item 4). | 0 |
| 2 | Bank check and rebuild steps | Run check_freshness with the sources on your machine after the CIS removal and clean-ups. After a rebuild, rows for new or changed questions: `/harness questionnaire_rows` (item 3). Check whether the evidence-writer stage still feeds anything; if not, remove it. *Evidence-writer stage removed (it fed nothing the client sees).* | 0.5–1 |
| 3 | Harnesses and eval sets | *Started.* One process for every harness (`scripts/harness.py`, [Harnesses](wiki/Harnesses.md)): the questionnaire rows harness and its eval set. Four eval runs with patched checks never passed the gate (false fails 11–19 of 24–28): the evaluator did not know the rules the rows were written by. So, from the design sessions: one rules file both agents read (`prompts/questionnaire_rows_rules.md`, R1–R12); must-fix vs minor in the shared verdict format (only must-fix fails); what a script can decide (word limit, ids, tags, repeats, cut short) out of the evaluator; an eval set chosen for coverage (40 cases, quick subset 16). Next: a quick eval run in a fresh session, then the full one; the 37 lines in the rows review sheet; then move the AI questions, External AI questions and the dependency tree onto it, each with its rules file and eval set. *Category profiles and exposure rules: done, as new harnesses (a planted case is still missing for profiles check 7 and exposure rules check 4).* *AI RMF mapping: done; its evaluator only advises, because its gate has not passed ([Harnesses](wiki/Harnesses.md)). The mapping changed on 22 Dec, so the areas bank is out of date (`check_freshness.py --ai-bank` names the subcategories).* *AI RMF questions: done; the evaluator passed its exam, and all 72 subcategories follow the rules (331 questions, was 362). Left: every questionnaire row built from them has to follow (`/harness questionnaire_rows`): until then the picker stops on this bank and the data checks fail. The foundation rule of A16 was loosened after the exam (up to three questions, not one main one): rebuild the eval set and run it again before the next prompt change.* The drafter's eval grows from the review decisions. | 3–5 |
| 4 | Standalone local run and CI sample | No traceback without a terminal (--soa/--no-soa on new); a fresh-clone run on your machine; the sample company committed with expected outputs, rerun in CI | 1 |
| 5 | Documentation | Written after 1–4: the client run; which steps need no Claude; rebuilding the banks (the customisable/fixed table); scripts listed as client run vs bank building; known limitations | 1–1.5 |
| 6 | Hand-over basics and BOM | Pinned versions and Python version; bom.json (sources, banks, models, rule hashes) and an SBOM; v0.1 tag and changelog; issue templates; NOTICE after CIS; secret scanning and Dependabot | 0.5–1 |
| 7 | User-friendly client run | Keep Python only. Simplest: run.py as a guided wizard (asks each step, shows status, opens the files). Heavier: a small local web form; not needed yet. | 0.5–1 |
| 8 | Model-independent bank building | The driver: calls a model API with the existing prompts; provider and model as settings; pilot or eval set before trusting a new model | 1–2 |
| 9 | Health report (optional) | One page: sources, bank status, open review items, tests, changes since release | 1 |
| 10 | GitHub Pages | Exec cut using the sample, then share | 1–2 |

Before hand-over: 1–6, about 5–7 days. Nice to have: 7–9. Sharing: 10.

## Notes for item 3 (category profiles and exposure rules)
*Done (2026-12-22): both harnesses built, in one PR, profiles first (the exposure rules are applied on top of them); how
they work: [Harnesses](wiki/Harnesses.md). Full evals passed: profiles 21 of 21 caught, 2 of 14 false fails (operations
missing on PR.AA and PR.PS, added since); exposure rules 15 of 15 caught, 0 of 10 false fails, after the person
corrected two conditions the first run found. Left: no planted case tests check 7 of the profiles or check 4 of the
exposure rules.* The design as agreed:
- **category_profiles**: one item per category, CSF or AI RMF (41), with its exceptions. The drafter gets the NIST text
  of the category and its subcategories (`csf2_core.json`, `ai_rmf_core.json`). The evaluator also sees the result as
  a client gets it: the category's highest possible priority and its priority for each typical client. Script checks:
  today's data check (allowed values, harm only for by_itself, placeholders only for protected impacts, a reason on
  every exception). Evaluator checks: impacts, directness, harm, reach, the line, exceptions, consistent across the two
  frameworks. Planted: directness made more direct, reach raised, an impact dropped (an added one is
  too often defensible to be a fair case), a harm that does not
  fit, a line in jargon, a needed exception removed, an exception with a made-up reason.
- **exposure_rules**: one item per entry (10). The drafter gets the intake options, the AI usage sheet's areas and
  columns, and the NIST text of the protections named. Script checks: today's data check. Evaluator checks: the
  condition matches the name, the right protections, raise or only explain, belongs here (always applies: category
  profile), the reason, no repeats (a protection may be in several entries, each with its own reason). Planted: an unrelated protection, a reason-only effect turned into
  a raise, a condition value swapped, a vague reason, an effect copied from another entry.
- Eval sets: accepted items chosen to cover every kind (14 of the 41 categories), 3 planted cases of each kind, review decisions added as made.

Decided:
1. **Every change goes to review** (`always_review` in the harness file): a passing draft is not stored by the agent;
   the evaluator's verdict is advice in the review sheet.
2. **A ceiling that moves** (a category's highest possible priority): the script marks the draft and the review
   sheet shows the old and new ceiling; the ceiling list in `tests/check_data.py` changes only on a pass.
3. **Check only**: a mode of the shared process where the evaluator judges the stored items, with no drafter, and
   what fails goes to review (also for the rows).
4. **Order**: 1 and 3 are added to the shared process after the rows harness test on PR #154 is fixed.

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
