"""A stand-in for the packaged local model, for the unit tests: a small program that answers like llama.cpp's server,
with fixed made-up replies, so the tests run the real local_model.py without a model. It answers by simple words in the
question, which shows that the scripts work, never how well a model reads.

local_model_rules(folder, **changes) makes a copy of the frozen rules with that model set; pass it to the scripts the
test starts (env CSF_AI_FROZEN_RULES)."""
import json
import os
import re
import shutil
import sys
from pathlib import Path

FROZEN = Path(__file__).resolve().parent / "fixtures" / "rules"
COLUMNS = {"measure": "applicable", "needed": "applicable", "ampel": "status", "lead": "owner", "artefact": "evidence", "what we do": "how"}


def reply(system: str, user: str) -> dict | None:
    if user.startswith(("Header:", "Beside")):
        header = re.search(r"Header: (.*)", user).group(1).lower()
        return {"holds": COLUMNS.get(header, "other")}
    if user.startswith("Control:"):
        words = lambda p: (re.search(p, user) or [None, ""])[1]  # noqa: E731
        return {"applicable": words(r"(applies)"), "status": "in place since forever", "how": "",       # words not there
                "owner": words(r"owned by the ([\w ]+)"), "evidence": words(r"See ([\w-]+)"), "reason": ""}
    if user.startswith("Status:"):
        planned = re.search(r"Planned[\w ]*", user)
        return {"words": planned[0] if planned else "", "answer": "not_done" if planned else "agree"}
    if "break the form" in user:
        return None
    return {"written": re.findall(r"\w+ Policy", user) + ["A Policy Nobody Typed"], "record": re.findall(r"\w+ report", user)}


def serve() -> None:
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def send(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.send(200, {"status": "ok"})

        def do_POST(self):
            asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.headers["Authorization"] != f"Bearer {os.environ['LLAMA_API_KEY']}":
                return self.send(401, {})
            answer = reply(*(m["content"] for m in asked["messages"]))
            self.send(200, {"choices": [{"message": {"content": json.dumps(answer)}}]})

        def log_message(self, *_):
            pass

    args = sys.argv
    if "broken" in Path(args[args.index("--model") + 1]).name:
        sys.exit("this model cannot be loaded")
    HTTPServer((args[args.index("--host") + 1], int(args[args.index("--port") + 1])), Handler).serve_forever()


def local_model_rules(tmp: Path, model: str = "test.gguf", **changes) -> dict:
    """The environment for a script that should find this stand-in set as the local model."""
    rules, folder = tmp / "rules", tmp / "model"
    shutil.copytree(FROZEN, rules)
    folder.mkdir()
    (folder / model).write_bytes(b"not a real model")
    program = folder / "bin" / "llama-server"
    program.parent.mkdir()
    program.write_text(f"#!{sys.executable}\n" + f"import sys\nsys.path.insert(0, {str(Path(__file__).parent)!r})\n"
                       "import fake_model\nfake_model.serve()\n", encoding="utf-8")
    program.chmod(0o755)
    path = rules / "common" / "local_model.json"
    settings = {**json.loads(path.read_text(encoding="utf-8")), "folder": str(folder), "model_file": model, **changes}
    path.write_text(json.dumps(settings), encoding="utf-8")
    return {**os.environ, "CSF_AI_FROZEN_RULES": str(rules)}
