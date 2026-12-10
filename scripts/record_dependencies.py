"""
Builds the roadmap's dependency tree: prepares the drafter's input, saves the drafted links for review, checks them,
and saves the tree the maintainer accepts. Nothing an agent writes reaches the roadmap without the maintainer's review.

Why:       the tree decides the order of every client's roadmap, so it is drafted by agents from NIST's texts, checked
           here by a script (real ids, no cycle, every NIST-stated quote found in its source, a why for the rest) and
           accepted by a person, like the AI mapping.
Called by: /dependencies; never in a client run
Input:     data/ai/ai_rmf_core.json, data/csf/csf2_core.json, the AI RMF profile template (the texts per framework);
           a drafter's links file and the evaluator's verdicts; your reviewed sheet (data/common/authoring/
           dependencies.xlsx, imported by sheet_io.py import dependencies)
Output:    data/common/dependency_build/work/input_<framework>.json (the drafter's input, rebuilt from the core JSON
           each time, not committed); dependency_build/judgement_log/ (write-once records: each draft exactly as the
           drafter handed it in, with the evaluation, and each accept) and audit.jsonl; data/common/authoring/
           dependencies_draft.json and dependencies.xlsx (the review); data/common/dependencies.json (on accept)

Usage: .venv/bin/python ./scripts/record_dependencies.py input <csf|ai_rmf>
       .venv/bin/python ./scripts/record_dependencies.py record <csf|ai_rmf> <links.json> [--evaluation F] --model M [--session S] [--force]
       .venv/bin/python ./scripts/record_dependencies.py check [--draft]
       .venv/bin/python ./scripts/record_dependencies.py accept

  input    writes the drafter's input (to work/, not committed) for one framework: its functions, categories and subcategories with NIST's
           texts, the sources a NIST-stated link may quote, and where each text is held.
  record   saves a drafter's links for one framework into the draft (replacing that framework's links) and exports
           the review sheet. The links file: {"links": [...]}, each link as in dependencies.json without decided_by;
           the evaluation: {"verdicts": [{prerequisite, dependant, kind, verdict: pass|fail, reason}], "missing":
           [links it says should exist, with a reason]}. A link is marked needs_human_review when the evaluator failed
           it, when it fails a check, when it is a `move` (only the maintainer confirms one), and when a GOVERN link
           to another function is not `parallel`; the evaluator's missing links are added, marked too. --force
           overwrites a sheet with edits that were never imported. Recorded through audit.record_agent_output: the whole
           file is rejected on any problem, and a write-once judgement record keeps it, the evaluation, the model and
           the prompt hashes.
  check    runs the checks on the accepted tree (or, with --draft, on the draft); exits 1 on any problem.
  accept   saves the draft as dependencies.json once the sheet is imported, every check passes and every link is
           pass. decided_by: drafter if the link is as drafted (the latest judgement record of its framework), maintainer if
           you changed or added it. A write-once record of the accepted tree goes to the judgement log.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import audit  # noqa: E402
import config  # noqa: E402
import dependencies as D  # noqa: E402
import sheet_io  # noqa: E402

LOG = config.DEPENDENCY_BUILD / "audit.jsonl"
FIELDS = ("framework", "prerequisite", "dependant", "kind", "level", "strength", "basis", "source", "quote", "why")
REVIEW = "needs_human_review"


def rules() -> dict:
    return json.loads(config.ROADMAP_RULES.read_text())["dependency_rules"]


def read_json(path) -> dict:
    return json.loads(Path(path).read_text())


def drafter_input(framework: str) -> dict:
    """Every function, category and subcategory of the framework with NIST's text, and the sources."""
    r = rules()
    if framework == "csf":
        rows = [s for s in read_json(config.CSF_CORE)["subcategories"] if not s["subcategory_text"].startswith("[Withdrawn")]
        functions = list({s["function_id"]: s["function_text"] for s in rows}.items())
        categories = list({s["category_id"]: s["category_text"] for s in rows}.items())
        subs = [{"id": s["subcategory_id"], "text": s["subcategory_text"]} for s in rows]
    else:
        fns = read_json(config.AI_CORE)["functions"]
        functions = [(f["id"], f["description"]) for f in fns]
        categories = list({s["subcategory_id"].rsplit(".", 1)[0]: "" for f in fns for s in f["subcategories"]}.items())
        subs = [{"id": s["subcategory_id"], "text": s["outcome"]} for f in fns for s in f["subcategories"]]
    sources = {name: {**src, "held_at": str(getattr(config, src["path"])) if "path" in src else str(config.AI_CORE),
                      "held": Path(getattr(config, src["path"])).is_file() if "path" in src else True}
               for name, src in r["sources"].items() if src["framework"] == framework}
    return {"framework": framework, "govern": r["govern"][framework], "sources": sources,
            "functions": [{"id": i, "text": t} for i, t in functions],
            "categories": [{"id": i, "text": t} for i, t in categories], "subcategories": subs}


