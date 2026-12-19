"""
One command over a whole client run: shows where a run is, runs the next steps, and stops where a person acts.

Why:       a client run is a dozen scripts in a fixed order. run.py knows the order and what each step leaves in the
           run folder, so you need not: it runs every step that needs nothing from you, and at a step that does
           (answering the intake, filling the questionnaire, reviewing the drafts) it stops and says what to do.
Called by: you, from the shell (the Claude commands run the same scripts one by one)
Input:     the run folder's files (config.py RUN_FILES), the step list and wording (data/common/run_steps.json), the
           intake menus (data/common/intake_options.json), your answers
Output:    nothing of its own: each step's script writes its files and its audit line, and prints its summary line

Usage: .venv/bin/python ./scripts/run.py new [--runs-dir DIR | intake.py write options]
       .venv/bin/python ./scripts/run.py status <run_dir>
       .venv/bin/python ./scripts/run.py next <run_dir> [--soa FILE | --no-soa] [--answered]
       .venv/bin/python ./scripts/run.py accept <run_dir>

  new     asks the intake one numbered question at a time (or takes intake.py write's options as they are), then
          makes the questionnaire and goes on as next does
  status  lists every step: done, next, waiting for you, skipped, or out of date (a file it read is newer than what it
          wrote; redo it with next)
  next    runs the steps from the first one not done until one needs a person. It asks for the SoA (--soa FILE or
          --no-soa answer it without asking). At "Teams fill the questionnaire" it needs
          --answered (the run's own workbook is filled; if teams filled separate copies, combine them into it first).
  accept  after you reviewed the drafts: accepts them (score.py --accept), then writes the reports

A step's script that refuses stops run.py with the script's own message (exit 1). run.py never reads the client's
answers, and decides nothing a step's script does not.
"""

import argparse
import json
import subprocess
from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import INTAKE_CHECKS, INTAKE_QUESTIONS, RUN_STEPS, RUNS, run_file  # noqa: E402
import audit  # noqa: E402
import intake  # noqa: E402

SCRIPTS = Path(__file__).parent
STEPS = json.loads(RUN_STEPS.read_text(encoding="utf-8"))
TEXTS = STEPS["texts"]
STEP = {s["id"]: s for s in STEPS["steps"]}
ORDER = {s["id"]: n for n, s in enumerate(STEPS["steps"], 1)}


# ── Where a run is ──────────────────────────────────────────────────────────

def files(run_dir: Path, kinds: list) -> list:
    return [run_file(run_dir, k) for k in kinds]


def recorded_inputs(run_dir: Path) -> dict:
    """{output path: {input path: its hash then}} from the run's audit.jsonl: for each file a step wrote, the hashes of
    the files it read, as of the last time it was written (paths relative to the run folder)."""
    log = audit.log_in(run_dir)
    found = {}
    if not log.is_file():
        return found
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("status") != "ok":
            continue
        ins = {Path(i["path"]): i.get("sha") for i in entry.get("inputs", []) if i.get("path")}
        for o in entry.get("outputs", []):
            if o.get("path"):
                found[Path(o["path"])] = ins
    return found


def is_stale(run_dir: Path, ins: list, outs: list, recorded: dict) -> bool:
    """An input changed after the outputs were made. By hash, where the run's audit.jsonl recorded the input when the
    output was written (copying a run folder does not change a hash); else by modification time."""
    oldest_out = min(p.stat().st_mtime for p in outs)
    for p in (p for p in ins if p.exists()):
        key = p.relative_to(run_dir)
        then = [recorded[o][key] for o in (o.relative_to(run_dir) for o in outs) if key in recorded.get(o, {})]
        if then:
            if any(sha != audit.sha(p) for sha in then):
                return True
        elif p.stat().st_mtime > oldest_out:
            return True
    return False


def states(run_dir: Path) -> list:
    """[(step, state)] in order. done: its outputs exist (stale: an input changed after they were made, is_stale); a
    step with no outputs of its own (a person's) is done once the next step is; an optional step left out is
    skipped."""
    out = []
    recorded = recorded_inputs(run_dir)
    for step in STEPS["steps"]:
        outs = files(run_dir, step["outputs"])
        if outs and all(p.exists() for p in outs):
            stale = is_stale(run_dir, files(run_dir, step.get("inputs", [])), outs, recorded)
            out.append([step, "stale" if stale else "done"])
        else:
            out.append([step, "todo"])
    for i in range(len(out) - 2, -1, -1):        # a step is behind one that is done: skipped or done
        later_done = any(s in ("done", "stale") for _, s in out[i + 1:])
        if out[i][1] == "todo" and later_done:
            out[i][1] = "skipped" if out[i][0].get("optional") else ("done" if not out[i][0]["outputs"] else "todo")
    return [tuple(x) for x in out]


