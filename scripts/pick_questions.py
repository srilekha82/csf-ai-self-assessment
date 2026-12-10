"""
Picks this client's questions from the question banks, for one sheet (CSF, AI RMF or External AI), and lays them out
as the sheet's rows: one row per subcategory. Fixed rules, no agent: the questions were written and checked when the
banks were built, and the rows (core question, bullets, themes) were decided by a person.

Why:       the banks hold every question that could be asked. A client must get only the ones their intake calls
           for, in the same order every time, as one row per subcategory: one core question with what a full answer
           covers ("Cover in your answer") and the evidence to show.
Called by: /csf-questionnaire (step 4) with --framework csf, /ai-questionnaire (steps 2 and 4) with --framework ai and
           --framework external
Input:     csf: <run_dir>/csf_intake_<org>.json and csf_scope.json, the CSF bank of the client's sector,
                data/csf/scope_rules.json (the fallback wording), data/csf/csf2_core.json (the outcomes, categories and
                NIST's implementation examples), data/csf/category_impacts.json
           ai:  <run_dir>/ai_intake_<org>.json, the two AI RMF banks, data/ai/scope_rules.json and question_rules.json,
                data/ai/evidence_prompts.json, the AI area labels, data/ai/ai_rmf_core.json (the outcomes),
                data/ai/questionnaire_rows.json (the rows)
           external: the External AI bank, data/csf/csf2_core.json, data/ai/question_rules.json external_bank (how the
                CIS reference is written), data/ai/questionnaire_rows.json (the rows)
Output:    csf: <run_dir>/csf_questions_draft.json, csf_rows.json and csf_question_bank_used.json (a copy of the bank)
           ai:  <run_dir>/ai_questions_draft_<bank>.json, ai_rows.json, ai_question_bank_used_<bank>.json, and
                ai_scope.json (why each subcategory was picked or left out)
           external: <run_dir>/external_questions_draft.json, external_rows.json and external_question_bank_used.json

Usage: .venv/bin/python ./scripts/pick_questions.py <run_dir> --framework csf|ai|external

The drafts (*_questions_draft*.json) list every bank question picked, per subcategory: the record of what was asked
and why. The rows (*_rows.json) are what write_questionnaire.py writes, one per subcategory:
  {"row_id", "subcategories", "function", "label" (CSF category, AI area(s) or AI threat), "question", "bullets",
   "show" (the evidence to show), "impact" (the default impact if the client leaves it blank), "question_type",
   "confidence", "source", "cis_reference"}

CSF rules: every subcategory in scope is one row. The question is CSET's own CSF 2.0 question, word for word; the
other CSET questions of the sector's bank (ACET for finance, SSG IT for SaaS / cloud) are its bullets, word for word. A
subcategory with no bank question gets one generic question. Show is NIST's implementation examples. The question
type and the confidence (the LOW flag) are kept for the assessor.

AI rules: a question is picked when all three hold:
  role       it is for a role the organisation is asked as ("none" -> none; "unsure" -> none and consumer, but only
             none for the organisation-wide (foundation) questions; "both" -> consumer and producer; scope_rules.json
             client_roles and foundation_client_roles)
  producer   every producer detail it needs (built on an existing model, given to others) was answered yes
  AI area    (area questions) it covers one of the organisation's AI areas; (foundation questions with needs_areas)
             the organisation has one of those areas
The rows (questionnaire_rows.json): a bullet is shown when one of its bank questions passes these rules, with the
bullet's own roles in place of the question's for an organisation-wide bullet (a general bullet goes to users and
builders); a new bullet (no bank question) by its roles or areas. An area row tags each bullet with the client's areas
its questions cover, after the text; a row with themes groups them ("What goes in — ... [LLM input]; ... [Source data
(RAG)]") and leaves out a theme with none; a theme of one bullet shows the bullet only. A row that covers one client
area carries no tags (the Area column names it). An area row whose only client area is Shadow AI asks its
question_shadow_ai and shows its show_shadow_ai, if it has them. Organisation-wide rows ask the core question and
show the Show line for the client's role (uses, builds, both; "none" for an organisation with no AI or unsure, where
the row has one) and carry no tags. A joined subcategory (joined_into) is answered in its target's row. Every AI question is
full_discovery: it asks about AI, so certifications change nothing. ai_intake_<org>.json is checked first (exit 1,
nothing written, if it breaks a rule, e.g. after a hand edit):
  {"ai_in_use": "none" | "some" | "unsure", "role": "consumer" | "producer" | "both" | null,
   "producer": {"built_on_existing_model": bool, "given_to_others": bool} | null, "ai_areas": [AI area ids]}

External AI rules: every client gets every reviewed (status pass) subcategory of the External AI bank, whether it uses
AI or not (no intake filter), in CSF order: one row each, its short threat name in the AI threat column, the bank's
impact as the default. The others are counted in the summary line, not asked. CIS reference: the CIS safeguard ids
and companion guide names (no CIS text).
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREAS, AI_AREA_LABELS, AI_BANK_EXTERNAL, AI_CORE, AI_EVIDENCE_PROMPTS, AI_FUNCTION_ORDER,  # noqa: E402
                    AI_QUESTION_BANKS, AI_QUESTION_RULES, AI_QUESTIONNAIRE_ROWS, AI_SCOPE_RULES, CSF_CATEGORY_IMPACTS,
                    CSF_CORE, CSF_FUNCTION_ORDER, SCOPE_RULES, ai_bank_path, bank_path, load_csf_intake, run_file)
from ai_bank_common import core_subcategories  # noqa: E402
import audit  # noqa: E402


# ── shared ──────────────────────────────────────────────────────────────────

def draft_entry(sid: str, function: str, outcome: str, qtype: str, questions: list, evidence: str, flag: str,
                **extra) -> dict:
    """One subcategory of a draft, in the shape write_questionnaire.py reads."""
    return {"subcategory_id": sid, **extra, "function": function, "outcome": outcome, "question_type": qtype,
            "questions": questions, "evidence_prompt": evidence, "confidence_flag": flag}


def row(row_id: str, subcategories: list, function: str, label: str, question: str, bullets: list, show: str,
        impact: list, qtype: str, confidence: str, source: str = "", cis_reference: str = "") -> dict:
    """One row of a question sheet, in the shape write_questionnaire.py reads."""
    return {"row_id": row_id, "subcategories": subcategories, "function": function, "label": label,
            "question": question, "bullets": bullets, "show": show, "impact": impact, "question_type": qtype,
            "confidence": confidence, "source": source, "cis_reference": cis_reference}


def write_rows(out: Path, rows: list) -> Path:
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    return out


def write_draft(run_dir: Path, draft: Path, entries: list, bank_file: Path, used: Path) -> list[Path]:
    """The draft and a copy of the bank it was picked from (so the run can be read back later)."""
    draft.write_text(json.dumps(entries, indent=2, ensure_ascii=False))
    shutil.copy2(bank_file, used)
    return [draft, used]


# ── CSF: one row per subcategory, CSET's questions word for word ──────────

def csf_evidence_prompt(subcategory: dict, frames: dict) -> str:
    """NIST's implementation examples for the subcategory, word for word, one per line; the fixed fallback if none."""
    return "\n".join(subcategory.get("implementation_examples") or []) or frames["fallback_evidence"]


