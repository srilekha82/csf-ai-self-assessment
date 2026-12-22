"""Run: .venv/bin/python -m unittest discover -s tests -v

The External AI bank (scripts/ai_external.py): recording questions, assembling verdicts, the review sheet, completeness
and the writer's input. The bank is redirected to a temp dir; the CSF outcomes are the real (read-only) reference file,
and the subcategories External AI covers come from the frozen question rules (tests/fixtures/rules/ai/)."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_fixture  # noqa: E402,F401  (the frozen questionnaire template: tests/fixtures/ai/)
import ai_external as X  # noqa: E402
import pick_questions as PQ  # noqa: E402
import prepare_ai_bank as P  # noqa: E402
from ai_bank_modules import R  # noqa: E402

THREAT = "Outside agents can sign in and call services on behalf of users at machine speed."
Q = "How do you tell when a sign-in comes from an automated agent acting for a user, and who reviews the limits?"


class ExternalBank(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(setattr, X, "AI_BANK_EXTERNAL", X.AI_BANK_EXTERNAL)
        R.AI_BANK_EXTERNAL = self.tmp / "external.json"
        R.AI_BUILD, R.AI_LOG_DIR = self.tmp / "build", self.tmp / "build" / "log"
        R.AI_BUILD.mkdir()
        self.inp = R.load_inputs()
        X.write_bank({"bank": "external", "subcategories": {"PR.AA-05": {"threat": THREAT, "impact": ["process", "data"]},
                                                             "DE.AE-02": {"threat": THREAT + " Logs look routine.", "impact": ["data"]}}})

    def bank(self):
        return json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))["subcategories"]

    def record(self, data, replace_human=False):
        f = self.tmp / "in.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        a = argparse.Namespace(file=str(f), model="test-model", session=None, replace_human=replace_human)
        try:
            R.record_external(a)
            return 0
        except SystemExit as e:
            return e.code

    def entry(self, *texts, status="pass", **extra):
        return {"status": status, "turns": 1, "questions": [{"question_text": t} for t in texts], **extra}

    def test_entries_are_kept_in_csf_order(self):
        self.assertEqual(list(self.bank()), ["PR.AA-05", "DE.AE-02"])          # CSF order (PROTECT before DETECT)

    def test_record(self):
        bad = {"unknown subcategory": {"GV.OC-01": self.entry(Q)},
               "three questions": {"PR.AA-05": self.entry(Q, Q + " (2)", Q + " (3)")},
               "no questions": {"PR.AA-05": self.entry()},
               "short": {"PR.AA-05": self.entry("How?")},
               "same twice": {"PR.AA-05": self.entry(Q, Q)},
               "extra field": {"PR.AA-05": {**self.entry(), "questions": [{"question_text": Q, "refs": []}]}},
               "review without reasons": {"PR.AA-05": self.entry(Q, status="needs_human_review")},
               "turns": {"PR.AA-05": {**self.entry(Q), "turns": 3}}}
        for name, data in bad.items():
            self.assertEqual(self.record(data), 1, name)
        self.assertNotIn("questions", self.bank()["PR.AA-05"])                  # nothing stored
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q, Q + " Who owns it?")}), 0)
        self.assertEqual(self.record({"DE.AE-02": self.entry(Q, status="needs_human_review",
                                                             reasons={"1": "check 2: not the threat"})}), 0)
        bank = self.bank()
        self.assertEqual(len(bank["PR.AA-05"]["questions"]), 2)
        self.assertEqual(bank["DE.AE-02"]["review_reasons"], {"1": "check 2: not the threat"})
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        self.assertTrue(doc["built_on"])
        self.assertEqual(X.bank_freshness(doc)[0], True)
        self.assertEqual(X.stored_bank_problems(), [])

    def test_a_persons_decision_is_kept(self):
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}), 0)
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        doc["subcategories"]["PR.AA-05"]["decided_by"] = "human"
        X.AI_BANK_EXTERNAL.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}), 1)
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}, replace_human=True), 0)
        self.assertNotIn("decided_by", self.bank()["PR.AA-05"])

    def test_a_threat_needing_review_gets_questions_only_once_a_person_accepts_it(self):
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        doc["subcategories"]["PR.AA-05"].update({"status": "needs_human_review", "review_reasons": {"0": "check it"}})
        X.AI_BANK_EXTERNAL.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}), 1)          # not accepted yet
        lines = X.sheet_rows(doc)
        line = next(ln for ln in lines if ln["subcategory"] == "PR.AA-05")
        self.assertEqual((line["status"], line["review_reason"]), ("needs_human_review", "Whole subcategory: check it"))
        self.assertEqual(X.from_sheet(lines, doc)[1:], ([], 0))                # unchanged: still to review
        accepted = [dict(ln, status="pass") if ln is line else ln for ln in lines]
        new, problems, changed = X.from_sheet(accepted, doc)
        self.assertEqual((problems, changed), ([], 1))
        self.assertEqual(new["subcategories"]["PR.AA-05"]["status"], "pass")
        self.assertNotIn("review_reasons", new["subcategories"]["PR.AA-05"])
        X.AI_BANK_EXTERNAL.write_text(json.dumps(new), encoding="utf-8")
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}), 0)          # accepted: questions may be written

    def test_the_review_sheet_round_trips_through_sheet_io(self):
        import sheet_io as S
        spec = S.load_spec("external_questions")
        xlsx = self.tmp / "external.xlsx"
        S.export_sheet(spec, xlsx, X.AI_BANK_EXTERNAL, self.tmp / "audit.jsonl")   # export, then import: 0 changed
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        self.assertEqual(doc["source_sha"], S.audit.sha(xlsx))
        self.assertEqual(list(doc["subcategories"]), ["PR.AA-05", "DE.AE-02"])

    def test_impact_is_a_persons_decision_checked_on_import(self):
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        lines = X.sheet_rows(doc)
        self.assertEqual(next(ln for ln in lines if ln["subcategory"] == "PR.AA-05")["impact"], ["process", "data"])
        for bad in ([], ["reputation"]):
            edited = [dict(ln, impact=bad) if ln["subcategory"] == "DE.AE-02" else ln for ln in lines]
            self.assertTrue(X.from_sheet(edited, doc)[1], bad)                 # refused, nothing changed
        edited = [dict(ln, impact=["people", "data"]) if ln["subcategory"] == "DE.AE-02" else ln for ln in lines]
        new, problems, changed = X.from_sheet(edited, doc)
        self.assertEqual((problems, changed), ([], 1))
        self.assertEqual(new["subcategories"]["DE.AE-02"]["impact"], ["people", "data"])
        self.assertEqual(new["subcategories"]["DE.AE-02"]["decided_by"], "human")
        del doc["subcategories"]["PR.AA-05"]["impact"]
        self.assertIn("PR.AA-05: impact", X.bank_freshness(doc)[1])

    def test_why_it_matters_more_is_a_persons_line_kept_by_the_sheet_and_the_questions(self):
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        edited = [dict(ln, matters_more="Agents sign in too.") if ln["subcategory"] == "PR.AA-05" else ln
                  for ln in X.sheet_rows(doc)]
        new, problems, changed = X.from_sheet(edited, doc)
        self.assertEqual((problems, changed), ([], 1))
        self.assertEqual(new["subcategories"]["PR.AA-05"]["matters_more"], "Agents sign in too.")
        self.assertEqual(X.from_sheet(X.sheet_rows(new), new)[1:], ([], 0))    # round trip
        X.AI_BANK_EXTERNAL.write_text(json.dumps(new), encoding="utf-8")
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}, replace_human=True), 0)
        self.assertEqual(self.bank()["PR.AA-05"]["matters_more"], "Agents sign in too.")   # new questions keep it
        two = [dict(edited[0]), dict(edited[0], matters_more="Another.")]
        self.assertTrue(X.from_sheet(two, doc)[1])                             # one line per subcategory

    def test_completeness(self):
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        ok, text = X.bank_freshness(doc)
        self.assertFalse(ok)
        self.assertIn("2 of 2 subcategories without questions", text)
        doc["subcategories"]["GV.OC-01"] = {"threat": THREAT, "impact": ["data"]}   # not in the person's list
        self.assertIn("GV.OC-01: not in external_ai_subcategories.json", X.bank_freshness(doc)[1])

    def test_assemble_uses_the_external_checks(self):
        g1 = {"PR.AA-05": {"questions": [{"question_text": Q}]}}

        def verdicts(checks):
            return [{"subcategory_id": "PR.AA-05", "question_number": 1, "starts_with": Q[:30],
                     "checks": {c: "pass" for c in checks}, "reasons": {}},
                    {"subcategory_id": "PR.AA-05", "question_number": 0, "checks": {"complete": "pass"}, "reasons": {}}]
        def w(name, d):
            (self.tmp / name).write_text(json.dumps(d), encoding="utf-8")
            return self.tmp / name
        out, gen1 = self.tmp / "record.json", w("g1.json", g1)
        with self.assertRaises(SystemExit):                                  # nine checks: not this evaluator's
            R.assemble(gen1, w("e9.json", verdicts([str(n) for n in range(1, 10)])), None, None, out)
        R.assemble(gen1, w("e6.json", verdicts(X.EXTERNAL_CHECKS)), None, None, out)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["PR.AA-05"]["status"], "pass")
        self.assertEqual(self.record(json.loads(out.read_text(encoding="utf-8"))), 0)

    def test_review_sheet(self):
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}), 0)
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        lines = X.sheet_rows(doc)
        self.assertEqual([(ln["subcategory"], ln["q"]) for ln in lines], [("PR.AA-05", "1"), ("DE.AE-02", "")])
        self.assertEqual(X.from_sheet(lines, doc)[1:], ([], 0))                # unchanged round trip
        edit = lambda **kw: [dict(ln, **kw) if ln["subcategory"] == "PR.AA-05" else ln for ln in lines]  # noqa: E731
        new, problems, changed = X.from_sheet(edit(question_text=Q + " Where is it recorded?"), doc)
        self.assertEqual((problems, changed), ([], 1))
        self.assertEqual(new["subcategories"]["PR.AA-05"]["decided_by"], "human")
        added = lines + [dict(lines[0], subcategory="PR.AA-01", threat=THREAT, question_text="")]
        new, problems, changed = X.from_sheet(added, doc)                    # a new subcategory, questions to come
        self.assertEqual((problems, changed), ([], 1))
        self.assertNotIn("questions", new["subcategories"]["PR.AA-01"])
        bad = {"not in external_ai_subcategories.json": lines + [dict(lines[0], subcategory="GV.OC-01")],
               "two threats": lines + [dict(lines[1], threat="another threat that is long enough to pass")],
               "short threat": edit(threat="short")}
        for name, rows in bad.items():
            self.assertTrue(X.from_sheet(rows, doc)[1], name)
        new, problems, changed = X.from_sheet([ln for ln in lines if ln["subcategory"] != "DE.AE-02"], doc)
        self.assertEqual((problems, changed, list(new["subcategories"])), ([], 1, ["PR.AA-05"]))   # dropped

    def test_any_listed_subcategory_is_covered(self):
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        lines = X.sheet_rows(doc)
        threat = "Customers reach the business through AI answers, which may leave it out or describe it wrongly."
        new, problems, changed = X.from_sheet(lines + [dict(lines[0], subcategory="GV.OC-04", threat=threat,
                                                            question_text="", q="")], doc)
        self.assertEqual((problems, changed), ([], 1))                       # in external_ai_subcategories.json
        self.assertTrue(X.from_sheet(lines + [dict(lines[0], subcategory="GV.OC-01", threat=threat)], doc)[1])
        X.write_bank(new)
        self.assertEqual(self.record({"GV.OC-04": self.entry(Q)}), 0)
        self.assertEqual(X.stored_bank_problems(), [])
        P.AI_WORK = self.tmp / "work"
        item = json.loads(P.prepare_external(["GV.OC-04"], False, False).read_text(encoding="utf-8"))["items"][0]
        self.assertEqual(item["threat"], threat)
        self.assertTrue(item["implementation_examples"])                     # NIST's evidence line

    def test_every_client_gets_every_reviewed_question(self):
        import audit
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q, Q + " Who owns it?")}), 0)   # DE.AE-02: none yet
        self.addCleanup(setattr, PQ, "AI_BANK_EXTERNAL", PQ.AI_BANK_EXTERNAL)
        PQ.AI_BANK_EXTERNAL = X.AI_BANK_EXTERNAL
        run = self.tmp / "run"
        run.mkdir()
        ev = audit.begin(run / "audit.jsonl", "pick_questions", {})
        _, outputs, detail = PQ.pick_external(run, ev)
        self.assertIn("not asked (no questions yet, or needs human review): 1", detail)
        (r,) = json.loads((run / "external_rows.json").read_text(encoding="utf-8"))
        self.assertEqual((r["row_id"], r["threat"]), ("PR.AA-05", THREAT))
        self.assertNotIn("impact", r)                                    # its CSF outcome's priority counts
        self.assertEqual(r["picked"], [{"subcategory": "PR.AA-05", "question": 1},
                                       {"subcategory": "PR.AA-05", "question": 2}])     # every question of the bank
        # not in the layout yet: the bank's first question, the others as bullets
        self.assertEqual((r["question"], r["bullets"]), (Q, [Q + " Who owns it?"]))
        self.assertTrue((run / "external_question_bank_used.json").is_file())
        self.assertFalse((run / "external_questions_draft.json").exists())
        self.assertEqual(set(PQ.external_threats()), {"PR.AA-05"})    # the CSF sheet points to the same rows only

    def test_writer_input(self):
        P.AI_WORK = self.tmp / "work"
        self.assertEqual(self.record({"PR.AA-05": self.entry(Q)}), 0)
        out = P.prepare_external([], missing_only=True, everything=False)
        doc = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual([i["subcategory_id"] for i in doc["items"]], ["DE.AE-02"])   # only the one without questions
        item = doc["items"][0]
        self.assertEqual(item["threat"], THREAT + " Logs look routine.")
        self.assertTrue(item["implementation_examples"] and item["outcome"])
        self.assertEqual(set(item), {"subcategory_id", "outcome", "implementation_examples", "threat", "impact"})
        self.assertEqual(doc["questions_per_subcategory"], {"min": 1, "max": 2})
        with self.assertRaises(SystemExit):
            P.prepare_external(["GV.OC-01"], False, False)


if __name__ == "__main__":
    unittest.main()
