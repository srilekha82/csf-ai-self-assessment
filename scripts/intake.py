"""
The intake: asks about the organisation as numbered menus and saves the answers in a new run folder.

Why:       every later step needs the same facts about the organisation. Asked once, as numbered choices a script turns
           into values, no step asks again or reads the answers differently, and an answer outside the menus is caught
           before anything is built.
Called by: /generate-questions (step 1)
Input:     your answers, typed as menu numbers
Output:    runs/<Org>_<date>/csf_intake_<Org>.json (organisation, date, sector, certifications, the kinds of data held,
           business criticality, harm to people, what others rely on it for, physical equipment) and
           ai_intake_<Org>.json (how it uses AI, and whether it accounts for AI's energy use)

Usage: .venv/bin/python ./scripts/intake.py menu [KEY]
       .venv/bin/python ./scripts/intake.py write --org NAME --sector N --certs "N N" --data-sensitivity "N N"
              --business-criticality N --people-harm N --supplier-reliance "N N" --physical-equipment N
              [--regulated-check 1] --ai-in-use N [--role N [--built-on-existing-model N --given-to-others N] --ai-usage "N N"
              --ai-components "N N"] --ai-energy N [--date YYYY-MM-DD] [--runs-dir DIR] [--replace]

  menu    prints the menus (from data/common/intake_options.json), or one of them. Ask one question at a time.
  write   turns the typed numbers into values and writes runs/<Org>_<date>/:
            csf_intake_<Org>.json  organisation, date, sector, certifications (the CSF sheet is picked from these), the
                             kinds of data held, the shortest recovery time committed to, whether a failure can harm
                             people outside, what other organisations rely on it for, and whether its systems control
                             physical equipment (for the Stage 2 prefill and the priority of findings, score.py and
                             priority.py; they change no question)
            ai_intake_<Org>.json   how the organisation uses AI: AI in use, role, producer details, the usage and
                             component answers, AI areas (the AI RMF sheet is picked from these; the answers also meet
                             the exposure rules' conditions), and whether it accounts for AI's energy use (recorded only)

Asked only when AI is in use (option 2): build / use / both; for builders the two producer details; then "How do you
use AI?" and "What does your AI include?" (these give the AI areas; some areas are added automatically). Answers given
when not asked are refused.

Checks (intake_options.json checks): a question asked only when an answer looks unlikely (a finance or healthcare
organisation that did not pick regulated data); its one answer, 1, confirms the answers; otherwise the user answers the
named question again.

Exit 1, writing nothing, if the date or a number is not valid, a one-choice question gets several, an option marked
alone is combined with another, two options of a one_of group are picked, a check that applies is not confirmed (or one
that does not apply is answered), or the run folder already has an intake (--replace overwrites it; the folder's later files are
then out of date).
"""

import argparse
import json
import re
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREAS, AI_SCOPE_RULES, INTAKE_CHECKS, INTAKE_QUESTIONS, RUN_FILES, RUNS, org_slug,  # noqa: E402
                    run_file)
import audit  # noqa: E402

BY_KEY = {q["key"]: q for q in INTAKE_QUESTIONS}


def applies(q: dict, values: dict) -> bool:
    """A question is asked unless its ask_if names an answer the user did not give (a list: any of those answers)."""
    return all(values.get(k) in v if isinstance(v, list) else values.get(k) == v for k, v in q.get("ask_if", {}).items())


def print_menu(q: dict) -> None:
    def numbers(k, v):
        opts = [o["value"] for o in BY_KEY[k]["options"]]
        return " or ".join(str(opts.index(x) + 1) for x in (v if isinstance(v, list) else [v]))
    note = "".join(f"  (ask only if {k} is option {numbers(k, v)})" for k, v in q.get("ask_if", {}).items())
    print(f"{q['key']}: {q['prompt']}{note}")
    for i, o in enumerate(q["options"], 1):
        print(f"  {i}. {o['label']}")


