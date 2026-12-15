"""
Scores the filled questionnaire into the two self-rated profiles: the CSF 2.0 Organizational Profile and the AI RMF
profile, as drafts for a person to review, then (--accept) as the final files Stage 3 reads.

Why:       the client's Status is a claim. Fixed rules turn it into a level the answer supports (a level with nothing
           behind it is lowered, a level 4 claim is marked for review), give each outcome a priority and a target from
           the client's own intake and AI usage, and lay it out in the NIST profile templates. The script decides
           nothing: every rule and text is in data/common/scoring_rules.json, and a person reviews the drafts.
Called by: /score, or from the shell
Input:     <run_dir>/filled_questionnaire_<Org>.xlsx (check_answers.py; its CSF, AI RMF, External AI and AI usage
           sheets, or the legacy AI systems sheet of an older workbook), the rows behind its sheets (csf_rows.json, ai_rows.json, external_rows.json), csf_scope.json and
           ai_scope.json, both intakes, and if present soa_parsed.json (read_soa.py) and prefill_cells.json
           (prefill.py); the ISO 27001 crosswalk, and PCI DSS if the client holds it (data/csf/crosswalks/); the
           profile templates (templates/); data/common/scoring_rules.json, data/common/report_style.json
           (review_fills), data/ai/ai_systems_sheet.json (ai_priority.py), data/ai/area_client_labels.json,
           data/ai/ai_areas.json (each area's AI threat, for the report's window)
Output:    <run_dir>/csf_profile_<Org>_self_rated_draft.xlsx, ai_rmf_profile_<Org>_self_rated_draft.xlsx,
           profile_data_draft.json (for each outcome the values the reports read: owner, what to do, proof,
           references, the priority with its reasons and the AI usages behind it; the External AI answers; for a
           client with AI, how many AI usages were listed; the filled questionnaire's hash) and score_note.md
           (counts, the rows lowered and the level 4 claims for review). A rerun replaces only these. With --accept: the drafts copied
           to their final names (no _draft) and profile_data.json (with the final profiles' hashes), the only files
           Stage 3 reads.

Usage: .venv/bin/python ./scripts/score.py <run_dir>
       .venv/bin/python ./scripts/score.py <run_dir> --accept

Current level: Status as a number, lowered where the answer does not support it (scoring_rules.json lowering): 2 and
up needs How you do it (the prefill's grey prompts do not count), else 1; 3 and up needs Evidence that is not only the
text the prefill took from the SoA (prefill_cells.json), and Who does it, else 2. Level 4 stands, marked for review.
Not applicable: Included No, How you do it as the Rationale, the rest blank. A joined row gives both outcomes the same
values.

Priority (scoring_rules.json priority): an outcome has the impacts its row marks Yes (if it marked any impact Yes or
No), else its own (the bank's; an AI RMF row's, its areas') and its sector's (blank_impacts: the sector's weight). Each impact gets a level from the intake
(data held, committed recovery time), or, on an AI RMF outcome an AI usage reaches, from the worst of those usages
(ai_priority.py: each usage's answers on the outcome's impacts; a usage whose name starts with "Example" is skipped;
the Notes name each usage and the answers that set its level). The outcome takes the highest. Governance (CSF GV,
AI RMF GOVERN) is not scored on impacts: it borrows the level of the outcomes it supports in the accepted dependency
tree (data/common/dependencies.json): the highest of those it blocks (order, move), the level most of those it runs
in parallel with have, else the level most outcomes outside governance have. With no AI usage listed, the AI RMF
outcomes keep their intake priority and the inventory row (GOVERN 1.6) is lowered to 1. An External AI threat takes
the higher of its CSF outcome's priority and its own. Target: per priority (targets).

Owner (profile data): the client's Who does it, else the Suggested team. External AI answers are kept whatever the
CSF row's own answer, Not applicable included: a threat with no control in place is still a gap.

Exit 1, writing nothing, if the filled questionnaire is missing (check_answers.py first; /score runs it), names another run folder,
or has a row without a valid Status; with --accept, if a draft is missing or the filled questionnaire changed after
the drafts were made (score again). Every refusal is in the run's audit.jsonl.
"""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).parent))
from config import (QUESTIONNAIRE_LAYOUT, AI_AREA_LABELS, AI_AREAS, AI_SYSTEMS_SHEET, CSF_CROSSWALKS, DEPENDENCIES,  # noqa: E402
                    PROFILE_SHEETS, PROFILE_TEMPLATES, REPORT_STYLE, SCORING_RULES, run_file)
