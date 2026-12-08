# The questionnaire

Covers: `templates/questionnaire_template.xlsx`, `data/common/questionnaire_text.json`, `data/ai/questionnaire_rows.json`,
`data/common/intake_options.json`, `data/ai/area_client_labels.json`, `data/csf/category_impacts.json`,
`data/common/suggested_teams.json`,
`data/ai/question_rules.json` (`ai_system_inventory`)

What the client receives, and how the intake shapes it. The layout decisions themselves are rules in
`DESIGN_RULES.md` ("The questionnaire"); this page describes the result.

## The intake
Asked once, as numbered menus (`data/common/intake_options.json`); `intake.py` turns the numbers into values.

| Question | Asked when | What it changes |
|---|---|---|
| Organisation name | always | The run folder and file names |
| Sector | always | Which CSF bank (finance and SaaS / cloud also get CSET sector questions); priority in Stage 2 |
| Certifications held (None, ISO 27001, PCI DSS) | always | The hidden CSF question type and confidence; the client's rows are the same |
| Most sensitive data held (public, internal, confidential, regulated) | always | Recorded; sets the priority of CSF and External AI findings in Stage 2 |
| Business criticality: the shortest recovery time committed to in an SLA or contract, or set in the business impact analysis, the worst case across services (minutes, hours, about a day, two to three days, a week or more, none set) | always | Recorded for the Stage 2 prefill and priority; changes no question |
| AI in use (none, some, unsure) | always | Whether and how the AI RMF sheet is asked (below) |
| Do you build AI, use AI, or both? | AI in use: some | Which version of a question is asked; builders also get the producer areas |
| Built on an existing model? Given to others? | role build or both | The base-model and release questions |
| How do you use AI? (internal process, code generation, customer-facing, vendor AI) | AI in use: some | AI areas |
| What does your AI include? (RAG / knowledge graph, MCP / tools, agents, a model you host) | AI in use: some | AI areas |
| Do you account for AI's energy use? | always | Recorded only |

AI in use **none** gets only the organisation-wide AI policy and shadow-AI questions; **unsure** gets the
organisation-wide questions as an organisation with no AI, and the area questions as a user of AI. How the answers
become AI areas: [AI RMF model](AI-RMF-model.md#from-intake-to-ai-areas).

## The sheets
| Sheet | What |
|---|---|
| Read me | Who the file was built for (AI in use, role), how to fill it, one line per sheet, the client's AI areas as a small table (Usage or Component, what it covers, AI threat, impact, covered elsewhere), and what each External AI threat means |
| CSF Questionnaire | One row per CSF 2.0 subcategory (106) |
| AI RMF Questionnaire | One row per AI RMF subcategory the client's role and AI areas call for |
| External AI Questionnaire | One row per External AI subcategory (12 today) |
| AI systems | The AI system inventory (GOVERN 1.6), below. Hidden for AI in use none |
| Run (hidden) | The run folder and the sha256 of the banks and layout used, so answers match the exact questions |

The layout (headers, colours, widths, drop-downs) is the template, edited in Excel; the client text (header notes,
Read me, instructions, the Status list) is `questionnaire_text.json`. A data check fails if they disagree. Every
drop-down refuses a typed value (pick from the list or leave blank).

The Read me: who the file was built for, how to fill it, Answered by and Date, Before you start (how to split the
work, time per row, what a blank Status means, return the file unchanged; the ✓ rows when a certification is held),
the sheets, The columns (every column with the text of its header note, so the client need not hover), the client's
AI areas, the External AI threats and the terms used (MCP, RAG, DLP, OAuth, …).

## The columns
Every question sheet has the same columns. The first row is short instructions; every column header carries a note.

| Column | Filled by |
|---|---|
| Subcategory · Category (CSF) / Area (AI RMF) / AI threat (External AI) · Question · Cover in your answer | the run |
| Status (the level: 1 Not done or ad hoc / 2 Written down / 3 Done with records / 4 Measured and improved / Not applicable) | the client; never pre-filled |
| How you do it (process) | the client; may start with light blue text from the ISO 27001 SoA (CSF rows), which the client keeps, changes or replaces, or a grey italic prompt from the client's answers, which the client replaces ([Prefilling](Prefilling.md)) |
| Suggested team | the run: who usually answers the row, lead team first, by CSF or AI RMF category (`suggested_teams.json`); for a client that does not build AI, Data science shows as IT. A guide: filter on it to split the work |
| Who does it (team) | the client, free text, lead team first; the sheet's instructions and the header note name the usual teams; may start with a light blue value from the SoA's owners (CSF rows) or from who it said is accountable (GV.RR-01 and 02, GOVERN 2.1 and 2.3), which the client keeps, changes or replaces |
| People impact · Data impact · Operations impact · Systems and assets impact, each headed "(Yes/No)" | the client: Yes or No per impact (below) |
| Evidence (document / record) | the client; may start with light blue text from the SoA (CSF rows), which the client keeps, changes or replaces |

Hidden, for the assessor: default impact, question type, confidence, source, CIS reference.

## How rows are built
- **One row per subcategory, one answer.** Four fixed pairs are joined into one row (GOVERN 1.3 + 4.2, GOVERN 5.1 +
  5.2, MAP 1.5 + 1.3, MAP 5.1 + 3.2); the Subcategory column shows both ids.
- **Question:** CSF, CSET's own CSF 2.0 question; AI RMF, one core question per role (uses, builds, both; GOVERN
  1.2 also has one for an organisation with no AI or unsure: its rule on AI use); External AI, the row's question
  with a short threat name in the AI threat column.
