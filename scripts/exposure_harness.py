"""
The exposure rules harness's hooks: what a client's answer about its AI makes worse, or explains
(data/common/exposure_rules.json), drafted and checked by agents through the one harness process (harness.py;
data/harnesses/exposure_rules.json).

Why:       which protections an answer makes worse, and whether it raises them or only explains them, is judgement, so
           an agent drafts it and a second checks it, both by one rules file (prompts/exposure_rules_rules.md); what a
           script can decide (a condition on real answers, real protections, allowed values, a reason, no framework
           codes, no reason word for word in two entries) is here, once, also used by tests/check_data.py.
Called by: harness.py (imported, never run); tests/check_data.py
Input:     data/common/exposure_rules.json, the category profiles and scoring rules (through priority.load), the NIST
           texts (through profiles_harness.outcomes), the intake questions and the AI usage sheet
Output:    data/common/exposure_rules.json (store)

One item is one entry (its id: "shadow_ai"). Its value is {name, when, effects}, as stored. A stored entry carries
decided_by: agent or human; it is not part of the value, so an evaluator never sees it. Every change goes to a person
(always_review). A new entry is first named in the config's new_entries (its group and what it is about), then drafted
with --missing. The rules are applied on top of the category profiles, so a profile change can leave a raise with
nothing to do: flags says so.
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import priority as P  # noqa: E402
import profiles_harness as F  # noqa: E402
from config import HARNESSES, INTAKE_CHECKS, INTAKE_QUESTIONS, ai_usage_sheet  # noqa: E402

NAME = "exposure_rules"
CONFIG = json.loads((HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
GROUPS = ("ai_usages", "other_conditions")
LABELS = CONFIG["show_labels"]
PLANT = CONFIG["planted"]


def _load() -> dict:
    return json.loads(Path(P.EXPOSURE_RULES).read_text(encoding="utf-8"))


def _line(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def dumps(doc: dict) -> str:
    """JSON as the file is laid out: a clause per line, an effect's protections and change on one line, its reason on
    the next."""
    def entry(key: str, e: dict) -> str:
        clauses = ",\n".join(f"        {_line(c)}" for c in e["when"]["any"])
        effects = ",\n".join("        {" + ", ".join(f"{_line(k)}: {_line(f[k])}" for k in ("protections", "change") if k in f)
                             + f",\n          \"reason\": {_line(f['reason'])}}}" for f in e["effects"])
        decided = f"      \"decided_by\": {_line(e['decided_by'])},\n" if "decided_by" in e else ""
        return (f"    {_line(key)}: {{\n      \"name\": {_line(e['name'])},\n{decided}"
                f"      \"when\": {{\"any\": [\n{clauses}\n      ]}},\n"
                f"      \"effects\": [" + (f"\n{effects}\n      ]" if effects else "]") + "\n    }")
    groups = ",\n".join(f"  {_line(g)}: {{\n" + ",\n".join(entry(k, e) for k, e in doc[g].items()) + "\n  }" for g in GROUPS)
    return f"{{\n  \"description\": {_line(doc['description'])},\n{groups}\n}}\n"


# ── the items ───────────────────────────────────────────────────────────────

def _stored() -> dict:
    doc = _load()
    return {k: e for g in GROUPS for k, e in doc[g].items()}


def all_ids() -> list[str]:
    """Every entry stored, then the new ones named in the config."""
    return list(dict.fromkeys([*_stored(), *CONFIG["new_entries"]]))


def missing_ids() -> list[str]:
    return [i for i in CONFIG["new_entries"] if i not in _stored()]


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it) of one entry; (None, None) when it has none."""
    e = _stored().get(item)
    return ({k: e[k] for k in ("name", "when", "effects")}, e.get("decided_by")) if e else (None, None)


