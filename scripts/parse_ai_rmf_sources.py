"""
Reads the AI RMF sources (PDFs you download) into data the other scripts use. No judgement.

Why:       the AI RMF Playbook is a PDF, which scripts and agents cannot use reliably. This turns it once into JSON, checked against the expected counts, so the bank build always works from the same text.
Called by: /build-ai-bank (step 3), /ai-mapping (step 1)
Input:     data/ai/source/: the AI RMF Playbook
Output:    data/ai/ai_rmf_core.json

Usage: .venv/bin/python ./scripts/parse_ai_rmf_sources.py [--source-dir DIR] [--output-dir DIR] [--force]

Up to date (prints so, reads nothing) when the output exists and records the SHA-256 of the Playbook on disk; --force
reads the PDF anyway.

ai_rmf_core.json holds the 4 functions and 72 subcategories, each with its suggested actions. What the parse must find:
the functions of data/ai/scope_rules.json (function_order, also the order they are written in) and the Playbook's
record_count in data/metadata.json; any mismatch stops the run and nothing is written.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).parent))
from config import AI, AI_BUILD, AI_CORE, AI_FUNCTION_ORDER, AI_PLAYBOOK, AI_SOURCE, DATA, METADATA  # noqa: E402
import audit  # noqa: E402

SUB_RE = re.compile(r"^((GOVERN|MAP|MEASURE|MANAGE) (\d+)\.(\d+))\s*$")
FUNCTION_RE = re.compile(r"^(Govern|Map|Measure|Manage)\s*$")   # function heading, followed by its one-line statement
PAGE_NO_RE = re.compile(r"^\d+ of \d+$")
BULLET_RE = re.compile(r"^[•▪◦·]\s*")
SECTIONS = ("About", "Suggested Actions", "Transparency & Documentation")


def clean(text: str) -> str:
    """One line of text: soft hyphens (U+00AD, left by the PDFs' line breaks) removed, whitespace collapsed."""
    return re.sub(r"\s+", " ", (text or "").replace("­", "")).strip()


# ── Playbook ────────────────────────────────────────────────────────────────

def parse_playbook(pdf_path: Path) -> list[dict]:
    """Functions (in Playbook page order), each with its description and its subcategories."""
    with pdfplumber.open(pdf_path) as pdf:
        lines = [l for p in pdf.pages for l in (p.extract_text() or "").split("\n")]
    lines = [l for l in lines if not PAGE_NO_RE.match(l.strip())]

    starts = [(i, SUB_RE.match(l.strip())) for i, l in enumerate(lines)]
    starts = [(i, m) for i, m in starts if m]
    # A function heading counts only when the next subcategory after it belongs to that function (skips stray words).
    headings = []
    for i, l in enumerate(lines):
        fm = FUNCTION_RE.match(l.strip())
        nxt = next((m for j, m in starts if j > i), None)
        if fm and nxt and nxt.group(2) == fm.group(1).upper():
            headings.append((i, fm.group(1)))
    functions = {}
    for i, name in headings:
        first = next(j for j, _ in starts if j > i)
        functions[name.upper()] = {"id": name.upper(), "name": name, "description": clean(" ".join(lines[i + 1:first])),
                                   "subcategories": []}
    breaks = sorted([i for i, _ in starts] + [i for i, _ in headings])
    for i, m in starts:
        end = next((b for b in breaks if b > i), len(lines))
        block = lines[i + 1:end]
        idx = {name: block.index(name) for name in SECTIONS if name in block}
        if len(idx) < len(SECTIONS):
            raise ValueError(f"{m.group(1)}: missing section(s) {sorted(set(SECTIONS) - set(idx))}")
        outcome = clean(" ".join(block[:idx["About"]]))
        preamble, actions = [], []
        for l in block[idx["Suggested Actions"] + 1:idx["Transparency & Documentation"]]:
            if BULLET_RE.match(l):
                actions.append(BULLET_RE.sub("", l))
            elif actions:
                actions[-1] += " " + l.strip()
            else:
                preamble.append(l.strip())
        if m.group(2) not in functions:
            raise ValueError(f"{m.group(1)}: no '{m.group(2).title()}' function heading before it")
        functions[m.group(2)]["subcategories"].append({
            "subcategory_id": m.group(1),
            "function": m.group(2),
            "outcome": outcome,
            "actions_preamble": clean(" ".join(preamble)),
            "suggested_actions": [clean(a) for a in actions if clean(a)],
        })
    return list(functions.values())


# ── checks against the expected functions and count ─────────────────────────

def check_playbook(functions: list[dict], expected: dict) -> list[str]:
    """Problems with the parsed Playbook: the functions and the subcategory count expected, no duplicate ids, every
    function with a description, every subcategory with an outcome and suggested actions."""
    errors = []
    if sorted(f["id"] for f in functions) != sorted(expected["functions"]):
        errors.append(f"Playbook: found functions {[f['id'] for f in functions]}, expected {expected['functions']}")
    errors += [f"Playbook {f['id']}: no function description" for f in functions if len(f["description"]) < 20]
    subs = [s for f in functions for s in f["subcategories"]]
    if len(subs) != expected["subcategories"]:
        errors.append(f"Playbook: found {len(subs)} subcategories, expected {expected['subcategories']}")
    ids = [s["subcategory_id"] for s in subs]
    if len(set(ids)) != len(ids):
        errors.append("Playbook: duplicate subcategory ids")
    errors += [f"Playbook {s['subcategory_id']}: no outcome text" for s in subs if len(s["outcome"]) < 20]
    errors += [f"Playbook {s['subcategory_id']}: no suggested actions" for s in subs if not s["suggested_actions"]]
    return errors


def up_to_date(playbook: Path, out: Path) -> bool:
    """The output exists and records the Playbook's current hash."""
    core_path = out / AI_CORE.name
    return core_path.is_file() and json.loads(core_path.read_text(encoding="utf-8")).get("source_sha256_16") == audit.sha(playbook)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", default=str(AI_SOURCE))
    parser.add_argument("--output-dir", default=str(AI))
    parser.add_argument("--force", action="store_true", help="read the PDFs even if the outputs are up to date")
    args = parser.parse_args()

    src, out = Path(args.source_dir), Path(args.output_dir)
    expected = {"functions": list(AI_FUNCTION_ORDER),
                "subcategories": json.loads(METADATA.read_text(encoding="utf-8"))[AI_PLAYBOOK.relative_to(DATA).as_posix()]["record_count"]}
    ev = audit.begin(AI_BUILD / "audit.jsonl", "parse_ai_rmf_sources", {"source_dir": str(src), "output_dir": str(out)})

    playbook = src / AI_PLAYBOOK.name
    if not playbook.is_file():
        ev.fail(f"[parse_ai_rmf_sources] ERROR: source file missing (see data/ai/source/README.md): {playbook}")
    inputs = [playbook]
    if not args.force and up_to_date(playbook, out):
        print("[parse_ai_rmf_sources] up to date: the output was read from this exact Playbook (--force to read it "
              "again)")
        ev.finish(inputs=inputs, detail="up to date")
        return

    try:
        functions = parse_playbook(playbook)
    except ValueError as e:
        ev.fail(f"[parse_ai_rmf_sources] ERROR: Playbook: {e}", inputs)
    order = expected["functions"]
    functions.sort(key=lambda f: order.index(f["id"]) if f["id"] in order else len(order))   # AI RMF order, not page order
    errors = check_playbook(functions, expected)
    subs = [s for f in functions for s in f["subcategories"]]

    if errors:
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        ev.fail(f"[parse_ai_rmf_sources] {len(errors)} problems, nothing written: {errors[:2]}", inputs)

    out.mkdir(parents=True, exist_ok=True)
    core_path = out / AI_CORE.name
    core_path.write_text(json.dumps({"source": playbook.name, "source_sha256_16": audit.sha(playbook),
                                     "functions": functions}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[parse_ai_rmf_sources] {len(functions)} functions, {len(subs)} subcategories → {core_path.name}")
    ev.finish(inputs=inputs, outputs=[core_path], detail=f"{len(subs)} subcategories")


if __name__ == "__main__":
    main()
