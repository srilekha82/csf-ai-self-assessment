"""
One command over a whole client run: shows where a run is, runs the next steps, and stops where a person acts.

Why:       a client run is a dozen scripts in a fixed order. run.py knows the order and what each step leaves in the
           run folder, so you need not: it runs every step that needs nothing from you, and at a step that does
           (answering the intake, filling the questionnaire, reviewing the drafts) it stops and says what to do.
Called by: you, from the shell (the Claude commands run the same scripts one by one)
Input:     the run folder's files (config.py RUN_FILES), the step list and wording (data/common/run_steps.json), the
           intake menus (data/common/intake_options.json), the version and where newer ones are (data/metadata.json
           "release"), your answers
Output:    nothing of its own: each step's script writes its files and its audit line, and prints its summary line

Usage: .venv/bin/python ./scripts/run.py new [--soa FILE | --no-soa] [--runs-dir DIR | intake.py write options]
       .venv/bin/python ./scripts/run.py status <run_dir>
       .venv/bin/python ./scripts/run.py next <run_dir> [--soa FILE | --no-soa] [--answered]
       .venv/bin/python ./scripts/run.py accept <run_dir>
       .venv/bin/python ./scripts/run.py read-soa <run_dir> <soa file>
       .venv/bin/python ./scripts/run.py check <run_dir> [--xlsx PATH]
       .venv/bin/python ./scripts/run.py check-update

  new     asks the intake one numbered question at a time (or takes intake.py write's options as they are), then
          makes the questionnaire and goes on as next does. When the questions are past their age limit and the setting
          is warn (check_bank_age.py), it asks whether to check for a newer version or carry on
  status  lists every step: done, next, waiting for you, skipped, or out of date (a file it read is newer than what it
          wrote; redo it with next)
  next    runs the steps from the first one not done until one needs a person. It asks for the SoA (--soa FILE or
          --no-soa answer it without asking). At "Teams fill the questionnaire" it needs
          --answered (the run's own workbook is filled; if teams filled separate copies, combine them into it first).
  accept  after you reviewed the drafts: accepts them (score.py --accept), then writes the reports
  read-soa, check  one step of next on its own, for /prefill and /score: reading the SoA, and checking the filled
          answers. With a local model set (data/common/local_model.json) each has the model read the text between two
          script steps; without one, or when it cannot run, the scripts read what they can
  check-update  asks GitHub for the latest version number, and says whether it is newer. It sends nothing about you or
          a run; no other command uses the network

Without a terminal: new takes the answers as options (refused without them), and a run stops at the SoA step unless
--soa FILE or --no-soa answers it; the age warning is printed and the run carries on.

A step's script that refuses stops run.py with the script's own message (exit 1). run.py never reads the client's
answers, and decides nothing a step's script does not.
"""

import argparse
import http.client
import json
import re
import subprocess
from datetime import date
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import (DATA_AUDIT, INTAKE_CHECKS, INTAKE_QUESTIONS, METADATA, RUN_STEPS, RUNS, read_json,  # noqa: E402
                    run_file)
import audit  # noqa: E402
import intake  # noqa: E402
from reading import model_name  # noqa: E402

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


# ── A newer version ─────────────────────────────────────────────────────────

def version_number(text: str) -> tuple | None:
    """"v0.2" or "0.2.0" as (0, 2), to compare; None when it is not a version number."""
    if not re.fullmatch(r"v?\d+(\.\d+)*", text):
        return None
    parts = [int(x) for x in text.lstrip("v").split(".")]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def latest_version(url: str) -> str | None:
    """The latest release's number on GitHub; None when it cannot be looked up (offline, no release)."""
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            tag = json.load(r)["tag_name"]
        return tag.lstrip("v") if version_number(tag) is not None else None
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return None


def check_update() -> bool:
    """Says whether a newer version is out; True when one is."""
    release = json.loads(METADATA.read_text(encoding="utf-8"))["release"]
    latest = latest_version(release["latest_url"])
    newer = latest is not None and version_number(latest) > version_number(release["version"])
    key = "update_unknown" if latest is None else "update_newer" if newer else "update_none"
    print(TEXTS[key].format(latest=latest, version=release["version"], url=release["releases_url"]))
    return newer


def carry_on(run_dir: Path) -> bool:
    """After check_bank_age.py warned that the questions are too old: asks whether to check for a newer version (1) or
    carry on (2). False when a newer version is out: the run stops here. With nobody to answer it carries on."""
    if not (read_json(run_file(run_dir, "tool_version")) or {}).get("too_old"):
        return True
    while True:
        try:
            choice = input(TEXTS["answer_prompt"]).strip()
        except EOFError:
            print()
            return True
        if choice == "2":
            return True
        if choice == "1":
            if check_update():
                return False
        else:
            print(TEXTS["again"].format(problems=choice or "-"))


def run_questionnaire(run_dir: Path) -> bool:
    """False when the person chose a newer version over carrying on."""
    q = run_file(run_dir, "questionnaire")
    script("check_bank_age.py", "--run", run_dir)
    if not carry_on(run_dir):
        return False
    script("priority_intake.py", run_dir)
    script("compute_scope.py", run_dir)
    for fw, rows in (("csf", "csf_rows"), ("ai", "ai_rows"), ("external", "external_rows")):
        script("pick_questions.py", run_dir, "--framework", fw)
        script("write_questionnaire.py", run_file(run_dir, rows), q, *(["--framework", fw] if fw != "csf" else []))
    return True


