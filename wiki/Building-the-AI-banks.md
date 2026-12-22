# Building the AI banks

Covers: `.claude/commands/ai-mapping.md`, `.claude/commands/build-ai-bank.md`, `scripts/parse_ai_rmf_sources.py`,
`scripts/prepare_ai_bank.py`, `scripts/record_bank.py`, `scripts/ai_mapping.py`, `scripts/ai_questions.py`,
`scripts/ai_bank_common.py`, `scripts/check_freshness.py` (`--ai-bank`), `prompts/ai_external_*.md`,
`data/ai/bank_build/`, `data/ai/banks/`, `data/ai/ai_rmf_core.json`

For the maintainer: the AI mapping (`/ai-mapping`, rarely), the two AI RMF banks and the External AI bank
(`/build-ai-bank`). Agents write, a second agent checks in a fresh context, a person reviews. What the mapping and
banks contain: [AI RMF model](AI-RMF-model.md), [External AI](External-AI.md).

## The flow
Colour key: [Architecture](Architecture.md#how-to-read-the-diagrams).

```mermaid
flowchart TD
    B["/build-ai-bank"]:::cmd --> CF["check_freshness.py --ai-bank<br/><small>what needs redoing</small>"]:::script
    SRC([data/ai/source/: Playbook]):::file --> PS[parse_ai_rmf_sources.py]:::script
    CF --> PS --> CORE([ai_rmf_core.json]):::file

    AMC["/ai-mapping"]:::cmd --> PM["harness.py<br/><small>ai_rmf_mapping</small>"]:::script
    CORE --> PM --> AM["agents: mapping drafter + evaluator"]:::agent --> RM["harness.py: review sheet, import"]:::script --> MAP([mapping.json]):::file
    MAP --> U1["you: accept the mapping"]:::you

    U1 --> PB["harness.py<br/><small>ai_rmf_questions</small>"]:::script --> AQ["agents: question drafter + evaluator"]:::agent
    AQ --> U2["you: review sheet"]:::you --> RQ["harness.py: import"]:::script --> BANKS([foundation and areas banks]):::file

    U3["you: decide each threat in questions_external.xlsx"]:::you --> PX["prepare_ai_bank.py external"]:::script
    PX --> AX["agents: question generator + evaluator"]:::agent --> RX["record_bank.py ai-assemble + ai-external"]:::script --> EXT([External AI bank]):::file

    classDef cmd fill:#e5e7eb,stroke:#6b7280,color:#111
    classDef script fill:#dbeafe,stroke:#2563eb,color:#111
    classDef agent fill:#ffedd5,stroke:#ea580c,color:#111
    classDef you fill:#dcfce7,stroke:#16a34a,color:#111
    classDef file fill:#f9fafb,stroke:#9ca3af,color:#111
```

The exact calls and the order of steps are in the command files:
[`/ai-mapping`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/ai-mapping.md) and
[`/build-ai-bank`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/build-ai-bank.md).
Each script's header says what it reads and writes.

## The loop every agent step follows
The mapping and the AI RMF questions run on the shared [harness process](Harnesses.md). The External AI questions still
run on the older loop below.
1. A script prepares a small input file with only what the step needs (`prepare_ai_bank.py`, into the gitignored
   `data/ai/bank_build/work/`).
2. A writer agent works from its prompt in `prompts/`; an evaluator agent, in a fresh context and never seeing the
   writer's prompt, gives a verdict on every item.
3. One revision turn on the failures; round 2 judges only what changed. Two turns at most.
4. `record_bank.py` checks the whole file and stores it only if all of it is valid; what still fails is stored as
   needs human review, for a person to decide in the review sheet.

## The mapping
`/ai-mapping`, on the [AI RMF mapping harness](Harnesses.md#the-ai-rmf-mapping-harness): one item is one AI area in one
function. The drafter writes a row for each subcategory that checks the area, the evaluator judges them, and every
change waits for you in the harness's review sheet. Then you accept the whole mapping
(`record_bank.py ai-accept-mapping`). An area is re-drafted only when its own row in the AI areas sheet or the sources
change; after a rules change, `record_bank.py ai-revalidate` rechecks the stored areas without an agent.
`/build-ai-bank` stops and names `/ai-mapping` when the mapping is not accepted.

## Questions
Two banks, foundation and areas, on the [AI RMF questions harness](Harnesses.md#the-ai-rmf-questions-harness): one item is
one subcategory with all its questions. `/build-ai-bank` has the missing ones drafted, and those whose mapping rows
changed. What passes is stored; what still fails waits for you in `authoring/review_ai_rmf_questions.xlsx`.
- **To change a question yourself:** `questions_foundation.xlsx` or `questions_areas.xlsx`, then `sheet_io.py import`. It is
  stored as decided by you.
- **Afterwards, the rows:** a questionnaire row names its bank questions by number, so redraft the rows of the subcategories
  that changed (`/harness questionnaire_rows <ids>`).

## Show lines
Bank questions carry no evidence line. What the client is asked to show is the "Show:" line of its row in
`questionnaire_rows.json`, written with the row. After a rebuild, rows for new subcategories are drafted by
`/harness questionnaire_rows` (`--missing`; changed ones by id, with your agreement to replace them) ([Harnesses](Harnesses.md)).

## External AI
You decide each threat and its impact in `questions_external.xlsx`; agents write questions only for threats set to
pass.

## What needs redoing
- `check_freshness.py --ai-bank` prints one line per stage (parsed sources, each bank, AI areas, mapping):
  current, stale, missing or incomplete. Each output records the SHA-256 of the inputs it was built from.
- All current: `record_bank.py ai-confirm-current` re-stamps the banks' build date, so a client run's age check (90
  days) passes.
- **Regression check** (no agent, writes nothing): `record_bank.py ai-check`. It also lists the stored questions whose words
  break the rules (who does it, where it is recorded, building words a user reads).
