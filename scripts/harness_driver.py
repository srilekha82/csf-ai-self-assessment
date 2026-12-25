"""
Runs an agent harness, or an evaluator's exam, with the models named in data/harness_models.json: it does what /harness
does in Claude Code, but calls the models itself, through LiteLLM.

Why:       a harness should not need one agent tool or one provider. harness.py already does every script step and prints the
           agent steps as JSON; this script only sends each step to the model and saves the reply where the step says. The
           harness checks the reply, hands a bad one back, and stores.
Called by: you, from the shell (maintenance only; never in a client run, never in the package)
Input:     data/harness_models.json (the models, the limits, the wording around a prompt); what `harness.py next` prints;
           the prompts and input files it names. Environment variables, both optional: HARNESS_API_BASE (the address: Ollama,
           a gateway) and HARNESS_API_KEY. Without them LiteLLM uses the provider's own (such as ANTHROPIC_API_KEY)
Output:    the replies and calls.json (per call: the model, the one the provider reported, tokens, cost) in the run's work
           folder, summed up by harness.py in the run's record; and what harness.py stores

Usage: .venv/bin/python ./scripts/harness_driver.py run <harness> --tag T [what to do] [--replace-human]
       .venv/bin/python ./scripts/harness_driver.py exam <harness> [--quick]

  run     what to do: --ids ID ... | --missing (default) | --all | --redraft | --check [ID ...] | --recheck, as in harness.py start.
          The same command again carries on a run that was interrupted or reached its limit
  exam    the harness's evaluator model judges the eval set, exam_runs times (data/harnesses/common.json); all must pass.
          The same command again carries on. --quick: one run on the quick subset, for tuning a prompt; not an exam

A run never changes to another model: a call that fails stops it, and so does a provider that answers with another model than
before. An evaluator with no passing exam on today's prompts is refused where the harness stores passing drafts by itself (no
`always_review` in its file), and only warned about elsewhere. The limits hold for one run, over all its restarts, and are
checked before each call, so a run can pass them by one call. An error shows its kind only: a provider's error text can
repeat the key or the address.

Exit 0 when done, 2 when an exam did not pass or the data checks failed after storing, 1 when it stopped.
"""

import argparse
import contextlib
import io
import json
import logging
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import audit  # noqa: E402
import harness as H  # noqa: E402
from config import HARNESS_MODELS, REPO_ROOT, RUNS, read_json  # noqa: E402

ADDRESS, KEY = "HARNESS_API_BASE", "HARNESS_API_KEY"   # environment variables; their values are never written or shown
FENCE = re.compile(r"^\s*```[a-z]*\s*\n(.*)\n\s*```\s*$", re.S | re.I)
FILE_NAME = re.compile(r"[\w./-]+\.(?:md|json|txt|csv)\b")


class Stop(Exception):
    """The run stops here, and can be carried on by the same command."""


def say(text: str) -> None:
    print(f"[harness_driver] {text}", flush=True)


