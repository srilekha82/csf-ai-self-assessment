"""
Runs the packaged local model: starts it on this computer, asks it the questions a script prepared, saves its replies
and stops it. The only script that starts or calls a model in a client run.

Why:       reading an SoA of any layout and what people typed is understanding text, which fixed rules cannot do
           (DESIGN_RULES.md, Two kinds of use: the one exception to "a client run calls no AI", for these two jobs
           only). A small model does it on the user's own computer, so no answer leaves it. This script holds no
           question, no prompt and no rule of its own: it passes on what read_soa_model.py and check_answers.py
           prepared, and they check and store what comes back.
Called by: run.py (its SoA and answer-check steps), model_exam.py (imported), or from the shell
Input:     data/common/local_model.json (the model, how it is started and asked, the time limits); in its folder, the
           model file and llama.cpp's server program; <run_dir>/work/soa_questions.json or answer_questions.json
Output:    <run_dir>/work/soa_replies.json or answer_replies.json: {model, replies: {question id: reply or null}};
           with fetch, the files of local_model.json downloads in the model's folder

Usage: .venv/bin/python ./scripts/local_model.py status
       .venv/bin/python ./scripts/local_model.py ask <run_dir> soa|answers
       .venv/bin/python ./scripts/local_model.py fetch

  status  says whether a model is set and everything it needs is there
  ask     starts the model, asks the prepared questions one by one, saves the replies and stops the model
  fetch   downloads what local_model.json lists for this computer, checks each file's SHA-256, and unpacks the
          llama.cpp archive. The only part that uses the network, and only when a person runs it; it sends nothing
          about you or a run

The model listens on this computer only (127.0.0.1, a new port and a new password each time); there is no setting for
another address. A reply that is late or not in the asked form is saved as null: nothing was read. After a few
failures in a row it stops asking and saves what it has.

Exit 1 if no model is set, a file is missing or not the expected one, or the model does not start; run.py then goes on
without it.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import DATA_AUDIT, LOCAL_MODEL, REPO_ROOT, read_json, run_file  # noqa: E402
import audit  # noqa: E402

HOST = "127.0.0.1"          # on purpose not a setting: a wrong setting must not send answers out
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # to this computer, never through a proxy
PARTS = re.compile(r"-00001-of-(\d{5})\.gguf$")


class ModelError(Exception):
    """The model cannot be used; the message says why."""


def settings() -> dict:
    return json.loads(LOCAL_MODEL.read_text(encoding="utf-8"))


def folder(cfg: dict) -> Path:
    return REPO_ROOT / cfg["folder"]          # an absolute folder stays as it is


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def model_files(model: Path) -> list[Path]:
    """The model's file, or all its parts (llama.cpp loads them from the first)."""
    m = PARTS.search(model.name)
    if not m:
        return [model]
    return [model.with_name(f"{model.name[:m.start()]}-{n:05}-of-{m.group(1)}.gguf") for n in range(1, int(m.group(1)) + 1)]


def find_model(cfg: dict, model: Path | None = None) -> Path:
    """The model to start (model: another one, for the exam), every part there and as expected."""
    if model is None:
        if not cfg["model_file"]:
            raise ModelError(f"no model is set (model_file in {LOCAL_MODEL.name})")
        model = folder(cfg) / cfg["model_file"]
    for part in model_files(model):
        if not part.is_file():
            raise ModelError(f"model file {part} not found")
        want = cfg["sha256"].get(part.name)
        if want and file_sha(part) != want.lower():
            raise ModelError(f"{part.name} is not the expected file (its SHA-256 differs from {LOCAL_MODEL.name}): get it again")
    return model


def find_server(cfg: dict, server: Path | None = None) -> Path:
    """llama.cpp's server program, in the model's folder or a folder in it."""
    if server is None:
        name = cfg["server_program"] + (".exe" if os.name == "nt" else "")
        server = next((p for p in sorted(folder(cfg).rglob(name)) if p.is_file()), folder(cfg) / name)
    if not server.is_file():
        raise ModelError(f"the llama.cpp program {server} not found")
    return server


