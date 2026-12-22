"""
The two AI RMF question banks (foundation and areas). Checks questions before they are stored, says whether a bank is
complete, and converts the banks to and from their review spreadsheets. The agents that write them run on the
ai_rmf_questions harness (questions_harness.py).

Why:       the questions reach clients. A script checks what agents get wrong (every mapping row asked for every role
           its area allows, real Playbook actions, roles and producer flags) before
           anything is stored, and says when a bank no longer matches the mapping.
Called by: questions_harness.py, record_bank.py (ai-check, ai-confirm-current), sheet_io.py (the question sheets),
           check_freshness.py (bank completeness)
Input:     data/ai/mapping.json, data/ai/question_rules.json, data/ai/scope_rules.json, the parsed AI RMF core
Output:    data/ai/banks/question_bank_ai_rmf_<foundation|areas>.json

Terms (mapping row, foundation, producer details, needs human review): see wiki/Glossary.md.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREAS, AI_BANK_EXTERNAL, AI_BANKS, AI_FUNCTION_ORDER, AI_MAPPING, AI_MAPPING_RULES,  # noqa: E402
                    AI_QUESTION_BANKS, AI_QUESTION_RULES, AI_SCOPE_RULES, SHEET_SPECS,
                    ai_bank_path)
from ai_bank_common import area_roles, foundation_subcategories, load_json, row_id  # noqa: E402
import audit  # noqa: E402


TEXT_LIMITS = json.loads(AI_QUESTION_RULES.read_text(encoding="utf-8"))["limits"]["text"]   # data/ai/question_rules.json
MIN_QUESTION_CHARS = TEXT_LIMITS["min_chars"]
PLAYBOOK_REF = re.compile(rf"^((?:{'|'.join(AI_FUNCTION_ORDER)}) \d+\.\d+) [—–-] suggested action (\d+)$")
SHEET_WORDS = json.loads(SHEET_SPECS.read_text(encoding="utf-8"))["review_words"]   # data/common/sheet_specs.json
WHOLE, STALE = SHEET_WORDS["whole_subcategory"], SHEET_WORDS["rows_changed"]


def question_context(inp: dict) -> dict:
    """What validate_questions checks against: the accepted mapping's rows per subcategory, the roles each area allows,
    the foundation subcategories and the question rules."""
    for p, how in ((AI_MAPPING, "record and accept the mapping first"), (AI_AREAS, "sheet_io.py import ai_areas")):
        if not p.is_file():
            sys.exit(f"[record_bank] ERROR: {p} not found ({how})")
    qrules = load_json(AI_QUESTION_RULES)
    scope_rules = load_json(AI_SCOPE_RULES)
    areas = {a["id"]: a for a in load_json(AI_AREAS)["ai_areas"]}
    rows: dict[str, dict] = {}
    for area_id, entry in load_json(AI_MAPPING)["areas"].items():
        roles = area_roles(areas[area_id], qrules, scope_rules)
        for r in entry["rows"]:
            rows.setdefault(r["subcategory"], {})[row_id(area_id, r["subcategory"])] = {
                "roles": roles, "also_covers": r.get("also_covers", []),
                "area": area_id, "impact": areas[area_id]["impact"], "sig": [r["why"]]}
    return {"rows": rows, "foundation": foundation_subcategories(load_json(AI_MAPPING_RULES), inp),
            "roles": list(qrules["definitions"]["roles"]["kinds"]), "flags": list(qrules["definitions"]["producer_flags"]),
            "area_ids": list(areas), "foundation_count": qrules["limits"]["foundation_questions"],
            "row_max": qrules["limits"]["area_questions_per_row"]}


def rows_record(ctx: dict, sid: str) -> dict:
    """What an area bank entry stores about the rows its questions were written for."""
    return {"rows_sha": audit.json_sha({r: v["sig"] for r, v in ctx["rows"][sid].items()}),
            "rows": {r: {"area": v["area"]} for r, v in ctx["rows"][sid].items()}}


def bank_freshness(bank: str, doc: dict, inp: dict) -> tuple[bool, str]:
    """(complete?, text) for a question bank against what it must hold now: area bank, every subcategory with mapping rows,
    each written for the rows as they are now (rows_sha); foundation bank, every foundation subcategory."""
    ctx = question_context(inp)
    want = list(ctx["rows"]) if bank == "areas" else ctx["foundation"]
    have = doc["subcategories"]
    missing = [s for s in want if s not in have]
    extra = [s for s in have if s not in want]
    changed = [s for s in want if s in have and bank == "areas"
               and have[s].get("rows_sha") != rows_record(ctx, s)["rows_sha"]]
    review = sum(1 for e in have.values() if e["status"] == "needs_human_review")
    if missing or extra or changed:
        parts = ([f"{len(missing)} of {len(want)} subcategories missing"] if missing else []) + \
                ([f"no longer in the bank's scope: {', '.join(extra)}"] if extra else []) + \
                ([f"mapping rows changed since written: {', '.join(changed)}"] if changed else [])
        return False, "incomplete (" + "; ".join(parts) + ")"
    return True, f"current ({len(have)} subcategories, {review} need human review)"


def check_question(tag: str, sid: str, q, bank: str, inp: dict, ctx: dict) -> list[str]:
    """Problems of one question (fields, refs, roles, flags; area bank: the rows it covers)."""
    need = {"question_text", "playbook_refs", "roles", "producer_flags"} | ({"rows"} if bank == "areas" else set())
    optional = {"needs_areas"} if bank == "foundation" else set()
    if not isinstance(q, dict) or not need <= set(q) <= need | optional:
        return [f"{tag}: fields must be exactly {sorted(need)} (and optionally {sorted(optional)})"
                + (f"; diff {sorted(set(q) ^ need)}" if isinstance(q, dict) else "")]
    if not all(isinstance(q[k], list) for k in need - {"question_text"}):
        return [f"{tag}: {sorted(need - {'question_text'})} must be lists"]
    errors = []
    if len(str(q["question_text"]).strip()) < MIN_QUESTION_CHARS:
        errors.append(f"{tag}: question_text shorter than {MIN_QUESTION_CHARS} characters")
    rows = ctx["rows"].get(sid, {})
    covered = [rows[r] for r in q.get("rows", []) if r in rows]
    if bank == "areas":
        bad = [r for r in q["rows"] if r not in rows]
        if not q["rows"] or bad or len(set(q["rows"])) != len(q["rows"]):
            errors.append(f"{tag}: rows must be distinct mapping rows of {sid} (unknown: {bad})")
    allowed_subs = {sid} | {f for r in covered for f in r["also_covers"]}   # a row's also_covers note may be cited
    if not q["playbook_refs"]:
        errors.append(f"{tag}: playbook_refs must name at least one suggested action")
    for ref in q["playbook_refs"]:
        m = PLAYBOOK_REF.match(str(ref))
        if not m or m.group(1) not in allowed_subs:
            errors.append(f"{tag}: playbook_ref {ref!r} must be '<subcategory> — suggested action N' for "
                          f"{sorted(allowed_subs)}")
        elif not 1 <= int(m.group(2)) <= len(inp["subs"][m.group(1)]["suggested_actions"]):
            errors.append(f"{tag}: {m.group(1)} has no suggested action {m.group(2)}")
    roles = q["roles"]
    allowed_roles = (set.intersection(*(set(r["roles"]) for r in covered)) if covered else set()) \
        if bank == "areas" else set(ctx["roles"])
    if not roles or len(set(roles)) != len(roles) or set(roles) - allowed_roles:
        errors.append(f"{tag}: roles {roles} must be distinct and from {sorted(allowed_roles)}"
                      + (" (the roles every covered row's area allows)" if bank == "areas" else ""))
    needs = q.get("needs_areas", [])
    if not isinstance(needs, list) or set(needs) - set(ctx["area_ids"]) or len(set(needs)) != len(needs):
        errors.append(f"{tag}: needs_areas must be distinct AI area ids from {ctx['area_ids']}")
    elif needs and "none" in roles:
        errors.append(f"{tag}: a question asked of none needs no AI area (needs_areas must be empty)")
    flags = q["producer_flags"]
    if set(flags) - set(ctx["flags"]) or len(set(flags)) != len(flags):
        errors.append(f"{tag}: producer_flags must be distinct and from {ctx['flags']}")
    elif flags and roles != ["producer"]:
        errors.append(f"{tag}: a question with producer flags is asked of producers only (roles ['producer'])")
    return errors


def validate_questions(data, bank: str, inp: dict, ctx: dict) -> list[str]:
    """The whole file, per subcategory: status, the questions, and coverage (area bank: every row asked once, or up to
    limits.area_questions_per_row times, per role its area allows; foundation: the count, a consumer and a producer question).

    A question: question_text, playbook_refs ["<subcategory> — suggested action N", ...], roles (none /
    consumer / producer), producer_flags (the producer details, data/ai/question_rules.json); in the area bank also
    rows (mapping row ids "<area>|<subcategory>" it covers).

    Area bank: the subcategory has rows in data/ai/mapping.json; each row is asked once (twice at most, limits.area_questions_per_row
    max) for each role its area allows; a question's roles are allowed by every row it covers; its playbook_refs are suggested actions of the subcategory (or of one a row's also_covers
    note names).
    Foundation bank: the subcategory is a foundation one; it has question_rules.json limits.foundation_questions min to
    max_per_role questions (plus extra_for_producers for producers), at least one consumer and one producer question without
    producer details. Both: real suggested action numbers, distinct question texts, and a question
    needing producer details has roles ["producer"] only. Whether a question reveals practice is the evaluator's job."""
    if not isinstance(data, dict) or not data:
        return ["the file must be a non-empty JSON object keyed by subcategory id"]
    errors = []
    for sid, entry in data.items():
        if bank == "areas" and sid not in ctx["rows"]:
            errors.append(f"{sid}: not a subcategory with mapping rows (foundation subcategories go in the foundation bank)")
            continue
        if bank == "foundation" and sid not in ctx["foundation"]:
            errors.append(f"{sid}: not a foundation subcategory")
            continue
        if not isinstance(entry, dict) or entry.get("status") not in ("pass", "needs_human_review"):
            errors.append(f"{sid}: status must be 'pass' or 'needs_human_review'")
            continue
        reasons = entry.get("reasons", {})
        if entry["status"] == "needs_human_review" and not (
                isinstance(reasons, dict) and reasons and all(str(r).strip() for r in reasons.values())):
            errors.append(f"{sid}: needs_human_review requires the evaluator's reasons by question number")
        qs = entry.get("questions")
        if not isinstance(qs, list) or not qs:
            errors.append(f"{sid}: questions must be a non-empty list")
            continue
        problems = [e for n, q in enumerate(qs, 1) for e in check_question(f"{sid}#{n}", sid, q, bank, inp, ctx)]
        texts = [str(q.get("question_text", "")).strip().lower() for q in qs if isinstance(q, dict)]
        if len(set(texts)) != len(texts):
            problems.append(f"{sid}: the same question_text twice")
        errors += problems
        if problems:
            continue
        if bank == "areas":
            for rid, row in ctx["rows"][sid].items():
                for role in row["roles"]:
                    n = sum(1 for q in qs if rid in q["rows"] and role in q["roles"])
                    if not 1 <= n <= ctx["row_max"]:
                        errors.append(f"{sid}: row {rid} is asked {n} times for role {role} (1 to {ctx['row_max']})")
        else:
            fc = ctx["foundation_count"]
            lo, hi, extra = fc["min"], fc["max_per_role"], fc["extra_for_producers"]
            asked = {role: sum(1 for q in qs if role in q["roles"]) for role in ("none", "consumer", "producer")}
            limit = {"none": hi, "consumer": hi, "producer": hi + extra}
            if len(qs) < lo or any(asked[r] > limit[r] for r in asked):
                errors.append(f"{sid}: asked of none {asked['none']}, consumer {asked['consumer']}, producer "
                              f"{asked['producer']}; a foundation subcategory has at least {lo} question and asks each "
                              f"group at most {hi} (producers {hi + extra})")
            for role in ("consumer", "producer"):
                if not any(role in q["roles"] and not q["producer_flags"] for q in qs):
                    errors.append(f"{sid}: no {role} question without producer flags (every {role} is scored on it)")
    return errors


