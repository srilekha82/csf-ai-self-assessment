# Design rules for csf-ai-self-assessment

Read this when you change the design: add or change a script, prompt, command or data file, or add a track or stage. It is
not needed to run the flows (`CLAUDE.md` covers that). The wiki (`wiki/`) explains the design, the flows and the file layout.

## Two kinds of use
- **Maintenance uses Claude:** building and checking the banks, the mapping, rules, data files, code and docs.
- **A client run is scripts only:** intake, questionnaire, and in Stage 2 and 3 the SoA prefill, check,
  scoring, profiles, roadmap and reports. The scripts call no AI and no network service, with one exception, the
  packaged local model (below). There are two ways to run
  them, equal: Python steps from the shell, or the Claude commands, which run the same scripts. The docs give both and
  recommend neither. Client-run scripts print counts and paths, not the client's answers.
  A new client step that seems to need judgement is turned into rules and lookup tables built at maintenance time, or
  left to a person; never an agent in the client run.
- **The one exception: the packaged local model.** A small language model may run on the client's own computer, started
  and asked only by `scripts/local_model.py`, for two jobs and no others:
  1. **SoA reading:** find the attributes `data/common/reading_rules.json` lists in an SoA of any readable format, so
     that their text can be prefilled into the questionnaire.
  2. **Answer check:** apply that file's reading rules to the filled questionnaire and quote the words behind each finding.

  A script prepares every question and checks every reply: only words that are in the text are kept. The model never
  sets a level, never writes a cell and never sees the network; fixed rules lower the level, never raise it, and what
  was read is reported to the person. What needs no reading (a blank cell, a value not in the drop-down, an ID not on
  the Documents sheet) stays a script's check. With no model set, or when it fails, the run goes on without it.

## Design rules (apply to every script, prompt and command)
1. **Scripts never decide.** They parse, join, look up, validate, format, hash and write; they never guess. Judgement
   goes to an agent in three steps: a prepare script writes the agent's input (a gitignored `work/` file), the agent
   works and hands in a file, and a record script validates and stores it (rule 4).
2. **Agents see only the items to judge,** as compact JSON a script prepared. Never hand an agent a PDF, a full bank or a
   crosswalk. Parse sources into JSON first.
3. **Agents return patches, not full lists.** Output tokens are the expensive ones. The agent returns only the entries it
   changed (or only new entries); a script validates and merges them.
4. **A recording script is the only door for agent output.** The agent hands in a file; the script validates the WHOLE
   file, rejects it if anything is wrong (exit 1, nothing stored), otherwise stores it and keeps a record of the latest
   (model, prompt hash, input hash, output snapshot). The contract lives once, in `audit.record_agent_output`; a recording
   script supplies only its validator and its store. The harnesses: `harness.py` (their modules hold the checks; the
   AI banks' own are in `ai_mapping.py`, `ai_questions.py` and `ai_external.py`, the dependency tree's in `dependencies.py`). A client run has no agent output (Two
   kinds of use, above): its scope, picks and scores
   are fixed rules. The client's ISO 27001 SoA is read in Stage 2 by `read_soa.py`, best effort: our SoA template
   (`templates/soa_template.xlsx`) is the reliable path, other SoAs in Excel, CSV or Word are read by their column
   names (`data/common/prefill_rules.json`), or by the local model when one is set (`read_soa_model.py`), and with nothing read the run carries on without SoA prefill. Every
   control id is checked against the ISO 27001:2022 controls; a value it cannot read is stored as unknown with the
   SoA's own words, never guessed, and a note lists what was read and skipped for a person to check. SoA layouts are
   tried out in the unit tests (our template filled in, other Excel layouts, CSV, Word, `tests/fixtures/sample_soa.xlsx`).
