"""
Writes the picked rows into the questionnaire workbook: one row per subcategory, the same columns on every sheet.

Why:       the client answers in Excel. Filling a fixed template (its layout edited in Excel, not in code) gives every
           client the same workbook, with what does not apply to them hidden. The workbook explains every term it
           shows, so a client with only the file can fill every row.
Called by: /csf-questionnaire and /ai-questionnaire (last steps), or from the shell
Input:     <run_dir>/csf_rows.json, ai_rows.json or external_rows.json (pick_questions.py); the run folder's
           csf_intake_<org>.json and ai_intake_<org>.json (who the file was built for, which AI areas to show) and its
           *_bank_used*.json snapshots (the hidden Run sheet); templates/questionnaire_template.xlsx (the layout);
           data/common/questionnaire_text.json (the client text); data/common/suggested_teams.json (Suggested team)
Output:    <run_dir>/questionnaire_<org>.xlsx (its CSF sheet, its AI RMF and AI systems sheets, or its External AI sheet;
           the Read me and the hidden Run sheet every time)

Usage: .venv/bin/python ./scripts/write_questionnaire.py <rows_json> <output_xlsx> [--framework csf|ai|external]

Every question sheet has the columns of questionnaire_text.json visible_columns: Subcategory | Category (CSF), Area
(AI RMF) or AI threat (External AI) | Question | Cover in your answer (the bullets, then "Show: ..."; on the CSF
sheet "Examples: ...", NIST's implementation examples, after a confirmatory mark on a row a held certification relates
to) | Status | How you do it (process) | Suggested team | Who does it (team) | the four impact columns | Evidence
(document / record). The run fills Suggested team (data/common/suggested_teams.json: who usually answers the row, by
CSF or AI RMF category, so a coordinator can filter and split the work); the client fills Status, How you do it, Who
does it (free text; prefill.py may put a starting value from the SoA or the client's answers), the impacts and Evidence. Hidden, for the assessor: the default
impact (used when the client leaves the four impact columns blank), the question type, the confidence, the source and
the CIS reference.

The layout (sheets, headers, colours, widths, drop-downs) lives in the template, not here: change it in Excel. The first
run copies the template into the run folder; each mode then clears and refills only its own sheet, writing each value
under its header by name, so the sheets can be written in any order and a column can be moved in the template.

Read me: short, rewritten on every run from the run folder: who the file was built for, how to fill it, answered by
and date (for the client), before you start (practical lines; the confirmatory mark when a certification is held), one
line per sheet shown, every column with its header note, the client's AI areas as a table (the columns the AI areas sheet had: kind, what it covers, AI threat,
impact, where a related topic is asked instead), what each External AI threat means and the terms used. Each column is explained in
its header note. Run (hidden): the run
folder and the banks and row layout used (sha256), so answers can be matched back to the exact questions.

The AI systems sheet (the client lists its AI systems for the GOVERN 1.6 inventory question) is shown only when that
question is asked: AI in use "none" does not get it, so it is hidden. Its AI area columns show only the client's own AI
areas (ai_intake_<org>.json); for AI in use "unsure" all of them, since the sheet is how such a client finds out what AI
it has. Its first row is a worked example in grey (question_rules.json ai_system_inventory example).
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
from config import (AI_AREA_LABELS, AI_AREAS, AI_FUNCTION_ORDER, AI_QUESTION_RULES, AI_QUESTIONNAIRE_ROWS,  # noqa: E402
                    CERT_LABELS, CSF_FUNCTION_ORDER, QUESTIONNAIRE_LAYOUT, QUESTIONNAIRE_TEMPLATE, QUESTIONNAIRE_TEXT, SECTOR_LABELS,
                    SUGGESTED_TEAMS, run_file)
import audit  # noqa: E402

FRAMEWORKS = {k: {"sheet": QUESTIONNAIRE_LAYOUT["sheets"][k], "order": order}
              for k, order in (("csf", CSF_FUNCTION_ORDER), ("ai", AI_FUNCTION_ORDER), ("external", CSF_FUNCTION_ORDER))}
HEADER_ROW = QUESTIONNAIRE_LAYOUT["header_row"]   # row 1 of a question sheet is the instructions, one bullet a line (questionnaire_text.json), row 2 the headers
TEXT = json.loads(QUESTIONNAIRE_TEXT.read_text())
README_SHEET, RUN_SHEET = QUESTIONNAIRE_LAYOUT["readme_sheet"], QUESTIONNAIRE_LAYOUT["run_sheet"]
WRAP = Alignment(wrap_text=True, vertical="top")


def headers(framework: str) -> list[str]:
    """The sheet's columns: visible ones (the second named for the sheet), then the hidden ones."""
    label = TEXT["label_header"][framework]
    return [h.replace("{label}", label) for h in TEXT["visible_columns"]] + TEXT["hidden_columns"]