def review_view(bank: str, entry: dict, sid: str, ctx: dict) -> dict:
    """The entry as the review sheet shows it: an area entry whose mapping rows changed since its questions were written
    is flagged for the whole subcategory (STALE) until a person sets it pass."""
    if bank != "areas" or sid not in ctx["rows"] or entry.get("rows_sha") == rows_record(ctx, sid)["rows_sha"]:
        return entry
    reasons = entry.get("review_reasons", {}) if entry["status"] != "pass" else {}
    return dict(entry, status="needs_human_review", review_reasons={**reasons, "0": STALE})


def line_review(entry: dict, n: int) -> tuple[str, str]:
    """(status, reason) of question n's sheet line: only its own failure and any whole-subcategory one ("0")."""
    if entry["status"] == "pass":
        return "pass", ""
    reasons = entry.get("review_reasons", {})
    own = "\n".join(filter(None, [reasons.get(str(n)), WHOLE + reasons["0"] if "0" in reasons else ""]))
    return ("needs_human_review" if own else "pass"), own


def reason_from_lines(lines: list[dict]) -> dict[str, str]:
    """The inverse of line_review over a subcategory's lines as they are now (renumbered by position)."""
    parts: dict[str, str] = {}
    for n, ln in enumerate(lines, 1):
        if ln["status"] != "needs_human_review":
            continue
        own, _, whole = str(ln.get("review_reason") or "").partition(WHOLE)
        if whole.strip():
            parts["0"] = whole.strip()
        if own.strip() or not whole.strip():
            parts[str(n)] = own.strip() or SHEET_WORDS["flagged"]
    return parts