5. **Everything is audited.** Every script calls `scripts/audit.py` (`begin`, then `finish` or `fail`, refusals
   included), which
   appends to the folder's `audit.jsonl`. Do not invent another logging scheme. **Keep the latest,
   not every run:** a log or record of maintenance work replaces the one before (`audit.latest_record`; the logs under
   `data/`), and git holds the earlier ones. A client run's log keeps every line. **Docs, prompts and rules say what holds
   now,** not when or how it was decided or what it replaced; that is in git and the PRs. **A data file holds only what something reads:** no history, and a date or hash only when a
   script uses it (a bank's age, whether a source or sheet changed).
6. **Policy and content live in data files, not code.** Max questions per type, scope rules, categories, definitions,
   evidence hints, expected counts: `data/csf/*.json`, `data/ai/*.json`; facts both tracks share (intake menus, sectors,
   certifications, question types) in `data/common/intake_options.json`. Changing a rule means editing JSON. Keep each
   constant in one place only: scripts import shared facts (read from those files) and paths from `scripts/config.py`;
   a script never defines its own copy of a sector list, function order or bank name.
   **Spreadsheet layouts live in `templates/`, not in code.** The questionnaire's sheets, headers, colours, widths and
   drop-downs are `templates/questionnaire_template.xlsx`, edited in Excel; `write_questionnaire.py` copies it into the
   run folder and only fills rows, writing each value under its header by name. Per client it only hides: the AI
   usage sheet when the inventory question (GOVERN 1.6) is not asked (AI in use "none"). A test fails if the template
   no longer matches the data it shows (AI area labels, the AI usage sheet's columns and drop-downs, question headers,
   drop-down lists).
7. **Every agent that writes is checked by another, in a fresh context** (a subagent with only the files it needs):
   questions, notes, mapping rows. The same loop everywhere: a verdict on every item, fail when unsure; one revision
   turn on the failures; round 2 judges only what changed (an unchanged item keeps its pass, and the recording script
   enforces it); two turns at most; what still fails goes to a person (a review sheet), whose decisions are never
   overwritten. An evaluator is never the same conversation that generated the draft.
   **Every harness uses the one process** (`scripts/harness.py`, Harnesses below).
   **Questions are reviewed once, when a bank is built, never per client run.** A client run only picks from the banks
   by fixed rules, so the picks are verified by a data check (`tests/check_picks.py`, typical clients against the
   committed banks, run after a rebuild), not on every run. Never edit a run's drafts by hand: re-run the step that
   wrote them.
   **A client run never builds or rebuilds a bank.** It checks only the banks' age (`check_bank_age.py`,
   limits in `data/metadata.json`) and stops if one is missing or too old, naming the build command to run (or
   warns, if set to, when one is too old).
8. **Few scripts, small files, one job each.** Reuse by importing a shared helper when the logic is the same; do not
   copy it, and do not merge scripts that do different jobs. Add a script only for a genuinely new deterministic job, and
   do not split one job across scripts unless a step can pause for an agent. Add a command only for a repeated step.
   **Commands are thin:** a command file holds only its steps (the script calls, what to ask the user, when to stop or
   hand over). Why, design notes and pointers to other docs live in a script's header or the wiki (rule 11).
9. **Handoff by files.** Each stage reads and writes a validated file and passes paths, not content. Print one summary
   line on success; keep detail in a file read only on failure. The intake is saved by `scripts/intake.py` as
   `csf_intake.json` and `ai_intake.json` in the run folder; later steps read those files and never ask or pass the answers
   again. The intake is asked as numbered choices; the script, not the agent, turns numbers into values.
   Temporary files (prepared inputs, agent drafts, verdicts) go in a gitignored `work/` folder
   (`data/ai/bank_build/work/`) and are deleted when the build ends; a client run's whole folder is gitignored.
   Only kept inputs, approvals and results are committed.
10. **Prompts and docs stand alone.** A prompt carries its own rules; it does not point to a design document. Shared
    definitions (AI areas in `data/ai/ai_areas.json`; roles, producer details and impacts in
    `data/ai/question_rules.json` `definitions`)
    reach agents through the files scripts prepare.
