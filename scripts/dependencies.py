"""
The roadmap's dependency tree: which outcomes build on which, and the checks a tree must pass before the roadmap uses it.

Why:       priority says what matters most, not what has to exist first. The tree adds that path, and every link in it
           must trace back to a NIST text or to a reason a reviewer can check, so it is checked here, by a script.
Called by: roadmap.py (load, expand, cycle), dependency_harness.py (the checks, on a draft), tests/check_data.py
Input:     data/common/dependencies.json (the tree); data/common/roadmap_rules.json dependency_rules (the allowed values,
           the sources a NIST-stated link may quote, the functions that come first) and scoring_rules.json governance
           (each framework's governance function); data/ai/ai_rmf_core.json and data/csf/csf2_core.json (the ids, and
           the texts quoted); the AI RMF profile template and the NIST AI 100-1 and CSWP 29 PDFs (texts quoted, when held)
Output:    - (data for the callers)

A link joins a function, a category or a subcategory to another of the same framework, prerequisite -> dependant, and
applies to every subcategory under each side. kind: dependency (it orders the roadmap) or feedback (shown as
"Improves", never orders). strength, of a dependency only: parallel (nothing moves; listed once as a foundation), order
(within a phase the prerequisite comes first) or move (the prerequisite is pulled up to the dependant's phase). basis:
nist_stated (source and quote: the quote must be found in that source) or own_judgement (why).
"""

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config  # noqa: E402

# The allowed values of a link (frameworks in report order)
_VALUES = json.loads(config.ROADMAP_RULES.read_text(encoding="utf-8"))["dependency_rules"]["values"]
FRAMEWORKS, KINDS, STRENGTHS, BASES = (tuple(_VALUES[k]) for k in ("framework", "kind", "strength", "basis"))
SIDES = ("prerequisite", "dependant")
REASON = {"nist_stated": ("source", "quote"), "own_judgement": ("why",)}   # the fields that carry each basis

PATTERNS = {
    "csf": {"subcategory": re.compile(r"^[A-Z]{2}\.[A-Z]{2}-\d{2}$"), "category": re.compile(r"^[A-Z]{2}\.[A-Z]{2}$"),
            "function": re.compile(r"^[A-Z]{2}$")},
    "ai_rmf": {"subcategory": re.compile(r"^[A-Z]+ \d+\.\d+$"), "category": re.compile(r"^[A-Z]+ \d+$"),
               "function": re.compile(r"^[A-Z]+$")},
}


def node_level(framework: str, node: str) -> str | None:
    """function, category or subcategory, from the shape of the id; None if it has none of them."""
    for lvl, pattern in PATTERNS.get(framework, {}).items():
        if pattern.match(node or ""):
            return lvl
    return None


def covers(framework: str, node: str, sub: str) -> bool:
    """Is subcategory `sub` the node itself or under it?"""
    lvl = node_level(framework, node)
    if lvl == "subcategory":
        return sub == node
    if lvl == "category":
        return (sub.split("-")[0] if framework == "csf" else sub.rsplit(".", 1)[0]) == node
    if lvl == "function":
        return (sub[:2] if framework == "csf" else sub.split()[0]) == node
    return False


def under(framework: str, node: str) -> frozenset:
    """The subcategories a function, category or subcategory covers."""
    return frozenset(s for s in subcategories().get(framework, []) if covers(framework, node, s))


