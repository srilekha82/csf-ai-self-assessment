"""
Reads the two final profiles and works out the roadmap: the steps, their order and their phases.

Why:       the reports show where each outcome stands and what to do next. The steps follow fixed rules (one per level
           crossed, phased by priority, prerequisites first), so the same profiles always give the same roadmap.
Called by: report.py (imported, never run)
Input:     <run_dir>/csf_profile_<Org>_self_rated.xlsx, ai_rmf_profile_<Org>_self_rated.xlsx and profile_data.json
           (written by score.py --accept); data/common/roadmap_rules.json (phases, dependency rules),
           report_pages.json (phase names, the detail columns, the texts); data/common/dependencies.json (the
           dependency tree, through dependencies.py); data/common/report_style.json (function colours, the
           review fills); data/common/scoring_rules.json (priority levels, target_levels), profile_sheets.json (the
           profiles' columns)
Output:    - (data for report.py)

A profile row is a function, a category or a subcategory, told apart by its id. A subcategory counts only when it is
Included (Yes) and has a current and a target level; Included No is left out of everything. Its Current Status fill
marks a lowered level or a level 4 claim (report_style.json review_fills).

Steps: one per level crossed, from the current level to the target, for every counted subcategory below its target
(joined rows each get their own). A CSF outcome whose External AI answer (profile_data.json) is below the outcome's
target gets its own steps too, even when the outcome itself is Not applicable, from that level, as "<id> (External AI)" with the outcome's priority. The first step
goes in its priority's first phase, each later step one phase on, and the last phase holds the rest. Order: phase, then
priority, then gap (largest first), then framework and profile order.

The dependency tree (dependencies.py) never delays a step. Its links are expanded to the outcomes with steps. An
External AI step takes no part in them: it builds on its own CSF outcome, the control that counters the threat, with
the strength in roadmap_rules.json dependency_rules external_ai (so a missing control is built first). A `move` link pulls the prerequisite up: for a dependant's step to level L,
every prerequisite step to level L or below moves to that step's phase if it was later. `move` and `order` links put
the prerequisite's steps first within a phase. `parallel` links change nothing: the prerequisites they name are listed once, as the roadmap's foundations
(foundations()). Feedback links order nothing; they are shown as "Improves". Each step carries its path: Builds on
(the outcomes a link names most precisely first: a subcategory, then a category, then a whole function), and on an outcome's first step Needed by and Improves (report_pages.json texts).

Group lines (groups(), display only): outcomes of one category all rated with it (profile_data.json rated
with_category) that share current level, target and priority, two or more, are one line, "PR.PS (3 outcomes)"; they
move together (a move link on one moves them all). The profiles keep one row per outcome.
"""

import heapq
import json
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
import dependencies as D  # noqa: E402
from config import (DEPENDENCIES, PROFILE_SHEETS, PROFILE_WORDING, REPORT_PAGES, REPORT_STYLE, ROADMAP_RULES,  # noqa: E402
                    SCORING_RULES, run_file)
import audit  # noqa: E402
from cells import text  # noqa: E402

FRAMEWORKS = D.FRAMEWORKS

CSF_SUB, CSF_CAT, CSF_FN = (D.PATTERNS["csf"][k] for k in ("subcategory", "category", "function"))
AI_SUB, AI_CAT = re.compile(r"^([A-Z]+) (\d+)\.(\d+)$"), re.compile(r"^([A-Za-z]+)\s*(\d+)$")


