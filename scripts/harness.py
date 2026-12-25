"""
One process for every agent harness: a drafter writes items, a second agent in a fresh context (the evaluator) gives a
verdict on every check of every item, the drafter revises what failed once, the evaluator judges the revision, and a
person decides what still fails, in one review sheet whose layout is the same for every harness.

Why:       every harness follows the same steps, so the steps live here once, in a script any agent can follow: `next`
           does the script steps itself and prints the one agent step to do, as JSON. Claude Code follows it with
           subagents (/harness); harness_driver.py follows the same output, calling the models its settings name.
Called by: /harness, /harness-eval, harness_driver.py (maintenance only; never in a client run)
Input:     data/harnesses/ (common.json and one file per harness), each harness's module (its hooks), the agents' files
Output:    the harness's store (through its module), review/<harness>.json and its review sheet, judgement_log/ records,
           data/evals/<harness>/ (the eval set, and per evaluator model results/<model>.json, its exam: the latest
           `exam_runs` full runs, and <model>_quick.json when a quick run is newer)

Usage: .venv/bin/python ./scripts/harness.py <command> <harness> [options]
  start <h> --tag T (--ids ID ... | --missing | --all | --redraft) --drafter-model M --evaluator-model M [--replace-human]
                       prepares the drafter's input in work/<h>/<T>/
  start <h> --tag T --eval [--quick] [--batch-size N] --evaluator-model M
                       an eval run: the evaluator judges the eval set's cases (it is not told which are planted).
                       A full run is one of the runs (common.json exam_runs) of that model's exam, and all must pass;
                       --quick: only the harness's quick subset (eval_quick), for tuning a prompt; with
                       `tuning_items` in its file, quick runs use only those items and full runs only the others
  start <h> --tag T --check [ID ...] --evaluator-model M
                       check only: the evaluator judges what is stored (all items, or the ids), no drafter; what it
                       fails waits in the review sheet as stored (pass or redraft); nothing stored changes
  start <h> --tag T --recheck [--current-too] --evaluator-model M
                       re-check: the evaluator judges again the undecided lines of the review sheet (after the rules
                       changed); only their reasons change (and what the draft counts as written from: the
                       evaluator judged it against today's)
  next <h> --tag T     the next step. Script steps are done here; the agent steps still to do are printed as JSON
                       ({"step": "agents", "tasks": [{"role", "prompt", "inputs", "output", "model", "instruction"}]})
                       and the command stops: run every task (each a fresh agent; they can run side by side), then
                       `next` again. {"step": "done"} or {"step": "stopped"} ends the run; "done"
                       carries "then", the harness's after_store commands, when anything was stored: run them.
  review export <h> [--force]   review/<h>.json -> the review sheet (one line per item waiting for you)
  review import <h>             your decisions in the sheet -> stored (pass), dropped (keep_old), or waiting for a
                                redraft with your note (redraft: start --redraft); each decision joins the eval set
  eval-build <h>       (re)makes the eval set's script cases (accepted and planted); your decisions are kept
  list                 the harnesses

The steps of a run (`next`), in order: drafter (turn 1) → the script's checks on the draft (problems go back to the
drafter, at most max_fix_attempts times) → the evaluator's input (the items as each kind of reader sees them, the
module's views) → evaluator → the verdicts' checks (a verdict on every check of every item) → when anything failed,
the drafter revises only those items (turn 2) and the evaluator judges them → assemble (an item passes iff the last
verdict fails nothing) → record: the passing items are stored through the module (decided_by agent), the others wait
in review/<h>.json for you, and the review sheet is exported. An item a person decided is never overwritten unless the
run was started with --replace-human. A harness with `always_review` stores nothing by itself: a draft that passes waits
for you too, with the evaluator's verdict as advice (one that passes and changes nothing is dropped), so its runs need
no --replace-human. The record goes through audit.record_agent_output, which keeps the latest record of each harness.
Every agent step is split into parts of the harness's batch_size items, each part a separate agent with only its
part's input (compact JSON); the script merges the parts. A harness hands its rules files (prompts.rules) to both
agents with their input: the drafter writes by the same rules the evaluator checks against. A module with a `hints`
hook adds, per item, what its script flagged but cannot decide (script_hints), for the evaluator to judge. A module
with a `flags` hook adds lines to the review sheet that only you see (what a draft would change), never the evaluator.

The files of one run, in work/<h>/<T>/: state.json, batch.json; per agent step (gen1, eval1, gen2, eval2) the parts'
inputs <step>_in<k>.json and outputs <step>_<k>.json, the merged <step>.json, and <step>_<k>_problems.json with
<step>_<k>_rejected<n>.json for a part sent back; calls.json, only from harness_driver.py: what each call to a model
used, summed up in the run's record or result; record.json. The folder is deleted when the run ends. The verdict
format, the same for every harness: {"<item>": {"checks": {"<check>": {"verdict": "pass" | "fail" | "n/a",
"reason": "...", "severity": "must_fix" | "minor"}}}}, a reason on every fail. Only a must_fix fail (a fail with no
severity counts as must_fix) fails an item; a minor one is a note: kept in the judgement record, and shown beside the
reasons of an item that waits for review. A draft: {"<item>": <value>}, only the items it writes.
"""

import argparse
import contextlib
import importlib
import json
import re
import shutil
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).parent))
import config  # noqa: E402
import audit  # noqa: E402

def load_registry() -> dict:
    """common.json, with every other file of data/harnesses/ as one harness under "harnesses" (named by its file)."""
    common = json.loads(config.HARNESS_COMMON.read_text(encoding="utf-8"))
    return {**common, "harnesses": {p.stem: json.loads(p.read_text(encoding="utf-8"))
                                    for p in sorted(config.HARNESSES.glob("*.json")) if p != config.HARNESS_COMMON}}


REGISTRY = load_registry()
# what only the drafter gets: the stored item (beside a planted copy it would show the evaluator what was changed) and
# your note on a redraft (the evaluator judges the draft, not the instruction); for the mapping, the area's other
# functions as stored (the evaluator gets them as drafted, in as_seen) and the rows you removed; for the questions, the
# nearest questions elsewhere, picked with the stored ones (the evaluator gets those nearest to the draft, in as_seen);
# for the dependency tree, the links of the other items (the evaluator gets them as drafted, in as_seen)
DRAFTER_ONLY = ("stored", "stored_by", "your_note", "previous_draft", "rest_of_area", "removed_by_person", "asked_elsewhere",
                "other_links")
TEXTS = REGISTRY["texts"]   # every wording this script writes


def rules_files(cfg: dict) -> list[str]:
    """A harness's rules files: `prompts.rules` names one, or several (rules harnesses share, then its own)."""
    rules = cfg["prompts"].get("rules") or []
    return [rules] if isinstance(rules, str) else rules


def prompt_files(cfg: dict) -> list[str]:
    return rules_files(cfg) + [cfg["prompts"]["drafter"], cfg["prompts"]["evaluator"]]


# ── the harness ─────────────────────────────────────────────────────────────

