"""read_soa.py on the SoA shapes it reads: our template filled in, other Excel layouts (several sheets, tick columns),
CSV, Word tables; ids Excel stored as numbers, values it does not understand, and files it cannot read (no SoA
prefill, never a guess). Each test writes its own SoA into a temp folder; tests/fixtures/sample_soa.xlsx is a common
layout kept as a file."""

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
import read_soa as RS  # noqa: E402
from config import SOA_TEMPLATE  # noqa: E402


def run(soa: Path) -> tuple[int, dict | None, str, str]:
    """Runs read_soa.py on a new run folder; (exit code, soa_parsed.json or None, the note, output)."""
    run_dir = soa.parent / "run"
    run_dir.mkdir(exist_ok=True)
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "read_soa.py"), str(run_dir), str(soa)],
                       capture_output=True, text=True)
    parsed = run_dir / "soa_parsed.json"
    note = run_dir / "soa_read_note.md"
    return (p.returncode, json.loads(parsed.read_text(encoding="utf-8")) if parsed.is_file() else None,
            note.read_text(encoding="utf-8") if note.is_file() else "", p.stdout + p.stderr)


def other_layout(tmp: Path, header: list, rows: list, header_at: int = 1) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SoA 2026"
    for c, h in enumerate(header, 1):
        ws.cell(header_at, c, h)
    for r, values in enumerate(rows, header_at + 1):
        for c, v in enumerate(values, 1):
            ws.cell(r, c, v)
    path = tmp / "soa.xlsx"
    wb.save(path)
    return path


