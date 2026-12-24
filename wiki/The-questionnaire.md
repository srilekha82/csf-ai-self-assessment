# The questionnaire

Covers: `templates/questionnaire_template.xlsx`, `data/common/questionnaire_layout.json`,
`data/common/questionnaire_text.json`, `data/common/document_catalogue.json`, `data/ai/questionnaire_rows.json`,
`data/common/intake_options.json`, `data/ai/area_client_labels.json`,
`data/common/suggested_teams.json`,
`data/ai/ai_usage_rules.json`

What the client receives, and how the intake shapes it. The layout decisions themselves are rules in
`DESIGN_RULES.md` ("The questionnaire"); this page describes the result.

## The intake
Asked once, as numbered menus (`data/common/intake_options.json`); `intake.py` turns the numbers into values.

| Question | Asked when | What it changes |
|---|---|---|
| Organisation name | always | The run folder and file names |
| Sector | always | Which CSF bank (finance and SaaS / cloud also get CSET sector questions); priority in Stage 2 |
| Certifications held (None, ISO 27001, PCI DSS) | always | The hidden CSF question type and confidence; the client's rows are the same |
| The kinds of data held, pick all (public, internal, confidential, regulated, IP), counting data held for others by its own kind | always | The data worst case for priority in Stage 2 |
| Business criticality: the shortest recovery time committed to in an SLA or contract, or set in the business impact analysis, the worst case across services (minutes, hours, about a day, two to three days, a week or more, none set) | always | The operations worst case for priority; changes no question |
| Can a failure harm people outside the organisation? (injury or loss of life; customers harmed; only our own staff) | always | The people worst case |
| What do others rely on you for? pick all (none; their work held up; their essential services stop; access into their systems) | always | Raises the operations and assets worst case |
| Do your systems control physical equipment or processes? | always | Raises the assets worst case |
| A finance or healthcare organisation without regulated data: is that right? | only then | Confirms the answer, or the data question is asked again (`checks`) |
| AI in use (none, some, unsure) | always | Whether and how the AI RMF sheet is asked (below) |
| Do you build AI, use AI, or both? | AI in use: some | Which version of a question is asked; builders also get the producer areas |
| Built on an existing model? Given to others? | role build or both | The base-model and release questions |
| How do you use AI? (internal process, code generation, customer-facing, vendor AI) | AI in use: some | AI areas; exposure rules in Stage 2 |
| What does your AI include? (RAG / knowledge graph, MCP / tools, agents, a model you host) | AI in use: some | AI areas; exposure rules in Stage 2 |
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
| Documents | The usual documents (`document_catalogue.json`: D01… policies, procedures and plans; R01… records), with Kind, Have it? and Your title for the client; the client adds its own as Y01, Y02… Evidence names documents by these IDs |
| AI usage | The AI usage inventory (GOVERN 1.6), below; it sets the AI RMF priorities. Hidden for AI in use none |
| Run (hidden) | The run folder's name, so merging, checking and scoring refuse a workbook from another run |

The layout (headers, colours, widths, drop-downs) is the template, edited in Excel; every sheet's shape (sheet and
column names, drop-down values, row kinds, the limit) is `questionnaire_layout.json`, and the client text (header
notes, Read me, instructions) `questionnaire_text.json`. A data check fails if they disagree. Every drop-down refuses
a typed value (pick from the list or leave blank), and Cover in your answer (grey, "read only" in its header) refuses
any typing; the sheet is not protected, as Excel's protection would also stop the + from opening the optional rows. The sheet is static: no conditional formatting, no macros; the
one formula is the Read me's progress count ("Required rows answered: 64 of 97").

The Read me: who the file was built for, how to fill it, Answered by and Date, Before you start (the order of work:
the AI usage sheet first, then the required rows, then the quick lines if there is time; "Most organisations finish
in an afternoon; the quick lines, closed under their category rows, are optional"; the progress count; what a blank Status means, return the
file unchanged; the ✓ rows when a certification is held),
the sheets, The columns (every column with the text of its header note, so the client need not hover), the client's
AI areas, the External AI threats and the terms used (MCP, RAG, DLP, OAuth, …).

## The columns
Every question sheet has the same columns. The first row is short instructions; every column header carries a note.