def load_rules(roadmap=None, style=None, scoring=None, dependencies=None, pages=None, wording=None) -> dict:
    """The rule files as one dict: roadmap (roadmap_rules.json), pages (report_pages.json), style, scoring, wording
    (profile_sheets.json) and the dependency links; with phases ([{id, label}] in order) and priority_order (Critical
    first, from scoring_rules.json priority_levels). Paths default to the real files (tests pass frozen copies)."""
    files = [Path(f) for f in (roadmap or ROADMAP_RULES, pages or REPORT_PAGES, style or REPORT_STYLE,
                                scoring or SCORING_RULES, wording or PROFILE_WORDING, dependencies or DEPENDENCIES)]
    read = [json.loads(f.read_text(encoding="utf-8")) for f in files[:-1]]
    rules = {"files": files, **dict(zip(("roadmap", "pages", "style", "scoring", "wording"), read)),
             "dependencies": D.load(files[-1])}
    rules["phases"] = [{"id": p, "label": rules["pages"]["phase_labels"][p]} for p in rules["roadmap"]["phases"]["order"]]
    rules["priority_order"] = list(reversed(rules["scoring"]["priority_levels"]))
    cycle = D.cycle(rules["dependencies"])
    if cycle:
        raise ValueError(f"dependencies.json: the dependency links form a cycle: {' -> '.join(cycle)}")
    return rules


def header_key(value) -> str:
    return " ".join(text(value).split())


def level(value):
    try:
        return int(float(text(value)))
    except ValueError:
        return None


def hex_fill(cell) -> str:
    if not cell.fill or not cell.fill.fill_type:
        return ""
    rgb = cell.fill.fgColor.rgb
    return rgb[-6:].upper() if isinstance(rgb, str) else ""


def classify(framework: str, raw_id: str):
    """(kind, id, function, category) of a profile row id; kind is function, category, subcategory or None."""
    if framework == "csf":
        if CSF_SUB.match(raw_id):
            return "subcategory", raw_id, raw_id[:2], raw_id.split("-")[0]
        if CSF_CAT.match(raw_id):
            return "category", raw_id, raw_id[:2], raw_id
        if CSF_FN.match(raw_id):
            return "function", raw_id, raw_id, None
        return None, raw_id, None, None
    m = AI_SUB.match(raw_id)
    if m:
        return "subcategory", raw_id, m.group(1), f"{m.group(1)} {m.group(2)}"
    m = AI_CAT.match(raw_id)
    if m:
        fn = m.group(1).upper()
        return "category", f"{fn} {m.group(2)}", fn, f"{fn} {m.group(2)}"
    if raw_id.isalpha():
        return "function", raw_id.upper(), raw_id.upper(), None
    return None, raw_id, None, None


def profile_path(run_dir, framework: str) -> Path:
    """The final (accepted) profile of the run (config.py RUN_FILES)."""
    return run_file(run_dir, f"{framework}_profile")


def profile_data(run_dir, rules: dict) -> dict:
    """The run's profile_data.json (score.py --accept): the values the reports read for each outcome (owner, what to do,
    proof, references) and the External AI answers. Raises FileNotFoundError if it is missing, ValueError if a final
    profile changed after it was accepted."""
    texts = rules["pages"]["texts"]
    path = run_file(run_dir, "profile_data")
    if not path.is_file():
        raise FileNotFoundError(texts["missing_profile_data"].format(file=path.name))
    data = json.loads(path.read_text(encoding="utf-8"))
    changed = [name for name, sha in data.get("profiles", {}).items() if audit.sha(Path(run_dir) / name) != sha]
    if changed:
        raise ValueError(texts["profiles_changed"].format(files=", ".join(changed)))
    return data


