"""
Prefills the client's questionnaire before people fill it: on each CSF row, what the client's ISO 27001 SoA says about
the Annex A controls behind the row, in How you do it, Who does it and Evidence. Shaded light blue; Status never.

Why:       a client with ISO 27001 has already written much of the answer in its SoA. Putting it on the row saves
           retyping and shows where the SoA has gaps. Each line comes from the SoA as read (read_soa.py), mapped by
           NIST's ISO 27001 crosswalk, so the script decides nothing; people check every shaded cell and pick Status.
Called by: /prefill, or from the shell
Input:     <run_dir>/questionnaire_<Org>.xlsx and csf_rows.json (write_questionnaire.py, pick_questions.py);
           <run_dir>/soa_parsed.json (read_soa.py; without it nothing is prefilled); the crosswalk
           (data/csf/crosswalks/olir_iso27001.json); the wording and colour (data/common/prefill_rules.json csf,
           shading)
Output:    the questionnaire, its blank CSF cells filled and shaded, and a line on its Read me;
           <run_dir>/prefill_note.md (what was filled on each row and from which controls, for a person to check)

Usage: .venv/bin/python ./scripts/prefill.py <run_dir>

On a CSF row: the Annex A controls the crosswalk maps to the row's subcategories and the SoA lists, gaps first
(prefill_rules.json soa status_order), one line each in How you do it: "A.5.15 (Partial): how it is implemented", or
"(not applicable): the SoA's reason", or the SoA's own words when its status is unclear. Their owners go in Who does
it and their evidence in Evidence. A row mapped only to clauses 4 to 10 gets the clause_only line. Only blank cells are
written: a cell with text, and Status, are never changed. To prefill again from a new SoA, rewrite the CSF sheet first
(write_questionnaire.py), then run this.

Exit 1, writing nothing, if the run folder has no questionnaire or no csf_rows.json.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from config import CSF_CROSSWALKS, PREFILL_RULES, QUESTIONNAIRE_TEXT, run_file  # noqa: E402
import audit  # noqa: E402

RULES = json.loads(PREFILL_RULES.read_text())
CSF, SHADING, ORDER = RULES["csf"], RULES["shading"], RULES["soa"]["status_order"]
SHEET, HEADER_ROW, README = "CSF Questionnaire", 2, "Read me"   # as write_questionnaire.py writes them
ANNEX, CLAUSE = "Annex A Controls: ", "Mandatory Clause: "


def short(control_id: str) -> str:
    """'Annex A Controls: 5.15' -> 'A.5.15', as an SoA writes it."""
    return "A." + control_id.removeprefix(ANNEX)


def line(c: dict) -> str:
    """One How you do it line for a control the SoA lists."""
    if c["applicable"] is False:
        status = CSF["not_applicable"]
        return CSF["line"].format(control=short(c["control_id"]), status=status, how=c["reason"]) if c.get("reason") \
            else CSF["line_no_how"].format(control=short(c["control_id"]), status=status)
    if c["applicable"] is None:
        status = CSF["applicability_unclear"].format(raw=c.get("applicable_raw") or "")
    elif c["status"] is None:
        status = CSF["status_unclear"].format(raw=c.get("status_raw") or "")
    else:
        status = c["status"]
    fmt = CSF["line"] if c.get("how") else CSF["line_no_how"]
    return fmt.format(control=short(c["control_id"]), status=status, how=c.get("how"))


def number(control_id: str) -> tuple:
    """'Annex A Controls: 5.15' -> (5, 15), so 5.2 sorts before 5.15."""
    return tuple(int(x) for x in control_id.removeprefix(ANNEX).split("."))


def rank(c: dict) -> int:
    """Gaps first: not applicable after every status, unclear ones first of all."""
    if c["applicable"] is False:
        return len(ORDER) + 1
    return ORDER.index(c["status"]) + 1 if c["status"] in ORDER else 0


def row_fill(subcategories: list[str], crosswalk: dict, soa: dict) -> tuple[dict, list[str]]:
    """({column key: text} for one CSF row, the SoA controls used). Empty when the SoA says nothing about the row."""
    refs = [r for s in subcategories for r in crosswalk.get(s, [])]
    used = sorted({r for r in refs if r in soa and r.startswith(ANNEX)}, key=lambda r: (rank(soa[r]), number(r)))
    if not used:
        clause_only = bool(refs) and all(r.startswith(CLAUSE) for r in refs)
        return ({"how": CSF["clause_only"]} if clause_only else {}), []
    controls = [soa[r] for r in used]
    applying = [c for c in controls if c["applicable"] is not False]
    def joined(key, sep):
        """Each name or document once, in the order the controls list them (an SoA cell may hold several)."""
        parts = [p.strip() for c in applying for p in re.split(r"[;,\n]", c.get(key) or "")]
        return sep.join(dict.fromkeys(p for p in parts if p))
    values = {"how": "\n".join(line(c) for c in controls), "who": joined("owner", ", "),
              "evidence": joined("evidence", "; ")}
    return {k: v for k, v in values.items() if v}, [short(r) for r in used]


def readme_line(wb) -> None:
    """Adds the shading note to the Read me's 'how to fill' line, once."""
    how = json.loads(QUESTIONNAIRE_TEXT.read_text())["readme"]["how"]
    for row in wb[README].iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith(how):
                if SHADING["readme_note"] not in cell.value:
                    cell.value = f"{cell.value} {SHADING['readme_note']}"
                return


