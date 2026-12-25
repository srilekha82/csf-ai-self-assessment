"""
Where every file lives and the lists every script shares. Scripts import both from here, so no path or list is
typed twice.

Why:       a path or a shared list (sectors, certifications, bank names) typed in several scripts drifts apart. Here
           each is defined once, and the lists come from the data files, so changing one is a data edit.
Called by: every script (imported, never run)
Input:     data/common/intake_options.json, data/csf/scope_rules.json, data/ai/scope_rules.json,
           data/ai/question_rules.json (the shared lists)
Output:    -

Paths: the repository's folders and files (first part). Shared lists: sectors, certifications, intake
menus, question types, the order of the framework functions, the AI bank names (second part), read once from the data
files; to change one, edit the JSON. Also run_file (a run's own files, named with the organisation:
csf_intake_<org>.json, ai_intake_<org>.json, questionnaire_<org>.xlsx, the profiles and report pages) and
load_csf_intake. With CSF_AI_FROZEN_RULES set (only the unit tests set it: tests/frozen_rules.py), the rule files
marked _rules() are read from that folder instead of data/.
"""

import json
import os
import re
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA = REPO_ROOT / "data"
QUESTIONNAIRE_TEMPLATE = REPO_ROOT / "templates" / "questionnaire_template.xlsx"   # the questionnaire layout
SOA_TEMPLATE = REPO_ROOT / "templates" / "soa_template.xlsx"   # the SoA layout a client can fill (read_soa.py reads it)
AUDIT_FILE = "audit.jsonl"                 # every folder's audit log (audit.log_in)
RUNS = REPO_ROOT / "runs"                  # one folder per engagement: <Org>_<date>/ (client data)
DATA_AUDIT = DATA / AUDIT_FILE          # reference data refresh and freshness checks (see audit.py)

# The unit tests run on frozen copies of the rule files marked _rules() below: tests/frozen_rules.py names their folder
# (laid out like data/) in this variable before anything imports config, and the scripts the tests start inherit it.
FROZEN_RULES = os.environ.get("CSF_AI_FROZEN_RULES") or None


def _rules(path: Path) -> Path:
    """A rule file the unit tests freeze: its frozen copy while FROZEN_RULES is set, else the file itself."""
    return Path(FROZEN_RULES) / path.relative_to(DATA) if FROZEN_RULES else path


METADATA = _rules(DATA / "metadata.json")   # sources, the banks' age limits, the version and where newer ones are

# Shared by both tracks
COMMON = DATA / "common"
INTAKE_OPTIONS = _rules(COMMON / "intake_options.json")   # intake menus, sectors, certs, question types (shared lists below)
QUESTIONNAIRE_TEXT = _rules(COMMON / "questionnaire_text.json")   # client-facing text of the questionnaire (instructions, notes)
QUESTIONNAIRE_LAYOUT_FILE = _rules(COMMON / "questionnaire_layout.json")   # every sheet's names, columns, drop-downs, row kinds
ANSWER_CHECK = _rules(COMMON / "answer_check.json")   # the follow_up.md texts (check_answers.py)
DOCUMENT_CATALOGUE = _rules(COMMON / "document_catalogue.json")   # the usual documents and records (Documents sheet, Evidence)
SUGGESTED_TEAMS = _rules(COMMON / "suggested_teams.json")   # the Suggested team column: teams per CSF and AI RMF category
RUN_STEPS = _rules(COMMON / "run_steps.json")        # the steps of a client run, for run.py
PREFILL_RULES = _rules(COMMON / "prefill_rules.json")   # Stage 2 prefill rules: the SoA columns and lookups (read_soa.py), the SoA lines (prefill.py)

