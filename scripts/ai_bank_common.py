"""
Helpers shared by the AI RMF bank scripts: loading the parsed sources, row ids, which roles an AI area allows, and
the foundation subcategories.

Why:       every AI step reads the same parsed sources and rules; loading them in one place keeps the steps consistent.
Called by: prepare_ai_bank, record_bank, ai_mapping, ai_questions, ai_external, pick_questions
           (imported, never run)
Input:     data/ai/ (AI RMF core, AI areas, rules)
Output:    -
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_CORE, REPO_ROOT  # noqa: E402

def load_json(path: Path):
    """A JSON file the AI bank steps need; exits naming the file if it cannot be read."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit(f"[ai_bank] ERROR: cannot read {Path(path).name} ({path}): {e}")


def row_id(area: str, subcategory: str) -> str:
    """The id of one mapping row (AI area x subcategory) in the area question bank."""
    return f"{area}|{subcategory}"


def area_roles(area: dict, qrules: dict, scope_rules: dict) -> list[str]:
    """Roles an area question may carry: the area's applies_to, plus `none` for areas every client gets."""
    roles = list(qrules["definitions"]["area_roles"][area["applies_to"]])
    return (["none"] if area["id"] in scope_rules["ai_area_rules"]["always"] else []) + roles


def core_subcategories(core: dict) -> list[dict]:
    """Every subcategory of ai_rmf_core.json, flattened from its functions (GOVERN, MAP, MEASURE, MANAGE order)."""
    return [s for f in core["functions"] for s in f["subcategories"]]


def load_inputs() -> dict:
    """Reference data every validator and every prepare mode needs. Fails early with a pointer to the step that creates it."""
    if not AI_CORE.is_file():
        sys.exit(f"[ai_bank] ERROR: {AI_CORE} not found. Run parse_ai_rmf_sources.py first.")
    core = load_json(AI_CORE)
    return {"core": core, "subs": {s["subcategory_id"]: s for s in core_subcategories(core)}}


def foundation_subcategories(rules: dict, inp: dict) -> list[str]:
    """Subcategories asked once for the organisation, never mapped to an AI area: all of the foundation functions, plus
    the single subcategories listed in foundation.subcategories."""
    extra = set(rules["foundation"]["subcategories"])
    return [sid for sid, s in inp["subs"].items() if s["function"] in rules["foundation"]["functions"] or sid in extra]


def rel(path: Path) -> str:
    """Path relative to the repo root when inside it (always the case outside tests)."""
    try:
        return str(Path(path).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)