def note(soa_source: str, filled: list, left: list, unmapped: list) -> str:
    out = ["# Prefill note\n", f"From the SoA `{soa_source}` (read by read_soa.py; see soa_read_note.md). Each cell "
           "listed below was blank and now holds text from the SoA, shaded light blue: check it. Status was not "
           "touched.\n",
           "How, Who and Evidence are the columns How you do it, Who does it and Evidence.\n",
           f"## CSF rows prefilled: {len(filled)}\n"]
    out += [f"- {rid}: {', '.join(c.capitalize() for c in cols)}"
            + (f" (from {', '.join(ctrls)})" if ctrls else " (clauses 4 to 10 only)") for rid, cols, ctrls in filled]
    if left:
        out += ["", f"## Cells left as they were (they already had text): {len(left)}\n",
                *[f"- {rid}: {col.capitalize()}" for rid, col in left]]
    if unmapped:
        out += ["", f"## SoA controls on no row of this questionnaire: {len(unmapped)}\n", ", ".join(unmapped)]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Prefill the questionnaire's CSF rows from the SoA.")
    ap.add_argument("run_dir")
    run_dir = Path(ap.parse_args().run_dir)
    book, rows_path, parsed = run_file(run_dir, "questionnaire"), run_dir / "csf_rows.json", run_dir / "soa_parsed.json"
    missing = [str(p) for p in (book, rows_path) if not p.is_file()]
    if missing:
        sys.exit(f"[prefill] ERROR: {', '.join(missing)} not found. Make the questionnaire first.")
    if not parsed.is_file():
        print("[prefill] no SoA read (soa_parsed.json): CSF rows not prefilled.")
        return
    ev = audit.begin(audit.run_log(run_dir), "prefill", {"run_dir": str(run_dir)})
    soa_doc = json.loads(parsed.read_text())
    soa = {c["control_id"]: c for c in soa_doc["controls"]}
    crosswalk = json.loads((CSF_CROSSWALKS / "olir_iso27001.json").read_text())["csf_to_controls"]
    subs = {r["row_id"]: r["subcategories"] for r in json.loads(rows_path.read_text())}

    wb = openpyxl.load_workbook(book)
    ws = wb[SHEET]
    cols = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
    shade = PatternFill("solid", start_color=SHADING["color"], end_color=SHADING["color"])
    filled, left, seen = [], [], set()
    for n in range(HEADER_ROW + 1, ws.max_row + 1):
        rid = ws.cell(n, cols["Subcategory"]).value
        if rid not in subs:
            continue
        values, used = row_fill(subs[rid], crosswalk, soa)
        seen |= set(used)
        wrote = []
        for key, text in values.items():
            cell = ws.cell(n, cols[CSF["columns"][key]])
            if cell.value not in (None, ""):
                left.append((rid, key))
                continue
            cell.value, cell.fill = text, shade
            wrote.append(key)
        if wrote:
            filled.append((rid, wrote, used))
    if filled:
        readme_line(wb)
        wb.save(book)
    unmapped = [short(c) for c in sorted((c for c in soa if c.startswith(ANNEX)), key=number) if short(c) not in seen]
    note_path = run_dir / "prefill_note.md"
    note_path.write_text(note(soa_doc.get("source", parsed.name), filled, left, unmapped))
    cells = sum(len(w) for _, w, _ in filled)
    detail = f"{len(filled)} CSF rows, {cells} cells from the SoA; {len(left)} cells already had text"
    ev.finish(inputs=[parsed, rows_path], outputs=[book, note_path], detail=detail)
    print(f"[prefill] {detail} -> {book.name}. Check: {note_path}")


if __name__ == "__main__":
    main()