11. **Keeping the wiki in step.** `wiki/` is the source of the GitHub wiki (published on merge by
    `.github/workflows/wiki.yml`; edits made in the wiki itself are overwritten). Each fact lives in one place: a
    script's header, a command file, a data file's `description`, or one wiki page; the others link to it. Each wiki
    page names the files it describes on its `Covers:` line, under the title. A change to a script, command, prompt,
    template or policy data file updates the page that covers it, in the same PR, or adds it to a page's `Covers:` line
    if it is new. A hook (`.claude/settings.json`) reminds Claude after such an edit, and Claude asks the user whether
    the page needs updating; the user decides. `/docs-check` reports drift on request, including hand edits.
12. **One copy of NIST's text.** The outcome text lives in `data/csf/csf2_core.json` and `data/ai/ai_rmf_core.json`;
    everything reads it from there. The one allowed copy is the Outcome Description column of the two profile
    templates (`templates/`), kept equal to the core JSON by `tests/check_data.py`.
13. **Reviews against these rules.** GitHub Copilot reviews each PR against a short checklist of these rules
    (`.github/copilot-instructions.md`, and `.github/instructions/` per folder). When a rule here changes, change the
    checklist in the same PR.

## Harnesses
0. **When a harness is needed:** judgement no fixed rule can make, on generic content made at maintenance time and
   reused for every client, with enough items, redone often enough, that a second check and an eval set pay off.
   Not for what a person decides directly in a sheet, a one-off data edit the data checks guard, content copied word
   for word, or anything in a client run (wiki: Harnesses, When a harness is needed).
1. **One process for every harness** (`scripts/harness.py`; `data/harnesses/`; wiki: Harnesses): drafter,
   the script's checks, evaluator in a fresh context with a verdict on every check of every item, one revision of the
   failed items, record through `audit.record_agent_output`, and the same review sheet for what still fails. A
   harness adds only its file in `data/harnesses/`, a module with the hooks, its rules file, two prompts (drafter and
   evaluator) and its eval set; the steps are never copied into a harness's own code or command. The rules file holds
   the rules both agents read on every run, as they stand now (how they came about is in git). Rules several harnesses share live once, in a shared rules file (`prompts/question_writing_rules.md`);
   a harness's own file adds only what is special to it. A rules file holds only what the agents need: they read it on every
   run.
2. **The steps are the script's, not the agent tool's.** `harness.py next` prints the agent steps as JSON; any agent
   tool can follow it. Commands only loop over it (`/harness`, `/harness-eval`), and so does `harness_driver.py`, the only script
   that calls a model through a provider (LiteLLM, `requirements-maintain.txt`), for the maintainer only: the models and limits
   are in `data/harness_models.json`, the address and key only in environment variables.
   Every agent step is split into parts of `batch_size` items, each part a fresh agent with only its part's input.
