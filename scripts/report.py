"""
Writes the reports of a self-rated run: a hub page, a CSF 2.0 report and an AI RMF 1.0 report, from the two final
profiles.

Why:       the profiles are long spreadsheets. The pages show where the organisation stands (spider charts, a
           heatmap per framework), what matters most (key points) and what to do next (the roadmap, roadmap.py), and
           open offline in any browser.
Called by: /report, or from the shell
Input:     <run_dir>/csf_profile_<Org>_self_rated.xlsx and ai_rmf_profile_<Org>_self_rated.xlsx (score.py --accept),
           nothing else of the run; data/common/roadmap_rules.json, report_style.json, scoring_rules.json
           (target_levels and the wording it reads back); templates/report/ (the page layouts, style and script)
Output:    <run_dir>/report/: hub_<Org>_self_rated.html, csf_report_<Org>_self_rated.html,
           ai_rmf_report_<Org>_self_rated.html, and copies of the two profiles the pages link to. A rerun replaces them.

Usage: .venv/bin/python ./scripts/report.py <run_dir>

Each page is one self-contained HTML file: the charts are SVG drawn here, the tabs and clicks plain JavaScript, no
outside library or web font. The hub: the self-rated line, spider charts (CSF by function, AI RMF by category; the
average current and target level per spoke, to one decimal; a spoke with no included outcome is left off and named),
key points, the roadmap summary and the links. A framework report: the heatmap tab (a slice per category, a ring per
level, "x of y" per cell) and the roadmap tab (the steps by phase). Included No is left out of every chart, count and
step. Prints counts and paths, never the answers.

Exit 1, writing nothing, if a final profile is missing ("accept the profiles first").
"""

import argparse
import html
import json
import math
import re
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import REPORT_TEMPLATES as TEMPLATES, run_file  # noqa: E402
import audit  # noqa: E402
import roadmap  # noqa: E402

FRAMEWORKS = roadmap.FRAMEWORKS
esc = html.escape


# ── Reading the run ─────────────────────────────────────────────────────────

def run_identity(run_dir: Path) -> tuple[str, str]:
    """(org, date) from the run folder's name <Org>_<YYYY-MM-DD>; without a date, the folder name and ""."""
    m = re.fullmatch(r"(.+)_(\d{4}-\d{2}-\d{2})", run_dir.name)
    return (m.group(1), m.group(2)) if m else (run_dir.name, "")


def nice_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


# ── Figures ─────────────────────────────────────────────────────────────────

def spider_values(profile: dict, by: str) -> tuple[list, list]:
    """([(spoke, average current, average target)], [spokes with no included outcome]); spokes are the functions
    (by "function") or categories (by "category") in profile order, averages to one decimal."""
    spokes = [f["id"] for f in profile["functions"]] if by == "function" else [c["id"] for c in profile["categories"]]
    values, empty = [], []
    for spoke in spokes:
        rows = [o for o in profile["outcomes"] if o[by] == spoke]
        if rows:
            values.append((spoke, round(sum(o["current"] for o in rows) / len(rows), 1),
                           round(sum(o["target"] for o in rows) / len(rows), 1)))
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


def share_colour(x: int, y: int, rules: dict) -> str:
    style = rules["style"]["level_colours"]
    if not y:
        return style["none"]
    share, colour = x / y, style["1"]
    for band in rules["roadmap"]["heatmap"]["share_colours"]:
        if share >= band["from"]:
            colour = style[band["level_colour"]]
    return colour


