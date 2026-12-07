"""
Reads the organisation's ISO 27001 Statement of Applicability (SoA) from Excel into the run folder, best effort, with no
agent: our SoA template is the reliable path; another layout is read by its column names; if the layout is unclear,
nothing is read and the run carries on without SoA prefill.

Why:       with ISO 27001 held, the SoA says which controls apply, how far they are implemented, who owns them and
           what shows it: a head start on the CSF answers (Stage 2 prefill). A client run calls no AI (DESIGN_RULES.md,
           Two kinds of use), so a script reads the SoA by fixed rules and reports what it could not read.
Called by: the prefill step (Stage 2), or from the shell
Input:     the SoA file (.xlsx); data/common/prefill_rules.json soa (the template's columns, the header names other
           layouts are read with, the words read as yes / no and as each status); the ISO 27001:2022 controls
           (data/csf/scope_rules.json soa: Annex A by theme; the mandatory clauses NIST's ISO 27001 references use,
           data/csf/crosswalks/olir_iso27001.json)
Output:    <run_dir>/inputs/soa_original.xlsx (a copy), <run_dir>/soa_parsed.json (one entry per control read) and
           <run_dir>/soa_read_note.md (what was read and what was skipped, for a person to check)

Usage: .venv/bin/python ./scripts/read_soa.py <run_dir> <soa.xlsx>

How it reads: the first sheet (our template's sheet first) with a header row, in its first 10 rows, that has a control
column and an applicability or status column. Each column is found by name (header_synonyms, case ignored). A row is
kept when something besides its control is filled in and its control is an ISO 27001:2022 Annex A control (A.5.10, 5.10, "5.10 Acceptable use ...") or a mandatory
clause; a number Excel stored as a number (5.1 for 5.10) is skipped when it could be two controls. A value the script
cannot read as yes / no or as a status is stored as unknown (null) with the SoA's own words; it never guesses.

Exit 0 with "no SoA prefill" (writing only the note) when the layout is unclear or the file is not Excel. Exit 1,
writing nothing, if the run folder or the file is missing.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import CSF_CROSSWALKS, PREFILL_RULES, SCOPE_RULES  # noqa: E402
import audit  # noqa: E402

RULES = json.loads(PREFILL_RULES.read_text())["soa"]
FIELDS = list(RULES["columns"])          # control, applicable, reason, status, how, owner, evidence
HEADER_ROWS = 10                         # where a header row is looked for
ANNEX_A = re.compile(r"^(?:A\.?\s*)?([5-8])\.(\d{1,2})$", re.IGNORECASE)
CLAUSE = re.compile(r"^(?:clause\s*)?(\d{1,2}(?:\.\d{1,2}){0,2})$", re.IGNORECASE)
ID_IN_TEXT = re.compile(r"^\s*(?:annex\s*a\s*[:\-]?\s*)?((?:A\.?\s*)?\d{1,2}(?:\.\d{1,2}){0,2})\b", re.IGNORECASE)


def annex_a_ids() -> list[str]:
    """Every ISO 27001:2022 Annex A control, from the number of controls per theme (scope_rules.json soa)."""
    themes = json.loads(SCOPE_RULES.read_text())["soa"]["annex_a_controls_per_theme"]
    return [f"Annex A Controls: {t}.{n}" for t, count in themes.items() for n in range(1, count + 1)]


def clause_ids() -> set[str]:
    """The mandatory clauses NIST's ISO 27001 references use (an SoA rarely lists them, but may)."""
    doc = json.loads((CSF_CROSSWALKS / "olir_iso27001.json").read_text())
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