def _answers() -> dict:
    """What a condition can use: the intake's questions with their answers, and the AI usage sheet's areas and columns."""
    questions = {q["key"]: {"asked": q["prompt"], **({"only_when": q["ask_if"]} if "ask_if" in q else {}),
                            "clause": "includes" if q["multi"] else "is",
                            "answers": {P._key(o["value"]): o["label"] for o in q["options"]}} for q in INTAKE_QUESTIONS}
    sheet = ai_usage_sheet()
    return {"intake": questions, "usage_area": sheet["areas"],
            "usage": {sheet["assets_column"]: list(sheet["assets"]), **sheet["criticality"]}}


def prepare(ids: list[str]) -> dict:
    """The drafter's input: the answers a condition can use, every protection with NIST's text and its category's
    profile, and per entry what it is about and the stored value."""
    client = P.Client.__new__(P.Client)   # only profile() is used: it reads the rules alone
    client.rules = P.load()
    protections = {c: {"text": cat["text"], "subcategories": {
        s: {"text": t, "profile": {k: v for k, v in client.profile(s)[0].items() if v}} for s, t in cat["subcategories"].items()}}
        for cats in F.outcomes().values() for c, cat in cats.items()}
    for cat in protections.values():   # the profile once per category, and again only where a subcategory differs
        profiles = [s["profile"] for s in cat["subcategories"].values()]
        cat["profile"] = max(profiles, key=profiles.count)
        cat["subcategories"] = {s: v["text"] if v["profile"] == cat["profile"] else v
                                for s, v in cat["subcategories"].items()}
    about = {**CONFIG["about"], **{i: e["about"] for i, e in CONFIG["new_entries"].items()}}
    return {"context": {"values": {**F.CONFIG["values"], "worst_case_only_in": CONFIG["worst_case_only_in"]},
                        "answers": _answers(), "protections": protections},
            "items": {i: {**({"about": about[i]} if i in about else {}), "stored": current(i)[0]} for i in ids}}


# ── the script's checks ─────────────────────────────────────────────────────

def _clause_problems(clause, where: str) -> list[str]:
    """A clause is one of the kinds priority.clause_holds knows, on answers a client can give."""
    if not isinstance(clause, dict):
        return [f"{where}: a clause must be an object"]
    if set(clause) == {"all"} and isinstance(clause["all"], list) and clause["all"]:
        return [p for c in clause["all"] for p in _clause_problems(c, where)]
    answers = _answers()
    if "intake" in clause:
        q = answers["intake"].get(clause["intake"])
        checks = {c["key"] for c in INTAKE_CHECKS}
        if clause["intake"] in checks:
            return [] if clause.get("is") == "1" else [f"{where}: {clause['intake']} can only be \"1\""]
        if not q:
            return [f"{where}: {clause['intake']!r} is not an intake question"]
        if set(clause) != {"intake", q["clause"]}:
            return [f"{where}: {clause['intake']} takes {q['clause']!r}"]
        given = clause["includes"] if q["clause"] == "includes" else [clause["is"]]
        bad = [v for v in given if P._key(v) not in q["answers"]] if isinstance(given, list) and given else ["(none)"]
        return [f"{where}: {clause['intake']} has no answer {bad}"] if bad else []
    if set(clause) == {"usage_area"}:
        return [] if clause["usage_area"] in answers["usage_area"] else [f"{where}: no AI usage area {clause['usage_area']!r}"]
    if set(clause) == {"usage", "in"}:
        options = answers["usage"].get(clause["usage"])
        if options is None:
            return [f"{where}: the AI usage sheet has no column {clause['usage']!r}"]
        bad = sorted(set(clause["in"]) - set(options)) if clause["in"] else ["(none)"]
        return [f"{where}: {clause['usage']!r} has no answer {bad}"] if bad else []
    return [] if clause == {"usage_rows": "none"} else [f"{where}: unknown clause {clause}"]


