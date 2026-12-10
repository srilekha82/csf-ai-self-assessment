# Stage 3 build spec: roadmap, reports and hub

Agreed with the user on 9 Dec 2026 (plan doc, Build specs tab). Branch `claude/reports`, one PR. Stage 2 is built at
the same time from `docs/stage2_build.md` on `claude/scoring`: never edit its files.

## Ground rules (both tracks)

- Read `DESIGN_RULES.md` first. A client run is scripts only, never an agent.
- Every rule and text goes in a data file, never in code. Each rule there (phases, top gaps, texts, colours) is the
  maintainer's to tune, and changing one changes the results. A data file's `description` says only what each section
  holds.
- Tests read a frozen copy of the rules (`tests/fixtures/sample_run/rules/`), so tuning the real files never breaks
  them. Add a frozen copy of every rule file you read.
- Commands hold only their steps. Scripts print counts and paths, never the client's answers.
- Update only your own wiki page (`wiki/Reports.md`). Never edit the shared files (`wiki/Home.md`, `wiki/_Sidebar.md`,
  `CLAUDE.md`, `README.md`, `TODO.md`): one docs PR updates them after both tracks are merged.
- Unit tests and data checks pass (`CLAUDE.md`, Running).

## Already on main (the contract with Stage 2)

- `tests/fixtures/sample_run/expected/`: the two final profiles, `csf_profile_Sample_self_rated.xlsx` and
  `ai_rmf_profile_Sample_self_rated.xlsx`, in exactly the form Stage 2 will write. Build and test against them; read
  the fixture's README. Rows outside the sample are blank.
- `data/common/report_style.json`: function colours (CSF and AI RMF), level scale 1-4, priority colours, review fills,
  fonts.
- `data/common/scoring_rules.json`: `target_levels`, the per-level table (what each level requires, the kind of
  evidence), for the roadmap's "what proves it".

What the profiles hold: levels and targets as numbers; Priority Critical, High, Medium or Low; Included Yes or No;
Notes lines; a Current Status (CSF column F, AI RMF column G) filled `lowered` or `level_4_review` marks a lowered level
or a level 4 claim for review; Considerations (CSF) holds the External AI answer as "External AI (<threat>): level n.".

## What to build

| Part | Spec |
|---|---|
| Files | `scripts/roadmap.py` (the steps, their order and phases); `scripts/report.py` (writes the pages); `templates/report/` (the HTML layouts); `data/common/roadmap_rules.json` (`phases`: the phase list and the first phase per priority; `top_gaps`: 5; `dependencies`: prerequisite links drafted from NIST's text, each marked NIST-stated or own judgement, for the user to review in the PR); `.claude/commands/report.md`; `wiki/Reports.md`; `tests/test_report.py` |
| Reads | The two final profiles only (exit 1, "accept the profiles first", if missing); `report_style.json`; `target_levels` in `scoring_rules.json`; `roadmap_rules.json` |
| Hub | Top to bottom: "Self-rated by <Org> on <date>; not an audit"; spider charts (CSF by function, AI RMF by category; average current and target per spoke, to one decimal); key points (Critical gaps first; the top gaps by priority then gap, each linked to its roadmap step; Critical and High outcomes at level 1; External AI threats below the row's target; level 4 claims for review and levels lowered); the roadmap summary (steps per phase per framework, each number linked to that report's Roadmap tab at that phase); links to both reports and both Excel profiles |
| Heatmap tab | DSOMM-style circular heatmap. Slices: categories, grouped by function in NIST colours; rings: levels 1-4. Cell: "x of y", y = the category's included subcategories whose target reaches that level, x = those there today; colour = x / y on the level scale; grey when y = 0. Clicking a cell lists its subcategories (current, target, gap, priority); clicking a row shows its detail (practices, owner, references, notes) |
| Roadmap tab | One step per level crossed, for every included subcategory with a gap; each subcategory its own steps (a joined pair shows "Answered together" in its Notes). Order: priority, then gap, prerequisites first. Phases: the first step in its priority's phase (Critical and High 0-3 months, Critical first; Medium 3-6; Low 6-12), each later step one phase on, past 12 months "Later (12+ months)"; a prerequisite moves up to its dependant's phase. Each step: outcome, level from -> to, owner (Target Roles), what to do (Target Practices or Target State), what proves it (the step's level in `target_levels`), references |
| Not applicable | Included No: left out of every chart, count and step |
| Look | One self-contained HTML file per page; charts drawn by the script as SVG; tabs and clicks in plain JavaScript; no outside libraries or web fonts (system fonts from `report_style.json`); prints cleanly |
| Output | `<run_dir>/report/`: `hub_<Org>_self_rated.html`, `csf_report_<Org>_self_rated.html`, `ai_rmf_report_<Org>_self_rated.html`, and copies of the two final profiles, linked from the pages |
| Command | `/report <run_dir>`, and the Python step |
| Tests | Against the sample's expected profiles: heatmap x of y and grey cells, step splitting, phases and prerequisite moves, key points, Not applicable left out, refusal without the final profiles |

## The roadmap the sample must give

With no prerequisite link between these rows (the frozen `roadmap_rules.json` used by the test):

| Framework | Subcategory | Priority | Steps |
|---|---|---|---|
| CSF | GV.PO-01 | Critical | 2->3 in 0-3 months, 3->4 in 3-6 |
| CSF | PR.AA-05 | Critical | 2->3 in 0-3 months, 3->4 in 3-6 |
| CSF | PR.DS-11 | High | 1->2 in 0-3 months, 2->3 in 3-6 |
| CSF | ID.RA-03 (External AI) | High | 1->2 in 0-3 months, 2->3 in 3-6 |
| CSF | RC.RP-01 | Low | 1->2 in 6-12 months |
| AI RMF | GOVERN 1.3 | Critical | 2->3 in 0-3 months, 3->4 in 3-6 |
| AI RMF | GOVERN 4.2 | Critical | 2->3 in 0-3 months, 3->4 in 3-6 |
| AI RMF | MANAGE 3.1 | Medium | 2->3 in 3-6 months |

No steps from the CSF level: ID.RA-03 (current 4, target 3, for review; its External AI answer has its own steps), GV.SC-10 and MANAGE 3.2 (Included No). Roadmap summary: CSF
0-3 months 4, 3-6 months 4, 6-12 months 1; AI RMF 0-3 months 2, 3-6 months 3. Key points: Critical gaps GV.PO-01,
PR.AA-05, GOVERN 1.3, GOVERN 4.2; at level 1 PR.DS-11 (High); External AI ID.RA-03 at level 1, below target 3; for
review ID.RA-03; lowered GV.PO-01, PR.AA-05, PR.DS-11.

When done, report: what you built, the test results, and anything this spec did not settle (and what you chose).
