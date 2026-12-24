# CSF track

Covers: `data/csf/scope_rules.json`, `data/csf/bank_rules.json`, `data/csf/csf2_core.json`, `data/csf/crosswalks/`,
`scripts/read_soa.py`, `templates/soa_template.xlsx`,
`data/common/prefill_rules.json`

How the CSF 2.0 sheet is made, and why. Building the banks: [Building the CSF banks](Building-the-CSF-banks.md).

## Questions come from CSET only
CSF is a mature practice, so its questions are never written here: they come from CISA's free assessment tool
[CSET](https://github.com/cisagov/cset), word for word.
- **The row's question** is CSET's own CSF 2.0 question for the subcategory (its `NCSF_V2` set, one per subcategory).
- **Cover in your answer** holds the sector's other CSET questions linked to the subcategory, word for word. When
  the subcategory is also asked on the External AI sheet, a line after Why it matters names its AI threat and that
  sheet, and the next line says why the outcome matters more with AI outside ([External AI](External-AI.md#why-the-outcome-matters-more)).
  CSET's question itself never changes.
- **Examples:** (the line that is "Show:" on the AI sheets) is NIST's implementation examples for the subcategory
  (`csf2_core.json`); no agent writes it. It shows the practice, not the evidence, so it is labelled Examples.
- If a bank has no question for a subcategory, the run asks a fixed fallback built from NIST's outcome text
  (`scope_rules.json`), and its summary counts these. A gap is closed by reading more of CSET, never by writing
  questions.

## Sectors
One bank per sector: finance, healthcare, manufacturing / OT, SaaS / cloud, consulting, other.
- CSET links sector questions to CSF 2.0 only for **finance** (ACET) and **SaaS / cloud** (SSG IT)
  (`bank_rules.json` `sector_by_model`). CSET's health and OT sets are not linked to CSF 2.0 in its public source, so
  the other sectors get CSET's CSF 2.0 question only.

## Certifications
ISO 27001 and PCI DSS set two hidden columns for the assessor, per subcategory, using NIST's crosswalks
(`data/csf/crosswalks/`). The question and bullets are the same with or without a certification, and Status is never
pre-filled. A `confirmatory` row starts its Cover in your answer with a ✓ line: a short answer naming the evidence
(e.g. the control in the SoA) is enough; the Read me says so when a certification is held.

| State | Question type | Confidence |
|---|---|---|
| GOVERN function | `full_discovery` | high |
| No certification, or none that maps to the subcategory | `full_discovery` | high |
| A certification held has related controls | `confirmatory`: its evidence may be enough | low |

With several certifications the most demanding type wins (`scope_rules.json` `states`; applied by
`compute_scope.py`).

## The SoA
The ISO 27001 Statement of Applicability is **not read in Stage 1**: it is evidence for the
answers. Stage 2 reads it with `read_soa.py`, best effort, to prefill the CSF rows:

- **Our SoA template** (`templates/soa_template.xlsx`): one row per Annex A control (A.5.1 to A.8.34), with
  Applicable, Reason, Implementation status (Implemented / Partial / Planned / Not implemented), How it is implemented,
  Owner and Evidence. The reliable path.
- **Another SoA in Excel, CSV or Word:** every Excel sheet, the CSV file or every Word table is read by its column
  names (`data/common/prefill_rules.json` `header_synonyms`, e.g. "Control ID", "Applicability", "Justification").
  A table needs a control column and an applicability, status or tick column; a tick column is one such as
  "Excluded" or "Planned" where an X sets the value (`tick_columns`).
- **Any other layout, running text or a PDF with text:** read by the [local model](Local-model.md), when one is set; the
  SoA's words are copied as written.
- **Anything else** (a scanned PDF; without a local model any PDF or unclear layout): not read; the run carries on with no SoA prefill. A PDF's table can be
  copied into our template.

A new SoA wording (a column name, a status word) is a line in `prefill_rules.json`, not a code change; a new file
format is one small function in `read_soa.py` (`TABLE_READERS`). Each supported shape has a test in
`tests/test_read_soa.py`.

Each control id is checked against the ISO 27001:2022 controls; a number Excel stored as a number (5.1 for 5.10) is
skipped when two controls fit. A value it cannot read is kept as unknown with the SoA's own words, never guessed. It
writes `soa_parsed.json` and `soa_read_note.md` (what was read and skipped, for a person to check) into the run
folder.

On each CSF row, `prefill.py` lists the Annex A controls NIST's ISO 27001 crosswalk maps to the row and the SoA has,
gaps first, one line each in the Note ("A.5.15 (Partial): how it is implemented", or "(not applicable)" with
the SoA's reason), the Implemented ones together on one line ("A.5.1, A.8.2 (Implemented)"); their owners go in Who does it, and the documents the SoA names as evidence go on the Documents sheet as the client's own (Y01, …) and by ID in Evidence. A category row gets the controls of all its quick lines; quick lines and short rows get nothing. A row mapped only to clauses 4 to 10
(7 rows) says it is covered by the certification, not by an SoA control. Wording: `prefill_rules.json` `csf`. No agent
reads a client's SoA. Other SoA layouts are tried out in `tests/test_read_soa.py`.
