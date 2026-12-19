"""
Checks the filled questionnaire for what is missing or invalid, and lists it per team for one more round.

Why:       Status is the level Stage 2 scores; a row with no Status, a level with nothing behind it, or a value typed
           past the drop-down cannot be scored as claimed. Listing them per team lets the coordinator send each its
           rows (or one person finish them).
Called by: /score (its first step), or from the shell
Input:     the filled workbook (default <run_dir>/questionnaire_<Org>.xlsx; if teams filled separate copies, a person
           combines them into one workbook first): its question sheets that are shown, its Documents and AI usage
           sheets; <run_dir>/priority_intake.json and the rows files (the rows answered with their category whose
           priority rose); the rules (answers.py: questionnaire_layout.json, scoring_rules.json effective_cells and
           evidence_lowering) and the texts (data/common/answer_check.json)
Output:    <run_dir>/follow_up.md: per team (the first in Suggested team), each row's id and its problems. Never the
           answers. The workbook is not changed. When every required Status is filled and valid, a copy of it as
           <run_dir>/filled_questionnaire_<Org>.xlsx, the only workbook scoring reads; otherwise that copy is removed.

Usage: .venv/bin/python ./scripts/check_answers.py <run_dir>
       .venv/bin/python ./scripts/check_answers.py <run_dir> --xlsx PATH             (the workbook elsewhere)

Problems, on the cells a line is rated on (answers.py: a blank quick line takes its category's answer):
  - Status blank on a category row, full row, short row or External AI row (a blank quick line is fine); a Status,
    Done by or How often not from its drop-down;
  - what the claimed level needs and lacks (evidence_lowering): Done by and How often, and What you do on a row with
    numbered points, from 2; a document from 2; a record, Who does it and a set schedule from 3. "No set schedule" is
    listed as counting as 2;
  - What you do naming a number that is not a point of the row; an ID in Evidence not on the Documents sheet, or
    marked No in Have it?; Not applicable with no reason in the Note;
  - where the level lacks a document or a record: a cited ID of the client's own with no Kind, and text in Evidence
    besides IDs (only IDs count: add it to the Documents sheet as the client's own document and cite its ID);
  - a quick line rated higher than its category without its own cells (raised_line);
  - a quick line whose priority, with the AI usage sheet, is now High or Critical when it was not from the intake
    (rose; the same method as score.py, which writes priority_scored.json).
  - a Row kind (hidden column) blank or not one of questionnaire_layout.json row_kinds labels, or a quick line whose
    category row (found by category id, wherever it is on the sheet) is missing.
Only these last two, a blank or invalid Status on a required line, or an invalid one on a quick line, stop scoring.

The AI usage sheet (shown when the inventory question is asked), for a client with AI (scoring_rules.json
ai_usage_limits when_ai_in_use): no usage listed; areas ticked in the intake with no usage in them (for AI used
without approval, answer_check.json unapproved_areas, only a request to list any known: it often cannot be); a usage
with no Area, an impact left blank (it sets no limit on that impact) or a typed value. A starter row left without a
name counts as nothing listed. Listed in follow_up.md under the sheet's own heading; they never stop scoring (decided
by the user 2026-12-14).

Exit 1, writing nothing, if the workbook is missing or its hidden Run sheet names another run folder.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import ANSWER_CHECK, AI_USAGE_RULES, QUESTIONNAIRE_LAYOUT, SCORING_RULES, ai_usage_sheet, run_file  # noqa: E402
import answers as A  # noqa: E402
import audit  # noqa: E402
from cells import run_folder, text  # noqa: E402,F401  (score.py imports text from here)
import priority as P  # noqa: E402

TEXT = json.loads(ANSWER_CHECK.read_text(encoding="utf-8"))
PROBLEMS = TEXT["problems"]
SHEETS = {k: QUESTIONNAIRE_LAYOUT["sheets"][k] for k in ("csf", "ai", "external")}
HEADER_ROW, RUN_SHEET, NA = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["run_sheet"], QUESTIONNAIRE_LAYOUT["not_applicable"]
COL = QUESTIONNAIRE_LAYOUT["columns"]
LISTS = {COL["status"]: QUESTIONNAIRE_LAYOUT["status_values"], COL["done_by"]: list(QUESTIONNAIRE_LAYOUT["done_by"].values()),
         COL["how_often"]: list(QUESTIONNAIRE_LAYOUT["how_often"].values())}
MESSAGE = {"no_process": "no_how", "no_evidence": "no_evidence", "no_record": "no_record", "no_owner": "no_owner",
           "no_schedule": "no_schedule"}


def problems(line: dict, docs: dict, scoring: dict) -> list[str]:
    """One line's problems, as follow_up.md lines (answer_check.json problems)."""
    found = []
    if line["kind"] is None:
        return [PROBLEMS["unknown_kind"]]
    if line["kind"] == "quick" and line["header"] is None:
        return [PROBLEMS["no_category_row"]]
    status = line["cells"]["status"]
    if not status:
        return [PROBLEMS["not_answered"]] if line["kind"] in A.REQUIRED else []
    bad = [h for h, values in LISTS.items() if text(line["values"].get(h)) and text(line["values"].get(h)) not in values]
    if bad:
        found.append(f"{PROBLEMS['invalid']} ({', '.join(bad)}).")
    if line["kind"] == "quick" and not A.raised(line):
        return found                     # rated the same or lower: its category row carries the rest
    cells, _ = A.effective(line, scoring)
    if cells["status"] == NA:
        return found + ([] if cells["note"] else [PROBLEMS["no_reason"]])
    result = A.check(line, cells, docs, scoring)
    found += [PROBLEMS[MESSAGE[k]] for k in result["missing"] if k in MESSAGE]
    if line["points"] and A.bad_points(cells["what_you_do"], line["points"]):
        found.append(PROBLEMS["bad_points"].format(value=cells["what_you_do"]))
    ev = result["evidence"]
    if ev and ev["unknown"]:
        found.append(PROBLEMS["unknown_document"].format(ids=", ".join(ev["unknown"])))
    if ev and ev["not_held"]:
        found.append(PROBLEMS["document_not_held"].format(ids=", ".join(ev["not_held"])))
    short = {"no_evidence", "no_record"} & set(result["missing"])
    if ev and short and ev["no_kind"]:
        found.append(PROBLEMS["document_no_kind"].format(ids=", ".join(ev["no_kind"])))
    if ev and short and ev["free_text"]:
        found.append(PROBLEMS["free_text_not_counted"].format(own_prefix=QUESTIONNAIRE_LAYOUT["documents"]["own_prefix"]))
    if A.raised(line) and result["missing"]:
        found.insert(0, PROBLEMS["raised_line"])
    return found


