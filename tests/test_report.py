"""Stage 3: the roadmap and the reports, against the sample run's expected profiles (tests/fixtures/sample_run/). The
rules are the frozen copies (tests/fixtures/rules/, tests/frozen_rules.py), so tuning the real files never breaks
these tests.
Everything is written to temp folders."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import json
from urllib.parse import unquote
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import report  # noqa: E402
import roadmap  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "sample_run"
EXPECTED = FIXTURE / "expected"
SAMPLE = {"GV.PO-01", "PR.AA-05", "PR.DS-11", "RC.RP-01", "ID.RA-03", "GV.SC-01", "GV.SC-02", "GV.SC-10",
          "GOVERN 1.3", "GOVERN 4.2", "MANAGE 3.1", "MANAGE 3.2"}


def link(pre, dep, strength="move", kind="dependency", framework="csf"):
    return {"framework": framework, "prerequisite": pre, "dependant": dep, "kind": kind, "strength": strength,
            "basis": "own_judgement", "why": "test link"}


def sample_run() -> Path:
    run_dir = Path(tempfile.mkdtemp()) / "Sample_2026-12-09"
    run_dir.mkdir()
    for f in [*EXPECTED.glob("*.xlsx"), EXPECTED / "profile_data.json"]:
        shutil.copy(f, run_dir / f.name)
    return run_dir


def outcome(oid, priority, current, target, framework="csf", row=0):
    return {"framework": framework, "id": oid, "function": "GV", "category": oid.split("-")[0],
            "description": "", "priority": priority, "current": current, "target": target,
            "gap": max(target - current, 0), "owner": "", "todo": [], "proof": "", "references": "", "notes": "",
            "review": None, "detail": [], "row": row}


def external(o, lvl, rules, threat="New AI threats not assessed"):
    """The External AI outcome of an answer at level `lvl` on outcome o's row (profile_data.json external)."""
    csf = {"rows": {o["id"]: {"function": o["function"], "category": o["category"], "description": "", "notes": "", "row": o["row"]}},
           "outcomes": [o]}
    data = {"csf": {}, "external": [{"subcategory": o["id"], "threat": threat, "level": lvl, "priority": o["priority"],
                                     "target": o["target"]}]}
    return roadmap.external_outcomes(csf, data, rules)


