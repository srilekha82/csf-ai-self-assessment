"""
Writes the picked rows into the questionnaire workbook, laid out by row kind, the same columns on every sheet.

Why:       the client answers in Excel, in one session. Filling a fixed template (its layout edited in Excel, not in
           code) gives every client the same workbook. Low and Medium outcomes are asked once per category, so the
           required part stays within the limit of questionnaire_layout.json row_kinds max_required_items (100); a
           workbook over it is refused, not written (the limit is pinned per typical client by tests/check_picks.py).
Called by: /csf-questionnaire and /ai-questionnaire (last steps), or from the shell
Input:     <run_dir>/csf_rows.json, ai_rows.json or external_rows.json (pick_questions.py); <run_dir>/priority_intake.json
           (priority_intake.py: each outcome's priority and Why it matters line, from the intake only); the run
           folder's csf_intake_<org>.json and ai_intake_<org>.json (who the file was built for, the AI usage starter
           rows); templates/questionnaire_template.xlsx (the layout, and the Category row, Quick line and Read only
           styles);
           data/common/questionnaire_layout.json (sheets, columns, drop-downs, row kinds);
           data/common/questionnaire_text.json (the client text); data/common/document_catalogue.json (documents.py:
           the Documents sheet, Usual documents); data/common/suggested_teams.json; data/ai/ai_usage_rules.json
           (the starter rows); data/csf/csf2_core.json and data/ai/ai_rmf_core.json (NIST's examples and category text)
Output:    <run_dir>/questionnaire_<org>.xlsx (its CSF sheet, its AI RMF and AI usage sheets, or its External AI sheet;
           the Documents sheet, the Read me and the hidden Run sheet every time)

Usage: .venv/bin/python ./scripts/write_questionnaire.py <rows_json> <output_xlsx> [--framework csf|ai|external]

Row kinds (questionnaire_layout.json row_kinds), per category: a High or Critical outcome is a full row; the Low and
Medium ones are grouped under a category row (bold, shaded: NIST's category text, rated overall) with one indented
quick line each (the question only; optional, blank means "same as the category"; closed, an Excel outline group the
category row's + opens) when there are at least
min_group_size of them, else each is a short row (no points). External AI rows are always full rows, with their CSF
outcome's priority. The hidden Row kind column records the kind for the answer check and scoring.

Columns (questionnaire_layout.json visible_columns): Subcategory | Category, Area or AI threat | Priority (from the
intake) | Question | Cover in your answer (Why it matters; on the CSF sheet, the AI threat its outcome has on the
External AI sheet, a category row naming its quick lines' threats; the points, numbered: CSF NIST's examples Ex1..., else the
bullets; Show or Examples; Usual documents, at most usual_max; Suggested team; grey, and the template refuses typing in it. The sheet is not
protected: Excel's protection would also block the +) | Required? (Required, or Optional on a quick line) | then the client's: Status | What you
do | Done by | How often | Note | Who does it | Evidence (document IDs). Hidden, for the assessor: Row kind, Suggested
team, question type, confidence, source.

The layout (sheets, headers, colours, widths, drop-downs) lives in the template, not here: change it in Excel. The first
run copies the template into the run folder; each mode then clears and refills only its own sheet, writing each value
under its header by name, so the sheets can be written in any order and a column can be moved in the template.

Read me: rewritten on every run: who the file was built for, the order of work, the progress count (the workbook's one
formula: required lines with a Status, of all required lines), answered by and date, practical lines, one line per
sheet shown, every column with its header note, the client's AI areas, the External AI threats and the terms used.
Documents: one line per catalogue entry (ID, title, kind); the client says whether they have it. Run (hidden): the run
folder's name, so checking and scoring refuse a workbook from another run.

The AI usage sheet is shown only when the inventory question (GOVERN 1.6) is asked. Its first row is a worked example
in grey; then one starter row per AI usage area the intake ticked, with only Area filled, in light blue.

Exit 1, writing nothing, if the run folder has no priority_intake.json, or if the workbook's required items (every
question sheet so far) would be over the limit; both logged in its audit.jsonl.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent))
from config import (read_json, AI_AREA_LABELS, AI_AREAS, AI_CORE, AI_FUNCTION_ORDER, AI_USAGE_RULES, CERT_LABELS,  # noqa: E402
                    CSF_CORE, CSF_FUNCTION_ORDER, PREFILL_RULES, QUESTIONNAIRE_LAYOUT, QUESTIONNAIRE_TEMPLATE,
                    QUESTIONNAIRE_TEXT, SCORING_RULES, SECTOR_LABELS, SUGGESTED_TEAMS, ai_usage_sheet, run_file)
from priority import category_of  # noqa: E402
import audit  # noqa: E402
import documents  # noqa: E402

LAYOUT = QUESTIONNAIRE_LAYOUT
FRAMEWORKS = {k: {"sheet": LAYOUT["sheets"][k], "order": order}
              for k, order in (("csf", CSF_FUNCTION_ORDER), ("ai", AI_FUNCTION_ORDER), ("external", CSF_FUNCTION_ORDER))}
HEADER_ROW = LAYOUT["header_row"]   # row 1 of a question sheet is the instructions, one bullet a line (questionnaire_text.json), row 2 the headers
TEXT = json.loads(QUESTIONNAIRE_TEXT.read_text(encoding="utf-8"))
COL = LAYOUT["columns"]
KINDS = LAYOUT["row_kinds"]
KIND_LABEL = KINDS["labels"]
REQUIRED_KINDS = (*KINDS["required"], "external")
README_SHEET, RUN_SHEET = LAYOUT["readme_sheet"], LAYOUT["run_sheet"]
WRAP = Alignment(wrap_text=True, vertical="top")
PRIORITY_ORDER = json.loads(SCORING_RULES.read_text(encoding="utf-8"))["priority_levels"]   # lowest first


def headers(framework: str) -> list[str]:
    """The sheet's columns: visible ones (the second named for the sheet), then the hidden ones."""
    label = LAYOUT["label_header"][framework]
    return [h.replace("{label}", label) for h in LAYOUT["visible_columns"]] + LAYOUT["hidden_columns"]


