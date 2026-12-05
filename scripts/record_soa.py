"""
Checks and stores what an agent read from the organisation's ISO 27001 Statement of Applicability (SoA), in any format
(PDF, Excel, Word, CSV), as the run's soa_parsed.json. It decides nothing about the SoA: the agent reads it
(prompts/soa_reader.md), this script checks every entry, and the person confirms the summary it prints.

Why:       with ISO 27001 held, the SoA says which controls apply and are implemented: evidence for the CSF answers.
           It is not read in Stage 1 (decided by the user 2026-12-05); kept for the Stage 2 answer flow. SoAs come in many formats and layouts, so an agent reads them; a wrong or guessed entry
           would mislead the answers, so the whole file is rejected if any entry is wrong, and a value the agent
           could not read for certain is stored as unknown (null).
Called by: nothing yet: the Stage 2 answer flow (not built), when ISO 27001 is held
Input:     the SoA file the user gives; the agent's draft (prompts/soa_reader.md); the ISO 27001 controls an SoA may
           list (data/csf/scope_rules.json soa: Annex A by theme, and the mandatory clauses NIST's ISO 27001 references
           use, data/csf/crosswalks/olir_iso27001.json)
Output:    <run_dir>/inputs/soa_original.<ext> (a copy of the SoA), <run_dir>/soa_parsed.json, and a write-once record
           of the agent's draft in <run_dir>/judgement_log/

Usage: .venv/bin/python ./scripts/record_soa.py <run_dir> <soa_file> <draft.json> --model <model id>

The draft is a JSON list, one entry per control the SoA lists:
  control_id_raw   the id as the SoA writes it ("5.10", "A.5.10", "8.1"; Annex A ids may carry an "A." prefix)
  applicable       true / false, or null when the SoA does not say it clearly
  applicable_raw   the SoA's own words for applicability (needed when applicable is null)
  exclusion_reason the SoA's reason when a control is not applicable, else null
  implemented      true / false, or null when the SoA has no such information or it is unclear
soa_parsed.json keeps these and adds control_id (e.g. "Annex A Controls: 5.10"), the form the crosswalks use.

Exit 1, storing nothing, if any entry is wrong: an id that is not an ISO 27001:2022 control, a control twice, a value
that is not true / false / null, an unknown applicability without the SoA's words. On success it prints the counts and
the Annex A controls the SoA does not list, for the person to confirm before it is used.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import CSF_CROSSWALKS, SCOPE_RULES  # noqa: E402
import audit  # noqa: E402

PROMPT = "prompts/soa_reader.md"
FIELDS = {"control_id_raw", "applicable", "applicable_raw", "exclusion_reason", "implemented"}
ANNEX_A = re.compile(r"^(?:A\.?\s*)?([5-8])\.(\d{1,2})$", re.IGNORECASE)
CLAUSE = re.compile(r"^(?:clause\s*)?(\d{1,2}(?:\.\d{1,2}){0,2})$", re.IGNORECASE)


def annex_a_ids() -> list[str]:
    """Every ISO 27001:2022 Annex A control, from the number of controls per theme (scope_rules.json soa)."""
    themes = json.loads(SCOPE_RULES.read_text())["soa"]["annex_a_controls_per_theme"]
    return [f"Annex A Controls: {t}.{n}" for t, count in themes.items() for n in range(1, count + 1)]


def clause_ids() -> set[str]:
    """The mandatory clauses NIST's ISO 27001 references use (an SoA rarely lists them, but may)."""
    doc = json.loads((CSF_CROSSWALKS / "olir_iso27001.json").read_text())
    return {c for cs in doc["csf_to_controls"].values() for c in cs if c.startswith("Mandatory Clause: ")}


def control_id(raw: str, annex: set[str], clauses: set[str]) -> str | None:
    """The control id compute_scope.py uses, or None if `raw` is not an ISO 27001:2022 control."""
    raw = str(raw).strip()
    m = ANNEX_A.match(raw)
    if m and f"Annex A Controls: {int(m.group(1))}.{int(m.group(2))}" in annex:
        return f"Annex A Controls: {int(m.group(1))}.{int(m.group(2))}"
    m = CLAUSE.match(raw)
    if m and f"Mandatory Clause: {m.group(1)}" in clauses:
        return f"Mandatory Clause: {m.group(1)}"
    return None


