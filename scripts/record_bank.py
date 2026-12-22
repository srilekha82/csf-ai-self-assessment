"""
Saves the agents' work, and your approvals, while the question banks are built. It is the only way anything an agent
writes gets into the banks: every file is checked first, and a file with any problem is refused as a whole.

Why:       agents make mistakes. Checking everything they hand in at one place keeps a wrong or partial answer out of
           the banks, and the copy it keeps of who decided what lets you trace any bank line back to its decision.
Called by: /ai-mapping (the mapping's checks and approval), /build-ai-bank (steps 1 to 7); never in a client run
Input:     a file an agent wrote (with the evaluator's verdicts, where there is one), or your approval
Output:    the bank file each mode names, plus a permanent record of what was saved (see below)

Usage: .venv/bin/python ./scripts/record_bank.py <mode> <file> [options]     (--help lists the modes)
       Modes that save an agent's file also take --model <model id> [--session <ref>].

What every mode does
  1. Check   the whole file against the rules (the check function named below). Any problem: it lists them, saves
             nothing and exits 1, so the agent can fix the file and hand it in again.
  2. Save    the file into its bank file. A line a person decided is never overwritten by an agent.
  3. Record  a copy of the latest in judgement_log/ (data/ai/bank_build/): who decided, with
             which prompt and inputs, and exactly what they handed in. Plus one line in that folder's audit.jsonl.

AI RMF and External AI (/ai-mapping, /build-ai-bank; the checks are in ai_mapping.py, ai_questions.py,
ai_external.py). The mapping and the AI RMF questions are drafted, checked and stored by their harnesses (harness.py).
  ai-check                                  regression check, no agent, writes nothing: the stored mapping and the AI
                                            banks re-checked against the current rules, plus every freshness stage
  ai-revalidate [--checked AREA ...]        after a rules change, re-checks the saved areas (no agent); lists the
                                            ones to redraft. --checked: areas whose own row changed and that were
                                            redrafted and reviewed since (/ai-mapping)
  ai-accept-mapping [--note T]              you approve the mapping as it is now (approved again if it changes)
  ai-assemble --gen1 F --eval1 F [--gen2 F --eval2 F] --out F
                                            joins the External AI question writer's and checker's files (up to two
                                            rounds) into one file for ai-external; what still fails is marked for
                                            your review
  ai-external <file> [--replace-human]      External AI questions for some CSF subcategories -> question_bank_external.json
                                            (--replace-human: only when you agreed to replace your own edits)
                                                                                               check: validate_external
  ai-confirm-current                        no agent: when the gate finds everything current, sets the AI banks'
                                            built_on to today (the age a client run checks), like a CSF rebuild

Related: prepare_ai_bank.py writes the AI agents' input; check_freshness.py reads your approval.
Terms (AI area, mapping row, foundation): wiki/Glossary.md.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREAS, AI_BANK_EXTERNAL, AI_BANKS, AI_BUILD, AI_MAPPING, AI_MAPPING_ACCEPTED, AI_MAPPING_RULES,  # noqa: E402
                    AI_PROMPTS, AI_QUESTION_BANKS, ai_bank_path)
from ai_bank_common import load_inputs  # noqa: E402
import audit  # noqa: E402
from ai_mapping import accept_mapping, mapping_inputs, revalidate  # noqa: E402
from ai_external import assemble, store_external, validate_external  # noqa: E402

AI_LOG_DIR = AI_BUILD / "judgement_log"


def record_external(args) -> None:
    """The External AI questions' recording: the check and the store, through audit.record_agent_output."""
    inp = load_inputs()
    audit.record_agent_output(
        log_path=audit.log_in(AI_BUILD), log_dir=AI_LOG_DIR, step="ai_external", args={"file": args.file}, file=args.file,
        validate=lambda d: validate_external(d, getattr(args, "replace_human", False)),
        store=lambda d: store_external(d, args, inp), model=args.model, session=args.session,
        prompts=AI_PROMPTS["external"], log_name="external")


