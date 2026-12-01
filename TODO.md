# TODO

## Stage 1: questionnaire — finish before the end-to-end run
`/generate-questions` writes one `questionnaire.xlsx` (CSF, AI RMF and External AI sheets). The CSF banks are built;
the AI banks are next.

1. **`/build-ai-bank`** (after the External AI widening PR is merged).
   - Set up: latest main, the venv, the three CIS AI companion guide PDFs in `data/ai/source/` (names in its
     `README.md`), then `.venv/bin/python ./scripts/parse_ai_rmf_sources.py`. The mapping is accepted, so the build
     does not stop for it.
   - Pilot first (the question prompts changed); accept it with `record_bank.py ai-accept-pilot`.
   - Then: the area bank (most mapping rows changed after the re-draft), the foundation bank (check that the GOVERN 1.2
     question asked of AI in use "none" does not assume an AI policy exists), the 25 External AI threats (7 have no
     CIS safeguards: their questions come from the threat and the CSF outcome), the evidence lines, and
     `record_bank.py ai-check`.
   - **Decided in the pilot review (2026-12-01), to carry into the data, `DESIGN_RULES.md` and the docs before the full
     build:**
     - External AI is unknown outside AI coming in after the organisation's information, directly (scrapers, outside
       agents and MCP clients reaching its applications) or through its people (AI-made phishing, deepfakes). It has
       no area (an area is how the organisation uses AI): only the threat and its impact on the organisation (data,
       process, people, assets; process = the business process or application must change). Add an Impact column.
     - Suppliers are vendors: GV.SC-01, 02, 04, 05, 06, 07, 08, 09, 10, ID.AM-04, DE.CM-06 and ID.RA-08 (and their
       supplier-agent questions) leave External AI for the vendor AI area; widen vendor AI's scope to a supplier's AI
       acting with access given to the supplier, then `/ai-mapping vendor_ai`.
     - PR.AA-05 left External AI (done): an agent using a real customer's identity is an authorised user; detecting the
       bot and preventing mass abuse is the CSF sheet's monitoring and access control. Unauthorised agents reaching the
       applications stay External AI (ID.AM-02).
     - PR.AA-02 (deepfakes at KYC, help desk, supplier bank changes) stays External AI, impact process.
     - Business continuity for an organisation using AI is not recorded in the areas yet: add the dependence threat
       (the process comes to depend on the AI and cannot run as before when it fails, is withdrawn or is wrong) to
       internal process and customer-facing, then `/ai-mapping` for both.
     - AI RMF pilot: GOVERN 1.2's question for AI in use "none" asks whether the organisation knows what AI is used,
       by whom and with what data (no rules assumed); MAP 1.6 hosting adds monitoring for suspicious requests as a
       requirement; MEASURE 2.8 is all logging, add transparency (people know AI is involved, can get an explanation)
       via its mapping rows; MANAGE 3.2 Q3 (tampered or poisoned base weights) is right, set it pass.
2. **Data checks into CI:** one more job in `.github/workflows/unit-tests.yml` running
   `-m unittest discover -s tests -p "check_*.py"`, once the build makes them pass.
3. **End-to-end run:** the data checks, then `/generate-questions` for the five typical clients in
   `tests/check_picks.py`, two iterations. Note every "how do I...?" moment: that is the docs brief.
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
