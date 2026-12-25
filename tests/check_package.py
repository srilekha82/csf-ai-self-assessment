"""The package as people get it (scripts/build_package.py): built, unpacked in an empty folder, and run from there from the
intake to the reports on the real banks and rules, with the sample SoA and made-up answers, with no network. It fails when
a script or file the client run needs is not in data/package.json. The start file itself is tried where CSF_AI_START_FILE
is set (the package workflow, on Windows, Mac and Linux: it installs the libraries, so it needs the internet once)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from config import QUESTIONNAIRE_LAYOUT as L  # noqa: E402

ANSWERS = ["--org", "Sample Ltd", "--sector", "1", "--certs", "1", "--data-sensitivity", "2", "--business-criticality", "3",
           "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--regulated-check", "1",
           "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-24"]
START = os.environ.get("CSF_AI_START_FILE")


def fill(book: Path) -> None:
    """Every required line: Status 2 with a document, by staff, monthly."""
    wb = openpyxl.load_workbook(book)
    optional = {L["row_kinds"]["labels"]["quick"]}
    for key in ("csf", "ai", "external"):
        ws = wb[L["sheets"][key]]
        cols = {c.value: c.column for c in ws[L["header_row"]] if c.value}
        for r in range(L["header_row"] + 1, ws.max_row + 1):
            if ws.cell(r, cols[L["columns"]["id"]]).value and ws.cell(r, cols[L["columns"]["kind"]]).value not in optional:
                for k, v in (("status", L["status_values"][2]), ("done_by", L["done_by"]["staff"]),
                             ("how_often", L["how_often"]["monthly"]), ("what_you_do", L["what_you_do_all"]), ("evidence", "D01")):
                    ws.cell(r, cols[L["columns"][k]]).value = v
    wb.save(book)


class Package(unittest.TestCase):
    def test_nothing_that_calls_a_model_for_the_maintainer_gets_in(self):
        import build_package
        from config import HARNESS_MODELS, PACKAGE, read_json
        files, problems = build_package.contents(read_json(PACKAGE), "0")
        self.assertEqual(problems, [])
        driver = ("scripts/harness_driver.py", HARNESS_MODELS.relative_to(ROOT).as_posix(), "requirements-maintain.txt")
        for name in driver:
            self.assertTrue((ROOT / name).is_file(), name)   # renamed: then change it here too
        self.assertEqual([f for f, data in files.items() if f in driver or b"litellm" in data.lower()], [])

    def test_from_the_intake_to_the_reports(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_package.py"), "--out", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            archive = next(Path(tmp).glob("*.zip"))
            with zipfile.ZipFile(archive) as z:
                names = z.namelist()
                z.extractall(Path(tmp) / "a folder")
            here = next((Path(tmp) / "a folder").iterdir())
            self.assertTrue((here / "LICENSE").is_file() and (here / "NOTICES.md").is_file())
            self.assertFalse([n for n in names if "/runs/" in n or "audit.jsonl" in n or "harness" in n])
            self.assertEqual(json.loads((here / "data" / "metadata.json").read_text(encoding="utf-8"))["question_banks"]["when_too_old"], "warn")
            if START:
                start = here / START
                start.chmod(0o755)             # Python's unzip drops the mark; an ordinary unzip keeps it
                command, env = [str(start)], dict(os.environ)
            else:
                command = [sys.executable, str(here / "scripts" / "run.py")]
                env = {**os.environ, "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9"}   # nothing is reached

            def go(*args):
                p = subprocess.run([*command, *args], cwd=here, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertNotIn("Traceback", p.stdout + p.stderr)
                return p.stdout

            go("new", "--soa", str(here / "sample" / "sample_soa.xlsx"), *ANSWERS)
            run_dir = here / "runs" / "Sample_Ltd_2026-12-24"
            self.assertTrue((run_dir / "prefill_cells.json").is_file())
            fill(run_dir / "questionnaire_Sample_Ltd.xlsx")
            go("next", str(run_dir), "--answered")
            go("accept", str(run_dir))
            self.assertTrue(list((run_dir / "report").glob("hub_*.html")))


if __name__ == "__main__":
    unittest.main()
