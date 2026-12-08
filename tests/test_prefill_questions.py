"""prefill_questions.py: every organisation is asked, the wording follows the group (use, build, none or unsure), the
answers are saved as values, and wrong numbers or an existing file write nothing. Each test makes its own run folder
with intake.py."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTAKE = {"use": ["--ai-in-use", "2", "--role", "1", "--ai-usage", "1", "--ai-components", ""],
          "build": ["--ai-in-use", "2", "--role", "2", "--built-on-existing-model", "1", "--given-to-others", "2",
                    "--ai-usage", "1", "--ai-components", ""],
          "unsure": ["--ai-in-use", "3"],
          "none": ["--ai-in-use", "1"]}
ANSWERS = ["--policy", "4", "--accountability", "4", "--risk", "2", "--protection", "3", "--incidents", "2",
           "--data-into-ai", "5"]


def script(name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name), *args], capture_output=True, text=True)


class PrefillQuestions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_dir(self, kind: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = script("intake.py", "write", "--org", "Test Co", "--sector", "1", "--certs", "1", "--data-sensitivity", "2",
                   "--business-criticality", "3",
                   *INTAKE[kind], "--ai-energy", "3", "--date", "2026-12-08", "--runs-dir", tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        return Path(tmp.name) / "Test_Co_2026-12-08"

    def test_answers_are_saved_as_values(self):
        run = self.run_dir("use")
        p = script("prefill_questions.py", "write", str(run), *ANSWERS)
        self.assertEqual(p.returncode, 0, p.stderr)
        saved = json.loads((run / "prefill_answers_Test_Co.json").read_text())
        self.assertEqual(saved, {"asked_as": "use", "answers": {
            "policy": "approved_ai", "accountability": "security_and_ai_owner", "risk": "some",
            "protection": "tested", "incidents": "written", "data_into_ai": "regulated"}})

    def test_the_wording_follows_the_group(self):
        use = script("prefill_questions.py", "menu", str(self.run_dir("use"))).stdout
        self.assertIn("Do you know what data goes into AI?", use)
        self.assertIn("against AI attacks", use)
        self.assertIn("prefill_questions.py write", use)
        build = script("prefill_questions.py", "menu", str(self.run_dir("build"))).stdout
        self.assertIn("Do you know what data goes into the AI you use and build?", build)
        self.assertIn("used or released, AI you build included?", build)
        for kind in ("none", "unsure"):
            with self.subTest(kind):
                run = self.run_dir(kind)
                menu = script("prefill_questions.py", "menu", str(run)).stdout
                self.assertIn("Do you know what data staff could put into AI tools?", menu)
                self.assertIn("Approved, silent on AI tools", menu)
                self.assertNotIn("against AI attacks", menu)
                self.assertEqual(script("prefill_questions.py", "write", str(run), *ANSWERS).returncode, 0)
                saved = json.loads((run / "prefill_answers_Test_Co.json").read_text())
                self.assertEqual(saved["asked_as"], "no_ai")

    def test_a_wrong_number_or_an_existing_file_writes_nothing(self):
        run = self.run_dir("use")
        p = script("prefill_questions.py", "write", str(run), "--policy", "5", *ANSWERS[2:])
        self.assertEqual(p.returncode, 1)
        self.assertIn("not a number on the menu", p.stdout + p.stderr)
        self.assertFalse((run / "prefill_answers_Test_Co.json").exists())
        self.assertEqual(script("prefill_questions.py", "write", str(run), *ANSWERS).returncode, 0)
        self.assertEqual(script("prefill_questions.py", "write", str(run), *ANSWERS).returncode, 1)
        self.assertEqual(script("prefill_questions.py", "write", str(run), *ANSWERS, "--replace").returncode, 0)

    def test_a_run_without_an_intake_is_refused(self):
        p = script("prefill_questions.py", "menu", self.tmp.name)
        self.assertEqual(p.returncode, 1)
        self.assertIn("Run scripts/intake.py first", p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