READING_RULES = _rules(COMMON / "reading_rules.json")   # what the packaged local model looks for, and who applies each check
LOCAL_MODEL = _rules(COMMON / "local_model.json")   # which local model is set, and how it is started (local_model.py)
PACKAGE = DATA / "package.json"          # what the package for people who only run the tool holds (build_package.py)
PACKAGE_FILES = REPO_ROOT / "templates" / "package"   # its start files and guide
DIST = REPO_ROOT / "dist"                # where build_package.py writes it (gitignored)
# CSF track
CSF = DATA / "csf"
CSF_SOURCE = CSF / "source" / "csf2.xlsx"   # NIST CPRT export; input to parse_csf_source.py (refreshed ~yearly)
CSF_CORE = CSF / "csf2_core.json"
CSF_BANK_RULES = _rules(CSF / "bank_rules.json")   # how CSET questions are flagged and routed when a CSF bank is built
SCOPE_RULES = _rules(CSF / "scope_rules.json")   # state -> question type policy, max questions per type
CSF_CROSSWALKS = CSF / "crosswalks"      # olir_iso27001.json, olir_pcidss.json
CSF_BANKS = CSF / "banks"                # question_bank_<sector>.json (shared, rebuilt when CSET changes)
BANK_BUILD = CSF / "bank_build"          # kept input: cset_candidates.json; logs
CSET_CANDIDATES = "cset_candidates.json"   # in BANK_BUILD (or --cache-dir / --output-dir): extract_cset_candidates.py
CSET_COPY = "~/workstuff/cset"            # where your local CSET copy is, unless --cset-path says otherwise

# AI track
AI = DATA / "ai"
AI_SOURCE = AI / "source"                # the AI RMF Playbook and NIST AI 100-1 (committed)
AI_CORE = AI / "ai_rmf_core.json"        # 72 subcategories + Playbook suggested actions (parse_ai_rmf_sources.py)
AI_SCOPE_RULES = _rules(AI / "scope_rules.json")        # engagement-time policy for the AI RMF questionnaire
AI_BANKS = AI / "banks"                  # question_bank_ai_rmf_<foundation|areas>.json
AI_BUILD = AI / "bank_build"             # kept: mapping_accepted.json; logs
AI_WORK = AI_BUILD / "work"              # temporary build files (gitignored; cleared after a build)
AI_AUTHORING = AI / "authoring"          # spreadsheets a person writes or reviews (committed; not source/)
AI_AREAS_XLSX = _rules(AI_AUTHORING / "ai_areas.xlsx")   # AI areas (usage and ecosystem components): the decision, by a person
AI_AREAS = _rules(AI / "ai_areas.json")          # generated from ai_areas.xlsx by sheet_io.py import; scripts read this
AI_AREA_LABELS = _rules(AI / "area_client_labels.json")   # area id -> the plain label the client sees
AI_MAPPING_RULES = _rules(AI / "mapping_rules.json")   # required checks per AI area, foundation functions
AI_MAPPING = _rules(AI / "mapping.json")         # AI area x AI RMF function -> subcategory, why (the ai_rmf_mapping harness)
AI_MAPPING_XLSX = _rules(AI_AUTHORING / "mapping.xlsx")   # the mapping for review: one line per area x subcategory (sheet_io.py)
AI_MAPPING_ACCEPTED = _rules(AI / "bank_build" / "mapping_accepted.json")   # written by record_bank.py ai-accept-mapping
AI_QUESTION_RULES = _rules(AI / "question_rules.json")   # question banks: definitions for the agents, limits (step 4)
AI_USAGE_RULES = _rules(AI / "ai_usage_rules.json")   # what the AI usage sheet's answers mean (its shape and text: questionnaire_layout/text)
AI_EXTERNAL_SUBCATEGORIES = _rules(AI / "external_ai_subcategories.json")   # the CSF subcategories External AI covers
AI_BANK_FOUNDATION = AI_BANKS / "question_bank_ai_rmf_foundation.json"   # foundation questions (the ai_rmf_questions harness)
AI_BANK_AREAS = AI_BANKS / "question_bank_ai_rmf_areas.json"             # area questions (the ai_rmf_questions harness)
AI_QUESTIONS_FOUNDATION_XLSX = AI_AUTHORING / "questions_foundation.xlsx"   # the foundation bank for review (sheet_io.py)
AI_QUESTIONS_AREAS_XLSX = AI_AUTHORING / "questions_areas.xlsx"             # the area bank for review (sheet_io.py)
AI_BANK_EXTERNAL = AI_BANKS / "question_bank_external.json"   # External AI: per CSF subcategory, the threat from AI
                                                              # outside and its questions (ai_external.py)
