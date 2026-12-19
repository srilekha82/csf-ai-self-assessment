"""
The roadmap's dependency tree: which outcomes build on which, and the checks a tree must pass before the roadmap uses it.

Why:       priority says what matters most, not what has to exist first. The tree adds that path, and every link in it
           must trace back to a NIST text or to a reason a reviewer can check, so it is checked here, by a script.
Called by: roadmap.py (load, expand, cycle), record_dependencies.py (the checks), tests/check_data.py
Input:     data/common/dependencies.json (the accepted tree); data/common/roadmap_rules.json dependency_rules (the
           sources a NIST-stated link may quote); data/ai/ai_rmf_core.json and data/csf/csf2_core.json (the ids, and
           the texts quoted); the AI RMF profile template and the NIST AI 100-1 and CSWP 29 PDFs (texts quoted, when held)
Output:    - (data for the callers)

A link joins a function, a category or a subcategory to another of the same framework, prerequisite -> dependant, and
applies to every subcategory under each side. kind: dependency (it orders the roadmap) or feedback (shown as
"Improves", never orders). strength: parallel (nothing moves; the dependant step says "Revisit when"), order (within a
phase the prerequisite comes first) or move (the prerequisite is pulled up to the dependant's phase). basis:
nist_stated (source and quote: the quote must be found in that source) or own_judgement (why). level: the broader
side's level (function, category or subcategory).
"""

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config  # noqa: E402

# The allowed values of a link, as the review sheet offers them (sheet_specs.json dependencies; levels broadest first,
# frameworks in report order)
_ALLOWED = {c["key"]: tuple(c["allowed"]) for c in
            json.loads(config.SHEET_SPECS.read_text(encoding="utf-8"))["sheets"]["dependencies"]["columns"] if "allowed" in c}
FRAMEWORKS, KINDS, STRENGTHS, BASES, LEVELS = (_ALLOWED[k] for k in ("framework", "kind", "strength", "basis", "level"))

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


def link_level(link: dict) -> str | None:
    lvls = [node_level(link.get("framework"), link.get(side)) for side in ("prerequisite", "dependant")]
    return None if None in lvls else min(lvls, key=LEVELS.index)


@lru_cache(maxsize=None)
def subcategories() -> dict:
    """{framework: [subcategory ids]} of NIST's own lists (CSF 1.1 items withdrawn in 2.0 left out)."""
    csf = [s["subcategory_id"] for s in json.loads(config.CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
           if not s["subcategory_text"].startswith("[Withdrawn")]
    ai = [s["subcategory_id"] for f in json.loads(config.AI_CORE.read_text(encoding="utf-8"))["functions"]
          for s in f["subcategories"]]
    return {"csf": csf, "ai_rmf": ai}


def load(path=None) -> list:
    """The links of the accepted tree (empty if the file holds none)."""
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
def _core_texts(field: str) -> dict:
    """{subcategory id: text of `field`} of the AI RMF core (outcome, or the suggested actions joined)."""
    out = {}
    for f in json.loads(config.AI_CORE.read_text(encoding="utf-8"))["functions"]:
        for s in f["subcategories"]:
            value = s.get(field, "")
            out[s["subcategory_id"]] = normalise(" ".join(value) if isinstance(value, list) else value)
    return out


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
        texts = _core_texts(src["field"])
        sides = [s for s in texts if covers(fw, link["prerequisite"], s) or covers(fw, link["dependant"], s)]
        return None if any(quote in texts[s] for s in sides) else \
            f"quote not found in the {src['field']} of the subcategories under either side"
    text = _whole_text(src["kind"], src["path"])
    if text is None:
        return f"source {name!r} ({src.get('note', name)}) is not held: add {getattr(config, src['path'])}"
    return None if quote in text else f"quote not found in {name}"


# ── the checks ──────────────────────────────────────────────────────────────

def check(links: list, rules: dict, subs: dict | None = None, quotes: bool = True) -> list:
    """Every problem with the tree, as text: unknown ids, overlapping sides, a level that does not match the ids,
    repeats, a NIST-stated link without a traceable quote, an own-judgement link without a why, a cycle."""
    subs = subs or subcategories()
    sources = rules["sources"]
    problems, seen, sound = [], {}, []
    for n, link in enumerate(links, 1):
        where = f"link {n} ({link.get('prerequisite')} -> {link.get('dependant')})"
        fw = link.get("framework")
        bad = [f"{k} {link.get(k)!r} is not one of {allowed}"
               for k, allowed in (("framework", FRAMEWORKS), ("kind", KINDS), ("strength", STRENGTHS), ("basis", BASES))
               if link.get(k) not in allowed]
        problems += [f"{where}: {b}" for b in bad]
        if "framework" in " ".join(bad):
            continue
        for side in ("prerequisite", "dependant"):
            node = link.get(side) or ""
            if not node_level(fw, node) or not any(covers(fw, node, s) for s in subs[fw]):
                problems.append(f"{where}: {side} {node!r} is not a {fw} function, category or subcategory")
        if any(p.startswith(where + ": prerequisite") or p.startswith(where + ": dependant") for p in problems):
            continue
        sound.append(link)
        if any(covers(fw, link["prerequisite"], s) and covers(fw, link["dependant"], s) for s in subs[fw]):
            problems.append(f"{where}: the two sides overlap")
        if link.get("level") != link_level(link):
            problems.append(f"{where}: level is {link.get('level')!r}, the ids give {link_level(link)!r}")
        key = (fw, link["prerequisite"], link["dependant"], link.get("kind"))
        if key in seen:
            problems.append(f"{where}: repeats link {seen[key]}")
        seen.setdefault(key, n)
        if link.get("basis") == "nist_stated" and quotes:
            why = quote_problem(link, sources)
            if why:
                problems.append(f"{where}: {why}")
        if link.get("basis") == "own_judgement" and len((link.get("why") or "").strip()) < 10:
            problems.append(f"{where}: an own-judgement link needs a why a reviewer can check")
    found = cycle(sound, subs)
    if found:
        problems.append(f"the dependency links form a cycle: {' -> '.join(found)}")
    return problems
