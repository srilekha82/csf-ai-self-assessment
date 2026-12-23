"""
The External AI questions harness's hooks: per CSF subcategory External AI covers, one or two questions on what AI outside
the organisation adds to the outcome, drafted and checked by agents through the one harness process (harness.py;
data/harnesses/external_ai_questions.json).

Why:       whether a question asks the practice a threat calls for is judgement, so an agent drafts it and a second checks
           it, both by the same rules files (prompts/question_writing_rules.md, shared; prompts/external_ai_questions_rules.md);
           what the words alone show is checked here, also by tests/check_data.py on what this harness stored.
Called by: harness.py (imported, never run); record_bank.py ai-check; tests/check_data.py
Input:     the External AI bank (ai_external.py), CSF 2.0's outcomes, CSET's question on each outcome (the CSF bank), the AI
           RMF banks (the nearest questions, questions_harness.py)
Output:    data/ai/banks/question_bank_external.json (store: the questions only)

One item is one CSF subcategory: {"questions": [{"question_text"}]}. Its threat, impact and matters_more are a person's
decision (the external_questions review sheet) and never change here. No question is written from a threat that still
needs human review.
"""

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ai_external as X  # noqa: E402
import questions_harness as Q  # noqa: E402
from ai_bank_common import load_json  # noqa: E402
from audit import json_sha  # noqa: E402
from config import AI_QUESTIONNAIRE_ROWS, HARNESSES, bank_path  # noqa: E402