class Harness:
    def __init__(self, name: str):
        if name not in REGISTRY["harnesses"]:
            sys.exit(f"[harness] ERROR: no harness {name!r} (known: {', '.join(REGISTRY['harnesses'])})")
        self.name, self.cfg = name, REGISTRY["harnesses"][name]
        self.module = importlib.import_module(self.cfg["module"])
        self.build = Path(getattr(config, self.cfg["build"]))
        self.work = self.build / config.HARNESS_WORK / name
        self.review_file = self.build / config.HARNESS_REVIEW / f"{name}.json"
        self.sheet = Path(getattr(config, self.cfg["review_sheet"]))
        self.log = audit.log_in(self.build)
        self.log_dir = self.build / config.HARNESS_LOG
        self.evals = config.EVALS / self.cfg["eval_set"]
        self.checks = list(self.cfg["checks"])
        self.always_review = bool(self.cfg.get("always_review"))   # every change waits for a person, passed or not
        self.prompts = prompt_files(self.cfg)
        self.evaluator_prompts = [p for p in self.prompts if p != self.cfg["prompts"]["drafter"]]

    def run_dir(self, tag: str) -> Path:
        return self.work / tag

    def pending(self) -> dict:
        return load(self.review_file) if self.review_file.is_file() else {}

    def save_pending(self, data: dict) -> None:
        self.review_file.parent.mkdir(parents=True, exist_ok=True)
        dump(self.review_file, data)

    def cases_file(self) -> Path:
        return self.evals / "cases.json"

    def result_name(self, model: str) -> str:
        """The name of one evaluator model's result file: a code is added when the model's name cannot be a file name."""
        safe = re.sub(r"[^A-Za-z0-9.-]+", "-", model)
        return safe if safe == model else f"{safe}-{audit.json_sha(model)[:6]}"

    def exam(self, model: str) -> dict:
        """The exam of one evaluator model as recorded: {"passed", "runs": [the full runs' results]}."""
        f = self.evals / "results" / f"{self.result_name(model)}.json"
        return load(f) if f.is_file() else {"evaluator_model": model, "passed": False, "runs": []}

    def evaluator_prompts_now(self) -> list[dict]:
        return [{"path": p, "sha": audit.sha(config.REPO_ROOT / p)} for p in self.evaluator_prompts]


