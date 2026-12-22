"""The AI RMF mapping harness's hooks (scripts/mapping_harness.py), on a small mapping of its own in a temp folder, with
the frozen AI areas and mapping rules; the real files are never written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ai_mapping as M  # noqa: E402
import harness as H  # noqa: E402
import mapping_harness as X  # noqa: E402


def row(sid: str, why: str = "", **more) -> dict:
    return {"function": sid.split(" ")[0], "subcategory": sid, "why": why or f"What {sid} asks of this area is done in practice.",
            "status": "pass", "decided_by": "human", **more}


AREAS = {"agent": ["MAP 1.1", "MAP 5.1", "MEASURE 2.7", "MEASURE 2.8", "MANAGE 2.4", "MANAGE 4.3"],
         "hosting": ["MAP 1.1", "MEASURE 2.8", "MANAGE 2.3"]}


class MappingHarness(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = M.AI_MAPPING
        M.AI_MAPPING = self.tmp / "mapping.json"
        inp = M_inputs()
        doc = {"areas": {a: {"recorded_on": "2026-12-01", "inputs": M.mapping_input_hashes(inp, a),
                             "rows": [row(s) for s in ids], "no_question": []} for a, ids in AREAS.items()}}
        doc["areas"]["agent"]["rows"][1]["also_covers"] = ["MAP 3.2"]
        doc["areas"]["agent"]["removed_by_human"] = ["MAP 3.2", "MEASURE 2.9"]
        self.write(doc)

    def tearDown(self):
        M.AI_MAPPING = self.saved
        shutil.rmtree(self.tmp)

    def write(self, doc):
        M.AI_MAPPING.write_text(json.dumps(doc), encoding="utf-8")

    def entry(self, area="agent") -> dict:
        return json.loads(M.AI_MAPPING.read_text(encoding="utf-8"))["areas"][area]

    def problems(self, item: str, change) -> str:
        value = copy.deepcopy(X.current(item)[0])
        change(value)
        return " | ".join(X.validate({}, {item: value}))

    def test_an_item_is_one_area_in_one_function(self):
        self.assertEqual(len(X.all_ids()), 14 * 3)
        value, who = X.current("agent MAP")
        self.assertEqual(value["rows"][1], {"subcategory": "MAP 5.1", "why": row("MAP 5.1")["why"], "also_covers": ["MAP 3.2"]})
        self.assertEqual(who, "human")
        self.assertEqual(X.current("input MAP"), (None, None))
        self.assertEqual(len(X.missing_ids()), 12 * 3)
        self.assertEqual(X.validate({}, {i: X.current(i)[0] for i in X.all_ids() if X.current(i)[0]}), [])

    def test_an_item_with_a_row_an_agent_decided_is_not_the_persons(self):
        doc = json.loads(M.AI_MAPPING.read_text(encoding="utf-8"))
        doc["areas"]["agent"]["rows"][0]["decided_by"] = "agent"
        self.write(doc)
        self.assertEqual((X.current("agent MAP")[1], X.current("agent MANAGE")[1]), ("agent", "human"))

    def test_an_area_whose_own_row_changed_is_missing(self):
        doc = json.loads(M.AI_MAPPING.read_text(encoding="utf-8"))
        doc["areas"]["hosting"]["inputs"]["area"] = "another scope"
        self.write(doc)
        self.assertEqual([i for i in X.missing_ids() if i.startswith(("agent", "hosting"))],
                         ["hosting MAP", "hosting MEASURE", "hosting MANAGE"])

    def test_the_script_refuses_what_it_can_decide(self):
        add = lambda *rows: lambda v: v["rows"].extend(  # noqa: E731
            {"subcategory": s, "why": w, **k} for s, w, k in rows)
        good = "What this asks of agents is done."
        for item, change, what in (
                ("agent MAP", add(("MAP 9.9", good, {})), "is not an AI RMF subcategory"),
                ("agent MAP", add(("MANAGE 2.2", good, {})), "is not a MAP subcategory"),
                ("agent MAP", add(("MAP 1.3", good, {})), "is foundation"),
                ("agent MAP", add(("MAP 1.1", good, {})), "appears twice"),
                ("agent MAP", add(("MAP 2.2", "short", {})), "why must say"),
                ("agent MAP", add(("MAP 2.2", good, {"also_covers": []})), "leave also_covers out"),
                ("agent MAP", add(("MAP 2.2", good, {"also_covers": ["MAP 1.1"]})), "has its own row"),
                ("agent MAP", add(("MAP 2.2", good, {"also_covers": ["MANAGE 2.4"]})), "has its own row"),   # another function's
                ("agent MAP", lambda v: (v["rows"][1].pop("also_covers"), add(("MAP 3.2", good, {}))(v)), "one row rates the harm"),
                ("agent MAP", add(("MAP 2.2", good, {"impact": ["data"]})), "a row holds"),
                ("agent MAP", lambda v: v["rows"].clear(), "needs rows, or an empty list"),
                ("agent MAP", lambda v: v.update(no_question="Nothing to ask about agents here."), "never both"),
                ("agent MEASURE", lambda v: v["rows"].pop(), "'audit trail' missing"),
                ("agent MANAGE", lambda v: v["rows"].pop(), "'incident response' missing")):
            self.assertIn(what, self.problems(item, change), what)

    def test_a_malformed_draft_is_a_problem_never_a_crash(self):
        for value in (None, {}, [], {"rows": None}, {"rows": ["x"]}, {"rows": [{"subcategory": 3, "why": "x"}]},
                      {"rows": [{"subcategory": "MAP 1.1", "why": None}]}, {"rows": [], "other": 1}):
            self.assertTrue(X.validate({}, {"agent MAP": value}), value)

    def test_the_area_is_checked_with_the_other_functions_of_the_same_draft(self):
        measure = {"rows": [r for r in X.current("agent MEASURE")[0]["rows"] if r["subcategory"] != "MEASURE 2.8"]}
        self.assertIn("'audit trail' missing", " ".join(X.validate({}, {"agent MEASURE": measure})))
        manage = copy.deepcopy(X.current("agent MANAGE")[0])
        manage["rows"].append({"subcategory": "MANAGE 4.1", "why": "Changes to agents are logged after launch."})
        self.assertEqual(X.validate({}, {"agent MEASURE": measure, "agent MANAGE": manage}), [])

    def test_a_new_area_can_be_drafted_one_function_at_a_time(self):
        value = {"rows": [{"subcategory": "MAP 2.2", "why": "Where prompts and files go is documented."}]}
        self.assertEqual(X.validate({}, {"input MAP": value}), [])

    def test_only_the_drafter_gets_what_would_give_a_planted_mistake_away(self):
        h = H.Harness(X.NAME)
        batch = X.prepare(["agent MAP"])
        given = batch["items"]["agent MAP"]
        self.assertEqual(given["removed_by_person"], ["MAP 3.2"])
        self.assertEqual(set(given["rest_of_area"]), {"MEASURE", "MANAGE"})
        self.assertNotIn("MAP 1.3", batch["context"]["subcategories"]["MAP"])
        self.assertNotIn("impact", batch["context"]["areas"]["agent"])
        value = given["stored"]
        seen = X.views(batch, {"agent MAP": value})["agent MAP"]
        shown = H.eval_item(h, given, value, seen)
        self.assertEqual(set(shown["input"]), {"area", "function", "required_checks"})
        self.assertEqual(set(shown["as_seen"]["rest_of_area"]), {"MEASURE", "MANAGE"})

    def test_the_evaluator_sees_the_other_functions_as_drafted(self):
        new = {"rows": [{"subcategory": "MANAGE 4.3", "why": "Agent incidents are handled in a new way."}]}
        seen = X.views({}, {"agent MAP": X.current("agent MAP")[0], "agent MANAGE": new})
        self.assertEqual(seen["agent MAP"]["rest_of_area"]["MANAGE"], new)

    def test_store_changes_only_its_function_and_remembers_what_a_person_removed(self):
        before = self.entry()
        X.store({"agent MAP": {"value": {"rows": [{"subcategory": "MAP 3.2", "why": "The harm agents can do is rated."},
                                                  {"subcategory": "MAP 1.6", "why": "What an agent may do is agreed first."}]},
                               "decided_by": "human"}})
        after = self.entry()
        self.assertEqual([r["subcategory"] for r in after["rows"]],
                         ["MAP 1.6", "MAP 3.2", "MEASURE 2.7", "MEASURE 2.8", "MANAGE 2.4", "MANAGE 4.3"])
        self.assertEqual(after["rows"][2:], before["rows"][2:])
        self.assertEqual(after["removed_by_human"], ["MAP 1.1", "MAP 5.1", "MEASURE 2.9"])   # MAP 3.2 is back
        self.assertEqual({(r["status"], r["decided_by"]) for r in after["rows"]}, {("pass", "human")})
        self.assertEqual(self.entry("hosting")["rows"], [row(s) for s in AREAS["hosting"]])

    def test_store_a_function_with_no_question_and_back(self):
        X.store({"hosting MAP": {"value": {"rows": [], "no_question": "Nothing about hosting to map."}, "decided_by": "human"}})
        self.assertEqual(self.entry("hosting")["no_question"], [{"function": "MAP", "reason": "Nothing about hosting to map."}])
        self.assertEqual(X.current("hosting MAP")[0], {"rows": [], "no_question": "Nothing about hosting to map."})
        X.store({"hosting MAP": {"value": {"rows": [{"subcategory": "MAP 1.1", "why": "Where it runs is known."}]}, "decided_by": "human"}})
        self.assertEqual(self.entry("hosting")["no_question"], [])

    def test_the_review_sheet_says_what_a_draft_changes(self):
        value = X.current("agent MAP")[0]
        self.assertEqual(X.flags("agent MAP", value), [])
        value["rows"] = [{"subcategory": "MAP 3.2", "why": "The harm agents can do is rated."},
                         {"subcategory": "MAP 1.1", "why": "Another purpose of the agents is written down."}]
        text = " ".join(X.flags("agent MAP", value))
        for said in ("adds MAP 3.2.", "drops MAP 5.1.", "rewords MAP 1.1.", "brings back MAP 3.2", "bank questions"):
            self.assertIn(said, text)
        self.assertIn("(also covers MAP 3.2)", X.show(X.current("agent MAP")[0]))
        self.assertEqual(X.show({"rows": [], "no_question": "Nothing here."}), "No question: Nothing here.")

    def test_a_planted_mistake_is_made_only_where_it_fits(self):
        value = X.current("agent MAP")[0]
        self.assertEqual([r["subcategory"] for r in X._planted(value, {"drop": ["MAP 1.1"]})["rows"]], ["MAP 5.1"])
        self.assertNotIn("also_covers", X._planted(value, {"set": {"MAP 5.1": {"also_covers": None}}})["rows"][1])
        self.assertEqual(X._planted(value, {"no_question": "Nothing."}), {"rows": [], "no_question": "Nothing."})
        added = X._planted(value, {"add": [{"subcategory": "MAP 2.2", "why": "x"}]})
        self.assertEqual([r["subcategory"] for r in added["rows"]], ["MAP 1.1", "MAP 2.2", "MAP 5.1"])
        for p in ({"drop": ["MAP 2.2"]}, {"set": {"MAP 2.2": {"why": "x"}}}, {"add": [{"subcategory": "MAP 1.1", "why": "x"}]}):
            self.assertIsNone(X._planted(value, p), p)
        self.assertEqual(value, X.current("agent MAP")[0])   # the accepted item itself is never changed

    def test_no_evaluator_gets_two_cases_of_one_area(self):
        items = [i for i in X.all_ids() for _ in range(2)]
        groups = {f"c{n}": X.eval_group(i) for n, i in enumerate(items)}
        for part in H.eval_parts(groups, 6):
            self.assertEqual(len({groups[c] for c in part}), len(part))


def M_inputs() -> dict:
    from ai_bank_common import load_inputs
    return load_inputs()


if __name__ == "__main__":
    unittest.main()
