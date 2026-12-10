"""
Decides how much to ask for each CSF subcategory, for this organisation: in full, what goes beyond its certification,
or evidence only. Fixed rules, no agent.

Why:       a certification already covers part of the CSF. The question type and confidence are hidden columns for
           the assessor (every subcategory is one row, whatever its type); they tell Stage 2 where the certification's
           evidence may be enough. This applies the policy in data/csf/scope_rules.json to each client's certifications.
           The ISO 27001 SoA is not read here (decided by the user 2026-12-05): it is evidence, read in Stage 2.
Called by: /csf-questionnaire (step 2)
Input:     <run_dir>/csf_intake_<org>.json (sector, certifications), the crosswalks, data/csf/scope_rules.json (the policy)
Output:    <run_dir>/csf_scope.json: per subcategory the question type, why, the confidence, the related controls and
           sector_bump

Usage: .venv/bin/python ./scripts/compute_scope.py <run_dir>

Question types: full_discovery (ask from scratch), confirmatory (a certification held should cover it: its evidence
may be enough).

For each subcategory it works out a STATE (a fact) and looks up its type in scope_rules.json `states`:
  GOVERN                                     govern
  no certification / no related control      no_cert / no_mapping
  related controls of a certification held   mapped
With several certifications, the most demanding type wins. `sector_bumps` mark the subcategories that matter most in
the client's sector (sector_bump: true): not used for priority for now (data/csf/scope_rules.json).
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (CERT_FILES, CROSSWALK_DIRS, CSF_CORE, CSF_FUNCTION_ORDER, SCOPE_RULES, SEVERITY_ORDER,  # noqa: E402
                    load_csf_intake, run_file)
import audit  # noqa: E402


def load_rules() -> dict:
    """scope_rules.json, checked: every state has a known question type, every function state exists."""
    rules = json.loads(SCOPE_RULES.read_text())
    states = rules["states"]
    bad = [n for n, s in states.items() if s["type"] not in SEVERITY_ORDER]
    bad += [s for s in rules["function_states"].values() if s not in states]
    if bad:
        sys.exit(f"[compute_scope] ERROR: {SCOPE_RULES.name} refers to unknown types/states: {bad}")
    return rules


def cert_state(sid: str, crosswalk: dict) -> str:
    """The state of one subcategory for one certification held."""
    return "mapped" if crosswalk["csf_to_controls"].get(sid) else "no_mapping"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir")
    run_dir = Path(parser.parse_args().run_dir)

    intake = load_csf_intake(run_dir)
    sector, certs = intake["sector"], intake["certs"]
    ev = audit.begin(audit.run_log(run_dir), "compute_scope", {"sector": sector, "certs": certs})
    inputs = [run_file(run_dir, "csf_intake"), CSF_CORE, SCOPE_RULES]

    rules = load_rules()
    rank = lambda state: SEVERITY_ORDER.index(rules["states"][state]["type"])  # noqa: E731
    bumps = set(rules["sector_bumps"].get(sector, []))
    crosswalks = {c: json.loads((CROSSWALK_DIRS[CERT_FILES[c]] / CERT_FILES[c]).read_text()) for c in certs}

    scope = []
    for sub in json.loads(CSF_CORE.read_text())["subcategories"]:
        sid = sub["subcategory_id"]
        if sub["subcategory_text"].startswith("[Withdrawn"):
            continue
        controls = sorted({c for cw in crosswalks.values() for c in cw["csf_to_controls"].get(sid, [])})
        if sid[:2] in rules["function_states"]:
            state, cert = rules["function_states"][sid[:2]], ""
        elif not certs:
            state, cert, controls = "no_cert", "", []
        else:
            state, cert = max(((cert_state(sid, crosswalks[c]), c) for c in certs), key=lambda r: rank(r[0]))

        policy = rules["states"][state]
        scope.append({"subcategory_id": sid, "question_type": policy["type"], "state": state,
                      "reason": policy["reason"].format(cert=cert), "confidence": policy["confidence"],
                      "mapped_controls": controls,
                      "sector_bump": sid in bumps})

    scope.sort(key=lambda e: (CSF_FUNCTION_ORDER.get(e["subcategory_id"][:2], 99), e["subcategory_id"]))
    out = run_file(run_dir, "csf_scope")
    out.write_text(json.dumps(scope, indent=2, ensure_ascii=False))
    counts = Counter(e["question_type"] for e in scope)
    summary = " | ".join(f"{t}: {counts.get(t, 0)}" for t in SEVERITY_ORDER)
    print(f"[compute_scope] {len(scope)} subcategories → {out}\n[compute_scope] {summary}", file=sys.stderr)
    ev.finish(inputs=inputs, outputs=[out], detail=summary)


if __name__ == "__main__":
    main()