def csf_examples(sid: str) -> list[str]:
    """NIST's implementation examples of a CSF outcome, as written ('Ex1: ...')."""
    core = json.loads(CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
    return next((s.get("implementation_examples") or [] for s in core if s["subcategory_id"] == sid), [])


def category_text(framework: str, category: str) -> str:
    """NIST's text of a CSF category (csf2_core.json) or AI RMF category (ai_rmf_core.json, from AI 100-1)."""
    if framework == "csf":
        core = json.loads(CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
        return next((s["category_text"] for s in core if s["category_id"] == category), category)
    core = json.loads(AI_CORE.read_text(encoding="utf-8"))["functions"]
    return next((c["category_text"] for f in core for c in f.get("categories", []) if c["category_id"] == category),
                category)


def points(framework: str, row: dict) -> list[str]:
    """The numbered points of a full row, the ones 'What you do' picks from: on the CSF sheet NIST's implementation
    examples (Ex1, Ex2...), elsewhere the bullets (1, 2...)."""
    if framework == "csf":
        return [e for s in row.get("subcategories", [row.get("row_id")]) for e in csf_examples(s)]
    return list(row.get("bullets", []))


def usual_line(subcategories: list[str]) -> str:
    """'Usual documents: D04 Access control policy, R03 ...', at most usual_max, the rest counted."""
    found, cap = documents.usual(subcategories), LAYOUT["documents"]["usual_max"]
    if not found:
        return ""
    line = ", ".join(f"{e['id']} {e['title']}" for e in found[:cap])
    if len(found) > cap:
        line += "; " + TEXT["documents"]["usual_more"].format(n=len(found) - cap)
    return f"{TEXT['usual_label']}: {line}"


def threat_line(row: dict) -> str:
    """On the CSF sheet, the pointer to the External AI sheet: 'AI threat, asked on the External AI Questionnaire sheet:
    PR.AA-02 Deepfakes passing identity checks' (pick_questions.py ai_threats; a category row
    names those of its quick lines). Blank when none of the row's outcomes is asked there."""
    threats = row.get("ai_threats") or {}
    if not threats:
        return ""
    label = TEXT["ai_threat_label"].format(sheet=LAYOUT["sheets"]["external"])
    return f"{label}: " + "; ".join(f"{sid} {name}" for sid, name in threats.items())


def matters_more_lines(row: dict) -> list[str]:
    """Under the pointer: one line per outcome on why it matters more with AI outside (pick_questions.py
    ai_matters_more). CSET's question stays as it is, and so does the priority."""
    return [TEXT["ai_matters_more"].format(id=sid, line=line) for sid, line in (row.get("ai_matters_more") or {}).items()]


def cover(framework: str, row: dict, kind: str, why: str, team: str) -> str:
    """'Cover in your answer', in order: Why it matters; on the CSF sheet, the AI threat its outcome has on the
    External AI sheet (threat_line) and why the outcome matters more (matters_more_lines); on a CSF row a held certification relates to, the
    confirmatory mark; the points (CSF: CSET's bullets, then 'Examples:' with NIST's Ex lines; elsewhere the bullets
    numbered, then 'Show:'); Usual documents; Suggested team. A quick line has none; a short row and a category row
    have no points."""
    if kind == "quick":
        return ""
    lines = [f"{TEXT['why_label']}: {why}"] if why else []
    threat = threat_line(row) if framework == "csf" else ""
    lines += [threat, *matters_more_lines(row)] if threat else []
    if kind in ("full", "external"):
        if framework == "csf":
            if row.get("question_type") == "confirmatory":
                lines.append(TEXT["confirmatory_mark"])
            lines += [f"• {b}" for b in row.get("bullets", [])]
            lines += [f"{TEXT['show_label'][framework]}:", *points(framework, row)]
        else:
            lines += [TEXT["point_format"].format(n=n, text=b) for n, b in enumerate(points(framework, row), 1)]
            lines.append(f"{TEXT['show_label'][framework]}: {row.get('show', '')}")
    usual = usual_line(row.get("subcategories", []))
    lines += [usual] if usual else []
    lines += [f"{TEXT['team_label']}: {team}"] if team else []
    return "\n".join(lines)


def suggested_team(framework: str, row: dict, builds: bool) -> str:
    """The Suggested team for a row (suggested_teams.json): by CSF category on the CSF and External AI sheets, by AI
    RMF category (of its first subcategory) on the AI RMF sheet; for a client that does not build AI, a team it is
    unlikely to have is replaced (not_building). Blank if the category has no entry."""
    teams = json.loads(SUGGESTED_TEAMS.read_text(encoding="utf-8"))
    sid = (row.get("subcategories") or [row.get("row_id", "")])[0]
    found = teams["ai_rmf"].get(sid.rsplit(".", 1)[0], []) if framework == "ai" else teams["csf"].get(sid.split("-")[0], [])
    if not builds:
        found = [teams["not_building"].get(t, t) for t in found]
    return ", ".join(dict.fromkeys(found))


def highest(values) -> str:
    values = [v for v in values if v in PRIORITY_ORDER]
    return max(values, key=PRIORITY_ORDER.index) if values else ""


def lay_out(framework: str, rows: list[dict], intake: dict) -> list[dict]:
    """The sheet's lines in order, each {kind, row, category, priority, why, lines (a header's quick lines)}.
    External AI: every row full, with its CSF outcome's priority and line. Elsewhere, per category (in row order):
    High and Critical rows are full rows; the Low and Medium ones (group_priorities) are grouped under a category
    header when there are min_group_size or more, else short rows. Full and short rows come first, then the header
    and its quick lines."""
    def prio(row):
        return highest(intake.get(s, {}).get("priority") for s in row.get("subcategories", []))

    def why(row):
        return next((intake[s]["line"] for s in row.get("subcategories", []) if intake.get(s, {}).get("line")), "")

    if framework == "external":
        return [{"kind": "external", "row": r, "priority": prio(r), "why": why(r)} for r in rows]
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(category_of((r.get("subcategories") or [r["row_id"]])[0]), []).append(r)
    out = []
    for cat, members in groups.items():
        low = [r for r in members if prio(r) in KINDS["group_priorities"] or not prio(r)]
        grouped = len(low) >= KINDS["min_group_size"]
        for r in members:
            if r in low and grouped:
                continue
            out.append({"kind": "short" if r in low else "full", "row": r, "priority": prio(r), "why": why(r)})
        if grouped:
            out.append({"kind": "header", "category": cat, "rows": low, "priority": highest(prio(r) for r in low),
                        "why": why(low[0])})
            out += [{"kind": "quick", "row": r, "category": cat, "priority": prio(r), "why": ""} for r in low]
    return out


def required_value(kind: str) -> str:
    """What the Required? column shows for a row kind."""
    return KINDS["required_values"]["yes" if kind in REQUIRED_KINDS else "no"]


def line_values(framework: str, line: dict, builds: bool) -> dict:
    """{header: value} for one line of the sheet. The client's columns stay blank."""
    label = LAYOUT["label_header"][framework]
    if line["kind"] == "header":
        members = line["rows"]
        subs = [s for r in members for s in r.get("subcategories", [])]
        team = suggested_team(framework, members[0], builds)
        return {COL["id"]: KINDS["header_id"].format(category=line["category"]),
                label: ", ".join(dict.fromkeys(r.get("label", "") for r in members if r.get("label"))),
                COL["priority"]: line["priority"],
                COL["question"]: "\n".join([TEXT["header"]["lead_in"], category_text(framework, line["category"]),
                                            TEXT["header"]["optional_lines"].format(n=len(members))]),
                COL["required"]: required_value("header"),
                COL["cover"]: cover(framework, {"subcategories": subs,
                                                **{key: {k: v for r in members for k, v in r.get(key, {}).items()}
                                                   for key in ("ai_threats", "ai_matters_more")}},
                                    "header", line["why"], team),
                COL["kind"]: KIND_LABEL["header"], COL["team"]: team}
    row = line["row"]
    team = suggested_team(framework, row, builds)
    return {COL["id"]: row.get("row_id", ""), label: row.get("label", ""), COL["priority"]: line["priority"],
            COL["question"]: row.get("question", ""),
            COL["cover"]: cover(framework, row, line["kind"], line["why"], team),
            COL["required"]: required_value(line["kind"]),
            COL["kind"]: KIND_LABEL[line["kind"]], COL["team"]: team,
            COL["question_type"]: TEXT["question_type_labels"].get(row.get("question_type", ""), row.get("question_type", "")),
            COL["confidence"]: row.get("confidence", ""), COL["source"]: row.get("source", "")}


def fill_questions(ws, framework: str, rows: list[dict], intake: dict, no_ai: bool = False,
                   builds: bool = False) -> dict:
    """Clear the sheet below its header and write its lines (lay_out); returns the count per kind."""
    columns = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
    missing = sorted(set(headers(framework)) - set(columns))
    if missing:
        sys.exit(f"[write_questionnaire] ERROR: the template's '{ws.title}' sheet has no column {missing}; "
                 f"fix {QUESTIONNAIRE_TEMPLATE.name}. Nothing written.")
    if ws.max_row > HEADER_ROW:
        ws.delete_rows(HEADER_ROW + 1, ws.max_row - HEADER_ROW)
    ws.row_dimensions.clear()                # an earlier run's closed rows (guide sets row 1's height again)
    guide(ws, columns, no_ai)
    order = FRAMEWORKS[framework]["order"]
    rows = sorted(rows, key=lambda r: (order.get(r.get("function", ""), 99), r.get("_order", 0)))
    lines = lay_out(framework, rows, intake)
    counts: dict[str, int] = {}
    for n, line in enumerate(lines, HEADER_ROW + 1):
        counts[line["kind"]] = counts.get(line["kind"], 0) + 1
        style = KINDS["styles"].get(line["kind"])
        for header, value in line_values(framework, line, builds).items():
            cell = ws.cell(row=n, column=columns[header], value=value)
            if style:
                cell.style = style
            else:
                cell.alignment = WRAP
        if style:
            for c in range(1, len(LAYOUT["visible_columns"]) + 1):
                ws.cell(row=n, column=c).style = style
        ws.cell(row=n, column=columns[COL["cover"]]).style = KINDS["styles"]["cover"]
        group = ws.row_dimensions[n]         # quick lines: closed, under their category row's +
        group.outlineLevel = 1 if line["kind"] == "quick" else 0
        group.hidden, group.collapsed = line["kind"] == "quick", line["kind"] == "header"
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(LAYOUT['visible_columns']))}{HEADER_ROW + len(lines)}"
    return counts