def ink(background: str) -> str:
    """White or near-black text, whichever reads on the background."""
    r, g, b = (int(background.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#FFFFFF" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55 else "#1F2937"


def key_points(outcomes: list, steps: list, rules: dict) -> dict:
    """The hub's key points, each a list of outcomes (both frameworks): critical_gaps, top_gaps, at_level_1,
    external_ai (with threat and level), for_review, lowered."""
    rm = rules["roadmap"]
    prio = {p: i for i, p in enumerate(rm["priority_order"])}
    fw = {f: i for i, f in enumerate(FRAMEWORKS)}
    gaps = sorted((o for o in outcomes if o["gap"] > 0),
                  key=lambda o: (prio.get(o["priority"], len(prio)), -o["gap"], fw[o["framework"]], o["row"]))
    ext_re = roadmap.template_regex(rules["scoring"]["texts"]["considerations"], threat=".+?", level=r"\d")
    external = []
    for o in outcomes:
        for line in o["considerations"].splitlines():
            m = ext_re.fullmatch(line.strip())
            if m and int(m.group("level")) < o["target"]:
                external.append({**o, "threat": m.group("threat"), "ext_level": int(m.group("level"))})
    top_two = set(rm["priority_order"][:2])
    return {
        "critical_gaps": [o for o in gaps if o["priority"] == rm["priority_order"][0]],
        "top_gaps": gaps[:rm["top_gaps"]],
        "at_level_1": [o for o in outcomes if o["priority"] in top_two and o["current"] == 1],
        "external_ai": external,
        "for_review": [o for o in outcomes if o["review"] == "level_4_review"],
        "lowered": [o for o in outcomes if o["review"] == "lowered"],
    }


# ── SVG ─────────────────────────────────────────────────────────────────────

def pt(r: float, a: float) -> str:
    return f"{r * math.cos(a):.1f},{r * math.sin(a):.1f}"


def spider_svg(values: list, empty: list, rules: dict) -> str:
    style, texts = rules["style"], rules["roadmap"]["texts"]
    lc, tc = style["level_colours"], style["text_colours"]
    R, n = 150, len(values)
    parts = [f'<svg viewBox="-260 -205 520 410" role="img" aria-label="spider chart" xmlns="http://www.w3.org/2000/svg">']
    angles = [-math.pi / 2 + 2 * math.pi * i / max(n, 1) for i in range(n)]
    for lvl in range(1, 5):
        r = R * lvl / 4
        if n >= 3:
            parts.append(f'<polygon points="{" ".join(pt(r, a) for a in angles)}" fill="none" stroke="#E5E7EB"/>')
        else:
            parts.append(f'<circle r="{r}" fill="none" stroke="#E5E7EB"/>')
        parts.append(f'<text x="4" y="{-r + 12:.1f}" font-size="10" fill="{tc["muted"]}">{lvl}</text>')
    for (spoke, cur, tgt), a in zip(values, angles):
        parts.append(f'<line x1="0" y1="0" x2="{R * math.cos(a):.1f}" y2="{R * math.sin(a):.1f}" stroke="#E5E7EB"/>')
        lx, ly = (R + 14) * math.cos(a), (R + 14) * math.sin(a)
        anchor = "middle" if abs(lx) < 20 else ("start" if lx > 0 else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" font-size="12" text-anchor="{anchor}" fill="{tc["body"]}">'
                     f'{esc(spoke)} <tspan fill="{tc["muted"]}">{cur:.1f} / {tgt:.1f}</tspan></text>')
    if n:
        cur_pts = " ".join(pt(R * v[1] / 4, a) for v, a in zip(values, angles))
        tgt_pts = " ".join(pt(R * v[2] / 4, a) for v, a in zip(values, angles))
        parts.append(f'<polygon points="{tgt_pts}" fill="none" stroke="{tc["heading"]}" stroke-width="2" '
                     f'stroke-dasharray="6 4"/>')
        parts.append(f'<polygon points="{cur_pts}" fill="{lc["2"]}" fill-opacity="0.55" stroke="{lc["3"]}" stroke-width="2"/>')
        for (spoke, cur, tgt), a in zip(values, angles):
            parts.append(f'<circle cx="{R * cur / 4 * math.cos(a):.1f}" cy="{R * cur / 4 * math.sin(a):.1f}" r="3.5" '
                         f'fill="{lc["3"]}"><title>{esc(spoke)}: {cur:.1f} / {tgt:.1f}</title></circle>')
    parts.append("</svg>")
    legend = (f'<div class="legend"><span><span class="swatch" style="background:{lc["2"]}"></span>Current</span>'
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
    texts, tc = rules["roadmap"]["texts"], rules["style"]["text_colours"]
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
            fill = share_colour(c["x"], c["y"], rules)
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


def share_legend(rules: dict) -> str:
    texts, lc = rules["roadmap"]["texts"], rules["style"]["level_colours"]
    items = [f'<span><span class="swatch" style="background:{lc["none"]}"></span>{esc(texts["no_share"])}</span>']
    for band in rules["roadmap"]["heatmap"]["share_colours"]:
        items.append(f'<span><span class="swatch" style="background:{lc[band["level_colour"]]}"></span>'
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


def roadmap_html(framework: str, steps: list, rules: dict) -> str:
    rm, lc = rules["roadmap"], rules["style"]["level_colours"]
    labels, texts = rm["texts"]["step_labels"], rm["texts"]
    out = []
    for phase in rm["phases"]["order"]:
        mine = [s for s in steps if s["framework"] == framework and s["phase"] == phase["id"]]
        out.append(f'<section class="phase" id="{anchor("phase", phase["id"])}"><h2>{esc(phase["label"])}</h2>')
        if not mine:
            out.append(f'<p class="muted">{esc(texts["no_steps"])}</p>')
        for s in mine:
            o, c = s["outcome"], s["content"]
            todo = "\n".join(t for t in (c["requires"], c["todo"]) if t)
            rows = [("priority", badge(o["priority"], rules)),
                    ("owner", esc(c["owner"] or texts["not_named"])),
                    ("todo", esc(todo)), ("proves", esc(c["proves"])),
                    ("references", esc(c["references"] or texts["none"])), ("notes", esc(o["notes"]))]
            dl = "".join(f'<dt>{esc(labels[k])}</dt><dd>{v}</dd>' for k, v in rows if v)
            title = texts["step_title"].format(**{"id": s["id"], "from": s["from"], "to": s["to"]})
            out.append(f'<article class="step" id="{step_anchor(s)}" style="border-left-color:{lc[str(s["to"])]}">'
                       f'<h3>{esc(title)}</h3><p>{esc(o["description"])}</p><dl>{dl}</dl></article>')
        out.append("</section>")
    return "".join(out)


def page_data(profile: dict, cells: dict, rules: dict) -> str:
    texts = rules["roadmap"]["texts"]
    data = {
        "labels": {"columns": texts["cell_columns"], "none": texts["none"]},
        "cells": {f"{cat}|{lvl}": {
            "title": texts["cell_title"].format(category=cat, level=lvl),
            "label": texts["cell"].format(x=c["x"], y=c["y"]),
            "subs": [{"id": o["id"], "current": o["current"], "target": o["target"], "gap": o["gap"],
                      "priority": o["priority"], "there": o["current"] >= lvl} for o in c["subs"]],
        } for (cat, lvl), c in cells.items() if c["y"]},
        "outcomes": {o["id"]: {"description": o["description"], "detail": o["detail"]} for o in profile["outcomes"]},
    }
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def point_list(items: list, fmt: str, rules: dict, link=None) -> str:
    texts = rules["roadmap"]["texts"]
    if not items:
        return f'<p class="muted">{esc(texts["none"])}</p>'
    lis = []
    for o in items:
        line = esc(fmt.format(**{**o, "framework": texts["framework"][o["framework"]]}))
        href = link(o) if link else None
        lis.append(f'<li>{badge(o["priority"], rules)}<a href="{href}">{line}</a></li>' if href
                   else f'<li>{badge(o["priority"], rules)}{line}</li>')
    return "<ul>" + "".join(lis) + "</ul>"


def summary_table(counts: dict, names: dict, rules: dict) -> str:
    rm = rules["roadmap"]
    head = "".join(f'<th class="num">{esc(p["label"])}</th>' for p in rm["phases"]["order"])
    rows = []
    for f in FRAMEWORKS:
        tds = []
        for p in rm["phases"]["order"]:
            n = counts[f][p["id"]]
            tds.append(f'<td class="num"><a href="{esc(names[f])}#{anchor("phase", p["id"])}">{n}</a></td>' if n
                       else f'<td class="num muted">0</td>')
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
    return root + (TEMPLATES / "report.css").read_text()


# ── The run ─────────────────────────────────────────────────────────────────

def make_report(run_dir, rules: dict) -> dict:
    """Writes the pages and the profile copies to <run_dir>/report/. Returns counts and paths. Raises
    FileNotFoundError naming the missing final profiles."""
    run_dir = Path(run_dir)
    rm = rules["roadmap"]
    org, iso = run_identity(run_dir)
    paths = {f: roadmap.profile_path(run_dir, f) for f in FRAMEWORKS}
    missing = [p.name for p in paths.values() if not p.is_file()]
    if missing:
        raise FileNotFoundError(rm["texts"]["missing_profiles"].format(files=", ".join(missing)))
    profiles = {f: roadmap.read_profile(paths[f], f, rules) for f in FRAMEWORKS}
    outcomes = [o for f in FRAMEWORKS for o in profiles[f]["outcomes"]]
    steps = roadmap.build_roadmap(outcomes, rules)
    counts = roadmap.phase_counts(steps, rules)
    points = key_points(outcomes, steps, rules)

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
        s = first_step.get(o["id"])
        return f'{esc(names[o["framework"]])}#{step_anchor(s)}' if s else None

    written = []
    for f in FRAMEWORKS:
        shutil.copy2(paths[f], out_dir / paths[f].name)
        written.append(out_dir / paths[f].name)
        cells = heatmap_cells(profiles[f])
        page = fill((TEMPLATES / "framework.html").read_text(), **common,
                    framework=esc(rm["texts"]["framework"][f]), hub=esc(names["hub"]), profile=esc(paths[f].name),
                    heatmap=heatmap_svg(profiles[f], cells, rules), function_legend=function_legend(profiles[f]),
                    share_legend=share_legend(rules), roadmap=roadmap_html(f, steps, rules),
                    data=page_data(profiles[f], cells, rules), script=(TEMPLATES / "report.js").read_text())
        (out_dir / names[f]).write_text(page)
        written.append(out_dir / names[f])

    texts = rm["texts"]
    hub = fill((TEMPLATES / "hub.html").read_text(), **common,
               spider_csf=spider_svg(*spider_values(profiles["csf"], "function"), rules),
               spider_ai_rmf=spider_svg(*spider_values(profiles["ai_rmf"], "category"), rules),
               critical_gaps=point_list(points["critical_gaps"], texts["key_point"], rules, link),
               top_gaps=point_list(points["top_gaps"], texts["key_point_priority"], rules, link),
               at_level_1=point_list(points["at_level_1"], texts["key_point_priority"], rules, link),
               external_ai=point_list([{**o, "level": o["ext_level"]} for o in points["external_ai"]],
                                      texts["external_ai"], rules),
               for_review=point_list(points["for_review"], texts["key_point"], rules),
               lowered=point_list(points["lowered"], texts["key_point"], rules, link),
               roadmap_summary=summary_table(counts, names, rules),
               csf_report=esc(names["csf"]), ai_rmf_report=esc(names["ai_rmf"]),
               csf_profile=esc(paths["csf"].name), ai_rmf_profile=esc(paths["ai_rmf"].name))
    (out_dir / names["hub"]).write_text(hub)
    written.append(out_dir / names["hub"])
    return {"inputs": list(paths.values()), "outputs": written, "hub": out_dir / names["hub"],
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
    ev = audit.begin(audit.run_log(run_dir), "report", {"run_dir": str(run_dir)})
    try:
        rules = roadmap.load_rules()
        result = make_report(run_dir, rules)
    except (FileNotFoundError, ValueError) as e:
        ev.fail(f"[report] ERROR: {e}")
    detail = (f"CSF {result['outcomes']['csf']} outcomes, {result['steps']['csf']} steps; "
              f"AI RMF {result['outcomes']['ai_rmf']} outcomes, {result['steps']['ai_rmf']} steps; "
              f"left out (Included No): CSF {result['left_out']['csf']}, AI RMF {result['left_out']['ai_rmf']}")
    print(f"[report] {detail}. Hub: {result['hub']}")
    ev.finish(inputs=[*result["inputs"], roadmap.ROADMAP_RULES], outputs=result["outputs"], detail=detail)


if __name__ == "__main__":
    main()
