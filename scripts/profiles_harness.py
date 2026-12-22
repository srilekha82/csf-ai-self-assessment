"""
The category profiles harness's hooks: how a gap in each CSF 2.0 and AI RMF category leads to harm
(data/csf/category_profiles.json, data/ai/category_profiles.json), drafted and checked by agents through the one
harness process (harness.py; data/harnesses/category_profiles.json).

Why:       which impacts a gap harms, how directly and how far, is judgement, so an agent drafts it and a second checks
           it, both by one rules file (prompts/category_profiles_rules.md); what a script can decide (allowed values,
           harm only by itself, placeholders, reasons, framework codes in client text, exceptions that change nothing)
           is here, once, also used by tests/check_data.py, so the evaluator judges only meaning.
Called by: harness.py (imported, never run); tests/check_data.py
Input:     the two category_profiles.json, data/csf/csf2_core.json, data/ai/ai_rmf_core.json, the scoring rules and
           exposure rules (through priority.load)
Output:    the category_profiles.json of the categories stored (store)

One item is one category, CSF or AI RMF (its id: "PR.AA", "GOVERN 1"). Its value is its profile as stored, with the
exceptions of its own subcategories under `exceptions`. A stored category carries decided_by: agent or human (it covers
its exceptions too); it is not part of the value, so an evaluator never sees it. Every change goes to a person
(always_review). Only categories a person decided are the eval set's gold.

  ceiling(category, rules)   the highest priority (1-4) any client can get in it: every answer at its worst and every
                             exposure rule holding. The data check pins each one; the review sheet says when a draft
                             would move it (flags).
"""

import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import priority as P  # noqa: E402
from ai_bank_common import core_subcategories  # noqa: E402
from config import AI_CORE, CATEGORY_PROFILES, CSF_CORE, HARNESSES  # noqa: E402