from cells import put_text, run_folder, text  # noqa: E402
from check_answers import NA, PROMPTS, TEXT  # noqa: E402
import ai_priority  # noqa: E402
import audit  # noqa: E402
import dependencies as D  # noqa: E402

AREA_LABELS = AI_AREA_LABELS
AREAS = AI_AREAS
SYSTEMS_SHEET = AI_SYSTEMS_SHEET
DEPENDENCY_TREE = DEPENDENCIES
CROSSWALKS = CSF_CROSSWALKS
PROFILES = {"csf": "csf_profile", "ai": "ai_rmf_profile"}   # score.py's profile keys -> config.py's (RUN_FILES)
SHEETS = QUESTIONNAIRE_LAYOUT["sheets"]
ROWS = {k: f"{k}_rows" for k in SHEETS}   # RUN_FILES keys (pick_questions.py writes them)
HEADER_ROW, RUN_SHEET = QUESTIONNAIRE_LAYOUT["header_row"], QUESTIONNAIRE_LAYOUT["run_sheet"]
STATUS, HOW, TEAM, WHO, EVIDENCE = (QUESTIONNAIRE_LAYOUT["columns"][k] for k in ("status", "how", "team", "who", "evidence"))
ANNEX = "Annex A Controls: "
AREAS_IN_REASON = re.compile(r"; areas (.+)$")       # pick_questions.py: "Picked by role (...); areas A, B"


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


def read_usages(wb, inventory: dict, labels: dict) -> list[dict]:
    """The AI usage sheet as ai_priority.py takes it (its module header): one usage per row, the areas it reaches from
    its Area, `always`, its assets choice and `reach` (ai_systems_sheet.json). A workbook written before the AI usage
    sheet has the legacy AI systems sheet instead: a Yes column per AI area. A row with no name, or a name starting
    with "Example", is skipped."""
    legacy = inventory.get("legacy", {})
    if inventory["sheet"] in wb.sheetnames:
        spec, layout = inventory, "current"
    elif legacy.get("sheet") in wb.sheetnames:
        spec, layout = legacy, "legacy"
    else:
        return []
    ws = wb[spec["sheet"]]
    cols = [c.value for c in ws[HEADER_ROW]]
    area_of = {label: a for a, label in inventory["areas"].items()}
    out = []
    for values in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        row = dict(zip(cols, values))
        name = text(row.get(spec["usage_column"] if layout == "current" else spec["system_column"]))
        if not name or name.startswith("Example"):
            continue
        answers = {h: text(row.get(h)) for h in spec["criticality"]}
        if layout == "current":
            area = area_of.get(text(row.get(inventory["area_column"])))
            asset_areas = inventory["assets"].get(text(row.get(inventory["assets_column"])), [])
            areas = [*([area] if area else []), *inventory["always"], *asset_areas]
            for header, by_value in inventory.get("reach", {}).items():
                areas += by_value.get(answers.get(header, ""), [])
        else:
            areas = [a for a, label in labels.items() if text(row.get(label)).lower() == "yes"]
            area = next((a for a in inventory["areas"] if a in areas), None)
            asset_areas = []
        out.append({"name": name, "layout": layout, "area": area, "areas": list(dict.fromkeys(areas)),
                    "asset_areas": asset_areas, "answers": answers})
    return out


def how_text(value) -> str:
    """How you do it without the prefill's prompts (lines starting with a prompt marker)."""
    return "\n".join(line for line in text(value).splitlines() if not line.strip().startswith(PROMPTS)).strip()


def level_of(answer: dict, prefilled: dict, rules: dict) -> dict:
    """The row's level: {"na": True} or {"claimed", "level", "reasons", "review"}."""
    status = text(answer.get(STATUS))
    if status == NA:
        return {"na": True}
    claimed = int(status.split()[0])
    evidence, soa = text(answer.get(EVIDENCE)), text(prefilled.get(EVIDENCE))
    fails = {"no_how": not how_text(answer.get(HOW)), "no_evidence": not evidence,
             "soa_only": bool(evidence) and evidence == soa, "no_owner": not text(answer.get(WHO))}
    reasons = [k for k, failed in fails.items() if failed and claimed >= rules["lowering"][k]]
    level = min([claimed] + [rules["lowering"][k] - 1 for k in reasons])
    return {"na": False, "claimed": claimed, "level": level, "reasons": reasons,
            "review": level == claimed and level >= rules["review_level"]}