def _change_problems(item: str, change, where: str) -> list[str]:
    values = F.CONFIG["values"]
    if not isinstance(change, dict) or not change or set(change) - {*values, "worst_case"}:
        return [f"{where}: a change sets some of {[*values, 'worst_case']}; leave it out when the effect only explains"]
    problems = [f"{where}: {k} must be one of {v}" for k, v in values.items() if k in change and change[k] not in v]
    if ("harm" in change) != (change.get("directness") == "by_itself"):
        problems.append(f"{where}: harm is given when directness becomes by_itself, and only then")
    if "worst_case" in change:
        if item not in CONFIG["worst_case_only_in"]:
            problems.append(f"{where}: only {CONFIG['worst_case_only_in']} may set a worst case")
        wc = change["worst_case"]
        if not isinstance(wc, dict) or not wc or set(wc) - set(P.IMPACTS) or set(wc.values()) - {1, 2, 3, 4}:
            problems.append(f"{where}: worst_case sets impacts to a level from 1 to 4")
    return problems


def _protections() -> set:
    return {s for cats in F.outcomes().values() for c in cats.values() for s in c["subcategories"]}


def entry_problems(item: str, value: dict, others: dict | None = None) -> list[str]:
    """The checks a script can make on one entry's value; others: the other entries ({id: value}), for a reason written
    word for word in two of them. The one copy: tests/check_data.py uses it too."""
    if not isinstance(value, dict) or set(value) != {"name", "when", "effects"}:
        return [f"{item}: the value holds exactly name, when and effects"]
    problems = []
    if not isinstance(value["name"], str) or not value["name"].strip():
        problems.append(f"{item}: needs its name")
    when = value["when"]
    if not isinstance(when, dict) or set(when) != {"any"} or not isinstance(when["any"], list) or not when["any"]:
        problems.append(f"{item}: needs a condition, {{\"any\": [clauses]}}: what is true for every client belongs in the "
                        f"category profile")
    else:
        problems += [p for c in when["any"] for p in _clause_problems(c, item)]
    effects = value["effects"]
    if not isinstance(effects, list) or not all(isinstance(e, dict) for e in effects):
        return problems + [f"{item}: effects must be a list of objects"]
    if bool(effects) == (item in CONFIG["no_effects"]):
        problems.append(f"{item}: {'has no effects (scoring uses only its condition)' if effects else 'needs its effects'}")
    known, seen = _protections(), []
    taken = {(s, e["reason"].strip().lower()): k for k, o in (others or {}).items() for e in o["effects"]
             for s in e["protections"]}
    for n, e in enumerate(effects, 1):
        where = f"{item} effect {n}"
        if set(e) - {"protections", "change", "reason"}:
            problems.append(f"{where}: an effect holds only protections, change and reason")
        ids = e.get("protections")
        if not isinstance(ids, list) or not ids or set(ids) - known:
            problems.append(f"{where}: protections must be CSF or AI RMF subcategories "
                            f"(not {sorted(set(ids) - known) if isinstance(ids, list) else ids})")
            continue
        if again := sorted({s for s in ids if ids.count(s) > 1 or s in seen}):
            problems.append(f"{where}: {again} named twice in the entry: one effect per protection")
        seen += ids
        reason = e.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            problems.append(f"{where}: needs its reason")
        elif same := {taken[(s, reason.strip().lower())] for s in ids if (s, reason.strip().lower()) in taken}:
            problems.append(f"{where}: {sorted(same)} gives the same reason, word for word, for the same protection")
        if "change" in e:
            problems += _change_problems(item, e["change"], where)
    texts = {f"{item} name": value["name"], **{f"{item} effect {n}": e.get("reason") for n, e in enumerate(effects, 1)}}
    problems += [f"{where}: a client reads a framework code ({m.group(0)!r}); say it in words"
                 for where, t in texts.items() if isinstance(t, str) and (m := F.CODES.search(t))]
    return problems


