# TODO

## Stage 1: questionnaire — done 2026-12-07
`/generate-questions` writes one `questionnaire.xlsx` (CSF, AI RMF and External AI sheets) from the committed CSF, AI
RMF and External AI banks. Steps 1-6 below are done; kept as a record.

1. **`/build-ai-bank`: done 2026-12-01** (branch `claude/ai-bank-pilot`). Pilot reviewed and accepted; mapping
   re-drafted for internal process, customer-facing (business continuity) and vendor AI (suppliers' AI) and accepted;
   External AI redefined (unknown outside AI, threat + impact, 12 subcategories; suppliers moved to vendor AI, PR.AA-05
   dropped); foundation (31), areas (41) and External AI (12) banks current; `record_bank.py ai-check` passes.
   Left for a person:
   - Review done 2026-12-01: MAP 1.6 Q7 split into two questions; MAP 4.1 Q4 no longer asks about the data sent
     (MEASURE 2.10 asks it). Nothing in the AI banks needs human review.
   - The user confirmed on 2026-12-01 the pilot acceptance, GOVERN 1.2 (incl. the question for AI in use "none"),
     ID.RA-04, the 240 area questions and the data-checks CI job, after they had been recorded without asking first.
   - 4 area questions keep the generic evidence line (their written lines failed the check twice).
   - The CIS guide PDFs and `data/ai/cis_ai_safeguards.json` live only on the machine that ran the build: put the PDFs
     in `data/ai/source/` again before the next rebuild.
2. **Data checks into CI: done** (`data-checks` job in `.github/workflows/unit-tests.yml`; they need no CIS text).
3. **End-to-end run: done 2026-12-02** (the user ran five clients in a Codespace; the review below is its result). One
   final run after the leaner AI RMF sheet (step 4), not before: the CI data checks already re-check the typical clients'
   picks on every PR.
   **Review of the first five runs (2026-12-02):**
   - Done (PR #80): AI in use unsure gets the organisation-wide questions as for no AI; short names in the Area column
     (LLM input, LLM output, Model development, LLM model, Shadow AI ...); an Impact column; External AI in the AI RMF
     sheet's columns with AI threat in place of Area; an "AI areas" legend sheet; a worked example row in AI systems.
   - Done since: PR #81 (instructions for Answer and Evidence on every sheet, plain labels, Source and Confidence
     hidden, External AI evidence lines; PR.DS-01 gets an AI-specific second question, the encryption control itself
     stays on the CSF sheet) and PR #82 (foundation rebuilt after the accepted pilot: separate user and builder
     questions, per-group limit 4, needs_areas).
