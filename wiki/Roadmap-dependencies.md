# Roadmap dependencies

Covers: `scripts/dependencies.py`, `scripts/dependency_harness.py`, `data/harnesses/dependency_tree.json`, `prompts/dependency_tree_*.md`, `data/common/dependencies.json`, `.claude/commands/dependencies.md`

The roadmap orders steps by priority, then gap. Priority says what matters most, not what has to exist first. The
dependency tree (`data/common/dependencies.json`) adds that path: each step shows what it builds on and what needs it, and
the roadmap lists once the foundations to come back to. A link never delays a step and never adds work. The tree is
drafted by agents from NIST's texts, checked by a script and by a second agent, and decided by you. Only the roadmap
reads it: scoring does not, so a change needs a new `/report`, not a new score.

## What a link is
`prerequisite -> dependant`, both of one framework. Each side is a function (`GV`, `MAP`), a category (`ID.AM`,
`MAP 1`) or a subcategory (`ID.AM-01`, `MAP 1.5`); a function or category covers every subcategory under it, so a few
links make a tree: an outcome can have several prerequisites and several dependants, and a prerequisite's own
prerequisites count too.

| Field | Values |
|---|---|
| `kind` | `dependency`: a forward link, it orders the roadmap. `feedback`: lessons, monitoring or improvement flowing back (CSF: RS and RC to ID.IM; AI RMF: MANAGE 4, MEASURE 3-4 back to MAP or GOVERN). Shown as "Improves", never used to order, never counted as a cycle |
| `strength` | Of a dependency only. `parallel`: nothing moves; the prerequisite is listed once in the roadmap's Foundations (start the dependant's work now; check it against the foundation once that reaches its level). For GOVERN's links to the other functions, always: governance takes long, so work starts on the outcome as NIST writes it and is aligned once the organisation's own policy exists. `order` (the default): within a phase the prerequisite comes first; phases do not change. `move`: the prerequisite is pulled up to the dependant's phase; only for a hard prerequisite, between two subcategories |
| `basis` | `nist_stated`: a NIST text names the other side; `source` and `quote` say where. `own_judgement`: our reasoning, in `why` ("uses the output of ID.AM: you protect what you know you have") |

**Narrower links.** A narrower link inside a broader one of the same strength would change nothing, so the script refuses
it, with one exception: an `order` link that names a narrower prerequisite (MAP 2.3 -> MEASURE 2.1, inside MAP ->
MEASURE). A step's "Builds on" lists those first, so it starts with the outcomes that matter most to it.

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
`roadmap_rules.json` `dependency_rules.sources`; the script must find the quote in the source:

| Source | Text | What it gives |
|---|---|---|
| `ai_rmf_outcome` | `data/ai/ai_rmf_core.json` outcomes (from the Playbook), for the subcategories under either side | Function references, e.g. MEASURE 1.1 "enumerated during the Map function" |
| `ai_rmf_suggested_actions` | the Playbook's suggested actions, the same way | A few outcome references |
| `ai_rmf_profile_template` | NIST's AI RMF profile template (its function descriptions) | GOVERN "enables the other functions"; MANAGE "as defined by the govern function" |
| `ai_rmf_1_0` | `data/ai/source/NIST.AI.100-1.pdf` (AI RMF 1.0, section 5) | The function order: "After instituting the outcomes in GOVERN, most users of the AI RMF would start with the MAP function and continue to MEASURE or MANAGE" |
| `csf_outcome` | `data/csf/csf2_core.json` outcomes, for the subcategories under either side | A few outcomes that name another category, e.g. GV.PO-01 "based on organizational context" |
| `csf_2_0` | `data/csf/source/NIST.CSWP.29.pdf` (CSF 2.0, section 2) | GOVERN informs the others; the functions run concurrently |

CSF outcomes seldom name each other, so most CSF links beyond GV first are own judgement. That is expected.

## Change the tree
With Claude: `/dependencies GV.OV "MAP 3"`. It runs on the one harness process ([Harnesses](Harnesses.md)):
- **One item** is one category with every link into it or its subcategories, or one whole function with every link into the
  function itself (51 items). So the evaluator can also say what is missing.
- **Both agents** read `prompts/dependency_tree_rules.md` (D1–D8) and get NIST's text of every outcome, the AI RMF texts
  under the item that name another outcome, and the links of the items around it (a category's function, a function's
  categories). Only the drafter sees the stored links.
- **Every change waits for you** (`always_review`) in `data/common/authoring/review_dependency_tree.xlsx`: pass, redraft
  with a note, or keep_old. The sheet says which links a draft adds, drops or changes. What is stored is always your
  decision, so the tree does not say who decided a link.

## The checks (a script, not an agent)
`dependencies.py` holds them, for the harness, on a draft put into the whole tree, and for the data checks, on the stored
tree: every id is a real function, category or subcategory (CSF 1.1 items withdrawn in 2.0 are not); the two sides do not
overlap; a link has the fields of its kind and basis and no others; no link is there twice or already said by a broader
one; GOVERN's links to other functions, and no others, are `parallel`; a `move` joins two subcategories; no dependency runs back
into GOVERN, or into MAP from MEASURE or MANAGE; every quote is found in its source; and no cycle among the dependency links once
expanded to subcategories (feedback links left out). `roadmap.py` refuses a tree with a cycle.
