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
           answers, but for the words that disagree with a Status, quoted so the team can find them. The workbook is not changed. When every required Status is filled and valid, a copy of it as
           <run_dir>/filled_questionnaire_<Org>.xlsx, the only workbook scoring reads; otherwise that copy is removed.
           With a local model set: with --prepare only <run_dir>/work/answer_questions.json; without it,
           <run_dir>/answer_findings.json (its replies, by question; scoring reads them too)

Usage: .venv/bin/python ./scripts/check_answers.py <run_dir>
       .venv/bin/python ./scripts/check_answers.py <run_dir> --xlsx PATH             (the workbook elsewhere)
       With a local model set, run.py check runs the three steps: --prepare, local_model.py ask <run_dir> answers, and
       this script again.

Who applies each check, and whether it is listed: data/common/reading_rules.json guardrails. The plain facts are this
script's (empty, not from the list, unknown ID); what needs reading (a document or record named in typed text, columns
that disagree) is the local model's, if one is set (answers.py). Without one only Document IDs count.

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
  - a quick line whose priority, with the AI usage sheet, is no longer one rated with its category
    (questionnaire_layout.json row_kinds group_priorities; so High or Critical) though it was from the intake
    (rose; the same method as score.py, which writes priority_scored.json).
  - a Row kind (hidden column) blank or not one of questionnaire_layout.json row_kinds labels, or a quick line whose
    category row (found by category id, wherever it is on the sheet) is missing.
Only these last two, a blank or invalid Status on a required line, or an invalid one on a quick line, stop scoring.

The AI usage sheet (shown when the inventory question is asked), for a client with AI (scoring_rules.json
ai_usage_limits when_ai_in_use): no usage listed; areas ticked in the intake with no usage in them (for AI used
without approval, answer_check.json unapproved_areas, only a request to list any known: it often cannot be); a usage
with no Area, an impact left blank (it sets no limit on that impact) or a typed value. A starter row left without a
name counts as nothing listed. Listed in follow_up.md under the sheet's own heading; they never stop scoring.

Exit 1, writing nothing, if the workbook is missing or its hidden Run sheet names another run folder.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import (ANSWER_CHECK, AI_USAGE_RULES, QUESTIONNAIRE_LAYOUT, SCORING_RULES, ai_usage_sheet,  # noqa: E402
                    read_json, run_file)
import answers as A  # noqa: E402
import audit  # noqa: E402
from cells import run_folder, text  # noqa: E402,F401  (score.py imports text from here)
import priority as P  # noqa: E402
import reading  # noqa: E402

TEXT = json.loads(ANSWER_CHECK.read_text(encoding="utf-8"))
PROBLEMS = TEXT["problems"]
GUARDRAILS = reading.RULES["guardrails"]
SHEETS = A.SHEETS
HEADER_ROW, RUN_SHEET, NA = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["run_sheet"], QUESTIONNAIRE_LAYOUT["not_applicable"]
COL = QUESTIONNAIRE_LAYOUT["columns"]
LISTS = {COL["status"]: QUESTIONNAIRE_LAYOUT["status_values"], COL["done_by"]: list(QUESTIONNAIRE_LAYOUT["done_by"].values()),
         COL["how_often"]: list(QUESTIONNAIRE_LAYOUT["how_often"].values())}
MESSAGE = {"no_process": "no_how", "no_evidence": "no_evidence", "no_record": "no_record", "no_owner": "no_owner",
           "no_schedule": "no_schedule"}


def say(key: str, **values) -> list[str]:
    """The follow_up.md line of a problem, or none when reading_rules.json guardrails does not list it."""
    return [PROBLEMS[key].format(**values)] if GUARDRAILS[key]["listed"] else []


