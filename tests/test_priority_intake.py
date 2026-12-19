"""Run: .venv/bin/python -m unittest discover -s tests -v

priority_intake.py on the sample run's intake (tests/fixtures/sample_run/), with the frozen rules: it writes every
outcome's priority, target and simple line from the intake alone; a second run keeps the file; a changed intake writes
it again; a missing intake is refused."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import priority  # noqa: E402
import priority_intake  # noqa: E402

SAMPLE = ROOT / "tests" / "fixtures" / "sample_run"
RULES = SAMPLE / "rules"
RUN = "Sample_2026-12-09"


class PriorityIntake(unittest.TestCase):
    def setUp(self):
        priority.SCORING_RULES, priority.PROFILE_WORDING = RULES / "scoring_rules.json", RULES / "profile_sheets.json"
        priority.EXPOSURE_RULES = RULES / "exposure_rules.json"
        priority.CATEGORY_PROFILES = {"csf": RULES / "csf_category_profiles.json",
                                      "ai_rmf": RULES / "ai_category_profiles.json"}
        self.tmp = Path(tempfile.mkdtemp())
        self.run_dir = self.tmp / RUN
        self.run_dir.mkdir()
        for f in (SAMPLE / RUN).glob("*_intake_*.json"):
            shutil.copy(f, self.run_dir)
        self.out = self.run_dir / "priority_intake.json"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_it(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            priority_intake.main([str(self.run_dir)])
        return buf.getvalue()

    def test_every_outcome_from_the_intake_alone(self):
        self.run_it()
        outcomes = json.loads(self.out.read_text(encoding="utf-8"))["outcomes"]
        self.assertEqual(outcomes["PR.AA-05"]["priority"], "High")    # as SAMPLE_PRIORITIES in test_score.py
        self.assertEqual(outcomes["GOVERN 1.3"]["priority"], "Medium")
        self.assertIn("GOVERN 1.6", outcomes)
        self.assertNotIn("ID.BE-01", outcomes)                          # withdrawn in CSF 2.0
        self.assertTrue(all(set(o) == {"priority", "target", "line"} and o["line"] for o in outcomes.values()))

    def test_written_once_unless_the_intake_changes(self):
        self.run_it()
        first = self.out.read_text(encoding="utf-8")
        self.out.write_text(first.replace('"High"', '"Low"'), encoding="utf-8")   # as if a rule changed since
        self.assertIn("kept", self.run_it())
        self.assertNotEqual(self.out.read_text(encoding="utf-8"), first)
        intake = next(self.run_dir.glob("csf_intake_*.json"))
        data = json.loads(intake.read_text(encoding="utf-8"))
        intake.write_text(json.dumps({**data, "note": "redone"}), encoding="utf-8")
        self.assertIn("the intake changed", self.run_it())
        self.assertEqual(json.loads(self.out.read_text(encoding="utf-8"))["outcomes"], json.loads(first)["outcomes"])

    def test_no_intake_is_refused(self):
        next(self.run_dir.glob("ai_intake_*.json")).unlink()
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            priority_intake.main([str(self.run_dir)])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
