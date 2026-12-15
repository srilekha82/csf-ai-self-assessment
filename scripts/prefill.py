"""
Prefills the CSF sheet of the client's questionnaire from its ISO 27001 SoA, before people fill it: on each CSF row,
the Annex A controls of the row in How you do it (gaps first), their owners in Who does it and their evidence in
Evidence, shaded light blue (check it). Status never. Without an SoA it fills nothing. (The Suggested team column is
written with the questionnaire, on every row, by write_questionnaire.py.)

Why:       a client with an ISO 27001 SoA has already written part of the answer. Putting it on the row saves retyping
           and shows where the SoA has gaps. Every line comes from the SoA, placed by fixed rules
           (data/common/prefill_rules.json), so the script decides nothing; people check every prefilled cell and pick
           Status.
Called by: /prefill, or from the shell
Input:     <run_dir>/questionnaire_<Org>.xlsx and its CSF rows (csf_rows.json; pick_questions.py); soa_parsed.json
           (read_soa.py), if an SoA was read; the ISO 27001 crosswalk (data/csf/crosswalks/olir_iso27001.json); the
           rules, wording and colour (data/common/prefill_rules.json columns, csf, shading)
Output:    the questionnaire, its blank cells filled and shaded, and a line on its Read me; <run_dir>/prefill_note.md
           (what was filled on each row and from what, for a person to check); <run_dir>/prefill_cells.json (what it
           wrote, {sheet: {row id: {column header: text}}}, added to on a rerun; score.py reads it)

Usage: .venv/bin/python ./scripts/prefill.py <run_dir>

CSF rows: the Annex A controls the crosswalk maps to the row's subcategories and the SoA lists, gaps first (soa
status_order), one line each in How you do it: "A.5.15 (Partial): how it is implemented", or "(not applicable): the
SoA's reason", or the SoA's own words when its status is unclear. The controls with status csf.collapse_status
(Implemented) share one line: "A.5.15, A.8.2 (Implemented)". Their owners go in Who does it and their evidence in
Evidence. A row mapped only to clauses 4 to 10 gets the clause_only line.

Only blank cells are written: a cell with text, and every column but How you do it, Who does it and Evidence (Status
included), are never changed. To prefill again (a new SoA), rewrite the sheets first (write_questionnaire.py), then
run this.

Exit 1, writing nothing, if the run folder has no questionnaire.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from config import CSF_CROSSWALKS, PREFILL_RULES, QUESTIONNAIRE_LAYOUT, QUESTIONNAIRE_TEXT, run_file  # noqa: E402
import audit  # noqa: E402
from cells import put_text  # noqa: E402

RULES = json.loads(PREFILL_RULES.read_text(encoding="utf-8"))
COLUMNS, CSF, SHADING = RULES["columns"], RULES["csf"], RULES["shading"]
ORDER = RULES["soa"]["status_order"]
SHEET = QUESTIONNAIRE_LAYOUT["sheets"]["csf"]   # the only sheet an SoA fills
HEADER_ROW, README = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["readme_sheet"]
ANNEX, CLAUSE = "Annex A Controls: ", "Mandatory Clause: "


def short(control_id: str) -> str:
    """'Annex A Controls: 5.15' -> 'A.5.15', as an SoA writes it."""
    return "A." + control_id.removeprefix(ANNEX)


def number(control_id: str) -> tuple:
    """'Annex A Controls: 5.15' -> (5, 15), so 5.2 sorts before 5.15."""
    return tuple(int(x) for x in control_id.removeprefix(ANNEX).split("."))


def line(c: dict) -> str:
    """One How you do it line for a control the SoA lists."""
    if c["applicable"] is False:
        status, how = CSF["not_applicable"], c.get("reason")
    else:
        how = c.get("how")
        if c["applicable"] is None:
            status = CSF["applicability_unclear"].format(raw=c.get("applicable_raw") or "")
        elif c["status"] is None:
            status = CSF["status_unclear"].format(raw=c.get("status_raw") or "")
        else:
            status = c["status"]
    return (CSF["line"] if how else CSF["line_no_how"]).format(control=short(c["control_id"]), status=status, how=how)


def rank(c: dict) -> int:
    """Gaps first: not applicable after every status, unclear ones first of all."""
    if c["applicable"] is False:
        return len(ORDER) + 1
    return ORDER.index(c["status"]) + 1 if c["status"] in ORDER else 0


def soa_lines(subcategories: list[str], crosswalk: dict, soa: dict) -> tuple[dict, list[str], list[str]]:
    """({column key: [lines]} from the SoA for one CSF row, the SoA controls used, where they came from)."""
    refs = [r for s in subcategories for r in crosswalk.get(s, [])]
    used = sorted({r for r in refs if r in soa and r.startswith(ANNEX)}, key=lambda r: (rank(soa[r]), number(r)))
    if not used:
        if refs and all(r.startswith(CLAUSE) for r in refs):
            return {"how": [CSF["clause_only"]]}, [], ["SoA: clauses 4 to 10 only"]
        return {}, [], []
    controls = [soa[r] for r in used]
    applying = [c for c in controls if c["applicable"] is not False]
    done = [c for c in controls if c["applicable"] is True and c["status"] == CSF["collapse_status"]]
    how = [line(c) for c in controls if c not in done]
    if done:                                   # one line for them all, where their status sorts
        at = sum(1 for c in controls if c not in done and rank(c) <= rank(done[0]))
        how.insert(at, CSF["collapsed_line"].format(controls=", ".join(short(c["control_id"]) for c in done),
                                                    status=CSF["collapse_status"]))

    def each(key: str) -> list[str]:
        """Each name or document once, in the order the controls list them (an SoA cell may hold several)."""
        parts = [p.strip() for c in applying for p in re.split(r"[;,\n]", c.get(key) or "")]
        return list(dict.fromkeys(p for p in parts if p))
    ids = [short(r) for r in used]
    return {"how": how, "who": each("owner"), "evidence": each("evidence")}, ids, \
        [f"SoA {', '.join(ids)}"]


def cell_text(key: str, texts: list[str]) -> str:
    """How you do it: one line each; Who does it and Evidence: each once, on one line."""
    return "\n".join(texts) if key == "how" else (", " if key == "who" else "; ").join(dict.fromkeys(texts))


def readme_line(wb) -> None:
    """Adds the shading note to the Read me's 'how to fill' line, once."""
    how = json.loads(QUESTIONNAIRE_TEXT.read_text(encoding="utf-8"))["readme"]["how"]
    for row in wb[README].iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith(how):
                if SHADING["readme_note"] not in cell.value:
                    cell.value = f"{cell.value} {SHADING['readme_note']}"
                return


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def note(source: str, filled: list, left: list, unmapped: list) -> str:
    out = ["# Prefill note\n"]
    if not source:
        return "\n".join(out + ["No SoA was read (read_soa.py), so nothing was prefilled. The Suggested team column is "
                                "on every row of the questionnaire.\n"])
    out += ["Each cell listed below was blank and now holds text from " + source + ", shaded light blue: check it. "
            "Status was not touched. How, Who and Evidence are the columns How you do it, Who does it and Evidence.\n",
            f"## {SHEET}: {len(filled)} rows prefilled\n"]
    out += [f"- {rid}: {', '.join(c[0].upper() + c[1:] for c in cols)} (from {'; '.join(src)})" for rid, cols, src in filled]
    out += [""]
    if left:
        out += [f"## Cells left as they were (they already had text): {len(left)}\n",
                *[f"- {rid}: {col.capitalize()}" for rid, col in left], ""]
    if unmapped:
        out += [f"## SoA controls on no row of this questionnaire: {len(unmapped)}\n", ", ".join(unmapped)]
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(
        description="Prefill the CSF sheet from the client's ISO 27001 SoA, if one was read (read_soa.py): each row's "
                    "Annex A controls in How you do it (gaps first, the implemented ones on one line), their owners "
                    "in Who does it and their evidence in Evidence, shaded light blue. Only blank cells; Status never. "
                    "Without an SoA it fills nothing.",
        epilog="What was filled, on which row and from what, is listed in <run_dir>/prefill_note.md. The wording is in "
               "data/common/prefill_rules.json (csf).")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>, with its questionnaire")
    run_dir = Path(ap.parse_args().run_dir)
    book = run_file(run_dir, "questionnaire")
    if not book.is_file():
        if run_dir.is_dir():
            audit.begin(audit.run_log(run_dir), "prefill", {"run_dir": str(run_dir)}).fail(
                f"[prefill] ERROR: {book} not found. Make the questionnaire first.")
        sys.exit(f"[prefill] ERROR: {book} not found. Make the questionnaire first.")
    parsed, rows_path = run_file(run_dir, "soa_parsed"), run_file(run_dir, "csf_rows")
    soa_doc = load(parsed)
    soa = {c["control_id"]: c for c in soa_doc["controls"]} if soa_doc else {}
    ev = audit.begin(audit.run_log(run_dir), "prefill", {"run_dir": str(run_dir)})

    filled, left, seen = [], [], set()
    cells_path = run_file(run_dir, "prefill_cells")
    cells_written = load(cells_path) or {}
    rows = load(rows_path) if soa else None
    wb = openpyxl.load_workbook(book)
    if rows and SHEET in wb.sheetnames and wb[SHEET].sheet_state == "visible":
        crosswalk = json.loads((CSF_CROSSWALKS / "olir_iso27001.json").read_text(encoding="utf-8"))["csf_to_controls"]
        shade = PatternFill("solid", start_color=SHADING["color"], end_color=SHADING["color"])
        subs = {r["row_id"]: r["subcategories"] for r in rows}
        ws = wb[SHEET]
        cols = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
        for n in range(HEADER_ROW + 1, ws.max_row + 1):
            rid = ws.cell(n, cols["Subcategory"]).value
            if rid not in subs:
                continue
            lines, controls, source = soa_lines(subs[rid], crosswalk, soa)
            seen |= set(controls)
            wrote = []
            for key, texts in lines.items():
                if not texts:
                    continue
                cell = ws.cell(n, cols[COLUMNS[key]])
                if cell.value not in (None, ""):
                    left.append((rid, key))
                    continue
                put_text(cell, cell_text(key, texts))   # SoA text is never stored as a formula
                cell.fill = shade
                cells_written.setdefault(SHEET, {}).setdefault(rid, {})[COLUMNS[key]] = cell.value
                wrote.append(key)
            if wrote:
                filled.append((rid, wrote, source))
    if filled:
        readme_line(wb)
        wb.save(book)
        cells_path.write_text(json.dumps(cells_written, indent=1, ensure_ascii=False), encoding="utf-8")
    source = f"the SoA `{soa_doc.get('source', parsed.name)}` (see soa_read_note.md)" if soa_doc else ""
    unmapped = [short(c) for c in sorted((c for c in soa if c.startswith(ANNEX)), key=number) if short(c) not in seen]
    note_path = run_file(run_dir, "prefill_note")
    note_path.write_text(note(source, filled, left, unmapped), encoding="utf-8")
    cells = sum(len(w) for _, w, _ in filled)
    detail = (f"CSF rows prefilled from the SoA: {len(filled)}; {cells} cells" if filled else
              "nothing prefilled" + ("" if soa else " (no SoA read)")) + \
        (f"; {len(left)} cells already had text" if left else "")
    ev.finish(inputs=[p for p in (parsed, rows_path) if soa and p.is_file()],
              outputs=[note_path] + ([book, cells_path] if filled else []), detail=detail)
    print(f"[prefill] {detail} → {book.name}. Check: {note_path}")


if __name__ == "__main__":
    main()