def csf_category(sub: dict) -> str:
    """'Protect › Data Security': the function and category names, without their codes."""
    if not sub:
        return ""
    return f"{sub['function_text'].split(' (')[0].title()} › {sub['category_text'].split(' (')[0]}"


def pick_csf(run_dir: Path, ev) -> tuple[list, list, str]:
    intake = load_csf_intake(run_dir)
    bank_file = bank_path(intake["sector"])
    if not bank_file.is_file():
        ev.fail(f"[pick_questions] ERROR: {bank_file} not found. Run /build-csf-bank first.")
    rules = json.loads(SCOPE_RULES.read_text())
    impacts = json.loads(CSF_CATEGORY_IMPACTS.read_text())["categories"]
    bank = json.loads(bank_file.read_text())["questions"]
    core = {s["subcategory_id"]: s for s in json.loads(CSF_CORE.read_text())["subcategories"]}
    outcomes = {sid: s["subcategory_text"] for sid, s in core.items()}

    entries, rows, fallback, shown = [], [], 0, set()
    for scope in sorted(json.loads((run_file(run_dir, "csf_scope")).read_text()),
                        key=lambda x: (CSF_FUNCTION_ORDER.get(x["subcategory_id"].split(".")[0], 99), x["subcategory_id"])):
        sid, qtype = scope["subcategory_id"], scope["question_type"]
        selected = bank.get(sid, {}).get("candidates", [])
        if not selected:
            fallback += 1
            selected = [{"question_text": rules["frames"]["fallback_question"].format(outcome=outcomes.get(sid, sid)),
                         "cset_question_id": None}]
        questions = [{
            "question_text": c["question_text"],
            "source_reference": (f"CSET {c['cset_set']}: {c['cset_question_id']}" if c.get("cset_set")
                                 else f"CSET: {c['cset_question_id']}" if c.get("cset_question_id")
                                 else "NIST CSF 2.0"),
            "cset_question_id": c.get("cset_question_id"),
        } for c in selected]
        # the confidence level only, for the assessor
        flag = ("LOW — assessor verification required" if scope.get("confidence") == "low"
                else "High" if scope.get("confidence") == "high" else "")
        # a sector question CSET maps to several subcategories is shown once, under the first (CSF order)
        details = [q["question_text"] for q in questions[1:] if q["question_text"] not in shown]
        shown.update(details)
        evidence = csf_evidence_prompt(core.get(sid, {}), rules["frames"])
        entries.append(draft_entry(sid, sid.split(".")[0], outcomes.get(sid, ""), qtype, questions, evidence, flag))
        rows.append(row(sid, [sid], sid.split(".")[0], csf_category(core.get(sid)), questions[0]["question_text"],
                        details,
                        "; ".join(e.split(": ", 1)[-1] for e in evidence.split("\n")),
                        impacts.get(sid.split("-")[0], []), qtype, flag,
                        "; ".join(q["source_reference"] for q in questions)))
    key = lambda e: (CSF_FUNCTION_ORDER.get(e["function"], 99), e["subcategory_id"] if "subcategory_id" in e  # noqa: E731
                     else e["row_id"])
    entries.sort(key=key)
    rows.sort(key=key)

    outputs = write_draft(run_dir, run_file(run_dir, "csf_questions_draft"), entries, bank_file,
                          run_file(run_dir, "csf_question_bank_used"))
    outputs.append(write_rows(run_file(run_dir, "csf_rows"), rows))
    by_type = {t: sum(1 for e in entries if e["question_type"] == t) for t in sorted({e["question_type"] for e in entries})}
    detail = (f"csf: {len(rows)} rows, {sum(len(e['questions']) for e in entries)} bank questions; "
              f"by type {by_type}; generic question (no bank match): {fallback}")
    return [run_file(run_dir, "csf_intake"), run_file(run_dir, "csf_scope"), bank_file, SCOPE_RULES, CSF_CORE,
            CSF_CATEGORY_IMPACTS], outputs, detail


