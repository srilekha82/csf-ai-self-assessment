# Reports

Covers: `.claude/commands/report.md`, `scripts/report.py`, `scripts/roadmap.py`, `templates/report/`,
`data/common/roadmap_rules.json`, `data/common/report_pages.json`

Stage 3, after the profiles are accepted (`score.py <run_dir> --accept`): three pages that show where the
organisation stands and what to do next, read from the two final profiles only. Run on the run folder
`runs/<Org>_<date>`, from the repo root. The script calls no AI and no network service.

## What it writes
In `<run_dir>/report/` (a rerun replaces them):

| File | What |
|---|---|
| `hub_<Org>_self_rated.html` | The summary: start here |
| `csf_report_<Org>_self_rated.html` | CSF 2.0: Heatmap and Roadmap tabs |
| `ai_rmf_report_<Org>_self_rated.html` | AI RMF 1.0: Heatmap and Roadmap tabs |
| `csf_profile_<Org>_self_rated.xlsx`, `ai_rmf_profile_<Org>_self_rated.xlsx` | Copies of the final profiles, linked from the pages |

Each page is one self-contained HTML file: the charts are SVG drawn by the script, the tabs and clicks plain
JavaScript, no outside library or web font, so it opens offline and prints cleanly (both tabs print).

The file names, the report folder and the layouts' folder are in `scripts/config.py` (`RUN_FILES`, `REPORT_TEMPLATES`),
like every other path.

## What counts
A subcategory counts when the profile has it Included (Yes) with a current and a target level. Included No (Not
applicable) is left out of every chart, count and step. Function and category rows are headings only.

