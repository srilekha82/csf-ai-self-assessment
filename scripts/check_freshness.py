"""
For the maintainer: says which question banks and other build outputs are out of date with their sources, so the
build commands know what to redo. It reports only; it never rebuilds. (A client run checks only the banks' age, with
check_bank_age.py.)

Why:       the banks are built from sources (NIST, CSET, the Playbook), prompts and your approvals, which all
           change. Without it you would work out by hand which outputs are out of date and what to redo.
Called by: /build-ai-bank and /ai-mapping (--ai-bank), /build-csf-bank (--csf)
Input:     the source files (the AI RMF Playbook, NIST's CSF download, your CSET copy), the fingerprints each
           output recorded about them, data/metadata.json, the review spreadsheets
Output:    a report on screen; exit 1 when something needs work

Usage: .venv/bin/python ./scripts/check_freshness.py --ai-bank
       .venv/bin/python ./scripts/check_freshness.py --csf [--cset-path PATH]

  --ai-bank    for the maintainer (/build-ai-bank): one line per part of the AI build (parsed sources, each AI RMF
               bank, the External AI bank, pilot, AI areas, mapping): current, stale, missing or incomplete. Current
               means built from the source files as they are now (compared by fingerprint), complete, and approved
               where an approval is needed. Needs the Playbook PDF.
  --csf        for the maintainer (/build-csf-bank): the age of NIST's CSF download (data/metadata.json; parsed into
               csf2_core.json and the ISO 27001 and PCI DSS crosswalks), and the CSF banks
               against CSET (it runs git fetch on your CSET copy, default ~/workstuff/cset, and says so if that fails). The six banks are built
               together, so they share one record of what they were built from, and one line reports them.

Exit 0: everything checked is current. Exit 1: something needs work (listed).
"""
import json
import sys
import argparse
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (AI_AREAS, AI_AREAS_XLSX, AI_BANK_EXTERNAL, AI_BANKS, AI_CORE, AI_EXTERNAL_XLSX,  # noqa: E402
                    AI_PILOT, AI_PLAYBOOK, AI_QUESTIONS_AREAS_XLSX, AI_QUESTIONS_FOUNDATION_XLSX,
                    AI_QUESTION_BANKS, CERT_FILES, CSF_SOURCE, DATA, DATA_AUDIT, SECTORS, METADATA, ai_bank_path,
                    bank_path)
import audit  # noqa: E402
from sheet_io import sheet_status  # noqa: E402
from extract_cset_candidates import DEFAULT_CSET_PATH, git, sql_changed  # noqa: E402
from ai_mapping import mapping_status  # noqa: E402
from ai_questions import pilot_status  # noqa: E402

def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


AI_QUESTIONS_XLSX = {"areas": (AI_QUESTIONS_AREAS_XLSX, "area_questions"),           # review sheet, sheet_io name
                     "foundation": (AI_QUESTIONS_FOUNDATION_XLSX, "foundation_questions")}


def bank_completeness(bank: str, doc: dict) -> tuple[bool, str]:
    """Whether a question bank holds what it must now (ai_questions.bank_freshness)."""
    from ai_bank_common import load_inputs
    from ai_questions import bank_freshness
    return bank_freshness(bank, doc, load_inputs())


def external_completeness(doc: dict) -> tuple[bool, str]:
    """Whether the External AI bank holds what it must now (ai_external.bank_freshness)."""
    from ai_external import bank_freshness
    return bank_freshness(doc)


