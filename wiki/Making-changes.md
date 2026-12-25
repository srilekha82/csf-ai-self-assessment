# Making changes

Covers: `DESIGN_RULES.md`, `tests/`, `.github/workflows/unit-tests.yml`, `.github/workflows/wiki.yml`,
`.claude/settings.json`, `ruff.toml`, `.claude/commands/docs-check.md`, `data/metadata.json`, `.github/copilot-instructions.md`,
`.github/instructions/`, `docs/`

For anyone changing a rule, a wording, a script or the design. Read
[`DESIGN_RULES.md`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/DESIGN_RULES.md) first. Rules and
wording live in data files, not code; each file's own `description` says what it decides.

## To change X, edit Y, then run Z
| To change | Edit | Then |
|---|---|---|
| Which CSET question sets go to which sector; which questions are left out | `data/csf/bank_rules.json` | `/build-csf-bank`, then the data checks |
| CSF question type per state, the fallback question, the ISO 27001 controls an SoA may list | `data/csf/scope_rules.json` | Nothing: the next client run uses it |
| How a gap in a CSF or AI RMF category leads to harm (impacts, directness, harm, reach, the simple line); a subcategory exception | `data/csf/category_profiles.json`, `data/ai/category_profiles.json`, through `/harness category_profiles` ([Harnesses](Harnesses.md)) | Rescore open runs (`/score`); the data checks (every category has a profile, every exception a reason) |
| An answer that raises or explains a protection's priority (exposure rules) | `data/common/exposure_rules.json`, through `/harness exposure_rules` ([Harnesses](Harnesses.md)) | Rescore open runs; the data checks |
| The suggested team per CSF or AI RMF category, or the teams list | `data/common/suggested_teams.json` | Nothing (data check: every category has known teams) |
| How the AI RMF and External AI sheets show the bank questions (core question per role, bullets, themes, joined rows, short threat names) | `data/ai/questionnaire_rows.json`; AI RMF rows through `/harness questionnaire_rows` ([Harnesses](Harnesses.md)) | The data checks: they fail until every bank question is a bullet's source or in `not_bullets` |
| The client text: column header notes, Read me, instructions | `data/common/questionnaire_text.json` | Update `templates/questionnaire_template.xlsx` to match (data check) |
| Every sheet's shape: sheet and column names, drop-down values, the row kinds (which priorities are grouped, the minimum group size) and the limit of 100 required items | `data/common/questionnaire_layout.json` | Update the template to match (data check); `tests/check_picks.py` pins the kinds and the limit per typical client: review the change |
| The usual documents: catalogue entries, their ISO 27001 controls and AI RMF outcomes | `data/common/document_catalogue.json` | The data checks (ids and mappings valid) |
| The answer check's problem texts (`follow_up.md`) | `data/common/answer_check.json` | Nothing |
| The workbook's look: sheets, headers, colours, widths | `templates/questionnaire_template.xlsx`, in Excel | The data checks |
| Intake menus, sectors, certifications | `data/common/intake_options.json` | A new sector also needs a bank (`/build-csf-bank`); a new certification its crosswalk (`parse_csf_source.py`) |
| How old a bank may be, and whether an older one stops a run or warns; the version number and releases address | `data/metadata.json` (`question_banks`, `release`) | Nothing |
| The AI areas (scope, AI threat, impact) | `data/ai/authoring/ai_areas.xlsx`, then `sheet_io.py import ai_areas` | `/ai-mapping <area>` (you review and accept), then `/build-ai-bank`. Keep `area_client_labels.json` and the template's AI systems sheet in step (data check) |
| The label or short name a client sees for an AI area; where a topic is covered elsewhere | `data/ai/area_client_labels.json` | Update the template's AI usage sheet to match (data check) |
| Required checks per area, foundation subcategories, drafter input | `data/ai/mapping_rules.json` | `record_bank.py ai-revalidate`; re-draft only the areas it names |
| Question roles, producer details, impacts, the criticality frame (`definitions`); questions per row or subcategory, text limits (`limits`) | `data/ai/question_rules.json` | `record_bank.py ai-check` lists stored questions that break the new rules; redraft those (`/harness ai_rmf_questions <ids>`). Rewording a definition changes what the agents are told: run the eval set first (`/harness-eval ai_rmf_questions`) |
| The AI usage sheet: its columns and drop-downs (`questionnaire_layout.json` `ai_usage`), its text and example row (`questionnaire_text.json` `ai_usage`), what each answer reaches and the starter rows (`data/ai/ai_usage_rules.json`) | those three files | Update the template's AI usage sheet to match (data check); keep `scoring_rules.json` `ai_usage_limits` and `exposure_rules.json` in step |
| Which CSF subcategories External AI covers | `data/ai/external_ai_subcategories.json` | Add the new one's threat and impact in `questions_external.xlsx`, then `/build-ai-bank` |
| Which roles a client is asked as; which AI areas the intake answers give | `data/ai/scope_rules.json` | Nothing (data check: every AI area reachable) |
| AI RMF priority from the AI usage sheet: the level each answer gives | `data/common/scoring_rules.json` (`ai_usage_limits`) | Rescore open runs (`/score`); the scoring tests read a frozen copy |
| Scoring: the worst case per intake answer, directness steps, reach caps, governance, targets, lowering | `data/common/scoring_rules.json` | Rescore open runs (`/score`); the scoring tests read a frozen copy ([Scoring](Scoring.md)) |
| The words written into the profiles: columns, cells, the words for intake answers, reason lines | `data/common/profile_sheets.json` | Rescore open runs |
| Reports: phases and the first phase per priority, dependency rules | `data/common/roadmap_rules.json` | Rerun `/report`; the report tests read a frozen copy ([Reports](Reports.md)) |
| Reports: phase labels, top gaps, the dominance warning, list lengths, detail columns, page wording | `data/common/report_pages.json` | Rerun `/report` |
| Colours, fills, fonts and heatmap shades of the profiles and reports | `data/common/report_style.json` | Rescore or rerun `/report` |
| The AI RMF Playbook's file name; its expected subcategory count | `scripts/config.py` (`AI_PLAYBOOK`); its `record_count` in `data/metadata.json` | `parse_ai_rmf_sources.py --force` |
| Review sheet columns, allowed values and words | `data/common/sheet_specs.json` | `sheet_io.py export <sheet>` again |
| What a good AI RMF question is, and how it is judged | `prompts/question_writing_rules.md` (shared by the question and row harnesses), `prompts/ai_rmf_questions_rules.md` (both agents), `ai_rmf_questions_evaluator.md`; wording the script refuses or hints at: `data/harnesses/ai_rmf_questions.json`, `common.json` (`question_words`) | `/harness-eval ai_rmf_questions` before trusting it; `record_bank.py ai-check` lists stored questions the words now refuse |
| What a good External AI question is, and how it is judged | `prompts/question_writing_rules.md` (shared), `prompts/external_ai_questions_rules.md` (both agents), `external_ai_questions_evaluator.md`; wording the script refuses: `data/harnesses/common.json` (`question_words`), `external_ai_questions.json` | `/harness-eval external_ai_questions` before trusting it; `record_bank.py ai-check` lists stored questions the words now refuse |
| What a link of the dependency tree is, and how it is judged | `prompts/dependency_tree_rules.md` (both agents), `dependency_tree_evaluator.md`; what the script refuses: `dependencies.py` | The data checks; `/harness dependency_tree --missing` redrafts what the script now refuses |
| A source (Playbook, NIST CSF file) | Replace the file (`data/ai/source/`, `data/csf/source/csf2.xlsx`; links in `data/metadata.json`) | The freshness check sees it; rebuild with the build commands |
| What the prefill puts on a CSF row: the SoA line wording, which status shares one line, the shading; the prefill note's words | `data/common/prefill_rules.json` (`csf`, `shading`, `prefill_note`); see [Changing the prefill](#changing-the-prefill) | The data checks |
| How an SoA is read: the template's columns, the column names and words other SoAs are read by; what the SoA read note and its messages say | `data/common/prefill_rules.json` (`soa`, `soa_texts`) | Update `templates/soa_template.xlsx` to match (data check) |
| A script, command or the design | The file, after reading `DESIGN_RULES.md` | The unit tests; update the wiki page that covers it (below) |