# ── AI RMF: filter by role, producer details and AI areas ───────────────────

def ai_check_intake(p: dict, areas: list[str], qrules: dict) -> list[str]:
    if not isinstance(p, dict):
        return ["ai_intake_<org>.json must be a JSON object"]
    if p.get("ai_in_use") not in ("none", "some", "unsure"):
        return ["ai_in_use must be none, some or unsure"]
    errors = []
    role = p.get("role")
    if p["ai_in_use"] == "some" and role not in ("consumer", "producer", "both"):
        errors.append("role must be consumer, producer or both when AI is in use")
    if p["ai_in_use"] != "some" and role is not None:
        errors.append("role is asked only when AI is in use")
    flags = list(qrules["producer_flags"])
    prod = p.get("producer")
    if role in ("producer", "both"):
        if not isinstance(prod, dict) or set(prod) != set(flags) or not all(isinstance(v, bool) for v in prod.values()):
            errors.append(f"producer must be an object of booleans with exactly {flags} for a producer")
    elif prod is not None:
        errors.append("producer is only given for role producer or both")
    got = p.get("ai_areas")
    if not isinstance(got, list) or not set(got) <= set(areas):
        errors.append(f"ai_areas must be a list from {areas}")
    return errors


def ai_client_roles(p: dict, rules: dict, bank: str | None = None) -> list[str]:
    """The question roles a client is asked as (scope_rules.json client_roles); for the foundation bank,
    foundation_client_roles overrides them (unsure is asked as an organisation with no AI)."""
    key = p["role"] if p["ai_in_use"] == "some" else p["ai_in_use"]
    if bank == "foundation" and key in rules.get("foundation_client_roles", {}):
        return rules["foundation_client_roles"][key]
    return rules["client_roles"][key]