def first_open(run_dir: Path):
    """The first step not done (stale counts as not done), with its number, or None."""
    for n, (step, state) in enumerate(states(run_dir), 1):
        if state in ("todo", "stale"):
            return n, step
    return None


def todo_text(step: dict, run_dir: Path) -> str:
    names = {k: run_file(run_dir, k).name for k in
             ("questionnaire", "follow_up", "csf_profile_draft", "ai_rmf_profile_draft", "score_note")}
    return step.get("todo", "").format(run=run_dir, **names)


def show_status(run_dir: Path) -> None:
    nxt = first_open(run_dir)
    for n, (step, state) in enumerate(states(run_dir), 1):
        word = TEXTS["state"][state]
        if nxt and n == nxt[0] and state == "todo":
            word = TEXTS["state"]["waiting"] if step.get("person") else TEXTS["state"]["next"]
        print(TEXTS["status_line"].format(n=n, label=step["label"], state=word))


# ── Running the steps' scripts ──────────────────────────────────────────────

class StepFailed(SystemExit):
    """A step's script refused or failed: run.py stops with exit 1 (main logs it as an error)."""

    def __init__(self, name: str):
        super().__init__(1)
        self.name = name


def script(name: str, *args) -> None:
    """Runs one step's script; its summary line goes straight to you. A refusal stops run.py (exit 1)."""
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)])
    if r.returncode != 0:
        raise StepFailed(name)


def ask(q: dict) -> str:
    """One numbered menu, asked until the answer is on it; returns the numbers as typed."""
    print()
    intake.print_menu({**q, "ask_if": {}})
    while True:
        text = input(TEXTS["answer_prompt"])
        _, problems = intake.pick(q, text)
        if not problems:
            return text.strip()
        print(TEXTS["again"].format(problems="; ".join(problems)))


def ask_intake() -> list:
    """intake.py write's options, from the menus asked one at a time (a question is asked only when it applies)."""
    org = ""
    while not org.strip():
        org = input(TEXTS["org_prompt"])
    args, values = ["--org", org.strip()], {}
    for q in INTAKE_QUESTIONS:
        if not intake.applies(q, values):
            continue
        typed = ask(q)
        chosen, _ = intake.pick(q, typed)
        values[q["key"]] = chosen if q["multi"] else (chosen[0] if chosen else None)
        if typed:
            args += [f"--{q['key'].replace('_', '-')}", typed]
    for c in INTAKE_CHECKS:            # an unlikely answer: confirm it, or answer that question again
        while intake.check_applies(c, values):
            print()
            intake.print_check(c)
            if input(TEXTS["answer_prompt"]).strip() == "1":
                args += [f"--{c['key'].replace('_', '-')}", "1"]
                break
            q = next(q for q in INTAKE_QUESTIONS if q["key"] in c["unless"])
            typed = ask(q)
            values[q["key"]] = intake.pick(q, typed)[0]
            i = args.index(f"--{q['key'].replace('_', '-')}")
            args[i + 1] = typed
    return args


def run_questionnaire(run_dir: Path) -> None:
    q = run_file(run_dir, "questionnaire")
    script("check_bank_age.py", "--run", run_dir)
    script("priority_intake.py", run_dir)
    script("compute_scope.py", run_dir)
    for fw, rows in (("csf", "csf_rows"), ("ai", "ai_rows"), ("external", "external_rows")):
        script("pick_questions.py", run_dir, "--framework", fw)
        script("write_questionnaire.py", run_file(run_dir, rows), q, *(["--framework", fw] if fw != "csf" else []))


def run_soa(run_dir: Path, opts) -> None:
    path = opts.soa
    if path is None and not opts.no_soa:
        path = input(TEXTS["soa_prompt"]).strip() or None
    if path:
        script("read_soa.py", run_dir, path)
    else:
        print(TEXTS["soa_none"])


def run_check(run_dir: Path, opts) -> None:
    script("check_answers.py", run_dir)


