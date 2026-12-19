"""
The run log. Every script and agent step adds one line to an audit.jsonl, so you can read back what
happened, who did it (script, agent or person), with which files, and how it ended.

Why:       the questionnaire is built partly by AI agents, so you must be able to show afterwards what each step read,
           wrote and decided, and who did it. One shared helper keeps every log line in the same form.
Called by: every script (imported, never run)
Input:     -
Output:    audit.jsonl lines; judgement_log/ copies of agent output

Where the log is: runs/<Org>_<date>/audit.jsonl (a client run), data/csf/bank_build/, data/ai/bank_build/ and
data/common/dependency_build/ (builds), data/audit.jsonl (data refreshes and freshness checks). No audit.jsonl is
committed; the judgement_log/ folders of the AI bank build and the dependency tree are.

An agent's work reaches the data in three steps: a prepare script writes the agent's input, the agent writes its file,
and a record script stores it through record_agent_output (record_bank.py, record_dependencies.py).

In a script:
    ev = audit.begin(log_path, "my_script", args={...})        # at the start
    ev.finish(inputs=[...], outputs=[...], detail="one line")   # success
    ev.fail("message")                                           # error: logs, prints, exits 1

A script that crashes or exits without finish still leaves an "incomplete" line. Lines are only ever added. Agent
output is stored with record_agent_output(), which also keeps a write-once copy in judgement_log/.
"""

import atexit
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AUDIT_FILE, REPO_ROOT  # noqa: E402


def sha(path) -> str | None:
    p = Path(path) if path else None
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p and p.is_file() else None


def json_sha(obj) -> str:
    """The same 16-character hash for a piece of JSON (key order does not matter)."""
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _ref(path, base: Path) -> dict:
    p = Path(path)
    for root in (base, REPO_ROOT):
        try:
            return {"path": str(p.resolve().relative_to(root.resolve())), "sha": sha(p)}
        except ValueError:
            continue
    return {"path": str(p), "sha": sha(p)}


class Event:
    def __init__(self, log_path, step: str, actor: str, args: dict | None):
        self.log_path, self.step, self.actor = Path(log_path), step, actor
        self.args = args or {}
        self.started = datetime.now(timezone.utc)
        self.done = False
        atexit.register(self._incomplete)

    def finish(self, status: str = "ok", inputs=(), outputs=(), detail: str = "", **extra) -> None:
        if self.done:
            return
        self.done = True
        base = self.log_path.parent
        record = {
            "started": self.started.isoformat(),
            "ended": datetime.now(timezone.utc).isoformat(),
            "actor": self.actor,
            "step": self.step,
            "args": self.args,
            "status": status,
            "detail": str(detail)[:500],
            "inputs": [_ref(p, base) for p in inputs],
            "outputs": [_ref(p, base) for p in outputs],
            **extra,
        }
        base.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def fail(self, message: str, inputs=(), outputs=()) -> None:
        self.finish("error", inputs, outputs, detail=message)
        sys.exit(message)

    def reject(self, problems: list, what: str, inputs=(), status: str = "error", verb: str = "written") -> None:
        """The file or input `what` has problems: report them, log the step with `status`, exit 1, nothing written."""
        report_problems(self.step, problems, what, verb)
        self.finish(status, inputs, detail=f"{len(problems)} problems in {what}: {problems[:3]}")
        sys.exit(1)

    def _incomplete(self) -> None:
        if not self.done:
            self.finish("incomplete", detail="exited before finishing (error, or an unhandled exception)")


def report_problems(label: str, problems: list, what: str, verb: str = "written", limit: int = 40) -> None:
    """Print "[label] N problems in <what>, nothing <verb>:" and the problems (the first `limit`) to stderr."""
    print(f"[{label}] {len(problems)} problems in {what}, nothing {verb}:", file=sys.stderr)
    for p in problems[:limit]:
        print(f"  - {p}", file=sys.stderr)
    if len(problems) > limit:
        print(f"  … and {len(problems) - limit} more", file=sys.stderr)


def begin(log_path, step: str, args: dict | None = None, actor: str = "script") -> Event:
    return Event(log_path, step, actor, args)


def log_in(folder) -> Path:
    """The audit log of a folder: a run folder, or a build folder."""
    return Path(folder) / AUDIT_FILE


def write_once_record(log_dir, step: str, record: dict) -> Path:
    """Write `record` as <log_dir>/<UTC timestamp>_<step>.json and never overwrite an existing record.
    The generic half of the judgement log: callers build the record (model, prompt hash, output snapshot)."""
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}_{step}.json"  # microseconds: no clash within a second
    with open(path, "x", encoding="utf-8") as f:  # "x": fails rather than overwrite
        json.dump(record, f, indent=2, ensure_ascii=False)
    return path


def record_agent_output(*, log_path, log_dir, step: str, args: dict, file, validate, store, model: str,
                        session: str | None = None, prompts=(), log_name=None, extra_inputs=(), extra_record=None,
                        snapshot_key: str = "output_snapshot", decided_by: str = "agent") -> tuple[Path, str]:
    """The one recording contract for agent output (used by record_bank.py and record_dependencies.py).

    Reads the agent's JSON `file`, calls validate(data) -> list of problems, and if there are any rejects the WHOLE
    file: audit line "rejected", nothing stored, exit 1. Otherwise calls store(data) -> (store path, one-line summary),
    writes a write-once record (model, session, prompt hashes, input and store hashes, the output exactly as submitted
    under `snapshot_key`, plus `extra_record`) to `log_dir` as <timestamp>_<log_name>.json, and appends an audit line
    (actor "agent"). `prompts` are repo-relative paths; `log_name` is a string or a function of the data (default: step).
    decided_by "human" records a person's decisions the same way (actor "human"; `model` is then "human").
    """
    ev = begin(log_path, step, {**args, "model": model, "session": session}, actor=decided_by)
    file = Path(file)
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        ev.fail(f"[{step}] ERROR: cannot read {file} as JSON: {e}")

    errors = validate(data)
    if errors:
        ev.reject(errors, file.name, [file], status="rejected", verb="stored")

    store_path, summary = store(data)
    record = {
        "recorded_at": datetime.now(timezone.utc).isoformat(), "step": step, "decided_by": decided_by,
        "model": model, "session": session,
        "prompts": [{"path": p, "sha": sha(REPO_ROOT / p)} for p in prompts],
        "input_file": {"path": str(file), "sha": sha(file)},
        "store": _ref(store_path, REPO_ROOT),
        snapshot_key: data,  # the file can be replaced later; this copy cannot
        **(extra_record or {}),
    }
    name = log_name(data) if callable(log_name) else (log_name or step)
    log_file = write_once_record(log_dir, name, record)
    print(f"[{step}] {summary} → {_ref(store_path, REPO_ROOT)['path']}; audit record → {log_file.name}")
    ev.finish(inputs=[file, *[REPO_ROOT / p for p in prompts], *extra_inputs], outputs=[store_path, log_file], detail=summary)
    return store_path, summary