def row_impacts(answer: dict, default: list) -> list[str]:
    """The impacts the row marks Yes, if it marked any impact Yes or No; else `default`."""
    marks = {k: text(answer.get(f"{name} impact (Yes/No)")).lower() for k, name in TEXT["impact_columns"].items()}
    return [k for k, v in marks.items() if v == "yes"] if any(marks.values()) else list(default or [])


def blank_impacts(own: list, intake: dict, rules: dict) -> list[str]:
    """The impacts a row the client left blank takes: its own (what the outcome is about: the bank's, or for an AI RMF
    row its areas') and its sector's (scoring_rules.json priority.blank_impacts): the sector's weight."""
    p = rules["priority"]
    return list(dict.fromkeys([*(own or []), *p["blank_impacts"].get(intake.get("sector"), p["blank_impacts_default"])]))


def impact_priority(impacts: list, intake: dict, rules: dict) -> tuple[str, list[str]]:
    """(priority, why) of these impacts through the intake (scoring_rules.json priority.impacts): the highest."""
    p, texts = rules["priority"], rules["texts"]
    if not impacts:
        return p["no_impact"], [texts["why"]["none"]]
    words = {"data": p["words"]["data_sensitivity"].get(intake.get("data_sensitivity"), ""),
             "criticality": p["words"]["business_criticality"].get(intake.get("business_criticality"), "")}
    levels = {k: rule["levels"].get(intake.get(rule["from"]), rule["default"])
              for k, rule in p["impacts"].items() if k in impacts}
    top = max(levels.values(), key=p["levels"].index)
    return top, [texts["why"][k].format(**words) for k, lvl in levels.items() if lvl == top]


def usage_reason(detail: dict, texts: dict) -> str:
    """Which answers set a usage's level: "Legal or regulatory trouble: A regulator could act or fine us"."""
    return ", ".join(texts["why"]["ai_reason"].format(column=c, value=v) if v else
                     texts["why"]["ai_blank"].format(column=c) for c, v in detail["columns"])


def ai_why(why: list, texts: dict) -> list[tuple[str, dict | None]]:
    """[(the reason's text, the usage behind it or None)] for ai_priority.py's why entries."""
    out = {}
    for _, name, detail in why:
        reason = usage_reason(detail, texts)
        line = texts["why"]["ai_system"].format(system=name, reason=reason)
        out.setdefault(line, {"name": name, "reason": reason, "area": detail.get("area")})
    return list(out.items())


def row_priority(row: dict, answer: dict, intake: dict, rules: dict, ai: dict | None = None) -> tuple[str, list, list]:
    """(priority, why, usages) of an impact outcome: its impacts (the row's marks, else its own and its sector's) through the
    intake; on an AI RMF row an AI usage reaches (ai: {"usages", "ctx"}), through the worst of those usages instead.
    usages: the AI usages behind the priority ({name, reason, area}), for the report's window."""
    impacts = row_impacts(answer, blank_impacts(row.get("impact"), intake, rules))
    if ai:
        level, why = ai_priority.outcome_level(row["subcategories"], impacts, ai["usages"], ai["ctx"], ai.get("rules"))
        if level:
            reasons = ai_why(why, rules["texts"])
            return level, [t for t, _ in reasons], [u for _, u in reasons]
    level, why = impact_priority(impacts, intake, rules)
    return level, why, []


def framework_of(sid: str) -> str:
    return "csf" if re.match(r"^[A-Z]{2}\.", sid) else "ai_rmf"


def function_of(sid: str) -> str:
    return sid[:2] if framework_of(sid) == "csf" else sid.split()[0]


def most_common(levels: list[str], order: list[str]) -> str:
    """The level most outcomes have; a tie goes to the higher level."""
    counts = {lvl: levels.count(lvl) for lvl in set(levels)}
    return max(counts, key=lambda lvl: (counts[lvl], order.index(lvl)))