def ai_stages() -> list[tuple[str, bool, str]]:
    """(stage, current?, text) per stage of the AI RMF build; see the module docstring."""
    playbook = audit.sha(AI_PLAYBOOK)
    if playbook is None:
        return [("sources", False, "missing: Playbook (see data/ai/source/README.md)")]

    def verdict(stage, doc, same, what="sources changed since it was built"):
        if doc is None:
            return stage, False, "missing"
        return (stage, True, "current") if same else (stage, False, f"stale ({what})")

    core = load(AI_CORE)
    stages = [verdict("parse", core, core and core["source_sha256_16"] == playbook)]
    for bank in AI_QUESTION_BANKS:
        doc = load(ai_bank_path(bank, AI_BANKS))
        stage, ok, text = verdict(f"bank {bank}", doc, doc and doc["playbook_sha256_16"] == playbook)
        if ok and stages[0][1]:
            ok, text = bank_completeness(bank, doc)
            sheet, name = AI_QUESTIONS_XLSX[bank]
            if ok and sheet.is_file() and audit.sha(sheet) != doc.get("source_sha"):
                ok, text = False, f"review sheet edited but not imported (sheet_io.py import {name})"
        stages.append((stage, ok, text))
    doc = load(AI_BANK_EXTERNAL)
    stage, ok, text = verdict("bank external", doc, doc and bool(doc.get("built_on")), "never built")
    if ok and stages[0][1]:
        ok, text = external_completeness(doc)
        if ok and AI_EXTERNAL_XLSX.is_file() and audit.sha(AI_EXTERNAL_XLSX) != doc.get("source_sha"):
            ok, text = False, "review sheet edited but not imported (sheet_io.py import external_questions)"
    stages.append((stage, ok, text))
    stages.append(("pilot", *pilot_status(AI_PILOT)))
    stages.append(("ai areas", *sheet_status("ai_areas", AI_AREAS_XLSX, AI_AREAS)))
    stages.append(("mapping", *mapping_status()))
    return stages


def check_ai_bank() -> None:
    ev = audit.begin(DATA_AUDIT, "check_freshness_ai_bank", {})
    stages = ai_stages()
    for stage, ok, text in stages:
        print(f"{stage + ':':<16}{text}")
    todo = [stage for stage, ok, _ in stages if not ok]
    if todo:
        print(f"\nNeeds work: {', '.join(todo)}")
        ev.finish("stale", detail=f"needs work: {', '.join(todo)}", stages={s: t for s, _, t in stages})
        sys.exit(1)
    print("\nAll AI RMF stages are current: nothing to rebuild.")
    ev.finish(detail="all AI RMF stages current")
    sys.exit(0)


def cset_upstream(cset_path: Path) -> tuple[str | None, list[str], str]:
    """(CSET's newest commit or None, notes, error). Fetches once; falls back to the local commit if the fetch fails."""
    try:
        git(cset_path, "fetch")
        return git(cset_path, "rev-parse", "@{u}"), [], ""
    except (RuntimeError, OSError) as e:
        try:
            local = git(cset_path, "rev-parse", "HEAD")
        except (RuntimeError, OSError) as e2:
            return None, [], f"cannot check against CSET ({e2})"
        return local, [f"could not check upstream CSET ({e}); compared with the local CSET commit instead"], ""


def csf_bank_stage(sector: str, cset_path: Path, upstream: tuple | None = None) -> tuple[tuple[str, bool, str], list[str]]:
    """(stage line, notes) for the CSF question bank of a sector. Stale = the CSET SQL changed since the bank was built.
    `upstream` is cset_upstream()'s result, so several banks share one fetch; without it this bank fetches itself."""
    stage = f"CSF bank {sector}"
    bank = load(bank_path(sector))
    if bank is None:
        return (stage, False, "missing"), []
    from build_csf_bank import bank_inputs_sha
    if bank.get("inputs_sha") != bank_inputs_sha():
        return (stage, False, "stale (bank_rules.json or csf2_core.json changed since the bank was built)"), []
    ref, notes, error = upstream or cset_upstream(cset_path)
    if ref is None:
        return (stage, False, error), notes
    built = bank.get("cset_commit")
    if built == ref:
        return (stage, True, "current"), notes
    try:
        changed = sql_changed(cset_path, built or "", ref)
    except (RuntimeError, OSError):
        changed = True  # cannot compare (unknown commit): treat as stale
    if changed:
        return (stage, False, "stale (CSET SQL changed since the bank was built)"), notes
    return (stage, True, "current (CSET moved, no SQL changed)"), notes