def read_profile(path, framework: str, rules: dict, data: dict | None = None) -> dict:
    """{functions, categories, outcomes, rows, left_out} of one final profile, in profile order. outcomes: the
    subcategories counted (Included Yes, with a current and a target level), each with the values profile_data.json
    holds for it. rows: every subcategory's description and notes, counted or not."""
    columns = rules["wording"]["columns"][framework]
    data = (data or {}).get(framework, {})
    fills = {v.lstrip("#").upper(): k for k, v in rules["style"]["review_fills"].items()}
    colours = rules["style"]["function_colours"][framework]
    ws = openpyxl.load_workbook(path)[PROFILE_SHEETS[framework]]
    header = {header_key(c.value): c.column - 1 for c in ws[1] if c.value is not None}
    wanted = ["id", "description", "included", "priority", "status", "target", "notes",
              *rules["pages"]["detail_columns"][framework]]
    missing = [columns[k] for k in dict.fromkeys(wanted) if header_key(columns[k]) not in header]
    if missing:
        raise ValueError(f"{Path(path).name}: columns not found: {missing}")
    col = {k: header[header_key(columns[k])] for k in dict.fromkeys(wanted)}
    detail_cols = [(columns[k], col[k]) for k in rules["pages"]["detail_columns"][framework]]

    functions, categories, outcomes, rows, left_out = [], [], [], {}, 0
    for cells in ws.iter_rows(min_row=2):
        def get(key):
            return text(cells[col[key]].value)
        kind, oid, fn, cat = classify(framework, get("id"))
        if kind == "function":
            functions.append({"id": oid, "description": get("description"), "colour": colours.get(oid, "#888888")})
        elif kind == "category":
            categories.append({"id": oid, "function": fn, "description": get("description")})
        elif kind == "subcategory":
            rows[oid] = {"function": fn, "category": cat, "description": get("description"), "notes": get("notes"),
                         "row": len(rows)}
            current, target = level(get("status")), level(get("target"))
            if get("included").lower() != "yes":
                left_out += get("included").lower() == "no"
                continue
            if current is None or target is None:
                continue
            own = data.get(oid, {})
            outcomes.append({
                "framework": framework, "id": oid, "function": fn, "category": cat,
                "description": get("description"), "priority": get("priority"),
                "current": current, "target": target, "gap": max(target - current, 0),
                "owner": own.get("owner", ""), "todo": own.get("todo", []), "proof": own.get("proof", ""),
                "references": own.get("references", ""), "notes": get("notes"),
                "priority_detail": own.get("priority") or {}, "rated": own.get("rated", ""),
                "review": fills.get(hex_fill(cells[col["status"]])),
                "detail": [(h, text(cells[i].value)) for h, i in detail_cols if text(cells[i].value)],
                "row": rows[oid]["row"],
            })
    return {"functions": functions, "categories": categories, "outcomes": outcomes, "rows": rows,
            "left_out": left_out}


def step_content(outcome: dict, to: int, rules: dict) -> dict:
    """What to do, what proves it, the owner and the references of one step to level `to`."""
    step_level = rules["scoring"]["target_levels"].get(str(to), {})
    proves = step_level.get("evidence", "")
    if outcome.get("proof") and to == outcome["target"]:
        proves = f"{proves}; {outcome['proof']}" if proves else outcome["proof"]
    return {"requires": step_level.get("requires", ""), "todo": "\n".join(outcome.get("todo", [])).strip(),
            "proves": proves, "owner": outcome["owner"], "references": outcome["references"]}


def external_outcomes(csf: dict, data: dict, rules: dict) -> list:
    """One entry per External AI answer below its CSF outcome's target (profile_data.json external), whether or not
    the CSF outcome itself is counted: a threat with no control in place is still a gap. The entry is the outcome with
    id "<id> (External AI)" (report_pages.json texts external_step_id), its current level the External AI level, and
    outcome_id, threat and ext_level. control_missing: the CSF outcome itself is not counted (marked Not applicable),
    so no control is known to counter the threat. The description says why the outcome matters more with AI outside, when the
    questionnaire did."""
    texts = rules["pages"]["texts"]
    counted = {o["id"] for o in csf["outcomes"]}
    out = []
    for e in data.get("external", []):
        sid, lvl, target = e["subcategory"], e["level"], e.get("target")
        row = csf["rows"].get(sid)
        if lvl is None or target is None or row is None or lvl >= target:
            continue
        own = data.get("csf", {}).get(sid, {})
        out.append({
            "framework": "csf", "id": texts["external_step_id"].format(id=sid), "outcome_id": sid,
            "function": row["function"], "category": row["category"], "threat": e["threat"], "ext_level": lvl,
            "description": texts["external_step_description"].format(
                threat=e["threat"], why=f"{e['matters_more']} " if e.get("matters_more") else "", description=row["description"]),
            "priority": e["priority"], "current": lvl, "target": target, "gap": target - lvl,
            "owner": own.get("owner", ""), "todo": [texts["external_step_todo"].format(threat=e["threat"])],
            "proof": "", "references": own.get("references", ""), "notes": row["notes"], "review": None, "detail": [],
            "row": row["row"], "control_missing": sid not in counted})
    return out