AI_EXTERNAL_XLSX = AI_AUTHORING / "questions_external.xlsx"   # the External AI bank for review (sheet_io.py)
AI_QUESTIONNAIRE_ROWS = _rules(AI / "questionnaire_rows.json")   # how the AI RMF and External AI sheets show the bank questions:
                                                        # one row per subcategory, core question, bullets, themes
SHEET_SPECS = _rules(COMMON / "sheet_specs.json")   # columns and allowed values of every spreadsheet sheet_io.py converts
AI_ROWS_REVIEW_XLSX = AI_AUTHORING / "review_questionnaire_rows.xlsx"   # the rows harness's review sheet (harness.py review)

# Agent harnesses (harness.py): one process for every drafter and evaluator, and their eval sets
HARNESS_COMMON = _rules(DATA / "harnesses" / "common.json")   # what every harness shares: verdicts, decisions, wordings
HARNESSES = HARNESS_COMMON.parent        # one file per harness, <harness>.json: its module, prompts, checks, folders, eval gate
HARNESS_MODELS = _rules(DATA / "harness_models.json")   # the models harness_driver.py calls, its limits and wording
EVALS = DATA / "evals"                   # one eval set per harness: <harness>/cases.json and results/ (generic content only)
HARNESS_WORK = "work"                    # in a harness's build folder: work/<harness>/ (gitignored, cleared after a run)
HARNESS_REVIEW = "review"                # in a harness's build folder: review/<harness>.json, the drafts waiting for a person
HARNESS_LOG = "judgement_log"            # in a harness's build folder: the latest record of each kind

# Scoring and reports (Stage 2: score.py; Stage 3: roadmap.py, report.py)
SCORING_RULES = _rules(COMMON / "scoring_rules.json")   # the numbers: worst case per answer, steps, caps, targets, lowering
CATEGORY_PROFILES = {"csf": _rules(CSF / "category_profiles.json"),      # how a gap in each category leads to harm
                     "ai_rmf": _rules(AI / "category_profiles.json")}
SCORING_BUILD = COMMON / "scoring_build"   # the category profiles and exposure rules harnesses: judgement_log/, review/, work/ (not committed)
PROFILES_REVIEW_XLSX = COMMON / "authoring" / "review_category_profiles.xlsx"   # its review sheet (harness.py review)
EXPOSURE_REVIEW_XLSX = COMMON / "authoring" / "review_exposure_rules.xlsx"   # the exposure rules harness's review sheet
MAPPING_REVIEW_XLSX = AI_AUTHORING / "review_ai_rmf_mapping.xlsx"   # the AI RMF mapping harness's review sheet
EXTERNAL_REVIEW_XLSX = AI_AUTHORING / "review_external_ai_questions.xlsx"   # the External AI questions harness's review sheet
QUESTIONS_REVIEW_XLSX = AI_AUTHORING / "review_ai_rmf_questions.xlsx"   # the AI RMF questions harness's review sheet
EXPOSURE_RULES = _rules(COMMON / "exposure_rules.json")   # answers that raise a protection's priority or explain it
PROFILE_WORDING = _rules(COMMON / "profile_sheets.json")  # the profiles' column names and all their wording, reasons included
REPORT_STYLE = _rules(COMMON / "report_style.json")     # colours, fills and fonts of the profiles and the report pages
ROADMAP_RULES = _rules(COMMON / "roadmap_rules.json")   # roadmap phases and dependency rules
REPORT_PAGES = _rules(COMMON / "report_pages.json")     # what the report pages show and their texts
PROFILE_TEMPLATES = {"csf": REPO_ROOT / "templates" / "csf_org_profile_template.xlsx",   # the profile layouts
                     "ai_rmf": REPO_ROOT / "templates" / "ai_rmf_profile_template.xlsx"}
PROFILE_SHEETS = {"csf": "Current and Target Profile", "ai_rmf": "AI RMF Profile"}   # each template's sheet
REPORT_TEMPLATES = REPO_ROOT / "templates" / "report"   # the report pages: HTML layouts, style, script
REPORT_LAYOUTS = {k: REPORT_TEMPLATES / n for k, n in (("hub", "hub.html"), ("framework", "framework.html"),
                                                      ("script", "report.js"), ("style", "report.css"))}