def run_soa(run_dir: Path, opts) -> bool:
    """False when nobody can answer whether there is an SoA (no terminal, and neither option given)."""
    path = opts.soa
    if path is None and not opts.no_soa:
        try:
            path = input(TEXTS["soa_prompt"]).strip() or None
        except EOFError:
            print()
            return False
    if path:
        read_soa(run_dir, path)
    else:
        print(TEXTS["soa_none"])
    return True


def ask_model(run_dir: Path, job: str) -> bool:
    """Has the local model answer the questions prepared; False when it could not (its own message says why)."""
    try:
        script("local_model.py", "ask", run_dir, job)
    except StepFailed:
        print(TEXTS["model_failed"])
        return False
    return True


def read_soa(run_dir: Path, path) -> None:
    """The SoA, read by the local model if one is set (prepare, ask, record), whatever its layout. Without one, for our
    SoA template, or when the model cannot run, read_soa.py reads it by its column names."""
    if model_name():
        script("read_soa_model.py", run_dir, path, "--prepare")
        if run_file(run_dir, "soa_questions").exists():
            if ask_model(run_dir, "soa"):
                script("read_soa_model.py", run_dir, path, "--record")
                return
        elif run_file(run_dir, "soa_read_note").exists():       # it cannot be read, and the note says why
            return
    script("read_soa.py", run_dir, path)


def check_answers(run_dir: Path, xlsx=None) -> None:
    """The answer check; with a local model set, after it read what is typed (prepare, ask, then the check)."""
    book = ["--xlsx", xlsx] if xlsx else []
    if model_name():
        script("check_answers.py", run_dir, *book, "--prepare")
        if run_file(run_dir, "answer_questions").exists():
            ask_model(run_dir, "answers")
    script("check_answers.py", run_dir, *book)


def run_check(run_dir: Path, opts) -> None:
    check_answers(run_dir)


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
            if not run_questionnaire(run_dir):
                return stop(n, step, run_dir)
        elif sid == "soa":
            if not run_soa(run_dir, opts):
                return stop(n, step, run_dir)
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


def add_soa_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--soa", help="the client's ISO 27001 SoA file")
    p.add_argument("--no-soa", action="store_true", help="no SoA: do not ask")


def main(argv=None):
    ap = argparse.ArgumentParser(description="One command over a client run: status, the next steps, accept.")
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("new", help="ask the intake (or pass intake.py write's options), then go on")
    st = sub.add_parser("status", help="where the run is")
    nx = sub.add_parser("next", help="run the steps until a person is needed")
    ac = sub.add_parser("accept", help="accept the reviewed drafts, then write the reports")
    rs = sub.add_parser("read-soa", help="read the client's SoA, with the local model if one is set")
    rs.add_argument("run_dir", type=Path)
    rs.add_argument("soa_file", help="the SoA file")
    ck = sub.add_parser("check", help="check the filled answers, with the local model if one is set")
    ck.add_argument("run_dir", type=Path)
    ck.add_argument("--xlsx", type=Path, help="the filled workbook, if not the run folder's questionnaire")
    sub.add_parser("check-update", help="ask GitHub whether a newer version is out")
    for p in (st, nx, ac):
        p.add_argument("run_dir", type=Path)
    add_soa_options(nx)
    nx.add_argument("--answered", action="store_true", help="the run's own questionnaire is filled (copies combined "
                                                           "into it by hand)")
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["new"]:                    # its own options out; intake.py write's pass through as they are
        own = argparse.ArgumentParser(prog="run.py new", add_help=False, allow_abbrev=False)
        add_soa_options(own)
        a, intake_args = own.parse_known_args(argv[1:])
        a.mode, a.intake_args, a.answered = "new", intake_args, False
    else:
        a = ap.parse_args(argv)

    if a.mode == "new":
        args = split_options(a.intake_args)
        if not args or args[0] == "--runs-dir" and len(args) == 2:      # asked, one question at a time
            try:
                args = ask_intake() + args
            except EOFError:                   # nobody to answer; no run folder yet to keep a log in
                print()
                sys.exit(f"[run] ERROR: {TEXTS['no_answers']}")
        script("intake.py", "write", *args)
        run_dir = new_run_dir(args)
        ev = audit.begin(audit.log_in(run_dir), "run", {"mode": "new"})
        try:
            advance(run_dir, a)
        except StepFailed as e:
            ev.fail(f"[run] stopped: {e.name} failed (its own message is above)")
        ev.finish(detail=f"new run, now at: {(first_open(run_dir) or [0, {'label': 'done'}])[1]['label']}")
        return

    if a.mode == "check-update":
        ev = audit.begin(DATA_AUDIT, "run", {"mode": a.mode})
        ev.finish(detail="newer version available" if check_update() else "no newer version found")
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
        elif a.mode == "read-soa":
            read_soa(run_dir, a.soa_file)
        elif a.mode == "check":
            check_answers(run_dir, a.xlsx)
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
