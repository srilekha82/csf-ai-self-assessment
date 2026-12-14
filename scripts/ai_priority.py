"""
Works out the priority (Critical / High / Medium / Low) of each AI RMF subcategory, for the Priority column of the AI
RMF profile, and the AI usages it comes from (for the profile's Notes and the report's window).

Why:       findings need an order of importance. Taking it from the client's own AI usage sheet (what could go wrong
           with each usage) makes it reflect their risk, not a generic ranking.
Called by: score.py (it takes the higher of this and the row's impact priority)
Input:     the client's AI usage sheet (score.py read_usages), data/common/scoring_rules.json (priority),
           data/ai/ai_systems_sheet.json, the accepted mapping (mapping_context)
Output:    priorities returned to the caller; no files written

  usage_level(usage, rules)      one AI usage -> (its level, [(column, value)] the columns that set it)
  system_level(usage, rules)     its level only
  subcategory_levels(...)        {subcategory: (level or None, why)}: why is a list of ("system", name, detail) or
                                 ("floor", None, None); None: no usage reaches it, so the row keeps its own priority
  subcategory_priorities(...)    {subcategory: level or None} for the subcategories in the client's questionnaire
  mapping_context()              the mapping rows per subcategory and the foundation subcategories

The rules (decided by the user 2026-12-14):
- A usage's level is the highest level of its impact columns (scoring_rules.json priority.ai_systems.band_levels); a
  blank one counts as `blank`. The columns at that level are kept, so the Notes can say which answer set it.
- A usage reaches the AI areas its row names (ai_systems_sheet.json: the Area, `always`, the assets choice, `reach`);
  a legacy row, the areas marked Yes. A subcategory reached through those areas' mapping rows takes the highest level
  among the usages that reach it.
- GOVERN and the foundation subcategories take the level most usages have (a tie: the higher), not the worst one. A
  usage on several rows (one per area) counts once, at its highest level.
- No usage reaches it (or none is listed): no level here, so the row keeps its own impact priority.
- The sector floor (priority.ai_systems.floor) raises rows reached through an area with the floor's impact, and its
  subcategories, to the sector's level.

A usage is {"name": ..., "layout": "current" or "legacy", "area": the usage's AI area id or None, "areas": [AI area
ids it reaches], "answers": {criticality column: the value as written in the sheet}}.
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_SYSTEMS_SHEET, SCORING_RULES  # noqa: E402
from ai_bank_common import load_inputs  # noqa: E402
from ai_questions import question_context  # noqa: E402


def load_rules() -> dict:
    """The AI usage priority rules (scoring_rules.json priority.ai_systems), checked against the AI usage sheet's
    bands, the current layout's and the legacy one's, so the two files cannot drift apart. The floor's sectors and
    their levels come from priority.impacts."""
    p = json.loads(SCORING_RULES.read_text())["priority"]
    ai = p["ai_systems"]
    sheet = json.loads(AI_SYSTEMS_SHEET.read_text())
    bands = {"current": sheet["criticality"], "legacy": sheet.get("legacy", {}).get("criticality", {})}
    every = {h: b for layout in bands.values() for h, b in layout.items()}
    if set(ai["band_levels"]) != set(every) or any(len(ai["band_levels"][h]) != len(b) for h, b in every.items()):
        sys.exit("[ai_priority] ERROR: scoring_rules.json priority.ai_systems.band_levels must have one level per band "
                 "of ai_systems_sheet.json criticality (and legacy criticality)")
    floor = {**ai["floor"], "levels": p["impacts"][ai["floor"]["impact"]]["levels"]}
    return {"levels": p["levels"], "band_levels": ai["band_levels"], "blank": ai["blank"], "sector_floor": floor,
            "bands": bands}


def highest(levels, rules: dict) -> str:
    return max(levels, key=rules["levels"].index)


def usage_level(usage: dict, rules: dict) -> tuple[str, list[tuple[str, str]]]:
    """(the usage's level, [(column, value)] of the columns at that level; value "" for a blank one)."""
    found = []
    for header, bands in rules["bands"][usage.get("layout", "current")].items():
        answer = str(usage.get("answers", {}).get(header) or "").strip()
        level = rules["band_levels"][header][bands.index(answer)] if answer in bands else rules["blank"]
        found.append((level, header, answer if answer in bands else ""))
    top = highest([lvl for lvl, _, _ in found], rules)
    return top, [(h, a) for lvl, h, a in found if lvl == top]


def system_level(usage: dict, rules: dict) -> str:
    return usage_level(usage, rules)[0]


def most_usages(levels: list[str], rules: dict) -> str:
    """The level most usages have; a tie goes to the higher level."""
    counts = Counter(levels)
    return max(counts, key=lambda lvl: (counts[lvl], rules["levels"].index(lvl)))


def reach(ctx: dict) -> dict[str, list[tuple[str, list]]]:
    """{subcategory: [(area, the area's impacts)]} from the mapping rows."""
    return {sid: [(r["area"], r["impact"]) for r in rows.values()] for sid, rows in ctx["rows"].items()}


def subcategory_levels(subcategories, usages: list[dict], sector: str, client_areas, ctx: dict,
                       rules: dict | None = None) -> dict[str, tuple[str | None, list]]:
    """Priority per subcategory in the client's questionnaire (`subcategories`), with why; see the module header."""
    rules = rules or load_rules()
    scored = []
    for u in usages:
        level, cols = usage_level(u, rules)
        scored.append((set(u.get("areas") or []), level, ("system", u.get("name", ""),
                                                          {"columns": cols, "area": u.get("area")})))

    def why_at(level: str, entries) -> list:
        out = []
        for lvl, w in entries:
            if lvl == level and w[1] not in [x[1] for x in out]:
                out.append(w)
        return out

    org = None
    if scored:
        per_name = {}
        for _, lvl, w in scored:
            if w[1] not in per_name or rules["levels"].index(lvl) > rules["levels"].index(per_name[w[1]][0]):
                per_name[w[1]] = (lvl, w)
        level = most_usages([lvl for lvl, _ in per_name.values()], rules)
        org = (level, why_at(level, list(per_name.values())))
    floor = rules["sector_floor"] if sector in rules["sector_floor"]["levels"] else None
    floor_level = floor["levels"][sector] if floor else None
    reached, client_areas = reach(ctx), set(client_areas)
    out = {}
    for sid in subcategories:
        rows = reached.get(sid, [])
        if sid.startswith("GOVERN") or sid in ctx["foundation"]:
            level, why = org or (None, [])
        else:
            areas = {a for a, _ in rows}
            found = [(lvl, w) for usage_areas, lvl, w in scored if usage_areas & areas]
            level = highest([lvl for lvl, _ in found], rules) if found else None
            why = why_at(level, found) if found else []
            if floor and any(floor["impact"] in imp for a, imp in rows if a in client_areas):
                level, why = raise_to(level, why, floor_level, rules)
        if floor and sid in floor["subcategories"]:
            level, why = raise_to(level, why, floor_level, rules)
        out[sid] = (level, why)
    return out


def raise_to(level: str | None, why: list, floor: str, rules: dict) -> tuple[str, list]:
    """The sector floor: a level below it, or none, is raised to it (a higher level stays)."""
    if level is None or rules["levels"].index(level) < rules["levels"].index(floor):
        return floor, [("floor", None, None)]
    return level, why


def subcategory_priorities(subcategories, usages: list[dict], sector: str, client_areas, ctx: dict,
                           rules: dict | None = None) -> dict[str, str | None]:
    """Priority per subcategory in the client's questionnaire (`subcategories`); see the module header."""
    return {sid: level for sid, (level, _) in
            subcategory_levels(subcategories, usages, sector, client_areas, ctx, rules).items()}


def mapping_context() -> dict:
    """{"rows": the accepted mapping's rows per subcategory, "foundation": the foundation subcategories}."""
    ctx = question_context(load_inputs())
    return {"rows": ctx["rows"], "foundation": ctx["foundation"]}
