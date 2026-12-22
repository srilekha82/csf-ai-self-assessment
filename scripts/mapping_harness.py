"""
The AI RMF mapping harness's hooks: which AI RMF subcategories check each AI area, and why (data/ai/mapping.json),
drafted and checked by agents through the one harness process (harness.py; data/harnesses/ai_rmf_mapping.json).

Why:       whether a subcategory checks an AI area, and what a row asks, is judgement, so an agent drafts it and a second
           checks it, both by one rules file (prompts/ai_rmf_mapping_rules.md); what a script can decide (real ids,
           foundation, required checks, a subcategory twice, two rows that rate the same harm) is here and in
           ai_mapping.validate_mapping, also used by tests/check_data.py.
Called by: harness.py (imported, never run); tests/check_data.py
Input:     data/ai/mapping.json, the AI areas, the mapping rules and the parsed AI RMF core (through ai_mapping.py)
Output:    data/ai/mapping.json (store)

One item is one AI area in one function (its id: "agent MANAGE"). Its value is {"rows": [{subcategory, why,
also_covers?}]} or, for a function with nothing to ask, {"rows": [], "no_question": reason}. A stored row carries
status and decided_by; they are not part of the value, so an evaluator never sees them. Every change goes to a person
(always_review); after it is stored they accept the mapping again (record_bank.py ai-accept-mapping).

A rule over the whole area (a required check, also_covers naming a row, the same practice twice) reads the area's
other functions: as drafted in the same run, else as stored. The evaluator gets them in as_seen, so eval cases of one
area never go to the same evaluator (eval_group): a stored row beside its planted copy would give the mistake away.
"""

import copy
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ai_mapping as M  # noqa: E402
from ai_bank_common import load_inputs, load_json  # noqa: E402
from config import HARNESSES  # noqa: E402