def advance(run_dir: Path, opts) -> None:
    """Runs the steps from the first one not done until a person is needed, or the run is done."""
    while True:
        nxt = first_open(run_dir)
        if nxt is None:
            print(TEXTS["all_done"].format(hub=run_file(run_dir, "hub")))
            return
        n, step = nxt
        sid = step["id"]
        if sid in ("fill", "check"):
            if opts.answered:
                run_check(run_dir, opts)
                opts.answered = False
                if run_file(run_dir, "filled_questionnaire").exists():
                    continue
            if run_file(run_dir, "follow_up").exists():      # checked once, not ready: the follow-up round
                n, step = ORDER["check"], STEP["check"]
            return stop(n, step, run_dir)
        if step.get("person"):
            return stop(n, step, run_dir)
        if sid == "questionnaire":
            run_questionnaire(run_dir)
        elif sid == "soa":
            run_soa(run_dir, opts)
            if not run_file(run_dir, "soa_read_note").exists():
                script("prefill.py", run_dir)        # no SoA: the prefill notes there is nothing to fill
        elif sid == "prefill":
            script("prefill.py", run_dir)
        elif sid == "score":
            script("score.py", run_dir)
        elif sid == "report":
            script("report.py", run_dir)


def stop(n: int, step: dict, run_dir: Path) -> None:
    print(TEXTS["stopped"].format(n=n, label=step["label"], todo=todo_text(step, run_dir)))


# ── Commands ────────────────────────────────────────────────────────────────

def split_options(args: list) -> list:
    """"--org=X" as "--org", "X", so both spellings argparse takes are read the same way."""
    return [part for a in args for part in (a.split("=", 1) if a.startswith("--") and "=" in a else [a])]


def new_run_dir(args: list) -> Path:
    """The run folder intake.py write made from these options (its --org, --date and --runs-dir, as "--org X" or
    "--org=X")."""
    opt = {}
    args = split_options(args)
    i = 0
    while i < len(args):
        if args[i] in ("--org", "--date", "--runs-dir") and i + 1 < len(args):
            opt[args[i]] = args[i + 1]
            i += 2
        else:
            i += 1
    day = opt.get("--date", date.today().isoformat())
    return Path(opt.get("--runs-dir", str(RUNS))) / intake.run_folder_name(opt["--org"], day)


def main(argv=None):
    ap = argparse.ArgumentParser(description="One command over a client run: status, the next steps, accept.")
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("new", help="ask the intake (or pass intake.py write's options), then go on")
    st = sub.add_parser("status", help="where the run is")
    nx = sub.add_parser("next", help="run the steps until a person is needed")
    ac = sub.add_parser("accept", help="accept the reviewed drafts, then write the reports")
    for p in (st, nx, ac):
        p.add_argument("run_dir", type=Path)
    nx.add_argument("--soa", help="the client's ISO 27001 SoA file")
    nx.add_argument("--no-soa", action="store_true", help="no SoA: do not ask")
    nx.add_argument("--answered", action="store_true", help="the run's own questionnaire is filled (copies combined "
                                                           "into it by hand)")
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["new"]:                    # intake.py write's options pass through as they are
        a = argparse.Namespace(mode="new", intake_args=argv[1:])
    else:
        a = ap.parse_args(argv)

    if a.mode == "new":
        args = split_options(a.intake_args)
        if not args or args[0] == "--runs-dir" and len(args) == 2:      # asked, one question at a time
            args = ask_intake() + args
        script("intake.py", "write", *args)
        run_dir = new_run_dir(args)
        ev = audit.begin(audit.log_in(run_dir), "run", {"mode": "new"})
        a.soa, a.no_soa, a.answered = None, False, False
        try:
            advance(run_dir, a)
        except StepFailed as e:
            ev.fail(f"[run] stopped: {e.name} failed (its own message is above)")
        ev.finish(detail=f"new run, now at: {(first_open(run_dir) or [0, {'label': 'done'}])[1]['label']}")
        return

    run_dir = a.run_dir
    if not run_dir.is_dir():                   # no folder to keep a log in
        sys.exit(f"[run] ERROR: {TEXTS['no_run'].format(run=run_dir)}")
    ev = audit.begin(audit.log_in(run_dir), "run", {"mode": a.mode})
    if not run_file(run_dir, "csf_intake").exists():
        ev.fail(f"[run] ERROR: {TEXTS['no_run'].format(run=run_dir)}")
    try:
        if a.mode == "status":
            show_status(run_dir)
        elif a.mode == "next":
            advance(run_dir, a)
        else:
            nxt = first_open(run_dir)
            if not nxt or nxt[1]["id"] != "accept":
                ev.fail(f"[run] ERROR: {TEXTS['not_ready_to_accept'].format(label=nxt[1]['label'] if nxt else 'none', run=run_dir)}")
            script("score.py", run_dir, "--accept")
            script("report.py", run_dir)
    except StepFailed as e:
        ev.fail(f"[run] stopped: {e.name} failed (its own message is above)")
    nxt = first_open(run_dir)
    ev.finish(detail=f"{a.mode}; now at: {nxt[1]['label'] if nxt else 'done'}")


if __name__ == "__main__":
    main()