def run_step(step: str, args: dict, inputs: list, outputs: list, do, actor: str = "script") -> None:
    """A mode with no agent output (prepare, assemble, revalidate, your approvals): run it, print and log one line."""
    ev = audit.begin(audit.log_in(AI_BUILD), step, args, actor=actor)
    line, failed = do()
    print(f"[record_bank] {line}")
    ev.finish(inputs=inputs, outputs=outputs, detail=line)
    if failed:
        sys.exit(1)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    p = sub.add_parser("ai-external")
    p.add_argument("file")
    p.add_argument("--replace-human", action="store_true",
                   help="overwrite subcategories a person decided in the review sheet (only when they agreed)")
    p.add_argument("--model", required=True, help="model id of the agent that produced the file")
    p.add_argument("--session", help="session reference, e.g. evaluator=<model id>")
    p = sub.add_parser("ai-assemble")
    for name in ("gen1", "eval1", "gen2", "eval2"):
        p.add_argument(f"--{name}", required=name in ("gen1", "eval1"))
    p.add_argument("--out", required=True)
    sub.add_parser("ai-revalidate").add_argument("--checked", nargs="+", default=[], metavar="AREA",
                                                 help="areas whose own row changed, redrafted and reviewed since")
    sub.add_parser("ai-check")
    sub.add_parser("ai-confirm-current")
    sub.add_parser("ai-accept-mapping").add_argument("--note")
    return ap


def main():
    args = parser().parse_args()
    mode = args.mode
    if mode == "ai-assemble":
        files = [Path(p) if p else None for p in (args.gen1, args.eval1, args.gen2, args.eval2)]
        run_step("ai_assemble_external", {"gen1": args.gen1, "gen2": args.gen2}, [f for f in files if f],
                 [Path(args.out)], lambda: (assemble(*files, Path(args.out)), False))
    elif mode == "ai-check":
        import check_freshness
        from ai_mapping import stored_mapping_problems
        from ai_questions import stored_bank_problems
        import ai_external
        import questions_harness

        def check():
            inp = load_inputs()
            problems = stored_mapping_problems(inp, mapping_inputs(inp))
            problems += [p for b in AI_QUESTION_BANKS for p in stored_bank_problems(b, inp)]
            problems += [f"words: {p}" for i in questions_harness.all_ids() if (v := questions_harness.current(i)[0])
                         for p in questions_harness.text_problems(i, v)]
            problems += ai_external.stored_bank_problems()
            problems += [f"{stage}: {text}" for stage, ok, text in check_freshness.ai_stages() if not ok]
            for p in problems:
                print(f"  - {p}")
            return (f"check: {len(problems)} problems" if problems else
                    "check: the mapping and the AI banks pass every check against the current rules, and every stage "
                    "is current"), bool(problems)
        run_step("ai_check", {}, [AI_MAPPING, *[ai_bank_path(b, AI_BANKS) for b in AI_QUESTION_BANKS],
                                  AI_BANK_EXTERNAL], [], check)
    elif mode == "ai-revalidate":
        def do():
            inp = load_inputs()
            _, lines, cleared = revalidate(inp, mapping_inputs(inp), args.checked)
            for ln in lines:
                print(f"[record_bank] {ln}")
            return (f"revalidate: {cleared} areas checked against the current rules and stamped current; "
                    f"{len(lines)} problems"), bool(lines)
        run_step("ai_revalidate_mapping", {"checked": args.checked}, [AI_AREAS, AI_MAPPING_RULES], [AI_MAPPING], do)
    elif mode == "ai-confirm-current":
        import check_freshness
        from ai_questions import restamp_banks
        run_step("ai_confirm_current", {}, [], [ai_bank_path(b, AI_BANKS) for b in AI_QUESTION_BANKS] + [AI_BANK_EXTERNAL],
                 lambda: restamp_banks(check_freshness.ai_stages()))
    elif mode == "ai-accept-mapping":
        run_step("ai_accept_mapping", {"note": args.note}, [AI_MAPPING], [AI_MAPPING_ACCEPTED],
                 lambda: (accept_mapping(args.note), False), actor="human")
    else:
        record_external(args)


if __name__ == "__main__":
    main()