def groups(outcomes: list, rules: dict, categories: dict | None = None) -> dict:
    """{outcome id: its group} for the outcomes below target that were all rated with their category (profile_data.json
    rated with_category) and share framework, category, current level, target and priority, two or more of them: one
    roadmap line for them all (report_pages.json texts group_id). A group: {"id", "category", "description" (the
    category's, from categories {id: description}), "members" (outcome ids in profile order), "outcome" (the first
    member)}. Display only: the profiles keep one row per outcome."""
    found = {}
    for o in sorted(outcomes, key=lambda o: o["row"]):
        if o.get("rated") == "with_category" and "outcome_id" not in o and o["current"] < o["target"]:
            key = (o["framework"], o["category"], o["current"], o["target"], o["priority"])
            found.setdefault(key, []).append(o)
    out = {}
    for (fw, cat, *_), members in found.items():
        if len(members) < 2:
            continue
        others = [k for k, m in found.items() if k[:2] == (fw, cat) and len(m) > 1]
        label = rules["pages"]["texts"]["group_id"].format(category=cat, n=len(members))
        if len(others) > 1:     # two groups in one category: told apart by their levels
            label = f'{label} {rules["pages"]["texts"]["levels"].format(**{"from": members[0]["current"], "to": members[0]["target"]})}'
        group = {"id": label, "category": cat, "description": (categories or {}).get(cat, cat),
                 "members": [o["id"] for o in members], "outcome": members[0]}
        out.update({o["id"]: group for o in members})
    return out


def build_roadmap(outcomes: list, rules: dict, categories: dict | None = None) -> list:
    """The ordered steps of every outcome below its target, the External AI outcomes included (external_outcomes),
    both frameworks together, so a prerequisite in one framework can move a step in the other. Each step: framework,
    id, from, to, phase (id), outcome, and group (groups(); None when the outcome has its own line). The outcomes of a
    group move together: a dependency link that moves one moves them all."""
    rm = rules["roadmap"]
    phases = rm["phases"]["order"]
    prio = {p: i for i, p in enumerate(rules["priority_order"])}
    fw_rank = {f: i for i, f in enumerate(FRAMEWORKS)}
    steps = []
    for o in outcomes:
        if o["current"] >= o["target"]:
            continue
        first = phases.index(rm["phases"]["first_phase"].get(o["priority"], phases[-1]))
        for k, frm in enumerate(range(o["current"], o["target"])):
            steps.append({"framework": o["framework"], "id": o["id"], "from": frm, "to": frm + 1,
                          "phase_ix": min(first + k, len(phases) - 1), "outcome": o})

    by_id = {}
    for s in steps:
        by_id.setdefault(s["id"], []).append(s)
    pairs = step_links(outcomes, rules.get("dependencies", []), set(by_id), rm["dependency_rules"]["external_ai"])
    moves = [(p, d) for p, d, link in pairs if link["kind"] == "dependency" and link["strength"] == "move"]
    grouped = groups(outcomes, rules, categories)
    moves += [(a, b) for a, g in grouped.items() for b in g["members"] if a != b and a in by_id and b in by_id]
    changed = True
    while changed:        # a move can make a prerequisite's own prerequisite move too
        changed = False
        for pre_id, dep_id in moves:
            for dep_step in by_id[dep_id]:
                for pre in by_id[pre_id]:
                    if pre["to"] <= dep_step["to"] and pre["phase_ix"] > dep_step["phase_ix"]:
                        pre["phase_ix"] = dep_step["phase_ix"]
                        changed = True

    def key(s):
        o = s["outcome"]
        return (s["phase_ix"], prio.get(o["priority"], len(prio)), -o["gap"], fw_rank[s["framework"]], o["row"], s["to"])

    first = [{"prerequisite": p, "dependant": d} for p, d, link in pairs
             if link["kind"] == "dependency" and link["strength"] in ("order", "move")]
    ordered = []
    for ix in range(len(phases)):
        group = sorted((s for s in steps if s["phase_ix"] == ix), key=key)
        ordered += prerequisites_first(group, first, key)
    for s in ordered:
        s["phase"] = phases[s.pop("phase_ix")]
        s["content"] = step_content(s["outcome"], s["to"], rules)
        s["group"] = grouped.get(s["id"])
    add_paths(ordered, pairs, rules)
    return ordered


