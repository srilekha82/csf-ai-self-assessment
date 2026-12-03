# TODO

## Stage 1: questionnaire — finish before the end-to-end run
`/generate-questions` writes one `questionnaire.xlsx` (CSF, AI RMF and External AI sheets). The CSF banks are built;
the AI banks are next.

1. **`/build-ai-bank`: done 2026-12-01** (branch `claude/ai-bank-pilot`). Pilot reviewed and accepted; mapping
   re-drafted for internal process, customer-facing (business continuity) and vendor AI (suppliers' AI) and accepted;
   External AI redefined (unknown outside AI, threat + impact, 12 subcategories; suppliers moved to vendor AI, PR.AA-05
   dropped); foundation (31), areas (41) and External AI (12) banks current; `record_bank.py ai-check` passes.
   Left for a person:
   - Review done 2026-12-01: MAP 1.6 Q7 split into two questions; MAP 4.1 Q4 no longer asks about the data sent
     (MEASURE 2.10 asks it). Nothing in the AI banks needs human review.
   - The user confirmed on 2026-12-01 the pilot acceptance, GOVERN 1.2 (incl. the question for AI in use "none"),
     ID.RA-04, the 240 area questions and the data-checks CI job, after they had been recorded without asking first.
   - 4 area questions keep the generic evidence line (their written lines failed the check twice).
   - The CIS guide PDFs and `data/ai/cis_ai_safeguards.json` live only on the machine that ran the build: put the PDFs
     in `data/ai/source/` again before the next rebuild.
2. **Data checks into CI: done** (`data-checks` job in `.github/workflows/unit-tests.yml`; they need no CIS text).
3. **End-to-end run:** the data checks, then `/generate-questions` for the five typical clients in
   `tests/check_picks.py`, two iterations. Note every "how do I...?" moment: that is the docs brief.
   **Review of the first five runs (2026-12-02):**
   - Done (PR #80): AI in use unsure gets the organisation-wide questions as for no AI; short names in the Area column
     (LLM input, LLM output, Model development, LLM model, Shadow AI ...); an Impact column; External AI in the AI RMF
     sheet's columns with AI threat in place of Area; an "AI areas" legend sheet; a worked example row in AI systems.
   - In progress (branch `claude/foundation-usage`): a builder never gets the same question as a user. Organisation-wide
     questions are for users or for builders, with their own wording ("how do you make sure the AI you build follows
     the laws that apply, given the data you train it on"); a client that both builds and uses gets both. The user is
     editing the 6-subcategory pilot in `questions_foundation.xlsx`; the other 25 are rebuilt from it after acceptance.
     Area questions stay shared (running an agent or logging prompts is the same practice); fix only MEASURE 2.1/1.3
     wording that assumes the client built the AI. needs_areas filters an organisation-wide question by type of use.
   - Volume (own session): AI RMF ~300 questions for a client that builds and uses AI, against ~106 on the CSF sheet.
     Make the AI RMF sheet leaner along CSET's lines: one core question per subcategory and group that every client
     gets, the others marked as detail (asked only when the core answer shows the practice exists, or left to the
     assessor); plus an Owner column (Legal, IT, Data, HR ...) to split it by control owner. Until then each group gets
     at most 4 organisation-wide questions per subcategory (the user, 2026-12-03).
   - Client-facing jargon: Question Type shows full_discovery / confirmatory / gap; Confidence shows "LOW — bank entry
     flagged ..." on many CSF rows; Source shows Playbook action ids. Give plain labels to Question Type and move or
     hide Source and Confidence (also makes the sheets narrower).
   - Overlap between sheets, after the foundation rebuild: e.g. External AI GV.RM-02 (risk appetite for outside AI) and
     AI RMF GOVERN 1.3 (AI risk tolerance). Check the three sheets for questions that ask the same thing.
   - Open: CSF questions are CSET's own (often yes / no) while AI questions ask how; and External AI's Evidence
     Required is NIST's generic examples for the CSF outcome, not AI-specific.

4. **Docs refactor:** each fact in one place. A script's own header (what it does, Called by / Input / Output, how to
   run it) and the guide's diagrams (how the scripts fit together); the guide's step lists and tables point to them
   instead of repeating them. Bring up to date:
   - `docs/ai-rmf-model.md`: the AI areas columns (Scope and AI threat; impact is what is harmed, without access) and
     the mapping section (impact on the area only, an "Also covers" note instead of folds, a sheet with only the rows,
     the review flags).
   - The intake's two newer questions (most sensitive data held, AI energy use) and the AI systems sheet's columns,
     in the guide and its glossary.
   - AI outside and business continuity: why External AI also covers a few CSF subcategories without a CIS link
     (`question_rules.json` `external_bank.without_cis`).

## Stage 2: answers → profile XLS — next
- Freeze the Stage 1 → Stage 2 contract first: questionnaire columns, stable ids for the AI and External AI
  questions, answer format, scale, comparing runs.
- Inputs: the ISO SoA, the org's documents (policies, AI governance document, operating records) and a knowledgeable
  person's answers.
- Test data: a generator of fictitious companies (`tests/generator/`), with outputs and their `truth.json` under
  `tests/fixtures/companies/<name>/`. The pipeline never imports it. Build one company end to end first.
- Answer flow: ingest documents with metadata, retrieve per question, extract cited claims, draft the answer or record
  "no evidence found", evaluator check, confidence computed by a script, confirmation by control owners.
- Scoring on the templates' 1–4 scale; the evidence kind (intent, design, operation, measurement) caps the level.
- Priority (`severity_rules.json`, `ai_priority.py`, AI RMF only today): give CSF and External AI findings a priority
  from the intake's most sensitive data held (`organisation_data_sensitivity`), and use the AI areas' impacts (data,
  process, assets, people) in priority, not only people through the sector floor. The intake's AI energy answer is
  recorded only.
- Write the two profile XLS files (`templates/`).

## Stage 3: reports — rebuild after Stage 2
One report per profile XLS (CSF, AI RMF) and a page linking both, built from scratch.

## Parked
- Unit tests for each `compute_scope.py` state (today it is tested end to end, through `tests/check_picks.py`'s five
  typical clients, and for its SoA judgement checks).
- With the prompt review: store review reasons in the AI banks as a list per question instead of one joined text
  (removes about 40 lines of splitting and joining in `ai_questions.py`).
- A small evaluation set (20–30 questions with known verdicts) to measure prompt changes; seed it from the pilot.
- An agent-free driver script for the bank-build loops (an agent carries out the commands today).
