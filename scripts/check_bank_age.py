"""
Checks that the question banks a client run uses are there and recent enough, and says which version and questions the
run uses. It never builds or rebuilds a bank.

Why:       a client run never builds a bank, so it needs a quick way to stop before using one that is missing or out of
           date, and to name the build command that fixes it.
Called by: /generate-questions (step 2), run.py
Input:     the build date in each bank the run uses (the CSF bank of its sector, the two AI RMF banks, the External AI
           bank); the age limits and what to do past them in data/metadata.json "question_banks" (the External AI bank has
           the AI limit), the version in its "release"; the wording in data/common/run_steps.json texts
Output:    a report on screen; <run_dir>/tool_version.json (the version, the questions' date, whether they are too old:
           read by run.py and the report); exit 1 when a bank is missing, or too old and the setting is stop

Usage: .venv/bin/python ./scripts/check_bank_age.py --run runs/<Org>_<date>   (or --sector finance)

The version line gives one build date: that of the bank that reaches its limit first. Past a limit, "when_too_old" in
data/metadata.json decides: stop (no questionnaire), or warn (say so, with what the person can do, and carry on).

It reads only each bank's build date, so it needs no source files and works on a fresh clone. When a bank is missing or
older than its limit, it names the command the maintainer runs to rebuild it (/build-csf-bank, /build-ai-bank).
Checking a bank against its sources is the maintainer's job: check_freshness.py.

Exit 0: every bank is there and within its limit, or too old with the setting warn. Exit 1: a bank is missing, or too
old with the setting stop (listed).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_BANK_EXTERNAL, AI_BANKS, AI_QUESTION_BANKS, DATA_AUDIT, SECTORS, METADATA, RUN_STEPS, ai_bank_path,  # noqa: E402
                    bank_path, load_csf_intake, nice_date, run_file)
import audit  # noqa: E402

TEXTS = json.loads(RUN_STEPS.read_text(encoding="utf-8"))["texts"]
DAYS_A_MONTH = 365 / 12


def banks_used(sector: str, limits: dict, csf_file: Path | None = None, ai_dir: Path | None = None) -> list[tuple]:
    """(name, build date or None when missing, limit in days, command that rebuilds it) of each bank the run uses."""
    ai_dir = ai_dir or AI_BANKS
    banks = [(f"CSF bank {sector}", csf_file or bank_path(sector), limits["csf_max_age_days"], "/build-csf-bank")]
    banks += [(f"AI bank {b}", ai_bank_path(b, ai_dir), limits["ai_max_age_days"], "/build-ai-bank")
              for b in AI_QUESTION_BANKS]
    banks.append(("External AI bank", ai_dir / AI_BANK_EXTERNAL.name, limits["ai_max_age_days"], "/build-ai-bank"))
    return [(name, json.loads(path.read_text(encoding="utf-8")).get("built_on") if path.is_file() else None, limit, command)
            for name, path, limit, command in banks]


def is_too_old(built: str, limit: int, today: date) -> bool:
    return (today - date.fromisoformat(built)).days > limit


def bank_problems(sector: str, today: date | None = None, limits: dict | None = None,
                  csf_file: Path | None = None, ai_dir: Path | None = None) -> list[str]:
    """One message per bank the run uses that is missing or older than its limit, naming the command to rebuild it.
    An empty list means every bank is fine."""
    today = today or date.today()
    limits = limits or json.loads(METADATA.read_text(encoding="utf-8"))["question_banks"]
    problems = []
    for name, built, limit, command in banks_used(sector, limits, csf_file, ai_dir):
        if built is None:
            problems.append(f"{name} is missing: run {command}")
        elif is_too_old(built, limit, today):
            problems.append(f"{name} is too old (built {built}, limit {limit} days): run {command}")
    return problems


def tool_version(sector: str, settings: dict, today: date | None = None, csf_file: Path | None = None,
                 ai_dir: Path | None = None) -> dict:
    """What the run and its report say about the version (tool_version.json). questions_built: the build date of the bank
    that reaches its limit first; limit_days: that bank's limit; too_old: past it. Every bank must be there."""
    banks = banks_used(sector, settings["question_banks"], csf_file, ai_dir)
    _, built, limit, _ = min(banks, key=lambda b: date.fromisoformat(b[1]).toordinal() + b[2])
    return {"version": settings["release"]["version"], "releases_url": settings["release"]["releases_url"],
            "questions_built": built, "limit_days": limit, "too_old": is_too_old(built, limit, today or date.today())}


def version_line(info: dict) -> str:
    return TEXTS["version_line"].format(version=info["version"], built=nice_date(info["questions_built"]),
                                        url=info["releases_url"])


def age_warning(info: dict) -> str:
    return "\n".join(TEXTS["age_warning"]).format(months=round(info["limit_days"] / DAYS_A_MONTH),
                                                  built=nice_date(info["questions_built"]), url=info["releases_url"])


def main():
    parser = argparse.ArgumentParser()
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--run", help="the run folder; the sector comes from its csf_intake_<org>.json")
    where.add_argument("--sector", choices=SECTORS, help="the sector, when there is no run folder")
    args = parser.parse_args()
    sector = load_csf_intake(args.run)["sector"] if args.run else args.sector
    ev = audit.begin(audit.log_in(Path(args.run)) if args.run else DATA_AUDIT, "check_bank_age", {"sector": sector})
    settings = json.loads(METADATA.read_text(encoding="utf-8"))
    limits = settings["question_banks"]
    problems = bank_problems(sector, limits=limits)
    missing = any(built is None for _, built, _, _ in banks_used(sector, limits))
    if problems and (missing or limits["when_too_old"] != "warn"):
        print("\n".join(problems))
        ev.finish("stale", detail="; ".join(problems))
        sys.exit(1)
    info, outputs = tool_version(sector, settings), []
    if args.run:
        outputs = [run_file(args.run, "tool_version")]
        outputs[0].write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(version_line(info))
    if info["too_old"]:
        print(age_warning(info))
    ev.finish(outputs=outputs, detail="; ".join(problems) or "all banks recent enough")


if __name__ == "__main__":
    main()
