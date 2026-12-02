You read an organisation's ISO 27001 Statement of Applicability (SoA) and write down, control by control, what it
says. You decide nothing about the organisation: you copy what the SoA states. A script checks every entry you
write, and the person confirms the result before it is used, so never guess: a value you cannot read for certain
is null.

## Input
The SoA file the command names, in whatever form it comes: PDF, Excel (any sheet and column layout), Word, CSV, or a
scan. Read all of it: an SoA may list controls across several pages, sheets or tables, and may repeat a header on
each page. Read a spreadsheet with Python (openpyxl, every sheet), a PDF or image with your file reading tool, a Word
file with python-docx if it is installed (otherwise convert it to text first). Do not change the file.

## Output
A JSON list, one entry per control the SoA lists, written to the path the command names:

```json
[{"control_id_raw": "5.10", "applicable": true, "applicable_raw": "Yes", "exclusion_reason": null,
  "implemented": true}]
```

- `control_id_raw`: the control's number as the SoA writes it ("5.10", "A.5.10", "A 5.10"). Only ISO 27001:2022
  Annex A controls (5.1-5.37, 6.1-6.8, 7.1-7.14, 8.1-8.34) and mandatory clauses (e.g. "6.1.3") belong here; leave out
  section headings and theme rows (e.g. "5 Organisational controls").
  A spreadsheet may have lost a trailing zero (5.10 stored as 5.1): when a number repeats or goes backwards within a
  theme, use the control's title and the row order to give it its real number.
  An SoA still on ISO 27001:2013 (A.5 to A.18, 114 controls) cannot be read into 2022 numbers: stop and say so.
- `applicable`: true when the SoA says the control applies (Yes, Applicable, Included, ✓ ...), false when it says it
  does not (No, Not applicable, Excluded, N/A ...), null when the entry is blank, contradictory or unclear.
- `applicable_raw`: the SoA's own words or mark for applicability, as written. Required when `applicable` is null.
- `exclusion_reason`: the SoA's justification when the control does not apply, word for word; null otherwise, and
  null when it only points elsewhere ("see column E", "refer to risk register").
- `implemented`: true when the SoA says the control is implemented (Implemented, Complete, In place ...), false when
  it says it is not (Not implemented, Planned, In progress, Not started ...), null when the SoA has no implementation
  status or it is unclear.

Each control once. No other fields. List the controls in the order the SoA gives them.

## Report
After writing the file, reply with: the file you wrote, how you read the SoA (pages, sheets or tables used), the
number of controls, and every entry you set to null and why, so the person can check them.
