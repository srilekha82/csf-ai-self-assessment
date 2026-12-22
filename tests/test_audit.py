"""audit.py keeps the latest: one line per step in a maintenance log, one record of each kind; a client run's log keeps
every line."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import audit  # noqa: E402


class KeepsTheLatest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        patch = mock.patch.object(audit, "KEEP_LATEST_UNDER", self.tmp / "data")
        patch.start()
        self.addCleanup(patch.stop)

    def log(self, folder: str) -> list:
        path = audit.log_in(self.tmp / folder)
        for step, detail in (("a", "1"), ("b", "2"), ("a", '3 "step": "b"')):
            audit.begin(path, step).finish(detail=detail)
        return [(x["step"], x["detail"][0]) for x in map(json.loads, path.read_text(encoding="utf-8").splitlines())]

    def test_a_maintenance_log_keeps_one_line_per_step(self):
        self.assertEqual(self.log("data/build"), [("b", "2"), ("a", "3")])

    def test_a_client_run_s_log_keeps_every_line(self):
        self.assertEqual(self.log("runs/Acme"), [("a", "1"), ("b", "2"), ("a", "3")])

    def test_a_record_replaces_the_one_before(self):
        for n in (1, 2):
            path = audit.latest_record(self.tmp / "log", "rows", {"n": n})
        self.assertEqual([p.name for p in (self.tmp / "log").iterdir()], ["rows.json"])
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"n": 2})


if __name__ == "__main__":
    unittest.main()