def ai_questions_for(bank: str, rec: dict, roles: list, flags: list, areas: list) -> list[tuple[dict, list[str]]]:
    """(question, the client's rows it covers) for every question of one bank entry the client gets."""
    out = []
    for q in rec["questions"]:
        if not set(q["roles"]) & set(roles) or not set(q["producer_flags"]) <= set(flags):
            continue
        rows = [r for r in q.get("rows", []) if rec["rows"][r]["area"] in areas] if bank == "areas" else []
        if bank == "areas" and not rows:
            continue
        if q.get("needs_areas") and not set(q["needs_areas"]) & set(areas):   # foundation: only for these uses of AI
            continue
        out.append((q, rows))
    return out


def ai_evidence_prompt(bank: str, rec: dict, rows: list, evidence: dict, impact_order: list,
                       area_impacts: dict) -> str:
    """A question with no evidence line of its own: the lines for the impacts of the areas it is asked for."""
    if bank == "foundation":
        return evidence["foundation"]
    impacts = {i for r in rows for i in area_impacts[rec["rows"][r]["area"]]}
    return " ".join(evidence["by_impact"][i] for i in impact_order if i in impacts) or evidence["default"]


def ai_entry(bank: str, sid: str, rec: dict, picked: list, outcome: str, names: dict, rules: dict, evidence: dict,
             impact_order: list, area_impacts: dict) -> dict:
    questions = []
    for q, rows in picked:
        client_areas = [names[rec["rows"][r]["area"]] for r in rows]
        impacts = {i for r in rows for i in area_impacts[rec["rows"][r]["area"]]}
        questions.append({
            "question_text": q["question_text"],
            "source_reference": "AI RMF Playbook: " + "; ".join(q["playbook_refs"]),
            "cis_refs": q["cis_refs"],
            "applies_to": (rules["foundation_label"] if bank == "foundation" else
                           rules["covers_note"].format(areas="; ".join(client_areas)) if len(q["rows"]) > 1
                           else client_areas[0]),
            "impact": [i for i in impact_order if i in impacts],
            "rows": rows,
            "evidence_prompt": q.get("evidence_prompt") or ai_evidence_prompt(bank, rec, rows, evidence, impact_order,
                                                                                area_impacts),
        })
    flag = rules["review_flag"] if rec["status"] == "needs_human_review" else ""
    return draft_entry(sid, sid.split()[0], outcome, rules["default_type"], questions,
                       questions[0]["evidence_prompt"], flag, bank=bank)


def ai_bullet(bank: str, rec: dict, bullet: dict, roles: list, flags: list, areas: list) -> tuple[bool, set]:
    """(shown?, the client's areas it covers) for one bullet of questionnaire_rows.json. Shown when one of its bank
    questions passes the client's filter, with the bullet's own roles in place of the question's when it has some;
    a new bullet (no bank question) by its roles (organisation-wide) or areas (area row)."""
    if not bullet["from"]:
        if "areas" in bullet:
            mine = set(bullet["areas"]) & set(areas)
            return bool(mine), mine
        return bool(set(bullet.get("roles", [])) & set(roles)), set()
    shown, covered = False, set()
    for n in bullet["from"]:
        q = rec["questions"][n - 1]
        q = {**q, "roles": bullet["roles"]} if "roles" in bullet else q
        for _, rows in ai_questions_for(bank, {"questions": [q], "rows": rec.get("rows", {})}, roles, flags, areas):
            shown = True
            covered |= {rec["rows"][r]["area"] for r in rows}
    return shown, covered


def ai_row_key(profile: dict, spec: dict) -> str:
    """Which core question (and Show line) of an organisation-wide row the client gets: its role when it uses AI;
    "none" for an organisation with no AI, or unsure, when the row has one; else as a user ("consumer")."""
    if profile["ai_in_use"] == "some":
        return profile["role"]
    q = spec.get("question")
    return "none" if spec.get("bank") == "foundation" and isinstance(q, dict) and "none" in q else "consumer"


