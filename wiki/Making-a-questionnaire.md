# Making a questionnaire

Covers: `.claude/commands/generate-questions.md`, `.claude/commands/csf-questionnaire.md`,
`.claude/commands/ai-questionnaire.md`, `scripts/intake.py`, `scripts/check_bank_age.py`, `scripts/priority_intake.py`,
`scripts/compute_scope.py`, `scripts/pick_questions.py`, `scripts/write_questionnaire.py`, `scripts/documents.py`

How one client run goes, from intake to `questionnaire_<org>.xlsx`. What the file contains:
[The questionnaire](The-questionnaire.md). No agent judges anything in a client run: the questions were checked when
the banks were built, and the picking is fixed rules. It runs as Python steps ([With Python](#with-python)) or through the Claude commands; both run the same scripts.

## The flow
Colour key: [Architecture](Architecture.md#how-to-read-the-diagrams).

```mermaid
flowchart TD
    GQ["/generate-questions"]:::cmd --> IN[intake.py]:::script
    IN --> CI([csf_intake_&lt;org&gt;.json]):::file
    IN --> AI([ai_intake_&lt;org&gt;.json]):::file
    CI --> AGE["check_bank_age.py<br/><small>reads the banks' build dates</small>"]:::script
    AGE -- "a bank is missing, or too old (setting stop)" --> STOP["stop: run /build-csf-bank or /build-ai-bank"]:::stop
    AGE -- ok --> PI["priority_intake.py<br/><small>every outcome's priority from the intake</small>"]:::script
    PI --> PIJ([priority_intake.json]):::file
    PIJ --> CQ["/csf-questionnaire"]:::cmd
    PIJ --> AQ["/ai-questionnaire"]:::cmd

    CQ --> SC[compute_scope.py]:::script --> SCJ([csf_scope.json]):::file
    SCJ --> PC["pick_questions.py --framework csf<br/><small>the sector's CSF bank, the External AI threats</small>"]:::script --> CR([csf_rows.json]):::file

    AQ --> PA["pick_questions.py --framework ai<br/><small>the two AI RMF banks, questionnaire_rows.json</small>"]:::script
    AI --> PA --> AR([ai_rows.json]):::file
    AQ --> PE["pick_questions.py --framework external<br/><small>the External AI bank</small>"]:::script --> ER([external_rows.json]):::file

    CR --> WQ[write_questionnaire.py]:::script
    AR --> WQ
    ER --> WQ
    PIJ --> WQ
    WQ --> X([questionnaire_&lt;org&gt;.xlsx]):::file

    classDef cmd fill:#e5e7eb,stroke:#6b7280,color:#111
    classDef script fill:#dbeafe,stroke:#2563eb,color:#111
    classDef file fill:#f9fafb,stroke:#9ca3af,color:#111
    classDef stop fill:#fee2e2,stroke:#dc2626,color:#111
```

## The steps
Each step's detail is in the file it links to.

| Step | What it does | Detail |
|---|---|---|
| Intake | Asks the numbered menus once; writes the two intake files into a new run folder | [`intake.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/intake.py) |
| Bank age check | Prints the version and the questions' build date; stops if a bank the run uses is missing, and stops or warns if one is [older than its limit](#how-old-the-questions-may-be); never rebuilds | [`check_bank_age.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/check_bank_age.py) |
| Priority from the intake | Every outcome's priority (CSF and AI RMF) and its Why it matters line, from the intake alone; written once (kept when the intake is unchanged). It sets each line's kind and the Priority column | [`priority_intake.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/priority_intake.py) |
| CSF scope | A hidden question type and confidence per CSF subcategory, from the certifications | [`compute_scope.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/compute_scope.py) |
| CSF rows | One row per CSF subcategory from the sector's bank; where External AI covers it, also the threat's name and why it matters more, from the External AI bank | [`pick_questions.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/pick_questions.py) `--framework csf` |
| AI RMF rows | One row per AI RMF subcategory the client's role and AI areas call for | `pick_questions.py --framework ai` |
| External AI rows | Every reviewed External AI subcategory, one row each | `pick_questions.py --framework external` |
| Write | Each sheet into the workbook: lines laid out by kind (full, category, quick, short), the Priority column, the usual documents (`documents.py`) and the Documents sheet; the AI usage sheet's starter rows; the Read me and hidden Run sheet every time. Its summary line gives the workbook's required items and the limit (100). Stops, writing nothing and logging it, if `priority_intake.json` is missing or the workbook would be over the limit | [`write_questionnaire.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/write_questionnaire.py) |

The command files hold the exact calls:
[`/generate-questions`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/generate-questions.md),
[`/csf-questionnaire`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/csf-questionnaire.md),
[`/ai-questionnaire`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/ai-questionnaire.md).

## How old the questions may be
`data/metadata.json` `question_banks` has the limits (CSF and AI, in days) and `when_too_old`, what happens past them
when a new questionnaire is made (never at scoring or reports):
- `stop`: no questionnaire until the bank is rebuilt; the command to run is named. For a maintainer's repo.
- `warn`: the run says the questions are old and what the person can do (check for a newer version, or carry on), and
  carries on. For someone who cannot rebuild a bank.

The date shown is the build date of the bank that reaches its limit first.

## With Python
The same run as the Claude commands above, as Python steps (`run.py new` asks the intake and runs them all: [Running a client](Running-a-client.md#with-runpy)). From the repo root:

```bash
P=.venv/bin/python
$P ./scripts/intake.py menu
```
It prints every numbered menu; a line marked "ask only if…" is left out unless that holds (`--regulated-check 1`
confirms a finance or healthcare organisation without regulated data; otherwise pick the data kinds again). Then, with your numbers:

```bash
$P ./scripts/intake.py write --org "<name>" --sector N --certs "N N" --data-sensitivity "N N" --business-criticality N \
    --people-harm N --supplier-reliance "N N" --physical-equipment N [--regulated-check 1] --ai-in-use N \
    [--role N [--built-on-existing-model N --given-to-others N] --ai-usage "N N" --ai-components "N N"] --ai-energy N
```
It prints the run folder, `runs/<Org>_<date>` (`<org>` below is the folder name without the date). Then:

```bash
$P ./scripts/check_bank_age.py --run runs/<Org>_<date>
$P ./scripts/priority_intake.py runs/<Org>_<date>
$P ./scripts/compute_scope.py runs/<Org>_<date>
$P ./scripts/pick_questions.py runs/<Org>_<date> --framework csf
$P ./scripts/write_questionnaire.py runs/<Org>_<date>/csf_rows.json runs/<Org>_<date>/questionnaire_<org>.xlsx
$P ./scripts/pick_questions.py runs/<Org>_<date> --framework ai
$P ./scripts/write_questionnaire.py runs/<Org>_<date>/ai_rows.json runs/<Org>_<date>/questionnaire_<org>.xlsx --framework ai
$P ./scripts/pick_questions.py runs/<Org>_<date> --framework external
$P ./scripts/write_questionnaire.py runs/<Org>_<date>/external_rows.json runs/<Org>_<date>/questionnaire_<org>.xlsx --framework external
```
If `check_bank_age.py` stops, a bank needs rebuilding: that is maintenance, done with Claude. The whole client run, prefill to reports, is on
[Running a client end to end](Running-a-client.md).

## Redoing one sheet
On an existing run folder, `/csf-questionnaire <run_dir>` redoes the CSF sheet and `/ai-questionnaire <run_dir>` the AI
RMF, AI usage and External AI sheets. Each replaces only its own sheets, in any order. A new intake needs a new run
(`intake.py write --replace` overwrites one, and the folder's later files are then out of date).

## What lands in the run folder
`runs/<Org>_<date>/`; `<org>` in file names is the folder name without the date. It holds client data: never commit it.

| Files | What |
|---|---|
| `csf_intake_<org>.json`, `ai_intake_<org>.json` | The intake answers; every later step reads them |
| `priority_intake.json` | Every outcome's priority from the intake and why (scoring later writes `priority_scored.json` with the AI usage sheet; the answer check compares them) |
| `tool_version.json` | The version used, the questions' build date and whether they were past their limit; the report's hub shows the first two |
| `csf_scope.json` | Question type, reason and confidence per CSF subcategory (for the assessor) |
| `ai_scope.json` | Why each AI RMF subcategory was picked or left out |
| `csf_rows.json`, `ai_rows.json`, `external_rows.json` | The rows each sheet shows; each row's `picked` lists the bank questions behind it (not written to the workbook) |
| `*_bank_used*.json` | Copies of the banks used, so the picked questions can be read back later |
| `questionnaire_<org>.xlsx` | The deliverable |
| `audit.jsonl` | The run's timeline ([Audit and traceability](Audit-and-traceability.md)) |
