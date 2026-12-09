"""check_answers.py given copies (merge_answers.py) on a small workbook of its own (intake.py, hand-written rows, write_questionnaire.py) and two
copies filled in the test: a cell one copy changed, the same change in both, a conflict, the original unchanged, and a
copy from another run."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
ROWS = ["GV.OC-01", "PR.AA-05", "DE.AE-02"]


def script(name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True,
                          text=True)


def fill(path: Path, values: dict) -> None:
    """values: {(row id, column): value} on the CSF sheet."""
    wb = openpyxl.load_workbook(path)
    ws = wb["CSF Questionnaire"]
    cols = {c.value: c.column for c in ws[2] if c.value}
    for n in range(3, ws.max_row + 1):
        for (rid, col), v in values.items():
            if ws.cell(n, cols["Subcategory"]).value == rid:
                ws.cell(n, cols[col], value=v)
    wb.save(path)


def read(path: Path) -> dict:
    ws = openpyxl.load_workbook(path)["CSF Questionnaire"]
    cols = [c.value for c in ws[2]]
    return {r[0]: dict(zip(cols, r)) for r in ws.iter_rows(min_row=3, values_only=True) if r[0]}


class MergeAnswers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = script("intake.py", "write", "--org", "Mini", "--sector", "1", "--certs", "2", "--data-sensitivity", "2",
                   "--business-criticality", "3", "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-09",
                   "--runs-dir", tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.run_dir = Path(tmp.name) / "Mini_2026-12-09"
        self.book = self.run_dir / "questionnaire_Mini.xlsx"
        rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?", "bullets": [],
                 "show": ""} for r in ROWS]
        (self.run_dir / "csf_rows.json").write_text(json.dumps(rows))
        self.assertEqual(script("write_questionnaire.py", self.run_dir / "csf_rows.json", self.book).returncode, 0)
        fill(self.book, {("PR.AA-05", "How you do it (process)"): "In brief: how access is reviewed."})
        self.it, self.risk = Path(tmp.name) / "it.xlsx", Path(tmp.name) / "risk.xlsx"
        shutil.copy(self.book, self.it)
        shutil.copy(self.book, self.risk)

    def test_merge(self):
        sent = self.book.read_bytes()
        fill(self.it, {("PR.AA-05", "Status"): "3 Done with records",
                       ("PR.AA-05", "How you do it (process)"): "Quarterly review",
                       ("GV.OC-01", "Status"): "2 Written down", ("DE.AE-02", "Status"): "Not applicable"})
        fill(self.risk, {("GV.OC-01", "Status"): "3 Done with records", ("DE.AE-02", "Status"): "Not applicable"})
        p = script("check_answers.py", self.run_dir, self.it, self.risk)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("2 copies: 3 cells taken, 1 conflicts", p.stdout)
        self.assertIn("[check_answers] 3 rows: 0 complete, 3 to follow up (1 not answered", p.stdout)   # merged, then checked
        self.assertEqual(self.book.read_bytes(), sent)                       # the original is not changed
        rows = read(self.run_dir / "questionnaire_Mini_merged.xlsx")
        self.assertEqual(rows["PR.AA-05"]["Status"], "3 Done with records")  # one copy changed it
        self.assertEqual(rows["PR.AA-05"]["How you do it (process)"], "Quarterly review")
        self.assertEqual(rows["DE.AE-02"]["Status"], "Not applicable")       # both, the same value
        self.assertIsNone(rows["GV.OC-01"]["Status"])                        # conflict: kept as sent
        note = (self.run_dir / "merge_note.md").read_text()
        self.assertIn("CSF GV.OC-01, Status: it.xlsx, risk.xlsx", note)
        self.assertNotIn("Written down", note)                               # never the answers

    def test_copy_from_another_run(self):
        wb = openpyxl.load_workbook(self.risk)
        for row in wb["Run"].iter_rows():
            if row[0].value == "run_folder":
                row[1].value = "Other_2026-12-09"
        wb.save(self.risk)
        p = script("check_answers.py", self.run_dir, self.it, self.risk)
        self.assertEqual(p.returncode, 1)
        self.assertFalse((self.run_dir / "follow_up.md").exists())
        self.assertFalse((self.run_dir / "questionnaire_Mini_merged.xlsx").exists())


if __name__ == "__main__":
    unittest.main()
