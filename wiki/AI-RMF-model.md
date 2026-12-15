# AI RMF model

Covers: `data/ai/authoring/ai_areas.xlsx`, `data/ai/ai_areas.json`, `data/ai/mapping_rules.json`, `data/ai/mapping.json`,
`data/ai/question_rules.json`, `data/ai/scope_rules.json`,
`scripts/ai_priority.py`

The model the AI RMF sheet is built on: **how AI is used and what it is made of (AI areas) → what a failure there
harms (impact) → questions per AI RMF function → maturity per AI RMF subcategory**. Start every AI design discussion
here. How the banks are built: [Building the AI banks](Building-the-AI-banks.md).

## AI areas
14 areas, decided by a person in `data/ai/authoring/ai_areas.xlsx` (two tabs: **Usage**, the ways AI is used, and
**Components**, the parts of the AI ecosystem). `sheet_io.py import ai_areas` checks the sheet and writes
`ai_areas.json`, which scripts and agents read. Columns: ID, AI area, Kind, Applies to, Impact, Scope, AI threat,
Example question.

| AI area | Kind | Applies to | Impact | Client short name |
|---|---|---|---|---|
| Internal process | usage | both | process, data, people | Internal process |
| Code generation | usage | both | assets, data, process | Code generation |
| Customer-facing application | usage | both | process, data, people | Customer-facing AI |
| Vendor AI | usage | both | data, process, assets | Vendor AI |
| Model building | usage | producer | assets | Model development |
| Invisible AI usage | usage | both | process, data, people, assets | Shadow AI |
| Input | component | both | data, process | LLM input |
| Output | component | both | data, process, people | LLM output |
| Test, tuning and evaluation data | component | producer | data, assets | Training and test data |
| Model | component | producer | assets | LLM model |
| Source data (RAG / knowledge graph) | component | both | data, assets | Source data (RAG) |
| MCP / tools | component | both | process, data, assets | MCP / tools |
| Agent | component | both | process, data, assets | AI agent |
| Hosting | component | both | assets | Model hosting |

- **Scope** says what the area covers and what it does not ("Not here: … (Output)"), so a practice is asked in one
  area only. **AI threat** is what goes wrong there. Both are in `ai_areas.json`; the client sees them in the Read me.
- **Impact** is what a failure harms: **data** (exposed, leaked, poisoned), **process** (a business process or
  decision goes wrong, or must change: business continuity), **assets** (model, code or infrastructure stolen,
  damaged or taken down), **people** (harm to individuals). There is no "access" impact: access is a way in, not a
  harm. Defined in `question_rules.json` `definitions.impacts`.
- **Client labels** (`area_client_labels.json`): the plain label and short name the client sees, and
  `covered_elsewhere` (where a topic a client might look for here is asked instead, e.g. secure development for code
  generation is CSF PR.PS-06). A label is client text only and never makes the mapping or a bank stale.

## From intake to AI areas
A client's areas are the ones ticked in the intake's two menus plus automatic ones (`scope_rules.json`
`ai_area_rules`):

| Rule | Areas |
|---|---|
| always, even with no AI | Invisible AI usage |
| any AI in use | Input, Output |
| role build or both | Model building, Model, Test, tuning and evaluation data |
| with Agent | MCP / tools |

Roles asked (`client_roles`): none → none; unsure → none and consumer (organisation-wide questions: none only,
`foundation_client_roles`); use → consumer; build → producer; both → consumer and producer. The two producer details
(built on an existing model, given to others) turn on the base-model and release questions.

## GOVERN and the foundation
| Function | What it is here |
|---|---|
| GOVERN | **Foundation:** how the organisation works with AI (policies, roles, inventory, culture, third parties). Not mapped to an area |
| MAP | **Context:** the area applied to the organisation's systems, processes and data; purpose, risks, impacts |
| MEASURE | **Checking:** the area's risks tested, evaluated and monitored |
| MANAGE | **Responding:** risks prioritised and treated, switched off, incidents handled |