def id_list(ids: list[str], texts: dict, shown: int = 3) -> str:
    ids = sorted(dict.fromkeys(ids), key=numbered)
    if len(ids) <= shown:
        return ", ".join(ids)
    return texts["why"]["more"].format(ids=", ".join(ids[:shown]), n=len(ids) - shown)


def governance(levels: dict, governed: list, framework: str, rules: dict, links: list) -> dict:
    """{governance subcategory: (level, why)}: borrowed from the outcomes it supports in the dependency tree (the
    module header). levels: {subcategory: priority} of the framework's impact outcomes in scope."""
    p, texts = rules["priority"], rules["texts"]
    order, g = p["levels"], p["governance"]
    links = [x for x in links if x["framework"] == framework and x["kind"] in g["kinds"]]
    every = [*levels, *governed]
    default = most_common(list(levels.values()), order) if levels else p["no_impact"]
    supports = {}
    for sid in governed:
        block, parallel = [], []
        for link in links:
            if D.covers(framework, link["prerequisite"], sid):
                deps = [d for d in every if d != sid and D.covers(framework, link["dependant"], d)]
                (block if link["strength"] in g["blocking"] else parallel).extend(deps)
        supports[sid] = (list(dict.fromkeys(block)), list(dict.fromkeys(parallel)))
    current = {sid: (default, [texts["why"]["governance_default"]]) for sid in governed}
    for _ in range(len(governed) + 2):
        level_of_ = {**levels, **{k: v[0] for k, v in current.items()}}
        changed = False
        for sid, (block, parallel) in supports.items():
            parts = []
            if block:
                top = max((level_of_[d] for d in block), key=order.index)
                parts.append((top, texts["why"]["governance_blocking"].format(
                    ids=id_list([d for d in block if level_of_[d] == top], texts))))
            if parallel:
                most = most_common([level_of_[d] for d in parallel], order)
                parts.append((most, texts["why"]["governance_parallel"].format(
                    ids=id_list([d for d in parallel if level_of_[d] == most], texts))))
            if not parts:
                continue
            top = max((lvl for lvl, _ in parts), key=order.index)
            new = (top, [w for lvl, w in parts if lvl == top][:1])
            if new != current[sid]:
                current[sid], changed = new, True
        if not changed:
            break
    return current


def plan_priorities(run: dict, kind: str) -> dict:
    """{row id: (priority, why, usages)} for every answered row of `kind` ("csf" or "ai"): the impact outcomes first,
    then governance borrowing from those in scope (not Not applicable)."""
    rules, intake = run["rules"], run["intake"]
    framework = "csf" if kind == "csf" else "ai_rmf"
    gov_functions = rules["priority"]["governance"]["functions"][framework]
    ai = run["ai"] if kind == "ai" else None
    out, levels, governed = {}, {}, {}
    for rid in run["rows"][kind]:
        got = scored_row(run, kind, rid)
        if not got:
            continue
        row, answer, scored = got
        if all(function_of(s) in gov_functions for s in row["subcategories"]):
            governed[rid] = row["subcategories"]
            continue
        out[rid] = row_priority(row, answer, intake, rules, ai)
        if not scored["na"]:
            levels.update({s: out[rid][0] for s in row["subcategories"]})
    borrowed = governance(levels, [s for subs in governed.values() for s in subs], framework, rules, run["links"])
    order = rules["priority"]["levels"]
    for rid, subs in governed.items():
        top = max((borrowed[s][0] for s in subs), key=order.index)
        why = list(dict.fromkeys(w for s in subs if borrowed[s][0] == top for w in borrowed[s][1]))
        out[rid] = (top, why, [])
    return out


def priority_of(priority: str, why: list, target: int, run: dict, usages: list | None = None) -> dict:
    """What the report's outcome window shows of the priority (profile_data.json): line, the Notes line it is written
    as; why, its reasons other than the AI usages; systems, the AI usages behind it ({name, reason, area, threat}:
    the answers that set its level, and its area's name and AI threat, ai_areas.json)."""
    texts, usages = run["texts"], usages or []
    lines = {texts["why"]["ai_system"].format(system=u["name"], reason=u["reason"]) for u in usages}
    return {"line": texts["priority"].format(priority=priority, why="; ".join(why), target=target),
            "why": [w for w in why if w not in lines],
            "systems": [{**u, "area": run["area_names"].get(u["area"], ""), "threat": run["threats"].get(u["area"], "")}
                        for u in usages]}


