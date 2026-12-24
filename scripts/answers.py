"""
The filled questionnaire as the answer check and scoring read it: each line with its row kind, the cells it is rated
on, and what its level needs that it lacks.

Why:       check_answers.py lists what to complete and score.py lowers a level by the same rules; reading them in one
           place keeps the two in step. A quick line left blank takes its category's answer, and the evidence rules
           apply to the cells a line is rated on ("going down is free, going up must be shown").
Called by: check_answers.py, score.py
Input:     the workbook (its question sheets, Documents and AI usage sheets); data/common/questionnaire_layout.json
           (columns, row kinds, drop-downs, Documents sheet); data/common/scoring_rules.json (effective_cells,
           evidence_lowering); data/common/document_catalogue.json (documents.py: what kind each ID is)
Output:    none (functions)

Effective cells (scoring_rules.json effective_cells): a quick line with no Status takes its category row's Status,
Done by, How often, Who, Evidence and Note. A quick line rated the same as its category or lower takes the category's
cells for the ones it leaves blank. A quick line rated higher (raised_takes_none) takes none: it has to show its own.
A quick line under a Not applicable category row is Not applicable unless it says otherwise.

Level checks (evidence_lowering), each from its from_level, a failing one keeping the level below it:
  no_process   Done by and How often, and on a full or External AI row (points_on) What you do;
  no_evidence  a written document (policy, procedure or plan) cited by its Document ID and held (Have it? one of
               evidence_lowering held: Yes or Partly). Only IDs count: an ID not on the Documents sheet, marked No or
               left blank, or with no Kind does not, and text besides the IDs never does (a script cannot judge it;
               score.py keeps it as written in the profile);
  no_record    the same for a record;
  soa_only     Evidence not only what the prefill took from the SoA (score.py passes it);
  no_owner     Who does it;
  no_schedule  How often not "No set schedule".

With a local model set (reading.py; local_model.json), two more things count, from its stored replies: a policy,
procedure or plan, or a record, named in the typed Note or Evidence passes no_evidence or no_record like a held ID
(never what the SoA prefill wrote); and typed words that disagree with the Status (disagrees: "planned for next year")
give the level reading_rules.json sets for them, when its lowers is true, and are only reported when it is false.
Neither ever raises a level above the claim.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import QUESTIONNAIRE_LAYOUT, SCORING_RULES  # noqa: E402
from cells import text  # noqa: E402
import documents  # noqa: E402
import reading  # noqa: E402
from priority import category_of  # noqa: E402

POINT = re.compile(r"^(?:Ex(\d+):|(\d+)\. )")


# Every name this module takes from questionnaire_layout.json
LAYOUT = QUESTIONNAIRE_LAYOUT
SHEETS = {k: LAYOUT["sheets"][k] for k in ("csf", "ai", "external")}   # the question sheets, by row kind
COL = LAYOUT["columns"]
HEADER_ROW = LAYOUT["header_row"]
NA = LAYOUT["not_applicable"]
KIND_OF = {label: k for k, label in LAYOUT["row_kinds"]["labels"].items()}
REQUIRED = {*LAYOUT["row_kinds"]["required"], "external"}
DOC = LAYOUT["documents"]
CELL_HEADERS = {k: COL[k] for k in ("status", "done_by", "how_often", "who", "evidence", "note", "what_you_do")}
HEADER_ID = re.compile(re.escape(LAYOUT["row_kinds"]["header_id"]).replace(re.escape("{category}"), "(.+)"))


def header_of(ws) -> list:
    """The header row's values (also on a workbook opened read-only)."""
    return list(next(ws.iter_rows(min_row=HEADER_ROW, max_row=HEADER_ROW, values_only=True)))


def rules() -> dict:
    return json.loads(SCORING_RULES.read_text(encoding="utf-8"))


def level(status: str) -> int | None:
    """'3 Done with records (...)' -> 3; Not applicable, blank or anything else -> None."""
    m = re.match(r"^([0-4])\b", status or "")
    return int(m.group(1)) if m else None


def point_count(cover) -> int:
    """The numbered points in 'Cover in your answer': NIST's 'Ex1: ...' lines on the CSF sheet, '1. ...' elsewhere."""
    return sum(1 for line in text(cover).splitlines() if POINT.match(line.strip()))


def category_of_header(rid: str) -> str:
    """A category row's category id from its Subcategory cell (row_kinds header_id: 'PR.DS overall' -> 'PR.DS')."""
    m = HEADER_ID.fullmatch(rid)
    return m.group(1) if m else ""