def load(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump(path: Path, data) -> Path:
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return Path(path)


def emit(obj: dict) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def rel(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(config.REPO_ROOT))
    except ValueError:
        return str(path)


# ── start ───────────────────────────────────────────────────────────────────

def start(h: Harness, args) -> None:
    ev = audit.begin(h.log, f"harness_start_{h.name}", {"tag": args.tag, "eval": args.eval})
    d = h.run_dir(args.tag)
    if d.exists():
        ev.fail(f"[harness] ERROR: {rel(d)} exists: carry on with `next {h.name} --tag {args.tag}`, or delete it to "
                f"start again")
    if args.eval:
        if not h.cases_file().is_file():
            ev.fail(f"[harness] ERROR: no eval set at {rel(h.cases_file())}: run `eval-build {h.name}` first")
        cases = eval_pool(h, load(h.cases_file())["cases"], bool(args.quick))
        if args.quick:
            cases = quick_cases(h, cases)
        batch = h.module.prepare(sorted({c["item"] for c in cases}))
        d.mkdir(parents=True)
        dump(d / "batch.json", batch)
        evalin = {"context": batch["context"], "checks": h.cfg["checks"],
                  "items": {c["id"]: eval_item(h, batch["items"][c["item"]], c["value"],
                                               h.module.views(batch, {c["item"]: c["value"]})[c["item"]])
                            for c in cases}}
        dump(d / "evalin.json", evalin)
        state = {"harness": h.name, "mode": "eval", "evaluator_model": args.evaluator_model, "quick": bool(args.quick),
                 "batch_size": args.batch_size,
                 "prompts": h.evaluator_prompts_now(),
                 "case_ids": [c["id"] for c in cases], "cases_sha": audit.sha(h.cases_file()), "attempts": {}}
        dump(d / "state.json", state)
        size = "quick" if args.quick else "full"
        ev.finish(outputs=[d / "evalin.json"], detail=f"eval run {args.tag} ({size}): {len(cases)} cases")
        print(f"[harness] eval run {args.tag} ({size}): {len(cases)} cases → {rel(d)}; "
              f"next: `next {h.name} --tag {args.tag}`")
        return

    if args.check is not None:
        return start_check(h, args, ev, d)
    if args.recheck:
        return start_recheck(h, args, ev, d)
    pending = h.pending()
    notes = {}
    if args.redraft:
        notes = {i: e for i, e in pending.items() if e.get("decision") == "redraft"}
        ids = list(notes)
    elif args.missing:
        ids = h.module.missing_ids()
    elif args.all:
        ids = h.module.all_ids()
    else:
        ids = args.ids or []
    unknown = sorted(set(ids) - set(h.module.all_ids()))
    if unknown:
        ev.fail(f"[harness] ERROR: not items of {h.name}: {', '.join(unknown)}")
    human = [i for i in ids if h.module.current(i)[1] == "human"]
    if human and not args.replace_human and not args.redraft and not h.always_review:
        ev.fail(f"[harness] ERROR: decided by a person: {', '.join(human)}. Leave them out, or add --replace-human "
                f"only when they agreed")
    if not ids:
        ev.finish(detail="nothing to draft")
        print(f"[harness] {h.name}: nothing to draft")
        return
    batch = h.module.prepare(ids)
    for i, e in notes.items():   # your note is the drafter's instruction; it sees the draft you sent back
        batch["items"][i]["your_note"] = e["note"]
        batch["items"][i]["previous_draft"] = e["value"]
    d.mkdir(parents=True)
    dump(d / "batch.json", batch)
    dump(d / "state.json", {"harness": h.name, "mode": "build", "drafter_model": args.drafter_model,
                            "evaluator_model": args.evaluator_model, "replace_human": bool(args.replace_human or args.redraft),
                            "ids": ids, "attempts": {}})
    ev.finish(outputs=[d / "batch.json"], detail=f"{len(ids)} items")
    print(f"[harness] {h.name} {args.tag}: {len(ids)} items prepared → {rel(d / 'batch.json')}; "
          f"next: `next {h.name} --tag {args.tag}`")


def start_check(h: Harness, args, ev, d: Path) -> None:
    """Check only: the evaluator judges what is stored, with no drafter; what it fails waits in the review sheet.
    Nothing stored changes. Items already waiting for review are left out (their draft is what you will decide)."""
    ids = args.check or h.module.all_ids()
    unknown = sorted(set(ids) - set(h.module.all_ids()))
    if unknown:
        ev.fail(f"[harness] ERROR: not items of {h.name}: {', '.join(unknown)}")
    waiting = set(h.pending())
    ids = [i for i in ids if h.module.current(i)[0] is not None and i not in waiting]
    if not ids:
        ev.finish(detail="nothing to check")
        print(f"[harness] {h.name}: nothing to check")
        return
    batch = h.module.prepare(ids)
    stored = {i: h.module.current(i)[0] for i in ids}
    seen = h.module.views(batch, stored)
    d.mkdir(parents=True)
    dump(d / "batch.json", batch)
    dump(d / "evalin.json", {"context": batch["context"], "checks": h.cfg["checks"],
                             "items": {i: eval_item(h, batch["items"][i], stored[i], seen[i]) for i in ids}})
    dump(d / "state.json", {"harness": h.name, "mode": "check", "evaluator_model": args.evaluator_model,
                            "ids": ids, "attempts": {}})
    ev.finish(outputs=[d / "evalin.json"], detail=f"check only: {len(ids)} items")
    left = f" ({len(waiting)} waiting for your review left out)" if waiting else ""
    print(f"[harness] {h.name} {args.tag}: check only, {len(ids)} stored items{left}; next: "
          f"`next {h.name} --tag {args.tag}`")


# ── the checks of an agent's file ───────────────────────────────────────────

def verdict_problems(h: Harness, evalin: dict, verdicts) -> list[str]:
    """A verdict on every check of every item, pass, fail or n/a, and a reason on every fail."""
    if not isinstance(verdicts, dict):
        return ["the verdicts must be an object of items"]
    problems = [f"{i}: no verdicts" for i in evalin["items"] if i not in verdicts]
    problems += [f"{i}: not an item of this input" for i in verdicts if i not in evalin["items"]]
    for i, v in verdicts.items():
        if i not in evalin["items"]:
            continue
        checks = v.get("checks") if isinstance(v, dict) else None
        if not isinstance(checks, dict) or set(checks) != set(h.checks):
            problems.append(f"{i}: needs a verdict on every check {h.checks}")
            continue
        for c, cv in checks.items():
            if not isinstance(cv, dict) or cv.get("verdict") not in REGISTRY["verdicts"]:
                problems.append(f"{i} check {c}: verdict must be one of {REGISTRY['verdicts']}")
            elif cv["verdict"] == "fail" and not cv.get("reason"):
                problems.append(f"{i} check {c}: a fail needs its reason")
            elif cv.get("severity") is not None and cv["severity"] not in REGISTRY["severities"]:
                problems.append(f"{i} check {c}: severity must be one of {REGISTRY['severities']}")
    return problems


def _fails(verdicts: dict, minor: bool) -> dict:
    out = {}
    for i, v in verdicts.items():
        got = {c: cv.get("reason", "") for c, cv in v["checks"].items()
               if cv["verdict"] == "fail" and (cv.get("severity") == "minor") == minor}
        if got:
            out[i] = got
    return out


def failures(verdicts: dict) -> dict:
    """{item: {check: reason}} for every must-fix fail (a fail with no severity is must-fix): only these fail an item."""
    return _fails(verdicts, minor=False)


def notes(verdicts: dict) -> dict:
    """{item: {check: reason}} for every minor fail: a note, never a fail."""
    return _fails(verdicts, minor=True)


def draft_problems(h: Harness, batch: dict, draft, allowed: list) -> list[str]:
    if not isinstance(draft, dict) or not draft:
        return ["the draft must be an object of items"]
    extra = [i for i in draft if i not in allowed]
    if extra:
        return [f"{i}: not an item to write here (items: {', '.join(allowed)})" for i in extra]
    return h.module.validate(batch, draft)


# ── next ────────────────────────────────────────────────────────────────────

def eval_item(h: Harness, item_input: dict, value, seen) -> dict:
    """One item as the evaluator gets it: its input, the value to judge, how each kind of reader sees it, and what the
    module's script flagged but cannot decide (script_hints, when it has a `hints` hook)."""
    hints = h.module.hints(value) if hasattr(h.module, "hints") else []
    shown = {k: v for k, v in item_input.items() if k not in DRAFTER_ONLY}
    return {"input": shown, "draft": value, "as_seen": seen, **({"script_hints": hints} if hints else {})}


def dump_compact(path: Path, data) -> Path:
    """An agent's input: compact JSON (its tokens are paid for)."""
    Path(path).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return Path(path)


def chunks(ids: list, size: int) -> list[list]:
    return [ids[i:i + size] for i in range(0, len(ids), size)]


def eval_parts(items: dict, size: int, apart: dict | None = None) -> list[list]:
    """An eval run's case ids in parts of at most size, with never two cases of one item in a part: an accepted item
    beside its planted copy would give the mistake away. items: {case id: its item, or its module's eval_group}. apart:
    {case id: the cases its input would give away} (the module's eval_apart): none of those in its part either."""
    apart = apart or {}
    clash = lambda a, b: (items[a] == items[b] or b in apart.get(a, ()) or a in apart.get(b, ()))  # noqa: E731
    most = max((list(items.values()).count(i) for i in items.values()), default=1)
    parts = [[] for _ in range(max(most, -(-len(items) // size)))]
    for case, _ in sorted(items.items(), key=lambda c: -list(items.values()).count(c[1])):   # the hardest to place first
        free = [p for p in parts if len(p) < size and not any(clash(case, x) for x in p)]
        if not free:
            parts.append([])
            free = parts[-1:]
        min(free, key=len).append(case)
    return [sorted(p) for p in parts if p]


def task(h: Harness, role: str, inputs: list, output: Path, model: str, instruction: str = "") -> dict:
    files = [rel(p) for p in inputs]
    return {"role": role, "prompt": h.cfg["prompts"][role], "inputs": files[:1] + rules_files(h.cfg) + files[1:],
            "output": rel(output),
            "model": model,
            "instruction": instruction or TEXTS["task"]}


def stage(h: Harness, d: Path, state: dict, name: str, role: str, model: str, part_inputs: list, check):
    """One agent step, in parts of batch_size items: writes each part's input (<name>_in<k>.json), and when every part's
    output (<name>_<k>.json) is there and passes `check`, merges them into <name>.json and returns the merged data.
    Otherwise prints the agent steps still to do (all parts at once: they can run side by side) and returns None. A
    part with problems goes back to its agent with them, at most max_fix_attempts times."""
    tasks, merged = [], {}
    for k, inp in enumerate(part_inputs, 1):
        fin, fout, pfile = d / f"{name}_in{k}.json", d / f"{name}_{k}.json", d / f"{name}_{k}_problems.json"
        if not fin.is_file():
            dump_compact(fin, inp)
        attempts = state["attempts"].get(fout.name, 0)
        if fout.is_file():
            try:
                out = load(fout)
                json.dumps(out, ensure_ascii=False).encode()   # half a character cannot be stored
            except ValueError as e:
                out, problems = None, [f"not JSON: {e}"]
            else:
                try:
                    problems = check(inp, out)
                except (TypeError, KeyError, ValueError, AttributeError, IndexError) as e:   # not the shape asked for
                    problems = [f"not the format the prompt asks for ({type(e).__name__}: {e})"]
            if not problems:
                pfile.unlink(missing_ok=True)
                merged.update(out)
                continue
            if attempts >= REGISTRY["max_fix_attempts"]:
                emit({"step": "stopped", "reason": f"{fout.name} still has problems after {attempts} attempts",
                      "problems": problems[:20]})
                return None
            state["attempts"][fout.name] = attempts + 1
            dump(d / "state.json", state)
            fout.rename(d / f"{name}_{k}_rejected{attempts + 1}.json")
            dump(pfile, problems)
        if pfile.is_file():
            rejected = d / f"{name}_{k}_rejected{state['attempts'][fout.name]}.json"
            tasks.append(task(h, role, [fin, rejected, pfile], fout, model,
                              TEXTS["fix"].format(rejected=rejected.name, problems=pfile.name)))
        else:
            tasks.append(task(h, role, [fin], fout, model))
    if tasks:
        emit({"step": "agents", "tasks": tasks})
        return None
    dump(d / f"{name}.json", merged)
    return merged


def next_step(h: Harness, tag: str) -> None:
    d = h.run_dir(tag)
    if not (d / "state.json").is_file():
        sys.exit(f"[harness] ERROR: no run {tag} of {h.name}: `start` it first")
    state = load(d / "state.json")
    batch = load(d / "batch.json")
    if state["mode"] == "eval":
        return next_eval(h, d, state)
    if state["mode"] == "check":
        return next_check(h, d, state)
    if state["mode"] == "recheck":
        return next_recheck(h, d, state)
    size = h.cfg["batch_size"]
    check_draft = lambda inp, out: draft_problems(h, batch, out, list(inp["items"]))  # noqa: E731
    check_verdicts = lambda inp, out: verdict_problems(h, inp, out)  # noqa: E731
    for turn in (1, 2):
        if turn == 1:
            ids = list(batch["items"])
            parts = [{"context": batch["context"], "items": {i: batch["items"][i] for i in c}} for c in chunks(ids, size)]
        else:
            f1, g1 = failures(load(d / "eval1.json")), load(d / "gen1.json")
            ids = sorted(f1)
            if not ids:
                break
            parts = [{"context": batch["context"], "revise": True,
                      "items": {i: {**batch["items"][i], "turn1_draft": g1[i], "turn1_failures": f1[i]} for i in c}}
                     for c in chunks(ids, size)]
        draft = stage(h, d, state, f"gen{turn}", "drafter", state["drafter_model"], parts, check_draft)
        if draft is None:
            return
        # beside the whole run's drafts: on turn 2 the items that passed turn 1 count as drafted, not as stored
        seen = h.module.views(batch, {**load(d / "gen1.json"), **draft})
        items = {i: {**eval_item(h, batch["items"][i], draft[i], seen[i]),
                     **({"turn1_draft": load(d / "gen1.json")[i],
                         "turn1_failures": failures(load(d / "eval1.json"))[i]} if turn == 2 else {})}
                 for i in draft}
        parts = [{"context": batch["context"], "checks": h.cfg["checks"], "items": {i: items[i] for i in c}}
                 for c in chunks(list(items), size)]
        if stage(h, d, state, f"eval{turn}", "evaluator", state["evaluator_model"], parts, check_verdicts) is None:
            return
    finish_build(h, d, state, assemble(d))


def assemble(d: Path) -> Path:
    """An item passes iff the last verdict on it fails nothing (no judgement here)."""
    final, last, minor = dict(load(d / "gen1.json")), failures(load(d / "eval1.json")), notes(load(d / "eval1.json"))
    turns = {i: 1 for i in final}
    if (d / "gen2.json").is_file():
        g2, e2 = load(d / "gen2.json"), load(d / "eval2.json")
        for i in g2:
            final[i], turns[i] = g2[i], 2
            last.pop(i, None)
            minor.pop(i, None)
        last.update(failures(e2))
        minor.update(notes(e2))
    record = {i: {"value": v, "status": "needs_human_review" if i in last else "pass", "turns": turns[i],
                  **({"reasons": last[i]} if i in last else {}), **({"notes": minor[i]} if i in minor else {})}
              for i, v in final.items()}
    return dump(d / "record.json", record)


def written_from(batch: dict, item: str) -> dict:
    """What an item was written from (its module's fingerprint, in prepare's `written_from`), noted when the run started:
    what changes before the draft is stored must still show."""
    return {"written_from": batch["written_from"][item]} if "written_from" in batch else {}


def used(d: Path) -> dict:
    """What the models a driver called used in a run (its calls.json), per agent and model, with the name the provider
    reported; nothing for a run whose agents no driver called. cost_usd is null when the cost of a call is not known;
    not_used: paid for, but answered by another model than the run's, so its reply was not used."""
    if not (d / "calls.json").is_file():
        return {}
    sums = {}
    for c in load(d / "calls.json"):
        s = sums.setdefault((c["role"], c["model"], c["reported_model"], c.get("not_used")), {
            **{k: c[k] for k in ("role", "model", "reported_model", "not_used") if k in c}, "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0})
        s["calls"] += 1
        s["tokens_in"] += c["tokens_in"]
        s["tokens_out"] += c["tokens_out"]
        s["cost_usd"] = None if None in (s["cost_usd"], c["cost_usd"]) else round(s["cost_usd"] + c["cost_usd"], 6)
    return {"used": list(sums.values())}


def e_same(h: Harness, item: str, value) -> bool:
    """True when a draft is what is stored now: nothing to decide."""
    return audit.json_sha(value) == audit.json_sha(h.module.current(item)[0])


def finish_build(h: Harness, d: Path, state: dict, record_path: Path) -> None:
    batch, drafted = load(d / "batch.json"), load(record_path)
    ok = [i for i, e in drafted.items() if e["status"] == "pass"]
    stores = [] if h.always_review else ok
    unchanged = [i for i in ok if e_same(h, i, drafted[i]["value"])] if h.always_review else []

    def validate(data):
        problems = [f"{i}: status must be pass or needs_human_review" for i, e in data.items()
                    if e.get("status") not in ("pass", "needs_human_review")]
        problems += h.module.validate(batch, {i: e["value"] for i, e in data.items()})
        if not state["replace_human"] and not h.always_review:   # there, only your own pass replaces anything
            problems += [f"{i}: decided by a person" for i in data if h.module.current(i)[1] == "human"]
        return problems

    def store(data):
        passed = {i: {"value": e["value"], "decided_by": "agent", **written_from(batch, i)}
                  for i, e in data.items() if i in stores}
        path = h.module.store(passed) if passed else h.review_file
        pending = h.pending()
        for i in [*passed, *unchanged]:
            pending.pop(i, None)
        for i, e in data.items():
            if i not in passed and i not in unchanged:
                pending[i] = {"value": e["value"], "status": e["status"], "reasons": e.get("reasons", {}),
                              "notes": e.get("notes", {}), "decided_by": "agent", "decision": None,
                              "note": None, **written_from(batch, i)}
        h.save_pending(pending)
        return path, (f"{len(passed)} stored, {len(data) - len(passed) - len(unchanged)} waiting for your review"
                      + (f", {len(unchanged)} unchanged" if unchanged else ""))

    with contextlib.redirect_stdout(sys.stderr):   # `next` prints only its JSON on stdout
        audit.record_agent_output(log_path=h.log, log_dir=h.log_dir, step=f"harness_{h.name}", args={"tag": d.name},
                                  file=record_path, validate=validate, store=store, model=state["drafter_model"],
                                  session=f"evaluator={state['evaluator_model']}", prompts=h.prompts,
                                  log_name=h.name, extra_inputs=[d / "batch.json"], extra_record=used(d))
        waiting = len(h.pending())
        if waiting:
            export_sheet(h, force=True)
    data = load(record_path)
    n_notes = sum(len(e.get("notes", {})) for e in data.values())
    summary = (f"{len(stores)} of {len(data)} items stored; "
               + (f"{len(ok)} passed the evaluator, {len(unchanged)} of them unchanged; " if h.always_review else "") +
               f"{waiting} waiting for your review" + (f" in {rel(h.sheet)}" if waiting else "")
               + (f"; {n_notes} minor notes in the judgement record" if n_notes else ""))
    shutil.rmtree(d)   # temporary files: the judgement record keeps what was handed in
    emit({"step": "done", "summary": summary, **({"then": h.cfg.get("after_store", [])} if stores else {})})


def next_check(h: Harness, d: Path, state: dict) -> None:
    evalin, batch = load(d / "evalin.json"), load(d / "batch.json")
    parts = [{"context": evalin["context"], "checks": evalin["checks"], "items": {i: evalin["items"][i] for i in c}}
             for c in chunks(list(evalin["items"]), state.get("batch_size") or h.cfg["batch_size"])]
    verdicts = stage(h, d, state, "eval1", "evaluator", state["evaluator_model"], parts,
                     lambda inp, out: verdict_problems(h, inp, out))
    if verdicts is None:
        return
    failed, minor = failures(verdicts), notes(verdicts)
    record = {i: {"value": evalin["items"][i]["draft"], "status": "needs_human_review" if i in failed else "pass",
                  **({"reasons": failed[i]} if i in failed else {}), **({"notes": minor[i]} if i in minor else {})}
              for i in evalin["items"]}
    record_path = dump(d / "record.json", record)

    def validate(data):
        return [f"{i}: changed since the check started" for i, e in data.items()
                if e["value"] != h.module.current(i)[0]]

    def store(data):   # nothing stored changes: what failed waits for you, as stored, beside its reasons
        pending = h.pending()
        for i, e in data.items():
            if e["status"] != "pass":
                pending[i] = {"value": e["value"], "status": e["status"], "reasons": e["reasons"],
                              "notes": e.get("notes", {}), "check": True, "decided_by": h.module.current(i)[1], "decision": None, "note": None,
                              **written_from(batch, i)}
        h.save_pending(pending)
        return h.review_file, f"{sum(e['status'] == 'pass' for e in data.values())} pass, " \
                              f"{sum(e['status'] != 'pass' for e in data.values())} waiting for your review"

    with contextlib.redirect_stdout(sys.stderr):
        audit.record_agent_output(log_path=h.log, log_dir=h.log_dir, step=f"harness_check_{h.name}",
                                  args={"tag": d.name}, file=record_path, validate=validate, store=store,
                                  model=state["evaluator_model"], prompts=h.evaluator_prompts,
                                  log_name=f"{h.name}_check", extra_inputs=[d / "batch.json"], extra_record=used(d))
        if failed:
            export_sheet(h, force=True)
    summary = (f"check only: {len(record) - len(failed)} of {len(record)} stored items pass; {len(failed)} more "
               f"waiting for your review ({len(h.pending())} in all) in {rel(h.sheet)}")
    shutil.rmtree(d)
    emit({"step": "done", "summary": summary})


def start_recheck(h: Harness, args, ev, d: Path) -> None:
    """Re-check: the evaluator judges again the lines waiting for your review that you have not decided yet (after the
    rules or checks changed), each as it waits (a draft, or the stored item for a check-only line). Only their reasons
    change, and `written_from`, since each is judged against what it would be written from today; no decision is made and nothing stored changes. A line already judged under the current checks (it
    carries `notes`, which only the severity checks write) is skipped, unless --current-too."""
    pending = h.pending()
    ids = [i for i, e in pending.items() if e.get("decision") is None and (args.current_too or "notes" not in e)]
    if not ids:
        ev.finish(detail="nothing to re-check")
        print(f"[harness] {h.name}: nothing waiting to re-check")
        return
    batch = h.module.prepare(ids)
    values = {i: pending[i]["value"] for i in ids}
    seen = h.module.views(batch, values)
    d.mkdir(parents=True)
    dump(d / "batch.json", batch)
    dump(d / "evalin.json", {"context": batch["context"], "checks": h.cfg["checks"],
                             "items": {i: eval_item(h, batch["items"][i], values[i], seen[i]) for i in ids}})
    dump(d / "state.json", {"harness": h.name, "mode": "recheck", "evaluator_model": args.evaluator_model,
                            "ids": ids, "attempts": {}})
    ev.finish(outputs=[d / "evalin.json"], detail=f"re-check: {len(ids)} waiting items")
    print(f"[harness] {h.name} {args.tag}: re-check of {len(ids)} items waiting for your review; next: "
          f"`next {h.name} --tag {args.tag}`")


def next_recheck(h: Harness, d: Path, state: dict) -> None:
    evalin, batch = load(d / "evalin.json"), load(d / "batch.json")
    parts = [{"context": evalin["context"], "checks": evalin["checks"], "items": {i: evalin["items"][i] for i in c}}
             for c in chunks(list(evalin["items"]), h.cfg["batch_size"])]
    verdicts = stage(h, d, state, "eval1", "evaluator", state["evaluator_model"], parts,
                     lambda inp, out: verdict_problems(h, inp, out))
    if verdicts is None:
        return
    failed, minor = failures(verdicts), notes(verdicts)
    record = {i: {"value": evalin["items"][i]["draft"], "status": "needs_human_review" if i in failed else "pass",
                  "reasons": failed.get(i, {}), **({"notes": minor[i]} if i in minor else {})} for i in evalin["items"]}
    record_path = dump(d / "record.json", record)

    def validate(data):
        pending = h.pending()
        return [f"{i}: no longer waiting undecided, or changed since the re-check started" for i, e in data.items()
                if i not in pending or pending[i].get("decision") is not None or pending[i]["value"] != e["value"]]

    def store(data):   # only the reasons and written_from change: a check-only line that now passes leaves the sheet (it is fine as
        pending = h.pending()   # stored); a draft that now passes stays, for you to store (pass) or drop (keep_old)
        gone = []
        for i, e in data.items():
            p = pending[i]
            if e["status"] == "pass" and p.get("check"):
                pending.pop(i)
                gone.append(i)
                continue
            p.update(status=e["status"], reasons=e["reasons"], notes=e.get("notes", {}), rechecked=True,
                     **written_from(batch, i))
        h.save_pending(pending)
        return h.review_file, f"{len(gone)} no longer fail and left the review, {len(data) - len(gone)} still waiting"

    with contextlib.redirect_stdout(sys.stderr):
        audit.record_agent_output(log_path=h.log, log_dir=h.log_dir, step=f"harness_recheck_{h.name}",
                                  args={"tag": d.name}, file=record_path, validate=validate, store=store,
                                  model=state["evaluator_model"], prompts=h.evaluator_prompts,
                                  log_name=f"{h.name}_recheck", extra_inputs=[d / "batch.json"], extra_record=used(d))
        export_sheet(h, force=True)
    stays = h.pending()
    left = [i for i in record if i not in stays]
    now_pass = [i for i in record if i in stays and record[i]["status"] == "pass"]
    summary = (f"re-check: {len(record)} lines judged again; {len(left)} no longer fail and left the review"
               f"{' (' + ', '.join(left) + ')' if left else ''}; {len(now_pass)} drafts now pass and wait for you"
               f"{' (' + ', '.join(now_pass) + ')' if now_pass else ''}; {len(record) - len(left) - len(now_pass)} "
               f"still fail, with today's reasons")
    shutil.rmtree(d)
    emit({"step": "done", "summary": summary})


# ── eval runs ───────────────────────────────────────────────────────────────

def next_eval(h: Harness, d: Path, state: dict) -> None:
    if state["cases_sha"] != audit.sha(h.cases_file()) or state.get("prompts", h.evaluator_prompts_now()) != h.evaluator_prompts_now():
        sys.exit(f"[harness] ERROR: the eval set or the evaluator's prompt changed since this eval run started: its result "
                 f"would count for neither. Delete {rel(d)} and start again")
    evalin = load(d / "evalin.json")
    group = getattr(h.module, "eval_group", lambda item: item)   # items that would give each other's mistakes away
    item_of = {c["id"]: group(c["item"]) for c in load(h.cases_file())["cases"] if c["id"] in evalin["items"]}
    given, raw = evalin["items"], {c["id"]: c["item"] for c in load(h.cases_file())["cases"]}
    apart = {a: {b for b in item_of if h.module.eval_apart(given[a]["as_seen"], raw[b], given[b]["draft"])}
             for a in item_of} if hasattr(h.module, "eval_apart") else {}
    parts = [{"context": evalin["context"], "checks": evalin["checks"], "items": {i: evalin["items"][i] for i in c}}
             for c in eval_parts(item_of, state.get("batch_size") or h.cfg["batch_size"], apart)]
    if stage(h, d, state, "eval1", "evaluator", state["evaluator_model"], parts,
             lambda inp, out: verdict_problems(h, inp, out)) is None:
        return
    ids = set(state.get("case_ids") or [])
    cases = [c for c in load(h.cases_file())["cases"] if not ids or c["id"] in ids]
    result = score(h, cases, load(d / "eval1.json"))
    result.update({"evaluator_model": state["evaluator_model"],
                   "size": "quick" if state.get("quick") else "full",
                   "prompts": h.evaluator_prompts_now(), "cases_sha": state["cases_sha"], **used(d)})
    out, exam = save_result(h, result)
    audit.begin(h.log, f"harness_eval_{h.name}", {"tag": d.name}, actor="agent").finish(
        inputs=[h.cases_file()], outputs=[out], detail=result["summary"])
    shutil.rmtree(d)
    emit({"step": "done", "summary": f"{result['summary']}{exam} → {rel(out)}", "gate": result["gate"], "disagreements": result["disagreements"]})


def answered_by(result: dict) -> list[str]:
    """The models that gave an eval run's verdicts, as the provider reported them."""
    return sorted(u["reported_model"] for u in result.get("used", []) if not u.get("not_used"))


def exam_of(result: dict) -> dict:
    """What must be the same in every run of one exam: the prompts, the cases, the gate and the model that answered."""
    return {**{k: result[k] for k in ("prompts", "cases_sha")}, "limits": result["gate"]["limits"],
            "reported": answered_by(result)}


def save_result(h: Harness, result: dict) -> tuple[Path, str]:
    """Keep an eval run's result with its model's, never in another model's place; (the file, what it means for the exam).
    A full run joins the model's exam while that has runs to do and nothing it rests on has changed; otherwise it is the
    first of a new exam, in place of the last one: a finished exam, passed or not, is never topped up."""
    folder, model, needed = h.evals / "results", result["evaluator_model"], REGISTRY["exam_runs"]
    name = h.result_name(model)
    if result["size"] == "quick":
        return audit.latest_record(folder, f"{name}_quick", result), ""
    runs = h.exam(model)["runs"]
    if len(runs) >= needed or any(exam_of(r) != exam_of(result) for r in runs):
        runs = []
    runs = [*runs, result]
    passed = len(runs) == needed and all(r["gate"]["passed"] for r in runs)
    out = audit.latest_record(folder, name, {"harness": h.name, "evaluator_model": model, "passed": passed, "runs": runs})
    (folder / f"{name}_quick.json").unlink(missing_ok=True)   # the quick runs that led to this full one are done with
    verdict = "" if len(runs) < needed else f", exam {'passed' if passed else 'NOT passed'}"
    return out, f"; run {len(runs)} of {needed} of this model's exam{verdict}"


def no_exam(h: Harness, model: str) -> str | None:
    """Why an evaluator model may not be trusted with this harness today; None when its exam on the current prompts passed."""
    exam, needed = h.exam(model), REGISTRY["exam_runs"]
    if not exam["runs"]:
        return f"{model} has no exam on {h.name}"
    if exam["runs"][-1]["prompts"] != h.evaluator_prompts_now():
        return f"the prompts of {h.name} changed since {model}'s exam"
    if len(exam["runs"]) < needed:
        return f"{model} has done {len(exam['runs'])} of the {needed} runs of its exam on {h.name}"
    return None if exam["passed"] else f"{model} did not pass its exam on {h.name}: every run has to pass the gate"


def score(h: Harness, cases: list, verdicts: dict) -> dict:
    """How the evaluator's verdicts agree with the eval set: caught (a case expected to fail that it fails), right
    check (failed on one of the expected checks), false fail (a case expected to pass that it fails). What it caught is
    also given apart for planted mistakes and real ones (drafts a person sent back): `mistakes`."""
    fails = failures(verdicts)
    per_case, by_source = [], {}
    exp_fail = [c for c in cases if c["expected"]["verdict"] == "fail"]
    exp_pass = [c for c in cases if c["expected"]["verdict"] == "pass"]
    caught = [c for c in exp_fail if c["id"] in fails]
    with_checks = [c for c in exp_fail if c["expected"]["checks"]]
    right = [c for c in with_checks if set(fails.get(c["id"], {})) & set(c["expected"]["checks"])]
    false_fail = [c for c in exp_pass if c["id"] in fails]
    for c in cases:
        got = fails.get(c["id"], {})
        ok = (bool(got) == (c["expected"]["verdict"] == "fail")
              and (not got or not c["expected"]["checks"] or bool(set(got) & set(c["expected"]["checks"]))))
        per_case.append({"id": c["id"], "item": c["item"], "source": c["source"], "note": c["note"],
                         "expected": c["expected"], "failed": got, "agrees": ok})
        s = by_source.setdefault(c["source"], {"cases": 0, "agree": 0})
        s["cases"] += 1
        s["agree"] += ok
    rate = lambda a, b: round(len(a) / len(b), 3) if b else None  # noqa: E731
    scores = {"caught": rate(caught, exp_fail), "right_check": rate(right, with_checks),
              "false_fail": rate(false_fail, exp_pass)}
    kinds = {"planted": [c for c in exp_fail if c["source"] == "planted"], "real": [c for c in exp_fail if c["source"] != "planted"]}
    mistakes = {k: {"cases": len(of), "caught": len(got), "rate": rate(got, of)}
                for k, of in kinds.items() for got in [[c for c in caught if c in of]]}
    gate = h.cfg["eval_gate"]
    passed = ((scores["caught"] is None or scores["caught"] >= gate["min_caught"])
              and (scores["right_check"] is None or scores["right_check"] >= gate["min_right_check"])
              and (scores["false_fail"] is None or scores["false_fail"] <= gate["max_false_fail"]))
    apart = ", ".join(f"{k} {m['caught']}/{m['cases']}" for k, m in mistakes.items())
    summary = (f"{len(cases)} cases: caught {len(caught)}/{len(exp_fail)} ({apart}), right check {len(right)}/{len(with_checks)}, "
               f"false fails {len(false_fail)}/{len(exp_pass)}; gate {'passed' if passed else 'NOT passed'}")
    return {"harness": h.name, "scores": scores, "mistakes": mistakes, "gate": {"limits": gate, "passed": passed}, "by_source": by_source,
            "summary": summary, "disagreements": [p for p in per_case if not p["agrees"]], "cases": per_case}


def eval_pool(h: Harness, cases: list, quick: bool) -> list:
    """A harness may keep items for tuning (`tuning_items` in its file): a quick run then uses only their cases and a
    full run, the exam, only the others, so a prompt is never examined on what it was tuned on."""
    tuning = set(h.cfg.get("tuning_items", []))
    return [c for c in cases if (c["item"] in tuning) == quick] if tuning else cases


def quick_cases(h: Harness, cases: list) -> list:
    """The quick subset (the harness's eval_quick): per planted kind its first planted_per_kind cases, and the first
    accepted and human cases, by id (an id says nothing of what a case is). For tuning a prompt; the full eval set
    decides whether a change is accepted."""
    q, picked, per_kind = h.cfg["eval_quick"], [], {}
    for c in cases:
        if c["source"] == "planted":
            k = c.get("kind", c["note"].split(":")[0])
            if per_kind.get(k, 0) < q["planted_per_kind"]:
                per_kind[k] = per_kind.get(k, 0) + 1
                picked.append(c)
    for source in ("accepted", "human"):
        picked += [c for c in cases if c["source"] == source][:q[source]]
    return sorted(picked, key=lambda c: c["id"])


def pick_covering(kinds: dict, n: int) -> list[str]:
    """n items ({item: the kinds it is, the module's covers}) that between them are every kind: first the item adding
    most kinds not yet held, then items spread evenly over the rest. For a module's eval_cases."""
    ids, picked, held = list(kinds), [], set()
    n = min(n, len(ids))
    while len(picked) < n:
        best = max((i for i in ids if i not in picked), key=lambda i: len(set(kinds[i]) - held), default=None)
        if best is None or not set(kinds[best]) - held:
            break
        picked.append(best)
        held |= set(kinds[best])
    rest = [i for i in ids if i not in picked]
    need = n - len(picked)
    picked += list(dict.fromkeys(rest[k * len(rest) // need] for k in range(need))) if need > 0 and rest else []
    return picked


def made_cases(cfg: dict, gold: dict, covers, plant, refused) -> list[dict]:
    """For a module whose planted mistakes are written per item in its file: accepted items that between them are every
    kind (`accepted_always` first: items that look odd and are right), then copies of accepted items with one mistake
    each. gold: {item: value} a person decided; plant(value, mistake) gives the copy, or None when the item has changed
    and the mistake no longer fits; a copy the script refuses (refused(item, value)) is skipped."""
    kinds = {i: covers(i, v) for i, v in gold.items()}
    always = [i for i in cfg["accepted_always"] if i in gold]
    held = {k for i in always for k in kinds[i]}
    rest = {i: [k for k in ks if k not in held] for i, ks in kinds.items() if i not in always}
    cases = [{"item": i, "value": gold[i], "expected": {"verdict": "pass", "checks": []}, "source": "accepted",
              "note": "as accepted", "covers": kinds[i]}
             for i in always + pick_covering(rest, max(0, cfg["eval_accepted"] - len(always)))]
    for kind, p in cfg["planted"].items():
        for made in p["cases"]:
            value = plant(gold[made["item"]], made) if made["item"] in gold else None
            if value and not refused(made["item"], value):
                cases.append({"item": made["item"], "value": value,
                              "expected": {"verdict": "fail", "checks": made.get("checks", p["checks"])},
                              "source": "planted", "kind": kind, "note": f"{kind}: {made['note']}"})
    return cases


def untested_checks(cfg: dict, cases: list) -> list[str]:
    """The harness's checks no planted case tests. A data check fails on one the harness's file does not name in
    `untested_checks`, with why (tests/check_data.py)."""
    tested = {c for case in cases if case["source"] == "planted" for c in case["expected"]["checks"]}
    return [c for c in cfg["checks"] if c not in tested]


def coverage(h: Harness, cases: list) -> list[str]:
    """What the eval set covers: the checks its planted cases test, and the kinds of item its accepted and human cases
    are (each case's `covers`, from the module). Lines naming a check no planted case tests."""
    untested = untested_checks(h.cfg, cases)
    lines = [f"checks with no planted case: {', '.join(untested)}"] if untested else []
    kinds = sorted({k for case in cases if case["source"] != "planted" for k in case.get("covers", [])})
    if kinds:
        lines.append(f"kinds of item that should pass: {', '.join(kinds)}")
    return lines


def eval_build(h: Harness) -> None:
    """The eval set: the module's cases (accepted and planted, made again each time) and your decisions (kept). Each
    case gets an id from its content, and the cases are sorted by id, so nothing in the order tells which are planted."""
    ev = audit.begin(h.log, f"harness_eval_build_{h.name}", {})
    kept = [c for c in (load(h.cases_file())["cases"] if h.cases_file().is_file() else []) if c["source"] == "human"]
    # a pass on an item that has changed since was overtaken by a later decision (the latest wins): it is dropped
    stale = [c for c in kept if c["expected"]["verdict"] == "pass"
             and audit.json_sha(c["value"]) != audit.json_sha(h.module.current(c["item"])[0])]
    kept = [c for c in kept if c not in stale]
    # a draft you sent back is judged against what it was written from (the module's `basis`): when that has changed
    # since, or was never noted, the case can no longer be judged and is dropped
    old_basis = []
    if hasattr(h.module, "basis"):
        old_basis = [c for c in kept if c["expected"]["verdict"] == "fail"
                     and c.get("basis") != h.module.basis(c["item"], c["value"])]
        kept = [c for c in kept if c not in old_basis]
    if hasattr(h.module, "covers"):
        for c in kept:
            c["covers"] = h.module.covers(c["item"], c["value"])
    yours = {(c["item"], audit.json_sha(c["value"])) for c in kept}
    made = [c for c in h.module.eval_cases() if (c["item"], audit.json_sha(c["value"])) not in yours or
            c["source"] == "planted"]   # your decision on an item as it is wins over the script's guess
    for c in made + kept:
        c["id"] = "c" + audit.json_sha({k: c[k] for k in ("item", "value", "expected")})[:10]
    cases = sorted({c["id"]: c for c in made + kept}.values(), key=lambda c: c["id"])
    h.evals.mkdir(parents=True, exist_ok=True)
    dump(h.cases_file(), {"description": TEXTS["eval_set"].format(harness=h.name),
                          "harness": h.name, "cases": cases})
    counts = {s: sum(c["source"] == s for c in cases) for s in ("accepted", "planted", "human")}
    ev.finish(outputs=[h.cases_file()], detail=str(counts) + (f"; dropped, changed since passed: "
                                                             f"{', '.join(c['item'] for c in stale)}" if stale else ""))
    print(f"[harness] eval set {h.name}: {len(cases)} cases ({', '.join(f'{k} {v}' for k, v in counts.items())}; "
          f"quick {len(quick_cases(h, eval_pool(h, cases, True)))}, full {len(eval_pool(h, cases, False))}) → "
          f"{rel(h.cases_file())}")
    if stale:
        print(f"[harness]   dropped your passes on items changed since (a later decision wins): "
              f"{', '.join(c['item'] for c in stale)}")
    if old_basis:
        print(f"[harness]   dropped drafts you sent back, written from questions that have changed since: "
              f"{', '.join(c['item'] for c in old_basis)}")
    for line in coverage(h, eval_pool(h, cases, False)):
        print(f"[harness]   {line}")


# ── the review sheet ────────────────────────────────────────────────────────

def sheet_decisions(path: Path) -> dict:
    """{item: (decision, note)} of the lines of a review sheet that have a decision."""
    ws = openpyxl.load_workbook(path)[h_sheet_name()]
    cols = {c.value: i for i, c in enumerate(ws[1])}
    out = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        item = row[cols["Item"]]
        decision = (row[cols["Your decision"]] or "").strip() if isinstance(row[cols["Your decision"]], str) else ""
        note = row[cols["Your note"]]
        if item and (decision or note):
            out[str(item)] = (decision, (str(note).strip() if note else ""))
    return out


def h_sheet_name() -> str:
    return TEXTS["sheet"]


def export_sheet(h: Harness, force: bool = False) -> Path:
    if h.sheet.is_file() and not force and sheet_decisions(h.sheet):
        sys.exit(f"[harness] ERROR: {rel(h.sheet)} has decisions not imported yet: `review import {h.name}` first "
                 f"(or --force to lose them)")
    pending = h.pending()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = h_sheet_name()
    cols = REGISTRY["review_columns"]
    ws.append(cols)
    head = PatternFill("solid", fgColor="1A56DB")
    for c in ws[1]:
        c.fill, c.font = head, Font(bold=True, color="FFFFFF")
    for item, e in pending.items():
        if e.get("decision") == "redraft":
            continue   # waiting for the drafter, not for you
        passes = TEXTS["rechecked_pass" if e.get("rechecked") else "always_review_pass"]
        flags = h.module.flags(item, e["value"]) if hasattr(h.module, "flags") else []
        reasons = "\n".join(([passes] if e["status"] == "pass" else []) + flags
                            + [TEXTS["reason"].format(check=c, name=h.cfg["checks"].get(c, ""), reason=r)
                             for c, r in e["reasons"].items()]
                            + [TEXTS["note"].format(check=c, name=h.cfg["checks"].get(c, ""), reason=r)
                               for c, r in e.get("notes", {}).items()])
        draft = TEXTS["checked"] if e.get("check") else h.module.show(e["value"])
        ws.append([item, draft, h.module.show(h.module.current(item)[0]), e["status"], reasons,
                   e["decided_by"], None, None])
    dv = DataValidation(type="list", formula1='"' + ",".join(REGISTRY["decisions"]) + '"', allow_blank=True,
                        showErrorMessage=True)
    ws.add_data_validation(dv)
    dv.add(f"G2:G{max(2, ws.max_row)}")
    for letter, width in zip("ABCDEFGH", (14, 70, 50, 18, 50, 12, 14, 40)):
        ws.column_dimensions[letter].width = width
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
    readme = wb.create_sheet(TEXTS["readme_sheet"], 0)
    readme.append([TEXTS["readme_title"].format(harness=h.name)])
    readme.append([h.cfg["description"]])
    readme.append([TEXTS["readme"]])
    for d, what in REGISTRY["decisions"].items():
        readme.append([d, what])
    readme.column_dimensions["A"].width = 16
    readme.column_dimensions["B"].width = 110
    h.sheet.parent.mkdir(parents=True, exist_ok=True)
    wb.save(h.sheet)
    print(f"[harness] review sheet: {sum(1 for e in pending.values() if e.get('decision') != 'redraft')} items → "
          f"{rel(h.sheet)}")
    return h.sheet


def import_sheet(h: Harness) -> None:
    if not h.sheet.is_file():
        sys.exit(f"[harness] ERROR: no review sheet at {rel(h.sheet)}")
    decisions = sheet_decisions(h.sheet)
    pending = h.pending()
    work = h.work / "review_import.json"
    work.parent.mkdir(parents=True, exist_ok=True)
    dump(work, {i: {"decision": d, "note": n} for i, (d, n) in decisions.items()})

    def validate(data):
        problems = []
        for i, e in data.items():
            if i not in pending:
                problems.append(f"{i}: not waiting for review")
            if e["decision"] not in REGISTRY["decisions"]:
                problems.append(f"{i}: decision must be one of {list(REGISTRY['decisions'])}")
            if i in pending and pending[i].get("check") and e["decision"] == "keep_old":
                problems.append(f"{i}: checked as stored, there is no draft to drop: pass (it is fine as it is) "
                                f"or redraft")
            if e["decision"] == "redraft" and not e["note"]:
                problems.append(f"{i}: a redraft needs your note (your instruction to the drafter)")
        return problems

    def store(data):
        passed = {i: {"value": pending[i]["value"], "decided_by": "human",
                      **({"written_from": pending[i]["written_from"]} if "written_from" in pending[i] else {})}
                  for i, e in data.items() if e["decision"] == "pass"}
        path = h.module.store(passed) if passed else h.review_file
        new_cases = []
        for i, e in data.items():
            p = pending[i]
            new_cases.append({"item": i, "value": p["value"], "source": "human",
                              **({"covers": h.module.covers(i, p["value"])} if hasattr(h.module, "covers") else {}),
                              **({"basis": p.get("written_from") or h.module.basis(i, p["value"])}
                                 if hasattr(h.module, "basis") else {}),
                              "expected": {"verdict": "pass" if e["decision"] == "pass" else "fail", "checks": []},
                              "note": f"{e['decision']}: {e['note']}" if e["note"] else e["decision"]})
            if e["decision"] == "redraft":
                p.update(decision="redraft", note=e["note"])
            else:
                pending.pop(i)
        h.save_pending(pending)
        add_human_cases(h, new_cases)
        counts = {d: sum(e["decision"] == d for e in data.values()) for d in REGISTRY["decisions"]}
        return path, ", ".join(f"{k} {v}" for k, v in counts.items())

    audit.record_agent_output(log_path=h.log, log_dir=h.log_dir, step=f"harness_review_{h.name}", args={},
                              file=work, validate=validate, store=store, model="human", decided_by="human",
                              log_name=f"{h.name}_review")
    work.unlink()
    export_sheet(h, force=True)
    if any(d == "pass" for d, _ in decisions.values()) and h.cfg.get("after_store"):
        print("[harness] " + TEXTS["after_store"].format(commands="; ".join(h.cfg["after_store"])))


def add_human_cases(h: Harness, new_cases: list) -> None:
    """Your decisions join the eval set: what you passed the evaluator should pass, what you sent back it should fail."""
    doc = load(h.cases_file()) if h.cases_file().is_file() else {"harness": h.name, "cases": []}
    for c in new_cases:
        c["id"] = "c" + audit.json_sha({k: c[k] for k in ("item", "value", "expected")})[:10]
    doc["cases"] = sorted({c["id"]: c for c in doc["cases"] + new_cases}.values(), key=lambda c: c["id"])
    h.evals.mkdir(parents=True, exist_ok=True)
    dump(h.cases_file(), doc)


# ── main ────────────────────────────────────────────────────────────────────

def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("start")
    p.add_argument("harness")
    p.add_argument("--tag", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ids", nargs="+")
    g.add_argument("--missing", action="store_true")
    g.add_argument("--all", action="store_true")
    g.add_argument("--redraft", action="store_true", help="the items you sent back with a note in the review sheet")
    g.add_argument("--eval", action="store_true", help="an eval run: the evaluator judges the eval set")
    p.add_argument("--quick", action="store_true", help="with --eval: only the quick subset, for tuning a prompt")
    p.add_argument("--batch-size", type=int, help="with --eval: items per evaluator (default: the harness's batch_size)")
    p.add_argument("--current-too", action="store_true",
                   help="with --recheck: also re-judge lines already judged under the current checks")
    g.add_argument("--recheck", action="store_true",
                   help="judge again the lines waiting for your review that you have not decided (reasons only)")
    g.add_argument("--check", nargs="*", metavar="ID",
                   help="check only: the evaluator judges what is stored (these ids, else all), no drafter")
    p.add_argument("--drafter-model")
    p.add_argument("--evaluator-model", required=True)
    p.add_argument("--replace-human", action="store_true", help="only when the person agreed to replace their decisions")
    p = sub.add_parser("next")
    p.add_argument("harness")
    p.add_argument("--tag", required=True)
    p = sub.add_parser("review")
    p.add_argument("action", choices=["export", "import"])
    p.add_argument("harness")
    p.add_argument("--force", action="store_true")
    sub.add_parser("eval-build").add_argument("harness")
    sub.add_parser("list")
    return ap


def main(argv: list | None = None):
    args = parser().parse_args(argv)
    if args.command == "list":
        for name, cfg in REGISTRY["harnesses"].items():
            print(f"{name}: {cfg['item']}")
        return
    h = Harness(args.harness)
    if args.command == "start":
        if (args.quick or args.batch_size) and not args.eval:
            sys.exit("[harness] ERROR: --quick and --batch-size go with --eval")
        if not args.eval and args.check is None and not args.recheck and not args.drafter_model:
            sys.exit("[harness] ERROR: --drafter-model is needed (the model id of the drafter)")
        start(h, args)
    elif args.command == "next":
        next_step(h, args.tag)
    elif args.command == "review":
        if args.action == "export":
            ev = audit.begin(h.log, f"harness_review_export_{h.name}", {})
            ev.finish(outputs=[export_sheet(h, args.force)])
        else:
            import_sheet(h)
    elif args.command == "eval-build":
        eval_build(h)


if __name__ == "__main__":
    main()
