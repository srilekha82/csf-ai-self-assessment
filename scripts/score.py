"""
Scores the filled questionnaire into the two self-rated profiles: the CSF 2.0 Organizational Profile and the AI RMF
profile, as drafts for a person to review, then (--accept) as the final files Stage 3 reads.

Why:       the client's Status is a claim. Fixed rules turn it into a level the answer supports (a level with nothing
           behind it is lowered, a level 4 claim is marked for review), give each outcome a priority and a target from
           the client's own intake and AI usage, and lay it out in the NIST profile templates. The script decides
           nothing: every rule is in data/common/scoring_rules.json and the files priority.py reads, every word in
           data/common/profile_sheets.json, and a person reviews the drafts.
Called by: /score, or from the shell
Input:     <run_dir>/filled_questionnaire_<Org>.xlsx (check_answers.py; its CSF, AI RMF, External AI and AI usage
           sheets, and its Documents sheet), the rows behind its sheets (csf_rows.json, ai_rows.json, external_rows.json), csf_scope.json and
           ai_scope.json, both intakes, and if present soa_parsed.json (read_soa.py) and prefill_cells.json
           (prefill.py), and with a local model set answer_findings.json (check_answers.py); the ISO 27001 crosswalk, and PCI DSS if the client holds it (data/csf/crosswalks/); the
           profile templates (templates/); data/common/scoring_rules.json, profile_sheets.json, exposure_rules.json,
           data/csf/category_profiles.json, data/ai/category_profiles.json (priority.py), data/common/report_style.json
           (review_fills), data/ai/ai_usage_rules.json, data/ai/ai_areas.json (each area's AI threat, for the
           report's window)
Output:    <run_dir>/priority_scored.json (each asked outcome's priority with the AI usage sheet, and the usages behind
           it; check_answers.py compares the same with priority_intake.json);
           <run_dir>/csf_profile_<Org>_self_rated_draft.xlsx, ai_rmf_profile_<Org>_self_rated_draft.xlsx,
           profile_data_draft.json (for each outcome the values the reports read: owner, what to do, proof,
           references, the priority with its simple line, its reason and the AI usages behind it; the External AI
           answers; for a client with AI, how many AI usages were listed; the filled questionnaire's hash) and
           score_note.md (counts, the rows lowered, the level 4 claims for review, each Critical row with where its
           facts come from, the outcomes left out (by subcategory id) and how many rows each exposure rule raised or
           only explained). A rerun replaces only
           these. With --accept: the drafts copied to their final names (no _draft) and profile_data.json (with the
           final profiles' hashes), the only files Stage 3 reads.

Usage: .venv/bin/python ./scripts/score.py <run_dir>
       .venv/bin/python ./scripts/score.py <run_dir> --accept

Current level (answers.py, on the cells each line is rated on): a quick line left blank takes its category row's
Status, Done by, How often, Who, Evidence and Note ("Rated with its category (PR.PS)" in the Notes); one rated the
same or lower fills its blanks from the category row; one rated higher takes none ("Rated on its own"). Then
scoring_rules.json evidence_lowering: 2 and up needs Done by, How often (and What you do on a row with numbered points)
and a written document in Evidence (by its Document ID, held on the Documents sheet; only IDs count, text besides
them only with a local model set, when it names a document or record: answers.py), else 1; 3 and up needs a record, Evidence that is not only what the prefill took from the SoA
(prefill_cells.json), Who does it and a set schedule, else 2. Level 4 stands, marked for review. Not applicable:
Included No, the Note as the Rationale, the rest blank. A joined row gives both outcomes the same values.

Current columns: Internal Practices from Done by, How often and the points picked in What you do, in words ("Staff by
hand, quarterly. Done: ... (Ex1)."); Policies, Processes, and Procedures the written documents named in Evidence;
Artifacts and Evidence the records and any other evidence; Roles the Who. Target Internal Practices start with the
points not picked ("Not yet: ..."). Category rows are not outcomes: they are scored through their quick lines.

Priority and target: priority.py, one method for CSF and AI RMF, from the intake and, on AI RMF outcomes, the AI usage
sheet (the worked example row, whose name starts with questionnaire_text.json's marker, is skipped); a regulated, certified or essential-services client aims
for at least level 3 on its Medium and higher CSF outcomes (scoring_rules.json minimum_target). A joined row takes the higher of its outcomes. The
Rationale is the category's simple line; the Notes give the priority and target and the reason, one item per line.
With AI in use and no AI usage listed, the inventory row (GOVERN 1.6) is lowered to 1. An External AI threat takes the
priority and target of its CSF outcome.

Owner (profile data): the client's Who does it, else the Suggested team. External AI answers are kept whatever the
CSF row's own answer, Not applicable included: a threat with no control in place is still a gap.

Exit 1, writing nothing, if the filled questionnaire is missing (check_answers.py first; /score runs it), names another
run folder, or has a row without a valid Status, or the intake has no answer to a question priority needs (an intake
from an older version: run the intake again); with --accept, if a draft is missing or the filled questionnaire changed
after the drafts were made (score again). Every refusal is in the run's audit.jsonl.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from config import (read_json, QUESTIONNAIRE_LAYOUT, AI_AREAS, AI_USAGE_RULES, CATEGORY_PROFILES,  # noqa: E402
                    EXPOSURE_RULES, PROFILE_SHEETS, PROFILE_TEMPLATES, PROFILE_WORDING, REPORT_STYLE, SCORING_RULES,
                    run_file)
from cells import put_text, run_folder, text  # noqa: E402
from check_answers import scorable  # noqa: E402
import answers as A  # noqa: E402
import audit  # noqa: E402
import documents as D  # noqa: E402
import priority as P  # noqa: E402
import reading  # noqa: E402
from write_questionnaire import points as row_points  # noqa: E402

AREAS = AI_AREAS
SYSTEMS_SHEET = AI_USAGE_RULES
PROFILES = {"csf": "csf_profile", "ai": "ai_rmf_profile"}   # score.py's profile keys -> config.py's (RUN_FILES)
SHEETS = A.SHEETS
ROWS = {k: f"{k}_rows" for k in SHEETS}   # RUN_FILES keys (pick_questions.py writes them)
HEADER_ROW, RUN_SHEET = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["run_sheet"]
NA = QUESTIONNAIRE_LAYOUT["not_applicable"]
STATUS, TEAM, EVIDENCE = (QUESTIONNAIRE_LAYOUT["columns"][k] for k in ("status", "team", "evidence"))
HOW_OFTEN = {v: k for k, v in QUESTIONNAIRE_LAYOUT["how_often"].items()}
ANNEX = "Annex A Controls: "


def numbered(control: str) -> tuple:
    """'5.15' or '7.2.5.1' -> its parts as numbers, so 5.2 sorts before 5.15 (a part that is not a number, after)."""
    return tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in control.split("."))


def read_sheet(wb, title: str) -> dict:
    """{row id: line (answers.read_lines)} of a shown question sheet, category rows left out (they are not outcomes;
    their quick lines carry their answer)."""
    return {line["id"]: line for line in A.read_lines(wb, title) if line["kind"] != "header"}


read_usages = A.read_usages


def level_of(line: dict, prefilled: dict, rules: dict, docs: dict, findings=None) -> dict:
    """The line's level on the cells it is rated on (answers.py): {"na": True, "cells", "rated"} or {"claimed",
    "level", "reasons", "review", "cells", "rated"} (scoring_rules.json evidence_lowering: a check that fails from its
    from_level keeps the level below it; the SoA check compares Evidence with what the prefill wrote on the row the
    Evidence came from). findings: what the local model read, if one is set (reading.Findings)."""
    cells, rated = A.effective(line, rules)
    source = line["header"] if rated == "with_category" else line
    category = line["header"]["category"] if line.get("header") else ""
    base = {"cells": cells, "rated": rated if line["kind"] == "quick" else "", "category": category}
    if cells["status"] == NA:
        return {"na": True, **base}
    result = A.check(line, cells, docs, rules, prefilled.get(source["id"], {}).get(EVIDENCE, ""),
                     findings, A.prefilled_texts(line, prefilled))
    level = result["level"]
    return {"na": False, "claimed": result["claimed"], "level": level, "reasons": result["fails"],
            "review": level == result["claimed"] and level >= rules["review_from_level"], "evidence": result["evidence"],
            "named": result["named"], "disagrees": result["disagrees"],
            **base}


def practices(framework: str, row: dict, scored: dict, texts: dict) -> tuple[str, list[str]]:
    """(Current Internal Practices, the points not done for the target): "Staff by hand, quarterly. Done: ... (Ex1)."
    from Done by, How often and What you do; an outcome rated with its category: "Staff by hand, monthly (rated with
    its category)"."""
    words, cells = texts["practices"], scored["cells"]
    if not cells["done_by"] and not cells["how_often"]:
        return "", []
    often = words["how_often"].get(HOW_OFTEN.get(cells["how_often"]), cells["how_often"].lower())
    if scored["rated"] == "with_category":
        return words["with_category"].format(done_by=cells["done_by"], how_often=often), []
    line = words["line"].format(done_by=cells["done_by"], how_often=often)
    points = row_points("csf" if framework in ("csf", "external") else "ai", row)
    if not points or not cells["what_you_do"]:
        return line, []
    labelled = [(p.split(":", 1)[0], p.split(":", 1)[1].strip()) if framework == "csf" and ":" in p else (str(n), p)
                for n, p in enumerate(points, 1)]
    picked = cells["what_you_do"].strip().lower()
    chosen = set(range(1, len(points) + 1)) if picked == QUESTIONNAIRE_LAYOUT["what_you_do_all"].lower() else \
        {int(x) for x in re.split(r"[,;\s]+", picked) if x.isdigit()}
    done = [words["point"].format(text=t, ref=ref) for n, (ref, t) in enumerate(labelled, 1) if n in chosen]
    not_yet = [words["point"].format(text=t, ref=ref) for n, (ref, t) in enumerate(labelled, 1) if n not in chosen]
    if done:
        line += " " + words["done"].format(points="; ".join(done))
    return line, ([words["not_yet"].format(points="; ".join(not_yet))] if not_yet else [])