3. **A person decides what still fails, without editing the draft:** pass (stored as decided by a person), redraft
   with a note (the drafter's instruction), or keep_old. A draft waiting for review is never stored. A person's
   decision is never overwritten unless they agree (`--replace-human`).
4. **Every harness has an eval set** (`data/evals/<harness>/`: accepted items, accepted items with a planted mistake,
   and the person's review decisions; generic content only, never client data). An evaluator prompt change or a new
   model is run on it (`/harness-eval`) and checked against the harness's gate before it is trusted. A model's exam is
   three full runs that all pass; the driver refuses an evaluator without one where a harness stores passing drafts by itself.
5. **Rules before prompts.** A new harness, or an existing one moving onto the process, starts from the sessions and
   PRs where a person made the decisions: its rules file (must-fix list, with worked examples from those decisions
   only) is written from them and reviewed by the person as text, before any agent runs. Where decisions conflict,
   the latest wins, and the rules file states only that one.
6. **The golden items follow the rules before they are used.** A script checks every rule it can; the items it
   flags are decided by the person before the eval set is built, and never serve as accepted cases until then. The
   eval set holds the person's own decisions only, never an evaluator's reasons copied as notes.
7. **Cheap before costly.** Every rule a script can check is a script check or hint, not an agent's. A prompt is
   tuned on the quick eval; the full eval runs once (three times for an exam), when it is done, in as few parts as fit (`--batch-size`), since
   each agent first reads the prompt and rules. The evaluator never sees the stored item (no comparing to find a
   planted mistake). After a rules change, `--recheck` updates the reasons waiting for review.
   **Say the cost first:** before any maintenance run with agents, the person is told how many agents it takes and the
   likely tokens, and agrees (wiki: Harnesses, What a run costs).
8. **One session per harness.** Build or move a harness in a fresh session that starts from the repo (its rules
   file, wiki: Harnesses, `TODO.md`), not from a long earlier one: each turn rereads the session's context.

## The questionnaire (all three sheets)
The layout is `data/ai/questionnaire_rows.json` (AI RMF and
External AI), the CSF banks and `scope_rules.json` (CSF), `data/common/questionnaire_layout.json` (every sheet's
shape, the row kinds and the limit) and `data/common/questionnaire_text.json` (the client text).
1. **One line per subcategory, in four kinds** (`questionnaire_layout.json` `row_kinds`). Each AI RMF, CSF and
   External AI subcategory is one line with one answer. By the priority worked out
   from the intake (`priority_intake.json`, written once before the questions): a High or Critical outcome is a
   **full row**; a category with 3 or more Low or Medium outcomes (`min_group_size`) gets a **category row** ("Overall,
   ..." with NIST's category text) and those outcomes become **quick lines** under it, indented and grouped; fewer
   are **short rows**. External AI rows are always full. Full and short rows come first in a category, then its
   category row and quick lines. A quick line is optional: left blank it takes its category row's answer; set the
   same or lower it borrows the category row's cells for its blanks; set higher it needs its own (going up must be
   shown; `scripts/answers.py`). Required items (full, category, short and External AI rows) are at most 100
   (`max_required_items`); `tests/check_picks.py` pins the kinds per typical client and fails over the limit. The
   exception to one line per subcategory is a fixed list of joined rows (`joined_into`): GOVERN 1.3 + 4.2, GOVERN
   5.1 + 5.2, MAP 1.5 + 1.3, MAP 5.1 + 3.2. The Subcategory column shows both ids, and its header note says one answer
   covers both.
2. **The same columns on every sheet:** Subcategory | Category (CSF) / Area (AI RMF) / AI threat (External AI) |
   Priority | Question | Cover in your answer | Status | What you do | Done by | How often | Note | Who does it (team) |
   Evidence (document IDs). Status is the maturity level: 0 Not done (also when not known; there is no "Don't know")
   / 1 Done informally / 2 Written down / 3 Done with records / 4 Measured and improved, or Not applicable. How is
   picked, not typed: What you do (the numbers of the points done), Done by and How often (drop-downs); the Note takes
   free text and the reason for Not applicable. Evidence names documents by ID from the Documents sheet (our
   catalogue, `document_catalogue.json`, D and R; the client's own, Y). Priority is shown, from the intake (header
   note: "the AI usage sheet can change it"); a category row shows the highest of its quick lines. No impact columns:
   the priority comes from the intake and the AI usage sheet (rule 8). No Kind column: category rows are bold and
   shaded, quick lines indented. Hidden, for the assessor: Row kind, Suggested team, question type, confidence,
   source. The sheet is static: no conditional formatting, no macros; the one formula is the Read me's progress
   count.
3. **Repeated details are columns, not questions.** Who, how, how often and evidence are answered in their columns.
   No question asks only "who owns this" or "where is it documented".
4. **"Cover in your answer" is a guide, not a checklist.** On a full row (and External AI row) it starts with Why it
   matters, then the bullets, numbered (all of them: What you do names the numbers done), ending with "Show: …" (the
   evidence; on the CSF sheet "Examples: …", since NIST's implementation examples show the practice, not the
   evidence), then the usual documents (at most 6 IDs) and the suggested team. Category rows, short rows and quick
   lines carry no bullets. The client does not answer each bullet. No bullet appears twice in one client's file.
5. **Themes.** A row that covers several AI areas groups its bullets into themes (for example "What goes in" or
   "Unapproved AI"). Each theme lists examples only for the client's own areas, tagged with the area's short name
   after the text. A theme with no matching area is left out; a theme of one bullet shows the bullet only, so its
   text must stand alone. A row that covers one of the client's areas carries no tags.
6. **What each AI RMF function asks.** GOVERN: a policy, process, forum or role exists. MAP: it is identified and
   documented. MEASURE: it is tested or measured. MANAGE: it is acted on. A bullet belongs to the function whose
   verb it uses.
7. **Roles.** Organisation-wide rows have one core question per role (uses AI / builds AI / both). A client who only
   uses AI never sees words about building AI. An area row that reaches a client only through Shadow AI (for example
   an organisation with no
   AI) asks its `question_shadow_ai` and shows its `show_shadow_ai` (evidence a company with no AI can have). An
   organisation with no AI, or unsure, is asked GOVERN 1.2 as its rule on AI use (the core question for `none`);
   `tests/check_picks.py` fails if building words reach a client who does not build
   AI. Role tags are never shown to the client. General bullets go to users
   and builders. A bullet is user-only only when it is about AI the client uses or buys.
8. **Priority is not asked per row.** The client answers the intake once (the
   data it holds, counting data held for others by its own kind; its committed recovery time; who a failure can
   harm; what others rely on it for; physical equipment) and, with AI in use, the AI usage sheet. Every row's priority
   follows from those answers, its category's profile (`category_profiles.json`) and the exposure rules
   (`exposure_rules.json`), by one method for CSF and AI RMF (`scripts/priority.py`; [Scoring](wiki/Scoring.md)). An
   unlikely intake answer is confirmed (`intake_options.json` `checks`: a finance or healthcare organisation without
   regulated data). A Critical row must be justified: an impact at 4, harm by itself, harm that can be irreversible.
9. **The AI usage sheet limits the AI RMF priorities.** One row per AI usage
   and area (a usage in two areas takes two rows): its name, its Area (a drop-down of the six usage areas), its IP and
   data assets and where they are kept, and four drop-downs: People, Data, Operations, and Systems and assets impact
   (what it can reach). When AI is in use, each answer gives a level (`scoring_rules.json` `ai_usage_limits`), and an
   AI RMF row's worst case is the intake's, limited to the highest across the usages; a blank answer sets no limit.
   Its answers also meet exposure rules (agents or MCP tools, IP held by the AI). No usage listed keeps the intake's
   worst case and lowers GOVERN 1.6 to 1, and the answer check lists the sheet's gaps without stopping scoring. A
   drop-down choice never contains a comma (Excel splits the list on it).
10. **"Who does it (team)" is filled by people.** The prefill may put a starting value in a blank cell, light blue,
    taken from the client's own SoA, never from our data: on CSF rows, the owners its ISO 27001 SoA names. People
    keep, change or replace it like any cell. Beside it, **Suggested team** is filled by the run as a guide to
    split the work: who usually answers the row, by CSF or AI RMF category, decided by a person in
    `data/common/suggested_teams.json` (Data science shown as IT for a client that does not build AI). **Who does it**
    itself: free text, lead team first; the sheet's instructions and its
    header note name the teams usually involved.
11. **The file is self-contained.** A client with only the file can fill every row. The Read me
    is short: who the file was built for (AI in use, role), the order of work (the AI usage sheet first, then the
    required rows, then the quick lines if there is time), one plain time line in place of time per row ("Most
    organisations finish in an afternoon; the indented quick lines are optional"), the progress count, what a blank
    Status means, one line per sheet, the client's AI areas as a small table (area, Usage or Component, what it covers, AI
    threat, impact, covered elsewhere; no separate AI areas sheet), what each External AI threat means and the terms
    used, and The columns: every column with its header note, so the definitions are in one visible place. Every
    drop-down refuses a typed value. Every column and the joined rows
    are explained in the column header notes; the AI usage sheet's headers carry their help. The
    hidden Run sheet keeps only the run folder's name, so a returned workbook is matched to its run. `tests/check_data.py`
    fails if a column has no header note.
12. **Covered elsewhere.** AI and External AI questions never repeat the CSF sheet. Where a client might look for a
    topic in the AI sheet, the Read me's AI areas table says where it is asked (`area_client_labels.json`
    `covered_elsewhere`,
    e.g. secure development for code generation is CSF PR.PS-06).
13. **External AI stays its own sheet.** It is never merged into the CSF sheet. A row may name the CSF category it
    relates to.
14. **The layout follows the banks.** Every bank question is a bullet's source or is listed in `not_bullets` (merged
    into another bullet, or dropped, with why), and every row stores a fingerprint of the bank questions it was written
    from (`written_from`). `tests/check_data.py` fails after a bank rebuild, or a reworded question, until the layout is
    updated; until then a subcategory the layout lacks is shown with its first question as the question, so nothing
    picked is lost. `tests/check_picks.py` pins the rows per typical client: a change there is a change to the
    client's questionnaire and is reviewed.