4. **Leaner questionnaire: done 2026-12-04** (branch `claude/leaner-questionnaire`; three review rounds with the user
   and a second reviewer). One row per subcategory on every sheet, the same 12 columns (Status, How you do it, Who does
   it, four impact columns, Evidence), bullets as a guide ("Cover in your answer"), themes for rows that span several AI
   areas, role-based core questions, four joined rows, general bullets for builders too, the overlap check applied
   (`data/ai/questionnaire_rows.json`). AI RMF rows per typical client 12 / 28 / 62 / 68 / 67 (was 15 / 51 / 188 / 222
   / 249 questions); CSF 106 rows for every sector (ACET and SSG IT as bullets); External AI 12 with short threat
   names. The SoA adds a line ("implemented: confirm with evidence") instead of questions; sector bumps become a
   priority raise for Stage 2; CSF category impacts; legal or regulatory trouble as an AI systems column; a
   self-contained file (Read me, AI areas with Usage / Component and "covered elsewhere", a hidden Run sheet).
   **SoA dropped from Stage 1 (2026-12-05, the user's decision):** no SoA question or reading in `/csf-questionnaire`;
   certifications alone set the hidden question type and confidence. `record_soa.py` and `prompts/soa_reader.md` were
   kept, unused, for Stage 2, then removed on 2026-12-07: `read_soa.py` reads the SoA with no agent.
5. **Docs refactor** (after step 4; design agreed 2026-12-07). Three parts, three audiences: README (anyone: what it
   does, how to use it, links), the wiki (technical people: `wiki/` in the repo, published to the GitHub wiki on merge;
   sidebar groups Start, Use, Understand, Maintain, Change, Reference) and GitHub Pages (later, below). Each fact in one
   place: a script's header, a command file, a data file's `description`, or one wiki page.
   - Done: wiki outline (PR #89), publishing (PR #90), the rule (DESIGN_RULES 11), the reminder hook, `/docs-check`,
     `/how-to`, CLAUDE.md pointing to the wiki.
   - Done: every wiki page and the README filled from the current code (incl. AI areas with Scope and AI threat, the
     mapping's "Also covers" and review flags, the intake's newer questions, the AI systems sheet's columns, External
     AI's `without_cis`, the 12-01 to 12-05 changes and the SoA drop); `docs/` removed and references repointed.
   - Done 2026-12-07: `data/ai/mapping_rules.json` (and its test fixture) points to `wiki/AI-RMF-model.md`, then
     `record_bank.py ai-revalidate` (14 areas stamped current, 0 problems; only the stored rules fingerprint changed,
     the rows and the acceptance are untouched).
   - Done: the commands trimmed to their steps (440 → 333 lines); background is in the wiki and the script headers.
6. **Final end-to-end run: done 2026-12-07** (after the docs refactor, step 5; agreed 2026-12-06). Regenerate the five clients'
   questionnaires on current main (the workbooks of 2026-12-04 predate the SoA drop) and check them against the other
   session: could a client, or a Stage 2 agent with only the file, fill every row? Fix what it finds; then Stage 1 is
   done.
   - Done 2026-12-07: the user's five intakes replayed on main, 0 cell differences; two fresh reviewers (consulting
     and manufacturing workbooks, the file only, as client and as Stage 2 agent).
   - Fixes from the review (branch `claude/questionnaire-review-fixes`, the user's decisions 2026-12-07): CSF
     "Show:" relabelled "Examples:"; GOVERN 1.2 asked of no-AI and unsure clients as their rule on AI use (it was
     lost in the layout; AI RMF rows per typical client now 13 / 29 / 62 / 68 / 67); a Show line for Shadow-AI-only
     rows (`show_shadow_ai`); bullet wording (no repeated titles, no "Shadow AI found in use:", tags after the text
     and none on a one-area row); drop-downs refuse typed values; Who does it is free text with the usual teams in
     its note; a ✓ line on confirmatory CSF rows; the Read me's Before you start, Answered by / Date and terms.
   - Kept as is: CSF questions word for word from CSET (also their grammar and US examples); the AI systems sheet's
     long headers; the hidden assessor columns; overlaps between sheets.
   - Follow-ups the same day: impact columns headed "<name> impact (Yes/No)" and the usual teams in each sheet's
     instructions (PR #96); Financial loss on the AI systems sheet gets None and no currency, notes on the unclear
     bands (PR #97); the Read me's The columns table, every column defined in one place (PR #98). The user's last
     three workbooks matched main cell for cell; the user signed Stage 1 off.

## Docs: which steps need no Claude
- Say in the wiki (and the command files where they list steps) which steps run with Python alone, with no Claude
  session or agent: e.g. `record_bank.py ai-revalidate` after a rules edit (it only re-checks the saved mapping and
  refreshes its fingerprints), `check_freshness.py`, the data checks. Today the docs read as if every step needs
  Claude (found 2026-12-07). Client run done 2026-12-07 (README, Getting started, Making a questionnaire "With
  Python"); the maintenance steps above are left.

## Stage 2: answers → profile XLS — now
- Freeze the Stage 1 → Stage 2 contract first: questionnaire columns, stable ids for the AI and External AI
  questions, answer format, scale, comparing runs. From the 2026-12-07 review, decide: how a CSF answer and the
  External AI answer for the same subcategory combine (12 shared ids); the rule from Status, process and evidence
  to a level, and what blank and Not applicable mean; scoring a joined row (two ids, one answer) and a row that
  covers several AI areas (one Status); Stage 2 reads the run folder (rows, scope, intake), not only the workbook.
  Done (2026-12-07): Status is the level, picked in the workbook: 1 Not done or ad hoc / 2 Written down / 3 Done with
  records / 4 Measured and improved, or Not applicable (drop-down, header note, Read me, tests); a row only partly at a
  level takes the lower one.
- Every client step is a script, no agent (decided 2026-12-07; `DESIGN_RULES.md`, Two kinds of use). Inputs: the filled
  workbook and, if held, the ISO SoA, read by a script (our SoA template, other layouts by lookup tables, else no
  prefill). A row whose only evidence is the SoA is capped at level 2. SoA template and `read_soa.py`: done
  2026-12-07; the prefill questions (six, every organisation; 2026-12-08), the SoA prefill of CSF rows and the nudges from the client's answers (`prefill.py`,
  `/prefill`): done 2026-12-08. Completeness check (`check_answers.py`, `/check-answers`): done 2026-12-09. Merge of copies sent to teams
  (`merge_answers.py`, run by `check_answers.py` when given the copies): done 2026-12-09. Scoring reads only
  `filled_questionnaire_<Org>.xlsx`, which the check writes when every Status is filled and valid (2026-12-09).
- Test data: a generator of fictitious companies (`tests/generator/`), with outputs and their `truth.json` under
  `tests/fixtures/companies/<name>/`. The pipeline never imports it. Build one company end to end first.
- Answer flow: people fill one shared workbook in Excel (or copies per team, merged), a script lists what is
  missing; no agent reads documents or drafts answers (dropped 2026-12-07).
- Every client step gets both a Claude command and the Python steps (decided 2026-12-07): prefill (SoA and the six
  prefill questions), then people fill and save the workbook, then merge and completeness check, scoring, profiles.
- Scoring design (agreed with the user 2026-12-09). Reads only
  `filled_questionnaire_<Org>.xlsx` (the check writes it when every Status is valid).
  - Current level = Status, lowered by rules: 2+ needs How you do it (not only the prompt), else 1; 3+ needs Evidence,
    not only the SoA's text, and Who does it, else 2. Level 4 cannot be checked by a rule: it stands, marked for review.
    The evidence-kind cap is dropped (it needs judgement).
  - Included / Rationale: from the run folder's scope files (why asked or not); Not applicable → Included No, the
    reason from How you do it.
  - Priority: each row's impacts (the client's Yes, else the default) → data from data sensitivity, operations and
    systems from business criticality, people High in healthcare, OT and finance, else Medium; the highest wins (none:
    Medium). AI rows of a client with AI: the higher of this and the AI systems sheet (`ai_priority.py`).
    Four levels: High on the sector's key impact is Critical (healthcare and OT: people; finance and SaaS: data;
    others: none); an AI system with harm to people Yes or "a regulator could act or fine us" is Critical.
    `sector_bumps` not used for now.
  - Target: Critical 4, High 3, Medium 3, Low 2.
  - The profile marks lowered levels and level 4 claims in colour, with a line in Notes; a reviewer edits the profile,
    and has the last word (scoring does not overwrite a profile unless --replace). "self_rated" in the file name.
  - Profile columns: levels as numbers (1-4); Priority in Current and Target Priority; How you do it, Who does it and
    Evidence in the Current columns; Target Policies and the kind of evidence from a per-level table (scoring data
    file); Target Practices = the row's bullets (CSF: NIST's examples), Target Roles = Suggested team, Target
    References = ISO 27001 controls for every client, PCI DSS for clients holding it, CIS ids (AI rows); Notes = why that priority and target, lowered levels, level 4 for review; Considerations (CSF) =
    the External AI answer. Function and category rows stay headings: the roll-up is decided with the Stage 3 report.
  - Draft, then final: scoring writes the two profiles as `_draft`; the reviewer edits them; `score.py --accept`
    saves them under their final names, the only files Stage 3 reads. Document the whole Stage 2 flow properly once
    Stage 3 is done.
  - Rules and texts in a scoring data file, not in code.
- After Stage 3: `run.py`, a command-line orchestrator over every client step (shows where a run is, runs the next
  step, stops at the person steps: filling, review). Built last, over the finished scripts (agreed 2026-12-09).
- Write the two profile XLS files (`templates/`).

## Stage 3: reports — rebuild after Stage 2
One report per profile XLS (CSF, AI RMF) and a page linking both, built from scratch.

## GitHub Pages: later, its own session
For a lay reader (executives, anyone), served from main; lightweight, easy to maintain and navigate (how it is built
decided then). Ideas: why security always mattered and why more now (speed and scale; the question was never whether
data can be stolen but how to prevent and manage it, balanced against doing business; roles change); what AI changes
(faster attacks and analysis, man vs bot, always-on security); CSF as the foundation and how AI shifts priorities;
what the tool is and is not (a self-check, not an official assessment); the stages (maturity questions, fill them,
find the gaps, test control statements against your platforms, check for drift); a worked example (kept in the wiki's
AI RMF model page until then).

## Parked
- Unit tests for each `compute_scope.py` state (today it is tested end to end, through `tests/check_picks.py`'s five
  typical clients, and for its certification states).
- With the prompt review: store review reasons in the AI banks as a list per question instead of one joined text
  (removes about 40 lines of splitting and joining in `ai_questions.py`).
- A small evaluation set (20–30 questions with known verdicts) to measure prompt changes; seed it from the pilot.
- An agent-free driver script for the bank-build loops (an agent carries out the commands today).
