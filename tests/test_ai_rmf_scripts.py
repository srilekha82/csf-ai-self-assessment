"""Run: .venv/bin/python -m unittest discover -s tests -v

Checks the AI RMF scripts against the real parsed data (read-only) with every store redirected to a temp dir,
so a test run never touches data/ai or data/csf."""

import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_fixture  # noqa: E402,F401  (the frozen AI data: tests/fixtures/ai/)
import ai_questions as PL  # noqa: E402
import prepare_ai_bank as P  # noqa: E402
from ai_bank_modules import R  # noqa: E402
from ai_bank_common import core_subcategories  # noqa: E402
from config import AI_PROMPTS  # noqa: E402
from config import AI_AREAS, AI_CORE, AI_MAPPING, AI_SAFEGUARDS, REPO_ROOT, run_file  # noqa: E402


class ParsedSources(unittest.TestCase):
    def test_playbook(self):
        core = json.loads(AI_CORE.read_text())
        fns = core["functions"]
        self.assertEqual([f["id"] for f in fns], ["GOVERN", "MAP", "MEASURE", "MANAGE"])
        self.assertTrue(all(len(f["description"]) > 20 for f in fns))
        self.assertIn("Policies, processes, procedures and practices", fns[0]["description"])
        self.assertTrue(all(s["function"] == f["id"] for f in fns for s in f["subcategories"]))
        self.assertEqual(len(fns[0]["subcategories"]), 19)
        subs = core_subcategories(core)
        self.assertEqual(len(subs), 72)
        self.assertEqual(len({s["subcategory_id"] for s in subs}), 72)
        self.assertTrue(all(s["suggested_actions"] and len(s["outcome"]) > 20 for s in subs))
        self.assertEqual({s["function"] for s in subs}, {"GOVERN", "MAP", "MEASURE", "MANAGE"})

    def test_safeguards(self):
        from config import AI_SAFEGUARD_IDS
        ids_doc = json.loads(AI_SAFEGUARD_IDS.read_text())              # committed, without CIS text
        self.assertFalse({"title", "base_text", "ai_applicability"} & {k for r in ids_doc["safeguards"] for k in r})
        if not AI_SAFEGUARDS.is_file():
            self.skipTest("cis_ai_safeguards.json (CIS text, local only) not present")
        doc = json.loads(AI_SAFEGUARDS.read_text())
        self.assertEqual([r["id"] for r in doc["safeguards"]], [r["id"] for r in ids_doc["safeguards"]])
        ids = [r["id"] for r in doc["safeguards"]]
        self.assertEqual(len(ids), 459)
        self.assertEqual(len(set(ids)), 459)
        for g in ("LLM", "MCP", "AGENT"):
            self.assertEqual(sum(1 for i in ids if i.startswith(g + "-")), 153)
            for tenth in ("4.10", "8.10", "16.10"):  # the numeric-collapse gotcha
                self.assertIn(f"{g}-{tenth}", ids)
        self.assertTrue(all(r["title"] and r["base_text"] for r in doc["safeguards"]))
        self.assertIn("LLM-1.1", {r["id"] for r in doc["safeguards"] if r["has_ai_guidance"]})


