"""
The prefill questions: six numbered "Do you..." questions (policy, accountability, risk, protection, incidents, data
into AI), asked of every organisation after the intake and saved in the run folder for the Stage 2 prefill.

Why:       the prefill gives CSF, AI RMF and External AI rows a short nudge from the client's own answers. Each
           question asks about security and adds the AI part (AI is CSF plus a wider attack surface, more speed and
           more analysis of data), so one small set serves every organisation. Asked as numbered choices a script
           turns into values, like the intake, so no step reads the answers differently.
Called by: /prefill-questions (from /prefill), or from the shell
Input:     <run_dir>/ai_intake_<Org>.json (AI in use and role, written by intake.py); the questions
           (data/common/prefill_rules.json questions); your answers, typed as menu numbers
Output:    <run_dir>/prefill_answers_<Org>.json: {"asked_as": "use" | "build" | "no_ai", "answers": {policy,
           accountability, risk, protection, incidents, data_into_ai}}

Usage: .venv/bin/python ./scripts/prefill_questions.py menu <run_dir> [KEY]
       .venv/bin/python ./scripts/prefill_questions.py write <run_dir> --policy N --accountability N --risk N
              --protection N --incidents N --data-into-ai N [--replace]

  menu    prints the questions, or one of them, worded for the organisation; then the write line to run. Ask one
          question at a time.
  write   turns the typed numbers into values and writes prefill_answers_<Org>.json.

Wording: AI in use with role build or both gets prompt_build / label_build; AI in use none or unsure gets
prompt_no_ai / label_no_ai (staff use of AI tools); otherwise prompt / label. Exit 1, writing nothing, if the run has
no intake, a number is not on the menu, or the run folder already has answers (--replace overwrites them).
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import PREFILL_RULES, run_file  # noqa: E402
from intake import pick, print_menu  # noqa: E402
import audit  # noqa: E402

QUESTIONS = json.loads(PREFILL_RULES.read_text())["questions"]
KEYS = [q["key"] for q in QUESTIONS]


def worded(q: dict, group: str) -> dict:
    """The question as the organisation is asked it: the group's wording of the prompt and options where there is one."""
    suffix = {"build": "_build", "no_ai": "_no_ai"}.get(group)
    pick_text = (lambda d, k: d.get(k + suffix, d[k])) if suffix else (lambda d, k: d[k])
    return {**q, "prompt": pick_text(q, "prompt"),
            "options": [{**o, "label": pick_text(o, "label")} for o in q["options"]]}


def group_of(run_dir: Path) -> str:
    """"build", "use" or "no_ai" (AI in use none or unsure) from the run's AI intake."""
    path = run_file(run_dir, "ai_intake")
    if not path.is_file():
        fail([f"{path} not found. Run scripts/intake.py first (it records AI in use and the role)."])
    ai = json.loads(path.read_text())
    if ai.get("ai_in_use") != "some":
        return "no_ai"
    return "build" if ai.get("role") in ("producer", "both") else "use"


def write(run_dir: Path, args, group: str) -> None:
    errors, answers = [], {}
    for q in QUESTIONS:
        chosen, errs = pick(q, getattr(args, q["key"]))
        errors += errs
        answers[q["key"]] = chosen[0] if chosen else None
    out = run_file(run_dir, "prefill_answers")
    if out.is_file() and not args.replace:
        errors.append(f"{out} already exists. Use --replace to overwrite it.")
    if errors:
        fail(errors)
    ev = audit.begin(audit.run_log(run_dir), "prefill_questions", {"run_dir": str(run_dir)})
    out.write_text(json.dumps({"asked_as": group, "answers": answers}, indent=2, ensure_ascii=False))
    detail = ", ".join(f"{k} {v}" for k, v in answers.items())
    ev.finish(outputs=[out], detail=detail)
    print(f"[prefill_questions] {detail} → {out}")


def fail(problems: list[str]) -> None:
    audit.report_problems("prefill_questions", problems, "the answers")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Ask the six prefill questions (every organisation) and save the answers for the prefill.")
    sub = parser.add_subparsers(dest="mode", required=True)
    m = sub.add_parser("menu", help="print the numbered questions, worded for the organisation")
    m.add_argument("run_dir", help="the run folder, runs/<Org>_<date>")
    m.add_argument("key", nargs="?", choices=KEYS, help="print only this question")
    w = sub.add_parser("write", help="save the answers, given as menu numbers")
    w.add_argument("run_dir", help="the run folder, runs/<Org>_<date>")
    for q in QUESTIONS:
        w.add_argument(f"--{q['key'].replace('_', '-')}", dest=q["key"], required=True, help=q["prompt"])
    w.add_argument("--replace", action="store_true", help="overwrite the run's answers")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    group = group_of(run_dir)
    if args.mode == "menu":
        for q in QUESTIONS:
            if args.key in (None, q["key"]):
                print_menu(worded(q, group))
        if args.key is None:
            flags = " ".join(f"--{k.replace('_', '-')} N" for k in KEYS)
            print(f"\nThen, with your numbers: .venv/bin/python ./scripts/prefill_questions.py write {run_dir} {flags}")
    else:
        write(run_dir, args, group)


if __name__ == "__main__":
    main()