# The roadmap's dependency tree (dependencies.py; its harness: dependency_harness.py)
DEPENDENCIES = _rules(COMMON / "dependencies.json")   # the tree, read by roadmap.py
DEPENDENCY_BUILD = COMMON / "dependency_build"   # its harness: judgement_log/, review/, work/ (not committed)
DEPENDENCY_REVIEW_XLSX = COMMON / "authoring" / "review_dependency_tree.xlsx"   # its review sheet (harness.py review)
AI_RMF_DOC = AI_SOURCE / "NIST.AI.100-1.pdf"            # AI RMF 1.0 (quoted by NIST-stated links)
AI_PLAYBOOK = AI_SOURCE / "AI_RMF_Playbook.pdf"         # the AI RMF Playbook (parse_ai_rmf_sources.py; its expected
                                                        # subcategory count is its record_count in metadata.json)
CSF_DOC = CSF / "source" / "NIST.CSWP.29.pdf"            # CSF 2.0 (quoted by NIST-stated links)
AI_RMF_PROFILE_TEMPLATE = PROFILE_TEMPLATES["ai_rmf"]    # its function descriptions are NIST text (quoted too)

# Which folder each crosswalk file lives in (also used to resolve metadata.json keys)
CROSSWALK_DIRS = {
    "olir_iso27001.json": CSF_CROSSWALKS,
    "olir_pcidss.json": CSF_CROSSWALKS,
}


def crosswalk_path(filename: str, base: Path = DATA) -> Path:
    """Path of a crosswalk file under `base` (the data root)."""
    return base / CROSSWALK_DIRS[filename].relative_to(DATA) / filename


def ai_bank_path(bank: str, banks_dir: Path = AI_BANKS) -> Path:
    return banks_dir / f"question_bank_ai_rmf_{bank}.json"


def bank_path(sector: str, banks_dir: Path = CSF_BANKS) -> Path:
    return banks_dir / f"question_bank_{sector}.json"


# ── Shared lists (from the data files) ──────────────────────────────────────

_common = json.loads(INTAKE_OPTIONS.read_text(encoding="utf-8"))

SECTORS = [d["value"] for d in _common["sectors"]]
SECTOR_LABELS = {d["value"]: d["label"] for d in _common["sectors"]}
_certs = [c for c in _common["certs"] if "file" in c]     # the certifications: every option but "None" has a crosswalk
CERT_LABELS = {c["value"]: c["label"] for c in _certs}
CERT_FILES = {c["value"]: c["file"] for c in _certs}
CERT_NIST = {c["value"]: (c["framework"], c["nist_reference_prefix"]) for c in _certs}   # for parse_csf_source.py
SEVERITY_ORDER = _common["severity_order"]       # question types, least to most demanding
_menus = {"sectors": _common["sectors"], "certs": _common["certs"]}
INTAKE_QUESTIONS = [{**q, "options": _menus[q["options"]] if isinstance(q["options"], str) else q["options"]}
                    for q in _common["questions"]]     # menus with their options spelled out
INTAKE_CHECKS = _common["checks"]   # questions asked when an answer looks unlikely (intake.py)


