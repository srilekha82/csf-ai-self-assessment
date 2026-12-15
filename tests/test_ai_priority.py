"""Run: .venv/bin/python -m unittest discover -s tests -v

Priority (Critical / High / Medium / Low) per AI RMF subcategory from the AI usage sheet (scripts/ai_priority.py,
data/common/scoring_rules.json priority.ai_systems), and the usages it comes from. Pure functions; nothing is written.
The rules are the frozen copies of tests/fixtures/sample_run/rules/, the sheet's the AI fixture's."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_fixture  # noqa: E402,F401  (the frozen AI data: tests/fixtures/ai/)
import ai_priority as AP  # noqa: E402

RULES = ROOT / "tests" / "fixtures" / "sample_run" / "rules"
AP.SCORING_RULES, AP.AI_SYSTEMS_SHEET = RULES / "scoring_rules.json", ai_fixture.FIXTURE / "ai_systems_sheet.json"
PEOPLE, LEGAL, FIN, REP = "People impact", "Legal or regulatory trouble", "Financial loss", "Reputational damage"
LOWEST = {"People impact": "None", "Data impact": "Public", "Operations impact": "None", "Financial loss": "None",
          "Reputational damage": "None", "Systems and assets impact": "Only answers (no access)",
          "Legal or regulatory trouble": "None"}


def usage(name, areas, assets=(), **answers):
    """An AI usage sheet row: the given answers (by column), the others at their lowest."""
    return {"name": name, "layout": "current", "area": areas[0] if areas else None, "areas": [*areas, *assets],
            "asset_areas": list(assets), "answers": {**LOWEST, **answers}}


# A small mapping: MAP 1.4 reached by internal_process and by customer_facing; MAP 3.3 by customer_facing; MEASURE
# 2.11 by customer_facing; MEASURE 2.7 by the model (an asset area). MAP 1.5 is a foundation subcategory.
CTX = {"foundation": ["MAP 1.5", "GOVERN 1.1"], "rows": {
    "MAP 1.4": {"internal_process:MAP 1.4": {"area": "internal_process", "impact": ["process"]},
                "customer_facing:MAP 1.4": {"area": "customer_facing", "impact": ["process"]}},
    "MAP 3.3": {"customer_facing:MAP 3.3": {"area": "customer_facing", "impact": ["process"]}},
    "MEASURE 2.11": {"customer_facing:MEASURE 2.11": {"area": "customer_facing", "impact": ["people"]}},
    "MEASURE 2.7": {"model:MEASURE 2.7": {"area": "model", "impact": ["assets"]}},
}}
CUSTOMERS, OUTSIDERS = "Customers or the public affected", "Confidential or regulated - reaches outsiders (must report)"
IP = "IP (trade secrets / designs / source code / your models)"


class Priority(unittest.TestCase):
    def setUp(self):
        self.rules = AP.load_rules()

    def level(self, subs, impacts, usages):
        return AP.outcome_level(subs, impacts, usages, CTX, self.rules)

    def test_each_impact_takes_the_columns_that_count_on_it(self):
        per = lambda **kw: {k: v[0] for k, v in AP.usage_impacts(usage("u", [], **kw), self.rules).items()}  # noqa: E731
        self.assertEqual(per(), {"people": "Low", "data": "Low", "process": "Low", "assets": "Low"})
        self.assertEqual(per(**{LEGAL: "A regulator could act or fine us"}),
                         {"people": "High", "data": "High", "process": "Low", "assets": "Low"})
        self.assertEqual(per(**{REP: "Public (press / social media / the market)"}),
                         {"people": "High", "data": "Low", "process": "High", "assets": "Low"})
        self.assertEqual(per(**{FIN: "Over 500k"})["process"], "High")
        self.assertEqual(per(**{PEOPLE: "Staff affected"})["people"], "Medium")
        self.assertEqual(per(**{PEOPLE: "Serious harm or loss of life"})["people"], "Critical")
        self.assertEqual(per(**{"Data impact": "Confidential or regulated - seen only inside"})["data"], "Medium")
        self.assertEqual(per(**{"Data impact": OUTSIDERS})["data"], "High")
        self.assertEqual(per(**{"Data impact": IP})["data"], "Critical")
        self.assertEqual(per(**{"Operations impact": "Only a rebuild brings it back (the business stops)"})["process"],
                         "Critical")

    def test_a_usage_takes_its_worst_impact_and_keeps_which_answer_set_it(self):
        self.assertEqual(AP.usage_level(usage("u", [], **{LEGAL: "A regulator could act or fine us"}), self.rules),
                         ("High", [(LEGAL, "A regulator could act or fine us")]))
        self.assertEqual(AP.usage_level(usage("u", [], **{FIN: ""}), self.rules), ("Medium", [(FIN, "")]))

    def test_an_older_workbook_is_scored_by_its_own_columns(self):
        harm = "Possible harm to people (injury or loss of life, unfair treatment, harmful advice)"
        old = {"name": "Old", "layout": "legacy", "areas": [], "answers": {harm: "Yes"}}
        level, cols = AP.usage_level(old, self.rules)
        self.assertEqual(level, "High")
        self.assertIn((harm, "Yes"), cols)

    def test_an_outcome_takes_the_worst_usage_on_its_own_impacts(self):
        chatbot = usage("Chatbot", ["customer_facing"], **{PEOPLE: CUSTOMERS})
        hr = usage("HR", ["internal_process"], **{"Operations impact": "Back within your committed recovery time"})
        self.assertEqual(self.level(["MAP 1.4"], ["process"], [chatbot, hr])[0], "Medium")   # the chatbot is Low on it
        self.assertEqual(self.level(["MAP 1.4"], ["people", "process"], [chatbot, hr])[0], "High")
        self.assertEqual(self.level(["MAP 3.3"], ["process"], [hr]), (None, []))             # HR does not reach it
        self.assertEqual(self.level(["MAP 1.5"], ["process"], [hr])[0], "Medium")             # foundation: every usage

    def test_governance_and_no_usage_give_no_level(self):
        chatbot = usage("Chatbot", ["customer_facing"], **{PEOPLE: CUSTOMERS})
        self.assertEqual(self.level(["GOVERN 1.1"], ["people"], [chatbot]), (None, []))
        self.assertEqual(self.level(["MAP 3.3"], ["people"], []), (None, []))

    def test_an_asset_holding_ip_is_critical_a_usage_only_reading_it_is_not(self):
        holds = usage("Tuned model", ["model_building"], assets=["model"], **{"Data impact": IP})
        reads = usage("Copilot", ["model"], **{"Data impact": IP})
        self.assertEqual(self.level(["MEASURE 2.7"], ["assets"], [holds])[0], "Critical")
        self.assertEqual(self.level(["MEASURE 2.7"], ["assets"], [reads])[0], "Low")
        self.assertEqual(self.level(["MEASURE 2.7"], ["data"], [reads])[0], "Critical")    # the IP itself

    def test_why_names_the_usages_at_the_level_and_the_answers_that_set_it(self):
        usages = [usage("Chatbot", ["customer_facing"], **{PEOPLE: CUSTOMERS}),
                  usage("Chatbot", ["internal_process"], **{PEOPLE: CUSTOMERS}),     # the same usage, second area
                  usage("Assistant", ["customer_facing"], **{REP: "Public (press / social media / the market)"})]
        level, why = self.level(["MEASURE 2.11"], ["people"], usages)
        self.assertEqual(level, "High")
        self.assertEqual(why, [("system", "Chatbot", {"columns": [(PEOPLE, CUSTOMERS)], "area": "customer_facing"}),
                               ("system", "Assistant", {"columns": [(REP, "Public (press / social media / the market)")],
                                                        "area": "customer_facing"})])

    def test_the_accepted_mapping_gives_every_questionnaire_subcategory_a_level_or_none(self):
        from ai_bank_modules import R  # noqa: E402
        ctx = R.question_context(R.load_inputs())
        subs = sorted(set(ctx["rows"]) | set(ctx["foundation"]))
        chatbot = usage("Chatbot", ["customer_facing", "input", "output"], **{REP: "Local (staff / a few customers or partners)"})
        got = {s: AP.outcome_level([s], ["people", "data"], [chatbot], ctx, self.rules)[0] for s in subs}
        self.assertTrue(set(got.values()) <= {"Medium", None})
        self.assertIsNone(got["GOVERN 1.1"])
        self.assertTrue(any(got.values()))


class FreshClone(unittest.TestCase):
    """Scoring needs only committed files: every file the mapping context reads is tracked by git."""

    def test_the_mapping_context_reads_only_committed_files(self):
        import subprocess
        from unittest import mock
        repo = Path(__file__).resolve().parent.parent
        tracked = {repo / f for f in subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True,
                                                    check=True).stdout.splitlines()}
        real_read, real_is_file = Path.read_text, Path.is_file
        seen = []

        def read_text(path, *a, **k):
            seen.append(Path(path).resolve())
            return real_read(path, *a, **k)

        def is_file(path):
            seen.append(Path(path).resolve())
            return real_is_file(path)

        with mock.patch.object(Path, "read_text", read_text), mock.patch.object(Path, "is_file", is_file):
            ctx = AP.mapping_context()
        self.assertTrue(ctx["rows"] and ctx["foundation"])
        self.assertTrue(seen)
        self.assertEqual([p for p in seen if p.is_relative_to(repo) and p not in tracked], [])


if __name__ == "__main__":
    unittest.main()