def normalised(link: dict, framework: str) -> dict:
    out = {k: (link.get(k) or "").strip() if isinstance(link.get(k, ""), str) else link.get(k) for k in FIELDS}
    out["framework"] = out["framework"] or framework
    out["level"] = D.link_level(out) or out["level"]
    return out


def flag(link: dict, reason: str) -> None:
    link["status"] = REVIEW
    link["review_reason"] = "; ".join(r for r in (link.get("review_reason", ""), reason) if r)


def record(framework: str, links_file: Path, evaluation: Path | None, force: bool, model: str,
           session: str | None) -> None:
    """The one recording contract (audit.record_agent_output): the whole file is checked, then stored in the draft,
    and a write-once record of exactly what the drafter handed in (with the evaluation) goes to the judgement log."""
    eval_doc = read_json(evaluation) if evaluation else {}

    def validate(data: dict) -> list:
        links = data.get("links")
        if not isinstance(links, list):
            return ["the file needs a list under 'links'"]
        return [f"link {n}: framework {x.get('framework')!r}, not {framework!r}" for n, x in enumerate(links, 1)
                if (x.get("framework") or framework) != framework]

    def store(data: dict) -> tuple[Path, str]:
        out, line = review_rows(framework, data["links"], eval_doc)
        old = read_json(config.DEPENDENCIES_DRAFT) if config.DEPENDENCIES_DRAFT.is_file() else {}
        kept = [x for x in old.get("links", []) if x.get("framework") != framework]
        spec = sheet_io.load_spec("dependencies")
        doc = {"description": spec["json_description"], "source": old.get("source"),
               "source_sha": old.get("source_sha"), "links": kept + out}
        config.DEPENDENCIES_DRAFT.parent.mkdir(parents=True, exist_ok=True)
        config.DEPENDENCIES_DRAFT.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
        sheet_io.export_sheet(spec, config.DEPENDENCIES_XLSX, config.DEPENDENCIES_DRAFT, LOG, force)
        return config.DEPENDENCIES_DRAFT, line

    audit.record_agent_output(
        log_path=LOG, log_dir=config.DEPENDENCY_LOG, step="record_dependencies",
        args={"framework": framework, "links": str(links_file), "evaluation": str(evaluation)}, file=links_file,
        validate=validate, store=store, model=model, session=session, prompts=config.DEPENDENCY_PROMPTS,
        log_name=f"dependencies_{framework}", extra_inputs=[evaluation] if evaluation else [],
        extra_record={"framework": framework, "evaluation_file": str(evaluation or ""), "evaluation": eval_doc})


def review_rows(framework: str, drafted: list, eval_doc: dict) -> tuple[list, str]:
    """The draft's rows for review: each link with status and review_reason, then the evaluator's missing links."""
    links = [normalised(x, framework) for x in drafted]
    verdicts = {(v["prerequisite"], v["dependant"], v.get("kind", "dependency")): v
                for v in eval_doc.get("verdicts", [])}
    missing = [normalised(x, framework) for x in eval_doc.get("missing", [])]
    r, out = rules(), []
    govern = r["govern"][framework]
    for link in links:
        link.update(status="pass", review_reason="")
        v = verdicts.get((link["prerequisite"], link["dependant"], link["kind"]))
        if v and v.get("verdict") != "pass":
            flag(link, f"Evaluator: {v.get('reason', '')}")
        if link["strength"] == "move":
            flag(link, "move: confirm it is a hard prerequisite")
        if (link["kind"] == "dependency" and link["strength"] != "parallel" and D.covers(framework, govern, first_sub(link))
                and not D.covers(framework, govern, first_sub(link, "dependant"))):
            flag(link, "GOVERN link that is not parallel")
        out.append(link)
    for link in missing:
        link.update(status=REVIEW, review_reason="Missing: the evaluator says this link should exist (its reason is in Why)")
        out.append(link)
    for problem in D.check(out, r):
        n = int(problem.split()[1]) if problem.startswith("link ") else None
        for link in ([out[n - 1]] if n else out):
            flag(link, problem.split(": ", 1)[1] if n else problem)
    flagged = sum(x["status"] == REVIEW for x in out)
    return out, f"{framework}: {len(links)} links drafted, {len(missing)} added as missing, {flagged} for your review"


