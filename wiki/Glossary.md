# Glossary

Covers: terms used across the wiki

The one place each term is defined. Other pages link here.

| Term | Meaning |
|---|---|
| **AI area** | A way AI is used (internal process, code generation, customer-facing, vendor AI, model building, invisible usage) or a part of the AI ecosystem (input, output, test, tuning and evaluation data, model, source data, MCP / tools, agent, hosting). 14 in all, decided in `data/ai/authoring/ai_areas.xlsx`. See [AI RMF model](AI-RMF-model.md#ai-areas). |
| **AI in use** | The intake's gate: `none` (only the AI policy and shadow-AI questions), `some`, or `unsure` (organisation-wide questions as an organisation with no AI, area questions as a user). |
| **AI threat** | For an AI area, what goes wrong there; for an External AI subcategory, what AI outside changes for the outcome. |
| **Also covers** | A note on a mapping row naming other subcategories its practice also covers. A comment, not a row. |
| **Area column** | On the AI RMF sheet: "Organisation-wide", or the short names of the client's areas the row covers. |
| **Bank** | A frozen set of questions, built once and reused. CSF: one per sector, from CSET. AI RMF: foundation and areas. External AI: one. A client run only picks from banks. |
| **Candidate CIS safeguards** | The CIS safeguards an AI area may cite as evidence (`mapping_rules.json` `area_cis`). |
| **Cover in your answer** | The column listing what a full answer covers, ending with "Show: …" (the evidence; on the CSF sheet "Examples: …", NIST's implementation examples). A guide, not a checklist. |
| **CSET, OLIR, Playbook, CIS guides** | CSET: CISA's assessment tool, the source of the CSF questions. OLIR: NIST's mappings between frameworks. Playbook: the AI RMF's suggested actions. CIS guides: the CIS Controls v8.1 AI companion guides (LLM, MCP, agents). |
| **Decided by a person** | A line changed in a review sheet (`decided_by: human`); later agent runs never overwrite it. |
| **External AI** | Unknown AI outside the organisation coming in after its information, directly or through its people. Asked of every client; no AI area, a threat and impact per CSF subcategory. See [External AI](External-AI.md). |
| **Foundation** | GOVERN and 12 other AI RMF subcategories asked once for the organisation, never per area (31 in all). |
| **Generator / evaluator** | In bank building, one agent writes and a second, separate agent checks. One revision turn at most. |
| **Impact** | What a failure harms: `data`, `process` (a business process goes wrong or must change: business continuity), `assets`, `people`. On the sheet, one Yes / No column each: Data impact, Operations impact, Systems and assets impact, People impact. |
| **Joined rows** | Four fixed pairs of AI RMF subcategories shown as one row with one answer (GOVERN 1.3 + 4.2, GOVERN 5.1 + 5.2, MAP 1.5 + 1.3, MAP 5.1 + 3.2). |
| **Mapping row** | One AI area × one MAP, MEASURE or MANAGE subcategory: why it matters for the area, and the CIS safeguards that can serve as evidence. All rows: the mapping (`data/ai/mapping.json`). |
| **Needs human review** | An item the evaluator still failed after the revision turn; kept and decided by a person in the review sheet. |
| **Nudge** | A short sentence the prefill writes in How you do it from one of the client's own answers (a prefill question, business criticality), on the rows that answer is about. It is an instruction for what to write, chosen by the answer, in grey italic, e.g. "In brief: how your incident plan covers this, and how often the plan is reviewed." A prompt, not an answer: it never says the practice is done and never sets Status; the person replaces it with their own answer. Rows and texts: `prefill_rules.json` `nudges`. |
| **needs_areas** | On a foundation question: the AI areas, any of which makes it relevant; asked only of organisations with one. |
| **Pending file / exit 2** | A script that cannot settle an item writes a `pending_*.json` and exits 2; an agent decides and a recording script stores it. |
| **Pilot** | A first AI bank run on a few chosen subcategories, reviewed by a person. Accepting it approves the question prompts; changing them needs a new pilot. |
| **Prefill** | Stage 2, before people fill the workbook: a script puts starting text in blank How you do it, Who does it and Evidence cells: light blue for what it takes from the client's SoA (CSF rows) or an answer (Who does it), grey italic for a prompt from its answers (nudges). People keep, change or replace each one; Status is never prefilled. See [Prefilling](Prefilling.md). |
| **Profile spreadsheet (Stage 2)** | Built from the answered questionnaire, one for CSF and one for AI RMF (`templates/`), with maturity and priority. Not built yet. |
| **Producer / consumer** | Consumer: uses AI built by others. Producer: builds or tunes its own model. On the sheet: user and builder. An organisation can be both. |
| **Producer details** | For a builder: is the model built on an existing model, and is it given to others. Stored as `producer_flags`. |
| **Question type** | Hidden, for the assessor, per CSF subcategory: `full_discovery` (nothing covered) or `confirmatory` (a certification held relates to it; its evidence may be enough; the client sees a ✓ line on the row). `gap` is defined but no state uses it. Every AI question is `full_discovery`. |
| **Recording** | Checking an agent's whole output file, storing it only if all valid, and keeping a write-once record. |
| **Required check** | A subcategory the rules say certain AI areas must map, e.g. an audit trail for every area (`mapping_rules.json` `required_checks`). |
| **Review sheet** | A spreadsheet in `data/ai/authoring/` for checking or editing the AI areas, mapping, questions or threats. See [Review sheets](Review-sheets.md). |
| **Run folder** | `runs/<Org>_<date>/`: everything one client run produced. Client data, never committed. |
| **Sector** | The client's industry; picks the CSF bank: finance, healthcare, manufacturing_ot, saas_cloud, consulting, other. |
| **SoA** | The client's ISO 27001 Statement of Applicability. Not read in Stage 1; evidence for Stage 2. |
| **Stale / incomplete** | Freshness words: stale, built from inputs that have since changed; incomplete, not every subcategory built yet. |
| **Themes** | Groups of bullets on an AI RMF row that spans several AI areas, each listing examples only for the client's own areas. |
