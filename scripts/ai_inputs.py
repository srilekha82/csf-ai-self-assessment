"""
The AI inputs: numbered questions about how the organisation governs its AI (policy, accountability, risk, data
exposure, security), asked after the intake and saved in the run folder for the Stage 2 prefill.

Why:       the prefill gives AI RMF and External AI rows a short nudge towards the answer. Asked as numbered choices a
           script turns into values, like the intake, so no step reads the answers differently.
Called by: /ai-inputs, or from the shell
Input:     <run_dir>/ai_intake_<Org>.json (AI in use and role, written by intake.py); the questions
           (data/common/prefill_rules.json ai_inputs); your answers, typed as menu numbers
Output:    <run_dir>/ai_inputs_<Org>.json: {"asked_as": "use" | "build", "answers": {policy, accountability,
           risk, data_exposure, security}}

Usage: .venv/bin/python ./scripts/ai_inputs.py menu <run_dir> [KEY]
       .venv/bin/python ./scripts/ai_inputs.py write <run_dir> --policy N --accountability N --risk N
              --data-exposure N --security N [--replace]

  menu    prints the questions, or one of them, worded for the run's role: an organisation that builds AI (role build
          or both) gets the build wording; then the write line to run. Ask one question at a time.
  write   turns the typed numbers into values and writes ai_inputs_<Org>.json.

Asked only when AI is in use ("some"); with "none" or "unsure" both modes print so and write nothing (the prefill
then uses the intake's most sensitive data held). Exit 1, writing nothing, if the run has no
intake, a number is not on the menu, or the run folder already has AI inputs (--replace overwrites them).
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import PREFILL_RULES, run_file  # noqa: E402
from intake import pick, print_menu  # noqa: E402
import audit  # noqa: E402

QUESTIONS = json.loads(PREFILL_RULES.read_text())["ai_inputs"]
KEYS = [q["key"] for q in QUESTIONS]


def worded(q: dict, asked_as: str) -> dict:
    """The question as the run is asked it: the build wording of the prompt and options where there is one."""
    build = asked_as == "build"
    return {**q, "prompt": q.get("prompt_build", q["prompt"]) if build else q["prompt"],
            "options": [{**o, "label": o.get("label_build", o["label"]) if build else o["label"]}
                        for o in q["options"]]}


def asked_as(run_dir: Path) -> str | None:
    """"build" or "use" from the run's AI intake; None when AI is not known to be in use (nothing is asked)."""
    path = run_file(run_dir, "ai_intake")
    if not path.is_file():
        fail([f"{path} not found. Run scripts/intake.py first (it records AI in use and the role)."])
    ai = json.loads(path.read_text())
    if ai.get("ai_in_use") != "some":
        return None
    return "build" if ai.get("role") in ("producer", "both") else "use"


def write(run_dir: Path, args, wording: str) -> None:
    errors, answers = [], {}
    for q in QUESTIONS:
        chosen, errs = pick(q, getattr(args, q["key"]))
        errors += errs
        answers[q["key"]] = chosen[0] if chosen else None
    out = run_file(run_dir, "ai_inputs")
    if out.is_file() and not args.replace:
        errors.append(f"{out} already exists. Use --replace to overwrite it.")
    if errors:
        fail(errors)
    ev = audit.begin(audit.run_log(run_dir), "ai_inputs", {"run_dir": str(run_dir)})
    out.write_text(json.dumps({"asked_as": wording, "answers": answers}, indent=2, ensure_ascii=False))
    detail = ", ".join(f"{k} {v}" for k, v in answers.items())
    ev.finish(outputs=[out], detail=detail)
    print(f"[ai_inputs] {detail} → {out}")


def fail(problems: list[str]) -> None:
    audit.report_problems("ai_inputs", problems, "the answers")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    m = sub.add_parser("menu")
    m.add_argument("run_dir")
    m.add_argument("key", nargs="?", choices=KEYS)
    w = sub.add_parser("write")
    w.add_argument("run_dir")
    for q in QUESTIONS:
        w.add_argument(f"--{q['key'].replace('_', '-')}", dest=q["key"], required=True, help=q["prompt"])
    w.add_argument("--replace", action="store_true", help="overwrite the run's AI inputs")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    wording = asked_as(run_dir)
    if wording is None:
        print("[ai_inputs] AI in use is not 'some': there are no AI inputs to answer." if args.mode == "menu" else
              "[ai_inputs] AI in use is not 'some': no AI inputs asked, nothing written.")
        return
    if args.mode == "menu":
        for q in QUESTIONS:
            if args.key in (None, q["key"]):
                print_menu(worded(q, wording))
        if args.key is None:
            flags = " ".join(f"--{k.replace('_', '-')} N" for k in KEYS)
            print(f"\nThen, with your numbers: .venv/bin/python ./scripts/ai_inputs.py write {run_dir} {flags}")
    else:
        write(run_dir, args, wording)


if __name__ == "__main__":
    main()
