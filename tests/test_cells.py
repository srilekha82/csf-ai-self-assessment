"""cells.py: a cell as text, the run a workbook names, and text never stored as a formula (checked in the saved
file)."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cells  # noqa: E402


class Cells(unittest.TestCase):
    def test_text(self):
        self.assertEqual([cells.text(v) for v in (None, "  a ", 3)], ["", "a", "3"])

    def test_run_folder(self):
        wb = openpyxl.Workbook()
        self.assertIsNone(cells.run_folder(wb, "Run"))                 # no Run sheet
        ws = wb.create_sheet("Run")
        ws["A1"] = "only one column"                                   # a short row does not break it
        self.assertIsNone(cells.run_folder(wb, "Run"))
        ws.append(["run_folder", "Acme_2026-12-10"])
        self.assertEqual(cells.run_folder(wb, "Run"), "Acme_2026-12-10")

    def test_text_starting_with_equals_stays_text(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        cells.put_text(ws["A1"], '=HYPERLINK("http://example.invalid","click")')
        cells.put_text(ws["A2"], "plain")
        cells.put_text(ws["A3"], "")
        path = Path(tempfile.mkdtemp()) / "t.xlsx"
        wb.save(path)
        ws = openpyxl.load_workbook(path).active
        self.assertEqual((ws["A1"].data_type, ws["A1"].value), ("s", '=HYPERLINK("http://example.invalid","click")'))
        self.assertEqual((ws["A2"].value, ws["A3"].value), ("plain", None))


if __name__ == "__main__":
    unittest.main()