def step_links(outcomes: list, links: list, with_steps: set, external: dict) -> list:
    """[(prerequisite step id, dependant step id, link)] of every link between two outcomes that have steps (feedback
    links: the dependant only needs to be counted). External AI steps take no part in the tree's links: each builds on
    its own CSF outcome, the control that counters the threat (roadmap_rules.json dependency_rules external_ai)."""
    own = {o["id"]: o["framework"] for o in outcomes if "outcome_id" not in o}
    out = []
    for link in links:
        fw = link["framework"]
        pres = [i for i in with_steps if own.get(i) == fw and D.covers(fw, link["prerequisite"], i)]
        if not pres:
            continue
        pool = own if link["kind"] == "feedback" else with_steps
        deps = [i for i in pool if own.get(i) == fw and D.covers(fw, link["dependant"], i)]
        out += [(p, d, link) for p in pres for d in deps if p != d]
    out += [(o["outcome_id"], o["id"], external) for o in outcomes
            if "outcome_id" in o and o["outcome_id"] in with_steps and o["id"] in with_steps]
    return sorted(out, key=lambda x: (x[0], x[1]))


def precision(link: dict, side: str) -> int:
    """How precisely a link names one side: 2 a subcategory (an External AI step names its own outcome), 1 a category, 0 a
    whole function."""
    lvl = D.node_level(link["framework"], link[side]) if side in link else "subcategory"
    return ("function", "category", "subcategory").index(lvl)


def add_paths(steps: list, pairs: list, rules: dict) -> None:
    """s["path"]: the step's Builds on (per step), and on an outcome's first step its Needed by and Improves
    (report_pages.json texts). s["revisit"], on an outcome's first step: [(GOVERN outcome, its target)] of its
    parallel links, shown once for the whole roadmap (foundations), not per step."""
    texts = rules["pages"]["texts"]
    limit = rules["pages"]["max_listed"]
    phase_label = rules["pages"]["phase_labels"]
    by_id = {}
    for s in steps:
        by_id.setdefault(s["id"], []).append(s)

    def listed(items: list) -> str:
        items = list(dict.fromkeys(items))
        extra = len(items) - limit
        return "; ".join(items[:limit] + ([texts["and_more"].format(n=extra)] if extra > 0 else []))

    # each prerequisite with how precisely its link names it, so the list starts with what the tree names itself
    orders = {}
    for p, d, link in pairs:
        if link["kind"] == "dependency" and link["strength"] != "parallel":
            orders[(p, d)] = tuple(map(max, orders.get((p, d), (0, 0)), (precision(link, side) for side in D.SIDES)))
    before, after = (sorted(orders, key=lambda pair: -orders[pair][k]) for k in (0, 1))
    for s in steps:
        mine = sorted(by_id[s["id"]], key=lambda t: t["to"])
        builds = []
        for pre_id, dep_id in before:
            if dep_id != s["id"]:
                continue
            pre_steps = sorted(by_id[pre_id], key=lambda t: t["to"])
            earlier = [t for t in pre_steps if t["to"] <= s["to"]]
            pre = earlier[-1] if earlier else pre_steps[0]
            builds.append(texts["builds_on_item"].format(**{"id": pre_id, "from": pre["from"], "to": pre["to"],
                                                            "phase": phase_label[pre["phase"]]}))
        if s["outcome"].get("control_missing"):
            builds.append(texts["external_control_missing"].format(id=s["outcome"]["outcome_id"]))
        path = {"builds_on": listed(builds)}
        if s is mine[0]:
            path["needed_by"] = listed([d for p, d in after if p == s["id"]])
            s["revisit"] = list(dict.fromkeys((p, by_id[p][0]["outcome"]["target"]) for p, d, link in pairs
                                              if d == s["id"] and link["kind"] == "dependency"
                                              and link["strength"] == "parallel"))
            path["improves"] = listed([d for p, d, link in pairs if p == s["id"] and link["kind"] == "feedback"])
        s["path"] = {k: v for k, v in path.items() if v}


