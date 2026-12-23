"""
The AI RMF questions harness's hooks: the questions of the two AI RMF banks (foundation and areas), drafted and checked
by agents through the one harness process (harness.py; data/harnesses/ai_rmf_questions.json).

Why:       whether a question asks the right practice, once, of the right reader is judgement, so an agent drafts it and
           a second checks it, both by one rules file (prompts/ai_rmf_questions_rules.md); what a script can decide (real
           rows, roles, limits, a sentence that asks who does it, words about building AI a user reads) is here and in
           ai_questions.validate_questions, also used by tests/check_data.py.
Called by: harness.py (imported, never run); record_bank.py ai-check (text_problems); tests/check_data.py
Input:     the two AI RMF banks, the accepted mapping, the AI areas and question rules (through ai_questions.py)
Output:    data/ai/banks/question_bank_ai_rmf_<foundation|areas>.json (store)

One item is one AI RMF subcategory, in the one bank it belongs to, with all its questions: {"questions": [{question_text,
roles, producer_flags, playbook_refs, rows (areas bank) or needs_areas (foundation bank, optional)}]}.

Whether a practice is asked in another subcategory too needs the other questions, and all of them are too many to hand
over: asked_elsewhere picks the ones nearest in words and area. Those are stored questions, so an eval case
never goes to the evaluator beside a case whose changed question it quotes (eval_apart): it would show what was changed there.
"""

import copy
import json
import math
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ai_questions as Q  # noqa: E402
from ai_bank_common import load_inputs, load_json  # noqa: E402
from ai_mapping import mapping_status  # noqa: E402
from config import (AI_AREA_LABELS, AI_AREAS, AI_QUESTION_BANKS, AI_QUESTION_RULES, AI_QUESTIONNAIRE_ROWS,  # noqa: E402
                    AI_USAGE_RULES, HARNESS_COMMON, HARNESSES, QUESTIONNAIRE_LAYOUT,
                    ai_bank_path)