def cover(framework: str, row: dict) -> str:
    """'Cover in your answer': on a CSF row a held certification relates to, the confirmatory mark first; one bullet
    per line, then the evidence line ("Show:"; on the CSF sheet "Examples:", NIST's implementation examples)."""
    mark = [TEXT["confirmatory_mark"]] if framework == "csf" and row.get("question_type") == "confirmatory" else []
    return "\n".join(mark + [f"• {b}" for b in row.get("bullets", [])]
                     + [f"{TEXT['show_label'][framework]}: {row.get('show', '')}"])


def suggested_team(framework: str, row: dict, builds: bool) -> str:
    """The Suggested team for a row (suggested_teams.json): by CSF category on the CSF and External AI sheets, by AI
    RMF category (of its first subcategory) on the AI RMF sheet; for a client that does not build AI, a team it is
    unlikely to have is replaced (not_building). Blank if the category has no entry."""
    teams = json.loads(SUGGESTED_TEAMS.read_text())
    sid = (row.get("subcategories") or [row.get("row_id", "")])[0]
    found = teams["ai_rmf"].get(sid.rsplit(".", 1)[0], []) if framework == "ai" else teams["csf"].get(sid.split("-")[0], [])
    if not builds:
        found = [teams["not_building"].get(t, t) for t in found]
    return ", ".join(dict.fromkeys(found))


def row_values(framework: str, row: dict, builds: bool = False) -> dict:
    """{header: value} for one row. The client's columns stay blank."""
    impact = TEXT["impact_columns"]
    return {"Subcategory": row.get("row_id", ""), TEXT["label_header"][framework]: row.get("label", ""),
            "Question": row.get("question", ""), "Cover in your answer": cover(framework, row),
            "Suggested team": suggested_team(framework, row, builds),
            "Default impact": ", ".join(impact[i] for i in impact if i in row.get("impact", [])),
            "Question type": TEXT["question_type_labels"].get(row.get("question_type", ""), row.get("question_type", "")),
            "Confidence": row.get("confidence", ""), "Source": row.get("source", ""),
            "CIS Reference": row.get("cis_reference", "")}


def fill_questions(ws, framework: str, rows: list[dict], no_ai: bool = False, builds: bool = False) -> int:
    """Clear the sheet below its header and write one row per subcategory; returns the number of rows."""
    columns = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
    missing = sorted(set(headers(framework)) - set(columns))
    if missing:
        sys.exit(f"[write_questionnaire] ERROR: the template's '{ws.title}' sheet has no column {missing}; "
                 f"fix {QUESTIONNAIRE_TEMPLATE.name}. Nothing written.")
    if ws.max_row > HEADER_ROW:
        ws.delete_rows(HEADER_ROW + 1, ws.max_row - HEADER_ROW)
    guide(ws, columns, no_ai)
    order = FRAMEWORKS[framework]["order"]
    rows = sorted(rows, key=lambda r: (order.get(r.get("function", ""), 99), r.get("_order", 0)))
    for n, row in enumerate(rows, HEADER_ROW + 1):
        for header, value in row_values(framework, row, builds).items():
            ws.cell(row=n, column=columns[header], value=value).alignment = WRAP
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(TEXT['visible_columns']))}{HEADER_ROW + len(rows)}"
    return len(rows)


def guide(ws, columns: dict, no_ai: bool = False) -> None:
    """The sheet's instructions above the headers (one bullet a line; for an organisation with no AI, the AI RMF
    sheet's first line from instructions_no_ai), and a note on the headers the client fills (questionnaire_text.json)."""
    last = get_column_letter(len(TEXT["visible_columns"]))
    if f"A1:{last}1" not in {str(r) for r in ws.merged_cells.ranges}:
        ws.merge_cells(f"A1:{last}1")
    bullets = list(TEXT["instructions"][ws.title])
    if no_ai and ws.title in TEXT["instructions_no_ai"]:
        bullets[0] = TEXT["instructions_no_ai"][ws.title]
    ws["A1"].value = "\n".join(f"• {line}" for line in bullets)
    ws.row_dimensions[1].height = 15 * len(bullets) + 6
    ws["A1"].alignment = WRAP
    ws["A1"].font = Font(italic=True)
    for header, note in TEXT["column_notes"].items():
        if header in columns:
            ws.cell(row=HEADER_ROW, column=columns[header]).comment = Comment(note, "Questionnaire")


def load(path: Path):
    return json.loads(path.read_text()) if path.is_file() else None


