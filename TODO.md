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
3. **End-to-end run: done 2026-12-02** (the user ran five clients in a Codespace; the review below is its result). One
   final run after the leaner AI RMF sheet (step 4), not before: the CI data checks already re-check the typical clients'
   picks on every PR.
   **Review of the first five runs (2026-12-02):**
   - Done (PR #80): AI in use unsure gets the organisation-wide questions as for no AI; short names in the Area column
     (LLM input, LLM output, Model development, LLM model, Shadow AI ...); an Impact column; External AI in the AI RMF
     sheet's columns with AI threat in place of Area; an "AI areas" legend sheet; a worked example row in AI systems.
   - Done since: PR #81 (instructions for Answer and Evidence on every sheet, plain labels, Source and Confidence
     hidden, External AI evidence lines; PR.DS-01 gets an AI-specific second question, the encryption control itself
     stays on the CSF sheet) and PR #82 (foundation rebuilt after the accepted pilot: separate user and builder
     questions, per-group limit 4, needs_areas).
4. **Leaner questionnaire: done 2026-12-04** (branch `claude/leaner-questionnaire`; three review rounds with the user
   and a second reviewer). One row per subcategory on every sheet, the same 12 columns (Status, How you do it, Who does
   it, four impact columns, Evidence), bullets as a guide ("Cover in your answer"), themes for rows that span several AI
   areas, role-based core questions, four joined rows, general bullets for builders too, the overlap check applied
   (`data/ai/questionnaire_rows.json`). AI RMF rows per typical client 12 / 28 / 62 / 68 / 67 (was 15 / 51 / 188 / 222
   / 249 questions); CSF 106 rows for every sector (ACET and SSG IT as bullets); External AI 12 with short threat
   names. The SoA adds a line ("implemented: confirm with evidence") instead of questions; sector bumps become a
   priority raise for Stage 2; CSF category impacts; legal or regulatory trouble as an AI systems column; a
   self-contained file (Read me, AI areas with Usage / Component and "covered elsewhere", a hidden Run sheet).
   **SoA dropped from Stage 1 (2026-12-05, the user's decision):** no SoA question or reading in `/csf-questionnaire`;
   certifications alone set the hidden question type and confidence. `record_soa.py` and `prompts/soa_reader.md` are
   kept, unused, for Stage 2.
5. **Docs refactor** (after step 4): each fact in one place. A script's own header (what it does, Called by / Input / Output, how to
   run it) and the guide's diagrams (how the scripts fit together); the guide's step lists and tables point to them
   instead of repeating them. Bring up to date:
   - `docs/ai-rmf-model.md`: the AI areas columns (Scope and AI threat; impact is what is harmed, without access) and
     the mapping section (impact on the area only, an "Also covers" note instead of folds, a sheet with only the rows,
     the review flags).
   - The intake's two newer questions (most sensitive data held, AI energy use) and the AI systems sheet's columns,
     in the guide and its glossary.
   - AI outside and business continuity: why External AI also covers a few CSF subcategories without a CIS link
     (`question_rules.json` `external_bank.without_cis`).
   - Everything that changed on 2026-12-01 to 12-03: run file names with the organisation, the SoA read in any format
     (`record_soa.py`), External AI as outside AI with threat and impact (suppliers in vendor AI), short area names and
     the AI areas sheet, the instruction line and plain labels, separate user and builder questions and needs_areas.
   - The SoA dropped from Stage 1 (2026-12-05): certifications alone set the hidden question type; the SoA reader is
     kept for Stage 2.
6. **Final end-to-end run** (after the docs refactor, step 5; agreed 2026-12-06). Regenerate the five clients'
   questionnaires on current main (the workbooks of 2026-12-04 predate the SoA drop) and check them against the other
   session: could a client, or a Stage 2 agent with only the file, fill every row? Fix what it finds; then Stage 1 is
   done.

## Stage 2: answers → profile XLS — next
- Freeze the Stage 1 → Stage 2 contract first: questionnaire columns, stable ids for the AI and External AI
  questions, answer format, scale, comparing runs.
- Inputs: the ISO SoA (read with `prompts/soa_reader.md` and `record_soa.py`, kept from Stage 1), the org's documents
  (policies, AI governance document, operating records) and a knowledgeable person's answers. To decide in the
  contract: how the SoA's status (Implemented / Partial / Planned) and exclusions set a starting answer and cap the
  level (a claim of intent or design until operating evidence backs it).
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
  typical clients, and for its certification states).
- With the prompt review: store review reasons in the AI banks as a list per question instead of one joined text
  (removes about 40 lines of splitting and joining in `ai_questions.py`).
- A small evaluation set (20–30 questions with known verdicts) to measure prompt changes; seed it from the pilot.
- An agent-free driver script for the bank-build loops (an agent carries out the commands today).