def read_lines(wb, title: str) -> list[dict]:
    """The lines of a shown question sheet, in sheet order: {id, kind (full, header, quick, short, external, or None
    for a blank or unknown Row kind), values (the row by header), cells (the client's cells by key), points (how
    many), category (its category id), header (a quick line's category row, by category id wherever it is on the
    sheet: None if the sheet has none)}. Sorting the sheet changes nothing."""
    if title not in wb.sheetnames or wb[title].sheet_state != "visible":
        return []
    ws = wb[title]
    cols = header_of(ws)
    out = []
    for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        row = dict(zip(cols, values))
        rid = text(row.get(COL["id"]))
        if not rid:
            continue
        kind = KIND_OF.get(text(row.get(COL["kind"])))
        out.append({"id": rid, "kind": kind, "values": row, "points": point_count(row.get(COL["cover"])),
                    "cells": {k: text(row.get(h)) for k, h in CELL_HEADERS.items()}, "header": None,
                    "category": category_of_header(rid) if kind == "header" else category_of(rid)})
    headers = {line["category"]: line for line in out if line["kind"] == "header"}
    for line in out:
        if line["kind"] == "quick":
            line["header"] = headers.get(line["category"])
    return out


def effective(line: dict, scoring: dict | None = None) -> tuple[dict, str]:
    """(the cells the line is rated on, how: "own" or "with_category"). Only a quick line can take its category's."""
    own = line["cells"]
    header = line.get("header")
    if line["kind"] != "quick" or header is None:
        return own, "own"
    keys = (scoring or rules())["effective_cells"]["cells"]
    theirs = header["cells"]
    if not own["status"]:
        return {**own, **{k: theirs[k] for k in keys}}, "with_category"
    if raised(line):
        return own, "own"
    return {**own, **{k: own[k] or theirs[k] for k in keys}}, "own"


def raised(line: dict) -> bool:
    """A quick line rated higher than its category row (going up must be shown)."""
    header = line.get("header")
    if line["kind"] != "quick" or header is None or not line["cells"]["status"]:
        return False
    mine, theirs = level(line["cells"]["status"]), level(header["cells"]["status"])
    if mine is None:
        return False
    if theirs is None:
        return header["cells"]["status"] == NA      # a level under a Not applicable category
    return mine > theirs


def documents_sheet(wb) -> dict:
    """{Document ID: {kind (policy, procedure, plan, record or None), have (yes, partly, no or None), title}} from the
    Documents sheet; a catalogue ID keeps its catalogue kind when the sheet's Kind is blank."""
    title = LAYOUT["sheets"]["documents"]
    if title not in wb.sheetnames:
        return {}
    ws = wb[title]
    cols = header_of(ws)
    kinds = {v: k for k, v in DOC["kinds"].items()}
    have = {v: k for k, v in DOC["have_it"].items()}
    catalogue = {e["id"]: e["kind"] for e in documents.entries()}
    out = {}
    for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        row = dict(zip(cols, values))
        doc_id = text(row.get(DOC["columns"][0])).upper()
        if not doc_id:
            continue
        out[doc_id] = {"kind": kinds.get(text(row.get(DOC["columns"][2]))) or catalogue.get(doc_id),
                       "have": have.get(text(row.get(DOC["columns"][3]))),
                       "title": text(row.get(DOC["columns"][4])) or text(row.get(DOC["columns"][1]))}
    return out


def evidence(value: str, docs: dict, held) -> dict:
    """What an Evidence cell shows: {written, record (bool: a held ID of that kind is cited), free_text (text besides
    the IDs: kept as written, never counted), unknown (IDs not on the Documents sheet), not_held (IDs whose Have it?
    is not one of held: No, or left blank), no_kind (held IDs with no Kind), ids (the held IDs)}. Only the kinds of
    the held IDs make written or record true."""
    ids = documents.ids_in(value)
    rest = documents.ID_IN_TEXT.sub("", text(value).upper())
    counted = [i for i in ids if i in docs and docs[i]["have"] in held]
    kinds = [docs[i]["kind"] for i in counted]
    return {"written": any(documents.is_written(k) for k in kinds),
            "record": any(documents.is_record(k) for k in kinds),
            "free_text": bool(re.search(r"[A-Z0-9]", rest)),
            "unknown": [i for i in ids if i not in docs],
            "not_held": [i for i in ids if i in docs and docs[i]["have"] not in held],
            "no_kind": [i for i in counted if docs[i]["kind"] is None],
            "ids": counted}


def bad_points(value: str, points: int) -> bool:
    """What you do is not 'All' and not only point numbers of this row."""
    value = text(value)
    if not value or value.strip().lower() == LAYOUT["what_you_do_all"].lower():
        return False
    parts = [p for p in re.split(r"[,;\s]+|\band\b", value) if p]
    return not parts or any(not p.isdigit() or not 1 <= int(p) <= points for p in parts)