def built_for(run_dir: Path) -> str:
    """'Built for: Acme. Sector: Financial. ...' from the run's intake files ('' if there is none)."""
    csf, ai = load(run_file(run_dir, "csf_intake")), load(run_file(run_dir, "ai_intake"))
    if not csf and not ai:
        return ""
    t, labels = TEXT["readme"], json.loads(AI_AREA_LABELS.read_text())["short_labels"]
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
    lines += [(t["how"],), *[(label, "") for label in t["answered_by"]], (), (t["practical_heading"],),
              *[(line,) for line in t["practical"]]]
    if (load(run_file(run_dir, "csf_intake")) or {}).get("certs"):
        lines.append((t["certified"],))
    lines += [(), (t["sheets_heading"],)]
    usage = load(run_file(run_dir, "ai_intake"))
    no_ai = (usage or {}).get("ai_in_use") == "none"
    lines += [(sheet, t["sheets_no_ai"].get(sheet, text) if no_ai else text) for sheet, text in t["sheets"].items()
              if sheet in wb.sheetnames and wb[sheet].sheet_state == "visible"]
    labels_shown = [TEXT["label_header"][f] for f, spec in FRAMEWORKS.items()
                    if spec["sheet"] in wb.sheetnames and wb[spec["sheet"]].sheet_state == "visible"]
    columns = [h for c in TEXT["visible_columns"] for h in ([*labels_shown] if c == "{label}" else [c])]
    lines += [(), (t["columns_heading"],), *[(h, TEXT["column_notes"][h]) for h in columns if h in TEXT["column_notes"]]]
    areas = json.loads(AI_AREAS.read_text())["ai_areas"]
    mine = set() if usage is None else ({a["id"] for a in areas} if usage.get("ai_in_use") == "unsure"
                                        else set(usage.get("ai_areas") or []))
    if mine:
        labels = json.loads(AI_AREA_LABELS.read_text())
        elsewhere = labels.get("covered_elsewhere", {})
        lines += [(), (t["areas_heading"],), (t["areas_intro"],), tuple(t["areas_columns"])]
        impact, org = TEXT["impact_columns"], labels["organisation_legend"]
        ai_rows = rows if framework == "ai" else load(run_file(run_dir, "ai_rows")) or []
        if any(r.get("label") == org["area"] for r in ai_rows):     # only when the client has organisation-wide rows
            lines += [(org["area"], org["kind"], org["covers"], "", ", ".join(impact.values()), "")]
        lines += [(labels["short_labels"][a["id"]], a["kind"].capitalize(), labels["labels"][a["id"]], a.get("threat", ""),
                   ", ".join(impact[i] for i in impact if i in a["impact"]), elsewhere.get(a["id"], ""))
                  for k in ("usage", "component") for a in areas if a["kind"] == k and a["id"] in mine]
    ext = rows if framework == "external" else load(run_file(run_dir, "external_rows")) or []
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


def fill_run(wb, run_dir: Path) -> None:
    """The hidden Run sheet: the run folder and the sha256 of every bank snapshot and of the row layout used."""
    ws = wb[RUN_SHEET]
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)
    used = sorted(run_dir.glob("*_bank_used*.json"))
    for n, (key, value) in enumerate([("run_folder", run_dir.name),
                                      *[(p.name, audit.sha(p)) for p in used],
                                      ("questionnaire_rows.json", audit.sha(AI_QUESTIONNAIRE_ROWS))], 2):
        ws.cell(row=n, column=1, value=key)
        ws.cell(row=n, column=2, value=value)


def show_inventory(wb, rows: list[dict], usage_path: Path) -> str:
    """Show the AI systems sheet only when the inventory question is asked, with the client's AI area columns."""
    inv = json.loads(AI_QUESTION_RULES.read_text())["ai_system_inventory"]
    ws = wb[inv["sheet"]]
    if not any(inv["subcategory"] in r.get("subcategories", []) for r in rows):
        ws.sheet_state = "veryHidden"
        return f"{inv['sheet']} sheet hidden (the inventory question is not asked)"
    ws.sheet_state = "visible"
    labels = json.loads(AI_AREA_LABELS.read_text())["labels"]
    usage = load(usage_path) or {}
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
    parser.add_argument("rows", help="the rows file of the sheet (csf_rows.json, ai_rows.json or external_rows.json)")
    parser.add_argument("output", help="the questionnaire xlsx")
    parser.add_argument("--framework", choices=list(FRAMEWORKS), default="csf")
    args = parser.parse_args()
    rows = json.loads(Path(args.rows).read_text())
    for n, r in enumerate(rows):
        r["_order"] = n                      # the picker's order within a function
    outpath = Path(args.output)
    ev = audit.begin(audit.run_log(outpath.parent), "write_questionnaire",
                     {"rows": args.rows, "output": args.output, "framework": args.framework})
    if not outpath.is_file():
        shutil.copyfile(QUESTIONNAIRE_TEMPLATE, outpath)
    wb = openpyxl.load_workbook(outpath)
    sheet = FRAMEWORKS[args.framework]["sheet"]
    usage = load(run_file(outpath.parent, "ai_intake")) or {}
    no_ai = usage.get("ai_in_use") == "none"
    builds = usage.get("ai_in_use") == "some" and usage.get("role") in ("producer", "both")
    n = fill_questions(wb[sheet], args.framework, rows, no_ai, builds)
    line = f"{sheet}: {n} rows"
    if args.framework == "ai":
        line += "; " + show_inventory(wb, rows, run_file(outpath.parent, "ai_intake"))
    fill_readme(wb, outpath.parent, args.framework, rows)
    fill_run(wb, outpath.parent)
    wb.save(outpath)
    print(f"[write_questionnaire] {line} → {outpath}")
    ev.finish(inputs=[args.rows, QUESTIONNAIRE_TEMPLATE], outputs=[outpath], detail=line)


if __name__ == "__main__":
    main()