def notes(sid: str, row: dict, scored: dict, priority: str, why: list, target: int, texts: dict) -> str:
    out = [texts["priority"].format(priority=priority, why="; ".join(why), target=target)]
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
    """Everything one scoring run reads: the rules, the run's files, the answers and the AI systems' levels."""
    rules, style = json.loads(SCORING_RULES.read_text(encoding="utf-8")), json.loads(REPORT_STYLE.read_text(encoding="utf-8"))
    intake = load(run_file(run_dir, "csf_intake")) or {}
    ai_intake = load(run_file(run_dir, "ai_intake")) or {}
    rows = {k: {r["row_id"]: r for r in (load(run_file(run_dir, f)) or [])} for k, f in ROWS.items()}
    soa_doc = load(run_file(run_dir, "soa_parsed"))
    crosswalk = {"iso27001": json.loads((CROSSWALKS / "olir_iso27001.json").read_text(encoding="utf-8"))["csf_to_controls"]}
    crosswalk["pci"] = json.loads((CROSSWALKS / "olir_pcidss.json").read_text(encoding="utf-8"))["csf_to_controls"] \
        if "pci_dss" in intake.get("certs", []) else None
    wb = openpyxl.load_workbook(book)
    inventory = json.loads(SYSTEMS_SHEET.read_text(encoding="utf-8"))
    usages = read_usages(wb, inventory, json.loads(AREA_LABELS.read_text(encoding="utf-8"))["labels"])
    ai = None
    if ai_intake.get("ai_in_use") in rules["priority"]["ai_systems_when"] and rows["ai"] and usages:
        ai = {"usages": usages, "ctx": ai_priority.mapping_context(), "rules": ai_priority.load_rules()}
    inputs = [book, *(run_file(run_dir, k) for k in (*ROWS.values(), "csf_scope", "ai_scope", "csf_intake",
                                                        "ai_intake", "soa_parsed", "prefill_cells")),
              SCORING_RULES, REPORT_STYLE, SYSTEMS_SHEET, AREAS, DEPENDENCY_TREE]
    return {
        "rules": rules, "texts": rules["texts"], "intake": intake, "ai_intake": ai_intake, "rows": rows,
        "csf_scope": load(run_file(run_dir, "csf_scope")) or [], "ai_scope": load(run_file(run_dir, "ai_scope")) or {},
        "soa": {c["control_id"].removeprefix(ANNEX) for c in soa_doc["controls"] if c["control_id"].startswith(ANNEX)}
        if soa_doc else set(),
        "prefill": load(run_file(run_dir, "prefill_cells")) or {}, "crosswalk": crosswalk,
        "answers": {k: read_sheet(wb, title) for k, title in SHEETS.items()}, "ai": ai,
        "links": D.load(DEPENDENCY_TREE),
        "usages": usages, "inventory": inventory, "area_names": inventory["areas"],
        "threats": {a["id"]: a.get("threat", "") for a in json.loads(AREAS.read_text(encoding="utf-8"))["ai_areas"]},
        "fills": {k: v.lstrip("#") for k, v in style["review_fills"].items()}, "inputs": inputs,
        "note": {"csf": {"scored": 0, "na": 0, "lowered": [], "review": [], "missing": [], "priority": {}},
                 "ai": {"scored": 0, "na": 0, "lowered": [], "review": [], "missing": [], "priority": {},
                        "not_asked": 0}},
        "data": {"csf": {}, "ai_rmf": {}, "external": []},
    }



def scored_row(run: dict, kind: str, rid: str):
    """(row, answer, level) of one answered row, or None if it is not on both the sheet and the rows file."""
    row, answer = run["rows"][kind].get(rid), run["answers"][kind].get(rid)
    if row is None or answer is None:
        return None
    return row, answer, level_of(answer, run["prefill"].get(SHEETS[kind], {}).get(rid, {}), run["rules"])


