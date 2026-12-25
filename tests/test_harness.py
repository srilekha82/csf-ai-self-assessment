"""The one harness process (scripts/harness.py) with the questionnaire rows harness (scripts/rows_harness.py): a run
from start to record with stand-in agents, the script's checks sending a file back, the review sheet and its import,
a person's decisions kept, and an eval run scored. Every store is a temp folder; the banks are small ones made here
from three frozen rows (tests/fixtures/harness/rows.json), so the real banks and rows are never read or written."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import config  # noqa: E402
import harness as H  # noqa: E402
import rows_harness as R  # noqa: E402
import openpyxl  # noqa: E402

ROWS = ["GOVERN 1.1", "GOVERN 1.3", "MAP 1.1"]   # a foundation row, one with a row joined into it, a themed area row
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "harness" / "rows.json"   # those rows, copied once


def make_store(tmp: Path) -> None:
    """questionnaire_rows.json with three rows (and what is joined into them), and banks with as many questions as
    each row accounts for: roles from the bullets that use them, every area question on one area."""
    full = json.loads(FIXTURE.read_text(encoding="utf-8"))
    lay = full["ai_rmf"]
    banks = {"foundation": {}, "areas": {}}
    for sid, spec in lay.items():
        n = max([x for b in spec["bullets"] for x in b["from"]] + [int(k) for k in spec.get("not_bullets", {})])
        qs = []
        for i in range(1, n + 1):
            roles = sorted({r for b in spec["bullets"] if i in b["from"] for r in b.get("roles", [])} - {"none"})
            q = {"question_text": f"How do you handle point {i} of {sid}?", "playbook_refs": [f"{sid} — suggested action 1"],
                 "roles": roles or ["consumer", "producer"], "producer_flags": []}
            if spec["bank"] == "areas":
                q["rows"] = [f"internal_process|{sid}"]
            qs.append(q)
        entry = {"status": "pass", "turns": 1, "questions": qs}
        if spec["bank"] == "areas":
            entry["rows"] = {f"internal_process|{sid}": {"area": "internal_process"}}
        banks[spec["bank"]][sid] = entry
    (tmp / "banks").mkdir()
    for b, subs in banks.items():
        (tmp / "banks" / f"question_bank_ai_rmf_{b}.json").write_text(json.dumps({"bank": b, "subcategories": subs}),
                                                                       encoding="utf-8")
    (tmp / "rows.json").write_text(R.dumps({"description": full["description"], "ai_rmf": lay, "external": {}}),
                                   encoding="utf-8")


def run(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        sys.argv = ["harness.py", *argv]
        H.main()
    return out.getvalue()


def step(tag: str) -> dict:
    return json.loads(run("next", "questionnaire_rows", "--tag", tag))


def answer(agents_step: dict, make) -> None:
    """Stand in for every agent of an "agents" step: its output made from its input."""
    for t in agents_step["tasks"]:
        inp = json.loads(Path(t["inputs"][0]).read_text(encoding="utf-8"))
        Path(t["output"]).write_text(json.dumps(make(inp)), encoding="utf-8")


def verdicts(items, fail: dict | None = None) -> dict:
    """Every check passes but those in fail: {item: {check: reason}}, or {check: (reason, severity)}."""
    fail = fail or {}

    def one(f):
        reason, severity = f if isinstance(f, tuple) else (f, None)
        return {"verdict": "fail", "reason": reason, **({"severity": severity} if severity else {})}
    return {i: {"checks": {c: (one(fail[i][c]) if c in fail.get(i, {}) else {"verdict": "pass"})
                           for c in H.REGISTRY["harnesses"]["questionnaire_rows"]["checks"]}} for i in items}


class HarnessRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        make_store(self.tmp)
        self.saved = {"rows": R.AI_QUESTIONNAIRE_ROWS, "banks": R.AI_BANKS, "build": config.AI_BUILD,
                      "sheet": config.AI_ROWS_REVIEW_XLSX, "evals": config.EVALS, "cfg": copy.deepcopy(R.CONFIG),
                      "registry": copy.deepcopy(H.REGISTRY)}
        R.AI_QUESTIONNAIRE_ROWS, R.AI_BANKS = self.tmp / "rows.json", self.tmp / "banks"
        config.AI_BUILD, config.AI_ROWS_REVIEW_XLSX = self.tmp / "build", self.tmp / "review.xlsx"
        config.EVALS = self.tmp / "evals"

    def tearDown(self):
        R.AI_QUESTIONNAIRE_ROWS, R.AI_BANKS = self.saved["rows"], self.saved["banks"]
        config.AI_BUILD, config.AI_ROWS_REVIEW_XLSX = self.saved["build"], self.saved["sheet"]
        config.EVALS = self.saved["evals"]
        R.CONFIG.clear()
        R.CONFIG.update(self.saved["cfg"])
        H.REGISTRY.clear()
        H.REGISTRY.update(self.saved["registry"])
        shutil.rmtree(self.tmp)

    def write(self, agent_step: dict, data) -> None:
        (H.config.REPO_ROOT / agent_step["output"]).write_text(json.dumps(data), encoding="utf-8") \
            if not Path(agent_step["output"]).is_absolute() else Path(agent_step["output"]).write_text(json.dumps(data))

    def stored(self) -> dict:
        return json.loads((self.tmp / "rows.json").read_text(encoding="utf-8"))["ai_rmf"]

    def test_the_mechanics_of_the_stored_rows_pass(self):
        batch = R.prepare(ROWS)
        self.assertEqual(R.validate(batch, {i: R.current(i)[0] for i in ROWS}), [])
        self.assertEqual(set(batch["items"]["GOVERN 1.3"]["subcategories"]), {"GOVERN 1.3", "GOVERN 4.2"})
        self.assertEqual(R.current("GOVERN 1.1")[1], "human")

    def test_the_script_refuses_a_lost_bank_question_and_building_words_for_users(self):
        batch = R.prepare(["GOVERN 1.1"])
        value = copy.deepcopy(R.current("GOVERN 1.1")[0])
        value["GOVERN 1.1"]["bullets"].pop()
        value["GOVERN 1.1"]["bullets"][0]["text"] += " for the models you build"
        problems = R.validate(batch, {"GOVERN 1.1": value})
        self.assertTrue(any("bank questions" in p for p in problems), problems)
        self.assertTrue(any("building AI" in p for p in problems), problems)

    def test_the_script_refuses_ids_tags_long_cut_short_and_twice(self):
        batch = R.prepare(["GOVERN 1.1"])
        value = copy.deepcopy(R.current("GOVERN 1.1")[0])
        bs = value["GOVERN 1.1"]["bullets"]
        bs[0]["text"] = "as tested in MEASURE 2.6 " + bs[0]["text"]
        bs[1]["text"] = "[you use AI] " + bs[1]["text"]
        bs[2]["text"] = " ".join(["word"] * 26)
        bs[3]["text"] = bs[3]["text"] + " and"
        bs.append({**bs[4], "from": []})
        problems = " | ".join(R.validate(batch, {"GOVERN 1.1": value}))
        for what in ("'MEASURE 2.6'", "'[you use AI]'", "26 words", "cut short", "the same bullet twice"):
            self.assertIn(what, problems)

    def test_the_script_flags_what_it_cannot_decide(self):
        value = copy.deepcopy(R.current("GOVERN 1.1")[0])
        bs = value["GOVERN 1.1"]["bullets"]
        bs[1]["text"] = "where the requirements are recorded, linked to the AI systems they affect"
        self.assertEqual([h[:40] for h in R.hints(value)], ["GOVERN 1.1 bullet 2 may ask where it is "])
        bs[1]["text"] = "how the requirements are linked to the AI systems they affect"
        self.assertEqual(R.hints(value), [])
        bs[0]["text"] = "who owns the register of AI laws"
        hints = R.hints(value)
        self.assertEqual(len(hints), 1)
        self.assertIn("who does it", hints[0])

    def test_each_kind_of_client_sees_its_own_row(self):
        batch = R.prepare(["GOVERN 1.1"])
        seen = R.views(batch, {"GOVERN 1.1": R.current("GOVERN 1.1")[0]})["GOVERN 1.1"]
        self.assertEqual(set(seen), set(R.PERSONAS))
        spec = R.current("GOVERN 1.1")[0]["GOVERN 1.1"]
        self.assertEqual(seen["uses AI"]["question"], spec["question"]["consumer"])
        builder_only = [b["text"] for b in spec["bullets"] if b["roles"] == ["producer"]]
        self.assertTrue(builder_only)
        self.assertFalse(set(builder_only) & set(seen["uses AI"]["cover_in_your_answer"]))

    def test_a_person_s_row_is_refused_without_their_agreement(self):
        with self.assertRaises(SystemExit) as e:
            run("start", "questionnaire_rows", "--tag", "t", "--ids", "GOVERN 1.1", "--drafter-model", "d",
                "--evaluator-model", "e")
        self.assertIn("decided by a person", str(e.exception))

    def reword(self, sid: str, bank: str = "ai_rmf_foundation") -> None:
        """One bank question worded in another way, as a rebuilt bank would have it."""
        path = self.tmp / "banks" / f"question_bank_{bank}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["subcategories"][sid]["questions"][0]["question_text"] += " Tell us how often."
        path.write_text(json.dumps(doc), encoding="utf-8")

    def fingerprints(self) -> None:
        """Every row stored again as written from the banks as they are now, and one External AI row with them."""
        (self.tmp / "banks" / "question_bank_external.json").write_text(json.dumps({"subcategories": {
            i: {"questions": [{"question_text": f"How do you handle {i}?"}]} for i in ("PR.AA-02", "PR.AT-01")}}), encoding="utf-8")
        patch = mock.patch.object(R, "AI_BANK_EXTERNAL", self.tmp / "banks" / "question_bank_external.json")
        patch.start()
        self.addCleanup(patch.stop)
        R.store({i: {"value": R.current(i)[0], "decided_by": R.current(i)[1]} for i in ROWS})
        rows = json.loads((self.tmp / "rows.json").read_text(encoding="utf-8"))
        rows["external"] = {"PR.AA-02": {}, "PR.AT-01": {}}
        (self.tmp / "rows.json").write_text(json.dumps(rows), encoding="utf-8")
        for i, (_, today) in R.changed_external_rows().items():
            rows["external"][i]["written_from"] = today
        (self.tmp / "rows.json").write_text(json.dumps(rows), encoding="utf-8")

    def data_check(self) -> str:
        """What the data check (check_data.py) says of the rows in the temp folder; "" when it passes."""
        import check_data
        result = unittest.TestResult()
        for kind in ("ai_rmf", "external"):
            check_data.QuestionnaireRows(f"test_no_bank_question_changed_since_its_{kind}_row_was_written").run(result)
        self.assertEqual((result.testsRun, result.errors), (2, []))
        return "".join(text for _, text in result.failures)

    def test_a_reworded_bank_question_fails_the_check_and_lists_its_row(self):
        self.assertEqual(set(R.missing_ids()), set(ROWS))   # a row with no fingerprint counts as changed
        self.fingerprints()
        self.assertEqual((self.data_check(), R.missing_ids()), ("", []))
        self.assertNotIn("written_from", json.dumps(R.current("GOVERN 1.1")[0]))   # not part of the value

        self.reword("GOVERN 4.2")   # joined into GOVERN 1.3: that row was written from it
        said = self.data_check()
        self.assertIn("GOVERN 1.3: written from other bank questions", said)
        self.assertFalse([i for i in ("GOVERN 1.1", "MAP 1.1", "PR.AA-02") if i in said], said)
        with self.assertRaises(SystemExit) as e:   # listed, and still the person's to give away
            run("start", "questionnaire_rows", "--tag", "t", "--missing", "--drafter-model", "d", "--evaluator-model", "e")
        self.assertIn("decided by a person: GOVERN 1.3.", str(e.exception))
        run("start", "questionnaire_rows", "--tag", "t", "--missing", "--drafter-model", "d", "--evaluator-model", "e",
            "--replace-human")
        s = step("t")
        self.assertEqual(list(json.loads(Path(s["tasks"][0]["inputs"][0]).read_text())["items"]), ["GOVERN 1.3"])
        self.assertNotIn("written_from", Path(s["tasks"][0]["inputs"][0]).read_text())
        answer(s, lambda inp: {"GOVERN 1.3": R.current("GOVERN 1.3")[0]})
        answer(step("t"), lambda inp: verdicts(inp["items"]))
        self.assertEqual(step("t")["step"], "done")
        self.assertEqual((self.data_check(), R.missing_ids()), ("", []))   # redrafted: up to date again

    def test_a_reworded_external_question_fails_the_check_and_names_its_row(self):
        self.fingerprints()
        self.reword("PR.AT-01", "external")
        said = self.data_check()
        self.assertIn("PR.AT-01: written from other bank questions", said)
        self.assertNotIn("PR.AA-02", said)
        self.assertEqual(R.missing_ids(), [])   # no harness drafts the External AI rows

    def test_a_question_reworded_after_the_draft_still_shows(self):
        self.fingerprints()
        run("start", "questionnaire_rows", "--tag", "t", "--ids", "GOVERN 1.1", "MAP 1.1", "--drafter-model", "d",
            "--evaluator-model", "e", "--replace-human")
        good = {i: R.current(i)[0] for i in ("GOVERN 1.1", "MAP 1.1")}
        answer(step("t"), lambda inp: good)
        self.reword("GOVERN 1.1")                    # while the run is going on
        for _ in range(2):                           # both turns: MAP 1.1 waits for the person
            answer(step("t"), lambda inp: verdicts(inp["items"], {"MAP 1.1": {"6": "a fragment"}}))
            if json.loads(run("next", "questionnaire_rows", "--tag", "t"))["step"] == "agents":
                answer(step("t"), lambda inp: {i: good[i] for i in inp["items"]})
        self.assertEqual(list(R.changed_rows()), ["GOVERN 1.1"])
        self.reword("MAP 1.1", "ai_rmf_areas")       # while the draft waits for review
        wb = openpyxl.load_workbook(config.AI_ROWS_REVIEW_XLSX)
        wb["Review"]["G2"] = "pass"
        wb.save(config.AI_ROWS_REVIEW_XLSX)
        run("review", "import", "questionnaire_rows")
        self.assertEqual(list(R.changed_rows()), ["GOVERN 1.1", "MAP 1.1"])
        case = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"][0]
        self.assertNotEqual(case["basis"], R.basis("MAP 1.1", good["MAP 1.1"]))   # judged on the questions it was written from

    def test_a_whole_run_then_the_review(self):
        tag = "t1"
        H.REGISTRY["harnesses"]["questionnaire_rows"]["batch_size"] = 1   # one item per agent: two parts per step
        run("start", "questionnaire_rows", "--tag", tag, "--ids", "GOVERN 1.1", "MAP 1.1", "--drafter-model", "d",
            "--evaluator-model", "e", "--replace-human")
        good = {i: R.current(i)[0] for i in ("GOVERN 1.1", "MAP 1.1")}

        s = step(tag)
        self.assertEqual(s["step"], "agents")
        self.assertEqual([t["role"] for t in s["tasks"]], ["drafter", "drafter"])
        bad = copy.deepcopy(good)
        bad["GOVERN 1.1"]["GOVERN 1.1"]["bullets"].pop()
        answer(s, lambda inp: {i: bad[i] for i in inp["items"]})

        s = step(tag)   # the script's checks send one part back, with its problems
        self.assertEqual(len(s["tasks"]), 1)
        self.assertTrue(any(p.endswith("gen1_1_problems.json") for p in s["tasks"][0]["inputs"]))
        Path(s["tasks"][0]["output"]).write_text(json.dumps({"GOVERN 1.1": good["GOVERN 1.1"]}), encoding="utf-8")

        s = step(tag)
        self.assertEqual([t["role"] for t in s["tasks"]], ["evaluator", "evaluator"])
        evalin = json.loads(Path(s["tasks"][1]["inputs"][0]).read_text(encoding="utf-8"))
        self.assertEqual(list(evalin["items"]), ["MAP 1.1"])
        self.assertIn("as_seen", evalin["items"]["MAP 1.1"])
        answer(s, lambda inp: {i: {"checks": {}} for i in inp["items"]})

        s = step(tag)   # verdicts missing on most checks: both parts back to the evaluator
        self.assertEqual(len(s["tasks"]), 2)
        answer(s, lambda inp: verdicts(inp["items"], {"MAP 1.1": {"6": "theme 2 reads as a fragment"}}))

        s = step(tag)   # turn 2: only the failed item
        self.assertEqual(len(s["tasks"]), 1)
        inp = json.loads(Path(s["tasks"][0]["inputs"][0]).read_text(encoding="utf-8"))
        self.assertEqual((list(inp["items"]), inp["revise"]), (["MAP 1.1"], True))
        self.assertEqual(inp["items"]["MAP 1.1"]["turn1_failures"], {"6": "theme 2 reads as a fragment"})
        answer(s, lambda inp: {"MAP 1.1": good["MAP 1.1"]})
        with mock.patch.object(R, "views", wraps=R.views) as views:
            s = step(tag)
        self.assertEqual(set(views.call_args.args[1]), {"GOVERN 1.1", "MAP 1.1"})   # the item that passed too, as drafted
        self.assertEqual(s["tasks"][0]["role"], "evaluator")
        answer(s, lambda inp: verdicts(inp["items"], {"MAP 1.1": {"6": "still a fragment"}}))

        s = step(tag)
        self.assertEqual(s["step"], "done")
        self.assertIn("1 of 2 items stored; 1 waiting", s["summary"])
        self.assertEqual(s["then"], H.REGISTRY["harnesses"]["questionnaire_rows"]["after_store"])   # the data checks
        self.assertEqual(self.stored()["GOVERN 1.1"]["decided_by"], "agent")
        self.assertEqual(self.stored()["MAP 1.1"]["decided_by"], "human")  # unchanged: still the person's
        self.assertFalse((config.AI_BUILD / "work" / "questionnaire_rows" / tag).exists())
        self.assertTrue(list((config.AI_BUILD / "judgement_log").glob("questionnaire_rows.json")))

        wb = openpyxl.load_workbook(config.AI_ROWS_REVIEW_XLSX)
        ws = wb["Review"]
        self.assertEqual([c.value for c in ws[1]], H.REGISTRY["review_columns"])
        self.assertEqual(ws["A2"].value, "MAP 1.1")
        self.assertIn("check 6", ws["E2"].value)
        ws["G2"] = "redraft"
        wb.save(config.AI_ROWS_REVIEW_XLSX)
        with self.assertRaises(SystemExit):   # a redraft needs your note
            run("review", "import", "questionnaire_rows")
        wb = openpyxl.load_workbook(config.AI_ROWS_REVIEW_XLSX)
        wb["Review"]["G2"], wb["Review"]["H2"] = "redraft", "join themes 2 and 3"
        wb.save(config.AI_ROWS_REVIEW_XLSX)
        run("review", "import", "questionnaire_rows")
        pending = json.loads((config.AI_BUILD / "review" / "questionnaire_rows.json").read_text(encoding="utf-8"))
        self.assertEqual((pending["MAP 1.1"]["decision"], pending["MAP 1.1"]["note"]), ("redraft", "join themes 2 and 3"))
        cases = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual([(c["source"], c["expected"]["verdict"]) for c in cases], [("human", "fail")])

        run("start", "questionnaire_rows", "--tag", "t2", "--redraft", "--drafter-model", "d", "--evaluator-model", "e")
        batch = json.loads((config.AI_BUILD / "work" / "questionnaire_rows" / "t2" / "batch.json").read_text())
        self.assertEqual(batch["items"]["MAP 1.1"]["your_note"], "join themes 2 and 3")

        # the sent-back draft stays in the eval set while its bank questions are the same, and goes when they change
        def sent_back():
            run("eval-build", "questionnaire_rows")
            cases = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"]
            return [c["item"] for c in cases if c["source"] == "human"]
        self.assertEqual(sent_back(), ["MAP 1.1"])
        with mock.patch.object(R, "basis", lambda item, value: "another bank"):
            self.assertEqual(sent_back(), [])

    def test_a_part_still_wrong_after_its_attempts_stops_the_run(self):
        run("start", "questionnaire_rows", "--tag", "t", "--ids", "MAP 1.1", "--drafter-model", "d",
            "--evaluator-model", "e", "--replace-human")
        for _ in range(H.REGISTRY["max_fix_attempts"] + 1):
            s = step("t")
            Path(s["tasks"][0]["output"]).write_text("not json", encoding="utf-8")
        self.assertEqual(step("t")["step"], "stopped")

    def test_a_pass_in_the_review_is_stored_as_the_person_s(self):
        pending = {"MAP 1.1": {"value": R.current("MAP 1.1")[0], "status": "needs_human_review",
                               "reasons": {"8": "long"}, "turns": 2, "decided_by": "agent", "recorded": "2026-12-21",
                               "decision": None, "note": None}}
        (config.AI_BUILD / "review").mkdir(parents=True)
        (config.AI_BUILD / "review" / "questionnaire_rows.json").write_text(json.dumps(pending), encoding="utf-8")
        run("review", "export", "questionnaire_rows")
        wb = openpyxl.load_workbook(config.AI_ROWS_REVIEW_XLSX)
        wb["Review"]["G2"] = "pass"
        wb.save(config.AI_ROWS_REVIEW_XLSX)
        with self.assertRaises(SystemExit):   # decisions not imported yet
            run("review", "export", "questionnaire_rows")
        run("review", "import", "questionnaire_rows")
        self.assertEqual(self.stored()["MAP 1.1"]["decided_by"], "human")
        self.assertEqual(json.loads((config.AI_BUILD / "review" / "questionnaire_rows.json").read_text()), {})
        R.CONFIG.update(eval_accepted=3)
        run("eval-build", "questionnaire_rows")   # your decision on MAP 1.1 wins over the script's accepted case
        cases = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual([c["source"] for c in cases if c["item"] == "MAP 1.1" and c["source"] != "planted"],
                         ["human"])
        self.assertFalse(any("decided_by" in e for c in cases for e in c["value"].values()))
        rows = json.loads((self.tmp / "rows.json").read_text(encoding="utf-8"))   # MAP 1.1 changed by a later decision
        sec = next(v for v in rows.values() if isinstance(v, dict) and "MAP 1.1" in v)
        sec["MAP 1.1"]["bullets"][0]["text"] += " (changed)"
        (self.tmp / "rows.json").write_text(json.dumps(rows), encoding="utf-8")
        run("eval-build", "questionnaire_rows")   # your pass on the old MAP 1.1 is dropped: the latest decision wins
        cases = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.assertFalse(any(c["item"] == "MAP 1.1" and c["source"] == "human" for c in cases))

    def test_check_only_judges_what_is_stored_and_changes_nothing(self):
        before = (self.tmp / "rows.json").read_text(encoding="utf-8")
        H.REGISTRY["harnesses"]["questionnaire_rows"]["batch_size"] = 2
        run("start", "questionnaire_rows", "--tag", "c", "--check", "--evaluator-model", "e")
        s = step("c")
        self.assertEqual([t["role"] for t in s["tasks"]], ["evaluator", "evaluator"])   # no drafter
        evalin = {i: v for t in s["tasks"] for i, v in json.loads(Path(t["inputs"][0]).read_text())["items"].items()}
        self.assertEqual(set(evalin), set(ROWS))
        self.assertEqual(evalin["MAP 1.1"]["draft"], R.current("MAP 1.1")[0])
        answer(s, lambda inp: verdicts(inp["items"], {"MAP 1.1": {"6": "'it' points to nothing"}}))
        s = step("c")
        self.assertEqual(s["step"], "done")
        self.assertNotIn("then", s)                                     # nothing stored: no data checks to run
        self.assertEqual((self.tmp / "rows.json").read_text(encoding="utf-8"), before)
        pending = json.loads((config.AI_BUILD / "review" / "questionnaire_rows.json").read_text(encoding="utf-8"))
        self.assertEqual(list(pending), ["MAP 1.1"])
        self.assertEqual((pending["MAP 1.1"]["check"], pending["MAP 1.1"]["decided_by"]), (True, "human"))
        wb = openpyxl.load_workbook(config.AI_ROWS_REVIEW_XLSX)
        self.assertEqual(wb["Review"]["B2"].value, H.TEXTS["checked"])
        wb["Review"]["G2"] = "keep_old"                                 # no draft to drop: refused
        wb.save(config.AI_ROWS_REVIEW_XLSX)
        with self.assertRaises(SystemExit):
            run("review", "import", "questionnaire_rows")
        run("start", "questionnaire_rows", "--tag", "c2", "--check", "--evaluator-model", "e")   # waiting: left out
        evalin = json.loads((config.AI_BUILD / "work" / "questionnaire_rows" / "c2" / "evalin.json").read_text())
        self.assertEqual(set(evalin["items"]), set(ROWS) - {"MAP 1.1"})

    def test_a_minor_finding_is_a_note_never_a_fail(self):
        h = H.Harness("questionnaire_rows")
        v = verdicts(["A", "B"], {"A": {"7": ("could read better", "minor")}, "B": {"3": ("no main practice", "must_fix"),
                                                                                  "8": "no severity: must fix"}})
        self.assertEqual(H.failures(v), {"B": {"3": "no main practice", "8": "no severity: must fix"}})
        self.assertEqual(H.notes(v), {"A": {"7": "could read better"}})
        bad = verdicts(["A"], {"A": {"7": ("x", "serious")}})
        self.assertTrue(any("severity" in p for p in H.verdict_problems(h, {"items": {"A": {}}}, bad)))
        # in a run: the rules file goes to the evaluator, a bullet the script flags comes as a hint, and an item with
        # only a minor finding is not waiting for review; the note stays beside an item that waits
        rows = json.loads((self.tmp / "rows.json").read_text(encoding="utf-8"))
        rows["ai_rmf"]["GOVERN 1.1"]["bullets"][0]["text"] = "who owns the register of AI laws"
        (self.tmp / "rows.json").write_text(R.dumps(rows), encoding="utf-8")
        run("start", "questionnaire_rows", "--tag", "m", "--check", "--evaluator-model", "e")
        s = step("m")
        self.assertEqual(s["tasks"][0]["inputs"][1:3], R.CONFIG["prompts"]["rules"])
        items = json.loads(Path(s["tasks"][0]["inputs"][0]).read_text())["items"]
        self.assertFalse(any("stored" in it["input"] for it in items.values()))   # never shown beside the draft
        self.assertIn("script_hints", items["GOVERN 1.1"])
        self.assertNotIn("script_hints", items["MAP 1.1"])
        answer(s, lambda inp: verdicts(inp["items"], {"GOVERN 1.1": {"7": ("wording", "minor")},
                                                      "MAP 1.1": {"6": ("bundles two asks", "must_fix"),
                                                                  "7": ("a better example", "minor")}}))
        self.assertEqual(step("m")["step"], "done")
        pending = json.loads((config.AI_BUILD / "review" / "questionnaire_rows.json").read_text(encoding="utf-8"))
        self.assertEqual(list(pending), ["MAP 1.1"])
        self.assertEqual(pending["MAP 1.1"]["notes"], {"7": "a better example"})
        reason = openpyxl.load_workbook(config.AI_ROWS_REVIEW_XLSX)["Review"]["E2"].value
        self.assertIn("bundles two asks", reason)
        self.assertIn("minor, check 7", reason)

    def test_a_re_check_changes_only_the_reasons_of_undecided_lines(self):
        before = (self.tmp / "rows.json").read_text(encoding="utf-8")
        run("start", "questionnaire_rows", "--tag", "c", "--check", "--evaluator-model", "e")
        answer(step("c"), lambda inp: verdicts(inp["items"], {"MAP 1.1": {"6": "old reason"},
                                                              "GOVERN 1.3": {"7": "old reason"}}))
        step("c")
        rp = config.AI_BUILD / "review" / "questionnaire_rows.json"
        pending = json.loads(rp.read_text(encoding="utf-8"))
        pending["MAP 1.1"].pop("notes")                                  # judged under the old checks
        rp.write_text(json.dumps(pending), encoding="utf-8")
        run("start", "questionnaire_rows", "--tag", "n", "--recheck", "--evaluator-model", "e")
        self.assertEqual(json.loads(Path(step("n")["tasks"][0]["inputs"][0]).read_text())["items"].keys(), {"MAP 1.1"})
        run("start", "questionnaire_rows", "--tag", "r", "--recheck", "--current-too", "--evaluator-model", "e")
        s = step("r")
        items = {i for t in s["tasks"] for i in json.loads(Path(t["inputs"][0]).read_text())["items"]}
        self.assertEqual(items, {"MAP 1.1", "GOVERN 1.3"})
        answer(s, lambda inp: verdicts(inp["items"], {"GOVERN 1.3": {"9": ("asks where it is recorded", "must_fix")}}))
        s = step("r")
        self.assertIn("1 no longer fail", s["summary"])
        pending = json.loads((config.AI_BUILD / "review" / "questionnaire_rows.json").read_text(encoding="utf-8"))
        self.assertEqual(list(pending), ["GOVERN 1.3"])                  # MAP 1.1 now passes: fine as stored
        self.assertEqual(pending["GOVERN 1.3"]["reasons"], {"9": "asks where it is recorded"})
        self.assertIsNone(pending["GOVERN 1.3"]["decision"])            # no decision made for you
        self.assertEqual((self.tmp / "rows.json").read_text(encoding="utf-8"), before)

    def test_the_quick_eval_takes_one_case_of_each_planted_kind(self):
        R.CONFIG.update(eval_accepted=2, eval_planted_per_kind=2)
        run("eval-build", "questionnaire_rows")
        cases = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.assertTrue(all(c.get("covers") for c in cases if c["source"] == "accepted"))
        h = H.Harness("questionnaire_rows")
        h.cfg["eval_quick"] = {"planted_per_kind": 1, "accepted": 1, "human": 1}
        quick = H.quick_cases(h, cases)
        kinds = [c["kind"] for c in quick if c["source"] == "planted"]
        self.assertEqual(sorted(kinds), sorted({c["kind"] for c in cases if c["source"] == "planted"}))
        self.assertEqual(sum(c["source"] == "accepted" for c in quick), 1)
        run("start", "questionnaire_rows", "--tag", "q", "--eval", "--quick", "--evaluator-model", "e")
        s = step("q")
        shown = {i for t in s["tasks"] for i in json.loads(Path(t["inputs"][0]).read_text(encoding="utf-8"))["items"]}
        self.assertEqual(shown, {c["id"] for c in H.quick_cases(H.Harness("questionnaire_rows"), cases)})

    def test_items_kept_for_tuning_are_never_in_the_exam(self):
        h = H.Harness("questionnaire_rows")
        cases = [{"id": f"c{n}", "item": i} for n, i in enumerate(("GOVERN 1.1", "MAP 1.1", "GOVERN 1.1"))]
        self.assertEqual((H.eval_pool(h, cases, True), H.eval_pool(h, cases, False)), (cases, cases))   # none named
        h.cfg = {**h.cfg, "tuning_items": ["MAP 1.1"]}
        self.assertEqual([c["id"] for c in H.eval_pool(h, cases, True)], ["c1"])
        self.assertEqual([c["id"] for c in H.eval_pool(h, cases, False)], ["c0", "c2"])

    def test_an_eval_run_is_scored_against_the_eval_set(self):
        R.CONFIG.update(eval_accepted=1, eval_planted_per_kind=1)
        run("eval-build", "questionnaire_rows")
        cases = json.loads((config.EVALS / "questionnaire_rows" / "cases.json").read_text(encoding="utf-8"))["cases"]
        planted = [c for c in cases if c["source"] == "planted"]
        self.assertTrue(planted and any(c["source"] == "accepted" for c in cases))
        self.assertEqual(cases, sorted(cases, key=lambda c: c["id"]))

        run("start", "questionnaire_rows", "--tag", "ev", "--eval", "--evaluator-model", "e")
        s = step("ev")
        shown = {i for t in s["tasks"] for i in json.loads(Path(t["inputs"][0]).read_text(encoding="utf-8"))["items"]}
        self.assertEqual(shown, {c["id"] for c in cases})
        self.assertNotIn("planted", "".join(Path(t["inputs"][0]).read_text(encoding="utf-8") for t in s["tasks"]))
        # catches every planted mistake on its check but one, which it fails on another check
        fail = {c["id"]: {c["expected"]["checks"][0]: "found"} for c in planted}
        fail[planted[0]["id"]] = {"8" if planted[0]["expected"]["checks"][0] != "8" else "1": "other"}
        answer(s, lambda inp: verdicts(inp["items"], fail))
        s = step("ev")
        self.assertEqual(s["step"], "done")
        result = json.loads(next((config.EVALS / "questionnaire_rows" / "results").glob("e.json")).read_text())["runs"][0]
        n = len(planted)
        self.assertEqual(result["scores"]["caught"], 1.0)
        self.assertEqual(result["scores"]["right_check"], round((n - 1) / n, 3))
        self.assertEqual(result["scores"]["false_fail"], 0.0)
        self.assertEqual([d["id"] for d in result["disagreements"]], [planted[0]["id"]])


if __name__ == "__main__":
    unittest.main()
