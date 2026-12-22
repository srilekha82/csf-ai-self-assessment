"""
The External AI question bank: per CSF 2.0 subcategory in external_ai_subcategories.json (a list a
person keeps), the threat AI outside the organisation brings there (other people's agents, MCP clients, scrapers, AI-enabled attackers) and one or two questions
on how the organisation's practice has changed for it. Every organisation gets them, whether it uses AI or not. Checks
the generated questions before they are stored, says whether the bank is complete, and converts the bank to and from
its review spreadsheet. It also joins the question writer's and checker's files (assemble), until these questions move
onto the shared harness process.

Why:       the questions reach every client. A script checks what agents get wrong (known subcategories, one or two
           distinct questions, a person's decisions kept) before anything is stored.
Called by: record_bank.py (ai-external, ai-assemble, ai-check, ai-confirm-current), prepare_ai_bank.py
           (external), sheet_io.py (the external_questions sheet), check_freshness.py (bank external)
Input:     data/ai/banks/question_bank_external.json, data/csf/csf2_core.json, data/ai/external_ai_subcategories.json,
           data/ai/question_rules.json (limits.external_questions, limits.text, definitions.impacts)
Output:    data/ai/banks/question_bank_external.json

A bank entry: `threat` (decided by a person: what AI outside changes for this outcome), `impact` (decided by a person:
what the threat hits in the organisation, one or more of question_rules.json definitions.impacts; process = a business process or
application must change), `matters_more` (decided by a person: one sentence on why the CSF outcome matters more now, shown on
its CSF row; it changes no priority), and, once generated, `questions` [{question_text}], `status`, `turns`, `review_reasons`, `decided_by`. An entry with no
questions yet is waiting for /build-ai-bank. The client's Show line is the row's in questionnaire_rows.json.

Terms (needs human review, decided by a person): see wiki/Glossary.md.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_BANK_EXTERNAL, AI_EXTERNAL_SUBCATEGORIES, AI_QUESTION_RULES, CSF_CORE, SHEET_SPECS  # noqa: E402
from ai_bank_common import load_json  # noqa: E402

SHEET_WORDS = json.loads(SHEET_SPECS.read_text(encoding="utf-8"))["review_words"]   # data/common/sheet_specs.json
WHOLE = SHEET_WORDS["whole_subcategory"]
# The evaluator's checks (prompts/ai_external_question_evaluator.md); in round 2 an unchanged question that passed
# round 1 may newly fail only check 6 (it now repeats a rewritten question).
EXTERNAL_CHECKS = [str(n) for n in range(1, 7)]
EXTERNAL_TURN_TWO_RECHECKS = {"6"}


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


# ── agent output ────────────────────────────────────────────────────────────

def words_match(quote, text: str) -> bool:
    """True if quote is the start of text (at least three words, ignoring case and punctuation)."""
    norm = lambda s: re.findall(r"[a-z0-9]+", str(s).lower())   # noqa: E731
    q = norm(quote or "")
    return len(q) >= 3 and norm(text)[:len(q)] == q




def verdict_failures(gen: dict, verdicts, name: str) -> dict[tuple[str, int], list[tuple[str, str]]]:
    """{(subcategory, question number): [(check, reason), ...]} of the failures in an evaluator verdict file, which must
    hold a verdict on every check (EXTERNAL_CHECKS) for every question of `gen`, quoting the start of that question and of no other
    (`starts_with`), and a
    `complete` verdict per subcategory (number 0)."""
    if not isinstance(verdicts, list):
        sys.exit(f"[record_bank] ERROR: {name} must be a JSON list of verdicts")
    want = {(sid, n) for sid, v in gen.items() for n in range(len(v["questions"]) + 1)}
    got, problems = {}, []
    for v in verdicts:
        key = (v.get("subcategory_id"), v.get("question_number")) if isinstance(v, dict) else None
        if key not in want or key in got:
            problems.append(f"unexpected or repeated verdict {key}")
            continue
        keys = ["complete"] if key[1] == 0 else EXTERNAL_CHECKS
        checks, reasons = v.get("checks"), v.get("reasons") or {}
        starts = [n for n, q in enumerate(gen[key[0]]["questions"], 1)
                  if words_match(v.get("starts_with"), q["question_text"])]
        if key[1] and starts != [key[1]]:
            problems.append(f"{key}: starts_with {v.get('starts_with')!r} must be the start of question {key[1]} and of no "
                            f"other (matches {starts})")
            continue
        if not isinstance(checks, dict) or sorted(checks) != sorted(keys) or \
                not set(checks.values()) <= {"pass", "fail", "n/a"}:
            problems.append(f"{key}: checks must be exactly {keys}, each pass, fail or n/a")
            continue
        fails = [c for c in keys if checks[c] == "fail"]
        if not all(str(reasons.get(c, "")).strip() for c in fails):
            problems.append(f"{key}: every failed check needs a reason")
            continue
        got[key] = [(c, str(reasons[c]).strip()) for c in fails]
    problems += [f"no verdict for {k}" for k in sorted(want - set(got), key=str)]
    if problems:
        sys.exit(f"[record_bank] ERROR: {name}:\n  - " + "\n  - ".join(problems))
    return {k: f for k, f in got.items() if f}


def assemble(gen1: Path, eval1: Path, gen2: Path | None, eval2: Path | None, out: Path) -> str:
    """The file `ai-external` records, from generator output and evaluator verdicts. No judgement: a
    subcategory passes iff the last evaluation fails nothing in it.

    An evaluator file must hold a verdict on every check (EXTERNAL_CHECKS) for
    every question and a `complete` verdict per subcategory. A second-round file may fail a question that is unchanged
    and passed round 1 only on EXTERNAL_TURN_TWO_RECHECKS. A revision (gen2) replaces the subcategories it
    covers."""
    g1 = load_json(gen1)
    if not isinstance(g1, dict):
        sys.exit("[record_bank] ERROR: generator output has the wrong JSON type")
    if bool(gen2) != bool(eval2):
        sys.exit("[record_bank] ERROR: --gen2 and --eval2 go together")
    f1 = verdict_failures(g1, load_json(eval1), "turn 1 verdicts")
    final, last_fail, turns = {sid: v["questions"] for sid, v in g1.items()}, f1, {sid: 1 for sid in g1}
    if gen2:
        g2 = load_json(gen2)
        if not isinstance(g2, dict) or set(g2) - set(final):
            sys.exit("[record_bank] ERROR: revision output must be an object of turn 1 subcategories")
        f2 = verdict_failures(g2, load_json(eval2), "turn 2 verdicts")
        flipped = [f"{sid} Q{n} check {c}" for (sid, n), fails in f2.items() if n
                   and g2[sid]["questions"][n - 1] in g1[sid]["questions"]
                   and (sid, g1[sid]["questions"].index(g2[sid]["questions"][n - 1]) + 1) not in f1
                   for c, _ in fails if c not in EXTERNAL_TURN_TWO_RECHECKS]
        if flipped:
            sys.exit("[record_bank] ERROR: turn 2 verdicts fail questions that are unchanged and passed turn 1 (only "
                     f"checks {sorted(EXTERNAL_TURN_TWO_RECHECKS)} may change): {', '.join(flipped)}")
        for sid, v in g2.items():
            final[sid], turns[sid] = v["questions"], 2
        last_fail = {k: f for k, f in f1.items() if k[0] not in g2} | f2
    failing: dict[str, dict[str, str]] = {}   # subcategory -> {question number ("0": the whole subcategory): reason}
    for (sid, n), fails in sorted(last_fail.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        failing.setdefault(sid, {})[str(n)] = "; ".join(r if c == "complete" else f"check {c}: {r}" for c, r in fails)
    result = {}
    for sid in final:
        entry = {"status": "needs_human_review" if sid in failing else "pass", "turns": turns[sid], "questions": final[sid]}
        if sid in failing:
            entry["reasons"] = failing[sid]
        result[sid] = entry
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return f"{len(result)} subcategories: {len(result) - len(failing)} pass, {len(failing)} need human review → {out.name}"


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


def validate_external(data, replace_human: bool = False) -> list[str]:
    """The assembled file (record_bank.py ai-assemble): {subcategory: {status, turns, questions,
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
            e.update({"turns": (old or {}).get("turns", 1), "questions": qs})
        new["subcategories"][sid] = e
        changed.append(sid)
    for sid in set(doc["subcategories"]) - set(by_sub):   # all its lines deleted: dropped
        new["subcategories"].pop(sid)
        changed.append(sid)
    if problems:
        return doc, problems, 0
    return arrange(new), [], len(changed)
