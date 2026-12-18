"""check_answers.py on a small workbook of its own (intake.py, hand-written rows, write_questionnaire.py), filled in
the test: each problem, a prompt left in place, a complete row, the per-team note, and a workbook from another run."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
HOW, EVIDENCE = "How you do it (process)", "Evidence (document / record)"
FILL = {  # row: (Status, How, Evidence)
    "GV.OC-01": ("3 Done with records", "Board reviews yearly", "Minutes 2026"),         # complete
    "GV.PO-01": (None, None, None),                                                      # not answered
    "PR.AA-05": ("2 Written down", "In brief: how access is reviewed.", None),           # prompt only
    "PR.AA-06": ("4 Measured and improved", "Badges, logged", None),                     # no evidence
    "DE.AE-02": ("Not applicable", None, None),                                          # no reason
    "RC.RP-01": ("done", "x", None),                                                     # invalid Status
}


def script(name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True,
                          text=True)


class CheckAnswers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = script("intake.py", "write", "--org", "Mini", "--sector", "1", "--certs", "2", "--data-sensitivity", "2",
                   "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--regulated-check", "1", "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-09",
                   "--runs-dir", tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.run_dir = Path(tmp.name) / "Mini_2026-12-09"
        self.book = self.run_dir / "questionnaire_Mini.xlsx"
        rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?", "bullets": [],
                 "show": ""} for r in FILL]
        (self.run_dir / "csf_rows.json").write_text(json.dumps(rows), encoding="utf-8")
        p = script("write_questionnaire.py", self.run_dir / "csf_rows.json", self.book)
        self.assertEqual(p.returncode, 0, p.stderr)
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        for n in range(3, ws.max_row + 1):
            values = FILL.get(ws.cell(n, cols["Subcategory"]).value)
            if values:
                for header, v in zip(("Status", HOW, EVIDENCE), values):
                    ws.cell(n, cols[header], value=v)
        wb.save(self.book)

    def test_problems_per_team(self):
        before = self.book.read_bytes()
        p = script("check_answers.py", self.run_dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("6 rows: 1 complete, 5 to follow up", p.stdout)
        self.assertEqual(self.book.read_bytes(), before)            # the workbook is not changed
        note = (self.run_dir / "follow_up.md").read_text(encoding="utf-8")
        lines = {line.split(": ", 1)[0].split()[-1]: line for line in note.splitlines() if line.startswith("- ")}
        self.assertNotIn("GV.OC-01", lines)
        self.assertIn("Not answered", lines["GV.PO-01"])
        self.assertIn("No process", lines["PR.AA-05"])
        self.assertIn("No evidence", lines["PR.AA-06"])
        self.assertIn("No reason", lines["DE.AE-02"])
        self.assertIn("(Status)", lines["RC.RP-01"])
        self.assertIn("## Security", note)                          # PR.AA: IT first; GV.PO: Security first
        self.assertNotIn("Board reviews", note)                     # never the answers
        self.assertIn("Not ready to score: 2 rows without a valid Status", p.stdout)
        self.assertFalse((self.run_dir / "filled_questionnaire_Mini.xlsx").exists())

    def test_ready_to_score(self):
        filled = self.run_dir / "filled_questionnaire_Mini.xlsx"
        filled.write_text("an old copy", encoding="utf-8")                            # removed when a Status is blank again
        script("check_answers.py", self.run_dir)
        self.assertFalse(filled.exists())
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        for n in range(3, ws.max_row + 1):
            if ws.cell(n, cols["Subcategory"]).value in ("GV.PO-01", "RC.RP-01"):
                ws.cell(n, cols["Status"], value="1 Done informally")
        wb.save(self.book)
        p = script("check_answers.py", self.run_dir)
        self.assertIn("Ready to score: filled_questionnaire_Mini.xlsx", p.stdout)   # other problems do not stop it
        self.assertEqual(filled.read_bytes(), self.book.read_bytes())

    def test_answer_below_prompt_counts(self):
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        for n in range(3, ws.max_row + 1):
            if ws.cell(n, cols["Subcategory"]).value == "PR.AA-05":
                ws.cell(n, cols[HOW], value="In brief: how access is reviewed.\nQuarterly review by IT")
                ws.cell(n, cols[EVIDENCE], value="Access review procedure v2")   # level 2 needs it too
        wb.save(self.book)
        script("check_answers.py", self.run_dir)
        self.assertNotIn("PR.AA-05", (self.run_dir / "follow_up.md").read_text(encoding="utf-8"))

    def test_other_run_or_missing(self):
        other = self.run_dir.parent / "Other_2026-12-09"
        other.mkdir()
        p = script("check_answers.py", other, "--xlsx", self.book)
        self.assertEqual(p.returncode, 1)
        self.assertFalse((other / "follow_up.md").exists())
        self.assertEqual(script("check_answers.py", other).returncode, 1)


if __name__ == "__main__":
    unittest.main()