class Recording(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        R.AI_BANKS, R.AI_BUILD, R.AI_LOG_DIR = self.tmp / "banks", self.tmp / "build", self.tmp / "build" / "log"
        R.AI_MAPPING = AI_MAPPING                   # the accepted mapping, read only (other classes redirect it)
        P.AI_BANKS, P.AI_BUILD, PL.AI_BANKS = R.AI_BANKS, R.AI_BUILD, R.AI_BANKS
        P.AI_WORK = R.AI_BUILD / "work"
        self.addCleanup(setattr, P, "mapping_status", P.mapping_status)   # tests stub the accept gate
        R.AI_BUILD.mkdir(parents=True, exist_ok=True)
        self.inp = R.load_inputs()
        self.inp["has_text"] = True   # these tests check the inputs' structure; the CIS text itself is local only
        self.subs = list(self.inp["subs"])

    def run_mode(self, mode, data, bank=None):
        f = self.tmp / f"{mode}_in.json"
        f.write_text(json.dumps(data))
        a = argparse.Namespace(file=str(f), bank=bank, model="test-model", session=None, prompt=None)
        try:
            R.record_ai(mode, a)
            return 0
        except SystemExit as e:
            return e.code

    def question(self, sid, n=1, **over):
        q = {"question_text": f"For your highest-criticality AI systems, how is the outcome of {sid} handled (variant {n}), "
                              "and who owns it?",
             "playbook_refs": [f"{sid} — suggested action 1"], "cis_refs": [], "roles": ["consumer", "producer"],
             "producer_flags": []}
        q.update(over)
        return q

    def area_questions(self, sid):
        """Questions that cover every row of sid once per allowed role: one question per distinct set of roles."""
        rows = R.question_context(self.inp)["rows"][sid]
        groups = {}
        for rid, r in rows.items():
            groups.setdefault(tuple(r["roles"]), []).append(rid)
        qs = []
        for n, (roles, rids) in enumerate(groups.items(), 1):
            qs.append(self.question(sid, n, rows=rids, roles=list(roles), playbook_refs=[f"{sid} — suggested action 1"]))
        return qs

    def test_questions_areas(self):
        ctx = R.question_context(self.inp)
        sid = "MEASURE 2.8"                                          # 14 areas, incl. invisible_usage (none) and model
        qs = self.area_questions(sid)
        good = {sid: {"status": "pass", "turns": 1, "questions": qs}}
        model_row = "model|MEASURE 2.8"
        q_model = next(q for q in qs if model_row in q["rows"])
        some_row = next(r for r in ctx["rows"][sid] if ctx["rows"][sid][r]["cis_refs"])
        bad = lambda **k: {sid: dict(good[sid], questions=[dict(qs[0], **k)] + qs[1:])}   # noqa: E731
        cases = {
            "row asked three times": {sid: dict(good[sid], questions=qs + [
                self.question(sid, n, rows=[model_row], roles=["producer"]) for n in (8, 9)])},
            "row not asked": {sid: dict(good[sid], questions=[dict(q_model, rows=[model_row])] +
                                        [q for q in qs if q is not q_model])},
            "role the area does not allow": {sid: dict(good[sid], questions=[dict(q_model, roles=["consumer", "producer"])]
                                                       + [q for q in qs if q is not q_model])},
            "unknown row": bad(rows=qs[0]["rows"] + ["agent|MAP 1.1"]),
            "cis ref not of the rows": bad(cis_refs=["LLM-77.7"]),
            "no such suggested action": bad(playbook_refs=[f"{sid} — suggested action 99"]),
            "playbook ref of another subcategory": bad(playbook_refs=["GOVERN 1.1 — suggested action 1"]),
            "flag on a consumer question": bad(producer_flags=["given_to_others"]),
            "unknown flag": {sid: dict(good[sid], questions=[dict(q_model, producer_flags=["open_weights"])]
                                       + [q for q in qs if q is not q_model])},
            "missing field": bad(rows=None),
            "foundation subcategory": {"GOVERN 1.1": good[sid]},
            "review without reason": {sid: dict(good[sid], status="needs_human_review", turns=2)},
        }
        cases["missing field"][sid]["questions"][0].pop("rows")
        for name, data in cases.items():
            self.assertEqual(self.run_mode("questions", data, "areas"), 1, name)
        self.assertEqual(self.run_mode("questions", good, "areas"), 0)
        bank = json.loads((R.AI_BANKS / "question_bank_ai_rmf_areas.json").read_text())
        self.assertEqual((list(bank["subcategories"]), bank["subcategories"][sid]["status"]), ([sid], "pass"))
        self.assertNotIn("summary", bank)
        self.assertTrue(bank["subcategories"][sid]["rows_sha"])
        cited = [dict(q, cis_refs=ctx["rows"][sid][some_row]["cis_refs"][:1]) if some_row in q["rows"] else q for q in qs]
        self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=cited)}, "areas"), 0)
        split = qs + [self.question(sid, 9, rows=[model_row], roles=["producer"])]   # a row split in two questions
        self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=split)}, "areas"), 0)
        flagged = [dict(q_model, producer_flags=["built_on_existing_model"])] + [q for q in qs if q is not q_model]
        self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=flagged)}, "areas"), 0)

    def test_a_question_may_cite_a_subcategory_its_row_also_covers(self):
        sid = "MAP 3.2"                                              # internal_process's row also covers MAP 5.1
        qs = self.area_questions(sid)
        self.assertEqual(self.run_mode("questions", {sid: {"status": "pass", "turns": 1, "questions": qs}}, "areas"), 0)
        rid = next(r for q in qs for r in q["rows"] if r.startswith("internal_process|"))
        also = [dict(q, playbook_refs=q["playbook_refs"] + ["MAP 5.1 — suggested action 1"]) if rid in q["rows"] else q
                for q in qs]
        self.assertEqual(self.run_mode("questions", {sid: {"status": "pass", "turns": 1, "questions": also}}, "areas"), 0)
        other = [dict(q, playbook_refs=q["playbook_refs"] + ["MAP 1.1 — suggested action 1"]) if rid in q["rows"] else q
                 for q in qs]
        self.assertEqual(self.run_mode("questions", {sid: {"status": "pass", "turns": 1, "questions": other}}, "areas"), 1)

    def test_questions_foundation(self):
        sid = "GOVERN 1.1"
        both = self.question(sid, 1, roles=["none", "consumer", "producer"])
        prod = self.question(sid, 2, roles=["producer"])
        good = {sid: {"status": "pass", "turns": 1, "questions": [both, prod]}}
        cases = {
            "no consumer question": [prod],
            "producer only with a flag": [self.question(sid, 1, roles=["consumer"]),
                                          self.question(sid, 2, roles=["producer"], producer_flags=["given_to_others"])],
            "too many": [self.question(sid, n) for n in range(1, 6)],
            "five shared": [self.question(sid, n) for n in range(1, 5)] + [self.question(sid, 5, roles=["consumer"])],
            "seven": [self.question(sid, n) for n in range(1, 5)] + [self.question(sid, n, roles=["producer"])
                                                                     for n in (5, 6, 7)],
            "an unknown AI area": [dict(both, roles=["consumer", "producer"], needs_areas=["robots"]), prod],
            "needs_areas on a none question": [dict(both, needs_areas=["vendor_ai"]), prod],
            "cis ref": [dict(both, cis_refs=["LLM-3.1"])],
            "unknown role": [dict(both, roles=["vendor"])],
            "rows on a foundation question": [dict(both, rows=[])],
            "same text twice": [both, dict(both)],
        }
        for name, qs in cases.items():
            self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=qs)}, "foundation"), 1, name)
        self.assertEqual(self.run_mode("questions", {"MEASURE 2.8": good[sid]}, "foundation"), 1)   # an area subcategory
        extra = [self.question(sid, n) for n in range(1, 5)] + [self.question(sid, n, roles=["producer"]) for n in (5, 6)]
        self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=extra)}, "foundation"), 0)
        per_group = [self.question(sid, n, roles=["consumer"]) for n in range(1, 5)] + \
            [self.question(sid, 5, roles=["none"]), self.question(sid, 6, roles=["producer"])]
        self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=per_group)}, "foundation"),
                         0)                                              # counted per group: 4 consumer, 1 none
        vendor = dict(self.question(sid, 3, roles=["consumer"]), needs_areas=["vendor_ai"])
        self.assertEqual(self.run_mode("questions", {sid: dict(good[sid], questions=[both, prod, vendor])},
                                       "foundation"), 0)
        self.assertEqual(self.run_mode("questions", good, "foundation"), 0)
        self.assertEqual(self.run_mode("questions", {"MANAGE 1.2": {"status": "pass", "turns": 1, "questions": [
            self.question("MANAGE 1.2")]}}, "foundation"), 0)          # a foundation subcategory outside GOVERN
        bank = json.loads((R.AI_BANKS / "question_bank_ai_rmf_foundation.json").read_text())
        self.assertEqual(list(bank["subcategories"]), ["GOVERN 1.1", "MANAGE 1.2"])

    def test_bank_freshness(self):
        sid = "MAP 3.2"
        self.assertEqual(self.run_mode("questions", {sid: {"status": "pass", "turns": 1,
                                                           "questions": self.area_questions(sid)}}, "areas"), 0)
        doc = json.loads((R.AI_BANKS / "question_bank_ai_rmf_areas.json").read_text())
        ok, text = R.bank_freshness("areas", doc, self.inp)
        self.assertFalse(ok)
        self.assertIn("40 of 41 subcategories missing", text)
        ctx = R.question_context(self.inp)
        for other in ctx["rows"]:                                    # as if every subcategory were recorded
            doc["subcategories"].setdefault(other, dict(doc["subcategories"][sid],
                                                        rows_sha=R.rows_record(ctx, other)["rows_sha"]))
        self.assertTrue(R.bank_freshness("areas", doc, self.inp)[0])
        doc["subcategories"][sid]["rows_sha"] = "changed"           # a mapping row changed after the questions
        ok, text = R.bank_freshness("areas", doc, self.inp)
        self.assertFalse(ok)
        self.assertIn(f"mapping rows changed since written: {sid}", text)

    def test_evidence_prompts_are_added_to_bank_questions_once_checked(self):
        sid = "MEASURE 2.8"                                           # two questions (roles differ by area)
        good = {sid: {"status": "pass", "turns": 1, "questions": self.area_questions(sid)}}
        self.assertEqual(self.run_mode("questions", good, "areas"), 0)
        path = R.AI_BANKS / "question_bank_ai_rmf_areas.json"
        n = len(good[sid]["questions"])
        text = "The intended-use record for one AI system, who owns it, and the list of AI systems it covers."

        def go(data, review):
            f, rv = self.tmp / "evidence.json", self.tmp / "evidence_review.json"
            f.write_text(json.dumps(data))
            rv.write_text(json.dumps(review))
            a = argparse.Namespace(file=str(f), bank="areas", review=str(rv), model="m", session=None, prompt=None)
            try:
                R.record_ai("evidence", a)
                return 0
            except SystemExit as e:
                return e.code
        ok = [{"subcategory_id": sid, "question_number": 1, "verdict": "pass", "reason": ""}]
        for name, data, review in (("unknown question", {sid: {"99": text}}, ok),
                                   ("too short", {sid: {"1": "Records."}}, ok),
                                   ("no verdict", {sid: {"1": text}}, []),
                                   ("fail without reason", {sid: {"1": text}}, [dict(ok[0], verdict="fail")])):
            self.assertEqual(go(data, review), 1, name)
        data = {sid: {str(k): text for k in range(1, n + 1)}}
        review = [dict(ok[0], question_number=k) for k in range(1, n + 1)]
        self.assertGreater(n, 1)
        review[-1] = dict(review[-1], verdict="fail", reason="Check 2: generic.")
        self.assertEqual(go(data, review), 0)
        qs = json.loads(path.read_text())["subcategories"][sid]["questions"]
        self.assertEqual(qs[0]["evidence_prompt"], text)                  # a passing prompt is stored
        self.assertNotIn("evidence_prompt", qs[-1])                       # a failing one is not
        self.assertEqual(go({sid: {"1": text + " Again."}}, ok), 1)       # never overwrites an evidence prompt
        P.AI_BANKS = R.AI_BANKS
        doc = json.loads(P.prepare_evidence(self.inp, "areas").read_text())
        self.assertEqual([q["number"] for q in doc["items"].get(sid, {}).get("questions", [])],
                         [n])                                             # only questions still without one

    def test_prepare_batch_areas(self):
        P.mapping_status = lambda: (True, "accepted")
        out = P.prepare_batch(self.inp, "areas", [], None, True, "t")
        doc = json.loads(out.read_text())
        mapping = json.loads(P.AI_MAPPING.read_text())["areas"]
        want = sorted(f"{a}|{r['subcategory']}" for a, e in mapping.items() for r in e["rows"])
        got = sorted(r["row_id"] for i in doc["items"] for r in i["rows"])
        self.assertEqual(got, want)                                   # every mapping row once, grouped by subcategory
        self.assertTrue(all(r["row_id"].endswith(i["subcategory_id"]) for i in doc["items"] for r in i["rows"]))
        self.assertEqual(set(doc["areas"]), set(mapping))
        self.assertEqual(set(doc["cis_safeguards"]), {c for e in mapping.values() for r in e["rows"] for c in r["cis_refs"]})
        self.assertEqual(doc["areas"]["invisible_usage"]["roles_allowed"], ["none", "consumer", "producer"])
        self.assertEqual(doc["areas"]["model"]["roles_allowed"], ["producer"])
        self.assertTrue(all(set(r) == {"row_id", "area", "why", "cis_refs"} for i in doc["items"] for r in i["rows"]))
        found = json.loads(P.AI_MAPPING_RULES.read_text())["foundation"]
        self.assertFalse({i["subcategory_id"] for i in doc["items"]} & set(found["subcategories"]))

    def test_prepare_batch_refuses_a_mapping_not_accepted(self):
        P.mapping_status = lambda: (False, "changed since accepted")
        with self.assertRaises(SystemExit):
            P.prepare_batch(self.inp, "areas", [], None, True, "t")

    def test_prepare_batch_foundation_missing_only(self):
        P.mapping_status = lambda: (True, "accepted")
        R.AI_BANKS.mkdir(parents=True, exist_ok=True)
        (R.AI_BANKS / "question_bank_ai_rmf_foundation.json").write_text(json.dumps({"subcategories": {"GOVERN 1.1": {}}}))
        out = P.prepare_batch(self.inp, "foundation", [], "GOVERN", False, "t", missing_only=True)
        ids = [i["subcategory_id"] for i in json.loads(out.read_text())["items"]]
        self.assertEqual(len(ids), 18)                               # 19 GOVERN subcategories, one recorded
        self.assertNotIn("GOVERN 1.1", ids)
        out = P.prepare_batch(self.inp, "foundation", [], None, True, "all")
        self.assertEqual(len(json.loads(out.read_text())["items"]), 31)   # GOVERN + the 12 foundation subcategories
        with self.assertRaises(SystemExit):
            P.prepare_batch(self.inp, "foundation", ["MAP 1.1"], None, False, "t")   # an area subcategory

    def test_accept_pilot(self):
        PL.AI_PILOT = self.tmp / "pilot_accepted.json"
        with self.assertRaises(SystemExit):
            PL.accept_pilot("too early")             # no bank has anything recorded yet
        self.assertFalse(PL.AI_PILOT.exists())
        self.assertEqual(self.run_mode("questions", {"GOVERN 1.1": {"status": "pass", "turns": 1, "questions": [
            self.question("GOVERN 1.1")]}}, "foundation"), 0)
        self.assertEqual(self.run_mode("questions", {"MAP 3.2": {"status": "pass", "turns": 1,
                                                                 "questions": self.area_questions("MAP 3.2")}}, "areas"), 0)
        PL.accept_pilot("looks good")
        doc = json.loads(PL.AI_PILOT.read_text())
        self.assertEqual(doc["recorded"], {"areas": 1, "foundation": 1})
        self.assertEqual(set(doc["prompts"]), set(AI_PROMPTS["questions"]))
        self.assertTrue(all(doc["prompts"].values()))

    def test_assemble_turns(self):
        def cands(n):
            return [self.question("X", i) for i in range(n)]
        def w(name, obj):
            (self.tmp / name).write_text(json.dumps(obj))
            return self.tmp / name
        def verdicts(gen, fails):
            """A verdict for every question and subcategory of gen; fails = {(sid, n): {check: reason}}."""
            out = []
            for sid, v in gen.items():
                for n in range(len(v["questions"]) + 1):
                    keys = ["complete"] if n == 0 else [str(c) for c in range(1, 10)]
                    f = fails.get((sid, n), {})
                    out.append({"subcategory_id": sid, "question_number": n, "reasons": f,
                                "checks": {k: "fail" if k in f else "pass" for k in keys},
                                **({"starts_with": v["questions"][n - 1]["question_text"]} if n else {})})
            return out
        g1 = {"A": {"questions": cands(3)}, "B": {"questions": cands(4)}, "C": {"questions": cands(3)}}
        g2 = {"B": {"questions": cands(4)}, "C": {"questions": [self.question("X", 9)] + cands(3)[1:]}}
        gen1, gen2 = w("g1.json", g1), w("g2.json", g2)
        eval1 = w("e1.json", verdicts(g1, {("B", 2): {"1": "yes/no"}, ("C", 1): {"4": "vague"}}))
        eval2 = w("e2.json", verdicts(g2, {("C", 1): {"4": "still vague"}, ("C", 0): {"complete": "row not asked"}}))
        out = self.tmp / "assembled.json"
        R.assemble(gen1, eval1, gen2, eval2, out)
        r = json.loads(out.read_text())
        self.assertEqual((r["A"]["status"], r["A"]["turns"]), ("pass", 1))
        self.assertEqual((r["B"]["status"], r["B"]["turns"]), ("pass", 2))
        self.assertEqual((r["C"]["status"], r["C"]["turns"]), ("needs_human_review", 2))
        self.assertEqual(r["C"]["reasons"], {"0": "row not asked", "1": "check 4: still vague"})
        R.assemble(gen1, w("e0.json", verdicts(g1, {})), None, None, out)   # nothing failed on turn 1: all pass
        self.assertTrue(all(v["status"] == "pass" and v["turns"] == 1 for v in json.loads(out.read_text()).values()))
        bad = {
            "unknown subcategory": verdicts(g1, {}) + [{"subcategory_id": "Z", "question_number": 1, "checks": {},
                                                        "reasons": {}}],
            "a question without a verdict": verdicts(g1, {})[1:],
            "a check missing": [dict(v, checks={k: c for k, c in v["checks"].items() if k != "9"})
                                if v["question_number"] == 1 else v for v in verdicts(g1, {})],
            "a fail without a reason": verdicts(g1, {("A", 1): {"3": ""}}),
            "the old failures-only format": [{"subcategory_id": "A", "question_number": 1, "check": 3, "reason": "x"}],
            "a verdict on the wrong question": [dict(v, starts_with="Where is your AI policy kept")
                                                if (v["subcategory_id"], v["question_number"]) == ("A", 2) else v
                                                for v in verdicts(g1, {})],
            "a quote that fits several questions": [dict(v, starts_with="For your highest-criticality AI systems")
                                                    if (v["subcategory_id"], v["question_number"]) == ("A", 2) else v
                                                    for v in verdicts(g1, {})],
        }
        for name, v in bad.items():
            with self.assertRaises(SystemExit, msg=name):
                R.assemble(gen1, w("bad.json", v), None, None, out)
        # turn 2 may not fail a question that is unchanged and passed turn 1, except on checks 6 and 7
        with self.assertRaises(SystemExit):
            R.assemble(gen1, eval1, gen2, w("e3.json", verdicts(g2, {("C", 2): {"3": "chained after all"}})), out)
        R.assemble(gen1, eval1, gen2, w("e4.json", verdicts(g2, {("C", 2): {"7": "duplicates the new Q1"}})), out)
        self.assertEqual(json.loads(out.read_text())["C"]["status"], "needs_human_review")