- **Cover in your answer** is a guide, not a checklist: what a full answer covers, ending with "Show: …" (the
  evidence). CSF: a ✓ line on a `confirmatory` row, the sector's other CSET questions, word for word, and NIST's
  implementation examples as "Examples: …". AI RMF and External AI: bullets laid out in `questionnaire_rows.json`.
  A row that reaches the client only through Shadow AI shows its `show_shadow_ai` line (evidence a company with no
  AI can have).
- **Themes:** an AI RMF row that spans several AI areas groups its bullets into themes ("Title — bullet [area];
  bullet [area]"), each listing examples only for the client's own areas; a theme of one bullet shows the bullet
  only. A row that covers one of the client's areas carries no tags (the Area column names it).
- **Area column:** "Organisation-wide", or the short names of the client's areas the row covers (LLM input,
  LLM output, Shadow AI, …; `area_client_labels.json`).
- Who, how, how often and evidence are columns, never separate questions. A user of AI never sees words about
  building AI.

## Impact and its fallback
The client marks Yes or No under People impact, Data impact, Operations impact (a process must change or goes wrong)
and Systems and assets impact.
Blank means "not sure", and the run fills it from a fallback; the client's answer always wins.

| Sheet | Fallback |
|---|---|
| AI RMF, area rows | The impacts of the row's AI areas (`ai_areas.json`) |
| AI RMF, organisation-wide rows | The whole organisation |
| CSF | The category's default (`data/csf/category_impacts.json`) |
| External AI | The impact in the bank |

## The AI systems sheet
The one per-system question (GOVERN 1.6): one row per AI system the client uses or builds. The first row is a worked
example in grey. Columns (`question_rules.json` `ai_system_inventory`):
- the system's name and what it is used for;
- a Yes column per AI area, by its client label: only the client's own areas, or all of them for AI in use unsure;
- a drop-down per criticality band: financial loss, reputational damage, legal or regulatory trouble, possible harm to
  people, disruption to operations, effect on customers, partners or the supply chain, what it can act with, and the
  most sensitive data it uses. Financial loss is None / Under 100k / 100k to 500k / Over 500k, in the client's own
  currency; the unclear bands (financial loss, reputational damage, what it can act with, legal trouble) carry a
  header note.

Legal or regulatory trouble is asked here, per system, not as an impact column. The bands set the system's
criticality, which sets priority in Stage 2 ([AI RMF model](AI-RMF-model.md#priority-stage-2)).