@lru_cache(maxsize=None)
def subcategories() -> dict:
    """{framework: [subcategory ids]} of NIST's own lists (CSF 1.1 items withdrawn in 2.0 left out)."""
    csf = [s["subcategory_id"] for s in json.loads(config.CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
           if not s["subcategory_text"].startswith("[Withdrawn")]
    ai = [s["subcategory_id"] for f in json.loads(config.AI_CORE.read_text(encoding="utf-8"))["functions"]
          for s in f["subcategories"]]
    return {"csf": csf, "ai_rmf": ai}


def load(path=None) -> list:
    """The links of the tree (empty if the file holds none)."""
    return json.loads(Path(path or config.DEPENDENCIES).read_text(encoding="utf-8"))["links"]


def expand(links: list, subs: dict) -> list:
    """[(link, prerequisite subcategory, dependant subcategory)] for every link, over `subs` ({framework: [ids]})."""
    out = []
    for link in links:
        fw = link["framework"]
        pres = [s for s in subs.get(fw, []) if covers(fw, link["prerequisite"], s)]
        deps = [s for s in subs.get(fw, []) if covers(fw, link["dependant"], s)]
        out += [(link, p, d) for p in pres for d in deps if p != d]
    return out


def cycle(links: list, subs: dict | None = None) -> list:
    """A cycle among the dependency links once expanded to subcategories (feedback links left out), as ids, or []."""
    graph = {}
    for link, p, d in expand([x for x in links if x.get("kind") == "dependency"], subs or subcategories()):
        graph.setdefault(p, set()).add(d)
    state = {}
    for start in graph:
        if state.get(start):
            continue
        stack, path = [(start, iter(sorted(graph.get(start, ()))))], [start]
        state[start] = 1
        while stack:
            node, children = stack[-1]
            nxt = next(children, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
                path.pop()
            elif state.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            elif not state.get(nxt):
                state[nxt] = 1
                stack.append((nxt, iter(sorted(graph.get(nxt, ())))))
                path.append(nxt)
    return []


# ── sources (what a NIST-stated quote must be found in) ─────────────────────

def normalise(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("–", "-").replace("—", "-").replace(" ", " ")
    text = re.sub(r"-\s*\n\s*", "", text)          # a word broken across lines in a PDF
    return "".join(text.lower().split())      # spaces dropped: PDF text often loses or adds them


@lru_cache(maxsize=None)
def _core_texts(framework: str, field: str) -> dict:
    """{subcategory id: text of `field`} of a framework's core (the outcome, or the suggested actions joined)."""
    if framework == "csf":
        rows = json.loads(config.CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
    else:
        rows = [s for f in json.loads(config.AI_CORE.read_text(encoding="utf-8"))["functions"] for s in f["subcategories"]]
    return {s["subcategory_id"]: normalise(" ".join(v) if isinstance(v := s.get(field, ""), list) else v) for s in rows}


@lru_cache(maxsize=None)
def _whole_text(kind: str, path_name: str) -> str | None:
    path = getattr(config, path_name)
    if not Path(path).is_file():
        return None
    if kind == "template":
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True)
        return normalise(" ".join(str(v) for ws in wb.worksheets for row in ws.iter_rows(values_only=True)
                                  for v in row if isinstance(v, str)))
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        return normalise("\n".join(p.extract_text() or "" for p in pdf.pages))


def quote_problem(link: dict, sources: dict) -> str | None:
    """Why the link's quote cannot be traced to its source, or None."""
    name, quote = link.get("source") or "", normalise(link.get("quote") or "")
    src = sources.get(name)
    if not src:
        return f"source {name!r} is not one of {sorted(sources)}"
    if src["framework"] != link["framework"]:
        return f"source {name!r} is for {src['framework']}, the link is {link['framework']}"
    if not quote:
        return "a NIST-stated link needs the quote that names the other side"
    if src["kind"] == "core_field":
        fw = link["framework"]
        texts = _core_texts(fw, src["field"])
        sides = [s for s in texts if covers(fw, link["prerequisite"], s) or covers(fw, link["dependant"], s)]
        return None if any(quote in texts[s] for s in sides) else \
            f"quote not found in the {src['field']} of the subcategories under either side"
    text = _whole_text(src["kind"], src["path"])
    if text is None:
        return f"source {name!r} ({src.get('note', name)}) is not held: add {getattr(config, src['path'])}"
    return None if quote in text else f"quote not found in {name}"


# ── the checks ──────────────────────────────────────────────────────────────

def label(link: dict) -> str:
    return f"{link.get('prerequisite')} -> {link.get('dependant')}"


def function_of(framework: str, node: str) -> str:
    return node[:2] if framework == "csf" else node.split()[0]


def shape_problems(link: dict) -> list[str]:
    """The fields of one link: known values, a strength for a dependency only, and only its basis's own fields, filled."""
    out = [f"{k} {link.get(k)!r} is not one of {allowed}" for k, allowed in
           (("framework", FRAMEWORKS), ("kind", KINDS), ("basis", BASES)) if link.get(k) not in allowed]
    if out:
        return out
    if link["kind"] == "dependency" and link.get("strength") not in STRENGTHS:
        out.append(f"strength {link.get('strength')!r} is not one of {STRENGTHS}")
    if link["kind"] == "feedback" and "strength" in link:
        out.append("a feedback link has no strength")
    needs = REASON[link["basis"]]
    out += [f"{link['basis']} needs {k}" for k in needs if not isinstance(link.get(k), str) or len(link[k].strip()) < 5]
    extra = set(link) - {"framework", *SIDES, "kind", "strength", "basis", *needs}
    return out + ([f"fields it does not have: {', '.join(sorted(extra))}"] if extra else [])


def side_problems(link: dict) -> list[str]:
    """Real ids that do not overlap."""
    fw = link["framework"]
    out = [f"{side} {link.get(side)!r} is not a {fw} function, category or subcategory"
           for side in SIDES if not under(fw, link.get(side) or "")]
    return out or (["the two sides overlap"] if under(fw, link["prerequisite"]) & under(fw, link["dependant"]) else [])


def order_problems(link: dict, rules: dict) -> list[str]:
    """What the rules fix about a dependency: GOVERN to another function is parallel and nothing else is; a move joins two
    subcategories; no link into GOVERN, or into a function that comes first, from a later one."""
    if link["kind"] != "dependency":
        return []
    fw = link["framework"]
    first = [_governance()[fw], *rules["functions_first"][fw]]
    pre, dep = (function_of(fw, link[side]) for side in SIDES)
    out = []
    if (pre == first[0] and dep != pre) != (link["strength"] == "parallel"):
        out.append(f"parallel is for {first[0]} to another function, always and only")
    if link["strength"] == "move" and any(node_level(fw, link[side]) != "subcategory" for side in SIDES):
        out.append("a move joins two subcategories")
    if dep in first and pre != dep and pre not in first[:first.index(dep)]:
        out.append(f"{dep} comes before {pre}: only a feedback link runs back")
    return out


@lru_cache(maxsize=None)
def _governance() -> dict:
    return json.loads(config.SCORING_RULES.read_text(encoding="utf-8"))["governance"]["functions"]


def said_already(link: dict, links: list) -> dict | None:
    """The broader link of the same kind and strength that already says this one, or None. An order link from a narrower
    prerequisite is not a repeat: the roadmap names it first."""
    pre, dep = (under(link["framework"], link[side]) for side in SIDES)
    for b in links:
        if b is link or any(b.get(k) != link.get(k) for k in ("framework", "kind", "strength")):
            continue
        b_pre, b_dep = (under(b["framework"], b[side]) for side in SIDES)
        if pre <= b_pre and dep <= b_dep and (pre, dep) != (b_pre, b_dep) \
                and not (pre < b_pre and link.get("strength") == "order"):
            return b
    return None


def problems(links: list, rules: dict) -> list[tuple[dict | None, str]]:
    """[(link, what is wrong with it)] of a whole tree; the link is None for a cycle."""
    found, sound, seen = [], [], set()
    for link in links:
        bad = shape_problems(link) or side_problems(link)
        if not bad:
            sound.append(link)
            bad = order_problems(link, rules)
            key = tuple(link[k] for k in ("framework", *SIDES, "kind"))
            bad += ["the same link twice"] if key in seen else []
            seen.add(key)
            if link["basis"] == "nist_stated" and (why := quote_problem(link, rules["sources"])):
                bad.append(why)
        found += [(link, f"{label(link)}: {b}") for b in bad]
    found += [(x, f"{label(x)}: {label(b)} already says it") for x in sound if (b := said_already(x, sound))]
    if ring := cycle(sound):
        found.append((None, f"the dependency links form a cycle: {' -> '.join(ring)}"))
    return found


def check(links: list, rules: dict) -> list[str]:
    """Every problem with a tree, as text."""
    return [text for _, text in problems(links, rules)]