## Prefill (Stage 2)
1. **From a document only.** Before people fill the workbook, a script puts what the client's ISO 27001 SoA says on
   the CSF full rows and category rows it is about (a category row: the controls of all its quick lines; quick lines
   and short rows get nothing), when an SoA was read into the run folder: its lines in the Note, its owners in Who
   does it, and the documents it names as the client's own (Y01, ...) on the Documents sheet, named by ID in
   Evidence. Otherwise nothing is prefilled (Suggested team is on every row anyway). Nothing is prefilled from the
   client's answers: prompts from them did not help. The one exception is the AI
   usage sheet's starter rows: their Area, from the intake's AI usage answer, so the person only names the usage. Not
   found means not shared, never "has none": no prefilled line says the client lacks a
   document.
2. **Gaps first.** A row's controls are listed by status, gaps first; the Implemented ones share one line.
3. **Rules in data, not code.** What is read from the SoA and every line's wording are in
   `data/common/prefill_rules.json`. A maintainer changes them there (wiki, Making changes, "Changing the prefill").
   `tests/check_data.py` fails if a rule writes any column but Note, Who does it and Evidence.
4. **Blank cells only, Status never.** What is taken from the SoA (its lines, owners and evidence) is shaded light
   blue, to check. Running it again changes nothing. `prefill_note.md` lists every cell and its source for a person to
   check.