def scorable(line: dict) -> bool:
    """A required line needs a valid Status; a quick line may be blank, but not invalid. A line with a blank or
    unknown Row kind, or a quick line whose category row is not on the sheet, cannot be scored."""
    if line["kind"] is None or (line["kind"] == "quick" and line["header"] is None):
        return False
    status = line["cells"]["status"]
    if not status:
        return line["kind"] not in A.REQUIRED
    return status in QUESTIONNAIRE_LAYOUT["status_values"]


def check(wb, rose: dict | None = None) -> tuple[int, int, dict]:
    """(lines checked, lines that stop scoring, {team: [(sheet, row id, problems)]}). rose: {row id: problem line}."""
    scoring, docs = A.rules(), A.documents_sheet(wb)
    total, unscorable, follow = 0, 0, {}
    for title in SHEETS.values():
        for line in A.read_lines(wb, title):
            total += 1
            unscorable += not scorable(line)
            found = problems(line, docs, scoring) + ([rose[line["id"]]] if rose and line["id"] in rose else [])
            if found:
                team = text(line["values"].get(COL["team"])).split(",")[0].strip() or "No suggested team"
                follow.setdefault(team, []).append((title.removesuffix(" Questionnaire"), line["id"], found))
    return total, unscorable, follow


def rose_lines(run_dir: Path, wb) -> dict:
    """{row id: problem line} for the quick lines whose priority with the AI usage sheet is High or Critical when it
    was not from the intake (priority_intake.json); {} without that file or a complete intake."""
    before = (json.loads(run_file(run_dir, "priority_intake").read_text(encoding="utf-8"))
              if run_file(run_dir, "priority_intake").is_file() else {}).get("outcomes")
    files = [run_file(run_dir, k) for k in ("csf_intake", "ai_intake")]
    if not before or not all(f.is_file() for f in files):
        return {}
    pr = P.load()
    answers = P.answers_of(*(json.loads(f.read_text(encoding="utf-8")) for f in files))
    if P.missing_answers(answers, pr):
        return {}
    client = P.Client(answers, A.read_usages(wb, pr["sheet"]), pr)
    subs = {r["row_id"]: r["subcategories"] for k in SHEETS for r in
            (json.loads(run_file(run_dir, f"{k}_rows").read_text(encoding="utf-8"))
             if run_file(run_dir, f"{k}_rows").is_file() else [])}
    levels = pr["scoring"]["priority_levels"]
    lines = [line for title in SHEETS.values() for line in A.read_lines(wb, title)]
    after, was = {}, {}
    for line in lines:
        if line["kind"] == "quick" and line["id"] in subs:
            found = [client.outcome(s) for s in subs[line["id"]]]
            after[line["id"]] = max(found, key=lambda o: o["level"])
            was[line["id"]] = {"priority": max((before.get(s, {}).get("priority", levels[0]) for s in subs[line["id"]]),
                                               key=levels.index)}
    out = {}
    for r in A.risen(lines, was, after, levels):
        because = (PROBLEMS["rose_because"]["usage"].format(usages=", ".join(r["usages"])) if r["usages"]
                   else PROBLEMS["rose_because"]["rules"])
        out[r["id"]] = PROBLEMS["rose"].format(id=r["id"], priority=r["priority"], because=because)
    return out


