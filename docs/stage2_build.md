# Stage 2 build spec: scoring and the profile writer

Agreed with the user on 9 Dec 2026 (plan doc, Build specs tab). Branch `claude/scoring`, one PR. Stage 3 is built at
the same time from `docs/stage3_build.md` on `claude/reports`: never edit its files.

## Ground rules (both tracks)

- Read `DESIGN_RULES.md` first. A client run is scripts only, never an agent.
- Every rule and text goes in a data file, never in code. Each rule there (levels, impacts, Critical, targets, texts,
  colours) is the maintainer's to tune, and changing one changes the results. A data file's `description` says only
  what each section holds.
- Tests read a frozen copy of the rules (`tests/fixtures/sample_run/rules/`, as the AI tests do with
  `tests/fixtures/ai/`), so tuning the real files never breaks them. Add a frozen copy of every rule file you read.
- Commands hold only their steps. Scripts print counts and paths, never the client's answers.
- Update only your own wiki page (`wiki/Scoring.md`). Never edit the shared files (`wiki/Home.md`, `wiki/_Sidebar.md`,
  `CLAUDE.md`, `README.md`, `TODO.md`): one docs PR updates them after both tracks are merged.
- Unit tests and data checks pass (`CLAUDE.md`, Running).

## Already on main (the contract with Stage 3)

- `data/common/scoring_rules.json`: `target_levels` (what levels 2-4 require, and the kind of evidence) and `texts`
  (every fixed wording in the profiles). Add your other rules to this file.
- `data/common/report_style.json`: function colours, review fills (`lowered`, `level_4_review`).
- `templates/ai_rmf_profile_template.xlsx`: has a Notes column (L).
- `tests/fixtures/sample_run/`: the test written from the design. Read its README. `score.py` on
  `Sample_2026-12-09/`, then `--accept`, must produce `expected/*.xlsx` cell for cell (values and fills). If you
  believe an expected cell is wrong, do not change it: report it.

## What to build

| Part | Spec |
|---|---|
| Files | `scripts/score.py`; rules added to `data/common/scoring_rules.json`; `.claude/commands/score.md`; `wiki/Scoring.md`; `tests/test_score.py`; three lines in `scripts/prefill.py` that save what it wrote to `prefill_cells.json` (format: the fixture's, `{sheet: {row id: {column header: text}}}`); in `data/ai/severity_rules.json`: finance added to the people sectors, Critical added as a fourth level, and harm to people "Yes" and "A regulator could act or fine us" mapped to Critical (update `ai_priority.py` and its tests to match) |
| Reads | `filled_questionnaire_<Org>.xlsx` only (exit 1, "run /check-answers first", if missing), including its AI systems sheet (skip a system whose name starts with "Example"); from the run folder: the rows and scope files, both intakes, `soa_parsed.json` and `prefill_cells.json` if present; the ISO 27001 crosswalk, and PCI DSS if the client holds it; the two profile templates; `report_style.json` |
| Current level | Status as a number, lowered: 2+ needs How you do it (not only the grey prompt), else 1; 3+ needs Evidence that is not only the prefill's SoA text (`prefill_cells.json`), and Who does it, else 2. Level 4 stands, marked for review. Joined rows: both outcomes get the same values. Not applicable: Included No, How you do it as Rationale, the rest blank |
| Included, Rationale | From `csf_scope.json` and `ai_scope.json`. Asked: Yes, "Assessed for every organisation" (CSF); "Asked because you use AI", plus "; your AI areas: ..." when the stored reason names areas (AI RMF). Not asked: No, with the stored reason |
| Priority | Four levels: Critical, High, Medium, Low. Impacts: the client's Yes marks, else the row's default. Each impact gets a level: data from data sensitivity (regulated High, confidential Medium, else Low); operations and systems from business criticality (minutes or hours High, a day to 3 days Medium, a week or more Low, none set Medium); people High in healthcare, OT and finance, else Medium. The highest wins; no impact Medium. High on the sector's key impact is Critical (healthcare and OT: people; finance and SaaS: data; others: none). AI rows of a client with AI: the higher of this and `ai_priority.py`. `sector_bumps` not used |
| Target | Critical 4, High 3, Medium 3, Low 2 |
| CSF columns | Current and Target Priority: the priority. Current Status: level. Current Policies and Current Internal Practices: How you do it (blank if only the prompt). Current Roles: Who does it. Current References: the ISO 27001 controls the SoA lists for the row, else "Not available". Current Evidence: Evidence. Target CSF Tier: target. Target Policies: the target level's requirement. Target Practices: the row's bullets, else NIST's examples (CSF rows have no bullets). Target Roles: Suggested team. Target References: ISO 27001 (Annex A controls), PCI DSS if held, CIS ids. Notes: why that priority and target, lowered levels, level 4 for review, joined rows. Considerations: the External AI answer for the same outcome |
| AI RMF columns | Priority; Applicability Layer (User, Developer, or both, from the role); Current and Target Maturity; Current State: How you do it and Who does it; Target State: the target level's requirement, the bullets, the evidence line, CIS ids; Current Evidence; Notes as CSF |
| Colours | Current Status cell: lowered `lowered`, level 4 claim `level_4_review` (`report_style.json`) |
| Output | `csf_profile_<Org>_self_rated_draft.xlsx`, `ai_rmf_profile_<Org>_self_rated_draft.xlsx`, `score_note.md` (counts, the rows lowered and for review). A rerun replaces only the drafts. `score.py <run_dir> --accept` copies the drafts to their final names (no `_draft`), the only files Stage 3 reads |
| Command | `/score <run_dir>`: score, tell the user to review the drafts; on their OK, `--accept` |
| Tests | The sample run, cell for cell. Small cases for what it does not cover; refusal without the filled file; draft then accept |

Function and category rows stay headings as the templates have them. No roll-up in the profiles.

When done, report: what you built, the test results, and anything this spec did not settle (and what you chose).
