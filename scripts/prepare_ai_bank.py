"""
Prepares the small input file the External AI question agents read, so agents never read whole banks. It decides and
stores nothing. (The mapping's and the AI RMF questions' agents get their input from their harnesses, harness.py.)

Why:       an agent given everything costs many tokens and wanders off its task. Each agent gets one file with only what
           its step needs, so its judgement is focused, cheap and repeatable.
Called by: /build-ai-bank (step 5, External AI)
Input:     the External AI bank and its list of subcategories, data/csf/ (CSF outcomes and NIST's implementation examples)
Output:    data/ai/bank_build/work/batch_external.json

Usage: .venv/bin/python ./scripts/prepare_ai_bank.py external (--ids ID ... | --missing | --all)

  external            -> for the External AI question writer and evaluator: per CSF subcategory of the External AI bank,
                         its outcome, NIST's implementation examples, and the threat and impact a person decided.
                         --missing: only subcategories with no questions yet.

Terms (impact, needs human review): see wiki/Glossary.md.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_BANK_EXTERNAL, AI_BUILD, AI_EXTERNAL_SUBCATEGORIES, AI_QUESTION_RULES, AI_WORK, AI_WORK_FILES,  # noqa: E402
                    CSF_CORE)
from ai_bank_common import rel  # noqa: E402
import audit  # noqa: E402


def prepare_external(ids: list[str], missing_only: bool, everything: bool) -> Path:
    """The External AI question writer's and evaluator's input (ai_external.py has the bank and its rules)."""
    import ai_external as X
    bank, active, r = X.load_bank()["subcategories"], X.outcomes(), X.rules()
    if ids:
        bad = [i for i in ids if i not in bank]
        if bad:
            sys.exit(f"[prepare_ai_bank] ERROR: not in the External AI bank: {bad}")
        chosen = ids
    elif missing_only or everything:
        chosen = [s for s, e in bank.items() if everything or not e.get("questions")]
    else:
        sys.exit("[prepare_ai_bank] ERROR: give --ids, --missing or --all")
    if not chosen:
        sys.exit("[prepare_ai_bank] ERROR: no subcategories selected (all already have questions)")
    items = [{"subcategory_id": sid, "outcome": active[sid]["subcategory_text"],
              "implementation_examples": active[sid]["implementation_examples"], "threat": bank[sid]["threat"],
              "impact": bank[sid].get("impact", [])} for sid in chosen]
    out = AI_WORK / AI_WORK_FILES["external"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"bank": "external", "questions_per_subcategory": r["questions"], "items": items},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["external"])
    ap.add_argument("--ids", nargs="*", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--missing", action="store_true", help="only subcategories with no questions yet")
    args = ap.parse_args()

    ev = audit.begin(audit.log_in(AI_BUILD), "prepare_external", {"ids": args.ids, "all": args.all})
    out = prepare_external(args.ids, args.missing, args.all)
    n = len(json.loads(out.read_text(encoding="utf-8"))["items"])
    ev.finish(inputs=[AI_BANK_EXTERNAL, CSF_CORE, AI_EXTERNAL_SUBCATEGORIES, AI_QUESTION_RULES], outputs=[out],
              detail=f"prepared {out.name}: {n}")
    print(f"[prepare_ai_bank] wrote {rel(out)}: {n} CSF subcategories")


if __name__ == "__main__":
    main()
