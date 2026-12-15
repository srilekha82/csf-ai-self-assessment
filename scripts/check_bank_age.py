"""
Checks that the question banks a client run uses are there and recent enough. It never builds or rebuilds a bank.

Why:       a client run never builds a bank, so it needs a quick way to stop before using one that is missing or out of
           date, and to name the build command that fixes it.
Called by: /generate-questions (step 2)
Input:     the build date in each bank the run uses (the CSF bank of its sector, the two AI RMF banks, the External AI
           bank); the age limits in data/metadata.json "question_banks" (the External AI bank has the AI limit)
Output:    a report on screen; exit 1 when a bank is missing or too old

Usage: .venv/bin/python ./scripts/check_bank_age.py --run runs/<Org>_<date>   (or --sector finance)

It reads only each bank's build date, so it needs no source files and works on a fresh clone. When a bank is missing or
older than its limit, it names the command the maintainer runs to rebuild it (/build-csf-bank, /build-ai-bank).
Checking a bank against its sources is the maintainer's job: check_freshness.py.

Exit 0: every bank is there and within its limit. Exit 1: a bank is missing or too old (listed).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_BANK_EXTERNAL, AI_BANKS, AI_QUESTION_BANKS, DATA_AUDIT, SECTORS, METADATA, ai_bank_path, bank_path,  # noqa: E402
                    load_csf_intake)
import audit  # noqa: E402


def bank_problems(sector: str, today: date | None = None, limits: dict | None = None,
                  csf_file: Path | None = None, ai_dir: Path | None = None) -> list[str]:
    """One message per bank the run uses that is missing or older than its limit, naming the command to rebuild it.
    An empty list means every bank is fine."""
    today = today or date.today()
    limits = limits or json.loads(METADATA.read_text(encoding="utf-8"))["question_banks"]
    ai_dir = ai_dir or AI_BANKS
    banks = [(f"CSF bank {sector}", csf_file or bank_path(sector), limits["csf_max_age_days"], "/build-csf-bank")]
    banks += [(f"AI bank {b}", ai_bank_path(b, ai_dir), limits["ai_max_age_days"], "/build-ai-bank")
              for b in AI_QUESTION_BANKS]
    banks.append(("External AI bank", ai_dir / AI_BANK_EXTERNAL.name, limits["ai_max_age_days"], "/build-ai-bank"))
    problems = []
    for name, path, limit, command in banks:
        built = json.loads(path.read_text(encoding="utf-8")).get("built_on") if path.is_file() else None
        if built is None:
            problems.append(f"{name} is missing: run {command}")
        elif (today - date.fromisoformat(built)).days > limit:
            problems.append(f"{name} is too old (built {built}, limit {limit} days): run {command}")
    return problems


def main():
    parser = argparse.ArgumentParser()
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--run", help="the run folder; the sector comes from its csf_intake_<org>.json")
    where.add_argument("--sector", choices=SECTORS, help="the sector, when there is no run folder")
    args = parser.parse_args()
    sector = load_csf_intake(args.run)["sector"] if args.run else args.sector
    ev = audit.begin(audit.run_log(Path(args.run)) if args.run else DATA_AUDIT, "check_bank_age", {"sector": sector})
    problems = bank_problems(sector)
    if problems:
        print("\n".join(problems))
        ev.finish("stale", detail="; ".join(problems))
        sys.exit(1)
    print("All question banks are recent enough.")
    ev.finish(detail="all banks recent enough")


if __name__ == "__main__":
    main()
