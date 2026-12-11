"""
The External AI question bank: per CSF 2.0 subcategory in external_ai_subcategories.json (a list a
person keeps), the threat AI outside the organisation brings there (other people's agents, MCP clients, scrapers, AI-enabled attackers) and one or two questions
on how the organisation's practice has changed for it. Every organisation gets them, whether it uses AI or not. Checks
the generated questions before they are stored, says whether the bank is complete, and converts the bank to and from
its review spreadsheet.

Why:       the questions reach every client. A script checks what agents get wrong (known subcategories, one or two
           distinct questions, a person's decisions kept) before anything is stored.
Called by: record_bank.py (ai-external, ai-assemble --kind external, ai-check, ai-confirm-current), prepare_ai_bank.py
           (external), sheet_io.py (the external_questions sheet), check_freshness.py (bank external)
Input:     data/ai/banks/question_bank_external.json, data/csf/csf2_core.json, data/ai/external_ai_subcategories.json,
           data/ai/question_rules.json (limits.external_questions, limits.text, definitions.impacts)
Output:    data/ai/banks/question_bank_external.json

A bank entry: `threat` (decided by a person: what AI outside changes for this outcome), `impact` (decided by a person:
what the threat hits in the organisation, one or more of question_rules.json definitions.impacts; process = a business process or
application must change), and, once generated, `questions` [{question_text}], `status`, `turns`, `review_reasons`, `decided_by`. An entry with no
questions yet is waiting for /build-ai-bank. Each question gets its own evidence_prompt (what to ask the client to
show, written by the evidence pass of /build-ai-bank and checked by a second agent); the client sees it as Evidence
Required. Until it has one, NIST's implementation examples for the subcategory are shown instead.

Terms (needs human review, decided by a person): see wiki/Glossary.md.
"""

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_BANK_EXTERNAL, AI_EXTERNAL_SUBCATEGORIES, AI_QUESTION_RULES, CSF_CORE, SHEET_SPECS  # noqa: E402
from ai_bank_common import load_json  # noqa: E402

SHEET_WORDS = json.loads(SHEET_SPECS.read_text())["review_words"]   # data/common/sheet_specs.json
WHOLE = SHEET_WORDS["whole_subcategory"]
# The evaluator's checks (prompts/ai_external_question_evaluator.md); in round 2 an unchanged question that passed
# round 1 may newly fail only check 6 (it now repeats a rewritten question).
EXTERNAL_CHECKS = [str(n) for n in range(1, 7)]
EXTERNAL_TURN_TWO_RECHECKS = {"6"}


def rules() -> dict:
    """The subcategories External AI covers (external_ai_subcategories.json), questions per subcategory, the text limits
    and the impacts (question_rules.json)."""
    q = load_json(AI_QUESTION_RULES, "question_rules.json")
    return {"ids": load_json(AI_EXTERNAL_SUBCATEGORIES, "external_ai_subcategories.json")["ids"],
            "questions": q["limits"]["external_questions"], "min_chars": q["limits"]["text"]["min_chars"],
            "threat_min_chars": q["limits"]["text"]["threat_min_chars"], "impacts": list(q["definitions"]["impacts"])}


def outcomes() -> dict[str, dict]:
    """Active CSF 2.0 subcategories from csf2_core.json, by id."""
    return {s["subcategory_id"]: s for s in load_json(CSF_CORE, "csf2_core.json")["subcategories"]
            if s["subcategory_id"] and not s["subcategory_text"].startswith("[Withdrawn")}


def load_bank(path: Path | None = None) -> dict:
    path = path or AI_BANK_EXTERNAL
    if not path.is_file():
        sys.exit(f"[ai_external] ERROR: {path} not found. The External AI bank starts from the threats a person "
                 "decided: add them in the review sheet (sheet_io.py import external_questions).")
    return load_json(path, path.name)


# ── agent output ────────────────────────────────────────────────────────────

def check_questions(sid: str, qs, r: dict) -> list[str]:
    if not isinstance(qs, list) or not r["questions"]["min"] <= len(qs) <= r["questions"]["max"]:
        return [f"{sid}: questions must be a list of {r['questions']['min']} to {r['questions']['max']}"]
    errors = []
    for n, q in enumerate(qs, 1):
        if not isinstance(q, dict) or not {"question_text"} <= set(q) <= {"question_text", "evidence_prompt"}:
            errors.append(f"{sid}#{n}: a question has question_text and, once written, an evidence_prompt")
        elif not isinstance(q["question_text"], str) or len(q["question_text"].strip()) < r["min_chars"]:
            errors.append(f"{sid}#{n}: question_text shorter than {r['min_chars']} characters")
        elif "evidence_prompt" in q and (not isinstance(q["evidence_prompt"], str)
                                         or len(q["evidence_prompt"].strip()) < r["min_chars"]):
            errors.append(f"{sid}#{n}: evidence_prompt shorter than {r['min_chars']} characters")
    texts = [str(q.get("question_text", "")).strip().lower() for q in qs if isinstance(q, dict)]
    if len(set(texts)) != len(texts):
        errors.append(f"{sid}: the same question_text twice")
    return errors