def named_documents(scored: dict, docs: dict, texts: dict) -> tuple[str, str]:
    """(the written documents, the records and any other evidence) named in Evidence, one a line: "D04 Access control
    policy" (the client's own title if given). Text besides IDs goes with the records, as written (it never counts
    towards a level)."""
    ev = scored.get("evidence")
    if not ev:
        return "", ""
    line = lambda i: texts["document"].format(id=i, title=docs[i]["title"])   # noqa: E731
    written = [line(i) for i in ev["ids"] if D.is_written(docs[i]["kind"])]
    other = [line(i) for i in ev["ids"] if not D.is_written(docs[i]["kind"])]
    if ev["free_text"]:
        other.append(scored["cells"]["evidence"])
    named = scored.get("named") or {}         # in typed words (the local model); what Evidence shows is not repeated
    written += named.get("written", [])
    other += [n for n in named.get("record", []) if not any(n in x for x in other)]
    return "\n".join(written), "\n".join(other)


def plan_priorities(inputs: ScoringInputs, kind: str) -> dict:
    """{row id: the outcome (priority.py Client.outcome) of every answered row of `kind` ("csf" or "ai")}: a joined
    row takes the higher of its outcomes."""
    out = {}
    for rid, row in inputs.rows[kind].items():
        found = [inputs.client.outcome(sid) for sid in row["subcategories"]]
        if found:
            out[rid] = max(found, key=lambda o: o["level"])
    return out


