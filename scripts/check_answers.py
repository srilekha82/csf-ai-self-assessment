"""
Merges the copies teams filled, if given (merge_answers.py), then checks the questionnaire for what is missing or invalid, and lists it per team for one more round.

Why:       Status is the level Stage 2 scores; a row with no Status, a level with nothing behind it, or a value typed
           past the drop-down cannot be scored. Listing them per team lets the coordinator send each its rows.
Called by: /score (its first step), or from the shell
Input:     the filled workbook (default <run_dir>/questionnaire_<Org>.xlsx), or the copies teams filled, merged
           first into <run_dir>/questionnaire_<Org>_merged.xlsx (merge_answers.py, with merge_note.md); its CSF, AI RMF and External AI sheets
           that are shown; the rules and texts (data/common/questionnaire_text.json follow_up, status_values,
           impact_columns; the prompt marker, data/common/prefill_rules.json shading.prompt_starts)
Output:    <run_dir>/follow_up.md: per team (the first in Suggested team), each row's id and its problems. Never the
           answers. The workbook is not changed. When every Status is filled and valid, a copy of it as
           <run_dir>/filled_questionnaire_<Org>.xlsx, the only workbook scoring reads; otherwise that copy is removed.

Usage: .venv/bin/python ./scripts/check_answers.py <run_dir> [<copy.xlsx> ...]      (copies: merged, then checked)
       .venv/bin/python ./scripts/check_answers.py <run_dir> --xlsx PATH             (one workbook elsewhere)

Problems: Status blank; Status or an impact cell not a drop-down value; Status in follow_up.needs_how with no How you
do it; Status in follow_up.needs_evidence with no Evidence; Not applicable with no reason in How you do it. A How cell
holding only prefill prompts (lines starting with a prompt marker) counts as blank.

The AI usage sheet (shown when the inventory question is asked), for a client with AI (scoring_rules.json
priority.ai_systems_when): no usage listed; areas ticked in the intake with no usage in them; a usage with no Area, an
impact left blank (scored as Medium) or a typed value. Listed in follow_up.md under the sheet's own heading; they never
stop scoring (decided by the user 2026-12-14). A workbook with the legacy AI systems sheet is checked only for being empty.

Exit 1, writing nothing, if the workbook is missing or its hidden Run sheet names another run folder.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_SYSTEMS_SHEET, QUESTIONNAIRE_LAYOUT, PREFILL_RULES, QUESTIONNAIRE_TEXT, SCORING_RULES,  # noqa: E402
                    run_file)
from merge_answers import merge  # noqa: E402
import audit  # noqa: E402

TEXT = json.loads(QUESTIONNAIRE_TEXT.read_text())
RULES, PROBLEMS = TEXT["follow_up"], TEXT["follow_up"]["problems"]
PROMPTS = tuple(json.loads(PREFILL_RULES.read_text())["shading"]["prompt_starts"])
SHEETS = tuple(QUESTIONNAIRE_LAYOUT["sheets"].values())
HEADER_ROW, RUN_SHEET, NA = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["run_sheet"], QUESTIONNAIRE_LAYOUT["not_applicable"]
STATUS, HOW, TEAM, EVIDENCE = (QUESTIONNAIRE_LAYOUT["columns"][k] for k in ("status", "how", "team", "evidence"))
IMPACTS = [f"{name} impact (Yes/No)" for name in TEXT["impact_columns"].values()]


def text(value) -> str:
    return str(value).strip() if value is not None else ""


def answered(how) -> bool:
    """How you do it holds more than the prefill's prompts."""
    return any(line.strip() and not line.strip().startswith(PROMPTS) for line in text(how).splitlines())


def problems(row: dict) -> list[str]:
    status = text(row.get(STATUS))
    found = []
    if not status:
        found.append(PROBLEMS["not_answered"])
    elif status not in TEXT["status_values"]:
        found.append(f"{PROBLEMS['invalid']} (Status).")
    bad = [c.split(" impact")[0] for c in IMPACTS if text(row.get(c)).lower() not in ("", "yes", "no")]
    if bad:
        found.append(f"{PROBLEMS['invalid']} ({', '.join(bad)} impact: Yes or No).")
    if status in RULES["needs_how"] and not answered(row.get(HOW)):
        found.append(PROBLEMS["no_how"])
    if status in RULES["needs_evidence"] and not text(row.get(EVIDENCE)):
        found.append(PROBLEMS["no_evidence"])
    if status == NA and not answered(row.get(HOW)):
        found.append(PROBLEMS["no_reason"])
    return found