def validate_external(data, replace_human: bool = False) -> list[str]:
    """The assembled file (record_bank.py ai-assemble --kind external): {subcategory: {status, turns, questions,
    reasons}}. A subcategory must be in the bank with a threat; it gets questions_per_subcategory min to max distinct
    questions; needs_human_review carries the evaluator's reasons by question number. Refused: a subcategory with no
    questions yet that still needs human review (its threat is not accepted), and one whose questions a person decided
    in the review sheet, unless replace_human. Whether a question asks about the threat is the evaluator's job."""
    if not isinstance(data, dict) or not data:
        return ["the file must be a non-empty JSON object keyed by CSF subcategory id"]
    bank, r, errors = load_bank()["subcategories"], rules(), []
    for sid, entry in data.items():
        if sid not in bank:
            errors.append(f"{sid}: not in the External AI bank (a subcategory starts with a threat a person decided)")
            continue
        if not bank[sid].get("questions") and bank[sid].get("status") == "needs_human_review":
            errors.append(f"{sid}: its threat needs human review; questions are written once a person sets it pass in "
                          "the review sheet")
            continue
        if bank[sid].get("questions") and bank[sid].get("decided_by") == "human" and not replace_human:
            errors.append(f"{sid}: decided by a person in the review sheet; leave it out of the batch, or pass "
                          "--replace-human if the person agreed to regenerate it")
            continue
        if not isinstance(entry, dict) or entry.get("status") not in ("pass", "needs_human_review"):
            errors.append(f"{sid}: status must be 'pass' or 'needs_human_review'")
            continue
        if entry.get("turns") not in (1, 2):
            errors.append(f"{sid}: turns must be 1 or 2")
        reasons = entry.get("reasons", {})
        if entry["status"] == "needs_human_review" and not (
                isinstance(reasons, dict) and reasons and all(str(x).strip() for x in reasons.values())):
            errors.append(f"{sid}: needs_human_review requires the evaluator's reasons by question number")
        errors += check_questions(sid, entry.get("questions"), r)
    return errors


def store_external(data: dict, args, inp: dict) -> tuple[Path, str]:
    """Store checked questions (entries replaced per subcategory); returns (path, summary)."""
    bank = load_bank()
    for sid, entry in data.items():
        e = bank["subcategories"][sid]
        for k in ("review_reasons", "decided_by"):
            e.pop(k, None)
        e.update({"status": entry["status"], "turns": entry["turns"], "questions": entry["questions"],
                  **({"review_reasons": entry["reasons"]} if entry.get("reasons") else {})})
    bank.update(built_record(inp))
    write_bank(bank)
    subs = bank["subcategories"].values()
    review = sum(1 for e in subs if e.get("status") == "needs_human_review")
    waiting = sum(1 for e in subs if not e.get("questions"))
    return AI_BANK_EXTERNAL, (f"external bank: recorded {len(data)} subcategories; bank has "
                              f"{len(bank['subcategories']) - review - waiting} passed, {review} needing human review, "
                              f"{waiting} without questions")


def built_record(inp: dict) -> dict:
    """What a stored bank records about its build: the date."""
    return {"built_on": date.today().isoformat()}


def arrange(bank: dict) -> dict:
    """The bank with its entries in CSF order."""
    bank["subcategories"] = {sid: bank["subcategories"][sid] for sid in outcomes() if sid in bank["subcategories"]}
    return bank


def write_bank(bank: dict) -> None:
    AI_BANK_EXTERNAL.write_text(json.dumps(arrange(bank), indent=2, ensure_ascii=False))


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
                "impact": e.get("impact", []), "decided_by": e.get("decided_by", "agent")}
        reasons = e.get("review_reasons", {}) if e.get("status") == "needs_human_review" else {}
        for n, q in enumerate(e.get("questions") or [None], 1):
            own = "\n".join(filter(None, [reasons.get(str(n)), WHOLE + reasons["0"] if "0" in reasons else ""]))
            lines.append({**base, "q": str(n) if q else "", "question_text": q["question_text"] if q else "",
                          "evidence_prompt": (q or {}).get("evidence_prompt", ""),
                          "status": "needs_human_review" if own else "pass", "review_reason": own})
    return lines


def from_sheet(lines: list[dict], doc: dict) -> tuple[dict, list[str], int]:
    """(new bank, problems, subcategories changed) from the review sheet. A person may edit a threat or a question, add
    or delete question lines, set Status, add a subcategory (one listed in external_ai_subcategories.json, with its threat;
    its questions may be left blank for /build-ai-bank to write) or drop one (delete all its lines). Every line of a subcategory carries
    the same threat and impact. A changed subcategory is stored as decided_by human; clearing its questions leaves it for the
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
        problems += entry_problems(sid, {"threat": threat, "impact": impact}, active, r)
        asked = [ln for ln in sub_lines if str(ln["question_text"] or "").strip()]
        old_evidence = {q["question_text"]: q["evidence_prompt"]
                        for q in (doc["subcategories"].get(sid) or {}).get("questions") or [] if q.get("evidence_prompt")}
        qs = []
        for ln in asked:   # a blank Evidence prompt cell keeps what the bank has for the same question
            text = str(ln["question_text"]).strip()
            evidence = str(ln.get("evidence_prompt") or "").strip() or old_evidence.get(text)
            qs.append({"question_text": text, **({"evidence_prompt": evidence} if evidence else {})})
        if qs:
            problems += check_questions(sid, qs, r)
        parts = reason_from_lines(asked or sub_lines[:1])
        old = doc["subcategories"].get(sid)
        status = "needs_human_review" if parts else "pass"
        old_parts = old.get("review_reasons", {}) if old and old.get("status") == "needs_human_review" else {}
        if old and old["threat"] == threat and old.get("impact") == impact and (old.get("questions") or []) == qs and \
                old.get("status", "pass") == status and parts == old_parts:
            continue
        e = {"threat": threat, "impact": impact, "decided_by": "human", "status": status, **({"review_reasons": parts} if parts else {})}
        if qs:
            e.update({"turns": (old or {}).get("turns", 1), "questions": qs})
        new["subcategories"][sid] = e
        changed.append(sid)
    for sid in set(doc["subcategories"]) - set(by_sub):   # all its lines deleted: dropped
        new["subcategories"].pop(sid)
        changed.append(sid)
    if problems:
        return doc, problems, 0
    return arrange(new), [], len(changed)
