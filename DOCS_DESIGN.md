# Docs refactor: design (draft for review)

Three parts, three audiences. Every fact has one owner; everything else links to it.

| Part | Audience | Where the source lives | Published as |
|---|---|---|---|
| README | anyone landing on the repo | `README.md` | the repo front page |
| Wiki | technical people who run, change or extend it | `wiki/*.md` in this repo | GitHub wiki, synced on merge to main |
| Pages | executives, any lay reader | `docs/` (later) | GitHub Pages (later; outline only now) |

Claude sessions load none of it by default (see "Lightweight Claude sessions").

---

## 1. README (about 40 lines)

1. **What it does** (3-4 lines): a self-assessment; intake → one questionnaire (CSF 2.0, AI RMF 1.0, External AI);
   not an official assessment.
2. **Stages** (the one-line Stage 1 → 2 → 3 strip, with status).
3. **Use it**: Codespaces or venv, `/generate-questions`, where the file lands, send it to control owners.
4. **Keep private**: `runs/` and CIS text are never committed.
5. **More**: Wiki (how it works, how to change it) · Pages (background and a sample; when live) · Issues (bugs,
   questions, ideas).
6. **Sources and licences** (NIST, CISA CSET, CIS ids only).

Dropped from the README: the folder table (→ wiki "Where things live").

---

## 2. Wiki

### Mechanics
- Source: `wiki/` folder, one `.md` per page, plus `_Sidebar.md` (navigation) and `_Footer.md` (link back to the repo).
  Reviewed in the same PR as the code it describes.
- Publish: a GitHub Action (`.github/workflows/wiki.yml`) on push to main when `wiki/**` changes copies the folder to
  `csf-ai-self-assessment.wiki.git`. Needs the wiki enabled and one manual first page; if `GITHUB_TOKEN` cannot push to
  the wiki, a fine-grained token as a repo secret.
- Links between pages: `[Glossary](Glossary)` (wiki style). Links to code: full `https://github.com/.../blob/main/...`
  URLs, so they work on the wiki.
- Keeping it in step: no extra check file and no CI check. A rule plus a Claude Code hook (see section 4): when a
  session edits a file the wiki describes, Claude asks the user whether the page that covers it needs updating; the
  user decides. A change made by hand outside Claude Code is not caught (accepted).

### Ownership: who owns which fact
| Fact | Owner | The wiki does |
|---|---|---|
| What one script does, its Input / Output / Usage | the script's header | links to it, one line per script |
| The steps of a command | `.claude/commands/<cmd>.md` | shows the flow diagram, links to it |
| What a data file decides | the file's own `description` | one line + link |
| Rules for changing the repo | `DESIGN_RULES.md` | summarises the principles in a sentence each, links |
| Agent judging rules | `prompts/*.md` | links |
| How the parts fit, why it is designed so, where to change what, terms | **the wiki** | owns it |
| Plan and status | `TODO.md` | links |

### Page tree (sidebar order)
| Page | Sections | Takes content from |
|---|---|---|
| **Home** | What it is (3 lines) · Stages and status · Page map by task ("I want to…", short) | guide "I want to…", index top |
| **Getting started** | Setup (venv, Codespaces) · Run a questionnaire · What you get · Sources you need for a rebuild (CSET copy, CIS PDFs) | guide Setup, README |
| **Architecture** | Bank building vs client run · The three stages · Principles (scripts never decide, agents only on pending items, one recording door, two-agent check, audit, handoff by files, policy in data) · Stage 2 and 3 placeholders | architecture.md, guide "How it works" |
| **Flow: making a questionnaire** | Diagram (incl. External AI branch) · Each step: one line + link to command / script header · What the run folder holds (one line per file group) | guide diagram 1, "Running an engagement", Runs table |
| **Flow: building the CSF banks** | Diagram · steps as links | guide diagram 2, "Building a bank" |
| **Flow: building the AI banks** | Diagram · Mapping · Questions (pilot, loop) · Evidence lines · External AI · Review sheets and "decided by a person" · Freshness and the age check | guide diagram 3, AI RMF track steps, ai-rmf-model §6 |
| **The questionnaire** | Sheets and their columns · One row per subcategory, joined rows · Cover in your answer, themes · Roles · Impact and its fallback · AI systems sheet (columns incl. legal or regulatory trouble) · Read me and Run sheet · The intake (all questions incl. most sensitive data held and AI energy use) | DESIGN_RULES "The questionnaire" (why), guide, write_questionnaire header (pointer) |
| **CSF track** | Questions from CSET only · Sectors and banks · Certifications set the hidden type · No SoA in Stage 1 (kept for Stage 2) | DESIGN_RULES CSF, index, guide |
| **AI RMF model** | AI areas (scope, AI threat, impact without access) · Intake → areas · GOVERN as foundation, the 12 others · Mapping (impact on the area only, "Also covers" note, sheet with only the rows, review flags, required checks) · Question banks (roles, needs_areas, separate user and builder questions) · Severity (Stage 2) | ai-rmf-model.md, updated |
| **External AI** | What it is and is not · Threat and impact (business continuity = process) · CIS link via NIST's references · Why a few CSF subcategories without a CIS link (`without_cis`) | DESIGN_RULES External AI, ai-rmf-model, ai_external header |
| **Where things live** | Folder map · data/ files: one line each → file · runs/ files · templates · tests | guide data tree, index table, README folder table |
| **Making changes** | Policy table (to change X, edit Y, then run Z) · Review sheets · Tests and data checks · Keeping the wiki in step | guide Policy table |
| **Audit and traceability** | audit.jsonl · judgement_log · fingerprints, stale / incomplete | guide How it works, audit header |
| **Glossary** | Terms (fixed: Area column "Organisation-wide", folds → Also covers, gap type removed) | guide Glossary |