def drafted_links() -> set:
    """Every link as the drafters last handed it in (the latest judgement record per framework), to tell the
    maintainer's changes apart."""
    out = set()
    for fw in D.FRAMEWORKS:
        records = sorted(config.DEPENDENCY_LOG.glob(f"*_dependencies_{fw}.json"))
        if records:
            snap = read_json(records[-1])["output_snapshot"]["links"]
            out |= {json.dumps({k: normalised(x, fw)[k] for k in FIELDS}, sort_keys=True) for x in snap}
    return out


def first_sub(link: dict, side: str = "prerequisite") -> str:
    """A subcategory under one side of the link (to test which function it belongs to)."""
    subs = D.subcategories()[link["framework"]] if link["framework"] in D.FRAMEWORKS else []
    return next((s for s in subs if D.covers(link["framework"], link[side], s)), "")


def check(draft: bool) -> int:
    path = config.DEPENDENCIES_DRAFT if draft else config.DEPENDENCIES
    links = read_json(path)["links"]
    problems = D.check(links, rules())
    for p in problems:
        print(f"  - {p}")
    print(f"[record_dependencies] {path.name}: {len(links)} links, {len(problems)} problems")
    return 1 if problems else 0


def accept() -> None:
    ev = audit.begin(LOG, "accept_dependencies", {}, actor="human")
    spec = sheet_io.load_spec("dependencies")
    current, why = sheet_io.sheet_status("dependencies", config.DEPENDENCIES_XLSX, config.DEPENDENCIES_DRAFT)
    if not current:
        ev.fail(f"[record_dependencies] ERROR: the review sheet is {why}")
    links = read_json(config.DEPENDENCIES_DRAFT)["links"]
    problems = D.check(links, rules()) + [f"link {n} ({x['prerequisite']} -> {x['dependant']}): status is "
                                          f"{x.get('status') or 'blank'}, not pass"
                                          for n, x in enumerate(links, 1) if x.get("status") != "pass"]
    if problems:
        ev.reject(problems, config.DEPENDENCIES_DRAFT.name, [config.DEPENDENCIES_DRAFT], verb="accepted")
    drafted = drafted_links()
    out = []
    for x in links:
        link = {k: x.get(k) or "" for k in FIELDS}
        link["decided_by"] = "drafter" if json.dumps(link, sort_keys=True) in drafted else "maintainer"
        out.append(link)
    doc = read_json(config.DEPENDENCIES)
    doc["links"] = out
    config.DEPENDENCIES.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    counts = {}
    for x in out:
        key = f"{x['framework']} {x['level']} {x['strength']} {x['basis']}"
        counts[key] = counts.get(key, 0) + 1
    line = f"accepted {len(out)} links -> {config.DEPENDENCIES.name}: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    record_file = audit.write_once_record(config.DEPENDENCY_LOG, "dependencies_accepted", {
        "recorded_at": audit.datetime.now(audit.timezone.utc).isoformat(), "step": "accept_dependencies",
        "decided_by": "human", "sheet": {"path": str(config.DEPENDENCIES_XLSX), "sha": audit.sha(config.DEPENDENCIES_XLSX)},
        "accepted_snapshot": out})
    print(f"[record_dependencies] {line}; audit record -> {record_file.name}")
    ev.finish(inputs=[config.DEPENDENCIES_DRAFT, config.DEPENDENCIES_XLSX], outputs=[config.DEPENDENCIES, record_file],
              detail=line)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("input")
    p.add_argument("framework", choices=D.FRAMEWORKS)
    p = sub.add_parser("record")
    p.add_argument("framework", choices=D.FRAMEWORKS)
    p.add_argument("links", type=Path)
    p.add_argument("--evaluation", type=Path)
    p.add_argument("--force", action="store_true")
    p.add_argument("--model", required=True, help="model id of the drafter")
    p.add_argument("--session", help="session reference, e.g. evaluator=<model id>")
    p = sub.add_parser("check")
    p.add_argument("--draft", action="store_true")
    sub.add_parser("accept")
    args = ap.parse_args(argv)
    if args.mode == "input":
        config.DEPENDENCY_WORK.mkdir(parents=True, exist_ok=True)
        out = config.DEPENDENCY_WORK / f"input_{args.framework}.json"
        doc = drafter_input(args.framework)
        out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
        unheld = [n for n, s in doc["sources"].items() if not s["held"]]
        print(f"[record_dependencies] {out}: {len(doc['subcategories'])} subcategories, sources "
              f"{sorted(doc['sources'])}" + (f"; not held: {unheld}" if unheld else ""))
    elif args.mode == "record":
        record(args.framework, args.links, args.evaluation, args.force, args.model, args.session)
    elif args.mode == "check":
        sys.exit(check(args.draft))
    else:
        accept()


if __name__ == "__main__":
    main()