def guide(ws, columns: dict, no_ai: bool = False) -> None:
    """The sheet's instructions above the headers (one bullet a line; for an organisation with no AI, the AI RMF
    sheet's first line from instructions_no_ai), and a note on each header (questionnaire_text.json column_notes)."""
    last = get_column_letter(len(LAYOUT["visible_columns"]))
    if f"A1:{last}1" not in {str(r) for r in ws.merged_cells.ranges}:
        ws.merge_cells(f"A1:{last}1")
    bullets = list(TEXT["instructions"][ws.title])
    if no_ai and ws.title in TEXT["instructions_no_ai"]:
        bullets[0] = TEXT["instructions_no_ai"][ws.title]
    ws["A1"].value = "\n".join(f"• {line}" for line in bullets)
    ws.row_dimensions[1].height = 15 * len(bullets) + 6
    ws["A1"].alignment = WRAP
    ws["A1"].font = Font(**LAYOUT["fonts"]["instructions"])
    for header, note in TEXT["column_notes"].items():
        if header in columns:
            ws.cell(row=HEADER_ROW, column=columns[header]).comment = Comment(note, "Questionnaire")


def fill_documents(wb) -> int:
    """The Documents sheet: its instructions, a note on each header, and one line per catalogue entry (ID, title,
    kind); Have it? and the client's title stay blank. Lines below are the client's own (IDs starting own_prefix)."""
    d, t = LAYOUT["documents"], TEXT["documents"]
    ws = wb[LAYOUT["sheets"]["documents"]]
    if ws.max_row > HEADER_ROW:
        ws.delete_rows(HEADER_ROW + 1, ws.max_row - HEADER_ROW)
    ws["A1"].value = t["instructions"].format(own_prefix=d["own_prefix"])
    ws.row_dimensions[1].height = 48
    for c in ws[HEADER_ROW]:
        if c.value in t["column_notes"]:
            c.comment = Comment(t["column_notes"][c.value].format(own_prefix=d["own_prefix"]), "Questionnaire")
    cols = d["columns"]
    for n, e in enumerate(documents.entries(), HEADER_ROW + 1):
        for c, v in enumerate((e["id"], e["title"], d["kinds"][e["kind"]]), 1):
            ws.cell(row=n, column=c, value=v).alignment = WRAP
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(cols))}{HEADER_ROW + len(documents.entries())}"
    return len(documents.entries())


