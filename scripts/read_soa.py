"""
Reads the organisation's ISO 27001 Statement of Applicability (SoA) into the run folder, best effort, with no agent.
Our SoA template is the reliable path; other SoAs in Excel, CSV or Word are read by their column names; anything it
cannot make out is left out, and with nothing read the run carries on without SoA prefill.

Why:       with ISO 27001 held, the SoA says which controls apply, how far they are implemented, who owns them and
           what shows it: a head start on the CSF answers (Stage 2 prefill). A client run calls no AI (DESIGN_RULES.md,
           Two kinds of use), so a script reads the SoA by fixed rules and reports what it could not read.
Called by: the prefill step (Stage 2), or from the shell
Input:     the SoA file (.xlsx, .xlsm, .csv or .docx); data/common/prefill_rules.json soa (the template's columns, the
           column names other SoAs are read with, the words read as yes / no and as each status, tick columns); the
           ISO 27001:2022 controls (data/csf/scope_rules.json soa: Annex A by theme; the mandatory clauses NIST's ISO
           27001 references use, data/csf/crosswalks/olir_iso27001.json)
Output:    <run_dir>/inputs/soa_original.<ext> (a copy), <run_dir>/soa_parsed.json (one entry per control read) and
           <run_dir>/soa_read_note.md (what was read and what was skipped, for a person to check)

Usage: .venv/bin/python ./scripts/read_soa.py <run_dir> <soa file>

How it reads, in two steps:
1. Tables. Every format becomes plain tables of text cells: each Excel sheet, the CSV file, each Word table. Adding
   a format means adding one small function to TABLE_READERS.
2. Rows. In each table, a header row in the first 10 rows with a control column and an applicability, status or tick
   column (e.g. "Excluded" with an X). Columns are found by name (header_synonyms, tick_columns; case ignored). A row
   is kept when something besides its control is filled in and its control is an ISO 27001:2022 Annex A control
   (A.5.10, 5.10, "5.10 Acceptable use ...") or a mandatory clause; an id Excel stored as a number (5.1 for 5.10) is
   skipped when it could be two controls; a control in two tables or rows keeps the first. A value it cannot read as
   yes / no or as a status is stored as unknown (null) with the SoA's own words; it never guesses.

Exit 0 with "no SoA prefill" (writing only the note) when nothing could be read. Exit 1, writing nothing, if the run
folder or the file is missing.
"""

import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import CSF_CROSSWALKS, PREFILL_RULES, REPO_ROOT, SCOPE_RULES, SOA_TEMPLATE, run_file  # noqa: E402
import audit  # noqa: E402

RULES = json.loads(PREFILL_RULES.read_text(encoding="utf-8"))["soa"]
FIELDS = list(RULES["columns"])          # control, applicable, reason, status, how, owner, evidence
HEADER_ROWS = 10                         # where a header row is looked for
ANNEX_A = re.compile(r"^(?:A\.?\s*)?([5-8])\.(\d{1,2})$", re.IGNORECASE)
CLAUSE = re.compile(r"^(?:clause\s*)?(\d{1,2}(?:\.\d{1,2}){0,2})$", re.IGNORECASE)
ID_IN_TEXT = re.compile(r"^\s*(?:annex\s*a\s*[:\-]?\s*)?((?:A\.?\s*)?\d{1,2}(?:\.\d{1,2}){0,2})\b", re.IGNORECASE)


# --- ISO 27001:2022 control ids ---------------------------------------------------------------------------------

def annex_a_ids() -> list[str]:
    """Every ISO 27001:2022 Annex A control, from the number of controls per theme (scope_rules.json soa)."""
    themes = json.loads(SCOPE_RULES.read_text(encoding="utf-8"))["soa"]["annex_a_controls_per_theme"]
    return [f"Annex A Controls: {t}.{n}" for t, count in themes.items() for n in range(1, count + 1)]


def clause_ids() -> set[str]:
    """The mandatory clauses NIST's ISO 27001 references use (an SoA rarely lists them, but may)."""
    doc = json.loads((CSF_CROSSWALKS / "olir_iso27001.json").read_text(encoding="utf-8"))
    return {c for cs in doc["csf_to_controls"].values() for c in cs if c.startswith("Mandatory Clause: ")}


