"""The category profiles harness's hooks (scripts/profiles_harness.py) and a run where every change waits for a person
(always_review), on temporary copies of the frozen category profiles; the real files are never written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import config  # noqa: E402
import harness as H  # noqa: E402
import priority as P  # noqa: E402
import profiles_harness as F  # noqa: E402
import openpyxl  # noqa: E402

NAME = "category_profiles"


def run(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        sys.argv = ["harness.py", *argv]
        H.main()
    return out.getvalue()


def step(tag: str) -> dict:
    return json.loads(run("next", NAME, "--tag", tag))


def answer(agents_step: dict, make) -> None:
    for t in agents_step["tasks"]:
        inp = json.loads(Path(t["inputs"][0]).read_text(encoding="utf-8"))
        Path(t["output"]).write_text(json.dumps(make(inp)), encoding="utf-8")


def verdicts(items, fail: dict | None = None) -> dict:
    return {i: {"checks": {c: ({"verdict": "fail", "reason": fail[i][c]} if c in (fail or {}).get(i, {})
                               else {"verdict": "pass"}) for c in F.CONFIG["checks"]}} for i in items}


class ProfilesHarness(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = dict(config.CATEGORY_PROFILES), config.SCORING_BUILD, config.PROFILES_REVIEW_XLSX, config.EVALS
        for fw, path in self.saved[0].items():
            doc = json.loads(path.read_text(encoding="utf-8"))
            for prof in doc["categories"].values():
                prof["decided_by"] = "human"
            for exc in doc["exceptions"].values():   # the frozen reasons may hold framework codes
                exc["reason"] = F.CODES.sub("another control", exc["reason"])
            copy_ = self.tmp / f"{fw}.json"
            copy_.write_text(json.dumps(doc), encoding="utf-8")
            config.CATEGORY_PROFILES[fw] = copy_   # the one dict every script holds
        config.SCORING_BUILD, config.PROFILES_REVIEW_XLSX = self.tmp / "build", self.tmp / "review.xlsx"
        config.EVALS = self.tmp / "evals"

    def tearDown(self):
        config.CATEGORY_PROFILES.update(self.saved[0])
        config.SCORING_BUILD, config.PROFILES_REVIEW_XLSX, config.EVALS = self.saved[1:]
        shutil.rmtree(self.tmp)

    def stored(self, fw: str = "csf") -> dict:
        return json.loads(config.CATEGORY_PROFILES[fw].read_text(encoding="utf-8"))

    def problems(self, item: str, change) -> str:
        value = copy.deepcopy(F.current(item)[0])
        change(value)
        return " | ".join(F.validate(F.prepare([item]), {item: value}))

    def test_every_stored_category_passes_the_script(self):
        ids = F.all_ids()
        self.assertEqual(len(ids), 41)
        self.assertEqual(F.validate(F.prepare(ids), {i: F.current(i)[0] for i in ids}), [])

    def test_the_script_refuses_what_it_can_decide(self):
        for item, change, what in (
                ("DE.AE", lambda v: v.pop("harm"), "harm is given for by_itself"),
                ("ID.AM", lambda v: v.update(harm="lets_in"), "harm is given for by_itself"),
                ("ID.AM", lambda v: v.update(reach="far"), "reach must be one of"),
                ("PR.DS", lambda v: v.update(line="If {people} are not protected, harm follows."), "['people']"),
                ("ID.AM", lambda v: v.update(line="If DE.CM-01 is missing, harm follows."), "'DE.CM-01'"),
                ("DE.AE", lambda v: v["exceptions"]["DE.AE-07"].update(reason=" "), "needs its reason"),
                ("DE.AE", lambda v: v["exceptions"]["DE.AE-07"].update(reason="Like MANAGE 4"), "'MANAGE 4'"),
                ("DE.AE", lambda v: v["exceptions"]["DE.AE-07"].update(reach="outside"), "repeats what its category"),
                ("DE.AE", lambda v: v["exceptions"].update({"DE.CM-01": {"reach": "inside", "reason": "x"}}),
                 "not a subcategory of DE.AE")):
            self.assertIn(what, self.problems(item, change), item)

    def test_the_evaluator_never_sees_the_item_s_own_framework(self):
        batch = F.prepare(["PR.AA", "MANAGE 4"])
        self.assertTrue(all(c.split()[0] in ("GOVERN", "MEASURE") for c in batch["items"]["PR.AA"]["related"]))
        self.assertTrue(all("." in c for c in batch["items"]["MANAGE 4"]["related"]))
        for item in F.all_ids():
            self.assertTrue(F.prepare([item])["items"][item]["related"], item)

    def test_a_category_is_seen_as_clients_get_it(self):
        value = F.current("RC.RP")[0]
        seen = F.views({}, {"RC.RP": value})["RC.RP"]
        self.assertEqual(seen["highest_possible_priority"], "High")
        # by itself, outside; the bank: data 3, operations 3 -> High; the exception through others, inside -> Low
        self.assertEqual((seen["bank"]["priority"], seen["bank"]["exceptions"]["RC.RP-06"]), ("High", "Low"))
        self.assertIn("your customer service stays down longer", seen["bank"]["line"])

    def test_a_ceiling_that_moves_is_flagged_for_the_person(self):
        value = copy.deepcopy(F.current("RS.CO")[0])
        self.assertEqual(F.flags("RS.CO", value), [])
        value["reach"] = "irreversible"
        self.assertIn("from High to Critical", F.flags("RS.CO", value)[0])

    def test_every_change_waits_for_a_person_and_a_pass_stores_it(self):
        before = self.stored()
        run("start", NAME, "--tag", "t", "--ids", "RS.CO", "RS.AN", "RC.CO", "--drafter-model", "d",
            "--evaluator-model", "e")   # no --replace-human: only the person's own pass replaces anything
        good = {i: F.current(i)[0] for i in ("RS.CO", "RS.AN", "RC.CO")}
        good["RS.CO"]["reach"] = "irreversible"
        good["RC.CO"]["line"] = "If people are not told, {people} cannot plan."
        answer(step("t"), lambda inp: good)
        evaluator = step("t")
        self.assertNotIn("moves the category", Path(evaluator["tasks"][0]["inputs"][0]).read_text(encoding="utf-8"))
        answer(evaluator, lambda inp: verdicts(inp["items"]))
        s = step("t")
        self.assertIn("0 of 3 items stored; 3 passed the evaluator, 1 of them unchanged; 2 waiting", s["summary"])
        self.assertNotIn("then", s)
        self.assertEqual(self.stored(), before)

        wb = openpyxl.load_workbook(config.PROFILES_REVIEW_XLSX)
        ws = wb["Review"]
        lines = {r[0].value: r for r in ws.iter_rows(min_row=2)}
        self.assertEqual(set(lines), {"RS.CO", "RC.CO"})
        self.assertIn("Passes the evaluator", lines["RS.CO"][4].value)
        self.assertIn("from High to Critical", lines["RS.CO"][4].value)
        lines["RS.CO"][6].value, lines["RC.CO"][6].value = "keep_old", "pass"
        wb.save(config.PROFILES_REVIEW_XLSX)
        run("review", "import", NAME)
        after = self.stored()
        self.assertEqual(after["categories"]["RC.CO"]["line"], "If people are not told, {people} cannot plan.")
        self.assertEqual(after["categories"]["RC.CO"]["decided_by"], "human")
        after["categories"]["RC.CO"] = before["categories"]["RC.CO"]
        self.assertEqual(after, before)   # nothing else moved, exceptions included

    def test_the_eval_set_has_every_kind_of_mistake_and_only_cases_the_script_accepts(self):
        cases = F.eval_cases()
        planted = [c for c in cases if c["source"] == "planted"]
        self.assertEqual({k: sum(c["kind"] == k for c in planted) for k in F.PLANT},
                         {k: F.CONFIG["eval_planted_per_kind"] for k in F.PLANT})
        self.assertEqual({c for p in planted for c in p["expected"]["checks"]}, {"1", "2", "3", "4", "5", "6"})
        accepted = {c["item"] for c in cases if c["source"] == "accepted"}
        self.assertFalse(accepted & {c["item"] for c in planted})
        for c in planted:
            self.assertNotEqual(c["value"], F.current(c["item"])[0])

    def test_a_category_with_a_code_in_its_text_is_no_gold(self):
        doc = self.stored()
        doc["exceptions"]["DE.AE-07"]["reason"] = "Like ID.IM"
        config.CATEGORY_PROFILES["csf"].write_text(json.dumps(doc), encoding="utf-8")
        self.assertNotIn("DE.AE", {c["item"] for c in F.eval_cases()})

    def test_scoring_ignores_who_decided(self):
        client = P.Client({"data_sensitivity": ["ip"], "ai_in_use": "none"}, [], P.load())
        self.assertEqual(client.outcome("PR.DS-01")["priority"], "Critical")


if __name__ == "__main__":
    unittest.main()
