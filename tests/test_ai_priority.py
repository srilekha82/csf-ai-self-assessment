"""Run: .venv/bin/python -m unittest discover -s tests -v

Priority (Critical / High / Medium / Low) per AI RMF subcategory from the AI system inventory (scripts/ai_priority.py,
data/common/scoring_rules.json priority.ai_systems), and the systems it comes from. Pure functions; nothing is written. The rules and the
inventory's bands are the frozen copies of tests/fixtures/sample_run/rules/ (the AI fixture's are older: no Critical,
no legal column)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_fixture  # noqa: E402,F401  (the frozen AI data: tests/fixtures/ai/)
import ai_priority as AP  # noqa: E402

RULES = ROOT / "tests" / "fixtures" / "sample_run" / "rules"
AP.SCORING_RULES, AP.AI_SYSTEMS_SHEET = RULES / "scoring_rules.json", ai_fixture.FIXTURE / "ai_systems_sheet.json"
FIN, REP = "Financial loss if it gets things wrong", "Reputational damage if it gets things wrong"
HARM = "Possible harm to people (injury or loss of life, unfair treatment, harmful advice)"
LEGAL = "Legal or regulatory trouble if it gets things wrong"


LOWEST = {"Disruption to operations if it fails or gets things wrong": "None",
          "Effect on customers, partners or the supply chain if it gets things wrong": "None",
          "What it can act with": "No access", "Most sensitive data it uses": "Public"}


def system(name, areas, fin="None", rep="None", harm="No", legal="None", **other):
    """An AI systems sheet row: the given answers, the other bands at their lowest unless given (by header)."""
    return {"name": name, "areas": areas, FIN: fin, REP: rep, HARM: harm, LEGAL: legal, **LOWEST, **other}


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

    def test_a_system_takes_its_worst_band_and_a_blank_counts_high(self):
        lvl = lambda **kw: AP.system_level(system("s", [], **kw), self.rules)  # noqa: E731
        self.assertEqual(lvl(), "Low")
        self.assertEqual(lvl(rep="Local"), "Medium")
        self.assertEqual(lvl(fin="Over 500k"), "High")
        self.assertEqual(lvl(harm="Yes"), "Critical")
        self.assertEqual(lvl(legal="A complaint or a contract dispute"), "Medium")
        self.assertEqual(lvl(legal="A regulator could act or fine us"), "Critical")
        self.assertEqual(lvl(fin=""), "High")
        acts, data = "What it can act with", "Most sensitive data it uses"
        self.assertEqual(lvl(**{acts: "Read only"}), "Medium")
        self.assertEqual(lvl(**{acts: "A person's or service's own rights (read and write)"}), "High")
        self.assertEqual(lvl(**{data: "Internal"}), "Low")
        self.assertEqual(lvl(**{data: "Regulated (personal / payment / health data)"}), "High")
        self.assertEqual(lvl(**{"Disruption to operations if it fails or gets things wrong": ""}), "High")   # blank

    def priorities(self, systems, sector="consulting", areas=("internal_process", "customer_facing")):
        subs = ["GOVERN 1.1", "MAP 1.5", "MAP 1.4", "MAP 3.3", "MEASURE 2.11", "MEASURE 2.6"]
        return AP.subcategory_priorities(subs, systems, sector, areas, CTX, self.rules)

    def test_areas_take_their_systems_and_foundation_takes_the_whole_organisation(self):
        got = self.priorities([system("HR screening", ["internal_process"], rep="Local"),
                               system("Chatbot", ["customer_facing"])])
        self.assertEqual(got["GOVERN 1.1"], "Medium")      # organisation-wide: the highest system
        self.assertEqual(got["MAP 1.5"], "Medium")
        self.assertEqual(got["MAP 3.3"], "Low")            # only the chatbot uses customer_facing
        self.assertEqual(got["MAP 1.4"], "Medium")         # two areas' rows (HR screening, chatbot): the highest
        self.assertEqual(got["MEASURE 2.11"], "Low")
        self.assertEqual(got["MEASURE 2.6"], "High")       # no row reaches it for this client: unknown counts high

    def test_an_area_no_system_is_marked_with_and_no_inventory_count_high(self):
        got = self.priorities([system("HR screening", ["internal_process"])])
        self.assertEqual((got["MAP 1.4"], got["MAP 3.3"]), ("High", "High"))
        self.assertEqual(set(self.priorities([]).values()), {"High"})

    def test_the_sector_floor_raises_people_rows_and_safety(self):
        systems = [system("HR screening", ["internal_process"]), system("Chatbot", ["customer_facing"])]
        other, hc, fin = (self.priorities(systems, sector=s) for s in ("consulting", "healthcare", "finance"))
        self.assertEqual((other["MEASURE 2.11"], hc["MEASURE 2.11"], fin["MEASURE 2.11"]), ("Low", "High", "High"))
        self.assertEqual(hc["MEASURE 2.6"], "High")
        self.assertEqual((other["MAP 3.3"], hc["MAP 3.3"]), ("Low", "Low"))   # a process row stays as it was

    def test_the_floor_never_lowers_a_critical_system(self):
        got = self.priorities([system("Chatbot", ["customer_facing"], harm="Yes")], sector="healthcare")
        self.assertEqual((got["MEASURE 2.11"], got["GOVERN 1.1"]), ("Critical", "Critical"))
        self.assertEqual(got["MEASURE 2.6"], "High")     # no row reaches it: unknown, at the floor

    def test_why_names_the_systems_at_the_level(self):
        systems = [system("HR screening", ["internal_process"], rep="Local"), system("Chatbot", ["customer_facing"]),
                   system("Assistant", ["internal_process"], rep="Local")]
        got = AP.subcategory_levels(["GOVERN 1.1", "MAP 3.3", "MEASURE 2.11"], systems, "healthcare",
                                    ["internal_process", "customer_facing", "agent"], CTX, self.rules)
        self.assertEqual(got["GOVERN 1.1"], ("Medium", [("system", "HR screening"), ("system", "Assistant")]))
        self.assertEqual(got["MAP 3.3"], ("Low", [("system", "Chatbot")]))
        self.assertEqual(got["MEASURE 2.11"], ("High", [("floor", None)]))   # the chatbot is Low; people impact
        none = AP.subcategory_levels(["GOVERN 1.1"], [], "consulting", [], CTX, self.rules)
        self.assertEqual(none["GOVERN 1.1"], ("High", [("unknown", None)]))

    def test_the_accepted_mapping_gives_every_questionnaire_subcategory_a_level(self):
        from ai_bank_modules import R  # noqa: E402
        ctx = R.question_context(R.load_inputs())
        subs = sorted(set(ctx["rows"]) | set(ctx["foundation"]))
        got = AP.subcategory_priorities(subs, [system("Chatbot", ["customer_facing", "output"], rep="Local")],
                                        "finance", ["customer_facing", "output"], ctx, self.rules)
        self.assertEqual(set(got), set(subs))
        self.assertTrue(set(got.values()) <= {"Low", "Medium", "High", "Critical"})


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
