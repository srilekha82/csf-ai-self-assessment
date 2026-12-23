"""Run: .venv/bin/python -m unittest discover -s tests -v

The External AI bank (scripts/ai_external.py): the review sheet, completeness, and what a client gets of it (its questions' harness: test_external_harness.py). The bank is redirected to a temp dir; the CSF outcomes are the real (read-only) reference file,
and the subcategories External AI covers come from the frozen question rules (tests/fixtures/rules/ai/)."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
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
import external_harness as E  # noqa: E402
from ai_bank_modules import R  # noqa: E402

THREAT = "Outside agents can sign in and call services on behalf of users at machine speed."
Q = "How do you tell when a sign-in comes from an automated agent acting for a user, and who reviews the limits?"


class ExternalBank(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(setattr, X, "AI_BANK_EXTERNAL", X.AI_BANK_EXTERNAL)
        R.AI_BANK_EXTERNAL = self.tmp / "external.json"
        R.AI_BUILD = self.tmp / "build"
        R.AI_BUILD.mkdir()
        self.inp = R.load_inputs()
        X.write_bank({"bank": "external", "subcategories": {"PR.AA-05": {"threat": THREAT, "impact": ["process", "data"]},
                                                             "DE.AE-02": {"threat": THREAT + " Logs look routine.", "impact": ["data"]}}})

    def bank(self):
        return json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))["subcategories"]

    def ask(self, **questions):
        """Store questions as their harness does."""
        E.store({sid: {"value": {"questions": [{"question_text": t} for t in texts]}, "decided_by": "human"}
                 for sid, texts in questions.items()})

    def test_entries_are_kept_in_csf_order(self):
        self.assertEqual(list(self.bank()), ["PR.AA-05", "DE.AE-02"])          # CSF order (PROTECT before DETECT)

    def test_a_threat_needing_review_gets_questions_only_once_a_person_accepts_it(self):
        doc = json.loads(X.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))
        doc["subcategories"]["PR.AA-05"].update({"status": "needs_human_review", "review_reasons": {"0": "check it"}})
        X.AI_BANK_EXTERNAL.write_text(json.dumps(doc), encoding="utf-8")
        self.assertNotIn("PR.AA-05", E.all_ids())                              # not accepted yet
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
        self.assertIn("PR.AA-05", E.missing_ids())                             # accepted: questions may be written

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
        self.ask(**{"PR.AA-05": [Q]})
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

    def test_review_sheet(self):
        self.ask(**{"PR.AA-05": [Q]})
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
        self.ask(**{"GV.OC-04": [Q]})
        self.assertEqual(X.stored_bank_problems(), [])
        item = E.prepare(["GV.OC-04"])["items"]["GV.OC-04"]
        self.assertEqual(item["threat"], threat)

    def test_every_client_gets_every_reviewed_question(self):
        import audit
        self.ask(**{"PR.AA-05": [Q, Q + " Who owns it?"]})   # DE.AE-02: none yet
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


if __name__ == "__main__":
    unittest.main()
