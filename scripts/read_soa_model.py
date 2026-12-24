"""
Reads the organisation's ISO 27001 SoA with the packaged local model, whatever its layout: prepares the questions, then
checks the replies and copies the SoA's own words into soa_parsed.json. Used when a local model is set; without one,
read_soa.py reads the SoA by its column names.

Why:       SoAs come in any layout and language, and keeping column names and word lists for all of them in code does
           not work. The model says where each attribute is (DESIGN_RULES.md, Two kinds of use, job 1). This script
           does the rest by fixed rules: it finds the control IDs, copies the text as written, never translates a
           status, and drops any words the file does not hold.
Called by: run.py (its SoA step: --prepare, local_model.py ask, --record), model_exam.py (imported)
Input:     the SoA file (.xlsx, .xlsm, .csv, .docx, or .pdf with real text); data/common/reading_rules.json soa (the
           attributes, reading.py); data/common/prefill_rules.json soa_model_texts; the ISO 27001:2022 controls
           (read_soa.py); with --record, <run_dir>/work/soa_replies.json (local_model.py)
Output:    --prepare: <run_dir>/work/soa_questions.json, and an earlier read is removed; no questions when the SoA is our
           template (read_soa.py reads it exactly) or cannot be read (the note says why)
           --record: <run_dir>/inputs/soa_original.<ext> (a copy), <run_dir>/soa_parsed.json (one entry per control:
           as_written holds the SoA's words on whether it applies and its status, each under the SoA's own header) and
           <run_dir>/soa_read_note.md (what was found, what was not, what was left out); the work files are removed

Usage: .venv/bin/python ./scripts/read_soa_model.py <run_dir> <soa file> --prepare
       .venv/bin/python ./scripts/read_soa_model.py <run_dir> <soa file> --record

Tables: the control column is the one whose cells are ISO 27001:2022 control IDs; the model is asked once per other
column what it holds, seeing its header, a few values and any text beside the table (a legend). Several columns may
hold one attribute (tick columns); all are copied.
Running text, only when no table has control IDs: the text is cut into passages at the control IDs, and the model is
asked per control for the words on each attribute.

Exit 0 with "not read" (writing only the note) when nothing could be read. Exit 1, writing nothing, if the run folder,
the file or, with --record, the replies are missing.
"""

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import PREFILL_RULES, read_json, run_file  # noqa: E402
import audit  # noqa: E402
import read_soa as RS  # noqa: E402
import reading  # noqa: E402

T = json.loads(PREFILL_RULES.read_text(encoding="utf-8"))["soa_model_texts"]
ATTRIBUTES = reading.SOA["attributes"]
AS_WRITTEN = ("applicable", "status")      # shown under the SoA's own header; the rest are plain text
NEAR_LENGTH, PASSAGE_LENGTH, HEADER_LENGTH = 500, 1500, 60
START_ID = re.compile(r"^\W*(?:(?:annex|control|clause)\s+)*(?:A\.?\s*)?([5-8]\.\d{1,2})(?![.\d])", re.IGNORECASE)
MARKED_ID = re.compile(r"(?:\bA\.?\s?|\bcontrols?\s+(?:A\.?\s*)?)([5-8]\.\d{1,2})(?![.\d])", re.IGNORECASE)


def text(value) -> str:
    return re.sub(r"\s+", " ", str(value)).strip() if value is not None else ""


# ── Opening the file ────────────────────────────────────────────────────────

def pdf_content(path: Path) -> tuple[list, list[str]]:
    """(tables, lines of text) of a PDF. A table that goes on over the page, with as many columns, is one table."""
    import pdfplumber                                    # only needed for PDFs
    tables, lines = [], []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            for rows in page.extract_tables():
                if tables and rows and tables[-1] and len(rows[0]) == len(tables[-1][0]):
                    tables[-1].extend(rows[1:] if rows[0] == tables[-1][0] else rows)
                elif rows:
                    tables.append(rows)
            lines += (page.extract_text() or "").splitlines()
    return [(T["pdf_table"].format(n=n), rows) for n, rows in enumerate(tables, 1)], lines


