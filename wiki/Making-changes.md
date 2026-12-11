# Making changes

Covers: `DESIGN_RULES.md`, `tests/`, `.github/workflows/unit-tests.yml`, `.github/workflows/wiki.yml`,
`.claude/settings.json`, `.claude/commands/docs-check.md`, `data/metadata.json`, `.github/copilot-instructions.md`,
`.github/instructions/`

For anyone changing a rule, a wording, a script or the design. Read
[`DESIGN_RULES.md`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/DESIGN_RULES.md) first. Rules and
wording live in data files, not code; each file's own `description` says what it decides.

## To change X, edit Y, then run Z
| To change | Edit | Then |
|---|---|---|
| Which CSET question sets go to which sector; which questions are left out | `data/csf/bank_rules.json` | `/build-csf-bank`, then the data checks |
| CSF question type per state, the fallback question, sector bumps, the ISO 27001 controls an SoA may list | `data/csf/scope_rules.json` | Nothing: the next client run uses it |
| The default impact of a CSF category | `data/csf/category_impacts.json` | Nothing |
| The suggested team per CSF or AI RMF category, or the teams list | `data/common/suggested_teams.json` | Nothing (data check: every category has known teams) |
| How the AI RMF and External AI sheets show the bank questions (core question per role, bullets, themes, joined rows, short threat names) | `data/ai/questionnaire_rows.json` | The data checks: they fail until every bank question is a bullet's source or in `not_bullets` |
| The client text: column header notes, Read me, drop-down lists, instructions | `data/common/questionnaire_text.json` | Update `templates/questionnaire_template.xlsx` to match (data check) |
| The workbook's look: sheets, headers, colours, widths | `templates/questionnaire_template.xlsx`, in Excel | The data checks |
| Intake menus, sectors, certifications | `data/common/intake_options.json` | A new sector also needs its `sector_bumps` entry and a bank (`/build-csf-bank`); a new certification its crosswalk (`parse_csf_source.py`) |
| How old a bank may be | `data/metadata.json` (`question_banks`) | Nothing |
| The AI areas (scope, AI threat, impact) | `data/ai/authoring/ai_areas.xlsx`, then `sheet_io.py import ai_areas` | `/ai-mapping <area>` (you review and accept), then `/build-ai-bank`. Keep `area_client_labels.json` and the template's AI systems sheet in step (data check) |
| The label or short name a client sees for an AI area; where a topic is covered elsewhere | `data/ai/area_client_labels.json` | Update the template's AI systems sheet to match (data check) |
| Required checks per area, foundation subcategories, drafter input | `data/ai/mapping_rules.json` | `record_bank.py ai-revalidate`; re-draft only the areas it names |
| Question roles, producer details, impacts, text limits, the AI systems sheet, External AI rules | `data/ai/question_rules.json` | `record_bank.py ai-check` lists stored questions that break the new rules; regenerate those (`/build-ai-bank`) |
| Which roles a client is asked as; which AI areas the intake answers give | `data/ai/scope_rules.json` | Nothing (data check: every AI area reachable) |
| The generic AI evidence line | `data/ai/evidence_prompts.json` | Nothing |
| AI RMF priority from the AI systems sheet: band levels, blank, sector floor | `data/ai/severity_rules.json` | Rescore open runs (`/score`); the scoring tests read a frozen copy |
| Scoring: lowering, impact priority, key impact, targets, profile wording | `data/common/scoring_rules.json` | Rescore open runs (`/score`); the scoring tests read a frozen copy ([Scoring](Scoring.md)) |
| Reports: phases, top gaps, dependencies, heatmap bands, page wording | `data/common/roadmap_rules.json` | Rerun `/report`; the report tests read a frozen copy ([Reports](Reports.md)) |
| Colours, fills and fonts of the profiles and reports | `data/common/report_style.json` | Rescore or rerun `/report` |
| The AI RMF Playbook's file name; its expected subcategory count | `scripts/config.py` (`AI_PLAYBOOK`); its `record_count` in `data/metadata.json` | `parse_ai_rmf_sources.py --force` |
| Review sheet columns, allowed values and words | `data/common/sheet_specs.json` | `sheet_io.py export <sheet>` again |
| How the question generator or evaluator judges | `prompts/ai_rmf_question_generator.md`, `ai_rmf_question_evaluator.md` | A new pilot before the next question build (the acceptance goes stale) |
| How any other agent judges (mapping, evidence, External AI) | its file in `prompts/` | Nothing: the next draft uses it |
| A source (Playbook, NIST CSF file) | Replace the file (`data/ai/source/`, `data/csf/source/csf2.xlsx`; links in `data/metadata.json`) | The freshness check sees it; rebuild with the build commands |
| What the prefill puts on which row: a nudge's rows or wording, a new nudge, the SoA line wording, the shading | `data/common/prefill_rules.json` (`nudges`, `csf`, `shading`); see [Changing the prefill](#changing-the-prefill) | The data checks |
| How an SoA is read: the template's columns, the column names and words other SoAs are read by | `data/common/prefill_rules.json` (`soa`) | Update `templates/soa_template.xlsx` to match (data check) |
| A script, command or the design | The file, after reading `DESIGN_RULES.md` | The unit tests; update the wiki page that covers it (below) |

## Changing the prefill
The prefill is best effort ([Prefilling the questionnaire](Prefilling.md)): it fills a cell from a document the client
shares (today the ISO 27001 SoA), else from a nudge on its answers. Both are rules in `data/common/prefill_rules.json`,
so a maintainer can fit them to their own clients without touching code.

- **A nudge** is one entry in `nudges`: `source` and `key` name the answer (`csf_intake` or `questions`, and the
  question's key), `rows` lists the rows per sheet (`csf`, `ai`, `external`; a subcategory id, a row counts when one
  of its subcategories is listed), `text` gives one How you do it line per answer value, `who` (where wanted) a Who
  does it value per answer value, and `when` (where wanted) limits it to an AI in use value of the AI intake.
  Change a row or a wording there; add an entry for a new nudge.
- **The data checks** (`tests/check_data.py`, `PrefillRules`) fail if a row is not a real CSF 2.0 or AI RMF outcome,
  if an answer value has no text or a text no answer value, if `when` names anything else, or if a rule would write a
  column other than How you do it, Who does it and Evidence. Run them after every change.
- **An answer that is not asked yet**, or a new kind of document, needs code: the question in the intake or AI
  inputs, or a reader beside `read_soa.py`; read `DESIGN_RULES.md` first.

## Tests and data checks
```bash
.venv/bin/python -m unittest discover -s tests                   # unit tests: every change, must pass
.venv/bin/python -m unittest discover -s tests -p "check_*.py"   # data checks: after a rebuild or a data edit
```
- **Unit tests** (`tests/test_*.py`) use their own inputs and redirect every store to a temp folder, so they never
  change `data/`. The AI tests read a frozen copy of the AI rules, areas and mapping (`tests/fixtures/ai/`), so
  changing the real data does not break them.
- **Data checks** (`tests/check_*.py`) check the committed data: `check_picks.py` picks five typical clients from the
  committed banks (nothing missing, right roles and areas, no building words for a client who only uses AI, the rows
  per client pinned); `check_data.py` checks that the data files, the layout and the template agree.
- CI (`.github/workflows/unit-tests.yml`) runs both on every pull request and push to main.

## Reviews against the design rules
- Every PR runs the unit tests and data checks (`.github/workflows/unit-tests.yml`). To make them a merge gate, require
  the `unit-tests` and `data-checks` checks in the repo's branch protection (Settings → Branches).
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
