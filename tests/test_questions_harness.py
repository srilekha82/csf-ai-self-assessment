"""The AI RMF questions harness's hooks (scripts/questions_harness.py), on small banks and a mapping of its own in a temp
folder, with the frozen AI areas and rules; the real files are never written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ai_questions as Q  # noqa: E402
import harness as H  # noqa: E402
import questions_harness as X  # noqa: E402

BOTH = ["consumer", "producer"]
WHY = {"MAP 1.6": {"input": "What may be sent to the model is agreed before use.",
                   "model": "What the model's API may expose is decided."},
       "MEASURE 2.8": {"agent": "Each action an agent takes is logged.",
                       "invisible_usage": "Use of AI tools nobody approved is logged."}}


def question(sid: str, text: str, roles=BOTH, **more) -> dict:
    return {"question_text": text, "playbook_refs": [f"{sid} — suggested action 1"], "roles": list(roles),
            "producer_flags": [], **more}


BANKS = {
    "foundation": {"GOVERN 1.1": [question("GOVERN 1.1", "How do you find out which laws apply to AI in your organisation?"),
                                  question("GOVERN 1.1", "How are legal rules checked when you train a model?", ["producer"])]},
    "areas": {"MAP 1.6": [question("MAP 1.6", "How is it agreed what may be sent to the AI model?", rows=["input|MAP 1.6"]),
                          question("MAP 1.6", "How do you decide what the API of your model may expose?", ["producer"],
                                   rows=["model|MAP 1.6"])],
              "MEASURE 2.8": [question("MEASURE 2.8", "How is each action an AI agent takes logged?", rows=["agent|MEASURE 2.8"]),
                              question("MEASURE 2.8", "How is use of AI tools nobody approved logged?", ["none", *BOTH],
                                       rows=["invisible_usage|MEASURE 2.8"])]}}


class QuestionsHarness(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for module, name in ((Q, "AI_MAPPING"), (Q, "AI_BANKS"), (X, "mapping_status"), (X, "AI_QUESTIONNAIRE_ROWS")):
            self.addCleanup(setattr, module, name, getattr(module, name))
        Q.AI_MAPPING, Q.AI_BANKS = self.tmp / "mapping.json", self.tmp / "banks"
        X.mapping_status, X.AI_QUESTIONNAIRE_ROWS = lambda: (True, "accepted"), self.tmp / "rows.json"
        self.write_mapping(WHY)
        X.AI_QUESTIONNAIRE_ROWS.write_text(json.dumps({"ai_rmf": {"MAP 1.6": {"bullets": [
            {"text": "what may be sent", "from": [1]}, {"text": "what the API may expose", "from": [2]}]}}}), encoding="utf-8")
        for bank, subs in BANKS.items():
            X.store({s: {"value": {"questions": copy.deepcopy(qs)}, "decided_by": "human"} for s, qs in subs.items()})

    def write_mapping(self, why: dict):
        areas = {}
        for sid, rows in why.items():
            for a, w in rows.items():
                areas.setdefault(a, {"rows": []})["rows"].append({"function": sid.split()[0], "subcategory": sid, "why": w})
        Q.AI_MAPPING.write_text(json.dumps({"areas": areas}), encoding="utf-8")

    def value(self, item="MAP 1.6") -> dict:
        return copy.deepcopy(X.current(item)[0])

    def problems(self, item: str, change) -> str:
        value = self.value(item)
        change(value["questions"])
        return " | ".join(X.validate({}, {item: value}))

    def test_an_item_is_one_subcategory_in_its_bank(self):
        ids = X.all_ids()
        self.assertEqual(len(ids), 31 + 2)
        self.assertEqual(X.current("MAP 1.6"), ({"questions": BANKS["areas"]["MAP 1.6"]}, "human"))
        self.assertEqual(X.current("GOVERN 1.2"), (None, None))
        self.assertEqual(X.validate({}, {i: X.current(i)[0] for i in ids if X.current(i)[0]}), [])

    def test_missing_are_the_new_ones_and_those_whose_mapping_rows_changed(self):
        self.assertNotIn("MAP 1.6", X.missing_ids())
        self.assertIn("GOVERN 1.2", X.missing_ids())
        self.write_mapping({**WHY, "MAP 1.6": {**WHY["MAP 1.6"], "input": "Something else is agreed."}})
        self.assertIn("MAP 1.6", X.missing_ids())
        self.assertNotIn("MEASURE 2.8", X.missing_ids())

    def test_the_script_refuses_what_the_words_alone_show(self):
        ends = lambda n, more: lambda qs: qs[n].update(question_text=qs[n]["question_text"] + more)  # noqa: E731
        for item, n, more, what in (
                ("MAP 1.6", 0, " Who signs it off?", "asks who does it"),
                ("MAP 1.6", 0, " Where is this recorded?", "asks where it is recorded"),
                ("MAP 1.6", 0, " This is MEASURE 2.4.", "names a framework code"),
                ("MAP 1.6", 0, " Also for the models you build?", "reads about building AI"),
                ("MEASURE 2.8", 1, " What does your AI do?", "reads 'your AI'")):
            self.assertIn(what, self.problems(item, ends(n, more)), more)
        for item, n, more in (("MAP 1.6", 0, " How often?"), ("MAP 1.6", 0, " Who is told when it changes?"),
                              ("MAP 1.6", 0, " Who can read these logs?"), ("MAP 1.6", 1, " Also for the models you build?"),
                              ("MAP 1.6", 0, " How are staff trained on it?")):
            self.assertEqual(self.problems(item, ends(n, more)), "", more)

    def test_the_banks_own_checks_still_hold(self):
        for change, what in (
                (lambda qs: qs.pop(1), "row model|MAP 1.6 is asked 0 times"),
                (lambda qs: qs[0].update(roles=["none"]), "roles ['none'] must be"),
                (lambda qs: qs[0].update(rows=["agent|MAP 1.6"]), "rows must be distinct mapping rows"),
                (lambda qs: qs[0].update(playbook_refs=["MAP 1.6 — suggested action 99"]), "no suggested action 99"),
                (lambda qs: qs.append(dict(qs[0])), "the same question_text twice")):
            self.assertIn(what, self.problems("MAP 1.6", change), what)
        same = lambda qs: qs[0].update(question_text=BANKS["areas"]["MEASURE 2.8"][0]["question_text"])  # noqa: E731
        self.assertIn("word for word in MEASURE 2.8", self.problems("MAP 1.6", same))

    def test_a_malformed_draft_is_a_problem_never_a_crash(self):
        for value in (None, {}, [], {"questions": None}, {"questions": []}, {"questions": ["x"]}, {"questions": [{}]},
                      {"questions": [{"question_text": "How?"}], "other": 1}):
            self.assertTrue(X.validate({}, {"MAP 1.6": value}), value)

    def test_a_hint_points_out_what_the_script_cannot_decide(self):
        value = {"questions": [question("MAP 1.6", t) for t in (
            "How is it agreed what may be sent, and who approves it?", "How is it agreed? What happens when it changes?",
            "How is it agreed? How often?", "How are staff trained on what they may send?")]}
        said = X.hints(value)
        self.assertEqual([h.split(":")[0] for h in said], ["question 1", "question 2", "question 4"])
        value = self.value()
        self.assertEqual(X.hints(value), [])
        value["questions"].append(question("MAP 1.6", "How do you check what was sent?", ["consumer"], rows=["input|MAP 1.6"]))
        self.assertEqual(X.hints(value), ["input|MAP 1.6 has 2 questions for consumer: 1, 3. Is each needed (A16)?"])

    def test_the_agents_input(self):
        h, batch = H.Harness(X.NAME), X.prepare(["MAP 1.6", "GOVERN 1.1", "GOVERN 1.6"])
        area, org = batch["items"]["MAP 1.6"], batch["items"]["GOVERN 1.1"]
        self.assertEqual([(r["area"], r["roles"]) for r in area["rows"]], [("input", BOTH), ("model", ["producer"])])
        self.assertEqual((area["bank"], org["bank"]), ("areas", "foundation"))
        self.assertNotIn("rows", org)
        self.assertEqual(batch["items"]["GOVERN 1.6"]["inventory_sheet"], "AI usage")
        self.assertEqual(batch["context"]["limits"]["questions_per_row_and_role"], 2)
        seen = X.views(batch, {"MAP 1.6": area["stored"]})["MAP 1.6"]
        shown = H.eval_item(h, area, area["stored"], seen)
        self.assertEqual(set(shown["input"]), {"bank", "outcome", "suggested_actions", "rows"})   # nothing stored
        X.mapping_status = lambda: (False, "changed since accepted")
        with self.assertRaises(SystemExit):
            X.prepare(["MAP 1.6"])

    def test_the_nearest_questions_elsewhere_as_drafted_never_its_own(self):
        new = {"questions": [question("MEASURE 2.8", "How are agents' actions logged now?", rows=["agent|MEASURE 2.8"])]}
        seen = X.views({}, {"MAP 1.6": self.value(), "MEASURE 2.8": new})["MAP 1.6"]["asked_elsewhere"]
        self.assertNotIn("MAP 1.6", {q["subcategory"] for q in seen})
        self.assertIn("How are agents' actions logged now?", [q["question"] for q in seen])
        own = [question("MAP 1.6", "How are the actions of AI agents logged?")]
        self.assertEqual(X.asked_elsewhere("MAP 1.6", own, {}, X._stored())[0]["question"],
                         "How is each action an AI agent takes logged?")

    def test_a_question_whose_mapping_rows_are_gone_is_not_quoted(self):
        quoted = lambda: [q["question"] for q in X.views({}, {"MEASURE 2.8": self.value("MEASURE 2.8")})  # noqa: E731
                          ["MEASURE 2.8"]["asked_elsewhere"]]
        gone = BANKS["areas"]["MAP 1.6"][1]["question_text"]
        self.assertIn(gone, quoted())
        self.write_mapping({**WHY, "MAP 1.6": {"input": WHY["MAP 1.6"]["input"]}})   # the model's row is removed
        self.assertNotIn(gone, quoted())
        self.assertEqual(len(X.prepare(["MAP 1.6"])["items"]["MAP 1.6"]["stored"]["questions"]), 2)   # the drafter sees it

    def test_store_records_its_rows_and_leaves_the_others(self):
        before = json.loads((Q.AI_BANKS / "question_bank_ai_rmf_areas.json").read_text(encoding="utf-8"))["subcategories"]
        value = self.value()
        value["questions"][0]["question_text"] = "How do you agree what may be sent to the AI model?"
        X.store({"MAP 1.6": {"value": value, "decided_by": "agent"}, "GOVERN 1.1": {"value": self.value("GOVERN 1.1"),
                                                                                    "decided_by": "human"}})
        after = json.loads((Q.AI_BANKS / "question_bank_ai_rmf_areas.json").read_text(encoding="utf-8"))["subcategories"]
        self.assertEqual(X.current("MAP 1.6"), (value, "agent"))
        self.assertEqual(after["MEASURE 2.8"], before["MEASURE 2.8"])
        self.assertEqual(list(after), ["MAP 1.6", "MEASURE 2.8"])
        self.assertTrue(after["MAP 1.6"]["rows_sha"] and after["MAP 1.6"]["recorded_on"])
        self.assertEqual(X.current("GOVERN 1.1")[1], "human")

    def test_the_review_sheet_says_what_a_draft_changes(self):
        value = self.value()
        self.assertEqual(X.flags("MAP 1.6", value), [])
        value["questions"][0]["question_text"] = "How do you agree what may be sent to the AI model?"
        text = " ".join(X.flags("MAP 1.6", value))
        self.assertIn("2 questions now, 2 in the draft, 1 of them unchanged", text)
        self.assertIn("/harness questionnaire_rows MAP 1.6", text)
        self.assertIn("2. [builders; model] How do you decide", X.show(self.value()))
        self.assertEqual(X.show(None), "")

    def test_a_planted_mistake_is_made_only_where_it_fits(self):
        value, starts = self.value(), {"1": "How is it agreed"}
        made = X._planted(value, {"was": starts, "set": {"1": {"question_text": "Do you agree what may be sent?"}}})
        self.assertEqual(made["questions"][0]["question_text"], "Do you agree what may be sent?")
        self.assertEqual(len(X._planted(value, {"was": starts, "drop": [1]})["questions"]), 1)
        self.assertEqual(len(X._planted(value, {"was": starts, "add": [question("MAP 1.6", "x")]})["questions"]), 3)
        for was in ({"1": "Another start"}, {"9": "How"}):
            self.assertIsNone(X._planted(value, {"was": was, "drop": [1]}), was)
        self.assertEqual(value, X.current("MAP 1.6")[0])   # the accepted item itself is never changed

    def test_the_kinds_of_item(self):
        self.assertEqual(X.covers("MAP 1.6", self.value()), ["MAP in the areas bank", "area input", "area model",
                                                             "producer only", "users and builders"])
        self.assertIn("no AI and others", X.covers("MEASURE 2.8", self.value("MEASURE 2.8")))

    def test_no_evaluator_sees_a_case_beside_one_that_quotes_it(self):
        items = {f"c{n}": s for n, s in enumerate(["A", "B", "C", "A", "D"])}
        apart = {"c1": {"c2"}, "c4": {"c0", "c3"}}
        parts = H.eval_parts(items, 4, apart)
        self.assertEqual(sorted(c for p in parts for c in p), sorted(items))
        for p in parts:
            for a in p:
                self.assertFalse(set(p) & apart.get(a, set()), p)
                self.assertNotIn(items[a], {items[b] for b in p if b != a})
        seen = {"asked_elsewhere": [{"subcategory": "MAP 1.6", "question": self.value()["questions"][0]["question_text"]}]}
        self.assertFalse(X.eval_apart(seen, "MAP 1.6", self.value()))   # as stored: it gives nothing away
        self.assertTrue(X.eval_apart(seen, "MAP 1.6", {"questions": self.value()["questions"][1:]}))
        self.assertFalse(X.eval_apart(seen, "GOVERN 1.1", {"questions": []}))


if __name__ == "__main__":
    unittest.main()
