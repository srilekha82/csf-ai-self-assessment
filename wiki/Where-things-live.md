# Where things live

Covers: the repository layout, `.gitignore`

A map of the repository. Each file explains itself (a script's header, a data file's `description`, a command's first
lines); this page says where to look.

## Folders
| Folder | What |
|---|---|
| `scripts/` | The Python scripts: deterministic work only (parse, pick, check, write). Each opens with what it does, Called by, Input, Output, Usage |
| `.claude/commands/` | The commands you run in Claude Code; each lists its steps. `/how-to` lists them all |
| `prompts/` | How each agent judges or writes (bank building only; a client run uses none) |
| `data/` | The prepared content and rules, in `common/`, `csf/` and `ai/` (below). Not written by a client run |
| `templates/` | The questionnaire layout, the SoA template, the two empty profile spreadsheets (Stage 2) and the report page layouts (`report/`, Stage 3) |
| `tests/` | Unit tests (`test_*.py`) and data checks (`check_*.py`); fixtures in `tests/fixtures/` |
| `wiki/` | This wiki's source, published on merge |
| `runs/` | One folder per client run. Created by the intake; client data, never committed |
| `.github/workflows/` | CI (tests and data checks) and wiki publishing |
| `.devcontainer/` | The Codespaces setup |

## Data files
**Shared** (`data/`, `data/common/`)

| File | What |
|---|---|
| `metadata.json` | Sources, last refresh, and the banks' age limits |
| `common/intake_options.json` | Intake menus, sectors, certifications, question types |
| `common/questionnaire_text.json` | All client text in the workbook, and its layout (sheet names, header row, the columns scripts read) |
| `common/suggested_teams.json` | The Suggested team column: teams per CSF and AI RMF category |
| `common/sheet_specs.json` | Columns and allowed values of every review sheet |
| `common/scoring_rules.json` | Scoring: what each level needs, lowering, priority, targets, the profile columns and wording ([Scoring](Scoring.md)) |
| `common/roadmap_rules.json` | Reports: phases, top gaps, dependency rules (sources, max listed), heatmap bands, the columns read, the page wording ([Reports](Reports.md)) |
| `common/dependencies.json` | The accepted dependency tree the roadmap reads ([Roadmap dependencies](Roadmap-dependencies.md)) |
| `common/authoring/dependencies.xlsx`, `dependencies_draft.json` | The drafted tree, only while a review is open (removed on accept) |
| `common/dependency_build/` | `judgement_log/` (each draft as handed in, each accept; write-once) and `audit.jsonl`; `work/` (the drafter's input, built from the core JSON) is temporary |
| `common/run_steps.json` | `run.py`: the client steps in order, the files each makes and reads, and its wording ([Running a client](Running-a-client.md#with-runpy)) |
| `common/report_style.json` | Colours, fills and fonts of the profiles and the report pages |
| `common/prefill_rules.json` | Stage 2 prefill: the SoA template's columns and how other SoAs (Excel, CSV, Word) are read; what lands on a CSF row, the nudges from the client's answers and the shading; the prefill questions |

**CSF** (`data/csf/`)

| File | What |
|---|---|
| `source/csf2.xlsx` | NIST's CSF 2.0 download |
| `csf2_core.json` | The 106 subcategories and NIST's implementation examples (parsed) |
| `crosswalks/` | NIST's mappings to ISO 27001, PCI DSS and CIS Controls v8.1 (parsed) |
| `scope_rules.json` | Question type per state, sector bumps, the fallback question, the ISO 27001 controls an SoA may list |
| `bank_rules.json` | How CSET questions are picked into the sector banks |
| `category_impacts.json` | Default impact per CSF category |
| `banks/` | `question_bank_<sector>.json`, six |
| `bank_build/` | `cset_candidates.json` (built) |

**AI** (`data/ai/`)

| File | What |
|---|---|
| `source/` | The AI RMF Playbook (committed); the CIS guides (local only) |
| `parse_config.json` | What the source parser expects |
| `ai_rmf_core.json` | The 4 functions and 72 subcategories with the Playbook's suggested actions (parsed) |
| `cis_ai_safeguard_ids.json` | CIS AI safeguards, ids only (committed); `cis_ai_safeguards.json` with text stays local |
| `authoring/ai_areas.xlsx` → `ai_areas.json` | The AI areas, decided in the spreadsheet |
| `area_client_labels.json` | What the client sees for each area |
| `mapping_rules.json` | Rules for the mapping |
| `mapping.json` | The mapping (review copy `authoring/mapping.xlsx`) |
| `question_rules.json` | Rules for the AI banks and the AI systems sheet |
| `scope_rules.json` | Which areas and roles a client gets |
| `questionnaire_rows.json` | How the AI RMF and External AI sheets lay out the bank questions |
| `evidence_prompts.json` | The generic evidence line |
| `severity_rules.json` | AI RMF priority from the AI systems sheet (scoring) |
| `banks/` | The foundation, areas and External AI banks (review copies in `authoring/`) |
| `bank_build/` | Acceptances (`mapping_accepted.json`, `pilot_accepted.json`) and `judgement_log/`; `work/` is temporary |

## A run folder
`runs/<Org>_<date>/`: the intake files, the scope and draft files, the rows, copies of the banks used, the workbook
and `audit.jsonl`; after the prefill `prefill_note.md` and `prefill_cells.json`; after checking
`filled_questionnaire_<Org>.xlsx`; after scoring the profile drafts and `score_note.md`, then the accepted
`csf_profile_<Org>_self_rated.xlsx` and `ai_rmf_profile_<Org>_self_rated.xlsx`; after the reports `report/` (the hub,
both reports and copies of the profiles). File by file: [Making a questionnaire](Making-a-questionnaire.md#what-lands-in-the-run-folder).

## Templates and tests
- `templates/questionnaire_template.xlsx`: the workbook layout each run copies and fills; edit its look in Excel.
- `templates/soa_template.xlsx`: the SoA layout a client can fill, one row per Annex A control ([CSF track](CSF-track.md#the-soa)).
- `templates/csf_org_profile_template.xlsx`, `ai_rmf_profile_template.xlsx`: NIST's profile templates, emptied, filled
  by scoring.
- `templates/report/`: the report pages' HTML layouts, style and script.
- `tests/fixtures/`: inputs for the unit tests, including a frozen copy of the AI rules (`fixtures/ai/`), a sample
  SoA, and a sample run (`fixtures/sample_run/`: its run folder, the frozen scoring and report rules, and the expected
  profiles).