def harness(*argv) -> str:
    """One harness.py command, in this process; what it printed. What it refuses becomes a Stop."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            H.main(list(argv))
    except SystemExit as e:
        if e.code:
            raise Stop(str(e.code) if isinstance(e.code, str) else "harness.py stopped: see its message above") from None
    return out.getvalue()


# ── one call to a model ─────────────────────────────────────────────────────

def ask(model: str, messages: list, request: dict) -> dict:
    """One fresh call: {"text", "reported_model", "tokens_in", "tokens_out", "cost_usd" (None: not known), "cut"}."""
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")   # the prices in the library: nothing is downloaded
    os.environ.setdefault("LITELLM_MODE", "PRODUCTION")             # no .env file is read
    try:
        import litellm
    except ImportError:
        raise Stop("LiteLLM is not installed: .venv/bin/pip install -r requirements-maintain.txt") from None
    litellm.suppress_debug_info, litellm.telemetry, litellm.drop_params = True, False, True
    for name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)   # its messages can hold the address or the key
    where = {k: v for k, v in (("api_base", os.environ.get(ADDRESS)), ("api_key", os.environ.get(KEY))) if v}
    try:
        r = litellm.completion(model=model, messages=messages, num_retries=0, max_retries=0, **where, **request)
        usage, choice = r.usage, r.choices[0]
        cost = (getattr(r, "_hidden_params", None) or {}).get("response_cost")
        return {"text": choice.message.content or "", "reported_model": str(r.model or ""),
                "tokens_in": usage.prompt_tokens or 0, "tokens_out": usage.completion_tokens or 0,
                "cost_usd": cost or None, "cut": choice.finish_reason == "length"}   # 0: a model without a price
    except Exception as e:   # any kind: LiteLLM's and the provider's
        status = getattr(e, "status_code", None)
        raise Stop(f"the call to {model} failed: {type(e).__name__}{f' ({status})' if status else ''}. Check the model's name, "
                   f"{ADDRESS} and {KEY}, then run the same command to carry on") from None


def named_files(h: H.Harness, role: str, prompt: str, inputs: list[str]) -> list[str]:
    """The files the prompt and the rules files tell the agent to read that are not in its input yet: a model that is
    called cannot open a file. An evaluator's prompt may never name a drafter's."""
    drafters = {cfg["prompts"]["drafter"] for cfg in H.REGISTRY["harnesses"].values()}
    have, todo, found = {prompt, *inputs}, [p for p in (prompt, *inputs) if p.endswith(".md")], []
    while todo:
        for name in FILE_NAME.findall((REPO_ROOT / todo.pop(0)).read_text(encoding="utf-8")):
            for path in ((REPO_ROOT / name).resolve(), (REPO_ROOT / Path(prompt).parent / name).resolve()):
                if not path.is_file() or not path.is_relative_to(REPO_ROOT) or path.is_relative_to(RUNS):
                    continue
                p = path.relative_to(REPO_ROOT).as_posix()
                if p in have:
                    continue
                if role == "evaluator" and p in drafters:
                    raise Stop(f"{h.name}: an evaluator's prompt or rules name {p}, which an evaluator must never see")
                have.add(p)
                found.append(p)
                todo += [p] if p.endswith(".md") else []
    return found


def messages(h: H.Harness, task: dict, texts: dict) -> list[dict]:
    """A task as one fresh conversation: its prompt, then its files and instruction. Files go by their bare name: the folder
    would tell an evaluator that it is being examined."""
    files = [*task["inputs"], *named_files(h, task["role"], task["prompt"], task["inputs"])]
    parts = [texts["file"].format(name=Path(f).name, text=(REPO_ROOT / f).read_text(encoding="utf-8")) for f in files]
    return [{"role": "system", "content": (REPO_ROOT / task["prompt"]).read_text(encoding="utf-8")},
            {"role": "user", "content": "\n\n".join([*parts, task["instruction"], texts["reply"]])}]


# ── one run ─────────────────────────────────────────────────────────────────

class Run:
    def __init__(self, h: H.Harness, tag: str, settings: dict):
        self.h, self.tag, self.settings, self.dir = h, tag, settings, h.run_dir(tag)
        self.calls_file, self.said = self.dir / "calls.json", set()
        exam = h.exam(settings["harnesses"][h.name]["evaluator"])
        self.examined = {m for r in exam["runs"] for m in H.answered_by(r)} if exam["passed"] else set()

    def state(self) -> dict:
        return H.load(self.dir / "state.json")

    def check_models(self) -> None:
        """A run keeps the models it was started with; the settings must still name them."""
        state, now = self.state(), self.settings["harnesses"][self.h.name]
        for role in ("drafter", "evaluator"):
            if (had := state.get(f"{role}_model")) and had != now[role]:
                raise Stop(f"run {self.tag} was started with the {role} {had}, and the settings now name {now[role]}: name it "
                           f"again to carry on, or delete {H.rel(self.dir)} to start again")

    def within_limits(self, calls: list) -> None:
        cost = sum(c["cost_usd"] or 0 for c in calls)
        unpriced = sum(c["tokens_in"] + c["tokens_out"] for c in calls if c["cost_usd"] is None)
        for used, limit, name, shown in ((cost, self.settings["max_cost_usd"], "max_cost_usd", f"{cost:.2f} US dollars"),
                                         (unpriced, self.settings["max_run_tokens"], "max_run_tokens",
                                          f"{unpriced} tokens of unknown cost")):
            if used >= limit:
                raise Stop(f"run {self.tag} reached its limit: {shown} used, {name} is {limit}. To carry on, raise it in "
                           f"{H.rel(HARNESS_MODELS)} and run the same command")

    def do(self, task: dict) -> None:
        """One task: ask, note what the call used, then save the reply (in that order: what was spent is never lost)."""
        calls = H.load(self.calls_file) if self.calls_file.is_file() else []
        self.within_limits(calls)
        model, role, output = task["model"], task["role"], REPO_ROOT / task["output"]
        got = ask(model, messages(self.h, task, self.settings["texts"]), self.settings["request"])
        model_now = got["reported_model"]   # the same as before in this run, and for an evaluator as in its exam
        before = {c["reported_model"] for c in calls if c["role"] == role and not c.get("not_used")}
        other = next((known for known in (before, self.examined if role == "evaluator" else set())
                      if known and model_now not in known), None)
        save(self.calls_file, json.dumps([*calls, {"output": output.name, "role": role, "model": model, **{
            k: got[k] for k in ("reported_model", "tokens_in", "tokens_out", "cost_usd")}, **({"not_used": True} if other else {})}], indent=1) + "\n")
        if other:
            raise Stop(f"{model} was answered by {model_now}, and before by {', '.join(sorted(other))}. A run never "
                       f"changes model: its reply is not used. Run the exam again if the provider changed the model for good")
        if got["cost_usd"] is None and not got["tokens_in"] + got["tokens_out"]:
            raise Stop(f"{model} reports neither tokens nor a cost, so no limit can hold")
        if got["cost_usd"] is None and model not in self.said:
            self.said.add(model)
            say(f"the cost of {model} is not known (a local model, or one without a price): limited to "
                f"{self.settings['max_run_tokens']} tokens")
        if got["cut"]:
            say(f"{output.name}: the reply was cut off at the model's limit (request.max_tokens)")
        text = got["text"]
        save(output, m.group(1) if (m := FENCE.match(text)) else text)
        say(f"{role} {output.name}: {got['tokens_in']} tokens in, {got['tokens_out']} out"
            + (f", {got['cost_usd']:.4f} US dollars" if got["cost_usd"] else ""))

    def go(self) -> dict:
        """The steps until the harness says done; its last answer."""
        while True:
            step = json.loads(harness("next", self.h.name, "--tag", self.tag))
            if step["step"] == "done":
                return step
            if step["step"] == "stopped":
                raise Stop("\n  - ".join([step["reason"], *step.get("problems", [])]))
            say(f"{self.tag}: {len(step['tasks'])} calls to do now")
            for task in step["tasks"]:
                self.do(task)


def save(path: Path, text: str) -> None:
    """Written whole, then moved into place: an interrupted write never looks like a reply."""
    new = path.with_name(path.name + ".new")
    new.write_text(text, encoding="utf-8", errors="backslashreplace")   # half a character: the harness hands it back
    new.replace(path)


# ── the two commands ────────────────────────────────────────────────────────

def allowed(h: H.Harness, model: str) -> None:
    """Refuses an evaluator with no passing exam where passing drafts are stored without a person; warns elsewhere."""
    if not (why := H.no_exam(h, model)):
        return
    if h.always_review:
        return say(f"WARNING: {why}. Every draft of this harness waits for you, so it runs; its verdicts are untested")
    raise Stop(f"{why}. {h.name} stores what passes without you, so it needs one first: harness_driver.py exam {h.name}")


def run(h: H.Harness, args, settings: dict) -> tuple[str, int]:
    models, r = settings["harnesses"][h.name], Run(h, args.tag, settings)
    then_file = h.work / f"{args.tag}_then.json"   # the commands a finished run still has to run
    if r.dir.exists() or not then_file.is_file():
        allowed(h, models["evaluator"])
        if (r.dir / "state.json").is_file():
            if r.state()["mode"] == "eval":
                raise Stop(f"{args.tag} is an eval run: carry on with `exam {h.name}`")
            r.check_models()
            say(f"carrying on with run {args.tag}: what it does was chosen when it started")
        else:
            what = (["--ids", *args.ids] if args.ids else ["--all"] if args.all else ["--redraft"] if args.redraft else
                    ["--check", *args.check] if args.check is not None else ["--recheck"] if args.recheck else ["--missing"])
            if args.check is None and not args.recheck:
                what += ["--drafter-model", models["drafter"]] + (["--replace-human"] if args.replace_human else [])
            print(harness("start", h.name, "--tag", args.tag, "--evaluator-model", models["evaluator"], *what), end="")
            if not r.dir.exists():
                return "nothing to do", 0
        done = r.go()
        if not done.get("then"):
            return done["summary"], 0
        say(done["summary"])
        save(then_file, json.dumps(done["then"]))
    else:
        say(f"only finishing the earlier run {args.tag}, which was interrupted after it stored: nothing new is drafted. For a "
            f"new run, give the command again")
    failed = [c for c in H.load(then_file) if not passes(c)]
    then_file.unlink()
    return (f"stored, but failing now: {'; '.join(failed)}", 2) if failed else ("stored; the commands after it passed", 0)


def passes(command: str) -> bool:
    """One of the harness's after_store commands (the data checks); a failure is shown, never fixed here."""
    say(f"running {command}")
    p = subprocess.run(shlex.split(command), cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={k: v for k, v in os.environ.items() if k not in (ADDRESS, KEY)})
    if p.returncode:
        print((p.stdout + p.stderr)[-6000:], file=sys.stderr)
    return p.returncode == 0