def priority_of(o: dict, inputs: ScoringInputs) -> dict:
    """What the report's outcome window shows of the priority (profile_data.json): line, the priority and target;
    simple, the simple line; why, the reason's other lines in plain words; detail, the same in the reviewer's words, as
    in the Notes column (so the window can leave them out of the notes it shows); systems, the AI usages behind it ({name, reason, area,
    threat}: the answer that set its level, and its area's name and AI threat, ai_areas.json)."""
    return {"line": inputs.texts["priority"].format(priority=o["priority"], target=o["target"]),
            "simple": o["line"], "why": o["plain"], "detail": o["detail"],
            "systems": [{**u, "area": inputs.area_names.get(u["area"], ""), "threat": inputs.threats.get(u["area"], "")}
                        for u in o["usages"]]}


def notes(sid: str, row: dict, scored: dict, o: dict, texts: dict) -> str:
    """The Notes cell: the priority and target and the reason (the simple line is the Rationale), one item per line;
    then, on a quick line, how it was rated (with its category, or on its own); any lowering, a level 4 claim for
    review, and the outcome it is answered together with."""
    out = [texts["priority"].format(priority=o["priority"], target=o["target"]), *o["detail"]]
    if scored.get("rated"):
        out.append(texts["rated"][scored["rated"]].format(category=scored["category"]))
    if scored["reasons"]:
        out.append(texts["lowered"].format(before=scored["claimed"], after=scored["level"],
                                           reasons=", ".join(texts["lowered_reasons"][r] for r in scored["reasons"])))
    if scored["review"]:
        out.append(texts["review"])
    others = [s for s in row["subcategories"] if s != sid]
    if others:
        out.append(texts["joined"].format(other=", ".join(others)))
    return "\n".join(out)


def iso_controls(subcategories: list, crosswalk: dict) -> list[str]:
    """The Annex A controls the crosswalk maps to the subcategories, as '5.15', in number order."""
    found = {c.removeprefix(ANNEX) for s in subcategories for c in crosswalk.get(s, []) if c.startswith(ANNEX)}
    return sorted(found, key=numbered)


class Profile:
    """A profile template, filled by header name on the rows whose first column is a subcategory id."""

    def __init__(self, spec: str, columns: dict):
        self.wb = openpyxl.load_workbook(PROFILE_TEMPLATES[spec])
        self.ws = self.wb[PROFILE_SHEETS[spec]]
        headers = {c.value: c.column for c in self.ws[1] if c.value}
        self.cols = {key: headers[name] for key, name in columns.items()}
        self.rows = {text(self.ws.cell(n, self.cols["id"]).value): n for n in range(2, self.ws.max_row + 1)}
        for n in self.rows.values():  # the template's own Included values; scoring sets them for the rows it fills
            self.ws.cell(n, self.cols["included"]).value = None

    def put(self, sid: str, values: dict, fill: str | None = None) -> bool:
        n = self.rows.get(sid)
        if n is None:
            return False
        for key, value in values.items():
            put_text(self.ws.cell(n, self.cols[key]), value)
        if fill:
            self.ws.cell(n, self.cols["status"]).fill = PatternFill("solid", start_color=fill, end_color=fill)
        return True