NAME = "category_profiles"
CONFIG = json.loads((HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
FACTS = ("impacts", "directness", "harm", "reach")
CODES = re.compile(CONFIG["framework_codes"])   # a CSF or AI RMF id: never in what a client reads
LABELS = CONFIG["show_labels"]
PLANT = CONFIG["planted"]


def _load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _line(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def dumps(doc: dict) -> str:
    """JSON as the profile files are laid out: per category or exception its facts on one line, its text on the next."""
    def block(entries: dict, text: str) -> str:
        rows = []
        for key, e in entries.items():
            facts = ", ".join(f"{_line(k)}: {_line(v)}" for k, v in e.items() if k != text)
            rows.append(f"    {_line(key)}: {{{facts},\n      {_line(text)}: {_line(e[text])}}}")
        return "{\n" + ",\n".join(rows) + "\n  }"
    return (f'{{\n  "description": {_line(doc["description"])},\n  "categories": {block(doc["categories"], "line")},\n'
            f'  "exceptions": {block(doc["exceptions"], "reason")}\n}}\n')


def outcomes() -> dict:
    """{framework: {category: {"text": NIST's category text, "subcategories": {id: outcome}}}}, in the cores' order."""
    out = {"csf": {}, "ai_rmf": {}}
    for s in _load(CSF_CORE)["subcategories"]:
        if not s["subcategory_text"].startswith("[Withdrawn"):
            cat = out["csf"].setdefault(s["category_id"], {"text": s["category_text"], "subcategories": {}})
            cat["subcategories"][s["subcategory_id"]] = s["subcategory_text"]
    core = _load(AI_CORE)
    texts = {c["category_id"]: c["category_text"] for f in core["functions"] for c in f["categories"]}
    for s in core_subcategories(core):
        cat = P.category_of(s["subcategory_id"])
        out["ai_rmf"].setdefault(cat, {"text": texts[cat], "subcategories": {}})["subcategories"][
            s["subcategory_id"]] = s["outcome"]
    return out


def framework(item: str) -> str:
    return next(fw for fw, cats in outcomes().items() if item in cats)


# ── the items ───────────────────────────────────────────────────────────────

def all_ids() -> list[str]:
    """Every category, CSF then AI RMF, in the cores' order."""
    return [c for cats in outcomes().values() for c in cats]


def missing_ids() -> list[str]:
    """The categories with no profile yet (NIST's text changed since)."""
    return [i for i in all_ids() if current(i)[0] is None]


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it) of one category; (None, None) when it has none."""
    doc = _load(CATEGORY_PROFILES[framework(item)])
    if item not in doc["categories"]:
        return None, None
    prof = dict(doc["categories"][item])
    decided_by = prof.pop("decided_by", None)
    prof["exceptions"] = {s: e for s, e in doc["exceptions"].items() if P.category_of(s) == item}
    return prof, decided_by


def _related(item: str) -> dict:
    """The facts of the other framework's categories with the same kinds of practice (related, by function), so that
    the two can be compared (rules file P8). Never the item's own framework: it would show a planted copy's original."""
    other = "ai_rmf" if framework(item) == "csf" else "csf"
    doc, texts = _load(CATEGORY_PROFILES[other]), outcomes()[other]
    starts = next(v for k, v in CONFIG["related"].items() if item.startswith(k))
    return {c: {"text": texts[c]["text"], **{k: p[k] for k in FACTS if k in p},
                "exceptions": {s: {k: v for k, v in e.items() if k != "reason"} | {"outcome": texts[c]["subcategories"][s]}
                               for s, e in doc["exceptions"].items() if P.category_of(s) == c}}
            for c, p in doc["categories"].items() if c.startswith(tuple(starts))}


def prepare(ids: list[str]) -> dict:
    """The drafter's input: per category NIST's text, its subcategories' outcomes, the related categories of the other
    framework, and the stored value."""
    out = outcomes()
    return {"context": {"values": {"impacts": list(P.IMPACTS), **CONFIG["values"]}},
            "items": {i: {"framework": framework(i), "category": out[framework(i)][i]["text"],
                          "subcategories": out[framework(i)][i]["subcategories"], "related": _related(i),
                          "stored": current(i)[0]} for i in ids}}


# ── the script's checks ─────────────────────────────────────────────────────

def _fact_problems(prof: dict, where: str) -> list[str]:
    """Allowed values only; harm says how a gap acts by itself, so it is there only, and always, for by_itself."""
    values = CONFIG["values"]
    imp = prof.get("impacts")
    problems = []
    if not isinstance(imp, list) or not imp or not set(imp) <= set(P.IMPACTS) or len(set(imp)) != len(imp):
        problems.append(f"{where}: impacts must be some of {list(P.IMPACTS)}, each once")
    problems += [f"{where}: {k} must be one of {values[k]}" for k in ("directness", "reach") if prof.get(k) not in values[k]]
    if ("harm" in prof) != (prof.get("directness") == "by_itself"):
        problems.append(f"{where}: harm is given for by_itself, and only then")
    elif "harm" in prof and prof["harm"] not in values["harm"]:
        problems.append(f"{where}: harm must be one of {values['harm']}")
    return problems


def merged(base: dict, exc: dict) -> dict:
    """A subcategory's facts: its category's, with the exception's over them."""
    prof = {k: base[k] for k in FACTS if k in base} | {k: exc[k] for k in FACTS if k in exc}
    prof["impacts"] = [*prof["impacts"], *(i for i in exc.get("add_impacts", []) if i not in prof["impacts"])]
    if prof["directness"] != "by_itself":
        prof.pop("harm", None)   # the category's harm only applies by itself
    return prof


def profile_problems(item: str, value: dict, subcategories) -> list[str]:
    """The checks a script can make on one category's value. The one copy: tests/check_data.py uses it too."""
    if not isinstance(value, dict) or not isinstance(value.get("exceptions"), dict):
        return [f"{item}: the value must hold the category's profile, with exceptions ({{}} when none)"]
    extra = set(value) - {*FACTS, "line", "exceptions"}
    problems = [f"{item}: unknown keys {sorted(extra)}"] if extra else []
    problems += _fact_problems(value, item)
    line = value.get("line")
    if not isinstance(line, str) or not line.strip():
        problems.append(f"{item}: needs its line")
    if problems:
        return problems
    unfit = set(re.findall(r"\{(\w*)\}", line)) - (set(value["impacts"]) & set(CONFIG["placeholders"]))
    if unfit:
        problems.append(f"{item}: the line names {sorted(unfit)}, not a placeholder of an impact the category protects")
    base = {k: value[k] for k in FACTS if k in value}
    for sid, e in value["exceptions"].items():
        if sid not in subcategories:
            problems.append(f"{sid}: not a subcategory of {item}")
            continue
        if not isinstance(e, dict) or set(e) - {*FACTS, "add_impacts", "reason"}:
            problems.append(f"{sid}: an exception holds only {[*FACTS, 'add_impacts', 'reason']}")
            continue
        if not isinstance(e.get("reason"), str) or not e["reason"].strip():
            problems.append(f"{sid}: an exception needs its reason")
        prof = merged(base, e)
        bad = _fact_problems(prof, sid)
        problems += bad
        if not bad and (prof == base or any(k in e and e[k] == base.get(k) for k in FACTS)
                        or set(e.get("add_impacts", [])) & set(base["impacts"])):
            problems.append(f"{sid}: the exception repeats what its category already says: name only what differs")
    return problems


def text_problems(item: str, value: dict) -> list[str]:
    """No framework code in what a client reads (rules file P6, P7): the line and the exceptions' reasons."""
    texts = {item: value.get("line", ""), **{s: e.get("reason", "") for s, e in value.get("exceptions", {}).items()}}
    return [f"{where}: a client reads a framework code ({m.group(0)!r}); say it in words"
            for where, t in texts.items() if (m := CODES.search(t))]


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({category: value}) checked as it would be stored."""
    problems = []
    for item, value in draft.items():
        found = profile_problems(item, value, batch["items"][item]["subcategories"])
        problems += found or text_problems(item, value)
    return problems


# ── what the evaluator and the person see ───────────────────────────────────

def _rules_with(draft: dict) -> dict:
    """Every scoring rule (priority.load), with the drafted categories in place of the stored ones."""
    rules = P.load()
    for item, value in draft.items():
        doc = rules["profiles"][framework(item)]
        doc["categories"][item] = {k: v for k, v in value.items() if k != "exceptions"}
        doc["exceptions"] = {**{s: e for s, e in doc["exceptions"].items() if P.category_of(s) != item},
                             **value["exceptions"]}
    return rules


def ceiling(item: str, rules: dict) -> int:
    """The highest priority level any client can get in a category: every impact at 4, every exposure rule holding."""
    client = P.Client.__new__(P.Client)   # only profile() is used: it reads the rules alone
    client.rules = rules
    best = 1
    for sid in outcomes()[framework(item)][item]["subcategories"]:
        prof, worst = client.profile(sid)[0], {i: 4 for i in P.IMPACTS}
        for entry in rules["entries"].values():
            for effect in entry["effects"]:
                if sid in effect["protections"]:
                    prof, worst = P._apply(prof, worst, effect.get("change", {}), rules)
        best = max(best, P._severity(prof, worst, rules))
    return best


def _ceiling_name(item: str, value: dict) -> str:
    rules = _rules_with({item: value})
    return rules["scoring"]["priority_levels"][ceiling(item, rules) - 1]


def views(batch: dict, draft: dict) -> dict:
    """Each category as a client gets it: its highest possible priority, and for each typical client (clients, none
    using AI, so that no AI exposure rule adds to it) its line as they read it, its priority, and its exceptions'."""
    rules, out = _rules_with(draft), {}
    clients = {name: P.Client(answers, [], rules) for name, answers in CONFIG["clients"].items()}
    for item, value in draft.items():
        subs = outcomes()[framework(item)][item]["subcategories"]
        plain = next((s for s in subs if s not in value["exceptions"]), None)
        seen = {"highest_possible_priority": rules["scoring"]["priority_levels"][ceiling(item, rules) - 1]}
        for name, c in clients.items():
            seen[name] = {"line": c.outcome(next(iter(subs)))["line"],
                          **({"priority": c.outcome(plain)["priority"]} if plain else {}),
                          **({"exceptions": {s: c.outcome(s)["priority"] for s in value["exceptions"]}}
                             if value["exceptions"] else {})}
        out[item] = seen
    return out


def flags(item: str, value: dict) -> list[str]:
    """For the review sheet only: the category's highest possible priority, when the draft would move it."""
    now = current(item)[0]
    if now is None:
        return []
    old, new = _ceiling_name(item, now), _ceiling_name(item, value)
    return [LABELS["ceiling"].format(old=old, new=new)] if old != new else []


def _facts_text(e: dict) -> str:
    return "; ".join(f"{LABELS[k]}: {', '.join(e[k]) if isinstance(e[k], list) else e[k]}"
                     for k in (*FACTS, "add_impacts") if k in e)


def show(value: dict | None) -> str:
    """A category as readable text for the review sheet."""
    if not value:
        return ""
    return "\n".join([_facts_text(value), f"{LABELS['line']}: {value['line']}",
                      *(f"{LABELS['exception']} {s}: {_facts_text(e)}. {e['reason']}"
                        for s, e in value["exceptions"].items())])


# ── store ───────────────────────────────────────────────────────────────────

def store(entries: dict) -> Path:
    """Write categories into their framework's file: {category: {"value": ..., "decided_by": agent|human}}, in the
    cores' order. Returns the last file written."""
    out, path = outcomes(), None
    for fw in CATEGORY_PROFILES:
        mine = {i: e for i, e in entries.items() if i in out[fw]}
        if not mine:
            continue
        path = CATEGORY_PROFILES[fw]
        doc = _load(path)
        for i, e in mine.items():
            v = e["value"]
            doc["categories"][i] = {**{k: v[k] for k in FACTS if k in v}, "decided_by": e["decided_by"], "line": v["line"]}
            doc["exceptions"] = {s: x for s, x in doc["exceptions"].items() if P.category_of(s) != i} | v["exceptions"]
        subs = [s for c in out[fw].values() for s in c["subcategories"]]
        doc["categories"] = {c: doc["categories"][c] for c in out[fw] if c in doc["categories"]}
        doc["exceptions"] = {s: doc["exceptions"][s] for s in subs if s in doc["exceptions"]}
        path.write_text(dumps(doc), encoding="utf-8")
    return path


# ── the eval set ────────────────────────────────────────────────────────────

def _more_direct(value, subs, p):
    new = p["to"].get(value["directness"])
    if not new:
        return None
    note = p["note"].format(old=value["directness"], new=new)
    value["directness"] = new
    if new == "by_itself":
        value["harm"] = p["harm"]
    return note


def _reach_raised(value, subs, p):
    new = p["to"].get(value["reach"])
    if not new:
        return None
    note = p["note"].format(old=value["reach"], new=new)
    value["reach"] = new
    return note


def _impact_dropped(value, subs, p):
    drop = next((i for i in p["drop"] if i in value["impacts"] and f"{{{i}}}" not in value["line"]), None)
    if not drop or len(value["impacts"]) < 2:
        return None
    value["impacts"].remove(drop)
    return p["note"].format(impact=drop)


def _wrong_harm(value, subs, p):
    if "harm" not in value:
        return None
    old = value["harm"]
    value["harm"] = p["to"][old]
    return p["note"].format(old=old, new=value["harm"])


def _jargon(value, subs, p):
    value["line"] = value["line"].rstrip(".") + p["text"]
    return p["note"]


def _exception_removed(value, subs, p):
    sid = next((s for s in p["subcategories"] if s in value["exceptions"]), None)
    if not sid:
        return None
    del value["exceptions"][sid]
    return p["note"].format(sid=sid)


def _made_up_exception(value, subs, p):
    sid = next((s for s in reversed(list(subs)) if s not in value["exceptions"]), None)
    if not sid or value["reach"] != p["from_reach"]:
        return None
    value["exceptions"][sid] = {"reach": p["reach"], "reason": p["text"]}
    return p["note"].format(sid=sid)


# how each planted mistake (data: CONFIG["planted"]) is made
MAKE = {"more_direct": _more_direct, "reach_raised": _reach_raised, "impact_dropped": _impact_dropped,
        "wrong_harm": _wrong_harm, "jargon": _jargon, "exception_removed": _exception_removed,
        "made_up_exception": _made_up_exception}


def covers(item: str, value: dict) -> list[str]:
    """The kinds of category one is, for an eval set that holds each kind."""
    return sorted({f"function {item.split('.')[0] if '.' in item else item.split()[0]}", f"directness {value['directness']}",
                   f"reach {value['reach']}", "exceptions" if value["exceptions"] else "no exceptions",
                   *([f"harm {value['harm']}"] if "harm" in value else [])})


def eval_cases() -> list[dict]:
    """The cases a script makes: categories as accepted (chosen to cover every kind), and copies of other accepted ones
    with one planted mistake each. Only categories a person decided, and that pass the script's own checks, are used; a
    planted copy the script refuses is skipped: the eval set tests the evaluator, not the script."""
    from harness import pick_covering
    gold = {i: current(i)[0] for i in all_ids() if current(i)[1] == "human"}
    batch = prepare(list(gold))
    gold = {i: v for i, v in gold.items() if not validate(batch, {i: v})}
    # the few categories a kind of mistake can be put into are kept for it
    kept = {P.category_of(s) for s in PLANT["exception_removed"]["subcategories"]}
    accepted = pick_covering({i: covers(i, v) for i, v in gold.items() if i not in kept}, CONFIG["eval_accepted"])
    cases = [{"item": i, "value": gold[i], "expected": {"verdict": "pass", "checks": []}, "source": "accepted",
              "note": "as accepted", "covers": covers(i, gold[i])} for i in accepted]
    others = [i for i in gold if i not in accepted]
    for n, (kind, p) in enumerate(PLANT.items()):
        first = n * len(others) // len(PLANT)   # each kind starts at its own place: every function gets some
        made = []
        for item in others[first:] + others[:first]:
            if item in p.get("skip", []):   # the rules file's worked examples give its answer away
                continue
            value = copy.deepcopy(gold[item])
            note = MAKE[kind](value, batch["items"][item]["subcategories"], p)
            if note is not None and not validate(batch, {item: value}):
                made.append({"item": item, "value": value, "expected": {"verdict": "fail", "checks": p["checks"]},
                             "source": "planted", "kind": kind, "note": f"{kind}: {note}"})
        notes = [c["note"] for c in made]   # different changes first (inside to outside, outside to irreversible)
        made = [c for k, c in enumerate(made) if notes.index(c["note"]) == k] + \
               [c for k, c in enumerate(made) if notes.index(c["note"]) != k]
        cases += made[:CONFIG["eval_planted_per_kind"]]
    return cases