def exam(h: H.Harness, args, settings: dict) -> tuple[str, int]:
    """The exam of the harness's evaluator model, always allowed. Each of its runs has the limits to itself."""
    model, needed = settings["harnesses"][h.name]["evaluator"], H.REGISTRY["exam_runs"]
    tag, first = "exam-quick" if args.quick else "exam", True
    while True:
        r = Run(h, tag, settings)
        r.examined = set()   # an exam may be of a model the provider has changed
        before = len(h.exam(model)["runs"]) % needed
        if (r.dir / "state.json").is_file():
            if (r.state()["mode"], bool(r.state().get("quick"))) != ("eval", args.quick):
                raise Stop(f"{H.rel(r.dir)} is another kind of run, not this exam: finish or delete it first")
            r.check_models()
            say(f"carrying on with {tag}")
        else:
            print(harness("start", h.name, "--tag", tag, "--eval", *(["--quick"] if args.quick else []),
                          "--evaluator-model", model), end="")
        done = r.go()
        if args.quick:
            return done["summary"], 0
        say(done["summary"])
        runs = len(h.exam(model)["runs"])
        if runs == needed:
            why = H.no_exam(h, model)
            return why or f"{model} passed its exam on {h.name}", 2 if why else 0
        if not first and runs != before + 1:
            raise Stop("the prompts, the eval set or the model behind the name changed during the exam, so it started again: "
                       "run the same command to go on with the new one")
        first = False


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run")
    p.add_argument("harness")
    p.add_argument("--tag", required=True)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ids", nargs="+")
    for name in ("missing", "all", "redraft", "recheck"):
        g.add_argument(f"--{name}", action="store_true")
    g.add_argument("--check", nargs="*", metavar="ID")
    p.add_argument("--replace-human", action="store_true", help="only when the person agreed to replace their decisions")
    p = sub.add_parser("exam")
    p.add_argument("harness")
    p.add_argument("--quick", action="store_true")
    return ap


def main(argv: list | None = None) -> int:
    args = parser().parse_args(argv)
    h, settings = H.Harness(args.harness), read_json(HARNESS_MODELS)
    ev = audit.begin(h.log, f"harness_driver_{args.command}_{h.name}", {"tag": getattr(args, "tag", "exam")})
    try:
        models = settings["harnesses"].get(h.name, {})
        if not (models.get("drafter") or args.command == "exam") or not models.get("evaluator"):
            raise Stop(f"choose the models of {h.name} first, in {H.rel(HARNESS_MODELS)}")
        summary, code = {"run": run, "exam": exam}[args.command](h, args, settings)
    except Stop as e:
        ev.fail(f"[harness_driver] STOPPED: {e}")
    except KeyboardInterrupt:
        ev.fail("[harness_driver] STOPPED: interrupted; run the same command to carry on")
    ev.finish("ok" if code == 0 else "error", inputs=[HARNESS_MODELS], detail=summary)
    say(summary)
    return code


if __name__ == "__main__":
    sys.exit(main())
