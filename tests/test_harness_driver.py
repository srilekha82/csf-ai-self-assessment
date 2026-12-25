"""The driver (scripts/harness_driver.py) with a made-up LiteLLM in place of the real one: no model is called and nothing leaves
the computer. The stores are test_harness.py's temp folder. A whole run, a bad reply handed back, a run interrupted and carried
on, the limits, a refused model, an exam; and that only the driver touches LiteLLM."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import contextlib
import copy
import io
import json
import os
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import config  # noqa: E402
import harness as H  # noqa: E402
import harness_driver as D  # noqa: E402
import rows_harness as R  # noqa: E402
import test_harness as T  # noqa: E402

ROWS = "questionnaire_rows"
SECRET, ADDRESS = "sk-a-made-up-key", "http://address.invalid:1234"


class FakeLiteLLM(types.ModuleType):
    """Answers as reply(model, input) says; every call is kept in `calls`."""

    def __init__(self, reply, cost=0.01, reported=lambda model: f"{model}-2026"):
        super().__init__("litellm")
        self.reply, self.cost, self.reported, self.calls = reply, cost, reported, []

    def completion(self, **call):
        self.calls.append(call)
        first = re.search(r"=== File: \S+ ===\n(.*?)\n=== End of", call["messages"][1]["content"], re.S).group(1)
        text = self.reply(call["model"], json.loads(first))
        if isinstance(text, BaseException):
            raise text
        message = types.SimpleNamespace(content=text if isinstance(text, str) else json.dumps(text))
        return types.SimpleNamespace(
            model=self.reported(call["model"]), choices=[types.SimpleNamespace(message=message, finish_reason="stop")],
            usage=types.SimpleNamespace(prompt_tokens=1000, completion_tokens=100), _hidden_params={"response_cost": self.cost})


def good(model: str, inp: dict):
    """The stored rows as drafted; every check passes."""
    return {i: R.current(i)[0] for i in inp["items"]} if model == "fake/drafter" else T.verdicts(inp["items"])


class Driver(unittest.TestCase):
    tearDown = T.HarnessRun.tearDown

    def setUp(self):
        T.HarnessRun.setUp(self)
        self.settings = json.loads(config.HARNESS_MODELS.read_text(encoding="utf-8"))
        H.REGISTRY["harnesses"][ROWS].update(batch_size=1, after_store=[f'"{sys.executable}" -c "print(1)"'])
        for patch in (mock.patch.object(D, "read_json", lambda path: self.settings),
                      mock.patch.dict(os.environ, {D.ADDRESS: ADDRESS, D.KEY: SECRET})):
            patch.start()
            self.addCleanup(patch.stop)

    def drive(self, fake: FakeLiteLLM, *argv) -> tuple[int, str]:
        """(exit code, everything said) of one driver command."""
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"litellm": fake}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = D.main(list(argv))
            except SystemExit as e:
                code = 1
                out.write(str(e.code))
        return code, out.getvalue()

    def run_rows(self, fake: FakeLiteLLM, tag: str = "t") -> tuple[int, str]:
        return self.drive(fake, "run", ROWS, "--tag", tag, "--ids", "GOVERN 1.1", "MAP 1.1", "--replace-human")

    def examined(self, prompts=None, reported: str = "fake/evaluator-2026", passed=(True, True, True)) -> None:
        """An exam of the evaluator on record."""
        h = H.Harness(ROWS)
        for ok in passed:
            H.save_result(h, {"harness": ROWS, "evaluator_model": "fake/evaluator", "size": "full", "cases_sha": "x",
                              "prompts": prompts or h.evaluator_prompts_now(), "gate": {"limits": {}, "passed": ok},
                              "used": [{"reported_model": reported}]})

    def record(self) -> dict:
        return json.loads((config.AI_BUILD / "judgement_log" / f"{ROWS}.json").read_text(encoding="utf-8"))

    def test_a_full_run_and_what_each_agent_sees(self):
        self.examined()

        def reply(model, inp):
            if model == "fake/drafter":
                return good(model, inp)
            fail = {} if "GOVERN 1.1" in inp["items"] or "turn1_draft" in inp["items"]["MAP 1.1"] else \
                {"MAP 1.1": {"6": "theme 2 reads as a fragment"}}
            return "```json\n" + json.dumps(T.verdicts(inp["items"], fail)) + "\n```"   # a code fence is taken off
        fake = FakeLiteLLM(reply)
        code, said = self.run_rows(fake)
        self.assertEqual(code, 0, said)
        self.assertIn("2 of 2 items stored", said)
        self.assertIn("the commands after it passed", said)
        self.assertEqual([c["model"] for c in fake.calls], ["fake/drafter"] * 2 + ["fake/evaluator"] * 2 + ["fake/drafter", "fake/evaluator"])
        self.assertEqual({(c["api_base"], c["api_key"], c["num_retries"]) for c in fake.calls}, {(ADDRESS, SECRET, 0)})
        cfg = R.CONFIG["prompts"]
        drafter = (ROOT / cfg["drafter"]).read_text(encoding="utf-8")
        for c in fake.calls:
            system, user = (m["content"] for m in c["messages"])
            role = c["model"].split("/")[1]
            self.assertEqual(system, (ROOT / cfg[role]).read_text(encoding="utf-8"))
            for rules in cfg["rules"]:
                self.assertIn((ROOT / rules).read_text(encoding="utf-8"), user)
            if role == "evaluator":
                self.assertNotIn(drafter, user)
                self.assertNotIn('"stored"', user)
            self.assertNotIn(str(config.AI_BUILD), user)   # a folder name would tell an evaluator what the run is
        self.assertEqual([(u["role"], u["reported_model"], u["calls"], u["tokens_in"], u["cost_usd"]) for u in self.record()["used"]],
                         [("drafter", "fake/drafter-2026", 3, 3000, 0.03), ("evaluator", "fake/evaluator-2026", 3, 3000, 0.03)])
        self.assertEqual(self.stored()["MAP 1.1"]["decided_by"], "agent")

    stored = T.HarnessRun.stored

    def test_a_bad_reply_is_handed_back_with_its_problems(self):
        self.examined()
        bad = [{"GOVERN 1.1": {"GOVERN 1.1": {"bank": "foundation", "bullets": [{"text": "x", "from": ["one", 2]}]}}}, "Sorry, here you go \ud800"]
        fake = FakeLiteLLM(lambda m, i: bad.pop(0) if bad and "GOVERN 1.1" in i["items"] else good(m, i))
        code, said = self.run_rows(fake)
        self.assertEqual(code, 0, said)
        again = [c["messages"][1]["content"] for c in fake.calls if "gen1_1_problems.json" in c["messages"][1]["content"]]
        self.assertEqual(len(again), 2)
        self.assertIn("not the format the prompt asks for", again[0])   # a shape the script cannot even check
        self.assertIn("not JSON", again[1])

        code, said = self.run_rows(FakeLiteLLM(lambda m, i: "never JSON"), "t2")
        self.assertEqual(code, 1)
        self.assertIn("still has problems", said)

    def test_an_interrupted_run_carries_on_where_it_stopped(self):
        self.examined()
        for problem, says in ((KeyboardInterrupt(), "interrupted"), (RuntimeError(f"{SECRET} refused by {ADDRESS}"), "RuntimeError")):
            with self.subTest(says):
                n = iter(range(9))
                fake = FakeLiteLLM(lambda m, i: problem if next(n) == 1 else good(m, i))   # the second call fails
                code, said = self.run_rows(fake, says)
                self.assertEqual(code, 1)
                self.assertIn(says, said)
                self.assertNotIn(SECRET, said)
                self.assertNotIn(ADDRESS, said)
                for f in self.tmp.rglob("*"):   # nor in any file: the replies, the logs
                    self.assertFalse(f.is_file() and SECRET.encode() in f.read_bytes(), f)
                rest = FakeLiteLLM(good)
                code, said = self.run_rows(rest, says)
                self.assertEqual(code, 0, said)
                self.assertEqual([c["model"] for c in rest.calls], ["fake/drafter"] + ["fake/evaluator"] * 2)   # not the first again
                self.assertEqual(sum(u["calls"] for u in self.record()["used"]), 4)

    def test_the_commands_after_a_run_are_not_lost(self):
        self.examined()
        with mock.patch.object(D, "passes", side_effect=KeyboardInterrupt):
            self.assertEqual(self.run_rows(FakeLiteLLM(good))[0], 1)
        fake = FakeLiteLLM(good)
        code, said = self.run_rows(fake)
        self.assertEqual((code, fake.calls), (0, []), said)
        self.assertIn("only finishing the earlier run", said)
        self.assertIn("the commands after it passed", said)
        H.REGISTRY["harnesses"][ROWS]["after_store"] = [f'"{sys.executable}" -c "raise SystemExit(1)"']
        self.assertEqual(self.run_rows(FakeLiteLLM(good), "t2")[0], 2)

    def test_the_run_stops_at_its_limit_and_goes_on_when_it_is_raised(self):
        self.examined()
        for cost, limit, raised in ((0.01, {"max_cost_usd": 0.02}, {"max_cost_usd": 1}),
                                    (None, {"max_run_tokens": 2200}, {"max_run_tokens": 10**6}),
                                    (0.0, {"max_run_tokens": 2200}, {"max_run_tokens": 10**6})):   # no price: not known
            with self.subTest(cost=cost):
                tag, fake = f"t{cost}", FakeLiteLLM(good, cost)
                self.settings.update(limit)
                code, said = self.run_rows(fake, tag)
                self.assertEqual((code, len(fake.calls)), (1, 2), said)
                self.assertIn("reached its limit", said)
                self.assertEqual("is not known" in said, not cost)
                self.assertEqual(self.run_rows(fake, tag)[0], 1)   # over restarts too: nothing more is asked
                self.assertEqual(len(fake.calls), 2)
                self.settings.update(raised)
                self.assertEqual(self.run_rows(fake, tag)[0], 0)
                self.assertEqual(self.record()["used"][0]["cost_usd"], 0.02 if cost else None)

    def test_a_model_without_a_passing_exam_on_these_prompts_is_refused(self):
        fake = FakeLiteLLM(good)
        for prepare, why in ((lambda: None, "has no exam"),
                             (lambda: self.examined(passed=(True, True)), "2 of the 3 runs"),
                             (lambda: self.examined(passed=(False,)), "did not pass"),
                             (lambda: self.examined(prompts=[{"path": "p", "sha": "old"}]), "prompts of questionnaire_rows changed")):
            prepare()
            code, said = self.run_rows(fake)
            self.assertEqual((code, fake.calls), (1, []), said)
            self.assertIn(why, said)
        self.assertFalse(H.Harness(ROWS).run_dir("t").exists())
        H.REGISTRY["harnesses"][ROWS]["always_review"] = True   # every draft waits for a person: only a warning
        code, said = self.run_rows(fake)
        self.assertEqual(code, 0, said)
        self.assertIn("WARNING", said)

    def test_only_the_harnesses_that_store_by_themselves_need_an_exam(self):
        self.assertEqual({n for n in H.REGISTRY["harnesses"] if not H.Harness(n).always_review}, {"ai_rmf_questions", ROWS})

    def test_a_run_never_changes_model(self):
        self.examined()
        names = iter(["one", "one", "another"])
        code, said = self.run_rows(FakeLiteLLM(good, reported=lambda m: next(names)))
        self.assertEqual(code, 1)
        self.assertIn("answered by another", said)   # not the model that passed the exam
        code, said = self.run_rows(FakeLiteLLM(good, reported=lambda m: "another" if "evaluator" in m else "one"))
        self.assertEqual(code, 1)                    # nor when the same command is given again
        self.assertIn("answered by another", said)
        code, said = self.run_rows(FakeLiteLLM(good, reported=lambda m: "fake/evaluator-2026" if "evaluator" in m else "one"))
        self.assertEqual(code, 0, said)              # the examined one is back
        self.assertEqual([(u["reported_model"], u["calls"], u.get("not_used")) for u in self.record()["used"]],
                         [("one", 2, None), ("another", 2, True), ("fake/evaluator-2026", 2, None)])
        self.run_rows(FakeLiteLLM(lambda m, i: KeyboardInterrupt()), "t3")
        self.settings["harnesses"][ROWS]["drafter"] = "fake/other"
        code, said = self.run_rows(FakeLiteLLM(good), "t3")
        self.assertIn("was started with the drafter fake/drafter", said)
        self.settings["harnesses"][ROWS]["drafter"] = ""
        self.assertIn("choose the models", self.run_rows(FakeLiteLLM(good), "t2")[1])

    def test_the_exam_never_carries_on_a_drafting_run(self):
        T.run("start", ROWS, "--tag", "exam", "--ids", "GOVERN 1.1", "--replace-human", "--drafter-model", "fake/drafter",
              "--evaluator-model", "fake/evaluator")
        fake = FakeLiteLLM(good)
        code, said = self.drive(fake, "exam", ROWS)
        self.assertEqual((code, fake.calls), (1, []), said)
        self.assertIn("another kind of run", said)

    def eval_set(self) -> dict:
        """A small eval set with planted mistakes and one real one; {its case id: a check it fails on}."""
        R.CONFIG.update(eval_accepted=1, eval_planted_per_kind=1)
        T.run("eval-build", ROWS)
        value = copy.deepcopy(R.current("MAP 1.1")[0])
        value["MAP 1.1"]["bullets"][0]["text"] = "what a person sent back"
        H.add_human_cases(H.Harness(ROWS), [{"item": "MAP 1.1", "value": value, "source": "human", "note": "redraft",
                                            "expected": {"verdict": "fail", "checks": []}}])
        cases = json.loads((config.EVALS / ROWS / "cases.json").read_text(encoding="utf-8"))["cases"]
        return {c["id"]: (c["expected"]["checks"] or ["7"])[0] for c in cases if c["expected"]["verdict"] == "fail"}

    def test_an_exam_is_three_runs_that_all_pass_kept_per_model(self):
        wrong = self.eval_set()
        judge = lambda m, i: T.verdicts(i["items"], {c: {k: "found"} for c, k in wrong.items()})  # noqa: E731
        code, said = self.drive(FakeLiteLLM(judge), "exam", ROWS)   # allowed with no exam before it
        self.assertEqual(code, 0, said)
        self.assertIn("passed its exam", said)
        self.assertIn("real 1/1", said)
        h = H.Harness(ROWS)
        exam = h.exam("fake/evaluator")
        self.assertEqual((len(exam["runs"]), exam["passed"], H.no_exam(h, "fake/evaluator")), (3, True, None))
        self.assertEqual(exam["runs"][0]["mistakes"]["real"], {"cases": 1, "caught": 1, "rate": 1.0})
        self.assertEqual(exam["runs"][0]["mistakes"]["planted"]["cases"], len(wrong) - 1)
        self.assertEqual(exam["runs"][0]["used"][0]["reported_model"], "fake/evaluator-2026")

        self.settings["harnesses"][ROWS]["evaluator"] = "fake/lazy"   # another model, which finds nothing wrong
        code, said = self.drive(FakeLiteLLM(good), "exam", ROWS, "--quick")
        self.assertEqual(code, 0, said)
        self.assertEqual(h.exam("fake/lazy")["runs"], [])            # a quick run is no exam
        code, said = self.drive(FakeLiteLLM(good), "exam", ROWS)
        self.assertEqual(code, 2, said)
        self.assertIn("did not pass", said)
        self.assertTrue(h.exam("fake/evaluator")["passed"])          # still there

    def test_one_failed_run_fails_the_exam_and_a_finished_one_is_not_topped_up(self):
        self.examined(passed=(True, False, True))
        h = H.Harness(ROWS)
        self.assertIn("did not pass", H.no_exam(h, "fake/evaluator"))
        self.examined(passed=(True,))
        self.assertEqual(len(h.exam("fake/evaluator")["runs"]), 1)
        self.assertNotEqual(h.result_name("a/b"), h.result_name("a-b"))   # two models, two files

    def test_an_interrupted_exam_carries_on(self):
        wrong = self.eval_set()
        H.REGISTRY["harnesses"][ROWS]["batch_size"] = 100
        n = iter(range(1000))
        judge = lambda m, i: KeyboardInterrupt() if next(n) == 5 else T.verdicts(i["items"], {c: {k: "x"} for c, k in wrong.items()})  # noqa: E731
        fake = FakeLiteLLM(judge)
        self.assertEqual(self.drive(fake, "exam", ROWS)[0], 1)
        code, said = self.drive(fake, "exam", ROWS)
        self.assertEqual(code, 0, said)
        self.assertEqual(len(H.Harness(ROWS).exam("fake/evaluator")["runs"]), 3)

    def test_a_prompt_changed_during_an_exam_counts_for_nothing(self):
        self.eval_set()
        self.drive(FakeLiteLLM(lambda m, i: KeyboardInterrupt()), "exam", ROWS)
        with mock.patch.object(H.Harness, "evaluator_prompts_now", lambda h: [{"path": "p", "sha": "new"}]):
            code, said = self.drive(FakeLiteLLM(good), "exam", ROWS)
        self.assertEqual(code, 1)
        self.assertIn("changed since this eval run started", said)

    def test_a_file_a_prompt_names_goes_with_it_and_never_a_drafter_s(self):
        h = H.Harness(ROWS)
        extra = R.CONFIG["prompts"]["rules"][0]
        prompt = self.tmp / "prompt.md"
        prompt.write_text(f"Read `{extra}` and `no/such.md`.", encoding="utf-8")
        self.assertEqual(D.named_files(h, "evaluator", str(prompt), []), [extra])
        self.assertEqual(D.named_files(h, "evaluator", str(prompt), [extra]), [])
        prompt.write_text(f"Read `{R.CONFIG['prompts']['drafter']}`.", encoding="utf-8")
        with self.assertRaises(D.Stop):
            D.named_files(h, "evaluator", str(prompt), [])
        for name in H.REGISTRY["harnesses"]:   # today every prompt's files are in its input
            h = H.Harness(name)
            for role in ("drafter", "evaluator"):
                self.assertEqual(D.named_files(h, role, h.cfg["prompts"][role], H.rules_files(h.cfg)), [], name)


class LiteLLMStaysHere(unittest.TestCase):
    def test_no_other_script_uses_it(self):
        uses = [p.name for p in (ROOT / "scripts").rglob("*.py") if re.search("litellm", p.read_text(encoding="utf-8"), re.I)]
        self.assertEqual(uses, ["harness_driver.py"])

    def test_it_is_pinned_for_the_maintainer_only_and_never_to_the_release_with_malware(self):
        self.assertNotIn("litellm", (ROOT / "requirements.txt").read_text(encoding="utf-8").lower())
        lines = [x.strip() for x in (ROOT / "requirements-maintain.txt").read_text(encoding="utf-8").splitlines()]
        pins = [x for x in lines if x.lower().startswith("litellm")]
        self.assertEqual(len(pins), 1)
        self.assertRegex(pins[0], r"^litellm==\d+\.\d+\.\d+$")
        self.assertNotEqual(pins[0], "litellm==1.107.0")


if __name__ == "__main__":
    unittest.main()