def pick(q: dict, text: str) -> tuple[list, list[str]]:
    """(values chosen, problems) for the numbers typed against one menu."""
    tokens = [t for t in re.split(r"[\s,]+", (text or "").strip()) if t]
    if not tokens and q.get("optional"):
        return [], []
    if not tokens:
        return [], [f"{q['key']}: no answer given"]
    errors, chosen = [], []
    for t in tokens:
        if not t.isdigit() or not 1 <= int(t) <= len(q["options"]):
            errors.append(f"{q['key']}: {t!r} is not a number on the menu (1 to {len(q['options'])})")
        elif q["options"][int(t) - 1]["value"] not in chosen:
            chosen.append(q["options"][int(t) - 1]["value"])
    if not q["multi"] and len(chosen) > 1:
        errors.append(f"{q['key']}: pick one option")
    alone = [o["label"] for o in q["options"] if o.get("alone") and o["value"] in chosen]
    if alone and len(chosen) > 1:
        errors.append(f"{q['key']}: '{alone[0]}' cannot be combined with another option")
    labels = {o["value"]: o["label"] for o in q["options"]}
    for group in q.get("one_of", []):
        both = [labels[v] for v in group if v in chosen]
        if len(both) > 1:
            errors.append(f"{q['key']}: pick at most one of " + " / ".join(f"'{x}'" for x in both))
    return chosen, errors


def check_applies(c: dict, values: dict) -> bool:
    """A check is asked when every answer in its `when` is given (a list: any of those) and its `unless` is not (a
    pick-all answer: not among those picked)."""
    def given(k, v):
        have = values.get(k)
        wanted = v if isinstance(v, list) else [v]
        return any(x in have for x in wanted) if isinstance(have, list) else have in wanted
    return all(given(k, v) for k, v in c["when"].items()) and not any(given(k, v) for k, v in c["unless"].items())


def print_check(c: dict) -> None:
    print(f"{c['key']}: {c['prompt']}  (ask only if: {c['when']}, unless {c['unless']})")
    print(f"  1. {c['confirm']}   (otherwise: {c['otherwise']})")


def run_folder_name(org: str, day: str) -> str:
    return f"{org_slug(org)}_{day}"


def ai_areas(gate: str, role: str | None, usage: list, components: list, rules: dict, order: list) -> list[str]:
    """The client's AI areas, in ai_areas.json order: the ones ticked, plus the automatic ones (ai_area_rules)."""
    r = rules["ai_area_rules"]
    got = set(r["always"])
    if gate != "none":
        got |= set(r["any_ai"]) | set(r["role"].get(role, [])) | set(usage) | set(components)
        for area, adds in r["with"].items():
            if area in got:
                got |= set(adds)
    return [a for a in order if a in got]


