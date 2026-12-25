"""
Works out the priority (Critical / High / Medium / Low) and target of every CSF and AI RMF outcome, and the reason
for it, by one method for both frameworks (explained on the wiki's Scoring page).

Why:       findings need an order of importance that traces back to what the client said. Every number in a priority
           comes from an intake answer, the AI usage sheet, or a fixed fact about the outcome (its category profile),
           so the same answers always give the same priorities, and each one can be explained line by line.
Called by: score.py (imported, never run)
Input:     data/common/scoring_rules.json (the numbers), data/csf/category_profiles.json and
           data/ai/category_profiles.json (how a gap in each category leads to harm), data/common/exposure_rules.json
           (answers that raise a protection or explain it), data/common/profile_sheets.json (answer_words,
           reason_texts: the words of the reason), the AI usage sheet (config.ai_usage_sheet: its columns, from data/common/questionnaire_layout.json and data/ai/ai_usage_rules.json)
Output:    returned to the caller; no files written

  load()                          every rule file above, read once
  answers_of(csf_intake, ai_intake)  the intake answers as one dict (the producer details flattened)
  missing_answers(answers, rules) the scoring questions the intake has no answer for (an older intake)
  Client(answers, usages, rules)  one client's worst case per impact, AI usage limits and conditions met;
                                  .outcome(subcategory) -> its priority, target and reason

The method, per outcome:
1. Worst case per impact (data, operations, people, assets), 1-4, from the intake answers (scoring_rules.json
   answer_levels; assets starts from operations). On AI RMF outcomes, when AI is in use and the AI usage sheet lists
   usages, each impact is limited to the highest level the usages give it (ai_usage_limits); one that any usage leaves
   blank is not limited.
2. The category profile: the impacts it protects, its directness, its reach; a subcategory exception overrides one fact.
3. The governance rule: CSF GV and AI RMF GOVERN outcomes count as "with another failure" when its condition holds.
4. The exposure rules: each entry whose condition holds raises the outcome (directness, reach, or for "AI holds your
   data as IP" the data worst case on its protections) or only adds its reason. Rules only raise and set values, so
   their order does not matter; a rule counts as raising the outcome when, applied alone, it gives a higher level.
5. severity = max(1, min(worst case - directness step, reach cap)) for each impact protected; the priority is the
   highest, and the target follows from it (target_by_priority).
6. The minimum target: when its condition holds (regulated, certified, essential services), an outcome of
   from_priority or above, on the frameworks it lists (CSF), aims for at least its level (scoring_rules.json
   minimum_target). It changes the target, never the priority.

The reason comes twice: detail, in the reviewer's words (the Notes column), and plain, the same in plain words for the
report (reason_texts plain), which also says when the reach cap set the priority.

A usage is {"name": ..., "area": its AI area id or None, "answers": {column header: the value as written}}.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_USAGE_RULES, CATEGORY_PROFILES, ai_usage_sheet, EXPOSURE_RULES, INTAKE_QUESTIONS, PROFILE_WORDING,  # noqa: E402
                    QUESTIONNAIRE_LAYOUT, SCORING_RULES)

IMPACTS = ("data", "operations", "people", "assets")   # the impacts worked out; assets last (it can start from
                                                        # another); the data checks hold the data files to them


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load() -> dict:
    """Every rule file the method reads, read once."""
    exposure = _read(EXPOSURE_RULES)
    return {"scoring": _read(SCORING_RULES), "wording": _read(PROFILE_WORDING), "sheet": ai_usage_sheet(AI_USAGE_RULES),
            "profiles": {k: _read(p) for k, p in CATEGORY_PROFILES.items()},
            "entries": {**exposure["ai_usages"], **exposure["other_conditions"]}}


CATEGORY_OF = {fw: re.compile(p) for fw, p in QUESTIONNAIRE_LAYOUT["row_kinds"]["category_of"].items()}


def framework_of(sid: str) -> str:
    """'csf' or 'ai_rmf': the framework whose category pattern (questionnaire_layout.json row_kinds category_of) the
    id matches; ai_rmf if neither."""
    return next((fw for fw, pattern in CATEGORY_OF.items() if pattern.match(sid)), "ai_rmf")


def category_of(sid: str) -> str:
    """'PR.AA-01' -> 'PR.AA'; 'GOVERN 1.6' -> 'GOVERN 1'; a joined row by its first id. '' if the id matches no
    framework's pattern."""
    m = CATEGORY_OF[framework_of(sid)].match(sid)
    return m.group(1) if m else ""