@dataclass(frozen=True)
class ScoringInputs:
    """Everything one scoring run reads, read once by load_run and never changed: the rules and wordings, the run's
    files, the answers, and the client's priority inputs. What scoring builds up is in Tally and the data each fill
    returns."""
    rules: dict            # scoring_rules.json
    texts: dict            # profile_sheets.json: the cell, reason and practice wordings
    columns: dict          # profile_sheets.json: each profile's column names
    ai_intake: dict
    rows: dict             # {"csf"|"ai"|"external": {row id: row}} (pick_questions.py)
    client: P.Client       # priority.py: each outcome's priority and target
    has_ai: bool
    csf_scope: list
    ai_scope: dict
    soa: set               # the Annex A controls the SoA lists, as '5.15'
    prefill: dict          # prefill_cells.json
    crosswalk: dict        # {"iso27001": ..., "pci": ... or None}
    answers: dict          # {"csf"|"ai"|"external": {row id: line}} (answers.read_lines)
    docs: dict             # the Documents sheet
    usages: list           # the AI usage sheet
    area_names: dict
    threats: dict          # {AI area id: its AI threat} (ai_areas.json)
    fills: dict            # report_style.json review_fills
    findings: object       # what the local model read (reading.Findings), or None
    input_files: list      # for the audit line


def load_run(run_dir: Path, book: Path) -> ScoringInputs:
    """Everything one scoring run reads: the rules, the run's files, the answers and the client's priority inputs."""
    pr = P.load()
    rules, wording = pr["scoring"], pr["wording"]
    style = json.loads(REPORT_STYLE.read_text(encoding="utf-8"))
    intake = read_json(run_file(run_dir, "csf_intake")) or {}
    ai_intake = read_json(run_file(run_dir, "ai_intake")) or {}
    rows = {k: {r["row_id"]: r for r in (read_json(run_file(run_dir, f)) or [])} for k, f in ROWS.items()}
    soa_doc = read_json(run_file(run_dir, "soa_parsed"))
    crosswalk = {"iso27001": D.crosswalk("iso27001"),
                 "pci": D.crosswalk("pci_dss") if "pci_dss" in intake.get("certs", []) else None}
    wb = openpyxl.load_workbook(book)
    inventory = pr["sheet"]
    usages = read_usages(wb, inventory)
    input_files = [book, *(run_file(run_dir, k) for k in (*ROWS.values(), "csf_scope", "ai_scope", "csf_intake",
                                                             "ai_intake", "soa_parsed", "prefill_cells",
                                                             "answer_findings")),
                   SCORING_RULES, PROFILE_WORDING, EXPOSURE_RULES, *CATEGORY_PROFILES.values(), REPORT_STYLE,
                   SYSTEMS_SHEET, AREAS]
    return ScoringInputs(
        rules=rules, texts={**wording["cells"], **wording["reason_texts"],
                            "lowered_reasons": wording["lowered_reasons"], "rated": wording["rated"],
                            "practices": wording["practices"], "document": wording["document"]},
        columns=wording["columns"], ai_intake=ai_intake, rows=rows,
        client=P.Client(P.answers_of(intake, ai_intake), usages, pr),
        has_ai=ai_intake.get("ai_in_use") == rules["ai_usage_limits"]["when_ai_in_use"],
        csf_scope=read_json(run_file(run_dir, "csf_scope")) or [], ai_scope=read_json(run_file(run_dir, "ai_scope")) or {},
        soa={c["control_id"].removeprefix(ANNEX) for c in soa_doc["controls"] if c["control_id"].startswith(ANNEX)}
        if soa_doc else set(),
        prefill=read_json(run_file(run_dir, "prefill_cells")) or {}, crosswalk=crosswalk,
        answers={k: read_sheet(wb, title) for k, title in SHEETS.items()}, docs=A.documents_sheet(wb),
        usages=usages, area_names=inventory["areas"],
        threats={a["id"]: a.get("threat", "") for a in json.loads(AREAS.read_text(encoding="utf-8"))["ai_areas"]},
        fills={k: v.lstrip("#") for k, v in style["review_fills"].items()},
        findings=reading.load_findings(run_dir), input_files=input_files,
    )


def scored_row(inputs: ScoringInputs, kind: str, rid: str):
    """(row, answer, level) of one answered row, or None if it is not on both the sheet and the rows file."""
    row, answer = inputs.rows[kind].get(rid), inputs.answers[kind].get(rid)
    if row is None or answer is None:
        return None
    return row, answer, level_of(answer, inputs.prefill.get(SHEETS[kind], {}), inputs.rules, inputs.docs,
                                 inputs.findings)