def write(args) -> None:
    errors, values = [], {}
    if not re.search(r"[A-Za-z0-9]", args.org):
        errors.append("org: a name with at least one letter or digit is needed")
    try:
        if date.fromisoformat(args.date).isoformat() != args.date:
            raise ValueError
    except ValueError:
        errors.append(f"date: must be written YYYY-MM-DD, got {args.date!r}")
    for q in INTAKE_QUESTIONS:
        given = getattr(args, q["key"])
        if not applies(q, values):
            if given:
                errors.append(f"{q['key']}: not asked unless {q['ask_if']}; leave it out")
            continue
        chosen, errs = pick(q, given)
        errors += errs
        values[q["key"]] = chosen if q["multi"] else (chosen[0] if chosen else None)
    for c in INTAKE_CHECKS:
        given = (getattr(args, c["key"], None) or "").strip()
        if not check_applies(c, values):
            if given:
                errors.append(f"{c['key']}: not asked for these answers; leave it out")
        elif given != "1":
            errors.append(f"{c['key']}: {c['prompt']} Answer 1 ({c['confirm']}), or: {c['otherwise']}.")
    if errors:
        fail(errors)

    run_dir = Path(args.runs_dir) / run_folder_name(args.org, args.date)
    if run_file(run_dir, "csf_intake").is_file() and not args.replace:
        fail([f"{run_dir} already has an intake. Use --replace to overwrite it (every later file in that folder is then "
              "moved to superseded_<time>/: re-run /csf-questionnaire and /ai-questionnaire), or use another --date."])

    certs = [c for c in values["certs"] if c != "none"]
    gate, role = values["ai_in_use"], values.get("role")
    order = [a["id"] for a in json.loads(AI_AREAS.read_text(encoding="utf-8"))["ai_areas"]]
    areas = ai_areas(gate, role, values.get("ai_usage", []), values.get("ai_components", []),
                     json.loads(AI_SCOPE_RULES.read_text(encoding="utf-8")), order)
    csf = {"org": args.org.strip(), "date": args.date, "sector": values["sector"], "certs": certs,
           **{k: values.get(k) for k in ("data_sensitivity", "business_criticality", "people_harm",
                                         "supplier_reliance", "physical_equipment")}}
    ai = {"ai_in_use": gate, "role": role,
          "producer": ({k: values[k] for k in ("built_on_existing_model", "given_to_others")}
                       if role in ("producer", "both") else None),
          "ai_usage": values.get("ai_usage", []), "ai_components": values.get("ai_components", []),
          "ai_areas": areas, "ai_energy": values.get("ai_energy")}

    ev = audit.begin(audit.run_log(run_dir), "intake", {"org": args.org, "date": args.date})
    run_dir.mkdir(parents=True, exist_ok=True)
    moved = supersede(run_dir) if args.replace else None
    outputs = []
    for kind, doc in (("csf_intake", csf), ("ai_intake", ai)):
        run_file(run_dir, kind).write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        outputs.append(run_file(run_dir, kind))
    detail = f"{values['sector']}; certs {', '.join(certs) or 'none'}; AI {gate}: {', '.join(areas)}"
    if moved:
        detail += f"; the earlier files moved to {moved.name}/"
    print(f"[intake] {run_dir}: {detail} → {outputs[0].name}, {outputs[1].name}")
    ev.finish(outputs=outputs, detail=detail)


def supersede(run_dir: Path) -> Path | None:
    """Move every file a later step wrote (RUN_FILES, the intakes and the client's answers file aside) into
    superseded_<UTC time>/, so nothing made from the old intake is read with the new one. Returns the folder, or None."""
    keep = {"csf_intake", "ai_intake"}
    later = [p for k in RUN_FILES if k not in keep and "{bank}" not in RUN_FILES[k]
             for p in [run_file(run_dir, k)] if p.exists()]
    later += [p for p in run_dir.glob("*") if p.is_file() and any(
        p.match(RUN_FILES[k].format(org="*", bank="*")) for k in RUN_FILES if "{bank}" in RUN_FILES[k])]
    if not later:
        return None
    dest = run_dir / f"superseded_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    dest.mkdir()
    for p in dict.fromkeys(later):
        shutil.move(str(p), dest / p.name)
    return dest


def fail(problems: list[str]) -> None:
    audit.report_problems("intake", problems, "the answers")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    m = sub.add_parser("menu")
    m.add_argument("key", nargs="?", choices=[*BY_KEY, *(c["key"] for c in INTAKE_CHECKS)])
    w = sub.add_parser("write")
    w.add_argument("--org", required=True, help="organisation name (free text)")
    for q in INTAKE_QUESTIONS:
        w.add_argument(f"--{q['key'].replace('_', '-')}", dest=q["key"], help=q["prompt"])
    for c in INTAKE_CHECKS:
        w.add_argument(f"--{c['key'].replace('_', '-')}", dest=c["key"], help=c["prompt"])
    w.add_argument("--date", default=date.today().isoformat(), help="run date (default: today)")
    w.add_argument("--runs-dir", default=str(RUNS))
    w.add_argument("--replace", action="store_true", help="overwrite the intake of an existing run folder")
    args = parser.parse_args()

    if args.mode == "menu":
        for q in ([BY_KEY[args.key]] if args.key in BY_KEY else [] if args.key else INTAKE_QUESTIONS):
            print_menu(q)
        for c in INTAKE_CHECKS:
            if not args.key or args.key == c["key"]:
                print_check(c)
    else:
        write(args)


if __name__ == "__main__":
    main()