class SampleRoadmap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = roadmap.load_rules()
        cls.data = json.loads((EXPECTED / "profile_data.json").read_text(encoding="utf-8"))
        cls.profiles = {f: roadmap.read_profile(EXPECTED / roadmap.profile_path("Sample_2026-12-09", f).name, f,
                                                cls.rules, cls.data) for f in roadmap.FRAMEWORKS}
        cls.outcomes = [o for f in roadmap.FRAMEWORKS for o in cls.profiles[f]["outcomes"]]
        cls.external = roadmap.external_outcomes(cls.profiles["csf"], cls.data, cls.rules)
        cls.steps = roadmap.build_roadmap(cls.outcomes + cls.external, cls.rules)
        cls.labels = {p["id"]: p["label"] for p in cls.rules["phases"]}

    def test_the_frozen_tree_gives_each_path_line(self):
        path = {(s["id"], s["to"]): s.get("path", {}) for s in self.steps}
        self.assertEqual(path[("RC.RP-01", 2)]["builds_on"], "PR.DS-11 (level 1 to 2, 0-3 months)")
        self.assertEqual(path[("PR.DS-11", 2)]["needed_by"], "RC.RP-01")
        self.assertNotIn("needed_by", path[("PR.DS-11", 3)])            # outcome lines on its first step only
        self.assertEqual(path[("RC.RP-01", 2)]["improves"], "GV.PO-01")
        self.assertEqual(path[("RC.RP-01", 3)]["builds_on"], "PR.DS-11 (level 2 to 3, 3-6 months)")
        self.assertTrue(all("revisit_when" not in s.get("path", {}) for s in self.steps))
        # GV.PO-01 is Medium with the minimum target 3 (healthcare, CSF only); GOVERN 1.3 and 4.2 are Medium at level 1
        # (no evidence), target 2. All get steps, and as governance outcomes they are the foundations
        self.assertEqual([[x["id"] for x in roadmap.foundations(self.steps, f)] for f in ("csf", "ai_rmf")],
                         [["GV.PO-01", "GV.SC-01"], ["GOVERN 1.3", "GOVERN 4.2"]])

    def test_the_roadmap_the_sample_must_give(self):
        got = {}
        for s in self.steps:
            got.setdefault((s["framework"], s["id"], s["outcome"]["priority"]), []).append(
                (s["from"], s["to"], self.labels[s["phase"]]))
        self.assertEqual(got, {
            ("csf", "PR.AA-05", "High"): [(1, 2, "0-3 months"), (2, 3, "3-6 months")],   # SoA text only: no evidence
            ("csf", "PR.DS-11", "High"): [(1, 2, "0-3 months"), (2, 3, "3-6 months")],
            ("csf", "RC.RP-01", "High"): [(1, 2, "0-3 months"), (2, 3, "3-6 months")],
            ("csf", "ID.RA-03 (External AI)", "Medium"): [(0, 1, "3-6 months"), (1, 2, "6-12 months"),
                                                           (2, 3, "Later (12+ months)")],
            ("csf", "GV.PO-01", "Medium"): [(2, 3, "3-6 months")],
            ("csf", "GV.SC-01", "Medium"): [(2, 3, "3-6 months")],     # rated with its category (GV.SC at 2)
            ("ai_rmf", "MANAGE 3.1", "High"): [(2, 3, "0-3 months")],
            ("ai_rmf", "GOVERN 1.3", "Medium"): [(1, 2, "3-6 months")],
            ("ai_rmf", "GOVERN 4.2", "Medium"): [(1, 2, "3-6 months")],
            # Medium CSF outcomes aim for 3 (healthcare: the minimum target); AI RMF Medium outcomes keep target 2.
            # GOVERN 1.3 + 4.2 have no evidence, so they count as level 1. GV.SC-02, raised to 3 on its own evidence,
            # is at its target
        })

    def test_no_steps_for_a_level_above_target_or_not_applicable(self):
        ids = {s["id"] for s in self.steps}
        self.assertFalse(ids & {"ID.RA-03", "GV.SC-10", "MANAGE 3.2"})   # above target; not applicable; not asked

    def test_order_within_a_phase(self):
        first = [s["id"] for s in self.steps if s["phase"] == "0-3"]
        self.assertEqual(first, ["PR.AA-05", "PR.DS-11", "RC.RP-01", "MANAGE 3.1"])   # largest gap first, then CSF

    def test_summary(self):
        counts = roadmap.phase_counts(self.steps, self.rules)
        self.assertEqual(counts["csf"], {"0-3": 3, "3-6": 6, "6-12": 1, "later": 1})
        self.assertEqual(counts["ai_rmf"], {"0-3": 1, "3-6": 2, "6-12": 0, "later": 0})

    def test_an_external_ai_step_says_why_the_outcome_matters_more(self):
        o = outcome("ID.RA-03", "Medium", 2, 2)
        csf = {"rows": {"ID.RA-03": {"function": "ID", "category": "ID.RA", "description": "Threats are recorded", "notes": "",
                                     "row": 1}}, "outcomes": [o]}
        answer = {"subcategory": "ID.RA-03", "threat": "New threats", "level": 0, "priority": "Medium", "target": 2}
        said = lambda e: roadmap.external_outcomes(csf, {"csf": {}, "external": [e]}, self.rules)[0]["description"]  # noqa: E731
        self.assertEqual(said(answer), "External AI: New threats. Threats are recorded")
        self.assertEqual(said({**answer, "matters_more": "Old lists miss them."}),
                         "External AI: New threats. Old lists miss them. Threats are recorded")

    def test_an_external_ai_answer_below_target_gets_its_own_steps(self):
        # ID.RA-03 is at 4 for CSF (no steps) but at 0 for External AI, below its target 3
        ext = [s for s in self.steps if s["id"] == "ID.RA-03 (External AI)"]
        self.assertEqual([(s["from"], s["to"]) for s in ext], [(0, 1), (1, 2), (2, 3)])
        self.assertEqual(ext[0]["outcome"]["description"].split(". ")[0],
                         "External AI: New AI threats not assessed")
        self.assertIn("Cover this outcome against AI used by others: New AI threats not assessed",
                      ext[0]["content"]["todo"])
        levels = self.rules["scoring"]["target_levels"]
        self.assertTrue(ext[0]["content"]["proves"].startswith(levels["1"]["evidence"]))

    def test_an_external_ai_answer_counts_even_when_its_csf_outcome_is_not_applicable(self):
        csf = {**self.profiles["csf"], "outcomes": [o for o in self.profiles["csf"]["outcomes"] if o["id"] != "ID.RA-03"]}
        ext = roadmap.external_outcomes(csf, self.data, self.rules)
        self.assertEqual([(o["id"], o["current"], o["target"]) for o in ext], [("ID.RA-03 (External AI)", 0, 3)])
        self.assertTrue(ext[0]["control_missing"])
        step = [s for s in roadmap.build_roadmap(ext, self.rules) if s["to"] == 1][0]
        self.assertEqual(step["path"]["builds_on"], "ID.RA-03 is marked Not applicable: check which control counters "
                                                    "this threat, and build it if none does")

    def test_joined_rows_each_get_steps_and_show_answered_together(self):
        for oid in ("GOVERN 1.3", "GOVERN 4.2"):                          # at their target: no steps
            (o,) = [o for o in self.outcomes if o["id"] == oid]
            self.assertIn("Answered together", o["notes"])

    def test_what_proves_it_is_the_steps_level(self):
        levels = self.rules["scoring"]["target_levels"]
        for s in self.steps:
            self.assertTrue(s["content"]["proves"].startswith(levels[str(s["to"])]["evidence"]), s["id"])
            self.assertEqual(s["content"]["requires"], levels[str(s["to"])]["requires"])
            self.assertNotIn(levels["4"]["requires"], s["content"]["todo"])
        m31 = next(s for s in self.steps if s["id"] == "MANAGE 3.1" and s["to"] == 3)   # the level 3 step
        self.assertEqual((m31["content"]["owner"], m31["content"]["references"]), ("Procurement", ""))
        self.assertIn("Re-assessment records", m31["content"]["proves"])
        rc = next(s for s in self.steps if s["id"] == "RC.RP-01")
        self.assertEqual(rc["content"]["owner"], "IT, Security")

    def test_key_points(self):
        p = report.key_points(self.outcomes, self.external, self.rules)
        self.assertEqual(sorted(p), ["check", "external_ai", "top_gaps"])
        self.assertEqual({f: [o["id"] for o in v] for f, v in p["top_gaps"].items()},   # per framework, CSF first
                         {"csf": ["PR.AA-05", "PR.DS-11", "RC.RP-01", "GV.PO-01", "GV.SC-01"],
                          "ai_rmf": ["MANAGE 3.1", "GOVERN 1.3", "GOVERN 4.2"]})
        self.assertEqual(list(p["top_gaps"]), ["csf", "ai_rmf"])
        self.assertEqual([(o["id"], o["ext_level"], o["target"]) for o in p["external_ai"]], [("ID.RA-03", 0, 3)])
        self.assertEqual([(o["id"], o["review"]) for o in p["check"]],      # lowered and level 4 claims, one list
                         [("PR.AA-05", "lowered"), ("PR.DS-11", "lowered"), ("GV.PO-01", "lowered"),
                          ("ID.RA-03", "level_4_review"), ("GOVERN 1.3", "lowered"),
                          ("GOVERN 4.2", "lowered")])                       # per framework, High first

    def test_heatmap_x_of_y_and_grey_cells(self):
        csf = report.heatmap_cells(self.profiles["csf"])
        xy = {k: (c["x"], c["y"]) for k, c in csf.items()}
        self.assertEqual([xy[("PR.AA", lvl)] for lvl in range(1, 5)], [(1, 1), (0, 1), (0, 1), (0, 0)])
        self.assertEqual([xy[("PR.DS", lvl)] for lvl in range(1, 5)], [(1, 1), (0, 1), (0, 1), (0, 0)])
        self.assertEqual([xy[("ID.RA", lvl)] for lvl in range(1, 5)], [(1, 1), (1, 1), (1, 1), (0, 0)])   # target 3
        self.assertEqual([xy[("RC.RP", lvl)] for lvl in range(1, 5)], [(1, 1), (0, 1), (0, 1), (0, 0)])
        # GV.SC-01 at 2 (with its category) and GV.SC-02 at 3, both target 3; GV.SC-10: Included No
        self.assertEqual([xy[("GV.SC", lvl)] for lvl in range(1, 5)], [(2, 2), (2, 2), (1, 2), (0, 0)])
        self.assertEqual(sum(c["y"] > 0 for c in csf.values()), 18)
        ai = report.heatmap_cells(self.profiles["ai_rmf"])
        self.assertEqual([(ai[("MANAGE 3", lvl)]["x"], ai[("MANAGE 3", lvl)]["y"]) for lvl in range(1, 5)],
                         [(1, 1), (1, 1), (0, 1), (0, 0)])
        self.assertEqual(sum(c["y"] > 0 for c in ai.values()), 7)
        grey = self.rules["style"]["level_colours"]["none"]
        bands = self.rules["style"]["heatmap_shades"]
        self.assertEqual(report.share_colour(0, 0, "#4BB2E0", self.rules), grey)
        self.assertEqual(report.share_colour(1, 1, "#4BB2E0", self.rules), report.shade("#4BB2E0", bands[-1]["shade"]))
        self.assertEqual(report.share_colour(0, 1, "#4BB2E0", self.rules), report.shade("#4BB2E0", bands[0]["shade"]))
        self.assertEqual(report.shade("#4BB2E0", 0), "#4BB2E0")                         # the function's own colour
        self.assertEqual((report.shade("#4BB2E0", 1), report.shade("#4BB2E0", -1)), ("#FFFFFF", "#000000"))
        darker = [sum(int(report.shade("#4BB2E0", b["shade"])[i:i + 2], 16) for i in (1, 3, 5)) for b in bands]
        self.assertEqual(darker, sorted(darker, reverse=True))                         # more reached: darker
        csf_colour = {f["id"]: f["colour"] for f in self.profiles["csf"]["functions"]}["PR"]
        self.assertIn(report.share_colour(*[(c["x"], c["y"]) for k, c in csf.items() if k == ("PR.AA", 1)][0],
                                          csf_colour, self.rules), report.heatmap_svg(self.profiles["csf"], csf, self.rules))
        svg = report.heatmap_svg(self.profiles["csf"], csf, self.rules)
        self.assertEqual(svg.count('class="cell" '), 18)
        self.assertEqual(svg.count('class="cell empty"'), 4 * len(self.profiles["csf"]["categories"]) - 18)

    def test_spider_averages(self):
        values, empty = report.spider_values(self.profiles["csf"], "function")
        self.assertEqual(values, [("GV", 2.3, 3.0), ("ID", 4.0, 4.0), ("PR", 1.0, 3.0), ("RC", 1.0, 3.0)])
        # ID.RA-03 is at 4 with target 3: it counts at its current level, so the target line never falls inside
        self.assertEqual(empty, ["DE", "RS"])
        values, _ = report.spider_values(self.profiles["ai_rmf"], "category")
        self.assertEqual(values, [("GOVERN 1", 1.0, 2.0), ("GOVERN 4", 1.0, 2.0), ("MANAGE 3", 2.0, 3.0)])

    def test_spider_in_the_function_colours(self):
        values, empty = report.spider_values(self.profiles["ai_rmf"], "category")
        colours = report.spoke_colours(self.profiles["ai_rmf"], "category")
        govern = {f["id"]: f["colour"] for f in self.profiles["ai_rmf"]["functions"]}["GOVERN"]
        self.assertEqual((colours["GOVERN 1"], colours["GOVERN 4"]), (govern, govern))   # a category: its function's
        svg = report.spider_svg(values, empty, colours, report.function_legend(self.profiles["ai_rmf"]), self.rules)
        self.assertEqual(svg.count(f'fill="{govern}"'), 4)                  # GOVERN 1 and 4: a band and a point each
        self.assertIn(f'class="swatch" style="background:{govern}"', svg)   # the function legend

    def test_the_window_shows_the_priority_why_and_the_ai_usage_by_name(self):
        self.assertEqual(report.short_name("Patient triage chatbot (vendor): suggests urgency", [" (", ": "]),
                         "Patient triage chatbot")
        self.assertEqual(report.short_name("Copilot", [" (", ": "]), "Copilot")
        self.assertEqual(report.window_notes("Priority High (x); target 3.\nLevel 4 is self-rated: for review.",
                                             {"line": "Priority High (x); target 3."}), "Level 4 is self-rated: for review.")
        self.assertEqual(report.window_notes("Edited by the reviewer", {"line": "Priority High (x); target 3."}),
                         "Edited by the reviewer")
        steps = roadmap.build_roadmap(self.outcomes, self.rules)
        csf = report.plan_data("csf", steps, self.rules)["PR.DS-11"]
        facts = dict(map(tuple, csf["facts"]))
        self.assertTrue(facts["Priority"].startswith("High, target 3\nIf the personal, payment or health data"))
        self.assertEqual(facts["Why this priority"].splitlines()[0], "Worst case: regulated data (3)")
        self.assertEqual(facts["Notes"], "Level lowered from 2 to 1: no process described, no evidence.")   # not the
        # priority lines, in plain words (Why this priority) or the reviewer's (the Notes column)
        self.assertIn("This protection: without it, harm gets in directly, and the harm could not be undone",
                      facts["Why this priority"])
        self.assertIsNone(csf["systems"])
        m31 = report.plan_data("ai_rmf", steps, self.rules)["MANAGE 3.1"]
        self.assertIn("Your AI usage: data at most 3, from Patient triage chatbot",
                      dict(map(tuple, m31["facts"]))["Why this priority"])
        self.assertEqual([i["title"].split(": ")[0] for i in m31["systems"]["items"]],
                         ["Patient triage chatbot", "Patient triage chatbot"])   # by short name
        rm = self.rules["pages"]
        self.assertEqual(report.usage_line({"name": "Chargeback agent - drafts responses", "area": "Internal decisions "
                                            "and workflows", "reason": "Legal or regulatory trouble: A regulator could "
                                            "act or fine us", "threat": "Decisions made on wrong output."}, rm),
                         {"title": "Chargeback agent: Legal or regulatory trouble: A regulator could act or fine us",
                          "threat": "Internal decisions and workflows: Decisions made on wrong output."})
        self.assertEqual(report.usage_line("Copilot (Microsoft)", rm), {"title": "Copilot", "threat": ""})   # an older run

    def test_the_hub_warns_when_one_priority_dominates(self):
        # the sample: CSF 3 of 5 High (60%, not above it); AI RMF 1 of 3 High, 2 Medium: a Medium majority is expected
        self.assertEqual(report.dominance(self.outcomes, self.rules), [])
        medium = [{"framework": "csf", "priority": "Medium"}] * 9 + [{"framework": "csf", "priority": "High"}]
        self.assertEqual(report.dominance(medium, self.rules), [])
        many = [{"framework": "csf", "priority": "High"}] * 7 + [{"framework": "csf", "priority": "Medium"}] * 3 + \
               [{"framework": "ai_rmf", "priority": "High"}] * 3 + [{"framework": "ai_rmf", "priority": "Low"}] * 2
        self.assertEqual(report.dominance(many, self.rules), [
            "CSF 2.0: 7 of 10 outcomes (70%) are Critical or High, so priority does not separate the work here. The roadmap orders "
            "it by gap: start with the largest."])                               # AI RMF at 60%: not above it

    def test_the_hub_says_when_no_ai_usage_was_listed(self):
        self.assertIn("No AI usage was listed", report.no_usage_note({"ai_usage": {"listed": 0}}, self.rules))
        self.assertEqual(report.no_usage_note({"ai_usage": {"listed": 2}}, self.rules), "")
        self.assertEqual(report.no_usage_note({}, self.rules), "")       # no AI, or a run scored before the sheet

    def test_not_applicable_is_left_out(self):
        ids = {o["id"] for o in self.outcomes}
        self.assertFalse(ids & {"GV.SC-10", "MANAGE 3.2"})
        self.assertEqual(ids, SAMPLE - {"GV.SC-10", "MANAGE 3.2"})