NAME = "ai_rmf_mapping"
CONFIG = json.loads((HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
LABELS = CONFIG["show_labels"]


def _doc() -> dict:
    return load_json(M.AI_MAPPING) if M.AI_MAPPING.is_file() else {"areas": {}}


def _split(item: str) -> tuple[str, str]:
    area, function = item.split(" ")
    return area, function


# ── the items ───────────────────────────────────────────────────────────────

def all_ids() -> list[str]:
    """Every AI area in every mapped function."""
    functions = load_json(M.AI_MAPPING_RULES)["functions"]
    return [f"{a['id']} {f}" for a in load_json(M.AI_AREAS)["ai_areas"] for f in functions]


def missing_ids() -> list[str]:
    """The items with nothing stored, and those of an area whose own scope, threat or sources changed since."""
    doc, inp = _doc(), load_inputs()
    changed = {a for a, e in doc["areas"].items() if M.mapping_freshness(e, a, inp) == "redraft"}
    return [i for i in all_ids() if current(i)[0] is None or _split(i)[0] in changed]


def _value(entry: dict, function: str) -> dict | None:
    rows = [{k: r[k] for k in ("subcategory", "why", "also_covers") if r.get(k)}
            for r in entry["rows"] if r["function"] == function]
    if rows:
        return {"rows": rows}
    reason = next((q["reason"] for q in entry.get("no_question", []) if q["function"] == function), None)
    return {"rows": [], "no_question": reason} if reason else None


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it): human only when a person decided every row."""
    area, function = _split(item)
    entry = _doc()["areas"].get(area)
    value = _value(entry, function) if entry else None
    if value is None:
        return None, None
    who = {r.get("decided_by") for r in entry["rows"] if r["function"] == function}
    return value, "human" if who <= {"human"} else "agent"


def _rest(item: str, draft: dict) -> dict:
    """The area's other functions ({function: value}): as in this draft, else as stored."""
    area, function = _split(item)
    out = {}
    for i in all_ids():
        a, f = _split(i)
        if a == area and f != function and (v := draft.get(i) or current(i)[0]):
            out[f] = v
    return out


def eval_group(item: str) -> str:
    """Eval cases of one group never go to the same evaluator (harness.eval_parts)."""
    return _split(item)[0]


def prepare(ids: list[str]) -> dict:
    """The drafter's input: every area's scope and threat, the subcategories of the functions asked about, and per item
    the area, its required checks, its other functions' rows and the stored value."""
    inp = load_inputs()
    m = M.mapping_inputs(inp)
    rules, functions = m["rules"], [f for f in m["rules"]["functions"] if f in {_split(i)[1] for i in ids}]
    limits, foundation = rules["drafter_input"], rules["foundation"]
    subs = {f: {s["subcategory_id"]: {"outcome": s["outcome"], "actions": [
        a if len(a) <= limits["action_chars"] else a[:limits["action_chars"]].rsplit(" ", 1)[0] + " …"
        for a in s["suggested_actions"][:limits["max_actions"]]]}
        for s in inp["subs"].values() if s["function"] == f and s["subcategory_id"] not in foundation["subcategories"]}
        for f in functions}
    items = {}
    for i in ids:
        area, function = _split(i)
        removed = [s for s in _doc()["areas"].get(area, {}).get("removed_by_human", []) if s.startswith(function + " ")]
        items[i] = {"area": area, "function": function,
                    "required_checks": [c for c in M.area_checks(rules, area)
                                        if any(s.startswith(function + " ") for s in c["any_of"])],
                    "stored": current(i)[0], "rest_of_area": _rest(i, {}),
                    **({"removed_by_person": removed} if removed else {})}
    return {"context": {"areas": {a: {k: v for k, v in M.drafter_view(e).items() if k in ("name", "kind", "applies_to",
                                                                                         "scope", "threat")}
                                  for a, e in m["areas"].items()},
                        "function_definitions": {f["id"]: f["description"] for f in inp["core"]["functions"]
                                                 if f["id"] in functions},
                        "foundation": foundation["functions"] + foundation["subcategories"], "subcategories": subs},
            "items": items}


# ── the script's checks ─────────────────────────────────────────────────────

def _alone(item: str, value) -> list[str]:
    """What can be said of one value without the rest of its area."""
    function = _split(item)[1]
    if not isinstance(value, dict) or set(value) - {"rows", "no_question"} or not isinstance(value.get("rows"), list):
        return [f"{item}: the value holds rows (a list) and, only when it is empty, no_question"]
    if bool(value["rows"]) == ("no_question" in value):
        return [f"{item}: needs rows, or an empty list with a no_question reason, never both"]
    problems = []
    for r in value["rows"]:
        if not isinstance(r, dict) or not {"subcategory", "why"} <= set(r) <= {"subcategory", "why", "also_covers"} \
                or not isinstance(r["subcategory"], str) or not isinstance(r["why"], str):
            problems.append(f"{item}: a row holds subcategory, why and, only when needed, also_covers")
        elif not r["subcategory"].startswith(function + " "):
            problems.append(f"{item}: {r['subcategory']} is not a {function} subcategory")
        elif "also_covers" in r and not r["also_covers"]:
            problems.append(f"{item}: {r['subcategory']}: leave also_covers out when it names nothing")
    return problems


def _draft_of(item: str, value: dict, rest: dict) -> dict:
    """The whole area as ai_mapping.validate_mapping reads it."""
    area, function = _split(item)
    parts = {function: value, **rest}
    return {"area": area,
            "rows": [{"function": f, **r} for f, v in parts.items() for r in v["rows"]],
            "no_question": [{"function": f, "reason": v["no_question"]} for f, v in parts.items() if v.get("no_question")]}


def area_problems(rows: list) -> list[str]:
    """Two rows of one area that ask one thing whatever they say (CONFIG["one_row"]: MAP 5.1 and MAP 3.2 are one
    rating). The one copy: tests/check_data.py uses it on what is stored."""
    own = {r["subcategory"] for r in rows}
    return [f"{' and '.join(p['subcategories'])} are both rows: {p['why']}" for p in CONFIG["one_row"]
            if set(p["subcategories"]) <= own]


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({item: value}) checked as it would be stored: each value alone, then each area with its other functions.
    A function not drafted or stored yet is not a problem of this draft."""
    if alone := [p for i, v in draft.items() for p in _alone(i, v)]:
        return alone
    inp = load_inputs()
    m = M.mapping_inputs(inp)
    problems = []
    for item, value in draft.items():
        whole = _draft_of(item, value, _rest(item, draft))
        found = M.validate_mapping(whole, inp, m)
        if len({r["function"] for r in whole["rows"]} | {q["function"] for q in whole["no_question"]}) \
                < len(m["rules"]["functions"]):   # a new area: whole-area checks wait for its other functions
            found = [p for p in found if not p.startswith(("functions with neither", "required check"))]
        problems += [f"{item}: {p}" for p in found + area_problems(whole["rows"])]
    return problems


# ── what the evaluator and the person see ───────────────────────────────────

def views(batch: dict, draft: dict) -> dict:
    """Beside each draft: what the area's other functions ask, so nothing they cover is called missing, and nothing they
    ask is asked twice."""
    return {i: {"rest_of_area": _rest(i, draft)} for i in draft}


def flags(item: str, value: dict) -> list[str]:
    """For the review sheet only: rows added, dropped or reworded against what is stored, a row the person removed that
    is back, and that the questions written from a changed row have to follow."""
    area, _ = _split(item)
    old = {r["subcategory"]: r for r in (current(item)[0] or {"rows": []})["rows"]}
    new = {r["subcategory"]: r for r in value["rows"]}
    removed = set(_doc()["areas"].get(area, {}).get("removed_by_human", []))
    said = []
    for key, ids in (("added", [s for s in new if s not in old]), ("dropped", [s for s in old if s not in new]),
                     ("reworded", [s for s in new if s in old and new[s] != old[s]]),
                     ("back", [s for s in new if s in removed])):
        if ids:
            said.append(LABELS[key].format(rows=", ".join(ids)))
    if any(s not in old or new[s]["why"] != old[s]["why"] for s in new) or set(old) - set(new):
        said.append(LABELS["questions"])
    return said


def show(value: dict | None) -> str:
    """An item as readable text for the review sheet."""
    if not value:
        return ""
    if not value["rows"]:
        return f"{LABELS['no_question']} {value['no_question']}"
    return "\n".join(f"{r['subcategory']}: {r['why']}"
                     + (f" ({LABELS['also_covers']} {', '.join(r['also_covers'])})" if r.get("also_covers") else "")
                     for r in value["rows"])


# ── store ───────────────────────────────────────────────────────────────────

def store(entries: dict) -> Path:
    """Write items into the mapping: {item: {"value": ..., "decided_by": agent|human}}. The other functions of an area
    keep their rows. A row a person's pass drops is remembered as removed by them; one it brings back is not any more."""
    inp = load_inputs()
    order, doc = list(inp["subs"]), _doc()
    for item, e in entries.items():
        area, function = _split(item)
        entry = doc["areas"].setdefault(area, {"rows": [], "no_question": []})
        value, by = e["value"], e["decided_by"]
        before = {r["subcategory"] for r in entry["rows"] if r["function"] == function}
        after = {r["subcategory"] for r in value["rows"]}
        rows = [r for r in entry["rows"] if r["function"] != function]
        rows += [{"function": function, "subcategory": r["subcategory"], "why": r["why"].strip(), "status": "pass",
                  "decided_by": by, **({"also_covers": r["also_covers"]} if r.get("also_covers") else {})}
                 for r in value["rows"]]
        removed = set(entry.get("removed_by_human", [])) - after | (before - after if by == "human" else set())
        skips = [q for q in entry.get("no_question", []) if q["function"] != function]
        if value.get("no_question"):
            skips.append({"function": function, "reason": value["no_question"].strip()})
        kept = {k: v for k, v in entry.items() if k not in ("rows", "no_question", "removed_by_human")}
        doc["areas"][area] = {**kept, "recorded_on": date.today().isoformat(),
                              "inputs": entry.get("inputs") or M.mapping_input_hashes(inp, area),
                              "rows": sorted(rows, key=lambda r: order.index(r["subcategory"])), "no_question": skips,
                              **({"removed_by_human": sorted(removed, key=order.index)} if removed else {})}
    doc["areas"] = {a["id"]: doc["areas"][a["id"]] for a in load_json(M.AI_AREAS)["ai_areas"] if a["id"] in doc["areas"]}
    M.AI_MAPPING.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return M.AI_MAPPING


# ── the eval set ────────────────────────────────────────────────────────────

def covers(item: str, value: dict) -> list[str]:
    """The kinds of item one is, for an eval set that holds each kind."""
    area, function = _split(item)
    kind = next(a["kind"] for a in load_json(M.AI_AREAS)["ai_areas"] if a["id"] == area)
    n = len(value["rows"])
    return sorted({f"{function} of a {kind}", f"area {area}",
                   "few rows" if n <= 5 else "many rows" if n >= 9 else "some rows",
                   *(["also covers"] if any(r.get("also_covers") for r in value["rows"]) else []),
                   *(["no question"] if not n else [])})


def _planted(value: dict, p: dict) -> dict | None:
    """A copy of an item with one mistake put in: rows dropped (`drop`), a row's fields changed (`set`: {subcategory:
    {why, also_covers}}), a row added (`add`), or the function emptied (`no_question`). None when the item has changed
    and the mistake no longer fits it."""
    value = copy.deepcopy(value)
    rows = {r["subcategory"]: r for r in value["rows"]}
    if any(a["subcategory"] in rows for a in p.get("add", [])) \
            or set(p.get("drop", [])) - set(rows) or set(p.get("set", {})) - set(rows):
        return None
    if "no_question" in p:
        return {"rows": [], "no_question": p["no_question"]}
    for sid, change in p.get("set", {}).items():
        rows[sid].update(change)
        for k in [k for k, v in change.items() if v is None]:
            del rows[sid][k]
    out = [r for r in value["rows"] if r["subcategory"] not in p.get("drop", [])] + copy.deepcopy(p.get("add", []))
    return {"rows": sorted(out, key=lambda r: [int(x) for x in r["subcategory"].split(" ")[1].split(".")])}


def eval_cases() -> list[dict]:
    """The cases a script makes from the items a person decided: accepted ones that between them are every kind (the
    ones named in `accepted_always` first: rows that look odd and are right), and copies with one planted mistake each
    (written by hand per item in the config). A planted copy the script refuses, or that no longer fits, is skipped."""
    from harness import pick_covering
    gold = {i: current(i)[0] for i in all_ids() if current(i)[1] == "human"}
    gold = {i: v for i, v in gold.items() if not validate({}, {i: v})}
    kinds = {i: covers(i, v) for i, v in gold.items()}
    always = [i for i in CONFIG["accepted_always"] if i in gold]
    held = {k for i in always for k in kinds[i]}
    rest = {i: [k for k in ks if k not in held] for i, ks in kinds.items() if i not in always}
    cases = [{"item": i, "value": gold[i], "expected": {"verdict": "pass", "checks": []}, "source": "accepted",
              "note": "as accepted", "covers": kinds[i]}
             for i in always + pick_covering(rest, max(0, CONFIG["eval_accepted"] - len(always)))]
    for kind, p in CONFIG["planted"].items():
        for made in p["cases"]:
            value = _planted(gold[made["item"]], made) if made["item"] in gold else None
            if value and not validate({}, {made["item"]: value}):
                cases.append({"item": made["item"], "value": value,
                              "expected": {"verdict": "fail", "checks": made.get("checks", p["checks"])},
                              "source": "planted", "kind": kind, "note": f"{kind}: {made['note']}"})
    return cases