def check_usage(wb, ai_intake: dict) -> list[str]:
    """The AI usage sheet's problems (the module header), as lines for follow_up.md; [] when it is not asked."""
    when = json.loads(SCORING_RULES.read_text(encoding="utf-8"))["ai_usage_limits"]["when_ai_in_use"]
    if ai_intake.get("ai_in_use") != when:
        return []
    inv, texts = ai_usage_sheet(AI_USAGE_RULES), TEXT["usage"]
    title = inv["sheet"]
    if title not in wb.sheetnames or wb[title].sheet_state != "visible":
        return []
    ws = wb[title]
    cols = [c.value for c in next(ws.iter_rows(min_row=HEADER_ROW, max_row=HEADER_ROW))]
    name_col = inv["usage_column"]
    rows = [dict(zip(cols, values)) for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True)]
    rows = [r for r in rows if text(r.get(name_col)) and not text(r.get(name_col)).startswith("Example")]
    if not rows:
        return [texts["empty"]]
    out, seen = [], set()
    lists = {inv["area_column"]: list(inv["areas"].values()), inv["assets_column"]: list(inv["assets"]),
             **inv["criticality"]}
    for r in rows:
        name = text(r[name_col])
        area = text(r.get(inv["area_column"]))
        seen |= {a for a, label in inv["areas"].items() if label == area}
        if not area:
            out.append(texts["no_area"].format(name=name))
        blank = [h for h in inv["criticality"] if not text(r.get(h))]
        if blank:
            out.append(texts["blank"].format(name=name, columns=", ".join(blank)))
        bad = [h for h, values in lists.items() if text(r.get(h)) and text(r.get(h)) not in values]
        if bad:
            out.append(texts["invalid"].format(name=name, columns=", ".join(bad)))
    gaps = [a for a in inv["areas"] if a in ai_intake.get("ai_areas", []) and a not in seen]
    missing = [inv["areas"][a] for a in gaps if a not in texts["unapproved_areas"]]
    if any(a in texts["unapproved_areas"] for a in gaps):   # by its nature often unknown: asked, not a gap to fix
        out.insert(0, texts["no_usage_unapproved"])
    if missing:
        out.insert(0, texts["no_usage_in_area"].format(areas=", ".join(missing)))
    return out


