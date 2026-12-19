"""
Works out every CSF and AI RMF outcome's priority from the intake alone, once, so the questionnaire can be laid out
by it: High and Critical outcomes get a full row, Low and Medium ones are rated with their category.

Why:       the questionnaire is written before the AI usage sheet is filled, so the row kinds can only follow the
           intake. Keeping that first answer in the run folder lets scoring compare it with the priority worked out
           after filling (score.py, priority_scored.json): an outcome answered with its category that rose to High
           or Critical is asked on its own in follow-up (check_answers.py). The same method as scoring
           (priority.py), with no AI usage listed.
Called by: /csf-questionnaire and /ai-questionnaire (their first step), run.py, or from the shell
Input:     <run_dir>/csf_intake_<org>.json and ai_intake_<org>.json (intake.py); the rule files priority.py reads;
           data/csf/csf2_core.json and data/ai/ai_rmf_core.json (the outcomes)
Output:    <run_dir>/priority_intake.json: {"intake": the two intake files' hashes, "outcomes": {subcategory:
           {priority, target, line (the category's simple line, the questionnaire's 'Why it matters')}}}

Usage: .venv/bin/python ./scripts/priority_intake.py <run_dir>

Written once: when the file exists and was made from the same intake files, it is kept as it is (a rule changed since
then shows up as a change at scoring, which is the point). Redoing the intake (intake.py write --replace) changes the
intake files, so the next run writes it again.

Exit 1, writing nothing, if an intake file is missing or has no answer to a question priority needs (an intake from
an older version: run the intake again).
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_CORE, CSF_CORE, run_file  # noqa: E402
import audit  # noqa: E402
import priority as P  # noqa: E402


def outcome_ids(rules: dict) -> list[str]:
    """Every active CSF 2.0 subcategory whose category has a profile, then every AI RMF subcategory."""
    csf = [s["subcategory_id"] for s in json.loads(CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
           if not s["subcategory_text"].startswith("[Withdrawn")
           and P.category_of(s["subcategory_id"]) in rules["profiles"]["csf"]["categories"]]
    ai = [s["subcategory_id"] for f in json.loads(AI_CORE.read_text(encoding="utf-8"))["functions"]
          for s in f["subcategories"]]
    return csf + ai


def intake_priorities(csf_intake: dict, ai_intake: dict, rules: dict | None = None) -> dict:
    """{subcategory: {priority, target, line}} from the intake answers only (no AI usage listed)."""
    rules = rules or P.load()
    client = P.Client(P.answers_of(csf_intake, ai_intake), [], rules)
    out = {}
    for sid in outcome_ids(rules):
        o = client.outcome(sid)
        out[sid] = {"priority": o["priority"], "target": o["target"], "line": o["line"]}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Work out every outcome's priority from the intake alone, once "
                                             "(<run_dir>/priority_intake.json); the questionnaire's row kinds follow it.")
    ap.add_argument("run_dir", help="the run folder, runs/<Org>_<date>, with its two intake files")
    run_dir = Path(ap.parse_args(argv).run_dir)
    if not run_dir.is_dir():
        sys.exit(f"[priority_intake] ERROR: {run_dir} is not a folder.")
    ev = audit.begin(audit.run_log(run_dir), "priority_intake", {"run_dir": str(run_dir)})
    files = [run_file(run_dir, "csf_intake"), run_file(run_dir, "ai_intake")]
    missing = [f.name for f in files if not f.is_file()]
    if missing:
        ev.fail(f"[priority_intake] ERROR: {', '.join(missing)} not found. Run the intake first (intake.py).")
    out = run_file(run_dir, "priority_intake")
    hashes = {"csf_intake": audit.sha(files[0]), "ai_intake": audit.sha(files[1])}
    old = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None
    if old and old.get("intake") == hashes:
        ev.finish(inputs=files, outputs=[], detail="kept: made from the same intake")
        print(f"[priority_intake] kept {out.name} (made from the same intake)")
        return
    csf_intake, ai_intake = (json.loads(f.read_text(encoding="utf-8")) for f in files)
    rules = P.load()
    gaps = P.missing_answers(P.answers_of(csf_intake, ai_intake), rules)
    if gaps:
        ev.fail(f"[priority_intake] ERROR: the intake has no answer to {', '.join(gaps)}: it was written by an older "
                "version. Run the intake again (intake.py write --replace). Nothing written.")
    outcomes = intake_priorities(csf_intake, ai_intake, rules)
    out.write_text(json.dumps({"intake": hashes, "outcomes": outcomes}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    counts = {}
    for o in outcomes.values():
        counts[o["priority"]] = counts.get(o["priority"], 0) + 1
    detail = f"{len(outcomes)} outcomes: " + ", ".join(f"{k} {counts[k]}" for k in reversed(
        rules["scoring"]["priority_levels"]) if k in counts) + ("" if old is None else " (the intake changed)")
    ev.finish(inputs=files, outputs=[out], detail=detail)
    print(f"[priority_intake] {detail} → {out.name}")


if __name__ == "__main__":
    main()