def content(path: Path) -> tuple[list, list[str], bool]:
    """(tables, paragraphs or lines of text, whether the text is lines cut by the page width)."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return (*pdf_content(path), True)
    tables = RS.TABLE_READERS[suffix](path)
    if suffix == ".docx":
        import docx
        return tables, [p.text for p in docx.Document(str(path)).paragraphs], False
    return tables, [], False


FORMATS = [*RS.TABLE_READERS, ".pdf"]


# ── Finding the controls (a script: an ID is on the ISO list or it is not) ──

@dataclass
class Table:
    name: str
    rows: list
    header: int | None     # the header row's index
    first: int             # the first row with a control ID
    id_col: int
    near: str              # text above and below the table, such as a legend

    def head(self, col: int) -> str:
        row = self.rows[self.header] if self.header is not None else []
        return text(row[col]) if col < len(row) else ""

    def values(self, col: int) -> list[str]:
        return [v for row in self.rows[self.first:] if col < len(row) and (v := text(row[col])) and
                RS.read_id(row[self.id_col] if self.id_col < len(row) else None, *IDS)[0]]

    def columns(self) -> list[int]:
        width = max(len(r) for r in self.rows)
        return [c for c in range(width) if c != self.id_col and self.values(c)]


IDS = (set(RS.annex_a_ids()), RS.clause_ids())


def find_table(name: str, rows: list) -> Table | None:
    """The table with its control column (the one with the most control IDs, at least half of its cells) and its header
    row (the last row above the first control with two different cells); None when no column holds control IDs."""
    best = None
    for c in range(max((len(r) for r in rows), default=0)):
        cells = [(i, r[c]) for i, r in enumerate(rows) if c < len(r) and text(r[c])]
        ids = [i for i, v in cells if RS.read_id(v, *IDS)[0]]
        below = [i for i, _ in cells if ids and i >= ids[0]]
        if ids and len(ids) * 2 >= len(below) and (best is None or len(ids) > best[0]):
            best = (len(ids), c, ids[0], ids[-1])
    if not best:
        return None
    _, col, first, last = best
    different = lambda r: len({text(v) for v in r if text(v)}) >= 2  # noqa: E731
    header = next((i for i in range(first - 1, -1, -1) if different(rows[i])), None)
    beside = [v for i, r in enumerate(rows) if i < first and i != header or i > last for v in map(text, r) if v]
    return Table(name, rows, header, first, col, " ".join(dict.fromkeys(beside))[:NEAR_LENGTH])


def passages(lines: list[str], cut_lines: bool) -> list[tuple[str, str]]:
    """[(control id, passage)] of running text: a passage starts at a line that starts with a control ID or, in
    paragraphs, names one (A.5.15, control 5.15), and runs to the next. One passage may name several controls. In lines
    cut by the page width only an ID at the start of a line starts one, since a sentence may wrap before an ID."""
    blocks = []
    for line in filter(None, map(text, lines)):
        start = START_ID.match(line)
        ids = [start.group(1)] if start else [] if cut_lines else MARKED_ID.findall(line)
        ids = [cid for i in dict.fromkeys(ids) if (cid := RS.control_id(i, *IDS))]
        if ids:
            blocks.append((ids, line))
        elif blocks and len(blocks[-1][1]) + len(line) < PASSAGE_LENGTH:
            blocks[-1] = (blocks[-1][0], f"{blocks[-1][1]} {line}")
    return [(cid, block[:PASSAGE_LENGTH]) for ids, block in blocks for cid in ids]


def short(control_id: str) -> str:
    return control_id.replace("Annex A Controls: ", "A.").replace("Mandatory Clause: ", "")


def column_questions(table: Table, model: str) -> dict:
    """{column: question}"""
    return {c: reading.column_question(table.head(c), table.values(c), table.near, model) for c in table.columns()}


def plan(tables: list, lines: list[str], cut_lines: bool, model: str) -> tuple[list, list]:
    """([(table, {column: question})], [(control id, passage, question)]): everything to ask about one SoA. The same
    file always gives the same questions, so --record finds each reply by its question's id."""
    found = [t for name, rows in tables if (t := find_table(name, rows))]
    if found:
        return [(t, column_questions(t, model)) for t in found], []
    return [], [(cid, p, reading.passage_question(short(cid), p, model)) for cid, p in passages(lines, cut_lines)]


# ── The replies become controls ─────────────────────────────────────────────

def given(attribute: str, words: str) -> bool:
    """Whether a cell says something: "-" does not; a tick says something on applicability and status only."""
    return bool(re.search(r"\w", words)) or (attribute in AS_WRITTEN and not re.fullmatch(r"[-–—.\s/]*", words))


def entry(control_id: str, where: str, raw: str, found: dict) -> dict:
    """One control as prefill.py and score.py read it. found: {attribute: [(the SoA's header or our label, words)]}.
    applicable and status stay None: the SoA's words are not translated."""
    plain = {k: "\n".join(w for _, w in found.get(k, [])) or None for k in ("reason", "how", "owner", "evidence")}
    return {"control_id": control_id, "where": where, "control_raw": raw, "applicable": None, "status": None,
            "as_written": [{"attribute": k, "header": h, "words": w} for k in AS_WRITTEN for h, w in found.get(k, [])], **plain}


