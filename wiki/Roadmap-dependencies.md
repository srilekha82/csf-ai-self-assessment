# Roadmap dependencies

Covers: `scripts/dependencies.py`, `scripts/record_dependencies.py`, `prompts/dependency_*.md`, `data/common/dependencies.json`, `.claude/commands/dependencies.md`

The roadmap orders steps by priority, then gap. Priority says what matters most, not what has to exist first. The
dependency tree (`data/common/dependencies.json`) adds that path: each step shows what it builds on and what needs it, and
the roadmap lists once the foundations to come back to. A link never delays a step and never adds work. The tree is drafted by agents from NIST's
texts, checked by a script and accepted by you, like the AI mapping. Until a tree is accepted the file is empty and the
roadmap uses priority and gap only. Scoring reads the tree too: a governance outcome (GV, GOVERN) borrows its priority
from the outcomes it blocks or runs in parallel with ([Scoring](Scoring.md#priority-and-target)), so accepting a new
tree can change governance priorities: rescore open runs.

## What a link is
`prerequisite -> dependant`, both of one framework. Each side is a function (`GV`, `MAP`), a category (`ID.AM`,
`MAP 1`) or a subcategory (`ID.AM-01`, `MAP 1.5`); a function or category covers every subcategory under it, so a few
links make a tree: an outcome can have several prerequisites and several dependants, and a prerequisite's own
prerequisites count too.

| Field | Values |
|---|---|
| `kind` | `dependency`: a forward link, it orders the roadmap. `feedback`: lessons, monitoring or improvement flowing back (CSF: RS and RC to ID.IM; AI RMF: MANAGE 4, MEASURE 3-4 back to MAP or GOVERN). Shown as "Improves", never used to order, never counted as a cycle |
| `strength` | `parallel`: nothing moves; the prerequisite is listed once in the roadmap's Foundations (start the dependant's work now; check it against the foundation once that reaches its level). For GOVERN's links: governance takes long, so work starts on the outcome as NIST writes it and is aligned once the organisation's own policy exists. `order` (the default): within a phase the prerequisite comes first; phases do not change. `move`: the prerequisite is pulled up to the dependant's phase; only for a hard prerequisite, confirmed by you in review |
| `level` | The broader side's level: function, category, subcategory |
| `basis` | `nist_stated`: a NIST text names the other side; `source` and `quote` say where. `own_judgement`: our reasoning, in `why` ("uses the output of ID.AM: you protect what you know you have") |
| `decided_by` | `drafter`, or `maintainer` when you changed or added the link in review |

## How the two frameworks flow
- **AI RMF 1.0:** GOVERN is "a cross-cutting function to inform and be infused throughout the other three functions"
  (NIST AI 100-1); after it, MAP sets the context and finds
  the risks, MEASURE assesses them, MANAGE treats them. Base: GOVERN -> MAP, MEASURE, MANAGE (`parallel`), MAP ->
  MEASURE and MANAGE (`order`). The process is iterative, so none is `move`.
- **CSF 2.0:** GOVERN "informs how an organization will implement the other five Functions", and "the Functions should
  be addressed concurrently" (NIST CSWP 29). So GV -> every function is `parallel`, and the rest are output-to-input
  links at category level, each own judgement: ID.AM -> PR and DE.CM, ID.RA -> PR and DE.AE, RS.MA -> RC.RP, and
  others of the same kind.

## External AI
External AI is a threat from AI used by others, and each External AI answer belongs to the CSF outcome that counters
it. So an External AI step builds on that outcome only, never on the tree's links: if the control is below the level
the step aims for, the control's steps are pulled up and built first (`roadmap_rules.json`
`dependency_rules.external_ai`, a `move`); if the control is in place, the AI-specific gap is the only work.

## Where "NIST-stated" comes from
`roadmap_rules.json` `dependency_rules.sources`; the check must find the quote in the source:

| Source | Text | What it gives |
|---|---|---|
| `ai_rmf_outcome` | `data/ai/ai_rmf_core.json` outcomes (from the Playbook), for the subcategories under either side | Function references, e.g. MEASURE 1.1 "enumerated during the Map function" |
| `ai_rmf_suggested_actions` | the Playbook's suggested actions, the same way | A few outcome references |
| `ai_rmf_profile_template` | NIST's AI RMF profile template (its function descriptions) | GOVERN "enables the other functions"; MANAGE "as defined by the govern function" |
| `ai_rmf_1_0` | `data/ai/source/NIST.AI.100-1.pdf` (AI RMF 1.0, section 5) | The function order: "After instituting the outcomes in GOVERN, most users of the AI RMF would start with the MAP function and continue to MEASURE or MANAGE" |
| `csf_2_0` | `data/csf/source/NIST.CSWP.29.pdf` (CSF 2.0, section 2) | GOVERN informs the others; the functions run concurrently |

CSF outcomes never name each other, so almost every CSF link beyond GV first is own judgement. That is expected.

## Build, review, accept
With Claude: `/dependencies csf` or `/dependencies ai_rmf`. It runs:
1. `record_dependencies.py input <f>`: the drafter's input, built each time from the one copy of NIST's texts
   (`csf2_core.json`, `ai_rmf_core.json`, the same files the questions and scoring use) into `dependency_build/work/`,
   which is not committed.
2. A drafter (`prompts/dependency_drafter.md`) and an evaluator (`prompts/dependency_evaluator.md`), fresh agents.
3. `record_dependencies.py record <f> <links> --evaluation <eval> --model <m>`: recorded like every agent output
   (`audit.record_agent_output`): the whole file is rejected if a link is broken (an unknown id, a value not
   allowed, a repeat, overlapping sides); a quote not found, a missing why or a cycle is kept and marked for review; and a write-once record in
   `dependency_build/judgement_log/` keeps what the drafter handed in, the evaluation, the model and the prompt hashes.
   Then the draft, with a link marked
   needs_human_review when the evaluator failed it, a check fails, it is a `move`, or a GOVERN link to another
   function is not `parallel`; the evaluator's missing links are added, marked too. It exports the review sheet,
   `data/common/authoring/dependencies.xlsx`.

You review the sheet (filter Status = needs_human_review), change, drop or add links, and set Status to pass. Then:
```bash
.venv/bin/python ./scripts/sheet_io.py import dependencies
```
```bash
.venv/bin/python ./scripts/record_dependencies.py check --draft
```
```bash
.venv/bin/python ./scripts/record_dependencies.py accept
```
`accept` refuses until the sheet is imported, every check passes and every link is pass. It sets `decided_by`:
drafter or evaluator if the link is as that agent handed it in (the framework's latest judgement record), maintainer if
you changed or added it. It writes a write-once record of the accepted tree to the judgement log, then removes the
review copies (`dependencies_draft.json`, `dependencies.xlsx`), so `dependencies.json` is the one copy of the tree. A
later draft of one framework starts from the accepted links of the other.

One evaluator pass, not the two rounds of the AI bank builds: you review every flagged link yourself
(`DESIGN_RULES.md` records this exception).

## The checks (a script, not an agent)
Every id is a real function, category or subcategory (CSF 1.1 items withdrawn in 2.0 are not); the two sides do not
overlap; the level matches the ids; no link repeats; every NIST-stated link has a source and a quote found in it;
every own-judgement link has a why; and no cycle among the dependency links once expanded to subcategories (feedback
links left out). `dependencies.py` holds them; the data checks run them on the accepted tree, and `roadmap.py` refuses
a tree with a cycle.