def built_for(run_dir: Path) -> str:
    """'Built for: Acme. Sector: Financial. ...' from the run's intake files ('' if there is none)."""
    csf, ai = read_json(run_file(run_dir, "csf_intake")), read_json(run_file(run_dir, "ai_intake"))
    if not csf and not ai:
        return ""
    t, labels = TEXT["readme"], json.loads(AI_AREA_LABELS.read_text(encoding="utf-8"))["short_labels"]
    ai = ai or {}
    use = ai.get("ai_in_use", "unsure")
    ai_text = t["ai_in_use"][use].format(role=t["roles"].get(ai.get("role"), ""),
                                         areas=", ".join(labels.get(a, a) for a in ai.get("ai_areas", [])))
    csf = csf or {}
    return t["built_for"].format(org=csf.get("org") or run_dir.name, sector=SECTOR_LABELS.get(csf.get("sector"), csf.get("sector", "")),
                                 certs=", ".join(CERT_LABELS.get(c, c) for c in csf.get("certs", [])) or "none",
                                 ai=ai_text)


def fill_readme(wb, run_dir: Path, framework: str, rows: list[dict]) -> None:
    """The Read me sheet, short: who the file was built for, how to fill it, one line per sheet, the client's AI areas
    as a table (all of them when AI in use is unsure) and what each External AI threat means (from the rows being
    written or the run folder). Each column is explained in its header note."""
    ws, t = wb[README_SHEET], TEXT["readme"]
    for merged in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(merged))
    if ws.max_row > 0:
        ws.delete_rows(1, ws.max_row)
    bold = {t["title"], t["sheets_heading"], t["columns_heading"], t["areas_heading"], t["threats_heading"], t["practical_heading"],
            t["glossary_heading"], *t["answered_by"]}
    lines: list[tuple] = [(t["title"],)]
    if built_for(run_dir):
        lines.append((built_for(run_dir),))
    lines += [(t["how"],), (progress_formula(wb),), *[(label, "") for label in t["answered_by"]], (),
              (t["practical_heading"],),
              *[(line,) for line in t["practical"]]]
    if (read_json(run_file(run_dir, "csf_intake")) or {}).get("certs"):
        lines.append((t["certified"],))
    lines += [(), (t["sheets_heading"],)]
    usage = read_json(run_file(run_dir, "ai_intake"))
    no_ai = (usage or {}).get("ai_in_use") == "none"
    lines += [(sheet, t["sheets_no_ai"].get(sheet, text) if no_ai else text) for sheet, text in t["sheets"].items()
              if sheet in wb.sheetnames and wb[sheet].sheet_state == "visible"]
    labels_shown = [LAYOUT["label_header"][f] for f, spec in FRAMEWORKS.items()
                    if spec["sheet"] in wb.sheetnames and wb[spec["sheet"]].sheet_state == "visible"]
    columns = [h for c in LAYOUT["visible_columns"] for h in ([*labels_shown] if c == "{label}" else [c])]
    lines += [(), (t["columns_heading"],), *[(h, TEXT["column_notes"][h]) for h in columns if h in TEXT["column_notes"]]]
    areas = json.loads(AI_AREAS.read_text(encoding="utf-8"))["ai_areas"]
    mine = set() if usage is None else ({a["id"] for a in areas} if usage.get("ai_in_use") == "unsure"
                                        else set(usage.get("ai_areas") or []))
    if mine:
        labels = json.loads(AI_AREA_LABELS.read_text(encoding="utf-8"))
        elsewhere = labels.get("covered_elsewhere", {})
        lines += [(), (t["areas_heading"],), (t["areas_intro"],), tuple(t["areas_columns"])]
        impact, org = TEXT["impact_columns"], labels["organisation_legend"]
        ai_rows = rows if framework == "ai" else read_json(run_file(run_dir, "ai_rows")) or []
        if any(r.get("label") == org["area"] for r in ai_rows):     # only when the client has organisation-wide rows
            lines += [(org["area"], org["kind"], org["covers"], "", ", ".join(impact.values()), "")]
        lines += [(labels["short_labels"][a["id"]], a["kind"].capitalize(), labels["labels"][a["id"]], a.get("threat", ""),
                   ", ".join(impact[i] for i in impact if i in a["impact"]), elsewhere.get(a["id"], ""))
                  for k in ("usage", "component") for a in areas if a["kind"] == k and a["id"] in mine]
    ext = rows if framework == "external" else read_json(run_file(run_dir, "external_rows")) or []
    if ext:
        lines += [(), (t["threats_heading"],), *[(r["label"], r.get("threat", "")) for r in ext]]
    lines += [(), (t["glossary_heading"],), *[tuple(term) for term in t["glossary"]]]
    for n, values in enumerate(lines, 1):
        if len(values) in (1, 2):        # a line of text spans the sheet; a sheet's description spans B:C
            ws.merge_cells(start_row=n, start_column=len(values), end_row=n, end_column=len(t["areas_columns"]))
        for c, v in enumerate(values, 1):
            cell = ws.cell(row=n, column=c, value=v)
            cell.alignment = WRAP
            cell.font = Font(bold=v in bold or values == tuple(t["areas_columns"]) or (c == 1 and len(values) == 2),
                             size=13 if n == 1 else 11)


