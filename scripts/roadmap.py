"""
Reads the two final profiles and works out the roadmap: the steps, their order and their phases.

Why:       the reports show where each outcome stands and what to do next. The steps follow fixed rules (one per level
           crossed, phased by priority, prerequisites first), so the same profiles always give the same roadmap.
Called by: report.py (imported, never run)
Input:     <run_dir>/csf_profile_<Org>_self_rated.xlsx and ai_rmf_profile_<Org>_self_rated.xlsx (written by
           score.py --accept); data/common/roadmap_rules.json (phases, priorities, dependencies, the columns read);
           data/common/report_style.json (function colours, the review fills); data/common/scoring_rules.json
           (target_levels, and the wording of the cells it parses)
Output:    - (data for report.py)

A profile row is a function, a category or a subcategory, told apart by its id. A subcategory counts only when it is
Included (Yes) and has a current and a target level; Included No is left out of everything. Its Current Status fill
marks a lowered level or a level 4 claim (report_style.json review_fills).

Steps: one per level crossed, from the current level to the target, for every counted subcategory below its target
(joined rows each get their own). A CSF outcome whose External AI answer (Considerations) is below the outcome's
target gets its own steps too, from that level, as "<id> (External AI)" with the outcome's priority. The first step goes in its priority's first phase, each later step one phase on,
and the last phase holds the rest. A prerequisite (roadmap_rules.json dependencies) moves up: for a dependant's step
to level L, every prerequisite step to level L or below is moved to that step's phase if it was later. Order: phase,
then priority, then gap (largest first), then framework and profile order; within a phase a prerequisite's steps come
before its dependant's.
"""

import heapq
import json
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from config import PROFILE_SHEETS, REPORT_STYLE, ROADMAP_RULES, SCORING_RULES, run_file  # noqa: E402

FRAMEWORKS = ("csf", "ai_rmf")

CSF_SUB, CSF_CAT, CSF_FN = re.compile(r"^[A-Z]{2}\.[A-Z]{2}-\d{2}$"), re.compile(r"^[A-Z]{2}\.[A-Z]{2}$"), re.compile(r"^[A-Z]{2}$")
AI_SUB, AI_CAT = re.compile(r"^([A-Z]+) (\d+)\.(\d+)$"), re.compile(r"^([A-Za-z]+)\s*(\d+)$")


def load_rules(roadmap=None, style=None, scoring=None) -> dict:
    """The three rule files as one dict: roadmap, style, scoring. Paths default to the real files (tests pass frozen
    copies)."""
    rules = {"roadmap": json.loads(Path(roadmap or ROADMAP_RULES).read_text()),
             "style": json.loads(Path(style or REPORT_STYLE).read_text()),
             "scoring": json.loads(Path(scoring or SCORING_RULES).read_text())}
    cycle = dependency_cycle(rules["roadmap"]["dependencies"])
    if cycle:
        raise ValueError(f"roadmap_rules.json dependencies form a cycle: {' -> '.join(cycle)}")
    return rules


def dependency_cycle(deps: list) -> list:
    """A cycle in the prerequisite links, as a list of ids, or []."""
    graph = {}
    for d in deps:
        graph.setdefault(d["prerequisite"], []).append(d["dependant"])
    state, path = {}, []

    def visit(n):
        state[n] = 1
        path.append(n)
        for m in graph.get(n, []):
            if state.get(m) == 1:
                return path[path.index(m):] + [m]
            if not state.get(m):
                found = visit(m)
                if found:
                    return found
        state[n] = 2
        path.pop()
        return []

    for n in list(graph):
        if not state.get(n):
            found = visit(n)
            if found:
                return found
    return []


def text(value) -> str:
    return str(value).strip() if value is not None else ""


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


def template_regex(template: str, **groups) -> re.Pattern:
    """A regex that reads back a scoring_rules.json text: each {name} becomes the group given for it."""
    pattern = re.escape(template)
    for name, group in groups.items():
        pattern = pattern.replace(re.escape("{" + name + "}"), f"(?P<{name}>{group})")
    return re.compile(pattern)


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


def read_profile(path, framework: str, rules: dict) -> dict:
    """{functions, categories, outcomes} of one final profile, in profile order. outcomes: the subcategories counted
    (Included Yes, with a current and a target level)."""
    spec = rules["roadmap"]["profiles"][framework]
    fills = {v.lstrip("#").upper(): k for k, v in rules["style"]["review_fills"].items()}
    colours = rules["style"]["function_colours"][framework]
    scoring_texts = rules["scoring"]["texts"]
    who_re = template_regex(scoring_texts["current_state"].split("{how}")[-1].strip(), who=".+")
    ws = openpyxl.load_workbook(path)[PROFILE_SHEETS[framework]]
    header = {header_key(c.value): c.column - 1 for c in ws[1] if c.value is not None}
    missing = [h for h in list(spec["columns"].values()) + rules["roadmap"]["detail_columns"][framework]
               if header_key(h) not in header]
    if missing:
        raise ValueError(f"{Path(path).name}: columns not found: {missing}")
    col = {k: header[header_key(h)] for k, h in spec["columns"].items()}
    detail_cols = [(h, header[header_key(h)]) for h in rules["roadmap"]["detail_columns"][framework]]

    functions, categories, outcomes, left_out = [], [], [], 0
    for cells in ws.iter_rows(min_row=2):
        def get(key):
            return text(cells[col[key]].value) if key in col else ""
        kind, oid, fn, cat = classify(framework, get("id"))
        if kind == "function":
            functions.append({"id": oid, "description": get("description"), "colour": colours.get(oid, "#888888")})
        elif kind == "category":
            categories.append({"id": oid, "function": fn, "description": get("description")})
        elif kind == "subcategory":
            current, target = level(get("current")), level(get("target"))
            if get("included").lower() != "yes":
                left_out += get("included").lower() == "no"
                continue
            if current is None or target is None:
                continue
            owner = get("owner")
            if not owner and "current_state" in col:
                m = who_re.search(get("current_state"))
                owner = m.group("who").strip() if m else ""
            outcomes.append({
                "framework": framework, "id": oid, "function": fn, "category": cat,
                "description": get("description"), "priority": get("priority"),
                "current": current, "target": target, "gap": max(target - current, 0),
                "owner": owner, "practices": get("practices"), "references": get("references"),
                "notes": get("notes"), "considerations": get("considerations"),
                "review": fills.get(hex_fill(cells[col["current"]])),
                "detail": [(h, text(cells[i].value)) for h, i in detail_cols if text(cells[i].value)],
                "row": len(outcomes),
            })
    return {"functions": functions, "categories": categories, "outcomes": outcomes, "left_out": left_out}