def ai_rows(profile: dict, rules: dict, banks: dict, layout: dict, names: dict, area_impacts: dict,
            impact_order: list, order: list) -> list[dict]:
    """The AI RMF sheet's rows for this client (questionnaire_rows.json), one per subcategory or joined pair. A bank
    subcategory the layout does not have (a bank rebuilt since; tests/check_data.py fails on it) still gets a row:
    its first picked question as the question, the others as bullets, so nothing picked is lost."""
    flags = [f for f, v in (profile.get("producer") or {}).items() if v]
    roles = {b: ai_client_roles(profile, rules, b) for b in banks}
    tags = lambda covered: ", ".join(sorted(names[a] for a in covered))  # noqa: E731
    layout = {s: v for s, v in layout.items() if s in banks.get(v["bank"], {})}
    out = []
    for target, spec in layout.items():
        if "joined_into" in spec:
            continue
        subs = [target] + [s for s, v in layout.items() if v.get("joined_into") == target]
        seen = {}
        for s in subs:
            b, rec = layout[s]["bank"], banks[layout[s]["bank"]][s]
            for i, bullet in enumerate(layout[s]["bullets"], 1):
                seen[(s, i)] = ai_bullet(b, rec, bullet, roles[b], flags, profile["ai_areas"])
        text = lambda s, i: layout[s]["bullets"][i - 1]["text"]  # noqa: E731
        covered = {a for shown, areas in seen.values() if shown for a in areas}
        tag = lambda areas: f" [{tags(areas)}]" if areas and len(covered) > 1 else ""  # noqa: E731
        lines = []
        if "themes" in spec:
            for theme in spec["themes"]:
                items = [(s, i) for s, i in theme["bullets"] if seen[(s, i)][0]]
                if not items:
                    continue
                if len(theme["bullets"]) == 1:      # a theme of one bullet: the bullet says it
                    t = text(*items[0])
                    lines.append(t[:1].upper() + t[1:] + tag(seen[items[0]][1]))
                else:
                    lines.append(f"{theme['title']} — " + "; ".join(text(*it) + tag(seen[it][1]) for it in items))
        else:
            lines = [text(s, i) + tag(areas) for (s, i), (shown, areas) in seen.items() if shown]
        if not lines:
            continue
        area_row = spec["bank"] == "areas"
        key = ai_row_key(profile, spec)
        question = spec["question"][key] if isinstance(spec["question"], dict) else spec["question"]
        show = spec["show"][key] if isinstance(spec["show"], dict) else spec["show"]
        if area_row and covered == {"invisible_usage"}:     # the row reaches the client only through Shadow AI
            question, show = spec.get("question_shadow_ai", question), spec.get("show_shadow_ai", show)
        recs = [banks[layout[s]["bank"]][s] for s in subs]
        picked = [q for r, s in zip(recs, subs) for q, _ in ai_questions_for(layout[s]["bank"], r, roles[layout[s]["bank"]],
                                                                               flags, profile["ai_areas"])]
        imp = {i for a in covered for i in area_impacts[a]} if area_row else set(impact_order)
        out.append(row(target + "".join(" + " + s.split(" ", 1)[1] for s in subs[1:]), subs, target.split()[0],
                       tags(covered) if area_row else rules["foundation_label"], question, lines, show,
                       [i for i in impact_order if i in imp], rules["default_type"],
                       rules["review_flag"] if any(r["status"] == "needs_human_review" for r in recs) else "",
                       "AI RMF Playbook: " + "; ".join(dict.fromkeys(ref for q in picked for ref in q["playbook_refs"])),
                       ", ".join(dict.fromkeys(c for q in picked for c in q["cis_refs"]))))
    for b, subcategories in banks.items():
        for sid, rec in subcategories.items():
            picked = ai_questions_for(b, rec, roles[b], flags, profile["ai_areas"]) if sid not in layout else []
            if not picked:
                continue
            covered = [{rec["rows"][r]["area"] for r in rows} for _, rows in picked]
            union = set().union(*covered)
            out.append(row(sid, [sid], sid.split()[0], tags(union) if b == "areas" else rules["foundation_label"],
                           picked[0][0]["question_text"],
                           [q["question_text"] + (f" [{tags(c)}]" if c and len(union) > 1 else "")
                            for (q, _), c in zip(picked[1:], covered[1:])],
                           picked[0][0].get("evidence_prompt", ""),
                           [i for i in impact_order if i in ({i for a in union for i in area_impacts[a]} if b == "areas"
                                                                else set(impact_order))],
                           rules["default_type"], rules["review_flag"] if rec["status"] == "needs_human_review" else "",
                           "AI RMF Playbook: " + "; ".join(r for q, _ in picked for r in q["playbook_refs"]),
                           ", ".join(dict.fromkeys(c for q, _ in picked for c in q["cis_refs"]))))
    out.sort(key=lambda r: (AI_FUNCTION_ORDER.get(r["function"], 99), order.index(r["subcategories"][0])))
    return out


