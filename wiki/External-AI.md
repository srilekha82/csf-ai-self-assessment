# External AI

Covers: `data/ai/banks/question_bank_external.json`, `data/ai/question_rules.json` (`external_bank`),
`data/csf/crosswalks/olir_cis_v81.json`, `scripts/ai_external.py`

AI outside the organisation, and what it changes for a CSF outcome. Every client gets this sheet, whether it uses AI
or not. Building the bank: [Building the AI banks](Building-the-AI-banks.md#external-ai).

## What it is, and is not
**External AI** is unknown AI outside the organisation coming in after its information, directly (scrapers, other
people's agents and MCP clients reaching its applications) or through its people (AI-made phishing, deepfakes).

It is **not**:
- a supplier's or vendor's AI: known and under contract, that is the **Vendor AI** area of the AI RMF sheet;
- an agent acting with a real customer's identity: an authorised user; detecting bots and preventing mass abuse is the
  CSF sheet's monitoring and access control;
- business continuity of the organisation's own AI use: the internal process and customer-facing areas.

## Threat and impact
External AI has no AI area: an area is how the organisation uses AI, and for AI outside only what it hits matters.
Each CSF subcategory in the bank has:
- a **threat**: what AI outside changes for this outcome;
- an **impact** on the organisation: data, process, assets, people (as in `question_rules.json` `impacts`).
  **Business continuity is the process impact:** a business process or application must change, e.g. identity proofing
  that relies on seeing or hearing a person, or customers reaching the business through AI platforms.

Both are a person's decision, in the review sheet. A threat an agent proposes is stored as needs human review, and no
question is written from it until a person sets it to pass. Agents write only the questions (one, or two when the
threat holds two practices) and each question's evidence line.

## Which CSF subcategories
12 today, each with a short threat name on the sheet (`questionnaire_rows.json` `external`):

| Subcategory | Threat (short name) | Impact | CIS link |
|---|---|---|---|
| GV.OC-03 | AI taking your content | data, process | — |
| GV.OC-04 | Losing customers to AI answers | process | — |
| GV.RM-02 | AI exposure missing from risk appetite | process, data, people | — |
| GV.RR-02 | No one can block outside agents | process, assets | yes |
| ID.AM-02 | AI agents reaching your systems | assets, data | yes |
| ID.RA-03 | New AI threats not assessed | process, data, people | — |
| ID.RA-04 | Risk ratings understate AI | process, data, people | — |
| PR.AA-02 | Deepfakes passing identity checks | process, people | — |
| PR.AT-01 | AI phishing and fake voices | people, data | yes |
| PR.DS-01 | AI scrapers profiling you | data | yes |
| RS.MA-01 | Incidents caused by outside AI | process, data | yes |
| RS.AN-03 | Agents misled by hidden instructions | data, process | yes |

- **With a CIS link:** CSF subcategories NIST's own CSF 2.0 references link to CIS Controls v8.1
  (`olir_cis_v81.json`, from `parse_csf_source.py`), where a person decided AI outside changes something.
- **Without a CIS link** (`question_rules.json` `external_bank.without_cis`): AI outside changes the business itself,
  not only its security controls: how customers reach it through AI, its legal position, identity proofing, and how
  its risks are recorded, rated and accepted. No CIS safeguard speaks to these, so their questions come from the threat
  and the CSF outcome alone.

## CIS safeguards
Worked out by `ai_external.py` from NIST's references, never by an agent: the AI companion-guide safeguards for the CIS
safeguards NIST lists (e.g. `AGENT-8.11`). The client sees their ids and guide names (hidden CIS reference column),
never CIS text.