NAME = "ai_rmf_questions"
CONFIG = json.loads((HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
LABELS = CONFIG["show_labels"]
NEAR = CONFIG["asked_elsewhere"]


def word_rules(cfg: dict, kind: str) -> list[dict]:
    """The wording a question harness refuses (refused_words) or points out (hints): every question harness's
    (common.json question_words), then its own."""
    return [{**r, "rx": re.compile(r["pattern"], re.I)} for r in load_json(HARNESS_COMMON)["question_words"][kind] + cfg[kind]]


def word_lines(value: dict, rules: list[dict], start: str = "") -> list[str]:
    """A line per question and word rule it meets (`readers`: only where one of those roles reads the question)."""
    return [f"{start}question {n}: {r['why']}: '{m.group(0).strip()}'"
            for n, q in enumerate(value["questions"], 1) for r in rules
            if ("readers" not in r or set(r["readers"]) & set(q["roles"])) and (m := r["rx"].search(q["question_text"]))]


REFUSED, SUSPECT = word_rules(CONFIG, "refused_words"), word_rules(CONFIG, "hints")


# ── the items ───────────────────────────────────────────────────────────────

def _bank(bank: str) -> dict:
    path = ai_bank_path(bank, Q.AI_BANKS)
    return load_json(path) if path.is_file() else {"bank": bank, "subcategories": {}}


def _where() -> dict[str, str]:
    """{subcategory: its bank}, in the AI RMF's order; one with neither a mapping row nor a foundation place is in none."""
    inp = load_inputs()
    ctx = Q.question_context(inp)
    return {s: "foundation" if s in ctx["foundation"] else "areas" for s in inp["subs"]
            if s in ctx["foundation"] or s in ctx["rows"]}


def all_ids() -> list[str]:
    return list(_where())


def missing_ids() -> list[str]:
    """Subcategories with no questions, and area ones whose mapping rows changed since their questions were written."""
    ctx, docs = Q.question_context(load_inputs()), {b: _bank(b)["subcategories"] for b in AI_QUESTION_BANKS}
    return [s for s, b in _where().items() if s not in docs[b] or
            (b == "areas" and docs[b][s].get("rows_sha") != Q.rows_record(ctx, s)["rows_sha"])]


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it)."""
    for bank in AI_QUESTION_BANKS:
        if entry := _bank(bank)["subcategories"].get(item):
            return {"questions": entry["questions"]}, entry.get("decided_by", "agent")
    return None, None


# ── what is asked elsewhere ─────────────────────────────────────────────────

def _words(text: str, start: int) -> set[str]:
    """The starts of a text's words, so "log" and "logged", "approve" and "approval" meet."""
    return {w[:start] for w in re.findall(r"[a-z]{3,}", text.lower())}


def _areas(q: dict) -> set[str]:
    return {r.split("|")[0] for r in q.get("rows", [])}


def asked_elsewhere(item: str, own: list[dict], draft: dict, stored: dict, near: dict = NEAR) -> list[dict]:
    """The questions of other subcategories nearest to each of an item's own (`own`: {question_text, rows}), by the rarer
    words they share, a little nearer when they are on the same AI area: as in this draft, else as stored ({subcategory:
    value}). near: how many, and how they are compared (a harness's asked_elsewhere). Whether one asks the same is the reader's judgement."""
    others = [(s, q) for s, v in {**stored, **draft}.items() if s != item for q in v["questions"]]
    words = [_words(q["question_text"], near["word_start"]) for _, q in others]
    seen = Counter(w for ws in words for w in ws)
    weight = {w: math.log(len(others) / n) ** 2 for w, n in seen.items()}
    total = lambda ws: sum(weight.get(w, 0) for w in ws)  # noqa: E731
    size = [total(ws) or 1 for ws in words]
    best: dict[int, float] = {}
    for mine in own:
        ws = _words(mine["question_text"], near["word_start"])
        length = total(ws) or 1
        closest = sorted(((total(ws & words[k]) / math.sqrt(length * size[k])
                        + (near["same_area"] if _areas(mine) & _areas(q) else 0), k)
                       for k, (_, q) in enumerate(others)), reverse=True)
        for score, k in closest[:near["per_question"]]:
            best[k] = max(score, best.get(k, 0))
    return [{"subcategory": others[k][0], "question": others[k][1]["question_text"]}
            for k in sorted(best, key=best.get, reverse=True)[:near["max"]]]


def _stored() -> dict:
    """{subcategory: value} of both banks, without the questions whose mapping rows are all gone: nobody will be asked
    them once their subcategory is redrafted, so nothing repeats them."""
    rows = Q.question_context(load_inputs())["rows"]
    live = lambda s, q: "rows" not in q or bool(set(q["rows"]) & set(rows.get(s, {})))  # noqa: E731
    return {s: {"questions": [q for q in e["questions"] if live(s, q)]}
            for b in AI_QUESTION_BANKS for s, e in _bank(b)["subcategories"].items()}


# ── the drafter's input ─────────────────────────────────────────────────────

def prepare(ids: list[str]) -> dict:
    """Both agents' input: the definitions and limits, the AI areas, and per subcategory NIST's outcome and suggested
    actions and, in the areas bank, every mapping row on it. Only the drafter gets the stored questions."""
    ok, status = mapping_status()
    if not ok:
        sys.exit(f"[harness] ERROR: the mapping is not accepted as it is now: {status}")
    inp, where, rules = load_inputs(), _where(), load_json(AI_QUESTION_RULES)
    ctx, d, stored = Q.question_context(inp), rules["definitions"], _stored()
    labels, areas = load_json(AI_AREA_LABELS)["labels"], load_json(AI_AREAS)["ai_areas"]
    items = {}
    for i in ids:
        sub, (value, by) = inp["subs"][i], current(i)
        rows = [{"row_id": r, "area": v["area"], "roles": v["roles"], "why": v["sig"][0],
                 **({"also_covers": v["also_covers"]} if v["also_covers"] else {})}
                for r, v in ctx["rows"].get(i, {}).items()] if where[i] == "areas" else []
        about = [{"question_text": r["why"], "rows": [r["row_id"]]} for r in rows] or [{"question_text": sub["outcome"]}]
        items[i] = {"bank": where[i], "outcome": sub["outcome"], "suggested_actions": sub["suggested_actions"],
                    **({"rows": rows} if rows else {}),
                    **({"inventory_sheet": QUESTIONNAIRE_LAYOUT["sheets"]["ai_usage"]}
                       if i == load_json(AI_USAGE_RULES)["subcategory"] else {}),
                    "stored": value, "stored_by": by,
                    "asked_elsewhere": asked_elsewhere(
                        i, about + (value or {"questions": []})["questions"], {}, stored)}
    return {"context": {
        "roles": d["roles"]["kinds"], "producer_flags": d["producer_flags"],
        "criticality_frame": d["criticality_frame"]["text"],
        "criticality_frame_optional": d["criticality_frame"]["optional_areas"],
        "limits": {"questions_per_row_and_role": rules["limits"]["area_questions_per_row"],
                   "foundation": rules["limits"]["foundation_questions"]},
        "areas": {a["id"]: {"name": a["name"], "client_label": labels[a["id"]], "scope": a["scope"]} for a in areas}},
        "items": items}


# ── the script's checks ─────────────────────────────────────────────────────

def text_problems(item: str, value: dict) -> list[str]:
    """What the words of a question alone show to be wrong (CONFIG["refused_words"]; `readers`: only where one of them
    reads the question). The one copy: record_bank.py ai-check and tests/check_data.py use it on what is stored."""
    return word_lines(value, REFUSED, f"{item} ")


def hints(value: dict) -> list[str]:
    """What the script suspects but cannot decide, for the evaluator to judge (never a fail by itself): wording, and a
    mapping row with more than one question."""
    on_row: dict[tuple, list] = {}
    for n, q in enumerate(value["questions"], 1):
        for key in ((r, role) for r in q.get("rows", []) for role in q["roles"]):
            on_row.setdefault(key, []).append(n)
    twice = {(row, tuple(ns)): role for (row, role), ns in on_row.items() if len(ns) > 1}
    return [CONFIG["second_question"].format(row=row, n=len(ns), role=role, questions=", ".join(map(str, ns)))
            for (row, ns), role in twice.items()] + word_lines(value, SUSPECT)


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({item: value}) checked as it would be stored: the banks' own checks, then the words, then the same
    question word for word in another subcategory."""
    inp, where = load_inputs(), _where()
    ctx = Q.question_context(inp)
    problems, good = [], {}
    for i, v in draft.items():
        if not isinstance(v, dict) or set(v) != {"questions"} or not isinstance(v["questions"], list):
            problems.append(f"{i}: the value holds questions (a list) and nothing else")
            continue
        found = Q.validate_questions({i: {"status": "pass", **v}}, where[i], inp, ctx)
        if not found:
            good[i] = v
        problems += found
    texts = {i: {q["question_text"].strip().lower() for q in v["questions"]} for i, v in {**_stored(), **good}.items()}
    for i, v in good.items():
        problems += text_problems(i, v)
        problems += [f"{i}: the same question word for word in {o}" for o in texts if o != i and texts[i] & texts[o]]
    return problems


# ── what the evaluator and the person see ───────────────────────────────────

def views(batch: dict, draft: dict) -> dict:
    """Beside each draft: the nearest questions of other subcategories, to judge whether a practice is asked twice."""
    stored = _stored()
    return {i: {"asked_elsewhere": asked_elsewhere(i, v["questions"], draft, stored)}
            for i, v in draft.items()}


def eval_apart(seen: dict, item: str, value: dict) -> bool:
    """Whether what one case shows (`seen`) gives another away: it quotes a question of that item which the other case's
    draft changed or dropped. Such cases never go to the same evaluator."""
    drafted = {q["question_text"] for q in value["questions"]}
    return any(q["subcategory"] == item and q["question"] not in drafted for q in seen["asked_elsewhere"])


def _row_bullets(item: str) -> dict[int, list[str]]:
    """{question number: the questionnaire row's bullets built from it}."""
    row = load_json(AI_QUESTIONNAIRE_ROWS)["ai_rmf"].get(item, {})
    out: dict[int, list[str]] = {}
    for b in row.get("bullets", []):
        for n in b["from"]:
            out.setdefault(n, []).append(b["text"])
    return out


def flags(item: str, value: dict) -> list[str]:
    """For the review sheet only: how many questions are new or gone, and that the questionnaire row, whose bullets name
    questions by number, has to follow."""
    old = [q["question_text"] for q in (current(item)[0] or {"questions": []})["questions"]]
    new = [q["question_text"] for q in value["questions"]]
    said = [LABELS["count"].format(old=len(old), new=len(new), same=len(set(old) & set(new)))] if old != new else []
    if any(n > len(new) or old[n - 1] != new[n - 1] for n in _row_bullets(item) if n <= len(old)) or \
            (new[len(old):] and old):
        said.append(LABELS["rows"].format(item=item))
    return said


def show(value: dict | None) -> str:
    """An item as readable text for the review sheet."""
    lines = []
    for n, q in enumerate((value or {"questions": []})["questions"], 1):
        who = ", ".join([LABELS["roles"][r] for r in q["roles"]] + [LABELS["flags"][f] for f in q["producer_flags"]])
        areas = ", ".join(r.split("|")[0] for r in q.get("rows", [])) or ", ".join(q.get("needs_areas", []))
        lines.append(f"{n}. [{who}{'; ' + areas if areas else ''}] {q['question_text']}")
    return "\n".join(lines)


# ── store ───────────────────────────────────────────────────────────────────

def store(entries: dict) -> Path:
    """Write items into their banks: {item: {"value": ..., "decided_by": agent|human}}. An area entry records the mapping
    rows it was written for. `recorded_on` marks what came through the harness (tests/check_data.py checks its words)."""
    inp, where = load_inputs(), _where()
    ctx, path = Q.question_context(inp), None
    for bank in dict.fromkeys(where[i] for i in entries):
        doc = _bank(bank)
        for i, e in entries.items():
            if where[i] == bank:
                doc["subcategories"][i] = {
                    "status": "pass", "decided_by": e["decided_by"], "recorded_on": date.today().isoformat(),
                    **(Q.rows_record(ctx, i) if bank == "areas" else {}),
                    "questions": [Q.without_empty_needs(q) for q in e["value"]["questions"]]}
        path = Q.save_bank(bank, doc, inp)
    return path


# ── the eval set ────────────────────────────────────────────────────────────

def covers(item: str, value: dict) -> list[str]:
    """The kinds of item one is, for an eval set that holds each kind."""
    qs, where = value["questions"], _where()[item]
    kinds = {f"{item.split(' ')[0]} in the {where} bank"}
    for q in qs:
        kinds.add({1: f"{q['roles'][0]} only"}.get(len(q["roles"]), "no AI and others" if "none" in q["roles"]
                                                   else "users and builders"))
        kinds |= {f"producer detail {f}" for f in q["producer_flags"]}
        kinds |= {f"area {r.split('|')[0]}" for r in q.get("rows", [])}
        kinds |= ({"shared question"} if len(q.get("rows", [])) > 1 else set())
        kinds |= ({"needs areas"} if q.get("needs_areas") else set())
    if item == load_json(AI_USAGE_RULES)["subcategory"]:
        kinds.add("the AI inventory")
    return sorted(kinds)


def _planted(value: dict, p: dict) -> dict | None:
    """A copy of an item with one mistake put in: fields of a question changed (`set`: {number: {field: value}}),
    questions dropped (`drop`: numbers) or added (`add`). `was`: {number: how the question starts}; None when the item
    has changed and the mistake no longer fits it."""
    qs = copy.deepcopy(value["questions"])
    at = lambda n: qs[int(n) - 1]["question_text"] if int(n) <= len(qs) else ""  # noqa: E731
    if any(not at(n).startswith(start) for n, start in p["was"].items()):
        return None
    for n, change in p.get("set", {}).items():
        qs[int(n) - 1].update(copy.deepcopy(change))
    return {"questions": [q for n, q in enumerate(qs, 1) if n not in p.get("drop", [])] + copy.deepcopy(p.get("add", []))}


def eval_cases() -> list[dict]:
    """The cases a script makes from the items a person decided and the script finds nothing wrong with."""
    from harness import made_cases
    gold = {i: v for i in all_ids() for v, by in [current(i)] if by == "human"}
    return made_cases(CONFIG, {i: v for i, v in gold.items() if not validate({}, {i: v})}, covers, _planted,
                      lambda i, v: validate({}, {i: v}))