@dataclass
class Tally:
    """What scoring one framework counts, for score_note.md and the summary line: rows scored and not applicable, each
    priority's count, the rows lowered, the level 4 claims for review, the Critical rows with where their facts come
    from, the rows left out, the outcomes not asked (AI RMF only, else None) and, per exposure rule, the rows it raised
    and the rows it only explained."""
    scored: int = 0
    na: int = 0
    priority: dict = field(default_factory=dict)
    lowered: list = field(default_factory=list)
    review: list = field(default_factory=list)
    disagree: list = field(default_factory=list)
    critical: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    not_asked: int | None = None
    entries: dict = field(default_factory=dict)

    def add(self, inputs: ScoringInputs, rid: str, scored: dict, o: dict | None) -> None:
        """Count one scored row (o, its priority outcome; None for a row not applicable)."""
        if scored["na"]:
            self.na += 1
            return
        self.scored += 1
        self.priority[o["priority"]] = self.priority.get(o["priority"], 0) + 1
        if o["level"] == len(inputs.rules["priority_levels"]):
            src = o["sources"]
            self.critical.append(f"{rid}: directness from {src['directness']}, reach from {src['reach']}, worst case "
                                 "from " + ", ".join(sorted(set(src["worst_case"].values()))))
        for k, raised in o["entries"]:
            counts = self.entries.setdefault(k, [0, 0])
            counts[0 if raised else 1] += 1
        if scored["reasons"]:
            self.lowered.append(f"{rid}: {scored['claimed']} to {scored['level']} "
                                f"({', '.join(inputs.texts['lowered_reasons'][r] for r in scored['reasons'])})")
        if scored["review"]:
            self.review.append(rid)
        if scored["disagrees"]:
            self.disagree.append(f"{rid}: Status {scored['claimed']}, \"{scored['disagrees']['words']}\"")


def fill_of(inputs: ScoringInputs, scored: dict) -> str | None:
    fills = inputs.fills
    return fills["lowered"] if scored["reasons"] else fills["level_4_review"] if scored["review"] else None


def owner_of(answer: dict, scored: dict) -> str:
    """The client's own Who does it (its category's, for a line rated with it); our Suggested team when blank."""
    return scored["cells"]["who"] or text(answer["values"].get(TEAM))


def bullets(row: dict, texts: dict) -> list[str]:
    return [texts["target_state_bullet"].format(bullet=b) for b in row.get("bullets", [])]


def external_answers(inputs: ScoringInputs) -> dict:
    """{CSF subcategory: [(threat, level or None if not applicable)]} from the External AI sheet."""
    out = {}
    for rid in inputs.rows["external"]:
        got = scored_row(inputs, "external", rid)
        if got:
            row, answer, scored = got
            for sid in row["subcategories"]:
                out.setdefault(sid, []).append((row["label"], None if scored["na"] else scored["level"]))
    return out


@dataclass(frozen=True)
class Outcome:
    """One answered row, scored, with what both profiles show of it: its priority outcome (plan_priorities), the
    Internal Practices and the points not yet done (practices), and the documents named (named_documents); the last
    three blank on a row not applicable."""
    rid: str
    row: dict
    answer: dict
    scored: dict
    o: dict | None
    practice: str = ""
    not_yet: list = field(default_factory=list)
    written: str = ""
    records: str = ""


def outcome_of(inputs: ScoringInputs, kind: str, rid: str, planned: dict) -> Outcome | None:
    """The row scored (scored_row) with what both profiles show of it, or None if it is not on both the sheet and the
    rows file."""
    got = scored_row(inputs, kind, rid)
    if not got:
        return None
    row, answer, scored = got
    if scored["na"]:
        return Outcome(rid, row, answer, scored, planned.get(rid))   # its priority is not used
    practice, not_yet = practices(kind, row, scored, inputs.texts)
    written, records = named_documents(scored, inputs.docs, inputs.texts)
    return Outcome(rid, row, answer, scored, planned[rid], practice, not_yet, written, records)


def report_values(inputs: ScoringInputs, out: Outcome, todo: list, proof: str, references: str) -> dict:
    """What the reports read of one outcome (profile_data.json): the owner, what to do, the proof, the references,
    the priority (priority_of), how a quick line was rated and its category."""
    return {"owner": owner_of(out.answer, out.scored), "todo": todo, "proof": proof, "references": references,
            "priority": priority_of(out.o, inputs), "rated": out.scored["rated"], "category": out.scored["category"]}


def fill_outcome(inputs: ScoringInputs, profile: Profile, tally: Tally, out: Outcome, values: dict) -> None:
    """Count the row and fill each of its outcomes: a row not applicable, Included No with the Note as the Rationale;
    else Included Yes, the simple line as the Rationale, the priority, the level (filled for a lowering or a level 4
    claim), the Notes, and the framework's own values. An outcome not on the template is left out (tally.missing)."""
    scored, o = out.scored, out.o
    tally.add(inputs, out.rid, scored, None if scored["na"] else o)
    for sid in out.row["subcategories"]:
        if scored["na"]:
            profile.put(sid, {"included": "No", "rationale": scored["cells"]["note"]})
            continue
        placed = profile.put(sid, {"included": "Yes", "rationale": o["line"], "priority": o["priority"],
                                   "status": scored["level"], **values,
                                   "notes": notes(sid, out.row, scored, o, inputs.texts)}, fill_of(inputs, scored))
        if not placed:
            tally.missing.append(sid)


