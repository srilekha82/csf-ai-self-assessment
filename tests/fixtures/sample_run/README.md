# Sample run: the contract between Stage 2 and Stage 3

Made from the design before any code (Build specs, "Before the tracks start"). A healthcare organisation with regulated
data, recovery time a week or more, ISO 27001 with an SoA, and two vendor AI systems (a patient triage chatbot with
harm to people, and invoice scanning rated Medium). Nine rows, chosen to hit every rule once.

- `Sample_2026-12-09/`: the run folder as scoring reads it. `filled_questionnaire_Sample.xlsx` (with its AI systems
  sheet), the rows, scope and intake files, `soa_parsed.json`, and `prefill_cells.json` (what the prefill wrote, by
  sheet, row and column). The scope files hold only the sample's rows; rows of the templates outside them stay blank.
- `expected/`: the two final profiles, filled by hand from the rules. Stage 2's test runs `score.py` on the run folder
  and accepts it; the result must match these cell for cell (values and the review fills). Stage 3 builds and tests
  against them.
- `rules/`: the frozen copy of the rule files the expected values were worked out from. Each track adds the other rule
  files it reads, so tuning the real files never breaks the tests.