## CSF track
- **CSF questions come from CSET only; they are never generated.** CSF is a mature practice: the
  bank holds CSET's own CSF 2.0 set (`NCSF_V2`, one question per subcategory, first) and the maturity-model questions
  CSET maps to CSF 2.0 (practice detail). A gap is closed by reading more of CSET, not by writing questions. A
  client run never rewords them; CSET's own CSF 2.0 question is always kept (`tests/check_picks.py` checks it).
  Only if the bank has no question for a subcategory does a client run ask the fixed fallback in `scope_rules.json`
  (built from NIST's outcome text); the run's summary counts these.
  The row's question is CSET's own CSF 2.0 question; the sector's other CSET questions (ACET for finance, SSG IT for
  SaaS / cloud) are its bullets, word for word. "Show:" is NIST's implementation examples for the subcategory; no agent
  writes it; the sheet labels it "Examples:". The AI RMF track builds on CSF, not beside it.
- **No SoA in Stage 1.** The SoA is evidence: Stage 2 reads it to help answer the
  questions. Stage 1 sets each row's hidden question type and confidence from the certifications held only
  (`confirmatory`, LOW where a certification relates to the subcategory); the questions are the same with or
  without a certification, and a `confirmatory` row starts with a ✓ line saying a short answer naming the evidence
  is enough. Status is never pre-filled. CSET links sector questions to CSF 2.0 only for finance (ACET) and SaaS /
  cloud (SSG IT); CSET's
  health (HHS 405d) and OT (SP 800-82, ISA/IEC 62443) sets are not linked to CSF 2.0 in its public source, so other
  sectors get CSET's CSF 2.0 question only and the sector sets priority. A CSET sector
  question linked to several subcategories is a bullet under the first only.

