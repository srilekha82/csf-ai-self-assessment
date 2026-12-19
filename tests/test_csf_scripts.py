"""Run: .venv/bin/python -m unittest discover -s tests -v

The CSF scripts' fixes from the design note's code review: recording an SoA an agent read, CSET replay order and freshness, judgement
validation, fields the reviewer may not change, the intake date. Everything is written to a temp dir."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import extract_cset_candidates as EX  # noqa: E402


class CsetReplay(unittest.TestCase):
    def ref(self, verb, qid, sid):
        if verb == "INSERT":
            return (f"INSERT INTO [dbo].[MATURITY_REFERENCES] ([Mat_Question_Id], [Gen_File_Id], [Section_Ref]) "
                    f"VALUES ({qid}, {EX.CSF_GEN_FILE_ID}, N'{sid}')")
        return (f"DELETE FROM [dbo].[MATURITY_REFERENCES] WHERE [Mat_Question_Id] = {qid} AND "
                f"[Gen_File_Id] = {EX.CSF_GEN_FILE_ID} AND [Section_Ref] = N'{sid}'")

    def test_a_mapping_deleted_then_inserted_again_stays(self):
        lines = [self.ref("INSERT", 1, "ID.AM-01"), self.ref("DELETE", 1, "ID.AM-01"), self.ref("INSERT", 1, "ID.AM-01"),
                 self.ref("INSERT", 2, "PR.DS-11"), self.ref("DELETE", 2, "PR.DS-11")]
        self.assertEqual(EX.csf_mappings(lines), {(1, "ID.AM-01")})

    def test_every_later_update_counts(self):
        # CSET rewrote the practice fields of some questions in a later file; the last value is the one kept
        lines = ["INSERT INTO [dbo].[MATURITY_QUESTIONS] ([Mat_Question_Id], [Question_Text], [Security_Practice]) "
                 "VALUES (7, N'', N'Old practice')",
                 "  UPDATE [dbo].[MATURITY_QUESTIONS] SET [Sequence]=1, [Security_Practice]=N'New, practice' "
                 "WHERE [Mat_Question_Id] = 7",
                 "UPDATE [dbo].[MATURITY_QUESTIONS] SET [Question_Text]=N'Is it done?' WHERE [Mat_Question_Id] = 8"]
        rows = EX.replay(lines, "MATURITY_QUESTIONS", ("Mat_Question_Id",))
        self.assertEqual(list(rows), [(7,)])
        self.assertEqual(rows[(7,)]["Security_Practice"], "New, practice")

    def test_an_unknown_stored_commit_means_extract_again(self):
        out = Path(tempfile.mkdtemp()) / "cset_candidates.json"
        out.write_text(json.dumps({"cset_commit": "0" * 40}), encoding="utf-8")
        old = EX.sql_changed
        EX.sql_changed = lambda *a: (_ for _ in ()).throw(RuntimeError("bad object"))
        try:
            self.assertEqual(EX.freshness(out, Path("."), "1" * 40), "extract")
        finally:
            EX.sql_changed = old


class IntakeDate(unittest.TestCase):
    def test_a_date_that_is_not_yyyy_mm_dd_is_refused(self):
        runs = Path(tempfile.mkdtemp())
        for bad in ("2026-13-01", "../x", "2026-1-5"):
            p = subprocess.run([sys.executable, str(ROOT / "scripts" / "intake.py"), "write", "--org", "Acme",
                                "--sector", "1", "--certs", "1", "--ai-in-use", "1", "--date", bad, "--runs-dir", str(runs)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 1, bad)
            self.assertIn("YYYY-MM-DD", p.stderr + p.stdout)
        self.assertEqual(list(runs.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