def question_sheet_rows(bank: str, doc: dict, inp: dict) -> list[dict]:
    """One review-sheet line per question of the bank (sheet_io.py export area_questions / foundation_questions)."""
    names = {a["id"]: a["name"] for a in load_json(AI_AREAS)["ai_areas"]}
    ctx = question_context(inp)
    lines = []
    for sid, entry in doc["subcategories"].items():
        entry = review_view(bank, entry, sid, ctx)
        for n, q in enumerate(entry["questions"], 1):
            areas = [r.split("|")[0] for r in q.get("rows", [])]
            status, reason = line_review(entry, n)
            lines.append({
                "subcategory": sid, "outcome": inp["subs"][sid]["outcome"], "q": str(n), "areas": areas,
                "area_names": "; ".join(names.get(a, a) for a in areas), "roles": q["roles"],
                "needs_areas": q.get("needs_areas", []),
                "producer_flags": q["producer_flags"], "question_text": q["question_text"],
                "playbook_refs": q["playbook_refs"],
                "status": status,
                "review_reason": reason, "decided_by": entry.get("decided_by", "agent")})
    return lines


def questions_from_sheet(bank: str, lines: list[dict], doc: dict, inp: dict) -> tuple[dict, list[str], int]:
    """(new bank, problems, subcategories changed) from the review sheet. The whole bank is checked with
    validate_questions; a subcategory whose questions, status or flagged questions differ from the bank is stored as
    decided_by human. Each line carries its own status; the subcategory is needs_human_review while any line is. An area
    subcategory whose mapping rows changed (review_view) is stored against the rows as they are now once every line is
    set pass.
    Subcategories come from generation: the sheet may not add one or drop one."""
    by_sub: dict[str, list[dict]] = {}
    problems = []
    for n, ln in enumerate(lines, 2):
        if ln["subcategory"] not in doc["subcategories"]:
            problems.append(f"row {n}: {ln['subcategory']} is not in the {bank} bank (new subcategories come from "
                            "/build-ai-bank)")
            continue
        by_sub.setdefault(ln["subcategory"], []).append(ln)
    dropped = [sid for sid in doc["subcategories"] if sid not in by_sub]
    if dropped:
        problems.append(f"every subcategory keeps at least one question; no lines left for {', '.join(dropped)}")
    if problems:
        return doc, problems, 0
    ctx = question_context(inp)
    data, changed = {}, []
    for sid, sub_lines in by_sub.items():
        old = review_view(bank, doc["subcategories"][sid], sid, ctx)
        qs = []
        for ln in sub_lines:
            q = {"question_text": ln["question_text"], "playbook_refs": ln["playbook_refs"],
                 "roles": ln["roles"], "producer_flags": ln["producer_flags"]}
            if bank == "areas":
                q["rows"] = [row_id(a, sid) for a in ln["areas"]]
            elif ln.get("needs_areas"):
                q["needs_areas"] = ln["needs_areas"]
            qs.append(q)
        parts = reason_from_lines(sub_lines)
        status = "needs_human_review" if parts else "pass"
        data[sid] = {"status": status, "questions": qs, **({"reasons": parts} if parts else {})}
        old_parts = old.get("review_reasons", {}) if old["status"] != "pass" else {}
        if qs != old["questions"] or status != old["status"] or (old_parts and parts != old_parts):
            changed.append(sid)
    problems = validate_questions(data, bank, inp, ctx)
    if problems:
        return doc, problems, 0
    new = json.loads(json.dumps(doc))
    for sid in changed:
        e = new["subcategories"][sid]
        e.update({"status": data[sid]["status"], "questions": data[sid]["questions"], "decided_by": "human"})
        if data[sid]["status"] == "pass":
            e.pop("review_reasons", None)
            if bank == "areas":
                e.update(rows_record(ctx, sid))
        else:
            e["review_reasons"] = data[sid]["reasons"]
    new.pop("summary", None)
    return new, [], len(changed)


