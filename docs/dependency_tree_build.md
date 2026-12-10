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
| AI RMF 1.0 document (NIST AI 100-1), section 5 | Not held: add the PDF to `data/ai/source/` (committed, public NIST text) and its sections to the parse | The function order: GOVERN is cross-cutting and informs the others; MAP establishes the context that MEASURE and MANAGE use |
| CSF 2.0 subcategories and implementation examples | `data/csf/csf2_core.json` | No outcome names another. The "moved to" notes of withdrawn CSF 1.1 items are not dependencies and are never used |
| CSF 2.0 document (NIST CSWP 29), section 2 | Not held: add it as above | GOVERN informs how the other functions are carried out; the other functions are described as concurrent, so CSF order beyond "GV first" is own judgement |

Consequence: most AI RMF links are NIST-stated at **function** or **category** level; almost every CSF link beyond
"GV first" is own judgement. That is expected, and the review sheet shows it.

## What to build

| Part | Spec |
|---|---|
| Levels | A link joins a function, a category or a subcategory to another (`GOVERN` -> `MAP`, `MAP 1` -> `MEASURE 1`, `MAP 5.1` -> `MANAGE 1.2`). A function or category link applies to every included subcategory under it. Chains and trees are the point: an outcome can have several prerequisites and several dependants, and a prerequisite's own prerequisites move too (`roadmap.py` already does this) |
| Strength | Each link is `order` or `move`. `order`: within a phase, the prerequisite comes first; phases do not change. `move`: as today, the prerequisite's steps are pulled up to the dependant's phase. Function-level links are `order` by default (otherwise "GOVERN before MAP" would pull every GOVERN step into 0-3 months); category and subcategory links are `move` by default. The maintainer can change any link's strength in the review sheet |
| Each link | `prerequisite`, `dependant`, `level` (function, category, subcategory), `strength`, `basis` (NIST-stated or own judgement), `source` and `quote` (NIST-stated: which text above, and the words that name the other side), `why` (one line, for own judgement), `decided_by` (drafter, or the maintainer after review) |
| Files | `data/common/dependencies.json` (the accepted tree, read by `roadmap.py` instead of `roadmap_rules.json` `dependencies`, which is removed); `data/common/authoring/dependencies.xlsx` (the review sheet; a `sheet_specs.json` entry); `prompts/dependency_drafter.md`, `prompts/dependency_evaluator.md`; a script that prepares the drafter's input (the NIST texts per framework, the function and category lists) and one that records a draft, checks it and accepts the reviewed tree (extend `record_bank.py` or a new `record_dependencies.py`, whichever matches the mapping better); `.claude/commands/dependencies.md`; paths in `config.py`; `wiki/Roadmap-dependencies.md` |
| Drafting | Per framework, in two passes. (1) Function and category links from NIST's structure and the function-level references above, all `order` unless the text calls for `move`. (2) Subcategory links only where a text names the other outcome, or where the drafter gives a reason a reviewer can check. The evaluator checks every NIST-stated quote against its source, the direction (no link that inverts NIST's function order without saying so), and flags links that pin one outcome where the source names a function or category |
| Checks (script, not agent) | Every id is a real function, category or subcategory; no cycle at any level once function and category links are expanded; every NIST-stated link has a source and a quote found in that source; every own-judgement link has a why. The accept step refuses until these pass and every row is reviewed |
| Roadmap | `roadmap.py` reads `dependencies.json`, expands function and category links to the included subcategories, and applies `order` and `move`. Each step shows the path: "Builds on: MAP 1.5 (level 2 to 3, same phase)" and "Needed by: MEASURE 2.6"; wording in `roadmap_rules.json` `texts`. The hub's roadmap summary is unchanged |
| Tests | Expansion of function and category links; `order` keeps phases, `move` pulls up; a chain of three moves twice; a cycle stops the script; the checks refuse a bad quote, an unknown id and a missing why; the sample roadmap with a frozen small tree (in `tests/fixtures/sample_run/rules/`); the "Builds on / Needed by" lines |
| Wiki | `wiki/Roadmap-dependencies.md` (what a link is, the two strengths, where NIST-stated comes from, how to review and accept); the dependencies part of `wiki/Reports.md` |

## Decisions for the maintainer before building

1. Function-level links as `order` only (recommended), or `move` too.
2. For CSF beyond "GV first": draft own-judgement links (more path, more to review), or keep CSF to GV first plus a
   few clear category links (less to review).
3. Add the AI RMF 1.0 and CSF 2.0 documents to the sources (needed for the function-order links to be NIST-stated).

When done, report: what you built, the test results, the number of links per level, strength and basis, and anything
this spec did not settle (and what you chose).