import pick_questions as BQ  # noqa: E402
import check_freshness as CF  # noqa: E402
import check_bank_age as BA  # noqa: E402


class Scope(unittest.TestCase):
    """pick_questions.py --framework ai on synthetic banks (the real banks do not exist until the build)."""

    def q(self, text, roles, rows=None, flags=()):
        q = {"question_text": f"For your highest-criticality AI systems, how is {text} handled, and who owns it?",
             "playbook_refs": ["MAP 1.1 — suggested action 1"], "cis_refs": [], "roles": roles,
             "producer_flags": list(flags)}
        if rows is not None:
            q["rows"] = rows
        return q

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        m28 = lambda a: f"{a}|MEASURE 2.8"   # noqa: E731
        foundation = {"subcategories": {
            "GOVERN 1.1": {"status": "pass", "turns": 1, "questions": [
                self.q("the AI policy", ["none", "consumer", "producer"]), self.q("model law", ["producer"])]},
            "GOVERN 6.1": {"status": "pass", "turns": 1, "questions": [
                self.q("vendor AI risk", ["consumer"]),
                self.q("base model risk", ["producer"], flags=["built_on_existing_model"])]},
            "GOVERN 6.2": {"status": "pass", "turns": 1, "questions": [
                dict(self.q("vendor feature contingency", ["consumer", "producer"]), needs_areas=["vendor_ai"])]}}}
        areas = {"subcategories": {
            "MEASURE 2.8": {"status": "pass", "turns": 1, "rows_sha": "x",
                            "rows": {m28("agent"): {"area": "agent"},
                                     m28("mcp_tools"): {"area": "mcp_tools"},
                                     m28("model"): {"area": "model"},
                                     m28("invisible_usage"): {"area": "invisible_usage"}},
                            "questions": [self.q("action logging", ["consumer", "producer"], [m28("agent"), m28("mcp_tools")]),
                                          self.q("weights access logging", ["producer"], [m28("model")]),
                                          self.q("shadow AI logging", ["none", "consumer", "producer"],
                                                 [m28("invisible_usage")])]},
            "MANAGE 2.4": {"status": "needs_human_review", "turns": 2, "review_reasons": {"1": "vague"}, "rows_sha": "y",
                           "rows": {"model_building|MANAGE 2.4": {"area": "model_building"}},
                           "questions": [self.q("withdrawing a release", ["producer"], ["model_building|MANAGE 2.4"],
                                                flags=["given_to_others"])]}}}
        self.banks = {}
        for name, doc in (("foundation", foundation), ("areas", areas)):
            self.banks[name] = self.tmp / f"bank_{name}.json"
            self.banks[name].write_text(json.dumps(doc))
        real = BQ.ai_bank_path
        BQ.ai_bank_path = lambda b: self.banks[b]
        self.addCleanup(setattr, BQ, "ai_bank_path", real)
        self.run = self.tmp / "run"
        self.run.mkdir()
        self.names = json.loads(BQ.AI_AREA_LABELS.read_text())["short_labels"]

    def profile(self, **over):
        p = {"ai_in_use": "some", "role": "consumer", "producer": None,
             "ai_areas": ["invisible_usage", "input", "output", "mcp_tools", "agent"]}
        p.update(over)
        return p

    def producer(self, built=True, given=False, **over):
        p = {"role": "producer", "producer": {"built_on_existing_model": built, "given_to_others": given},
             "ai_areas": ["invisible_usage", "input", "output", "model_building", "model", "test_tuning_data"]}
        return self.profile(**{**p, **over})

    def go(self, profile):
        run_file(self.run, "ai_intake").write_text(json.dumps(profile))
        sys.argv = ["x", str(self.run), "--framework", "ai"]
        try:
            BQ.main()
        except SystemExit as e:
            return e.code
        return 0

    def asked(self, bank):
        """{subcategory: [question text fragment]} of the draft."""
        d = json.loads((self.run / f"ai_questions_draft_{bank}.json").read_text())
        return {e["subcategory_id"]: [q["question_text"].split(" how is ")[1].split(" handled")[0] for q in e["questions"]]
                for e in d}

    def test_consumer_gets_its_roles_and_areas_with_a_covers_note(self):
        self.assertEqual(self.go(self.profile()), 0)
        self.assertEqual(self.asked("foundation"), {"GOVERN 1.1": ["the AI policy"], "GOVERN 6.1": ["vendor AI risk"]})
        self.assertEqual(self.asked("areas"), {"MEASURE 2.8": ["action logging", "shadow AI logging"]})
        e = json.loads((self.run / "ai_questions_draft_areas.json").read_text())[0]
        shared, single = e["questions"]
        self.assertEqual(shared["applies_to"], f"{self.names['mcp_tools']}; {self.names['agent']}"
                         if shared["rows"][0].startswith("mcp") else
                         f"{self.names['agent']}; {self.names['mcp_tools']}")
        self.assertEqual(single["applies_to"], self.names["invisible_usage"])
        ev = json.loads(BQ.AI_EVIDENCE_PROMPTS.read_text())
        impacts = {i for a in json.loads(BQ.AI_AREAS.read_text())["ai_areas"] if a["id"] in ("agent", "mcp_tools")
                   for i in a["impact"]}                             # the impacts of the areas the question is asked for
        order = list(json.loads(BQ.AI_QUESTION_RULES.read_text())["impacts"])
        self.assertEqual(shared["evidence_prompt"], " ".join(ev["by_impact"][i] for i in order if i in impacts))
        self.assertEqual(e["question_type"], "full_discovery")
        f = json.loads((self.run / "ai_questions_draft_foundation.json").read_text())
        self.assertTrue(all(q["applies_to"] == "Organisation-wide" and q["impact"] == [] for x in f for q in x["questions"]))
        self.assertEqual(shared["impact"], [i for i in order if i in impacts])          # what its areas' failures hit

    def test_a_bank_evidence_prompt_replaces_the_generic_line(self):
        doc = json.loads(self.banks["areas"].read_text())
        doc["subcategories"]["MEASURE 2.8"]["questions"][0]["evidence_prompt"] = "An extract of the agent action log."
        self.banks["areas"].write_text(json.dumps(doc))
        self.assertEqual(self.go(self.profile()), 0)
        e = json.loads((self.run / "ai_questions_draft_areas.json").read_text())[0]
        self.assertEqual(e["questions"][0]["evidence_prompt"], "An extract of the agent action log.")

    def test_a_shared_question_names_only_the_clients_areas(self):
        self.assertEqual(self.go(self.profile(ai_areas=["invisible_usage", "input", "output", "agent"])), 0)
        e = json.loads((self.run / "ai_questions_draft_areas.json").read_text())[0]
        self.assertEqual(e["questions"][0]["applies_to"], self.names["agent"])
        self.assertEqual(e["questions"][0]["rows"], ["agent|MEASURE 2.8"])

    def test_producer_flags_pick_the_flagged_questions(self):
        self.assertEqual(self.go(self.producer(built=True, given=False)), 0)
        self.assertEqual(self.asked("foundation"), {"GOVERN 1.1": ["the AI policy", "model law"],
                                                    "GOVERN 6.1": ["base model risk"]})
        self.assertEqual(self.asked("areas"), {"MEASURE 2.8": ["weights access logging", "shadow AI logging"]})
        self.assertEqual(self.go(self.producer(built=False, given=True)), 0)
        self.assertEqual(self.asked("foundation"), {"GOVERN 1.1": ["the AI policy", "model law"]})
        d = {e["subcategory_id"]: e for e in json.loads((self.run / "ai_questions_draft_areas.json").read_text())}
        self.assertIn("MANAGE 2.4", d)
        self.assertTrue(d["MANAGE 2.4"]["confidence_flag"].startswith("LOW"))

    def test_both_gets_consumer_and_producer_questions(self):
        p = self.producer(built=True, given=False, role="both")
        p["ai_areas"] += ["agent", "mcp_tools"]
        self.assertEqual(self.go(p), 0)
        self.assertEqual(self.asked("foundation")["GOVERN 6.1"], ["vendor AI risk", "base model risk"])
        self.assertEqual(self.asked("areas")["MEASURE 2.8"], ["action logging", "weights access logging", "shadow AI logging"])

    def test_every_area_has_a_client_label(self):
        ids = [a["id"] for a in json.loads(AI_AREAS.read_text())["ai_areas"]]
        labels = json.loads(BQ.AI_AREA_LABELS.read_text())["labels"]
        self.assertEqual(sorted(labels), sorted(ids))
        self.assertTrue(all(str(v).strip() for v in labels.values()))

    def test_a_foundation_question_with_needs_areas_reaches_only_those_uses(self):
        self.assertEqual(self.go(self.profile()), 0)                                    # no vendor AI
        self.assertNotIn("GOVERN 6.2", self.asked("foundation"))
        self.assertEqual(self.go(self.profile(ai_areas=["invisible_usage", "vendor_ai"])), 0)
        self.assertEqual(self.asked("foundation")["GOVERN 6.2"], ["vendor feature contingency"])

    def test_none_and_unsure(self):
        self.assertEqual(self.go(self.profile(ai_in_use="none", role=None, ai_areas=["invisible_usage"])), 0)
        self.assertEqual(self.asked("foundation"), {"GOVERN 1.1": ["the AI policy"]})
        self.assertEqual(self.asked("areas"), {"MEASURE 2.8": ["shadow AI logging"]})
        self.assertEqual(self.go(self.profile(ai_in_use="unsure", role=None,
                                              ai_areas=["invisible_usage", "input", "output"])), 0)
        # unsure: organisation-wide questions as for no AI; area questions as a consumer
        self.assertEqual(self.asked("foundation"), {"GOVERN 1.1": ["the AI policy"]})
        scope = json.loads((self.run / "ai_scope.json").read_text())
        self.assertEqual((scope["roles_asked_as"], scope["foundation_roles_asked_as"]), (["none", "consumer"], ["none"]))

    def test_the_ai_rows_go_into_one_workbook_with_the_csf_sheet(self):
        self.assertEqual(self.go(self.profile()), 0)
        # one workbook for the client: one row per subcategory, the same columns as the CSF sheet, an Area column
        import openpyxl
        import write_questionnaire as WQ
        csf = [BQ.row("GV.RM-01", ["GV.RM-01"], "GV", "Govern › Risk Management Strategy", "Is risk managed?",
                      ["a bullet"], "a risk strategy", ["process"], "full_discovery", "", "CSET: 1")]
        (self.run / "csf_rows.json").write_text(json.dumps(csf))
        out = run_file(self.run, "questionnaire")
        rows = str(self.run / "ai_rows.json")
        for argv in (["x", str(self.run / "csf_rows.json"), str(out)],
                     ["x", rows, str(out), "--framework", "ai"],
                     ["x", rows, str(out), "--framework", "ai"]):   # the last call replaces the AI sheet
            sys.argv = argv
            WQ.main()
        wb = openpyxl.load_workbook(out)
        self.assertEqual([s.title for s in wb if s.sheet_state == "visible"],
                         ["Read me", "CSF Questionnaire", "AI RMF Questionnaire", "External AI Questionnaire"])
        ws = wb["AI RMF Questionnaire"]
        header = [c.value for c in ws[2]]                                 # row 1: the instruction line
        self.assertEqual(header[:12], [c.value for c in wb["CSF Questionnaire"][2]][:1] + ["Area"] +
                         [c.value for c in wb["CSF Questionnaire"][2]][2:12])   # the CSF sheet's columns
        self.assertTrue(ws.cell(row=2, column=header.index("Status") + 1).comment)   # a note on what to choose
        got = {r[0].value: {h: r[i].value for i, h in enumerate(header)} for r in ws.iter_rows(min_row=3)}
        self.assertEqual(list(got)[:2], ["GOVERN 1.1", "GOVERN 6.1"])      # GOVERN first, one row per subcategory
        self.assertEqual(got["GOVERN 1.1"]["Area"], "Organisation-wide")
        self.assertEqual(got["GOVERN 1.1"]["Default impact"], "People, Data, Operations, Systems and assets")
        self.assertEqual({r["Question type"] for r in got.values()}, {"Describe in full"})
        self.assertIsNone(got["GOVERN 1.1"]["Who does it (team)"])        # never pre-filled
        m28 = got["MEASURE 2.8"]
        self.assertEqual(m28["Area"], ", ".join(sorted(self.names[a] for a in ("agent", "mcp_tools", "invisible_usage"))))
        self.assertTrue(m28["Cover in your answer"].startswith("• ") and "]\n" in m28["Cover in your answer"]
                        and "\nShow: " in m28["Cover in your answer"])   # several areas: each bullet tagged after
        readme = [[c.value for c in r] for r in wb["Read me"].iter_rows()]
        start = readme.index(["Area", "Kind", "What it covers", "AI threat", "Impact", "Covered elsewhere"])
        legend = readme[start + 1:]                                       # the AI areas table on the Read me
        self.assertEqual(legend[0][0], "Organisation-wide")
        named = {a for r in got.values() for a in r["Area"].split(", ")}
        self.assertTrue(named <= {r[0] for r in legend})                  # every area name explained
        sys.argv = ["x", str(self.run / "csf_rows.json"), rows, str(out)]
        with self.assertRaises(SystemExit):   # one rows file per call
            WQ.main()

    def layout(self, doc):
        f = self.tmp / "layout.json"
        f.write_text(json.dumps({"ai_rmf": doc, "external": {}}))
        self.addCleanup(setattr, BQ, "AI_QUESTIONNAIRE_ROWS", BQ.AI_QUESTIONNAIRE_ROWS)
        BQ.AI_QUESTIONNAIRE_ROWS = f

    def rows(self):
        return {r["row_id"]: r for r in json.loads((self.run / "ai_rows.json").read_text())}

    def test_the_layout_sets_the_rows(self):
        self.layout({
            "GOVERN 1.1": {"bank": "foundation", "show": "the policy",
                           "question": {"consumer": "Use?", "producer": "Build?", "both": "Use and build?"},
                           "bullets": [{"text": "policy kept", "from": [1], "roles": ["none", "consumer", "producer"]},
                                       {"text": "model law", "from": [2], "roles": ["producer"]}]},
            "GOVERN 6.1": {"bank": "foundation", "joined_into": "GOVERN 1.1",
                           "bullets": [{"text": "third-party AI risk", "from": [1], "roles": ["consumer", "producer"]},
                                       {"text": "base model", "from": [2], "roles": ["producer"]}]},
            "GOVERN 6.2": {"bank": "foundation", "question": "Fallback?", "show": "plans",
                           "bullets": [{"text": "vendor feature", "from": [1], "roles": ["consumer", "producer"]}]},
            "MEASURE 2.8": {"bank": "areas", "question": "Logged?", "show": "logs",
                            "bullets": [{"text": "actions", "from": [1]}, {"text": "weights", "from": [2]},
                                        {"text": "shadow AI", "from": [3]}, {"text": "the logs kept", "from": [],
                                                                            "areas": ["agent", "model"]}],
                            "themes": [{"title": "What the AI does", "bullets": [["MEASURE 2.8", 1], ["MEASURE 2.8", 4]]},
                                       {"title": "Your model", "bullets": [["MEASURE 2.8", 2]]},
                                       {"title": "shadow AI", "bullets": [["MEASURE 2.8", 3]]}]}})
        self.assertEqual(self.go(self.producer(ai_areas=["invisible_usage", "model", "agent", "mcp_tools"])), 0)
        rows = self.rows()
        self.assertEqual(list(rows), ["GOVERN 1.1 + 6.1", "MEASURE 2.8"])  # joined; 6.2 needs vendor AI
        g = rows["GOVERN 1.1 + 6.1"]
        self.assertEqual(g["question"], "Build?")                          # the core question for the client's role
        # the general bullet reaches a builder although its bank question is for consumers only
        self.assertEqual(g["bullets"], ["policy kept", "model law", "third-party AI risk", "base model"])
        m = rows["MEASURE 2.8"]
        n = self.names
        # a theme of several bullets: its title, then each bullet tagged; a theme of one: the bullet only
        self.assertEqual(m["bullets"], [f"What the AI does — actions [{', '.join(sorted([n['agent'], n['mcp_tools']]))}]; "
                                        f"the logs kept [{', '.join(sorted([n['agent'], n['model']]))}]",
                                        f"Weights [{n['model']}]", f"Shadow AI [{n['invisible_usage']}]"])
        self.assertEqual(self.go(self.profile(ai_areas=["invisible_usage"])), 0)
        rows = self.rows()
        self.assertEqual(rows["MEASURE 2.8"]["bullets"], ["Shadow AI"])   # themes with no area left out; one area: no tag
        self.assertEqual(rows["GOVERN 1.1 + 6.1"]["question"], "Use?")
        self.assertEqual(rows["GOVERN 1.1 + 6.1"]["bullets"], ["policy kept", "third-party AI risk"])   # no builder bullets

    def test_every_ai_question_is_full_discovery(self):
        self.assertEqual(self.go(self.profile()), 0)
        drafts = [json.loads((self.run / f"ai_questions_draft_{b}.json").read_text()) for b in ("foundation", "areas")]
        self.assertTrue(all(e["question_type"] == "full_discovery" for bank in drafts for e in bank))

    def test_missing_bank_fails(self):
        self.banks["areas"].unlink()
        self.assertEqual(self.go(self.profile()) != 0, True)
        self.assertFalse((self.run / "ai_scope.json").exists())

    def test_invalid_profiles_are_rejected_and_write_nothing(self):
        for bad in (self.profile(ai_in_use="maybe"), self.profile(role=None), self.profile(role="vendor"),
                    self.profile(ai_areas=["mobile"]), self.profile(producer={"built_on_existing_model": True}),
                    self.producer(producer=None), self.profile(ai_in_use="none", role="consumer")):
            self.assertEqual(self.go(bad), 1, bad)
            self.assertFalse((self.run / "ai_scope.json").exists())