## Changing the prefill
The prefill fills CSF rows from the client's ISO 27001 SoA only ([Prefilling the questionnaire](Prefilling.md)). Its
rules are in `data/common/prefill_rules.json`, so a maintainer can fit them to their own clients without touching code.

- **The wording** of a row's lines is `csf`: one line per control (`line`, `line_no_how`, the unclear and not
  applicable texts), and `collapse_status` with `collapsed_line` for the status whose controls share one line
  (Implemented).
- **The data checks** (`tests/check_data.py`, `PrefillRules`) fail if a rule would write a column other than How you
  do it, Who does it and Evidence, or if `collapse_status` is not an SoA status. Run them after every change.
- **A new kind of document** needs code: a reader beside `read_soa.py`; read `DESIGN_RULES.md` first.

## The website
`docs/` is served as it is by GitHub Pages (Settings, Pages, Deploy from a branch: `main`, `/docs`); nothing is built.

- **The words** are in `docs/*.html`, the look in `docs/style.css`. The home page is only a summary and links: put
  detail on the page it belongs to, and keep each short. The menu is repeated in every page. When a stage, a command, a level or the plan in
  `TODO.md` changes, check the page still says what holds now.
- **The example** in `docs/example/` is the `report/` folder of a run for Made-Up Health, an invented organisation. Only
  ever put an invented organisation there, never a client. To redo it, run the tool with that name, copy the `report/`
  folder in, and copy the heatmap out of the CSF report into `docs/assets/heatmap.svg`, without its text.