def problems(line: dict, docs: dict, scoring: dict, findings=None, prefilled: list | tuple = ()) -> list[str]:
    """One line's problems, as follow_up.md lines (answer_check.json problems)."""
    found = []
    if line["kind"] is None:
        return say("unknown_kind")
    if line["kind"] == "quick" and line["header"] is None:
        return say("no_category_row")
    status = line["cells"]["status"]
    if not status:
        return say("not_answered") if line["kind"] in A.REQUIRED else []
    bad = [h for h, values in LISTS.items() if text(line["values"].get(h)) and text(line["values"].get(h)) not in values]
    if bad:
        found += [f"{x} ({', '.join(bad)})." for x in say("invalid")]
    cells, _ = A.effective(line, scoring)
    if line["kind"] == "quick" and not A.raised(line):
        # rated the same or lower: its category row carries the rest, but its own words may disagree with its Status
        own = A.check(line, cells, docs, scoring, "", findings, prefilled) if findings and line["cells"]["note"] else {}
        return found + (disagreement(own) if own.get("disagrees") else [])
    if cells["status"] == NA:
        return found + ([] if cells["note"] else say("no_reason"))
    result = A.check(line, cells, docs, scoring, "", findings, prefilled)
    found += [x for k in result["missing"] if k in MESSAGE for x in say(MESSAGE[k])]
    if line["points"] and A.bad_points(cells["what_you_do"], line["points"]):
        found += say("bad_points", value=cells["what_you_do"])
    ev = result["evidence"]
    if ev and ev["unknown"]:
        found += say("unknown_document", ids=", ".join(ev["unknown"]))
    if ev and ev["not_held"]:
        found += say("document_not_held", ids=", ".join(ev["not_held"]))
    short = {"no_evidence", "no_record"} & set(result["missing"])
    if ev and short and ev["no_kind"]:
        found += say("document_no_kind", ids=", ".join(ev["no_kind"]))
    if ev and short and ev["free_text"]:
        found += say("free_text_not_counted", own_prefix=QUESTIONNAIRE_LAYOUT["documents"]["own_prefix"])
    if A.raised(line) and result["missing"]:
        found = say("raised_line") + found
    if result["disagrees"]:
        found += disagreement(result)
    if findings and result["claimed"] is not None and result["level"] < result["claimed"]:
        found.append(TEXT["model"]["counted_as"].format(level=result["level"], claimed=result["claimed"]))
    return found


def disagreement(result: dict) -> list[str]:
    """The line on words that disagree with the Status (answers.check disagrees)."""
    d, lowered = result["disagrees"], "disagrees" in result["fails"]
    key = "disagrees_lowered" if lowered else "disagrees_reported"
    return say("disagrees", claimed=result["claimed"], words=d["words"],
               result=TEXT["model"][key].format(level=d["level"]))


def scorable(line: dict) -> bool:
    """A required line needs a valid Status; a quick line may be blank, but not invalid. A line with a blank or
    unknown Row kind, or a quick line whose category row is not on the sheet, cannot be scored."""
    if line["kind"] is None or (line["kind"] == "quick" and line["header"] is None):
        return False
    status = line["cells"]["status"]
    if not status:
        return line["kind"] not in A.REQUIRED
    return status in QUESTIONNAIRE_LAYOUT["status_values"]


def check(wb, rose: dict | None = None, findings=None, prefill: dict | None = None) -> tuple[int, int, dict]:
    """(lines checked, lines that stop scoring, {team: [(sheet, row id, problems)]}). rose: {row id: problem line};
    findings: what the local model read (reading.Findings), or None; prefill: prefill_cells.json."""
    scoring, docs = A.rules(), A.documents_sheet(wb)
    total, unscorable, follow = 0, 0, {}
    for title in SHEETS.values():
        for line in A.read_lines(wb, title):
            total += 1
            unscorable += not scorable(line)
            if findings:
                findings.row = f"{title}: {line['id']}"
            prefilled = A.prefilled_texts(line, (prefill or {}).get(title, {}))
            found = problems(line, docs, scoring, findings, prefilled) + ([rose[line["id"]]] if rose and line["id"] in rose else [])
            if found:
                team = text(line["values"].get(COL["team"])).split(",")[0].strip() or "No suggested team"
                follow.setdefault(team, []).append((title.removesuffix(" Questionnaire"), line["id"], found))
    return total, unscorable, follow


