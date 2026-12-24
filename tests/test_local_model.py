"""The packaged local model's path through Stage 2, with a stand-in for the model (fake_model.py): local_model.py starts,
asks and stops it; read_soa_model.py reads SoAs in several layouts and formats; the typed answers count, and lower a level
or are reported; what is off, missing or fails leaves the run as it is without a model. Also the package's fetch, from a
file. How well a real model reads is model_exam.py's job."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import docx
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import answers as A  # noqa: E402
import local_model as LM  # noqa: E402
import model_exam as ME  # noqa: E402
import read_soa_model as SM  # noqa: E402
import reading  # noqa: E402
from config import QUESTIONNAIRE_LAYOUT as L, run_file  # noqa: E402
from fake_model import local_model_rules  # noqa: E402

SAMPLE = ROOT / "tests" / "fixtures" / "sample_run" / "Sample_2026-12-09"
NO_SHELL = unittest.skipIf(os.name == "nt", "the stand-in is a script with a #! line")
S = {int(v[0]) if v[0].isdigit() else v: v for v in L["status_values"]}
HEAD = ["Nr", "Name", "Needed", "Ampel", "Lead", "Artefact"]
ROWS = [["A.5.1", "Policies", "ja", "gelb", "CISO", "Leitlinie IS"], ["A.5.15", "Access", "ja", "-", "IT", ""],
        ["A.7.4", "Monitoring", "nein", "", "", "-"], ["A.9.2.1", "An old number", "ja", "rot", "IT", "x"]]


def script(name: str, *args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True, text=True,
                          env=env, cwd=ROOT)


def pdf(lines: list[str]) -> bytes:
    """A one-page PDF with real text, one line under the other."""
    show = "".join(f"({x}) Tj 0 -16 Td " for x in lines)
    stream = f"BT /F1 11 Tf 40 780 Td {show}ET".encode("latin-1")
    parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
             b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = b"%PDF-1.4\n", []
    for n, p in enumerate(parts, 1):
        at.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (n, p)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % xref


class Temp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.run_dir = self.tmp / "Acme_2026-12-10"
        self.run_dir.mkdir()


@NO_SHELL
class ReadingAnSoa(Temp):
    def read(self, soa: Path, **changes):
        env = local_model_rules(self.tmp, **changes)
        (self.run_dir / "csf_intake_Acme.json").write_text("{}", encoding="utf-8")
        r = script("run.py", "read-soa", self.run_dir, soa, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Leitlinie", r.stdout)                                     # the client's words stay in the files
        parsed = run_file(self.run_dir, "soa_parsed")
        entries = json.loads(parsed.read_text(encoding="utf-8"))["controls"] if parsed.is_file() else []
        return {SM.short(e["control_id"]): e for e in entries}, run_file(self.run_dir, "soa_read_note").read_text(encoding="utf-8"), r

    def excel(self, rows) -> Path:
        wb = openpyxl.Workbook()
        for r in rows:
            wb.active.append(r)
        wb.save(self.tmp / "soa.xlsx")
        return self.tmp / "soa.xlsx"

    def test_a_table_in_other_words_is_copied_as_written(self):
        got, note, _ = self.read(self.excel([["gelb = teilweise"], HEAD, *ROWS]))
        self.assertEqual(set(got), {"A.5.1", "A.5.15", "A.7.4"})
        self.assertEqual(got["A.5.1"]["as_written"], [{"attribute": "applicable", "header": "Needed", "words": "ja"},
                                                      {"attribute": "status", "header": "Ampel", "words": "gelb"}])
        self.assertEqual((got["A.5.1"]["owner"], got["A.5.1"]["evidence"], got["A.5.1"]["status"]), ("CISO", "Leitlinie IS", None))
        self.assertEqual([w["words"] for w in got["A.5.15"]["as_written"]], ["ja"])      # "-" is not a status
        self.assertIsNone(got["A.7.4"]["evidence"])
        self.assertIn("- Owner: found for 2, not found for 1", note)
        self.assertIn("columns not used: Name", note)
        self.assertIn("row 6: 'A.9.2.1'", note)                                          # a 2013 number, left out and listed
        self.assertFalse(run_file(self.run_dir, "soa_replies").exists())
        log = (self.run_dir / "audit.jsonl").read_text(encoding="utf-8")
        self.assertIn('"model": "test.gguf"', log)

    def test_running_text_in_word_keeps_only_words_that_are_there(self):
        doc = docx.Document()
        for p in ("5.1 Policies. This control applies.", "It is owned by the CISO. See ISMS-01.", "Reviewed yearly."):
            doc.add_paragraph(p)
        doc.save(self.tmp / "soa.docx")
        got, note, _ = self.read(self.tmp / "soa.docx")
        self.assertEqual([w["words"] for w in got["A.5.1"]["as_written"]], ["applies"])  # the made-up status is dropped
        self.assertEqual((got["A.5.1"]["owner"], got["A.5.1"]["evidence"]), ("CISO", "ISMS-01"))

    def test_a_pdf_with_text_is_read_and_a_scan_is_not(self):
        (self.tmp / "soa.pdf").write_bytes(pdf(["Statement of Applicability", "A.5.15 Access control applies and is", "owned by the IT Manager."]))
        got, _, _ = self.read(self.tmp / "soa.pdf")
        self.assertEqual(got["A.5.15"]["owner"], "IT Manager")
        shutil.rmtree(self.tmp / "rules")
        shutil.rmtree(self.tmp / "model")
        (self.tmp / "scan.pdf").write_bytes(pdf([]))
        got, note, _ = self.read(self.tmp / "scan.pdf")
        self.assertEqual(got, {})                                                        # the earlier read is gone too
        self.assertIn("scanned PDF", note)

    def test_our_template_and_a_model_that_fails_are_read_without_it(self):
        soa = ROOT / "tests" / "fixtures" / "sample_soa.xlsx"
        got, _, r = self.read(soa, model="broken.gguf")
        self.assertTrue(got)
        self.assertTrue(all("as_written" not in e for e in got.values()))
        self.assertIn("this model cannot be loaded", r.stderr)
        self.assertIn("Going on without it", r.stdout)

    def test_the_prefill_writes_the_soas_words_in_number_order(self):
        import prefill as PF
        entries = [SM.entry(f"Annex A Controls: {n}", "", n, found) for n, found in (
            ("5.15", {"status": [("Ampel", "rot")], "how": [("What we do", "=By role")]}), ("5.2", {"applicable": [("Needed", "ja")]}),
            ("8.1", {"reason": [("Why", "No laptops")]}), ("8.2", {"owner": [("Lead", "IT")]}))]
        soa = {e["control_id"]: e for e in entries}
        lines, _, _ = PF.soa_lines(["X"], {"X": list(soa)}, soa)
        self.assertEqual(lines["note"], ["A.5.2 (Needed: ja)", "A.5.15 (Ampel: rot): =By role", "A.8.1: No laptops", "A.8.2: listed in your SoA"])


@NO_SHELL
class ReadingTheAnswers(Temp):
    """On the sample run, its GV.PO-01 row changed in the test."""

    def setUp(self):
        super().setUp()
        self.run_dir = self.tmp / SAMPLE.name
        shutil.copytree(SAMPLE, self.run_dir)
        self.book = run_file(self.run_dir, "filled_questionnaire")

    def fill(self, note, evidence="", status=3):
        wb = openpyxl.load_workbook(self.book)
        ws = wb[L["sheets"]["csf"]]
        cols = {c.value: c.column for c in ws[L["header_row"]]}
        row = next(r for r in range(L["header_row"] + 1, ws.max_row + 1) if ws.cell(r, 1).value == "GV.PO-01")
        for h, v in ((L["columns"]["note"], note), (L["columns"]["evidence"], evidence), (L["columns"]["status"], S[status]),
                     (L["columns"]["who"], "IT"), (L["columns"]["done_by"], L["done_by"]["staff"]),
                     (L["columns"]["how_often"], L["how_often"]["monthly"]), (L["columns"]["what_you_do"], L["what_you_do_all"])):
            ws.cell(row, cols[h]).value = v
        wb.save(self.book)

    def go(self, lowers=False, **changes) -> tuple[str, str, int]:
        """(follow_up.md's GV.PO-01 line, the summary, its level) after the check and the scoring."""
        for f in ("rules", "model"):
            shutil.rmtree(self.tmp / f, ignore_errors=True)
        env = local_model_rules(self.tmp, **changes)
        path = self.tmp / "rules" / "common" / "reading_rules.json"
        rules = json.loads(path.read_text(encoding="utf-8"))
        rules["answers"]["agree"]["lowers"] = lowers
        path.write_text(json.dumps(rules), encoding="utf-8")
        r = script("run.py", "check", self.run_dir, "--xlsx", self.book, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Planned", r.stdout)                         # no client's words on the screen or in the log
        self.assertNotIn("Planned", (self.run_dir / "audit.jsonl").read_text(encoding="utf-8"))
        p = script("score.py", self.run_dir, env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        ws = openpyxl.load_workbook(run_file(self.run_dir, "csf_profile_draft"))["Current and Target Profile"]
        rows = list(ws.iter_rows(values_only=True))
        col = next(r for r in rows if r and "Current Status" in r).index("Current Status")
        level = next(r[col] for r in rows if r[0] and str(r[0]).startswith("GV.PO-01"))
        follow = run_file(self.run_dir, "follow_up").read_text(encoding="utf-8")
        return next((x for x in follow.splitlines() if "GV.PO-01:" in x), ""), r.stdout + r.stderr, level

    def test_named_proof_counts_up_to_the_claim(self):
        self.fill("As our Access Policy says", "audit report")
        self.assertEqual(self.go()[::2], ("", 3))
        self.fill("As our Access Policy says")
        line, _, level = self.go()
        self.assertEqual(level, 2)
        self.assertIn("No record", line)
        self.assertNotIn("No document", line)
        self.assertIn("counted as 2, not 3", line)
        self.fill("We do this")
        self.assertEqual(self.go()[2], 1)

    def test_a_disagreement_is_reported_and_lowers_only_when_set(self):
        self.fill("Planned for next year. Access Policy", "audit report")
        line, _, level = self.go()
        self.assertEqual(level, 3)
        self.assertIn('"Planned for next year": please check', line)
        self.assertIn('GV.PO-01: Status 3, "Planned for next year"', run_file(self.run_dir, "score_note").read_text(encoding="utf-8"))
        line, _, level = self.go(lowers=True)
        self.assertEqual(level, 0)
        self.assertIn("counted as 0", line)
        self.assertIn("disagree with its Status", run_file(self.run_dir, "score_note").read_text(encoding="utf-8"))

    def test_readings_are_kept_for_the_same_text_and_dropped_for_another(self):
        self.fill("As our Access Policy says", "audit report")
        self.go()
        kept = run_file(self.run_dir, "answer_findings").read_text(encoding="utf-8")
        self.assertIn("0 questions for the local model", self.go()[1])                   # nothing asked twice
        self.assertEqual(run_file(self.run_dir, "answer_findings").read_text(encoding="utf-8"), kept)
        self.fill("Something else")
        self.go()
        self.assertNotIn("Access Policy\"", run_file(self.run_dir, "answer_findings").read_text(encoding="utf-8"))

    def test_a_reply_that_breaks_the_form_or_a_model_that_fails_counts_ids_only(self):
        self.fill("break the form, Access Policy", "audit report")
        _, out, level = self.go()
        self.assertEqual(level, 1)
        self.assertIn("rows not read by the local model", out)
        self.fill("As our Access Policy says", "audit report")
        _, out, level = self.go(model="broken.gguf")
        self.assertEqual(level, 1)
        self.assertIn("Going on without it", out)


class Words(unittest.TestCase):
    """What a reply is worth, with no model at all."""

    def test_only_words_in_the_text_count_and_never_an_id(self):
        got = reading.named_reply({"written": ["access  policy", "Backup Policy", "D04", "d04"], "record": ["", 7]}, "Our Access Policy", "D04")
        self.assertEqual(got, {"written": ["access policy"], "record": []})
        self.assertIsNone(reading.agree_reply({"answer": "not_done", "words": "planned"}, "We do this", ""))
        self.assertIsNone(reading.agree_reply({"answer": "agree", "words": "We do"}, "We do this", ""))
        for broken in (None, [], {}, {"written": "x"}):
            self.assertEqual(reading.named_reply(broken, "x", "x"), {"written": [], "record": []})

    def test_what_the_prefill_wrote_is_not_typed(self):
        cells = {"note": "A.5.1 (Status: done): Access Policy\nand a log", "evidence": "Y01, y02; a report"}
        self.assertEqual(reading.typed(cells, ["A.5.1 (Status: done): Access Policy", "Y01"]), ("and a log", "a report"))
        self.assertEqual(reading.typed({"note": "", "evidence": "D01, R02"}, []), ("", ""))

    def test_a_level_is_never_raised(self):
        class All:
            named = staticmethod(lambda cells, prefilled: {"written": ["x"], "record": ["x"]})
            disagrees = staticmethod(lambda cells: {"answer": "now_and_then", "words": "x", "level": 1})
        cells = {"status": S[1], "done_by": "", "how_often": "", "who": "", "evidence": "", "note": "x", "what_you_do": ""}
        line = {"kind": "short", "points": 0}
        with mock.patch.dict(reading.ANSWERS["agree"], {"lowers": True}):
            got = A.check(line, cells, {}, findings=All)
            self.assertEqual((got["level"], got["disagrees"]), (1, None))                # 1 already is "now and then"
            self.assertEqual(A.check(line, {**cells, "status": S[0]}, {}, findings=All)["level"], 0)

    def test_no_model_set_reads_nothing(self):
        self.assertIsNone(reading.load_findings(SAMPLE))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(LM, "DATA_AUDIT", Path(tmp) / "audit.jsonl"), \
                mock.patch("builtins.print") as said:
            LM.status()
        self.assertIn("No model is set", said.call_args[0][0])

    def test_passages_start_at_a_control(self):
        got = SM.passages(["Intro on version 5.1", "A.5.1 Policies", "more", "See controls 5.2 and A.5.3 here", "5.99 no"], False)
        self.assertEqual([(SM.short(c), p) for c, p in got], [("A.5.1", "A.5.1 Policies more"),
                         ("A.5.2", "See controls 5.2 and A.5.3 here 5.99 no"), ("A.5.3", "See controls 5.2 and A.5.3 here 5.99 no")])


@NO_SHELL
class Stopping(Temp):
    def test_a_killed_script_leaves_no_model_running(self):
        env = local_model_rules(self.tmp)
        code = (f"import sys, time; sys.path.insert(0, {str(ROOT / 'scripts')!r}); import local_model as LM\n"
                "with LM.Model(LM.settings()) as m:\n    print(m.process.pid, flush=True); time.sleep(60)")
        p = subprocess.Popen([sys.executable, "-c", code], env=env, stdout=subprocess.PIPE, text=True)
        model = int(p.stdout.readline())
        p.terminate()
        p.communicate(timeout=30)
        with self.assertRaises(ProcessLookupError):
            os.kill(model, 0)


class Files(Temp):
    def cfg(self, **kw):
        return {**LM.settings(), "folder": str(self.tmp / "m"), **kw}

    def test_a_missing_or_changed_model_file_is_refused(self):
        (self.tmp / "m").mkdir()
        with self.assertRaisesRegex(LM.ModelError, "not found"):
            LM.find_model(self.cfg(model_file="a-00001-of-00002.gguf"))
        for n in (1, 2):
            (self.tmp / "m" / f"a-0000{n}-of-00002.gguf").write_bytes(b"x")
        right = hashlib.sha256(b"x").hexdigest()
        cfg = self.cfg(model_file="a-00001-of-00002.gguf", sha256={"a-00001-of-00002.gguf": right})
        self.assertEqual(LM.find_model(cfg).name, "a-00001-of-00002.gguf")
        cfg["sha256"]["a-00002-of-00002.gguf"] = "0" * 64
        with self.assertRaisesRegex(LM.ModelError, "not the expected file"):
            LM.find_model(cfg)

    def test_fetch_keeps_only_the_expected_file_and_unpacks(self):
        import zipfile
        with zipfile.ZipFile(self.tmp / "llama.zip", "w") as z:
            z.writestr("build/llama-server", "program")
        d = {"url": (self.tmp / "llama.zip").as_uri(), "file": "llama.zip", "unpack": True,
             "sha256": hashlib.sha256((self.tmp / "llama.zip").read_bytes()).hexdigest()}
        other = {"url": "file:///none", "file": "x", "sha256": "", "system": "Another"}
        cfg = self.cfg(downloads=[d, other])
        with mock.patch.object(LM, "settings", lambda: cfg), \
                mock.patch.object(LM, "DATA_AUDIT", self.tmp / "audit.jsonl"), mock.patch("builtins.print"):
            LM.fetch()
            self.assertTrue((self.tmp / "m" / "llama.cpp" / "build" / "llama-server").is_file())
            (self.tmp / "m" / "llama.zip").unlink()
            d["sha256"] = "0" * 64
            with self.assertRaises(SystemExit):
                LM.fetch()
        self.assertEqual([p.name for p in (self.tmp / "m").iterdir()], ["llama.cpp"])


class Exam(unittest.TestCase):
    def test_scores_and_marks(self):
        cases = [{"id": "a", "note": "x", "evidence": "", "written": ["P"], "record": [], "agree": "agree"},
                 {"id": "b", "note": "y", "evidence": "", "written": [], "record": [], "agree": "not_done"}]
        none = {"written": [], "record": []}
        scores, misses = ME.judge_answers(cases, [{"written": ["P"], "record": []}, none], [None, {"answer": "not_done", "words": "y"}])
        self.assertEqual((scores["named_right"], scores["agree_caught"], scores["agree_false"], misses), (1, 1, 0, []))
        scores, misses = ME.judge_answers(cases, [none, none], [{"answer": "not_done", "words": "x"}, None])
        self.assertEqual((scores["named_right"], scores["agree_caught"], scores["agree_false"], len(misses)), (0.5, 0, 1, 2))
        self.assertEqual(ME.marks(scores, {"named_right": 0.5, "agree_false": 0.1}), {"named_right": True, "agree_false": False})

    def test_a_perfect_reader_of_an_soa_scores_everything_right(self):
        case = {"id": "t", "above": ["a legend"], "head": HEAD, "rows": ROWS, "holds": [None, None, "applicable", "status", "owner", "evidence"]}
        plan = ME.soa_plan(case, "m")
        replies = {q["id"]: {"holds": case["holds"][c] or "title"} for c, q in plan[0][0][1].items()}
        scores, misses = ME.judge_soa([case], [plan], replies)
        self.assertEqual((scores, misses), ({"judged": 5, "right": 1.0, "wrong": 0.0}, []))


if __name__ == "__main__":
    unittest.main()