def table_controls(table: Table, holds: dict) -> tuple[list[dict], list[str]]:
    """(controls, rows left out with why) of one table. holds: {column: attribute}."""
    out, skipped = [], []
    for i, row in enumerate(table.rows[table.first:], table.first + 1):
        raw = row[table.id_col] if table.id_col < len(row) else None
        where = RS.T["row"].format(table=table.name, row=i)
        cid, problem = RS.read_id(raw, *IDS)
        if not cid:
            if problem and len({text(v) for v in row if text(v)}) > 2 and row != (
                    table.rows[table.header] if table.header is not None else None):     # not a section heading
                skipped.append(RS.T["skipped"].format(where=where, problem=problem))
            continue
        found = {}
        for c, attribute in holds.items():
            words = text(row[c]) if c < len(row) else ""
            if given(attribute, words):
                header = table.head(c)[:HEADER_LENGTH] or ATTRIBUTES[attribute]["label"]
                found.setdefault(attribute, []).append((header, str(row[c]).strip() if attribute not in AS_WRITTEN else words))
        if found:
            out.append(entry(cid, where, text(raw), found))
    return out, skipped


def controls_of(tables: list, texts: list, replies: dict) -> tuple[list[dict], list[str], list[str], int]:
    """(controls, left out with why, how it was read, questions with no reply)."""
    controls, skipped, layout, unanswered, seen = [], [], [], 0, set()

    def keep(entries: list[dict], twice: bool) -> None:
        for e in entries:
            if e["control_id"] not in seen:
                seen.add(e["control_id"])
                controls.append(e)
            elif twice:
                skipped.append(RS.T["listed_twice"].format(where=e["where"], control=e["control_id"].split(": ")[1]))

    for table, questions in tables:
        holds = {c: a for c, q in questions.items() if (a := reading.column_reply(replies.get(q["id"])))}
        unanswered += sum(replies.get(q["id"]) is None for q in questions.values())
        found, left = table_controls(table, holds)
        layout.append(T["table"].format(table=table.name, columns=", ".join(
            T["column"].format(label=ATTRIBUTES[a]["label"], header=table.head(c) or c + 1) for c, a in holds.items()) or T["none"]))
        others = [table.head(c) or str(c + 1) for c in questions if c not in holds]
        if others:
            layout.append(T["not_used"].format(table=table.name, columns=", ".join(others)))
        skipped += left
        keep(found, True)
    for cid, passage, q in texts:
        reply = replies.get(q["id"])
        unanswered += reply is None
        words = reading.passage_reply(reply, passage)
        if words:
            keep([entry(cid, T["passage"].format(control=short(cid)), short(cid),
                        {k: [(ATTRIBUTES[k]["label"], w)] for k, w in words.items() if given(k, w)})], False)
    if texts:
        layout.append(T["text"].format(count=len(texts)))
    return controls, skipped, layout, unanswered


def note(name: str, controls: list, skipped: list, layout: list, unanswered: int, problem: str = "") -> str:
    """soa_read_note.md: what was found, what was not and what was left out (prefill_rules.json soa_model_texts)."""
    n = T["note"]
    out = [n["title"].format(file=name), ""]
    if not controls:
        return "\n".join([*out, n["not_read"].format(problem=problem), *[f"- {x}" for x in [*layout, *skipped]], ""])
    out += [n["intro"], "", *[f"- {x}" for x in layout], "", n["found"].format(count=len(controls))]
    for k, a in ATTRIBUTES.items():
        has = sum(1 for c in controls if (c[k] if k not in AS_WRITTEN else
                                          any(w["attribute"] == k for w in c["as_written"])))
        out.append(n["attribute"].format(label=a["label"], count=has, missing=len(controls) - has))
    listed = {c["control_id"] for c in controls}
    missing = [c.split(": ")[1] for c in RS.annex_a_ids() if c not in listed]
    out.append(n["missing"].format(count=len(missing), controls=", ".join(missing) or T["none"]))
    if unanswered:
        out += ["", n["unanswered"].format(count=unanswered)]
    if skipped:
        out += ["", n["skipped"], *[f"- {x}" for x in skipped]]
    return "\n".join([*out, ""])


# ── Commands ────────────────────────────────────────────────────────────────

def is_template(tables: list) -> bool:
    """Our SoA template: its sheet name and headers, word for word."""
    heads = list(RS.RULES["columns"].values())
    title = RS.T["tables"]["sheet"].format(title=RS.RULES["sheet"])
    return any(name == title and any([text(v) for v in r[:len(heads)]] == heads for r in rows[:RS.HEADER_ROWS])
               for name, rows in tables)


def open_soa(path: Path) -> tuple[tuple | None, str]:
    """((tables, lines, cut_lines), "") or (None, why not)."""
    if path.suffix.lower() not in FORMATS:
        return None, T["format_not_read"].format(suffix=path.suffix or RS.T["no_extension"], formats=", ".join(FORMATS))
    try:
        return content(path), ""
    except Exception as e:  # noqa: BLE001 - a file that cannot be opened means no prefill, never a crash
        return None, RS.T["cannot_open"].format(error=type(e).__name__)


