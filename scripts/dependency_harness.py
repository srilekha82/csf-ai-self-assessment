"""
The dependency tree harness's hooks: which outcomes build on which (data/common/dependencies.json), drafted and checked by
agents through the one harness process (harness.py; data/harnesses/dependency_tree.json).

Why:       whether one outcome uses what another produces is judgement, so an agent drafts it and a second checks it, both
           by one rules file (prompts/dependency_tree_rules.md); what a script can decide (real ids, NIST's words found in
           their source, no cycle, nothing said twice) is in dependencies.py, also used by tests/check_data.py.
Called by: harness.py (imported, never run)
Input:     the tree and its checks (dependencies.py), NIST's outcomes of both frameworks
Output:    data/common/dependencies.json (store)

One item is one category with every link into it or its subcategories ("RC.RP"), or one whole function with every link into
the function itself ("PR"). Its value is {"links": [link]}, a link as in the tree without its framework; an empty list says
it builds on nothing. Every change goes to a person (always_review), so whatever is stored a person decided.

The links of the items around one (a category's function, a function's categories) are shown beside it, as drafted in the
same run, else as stored: a broader link may already say what seems missing. So an eval case never goes to the evaluator
of a changed copy of an item it shows (eval_apart).
"""

import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config  # noqa: E402
import dependencies as D  # noqa: E402
from profiles_harness import outcomes  # noqa: E402

NAME = "dependency_tree"
CONFIG = json.loads((config.HARNESSES / f"{NAME}.json").read_text(encoding="utf-8"))
LABELS = CONFIG["show_labels"]
NAMED = re.compile(CONFIG["names_an_outcome"])   # how the AI RMF's texts name another function or outcome


def _load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _rules() -> dict:
    return _load(config.ROADMAP_RULES)["dependency_rules"]


# ── the items ───────────────────────────────────────────────────────────────

def _functions() -> dict:
    """{framework: {function: NIST's text}}, in the cores' order."""
    return {"csf": {s["function_id"]: s["function_text"] for s in _load(config.CSF_CORE)["subcategories"]},
            "ai_rmf": {f["id"]: f["description"] for f in _load(config.AI_CORE)["functions"]}}


def _items() -> dict:
    """{item: framework}: each function, then its categories."""
    cats = outcomes()
    return {i: fw for fw, functions in _functions().items() for f in functions
            for i in (f, *(c for c in cats[fw] if D.function_of(fw, c) == f))}


def _item_of(framework: str, dependant: str) -> str:
    """The item a link into `dependant` belongs to: its category, or the function itself."""
    if D.node_level(framework, dependant) != "subcategory":
        return dependant
    return dependant.split("-")[0] if framework == "csf" else dependant.rsplit(".", 1)[0]


def all_ids() -> list[str]:
    return list(_items())


def missing_ids() -> list[str]:
    """The items with a stored link the script finds something wrong with (NIST's text or the rules changed since)."""
    bad = {_item_of(x["framework"], x["dependant"]) for x, _ in D.problems(D.load(), _rules()) if x}
    return [i for i in _items() if i in bad]


def _stored() -> dict:
    """{item: {"links": [...]}} of every item, in the tree's order."""
    out = {i: {"links": []} for i in _items()}
    for x in D.load():
        out[_item_of(x["framework"], x["dependant"])]["links"].append({k: v for k, v in x.items() if k != "framework"})
    return out


def current(item: str) -> tuple[dict | None, str | None]:
    """(the stored value, who decided it): a person, always (always_review)."""
    return _stored()[item], "human"


def _line(link: dict) -> str:
    return f"{D.label(link)} ({link.get('strength') or link['kind']})"


def _other_links(item: str, draft: dict) -> dict:
    """{item: its links as lines} of the items around one that have links: a category's function, a function's categories."""
    fw = _items()[item]
    tree, function = {**_stored(), **draft}, D.function_of(fw, item)
    around = [function] if item != function else [i for i, f in _items().items()
                                                  if f == fw and i != item and D.function_of(fw, i) == function]
    return {i: [_line(x) for x in tree[i]["links"]] for i in around if tree[i]["links"]}


def _named_in_text(item: str) -> list[dict]:
    """The AI RMF texts under an item that name another function or outcome: what a NIST-stated link can quote. A function's
    own texts name nothing its categories' do not."""
    out = []
    for f in _load(config.AI_CORE)["functions"]:
        for s in f["subcategories"]:
            if s["subcategory_id"].rsplit(".", 1)[0] == item:
                texts = [("ai_rmf_outcome", s["outcome"]), *(("ai_rmf_suggested_actions", a) for a in s["suggested_actions"])]
                out += [{"subcategory": s["subcategory_id"], "source": src, "text": t} for src, t in texts
                        if NAMED.search(t)]
    return out


def prepare(ids: list[str]) -> dict:
    """Both agents' input: every outcome of the frameworks asked about, the sources a link may quote, and per item its id
    (an eval case has another key) and the texts under it that name another outcome. Only the drafter gets the stored links."""
    items, stored, cats, functions = _items(), _stored(), outcomes(), _functions()
    asked = [fw for fw in D.FRAMEWORKS if fw in {items[i] for i in ids}]
    return {"context": {"outcomes": {fw: {f: {"text": text, "categories": {c: v for c, v in cats[fw].items()
                                                                          if D.function_of(fw, c) == f}}
                                          for f, text in functions[fw].items()} for fw in asked},
                        "sources": {fw: {n: s["note"] for n, s in _rules()["sources"].items() if s["framework"] == fw}
                                    for fw in asked}},
            "items": {i: {"item": i, "framework": items[i], **({"named_in_text": named} if (named := _named_in_text(i)) else {}),
                          "stored": stored[i], "other_links": _other_links(i, {})} for i in ids}}


