"""prefill.py on a small workbook of its own (intake.py, hand-written rows, write_questionnaire.py) and a hand-written
SoA reading (soa_parsed.json): what goes in the Note, Who and Evidence (the SoA's documents by their ID on the
Documents sheet), the order (gaps first, the implemented controls on one line), which rows (full and category rows; not
quick lines or short rows), not applicable and clause-only rows, shading, Status untouched, text never overwritten,
and no SoA or no workbook."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
PRIORITY = {"PR.AA-05": "High", "PR.AA-06": "High", "GV.OC-01": "High", "DE.AE-02": "High",
            "PR.AA-01": "Medium", "PR.AA-02": "Low", "PR.AA-03": "Medium",   # a category row and three quick lines
            "GV.PO-01": "Low"}                                                # a short row
ROWS = list(PRIORITY)
NOTE, WHO, EVIDENCE = "Note", "Who does it (team)", "Evidence (document IDs)"


def control(cid, applicable=True, status="Implemented", how=None, owner=None, evidence=None, reason=None, raw=None):
    return {"control_id": f"Annex A Controls: {cid}", "where": "test", "control_raw": f"A.{cid}",
            "applicable": applicable, "applicable_raw": raw if applicable is None else ("Yes" if applicable else "No"),
            "status": status, "status_raw": raw if status is None else status, "reason": reason, "how": how,
            "owner": owner, "evidence": evidence}


SOA = [control("5.1", how="Policy approved by the board", owner="CISO", evidence="ISMS-POL-01"),
       control("5.15", status="Partial", how="Role-based access; SaaS not yet", owner="IT, HR",
               evidence="Access standard"),
       control("5.18", status=None, raw="mostly", owner="HR"),
       control("7.4", applicable=False, status=None, reason="No premises")]


def script(name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True,
                          text=True)


class Prefill(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = script("intake.py", "write", "--org", "Mini", "--sector", "1", "--certs", "2", "--data-sensitivity", "2",
                   "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--regulated-check", "1", "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-08",
                   "--runs-dir", tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.run_dir = Path(tmp.name) / "Mini_2026-12-08"
        self.book = self.run_dir / "questionnaire_Mini.xlsx"
        rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?", "bullets": [],
                 "show": ""} for r in ROWS]
        (self.run_dir / "csf_rows.json").write_text(json.dumps(rows), encoding="utf-8")
        (self.run_dir / "priority_intake.json").write_text(json.dumps({"intake": {}, "outcomes": {
            sid: {"priority": p, "target": 3, "line": "why"} for sid, p in PRIORITY.items()}}), encoding="utf-8")
        p = script("write_questionnaire.py", self.run_dir / "csf_rows.json", self.book)
        self.assertEqual(p.returncode, 0, p.stderr)

    def soa(self, controls=SOA):
        (self.run_dir / "soa_parsed.json").write_text(json.dumps({"source": "soa.xlsx", "layout": "test",
                                                                  "controls": controls}), encoding="utf-8")

    def cells(self) -> dict:
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        return {ws.cell(n, 1).value: {h: ws.cell(n, cols[h]) for h in ("Status", NOTE, WHO, EVIDENCE)}
                for n in range(3, ws.max_row + 1)}

    def documents(self) -> list[tuple]:
        ws = openpyxl.load_workbook(self.book)["Documents"]
        return [tuple(c.value for c in r) for r in ws.iter_rows(min_row=3) if str(r[0].value).startswith("Y")]

    def readme(self) -> str:
        ws = openpyxl.load_workbook(self.book)["Read me"]
        return "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)

    def test_a_row_gets_its_controls_gaps_first_with_owners_and_evidence(self):
        self.soa()
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        row = self.cells()["PR.AA-05"]
        self.assertEqual(row[NOTE].value.splitlines(), ["A.5.18 (status not clear in your SoA: mostly)",
                                                        "A.5.15 (Partial): Role-based access; SaaS not yet",
                                                        "A.5.1 (Implemented)"])
        self.assertEqual(row[WHO].value, "HR, IT, CISO")
        self.assertEqual(row[EVIDENCE].value, "Y01, Y02")                 # the SoA's documents, by ID
        self.assertEqual(self.documents(), [("Y01", None, None, "Yes", "Access standard"),   # Kind for the person
                                            ("Y02", None, None, "Yes", "ISMS-POL-01")])
        for h in (NOTE, WHO, EVIDENCE):
            self.assertEqual(row[h].fill.fgColor.rgb, "00DDEBF7")
        self.assertIsNone(row["Status"].value)
        self.assertNotEqual(row["Status"].fill.fgColor.rgb, "00DDEBF7")

    def test_the_implemented_controls_share_one_line_after_the_gaps(self):
        self.soa([SOA[0], control("5.15", how="Role-based access", owner="IT"), *SOA[2:]])
        script("prefill.py", self.run_dir)
        row = self.cells()["PR.AA-05"]
        self.assertEqual(row[NOTE].value.splitlines(), ["A.5.18 (status not clear in your SoA: mostly)",
                                                        "A.5.1, A.5.15 (Implemented)"])
        self.assertEqual(row[WHO].value, "HR, CISO, IT")

    def test_not_applicable_clause_only_and_unmapped_rows(self):
        clause = {**control("5.1"), "control_id": "Mandatory Clause: 4.1", "control_raw": "4.1"}   # SoAs may list one
        self.soa(SOA + [clause])
        script("prefill.py", self.run_dir)
        rows = self.cells()
        self.assertEqual(rows["PR.AA-06"][NOTE].value, "A.7.4 (not applicable): No premises")
        self.assertIsNone(rows["PR.AA-06"][WHO].value)
        self.assertIn("clauses 4 to 10", rows["GV.OC-01"][NOTE].value)
        self.assertTrue(all(c.value is None for c in rows["DE.AE-02"].values()))
        note = (self.run_dir / "prefill_note.md").read_text(encoding="utf-8")
        self.assertIn("- PR.AA-05: Note, Who, Evidence (from SoA A.5.18, A.5.15, A.5.1)", note)
        self.assertIn("- GV.OC-01: Note (from SoA: clauses 4 to 10 only)", note)

    def test_a_category_row_gets_its_quick_lines_controls_and_they_get_nothing(self):
        self.soa()
        script("prefill.py", self.run_dir)
        rows = self.cells()
        self.assertEqual(rows["PR.AA overall"][NOTE].value.splitlines(),     # PR.AA-01 and -03: A.5.15 and A.5.18
                         ["A.5.18 (status not clear in your SoA: mostly)",
                          "A.5.15 (Partial): Role-based access; SaaS not yet"])
        self.assertEqual(rows["PR.AA overall"][EVIDENCE].value, "Y01")      # the same document keeps its one ID
        for rid in ("PR.AA-01", "PR.AA-02", "PR.AA-03", "GV.PO-01"):        # quick lines and the short row
            self.assertTrue(all(c.value is None for c in rows[rid].values()), rid)
        self.assertEqual(len(self.documents()), 2)

    def test_text_is_never_overwritten_and_a_second_run_changes_nothing(self):
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        n = next(r for r in range(3, ws.max_row + 1) if ws.cell(r, 1).value == "PR.AA-05")
        ws.cell(n, cols[WHO], value="Our own words")
        wb.save(self.book)
        self.soa()
        script("prefill.py", self.run_dir)
        row = self.cells()["PR.AA-05"]
        self.assertEqual(row[WHO].value, "Our own words")
        self.assertIn("PR.AA-05: Who", (self.run_dir / "prefill_note.md").read_text(encoding="utf-8"))
        p = script("prefill.py", self.run_dir)
        self.assertIn("nothing prefilled; 8 cells already had text", p.stdout)
        self.assertEqual(len(self.documents()), 2)                        # a rerun adds no document twice
        self.assertEqual(self.readme().count("Light blue cells"), 1)

    def test_no_soa_prefills_nothing(self):
        before = self.book.read_bytes()
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 0)
        self.assertIn("nothing prefilled (no SoA read)", p.stdout)
        self.assertIn("No SoA was read", (self.run_dir / "prefill_note.md").read_text(encoding="utf-8"))
        self.assertEqual(self.book.read_bytes(), before)
        self.assertNotIn("Light blue cells", self.readme())

    def test_no_questionnaire_is_refused(self):
        self.book.unlink()
        self.soa()
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 1)
        self.assertIn("Make the questionnaire first", p.stderr)



if __name__ == "__main__":
    unittest.main()