class Mapping(unittest.TestCase):
    """prepare_ai_bank.py mapping and record_bank.py ai-mapping, on the real AI areas and mapping rules (read only)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        R.AI_MAPPING, R.AI_BUILD, R.AI_LOG_DIR = self.tmp / "mapping.json", self.tmp / "build", self.tmp / "build" / "log"
        P.AI_BUILD = R.AI_BUILD
        P.AI_WORK = R.AI_BUILD / "work"
        R.AI_BUILD.mkdir(parents=True, exist_ok=True)
        self.inp = R.load_inputs()
        self.inp["has_text"] = True   # structure only; the CIS text is local only

    def test_a_new_guide_edition_redrafts_only_the_areas_that_cite_it(self):
        import copy
        entry = {"inputs": R.mapping_input_hashes(self.inp, "agent")}          # agent cites the Agents guide only
        self.assertEqual(R.mapping_freshness(entry, "agent", self.inp), "current")
        llm = copy.deepcopy(self.inp)
        llm["sg_doc"]["sources"]["LLM"]["sha256_16"] = "new-llm-edition"
        self.assertEqual(R.mapping_freshness(entry, "agent", llm), "recheck")   # not its guide: no agent needed
        agents = copy.deepcopy(self.inp)
        agents["sg_doc"]["sources"]["AGENT"]["sha256_16"] = "new-agents-edition"
        self.assertEqual(R.mapping_freshness(entry, "agent", agents), "redraft")

    def row(self, function, sub, cis=(), why=None):
        return {"function": function, "subcategory": sub, "cis_refs": list(cis),
                "why": why or f"{sub} checks how the org handles MCP servers and tool credentials."}

    def good(self):
        return {"area": "mcp_tools", "rows": [
            self.row("MAP", "MAP 4.1", ["MCP-2.1", "MCP-2.3"]),
            self.row("MAP", "MAP 2.2"),
            self.row("MEASURE", "MEASURE 2.7", ["MCP-6.8"]),
            self.row("MEASURE", "MEASURE 2.8", ["MCP-8.2"]),
            self.row("MANAGE", "MANAGE 2.4", ["MCP-6.2"]),
            self.row("MANAGE", "MANAGE 4.3"),
        ], "no_question": []}

    def go(self, data, review=None):
        f = self.tmp / "draft.json"
        f.write_text(json.dumps(data))
        rv = None
        if review is not None:
            rv = self.tmp / "review.json"
            rv.write_text(json.dumps(review))
        a = argparse.Namespace(file=str(f), review=str(rv) if rv else None, model="test-model", session=None, prompt=None)
        try:
            R.record_ai("mapping", a)
            return 0
        except SystemExit as e:
            return e.code

    def test_agent_inputs_need_the_local_cis_text(self):
        with self.assertRaises(SystemExit) as cm:
            P.prepare_mapping(dict(self.inp, has_text=False), "mcp_tools")
        self.assertIn("CIS companion guides", str(cm.exception.code))

    def test_prepare_gives_only_the_areas_candidates(self):
        out = P.prepare_mapping(self.inp, "mcp_tools")
        doc = json.loads(out.read_text())
        rules = json.loads(R.AI_MAPPING_RULES.read_text())
        allowed = set(rules["area_cis"]["mcp_tools"]["controls"]) | {int(n) for n in rules["always_cis_controls"]["controls"]}
        cand = doc["cis_candidates"]
        self.assertTrue(cand and all(c["id"].startswith("MCP-") for c in cand))
        self.assertTrue(all(int(c["id"].split("-")[1].split(".")[0]) in allowed for c in cand))
        self.assertEqual(list(doc["subcategories"]), ["MAP", "MEASURE", "MANAGE"])   # GOVERN is foundation
        self.assertEqual(sum(len(v) for v in doc["subcategories"].values()), 72 - 19 - 12)   # and 12 foundation subs
        self.assertEqual(set(doc["function_definitions"]), {"GOVERN", "MAP", "MEASURE", "MANAGE"})
        others = {a["id"]: a for a in doc["other_areas"]}                   # the rest of the AI areas sheet
        self.assertEqual(len(others), 13)
        self.assertNotIn("mcp_tools", others)
        self.assertEqual(set(others["model_building"]), {"id", "name", "applies_to", "scope"})
        self.assertEqual(set(doc["area"]) & {"scope", "threat", "impact"}, {"scope", "threat"})   # impact is not drafted from
        self.assertEqual(doc["foundation"], ["GOVERN"] + ["MAP 1.3", "MAP 1.5", "MAP 3.4", "MEASURE 1.1", "MEASURE 1.2", "MEASURE 3.1", "MEASURE 3.2", "MEASURE 4.1", "MANAGE 1.2", "MANAGE 1.3", "MANAGE 1.4", "MANAGE 2.1"])
        self.assertIn("audit trail", [c["name"] for c in doc["rules"]["required_checks"]])

    def test_mapping_rules_match_the_cis_guides(self):
        from ai_mapping import check_mapping_rules
        rules = json.loads(R.AI_MAPPING_RULES.read_text())
        self.assertEqual(check_mapping_rules(rules, self.inp), [])
        bad = json.loads(json.dumps(rules))
        bad["always_cis_controls"]["controls"]["8"] = "Data Protection"      # wrong name for control 8
        bad["always_cis_controls"]["controls"]["19"] = "No such control"     # CIS v8.1 has 18 controls
        bad["area_cis"]["mcp_tools"]["controls"].append(42)
        bad["functions"].append("GOVERN")                                    # both mapped and foundation
        problems = check_mapping_rules(bad, self.inp)
        self.assertTrue(any("8" in p and "Audit Log Management" in p for p in problems), problems)
        self.assertTrue(any("19" in p for p in problems) and any("mcp_tools" in p and "42" in p for p in problems))
        self.assertTrue(any("split the AI RMF functions" in p for p in problems), problems)
        govern_check = json.loads(json.dumps(rules))                         # a required check on a foundation function
        govern_check["required_checks"].append({"name": "inventory", "areas": "all", "any_of": ["GOVERN 1.6"]})
        self.assertEqual(check_mapping_rules(govern_check, self.inp),
                         ["required check 'inventory': ['GOVERN 1.6'] are not subcategories of a mapped function"])

    def test_foundation_subcategories_are_asked_once_not_per_area(self):
        from ai_mapping import check_mapping_rules
        rules = json.loads(R.AI_MAPPING_RULES.read_text())
        self.assertEqual(rules["foundation"]["subcategories"], ["MAP 1.3", "MAP 1.5", "MAP 3.4", "MEASURE 1.1", "MEASURE 1.2", "MEASURE 3.1", "MEASURE 3.2", "MEASURE 4.1", "MANAGE 1.2", "MANAGE 1.3", "MANAGE 1.4", "MANAGE 2.1"])
        self.assertEqual(check_mapping_rules(rules, self.inp), [])
        for extra, words in ((["MAP 9.9"], "foundation subcategories"), (["GOVERN 1.6"], "foundation subcategories")):
            bad = json.loads(json.dumps(rules))
            bad["foundation"]["subcategories"] = extra
            self.assertTrue(any(words in p for p in check_mapping_rules(bad, self.inp)), extra)
        bad = json.loads(json.dumps(rules))                                  # a required check may not name one
        bad["foundation"]["subcategories"] = ["MEASURE 2.8"]
        self.assertTrue(any("audit trail" in p for p in check_mapping_rules(bad, self.inp)))

        doc = json.loads(P.prepare_mapping(self.inp, "mcp_tools").read_text())
        offered = [s["id"] for subs in doc["subcategories"].values() for s in subs]
        self.assertFalse(set(rules["foundation"]["subcategories"]) & set(offered))
        g = self.good()
        for sub in rules["foundation"]["subcategories"]:
            self.assertEqual(self.go(dict(g, rows=g["rows"] + [self.row(sub.split()[0], sub)])), 1, sub)
            self.assertFalse(R.AI_MAPPING.exists(), sub)
        self.assertEqual(self.go(g), 0)
        reached, _ = R.mapping_coverage(json.loads(R.AI_MAPPING.read_text()), self.inp, rules)
        self.assertTrue(set(rules["foundation"]["subcategories"]) <= reached)

    def test_bad_drafts_are_rejected_and_nothing_is_stored(self):
        g = self.good()
        rows = g["rows"]
        cases = {
            "unknown subcategory": [self.row("MAP", "MAP 9.9")] + rows,
            "subcategory of another function": [self.row("MAP", "GOVERN 2.1")] + rows,
            "safeguard not a candidate": [self.row("MAP", "MAP 3.5", ["LLM-3.1"])] + rows,
            "impact on a row (impact is the area's, not the row's)": [dict(rows[0], impact=["data"])] + rows[1:],
            "repeated row": rows + [rows[0]],
            "short why": [self.row("MAP", "MAP 3.5", why="tools")] + rows,
            "missing function": [r for r in rows if r["function"] != "MANAGE"],
            "missing audit trail": [r for r in rows if r["subcategory"] != "MEASURE 2.8"],
            "audit row without a control 8 safeguard": [dict(r, cis_refs=["MCP-6.8"]) if r["subcategory"] == "MEASURE 2.8"
                                                        else r for r in rows],
            "GOVERN row (foundation, never per area)": [self.row("GOVERN", "GOVERN 1.6", ["MCP-2.1"])] + rows,
            "also_covers an unknown subcategory": [dict(rows[0], also_covers=["MAP 9.9"])] + rows[1:],
            "also_covers its own subcategory": [dict(rows[0], also_covers=[rows[0]["subcategory"]])] + rows[1:],
            "also_covers not a list": [dict(rows[0], also_covers="MAP 1.6")] + rows[1:],
            "unknown field": [dict(rows[0], note="x")] + rows[1:],
        }
        for name, rs in cases.items():
            self.assertEqual(self.go(dict(g, rows=rs)), 1, name)
            self.assertFalse(R.AI_MAPPING.exists(), name)
        self.assertEqual(self.go(dict(g, area="no_such_area")), 1)
        self.assertEqual(self.go(dict(g, rows=[dict(rows[0], also_covers=["MAP 1.6"])] + rows[1:])), 0)   # a valid note
        R.AI_MAPPING.unlink()
        self.assertEqual(self.go(g, review=[{"function": "MAP", "subcategory": "MAP 9.9", "reason": "x"}]), 1)
        self.assertEqual(self.go(dict(g, rows=[r for r in rows if r["function"] != "MAP"],
                                      no_question=[{"function": "MAP", "reason": "Nothing about the tools' context here."}])), 0)

    def test_missing_rows_and_notes_are_recorded_once_without_flagging_good_rows(self):
        g = self.good()
        bad_reviews = [[{"function": "MANAGE", "subcategory": None, "reason": "Missing MANAGE 4.1."}],      # name it
                       [{"kind": "missing", "function": "MANAGE", "subcategory": "MANAGE 2.4", "reason": "x"}],  # a row
                       [{"kind": "missing", "function": "MANAGE", "subcategory": "MANAGE 2.1", "reason": "x"}],  # foundation
                       [{"kind": "guess", "function": "MAP", "subcategory": "MAP 2.2", "reason": "x"}]]
        for rv in bad_reviews:
            self.assertEqual(self.go(g, review=rv), 1, rv)
            self.assertFalse(R.AI_MAPPING.exists(), rv)
        review = [{"kind": "missing", "function": "MANAGE", "subcategory": "MANAGE 4.1",
                   "reason": "Nothing checks that a tool's actions can be overridden and rolled back."},
                  {"kind": "note", "function": "MEASURE", "subcategory": "MEASURE 2.7",
                   "reason": "Reaches beyond the tools themselves; the area's covers may be too narrow."}]
        self.assertEqual(self.go(g, review=review), 0)
        entry = json.loads(R.AI_MAPPING.read_text())["areas"]["mcp_tools"]
        self.assertEqual([x["subcategory"] for x in entry["missing"]], ["MANAGE 4.1"])
        self.assertNotIn("notes", entry)                                       # a note on a row flags that row
        rows = {r["subcategory"]: r for r in entry["rows"]}
        self.assertEqual(rows["MEASURE 2.7"]["status"], "needs_human_review")
        self.assertIn("Note: Reaches beyond", rows["MEASURE 2.7"]["review_reason"])
        self.assertEqual([s for s, r in rows.items() if r["status"] != "pass"], ["MEASURE 2.7"])   # no other row

    def test_a_note_on_a_subcategory_that_is_not_a_row_stays_a_note(self):
        review = [{"kind": "note", "function": "MAP", "subcategory": "MAP 1.6", "reason": "Worth a thought later."}]
        self.assertEqual(self.go(self.good(), review=review), 0)
        entry = json.loads(R.AI_MAPPING.read_text())["areas"]["mcp_tools"]
        self.assertEqual([x["subcategory"] for x in entry["notes"]], ["MAP 1.6"])
        self.assertTrue(all(r["status"] == "pass" for r in entry["rows"]))

    def test_also_covers_naming_a_row_of_the_area_is_rejected_in_a_draft(self):
        g = self.good()
        bad = dict(g, rows=[dict(g["rows"][0], also_covers=["MAP 2.2"])] + g["rows"][1:])   # MAP 2.2 is a row
        self.assertEqual(self.go(bad), 1)
        self.assertFalse(R.AI_MAPPING.exists())

    def test_a_redraft_flags_every_row_the_person_kept_and_a_note_that_repeats_a_new_row(self):
        g = self.good()
        self.assertEqual(self.go(dict(g, rows=[r for r in g["rows"] if r["subcategory"] != "MAP 2.2"])), 0)
        doc = json.loads(R.AI_MAPPING.read_text())                       # the person decides MAP 4.1, noting MAP 2.2
        for r in doc["areas"]["mcp_tools"]["rows"]:
            if r["subcategory"] == "MAP 4.1":
                r.update(decided_by="human", also_covers=["MAP 2.2"])
        R.AI_MAPPING.write_text(json.dumps(doc))
        self.assertEqual(self.go(g), 0)                                  # the re-draft brings MAP 2.2 as its own row
        rows = {r["subcategory"]: r for r in json.loads(R.AI_MAPPING.read_text())["areas"]["mcp_tools"]["rows"]}
        kept = rows["MAP 4.1"]
        self.assertEqual((kept["status"], kept["decided_by"], kept["also_covers"]), ("needs_human_review", "human", ["MAP 2.2"]))
        self.assertIn("re-drafted", kept["review_reason"])
        self.assertIn("Also covers MAP 2.2, which has its own row", kept["review_reason"])
        self.assertEqual([s for s, r in rows.items() if r["status"] != "pass"], ["MAP 4.1"])   # agent rows that passed
        self.assertEqual(self.go(g), 0)                                  # a second re-draft does not repeat the reasons
        again = {r["subcategory"]: r for r in json.loads(R.AI_MAPPING.read_text())["areas"]["mcp_tools"]["rows"]}
        self.assertEqual(again["MAP 4.1"]["review_reason"], kept["review_reason"])

    def test_an_also_covers_note_is_a_comment_not_a_row(self):
        g = self.good()
        self.assertEqual(self.go(dict(g, rows=[dict(g["rows"][0], also_covers=["MAP 1.6"])] + g["rows"][1:])), 0)
        doc = json.loads(R.AI_MAPPING.read_text())
        self.assertEqual(doc["areas"]["mcp_tools"]["rows"][0]["also_covers"], ["MAP 1.6"])   # the fact is kept
        reached, unreached = R.mapping_coverage(doc, self.inp, json.loads(R.AI_MAPPING_RULES.read_text()))
        self.assertNotIn("MAP 1.6", reached)                                                # but it is not counted
        self.assertIn("MAP 1.6", unreached)

    def test_a_redraft_that_breaks_the_rules_with_the_persons_decisions_is_rejected(self):
        self.assertEqual(self.go(self.good()), 0)
        doc = json.loads(R.AI_MAPPING.read_text())                       # as if the person removed the audit row
        doc["areas"]["mcp_tools"]["removed_by_human"] = ["MEASURE 2.8"]   # under rules that allowed it
        R.AI_MAPPING.write_text(json.dumps(doc))
        before = R.AI_MAPPING.read_text()
        self.assertEqual(self.go(self.good()), 1)
        self.assertEqual(R.AI_MAPPING.read_text(), before)

    def test_a_change_is_a_delta(self):
        self.assertEqual(self.go(self.good()), 0)
        entry = lambda: json.loads(R.AI_MAPPING.read_text())["areas"]["mcp_tools"]   # noqa: E731
        self.assertEqual(R.mapping_freshness(entry(), "mcp_tools", self.inp), "current")
        real_rules, real_areas = R.AI_MAPPING_RULES, R.AI_AREAS
        rules = json.loads(real_rules.read_text())
        tmp_rules, tmp_areas = self.tmp / "rules.json", self.tmp / "areas.json"
        try:
            impacts = json.loads(real_areas.read_text())                 # an area's impact changes: nothing to do
            for a in impacts["ai_areas"]:
                a["impact"] = ["people"] if a["id"] == "mcp_tools" else a["impact"][:1]
            tmp_areas.write_text(json.dumps(impacts))
            R.AI_AREAS = tmp_areas
            self.assertEqual(R.mapping_freshness(entry(), "mcp_tools", self.inp), "current")
            R.AI_AREAS = real_areas
            R.AI_MAPPING_RULES = tmp_rules                               # a subcategory no row uses becomes foundation
            tmp_rules.write_text(json.dumps(dict(rules, foundation=dict(rules["foundation"], subcategories=
                                 rules["foundation"]["subcategories"] + ["MAP 1.4"]))))
            self.assertEqual(R.mapping_freshness(entry(), "mcp_tools", self.inp), "recheck")
            _, lines, cleared = R.revalidate(self.inp, R.mapping_inputs(self.inp))
            self.assertEqual((lines, cleared), ([], 1))
            self.assertEqual(R.mapping_freshness(entry(), "mcp_tools", self.inp), "current")
            before = entry()["rows"]                                     # a subcategory a row uses becomes foundation
            tmp_rules.write_text(json.dumps(dict(rules, foundation=dict(rules["foundation"], subcategories=
                                 rules["foundation"]["subcategories"] + ["MAP 2.2"]))))
            _, lines, cleared = R.revalidate(self.inp, R.mapping_inputs(self.inp))
            self.assertEqual(cleared, 0)
            self.assertTrue(any("MAP 2.2 is foundation" in ln for ln in lines), lines)
            self.assertEqual((entry()["rows"], R.mapping_freshness(entry(), "mcp_tools", self.inp)), (before, "recheck"))
            R.AI_MAPPING_RULES = real_rules
            areas = json.loads(real_areas.read_text())
            for a in areas["ai_areas"]:                                  # another area's row changes: recheck
                if a["id"] == "agent":
                    a["scope"] += " Changed."
            tmp_areas.write_text(json.dumps(areas))
            R.AI_AREAS = tmp_areas
            self.assertEqual(R.mapping_freshness(entry(), "mcp_tools", self.inp), "recheck")
            for a in areas["ai_areas"]:                                  # its own row changes: re-draft
                if a["id"] == "mcp_tools":
                    a["scope"] += " Changed."
            tmp_areas.write_text(json.dumps(areas))
            self.assertEqual(R.mapping_freshness(entry(), "mcp_tools", self.inp), "redraft")
            _, lines, cleared = R.revalidate(self.inp, R.mapping_inputs(self.inp))
            self.assertEqual(cleared, 0)
            self.assertIn("re-draft", lines[0])
        finally:
            R.AI_MAPPING_RULES, R.AI_AREAS = real_rules, real_areas

    def test_recorded_with_review_and_coverage(self):
        review = [{"function": "MEASURE", "subcategory": "MEASURE 2.7", "reason": "Too generic for tool credentials."}]
        self.assertEqual(self.go(self.good(), review=review), 0)
        doc = json.loads(R.AI_MAPPING.read_text())
        rows = {r["subcategory"]: r for r in doc["areas"]["mcp_tools"]["rows"]}
        self.assertEqual(rows["MEASURE 2.7"]["status"], "needs_human_review")
        self.assertEqual(rows["MAP 4.1"]["status"], "pass")
        self.assertEqual(doc["areas"]["mcp_tools"]["inputs"]["ai_areas"],
                         R.audit.json_sha([R.drafter_view(a) for a in json.loads(R.AI_AREAS.read_text())["ai_areas"]]))
        rules = json.loads(R.AI_MAPPING_RULES.read_text())
        reached, unreached = R.mapping_coverage(doc, self.inp, rules)
        self.assertIn("GOVERN 4.1", reached)            # foundation
        self.assertIn("GOVERN 1.6", reached)
        self.assertIn("MEASURE 2.11", unreached)
        self.assertIn("MANAGE 1.2", reached)            # foundation subcategory, asked once for the organisation
        self.assertIn("MANAGE 1.1", unreached)          # not foundation: an area must reach it
        self.assertEqual(len(reached) + len(unreached), 72)
        self.assertEqual(len(list(R.AI_LOG_DIR.glob("*_mapping_mcp_tools.json"))), 1)


class FreshnessGate(unittest.TestCase):
    """check_freshness.py --ai-bank compares source hashes with what each output recorded about its inputs."""

    def setUp(self):
        import audit
        self.audit = audit
        self.tmp = Path(tempfile.mkdtemp())
        cfg = json.loads(CF.AI_PARSE_CONFIG.read_text())
        self.src = self.tmp / "source"
        self.src.mkdir()
        self.files = {"playbook": cfg["playbook"]["file"], **{g: c["file"] for g, c in cfg["guides"].items()}}
        for name in self.files.values():
            (self.src / name).write_text(f"content of {name}")
        CF.AI_SOURCE = self.src
        CF.AI_CORE, CF.AI_SAFEGUARDS = self.tmp / "core.json", self.tmp / "sg.json"
        self.want = 2                             # subcategories a complete bank must hold (stubbed)
        real_completeness = CF.bank_completeness
        CF.bank_completeness = lambda bank, doc: ((len(doc["subcategories"]) >= self.want),
                                                  f"{len(doc['subcategories'])} of {self.want}")
        self.addCleanup(setattr, CF, "bank_completeness", real_completeness)
        CF.AI_BANKS = self.tmp / "banks"
        CF.AI_PILOT = self.tmp / "pilot.json"
        real_mapping_status = CF.mapping_status   # the mapping gate has its own test (test_sheet_io.py)
        self.mapping_ok = False                   # build_everything() accepts it
        CF.mapping_status = lambda: (self.mapping_ok, "accepted (test)" if self.mapping_ok else "missing (test)")
        self.addCleanup(setattr, CF, "mapping_status", real_mapping_status)
        CF.AI_AREAS, CF.AI_AREAS_XLSX = self.tmp / "ai_areas.json", self.tmp / "ai_areas.xlsx"
        real_sheets = CF.AI_QUESTIONS_XLSX
        CF.AI_QUESTIONS_XLSX = {b: (self.tmp / f"questions_{b}.xlsx", n) for b, (_, n) in real_sheets.items()}
        self.addCleanup(setattr, CF, "AI_QUESTIONS_XLSX", real_sheets)
        for name in ("AI_BANK_EXTERNAL", "AI_EXTERNAL_XLSX", "external_completeness"):
            self.addCleanup(setattr, CF, name, getattr(CF, name))
        CF.AI_BANK_EXTERNAL, CF.AI_EXTERNAL_XLSX = self.tmp / "external.json", self.tmp / "external.xlsx"
        CF.external_completeness = lambda doc: (len(doc["subcategories"]) >= self.want,
                                                f"{len(doc['subcategories'])} of {self.want}")
        CF.AI_BANKS.mkdir()

    def sha(self, name):
        return self.audit.sha(self.src / name)

    def accept_pilot(self):
        CF.AI_PILOT.write_text(json.dumps({"accepted_on": "2026-10-14", "prompts": {
            p: self.audit.sha(REPO_ROOT / p) for p in AI_PROMPTS["questions"]}}))

    def build_everything(self, applicable=2, recorded=2):
        self.mapping_ok = True
        pb = self.sha(self.files["playbook"])
        g = {k: self.sha(self.files[k]) for k in ("LLM", "MCP", "AGENT")}
        CF.AI_CORE.write_text(json.dumps({"source_sha256_16": pb}))
        CF.AI_SAFEGUARDS.write_text(json.dumps({"sources": {k: {"sha256_16": v} for k, v in g.items()}}))
        self.want = applicable
        for bank in ("foundation", "areas"):
            (CF.AI_BANKS / f"question_bank_ai_rmf_{bank}.json").write_text(json.dumps({
                "playbook_sha256_16": pb, "guide_sha256_16": g, "subcategories": {f"S{i}": {} for i in range(recorded)},
                "summary": {"needs_human_review": 1}}))
        CF.AI_BANK_EXTERNAL.write_text(json.dumps({
            "guide_sha256_16": g, "cis_links_sha256_16": self.audit.sha(CF.CSF_CIS_CROSSWALK),
            "subcategories": {f"S{i}": {} for i in range(recorded)}}))
        self.accept_pilot()
        CF.AI_AREAS_XLSX.write_text("a spreadsheet")
        CF.AI_AREAS.write_text(json.dumps({"source_sha": self.audit.sha(CF.AI_AREAS_XLSX)}))

    def states(self):
        return {stage: ok for stage, ok, _ in CF.ai_stages()}

    def test_a_parse_without_the_local_cis_text_is_not_current(self):
        self.build_everything()
        CF.AI_SAFEGUARDS.unlink()                   # a fresh clone: only the committed ids file
        stage = next(s for s in CF.ai_stages() if s[0] == "parse")
        self.assertFalse(stage[1])
        self.assertIn("missing the CIS text", stage[2])

    def test_nothing_built_is_not_current_even_though_sources_exist(self):
        s = self.states()
        self.assertTrue(s["parse"] is False and not any(s.values()))

    def test_everything_current(self):
        self.build_everything()
        self.assertTrue(all(self.states().values()), CF.ai_stages())

    def test_incomplete_bank(self):
        self.build_everything(applicable=3, recorded=2)
        s = {stage: (ok, text) for stage, ok, text in CF.ai_stages()}
        self.assertFalse(s["bank areas"][0])
        self.assertIn("2 of 3", s["bank areas"][1])

    def test_a_changed_guide_makes_only_its_dependents_stale(self):
        self.build_everything()
        (self.src / self.files["LLM"]).write_text("changed")
        s = self.states()
        self.assertFalse(s["parse"] or s["bank foundation"] or s["bank areas"] or s["bank external"])
        self.assertTrue(s["pilot"] and s["ai areas"] and s["mapping"])   # they do not read the guides

    def test_external_bank_stage(self):
        self.build_everything()
        self.assertTrue(self.states()["bank external"])
        CF.AI_EXTERNAL_XLSX.write_text("edited")
        stages = {s: (ok, text) for s, ok, text in CF.ai_stages()}
        self.assertIn("sheet_io.py import external_questions", stages["bank external"][1])
        CF.AI_EXTERNAL_XLSX.unlink()
        doc = json.loads(CF.AI_BANK_EXTERNAL.read_text())
        doc["cis_links_sha256_16"] = "0" * 16                    # NIST's CIS references re-parsed with changes
        CF.AI_BANK_EXTERNAL.write_text(json.dumps(doc))
        self.assertFalse(self.states()["bank external"])
        CF.AI_BANK_EXTERNAL.unlink()
        self.assertEqual(dict((s, t) for s, _, t in CF.ai_stages())["bank external"], "missing")

    def test_missing_source_stops_everything(self):
        self.build_everything()
        (self.src / self.files["MCP"]).unlink()
        stages = CF.ai_stages()
        self.assertEqual([s[0] for s in stages], ["sources"])
        self.assertIn("MCP", stages[0][2])

    def test_ai_areas_stage(self):
        self.build_everything()
        self.assertTrue(self.states()["ai areas"])
        CF.AI_AREAS_XLSX.write_text("edited, not imported")
        stages = {s: (ok, text) for s, ok, text in CF.ai_stages()}
        self.assertFalse(stages["ai areas"][0])
        self.assertIn("sheet_io.py import ai_areas", stages["ai areas"][1])

    def test_a_review_sheet_edited_but_not_imported(self):
        self.build_everything()
        sheet = CF.AI_QUESTIONS_XLSX["areas"][0]
        sheet.write_text("edited")
        stages = {s: (ok, text) for s, ok, text in CF.ai_stages()}
        self.assertFalse(stages["bank areas"][0])
        self.assertIn("sheet_io.py import area_questions", stages["bank areas"][1])
        doc = json.loads((CF.AI_BANKS / "question_bank_ai_rmf_areas.json").read_text())
        doc["source_sha"] = self.audit.sha(sheet)                         # imported
        (CF.AI_BANKS / "question_bank_ai_rmf_areas.json").write_text(json.dumps(doc))
        self.assertTrue(self.states()["bank areas"])

    def test_pilot_stage(self):
        self.build_everything()
        self.assertTrue(self.states()["pilot"])
        CF.AI_PILOT.unlink()
        self.assertFalse(self.states()["pilot"])
        self.accept_pilot()
        doc = json.loads(CF.AI_PILOT.read_text())
        doc["prompts"][AI_PROMPTS["questions"][0]] = "0" * 16   # the generator prompt was edited after acceptance
        CF.AI_PILOT.write_text(json.dumps(doc))
        stages = {s: (ok, text) for s, ok, text in CF.ai_stages()}
        self.assertFalse(stages["pilot"][0])
        self.assertIn("prompt changed", stages["pilot"][1])


class CsfBankStage(unittest.TestCase):
    """check_freshness.csf_bank_stage against throwaway git repos standing in for the CSET clone and its remote."""

    def git(self, cwd, *args):
        import subprocess
        env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
               "PATH": "/usr/bin:/bin:/opt/homebrew/bin", "HOME": str(self.tmp)}
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, repo, rel, text):
        f = Path(repo) / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "c")
        return self.git(repo, "rev-parse", "HEAD")

    def setUp(self):
        import extract_cset_candidates as EX
        self.EX = EX
        self.tmp = Path(tempfile.mkdtemp())
        self.origin, self.clone = self.tmp / "origin", self.tmp / "clone"
        self.origin.mkdir()
        self.git(self.origin, "init", "-q", "-b", "main")
        self.base = self.commit(self.origin, f"{EX.SQL_SUBPATH}/1_data.sql", "-- v1")
        self.git(self.tmp, "clone", "-q", str(self.origin), str(self.clone))
        self.bank = self.tmp / "bank.json"
        CF.bank_path = lambda sector: self.bank

    def write_bank(self, commit, inputs=None):
        from build_csf_bank import bank_inputs_sha
        self.bank.write_text(json.dumps({"cset_commit": commit,
                                         "inputs_sha": inputs or bank_inputs_sha()}))

    def test_a_given_cset_commit_is_used_without_fetching_again(self):
        self.write_bank(self.base)
        missing = self.tmp / "no-cset-here"                      # git would fail on this path if it were used
        (stage, ok, text), notes = CF.csf_bank_stage("finance", missing, (self.base, [], ""))
        self.assertEqual((ok, text, notes), (True, "current", []))
        (stage, ok, text), _ = CF.csf_bank_stage("finance", missing, (None, [], "cannot check against CSET (x)"))
        self.assertEqual((ok, text), (False, "cannot check against CSET (x)"))

    def test_changed_rules_or_csf_core_make_the_bank_stale(self):
        self.write_bank(self.base, inputs={"bank_rules": "old", "csf2_core": "old"})
        ok, text, _ = self.stage()
        self.assertFalse(ok)
        self.assertIn("bank_rules.json or csf2_core.json changed", text)

    def stage(self):
        (stage, ok, text), notes = CF.csf_bank_stage("finance", self.clone)
        return ok, text, notes

    def test_missing_current_and_stale(self):
        self.assertEqual(self.stage()[:2], (False, "missing"))
        self.write_bank(self.base)
        self.assertEqual(self.stage()[:2], (True, "current"))
        self.commit(self.origin, "docs/readme.md", "x")                    # upstream moved, no migration SQL changed
        ok, text, notes = self.stage()
        self.assertTrue(ok and "no SQL changed" in text and not notes)
        self.commit(self.origin, f"{self.EX.SQL_SUBPATH}/2_data.sql", "-- v2")   # a migration changed
        ok, text, _ = self.stage()
        self.assertFalse(ok)
        self.assertIn("SQL changed", text)

    def test_unrelated_sql_elsewhere_does_not_make_the_bank_stale(self):
        self.write_bank(self.base)
        self.commit(self.origin, "DatabaseScripts/Clean-out.sql", "-- maintenance")
        self.assertTrue(self.stage()[0])

    def test_fetch_failure_is_reported_not_fatal(self):
        import shutil
        self.write_bank(self.base)
        shutil.rmtree(self.origin)
        ok, text, notes = self.stage()
        self.assertTrue(ok)                       # compared with the local commit instead
        self.assertTrue(notes and "could not check upstream" in notes[0])


class ConfirmCurrent(unittest.TestCase):
    """record_bank.py ai-confirm-current: like a CSF rebuild, a build that finds everything current resets the banks'
    age; nothing else in them changes, and nothing is stamped while anything is not current."""

    def test_only_a_fully_current_build_restamps_the_banks(self):
        from datetime import date
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(setattr, PL, "AI_BANKS", PL.AI_BANKS)
        self.addCleanup(setattr, PL, "AI_BANK_EXTERNAL", PL.AI_BANK_EXTERNAL)
        PL.AI_BANKS, PL.AI_BANK_EXTERNAL = tmp, tmp / "question_bank_external.json"
        for name in ("question_bank_ai_rmf_foundation", "question_bank_ai_rmf_areas", "question_bank_external"):
            (tmp / f"{name}.json").write_text(json.dumps({"built_on": "2026-01-01", "subcategories": {"S": 1}}))
        line, failed = PL.restamp_banks([("parse", True, "current"), ("mapping", False, "not accepted")])
        self.assertTrue(failed and "mapping (not accepted)" in line)
        self.assertEqual(json.loads((tmp / "question_bank_ai_rmf_areas.json").read_text())["built_on"], "2026-01-01")
        line, failed = PL.restamp_banks([("parse", True, "current"), ("mapping", True, "accepted")])
        self.assertFalse(failed)
        for name in ("question_bank_ai_rmf_foundation", "question_bank_ai_rmf_areas", "question_bank_external"):
            doc = json.loads((tmp / f"{name}.json").read_text())
            self.assertEqual(doc, {"built_on": date.today().isoformat(), "subcategories": {"S": 1}})


class RegressionCheck(unittest.TestCase):
    """record_bank.py ai-check: the stored mapping and banks re-checked against the rules, writing nothing."""

    def test_the_stored_mapping_passes_and_a_broken_one_is_reported(self):
        import json as J
        from ai_fixture import FIXTURE
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(setattr, R, "AI_MAPPING", R.AI_MAPPING)
        R.AI_MAPPING = FIXTURE / "mapping.json"
        inp = R.load_inputs()
        m = R.mapping_inputs(inp)
        self.assertEqual(R.stored_mapping_problems(inp, m), [])
        doc = J.loads((FIXTURE / "mapping.json").read_text())
        area = next(iter(doc["areas"]))
        doc["areas"][area]["rows"][0]["cis_refs"] = ["LLM-77.7"]
        R.AI_MAPPING = tmp / "mapping.json"
        R.AI_MAPPING.write_text(J.dumps(doc))
        problems = R.stored_mapping_problems(inp, m)
        self.assertTrue(problems and problems[0].startswith(f"mapping {area}: ") and "cis_refs" in problems[0])


class ParseUpToDate(unittest.TestCase):
    """parse_ai_rmf_sources.py reads the PDFs only when an output is missing or a source file changed."""

    def test_up_to_date_only_when_every_output_records_the_current_sources(self):
        import audit
        import parse_ai_rmf_sources as PS
        tmp = Path(tempfile.mkdtemp())
        playbook, guides = tmp / "pb.pdf", {g: tmp / f"{g}.pdf" for g in ("LLM", "MCP", "AGENT")}
        for f in (playbook, *guides.values()):
            f.write_text(f"content of {f.name}")
        sources = {"sources": {g: {"sha256_16": audit.sha(p)} for g, p in guides.items()}}
        (tmp / PS.AI_CORE.name).write_text(json.dumps({"source_sha256_16": audit.sha(playbook)}))
        (tmp / PS.AI_SAFEGUARD_IDS.name).write_text(json.dumps(sources))
        self.assertFalse(PS.up_to_date(playbook, guides, tmp))          # no local CIS text file
        (tmp / PS.AI_SAFEGUARDS.name).write_text(json.dumps(sources))
        self.assertTrue(PS.up_to_date(playbook, guides, tmp))
        guides["MCP"].write_text("a new edition")
        self.assertFalse(PS.up_to_date(playbook, guides, tmp))          # a source changed


if __name__ == "__main__":
    unittest.main()


class CsfBanksLine(unittest.TestCase):
    """check_freshness --csf: the six CSF banks are built together, so one line reports them."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        real = CF.bank_path
        self.addCleanup(setattr, CF, "bank_path", real)
        CF.bank_path = lambda sector: self.tmp / f"{sector}.json"
        from build_csf_bank import bank_inputs_sha
        self.record = {"cset_commit": "abc", "inputs_sha": bank_inputs_sha()}

    def write_all(self, **change):
        for d in CF.SECTORS:
            (self.tmp / f"{d}.json").write_text(json.dumps({**self.record, **(change if d == "finance" else {})}))

    def line(self):
        return CF.csf_banks_line(self.tmp / "no-cset", ("abc", [], ""))   # CSET's commit given: no git needed

    def test_one_line_when_the_banks_share_their_record(self):
        self.write_all()
        self.assertEqual(self.line(), ("CSF banks", True, "current"))

    def test_banks_built_from_different_records_are_reported(self):
        self.write_all(cset_commit="old")
        ok, text = self.line()[1:]
        self.assertFalse(ok)
        self.assertIn("different CSET versions", text)

    def test_missing_banks_are_named(self):
        self.write_all()
        (self.tmp / "healthcare.json").unlink()
        self.assertEqual(self.line(), ("CSF banks", False, "missing: healthcare (run /build-csf-bank)"))


