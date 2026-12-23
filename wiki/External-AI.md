# External AI

Covers: `data/ai/banks/question_bank_external.json`, `data/ai/external_ai_subcategories.json`, `data/ai/question_rules.json` (`limits.external_questions`),
`scripts/ai_external.py`

AI outside the organisation, and what it adds to a CSF outcome. Every client gets this sheet, whether it uses AI
or not. Building the bank: [Building the AI banks](Building-the-AI-banks.md#external-ai).

## What it is, and is not
**External AI** is unknown AI outside the organisation coming in after its information, directly (scrapers, other
people's agents and MCP clients reaching its applications) or through its people (AI-made phishing, deepfakes).

It is **not**:
- a supplier's or vendor's AI: known and under contract, that is the **Vendor AI** area of the AI RMF sheet;
- an agent acting with a real customer's identity: an authorised user; detecting bots and preventing mass abuse is the
  CSF sheet's monitoring and access control;
- business continuity of the organisation's own AI use: the internal process and customer-facing areas.

The CSF row of the same subcategory points here: its Cover in your answer names the AI threat and this sheet.

## Threat and impact
External AI has no AI area: an area is how the organisation uses AI, and for AI outside only what it hits matters.
Each CSF subcategory in the bank has:
- a **threat**: what AI outside changes for this outcome;
- an **impact** on the organisation: data, process, assets, people (as in `question_rules.json` `definitions.impacts`).
  **Business continuity is the process impact:** a business process or application must change, e.g. identity proofing
  that relies on seeing or hearing a person, or customers reaching the business through AI platforms.

Both are a person's decision, in the review sheet. A threat an agent proposes is stored as needs human review, and no
question is written from it until a person sets it to pass. Agents write only the questions (one, or two when the
threat holds two practices).

## Why the outcome matters more
The CSF assessment is CSET's questions plus what AI changes, called out beside them:
- **CSET's question is never changed.** The CSF row adds the AI threat's name and one line on why the outcome matters
  more (`matters_more` in the bank, a person's decision, in the review sheet). The External AI row then asks what to do about it,
  and the report's External AI steps repeat the line.
- **The call-out changes no priority.** AI outside raises an outcome only where a rule says so: a category profile's
  exception (today PR.AT-01, staff training). An External AI row takes its CSF outcome's priority ([Scoring](Scoring.md)).
- **All of CSF matters more with AI, all year round.** The CSF sheet's instructions say so. How often is a column of every
  row, and a row with no set schedule stays at level 2.

## Which CSF subcategories
A list a person keeps (`external_ai_subcategories.json`): the CSF outcomes where AI outside changes
what the organisation must do. That is its security controls, and also the business itself: how customers reach it
through AI, its legal position, identity proofing, and how its risks are recorded, rated and accepted. Any active CSF
2.0 subcategory may be added: list it there, then add its threat and impact in the review sheet. The questions come
from the threat and the CSF outcome.

12 today, each with a short threat name on the sheet (`questionnaire_rows.json` `external`):

| Subcategory | Threat (short name) | Impact |
|---|---|---|
| GV.OC-03 | AI taking your content | data, process |
| GV.OC-04 | Losing customers to AI answers | process |
| GV.RM-02 | AI exposure missing from risk appetite | process, data, people |
| GV.RR-02 | No one can block outside agents | process, assets |
| ID.AM-02 | AI agents reaching your systems | assets, data |
| ID.RA-03 | New AI threats not assessed | process, data, people |
| ID.RA-04 | Risk ratings understate AI | process, data, people |
| PR.AA-02 | Deepfakes passing identity checks | process, people |
| PR.AT-01 | AI phishing and fake voices | people, data |
| PR.DS-01 | AI scrapers profiling you | data |
| RS.MA-01 | Incidents caused by outside AI | process, data |
| RS.AN-03 | Agents misled by hidden instructions | data, process |