# ── the script's checks ─────────────────────────────────────────────────────

def _tree(values: dict) -> list[dict]:
    """The links of every item as the tree holds them, in the items' order."""
    return [{"framework": fw, **x} for i, fw in _items().items() for x in values[i]["links"]]


def _alone(item: str, value) -> list[str]:
    if not isinstance(value, dict) or set(value) != {"links"} or not isinstance(value["links"], list) \
            or not all(isinstance(x, dict) for x in value["links"]):
        return [f"{item}: the value holds links (a list, empty when it builds on nothing) and nothing else"]
    fw = _items()[item]
    return [f"{item}: {D.label(x)} is not a link into {item}" for x in value["links"]
            if not isinstance(x.get("dependant"), str) or _item_of(fw, x["dependant"]) != item]


def validate(batch: dict, draft: dict) -> list[str]:
    """A draft ({item: value}) checked as it would be stored, in the whole tree: what is wrong with its own links, and what
    it makes wrong in the others'."""
    unknown = [f"{i}: not a function or category" for i in draft if i not in _items()]
    if alone := unknown or [p for i, v in draft.items() for p in _alone(i, v)]:
        return alone
    rules, stored = _rules(), _stored()
    before = {text for _, text in D.problems(_tree(stored), rules)}
    return [text for x, text in D.problems(_tree({**stored, **draft}), rules)
            if text not in before or (x and _item_of(x["framework"], x["dependant"]) in draft)]


# ── what the evaluator and the person see ───────────────────────────────────

def views(batch: dict, draft: dict) -> dict:
    return {i: {"other_links": _other_links(i, draft)} for i in draft}


def _reason(link: dict) -> str:
    return f'"{link["quote"]}" ({link["source"]})' if link["basis"] == "nist_stated" else link["why"]


def show(value: dict | None) -> str:
    """An item as readable text for the review sheet."""
    if not value:
        return ""
    return "\n".join(f"{_line(x)}: {_reason(x)}" for x in value["links"]) or LABELS["no_links"]


def flags(item: str, value: dict) -> list[str]:
    """For the review sheet only: the links a draft adds, drops or changes."""
    old, new = ({(x["prerequisite"], x["dependant"], x["kind"]): x for x in v["links"]} for v in (current(item)[0], value))
    said = (("added", [new[k] for k in new if k not in old]), ("dropped", [old[k] for k in old if k not in new]),
            ("changed", [new[k] for k in new if k in old and new[k] != old[k]]))
    return [LABELS[key].format(links="; ".join(map(_line, links))) for key, links in said if links]


# ── store ───────────────────────────────────────────────────────────────────

def write(values: dict) -> Path:
    """The tree's file from {item: value} of every item: one link per line, in the items' order."""
    doc = _load(config.DEPENDENCIES)
    lines = ",\n".join("    " + json.dumps(x, ensure_ascii=False) for x in _tree(values))
    config.DEPENDENCIES.write_text(f'{{\n  "description": {json.dumps(doc["description"], ensure_ascii=False)},\n'
                                   f'  "links": [\n{lines}\n  ]\n}}\n', encoding="utf-8")
    return config.DEPENDENCIES


def store(entries: dict) -> Path:
    """Write items into the tree: {item: {"value": ..., "decided_by": human}}. The other items keep their links."""
    return write({**_stored(), **{i: e["value"] for i, e in entries.items()}})


# ── the eval set ────────────────────────────────────────────────────────────

def eval_apart(seen: dict, item: str, value: dict) -> bool:
    """Whether what one case shows (`seen`) gives another away: it shows that item's links, and the other case's copy has
    others."""
    return item in seen["other_links"] and seen["other_links"][item] != [_line(x) for x in value["links"]]


def covers(item: str, value: dict) -> list[str]:
    """The kinds of item one is, for an eval set that holds each kind."""
    fw = _items()[item]
    function = D.function_of(fw, item)
    return sorted({"whole function" if item == function else f"category in {function}", *(x.get("strength") or x["kind"] for x in value["links"]),
                   *(f"{fw} {x['basis']}" for x in value["links"]), *([] if value["links"] else ["no links"])})


def _planted(value: dict, p: dict) -> dict | None:
    """A copy of an item with one mistake put in: a link's fields changed (`set`: {"A -> B": {field: value, or null to
    remove it}}), links dropped (`drop`) or added (`add`). None when the item has changed and the mistake no longer fits."""
    links = copy.deepcopy(value["links"])
    by_label = {D.label(x): x for x in links}
    if (set(p.get("set", {})) | set(p.get("drop", []))) - set(by_label) \
            or {D.label(x) for x in p.get("add", [])} & set(by_label):
        return None
    for name, change in p.get("set", {}).items():
        by_label[name].update(change)
        for k in [k for k, v in change.items() if v is None]:
            del by_label[name][k]
    return {"links": [x for x in links if x not in [by_label[n] for n in p.get("drop", [])]] + copy.deepcopy(p.get("add", []))}


def eval_cases() -> list[dict]:
    """The cases a script makes from the stored items it finds nothing wrong with, all decided by a person."""
    from harness import made_cases
    bad = set(missing_ids())
    return made_cases(CONFIG, {i: v for i, v in _stored().items() if i not in bad}, covers, _planted,
                      lambda i, v: validate({}, {i: v}))
