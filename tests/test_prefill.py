"""prefill.py on a small workbook of its own (intake.py, hand-written rows, write_questionnaire.py), a hand-written SoA
reading (soa_parsed.json) and the client's answers: what goes in How, Who and Evidence, the order (gaps first), not applicable
and clause-only rows, the nudges from the client's answers on each sheet and when they apply, shading, Status
untouched, text never overwritten, and no SoA or no workbook."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
ROWS = ["PR.AA-05", "PR.AA-06", "GV.OC-01", "DE.AE-02"]
HOW, WHO, EVIDENCE = "How you do it (process)", "Who does it (team)", "Evidence (document / record)"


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
                   "--business-criticality", "3", "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-08",
                   "--runs-dir", tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.run_dir = Path(tmp.name) / "Mini_2026-12-08"
        self.book = self.run_dir / "questionnaire_Mini.xlsx"
        rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?", "bullets": [],
                 "show": ""} for r in ROWS]
        (self.run_dir / "csf_rows.json").write_text(json.dumps(rows))
        p = script("write_questionnaire.py", self.run_dir / "csf_rows.json", self.book)
        self.assertEqual(p.returncode, 0, p.stderr)

    def soa(self, controls=SOA):
        (self.run_dir / "soa_parsed.json").write_text(json.dumps({"source": "soa.xlsx", "layout": "test",
                                                                  "controls": controls}))

    def cells(self) -> dict:
        wb = openpyxl.load_workbook(self.book)
        ws = wb["CSF Questionnaire"]
        cols = {c.value: c.column for c in ws[2] if c.value}
        return {ws.cell(n, 1).value: {h: ws.cell(n, cols[h]) for h in ("Status", HOW, WHO, EVIDENCE)}
                for n in range(3, ws.max_row + 1)}

    def readme(self) -> str:
        ws = openpyxl.load_workbook(self.book)["Read me"]
        return "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)

    def test_a_row_gets_its_controls_gaps_first_with_owners_and_evidence(self):
        self.soa()
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        row = self.cells()["PR.AA-05"]
        self.assertEqual(row[HOW].value.splitlines(), ["A.5.18 (status not clear in your SoA: mostly)",
                                                       "A.5.15 (Partial): Role-based access; SaaS not yet",
                                                       "A.5.1 (Implemented): Policy approved by the board"])
        self.assertEqual(row[WHO].value, "HR, IT, CISO")
        self.assertEqual(row[EVIDENCE].value, "Access standard; ISMS-POL-01")
        for h in (HOW, WHO, EVIDENCE):
            self.assertEqual(row[h].fill.fgColor.rgb, "00DDEBF7")
        self.assertIsNone(row["Status"].value)
        self.assertNotEqual(row["Status"].fill.fgColor.rgb, "00DDEBF7")

    def test_not_applicable_clause_only_and_unmapped_rows(self):
        clause = {**control("5.1"), "control_id": "Mandatory Clause: 4.1", "control_raw": "4.1"}   # SoAs may list one
        self.soa(SOA + [clause])
        script("prefill.py", self.run_dir)
        rows = self.cells()
        self.assertEqual(rows["PR.AA-06"][HOW].value, "A.7.4 (not applicable): No premises")
        self.assertIsNone(rows["PR.AA-06"][WHO].value)
        self.assertIn("clauses 4 to 10", rows["GV.OC-01"][HOW].value)
        self.assertTrue(all(c.value is None for c in rows["DE.AE-02"].values()))
        note = (self.run_dir / "prefill_note.md").read_text()
        self.assertIn("- PR.AA-05: How, Who, Evidence (from SoA A.5.18, A.5.15, A.5.1)", note)
        self.assertIn("- GV.OC-01: How (from SoA: clauses 4 to 10 only)", note)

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
        self.assertIn("PR.AA-05: Who", (self.run_dir / "prefill_note.md").read_text())
        p = script("prefill.py", self.run_dir)
        self.assertIn("nothing prefilled; 5 cells already had text", p.stdout)
        self.assertEqual(self.readme().count("Light blue cells"), 1)
        self.assertIn("is a prompt: replace it with your answer", self.readme())

    def test_no_soa_prefills_nothing(self):
        before = self.book.read_bytes()
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 0)
        self.assertIn("nothing prefilled (no SoA read, and no answer covers a row)", p.stdout)
        self.assertEqual(self.book.read_bytes(), before)
        self.assertNotIn("Light blue cells", self.readme())

    def test_no_questionnaire_is_refused(self):
        self.book.unlink()
        self.soa()
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 1)
        self.assertIn("Make the questionnaire first", p.stderr)


GATE = {"some": ["--ai-in-use", "2", "--role", "1", "--ai-usage", "1", "--ai-components", ""],
        "none": ["--ai-in-use", "1"]}
SHEET_ROWS = {"csf": ["RC.RP-02", "RC.RP-01", "PR.AA-05", "GV.RR-01", "ID.AM-07"], "ai": ["GOVERN 2.1", "MEASURE 2.10", "GOVERN 1.1"],
              "external": ["RS.AN-03", "PR.AT-01"]}
TITLES = {"csf": "CSF Questionnaire", "ai": "AI RMF Questionnaire", "external": "External AI Questionnaire"}


class Nudges(unittest.TestCase):
    """The nudges of prefill_rules.json, on rows of all three sheets, for an organisation with AI in use or none."""

    def make(self, gate: str, criticality: str = "2", sensitivity: str = "4") -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = script("intake.py", "write", "--org", "Nudge", "--sector", "1", "--certs", "2", "--data-sensitivity",
                   sensitivity, "--business-criticality", criticality, *GATE[gate], "--ai-energy", "3", "--date",
                   "2026-12-08", "--runs-dir", tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.run_dir = Path(tmp.name) / "Nudge_2026-12-08"
        self.book = self.run_dir / "questionnaire_Nudge.xlsx"
        for sheet, ids in SHEET_ROWS.items():
            rows = [{"row_id": r, "subcategories": [r], "function": r.split()[0] if sheet == "ai" else r[:2],
                     "label": "x", "question": "Q?", "bullets": [], "show": ""} for r in ids]
            (self.run_dir / f"{sheet}_rows.json").write_text(json.dumps(rows))
            p = script("write_questionnaire.py", self.run_dir / f"{sheet}_rows.json", self.book, "--framework", sheet)
            self.assertEqual(p.returncode, 0, p.stderr)

    def cells(self, sheet: str) -> dict:
        ws = openpyxl.load_workbook(self.book)[TITLES[sheet]]
        cols = {c.value: c.column for c in ws[2] if c.value}
        return {ws.cell(n, 1).value: {h: ws.cell(n, cols[h]).value for h in ("Status", HOW, WHO, EVIDENCE)}
                for n in range(3, ws.max_row + 1)}

    def answer(self, *numbers: str) -> None:
        flags = ["--policy", "--accountability", "--risk", "--protection", "--incidents", "--data-into-ai"]
        p = script("prefill_questions.py", "write", self.run_dir, *[x for f, n in zip(flags, numbers) for x in (f, n)])
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_the_answers_nudge_rows_on_every_sheet_and_accountability_fills_who(self):
        self.make("some")
        self.answer("4", "4", "2", "3", "2", "5")
        self.assertEqual(script("prefill.py", self.run_dir).returncode, 0)
        csf, ai, ext = self.cells("csf"), self.cells("ai"), self.cells("external")
        self.assertIn("You said a separate AI owner or committee is accountable", ai["GOVERN 2.1"][HOW])
        self.assertEqual(ai["GOVERN 2.1"][WHO], "AI owner or AI committee")
        self.assertIn("You said a named security owner is accountable", csf["GV.RR-01"][HOW])
        self.assertEqual(csf["GV.RR-01"][WHO], "Security owner")
        self.assertIn("You said regulated data (personal, payment or health) goes into AI", ai["MEASURE 2.10"][HOW])
        self.assertIn("You said regulated data", csf["ID.AM-07"][HOW])
        self.assertIn("You said your incident plan is written", ext["RS.AN-03"][HOW])
        both = csf["RC.RP-01"][HOW].splitlines()                          # incidents, then business criticality
        self.assertEqual(len(both), 2)
        self.assertIn("incident plan is written", both[0])
        self.assertIn("recovering within hours", both[1])
        self.assertIsNone(ai["GOVERN 1.1"][HOW])                          # no answer covers it
        self.assertIsNone(ext["PR.AT-01"][HOW])
        self.assertTrue(all(r["Status"] is None for r in [*csf.values(), *ai.values(), *ext.values()]))

    def test_no_one_accountable_leaves_who_blank(self):
        self.make("some")
        self.answer("1", "1", "1", "1", "1", "1")
        script("prefill.py", self.run_dir)
        for sheet, rid in (("ai", "GOVERN 2.1"), ("csf", "GV.RR-01")):
            row = self.cells(sheet)[rid]
            self.assertIn("You said no one is named", row[HOW])
            self.assertIsNone(row[WHO])

    def test_without_ai_the_questions_still_nudge(self):
        self.make("none", criticality="6")
        self.answer("3", "2", "1", "2", "1", "1")
        p = script("prefill.py", self.run_dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("You said you do not know what data goes into AI", self.cells("csf")["ID.AM-07"][HOW])
        self.assertIn("You said you have no incident plan yet", self.cells("csf")["RC.RP-01"][HOW])
        self.assertIn("No recovery time is set", self.cells("csf")["RC.RP-02"][HOW])
        self.assertIn("You said IT is accountable for security", self.cells("csf")["GV.RR-01"][HOW])
        note = (self.run_dir / "prefill_note.md").read_text()
        self.assertIn("- RC.RP-02: How (from your answers: business_criticality)", note)

    def test_with_no_answers_saved_only_the_intake_nudges(self):
        self.make("none", criticality="6")
        self.assertEqual(script("prefill.py", self.run_dir).returncode, 0)
        self.assertIn("No recovery time is set", self.cells("csf")["RC.RP-01"][HOW])
        self.assertIsNone(self.cells("csf")["ID.AM-07"][HOW])
        self.assertIsNone(self.cells("ai")["MEASURE 2.10"][HOW])

    def test_a_cell_the_soa_fills_gets_no_nudge(self):
        self.make("none", criticality="2")
        (self.run_dir / "soa_parsed.json").write_text(json.dumps({"source": "soa.xlsx", "layout": "test", "controls": [
            control("5.30", status="Planned", how="BCP being written", owner="Risk")]}))
        script("prefill.py", self.run_dir)
        row = self.cells("csf")["RC.RP-02"]
        self.assertEqual(row[HOW], "A.5.30 (Planned): BCP being written")
        self.assertEqual(row[WHO], "Risk")
        self.assertIn("recovering within hours", self.cells("csf")["RC.RP-01"][HOW])  # SoA has no 5.26 or 5.29


if __name__ == "__main__":
    unittest.main()