def prerequisites_first(group: list, deps: list, key) -> list:
    """The steps of one phase in `key` order, except that a prerequisite's steps come before its dependant's."""
    ids = {s["id"] for s in group}
    before = {}    # step index -> indexes that must come first
    for i, s in enumerate(group):
        before[i] = set()
        for j, t in enumerate(group):
            if t["id"] == s["id"] and t["to"] < s["to"]:
                before[i].add(j)
        for d in deps:
            if d["dependant"] == s["id"] and d["prerequisite"] in ids:
                before[i] |= {j for j, t in enumerate(group) if t["id"] == d["prerequisite"]}
    waiting = {i: set(b) for i, b in before.items()}
    ready = [(key(group[i]), i) for i, b in waiting.items() if not b]
    heapq.heapify(ready)
    out, done = [], set()
    while ready:
        _, i = heapq.heappop(ready)
        out.append(group[i])
        done.add(i)
        for j, b in waiting.items():
            if j not in done and i in b:
                b.discard(i)
                if not b:
                    heapq.heappush(ready, (key(group[j]), j))
    return out


def foundations(steps: list, framework: str) -> list:
    """The outcomes other steps revisit (parallel links, mostly GOVERN), once each for the framework's roadmap:
    [{"id", "outcome", "level", "revisited_by": [step ids]}] in roadmap order of their own first step."""
    first = {}
    for s in steps:
        first.setdefault(s["id"], s)
    out = {}
    for s in steps:
        if s["framework"] != framework:
            continue
        for pre, level in s.get("revisit", []):
            entry = out.setdefault(pre, {"id": pre, "outcome": first[pre]["outcome"], "level": level, "revisited_by": []})
            entry["revisited_by"].append(s["id"])
    order = {sid: i for i, sid in enumerate(first)}
    return sorted(out.values(), key=lambda e: order[e["id"]])


def phase_rows(steps: list, framework: str, phase: str) -> list:
    """The roadmap's rows for one framework and phase: one per outcome with steps in the phase, in step order,
    [{"id", "outcome", "steps": [the outcome's steps in this phase], "group"}]; the outcomes of a group (groups()) share
    one row, where its first step falls, with the group's id and its first member's steps."""
    rows = {}
    for s in steps:
        if s["framework"] == framework and s["phase"] == phase:
            g = s.get("group")
            key = g["id"] if g else s["id"]
            row = rows.setdefault(key, {"id": key, "outcome": s["outcome"], "steps": [], "group": g})
            if s["id"] == row["outcome"]["id"]:
                row["steps"].append(s)
    return list(rows.values())


def in_group(steps: list, framework: str) -> dict:
    """{category: the first step of its group} for the framework's categories with a group line, to tell an outcome
    of that category with its own line where the others are (report_pages.json texts in_group)."""
    out = {}
    for s in steps:
        if s["framework"] == framework and s.get("group"):
            out.setdefault(s["group"]["category"], s)
    return out


def rated_with(outcomes: list, category: str | None = None) -> tuple:
    """(rated with their category, all) of the counted outcomes, of one category when given."""
    mine = [o for o in outcomes if category is None or o["category"] == category]
    return sum(o.get("rated") == "with_category" for o in mine), len(mine)


def phase_counts(steps: list, rules: dict) -> dict:
    """{framework: {phase id: steps}} for every phase."""
    phases = rules["roadmap"]["phases"]["order"]
    counts = {f: {p: 0 for p in phases} for f in FRAMEWORKS}
    for s in steps:
        counts[s["framework"]][s["phase"]] += 1
    return counts
