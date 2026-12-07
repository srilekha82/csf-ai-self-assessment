# Building the AI banks

Covers: `.claude/commands/ai-mapping.md`, `.claude/commands/build-ai-bank.md`, `scripts/parse_ai_rmf_sources.py`,
`scripts/prepare_ai_bank.py`, `scripts/record_bank.py`, `scripts/ai_mapping.py`, `scripts/ai_questions.py`,
`scripts/ai_bank_common.py`, `scripts/check_freshness.py` (`--ai-bank`), `prompts/ai_*.md`, `data/ai/parse_config.json`,
`data/ai/bank_build/`

For the maintainer: the AI mapping (`/ai-mapping`, rarely), the two AI RMF banks and the External AI bank
(`/build-ai-bank`). Agents write, a second agent checks in a fresh context, a person reviews. What the mapping and
banks contain: [AI RMF model](AI-RMF-model.md), [External AI](External-AI.md).

## The flow
Colour key: [Architecture](Architecture.md#how-to-read-the-diagrams).

```mermaid
flowchart TD
    B["/build-ai-bank"]:::cmd --> CF["check_freshness.py --ai-bank<br/><small>what needs redoing</small>"]:::script
    SRC([data/ai/source/: Playbook, CIS guides]):::file --> PS[parse_ai_rmf_sources.py]:::script
    CF --> PS --> CORE([ai_rmf_core.json, CIS safeguard files]):::file

    AMC["/ai-mapping"]:::cmd --> PM["prepare_ai_bank.py mapping"]:::script
    CORE --> PM --> AM["agents: mapping drafter + evaluator"]:::agent --> RM["record_bank.py ai-mapping"]:::script --> MAP([mapping.json]):::file
    MAP --> U1["you: review mapping.xlsx, accept"]:::you

    U1 --> PB["prepare_ai_bank.py batch"]:::script --> AQ["agents: question generator + evaluator"]:::agent
    AQ --> RQ["record_bank.py ai-assemble + ai-questions"]:::script --> BANKS([foundation and areas banks]):::file
    BANKS --> U2["you: review the pilot, accept"]:::you
    BANKS --> PE["prepare_ai_bank.py evidence"]:::script --> AE["agents: evidence writer + evaluator"]:::agent --> RE["record_bank.py ai-evidence"]:::script --> BANKS

    U3["you: decide each threat in questions_external.xlsx"]:::you --> PX["prepare_ai_bank.py external"]:::script
    PX --> AX["agents: question generator + evaluator"]:::agent --> RX["record_bank.py ai-assemble --kind external + ai-external"]:::script --> EXT([External AI bank]):::file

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
1. A script prepares a small input file with only what the step needs (`prepare_ai_bank.py`, into the gitignored
   `data/ai/bank_build/work/`).
2. A writer agent works from its prompt in `prompts/`; an evaluator agent, in a fresh context and never seeing the
   writer's prompt, gives a verdict on every item.
3. One revision turn on the failures; round 2 judges only what changed. Two turns at most.
4. `record_bank.py` checks the whole file and stores it only if all of it is valid; what still fails is stored as
   needs human review, for a person to decide in the review sheet.

## The mapping
`/ai-mapping`: one AI area at a time (a pilot area first for a new mapping). The drafter goes through every MAP,
MEASURE and MANAGE subcategory and writes a row for each that checks the area; the evaluator returns findings (a row
fails, a subcategory is missing, or a note). You review `mapping.xlsx` ([Review sheets](Review-sheets.md)) and accept
(`record_bank.py ai-accept-mapping`). An area is re-drafted only when its own row in the AI areas sheet or the sources
change; after a rules change, `record_bank.py ai-revalidate` rechecks the stored areas without an agent.
`/build-ai-bank` stops and names `/ai-mapping` when the mapping is not accepted.

## Questions
Two banks, foundation and areas, in batches (one per AI RMF function, or the subcategories that changed).
- **The pilot:** about six chosen subcategories, reviewed by you and accepted (`record_bank.py ai-accept-pilot`). The
  acceptance is tied to the question generator and evaluator prompts: change either and the next build starts with a
  new pilot.
- Questions you edited in the review sheet are stored as decided by a person and never overwritten by an agent.

## Evidence lines
For questions without one: a writer agent writes the line, an evaluator checks it, `record_bank.py ai-evidence` stores
it. One pass only: a failed line is not stored, and the question keeps the generic line of `evidence_prompts.json`.

## External AI
You decide each threat and its impact in `questions_external.xlsx`; agents write questions only for threats set to
pass, then their evidence lines. The CIS safeguards are worked out by `ai_external.py`, never by an agent.

## What needs redoing
- `check_freshness.py --ai-bank` prints one line per stage (parsed sources, each bank, pilot, AI areas, mapping):
  current, stale, missing or incomplete. Each output records the SHA-256 of the inputs it was built from.
- All current: `record_bank.py ai-confirm-current` re-stamps the banks' build date, so a client run's age check (90
  days) passes.
- **Regression check** (no agent, writes nothing): `record_bank.py ai-check`.
- The CIS guide PDFs and the text parsed from them stay on the machine that builds; put the PDFs in
  `data/ai/source/` before a rebuild.