def note(book: Path, total: int, follow: dict, usage: list[str] | None = None) -> str:
    out = [f"# Follow-up: {book.name}\n",
           f"{total} rows checked, {sum(map(len, follow.values()))} to follow up. Each team's section lists its rows "
           "(by the first team in Suggested team): send it to the team, then check again.\n"]
    if usage:
        texts = TEXT["usage"]
        out += [f"## {texts['title']}: {len(usage)} to check\n", texts["intro"] + "\n", *[f"- {x}" for x in usage], ""]
    for team in sorted(follow):
        out += [f"## {team}: {len(follow[team])} rows\n", *[f"- {sheet} {rid}: {' '.join(found)}"
                                                           for sheet, rid, found in follow[team]], ""]
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description="Check the filled questionnaire and list, per team, the rows to follow up "
                                             "(<run_dir>/follow_up.md). The workbook is not changed.")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>")
    ap.add_argument("--xlsx", type=Path, help="the filled workbook, if not the run folder's questionnaire")
    args = ap.parse_args()
    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        sys.exit(f"[check_answers] ERROR: {run_dir} is not a folder.")
    book = args.xlsx or run_file(run_dir, "questionnaire")
    ev = audit.begin(audit.run_log(run_dir), "check_answers", {"run_dir": str(run_dir), "xlsx": str(book)})
    if not book.is_file():
        ev.fail(f"[check_answers] ERROR: {book} not found.")
    wb = openpyxl.load_workbook(book, read_only=True)
    named = run_folder(wb, RUN_SHEET)
    if named != run_dir.name:
        ev.fail(f"[check_answers] ERROR: {book.name} is not this run's questionnaire (its Run sheet names "
                f"{named!r}, not {run_dir.name!r}). Nothing written.")
    total, unscorable, follow = check(wb, rose_lines(run_dir, wb))
    usage = check_usage(wb, json.loads(run_file(run_dir, "ai_intake").read_text(encoding="utf-8"))
                        if run_file(run_dir, "ai_intake").is_file() else {})
    counts = {}
    for rows in follow.values():
        for _, _, found in rows:
            for f in found:
                key = f.split(":")[0]
                counts[key] = counts.get(key, 0) + 1
    out = run_file(run_dir, "follow_up")
    out.write_text(note(book, total, follow, usage), encoding="utf-8")
    todo = sum(map(len, follow.values()))
    detail = f"{total} rows: {total - todo} complete, {todo} to follow up" + \
        (f" ({', '.join(f'{n} {k.lower()}' for k, n in counts.items())})" if counts else "") + \
        (f"; AI usage sheet: {len(usage)} to check" if usage else "")
    filled = run_file(run_dir, "filled_questionnaire")
    if unscorable:
        filled.unlink(missing_ok=True)
        detail += f". Not ready to score: {unscorable} rows without a valid Status"
    else:
        if book.resolve() != filled.resolve():
            shutil.copy(book, filled)
        detail += f". Ready to score: {filled.name}"
    ev.finish(inputs=[book], outputs=[out] + ([filled] if not unscorable else []), detail=detail)
    print(f"[check_answers] {detail}. List per team: {out}")


if __name__ == "__main__":
    main()