def rose_lines(run_dir: Path, wb) -> dict:
    """{row id: problem line} for the quick lines whose priority with the AI usage sheet left group_priorities when it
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
    for r in A.risen(lines, was, after):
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
    if inv["sheet"] not in wb.sheetnames or wb[inv["sheet"]].sheet_state != "visible":
        return []
    usages = A.read_usages(wb, inv)            # starter rows left without a name, and the example, are not usages
    if not usages:
        return [texts["empty"]]
    out, seen = [], {u["area"] for u in usages if u["area"]}
    lists = {inv["area_column"]: list(inv["areas"].values()), inv["assets_column"]: list(inv["assets"]),
             **inv["criticality"]}
    for u in usages:
        name, r = u["name"], u["answers"]
        if not r.get(inv["area_column"]):
            out.append(texts["no_area"].format(name=name))
        blank = [h for h in inv["criticality"] if not r.get(h)]
        if blank:
            out.append(texts["blank"].format(name=name, columns=", ".join(blank)))
        bad = [h for h, values in lists.items() if r.get(h) and r.get(h) not in values]
        if bad:
            out.append(texts["invalid"].format(name=name, columns=", ".join(bad)))
    gaps = [a for a in inv["areas"] if a in ai_intake.get("ai_areas", []) and a not in seen]
    missing = [inv["areas"][a] for a in gaps if a not in texts["unapproved_areas"]]
    if any(a in texts["unapproved_areas"] for a in gaps):   # by its nature often unknown: asked, not a gap to fix
        out.insert(0, texts["no_usage_unapproved"])
    if missing:
        out.insert(0, texts["no_usage_in_area"].format(areas=", ".join(missing)))
    return out


def to_read(wb, findings, prefill: dict) -> dict:
    """{question id: (question, rows)} still to ask the local model: every line that scoring reads, checked once with
    what is stored; the replies looked for and not found are what is asked."""
    findings.asked = {}
    scoring, docs = A.rules(), A.documents_sheet(wb)
    for title in SHEETS.values():
        for line in A.read_lines(wb, title):
            if scorable(line):
                findings.row = f"{title}: {line['id']}"
                cells, _ = A.effective(line, scoring)
                A.check(line, cells, docs, scoring, "", findings, A.prefilled_texts(line, prefill.get(title, {})))
    return findings.asked


def prepare(ev, run_dir: Path, wb, book: Path, findings, prefill: dict) -> None:
    """work/answer_questions.json: what the local model has not read yet of these answers."""
    path = run_file(run_dir, "answer_questions")
    path.unlink(missing_ok=True)
    run_file(run_dir, "answer_replies").unlink(missing_ok=True)
    asked = to_read(wb, findings, prefill)
    if asked:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"questions": [{**q, "rows": rows} for q, rows in asked.values()]}, indent=1,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    detail = f"{len(asked)} questions for the local model"
    ev.finish(inputs=[book], outputs=[path] if asked else [], detail=detail)
    print(f"[check_answers] {detail}")


def record(ev, run_dir: Path, findings) -> None:
    """Take the replies into the findings, each under its question's id with the rows it is on; those in the asked
    form only (local_model.py saved the rest as null). What the words are worth is checked each time they are used
    (reading.py): words that are not in the row's text never count."""
    questions, replies = run_file(run_dir, "answer_questions"), run_file(run_dir, "answer_replies")
    got = read_json(replies)
    if got is None:
        return
    if got["model"] != findings.model:
        ev.fail(f"[check_answers] ERROR: {replies.name} is from another model ({got['model']}). Nothing written.")
    for q in read_json(questions)["questions"]:
        if got["replies"].get(q["id"]) is not None:
            findings.readings[q["id"]] = {"rows": q["rows"], "reply": got["replies"][q["id"]]}
    questions.unlink()
    replies.unlink()