def fill_csf(inputs: ScoringInputs) -> tuple[Profile, dict, Tally]:
    """(the CSF profile; the values the reports read: {"csf": {outcome: values}, "external": [threat answers]}; its
    tally). Beyond what fill_outcome writes: the ISO 27001 controls the SoA lists and the ISO 27001 and PCI DSS
    references for the target, and the External AI answers (an External AI threat takes its CSF outcome's priority).
    A row not applicable keeps its report values: the roadmap's External AI step for a threat on it takes its owner
    and references from them (roadmap.external_outcomes). An AI RMF row not applicable has none (nothing reads them)."""
    rules, texts, cw = inputs.rules, inputs.texts, inputs.crosswalk
    csf, data, tally = Profile("csf", inputs.columns["csf"]), {"csf": {}, "external": []}, Tally()
    external = external_answers(inputs)
    planned = plan_priorities(inputs, "csf")
    row_of = {sid: rid for rid, row in inputs.rows["csf"].items() for sid in row["subcategories"]}
    done = set()
    for entry in inputs.csf_scope:
        rid = row_of.get(entry["subcategory_id"])
        if rid in done:          # a joined row: filled with its first outcome
            continue
        out = outcome_of(inputs, "csf", rid, planned) if rid else None
        if not out:
            tally.missing.append(entry["subcategory_id"])
            continue
        done.add(rid)
        row, answer, scored, o = out.row, out.answer, out.scored, out.o
        controls = iso_controls(row["subcategories"], cw["iso27001"])
        target_refs = []
        if controls:
            target_refs.append(texts["references_iso"].format(controls=", ".join(f"A.{c}" for c in controls)))
        if cw["pci"] is not None:
            pci_ids = sorted({c for x in row["subcategories"] for c in cw["pci"].get(x, [])}, key=numbered)
            if pci_ids:
                target_refs.append(texts["references_pci"].format(controls=", ".join(pci_ids)))
        todo = bullets(row, texts) or ([row["show"]] if text(row.get("show")) else [])
        for sid in row["subcategories"]:
            data["csf"][sid] = report_values(inputs, out, todo, "", "\n".join(target_refs))
            for threat, lvl in external.get(sid, []):
                why = (row.get("ai_matters_more") or {}).get(sid)
                data["external"].append({"subcategory": sid, "threat": threat, "level": lvl, "priority": o["priority"],
                                         "target": o["target"], **({"matters_more": why} if why else {})})
        values = {}
        if not scored["na"]:
            listed = [c for c in controls if c in inputs.soa]
            values = {
                "policies": out.written, "practices": out.practice, "roles": scored["cells"]["who"],
                "references": texts["references_iso"].format(controls=", ".join(f"A.{c}" for c in listed))
                if listed else texts["references_none"],
                "evidence": out.records, "target_priority": o["priority"], "target": o["target"],
                "target_policies": rules["target_levels"][str(o["target"])]["requires"],
                "target_practices": "\n".join(out.not_yet + todo),
                "target_roles": text(answer["values"].get(TEAM)),
                "target_references": "\n".join(target_refs) or texts["references_none"],
            }
        fill_outcome(inputs, csf, tally, out, values)
    for sid, answers in external.items():
        csf.put(sid, {"considerations": "\n".join(
            texts["considerations_na"].format(threat=t) if lvl is None else
            texts["considerations"].format(threat=t, level=lvl) for t, lvl in answers)})
    return csf, data, tally


def no_inventory(scored: dict, set_to: int) -> dict:
    """The inventory row (GOVERN 1.6) of a client with AI who listed no AI usage: the sheet is the inventory, so the
    level is lowered to set_to (scoring_rules.json evidence_lowering no_usage_listed)."""
    if scored["level"] <= set_to:
        return scored
    return {**scored, "level": set_to, "reasons": [*scored["reasons"], "no_usage_listed"], "review": False}


def fill_ai_rmf(inputs: ScoringInputs) -> tuple[Profile, dict, Tally]:
    """(the AI RMF profile; the values the reports read: {"ai_rmf": {outcome: values}}; its tally). Beyond what
    fill_outcome writes: the applicability layer, the current and target state, and the evidence; the inventory row
    lowered when no AI usage is listed (no_inventory); and the outcomes of the scope never asked, Included No with the
    scope's reason."""
    rules, texts, ai_intake = inputs.rules, inputs.texts, inputs.ai_intake
    ai, data, tally = Profile("ai_rmf", inputs.columns["ai_rmf"]), {"ai_rmf": {}}, Tally(not_asked=0)
    inventory = rules["evidence_lowering"]["no_usage_listed"]
    no_usages = inputs.has_ai and not inputs.usages
    reasons = {e["subcategory_id"]: e for bank in inputs.ai_scope.get("banks", {}).values() for e in bank}
    layer = rules["applicability"].get(ai_intake.get("role") or "none", rules["applicability"]["none"])
    asked, planned = set(), plan_priorities(inputs, "ai")
    for rid in inputs.rows["ai"]:
        out = outcome_of(inputs, "ai", rid, planned)
        if not out:
            tally.missing.extend(inputs.rows["ai"][rid]["subcategories"])
            continue
        row = out.row
        asked |= set(row["subcategories"])
        values = {}
        if not out.scored["na"]:
            if no_usages and inventory["row"] in row["subcategories"]:
                out = replace(out, scored=no_inventory(out.scored, inventory["set_to"]))
            practice, who, target = out.practice, out.scored["cells"]["who"], out.o["target"]
            state = "\n".join(line.format(practices=practice, who=who) for line in texts["current_state"].split("\n")
                              if not ("{practices}" in line and not practice or "{who}" in line and not who))
            target_state = [rules["target_levels"][str(target)]["requires"], *out.not_yet, *bullets(row, texts)]
            if text(row.get("show")):
                target_state.append(texts["target_state_evidence"].format(show=row["show"]))
            for sid in row["subcategories"]:
                data["ai_rmf"][sid] = report_values(inputs, out, bullets(row, texts), text(row.get("show")), "")
            values = {"layer": layer, "state": state, "target": target, "target_state": "\n".join(target_state),
                      "evidence": "\n".join(x for x in (out.written, out.records) if x)}
        fill_outcome(inputs, ai, tally, out, values)
    for sid, entry in reasons.items():
        if sid not in asked and not entry.get("questions"):
            tally.not_asked += ai.put(sid, {"included": "No", "rationale": entry["reason"]})
    return ai, data, tally