def pick_ai(run_dir: Path, ev) -> tuple[list, list, str]:
    usage_path = run_file(run_dir, "ai_intake")
    inputs = [usage_path, AI_SCOPE_RULES, AI_QUESTION_RULES, AI_EVIDENCE_PROMPTS, AI_AREAS, AI_AREA_LABELS, AI_CORE]
    for p in inputs:
        if not p.is_file():
            ev.fail(f"[pick_questions] ERROR: {p} not found" + (
                " (run the intake first)" if p == usage_path else
                " (run parse_ai_rmf_sources.py)" if p == AI_CORE else ""), inputs)
    rules = json.loads(AI_SCOPE_RULES.read_text())
    qrules = json.loads(AI_QUESTION_RULES.read_text())
    evidence = json.loads(AI_EVIDENCE_PROMPTS.read_text())
    labels = json.loads(AI_AREA_LABELS.read_text())["short_labels"]
    ai_areas = json.loads(AI_AREAS.read_text())["ai_areas"]
    names = {a["id"]: labels.get(a["id"]) for a in ai_areas}
    area_impacts = {a["id"]: a["impact"] for a in ai_areas}
    if not all(names.values()):
        ev.fail(f"[pick_questions] ERROR: {AI_AREA_LABELS} has no label for "
                f"{', '.join(a for a, n in names.items() if not n)}", inputs)
    outcomes = {s["subcategory_id"]: s["outcome"] for s in core_subcategories(json.loads(AI_CORE.read_text()))}
    profile = json.loads(usage_path.read_text())
    errors = ai_check_intake(profile, list(names), qrules)
    if errors:
        ev.reject(errors, usage_path.name, inputs)

    roles = ai_client_roles(profile, rules)
    flags = [f for f, v in (profile.get("producer") or {}).items() if v]
    scope, outputs, summary, banks = {}, [], [], {}
    for bank in AI_QUESTION_BANKS:
        bank_file = ai_bank_path(bank)
        if not bank_file.is_file():
            ev.fail(f"[pick_questions] ERROR: {bank_file} not found. Run /build-ai-bank first.", inputs)
        inputs.append(bank_file)
        entries, scope[bank] = [], []
        banks[bank] = json.loads(bank_file.read_text())["subcategories"]
        for sid, rec in banks[bank].items():
            picked = ai_questions_for(bank, rec, ai_client_roles(profile, rules, bank), flags, profile["ai_areas"])
            covered = sorted({rec["rows"][r]["area"] for _, rows in picked for r in rows})
            reason = rules["reason"].format(roles=", ".join(ai_client_roles(profile, rules, bank)),
                                            areas=f"; areas {', '.join(names[a] for a in covered)}" if covered else "")
            scope[bank].append({"subcategory_id": sid, "questions": len(picked), "reason": reason if picked else
                                "No question of this subcategory applies to the client's role, flags or AI areas"})
            if picked:
                entries.append(ai_entry(bank, sid, rec, picked, outcomes[sid], names, rules, evidence,
                                        list(qrules["impacts"]), area_impacts))
        entries.sort(key=lambda e: (AI_FUNCTION_ORDER.get(e["function"], 99),
                                    list(outcomes).index(e["subcategory_id"])))
        outputs += write_draft(run_dir, run_file(run_dir, "ai_questions_draft", bank=bank), entries, bank_file,
                               run_file(run_dir, "ai_question_bank_used", bank=bank))
        summary.append(f"{bank}: {len(entries)} subcategories, {sum(len(e['questions']) for e in entries)} questions")

    if not AI_QUESTIONNAIRE_ROWS.is_file():
        ev.fail(f"[pick_questions] ERROR: {AI_QUESTIONNAIRE_ROWS} not found", inputs)
    inputs.append(AI_QUESTIONNAIRE_ROWS)
    rows = ai_rows(profile, rules, banks, json.loads(AI_QUESTIONNAIRE_ROWS.read_text())["ai_rmf"], names, area_impacts,
                   list(qrules["impacts"]), list(outcomes))
    outputs.append(write_rows(run_file(run_dir, "ai_rows"), rows))
    summary.append(f"{len(rows)} rows")
    scope_path = run_file(run_dir, "ai_scope")
    scope_path.write_text(json.dumps({
        "ai_in_use": profile["ai_in_use"], "role": profile.get("role"), "roles_asked_as": roles,
        "foundation_roles_asked_as": ai_client_roles(profile, rules, "foundation"),
        "producer_flags": flags, "ai_areas": profile["ai_areas"],
        "usage_note": rules["usage_notes"][profile["ai_in_use"]].format(
            role=profile.get("role"), areas=", ".join(names[a] for a in profile["ai_areas"])),
        "banks": scope}, indent=2, ensure_ascii=False))
    detail = f"ai: ai_in_use={profile['ai_in_use']}; roles {', '.join(roles)}; " + "; ".join(summary)
    return inputs, [scope_path, *outputs], detail