def progress_formula(wb) -> str:
    """The workbook's one formula: 'Required rows answered: 64 of 97', counting on each question sheet the lines whose
    hidden Row kind is a required kind (full, header, short, external) and, of those, the ones with a Status."""
    required = [KIND_LABEL[k] for k in REQUIRED_KINDS]
    done, total = [], []
    for spec in FRAMEWORKS.values():
        ws = wb[spec["sheet"]]
        heads = [c.value for c in ws[HEADER_ROW]]
        kind = get_column_letter(heads.index(COL["kind"]) + 1)
        status = get_column_letter(heads.index(COL["status"]) + 1)
        for label in required:
            total.append(f'COUNTIF(\'{ws.title}\'!{kind}:{kind},"{label}")')
            done.append(f'COUNTIFS(\'{ws.title}\'!{kind}:{kind},"{label}",\'{ws.title}\'!{status}:{status},"<>")')
    template = TEXT["readme"]["progress"].replace('"', '""')
    head, rest = template.split("{done}")
    middle, tail = rest.split("{total}")
    return f'="{head}"&({"+".join(done)})&"{middle}"&({"+".join(total)})&"{tail}"'


def fill_run(wb, run_dir: Path) -> None:
    """The hidden Run sheet: the run folder's name, so a returned workbook is matched to its run (check_answers.py,
    score.py). What was asked stays in the run folder (*_rows.json, *_bank_used*.json)."""
    ws = wb[RUN_SHEET]
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)
    ws.cell(row=2, column=1, value="run_folder")
    ws.cell(row=2, column=2, value=run_dir.name)