## Tests and data checks
```bash
.venv/bin/python -m unittest discover -s tests                   # unit tests: every change, must pass
.venv/bin/python -m unittest discover -s tests -p "check_*.py"   # data checks: after a rebuild or a data edit
```
- **Unit tests** (`tests/test_*.py`) use their own inputs and redirect every store to a temp folder, so they never
  change `data/`. Every test reads frozen copies of the rule and decision files
  (`tests/fixtures/rules/`, laid out like `data/`: the questionnaire, intake, prefill, scoring, priority, report,
  roadmap and dependency rules, the CSF bank and scope rules, and the AI rules, areas and mapping), so changing the
  real data does not break them: a change of structure either refreshes the copy on purpose or fails the tests. A test
  module imports `tests/frozen_rules.py` first: it sets `CSF_AI_FROZEN_RULES`, which `config.py` reads for every file
  it marks with `_rules()`, here and in the scripts the tests start. A new shared rule file gets `_rules()` and its
  copy (`tests/test_frozen_rules.py` checks every marked file has one).
- **Data checks** (`tests/check_*.py`) check the committed data: `check_picks.py` picks five typical clients from the
  committed banks (nothing missing, right roles and areas, no building words for a client who only uses AI, the rows
  per client pinned); `check_data.py` checks that the data files, the layout and the template agree.
- **Lint** (`ruff.toml`: ruff's default rules, Python 3.10 and later): `.venv/bin/pip install ruff`, then
  `.venv/bin/ruff check scripts tests`.
- CI (`.github/workflows/unit-tests.yml`) runs all three on every pull request and push to main.

## Reviews against the design rules
- Every PR runs the unit tests and data checks (`.github/workflows/unit-tests.yml`). To make them a merge gate, require
  the `unit-tests`, `data-checks` and `lint` checks in the repo's branch protection (Settings → Branches).
- GitHub Copilot reviews a PR against a short checklist of `DESIGN_RULES.md`: `.github/copilot-instructions.md` for the
  whole repo, `.github/instructions/*.instructions.md` per folder. Turn on automatic review in Settings → Rules →
  Rulesets ("Automatically request Copilot code review"). Its comments never block a merge.
- A changed design rule changes the checklist in the same PR (`DESIGN_RULES.md` rule 13).
- Claude also reads `CLAUDE.md`: a new agent step records through `audit.record_agent_output`, a new script audits.

## Keeping the wiki in step
- `wiki/` in the repo is the source of the GitHub wiki. `.github/workflows/wiki.yml` publishes it on every merge to
  main that changes it (or on demand from the Actions tab). Edits made in the wiki itself are overwritten.
- Each page names the files it describes on its **Covers:** line. A change to a covered file updates the page in the
  same PR; a new script, command, prompt or policy file is added to a page's Covers line (`DESIGN_RULES.md` rule 11).
- **The reminder:** a hook in `.claude/settings.json` runs after Claude edits a file. For a covered file it asks Claude
  to check with you, before finishing, whether the page needs updating; you decide. It is silent for run folders and
  built content (banks, mapping, `bank_build/`).
- **`/docs-check`** reports, on request, which pages may have drifted (their files changed after them), what drifted
  and a suggested fix. It also catches hand edits. It changes nothing.
- Links between pages are written `Page.md`, so they work while browsing the repo; publishing turns them into wiki
  links.