def reference_lines() -> list[tuple[str, bool, str]]:
    """(file, ok?, text) for NIST's CSF download (parsed into csf2_core.json and every crosswalk), by its age in
    metadata.json. It is downloaded by hand (NIST blocks automated downloads), so its age is a reminder to check NIST."""
    name = CSF_SOURCE.name
    info = json.loads(METADATA.read_text(encoding="utf-8")).get(CSF_SOURCE.relative_to(DATA).as_posix(), {})
    refreshed, limit = info.get("last_refreshed"), info.get("refresh_threshold_days")
    if info.get("is_placeholder") or refreshed is None:
        return [(name, False, "never refreshed: download it from NIST")]
    missing = [f for f in ["csf2_core.json", *CERT_FILES.values()] if f not in info.get("outputs", {})]
    if missing:
        return [(name, False, f"not parsed into {', '.join(missing)}: run parse_csf_source.py")]
    age = (date.today() - date.fromisoformat(refreshed)).days
    if limit and age > limit:
        return [(name, False, f"stale: refreshed {refreshed}, {age} days ago, limit {limit}")]
    return [(name, True, f"ok: refreshed {refreshed}, {age} days ago" + (f", limit {limit}" if limit else ""))]


def csf_banks_line(cset_path: Path, upstream: tuple) -> tuple[str, bool, str]:
    """One line for the six CSF banks: missing ones, banks built from different records, or the shared record against
    CSET (csf_bank_stage)."""
    banks = {d: load(bank_path(d)) for d in SECTORS}
    missing = [d for d, b in banks.items() if b is None]
    if missing:
        return "CSF banks", False, f"missing: {', '.join(missing)} (run /build-csf-bank)"
    records = {(b.get("cset_commit"), json.dumps(b.get("inputs_sha"), sort_keys=True)) for b in banks.values()}
    if len(records) > 1:
        return "CSF banks", False, "built from different CSET versions or rules (run /build-csf-bank)"
    (_, ok, text), _ = csf_bank_stage(SECTORS[0], cset_path, upstream)
    return "CSF banks", ok, text


def check_csf(cset_path: Path) -> None:
    """NIST's CSF reference data and every sector's CSF bank against CSET, in one report."""
    ev = audit.begin(DATA_AUDIT, "check_freshness_csf", {"cset_path": str(cset_path)})
    upstream = cset_upstream(cset_path)
    stages = [*reference_lines(), csf_banks_line(cset_path, upstream)]
    for stage, ok, text in stages:
        print(f"{stage + ':':<22}{text}")
    for note in upstream[1]:
        print(f"note: {note}")
    todo = [stage for stage, ok, _ in stages if not ok]
    if todo:
        print(f"\nNeeds work: {', '.join(todo)}")
        ev.finish("stale", detail=f"needs work: {', '.join(todo)}", stages={s: t for s, _, t in stages},
                  notes=upstream[1])
        sys.exit(1)
    print("\nEverything is current.")
    ev.finish(detail="everything current", notes=upstream[1])
    sys.exit(0)


def main():
    parser = argparse.ArgumentParser(description="For the maintainer: what the bank builds need to redo.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ai-bank", action="store_true", help="the AI RMF build: each part against its sources")
    mode.add_argument("--csf", action="store_true", help="NIST's CSF reference data and every CSF bank against CSET")
    parser.add_argument("--cset-path", default=DEFAULT_CSET_PATH, help="with --csf: your local CSET copy")
    args = parser.parse_args()
    if args.ai_bank:
        check_ai_bank()
    check_csf(Path(args.cset_path).expanduser())


if __name__ == "__main__":
    main()
