"""The External AI questions harness's hooks (scripts/external_harness.py), on a small bank of its own in a temp folder; the
questions of the other sheets are its own too, and the real files are never written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ai_external as X  # noqa: E402
import external_harness as E  # noqa: E402
import harness as H  # noqa: E402

THREAT = "Deepfakes now pass identity checks that rely on seeing or hearing a person."
PROOF = "When you confirm who someone is by voice or video, how do you check that it is not an AI-made fake?"
TRAIN = "How do you train staff to check a request for money through a second, known channel?"
CSET = {"PR.AA-02": "Are identities proofed?", "PR.AT-01": "Are personnel trained on identities and fakes?"}


def value(*texts) -> dict:
    return {"questions": [{"question_text": t} for t in texts]}


class ExternalHarness(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        for module, name in ((X, "AI_BANK_EXTERNAL"), (E, "cset_questions"), (E.Q, "_stored"), (E, "AI_QUESTIONNAIRE_ROWS")):
            self.addCleanup(setattr, module, name, getattr(module, name))
        X.AI_BANK_EXTERNAL, E.AI_QUESTIONNAIRE_ROWS = tmp / "external.json", tmp / "rows.json"
        E.cset_questions = lambda: CSET
        E.Q._stored = lambda: {"MAP 5.1": value("How do you rate how likely an AI-made fake is to reach staff?")}
        E.AI_QUESTIONNAIRE_ROWS.write_text(json.dumps({"external": {"PR.AA-02": {"bullets": [{"text": "help-desk resets"}]}}}),
                                           encoding="utf-8")
        person = {"threat": THREAT, "impact": ["people"], "matters_more": "A voice can be faked."}
        X.write_bank({"bank": "external", "source_sha": "kept", "subcategories": {
            "PR.AA-02": {**person, "status": "pass", "decided_by": "human", "turns": 1, **value(PROOF)},
            "PR.AT-01": {**person, "status": "pass"},
            "RS.MA-01": {**person, "status": "needs_human_review", "review_reasons": {"0": "check it"}}}})

    def test_only_a_threat_a_person_accepted_is_an_item(self):
        self.assertEqual(E.all_ids(), ["PR.AA-02", "PR.AT-01"])
        self.assertEqual(E.missing_ids(), ["PR.AT-01"])
        self.assertEqual(E.current("PR.AA-02"), (value(PROOF), "human"))
        self.assertEqual(E.current("PR.AT-01"), (None, None))

    def test_the_script_refuses_what_the_words_alone_show(self):
        for more, what in ((" Who owns this?", "asks who does it"), (" Where is this recorded?", "asks where it is recorded"),
                           (" This is PR.AT-01.", "names a framework code"), (" Do your agents check it?", "not every organisation"),
                           (" Is your AI trained on it?", "not every organisation")):
            self.assertIn(what, " ".join(E.validate({}, {"PR.AA-02": value(PROOF + more)})), more)
        for more in (" How often?", " Who is told when one is found?", " How are other people's agents told apart?"):
            self.assertEqual(E.validate({}, {"PR.AA-02": value(PROOF + more)}), [], more)

    def test_the_script_refuses_a_malformed_or_repeated_question(self):
        for v in (None, [], {}, {"questions": None}, {"questions": []}, {"questions": ["x"]}, value("How?"), value(PROOF, PROOF),
                  value(PROOF, TRAIN, TRAIN + " How often?"), {**value(PROOF), "threat": "mine"}):
            self.assertTrue(E.validate({}, {"PR.AA-02": v}), v)
        self.assertIn("word for word in PR.AA-02", E.validate({}, {"PR.AT-01": value(PROOF)})[0])
        self.assertTrue(E.validate({}, {"GV.OC-01": value(TRAIN)}))

    def test_a_hint_points_out_what_the_script_cannot_decide(self):
        self.assertEqual(E.hints(value(PROOF)), [])
        self.assertIn("what was changed", E.hints(value("What have you changed in how you check a voice?"))[0])
        self.assertIn("answered by yes", E.hints(value("Do you check that a voice is not a fake?"))[0])

    def test_the_agents_input(self):
        h, batch = H.Harness(E.NAME), E.prepare(["PR.AA-02"])
        item = batch["items"]["PR.AA-02"]
        self.assertEqual(item["already_asked"], CSET["PR.AA-02"])
        near = [q["subcategory"] for q in item["asked_elsewhere"]]
        self.assertNotIn("PR.AA-02 (CSF sheet)", near)                         # it is already_asked
        self.assertLessEqual({"PR.AT-01 (CSF sheet)", "MAP 5.1"}, set(near))
        shown = H.eval_item(h, item, item["stored"], E.views(batch, {"PR.AA-02": item["stored"]})["PR.AA-02"])
        self.assertEqual(set(shown["input"]), {"outcome", "threat", "already_asked"})   # nothing stored

    def test_both_agents_get_the_shared_rules_and_their_own(self):
        h = H.Harness(E.NAME)
        rules = ["prompts/question_writing_rules.md", "prompts/external_ai_questions_rules.md"]
        for role in ("drafter", "evaluator"):
            self.assertEqual(H.task(h, role, [Path("in.json"), Path("problems.json")], Path("out.json"), "m")["inputs"][1:3], rules)
        self.assertEqual(h.prompts[:2], rules)
        self.assertEqual(h.evaluator_prompts, [*rules, h.cfg["prompts"]["evaluator"]])
        self.assertEqual(H.rules_files({"prompts": {"rules": "one.md"}}), ["one.md"])
        self.assertEqual(H.rules_files({"prompts": {}}), [])

    def test_store_changes_the_questions_only(self):
        before = copy.deepcopy(X.load_bank())
        E.store({"PR.AA-02": {"value": value(TRAIN), "decided_by": "agent"}})
        after = X.load_bank()
        self.assertEqual(E.current("PR.AA-02"), (value(TRAIN), "agent"))
        for k in ("threat", "impact", "matters_more"):
            self.assertEqual(after["subcategories"]["PR.AA-02"][k], before["subcategories"]["PR.AA-02"][k])
        self.assertNotIn("turns", after["subcategories"]["PR.AA-02"])
        self.assertTrue(after["subcategories"]["PR.AA-02"]["recorded_on"] and after["built_on"])
        self.assertEqual(after["subcategories"]["PR.AT-01"], before["subcategories"]["PR.AT-01"])
        self.assertEqual(after["source_sha"], "kept")

    def test_every_change_waits_for_a_person_and_says_the_points_follow(self):
        self.assertTrue(H.Harness(E.NAME).always_review)
        self.assertEqual(E.flags("PR.AA-02", value(PROOF)), [])
        self.assertIn("help-desk resets", E.flags("PR.AA-02", value(TRAIN))[0])
        self.assertEqual(E.show(value(PROOF, TRAIN)), f"1. {PROOF}\n2. {TRAIN}")

    def test_a_draft_sent_back_is_no_case_once_its_threat_changed(self):
        was = E.basis("PR.AA-02", value(PROOF))
        doc = X.load_bank()
        doc["subcategories"]["PR.AA-02"]["threat"] = THREAT + " Documents too."
        X.write_bank(doc)
        self.assertNotEqual(E.basis("PR.AA-02", value(PROOF)), was)


if __name__ == "__main__":
    unittest.main()