**31 foundation subcategories**, asked once for the organisation, never per area: all 19 GOVERN, plus 12 where every
area would give the same answer: MAP 1.3, MAP 1.5, MAP 3.4, MEASURE 1.1, 1.2, 3.1, 3.2, 4.1, MANAGE 1.2, 1.3, 1.4,
2.1 (`mapping_rules.json` `foundation`). The other **41** are reached through AI areas. GOVERN 1.6 is the AI system
inventory ([The questionnaire](The-questionnaire.md#the-ai-systems-sheet)).

## The mapping
`data/ai/mapping.json`: per AI area, the MAP, MEASURE and MANAGE subcategories that really check it (each at most
once; no row count, padding fails), and why it checks the area. 14 areas, 239 rows;
together with the foundation it reaches all 72 subcategories.
- **Impact is the area's,** not set per row. The drafter does not see it, so changing an area's impact does not
  make the mapping stale; it is used for evidence and priority.
- **Also covers:** a row may note other subcategories its practice also covers. It is a comment, not a row: each
  subcategory that matters for the area gets its own row.
- **Required checks** (`mapping_rules.json` `required_checks`), enforced by the recording script:

  | Check | For | Must have a row on |
  |---|---|---|
  | Audit trail | every area | MEASURE 2.8 or MANAGE 4.1 |
  | Incident response | every area | MANAGE 2.3 or MANAGE 4.3 |
  | Reliability: accuracy and consistency | Output | MEASURE 2.5 |
  | Reliability: monitored in use | Output | MEASURE 2.4 or MANAGE 4.1 |
  | Reliability: test sets and harness documented | Output | MEASURE 2.1 |
- **The review sheet** (`authoring/mapping.xlsx`) has one line per row, plus a line for each subcategory the evaluator
  says is missing; Status `needs_human_review` flags failed rows and missing lines, with the evaluator's note. A
  Coverage sheet shows every subcategory against every area. See [Review sheets](Review-sheets.md).
- A person accepts the whole mapping (`record_bank.py ai-accept-mapping`); a change needs a new acceptance.

## The question banks
Two banks of every possible question; a client run only filters them.
- **Foundation** (`question_bank_ai_rmf_foundation.json`): per foundation subcategory, 1 to 4 questions from the
  Playbook, with separate questions for users (`consumer`) and builders (`producer`), and `none` only for the AI policy
  and shadow-AI discovery. `needs_areas` (optional) limits a question to organisations with one of the listed areas.
  Counted per group (`none`, `consumer`, `producer`; `question_rules.json` `limits.foundation_questions`): at least
  `min` questions, each group asked at most `max_per_role`, and producers up to `extra_for_producers` more, asked of
  producers only, where their practice really differs (building, training, tuning or releasing their own model). A
  consumer or an organisation with no AI is never asked more than `max_per_role`. A question may be written for one
  group only, e.g. the same practice worded for an organisation with no AI and for one that uses AI. `needs_areas` is
  never set on a question asked of `none`.
- **Areas** (`question_bank_ai_rmf_areas.json`): per area subcategory, the questions for its mapping rows. Similar
  rows of different areas share one question that names no area; each row is asked once per role its area allows (twice
  when its why holds two practices).
- **The criticality frame** (`definitions.criticality_frame`): an area question about systems the organisation runs
  starts "for your highest-criticality AI systems", once for all systems, never per system. `optional_areas` may leave
  it out: code generation; vendor AI, which usually sits inside another use (an internal process, a customer-facing
  application) where criticality is asked; the producer's own model, its data and its build, where the frame reads
  badly (frame by the model instead, e.g. "for the models behind your most critical AI systems"); and invisible AI
  usage, which is not in the AI system inventory, so it has no criticality to frame by.
- Every question carries `roles` and any `producer_flags`; a question for users never mentions building, training or
  releasing AI. Questions ask about practice (how, who, how often, what evidence), never "do you have a policy".
- **No gap rule:** every AI question is `full_discovery` and asks what is done for AI, so it never repeats the CSF
  sheet or ISO 27001.
- **Show lines:** what the client is asked to show is the Show line of its row in `questionnaire_rows.json`. Bank
  questions have none; a subcategory the layout has no row for yet (a bank rebuilt since; the data check fails until
  the layout is updated) is asked with a blank Show line.
- How bank questions become one row per subcategory with bullets and themes: `questionnaire_rows.json`
  ([The questionnaire](The-questionnaire.md#how-rows-are-built)).

## A worked example
A bank runs a chatbot that answers customers; in the intake it ticks "AI your customers or the public talk to or get
answers from": the **customer-facing** area.

| Step | Example |
|---|---|
| AI RMF statement | **MEASURE 2.4:** "The functionality and behavior of the AI system and its components are monitored when in production." |
| Mapping row | Customer-facing × MEASURE 2.4: production behaviour is monitored for abuse patterns, unusual answers and high-impact answers, with alerts. |
| Question | "For your highest-criticality AI systems, how is the AI's behaviour with the public monitored in production, for example for abuse patterns or unusual answers? Who gets the alerts?" |
| Evidence | The monitoring rules and alert routing, the named recipients, an extract from the latest review or alert. |
| Sources | AI RMF Playbook, MEASURE 2.4 suggested actions. |

## Priority (scoring)
Priority (Critical / High / Medium / Low) never changes which questions are asked. `ai_priority.py` with
`scoring_rules.json` `priority.ai_systems` gives an AI RMF outcome its priority from the AI usage sheet; the level
tests are in [Scoring](Scoring.md) (decided by the user 2026-12-15).
- **A usage's level on each impact:** each of its seven answers has a level (`band_levels`; a blank counts Medium)
  and counts on impacts (`counts_on`): people, data, operations and systems and assets on their own; financial loss
  on operations; reputational damage on people and operations; legal or regulatory trouble on data and people. Serious
  harm or loss of life, IP, and "only a rebuild brings it back" are Critical; "a regulator could act" is High.
- **What a usage reaches:** its Area's outcomes; what goes in and its answers (every usage); with IP and data assets it
  holds, the source data, model and training data outcomes, plus the vendor outcomes (kept by the provider) or the
  hosting outcomes (your cloud or servers); reading your systems, the tools outcomes, and changing customer-facing or
  production systems, the agent outcomes too (`ai_systems_sheet.json` `always`, `assets`, `reach`). An
  organisation-wide outcome outside GOVERN is reached by every usage.
- **An outcome a usage reaches** takes the worst of those usages, each judged on the outcome's own impacts (the row's
  marks; left blank, its areas' impacts plus its sector's). A usage on two rows (two areas) counts once. The Notes name the usages and the answers
  that set the level: "AI usage: Chargeback agent (People impact: Customers or the public affected)".
- **An asset that holds IP:** a usage that holds IP and data assets and answers IP for Data impact makes the systems
  and assets impact Critical on the outcomes its assets reach. A usage that only reads IP is judged by its access
  (Systems and assets impact); the IP itself is Critical on its data impact.
- **GOVERN** is not scored here: it borrows the level of the outcomes it supports through the dependency tree
  ([Scoring](Scoring.md)).
- **No usage reaches it, or none is listed:** the outcome takes the intake's severity. With none listed, GOVERN 1.6
  (the inventory) is lowered to 1, `follow_up.md` says so, and the hub warns.
- The report's window lists the usages behind a priority with the answers that set each one's level and its area's AI
  threat (`ai_areas.json`).
