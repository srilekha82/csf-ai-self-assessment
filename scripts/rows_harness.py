"""
The questionnaire rows harness's hooks: how the AI RMF sheet shows the bank questions (data/ai/questionnaire_rows.json,
ai_rmf), drafted and checked by agents through the one harness process (harness.py; data/harnesses/questionnaire_rows.json).

Why:       a row turns a subcategory's bank questions into what a client reads: a core question per role, a Show line,
           bullets, themes, and the bank questions left out with why. That is judgement, so an agent drafts it and a
           second checks it, both by the same rules files (prompts/question_writing_rules.md, shared; prompts/questionnaire_rows_rules.md); the checks a script can do
           (every bank question accounted for once, the shape, words about building AI where a user reads them, a
           bullet over the word limit, ids or role tags in client text, the same bullet twice, a line cut short) are
           here, once, also used by tests/check_data.py, so the evaluator judges only meaning.
Called by: harness.py (imported, never run); tests/check_data.py, tests/check_picks.py
Input:     data/ai/questionnaire_rows.json, the two AI RMF banks, data/ai/ai_rmf_core.json, the AI areas and labels,
           data/ai/scope_rules.json, data/ai/question_rules.json
Output:    data/ai/questionnaire_rows.json (store)

One item is one row as the client sees it: a subcategory (its id), with the subcategories joined into it. An item's
value is {subcategory: its entry in questionnaire_rows.json} for the row and those joined into it. A stored entry
carries decided_by: agent (stored because it passed the evaluator) or human (a person decided it); a data check
fails an entry without it. Only rows a person decided are the eval set's gold (accepted cases and planted bases). A row
also carries written_from, the fingerprint of the bank questions it was written from (basis): once one of them is
reworded, a data check fails and `--missing` lists the row. The External AI rows, which a person writes, carry one too.

The hooks harness.py calls: all_ids, missing_ids, prepare, validate, views, show, current, store, eval_cases, hints.
"""

import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import audit  # noqa: E402
from config import (AI_AREA_LABELS, AI_AREAS, AI_BANK_EXTERNAL, AI_BANKS, AI_CORE, AI_QUESTION_BANKS, AI_QUESTION_RULES,  # noqa: E402
                    AI_QUESTIONNAIRE_ROWS, AI_SCOPE_RULES, HARNESSES, ai_bank_path)
from ai_bank_common import core_subcategories  # noqa: E402

