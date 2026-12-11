"""
Works out the priority (Critical / High / Medium / Low) of each AI RMF subcategory, for the Priority column of the AI
RMF profile, and the AI systems it comes from (for the profile's Notes).

Why:       findings need an order of importance. Taking it from the client's own AI systems sheet (how critical each
           system is) makes it reflect their risk, not a generic ranking.
Called by: score.py (it takes the higher of this and the row's impact priority)
Input:     the client's AI systems sheet, data/common/scoring_rules.json (priority), data/ai/ai_systems_sheet.json, the accepted
           mapping (mapping_context)
Output:    priorities returned to the caller; no files written

  system_level(system, rules)    one row of the client's AI systems sheet -> its criticality level
  subcategory_levels(...)        {subcategory: (level, why)}: why is a list of ("system", name), ("unknown", None)
                                 or ("floor", None)
  subcategory_priorities(...)    {subcategory: level} for the subcategories in the client's questionnaire
  mapping_context()              the mapping rows per subcategory and the foundation subcategories

Rules: data/common/scoring_rules.json `priority` (`levels`, `ai_systems`; the floor's sectors and levels are those of
`impacts` for the floor's impact). Criticality bands: data/ai/ai_systems_sheet.json `criticality`.
An AI system is {"name": ..., "areas": [AI area ids], "<criticality column>": "<band as written in the sheet>"}.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_SYSTEMS_SHEET, SCORING_RULES  # noqa: E402
from ai_bank_common import load_inputs  # noqa: E402
from ai_questions import question_context  # noqa: E402


def load_rules() -> dict:
    """The AI system priority rules (scoring_rules.json priority.ai_systems), checked against the AI systems sheet's
    bands so the two files cannot drift apart. The floor's sectors and their levels come from priority.impacts."""
    p = json.loads(SCORING_RULES.read_text())["priority"]
    ai = p["ai_systems"]
    bands = json.loads(AI_SYSTEMS_SHEET.read_text())["criticality"]
    if set(ai["band_levels"]) != set(bands) or any(len(ai["band_levels"][h]) != len(b) for h, b in bands.items()):
        sys.exit("[ai_priority] ERROR: scoring_rules.json priority.ai_systems.band_levels must have one level per band "
                 "of ai_systems_sheet.json criticality")
    floor = {**ai["floor"], "levels": p["impacts"][ai["floor"]["impact"]]["levels"]}
    return {"levels": p["levels"], "band_levels": ai["band_levels"], "blank": ai["blank"], "sector_floor": floor,
            "bands": bands}


def highest(levels, rules: dict) -> str:
    return max(levels, key=rules["levels"].index)


def system_level(system: dict, rules: dict) -> str:
    """Highest level among the system's answers; a blank or unrecognised band counts as `blank`."""
    out = []
    for header, bands in rules["bands"].items():
        answer = str(system.get(header) or "").strip()
        out.append(rules["band_levels"][header][bands.index(answer)] if answer in bands else rules["blank"])
    return highest(out, rules)


def reach(ctx: dict) -> dict[str, list[tuple[str, list]]]:
    """{subcategory: [(area, the area's impacts)]} from the mapping rows."""
    return {sid: [(r["area"], r["impact"]) for r in rows.values()] for sid, rows in ctx["rows"].items()}


def subcategory_levels(subcategories, systems: list[dict], sector: str, client_areas, ctx: dict,
                       rules: dict | None = None) -> dict[str, tuple[str, list]]:
    """Priority per subcategory in the client's questionnaire (`subcategories`), with why; see load_rules()."""
    rules = rules or load_rules()
    levels = [(set(s.get("areas") or []), system_level(s, rules), s.get("name", "")) for s in systems]

    def top(found: list) -> tuple[str, list]:
        """The highest level among (level, system name or None) pairs, with the systems at it (None: an area no
        system is marked with); nothing found counts as the blank level."""
        found = found or [(rules["blank"], None)]
        level = highest([lvl for lvl, _ in found], rules)
        return level, list(dict.fromkeys(("system", n) if n is not None else ("unknown", None)
                                         for lvl, n in found if lvl == level))

    org = top([(lvl, name) for _, lvl, name in levels])
    floor = rules["sector_floor"] if sector in rules["sector_floor"]["levels"] else None
    floor_level = floor["levels"][sector] if floor else None
    reached, client_areas = reach(ctx), set(client_areas)
    out = {}
    for sid in subcategories:
        if sid.startswith("GOVERN") or sid in ctx["foundation"]:
            level, why = org
        else:
            rows = [(a, imp) for a, imp in reached.get(sid, []) if a in client_areas]
            found = []
            for area in sorted({a for a, _ in rows}):
                found += [(lvl, name) for areas, lvl, name in levels if area in areas] or [(rules["blank"], None)]
            level, why = top(found)
            if floor and any(floor["impact"] in imp for _, imp in rows):
                level, why = raise_to(level, why, floor_level, rules)
        if floor and sid in floor["subcategories"]:
            level, why = raise_to(level, why, floor_level, rules)
        out[sid] = (level, why)
    return out


def raise_to(level: str, why: list, floor: str, rules: dict) -> tuple[str, list]:
    """The sector floor: a level below it is raised to it (a higher level stays)."""
    return (floor, [("floor", None)]) if rules["levels"].index(level) < rules["levels"].index(floor) else (level, why)


def subcategory_priorities(subcategories, systems: list[dict], sector: str, client_areas, ctx: dict,
                           rules: dict | None = None) -> dict[str, str]:
    """Priority per subcategory in the client's questionnaire (`subcategories`); see load_rules()."""
    return {sid: level for sid, (level, _) in
            subcategory_levels(subcategories, systems, sector, client_areas, ctx, rules).items()}


def mapping_context() -> dict:
    """{"rows": the accepted mapping's rows per subcategory, "foundation": the foundation subcategories}."""
    ctx = question_context(load_inputs())
    return {"rows": ctx["rows"], "foundation": ctx["foundation"]}
