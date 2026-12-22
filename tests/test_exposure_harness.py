"""The exposure rules harness's hooks (scripts/exposure_harness.py), on a temporary copy of the frozen exposure rules
and category profiles; the real files are never written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import exposure_harness as X  # noqa: E402
import harness as H  # noqa: E402
import priority as P  # noqa: E402
import profiles_harness as F  # noqa: E402


class ExposureHarness(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = P.EXPOSURE_RULES
        doc = json.loads(Path(self.saved).read_text(encoding="utf-8"))
        for g in X.GROUPS:
            for e in doc[g].values():
                e["decided_by"] = "human"
                for effect in e["effects"]:   # the frozen reasons may hold framework codes
                    effect["reason"] = F.CODES.sub("another control", effect["reason"])
        P.EXPOSURE_RULES = self.tmp / "exposure_rules.json"
        P.EXPOSURE_RULES.write_text(X.dumps(doc), encoding="utf-8")

    def tearDown(self):
        P.EXPOSURE_RULES = self.saved
        shutil.rmtree(self.tmp)

    def problems(self, item: str, change) -> str:
        value = copy.deepcopy(X.current(item)[0])
        change(value)
        return " | ".join(X.validate({}, {item: value}))

    def test_every_stored_entry_passes_the_script(self):
        ids = X.all_ids()
        self.assertEqual(len(ids), 10)
        self.assertEqual(X.validate({}, {i: X.current(i)[0] for i in ids}), [])

    def test_the_script_refuses_what_it_can_decide(self):
        effect = lambda v, n=0: v["effects"][n]  # noqa: E731
        rag = X.current("rag")[0]["effects"][0]["reason"]
        for item, change, what in (
                ("rag", lambda v: v["when"].update(any=[]), "needs a condition"),
                ("rag", lambda v: v["when"].update(any=[{"intake": "ai_components", "includes": ["robots"]}]), "has no answer"),
                ("rag", lambda v: v["when"].update(any=[{"intake": "ai_components", "is": "hosting"}]), "takes 'includes'"),
                ("rag", lambda v: v["when"].update(any=[{"usage_area": "moon"}]), "no AI usage area"),
                ("rag", lambda v: v["when"].update(any=[{"usage": "Colour", "in": ["red"]}]), "no column"),
                ("rag", lambda v: v["when"].update(any=[{"weather": "wet"}]), "unknown clause"),
                ("rag", lambda v: effect(v).update(protections=["PR.ZZ-01"]), "['PR.ZZ-01']"),
                ("rag", lambda v: effect(v, 1)["protections"].append("PR.AA-01"), "named twice"),
                ("rag", lambda v: effect(v).update(reason=" "), "needs its reason"),
                ("rag", lambda v: effect(v).update(reason="Like PR.DS-01"), "'PR.DS-01'"),
                ("rag", lambda v: effect(v).update(change={}), "leave it out"),
                ("rag", lambda v: effect(v).update(change={"directness": "by_itself"}), "harm is given"),
                ("rag", lambda v: effect(v).update(change={"reach": "far"}), "reach must be one of"),
                ("rag", lambda v: effect(v).update(change={"worst_case": {"data": 4}}), "may set a worst case"),
                ("rag", lambda v: v.update(effects=[]), "needs its effects"),
                ("governance", lambda v: v["effects"].append({"protections": ["GV.OC-01"], "reason": "x"}), "has no effects"),
                ("agents_mcp", lambda v: effect(v, 1).update(reason=rag.upper()), "['rag'] gives the same reason")):
            self.assertIn(what, self.problems(item, change), item)

    def test_a_malformed_draft_is_a_problem_never_a_crash(self):
        good = X.current("rag")[0]
        for value in (None, {}, {**good, "when": []}, {**good, "effects": ["x"]}, {**good, "effects": [{"reason": 3}]},
                      {**good, "when": {"any": ["x"]}}):
            self.assertTrue(X.validate({}, {"rag": value, "own_model": X.current("own_model")[0]}), value)

    def test_the_evaluator_sees_what_a_rule_changes_and_the_other_reasons(self):
        seen = X.views({}, {"model_hosting": X.current("model_hosting")[0]})["model_hosting"]
        self.assertEqual(seen["PR.PS-01"]["with_this_rule"],
                         {"directness": "by_itself", "harm": "lets_in", "reach": "irreversible"})
        self.assertNotIn("with_this_rule", seen["MEASURE 2.7"])
        self.assertEqual(list(seen["MEASURE 2.7"]["reasons_of_other_entries"]), ["You build your own model"])

    def test_a_raise_that_does_nothing_and_a_ceiling_that_moves_are_flagged(self):
        for item in X.all_ids():
            self.assertEqual(X.flags(item, X.current(item)[0]), [], item)
        value = copy.deepcopy(X.current("rag")[0])
        value["effects"][0]["change"] = {"reach": "irreversible"}   # PR.AA is irreversible already
        self.assertIn("does nothing", X.flags("rag", value)[0])
        value = copy.deepcopy(X.current("base_model")[0])
        value["effects"][0]["change"] = {"directness": "by_itself", "harm": "lets_in", "reach": "irreversible"}
        self.assertIn("priority of MAP 4 from Medium to Critical", X.flags("base_model", value)[0])

    def test_store_changes_only_the_entry_and_keeps_the_layout(self):
        before = json.loads(P.EXPOSURE_RULES.read_text(encoding="utf-8"))
        value = X.current("rag")[0]
        value["name"] = "Your AI reads your data"
        X.store({"rag": {"value": value, "decided_by": "human"}})
        text = P.EXPOSURE_RULES.read_text(encoding="utf-8")
        after = json.loads(text)
        self.assertEqual(after["ai_usages"]["rag"]["name"], "Your AI reads your data")
        self.assertEqual(X.dumps(after), text)
        after["ai_usages"]["rag"] = before["ai_usages"]["rag"]
        self.assertEqual(after, before)

    def test_a_new_entry_is_missing_until_stored(self):
        X.CONFIG["new_entries"]["robots"] = {"group": "ai_usages", "about": "The AI moves robots"}
        try:
            self.assertEqual(X.missing_ids(), ["robots"])
            self.assertEqual(X.prepare(["robots"])["items"]["robots"], {"about": "The AI moves robots", "stored": None})
            X.store({"robots": {"value": X.current("rag")[0], "decided_by": "human"}})
            self.assertEqual(X.missing_ids(), [])
            self.assertEqual(X.all_ids()[7:9], ["base_model", "robots"])
        finally:
            del X.CONFIG["new_entries"]["robots"]

    def test_the_review_sheet_shows_an_entry_in_words(self):
        text = X.show(X.current("shadow_ai")[0])
        self.assertIn("When: ai_in_use = some and no AI usage listed", text)
        self.assertIn("raises (reach irreversible)", text)
        self.assertIn("GOVERN 1.6: only explains.", text)

    def test_the_eval_set_has_every_planted_mistake(self):
        cases = X.eval_cases()
        planted = [c for c in cases if c["source"] == "planted"]
        self.assertEqual(len(cases) - len(planted), 10)
        self.assertEqual({k: sum(c["kind"] == k for c in planted) for k in X.PLANT},
                         {k: len(p["cases"]) for k, p in X.PLANT.items()})
        for c in planted:
            self.assertNotEqual(c["value"], X.current(c["item"])[0])

    def test_no_evaluator_gets_two_cases_of_one_item(self):
        cases = {f"c{n}": c["item"] for n, c in enumerate(X.eval_cases())}
        for size in (1, 4, 10, 100):
            parts = H.eval_parts(cases, size)
            self.assertEqual(sorted(x for p in parts for x in p), sorted(cases))
            for p in parts:
                self.assertLessEqual(len(p), size)
                self.assertEqual(len({cases[x] for x in p}), len(p))


if __name__ == "__main__":
    unittest.main()