class Phases(unittest.TestCase):
    def setUp(self):
        self.rules = roadmap.load_rules()
        self.rules["dependencies"] = []

    def phases(self, steps):
        return [(s["id"], s["to"], s["phase"]) for s in steps]

    def test_each_later_step_one_phase_on_and_the_last_phase_holds_the_rest(self):
        steps = roadmap.build_roadmap([outcome("GV.OC-01", "Medium", 1, 4), outcome("GV.OC-02", "Low", 1, 4, row=1)],
                                      self.rules)
        self.assertEqual(sorted(self.phases(steps)), [
            ("GV.OC-01", 2, "3-6"), ("GV.OC-01", 3, "6-12"), ("GV.OC-01", 4, "later"),
            ("GV.OC-02", 2, "6-12"), ("GV.OC-02", 3, "later"), ("GV.OC-02", 4, "later")])

    def test_a_move_link_pulls_the_prerequisite_up_and_puts_it_first(self):
        self.rules["dependencies"] = [link("GV.OC-02", "GV.OC-01")]
        steps = roadmap.build_roadmap([outcome("GV.OC-01", "Critical", 2, 3), outcome("GV.OC-02", "Low", 1, 4, row=1)],
                                      self.rules)
        self.assertEqual(self.phases(steps), [
            ("GV.OC-02", 2, "0-3"), ("GV.OC-02", 3, "0-3"), ("GV.OC-01", 3, "0-3"), ("GV.OC-02", 4, "later")])
        self.assertEqual(steps[2]["path"]["builds_on"], "GV.OC-02 (level 2 to 3, 0-3 months)")

    def test_a_prerequisite_already_earlier_does_not_move(self):
        self.rules["dependencies"] = [link("GV.OC-02", "GV.OC-01")]
        steps = roadmap.build_roadmap([outcome("GV.OC-01", "Low", 1, 2), outcome("GV.OC-02", "High", 1, 2, row=1)],
                                      self.rules)
        self.assertEqual(self.phases(steps), [("GV.OC-02", 2, "0-3"), ("GV.OC-01", 2, "6-12")])

    def test_an_order_link_keeps_phases_and_puts_the_prerequisite_first(self):
        self.rules["dependencies"] = [link("GV.OC-02", "GV.OC-01", "order")]
        outs = [outcome("GV.OC-01", "Critical", 2, 3), outcome("GV.OC-02", "High", 2, 3, row=1),
                outcome("GV.OC-03", "Low", 1, 2, row=2)]
        self.assertEqual(self.phases(roadmap.build_roadmap(outs, self.rules)),
                         [("GV.OC-02", 3, "0-3"), ("GV.OC-01", 3, "0-3"), ("GV.OC-03", 2, "6-12")])
        self.rules["dependencies"] = [link("GV.OC-03", "GV.OC-01", "order")]      # Low stays in its own phase
        self.assertEqual(self.phases(roadmap.build_roadmap(outs, self.rules)),
                         [("GV.OC-01", 3, "0-3"), ("GV.OC-02", 3, "0-3"), ("GV.OC-03", 2, "6-12")])

    def test_a_parallel_link_moves_and_reorders_nothing_and_says_revisit_when(self):
        outs = [outcome("ID.AM-01", "Critical", 2, 3), outcome("GV.PO-01", "High", 2, 3, row=1)]
        plain = self.phases(roadmap.build_roadmap(outs, self.rules))
        self.rules["dependencies"] = [link("GV", "ID", "parallel")]
        steps = roadmap.build_roadmap(outs, self.rules)
        self.assertEqual(self.phases(steps), plain)
        self.assertEqual(steps[0]["path"], {})
        self.assertEqual(steps[0]["revisit"], [("GV.PO-01", 3)])

    def test_a_category_or_function_link_covers_every_subcategory_under_it(self):
        self.rules["dependencies"] = [link("GV.OC", "GV.RM")]
        outs = [outcome("GV.RM-01", "Critical", 2, 3), outcome("GV.OC-01", "Low", 2, 3, row=1),
                outcome("GV.OC-02", "Low", 2, 3, row=2)]
        self.assertEqual(self.phases(roadmap.build_roadmap(outs, self.rules)),
                         [("GV.OC-01", 3, "0-3"), ("GV.OC-02", 3, "0-3"), ("GV.RM-01", 3, "0-3")])

    def test_builds_on_starts_with_the_outcomes_a_link_names_itself(self):
        self.rules["dependencies"] = [link("ID", "PR", "order"), link("ID.RA-05", "PR", "order")]
        outs = [outcome(i, "High", 2, 3, row=n) for n, i in enumerate(("ID.AM-01", "ID.AM-02", "ID.RA-05", "PR.AA-01"))]
        path = {s["id"]: s["path"] for s in roadmap.build_roadmap(outs, self.rules)}
        self.assertEqual([x.split(" (")[0] for x in path["PR.AA-01"]["builds_on"].split("; ")],
                         ["ID.RA-05", "ID.AM-01", "ID.AM-02"])

    def test_a_chain_of_three_moves_twice(self):
        self.rules["dependencies"] = [link("GV.OC-03", "GV.OC-02"), link("GV.OC-02", "GV.OC-01")]
        outs = [outcome("GV.OC-01", "Critical", 2, 3), outcome("GV.OC-02", "Medium", 2, 3, row=1),
                outcome("GV.OC-03", "Low", 2, 3, row=2)]
        self.assertEqual(self.phases(roadmap.build_roadmap(outs, self.rules)),
                         [("GV.OC-03", 3, "0-3"), ("GV.OC-02", 3, "0-3"), ("GV.OC-01", 3, "0-3")])

    def test_a_feedback_link_orders_nothing_and_says_improves(self):
        outs = [outcome("GV.PO-01", "Critical", 2, 3), outcome("RC.RP-01", "Low", 2, 3, row=1)]
        plain = self.phases(roadmap.build_roadmap(outs, self.rules))
        self.rules["dependencies"] = [link("RC.RP-01", "GV.PO-01", kind="feedback")]
        steps = roadmap.build_roadmap(outs, self.rules)
        self.assertEqual(self.phases(steps), plain)
        self.assertEqual(steps[1]["path"], {"improves": "GV.PO-01"})

    def test_an_external_ai_step_builds_on_its_own_csf_outcome_and_on_nothing_else(self):
        ctl = outcome("ID.RA-03", "Critical", 1, 3)          # the control that counters the threat: level 1
        self.rules["dependencies"] = [link("ID.RA", "PR")]
        steps = roadmap.build_roadmap([ctl, *external(ctl, 2, self.rules), outcome("PR.AA-05", "Critical", 2, 3, row=1)],
                                      self.rules)
        self.assertEqual(self.phases(steps), [
            ("ID.RA-03", 2, "0-3"), ("ID.RA-03", 3, "0-3"), ("ID.RA-03 (External AI)", 3, "0-3"),
            ("PR.AA-05", 3, "0-3")])                               # the control's steps moved up, built first
        by = {(s["id"], s["to"]): s.get("path", {}) for s in steps}
        self.assertEqual(by[("ID.RA-03 (External AI)", 3)]["builds_on"], "ID.RA-03 (level 2 to 3, 0-3 months)")
        self.assertEqual(by[("PR.AA-05", 3)]["builds_on"], "ID.RA-03 (level 2 to 3, 0-3 months)")   # never the External AI step

    def test_an_external_ai_step_whose_control_is_in_place_builds_on_nothing(self):
        ctl = outcome("ID.RA-03", "High", 4, 3)
        self.rules["dependencies"] = [link("ID.RA", "PR")]
        steps = roadmap.build_roadmap([ctl, *external(ctl, 1, self.rules), outcome("PR.AA-05", "High", 2, 3, row=1)],
                                      self.rules)
        self.assertTrue(all("builds_on" not in s.get("path", {}) for s in steps))

    def test_a_long_list_ends_with_and_n_more(self):
        self.rules["dependencies"] = [link("GV", "PR.AA-01", "parallel")]
        outs = [outcome("PR.AA-01", "Critical", 2, 3)] + [outcome(f"GV.OC-0{i}", "Low", 2, 3, row=i) for i in range(1, 8)]
        steps = roadmap.build_roadmap(outs, self.rules)
        self.assertEqual(len(roadmap.foundations(steps, "csf")), 7)          # each foundation once
        self.rules["dependencies"] = [link("GV.OC-01", "PR.AA", "parallel")]
        outs = [outcome("GV.OC-01", "Low", 2, 3)] + [outcome(f"PR.AA-0{i}", "High", 2, 3, row=i) for i in range(1, 8)]
        steps = roadmap.build_roadmap(outs, self.rules)
        facts = dict(map(tuple, report.plan_data("csf", steps, self.rules)["GV.OC-01"]["facts"]))
        self.assertTrue(facts["Foundation for"].endswith("check these 7 steps against it: PR.AA-01; PR.AA-02; "
                                                         "PR.AA-03; PR.AA-04; PR.AA-05; and 2 more"))