def control_id(raw: str, annex: set[str], clauses: set[str]) -> str | None:
    """The id the crosswalk uses ("Annex A Controls: 5.10", "Mandatory Clause: 6.1.3"), or None if `raw` is not an
    ISO 27001:2022 control."""
    raw = str(raw).strip()
    m = ANNEX_A.match(raw)
    if m and f"Annex A Controls: {int(m.group(1))}.{int(m.group(2))}" in annex:
        return f"Annex A Controls: {int(m.group(1))}.{int(m.group(2))}"
    m = CLAUSE.match(raw)
    if m and f"Mandatory Clause: {m.group(1)}" in clauses:
        return f"Mandatory Clause: {m.group(1)}"
    return None


def read_id(value, annex: set, clauses: set) -> tuple[str | None, str]:
    """(control id, problem) for one control cell."""
    if value is None or str(value).strip() == "":
        return None, ""
    if isinstance(value, (int, float)):                 # Excel turned "5.10" into 5.1: two controls may fit
        text = repr(float(value))
        cid = control_id(text, annex, clauses)
        alt = control_id(text + "0", annex, clauses) if re.fullmatch(r"\d\.\d", text) else None
        if cid and alt:
            return None, f"{value} is a number in Excel: it could be {text} or {text}0"
        return (cid, "") if cid else (None, f"{value}: not an ISO 27001:2022 control")
    m = ID_IN_TEXT.match(str(value))
    cid = control_id(m.group(1), annex, clauses) if m else None
    return (cid, "") if cid else (None, f"{str(value)[:40]!r}: not an ISO 27001:2022 control")


# --- step 1: every format becomes tables (name, rows of cells) -------------------------------------------------------