Removed outright: guide "Status" (→ TODO.md), duplicate step lists, duplicate "where it lives" tables.

### Content to bring up to date while moving (TODO step 5)
- AI areas columns (Scope, AI threat; impact without access); mapping (impact on the area only, Also covers, sheet
  with only the rows, review flags).
- Intake's two newer questions; AI systems sheet columns.
- External AI `without_cis` and why.
- 12-01 to 12-03 changes: run file names with the org, External AI as outside AI with threat and impact, short area
  names, AI areas table in the Read me (no separate sheet), instruction line and plain labels, user / builder
  questions, needs_areas.
- SoA dropped from Stage 1; reader kept for Stage 2.
- Also found: architecture still says the SoA tailors CSF and lists `gap`; index says certified clients are asked
  differently; the questionnaire diagram lacks External AI.

---

## 3. Pages (outline only; built later)

Source in `docs/`, for a lay reader, no file names or commands.

1. **Why security, why now.** Security always mattered; what changed is speed and scale. The question was never
   whether data can be stolen but how to prevent it and manage it when it is, balanced against doing business.
   Roles change with time.
2. **What AI changes.** Faster attacks, faster analysis, bots acting against people (man vs bot). CSF is the
   foundation; AI changes the priorities on top of it, inside (your own AI) and outside (External AI).
3. **What this tool is, and is not.** Not an official assessment: a self-check that shows where you are and what to
   be aware of.
4. **How it works, in stages.** Build the maturity questions → fill them → find the gaps → test control statements
   against your platforms and solutions → check for drift. Always-on security.
5. **A sample.** The worked example (customer chatbot → AI area → AI RMF statement → question → evidence), from today's
   index.md.

Until then `docs/` holds only this outline (`docs/README.md`) and the sample; the other docs files are deleted once their
content is in the wiki.

---

## 4. Lightweight Claude sessions

A client run is many small commands; each should load only what it needs.
- **CLAUDE.md** stays short: how to run, the commands, Never. "How does X work" → read the one relevant `wiki/` page,
  never the whole wiki. Nothing else added.
- **DESIGN_RULES.md** stays rules only; descriptive "how it works" text moves to the wiki. New rule: *a change to a
  script, command, prompt, data file or flow updates the wiki page that owns it in the same PR*. Which files a
  page covers is written once, in the page itself: a "Covers:" line under its title (paths). The hook and the hygiene
  check read that line; there is no second table. The rule sits in DESIGN_RULES, read only when changing the design,
  not in every run.
- **Hook** (`.claude/settings.json`, `PostToolUse` on Edit / Write, inline, no new file): only when the edited path is
  `DESIGN_RULES.md`, `scripts/`, `prompts/`, `.claude/commands/`, `templates/`, or one of the data files a person
  edits to change behaviour (policy and wording): `data/ai/` `mapping_rules`, `question_rules`, `scope_rules`,
  `severity_rules`, `questionnaire_rows`, `area_client_labels`, `evidence_prompts`, `parse_config`; `data/csf/`
  `scope_rules`, `bank_rules`, `category_impacts`; `data/common/` `intake_options`, `questionnaire_text`,
  `sheet_specs`; `data/metadata.json`. Not the rest of `data/`: banks, mapping, parsed sources, crosswalks,
  `ai_areas.json` and `bank_build/` are built content, written by scripts during a bank build (agents' drafts in
  `bank_build/work/` included), so a rebuild stays quiet. It adds one line to the session: "You changed X:
  before you finish, ask the user whether wiki page Y needs updating (DESIGN_RULES, Keeping the wiki in step)".
  Claude asks once per task, naming the files and pages; the user says yes (Claude updates the page in the same PR)
  or no. Silent otherwise, so a client run (which edits only `runs/`) pays nothing.
- **Hygiene check** (`/docs-check`, a command, run on request: before a release, at the end-to-end run, or whenever
  someone wants to know): Claude shows where the design and the wiki have drifted, so people can act on it. It
  catches hand edits too.
  1. Per wiki page, from its "Covers:" line: the last commit to the page vs the last commit to any file it covers
     (`git log`). Pages whose files changed later are candidates; a covered path that no longer exists, or a script,
     command or policy file no page covers, is listed too.
  2. For each candidate only: read the page and the diff of its files since the page last changed, and judge whether
     the page is now wrong or missing something.
  3. Report a short table (page, what drifted, suggested fix). It changes nothing; the user picks what to fix.
  Loaded only when run, so client runs and bank builds never pay for it.
- **Commands** keep steps, not explanations: background sentences ("It checks only the build date…", "Every AI
  question is full discovery…") go to the wiki or are already in the script header. Audit all six commands.
- Nothing in `wiki/` or `docs/` is referenced by a command, so a client run never reads it.
- `.claude/settings.json` unchanged.

---

## 5. Order of work (each a PR)
1. Wiki skeleton (pages with their "Covers:" line) + sync action + DESIGN_RULES rule + hook + `/docs-check` +
   CLAUDE.md pointer.
2. Move and update content, page by page; delete the old docs files; README rewritten.
3. Trim the commands (and DESIGN_RULES descriptive text).
4. `docs/` Pages outline and sample.

## Open questions
1. Wiki page names as above, or shorter?
2. The hook's list of paths: right as above, or narrower?
3. Pages later from `docs/` on main (simplest) or a separate branch?