class Groups(unittest.TestCase):
    """A roadmap line for the outcomes of one category all rated with it (design section 6b)."""
    def setUp(self):
        self.rules = roadmap.load_rules()
        self.rules["dependencies"] = []

    def quick(self, oid, current=2, target=3, priority="Medium", rated="with_category", row=0):
        return {**outcome(oid, priority, current, target, row=row), "category": "PR.PS", "rated": rated}

    def sample(self):
        return [self.quick("PR.PS-02", row=1), self.quick("PR.PS-03", row=2), self.quick("PR.PS-06", row=3),
                self.quick("PR.PS-01", rated="own", row=0), self.quick("PR.PS-05", current=1, row=4)]

    def test_one_line_for_the_matching_outcomes(self):
        steps = roadmap.build_roadmap(self.sample(), self.rules, {"PR.PS": "Platform Security"})
        rows = roadmap.phase_rows(steps, "csf", "3-6")
        self.assertEqual([r["id"] for r in rows], ["PR.PS-05", "PR.PS-01", "PR.PS (3 outcomes)"])   # gap, then row
        group = rows[2]["group"]
        self.assertEqual((group["description"], group["members"]), ("Platform Security",
                                                                    ["PR.PS-02", "PR.PS-03", "PR.PS-06"]))
        self.assertEqual(len(rows[2]["steps"]), 1)                     # the shared step, once
        # PR.PS-05 is rated with the category too but starts lower: its own line
        self.assertIsNone(next(s for s in steps if s["id"] == "PR.PS-05")["group"])

    def test_two_groups_in_one_category_are_told_apart_by_their_levels(self):
        steps = roadmap.build_roadmap(self.sample() + [self.quick("PR.PS-04", current=1, row=5)], self.rules)
        self.assertEqual({s["group"]["id"] for s in steps if s["group"]}, {"PR.PS (3 outcomes) 2 → 3",
                                                                            "PR.PS (2 outcomes) 1 → 3"})

    def test_one_outcome_alone_is_no_group(self):
        steps = roadmap.build_roadmap([self.quick("PR.PS-02"), self.quick("PR.PS-03", rated="own", row=1)], self.rules)
        self.assertEqual([r["id"] for r in roadmap.phase_rows(steps, "csf", "3-6")], ["PR.PS-02", "PR.PS-03"])

    def test_a_group_moves_together(self):
        self.rules["dependencies"] = [link("PR.PS-03", "PR.AA-01")]
        steps = roadmap.build_roadmap([self.quick("PR.PS-02", row=1), self.quick("PR.PS-03", row=2),
                                       outcome("PR.AA-01", "High", 2, 3, row=3)], self.rules)
        self.assertEqual({s["id"]: s["phase"] for s in steps}, {"PR.PS-02": "0-3", "PR.PS-03": "0-3", "PR.AA-01": "0-3"})

    def test_the_windows(self):
        steps = roadmap.build_roadmap(self.sample(), self.rules, {"PR.PS": "Platform Security"})
        plan = report.plan_data("csf", steps, self.rules)
        g = plan["PR.PS (3 outcomes)"]
        self.assertEqual(g["outcomes"]["ids"], ["PR.PS-02", "PR.PS-03", "PR.PS-06"])
        self.assertIn(["", "Also in PR.PS, on their own: PR.PS-01, PR.PS-05"], g["facts"])
        self.assertEqual([s["title"] for s in g["steps"]], ["Level 2 → 3 (3-6 months)"])
        self.assertIn("PR.PS-02", plan)                                 # each member keeps its own window
        own = dict(map(tuple, plan["PR.PS-01"]["facts"]))
        self.assertEqual(own[""], "Category: PR.PS; the others rated with the category are one step in 3-6 months")
        html = report.roadmap_html("csf", steps, self.rules)
        self.assertIn('data-outcome="PR.PS (3 outcomes)"', html)
        self.assertIn("Platform Security", html)
        self.assertNotIn('data-outcome="PR.PS-02"', html)

    def test_the_counts(self):
        outcomes = self.sample()
        self.assertEqual(roadmap.rated_with(outcomes), (4, 5))
        self.assertEqual(roadmap.rated_with(outcomes, "PR.AA"), (0, 0))
        line = report.glance(outcomes, {"csf": {"0-3": 1}}, "csf", self.rules)
        self.assertTrue(line.endswith("; 4 of 5 outcomes rated with their category"), line)
        profile = {"outcomes": outcomes}
        self.assertEqual(report.rated_line(profile, "PR.PS", self.rules), "4 of 5 PR.PS outcomes rated with their category")


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_dir = sample_run()
        (cls.run_dir / "tool_version.json").write_text(json.dumps({
            "version": "0.1", "releases_url": "https://example.com/releases", "questions_built": "2026-12-22"}), encoding="utf-8")
        cls.result = report.make_report(cls.run_dir, roadmap.load_rules())
        cls.out = cls.run_dir / "report"
        cls.pages = {p.name: p.read_text(encoding="utf-8") for p in cls.out.glob("*.html")}

    def test_the_files(self):
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), [
            "ai_rmf_profile_Sample_self_rated.xlsx", "ai_rmf_report_Sample_self_rated.html",
            "csf_profile_Sample_self_rated.xlsx", "csf_report_Sample_self_rated.html", "hub_Sample_self_rated.html"])

    def test_self_contained(self):
        for name, page in self.pages.items():
            self.assertNotRegex(page, r'(src|href)="(https?:)?//', name)
            self.assertNotIn("<link", page, name)
            self.assertNotIn("{{", page, name)

    def test_the_hub_names_the_version_and_the_questions_date(self):
        self.assertIn("Version 0.1, questions built 22 December 2026. Newer versions: https://example.com/releases",
                      self.pages["hub_Sample_self_rated.html"])
        self.assertEqual(report.version_note(None), "")                  # a run made before the version was recorded

    def test_hub(self):
        hub = self.pages["hub_Sample_self_rated.html"]
        self.assertIn("Self-rated by Sample on 9 December 2026; not an audit", hub)
        self.assertLess(hub.index("not an audit"), hub.index("<svg"))
        for target in ("csf_report_Sample_self_rated.html", "ai_rmf_report_Sample_self_rated.html",
                       "csf_profile_Sample_self_rated.xlsx", "ai_rmf_profile_Sample_self_rated.xlsx"):
            self.assertIn(f'href="{target}"', hub)
        for page, anchor in re.findall(r'href="([^"#]+\.html)#([^"]+)"', hub):   # every link lands on an anchor
            if anchor.startswith("outcome="):                                    # or opens an outcome's window
                self.assertIn(f'"{unquote(anchor[8:])}": {{', self.pages[page], anchor)
            else:
                self.assertIn(f'id="{anchor}"', self.pages[page], anchor)
        self.assertIn('href="csf_report_Sample_self_rated.html#phase-0-3">3</a>', hub)
        self.assertIn('href="ai_rmf_report_Sample_self_rated.html#phase-0-3">1</a>', hub)
        self.assertIn('href="csf_report_Sample_self_rated.html#step-PR.AA-05-2"', hub)
        self.assertNotRegex(hub, r"#step-ID\.RA-03-\d")                  # level 4, target 3: already met
        for word in ("Critical gaps", "Critical and High outcomes at level 1", "Levels lowered"):          # folded into Check these levels
            self.assertNotIn(word, hub)
        self.assertIn("Check these levels", hub)
        self.assertNotIn("so priority does not separate the work", hub)   # no framework mostly Critical or High
        self.assertLess(hub.index("Key points"), hub.index("Where you stand"))  # what to act on first

    def test_framework_pages(self):
        csf = self.pages["csf_report_Sample_self_rated.html"]
        self.assertEqual(len(re.findall(r'<tr class="pick"[^>]*id="step-', csf)), 11)     # a line per outcome and phase
        self.assertEqual(len(re.findall(r'<tr class="pick"[^>]*id="step-',
                                        self.pages["ai_rmf_report_Sample_self_rated.html"])), 3)
        self.assertIn('<dialog id="outcome"', csf)
        data = json.loads(re.search(r'id="report-data">(.*?)</script>', csf, re.S).group(1).replace("<\\/", "</"))
        self.assertEqual(data["cells"]["PR.AA|3"]["label"], "0 of 1")
        self.assertNotIn("GV.SC-10", data["outcomes"])
        self.assertEqual(data["cells"]["GV.SC|1"]["rated"], "1 of 2 GV.SC outcomes rated with their category")
        self.assertEqual(data["cells"]["PR.AA|1"]["rated"], "")
        plan = data["plan"]["PR.AA-05"]                                         # the window's roadmap part
        self.assertEqual([s["title"] for s in plan["steps"]], ["Level 1 → 2 (0-3 months)", "Level 2 → 3 (3-6 months)"])
        self.assertEqual(csf.count(f'"nist": "{plan["nist"][:40]}'), 1)          # NIST's text once in the window data
        # (the profile's practices may also quote a picked point: "Done: Review logical ...")

    def test_refused_without_the_final_profiles(self):
        run_dir = sample_run()
        (run_dir / "csf_profile_Sample_self_rated.xlsx").rename(run_dir / "csf_profile_Sample_self_rated_draft.xlsx")
        r = subprocess.run([sys.executable, ROOT / "scripts" / "report.py", run_dir], capture_output=True, text=True,
                           cwd=ROOT)
        self.assertEqual(r.returncode, 1)
        self.assertIn("accept the profiles first", r.stderr)
        self.assertFalse((run_dir / "report").exists())


    def test_refused_without_the_profile_data_or_after_a_profile_changed(self):
        rules = roadmap.load_rules()
        run_dir = sample_run()
        (run_dir / "profile_data.json").unlink()
        with self.assertRaisesRegex(FileNotFoundError, "profile_data.json not found"):
            report.make_report(run_dir, rules)
        run_dir = sample_run()
        profile = run_dir / "csf_profile_Sample_self_rated.xlsx"
        profile.write_bytes(profile.read_bytes() + b"edited")
        with self.assertRaisesRegex(ValueError, "changed after the profiles were accepted"):
            report.make_report(run_dir, rules)


class RealRules(unittest.TestCase):
    """The real rules: phases and priorities agree (the dependency tree: check_data.py)."""

    def test_phases(self):
        rules = roadmap.load_rules()
        phases = [p["id"] for p in rules["phases"]]
        self.assertTrue(set(rules["roadmap"]["phases"]["first_phase"].values()) <= set(phases))
        self.assertEqual(set(rules["roadmap"]["phases"]["first_phase"]), set(rules["priority_order"]))
