# TODO

## Done
Stage 1 (questionnaire), Stage 2 (scoring), Stage 3 (reports) and the roadmap's dependency tree are built
and merged; git history and the closed PRs hold how they got there.

## Docs: which steps need no Claude
- Say in the wiki (and the command files where they list steps) which steps run with Python alone, with no Claude
  session or agent: e.g. `record_bank.py ai-revalidate` after a rules edit (it only re-checks the saved mapping and
  refreshes its fingerprints), `check_freshness.py`, the data checks. The client run's Python steps are in the wiki; the maintenance
  steps above are left.

## Next
- One end-to-end run with a made-up client, every step, the pages checked in a browser.
- Test data: a generator of fictitious companies (`tests/generator/`), with outputs and their `truth.json` under
  `tests/fixtures/companies/<name>/`. The pipeline never imports it.
- `run.py`, a command-line orchestrator over every client step (shows where a run is, runs the next step, stops at the
  person steps: filling, review). Built last, over the finished scripts.
- Proposed, not decided: reviewer overrides, a small overrides file in the run folder for priorities set by hand, kept
  across reruns.

## GitHub Pages: later, its own session
For a lay reader (executives, anyone), served from main; lightweight, easy to maintain and navigate (how it is built
decided then). Ideas: why security always mattered and why more now (speed and scale; the question was never whether
data can be stolen but how to prevent and manage it, balanced against doing business; roles change); what AI changes
(faster attacks and analysis, man vs bot, always-on security); CSF as the foundation and how AI shifts priorities;
what the tool is and is not (a self-check, not an official assessment); the stages (maturity questions, fill them,
find the gaps, test control statements against your platforms, check for drift); a worked example (kept in the wiki's
AI RMF model page until then).

## Parked
- Unit tests for each `compute_scope.py` state (today it is tested end to end, through `tests/check_picks.py`'s five
  typical clients, and for its certification states).
- With the prompt review: store review reasons in the AI banks as a list per question instead of one joined text
  (removes about 40 lines of splitting and joining in `ai_questions.py`).
- A small evaluation set (20–30 questions with known verdicts) to measure prompt changes; seed it from the pilot.
- An agent-free driver script for the bank-build loops (an agent carries out the commands today).