def score(run_dir: Path, book: Path) -> tuple[dict, list[Path], list[Path]]:
    """Writes the drafts, the profile data the reports read and score_note.md; returns ({"csf"|"ai": Tally}, inputs,
    outputs)."""
    inputs = load_run(run_dir, book)
    (csf, csf_data, csf_tally), (ai, ai_data, ai_tally) = fill_csf(inputs), fill_ai_rmf(inputs)
    tallies = {"csf": csf_tally, "ai": ai_tally}
    outputs = []
    for kind, profile in (("csf", csf), ("ai", ai)):
        path = run_file(run_dir, PROFILES[kind] + "_draft")
        profile.wb.save(path)
        outputs.append(path)
    scored_path = run_file(run_dir, "priority_scored")
    scored_path.write_text(json.dumps(priority_scored(inputs), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    outputs.append(scored_path)
    data_path = run_file(run_dir, "profile_data_draft")
    usage = {"ai_usage": {"listed": len({u["name"] for u in inputs.usages})}} if inputs.has_ai else {}
    data_path.write_text(json.dumps({"filled_questionnaire": {"name": book.name, "sha": audit.sha(book)},
                                     "csf": csf_data["csf"], "ai_rmf": ai_data["ai_rmf"],
                                     "external": csf_data["external"], **usage}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    note_path = run_file(run_dir, "score_note")
    names = {k: e["name"] for k, e in inputs.client.rules["entries"].items()}
    note_path.write_text(score_note(tallies, outputs, inputs.rules["priority_levels"], names,
                                    inputs.texts["no_usage_listed"] if usage and not usage["ai_usage"]["listed"] else ""),
                         encoding="utf-8")
    return tallies, [x for x in inputs.input_files if x.is_file()], [*outputs, data_path, note_path]


def priority_scored(inputs: ScoringInputs) -> dict:
    """priority_scored.json: each asked outcome's priority, target and simple line with the AI usage sheet, and the
    AI usages behind it, as priority_intake.json has them without (the answer check compares the two)."""
    out = {}
    for kind in ("csf", "ai"):
        for row in inputs.rows[kind].values():
            for sid in row["subcategories"]:
                o = inputs.client.outcome(sid)
                out[sid] = {"priority": o["priority"], "target": o["target"], "line": o["line"],
                            "usages": [u["name"] for u in o["usages"]]}
    return {"usages": sorted({u["name"] for u in inputs.usages}), "outcomes": out}


def score_note(tallies: dict, drafts: list[Path], levels: list[str], names: dict, usage_note: str = "") -> str:
    """The run's score note: counts, the rows lowered and the level 4 claims for review, each Critical row with where
    its directness, reach and worst case come from (one from an exception or an exposure rule is a judgement call to
    check), and how many rows each exposure rule raised or only explained."""
    frameworks = {"csf": "CSF", "ai": "AI RMF"}
    out = ["# Score note\n", "Drafts to review: " + ", ".join(p.name for p in drafts) + ". Levels are the client's "
           "Status, lowered where the answer does not support it; a level 4 claim stands, marked for review. In the "
           "drafts, a lowered level is filled orange and a level 4 claim yellow; each row's Notes say why.\n"]
    if usage_note:
        out.append(usage_note + "\n")
    entries = {}
    for kind, name in frameworks.items():
        n = tallies[kind]
        pr = ", ".join(f"{k} {n.priority[k]}" for k in reversed(levels) if k in n.priority)
        out += [f"## {name}\n", f"- Rows scored: {n.scored}" + (f" (priority: {pr})" if pr else ""),
                f"- Not applicable: {n.na}"]
        if n.not_asked is not None:
            out.append(f"- Not asked (Included No): {n.not_asked}")
        out += [f"- Lowered: {len(n.lowered)}", *[f"  - {x}" for x in n.lowered],
                f"- Level 4 for review: {len(n.review)}", *[f"  - {x}" for x in n.review],
                *([f"- Columns that disagree (local model): {len(n.disagree)}", *[f"  - {x}" for x in n.disagree]]
                  if n.disagree else []),
                f"- Critical: {len(n.critical)}", *[f"  - {x}" for x in n.critical]]
        if n.missing:   # subcategory ids, for both frameworks
            out.append("- Left out (not on the filled sheet, the rows file or the profile template): "
                       + ", ".join(n.missing))
        out.append("")
        for k, (raised, only) in n.entries.items():
            total = entries.setdefault(k, [0, 0])
            total[0], total[1] = total[0] + raised, total[1] + only
    if entries:
        out.append("## Exposure rules met\n")
        out += [f"- {names.get(k, k)}: raised {r}, reason only {e}" for k, (r, e) in sorted(entries.items())]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def accept(run_dir: Path) -> None:
    """Copy the reviewed drafts to their final names, with the profile data the reports read. Refused if a draft is
    missing or the filled questionnaire changed since the drafts were made (score again first)."""
    ev = audit.begin(audit.log_in(run_dir), "score_accept", {"run_dir": str(run_dir)})
    pairs = [(run_file(run_dir, k + "_draft"), run_file(run_dir, k)) for k in PROFILES.values()]
    data_draft, data_final = run_file(run_dir, "profile_data_draft"), run_file(run_dir, "profile_data")
    missing = [d.name for d in (*(d for d, _ in pairs), data_draft) if not d.is_file()]
    if missing:
        ev.fail(f"[score] ERROR: {', '.join(missing)} not found. Run score.py {run_dir} first.")
    data = json.loads(data_draft.read_text(encoding="utf-8"))
    book = run_file(run_dir, "filled_questionnaire")
    if audit.sha(book) != data["filled_questionnaire"]["sha"]:
        ev.fail(f"[score] ERROR: {book.name} changed after the drafts were made. Run score.py {run_dir} again and "
                "review the new drafts before accepting.")
    # Every final file is written under a temporary name first, then all are renamed into place, profile_data.json
    # last: a failure part-way leaves no half-written file, and the reports refuse profiles it does not match.
    temps = []
    for draft, final in pairs:
        tmp = final.with_name(final.name + ".tmp")
        shutil.copy(draft, tmp)
        temps.append((tmp, final))
    data["profiles"] = {final.name: audit.sha(tmp) for tmp, final in temps}
    tmp_data = data_final.with_name(data_final.name + ".tmp")
    tmp_data.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for tmp, final in [*temps, (tmp_data, data_final)]:
        os.replace(tmp, final)
    outputs = [*(f for _, f in pairs), data_final]
    ev.finish(inputs=[*(d for d, _ in pairs), data_draft, book], outputs=outputs, detail="drafts accepted")
    print(f"[score] accepted: {', '.join(f.name for f in outputs)} in {run_dir}")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Score the filled questionnaire into the self-rated CSF and AI RMF profiles: drafts to review "
                    "(<run_dir>/*_self_rated_draft.xlsx, score_note.md), then --accept to copy them to their final "
                    "names, the files the reports read.")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>, with filled_questionnaire_<Org>.xlsx")
    ap.add_argument("--accept", action="store_true", help="copy the reviewed drafts to their final names")
    args = ap.parse_args(argv)
    run_dir = Path(args.run_dir)
    if args.accept:
        return accept(run_dir)
    if not run_dir.is_dir():
        sys.exit(f"[score] ERROR: {run_dir} is not a folder.")
    ev = audit.begin(audit.log_in(run_dir), "score", {"run_dir": str(run_dir)})
    book = run_file(run_dir, "filled_questionnaire")
    if not book.is_file():
        ev.fail(f"[score] ERROR: {book} not found: check the answers first (check_answers.py; /score runs it).")
    wb = openpyxl.load_workbook(book)
    named = run_folder(wb, RUN_SHEET)
    if named != run_dir.name:
        ev.fail(f"[score] ERROR: {book.name} is not this run's questionnaire (its Run sheet names "
                f"{named!r}, not {run_dir.name!r}). Nothing written.")
    bad = sum(not scorable(line) for t in SHEETS.values() for line in A.read_lines(wb, t))
    if bad:
        ev.fail(f"[score] ERROR: {bad} rows of {book.name} have no valid Status: check the answers first (check_answers.py; /score runs it). "
                "Nothing written.")
    missing = P.missing_answers(P.answers_of(read_json(run_file(run_dir, "csf_intake")) or {},
                                             read_json(run_file(run_dir, "ai_intake")) or {}), P.load())
    if missing:
        ev.fail(f"[score] ERROR: the intake has no answer to {', '.join(missing)}: it was written by an older "
                "version. Run the intake again (intake.py write --replace), then the later steps. Nothing written.")
    tallies, inputs, outputs = score(run_dir, book)
    detail = "; ".join(f"{name}: {n.scored} rows scored, {len(n.lowered)} lowered, {len(n.review)} level 4 "
                       f"for review, {n.na} not applicable"
                       for name, n in (("CSF", tallies["csf"]), ("AI RMF", tallies["ai"])))
    ev.finish(inputs=inputs, outputs=outputs, detail=detail)
    print(f"[score] {detail}. Drafts: {', '.join(p.name for p in outputs[:2])}. Review them, then accept: "
          f"score.py {run_dir} --accept. Note: {outputs[-1]}")


if __name__ == "__main__":
    main()