def org_slug(org: str) -> str:
    """The organisation's name as used in file and folder names: anything but letters, digits, . _ - becomes _."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", org.strip()).strip("_")


QUESTIONNAIRE_LAYOUT = json.loads(QUESTIONNAIRE_LAYOUT_FILE.read_text(encoding="utf-8"))   # sheet names, header row, columns


def ai_usage_sheet(rules_path: Path = AI_USAGE_RULES) -> dict:
    """The AI usage sheet as one dict, from its three homes: its shape (questionnaire_layout.json ai_usage and its
    sheet name), its text (questionnaire_text.json ai_usage: instructions, help, example) and its rules
    (ai_usage_rules.json: subcategory, assets -> AI areas, always, reach, starter_rows). Callers pass their own
    AI_USAGE_RULES, so a test can point them at a frozen copy."""
    text = json.loads(QUESTIONNAIRE_TEXT.read_text(encoding="utf-8"))["ai_usage"]
    rules = json.loads(Path(rules_path).read_text(encoding="utf-8"))
    return {"sheet": QUESTIONNAIRE_LAYOUT["sheets"]["ai_usage"], **QUESTIONNAIRE_LAYOUT["ai_usage"], **text,
            **{k: v for k, v in rules.items() if k != "description"}}

RUN_FILES = {"csf_intake": "csf_intake_{org}.json", "ai_intake": "ai_intake_{org}.json",
             "questionnaire": "questionnaire_{org}.xlsx",
             "filled_questionnaire": "filled_questionnaire_{org}.xlsx",
             "csf_profile_draft": "csf_profile_{org}_self_rated_draft.xlsx",
             "ai_rmf_profile_draft": "ai_rmf_profile_{org}_self_rated_draft.xlsx",
             "csf_profile": "csf_profile_{org}_self_rated.xlsx", "ai_rmf_profile": "ai_rmf_profile_{org}_self_rated.xlsx",
             "score_note": "score_note.md", "report_dir": "report",
             "csf_scope": "csf_scope.json", "ai_scope": "ai_scope.json",
             "csf_rows": "csf_rows.json", "ai_rows": "ai_rows.json", "external_rows": "external_rows.json",
             "csf_question_bank_used": "csf_question_bank_used.json",
             "ai_question_bank_used": "ai_question_bank_used_{bank}.json",
             "external_question_bank_used": "external_question_bank_used.json",
             "tool_version": "tool_version.json",
             "soa_parsed": "soa_parsed.json", "soa_read_note": "soa_read_note.md",
             "priority_intake": "priority_intake.json", "priority_scored": "priority_scored.json",
             "prefill_cells": "prefill_cells.json", "prefill_note": "prefill_note.md",
             "follow_up": "follow_up.md", "answer_findings": "answer_findings.json",
             "soa_questions": "work/soa_questions.json", "soa_replies": "work/soa_replies.json",   # local_model.py's
             "answer_questions": "work/answer_questions.json", "answer_replies": "work/answer_replies.json",
             "profile_data_draft": "profile_data_draft.json", "profile_data": "profile_data.json",
             "hub": "report/hub_{org}_self_rated.html", "csf_report": "report/csf_report_{org}_self_rated.html",
             "ai_rmf_report": "report/ai_rmf_report_{org}_self_rated.html"}


def run_identity(run_dir) -> tuple[str, str]:
    """(org, date) from the run folder's name <Org>_<YYYY-MM-DD> (intake.py); without a date, the name and ""."""
    m = re.fullmatch(r"(.+)_(\d{4}-\d{2}-\d{2})", Path(run_dir).name)
    return (m.group(1), m.group(2)) if m else (Path(run_dir).name, "")


def run_file(run_dir, kind: str, **parts) -> Path:
    """A run's own named file (RUN_FILES), carrying the organisation's name (the folder's name without its date)."""
    return Path(run_dir) / RUN_FILES[kind].format(org=run_identity(run_dir)[0], **parts)


def nice_date(iso: str) -> str:
    """2026-12-22 as people read it: 22 December 2026."""
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def read_json(path, default=None):
    """A JSON file's contents, or default if there is no such file."""
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def load_csf_intake(run_dir) -> dict:
    """The run's csf_intake_<org>.json (written by intake.py): org, date, sector, certs. Exits with a pointer if it is
    missing."""
    path = run_file(run_dir, "csf_intake")
    if not path.is_file():
        raise SystemExit(f"ERROR: {path} not found. Run scripts/intake.py first (it records org, sector and certifications).")
    return json.loads(path.read_text(encoding="utf-8"))


def _rank(order: list) -> dict:
    return {f: i for i, f in enumerate(order)}


CSF_FUNCTION_ORDER = _rank(json.loads(SCOPE_RULES.read_text(encoding="utf-8"))["function_order"])          # GV, ID, ...
_ai_rules = json.loads(AI_SCOPE_RULES.read_text(encoding="utf-8"))
AI_FUNCTION_ORDER = _rank(_ai_rules["function_order"])        # GOVERN, MAP, ...
AI_QUESTION_BANKS = tuple(json.loads(AI_QUESTION_RULES.read_text(encoding="utf-8"))["banks"])   # foundation, areas