def starter_areas(ai_intake: dict) -> list[str]:
    """The AI usage sheet's starter rows: the Area of each AI usage area the intake ticked (ai_usage_rules.json
    starter_rows: the usage answers, the role, AI in use unsure), in the order of the Area list."""
    sheet = ai_usage_sheet(AI_USAGE_RULES)
    rule = sheet["starter_rows"]
    ticked = set(ai_intake.get(rule["from_question"]) or [])
    ticked |= {rule["role"][ai_intake["role"]]} if ai_intake.get("role") in rule["role"] else set()
    ticked |= {rule["ai_in_use"][ai_intake["ai_in_use"]]} if ai_intake.get("ai_in_use") in rule["ai_in_use"] else set()
    return [label for area, label in sheet["areas"].items() if area in ticked]


def show_inventory(wb, rows: list[dict], ai_intake: dict) -> str:
    """Show the AI usage sheet only when the inventory question is asked: its instructions, header notes, the worked
    example in grey, then one starter row per ticked area with only Area filled, in light blue (prefill_rules.json
    shading: filled for you, check it)."""
    inv = ai_usage_sheet(AI_USAGE_RULES)
    ws = wb[inv["sheet"]]
    if not any(inv["subcategory"] in r.get("subcategories", []) for r in rows):
        ws.sheet_state = "veryHidden"
        return f"{inv['sheet']} sheet hidden (the inventory question is not asked)"
    ws.sheet_state = "visible"
    ws["A1"].value = inv["instructions"]
    heads = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
    for h, note in inv["help"].items():
        if h in heads:
            ws.cell(row=HEADER_ROW, column=heads[h]).comment = Comment(note, "Questionnaire")
    for r in range(HEADER_ROW + 1, HEADER_ROW + 1 + inv["rows"]):
        for c in heads.values():
            ws.cell(row=r, column=c).value = None
    example = {inv["usage_column"]: inv["example"]["usage"].format(marker=inv["example"]["marker"]),
               **inv["example"]["values"]}
    first = HEADER_ROW + 1
    for h, v in example.items():
        ws.cell(row=first, column=heads[h], value=v).font = Font(**LAYOUT["fonts"]["example"])
    shade = json.loads(PREFILL_RULES.read_text(encoding="utf-8"))["shading"]["color"]
    areas = starter_areas(ai_intake)
    for n, label in enumerate(areas, first + 1):
        cell = ws.cell(row=n, column=heads[inv["area_column"]], value=label)
        cell.fill = PatternFill("solid", fgColor=shade)
    return f"{inv['sheet']} sheet shown, {len(areas)} starter rows"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rows", help="the rows file of the sheet (csf_rows.json, ai_rows.json or external_rows.json)")
    parser.add_argument("output", help="the questionnaire xlsx")
    parser.add_argument("--framework", choices=list(FRAMEWORKS), default="csf")
    args = parser.parse_args()
    rows = json.loads(Path(args.rows).read_text(encoding="utf-8"))
    for n, r in enumerate(rows):
        r["_order"] = n                      # the picker's order within a function
    outpath = Path(args.output)
    if not outpath.parent.is_dir():
        sys.exit(f"[write_questionnaire] ERROR: {outpath.parent} is not a folder.")
    ev = audit.begin(audit.log_in(outpath.parent), "write_questionnaire",
                     {"rows": args.rows, "output": args.output, "framework": args.framework})
    priorities = read_json(run_file(outpath.parent, "priority_intake"))
    if priorities is None:
        ev.fail(f"[write_questionnaire] ERROR: no {run_file(outpath.parent, 'priority_intake').name} in the run "
                f"folder: run priority_intake.py first. Nothing written.")
    new_book = not outpath.is_file()
    if new_book:
        shutil.copyfile(QUESTIONNAIRE_TEMPLATE, outpath)
    wb = openpyxl.load_workbook(outpath)
    sheet = FRAMEWORKS[args.framework]["sheet"]
    usage = read_json(run_file(outpath.parent, "ai_intake")) or {}
    no_ai = usage.get("ai_in_use") == "none"
    builds = usage.get("ai_in_use") == "some" and usage.get("role") in ("producer", "both")
    counts = fill_questions(wb[sheet], args.framework, rows, priorities["outcomes"], no_ai, builds)
    required = sum(n for k, n in counts.items() if k in REQUIRED_KINDS)
    line = f"{sheet}: {required} required ({', '.join(f'{n} {KIND_LABEL[k].lower()}' for k, n in counts.items())})"
    if args.framework == "ai":
        line += "; " + show_inventory(wb, rows, usage)
    line += f"; {fill_documents(wb)} usual documents"
    fill_readme(wb, outpath.parent, args.framework, rows)
    fill_run(wb, outpath.parent)
    total, limit = required_items(wb), KINDS["max_required_items"]
    if total > limit:
        if new_book:
            outpath.unlink()
        ev.fail(f"[write_questionnaire] ERROR: the workbook would hold {total} required items, over the limit of "
                f"{limit} (questionnaire_layout.json row_kinds max_required_items). The row-kind rules or the banks "
                f"need a change for this client; nothing written.")
    line += f"; the workbook {total} of {limit} required items"
    wb.save(outpath)
    print(f"[write_questionnaire] {line} → {outpath}")
    ev.finish(inputs=[args.rows, QUESTIONNAIRE_TEMPLATE, run_file(outpath.parent, "priority_intake")],
              outputs=[outpath], detail=line)


def required_items(wb) -> int:
    """The required lines on every question sheet (by their hidden Row kind)."""
    required = {KIND_LABEL[k] for k in REQUIRED_KINDS}
    n = 0
    for spec in FRAMEWORKS.values():
        ws = wb[spec["sheet"]]
        heads = [c.value for c in ws[HEADER_ROW]]
        col = heads.index(COL["kind"])
        n += sum(1 for r in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True) if r[col] in required)
    return n


if __name__ == "__main__":
    main()