# ── External AI: every question, for every client ─────────────────────────

def pick_external(run_dir: Path, ev) -> tuple[list, list, str]:
    import ai_external as X
    inputs = [AI_BANK_EXTERNAL, CSF_CORE, SCOPE_RULES, AI_QUESTION_RULES, AI_QUESTIONNAIRE_ROWS]
    if not AI_BANK_EXTERNAL.is_file():
        ev.fail(f"[pick_questions] ERROR: {AI_BANK_EXTERNAL} not found. Run /build-ai-bank first.", inputs)
    r, frames = X.rules(), json.loads(SCOPE_RULES.read_text())["frames"]
    core = {s["subcategory_id"]: s for s in json.loads(CSF_CORE.read_text())["subcategories"]}
    layout = json.loads(AI_QUESTIONNAIRE_ROWS.read_text())["external"]
    entries, rows, not_asked = [], [], []
    for sid, e in json.loads(AI_BANK_EXTERNAL.read_text())["subcategories"].items():
        if not e.get("questions") or e.get("status") != "pass":
            not_asked.append(sid)
            continue
        cis = X.cis_reference(e["cis_refs"], r)
        questions = [{"question_text": q["question_text"], "source_reference": "", "cis_reference": cis,
                      **({"evidence_prompt": q["evidence_prompt"]} if q.get("evidence_prompt") else {})}
                     for q in e["questions"]]
        entries.append(draft_entry(sid, sid.split(".")[0], core[sid]["subcategory_text"], "full_discovery", questions,
                                   csf_evidence_prompt(core[sid], frames), "", threat=e["threat"], impact=e["impact"]))
        spec = layout.get(sid) or {   # not in the layout yet (tests/check_data.py fails on it): the bank's questions
            "short_name": sid, "question": questions[0]["question_text"], "show": questions[0].get("evidence_prompt", ""),
            "bullets": [{"text": q["question_text"]} for q in questions[1:]]}
        rows.append({**row(sid, [sid], sid.split(".")[0], spec["short_name"], spec["question"],
                           [b["text"] for b in spec["bullets"]], spec["show"], e["impact"], "full_discovery", "",
                           "External AI bank", cis), "threat": e["threat"]})
    entries.sort(key=lambda e: (CSF_FUNCTION_ORDER.get(e["function"], 99), e["subcategory_id"]))
    rows.sort(key=lambda e: (CSF_FUNCTION_ORDER.get(e["function"], 99), e["row_id"]))
    outputs = write_draft(run_dir, run_file(run_dir, "external_questions_draft"), entries, AI_BANK_EXTERNAL,
                          run_file(run_dir, "external_question_bank_used"))
    outputs.append(write_rows(run_file(run_dir, "external_rows"), rows))
    detail = (f"external: {len(entries)} subcategories, {sum(len(e['questions']) for e in entries)} questions; "
              f"not asked (no questions yet, or needs human review): {len(not_asked)}")
    return inputs, outputs, detail


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir")
    parser.add_argument("--framework", choices=["csf", "ai", "external"], required=True)
    args = parser.parse_args()
    run_dir = Path(args.run_dir)
    ev = audit.begin(audit.run_log(run_dir), "pick_questions", {"framework": args.framework})
    inputs, outputs, detail = {"csf": pick_csf, "ai": pick_ai, "external": pick_external}[args.framework](run_dir, ev)
    print(f"[pick_questions] {detail} → {run_dir}", file=sys.stderr)
    ev.finish(inputs=inputs, outputs=outputs, detail=detail)


if __name__ == "__main__":
    main()