def keep_used(run_dir: Path, wb, findings, prefill: dict) -> int:
    """Write answer_findings.json with the replies the answers still use (an answer changed since takes its old one
    out), and return how many rows have words the model did not read."""
    unread = {r for _, rows in to_read(wb, findings, prefill).values() for r in rows}
    findings.readings = {k: v for k, v in findings.readings.items() if k in findings.used}
    path = run_file(run_dir, "answer_findings")
    if findings.readings or path.is_file():
        path.write_text(json.dumps({"model": findings.model, "readings": findings.readings}, indent=1,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    return len(unread)


def note(book: Path, total: int, follow: dict, usage: list[str] | None = None, read: list[str] | None = None) -> str:
    out = [f"# Follow-up: {book.name}\n",
           f"{total} rows checked, {sum(map(len, follow.values()))} to follow up. Each team's section lists its rows "
           "(by the first team in Suggested team): send it to the team, then check again.\n",
           *[x + "\n" for x in read or []]]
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
    ap.add_argument("--prepare", action="store_true", help="with a local model set: only write the questions for "
                                                           "local_model.py, then run this again without it")
    args = ap.parse_args()
    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        sys.exit(f"[check_answers] ERROR: {run_dir} is not a folder.")
    book = args.xlsx or run_file(run_dir, "questionnaire")
    ev = audit.begin(audit.log_in(run_dir), "check_answers_prepare" if args.prepare else "check_answers", {"run_dir": str(run_dir), "xlsx": str(book)})
    if not book.is_file():
        ev.fail(f"[check_answers] ERROR: {book} not found.")
    wb = openpyxl.load_workbook(book, read_only=True)
    named = run_folder(wb, RUN_SHEET)
    if named != run_dir.name:
        ev.fail(f"[check_answers] ERROR: {book.name} is not this run's questionnaire (its Run sheet names "
                f"{named!r}, not {run_dir.name!r}). Nothing written.")
    findings, prefill = reading.load_findings(run_dir), read_json(run_file(run_dir, "prefill_cells")) or {}
    if args.prepare:
        if not findings:
            ev.fail("[check_answers] ERROR: no local model is set, so there is nothing to prepare.")
        prepare(ev, run_dir, wb, book, findings, prefill)
        return
    read, unread = [], 0
    if findings:
        record(ev, run_dir, findings)
        unread = keep_used(run_dir, wb, findings, prefill)
        read = [TEXT["model"]["read"].format(read=len(findings.readings))] if findings.readings else []
        read += [TEXT["model"]["not_read"].format(count=unread)] if unread else []
    total, unscorable, follow = check(wb, rose_lines(run_dir, wb), findings, prefill)
    usage = check_usage(wb, json.loads(run_file(run_dir, "ai_intake").read_text(encoding="utf-8"))
                        if run_file(run_dir, "ai_intake").is_file() else {})
    counts = {}
    for rows in follow.values():
        for _, _, found in rows:
            for f in found:
                key = f.split(":")[0]
                counts[key] = counts.get(key, 0) + 1
    out = run_file(run_dir, "follow_up")
    out.write_text(note(book, total, follow, usage, read), encoding="utf-8")
    todo = sum(map(len, follow.values()))
    detail = f"{total} rows: {total - todo} complete, {todo} to follow up" + \
        (f" ({', '.join(f'{n} {k.lower()}' for k, n in counts.items())})" if counts else "") + \
        (f"; AI usage sheet: {len(usage)} to check" if usage else "") + \
        (f"; {unread} rows not read by the local model" if unread else "")
    filled = run_file(run_dir, "filled_questionnaire")
    if unscorable:
        filled.unlink(missing_ok=True)
        detail += f". Not ready to score: {unscorable} rows without a valid Status"
    else:
        if book.resolve() != filled.resolve():
            shutil.copy(book, filled)
        detail += f". Ready to score: {filled.name}"
    kept = run_file(run_dir, "answer_findings")
    ev.finish(inputs=[book], outputs=[out] + ([filled] if not unscorable else []) +
              ([kept] if findings and kept.is_file() else []), detail=detail)
    print(f"[check_answers] {detail}. List per team: {out}")


if __name__ == "__main__":
    main()