def step_content(outcome: dict, to: int, rules: dict) -> dict:
    """What to do, what proves it, the owner and the references of one step to level `to`."""
    levels = rules["scoring"]["target_levels"]
    texts = rules["scoring"]["texts"]
    requires = {v["requires"] for v in levels.values()}
    evidence_re = template_regex(texts["target_state_evidence"], show=".+")
    cis_prefix = texts["references_cis"].split("{")[0]
    todo, proof_extra, refs = [], "", outcome["references"]
    for line in outcome["practices"].splitlines():
        if line.strip() in requires:
            continue
        m = evidence_re.fullmatch(line.strip())
        if m:
            proof_extra = m.group("show")
        elif not outcome["references"] and line.startswith(cis_prefix):
            refs = line.strip()
        else:
            todo.append(line)
    step_level = levels.get(str(to), {})
    proves = step_level.get("evidence", "")
    if proof_extra and to == outcome["target"]:
        proves = f"{proves}; {proof_extra}" if proves else proof_extra
    return {"requires": step_level.get("requires", ""), "todo": "\n".join(todo).strip(), "proves": proves,
            "owner": outcome["owner"], "references": refs}


def external_outcomes(outcomes: list, rules: dict) -> list:
    """One entry per External AI answer below its CSF outcome's target (score.py writes it in Considerations as
    scoring_rules.json texts considerations): the outcome with id "<id> (External AI)" (roadmap_rules.json texts
    external_step_id), its current level the External AI level, and outcome_id, threat and ext_level."""
    texts = rules["roadmap"]["texts"]
    ext_re = template_regex(rules["scoring"]["texts"]["considerations"], threat=".+?", level=r"\d")
    out = []
    for o in outcomes:
        for line in o.get("considerations", "").splitlines():
            m = ext_re.fullmatch(line.strip())
            if not m or int(m.group("level")) >= o["target"]:
                continue
            ext, threat = int(m.group("level")), m.group("threat")
            out.append({**o, "id": texts["external_step_id"].format(id=o["id"]), "outcome_id": o["id"],
                        "threat": threat, "ext_level": ext, "current": ext, "gap": o["target"] - ext,
                        "description": texts["external_step_description"].format(threat=threat,
                                                                                 description=o["description"]),
                        "practices": texts["external_step_todo"].format(threat=threat)})
    return out


def build_roadmap(outcomes: list, rules: dict) -> list:
    """The ordered steps of every counted outcome below its target, and of every External AI answer below its
    outcome's target (both frameworks together, so a prerequisite in one framework can move a step in the other).
    Each step: framework, id, from, to, phase (id), outcome."""
    rm = rules["roadmap"]
    outcomes = list(outcomes) + external_outcomes(outcomes, rules)
    phases = [p["id"] for p in rm["phases"]["order"]]
    prio = {p: i for i, p in enumerate(rm["priority_order"])}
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
    deps = [d for d in rm["dependencies"] if d["prerequisite"] in by_id and d["dependant"] in by_id]
    changed = True
    while changed:        # a move can make a prerequisite's own prerequisite move too
        changed = False
        for d in deps:
            for dep_step in by_id[d["dependant"]]:
                for pre in by_id[d["prerequisite"]]:
                    if pre["to"] <= dep_step["to"] and pre["phase_ix"] > dep_step["phase_ix"]:
                        pre["phase_ix"] = dep_step["phase_ix"]
                        changed = True

    def key(s):
        o = s["outcome"]
        return (s["phase_ix"], prio.get(o["priority"], len(prio)), -o["gap"], fw_rank[s["framework"]], o["row"], s["to"])

    ordered = []
    for ix in range(len(phases)):
        group = sorted((s for s in steps if s["phase_ix"] == ix), key=key)
        ordered += prerequisites_first(group, deps, key)
    for s in ordered:
        s["phase"] = phases[s.pop("phase_ix")]
        s["content"] = step_content(s["outcome"], s["to"], rules)
    return ordered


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


def phase_counts(steps: list, rules: dict) -> dict:
    """{framework: {phase id: steps}} for every phase."""
    phases = [p["id"] for p in rules["roadmap"]["phases"]["order"]]
    counts = {f: {p: 0 for p in phases} for f in FRAMEWORKS}
    for s in steps:
        counts[s["framework"]][s["phase"]] += 1
    return counts