## AI RMF track
How it works, with a worked example (AI area → AI RMF statement → question): `wiki/AI-RMF-model.md`. The rules:
- **Scope comes from how AI is used, never sector or certifications.** Sector only sets the minimum priority of findings.
- **Selection only filters** (role, producer details, AI areas). `pick_questions.py (--framework ai)` never ranks or
  rewrites.
- **Every AI question is `full_discovery`; there is no gap rule.** AI questions never repeat what the
  CSF sheet or ISO 27001 covers.
- **Ask about practice, not checkboxes** (how, how often). A policy is asked as practice: how people learn of it and its
  changes. Never who does it or where it is recorded, in the bank or on the sheet: the columns answer those
  (`prompts/question_writing_rules.md`).
- **Sources:** the Playbook sets what good looks like; the AI RMF questions come from it only.
  OWASP LLM Top 10 is not a source. A source is used only if its licence lets this repository share what is built
  from it.
- **The maintainer rebuilds a bank when a source it was built from changed, or when it passes its age limit.** The AI RMF
  questions are redrafted on their harness (`/harness ai_rmf_questions`): what passes its evaluator is stored, the rest
  waits for a person.
- **Profile XLS schemas are fixed by the Stage 2 writer;** reporting reads them as they are.
- **Every question sheet asks for a scorable answer:** the same columns on every sheet (see The questionnaire). Its
  first row is the instructions as short bullets, one a line, and the headers the client fills carry notes
  (`data/common/questionnaire_text.json`).

## External AI track
Unknown AI outside the organisation coming in after its information, directly (scrapers, other people's agents and MCP
clients reaching its applications) or through its people (AI-made phishing, deepfakes), and what that changes for a
CSF outcome. Every organisation gets it, whether it uses AI or not.
- **It calls out what AI adds to CSF; it does not change CSF.** CSET's question text stays word for word. The CSF row names the
  AI threat and says why the outcome matters more (`matters_more`, a person's decision). A priority is raised only by a
  rule (a category profile's exception), never by the call-out.
- **External AI has no AI area.** An area is how the organisation uses AI; for AI outside, how it came about does not
  matter, only what it hits. Each subcategory has its **threat** and its **impact** on the organisation (data,
  process, assets, people, as in `question_rules.json` `definitions.impacts`). Business continuity is the **process**
  impact: a
  business process or application must change (identity proofing that relies on seeing or hearing a person, customers
  reaching the business through AI platforms).
- **Not External AI:** a supplier's or vendor's AI (known, under contract: the vendor AI area of the AI RMF sheet); an
  agent acting with a real customer's identity (an authorised user: detecting the bot and preventing mass abuse is
  the CSF sheet's monitoring and access control); business continuity of the organisation's own AI use (the internal
  process and customer-facing areas).
- **The CSF subcategories are a list a person keeps** (`data/ai/external_ai_subcategories.json`): where AI
  outside changes what the organisation must do, its security controls and the business itself (how customers reach
  it through AI, its legal position, identity proofing, how its risks are recorded and rated). Any active CSF 2.0
  subcategory may be added. The questions come from the threat and the outcome.
- **The threat and its impact are a person's decision;** agents write only the questions, from the threat (one, or two
  when the threat
  holds two practices). A threat an agent seeds or carries over is stored as `needs_human_review`, and no question is
  written from it until a person sets it pass in the review sheet.
- **What to show comes from the row, not the bank:** the sheet's row shows the row's "Show:" line
  (`questionnaire_rows.json`) and its short threat name; the long threat is in the Read me. For a subcategory with
  no row yet, the Show line is NIST's implementation examples.
- **A client run asks every reviewed question;** there is no intake filter, and nothing still needing review is asked.