class BankAge(unittest.TestCase):
    """check_bank_age.py: a client run checks only each bank's build date against its limit."""

    def setUp(self):
        from datetime import date
        self.today = date(2026, 11, 17)
        self.tmp = Path(tempfile.mkdtemp())
        self.csf = self.tmp / "csf.json"
        self.limits = {"csf_max_age_days": 365, "ai_max_age_days": 90}

    def write(self, path, built_on):
        path.write_text(json.dumps({"built_on": built_on}))

    def problems(self):
        return BA.bank_problems("finance", today=self.today, limits=self.limits, csf_file=self.csf, ai_dir=self.tmp)

    def write_all(self, csf, ai):
        self.write(self.csf, csf)
        for bank in BA.AI_QUESTION_BANKS:
            self.write(self.tmp / f"question_bank_ai_rmf_{bank}.json", ai)
        self.write(self.tmp / BA.AI_BANK_EXTERNAL.name, ai)

    def test_banks_within_their_limit_have_no_problems(self):
        self.write_all("2026-01-01", "2026-09-01")
        self.assertEqual(self.problems(), [])

    def test_a_bank_older_than_its_limit_names_the_command(self):
        self.write_all("2026-01-01", "2026-08-01")   # AI: 108 days, limit 90; CSF fine
        self.assertEqual(self.problems(), [
            "AI bank foundation is too old (built 2026-08-01, limit 90 days): run /build-ai-bank",
            "AI bank areas is too old (built 2026-08-01, limit 90 days): run /build-ai-bank",
            "External AI bank is too old (built 2026-08-01, limit 90 days): run /build-ai-bank"])

    def test_the_external_ai_bank_is_checked_too(self):
        self.write_all("2026-01-01", "2026-09-01")
        (self.tmp / BA.AI_BANK_EXTERNAL.name).write_text(json.dumps({"subcategories": {}}))   # threats, never built
        self.assertEqual(self.problems(), ["External AI bank is missing: run /build-ai-bank"])

    def test_a_missing_bank_names_the_command_to_build_it(self):
        self.assertIn("CSF bank finance is missing: run /build-csf-bank", self.problems())

