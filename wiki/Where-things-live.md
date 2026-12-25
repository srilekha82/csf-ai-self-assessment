# Where things live

Covers: the repository layout, `.gitignore`

A map of the repository. Each file explains itself (a script's header, a data file's `description`, a command's first
lines); this page says where to look.

## Folders
| Folder | What |
|---|---|
| `scripts/` | The Python scripts: deterministic work only (parse, pick, check, write). Each opens with what it does, Called by, Input, Output, Usage |
| `.claude/commands/` | The commands you run in Claude Code; each lists its steps. `/how-to` lists them all |
| `prompts/` | How each agent judges or writes (bank building only; a client run uses none; the local model's questions are in `common/reading_rules.json`) |
| `data/` | The prepared content and rules, in `common/`, `csf/` and `ai/` (below). Not written by a client run |
| `templates/` | The questionnaire layout, the SoA template, the two empty profile spreadsheets (Stage 2) and the report page layouts (`report/`, Stage 3) |
| `tests/` | Unit tests (`test_*.py`) and data checks (`check_*.py`); fixtures in `tests/fixtures/` |
| `wiki/` | This wiki's source, published on merge |
| `docs/` | The website (GitHub Pages), for lay readers: a home page and four short pages, and in `docs/example/` the reports of a made-up organisation ([Making changes](Making-changes.md#the-website)) |
| `local_model/`, `dist/` | The local model with llama.cpp, and built packages; never committed |
| `runs/` | One folder per client run. Created by the intake; client data, never committed |
| `.github/workflows/` | CI (tests and data checks), the package on Windows, Mac and Linux, and wiki publishing |
| `.devcontainer/` | The Codespaces setup |

## Data files
**Shared** (`data/`, `data/common/`)

| File | What |
|---|---|
| `metadata.json` | Sources, last refresh, the banks' age limits and what happens past them, the version and where newer ones are |
| `common/intake_options.json` | Intake menus, sectors, certifications, question types |
| `common/questionnaire_layout.json` | Every sheet's shape: sheet and column names, drop-down values, row kinds, the limit of 100 required items |
| `common/questionnaire_text.json` | All client text in the workbook: instructions, header notes, the Read me |
| `common/document_catalogue.json` | The usual documents (D01…, R01…), their ISO 27001 controls and AI RMF outcomes |
| `common/answer_check.json` | The answer check's problem texts |
| `common/reading_rules.json` | What the local model is asked: the attributes to find in an SoA, the checks on typed answers, and who applies each check ([The local model](Local-model.md)) |
| `common/local_model.json` | Which local model runs and with what settings; no model file named: none is used |
| `package.json` | What the package holds ([The package](Package.md)) |
| `common/suggested_teams.json` | The Suggested team column: teams per CSF and AI RMF category |
| `common/sheet_specs.json` | Columns and allowed values of every review sheet |
| `common/scoring_rules.json` | Scoring rules: the worst case per intake answer, directness steps, reach caps, governance, AI usage limits, targets, lowering ([Scoring](Scoring.md)) |
| `common/exposure_rules.json` | Answers that raise a protection's priority or explain it |
| `common/profile_sheets.json` | The words written into the profiles: columns, cells, words for intake answers, reason lines |
| `common/roadmap_rules.json` | Roadmap rules: phases and the first phase per priority, dependency rules (sources) ([Reports](Reports.md)) |
| `common/report_pages.json` | Report pages: phase labels, top gaps, dominance, list lengths, detail columns, the page wording |
| `common/dependencies.json` | The dependency tree the roadmap reads ([Roadmap dependencies](Roadmap-dependencies.md)) |
| `common/dependency_build/`, `common/authoring/review_dependency_tree.xlsx` | The dependency tree's harness: `judgement_log/` (the latest records), `review/` (drafts waiting for you), `work/` (temporary); and its review sheet ([Roadmap dependencies](Roadmap-dependencies.md)) |
| `common/scoring_build/`, `common/authoring/review_category_profiles.xlsx`, `review_exposure_rules.xlsx` | The category profiles and exposure rules harnesses: `judgement_log/` (the latest records), `review/` (drafts waiting for you), `work/` (temporary); and their review sheets ([Harnesses](Harnesses.md)) |
| `common/run_steps.json` | `run.py`: the client steps in order, the files each makes and reads, and its wording ([Running a client](Running-a-client.md#with-runpy)) |
| `common/report_style.json` | Colours, fills and fonts of the profiles and the report pages |
| `harnesses/` | The agent harnesses: `common.json` (what all share: verdicts, decisions, the review sheet, wordings) and one file per harness (its module, prompts, checks, batch size, folders, eval set and gate) ([Harnesses](Harnesses.md)) |
| `evals/<harness>/` | Each harness's eval set (`cases.json`) and its latest eval result (`results/`); generic content only ([Harnesses](Harnesses.md#eval-sets)) |
| `common/prefill_rules.json` | Stage 2 prefill: the SoA template's columns and how other SoAs (Excel, CSV, Word) are read; what lands on a CSF row from the SoA, and the shading |

**CSF** (`data/csf/`)

| File | What |
|---|---|
| `source/csf2.xlsx` | NIST's CSF 2.0 download |
| `csf2_core.json` | The 106 subcategories and NIST's implementation examples (parsed) |
| `crosswalks/` | NIST's mappings to ISO 27001 and PCI DSS (parsed) |
| `scope_rules.json` | Question type per state, the fallback question, the ISO 27001 controls an SoA may list |
| `bank_rules.json` | How CSET questions are picked into the sector banks |
| `category_profiles.json` | How a gap in each CSF category leads to harm, and subcategory exceptions (scoring) |
| `banks/` | `question_bank_<sector>.json`, six |
| `bank_build/` | `cset_candidates.json` (built) |

**AI** (`data/ai/`)

| File | What |
|---|---|
| `source/` | The AI RMF Playbook and the AI RMF 1.0 (committed) |
| `ai_rmf_core.json` | The 4 functions, their 19 categories (from AI 100-1) and 72 subcategories with the Playbook's suggested actions (parsed) |
| `authoring/ai_areas.xlsx` → `ai_areas.json` | The AI areas, decided in the spreadsheet |
| `area_client_labels.json` | What the client sees for each area |
| `mapping_rules.json` | Rules for the mapping |
| `mapping.json` | The mapping (review copy `authoring/mapping.xlsx`) |
| `question_rules.json` | Rules for the AI banks: definitions for the agents, limits |
| `ai_usage_rules.json` | The AI usage sheet's rules: the outcome it answers (GOVERN 1.6), what each answer reaches, the starter rows |
| `category_profiles.json` | How a gap in each AI RMF category leads to harm, and subcategory exceptions (scoring) |
| `external_ai_subcategories.json` | The CSF subcategories External AI covers |
| `scope_rules.json` | Which areas and roles a client gets |
| `questionnaire_rows.json` | How the AI RMF and External AI sheets lay out the bank questions (AI RMF rows: the [rows harness](Harnesses.md#the-questionnaire-rows-harness)) |
| `banks/` | The foundation, areas and External AI banks (review copies in `authoring/`) |
| `bank_build/` | Acceptances (`mapping_accepted.json`), `judgement_log/` and `review/` (harness drafts waiting for a person); `work/` is temporary |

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
- `templates/package/`: the package's start files, guide and notices.
- `templates/report/`: the report pages' HTML layouts, style and script.
- `tests/fixtures/`: inputs for the unit tests, including frozen copies of the rule and decision files (`fixtures/rules/`,
  laid out like `data/`; `tests/frozen_rules.py`), the questionnaire template the AI tests write into (`fixtures/ai/`), a sample SoA, three AI RMF rows for the harness tests (`fixtures/harness/`), and a sample run (`fixtures/sample_run/`: its run folder and the expected
  profiles, profile data, score note and `priority_scored.json`).