def check(line: dict, cells: dict, docs: dict, scoring: dict | None = None, soa_evidence: str = "",
          findings=None, prefilled: list | tuple = ()) -> dict:
    """The line's level on its effective cells: {na, claimed, level, fails (the evidence_lowering checks that lowered
    it, and disagrees), missing (every check it fails, whatever the level), evidence (evidence()), named (the documents
    and records the typed words name), disagrees (reading.agree_reply, or None)}. claimed is None for a blank or
    invalid Status. findings: what the local model read (reading.Findings), or None without a model; prefilled: the
    texts the SoA prefill wrote on the line, which are never proof."""
    scoring = scoring or rules()
    status = cells["status"]
    if status == NA:
        return {"na": True, "claimed": None, "level": None, "fails": [], "missing": [], "evidence": None,
                "named": {}, "disagrees": None}
    claimed = level(status) if status in LAYOUT["status_values"] else None
    checks = scoring["evidence_lowering"]
    ev = evidence(cells["evidence"], docs, checks["no_evidence"]["held"])
    points_on = line["kind"] in checks["no_process"]["points_on"] and line["points"] > 0
    named, disagrees = {}, None
    if findings and claimed:                  # asked only where the reply can change something
        if claimed >= checks["no_evidence"]["from_level"] and not ev["written"] or \
                claimed >= checks["no_record"]["from_level"] and not ev["record"]:
            named = findings.named(cells, list(prefilled))
        disagrees = findings.disagrees(cells)
        if disagrees and disagrees["level"] >= claimed:
            disagrees = None
    failed = {
        "no_process": any(not cells[k] for k in checks["no_process"]["needs"]) or (points_on and not cells["what_you_do"]),
        "no_evidence": not ev["written"] and not named.get("written"),
        "no_record": not ev["record"] and not named.get("record"),
        "soa_only": bool(cells["evidence"]) and cells["evidence"] == text(soa_evidence) and not named.get("record"),
        "no_owner": not cells["who"],
        "no_schedule": cells["how_often"] == LAYOUT["how_often"][checks["no_schedule"]["how_often"]],
    }
    missing = [k for k, f in failed.items() if f and claimed is not None and claimed >= checks[k]["from_level"]]
    if claimed is None:
        return {"na": False, "claimed": None, "level": None, "fails": [], "missing": missing, "evidence": ev,
                "named": named, "disagrees": None}
    fails = list(missing)
    lvl = min([claimed] + [checks[k]["from_level"] - 1 for k in fails])
    if disagrees and reading.ANSWERS["agree"]["lowers"] and disagrees["level"] < lvl:
        lvl, fails = disagrees["level"], [*fails, "disagrees"]
    return {"na": False, "claimed": claimed, "level": lvl, "fails": fails, "missing": missing, "evidence": ev,
            "named": named, "disagrees": disagrees}


def prefilled_texts(line: dict, sheet_cells: dict) -> list[str]:
    """What the SoA prefill wrote in the Note and Evidence of a line and, for a quick line, of its category row
    (sheet_cells: one sheet of prefill_cells.json)."""
    rows = [line["id"], *([line["header"]["id"]] if line.get("header") else [])]
    return [t for r in rows for h in (COL["note"], COL["evidence"]) if (t := text(sheet_cells.get(r, {}).get(h)))]


def read_usages(wb, inventory: dict) -> list[dict]:
    """The AI usage sheet as priority.py takes it: one usage per row, {name, area (its AI area id), answers (each
    column's value as written)}. A row with no name (a starter row left as it was), or the worked example
    (its name starts with the example's marker, questionnaire_text.json ai_usage example), is skipped."""
    if inventory["sheet"] not in wb.sheetnames:
        return []
    ws = wb[inventory["sheet"]]
    cols = header_of(ws)
    area_of = {label: a for a, label in inventory["areas"].items()}
    out = []
    for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        row = dict(zip(cols, values))
        name = text(row.get(inventory["usage_column"]))
        if not name or name.startswith(inventory["example"]["marker"]):
            continue
        out.append({"name": name, "area": area_of.get(text(row.get(inventory["area_column"]))),
                    "answers": {h: text(v) for h, v in row.items() if h}})
    return out


def risen(lines: list[dict], before: dict, after: dict) -> list[dict]:
    """The quick lines whose priority after the AI usage sheet (after: {row id: outcome}) is no longer one that is
    rated with its category (row_kinds group_priorities: Low, Medium), though it was from the intake (before:
    priority_intake.json outcomes): [{id, priority, usages (names)}]. Such a line would be asked on its own now."""
    grouped = set(LAYOUT["row_kinds"]["group_priorities"])
    out = []
    for line in lines:
        if line["kind"] != "quick":
            continue
        sid = line["id"]
        o, was = after.get(sid), (before.get(sid) or {}).get("priority")
        if o and o["priority"] not in grouped and (was is None or was in grouped):
            out.append({"id": sid, "priority": o["priority"], "usages": [u["name"] for u in o.get("usages", [])]})
    return out