def tally(run: dict, kind: str, rid: str, scored: dict, priority: str | None) -> None:
    n, texts = run["note"][kind], run["texts"]
    if scored["na"]:
        n["na"] += 1
        return
    n["scored"] += 1
    n["priority"][priority] = n["priority"].get(priority, 0) + 1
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
    """{CSF subcategory: [(threat, level or None if not applicable, the threat's own priority)]} from the External AI
    sheet. The threat's own priority: its impacts (the client's Yes marks, else the bank's) through the intake, as a
    CSF row's (impact_priority)."""
    out = {}
    for rid in run["rows"]["external"]:
        got = scored_row(run, "external", rid)
        if got:
            row, answer, scored = got
            own, _ = impact_priority(row_impacts(answer, blank_impacts(row.get("impact"), run["intake"], run["rules"])),
                                     run["intake"], run["rules"])
            for sid in row["subcategories"]:
                out.setdefault(sid, []).append((row["label"], None if scored["na"] else scored["level"], own))
    return out


def fill_csf(run: dict) -> Profile:
    """The CSF profile, and for each outcome the values the reports read (run["data"]["csf"], ["external"])."""
    rules, texts, cw = run["rules"], run["texts"], run["crosswalk"]
    csf = Profile("csf", rules["profile_columns"]["csf"])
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
        priority, why, _ = planned[rid]
        target = rules["targets"][priority]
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
                                       "priority": priority_of(priority, why, target, run)}
            for threat, lvl, own in external.get(sid, []):    # the higher of the CSF outcome's and its own
                ext = max(priority, own, key=rules["priority"]["levels"].index)
                run["data"]["external"].append({"subcategory": sid, "threat": threat, "level": lvl, "priority": ext,
                                                "target": rules["targets"][ext]})
        tally(run, "csf", rid, scored, None if scored["na"] else priority)
        if scored["na"]:
            for sid in row["subcategories"]:
                csf.put(sid, {"included": "No", "rationale": how})
            continue
        listed = [c for c in controls if c in run["soa"]]
        for sid in row["subcategories"]:
            placed = csf.put(sid, {
                "included": "Yes", "rationale": texts["rationale_csf"], "priority": priority,
                "status": scored["level"], "policies": how, "practices": how, "roles": text(answer.get(WHO)),
                "references": texts["references_iso"].format(controls=", ".join(f"A.{c}" for c in listed))
                if listed else texts["references_none"],
                "evidence": text(answer.get(EVIDENCE)), "target_priority": priority, "target": target,
                "target_policies": rules["target_levels"][str(target)]["requires"],
                "target_practices": "\n".join(todo),
                "target_roles": text(answer.get(TEAM)),
                "target_references": "\n".join(target_refs) or texts["references_none"],
                "notes": notes(sid, row, scored, priority, why, target, texts),
            }, fill_of(run, scored))
            if not placed:
                run["note"]["csf"]["missing"].append(sid)
    for sid, answers in external.items():
        csf.put(sid, {"considerations": "\n".join(
            texts["considerations_na"].format(threat=t) if lvl is None else
            texts["considerations"].format(threat=t, level=lvl) for t, lvl, _ in answers)})
    return csf


def no_inventory(scored: dict) -> dict:
    """The inventory row (GOVERN 1.6) of a client with AI who listed no AI usage: the sheet is the inventory, so the
    level is lowered to 1 (lowered_reasons no_usage_listed)."""
    if scored["level"] <= 1:
        return scored
    return {**scored, "level": 1, "reasons": [*scored["reasons"], "no_usage_listed"], "review": False}