def answers_of(csf_intake: dict, ai_intake: dict) -> dict:
    """The intake answers as one dict: both intake files, with the producer details as answers of their own."""
    return {**csf_intake, **ai_intake, **(ai_intake.get("producer") or {})}


def _key(value) -> str:
    """An answer as the rule files name it: true / false for a yes-or-no answer."""
    return json.dumps(value) if isinstance(value, bool) else str(value)


def _given(answers: dict, question: str) -> list:
    value = answers.get(question)
    return value if isinstance(value, list) else [] if value is None else [value]


def missing_answers(answers: dict, rules: dict) -> list[str]:
    """The questions of answer_levels the intake has no answer for (an intake written before they were asked)."""
    return [q for q in rules["scoring"]["answer_levels"] if not _given(answers, q)]


_LABELS = {q["key"]: {_key(o["value"]): o["label"] for o in q["options"]} for q in INTAKE_QUESTIONS}


def _words(question: str, value: str, rules: dict) -> str:
    """An answer in a reason: its answer_words reason, else its intake label."""
    return (rules["wording"]["answer_words"].get(question, {}).get(value, {}).get("reason")
            or _LABELS.get(question, {}).get(value, value))


def worst_case(answers: dict, rules: dict) -> tuple[dict, dict, dict]:
    """(levels, facts, lines): per impact its level 1-4; the answers behind it [(question, value, "3" or "+1")]; and
    the words for its placeholder in a simple line (answer_words line of the answer that set it; on a tie the earlier
    question; an answer with no line leaves it to the next)."""
    s = rules["scoring"]
    picks = [(q, _key(v), by_value[_key(v)]) for q, by_value in s["answer_levels"].items()
             for v in _given(answers, q) if _key(v) in by_value]
    levels, facts, lines = {}, {}, {}
    order = [i for i in IMPACTS if i != "assets"] + ["assets"]   # assets starts from another impact's level
    for imp in order:
        mine = [(q, v, e[imp]) for q, v, e in picks if imp in e]
        setters = [(q, v, x) for q, v, x in mine if isinstance(x, int)]
        if setters:
            top = max(x for _, _, x in setters)
            level, fact = top, [next((q, v, str(x)) for q, v, x in setters if x == top)]
        elif imp == "assets":
            level, fact = levels[s["assets_starts_from"]], list(facts[s["assets_starts_from"]])
        else:
            level, fact = 1, []
        candidates = [(x, q, v) for q, v, x in setters]
        for q, v, x in mine:
            if isinstance(x, str) and x.startswith("at least"):
                n = int(x.split()[-1])
                candidates.append((n, q, v))
                if n > level:
                    level, fact = n, [(q, v, str(n))]
        for q, v, x in mine:
            if isinstance(x, str) and x.startswith("+"):
                level += int(x[1:])
                fact.append((q, v, x))
        levels[imp], facts[imp] = max(1, min(4, level)), fact
        words = rules["wording"]["answer_words"]
        ranked = sorted(candidates, key=lambda c: -c[0])   # stable: the earlier question first on a tie
        lines[imp] = next((words[q][v]["line"] for _, q, v in ranked if words.get(q, {}).get(v, {}).get("line")), "")
    if "assets" not in lines or not lines["assets"]:
        lines["assets"] = lines.get(s["assets_starts_from"], "")
    return levels, facts, lines


