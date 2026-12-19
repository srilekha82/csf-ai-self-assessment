"""Smoke test of the command lines: every script starts, and the ones a run can use without PDFs, CSET or an agent do
their job end to end in a temp folder. The other unit tests call functions directly, so they miss a command line that
breaks at start-up (a wrong module name, a file read on import). Everything is written to temp folders."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
from config import run_file  # noqa: E402


def run(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=ROOT)


class CommandLines(unittest.TestCase):
    def test_every_script_starts(self):
        for path in sorted(SCRIPTS.glob("*.py")):
            with self.subTest(script=path.name):
                if '__name__ == "__main__"' in path.read_text(encoding="utf-8"):
                    r = run(path, "--help")
                    self.assertEqual(r.returncode, 0, r.stderr[-800:])
                    self.assertIn("usage", r.stdout.lower())
                else:   # imported only: it must import cleanly on its own
                    r = run("-c", f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import {path.stem}")
                    self.assertEqual(r.returncode, 0, r.stderr[-800:])

    def test_a_client_run_from_intake_to_workbook(self):
        runs = Path(tempfile.mkdtemp())
        r = run(SCRIPTS / "intake.py", "write", "--org", "Smoke", "--sector", "1", "--certs", "1",
                "--data-sensitivity", "2", "--business-criticality", "4", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--regulated-check", "1", "--ai-in-use", "1", "--ai-energy", "3",
                "--date", "2026-11-24", "--runs-dir", runs)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run_dir = runs / "Smoke_2026-11-24"
        csf = json.loads(run_file(run_dir, "csf_intake").read_text(encoding="utf-8"))
        self.assertEqual((csf["data_sensitivity"], csf["business_criticality"]), (["internal"], "days"))
        self.assertEqual(json.loads(run_file(run_dir, "ai_intake").read_text(encoding="utf-8"))["ai_energy"], "no")
        r = run(SCRIPTS / "priority_intake.py", run_dir)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run(SCRIPTS / "compute_scope.py", run_dir)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(json.loads((run_dir / "csf_scope.json").read_text(encoding="utf-8")))
        rows = run_file(run_dir, "csf_rows")
        rows.write_text(json.dumps([{"row_id": "GV.OC-01", "subcategories": ["GV.OC-01"], "function": "GV",
                                     "label": "Govern › Organizational Context", "question": "How is the mission used?",
                                     "bullets": [], "show": "e", "impact": ["process"], "question_type": "full_discovery",
                                     "confidence": "", "source": "s", "picked": []}]), encoding="utf-8")
        r = run(SCRIPTS / "write_questionnaire.py", rows, run_file(run_dir, "questionnaire"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(run_file(run_dir, "questionnaire").is_file())

    def test_the_csf_bank_build_and_its_check(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "cset_candidates.json").write_text(json.dumps({"cset_commit": "abc", "questions": {}, "mappings": [],
                                                              "csf2_set": {}}), encoding="utf-8")
        banks = tmp / "banks"
        r = run(SCRIPTS / "build_csf_bank.py", "--cache-dir", tmp, "--output-dir", banks)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run(SCRIPTS / "build_csf_bank.py", "--cache-dir", tmp, "--output-dir", banks, "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("identical", r.stdout)
        bank = next(banks.glob("question_bank_*.json"))
        bank.write_text(json.dumps(dict(json.loads(bank.read_text()), cset_commit="other")), encoding="utf-8")
        r = run(SCRIPTS / "build_csf_bank.py", "--cache-dir", tmp, "--output-dir", banks, "--check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("cset_commit", r.stdout)


if __name__ == "__main__":
    unittest.main()
