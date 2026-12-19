"""check_answers.py on a small workbook of its own (intake.py, hand-written rows, write_questionnaire.py), filled in
the test: each problem, a category row with its quick lines (blank, lower, raised), a complete row, text in
Evidence that does not count, the per-team note, and a workbook from another run."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import answers as A  # noqa: E402
from config import QUESTIONNAIRE_LAYOUT as L  # noqa: E402  (the frozen copy: frozen_rules)

S = {int(v[0]) if v[0].isdigit() else v: v for v in L["status_values"]}   # 0..4 and Not applicable
HEADS = ("Status", "What you do", "Done by", "How often", "Who does it (team)", "Evidence (document IDs)", "Note")
STAFF, YEARLY, NONE = L["done_by"]["staff"], L["how_often"]["yearly"], L["how_often"]["none"]
FILL = {  # row: (Status, What you do, Done by, How often, Who, Evidence, Note)
    "GV.OC-01": (S[3], "All", STAFF, YEARLY, "Board", "D01, R12", None),            # complete
    "GV.PO-01": (None,) * 7,                                                        # not answered
    "PR.AA-05": (S[2], "99", None, None, None, "D04", None),                        # no process, a bad point
    "PR.AA-06": (S[3], "1", STAFF, NONE, "IT", "D04", None),                        # no record, no set schedule
    "ID.AM-01": (S[2], "1", STAFF, YEARLY, None, "D05", None),                      # a document marked No
    "DE.AE-02": (S["Not applicable"], None, None, None, None, None, None),          # no reason
    "RC.RP-01": ("done", None, None, None, None, None, None),                       # invalid Status
    "PR.DS overall": (S[2], None, STAFF, "Monthly", None, "D99", None),             # an ID not on the sheet
    "PR.DS-01": (None,) * 7,                                                        # a blank quick line: fine
    "PR.DS-02": (S[3], None, None, None, None, None, None),                         # raised, nothing of its own
    "PR.DS-10": (S[1], None, None, None, None, None, None),                         # lower: needs nothing
}
PRIORITY = {"PR.DS-01": "Medium", "PR.DS-02": "Low", "PR.DS-10": "Medium"}           # the rest High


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
        ids = [r for r in FILL if "overall" not in r]
        rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?", "bullets": [],
                 "show": ""} for r in ids]
        (self.run_dir / "csf_rows.json").write_text(json.dumps(rows), encoding="utf-8")
        (self.run_dir / "priority_intake.json").write_text(json.dumps({"intake": {}, "outcomes": {
            r: {"priority": PRIORITY.get(r, "High"), "target": 3, "line": "why"} for r in ids}}), encoding="utf-8")
        p = script("write_questionnaire.py", self.run_dir / "csf_rows.json", self.book)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.fill(FILL, {"D01": "Yes", "R12": "Yes", "D04": "Partly", "D05": "No"})

    def fill(self, values: dict, have: dict | None = None):
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        for n in range(3, ws.max_row + 1):
            row = values.get(ws.cell(n, cols["Subcategory"]).value)
            if row:
                for header, v in zip(HEADS, row):
                    ws.cell(n, cols[header], value=v)
        docs = wb["Documents"]
        for n in range(3, docs.max_row + 1):
            if docs.cell(n, 1).value in (have or {}):
                docs.cell(n, 4, value=have[docs.cell(n, 1).value])
        wb.save(self.book)

    def lines(self) -> dict:
        note = (self.run_dir / "follow_up.md").read_text(encoding="utf-8")
        return {line[2:].split(": ", 1)[0].split(" ", 1)[1]: line for line in note.splitlines() if line.startswith("- ")}

    def test_problems_per_team(self):
        before = self.book.read_bytes()
        p = script("check_answers.py", self.run_dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("11 rows: 3 complete, 8 to follow up", p.stdout)
        self.assertEqual(self.book.read_bytes(), before)            # the workbook is not changed
        lines = self.lines()
        for rid in ("GV.OC-01", "PR.DS-01", "PR.DS-10"):
            self.assertNotIn(rid, lines)
        self.assertIn("Not answered", lines["GV.PO-01"])
        self.assertIn("No process", lines["PR.AA-05"])
        self.assertIn("What you do: 99 is not a point", lines["PR.AA-05"])
        self.assertIn("No record", lines["PR.AA-06"])
        self.assertIn("No set schedule", lines["PR.AA-06"])
        self.assertIn("D05 marked No", lines["ID.AM-01"])
        self.assertIn("No document", lines["ID.AM-01"])            # the only document is not held
        self.assertIn("No reason", lines["DE.AE-02"])
        self.assertIn("(Status)", lines["RC.RP-01"])
        self.assertIn("D99 not on the Documents sheet", lines["PR.DS overall"])
        self.assertTrue(lines["PR.DS-02"].split(": ", 1)[1].startswith("Marked higher than its category"))
        self.assertIn("## Security", note := (self.run_dir / "follow_up.md").read_text(encoding="utf-8"))
        self.assertNotIn("Board", note)                             # never the answers
        self.assertIn("Not ready to score: 2 rows without a valid Status", p.stdout)
        self.assertFalse((self.run_dir / "filled_questionnaire_Mini.xlsx").exists())

    def test_a_quick_line_under_a_category_is_fine(self):
        self.fill({"PR.DS overall": (S[3], None, STAFF, "Monthly", "IT", "D01, R12", None),
                   "PR.DS-02": (S[3], None, None, None, None, None, None)})                          # same: inherits
        script("check_answers.py", self.run_dir)
        lines = self.lines()
        self.assertNotIn("PR.DS overall", lines)
        self.assertNotIn("PR.DS-02", lines)

    def test_text_in_evidence_does_not_count_and_says_to_add_a_document(self):
        self.fill({"PR.DS overall": (S[3], None, STAFF, "Monthly", "IT", "Our backup log", None)})   # text only
        script("check_answers.py", self.run_dir)
        line = self.lines()["PR.DS overall"]
        self.assertIn("No document", line)
        self.assertIn("only Document IDs count", line)

    def effective_cells(self) -> dict:
        wb = openpyxl.load_workbook(self.book)
        return {line["id"]: A.effective(line, A.rules()) for line in A.read_lines(wb, "CSF Questionnaire")}

    def test_sorting_the_sheet_keeps_each_quick_line_with_its_category(self):
        before = self.effective_cells()
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        rows = [[c.value for c in r] for r in ws.iter_rows(min_row=3)]
        for n, values in enumerate(reversed(rows), 3):                  # every row upside down
            for c, v in enumerate(values, 1):
                ws.cell(n, c).value = v                                 # (value=None would leave the cell as it was)
        wb.save(self.book)
        self.assertEqual(self.effective_cells(), before)
        self.assertEqual(before["PR.DS-01"][1], "with_category")       # a blank quick line still takes PR.DS overall's

    def test_a_blank_row_kind_is_reported_and_stops_scoring(self):
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        for n in range(3, ws.max_row + 1):
            if ws.cell(n, cols["Subcategory"]).value == "GV.OC-01":
                ws.cell(n, cols[L["columns"]["kind"]]).value = None
        wb.save(self.book)
        p = script("check_answers.py", self.run_dir)
        self.assertIn("Row kind", self.lines()["GV.OC-01"])
        self.assertIn("Not ready to score", p.stdout)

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
                ws.cell(n, cols["Status"], value=S[1])
        wb.save(self.book)
        p = script("check_answers.py", self.run_dir)
        self.assertIn("Ready to score: filled_questionnaire_Mini.xlsx", p.stdout)   # other problems do not stop it
        self.assertEqual(filled.read_bytes(), self.book.read_bytes())

    def test_other_run_or_missing(self):
        other = self.run_dir.parent / "Other_2026-12-09"
        other.mkdir()
        p = script("check_answers.py", other, "--xlsx", self.book)
        self.assertEqual(p.returncode, 1)
        self.assertFalse((other / "follow_up.md").exists())
        self.assertEqual(script("check_answers.py", other).returncode, 1)


if __name__ == "__main__":
    unittest.main()