def usage_limits(usages: list[dict], rules: dict) -> dict:
    """{impact: (level, [(usage name, column, value, area)] the usages that give that level)}: per impact the highest
    level any usage gives it (ai_usage_limits). An impact any usage leaves blank (or answers with a value not on the
    list) has no limit, whatever the other usages say: that usage could reach the intake's worst case. An impact that
    is never below another has none either when that other is blank."""
    spec, sheet = rules["scoring"]["ai_usage_limits"]["columns"], rules["sheet"]["criticality"]
    out, unlimited = {}, set()
    for u in usages:
        mine = {}
        for column, c in spec.items():
            value = u["answers"].get(column)
            if value in sheet[column]:
                mine[c["impact"]] = (c["levels"][sheet[column].index(value)], column, value)
        for column, c in spec.items():
            below = c.get("never_below")
            if below and c["impact"] in mine and spec[below]["impact"] in mine:
                floor = mine[spec[below]["impact"]][0]
                if floor > mine[c["impact"]][0]:
                    mine[c["impact"]] = (floor, *mine[c["impact"]][1:])
        unlimited |= {c["impact"] for column, c in spec.items()
                      if not {c["impact"], spec[c.get("never_below", column)]["impact"]} <= set(mine)}
        for imp, (level, column, value) in mine.items():
            have = out.get(imp)
            if not have or level > have[0]:
                out[imp] = (level, [(u["name"], column, value, u.get("area"))])
            elif level == have[0]:
                have[1].append((u["name"], column, value, u.get("area")))
    return {imp: limit for imp, limit in out.items() if imp not in unlimited}


def clause_holds(clause: dict, answers: dict, usages: list[dict], rules: dict) -> list:
    """The answers that make one clause of an exposure entry hold ([(question, value)], or [("usage", name)]); empty
    when it does not hold."""
    if "all" in clause:
        parts = [clause_holds(c, answers, usages, rules) for c in clause["all"]]
        return [x for p in parts for x in p] if all(parts) else []
    if "intake" in clause:
        q = clause["intake"]
        wanted = clause["includes"] if "includes" in clause else [clause["is"]]
        given = {_key(v) for v in _given(answers, q)}
        return [(q, _key(v)) for v in wanted if _key(v) in given]
    if "usage_area" in clause:
        return [("usage", u["name"]) for u in usages if u.get("area") == clause["usage_area"]]
    if "usage" in clause:
        return [("usage", u["name"]) for u in usages if u["answers"].get(clause["usage"]) in clause["in"]]
    if "usage_rows" in clause:
        return [("usage_rows", "none")] if not usages else []
    raise ValueError(f"unknown clause {clause}")


def entry_holds(entry: dict, answers: dict, usages: list[dict], rules: dict) -> list:
    """The answers that make an exposure entry hold (any of its clauses); empty when it does not."""
    return [x for c in entry["when"]["any"] for x in clause_holds(c, answers, usages, rules)]


def _severity(prof: dict, worst: dict, rules: dict) -> int:
    s = rules["scoring"]
    step, cap = s["directness_steps"][prof["directness"]], s["reach_caps"][prof["reach"]]
    return max(max(1, min(worst[i] - step, cap)) for i in prof["impacts"])


def _apply(prof: dict, worst: dict, change: dict, rules: dict) -> tuple[dict, dict]:
    """The profile and worst case after one exposure change: values are set only where they raise the outcome (a
    smaller directness step, a higher reach cap: scoring_rules.json directness_steps, reach_caps)."""
    steps, caps = rules["scoring"]["directness_steps"], rules["scoring"]["reach_caps"]
    prof, worst = dict(prof), dict(worst)
    d = change.get("directness")
    if d and steps[d] < steps[prof["directness"]]:
        prof["directness"] = d
        if "harm" in change:
            prof["harm"] = change["harm"]
    r = change.get("reach")
    if r and caps[r] > caps[prof["reach"]]:
        prof["reach"] = r
    for imp, level in change.get("worst_case", {}).items():
        worst[imp] = max(worst[imp], level)
    return prof, worst


