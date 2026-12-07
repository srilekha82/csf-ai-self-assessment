# Making a questionnaire

Covers: `.claude/commands/generate-questions.md`, `.claude/commands/csf-questionnaire.md`,
`.claude/commands/ai-questionnaire.md`, `scripts/intake.py`, `scripts/check_bank_age.py`, `scripts/compute_scope.py`,
`scripts/pick_questions.py`, `scripts/write_questionnaire.py`

How one client run goes, from intake to `questionnaire_<org>.xlsx`. What the file contains:
[The questionnaire](The-questionnaire.md). No agent judges anything in a client run: the questions were checked when
the banks were built, and the picking is fixed rules.

## The flow
Colour key: [Architecture](Architecture.md#how-to-read-the-diagrams).

```mermaid
flowchart TD
    GQ["/generate-questions"]:::cmd --> IN[intake.py]:::script
    IN --> CI([csf_intake_&lt;org&gt;.json]):::file
    IN --> AI([ai_intake_&lt;org&gt;.json]):::file
    CI --> AGE["check_bank_age.py<br/><small>reads the banks' build dates</small>"]:::script
    AGE -- "a bank is missing or too old" --> STOP["stop: run /build-csf-bank or /build-ai-bank"]:::stop
    AGE -- ok --> CQ["/csf-questionnaire"]:::cmd
    AGE -- ok --> AQ["/ai-questionnaire"]:::cmd

    CQ --> SC[compute_scope.py]:::script --> SCJ([csf_scope.json]):::file
    SCJ --> PC["pick_questions.py --framework csf<br/><small>the sector's CSF bank</small>"]:::script --> CR([csf_rows.json]):::file

    AQ --> PA["pick_questions.py --framework ai<br/><small>the two AI RMF banks, questionnaire_rows.json</small>"]:::script
    AI --> PA --> AR([ai_rows.json]):::file
    AQ --> PE["pick_questions.py --framework external<br/><small>the External AI bank</small>"]:::script --> ER([external_rows.json]):::file

    CR --> WQ[write_questionnaire.py]:::script
    AR --> WQ
    ER --> WQ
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
| Bank age check | Stops if a bank the run uses is missing or older than its limit; never rebuilds | [`check_bank_age.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/check_bank_age.py) |
| CSF scope | A hidden question type and confidence per CSF subcategory, from the certifications | [`compute_scope.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/compute_scope.py) |
| CSF rows | One row per CSF subcategory from the sector's bank | [`pick_questions.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/pick_questions.py) `--framework csf` |
| AI RMF rows | One row per AI RMF subcategory the client's role and AI areas call for | `pick_questions.py --framework ai` |
| External AI rows | Every reviewed External AI subcategory, one row each | `pick_questions.py --framework external` |
| Write | Each sheet into the workbook; the Read me and hidden Run sheet every time | [`write_questionnaire.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/write_questionnaire.py) |

The command files hold the exact calls:
[`/generate-questions`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/generate-questions.md),
[`/csf-questionnaire`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/csf-questionnaire.md),
[`/ai-questionnaire`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/ai-questionnaire.md).

## Redoing one sheet
On an existing run folder, `/csf-questionnaire <run_dir>` redoes the CSF sheet and `/ai-questionnaire <run_dir>` the AI
RMF, AI systems and External AI sheets. Each replaces only its own sheets, in any order. A new intake needs a new run
(`intake.py write --replace` overwrites one, and the folder's later files are then out of date).

## What lands in the run folder
`runs/<Org>_<date>/`; `<org>` in file names is the folder name without the date. It holds client data: never commit it.

| Files | What |
|---|---|
| `csf_intake_<org>.json`, `ai_intake_<org>.json` | The intake answers; every later step reads them |
| `csf_scope.json` | Question type, reason and confidence per CSF subcategory (for the assessor) |
| `ai_scope.json` | Why each AI RMF subcategory was picked or left out |
| `*_questions_draft*.json` | Every bank question picked, per subcategory: the record of what was asked and why |
| `csf_rows.json`, `ai_rows.json`, `external_rows.json` | The rows each sheet shows |
| `*_bank_used*.json` | Copies of the banks used, so answers can be matched to the exact questions |
| `questionnaire_<org>.xlsx` | The deliverable |
| `audit.jsonl` | The run's timeline ([Audit and traceability](Audit-and-traceability.md)) |
