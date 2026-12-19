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
           sheets), the rows behind its sheets (csf_rows.json, ai_rows.json, external_rows.json), csf_scope.json and
           ai_scope.json, both intakes, and if present soa_parsed.json (read_soa.py) and prefill_cells.json
           (prefill.py); the ISO 27001 crosswalk, and PCI DSS if the client holds it (data/csf/crosswalks/); the
           profile templates (templates/); data/common/scoring_rules.json, profile_sheets.json, exposure_rules.json,
           data/csf/category_profiles.json, data/ai/category_profiles.json (priority.py), data/common/report_style.json
           (review_fills), data/ai/ai_usage_rules.json, data/ai/ai_areas.json (each area's AI threat, for the
           report's window)
Output:    <run_dir>/csf_profile_<Org>_self_rated_draft.xlsx, ai_rmf_profile_<Org>_self_rated_draft.xlsx,
           profile_data_draft.json (for each outcome the values the reports read: owner, what to do, proof,
           references, the priority with its simple line, its reason and the AI usages behind it; the External AI
           answers; for a client with AI, how many AI usages were listed; the filled questionnaire's hash) and
           score_note.md (counts, the rows lowered, the level 4 claims for review, each Critical row with where its
           facts come from, and how many rows each exposure rule raised or only explained). A rerun replaces only
           these. With --accept: the drafts copied to their final names (no _draft) and profile_data.json (with the
           final profiles' hashes), the only files Stage 3 reads.

Usage: .venv/bin/python ./scripts/score.py <run_dir>
       .venv/bin/python ./scripts/score.py <run_dir> --accept

Current level: Status (0-4) as a number, lowered where the answer does not support it (scoring_rules.json
evidence_lowering): 2 and up needs How you do it (the prefill's grey prompts do not count) and Evidence (the written
policy, procedure or plan), else 1; 3 and up needs Evidence that is not only the text the prefill took from the SoA
(prefill_cells.json), and Who does it, else 2. Level
4 stands, marked for review. Not applicable: Included No, How you do it as the Rationale, the rest blank. A joined row
gives both outcomes the same values.

Priority and target: priority.py, one method for CSF and AI RMF, from the intake and, on AI RMF outcomes, the AI usage
sheet (a usage whose name starts with "Example" is skipped); a regulated, certified or essential-services client aims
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

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from config import (QUESTIONNAIRE_LAYOUT, AI_AREAS, AI_USAGE_RULES, CATEGORY_PROFILES, CSF_CROSSWALKS,  # noqa: E402
                    EXPOSURE_RULES, PROFILE_SHEETS, PROFILE_TEMPLATES, PROFILE_WORDING, REPORT_STYLE, SCORING_RULES,
                    run_file)
from cells import put_text, run_folder, text  # noqa: E402
from check_answers import NA, PROMPTS, TEXT  # noqa: E402
import audit  # noqa: E402
import priority as P  # noqa: E402

AREAS = AI_AREAS
SYSTEMS_SHEET = AI_USAGE_RULES
CROSSWALKS = CSF_CROSSWALKS
PROFILES = {"csf": "csf_profile", "ai": "ai_rmf_profile"}   # score.py's profile keys -> config.py's (RUN_FILES)
SHEETS = QUESTIONNAIRE_LAYOUT["sheets"]
ROWS = {k: f"{k}_rows" for k in SHEETS}   # RUN_FILES keys (pick_questions.py writes them)
HEADER_ROW, RUN_SHEET = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["run_sheet"]
STATUS, HOW, TEAM, WHO, EVIDENCE = (QUESTIONNAIRE_LAYOUT["columns"][k] for k in ("status", "how", "team", "who", "evidence"))
ANNEX = "Annex A Controls: "


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def numbered(control: str) -> tuple:
    """'5.15' or '7.2.5.1' -> its parts as numbers, so 5.2 sorts before 5.15 (a part that is not a number, after)."""
    return tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in control.split("."))


def read_sheet(wb, title: str) -> dict:
    """{row id: {header: value}} of a shown question sheet."""
    if title not in wb.sheetnames or wb[title].sheet_state != "visible":
        return {}
    ws = wb[title]
    cols = [c.value for c in ws[HEADER_ROW]]
    out = {}
    for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        row = dict(zip(cols, values))
        if text(row.get("Subcategory")):
            out[text(row["Subcategory"])] = row
    return out


def read_usages(wb, inventory: dict) -> list[dict]:
    """The AI usage sheet as priority.py takes it: one usage per row, {name, area (its AI area id), answers (each
    column's value as written)}. A row with no name, or a name starting with "Example", is skipped."""
    if inventory["sheet"] not in wb.sheetnames:
        return []
    ws = wb[inventory["sheet"]]
    cols = [c.value for c in ws[HEADER_ROW]]
    area_of = {label: a for a, label in inventory["areas"].items()}
    out = []
    for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        row = dict(zip(cols, values))
        name = text(row.get(inventory["usage_column"]))
        if not name or name.startswith("Example"):
            continue
        out.append({"name": name, "area": area_of.get(text(row.get(inventory["area_column"]))),
                    "answers": {h: text(v) for h, v in row.items() if h}})
    return out


def how_text(value) -> str:
    """How you do it without the prefill's prompts (lines starting with a prompt marker)."""
    return "\n".join(line for line in text(value).splitlines() if not line.strip().startswith(PROMPTS)).strip()


def level_of(answer: dict, prefilled: dict, rules: dict) -> dict:
    """The row's level: {"na": True} or {"claimed", "level", "reasons", "review"} (scoring_rules.json
    evidence_lowering: a check that fails from its from_level keeps the level below it)."""
    status = text(answer.get(STATUS))
    if status == NA:
        return {"na": True}
    claimed = int(status.split()[0])
    evidence, soa = text(answer.get(EVIDENCE)), text(prefilled.get(EVIDENCE))
    fails = {"no_process": not how_text(answer.get(HOW)), "no_evidence": not evidence,
             "soa_only": bool(evidence) and evidence == soa, "no_owner": not text(answer.get(WHO))}
    checks = rules["evidence_lowering"]
    reasons = [k for k, failed in fails.items() if failed and claimed >= checks[k]["from_level"]]
    level = min([claimed] + [checks[k]["from_level"] - 1 for k in reasons])
    return {"na": False, "claimed": claimed, "level": level, "reasons": reasons,
            "review": level == claimed and level >= rules["review_from_level"]}


def plan_priorities(run: dict, kind: str) -> dict:
    """{row id: the outcome (priority.py Client.outcome) of every answered row of `kind` ("csf" or "ai")}: a joined
    row takes the higher of its outcomes."""
    out = {}
    for rid, row in run["rows"][kind].items():
        found = [run["client"].outcome(sid) for sid in row["subcategories"]]
        if found:
            out[rid] = max(found, key=lambda o: o["level"])
    return out


def priority_of(o: dict, run: dict) -> dict:
    """What the report's outcome window shows of the priority (profile_data.json): line, the priority and target;
    simple, the simple line; why, the reason's other lines in plain words; detail, the same in the reviewer's words, as
    in the Notes column (so the window can leave them out of the notes it shows); systems, the AI usages behind it ({name, reason, area,
    threat}: the answer that set its level, and its area's name and AI threat, ai_areas.json)."""
    return {"line": run["texts"]["priority"].format(priority=o["priority"], target=o["target"]),
            "simple": o["line"], "why": o["plain"], "detail": o["detail"],
            "systems": [{**u, "area": run["area_names"].get(u["area"], ""), "threat": run["threats"].get(u["area"], "")}
                        for u in o["usages"]]}


def notes(sid: str, row: dict, scored: dict, o: dict, texts: dict) -> str:
    """The Notes cell: the priority and target and the reason (the simple line is the Rationale), one item per line;
    then any lowering, a level 4 claim for review, and the outcome it is answered together with."""
    out = [texts["priority"].format(priority=o["priority"], target=o["target"]), *o["detail"]]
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


def load_run(run_dir: Path, book: Path) -> dict:
    """Everything one scoring run reads: the rules, the run's files, the answers and the client's priority inputs."""
    pr = P.load()
    rules, wording = pr["scoring"], pr["wording"]
    style = json.loads(REPORT_STYLE.read_text(encoding="utf-8"))
    intake = load(run_file(run_dir, "csf_intake")) or {}
    ai_intake = load(run_file(run_dir, "ai_intake")) or {}
    rows = {k: {r["row_id"]: r for r in (load(run_file(run_dir, f)) or [])} for k, f in ROWS.items()}
    soa_doc = load(run_file(run_dir, "soa_parsed"))
    crosswalk = {"iso27001": json.loads((CROSSWALKS / "olir_iso27001.json").read_text(encoding="utf-8"))["csf_to_controls"]}
    crosswalk["pci"] = json.loads((CROSSWALKS / "olir_pcidss.json").read_text(encoding="utf-8"))["csf_to_controls"] \
        if "pci_dss" in intake.get("certs", []) else None
    wb = openpyxl.load_workbook(book)
    inventory = pr["sheet"]
    usages = read_usages(wb, inventory)
    inputs = [book, *(run_file(run_dir, k) for k in (*ROWS.values(), "csf_scope", "ai_scope", "csf_intake",
                                                        "ai_intake", "soa_parsed", "prefill_cells")),
              SCORING_RULES, PROFILE_WORDING, EXPOSURE_RULES, *CATEGORY_PROFILES.values(), REPORT_STYLE,
              SYSTEMS_SHEET, AREAS]
    return {
        "rules": rules, "texts": {**wording["cells"], **wording["reason_texts"],
                                  "lowered_reasons": wording["lowered_reasons"]},
        "columns": wording["columns"], "intake": intake, "ai_intake": ai_intake, "rows": rows,
        "client": P.Client(P.answers_of(intake, ai_intake), usages, pr),
        "has_ai": ai_intake.get("ai_in_use") == rules["ai_usage_limits"]["when_ai_in_use"],
        "csf_scope": load(run_file(run_dir, "csf_scope")) or [], "ai_scope": load(run_file(run_dir, "ai_scope")) or {},
        "soa": {c["control_id"].removeprefix(ANNEX) for c in soa_doc["controls"] if c["control_id"].startswith(ANNEX)}
        if soa_doc else set(),
        "prefill": load(run_file(run_dir, "prefill_cells")) or {}, "crosswalk": crosswalk,
        "answers": {k: read_sheet(wb, title) for k, title in SHEETS.items()},
        "usages": usages, "inventory": inventory, "area_names": inventory["areas"],
        "threats": {a["id"]: a.get("threat", "") for a in json.loads(AREAS.read_text(encoding="utf-8"))["ai_areas"]},
        "fills": {k: v.lstrip("#") for k, v in style["review_fills"].items()}, "inputs": inputs,
        "note": {"csf": {"scored": 0, "na": 0, "lowered": [], "review": [], "missing": [], "priority": {},
                         "critical": []},
                 "ai": {"scored": 0, "na": 0, "lowered": [], "review": [], "missing": [], "priority": {},
                        "critical": [], "not_asked": 0},
                 "entries": {}},
        "data": {"csf": {}, "ai_rmf": {}, "external": []},
    }


def scored_row(run: dict, kind: str, rid: str):
    """(row, answer, level) of one answered row, or None if it is not on both the sheet and the rows file."""
    row, answer = run["rows"][kind].get(rid), run["answers"][kind].get(rid)
    if row is None or answer is None:
        return None
    return row, answer, level_of(answer, run["prefill"].get(SHEETS[kind], {}).get(rid, {}), run["rules"])


def tally(run: dict, kind: str, rid: str, scored: dict, o: dict | None) -> None:
    n, texts = run["note"][kind], run["texts"]
    if scored["na"]:
        n["na"] += 1
        return
    n["scored"] += 1
    priority = o["priority"]
    n["priority"][priority] = n["priority"].get(priority, 0) + 1
    if o["level"] == len(run["rules"]["priority_levels"]):
        src = o["sources"]
        n["critical"].append(f"{rid}: directness from {src['directness']}, reach from {src['reach']}, worst case from "
                             + ", ".join(sorted(set(src["worst_case"].values()))))
    for k, raised in o["entries"]:
        counts = run["note"]["entries"].setdefault(k, [0, 0])
        counts[0 if raised else 1] += 1
    if scored["reasons"]:
        n["lowered"].append(f"{rid}: {scored['claimed']} to {scored['level']} "
                            f"({', '.join(texts['lowered_reasons'][r] for r in scored['reasons'])})")
    if scored["review"]:
        n["review"].append(rid)


def fill_of(run: dict, scored: dict) -> str | None:
    fills = run["fills"]
    return fills["lowered"] if scored["reasons"] else fills["level_4_review"] if scored["review"] else None


def owner_of(answer: dict) -> str:
    """The client's own Who does it; our Suggested team when they left it blank."""
    return text(answer.get(WHO)) or text(answer.get(TEAM))


def bullets(row: dict, texts: dict) -> list[str]:
    return [texts["target_state_bullet"].format(bullet=b) for b in row.get("bullets", [])]


def external_answers(run: dict) -> dict:
    """{CSF subcategory: [(threat, level or None if not applicable)]} from the External AI sheet."""
    out = {}
    for rid in run["rows"]["external"]:
        got = scored_row(run, "external", rid)
        if got:
            row, answer, scored = got
            for sid in row["subcategories"]:
                out.setdefault(sid, []).append((row["label"], None if scored["na"] else scored["level"]))
    return out


def fill_csf(run: dict) -> Profile:
    """The CSF profile, and for each outcome the values the reports read (run["data"]["csf"], ["external"])."""
    rules, texts, cw = run["rules"], run["texts"], run["crosswalk"]
    csf = Profile("csf", run["columns"]["csf"])
    external = external_answers(run)
    planned = plan_priorities(run, "csf")
    row_of = {sid: rid for rid, row in run["rows"]["csf"].items() for sid in row["subcategories"]}
    done = set()
    for entry in run["csf_scope"]:
        rid = row_of.get(entry["subcategory_id"])
        got = scored_row(run, "csf", rid) if rid else None
        if not got:
            run["note"]["csf"]["missing"].append(entry["subcategory_id"])
            continue
        if rid in done:
            continue
        done.add(rid)
        row, answer, scored = got
        how = how_text(answer.get(HOW))
        o = planned[rid]
        priority, target = o["priority"], o["target"]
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
            run["data"]["csf"][sid] = {"owner": owner_of(answer), "todo": todo, "proof": "",
                                       "references": "\n".join(target_refs),
                                       "priority": priority_of(o, run)}
            for threat, lvl in external.get(sid, []):    # an External AI threat takes its CSF outcome's priority
                run["data"]["external"].append({"subcategory": sid, "threat": threat, "level": lvl,
                                                "priority": priority, "target": target})
        tally(run, "csf", rid, scored, o)
        if scored["na"]:
            for sid in row["subcategories"]:
                csf.put(sid, {"included": "No", "rationale": how})
            continue
        listed = [c for c in controls if c in run["soa"]]
        for sid in row["subcategories"]:
            placed = csf.put(sid, {
                "included": "Yes", "rationale": o["line"], "priority": priority,
                "status": scored["level"], "policies": how, "practices": how, "roles": text(answer.get(WHO)),
                "references": texts["references_iso"].format(controls=", ".join(f"A.{c}" for c in listed))
                if listed else texts["references_none"],
                "evidence": text(answer.get(EVIDENCE)), "target_priority": priority, "target": target,
                "target_policies": rules["target_levels"][str(target)]["requires"],
                "target_practices": "\n".join(todo),
                "target_roles": text(answer.get(TEAM)),
                "target_references": "\n".join(target_refs) or texts["references_none"],
                "notes": notes(sid, row, scored, o, texts),
            }, fill_of(run, scored))
            if not placed:
                run["note"]["csf"]["missing"].append(sid)
    for sid, answers in external.items():
        csf.put(sid, {"considerations": "\n".join(
            texts["considerations_na"].format(threat=t) if lvl is None else
            texts["considerations"].format(threat=t, level=lvl) for t, lvl in answers)})
    return csf


def no_inventory(scored: dict, set_to: int) -> dict:
    """The inventory row (GOVERN 1.6) of a client with AI who listed no AI usage: the sheet is the inventory, so the
    level is lowered to set_to (scoring_rules.json evidence_lowering no_usage_listed)."""
    if scored["level"] <= set_to:
        return scored
    return {**scored, "level": set_to, "reasons": [*scored["reasons"], "no_usage_listed"], "review": False}


def fill_ai_rmf(run: dict) -> Profile:
    """The AI RMF profile, and for each outcome the values the reports read (run["data"]["ai_rmf"])."""
    rules, texts, ai_intake = run["rules"], run["texts"], run["ai_intake"]
    ai = Profile("ai_rmf", run["columns"]["ai_rmf"])
    has_ai, inventory = run["has_ai"], rules["evidence_lowering"]["no_usage_listed"]
    reasons = {e["subcategory_id"]: e for bank in run["ai_scope"].get("banks", {}).values() for e in bank}
    layer = rules["applicability"].get(ai_intake.get("role") or "none", rules["applicability"]["none"])
    asked, planned = set(), plan_priorities(run, "ai")
    for rid in run["rows"]["ai"]:
        got = scored_row(run, "ai", rid)
        if not got:
            run["note"]["ai"]["missing"].append(rid)
            continue
        row, answer, scored = got
        asked |= set(row["subcategories"])
        how, who = how_text(answer.get(HOW)), text(answer.get(WHO))
        if scored["na"]:
            tally(run, "ai", rid, scored, None)
            for sid in row["subcategories"]:
                ai.put(sid, {"included": "No", "rationale": how})
            continue
        o = planned[rid]
        priority, target = o["priority"], o["target"]
        if has_ai and not run["usages"] and inventory["row"] in row["subcategories"]:
            scored = no_inventory(scored, inventory["set_to"])
        tally(run, "ai", rid, scored, o)
        state = "\n".join(line.format(how=how, who=who) for line in texts["current_state"].split("\n")
                          if not ("{how}" in line and not how or "{who}" in line and not who))
        target_state = [rules["target_levels"][str(target)]["requires"], *bullets(row, texts)]
        if text(row.get("show")):
            target_state.append(texts["target_state_evidence"].format(show=row["show"]))
        for sid in row["subcategories"]:
            run["data"]["ai_rmf"][sid] = {"owner": owner_of(answer), "todo": bullets(row, texts),
                                          "proof": text(row.get("show")), "references": "",
                                          "priority": priority_of(o, run)}
            placed = ai.put(sid, {
                "included": "Yes", "rationale": o["line"], "priority": priority, "layer": layer,
                "status": scored["level"], "state": state, "target": target, "target_state": "\n".join(target_state),
                "evidence": text(answer.get(EVIDENCE)),
                "notes": notes(sid, row, scored, o, texts),
            }, fill_of(run, scored))
            if not placed:
                run["note"]["ai"]["missing"].append(sid)
    for sid, entry in reasons.items():
        if sid not in asked and not entry.get("questions"):
            run["note"]["ai"]["not_asked"] += ai.put(sid, {"included": "No", "rationale": entry["reason"]})
    return ai


def score(run_dir: Path, book: Path) -> tuple[dict, list[Path], list[Path]]:
    """Writes the drafts, the profile data the reports read and score_note.md; returns (counts, inputs, outputs)."""
    run = load_run(run_dir, book)
    outputs = []
    for kind, profile in (("csf", fill_csf(run)), ("ai", fill_ai_rmf(run))):
        path = run_file(run_dir, PROFILES[kind] + "_draft")
        profile.wb.save(path)
        outputs.append(path)
    data_path = run_file(run_dir, "profile_data_draft")
    usage = {"ai_usage": {"listed": len({u["name"] for u in run["usages"]})}} if run["has_ai"] else {}
    data_path.write_text(json.dumps({"filled_questionnaire": {"name": book.name, "sha": audit.sha(book)},
                                     **run["data"], **usage}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    note_path = run_file(run_dir, "score_note")
    names = {k: e["name"] for k, e in run["client"].rules["entries"].items()}
    note_path.write_text(score_note(run["note"], outputs, run["rules"]["priority_levels"], names,
                                    run["texts"]["no_usage_listed"] if usage and not usage["ai_usage"]["listed"] else ""),
                         encoding="utf-8")
    return run["note"], [x for x in run["inputs"] if x.is_file()], [*outputs, data_path, note_path]


def score_note(note: dict, drafts: list[Path], levels: list[str], names: dict, usage_note: str = "") -> str:
    """The run's score note: counts, the rows lowered and the level 4 claims for review, each Critical row with where
    its directness, reach and worst case come from (one from an exception or an exposure rule is a judgement call to
    check), and how many rows each exposure rule raised or only explained."""
    frameworks = {"csf": "CSF", "ai": "AI RMF"}
    out = ["# Score note\n", "Drafts to review: " + ", ".join(p.name for p in drafts) + ". Levels are the client's "
           "Status, lowered where the answer does not support it; a level 4 claim stands, marked for review. In the "
           "drafts, a lowered level is filled orange and a level 4 claim yellow; each row's Notes say why.\n"]
    if usage_note:
        out.append(usage_note + "\n")
    for kind, name in frameworks.items():
        n = note[kind]
        pr = ", ".join(f"{k} {n['priority'][k]}" for k in reversed(levels) if k in n["priority"])
        out += [f"## {name}\n", f"- Rows scored: {n['scored']}" + (f" (priority: {pr})" if pr else ""),
                f"- Not applicable: {n['na']}"]
        if "not_asked" in n:
            out.append(f"- Not asked (Included No): {n['not_asked']}")
        out += [f"- Lowered: {len(n['lowered'])}", *[f"  - {x}" for x in n["lowered"]],
                f"- Level 4 for review: {len(n['review'])}", *[f"  - {x}" for x in n["review"]],
                f"- Critical: {len(n['critical'])}", *[f"  - {x}" for x in n["critical"]]]
        if n["missing"]:
            out.append("- Left out (not on the filled sheet, the rows file or the profile template): "
                       + ", ".join(n["missing"]))
        out.append("")
    if note["entries"]:
        out.append("## Exposure rules met\n")
        out += [f"- {names.get(k, k)}: raised {r}, reason only {e}" for k, (r, e) in sorted(note["entries"].items())]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def accept(run_dir: Path) -> None:
    """Copy the reviewed drafts to their final names, with the profile data the reports read. Refused if a draft is
    missing or the filled questionnaire changed since the drafts were made (score again first)."""
    ev = audit.begin(audit.run_log(run_dir), "score_accept", {"run_dir": str(run_dir)})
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
    ev = audit.begin(audit.run_log(run_dir), "score", {"run_dir": str(run_dir)})
    book = run_file(run_dir, "filled_questionnaire")
    if not book.is_file():
        ev.fail(f"[score] ERROR: {book} not found: check the answers first (check_answers.py; /score runs it).")
    wb = openpyxl.load_workbook(book)
    named = run_folder(wb, RUN_SHEET)
    if named != run_dir.name:
        ev.fail(f"[score] ERROR: {book.name} is not this run's questionnaire (its Run sheet names "
                f"{named!r}, not {run_dir.name!r}). Nothing written.")
    bad = sum(text(r.get(STATUS)) not in QUESTIONNAIRE_LAYOUT["status_values"]
              for t in SHEETS.values() for r in read_sheet(wb, t).values())
    if bad:
        ev.fail(f"[score] ERROR: {bad} rows of {book.name} have no valid Status: check the answers first (check_answers.py; /score runs it). "
                "Nothing written.")
    missing = P.missing_answers(P.answers_of(load(run_file(run_dir, "csf_intake")) or {},
                                             load(run_file(run_dir, "ai_intake")) or {}), P.load())
    if missing:
        ev.fail(f"[score] ERROR: the intake has no answer to {', '.join(missing)}: it was written by an older "
                "version. Run the intake again (intake.py write --replace), then the later steps. Nothing written.")
    note, inputs, outputs = score(run_dir, book)
    detail = "; ".join(f"{name}: {n['scored']} rows scored, {len(n['lowered'])} lowered, {len(n['review'])} level 4 "
                       f"for review, {n['na']} not applicable"
                       for name, n in (("CSF", note["csf"]), ("AI RMF", note["ai"])))
    ev.finish(inputs=inputs, outputs=outputs, detail=detail)
    print(f"[score] {detail}. Drafts: {', '.join(p.name for p in outputs[:2])}. Review them, then accept: "
          f"score.py {run_dir} --accept. Note: {outputs[-1]}")


if __name__ == "__main__":
    main()
