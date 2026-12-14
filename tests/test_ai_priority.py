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


def usage(name, areas, **answers):
    """An AI usage sheet row: the given answers (by column), the others at their lowest."""
    return {"name": name, "layout": "current", "area": areas[0] if areas else None, "areas": areas,
            "answers": {**LOWEST, **answers}}


# A small mapping: MAP 1.4 reached by internal_process and by customer_facing; MAP 3.3 by customer_facing; MEASURE
# 2.11 by an area with a people impact. A row carries its area's impacts.
CTX = {"foundation": ["MAP 1.5"], "rows": {
    "MAP 1.4": {"internal_process:MAP 1.4": {"area": "internal_process", "impact": ["process"]},
                "customer_facing:MAP 1.4": {"area": "customer_facing", "impact": ["process"]}},
    "MAP 3.3": {"customer_facing:MAP 3.3": {"area": "customer_facing", "impact": ["process"]}},
    "MEASURE 2.11": {"customer_facing:MEASURE 2.11": {"area": "customer_facing", "impact": ["people"]}},
}}


class Priority(unittest.TestCase):
    def setUp(self):
        self.rules = AP.load_rules()

    def test_a_usage_takes_its_worst_column_and_keeps_which_set_it(self):
        lvl = lambda **kw: AP.usage_level(usage("u", [], **kw), self.rules)  # noqa: E731
        self.assertEqual(lvl()[0], "Low")
        self.assertEqual(lvl(**{REP: "Local"}), ("Medium", [(REP, "Local")]))
        self.assertEqual(lvl(**{FIN: "Over 500k"})[0], "High")
        self.assertEqual(lvl(**{PEOPLE: "Some people affected (unfair treatment or harmful advice)"})[0], "High")
        self.assertEqual(lvl(**{PEOPLE: "Serious harm (injury or loss of life)"})[0], "Critical")
        self.assertEqual(lvl(**{LEGAL: "A regulator could act or fine us"}),
                         ("Critical", [(LEGAL, "A regulator could act or fine us")]))
        self.assertEqual(lvl(**{"Data impact": "Confidential or IP (trade secrets / designs / source code)"})[0], "Medium")
        self.assertEqual(lvl(**{"Systems and assets impact": "Changes things in your systems or acts on its own"})[0],
                         "High")

    def test_a_blank_column_counts_medium(self):
        self.assertEqual(AP.usage_level(usage("u", [], **{FIN: ""}), self.rules), ("Medium", [(FIN, "")]))

    def test_an_older_workbook_is_scored_by_its_own_columns(self):
        old = {"name": "Old", "layout": "legacy", "areas": [], "answers": {
            "Possible harm to people (injury or loss of life, unfair treatment, harmful advice)": "Yes"}}
        level, cols = AP.usage_level(old, self.rules)
        self.assertEqual(level, "Critical")
        self.assertIn(("Possible harm to people (injury or loss of life, unfair treatment, harmful advice)", "Yes"), cols)

    def priorities(self, usages, sector="consulting", areas=("internal_process", "customer_facing")):
        subs = ["GOVERN 1.1", "MAP 1.5", "MAP 1.4", "MAP 3.3", "MEASURE 2.11", "MEASURE 2.6"]
        return AP.subcategory_priorities(subs, usages, sector, areas, CTX, self.rules)

    def test_areas_take_their_highest_usage_and_govern_the_level_most_usages_have(self):
        got = self.priorities([usage("HR screening", ["internal_process"], **{REP: "Local"}),
                               usage("Chatbot", ["customer_facing"]), usage("Assistant", ["internal_process"])])
        self.assertEqual(got["GOVERN 1.1"], "Low")         # two of three usages are Low, not the worst one
        self.assertEqual(got["MAP 1.5"], "Low")            # a foundation subcategory: the same
        self.assertEqual(got["MAP 3.3"], "Low")            # only the chatbot uses customer_facing
        self.assertEqual(got["MAP 1.4"], "Medium")         # reached by HR screening and the chatbot: the highest
        self.assertIsNone(got["MEASURE 2.6"])              # no usage reaches it: the row keeps its own priority
        tie = self.priorities([usage("HR screening", ["internal_process"], **{REP: "Local"}),
                               usage("Chatbot", ["customer_facing"])])
        self.assertEqual(tie["GOVERN 1.1"], "Medium")      # a tie goes to the higher level

    def test_a_usage_on_two_rows_counts_once_in_the_govern_vote(self):
        # The chatbot is on two rows (two areas), both Medium; two other usages are Low. Counted per row it would
        # be a tie, so Medium; counted once per usage, Low wins.
        got = self.priorities([usage("Chatbot", ["customer_facing"], **{REP: "Local"}),
                               usage("Chatbot", ["vendor_ai"], **{REP: "Local"}),
                               usage("Assistant", ["internal_process"]), usage("Copilot", ["vendor_ai"])])
        self.assertEqual(got["GOVERN 1.1"], "Low")

    def test_no_usage_listed_gives_no_level(self):
        self.assertEqual(set(self.priorities([]).values()), {None})
        got = self.priorities([usage("HR screening", ["internal_process"])])
        self.assertIsNone(got["MAP 3.3"])                  # customer_facing ticked, but no usage in it

    def test_the_sector_floor_raises_people_rows_and_safety(self):
        usages = [usage("HR screening", ["internal_process"]), usage("Chatbot", ["customer_facing"])]
        other, hc, fin = (self.priorities(usages, sector=s) for s in ("consulting", "healthcare", "finance"))
        self.assertEqual((other["MEASURE 2.11"], hc["MEASURE 2.11"], fin["MEASURE 2.11"]), ("Low", "High", "High"))
        self.assertEqual(hc["MEASURE 2.6"], "High")        # no usage reaches it, but the floor lists it
        self.assertEqual((other["MAP 3.3"], hc["MAP 3.3"]), ("Low", "Low"))   # a process row stays as it was
        self.assertEqual(self.priorities([], sector="healthcare")["MEASURE 2.11"], "High")   # no usage: the floor

    def test_the_floor_never_lowers_a_critical_usage(self):
        got = self.priorities([usage("Chatbot", ["customer_facing"], **{PEOPLE: "Serious harm (injury or loss of life)"})],
                              sector="healthcare")
        self.assertEqual((got["MEASURE 2.11"], got["GOVERN 1.1"]), ("Critical", "Critical"))

    def test_why_names_the_usages_at_the_level_and_the_answer_that_set_it(self):
        usages = [usage("HR screening", ["internal_process"], **{REP: "Local"}), usage("Chatbot", ["customer_facing"]),
                  usage("Assistant", ["internal_process"], **{REP: "Local"})]
        got = AP.subcategory_levels(["GOVERN 1.1", "MAP 3.3", "MEASURE 2.11"], usages, "healthcare",
                                    ["internal_process", "customer_facing", "agent"], CTX, self.rules)
        local = {"columns": [(REP, "Local")], "area": "internal_process"}
        self.assertEqual(got["GOVERN 1.1"], ("Medium", [("system", "HR screening", local),
                                                       ("system", "Assistant", local)]))
        self.assertEqual(got["MAP 3.3"][1][0][:2], ("system", "Chatbot"))
        self.assertEqual(got["MEASURE 2.11"], ("High", [("floor", None, None)]))   # the chatbot is Low; people impact

    def test_the_accepted_mapping_gives_every_questionnaire_subcategory_a_level_or_none(self):
        from ai_bank_modules import R  # noqa: E402
        ctx = R.question_context(R.load_inputs())
        subs = sorted(set(ctx["rows"]) | set(ctx["foundation"]))
        got = AP.subcategory_priorities(subs, [usage("Chatbot", ["customer_facing", "input", "output"], **{REP: "Local"})],
                                        "finance", ["customer_facing"], ctx, self.rules)
        self.assertEqual(set(got), set(subs))
        self.assertTrue(set(got.values()) <= {"Low", "Medium", "High", "Critical", None})
        self.assertEqual(got["GOVERN 1.1"], "Medium")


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