class ReadSoa(unittest.TestCase):
    def test_our_template_rows_filled_in_are_read(self):
        tmp = Path(tempfile.mkdtemp())
        wb = openpyxl.load_workbook(SOA_TEMPLATE)
        ws = wb.active
        filled = {"A.5.15": ["Yes", "Access risk", "Partial", "Role-based access", "IT Ops", "Access policy"],
                  "A.7.5": ["No", "No own premises", None, None, None, None]}
        for row in ws.iter_rows(min_row=3):
            for c, v in zip(row[1:], filled.get(row[0].value, [])):
                c.value = v
        wb.save(tmp / "soa.xlsx")
        code, parsed, note, out = run(tmp / "soa.xlsx")
        self.assertEqual(code, 0, out)
        self.assertEqual(parsed["layout"], "our SoA template")
        got = {e["control_id"]: e for e in parsed["controls"]}
        self.assertEqual(sorted(got), ["Annex A Controls: 5.15", "Annex A Controls: 7.5"])   # blank rows are not read
        self.assertEqual({k: got["Annex A Controls: 5.15"][k] for k in ("applicable", "status", "how", "owner", "evidence")},
                         {"applicable": True, "status": "Partial", "how": "Role-based access", "owner": "IT Ops",
                          "evidence": "Access policy"})
        self.assertEqual((got["Annex A Controls: 7.5"]["applicable"], got["Annex A Controls: 7.5"]["reason"]),
                         (False, "No own premises"))
        self.assertIn("Controls read: 2", note)
        self.assertTrue((tmp / "run" / "inputs" / "soa_original.xlsx").is_file())

    def test_another_layout_is_read_by_its_column_names(self):
        tmp = Path(tempfile.mkdtemp())
        soa = other_layout(tmp, ["Ref", "Control name", "Applicability", "Justification", "Status", "Control Owner"],
                           [["5.10 Acceptable use of information", "x", "Included", "Policy", "In place", "HR"],
                            ["A8.1", "x", "Excluded", "No endpoints", None, None],
                            ["8.12", "x", "Yes", None, "Sort of", "IT"]], header_at=3)
        code, parsed, note, out = run(soa)
        self.assertEqual(code, 0, out)
        got = {e["control_id"].split(": ")[1]: e for e in parsed["controls"]}
        self.assertEqual((got["5.10"]["applicable"], got["5.10"]["status"], got["5.10"]["owner"]), (True, "Implemented", "HR"))
        self.assertEqual((got["8.1"]["applicable"], got["8.1"]["reason"]), (False, "No endpoints"))
        self.assertEqual((got["8.12"]["status"], got["8.12"]["status_raw"]), (None, "Sort of"))   # never a guess
        self.assertIn("status 'Sort of'", note)

    def test_an_id_excel_stored_as_a_number_is_skipped_when_two_controls_fit(self):
        tmp = Path(tempfile.mkdtemp())
        soa = other_layout(tmp, ["Control", "Applicable"], [[5.1, "Yes"], [5.15, "Yes"], [9.9, "Yes"], ["5.15", "No"]])
        code, parsed, note, out = run(soa)
        self.assertEqual(code, 0, out)
        self.assertEqual([e["control_id"] for e in parsed["controls"]], ["Annex A Controls: 5.15"])
        self.assertIn("could be 5.1 or 5.10", note)
        self.assertIn("not an ISO 27001:2022 control", note)
        self.assertIn("listed twice", note)

    def test_an_unclear_layout_or_a_pdf_gives_no_prefill(self):
        tmp = Path(tempfile.mkdtemp())
        soa = other_layout(tmp, ["Item", "Comment"], [["5.1", "fine"]])
        (tmp / "run").mkdir()
        (tmp / "run" / "soa_parsed.json").write_text("{}", encoding="utf-8")             # an earlier read must not prefill this run
        code, parsed, note, _ = run(soa)
        self.assertEqual((code, parsed), (0, None))
        self.assertIn("Not read: no SoA prefill", note)
        (tmp / "soa.pdf").write_text("x", encoding="utf-8")
        code, parsed, note, _ = run(tmp / "soa.pdf")
        self.assertEqual((code, parsed), (0, None))
        self.assertIn(".pdf is not read", note)

    def test_the_sample_soa_in_another_layout_is_read(self):
        # tests/fixtures/sample_soa.xlsx: a common SoA layout ("Control ID", "Applicable", "Exclusion Reason",
        # "Implementation Status"), not our template
        tmp = Path(tempfile.mkdtemp())
        soa = tmp / "sample_soa.xlsx"
        soa.write_bytes((ROOT / "tests" / "fixtures" / "sample_soa.xlsx").read_bytes())
        code, parsed, note, out = run(soa)
        self.assertEqual(code, 0, out)
        self.assertTrue(parsed["layout"].startswith("sheet 'Statement of Applicability', header row 1"))
        got = {e["control_id"].split(": ")[1]: e for e in parsed["controls"]}
        self.assertEqual((got["5.1"]["applicable"], got["5.1"]["status"]), (True, "Implemented"))
        self.assertEqual((got["5.2"]["applicable"], got["5.2"]["reason"]), (False, "Not Relevant"))
        self.assertIn("Controls read: 12", note)

    def test_control_ids(self):
        annex, clauses = set(RS.annex_a_ids()), RS.clause_ids()
        self.assertEqual(len(annex), 93)
        for raw, want in {"A.5.10": "Annex A Controls: 5.10", "a 8.1": "Annex A Controls: 8.1",
                          "5.37": "Annex A Controls: 5.37", "6.1.3": "Mandatory Clause: 6.1.3",
                          "A.18.1": None, "5.38": None, "9.9": None}.items():
            self.assertEqual(RS.control_id(raw, annex, clauses), want, raw)
        self.assertEqual(RS.read_id("5.10 Acceptable use of information", annex, clauses), ("Annex A Controls: 5.10", ""))
        self.assertEqual(RS.read_id(6.1, annex, clauses), ("Annex A Controls: 6.1", ""))       # 6.10 does not exist

    def test_tick_columns_and_several_sheets(self):
        # an X under Excluded / Planned / Partially implemented sets the value; controls split over two sheets
        tmp = Path(tempfile.mkdtemp())
        wb = openpyxl.Workbook()
        a = wb.active
        a.title = "Organisational"
        for row in (["Control", "Included", "Excluded", "Implemented", "Planned"],
                    ["A.5.1", "X", None, "X", None], ["A.5.7", None, "X", None, None], ["A.5.23", "X", None, None, "X"]):
            a.append(row)
        b = wb.create_sheet("Technological")
        for row in (["Control", "Applicable", "Partially implemented"], ["8.12", "Yes", "x"]):
            b.append(row)
        wb.save(tmp / "soa.xlsx")
        code, parsed, note, out = run(tmp / "soa.xlsx")
        self.assertEqual(code, 0, out)
        got = {e["control_id"].split(": ")[1]: (e["applicable"], e["status"]) for e in parsed["controls"]}
        self.assertEqual(got, {"5.1": (True, "Implemented"), "5.7": (False, None), "5.23": (True, "Planned"),
                               "8.12": (True, "Partial")})
        self.assertIn("sheet 'Technological'", note)

    def test_a_csv_soa(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "soa.csv").write_text("Control ID;Applicable;Justification;Status;Owner\n"
                                     "A.5.15;Yes;Access risk;Partially implemented;IT\n8.1;No;No endpoints;;\n", encoding="utf-8")
        code, parsed, _, out = run(tmp / "soa.csv")
        self.assertEqual(code, 0, out)
        got = {e["control_id"].split(": ")[1]: e for e in parsed["controls"]}
        self.assertEqual((got["5.15"]["status"], got["5.15"]["owner"]), ("Partial", "IT"))
        self.assertEqual((got["8.1"]["applicable"], got["8.1"]["reason"]), (False, "No endpoints"))

    def test_a_word_soa_with_a_table(self):
        import docx
        tmp = Path(tempfile.mkdtemp())
        d = docx.Document()
        d.add_paragraph("Statement of Applicability, version 4")
        d.add_table(rows=1, cols=2).rows[0].cells[0].text = "Approved by"         # a table that is not the SoA
        t = d.add_table(rows=3, cols=4)
        for r, values in enumerate([["Annex A control", "Applicable", "Implementation status", "Evidence"],
                                    ["5.1 Policies for information security", "Yes", "Implemented", "ISMS policy"],
                                    ["7.5 Protecting against physical threats", "No", "", ""]]):
            for c, v in enumerate(values):
                t.rows[r].cells[c].text = v
        d.save(tmp / "soa.docx")
        code, parsed, note, out = run(tmp / "soa.docx")
        self.assertEqual(code, 0, out)
        got = {e["control_id"].split(": ")[1]: e for e in parsed["controls"]}
        self.assertEqual((got["5.1"]["status"], got["5.1"]["evidence"]), ("Implemented", "ISMS policy"))
        self.assertEqual(got["7.5"]["applicable"], False)
        self.assertIn("Word table 2", note)

    def test_a_missing_file_stops_and_is_audited(self):
        tmp = Path(tempfile.mkdtemp())
        code, *_ = run(tmp / "nothing.xlsx")
        self.assertEqual(code, 1)
        log = [json.loads(x) for x in (tmp / "run" / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(e["step"], e["status"]) for e in log], [("read_soa", "error")])


if __name__ == "__main__":
    unittest.main()
