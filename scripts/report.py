"""
Writes the reports of a self-rated run: a hub page, a CSF 2.0 report and an AI RMF 1.0 report, from the two final
profiles.

Why:       the profiles are long spreadsheets. The pages show where the organisation stands (spider charts, a
           heatmap per framework), what matters most (key points) and what to do next (the roadmap, roadmap.py), and
           open offline in any browser.
Called by: /report, or from the shell
Input:     <run_dir>/csf_profile_<Org>_self_rated.xlsx, ai_rmf_profile_<Org>_self_rated.xlsx and profile_data.json
           (score.py --accept), and tool_version.json (check_bank_age.py: the version and the questions' date, shown
           on the hub when the run has it), nothing else of the run; data/common/roadmap_rules.json, report_pages.json,
           report_style.json, scoring_rules.json (priority levels, target_levels), profile_sheets.json (the
           profiles' columns), dependencies.json; templates/report/ (the page
           layouts, style and script). The audit line lists every one of them, the dependency tree included.
Output:    <run_dir>/report/: hub_<Org>_self_rated.html, csf_report_<Org>_self_rated.html,
           ai_rmf_report_<Org>_self_rated.html, and copies of the two profiles the pages link to. A rerun replaces them.

Usage: .venv/bin/python ./scripts/report.py <run_dir>

Each page is one self-contained HTML file: the charts are SVG drawn here, the tabs and clicks plain JavaScript, no
outside library or web font. The hub, what to act on first: the self-rated line, a line per framework at a glance (with how many
outcomes were rated with their category, when any was), key points
(CSF before AI RMF: top gaps per framework, External AI threats, the levels to check), the roadmap summary, then spider charts (CSF by function, AI RMF
by category; the average current and target level per spoke, to one decimal, an outcome above its target counted at its
current level; a spoke with no included outcome is left off and named; in the function colours) and the links. A framework report: the heatmap
tab (a slice per category, a ring per level, "x of y" per cell; a cell's window also counts the category's outcomes rated
with it) and the roadmap tab (the foundations once, then a line per outcome per phase; the outcomes of one category
all rated with it at the same levels and priority share one group line, roadmap.groups). A line opens the outcome's
window (report.js): its steps, what proves them, its path, NIST's text and the profile columns; a group line's window
lists its outcomes, each opening its own, and the category's others with their own line. Included No is left out of every chart, count and
step. Prints counts and paths, never the answers.

Exit 1, writing nothing, if a final profile or profile_data.json is missing ("accept the profiles first"), or a
final profile changed after it was accepted.
"""

import argparse
import html
import json
import math
import re
from urllib.parse import quote
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import REPORT_LAYOUTS as LAYOUTS, nice_date, read_json, run_file, run_identity  # noqa: E402
import audit  # noqa: E402
from check_bank_age import version_line  # noqa: E402
import roadmap  # noqa: E402

FRAMEWORKS = roadmap.FRAMEWORKS
esc = html.escape


# ── Reading the run ─────────────────────────────────────────────────────────

def version_note(info: dict | None) -> str:
    """The version line of the run (tool_version.json, check_bank_age.py); "" for a run without. The address is text,
    not a link: the pages link to nothing outside their folder."""
    return f'<p class="muted">{esc(version_line(info))}</p>' if info else ""


# ── Figures ─────────────────────────────────────────────────────────────────

def spider_values(profile: dict, by: str) -> tuple[list, list]:
    """([(spoke, average current, average target)], [spokes with no included outcome]); spokes are the functions
    (by "function") or categories (by "category") in profile order, averages to one decimal. An outcome above its
    target counts at its current level in the target average: it is already beyond what its priority needs, and the
    aim is never to go down."""
    spokes = [f["id"] for f in profile["functions"]] if by == "function" else [c["id"] for c in profile["categories"]]
    values, empty = [], []
    for spoke in spokes:
        rows = [o for o in profile["outcomes"] if o[by] == spoke]
        if rows:
            values.append((spoke, round(sum(o["current"] for o in rows) / len(rows), 1),
                           round(sum(max(o["target"], o["current"]) for o in rows) / len(rows), 1)))
        else:
            empty.append(spoke)
    return values, empty


def heatmap_cells(profile: dict) -> dict:
    """{(category, level): {"x", "y", "subs"}} for levels 1-4: y the category's included outcomes whose target reaches
    the level, x those at it today; subs the y outcomes."""
    cells = {}
    for cat in profile["categories"]:
        rows = [o for o in profile["outcomes"] if o["category"] == cat["id"]]
        for lvl in range(1, 5):
            subs = [o for o in rows if o["target"] >= lvl]
            cells[(cat["id"], lvl)] = {"x": sum(o["current"] >= lvl for o in subs), "y": len(subs), "subs": subs}
    return cells