NAME = "questionnaire_rows"
CONFIG = json.loads((HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
BUILD_WORDS = re.compile(CONFIG["build_words"], re.I)   # words about building AI a user or a no-AI client must not read
PER_ROLE = {"consumer", "producer", "both"}
PERSONAS = CONFIG["personas"]   # the kinds of client the evaluator sees each row as (views)
LABELS = CONFIG["show_labels"]   # how the review sheet shows a row (show)
PLANT = CONFIG["planted"]   # the mistakes put into accepted rows for the eval set
TEXT = CONFIG["client_text"]   # what a script checks in the text a client reads
IDS_OR_TAGS = re.compile(TEXT["ids_or_tags"])   # an AI RMF or CSF id, or a role tag ("[you use AI]")
CUT_SHORT = re.compile(TEXT["cut_short"], re.I)   # a line ending on "and", "the", a comma ...
HINTS = {k: re.compile(v, re.I) for k, v in CONFIG["hints"].items()}   # flagged for the evaluator, never failed

SCALAR = r'(?:"[^"\n]*"|-?\d+(?:\.\d+)?|true|false|null)'
SHORT_LIST = re.compile(rf'\[\s*\n\s*((?:{SCALAR}\s*,\s*\n\s*)*{SCALAR})\s*\n\s*\]')


def dumps(obj) -> str:
    """JSON as questionnaire_rows.json is laid out: indent 1, a list of plain values on one line."""
    text = json.dumps(obj, indent=1, ensure_ascii=False)
    return SHORT_LIST.sub(lambda m: "[" + re.sub(r",\s*\n\s*", ", ", m.group(1)) + "]", text) + "\n"


def _load(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def layout() -> dict:
    return _load(AI_QUESTIONNAIRE_ROWS)["ai_rmf"]


def banks() -> dict:
    return {b: _load(ai_bank_path(b, AI_BANKS))["subcategories"] for b in AI_QUESTION_BANKS}


def core() -> dict:
    return {s["subcategory_id"]: s for s in core_subcategories(_load(AI_CORE))}


def _bank_of(sid: str, bk: dict) -> str | None:
    return next((b for b in AI_QUESTION_BANKS if sid in bk[b]), None)


def joined(target: str, lay: dict) -> list[str]:
    return [s for s, v in lay.items() if v.get("joined_into") == target]


# ── the items ───────────────────────────────────────────────────────────────

def all_ids() -> list[str]:
    """Every row: each bank subcategory not joined into another, in the core's order."""
    lay, bk = layout(), banks()
    order = list(core())
    sids = {s for b in bk.values() for s in b}
    return sorted((s for s in sids if "joined_into" not in lay.get(s, {})), key=order.index)


def missing_ids() -> list[str]:
    """The bank subcategories with no row yet, and the rows whose bank questions changed since they were written."""
    lay, changed = layout(), changed_rows()
    return [s for s in all_ids() if s not in lay or s in changed]


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it) of one row; (None, None) when it has none."""
    lay = layout()
    if item not in lay:
        return None, None
    value = {s: _written(lay[s]) for s in [item] + joined(item, lay)}
    return value, lay[item]["decided_by"]


def _written(spec: dict) -> dict:
    """An entry without what the script records beside it: not part of the value, so no agent sees it."""
    return {k: v for k, v in spec.items() if k not in ("decided_by", "written_from")}


def _bank_questions(sid: str, bank: str, rec: dict) -> list[dict]:
    out = []
    for n, q in enumerate(rec["questions"], 1):
        entry = {"n": n, "text": q["question_text"], "roles": q["roles"], "producer_flags": q["producer_flags"]}
        if q.get("needs_areas"):
            entry["needs_areas"] = q["needs_areas"]
        if bank == "areas":
            entry["areas"] = sorted({rec["rows"][r]["area"] for r in q.get("rows", [])})
        out.append(entry)
    return out


def prepare(ids: list[str]) -> dict:
    """The drafter's input: per row, its subcategories' outcomes and numbered bank questions, and the stored row."""
    lay, bk, cr = layout(), banks(), core()
    labels = _load(AI_AREA_LABELS)["short_labels"]
    areas = {a["id"]: {"name": labels.get(a["id"], a["id"]), "applies_to": a["applies_to"]}
             for a in _load(AI_AREAS)["ai_areas"]}
    qdefs = _load(AI_QUESTION_RULES)["definitions"]
    items = {}
    for item in ids:
        subs = [item] + joined(item, lay)
        items[item] = {
            "row": item,
            "subcategories": {s: {"function": cr[s]["function"], "outcome": cr[s]["outcome"], "bank": _bank_of(s, bk),
                                  "bank_questions": _bank_questions(s, _bank_of(s, bk), bk[_bank_of(s, bk)][s])}
                              for s in subs if _bank_of(s, bk)},
            "stored": current(item)[0],
        }
    return {"context": {"roles": qdefs["roles"]["kinds"], "producer_flags": qdefs["producer_flags"], "ai_areas": areas},
            "items": items, "written_from": {i: basis(i, e["subcategories"]) for i, e in items.items()}}


# ── the script's checks ─────────────────────────────────────────────────────

def row_problems(sid: str, spec: dict, lay: dict, bk: dict, roles: set) -> list[str]:
    """The checks a script can make on one stored entry of questionnaire_rows.json (ai_rmf): every bank question a
    bullet's source or left out, once; roles and areas where needed; the core question and Show line per role; themes
    holding every bullet of the row once. The one copy: tests/check_data.py uses it too."""
    problems = []
    bank = spec.get("bank")
    if bank not in bk or sid not in bk[bank]:
        return [f"{sid}: not a subcategory of the {bank} bank"]
    qs = bk[bank][sid]["questions"]
    bullets = spec.get("bullets")
    if not isinstance(bullets, list) or not all(isinstance(b, dict) and isinstance(b.get("text"), str) and b["text"]
                                                and isinstance(b.get("from"), list) for b in bullets):
        return [f"{sid}: bullets must be a list of {{text, from}}"]
    used = [n for b in bullets for n in b["from"]]
    dropped = [int(n) for n in spec.get("not_bullets", {}) if str(n).isdigit()]
    if sorted(set(used) | set(dropped)) != list(range(1, len(qs) + 1)) or set(used) & set(dropped):
        problems.append(f"{sid}: bank questions {list(range(1, len(qs) + 1))}, bullets {sorted(set(used))}, "
                        f"not_bullets {dropped}")
    for n, why in spec.get("not_bullets", {}).items():
        if not (isinstance(why, dict) and why.get("kind") in ("merge", "drop") and why.get("note")):
            problems.append(f"{sid}: not_bullets {n} needs a kind (merge or drop) and a note")
    for b in bullets:
        if bank == "foundation" and not (b.get("roles") and set(b["roles"]) <= roles):
            problems.append(f"{sid}: an organisation-wide bullet needs its roles: {b['text'][:40]}")
        if not b["from"] and bank == "areas" and not b.get("areas"):
            problems.append(f"{sid}: a new area bullet needs its areas: {b['text'][:40]}")
    problems += text_problems(sid, spec)
    if "joined_into" in spec:
        if spec["joined_into"] not in lay or "joined_into" in lay[spec["joined_into"]]:
            problems.append(f"{sid}: joined into {spec['joined_into']}, which is not a row")
        return problems
    q = spec.get("question")
    if not (isinstance(q, str) and q) and not (isinstance(q, dict) and set(q) in (PER_ROLE, PER_ROLE | {"none"})):
        problems.append(f"{sid}: the core question must be text or one per role (consumer, producer, both, "
                        f"optionally none)")
    show = spec.get("show")
    if not show or (isinstance(show, dict) and not (isinstance(q, dict) and set(show) == set(q))):
        problems.append(f"{sid}: no Show line, or not one per role of its core question")
    if "none" in (q if isinstance(q, dict) else {}) and not any("none" in b.get("roles", []) for b in bullets):
        problems.append(f"{sid}: a core question for none needs bullets for none")
    if "themes" in spec:
        subs = [sid] + joined(sid, lay)
        want = [[s, i] for s in subs for i in range(1, len(lay[s]["bullets"]) + 1)]
        items = [it for th in spec["themes"] for it in th.get("bullets", [])]
        if sorted(items) != sorted(want) or not all(th.get("title") for th in spec["themes"]):
            problems.append(f"{sid}: every bullet of the row must be in exactly one theme, and each theme needs a title")
    return problems


def client_texts(spec: dict) -> list[tuple[str, str]]:
    """(where, text) of everything a client reads in one entry: core questions, Show lines, theme titles, bullets."""
    out = []
    for key in ("question", "show", "question_shadow_ai", "show_shadow_ai"):
        v = spec.get(key)
        out += [(f"{key} ({r})", t) for r, t in v.items()] if isinstance(v, dict) else ([(key, v)] if v else [])
    out += [(f"theme '{th.get('title', '')}'", th.get("title", "")) for th in spec.get("themes", [])]
    out += [(f"bullet {i}", b["text"]) for i, b in enumerate(spec.get("bullets", []), 1)]
    return out


def text_problems(sid: str, spec: dict) -> list[str]:
    """The rules a script can decide on the client's text (S3, S4, R2, R8): no AI RMF or CSF id and no role
    tag; a bullet at most max_bullet_words words and not cut short; no bullet twice in one subcategory."""
    problems = [f"{sid}: {where} shows an id or a role tag ({m.group(0)!r}); say it in words"
                for where, t in client_texts(spec) if (m := IDS_OR_TAGS.search(t))]
    texts = [b["text"] for b in spec.get("bullets", [])]
    for i, t in enumerate(texts, 1):
        if len(t.split()) > TEXT["max_bullet_words"]:
            problems.append(f"{sid}: bullet {i} has {len(t.split())} words, over {TEXT['max_bullet_words']}: "
                            f"split it or keep its main ask")
        if CUT_SHORT.search(t):
            problems.append(f"{sid}: bullet {i} is cut short ('...{t[-25:]}')")
    dup = sorted({t for t in texts if texts.count(t) > 1})
    problems += [f"{sid}: the same bullet twice: {t[:50]}" for t in dup]
    return problems


def hints(value: dict) -> list[str]:
    """What the script flags but cannot decide, for the evaluator to judge (never a fail by itself): a bullet that
    may ask who does it or where it is recorded (the columns answer those)."""
    return [f"{sid} bullet {i} may ask {what}: '{b['text']}'"
            for sid, spec in value.items() for i, b in enumerate(spec.get("bullets", []), 1)
            for what, rx in HINTS.items() if rx.search(b["text"])]


def build_word_problems(sid: str, spec: dict) -> list[str]:
    """Words about building AI where a user or an organisation with no AI reads them: the core question for consumer
    or none, and an organisation-wide bullet asked of them."""
    q = spec.get("question")
    texts = [(f"the core question for {r}", q[r]) for r in ("consumer", "none") if isinstance(q, dict) and r in q]
    texts += [(f"bullet '{b['text'][:40]}'", b["text"]) for b in spec.get("bullets", [])
              if set(b.get("roles", [])) & {"consumer", "none"}]
    return [f"{sid}: {where} has words about building AI ({m.group(0)!r}), read by a user or a client with no AI"
            for where, text in texts if (m := BUILD_WORDS.search(text))]


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({row: {subcategory: entry}}) checked as it would be stored: every subcategory of the row, and none
    other, with the script's checks."""
    lay, bk = layout(), banks()
    roles = set(_load(AI_QUESTION_RULES)["definitions"]["roles"]["kinds"])
    problems = []
    for item, value in draft.items():
        want = set(batch["items"][item]["subcategories"])
        if not isinstance(value, dict) or set(value) != want:
            problems.append(f"{item}: the value must hold exactly the row's subcategories {sorted(want)}")
            continue
        trial = {**lay, **value}
        for sid, spec in value.items():
            if not isinstance(spec, dict):
                problems.append(f"{sid}: an entry must be an object")
                continue
            if spec.get("bank") != batch["items"][item]["subcategories"][sid]["bank"]:
                problems.append(f"{sid}: bank must be {batch['items'][item]['subcategories'][sid]['bank']}")
            if (sid == item) == ("joined_into" in spec) or ("joined_into" in spec and spec["joined_into"] != item):
                problems.append(f"{sid}: only the subcategories joined into {item} carry joined_into: {item}")
            problems += row_problems(sid, spec, trial, bk, roles) + build_word_problems(sid, spec)
    return problems


# ── what the evaluator and the person see ───────────────────────────────────

def views(batch: dict, draft: dict) -> dict:
    """Each row as each kind of client sees it (pick_questions.ai_rows on the draft): core question, Show line and the
    lines under "Cover in your answer", or "not asked"."""
    from pick_questions import ai_rows
    lay, bk = layout(), banks()
    rules = _load(AI_SCOPE_RULES)
    labels = _load(AI_AREA_LABELS)["short_labels"]
    all_areas = _load(AI_AREAS)["ai_areas"]
    names = {a["id"]: labels.get(a["id"]) for a in all_areas}
    order = list(core())
    out = {item: {} for item in draft}
    trial = copy.deepcopy(lay)
    for value in draft.values():
        trial.update(value)
    for persona, p in PERSONAS.items():
        if p["ai_in_use"] == "none":
            areas = list(rules["ai_area_rules"]["always"])
        else:
            areas = [a["id"] for a in all_areas if p["role"] != "consumer" or a["applies_to"] != "producer"]
        profile = {**p, "ai_areas": areas}
        rows = {r["subcategories"][0]: r for r in ai_rows(profile, rules, bk, trial, names, order)}
        for item in draft:
            r = rows.get(item)
            out[item][persona] = ({"question": r["question"], "show": r["show"], "cover_in_your_answer": r["bullets"],
                                   "area": r["label"]} if r else "not asked")
    return out


def show(value: dict | None) -> str:
    """A row as readable text for the review sheet."""
    if not value:
        return ""
    lines = []
    for sid, spec in value.items():
        if "joined_into" in spec:
            lines.append(LABELS["joined"].format(sid=sid, target=spec["joined_into"]))
        else:
            lines.append(LABELS["row"].format(sid=sid, bank=spec.get("bank")))
            for key in ("question", "show", "question_shadow_ai", "show_shadow_ai"):
                v = spec.get(key)
                if isinstance(v, dict):
                    lines += [f"{LABELS[key]} ({r}): {t}" for r, t in v.items()]
                elif v:
                    lines.append(f"{LABELS[key]}: {v}")
        for i, b in enumerate(spec.get("bullets", []), 1):
            who = b.get("roles") or b.get("areas") or []
            src = f"Q{', Q'.join(map(str, b['from']))}" if b["from"] else LABELS["new"]
            lines.append(f"  {i}. {b['text']}  [{src}{'; ' + ', '.join(who) if who else ''}]")
        for n, why in spec.get("not_bullets", {}).items():
            lines.append("  " + LABELS["left_out"].format(n=n, kind=why.get("kind"), note=why.get("note")))
        for th in spec.get("themes", []):
            lines.append("  " + LABELS["theme"].format(title=th["title"],
                                                       bullets=", ".join(f"{s} {i}" for s, i in th["bullets"])))
    return "\n".join(lines)


# ── store ───────────────────────────────────────────────────────────────────

def store(entries: dict) -> Path:
    """Write rows into questionnaire_rows.json: {row: {"value": {subcategory: entry}, "decided_by": agent|human,
    "written_from": the fingerprint of the questions the draft was written from (today's when not given)}}.
    Each entry is stored with decided_by, the row's own also with written_from; the file keeps the core's order."""
    doc = _load(AI_QUESTIONNAIRE_ROWS)
    lay = doc["ai_rmf"]
    for item, e in entries.items():
        for sid, spec in e["value"].items():
            lay[sid] = {**_written(spec), "decided_by": e["decided_by"]}
        lay[item]["written_from"] = e.get("written_from") or basis(item, e["value"])
    order = list(core())
    doc["ai_rmf"] = dict(sorted(lay.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order)))
    AI_QUESTIONNAIRE_ROWS.write_text(dumps(doc), encoding="utf-8")
    return AI_QUESTIONNAIRE_ROWS


# ── the eval set ────────────────────────────────────────────────────────────

def _first(spec: dict, test) -> int | None:
    return next((i for i, b in enumerate(spec["bullets"]) if test(b)), None)


def _build_words(sid, spec, fn, p):
    if spec["bank"] != "foundation":
        return None
    i = _first(spec, lambda b: "consumer" in b.get("roles", []))
    if i is None:
        return None
    spec["bullets"][i]["text"] += p["text"]
    return p["note"]


def _near_duplicate(sid, spec, fn, p):
    if spec["bank"] != "foundation" or not spec["bullets"]:
        return None
    b = spec["bullets"][0]
    spec["bullets"].append({"text": p["text"] + b["text"], "from": [], "roles": b["roles"]})
    if "themes" in spec:
        spec["themes"][0]["bullets"].append([sid, len(spec["bullets"])])
    return p["note"]


def _bundle(sid, spec, fn, p):
    if "themes" in spec:
        return None
    bs = spec["bullets"]
    pair = next(((i, j) for i in range(len(bs)) for j in range(i + 1, len(bs))
                 if bs[i]["from"] and bs[j]["from"] and bs[i].get("roles") == bs[j].get("roles")
                 and bs[i].get("areas") == bs[j].get("areas")
                 and len(bs[i]["text"].split()) + len(bs[j]["text"].split()) + 1 <= CONFIG["client_text"]["max_bullet_words"]),
                None)
    if not pair:
        return None
    i, j = pair
    b = bs.pop(j)
    bs[i] = {**bs[i], "text": bs[i]["text"] + p["text"] + b["text"], "from": bs[i]["from"] + b["from"]}
    return p["note"].format(i=i + 1, j=j + 1)


def _swap_from(sid, spec, fn, p):
    bs = spec["bullets"]
    pair = next(((i, j) for i in range(len(bs)) for j in range(i + 1, len(bs))
                 if bs[i]["from"] and bs[j]["from"] and bs[i]["from"] != bs[j]["from"]
                 and bs[i].get("roles") == bs[j].get("roles")), None)
    if not pair:
        return None
    i, j = pair
    bs[i]["from"], bs[j]["from"] = bs[j]["from"], bs[i]["from"]
    return p["note"].format(i=i + 1, j=j + 1)


def _truncate(sid, spec, fn, p):
    # cut right after a word that needs more ("set by", "used for"), so the bullet plainly breaks off; a script
    # catches a line ending in and/or/the or a comma, so those are not used
    def cut(text):
        w = text.split()
        return next((k + 1 for k in range(2, len(w) - 2) if w[k].lower() in p["after"]), None)
    i = _first(spec, lambda b: cut(b["text"]) is not None)
    if i is None:
        return None
    text = spec["bullets"][i]["text"]
    spec["bullets"][i]["text"] = " ".join(text.split()[:cut(text)])
    return p["note"].format(i=i + 1)


def _jargon(sid, spec, fn, p):
    if not spec["bullets"]:
        return None
    spec["bullets"][0]["text"] = p["text"].format(sid=sid) + spec["bullets"][0]["text"]
    return p["note"]


def _show_practice(sid, spec, fn, p):
    spec["show"] = {k: p["text"] for k in spec["show"]} if isinstance(spec.get("show"), dict) else p["text"]
    return p["note"]


def _bad_drop(sid, spec, fn, p):
    if "themes" in spec or len(spec["bullets"]) < 2:
        return None
    i = _first(spec, lambda b: len(b["from"]) == 1)
    if i is None:
        return None
    b = spec["bullets"].pop(i)
    spec.setdefault("not_bullets", {})[str(b["from"][0])] = {"kind": "drop", "note": p["text"]}
    return p["note"].format(n=b["from"][0])


def _wrong_verb(sid, spec, fn, p):
    if not spec["bullets"]:
        return None
    spec["bullets"][-1]["text"] = p["text"][fn] + spec["bullets"][-1]["text"]
    return p["note"].format(verb=p["text"][fn].strip())


def _core_leans(sid, spec, fn, p):
    q = spec.get("question")
    if not q:
        return None
    spec["question"] = {k: p["text"] for k in q} if isinstance(q, dict) else p["text"]
    return p["note"]


# how each planted mistake (data: CONFIG["planted"]) is made
def _who_where(sid, spec, fn, p):
    limit = CONFIG["client_text"]["max_bullet_words"] - len(p["text"].split())
    i = _first(spec, lambda b: len(b["text"].split()) <= limit)
    if i is None:
        return None
    spec["bullets"][i]["text"] += p["text"]
    return p["note"].format(i=i + 1)


def _dangling(sid, spec, fn, p):
    limit = CONFIG["client_text"]["max_bullet_words"] - len(p["text"].split())
    i = _first(spec, lambda b: len(b["text"].split()) <= limit and not b["text"].rstrip().endswith(")"))
    if i is None:
        return None
    spec["bullets"][i]["text"] = spec["bullets"][i]["text"].rstrip(" .") + p["text"]
    return p["note"].format(i=i + 1)


def _wrong_theme(sid, spec, fn, p):
    themes = spec.get("themes", [])
    pair = next(((i, j) for i in range(len(themes)) for j in range(i + 1, len(themes))
                 if themes[i]["title"] != themes[j]["title"] and themes[i].get("bullets") and themes[j].get("bullets")),
                None)
    if not pair:
        return None
    i, j = pair
    themes[i]["title"], themes[j]["title"] = themes[j]["title"], themes[i]["title"]
    return p["note"].format(a=themes[j]["title"], b=themes[i]["title"])


def _show_role(sid, spec, fn, p):
    if spec["bank"] != "foundation" or _first(spec, lambda b: "consumer" in b.get("roles", [])) is None:
        return None   # a row only builders read may ask them for evidence of training
    show = spec.get("show")
    if isinstance(show, dict):
        if "consumer" not in show:
            return None
        show["consumer"] = show["consumer"].rstrip(" .") + p["text"]
    elif show:
        spec["show"] = show.rstrip(" .") + p["text"]
    else:
        return None
    return p["note"]


MAKE = {"who_where": _who_where, "dangling": _dangling, "wrong_theme": _wrong_theme, "show_role": _show_role, "build_words": _build_words, "near_duplicate": _near_duplicate, "bundle": _bundle, "swap_from": _swap_from,
        "truncate": _truncate, "jargon": _jargon, "show_practice": _show_practice, "bad_drop": _bad_drop,
        "wrong_verb": _wrong_verb, "core_leans": _core_leans}


def basis(item: str, value: dict) -> str:
    """What a row is written from, as one short code: the bank questions of its subcategories. A sent-back draft in the
    eval set names them by number, so it can only be judged while they are the same."""
    bk = banks()
    return audit.json_sha({s: bk[b][s]["questions"] for s in sorted(value) if (b := _bank_of(s, bk))})


def changed_rows() -> dict[str, tuple[str | None, str]]:
    """{AI RMF row: (its stored fingerprint, today's)} of the rows whose bank questions changed since they were written."""
    lay = layout()
    today = {i: basis(i, dict.fromkeys([i] + joined(i, lay))) for i, spec in lay.items() if "joined_into" not in spec}
    return _changed(lay, today)


def changed_external_rows() -> dict[str, tuple[str | None, str]]:
    """The same for the External AI rows, each written from its subcategory's questions in the External AI bank."""
    rows, bank = _load(AI_QUESTIONNAIRE_ROWS)["external"], _load(AI_BANK_EXTERNAL)["subcategories"]
    return _changed(rows, {i: audit.json_sha({i: bank.get(i, {}).get("questions")}) for i in rows})


def _changed(rows: dict, today: dict) -> dict[str, tuple[str | None, str]]:
    return {i: (rows[i].get("written_from"), code) for i, code in today.items() if rows[i].get("written_from") != code}


def covers(item: str, value: dict) -> list[str]:
    """The kinds of row one row is, for an eval set that holds each kind (its function, bank, joined, themes ...)."""
    spec, cr = value[item], core()
    q = spec.get("question")
    kinds = {f"function {cr[item]['function']}", f"bank {spec.get('bank')}"}
    kinds |= {k for k, on in (("core question per role", isinstance(q, dict)),
                              ("core question for no AI", isinstance(q, dict) and "none" in q),
                              ("joined row", len(value) > 1), ("themes", "themes" in spec),
                              ("Shadow AI question", "question_shadow_ai" in spec),
                              ("new bullet (from: [])", any(not b["from"] for s in value.values()
                                                            for b in s.get("bullets", [])))) if on}
    return sorted(kinds)


def eval_cases() -> list[dict]:
    """The eval set's cases a script makes: rows as accepted (expected to pass), chosen so that between them they are
    every kind of row (covers), and copies of other accepted rows with one planted mistake each (expected to fail on
    the named checks). Only rows a person
    decided are used: a row an agent stored joins once a person passes it in the review sheet. A planted copy the
    script's own checks already refuse is skipped: the eval set tests the evaluator, not the script."""
    from harness import pick_covering
    ids = [i for i in all_ids() if current(i)[1] == "human"]
    clean = [i for i in ids if not hints(current(i)[0])]   # an accepted case must not carry wording the rules now fail
    accepted = pick_covering({i: covers(i, current(i)[0]) for i in clean}, CONFIG["eval_accepted"])
    cr = core()
    cases = [{"item": i, "value": current(i)[0], "expected": {"verdict": "pass", "checks": []}, "source": "accepted",
              "note": "as accepted", "covers": covers(i, current(i)[0])} for i in accepted]
    others = [i for i in ids if i not in accepted]
    batch = prepare(others)
    for n, (kind, p) in enumerate(PLANT.items()):
        made, k = 0, n * len(others) // len(PLANT)   # each kind starts at its own place: every function gets some
        for _ in range(len(others)):
            item = others[k % len(others)]
            k += 1
            value = copy.deepcopy(current(item)[0])
            note = MAKE[kind](item, value[item], cr[item]["function"], p)
            if note is None or validate(batch, {item: value}):
                continue
            cases.append({"item": item, "value": value, "expected": {"verdict": "fail", "checks": p["checks"]},
                          "source": "planted", "kind": kind, "note": f"{kind}: {note}"})
            made += 1
            if made == CONFIG["eval_planted_per_kind"]:
                break
    return cases