def fill_ai_rmf(run: dict) -> Profile:
    """The AI RMF profile, and for each outcome the values the reports read (run["data"]["ai_rmf"])."""
    rules, texts, ai_intake = run["rules"], run["texts"], run["ai_intake"]
    ai = Profile("ai_rmf", rules["profile_columns"]["ai_rmf"])
    has_ai = ai_intake.get("ai_in_use") in rules["priority"]["ai_systems_when"]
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
        priority, why, usages = planned[rid]
        target = rules["targets"][priority]
        if has_ai and not run["usages"] and run["inventory"]["subcategory"] in row["subcategories"]:
            scored = no_inventory(scored)
        tally(run, "ai", rid, scored, priority)
        areas = []
        for sid in row["subcategories"]:
            m = AREAS_IN_REASON.search(reasons.get(sid, {}).get("reason", ""))
            areas += m.group(1).split(", ") if m else []
        areas = list(dict.fromkeys(areas))
        rationale = (texts["rationale_ai_areas"].format(areas=", ".join(areas)) if areas else texts["rationale_ai"]) \
            if has_ai else texts["rationale_ai_no_ai"]
        state = "\n".join(line.format(how=how, who=who) for line in texts["current_state"].split("\n")
                          if not ("{how}" in line and not how or "{who}" in line and not who))
        target_state = [rules["target_levels"][str(target)]["requires"], *bullets(row, texts)]
        if text(row.get("show")):
            target_state.append(texts["target_state_evidence"].format(show=row["show"]))
        for sid in row["subcategories"]:
            run["data"]["ai_rmf"][sid] = {"owner": owner_of(answer), "todo": bullets(row, texts),
                                          "proof": text(row.get("show")), "references": "",
                                          "priority": priority_of(priority, why, target, run, usages)}
            placed = ai.put(sid, {
                "included": "Yes", "rationale": rationale, "priority": priority, "layer": layer,
                "status": scored["level"], "state": state, "target": target, "target_state": "\n".join(target_state),
                "evidence": text(answer.get(EVIDENCE)),
                "notes": notes(sid, row, scored, priority, why, target, texts),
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
    has_ai = run["ai_intake"].get("ai_in_use") in run["rules"]["priority"]["ai_systems_when"]
    usage = {"ai_usage": {"listed": len({u["name"] for u in run["usages"]})}} if has_ai else {}
    data_path.write_text(json.dumps({"filled_questionnaire": {"name": book.name, "sha": audit.sha(book)},
                                     **run["data"], **usage}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    note_path = run_file(run_dir, "score_note")
    note_path.write_text(score_note(run["note"], outputs, run["rules"]["priority"]["levels"],
                                    run["texts"]["usage_listed_note"] if usage and not usage["ai_usage"]["listed"] else ""), encoding="utf-8")
    return run["note"], [x for x in run["inputs"] if x.is_file()], [*outputs, data_path, note_path]


def score_note(note: dict, drafts: list[Path], levels: list[str], usage_note: str = "") -> str:
    names = {"csf": "CSF", "ai": "AI RMF"}
    out = ["# Score note\n", "Drafts to review: " + ", ".join(p.name for p in drafts) + ". Levels are the client's "
           "Status, lowered where the answer does not support it; a level 4 claim stands, marked for review. In the "
           "drafts, a lowered level is filled orange and a level 4 claim yellow; each row's Notes say why.\n"]
    if usage_note:
        out.append(usage_note + "\n")
    for kind, n in note.items():
        pr = ", ".join(f"{k} {n['priority'][k]}" for k in reversed(levels) if k in n["priority"])
        out += [f"## {names[kind]}\n", f"- Rows scored: {n['scored']}" + (f" (priority: {pr})" if pr else ""),
                f"- Not applicable: {n['na']}"]
        if "not_asked" in n:
            out.append(f"- Not asked (Included No): {n['not_asked']}")
        out += [f"- Lowered: {len(n['lowered'])}", *[f"  - {x}" for x in n["lowered"]],
                f"- Level 4 for review: {len(n['review'])}", *[f"  - {x}" for x in n["review"]]]
        if n["missing"]:
            out.append("- Left out (not on the filled sheet, the rows file or the profile template): "
                       + ", ".join(n["missing"]))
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
    bad = sum(text(r.get(STATUS)) not in TEXT["status_values"]
              for t in SHEETS.values() for r in read_sheet(wb, t).values())
    if bad:
        ev.fail(f"[score] ERROR: {bad} rows of {book.name} have no valid Status: check the answers first (check_answers.py; /score runs it). "
                "Nothing written.")
    note, inputs, outputs = score(run_dir, book)
    detail = "; ".join(f"{name}: {n['scored']} rows scored, {len(n['lowered'])} lowered, {len(n['review'])} level 4 "
                       f"for review, {n['na']} not applicable"
                       for name, n in (("CSF", note["csf"]), ("AI RMF", note["ai"])))
    ev.finish(inputs=inputs, outputs=outputs, detail=detail)
    print(f"[score] {detail}. Drafts: {', '.join(p.name for p in outputs[:2])}. Review them, then accept: "
          f"score.py {run_dir} --accept. Note: {outputs[-1]}")


if __name__ == "__main__":
    main()