| Column | Filled by |
|---|---|
| Subcategory · Category (CSF) / Area (AI RMF) / AI threat (External AI) · Question | the run |
| Priority | the run, from the intake (`priority_intake.json`); a category row shows the highest of its quick lines, an External AI row its CSF outcome's. Header note: the AI usage sheet can change it |
| Cover in your answer | the run. On the CSF sheet, a row whose outcome also has an External AI row says so after Why it matters ("AI threat, asked on the External AI Questionnaire sheet: PR.AA-02 Deepfakes passing identity checks"; a category row names its quick lines'), then why each of those outcomes matters more with AI. Full and External AI rows: Why it matters, the points numbered, "Show: …" (CSF: "Examples: …"), the usual documents (at most 6 IDs, "and n more on the Documents sheet") and the suggested team. Other rows: none |
| Required? | the run: Required, or Optional on a quick line |
| Status (the level: 0 Not done, also when not known / 1 Done informally / 2 Written down / 3 Done with records / 4 Measured and improved / Not applicable) | the client; never pre-filled |
| What you do | the client, from 2: the numbers of the points done ("1, 3" or "All"); full and External AI rows only |
| Done by (A tool automatically / Staff by hand / A supplier / A mix) · How often (Continuously / At every change or event / Monthly / Quarterly / Yearly / No set schedule) | the client, from 2, drop-downs. No set schedule keeps a row at 2 |
| Note | the client: anything to add, and the reason for Not applicable; may start with light blue lines from the ISO 27001 SoA (CSF rows; [Prefilling](Prefilling.md)) |
| Who does it (team) | the client, from 3, free text, lead team first; may start with a light blue value from the SoA's owners (CSF rows), which the client keeps, changes or replaces |
| Evidence (document IDs) | the client, from 2: IDs from the Documents sheet (a written document from 2, a record from 3); only IDs count, not text. May start with light blue IDs of the SoA's documents (Y01…) |

Hidden, for the assessor: Row kind (every question row needs it: a blank or changed one stops scoring), Suggested team (who usually answers the row, by CSF or AI RMF category,
`suggested_teams.json`; Data science shows as IT for a client that does not build AI; the follow-up list and the
reports fall back on it when Who does it is blank), question type, confidence, source. No row asks about impact: the priority comes from the
intake and the AI usage sheet ([Scoring](Scoring.md#priority-and-target)).

## How rows are built
- **Four kinds of line** (`questionnaire_layout.json` `row_kinds`), by the priority from the intake:

  | Kind | When | Shows | The client answers |
  |---|---|---|---|
  | Full row | High or Critical | The question, Cover in your answer in full | Status; What you do, Done by, How often and Evidence from 2; Who from 3 |
  | Category row (bold, yellow) | A category with 3 or more Low or Medium outcomes | "Overall, …" with NIST's category text (AI RMF: from AI 100-1), and how many optional rows are closed below it | The same, for the whole category (no What you do) |
  | Quick line (indented, under its category row) | Each of those outcomes | The question in one line | Nothing, or a Status only when different from the category row |
  | Short row | Low or Medium outcomes of a category with fewer than 3 | The question in one line | Status; Done by, How often and Evidence from 2; Who from 3 |

  External AI rows are always full. In a category, full and short rows come first, then the category row and its
  quick lines (an Excel outline group, closed: the + at the left of the category row opens it). A quick line left blank takes its category row's answer; set lower it
  borrows the category row's cells for its blanks; set higher it needs its own Done by, How often, Evidence and Who
  ("going up must be shown"). A quick line belongs to the category row of its category id
  (`questionnaire_layout.json` `row_kinds` `category_of`: PR.DS-01 to "PR.DS overall", GOVERN 1.2 to "GOVERN 1
  overall"), not to the row above it, so sorting the sheet changes nothing. Required items are the full, category, short and External AI rows: at most 100
  (`max_required_items`); `write_questionnaire.py` gives the count and refuses a workbook over it (nothing written),
  and `tests/check_picks.py` pins the kinds per typical client.
- **One line per subcategory, one answer.** Four fixed pairs are joined into one row (GOVERN 1.3 + 4.2, GOVERN 5.1 +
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
- Who, how, how often and evidence are columns, never separate questions.
- **Usual documents** for a row come from the catalogue: an entry lists the ISO 27001 Annex A controls it covers (the
  CSF outcomes follow from NIST's crosswalk) and the AI RMF outcomes it serves; a row's list is sorted by how many of
  its controls an entry covers. A user of AI never sees words about
  building AI.

## The AI usage sheet
The inventory question (GOVERN 1.6), and what limits the AI RMF priorities: one row per AI usage and area (a usage in
two areas, such as a chatbot a vendor built for customers, takes two rows). The first row is a worked example in grey;
below it, one starter row per area the intake's AI usage answer gave, with only Area filled (light blue), for the
client to name the usage. Seven columns (shape in `questionnaire_layout.json` `ai_usage`, text in
`questionnaire_text.json` `ai_usage`, rules in `ai_usage_rules.json`), every one with a header note:

| Column | Filled with |
|---|---|
| AI usage (name and what it is used for) | Free text; the reports show the name, cut where the description starts |
| Area | Internal decisions and workflows / Code generation / Customer-facing AI / AI inside products you buy / Building or tuning your own model / AI used without approval |
| Your IP and data assets it holds, and where they are kept | No / Yes - kept by the provider / Yes - in your cloud account / Yes - on your own servers |
| People impact | None / Staff affected / Customers or the public affected / Serious harm or loss of life |
| Data impact | Public / Internal / Confidential or regulated - seen only inside / Confidential or regulated - reaches outsiders (must report) / IP (trade secrets, designs, source code, your models) |
| Operations impact | None / Back within your committed recovery time / Longer than your committed recovery time or customers cannot be served / Only a rebuild brings it back (the business stops) |
| Systems and assets impact | Only answers (no access) / Reads your systems or changes internal ones / Changes customer-facing or production systems |

Every column is shown, and the Area drop-down lists every usage area, since a client may find AI it did not tick in
the intake. How the answers limit priority: [AI RMF model](AI-RMF-model.md#priority-scoring). A run started
before 2026-12-18 (older intake, impact columns, older Status words) is refused by scoring: start it again.
