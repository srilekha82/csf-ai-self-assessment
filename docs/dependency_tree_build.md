# Dependency tree build spec: the order of the roadmap

Agreed with the user on 10 Dec 2026 while reviewing Stage 3 (PR #121). Branch `claude/dependency-tree`, one PR, built
after Stage 2 (PR #122) and Stage 3 (PR #121) are merged: it reads and changes their files.

## Why

The roadmap (Stage 3, `scripts/roadmap.py`) orders the steps by priority, then gap. Priority says what matters most; it
does not say what has to exist first. A dependency tree adds that: "A before B" pulls A's steps up to B's phase and
lists them first, so a Critical outcome's foundations are not left for later. It gives the client a path to follow, not
only a list of gaps. It never adds work and never moves a step later.

The first draft (19 single links, in `claude/reports` history, commit 72cb090) was removed on review: several pinned one
MAP outcome where NIST's text names the whole MAP function, and one (MAP 1.5 -> GOVERN 1.3) ran against NIST's order.
This spec replaces it with a tree built from NIST's structure, every link traceable to its source and reviewed by the
maintainer before the roadmap uses it.

## Ground rules

- Read `CLAUDE.md` and `DESIGN_RULES.md` first. A client run is scripts only, never an agent: agents draft the tree at
  build time; the roadmap only reads the accepted file.
- Every rule and text goes in a data file, never in code. Paths go in `scripts/config.py`.
- Follow the AI mapping's pattern (`/ai-mapping`, `wiki/Building-the-AI-banks.md`): a drafter and an evaluator (fresh
  subagents, paths not content), results handed in through a script, a review sheet the maintainer edits
  (`scripts/sheet_io.py`), and an accept step that refuses while anything needs a person.
- Tests read frozen copies (`tests/fixtures/`). Unit tests and data checks pass (`CLAUDE.md`, Running).
- Update only the wiki pages listed below; the shared pages are for the later clean-up.

## Where "NIST-stated" comes from

A link is **NIST-stated** only when a NIST text names the other side; the link records which text and quotes it. The
check script verifies that the quote appears in that source. Anything else is **own judgement**, with a reason.

| Source | Held in the repo | What it gives |
|---|---|---|
| AI RMF subcategory outcomes | `data/ai/ai_rmf_core.json` `outcome` | Function-level references, e.g. MEASURE 1.1 "AI risks enumerated during the Map function", MEASURE 2.6-2.12 "as identified in the MAP function", MAP 3.5 "policies from GOVERN function" |
| AI RMF Playbook suggested actions | `data/ai/ai_rmf_core.json` `suggested_actions` | A few outcome-level references (e.g. MEASURE 4.1 names MEASURE 3.3, MANAGE 1.4 names MAP 3.4) and some function-level ones |
| AI RMF profile template (NIST's, `templates/ai_rmf_profile_template.xlsx`), function descriptions | Held | GOVERN "a cross-cutting function ... and enables the other functions"; MANAGE allocates resources "to mapped and measured risks ... as defined by the govern function" (source `ai_rmf_profile_template`) |
| AI RMF 1.0 document (NIST AI 100-1), section 5 | Not held: add the PDF to `data/ai/source/` (committed, public NIST text) and its sections to the parse | The function order: GOVERN is cross-cutting and informs the others; MAP establishes the context that MEASURE and MANAGE use |
| CSF 2.0 subcategories and implementation examples | `data/csf/csf2_core.json` | No outcome names another. The "moved to" notes of withdrawn CSF 1.1 items are not dependencies and are never used |
| CSF 2.0 document (NIST CSWP 29), section 2 | Held: `data/csf/source/NIST.CSWP.29.pdf` (added 10 Dec 2026) | GOVERN informs how the other functions are carried out; the other functions are described as concurrent, so CSF order beyond "GV first" is own judgement |

Consequence: most AI RMF links are NIST-stated at **function** or **category** level; almost every CSF link beyond
"GV first" is own judgement. That is expected, and the review sheet shows it. (The function-order statements above are
from the two NIST documents as remembered while writing this spec; quote them from the documents once added.)

## How the two frameworks flow

**AI RMF 1.0: a suggested sequence.** GOVERN runs throughout and informs the other functions. After GOVERN, NIST
suggests starting with MAP and going on to MEASURE or MANAGE: MAP sets the context and finds the risks, MEASURE
assesses the risks MAP found, MANAGE treats them using what GOVERN, MAP and MEASURE produced. The base of the AI RMF tree
is therefore GOVERN -> MAP -> MEASURE and MANAGE, NIST-stated (quoted from the AI RMF 1.0 document): GOVERN's links
`parallel`, MAP's `order`. The process is iterative; the sequence is a recommendation, which is why none of them is
`move`.

**CSF 2.0: concurrent functions, but outputs flow.** NIST says the functions are addressed concurrently, with GOVERN at
the centre: all should be running, not that they are independent. One function's output is another's input, and that
is what the CSF links record, at category level, each as own judgement with the reason "uses the output of ...":

| Output | Used by |
|---|---|
| GV (context, strategy, roles, policy) | every other function (`parallel`: "Revisit when") |
| ID.AM (what you have) | PR (you protect what you know you have), DE.CM (you monitor it) |
| ID.RA (your risks) | PR and DE.AE (where to focus, what an attack looks like) |
| RS.MA (incident handled) | RC.RP (recovery starts from the response) |

The drafter adds others of the same kind, each with its "uses the output of" reason, for the maintainer to review.

**Feedback loops are not dependencies.** Both frameworks improve continuously: in CSF, lessons from RS and RC feed
ID.IM, which improves policies, protections and detection; in AI RMF, monitoring in use (MANAGE 4) and feedback
(MEASURE 3, 4) lead back to MAP and sometimes GOVERN. A roadmap needs a start and an end, so:
- forward links ("find your risks before protecting against them") are dependencies and order the roadmap;
- feedback links ("lessons from incidents improve policies") are recorded with `kind: feedback`, never used to order
  steps, and shown on the step as "Improves: ...", so the reader still sees the loop;
- the check rejects any cycle among the dependency links before the roadmap uses the tree.

## What to build

| Part | Spec |
|---|---|
| Levels | A link joins a function, a category or a subcategory to another (`GOVERN` -> `MAP`, `MAP 1` -> `MEASURE 1`, `MAP 5.1` -> `MANAGE 1.2`). A function or category link applies to every included subcategory under it. Chains and trees are the point: an outcome can have several prerequisites and several dependants, and a prerequisite's own prerequisites move too (`roadmap.py` already does this) |
| Strength | Each link is `parallel`, `order` or `move`. A link never delays a step: priority drives the roadmap, links only add guidance or pull a foundation earlier. `parallel`: nothing moves or reorders; the dependant step gets "Revisit when: <prerequisite> reaches level <n>: check this step against it and fix any difference" (n: the level the prerequisite's own target names, or 3). This is for GOVERN: governance takes long, so work starts on the outcome as NIST writes it and is aligned to the organisation's own policy once that exists. GOVERN's links (function level, and GV / GOVERN category links) are `parallel` by default. `order`: within a phase, the prerequisite's steps come first; phases do not change. The default for every other link. `move`: the prerequisite's steps are pulled up to the dependant's phase (`roadmap.py` today). Only for a hard prerequisite, where the step cannot be done without the other (e.g. residual risk cannot be tested against a risk tolerance that does not exist: MAP 1.5 -> MEASURE 2.6); the drafter may propose it with a reason, and it is used only once the maintainer confirms it in the review sheet |
| Each link | `prerequisite`, `dependant`, `kind` (dependency or feedback), `level` (function, category, subcategory), `strength`, `basis` (NIST-stated or own judgement), `source` and `quote` (NIST-stated: which text above, and the words that name the other side), `why` (one line, for own judgement), `decided_by` (drafter, or the maintainer after review) |
| Files | `data/common/dependencies.json` (the accepted tree, read by `roadmap.py` instead of `roadmap_rules.json` `dependencies`, which is removed); `data/common/authoring/dependencies.xlsx` (the review sheet; a `sheet_specs.json` entry); `prompts/dependency_drafter.md`, `prompts/dependency_evaluator.md`; a script that prepares the drafter's input (the NIST texts per framework, the function and category lists) and one that records a draft, checks it and accepts the reviewed tree (extend `record_bank.py` or a new `record_dependencies.py`, whichever matches the mapping better); `.claude/commands/dependencies.md`; paths in `config.py`; `wiki/Roadmap-dependencies.md` |
| Drafting | Per framework, in two passes. (1) Function and category links: for AI RMF, GOVERN -> MAP -> MEASURE and MANAGE and the function-level references above; for CSF, GV -> every function and the output-to-input links above; GOVERN's links `parallel`, the rest `order`, `move` only proposed with a reason; feedback links marked `feedback`. (2) Subcategory links only where a text names the other outcome, or where the drafter gives a reason a reviewer can check. The evaluator checks every NIST-stated quote against its source, the direction (no link that inverts NIST's function order without saying so), and flags links that pin one outcome where the source names a function or category |
| Checks (script, not agent) | Every id is a real function, category or subcategory; no cycle among the dependency links (feedback links excluded) at any level once function and category links are expanded; every NIST-stated link has a source and a quote found in that source; every own-judgement link has a why. The accept step refuses until these pass and every row is reviewed |
| Roadmap | `roadmap.py` reads `dependencies.json`, expands function and category links to the included subcategories, and applies `parallel`, `order` and `move`. Feedback links never order steps. Each step shows the path: "Builds on: MAP 1.5 (level 2 to 3, same phase)", "Needed by: MEASURE 2.6", "Revisit when: GV.PO-01 (cybersecurity policy) reaches level 3: check this step against it and fix any difference" and, for feedback, "Improves: GV.PO-01"; wording in `roadmap_rules.json` `texts`. The hub's roadmap summary is unchanged |
| Tests | Expansion of function and category links; `parallel` changes neither phase nor order and adds "Revisit when"; `order` keeps phases, `move` pulls up; a chain of three moves twice; a cycle stops the script, a feedback link that would close one does not and orders nothing; the checks refuse a bad quote, an unknown id and a missing why; the sample roadmap with a frozen small tree (in `tests/fixtures/sample_run/rules/`); the "Builds on / Needed by" lines |
| Wiki | `wiki/Roadmap-dependencies.md` (what a link is, the two strengths, where NIST-stated comes from, how to review and accept); the dependencies part of `wiki/Reports.md` |

## Decisions (all taken)

1. Decided 10 Dec 2026: GOVERN links are `parallel` (work starts on the outcome as NIST writes it, "Revisit when" the
   organisation's GOVERN outcome is in place); `order` is the default for the rest; `move` only for hard
   prerequisites the maintainer confirms in review.
2. Decided 10 Dec 2026: CSF gets output-to-input links at category level ("uses the output of ..."), not only
   "GV first"; AI RMF uses NIST's GOVERN -> MAP -> MEASURE and MANAGE as its base; feedback loops are shown, not used
   to order.
3. Decided 10 Dec 2026: add the AI RMF 1.0 (NIST AI 100-1) and CSF 2.0 (NIST CSWP 29) PDFs to the sources, committed
   like the Playbook (US government works, not under copyright), with their URL and SHA-256 in `data/metadata.json`.
   Quote NIST's own words only, not third-party material the documents include.

When done, report: what you built, the test results, the number of links per level, strength and basis, and anything
this spec did not settle (and what you chose).
