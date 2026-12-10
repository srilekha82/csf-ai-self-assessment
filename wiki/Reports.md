# Reports

Covers: `.claude/commands/report.md`, `scripts/report.py`, `scripts/roadmap.py`, `templates/report/`,
`data/common/roadmap_rules.json`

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
Top to bottom:
- **"Self-rated by <Org> on <date>; not an audit"** (the organisation and date from the run folder's name).
- **Spider charts:** CSF by function, AI RMF by category; the average current and target level of each spoke, to one
  decimal, also as a table. A spoke with no included outcome is left off and named under the chart.
- **Key points:** Critical gaps; the top gaps (`top_gaps`, by priority, then gap, then CSF before AI RMF), each linked
  to its first roadmap step; Critical and High outcomes at level 1; External AI threats below the row's target (from
  `profile_data.json`, whatever the CSF row's own answer); level 4 claims for review and levels lowered (the
  Current Status fill, `report_style.json` `review_fills`).
- **Roadmap summary:** steps per phase per framework, each number linked to that report's roadmap at the phase.
- **Links** to both reports and both Excel profiles.

## The heatmap tab
A circular heatmap: a slice per category, grouped by function in the NIST colours; rings are levels 1 (inside) to 4.
A cell is "x of y": y is the category's included outcomes whose target reaches that level, x those at it today. The
colour is x / y on the level scale (`roadmap_rules.json` `heatmap.share_colours`); grey when y is 0. Clicking a cell
lists its outcomes (current, target, gap, priority; a tick marks those there today); clicking one shows its detail,
the profile columns in `detail_columns` (keys of `scoring_rules.json` `profile_columns`).

## The roadmap tab
One step per level crossed, for every counted subcategory below its target; joined rows each get their own steps (their
Notes say "Answered together"). The first step goes in its priority's phase (`phases.first_phase`: Critical and High
0-3 months, Medium 3-6, Low 6-12), each later step one phase on, and past 12 months "Later (12+ months)".

**External AI:** a CSF outcome whose External AI answer is below the outcome's target gets its own steps, even when
the outcome itself is Not applicable (a threat with no control in place is still a gap), from that level to the target, as "<id> (External AI)", with the outcome's priority, phases, owner and
references, counted with CSF. What to do names the threat ("Cover this outcome against AI used by others: ..."). So an
outcome at its target for CSF can still have External AI steps: in the sample, ID.RA-03 is at 4 for CSF but 1 for
External AI, so it gets 1 to 2 (0-3 months) and 2 to 3 (3-6 months). The hub's External AI key point links to the first
step. When the outcome is Not applicable, the first step's Builds on says so: check which control counters the
threat, and build it if none does (`texts` `external_control_missing`). A step without references leaves the line out.
The wording is in `roadmap_rules.json` `texts` (`external_step_*`).

**Dependencies** come from the accepted dependency tree, `data/common/dependencies.json`
([Roadmap dependencies](Roadmap-dependencies.md); empty until the first tree is accepted, and then steps are ordered by
priority and gap only). A link never delays a step. `move`: for a dependant's step to level L, every prerequisite step
to level L or below moves up to that step's phase if it was later. `move` and `order`: within a phase the prerequisite
comes first. `parallel` (GOVERN's links) and `feedback` links change no phase and no order. An External AI step takes no part in the
tree's links: External AI is a threat from AI used by others, countered by its own CSF outcome, so the step builds on
that outcome (`dependency_rules.external_ai`, a `move`): where the control is below the level the step aims for, its
steps are pulled up and built first; where it is in place, the step builds on nothing. Otherwise steps are
ordered by priority, then gap (largest first), then CSF before AI RMF and profile order. A cycle in the links stops
the script.

Each step shows the outcome, the level from and to, the priority, the owner (the client's Who does it, else the
Suggested team), what to do (the step level's requirement, `scoring_rules.json` `target_levels`, then the row's
bullets), what proves it (the step level's evidence; on the last step also the row's own evidence line), the references
(CSF: the target references; AI RMF: the CIS line) and the Notes. Owner, what to do, proof and references come from
`profile_data.json`, which `score.py --accept` writes with the profiles, so the report never reads back the profiles'
wording; levels, priority, Included and Notes come from the profiles themselves, so a reviewer's change there counts.
The report refuses a run without `profile_data.json`, or whose profiles changed after they were accepted. Then its path, from the tree:
"Builds on" (the prerequisite steps it uses, with their level and phase), and on the outcome's first step "Needed by"
(the outcomes that build on it), "Revisit when" (a GOVERN outcome not yet at its target: "GV.PO-01 reaches level 3:
check this step against it and fix any difference") and "Improves" (feedback). Each lists up to
`dependency_rules.max_listed` ids, then "and n more".

## Changing the rules
Phases, the first phase per priority, the number of top gaps, the dependency rules, the heatmap colour bands, the
detail columns and every wording on the pages are in `data/common/roadmap_rules.json`; the profile columns in
`data/common/scoring_rules.json` `profile_columns` (one copy, for scoring and the reports); colours and fonts in
`data/common/report_style.json`; the page layouts in `templates/report/`. The tests read a frozen copy of the rules
(`tests/fixtures/sample_run/rules/`, with a small dependency tree), so tuning the real files does not break them.
The tree itself is changed only through review ([Roadmap dependencies](Roadmap-dependencies.md)).

## Run it
With Claude: `/report runs/<Org>_<date>`.

With Python:

```bash
.venv/bin/python ./scripts/report.py runs/<Org>_<date>
```

It stops (exit 1, no page written) if either final profile is missing: accept the profiles first.