## The hub
What to act on first, then the picture; each list is one line per outcome. Top to bottom:
- **"Self-rated by <Org> on <date>; not an audit"** (the organisation and date from the run folder's name), then the version
  used and the questions' build date (`tool_version.json`; left out for a run without one).
- **At a glance:** per framework, the outcomes below target, how many are Critical or High, the steps in the
  first phase, and, when any was, how many outcomes were rated with their category ("12 of 106 outcomes rated with
  their category"; `texts` `rated_with`).
- **Key points,** CSF before AI RMF, the order of the assessment. First, for a framework where more than 60% of
  the included outcomes are Critical or High (`report_pages.json` `dominance`, `dominance_priorities`), a warning
  that priority no longer separates the work and the roadmap orders it by gap. Then the top gaps, one list per framework side by side
  (`top_gaps` each, by priority, then gap), then the External AI threats below their target (CSF outcomes, at the CSF outcome's priority; from
  `profile_data.json`, whatever the CSF row's own answer), each linked to its first roadmap step; **Check these
  levels**, one list of the levels lowered and the level 4 claims for review (the Current Status fill,
  `report_style.json` `review_fills`), CSF first, each opening the outcome's window; below it, for a client with AI
  who listed no AI usage, a warning that the AI RMF priorities use the intake's worst case only (`no_usage_listed`).
  A list longer than
  `hub_list_max` folds the rest under "and n more".
- **Roadmap summary:** steps per phase per framework, each number linked to that report's roadmap at the phase.
- **Spider charts:** CSF by function, AI RMF by category; the average current and target level of each spoke, to one
  decimal, also as a table. In the function colours, as the heatmap: a band in the function's colour outside each
  spoke (an AI RMF category takes its function's), the spoke's point in it, with the function legend; the current
  shape is neutral and the target a dashed line (`report_style.json` `spider_colours`). An outcome above its target counts at its current level in the target average (it is
  already beyond what its priority needs), so the target line never falls inside the current shape. A spoke with no
  included outcome is left off and named under the chart.
- **Links** to both reports and both Excel profiles.

## The heatmap tab
A circular heatmap: a slice per category, grouped by function in its colour (CSF: NIST's; AI RMF: our own, as NIST publishes none, `report_style.json` `function_colours`); rings are levels 1 (inside) to 4.
A cell is "x of y": y is the category's included outcomes whose target reaches that level, x those at it today. The
colour is a shade of the function's colour (the slice's outer band): the larger x / y, the darker
(`report_style.json` `heatmap_shades`); grey when y is 0. Clicking a cell
lists its outcomes (current, target, gap, priority; a tick marks those there today), with how many of the category's
outcomes were rated with it, when any was (`texts` `rated_with_category`); clicking one opens the outcome's
window: its roadmap steps, if any, and the profile columns in `detail_columns` (`report_pages.json`; keys of `profile_sheets.json`
`columns`).

## The roadmap tab
The tab is short lines; the detail opens in a window. First **Foundations**: the outcomes other steps build on in
parallel (`parallel` links, mostly GOVERN), listed once, folded behind one line ("18 foundations below target; 51 steps
build on them in parallel"): start that work now from the outcome as NIST describes it, and check it against each
foundation once it reaches its level. Then one table per phase, **one line per outcome with steps in the phase**: the
outcome, what it is, its levels in the phase ("2 → 3"), priority and owner. Clicking a line (or a link from the hub,
`#outcome=<id>`) opens the outcome's **window**: Priority (the priority and target, with the simple
line), Why this priority in plain words (the worst case, the AI usages, how the protection leads to harm, when the
reach cap decided it, the exposure rules; `profile_data.json` `why`, the Notes' wording kept as `detail`),
owner, references, Notes (without the priority and reason lines, already shown), Needed by, Improves, and for a foundation the
steps to check against it; the AI usage behind the priority, folded: each usage by name only (cut where the client's
description starts, `system_name_ends`; the full text stays in the profile's Notes); then each step ("Level 2 → 3 (0-3 months)") with what the level asks, what
proves it and what it builds on; then NIST's text once, folded; then the profile columns, folded. Printing gives the
lines; the window is for the screen.

**Group lines** (display only; the profiles keep one row per outcome): outcomes of one category that were all rated
with the category (blank quick lines, `profile_data.json` `rated`) and share current level, target and priority, two
or more of them, are one line: "PR.PS (3 outcomes)", the category's name, "2 → 3" (`texts` `group_id`; two groups in
one category add their levels to the id). Its window has the priority and why, the owner and the steps, then the
outcomes it covers, each opening its own window (`group_outcomes`), and "Also in PR.PS, on their own: PR.PS-01,
PR.PS-05" (`group_others`). An outcome of that category with its own line adds "Category: PR.PS; the others rated
with the category are one step in 3-6 months" (`in_group`). The outcomes of a group move together: a `move` link on
one moves them all. Ordering and phases are otherwise unchanged.

The steps behind the lines: one per level crossed, for every counted subcategory below its target; joined rows each get their own steps (their
Notes say "Answered together"). The first step goes in its priority's phase (`phases.first_phase`: Critical and High
0-3 months, Medium 3-6, Low 6-12), each later step one phase on, and past 12 months "Later (12+ months)".

**External AI:** a CSF outcome whose External AI answer is below the outcome's target gets its own steps, even when
the outcome itself is Not applicable (a threat with no control in place is still a gap), from that level to the target, as "<id> (External AI)", with the outcome's priority, phases, owner and
references, counted with CSF. What to do names the threat ("Cover this outcome against AI used by others: ..."). So an
outcome at its target for CSF can still have External AI steps: in the sample, ID.RA-03 (Medium, target 2) is at 4
for CSF but 0 for External AI, so it gets 0 to 1 (3-6 months) and 1 to 2 (6-12 months). The hub's External AI key point links to the first
step. When the outcome is Not applicable, the first step's Builds on says so: check which control counters the
threat, and build it if none does (`texts` `external_control_missing`). A step without references leaves the line out.
The wording is in `report_pages.json` `texts` (`external_step_*`).

**Dependencies** come from the dependency tree, `data/common/dependencies.json`
([Roadmap dependencies](Roadmap-dependencies.md)). A link never delays a step. `move`: for a dependant's step to level L, every prerequisite step
to level L or below moves up to that step's phase if it was later. `move` and `order`: within a phase the prerequisite
comes first. `parallel` (GOVERN's links) and `feedback` links change no phase and no order. An External AI step takes no part in the
tree's links: External AI is a threat from AI used by others, countered by its own CSF outcome, so the step builds on
that outcome (`dependency_rules.external_ai`, a `move`): where the control is below the level the step aims for, its
steps are pulled up and built first; where it is in place, the step builds on nothing. Otherwise steps are
ordered by priority, then gap (largest first), then CSF before AI RMF and profile order. A cycle in the links stops
the script.

Each step carries the outcome, the level from and to, the priority, the owner (the client's Who does it, else the
Suggested team), what to do (the step level's requirement, `scoring_rules.json` `target_levels`, then the row's
bullets), what proves it (the step level's evidence; on the last step also the row's own evidence line), the references
(CSF: the target references; AI RMF: none) and the Notes. Owner, what to do, proof and references come from
`profile_data.json`, which `score.py --accept` writes with the profiles, so the report never reads back the profiles'
wording; levels, priority, Included and Notes come from the profiles themselves, so a reviewer's change there counts.
The report refuses a run without `profile_data.json`, or whose profiles changed after they were accepted. Then its path, from the tree:
"Builds on" (the prerequisite steps it uses, with their level and phase), and for the outcome "Needed by" (the
outcomes that build on it) and "Improves" (feedback); the `parallel` prerequisites are the Foundations, shown once.
Each lists up to `max_listed` (`report_pages.json`) ids, those a link names most precisely first (a subcategory, then a
category, then a whole function), then "and n more".

## Changing the rules
Phases, the first phase per priority and the dependency rules are in `data/common/roadmap_rules.json`; the phase
labels, the number of top gaps, the dominance warning, the detail columns and every wording on the pages in
`data/common/report_pages.json`; the profile columns in `data/common/profile_sheets.json` `columns` (one copy, for
scoring and the reports); colours, fonts and the heatmap shades in `data/common/report_style.json`; the page layouts in `templates/report/`. The tests read frozen copies of the rules
(`tests/fixtures/rules/`, with a small dependency tree), so tuning the real files does not break them.
The tree itself is changed only through review ([Roadmap dependencies](Roadmap-dependencies.md)).

## Run it
With Claude: `/report runs/<Org>_<date>`.

With Python:

```bash
.venv/bin/python ./scripts/report.py runs/<Org>_<date>
```

It stops (exit 1, no page written) if either final profile is missing: accept the profiles first.
