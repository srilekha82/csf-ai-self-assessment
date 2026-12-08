"""ai_inputs.py: the wording follows the role, the answers are saved as values, nothing is asked when AI in use is
none or unsure, and wrong numbers or an existing file write nothing. Each test makes its own run folder with
intake.py."""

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
ANSWERS = ["--policy", "3", "--accountability", "3", "--risk", "2", "--data-exposure", "4", "--security", "3"]


def script(name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name), *args], capture_output=True, text=True)


class AiInputs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_dir(self, kind: str) -> Path:
        p = script("intake.py", "write", "--org", "Test Co", "--sector", "1", "--certs", "1", "--data-sensitivity", "2",
                   "--business-criticality", "3",
                   *INTAKE[kind], "--ai-energy", "3", "--date", "2026-12-08", "--runs-dir", self.tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        return Path(self.tmp.name) / "Test_Co_2026-12-08"

    def test_answers_are_saved_as_values(self):
        run = self.run_dir("use")
        p = script("ai_inputs.py", "write", str(run), *ANSWERS)
        self.assertEqual(p.returncode, 0, p.stderr)
        saved = json.loads((run / "ai_inputs_Test_Co.json").read_text())
        self.assertEqual(saved, {"asked_as": "use", "answers": {"policy": "approved", "accountability": "named_owner",
                                                                "risk": "some",
                                                                "data_exposure": "regulated", "security": "tested"}})

    def test_the_wording_follows_the_role(self):
        use = script("ai_inputs.py", "menu", str(self.run_dir("use"))).stdout
        self.assertIn("What protects the AI you use?", use)
        self.assertIn("tested against AI attacks", use)
        self.assertIn("ai_inputs.py write", use)
        self.tmp.cleanup()
        self.tmp = tempfile.TemporaryDirectory()
        build = script("ai_inputs.py", "menu", str(self.run_dir("build"))).stdout
        self.assertIn("What protects the AI you use and build?", build)
        self.assertIn("before it is used, built or released?", build)
        self.assertIn("red-teamed against AI attacks", build)

    def test_nothing_is_asked_with_no_ai_or_unsure(self):
        for kind in ("none", "unsure"):
            with self.subTest(kind):
                run = self.run_dir(kind)
                p = script("ai_inputs.py", "menu", str(run))
                self.assertEqual(p.returncode, 0)
                self.assertIn("no AI inputs to answer", p.stdout)
                self.assertIn("nothing written", script("ai_inputs.py", "write", str(run), *ANSWERS).stdout)
                self.assertFalse((run / "ai_inputs_Test_Co.json").exists())
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()

    def test_a_wrong_number_or_an_existing_file_writes_nothing(self):
        run = self.run_dir("use")
        p = script("ai_inputs.py", "write", str(run), "--policy", "4", *ANSWERS[2:])
        self.assertEqual(p.returncode, 1)
        self.assertIn("not a number on the menu", p.stdout + p.stderr)
        self.assertFalse((run / "ai_inputs_Test_Co.json").exists())
        self.assertEqual(script("ai_inputs.py", "write", str(run), *ANSWERS).returncode, 0)
        self.assertEqual(script("ai_inputs.py", "write", str(run), *ANSWERS).returncode, 1)
        self.assertEqual(script("ai_inputs.py", "write", str(run), *ANSWERS, "--replace").returncode, 0)

    def test_a_run_without_an_intake_is_refused(self):
        p = script("ai_inputs.py", "menu", self.tmp.name)
        self.assertEqual(p.returncode, 1)
        self.assertIn("Run scripts/intake.py first", p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