def shade(colour: str, amount: float) -> str:
    """The colour mixed with white (amount above 0) or black (below 0) by that share; 0 is the colour itself."""
    rgb = [int(colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    end = 255 if amount > 0 else 0
    return "#" + "".join(f"{round(c + (end - c) * abs(amount)):02X}" for c in rgb)


def share_colour(x: int, y: int, base: str, rules: dict) -> str:
    """A cell's fill: a shade of its function's colour (base) by the share x / y it has reached; grey when y is 0."""
    if not y:
        return rules["style"]["level_colours"]["none"]
    share, amount = x / y, None
    for band in rules["style"]["heatmap_shades"]:
        if share >= band["from"]:
            amount = band["shade"]
    return shade(base, amount if amount is not None else rules["style"]["heatmap_shades"][0]["shade"])


def ink(background: str) -> str:
    """White or near-black text, whichever reads on the background."""
    r, g, b = (int(background.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#FFFFFF" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55 else "#1F2937"


def key_points(outcomes: list, external: list, rules: dict) -> dict:
    """The hub's key points, CSF before AI RMF (the order of the assessment): top_gaps ({framework: its top gaps}),
    external_ai (with threat and level) and check (the levels to check: lowered, and level 4 claims for review, each
    with its review kind)."""
    rm = rules["pages"]
    prio = {p: i for i, p in enumerate(rules["priority_order"])}
    fw = {f: i for i, f in enumerate(FRAMEWORKS)}
    gaps = {f: sorted((o for o in outcomes if o["gap"] > 0 and o["framework"] == f),
                      key=lambda o: (prio.get(o["priority"], len(prio)), -o["gap"], o["row"]))[:rm["top_gaps"]]
            for f in FRAMEWORKS}
    external = [{**e, "id": e["outcome_id"], "step_id": e["id"]} for e in external]
    check = sorted((o for o in outcomes if o["review"] in rm["texts"]["check_why"]),
                   key=lambda o: (fw[o["framework"]], prio.get(o["priority"], len(prio)), o["row"]))
    return {"top_gaps": gaps, "external_ai": external, "check": check}


def glance(outcomes: list, counts: dict, framework: str, rules: dict) -> str:
    """One line per framework for the top of the hub: outcomes below target, how many Critical or High, steps in the
    first phase, and how many outcomes were rated with their category (when any was)."""
    rm = rules["pages"]
    mine = [o for o in outcomes if o["framework"] == framework and o["gap"] > 0]
    first = rules["phases"][0]
    line = rm["texts"]["glance"].format(below=len(mine), urgent=sum(o["priority"] in rules["priority_order"][:2] for o in mine),
                                        first=counts[framework][first["id"]], phase=first["label"])
    n, total = roadmap.rated_with([o for o in outcomes if o["framework"] == framework])
    return f'{line}; {rm["texts"]["rated_with"].format(n=n, total=total)}' if n else line


# ── SVG ─────────────────────────────────────────────────────────────────────

def pt(r: float, a: float) -> str:
    return f"{r * math.cos(a):.1f},{r * math.sin(a):.1f}"


def spoke_colours(profile: dict, by: str) -> dict:
    """{spoke: its function's colour}: a function spoke takes its own, a category spoke its function's."""
    colours = {f["id"]: f["colour"] for f in profile["functions"]}
    return colours if by == "function" else {c["id"]: colours.get(c["function"], "#888888") for c in profile["categories"]}


def spider_svg(values: list, empty: list, colours: dict, legend: str, rules: dict) -> str:
    """The spider chart, in the function colours as the heatmap: a band in the function's colour outside each spoke,
    the spoke's point in it; the current shape neutral, the target a dashed line. legend: the function legend."""
    style, texts = rules["style"], rules["pages"]["texts"]
    sc, tc = style["spider_colours"], style["text_colours"]
    R, n = 150, len(values)
    parts = ['<svg viewBox="-320 -215 640 430" role="img" aria-label="spider chart" xmlns="http://www.w3.org/2000/svg">']
    angles = [-math.pi / 2 + 2 * math.pi * i / max(n, 1) for i in range(n)]
    for lvl in range(1, 5):
        r = R * lvl / 4
        if n >= 3:
            parts.append(f'<polygon points="{" ".join(pt(r, a) for a in angles)}" fill="none" stroke="#E5E7EB"/>')
        else:
            parts.append(f'<circle r="{r}" fill="none" stroke="#E5E7EB"/>')
        parts.append(f'<text x="4" y="{-r + 12:.1f}" font-size="10" fill="{tc["muted"]}">{lvl}</text>')
    half = math.pi / max(n, 1)
    for (spoke, cur, tgt), a in zip(values, angles):
        parts.append(f'<line x1="0" y1="0" x2="{R * math.cos(a):.1f}" y2="{R * math.sin(a):.1f}" stroke="#E5E7EB"/>')
        if n >= 3:
            parts.append(f'<path d="{sector_path(R + 4, R + 10, a - half, a + half)}" '
                         f'fill="{colours.get(spoke, "#888888")}"><title>{esc(spoke)}</title></path>')
        lx, ly = (R + 22) * math.cos(a), (R + 22) * math.sin(a)
        anchor = "middle" if abs(lx) < 20 else ("start" if lx > 0 else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" font-size="12" text-anchor="{anchor}" fill="{tc["body"]}">'
                     f'{esc(spoke)} <tspan fill="{tc["muted"]}">{cur:.1f} / {tgt:.1f}</tspan></text>')
    if n:
        cur_pts = " ".join(pt(R * v[1] / 4, a) for v, a in zip(values, angles))
        tgt_pts = " ".join(pt(R * v[2] / 4, a) for v, a in zip(values, angles))
        parts.append(f'<polygon points="{tgt_pts}" fill="none" stroke="{tc["heading"]}" stroke-width="2" '
                     f'stroke-dasharray="6 4"/>')
        parts.append(f'<polygon points="{cur_pts}" fill="{sc["current"]}" fill-opacity="0.35" stroke="{sc["current_line"]}" '
                     f'stroke-width="2"/>')
        for (spoke, cur, tgt), a in zip(values, angles):
            parts.append(f'<circle cx="{R * cur / 4 * math.cos(a):.1f}" cy="{R * cur / 4 * math.sin(a):.1f}" r="4.5" '
                         f'fill="{colours.get(spoke, "#888888")}" stroke="{sc["current_line"]}" stroke-width="1">'
                         f'<title>{esc(spoke)}: {cur:.1f} / {tgt:.1f}</title></circle>')
    parts.append("</svg>")
    legend = (f'<div class="legend">{legend}</div>'
              f'<div class="legend"><span><span class="swatch" style="background:{sc["current"]}"></span>Current</span>'
              f'<span><span class="swatch line"></span>Target</span></div>')
    cols = texts["spider_columns"]
    rows = "".join(f'<tr><td>{esc(s)}</td><td class="num">{c:.1f}</td><td class="num">{t:.1f}</td></tr>'
                   for s, c, t in values)
    table = (f'<table class="values"><tr><th>{esc(cols[0])}</th><th class="num">{esc(cols[1])}</th>'
             f'<th class="num">{esc(cols[2])}</th></tr>{rows}</table>')
    note = f'<p class="muted">{esc(texts["no_data_spokes"].format(ids=", ".join(empty)))}</p>' if empty else ""
    return "".join(parts) + legend + table + note


def sector_path(r0: float, r1: float, a0: float, a1: float) -> str:
    large = 1 if a1 - a0 > math.pi else 0
    return (f"M{pt(r1, a0)} A{r1},{r1} 0 {large} 1 {pt(r1, a1)} L{pt(r0, a1)} "
            f"A{r0},{r0} 0 {large} 0 {pt(r0, a0)} Z")


def heatmap_svg(profile: dict, cells: dict, rules: dict) -> str:
    texts, tc = rules["pages"]["texts"], rules["style"]["text_colours"]
    cats = profile["categories"]
    colours = {f["id"]: f["colour"] for f in profile["functions"]}
    groups = len({c["function"] for c in cats})
    gap = 0.04
    width = (2 * math.pi - gap * groups) / max(len(cats), 1)
    r0, ring = 70, 46
    band0, band1 = r0 + 4 * ring + 4, r0 + 4 * ring + 16
    parts = ['<svg viewBox="-390 -390 780 780" role="img" aria-label="heatmap" xmlns="http://www.w3.org/2000/svg">']
    a, prev = -math.pi / 2, None
    for cat in cats:
        if prev is not None and cat["function"] != prev:
            a += gap
        prev = cat["function"]
        a0, a1 = a, a + width
        mid = (a0 + a1) / 2
        for lvl in range(1, 5):
            c = cells[(cat["id"], lvl)]
            fill = share_colour(c["x"], c["y"], colours.get(cat["function"], "#888888"), rules)
            label = texts["cell"].format(x=c["x"], y=c["y"])
            title = f'{texts["cell_title"].format(category=cat["id"], level=lvl)}: {label}'
            path = sector_path(r0 + (lvl - 1) * ring, r0 + lvl * ring, a0, a1)
            if c["y"]:
                parts.append(f'<path class="cell" d="{path}" fill="{fill}" data-key="{esc(cat["id"])}|{lvl}" '
                             f'tabindex="0" role="button"><title>{esc(title)}</title></path>')
                rm = r0 + (lvl - 0.5) * ring
                parts.append(f'<text x="{rm * math.cos(mid):.1f}" y="{rm * math.sin(mid) + 4:.1f}" font-size="11" '
                             f'text-anchor="middle" fill="{ink(fill)}" pointer-events="none">{c["x"]}/{c["y"]}</text>')
            else:
                parts.append(f'<path class="cell empty" d="{path}" fill="{fill}"><title>{esc(title)}</title></path>')
        parts.append(f'<path d="{sector_path(band0, band1, a0, a1)}" fill="{colours.get(cat["function"], "#888")}">'
                     f'<title>{esc(cat["function"])}</title></path>')
        deg = math.degrees(mid)
        flip = 90 < (deg % 360) < 270
        lr = band1 + 6
        x, y = lr * math.cos(mid), lr * math.sin(mid)
        rot = deg + 180 if flip else deg
        parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="12" fill="{tc["body"]}" dominant-baseline="middle" '
                     f'text-anchor="{"end" if flip else "start"}" transform="rotate({rot:.1f} {x:.1f} {y:.1f})">'
                     f'{esc(cat["id"])}<title>{esc(cat["description"])}</title></text>')
        a = a1
    for lvl in range(1, 5):      # the ring numbers, in the gap before the first slice
        rm = r0 + (lvl - 0.5) * ring
        parts.append(f'<text x="{rm * math.cos(-math.pi / 2 - gap / 2):.1f}" y="{rm * math.sin(-math.pi / 2 - gap / 2):.1f}" '
                     f'font-size="10" text-anchor="middle" dominant-baseline="middle" fill="{tc["muted"]}">{lvl}</text>')
    parts.append("</svg>")
    return "".join(parts)


def function_legend(profile: dict) -> str:
    return "".join(f'<span><span class="swatch" style="background:{f["colour"]}"></span>{esc(f["id"])}</span>'
                   for f in profile["functions"])


def share_legend(profile: dict, rules: dict) -> str:
    """One swatch per share band, split into the band's shade of every function's colour."""
    texts, lc = rules["pages"]["texts"], rules["style"]["level_colours"]
    colours = [f["colour"] for f in profile["functions"]] or ["#888888"]
    step = 100 / len(colours)
    items = [f'<span><span class="swatch" style="background:{lc["none"]}"></span>{esc(texts["no_share"])}</span>']
    for band in rules["style"]["heatmap_shades"]:
        stops = ", ".join(f"{shade(c, band['shade'])} {i * step:.0f}% {(i + 1) * step:.0f}%" for i, c in enumerate(colours))
        items.append(f'<span><span class="swatch" style="background:linear-gradient(90deg, {stops})"></span>'
                     f'{esc(texts["share"].format(**{"from": round(band["from"] * 100)}))}</span>')
    return "".join(items)


# ── HTML parts ──────────────────────────────────────────────────────────────

def anchor(*parts) -> str:
    return re.sub(r"[^A-Za-z0-9.-]+", "-", "-".join(str(p) for p in parts))


def step_anchor(step: dict) -> str:
    return anchor("step", step["id"], step["to"])


def badge(priority: str, rules: dict) -> str:
    colour = rules["style"]["priority_colours"].get(priority, rules["style"]["text_colours"]["muted"])
    return f'<span class="badge" style="background:{colour}">{esc(priority)}</span>'


def levels(item_steps: list, texts: dict) -> str:
    return texts["levels"].format(**{"from": item_steps[0]["from"], "to": item_steps[-1]["to"]})


def outcome_row(oid: str, o: dict, cells: list, rules: dict, anchor_id: str = "") -> str:
    """One line of a roadmap or foundations table; a click opens the outcome's window (report.js)."""
    ident = f' id="{anchor_id}"' if anchor_id else ""
    tds = "".join(f"<td{cls}>{v}</td>" for cls, v in cells)
    return (f'<tr class="pick" tabindex="0" role="button" data-outcome="{esc(oid)}"{ident}>'
            f'<td class="id">{esc(oid)}</td><td class="what">{esc(o["description"])}</td>{tds}</tr>')


def roadmap_html(framework: str, steps: list, rules: dict) -> str:
    """The foundations, then one table per phase: a line per outcome with steps in the phase (its levels there,
    priority, owner). The detail opens in a window on click (plan_data, report.js)."""
    texts = rules["pages"]["texts"]
    found = roadmap.foundations(steps, framework)
    out = [f'<section class="foundations" id="foundations"><h2>{esc(texts["foundations_title"])}</h2>'
           f'<p class="muted">{esc(texts["foundations_intro"])}</p>']
    if found:
        head = "".join(f"<th>{esc(h)}</th>" for h in texts["foundations_columns"])
        rows = []
        for f in found:
            mine = [s for s in steps if s["id"] == f["id"]]
            rows.append(outcome_row(f["id"], f["outcome"], [("", esc(levels(mine, texts))),
                                                           (' class="num"', len(set(f["revisited_by"])))], rules))
        n_steps = len({sid for f in found for sid in f["revisited_by"]})
        out.append(f'<details><summary>{esc(texts["foundations_summary"].format(n=len(found), steps=n_steps))}</summary>'
                   f'<table class="lines"><tr>{head}</tr>{"".join(rows)}</table></details>')
    else:
        out.append(f'<p class="muted">{esc(texts["no_foundations"])}</p>')
    out.append("</section>")
    head = "".join(f"<th>{esc(h)}</th>" for h in texts["row_columns"])
    for phase in rules["phases"]:
        rows = roadmap.phase_rows(steps, framework, phase["id"])
        out.append(f'<section class="phase" id="{anchor("phase", phase["id"])}"><h2>{esc(phase["label"])} '
                   f'<span class="muted count">{len(rows)}</span></h2>')
        if not rows:
            out.append(f'<p class="muted">{esc(texts["no_steps"])}</p>')
        else:
            lines = [outcome_row(r["id"], r["group"] or r["outcome"], [
                ("", esc(levels(r["steps"], texts))), ("", badge(r["outcome"]["priority"], rules)),
                ("", esc(r["steps"][0]["content"]["owner"] or texts["not_named"]))], rules, step_anchor(r["steps"][0]))
                for r in rows]
            out.append(f'<table class="lines"><tr>{head}</tr>{"".join(lines)}</table>')
        out.append("</section>")
    return "".join(out)


def short_name(name: str, ends: list) -> str:
    """An AI system's name without the description written after it: up to the first of `ends` (report_pages.json
    system_name_ends), the whole name if none is found."""
    cut = min((i for i in (name.find(e) for e in ends) if i > 0), default=len(name))
    return name[:cut].strip()


def usage_line(u, rm: dict) -> dict:
    """One AI usage behind a priority, for the window: {"title": its short name and the answer that set its level,
    "threat": its area and that area's AI threat}. A run scored before 2026-12-14 has the name only."""
    if isinstance(u, str):
        return {"title": short_name(u, rm["system_name_ends"]), "threat": ""}
    title = short_name(u["name"], rm["system_name_ends"])
    threat = rm["texts"]["modal_threat"].format(area=u["area"], threat=u["threat"]) if u.get("threat") else ""
    return {"title": rm["texts"]["modal_usage"].format(name=title, reason=u["reason"]) if u.get("reason") else title,
            "threat": threat}


def window_notes(notes: str, why: dict) -> str:
    """The profile's Notes without the priority and its reason, which the window shows as the Priority and Why this
    priority facts (score.py profile_data priority); what is left: a lowered level, a level 4 claim, a joined row,
    and anything a reviewer added."""
    shown = {why.get("line"), *why.get("why", []), *why.get("detail", [])}   # the reason in plain and reviewer's words
    return "\n".join(x for x in notes.splitlines() if x not in shown).strip()


def plan_data(framework: str, steps: list, rules: dict) -> dict:
    """{outcome id: the window's roadmap part}: facts (priority and why, owner, references, notes, needed by,
    improves), the AI usages behind the priority (short names, the answer that set each one's level and its area's
    AI threat, folded), the
    steps (levels and phase, what the level asks, what proves it, builds on), NIST's text once, and for a foundation
    the steps to check against it."""
    rm, texts = rules["pages"], rules["pages"]["texts"]
    labels = texts["step_labels"]
    phase_label = rm["phase_labels"]
    revisit = {f["id"]: f for f in roadmap.foundations(steps, framework)}
    grouped = roadmap.in_group(steps, framework)
    out = {}
    for s in steps:
        if s["framework"] != framework:
            continue
        o, c = s["outcome"], s["content"]
        g = s.get("group")
        if g and s["id"] == g["members"][0]:
            group_entry(out, s, steps, rules)
        elif not g and o["category"] in grouped and s["id"] not in out and "outcome_id" not in o:
            first = grouped[o["category"]]
            extra = texts["in_group"].format(category=o["category"], phase=phase_label[first["phase"]])
        else:
            extra = ""
        entry = out.get(s["id"])
        if entry is None:
            path = s.get("path", {})
            why = o.get("priority_detail") or {}
            facts = [(labels["priority"], "\n".join(x for x in (why.get("line") or o["priority"], why.get("simple")) if x)),
                     (labels["why"], "\n".join(why.get("why", []))),
                     (labels["owner"], c["owner"] or texts["not_named"]),
                     (labels["references"], c["references"]), (labels["notes"], window_notes(o["notes"], why)),
                     (labels["needed_by"], path.get("needed_by", "")), (labels["improves"], path.get("improves", "")),
                     (labels["category"], extra)]
            if s["id"] in revisit:
                f = revisit[s["id"]]
                ids = list(dict.fromkeys(f["revisited_by"]))
                limit = rm["max_listed"]
                more = [texts["and_more"].format(n=len(ids) - limit)] if len(ids) > limit else []
                facts.append((labels["foundation_for"], texts["modal_revisit"].format(
                    level=f["level"], n=len(ids), ids="; ".join(ids[:limit] + more))))
            systems = [usage_line(u, rm) for u in why.get("systems", [])]
            entry = out[s["id"]] = {"title": s["id"], "description": o["description"], "priority": o["priority"],
                                    "facts": [list(x) for x in facts if x[1]], "steps": [], "nist": c["todo"],
                                    "systems": {"title": texts["modal_systems"].format(n=len(systems)),
                                                "items": systems} if systems else None}
        entry["steps"].append({
            "title": texts["modal_step"].format(**{"from": s["from"], "to": s["to"], "phase": phase_label[s["phase"]]}),
            "lines": [list(x) for x in ((labels["todo"], c["requires"]), (labels["proves"], c["proves"]),
                                        (labels["builds_on"], s.get("path", {}).get("builds_on", ""))) if x[1]]})
    return out


def group_entry(out: dict, s: dict, steps: list, rules: dict) -> None:
    """The window of a group line (roadmap.groups), built once from its first member's steps: the category's
    priority and why, owner, its steps, the outcomes it covers (each opens its own window) and the category's
    outcomes with their own line ("Also in ..., on their own")."""
    rm, texts = rules["pages"], rules["pages"]["texts"]
    labels, g, o = texts["step_labels"], s["group"], s["outcome"]
    why = o.get("priority_detail") or {}
    alone = {t["id"]: t["outcome"]["row"] for t in steps if t["framework"] == s["framework"] and not t.get("group")
             and t["outcome"]["category"] == g["category"] and "outcome_id" not in t["outcome"]}
    alone = sorted(alone, key=alone.get)                     # profile order
    facts = [(labels["priority"], "\n".join(x for x in (why.get("line") or o["priority"], why.get("simple")) if x)),
             (labels["why"], "\n".join(why.get("why", []))),
             (labels["owner"], s["content"]["owner"] or texts["not_named"]),
             (labels["category"], texts["group_others"].format(category=g["category"], ids=", ".join(alone)) if alone else "")]
    mine = sorted((t for t in steps if t["id"] == s["id"]), key=lambda t: t["to"])
    out[g["id"]] = {"title": g["id"], "description": g["description"], "priority": o["priority"],
                    "facts": [list(x) for x in facts if x[1]], "nist": "", "systems": None,
                    "outcomes": {"title": texts["group_outcomes"], "ids": g["members"]},
                    "steps": [{"title": texts["modal_step"].format(**{"from": t["from"], "to": t["to"],
                                                                     "phase": rm["phase_labels"][t["phase"]]}),
                               "lines": [list(x) for x in ((labels["todo"], t["content"]["requires"]),
                                                           (labels["proves"], t["content"]["proves"]),
                                                           (labels["builds_on"], t.get("path", {}).get("builds_on", "")))
                                         if x[1]]} for t in mine]}


def page_data(profile: dict, cells: dict, plan: dict, rules: dict) -> str:
    texts = rules["pages"]["texts"]
    data = {
        "labels": {"columns": texts["cell_columns"], "none": texts["none"], "steps": texts["modal_steps"],
                   "nist": texts["modal_nist"], "profile": texts["modal_profile"]},
        "cells": {f"{cat}|{lvl}": {
            "title": texts["cell_title"].format(category=cat, level=lvl),
            "label": texts["cell"].format(x=c["x"], y=c["y"]),
            "rated": rated_line(profile, cat, rules),
            "subs": [{"id": o["id"], "current": o["current"], "target": o["target"], "gap": o["gap"],
                      "priority": o["priority"], "there": o["current"] >= lvl} for o in c["subs"]],
        } for (cat, lvl), c in cells.items() if c["y"]},
        "outcomes": {o["id"]: {"description": o["description"], "detail": o["detail"], "priority": o["priority"]}
                     for o in profile["outcomes"]},
        "plan": plan,
    }
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def rated_line(profile: dict, category: str, rules: dict) -> str:
    """The heatmap cell window's count of the category's outcomes rated with their category; empty when none was."""
    n, total = roadmap.rated_with(profile["outcomes"], category)
    return rules["pages"]["texts"]["rated_with_category"].format(n=n, total=total, category=category) if n else ""


def no_usage_note(data: dict, rules: dict) -> str:
    """The hub's line when a client with AI listed no AI usage (profile_data.json ai_usage): its AI RMF priorities come
    from each row's own impacts. Empty otherwise."""
    if data.get("ai_usage", {}).get("listed", 1):
        return ""
    return f'<p class="warning">{esc(rules["pages"]["texts"]["no_usage_listed"])}</p>'


def dominance(outcomes: list, rules: dict) -> list[str]:
    """The hub's warning lines, CSF first: a framework where more than report_pages.json dominance of the included
    outcomes are at the dominance_priorities, Critical or High (priority then no longer orders the work; the gap does).
    A large Medium group is expected and never warned about."""
    rm = rules["pages"]
    top = rm["dominance_priorities"]
    out = []
    for f in FRAMEWORKS:
        mine = [o["priority"] for o in outcomes if o["framework"] == f]
        if not mine:
            continue
        n = sum(p in top for p in mine)
        if n / len(mine) > rm["dominance"]:
            out.append(rm["texts"]["dominance"].format(framework=rm["texts"]["framework"][f], n=n, total=len(mine),
                                                       share=round(100 * n / len(mine)),
                                                       priorities=" or ".join(top)))
    return out


def point_list(items: list, fmt: str, rules: dict, link=None) -> str:
    """A hub list, one line each; after hub_list_max lines the rest folds away under "and n more"."""
    rm = rules["pages"]
    texts = rm["texts"]
    if not items:
        return f'<p class="muted">{esc(texts["none"])}</p>'
    lis = []
    for o in items:
        fields = {**o, "framework": texts["framework"][o["framework"]],
                  "why": texts["check_why"].get(o.get("review") or "", "")}
        line = esc(fmt.format(**fields))
        href = link(o) if link else None
        lis.append(f'<li>{badge(o["priority"], rules)}<a href="{href}">{line}</a></li>' if href
                   else f'<li>{badge(o["priority"], rules)}{line}</li>')
    shown, rest = lis[:rm["hub_list_max"]], lis[rm["hub_list_max"]:]
    more = (f'<details><summary>{esc(texts["and_more"].format(n=len(rest)))}</summary><ul>{"".join(rest)}</ul></details>'
            if rest else "")
    return f'<ul>{"".join(shown)}</ul>{more}'


def summary_table(counts: dict, names: dict, rules: dict) -> str:
    rm = rules["pages"]
    head = "".join(f'<th class="num">{esc(p["label"])}</th>' for p in rules["phases"])
    rows = []
    for f in FRAMEWORKS:
        tds = []
        for p in rules["phases"]:
            n = counts[f][p["id"]]
            tds.append(f'<td class="num"><a href="{esc(names[f])}#{anchor("phase", p["id"])}">{n}</a></td>' if n
                       else '<td class="num muted">0</td>')
        rows.append(f'<tr><td>{esc(rm["texts"]["framework"][f])}</td>{"".join(tds)}</tr>')
    return f'<table><tr><th>{esc(rm["texts"]["summary_columns"][0])}</th>{head}</tr>{"".join(rows)}</table>'


def fill(template: str, **parts) -> str:
    """The template with each {{name}} replaced; every placeholder must be given."""
    def sub(m):
        if m.group(1) not in parts:
            raise KeyError(f"template placeholder {m.group(1)} not given")
        return str(parts[m.group(1)])
    return re.sub(r"\{\{(\w+)\}\}", sub, template)


def style_block(rules: dict) -> str:
    s = rules["style"]
    tc, lc = s["text_colours"], s["level_colours"]
    root = (f':root {{ --font: {s["fonts"]["html"]}; --heading: {tc["heading"]}; --body: {tc["body"]}; '
            f'--muted: {tc["muted"]}; --level3: {lc["3"]}; }}\n')
    return root + LAYOUTS["style"].read_text(encoding="utf-8")


# ── The run ─────────────────────────────────────────────────────────────────

def make_report(run_dir, rules: dict) -> dict:
    """Writes the pages and the profile copies to <run_dir>/report/. Returns counts and paths. Raises
    FileNotFoundError naming the missing final profiles."""
    run_dir = Path(run_dir)
    rm = rules["pages"]
    org, iso = run_identity(run_dir)
    paths = {f: roadmap.profile_path(run_dir, f) for f in FRAMEWORKS}
    missing = [p.name for p in paths.values() if not p.is_file()]
    if missing:
        raise FileNotFoundError(rm["texts"]["missing_profiles"].format(files=", ".join(missing)))
    data = roadmap.profile_data(run_dir, rules)
    profiles = {f: roadmap.read_profile(paths[f], f, rules, data) for f in FRAMEWORKS}
    outcomes = [o for f in FRAMEWORKS for o in profiles[f]["outcomes"]]
    external = roadmap.external_outcomes(profiles["csf"], data, rules)
    categories = {c["id"]: c["description"] for f in FRAMEWORKS for c in profiles[f]["categories"]}
    steps = roadmap.build_roadmap(outcomes + external, rules, categories)
    counts = roadmap.phase_counts(steps, rules)
    points = key_points(outcomes, external, rules)

    if not iso:
        iso = date.fromtimestamp(paths["csf"].stat().st_mtime).isoformat()
    org_name = org.replace("_", " ")
    names = {k: run_file(run_dir, key).name for k, key in (("hub", "hub"), *((f, f"{f}_report") for f in FRAMEWORKS))}
    out_dir = run_file(run_dir, "report_dir")
    out_dir.mkdir(exist_ok=True)
    common = {"org": esc(org_name), "style": style_block(rules),
              "self_rated": esc(rm["texts"]["self_rated"].format(org=org_name, date=nice_date(iso)))}
    first_step = {}
    for s in steps:
        first_step.setdefault(s["id"], s)

    def link(o):
        s = first_step.get(o.get("step_id", o["id"]))
        return f'{esc(names[o["framework"]])}#{step_anchor(s)}' if s else outcome_link(o)

    def outcome_link(o):
        """Opens the outcome's window on its report (report.js reads #outcome=<id>)."""
        return f'{esc(names[o["framework"]])}#outcome={quote(o["id"])}'

    written = []
    for f in FRAMEWORKS:
        shutil.copy2(paths[f], out_dir / paths[f].name)
        written.append(out_dir / paths[f].name)
        cells = heatmap_cells(profiles[f])
        page = fill(LAYOUTS["framework"].read_text(encoding="utf-8"), **common,
                    framework=esc(rm["texts"]["framework"][f]), hub=esc(names["hub"]), profile=esc(paths[f].name),
                    heatmap=heatmap_svg(profiles[f], cells, rules), function_legend=function_legend(profiles[f]),
                    share_legend=share_legend(profiles[f], rules), roadmap=roadmap_html(f, steps, rules),
                    data=page_data(profiles[f], cells, plan_data(f, steps, rules), rules), script=LAYOUTS["script"].read_text(encoding="utf-8"))
        (out_dir / names[f]).write_text(page, encoding="utf-8")
        written.append(out_dir / names[f])

    texts = rm["texts"]
    hub = fill(LAYOUTS["hub"].read_text(encoding="utf-8"), **common,
               version=version_note(read_json(run_file(run_dir, "tool_version"))),
               spider_csf=spider_svg(*spider_values(profiles["csf"], "function"), spoke_colours(profiles["csf"], "function"),
                                     function_legend(profiles["csf"]), rules),
               spider_ai_rmf=spider_svg(*spider_values(profiles["ai_rmf"], "category"),
                                        spoke_colours(profiles["ai_rmf"], "category"), function_legend(profiles["ai_rmf"]),
                                        rules),
               glance_csf=esc(glance(outcomes, counts, "csf", rules)),
               glance_ai_rmf=esc(glance(outcomes, counts, "ai_rmf", rules)),
               top_gaps_csf=point_list(points["top_gaps"]["csf"], texts["key_point_priority"], rules, link),
               top_gaps_ai_rmf=point_list(points["top_gaps"]["ai_rmf"], texts["key_point_priority"], rules, link),
               external_ai=point_list([{**o, "level": o["ext_level"]} for o in points["external_ai"]],
                                      texts["external_ai"], rules, link),
               check=point_list(points["check"], texts["check_point"], rules, outcome_link),
               no_usage=no_usage_note(data, rules),
               dominance="".join(f'<p class="warning">{esc(line)}</p>' for line in dominance(outcomes, rules)),
               roadmap_summary=summary_table(counts, names, rules),
               csf_report=esc(names["csf"]), ai_rmf_report=esc(names["ai_rmf"]),
               csf_profile=esc(paths["csf"].name), ai_rmf_profile=esc(paths["ai_rmf"].name))
    (out_dir / names["hub"]).write_text(hub, encoding="utf-8")
    written.append(out_dir / names["hub"])
    layouts = list(LAYOUTS.values())
    used = [p for p in (run_file(run_dir, "profile_data"), run_file(run_dir, "tool_version")) if p.is_file()]
    return {"inputs": [*paths.values(), *used, *layouts], "outputs": written, "hub": out_dir / names["hub"],
            "outcomes": {f: len(profiles[f]["outcomes"]) for f in FRAMEWORKS},
            "left_out": {f: profiles[f]["left_out"] for f in FRAMEWORKS},
            "steps": {f: sum(counts[f].values()) for f in FRAMEWORKS}, "points": points, "counts": counts}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write the hub page, the CSF 2.0 report and the AI RMF 1.0 report from "
                                             "the two final profiles, into <run_dir>/report/.")
    ap.add_argument("run_dir", type=Path, help="the run folder (runs/<Org>_<date>)")
    args = ap.parse_args(argv)
    run_dir = args.run_dir
    if not run_dir.is_dir():
        sys.exit(f"[report] ERROR: {run_dir} is not a folder.")
    ev = audit.begin(audit.log_in(run_dir), "report", {"run_dir": str(run_dir)})
    try:
        rules = roadmap.load_rules()
        result = make_report(run_dir, rules)
    except (FileNotFoundError, ValueError) as e:
        ev.fail(f"[report] ERROR: {e}")
    detail = (f"CSF {result['outcomes']['csf']} outcomes, {result['steps']['csf']} steps; "
              f"AI RMF {result['outcomes']['ai_rmf']} outcomes, {result['steps']['ai_rmf']} steps; "
              f"left out (Included No): CSF {result['left_out']['csf']}, AI RMF {result['left_out']['ai_rmf']}")
    print(f"[report] {detail}. Hub: {result['hub']}")
    ev.finish(inputs=[*result["inputs"], *rules["files"]], outputs=result["outputs"], detail=detail)


if __name__ == "__main__":
    main()
