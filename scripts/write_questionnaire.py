"""
Writes the picked questions into the questionnaire workbook, one row per question.

Why:       the client answers in Excel. Filling a fixed template (its layout edited in Excel, not in code) gives every
           client the same workbook, with what does not apply to them hidden.
Called by: /csf-questionnaire and /ai-questionnaire (last steps)
Input:     <run_dir>/csf_questions_draft.json, the two ai_questions_draft_<bank>.json files, or
           external_questions_draft.json; <run_dir>/ai_intake_<org>.json (which AI areas to show);
           templates/questionnaire_template.xlsx (the layout)
Output:    <run_dir>/questionnaire_<org>.xlsx (its CSF sheet, its AI RMF, AI areas and AI systems sheets, or its External
           AI sheet)

Usage: .venv/bin/python ./scripts/write_questionnaire.py <questions_json>... <output_xlsx> [--framework csf|ai|external]

  csf (default)  csf_questions_draft.json -> sheet "CSF Questionnaire"
  ai             ai_questions_draft_foundation.json and ai_questions_draft_areas.json -> sheet "AI RMF Questionnaire",
                 with an Area column ("Organisation", or the short names of the client's areas it covers, "; "
                 between them) and an Impact column; and the "AI areas" legend: each of the client's areas with its
                 kind, description, AI threat and impact
  external       external_questions_draft.json -> sheet "External AI Questionnaire", the same columns as the AI RMF
                 sheet with AI threat in place of Area (threat, impact, NIST's evidence, CIS reference), in CSF order

The layout (sheets, headers, colours, widths, drop-downs) lives in the template, not here: change it in Excel. The first
run copies the template into the run folder; each mode then clears and refills only its own sheet, writing each value
under its header by name, so the sheets can be written in any order and a column can be moved in the template.

The AI systems sheet (the client lists its AI systems for the GOVERN 1.6 inventory question) is shown only when that
question is asked: AI in use "none" does not get it, so it is hidden. Its AI area columns show only the client's own AI
areas (ai_intake_<org>.json); for AI in use "unsure" all of them, since the sheet is how such a client finds out what AI it has.
Its first row is a worked example in grey (question_rules.json ai_system_inventory example).
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREA_LABELS, AI_AREAS, AI_FUNCTION_ORDER, AI_QUESTION_BANKS, AI_QUESTION_RULES,  # noqa: E402
                     CSF_FUNCTION_ORDER, QUESTIONNAIRE_TEMPLATE, QUESTIONNAIRE_TEXT, run_file)
import audit  # noqa: E402

FRAMEWORKS = {"csf": {"sheet": "CSF Questionnaire", "order": CSF_FUNCTION_ORDER},
              "ai": {"sheet": "AI RMF Questionnaire", "order": AI_FUNCTION_ORDER},
              "external": {"sheet": "External AI Questionnaire", "order": CSF_FUNCTION_ORDER}}
HEADER_ROW = 2   # row 1 of a question sheet is the instruction line (questionnaire_text.json), row 2 the headers
TEXT = json.loads(QUESTIONNAIRE_TEXT.read_text())
LEGEND_SHEET = "AI areas"   # what each name in the AI RMF sheet's Area column means (fill_legend)


def row_values(framework: str, entry: dict, q_num: int, q: dict) -> dict:
    """{header: value} for one question row. Answer and Evidence stay blank for the client."""
    row = {"Function": entry.get("function", ""), "Subcategory ID": entry.get("subcategory_id", ""), "Q#": q_num,
           "Outcome": entry.get("outcome", ""),
           "Question Type": TEXT["question_type_labels"].get(entry.get("question_type", ""), entry.get("question_type", "")),
           "Question": q.get("question_text", ""), "Source": q.get("source_reference", ""),
           "Confidence": entry.get("confidence_flag", ""), "Evidence Required": entry.get("evidence_prompt", "")}
    if framework == "ai":
        row.update({"Area": q.get("applies_to", ""), "Impact": ", ".join(q.get("impact", [])),
                    "CIS Reference": ", ".join(q.get("cis_refs", [])),
                    "Evidence Required": q.get("evidence_prompt") or entry.get("evidence_prompt", "")})
    if framework == "external":
        row.update({"AI threat": entry.get("threat", ""), "Impact": ", ".join(entry.get("impact", [])),
                    "Source": "External AI bank", "CIS Reference": q.get("cis_reference", ""),
                    "Evidence Required": q.get("evidence_prompt") or entry.get("evidence_prompt", "")})
    return row


def fill_questions(ws, framework: str, entries: list[dict]) -> int:
    """Clear the sheet below its header and write one row per question; returns the number of rows."""
    columns = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
    missing = sorted(set(row_values(framework, {}, 0, {})) - set(columns))
    if missing:
        sys.exit(f"[write_questionnaire] ERROR: the template's '{ws.title}' sheet has no column {missing}; "
                 f"fix {QUESTIONNAIRE_TEMPLATE.name}. Nothing written.")
    if ws.max_row > HEADER_ROW:
        ws.delete_rows(HEADER_ROW + 1, ws.max_row - HEADER_ROW)
    guide(ws, columns)
    bank_order = {b: i for i, b in enumerate(AI_QUESTION_BANKS)}
    order = FRAMEWORKS[framework]["order"]
    entries = sorted(entries, key=lambda e: (order.get(e.get("function", ""), 99), e.get("subcategory_id", ""),
                                             bank_order.get(e.get("bank"), 9)))
    row = HEADER_ROW + 1
    for entry in entries:
        for q_num, q in enumerate(entry.get("questions", []), 1):
            for header, value in row_values(framework, entry, q_num, q).items():
                ws.cell(row=row, column=columns[header], value=value).alignment = Alignment(wrap_text=True,
                                                                                            vertical="top")
            row += 1
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(ws.max_column)}{max(row - 1, HEADER_ROW)}"
    return row - HEADER_ROW - 1


def guide(ws, columns: dict) -> None:
    """The sheet's instruction line above the headers, and a note on the Answer, Evidence and Evidence Required
    headers (questionnaire_text.json): what a scorable answer and its evidence look like."""
    last = get_column_letter(max(columns.values()))
    if f"A1:{last}1" not in {str(r) for r in ws.merged_cells.ranges}:
        ws.merge_cells(f"A1:{last}1")
    ws["A1"].value = TEXT["instructions"][ws.title]
    ws["A1"].alignment = Alignment(wrap_text=True, vertical="top")
    ws["A1"].font = Font(italic=True)
    for header, note in TEXT["column_notes"].items():
        if header in columns:
            ws.cell(row=HEADER_ROW, column=columns[header]).comment = Comment(note, "Questionnaire")


def fill_legend(wb, usage_path: Path) -> str:
    """The AI areas sheet: what each name in the Area column means, for the organisation's own areas (all of them
    when AI in use is unsure): its kind, the plain description, the AI threat and the impact."""
    ws = wb[LEGEND_SHEET]
    labels = json.loads(AI_AREA_LABELS.read_text())
    usage = json.loads(usage_path.read_text()) if usage_path.is_file() else {}
    areas = json.loads(AI_AREAS.read_text())["ai_areas"]
    mine = set(usage.get("ai_areas") or [a["id"] for a in areas])
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)
    org = labels["organisation_legend"]
    rows = [(org["area"], org["kind"], org["covers"], "", "")]
    rows += [(labels["short_labels"][a["id"]], a["kind"].capitalize(), labels["labels"][a["id"]], a.get("threat", ""),
              ", ".join(a["impact"])) for k in ("usage", "component") for a in areas if a["kind"] == k and a["id"] in mine]
    for r, values in enumerate(rows, 2):
        for c, v in enumerate(values, 1):
            ws.cell(row=r, column=c, value=v).alignment = Alignment(wrap_text=True, vertical="top")
    return f"{LEGEND_SHEET} sheet: {len(rows) - 1} areas"


def show_inventory(wb, entries: list[dict], usage_path: Path) -> str:
    """Show the AI systems sheet only when the inventory question is asked, with the client's AI area columns."""
    inv = json.loads(AI_QUESTION_RULES.read_text())["ai_system_inventory"]
    ws = wb[inv["sheet"]]
    if not any(e.get("subcategory_id") == inv["subcategory"] for e in entries):
        ws.sheet_state = "veryHidden"
        return f"{inv['sheet']} sheet hidden (the inventory question is not asked)"
    ws.sheet_state = "visible"
    labels = json.loads(AI_AREA_LABELS.read_text())["labels"]
    usage = json.loads(usage_path.read_text()) if usage_path.is_file() else {}
    show_all = usage.get("ai_in_use", "unsure") == "unsure"
    shown = set(labels.values()) if show_all else {labels[a] for a in usage.get("ai_areas", [])}
    for cell in ws[2]:
        if cell.value in labels.values():
            ws.column_dimensions[cell.column_letter].hidden = cell.value not in shown
    ex = inv["example"]
    example = {inv["system_column"]: ex["system"], **{labels[a]: "Yes" for a in ex["areas"]}, **ex["values"]}
    for cell in ws[2]:
        if cell.value in example:
            ws.cell(row=3, column=cell.column, value=example[cell.value]).font = Font(italic=True, color="808080")
    return f"{inv['sheet']} sheet: {'all' if show_all else len(shown)} AI area columns shown"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", help="question file(s), then the output xlsx")
    parser.add_argument("--framework", choices=list(FRAMEWORKS), default="csf")
    args = parser.parse_args()
    if len(args.paths) < 2 or (args.framework != "ai" and len(args.paths) != 2):
        parser.error("give one question file (csf, external) or one or two (ai), then the output xlsx")
    *question_files, output = args.paths
    entries = [e for f in question_files for e in json.loads(Path(f).read_text())]
    outpath = Path(output)
    ev = audit.begin(audit.run_log(outpath.parent), "write_questionnaire",
                     {"questions": question_files, "output": output, "framework": args.framework})
    if not outpath.is_file():
        shutil.copyfile(QUESTIONNAIRE_TEMPLATE, outpath)
    wb = openpyxl.load_workbook(outpath)
    sheet = FRAMEWORKS[args.framework]["sheet"]
    rows = fill_questions(wb[sheet], args.framework, entries)
    line = f"{sheet}: {rows} question rows, {len(entries)} subcategories"
    if args.framework == "ai":
        line += "; " + show_inventory(wb, entries, run_file(outpath.parent, "ai_intake"))
        line += "; " + fill_legend(wb, run_file(outpath.parent, "ai_intake"))
    wb.save(outpath)
    print(f"Written: {outpath} [{line}]")
    ev.finish(inputs=[*question_files, QUESTIONNAIRE_TEMPLATE], outputs=[outpath], detail=line)


if __name__ == "__main__":
    main()