def excel_tables(path: Path) -> list[tuple[str, list[list]]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    sheets = sorted(wb.worksheets, key=lambda ws: ws.title != RULES["sheet"])     # our template's sheet first
    return [(f"sheet '{ws.title}'", [list(r) for r in ws.iter_rows(values_only=True)]) for ws in sheets]


def csv_tables(path: Path) -> list[tuple[str, list[list]]]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t") if text.strip() else csv.excel
    except csv.Error:                                   # no clear delimiter: read it as a plain comma-separated file
        dialect = csv.excel
    return [("the CSV file", list(csv.reader(text.splitlines(), dialect)))]


def word_tables(path: Path) -> list[tuple[str, list[list]]]:
    import docx                                          # python-docx, only needed for Word files
    return [(f"Word table {n}", [[cell.text for cell in row.cells] for row in table.rows])
            for n, table in enumerate(docx.Document(str(path)).tables, 1)]


TABLE_READERS = {".xlsx": excel_tables, ".xlsm": excel_tables, ".csv": csv_tables, ".docx": word_tables}


# --- step 2: rows of a table become controls -------------------------------------------------------------------------

def norm(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().strip("*:").strip().lower()


def find_columns(rows: list[list]) -> tuple[int, dict, dict] | None:
    """(header row index, {field: column}, {column: (field, value)} for tick columns) for the first row in the top
    HEADER_ROWS with a control column and an applicability, status or tick column; None if there is none."""
    names = {f: {norm(RULES["columns"][f]), *map(norm, RULES["header_synonyms"][f])} for f in FIELDS}
    for i, row in enumerate(rows[:HEADER_ROWS]):
        cols, ticks = {}, {}
        for c, value in enumerate(row):
            h = norm(value)
            field = next((f for f in FIELDS if f not in cols and h in names[f]), None)
            if field:
                cols[field] = c
            elif h in RULES["tick_columns"]:
                ticks[c] = RULES["tick_columns"][h]
        if "control" in cols and ({"applicable", "status"} & set(cols) or ticks):
            return i, cols, ticks
    return None


def read_value(text, table: dict) -> str | None:
    """The table key whose words include the text (case ignored), else None."""
    t = norm(text)
    return next((k for k, words in table.items() if t in map(norm, words)), None) if t else None


def table_controls(name: str, rows: list[list], annex: set, clauses: set) -> tuple[list[dict], list[str], str] | None:
    """(controls, skipped rows with why, how the table was read) for one table; None if it has no header row."""
    found = find_columns(rows)
    if not found:
        return None
    header, cols, ticks = found
    heads = [str(h).strip() if h is not None else "" for h in rows[header]]
    if name == f"sheet '{RULES['sheet']}'" and heads[:len(FIELDS)] == list(RULES["columns"].values()):
        how = "our SoA template"
    else:
        how = f"{name}, header row {header + 1}, columns: " + ", ".join(
            [f"{f} = '{heads[c]}'" for f, c in cols.items()] + [f"tick '{heads[c]}'" for c in ticks])
    yes_no = {True: RULES["yes_words"], False: RULES["no_words"]}
    tick_words = set(map(norm, RULES["tick_words"]))
    controls, skipped = [], []
    for i, row in enumerate(rows[header + 1:], header + 2):
        cell = lambda c: row[c] if c is not None and c < len(row) and row[c] not in (None, "") else None  # noqa: E731
        text = {f: (str(cell(cols.get(f))).strip() if cell(cols.get(f)) is not None else None) for f in FIELDS}
        ticked = {field: value for c, (field, value) in ticks.items() if norm(cell(c)) in tick_words}
        if not any(text[f] for f in FIELDS if f != "control") and not ticked:
            continue                        # nothing filled in (the template lists every control): not read
        cid, problem = read_id(cell(cols["control"]), annex, clauses)
        if problem:
            skipped.append(f"{name} row {i}: {problem}")
        if not cid:
            continue
        applicable = read_value(text["applicable"], yes_no) if text["applicable"] else None
        status = read_value(text["status"], RULES["status_words"]) if text["status"] else None
        if "applicable" in ticked and text["applicable"] is None:
            applicable, text["applicable"] = ticked["applicable"] == "Yes", ticked["applicable"]
        if "status" in ticked and text["status"] is None:
            status = text["status"] = ticked["status"]
        controls.append({"control_id": cid, "where": f"{name} row {i}", "control_raw": text["control"],
                         "applicable": applicable, "applicable_raw": text["applicable"],
                         "status": status, "status_raw": text["status"],
                         "reason": text["reason"], "how": text["how"], "owner": text["owner"],
                         "evidence": text["evidence"]})
    return controls, skipped, how


def read(path: Path) -> tuple[list[dict], list[str], str]:
    """(controls, skipped rows with why, how the file was read). With nothing read, controls is empty and the last item
    says why."""
    reader = TABLE_READERS.get(path.suffix.lower())
    if not reader:
        return [], [], (f"{path.suffix or 'no extension'} is not read: only "
                        f"{', '.join(TABLE_READERS)} (a PDF: copy its table into our SoA template)")
    try:
        tables = reader(path)
    except Exception as e:  # noqa: BLE001 - a file that cannot be opened means no prefill, never a crash
        return [], [], f"could not open it ({type(e).__name__})"
    annex, clauses = set(annex_a_ids()), clause_ids()
    controls, skipped, used, seen = [], [], [], set()
    for name, rows in tables:
        got = table_controls(name, rows, annex, clauses)
        if not got:
            continue
        found, skip, how = got
        used.append(how)
        skipped += skip
        for c in found:
            if c["control_id"] in seen:
                skipped.append(f"{c['where']}: {c['control_id'].split(': ')[1]} listed twice; the first is kept")
            else:
                seen.add(c["control_id"])
                controls.append(c)
    if not used:
        return [], [], ("no table has a header row with a control column and an applicability, status or tick column "
                        "(the names are in data/common/prefill_rules.json header_synonyms and tick_columns)")
    if not controls:
        return [], skipped, f"{'; '.join(used)}: no row had an ISO 27001:2022 control filled in"
    return controls, skipped, "; ".join(used)


def note(path: Path, entries: list[dict], skipped: list[str], layout: str) -> str:
    """The note for a person to check: what was read, what was not."""
    lines = [f"# SoA read: {path.name}", ""]
    if not entries:
        return "\n".join(lines + ["**Not read: no SoA prefill.** " + layout, *[f"- {s}" for s in skipped], ""])
    count = lambda k, v: sum(1 for e in entries if e[k] == v)  # noqa: E731
    listed = {e["control_id"] for e in entries}
    missing = [c.split(": ")[1] for c in annex_a_ids() if c not in listed]
    unclear = [e for e in entries if (e["applicable_raw"] and e["applicable"] is None) or
               (e["status_raw"] and e["status"] is None)]
    lines += [f"Read as: {layout}.", "",
              f"- Controls read: {len(entries)}",
              f"- Applicable: yes {count('applicable', True)}, no {count('applicable', False)}, "
              f"not given or unclear {count('applicable', None)}",
              "- Status: " + ", ".join(f"{s} {count('status', s)}" for s in RULES["status_values"]) +
              f", not given or unclear {count('status', None)}",
              f"- With how it is implemented: {sum(1 for e in entries if e['how'])}; with an owner: "
              f"{sum(1 for e in entries if e['owner'])}; with evidence: {sum(1 for e in entries if e['evidence'])}",
              f"- Annex A controls not in the SoA or not filled in ({len(missing)}): "
              f"{', '.join(missing) if missing else 'none'}"]
    if unclear:
        lines += ["", "Values not understood (stored as unknown, with the SoA's words):",
                  *[f"- {e['where']} {e['control_id'].split(': ')[1]}: "
                    + "; ".join(f"{k} '{e[k + '_raw']}'" for k in ("applicable", "status")
                                if e[k + "_raw"] and e[k] is None) for e in unclear]]
    if skipped:
        lines += ["", "Rows skipped:", *[f"- {s}" for s in skipped]]
    return "\n".join(lines + [""])


def main():
    ap = argparse.ArgumentParser(
        description="Read an ISO 27001 Statement of Applicability (SoA) into the run folder, best effort, for the prefill.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""What it reads:
  - our SoA template, {SOA_TEMPLATE.relative_to(REPO_ROOT)}: the reliable way;
  - any other SoA saved as {', '.join(TABLE_READERS)}, with a table that has a control column (e.g. A.5.15) and an
    applicability, status or tick column, found by their names.
Not read: any other format (PDF, .xls, .doc, an image). Copy the SoA into our template, or save it in a format above.
What was read and what was skipped is listed in <run_dir>/soa_read_note.md. With nothing read, the prefill goes on
without the SoA.""")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>")
    ap.add_argument("soa_file", help="the SoA file")
    args = ap.parse_args()
    run_dir, soa = Path(args.run_dir), Path(args.soa_file)
    if not run_dir.is_dir():
        sys.exit(f"[read_soa] ERROR: run folder {run_dir} not found.")
    if not soa.is_file():
        sys.exit(f"[read_soa] ERROR: {soa} not found.")
    ev = audit.begin(audit.run_log(run_dir), "read_soa", {"run_dir": str(run_dir), "soa": soa.name})
    entries, skipped, layout = read(soa)
    note_path = run_file(run_dir, "soa_read_note")
    note_path.write_text(note(soa, entries, skipped, layout), encoding="utf-8")
    parsed = run_file(run_dir, "soa_parsed")
    if not entries:
        parsed.unlink(missing_ok=True)          # an old read must not prefill this run
        ev.finish(inputs=[soa], outputs=[note_path], detail=f"not read: {layout}")
        print(f"[read_soa] not read, no SoA prefill: {layout}. Note: {note_path}")
        return
    (run_dir / "inputs").mkdir(exist_ok=True)
    shutil.copy2(soa, run_dir / "inputs" / f"soa_original{soa.suffix.lower()}")
    parsed.write_text(json.dumps({"source": soa.name, "layout": layout, "controls": entries}, indent=2,
                                 ensure_ascii=False), encoding="utf-8")
    ev.finish(inputs=[soa], outputs=[parsed, note_path],
              detail=f"{len(entries)} controls, {len(skipped)} rows skipped")
    kind = layout if layout == "our SoA template" else "another layout"
    print(f"[read_soa] {len(entries)} controls read ({kind}), {len(skipped)} rows skipped "
          f"→ {parsed}. Check: {note_path}")


if __name__ == "__main__":
    main()