NAME = "external_ai_questions"
CONFIG = json.loads((HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
LABELS = CONFIG["show_labels"]
REFUSED, SUSPECT = Q.word_rules(CONFIG, "refused_words"), Q.word_rules(CONFIG, "hints")

eval_apart = Q.eval_apart


# ── the items ───────────────────────────────────────────────────────────────

def _entries() -> dict:
    return X.load_bank()["subcategories"]


def _threat_decided(entry: dict) -> bool:
    return bool(entry.get("questions")) or entry.get("status") != "needs_human_review"


def all_ids() -> list[str]:
    return [i for i, e in _entries().items() if _threat_decided(e)]


def missing_ids() -> list[str]:
    return [i for i, e in _entries().items() if _threat_decided(e) and not e.get("questions")]


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it)."""
    e = _entries().get(item, {})
    return ({"questions": e["questions"]}, e.get("decided_by", "agent")) if e.get("questions") else (None, None)


def cset_questions() -> dict[str, str]:
    """{CSF subcategory: CSET's own CSF 2.0 question on it}, the same in every sector's bank."""
    entries = load_json(bank_path(CONFIG["cset_bank"]))["questions"]
    return {i: e["candidates"][0]["question_text"] for i, e in entries.items() if e.get("candidates")}


def _stored() -> dict:
    """{where it is asked: {"questions"}} of every sheet, to find the nearest questions in."""
    return {**{i: {"questions": e["questions"]} for i, e in _entries().items() if e.get("questions")},
            **{LABELS["csf_sheet"].format(id=i): {"questions": [{"question_text": t}]} for i, t in cset_questions().items()},
            **Q._stored()}


def _nearest(item: str, own: list[dict], draft: dict, stored: dict) -> list[dict]:
    """The nearest questions asked elsewhere, but not CSET's on this outcome (the input's already_asked)."""
    here = LABELS["csf_sheet"].format(id=item)
    return Q.asked_elsewhere(item, own, draft, {k: v for k, v in stored.items() if k != here}, CONFIG["asked_elsewhere"])


def prepare(ids: list[str]) -> dict:
    """Both agents' input. Only the drafter gets the stored questions and those nearest to them."""
    entries, active, cset, stored = _entries(), X.outcomes(), cset_questions(), _stored()
    items = {}
    for i in ids:
        value, by = current(i)
        about = [{"question_text": entries[i]["threat"]}, *(value or {"questions": []})["questions"]]
        items[i] = {"outcome": active[i]["subcategory_text"], "threat": entries[i]["threat"],
                    "already_asked": cset.get(i, ""), "stored": value, "stored_by": by,
                    "asked_elsewhere": _nearest(i, about, {}, stored)}
    return {"context": {}, "items": items}


# ── the script's checks ─────────────────────────────────────────────────────

def text_problems(item: str, value: dict) -> list[str]:
    """What the words of a question alone show to be wrong; also used on what is stored."""
    return Q.word_lines(value, REFUSED, f"{item} ")


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({item: value}) checked as it would be stored: the bank's own checks, the words, then the same question word
    for word anywhere else."""
    rules, entries, problems, good = X.rules(), _entries(), [], {}
    for i, v in draft.items():
        if i not in entries:
            problems.append(f"{i}: not in the External AI bank")
        elif not isinstance(v, dict) or set(v) != {"questions"}:
            problems.append(f"{i}: the value holds questions (a list) and nothing else")
        elif found := X.check_questions(i, v["questions"], rules):
            problems += found
        else:
            good[i] = v
            problems += text_problems(i, v)
    texts = {i: {q["question_text"].strip().lower() for q in v["questions"]} for i, v in {**_stored(), **good}.items()}
    return problems + [f"{i}: the same question word for word in {o}" for i in good for o in texts
                       if o != i and texts[i] & texts[o]]


def hints(value: dict) -> list[str]:
    """What the script suspects but cannot decide, for the evaluator to judge."""
    return Q.word_lines(value, SUSPECT)


# ── what the evaluator and the person see ───────────────────────────────────

def views(batch: dict, draft: dict) -> dict:
    stored = _stored()
    return {i: {"asked_elsewhere": _nearest(i, v["questions"], draft, stored)} for i, v in draft.items()}


def show(value: dict | None) -> str:
    return "\n".join(f"{n}. {q['question_text']}" for n, q in enumerate((value or {"questions": []})["questions"], 1))


def flags(item: str, value: dict) -> list[str]:
    """For the review sheet only: the points the client ticks are written from the questions, so they have to follow."""
    if value == current(item)[0]:
        return []
    points = load_json(AI_QUESTIONNAIRE_ROWS)["external"].get(item, {}).get("bullets", [])
    return [LABELS["rows"].format(points="; ".join(b["text"] for b in points) or "none")]


# ── store ───────────────────────────────────────────────────────────────────

def store(entries: dict) -> Path:
    """Write items' questions into the bank: {item: {"value": ..., "decided_by": agent|human}}. `recorded_on` marks what came
    through the harness."""
    doc = X.load_bank()
    for i, e in entries.items():
        kept = {k: v for k, v in doc["subcategories"][i].items() if k not in ("turns", "review_reasons", "questions")}
        doc["subcategories"][i] = {**kept, "status": "pass", "decided_by": e["decided_by"],
                                   "recorded_on": date.today().isoformat(), "questions": e["value"]["questions"]}
    doc["built_on"] = date.today().isoformat()
    X.write_bank(doc)
    return X.AI_BANK_EXTERNAL


# ── the eval set ────────────────────────────────────────────────────────────

def basis(item: str, value: dict) -> str:
    """What a draft was written from: a draft sent back is no longer a case once its threat has changed."""
    return json_sha(_entries()[item]["threat"])


def covers(item: str, value: dict) -> list[str]:
    n = len(value["questions"])
    return [f"function {item.split('.')[0]}", "two questions" if n > 1 else "one question"]


def eval_cases() -> list[dict]:
    """The cases a script makes from the items a person decided and the script finds nothing wrong with."""
    from harness import made_cases
    gold = {i: v for i in all_ids() for v, by in [current(i)] if by == "human"}
    return made_cases(CONFIG, {i: v for i, v in gold.items() if not validate({}, {i: v})}, covers, Q._planted,
                      lambda i, v: validate({}, {i: v}))