def stored_bank_problems(bank: str, inp: dict) -> list[str]:
    """The committed bank re-checked with validate_questions against the current mapping and rules (regression check:
    the stored agent and person decisions must still pass the checks they passed when recorded). Writes nothing."""
    path = ai_bank_path(bank, AI_BANKS)
    if not path.is_file():
        return [f"{bank} bank: missing"]
    doc = load_json(path)
    data = {sid: {"status": e["status"], "questions": e["questions"],
                  **({"reasons": e["review_reasons"]} if e.get("review_reasons") else {})}
            for sid, e in doc["subcategories"].items()}
    return [f"{bank} bank: {p}" for p in validate_questions(data, bank, inp, question_context(inp))]


def restamp_banks(stages: list[tuple[str, bool, str]]) -> tuple[str, bool]:
    """When the gate finds everything current, set the AI banks' built_on to today (the two AI RMF banks and the
    External AI bank), as a CSF rebuild does: the bank age a client run checks then counts from the last time the bank
    was confirmed current. Nothing else in the files changes. `stages` is check_freshness.ai_stages(); returns
    (summary, failed)."""
    not_current = [f"{stage} ({text})" for stage, ok, text in stages if not ok]
    if not_current:
        return f"not re-stamped, not everything is current: {'; '.join(not_current)}", True
    today = date.today().isoformat()
    for path in [ai_bank_path(b, AI_BANKS) for b in AI_QUESTION_BANKS] + [AI_BANK_EXTERNAL]:
        doc = load_json(path)
        doc["built_on"] = today
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return f"all AI banks current: built_on set to {today}", False


def without_empty_needs(q: dict) -> dict:
    """A question as stored: an empty needs_areas is left out (it means every organisation with the question's roles),
    so the bank, the review sheet and a re-import agree on it."""
    return {k: v for k, v in q.items() if not (k == "needs_areas" and not v)}


def save_bank(bank: str, doc: dict, inp: dict) -> Path:
    """Write a bank whose entries changed: subcategories in the AI RMF's order, built today from the Playbook as parsed."""
    path = ai_bank_path(bank, AI_BANKS)
    AI_BANKS.mkdir(parents=True, exist_ok=True)
    doc["subcategories"] = {sid: doc["subcategories"][sid] for sid in inp["subs"] if sid in doc["subcategories"]}
    doc.pop("description", None)
    doc.pop("summary", None)
    doc.update({"built_on": date.today().isoformat(), "playbook_sha256_16": inp["core"]["source_sha256_16"]})
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