def check(wb) -> tuple[int, int, dict]:
    """(rows checked, rows whose Status is blank or invalid, {team: [(sheet, row id, problems)]})."""
    total, unscorable, follow = 0, 0, {}
    for title in SHEETS:
        if title not in wb.sheetnames or wb[title].sheet_state != "visible":
            continue
        ws = wb[title]
        cols = [c.value for c in ws[HEADER_ROW]]
        for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
            row = dict(zip(cols, values))
            if not text(row.get("Subcategory")):
                continue
            total += 1
            unscorable += text(row.get(STATUS)) not in TEXT["status_values"]
            if found := problems(row):
                team = text(row.get(TEAM)).split(",")[0].strip() or "No suggested team"
                follow.setdefault(team, []).append((title.removesuffix(" Questionnaire"), row["Subcategory"], found))
    return total, unscorable, follow


def check_usage(wb, ai_intake: dict) -> list[str]:
    """The AI usage sheet's problems (the module header), as lines for follow_up.md; [] when it is not asked."""
    if ai_intake.get("ai_in_use") not in json.loads(SCORING_RULES.read_text())["priority"]["ai_systems_when"]:
        return []
    inv, texts = json.loads(AI_SYSTEMS_SHEET.read_text()), TEXT["follow_up"]["usage"]
    legacy = inv.get("legacy", {})
    title = inv["sheet"] if inv["sheet"] in wb.sheetnames else legacy.get("sheet")
    if title not in wb.sheetnames or wb[title].sheet_state != "visible":
        return []
    ws = wb[title]
    cols = [c.value for c in next(ws.iter_rows(min_row=HEADER_ROW, max_row=HEADER_ROW))]
    name_col = inv["usage_column"] if title == inv["sheet"] else legacy["system_column"]
    rows = [dict(zip(cols, values)) for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True)]
    rows = [r for r in rows if text(r.get(name_col)) and not text(r.get(name_col)).startswith("Example")]
    if not rows:
        return [texts["empty"]]
    if title != inv["sheet"]:
        return []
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
    missing = [inv["areas"][a] for a in inv["areas"] if a in ai_intake.get("ai_areas", []) and a not in seen]
    if missing:
        out.insert(0, texts["no_usage_in_area"].format(areas=", ".join(missing)))
    return out


def note(book: Path, total: int, follow: dict, usage: list[str] | None = None) -> str:
    out = [f"# Follow-up: {book.name}\n",
           f"{total} rows checked, {sum(map(len, follow.values()))} to follow up. Each team's section lists its rows "
           "(by the first team in Suggested team): send it to the team, then check again.\n"]
    if usage:
        texts = TEXT["follow_up"]["usage"]
        out += [f"## {texts['title']}: {len(usage)} to check\n", texts["intro"] + "\n", *[f"- {x}" for x in usage], ""]
    for team in sorted(follow):
        out += [f"## {team}: {len(follow[team])} rows\n", *[f"- {sheet} {rid}: {' '.join(found)}"
                                                           for sheet, rid, found in follow[team]], ""]
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description="Merge the copies teams filled, if given, then check the questionnaire and "
                                             "list, per team, the rows to follow up (<run_dir>/follow_up.md). The "
                                             "workbook is not changed.")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>")
    ap.add_argument("copies", nargs="*", type=Path, help="the copies teams filled, to merge first")
    ap.add_argument("--xlsx", type=Path, help="the filled workbook, if not the run folder's questionnaire (no copies)")
    args = ap.parse_args()
    if args.copies and args.xlsx:
        ap.error("give the copies or --xlsx, not both")
    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        sys.exit(f"[check_answers] ERROR: {run_dir} is not a folder.")
    book = merge(run_dir, args.copies) if args.copies else args.xlsx or run_file(run_dir, "questionnaire")
    ev = audit.begin(audit.run_log(run_dir), "check_answers", {"run_dir": str(run_dir), "xlsx": str(book)})
    if not book.is_file():
        ev.fail(f"[check_answers] ERROR: {book} not found.")
    wb = openpyxl.load_workbook(book, read_only=True)
    run = dict(r[:2] for r in wb[RUN_SHEET].iter_rows(values_only=True)) if RUN_SHEET in wb.sheetnames else {}
    if run.get("run_folder") != run_dir.name:
        ev.fail(f"[check_answers] ERROR: {book.name} is not this run's questionnaire (its Run sheet names "
                f"{run.get('run_folder')!r}, not {run_dir.name!r}). Nothing written.")
    total, unscorable, follow = check(wb)
    usage = check_usage(wb, json.loads(run_file(run_dir, "ai_intake").read_text())
                        if run_file(run_dir, "ai_intake").is_file() else {})
    counts = {}
    for rows in follow.values():
        for _, _, found in rows:
            for f in found:
                key = f.split(":")[0]
                counts[key] = counts.get(key, 0) + 1
    out = run_file(run_dir, "follow_up")
    out.write_text(note(book, total, follow, usage))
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