def problems_in(data) -> list[str]:
    """Every problem with the agent's draft; empty when it may be stored."""
    if not isinstance(data, list) or not data:
        return ["the draft must be a non-empty JSON list, one entry per control the SoA lists"]
    annex, clauses = set(annex_a_ids()), clause_ids()
    errors, seen = [], {}
    for n, e in enumerate(data, 1):
        tag = f"entry {n}"
        if not isinstance(e, dict) or set(e) != FIELDS:
            errors.append(f"{tag}: fields must be exactly {sorted(FIELDS)}")
            continue
        tag = f"entry {n} ({e['control_id_raw']!r})"
        cid = control_id(e["control_id_raw"], annex, clauses)
        if cid is None:
            errors.append(f"{tag}: not an ISO 27001:2022 Annex A control (5.1-5.37, 6.1-6.8, 7.1-7.14, 8.1-8.34) "
                          "or mandatory clause")
        elif cid in seen:
            errors.append(f"{tag}: the same control as entry {seen[cid]}")
        else:
            seen[cid] = n
        for k in ("applicable", "implemented"):
            if e[k] not in (True, False, None):
                errors.append(f"{tag}: {k} must be true, false or null")
        if e["applicable"] is None and not str(e["applicable_raw"] or "").strip():
            errors.append(f"{tag}: applicability unknown: give the SoA's own words in applicable_raw")
        for k in ("applicable_raw", "exclusion_reason"):
            if e[k] is not None and not isinstance(e[k], str):
                errors.append(f"{tag}: {k} must be text or null")
        if e["applicable"] is True and e["exclusion_reason"]:
            errors.append(f"{tag}: an exclusion reason on an applicable control")
    return errors


def main():
    ap = argparse.ArgumentParser(description="Check and store what an agent read from an ISO 27001 SoA.")
    ap.add_argument("run_dir")
    ap.add_argument("soa_file", help="the SoA as the user gave it (any format)")
    ap.add_argument("draft", help="the agent's draft (prompts/soa_reader.md)")
    ap.add_argument("--model", required=True, help="the model id of the agent that read the SoA")
    args = ap.parse_args()
    run_dir, soa = Path(args.run_dir), Path(args.soa_file)
    if not soa.is_file():
        sys.exit(f"[record_soa] ERROR: {soa} not found.")
    annex, clauses = set(annex_a_ids()), clause_ids()

    def store(data):
        (run_dir / "inputs").mkdir(parents=True, exist_ok=True)
        shutil.copy2(soa, run_dir / "inputs" / f"soa_original{soa.suffix.lower()}")
        rows = [{"control_id": control_id(e["control_id_raw"], annex, clauses),
                 "control_id_raw": str(e["control_id_raw"]).strip(), "applicable": e["applicable"],
                 "applicable_raw": e["applicable_raw"], "exclusion_reason": e["exclusion_reason"] or None,
                 "implemented": e["implemented"]} for e in data]
        out = run_dir / "soa_parsed.json"
        out.write_text(json.dumps(rows, indent=2, ensure_ascii=False))
        listed = {r["control_id"] for r in rows}
        missing = [c.split(": ")[1] for c in annex_a_ids() if c not in listed]
        count = lambda k, v: sum(1 for r in rows if r[k] is v)  # noqa: E731
        summary = (f"{len(rows)} controls; applicable {count('applicable', True)}, not applicable "
                   f"{count('applicable', False)}, unclear {count('applicable', None)} (asked in full); implemented "
                   f"{count('implemented', True)}, not implemented {count('implemented', False)}, unknown "
                   f"{count('implemented', None)}; Annex A controls the SoA does not list: "
                   f"{', '.join(missing) if missing else 'none'}")
        return out, summary

    audit.record_agent_output(
        log_path=audit.run_log(run_dir), log_dir=run_dir / "judgement_log", step="record_soa",
        args={"run_dir": str(run_dir), "soa": str(soa)}, file=args.draft, validate=problems_in, store=store,
        model=args.model, prompts=(PROMPT,), extra_inputs=(soa,))


if __name__ == "__main__":
    main()
