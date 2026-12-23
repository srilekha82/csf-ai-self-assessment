"""
Checks and approves what the AI question banks are built from: the stored mapping and banks against the current rules, your
approval of the mapping, and the banks' build date. What agents write is saved by the harnesses (harness.py), never here.

Why:       a rules change or an edited sheet can leave something stored that no longer holds; one command finds it, and
           your approval of the mapping is kept with what you approved.
Called by: /ai-mapping (the mapping's checks and approval), /build-ai-bank (steps 1 and 2); never in a client run
Input:     the stored mapping and banks, or your approval
Output:    the file each mode names, plus one line in data/ai/bank_build/audit.jsonl

Usage: .venv/bin/python ./scripts/record_bank.py <mode> [options]     (--help lists the modes)

  ai-check                                  regression check, no agent, writes nothing: the stored mapping and the AI
                                            banks re-checked against the current rules, plus every freshness stage
  ai-revalidate [--checked AREA ...]        after a rules change, re-checks the saved areas (no agent); lists the
                                            ones to redraft. --checked: areas whose own row changed and that were
                                            redrafted and reviewed since (/ai-mapping)
  ai-accept-mapping [--note T]              you approve the mapping as it is now (approved again if it changes)
  ai-confirm-current                        no agent: when the gate finds everything current, sets the AI banks'
                                            built_on to today (the age a client run checks), like a CSF rebuild

Related: check_freshness.py reads your approval.
Terms (AI area, mapping row, foundation): wiki/Glossary.md.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREAS, AI_BANK_EXTERNAL, AI_BANKS, AI_BUILD, AI_MAPPING, AI_MAPPING_ACCEPTED, AI_MAPPING_RULES,  # noqa: E402
                    AI_QUESTION_BANKS, ai_bank_path)
from ai_bank_common import load_inputs  # noqa: E402
import audit  # noqa: E402
from ai_mapping import accept_mapping, mapping_inputs, revalidate  # noqa: E402


def run_step(step: str, args: dict, inputs: list, outputs: list, do, actor: str = "script") -> None:
    """A mode with no agent output (revalidate, your approvals): run it, print and log one line."""
    ev = audit.begin(audit.log_in(AI_BUILD), step, args, actor=actor)
    line, failed = do()
    print(f"[record_bank] {line}")
    ev.finish(inputs=inputs, outputs=outputs, detail=line)
    if failed:
        sys.exit(1)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    sub.add_parser("ai-revalidate").add_argument("--checked", nargs="+", default=[], metavar="AREA",
                                                 help="areas whose own row changed, redrafted and reviewed since")
    sub.add_parser("ai-check")
    sub.add_parser("ai-confirm-current")
    sub.add_parser("ai-accept-mapping").add_argument("--note")
    return ap


def main():
    args = parser().parse_args()
    mode = args.mode
    if mode == "ai-check":
        import check_freshness
        from ai_mapping import stored_mapping_problems
        from ai_questions import stored_bank_problems
        import ai_external
        import external_harness
        import questions_harness

        def check():
            inp = load_inputs()
            problems = stored_mapping_problems(inp, mapping_inputs(inp))
            problems += [p for b in AI_QUESTION_BANKS for p in stored_bank_problems(b, inp)]
            problems += [f"words: {p}" for i in questions_harness.all_ids() if (v := questions_harness.current(i)[0])
                         for p in questions_harness.text_problems(i, v)]
            problems += ai_external.stored_bank_problems()
            problems += [f"words: {p}" for i in external_harness.all_ids() if (v := external_harness.current(i)[0])
                         for p in external_harness.text_problems(i, v)]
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


if __name__ == "__main__":
    main()