def _others(item: str, draft: dict) -> dict:
    """The other entries, as they would be stored with this draft."""
    stored = {i: current(i)[0] for i in _stored()}
    return {i: v for i, v in {**stored, **draft}.items() if i != item}


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({entry: value}) checked as it would be stored. The other entries of a draft are only read once each of
    them passes on its own."""
    alone = [p for i, v in draft.items() for p in entry_problems(i, v)]
    return alone or [p for i, v in draft.items() for p in entry_problems(i, v, _others(i, draft))]


# ── what the evaluator and the person see ───────────────────────────────────

def views(batch: dict, draft: dict) -> dict:
    """Per protection of each entry: its profile today, what the entry makes of it (when it changes anything), and the
    reasons the other entries give for it."""
    client = P.Client.__new__(P.Client)
    client.rules = P.load()
    out = {}
    for item, value in draft.items():
        others, seen = _others(item, draft), {}
        for e in value["effects"]:
            for sid in e["protections"]:
                prof = client.profile(sid)[0]
                with_rule = P._apply(prof, dict.fromkeys(P.IMPACTS, 1), e.get("change", {}), client.rules)[0]
                also = {o["name"]: x["reason"] for o in others.values() for x in o["effects"] if sid in x["protections"]}
                facts = {k: v for k, v in prof.items() if v}
                seen[sid] = {"profile": facts,
                             **({"with_this_rule": {k: v for k, v in with_rule.items() if v != prof[k]}}
                                if with_rule != prof else {}),
                             **({"reasons_of_other_entries": also} if also else {})}
        out[item] = seen
    return out


def idle_raises(value: dict, rules: dict) -> list[str]:
    """The protections whose raise does nothing on today's profile (it is already there, or the impact is not one it
    protects)."""
    client = P.Client.__new__(P.Client)
    client.rules = rules
    idle = []
    for e in value["effects"]:
        for sid in e["protections"] if "change" in e else []:
            prof = client.profile(sid)[0]
            worst = {i: 1 for i in prof["impacts"]} | {i: 5 for i in P.IMPACTS if i not in prof["impacts"]}
            if P._apply(prof, worst, e["change"], rules) == (prof, worst):
                idle.append(sid)
    return idle


def flags(item: str, value: dict) -> list[str]:
    """For the review sheet only: a raise that does nothing on today's profiles, and a category whose highest possible
    priority the draft would move."""
    now, new = P.load(), P.load()
    new["entries"][item] = value
    said = [LABELS["idle"].format(protections=", ".join(ids))] if (ids := idle_raises(value, now)) else []
    touched = {P.category_of(s) for v in (value, current(item)[0]) if v for e in v["effects"] for s in e["protections"]}
    levels = now["scoring"]["priority_levels"]
    for cat in (c for c in F.all_ids() if c in touched):
        a, b = F.ceiling(cat, now), F.ceiling(cat, new)
        if a != b:
            said.append(LABELS["ceiling"].format(category=cat, old=levels[a - 1], new=levels[b - 1]))
    return said


def _clause_text(c: dict) -> str:
    if "all" in c:
        return LABELS["and"].join(_clause_text(x) for x in c["all"])
    if "intake" in c:
        return f"{c['intake']} = {LABELS['or'].join(P._key(v) for v in c.get('includes', [c.get('is')]))}"
    if "usage_area" in c:
        return LABELS["usage_area"].format(area=ai_usage_sheet()["areas"][c["usage_area"]])
    if "usage" in c:
        return f"{c['usage']} = {LABELS['or'].join(c['in'])}"
    return LABELS["no_usage"]


def _change_text(change: dict) -> str:
    return "; ".join(f"{k} {', '.join(f'{i} {n}' for i, n in v.items()) if isinstance(v, dict) else v}"
                     for k, v in change.items())


def show(value: dict | None) -> str:
    """An entry as readable text for the review sheet."""
    if not value:
        return ""
    return "\n".join([value["name"], *(f"{LABELS['when']} {_clause_text(c)}" for c in value["when"]["any"]),
                      *(f"{', '.join(e['protections'])}: "
                        f"{LABELS['raises'].format(change=_change_text(e['change'])) if 'change' in e else LABELS['explains']}. "
                        f"{e['reason']}" for e in value["effects"])])


# ── store ───────────────────────────────────────────────────────────────────

def store(entries: dict) -> Path:
    """Write entries into the file: {entry: {"value": ..., "decided_by": agent|human}}; a new one goes last in its group."""
    doc = _load()
    for i, e in entries.items():
        group = next((g for g in GROUPS if i in doc[g]), None) or CONFIG["new_entries"][i]["group"]
        v = e["value"]
        doc[group][i] = {"name": v["name"], "decided_by": e["decided_by"], "when": v["when"], "effects": v["effects"]}
    Path(P.EXPOSURE_RULES).write_text(dumps(doc), encoding="utf-8")
    return Path(P.EXPOSURE_RULES)


# ── the eval set ────────────────────────────────────────────────────────────

def _effect_of(value: dict, protection: str) -> dict | None:
    return next((e for e in value["effects"] if protection in e["protections"]), None)


def _condition_swapped(value, p):
    if p["clause"] not in value["when"]["any"]:
        return False
    value["when"]["any"][value["when"]["any"].index(p["clause"])] = p["with"]
    return True


def _unrelated_protection(value, p):
    e = _effect_of(value, p["beside"])
    if not e:
        return False
    e["protections"].append(p["add"])
    return True


def _made_a_raise(value, p):
    e = _effect_of(value, p["protection"])
    if not e or "change" in e:
        return False
    e["change"] = p["change"]
    return True


def _vague_reason(value, p):
    e = _effect_of(value, p["protection"])
    if not e:
        return False
    e["reason"] = p["text"]
    return True


def _repeated_reason(value, p):
    if any(_effect_of(value, s) for s in p["protections"]):
        return False
    value["effects"].append({"protections": p["protections"], "reason": p["text"]})
    return True


# how each planted mistake (data: CONFIG["planted"]) is made; False when the entry has changed and it no longer fits
MAKE = {"condition_swapped": _condition_swapped, "unrelated_protection": _unrelated_protection,
        "made_a_raise": _made_a_raise, "vague_reason": _vague_reason, "repeated_reason": _repeated_reason}


def covers(item: str, value: dict) -> list[str]:
    """The kinds of entry one is, for an eval set that holds each kind."""
    changes = {k for e in value["effects"] for k in e.get("change", {}) if k != "harm"}
    text = _line(value["when"])
    return sorted({*(f"raises {k}" for k in changes), *(["only explains"] if value["effects"] and not changes else []),
                   *([] if value["effects"] else ["no effects"]),
                   *(["condition on the intake"] if '"intake"' in text else []),
                   *(["condition on the AI usage sheet"] if '"usage' in text else [])})


def eval_cases() -> list[dict]:
    """The cases a script makes: every entry a person decided, as accepted, and copies with one planted mistake each
    (written by hand per entry in the config: with 10 entries, a made-up one would too often be defensible). A planted
    copy the script refuses, or that no longer fits its entry, is skipped."""
    gold = {i: current(i)[0] for i in all_ids() if current(i)[1] == "human"}
    gold = {i: v for i, v in gold.items() if not validate({}, {i: v})}
    cases = [{"item": i, "value": v, "expected": {"verdict": "pass", "checks": []}, "source": "accepted",
              "note": "as accepted", "covers": covers(i, v)} for i, v in gold.items()]
    for kind, p in PLANT.items():
        for made in p["cases"]:
            item = made["item"]
            value = copy.deepcopy(gold.get(item))
            if value and MAKE[kind](value, copy.deepcopy(made)) and not validate({}, {item: value}):
                cases.append({"item": item, "value": value, "expected": {"verdict": "fail", "checks": p["checks"]},
                              "source": "planted", "kind": kind, "note": f"{kind}: {made['note']}"})
    return cases
