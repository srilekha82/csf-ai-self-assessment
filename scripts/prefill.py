"""
Prefills the client's questionnaire before people fill it: from its ISO 27001 SoA on the CSF rows, and short nudges
towards the answer from its own answers (the six prefill questions, the intake's business criticality) on the rows
each answer is about. What it takes from the SoA, and Who does it, is shaded light blue (check it); a nudge is a prompt
in grey italic (replace it). Status never.

Why:       a client has already written or said much of the answer. Putting it on the row saves retyping, shows where
           the SoA has gaps, and points each team at what to say. Every line comes from the client's SoA or answers,
           placed by fixed rules (data/common/prefill_rules.json), so the script decides nothing; people check every
           prefilled cell, replace every prompt and pick Status.
Called by: /prefill, or from the shell
Input:     <run_dir>/questionnaire_<Org>.xlsx and the rows behind its sheets (csf_rows.json, ai_rows.json,
           external_rows.json; write_questionnaire.py, pick_questions.py); if present, soa_parsed.json (read_soa.py)
           and prefill_answers_<Org>.json (prefill_questions.py); csf_intake_<Org>.json and ai_intake_<Org>.json (intake.py); the
           ISO 27001 crosswalk (data/csf/crosswalks/olir_iso27001.json); the rules, wording and colour
           (data/common/prefill_rules.json columns, csf, nudges, shading)
Output:    the questionnaire, its blank cells filled and shaded, and a line on its Read me; <run_dir>/prefill_note.md
           (what was filled on each row and from what, for a person to check); <run_dir>/prefill_cells.json (what it
           wrote, {sheet: {row id: {column header: text}}}, added to on a rerun; score.py reads it)

Usage: .venv/bin/python ./scripts/prefill.py <run_dir>

CSF rows, from the SoA: the Annex A controls the crosswalk maps to the row's subcategories and the SoA lists, gaps
first (soa status_order), one line each in How you do it: "A.5.15 (Partial): how it is implemented", or
"(not applicable): the SoA's reason", or the SoA's own words when its status is unclear. Their owners go in Who does
it and their evidence in Evidence. A row mapped only to clauses 4 to 10 gets the clause_only line.

Every sheet, from the answers (nudges): each entry names an answer (source and key), the rows it covers on each sheet
(csf, ai, external: a row counts when one of its subcategories is listed), a text per answer value for How you do it,
optionally a Who does it value per answer (who) and a condition on the AI intake (when). A document wins: a nudge
fills only a cell the SoA left empty; a row's nudges are joined in the order of the list. A nudge in How you do it is
written as a prompt (shading.prompt_font, no fill): an instruction such as "In brief: ...", which people replace
with their answer; a Who does it value from an answer is shaded light blue like the SoA's.

Only blank cells are written: a cell with text, and every column but How you do it, Who does it and Evidence (Status
included), are never changed. To prefill again (a new SoA, other answers), rewrite the sheets first
(write_questionnaire.py), then run this.

Exit 1, writing nothing, if the run folder has no questionnaire.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from config import CSF_CROSSWALKS, PREFILL_RULES, QUESTIONNAIRE_LAYOUT, QUESTIONNAIRE_TEXT, run_file  # noqa: E402
import audit  # noqa: E402

RULES = json.loads(PREFILL_RULES.read_text())
COLUMNS, CSF, SHADING, NUDGES = RULES["columns"], RULES["csf"], RULES["shading"], RULES["nudges"]
ORDER = RULES["soa"]["status_order"]
SHEETS = {k: (title, f"{k}_rows") for k, title in QUESTIONNAIRE_LAYOUT["sheets"].items()}   # sheet title, its rows file (RUN_FILES)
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

    def each(key: str) -> list[str]:
        """Each name or document once, in the order the controls list them (an SoA cell may hold several)."""
        parts = [p.strip() for c in applying for p in re.split(r"[;,\n]", c.get(key) or "")]
        return list(dict.fromkeys(p for p in parts if p))
    ids = [short(r) for r in used]
    return {"how": [line(c) for c in controls], "who": each("owner"), "evidence": each("evidence")}, ids, \
        [f"SoA {', '.join(ids)}"]


def nudge_lines(sheet: str, subcategories: list[str], answers: dict, ai_intake: dict) -> tuple[dict, list[str]]:
    """({column key: [lines]} from the client's answers for one row, the answers used, as 'key')."""
    out, used = {}, []
    for n in NUDGES:
        value = answers.get(n["source"], {}).get(n["key"])
        if value is None or not set(subcategories) & set(n["rows"].get(sheet, [])):
            continue
        if any(ai_intake.get(k) not in v for k, v in n.get("when", {}).items()):
            continue
        for key, texts in (("how", n["text"]), ("who", n.get("who", {}))):
            if value in texts:
                out.setdefault(key, []).append(texts[value])
        used.append(n["key"])
    return out, used


def cell_text(key: str, texts: list[str]) -> str:
    """How you do it: one line each; Who does it and Evidence: each once, on one line."""
    return "\n".join(texts) if key == "how" else (", " if key == "who" else "; ").join(dict.fromkeys(texts))


def readme_line(wb) -> None:
    """Adds the shading note to the Read me's 'how to fill' line, once."""
    how = json.loads(QUESTIONNAIRE_TEXT.read_text())["readme"]["how"]
    for row in wb[README].iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith(how):
                if SHADING["readme_note"] not in cell.value:
                    cell.value = f"{cell.value} {SHADING['readme_note']}"
                return


def load(path: Path):
    return json.loads(path.read_text()) if path.is_file() else None


def note(sources: list[str], filled: dict, left: list, unmapped: list) -> str:
    out = ["# Prefill note\n", "Each cell listed below was blank and now holds text from " + "; ".join(sources)
           + ". Light blue: taken from the SoA or an answer, check it. How (prompt): a grey italic prompt, to be "
           "replaced with the answer. Status was not touched. How, Who and Evidence are the columns How you do it, "
           "Who does it and Evidence.\n"]
    for sheet, rows in filled.items():
        out += [f"## {SHEETS[sheet][0]}: {len(rows)} rows prefilled\n"]
        out += [f"- {rid}: {', '.join(c[0].upper() + c[1:] for c in cols)} (from {'; '.join(src)})"
                for rid, cols, src in rows]
        out += [""]
    if left:
        out += [f"## Cells left as they were (they already had text): {len(left)}\n",
                *[f"- {sheet} {rid}: {col.capitalize()}" for sheet, rid, col in left], ""]
    if unmapped:
        out += [f"## SoA controls on no row of this questionnaire: {len(unmapped)}\n", ", ".join(unmapped)]
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(
        description="Prefill the questionnaire before people fill it, best effort: from the client's SoA if one was "
                    "read, and short prompts from its answers. Only blank How you do it, Who does it and Evidence "
                    "cells: what is taken from the SoA or an answer is shaded light blue, a prompt is grey italic; "
                    "Status never. Where the SoA fills a cell, no prompt is added.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Before it, in the run folder (an input that is not there is not used):
  1. scripts/prefill_questions.py menu, then write: the six prefill questions (every organisation).
  2. scripts/read_soa.py, if the organisation has an ISO 27001 SoA (its --help says which files it reads).
What was filled, on which row and from what, is listed in <run_dir>/prefill_note.md.
The rules (which answer nudges which row, with what text) are in data/common/prefill_rules.json.""")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>, with its questionnaire")
    run_dir = Path(ap.parse_args().run_dir)
    book = run_file(run_dir, "questionnaire")
    if not book.is_file():
        if run_dir.is_dir():
            audit.begin(audit.run_log(run_dir), "prefill", {"run_dir": str(run_dir)}).fail(
                f"[prefill] ERROR: {book} not found. Make the questionnaire first.")
        sys.exit(f"[prefill] ERROR: {book} not found. Make the questionnaire first.")
    parsed, inputs_path = run_file(run_dir, "soa_parsed"), run_file(run_dir, "prefill_answers")
    soa_doc = load(parsed)
    soa = {c["control_id"]: c for c in soa_doc["controls"]} if soa_doc else {}
    answers = {"questions": (load(inputs_path) or {}).get("answers", {}),
               "csf_intake": load(run_file(run_dir, "csf_intake")) or {}}
    ai_intake = load(run_file(run_dir, "ai_intake")) or {}
    crosswalk = json.loads((CSF_CROSSWALKS / "olir_iso27001.json").read_text())["csf_to_controls"]
    ev = audit.begin(audit.run_log(run_dir), "prefill", {"run_dir": str(run_dir)})

    wb = openpyxl.load_workbook(book)
    shade = PatternFill("solid", start_color=SHADING["color"], end_color=SHADING["color"])
    prompt = Font(**SHADING["prompt_font"])
    filled, left, seen, used_inputs = {}, [], set(), []
    cells_path = run_file(run_dir, "prefill_cells")
    cells_written = load(cells_path) or {}
    for sheet, (title, rows_file) in SHEETS.items():
        rows = load(run_file(run_dir, rows_file))
        if not rows or title not in wb.sheetnames or wb[title].sheet_state != "visible":
            continue
        used_inputs.append(run_file(run_dir, rows_file))
        subs = {r["row_id"]: r["subcategories"] for r in rows}
        ws = wb[title]
        cols = {c.value: c.column for c in ws[HEADER_ROW] if c.value}
        for n in range(HEADER_ROW + 1, ws.max_row + 1):
            rid = ws.cell(n, cols["Subcategory"]).value
            if rid not in subs:
                continue
            lines, controls, source = soa_lines(subs[rid], crosswalk, soa) if sheet == "csf" and soa else ({}, [], [])
            nudged, keys = nudge_lines(sheet, subs[rid], answers, ai_intake)
            seen |= set(controls)
            nudged = {key: more for key, more in nudged.items() if not lines.get(key)}
            lines.update(nudged)
            wrote = []
            for key, texts in lines.items():
                if not texts:
                    continue
                cell = ws.cell(n, cols[COLUMNS[key]])
                if cell.value not in (None, ""):
                    left.append((title, rid, key))
                    continue
                cell.value = cell_text(key, texts)
                cells_written.setdefault(title, {}).setdefault(rid, {})[COLUMNS[key]] = cell.value
                if key == "how" and key in nudged:
                    cell.font = prompt
                    wrote.append("how (prompt)")
                else:
                    cell.fill = shade
                    wrote.append(key)
            if wrote:
                answered = [f"your answers: {', '.join(keys)}"] if keys and nudged else []
                filled.setdefault(sheet, []).append((rid, wrote, source + answered))
    if filled:
        readme_line(wb)
        wb.save(book)
        cells_path.write_text(json.dumps(cells_written, indent=1, ensure_ascii=False))
    sources = ([f"the SoA `{soa_doc.get('source', parsed.name)}` (see soa_read_note.md)"] if soa_doc else []) + \
              ["your answers (intake, prefill questions)"]
    unmapped = [short(c) for c in sorted((c for c in soa if c.startswith(ANNEX)), key=number) if short(c) not in seen]
    note_path = run_file(run_dir, "prefill_note")
    note_path.write_text(note(sources, filled, left, unmapped))
    cells = sum(len(w) for rows in filled.values() for _, w, _ in rows)
    per_sheet = ", ".join(f"{SHEETS[s][0].removesuffix(' Questionnaire')} {len(r)}" for s, r in filled.items())
    detail = (f"rows prefilled: {per_sheet}; {cells} cells" if filled else "nothing prefilled") + \
        (f"; {len(left)} cells already had text" if left else "" if filled or soa else
         " (no SoA read, and no answer covers a row)")
    ev.finish(inputs=[p for p in (parsed, inputs_path) if p.is_file()] + used_inputs,
              outputs=[book, note_path] + ([cells_path] if filled else []), detail=detail)
    print(f"[prefill] {detail} → {book.name}. Check: {note_path}")


if __name__ == "__main__":
    main()