def write_not_read(ev, run_dir: Path, soa: Path, problem: str, skipped=(), layout=()) -> None:
    path = run_file(run_dir, "soa_read_note")
    path.write_text(note(soa.name, [], list(skipped), list(layout), 0, problem), encoding="utf-8")
    run_file(run_dir, "soa_parsed").unlink(missing_ok=True)      # an old read must not prefill this run
    ev.finish(inputs=[soa], outputs=[path], detail=f"not read: {problem}")
    print(f"[read_soa_model] not read, no SoA prefill: {problem} Note: {path}")


def main():
    ap = argparse.ArgumentParser(description="Read an ISO 27001 SoA of any layout with the packaged local model: "
                                             "prepare its questions, then check and store its replies.",
                                 epilog=f"Formats: {', '.join(FORMATS)} (a PDF with real text, not a scan).")
    ap.add_argument("run_dir", type=Path, help="the run folder, runs/<Org>_<date>")
    ap.add_argument("soa_file", type=Path, help="the SoA file")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true", help="write the questions for local_model.py")
    mode.add_argument("--record", action="store_true", help="check the replies and store what the SoA says")
    args = ap.parse_args()
    run_dir, soa = args.run_dir, args.soa_file
    if not run_dir.is_dir():
        sys.exit(f"[read_soa_model] ERROR: run folder {run_dir} not found.")
    ev = audit.begin(audit.log_in(run_dir), "read_soa_prepare" if args.prepare else "read_soa",
                     {"run_dir": str(run_dir), "soa": soa.name})
    questions, replies = run_file(run_dir, "soa_questions"), run_file(run_dir, "soa_replies")
    if not soa.is_file():
        ev.fail(f"[read_soa_model] ERROR: {soa} not found.")
    if args.prepare:
        for old in (questions, replies, run_file(run_dir, "soa_read_note"), run_file(run_dir, "soa_parsed")):
            old.unlink(missing_ok=True)                 # a new read starts afresh
    elif not replies.is_file():
        ev.fail(f"[read_soa_model] ERROR: {replies} not found: run local_model.py ask {run_dir} soa first.")
    opened, problem = open_soa(soa)
    if not opened:
        write_not_read(ev, run_dir, soa, problem)
        return
    if args.prepare and is_template(opened[0]):
        ev.finish(inputs=[soa], detail="our SoA template: no model needed")
        print("[read_soa_model] our SoA template: read_soa.py reads it, no model needed")
        return
    stored = {} if args.prepare else read_json(replies)
    tables, texts = plan(*opened, reading.model_name() if args.prepare else stored["model"])
    if not tables and not texts:
        has_text = any(text(v) for _, rows in opened[0] for r in rows for v in r) or any(map(str.strip, opened[1]))
        write_not_read(ev, run_dir, soa, T["no_control"] if has_text else T["no_text"])
        return
    if args.prepare:
        asked = {q["id"]: q for q in [*(q for _, qs in tables for q in qs.values()), *(q for _, _, q in texts)]}
        questions.parent.mkdir(exist_ok=True)
        questions.write_text(json.dumps({"questions": list(asked.values())}, indent=1, ensure_ascii=False) + "\n",
                             encoding="utf-8")
        ev.finish(inputs=[soa], outputs=[questions], detail=f"{len(asked)} questions")
        print(f"[read_soa_model] {len(asked)} questions for the local model")
        return
    controls, skipped, layout, unanswered = controls_of(tables, texts, stored["replies"])
    if not controls:
        write_not_read(ev, run_dir, soa, T["nothing_found"], skipped, layout)
    else:
        (run_dir / "inputs").mkdir(exist_ok=True)
        shutil.copy2(soa, run_dir / "inputs" / f"soa_original{soa.suffix.lower()}")
        parsed, note_path = run_file(run_dir, "soa_parsed"), run_file(run_dir, "soa_read_note")
        parsed.write_text(json.dumps({"source": soa.name, "layout": "; ".join(layout), "model": stored["model"],
                                      "controls": controls}, indent=2, ensure_ascii=False), encoding="utf-8")
        note_path.write_text(note(soa.name, controls, skipped, layout, unanswered), encoding="utf-8")
        detail = f"{len(controls)} controls read with the local model, {len(skipped)} rows left out" + \
            (f", {unanswered} questions not answered" if unanswered else "")
        ev.finish(inputs=[soa, replies], outputs=[parsed, note_path], detail=detail)
        print(f"[read_soa_model] {detail} → {parsed}. Check: {note_path}")
    questions.unlink(missing_ok=True)
    replies.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
