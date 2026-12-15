"""
Works out the priority (Critical / High / Medium / Low) that the AI usages give an AI RMF outcome, for the Priority
column of the AI RMF profile, and the AI usages it comes from (for the profile's Notes and the report's window).

Why:       findings need an order of importance. Taking it from the client's own AI usage sheet (what goes wrong with
           each usage, and how badly) makes it reflect their risk, not a generic ranking.
Called by: score.py (an AI RMF row a usage reaches takes this; one no usage reaches keeps its intake priority)
Input:     the client's AI usage sheet (score.py read_usages), data/common/scoring_rules.json (priority),
           data/ai/ai_systems_sheet.json, the accepted mapping (mapping_context)
Output:    priorities returned to the caller; no files written

  usage_impacts(usage, rules)    one AI usage -> {impact: (level, [(column, value)] the answers that set it)}
  usage_level(usage, rules)      its highest level over all impacts, and the answers that set it
  outcome_level(...)             (level or None, why) of one outcome (its subcategories and impacts); why is a list of
                                 ("system", name, detail); None: no usage reaches it
  mapping_context()              the mapping rows per subcategory and the foundation subcategories

The rules (decided by the user 2026-12-15):
- Each impact column of the sheet gives a level (scoring_rules.json priority.ai_systems.band_levels; a blank one
  counts as `blank`) and counts on the impacts in counts_on: legal on data and people, reputation on people and
  operations, financial loss on operations. A usage's level on an impact is the highest of the columns counting on it.
- A usage reaches the AI areas its row names (ai_systems_sheet.json: the Area, `always`, the assets choice, `reach`);
  a legacy row, the areas marked Yes. It reaches a subcategory through those areas' mapping rows; a foundation
  subcategory outside GOVERN is reached by every usage. GOVERN is not scored here: score.py borrows its priority
  through the dependency tree.
- An outcome reached by usages takes the worst of them, each on the outcome's own impacts (the impacts the row marks,
  else its sector's). A usage on several rows (one per area) counts once.
- An asset that holds IP: a usage that holds assets (the assets choice is not "No") and whose Data impact is the IP
  choice (ai_systems_sheet.json ip) puts the systems and assets impact at ip_asset_level on the subcategories it
  reaches through its assets choice.

A usage is {"name": ..., "layout": "current" or "legacy", "area": the usage's AI area id or None, "areas": [AI area
ids it reaches], "asset_areas": [the AI areas its assets choice reaches], "answers": {column: the value as written}}.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_SYSTEMS_SHEET, SCORING_RULES  # noqa: E402
from ai_bank_common import load_inputs  # noqa: E402
from ai_questions import question_context  # noqa: E402


def load_rules() -> dict:
    """The AI usage priority rules (scoring_rules.json priority.ai_systems), checked against the AI usage sheet's
    bands, the current layout's and the legacy one's, so the two files cannot drift apart."""
    p = json.loads(SCORING_RULES.read_text(encoding="utf-8"))["priority"]
    ai = p["ai_systems"]
    sheet = json.loads(AI_SYSTEMS_SHEET.read_text(encoding="utf-8"))
    bands = {"current": sheet["criticality"], "legacy": sheet.get("legacy", {}).get("criticality", {})}
    every = {h: b for layout in bands.values() for h, b in layout.items()}
    if set(ai["band_levels"]) != set(every) or any(len(ai["band_levels"][h]) != len(b) for h, b in every.items()):
        sys.exit("[ai_priority] ERROR: scoring_rules.json priority.ai_systems.band_levels must have one level per band "
                 "of ai_systems_sheet.json criticality (and legacy criticality)")
    if set(ai["counts_on"]) != set(every) or any(set(v) - set(p["impacts"]) for v in ai["counts_on"].values()):
        sys.exit("[ai_priority] ERROR: scoring_rules.json priority.ai_systems.counts_on must name, for each column of "
                 "ai_systems_sheet.json criticality (and legacy criticality), impacts of priority.impacts")
    return {"levels": p["levels"], "band_levels": ai["band_levels"], "blank": ai["blank"],
            "counts_on": ai["counts_on"], "ip": sheet["ip"], "ip_level": ai["ip_asset_level"], "bands": bands}


def highest(levels, rules: dict) -> str:
    return max(levels, key=rules["levels"].index)


def usage_impacts(usage: dict, rules: dict) -> dict[str, tuple[str, list[tuple[str, str]]]]:
    """{impact: (the usage's level on it, [(column, value)] of the columns at that level; value "" for a blank)}."""
    found = {}
    for header, bands in rules["bands"][usage.get("layout", "current")].items():
        answer = str(usage.get("answers", {}).get(header) or "").strip()
        level = rules["band_levels"][header][bands.index(answer)] if answer in bands else rules["blank"]
        for impact in rules["counts_on"][header]:
            found.setdefault(impact, []).append((level, header, answer if answer in bands else ""))
    out = {}
    for impact, entries in found.items():
        top = highest([lvl for lvl, _, _ in entries], rules)
        out[impact] = (top, [(h, a) for lvl, h, a in entries if lvl == top])
    return out


def usage_level(usage: dict, rules: dict) -> tuple[str, list[tuple[str, str]]]:
    """(the usage's highest level over all its impacts, [(column, value)] that set it)."""
    per = usage_impacts(usage, rules)
    top = highest([lvl for lvl, _ in per.values()], rules)
    return top, list(dict.fromkeys(c for lvl, cols in per.values() if lvl == top for c in cols))


def holds_ip(usage: dict, rules: dict) -> bool:
    return bool(usage.get("asset_areas")) and \
        str(usage.get("answers", {}).get(rules["ip"]["column"]) or "").strip() == rules["ip"]["value"]


def reached_areas(subcategories, ctx: dict) -> set:
    return {r["area"] for sid in subcategories for r in ctx["rows"].get(sid, {}).values()}


def outcome_level(subcategories, impacts, usages: list[dict], ctx: dict,
                  rules: dict | None = None) -> tuple[str | None, list]:
    """(level, why) of one outcome (a questionnaire row: its subcategories and its impacts); see the module header.
    None if no usage reaches it."""
    rules = rules or load_rules()
    subs = list(subcategories)
    if not usages or not impacts or any(s.startswith("GOVERN") for s in subs):
        return None, []
    foundation = any(s in ctx["foundation"] for s in subs)
    areas = reached_areas(subs, ctx)
    per_name = {}
    for u in usages:
        if not (foundation or set(u.get("areas") or []) & areas):
            continue
        per = dict(usage_impacts(u, rules))
        if "assets" in impacts and holds_ip(u, rules) and set(u["asset_areas"]) & areas:
            per["assets"] = (highest([per.get("assets", (rules["levels"][0], []))[0], rules["ip_level"]], rules),
                             [(rules["ip"]["column"], rules["ip"]["value"])])
        own = [per[i] for i in impacts if i in per]
        if not own:
            continue
        level = highest([lvl for lvl, _ in own], rules)
        cols = list(dict.fromkeys(c for lvl, cs in own if lvl == level for c in cs))
        name = u.get("name", "")
        if name not in per_name or rules["levels"].index(level) > rules["levels"].index(per_name[name][0]):
            per_name[name] = (level, ("system", name, {"columns": cols, "area": u.get("area")}))
    if not per_name:
        return None, []
    level = highest([lvl for lvl, _ in per_name.values()], rules)
    return level, [w for lvl, w in per_name.values() if lvl == level]


def reach(ctx: dict) -> dict[str, list[tuple[str, list]]]:
    """{subcategory: [(area, the area's impacts)]} from the mapping rows."""
    return {sid: [(r["area"], r["impact"]) for r in rows.values()] for sid, rows in ctx["rows"].items()}


def mapping_context() -> dict:
    """{"rows": the accepted mapping's rows per subcategory, "foundation": the foundation subcategories}."""
    ctx = question_context(load_inputs())
    return {"rows": ctx["rows"], "foundation": ctx["foundation"]}
