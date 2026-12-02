"""Run: .venv/bin/python -m unittest discover -s tests -v

The CSF scripts' fixes from the design note's code review: recording an SoA an agent read, CSET replay order and freshness, SoA judgement
validation, fields the reviewer may not change, the intake date. Everything is written to a temp dir."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import compute_scope as CS  # noqa: E402
import extract_cset_candidates as EX  # noqa: E402


def entry(cid, applicable=True, raw="Yes", reason=None, implemented=True):
    return {"control_id_raw": cid, "applicable": applicable, "applicable_raw": raw, "exclusion_reason": reason,
            "implemented": implemented}


def record_soa(draft) -> tuple[int, list | None, str]:
    """Runs record_soa.py on an agent draft (with a stand-in SoA file); returns (exit code, soa_parsed.json, output)."""
    tmp = Path(tempfile.mkdtemp())
    run, soa, f = tmp / "Acme_2026-12-02", tmp / "soa.pdf", tmp / "draft.json"
    run.mkdir()
    soa.write_bytes(b"%PDF-1.4 stand-in")
    f.write_text(json.dumps(draft))
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "record_soa.py"), str(run), str(soa), str(f),
                        "--model", "test-model"], capture_output=True, text=True)
    out = run / "soa_parsed.json"
    return p.returncode, json.loads(out.read_text()) if out.exists() else None, p.stdout + p.stderr


class RecordSoa(unittest.TestCase):
    def test_a_draft_is_stored_with_the_ids_compute_scope_reads(self):
        code, parsed, out = record_soa([entry("A.5.10"), entry("8.1", False, "No", "No endpoints", None),
                                        entry("6.1.3", None, "TBC", None, None)])
        self.assertEqual(code, 0, out)
        self.assertEqual([r["control_id"] for r in parsed],
                         ["Annex A Controls: 5.10", "Annex A Controls: 8.1", "Mandatory Clause: 6.1.3"])
        self.assertEqual(parsed[1]["exclusion_reason"], "No endpoints")
        self.assertIn("unclear 1 (asked in full)", out)
        self.assertIn("Annex A controls the SoA does not list: 5.1, 5.2", out)     # for the person to confirm

    def test_the_whole_draft_is_rejected_if_any_entry_is_wrong(self):
        bad = {"not an ISO 27001:2022 control": [entry("A.18.1")],
               "a control twice": [entry("5.1"), entry("A.5.1")],
               "unknown without the SoA's words": [entry("5.1", None, "")],
               "a value that is not true/false/null": [entry("5.1", "yes")],
               "an extra field": [{**entry("5.1"), "title": "Policies"}],
               "a reason on an applicable control": [entry("5.1", True, "Yes", "Not used")]}
        for name, draft in bad.items():
            code, parsed, _ = record_soa([entry("5.2"), *draft])
            self.assertEqual((code, parsed), (1, None), name)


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
        out.write_text(json.dumps({"cset_commit": "0" * 40}))
        old = EX.sql_changed
        EX.sql_changed = lambda *a: (_ for _ in ()).throw(RuntimeError("bad object"))
        try:
            self.assertEqual(EX.freshness(out, Path("."), "1" * 40), "extract")
        finally:
            EX.sql_changed = old


class SoaControlState(unittest.TestCase):
    def test_what_the_soa_says_gives_the_state(self):
        row = lambda applicable, implemented=None: {"applicable": applicable, "implemented": implemented}
        self.assertEqual([CS.soa_control_state(r) for r in (row(True, True), row(True, False), row(True), row(False),
                                                             row(None))],
                         ["implemented", "applicable_not_implemented", "implementation_unknown", "excluded",
                          "unreadable"])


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
