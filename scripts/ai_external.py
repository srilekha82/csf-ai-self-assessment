"""
The External AI question bank: per CSF 2.0 subcategory in external_ai_subcategories.json (a list a
person keeps), the threat AI outside the organisation brings there (other people's agents, MCP clients, scrapers, AI-enabled attackers) and one or two questions
on what the threat adds to the outcome. Every organisation gets them, whether it uses AI or not. Holds the bank's own
checks, says whether the bank is complete, and converts the bank to and from its review spreadsheet. The questions are
drafted and checked by their harness (external_harness.py).

Why:       the questions reach every client. A script checks what agents get wrong (known subcategories, one or two
           distinct questions, a person's decisions kept) before anything is stored.
Called by: external_harness.py, record_bank.py (ai-check), sheet_io.py (the external_questions sheet), check_freshness.py (bank external)
Input:     data/ai/banks/question_bank_external.json, data/csf/csf2_core.json, data/ai/external_ai_subcategories.json,
           data/ai/question_rules.json (limits.external_questions, limits.text, definitions.impacts)
Output:    data/ai/banks/question_bank_external.json

A bank entry: `threat` (decided by a person: what AI outside changes for this outcome), `impact` (decided by a person:
what the threat hits in the organisation, one or more of question_rules.json definitions.impacts; process = a business process or
application must change), `matters_more` (decided by a person: one sentence on why the CSF outcome matters more now, shown on
its CSF row; it changes no priority), and, once generated, `questions` [{question_text}], `status`, `review_reasons`, `decided_by`, `recorded_on` (stored through the harness). An entry with no
questions yet is waiting for /build-ai-bank. The client's Show line is the row's in questionnaire_rows.json.

Terms (needs human review, decided by a person): see wiki/Glossary.md.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_BANK_EXTERNAL, AI_EXTERNAL_SUBCATEGORIES, AI_QUESTION_RULES, CSF_CORE, SHEET_SPECS  # noqa: E402
from ai_bank_common import load_json  # noqa: E402

SHEET_WORDS = json.loads(SHEET_SPECS.read_text(encoding="utf-8"))["review_words"]   # data/common/sheet_specs.json
WHOLE = SHEET_WORDS["whole_subcategory"]


def rules() -> dict:
    """The subcategories External AI covers (external_ai_subcategories.json), questions per subcategory, the text limits
    and the impacts (question_rules.json)."""
    q = load_json(AI_QUESTION_RULES)
    return {"ids": load_json(AI_EXTERNAL_SUBCATEGORIES)["ids"],
            "questions": q["limits"]["external_questions"], "min_chars": q["limits"]["text"]["min_chars"],
            "threat_min_chars": q["limits"]["text"]["threat_min_chars"], "impacts": list(q["definitions"]["impacts"])}


def outcomes() -> dict[str, dict]:
    """Active CSF 2.0 subcategories from csf2_core.json, by id."""
    return {s["subcategory_id"]: s for s in load_json(CSF_CORE)["subcategories"]
            if s["subcategory_id"] and not s["subcategory_text"].startswith("[Withdrawn")}


def load_bank(path: Path | None = None) -> dict:
    path = path or AI_BANK_EXTERNAL
    if not path.is_file():
        sys.exit(f"[ai_external] ERROR: {path} not found. The External AI bank starts from the threats a person "
                 "decided: add them in the review sheet (sheet_io.py import external_questions).")
    return load_json(path)


def check_questions(sid: str, qs, r: dict) -> list[str]:
    if not isinstance(qs, list) or not r["questions"]["min"] <= len(qs) <= r["questions"]["max"]:
        return [f"{sid}: questions must be a list of {r['questions']['min']} to {r['questions']['max']}"]
    errors = []
    for n, q in enumerate(qs, 1):
        if not isinstance(q, dict) or set(q) != {"question_text"}:
            errors.append(f"{sid}#{n}: a question has question_text only")
        elif not isinstance(q["question_text"], str) or len(q["question_text"].strip()) < r["min_chars"]:
            errors.append(f"{sid}#{n}: question_text shorter than {r['min_chars']} characters")
    texts = [str(q.get("question_text", "")).strip().lower() for q in qs if isinstance(q, dict)]
    if len(set(texts)) != len(texts):
        errors.append(f"{sid}: the same question_text twice")
    return errors


def arrange(bank: dict) -> dict:
    """The bank with its entries in CSF order."""
    bank["subcategories"] = {sid: bank["subcategories"][sid] for sid in outcomes() if sid in bank["subcategories"]}
    return bank


def write_bank(bank: dict) -> None:
    AI_BANK_EXTERNAL.write_text(json.dumps(arrange(bank), indent=2, ensure_ascii=False), encoding="utf-8")


# ── completeness and regression ─────────────────────────────────────────────

def entry_problems(sid: str, e: dict, active: dict, r: dict) -> list[str]:
    """Problems of one stored entry that do not depend on its questions having been generated yet."""
    if sid not in active:
        return [f"{sid}: not an active CSF 2.0 subcategory"]
    if sid not in r["ids"]:
        return [f"{sid}: not in external_ai_subcategories.json (External AI covers only those; a "
                "person adds it there first)"]
    if not isinstance(e.get("threat"), str) or len(e["threat"].strip()) < r["threat_min_chars"]:
        return [f"{sid}: threat must be at least {r['threat_min_chars']} characters"]
    imp = e.get("impact")
    if not isinstance(imp, list) or not imp or len(set(imp)) != len(imp) or not set(imp) <= set(r["impacts"]):
        return [f"{sid}: impact must be one or more of {r['impacts']} (what the threat hits in the organisation)"]
    return []


def bank_freshness(doc: dict) -> tuple[bool, str]:
    """(complete?, text) for the freshness check: every entry is valid and has questions."""
    active, r = outcomes(), rules()
    subs = doc["subcategories"]
    bad = [p for sid, e in subs.items() for p in entry_problems(sid, e, active, r)]
    waiting = [sid for sid, e in subs.items() if not e.get("questions")]
    if bad or waiting:
        parts = bad[:3] + ([f"{len(waiting)} of {len(subs)} subcategories without questions"] if waiting else [])
        return False, "incomplete (" + "; ".join(parts) + ")"
    review = sum(1 for e in subs.values() if e["status"] == "needs_human_review")
    return True, f"current ({len(subs)} subcategories, {review} need human review)"


def stored_bank_problems() -> list[str]:
    """The committed bank re-checked against the current rules (regression check). Writes nothing."""
    if not AI_BANK_EXTERNAL.is_file():
        return ["external bank: missing"]
    active, r = outcomes(), rules()
    problems = []
    for sid, e in load_bank()["subcategories"].items():
        problems += entry_problems(sid, e, active, r)
        if e.get("questions"):
            problems += check_questions(sid, e["questions"], r)
    return [f"external bank: {p}" for p in problems]


# ── review sheet ────────────────────────────────────────────────────────────

def sheet_rows(doc: dict) -> list[dict]:
    """One review-sheet line per question; a subcategory with no questions yet has one line with no question."""
    active, lines = outcomes(), []
    for sid, e in doc["subcategories"].items():
        base = {"subcategory": sid, "outcome": active.get(sid, {}).get("subcategory_text", ""), "threat": e["threat"],
                "impact": e.get("impact", []), "matters_more": e.get("matters_more", ""),
                "decided_by": e.get("decided_by", "agent")}
        reasons = e.get("review_reasons", {}) if e.get("status") == "needs_human_review" else {}
        for n, q in enumerate(e.get("questions") or [None], 1):
            own = "\n".join(filter(None, [reasons.get(str(n)), WHOLE + reasons["0"] if "0" in reasons else ""]))
            lines.append({**base, "q": str(n) if q else "", "question_text": q["question_text"] if q else "",
                          "status": "needs_human_review" if own else "pass", "review_reason": own})
    return lines


def from_sheet(lines: list[dict], doc: dict) -> tuple[dict, list[str], int]:
    """(new bank, problems, subcategories changed) from the review sheet. A person may edit a threat or a question, add
    or delete question lines, set Status, add a subcategory (one listed in external_ai_subcategories.json, with its threat;
    its questions may be left blank for /build-ai-bank to write) or drop one (delete all its lines). Every line of a subcategory carries
    the same threat, impact and why it matters more. A changed subcategory is stored as decided_by human; clearing its questions leaves it for the
    next build. A subcategory with no questions yet carries a status too (its threat reviewed or not)."""
    from ai_questions import reason_from_lines
    active, r = outcomes(), rules()
    by_sub: dict[str, list[dict]] = {}
    for ln in lines:
        by_sub.setdefault(ln["subcategory"], []).append(ln)
    problems, new, changed = [], json.loads(json.dumps(doc)), []
    for sid, sub_lines in by_sub.items():
        threats = {str(ln["threat"] or "").strip() for ln in sub_lines}
        if len(threats) != 1:
            problems.append(f"{sid}: every line of a subcategory carries the same threat")
            continue
        threat = threats.pop()
        impacts = {tuple(ln.get("impact") or []) for ln in sub_lines}
        if len(impacts) != 1:
            problems.append(f"{sid}: every line of a subcategory carries the same impact")
            continue
        impact = list(impacts.pop())
        whys = {str(ln.get("matters_more") or "").strip() for ln in sub_lines}
        if len(whys) != 1:
            problems.append(f"{sid}: every line of a subcategory carries the same 'why it matters more'")
            continue
        why = whys.pop()
        problems += entry_problems(sid, {"threat": threat, "impact": impact}, active, r)
        asked = [ln for ln in sub_lines if str(ln["question_text"] or "").strip()]
        qs = [{"question_text": str(ln["question_text"]).strip()} for ln in asked]
        if qs:
            problems += check_questions(sid, qs, r)
        parts = reason_from_lines(asked or sub_lines[:1])
        old = doc["subcategories"].get(sid)
        status = "needs_human_review" if parts else "pass"
        old_parts = old.get("review_reasons", {}) if old and old.get("status") == "needs_human_review" else {}
        if old and old["threat"] == threat and old.get("impact") == impact and \
                old.get("matters_more", "") == why and (old.get("questions") or []) == qs and \
                old.get("status", "pass") == status and parts == old_parts:
            continue
        e = {"threat": threat, "impact": impact, **({"matters_more": why} if why else {}), "decided_by": "human", "status": status, **({"review_reasons": parts} if parts else {})}
        if qs:
            e["questions"] = qs
        new["subcategories"][sid] = e
        changed.append(sid)
    for sid in set(doc["subcategories"]) - set(by_sub):   # all its lines deleted: dropped
        new["subcategories"].pop(sid)
        changed.append(sid)
    if problems:
        return doc, problems, 0
    return arrange(new), [], len(changed)
