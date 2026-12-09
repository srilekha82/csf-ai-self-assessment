"""
Merges the copies of a questionnaire that teams filled into one workbook, for check_answers.py.

Why:       when copies go to teams instead of one shared workbook, their answers must come back into one file
           without one team's rows overwriting another's.
Called by: /check-answers (when copies came back), or from the shell
Input:     the run folder's questionnaire as sent (<run_dir>/questionnaire_<Org>.xlsx, never changed) and the returned
           copies; the columns people fill (data/common/questionnaire_text.json client_columns)
Output:    <run_dir>/questionnaire_<Org>_merged.xlsx; <run_dir>/merge_note.md (conflicts: row, column, files)

Usage: .venv/bin/python ./scripts/merge_answers.py <run_dir> <copy.xlsx> [<copy.xlsx> ...]

Each copy is compared with the original, cell by cell, in the columns people fill, rows matched by sheet and
Subcategory. A cell one copy changed (or several, to the same value) is taken, with its look. A cell copies changed to
different values keeps the original's and is listed in merge_note.md for a person to settle. The CSF, AI RMF and
External AI sheets are merged; the AI systems sheet is not.

Exit 1, writing nothing, if the original or a copy is missing, or a copy's hidden Run sheet names another run folder.
"""

import argparse
import json
import sys
from copy import copy
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import QUESTIONNAIRE_TEXT, run_file  # noqa: E402
import audit  # noqa: E402

COLUMNS = json.loads(QUESTIONNAIRE_TEXT.read_text())["client_columns"]
SHEETS = ("CSF Questionnaire", "AI RMF Questionnaire", "External AI Questionnaire")   # as write_questionnaire.py
HEADER_ROW, RUN_SHEET = 2, "Run"


def text(value) -> str:
    return str(value).strip() if value is not None else ""


def cells(wb) -> dict:
    """{(sheet, row id, column): cell} for the columns people fill."""
    out = {}
    for title in SHEETS:
        if title not in wb.sheetnames:
            continue
        ws = wb[title]
        cols = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
        for n in range(HEADER_ROW + 1, ws.max_row + 1):
            rid = text(ws.cell(n, cols["Subcategory"]).value) if "Subcategory" in cols else ""
            if rid:
                out.update({(title, rid, c): ws.cell(n, cols[c]) for c in COLUMNS if c in cols})
    return out


def run_folder(wb) -> str | None:
    return dict(r[:2] for r in wb[RUN_SHEET].iter_rows(values_only=True)).get("run_folder") \
        if RUN_SHEET in wb.sheetnames else None


def main():
    ap = argparse.ArgumentParser(description="Merge the copies teams filled into <run_dir>/questionnaire_<Org>_merged.xlsx; "
                                             "conflicts are listed in merge_note.md. The original is not changed.")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>, with the questionnaire as sent")
    ap.add_argument("copies", nargs="+", type=Path, help="the filled copies")
    args = ap.parse_args()
    run_dir = Path(args.run_dir)
    book = run_file(run_dir, "questionnaire")
    for path in [book, *args.copies]:
        if not path.is_file():
            sys.exit(f"[merge_answers] ERROR: {path} not found. Nothing written.")
    wb = openpyxl.load_workbook(book)
    base = cells(wb)
    copies = {}
    for path in args.copies:
        cwb = openpyxl.load_workbook(path)
        if run_folder(cwb) != run_dir.name:
            sys.exit(f"[merge_answers] ERROR: {path.name} is not a copy of this run's questionnaire (its Run sheet "
                     f"names {run_folder(cwb)!r}, not {run_dir.name!r}). Nothing written.")
        copies[path.name] = cells(cwb)
    ev = audit.begin(audit.run_log(run_dir), "merge_answers", {"run_dir": str(run_dir),
                                                               "copies": [str(p) for p in args.copies]})
    taken, conflicts = 0, []
    for key, cell in base.items():
        changed = {name: c[key] for name, c in copies.items() if key in c and text(c[key].value) != text(cell.value)}
        if len({text(c.value) for c in changed.values()}) > 1:
            conflicts.append((*key, sorted(changed)))
        elif changed:
            new = next(iter(changed.values()))
            cell.value = new.value
            cell.font, cell.fill = copy(new.font), copy(new.fill)
            taken += 1
    out, note = book.with_name(f"{book.stem}_merged.xlsx"), run_dir / "merge_note.md"
    wb.save(out)
    note.write_text("\n".join([f"# Merge: {len(args.copies)} copies into {out.name}\n",
                               f"{taken} cells taken from the copies; {len(conflicts)} cells changed differently in "
                               "two or more copies, kept as sent: settle each in the merged workbook.\n",
                               *[f"- {sheet.removesuffix(' Questionnaire')} {rid}, {col}: {', '.join(files)}"
                                 for sheet, rid, col, files in conflicts]]).rstrip() + "\n")
    detail = f"{len(args.copies)} copies: {taken} cells taken, {len(conflicts)} conflicts"
    ev.finish(inputs=[book, *args.copies], outputs=[out, note], detail=detail)
    print(f"[merge_answers] {detail} -> {out.name}. Conflicts: {note}. Next: check_answers.py {run_dir} --xlsx {out}")


if __name__ == "__main__":
    main()