class Model:
    """The running model: `with Model(cfg) as m: m.ask(question)`. Always stopped at the end."""

    def __init__(self, cfg: dict, model: Path | None = None, server: Path | None = None):
        self.cfg, self.model, self.server = cfg, find_model(cfg, model), find_server(cfg, server)

    def __enter__(self):
        with socket.socket() as s:            # a free port
            s.bind((HOST, 0))
            self.port = s.getsockname()[1]
        self.key = secrets.token_hex(16)      # so no other program on this computer can use it
        self.log = tempfile.TemporaryFile()
        # a closed terminal or a kill ends this script in order, so that the model does not keep running (and its memory)
        self.before = {s: signal.signal(s, lambda n, _: sys.exit(128 + n))
                       for s in (getattr(signal, x, None) for x in ("SIGTERM", "SIGHUP")) if s}
        try:
            self.process = subprocess.Popen(
                [str(self.server), "--model", str(self.model), "--host", HOST, "--port", str(self.port),
                 *self.cfg["server_options"]],
                stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log, env={**os.environ, "LLAMA_API_KEY": self.key})
        except OSError as e:
            self._restore()
            raise ModelError(f"the llama.cpp program does not start: {e}") from e
        try:
            self._wait()
        except BaseException:
            self.__exit__()
            raise
        return self

    def _wait(self) -> None:
        end = time.monotonic() + self.cfg["start_seconds"]
        while time.monotonic() < end:
            if self.process.poll() is not None:
                self.log.seek(0)
                last = self.log.read().decode("utf-8", "replace").strip().splitlines()[-1:]
                raise ModelError(f"the llama.cpp program stopped (exit {self.process.returncode}): {' '.join(last)[:300]}")
            try:
                with DIRECT.open(f"http://{HOST}:{self.port}/health", timeout=5):
                    return
            except OSError:
                time.sleep(0.3)
        raise ModelError(f"the model was not ready after {self.cfg['start_seconds']} seconds")

    def __exit__(self, *_):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self._restore()

    def _restore(self) -> None:
        self.log.close()
        for s, handler in self.before.items():
            signal.signal(s, handler)

    def ask(self, q: dict) -> dict | None:
        """The reply, in the question's form; None when it failed, was late or broke the form."""
        body = {**self.cfg["request"],
                "messages": [{"role": "system", "content": q["system"]}, {"role": "user", "content": q["user"]}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": q["schema"]}}}
        request = urllib.request.Request(f"http://{HOST}:{self.port}/v1/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        try:
            with DIRECT.open(request, timeout=self.cfg["question_seconds"]) as r:
                reply = json.loads(json.load(r)["choices"][0]["message"]["content"])
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return None
        return reply if isinstance(reply, dict) and set(reply) == set(q["schema"]["properties"]) else None


def ask_all(model: Model, questions: list[dict]) -> dict:
    """{question id: reply or None}. Gives up after stop_after_failures failures in a row; what was not asked is
    None."""
    replies, failed = {q["id"]: None for q in questions}, 0
    for n, q in enumerate(questions, 1):
        replies[q["id"]] = model.ask(q)
        failed = 0 if replies[q["id"]] is not None else failed + 1
        if failed >= model.cfg["stop_after_failures"]:
            break
        if n % 10 == 0 or n == len(questions):
            print(f"[local_model] {n} of {len(questions)} read", file=sys.stderr, flush=True)
    return replies


# ── Commands ────────────────────────────────────────────────────────────────

def ask(run_dir: Path, job: str) -> None:
    kind = {"soa": "soa", "answers": "answer"}[job]
    source, target = run_file(run_dir, f"{kind}_questions"), run_file(run_dir, f"{kind}_replies")
    ev = audit.begin(audit.log_in(run_dir), "local_model", {"run_dir": str(run_dir), "job": job}, actor="agent")
    prepared = read_json(source)
    if prepared is None:
        ev.fail(f"[local_model] ERROR: {source} not found: prepare the questions first.")
    cfg = settings()
    started = time.monotonic()
    try:
        with Model(cfg) as model:
            replies = ask_all(model, prepared["questions"])
    except ModelError as e:
        ev.fail(f"[local_model] ERROR: {e}")
    target.write_text(json.dumps({"model": cfg["model_file"], "replies": replies}, indent=1, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    read = sum(r is not None for r in replies.values())
    detail = f"{read} of {len(replies)} questions answered in {time.monotonic() - started:.0f} s"
    ev.finish(inputs=[source], outputs=[target], detail=detail, model=cfg["model_file"], model_sha256=cfg["sha256"])
    print(f"[local_model] {detail}.")


def status() -> None:
    cfg = settings()
    ev = audit.begin(DATA_AUDIT, "local_model_status")
    if not cfg["model_file"]:
        detail = "No model is set: a client run reads as it does without one."
    else:
        try:
            find_server(cfg)
            find_model(cfg)
        except ModelError as e:
            ev.fail(f"[local_model] ERROR: {e}")
        detail = f"Ready: {cfg['model_file']}."
    ev.finish(detail=detail)
    print(f"[local_model] {detail}")


def for_this_computer(d: dict) -> bool:
    return d.get("system", platform.system()) == platform.system() and \
        d.get("machine", platform.machine()).lower() == platform.machine().lower()


def unpack(archive: Path, target: Path) -> None:
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            z.extractall(target)
    else:
        with tarfile.open(archive) as t:
            t.extractall(target, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))


def fetch() -> None:
    """Gets each file for this computer that is not there yet: downloaded under a temporary name, moved into place
    only when its SHA-256 is right."""
    cfg, target = settings(), None
    ev = audit.begin(DATA_AUDIT, "local_model_fetch")
    wanted = [d for d in cfg["downloads"] if for_this_computer(d)]
    if not wanted:
        ev.fail(f"[local_model] ERROR: {LOCAL_MODEL.name} lists nothing to download for {platform.system()} "
                f"{platform.machine()}. Put the files in {folder(cfg)} by hand.")
    folder(cfg).mkdir(parents=True, exist_ok=True)
    for d in wanted:
        target = folder(cfg) / Path(d["file"]).name
        if target.is_file() and file_sha(target) == d["sha256"].lower():
            print(f"[local_model] {target.name}: already there")
        else:
            part = target.with_name(target.name + ".part")
            print(f"[local_model] {target.name}: downloading…", flush=True)
            try:
                with urllib.request.urlopen(d["url"], timeout=60) as r, open(part, "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
            except OSError as e:
                part.unlink(missing_ok=True)
                ev.fail(f"[local_model] ERROR: {target.name} could not be downloaded: {e}")
            if file_sha(part) != d["sha256"].lower():
                part.unlink()
                ev.fail(f"[local_model] ERROR: {target.name} is not the expected file (its SHA-256 differs). Not kept.")
            part.replace(target)
        if d.get("unpack"):
            unpack(target, folder(cfg) / "llama.cpp")
            if os.name != "nt":
                for p in (folder(cfg) / "llama.cpp").rglob(cfg["server_program"]):
                    p.chmod(0o755)
    ev.finish(detail=f"{len(wanted)} files in place")
    print(f"[local_model] {len(wanted)} files in place in {folder(cfg)}")


def main():
    ap = argparse.ArgumentParser(description="Run the packaged local model on questions a script prepared, on this "
                                             "computer only.")
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("status", help="whether a model is set and its files are there")
    a = sub.add_parser("ask", help="ask the prepared questions of a run and save the replies")
    a.add_argument("run_dir", type=Path)
    a.add_argument("job", choices=["soa", "answers"])
    sub.add_parser("fetch", help="download the files local_model.json lists (the only part that uses the network)")
    args = ap.parse_args()
    if args.mode == "status":
        status()
    elif args.mode == "fetch":
        fetch()
    else:
        if not args.run_dir.is_dir():
            sys.exit(f"[local_model] ERROR: {args.run_dir} is not a folder.")
        ask(args.run_dir, args.job)


if __name__ == "__main__":
    main()