def norm(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().strip("*:").strip().lower()


def find_columns(ws) -> tuple[int, dict] | None:
    """(header row, {field: column}) for the first row in the top HEADER_ROWS with a control column and an
    applicability or status column; None if no such row."""
    names = {f: {norm(RULES["columns"][f]), *map(norm, RULES["header_synonyms"][f])} for f in FIELDS}
    for r in range(1, min(ws.max_row, HEADER_ROWS) + 1):
        cols = {}
        for c in range(1, ws.max_column + 1):
            h = norm(ws.cell(r, c).value)
            for f in FIELDS:
                if f not in cols and h in names[f]:
                    cols[f] = c
                    break
        if "control" in cols and ({"applicable", "status"} & set(cols)):
            return r, cols
    return None


def read_id(value, annex: set, clauses: set) -> tuple[str | None, str]:
    """(control id, problem) for one Control cell."""
    if value is None or str(value).strip() == "":
        return None, ""
    if isinstance(value, (int, float)):                 # Excel turned "5.10" into 5.1: two controls fit
        text = repr(float(value))
        cid = control_id(text, annex, clauses)
        alt = control_id(text + "0", annex, clauses) if re.fullmatch(r"\d\.\d", text) else None
        if cid and alt:
            return None, f"{value} is a number in Excel: it could be {text} or {text}0"
        return (cid, "") if cid else (None, f"{value}: not an ISO 27001:2022 control")
    m = ID_IN_TEXT.match(str(value))
    cid = control_id(m.group(1), annex, clauses) if m else None
    return (cid, "") if cid else (None, f"{str(value)[:40]!r}: not an ISO 27001:2022 control")


def read_value(text, table: dict) -> str | None:
    """The table key whose words include the text (case ignored), else None."""
    t = norm(text)
    return next((k for k, words in table.items() if t in map(norm, words)), None) if t else None


def read(path: Path) -> tuple[list[dict], list[str], str]:
    """(entries, skipped rows with why, how the layout was read); entries empty and the reason in the last item when the
    layout is unclear."""
    if path.suffix.lower() not in (".xlsx", ".xlsm"):
        return [], [], f"not an Excel file ({path.suffix or 'no extension'}): only .xlsx is read"
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=False)
    except Exception as e:  # noqa: BLE001 - any unreadable file means no prefill, never a crash
        return [], [], f"could not open it as Excel ({type(e).__name__})"
    sheets = sorted(wb.worksheets, key=lambda ws: ws.title != RULES["sheet"])
    found = next(((ws, *hit) for ws in sheets if (hit := find_columns(ws))), None)
    if not found:
        return [], [], ("no sheet has a header row with a control column and an applicability or status column "
                        "(see data/common/prefill_rules.json header_synonyms)")
    ws, header, cols = found
    heads = [ws.cell(header, c).value for c in range(1, ws.max_column + 1)]
    if ws.title == RULES["sheet"] and heads[:len(FIELDS)] == list(RULES["columns"].values()):
        layout = "our SoA template"
    else:
        layout = (f"sheet '{ws.title}', header row {header}, columns: "
                  + ", ".join(f"{f} = '{ws.cell(header, c).value}'" for f, c in cols.items()))
    annex, clauses = set(annex_a_ids()), clause_ids()
    yes_no = {True: RULES["yes_words"], False: RULES["no_words"]}
    entries, skipped, seen = [], [], set()
    for r in range(header + 1, ws.max_row + 1):
        get = lambda f: ws.cell(r, cols[f]).value if f in cols else None  # noqa: E731
        if all(get(f) in (None, "") for f in cols if f != "control"):
            continue                        # nothing filled in (the template lists every control): not read
        cid, problem = read_id(get("control"), annex, clauses)
        if problem:
            skipped.append(f"row {r}: {problem}")
        if not cid:
            continue
        if cid in seen:
            skipped.append(f"row {r}: {cid.split(': ')[1]} listed twice; the first is kept")
            continue
        seen.add(cid)
        text = {f: (str(get(f)).strip() if get(f) not in (None, "") else None) for f in FIELDS}
        applicable = read_value(text["applicable"], yes_no) if text["applicable"] else None
        status = read_value(text["status"], RULES["status_words"]) if text["status"] else None
        entries.append({"control_id": cid, "row": r, "control_raw": text["control"],
                        "applicable": applicable, "applicable_raw": text["applicable"],
                        "status": status, "status_raw": text["status"],
                        "reason": text["reason"], "how": text["how"], "owner": text["owner"], "evidence": text["evidence"]})
    if not entries:
        return [], skipped, f"{layout}: no row had an ISO 27001:2022 control"
    return entries, skipped, layout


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
                  *[f"- row {e['row']} {e['control_id'].split(': ')[1]}: "
                    + "; ".join(f"{k} '{e[k + '_raw']}'" for k in ("applicable", "status")
                                if e[k + "_raw"] and e[k] is None) for e in unclear]]
    if skipped:
        lines += ["", "Rows skipped:", *[f"- {s}" for s in skipped]]
    return "\n".join(lines + [""])


def main():
    ap = argparse.ArgumentParser(description="Read an ISO 27001 SoA (Excel) into the run folder, best effort.")
    ap.add_argument("run_dir")
    ap.add_argument("soa_file")
    args = ap.parse_args()
    run_dir, soa = Path(args.run_dir), Path(args.soa_file)
    if not run_dir.is_dir():
        sys.exit(f"[read_soa] ERROR: run folder {run_dir} not found.")
    if not soa.is_file():
        sys.exit(f"[read_soa] ERROR: {soa} not found.")
    ev = audit.begin(audit.run_log(run_dir), "read_soa", {"run_dir": str(run_dir), "soa": soa.name})
    entries, skipped, layout = read(soa)
    note_path = run_dir / "soa_read_note.md"
    note_path.write_text(note(soa, entries, skipped, layout))
    parsed = run_dir / "soa_parsed.json"
    if not entries:
        parsed.unlink(missing_ok=True)          # an old read must not prefill this run
        ev.finish(inputs=[soa], outputs=[note_path], detail=f"not read: {layout}")
        print(f"[read_soa] not read, no SoA prefill: {layout}. Note: {note_path}")
        return
    (run_dir / "inputs").mkdir(exist_ok=True)
    shutil.copy2(soa, run_dir / "inputs" / f"soa_original{soa.suffix.lower()}")
    parsed.write_text(json.dumps({"source": soa.name, "layout": layout, "controls": entries}, indent=2,
                                 ensure_ascii=False))
    ev.finish(inputs=[soa], outputs=[parsed, note_path],
              detail=f"{len(entries)} controls, {len(skipped)} rows skipped")
    kind = layout if layout == "our SoA template" else "another layout"
    print(f"[read_soa] {len(entries)} controls read ({kind}), {len(skipped)} rows skipped "
          f"-> {parsed}. Check: {note_path}")


if __name__ == "__main__":
    main()