class Client:
    """One client's inputs to priority: worst case per impact, the AI usage limits, the exposure entries that hold."""

    def __init__(self, answers: dict, usages: list[dict], rules: dict):
        self.answers, self.usages, self.rules = answers, usages, rules
        s = rules["scoring"]
        self.worst, self.facts, self.lines = worst_case(answers, rules)
        self.ai_on = answers.get("ai_in_use") == s["ai_usage_limits"]["when_ai_in_use"]
        self.limits = usage_limits(usages, rules) if self.ai_on else {}
        self.ai_worst = {i: min(v, self.limits[i][0]) if i in self.limits else v for i, v in self.worst.items()}
        self.held = {k: entry_holds(e, answers, usages, rules) for k, e in rules["entries"].items()}
        self.effects = {}   # subcategory -> [(entry id, effect)] of the entries that hold
        for k, e in rules["entries"].items():
            if self.held[k]:
                for effect in e["effects"]:
                    for sid in effect["protections"]:
                        self.effects.setdefault(sid, []).append((k, effect))

    def profile(self, sid: str) -> tuple[dict, dict | None]:
        """(the outcome's profile, its exception or None)."""
        p = self.rules["profiles"][framework_of(sid)]
        base, exc = p["categories"][category_of(sid)], p["exceptions"].get(sid)
        prof = {k: base.get(k) for k in ("impacts", "directness", "harm", "reach")}
        if exc:
            prof.update({k: exc[k] for k in ("impacts", "directness", "harm", "reach") if k in exc})
            prof["impacts"] = [*prof["impacts"], *(i for i in exc.get("add_impacts", []) if i not in prof["impacts"])]
        return prof, exc

    def outcome(self, sid: str) -> dict:
        """The outcome's priority and why: {level, priority, target, line (the simple line), detail (the reason's
        lines, for the reviewer), plain (the same in plain words, for the report), usages (the AI usages behind it), entries ([(entry id, raised)]), sources (where its directness,
        reach and worst case come from: profile, exception, governance or an exposure entry; answers)}."""
        s, texts = self.rules["scoring"], self.rules["wording"]["reason_texts"]
        framework = framework_of(sid)
        prof, exc = self.profile(sid)
        worst = dict(self.ai_worst if framework == "ai_rmf" else self.worst)
        src = {"directness": "exception" if exc and "directness" in exc else "profile",
               "reach": "exception" if exc and "reach" in exc else "profile",
               "worst_case": {i: "answers" for i in prof["impacts"]}}
        plain_texts = texts["plain"]
        detail_extra = []   # (reviewer's line, plain line)
        if exc:
            line = texts["exception"].format(category=category_of(sid), reason=exc["reason"])
            detail_extra.append((line, line))
        g = s["governance"]
        if (sid.startswith(g["functions"][framework] + (" " if framework == "ai_rmf" else "."))
                and self.held[g["condition"]]
                and s["directness_steps"][g["directness"]] < s["directness_steps"][prof["directness"]]):
            prof["directness"], src["directness"] = g["directness"], "governance"
            named = self._named(g["condition"])
            detail_extra.append((texts["governance"].format(answers=named), plain_texts["governance"].format(answers=named)))
        base_level = _severity(prof, worst, self.rules)
        final_prof, final_worst, entries, exposure_lines = prof, worst, [], []
        for k, effect in self.effects.get(sid, []):
            change = effect.get("change", {})
            alone_prof, alone_worst = _apply(prof, worst, change, self.rules)
            raised = _severity(alone_prof, alone_worst, self.rules) > base_level
            before = (dict(final_prof), dict(final_worst))
            final_prof, final_worst = _apply(final_prof, final_worst, change, self.rules)
            if final_prof["directness"] != before[0]["directness"]:
                src["directness"] = k
            if final_prof["reach"] != before[0]["reach"]:
                src["reach"] = k
            for imp in change.get("worst_case", {}):
                if final_worst[imp] != before[1][imp] and imp in src["worst_case"]:
                    src["worst_case"][imp] = k
            entries.append((k, raised))
            exposure_lines.append((k, effect["reason"], raised))
        level = _severity(final_prof, final_worst, self.rules)
        priority = s["priority_levels"][level - 1]
        top = max(final_worst[i] for i in final_prof["impacts"])
        target = s["target_by_priority"][priority]
        floor = s["minimum_target"]
        floor_line = ""
        if (framework in floor["frameworks"] and self.held[floor["condition"]]
                and level > s["priority_levels"].index(floor["from_priority"])
                and target < floor["target"]):
            target = floor["target"]
            floor_line = texts["minimum_target"].format(target=target, answers=self._named(floor["condition"]))
        both = [(x, x) for x in (self._worst_line(final_prof, final_worst, level, src),) if x]
        limit_lines, usages = self._limit_lines(final_prof, final_worst, level) if framework == "ai_rmf" else ([], [])
        both += [(x, x) for x in limit_lines]
        how = final_prof["harm"] if final_prof["directness"] == "by_itself" else final_prof["directness"]
        reach = final_prof["reach"]
        both.append((texts["protection"].format(directness=texts["directness"][how], reach=texts["reach"][reach]),
                     plain_texts["protection"].format(directness=plain_texts["directness"][how],
                                                      reach=plain_texts["reach"][reach])))
        if self._capped(final_prof, final_worst, level) and reach in plain_texts["capped"]:
            both.append(("", plain_texts["capped"][reach]))
        both += detail_extra
        effects = texts["exposure_effect"]
        for k, reason, raised in exposure_lines:
            effect = (effects["raised"].format(priority=priority) if raised
                      else effects["at_top"] if level >= top else effects["no_change"])
            x = texts["exposure"].format(name=self.rules["entries"][k]["name"], reason=reason, effect=effect)
            both.append((x, x))
        if floor_line:
            both.append((floor_line, floor_line))
        line = self.rules["profiles"][framework]["categories"][category_of(sid)]["line"].format(**{
            i: self.lines[i] for i in IMPACTS})
        return {"level": level, "priority": priority, "target": target, "line": line,
                "detail": [a for a, _ in both if a], "plain": [b for _, b in both if b], "usages": usages,
                "entries": entries, "sources": src}

    def _named(self, condition: str) -> str:
        """The answers that met a condition, by their words, for a reason line."""
        return ", ".join(dict.fromkeys(_words(q, v, self.rules) for q, v in self.held[condition]))

    def _capped(self, prof: dict, worst: dict, level: int) -> bool:
        """True when the reach cap, not the worst case, set the level: some impact would go higher without it."""
        s = self.rules["scoring"]
        step, cap = s["directness_steps"][prof["directness"]], s["reach_caps"][prof["reach"]]
        return level == cap and any(worst[i] - step > cap for i in prof["impacts"])

    def _top(self, prof: dict, worst: dict, level: int) -> list[str]:
        """The impacts the outcome protects that give it its level."""
        s = self.rules["scoring"]
        step, cap = s["directness_steps"][prof["directness"]], s["reach_caps"][prof["reach"]]
        return [i for i in prof["impacts"] if max(1, min(worst[i] - step, cap)) == level]

    def _worst_line(self, prof: dict, worst: dict, level: int, src: dict) -> str:
        """Worst case: the answers behind the impacts that give the outcome its level; "" when an exposure entry set
        them all (its own line explains it)."""
        texts = self.rules["wording"]["reason_texts"]
        facts = [texts["fact"].format(reason=_words(q, v, self.rules), level=n)
                 for imp in self._top(prof, worst, level) if src["worst_case"].get(imp) == "answers"
                 for q, v, n in self.facts[imp]]
        return texts["worst_case"].format(facts=", ".join(dict.fromkeys(facts))) if facts else ""

    def _limit_lines(self, prof: dict, worst: dict, level: int) -> tuple[list[str], list[dict]]:
        """For an AI RMF outcome: a line per impact that gives it its level and is limited by the AI usages, naming
        them, and those usages ({name, reason, area}) for the report."""
        texts = self.rules["wording"]["reason_texts"]
        lines, usages = [], {}
        for imp in self._top(prof, worst, level):
            if imp in self.limits and self.limits[imp][0] <= self.worst[imp]:
                limit, who = self.limits[imp]
                names = ", ".join(dict.fromkeys(n for n, _, _, _ in who))
                lines.append(texts["ai_limit"].format(impact=imp, level=limit, usages=names))
                for name, column, value, area in who:
                    usages.setdefault((name, column), {"name": name, "reason": f"{column}: {value}", "area": area})
        return lines, list(usages.values())
